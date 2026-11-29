"""#213: Help > Error contributions, the Reflectivity tab: on NX school scans 6-9 by default, on the loaded file's
Ref Patch when one is on show; its numbers are lss_core.error_budget's."""
import os

import numpy as np
import pytest

import sweep
import errorwindow

pytestmark = pytest.mark.gui


@pytest.mark.skipif(not os.path.exists(errorwindow.NX), reason='NX_school data not present')
def test_nx_example(window, qapp, recorder):
    from lss_core import error_budget as eb
    w = window
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    assert page.exampleComboBox.currentData() == 'nx'
    b = page.breakdown
    assert b is not None and len(b.qz) > 50
    # the parts add up to the total, as the core promises
    tot = np.sqrt(sum(b.parts[n] ** 2 for n in eb.PARTS))
    assert np.allclose(tot, b.sigma_total, rtol=1e-9)
    (plo, phi), ex, mon = page.numbers(b)
    assert plo < 0.4 and phi > 0.8                       # main man's NX note: 33-88 % above the first join
    assert ex == pytest.approx((1.12 ** 2 - 1) / 1.12 ** 2, abs=0.01)
    assert mon == pytest.approx(4e-4, rel=0.3)
    assert 'Patch factors' in page.summaryLabel.text()
    fig = page.partsWidget.canvas.figure
    ax = fig.axes[0]
    labels = [l.get_label() for l in ax.lines]
    assert 'total error bar' in labels and eb.LABELS['patch'] in labels
    styles = {(l.get_linestyle(), l.get_marker()) for l in ax.lines if l.get_label() in eb.LABELS.values()}
    present = [n for n in eb.PARTS if np.any(b.parts[n] > 0)]       # between_scans is zero unless asked for (#218)
    assert len(styles) == len(present) >= 5              # each part its own line style and marker, not colour alone
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert all(eb.LABELS[n] in legend for n in present) and 'total error bar (√diag C)' in legend
    assert [t.get_text() for t in ax.texts if t.get_text().startswith('S')] == ['S6', 'S7', 'S8', 'S9']
    # hover: every part's value at the Qz under the mouse
    from matplotlib.backend_bases import MouseEvent
    canvas = page.partsWidget.canvas
    px, py = ax.transData.transform((0.1, 1e-3))
    page.hover(MouseEvent('motion_notify_event', canvas, px, py))
    from PyQt5.QtWidgets import QToolTip
    assert 'Qz 0.1' in QToolTip.text() and eb.LABELS['monitor'] in QToolTip.text()
    assert all(page.table.item(i, 3).text() for i in range(page.table.rowCount()))
    fax = page.frameWidget.canvas.figure.axes[0]
    assert len(fax.patches) == 3 and 'net' in fax.get_title()
    assert w.errorWindow.tabs.count() == 4 and not w.errorWindow.tabs.isTabEnabled(1)
    assert recorder.exceptions == []


def test_loaded_ref_patch_and_none(loaded, qapp, recorder):
    """No patch yet: the loaded choice says so. After Ref Patch: the window opens on the loaded file's result."""
    w = loaded
    w.directory = w.directory
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    page = w.errorWindow.reflectivity
    page.exampleComboBox.setCurrentIndex(1)
    qapp.processEvents()
    assert page.breakdown is None and 'no Ref Patch on show' in page.summaryLabel.text()
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    sweep._select_scans(w, qapp, [0, 1])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    assert w.loadedReflectivityForErrors() is not None
    page.exampleComboBox.setCurrentIndex(0)
    w.actionErrorContributions.trigger()
    qapp.processEvents()
    assert page.exampleComboBox.currentData() == 'loaded' and page.breakdown is not None
    assert 'Ref Patch on show' in page.partsWidget.canvas.figure.axes[0].get_title()
    assert recorder.exceptions == []
