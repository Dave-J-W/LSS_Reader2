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
    w.mcaPartnerWait()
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
    w.mcaPartnerWait()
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
    w.mcaPartnerWait()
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
    w.mcaPartnerWait()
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
    w.mcaPartnerWait()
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
