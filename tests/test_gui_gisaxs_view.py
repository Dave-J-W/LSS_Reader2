"""GISAXS on its own image panel (#465 plan 2, task 3): one frame of the synthetic beamtime, shown by Show GISAXS on
the stack's GISAXS page; its map, scale, readout, Fit all and Save image..., and the wait text of the GID patch."""
import numpy as np
import pytest

import panelpix
import sweep
from lss_core import display

pytestmark = pytest.mark.gui


def _gisaxs(w, qapp, typed=None):
    sweep._select_scans(w, qapp, [1])
    sweep._select_images(w, qapp, [0])
    w.flushPendingSelection()
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    if typed:
        typed()                                          # set after the frames' own scale is filled in
    i = w.ui.gisaxsComboBox.findText('Show GISAXS')
    w.ui.gisaxsComboBox.setCurrentIndex(i)
    w.ui.gisaxsComboBox.activated.emit(i)
    qapp.processEvents()
    return w.ui.pilGisaxsPanel


def test_the_stack_has_a_gisaxs_page_and_a_wait_page(window, recorder):
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QLabel
    from views.image import ImagePanel
    w = window
    assert isinstance(w.pilGisaxs, ImagePanel) and w.ui.pilGisaxsPanel is w.pilGisaxs
    assert w.ui.pilStack.indexOf(w.pilGisaxs) >= 0
    lab = w.ui.pilWaitLabel
    assert isinstance(lab, QLabel) and w.ui.pilStack.indexOf(lab) >= 0 and lab.wordWrap()
    assert lab.alignment() & Qt.AlignHCenter
    assert recorder.exceptions == []


def test_gisaxs_is_shown_on_its_page_as_the_numbers_are(loaded, qapp, recorder):
    w = loaded
    P = _gisaxs(w, qapp)
    assert recorder.exceptions == []
    assert w.ui.pilStack.currentWidget() is P and w.pilGISAXSshow == 1
    s = P.state()
    f = s['frames'][0]
    assert s['tiles'] == 1 and np.array_equal(f['data'], w.pilDataBin)
    assert f['extent'] == pytest.approx((w.pilXbin[0][0], w.pilXbin[0][-1], w.pilYbin[0][0], w.pilYbin[-1][0]))
    assert f['title'] == 'GISAXS'
    assert 'Q' in f['xlabel'] and 'Q' in f['ylabel']
    log = w.ui.pilLogIntCheckBox.checkState() != 0
    sc = s['scale']
    assert bool(sc['log']) == log
    vmin, vmax = display.safe_limits(float(w.ui.pilMinLineEdit.text()), float(w.ui.pilMaxLineEdit.text()), log)
    assert (sc['vmin'], sc['vmax']) == pytest.approx((vmin, vmax))
    assert sc['cmap'] == str(w.ui.pilCMapComboBox.currentText())


def test_the_typed_limits_and_the_log_box_reach_the_panel(loaded, qapp, recorder):
    w = loaded
    def typed():
        w.ui.pilLogIntCheckBox.setChecked(False)
        w.ui.pilMinLineEdit.setText('0.5')
        w.ui.pilMaxLineEdit.setText('7')
    P = _gisaxs(w, qapp, typed)
    sc = P.state()['scale']
    assert not sc['log'] and (sc['vmin'], sc['vmax']) == pytest.approx((0.5, 7.0))
    assert recorder.exceptions == []


