"""#743, the third step against the window freezing while Fit lines runs: the Fit check's redraws at Fit lines' start
and at the end of its sum stage are made in a pass of the event loop of their own (``MainWindow.mcaCheckLater``),
after the rest of the turn that asked for them; at the end of each stage the result list and the spectra, which
redrew the Fit check's state and layout too, are held meanwhile (``mcaCheckHolding``), so that it is built once.
The play's first step waits its gap after the page's full draw (``mcaCheckTick``), and the wait for a worker handles
the window's events once more before it hands the live fits over (``waitForTask``).

What is checked, on synthetic data only:
- a run on the synthetic seven-element scan builds the Fit check's state and layout fewer times than before (counted
  on main before this step: 7 builds and 4 full canvas draws), makes no more full canvas draws, and ends with a
  picture equal to the pixel to a full draw of its artists forced then, the layout held (``_drawn_again``: no
  redraw lost, nothing stale on show);
- each redraw still to come is dropped, never made, when the run is stopped, a new run starts, the rows it was asked
  for are replaced, or the window closes in between; a spectrum picked by hand meanwhile is not taken back by the
  play;
- the play's tick right after a full draw waits for the rest of the gap, then steps;
- a drawing posted in one pass of the wait and the next batch of live fits never run back to back.
"""
import threading
import time

import numpy as np
import pytest

import test_fitlines_window as tfw
import test_gui_mca_fit_check as tfc

pytestmark = pytest.mark.gui

# counted on main before this step (5298a323), with this file's run: the Fit check page's state built (mcaCheckState
# for it) 7 times (the live start, the result list, the spectra, the play, the elements' result list, the elements'
# own call, the partner's arrival) and its canvas drawn whole 4 times (the live start, the result, the elements, the
# partner)
BASELINE_BUILDS = 7
BASELINE_DRAWS = 4


def _pause(s):
    threading.Event().wait(s)          # the recorder fixture makes time.sleep a no-op


def _drawn_again(cv):
    """The canvas drawn whole once more with its figure's layout engine held for that draw (its artists where they
    are), as RGBA. A settled picture equal to it shows every artist as it is now: no redraw was lost. The engine is
    held because a constrained layout is not a fixed point of one draw at every canvas size: on main before #743's
    third step too, the next full draw of a settled Fit check moved its panels by a pixel or so (some thousands of
    pixels changed at most window heights, none at others), so a comparison with a forced draw that runs the engine
    again passed or failed with the window's height, the screen's (LSS_TEST_SCREEN=portrait) included."""
    eng = cv.figure.get_layout_engine()
    eng.execute = lambda fig: None
    try:
        type(cv).draw(cv)
    finally:
        del eng.execute
    return np.asarray(cv.buffer_rgba()).copy()


def _pump(w, qapp, timeout=60.0):
    """Handle events, as the window does, until nothing of the run is to come (heartbeatPending: the redraws still to
    come, the partner's worker, the play's timer), at most ``timeout`` s."""
    end = time.monotonic() + timeout
    while w.heartbeatPending() and time.monotonic() < end:
        qapp.processEvents()
        _pause(0.005)
    qapp.processEvents()
    return not w.heartbeatPending()


def _counting(w, monkeypatch, e):
    """The Fit check page ``e``'s state builds (mcaCheckState for it) and its canvas's full draws, counted."""
    builds, draws = [], []
    real_state = w.mcaCheckState

    def state(page=None):
        if page is e:
            builds.append(1)
        return real_state(page)
    monkeypatch.setattr(w, 'mcaCheckState', state)
    cv = e['canvas']
    real_draw = cv.draw

    def draw():
        if not (cv.defer_hidden and cv.hidden_in_shown_window()):
            draws.append(1)
        return real_draw()
    monkeypatch.setattr(cv, 'draw', draw)
    return builds, draws


