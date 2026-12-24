"""The line-cut range on a 2-D image (views.linecut; the owner, 2026-12-23, #679): a band dragged on the image and a
range typed beside it, kept in step both ways, in the image's axis units, clamped to the image; on matplotlib axes
(linear and log) and on the ImagePanel. Synthetic images only."""
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from views import linecut as L

pytestmark = pytest.mark.gui


def test_ranges_are_read_in_every_usual_spelling():
    for text in ('0.1 – 0.2', '0.1-0.2', '0.2 - 0.1', '0.1:0.2', '0.1, 0.2', '0.1 to 0.2', '0.1 0.2'):
        assert L.parse_range(text) == (0.1, 0.2), text
    assert L.parse_range('-1e-3 – 2e-3') == (-1e-3, 2e-3)
    assert L.parse_range('-0.5 -0.25') == (-0.5, -0.25)
    for bad in ('', '0.1', '0.1 – 0.1', 'a – b', '0.1 – 0.2 – 0.3', 'nan – 1'):
        assert L.parse_range(bad) is None, bad
    assert L.parse_range(L.format_range(0.0123456, 0.5)) == (0.012346, 0.5)


def test_the_range_is_ordered_clamped_and_sent_once_per_change(qapp):
    cut = L.CutRange('y')
    got = []
    cut.rangeChanged.connect(lambda lo, hi: got.append((lo, hi)))
    cut.set_bounds((0, 1))
    assert cut.set_range(0.8, 0.2) and cut.range == (0.2, 0.8)
    assert cut.set_range(0.2, 0.8) and got == [(0.2, 0.8)]                 # the same range: not sent again
    assert cut.set_range(-3, 0.5) and cut.range == (0.0, 0.5)
    assert not cut.set_range(2, 3) and cut.range == (0.0, 0.5)             # nothing inside: nothing changed
    cut.set_bounds((0.1, 0.3))                                              # a smaller image: the range follows
    assert cut.range == (0.1, 0.3) and got[-1] == (0.1, 0.3)
    cut.set_axis('x')
    assert cut.range is None and cut.bounds is None


def _canvas(log=False, ylim=None):
    fig = Figure(figsize=(5, 4), dpi=100)
    canvas = FigureCanvasQTAgg(fig)
    ax = fig.add_subplot(111)
    if log:                                        # a GID-like map: Qz on a log axis, as a QuadMesh
        x = np.linspace(1.1, 1.5, 41)
        y = np.geomspace(1e-3, 1e1, 31)
        ax.pcolormesh(x, y, np.random.default_rng(1).random((30, 40)), shading='flat')
        ax.set_yscale('log')
    else:
        ax.imshow(np.random.default_rng(2).random((20, 30)), extent=(0, 2, -1, 1), origin='lower', aspect='auto')
    if ylim:
        ax.set_ylim(*ylim)
    canvas.resize(500, 400)
    canvas.draw()
    return canvas, ax


def _drag(canvas, ax, x, y0, y1):
    """A left-button drag on the axes from (x, y0) to (x, y1), in data units."""
    def at(name, y, button=1):
        px, py = ax.transData.transform((x, y))
        ev = MouseEvent(name, canvas, px, py, button=button)
        canvas.callbacks.process(name, ev)
    at('button_press_event', y0)
    at('motion_notify_event', (y0 + y1) / 2)
    at('motion_notify_event', y1)
    at('button_release_event', y1)


def _close(a, b, rel=1e-3):
    return all(abs(u - v) <= rel * max(abs(u), abs(v), 1e-12) for u, v in zip(a, b))


@pytest.mark.parametrize('log', [False, True], ids=['linear', 'log'])
def test_dragging_and_typing_agree(qapp, log):
    canvas, ax = _canvas(log)
    lc = L.LineCut.for_axes(canvas, names=('Qxy', 'Qz'), units=('Å⁻¹', 'Å⁻¹'), axis='y', name='testCut')
    lc.attach(ax)
    assert canvas.lineCut is lc
    lo, hi = (1e-2, 1.0) if log else (-0.5, 0.5)
    _drag(canvas, ax, 1.3 if log else 1.0, lo, hi)
    assert lc.cut.range is not None and _close(lc.cut.range, (lo, hi), rel=0.05)
    assert _close(L.parse_range(lc.widget.edit.text()), lc.cut.range, rel=1e-4)     # the text follows the drag
    assert _close(lc.band.selector.extents, lc.cut.range)
    typed = (0.005, 0.05) if log else (0.2, 0.6)
    lc.widget.edit.setText('%g – %g' % typed)
    lc.widget.edit.editingFinished.emit()
    assert lc.cut.range == typed and _close(lc.band.selector.extents, typed)     # the band follows the text
    # in display pixels the band's edges sit where the typed values are (the log axis maps them, not the values)
    py = [ax.transData.transform((1.3 if log else 1.0, v))[1] for v in lc.band.selector.extents]
    want = [ax.transData.transform((1.3 if log else 1.0, v))[1] for v in typed]
    assert np.allclose(py, want)


