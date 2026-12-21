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
    assert calls == []                      # never through updateMcaIntPlot (it reads the results, redraws the check)
    assert _results(w) == kept
    assert np.array_equal(w.mcaLiveShow.rows(), np.asarray(w.mcaIntData, float), equal_nan=True)   # all in: the landed
    w.mcaLiveEnd(redraw=True)               # no mark: the failure path; the pane shows the results again
    assert w.mcaLiveShow is None and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert np.array_equal(_pane(w, "#0 reader's fit"), np.asarray(w.mcaIntData, float)[:, 3])
    assert recorder.exceptions == []


def test_a_zoom_set_mid_run_survives_the_next_batch(window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the final review's M7: once the user zooms or pans the result pane mid-run, the next batches move the
    points and leave the limits alone, until the next whole draw (a switch back to the pane), which scales anew."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    pts = [i for i, it in enumerate(items) if it[0] == 'point']
    w.mcaLiveFits(items[:pts[0] + 1])
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    w.ui.mcaIntPlotMplWidget.canvas.draw()
    assert not w.mcaLivePane.zoomed(ax)                              # a draw alone is not taken for a zoom
    ax.set_xbound(0.25, 0.75)                                       # the user's zoom, as the toolbar's makes it
    ax.set_ybound(-1.0, 1.0)                                         # (it leaves autoscaling on)
    w.mcaLiveFits(items[pts[0] + 1:pts[2] + 1])
    assert int(np.isfinite(_pane(w, "#0 reader's fit")).sum()) == 3          # the points moved in
    assert ax.get_xlim() == (0.25, 0.75) and ax.get_ylim() == (-1.0, 1.0)    # the zoom kept
    w.mcaLivePaneDraw(w.mcaLiveShow, full=True)                      # a whole draw: scaled to the points anew
    assert ax.get_ylim() != (-1.0, 1.0)
    w.mcaLiveEnd(redraw=True)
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
    w.mcaFitLinesPushButton.click()                                  # an earlier run: the results to come back to
    w.mcaCheckSettle()
    qapp.processEvents()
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
    assert before is not None and w.mcaIntData is before and w.mcaLiveShow is None
    assert w.mcaCheckLiveLabel.text() == '' and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert np.array_equal(_pane(w, "#0 reader's fit"), np.asarray(before, float)[:, 3], equal_nan=True)   # the results
    assert recorder.exceptions == []


def _stopped_run(w, qapp, monkeypatch):
    """A Fit lines run after an earlier one, stopped at its first drawn point: (the earlier results, its live
    display)."""
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    before = w.mcaIntData
    drawn = threading.Event()
    _slowed(monkeypatch, drawn)
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        if any(i[0] == 'point' for i in items) and not drawn.is_set():
            w.mcaFitAction()                                         # Stop fitting
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    return before, w.mcaLiveShow


def test_a_stopped_display_is_dropped_and_the_pane_redrawn_when_its_spectra_leave_the_selection(
        window, qapp, tmp_path, recorder, monkeypatch):
    """#743 (e), the Task 2 review: the mark belongs to the spectra the run fitted. Select others, and the display is
    dropped for good (re-selecting does not bring it back) and the pane shows the earlier results again."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    before, show = _stopped_run(w, qapp, monkeypatch)
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    assert show is not None and show.stopped is not None and ax.get_title() == show.note()
    lst = w.ui.imageListWidget
    picked = [lst.row(i) for i in lst.selectedItems()]
    lst.item(picked[0]).setSelected(False)                           # one of the run's spectra leaves the selection
    w.flushPendingSelection()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert w.mcaLiveShow is None and ax.get_title() == '' and w.mcaCheckLiveLabel.text() == ''
    assert w.mcaIntData is before
    assert np.array_equal(_pane(w, "#0 reader's fit"), np.asarray(before, float)[:, 3], equal_nan=True)
    lst.item(picked[0]).setSelected(True)                            # selected again: the mark does not come back
    w.flushPendingSelection()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert w.mcaLiveShow is None and ax.get_title() == '' and w.mcaCheckLiveLabel.text() == ''
    assert recorder.exceptions == []


def test_the_live_display_getter_drops_nothing(window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the final review's M3: mcaLiveShown only says which display is on show. A stopped display whose spectra
    left the selection is not shown, but only the selection handler drops it (the test above), so that no plot is
    redrawn from inside another's redraw (updateMcaIntPlot asks mcaLiveShown)."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    _before, show = _stopped_run(w, qapp, monkeypatch)
    calls = []
    monkeypatch.setattr(w, 'mcaLiveClear', lambda *a, **k: calls.append((a, k)))
    w.selectedMcaScanNums = list(w.selectedMcaScanNums)[1:]
    assert w.mcaLiveShown() is None and w.mcaLiveShow is show
    w.updateMcaIntPlot()
    assert calls == [] and w.mcaLiveShow is show
    assert recorder.exceptions == []


def test_rows_changed_mid_run_leave_the_running_display_on_show_and_stop_keeps_the_mark(window, qapp, tmp_path,
                                                                                       recorder, monkeypatch):
    """#743, the final review's M2: the last run's rows changed while the sum's stage runs (a row deleted from the
    list) do not hide the running display: it goes on filling in, and Stop keeps it, marked. The rule that new rows
    take the place of a display applies once it is stopped (or in the elements' stage)."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    show = w.mcaLiveShow
    w.mcaIntData = [list(r) for r in w.mcaIntData[1:]]               # a row of the last run's list deleted mid-run
    assert w.mcaLiveRunning() is show
    j = next(i for i, it in enumerate(items) if it[0] == 'point') + 1
    w.mcaLiveFits(items[:j])
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    assert ax.get_title() == mcalive.RUNNING_SUM % (1, len(nums))
    task = type('Task', (), {'done': False, 'cancel': lambda self: None})()
    monkeypatch.setattr(w, 'backgroundTasks', {'Fit lines': task})
    w.mcaFitAction()                                                 # Stop fitting: the display stops at once
    monkeypatch.setattr(w, 'backgroundTasks', {})
    assert w.mcaLiveStopped() is show and show.stopped == 1          # then the job's Cancelled
    assert w.mcaLiveShown() is show and ax.get_title() == show.note() == w.mcaCheckLiveLabel.text()
    w.mcaIntData = [list(r) for r in w.mcaIntData]                   # rows made anew after Stop: the display gives way
    assert w.mcaLiveShown() is None
    assert recorder.exceptions == []


@pytest.mark.parametrize('anew', ['sum all', 'merge'])
def test_rows_made_anew_mid_run_drop_the_display_at_stop(window, qapp, tmp_path, recorder, monkeypatch, anew):
    """#743, the backlog's B1: Sum All or a merge (rows made anew, not a row deleted) while the sum's stage runs, then
    Stop: the display gives way, so that a stopped run is never drawn beside another sum's list (docs/MANUAL_NOTES.md,
    chapter 8). The pane holds no live point and no stopped mark: it shows the new rows."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    show = w.mcaLiveShow
    j = next(i for i, it in enumerate(items) if it[0] == 'point') + 1
    w.mcaLiveFits(items[:j])
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    assert ax.get_title() == mcalive.RUNNING_SUM % (1, len(nums))
    if anew == 'sum all':
        w.mcaSumAll()
    else:
        w.uimcamerge = type('Merge', (), {'resLineEdit': type('Edit', (), {'text': lambda self: '0.5'})(),
                                          'close': lambda self: None})()
        w.mcaIntMerge()
    rows = w.mcaIntData
    assert len(rows) and w.mcaLiveRunning() is show                  # running: it goes on filling in (M2)
    w.mcaLiveFits(items[j:j + 1])
    task = type('Task', (), {'done': False, 'cancel': lambda self: None})()
    monkeypatch.setattr(w, 'backgroundTasks', {'Fit lines': task})
    w.mcaFitAction()                                                 # Stop fitting
    monkeypatch.setattr(w, 'backgroundTasks', {})
    assert w.mcaLiveStopped() is None and w.mcaLiveShow is None      # then the job's Cancelled: nothing to mark
    assert w.mcaIntData is rows
    assert 'stopped' not in ax.get_title() and w.mcaCheckLiveLabel.text() == ''
    shown = [np.asarray(c.lines[0].get_ydata(), float) for c in ax.containers]
    assert shown and all(len(y) == len(rows) for y in shown)
    assert any(np.array_equal(y, np.asarray(rows, float)[:, 3], equal_nan=True) for y in shown)   # the new rows
    assert recorder.exceptions == []


def test_a_stopped_pane_honours_keep_fixed(window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the Task 2 review: the live branch of updateMcaIntPlot leaves a fixed range of Plot options applied
    when ``keep_fixed``, as the results' branch does."""
    import mplwidget
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    _stopped_run(w, qapp, monkeypatch)
    calls = []
    real = mplwidget.skip_fixed_ranges
    monkeypatch.setattr(mplwidget, 'skip_fixed_ranges', lambda ax: (calls.append(1), real(ax))[1])
    w.updateMcaIntPlot(keep_fixed=True)
    assert calls == [] and w.mcaLiveShow is not None
    w.updateMcaIntPlot()
    assert calls == [1]
    assert recorder.exceptions == []


def test_a_failure_after_a_stop_drops_the_mark_and_restores_the_plots(window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the Task 2 review: Stop pressed, then the job fails (JobFailed): the failure wins, so no "stopped ...
    not saved" mark stays beside the failure notice, and the pane shows the earlier results."""
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    before = w.mcaIntData

    def failing(*a, **k):
        w.mcaLiveRunning().stop()
        raise procjob.JobFailed('the process ended')
    monkeypatch.setattr(w, 'runInBackground', failing)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert w.mcaLiveShow is None and w.mcaCheckLiveLabel.text() == ''
    assert w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == '' and w.mcaIntData is before
    assert not any('stopped at' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_an_error_after_the_run_ended_drops_a_display_left_in_place(window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the Task 2 review: ``fitlines.outcome`` raises after mcaLiveEnd(redraw=False): the running display must
    not stay on show."""
    from lss_core import fitlines
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)

    def boom(*a, **k):
        raise TypeError('outcome failed')
    monkeypatch.setattr(fitlines, 'outcome', boom)
    with pytest.raises(TypeError):
        w.mcaFitLines()
    assert w.mcaLiveShow is None and w.mcaCheckLiveLabel.text() == ''


def test_a_failing_clear_after_an_error_lets_the_first_error_through(window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the final review's M4: where the wrapper's own drop of the live display fails too, the error that came
    first is the one raised, and the drop's failure is logged."""
    from lss_core import fitlines
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)

    def boom(*a, **k):
        raise TypeError('outcome failed')

    def clear(*a, **k):
        raise RuntimeError('the drop failed')
    monkeypatch.setattr(fitlines, 'outcome', boom)
    monkeypatch.setattr(w, 'mcaLiveClear', clear)
    logged = []
    monkeypatch.setattr(w.log, 'exception', lambda msg, *a, **k: logged.append(msg))
    with pytest.raises(TypeError, match='outcome failed'):
        w.mcaFitLines()
    assert logged and 'live display' in logged[-1]
    assert recorder.exceptions == []


def test_the_elements_stage_leaves_the_results_pane_alone_and_clears_with_a_redraw(window, qapp, tmp_path, recorder,
                                                                                  monkeypatch):
    """#743, the Task 2 review: in the elements stage, with no live curves yet, a pane draw leaves the results pane
    (its legend title) as it is; an elements stage that does not run (the task busy) drops the display and the pane
    is redrawn from the results."""
    import statusprogress
    from test_fitlines_window import _open_xf
    from views import mcalive
    w = _open_xf(window, qapp, tmp_path)
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    qapp.processEvents()
    ax = w.ui.mcaIntPlotMplWidget.canvas.ax
    show = w.mcaLiveShow = mcalive.LiveState(list(w.mcaLineFits[2]), elements=(1, 2), rows_then=w.mcaIntData)
    show.land_sum(w.mcaIntData)
    ax.set_title('per-element method: x')
    w.mcaLivePaneDraw(show)
    assert ax.get_title() == 'per-element method: x'
    show.pane_drawn = True
    monkeypatch.setattr(w, 'runInBackground', lambda *a, **k: statusprogress.BUSY)
    w.mcaFitElementsAfterSum(list(show.nums), {1: None}, [], None, {})
    assert w.mcaLiveShow is None and ax.get_title() == ''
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


def test_the_fit_checks_result_panel_fills_in_blitted_as_a_whole_draw_shows_it(window, qapp, tmp_path, recorder,
                                                                              monkeypatch):
    import test_gui_mca_check_blit as blit
    w = blit._open(window, qapp, tmp_path, 'xf')
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    blit._as_whole(qapp, e, 'Fit lines started')
    for j in range(0, len(items), 3):
        w.mcaLiveFits(items[j:j + 3])
        assert not e['canvas']._draw_pending                  # drawn at once
        blit._as_whole(qapp, e, 'live %s' % [i[:2] for i in items[j:j + 3]])
        got = sum(1 for i in items[:j + 3] if i[0] == 'point')
        if got:
            assert int(np.isfinite(e['state']['rows']['y']).sum()) == got
    assert np.array_equal(e['state']['rows']['y'], w.mcaLiveShow.rows()[:, 3], equal_nan=True)
    assert np.array_equal(e['state']['rows']['y'], np.asarray(w.mcaIntData, float)[:, 3])   # all in: the landed rows
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


def test_the_extra_panels_show_each_fit_as_it_comes(window, qapp, tmp_path, recorder, monkeypatch):
    from lss_core import fitpreview as F
    from test_gui_mca_fit_check import _open
    w = _open(window, qapp, tmp_path)
    nums, _els, items, _ = _job_items(w, qapp, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    e['panels'].panelButtons[4].click()
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    qapp.processEvents()
    assert e['panels'].points() == [0, 3, 5]
    panels = e['panels'].panel_widgets()
    assert all(pn.text_of('state') == F.NO_FIT_YET for pn in panels)          # nothing fitted yet
    w.mcaLiveFits([i for i in items if i[1] == 0])               # spectrum 1: XeRay's, the reader's, its point
    qapp.processEvents()
    assert len(panels[0].model_line.get_data()[0])                               # its fit, drawn
    assert all(pn.text_of('state') == F.NO_FIT_YET for pn in panels[1:])
    w.mcaLiveFits([i for i in items if i[1] != 0])
    qapp.processEvents()
    assert all(len(pn.model_line.get_data()[0]) for pn in panels)
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


def test_the_result_panel_says_fit_lines_is_running_before_the_first_point(window, qapp, tmp_path, recorder,
                                                                           monkeypatch):
    import test_gui_mca_check_blit as blit
    w = blit._open(window, qapp, tmp_path, 'xf')
    nums, _els, _items, _ = _job_items(w, qapp, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums)
    w.mcaCheckSettle()
    qapp.processEvents()
    texts = [t.get_text() for t in e['axes']['c'].texts]
    assert texts and not any('run Fit lines' in t for t in texts)              # it is running, not to be run
    assert any(w.mcaLiveShow.note() in t for t in texts)
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


def _elements(window, qapp, tmp_path, monkeypatch, model='two-models'):
    """The seven-element file, Combined asked as the main result under ``model``, fitted once (its jobs' items kept):
    (the window, nums, elements, the sum job's items, the elements job's items)."""
    import copy
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': model, 'main': 'combined'}
    w.mcaPresetApply(p)
    nums, els, first, second = _job_items(w, qapp, monkeypatch)
    return w, nums, els, first, second


def _start(w, nums, elements, stage):
    """A new run's live display, as mcaFitLines leaves it: in the sum's stage, or after the sum landed."""
    w.mcaCheckTimer.stop()
    w.mcaLiveStart(nums, elements)
    w.mcaCheckSettle()
    if stage == 'elements':
        w.mcaLiveEnd()
        w.forgetMcaElements()               # the sum's landing forgets the last run's elements
        w.mcaLiveLandSum(True)
        w.updateMcaInt()                    # and draws its rows


def _same(a, b):
    return np.array_equal(np.asarray(a, float), np.asarray(b, float), equal_nan=True)


def test_the_elements_page_fills_in_at_most_once_a_second_with_the_newest_point(window, qapp, tmp_path, recorder,
                                                                               monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    kept = _results(w)
    drawn = []
    real = e['layout'].draw
    monkeypatch.setattr(e['layout'], 'draw',
                        lambda axes, st, part=None: (drawn.append(int(w.mcaLiveShow.got_el.sum())),
                                                     real(axes, st, part))[1])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)      # the second batch comes within "a second"
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])
    w.mcaLiveFits(pts[1:])
    assert drawn == [1] and w.mcaLiveTimer.isActive()        # drawn once; the newest is left to the timer
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    w.mcaLiveCatchUp()                                         # the timer's end
    assert drawn == [1, len(pts)] and w.mcaCheckPicked == pts[-1][1]   # with the newest point
    at = e['state']['elements_at']
    for _kind, k, lp in pts:
        got = at(k)
        assert got is not None and _same(got['combined']['I'], lp.combined[0])
        assert all(_same(got['each'][el]['I'], lp.each[el][0]) for el in got['each'])
    assert mcalive.RUNNING_ELEMENTS % (len(pts), len(nums)) in e['canvas'].figure.get_suptitle()
    assert _results(w) == kept
    assert recorder.exceptions == []


def test_a_batch_drawn_at_once_cancels_the_pending_catch_up(window, qapp, tmp_path, recorder, monkeypatch):
    """A whole draw made at once has the newest point: the catch-up timer left by an earlier batch is not owed."""
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])
    w.mcaLiveFits(pts[1:2])
    assert w.mcaLiveTimer.isActive()                           # the second batch is left to the timer
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    e['canvas']._lss_draw_took = 0.0                           # the last render cost nothing: the next may come now
    w.mcaLiveFits(pts[2:])                                     # drawn whole at once, with the newest point
    assert not w.mcaLiveTimer.isActive()
    assert recorder.exceptions == []


