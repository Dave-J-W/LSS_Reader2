"""The Pilatus tab's view (#465): a host with the frames' panel and the matplotlib page (GID map, GISAXS) in one
stack, the movie bar and the view's buttons below it, the ROI close-up beside it; the frames drawn on the panel."""
import os

import numpy as np
import pytest
from PyQt5.QtWidgets import QSplitter, QStackedWidget

import panelpix
import sweep
from lss_core import display

pytestmark = pytest.mark.gui


def _frames(w, qapp):
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()


def test_the_view_host_holds_the_stack_and_the_buttons(window, recorder):
    w = window
    from views.image import ImagePanel
    assert isinstance(w.pilFrames, ImagePanel) and w.ui.pilFramesPanel is w.pilFrames
    s = w.ui.pilStack
    assert isinstance(s, QStackedWidget) and s.widget(0) is w.pilFrames and s.widget(1) is w.ui.pilMplWidget
    host = w.ui.pilViewHost
    assert s.parentWidget() is host and w.ui.pilMovieSlider.parentWidget() is host
    for b in (w.ui.pilHomePushButton, w.ui.pilFitAllPushButton):
        assert b.parentWidget() is host and b.toolTip()
        assert b not in w.ui.pilMplWidget.toolbar.findChildren(type(b))
    assert w.findChild(QSplitter, 'pilRoiSplitter').widget(0) is host
    assert recorder.exceptions == []


def test_the_gid_map_page_and_the_frames_page(loaded, qapp, recorder):
    w = loaded
    _frames(w, qapp)
    assert w.ui.pilStack.currentWidget() is w.pilFrames      # the frames are drawn on the panel
    w.pilFigureReset()
    assert w.ui.pilStack.currentWidget() is w.ui.pilMplWidget
    assert recorder.exceptions == []


def test_the_frames_are_drawn_on_the_panel(loaded, qapp, recorder):
    w = loaded
    w.pilDisplay['view'] = 'tiles4'
    w.pilMovieForce = False
    _frames(w, qapp)
    s = w.pilFrames.state()
    frames = list(w.selectedPilFramesNums)
    assert w.pilMode == 'tiles' and s['tiles'] == 4
    disp = w.pilDisplayData(frames)
    for k, p in enumerate(w.pilShown):
        assert np.array_equal(s['frames'][k]['data'], disp[frames[p]])
        e = w.pilExt
        assert s['frames'][k]['extent'] == (e.x0[p], e.x1[p], e.y0[p], e.y1[p])
        assert s['frames'][k]['title'] == w.pilTitle(frames[p])
    assert s['scale']['vmin'] == pytest.approx(float(w.ui.pilMinLineEdit.text()), rel=1e-5)
    assert s['scale']['cmap'] == str(w.ui.pilCMapComboBox.currentText())
    assert s['title'].startswith(os.path.basename(str(w.specFileName)))
    assert recorder.exceptions == []


def test_a_zoom_is_remembered_shown_on_every_frame_and_home_returns_to_it(loaded, qapp, recorder):
    w = loaded
    w.pilDisplay['view'] = 'tiles4'
    _frames(w, qapp)
    p = w.pilFrames
    p.user_zoom(((10, 60), (5, 40)), 'box')
    z = w.pilDisplay['zoom']
    assert np.ravel([z['x'], z['y']]) == pytest.approx(np.ravel(p.view_range(0)))
    assert w.pilDisplay['home'] == z
    assert np.ravel(p.view_range(3)) == pytest.approx(np.ravel(p.view_range(0)))
    w.ui.pilFitAllPushButton.click()
    assert w.pilDisplay['zoom'] is None
    assert np.ravel(p.view_range(0))[:2] == pytest.approx(p.state()['frames'][0]['extent'][:2])
    w.ui.pilHomePushButton.click()
    assert np.ravel(p.view_range(0)) == pytest.approx(np.ravel([z['x'], z['y']]))
    assert recorder.exceptions == []


def test_the_readout_names_the_value_under_the_cursor(loaded, qapp, recorder):
    w = loaded
    _frames(w, qapp)
    f = w.pilFrames.state()['frames'][0]
    x0, x1, y0, y1 = f['extent']
    x, y = x0 + 0.3 * (x1 - x0), y0 + 0.6 * (y1 - y0)
    row, col = display.pixel_at(f['extent'], f['data'].shape, x, y)
    w.pilCursorMoved(0, x, y, w.pilFrames.value_at(0, x, y))
    assert w.ui.pilCursorLabel.text() == w.xyzformat % (x, y, f['data'][row, col])
    w.pilCursorMoved(0, x0 - 5, y, None)
    assert w.ui.pilCursorLabel.text() == 'x=%.2f, y=%.2f' % (x0 - 5, y)
    w.pilCursorMoved(-1, float('nan'), float('nan'), None)    # the cursor left every tile: nothing
    assert w.ui.pilCursorLabel.text() == ''
    assert recorder.exceptions == []


