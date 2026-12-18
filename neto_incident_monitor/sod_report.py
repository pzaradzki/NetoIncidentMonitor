"""SOD report 6. Only the session owner advances the browser generator."""
from base64 import b64decode
from contextlib import contextmanager
from io import BytesIO
import re
from threading import Event
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError as BrowserTimeout

from neto_incident_monitor.authentication import (
    clear_login_activity, login_observation, login_surface, set_login_activity, take_manual_password_entry,
)
from neto_incident_monitor.automatic_login import AutomaticLogin
from neto_incident_monitor.browser_actions import navigate_page
from neto_incident_monitor.browser_login import login_step
from neto_incident_monitor.favorites import HOME
from neto_incident_monitor.login_diagnostics import readiness_facts
from neto_incident_monitor.login_observation import origin_kind, owned_pages
from neto_incident_monitor.equipment_data import REQUIRED_FIELDS, OPTIONAL_FIELDS, EquipmentImportError
from neto_incident_monitor.read_errors import Cancelled


REPORT_URL = 'https://sod.leroymerlin.pl/PlusWorkflow/CreateSavedReport.do?reportId=6'
FILTER_URL = 'https://sod.leroymerlin.pl/PlusWorkflow/ReportFilter.do'
MAX_BYTES = 32 * 1024 * 1024
LIMITS = {'sod_open': 30, 'sod_login': 180, 'sod_filter': 60, 'sod_download': 150}
MESSAGES = {
    'sod_open': 'Łączenie z SOD…',
    'sod_login': 'Sprawdzanie dostępu do raportu SOD…',
    'sod_auto': 'Automatyczne logowanie do ADEO…',
    'sod_manual': 'Dokończ logowanie do ADEO w oknie Chromium.',
    'sod_saved': 'Potwierdź zapis hasła w oknie aplikacji.',
    'sod_return': 'Powrót do raportu SOD…',
    'sod_filter': 'Generowanie raportu SOD…',
    'sod_download': 'Pobieranie raportu SOD…',
    'sod_parse': 'Sprawdzanie pobranego raportu…',
}
ERRORS = {
    'sod_session': 'Brak aktywnej sesji. Połącz się z ServiceNow i ponów pobieranie.',
    'sod_access': 'Brak dostępu do raportu SOD. Sprawdź logowanie i uprawnienia.',
    'sod_form': 'Raport SOD ma inny układ lub aktywne ograniczenia. Sprawdź raport nr 6.',
    'sod_result': 'Nie udało się potwierdzić liczby urządzeń lub odnośnika Excel w SOD.',
    'sod_empty': 'SOD zwrócił pusty raport. Import został zatrzymany.',
    'sod_count': 'Liczba urządzeń w pliku różni się od wyniku SOD. Pobierz raport ponownie.',
    'sod_timeout': 'Przekroczono czas oczekiwania na SOD. Spróbuj ponownie.',
    'sod_transfer': 'Pobieranie raportu SOD zostało przerwane. Spróbuj ponownie.',
    'sod_busy': 'Pobieranie z SOD jest już w toku.',
}


def total_rows(summary):
    match = re.fullmatch(r'Wyświetlono\s+1\s*[-–]\s*(\d+)\s+z\s+(\d{1,3}(?:[,\s.]\d{3})+|\d+)',
                         summary.strip())
    if not match:
        raise EquipmentImportError('sod_result')
    count = int(re.sub(r'\D', '', match[2]))
    if not count:
        raise EquipmentImportError('sod_empty')
    if not 0 < int(match[1]) <= count:
        raise EquipmentImportError('sod_result')
    return count


