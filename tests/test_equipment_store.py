import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from neto_incident_monitor import equipment_data as data
from neto_incident_monitor import equipment_store as store
from neto_incident_monitor.read_errors import Cancelled
from tests.test_equipment import ADDITIONAL_HEADERS, FIELDS, row, write_book


class EquipmentStoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.database = self.folder / 'equipment.sqlite3'
        self.repository = store.EquipmentStore(self.database)
        self.stop = Event()

    def snapshot(self, *rows):
        path = write_book(self.folder / 'synthetic.xlsx', rows, fields=(*FIELDS, data.DETAILED_CATEGORY))
        return data.load_equipment(path, self.stop, Mock())

    def load(self):
        return store.EquipmentStore(self.database).load(Event())

    def downgrade(self, version, *tables):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('DROP TABLE equipment_column_order')
            if version < 6:
                db.execute('DROP TABLE equipment_export_details')
            for table in tables:
                db.execute(f'DROP TABLE {table}')
            db.execute(f'PRAGMA user_version = {version}')

    def assert_counts(self, preview, *, previous, current, added, removed, updated):
        self.assertEqual(preview.previous_count, previous)
        self.assertEqual(preview.snapshot.row_count, current)
        self.assertEqual((preview.added, preview.removed, preview.updated), (added, removed, updated))

    def test_round_trip_and_diff_of_normalized_fields(self):
        move = (*row('move', 'Released', end='2027-03-16', base='2027-02-01'),
                '111', '0000007', '003', 'Syntetyczna kategoria')
        multiple = row('multiple', 'Installed', end='2027-04-02')
        keep = row('keep', 'To order', store=None, end='#VALUE!')
        removed = row('remove', 'Return')
        initial = self.snapshot(move, multiple, keep, removed)
        self.assertIsNone(self.load())
        first = self.repository.compare(initial, self.stop)
        self.assert_counts(first, previous=0, current=4, added=4, removed=0, updated=0)
        self.assertFalse(self.database.exists())

        saved = self.repository.save(first, self.stop)
        reopened = self.load()
        self.assertEqual(reopened.revision, saved.revision)
        self.assertEqual(reopened.imported_at, saved.imported_at)
        self.assertEqual(reopened.snapshot.invalid_dates, 1)
        self.assertEqual(tuple(reopened.snapshot.records()), tuple(initial.records()))
        self.assertEqual(reopened.snapshot.stores['Sklep testowy'].records[0].sod_serial, '0000007')
        self.assertEqual(reopened.snapshot.stores['Sklep testowy'].records[0].lease_end, date(2027, 2, 1))
        self.assertIn('', reopened.snapshot.stores)

        same = self.snapshot(removed, keep, multiple, (*move[:4], '16.03.2027', *move[5:]))
        self.assert_counts(self.repository.compare(same, self.stop), previous=4, current=4, added=0, removed=0, updated=0)
        changed = self.snapshot(('Inny sklep', *move[1:]), keep,
                                (*row('multiple', 'Released', end='2027-04-03'), '', '002', '', 'Inna kategoria'),
                                row('add', 'Installed'))
        self.assert_counts(self.repository.compare(changed, self.stop),
                           previous=4, current=4, added=1, removed=1, updated=2)

    def test_each_remaining_source_field_counts_as_an_update(self):
        original = (*row('stable', 'Installed', end='2027-03-16', base='2027-02-01', extended='2028-03-16'),
                    '001', '002', '003', 'Syntetyczna kategoria')
        self.repository.save(self.repository.compare(self.snapshot(original), self.stop), self.stop)
        for offset, value in ((3, 'Laptop'), (4, '2027-03-17'), (5, '2027-02-02'), (6, '2028-03-17'),
                              (7, '004'), (8, '005'), (9, '006'), (10, 'Druga kategoria')):
            with self.subTest(field=offset):
                changed = (*original[:offset], value, *original[offset + 1:])
                self.assert_counts(self.repository.compare(self.snapshot(changed), self.stop),
                                   previous=1, current=1, added=0, removed=0, updated=1)

    def test_v5_import_fills_unknown_export_fields_without_counting_them_as_changes(self):
        original = row('one', 'Installed', end='2027-03-01')
        initial = self.snapshot(original)
        saved = self.repository.save(self.repository.compare(initial, self.stop), self.stop)
        self.repository.save_comment(('one', 'Syntetyczny komentarz'), self.stop)
        self.downgrade(5)
        loaded = self.load()
        self.assertEqual(saved.revision, loaded.revision)
        self.assertIsNone(next(loaded.snapshot.records()).export_details)
        self.repository.save_column_layout(('owner',), (), self.stop)
        self.assertIsNone(next(self.load().snapshot.records()).export_details)

        def exported(source, number, owner):
            path = write_book(self.folder / 'extended.xlsx',
                              [(*source, number, '001', '2024-01-05', 'login', 'ldap', 'Magazyn', '002', owner)],
                              fields=(*FIELDS[:7], *ADDITIONAL_HEADERS))
            return data.load_equipment(path, self.stop, Mock())

        changed_core = exported(row('one', 'Released', end='2027-03-01'), 2, 'Właściciel testowy')
        self.assert_counts(self.repository.compare(changed_core, self.stop),
                           previous=1, current=1, added=0, removed=0, updated=1)
        preview = self.repository.compare(exported(original, 2, 'Właściciel testowy'), self.stop)
        self.assert_counts(preview, previous=1, current=1, added=0, removed=0, updated=0)
        self.repository.save(preview, self.stop)
        restored = self.load()
        self.assertEqual(restored.visible_columns, {'owner'})
        self.assertEqual(restored.comments, {'one': 'Syntetyczny komentarz'})
        self.assertEqual(next(restored.snapshot.records()).export_details.row_number, 2)
        self.assert_counts(self.repository.compare(exported(original, 10, 'Właściciel testowy'), self.stop),
                           previous=1, current=1, added=0, removed=0, updated=0)
        self.assert_counts(self.repository.compare(exported(original, 10, 'Inny właściciel'), self.stop),
                           previous=1, current=1, added=0, removed=0, updated=1)

    def test_single_and_headers_only_snapshots_replace_the_whole_dataset(self):
        many = self.snapshot(row('one', 'Installed'), row('two', 'To order', store='Drugi sklep'))
        self.repository.save(self.repository.compare(many, self.stop), self.stop)
        single = self.repository.compare(self.snapshot(row('one', 'Installed')), self.stop)
        self.assert_counts(single, previous=2, current=1, added=0, removed=1, updated=0)
        self.repository.save(single, self.stop)
        self.assertEqual([record.device for record in self.load().snapshot.records()], ['one'])
        empty = self.repository.compare(self.snapshot(), self.stop)
        self.assert_counts(empty, previous=1, current=0, added=0, removed=1, updated=0)
        self.repository.save(empty, self.stop)
        reopened = self.load()
        self.assertIsNotNone(reopened)
        self.assertEqual(reopened.snapshot.row_count, 0)
        self.assertEqual(reopened.snapshot.stores, {})

    def test_existing_database_migrates_when_saving_a_location(self):
        snapshot = self.snapshot(row('synthetic-a', 'Installed'), row('synthetic-b', 'Released', store=None))
        saved = self.repository.save(self.repository.compare(snapshot, self.stop), self.stop)
        self.downgrade(1, 'equipment_preferences', 'equipment_comments', 'equipment_excluded_categories',
                       'equipment_pinned_stores', 'equipment_visible_columns')
        previous = self.load()
        self.assertIsNone(previous.preferred_store)
        self.assertEqual(previous.comments, {})
        self.repository.save_location('', self.stop)
        restored = self.load()
        self.assertEqual(restored.preferred_store, '')
        self.assertEqual(restored.revision, saved.revision)
        self.assertEqual(list(restored.snapshot.records()), [replace(record, export_details=None) for record in snapshot.records()])
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone(), (7,))

    def test_v2_upgrade_preserves_metadata_comments_and_location_when_categories_are_saved(self):
        snapshot = self.snapshot(row('synthetic-a', 'Installed', category='Smartphone'))
        saved = self.repository.save(self.repository.compare(snapshot, self.stop), self.stop)
        self.repository.save_location('Sklep testowy', self.stop)
        self.repository.save_comment(('synthetic-a', 'Syntetyczny komentarz'), self.stop)
        self.downgrade(2, 'equipment_excluded_categories', 'equipment_pinned_stores', 'equipment_visible_columns')
        self.assertEqual(self.load().excluded_categories, {'Switch', 'Access Point'})
        self.repository.save_excluded_categories(frozenset({'Smartphone', ''}), self.stop)
        restored = self.load()
        self.assertEqual(restored.excluded_categories, {'Smartphone', ''})
        self.assertEqual(restored.preferred_store, 'Sklep testowy')
        self.assertEqual(restored.comments, {'synthetic-a': 'Syntetyczny komentarz'})
        self.assertEqual(restored.revision, saved.revision)
        self.assertEqual(list(restored.snapshot.records()), [replace(record, export_details=None) for record in snapshot.records()])

    def test_pins_migrate_from_v3_and_survive_location_absence_and_removal(self):
        snapshot = self.snapshot(row('synthetic-a', 'Installed'), row('synthetic-b', 'Installed', store='Sklep B'))
        saved = self.repository.save(self.repository.compare(snapshot, self.stop), self.stop)
        self.repository.save_location('Sklep testowy', self.stop)
        self.repository.save_excluded_categories(frozenset({'Smartphone'}), self.stop)
        self.downgrade(3, 'equipment_pinned_stores', 'equipment_visible_columns')
        self.assertFalse(self.load().pinned_stores)
        self.repository.save_store_pin(('Sklep B', True), self.stop)
        self.repository.save_store_pin(('', True), self.stop)
        restored = self.load()
        self.assertEqual(restored.pinned_stores, {'Sklep B', ''})
        self.assertEqual(restored.preferred_store, 'Sklep testowy')
        self.assertEqual(restored.excluded_categories, {'Smartphone'})
        self.assertEqual(restored.revision, saved.revision)
        subset = self.snapshot(row('synthetic-a', 'Installed'))
        self.repository.save(self.repository.compare(subset, self.stop), self.stop)
        self.assertEqual(self.load().pinned_stores, {'Sklep B', ''})
        self.repository.save_store_pin(('Sklep B', False), self.stop)
        self.assertEqual(self.load().pinned_stores, {''})

    def test_column_selection_migrates_from_v4_and_survives_import(self):
        snapshot = self.snapshot(row('synthetic-a', 'Installed'))
        saved = self.repository.save(self.repository.compare(snapshot, self.stop), self.stop)
        self.repository.save_store_pin(('Sklep testowy', True), self.stop)
        self.downgrade(4, 'equipment_visible_columns')
        self.assertFalse(self.load().visible_columns)
        order = ('sl_serial', 'device', 'status')
        self.repository.save_column_layout(('status', 'device', 'sl_serial'), order, self.stop)
        loaded = self.load()
        self.assertEqual(loaded.visible_columns, {'status', 'device', 'sl_serial'})
        self.assertEqual(loaded.column_order, order)
        self.assertEqual(loaded.pinned_stores, {'Sklep testowy'})
        self.assertEqual(loaded.revision, saved.revision)
        replacement = self.snapshot(row('synthetic-b', 'Installed'))
        imported = self.repository.save(self.repository.compare(replacement, self.stop), self.stop)
        self.assertEqual(imported.visible_columns, loaded.visible_columns)
        self.assertEqual(imported.column_order, loaded.column_order)

    def test_column_order_migrates_from_v6_and_failed_save_keeps_both_preferences(self):
        snapshot = self.snapshot(row('synthetic-a', 'Installed'))
        self.repository.save(self.repository.compare(snapshot, self.stop), self.stop)
        self.repository.save_column_layout(('status', 'device'), (), self.stop)
        self.downgrade(6)
        loaded = self.load()
        self.assertEqual(loaded.visible_columns, {'status', 'device'})
        self.assertEqual(loaded.column_order, ())
        order = ('device', 'status', 'store')
        self.repository.save_column_layout(('status', 'device'), order, self.stop)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("""CREATE TRIGGER reject_test_order BEFORE INSERT ON equipment_column_order
                           WHEN NEW.column_id = 'fail' BEGIN SELECT RAISE(ABORT, 'synthetic'); END""")
        with self.assertRaisesRegex(data.EquipmentImportError, 'database_write'):
            self.repository.save_column_layout(('store',), ('store', 'fail'), self.stop)
        self.assertEqual(self.load().visible_columns, {'status', 'device'})
        self.assertEqual(self.load().column_order, order)

    def test_exclusions_survive_replacement_and_failed_atomic_update(self):
        initial = self.snapshot(row('one', 'Installed', category='Smartphone'))
        self.repository.save(self.repository.compare(initial, self.stop), self.stop)
        self.repository.save_excluded_categories(frozenset({'Smartphone'}), self.stop)
        new = self.snapshot()
        saved = self.repository.save(self.repository.compare(new, self.stop), self.stop)
        self.assertEqual(saved.excluded_categories, {'Smartphone'})
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("""CREATE TRIGGER reject_test_category BEFORE INSERT ON equipment_excluded_categories
                           WHEN NEW.category = 'fail' BEGIN SELECT RAISE(ABORT, 'synthetic'); END""")
        with self.assertRaisesRegex(data.EquipmentImportError, 'database_write'):
            self.repository.save_excluded_categories(frozenset({'Laptop', 'fail'}), self.stop)
        self.assertEqual(self.load().excluded_categories, {'Smartphone'})
        self.assertEqual(self.load().revision, saved.revision)
        self.repository.save_excluded_categories(frozenset(), self.stop)
        self.assertFalse(self.load().excluded_categories)

    def test_local_values_survive_replacement_and_do_not_affect_import_counters(self):
        initial = self.snapshot(row('saved', 'Installed', store='Sklep B'), row('other', 'Released'))
        saved = self.repository.save(self.repository.compare(initial, self.stop), self.stop)
        identical = self.repository.compare(initial, self.stop)
        comment = "Zażółć gęślą jaźń.\nSerwis: 'w toku'"
        self.repository.save_comment(('saved', comment), self.stop)
        self.repository.save_location('Sklep B', self.stop)
        self.assertEqual(self.load().revision, saved.revision)
        current = self.repository.save(identical, self.stop)
        self.assertEqual((identical.added, identical.removed, identical.updated), (0, 0, 0))
        self.assertEqual(current.comments, {'saved': comment})
        self.assertEqual(current.preferred_store, 'Sklep B')

        subset = self.snapshot(row('other', 'Released'))
        temporary = self.repository.save(self.repository.compare(subset, self.stop), self.stop)
        self.assertEqual(temporary.comments, {})
        self.assertEqual(temporary.preferred_store, 'Sklep B')
        with self.assertRaisesRegex(data.EquipmentImportError, 'record_missing'):
            self.repository.save_comment(('saved', 'Zapis dla wycofanego wiersza'), self.stop)
        changed_location = self.snapshot(row('saved', 'Installed', store='Sklep C'))
        restored = self.repository.save(self.repository.compare(changed_location, self.stop), self.stop)
        self.assertEqual(restored.comments, {'saved': comment})
        self.assertEqual(restored.preferred_store, 'Sklep B')
        self.repository.save_comment(('saved', ' \n '), self.stop)
        self.assertEqual(self.load().comments, {})

    def test_stale_preview_and_repeated_confirmation_require_a_new_comparison(self):
        other = store.EquipmentStore(self.database)
        desired = self.snapshot(row('one', 'Installed'))
        old_preview = self.repository.compare(desired, self.stop)
        other_snapshot = self.snapshot(row('one', 'Released'), row('two', 'Return'))
        other_saved = other.save(other.compare(other_snapshot, self.stop), self.stop)

        renewed = self.repository.save(old_preview, self.stop)
        self.assert_counts(renewed, previous=2, current=1, added=0, removed=1, updated=1)
        self.assertEqual(self.load().revision, other_saved.revision)
        confirmed = self.repository.save(renewed, self.stop)
        self.assertNotEqual(confirmed.revision, other_saved.revision)
        repeated = self.repository.save(renewed, self.stop)
        self.assert_counts(repeated, previous=1, current=1, added=0, removed=0, updated=0)
        self.assertEqual(self.load().revision, confirmed.revision)

    def test_partial_write_cancelled_or_failed_keeps_old_rows_and_metadata(self):
        previous = self.snapshot(row('original', 'Return'))
        saved = self.repository.save(self.repository.compare(previous, self.stop), self.stop)
        target = self.snapshot(row('next', 'Installed'), row('extra', 'To order'))
        preview = self.repository.compare(target, self.stop)
        rows = self.repository.rows

        def partial_rows(snapshot, stop):
            entries = rows(snapshot, stop)
            yield next(entries)
            if cancel:
                stop.set()
                yield from entries
            raise sqlite3.OperationalError('private synthetic details')

        for cancel, expected in ((True, Cancelled), (False, data.EquipmentImportError)):
            with self.subTest(cancel=cancel), patch.object(self.repository, 'rows', side_effect=partial_rows):
                self.stop.clear()
                with self.assertRaises(expected) as raised:
                    self.repository.save(preview, self.stop)
                if not cancel:
                    self.assertEqual(raised.exception.reason, 'database_write')
                reopened = self.load()
                self.assertEqual(reopened.revision, saved.revision)
                self.assertEqual(tuple(reopened.snapshot.records()), tuple(previous.records()))

    def test_locked_database_and_failed_initial_write(self):
        preview = self.repository.compare(self.snapshot(row('new', 'Installed')), self.stop)
        with patch.object(self.repository, 'rows', side_effect=sqlite3.OperationalError):
            with self.assertRaisesRegex(data.EquipmentImportError, 'database_write'):
                self.repository.save(preview, self.stop)
        self.assertIsNone(self.load())
        saved = self.repository.save(preview, self.stop)
        next_preview = self.repository.compare(self.snapshot(), self.stop)
        with closing(sqlite3.connect(self.database)) as lock:
            lock.execute('BEGIN IMMEDIATE')
            with patch.object(store, 'DATABASE_TIMEOUT', .05):
                with self.assertRaisesRegex(data.EquipmentImportError, 'database_busy'):
                    self.repository.save(next_preview, self.stop)
        self.assertEqual(self.load().revision, saved.revision)

    def test_bad_database_and_incomplete_snapshot_fail_closed(self):
        self.database.write_bytes(b'Not a SQLite database')
        with self.assertRaisesRegex(data.EquipmentImportError, 'database_read'):
            self.load()
        self.assertEqual(self.database.read_bytes(), b'Not a SQLite database')
        self.database.unlink()
        saved = self.repository.save(self.repository.compare(self.snapshot(row('saved', 'Installed')), self.stop), self.stop)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('DELETE FROM equipment_records')
        with self.assertRaisesRegex(data.EquipmentImportError, 'database_read'):
            self.load()
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT revision FROM equipment_import').fetchone(), (saved.revision,))
