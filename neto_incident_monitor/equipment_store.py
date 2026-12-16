"""Persist equipment imports and user data in the local equipment database."""
from contextlib import closing, contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from operator import attrgetter
from pathlib import Path
import sqlite3
from uuid import uuid4

from neto_incident_monitor import runtime_paths
from neto_incident_monitor.equipment_data import (
    DEFAULT_EXCLUDED_CATEGORIES, EXPORT_DETAILS, EquipmentExportDetails, EquipmentImportError, EquipmentRecord, EquipmentSnapshot,
    import_checkpoint, index_records,
)


SCHEMA_VERSION = 7
DATABASE_TIMEOUT = 2
RECORD_COLUMNS = ('device, store, category, detailed_category, status, source_end, base_end, extended_end, '
                  'serial_sl, serial_sod, serial_scanned')
EXPORT_COLUMNS = ', '.join(EXPORT_DETAILS.values())
export_values = attrgetter(*EXPORT_DETAILS.values())


def database_error_reason(error, fallback):
    code = getattr(error, 'sqlite_errorcode', 0) & 0xFF
    return 'database_busy' if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) else fallback


def decode_record(row):
    source_dates = (date.fromisoformat(value) if value is not None else None for value in row[5:8])
    details = None
    if len(row) > 11 and row[11] is not None:
        detail_values = dict(zip(EXPORT_DETAILS.values(), row[12:]))
        value = detail_values['lease_start']
        detail_values['lease_start'] = date.fromisoformat(value) if value is not None else None
        details = EquipmentExportDetails(**detail_values)
    return EquipmentRecord(*row[:5], *source_dates, tuple(row[8:11]), details)


@dataclass(frozen=True, slots=True)
class SavedEquipment:
    revision: str
    imported_at: datetime
    snapshot: EquipmentSnapshot
    preferred_store: str | None = None
    comments: dict[str, str] = field(default_factory=dict)
    excluded_categories: frozenset[str] = DEFAULT_EXCLUDED_CATEGORIES
    pinned_stores: frozenset[str] = frozenset()
    visible_columns: frozenset[str] = frozenset()
    column_order: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EquipmentPreview:
    previous: SavedEquipment | None
    snapshot: EquipmentSnapshot
    added: int
    removed: int
    updated: int

    @property
    def previous_count(self):
        return self.previous.snapshot.row_count if self.previous is not None else 0


class EquipmentStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else runtime_paths.DATA / runtime_paths.EQUIPMENT_DB_NAME
        # This preference can exist before the first confirmed dataset.
        self.guide_marker = self.path.with_name(self.path.name + runtime_paths.EQUIPMENT_GUIDE_SUFFIX)
        self.skip_guide = False

    def save_guide_preference(self, skip):
        if skip:
            self.guide_marker.parent.mkdir(parents=True, exist_ok=True)
            self.guide_marker.touch()
        else:
            self.guide_marker.unlink(missing_ok=True)
        self.skip_guide = skip

    @staticmethod
    def schema_version(db):
        version, = db.execute('PRAGMA user_version').fetchone()
        if version == 0 and db.execute('SELECT 1 FROM sqlite_schema LIMIT 1').fetchone() is None:
            return version
        if 1 <= version <= SCHEMA_VERSION:
            return version
        raise sqlite3.DatabaseError('Unknown equipment schema')

    @staticmethod
    def metadata(db, version):
        if version == 0:
            return None
        row = db.execute('SELECT revision, imported_at, row_count, invalid_dates FROM equipment_import '
                         'WHERE singleton = 1').fetchone()
        if row is None:
            raise sqlite3.DatabaseError('Missing equipment import metadata')
        return row

    @staticmethod
    def saved_equipment(db, version, revision, imported_at, snapshot):
        if version == 1:
            return SavedEquipment(revision, imported_at, snapshot)
        location = db.execute('SELECT store FROM equipment_preferences WHERE singleton = 1').fetchone()
        comments = dict(db.execute('SELECT c.device, c.comment FROM equipment_comments c '
                                   'JOIN equipment_records r ON r.device = c.device'))
        excluded = (frozenset(category for category, in db.execute('SELECT category FROM equipment_excluded_categories'))
                    if version >= 3 else DEFAULT_EXCLUDED_CATEGORIES)
        pinned = (frozenset(store for store, in db.execute('SELECT store FROM equipment_pinned_stores'))
                  if version >= 4 else frozenset())
        columns = (frozenset(key for key, in db.execute('SELECT column_id FROM equipment_visible_columns'))
                   if version >= 5 else frozenset())
        order = (tuple(key for key, in db.execute('SELECT column_id FROM equipment_column_order ORDER BY position'))
                 if version >= 7 else ())
        return SavedEquipment(revision, imported_at, snapshot, location[0] if location else None,
                              comments, excluded, pinned, columns, order)

    def load(self, stop):
        import_checkpoint(stop)
        try:
            try:
                self.path.stat()
            except FileNotFoundError:
                return None
            uri = self.path.resolve().as_uri() + '?mode=ro'
            with closing(sqlite3.connect(uri, uri=True, timeout=DATABASE_TIMEOUT)) as db, db:
                db.execute('BEGIN')
                version = self.schema_version(db)
                metadata = self.metadata(db, version)
                if metadata is None:
                    return None
                revision, timestamp, row_count, invalid_dates = metadata
                imported_at = datetime.fromisoformat(timestamp)
                if len(revision) != 32 or imported_at.tzinfo is None or row_count < 0 or invalid_dates < 0:
                    raise sqlite3.DatabaseError('Invalid equipment import metadata')
                if version < 6:
                    rows = db.execute(f'SELECT {RECORD_COLUMNS} FROM equipment_records ORDER BY rowid')
                else:
                    rows = db.execute(f'SELECT {RECORD_COLUMNS}, details.device, {EXPORT_COLUMNS} '
                                      'FROM equipment_records LEFT JOIN equipment_export_details AS details USING (device) '
                                      'ORDER BY equipment_records.rowid')
                snapshot = index_records(map(decode_record, rows), invalid_dates, stop)
                if snapshot.row_count != row_count:
                    raise sqlite3.DatabaseError('Incomplete equipment snapshot')
                return self.saved_equipment(db, version, revision, imported_at, snapshot)
        except (OSError, sqlite3.Error, ValueError, TypeError, OverflowError) as error:
            raise EquipmentImportError(database_error_reason(error, 'database_read')) from None

    def compare(self, snapshot, stop):
        previous = self.load(stop)
        existing = {}
        if previous is not None:
            for record in previous.snapshot.records():
                import_checkpoint(stop)
                existing[record.device] = record
        added = updated = 0
        for record in snapshot.records():
            import_checkpoint(stop)
            original = existing.pop(record.device, None)
            if original is None:
                added += 1
            else:
                # Older databases have no values for these fields, so they cannot establish a change.
                comparable = replace(record, export_details=None) if original.export_details is None else record
                updated += original != comparable
        preview = EquipmentPreview(previous, snapshot, added, len(existing), updated)
        if preview.previous_count + preview.added - preview.removed != snapshot.row_count:
            raise EquipmentImportError('comparison')
        import_checkpoint(stop)
        return preview

    @staticmethod
    def rows(snapshot, stop):
        for record in snapshot.records():
            import_checkpoint(stop)
            dates = (record.source_lease_end, record.base_lease_end, record.extended_lease_end)
            yield (record.device, record.store, record.category, record.detailed_category, record.status,
                   *(value.isoformat() if value is not None else None for value in dates), *record.serials)

    @staticmethod
    def export_rows(snapshot, stop):
        for record in snapshot.records():
            import_checkpoint(stop)
            if record.export_details is not None:
                details = record.export_details
                yield (record.device, *(value.isoformat() if isinstance(value, date) else value
                                        for value in export_values(details)))

    @contextmanager
    def write_transaction(self, stop, *, create=False):
        import_checkpoint(stop)
        try:
            if create:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            mode = 'rwc' if create else 'rw'
            uri = self.path.resolve().as_uri() + '?mode=' + mode
            with closing(sqlite3.connect(uri, uri=True, timeout=DATABASE_TIMEOUT)) as db, db:
                db.execute('BEGIN IMMEDIATE')
                import_checkpoint(stop)
                yield db
                import_checkpoint(stop)
        except (OSError, sqlite3.Error) as error:
            raise EquipmentImportError(database_error_reason(error, 'database_write')) from None

    def save(self, preview, stop):
        expected = preview.previous.revision if preview.previous is not None else None
        snapshot = preview.snapshot
        with self.write_transaction(stop, create=True) as db:
            version = self.schema_version(db)
            metadata = self.metadata(db, version)
            current = metadata[0] if metadata is not None else None
            if current == expected:
                if version == 0:
                    self.create_schema(db)
                self.migrate_local_data(db, version)
                revision, timestamp = uuid4().hex, datetime.now(timezone.utc)
                db.execute('DELETE FROM equipment_export_details')
                db.execute('DELETE FROM equipment_records')
                inserted = db.executemany(f'INSERT INTO equipment_records ({RECORD_COLUMNS}) '
                                          'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', self.rows(snapshot, stop))
                if inserted.rowcount != snapshot.row_count:
                    raise sqlite3.DatabaseError('Incomplete equipment write')
                db.executemany(f'INSERT INTO equipment_export_details (device, {EXPORT_COLUMNS}) '
                               'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', self.export_rows(snapshot, stop))
                db.execute('INSERT OR REPLACE INTO equipment_import VALUES (1, ?, ?, ?, ?)',
                           (revision, timestamp.isoformat(), snapshot.row_count, snapshot.invalid_dates))
                return self.saved_equipment(db, SCHEMA_VERSION, revision, timestamp, snapshot)
        # Compare again in a separate read transaction. No write was performed on the stale preview.
        return self.compare(snapshot, stop)

    def save_location(self, store, stop):
        with self.write_transaction(stop) as db:
            version = self.schema_version(db)
            if self.metadata(db, version) is None:
                raise EquipmentImportError('database_write')
            self.migrate_local_data(db, version)
            db.execute('INSERT INTO equipment_preferences VALUES (1, ?) '
                       'ON CONFLICT(singleton) DO UPDATE SET store = excluded.store', (store,))
        return store

    def save_comment(self, edit, stop):
        device, comment = edit
        comment = comment if comment.strip() else ''
        with self.write_transaction(stop) as db:
            version = self.schema_version(db)
            if self.metadata(db, version) is None:
                raise EquipmentImportError('database_write')
            if db.execute('SELECT 1 FROM equipment_records WHERE device = ?', (device,)).fetchone() is None:
                raise EquipmentImportError('record_missing')
            self.migrate_local_data(db, version)
            if comment:
                db.execute('INSERT INTO equipment_comments VALUES (?, ?) '
                           'ON CONFLICT(device) DO UPDATE SET comment = excluded.comment', (device, comment))
            else:
                db.execute('DELETE FROM equipment_comments WHERE device = ?', (device,))
        return device, comment

    def save_excluded_categories(self, categories, stop):
        with self.write_transaction(stop) as db:
            version = self.schema_version(db)
            if self.metadata(db, version) is None:
                raise EquipmentImportError('database_write')
            self.migrate_local_data(db, version)
            db.execute('DELETE FROM equipment_excluded_categories')
            self.insert_exclusions(db, categories)
        return categories

    @staticmethod
    def insert_exclusions(db, categories):
        db.executemany('INSERT INTO equipment_excluded_categories VALUES (?)', ((value,) for value in categories))

    def save_store_pin(self, change, stop):
        store, pinned = change
        with self.write_transaction(stop) as db:
            version = self.schema_version(db)
            if self.metadata(db, version) is None:
                raise EquipmentImportError('database_write')
            self.migrate_local_data(db, version)
            if pinned:
                db.execute('INSERT INTO equipment_pinned_stores VALUES (?) ON CONFLICT(store) DO NOTHING', (store,))
            else:
                db.execute('DELETE FROM equipment_pinned_stores WHERE store = ?', (store,))
            saved_pins = frozenset(value for value, in db.execute('SELECT store FROM equipment_pinned_stores'))
        return store, saved_pins

    def save_column_layout(self, columns, order, stop):
        with self.write_transaction(stop) as db:
            version = self.schema_version(db)
            if self.metadata(db, version) is None:
                raise EquipmentImportError('database_write')
            self.migrate_local_data(db, version)
            db.execute('DELETE FROM equipment_visible_columns')
            db.executemany('INSERT INTO equipment_visible_columns VALUES (?)', ((key,) for key in columns))
            db.execute('DELETE FROM equipment_column_order')
            db.executemany('INSERT INTO equipment_column_order VALUES (?, ?)', enumerate(order))
        return columns, order

    @staticmethod
    def create_schema(db):
        db.execute('''CREATE TABLE equipment_import (
            singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
            revision TEXT NOT NULL, imported_at TEXT NOT NULL,
            row_count INTEGER NOT NULL CHECK (row_count >= 0),
            invalid_dates INTEGER NOT NULL CHECK (invalid_dates >= 0)
        ) STRICT''')
        db.execute('''CREATE TABLE equipment_records (
            device TEXT PRIMARY KEY NOT NULL CHECK (length(trim(device)) > 0),
            store TEXT NOT NULL, category TEXT NOT NULL, detailed_category TEXT NOT NULL,
            status TEXT NOT NULL CHECK (length(trim(status)) > 0),
            source_end TEXT, base_end TEXT, extended_end TEXT,
            serial_sl TEXT NOT NULL, serial_sod TEXT NOT NULL, serial_scanned TEXT NOT NULL
        ) STRICT''')

    @staticmethod
    def migrate_local_data(db, version):
        if version < 2:
            db.execute('''CREATE TABLE equipment_preferences (
                singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                store TEXT NOT NULL
            ) STRICT''')
            db.execute('''CREATE TABLE equipment_comments (
                device TEXT PRIMARY KEY NOT NULL,
                comment TEXT NOT NULL
            ) STRICT''')
        if version < 3:
            db.execute('''CREATE TABLE equipment_excluded_categories (
                category TEXT PRIMARY KEY NOT NULL
            ) STRICT''')
            EquipmentStore.insert_exclusions(db, DEFAULT_EXCLUDED_CATEGORIES)
        if version < 4:
            db.execute('CREATE TABLE equipment_pinned_stores (store TEXT PRIMARY KEY NOT NULL) STRICT')
        if version < 5:
            db.execute('CREATE TABLE equipment_visible_columns (column_id TEXT PRIMARY KEY NOT NULL) STRICT')
        if version < 6:
            db.execute('''CREATE TABLE equipment_export_details (
                device TEXT PRIMARY KEY NOT NULL,
                row_number INTEGER, asset_id_sl TEXT NOT NULL, lease_start TEXT,
                employee_login TEXT NOT NULL, employee_ldap TEXT NOT NULL, detailed_location TEXT NOT NULL,
                order_number TEXT NOT NULL, owner TEXT NOT NULL
            ) STRICT''')
        if version < 7:
            db.execute('''CREATE TABLE equipment_column_order (
                position INTEGER PRIMARY KEY,
                column_id TEXT NOT NULL UNIQUE
            ) STRICT''')
            db.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')