@pytest.mark.parametrize('log', [False, True], ids=['linear', 'log'])
def test_the_band_is_clamped_to_the_image(qapp, log):
    canvas, ax = _canvas(log, ylim=(3e-4, 3e1) if log else (-2, 2))         # axes wider than the image
    lc = L.LineCut.for_axes(canvas, axis='y')
    lc.attach(ax)
    bounds = (1e-3, 1e1) if log else (-1.0, 1.0)
    assert _close(lc.cut.bounds, bounds)
    _drag(canvas, ax, 1.3 if log else 1.0, 5e-4 if log else -1.5, 1e-1 if log else 0.5)     # from outside it
    assert _close((lc.cut.range[0],), (bounds[0],)) and lc.cut.range[1] < bounds[1]
    assert _close(lc.band.selector.extents, lc.cut.range)
    lc.widget.edit.setText('-5 – 0.3' if not log else '1e-6 – 1e3')
    lc.widget.edit.editingFinished.emit()
    assert _close(lc.cut.range, (bounds[0], 0.3) if not log else bounds)
    assert _close(L.parse_range(lc.widget.edit.text()), lc.cut.range, rel=1e-4)
    before = lc.cut.range
    lc.widget.edit.setText('5 – 6' if not log else '100 – 200')                # all outside: refused, in red
    lc.widget.edit.editingFinished.emit()
    assert lc.cut.range == before and 'c62828' in lc.widget.edit.styleSheet()


def test_a_click_leaves_the_band_and_a_redraw_keeps_it(qapp):
    canvas, ax = _canvas()
    lc = L.LineCut.for_axes(canvas, axis='y')
    lc.attach(ax)
    lc.cut.set_range(-0.2, 0.4)
    _drag(canvas, ax, 1.0, 0.1, 0.1)                                         # a click, no span
    assert _close(lc.cut.range, (-0.2, 0.4), rel=1e-9)
    ax.clear()                                                               # the page draws again
    ax.imshow(np.ones((5, 5)), extent=(0, 2, 0, 1), origin='lower', aspect='auto')
    lc.attach(ax)
    assert lc.cut.range[0] == 0.0 and _close(lc.cut.range, (0.0, 0.4), rel=1e-9)        # clamped to the new image
    assert _close(lc.band.selector.extents, lc.cut.range)


def test_the_axis_can_be_switched(qapp):
    canvas, ax = _canvas()
    lc = L.LineCut.for_axes(canvas, axis='y')
    lc.attach(ax)
    lc.cut.set_range(-0.2, 0.4)
    lc.widget.axisCombo.setCurrentIndex(0)                                   # x
    assert lc.cut.axis == 'x' and lc.cut.range is None and lc.widget.edit.text() == ''
    assert lc.band.selector.direction == 'horizontal' and _close(lc.cut.bounds, (0, 2))
    lc.widget.edit.setText('0.5 – 1.5')
    lc.widget.edit.editingFinished.emit()
    assert lc.cut.range == (0.5, 1.5) and _close(lc.band.selector.extents, (0.5, 1.5))


@pytest.mark.parametrize('axis', ['x', 'y'])
def test_the_image_panel_band_and_the_text_agree(qapp, axis):
    from views.image import ImagePanel
    panel = ImagePanel()
    panel.resize(500, 400)
    panel.set_scale(False, 0, 1)
    panel.set_frame(0, np.random.default_rng(3).random((50, 100)), (0, 10, 0, 5))
    lc = L.LineCut.for_panel(panel, names=('x', 'y'), units=('px', 'px'), axis=axis, name='panelCut')
    lc.refresh()
    assert panel.lineCut is lc and lc.cut.bounds == ((0.0, 10.0) if axis == 'x' else (0.0, 5.0))
    lc.widget.edit.setText('2 – 4')
    lc.widget.edit.editingFinished.emit()
    assert panel.band() == (2.0, 4.0) and panel.band_axis() == axis
    tile = panel._tiles[0]
    shown, other = (tile.band_x, tile.band) if axis == 'x' else (tile.band, tile.band_x)
    assert shown.isVisible() and not other.isVisible()
    shown.setRegion((3, 12))                                                 # a drag past the image's edge
    shown.sigRegionChangeFinished.emit(shown)
    top = 10.0 if axis == 'x' else 5.0
    assert lc.cut.range == (3.0, top) and panel.band() == (3.0, top)
    assert L.parse_range(lc.widget.edit.text()) == (3.0, top)
    assert panel.state()['band_axis'] == axis
