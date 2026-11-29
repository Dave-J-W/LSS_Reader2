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
    ax = page.partsWidget.canvas.figure.axes[0]
    labels = [l.get_label() for l in ax.lines]
    assert 'total (√diag C)' in labels and eb.LABELS['patch'] in labels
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
