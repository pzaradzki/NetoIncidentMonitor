"""Ordering and filtering of the equipment table's current group."""
from dataclasses import dataclass
from datetime import date

from neto_incident_monitor.equipment_data import EXPORT_DETAILS


@dataclass(frozen=True, slots=True)
class EquipmentColumn:
    title: str
    kind: str
    description: str = ''

    @property
    def filterable(self):
        return self.kind in ('status', 'category', 'date')


TABLE_COLUMNS = {
    'store': EquipmentColumn('Lokalizacja', 'category'),
    'status': EquipmentColumn('Status', 'status'),
    'detailed_category': EquipmentColumn('Kategoria szczegółowa', 'category'),
    'category': EquipmentColumn('Kategoria sprzętu', 'category'),
    'sod_serial': EquipmentColumn('Numer seryjny (SOD)', 'serial'),
    'source_lease_end': EquipmentColumn('Koniec leasingu', 'date', 'Koniec leasingu'),
    'base_lease_end': EquipmentColumn('Pierwotna data', 'date', 'Data zakończenia podstawowego okresu leasingu'),
    'extended_lease_end': EquipmentColumn('Przedłużona data', 'date', 'Data zakończenia przedłużonego okresu leasingu'),
    'comment': EquipmentColumn('Komentarz', 'comment', 'Kliknij dwukrotnie komórkę lub użyj F2, aby edytować.'),
}
DEFAULT_COLUMNS = tuple(TABLE_COLUMNS)
TABLE_COLUMNS.update({
    'device': EquipmentColumn('ID SOD', 'serial', 'Identyfikator urządzenia SOD'),
    'sl_serial': EquipmentColumn('Numer seryjny (SL)', 'serial'),
    'scanned_serial': EquipmentColumn('Numer seryjny skanowany', 'serial'),
    'lease_end': EquipmentColumn('Data leasingu do zliczeń', 'date', 'Data końca leasingu używana przez kafelki'),
    'change_deadline': EquipmentColumn('Termin zmiany statusu', 'date'),
    'row_number': EquipmentColumn('Lp.', 'number', 'Liczba porządkowa z eksportu SOD'),
    'asset_id_sl': EquipmentColumn('Asset ID', 'serial', 'Identyfikator zasobu SL'),
    'lease_start': EquipmentColumn('Początek leasingu', 'date'),
    'employee_login': EquipmentColumn('Login pracownika', 'serial'),
    'employee_ldap': EquipmentColumn('LDAP pracownika', 'serial'),
    'detailed_location': EquipmentColumn('Lokalizacja szczegółowa', 'category'),
    'order_number': EquipmentColumn('Numer zamówienia', 'serial'),
    'owner': EquipmentColumn('Właściciel sprzętu', 'category'),
})
EXPORT_KEYS = frozenset(EXPORT_DETAILS.values())


def column_value(record, column):
    if column in EXPORT_KEYS:
        missing = None if TABLE_COLUMNS[column].kind in ('date', 'number') else ''
        return getattr(record.export_details, column, missing)
    return getattr(record, column)


def date_text(value: date) -> str:
    return f'{value.day:02d}.{value.month:02d}.{value.year:04d}'


def cell_text(record, column, comments, *, single_line=False):
    if column == 'comment':
        value = comments.get(record.device, '')
        return ' '.join(value.splitlines()) if single_line else value
    value = column_value(record, column)
    if value is None:
        return ''
    return date_text(value) if TABLE_COLUMNS[column].kind == 'date' else str(value)


class EquipmentTableState:
    def __init__(self):
        self.sort_column = None
        self.descending = False
        self.excluded_categories = {}
        self.date_ranges = {}

    def set_filter(self, column, selection):
        if TABLE_COLUMNS[column].kind == 'date':
            filters = self.date_ranges
        else:
            filters = self.excluded_categories
        if selection is None:
            filters.pop(column, None)
        else:
            filters[column] = selection

    def has_filter(self, column):
        return column in self.excluded_categories or column in self.date_ranges

    def select(self, records, *, comments=None, query='', columns=DEFAULT_COLUMNS):
        comments = comments if comments is not None else {}
        query = query.strip().casefold()
        if self.excluded_categories or self.date_ranges or query:
            matching = []
            for record in records:
                if any(column_value(record, column) in excluded
                       for column, excluded in self.excluded_categories.items()):
                    continue
                for column, (start, end) in self.date_ranges.items():
                    value = column_value(record, column)
                    if value is None or (start is not None and value < start) or (end is not None and value > end):
                        break
                else:
                    if not query or any(query in cell_text(record, column, comments, single_line=True).casefold()
                                        for column in columns):
                        matching.append(record)
            records = tuple(matching)
        if self.sort_column is None:
            return records

        if self.sort_column == 'comment':
            def get(record):
                return comments.get(record.device, '')
        else:
            def get(record):
                return column_value(record, self.sort_column)
        textual = TABLE_COLUMNS[self.sort_column].kind not in ('date', 'number')
        populated, missing = [], []
        for record in records:
            value = get(record)
            if value is not None and value != '':
                populated.append((value.casefold() if textual else value, record))
            else:
                missing.append(record)
        populated.sort(key=lambda pair: pair[0], reverse=self.descending)
        return tuple(record for _, record in populated) + tuple(missing)
