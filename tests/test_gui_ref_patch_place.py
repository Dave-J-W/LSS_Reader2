"""#428 (owner, 2026-12-03): the Ref Patch window opens over the top right of the SpecPlot plot, larger than
before (720 × 620), so that the scan list and the plot's left part stay in view."""
import pytest
from PyQt5.QtCore import QPoint
from PyQt5.QtWidgets import QApplication

import sweep

pytestmark = pytest.mark.gui


def test_the_ref_patch_window_sits_top_right_and_is_larger(loaded, qapp, recorder):
    w = loaded
    w.resize(1600, 1000)
    w.show()
    qapp.processEvents()
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    d = w.uirefpatch
    assert d.isVisible()
    x, y, width, height = w.lastRefPatchPlace
    g = (QApplication.screenAt(QPoint(x, y)) or QApplication.primaryScreen()).availableGeometry()
    assert width >= min(960, g.width()) and height >= min(760, g.height())        # larger than 720 × 620
    host = w.ui.PlotWidget
    right = host.mapToGlobal(QPoint(host.width(), 0))
    if right.x() <= g.right() and right.x() - width >= g.left():                   # not pushed by the screen
        assert abs((x + width) - right.x()) <= 40 and abs(y - right.y()) <= 1
    d.cancelPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
