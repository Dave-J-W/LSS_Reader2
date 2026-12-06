"""views.image.ImagePanel (#465), offscreen, on synthetic arrays."""
import time

import numpy as np
import pytest
from PyQt5 import QtCore, QtTest

import panelpix
from panelpix import mpl_colours
from lss_core import display

pytestmark = pytest.mark.gui


@pytest.fixture
def panel(qapp):
    from views.image import ImagePanel
    p = ImagePanel()
    p.resize(900, 500)
    p.show()
    qapp.processEvents()
    yield p
    p.close()
    p.deleteLater()
    qapp.processEvents()


def frame(rows=40, cols=90, seed=3):
    rng = np.random.default_rng(seed)
    return rng.lognormal(3.0, 1.5, (rows, cols))


def two_tiles(panel, qapp):
    """Two tiles of 20 x 10 (extent units) showing their whole frames, laid out."""
    panel.set_tiles(2)
    panel.set_scale(False, 0, 10)
    for k in range(2):
        panel.set_frame(k, np.ones((10, 20)), (0, 20, 0, 10))
    panel.fit_all()
    panelpix.settle(panel)


def reports(panel):
    """The view_changed reports, as they come: [(range, how)]."""
    got = []
    panel.view_changed.connect(lambda r, how: got.append((r, how)))
    return got


def outlast_the_wheel():
    """Handle events for longer than a wheel takes to settle (views.image.WHEEL_SETTLE_MS)."""
    from views.image import WHEEL_SETTLE_MS
    QtTest.QTest.qWait(WHEEL_SETTLE_MS + 100)


def test_an_empty_panel_one_tile_no_data(panel, recorder):
    s = panel.state()
    assert panel.tiles() == 1 and s['frames'][0]['data'] is None and s['interpolation'] == 'nearest'
    assert recorder.exceptions == []


def test_redraws_are_in_place_and_pyqtgraphs_own_controls_are_off(panel, recorder):
    panel.set_tiles(2)
    vb = panel.viewbox(0)
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    panel.set_tiles(2)
    assert panel.viewbox(0) is vb
    panel.set_tiles(3)
    assert panel.viewbox(0) is not vb
    for k in range(3):
        assert not panel.viewbox(k).menuEnabled() and panel._tiles[k].plot.buttonsHidden
    assert recorder.exceptions == []


def test_nothing_is_coloured_until_the_panel_is_painted(qapp, monkeypatch, recorder):
    import pyqtgraph as pg
    from views.image import ImagePanel
    seen, orig = [], pg.ImageItem.render
    monkeypatch.setattr(pg.ImageItem, 'render', lambda self, *a, **k: (seen.append(self), orig(self, *a, **k))[1])
    p = ImagePanel()
    p.resize(600, 400)
    p.set_scale(True, 1.0, 1000.0)
    p.set_frame(0, frame(), (0, 89, 0, 39))
    qapp.processEvents()
    assert [i for i in seen if i is p._tiles[0].image] == []        # hidden: nothing coloured
    p.show()
    for _ in range(3):
        qapp.processEvents()
    assert [i for i in seen if i is p._tiles[0].image] == [p._tiles[0].image]   # shown: coloured once
    p.close()
    p.deleteLater()
    assert recorder.exceptions == []


def test_tick_labels_on_the_outer_tiles_when_the_ranges_are_the_same(panel, recorder):
    panel.set_tiles(4)
    panel.set_scale(False, 0, 10)
    panel.set_labels('Pixel X', 'Pixel Y')
    for k in range(4):
        panel.set_frame(k, np.ones((10, 20)), (0, 20, 0, 10))
    panel.fit_all()
    shown = [(f['xlabel'], f['ylabel']) + tuple(f['ticklabels']) for f in panel.state()['frames']]
    assert shown == [('', 'Pixel Y', False, True), ('', '', False, False),
                     ('Pixel X', 'Pixel Y', True, True), ('Pixel X', '', True, False)]
    panel.set_frame(3, np.ones((10, 20)), (0, 40, 0, 10))          # one tile of another range: every tick label
    panel.fit_all()
    assert [tuple(f['ticklabels']) for f in panel.state()['frames']] == [(True, True)] * 4
    assert recorder.exceptions == []


