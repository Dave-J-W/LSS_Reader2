"""#743, the second step against the window freezing while Fit lines runs: the Fit check's partner areas
(``fitlines.partner_areas``, about 1 s on a real scan) are computed by a worker (``lss_core.procjob``: a process
of its own when worker processes are on, a thread in the suite), not on the window's thread.

Rule 1: once settled, the Fit check is the same as before, to the bit: its state, panel (d)'s points, texts and
title, and the canvas's tooltip, against the same page drawn with the partner areas computed on the window's
thread as before #743 (``_synchronous``), on the synthetic series with a Kβ of known area and on the synthetic
seven-element scan. Meanwhile panel (d) says that the partner's fit is running, never that it gave no number. One
request per key starts one worker; a result that no longer belongs to what is shown is dropped (the partner window
changed, new fits, a new Fit lines run, an old request's result put back); and the window closing while the worker
runs raises nothing. Synthetic data only."""
import threading
import time

import numpy as np
import pytest

import mcacheck
import synth
import test_fitlines_window as tfw
import test_gui_mca_fit_check as tfc
from lss_core import fitlines, procjob

pytestmark = pytest.mark.gui


@pytest.fixture
def xf_kb(window, qapp, tmp_path, monkeypatch):
    """The synthetic XFNTR series with a Kβ at KB_RATIO of the line's area (test_gui_mca_fit_check's ``xf_kb``)."""
    plain = synth.xfntr_spectrum

    def with_kb(qz):
        raw, line = plain(qz)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        kb = np.exp(-(ch - tfc.KB_CHANNEL) ** 2 / 2.0 / synth.XF_PEAK_SIGMA ** 2)
        kb = np.round(tfc.KB_RATIO * line.sum() * kb / kb.sum())
        return raw + kb, line
    monkeypatch.setattr(synth, 'xfntr_spectrum', with_kb)
    return tfc._open(window, qapp, tmp_path)


@pytest.fixture
def starts(monkeypatch):
    """Every partner worker started (procjob.start with procjob.partner_areas), in order."""
    real = procjob.start
    got = []

    def spy(fn, *a, **k):
        task = real(fn, *a, **k)
        if fn is procjob.partner_areas:
            got.append(task)
        return task
    monkeypatch.setattr(procjob, 'start', spy)
    return got


def _synchronous(w):
    """``MainWindow.mcaPartnerFits`` as it was before #743: fitlines.partner_areas on the window's thread, with the
    same arguments, None when the fit fails."""
    def fits(nums, spectra, pl, half, main_fwhm, main_kev, e=None):
        lf = getattr(w, 'mcaLinesFit', None) or {}
        try:
            return fitlines.partner_areas([w.mcaKeV(n) for n in nums], pl, half, main_fwhm, main_kev, lf,
                                          w.mcaFitOptions)
        except fitlines.FAILURES:
            return None
    return fits


def _same(a, b, path='state'):
    """``a`` and ``b`` equal to the bit: arrays by value, dtype and shape (NaN equal to NaN), floats exactly,
    containers item by item; functions (the state's lambdas) are skipped, other objects must be the same object."""
    if callable(a) and callable(b) and not isinstance(a, np.ndarray):
        return
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        a2, b2 = np.asarray(a), np.asarray(b)
        assert a2.dtype == b2.dtype and a2.shape == b2.shape, path
        assert np.array_equal(a2, b2, equal_nan=a2.dtype.kind in 'fc'), path
    elif isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), (path, sorted(set(a) ^ set(b)))
        for k in a:
            _same(a[k], b[k], '%s.%s' % (path, k))
    elif isinstance(a, (list, tuple)):
        assert type(a) is type(b) and len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, '%s[%d]' % (path, i))
    elif isinstance(a, float):
        assert isinstance(b, float) and (a == b or (a != a and b != b)), (path, a, b)
    elif isinstance(a, (str, int, bool, type(None))):
        assert a == b and type(a) is type(b), (path, a, b)
    else:
        assert a is b, (path, a, b)


def _drawn(e):
    """What the Fit check page ``e`` shows of the partner: its state, panel (d)'s points (each line's x and y),
    texts and title, and the canvas's tooltip."""
    ax = e['axes']['d']
    return dict(state=e['state'], lines=[(np.asarray(l.get_xdata(), float), np.asarray(l.get_ydata(), float))
                                         for l in ax.lines],
                texts=[t.get_text() for t in ax.texts], title=ax.get_title(), tip=e['canvas'].toolTip())


