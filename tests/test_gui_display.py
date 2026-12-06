"""The Pilatus frames display in the main window (F88 sticky display, F70
defaults; owner's answers of 2026-11-23, docs/gui/questions.md Q8, Q9,
Q-IMG-4, 8, 14). Synthetic data: scans 1-2 are reflectivity, 9 and 7 frames.

Before (image_display.md §1.2, measured): the zoom was lost on every redraw,
the colour limits came from the first frame's maximum (the direct beam),
jet and bicubic were the defaults, and Select All drew the first 10 frames."""
import json
import os

import numpy as np
import pytest

import panelpix
import sweep
from lss_core import display, preferences

pytestmark = pytest.mark.gui


def _vr(P, k=0):
    """Tile k's view, flat (x0, x1, y0, y1): pytest.approx refuses nested tuples."""
    return tuple(np.ravel(P.view_range(k)))


def _mapped(sc, data):
    """matplotlib's own colours of ``data`` on the scale ``sc`` (the panel's state), made without the panel."""
    return panelpix.mpl_colours(data, sc['log'], sc['vmin'], sc['vmax'], sc['cmap'])


def _one_frame(w, qapp, scan_row=0, frame=0):
    sweep._select_scans(w, qapp, [scan_row])
    sweep._select_images(w, qapp, [frame])
    w.flushPendingSelection()


def _zoom(w, x, y, box=True):
    """The user's zoom: a box drawn with the right mouse button (the Home view) or a pan (#465: the panel's
    user_zoom, which the window remembers and saves at once, as the release of the mouse did)."""
    w.pilFrames.user_zoom((tuple(x), tuple(y)), 'box' if box else 'drag')


def test_defaults_viridis_nearest_and_log_by_kind(loaded, qapp, recorder):
    w = loaded
    _one_frame(w, qapp)
    assert recorder.exceptions == []
    assert w.ui.pilCMapComboBox.currentText() == 'viridis'
    assert w.ui.pilCMapComboBox.findText('jet') >= 0                 # jet kept (Q-IMG-14)
    st = w.pilFrames.state()
    sc, f0 = st['scale'], st['frames'][0]
    assert st['interpolation'] == 'nearest'                           # Q-IMG-8
    assert w.pilKind == 'ref'                                         # an inferred reflectivity series
    assert w.ui.pilLogIntCheckBox.isChecked()                         # Q8: log for reflectivity
    assert sc['log'] and sc['vmin'] > 0
    assert sc['levels'] == pytest.approx((np.log10(sc['vmin']), np.log10(sc['vmax'])))
    assert f0['title'] == 'S# 1 pt 0'                                 # the point number, not the list row
    assert sc['unit'] == display.units() and sc['cmap'] == 'viridis'


def test_limits_are_robust_and_shared_by_the_selection(loaded, qapp, recorder):
    """Q8, Q-IMG-4: the top at the 99.999th percentile (the 99.9th until 2026-11-30, #300) of all selected frames per
    Monc, the direct beam left out; one norm for every tile."""
    w = loaded
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, [0, 4])
    w.flushPendingSelection()
    frames = [w.pilFrameNormalised(i)[0] for i in w.selectedPilFramesNums]
    masks = [w.pilBeamMask(j, f.shape) for j, f in enumerate(frames)]
    lo, hi = display.robust_limits(frames, True, masks, top=display.FRAME_TOP_PERCENTILE)
    P = w.pilFrames
    st = P.state()
    sc = st['scale']
    assert st['tiles'] == 2 and (sc['vmin'], sc['vmax']) == pytest.approx((lo, hi))
    assert all(np.array_equal(P.colours(k), _mapped(sc, st['frames'][k]['data'])) for k in range(2))   # each tile
    assert float(w.ui.pilMaxLineEdit.text()) == pytest.approx(hi, rel=1e-5)
    assert w.imageMax == pytest.approx(max(f.max() for f in frames))  # the sliders' end, per Monc
    assert recorder.exceptions == []


def test_zoom_survives_redraws_scans_and_settings(loaded, qapp, recorder):
    w = loaded
    _one_frame(w, qapp)
    P = w.pilFrames
    vb0 = P.viewbox(0)
    _zoom(w, (60.0, 120.0), (80.0, 140.0))
    w.ui.pilLogIntCheckBox.setChecked(False)                          # log off
    w.ui.pilCMapComboBox.setCurrentIndex(w.ui.pilCMapComboBox.findText('jet'))
    assert P.viewbox(0) is vb0                                        # the settings redraw in place
    assert _vr(P) == pytest.approx((60.0, 120.0, 80.0, 140.0))
    sweep._select_images(w, qapp, [3])                                # another frame
    w.flushPendingSelection()
    assert P.viewbox(0) is vb0                                        # redrawn in place
    assert _vr(P) == pytest.approx((60.0, 120.0, 80.0, 140.0))
    # another scan: Select All (on by default since 2026-11-30, #295) shows its frames as a movie first, in
    # axes of their own, then the one frame chosen; the zoom and the settings go along
    _one_frame(w, qapp, scan_row=1, frame=2)
    qapp.processEvents()
    assert _vr(P) == pytest.approx((60.0, 120.0, 80.0, 140.0))
    assert w.ui.pilCMapComboBox.currentText() == 'jet'
    assert not w.ui.pilLogIntCheckBox.isChecked()                     # the choice for reflectivity frames
    sc = P.state()['scale']
    assert not sc['log'] and sc['levels'] == pytest.approx((sc['vmin'], sc['vmax'])) and sc['cmap'] == 'jet'
    assert recorder.exceptions == []


