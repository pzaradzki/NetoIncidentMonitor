"""Isolated Windows timing check. Synthetic SOD and monitor reads, no production data."""
from math import ceil
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, patch

from playwright.sync_api import sync_playwright

from neto_incident_monitor.browser_session import open_context
from neto_incident_monitor.browser_policy import BrowserOptions, BrowserRuntime
from neto_incident_monitor.equipment_export import SOD_COLUMNS
from neto_incident_monitor.monitoring import ReadPart, Schedule
from neto_incident_monitor.shared_session import SharedSession
from neto_incident_monitor.sod_report import REPORT_URL, FILTER_URL, MESSAGES


def route_report(route, *, payload=b'test', count=1):
    if route.request.url == REPORT_URL:
        fields = ''.join(f'<tr><td><input type="checkbox"></td><td>{name}</td>'
                         '<td></td><td><input></td><td></td><td></td></tr>' for name, *_ in SOD_COLUMNS[1:])
        body = (f'<form method="post" action="{FILTER_URL}"><table>{fields}</table>'
                '<input type="submit" value="Filtruj"></form>')
    elif route.request.url == FILTER_URL and route.request.method == 'POST':
        body = (f'<div>Wyświetlono 1 - {min(count,20)} z {count}</div><a href="{FILTER_URL}?export=1">Excel</a>'
                '<script>const real = window.fetch; window.fetch = async (...args) => {'
                'await new Promise(r=>setTimeout(r,1400));return real(...args)}</script>')
    elif route.request.url == FILTER_URL + '?export=1':
        route.fulfill(body=payload, content_type='application/octet-stream')
        return
    else:
        route.abort()
        return
    route.fulfill(body=body, content_type='text/html; charset=utf-8')


def measure(page, report, *, login=None, duration=3.5):
    app = SimpleNamespace(events=SimpleQueue(), schedule=Schedule())
    session = SharedSession(app, Path('unused'))
    session.connected = True
    session.log = Mock()
    # Synthetic account selection, with no passwords or external requests.
    progress = SimpleQueue()
    if login:
        from tests.test_login_stabilization import CARD
        options = BrowserOptions(dict(auto_login=login == 'auto', hide_browser=True))
        session.runtime = BrowserRuntime(page, options, Mock(), Mock(), session.log, Mock())
        session.runtime.session_visibility = True
        identity = 'https://idpb2e.adeo.com/login'
        trigger = ('document.querySelector("li").onclick = () => ' if login == 'auto' else '')
        body = ('<ul id="existingAccountsSelectionList">' + CARD + '</ul><script>' + trigger +
                f'setTimeout(() => location.href="{REPORT_URL}", 2100)</script>')
        page.context.route(identity, lambda r: r.fulfill(body=body, content_type='text/html'))
        page.context.route(REPORT_URL, lambda r: r.fulfill(
            body=f'<script>location.href="{identity}"</script>', content_type='text/html'), times=1)
    session.update_filters({k: ReadPart('filter', (k, None), {'kind': k, 'scheduled': True}) for k in ('inc','task')})
    session.start_cycle([], dict.fromkeys(('inc','task','dashboard','threatened'), .25))
    started = monotonic()
    delays = {key: [] for key in session.cycle.intervals}
    delays['manual'] = []
    result = []
    stop = Event()

    def read(_page, part, signal, source):
        now = monotonic()
        key = part.data['kind'] if source == 'filter' else part.scope
        if source == 'manual':
            delays['manual'].append(now-session.active_job.submitted_at)
        else:
            deadline = session.cycle.deadlines[key]
            if deadline:
                delays[key].append(now-deadline)
        return True

    def request():
        if report:
            try:
                file, count = session.download_sod(stop, progress, Mock(read_id='test'))
                result.append((file.read(), count))
            except Exception as exc:
                result.append(getattr(exc, 'reason', type(exc).__name__))

    app.execute_session_part = read
    worker = Thread(target=request)
    worker.start()

    def control():
        if not stop.wait(.85):
            session.submit('test', [ReadPart('test')])
        stop.wait(max(0, started+duration-monotonic()))
        session.shutdown()

    controller = Thread(target=control)
    controller.start()
    try:
        with patch('neto_incident_monitor.shared_session.authentication_required', return_value=False):
            session.serve(page)
    finally:
        stop.set()
        controller.join()
        worker.join()
        if login:
            page.context.unroute(identity)
            session.runtime.close()
    if login:
        stages = []
        while not progress.empty():
            stages.append(progress.get()[1])
        assert MESSAGES['sod_' + login] in stages, stages
    assert not report or result == [(b'test', 1)], result
    assert len(page.context.pages) == 1
    assert all(len(times) >= 8 for key, times in delays.items() if key != 'manual')
    assert len(delays['manual']) == 1 and delays['manual'][0] < .6
    return {key: (len(values), round(sorted(values)[ceil(len(values)*.95)-1]*1000), round(max(values)*1000)) for key, values in delays.items()}


def check_cycle_changes(page):
    """Begin with monitoring stopped, then change and restart it during transfer."""
    app = SimpleNamespace(events=SimpleQueue(), schedule=Schedule())
    session = SharedSession(app, Path('unused'))
    session.connected = True
    session.log = Mock()
    reads = []
    received = []
    transfer = Event()
    results = SimpleQueue()

    def read(*_):
        reads.append(session.cycle.intervals['threatened'])
        return True

    def control():
        while not session.closed.is_set():
            if not results.empty() and results.get()[1] == MESSAGES['sod_download']:
                transfer.set()
                session.start_cycle([], {'threatened': .2})
                session.closed.wait(.35)
                session.update_intervals({'threatened': .1})
                session.closed.wait(.35)
                session.stop_cycle()
                session.closed.wait(.15)
                session.start_cycle([], {'threatened': .15})
                return
            session.closed.wait(.02)

    def download():
        try:
            file, count = session.download_sod(Event(), results, Mock(read_id='test'))
            with file:
                received.append((file.read(), count))
        finally:
            session.shutdown()

    app.execute_session_part = read
    workers = [Thread(target=control), Thread(target=download)]
    for worker in workers:
        worker.start()
    try:
        with patch('neto_incident_monitor.shared_session.authentication_required', return_value=False):
            session.serve(page)
    finally:
        session.shutdown()
        for worker in workers:
            worker.join()
    assert transfer.is_set() and set(reads) == {.2, .1, .15}, reads
    assert received == [(b'test', 1)] and len(page.context.pages) == 1


def main():
    with TemporaryDirectory() as profile, sync_playwright() as pw:
        ctx = open_context(pw, profile, Mock())
        try:
            ctx.route('**/*', lambda route: route_report(route))
            page = ctx.pages[0]
            check_cycle_changes(page)
            for mode in (None, 'auto', 'manual'):
                print('login', mode, measure(page, bool(mode), login=mode, duration=6), flush=True)
            for i in range(3):
                for report in (False, True):
                    print(i, report, measure(page, report), flush=True)
        finally:
            ctx.close()


if __name__ == '__main__':
    main()
