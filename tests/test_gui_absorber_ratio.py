"""The absorber-ratio fit (calabsrat): the curve drawn over an absorber scan's points is the fitted model, with the
fitted fp[0] in its dead-time term, not the initial guess par[0] (defect 13, PHYSICS_ISSUES P17, #472)."""
import numpy as np
import pytest
from PyQt5.QtWidgets import QDialog

import sweep

pytestmark = pytest.mark.gui

A, B, TAU = 2.0e9, 1.6, 5.0e-11       # rate with no absorber, ratio per absorber, dead time: A*TAU = 0.1


def test_the_drawn_absorber_ratio_curve_is_the_fitted_model(loaded, qapp, recorder):
    w = loaded
    sweep._select_scans(w, qapp, [0])                   # fills the Y column box with the scan's counters
    k = w.selectedScanNums[0]
    x = np.arange(8, dtype=float)                       # absorber numbers
    seconds = np.full(x.size, 2.0)
    monc = np.full(x.size, 1.0e5)                      # constant: the fit's monitor scaling is then 1
    rate = A / B**x * np.exp(-A * TAU / B**x)           # the model calabsrat fits, noiseless
    ycol = str(w.ui.spYComboBox.currentText())
    assert ycol and ycol not in ('Monc', 'Seconds', 'Absorber')
    w.specData[k] = dict(w.specData[k], ScanVar=['Absorber'], Absorber=x, Monc=monc, Seconds=seconds,
                         **{ycol: rate * seconds})
    w.selectedScanNums = [k]
    w.calabsrat()
    qapp.processEvents()
    d = [c for c in w.findChildren(QDialog) if hasattr(c, 'absRatplotWidget')][-1]
    points, curve = d.absRatplotWidget.canvas.ax.lines[:2]
    assert np.allclose(points.get_ydata(), rate, rtol=1e-9)
    assert float(d.absRatAbsLineEdit.text()) == pytest.approx(B, rel=1e-6)    # the fit itself was always right
    # the curve is the fitted model at the points; with par[0] = 1e10 in its dead-time term it was off by
    # exp(-(1e10 - A) * TAU / B**x), a factor 0.67 at no absorber
    assert np.allclose(curve.get_ydata(), rate, rtol=1e-6)
    assert recorder.exceptions == []
