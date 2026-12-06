"""The frame movie in the main window (F69; owner's answers of 2026-11-23,
docs/gui/questions.md: Q7 a movie whenever 3 or more frames are selected,
space pauses or plays, any arrow key pauses and then steps, up/back/left
backward and down/forward/right forward; Q-IMG-4 one shared colour scale;
zoom, colour map and colour mode never change while it plays).

Before (image_display.md §1.2, measured): a blocking loop of 0.5 s per
frame with no stop, which left the Axes box at Q. Synthetic data: scan 1
has 9 frames. The frames are drawn on the image panel (views.image, #465)."""
import os

import numpy as np
import pytest
from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent

import panelpix
import sweep
from lss_core import display
from views import image_save

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def _ticks_by_hand(request):
    """The movie's timer runs (isActive is what "playing" means) but never
    advances a frame by itself: the tests step it with pilMovieTick. With
    real ticks every 0.5 s, a slow machine (the crash sweep running beside
    the suite) advanced a frame between two assertions (seen 2026-11-24:
    pilMovieIndex 2 where 1 was expected)."""
    if 'loaded' in request.fixturenames:
        w = request.getfixturevalue('loaded')
        w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    yield


def _all_of_scan_1(w, qapp, show=True):
    """All frames of scan 1 (a reflectivity: the window stays on SpecPlot, #427), then (``show``) the Pilatus
    tab, where the movie starts."""
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    if show:
        w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
        qapp.processEvents()


def test_the_movie_waits_for_its_tab(loaded, qapp, recorder):
    """#427 (owner, 2026-12-03): a reflectivity's frames stay on the SpecPlot tab, the movie held until the
    Pilatus tab is shown ("often they won't"); leaving the tab pauses it, coming back plays it again."""
    w = loaded
    _all_of_scan_1(w, qapp, show=False)
    assert w.ui.PlotWidget.currentWidget() is w.ui.specPlotTab
    assert w.pilMode == 'movie' and not w.pilMovieTimer.isActive() and w.pilMoviePending
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    assert w.pilMovieTimer.isActive() and not w.pilMoviePending
    w.ui.PlotWidget.setCurrentWidget(w.ui.specPlotTab)
    qapp.processEvents()
    assert not w.pilMovieTimer.isActive() and w.pilMoviePending
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    assert w.pilMovieTimer.isActive()
    assert recorder.exceptions == []


def _vr(P, k=0):
    """Tile k's view, flat (x0, x1, y0, y1): pytest.approx refuses nested tuples."""
    return tuple(np.ravel(P.view_range(k)))


def _rc(f, x, y):
    """(row, col) of a frame's state ``f`` under the data point (x, y); origin lower."""
    e, (H, W) = f['extent'], f['data'].shape
    return int((y - e[2]) * H / (e[3] - e[2])), int((x - e[0]) * W / (e[1] - e[0]))


def _mapped(sc, data):
    """matplotlib's own colours of ``data`` on the scale ``sc`` (the panel's state), made without the panel."""
    return panelpix.mpl_colours(data, sc['log'], sc['vmin'], sc['vmax'], sc['cmap'])


