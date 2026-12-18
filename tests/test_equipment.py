import gc
import json
import sqlite3
import tempfile
import tkinter as tk
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import Mock, patch
from xml.sax.saxutils import escape
from zipfile import ZipFile

from neto_incident_monitor import equipment_data as data
from neto_incident_monitor import equipment_ui as ui
from neto_incident_monitor.read_errors import Cancelled
from neto_incident_monitor.tree_column_drag import column_at


MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
FIELDS = (data.STORE, data.DEVICE, data.STATUS, data.CATEGORY, *data.DATE_FIELDS, *data.SERIAL_FIELDS)
ADDITIONAL_HEADERS = ('Lp.', 'asset_id_sl', 'poczatek_leasingu', 'pracownik_login', 'pracownik_ldap',
                      'lokalizacja_szczegolowa', 'nr_zamowienia', 'wlasciciel_sprzetu')
SYNTHETIC_IMEI = '123456789012347'


def write_book(path, records, *, calendar_1904=False, fields=FIELDS):
    lines = []
    for index, values in enumerate([fields, *records], 1):
        cells = []
        for offset, value in enumerate(values):
            address = f'{chr(ord("A") + offset)}{index}'
            if isinstance(value, int):
                cells.append(f'<c r="{address}" s="1"><v>{value}</v></c>')
            elif value == '#VALUE!':
                cells.append(f'<c r="{address}" t="e"><f>DATEVALUE("invalid")</f><v>#VALUE!</v></c>')
            elif value is not None:
                cells.append(f'<c r="{address}" t="inlineStr"><is><t>{escape(value)}</t></is></c>')
        lines.append(f'<row r="{index}">{"".join(cells)}</row>')
    with ZipFile(path, 'w') as book:
        book.writestr('xl/workbook.xml', f'<workbook xmlns="{MAIN}"><workbookPr date1904="{int(calendar_1904)}"/></workbook>')
        book.writestr('xl/worksheets/sheet1.xml', f'<worksheet xmlns="{MAIN}"><sheetData>{"".join(lines)}</sheetData></worksheet>')
    return path


def row(device, status, *, store='Sklep testowy', category='Monitor', end=None, base=None, extended=None):
    return store, device, status, category, end, base, extended


def import_action(window, text):
    content, = window.import_confirmation.winfo_children()
    actions = content.winfo_children()[-1]
    return next(button for button in actions.winfo_children() if button.text == text)