# Validate and activate the same SOD control in one DOM task. A hidden background
# tab may not produce animation frames for a physical click. Never retry a POST.
SUBMIT_REPORT = """(button, expected) => {
    const form = button.form;
    if (location.href !== expected.url || !form || form.method !== 'post' ||
        form.action.split('?')[0] !== expected.endpoint || button.hasAttribute('formaction') ||
        !button.isConnected || button.matches(':disabled,[aria-disabled=true]') ||
        !button.getClientRects().length || getComputedStyle(button).visibility !== 'visible') return false;
    const rows = [...form.querySelectorAll('tr')].filter(row =>
        row.cells.length === 6 && row.cells[0].querySelector('input[type=checkbox]'));
    const fields = new Set(expected.fields);
    if (rows.length !== fields.size || !rows.every(r => {
        const inputs = [...r.cells[3].querySelectorAll('input:not([type=hidden]),textarea,select')];
        return fields.delete(r.cells[1].innerText.trim()) && inputs.length && inputs.every(i => !i.value)
            && !r.cells[0].querySelector('input[type=checkbox]').checked;
    })) return false;
    button.click();
    return true;
}"""

# Fetch the actual link in its own document. The handle is never attached to window.
# Returning the state immediately keeps the Playwright owner available to ServiceNow.
START_TRANSFER = """(link, options) => {
    const state = {status: 'pending', chunks: [], size: 0};
    const url = new URL(link.href);
    if (url.origin !== location.origin || url.origin + url.pathname !== options.endpoint
        || url.username || url.password) return {status: 'sod_result'};
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), options.timeout);
    (async () => {
        try {
            const response = await fetch(url, {credentials: 'same-origin', mode: 'same-origin',
                redirect: 'error', cache: 'no-store', signal: controller.signal});
            if (response.status === 401 || response.status === 403) return state.status = 'sod_access';
            if (response.status !== 200 || !response.body) return state.status = 'sod_transfer';
            if (/html|json/i.test(response.headers.get('content-type') || '')) return state.status = 'sod_access';
            const reader = response.body.getReader();
            while (true) {
                const {done, value} = await reader.read();
                if (done) break;
                state.size += value.length;
                if (state.size > options.limit) {
                    controller.abort();
                    return state.status = 'size';
                }
                state.chunks.push(value);
            }
            state.file = new Blob(state.chunks);
            state.chunks = [];
            state.status = state.size ? 'ready' : 'sod_transfer';
        } catch (_) {
            state.status = controller.signal.aborted ? 'sod_timeout' : 'sod_transfer';
        } finally { clearTimeout(timer); }
    })();
    return state;
}"""

READ_CHUNK = """async (state, offset) => {
    if (state.status !== 'ready') return {status: state.status};
    const reader = new FileReader();
    const data = await new Promise((resolve, reject) => {
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = reject;
        reader.readAsDataURL(state.file.slice(offset, offset + 262144));
    });
    return {status: 'ready', size: state.size, data};
}"""