@pytest.mark.parametrize('n', [4, 6])
def test_every_tile_gets_the_same_room_whatever_its_axes_show(panel, recorder, n):
    """The outer tiles show tick values and axis names, the inner ones not (#415), yet every tile's view is as
    tall as the others and, within a row, as wide: the rows and columns share the panel equally, as matplotlib's
    subplots did. Measured, as built before the fix: heights [356, 356, 180, 180] with 4 tiles on 1600 x 700."""
    panel.resize(1600, 700)
    panel.set_tiles(n)
    panel.set_scale(False, 0, 10)
    for k in range(n):
        panel.set_frame(k, np.ones((50, 20)), (0, 20, 0, 50))
    panel.set_labels('Pixel X', 'Pixel Y')
    panel.fit_all()
    panelpix.settle(panel)
    rects = [t.vb.sceneBoundingRect() for t in panel._tiles]
    h = [r.height() for r in rects]
    assert max(h) - min(h) <= 2 and min(h) > 150, h      # measured 2026-12-05: 277 px each (4 and 6 tiles)
    rows, cols = display.tile_grid(n)
    for row in range(rows):
        w = [r.width() for r in rects[row * cols:(row + 1) * cols]]
        assert max(w) - min(w) <= 2, (row, w)
    shown = [tuple(f['ticklabels']) for f in panel.state()['frames']]
    assert shown == [(k + cols >= n, k % cols == 0) for k in range(n)]      # still the outer tiles' only
    assert recorder.exceptions == []


@pytest.mark.parametrize('log', [True, False])
@pytest.mark.parametrize('cmap', ['viridis', 'jet', 'gray', 'magma'])
def test_the_colours_are_matplotlibs(panel, log, cmap, recorder):
    a = frame()
    a[0, :5] = [0.0, -3.0, np.nan, np.inf, -np.inf]
    vmin, vmax = (1.0, 2000.0) if log else (0.0, 300.0)
    panel.set_scale(log, vmin, vmax, cmap, 'counts / Monc')
    panel.set_frame(0, a, (0, 89, 0, 39), 'S# 1 pt 0')
    got = panel.colours(0)
    want = mpl_colours(a, log, vmin, vmax, cmap)
    assert got.shape == want.shape == (40, 90, 3)
    assert np.array_equal(got, want)            # measured 2026-12-05: 0 of 95k pixels apart, 8 scale/map cases
    assert (got[0, :5] == want[0, 0]).all()     # every bad pixel in the lowest colour, as before
    assert recorder.exceptions == []


def test_row_zero_is_at_the_bottom_and_the_screen_shows_the_colours(panel, recorder):
    a = np.full((20, 30), 1.0)
    a[:10, :15] = 1000.0                        # bottom left bright
    panel.set_scale(True, 1.0, 1000.0, 'viridis')
    panel.set_frame(0, a, (0, 30, 0, 20))
    panel.fit_all()
    c = panel.colours(0)
    assert tuple(c[2, 2]) == tuple(mpl_colours(np.array([[1000.0]]), True, 1.0, 1000.0)[0, 0])
    assert panelpix.grab_rgb(panel, 0, 5.5, 5.5) == tuple(int(v) for v in c[5, 5])
    assert panelpix.grab_rgb(panel, 0, 25.5, 15.5) == tuple(int(v) for v in c[15, 25])
    assert recorder.exceptions == []


def test_the_screen_shows_the_colours_at_flat_points_and_states_compare(panel, recorder):
    a = np.kron(frame(8, 12, seed=5), np.ones((5, 5)))           # 5 x 5 blocks of one value
    panel.set_scale(True, 1.0, 2000.0)
    panel.set_frame(0, a, (0, 60, 0, 40))
    panel.fit_all()
    pts = panelpix.flat_points(panel, 0)
    c = panel.colours(0)
    assert len(pts) == 3
    for x, y in pts:
        row, col = display.pixel_at((0, 60, 0, 40), a.shape, x, y)
        assert panelpix.grab_rgb(panel, 0, x, y) == tuple(int(v) for v in c[row, col])
    s = panel.state()
    assert panelpix.same(s, panel.state())
    panel.set_frame(0, a * 2, (0, 60, 0, 40))
    assert not panelpix.same(s, panel.state())
    assert recorder.exceptions == []


