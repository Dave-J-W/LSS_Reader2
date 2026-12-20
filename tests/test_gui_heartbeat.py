"""#743's heartbeat (views.heartbeat), a developer's instrument that measures where the window's thread stalls while
Fit lines runs: off by default (no timer, sections that do nothing); on, a stall is charged to the section that ran in
it; its summary holds aggregates only; and on a synthetic seven-element Fit lines in the window the summary is written
and names the sections that ran. Opening a SPEC file is a run too (#828), and a run started inside another is part of
it. Synthetic data only."""
import json
import time

import pytest
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QWidget

from views import heartbeat

# the summary's keys, all of them: aggregates and settings, no timestamp and no list
TOP = {'what', 'tick_ms', 'stall_ms', 'settle_s', 'runs', 'wall_s', 'ticks', 'max_gap_s', 'open', 'closed_at_exit',
       'sections', 'stalls'}
SECTION = {'count', 'total_s', 'max_s'}
STALLS = {'count', 'total_s', 'max_s', 'unlabelled_s', 'by_section'}
CAUSE = {'count', 'total_s', 'max_s', 'self_s', 'lead'}


def _busy(s):
    """Hold the thread for ``s`` seconds (the recorder fixture makes time.sleep a no-op)."""
    t = time.perf_counter()
    while time.perf_counter() - t < s:
        pass


def _spin(qapp, s):
    """Handle events for ``s`` seconds, as an idle window does."""
    t = time.perf_counter()
    while time.perf_counter() - t < s:
        qapp.processEvents()
        _busy(0.002)


def _settle(qapp, rec, timeout=60.0):
    """Handle events until ``rec``'s run is closed (the window settled after it), at most ``timeout`` s."""
    t = time.perf_counter()
    while rec.is_open and time.perf_counter() - t < timeout:
        qapp.processEvents()
        _busy(0.002)
    assert not rec.is_open, 'the run was not closed within %g s' % timeout


@pytest.fixture
def heartbeat_off():
    """The heartbeat off before and after the test (a test that turns it on leaves nothing on)."""
    heartbeat.uninstall()
    yield
    heartbeat.uninstall()


def _on(monkeypatch, path, ms=None):
    monkeypatch.setenv(heartbeat.ENV, str(path))
    if ms is None:
        monkeypatch.delenv(heartbeat.ENV_MS, raising=False)
    else:
        monkeypatch.setenv(heartbeat.ENV_MS, str(ms))


def _aggregates_only(s):
    """The summary's structure: exactly the keys above, each leaf a number (or the one text and the flag), no list."""
    assert set(s) == TOP, sorted(set(s) ^ TOP)
    assert isinstance(s['what'], str) and isinstance(s['open'], bool)
    for k in TOP - {'what', 'open', 'sections', 'stalls'}:
        assert isinstance(s[k], (int, float)) and not isinstance(s[k], bool), k
    for name, v in s['sections'].items():
        assert isinstance(name, str) and set(v) == SECTION, (name, v)
        assert all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v.values()), (name, v)
    assert set(s['stalls']) == STALLS, s['stalls']
    for name, v in s['stalls']['by_section'].items():
        assert isinstance(name, str) and set(v) == CAUSE, (name, v)
        assert all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v.values()), (name, v)

    def leaves(d):
        for k, v in d.items():
            assert not isinstance(v, (list, tuple)), ('a list', k)
            if isinstance(v, dict):
                yield from leaves(v)
            else:
                yield k, v
    for k, _v in leaves(s):
        assert not any(w in k.lower() for w in ('stamp', 'time', 'when', 'start', 'end')), k


def test_the_switch_and_the_threshold_from_the_environment():
    """``LSS_GUI_HEARTBEAT``: unset, empty or 0 is off; 1 the default file in the temporary folder; any other value
    the summary's path. ``LSS_GUI_HEARTBEAT_MS``: the stall threshold, 200 ms by default."""
    import os
    import tempfile
    assert heartbeat.output_path({}) is None
    for off in ('', '0', 'off', 'no'):
        assert heartbeat.output_path({heartbeat.ENV: off}) is None, off
    want = os.path.join(tempfile.gettempdir(), heartbeat.DEFAULT_NAME)
    for on in ('1', 'on', 'yes', 'TRUE'):
        assert heartbeat.output_path({heartbeat.ENV: on}) == want, on
    assert heartbeat.output_path({heartbeat.ENV: 'some/summary.json'}) == 'some/summary.json'
    assert heartbeat.stall_ms({}) == heartbeat.STALL_MS == 200
    assert heartbeat.stall_ms({heartbeat.ENV_MS: '350'}) == 350.0
    assert heartbeat.stall_ms({heartbeat.ENV_MS: 'x'}) == heartbeat.stall_ms({heartbeat.ENV_MS: '-5'}) == 200.0