def test_a_play_does_not_run_on_the_elements_page_while_its_points_come(window, qapp, tmp_path, recorder, monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    w.mcaCheckChangedLater(play=True)                          # as the sum's landing does
    w.mcaCheckSettle()
    assert not w.mcaCheckTimer.isActive() and getattr(w, 'mcaCheckPlaying', None) is not e
    drawn = []
    real = e['layout'].draw

    def seen(axes, st, part=None):
        at = st.get('elements_at') if st else None
        drawn.append((int(st.get('picked', 0)), at is not None and at(int(st.get('picked', 0))) is not None))
        return real(axes, st, part)
    monkeypatch.setattr(e['layout'], 'draw', seen)
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])
    w.mcaLiveFits(pts[1:3])                                    # within the limit: no whole draw
    for _ in range(3):
        qapp.processEvents()
        if w.mcaCheckTimer.isActive():
            w.mcaCheckTimer.stop()
            w.mcaCheckStep()                                   # a play step, were one running
    assert len(drawn) == 1 and drawn[0][1]                     # one whole draw, at a spectrum with elements
    assert recorder.exceptions == []


def _held_check(window, qapp, tmp_path, monkeypatch, n=2):
    """#743 ruling 2: the elements' stage under way, ``n`` points in, the Fit check on show with the landed sum's play
    asked for (held): (the window, its Fit check page, the elements job's points, the whole draws and the part draws
    of that page counted from now)."""
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    w.mcaCheckChangedLater(play=True)                          # as the sum's landing does
    w.mcaCheckSettle()
    whole, parts = [], []
    real = e['layout'].draw
    monkeypatch.setattr(e['layout'], 'draw', lambda axes, st, part=None:
                        ((whole if part is None else parts).append(part), real(axes, st, part))[1])
    pts = [i for i in second if i[0] == 'point']
    if n:
        w.mcaLiveFits(pts[:n])
    return w, e, pts, whole, parts


