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
    w.mcaPartnerWait()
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