def _elements(window, qapp, tmp_path, monkeypatch):
    """The seven-element scan, the Fit check on show and drawn, its play not stepped, and no live fits handed over
    (whether a batch comes before the fits end depends on the machine's speed; the first can be drawn whole, and the
    count would depend on it: the live fits' drawing is test_gui_mca_check_blit's)."""
    w = tfw._open_elements(window, qapp, tmp_path)
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 1e9)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    qapp.processEvents()
    e['canvas'].draw()
    w.mcaCheckTimer.timeout.disconnect()          # no play steps: the page's own redraws are counted
    return w, e


def _passes_first(w, qapp, monkeypatch, n=3):
    """Each wait for a worker handles the window's events ``n`` times before it waits, as the waitForTask loop does
    while a job runs (the window counted as waiting meanwhile): the redraws asked for just before it are made in it
    however fast the job ends, so that the count does not depend on the machine's speed."""
    real = w.waitForTask

    def wait(task, *a, **k):
        w.waitingForTask = getattr(w, 'waitingForTask', 0) + 1
        try:
            for _ in range(n):
                qapp.processEvents()
        finally:
            w.waitingForTask -= 1
        return real(task, *a, **k)
    monkeypatch.setattr(w, 'waitForTask', wait)


def test_a_run_builds_the_fit_check_fewer_times_and_ends_as_a_full_draw(window, qapp, tmp_path, recorder,
                                                                          monkeypatch):
    """The seven-element scan, the Fit check on show: Fit lines, its per-element stage and the partner's arrival
    build the page's state and layout 4 times (the live start, the result, the elements, the partner), against 7 on
    main; the canvas is drawn whole no more often; once settled, its picture is that of a full draw forced then. The
    live start's redraw is made in the sum's wait only if that wait lasts a few passes; each wait is given them first
    (``_passes_first``), so that the count is the same on a fast machine and a slow one."""
    w, e = _elements(window, qapp, tmp_path, monkeypatch)
    _passes_first(w, qapp, monkeypatch)
    builds, draws = _counting(w, monkeypatch, e)
    w.mcaFitLines()
    assert w.mcaElementsData is not None
    assert _pump(w, qapp)
    assert e['state'].get('partner') is not None and not e['dirty']
    assert len(builds) < BASELINE_BUILDS and len(builds) == 4, builds
    assert len(draws) <= BASELINE_DRAWS, draws
    cv = e['canvas']
    if cv._draw_pending:
        cv.draw()
    settled = np.asarray(cv.buffer_rgba()).copy()
    forced = _drawn_again(cv)                     # a full draw forced now, every artist as it is
    assert settled.shape == forced.shape
    assert np.array_equal(settled, forced), '%d pixels differ' % int((settled != forced).any(axis=2).sum())
    assert _layout_moves(cv) < LAID_OUT_PX        # and laid out: the engine run again moves no panel
    assert recorder.exceptions == []


LAID_OUT_PX = 4      # the engine's own creep on a settled page, 1.57 px at worst seen
STALE_PX = 10        # a text change drawn without the layout run again, 16 px and up


def _layout_moves(cv):
    """How far (device pixels, the largest of any axes' edges) one more run of the figure's layout engine moves the
    panels. A Fit check drawn whole after its last change of size or text moves by about 0.01 px at most canvas
    heights; on the short canvas of the landscape window's least height (332 px) the engine is not a fixed point and
    creeps by 1.57, then 0.90, then 0.51 px on successive runs (``LAID_OUT_PX`` allows for that). One whose panels
    were drawn without the layout run again after a change of its text (a part redraw where a whole one was due) moves
    by 16 px or more (``STALE_PX``). ``_drawn_again`` holds the engine, so it cannot see that by itself."""
    fig = cv.figure
    w, h = fig.bbox.width, fig.bbox.height
    before = [ax.get_position().bounds for ax in fig.axes]
    fig.get_layout_engine().execute(fig)
    after = [ax.get_position().bounds for ax in fig.axes]
    assert len(before) == len(after) and before
    return max(max(abs(a - b) * s for a, b, s in zip(p, q, (w, h, w, h))) for p, q in zip(before, after))