def test_off_by_default_no_timer_and_a_section_does_nothing(qapp, recorder, monkeypatch, tmp_path, heartbeat_off):
    """Without LSS_GUI_HEARTBEAT the window makes no heartbeat and no timer; ``section`` gives one shared object that
    does nothing, at well under 10 µs a block (about 0.2 µs here), and the decorators call straight through."""
    monkeypatch.delenv(heartbeat.ENV, raising=False)
    from mainwindow import MainWindow
    w = MainWindow()
    w.directory = str(tmp_path)
    assert heartbeat.recorder() is None
    assert w.findChildren(QTimer, heartbeat.TIMER_NAME) == []
    assert heartbeat.section('a') is heartbeat.section('b') is heartbeat.event_loop() is heartbeat._NULL
    n = 20000
    t = time.perf_counter()
    for _ in range(n):
        with heartbeat.section('a'):
            pass
    assert (time.perf_counter() - t) / n < 1e-5

    @heartbeat.timed('t')
    def f(x, y=1):
        return x + y
    assert f(1, y=2) == 3 and f.__wrapped__(1) == 2
    assert heartbeat.recorder() is None
    assert recorder.exceptions == []


def test_a_300_ms_section_is_one_stall_charged_to_it(qapp, monkeypatch, tmp_path, heartbeat_off):
    """A section that holds the thread 300 ms is one stall (over 200 ms), charged to it alone: it ran in the stall,
    its own time in it is the 300 ms and it had the largest share. A quick section is counted but stalls nothing.
    The summary is written when the run ends and the window has settled."""
    out = tmp_path / 'hb.json'
    _on(monkeypatch, out)
    host = QWidget()
    rec = heartbeat.install(host)
    assert rec is heartbeat.recorder() is not None
    assert len(host.findChildren(QTimer, heartbeat.TIMER_NAME)) == 1
    rec.begin()
    _spin(qapp, 0.1)
    with heartbeat.section('nap'):
        _busy(0.3)
    _spin(qapp, 0.1)
    with heartbeat.section('quick'):
        pass
    rec.end()
    _settle(qapp, rec)
    s = json.loads(out.read_text(encoding='utf-8'))
    _aggregates_only(s)
    by = s['stalls']['by_section']
    assert by['nap']['count'] == 1 and by['nap']['lead'] == 1, by
    assert by['nap']['self_s'] >= 0.3 and by['nap']['total_s'] >= 0.3 and by['nap']['max_s'] >= 0.3, by
    # a no-op section never leads a stall (a runner's pause could fall in it, so 'not in' would be a flake)
    assert by.get('quick', {}).get('lead', 0) == 0 and by.get('quick', {}).get('self_s', 0.0) < 0.2, by
    assert s['stalls']['count'] >= 1 and s['stalls']['max_s'] >= 0.3
    assert s['sections']['nap']['count'] == 1 and s['sections']['nap']['total_s'] >= 0.3
    assert s['sections']['quick']['count'] == 1
    assert s['runs'] == 1 and s['open'] is False and s['ticks'] > 5
    assert s['wall_s'] >= 0.5 + heartbeat.SETTLE_S and s['stall_ms'] == 200


