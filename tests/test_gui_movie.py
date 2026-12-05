"""The frame movie in the main window (F69; owner's answers of 2026-11-23,
docs/gui/questions.md: Q7 a movie whenever 3 or more frames are selected,
space pauses or plays, any arrow key pauses and then steps, up/back/left
backward and down/forward/right forward; Q-IMG-4 one shared colour scale;
zoom, colour map and colour mode never change while it plays).

Before (image_display.md §1.2, measured): a blocking loop of 0.5 s per
frame with no stop, which left the Axes box at Q. Synthetic data: scan 1
has 9 frames."""
import io

import numpy as np
import pytest
from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent

import mplwidget
import sweep
from lss_core import display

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


def _image_axes(w):
    return [ax for ax in w.ui.pilMplWidget.canvas.fig.axes if ax.images]


def _key(w, qapp, key):
    canvas = w.ui.pilMplWidget.canvas
    ev = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, ' ' if key == Qt.Key_Space else '')
    qapp.sendEvent(canvas, ev)


def test_three_or_more_frames_play_as_a_movie(loaded, qapp, recorder):
    w = loaded
    _all_of_scan_1(w, qapp)
    assert recorder.exceptions == []
    assert w.pilMode == 'movie' and len(_image_axes(w)) == 1
    assert w.pilMovieTimer.isActive()                                  # it plays
    assert w.pilMovieTimer.interval() == 500                           # 2 fps by default
    assert _image_axes(w)[0].get_title() == 'S# 1 pt 0'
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
    ax = _image_axes(w)[0]
    ax.set_xlim(50.0, 130.0)                                           # the user's zoom
    ax.set_ylim(70.0, 150.0)
    im = ax.images[0]
    norm, cmap = im.norm, im.cmap
    for k in range(1, 4):
        w.pilMovieTick()
        assert w.pilMovieIndex == k
        assert _image_axes(w)[0] is ax and ax.images[0] is im
        assert ax.get_xlim() == pytest.approx((50.0, 130.0)) and ax.get_ylim() == pytest.approx((70.0, 150.0))
        assert im.norm is norm and im.cmap is cmap                     # one scale for the whole movie
        assert ax.get_title() == 'S# 1 pt %d' % k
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
    assert _image_axes(w)[0].get_title() == 'S# 1 pt 0'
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
    axs = _image_axes(w)
    assert w.pilMode == 'tiles' and len(axs) == 4
    assert [ax.get_title() for ax in axs] == ['S# 1 pt %d' % p for p in display.sample(9, 4)]
    assert '4 of 9 shown (sampled)' in w.ui.pilMplWidget.canvas.fig._suptitle.get_text()
    assert not w.pilMovieTimer.isActive()
    assert w.prefs['pil_display']['view'] == 'tiles4'
    w.ui.pilViewComboBox.setCurrentIndex(w.ui.pilViewComboBox.findData('movie'))
    assert w.pilMode == 'movie' and len(_image_axes(w)) == 1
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


# ---- #415: a step of the movie redraws only what changes with the frame (blitting), with a full draw's pixels

@pytest.fixture
def full_draws(monkeypatch):
    """The canvases fully drawn (FigureCanvas.draw: every axis, tick label and the colour bar), in order."""
    seen = []
    orig = mplwidget.FigureCanvas.draw

    def draw(self, *a, **k):
        seen.append(self)
        return orig(self, *a, **k)
    monkeypatch.setattr(mplwidget.FigureCanvas, 'draw', draw)
    return seen


def _paused_movie(w, qapp):
    """Scan 1's movie on show, paused, its layout settled: constrained layout moves the labels by a fraction of
    a pixel at its second draw (measured 2026-12-05), so a picture is compared with a full draw after that."""
    _all_of_scan_1(w, qapp)
    w.pilMoviePlay(False)
    for _ in range(3):
        qapp.processEvents()
    c = w.ui.pilMplWidget.canvas
    c.draw()
    c.draw()
    return c


def _pixels(c):
    return np.array(c.buffer_rgba(), copy=True)