def test_the_extent_and_a_change_of_shape(panel, recorder):
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((20, 30)), (-1.0, 2.0, 5.0, 6.0))
    r = panel._tiles[0].image.mapRectToParent(panel._tiles[0].image.boundingRect())
    assert (r.left(), r.right(), r.top(), r.bottom()) == pytest.approx((-1.0, 2.0, 5.0, 6.0))
    panel.set_frame(0, np.ones((10, 15)), (-1.0, 2.0, 5.0, 6.0))      # a binned frame: the same extent
    r = panel._tiles[0].image.mapRectToParent(panel._tiles[0].image.boundingRect())
    assert (r.left(), r.right(), r.top(), r.bottom()) == pytest.approx((-1.0, 2.0, 5.0, 6.0))
    assert panel.state()['frames'][0]['extent'] == (-1.0, 2.0, 5.0, 6.0)
    assert recorder.exceptions == []


def test_the_levels_stay_fixed_from_step_to_step(panel, recorder):
    panel.set_scale(True, 1.0, 1000.0)
    a, b = frame(seed=1), frame(seed=2) * 10
    panel.set_frame(0, a, (0, 89, 0, 39))
    first = panel.colours(0)
    panel.set_frame(0, b, (0, 89, 0, 39))
    panel.set_frame(0, a, (0, 89, 0, 39))
    assert np.array_equal(panel.colours(0), first)
    assert panel._tiles[0].image.getLevels() == pytest.approx((0.0, 3.0))
    assert recorder.exceptions == []


def test_a_new_scale_recolours_the_frames_shown(panel, recorder):
    a = frame()
    panel.set_scale(True, 1.0, 1000.0)
    panel.set_frame(0, a, (0, 89, 0, 39))
    panel.set_scale(False, 0.0, 50.0, 'magma')
    assert np.array_equal(panel.colours(0), mpl_colours(a, False, 0.0, 50.0, 'magma'))
    assert recorder.exceptions == []


def test_the_colour_bar_shows_the_scale(panel, recorder):
    ramp = np.linspace(0.0, 1.0, 256)[None, :]                     # matplotlib's 256 colours of a map, in order
    panel.set_scale(True, 1.0, 1000.0, 'magma', 'counts / Monc')
    for n in (1, 2):                                               # and the bar made again with the tiles
        panel.set_tiles(n)
        bar = panel._bar
        assert bar.levels() == pytest.approx((0.0, 3.0)) and bar.axis.logMode is True
        assert bar.axis.labelText == 'counts / Monc'
        assert np.array_equal(panelpix.bar_colours(panel), mpl_colours(ramp, False, 0.0, 1.0, 'magma')[0])
    panel.set_scale(False, 0.0, 50.0, 'gray')
    bar = panel._bar
    assert bar.levels() == pytest.approx((0.0, 50.0)) and bar.axis.logMode is False and bar.axis.labelText == ''
    assert np.array_equal(panelpix.bar_colours(panel), mpl_colours(ramp, False, 0.0, 1.0, 'gray')[0])
    assert recorder.exceptions == []


def test_the_colours_of_a_tile_without_a_frame_are_refused(panel, recorder):
    panel.set_tiles(2)
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    assert panel.colours(0).shape == (10, 20, 3)
    with pytest.raises(ValueError, match='tile 1 has no frame'):
        panel.colours(1)
    assert recorder.exceptions == []


def test_a_scale_that_cannot_be_drawn_is_refused_and_changes_nothing(panel, recorder):
    panel.set_scale(True, 1.0, 100.0)
    for bad in ((True, 0.0, 10.0), (True, -1.0, 10.0), (False, 5.0, 5.0), (False, 6.0, 5.0), (False, 0.0, np.nan)):
        with pytest.raises(ValueError):
            panel.set_scale(*bad)
    assert panel.scale()['levels'] == (0.0, 2.0) and panel.scale()['log']
    assert recorder.exceptions == []