def _settled_against_synchronous(w, monkeypatch):
    """The settled Fit check (the worker's areas) against the same page redrawn with the areas computed on the
    window's thread as before #743: the same to the bit. Returns the settled state."""
    e = w.mcaCheckPages[0]
    assert e['layout'] is mcacheck.FIT_CHECK and w.mcaCheckShown() is e
    assert w.mcaPartnerWait()
    assert w.mcaPartnerJob is None and not e['dirty']
    new = _drawn(e)
    assert new['state'].get('partner') is not None and not new['state'].get('partner_pending')
    direct = w.mcaCheckState()                      # mcaCheckState() as the goldens read it: from the cache now
    monkeypatch.setattr(w, 'mcaPartnerFits', _synchronous(w))
    _same(w.mcaCheckState(), direct, 'mcaCheckState()')
    w.mcaCheckCache = {}
    e['dirty'] = True
    w.mcaCheckRefresh()
    old = _drawn(e)
    _same(new, old, 'drawn')
    return new['state']


def test_meanwhile_the_partner_is_said_to_be_coming_then_drawn_as_before(xf_kb, qapp, recorder, starts,
                                                                          monkeypatch):
    """The Kβ series: right after Fit lines panel (d) says the Kβ fit is running (no ratio drawn, never "gave no
    number"); asked again for the same key, no second worker starts; once settled, the page is that of the
    window's thread, to the bit."""
    w = xf_kb
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: the Fit check's redraw, made in a later pass, now
    e = w.mcaCheckPages[0]
    st = e['state']
    assert st.get('partner') is None and st['partner_pending']
    assert st['partner_why'].startswith('the Kβ fit at 7.058 keV is running'), st['partner_why']
    assert 'gave no number' not in st['partner_why']
    assert [t.get_text() for t in e['axes']['d'].texts] == [st['partner_why']] and not e['axes']['d'].lines
    for _ in range(3):                              # the same key asked again: the one request
        w.mcaCheckState()
        w.mcaCheckState(e)
    job = w.mcaPartnerJob
    assert job is not None and len(starts) <= 1
    assert w.mcaPartnerWait()
    assert len(starts) == 1 and starts[0] is job['task']
    st = _settled_against_synchronous(w, monkeypatch)
    p = st['partner']
    assert p['element'] == 'Fe K' and np.all(np.abs(p['ratio'] - tfc.KB_RATIO) < 4 * p['ratio_err'] + 0.1 * tfc.KB_RATIO)
    n = len(starts)
    w.mcaCheckState()                               # cached: no worker
    assert len(starts) == n and w.mcaPartnerJob is None
    assert recorder.exceptions == []


def test_seven_elements_settled_as_before(window, qapp, tmp_path, recorder, starts, monkeypatch):
    """The synthetic seven-element scan (the per-element fits after the sum): one worker, and the settled page is
    that of the window's thread, to the bit."""
    w = tfw._open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    w.mcaFitLines()
    qapp.processEvents()
    assert w.mcaElementsData is not None
    st = _settled_against_synchronous(w, monkeypatch)
    assert st['partner']['element']
    assert len(starts) == 1
    assert recorder.exceptions == []


def _asked(w, qapp):
    """Fit lines on the plain series with the Fit check on show: the partner asked for, not yet started."""
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: the Fit check's redraw (it asks), made now
    job = w.mcaPartnerJob
    assert job is not None and job['task'] is None
    return job


def _done(w, job):
    """Start ``job``'s worker now and wait for it, without taking its result."""
    w.mcaPartnerStart(job)
    assert job['task'].wait(120)
    return job