def _most_counts(st, k):
    """The element with the most counts in spectrum ``k`` of the Fit check's state ``st``, from its spectra."""
    series = st['elements_at'](k)['series']
    counts = {el: float(np.nansum(np.asarray(d, float)[:, 1])) for el, d in series.items()}
    return max(counts, key=counts.get)


def test_while_the_elements_come_the_fit_check_waits_to_play_and_b_shows_the_newest_element(window, qapp, tmp_path,
                                                                                             recorder, monkeypatch):
    """#743 ruling 2 (main man's reading of the owner's m743c, 2026-12-20): while the elements' stage runs, the Fit
    check's play of the landed sum waits, and (b) shows the newest element's fit, of the element with the most counts
    at that point where none was clicked, blitted (no whole draw)."""
    w, e, pts, whole, parts = _held_check(window, qapp, tmp_path, monkeypatch)
    assert not w.mcaCheckTimer.isActive() and w.mcaCheckPlayHeld is not None     # the play waits
    k = pts[1][1]
    st = e['state']
    assert w.mcaCheckPicked == k and st['picked'] == k
    most = _most_counts(st, k)
    assert st['b_element'](k) == most
    assert whole == [] and 'b' in parts
    title = e['axes']['b'].get_title()
    assert title.startswith('(b) element %d of spectrum %d (most counts)' % (most, k + 1))
    assert w.mcaLiveShow.note() in title                       # how far the elements have got
    w.mcaLiveFits(pts[2:3])
    assert w.mcaCheckPicked == pts[2][1] and whole == []       # the next point: (b) follows it
    assert recorder.exceptions == []