def test_the_readout_reads_the_tile_under_the_cursor(panel, qapp, recorder):
    """The old defect B1: every tile read the last tile's data."""
    panel.set_tiles(4)
    panel.set_scale(False, 0, 10)
    for k in range(4):
        panel.set_frame(k, np.full((10, 20), float(k)), (0, 20, 0, 10), 'tile %d' % k)
    panel.fit_all()
    qapp.processEvents()
    for k in range(4):
        assert panel.value_at(k, 3.5, 2.5) == float(k)
    assert panel.value_at(2, -1.0, 2.5) is None
    seen = []
    panel.cursor.connect(lambda k, x, y, v: seen.append((k, v)))
    vb = panel._tiles[3].vb
    panel._mouse(vb.mapViewToScene(QtCore.QPointF(3.5, 2.5)))
    assert seen == [(3, 3.0)]
    panelpix.mouse_move(panel, 1, 12.5, 7.5)                        # the mouse itself, through the scene
    assert seen == [(3, 3.0), (1, 1.0)]
    assert recorder.exceptions == []


def test_the_readout_is_cleared_once_when_the_cursor_leaves_the_tiles(panel, qapp, recorder):
    two_tiles(panel, qapp)
    panel.set_frame(1, np.full((10, 20), 2.0), (0, 20, 0, 10))
    seen = []
    panel.cursor.connect(lambda k, x, y, v: seen.append((k, v, bool(np.isnan(x) and np.isnan(y)))))
    panelpix.mouse_move(panel, 0, 5.5, 5.5)
    panelpix.move_at(panel, QtCore.QPoint(2, 2))                    # off every tile: the panel's top left corner
    panelpix.move_at(panel, QtCore.QPoint(3, 2))                    # still off: nothing more
    panelpix.mouse_move(panel, 1, 5.5, 5.5)
    panelpix.mouse_leave(panel)                                     # out of the panel
    panelpix.mouse_leave(panel)
    assert seen == [(0, 1.0, False), (-1, None, True), (1, 2.0, False), (-1, None, True)]
    assert recorder.exceptions == []


def test_tiles_layout_labels_and_titles(panel, recorder):
    panel.set_tiles(6)
    panel.set_labels('Pixel X', 'Pixel Y')
    for k in range(6):
        panel.set_frame(k, np.ones((10, 20)), (0, 20, 0, 10), 'S# 3 pt %d' % k)
    panel.set_title('scan.spec   S# 3')
    s = panel.state()
    assert s['tiles'] == 6 and s['title'] == 'scan.spec   S# 3'
    assert [f['title'] for f in s['frames']] == ['S# 3 pt %d' % k for k in range(6)]
    assert [f['xlabel'] for f in s['frames']] == ['', '', '', 'Pixel X', 'Pixel X', 'Pixel X']
    assert [f['ylabel'] for f in s['frames']] == ['Pixel Y', '', '', 'Pixel Y', '', '']
    panel.set_tiles(7)
    assert panel.tiles() == display.MAX_TILES
    assert recorder.exceptions == []


def test_a_zoom_by_the_user_shows_on_every_tile_and_is_reported(panel, qapp, recorder):
    two_tiles(panel, qapp)
    got = reports(panel)
    panel.user_zoom(((2, 6), (1, 4)), 'box')
    assert np.ravel(panel.view_range(1)) == pytest.approx([2, 6, 1, 4])
    assert got and got[-1][1] == "box" and np.ravel(got[-1][0]) == pytest.approx([2, 6, 1, 4])
    panel.fit_all()
    assert np.ravel(panel.view_range(0)) == pytest.approx([0, 20, 0, 10])
    assert recorder.exceptions == []