def test_a_stale_result_is_dropped(tfc_xf, qapp, recorder, starts):
    """A result that no longer belongs to what is shown is never used: the partner window changed under it, new
    fits in place of those it was asked for, a new Fit lines run started, or an old request's result put back."""
    w = tfc_xf
    e = w.mcaCheckPages[0]
    # the partner window changed while it ran (the box set, its editing not yet finished)
    job = _done(w, _asked(w, qapp))
    e['half'].setValue(500.0)
    w.mcaPartnerPoll(force=True)
    assert job['key'] not in w.mcaCheckCache
    # the page showed it as coming, so it asked again for what it shows now: the new window
    again = w.mcaPartnerJob
    assert again is not None and again['key'][2] == 0.5 and again['gen'] > job['gen']
    assert w.mcaPartnerWait()
    assert list(w.mcaCheckCache) == [again['key']] and e['state']['partner'] is not None
    e['half'].setValue(300.0)
    w.mcaCheckChanged()
    # new fits in place of those it was asked for (a new result kept: a new object)
    job = w.mcaPartnerJob
    _done(w, job)
    w.mcaLineFits = tuple(list(w.mcaLineFits))      # tuple() of a tuple is the same object
    assert w.mcaPartnerTake() is False and job['key'] not in w.mcaCheckCache
    # a new Fit lines run started: the request under way dropped, its result never used
    w.mcaCheckChanged()
    job = w.mcaPartnerJob
    w.mcaPartnerStart(job)
    w.mcaLiveStart(list(w.mcaFitsCurrent()['nums']))
    assert w.mcaPartnerJob is None and job['task'].progress.cancelled
    job['task'].wait(120)
    w.mcaLiveEnd(redraw=True)
    assert job['key'] not in w.mcaCheckCache
    # an old request's result put back (as if it arrived after a newer request): its generation is not the current
    assert w.mcaPartnerWait()
    cached = dict(w.mcaCheckCache)
    w.mcaCheckCache = {}
    e['dirty'] = True
    w.mcaCheckRefresh()
    old = _done(w, w.mcaPartnerJob)
    w.mcaPartnerDrop()                              # as a newer request does, then that request for the same key
    e['dirty'] = True
    w.mcaCheckRefresh()
    newer = w.mcaPartnerJob
    assert newer is not old and newer['gen'] > old['gen']
    w.mcaPartnerJob = old
    assert w.mcaPartnerTake() is False and w.mcaCheckCache == {}
    w.mcaPartnerJob = newer
    assert w.mcaPartnerWait()
    _same(w.mcaCheckCache, cached, 'cache')         # the newer request's areas: the same numbers
    assert recorder.exceptions == []


@pytest.fixture
def tfc_xf(window, qapp, tmp_path):
    """The plain synthetic XFNTR series (test_gui_mca_fit_check's ``xf``)."""
    return tfc._open(window, qapp, tmp_path)


def test_the_window_closes_while_the_worker_runs(tfc_xf, qapp, recorder, monkeypatch):
    """The window closed and freed while the partner's worker runs: the request is dropped, the worker is asked to
    stop, and its end, after the window is gone, raises nothing."""
    from conftest import free_windows
    release = threading.Event()
    running = threading.Event()
    real = procjob.partner_areas

    def slow(progress, *args):
        running.set()
        release.wait(60)
        return real(progress, *args)
    monkeypatch.setattr(procjob, 'partner_areas', slow)
    w = tfc_xf
    job = _asked(w, qapp)
    w.mcaPartnerStart(job)
    assert running.wait(30)
    task = job['task']
    w.close()
    assert w.mcaPartnerJob is None and task.progress.cancelled
    raised = free_windows(qapp)
    release.set()
    assert task.wait(120)
    for _ in range(5):
        qapp.processEvents()
    assert raised == [] and recorder.exceptions == []


def _settle(w, qapp, timeout=60.0):
    """Handle events, as the window does, until the Fit check's redraws still to come are made (#743 step 3) and the
    partner request is gone (its timer started the worker and took its result), at most ``timeout`` s."""
    end = time.monotonic() + timeout
    while (w.mcaPartnerJob is not None or w.mcaCheckLaterCalls) and time.monotonic() < end:
        qapp.processEvents()
        threading.Event().wait(0.005)
    qapp.processEvents()
    return w.mcaPartnerJob is None


def _raising(monkeypatch, error):
    """The partner job raises ``error`` in the worker."""
    def job(progress, *args):
        raise error
    monkeypatch.setattr(procjob, 'partner_areas', job)


