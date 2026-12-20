"""#743 (drawing Fit lines' results as they come), the owner's answers of 2026-12-20 (comment 7879611371): while Fit
lines runs, the displays fill in point by point from the jobs' points (fitlines.LivePoint):
- (a) the result pane, the Fit check with its 1/2/4 panels, the Elements sub-tab and Element checks;
- (b) a display switched to mid-run catches up at once;
- (e) after Stop, what was drawn stays, marked, and nothing is written (tests/test_gui_mca_live_fits.py);
- (f) Combined fills in point by point.
The live display never touches the results. Synthetic data only (the XFNTR series and test_fitlines_window's
seven-element file)."""
import threading

import numpy as np
import pytest

import test_gui_mca_one_entry as one
from lss_core import procjob
from lss_core import progress as pg
from views import mcalive

pytestmark = pytest.mark.gui


def _job_items(w, qapp, monkeypatch):
    """Fit lines once in the window (its jobs' arguments kept), then each job again here, live, in this thread:
    (the spectra's numbers, the elements, the sum job's items, the elements job's items or [])."""
    plan, seen = one._window_fit(w, qapp, monkeypatch)
    out = []
    for name, a, k, _res in seen:
        kw = {x: v for x, v in k.items() if x not in ('process', 'on_partial')}
        kw.update(live=True, pileup=plan.pileup)
        prog = pg.Progress()
        getattr(procjob, name)(prog, *a, **kw)
        out.append(list(prog.partials))
    els = sorted(seen[1][1][0]) if len(seen) > 1 else []
    return list(w.mcaLineFits[2]), els, out[0], (out[1] if len(out) > 1 else [])


def _pane(w, label):
    """The y data of the result pane's curve ``label``, or None."""
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    c = next((c for c in ax.containers if c.get_label() == label), None)
    return None if c is None else np.asarray(c.lines[0].get_ydata(), float)


def _results(w):
    """What the live display must never assign: the results, the fits kept, the previews' and the Fit check's caches."""
    names = ('mcaIntData', 'mcaElementsData', 'mcaLineFits', 'mcaXeRayFits', 'mcaMainResult', 'mcaFitCurves',
             'mcaLinesFit')
    prev = getattr(getattr(w, 'mcaFitSetup', None), 'previews', None)
    return (tuple(id(getattr(w, n, None)) for n in names) + (id(getattr(prev, '_fitted', None)),)
            + (tuple(sorted(map(str, w.mcaCheckCache))),))


def _slowed(monkeypatch, drawn):
    """Each spectrum's line fit takes a moment and then waits until the window has drawn a point. What is left when
    the job ends is not handed over (the window shows the result instead)."""
    from lss_core.fitcore import fluorescence as fl
    real = fl.fit_line_series

    def slowed(*a, on_fit=None, **k):
        def call(i, f):
            on_fit(i, f)
            threading.Event().wait(0.03)         # the recorder fixture makes time.sleep a no-op
            drawn.wait(10.0)
        return real(*a, on_fit=None if on_fit is None else call, **k)
    monkeypatch.setattr(fl, 'fit_line_series', slowed)


def test_the_pane_fills_in_from_the_points_and_the_results_are_untouched(window, qapp, tmp_path, recorder,
                                                                         monkeypatch):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    kept = _results(w)
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    calls = []
    real = w.updateMcaIntPlot
    monkeypatch.setattr(w, 'updateMcaIntPlot', lambda *a, **k: (calls.append(1), real(*a, **k))[1])
    n = len(nums)
    for j in range(0, len(items), 3):
        w.mcaLiveFits(items[j:j + 3])
        got = sum(1 for i in items[:j + 3] if i[0] == 'point')
        y = _pane(w, "#0 reader's fit")
        if got:
            assert y is not None and int(np.isfinite(y).sum()) == got
            assert w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == mcalive.RUNNING_SUM % (got, n)
    assert calls == []                      # never through updateMcaIntPlot (it reads the results, redraws the Fit check)
    assert _results(w) == kept
    assert np.array_equal(w.mcaLiveShow.rows(), np.asarray(w.mcaIntData, float), equal_nan=True)   # all in: the landed
    w.mcaLiveEnd(redraw=True)               # no mark: the failure path; the pane shows the results again
    assert w.mcaLiveShow is None and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert np.array_equal(_pane(w, "#0 reader's fit"), np.asarray(w.mcaIntData, float)[:, 3])
    assert recorder.exceptions == []


def test_the_pane_switched_to_mid_run_catches_up_and_goes_on_live(window, qapp, tmp_path, recorder, monkeypatch):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    drawn = threading.Event()
    _slowed(monkeypatch, drawn)
    seen, landed = [], []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'point' for i in items):
            if w.mcaSubTabs.currentWidget() is not w.mcaPlotSplitter:
                w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)     # (b): caught up at once
            y = _pane(w, "#0 reader's fit")
            seen.append((int(np.isfinite(y).sum()), int(w.mcaLiveShow.got_sum.sum())))
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    land = w.mcaLiveLandSum

    def keep(elements_next):
        s = w.mcaLiveShow
        landed.append((s.rows().copy(), s.got_sum.copy()))
        return land(elements_next)
    monkeypatch.setattr(w, 'mcaLiveLandSum', keep)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert seen and all(a == b for a, b in seen)             # every point taken is drawn, at every batch
    rows, got = landed[0]
    want = np.asarray(w.mcaIntData, float)
    assert got.any() and np.array_equal(rows[got], want[got])     # each live row is the landed row, to the bit
    assert w.mcaLiveShow is None and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert np.array_equal(_pane(w, "#0 reader's fit"), want[:, 3])    # the landing drew the results
    assert recorder.exceptions == []


def test_a_refused_result_drops_the_live_drawing_and_the_pane_shows_the_results_again(window, qapp, tmp_path,
                                                                                    recorder, monkeypatch):
    """#743, the Task 1 review (R2): points were drawn, but the run's outcome is refused (``out.empty``: no spectrum has
    a fit). The live drawing is dropped, the pane is redrawn from the results as they were, and nothing is marked."""
    import dataclasses
    from lss_core import fitlines
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    real = fitlines.outcome
    monkeypatch.setattr(fitlines, 'outcome', lambda *a, **k: dataclasses.replace(real(*a, **k), empty='no fits'))
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    drawn = threading.Event()
    _slowed(monkeypatch, drawn)
    seen = []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'point' for i in items):
            w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)         # the press brings the Fit check forward
            seen.append(w.ui.mcaIntPlotMplWidget.canvas.ax.get_title())
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    before = w.mcaIntData
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert any(t.startswith('Fit lines:') for t in seen)             # points had been drawn live
    assert w.mcaIntData is before and w.mcaLiveShow is None
    assert w.mcaCheckLiveLabel.text() == '' and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert recorder.exceptions == []


def test_a_result_that_lands_after_stop_is_not_marked_as_not_saved(window, qapp, tmp_path, recorder):
    """#743, the Task 1 review (R2): Stop was pressed but the sum landed all the same. Its rows are results, so the
    stopped mark must not stay on the elements' stage that follows."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    w.mcaLiveStart(list(w.selectedMcaScanNums)[:2], elements=(1, 2))
    show = w.mcaLiveShow
    show.stop()
    w.mcaIntData = np.zeros((2, 7))                                  # the landed rows
    w.mcaLiveLandSum(True)
    assert w.mcaLiveShow is None and w.mcaCheckLiveLabel.text() == ''
    w.mcaLiveEnd()
    assert recorder.exceptions == []