def test_the_element_last_clicked_stays_in_b_while_the_elements_come(window, qapp, tmp_path, recorder, monkeypatch):
    """#743 ruling 2: the element last clicked on the Elements page is the one (b) shows while the elements come,
    over the one with the most counts, and a spectrum picked meanwhile keeps it."""
    import types
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    page = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(page['page'])
    _start(w, nums, els, 'elements')
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])                                     # the Elements page drawn whole, its panels made
    k = pts[0][1]
    most = _most_counts(page['state'], k)
    other = next(el for el in els if el != most and 'e%d' % el in page['axes'])
    w.mcaElementsPanelClicked(page, types.SimpleNamespace(inaxes=page['axes']['e%d' % other]))
    e = w.mcaCheckPages[0]
    assert w.mcaSubTabs.currentWidget() is e['page']           # the click opens the Fit check
    w.mcaLiveFits(pts[1:3])
    k = pts[2][1]
    assert w.mcaCheckPicked == k and e['state']['b_element'](k) == other
    assert e['axes']['b'].get_title().startswith('(b) element %d of spectrum %d (last clicked)' % (other, k + 1))
    w.mcaCheckPick(e, 0)                                       # a spectrum picked by hand
    assert e['state']['b_element'](0) == other
    assert recorder.exceptions == []