def test_a_step_redraws_only_the_frame_with_a_full_draws_pixels(loaded, qapp, recorder, full_draws):
    w = loaded
    c = _paused_movie(w, qapp)
    ax = _image_axes(w)[0]
    del full_draws[:]
    for k in (1, 2, 3):
        w.pilMovieShowFrame(k)
        qapp.processEvents()
    assert [d for d in full_draws if d is c] == []                       # blitted: no full draw
    frames = list(w.selectedPilFramesNums)
    assert ax.get_title() == 'S# 1 pt 3'
    assert np.array_equal(np.asarray(ax.images[0].get_array()), w.pilDisplayData(frames)[frames[3]])
    blitted = _pixels(c)
    c.draw()
    assert np.array_equal(blitted, _pixels(c))                           # the very picture a full draw makes
    assert recorder.exceptions == []


def test_a_step_after_anything_else_changed_is_drawn_whole(loaded, qapp, recorder, full_draws):
    """Only the frame's own artists are redrawn; a change to anything else (here a zoom, which moves the ticks) or
    ticks pointing in (plot options: they would be drawn over the frame) make the step a full draw."""
    w = loaded
    c = _paused_movie(w, qapp)
    ax = _image_axes(w)[0]
    del full_draws[:]
    ax.set_xlim(20.0, 120.0)                                             # the user's zoom
    w.pilMovieShowFrame(1)
    assert [d for d in full_draws if d is c] == [c]
    whole = _pixels(c)
    c.draw()
    assert np.array_equal(whole, _pixels(c))
    ax.tick_params(which='both', direction='in')
    c.draw()
    c.draw()
    del full_draws[:]
    w.pilMovieShowFrame(2)
    assert [d for d in full_draws if d is c] == [c]
    ax.tick_params(which='both', direction='out')
    c.draw()
    del full_draws[:]
    w.pilMovieShowFrame(3)
    assert [d for d in full_draws if d is c] == []                       # out again: blitted
    assert recorder.exceptions == []


def test_a_saved_figure_of_the_movie_is_unchanged(loaded, qapp, recorder):
    """matplotlib draws animated artists when saving: the frame, its title and boxes are in the saved figure, as
    without blitting."""
    from PIL import Image
    w = loaded
    c = _paused_movie(w, qapp)
    w.pilMovieShowFrame(2)

    def saved():
        buf = io.BytesIO()
        c.figure.savefig(buf, format='png')
        return np.asarray(Image.open(io.BytesIO(buf.getvalue())))
    blitting = saved()
    arts = list(c._lss_blit)
    assert arts and all(a.get_animated() for a in arts)
    c.blit_artists([])                                                   # nothing animated: the plain figure
    plain = saved()
    c.blit_artists(arts)
    assert np.array_equal(blitting, plain)
    w.pilMovieShowFrame(3)                                               # and the screen goes on after a save
    assert _image_axes(w)[0].get_title() == 'S# 1 pt 3'
    assert recorder.exceptions == []


def _from_values(c, im):
    """The canvas's picture with ``im`` drawn from its values, as matplotlib draws any image; its colours back after."""
    colours = im._lss_colours
    im._lss_colours = None
    c.draw()
    out = _pixels(c)
    im._lss_colours = colours
    return out


def _coloured(w, qapp):
    """The idle colouring run to its end: it works 20 ms at a time and comes back after the events, so a slow
    machine needs several rounds (CI, 2026-12-05: 8 of 9 frames after one)."""
    for _ in range(200):
        qapp.processEvents()
        if len(w.pilColourCache()['frames']) == len(w.selectedPilFramesNums):
            break
    return w.pilColourCache()