def _points(P, k=0, n=3):
    """Up to ``n`` data points of tile k inside the view it shows, a data pixel and a half from its edges, at the
    centres of pixels whose 3 x 3 neighbourhood has one colour (panelpix.flat_points): a screen grab there reads
    that colour."""
    (x0, x1), (y0, y1) = P.view_range(k)
    f = P.state()['frames'][k]
    dx = 1.5 * abs(f['extent'][1] - f['extent'][0]) / f['data'].shape[1]
    dy = 1.5 * abs(f['extent'][3] - f['extent'][2]) / f['data'].shape[0]
    inside = [(x, y) for x, y in panelpix.flat_points(P, k, n=60)
              if x0 + dx < x < x1 - dx and y0 + dy < y < y1 - dy]
    return inside[::max(1, len(inside) // n)][:n]


def _grabs(P, points):
    """The screen's colours at ``points`` of tile 0."""
    return [panelpix.grab_rgb(P, 0, x, y) for x, y in points]


def _key(w, qapp, key):
    ev = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, ' ' if key == Qt.Key_Space else '')
    qapp.sendEvent(w.pilFrames.glw, ev)


def test_three_or_more_frames_play_as_a_movie(loaded, qapp, recorder):
    w = loaded
    _all_of_scan_1(w, qapp)
    assert recorder.exceptions == []
    P = w.pilFrames
    assert w.pilMode == 'movie' and P.tiles() == 1 and w.ui.pilStack.currentWidget() is w.ui.pilFramesPanel
    assert w.pilMovieTimer.isActive()                                  # it plays
    assert w.pilMovieTimer.interval() == 500                           # 2 fps by default
    assert P.state()['frames'][0]['title'] == 'S# 1 pt 0'
    assert w.ui.pilMovieCounterLabel.text() == '1 / 9'
    info = w.ui.pilMovieInfoLabel.text()
    assert info.startswith('S# 1 · pt 0 · Qz 0.0100') and 'Monc' in info
    for name in ('pilViewComboBox', 'pilMoviePlayPushButton', 'pilMovieBackPushButton',
                 'pilMovieForwardPushButton', 'pilMovieSlider', 'pilMovieCounterLabel', 'pilMovieSpeedComboBox',
                 'pilMovieLoopCheckBox', 'pilMovieInfoLabel'):
        assert getattr(w.ui, name).toolTip(), name
    sweep._select_images(w, qapp, [0, 1])                              # 2 frames: tiles
    w.flushPendingSelection()
    assert w.pilMode == 'tiles' and not w.pilMovieTimer.isActive()
    assert not w.ui.pilMoviePlayPushButton.isEnabled()


def test_frames_advance_without_changing_zoom_map_or_scale(loaded, qapp, recorder):
    w = loaded
    _all_of_scan_1(w, qapp)
    P = w.pilFrames
    P.user_zoom(((50.0, 130.0), (70.0, 150.0)), 'drag')                # the user's zoom
    vb0 = P.viewbox(0)
    sc0, cm0 = P.state()['scale'], w.pilCmap
    for k in range(1, 4):
        w.pilMovieTick()
        assert w.pilMovieIndex == k
        assert P.tiles() == 1 and P.viewbox(0) is vb0                  # redrawn in place
        assert _vr(P) == pytest.approx((50.0, 130.0, 70.0, 150.0))
        assert P.state()['scale'] == sc0 and w.pilCmap is cm0          # one scale for the whole movie
        assert P.state()['frames'][0]['title'] == 'S# 1 pt %d' % k
    assert w.ui.pilMovieCounterLabel.text() == '4 / 9' and w.ui.pilMovieSlider.value() == 3
    # the image list marks the frame shown without changing the selection
    assert w.ui.imageListWidget.currentRow() == 3
    assert len(w.ui.imageListWidget.selectedItems()) == 9
    assert recorder.exceptions == []


def test_keys_q7(loaded, qapp, recorder):
    w = loaded
    _all_of_scan_1(w, qapp)
    assert w.pilMovieTimer.isActive()
    _key(w, qapp, Qt.Key_Space)                                        # pause
    assert not w.pilMovieTimer.isActive()
    _key(w, qapp, Qt.Key_Space)                                        # play
    assert w.pilMovieTimer.isActive()
    _key(w, qapp, Qt.Key_Right)                                        # pauses, then forward
    assert not w.pilMovieTimer.isActive() and w.pilMovieIndex == 1
    for key, k in ((Qt.Key_Down, 2), (Qt.Key_Forward, 3), (Qt.Key_Up, 2), (Qt.Key_Left, 1), (Qt.Key_Back, 0),
                   (Qt.Key_Left, 0)):                                  # held at the first frame
        _key(w, qapp, key)
        assert w.pilMovieIndex == k, key
    assert w.pilFrames.state()['frames'][0]['title'] == 'S# 1 pt 0'
    assert recorder.exceptions == []


def test_end_loop_slider_and_speed(loaded, qapp, recorder):
    w = loaded
    _all_of_scan_1(w, qapp)
    w.ui.pilMovieSlider.setValue(8)                                    # the last frame
    assert w.pilMovieIndex == 8
    w.pilMoviePlay(True)
    w.pilMovieTick()                                                   # no loop: back to the start, playing
    assert w.pilMovieIndex == 1
    w.ui.pilMovieSlider.setValue(8)
    w.pilMovieTick()
    assert w.pilMovieIndex == 8 and not w.pilMovieTimer.isActive()     # stops on the last frame
    w.ui.pilMovieLoopCheckBox.setChecked(True)
    w.pilMoviePlay(True)
    w.pilMovieTick()
    assert w.pilMovieIndex == 0                                        # loops round
    w.ui.pilMovieSpeedComboBox.setCurrentIndex(w.ui.pilMovieSpeedComboBox.findData(10.0))
    assert w.pilMovieTimer.interval() == 100
    assert w.prefs['pil_display']['fps'] == 10.0 and w.prefs['pil_display']['loop'] is True
    assert recorder.exceptions == []


def test_tiles_instead_of_the_movie(loaded, qapp, recorder):
    w = loaded
    w.ui.pilViewComboBox.setCurrentIndex(w.ui.pilViewComboBox.findData('tiles4'))
    _all_of_scan_1(w, qapp)
    P = w.pilFrames
    st = P.state()
    assert w.pilMode == 'tiles' and st['tiles'] == 4
    assert [f['title'] for f in st['frames']] == ['S# 1 pt %d' % p for p in display.sample(9, 4)]
    assert '4 of 9 shown (sampled)' in st['title']
    assert not w.pilMovieTimer.isActive()
    assert w.prefs['pil_display']['view'] == 'tiles4'
    w.ui.pilViewComboBox.setCurrentIndex(w.ui.pilViewComboBox.findData('movie'))
    assert w.pilMode == 'movie' and P.tiles() == 1
    assert recorder.exceptions == []


def test_movie_button_leaves_the_axes_and_does_not_block(loaded, qapp, recorder):
    """The recorded defect: the old movie set Axes to Q and left it there."""
    w = loaded
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, [2, 3])
    w.flushPendingSelection()
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Angles'))
    w.ui.pilMoviePushButton.click()
    assert w.ui.pilAxesComboBox.currentText() == 'Angles'
    assert w.pilMode == 'movie' and w.pilMovieTimer.isActive()        # two frames, played on request
    w.ui.gixSumCheckBox.setChecked(True)                               # "Sum All" of two Qz: refused, paused
    assert not w.pilMovieTimer.isActive() and 'different qz' in recorder.messages[-1]
    sweep._select_images(w, qapp, [2])
    w.flushPendingSelection()
    assert w.pilMode == 'sum'
    assert recorder.exceptions == []