def test_a_stop_in_the_elements_stage_gives_b_back_the_sum_and_plays_it(window, qapp, tmp_path, recorder,
                                                                       monkeypatch):
    """#743 ruling 2: a Stop in the elements' stage ends it: the Fit check is drawn as before #743, (b) the sum's own
    fit, and the landed sum's play that waited starts; the Elements pages keep the mark."""
    w, e, pts, whole, _parts = _held_check(window, qapp, tmp_path, monkeypatch)
    show = w.mcaLiveShow

    def stopped(*a, **k):
        raise pg.Cancelled()
    monkeypatch.setattr(w, 'runInBackground', stopped)
    w.mcaFitElementsAfterSum(list(show.nums), {1: None}, [], None, {})
    w.mcaCheckSettle()
    assert show.stopped == 2
    assert w.mcaCheckTimer.isActive() and w.mcaCheckPlaying is e
    st = e['state']
    assert not st.get('live_b') and not callable(st.get('b_element'))
    assert e['axes']['b'].get_title().startswith('(b) spectrum ')                # the sum's own fit
    assert w.mcaElementsPage['dirty'] and w.mcaMetaPage['dirty']           # they show the mark when shown
    w.mcaCheckTimer.stop()
    assert recorder.exceptions == []


def test_an_elements_stage_that_does_not_run_gives_b_back_the_sum_and_plays_it(window, qapp, tmp_path, recorder,
                                                                              monkeypatch):
    """#743 ruling 2: the elements' stage gives no result (here the task busy; a failure and a drop take the same
    path): the live drawing is dropped, the pane redrawn from the results, and the Fit check drawn as before #743 with
    the landed sum's play that waited."""
    import statusprogress
    w, e, _pts, _whole, _parts = _held_check(window, qapp, tmp_path, monkeypatch)
    show = w.mcaLiveShow
    show.pane_drawn = True
    monkeypatch.setattr(w, 'runInBackground', lambda *a, **k: statusprogress.BUSY)
    w.mcaFitElementsAfterSum(list(show.nums), {1: None}, [], None, {})
    w.mcaCheckSettle()
    assert w.mcaLiveShow is None and w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == ''
    assert w.mcaCheckTimer.isActive() and w.mcaCheckPlaying is e
    assert not e['state'].get('live_b')
    w.mcaCheckTimer.stop()
    assert recorder.exceptions == []


