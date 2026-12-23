"""Fit lines draws each spectrum's fit in the Fit check as it comes in (owner, 2026-12-08: "it seems to take forever
for the fitted plots to be displayed. Does it have to fit everything before it displays it? ... Original LSS-reader
showed the data and then the fit as it was being done"). The job emits XeRay's fit, then the reader's
(lss_core.procjob, live=True); the window's wait hands them to mcaLiveFits at most every PARTIAL_EVERY_S, which
shows the newest in panel (b). The result does not depend on it. Synthetic XFNTR spectra only."""
import threading

import numpy as np
import pytest

import sweep
import synth
from lss_core import procjob
from lss_core import progress as pg
from lss_core.fitcore import fluorescence as fl
from lss_core.fitcore import peaks

WINDOW = '5600:7200'


def _pause(s):
    threading.Event().wait(s)          # the recorder fixture makes time.sleep a no-op


def _data():
    out = []
    for q in synth.XF_QZ:
        raw, _line = synth.xfntr_spectrum(q)
        ch = np.arange(1, synth.XF_CHANNELS + 1)
        e = synth.XF_CALIB[0] + synth.XF_CALIB[1] * ch
        out.append(np.column_stack([e, raw, np.sqrt(np.maximum(raw, 1.0))]))
    return out


def test_the_live_job_emits_each_fit_and_gives_the_same_result():
    data, o = _data(), peaks.FitOptions(x_range=(5.6, 7.2))
    p = pg.Progress()
    live = procjob.fit_line_series(p, data, o, live=True)
    got = list(p.partials)
    n = len(data)
    assert [g[:2] for g in got[:n]] == [('xeray', k) for k in range(n)]         # XeRay's first, in order
    reader = [g for g in got if g[0] == 'fit']
    assert sorted({g[1] for g in reader}) == list(range(n))
    assert all(isinstance(g[2], peaks.FitResult) for g in reader)
    plain = procjob.fit_line_series(pg.Progress(), data, o)
    assert [f.peaks[live['j']].area for f in live['each']] == [f.peaks[plain['j']].area for f in plain['each']]
    assert [f.area for f in live['xeray']] == [f.area for f in plain['xeray']]
    p2 = pg.Progress()                  # #743 (d): the recommended fit is drawn live too, each try announced
    rec = procjob.fit_line_series_recommended(p2, data, o, live=True)
    got = list(p2.partials)
    assert got and got[0][:2] == ('method', 1) and isinstance(got[0][2], str) and got[0][2]
    tries = [g for g in got if g[0] == 'method']
    assert [g[1] for g in tries] == list(range(1, len(tries) + 1))
    last = got.index(tries[-1])
    assert sorted({g[1] for g in got[last:] if g[0] == 'fit'}) == list(range(n))    # the last try: every point
    assert {g[1] for g in got[last:] if g[0] == 'point'} == set(range(n))
    assert not any(g[0] == 'xeray' for g in got)            # the recommender's fits send no XeRay of their own
    plain = procjob.fit_line_series_recommended(pg.Progress(), data, o)
    assert rec['method'] == plain['method'] and rec['j'] == plain['j']
    assert [f.peaks[rec['j']].area for f in rec['each']] == [f.peaks[plain['j']].area for f in plain['each']]


@pytest.mark.gui
def test_the_wait_hands_over_what_the_task_emitted(window, qapp, monkeypatch):
    w = window
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    seen = []

    def job(progress):
        for k in range(4):
            _pause(0.06)
            progress.emit(k)
        _pause(0.06)
        return 'done'
    out = w.runInBackground('Steps', job, on_partial=seen.extend)
    assert out == 'done' and seen == sorted(seen) and seen and set(seen) <= {0, 1, 2, 3}

    def raises(items):
        raise RuntimeError('a drawing failed')
    assert w.runInBackground('Steps', job, on_partial=raises) == 'done'          # the job runs on