def test_the_full_draw_comparison_sees_a_picture_left_stale(window, qapp, tmp_path, recorder, monkeypatch):
    """The comparisons above catch what they are for: a Fit check whose artists changed after its last drawing (a
    redraw lost) differs from ``_drawn_again``; one drawn after a change of its text without its layout run again (a
    part redraw where a whole one was due) passes that comparison but moves when the engine runs (``_layout_moves``).
    The window is given a height of its own: on a short canvas the engine gives up on a longer label (axes collapsed
    to zero) and moves nothing, whatever the screen."""
    w, e = _elements(window, qapp, tmp_path, monkeypatch)
    w.resize(w.width(), 1000)
    for _ in range(5):
        qapp.processEvents()
    _passes_first(w, qapp, monkeypatch)
    w.mcaFitLines()
    assert _pump(w, qapp)
    cv = e['canvas']
    if cv._draw_pending:
        cv.draw()
    settled = np.asarray(cv.buffer_rgba()).copy()
    assert _layout_moves(cv) < LAID_OUT_PX                           # laid out as it is
    e['axes']['b'].set_title('changed since it was drawn')          # as a lost redraw would leave it
    assert (settled != _drawn_again(cv)).any(axis=2).sum() > 100
    e['axes']['b'].set_ylabel('a much longer label than it had', fontsize=24)   # drawn without the layout run
    settled = _drawn_again(cv)
    assert np.array_equal(settled, _drawn_again(cv))                # the held comparison cannot see it
    assert _layout_moves(cv) > STALE_PX                             # the layout check does
    assert recorder.exceptions == []


def _ran(w, monkeypatch):
    """Every redraw mcaCheckLater is given, numbered in order; returns (scheduled, made): made lists the numbers of
    those whose function ran."""
    scheduled, made = [], []
    real = w.mcaCheckLater

    def later(fn):
        k = len(scheduled)
        scheduled.append(k)
        return real(lambda: (made.append(k), fn())[1])
    monkeypatch.setattr(w, 'mcaCheckLater', later)
    return scheduled, made


@pytest.fixture
def xf(window, qapp, tmp_path):
    """The plain synthetic XFNTR series (no per-element stage), the Fit check on show, fitted once and settled."""
    w = tfc._open(window, qapp, tmp_path)
    w.mcaSubTabs.setCurrentWidget(w.mcaCheckPages[0]['page'])
    w.mcaFitLinesPushButton.click()
    w.mcaCheckSettle()
    assert w.mcaPartnerWait()
    w.mcaCheckTimer.stop()
    return w


def test_the_live_start_redraw_is_dropped_when_the_run_is_stopped(xf, qapp, recorder, monkeypatch):
    w = xf
    e = w.mcaCheckPages[0]
    scheduled, made = _ran(w, monkeypatch)
    w.mcaLiveStart(list(w.mcaFitsCurrent()['nums']))
    assert scheduled == [0] and w.mcaCheckLaterCalls
    w.mcaLiveEnd(redraw=True)                     # stopped before the window's next passes
    assert w.mcaCheckLaterCalls == []
    _pump(w, qapp)
    assert made == [] and not e['state'].get('live')         # never drawn as live after the stop
    assert recorder.exceptions == []


def test_the_results_redraw_is_dropped_when_a_new_run_starts(xf, qapp, recorder, monkeypatch):
    """Fit lines again: its result's redraw and play are still to come when a new run's live start comes; they are
    never made, the new run's redraw is."""
    w = xf
    e = w.mcaCheckPages[0]
    scheduled, made = _ran(w, monkeypatch)
    w.mcaFitLinesPushButton.click()
    first = [k for k in scheduled if k not in made]     # still to come (the live start's may have run in the wait)
    assert first and w.mcaCheckLaterCalls
    w.mcaLiveStart(list(w.mcaFitsCurrent()['nums']))          # a new run starts before the window's next passes
    assert len(w.mcaCheckLaterCalls) == 1
    _pump(w, qapp)
    assert not set(made) & set(first), (made, first)
    assert e['state'].get('live') and not w.mcaCheckTimer.isActive()   # the new run's redraw; no play of the old
    w.mcaLiveEnd(redraw=True)
    assert recorder.exceptions == []