class EquipmentDataTests(unittest.TestCase):
    def test_device_types_filter_status_and_lease_groups(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_book(Path(directory) / 'equipment.xlsx', [
                (*row('phone-released', 'Released', category='Smartphone', end='2027-03-15'), None, SYNTHETIC_IMEI),
                row('device-installed', 'Installed', end='2026-11-15'),
                (*row('phone-no-date', 'To order', category='Smartphone'), None, None, f'IMEI: {SYNTHETIC_IMEI}'),
                row('blank-category', 'Return', category=None),
                row('scanner-no-sn', 'No device on site', category='Smartphone'),
            ])
            store = data.load_equipment(path, Event(), Mock()).stores['Sklep testowy']
            today = date(2026, 12, 10)
            all_groups = store.groups(today)
            phone_groups = store.groups(today, devices=False)
            device_groups = store.groups(today, phones=False)
            no_groups = store.groups(today, devices=False, phones=False)
            for key, records in all_groups.items():
                with self.subTest(group=key):
                    self.assertEqual(len(records), len(phone_groups[key]) + len(device_groups[key]))
                    self.assertFalse(no_groups[key])

            def ids(groups, key):
                return tuple(record.device for record in groups[key])

            self.assertEqual(ids(all_groups, 'Installed'), ('phone-released', 'device-installed'))
            self.assertEqual(ids(phone_groups, 'Installed'), ('phone-released',))
            self.assertEqual(ids(device_groups, 'Installed'), ('device-installed',))
            self.assertEqual(ids(phone_groups, 'due'), ('phone-released',))
            self.assertEqual(ids(device_groups, 'late'), ('device-installed',))
            self.assertEqual(ids(phone_groups, data.MISSING_LEASE_END), ('phone-no-date',))
            self.assertEqual(ids(device_groups, data.MISSING_LEASE_END), ('blank-category', 'scanner-no-sn'))
            self.assertIs(all_groups[data.ALL_EQUIPMENT], store.records)
            self.assertEqual(ids(phone_groups, data.ALL_EQUIPMENT), ('phone-released', 'phone-no-date'))
            self.assertEqual(ids(device_groups, data.ALL_EQUIPMENT), ('device-installed', 'blank-category', 'scanner-no-sn'))
            self.assertEqual(ids(store.groups(today, excluded_categories={'Smartphone'}), data.ALL_EQUIPMENT),
                             ('device-installed', 'blank-category'))
            self.assertEqual(store.groups(today, devices=False, excluded_categories={'Smartphone'}), no_groups)
            self.assertEqual(ids(store.groups(today, excluded_categories={''}), data.MISSING_LEASE_END),
                             ('phone-no-date', 'scanner-no-sn'))

    def test_imei_checks_digit_count_boundaries_and_checksum(self):
        self.assertTrue(data.has_imei(SYNTHETIC_IMEI))
        self.assertTrue(data.has_imei(f'IMEI: {SYNTHETIC_IMEI} / 123'))
        for value in ('', '000000000000000', '123456789012348', SYNTHETIC_IMEI[:-1],
                      f'SN{SYNTHETIC_IMEI}', SYNTHETIC_IMEI + '0'):
            with self.subTest(value=value):
                self.assertFalse(data.has_imei(value))

    def test_varying_lease_fields_and_status_deadline_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_book(Path(directory) / 'equipment.xlsx', [
                row('earlier-base', 'Installed', end='2027-08-12', base='2027-05-12'),
                row('earlier-end', 'Released', end='2027-05-12', base='2027-08-12'),
                row('same-dates', 'Installed', end='2027-06-20', base='2027-06-20'),
                row('base-only', 'Released', end='1899-12-29', base='2027-05-12'),
                row('end-only', 'Installed', end='2027-05-12'),
                row('extension', 'Long-term extension', end='2027-08-12', extended='2027-02-12'),
                row('no-extension', 'Long-term extension', end='2027-05-12'),
                row('no-dates', 'Released'),
                row('exchanged', 'Exchange & return', end='2027-05-12'),
                row('return', 'Return', store=None),
            ])
            result = data.load_equipment(path, Event(), Mock())
            self.assertEqual(result.row_count, 10)
            self.assertEqual(result.invalid_dates, 1)
            store = result.stores['Sklep testowy']

            def get_groups(day):
                return {key: {record.device for record in items} for key, items in store.groups(day).items()}

            december = get_groups(date(2026, 12, 1))
            self.assertEqual(december['due'], set())
            self.assertEqual(december[data.DUE_LONG_TERM], {'extension'})
            self.assertEqual(get_groups(date(2027, 1, 1))['late'], {'extension'})
            self.assertEqual(get_groups(date(2027, 2, 28))['due'], set())
            march = {'earlier-base', 'earlier-end', 'same-dates', 'base-only', 'end-only'}
            self.assertEqual(get_groups(date(2027, 3, 1))['due'], march)
            self.assertEqual(get_groups(date(2027, 3, 31))['due'], march)
            self.assertEqual(get_groups(date(2027, 4, 1))['late'], march | {'extension'})
            self.assertEqual(get_groups(date(2027, 4, 1))['Exchange & return'], {'exchanged'})
            self.assertEqual(get_groups(date(2027, 4, 1))[data.MISSING_LEASE_END], {'no-extension', 'no-dates'})
            self.assertEqual(result.stores[''].groups(date.today())['Return'][0].device, 'return')

    def test_missing_lease_end_uses_effective_date_and_keeps_rows_with_excel_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_book(Path(directory) / 'equipment.xlsx', [
                row('excel-error', 'Installed', end='#VALUE!'),
                row('valid-base', 'Installed', end='#VALUE!', base='2027-03-01'),
                row('bad-text', 'Released', end='31.02.2027'),
                row('old-placeholder', 'Return', end='1899-12-31'),
                row('negative-serial', 'Return', end=-365),
                row('excel-leap-day', 'To order', end=60),
                row('valid-extension', 'Long-term extension', end='#VALUE!', extended='2027-03-01'),
                row('bad-extension', 'Long-term extension', end='2027-03-01', extended='#VALUE!'),
                row('valid-to-order', 'To order', end='2027-03-01'),
            ])
            log = Mock()
            snapshot = data.load_equipment(path, Event(), log)
            groups = snapshot.stores['Sklep testowy'].groups(date(2026, 12, 15))
            self.assertEqual({record.device for record in groups[data.MISSING_LEASE_END]},
                             {'excel-error', 'bad-text', 'old-placeholder', 'negative-serial',
                              'excel-leap-day', 'bad-extension'})
            self.assertEqual({record.device for record in groups['due']}, {'valid-base'})
            self.assertEqual({record.device for record in groups[data.DUE_LONG_TERM]}, {'valid-extension'})
            self.assertEqual({record.device for record in groups['To order']}, {'excel-leap-day', 'valid-to-order'})
            log.record.assert_called_with('equipment_import', equipment_stage='index', row_count=9,
                                          group_count=1, invalid_lease_dates=8, missing_lease_end_rows=6)

    def test_serials_keep_raw_numbers_and_excel_calendar_applies_only_to_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            base = row('synthetic-device', 'Installed', end=45000)
            path = write_book(Path(directory) / 'equipment.xlsx', [base + (239847365, '0000123', '001B')],
                              calendar_1904=True)
            record = data.load_equipment(path, Event(), Mock()).stores['Sklep testowy'].records[0]
            self.assertEqual(record.serials, ('239847365', '0000123', '001B'))
            self.assertEqual(record.lease_end, date(2027, 3, 16))

    def test_invalid_workbook_contract_and_cancellation(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            malformed = folder / 'invalid.xlsx'
            malformed.write_bytes(b'synthetic content')
            wrong_header = write_book(folder / 'wrong-header.xlsx', [], fields=('Not a store export',))
            bad_row = write_book(folder / 'missing-id.xlsx', [row(None, 'Installed')])
            bad_status = write_book(folder / 'bad-status.xlsx', [row('test-id', '#VALUE!')])
            duplicate = write_book(folder / 'duplicate.xlsx', [
                row('test-id', 'Installed'), row('test-id', 'Released', store='Inna placówka'),
            ])
            for path, reason in ((malformed, 'format'), (wrong_header, 'header'), (bad_row, 'record'),
                                 (bad_status, 'cell'), (duplicate, 'duplicate_device')):
                with self.subTest(reason=reason), self.assertRaisesRegex(data.EquipmentImportError, reason):
                    data.load_equipment(path, Event(), Mock())
            stop = Event()
            stop.set()
            with self.assertRaises(Cancelled):
                data.load_equipment(bad_row, stop, Mock())


class EquipmentWindowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database_path = Path(directory.name) / 'equipment.sqlite3'

    def tearDown(self):
        # Collect destroyed Tk fixtures here so a later import thread cannot finalize them.
        gc.collect()

    def wait_for(self, root, condition):
        deadline = monotonic() + 5
        while not condition() and monotonic() < deadline:
            root.update()
            sleep(.01)
        root.update()
        self.assertTrue(condition())
        # A completed operation can destroy a dialog. Collect its Tk objects
        # here, before a later operation starts another worker thread.
        gc.collect()

    def open_window(self, root):
        window = ui.EquipmentWindow(root, database_path=self.database_path)
        self.wait_for(root, lambda: window.stop_import is None)
        return window

    def test_sod_preview_cancel_retry_and_manual_import_are_independent(self):
        from io import BytesIO
        root = tk.Tk()
        root.withdraw()
        path = write_book(self.database_path.with_suffix('.xlsx'), [row('one', 'Installed')],
                          fields=(*FIELDS, data.DETAILED_CATEGORY, *ADDITIONAL_HEADERS))
        try:
            window = self.open_window(root)
            window.download_sod = Mock(side_effect=lambda *_: (BytesIO(path.read_bytes()), 1))
            window.sync_controls()
            window.sod_button.invoke()
            self.assertFalse(window.import_button.enabled)
            self.wait_for(root, lambda: window.prepared_import is not None)
            self.assertIsNone(window.snapshot)
            import_action(window, 'Anuluj').invoke()
            self.assertIsNone(window.repository.load(Event()))
            window.download_sod.side_effect = lambda *_: (BytesIO(path.read_bytes()), 2)
            window.sod_button.invoke()
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertIn('Liczba urządzeń', window.error.cget('text'))
            self.assertIsNone(window.prepared_import)
            self.assertTrue(window.import_button.enabled)
            window.start_import(path)
            self.confirm_preview(root, window)
            self.assertEqual(window.snapshot.row_count, 1)

            def waiting(stop, results, log):
                from neto_incident_monitor.sod_report import MESSAGES
                results.put(('progress', MESSAGES['sod_manual'], None, log))
                stop.wait(3)
                raise Cancelled()

            window.download_sod.side_effect = waiting
            window.sod_button.invoke()
            self.wait_for(root, lambda: 'ADEO' in window.file_state.get())
            self.assertFalse(window.import_button.enabled)
            window.sod_button.invoke()
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.snapshot.row_count, 1)
            self.assertTrue(window.sod_button.enabled)
            window.sod_button.invoke()
            window.request_close()
            self.wait_for(root, lambda: not window.winfo_exists())
        finally:
            root.destroy()

    def test_equipment_size_survives_close_and_restart_independently_of_main_window(self):
        from neto_incident_monitor import config_io, runtime_paths
        from neto_incident_monitor.app import App

        root = tk.Tk()
        root.withdraw()
        config = self.database_path.with_name('config.json')
        main = {'geometry': '1120x680+12+30', 'maximized': False}
        config.write_text(json.dumps({'window_layout': main}), encoding='utf-8')

        def reopen():
            app.show_equipment()
            window = app.equipment_window
            self.wait_for(root, lambda: window.stop_import is None)
            return window

        try:
            with patch.object(config_io, 'CONFIG', config), patch.object(runtime_paths, 'DATA', config.parent):
                app = App.__new__(App)
                app.root, app.quitting, app.equipment_window = root, False, None
                app.window_save_timer = None
                app.window_layout, app.saved_window_layout = dict(main), dict(main)
                window = reopen()
                window.geometry('961x673')
                root.update()
                window.request_close()
                window = reopen()
                self.assertEqual((window.winfo_width(), window.winfo_height()), (961, 673))
                window.state('zoomed')
                self.wait_for(root, lambda: window.state() == 'zoomed' and app.window_save_timer is None)
                window.request_close()
                saved = config_io.read_json(config, {})['window_layout']
                self.assertEqual(saved, dict(main, equipment={'width': 961, 'height': 673, 'maximized': True}))
                app.window_layout = saved
                window = reopen()
                self.assertEqual(window.state(), 'zoomed')
                window.state('normal')
                self.wait_for(root, lambda: not app.window_layout['equipment']['maximized'])
                self.assertEqual((window.winfo_width(), window.winfo_height()), (961, 673))
                window.iconify()
                root.update()
                window.request_close()
                self.wait_for(root, lambda: app.window_save_timer is None)
                self.assertEqual(config_io.read_json(config, {})['window_layout']['equipment'],
                                 {'width': 961, 'height': 673, 'maximized': False})
        finally:
            root.destroy()

    def confirm_preview(self, root, window):
        self.wait_for(root, lambda: window.prepared_import is not None)
        import_action(window, 'Zatwierdź import').invoke()
        self.wait_for(root, lambda: window.stop_import is None)

    def test_drag_reorders_headers_without_sorting_and_persists_the_layout(self):
        path = write_book(self.database_path.with_name('drag.xlsx'), [
            row('synthetic-b', 'Installed', category='Z'), row('synthetic-a', 'Installed', category='A'),
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            window.select_tile((0, 0))
            window.sort_table('category')
            root.update()
            table = window.table
            original = table['displaycolumns']
            original_rows = table.get_children()

            def x_for(column):
                points = [x for x in range(5, table.winfo_width() - 5)
                          if table.identify_region(x, 10) == 'heading' and column_at(table, x) == column]
                self.assertTrue(points, column)
                return points[len(points) // 2]

            start, end = x_for('status'), x_for('category')
            table.event_generate('<ButtonPress-1>', x=start, y=10)
            table.event_generate('<B1-Motion>', x=end, y=10)
            root.update_idletasks()
            self.assertTrue(table.column_drop_marker.winfo_ismapped())
            table.event_generate('<ButtonRelease-1>', x=end, y=60)
            self.assertIsNone(window.stop_import)
            self.assertEqual(table['displaycolumns'], original)

            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                table.event_generate('<ButtonPress-1>', x=start, y=10)
                table.event_generate('<B1-Motion>', x=end, y=10)
                table.event_generate('<ButtonRelease-1>', x=end, y=10)
                self.wait_for(root, lambda: window.stop_import is None)
            ordered = ('store', 'detailed_category', 'category', 'status', *original[4:])
            self.assertEqual(table['displaycolumns'], ordered)
            self.assertFalse(table.column_drop_marker.winfo_ismapped())
            self.assertEqual(window.table_state.sort_column, 'category')
            self.assertEqual(table.get_children(), original_rows)
            self.assertEqual(table.set(original_rows[0], 'category'), 'A')
            events = [json.loads(log.getMessage()) for log in captured.records]
            changes = [event for event in events if event.get('equipment_table_action') == 'reorder_columns']
            self.assertEqual([event['outcome'] for event in changes], ['started', 'returned'])
            self.assertEqual(changes[0]['read_id'], changes[1]['read_id'])

            with patch('neto_incident_monitor.widgets.IncidentMenu.show', autospec=True) as show:
                x = x_for('category')
                table.event_generate('<ButtonPress-1>', x=x, y=10)
                table.event_generate('<ButtonRelease-1>', x=x, y=10)
                show.assert_called_once()
                show.call_args.args[0].destroy()

            with patch.object(window.repository, 'save_column_layout',
                              side_effect=data.EquipmentImportError('database_busy')):
                window.reorder_column('status', 'category')
                self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(table['displaycolumns'], ordered)
            self.assertIn('Nie zapisano kolejności kolumn', window.error.cget('text'))

            window.destroy()
            window = self.open_window(root)
            self.assertEqual(window.table['displaycolumns'], ordered)
            for enabled in (False, True):
                window.columns_button.invoke()
                window.columns_dialog.choices['category'].set(enabled)
                window.columns_dialog.apply_button.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
                expected = tuple(key for key in ordered if enabled or key != 'category')
                self.assertEqual(window.table['displaycolumns'], expected)
            window.columns_button.invoke()
            window.columns_dialog.defaults_button.invoke()
            window.columns_dialog.apply_button.invoke()
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.table['displaycolumns'], original)
        finally:
            root.destroy()

    def test_columns_dialog_defaults_applies_optional_values_and_remembers_selection(self):
        path = write_book(self.database_path.with_name('columns.xlsx'), [
            (*row('synthetic-id', 'Installed', end='2027-03-01'), 'SL-555', 'SOD-777', 'SCAN-999',
             12, '00042', '2023-02-15', 'synthetic-login', 'synthetic-ldap', 'Magazyn', '0012', 'Leasingodawca'),
        ], fields=(*FIELDS, *ADDITIONAL_HEADERS))
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            default = ('store', 'status', 'detailed_category', 'category', 'sod_serial', 'source_lease_end',
                       'base_lease_end', 'extended_lease_end', 'comment')
            self.assertEqual(window.table['displaycolumns'], default)
            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                window.start_import(path)
                self.confirm_preview(root, window)
            events = [json.loads(log.getMessage()) for log in captured.records]
            rows_event = next(event for event in events if event.get('equipment_stage') == 'rows')
            self.assertEqual(rows_event['equipment_extra_columns_available'], len(ADDITIONAL_HEADERS))
            for value in ('synthetic-login', 'synthetic-ldap'):
                self.assertNotIn(value, '\n'.join(captured.output))
            window.select_tile((0, 0))
            window.columns_button.invoke()
            dialog = window.columns_dialog
            self.assertEqual(tuple(key for key, choice in dialog.choices.items() if choice.get()), default)
            original_optional = ('device', 'sl_serial', 'scanned_serial', 'lease_end', 'change_deadline')
            extra_values = {'row_number': '12', 'asset_id_sl': '00042', 'lease_start': '15.02.2023',
                            'employee_login': 'synthetic-login', 'employee_ldap': 'synthetic-ldap',
                            'detailed_location': 'Magazyn', 'order_number': '0012', 'owner': 'Leasingodawca'}
            self.assertEqual(tuple(dialog.choices), (*default, *original_optional, *extra_values))
            for variable in dialog.choices.values():
                variable.set(False)
            dialog.apply_button.invoke()
            self.assertIn('co najmniej jedną kolumnę', dialog.message.cget('text'))
            visible = ('status', 'device', 'sl_serial', 'scanned_serial', 'change_deadline', *extra_values)
            for key in visible:
                dialog.choices[key].set(True)
            dialog.apply_button.invoke()
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.table['displaycolumns'], visible)
            item, = window.table.get_children()
            self.assertEqual(tuple(window.table.set(item, key) for key in visible),
                             ('Installed', 'synthetic-id', 'SL-555', 'SCAN-999', '31.12.2026', *extra_values.values()))
            window.destroy()
            window = self.open_window(root)
            self.assertEqual(window.table['displaycolumns'], visible)
            window.select_tile((0, 0))
            item, = window.table.get_children()
            self.assertEqual({key: window.table.set(item, key) for key in extra_values}, extra_values)
            window.columns_button.invoke()
            window.columns_dialog.defaults_button.invoke()
            window.columns_dialog.apply_button.invoke()
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.table['displaycolumns'], default)
        finally:
            root.destroy()

    def test_all_locations_includes_empty_respects_exclusions_and_survives_reload(self):
        path = write_book(self.database_path.with_name('all.xlsx'), [
            row('first', 'Installed', store='A'),
            row('second', 'Released', store='Wszystkie'),
            row('third', 'Return', store=''),
            row('excluded', 'Installed', store='B', category='Switch'),
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            picker = window.store
            self.assertEqual(picker.get(), 'A')
            self.assertEqual(picker.cget('values')[0], 'Wszystkie')
            self.assertIn('Wszystkie (lokalizacja)', picker.cget('values'))
            picker.open_popup()
            root.update()
            self.assertFalse(picker.tree.item('0', 'image'))
            picker.activate('0', pin=True)
            self.assertIsNone(window.stop_import)
            picker.activate('0')
            self.wait_for(root, lambda: window.stop_import is None)
            window.select_tile((0, 0))
            self.assertEqual({r.device for r in window.visible_rows}, {'first', 'second'})
            window.destroy()
            window = self.open_window(root)
            self.assertEqual(window.store.get(), 'Wszystkie')
            window.select_tile((1, 0))
            self.assertEqual({r.device for r in window.visible_rows}, {'first', 'second', 'third'})
            window.start_import(write_book(path, [row('replacement', 'Installed', store='C')]))
            self.confirm_preview(root, window)
            self.assertEqual(window.store.get(), 'Wszystkie')
            self.assertEqual([r.device for r in window.visible_rows], ['replacement'])
        finally:
            root.destroy()

    def test_location_stars_reorder_without_selecting_and_persist(self):
        path = write_book(self.database_path.with_name('pins.xlsx'), [
            row('synthetic-a', 'Installed', store='S0002'),
            row('synthetic-b', 'Installed', store='S0003'),
            row('synthetic-c', 'Return', store='S0004'),
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            window.select_tile((0, 0))
            window.store.event_generate('<Button-1>')
            root.update()
            picker = window.store
            self.assertIsNotNone(picker.popup)

            def click(key, *, pin=False):
                item = str(window.store_keys.index(key))
                x, y, width, height = picker.tree.bbox(item, '#0')
                offset = width - picker.star_images[True].width() // 2 if pin else width // 2
                picker.tree.event_generate('<Button-1>', x=x + offset, y=y + height // 2)
                root.update()

            click('S0004', pin=True)
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.store_keys, ('S0004', ui.ALL_STORES, 'S0002', 'S0003', ''))
            self.assertEqual(str(picker.tree.item('0', 'image')[0]), str(picker.star_images[True]))
            self.assertEqual(picker.get(), 'S0002')
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-a'])
            self.assertIsNone(window.repository.load(Event()).preferred_store)
            click('S0003', pin=True)
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.store_keys, ('S0003', 'S0004', ui.ALL_STORES, 'S0002', ''))
            click('S0004')
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertIsNone(picker.popup)
            self.assertEqual(picker.get(), 'S0004')
            window.destroy()

            window = self.open_window(root)
            picker = window.store
            self.assertEqual(window.store_keys, ('S0003', 'S0004', ui.ALL_STORES, 'S0002', ''))
            self.assertEqual(picker.get(), 'S0004')
            picker.open_popup()
            root.update()
            picker.tree.focus('0')
            picker.tree.event_generate('<space>')
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.store_keys, ('S0004', ui.ALL_STORES, 'S0002', 'S0003', ''))
            self.assertEqual(picker.get(), 'S0004')
            picker.tree.event_generate('<Escape>')
            self.assertIsNone(picker.popup)
            self.assertIsNone(root.grab_current())
            self.assertEqual(window.repository.load(Event()).pinned_stores, {'S0004'})
        finally:
            root.destroy()

    def test_search_accepts_input_after_selecting_a_location_from_the_popup(self):
        path = write_book(self.database_path.with_name('locations-search.xlsx'), [
            row('synthetic-a', 'Installed', store='Sklep A', category='Laptop'),
            row('synthetic-b', 'Installed', store='Sklep B', category='Monitor'),
            row('synthetic-c', 'Installed', store='Sklep B', category='Dysk'),
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            window.select_tile((0, 0))
            window.table.focus_force()
            root.update()
            picker = window.store
            picker.event_generate('<ButtonPress-1>', x=12, y=12)
            root.update()
            self.assertIsNotNone(picker.popup)
            x, y, _, height = picker.tree.bbox(str(window.store_keys.index('Sklep B')))
            picker.tree.event_generate('<ButtonPress-1>', x=x + 25, y=y + height // 2,
                                       rootx=picker.tree.winfo_rootx() + x + 25,
                                       rooty=picker.tree.winfo_rooty() + y + height // 2)
            self.assertIsNone(picker.popup)
            self.assertIsNone(root.grab_current())
            self.assertEqual(picker.get(), 'Sklep B')
            self.assertIsNotNone(window.stop_import)

            field = window.search_entry
            field.event_generate('<ButtonPress-1>', x=12, y=field.winfo_height() // 2)
            field.event_generate('<ButtonRelease-1>', x=12, y=field.winfo_height() // 2)
            root.update()
            self.assertIs(root.focus_displayof(), field)
            for key in 'mon':
                field.event_generate('<KeyPress>', keysym=key)
            self.wait_for(root, lambda: window.search_timer is None and window.stop_import is None)
            self.assertEqual(window.search_query.get(), 'mon')
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-b'])
        finally:
            root.destroy()

    def test_location_list_keeps_scroll_between_openings_and_when_toggling_pins(self):
        path = write_book(self.database_path.with_name('locations-scroll.xlsx'), [
            row(f'synthetic-{index}', 'Installed', store=f'S{index:04d}') for index in range(1, 41)
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            picker = window.store

            def open_picker():
                picker.open_popup()
                root.update()
                self.assertIsNotNone(picker.popup)

            def click_star(key):
                item = str(window.store_keys.index(key))
                x, y, width, height = picker.tree.bbox(item, '#0')
                picker.tree.event_generate('<Button-1>',
                                           x=x + width - picker.star_images[True].width() // 2, y=y + height // 2)
                self.wait_for(root, lambda: window.stop_import is None)

            open_picker()
            picker.tree.yview_moveto(.45)
            root.update()
            midway = picker.tree.yview()
            self.assertGreater(midway[0], 0)
            picker.tree.event_generate('<Escape>')
            self.assertIsNone(picker.popup)
            open_picker()
            self.assertEqual(picker.tree.yview(), midway)

            click_star('S0022')
            self.assertEqual(window.store_keys[0], 'S0022')
            self.assertEqual(picker.get(), 'S0001')
            self.assertEqual(picker.tree.yview(), midway)
            self.assertTrue(picker.tree.bbox(picker.tree.focus()))
            picker.close_popup()
            open_picker()
            self.assertEqual(picker.tree.yview(), midway)

            picker.tree.yview_moveto(0)
            root.update()
            at_top = picker.tree.yview()
            click_star('S0022')
            self.assertNotIn('S0022', window.pinned_stores)
            self.assertEqual(picker.tree.yview(), at_top)
        finally:
            root.destroy()

    def test_location_list_closes_on_outside_click_and_when_equipment_window_moves(self):
        path = write_book(self.database_path.with_name('locations-dismiss.xlsx'), [
            row(f'synthetic-{index}', 'Installed', store=f'S{index:04d}') for index in range(1, 21)
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            picker = window.store
            blank = tk.Frame(window)
            blank.place(relx=.5, rely=.9, width=30, height=20)

            def open_picker():
                picker.open_popup()
                root.update()
                self.assertIsNotNone(picker.popup)

            def click(widget, x, y):
                widget.event_generate('<ButtonPress-1>', x=x, y=y,
                                      rootx=widget.winfo_rootx() + x, rooty=widget.winfo_rooty() + y)
                root.update()

            def assert_closed():
                self.assertIsNone(picker.popup)
                self.assertIsNone(window.grab_current())
                self.assertEqual(picker.get(), 'S0001')

            open_picker()
            picker.tree.yview_moveto(.4)
            position = picker.tree.yview()
            click(blank, 10, 10)
            assert_closed()

            open_picker()
            self.assertEqual(picker.tree.yview(), position)
            item = str(round(position[0] * len(window.store_keys)))
            _, y, _, height = picker.tree.bbox(item)
            # A local grab can deliver a press outside the popup to its Treeview.
            click(picker.tree, -15, y + height // 2)
            assert_closed()

            open_picker()
            window.event_generate('<Configure>', width=window.winfo_width(), height=window.winfo_height())
            root.update()
            self.assertIsNotNone(picker.popup)
            x, y = window.winfo_x(), window.winfo_y()
            window.geometry(f'+{x + 25}+{y + 15}')
            self.wait_for(root, lambda: window.winfo_x() != x)
            assert_closed()

            open_picker()
            self.assertEqual(picker.tree.yview(), position)
        finally:
            root.destroy()

    def test_category_exclusions_are_global_and_persist_across_open_and_import(self):
        path = write_book(self.database_path.with_name('categories.xlsx'), [
            row('synthetic-laptop', 'Installed', category='Laptop'),
            row('synthetic-phone', 'Released', category='Smartphone'),
            row('synthetic-switch', 'Installed', category='Switch'),
            row('synthetic-access-point', 'Installed', category='Access Point'),
            row('other-phone', 'Installed', store='Z innej lokalizacji', category='Smartphone'),
            row('other-ap', 'To order', store='Z innej lokalizacji', category='Access Point'),
        ])
        subset = write_book(self.database_path.with_name('subset.xlsx'), [row('synthetic-laptop', 'Installed', category='Laptop')])
        empty = write_book(self.database_path.with_name('header.xlsx'), [])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            self.assertFalse(window.exclusions_button.enabled)
            window.exclusions_button.invoke()
            self.assertIsNone(window.exclusions_dialog)
            window.start_import(path)
            self.confirm_preview(root, window)
            self.assertTrue(window.exclusions_button.enabled)
            window.select_tile((0, 0))
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-laptop', 'synthetic-phone'])
            window.exclusions_button.invoke()
            dialog = window.exclusions_dialog
            self.assertEqual(set(dialog.values), {'Laptop', 'Smartphone', 'Access Point', 'Switch'})
            self.assertEqual(dialog.excluded, {'Switch', 'Access Point'})
            self.assertEqual([dialog.values[int(i)] for i in dialog.excluded_list.get_children()],
                             ['Access Point', 'Switch'])
            root.update()
            self.assertLess(dialog.list.winfo_rootx(), dialog.excluded_list.winfo_rootx())
            phone = str(dialog.values.index('Smartphone'))
            dialog.search_entry.insert(0, '  PHONE  ')
            self.assertEqual(dialog.list.get_children(), (phone,))
            root.update()
            _, y, _, height = dialog.list.bbox(phone)
            dialog.list.event_generate('<ButtonPress-1>', x=30, y=y + height // 2)
            dialog.list.event_generate('<ButtonRelease-1>', x=30, y=y + height // 2)
            dialog.search.set('LAP')
            self.assertEqual(dialog.list.get_children(), (str(dialog.values.index('Laptop')),))
            self.assertEqual(dialog.selection_count.cget('text'), 'Zaznaczono 3')
            self.assertIn(phone, dialog.excluded_list.get_children())
            dialog.search.set('bez dopasowania')
            self.assertFalse(dialog.list.get_children())
            self.assertEqual(dialog.no_matches.winfo_manager(), 'place')
            dialog.search.set('')
            self.assertEqual(len(dialog.list.get_children()), 1)
            self.assertEqual(str(dialog.excluded_list.item(phone, 'image')[0]), str(dialog.icons[True]))
            dialog.defaults_button.invoke()
            self.assertIn(phone, dialog.list.get_children())
            self.assertEqual(dialog.selection_count.cget('text'), 'Zaznaczono 2')
            dialog.toggle(phone)
            self.assertEqual(len(window.visible_rows), 2)
            dialog.cancel_button.invoke()
            self.assertIsNone(window.exclusions_dialog)
            # Release the cancelled Tk dialog on the UI thread before starting the save worker.
            del dialog
            gc.collect()
            self.assertEqual(window.repository.load(Event()).excluded_categories, {'Switch', 'Access Point'})

            window.exclusions_button.invoke()
            dialog = window.exclusions_dialog
            for item in dialog.excluded_list.get_children():
                root.update()
                _, y, _, height = dialog.excluded_list.bbox(item)
                dialog.excluded_list.event_generate('<ButtonPress-1>', x=30, y=y + height // 2)
                dialog.excluded_list.event_generate('<ButtonRelease-1>', x=30, y=y + height // 2)
            self.assertEqual(dialog.no_exclusions.winfo_manager(), 'place')
            dialog.toggle(phone)
            dialog.search.set('Laptop')
            self.assertNotIn(phone, dialog.list.get_children())
            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                dialog.apply_button.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
            self.assertNotIn('Smartphone', '\n'.join(captured.output))
            events = [json.loads(log.getMessage()) for log in captured.records]
            self.assertTrue(any(event.get('equipment_stage') == 'exclusions'
                                and event.get('equipment_exclusion_count') == 1
                                and event.get('outcome') == 'returned' for event in events))
            self.assertIsNone(window.exclusions_dialog)
            installed = window.tiles[0, 0]
            self.assertEqual(installed.itemcget(installed.number, 'text'), '3')
            self.assertEqual([record.device for record in window.visible_rows],
                             ['synthetic-laptop', 'synthetic-switch', 'synthetic-access-point'])
            window.devices_button.invoke()
            self.assertFalse(window.visible_rows)
            window.devices_button.invoke()
            window.store.current(window.store_keys.index('Z innej lokalizacji'))
            window.store.event_generate('<<ComboboxSelected>>')
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(installed.itemcget(installed.number, 'text'), '0')

            window.destroy()
            window = self.open_window(root)
            self.assertEqual(window.excluded_categories, {'Smartphone'})
            self.assertEqual(window.exclusions_button.text, 'Wykluczenia')
            self.assertEqual(window.exclusions_button.count, 1)
            window.start_import(subset)
            self.confirm_preview(root, window)
            self.assertEqual(window.excluded_categories, {'Smartphone'})
            window.exclusions_button.invoke()
            dialog = window.exclusions_dialog
            self.assertEqual(set(dialog.values), {'Laptop', 'Smartphone', 'Access Point', 'Switch'})
            self.assertEqual(dialog.excluded, {'Smartphone'})
            dialog.toggle(str(dialog.values.index('Smartphone')))
            with patch.object(window.repository, 'save_excluded_categories', side_effect=data.EquipmentImportError('database_busy')):
                dialog.apply_button.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
            self.assertIs(window.exclusions_dialog, dialog)
            self.assertFalse(dialog.excluded)
            self.assertIn('Nie zapisano', dialog.message.cget('text'))
            self.assertEqual(window.excluded_categories, {'Smartphone'})
            dialog.apply_button.invoke()
            window.request_close()
            self.wait_for(root, lambda: not window.winfo_exists())
            window = self.open_window(root)
            self.assertFalse(window.excluded_categories)
            window.start_import(empty)
            self.confirm_preview(root, window)
            self.assertFalse(window.exclusions_button.enabled)
        finally:
            root.destroy()

    def test_device_type_toggles_apply_to_tiles_and_rows_with_column_filters(self):
        path = write_book(self.database_path.with_name('device-types.xlsx'), [
            (*row('synthetic-device', 'Installed'), SYNTHETIC_IMEI),
            (*row('synthetic-phone', 'Released', category='Smartphone'), None, SYNTHETIC_IMEI),
            (*row('synthetic-return', 'Return', category='Smartphone'), None, '123456789012348'),
            (*row('synthetic-other-store', 'Installed', store='Z innej lokalizacji', category='Smartphone'), SYNTHETIC_IMEI),
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            window.select_tile((0, 0))
            installed = window.tiles[0, 0]
            returned = next(tile for tile in window.tiles.values() if tile.itemcget(tile.caption, 'text') == 'Return')
            self.assertTrue(window.devices_button.active)
            self.assertTrue(window.phones_button.active)
            self.assertEqual(installed.itemcget(installed.number, 'text'), '2')
            self.assertEqual(len(window.visible_rows), 2)

            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                window.devices_button.invoke()
            events = [event for item in captured.records
                      if (event := json.loads(item.getMessage()))['event'] == 'equipment_type_filter']
            self.assertEqual([event['outcome'] for event in events], ['started', 'returned'])
            self.assertFalse(events[-1]['equipment_include_devices'])
            self.assertTrue(events[-1]['equipment_include_phones'])
            self.assertEqual(events[-1]['row_count'], 1)
            self.assertNotIn('synthetic-phone', '\n'.join(captured.output))
            self.assertEqual(installed.itemcget(installed.number, 'text'), '1')
            self.assertEqual(returned.itemcget(returned.number, 'text'), '0')
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-phone'])
            window.apply_filter('status', frozenset({'Released'}))
            self.assertFalse(window.visible_rows)
            self.assertEqual(installed.itemcget(installed.number, 'text'), '1')

            window.phones_button.invoke()
            self.assertTrue(all(tile.itemcget(tile.number, 'text') == '0' for tile in window.tiles.values()))
            self.assertFalse(window.table.get_children())
            self.assertIn('Włącz Urządzenia lub Telefony', window.empty.cget('text'))

            window.devices_button.invoke()
            self.assertEqual(installed.itemcget(installed.number, 'text'), '1')
            self.assertEqual(returned.itemcget(returned.number, 'text'), '1')
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-device'])
            self.assertTrue(window.table_state.has_filter('status'))
            return_position = next(position for position, tile in window.tiles.items() if tile is returned)
            window.select_tile(return_position)
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-return'])
            window.select_tile((0, 0))
            window.store.current(window.store_keys.index('Z innej lokalizacji'))
            window.store.event_generate('<<ComboboxSelected>>')
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertFalse(window.phones_button.active)
            self.assertEqual(installed.itemcget(installed.number, 'text'), '0')
            window.phones_button.invoke()
            self.assertEqual(installed.itemcget(installed.number, 'text'), '1')
            self.assertEqual([record.device for record in window.visible_rows], ['synthetic-other-store'])
        finally:
            root.destroy()

    def test_comment_editor_and_selected_location_survive_reopening(self):
        path = write_book(self.database_path.with_name('locations.xlsx'), [
            row('synthetic-first', 'Installed', store='Sklep A'),
            row('synthetic-second', 'Installed', store='Sklep B'),
            row('synthetic-empty', 'Installed', store=None),
        ])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.confirm_preview(root, window)
            window.store.current(window.store_keys.index('Sklep B'))
            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                window.store.event_generate('<<ComboboxSelected>>')
                self.wait_for(root, lambda: window.stop_import is None)
                window.select_tile((0, 0))
                item, = window.table.get_children()
                window.table.focus(item)
                window.table.focus_force()
                root.update()
                window.table.event_generate('<F2>')
                editor = window.comment_dialog
                self.assertIsNotNone(editor)
                draft = 'Prywatna treść syntetyczna\nDrugi wiersz'
                editor.text.insert('1.0', draft)
                with patch.object(window.repository, 'save_comment', side_effect=data.EquipmentImportError('database_busy')):
                    editor.save_button.invoke()
                    self.wait_for(root, lambda: window.stop_import is None)
                self.assertIs(window.comment_dialog, editor)
                self.assertEqual(editor.text.get('1.0', 'end-1c'), draft)
                self.assertIn('Nie zapisano komentarza', editor.error.cget('text'))
                self.assertEqual(window.table.set(item, 'comment'), '—')
                editor.save_button.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
            logs = '\n'.join(captured.output)
            for private_value in ('Sklep B', 'synthetic-second', 'Prywatna treść syntetyczna'):
                self.assertNotIn(private_value, logs)
            events = [json.loads(log.getMessage()) for log in captured.records]
            outcomes = {(event.get('equipment_stage'), event.get('outcome')) for event in events
                        if event['event'] == 'equipment_edit'}
            self.assertEqual(outcomes, {('location', 'started'), ('location', 'returned'),
                                        ('comment', 'started'), ('comment', 'error'), ('comment', 'returned')})
            self.assertIsNone(window.comment_dialog)
            window.destroy()

            window = self.open_window(root)
            self.assertEqual(window.store.get(), 'Sklep B')
            window.select_tile((0, 0))
            item, = window.table.get_children()
            self.assertEqual(window.table.set(item, 'comment'), 'Prywatna treść syntetyczna Drugi wiersz')
            window.table.xview_moveto(1)
            root.update()
            x, y, width, height = window.table.bbox(item, 'comment')
            window.double_click_comment(SimpleNamespace(x=x + width // 2, y=y + height // 2))
            editor = window.comment_dialog
            self.assertEqual(editor.text.get('1.0', 'end-1c'), draft)
            editor.text.delete('1.0', 'end')
            editor.cancel_button.invoke()
            self.assertEqual(window.repository.load(Event()).comments, {'synthetic-second': draft})
            window.edit_comment(item)
            window.comment_dialog.text.delete('1.0', 'end')
            window.comment_dialog.save_button.invoke()
            self.wait_for(root, lambda: window.stop_import is None)
            self.assertEqual(window.repository.load(Event()).comments, {})
            window.store.current(window.store_keys.index(''))
            window.store.event_generate('<<ComboboxSelected>>')
            window.request_close()
            self.wait_for(root, lambda: not window.winfo_exists())
            window = self.open_window(root)
            self.assertEqual(window.store.get(), 'Puste')
        finally:
            root.destroy()

    def test_location_falls_back_when_absent_and_returns_with_the_next_import(self):
        complete = write_book(self.database_path.with_name('both.xlsx'), [
            row('synthetic-a', 'Installed', store='Sklep A'), row('synthetic-b', 'Installed', store='Sklep B'),
        ])
        subset = write_book(self.database_path.with_name('subset.xlsx'), [row('synthetic-a', 'Installed', store='Sklep A')])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(complete)
            self.confirm_preview(root, window)
            window.store.current(window.store_keys.index('Sklep B'))
            window.store.event_generate('<<ComboboxSelected>>')
            self.wait_for(root, lambda: window.stop_import is None)
            window.start_import(subset)
            self.confirm_preview(root, window)
            self.assertEqual(window.store.get(), 'Sklep A')
            window.destroy()
            window = self.open_window(root)
            self.assertEqual(window.store.get(), 'Sklep A')
            self.assertEqual(window.preferred_store, 'Sklep B')
            window.start_import(complete)
            self.confirm_preview(root, window)
            self.assertEqual(window.store.get(), 'Sklep B')
        finally:
            root.destroy()

    def test_preview_cancel_retry_and_restore_keeps_confirmed_data(self):
        first = write_book(self.database_path.with_name('first.xlsx'), [row('saved', 'Installed')])
        second = write_book(self.database_path.with_name('second.xlsx'), [row('incoming', 'To order')])
        empty = write_book(self.database_path.with_name('empty.xlsx'), [])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            self.assertEqual(window.file_state.get(), 'Brak zapisanego zestawu')
            window.start_import(first)
            self.wait_for(root, lambda: window.prepared_import is not None)
            self.assertFalse(self.database_path.exists())
            self.assertIsNone(window.snapshot)
            dialog = window.import_confirmation
            self.assertIsNone(dialog.grab_current())
            label = dialog.winfo_children()[0].winfo_children()[1]
            self.assertIn('Usunięte z zestawu · 0', label.cget('text'))
            self.assertIn('Zaktualizowane rekordy · 0', label.cget('text'))
            self.confirm_preview(root, window)
            saved = window.snapshot
            revision = window.revision

            for cancel in ('button', 'escape', 'close'):
                with self.subTest(cancel=cancel):
                    window.start_import(second)
                    self.wait_for(root, lambda: window.prepared_import is not None)
                    self.assertIs(window.snapshot, saved)
                    if cancel == 'button':
                        import_action(window, 'Anuluj').invoke()
                    elif cancel == 'escape':
                        window.import_confirmation.focus_force()
                        root.update()
                        window.import_confirmation.event_generate('<Escape>')
                    else:
                        dialog = window.import_confirmation
                        dialog.tk.call(dialog.protocol('WM_DELETE_WINDOW'))
                    self.assertIsNone(window.prepared_import)
                    self.assertEqual(window.repository.load(Event()).revision, revision)

            window.start_import(second)
            self.wait_for(root, lambda: window.prepared_import is not None)
            with patch.object(window.repository, 'rows', side_effect=sqlite3.OperationalError):
                self.confirm_preview(root, window)
            self.assertIs(window.snapshot, saved)
            self.assertIn('Nie udało się zapisać', window.error.cget('text'))
            self.assertEqual(window.repository.load(Event()).revision, revision)
            window.destroy()
            window = self.open_window(root)
            self.assertEqual([item.device for item in window.snapshot.records()], ['saved'])
            self.assertEqual(window.revision, revision)

            window.start_import(empty)
            self.wait_for(root, lambda: window.prepared_import is not None)
            label = window.import_confirmation.winfo_children()[0].winfo_children()[1]
            self.assertIn('Usunięte z zestawu · 1', label.cget('text'))
            self.assertIn('Zatwierdzenie zapisze pusty zestaw sprzętu.', label.cget('text'))
            self.confirm_preview(root, window)
            window.destroy()
            window = self.open_window(root)
            self.assertIsNotNone(window.snapshot)
            self.assertEqual(window.file_state.get(), 'Wczytano 0 rekordów')
        finally:
            root.destroy()

    def test_recomputed_preview_requires_new_confirmation_and_close_cancels_write(self):
        path = write_book(self.database_path.with_name('incoming.xlsx'),
                          [row('incoming-1', 'Installed'), row('incoming-2', 'Installed')])
        previous_path = write_book(self.database_path.with_name('previous.xlsx'), [row('older', 'Return')])
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            window.start_import(path)
            self.wait_for(root, lambda: window.prepared_import is not None)
            prior_snapshot = data.load_equipment(previous_path, Event(), Mock())
            other = window.repository
            saved = other.save(other.compare(prior_snapshot, Event()), Event())
            import_action(window, 'Zatwierdź import').invoke()
            self.wait_for(root, lambda: window.prepared_import is not None)
            self.assertEqual(window.prepared_import.removed, 1)
            self.assertEqual(window.revision, saved.revision)
            self.assertEqual(other.load(Event()).revision, saved.revision)
            label = window.import_confirmation.winfo_children()[0].winfo_children()[1]
            self.assertIn('Sprawdź przeliczone podsumowanie', label.cget('text'))

            inserting = Event()
            rows = other.rows

            def wait_during_write(snapshot, stop):
                entries = rows(snapshot, stop)
                yield next(entries)
                inserting.set()
                if not stop.wait(3):
                    raise AssertionError('The window did not request cancellation')
                yield from entries

            with patch.object(other, 'rows', side_effect=wait_during_write):
                import_action(window, 'Zatwierdź import').invoke()
                window.import_decision(True)
                self.wait_for(root, inserting.is_set)
                window.request_close()
                self.wait_for(root, lambda: not window.winfo_exists())
            self.assertEqual(other.load(Event()).revision, saved.revision)
        finally:
            root.destroy()

    def test_sod_guide_navigation_and_preference_before_first_import(self):
        from neto_incident_monitor.equipment_import_guide import REPORT_URL
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            with patch.object(ui.filedialog, 'askopenfilename', return_value='') as picker, \
                    patch('webbrowser.open', return_value=True) as browser:
                window.import_button.invoke()
                root.update()
                guide = window.import_guide
                self.assertTrue(guide.winfo_viewable())
                self.assertIsNone(root.grab_current())
                guide.checkbox.invoke()
                guide.finish()
                picker.assert_not_called()
                window.import_button.invoke()
                guide = window.import_guide
                self.assertFalse(guide.skip.get())
                guide.secondary.invoke()
                browser.assert_not_called()
                guide.open_report()
                browser.assert_called_once_with(REPORT_URL)
                guide.secondary.invoke()
                guide.checkbox.invoke()
                guide.secondary.invoke()
                root.update()
                center = (guide.winfo_rootx() + guide.winfo_width() // 2,
                          guide.winfo_rooty() + guide.winfo_height() // 2)
                for step in (2, 3, 4):
                    guide.primary.invoke()
                    root.update()
                    self.assertAlmostEqual(guide.winfo_rootx() + guide.winfo_width() // 2, center[0], delta=2)
                    self.assertAlmostEqual(guide.winfo_rooty() + guide.winfo_height() // 2, center[1], delta=2)
                    self.assertEqual(guide.page, step)
                    if step in (2, 3):
                        image, = [child for frame in guide.body.winfo_children() for child in frame.winfo_children()
                                  if isinstance(child, tk.Canvas) and hasattr(child, 'photo')]
                        picture, outline = image.find_all()
                        self.assertEqual(image.type(picture), 'image')
                        self.assertEqual(image.itemcget(outline, 'outline'), ui.EQUIPMENT_ACCENT)
                        x1, y1, x2, y2 = image.coords(outline)
                        self.assertTrue(0 < x1 < x2 < image.photo.width())
                        self.assertTrue(0 < y1 < y2 < image.photo.height())
                        self.assertAlmostEqual((x1+x2)/2, image.photo.width()/2, delta=3)
                picker.assert_not_called()
                self.assertTrue(guide.skip.get())
                guide.primary.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
                picker.assert_called_once()
                self.assertFalse(self.database_path.exists())
                window.destroy()
                window = self.open_window(root)
                window.import_button.invoke()
                self.assertEqual(picker.call_count, 2)
                window.request_import(show_guide=True)
                window.import_guide.checkbox.invoke()
                window.import_guide.primary.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
                self.assertFalse(window.repository.guide_marker.exists())
        finally:
            root.destroy()

    def test_guide_failures_preserve_access_to_report_and_file_picker(self):
        from neto_incident_monitor.equipment_import_guide import REPORT_URL
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured, \
                    patch.object(ui.filedialog, 'askopenfilename', return_value='') as picker, \
                    patch('webbrowser.open', side_effect=OSError('synthetic-secret')), \
                    patch.object(window.repository, 'save_guide_preference', side_effect=PermissionError('synthetic-secret')):
                window.import_button.invoke()
                guide = window.import_guide
                guide.secondary.invoke()
                guide.open_report()
                self.assertEqual(guide.address.get(), REPORT_URL)
                guide.secondary.invoke()
                guide.checkbox.invoke()
                guide.primary.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
                picker.assert_called_once()
                self.assertFalse(window.repository.skip_guide)
                self.assertIn('Nie udało się zapisać', window.error.cget('text'))
            events = [json.loads(log.getMessage()) for log in captured.records]
            failures = {event.get('equipment_stage') for event in events if event.get('outcome') == 'error'}
            self.assertEqual(failures, {'sod_report', 'guide_preference'})
            self.assertNotIn('synthetic-secret', str(captured.output))
            self.assertNotIn(REPORT_URL, str(captured.output))
        finally:
            root.destroy()

    def test_import_filters_and_pages_without_replacing_snapshot_on_error(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            path = write_book(folder / 'equipment.xlsx', [
                *(row(f'id-{number}', 'Return') for number in range(101)),
                row('different-store', 'To order', store='Inna placówka', end='2027-03-01'),
                row('empty-location', 'Exchange & return', store=None),
            ])
            root = tk.Tk()
            root.withdraw()
            try:
                window = self.open_window(root)
                with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                    with patch.object(ui.filedialog, 'askopenfilename', return_value=str(path)) as dialog:
                        window.import_button.invoke()
                        dialog.assert_not_called()
                        window.import_guide.primary.invoke()
                        dialog.assert_called_once()
                    self.confirm_preview(root, window)
                events = [json.loads(log.getMessage()) for log in captured.records]
                rows_event = next(event for event in events if event.get('equipment_stage') == 'rows')
                self.assertFalse(rows_event['equipment_detailed_category_available'])
                self.assertTrue(rows_event['equipment_sod_serial_available'])
                index_event = next(event for event in events if event.get('equipment_stage') == 'index')
                self.assertEqual(index_event['missing_lease_end_rows'], 102)
                self.assertNotIn('empty-location', '\n'.join(captured.output))
                self.assertNotIn(str(path.name), '\n'.join(captured.output))
                prepare = next(event for event in events if event.get('equipment_added') == 103)
                stages = {event.get('equipment_stage') for event in events if event['read_id'] == prepare['read_id']}
                self.assertTrue({'prepare', 'compare', 'confirmation', 'write', 'apply'}.issubset(stages))
                self.assertEqual(window.active, ui.DEFAULT_TILE)
                self.assertEqual(set(window.store.cget('values')), {'Wszystkie', 'Sklep testowy', 'Inna placówka', 'Puste'})
                window.store.current(window.store_keys.index('Sklep testowy'))
                window.store.event_generate('<<ComboboxSelected>>')
                self.wait_for(root, lambda: window.stop_import is None)
                status_positions = {status: (0, column) for column, (status, _) in enumerate(ui.TILE_ROWS[0])}
                window.select_tile(status_positions['Return'])
                self.assertEqual(len(window.table.get_children()), 100)
                first = window.tiles[status_positions['Return']]
                self.assertEqual(first.itemcget(first.number, 'text'), '101')
                window.next.invoke()
                self.assertEqual(len(window.table.get_children()), 1)
                self.assertEqual(len(window.visible_rows), 101)
                window.select_tile((1, 4))
                missing = window.tiles[1, 4]
                self.assertEqual(missing.itemcget(missing.number, 'text'), '101')
                self.assertEqual(len(window.visible_rows), 101)
                window.store.current(window.store_keys.index('Inna placówka'))
                window.store.event_generate('<<ComboboxSelected>>')
                self.wait_for(root, lambda: window.stop_import is None)
                self.assertEqual(len(window.visible_rows), 0)
                self.assertEqual(missing.itemcget(missing.number, 'text'), '0')
                window.select_tile(status_positions['To order'])
                self.assertEqual(window.visible_rows[0].device, 'different-store')
                window.store.current(window.store_keys.index(''))
                window.store.event_generate('<<ComboboxSelected>>')
                self.wait_for(root, lambda: window.stop_import is None)
                window.select_tile((1, 4))
                self.assertEqual(window.visible_rows[0].device, 'empty-location')
                window.select_tile(status_positions['Exchange & return'])
                self.assertEqual(window.visible_rows[0].device, 'empty-location')

                original = window.snapshot
                with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                    window.start_import(folder / 'synthetic-private-name.xlsx')
                    self.wait_for(root, lambda: window.stop_import is None)
                self.assertIs(window.snapshot, original)
                self.assertEqual(window.visible_rows[0].device, 'empty-location')
                self.assertIn('poprzedniego importu', window.error.cget('text'))
                events = [json.loads(log.getMessage()) for log in captured.records]
                errors = [event for event in events if event.get('equipment_error') == 'access']
                self.assertEqual(len(errors), 1)
                self.assertNotIn('synthetic-private-name', '\n'.join(captured.output))
                self.assertTrue(any(item.get('read_id') == errors[0]['read_id'] and item.get('outcome') == 'started'
                                    for item in events))
            finally:
                root.destroy()

    def test_table_shows_export_fields_and_expands_date_headers_on_hover(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_book(Path(directory) / 'columns.xlsx', [
                (*row('synthetic-id', 'Long-term extension', end='2027-04-03', base='2027-02-01',
                      extended='2027-08-09'), 'sl-only', '0000123', 'scan-only', 'Monitor przenośny'),
                row('synthetic-incomplete', 'Long-term extension', end='1899-12-31'),
            ], fields=(*FIELDS, data.DETAILED_CATEGORY))
            root = tk.Tk()
            root.withdraw()
            try:
                window = self.open_window(root)
                window.start_import(path)
                self.confirm_preview(root, window)
                self.assertEqual(window.snapshot.invalid_dates, 1)
                self.assertEqual(window.file_state.get(), 'Wczytano 2 rekordy')
                window.select_tile((0, 1))
                root.update()
                table = window.table
                self.assertEqual([table.heading(column, 'text') for column in table['displaycolumns']],
                                 ['Lokalizacja', 'Status', 'Kategoria szczegółowa', 'Kategoria sprzętu', 'Numer seryjny (SOD)',
                                  'Koniec leasingu', 'Pierwotna data', 'Przedłużona data', 'Komentarz'])
                first, second = table.get_children()
                self.assertEqual([table.set(first, column) for column in table['displaycolumns']],
                                 ['Sklep testowy', 'Long-term extension', 'Monitor przenośny', 'Monitor', '0000123',
                                  '03.04.2027', '01.02.2027', '09.08.2027', '—'])
                self.assertEqual([table.set(second, column) for column in table['displaycolumns']],
                                 ['Sklep testowy', 'Long-term extension', '—', 'Monitor', '—', '—', '—', '—', '—'])
                self.assertEqual(window.visible_rows[0].lease_end, date(2027, 8, 9))

                tooltip = window.heading_tooltip
                table.xview_moveto(1)
                root.update()
                for column, description in (
                        ('source_lease_end', 'Koniec leasingu'),
                        ('base_lease_end', 'Data zakończenia podstawowego okresu leasingu'),
                        ('extended_lease_end', 'Data zakończenia przedłużonego okresu leasingu')):
                    with self.subTest(column=column):
                        identifier = f'#{table["columns"].index(column) + 1}'
                        x, y = next((x, y) for y in range(2, 40) for x in range(1, table.winfo_width(), 4)
                                    if table.identify_region(x, y) == 'heading' and table.identify_column(x) == identifier)
                        table.event_generate('<Motion>', x=x, y=y, rootx=table.winfo_rootx() + x,
                                             rooty=table.winfo_rooty() + y)
                        self.wait_for(root, lambda: tooltip.tip is not None)
                        self.assertEqual(next(iter(tooltip.tip.children.values())).cget('text'), description)
                table.event_generate('<Leave>')
                self.assertIsNone(tooltip.tip)
                table.event_generate('<Motion>', x=x, y=y, rootx=table.winfo_rootx() + x, rooty=table.winfo_rooty() + y)
                self.assertIsNotNone(tooltip.timer)
                window.destroy()
                self.assertIsNone(tooltip.timer)
            finally:
                root.destroy()

    def test_cancelled_reimport_retains_view_and_window_close_cancels_worker(self):
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            old_snapshot = data.EquipmentSnapshot({'': data.StoreRecords(())}, 0, 0)
            window.apply_snapshot(old_snapshot)

            def wait_for_cancel(_path, stop, _log):
                if not stop.wait(2):
                    raise AssertionError('Expected cancellation')
                raise Cancelled()

            with patch.object(ui, 'load_equipment', side_effect=wait_for_cancel):
                window.start_import('synthetic.xlsx')
                window.import_button.invoke()
                self.wait_for(root, lambda: window.stop_import is None)
                self.assertIs(window.snapshot, old_snapshot)
                self.assertEqual(window.file_state.get(), 'Import anulowany')
                window.start_import('synthetic.xlsx')
                stop, results = window.stop_import, window.results
                window.destroy()
                self.assertTrue(stop.is_set())
                # The worker only publishes to the discarded queue after the window closes.
                self.wait_for(root, lambda: not results.empty())
        finally:
            root.destroy()

    def test_all_status_tiles_filter_records_in_the_selected_store(self):
        statuses = ('Installed', 'Long-term extension', 'To order', 'Ordered',
                    'Exchange & return', 'Return', 'No device on site')
        with tempfile.TemporaryDirectory() as directory:
            path = write_book(Path(directory) / 'statuses.xlsx', [
                (*row('released-first', 'Released', category='Smartphone'), None, SYNTHETIC_IMEI),
                *(row(f'{column}-{index}', status) for column, status in enumerate(statuses)
                  for index in range(column + 1)),
                row('unspecified-status', 'Syntetyczny status', end='2028-01-01'),
                row('released-only', 'Released', store='Z innej lokalizacji'),
                row('empty-location', 'No device on site', store=None),
            ])
            root = tk.Tk()
            root.withdraw()
            try:
                window = self.open_window(root)
                window.start_import(path)
                self.confirm_preview(root, window)
                self.assertEqual(sum(row == 0 for row, _ in window.tiles), len(statuses))
                self.assertEqual([tile.itemcget(tile.caption, 'text') for (row, _), tile in window.tiles.items()
                                  if row == 1], ['Wszystkie urządzenia', 'Statusy do zmiany', 'Statusy do zmiany (Long-term)',
                                                'Zaległe statusy do zmiany', 'Urządzenia bez daty końca leasingu'])
                for column, status in enumerate(statuses):
                    with self.subTest(status=status):
                        tile = window.tiles[0, column]
                        self.assertEqual(int(tile.grid_info()['column']), column)
                        tile.event_generate('<Button-1>', x=10, y=10)
                        expected = [f'{column}-{index}' for index in range(column + 1)]
                        if status == 'Installed':
                            expected.insert(0, 'released-first')
                            self.assertEqual([window.table.set(item, 'status') for item in window.table.get_children()],
                                             ['Released', 'Installed'])
                        self.assertEqual(tile.itemcget(tile.number, 'text'), str(len(expected)))
                        self.assertEqual(tile.itemcget(tile.caption, 'text'), status)
                        self.assertTrue(tile.selected)
                        self.assertEqual([record.device for record in window.visible_rows], expected)
                all_tile = window.tiles[1, 0]
                all_tile.event_generate('<Button-1>', x=10, y=10)
                self.assertEqual((window.active, all_tile.itemcget(all_tile.number, 'text')), ((1, 0), '30'))
                self.assertEqual(window.visible_rows, window.snapshot.stores['Sklep testowy'].records)
                self.assertEqual(window.visible_rows[-1].device, 'unspecified-status')
                window.phones_button.invoke()
                self.assertEqual(all_tile.itemcget(all_tile.number, 'text'), '29')
                self.assertEqual(window.visible_rows[0].device, '0-0')
                window.phones_button.invoke()
                window.store.current(window.store_keys.index(''))
                window.store.event_generate('<<ComboboxSelected>>')
                self.wait_for(root, lambda: window.stop_import is None)
                self.assertEqual(window.active, (1, 0))
                self.assertEqual(all_tile.itemcget(all_tile.number, 'text'), '1')
                self.assertEqual([record.device for record in window.visible_rows], ['empty-location'])
                for column in range(len(statuses) - 1):
                    tile = window.tiles[0, column]
                    self.assertEqual(tile.itemcget(tile.number, 'text'), '0')
                window.store.current(window.store_keys.index('Z innej lokalizacji'))
                window.store.event_generate('<<ComboboxSelected>>')
                self.wait_for(root, lambda: window.stop_import is None)
                window.select_tile((0, 0))
                self.assertEqual(window.tiles[0, 0].itemcget(window.tiles[0, 0].number, 'text'), '1')
                self.assertEqual([record.device for record in window.visible_rows], ['released-only'])
            finally:
                root.destroy()

    def test_tile_info_shows_its_counting_rule_and_hides_off_the_icon(self):
        root = tk.Tk()
        root.withdraw()
        try:
            window = self.open_window(root)
            installed = window.tiles[0, 0]
            tooltip = installed.info_tooltip
            left, top, right, bottom = installed.coords(installed.info_circle)
            self.assertEqual(installed.winfo_width() - right, top)
            self.assertEqual((right - left, bottom - top), (14, 14))
            x, y = int((left + right) / 2), int((top + bottom) / 2)
            installed.event_generate('<Motion>', x=x, y=y)
            self.assertIsNotNone(tooltip.timer)
            installed.event_generate('<Motion>', x=5, y=y)
            self.assertIsNone(tooltip.timer)

            installed.event_generate('<Motion>', x=x, y=y)
            self.wait_for(root, lambda: tooltip.tip is not None)
            text = tooltip.tip.winfo_children()[0].cget('text')
            self.assertIn('„Installed” lub „Released”', text)
            self.assertIn('wybranej lokalizacji', text)
            self.assertEqual(window.active, ui.DEFAULT_TILE)
            installed.event_generate('<Button-1>', x=x, y=y)
            self.assertIsNone(tooltip.tip)
            self.assertEqual(window.active, (0, 0))

            for position, phrase in (((0, 2), '„To order”'), ((1, 1), 'od 1 do 31 marca'),
                                     ((1, 2), '„Przedłużona data” to 20 czerwca'), ((1, 3), 'od 1 kwietnia'),
                                     ((1, 4), 'daty z 1899 roku'), ((1, 0), 'niezależnie od statusu')):
                self.assertIn(phrase, window.tiles[position].info_tooltip.text)
            installed.event_generate('<Motion>', x=x, y=y)
            self.assertIsNotNone(tooltip.timer)
            window.destroy()
            self.assertIsNone(tooltip.timer)
        finally:
            root.destroy()

    def test_narrow_window_preserves_tile_label_and_number_at_125_percent(self):
        root = tk.Tk()
        root.withdraw()
        root.tk.call('tk', 'scaling', 120 / 72)
        try:
            window = self.open_window(root)
            width, height = window.minsize()
            window.geometry(f'{width}x{height}')
            record = data.equipment_record({data.DEVICE: 'sample', data.CATEGORY: 'Monitor', data.STATUS: 'Installed'},
                                           {data.LEASE_END: date(2027, 3, 1), data.BASE_END: None, data.EXTENDED_END: None})
            records = data.StoreRecords(replace(record, device=f'sample-{index}') for index in range(101))
            window.apply_snapshot(data.EquipmentSnapshot({'Sklep testowy': records}, 101, 0))
            window.select_tile((0, 0))
            root.update()
            footer = window.pack_slaves()[0]
            import_label = footer.pack_slaves()[0]
            self.assertEqual(str(import_label.cget('textvariable')), str(window.file_state))
            self.assertEqual(import_label.pack_info()['side'], 'right')
            self.assertEqual(footer.winfo_y() + footer.winfo_height(), window.winfo_height())
            self.assertLess(footer.winfo_height(), window.import_button.winfo_height())
            store_frame = window.store.master
            devices, phones = window.devices_button, window.phones_button
            self.assertLess(store_frame.winfo_rootx() + store_frame.winfo_width(), devices.winfo_rootx())
            self.assertLess(devices.winfo_rootx() + devices.winfo_width(), phones.winfo_rootx())
            exclusions = window.exclusions_button
            columns = window.columns_button
            search = window.search_entry
            export = window.export_button
            self.assertTrue(window.toolbar_wrapped)
            self.assertLess(phones.winfo_rootx() + phones.winfo_width(), exclusions.winfo_rootx())
            self.assertEqual(phones.winfo_rooty(), exclusions.winfo_rooty())
            self.assertLess(exclusions.winfo_rooty(), search.winfo_rooty())
            self.assertLess(search.winfo_rootx() + search.winfo_width(), columns.winfo_rootx())
            self.assertGreater(search.winfo_width(), 100)
            self.assertEqual(search.winfo_height(), columns.winfo_height())
            self.assertEqual(search.winfo_rooty(), columns.winfo_rooty())
            self.assertLess(columns.winfo_rootx() + columns.winfo_width(), export.winfo_rootx())
            self.assertLess(export.winfo_rootx() + export.winfo_width(), window.import_button.winfo_rootx())
            self.assertEqual(columns.winfo_rooty(), window.import_button.winfo_rooty())
            self.assertLessEqual(window.import_button.winfo_rootx() + window.import_button.winfo_width(),
                                 window.toolbar.winfo_rootx() + window.toolbar.winfo_width())
            self.assertTrue(window.pager.winfo_ismapped())
            self.assertEqual(window.table.master.winfo_y(), 1)
            bar_top = window.table.master.winfo_rooty() + window.table.master.winfo_height()
            detail = window.pager.master
            bar_bottom = detail.winfo_rooty() + detail.winfo_height() - int(detail.cget('highlightthickness'))
            for control in (window.previous, window.page_range, window.next):
                center_twice = 2 * control.winfo_rooty() + control.winfo_height()
                self.assertLessEqual(abs(center_twice - bar_top - bar_bottom), 1)
            _, row_y, _, row_height = window.table.bbox(window.table.get_children()[0])
            self.assertLessEqual(row_y + row_height, window.table.winfo_height())
            for row_index, definitions in enumerate(ui.TILE_ROWS):
                tiles = [window.tiles[row_index, column] for column in range(len(definitions))]
                self.assertEqual(len({tile.winfo_height() for tile in tiles}), 1)
                for tile in tiles:
                    tile.show(58_023, False)
                    self.assertGreater(tile.bbox(tile.number)[1], tile.bbox(tile.caption)[3])
                    self.assertLess(tile.bbox(tile.caption)[2], tile.bbox(tile.info_circle)[0])
                    self.assertLess(tile.bbox(tile.info_circle)[2], tile.winfo_width())
                    self.assertLessEqual(tile.bbox(tile.number)[2], tile.winfo_width())
                    self.assertLess(tile.bbox(tile.number)[2], tile.bbox(tile.icon)[0])
                    self.assertLess(tile.bbox(tile.caption)[3], tile.bbox(tile.icon)[1])
                    self.assertTrue(tile.itemcget(tile.icon, 'image'))
                    tile.show(1_234_567, False)
                    self.assertLess(tile.bbox(tile.number)[2], tile.bbox(tile.icon)[0])
                    tile.show(0, False)
                    self.assertEqual(tile.itemcget(tile.number, 'fill'), ui.MUTED)
                    tile.show(6, True)
                    self.assertEqual(tile.itemcget(tile.number, 'fill'), tile.tone if tile.key == 'late' else ui.TEXT)
                    self.assertEqual(tile.itemcget(tile.info_circle, 'outline'), ui.EQUIPMENT_ACCENT)
            window.geometry(f'{width + 330}x{height}')
            root.update()
            self.assertFalse(window.toolbar_wrapped)
            for tile in window.tiles.values():
                _, top, right, _ = tile.coords(tile.info_circle)
                self.assertEqual(tile.winfo_width() - right, top)
            self.assertLess(phones.winfo_rootx() + phones.winfo_width(), exclusions.winfo_rootx())
            self.assertLess(exclusions.winfo_rootx() + exclusions.winfo_width(), search.winfo_rootx())
            self.assertEqual(exclusions.winfo_rooty(), search.winfo_rooty())
            self.assertLess(search.winfo_rootx() + search.winfo_width(), columns.winfo_rootx())
            self.assertEqual(search.winfo_height(), columns.winfo_height())
            self.assertEqual(search.winfo_rooty(), columns.winfo_rooty())
            self.assertEqual(devices.winfo_rooty(), window.import_button.winfo_rooty())
        finally:
            root.destroy()
