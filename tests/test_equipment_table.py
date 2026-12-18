"""Equipment table filters and sorting through the model and native controls."""
from datetime import date
from dataclasses import replace
import gc
import json
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace

from neto_incident_monitor import equipment_data as data
from neto_incident_monitor.equipment_controls import POPUP_SELECTION
from neto_incident_monitor.equipment_table import EquipmentTableState
from neto_incident_monitor.equipment_ui import EquipmentWindow
from neto_incident_monitor.theme import MUTED, SURFACE, TEXT
from neto_incident_monitor.widgets import IncidentMenu


def record(device, category='Monitor', *, detail='', serial='', end=None, base=None, extended=None, status='Installed'):
    return data.equipment_record({data.DEVICE: device, data.CATEGORY: category, data.DETAILED_CATEGORY: detail,
                                  data.STATUS: status, data.SOD_SERIAL: serial},
                                 {data.LEASE_END: end, data.BASE_END: base, data.EXTENDED_END: extended})


class EquipmentTableStateTests(unittest.TestCase):
    def test_search_uses_visible_cell_text_and_keeps_other_filters(self):
        tagged = record('tagged', 'Żółty monitor', serial='0005', end=date(2027, 3, 5))
        other = record('other', 'Laptop', serial='0002', end=date(2027, 3, 5))
        rows = (tagged, other)
        state = EquipmentTableState()
        self.assertEqual(state.select(rows, query=' ŻÓŁTY '), (tagged,))
        self.assertEqual(state.select(rows, query='żółty', columns=('status', 'sod_serial')), ())
        self.assertEqual(state.select(rows, query='0005'), (tagged,))
        self.assertEqual(state.select(rows, query='05.03.2027'), rows)
        comments = {'other': 'Pierwszy\nDrugi'}
        self.assertEqual(state.select(rows, query='PIERWSZY DRUGI', comments=comments), (other,))
        self.assertEqual(state.select(rows, query='pierwszy', comments=comments, columns=('category',)), ())
        state.set_filter('category', frozenset({'Laptop'}))
        self.assertEqual(state.select(rows, query='05.03.2027'), (tagged,))

    def test_export_columns_sort_and_filter_legacy_and_imported_rows(self):
        earlier = date(2026, 1, 1)
        later = date(2026, 4, 1)
        first = replace(record('first'), export_details=data.EquipmentExportDetails(
            2, '', earlier, '', '', 'Biuro', '', 'Właściciel A'))
        second = replace(record('second'), export_details=data.EquipmentExportDetails(
            10, '', later, '', '', 'Magazyn', '', 'Właściciel B'))
        legacy = replace(record('legacy'), export_details=None)
        rows = (second, legacy, first)
        state = EquipmentTableState()
        state.sort_column = 'row_number'
        self.assertEqual(state.select(rows), (first, second, legacy))
        state.descending = True
        self.assertEqual(state.select(rows), (second, first, legacy))
        state.set_filter('detailed_location', frozenset({'Magazyn'}))
        self.assertEqual(state.select(rows), (first, legacy))
        state.set_filter('lease_start', (earlier, later))
        self.assertEqual(state.select(rows), (first,))

    def test_sort_uses_text_or_date_and_keeps_ties_and_missing_values(self):
        first = record('first', 'Beta', serial='0012', end=date(2027, 1, 3))
        second = record('second', 'alpha', serial='02B', end=date(2026, 12, 20))
        tie = record('tie', 'ALPHA', serial='2', end=date(2026, 12, 20))
        missing = record('missing', '')
        records = (first, second, missing, tie)
        state = EquipmentTableState()
        self.assertIs(state.select(records), records)
        for column, ascending, descending in (
                ('category', (second, tie, first, missing), (first, second, tie, missing)),
                ('sod_serial', (first, second, tie, missing), (tie, second, first, missing)),
                ('source_lease_end', (second, tie, first, missing), (first, second, tie, missing))):
            with self.subTest(column=column):
                state.sort_column = column
                state.descending = False
                self.assertEqual(state.select(records), ascending)
                state.descending = True
                self.assertEqual(state.select(records), descending)

    def test_combined_filters_use_the_three_displayed_dates_independently(self):
        december = date(2026, 12, 31)
        january = date(2027, 1, 8)
        one = record('one', 'A', detail='X', end=december, base=december, extended=january)
        two = record('two', 'B', detail='X', end=january, base=december, extended=december)
        blank = record('blank', 'A', end=None, base=december, extended=january)
        records = (one, two, blank)
        state = EquipmentTableState()
        state.set_filter('base_lease_end', (december, december))
        self.assertEqual(state.select(records), records)
        state.set_filter('extended_lease_end', (january, None))
        self.assertEqual(state.select(records), (one, blank))
        state.set_filter('detailed_category', frozenset({''}))
        state.set_filter('source_lease_end', (None, december))
        self.assertEqual(state.select(records), (one,))
        state.set_filter('category', frozenset({'A'}))
        self.assertEqual(state.select(records), ())
        state.set_filter('category', None)
        self.assertEqual(state.select(records), (one,))


class EquipmentTableWindowTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()
        gc.collect()

    def setup_window(self, **stores):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        window = EquipmentWindow(self.root, database_path=Path(directory.name) / 'equipment.sqlite3')
        deadline = monotonic() + 5
        while window.stop_import is not None and monotonic() < deadline:
            self.root.update()
            sleep(.01)
        self.assertIsNone(window.stop_import)
        groups = {store: data.StoreRecords(rows) for store, rows in stores.items()}
        window.apply_snapshot(data.EquipmentSnapshot(groups, sum(len(rows) for rows in stores.values()), 0))
        window.select_tile((0, 0))
        self.root.update()
        return window

    def filter_dialog(self, window, column):
        self.invoke_menu_action(window, column, 'Filtruj')
        self.root.update()
        self.assertIsNotNone(window.filter_dialog)
        return window.filter_dialog

    @staticmethod
    def invoke_menu_action(window, column, label):
        menu = window.open_column_menu(column)
        index = next(index for index, (row, _) in enumerate(menu.rows) if row.cget('text') == label)
        menu.invoke(index)

    @staticmethod
    def click_action(dialog, label):
        actions = dialog.pack_slaves()[1]
        next(button for button in actions.pack_slaves() if button.text == label).invoke()

    def test_search_entry_accepts_click_and_keystrokes_before_data_is_loaded(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        window = EquipmentWindow(self.root, database_path=Path(directory.name) / 'equipment.sqlite3')
        deadline = monotonic() + 5
        while window.stop_import is not None and monotonic() < deadline:
            self.root.update()
            sleep(.01)
        self.assertIsNone(window.stop_import)
        self.assertIsNone(window.snapshot)
        field = window.search_entry
        for width in (875, 1375):
            with self.subTest(width=width):
                window.geometry(f'{width}x650')
                window.table.focus_force()
                self.root.update()
                self.assertEqual(field.get(), 'Szukaj w tabeli')
                field.event_generate('<ButtonPress-1>', x=12, y=field.winfo_height() // 2)
                field.event_generate('<ButtonRelease-1>', x=12, y=field.winfo_height() // 2)
                self.root.update()
                self.assertIs(field.focus_get(), field)
                self.assertEqual(field.get(), '')
                for key in 'mon':
                    field.event_generate('<KeyPress>', keysym=key)
                self.assertEqual(window.search_query.get(), 'mon')
                if width == 875:
                    field.event_generate('<Escape>')

        match = record('found', 'Monitor')
        rows = data.StoreRecords([match, record('other', 'Laptop')])
        window.apply_snapshot(data.EquipmentSnapshot({'A': rows}, 2, 0))
        window.select_tile((0, 0))
        self.assertEqual(window.visible_rows, (match,))

    def test_live_search_updates_the_full_table_and_follows_column_visibility(self):
        fillers = [record(f'filler-{index}', 'Monitor', serial=f'{index:04d}') for index in range(102)]
        first = record('match-a', 'Monitor', serial='001-Syntetyczny-Znacznik')
        second = record('match-b', 'Monitor', serial='002-Syntetyczny-Znacznik')
        excluded = record('excluded', 'Laptop', serial='003-Syntetyczny-Znacznik')
        window = self.setup_window(A=[*fillers, first, second, excluded])
        window.apply_filter('category', {'Laptop'})
        window.next.invoke()
        self.assertEqual(window.page, 1)

        def finish_search():
            deadline = monotonic() + 5
            while window.search_timer is not None and monotonic() < deadline:
                self.root.update()
                sleep(.01)
            self.assertIsNone(window.search_timer)

        with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
            window.search_query.set('bef')
            window.search_query.set('')
            window.search_query.set('SYNTETYCZNY-ZNACZNIK')
            finish_search()
        self.assertNotIn('SYNTETYCZNY-ZNACZNIK', '\n'.join(captured.output))
        events = [json.loads(log.getMessage()) for log in captured.records]
        search_events = [event for event in events if event.get('equipment_table_action') == 'apply_search']
        self.assertEqual([event['outcome'] for event in search_events], ['started', 'returned'])
        self.assertEqual(search_events[-1]['row_count'], 2)
        self.assertEqual(search_events[0]['read_id'], search_events[1]['read_id'])
        self.assertEqual(window.page, 0)
        self.assertEqual(window.visible_rows, (first, second))
        tile = window.tiles[0, 0]
        self.assertEqual(tile.itemcget(tile.number, 'text'), '105')
        self.assertEqual(window.filter_status.get(), 'Po filtrach: 2 z 105 rekordów')
        window.sort_table('sod_serial', True)
        self.assertEqual(window.visible_rows, (second, first))

        saved_columns = window.visible_columns
        hidden = tuple(column for column in saved_columns if column != 'sod_serial')
        window.apply_local_edit('columns', 'returned', (hidden, window.column_order), None)
        self.assertFalse(window.visible_rows)
        self.assertIn('Brak wyników wyszukiwania', window.empty.cget('text'))
        window.apply_local_edit('columns', 'returned', (saved_columns, window.column_order), None)
        self.assertEqual(window.visible_rows, (second, first))

        window.search_query.set('')
        finish_search()
        self.assertEqual(len(window.visible_rows), 104)
        self.assertTrue(window.table_state.has_filter('category'))
        self.assertEqual(window.table_state.sort_column, 'sod_serial')

    def test_export_uses_all_filtered_rows_and_current_sort_order(self):
        matching = [record(f'equipment-{index}', 'Monitor', serial=f'PREFIKS-{index:04d}') for index in range(109)]
        other = record('other', 'Laptop', serial='PREFIKS-0000')
        unmatched = record('different', 'Monitor', serial='BEZ-DOPASOWANIA')
        window = self.setup_window(A=[*matching, other, unmatched])
        window.apply_filter('category', {'Laptop'})
        window.sort_table('sod_serial', True)
        window.next.invoke()
        window.search_query.set('prefiks')
        self.assertIsNotNone(window.search_timer)
        destination = window.repository.path.with_name('synthetic-private-destination.xlsx')
        with self.assertLogs('neto.login_diagnostics', level='INFO') as captured, patch(
                'neto_incident_monitor.equipment_ui.filedialog.asksaveasfilename', return_value=str(destination)) as dialog:
            window.export_button.invoke()
            deadline = monotonic() + 5
            while window.stop_import is not None and monotonic() < deadline:
                self.root.update()
                sleep(.01)
            self.assertIsNone(window.stop_import)
        self.assertEqual(dialog.call_args.kwargs['defaultextension'], '.xlsx')
        self.assertTrue(dialog.call_args.kwargs['confirmoverwrite'])
        self.assertEqual(window.file_state.get(), 'Wyeksportowano 109 rekordów')
        self.assertEqual(len(window.table.get_children()), 100)
        saved = data.load_equipment(destination, Event(), Mock())
        self.assertEqual([item.device for item in saved.records()], [item.device for item in reversed(matching)])
        self.assertNotIn(destination.name, '\n'.join(captured.output))
        events = [json.loads(log.getMessage()) for log in captured.records]
        export_events = [event for event in events if event['event'] == 'equipment_export']
        self.assertEqual([event['equipment_stage'] for event in export_events],
                         ['export_dialog', 'export_dialog', 'export', 'export', 'apply'])
        self.assertEqual(len({event['read_id'] for event in export_events}), 1)
        with patch('neto_incident_monitor.equipment_ui.filedialog.asksaveasfilename', return_value=''):
            window.export_button.invoke()
        self.assertIsNone(window.stop_import)

    def test_decorated_cells_follow_scroll_selection_and_column_changes(self):
        window = self.setup_window(A=[record(str(i), 'Monitor' if i == 0 else 'Laptop') for i in range(90)])
        table = window.table

        def overlay(key):
            return next(c for c in window.cell_styles.cells if c.winfo_ismapped() and c.content[0] == key)

        self.assertEqual(overlay('category').content[1], 'Monitor')
        status = overlay('status')
        status.event_generate('<ButtonPress-1>', x=12, y=12)
        status.event_generate('<ButtonRelease-1>', x=12, y=12)
        self.root.update()
        self.assertEqual(window.cell_column, 'status')
        self.assertEqual(window.copy_value(table.focus(), window.cell_column), 'Installed')
        self.assertTrue(all(edge.winfo_ismapped() for edge in window.cell_outline.edges))
        table.yview_moveto(1)
        self.root.update()
        self.assertEqual(overlay('category').content[1], 'Laptop')
        columns = ('category', 'sod_serial')
        window.set_column_layout(columns, columns)
        window.render_page()
        self.root.update()
        self.assertEqual(overlay('category').winfo_x(), table.bbox(table.get_children()[0], 'category')[0])
        self.assertFalse(any(c.winfo_ismapped() and c.content[0] == 'status' for c in window.cell_styles.cells))

    def test_cells_can_be_copied_after_reordering_and_keep_their_full_values(self):
        private_comment = 'Syntetyczny komentarz\nDrugi wiersz'
        window = self.setup_window(A=[
            record('one', 'Z', serial='000073', detail='—', end=date(2027, 3, 5)),
            record('two', 'A', serial='000011'),
        ])
        window.comments['one'] = private_comment
        columns = ('sod_serial', 'source_lease_end', 'detailed_category', 'base_lease_end', 'comment', 'status')
        window.set_column_layout(columns, columns)
        window.render_page()
        table = window.table
        self.root.update()
        one, two = table.get_children()

        def click(item, column, button):
            x, y, width, height = table.bbox(item, column)
            x, y = x + width // 2, y + height // 2
            table.event_generate(f'<ButtonPress-{button}>', x=x, y=y,
                                 rootx=table.winfo_rootx() + x, rooty=table.winfo_rooty() + y)
            self.root.update()

        def menu_for(column):
            click(one, column, 3)
            menu = self.root.grab_current()
            self.assertIsInstance(menu, IncidentMenu)
            self.assertEqual(menu.rows[0][0].cget('text'), 'Kopiuj')
            self.assertTrue(menu.rows[0][0].cget('image'))
            if menu.rows[0][1] is not None:
                self.assertEqual(menu.rows[0][0].cget('background'), POPUP_SELECTION)
            self.assertEqual(table.focus(), one)
            return menu

        with patch.object(window, 'clipboard_clear') as clear, patch.object(window, 'clipboard_append') as append:
            table.focus_force()
            click(one, 'sod_serial', 1)
            self.assertTrue(all(edge.winfo_ismapped() for edge in window.cell_outline.edges))
            self.assertEqual(window.cell_outline.edges[0].winfo_x(), table.bbox(one, 'sod_serial')[0])
            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                table.event_generate('<Control-c>')
            append.assert_called_once_with('000073')
            self.assertNotIn('000073', '\n'.join(captured.output))
            events = [json.loads(log.getMessage()) for log in captured.records]
            self.assertEqual([event['outcome'] for event in events if event.get('equipment_table_action') == 'copy_cell'],
                             ['started', 'returned'])

            menu_for('source_lease_end').invoke(0)
            append.assert_called_with('05.03.2027')
            menu_for('comment').invoke(0)
            append.assert_called_with(private_comment)
            menu_for('detailed_category').invoke(0)
            append.assert_called_with('—')

            clear.reset_mock()
            append.reset_mock()
            menu = menu_for('base_lease_end')
            self.assertIsNone(menu.rows[0][1])
            menu.invoke(0)
            menu.destroy()
            clear.assert_not_called()
            append.assert_not_called()

            click(one, 'sod_serial', 1)
            window.sort_table('category')
            table.focus_force()
            self.root.update()
            self.assertEqual(table.get_children(), (two, one))
            self.assertEqual(table.focus(), one)
            table.event_generate('<Control-c>')
            append.assert_called_once_with('000073')

            clear.side_effect = tk.TclError('synthetic clipboard failure')
            with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
                table.event_generate('<Control-c>')
            self.assertIn('do schowka', window.error.cget('text'))
            self.assertNotIn('synthetic clipboard failure', '\n'.join(captured.output))
            self.assertEqual(append.call_count, 1)

            window.set_column_layout(columns[1:], columns)
            self.root.update()
            self.assertTrue(all(not edge.winfo_ismapped() for edge in window.cell_outline.edges))
            table.event_generate('<Control-c>')
            self.assertEqual(append.call_count, 1)

    def test_header_menus_follow_the_columns_and_support_keyboard(self):
        for dpi in (96, 120):
            with self.subTest(dpi=dpi):
                self.root.tk.call('tk', 'scaling', dpi / 72)
                window = self.setup_window(A=[record('sample')])
                width, height = window.minsize()
                window.geometry(f'{width}x{height}')
                self.root.update()
                for column, expected in (
                        ('status', ('Sortuj A–Z', 'Sortuj Z–A', 'Filtruj')),
                        ('category', ('Sortuj A–Z', 'Sortuj Z–A', 'Filtruj')),
                        ('sod_serial', ('Sortuj A–Z', 'Sortuj Z–A')),
                        ('comment', ('Sortuj A–Z', 'Sortuj Z–A', 'Edytuj komentarz')),
                        ('extended_lease_end', ('Od najstarszych', 'Od najnowszych', 'Filtruj'))):
                    menu = window.open_column_menu(column)
                    self.assertTrue(menu.overrideredirect())
                    self.assertEqual(menu.body.cget('background'), SURFACE)
                    self.assertEqual(tuple(row.cget('text') for row, _ in menu.rows), (*expected, 'Wyczyść sortowanie'))
                    self.assertEqual(len({row.cget('font') for row, _ in menu.rows}), 1)
                    row, command = menu.rows[-1]
                    self.assertIsNone(command)
                    self.assertEqual(row.cget('foreground'), MUTED)
                    menu.invoke(len(menu.rows) - 1)
                    self.assertTrue(menu.winfo_exists())
                    menu.destroy()
                table = window.table
                table.xview_moveto(1)
                self.root.update()
                if dpi == 120:
                    self.assertGreater(table.xview()[0], 0)
                date_column = f'#{table["columns"].index("extended_lease_end") + 1}'
                x, y = next((x, y) for y in range(2, 40) for x in range(1, table.winfo_width(), 4)
                            if table.identify_region(x, y) == 'heading' and table.identify_column(x) == date_column)
                table.event_generate('<ButtonPress-1>', x=x, y=y)
                table.event_generate('<ButtonRelease-1>', x=x, y=y)
                self.root.update()
                menu = self.root.grab_current()
                self.assertIsInstance(menu, IncidentMenu)
                self.assertEqual(menu.rows[0][0].cget('text'), 'Od najstarszych')
                menu.event_generate('<Escape>')
                self.root.update()
                self.assertIsNone(self.root.grab_current())

                table.focus_force()
                self.root.update()
                table.event_generate('<Shift-F10>')
                self.root.update()
                menu = self.root.grab_current()
                self.assertIsInstance(menu, IncidentMenu)
                self.assertEqual(len(menu.rows), 9)
                self.assertEqual(menu.rows[0][0].cget('text'), 'Lokalizacja')
                menu.event_generate('<Right>')
                self.root.update()
                submenu = self.root.grab_current()
                self.assertIsInstance(submenu, IncidentMenu)
                self.assertEqual(submenu.rows[0][0].cget('text'), 'Sortuj A–Z')
                submenu.event_generate('<Up>')
                self.assertEqual(submenu.rows[submenu.selected][0].cget('text'), 'Filtruj')
                submenu.event_generate('<Left>')
                self.root.update()
                menu = self.root.grab_current()
                self.assertEqual(menu.rows[0][0].cget('text'), 'Lokalizacja')
                menu.outside_click(SimpleNamespace(x_root=menu.winfo_rootx() - 1, y_root=menu.winfo_rooty()))
                self.assertIsNone(self.root.grab_current())
                window.destroy()

    def test_status_column_sorts_and_filters_mixed_statuses(self):
        released = record('released', status='Released')
        installed = record('installed', status='Installed')
        extended = record('extension', status='Long-term extension')
        window = self.setup_window(A=[released, installed, extended])
        window.select_tile((1, 4))
        self.invoke_menu_action(window, 'status', 'Sortuj A–Z')
        self.assertEqual(window.table['displaycolumns'][:2], ('store', 'status'))
        self.assertEqual([window.table.set(item, 'status') for item in window.table.get_children()],
                         ['Installed', 'Long-term extension', 'Released'])
        dialog = self.filter_dialog(window, 'status')
        self.assertEqual(set(dialog.values), {'Installed', 'Long-term extension', 'Released'})
        dialog.toggle(str(dialog.values.index('Installed')))
        with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
            self.click_action(dialog, 'Zastosuj')
        self.assertNotIn('Installed', '\n'.join(captured.output))
        events = [event for item in captured.records if (event := json.loads(item.getMessage()))['event'] == 'equipment_table']
        self.assertEqual(events[-1]['equipment_column_kind'], 'status')
        self.assertEqual(window.visible_rows, (extended, released))
        self.invoke_menu_action(window, 'status', 'Wyczyść sortowanie')
        self.assertEqual(window.visible_rows, (released, extended))

    def test_categories_reopen_with_choices_and_filter_before_pagination(self):
        date_in_range = date(2026, 12, 31)
        keep = [record(str(index), 'synthetic-keep', serial=f'{index:04d}', end=date_in_range) for index in range(103)]
        removed = record('late-option', 'synthetic-exclude', serial='0090', end=date_in_range)
        blank = record('blank', '', serial='0030', end=date_in_range)
        other_store = record('new-option', 'synthetic-new', end=date_in_range)
        window = self.setup_window(A=[*keep, removed, blank], B=[other_store])
        tile = window.tiles[0, 0]
        self.assertEqual(tile.itemcget(tile.number, 'text'), '105')
        window.next.invoke()
        self.assertEqual(window.page, 1)

        dialog = self.filter_dialog(window, 'category')
        self.assertCountEqual(dialog.values, ['synthetic-keep', 'synthetic-exclude', ''])
        self.assertFalse(dialog.excluded)
        self.assertIsNone(self.root.grab_current())
        for value in ('synthetic-exclude', ''):
            dialog.toggle(str(dialog.values.index(value)))
        with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
            self.click_action(dialog, 'Zastosuj')
        self.assertNotIn('synthetic-', '\n'.join(captured.output))
        events = [event for item in captured.records if (event := json.loads(item.getMessage()))['event'] == 'equipment_table']
        self.assertEqual([event['outcome'] for event in events], ['started', 'returned'])
        self.assertEqual(len({event['read_id'] for event in events}), 1)
        self.assertEqual(len({event['run_id'] for event in events}), 1)
        self.assertEqual((events[-1]['equipment_table_action'], events[-1]['equipment_column_kind'],
                          events[-1]['total_rows'], events[-1]['row_count']), ('apply_filter', 'category', 105, 103))
        self.assertIn('duration_ms', events[-1])
        self.assertIsNone(window.filter_dialog)
        self.assertEqual(window.page, 0)
        self.assertEqual(tile.itemcget(tile.number, 'text'), '105')
        self.assertEqual(window.filter_status.get(), 'Po filtrach: 103 z 105 rekordów')
        self.assertEqual(window.file_state.get(), 'Wczytano 106 rekordów')
        self.assertEqual(str(window.table.heading('category', 'image')), str(window.heading_icons[None, True]))

        self.invoke_menu_action(window, 'sod_serial', 'Sortuj Z–A')
        window.apply_filter('source_lease_end', (date_in_range, date_in_range))
        self.assertEqual(len(window.table.get_children()), 100)
        self.assertEqual(window.visible_rows, tuple(reversed(keep)))
        window.next.invoke()
        self.assertEqual(window.page_range.cget('text'), '101–103 z 103')
        self.assertEqual(window.table.set(window.table.get_children()[-1], 'sod_serial'), '0000')
        self.assertEqual(str(window.table.heading('sod_serial', 'image')), str(window.heading_icons['descending', False]))

        with self.assertLogs('neto.login_diagnostics', level='INFO') as captured:
            menu = window.open_column_menu('category')
            self.assertEqual(menu.rows[-1][0].cget('foreground'), TEXT)
            menu.invoke(len(menu.rows) - 1)
        self.assertIsNone(window.table_state.sort_column)
        self.assertEqual(window.visible_rows, tuple(keep))
        self.assertEqual(window.page, 0)
        self.assertEqual(window.table.set(window.table.get_children()[0], 'sod_serial'), '0000')
        self.assertEqual(str(window.table.heading('sod_serial', 'image')), str(window.heading_icons[None, False]))
        self.assertEqual(str(window.table.heading('category', 'image')), str(window.heading_icons[None, True]))
        self.assertTrue(window.table_state.has_filter('source_lease_end'))
        events = [event for item in captured.records if (event := json.loads(item.getMessage()))['event'] == 'equipment_table']
        self.assertEqual([event['equipment_table_action'] for event in events], ['clear_sort', 'clear_sort'])
        self.assertTrue(all(event['equipment_column_kind'] == 'serial' for event in events))
        self.invoke_menu_action(window, 'sod_serial', 'Sortuj Z–A')

        dialog = self.filter_dialog(window, 'category')
        self.assertEqual(dialog.excluded, {'synthetic-exclude', ''})
        dialog.select_all(False)
        self.click_action(dialog, 'Anuluj')
        self.assertEqual(len(window.visible_rows), 103)
        dialog = self.filter_dialog(window, 'category')
        dialog.select_all(False)
        self.click_action(dialog, 'Zastosuj')
        self.assertEqual(window.visible_rows, ())
        self.assertEqual(window.empty.cget('text'), 'Brak rekordów pasujących do filtrów kolumn.')
        self.assertEqual(window.page, 0)
        dialog = self.filter_dialog(window, 'category')
        self.click_action(dialog, 'Wyczyść filtr')
        self.assertEqual(len(window.visible_rows), 105)

        window.apply_filter('category', frozenset({'synthetic-keep'}))
        self.filter_dialog(window, 'category').select_all(False)
        window.store.current(window.store_keys.index('B'))
        window.store.event_generate('<<ComboboxSelected>>')
        self.assertIsNone(window.filter_dialog)
        self.assertEqual(window.visible_rows, (other_store,))
        self.assertEqual(window.filter_status.get(), 'Po filtrach: 1 z 1 rekordu')
        window.select_tile((0, 1))
        self.assertEqual(window.visible_rows, ())
        window.select_tile((0, 0))
        window.apply_snapshot(window.snapshot)
        self.assertEqual(window.visible_rows, (other_store,))
        self.assertEqual(window.table_state.sort_column, 'sod_serial')
        self.assertEqual(window.table_state.excluded_categories['category'], {'synthetic-keep'})

    def test_calendar_applies_inclusive_dates_and_preserves_the_filter_on_cancel(self):
        december = date(2026, 12, 31)
        january = date(2027, 1, 1)
        early = record('early', end=december, base=december, extended=date(2028, 5, 1))
        late = record('late', end=january, base=december)
        outside = record('outside', end=date(2027, 1, 2), base=december)
        missing = record('blank', end=None, base=december)
        window = self.setup_window(A=[early, late, outside, missing])
        dialog = self.filter_dialog(window, 'source_lease_end')
        calendar = dialog.calendar
        calendar.year.set('2026')
        calendar.month_input.current(11)
        calendar.month_input.event_generate('<<ComboboxSelected>>')
        next(button for button in calendar.days if button.winfo_manager() and button.cget('text') == '31').invoke()
        self.assertEqual(dialog.date_labels[0].cget('text'), '31.12.2026')
        self.assertEqual(dialog.boundary.get(), 1)
        self.assertEqual(dialog.bounds, [december, None])
        next(button for button in calendar.days if button.winfo_manager() and button.cget('text') == '30').invoke()
        self.click_action(dialog, 'Zastosuj')
        self.assertIn('wcześniejsza', dialog.error.cget('text'))
        self.assertFalse(window.table_state.has_filter('source_lease_end'))
        calendar.next.invoke()
        self.assertEqual(calendar.month, january)
        next(button for button in calendar.days if button.winfo_manager() and button.cget('text') == '1').invoke()
        self.click_action(dialog, 'Zastosuj')
        self.assertEqual(window.visible_rows, (early, late))

        dialog = self.filter_dialog(window, 'source_lease_end')
        self.assertEqual(dialog.bounds, [december, january])
        dialog.set_bound(1, None)
        dialog.focus_force()
        self.root.update()
        dialog.event_generate('<Escape>')
        self.assertIsNone(window.filter_dialog)
        self.assertEqual(window.visible_rows, (early, late))
        dialog = self.filter_dialog(window, 'source_lease_end')
        self.click_action(dialog, 'Wyczyść filtr')
        self.assertCountEqual(window.visible_rows, (early, late, outside, missing))
        self.assertEqual(window.filter_status.get(), 'Installed · 4')

    def test_change_of_day_recomputes_current_group_and_preserves_applied_filter(self):
        installed = record('lease', end=date(2027, 2, 15))
        extended = record('extension', end=date(2027, 5, 15), extended=date(2027, 2, 15), status='Long-term extension')
        rows = (installed, extended)
        window = self.setup_window(A=rows)
        with patch('neto_incident_monitor.equipment_ui.date') as clock_date:
            clock_date.today.return_value = date(2026, 12, 31)
            window.select_tile((1, 1))
            window.apply_filter('source_lease_end', (date(2027, 1, 1), None))
            self.assertEqual(window.visible_rows, (installed,))
            window.select_tile((1, 2))
            self.assertEqual(window.visible_rows, (extended,))
            for position in ((1, 1), (1, 2)):
                tile = window.tiles[position]
                self.assertEqual(tile.itemcget(tile.number, 'text'), '1')
            self.filter_dialog(window, 'source_lease_end')
            clock_date.today.return_value = date(2027, 1, 1)
            window.after_cancel(window.calendar_timer)
            window.refresh_calendar()
            self.assertIsNone(window.filter_dialog)
            self.assertEqual(window.visible_rows, ())
            window.select_tile((1, 3))
            self.assertEqual(window.visible_rows, rows)
            self.assertTrue(window.table_state.has_filter('source_lease_end'))


if __name__ == '__main__':
    unittest.main()
