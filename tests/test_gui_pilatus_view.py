"""The Pilatus tab's view (#465): a host with the frames' panel, the empty start-up page, GISAXS's panel, the GID
result's page and the wait label in one stack, the movie bar and the view's buttons below it, the ROI close-up beside
it; the frames drawn on the panel."""
import os

import numpy as np
import pytest
from PyQt5.QtWidgets import QSplitter, QStackedWidget, QWidget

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
    assert type(w.ui.pilMplWidget) is QWidget and not w.ui.pilMplWidget.children()     # an empty placeholder
    from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT
    for b in (w.ui.pilHomePushButton, w.ui.pilFitAllPushButton):
        assert b.parentWidget() is host and b.toolTip()
    assert not host.findChildren(NavigationToolbar2QT)      # the buttons are the view's own: no toolbar in it
    assert w.findChild(QSplitter, 'pilRoiSplitter').widget(0) is host
    assert recorder.exceptions == []


def test_the_gid_map_page_and_the_frames_page(loaded, qapp, recorder):
    w = loaded
    _frames(w, qapp)
    assert w.ui.pilStack.currentWidget() is w.pilFrames      # the frames are drawn on the panel
    w.pilShowPage(w.ui.pilGidPage)
    assert w.ui.pilStack.currentWidget() is w.ui.pilGidPage
    w.pilShowPage(w.pilFrames)
    assert w.ui.pilStack.currentWidget() is w.pilFrames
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


def _moving(w, qapp):
    """The movie of scan 1 on the panel, stepped by hand, in a window large enough for screen events."""
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    w.resize(1600, 1000)
    qapp.processEvents()
    _frames(w, qapp)
    return w.pilFrames


def _outlast_the_wheel():
    from PyQt5 import QtTest
    from views.image import WHEEL_SETTLE_MS
    QtTest.QTest.qWait(WHEEL_SETTLE_MS + 100)


def test_fit_all_clicked_before_a_wheel_settles_shows_the_whole_frame(loaded, qapp, recorder):
    """The wheel's late report must not undo Fit all (the report is remembered first, then Fit all applies)."""
    w = loaded
    P = _moving(w, qapp)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    full = [min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)]
    panelpix.wheel(P, 0, x0 + 0.3 * (x1 - x0), y0 + 0.4 * (y1 - y0), notches=2)
    assert not np.allclose(np.ravel(P.view_range(0)), full)     # the wheel zoomed in
    assert w.pilDisplay.get('zoom') is None                     # not reported yet
    w.ui.pilFitAllPushButton.click()
    assert np.ravel(P.view_range(0)) == pytest.approx(full) and w.pilDisplay['zoom'] is None
    _outlast_the_wheel()                                         # nothing left to come later and undo it
    assert np.ravel(P.view_range(0)) == pytest.approx(full) and w.pilDisplay['zoom'] is None
    assert recorder.exceptions == []


def test_home_clicked_before_a_wheel_settles_returns_to_the_box(loaded, qapp, recorder):
    """A box zoom (the Home view), a wheel turn, then Home before the wheel settles: the view is the box."""
    w = loaded
    P = _moving(w, qapp)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    P.user_zoom(((x0 + 0.2 * (x1 - x0), x0 + 0.7 * (x1 - x0)), (y0 + 0.2 * (y1 - y0), y0 + 0.8 * (y1 - y0))), 'box')
    box = np.ravel(P.view_range(0))
    home = w.pilDisplay['home']
    assert np.ravel([home['x'], home['y']]) == pytest.approx(box)
    panelpix.wheel(P, 0, x0 + 0.45 * (x1 - x0), y0 + 0.5 * (y1 - y0), notches=2)
    assert not np.allclose(np.ravel(P.view_range(0)), box)      # the wheel zoomed in
    w.ui.pilHomePushButton.click()
    z = w.pilDisplay['zoom']
    assert np.ravel(P.view_range(0)) == pytest.approx(box) and np.ravel([z['x'], z['y']]) == pytest.approx(box)
    _outlast_the_wheel()
    assert np.ravel(P.view_range(0)) == pytest.approx(box)
    assert recorder.exceptions == []


