"""F60 (the owner, 2026-11-18: "offer the reductions that fit the selected scans"; #336): a "next step" button under
the scan list names the reduction that fits the selected series and does what that reduction's button does; it
is hidden when the kind is unknown or mixed, and nothing runs by itself."""
import os

import pytest

import sweep
import synth

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def _rows(w, scans):
    lw = w.ui.scanListWidget
    from mainwindow import itemScan
    return [r for r in range(lw.count()) if itemScan(lw.item(r)) in set(scans)]


def test_a_reflectivity_series_is_offered_ref_patch(loaded, qapp, recorder, tmp_path):
    w = loaded
    w.directory = str(tmp_path)
    b = w.nextStepPushButton
    assert not b.isVisible() and not b.isVisibleTo(w)                       # nothing selected: no offer
    sweep._select_scans(w, qapp, _rows(w, [1, 2]))
    assert b.isVisibleTo(w) and b.text() == '▸ Ref Patch   S# 1-2'
    tip = b.toolTip()
    assert 'reflectivity series' in tip and 'guessed by the reader' in tip and 'nothing runs by itself' in tip
    pressed = []
    w.ui.pilRefPatchPushButton.clicked.connect(lambda *_: pressed.append('ref patch'))
    sweep._select_images(w, qapp)
    b.click()
    qapp.processEvents()
    assert pressed == ['ref patch'] and getattr(w, 'uirefpatch', None) is not None     # what Ref Patch does
    w.uirefpatch.close()
    assert recorder.exceptions == []


def test_a_burn_scan_is_offered_the_burn_test_and_a_mixed_selection_nothing(window, qapp, recorder, tmp_path):
    w = window
    w.openSpecFile(fname=synth.make_burn_dataset(tmp_path / 'burn'))
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, _rows(w, [1]))
    b = w.nextStepPushButton
    assert b.isVisibleTo(w) and b.text().startswith('▸ Burn test') and 'burn series' in b.toolTip()
    w.selectedScanNums = []
    w.updateNextStep()
    assert not b.isVisibleTo(w)
    assert recorder.exceptions == []


@needs_nx
def test_the_nx_series_are_offered_their_reductions(window, qapp, recorder, tmp_path):
    w = window
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    b = w.nextStepPushButton
    sweep._select_scans(w, qapp, _rows(w, [6, 7, 8, 9]))
    assert b.text() == '▸ Ref Patch   S# 6-9' and b.isEnabled()
    sweep._select_scans(w, qapp, _rows(w, [11]))
    assert b.text() == '▸ GID Patch   S# 11'
    sweep._select_scans(w, qapp, _rows(w, [6, 11]))                       # two kinds: no offer
    assert not b.isVisibleTo(w)
    assert recorder.exceptions == []
