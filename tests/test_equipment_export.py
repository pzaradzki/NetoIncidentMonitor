import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from neto_incident_monitor.equipment_data import EquipmentExportDetails, EquipmentRecord, load_equipment
from neto_incident_monitor.equipment_export import export_equipment, write_sod_workbook
from neto_incident_monitor.read_errors import Cancelled
from neto_incident_monitor.xlsx_rows import NS, WorkbookSizeError, cell_value, worksheet_rows


def equipment():
    return EquipmentRecord(
        'sample-02', 'S0002', 'Monitor', 'LCD & LED', 'Installed',
        date(2027, 3, 5), date(2026, 12, 31), None,
        ('000021', '000056', '=literal'),
        EquipmentExportDetails(12, '000004', date(2020, 5, 1), 'synthetic-user', 'synthetic-ldap',
                               'Recepcja <A>', '0000007', 'Właściciel testowy'),
    )


class EquipmentExportTests(unittest.TestCase):
    def test_sod_layout_and_round_trip_keep_typed_values_and_record_order(self):
        first = equipment()
        second = replace(first, device='sample-01', store='', export_details=None)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'widok.xlsx'
            self.assertEqual(export_equipment(path, (first, second), Event()), 2)
            with ZipFile(path) as book:
                self.assertIsNone(book.testzip())
                workbook = ET.fromstring(book.read('xl/workbook.xml'))
                self.assertEqual(workbook.find(f'{NS}sheets/{NS}sheet').get('name'), '-')
                sheet = 'xl/worksheets/sheet1.xml'
                root = ET.fromstring(book.read(sheet))
                self.assertEqual(root.find(NS + 'dimension').get('ref'), 'A1:S3')
                widths = tuple(col.get('width') for col in root.find(NS + 'cols'))
                self.assertEqual((len(widths), widths[0], widths[16]), (19, '5.89453125', '128.05078125'))
                rows = list(worksheet_rows(book, sheet))
                header = rows[0].findall(NS + 'c')
                self.assertEqual(tuple(cell_value(cell, [])[0] for cell in header), (
                    'Lp.', 'lokalizacja_fiz', 'id_urządzenia_sod', 'asset_id_sl', 'asset_status', 'kat_sprzetu_sl',
                    'kat_szczeg_sl', 'nr_seryjny_sl', 'nr_seryjny_sod', 'nr_seryjny_skanowany', 'koniec_leasingu',
                    'poczatek_leasingu', 'data_zakonczenia_podstawowego_okresu_leasingu',
                    'data_zakonczenia_przedluzonego_okresu_leasingu', 'pracownik_login', 'pracownik_ldap',
                    'lokalizacja_szczegolowa', 'nr_zamowienia', 'wlasciciel_sprzetu',
                ))
                self.assertTrue(all(cell.get('s') == '1' for cell in header))
                cells = {cell.get('r'): cell for cell in rows[1].findall(NS + 'c')}
                self.assertEqual(cell_value(cells['A2'], []), ('12', 'n'))
                self.assertEqual(cell_value(cells['I2'], []), ('000056', 'inlineStr'))
                self.assertEqual(cell_value(cells['J2'], []), ('=literal', 'inlineStr'))
                self.assertEqual((cells['K2'].get('s'), cells['K2'].get('t')), ('2', 'n'))
                self.assertFalse(root.findall(f'.//{NS}f'))

            restored = tuple(load_equipment(path, Event(), Mock()).records())
            self.assertEqual(restored[0], first)
            self.assertEqual(restored[0].export_details.row_number, 12)
            self.assertEqual(restored[1].device, second.device)
            self.assertEqual(restored[1].store, '')
            self.assertIsNone(restored[1].export_details.row_number)
            self.assertEqual(restored[1].export_details.asset_id_sl, '')

    def test_empty_export_can_be_reimported_and_the_row_limit_is_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pusty.xlsx'
            self.assertEqual(export_equipment(path, (), Event()), 0)
            self.assertEqual(load_equipment(path, Event(), Mock()).row_count, 0)
            with patch('neto_incident_monitor.equipment_export.MAX_EXCEL_ROWS', 2):
                with self.assertRaises(WorkbookSizeError):
                    write_sod_workbook(None, (equipment(), equipment()), Event())

    def test_failure_and_cancellation_preserve_destination_and_remove_temporary_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'istniejacy.xlsx'
            path.write_bytes(b'previous-content')
            with patch('neto_incident_monitor.equipment_export.os.replace', side_effect=PermissionError):
                with self.assertRaises(PermissionError):
                    export_equipment(path, (equipment(),), Event())
            self.assertEqual(path.read_bytes(), b'previous-content')
            self.assertEqual(list(path.parent.iterdir()), [path])

            stop = Event()

            def cancel_after_write(stream, records, flag):
                result = write_sod_workbook(stream, records, flag)
                flag.set()
                return result

            with patch('neto_incident_monitor.equipment_export.write_sod_workbook', side_effect=cancel_after_write):
                with self.assertRaises(Cancelled):
                    export_equipment(path, (equipment(),), stop)
            self.assertEqual(path.read_bytes(), b'previous-content')
            self.assertEqual(list(path.parent.iterdir()), [path])
