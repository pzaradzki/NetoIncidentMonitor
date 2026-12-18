"""Read an equipment snapshot and index its records independently of ServiceNow."""
from bisect import bisect_left, bisect_right
from calendar import monthrange
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from math import floor
import re
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from neto_incident_monitor.read_errors import Cancelled
from neto_incident_monitor.xlsx_rows import (
    NS, WorkbookSizeError, cell_value, shared_strings, uses_1904_calendar, worksheet_rows, worksheets,
)


STORE = 'lokalizacja_fiz'
DEVICE = 'id_urządzenia_sod'
STATUS = 'asset_status'
CATEGORY = 'kat_sprzetu_sl'
DETAILED_CATEGORY = 'kat_szczeg_sl'
LEASE_END = 'koniec_leasingu'
BASE_END = 'data_zakonczenia_podstawowego_okresu_leasingu'
EXTENDED_END = 'data_zakonczenia_przedluzonego_okresu_leasingu'
LEASE_START = 'poczatek_leasingu'
SOD_SERIAL = 'nr_seryjny_sod'
SERIAL_FIELDS = ('nr_seryjny_sl', SOD_SERIAL, 'nr_seryjny_skanowany')
DATE_FIELDS = (LEASE_END, BASE_END, EXTENDED_END)
EXPORT_DETAILS = {
    'Lp.': 'row_number',
    'asset_id_sl': 'asset_id_sl',
    LEASE_START: 'lease_start',
    'pracownik_login': 'employee_login',
    'pracownik_ldap': 'employee_ldap',
    'lokalizacja_szczegolowa': 'detailed_location',
    'nr_zamowienia': 'order_number',
    'wlasciciel_sprzetu': 'owner',
}
REQUIRED_FIELDS = {STORE, DEVICE, STATUS, CATEGORY, *DATE_FIELDS}
OPTIONAL_FIELDS = {DETAILED_CATEGORY, *SERIAL_FIELDS, *EXPORT_DETAILS}
LONG_TERM_EXTENSION = 'Long-term extension'
STATUS_GROUPS = ('Installed', LONG_TERM_EXTENSION, 'To order', 'Ordered',
                 'Exchange & return', 'Return', 'No device on site')
SMARTPHONE_CATEGORY = 'Smartphone'
DEFAULT_EXCLUDED_CATEGORIES = frozenset({'Switch', 'Access Point'})
IMEI_PATTERN = re.compile(r'(?<![A-Za-z0-9])[0-9]{15}(?![A-Za-z0-9])')
ALL_EQUIPMENT = 'all_equipment'
DUE_LONG_TERM = 'due_long_term'
MISSING_LEASE_END = 'missing_lease_end'
ELIGIBLE = {'Installed', 'Released', LONG_TERM_EXTENSION}


class EquipmentImportError(ValueError):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def has_imei(serial):
    for candidate in IMEI_PATTERN.findall(serial):
        if len(set(candidate)) == 1:
            continue
        digits = tuple(map(int, candidate))
        total = sum(digits[::2]) + sum(2 * digit - (9 if digit >= 5 else 0) for digit in digits[1::2])
        if total % 10 == 0:
            return True
    return False


@dataclass(frozen=True, slots=True)
class EquipmentExportDetails:
    row_number: int | None = field(compare=False)
    asset_id_sl: str
    lease_start: date | None
    employee_login: str
    employee_ldap: str
    detailed_location: str
    order_number: str
    owner: str