def test_the_results_redraw_is_dropped_when_its_rows_are_replaced(xf, qapp, recorder, monkeypatch):
    """The rows replaced before the result's redraw comes (another Sum All, a merge): it is not made, and the play is
    not started on the other rows."""
    w = xf
    e = w.mcaCheckPages[0]
    w.mcaFitLinesPushButton.click()
    assert w.mcaCheckLaterCalls and e['dirty']
    w.mcaIntData = [list(r) for r in w.mcaIntData]            # other rows (a new object), as a merge leaves them
    builds, _draws = _counting(w, monkeypatch, e)
    _pump(w, qapp)
    assert builds == [] and e['dirty'] and not w.mcaCheckTimer.isActive()
    assert recorder.exceptions == []


def test_a_pick_by_hand_before_the_results_redraw_is_kept(xf, qapp, recorder):
    """A spectrum picked by hand after Fit lines and before its redraw comes: the redraw is made and the play, which
    the pick would have stopped, is not started."""
    w = xf
    e = w.mcaCheckPages[0]
    w.mcaFitLinesPushButton.click()
    assert w.mcaCheckLaterCalls
    e['pick'].setValue(4)                         # by hand: spectrum 4
    _pump(w, qapp)
    assert w.mcaCheckPicked == 3 and e['pick'].value() == 4 and not w.mcaCheckTimer.isActive()
    assert not e['dirty'] and '(b) spectrum 4 of' in e['axes']['b'].get_title()
    assert recorder.exceptions == []


def test_the_redraws_are_dropped_when_the_window_closes(xf, qapp, recorder, monkeypatch):
    from conftest import free_windows
    w = xf
    scheduled, made = _ran(w, monkeypatch)
    w.mcaFitLinesPushButton.click()
    assert scheduled and w.mcaCheckLaterCalls
    before = list(made)                 # made already (the live start's may have run in the click's wait)
    w.close()
    assert w.mcaCheckLaterCalls == []
    raised = free_windows(qapp)
    for _ in range(5):
        qapp.processEvents()
    assert made == before and raised == [] and recorder.exceptions == []


def test_the_first_play_step_waits_its_gap_after_a_full_draw(xf, qapp, recorder):
    """The play's tick right after the page's full draw (Fit lines' result, drawn in the pass before) arms the step
    again for the rest of MCA_CHECK_GAP_MS; the tick after that steps."""
    w = xf
    e = w.mcaCheckPages[0]
    e['play'].click()
    assert w.mcaCheckPicked == 0 and w.mcaCheckTimer.isActive()
    e['canvas'].draw()
    w.mcaCheckTick()
    assert w.mcaCheckPicked == 0 and w.mcaCheckTimer.isActive()
    assert 0 < w.mcaCheckTimer.interval() <= w.MCA_CHECK_GAP_MS
    _pause(w.MCA_CHECK_GAP_MS / 1000.0 + 0.02)
    w.mcaCheckTick()
    assert w.mcaCheckPicked == 1
    w.mcaCheckTimer.stop()
    assert recorder.exceptions == []


def test_the_play_timer_is_wired_to_the_tick(xf, qapp, recorder):
    """The play timer's timeout goes to mcaCheckTick, not straight to mcaCheckStep: fired right after a full draw, it
    arms the step again and takes none."""
    w = xf
    e = w.mcaCheckPages[0]
    e['play'].click()
    assert w.mcaCheckPicked == 0
    e['canvas'].draw()
    w.mcaCheckTimer.timeout.emit()
    assert w.mcaCheckPicked == 0 and w.mcaCheckTimer.isActive()
    assert 0 < w.mcaCheckTimer.interval() <= w.MCA_CHECK_GAP_MS
    w.mcaCheckTimer.stop()
    assert recorder.exceptions == []