# ---- #415, #465: a step of the movie redraws only what changes with the frame, with a whole redraw's pixels

def _paused_movie(w, qapp):
    """Scan 1's movie on show, paused, in a window as large as on a screen (at the fixture's minimum size a data
    pixel can be smaller than a screen pixel), its layout settled; returns the panel."""
    w.resize(1600, 1000)
    qapp.processEvents()
    _all_of_scan_1(w, qapp)
    w.pilMoviePlay(False)
    for _ in range(3):
        qapp.processEvents()
    panelpix.settle(w.pilFrames)
    return w.pilFrames


def _whole_redraws(w, monkeypatch):
    """The whole redraws of the frames (pilDrawFrames), counted; returns (the count, the real method)."""
    full = []
    real = w.pilDrawFrames
    monkeypatch.setattr(w, 'pilDrawFrames', lambda *a: (full.append(1), real(*a))[1])
    return full, real


def test_a_step_redraws_only_the_frame_with_a_full_draws_pixels(loaded, qapp, recorder, monkeypatch):
    w = loaded
    P = _paused_movie(w, qapp)
    full, real = _whole_redraws(w, monkeypatch)
    before = P.state()
    vb0 = P.viewbox(0)
    for k in (1, 2, 3):
        w.pilMovieShowFrame(k)
        qapp.processEvents()
    assert full == []                                                    # not a whole redraw
    st = P.state()
    assert all(st[key] == before[key] for key in ('tiles', 'title', 'aspect', 'interpolation', 'scale'))
    fb, fa = before['frames'][0], st['frames'][0]
    assert (fa['extent'], fa['view'], fa['xlabel'], fa['ylabel']) == (fb['extent'], fb['view'], fb['xlabel'],
                                                                      fb['ylabel'])
    assert P.viewbox(0) is vb0                                           # the same tile, redrawn in place
    frames = list(w.selectedPilFramesNums)
    f0 = P.state()['frames'][0]
    assert f0['title'] == 'S# 1 pt 3'
    assert np.array_equal(f0['data'], w.pilDisplayData(frames)[frames[3]])
    points = _points(P)
    assert points
    stepped, seen = P.colours(0), _grabs(P, points)
    real()                                                               # a whole redraw, at the same frame
    qapp.processEvents()
    assert w.pilMovieIndex == 3
    assert np.array_equal(stepped, P.colours(0)) and _grabs(P, points) == seen   # the very picture it makes
    assert recorder.exceptions == []


