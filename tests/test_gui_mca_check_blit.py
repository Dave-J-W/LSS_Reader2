"""#743, the second step against the window freezing while Fit lines runs: the Fit check's play steps, and now the
live fits drawn as they come, are blitted. On the first step after a full draw, the area of panel (b) and its pulls
is painted with the figure's colour and that picture kept as a background; each later step restores it and draws
only (b) and the pulls over it (``MplCanvas.draw_part``), where the last full draw laid them out (as since #743's
first step). A step whose (b) would reach another panel's labels is drawn whole, as before.

The look is the same: after every step, the canvas's picture (``canvas.buffer_rgba()``) equals, to the pixel, the
same page drawn whole where its panels are (the layout engine left out), into a renderer of its own so that the
canvas and its background are untouched: each play step to the end, on the synthetic XFNTR series (9 spectra) and
on the synthetic seven-element scan; after blitting, the 1/2/4 panel switch, a resize and a pick by hand; and the
live fits. Synthetic data only."""
import numpy as np
import pytest
from matplotlib.backends.backend_agg import RendererAgg

import synth
import test_fitlines_window as tfw
import test_gui_mca_fit_check as tfc

pytestmark = pytest.mark.gui

SIZE = (1400, 1000)          # px, the window: canvases of a usable size (the window fixture's is the minimum)


def _open(w, qapp, tmp_path, case):
    w.resize(*SIZE)
    qapp.processEvents()
    if case == 'xf':
        return tfc._open(w, qapp, tmp_path)
    w = tfw._open_elements(w, qapp, tmp_path)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    return w


def _fitted(w, qapp, case):
    """Fit lines run, its partner areas taken, the Fit check on show and drawn; the play stepped by hand."""
    e = w.mcaCheckPages[0]
    w.mcaSubTabs.setCurrentWidget(e['page'])
    w.mcaCheckTimer.timeout.disconnect()                # stepped by hand (a timer races)
    if case == 'xf':
        w.mcaFitLinesPushButton.click()
    else:
        w.mcaFitLines()
    qapp.processEvents()
    assert w.mcaPartnerWait()
    qapp.processEvents()
    e['canvas'].draw()
    return e


def _whole(cv):
    """The page drawn whole where its panels are now (its layout engine left out, as a step leaves the layout), into
    a renderer of its own: the canvas, its picture and its part redraw's background untouched."""
    fig = cv.figure
    w, h = cv.get_width_height(physical=True)
    r = RendererAgg(w, h, fig.dpi)
    engine = fig.get_layout_engine()
    engine.execute = lambda *_: None
    try:
        fig.draw(r)
    finally:
        del engine.execute
    return np.asarray(r.buffer_rgba()).copy()


def _as_whole(qapp, e, what):
    """The canvas's picture, once its waiting draw is made as the event loop makes it, equals the page drawn whole."""
    qapp.processEvents()
    cv = e['canvas']
    if cv._draw_pending or getattr(cv, '_lss_draw_waiting', False):
        cv.draw()
    a, b = np.asarray(cv.buffer_rgba()).copy(), _whole(cv)
    assert a.shape == b.shape, what
    assert np.array_equal(a, b), '%s: %d pixels differ' % (what, int((a != b).any(axis=2).sum()))


def _wholes(cv):
    """The full draws draw_part makes (its ``_draw_whole``), counted."""
    n = []
    real = cv._draw_whole
    cv._draw_whole = lambda: (n.append(1), real())[1]
    return n


@pytest.mark.parametrize('case', ['xf', 'elements'])
def test_blitted_play_steps_look_as_whole_draws(window, qapp, tmp_path, recorder, case):
    """Each step of the play, to its end, blitted: the picture of the page drawn whole; on the XFNTR series nearly
    every step is blitted."""
    w = _open(window, qapp, tmp_path, case)
    e = _fitted(w, qapp, case)
    wholes = _wholes(e['canvas'])
    _as_whole(qapp, e, 'before the play')
    n = len(e['state']['fits'])
    for k in range(1, n):
        w.mcaCheckStep()
        _as_whole(qapp, e, 'step to spectrum %d' % (k + 1))
    assert w.mcaCheckPicked == n - 1 and not w.mcaCheckTimer.isActive()         # the end of the play
    if case == 'xf':
        assert len(wholes) <= 2, wholes                 # of 8 steps; the others blitted
    assert recorder.exceptions == []