def test_a_wheel_zoom_made_just_before_the_gisaxs_view_is_remembered(loaded, qapp, recorder):
    """showPilGISAXS sets its flag before pilShowPage, whose flush sends the wheel's report: the zoom the wheel
    made is remembered for the frames' return, in the axes they were drawn in."""
    w = loaded
    P = _moving(w, qapp)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    panelpix.wheel(P, 0, x0 + 0.3 * (x1 - x0), y0 + 0.4 * (y1 - y0), notches=2)
    wheeled = np.ravel(P.view_range(0))
    assert w.pilDisplay.get('zoom') is None                     # not reported yet
    w.pilGISAXSshow = 1                                         # as showPilGISAXS does, before the page turns
    w.pilShowPage(w.ui.pilGisaxsPanel)
    assert w.ui.pilStack.currentWidget() is w.ui.pilGisaxsPanel
    z = w.pilDisplay['zoom']
    assert np.ravel([z['x'], z['y']]) == pytest.approx(wheeled) and z['axes'] == 'Pixels'
    assert w.pilDisplay.get('home') is None                     # a wheel is not a box
    assert recorder.exceptions == []


def test_a_movie_step_in_the_middle_of_a_left_drag_keeps_the_pan(loaded, qapp, recorder):
    """A playing movie steps every half second: a step in the middle of a pan must keep the whole pan, as
    matplotlib's live pan did before #465 (the final review: the step put the view back to the remembered zoom,
    here none, and the release kept only the motion after the step)."""
    from PyQt5 import QtCore
    w = loaded
    P = _moving(w, qapp)
    assert w.pilMode == 'movie' and w.pilDisplay.get('zoom') is None
    start = np.ravel(P.view_range(0))
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    k = w.pilMovieIndex
    a, b = panelpix.mouse_drag(P, 0, (x0 + 0.6 * (x1 - x0), y0 + 0.6 * (y1 - y0)),
                               (x0 + 0.4 * (x1 - x0), y0 + 0.45 * (y1 - y0)), QtCore.Qt.MouseButton.LeftButton,
                               steps=4, during=(2, lambda: w.pilMovieShowFrame(k + 1)))
    assert w.pilMovieIndex == k + 1
    dx, dy = b[0] - a[0], b[1] - a[1]
    assert abs(dx) > 0.1 * abs(x1 - x0) and abs(dy) > 0.1 * abs(y1 - y0)
    want = start - np.array([dx, dx, dy, dy])                              # the frame followed the mouse
    assert np.ravel(P.view_range(0)) == pytest.approx(want, abs=1e-6)
    z = w.pilDisplay['zoom']
    assert np.ravel([z['x'], z['y']]) == pytest.approx(want, abs=1e-6) and w.pilDisplay.get('home') is None
    assert recorder.exceptions == []


def test_the_window_gives_its_four_tiles_the_same_room(loaded, qapp, recorder):
    """The 2 x 2 tiles' views are equally tall, and equally wide within a row (the outer tiles alone carry tick
    values and axis names)."""
    w = loaded
    w.pilDisplay['view'] = 'tiles4'
    w.pilMovieForce = False
    w.resize(1600, 1000)
    qapp.processEvents()
    _frames(w, qapp)
    P = w.pilFrames
    assert w.pilMode == 'tiles' and P.tiles() == 4
    panelpix.settle(P)
    rects = [t.vb.sceneBoundingRect() for t in P._tiles]
    h = [r.height() for r in rects]
    assert max(h) - min(h) <= 2 and min(h) > 100, h      # measured 2026-12-05: 258 px each
    for row in (rects[:2], rects[2:]):
        assert abs(row[0].width() - row[1].width()) <= 2, [r.width() for r in row]
    assert recorder.exceptions == []