def test_an_error_that_is_a_bug_reaches_the_window_as_before(tfc_xf, qapp, recorder, monkeypatch, starts):
    """An error outside fitlines.FAILURES (a bug in the fit or its arguments: a TypeError here) is raised on the
    window's thread, from the timer's slot, so the excepthook (here the recorder) sees it, as the call on the
    window's thread raised it before #743; then (d) says the fit gave no number, and no worker starts again."""
    _raising(monkeypatch, TypeError('a bug in the partner fit'))
    w = tfc_xf
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaFitLinesPushButton.click()
    assert _settle(w, qapp)
    assert [(t, str(v)) for t, v, _tb in recorder.exceptions] == [(TypeError, 'a bug in the partner fit')]
    st = w.mcaCheckPages[0]['state']
    assert st.get('partner') is None and not st.get('partner_pending') and 'gave no number' in st['partner_why']
    w.mcaCheckChanged()
    assert w.mcaPartnerJob is None and len(starts) == 1


def test_a_failed_fit_is_logged_as_before(tfc_xf, qapp, recorder, monkeypatch, caplog):
    """A plain RuntimeError is one of fitlines.FAILURES, a fit that failed: logged at INFO and not raised, as before
    #743 (the window caught FAILURES around the call); (d) says the fit gave no number."""
    import logging
    _raising(monkeypatch, RuntimeError('no fit'))
    w = tfc_xf
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    with caplog.at_level(logging.INFO, logger='lss_reader'):
        w.mcaFitLinesPushButton.click()
        assert _settle(w, qapp)
    assert recorder.exceptions == []
    said = [r for r in caplog.records if r.getMessage() == 'Fit check: the partner fit failed']
    assert len(said) == 1 and said[0].levelno == logging.INFO
    assert 'gave no number' in w.mcaCheckPages[0]['state']['partner_why']


def test_a_worker_process_that_died_is_logged_as_a_warning(tfc_xf, qapp, recorder, monkeypatch, caplog):
    """procjob.JobFailed (the worker's process ended without a result: killed, out of memory, a result that does not
    pickle) is logged at WARNING, not raised; (d) says the fit gave no number."""
    import logging
    _raising(monkeypatch, procjob.JobFailed('the fitting process ended without a result (exit code 1)'))
    w = tfc_xf
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    with caplog.at_level(logging.INFO, logger='lss_reader'):
        w.mcaFitLinesPushButton.click()
        assert _settle(w, qapp)
    assert recorder.exceptions == []
    said = [r for r in caplog.records if 'partner fit' in r.getMessage()]
    assert len(said) == 1 and said[0].levelno == logging.WARNING, [(r.levelname, r.getMessage()) for r in said]
    assert 'gave no number' in w.mcaCheckPages[0]['state']['partner_why']


def test_during_the_per_element_fits_the_partner_is_said_to_wait(window, qapp, tmp_path, recorder, monkeypatch):
    """The seven-element scan: the partner's worker waits for the per-element stage that follows the sum (the window
    waits for that job), and meanwhile (d) says that the fit waits for the per-element fits, not that it runs; once
    the stage is over (d) says the fit runs, and then it is drawn."""
    w = tfw._open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    seen = []
    real = w.runInBackground

    def watch(label, fn, *a, **k):
        if fn is procjob.fit_elements_job:          # the per-element stage starts: what (d) says, what runs
            w.waitingForTask += 1                   # #743 step 3: the sum's redraw, made in the stage's first passes
            try:                                    # of its wait (the window waiting), as here
                for _ in range(3):
                    qapp.processEvents()
            finally:
                w.waitingForTask -= 1
            st = w.mcaCheckPages[0]['state']
            seen.append((st.get('partner_pending'), st.get('partner_why'), w.mcaPartnerJob['task']))
        return real(label, fn, *a, **k)
    monkeypatch.setattr(w, 'runInBackground', watch)
    w.mcaFitLines()
    assert len(seen) == 1
    pending, why, task = seen[0]
    assert pending and task is None
    assert ' waits for the per-element fits; ' in why and 'running' not in why, why
    st = w.mcaCheckPages[0]['state']                # the stage is over: the worker starts at the next tick
    assert st['partner_pending'] and ' is running; ' in st['partner_why'], st['partner_why']
    assert _settle(w, qapp)
    assert w.mcaCheckPages[0]['state'].get('partner') is not None
    assert recorder.exceptions == []