def test_nesting_unlabelled_time_and_the_threshold(qapp, monkeypatch, tmp_path, heartbeat_off):
    """The time of nested sections goes to the innermost (its "self" time): an outer section around a 300 ms inner one
    ran in the stall too, but the inner one leads it. A stall with no section running is '(unlabelled)'. A nested
    event loop's time (``event_loop``) is charged to no section, so the outer one is not charged with what it handled.
    With LSS_GUI_HEARTBEAT_MS=500 the 300 ms block is no stall."""
    out = tmp_path / 'hb.json'
    _on(monkeypatch, out)
    rec = heartbeat.install(QWidget())
    rec.begin()
    _spin(qapp, 0.05)
    with heartbeat.section('outer'):
        with heartbeat.section('inner'):
            _busy(0.3)
    _spin(qapp, 0.05)
    _busy(0.3)                          # no section
    _spin(qapp, 0.05)
    with heartbeat.section('waits'):
        with heartbeat.event_loop():
            _spin(qapp, 0.3)            # handles events: no stall, and not its own time
    rec.end()
    _settle(qapp, rec)
    s = json.loads(out.read_text(encoding='utf-8'))
    by = s['stalls']['by_section']
    assert by['inner']['lead'] == 1 and by['inner']['self_s'] >= 0.3, by
    assert by['outer']['count'] == 1 and by['outer']['lead'] == 0 and by['outer']['self_s'] < 0.05, by
    assert by[heartbeat.UNLABELLED]['count'] >= 1 and by[heartbeat.UNLABELLED]['lead'] >= 1, by
    assert s['stalls']['unlabelled_s'] >= 0.3
    # a section around an event loop leads no stall of its own: the loop's time is not its own (a runner's pause in
    # the loop may still list it as having run)
    assert by.get('waits', {}).get('lead', 0) == 0 and by.get('waits', {}).get('self_s', 0.0) < 0.2, by
    assert s['sections']['waits']['total_s'] >= 0.3, s
    heartbeat.uninstall()

    out2 = tmp_path / 'hb2.json'
    _on(monkeypatch, out2, ms=500)
    rec = heartbeat.install(QWidget())
    rec.begin()
    _spin(qapp, 0.05)
    with heartbeat.section('nap'):
        _busy(0.3)
    rec.end()
    _settle(qapp, rec)
    s = json.loads(out2.read_text(encoding='utf-8'))
    assert s['stall_ms'] == 500 and 'nap' not in s['stalls']['by_section'], s['stalls']


def test_a_seven_element_fit_lines_writes_the_summary_naming_its_sections(qapp, recorder, monkeypatch, tmp_path,
                                                                         heartbeat_off):
    """Fit lines on the synthetic seven-element scan (test_fitlines_window's), per-element fits and the automatic save
    on, in a window made with the heartbeat on: the summary is written once the run has settled, holds aggregates
    only, names the sections that ran (Fit lines' steps, the elements' stage, the Fit check, the canvases' draws and
    the automatic save) and holds no file name or path."""
    import test_fitlines_window as tfw
    import sweep
    out = tmp_path / 'heartbeat' / 'summary.json'
    _on(monkeypatch, out)
    from mainwindow import MainWindow
    w = MainWindow()
    w.directory = str(tmp_path)
    w.resize(1, 1)
    w.show()
    qapp.processEvents()
    rec = heartbeat.recorder()
    assert rec is not None and rec.window is w
    assert not out.exists() and rec.runs == 0       # nothing is recorded before a run
    spec = tfw._elements_spec(tmp_path / 'data', name='hbprivatename')
    w.prefs['auto_save'] = True
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    out_dir = tmp_path / 'out'
    out_dir.mkdir()
    w.directory = str(out_dir)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(tfw.EL_RANGE)
    _settle(qapp, rec)                              # the opening's own run (#828) closed: nothing more recorded
    opened = json.loads(out.read_text(encoding='utf-8'))
    assert opened['runs'] == 1 and rec.runs == 1
    assert not any(n.startswith('Fit lines') for n in opened['sections']), sorted(opened['sections'])
    w.mcaFitLines()
    _settle(qapp, rec)
    assert recorder.exceptions == []
    assert w.mcaElementsData is not None            # the elements were fitted
    assert list(out_dir.glob('*_reader.xlsx'))      # and saved automatically
    text = out.read_text(encoding='utf-8')
    s = json.loads(text)
    _aggregates_only(s)
    assert s['runs'] == 2 and s['open'] is False and s['ticks'] > 0 and s['wall_s'] > 0   # the opening, Fit lines
    names = set(s['sections'])
    for want in ('Fit lines: monitor rule', 'Fit lines: width check', 'Fit lines: plan', 'Fit lines: element spectra',
                 'Fit lines: outcome (rows, command, notices)', 'Fit lines: Fit check redrawn and played',
                 'Fit lines, elements: rows', 'Fit lines, elements: Fit check redrawn', 'Fit check: refresh',
                 'Messages: notify', 'Save: automatic save (mca)', 'Save: workbook written to disk (openpyxl)',
                 'Save: per-element item built', 'heartbeat: watching the canvases'):
        assert want in names, (want, sorted(names))
    assert any(n.startswith('draw: MCA ') for n in names), sorted(names)
    for private in ('hbprivatename', str(tmp_path), tmp_path.name):
        assert private not in text, private


