"""views.gid_result (#465 plan 2): the GID patched result in the owner's layout A, on its own, with a synthetic map
and profiles: the profiles registered to the map in pixels and limits at several sizes (small ones too, where the
map's axes are widened for the profiles' labels), the zoom kept for a map of the same extent, and the saved figure.
The same checks on the real NX school map in the window: tests/test_gui_gid_background.py."""
import matplotlib
import numpy as np
import pytest
from PyQt5 import QtWidgets

from test_gui_gid_background import _clear, _registered
from views import gid_result

pytestmark = pytest.mark.gui

EXTENT = (1.18, 1.37, -0.04, 1.22)


def _data(seed=0):
    rng = np.random.default_rng(seed)
    data = rng.uniform(5.0, 80.0, (120, 300))
    x = np.linspace(EXTENT[0], EXTENT[1], 60)
    y = np.linspace(EXTENT[2], EXTENT[3], 90)
    h = np.column_stack([x, rng.uniform(8e3, 2e4, x.size), np.full(x.size, 300.0)])
    v = np.column_stack([y, rng.uniform(5.0, 1500.0, y.size), np.full(y.size, 20.0)])
    vc = {i: np.column_stack([x, rng.uniform(1e3, 5e3, x.size), np.full(x.size, 100.0)]) for i in range(4)}
    return data, h, v, vc


@pytest.fixture
def view(qapp):
    # matplotlib's font size as a fresh session has it: a window made earlier in the same worker sets it from the
    # tab font (mplwidget.match_plot_fonts: about 14 pt at 175 % display scaling), and it is global
    with matplotlib.rc_context({'font.size': 10.0}):
        yield from _view(qapp)


def _view(qapp):
    host = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(host)
    lay.setContentsMargins(0, 0, 0, 0)
    V = gid_result.GidResultView(host)
    lay.addWidget(V)
    host.resize(1100, 640)
    host.show()
    qapp.processEvents()
    yield V
    host.close()
    host.deleteLater()
    qapp.processEvents()


def _show(V, log=True, seed=0):
    data, h, v, vc = _data(seed)
    P = V.panel
    P.set_scale(log, 5.0, 80.0, 'viridis', 'I (a.u.)', redraw=False)
    P.set_labels('Q<sub>xy</sub>', 'Q<sub>z</sub>')
    P.set_title('synthetic  S# 1, 2')
    kept = V.set_map(data, EXTENT)
    V.set_profiles(h, v, vc, log, gid_result.labels_for('Q'))
    return kept


@pytest.mark.parametrize('pt', [10.0, 14.0])        # matplotlib's default; the tab font's at 175 % scaling
@pytest.mark.parametrize('size', [(1100, 640), (760, 430), (1500, 900)])
@pytest.mark.parametrize('log', [True, False])
def test_the_profiles_are_registered_to_the_map_at_any_size(view, qapp, recorder, size, log, pt):
    with matplotlib.rc_context({'font.size': pt}):
        V = view
        _show(V, log)
        V.window().resize(*size)
        _registered(V, qapp)
        _clear(V)
        x0, x1, y0, y1 = EXTENT
        V.panel.user_zoom(((x0 + 0.1 * (x1 - x0), x0 + 0.4 * (x1 - x0)),
                           (y0 + 0.5 * (y1 - y0), y0 + 0.9 * (y1 - y0))))
        _registered(V, qapp)
        _clear(V)
    assert recorder.exceptions == []


def _room_as_needed(V):
    """Each side of the map's axes widened exactly when the profile's labels beside it need it: the axis at the
    size kept in V._room when one is kept, else at pyqtgraph's own size for it (within 1 px)."""
    for side in ('bottom', 'left'):
        axis = V.panel.axis(0, side)
        size = axis.size().height() if side == 'bottom' else axis.size().width()
        want = V._room[side] if V._room[side] is not None else gid_result._natural_size(axis, side)
        assert size == pytest.approx(want, abs=1), (side, size, V._room)


