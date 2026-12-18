"""Only synthetic workbook data and browser facts."""
from io import BytesIO
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from neto_incident_monitor.equipment_data import EquipmentImportError, OPTIONAL_FIELDS, REQUIRED_FIELDS
from neto_incident_monitor.equipment_store import EquipmentStore
from neto_incident_monitor.equipment_ui import run_equipment_job
from neto_incident_monitor.login_diagnostics import LoginDiagnostics
from neto_incident_monitor.read_errors import Cancelled
from neto_incident_monitor.shared_session import SharedSession
from neto_incident_monitor.sod_report import FILTER_URL, REPORT_URL, SodRequest, total_rows
from tests.test_equipment import write_book


class ReportTests(TestCase):
    def test_summary_requires_unambiguous_first_page_and_positive_total(self):
        for value in ('58,110', '58110', '58 110', '58\u00a0110', '58.110'):
            self.assertEqual(total_rows('Wyświetlono 1 - 20 z ' + value), 58110)
        for text in ('', '1 - 20', 'Wyświetlono 21 - 40 z 50', 'Wyświetlono 1 - 20 z 8',
                     'Wyświetlono 1 - 20 z 8,2', 'Wyświetlono 1 - 0 z 0'):
            with self.assertRaises(EquipmentImportError):
                total_rows(text)

    def setUp(self):
        self.monitor = Mock()
        self.page = self.monitor.context.new_page.return_value
        self.page.url = REPORT_URL
        self.page.context.pages = [self.page, self.monitor]
        self.monitor.is_closed.return_value = False
        self.monitor.opener.return_value = None
        self.page.is_closed.return_value = False
        self.button = Mock()
        self.link = Mock()
        self.page.get_by_role.side_effect = lambda role, **_: self.button if role == 'button' else self.link
        self.button.count.return_value = 1
        self.link.count.return_value = 0
        self.page.get_by_text.return_value.count.return_value = 0
        self.button.evaluate.return_value = True
        self.request = SodRequest(Event(), SimpleQueue(), Mock())
        self.steps = self.request.run(self.monitor, Mock(), Event())
        self.addCleanup(self.steps.close)

    def test_login_landing_page_reopens_report_only_once(self):
        self.page.url = 'https://sod.leroymerlin.pl/PlusWorkflow/'
        self.button.count.side_effect = [0, 0, 0, 1, 1]
        def reopen(page, url, *_args, **_kwargs):
            page.url = url
        with patch('neto_incident_monitor.sod_report.monotonic', return_value=1) as clock, \
                patch('neto_incident_monitor.sod_report.navigate_page', side_effect=reopen) as navigate:
            form = self.request.form(self.page, self.monitor, Mock(), Event())
            self.addCleanup(form.close)
            next(form)
            navigate.assert_not_called()
            clock.return_value = 4
            next(form)
            navigate.assert_called_once()
            self.assertEqual(self.page.url, REPORT_URL)
            self.button.evaluate.assert_not_called()
            next(form)
            self.button.evaluate.assert_called_once()

    def test_session_loss_or_shutdown_removes_queued_work_without_cycle(self):
        for shutdown in (False, True):
            session = SharedSession(Mock(), Path('unused'))
            session.connected = True
            def disconnect():
                if shutdown:
                    session.closed.set()
                else:
                    session.connected = False
            session.app.schedule.request.side_effect = disconnect
            with self.assertRaises(Cancelled if shutdown else EquipmentImportError):
                session.download_sod(Event(), SimpleQueue(), LoginDiagnostics(source='equipment'))
            self.assertIsNone(session.work.next_scope())

    def test_failure_to_write_diagnostics_does_not_interrupt_cleanup(self):
        self.request.log = LoginDiagnostics(source='equipment')
        with patch('neto_incident_monitor.login_diagnostics._logger.info', side_effect=OSError('private')):
            self.start_result()
            self.link.evaluate_handle.return_value.evaluate.return_value = {'status': 'sod_access'}
            list(self.steps)
        self.assertEqual(self.request.error, 'sod_access')
        self.page.close.assert_called_once()
        self.assertTrue(self.request.done.is_set())

    def test_timeout_without_export_and_stop_before_navigation(self):
        with patch('neto_incident_monitor.sod_report.monotonic', return_value=0) as clock:
            with patch('neto_incident_monitor.sod_report.navigate_page'):
                next(self.steps)
            clock.return_value = 1000
            self.assertEqual(list(self.steps), [])
        self.assertEqual(self.request.error, 'sod_timeout')
        self.request.stop.set()
        with self.assertRaises(Cancelled):
            next(self.request.run(self.monitor, Mock(), Event()))
        self.monitor.context.new_page.assert_called_once()

    def test_refuse_restricted_changed_and_stale_reports(self):
        for invalid in ('stale', 'duplicate'):
            self.setUp()
            if invalid == 'stale':
                self.link.count.return_value = 1
            else:
                self.button.count.return_value = 2
            with patch('neto_incident_monitor.sod_report.navigate_page'):
                self.assertEqual(list(self.steps), [])
            self.assertEqual(self.request.error, 'sod_form')
            self.button.evaluate.assert_not_called()
            self.page.close.assert_called_once()
            self.monitor.close.assert_not_called()

    def start_result(self):
        with patch('neto_incident_monitor.sod_report.navigate_page'):
            next(self.steps)
        self.button.evaluate.assert_called_once()
        self.page.url = FILTER_URL
        self.link.count.return_value = 1
        summary = self.page.get_by_text.return_value
        summary.count.return_value = 1
        summary.inner_text.return_value = 'Wyświetlono 1 - 20 z 30'

    def test_late_result_cancel_does_not_close_monitor(self):
        self.start_result()
        next(self.steps)
        self.request.stop.set()
        with self.assertRaises(Cancelled):
            next(self.steps)
        self.assertTrue(self.request.done.is_set())
        self.assertIsNone(self.request.report)
        self.page.close.assert_called_once()
        self.monitor.close.assert_not_called()

    def test_does_not_query_outgoing_document_while_waiting_for_post(self):
        with patch('neto_incident_monitor.sod_report.navigate_page'):
            next(self.steps)
        self.link.count.reset_mock()
        next(self.steps)
        self.link.count.assert_not_called()
        self.button.evaluate.assert_called_once()
        self.request.stop.set()
        with self.assertRaises(Cancelled):
            next(self.steps)
        self.assertTrue(self.request.done.is_set())

    def test_ambiguous_link(self):
        self.start_result()
        self.link.count.return_value = 2
        self.assertEqual(list(self.steps), [])
        self.assertEqual(self.request.error, 'sod_result')
        self.link.evaluate_handle.assert_not_called()

    def test_interrupted_transfer_discards_partial_file(self):
        self.start_result()
        self.link.evaluate_handle.return_value.evaluate.side_effect = [
            {'status': 'pending'}, {'status': 'ready', 'data': 'YWJj', 'size': 6}, RuntimeError('private')]
        list(self.steps)
        self.assertIsNone(self.request.report)
        self.assertEqual(self.request.error, 'sod_transfer')
        self.page.close.assert_called_once()

    def test_session_loss_before_filter(self):
        with patch('neto_incident_monitor.sod_report.navigate_page'):
            next(self.steps)
        self.page.url = 'https://example.invalid/'
        list(self.steps)
        self.assertEqual(self.request.error, 'sod_access')

    def test_only_complete_workbook_reaches_preview(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            repository = EquipmentStore(folder / 'equipment.sqlite3')
            fields = sorted(OPTIONAL_FIELDS | REQUIRED_FIELDS)
            cells = ['PRIVATE-VALUE' if key not in ('asset_status',) else 'Installed' for key in fields]
            payload = write_book(folder/'test.xlsx', [cells], fields=fields).read_bytes()
            for expected, error in ((0, 'sod_empty'), (2, 'sod_count'), (1, None)):
                results = SimpleQueue()
                stream = BytesIO(payload)
                with self.assertLogs('neto.login_diagnostics', level='INFO') as capture:
                    run_equipment_job('sod_queue', repository, lambda *_: (stream, expected), Event(), results,
                                      LoginDiagnostics(source='equipment'))
                self.assertTrue(stream.closed)
                self.assertEqual(results.get()[0], 'progress')
                outcome, preview, reason, _ = results.get()
                self.assertEqual(reason, error)
                self.assertEqual(outcome, 'error' if error else 'returned')
                self.assertEqual(preview is None, bool(error))
                self.assertIsNone(repository.load(Event()))
                self.assertIn('sod_expected_rows', str(capture.output))
                self.assertNotIn('PRIVATE-VALUE', str(capture.output))


class SodLoginTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(headless=True)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        from neto_incident_monitor.authentication import install_input_guard
        from neto_incident_monitor.browser_policy import BrowserOptions, BrowserRuntime
        from tests.test_login_stabilization import CARD
        from tools.check_sod_session import route_report
        self.ctx = self.browser.new_context()
        self.addCleanup(self.ctx.close)
        install_input_guard(self.ctx)
        self.monitor = self.ctx.new_page()
        self.page = self.ctx.new_page()
        self.ctx.route('**/*', lambda route: route_report(route))
        self.ctx.route('https://idpb2e.adeo.com/**', lambda route: route.fulfill(
            body='<ul id="existingAccountsSelectionList">' + CARD + '</ul>', content_type='text/html'))
        self.window = Mock()
        self.window.is_hidden.return_value = True
        self.window.is_visible.return_value = False
        self.log = LoginDiagnostics(source='equipment')
        self.runtime = BrowserRuntime(self.monitor, BrowserOptions(dict(auto_login=True, hide_browser=True)),
                                      lambda: self.window, Mock(), self.log, Mock())
        self.runtime.session_visibility = True
        self.addCleanup(self.runtime.close)
        self.request = SodRequest(Event(), SimpleQueue(), self.log)
        self.page.goto('https://idpb2e.adeo.com/login?private=SECRET_URL')
        self.monitor.bring_to_front()
        self.session = SharedSession(Mock(), Path('unused'))
        self.session.runtime = self.runtime
        self.steps = self.request.form(self.page, self.monitor, self.runtime, Event(),
                                       self.session.password_save_steps)
        self.addCleanup(self.steps.close)

    def test_invalid_form_never_submits(self):
        for mutation in (
            "document.querySelector('input').checked = true",
            "document.querySelector('tr').remove()",
            "document.querySelector('form').action = 'https://example.invalid/'",
            "document.querySelector('[type=submit]').disabled = true",
            "document.querySelectorAll('tr')[1].cells[1].innerText = document.querySelector('tr').cells[1].innerText",
        ):
            with self.subTest(mutation=mutation):
                self.page.goto(REPORT_URL)
                self.page.evaluate("document.addEventListener('submit', e => {e.preventDefault(); window.posted=true})")
                self.page.evaluate(mutation)
                with self.assertRaises(EquipmentImportError) as error:
                    list(self.request.form(self.page, self.monitor, self.runtime, Event()))
                self.assertEqual(error.exception.reason, 'sod_form')
                self.assertFalse(self.page.evaluate('!!window.posted'))

    def test_select_one_submit_once_and_return_without_showing_window(self):
        from tests.test_login_stabilization import FORM
        from neto_incident_monitor.automatic_login import AutomaticLogin
        with self.assertLogs('neto.login_diagnostics', level='INFO') as capture:
            next(self.steps)
            self.assertEqual(self.page.evaluate('window.selections'), 1)
            self.page.evaluate("html => document.body.innerHTML = html", FORM)
            with patch.object(AutomaticLogin, 'autofilled', return_value=True):
                next(self.steps)
                next(self.steps)
            self.assertEqual(self.page.evaluate('window.clicks'), 1)
            self.page.goto(REPORT_URL)
            for _ in self.steps:
                # The session normally pumps browser events between steps.
                self.page.wait_for_timeout(10)
        self.window.show.assert_not_called()
        self.assertIs(self.runtime.page, self.monitor)
        self.assertIsNone(self.runtime.secondary_login)
        self.assertIsNone(self.runtime.login_rendering.client)
        output = str(capture.output)
        self.assertIn('sod_auto', output)
        self.assertIn('account_clicked', output)
        self.assertIn(self.log.read_id, output)
        self.assertNotIn('SECRET_URL', output)
        self.assertNotIn('SYNTHETIC_SECRET', output)

    def test_disabled_then_enabled_does_not_take_over_or_hide(self):
        self.runtime.options.update(auto_login=False)
        next(self.steps)
        self.runtime.options.update(auto_login=True)
        self.runtime.set_activity('filters')
        next(self.steps)
        self.assertTrue(self.runtime.manual_required)
        self.assertIs(self.runtime.secondary_login, self.page)
        self.assertIsNone(self.page.evaluate('window.selections'))
        self.window.show.assert_called_once()
        self.request.stop.set()
        with self.assertRaises(Cancelled):
            next(self.steps)
        self.assertIsNone(self.runtime.secondary_login)
        self.assertFalse(self.runtime.manual_required)
        self.assertFalse(self.monitor.is_closed())

    def test_multiple_accounts_require_user_even_after_form_replacement(self):
        from tests.test_login_stabilization import CARD, FORM
        self.page.set_content('<ul id="existingAccountsSelectionList">' + CARD * 2 + '</ul>')
        next(self.steps)
        self.assertTrue(self.runtime.manual_required)
        self.assertIsNone(self.page.evaluate('window.selections'))
        self.page.evaluate("html => document.body.innerHTML = html", FORM)
        with patch('neto_incident_monitor.automatic_login.AutomaticLogin.autofilled', return_value=True):
            next(self.steps)
        self.assertIsNone(self.page.evaluate('window.clicks'))

    def test_cancel_between_selection_and_autofill_never_submits(self):
        from tests.test_login_stabilization import FORM
        next(self.steps)
        self.page.evaluate('html => document.body.innerHTML=html', FORM)
        self.request.stop.set()
        with patch('neto_incident_monitor.automatic_login.AutomaticLogin.autofilled', return_value=True):
            with self.assertRaises(Cancelled):
                next(self.steps)
        self.assertIsNone(self.page.evaluate('window.clicks'))
        self.assertIsNone(self.runtime.secondary_login)

    def test_debug_visibility_change_during_login_is_not_rolled_back(self):
        next(self.steps)
        self.runtime.options.toggle_debug_browser()
        self.runtime.tick()
        self.steps.close()
        self.assertTrue(self.runtime.debug_show_browser)
        self.assertIs(self.runtime.page, self.monitor)
        self.assertIsNone(self.runtime.login_rendering.client)

    def test_password_save_wait_yields_and_cancels_only_its_prompt(self):
        from neto_incident_monitor.authentication import set_login_activity
        self.page.evaluate("document.body.innerHTML = '<input type=password>'")
        set_login_activity(self.page)
        self.page.locator('input').press('x')
        next(self.steps)
        self.page.goto(REPORT_URL)
        next(self.steps)
        event, prompt = self.session.app.events.put.call_args.args[0]
        self.assertEqual(event, 'session_password_save')
        self.assertFalse(prompt['done'].is_set())
        self.session.sod_steps = self.steps
        self.session.close_sod()
        self.assertTrue(prompt['done'].is_set())
        self.assertIsNone(self.runtime.secondary_login)
        self.assertFalse(self.monitor.is_closed())
