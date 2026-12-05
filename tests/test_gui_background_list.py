"""The Background list's Remove (#470, found by gidder on NX school, 2026-12-05).

Before the fix, Remove took the rows out of the list and nothing else: the frames on show kept the removed frame
subtracted until the scans were selected again, a GID map made then subtracted it while its script and recipe named
no background, and each remaining row used the frame of its old row number (the per-row records, ``bgpilData`` …
``bgPoints``, kept their old keys)."""
import os

import numpy as np
import pytest

NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_data', 'NX_school',
                  '2026sep', '20260923')


def _select(w, qapp, scans):
    import sweep
    sweep._select_scans(w, qapp, [w.scanRow(n) for n in scans])
    w.flushPendingSelection()
    qapp.processEvents()


@pytest.mark.gui
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_remove_reads_the_frames_again_and_each_row_keeps_its_frame(window, qapp, recorder, tmp_path):
    from lss_core import live
    from lss_core.experiment import Experiment
    import sweep
    w = window
    w.prefs['auto_save'] = False
    w.prefs['gid_background_patch'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    # frames 0 and 1 of scan 11 into the Background list, read as counts
    _select(w, qapp, (11,))
    sweep._select_images(w, qapp, [0, 1])
    qapp.processEvents()
    i0, i1 = w.selectedPilFramesNums
    p1 = int(w.pilFrameNum[i1])
    w.addBGImagestoList()
    lw = w.ui.backgroundListWidget
    assert lw.count() == 2 and w.bgPoints == {0: (11, int(w.pilFrameNum[i0])), 1: (11, p1)}
    shown_1 = lw.item(1).text()
    frame_1 = np.array(w.bgpilData[1], float)
    # all of scan 11 on show, as counts, then with row 0 (frame 0) subtracted
    _select(w, qapp, (11,))
    counts = {i: np.array(w.pilData[i], float) for i in w.selectedPilFramesNums}
    assert len(counts) == 41 and w.pilBgScale == {}
    lw.item(0).setSelected(True)
    qapp.processEvents()
    assert set(w.pilBgScale) == set(counts)                                  # read with frame 0 taken out

    w.ui.removePushButton.click()
    qapp.processEvents()

    # 1. nothing is selected in the list, so the frames on show are counts again
    assert lw.count() == 1 and lw.item(0).text() == shown_1 and lw.selectedItems() == []
    assert w.pilBgScale == {}
    assert all(np.array_equal(np.asarray(w.pilData[i], float), counts[i], equal_nan=True) for i in counts)
    # 2. a GID map made now takes no background out, and its script names none
    assert not any(f.background_scale for f in w.gidFrames())
    assert w.gidBackgroundScript() is None and 'background=' not in w.gidScript('x', 'Q')
    # 3. the remaining row is frame 1: its records moved to row 0 with it
    assert w.bgPoints == {0: (11, p1)}
    assert np.array_equal(np.asarray(w.bgpilData[0], float), frame_1, equal_nan=True)
    lw.item(0).setSelected(True)
    qapp.processEvents()
    assert np.array_equal(np.asarray(w.selectedBgData[0], float), frame_1, equal_nan=True)
    call = live.parse(w.recipe(lambda name: w.gidScript(name, 'Q')))
    assert call.kwargs['background'] == {11: [p1]}                          # the recipe names the frame shown
    kw = {k: call.kwargs[k] for k in ('errors', 'absfac', 'monitor_gain', 'per_photon') if k in call.kwargs}
    B, eB = Experiment(NX).gid_background(call.kwargs['background'], **kw)
    assert np.allclose(B, w.bgData, rtol=1e-12, atol=0, equal_nan=True)     # and the window subtracts that frame
    assert np.allclose(eB, w.bgError, rtol=1e-12, atol=0, equal_nan=True)
    assert recorder.exceptions == []


@pytest.mark.gui
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_remove_with_select_all_ticked_empties_the_list_and_reads_counts(window, qapp, recorder, tmp_path):
    """Select all ticked selects every row, so Remove takes them all; unticking the box afterwards must not
    reselect from the old rows (gidder: the box's signal ran bgSelectionChanged on the old keys)."""
    import sweep
    w = window
    w.prefs['auto_save'] = False
    w.prefs['gid_background_patch'] = False
    w.openSpecFile(fname=NX)
    w.directory = str(tmp_path)
    qapp.processEvents()
    _select(w, qapp, (11,))
    sweep._select_images(w, qapp, [0, 1])
    qapp.processEvents()
    w.addBGImagestoList()
    _select(w, qapp, (11,))
    counts = {i: np.array(w.pilData[i], float) for i in w.selectedPilFramesNums}
    w.ui.bgSelectAllCheckBox.setCheckState(2)
    qapp.processEvents()
    assert set(w.pilBgScale) == set(counts)
    w.ui.removePushButton.click()
    qapp.processEvents()
    assert w.ui.backgroundListWidget.count() == 0 and w.ui.bgSelectAllCheckBox.checkState() == 0
    assert w.bgpilData == {} and w.bgPoints == {} and w.selectedBgFrameNums == []
    assert w.pilBgScale == {}
    assert all(np.array_equal(np.asarray(w.pilData[i], float), counts[i], equal_nan=True) for i in counts)
    assert recorder.exceptions == []