def test_a_wheel_turn_zooms_every_tile_and_is_reported_once_the_wheel_settles(panel, qapp, recorder):
    two_tiles(panel, qapp)
    got = reports(panel)
    p, first = panelpix.viewport_point(panel, 1, 5.0, 5.0)
    panelpix.wheel_at(panel, p)
    second = panelpix.data_at(panel, 1, p)                         # where the second notch lands, by the new view
    panelpix.wheel_at(panel, p)                                    # no event handled between: one wheel gesture
    step = 1.02 ** (120 * -1 / 8)                                  # pyqtgraph's notch (READ ViewBox.wheelEvent)
    want = np.array([0.0, 20.0, 0.0, 10.0])
    for cx, cy in (first, second):                                 # each notch zooms in about the mouse
        c = np.array([cx, cx, cy, cy])
        want = c + (want - c) * step
    for k in range(2):                                             # on every tile
        assert np.ravel(panel.view_range(k)) == pytest.approx(want)
    assert got == []                                 # not yet: no event was handled, so the wheel cannot have settled
    deadline = time.monotonic() + 5.0
    while not got and time.monotonic() < deadline:
        QtTest.QTest.qWait(20)
    outlast_the_wheel()                                            # and no second report after it
    assert [how for r, how in got] == ['wheel']
    assert np.ravel(got[0][0]) == pytest.approx(want)
    assert recorder.exceptions == []


def test_a_wheel_report_still_pending_is_sent_before_the_tiles_change(panel, qapp, recorder):
    """A wheel turn on tile 1 of 2, then set_tiles(1) before the wheel settles (the first draft's timer read
    tile 1, gone by then: an IndexError in its slot)."""
    two_tiles(panel, qapp)
    got = reports(panel)
    panelpix.wheel(panel, 1, 5.0, 5.0)
    zoomed = np.ravel(panel.view_range(1))
    assert zoomed != pytest.approx([0, 20, 0, 10])
    panel.set_tiles(1)
    assert [how for r, how in got] == ['wheel'] and np.ravel(got[0][0]) == pytest.approx(zoomed)
    outlast_the_wheel()
    assert len(got) == 1                                           # nothing more once the wheel would have settled
    assert recorder.exceptions == []


PROGRAM_VIEWS = {                                    # the program's own view changes: (the call, tile, view shown)
    'fit_all': (lambda p: p.fit_all(), 0, [0, 20, 0, 10]),
    'set_view_range': (lambda p: p.set_view_range(((1.0, 3.0), (1.0, 2.0))), 0, [1, 3, 1, 2]),
    'set_view_range k=1': (lambda p: p.set_view_range(((4.0, 9.0), (2.0, 6.0)), k=1), 1, [4, 9, 2, 6]),
    'set_view_range None': (lambda p: p.set_view_range(None), 0, [0, 20, 0, 10]),
}


@pytest.mark.parametrize('change', list(PROGRAM_VIEWS))
def test_a_wheel_report_still_pending_is_sent_before_the_program_sets_the_view(panel, qapp, recorder, change):
    """A wheel turn, then the program sets the view before the wheel settles (a movie step, Fit all): the
    wheel's report is sent at once, with the wheel's range (the first draft's timer read the program's range)."""
    call, k, shown = PROGRAM_VIEWS[change]
    two_tiles(panel, qapp)
    got = []
    panel.view_changed.connect(lambda r, how: got.append((r, how, panel.view_range(0))))
    panelpix.wheel(panel, 0, 5.0, 5.0)
    zoomed = np.ravel(panel.view_range(0))
    call(panel)
    assert [how for r, how, now in got] == ['wheel']
    assert np.ravel(got[0][0]) == pytest.approx(zoomed)                # the wheel's range
    assert np.ravel(got[0][2]) == pytest.approx(zoomed)                # sent before the program changed the view
    assert np.ravel(panel.view_range(k)) == pytest.approx(shown)       # then the program's view is shown
    outlast_the_wheel()
    assert len(got) == 1
    assert recorder.exceptions == []


def test_a_flush_with_nothing_pending_sends_nothing(panel, qapp, recorder):
    two_tiles(panel, qapp)
    got = reports(panel)
    panel.flush_report()
    assert got == []
    panel.user_zoom(((2, 6), (1, 4)), 'box')                       # reported at once: nothing is left pending
    panel.flush_report()
    assert [how for r, how in got] == ['box']
    panelpix.wheel(panel, 0, 4.0, 2.5)
    panel.flush_report()                                           # the wheel's report, now
    assert [how for r, how in got] == ['box', 'wheel']
    panel.flush_report()                                           # and nothing more
    outlast_the_wheel()
    assert [how for r, how in got] == ['box', 'wheel']
    assert recorder.exceptions == []