def test_a_change_of_the_rows_while_the_elements_come_drops_the_waiting_play(window, qapp, tmp_path, recorder,
                                                                           monkeypatch):
    """#743 ruling 2, the review's finding 1: the rows redrawn mid-stage (a row deleted, a merge: updateMcaIntPlot,
    which redraws the Fit check) change the results, so the play that waited is not owed when the stage ends, as such
    a change stopped a running play before."""
    import statusprogress
    w, e, _pts, _whole, _parts = _held_check(window, qapp, tmp_path, monkeypatch)
    show = w.mcaLiveShow
    assert w.mcaCheckPlayHeld is not None
    w.updateMcaIntPlot()
    assert w.mcaCheckPlayHeld is None
    monkeypatch.setattr(w, 'runInBackground', lambda *a, **k: statusprogress.BUSY)
    w.mcaFitElementsAfterSum(list(show.nums), {1: None}, [], None, {})
    w.mcaCheckSettle()
    assert not w.mcaCheckTimer.isActive()
    assert recorder.exceptions == []


def test_a_drop_leaves_a_fit_check_that_showed_nothing_of_the_elements_and_its_play_alone(window, qapp, tmp_path,
                                                                                         recorder, monkeypatch):
    """#743, the final review's M8 kept by ruling 2's review (finding 2): with the Elements view off, the Fit check
    shows nothing of the elements' stage and plays the landed sum at once; a stage that does not run neither redraws
    it nor stops that play."""
    import statusprogress
    w, nums, els, _first, _second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    monkeypatch.setattr(w, 'mcaElementsViewOn', lambda: False)
    e['dirty'] = True
    w.mcaCheckChangedLater(play=True)                          # as the sum's landing does
    w.mcaCheckSettle()
    assert w.mcaCheckTimer.isActive() and w.mcaCheckPlaying is e and w.mcaCheckPlayHeld is None
    assert not e['state'].get('live_b')
    whole = []
    real = e['layout'].draw
    monkeypatch.setattr(e['layout'], 'draw', lambda axes, st, part=None:
                        (whole.append(1) if part is None else None, real(axes, st, part))[1])
    show = w.mcaLiveShow
    show.pane_drawn = True
    monkeypatch.setattr(w, 'runInBackground', lambda *a, **k: statusprogress.BUSY)
    w.mcaFitElementsAfterSum(list(show.nums), {1: None}, [], None, {})
    assert w.mcaLiveShow is None
    assert w.mcaCheckTimer.isActive() and w.mcaCheckPlaying is e
    assert whole == [] and not e['dirty']
    w.mcaCheckTimer.stop()
    assert recorder.exceptions == []


def test_a_spectrum_picked_by_hand_while_the_elements_come_cancels_the_waiting_play(window, qapp, tmp_path,
                                                                                   recorder, monkeypatch):
    """#743 ruling 2: as before #743, a spectrum picked by hand stops the play: the one that waited does not start
    when the elements' stage ends."""
    import statusprogress
    w, e, _pts, _whole, _parts = _held_check(window, qapp, tmp_path, monkeypatch)
    show = w.mcaLiveShow
    w.mcaCheckPick(e, 0)
    monkeypatch.setattr(w, 'runInBackground', lambda *a, **k: statusprogress.BUSY)
    w.mcaFitElementsAfterSum(list(show.nums), {1: None}, [], None, {})
    w.mcaCheckSettle()
    assert not w.mcaCheckTimer.isActive()
    assert recorder.exceptions == []


def test_a_switch_to_the_elements_page_mid_run_picks_the_newest_fitted_spectrum_and_waits_its_turn(
        window, qapp, tmp_path, recorder, monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    _start(w, nums, els, 'elements')
    pts = [i for i in second if i[0] == 'point']
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaLiveFits(pts[:2])
    w.mcaCheckPicked = len(nums) - 1                           # a spectrum not fitted yet
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    assert w.mcaCheckPicked == pts[1][1] and w.mcaElementsPage['state']['elements_at'](w.mcaCheckPicked) is not None
    drawn = []
    real = w.mcaCheckRefresh
    monkeypatch.setattr(w, 'mcaCheckRefresh', lambda *a, **k: (drawn.append(1), real(*a, **k))[1])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)
    w.mcaLiveFits(pts[2:3])
    assert drawn == [] and w.mcaLiveTimer.isActive()           # the next point waits: the page was just drawn whole
    w.mcaLiveTimer.stop()
    assert recorder.exceptions == []


def test_after_a_long_whole_draw_the_elements_page_waits_as_long_after_its_end(window, qapp, tmp_path, recorder,
                                                                              monkeypatch):
    """#743, the final review's I2: a whole draw asked 2.5 s ago whose render ended 0.1 s ago (it took 2.4 s) is
    past FULL_EVERY_S from its start, but the window gets as long as it took before the next: the batch waits for
    the timer."""
    import time
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'elements')
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])
    qapp.processEvents()
    drawn = []
    real = w.mcaCheckRefresh
    monkeypatch.setattr(w, 'mcaCheckRefresh', lambda *a, **k: (drawn.append(1), real(*a, **k))[1])
    now = time.monotonic()
    w.mcaLiveShow.full_at['elements'] = now - 2.5
    e['canvas']._lss_drawn_at = now - 0.1
    e['canvas']._lss_draw_took = 2.4                            # the render's own length (the backlog's B3)
    w.mcaLiveFits(pts[1:2])
    assert drawn == [] and w.mcaLiveTimer.isActive()
    # #855: the interval asked, not remainingTime(): the timer is a QTimer of the default kind (Qt.CoarseTimer),
    # whose timeout Qt may move by up to 5 % either way, so 2300 ms read up to about 2415 ms on CI. The display is a
    # throttle and needs no exact timing; the wait asked is at most the 2.3 s from ``now``.
    assert 1500 < w.mcaLiveTimer.interval() <= 2300
    w.mcaLiveTimer.stop()
    assert recorder.exceptions == []