def test_home_and_fit_all(loaded, qapp, recorder):
    w = loaded
    _one_frame(w, qapp)
    P = w.pilFrames
    full = _vr(P)
    _zoom(w, (60.0, 120.0), (80.0, 140.0))                            # a zoom box: the Home view
    _zoom(w, (70.0, 130.0), (90.0, 150.0), box=False)                 # then a pan
    w.ui.pilFitAllPushButton.click()
    assert _vr(P) == pytest.approx(full)
    w.ui.pilHomePushButton.click()
    assert _vr(P) == pytest.approx((60.0, 120.0, 80.0, 140.0))
    # pyqtgraph's own view controls are off (no menu's View All, no auto-range button): Fit all is the window's
    assert not P.viewbox(0).menuEnabled() and P._tiles[0].plot.buttonsHidden
    w.ui.pilFitAllPushButton.click()
    assert _vr(P) == pytest.approx(full) and w.pilDisplay['zoom'] is None
    for b in (w.ui.pilHomePushButton, w.ui.pilFitAllPushButton, w.ui.pilAutoScalePushButton):
        assert b.toolTip()
    assert recorder.exceptions == []


def test_zoom_follows_a_change_of_axes(loaded, qapp, recorder):
    """The zoom is kept on the same pixels when Axes changes Pixels -> Q -> Pixels."""
    w = loaded
    _one_frame(w, qapp)
    _zoom(w, (60.0, 120.0), (80.0, 140.0))
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Q'))
    P = w.pilFrames
    assert P.view_range(0)[1][1] < 1.0                                # now in 1/A
    w.ui.pilAxesComboBox.setCurrentIndex(w.ui.pilAxesComboBox.findText('Pixels'))
    assert _vr(P) == pytest.approx((60.0, 120.0, 80.0, 140.0))
    assert recorder.exceptions == []


def test_typed_limits_stick_until_auto_scale(loaded, qapp, recorder):
    w = loaded
    _one_frame(w, qapp)
    w.ui.pilMinLineEdit.setText('-2')                                 # a negative Min on a log scale
    w.ui.pilMaxLineEdit.setText('5e-3')
    w.ui.pilMaxLineEdit.returnPressed.emit()
    sc = w.pilFrames.state()['scale']
    assert sc['vmax'] == pytest.approx(5e-3) and 0 < sc['vmin'] < sc['vmax']   # never log10 of -2 (NaN)
    assert np.all(np.isfinite(sc['levels']))
    _one_frame(w, qapp, frame=5)
    assert w.pilFrames.state()['scale']['vmax'] == pytest.approx(5e-3)   # kept for the next frame
    w.ui.pilAutoScalePushButton.click()
    assert w.pilFrames.state()['scale']['vmax'] != pytest.approx(5e-3)
    assert recorder.exceptions == []


def test_sliders_run_from_the_smallest_to_the_largest_value(loaded, qapp, recorder):
    w = loaded
    _one_frame(w, qapp)
    w.ui.pilLogIntCheckBox.setChecked(False)
    s = w.ui.pilMaxHorizontalSlider
    s.setValue(100)
    s.sliderReleased.emit()
    assert float(w.ui.pilMaxLineEdit.text()) == pytest.approx(w.imageMax, rel=1e-5)
    w.ui.pilMinHorizontalSlider.setValue(0)
    w.ui.pilMinHorizontalSlider.sliderReleased.emit()
    assert float(w.ui.pilMinLineEdit.text()) == pytest.approx(w.imageMin, rel=1e-5)   # min included
    assert recorder.exceptions == []


def test_select_all_never_draws_more_than_six_tiles(loaded, qapp, recorder):
    w = loaded
    w.ui.pilViewComboBox.setCurrentIndex(w.ui.pilViewComboBox.findData('tiles6'))   # not the movie
    sweep._select_scans(w, qapp, [0])                                 # 9 frames
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    st = w.pilFrames.state()
    assert st['tiles'] == 6
    assert [f['title'] for f in st['frames']] == ['S# 1 pt %d' % p for p in display.sample(9, 6)]
    title = st['title']
    assert '6 of 9 shown (sampled)' in title
    assert title.startswith('sample   S# 1') and os.sep not in title        # the file name, not its path
    assert recorder.exceptions == []


def test_kept_between_sessions_and_reset_by_another_spec_file(window, dataset, qapp, recorder, tmp_path):
    import synth
    from mainwindow import MainWindow
    w = window
    w.openSpecFile(fname=dataset)
    w.directory = str(tmp_path)
    _one_frame(w, qapp)
    _zoom(w, (60.0, 120.0), (80.0, 140.0))
    w.ui.pilCMapComboBox.setCurrentIndex(w.ui.pilCMapComboBox.findText('magma'))
    stored = json.load(open(os.environ[preferences.ENV]))['pil_display']
    assert stored['cmap'] == 'magma' and stored['zoom']['x'] == [60.0, 120.0]
    assert stored['spec'] == os.path.abspath(dataset)
    w2 = MainWindow()                                                 # the next session
    w2.show()
    assert w2.ui.pilCMapComboBox.currentText() == 'magma'
    w2.openSpecFile(fname=dataset)                                    # the same file: kept
    w2.directory = str(tmp_path)
    _one_frame(w2, qapp)
    assert w2.pilFrames.view_range(0)[0] == pytest.approx((60.0, 120.0))
    other = synth.make_dataset(tmp_path / 'other')
    w2.openSpecFile(fname=other)                                      # another file: reset
    w2.directory = str(tmp_path)
    assert w2.ui.pilCMapComboBox.currentText() == 'viridis'
    _one_frame(w2, qapp)
    f0 = w2.pilFrames.state()['frames'][0]
    assert w2.pilFrames.view_range(0)[0] == pytest.approx(f0['extent'][:2])
    assert json.load(open(os.environ[preferences.ENV]))['pil_display'] == {'spec': os.path.abspath(other)}
    assert recorder.exceptions == []