def test_the_programs_own_view_changes_are_not_reported(panel, qapp, recorder):
    two_tiles(panel, qapp)
    got = reports(panel)
    panel.set_view_range(((2, 6), (1, 4)))
    panel.set_view_range(((3, 5), (2, 3)), k=1)
    panel.set_view_range(None)
    panel.fit_all()
    panel.set_tiles(3)
    outlast_the_wheel()
    assert got == []
    assert recorder.exceptions == []


def test_a_right_drag_zooms_every_tile_to_its_box_and_is_reported(panel, qapp, recorder):
    two_tiles(panel, qapp)
    got = reports(panel)
    a, b = panelpix.mouse_drag(panel, 0, (4.0, 2.0), (12.0, 7.0), QtCore.Qt.MouseButton.RightButton)
    want = [min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])]
    assert want == pytest.approx([4, 12, 2, 7], abs=0.1)
    for k in range(2):
        assert np.ravel(panel.view_range(k)) == pytest.approx(want, abs=1e-6)
    assert [how for r, how in got] == ['box'] and np.ravel(got[0][0]) == pytest.approx(want, abs=1e-6)
    assert not panel.viewbox(0).rbScaleBox.isVisible()              # the rubber band is gone
    assert recorder.exceptions == []


def test_a_left_drag_pans_every_tile_and_is_reported_when_it_ends(panel, qapp, recorder):
    two_tiles(panel, qapp)
    got = reports(panel)
    a, b = panelpix.mouse_drag(panel, 1, (12.0, 6.0), (6.0, 3.0), QtCore.Qt.MouseButton.LeftButton)
    dx, dy = b[0] - a[0], b[1] - a[1]
    assert (dx, dy) == pytest.approx((-6, -3), abs=0.1)
    want = [0 - dx, 20 - dx, 0 - dy, 10 - dy]                        # the frame follows the mouse
    for k in range(2):
        assert np.ravel(panel.view_range(k)) == pytest.approx(want, abs=1e-6)
    assert [how for r, how in got] == ['drag'] and np.ravel(got[0][0]) == pytest.approx(want, abs=1e-6)
    assert recorder.exceptions == []


def _window_step(panel, remembered):
    """What the window's movie step does to the view (pilApplyZoom): flush_report, then the view last reported, or
    fit_all when nothing was reported."""
    panel.flush_report()
    if remembered:
        panel.set_view_range(remembered[-1][0])
    else:
        panel.fit_all()


MID_DRAG = {        # the program's view change in the middle of a pan: (the call, the pan kept whole)
    'set_view_range': (lambda p, remembered: p.set_view_range(p.view_range(0)), True),
    'the window\'s step, nothing remembered': (_window_step, True),
    'fit_all': (lambda p, remembered: p.fit_all(), False),     # the whole frame, then the pan goes on from there
}


@pytest.mark.parametrize('change', list(MID_DRAG))
def test_a_view_set_in_the_middle_of_a_left_drag_keeps_the_pan(panel, qapp, recorder, change):
    """A movie step in the middle of a left-drag pan must not undo it (#465 final review: the pan was reported
    only at its end, so a step's fit_all put the view back, and the end kept only the motion after the step;
    measured 2026-12-05, 900 x 500, a drag of (-6, -3): (2.998, 22.998, ...) instead of (5.995, 25.995, ...)).
    While the pan is in progress every tile follows it, and flush_report sends its range as a 'drag', so the
    window's step re-applies the pan. pyqtgraph pans by increments (READ ViewBox.mouseDragEvent): after the
    program's view the pan goes on from it."""
    call, kept = MID_DRAG[change]
    two_tiles(panel, qapp)
    start = np.ravel(panel.view_range(0))
    got = reports(panel)
    mid = {}

    def program():
        mid['views'] = [np.ravel(panel.view_range(j)) for j in range(2)]
        call(panel, got)
        mid['reports'] = list(got)

    a, b = panelpix.mouse_drag(panel, 1, (12.0, 6.0), (6.0, 3.0), QtCore.Qt.MouseButton.LeftButton, steps=4,
                               during=(2, program))
    dx, dy = b[0] - a[0], b[1] - a[1]
    assert (dx, dy) == pytest.approx((-6, -3), abs=0.1)
    live = mid['views'][1]
    assert not np.allclose(live, start)                                    # the pan had begun
    assert mid['views'][0] == pytest.approx(live, abs=1e-6)                # and the other tile followed it, live
    assert [how for r, how in mid['reports']] == ['drag'] and np.ravel(mid['reports'][0][0]) == pytest.approx(live)
    whole = start - np.array([dx, dx, dy, dy])                             # the frame follows the mouse
    want = whole if kept else whole + (start - live)                       # fit_all: less the pan before it
    for k in range(2):
        assert np.ravel(panel.view_range(k)) == pytest.approx(want, abs=1e-6)
    assert [how for r, how in got] == ['drag', 'drag'] and np.ravel(got[-1][0]) == pytest.approx(want, abs=1e-6)
    assert recorder.exceptions == []