def test_the_readout_follows_the_mouse_and_clears_off_the_tiles(loaded, qapp, recorder):
    """The panel's cursor signal reaches the readout: a real mouse move over the frame, then out of the view."""
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    w.resize(1600, 1000)
    qapp.processEvents()
    _frames(w, qapp)
    P = w.pilFrames
    f = P.state()['frames'][0]
    x0, x1, y0, y1 = f['extent']
    seen = []
    P.cursor.connect(lambda k, x, y, v: seen.append((k, x, y, v)))
    x, y = panelpix.mouse_move(P, 0, x0 + 0.4 * (x1 - x0), y0 + 0.5 * (y1 - y0))
    k, sx, sy, v = seen[-1]
    one = (x1 - x0) / f['data'].shape[1]                     # a data pixel
    assert k == 0 and (sx, sy) == pytest.approx((x, y), abs=one)
    row, col = display.pixel_at(f['extent'], f['data'].shape, sx, sy)
    assert v == f['data'][row, col]
    assert w.ui.pilCursorLabel.text() == w.xyzformat % (sx, sy, f['data'][row, col])
    panelpix.mouse_leave(P)
    assert w.ui.pilCursorLabel.text() == ''
    assert recorder.exceptions == []


def test_a_movie_step_changes_only_the_frame(loaded, qapp, recorder):
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    _frames(w, qapp)
    assert w.pilMode == 'movie'
    before = w.pilFrames.state()
    w.pilMovieStep(1)
    after = w.pilFrames.state()
    frames = list(w.selectedPilFramesNums)
    assert after['scale'] == before['scale'] and after['frames'][0]['view'] == before['frames'][0]['view']
    assert np.array_equal(after['frames'][0]['data'], w.pilDisplayData(frames)[frames[1]])
    assert after['frames'][0]['title'] == w.pilTitle(frames[1])
    stepped = w.pilFrames.colours(0)
    w.pilDrawFrames()                                    # a whole redraw at the same frame: the same colours
    assert w.pilMovieIndex == 1 and np.array_equal(w.pilFrames.colours(0), stepped)
    assert recorder.exceptions == []


def test_a_wheel_zoom_is_kept_by_a_movie_step_made_before_the_wheel_settles(loaded, qapp, recorder):
    """The panel reports a wheel zoom once the wheel has stopped (views.image.WHEEL_SETTLE_MS); a movie step in
    between (the timer of a playing movie) must keep the zoom just made, not put back the one before it."""
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)    # it plays, stepped by hand
    w.resize(1600, 1000)
    qapp.processEvents()
    _frames(w, qapp)
    assert w.pilMode == 'movie' and w.pilMovieTimer.isActive()
    P = w.pilFrames
    before = P.view_range(0)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    panelpix.wheel(P, 0, x0 + 0.3 * (x1 - x0), y0 + 0.4 * (y1 - y0), notches=2)
    wheeled = np.ravel(P.view_range(0))
    assert not np.allclose(wheeled, np.ravel(before))      # the wheel zoomed in
    assert w.pilDisplay.get('zoom') is None                # not reported yet: the wheel has not settled
    k = w.pilMovieIndex
    w.pilMovieShowFrame(k + 1)
    assert w.pilMovieIndex == k + 1
    assert np.ravel(P.view_range(0)) == pytest.approx(wheeled)
    z = w.pilDisplay['zoom']
    assert np.ravel([z['x'], z['y']]) == pytest.approx(wheeled) and w.pilDisplay.get('home') is None
    assert recorder.exceptions == []


def test_a_wheel_zoom_made_just_before_a_change_of_axes_goes_to_the_new_axes(loaded, qapp, recorder):
    """The wheel's late report carries ranges in the axes the frames were drawn in; a change of Axes before the
    wheel settles must take that zoom to the new axes (the same pixels), not file the old ranges under Q."""
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    w.resize(1600, 1000)
    qapp.processEvents()
    _frames(w, qapp)
    P = w.pilFrames
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    panelpix.wheel(P, 0, x0 + 0.6 * (x1 - x0), y0 + 0.5 * (y1 - y0), notches=2)
    wheeled = np.ravel(P.view_range(0))
    assert w.pilDisplay.get('zoom') is None                # not reported yet
    box = w.ui.pilAxesComboBox
    box.setCurrentIndex(box.findText('Q'))
    assert w.pilDisplay['zoom']['axes'] == 'Q' and P.view_range(0)[1][1] < 1.0      # in 1/A
    box.setCurrentIndex(box.findText('Pixels'))
    assert np.ravel(P.view_range(0)) == pytest.approx(wheeled)
    assert recorder.exceptions == []
