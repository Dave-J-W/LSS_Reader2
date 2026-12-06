"""#478: a scan whose detector is Monc (its last column) starts with Normalize unticked on SpecPlot, so Y1 is the
raw Monc and not Monc / Monc = 1. The user can tick it again; a normal scan keeps Normalize ticked. Display only."""
import numpy as np
import pytest

import sweep
import synth

pytestmark = pytest.mark.gui

X = np.linspace(-1, 1, 5)
MONC = np.array([1.0e5, 1.1e5, 1.2e5, 1.3e5, 1.4e5])


def _spec(tmp_path):
    monc_last = np.column_stack([X, X * 0 + 1, MONC])
    normal = np.column_stack([X, MONC, X * 0 + 400])
    text = [synth.spec_scan(1, 'm', ['sh', 'Seconds', 'Monc'], monc_last, command='ascan sh -1 1 4 1', image=False),
            synth.spec_scan(2, 'm', ['sh', 'Monc', 'Apex2'], normal, command='ascan sh -1 1 4 1', image=False)]
    return synth.write_spec(str(tmp_path / 'm'), text)


def _drawn(w):
    c = w.ui.specPlotMplWidget.canvas.ax.containers[0]
    return np.asarray(c.lines[0].get_ydata(), float)


@pytest.fixture
def two(window, qapp, tmp_path):
    window.openSpecFile(fname=_spec(tmp_path))
    window.directory = str(tmp_path)
    qapp.processEvents()
    return window


def test_monc_detector_starts_unnormalised_and_the_user_can_tick(two, qapp, recorder):
    w = two
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    qapp.processEvents()
    assert w.ui.spYComboBox.currentText() == 'Monc' and w.ui.spNComboBox.currentText() == 'Monc'
    assert not w.ui.spNCheckBox.isChecked()
    assert np.allclose(_drawn(w), MONC)                      # the raw Monc
    w.ui.spNCheckBox.setChecked(True)
    qapp.processEvents()
    assert np.allclose(_drawn(w), 1.0)                       # Monc / Monc
    w.ui.spXComboBox.setCurrentIndex(w.ui.spXComboBox.findText('Seconds'))
    w.ui.spXComboBox.setCurrentIndex(w.ui.spXComboBox.findText('sh'))
    qapp.processEvents()
    assert w.ui.spNCheckBox.isChecked() and np.allclose(_drawn(w), 1.0)   # a replot keeps the tick
    assert recorder.exceptions == []


def test_a_normal_scan_stays_normalised(two, qapp, recorder):
    w = two
    sweep._select_scans(w, qapp, [w.scanRow(2)])
    qapp.processEvents()
    assert w.ui.spYComboBox.currentText() == 'Apex2' and w.ui.spNCheckBox.isChecked()
    assert np.allclose(_drawn(w), 400.0 / MONC)
    # after a Monc scan the automatic untick is undone; the user's own untick is not
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    qapp.processEvents()
    assert not w.ui.spNCheckBox.isChecked()
    sweep._select_scans(w, qapp, [w.scanRow(2)])
    qapp.processEvents()
    assert w.ui.spNCheckBox.isChecked()
    w.ui.spNCheckBox.setChecked(False)
    sweep._select_scans(w, qapp, [w.scanRow(2)])
    qapp.processEvents()
    assert not w.ui.spNCheckBox.isChecked()
    assert recorder.exceptions == []


def test_the_export_writes_the_raw_monc_of_a_monc_detector_scan(two, qapp, recorder, tmp_path):
    # the saved numbers (#478): before the change a Monc-detector scan was exported as Monc / Monc = 1
    w = two
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    qapp.processEvents()
    w.ui.spXComboBox.setCurrentIndex(w.ui.spXComboBox.findText('sh'))
    recorder.save_name = str(tmp_path / 'raw')
    w.ui.spExportPushButton.click()
    qapp.processEvents()
    d = np.loadtxt(str(tmp_path / 'raw_1_sh_Monc.txt'))
    assert d[:, 1] == pytest.approx(MONC)
    w.ui.spNCheckBox.setChecked(True)
    recorder.save_name = str(tmp_path / 'ratio')
    w.ui.spExportPushButton.click()
    qapp.processEvents()
    d = np.loadtxt(str(tmp_path / 'ratio_1_sh_Monc_Monc.txt'))
    assert d[:, 1] == pytest.approx(1.0)
    assert recorder.exceptions == []