def test_a_step_after_a_zoom_keeps_it_with_a_full_draws_pixels(loaded, qapp, recorder):
    """A step after the user zoomed keeps the zoom, and its picture is a whole redraw's. (Before #465: a step after
    any change but the frame's, or with ticks pointing in, was drawn whole instead of blitted; nothing is blitted
    now.)"""
    w = loaded
    P = _paused_movie(w, qapp)
    P.user_zoom(((20.0, 120.0), P.view_range(0)[1]), 'drag')             # the user's zoom
    w.pilMovieShowFrame(1)
    assert _vr(P)[:2] == pytest.approx((20.0, 120.0))
    points = _points(P)
    assert points
    c1, g1 = P.colours(0), _grabs(P, points)
    w.pilDrawFrames()
    qapp.processEvents()
    assert np.array_equal(c1, P.colours(0)) and _grabs(P, points) == g1
    assert _vr(P)[:2] == pytest.approx((20.0, 120.0))
    assert recorder.exceptions == []


def test_a_saved_figure_of_the_movie_is_unchanged(loaded, qapp, recorder, tmp_path):
    """A figure saved of the movie (views.image_save, from the panel's state) has the frame, its title and boxes;
    saving changes nothing on the screen, which goes on after it."""
    w = loaded
    P = _paused_movie(w, qapp)
    w.pilMovieShowFrame(2)
    before = P.state()
    fig = image_save.figure_for(before)
    ax = [a for a in fig.axes if a.images][0]
    assert ax.get_title() == 'S# 1 pt 2'
    assert np.array_equal(ax.images[0].get_array(), before['frames'][0]['data'])
    assert before['frames'][0]['boxes'] and len(ax.patches) == len(before['frames'][0]['boxes'])
    image_save.save_image(before, str(tmp_path / 'f.png'), dpi=40)
    assert os.path.getsize(str(tmp_path / 'f.png')) > 0
    assert panelpix.same(P.state(), before)
    w.pilMovieShowFrame(3)                                               # and the screen goes on after a save
    assert P.state()['frames'][0]['title'] == 'S# 1 pt 3'
    assert recorder.exceptions == []