def test_an_unrelated_render_of_the_elements_page_delays_the_next_point_only_as_long_as_it_took(
        window, qapp, tmp_path, recorder, monkeypatch):
    """#743, the backlog's B3: the canvas records each full render's own length (``_lss_draw_took``) beside its end
    (``_lss_drawn_at``). A render long after the last live draw was asked (a pick on a clean page, a resize) holds
    the next point back only as long as that render took: the last live draw asked 30 s ago, a pick of 0.5 s ended
    9.5 s ago, and the next point is drawn at once."""
    import time
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    cv = e['canvas']
    before = time.monotonic()
    cv.draw()
    after = time.monotonic()
    assert 0.0 <= cv._lss_draw_took <= after - before
    assert before <= cv._lss_drawn_at - cv._lss_draw_took and cv._lss_drawn_at <= after
    _start(w, nums, els, 'elements')
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:1])
    qapp.processEvents()
    if getattr(w, 'mcaLiveTimer', None) is not None:
        w.mcaLiveTimer.stop()               # the landing's redraw just ended: that point waited its turn (B2)
    drawn = []
    real = w.mcaCheckRefresh
    monkeypatch.setattr(w, 'mcaCheckRefresh', lambda *a, **k: (drawn.append(1), real(*a, **k))[1])
    now = time.monotonic()
    w.mcaLiveShow.full_at['elements'] = now - 30.0
    cv._lss_drawn_at = now - 9.5
    cv._lss_draw_took = 0.5
    w.mcaLiveFits(pts[1:2])
    assert drawn == [1]
    t = getattr(w, 'mcaLiveTimer', None)
    assert t is None or not t.isActive()
    assert recorder.exceptions == []


def test_a_switch_to_element_checks_mid_run_counts_against_the_throttle(window, qapp, tmp_path, recorder,
                                                                       monkeypatch):
    """#743, the final review's M5: Element checks drawn whole on a switch mid-run count as a whole draw, as the
    Elements page's do: the next batch waits its turn."""
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    _start(w, nums, els, 'elements')
    pts = [i for i in second if i[0] == 'point']
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaLiveFits(pts[:2])
    w.mcaSubTabs.setCurrentWidget(w.mcaMetaPage['page'])        # (b): drawn whole at once
    assert w.mcaMetaPage['state']['live_note'] == mcalive.RUNNING_ELEMENTS % (2, len(nums))
    drawn = []
    real = w.mcaCheckRefresh
    monkeypatch.setattr(w, 'mcaCheckRefresh', lambda *a, **k: (drawn.append(1), real(*a, **k))[1])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)
    w.mcaLiveFits(pts[2:3])
    assert drawn == [] and w.mcaLiveTimer.isActive()           # the next point waits: the page was just drawn whole
    w.mcaLiveTimer.stop()
    assert recorder.exceptions == []


def test_element_checks_and_the_pane_fill_in_and_catch_up_on_a_switch(window, qapp, tmp_path, recorder, monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    _start(w, nums, els, 'elements')
    pts = [i for i in second if i[0] == 'point']
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])  # the Fit check: nothing of the elements is drawn there
    w.mcaLiveFits(pts[:2])
    assert w.mcaMetaPage['dirty'] and w.mcaElementsPage['dirty'] and w.mcaLiveShow.dirty['pane']
    w.mcaSubTabs.setCurrentWidget(w.mcaMetaPage['page'])       # (b): caught up at once
    st = w.mcaMetaPage['state']
    assert st['live_note'] == mcalive.RUNNING_ELEMENTS % (2, len(nums))
    loss = st['meta']['loss_elements']
    assert np.isfinite(loss[:2]).all() and not np.isfinite(loss[2:]).any()
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    assert int(np.isfinite(_pane(w, 'combined')).sum()) == 2  # (f) Combined, point by point
    assert _pane(w, "#0 reader's fit") is not None             # over the sum's rows, as landed
    w.mcaLiveFits(pts[2:])                                     # on show: drawn in place
    assert _same(_pane(w, 'combined'), w.mcaLiveShow.combined[:, 0]) and np.isfinite(_pane(w, 'combined')).all()
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    assert w.mcaElementsPage['state']['elements_at'](len(nums) - 1) is not None
    assert recorder.exceptions == []


def test_a_stop_in_the_elements_stage_keeps_their_points_marked(window, qapp, tmp_path, recorder, monkeypatch):
    w, nums, els, _first, second = _elements(window, qapp, tmp_path, monkeypatch)
    _start(w, nums, els, 'elements')
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    pts = [i for i in second if i[0] == 'point']
    w.mcaLiveFits(pts[:2])
    kept = _results(w)
    show = w.mcaLiveStopped()
    mark = mcalive.ELEMENTS_STOPPED_MARK % (2, len(nums), w.mcaSumSavedWord())
    assert show.stopped == 2 and show.note() == mark
    assert mark in e['canvas'].figure.get_suptitle()
    w.mcaLiveFits(pts[2:])                                     # after Stop nothing more is taken
    assert int(show.got_el.sum()) == 2
    assert w.mcaCheckLiveLabel.text() == ''                    # the sum landed: the Fit check shows the result
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    assert w.ui.mcaIntPlotMplWidget.canvas.ax.get_title() == mark
    assert _results(w) == kept
    assert recorder.exceptions == []