def test_after_blitting_the_panel_switch_a_resize_and_a_pick_look_as_whole_draws(window, qapp, tmp_path, recorder):
    """Blitted steps, then the 1/2/4 panel switch and a resize (the background made anew at the new size), each
    followed by steps, and a pick by hand: the pictures of the page drawn whole."""
    w = _open(window, qapp, tmp_path, 'xf')
    e = _fitted(w, qapp, 'xf')
    cv = e['canvas']

    def step(what):
        w.mcaCheckStep()
        _as_whole(qapp, e, what)
    step('step 1')
    step('step 2')
    size = cv.get_width_height()
    e['panels'].set_panels(2)
    _as_whole(qapp, e, 'two panels')
    assert e['panels'].panels() == 2 and cv.get_width_height() != size
    step('a step with two panels')
    e['panels'].set_panels(4)
    _as_whole(qapp, e, 'four panels')
    step('a step with four panels')
    e['panels'].set_panels(1)
    _as_whole(qapp, e, 'one panel')
    step('a step with one panel')
    w.resize(SIZE[0] + 300, SIZE[1] + 150)
    _as_whole(qapp, e, 'resized')
    step('a step after the resize')
    step('the next step')
    e['pick'].setValue(2)                               # a pick by hand: the play stops, the page is drawn whole
    assert not w.mcaCheckTimer.isActive() and cv._draw_pending
    _as_whole(qapp, e, 'a pick by hand')
    assert '(b) spectrum 2 of %d' % len(synth.XF_QZ) in e['axes']['b'].get_title()
    assert recorder.exceptions == []


def test_live_fits_are_blitted_and_look_as_whole_draws(window, qapp, tmp_path, recorder):
    """While Fit lines runs, each fit as it comes is drawn in (b) alone (the live fits take the play steps' part
    redraw; before, each was a full draw), with the picture of the page drawn whole."""
    w = _open(window, qapp, tmp_path, 'xf')
    _fitted(w, qapp, 'xf')
    xeray, each = w.mcaXeRayFits[0], w.mcaLineFits[1]
    w.mcaLiveStart(list(w.mcaFitsCurrent()['nums']))
    w.mcaCheckSettle()                                  # #743 step 3: the live start's redraw, made in a later pass
    e = w.mcaCheckPages[0]
    _as_whole(qapp, e, 'Fit lines started')
    wholes = _wholes(e['canvas'])
    for items in ([('xeray', 0, xeray[0])], [('xeray', 1, xeray[1]), ('xeray', 2, xeray[2])],
                  [('fit', 0, each[0])], [('fit', 1, each[1])], [('fit', 2, each[2])]):
        w.mcaLiveFits(items)
        assert not e['canvas']._draw_pending           # drawn at once, not left to an idle full draw
        _as_whole(qapp, e, 'live %s' % [i[:2] for i in items])
        assert 'fitting...' in e['axes']['b'].get_title()
    assert len(wholes) <= 2, wholes                     # the first fit's labels may need the whole page
    w.mcaLiveEnd(redraw=True)
    qapp.processEvents()
    assert recorder.exceptions == []


@pytest.mark.parametrize('ratio', [1.0, 1.25, 1.5, 2.0])
def test_the_repainted_rectangle_covers_the_area_at_any_display_scaling(ratio):
    """The rectangle a part redraw repaints (``MplCanvas.logical_rect``) covers its area whole, rounded outward, at
    100-200 % display scaling; matplotlib's own blit truncates each number and leaves a strip unpainted."""
    import math
    from matplotlib.transforms import Bbox
    from mplwidget import MplCanvas
    rng = np.random.default_rng(743)
    height = 900
    short = 0
    for _ in range(500):
        x0, y0 = rng.uniform(0, 1000, 2)
        box = Bbox.from_bounds(x0, y0, rng.uniform(1, 400), rng.uniform(1, 400))
        x, y, w, h = MplCanvas.logical_rect(box, ratio, height)
        assert all(isinstance(v, int) for v in (x, y, w, h))
        assert x * ratio <= box.x0 and (x + w) * ratio >= box.x1            # left and right
        assert (height - y) * ratio >= box.y1 and (height - y - h) * ratio <= box.y0     # top and bottom
        assert x + w - math.ceil(box.x1 / ratio) == 0 and w <= box.width / ratio + 2     # no wider than needed
        l, b, ww, hh = (int(v / ratio) for v in box.bounds)                 # matplotlib's FigureCanvasQT.blit
        short += (l + ww) * ratio < box.x1 or (b + hh) * ratio < box.y1
    if ratio != 1.0:
        assert short                                    # what the truncation missed, and this covers