def test_the_maps_axes_make_room_for_the_profiles_labels(view, qapp, recorder):
    """Labels of the profile beside the map that reach below it, and of the profile below that reach left of it,
    widen the map's axis there, so they are not cut off; back to what they need when they shrink (here large
    labels, as the plot options can make them).

    Where the map's own axes carry drawn tick labels (CI's Linux, a screen), the profiles' labels may need room at
    the default sizes too, and that is right: this test asserted no room at the defaults until 2026-12-08, which
    held only offscreen on Windows, where pyqtgraph draws no text. It now asserts what must hold at any size of
    text: no label cut off, the axes widened exactly as kept, more room for larger labels, and the room the
    defaults needed again once the labels are back to their size."""
    V = view
    _show(V)
    _registered(V, qapp)
    _clear(V)
    _room_as_needed(V)
    before = dict(V._room)
    sizes = (V.panel.axis(0, 'bottom').size().height(), V.panel.axis(0, 'left').size().width())
    size = (V.qz.ax.xaxis.label.get_fontsize(), V.qxy.ax.yaxis.label.get_fontsize())
    V.qz.ax.xaxis.label.set_fontsize(20)                # still narrower than its canvas
    V.qxy.ax.yaxis.label.set_fontsize(30)
    V.register()
    _registered(V, qapp)
    _clear(V)
    _room_as_needed(V)
    assert V._room['bottom'] is not None and V._room['left'] is not None
    assert V.panel.axis(0, 'bottom').size().height() > sizes[0]        # more room than the defaults needed
    assert V.panel.axis(0, 'left').size().width() > sizes[1]
    V.qz.ax.xaxis.label.set_fontsize(size[0])
    V.qxy.ax.yaxis.label.set_fontsize(size[1])
    V.register()
    _registered(V, qapp)
    _clear(V)
    _room_as_needed(V)
    for side in ('bottom', 'left'):                     # back to the defaults' need (None: the axis's own size)
        if before[side] is None:
            assert V._room[side] is None, V._room
        else:
            assert V._room[side] == pytest.approx(before[side], abs=1), (V._room, before)
    back = (V.panel.axis(0, 'bottom').size().height(), V.panel.axis(0, 'left').size().width())
    assert back == pytest.approx(sizes, abs=1)
    assert recorder.exceptions == []


def test_a_map_of_the_same_extent_keeps_the_zoom_another_is_shown_whole(view, qapp, recorder):
    V = view
    assert _show(V) is False                                           # the first map: shown whole
    x0, x1, y0, y1 = EXTENT
    box = ((x0 + 0.2 * (x1 - x0), x0 + 0.3 * (x1 - x0)), (y0 + 0.2 * (y1 - y0), y0 + 0.3 * (y1 - y0)))
    V.panel.user_zoom(box)
    assert _show(V, seed=1) is True                                    # new values, the same extent
    assert np.ravel(V.panel.view_range(0)) == pytest.approx(np.ravel(box))
    _registered(V, qapp)
    data, h, v, vc = _data(2)
    assert V.set_map(data, (0.0, 2.0, 0.0, 1.0)) is False
    assert np.ravel(V.panel.view_range(0)) == pytest.approx([0.0, 2.0, 0.0, 1.0])
    assert recorder.exceptions == []


def test_the_saved_figure_is_laid_out_as_before_at_the_maps_zoom(view, qapp, recorder, tmp_path):
    V = view
    _show(V)
    V.set_interpolation('nearest', 'bicubic')
    x0, x1, y0, y1 = EXTENT
    V.panel.user_zoom(((x0 + 0.1 * (x1 - x0), x0 + 0.6 * (x1 - x0)), (y0, y0 + 0.5 * (y1 - y0))))
    fig = gid_result.figure_for(V.state())
    assert len(fig.axes) == 5
    ax = [a for a in fig.axes if a.images][0]
    assert ax.images[0].get_interpolation() == 'bicubic'               # the saved figures' resampling
    (vx0, vx1), (vy0, vy1) = V.panel.view_range(0)
    assert ax.get_xlim() == pytest.approx((vx0, vx1)) and ax.get_ylim() == pytest.approx((vy0, vy1))
    gs = ax.get_subplotspec().get_gridspec()
    assert list(gs.get_width_ratios()) == [5.2, 0.14, 1.7] and list(gs.get_height_ratios()) == [2.7, 1.0]
    lines = [a for a in fig.axes if a.lines]
    assert len(lines) == 3 and all(not a.get_title() for a in lines)
    assert any(a.get_shared_x_axes().joined(ax, a) for a in lines) and any(a.get_shared_y_axes().joined(ax, a)
                                                                           for a in lines)
    gid_result.save_image(V.state(), str(tmp_path / 'g.png'), dpi=40)
    assert (tmp_path / 'g.png').stat().st_size > 1000
    assert recorder.exceptions == []
