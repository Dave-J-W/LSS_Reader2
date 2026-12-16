"""#712 (the owner's report, 2026-12-16): a click on one reflectivity scan selects its whole series, and every frame
of every selected scan must then be selected too, so that Ref Patch reduces all of them, not only the first frame.
The synthetic data set's scans 1 and 2 are one reflectivity series (tests/synth.py: 9 and 6 frames, overlapping in
one Qz)."""
import pytest

pytestmark = pytest.mark.gui


def _settle(qapp, n=20):
    for _ in range(n):
        qapp.processEvents()


def test_one_click_selects_the_series_with_all_its_frames_and_ref_patch_reduces_them(loaded, qapp, recorder,
                                                                                         tmp_path):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    w = loaded
    w.directory = str(tmp_path)
    w.show()
    _settle(qapp)
    lw, il = w.ui.scanListWidget, w.ui.imageListWidget
    assert w.seriesWholeCheckBox.isChecked()                      # the default (owner, F39)
    QTest.mouseClick(lw.viewport(), Qt.LeftButton, Qt.NoModifier, lw.visualItemRect(lw.item(w.scanRow(1))).center())
    _settle(qapp)
    assert sorted(w.selectedScanNums) == [1, 2]                     # the counterpart scan comes too
    assert w.ui.imageSelectAllCheckBox.isChecked()                  # Select All, ticked for a new selection (#295)
    per_scan = {n: w.pilScanNum.count(n) for n in (1, 2)}
    assert il.count() == sum(per_scan.values()) and min(per_scan.values()) > 1
    assert len(il.selectedItems()) == il.count()                    # every frame of both scans, selected
    assert len(w.selectedPilFramesNums) == il.count()               # and read
    w.ui.pilRefPatchPushButton.click()
    _settle(qapp)
    assert {k: len(v) for k, v in w.scanqzframe.items()} == per_scan  # the patch takes all of them
    d = w.uirefpatch
    for _ in range(5):
        if not d.isVisible():
            break
        d.nextPushButton.click()
        _settle(qapp)
    qzs = {round(float(q), 4) for q in w.pilFileQzs}
    assert len(w.refData) == len(qzs) > 2        # one point per Qz of every frame, frames at one Qz averaged
    assert recorder.exceptions == []
