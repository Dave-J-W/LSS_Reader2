"""#300 (the owner, 2026-11-30), the Pilatus display:
- the default top of the colour scale about 100x higher on reflectivity frames (the 99.999th percentile);
- Home and Fit all (the view) apart from Auto scale and the new Full scale (the colour scale);
- the sliders redraw the image live, without a whole redraw, and the limits are kept on release;
- 'Pixel X'/'Pixel Y' labels;
- a real-space choice, last in Axes: millimetres from the direct beam (pixels × 0.172 mm)."""
import numpy as np
import pytest

import panelpix
import sweep
from lss_core import display

pytestmark = pytest.mark.gui


def _frame(w, qapp, scan_row=0, frame=0):
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    sweep._select_scans(w, qapp, [scan_row])
    sweep._select_images(w, qapp, [frame])
    w.flushPendingSelection()
    qapp.processEvents()


def test_the_default_top_is_about_100x_higher_on_a_bright_spot(loaded, qapp, recorder):
    w = loaded
    _frame(w, qapp)                                          # scan 1 point 0: a spot of 1e6 counts on 2
    i = w.selectedPilFramesNums[0]
    f = w.pilFrameNormalised(i)[0]
    m = w.pilBeamMask(0, f.shape)
    old = display.robust_limits([f], True, [m], top=display.TOP_PERCENTILE)[1]
    new = display.robust_limits([f], True, [m], top=display.FRAME_TOP_PERCENTILE)[1]
    assert w.pilFrames.state()['scale']['vmax'] == pytest.approx(new) and new >= 100 * old
    assert display.TOP_PERCENTILE == 99.9 and display.FRAME_TOP_PERCENTILE == 99.999   # the close-up keeps 99.9
    assert recorder.exceptions == []


def test_view_and_colour_buttons_are_apart_and_full_scale_spans_the_frames(loaded, qapp, recorder):
    w = loaded
    _frame(w, qapp)
    from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT
    row = w.ui.horizontalLayout_28
    assert row.indexOf(w.ui.pilAutoScalePushButton) >= 0 and row.indexOf(w.ui.pilFullScalePushButton) >= 0
    assert row.indexOf(w.ui.pilMaxLineEdit) < row.indexOf(w.ui.pilAutoScalePushButton)        # by the limits
    host = w.ui.pilViewHost
    assert host.isAncestorOf(w.ui.pilHomePushButton) and host.isAncestorOf(w.ui.pilFitAllPushButton)
    assert not host.isAncestorOf(w.ui.pilAutoScalePushButton) and not host.isAncestorOf(w.ui.pilFullScalePushButton)
    assert row.indexOf(w.ui.pilHomePushButton) < 0
    assert not host.findChildren(NavigationToolbar2QT)      # no toolbar in the view (#465 plan 2): Home is its own
    w.ui.pilFullScalePushButton.click()
    sc = w.pilFrames.state()['scale']
    assert (sc['vmin'], sc['vmax']) == pytest.approx(display.safe_limits(w.imageMin, w.imageMax, True))
    assert w.pilDisplay['limits'][w.pilKind] == pytest.approx([sc['vmin'], sc['vmax']])          # kept
    w.ui.pilAutoScalePushButton.click()
    assert w.pilKind not in w.pilDisplay.get('limits', {})
    assert all(b.toolTip() for b in (w.ui.pilFullScalePushButton, w.ui.pilAutoScalePushButton))
    assert recorder.exceptions == []


def test_the_sliders_redraw_live_and_keep_on_release(loaded, qapp, recorder, monkeypatch):
    w = loaded
    _frame(w, qapp)
    full = []
    real = w.pilDrawFrames
    monkeypatch.setattr(w, 'pilDrawFrames', lambda *a: (full.append(1), real(*a))[1])
    P = w.pilFrames
    view_before, tiles_before = np.ravel(P.view_range(0)), P.tiles()
    s = w.ui.pilMaxHorizontalSlider
    s.setSliderDown(True)
    s.setSliderPosition(40)                                  # a drag: sliderMoved
    w.pilSliderTimer.timeout.emit()                          # the coalesced live update, without waiting
    vmin, vmax = w.pilSliderValues()
    sc = P.state()['scale']
    assert (sc['vmin'], sc['vmax']) == pytest.approx((vmin, vmax)) and full == []    # no whole redraw while dragging
    assert sc['levels'] == pytest.approx((np.log10(vmin), np.log10(vmax)) if sc['log'] else (vmin, vmax))
    assert float(w.ui.pilMaxLineEdit.text()) == pytest.approx(vmax, rel=1e-5)
    assert np.ravel(P.view_range(0)) == pytest.approx(view_before) and P.tiles() == tiles_before   # only colours
    s.setSliderDown(False)                                   # released: kept for this kind of frame, redrawn
    qapp.processEvents()
    assert full and w.pilDisplay['limits'][w.pilKind][1] == pytest.approx(vmax, rel=1e-5)
    after, c = P.state(), P.colours(0)                       # as a whole redraw leaves it
    w.pilDrawFrames()
    assert panelpix.same(after, P.state()) and np.array_equal(c, P.colours(0))
    assert recorder.exceptions == []


def test_pixel_labels_and_the_real_space_axes(loaded, qapp, recorder):
    w = loaded
    _frame(w, qapp)
    f0 = w.pilFrames.state()['frames'][0]
    assert (f0['xlabel'], f0['ylabel']) == ('Pixel X', 'Pixel Y')
    box = w.ui.pilAxesComboBox
    assert box.itemText(box.count() - 1) == w.REAL_AXES
    box.setCurrentIndex(box.count() - 1)
    qapp.processEvents()
    f0 = w.pilFrames.state()['frames'][0]
    p = w.pilatus.pix_size
    x0, x1, y0, y1 = f0['extent']
    xc, yc = float(np.ravel(w.xcenter)[0]), float(np.ravel(w.ycenter)[0])
    assert (x0, x1) == pytest.approx(((0 - xc) * p, (w.pilatus.NCOLS - 1 - xc) * p))
    assert (y0, y1) == pytest.approx(((0 - yc) * p, (w.pilatus.NROWS - 1 - yc) * p))
    assert 'mm' in f0['xlabel'] and 'mm' in f0['ylabel'] and p == pytest.approx(0.172)
    assert (w.pilExt.x0[0], w.pilExt.x1[0]) == pytest.approx((x0, x1))
    assert w.cutAxes() == 'Pixels'                           # cuts stay in pixels in mm view
    assert recorder.exceptions == []