def test_under_per_element_the_elements_and_combined_come_with_the_sum(window, qapp, tmp_path, recorder,
                                                                      monkeypatch):
    w, nums, els, first, second = _elements(window, qapp, tmp_path, monkeypatch, model='per-element')
    assert not any(i[0] == 'point' for i in second)            # the second job fits nothing more there
    _start(w, nums, els, 'sum')
    w.mcaSubTabs.setCurrentWidget(w.mcaPlotSplitter)
    w.mcaLiveFits(first)
    for label in ("#0 reader's fit", 'combined'):
        assert np.isfinite(_pane(w, label)).all()
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    at = w.mcaElementsPage['state']['elements_at'](0)
    assert at is not None and _same(at['combined']['I'], w.mcaLiveShow.combined[0, 0])
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


@pytest.mark.parametrize('model', ['two-models', 'per-element'])
def test_in_the_sums_stage_fits_and_xeray_batches_never_draw_the_elements_page_whole(window, qapp, tmp_path, recorder,
                                                                                   monkeypatch, model):
    """#743, the final review's I1: on the Elements page in the sum's stage, a batch of fits alone (XeRay's first, then
    the reader's) or of the sum's points alone draws nothing whole; under 'per-element' the first batch with an
    element point is drawn whole, and the rest wait for the throttle (here 1000 s). The page has no part to blit
    (mcacheck.ELEMENTS has no ``part_axes``): each of its draws, whatever its ``part``, is a whole one."""
    import time
    w, nums, els, first, _second = _elements(window, qapp, tmp_path, monkeypatch, model=model)
    e = w.mcaElementsPage
    w.mcaSubTabs.setCurrentWidget(e['page'])
    _start(w, nums, els, 'sum')
    qapp.processEvents()
    # the live start's redraw long ended, as when the first spectrum's fit comes; one just ended holds the first
    # element batch back as long as it took (the backlog's B2, tests/test_mcalive.py)
    e['canvas']._lss_drawn_at = time.monotonic() - 100.0
    whole = []
    real = e['layout'].draw
    monkeypatch.setattr(e['layout'], 'draw', lambda axes, st, part=None: (whole.append(part), real(axes, st, part))[1])
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 1000.0)
    with_el = [j for j in range(0, len(first), 3)
               if any(i[0] == 'point' and i[2].each is not None for i in first[j:j + 3])]
    assert bool(with_el) == (model == 'per-element')
    for j in range(0, len(first), 3):
        w.mcaLiveFits(first[j:j + 3])
        qapp.processEvents()
        assert len(whole) == (1 if with_el and j >= with_el[0] else 0), j
    t = getattr(w, 'mcaLiveTimer', None)
    if t is not None:
        t.stop()
    assert recorder.exceptions == []


def test_fit_lines_draws_the_elements_as_they_come_then_the_result(window, qapp, tmp_path, recorder, monkeypatch):
    from lss_core.fitcore import elements as E
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    monkeypatch.setattr(w, 'mcaShowFitCheck', lambda later=False: None)    # the Elements page stays on show
    monkeypatch.setattr(mcalive, 'FULL_EVERY_S', 0.0)
    w.mcaSubTabs.setCurrentWidget(w.mcaElementsPage['page'])
    drawn = threading.Event()
    real = E.fit_elements

    def slowed(spectra, total, options=None, *a, on_point=None, **k):
        if not spectra or on_point is None:                    # Fit lines' own sum: as it is
            return real(spectra, total, options, *a, on_point=on_point, **k)

        def call(i, pf):
            on_point(i, pf)
            threading.Event().wait(0.03)
            drawn.wait(10.0)
        return real(spectra, total, options, *a, on_point=call, **k)
    monkeypatch.setattr(E, 'fit_elements', slowed)
    seen, cleared = [], []
    draw = w.mcaLiveFits

    def watch(items):
        draw(items)
        show = w.mcaLiveShow
        if show is not None and show.stage == 'elements' and any(i[0] == 'point' for i in items):
            seen.append(int(show.got_el.sum()))
            drawn.set()
    monkeypatch.setattr(w, 'mcaLiveFits', watch)
    clear = w.mcaLiveClear

    def keep(*a, **k):
        s = w.mcaLiveShow
        if s is not None:
            cleared.append((s.combined.copy(), s.got_el.copy()))
        return clear(*a, **k)
    monkeypatch.setattr(w, 'mcaLiveClear', keep)
    w.mcaFitLines()
    w.mcaCheckSettle()
    qapp.processEvents()
    assert seen and w.mcaElementsData is not None and w.mcaLiveShow is None
    comb, got = cleared[-1]
    d = w.mcaElementsData
    want = np.column_stack([d.combined_I, d.combined_dI])
    assert got.any() and np.array_equal(comb[got], want[got])  # each live point is the landed one, to the bit
    assert recorder.exceptions == []