def test_other_work_holding_the_partner_is_named(tfc_xf, qapp, recorder):
    """Held by another job of the window (its wait, waitForTask), the partner's fit is said to wait for that job."""
    from lss_core.fitcore import fluorescence
    w = tfc_xf
    pl = fluorescence.partner_line(6.40)
    w.mcaPartnerJob = None
    assert ' is running; ' in w.mcaPartnerWhy(pl)
    w.waitingForTask, w.backgroundLabels = 1, {'Compare presets'}
    try:
        assert w.mcaPartnerWhy(pl).startswith('the Kβ fit at 7.058 keV waits for Compare presets; ')
    finally:
        w.waitingForTask, w.backgroundLabels = 0, set()
    assert recorder.exceptions == []


def test_a_result_taken_by_another_pages_refresh_marks_the_waiting_pages(window, qapp, tmp_path, recorder):
    """The seven-element scan. The worker is done while the timer cannot take its result (the window waits for other
    work); the Elements page's refresh asks for the same key and takes it: the Fit check, which shows the partner as
    still to come, is then to be drawn again, and is drawn with the ratio when shown."""
    w = tfw._open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    w.mcaFitLines()
    e = w.mcaCheckPages[0]
    job = _done(w, w.mcaPartnerJob)
    assert w.mcaCheckShown() is e and e['state']['partner_pending'] and not e['dirty']
    other = w.mcaElementsPage
    assert other is not e and not other.get('pages')
    w.waitingForTask = 1                            # the timer takes nothing meanwhile
    try:
        qapp.processEvents()
        assert w.mcaPartnerJob is job
        st = w.mcaCheckState(other)                 # as the other page's refresh asks
    finally:
        w.waitingForTask = 0
    assert st.get('partner') is not None and w.mcaPartnerJob is None
    assert e['dirty']
    w.mcaCheckRefresh()
    assert e['state'].get('partner') is not None and not e['dirty']
    assert recorder.exceptions == []


def test_waiting_for_the_partner_says_whether_it_settled(tfc_xf, qapp, recorder, monkeypatch):
    """mcaPartnerWait: False when its timeout passes with the worker still running, True once the result is taken
    (and True at once with nothing to wait for)."""
    release = threading.Event()
    real = procjob.partner_areas

    def slow(progress, *args):
        release.wait(60)
        return real(progress, *args)
    monkeypatch.setattr(procjob, 'partner_areas', slow)
    w = tfc_xf
    _asked(w, qapp)
    assert w.mcaPartnerWait(timeout=0.3) is False and w.mcaPartnerJob is not None
    release.set()
    assert w.mcaPartnerWait() is True and w.mcaPartnerJob is None
    assert w.mcaCheckPages[0]['state'].get('partner') is not None
    assert w.mcaPartnerWait(timeout=0.0) is True
    assert recorder.exceptions == []



def test_with_worker_processes_on_the_partner_fit_runs_in_a_process(xf_kb, qapp, recorder, monkeypatch):
    """Worker processes on (procpool's state other than 'off'): the window's request, with the real ``lines_fit`` of
    a synthetic Fit lines run (its options, noise, preset, pile-up settings), pickles and runs in a process of its own
    (procjob.ProcessTask, not the thread procjob.start falls back to when it cannot), with the numbers of
    fitlines.partner_areas called on the window's thread."""
    import pickle
    from lss_core import procpool
    w = xf_kb
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                              # #743 step 3: the Fit check's redraw (it asks), made now
    job = w.mcaPartnerJob
    assert job is not None and job['task'] is None and job['args'][5] and job['args'][5] == dict(w.mcaLinesFit)
    pickle.dumps(job['args'])                       # what the process is sent
    here = fitlines.partner_areas(*job['args'])
    procjob.stop()
    monkeypatch.setattr(procpool, 'state', lambda: 'ready')
    try:
        w.mcaPartnerStart(job)
        task = job['task']
        assert isinstance(task, procjob.ProcessTask), type(task)
        assert w.mcaPartnerWait()
    finally:
        for t in threading.enumerate():             # the next job's spare, started by the task: ended
            if t.name == 'lss-job-warm':
                t.join(30)
        procjob.stop()
    assert task.error is None and task.result is not None
    for a, b in zip(here, task.result):
        assert a.dtype == b.dtype and np.array_equal(a, b)
    key = job['key']
    for a, b in zip(here, w.mcaCheckCache[key]):
        assert np.array_equal(a, b)
    assert w.mcaCheckPages[0]['state'].get('partner') is not None
    assert recorder.exceptions == []