def test_the_wait_handles_the_events_between_a_drawing_and_the_next_live_fits(window, qapp, monkeypatch):
    """A slow drawing posted while the live fits are handed over (as draw_idle posts the Fit check's) runs in the
    wait's next pass; the next batch is handed over only after the window's events have run again (a timer of the
    window fires between the two)."""
    from PyQt5.QtCore import QTimer
    w = window
    monkeypatch.setattr(w, 'PARTIAL_EVERY_S', 0.0)
    spans, calls, beats = [], [], []

    def job(progress):
        for k in range(4):
            _pause(0.08)
            progress.emit(k)
        _pause(0.08)
        return 'done'

    def slow():
        s = time.perf_counter()
        _pause(0.15)
        spans.append((s, time.perf_counter()))

    def on_partial(items):
        calls.append(time.perf_counter())
        QTimer.singleShot(0, slow)
    beat = QTimer()
    beat.setInterval(10)
    beat.timeout.connect(lambda: beats.append(time.perf_counter()))
    beat.start()
    try:
        assert w.runInBackground('Steps', job, on_partial=on_partial) == 'done'
    finally:
        beat.stop()
    checked = 0
    for s0, s1 in spans:
        later = [c for c in calls if c >= s1]
        if later:
            assert any(s1 <= b <= later[0] for b in beats), (s1, later[0])
            checked += 1
    assert checked >= 1


def test_a_failure_while_the_result_is_taken_still_redraws_the_fit_check(xf, qapp, recorder, monkeypatch):
    """Something in the held block raising as the sum's result is taken (the fit curves here): the hold is released,
    and the Fit check is still redrawn, in a later pass and not played, as the result list's own call redrew it
    before the hold."""
    w = xf
    e = w.mcaCheckPages[0]

    def broken(*a, **k):
        raise RuntimeError('a bug in the fit curves')
    monkeypatch.setattr(w, 'mcaFitCurvesOf', broken)
    with pytest.raises(RuntimeError, match='fit curves'):
        w.mcaFitLines()
    assert w.mcaCheckHeld == 0 and w.mcaCheckLaterCalls and e['dirty']
    _pump(w, qapp)
    assert not e['dirty'] and not e['state'].get('live') and not w.mcaCheckTimer.isActive()


def test_a_failure_while_the_elements_are_taken_still_redraws_the_fit_check(window, qapp, tmp_path, recorder,
                                                                            monkeypatch):
    """The seven-element scan: the result list raising once it has taken the elements' result (the Fit check marked
    to be redrawn, under the hold). The hold is released and the Fit check is redrawn in that turn, as the elements'
    stage redraws it."""
    w, e = _elements(window, qapp, tmp_path, monkeypatch)
    real = w.updateMcaInt

    def update():
        out = real()
        if getattr(w, 'mcaElementsData', None) is not None:
            assert e['dirty']
            raise RuntimeError('a bug in the result list')
        return out
    monkeypatch.setattr(w, 'updateMcaInt', update)
    with pytest.raises(RuntimeError, match='result list'):
        w.mcaFitLines()
    assert w.mcaCheckHeld == 0 and not e['dirty'] and not e['state'].get('live')


def test_a_recommended_run_drops_the_last_runs_redraw_too(xf, qapp, recorder, monkeypatch):
    """A run with the recommended fit (drawn live since #743 (d), as the reader's fit): the last run's result redraw
    and play, still to come, are dropped as it takes the Fit check over; the page is redrawn by the new run instead."""
    w = xf
    e = w.mcaCheckPages[0]
    scheduled, made = _ran(w, monkeypatch)
    w.mcaFitLinesPushButton.click()
    first = [k for k in scheduled if k not in made]           # still to come after the first run
    assert first
    w.prefs['mca_fit_recommended'] = True
    w.mcaFitLines()                                           # before the window's next passes
    assert w.mcaLive is None
    _pump(w, qapp)
    assert not set(made) & set(first), (made, first)
    assert not e['dirty'] and not e['state'].get('live')
    assert recorder.exceptions == []
