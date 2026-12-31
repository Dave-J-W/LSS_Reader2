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


# #712, the owner's answer of 2026-12-20: "Still happens, but not on first try. Try selecting the scans again or doing
# some other operation and trying again." The first selection works (above); these follow a later one.

def _click_scan(w, qapp, num):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    lw = w.ui.scanListWidget
    QTest.mouseClick(lw.viewport(), Qt.LeftButton, Qt.NoModifier, lw.visualItemRect(lw.item(w.scanRow(num))).center())
    _settle(qapp)


def _click_frame(w, qapp, row, modifier=None):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    il = w.ui.imageListWidget
    QTest.mouseClick(il.viewport(), Qt.LeftButton, modifier or Qt.NoModifier, il.visualItemRect(il.item(row)).center())
    _settle(qapp)
    w.flushPendingSelection()
    if modifier:                # let go, as a user does: Qt keeps a QTest click's modifier until a key is released,
        QTest.keyRelease(il.viewport(), Qt.Key_Control)    # and the next test in the process saw Ctrl held


def _ref_patch(w, qapp):
    w.flushPendingSelection()
    w.ui.pilRefPatchPushButton.click()
    _settle(qapp)
    d = getattr(w, 'uirefpatch', None)
    for _ in range(5):
        if d is None or not d.isVisible():
            break
        d.nextPushButton.click()
        _settle(qapp)
    return len(w.refData)


def _all_frames_selected_and_read(w):
    il = w.ui.imageListWidget
    return il.count() > 0 and len(il.selectedItems()) == il.count() == len(w.selectedPilFramesNums)


@pytest.fixture
def shown(loaded, qapp, tmp_path):
    w = loaded
    w.directory = str(tmp_path)
    w.show()
    _settle(qapp)
    return w


def test_a_click_on_one_frame_leaves_that_frame_selected(shown, qapp, recorder):
    """With "Select All" ticked, a click on one frame used to deselect every frame, the clicked one too (since #295
    ticked the box by default): the list showed none selected while that frame was read, and Ref Patch took it."""
    from PyQt5.QtCore import Qt
    w, il = shown, shown.ui.imageListWidget
    _click_scan(w, qapp, 1)
    _click_frame(w, qapp, 3)
    assert [il.row(it) for it in il.selectedItems()] == [3] == list(w.selectedPilFramesNums)
    assert not w.ui.imageSelectAllCheckBox.isChecked()
    _click_frame(w, qapp, 5, Qt.ControlModifier)                  # a Ctrl-click adds one, as the list does
    assert sorted(il.row(it) for it in il.selectedItems()) == [3, 5] == sorted(w.selectedPilFramesNums)
    assert recorder.exceptions == []


def test_a_second_click_on_a_scan_of_the_selected_series_keeps_the_series(shown, qapp, recorder):
    """A plain click on a scan of the series already selected used to select that scan alone: Qt changes such a
    selection when the button is released, after the press that marks the user's own selection had ended."""
    w = shown
    _click_scan(w, qapp, 1)
    first = _ref_patch(w, qapp)
    for num in (1, 2, 1):
        _click_scan(w, qapp, num)
        assert sorted(w.selectedScanNums) == [1, 2]
        assert _all_frames_selected_and_read(w)
        assert _ref_patch(w, qapp) == first > 2
    assert recorder.exceptions == []


def test_a_ctrl_click_still_takes_one_scan_out_of_the_series(shown, qapp):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    w, lw = shown, shown.ui.scanListWidget
    _click_scan(w, qapp, 1)
    QTest.mouseClick(lw.viewport(), Qt.LeftButton, Qt.ControlModifier, lw.visualItemRect(lw.item(w.scanRow(2))).center())
    _settle(qapp)
    QTest.keyRelease(lw.viewport(), Qt.Key_Control)                # Ctrl let go (see _click_frame)
    assert sorted(w.selectedScanNums) == [1]                       # scans removed stay removed


@pytest.mark.parametrize('between', ['a frame click', 'a frame click and Ref Patch', 'a stopped read',
                                     'another scan'])
def test_selecting_the_scans_again_selects_every_frame_again(shown, qapp, recorder, between):
    """After an operation that leaves part of the frames selected, a click on the scan already selected selects
    every frame again, as a new selection does (#295); before, it changed nothing and Ref Patch took the part."""
    w = shown
    w.seriesWholeCheckBox.setChecked(False)                     # one scan selected, so a click changes no scan
    _click_scan(w, qapp, 1)
    assert sorted(w.selectedScanNums) == [1]
    full = _ref_patch(w, qapp)
    if between == 'another scan':
        _click_scan(w, qapp, 3)
    elif between == 'a stopped read':
        w.pilKeepFramesRead([0])                                 # what Cancel during the frame read leaves (#592)
        assert len(w.ui.imageListWidget.selectedItems()) == 1
    else:
        _click_frame(w, qapp, 0)
        if between.endswith('Ref Patch'):
            assert _ref_patch(w, qapp) == 1                      # one frame chosen, one point: as asked
    _click_scan(w, qapp, 1)
    assert w.ui.imageSelectAllCheckBox.isChecked()
    assert _all_frames_selected_and_read(w)
    assert _ref_patch(w, qapp) == full > 2
    assert recorder.exceptions == []