def test_a_movie_frame_is_drawn_from_colours_worked_out_beforehand(loaded, qapp, recorder):
    """#415: the movie's frames are colour-mapped once each, at their own size, in idle time; a step draws the
    frame from those colours, with the pixels the frame's values give (log and linear scales)."""
    w = loaded
    c = _paused_movie(w, qapp)
    frames = list(w.selectedPilFramesNums)
    for log in (w.ui.pilLogIntCheckBox.isChecked(), not w.ui.pilLogIntCheckBox.isChecked()):
        w.ui.pilLogIntCheckBox.setChecked(log)
        cache = _coloured(w, qapp)                                       # the idle colouring runs
        assert sorted(cache['frames']) == sorted(frames)
        w.pilMovieShowFrame(2)
        im = _image_axes(w)[0].images[0]
        assert im._lss_colours is cache['frames'][frames[2]]             # worked out before the step
        assert np.array_equal(im._lss_colours, im.to_rgba(im.get_array(), bytes=True))
        assert np.array_equal(np.asarray(im.get_array()), w.pilDisplayData(frames)[frames[2]])   # values kept
        assert im._lss_current() is not None                             # made with the norm and map in use
        c.draw()
        c.draw()
        assert np.array_equal(_pixels(c), _from_values(c, im)), log
    colours = im._lss_colours                                            # and the draw does use them:
    im._lss_colours = np.full_like(colours, 255)                         # white colours, a white frame
    c.draw()
    white = _pixels(c)
    im._lss_colours = colours
    assert not np.array_equal(white, _from_values(c, im))
    assert recorder.exceptions == []


def test_a_new_colour_scale_recolours_the_frames(loaded, qapp, recorder):
    """A slider moved while the movie is on (the limits change, nothing is redrawn but the colours): the frame's
    colours are dropped at once, and the next step and the idle colouring use the new limits."""
    w = loaded
    c = _paused_movie(w, qapp)
    qapp.processEvents()
    im = _image_axes(w)[0].images[0]
    before = w.pilColourCache()['key']
    s = w.ui.pilMaxHorizontalSlider
    s.blockSignals(True)
    s.setValue((s.minimum() + s.value()) // 2)
    s.blockSignals(False)
    w.pilSlidersLive()
    assert im._lss_colours is not None and im._lss_current() is None      # drawn from its values meanwhile
    w.pilMovieShowFrame(3)
    assert w.pilColourCache()['key'] != before
    assert np.array_equal(im._lss_colours, im.to_rgba(im.get_array(), bytes=True))
    c.draw()
    c.draw()
    assert np.array_equal(_pixels(c), _from_values(c, im))
    assert len(_coloured(w, qapp)['frames']) == len(w.selectedPilFramesNums)
    assert recorder.exceptions == []


def test_frame_colours_kept_within_their_budget(loaded, qapp, recorder):
    """Beyond PIL_COLOUR_BUDGET a frame is colour-mapped at its step and not kept."""
    w = loaded
    _paused_movie(w, qapp)
    frames = list(w.selectedPilFramesNums)
    one = 4 * w.pilDisplayData(frames)[frames[0]].size
    w.PIL_COLOUR_BUDGET = one
    w._pilColours = None
    w.pilPrecolour()
    assert w.pilColourCache()['bytes'] == one and len(w.pilColourCache()['frames']) == 1
    w.pilMovieShowFrame(5)
    im = _image_axes(w)[0].images[0]
    assert im._lss_colours is not None and frames[5] not in w.pilColourCache()['frames']
    assert recorder.exceptions == []


def test_tiles_label_the_outer_tiles(loaded, qapp, recorder):
    """#415: tiles that show the same ranges keep the axis names and tick labels on the outer tiles only, as shared
    axes do; tiles of different ranges keep every tick label."""
    w = loaded
    w.ui.pilViewComboBox.setCurrentIndex(w.ui.pilViewComboBox.findData('tiles4'))
    _all_of_scan_1(w, qapp)
    axs = _image_axes(w)
    assert w.pilMode == 'tiles' and len(axs) == 4                        # 2 x 2

    def shown(ax):
        return (ax.get_xlabel(), ax.get_ylabel(), ax.xaxis.get_major_ticks()[0].label1.get_visible(),
                ax.yaxis.get_major_ticks()[0].label1.get_visible())
    assert [shown(ax) for ax in axs] == [('', 'Pixel Y', False, True), ('', '', False, False),
                                         ('Pixel X', 'Pixel Y', True, True), ('Pixel X', '', True, False)]
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Q'))
    qapp.processEvents()
    axs = _image_axes(w)
    assert len({tuple(ax.get_ylim()) for ax in axs}) > 1                 # each frame its own Qz: ranges differ
    assert [shown(ax)[2:] for ax in axs] == [(True, True)] * 4
    assert [bool(shown(ax)[0]) for ax in axs] == [False, False, True, True]
    assert recorder.exceptions == []
