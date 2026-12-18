"""Offline diagnostics for the built EXE; never uses the user's browser profile."""
import json
import tempfile
from pathlib import Path


def check_equipment(root, directory):
    from io import BytesIO
    from threading import Event
    from time import monotonic, sleep

    from neto_incident_monitor.equipment_data import EquipmentRecord, load_equipment
    from neto_incident_monitor.equipment_export import export_equipment
    from neto_incident_monitor.equipment_store import EquipmentStore
    from neto_incident_monitor.equipment_ui import EquipmentWindow
    from neto_incident_monitor.login_diagnostics import LoginDiagnostics

    stop = Event()
    workbook = directory / 'equipment.xlsx'
    records = (
        EquipmentRecord('sample-monitor', 'Sklep testowy', 'Monitor', '', 'Installed', None, None, None,
                        ('', '000123', '')),
        EquipmentRecord('sample-phone', 'Sklep testowy', 'Smartphone', '', 'Installed', None, None, None,
                        ('', '123456789012347', '')),
    )
    assert export_equipment(workbook, records, stop) == 2
    snapshot = load_equipment(workbook, stop, LoginDiagnostics(source='equipment'))
    database = directory / 'equipment.sqlite3'
    store = EquipmentStore(database)
    store.save(store.compare(snapshot, stop), stop)
    window = EquipmentWindow(root, database_path=database,
                             download_sod=lambda *_: (BytesIO(workbook.read_bytes()), len(records)))
    try:
        deadline = monotonic() + 10
        while window.stop_import is not None and monotonic() < deadline:
            root.update()
            sleep(.01)
        assert window.stop_import is None and window.snapshot.row_count == 2
        assert window.table.heading('asset_id_sl', 'text') == 'Asset ID'
        assert window.exclusions_button.master.pack_slaves()[-2:] == [window.phones_button, window.exclusions_button]
        for tile in window.tiles.values():
            assert tile.itemcget(tile.icon, 'image')
            left, top, right, bottom = tile.coords(tile.info_circle)
            assert (right - left, bottom - top) == (14, 14)
            assert top == tile.winfo_width() - right
        window.request_import(show_guide=True)
        guide = window.import_guide
        for page in (2, 3):
            guide.show(page)
            assert any(hasattr(child, 'photo') for frame in guide.body.winfo_children()
                       for child in frame.winfo_children())
        guide.finish()
        window.sod_button.invoke()
        while window.prepared_import is None and monotonic() < deadline:
            root.update()
            sleep(.01)
        assert window.prepared_import is not None
        dialog = window.import_confirmation
        dialog.tk.call(dialog.protocol('WM_DELETE_WINDOW'))
        root.update()
        assert window.prepared_import is None
        for column, example in enumerate(('od 1 do 31 marca', '„Przedłużona data” to 20 czerwca', 'od 1 kwietnia'), start=1):
            assert example in window.tiles[1, column].info_tooltip.text
        window.select_tile((1, 0))
        assert len(window.visible_rows) == 2
        window.phones_button.invoke()
        assert [row.device for row in window.visible_rows] == ['sample-monitor']
        window.phones_button.invoke()
        window.search_query.set('000123')
        while window.search_timer is not None and monotonic() < deadline:
            root.update()
            sleep(.01)
        assert [row.device for row in window.visible_rows] == ['sample-monitor']
    finally:
        window.destroy()


def main(output):
    import sys
    import tkinter as tk
    import pystray
    import plyer.platforms.win.notification
    from PIL import Image
    from playwright.sync_api import sync_playwright
    from neto_incident_monitor.runtime_paths import DATA, ROOT
    from neto_incident_monitor.app import App
    from neto_incident_monitor.history import History
    from neto_incident_monitor.tray import Tray
    from neto_incident_monitor import __version__
    result = {"frozen": bool(getattr(sys, "frozen", False)),
              "version": __version__}
    try:
        window = tk.Tk()
        window.withdraw()
        with tempfile.TemporaryDirectory(prefix="sn-smoke-") as directory:
            app = App(window, history_path=Path(directory) / "history.json", apply_startup=False)
            window.update()
            result["window_title"] = window.title()
            assert window.title() == f"Neto Incident Monitor v{__version__}"
            result["ui"] = "ok"
            from neto_incident_monitor.theme import SURFACE
            for tile in app.threatened_view.tiles:
                assert all(widget.cget('background') == SURFACE for widget in (tile, *tile.labels))
            result["metric_backgrounds"] = "ok"
            check_equipment(window, Path(directory))
            result["equipment"] = "ok"
            if app.tray:
                app.tray.stop()
        window.destroy()
        if result['frozen']:
            from datetime import datetime, timezone
            from neto_incident_monitor.analytics_config import (PACKAGED_CONFIG, SCOPE_KEYS, dashboard_scope,
                                                               has_dashboard_scope, held_queries, load_config,
                                                               lost_incidents_query, monthly_query, request_queries,
                                                               stale_l1_query)
            from neto_incident_monitor.threatened_api import build_query

            config = load_config()
            defaults = load_config(PACKAGED_CONFIG)
            assert not set(SCOPE_KEYS).intersection(defaults)
            result['dashboard_scope_present'] = has_dashboard_scope(config)
            local_path = DATA / 'dashboard-api.json'
            result['dashboard_local_config_present'] = local_path.is_file()
            if local_path.is_file():
                local = load_config(local_path)
                assert dashboard_scope(config) == dashboard_scope(local)
                overrides = sorted(key for key in defaults.keys() & local.keys() if local[key] != defaults[key])
                assert all(config[key] == local[key] for key in overrides)
                result['dashboard_local_overrides'] = overrides
            else:
                assert not result['dashboard_scope_present']
                config = {**config, 'assignees': ['1' * 32], 'locations': ['2' * 32]}
                result['dashboard_local_overrides'] = []
            monthly_query(config, 2026, 11, unassigned=True)
            lost_incidents_query(config)
            held_queries(config)
            stale_l1_query(config)
            request_queries(config)
            build_query(config, datetime(2026, 11, 1, tzinfo=timezone.utc))
            result['dashboard_config'] = 'ok'
        from neto_incident_monitor.data_validation import preflight, StartupDataError
        with tempfile.TemporaryDirectory(prefix='sn-validation-') as directory:
            config = Path(directory) / 'config.json'
            config.write_text('{invalid', encoding='utf-8')
            try:
                preflight(config, Path(directory) / 'history.json')
                raise AssertionError('Invalid configuration accepted')
            except StartupDataError as error:
                assert error.category == 'invalid'
                assert config.read_text(encoding='utf-8') == '{invalid'
                result['startup_validation'] = 'ok'
        with sync_playwright() as playwright:
            executable = Path(playwright.chromium.executable_path).resolve()
            result['browser_from_bundle'] = executable.is_relative_to((ROOT / 'browsers').resolve())
            if result['frozen']:
                assert result['browser_from_bundle'] and executable.is_file()
            browser = playwright.chromium.launch(headless=True, channel='chromium', executable_path=str(executable))
            try:
                page = browser.new_page(offline=True)
                page.set_content("<title>Bundle OK</title><p>Offline test</p>")
                assert page.title() == "Bundle OK"
                result["browser"] = "ok"
                result["browser_version"] = browser.version
            finally:
                browser.close()
        result["ok"] = True
    except Exception as error:
        result["ok"] = False
        result["error_type"] = type(error).__name__
        raise
    finally:
        output.write_text(json.dumps(result, indent=2), encoding="utf-8")