@pytest.fixture
def xf(window, qapp, tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    window.openSpecFile(fname=spec)
    window.directory = str(tmp_path)
    window.prefs['auto_save'] = False
    window.ui.PlotWidget.setCurrentWidget(window.ui.mcaTab)
    sweep._select_scans(window, qapp, None)
    sweep._select_images(window, qapp, None)
    window.ui.mcaRanLineEdit.setText(WINDOW)
    return window


@pytest.mark.gui
def test_fit_lines_draws_each_fit_as_it_comes_then_the_result(xf, qapp, recorder, monkeypatch):
    """Through the one entry since #739 step 9 (the window's Fit lines on ``fitcore.model.fit_sum``): the entry's
    ``on_xeray`` hook (#807, gidder's PR adding it to ``fit_sum``) and its ``on_fit`` draw XeRay's fit first,
    then the reader's in its place, as before the move."""
    w = xf
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    real = fl.fit_line_series

    drew_fit = threading.Event()                                 # the window has drawn one of the reader's fits

    def slowed(*a, on_xeray=None, on_fit=None, **k):             # each fit takes a moment, as on real data
        def later(cb, wait=False):
            def call(i, f):
                cb(i, f)
                _pause(0.03)
                if wait:               # the job may not end before a fit is drawn: what is left at its end is not
                    drew_fit.wait(10.0)   # handed over, and a slow drawing let it end first (main, 2026-12-09)
            return None if cb is None else call
        return real(*a, on_xeray=later(on_xeray), on_fit=later(on_fit, wait=True), **k)
    monkeypatch.setattr(fl, 'fit_line_series', slowed)
    shown = []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'fit' for i in items):
            drew_fit.set()
        e = w.mcaCheckPages[0]
        shown.append(([i[0] for i in items], w.mcaCheckPicked, e['axes']['b'].get_title(),
                      e['axes']['b'].get_legend_handles_labels()[1]))
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                                           # #743 step 3: the result's redraw and play, made now
    qapp.processEvents()
    assert shown, 'nothing was drawn while the fits ran'
    kinds = {k for s in shown for k in s[0]}
    assert {'xeray', 'fit'} <= kinds <= {'xeray', 'fit', 'point'}       # #743: each reader's fit with its point
    assert 'point' in kinds                             # the default 'two-models' sends the sum's points
    assert all('fitting...' in s[2] for s in shown)
    xr = [s for s in shown if s[0] and s[0][-1] == 'xeray']
    assert any("XeRay's fit (the reader's to come)" in s[3] for s in xr)
    rd = [s for s in shown if 'fit' in s[0]]
    assert rd and any(any(t.startswith('fit, χ²/dof') for t in s[3]) for s in rd)
    e = w.mcaCheckPages[0]                                       # done: the result, played from the first
    assert w.mcaLive is None and not e['state'].get('live')
    assert 'as fitted' in e['axes']['b'].get_title() and len(e['state']['fits']) == len(synth.XF_QZ)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_stopped_fit_keeps_what_was_drawn_marked_and_writes_nothing(xf, qapp, recorder, monkeypatch):
    """#743 (e), the owner's answer of 2026-12-20, reverses what this test asserted before (Stop put the last run's
    fits back). What was drawn stays, marked "stopped at k of n — not saved", in the result pane's title, the Fit
    check's header and its (b), until the next Fit lines or another file. The results and the workbook are as they
    were."""
    from views import mcalive
    w = xf
    w.prefs['auto_save'] = True
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    real = fl.fit_line_series
    drawn = threading.Event()

    def slowed(*a, on_fit=None, **k):
        def call(i, f):
            on_fit(i, f)
            _pause(0.03)
            drawn.wait(10.0)            # the next point only after the window drew one and Stop was pressed
        return real(*a, on_fit=None if on_fit is None else call, **k)
    monkeypatch.setattr(fl, 'fit_line_series', slowed)
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'point' for i in items) and not drawn.is_set():
            w.mcaFitAction()                                 # Stop fitting
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    before = w.mcaIntData
    saved = []
    w.saveToWorkbook = lambda kind, items, **k: saved.append(kind) or []
    try:
        w.mcaFitLinesPushButton.click()
        w.mcaCheckSettle()
        qapp.processEvents()
        w.flushAutoSave()
    finally:
        del w.saveToWorkbook
    show = w.mcaLiveShow
    n = len(synth.XF_QZ)
    assert show is not None and 1 <= show.stopped < n
    mark = mcalive.STOPPED_MARK % (show.stopped, n)
    assert w.mcaIntData is before and getattr(w, 'mcaLineFits', None) is None     # nothing landed
    assert 'fluorescence' not in saved                                            # and nothing written
    assert any(m.startswith('Fit lines: stopped at %d of %d' % (show.stopped, n)) for m in recorder.messages)
    e = w.mcaCheckPages[0]
    assert w.mcaCheckLiveLabel.text() == mark and e['state'].get('stopped') == mark
    assert mark in e['axes']['b'].get_title()
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)                 # the pane, caught up on its show
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    assert ax.get_title() == mark
    y = np.asarray(next(c for c in ax.containers if c.get_label() == "#0 reader's fit").lines[0].get_ydata(), float)
    assert int(np.isfinite(y).sum()) == show.stopped
    w.openSpecFile(fname=w.specFileName)                             # a file opened (the same again): the mark goes
    assert w.mcaLiveShow is None and w.mcaCheckLiveLabel.text() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_run_flag_is_plain_and_a_display_dropped_mid_run_leaves_no_frozen_fits(xf, qapp, recorder):
    """#743, the final review's M1: ``mcaLive`` is the sum stage's run flag alone. Its readers (mcaCheckChangedLater,
    mcaPartnerCurrent, mcaCheckState) need no more; the fits are the live display's. Where the live display is
    dropped while the run goes on (another file opened), the Fit check shows no fits, not a list that no longer
    updates."""
    w = xf
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    nums = list(w.mcaFitsCurrent()['nums'])
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    w.mcaLiveFits([('xeray', 1, w.mcaXeRayFits[0][1])])
    e = w.mcaCheckPages[0]
    assert e['state']['fits'][1] is not None
    w.mcaLiveClear()                                             # dropped; the run's flag stays until its end
    st = w.mcaCheckState(e)
    assert st['live'] and st['partner_why'] == 'Fit lines is running'
    assert st['nums'] == nums and all(f is None for f in st['fits'])
    assert w.mcaLive is True
    w.mcaLiveEnd(redraw=True)
    assert w.mcaLive is None
    assert recorder.exceptions == []