class SodRequest:
    def __init__(self, stop, results, log):
        self.stop, self.results, self.log = stop, results, log
        self.done = Event()
        self.abandoned = Event()
        self.error = None
        self.report = None

    def finish(self, error=None):
        self.error = error
        self.done.set()

    @contextmanager
    def stage(self, stage):
        start = monotonic()
        limit = LIMITS[stage]
        self.results.put(('progress', MESSAGES[stage], None, self.log))
        self.log.record('equipment_import', equipment_stage=stage, outcome='started', timeout_ms=limit*1000)
        outcome = 'error'
        try:
            yield start + limit
            outcome = 'returned'
        except (Cancelled, GeneratorExit):
            outcome = 'cancelled'
            raise
        finally:
            self.log.record('equipment_import', equipment_stage=stage, outcome=outcome,
                            duration_ms=round((monotonic()-start)*1000))

    def run(self, monitor, runtime, closed, password_save=None):
        page = None
        try:
            self.check(closed)
            with self.stage('sod_open'):
                start = monotonic()
                page = monitor.context.new_page()
                set_login_activity(page)
                page.set_default_timeout(2000)
                monitor.bring_to_front()
                self.log.record('equipment_import', equipment_stage='sod_tab', outcome='returned',
                                duration_ms=round((monotonic() - start) * 1000))
                navigate_page(page, REPORT_URL, closed, timeout=LIMITS['sod_open']*1000)
            yield from self.form(page, monitor, runtime, closed, password_save)
            self.report = yield from self.download(page, closed)
        except (Cancelled, GeneratorExit):
            self.error = 'sod_session'
            raise
        except EquipmentImportError as exc:
            self.error = exc.reason
        except BrowserTimeout:
            self.error = 'sod_timeout'
        except Exception:
            self.error = 'sod_transfer'
        finally:
            start = monotonic()
            cleanup = 'returned'
            if page is not None:
                clear_login_activity(page)
            try:
                if page is not None and not page.is_closed():
                    try:
                        for popup in reversed(owned_pages(page)):
                            popup.close()
                    finally:
                        page.close()
            except Exception:
                cleanup = 'error'
            self.log.record('equipment_import', equipment_stage='sod_cleanup', outcome=cleanup,
                            duration_ms=round((monotonic() - start) * 1000))
            self.done.set()

    def check(self, closed, deadline=None):
        if self.stop.is_set() or closed.is_set() or self.abandoned.is_set():
            raise Cancelled()
        if deadline is not None and monotonic() >= deadline:
            raise EquipmentImportError('sod_timeout')

    def login(self, page, runtime, closed, deadline, button, password_save):
        manual = False
        progress = None
        reopened = False
        landing_since = None
        started = monotonic()

        def enabled():
            return (not manual and not closed.is_set() and not self.stop.is_set()
                    and not self.abandoned.is_set() and monotonic() < deadline
                    and runtime.options.snapshot()['auto_login'])

        def notify(stage):
            nonlocal progress
            if progress != stage:
                progress = stage
                self.results.put(('progress', MESSAGES[stage], None, self.log))
                self.log.record('equipment_import', equipment_stage=stage,
                                duration_ms=round((monotonic() - started) * 1000),
                                outcome='authentication' if stage == 'sod_manual' else 'started')

        automatic = AutomaticLogin(diagnostics=self.log, enabled=enabled)
        try:
            while not button.count():
                self.check(closed, deadline)
                surface = login_surface(page, HOME)
                popup = surface is not page
                if popup or origin_kind(page.url) == 'adeo_identity':
                    landing_since = None
                    set_login_activity(surface, page)
                    alias = 'owned_popup' if popup else 'main'
                    observed = login_observation(surface, HOME, surface=alias)
                    self.log.inspect(surface, automatic, target=HOME, surface_alias=alias)
                    # Allow an automatic relay to finish even with auto-login disabled.
                    if not runtime.options.snapshot()['auto_login']:
                        manual = True
                    actionable = (observed.facts.get('account_count') or observed.facts.get('password_count')
                                  or observed.facts.get('intervention') or popup)
                    if actionable or monotonic() - started >= 2:
                        runtime.login_rendering.diagnostics = self.log
                        _, required = login_step(surface, observed, automatic, self.log, enabled(),
                                                 popup, runtime, runtime.secondary_visibility)
                        manual = manual or required or runtime.rendering_failed
                        notify('sod_manual' if manual else 'sod_auto')
                elif urlsplit(page.url).hostname == urlsplit(REPORT_URL).hostname:
                    if progress in ('sod_auto', 'sod_manual'):
                        notify('sod_return')
                    if landing_since is None:
                        landing_since = monotonic()
                    if not reopened and monotonic() - landing_since >= 2:
                        reopened = True
                        landing_since = None
                        self.log.record('equipment_import', equipment_stage='sod_reopen',
                                        outcome='started', attempt=1)
                        navigate_page(page, REPORT_URL, closed,
                                      timeout=max(1, int(min(LIMITS['sod_open'], deadline - monotonic()) * 1000)))
                        yield
                        continue
                    if reopened and monotonic() - landing_since >= 10:
                        raise EquipmentImportError('sod_access')
                elif monotonic() - started >= 10:
                    raise EquipmentImportError('sod_access')
                yield
            self.check(closed, deadline)
            if page.url != REPORT_URL:
                raise EquipmentImportError('sod_form')
            if reopened:
                self.log.record('equipment_import', equipment_stage='sod_reopen', outcome='returned', attempt=1)
            if (password_save and runtime and runtime.options.snapshot()['auto_login']
                    and take_manual_password_entry(page)):
                notify('sod_saved')
                if not (yield from password_save(page, self.log, lambda: self.check(closed, deadline))):
                    raise Cancelled()
        finally:
            clear_login_activity(page)
            if runtime is not None and runtime.secondary_login is not None:
                runtime.end_secondary_login()

    def form(self, page, monitor, runtime, closed, password_save=None):
        button = page.get_by_role('button', name='Filtruj', exact=True)
        excel = page.get_by_role('link', name='Excel', exact=True)
        if not button.count():
            # SOD can redirect to ADEO via a short-lived intermediate page.
            with self.stage('sod_login') as deadline:
                yield from self.login(page, runtime, closed, deadline, button, password_save)
        clear_login_activity(page)
        with self.stage('sod_filter') as deadline:
            self.check(closed, deadline)
            if page.url != REPORT_URL or button.count() != 1 or excel.count():
                raise EquipmentImportError('sod_form')
            self.check(closed, deadline)
            start = monotonic()
            try:
                submitted = button.evaluate(SUBMIT_REPORT, {
                    'url': REPORT_URL, 'endpoint': FILTER_URL,
                    'fields': sorted((REQUIRED_FIELDS | OPTIONAL_FIELDS) - {'Lp.'})})
            except Exception as error:
                self.log.record('equipment_import', equipment_stage='sod_submit', outcome='error',
                                duration_ms=round((monotonic() - start) * 1000), **readiness_facts(error))
                raise
            self.log.record('equipment_import', equipment_stage='sod_submit',
                            outcome='returned' if submitted is True else 'error',
                            duration_ms=round((monotonic() - start) * 1000))
            if submitted is not True:
                raise EquipmentImportError('sod_form')
            # Querying a locator on the outgoing document can wait for the POST
            # response. Let the session run due reads until navigation commits.
            while True:
                yield
                self.check(closed, deadline)
                if page.url == REPORT_URL:
                    continue
                if urlsplit(page.url).hostname != urlsplit(REPORT_URL).hostname:
                    raise EquipmentImportError('sod_access')
                if excel.count():
                    break
                if page.get_by_text(re.compile(r'^Wyświetlono\s+0\s*[-–]\s*0\s+z\s+0$')).count():
                    raise EquipmentImportError('sod_empty')

    def download(self, page, closed):
        with self.stage('sod_download') as deadline:
            self.check(closed, deadline)
            excel = page.get_by_role('link', name='Excel', exact=True)
            summary = page.get_by_text(re.compile(r'^Wyświetlono\s+'))
            if (page.url.split('?')[0] != FILTER_URL or excel.count() != 1 or summary.count() != 1
                    or not summary.is_visible() or not excel.is_visible()):
                raise EquipmentImportError('sod_result')
            count = total_rows(summary.inner_text())
            handle = excel.evaluate_handle(START_TRANSFER, {
                'endpoint': FILTER_URL, 'limit': MAX_BYTES, 'timeout': LIMITS['sod_download']*1000})
            file = BytesIO()
            while True:
                yield
                self.check(closed, deadline)
                part = handle.evaluate(READ_CHUNK, file.tell())
                status = part['status']
                if status == 'pending':
                    continue
                if status != 'ready':
                    raise EquipmentImportError(status if status in ERRORS or status == 'size' else 'sod_transfer')
                chunk = b64decode(part['data'], validate=True)
                if not chunk or not file.tell() + len(chunk) <= part['size'] <= MAX_BYTES:
                    raise EquipmentImportError('sod_transfer')
                file.write(chunk)
                if file.tell() == part['size']:
                    file.seek(0)
                    return file, count