def test_log_and_the_colour_map_changed_while_gisaxs_is_shown(loaded, qapp, recorder):
    """#465 plan 2 (Task 3's review): Log Int and the colour map, changed with GISAXS on screen, redraw GISAXS on its
    panel with the new scale and map (not the frames), and the map itself stays the same numbers."""
    w = loaded
    P = _gisaxs(w, qapp)
    data = np.array(P.state()['frames'][0]['data'])
    log = w.ui.pilLogIntCheckBox.isChecked()
    w.ui.pilLogIntCheckBox.setChecked(not log)
    qapp.processEvents()
    s = P.state()
    assert w.ui.pilStack.currentWidget() is P and w.pilGISAXSshow == 1
    assert bool(s['scale']['log']) == (not log)
    assert np.array_equal(s['frames'][0]['data'], data, equal_nan=True)
    vmin, vmax = display.safe_limits(float(w.ui.pilMinLineEdit.text()), float(w.ui.pilMaxLineEdit.text()), not log)
    assert (s['scale']['vmin'], s['scale']['vmax']) == pytest.approx((vmin, vmax))
    box = w.ui.pilCMapComboBox
    other = next(box.itemText(i) for i in range(box.count()) if box.itemText(i) != s['scale']['cmap'])
    box.setCurrentIndex(box.findText(other))
    qapp.processEvents()
    s = P.state()
    assert w.ui.pilStack.currentWidget() is P and s['scale']['cmap'] == display.map_name(other)
    assert bool(s['scale']['log']) == (not log)
    assert np.array_equal(s['frames'][0]['data'], data, equal_nan=True)
    assert recorder.exceptions == []


def test_fit_all_on_the_gisaxs_page_shows_the_whole_map(loaded, qapp, recorder):
    w = loaded
    w.resize(1600, 1000)
    P = _gisaxs(w, qapp)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    P.set_view_range(((x0 + 0.3 * (x1 - x0), x0 + 0.6 * (x1 - x0)), (y0 + 0.3 * (y1 - y0), y0 + 0.6 * (y1 - y0))))
    zoomed = np.ravel(P.view_range(0))
    w.ui.pilFitAllPushButton.click()
    whole = np.ravel(P.view_range(0))
    assert whole[1] - whole[0] > zoomed[1] - zoomed[0] and whole[0] <= x0 + 1e-9 + 0.05 * (x1 - x0)
    assert w.ui.pilStack.currentWidget() is P
    assert w.pilDisplay.get('zoom') is None             # the frames' remembered zoom is not the GISAXS panel's
    assert recorder.exceptions == []


def test_save_image_on_the_gisaxs_page_saves_the_panel(loaded, qapp, recorder, tmp_path, monkeypatch):
    from views import image_save
    w = loaded
    P = _gisaxs(w, qapp)
    made = []
    real = image_save.figure_for
    monkeypatch.setattr(image_save, 'figure_for', lambda st, *a, **k: (made.append(real(st, *a, **k)), made[-1])[1])
    recorder.save_name = str(tmp_path / 'gisaxs.png')
    w.ui.pilSaveImagePushButton.click()
    assert (tmp_path / 'gisaxs.png').stat().st_size > 1000
    assert len(made) == 1 and len(made[0].axes[0].images) == 1
    assert np.array_equal(P.state()['frames'][0]['data'], w.pilDataBin)
    assert recorder.exceptions == []


def test_the_cursor_over_gisaxs_reads_the_pixel(loaded, qapp, recorder):
    w = loaded
    P = _gisaxs(w, qapp)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    x, y = x0 + 0.5 * (x1 - x0), y0 + 0.5 * (y1 - y0)
    v = P.value_at(0, x, y)
    assert v is not None
    P.cursor.emit(0, x, y, v)
    assert w.ui.pilCursorLabel.text() == w.xyzformat % (x, y, v)
    P.cursor.emit(-1, float('nan'), float('nan'), None)
    assert w.ui.pilCursorLabel.text() == ''
    assert recorder.exceptions == []


def test_a_wheel_zoom_of_the_gisaxs_panel_is_not_the_frames_zoom(loaded, qapp, recorder):
    w = loaded
    w.resize(1600, 1000)
    P = _gisaxs(w, qapp)
    x0, x1, y0, y1 = P.state()['frames'][0]['extent']
    panelpix.wheel(P, 0, x0 + 0.5 * (x1 - x0), y0 + 0.5 * (y1 - y0), notches=2)
    P.flush_report()
    assert w.pilDisplay.get('zoom') is None
    assert recorder.exceptions == []


def test_the_smoothing_preference_reaches_the_gisaxs_panel(loaded, qapp, recorder):
    w = loaded
    P = _gisaxs(w, qapp)
    assert P._interp['screen'] == 'nearest'
    w.setMapPreference('map_display', 'smooth')
    assert P._interp['screen'] == 'bicubic'
    w.setMapPreference('map_export', 'smooth')
    assert P.state()['interpolation'] == 'bicubic'
    assert recorder.exceptions == []