@pytest.mark.gui
def test_a_failed_fit_shows_the_last_runs_fits_again(xf, qapp, recorder):
    """``mcaLiveEnd(redraw=True)`` with no Stop marked is Fit lines' failure path: the live drawing is dropped and the
    Fit check shows the last run's fits, as before #743 (e)."""
    w = xf
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()                                           # #743 step 3: the Fit check's redraw, made now
    qapp.processEvents()
    before = w.mcaCheckPages[0]['state']['fits']
    w.mcaLiveStart(list(w.mcaFitsCurrent()['nums']))
    w.mcaCheckSettle()                                           # #743 step 3: the live start's redraw, made now
    e = w.mcaCheckPages[0]
    assert e['state']['live'] and all(f is None for f in e['state']['fits'])
    assert e['state']['partner_why'] == 'Fit lines is running'
    w.mcaLiveFits([('xeray', 1, w.mcaXeRayFits[0][1]), ('bad',), ('fit', 99, None)])
    assert w.mcaCheckPicked == 1 and 'fitting...' in e['axes']['b'].get_title()
    w.mcaLiveEnd(redraw=True)                                    # failed: no result, no mark
    qapp.processEvents()
    assert w.mcaLive is None and w.mcaLiveShow is None and not e['state'].get('live')
    assert [f.peaks[0].area for f in e['state']['fits']] == [f.peaks[0].area for f in before]
    assert recorder.exceptions == []