def test_overlays_boxes_lines_saturation_note(panel, recorder):
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    sat = np.zeros((10, 20, 4))
    sat[3, 4] = display.HARD_RGBA
    panel.set_overlays(0, boxes=[dict(rect=(1, 2, 3, 4), role='signal'), dict(rect=(5, 2, 3, 4), role='bg', dashed=True)],
                       lines=[(10, 0, 10, 10)], saturated=sat, note='1 px above the limit')
    f = panel.state()['frames'][0]
    assert f['boxes'] == [dict(rect=(1.0, 2.0, 3.0, 4.0), role='signal', dashed=False),
                          dict(rect=(5.0, 2.0, 3.0, 4.0), role='bg', dashed=True)]
    assert f['lines'] == [(10.0, 0.0, 10.0, 10.0)] and f['note'] == '1 px above the limit'
    assert f['saturated'] is not None
    t = panel._tiles[0]
    assert [b.isVisible() for b in t.boxes] == [True, True] and t.line.isVisible() and t.sat.isVisible()
    assert [h.isVisible() for h in t.halos] == [True, True] and t.note.isVisible()
    # today's outlines (roipanel.STROKE): a coloured line over a wider black halo; only the line is dashed
    assert [b.opts['pen'].widthF() for b in t.boxes] == [display.BOX_WIDTH] * 2
    assert [h.opts['pen'].widthF() for h in t.halos] == [display.BOX_HALO] * 2
    assert [h.opts['pen'].color().getRgb()[:3] for h in t.halos] == [(0, 0, 0)] * 2
    assert [b.opts['pen'].color().getRgb()[:3] for b in t.boxes] == [(255, 255, 255), (0, 255, 255)]
    assert [b.opts['pen'].style() for b in t.boxes] == [QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenStyle.DashLine]
    assert [h.opts['pen'].style() for h in t.halos] == [QtCore.Qt.PenStyle.SolidLine] * 2
    assert all(h.zValue() < b.zValue() for h, b in zip(t.halos, t.boxes))
    for h, b in zip(t.halos, t.boxes):
        assert all(np.array_equal(u, v) for u, v in zip(h.getData(), b.getData()))
    assert t.note.fill.color().getRgb() == (191, 0, 0, 204)        # (0.75, 0, 0, 0.8), as before
    panel.set_overlays(0)
    t = panel._tiles[0]
    assert not any(b.isVisible() for b in t.boxes) and not t.line.isVisible() and not t.sat.isVisible()
    assert not any(h.isVisible() for h in t.halos)
    assert not t.note.isVisible()
    assert recorder.exceptions == []