def test_a_live_slider_uses_the_log_box_its_limits_were_made_for(loaded, qapp, recorder):
    """pilSliderValues makes the limits for the Log box's scale; the live slider draws them on that scale, not on
    the panel's (which a changed box has not reached yet), so set_scale cannot refuse them inside the slot."""
    w = loaded
    _frames(w, qapp)
    box = w.ui.pilLogIntCheckBox
    log = box.checkState() != 0
    box.blockSignals(True)
    box.setChecked(not log)                                     # the box changed, the frames not drawn again
    box.blockSignals(False)
    assert w.pilFrames.scale()['log'] == log
    s = w.ui.pilMinHorizontalSlider
    s.setSliderPosition(s.minimum())
    w.pilSlidersLive()
    sc = w.pilFrames.scale()
    assert sc['log'] == (not log) and (sc['vmin'], sc['vmax']) == pytest.approx(w.pilSliderValues())
    assert recorder.exceptions == []


def test_save_image_writes_the_frames_shown(loaded, qapp, recorder, tmp_path, monkeypatch):
    from views import image_save
    w = loaded
    _frames(w, qapp)
    got = []
    real = image_save.save_image

    def spy(state, path, dpi=150):
        got.append((state, dpi))
        return real(state, path, dpi=dpi)

    monkeypatch.setattr(image_save, 'save_image', spy)
    recorder.save_name = str(tmp_path / 'frames.png')
    w.ui.pilSaveImagePushButton.click()
    assert (tmp_path / 'frames.png').stat().st_size > 1000
    assert len(got) == 1 and got[0][1] == w.PIL_SAVE_DPI == 150
    shown = w.pilFrames.state()
    assert len(got[0][0]['frames']) == len(shown['frames']) >= 1       # the frames on the panel, not others
    assert np.array_equal(got[0][0]['frames'][0]['data'], shown['frames'][0]['data'])
    assert got[0][0]['scale'] == shown['scale']
    import matplotlib.image as mimg
    assert mimg.imread(str(tmp_path / 'frames.png')).shape[0] > 100
    assert any('frames.png' in m for m in recorder.messages)
    # cancelled: no new file, nothing said
    before_files, before_msgs = sorted(os.listdir(tmp_path)), len(recorder.messages)
    recorder.save_name = ''
    w.ui.pilSaveImagePushButton.click()
    assert sorted(os.listdir(tmp_path)) == before_files
    assert len(recorder.messages) == before_msgs and len(got) == 1
    assert not recorder.failures
    assert recorder.exceptions == []


def test_save_image_on_the_gid_map_page_writes_the_map_and_its_profiles(loaded, qapp, dataset, recorder, monkeypatch,
                                                                        tmp_path):
    """Save image… on the GID patched result (#465 plan 2): one figure of the map, its colour bar and its three
    profiles (views.gid_result.figure_for); the empty start-up page has nothing to save."""
    import dataclasses
    from PyQt5.QtWidgets import QFileDialog
    from views import gid_result
    w = loaded
    _frames(w, qapp)
    w.pilShowPage(w.ui.pilMplWidget)
    assert w.ui.pilStack.currentIndex() == 1
    made, dialogs = [], []
    monkeypatch.setattr(QFileDialog, 'getSaveFileName',
                        staticmethod(lambda *a, **k: (dialogs.append(a), (recorder.save_name, ''))[1]))
    n = len(recorder.messages)
    w.ui.pilSaveImagePushButton.click()                     # the empty page: nothing to save, and said so
    assert dialogs == [] and recorder.messages[n:] == ['Show frames, a GID map or GISAXS first.']
    sweep.state_pilatus_one_frame(w, qapp, dataset)        # a GID map of one frame: the legacy patch, in angles
    w.seriesWhere = {}
    w.updateToolAvailability()
    w.gidParams = dataclasses.replace(w.gidParams, pinhole=False)
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Angles'))
    qapp.processEvents()
    w.gidPatchPushButton.click()
    qapp.processEvents()
    assert w.pilGIDshow == 1 and w.ui.pilStack.currentWidget() is w.ui.pilGidPage
    real = gid_result.figure_for
    monkeypatch.setattr(gid_result, 'figure_for', lambda st, *a, **k: (made.append(real(st, *a, **k)), made[-1])[1])
    recorder.save_name = str(tmp_path / 'gid.png')
    w.ui.pilSaveImagePushButton.click()
    assert len(dialogs) == 1 and (tmp_path / 'gid.png').stat().st_size > 1000  # one dialog, one file
    assert len(made) == 1 and len(made[0].axes) == 5        # the map, its colour bar, the three profiles
    assert len([a for a in made[0].axes if a.images]) == 1 and len([a for a in made[0].axes if a.lines]) == 3
    assert recorder.exceptions == []