def test_a_movie_frame_has_the_colours_its_values_give(loaded, qapp, recorder):
    """#415, #465: a step's frame has the colours its values give on the scale in use (matplotlib's own, log and
    linear scales), the same as a whole redraw's; its values are kept (the readout reads them); the screen shows
    the colours the panel reports."""
    w = loaded
    P = _paused_movie(w, qapp)
    frames = list(w.selectedPilFramesNums)
    for log in (w.ui.pilLogIntCheckBox.isChecked(), not w.ui.pilLogIntCheckBox.isChecked()):
        w.ui.pilLogIntCheckBox.setChecked(log)
        w.pilMovieShowFrame(2)
        st = P.state()
        sc, f0 = st['scale'], st['frames'][0]
        assert sc['log'] == log
        assert sc['levels'] == pytest.approx((np.log10(sc['vmin']), np.log10(sc['vmax'])) if log
                                             else (sc['vmin'], sc['vmax']))
        assert np.array_equal(P.colours(0), _mapped(sc, f0['data'])), log
        assert np.array_equal(f0['data'], w.pilDisplayData(frames)[frames[2]])   # values kept
        points = panelpix.flat_points(P, 0)
        assert points
        for x, y in points:
            assert P.value_at(0, x, y) == f0['data'][_rc(f0, x, y)]
        stepped = P.colours(0)
        w.pilDrawFrames()
        assert np.array_equal(stepped, P.colours(0)), log
    points = _points(P)
    assert points
    assert all(panelpix.grab_rgb(P, 0, x, y) == tuple(P.colours(0)[_rc(f0, x, y)]) for x, y in points)
    assert recorder.exceptions == []


def test_a_new_colour_scale_recolours_the_frames(loaded, qapp, recorder):
    """A slider moved while the movie is on (the limits change, nothing is redrawn but the colours): the frame is
    recoloured at once, and the next step uses the new limits."""
    w = loaded
    P = _paused_movie(w, qapp)
    qapp.processEvents()
    old = P.colours(0)
    sc0 = P.state()['scale']
    s = w.ui.pilMaxHorizontalSlider
    s.blockSignals(True)
    s.setValue((s.minimum() + s.value()) // 2)
    s.blockSignals(False)
    w.pilSlidersLive()
    vmin, vmax = w.pilSliderValues()
    st = P.state()
    sc = st['scale']
    assert (sc['vmin'], sc['vmax']) == pytest.approx((vmin, vmax)) and sc['levels'] != sc0['levels']
    assert np.array_equal(P.colours(0), _mapped(sc, st['frames'][0]['data']))
    assert not np.array_equal(P.colours(0), old)
    w.pilMovieShowFrame(3)
    st = P.state()
    assert (st['scale']['vmin'], st['scale']['vmax']) == pytest.approx((vmin, vmax))
    assert np.array_equal(P.colours(0), _mapped(st['scale'], st['frames'][0]['data']))
    assert recorder.exceptions == []


def test_tiles_label_the_outer_tiles(loaded, qapp, recorder):
    """#415: tiles that show the same ranges keep the axis names and tick labels on the outer tiles only, as shared
    axes do; tiles of different ranges keep every tick label."""
    w = loaded
    w.ui.pilViewComboBox.setCurrentIndex(w.ui.pilViewComboBox.findData('tiles4'))
    _all_of_scan_1(w, qapp)
    P = w.pilFrames
    st = P.state()
    assert w.pilMode == 'tiles' and st['tiles'] == 4                     # 2 x 2

    def shown(f):
        return (f['xlabel'], f['ylabel']) + tuple(f['ticklabels'])
    assert [shown(f) for f in st['frames']] == [('', 'Pixel Y', False, True), ('', '', False, False),
                                                ('Pixel X', 'Pixel Y', True, True), ('Pixel X', '', True, False)]
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Q'))
    qapp.processEvents()
    st = P.state()
    assert len({tuple(np.round(P.view_range(k)[1], 9)) for k in range(P.tiles())}) > 1   # each frame its own Qz
    assert [tuple(f['ticklabels']) for f in st['frames']] == [(True, True)] * 4
    assert [bool(f['xlabel']) for f in st['frames']] == [False, False, True, True]
    assert recorder.exceptions == []