def test_the_saturation_overlay_follows_the_frames_extent(panel, recorder):
    def rect(item):
        r = item.mapRectToParent(item.boundingRect())
        return r.left(), r.right(), r.top(), r.bottom()
    sat = np.zeros((10, 20, 4))
    sat[3, 4] = display.HARD_RGBA
    panel.set_scale(False, 0, 10)
    panel.set_overlays(0, saturated=sat)                           # given before the tile has a frame
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    t = panel._tiles[0]
    assert t.sat.isVisible() and rect(t.sat) == pytest.approx((0, 20, 0, 10))
    panel.set_frame(0, np.ones((10, 20)), (-1.0, 2.0, 5.0, 6.0))   # a new extent (another Axes choice)
    assert rect(t.image) == pytest.approx((-1.0, 2.0, 5.0, 6.0))
    assert rect(t.sat) == pytest.approx((-1.0, 2.0, 5.0, 6.0))
    assert recorder.exceptions == []


def test_the_saved_figure_shows_the_panels_state(panel, tmp_path, recorder):
    from matplotlib.colors import LogNorm
    from views import image_save
    panel.set_tiles(2)
    panel.set_scale(True, 1.0, 1000.0, 'viridis', 'counts / Monc')
    panel.set_labels(r'$2\theta$ $[\deg]$', r'$\beta$ $[\deg]$')
    a, b = frame(seed=1), frame(seed=2)
    panel.set_frame(0, a, (0, 89, 0, 39), 'one')
    panel.set_frame(1, b, (1, 90, 1, 40), 'two')
    panel.set_overlays(1, boxes=[dict(rect=(1, 2, 3, 4), role='signal')])
    panel.set_title('scan.spec')
    fig = image_save.figure_for(panel.state())
    axs = [ax for ax in fig.axes if ax.images]
    assert len(axs) == 2
    assert np.array_equal(axs[0].images[0].get_array(), a) and np.array_equal(axs[1].images[0].get_array(), b)
    assert axs[1].images[0].get_extent() == [1, 90, 1, 40]
    n = axs[0].images[0].norm
    assert isinstance(n, LogNorm) and (n.vmin, n.vmax) == (1.0, 1000.0)
    assert [ax.get_title() for ax in axs] == ['one', 'two']
    assert axs[0].get_xlabel() == r'$2\theta$ $[\deg]$'
    assert len(axs[1].patches) == 1 and axs[1].patches[0].get_bbox().bounds == (1, 2, 3, 4)
    box = axs[1].patches[0]
    assert box.get_linewidth() == display.BOX_WIDTH and box.get_path_effects()
    assert fig.get_suptitle() == 'scan.spec'
    path = tmp_path / 'frames.png'
    image_save.save_image(panel.state(), str(path), dpi=40)
    assert path.stat().st_size > 1000
    assert recorder.exceptions == []


def test_the_saved_figure_stacks_the_drawings_as_the_screen_does(panel, recorder):
    """Bottom to top: the frame, the saturation overlay, the detector-arm line, the box, the note, on screen
    (z-values) and in the saved figure (zorders). The final review of #465: the file drew the line at matplotlib's
    default zorder 2, under the overlay and the boxes, while the screen draws it above the overlay."""
    from views import image_save
    panel.set_scale(False, 0, 10)
    panel.set_frame(0, np.ones((10, 20)), (0, 20, 0, 10))
    sat = np.zeros((10, 20, 4))
    sat[3, 4] = display.HARD_RGBA
    panel.set_overlays(0, boxes=[dict(rect=(1, 2, 3, 4), role='signal')], lines=[(10, 0, 10, 10)], saturated=sat,
                       note='1 px above the limit')
    ax = [a for a in image_save.figure_for(panel.state()).axes if a.images][0]
    image, overlay = ax.images
    saved = [image.get_zorder(), overlay.get_zorder(), ax.lines[0].get_zorder(), ax.patches[0].get_zorder(),
             ax.texts[0].get_zorder()]
    t = panel._tiles[0]
    screen = [t.image.zValue(), t.sat.zValue(), t.line.zValue(), t.boxes[0].zValue(), t.note.zValue()]
    assert ax.lines[0].get_zorder() > overlay.get_zorder()
    assert screen == sorted(screen) and len(set(screen)) == 5        # the screen's order, strictly
    assert saved == sorted(saved) and len(set(saved)) == 5           # the same order in the file
    assert t.halos[0].zValue() < t.boxes[0].zValue() and t.line.zValue() < t.halos[0].zValue()
    assert recorder.exceptions == []