@dataclass(frozen=True, slots=True)
class EquipmentRecord:
    device: str
    store: str
    category: str
    detailed_category: str
    status: str
    source_lease_end: date | None
    base_lease_end: date | None
    extended_lease_end: date | None
    serials: tuple[str, str, str]
    export_details: EquipmentExportDetails | None = None
    lease_end: date | None = field(init=False, compare=False)
    change_deadline: date | None = field(init=False, compare=False)
    is_phone: bool = field(init=False, compare=False)

    def __post_init__(self):
        eligible = self.status in ELIGIBLE
        lease_end = self.source_lease_end
        if self.status == LONG_TERM_EXTENSION:
            lease_end = self.extended_lease_end
        elif eligible and self.base_lease_end is not None:
            lease_end = min(lease_end, self.base_lease_end) if lease_end is not None else self.base_lease_end
        deadline = None
        if eligible and lease_end is not None:
            quarter_start = date(lease_end.year, 1 + 3 * ((lease_end.month - 1) // 3), 1)
            if quarter_start != date.min:
                deadline = quarter_start - timedelta(days=1)
        object.__setattr__(self, 'lease_end', lease_end)
        object.__setattr__(self, 'change_deadline', deadline)
        object.__setattr__(self, 'is_phone', self.category == SMARTPHONE_CATEGORY and any(map(has_imei, self.serials)))

    @property
    def sod_serial(self):
        return self.serials[1]

    @property
    def sl_serial(self):
        return self.serials[0]

    @property
    def scanned_serial(self):
        return self.serials[2]


class StoreRecords:
    def __init__(self, records):
        self.records = tuple(records)
        by_status = {status: [] for status in STATUS_GROUPS}
        due = []
        missing_lease_end = []
        for record in self.records:
            group = 'Installed' if record.status == 'Released' else record.status
            if group in by_status:
                by_status[group].append(record)
            if record.lease_end is None:
                missing_lease_end.append(record)
            elif record.change_deadline is not None:
                due.append(record)
        self.by_status = {key: tuple(rows) for key, rows in by_status.items()}
        self.missing_lease_end = tuple(missing_lease_end)
        self.due = tuple(sorted(due, key=lambda record: record.change_deadline))
        self.deadlines = tuple(record.change_deadline for record in self.due)

    def groups(self, today, *, devices=True, phones=True, excluded_categories=frozenset()):
        last_day = today.replace(day=monthrange(today.year, today.month)[1])
        overdue = bisect_left(self.deadlines, today)
        month_end = bisect_right(self.deadlines, last_day)
        due, due_long_term = [], []
        for record in self.due[overdue:month_end]:
            (due_long_term if record.status == LONG_TERM_EXTENSION else due).append(record)
        groups = {**self.by_status, 'due': tuple(due), DUE_LONG_TERM: tuple(due_long_term), 'late': self.due[:overdue],
                  MISSING_LEASE_END: self.missing_lease_end, ALL_EQUIPMENT: self.records}
        all_types = devices and phones
        if all_types and not excluded_categories:
            return groups
        if not devices and not phones:
            return dict.fromkeys(groups, ())
        return {key: tuple(record for record in records if record.category not in excluded_categories
                           and (all_types or record.is_phone == phones))
                for key, records in groups.items()}


@dataclass(frozen=True, slots=True)
class EquipmentSnapshot:
    stores: dict[str, StoreRecords]
    row_count: int
    invalid_dates: int

    def records(self):
        for store in self.stores.values():
            yield from store.records


def import_checkpoint(stop):
    if stop.is_set():
        raise Cancelled()


def index_records(records, invalid_dates, stop):
    groups = defaultdict(list)
    row_count = 0
    for record in records:
        import_checkpoint(stop)
        groups[record.store].append(record)
        row_count += 1
    stores = {}
    for store, items in groups.items():
        import_checkpoint(stop)
        stores[store] = StoreRecords(items)
    import_checkpoint(stop)
    return EquipmentSnapshot(stores, row_count, invalid_dates)


def excel_date(value, kind, calendar_1904):
    if not value or kind == 'e':
        return None
    try:
        if kind == 'n':
            serial = floor(float(value))
            if serial < 0 or (not calendar_1904 and serial == 60):
                return None
            if calendar_1904:
                parsed = date(1904, 1, 1) + timedelta(days=serial)
            else:
                # Excel includes a fictitious leap day in 1900.
                parsed = date(1899, 12, 30) + timedelta(days=serial + int(0 < serial < 60))
        else:
            try:
                parsed = datetime.fromisoformat(value).date()
            except ValueError:
                parsed = datetime.strptime(value, '%d.%m.%Y').date()
    except (ValueError, OverflowError):
        return None
    return None if parsed.year == 1899 or parsed == date.min else parsed


def equipment_record(values, dates):
    details = {key: values.get(header, '') for header, key in EXPORT_DETAILS.items()}
    number = details['row_number']
    # Lp. is an Excel row ordinal. Other identifiers retain their original text.
    details['row_number'] = int(number) if len(number) <= 7 and number.isascii() and number.isdecimal() else None
    details['lease_start'] = dates.get(LEASE_START)
    return EquipmentRecord(device=values[DEVICE], store=values.get(STORE, ''), category=values.get(CATEGORY, ''),
                           detailed_category=values.get(DETAILED_CATEGORY, ''), status=values[STATUS],
                           source_lease_end=dates[LEASE_END], base_lease_end=dates[BASE_END],
                           extended_lease_end=dates[EXTENDED_END],
                           serials=tuple(values.get(field, '') for field in SERIAL_FIELDS),
                           export_details=EquipmentExportDetails(**details))


def header_columns(row, shared):
    columns = {}
    duplicate = False
    for cell in row.findall(NS + 'c'):
        name, kind = cell_value(cell, shared)
        name = name.strip()
        if kind in ('formula', 'e') or name not in REQUIRED_FIELDS and name not in OPTIONAL_FIELDS:
            continue
        duplicate |= name in columns
        columns[name] = cell.attrib['r'].rstrip('0123456789')
    if duplicate and REQUIRED_FIELDS <= columns.keys():
        raise EquipmentImportError('header')
    return columns


def locate_sheet(book, shared, checkpoint):
    matches = []
    for name in worksheets(book):
        checkpoint()
        with closing(worksheet_rows(book, name)) as rows:
            header = next(rows, None)
            if header is not None:
                columns = header_columns(header, shared)
                if REQUIRED_FIELDS <= columns.keys():
                    matches.append((name, {col: field for field, col in columns.items()}))
    if len(matches) != 1:
        raise EquipmentImportError('ambiguous_sheet' if matches else 'header')
    return matches[0]


def load_equipment(path, stop, log, *, expected_rows=None):
    def checkpoint():
        import_checkpoint(stop)

    invalid_dates = 0
    records, devices = [], set()
    try:
        with ZipFile(path) as book:
            shared = shared_strings(book, checkpoint)
            calendar_1904 = uses_1904_calendar(book)
            sheet, columns = locate_sheet(book, shared, checkpoint)
            if expected_rows is not None and not OPTIONAL_FIELDS.issubset(columns.values()):
                raise EquipmentImportError('header')
            log.record('equipment_import', equipment_stage='rows',
                       equipment_detailed_category_available=DETAILED_CATEGORY in columns.values(),
                       equipment_sod_serial_available=SOD_SERIAL in columns.values(),
                       equipment_extra_columns_available=len(EXPORT_DETAILS.keys() & set(columns.values())))
            date_fields = (*DATE_FIELDS, LEASE_START)
            with closing(worksheet_rows(book, sheet)) as rows:
                next(rows, None)
                for row in rows:
                    checkpoint()
                    kinds, values = {}, {}
                    for cell in row.findall(NS + 'c'):
                        field = columns.get(cell.attrib['r'].rstrip('0123456789'))
                        if field is None:
                            continue
                        value, kind = cell_value(cell, shared)
                        if field in date_fields and cell.get('t') == 'e':
                            kind = 'e'
                        elif kind in ('formula', 'e'):
                            if field in EXPORT_DETAILS:
                                continue
                            raise EquipmentImportError('cell')
                        kinds[field], values[field] = kind, value.strip()
                    if not values.get(DEVICE) and not any(value for field, value in values.items()
                                                          if field not in EXPORT_DETAILS):
                        continue
                    if not values.get(DEVICE) or not values.get(STATUS):
                        raise EquipmentImportError('record')
                    device = values[DEVICE]
                    if device in devices:
                        raise EquipmentImportError('duplicate_device')
                    devices.add(device)
                    dates = {field: excel_date(values.get(field, ''), kinds.get(field), calendar_1904)
                             for field in date_fields}
                    invalid_dates += sum(bool(values.get(field)) and parsed is None for field, parsed in dates.items())
                    records.append(equipment_record(values, dates))
        if expected_rows is not None:
            log.record('equipment_import', equipment_stage='sod_parse', row_count=len(records),
                       sod_expected_rows=expected_rows, outcome='returned' if len(records) == expected_rows > 0 else 'error')
            if not expected_rows:
                raise EquipmentImportError('sod_empty')
            if len(records) != expected_rows:
                raise EquipmentImportError('sod_count')
        snapshot = index_records(records, invalid_dates, stop)
        log.record('equipment_import', equipment_stage='index', row_count=snapshot.row_count,
                   group_count=len(snapshot.stores),
                   invalid_lease_dates=invalid_dates,
                   missing_lease_end_rows=sum(len(store.missing_lease_end) for store in snapshot.stores.values()))
        return snapshot
    except EquipmentImportError:
        raise
    except WorkbookSizeError:
        raise EquipmentImportError('size') from None
    except OSError:
        raise EquipmentImportError('access') from None
    except (BadZipFile, ParseError, KeyError, ValueError, IndexError, NotImplementedError, RuntimeError):
        raise EquipmentImportError('format') from None