def test_save_image_with_nothing_shown_says_so(window, qapp, recorder, monkeypatch):
    """Nothing loaded: Save image… opens no file dialog and saves no blank picture, and says why (the final
    review of #465: it fell to the toolbar's Save of the empty matplotlib page)."""
    from PyQt5.QtWidgets import QFileDialog
    w = window
    dialogs = []
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (dialogs.append(a), ('', ''))[1]))
    n = len(recorder.messages)
    w.ui.pilSaveImagePushButton.click()
    assert dialogs == [] and not hasattr(w.ui.pilMplWidget, 'toolbar')    # no dialog, and no toolbar Save to fall to
    assert recorder.messages[n:] == ['Show frames, a GID map or GISAXS first.']
    assert recorder.exceptions == []


def test_a_refused_gisaxs_leaves_the_frames_the_view(loaded, qapp, recorder, tmp_path):
    """Show GISAXS with several frames and Sum All off is refused, and the frames stay on screen. The refusal set
    the GISAXS flag all the same, so Save image…, Home, Fit all, the movie and the ROI close-up took the frames for
    GISAXS: Save image… said there was nothing to save (#465 final re-review). A refusal now leaves the flags as they
    were, as the GID patch's refusal does."""
    w = loaded
    _frames(w, qapp)
    assert len(w.selectedPilFramesNums) > 1 and w.pilFramesShown()
    w.ui.gixSumCheckBox.setChecked(False)
    n = len(recorder.messages)
    w.showPilGISAXS()
    qapp.processEvents()
    assert any('select only one frame' in m for m in recorder.messages[n:])         # refused, as before
    assert (w.pilGIDshow, w.pilGISAXSshow) == (0, 0)
    assert w.ui.pilStack.currentWidget() is w.pilFrames and w.pilFramesShown()
    recorder.save_name = str(tmp_path / 'frames.png')
    w.ui.pilSaveImagePushButton.click()
    assert (tmp_path / 'frames.png').stat().st_size > 1000
    assert recorder.exceptions == []


def test_save_image_failure_is_a_warning_not_a_raise(loaded, qapp, recorder, tmp_path, monkeypatch):
    from views import image_save
    w = loaded
    _frames(w, qapp)

    def boom(*a, **k):
        raise RuntimeError('boom')

    monkeypatch.setattr(image_save, 'save_image', boom)
    recorder.save_name = str(tmp_path / 'frames.png')
    n = len(recorder.messages)
    w.ui.pilSaveImagePushButton.click()
    new = recorder.messages[n:]
    assert len(new) == 1 and 'not saved' in new[0] and 'boom' in new[0]
    assert not (tmp_path / 'frames.png').exists()
    assert recorder.exceptions == []


def test_save_image_adds_the_extension_of_the_filter(loaded, qapp, recorder, tmp_path):
    w = loaded
    _frames(w, qapp)
    recorder.save_name = str(tmp_path / 'noext')
    w.ui.pilSaveImagePushButton.click()
    assert (tmp_path / 'noext.png').stat().st_size > 1000
    assert any('noext.png' in m for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.parametrize('n, mode', [(3, 'tiles'), (4, 'tiles'), (5, 'movie')])
def test_three_or_four_frames_are_tiles_five_are_a_movie(loaded, qapp, recorder, n, mode):
    """Owner, 2026-12-06 (#465): "Tiles up to 4, movie above". The view box stays on its default, Movie."""
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    assert w.ui.pilViewComboBox.currentData() == 'movie' and not w.pilMovieForce
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, list(range(n)))
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    assert len(w.selectedPilFramesNums) == n
    assert w.pilMode == mode
    if mode == 'tiles':
        assert w.pilFrames.tiles() == n
    assert recorder.exceptions == []