def test_a_blitted_step_repaints_its_whole_area_at_150_percent(window, qapp, tmp_path, recorder, monkeypatch):
    """A step at a faked device pixel ratio of 1.5 (the canvas's conversion to logical pixels only; offscreen Qt has
    no scaled screen): the rectangle repainted covers, in physical pixels, where (b) and the pulls are now and where
    they were."""
    from matplotlib.transforms import Bbox
    w = _open(window, qapp, tmp_path, 'xf')
    e = _fitted(w, qapp, 'xf')
    cv = e['canvas']
    w.mcaCheckStep()                                    # the background made; the next steps blit
    painted = []
    monkeypatch.setattr(cv, 'repaint', lambda *a: painted.append(a))
    monkeypatch.setattr(cv, '_device_pixel_ratio', 1.5)
    checked = 0
    for _ in range(len(e['state']['fits']) - 2):
        before = (cv._lss_blit or {}).get('last')
        n = len(painted)
        w.mcaCheckStep()
        now = (cv._lss_blit or {}).get('last')
        if before is None or now is None or len(painted) != n + 1:
            continue                                    # a step drawn whole (its (b) reached another panel)
        x, y, ww, hh = painted[-1]
        height = cv.rect().height()
        area = Bbox.union([before, now])
        assert x * 1.5 <= area.x0 and (x + ww) * 1.5 >= area.x1
        assert (height - y) * 1.5 >= area.y1 and (height - y - hh) * 1.5 <= area.y0
        checked += 1
    assert checked >= 3, checked
    assert recorder.exceptions == []


def test_a_part_redraw_that_would_reach_another_panels_labels_is_drawn_whole(qapp, recorder):
    """The fall-back a narrow window meets: a step whose (b) keeps its labels is blitted; one whose tick labels widen
    into (a)'s box is drawn whole, never blitted over (a)."""
    import mplwidget
    w = mplwidget.MplWidget()
    w.resize(500, 300)
    cv = w.canvas
    fig = cv.figure
    fig.clear()
    a = fig.add_axes([0.08, 0.15, 0.3, 0.75])
    b = fig.add_axes([0.55, 0.15, 0.4, 0.75])          # about 85 px clear of (a): room for short labels only
    a.plot([0, 1], [0, 1])
    b.plot([0, 1], [0, 1])
    cv.draw()
    wholes = _wholes(cv)

    def step(labels):
        cv.note_part([b])
        b.cla()
        b.plot([0, 1], [0, 1])
        b.set_yticks([0, 1])
        b.set_yticklabels(labels)
        cv.draw_part([b])
    step(['0', '1'])
    assert wholes == []                                 # blitted
    step(['a label long enough to reach (a)', '1'])
    assert wholes == [1]                                # drawn whole
    w.deleteLater()
    assert recorder.exceptions == []



def test_a_part_redraw_beside_another_panels_empty_corner_is_blitted(qapp, recorder):
    """Each panel's pieces count, not the one rectangle round each: (a)'s wide title at the top and (b)'s long tick
    labels low down share a rectangle's corner but no pixel, so the step is blitted, and (a)'s title is kept."""
    import mplwidget
    w = mplwidget.MplWidget()
    w.resize(500, 300)
    cv = w.canvas
    fig = cv.figure
    fig.clear()
    a = fig.add_axes([0.08, 0.15, 0.3, 0.7])
    a.set_title('a title wide enough to reach over beside (b)')
    b = fig.add_axes([0.55, 0.15, 0.4, 0.3])           # low down: its labels well under (a)'s title
    a.plot([0, 1], [0, 1])
    b.plot([0, 1], [0, 1])
    cv.draw()
    r = cv.get_renderer()
    title = a.title.get_window_extent(r)
    assert title.x1 > b.get_window_extent(r).x0 - 60      # the title reaches over beside (b)
    wholes = _wholes(cv)
    cv.note_part([b])
    b.cla()
    b.plot([0, 1], [0, 1])
    b.set_yticks([0, 1])
    b.set_yticklabels(['a long label', '1'])
    cv.draw_part([b])
    assert wholes == []                                 # blitted
    assert a.get_tightbbox(r).overlaps(b.get_tightbbox(r))   # though the two rectangles meet
    whole = np.asarray(cv.buffer_rgba()).copy()
    x0, y0, x1, y1 = (int(v) for v in title.extents)
    h = whole.shape[0]
    cv.draw()                                           # the title's pixels as a full drawing has them
    assert np.array_equal(whole[h - y1:h - y0, x0:x1], np.asarray(cv.buffer_rgba())[h - y1:h - y0, x0:x1])
    w.deleteLater()
    assert recorder.exceptions == []
