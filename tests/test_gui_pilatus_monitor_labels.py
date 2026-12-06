"""#433 (the owner, 2026-12-03): "Check that in the pilatus tab, when normalization by monitor is changed that the
plot is correct and the axis labels autocorrect to match as well." The frame on show is drawn again with the new
monitor mode (Monc; Monc with the gain correction; Monc Photons), its colour bar says what it is divided by, and a
line cut on show is made again with its axis label."""
import numpy as np
import pytest

import sweep
from lss_core import display
from test_monitor_gain import G200, _menu, pil   # noqa: F401  (pil: the fixture)

pytestmark = pytest.mark.gui


def _shown(w):
    return np.ma.getdata(w.pilFrames.state()['frames'][0]['data']).astype(float).copy()


def _label(w):
    return w.pilFrames.state()['scale']['unit']        # the colour bar's label


def test_the_frame_and_its_labels_follow_the_monitor_mode(window, qapp, recorder, pil, tmp_path):  # noqa: F811
    w = window
    w.openSpecFile(fname=pil)
    w.directory = str(tmp_path)
    _menu(w, w.normGainAction, False)                       # on by default since #292: off first
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, [0])
    w.ui.PlotWidget.setCurrentWidget(w.ui.pilatusTab)
    qapp.processEvents()
    off = _shown(w)
    assert _label(w) == display.units(False, 'Monc')
    _menu(w, w.normGainAction, True)                        # redraws the frame on show
    qapp.processEvents()
    assert _label(w) == display.units(False, 'Monc, gain-corrected')
    finite = np.isfinite(off) & (off > 0)
    assert _shown(w)[finite] == pytest.approx(off[finite] * G200, rel=1e-6)
    _menu(w, w.normPhotonsAction, True)
    qapp.processEvents()
    assert _label(w) == display.units(False, 'incident photon')
    assert not np.allclose(_shown(w)[finite], off[finite] * G200)
    assert w.ui.PlotWidget.currentWidget() is w.ui.pilatusTab               # the tab stays (it went to SpecPlot)
    _menu(w, w.normMoncAction, True)                        # photons off: back to Monc (with the gain)
    _menu(w, w.normGainAction, False)
    qapp.processEvents()
    assert _label(w) == display.units(False, 'Monc') and _shown(w)[finite] == pytest.approx(off[finite], rel=1e-6)
    assert recorder.exceptions == []


def test_a_line_cut_on_show_is_made_again(window, qapp, recorder, pil, tmp_path):  # noqa: F811
    w = window
    w.openSpecFile(fname=pil)
    w.directory = str(tmp_path)
    _menu(w, w.normGainAction, False)
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, [0])
    w.ui.pilCutDirComboBox.setCurrentIndex(2)
    w.ui.pilIntRangeLineEdit.setText('90:110')
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.cutAreaTab
    ax = w.ui.cutPlotMplWidget.canvas.ax
    assert ax.get_ylabel() == 'Intensity (counts / Monc)'
    before = {k: np.array(v) for k, v in w.cutData.items() if k >= 0}
    _menu(w, w.normGainAction, True)
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.cutAreaTab                # it stays where it was
    assert w.ui.cutPlotMplWidget.canvas.ax.get_ylabel() == 'Intensity (counts / Monc, gain-corrected)'
    for k, v in before.items():
        assert np.array(w.cutData[k])[:, 1] == pytest.approx(v[:, 1] * G200, rel=1e-9)
    assert recorder.exceptions == []
