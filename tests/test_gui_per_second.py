"""F20 (#192): "per s" on the SPEC plot (counters / Seconds; Monc in photons/s
with "/ photon"), and in the ROI close-ups (raw counts / Seconds). Display
only: per monitor count stays the default."""
import os

import numpy as np
import pytest

import sweep
from lss_core import absorbers, display, rates

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


@pytest.fixture
def nx6(window, qapp, tmp_path):
    if not os.path.exists(NX):
        pytest.skip('NX_school data not present')
    w = window
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, [w.scanRow(6)])
    qapp.processEvents()
    return w


def _drawn(w):
    ax = w.ui.specPlotMplWidget.canvas.ax
    c = ax.containers[0]
    y = np.asarray(c.lines[0].get_ydata(), float)
    seg = c.lines[2][0].get_segments()
    yerr = np.array([(s[1][1] - s[0][1]) / 2.0 for s in seg])
    return y, yerr, ax.get_ylabel()


def test_nx_scan_6_pilatus_counter_per_second(nx6, qapp, recorder):
    w = nx6
    w.ui.spYComboBox.setCurrentIndex(w.ui.spYComboBox.findText('Pil300K'))
    w.ui.spNCheckBox.setChecked(False)
    qapp.processEvents()
    assert not w.spPerSecondCheckBox.isChecked()                                 # off by default
    w.spPerSecondCheckBox.setChecked(True)
    qapp.processEvents()
    n = np.asarray(w.specData[6]['Pil300K'], float)
    t = np.asarray(w.specData[6]['Seconds'], float)
    y, yerr, label = _drawn(w)
    assert np.allclose(y, n / t, rtol=0, atol=0)                                 # exactly N / Seconds
    assert np.allclose(yerr, np.sqrt(n) / t, rtol=1e-9)
    assert label == 'Pil300K (counts/s)'
    # #292 (the owner, 2026-11-30): per s never changes Normalize. Normalize by a monitor divides the time out,
    # so per s is greyed out and shown ticked; the user's own setting comes back when Normalize is unticked
    box = w.spPerSecondCheckBox
    w.ui.spNCheckBox.setChecked(True)
    qapp.processEvents()
    assert box.isChecked() and not box.isEnabled() and w.ui.spNCheckBox.isChecked()
    m = np.asarray(w.specData[6][w.ui.spNComboBox.currentText()], float)
    assert w.specPar[6]['MoncGain'] is not None and w.monitorGainFactor(6, 'Monc') == 1.0     # 5 uA/V
    assert np.allclose(_drawn(w)[0], n / m) and _drawn(w)[2] == 'Pil300K / Monc (gain-corrected)'
    w.ui.spNCheckBox.setChecked(False)
    qapp.processEvents()
    assert box.isChecked() and box.isEnabled() and np.allclose(_drawn(w)[0], n / t)
    box.setChecked(False)
    w.ui.spNCheckBox.setChecked(True)
    w.ui.spNCheckBox.setChecked(False)
    qapp.processEvents()
    assert not box.isChecked() and not w.ui.spNCheckBox.isChecked() and _drawn(w)[2] == 'Pil300K'
    # normalised by a position (L), time is not divided out: per s applies, the rate over L
    box.setChecked(True)
    w.ui.spNComboBox.setCurrentIndex(w.ui.spNComboBox.findText('L'))
    w.ui.spNCheckBox.setChecked(True)
    qapp.processEvents()
    lv = np.asarray(w.specData[6]['L'], float)
    assert box.isEnabled() and np.allclose(_drawn(w)[0], n / t / lv) and _drawn(w)[2] == 'Pil300K / L (counts/s)'
    assert w.ui.spNCheckBox.isChecked()
    assert recorder.exceptions == []


def test_nx_monc_in_photons_per_second_with_per_photon(nx6, qapp, recorder):
    w = nx6
    w.ui.spYComboBox.setCurrentIndex(w.ui.spYComboBox.findText('Monc'))
    w.ui.spNCheckBox.setChecked(False)            # per s applies when Normalize does not divide the time out
    w.spPerSecondCheckBox.setChecked(True)
    qapp.processEvents()
    m = np.asarray(w.specData[6]['Monc'], float)
    t = np.asarray(w.specData[6]['Seconds'], float)
    assert _drawn(w)[2] == 'Monc (counts/s)' and np.allclose(_drawn(w)[0], m / t)
    w.ui.spNComboBox.setCurrentIndex(w.ui.spNComboBox.findText('Monc Photons'))  # F54: per incident photon (#292)
    qapp.processEvents()
    spar = w.specPar[6]
    want = rates.monitor_photons_per_second(m, t, absorbers.energy_kev(spar['Wavelength']), spar['MoncGain'])
    y, yerr, label = _drawn(w)
    assert label == 'Monc (photons/s)'
    assert np.allclose(y, want[0], rtol=1e-12) and np.allclose(yerr, want[1], rtol=1e-9)
    assert np.all(y > 1e8)                                                       # an incident flux, not counts
    assert recorder.exceptions == []


def test_roi_panels_per_second(loaded, qapp, recorder):
    """The close-ups' per s box (shared by both tabs): the numbers become the raw counts in the boxes over
    the frame's Seconds; × Seconds / Monc they are the per-Monc sums shown before."""
    w = loaded
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()
    w.pilMovieShowFrame(2)
    qapp.processEvents()
    v = w.pilRoi.view
    assert '/s' not in w.ui.pilRoiNumbersLabel.text()
    w.ui.pilRoiPerSecondCheckBox.setChecked(True)
    qapp.processEvents()
    assert w.ui.refRoiPerSecondCheckBox.isChecked() and w.refRoi.per_s               # one setting, both tabs
    i = v['frame']
    t = w.pilSeconds(i)
    want = display.roi_rates([w.pilData[i]], [w.pilErrorData[i]], [t], v['boxes'])
    assert w.pilRoi.view['rates'] == want
    assert w.ui.pilRoiNumbersLabel.text() == display.roi_numbers_text(want, ' /s')
    for k in (0, 2, 4):
        assert want[k] * t / w.pilMonc[i] == pytest.approx(v['sums'][k], rel=1e-9)
    assert 'Per s' in w.ui.pilRoiNumbersLabel.toolTip()
    w.ui.refRoiPerSecondCheckBox.setChecked(False)
    qapp.processEvents()
    assert not w.ui.pilRoiPerSecondCheckBox.isChecked() and '/s' not in w.ui.pilRoiNumbersLabel.text()
    assert recorder.exceptions == []