def test_a_run_inside_a_run_is_part_of_it_and_off_is_a_plain_call(qapp, monkeypatch, tmp_path, heartbeat_off):
    """``run`` called while a run is going on (from inside it, or from a nested event loop of it) neither begins nor
    ends one: the outer run stays open and is not marked ended until its own method returns, even when the inner one
    raises; one run is counted. Called while a run settles, it begins again (the existing rule). Off, the decorated
    method is a plain call."""
    monkeypatch.delenv(heartbeat.ENV, raising=False)
    calls = []

    @heartbeat.run
    def plain(x):
        calls.append(x)
        return x * 2
    assert heartbeat.recorder() is None and plain(4) == 8 and calls == [4]

    out = tmp_path / 'hb.json'
    _on(monkeypatch, out)
    rec = heartbeat.install(QWidget())
    seen = {}

    @heartbeat.run
    def inner(fail=False):
        seen['inner'] = (rec.is_open, rec.ended, rec.runs)
        with heartbeat.section('inner work'):
            pass
        if fail:
            raise ValueError('inner failed')
        return 'inner'

    @heartbeat.run
    def outer():
        assert inner() == 'inner'
        seen['after inner'] = (rec.is_open, rec.ended, rec.runs)
        with pytest.raises(ValueError):
            inner(fail=True)
        seen['after a failed inner'] = (rec.is_open, rec.ended, rec.runs)
        with heartbeat.event_loop():
            _spin(qapp, heartbeat.SETTLE_S + 0.2)  # a nested event loop longer than the settling: the run stays open
        seen['after the loop'] = (rec.is_open, rec.ended, rec.runs)
        return 'outer'

    assert outer() == 'outer'
    assert seen['inner'] == (True, False, 1)
    assert seen['after inner'] == seen['after a failed inner'] == seen['after the loop'] == (True, False, 1), seen
    assert rec.is_open and rec.ended and rec.runs == 1
    assert inner() == 'inner' and seen['inner'] == (True, False, 1)    # settling: begun again, the same run
    _settle(qapp, rec)
    s = json.loads(out.read_text(encoding='utf-8'))
    assert s['runs'] == 1 and s['open'] is False and s['sections']['inner work']['count'] == 3, s


def test_opening_a_spec_file_writes_its_sections(qapp, recorder, monkeypatch, tmp_path, heartbeat_off):
    """#828: with LSS_GUI_HEARTBEAT set, opening the synthetic data set's SPEC file (its fluorescence scan's MCA file
    beside it) is a run: once the window has settled, the summary holds the opening's sections, the series' count of
    frames and spectra and the MCA file's count among them, aggregates only and no file name or path."""
    import synth
    out = tmp_path / 'heartbeat' / 'summary.json'
    _on(monkeypatch, out)
    from mainwindow import MainWindow
    w = MainWindow()
    w.directory = str(tmp_path)
    rec = heartbeat.recorder()
    assert rec is not None and rec.window is w and rec.runs == 0
    spec = synth.make_dataset(tmp_path / 'hbprivatefolder', name='hbprivatename')
    w.openSpecFile(fname=spec)
    assert rec.runs == 1
    _settle(qapp, rec)
    assert recorder.exceptions == []
    text = out.read_text(encoding='utf-8')
    s = json.loads(text)
    _aggregates_only(s)
    assert s['runs'] == 1 and s['open'] is False
    names = set(s['sections'])
    for want in ('Open: readSpecFile', 'Series: dataCounts (frames and spectra on disk)',
                 'Series: countSpectra (an MCA file read)', 'Open: window cleared (clearAll)'):
        assert want in names, (want, sorted(names))
    for private in ('hbprivatename', 'hbprivatefolder', str(tmp_path), tmp_path.name):
        assert private not in text, private
