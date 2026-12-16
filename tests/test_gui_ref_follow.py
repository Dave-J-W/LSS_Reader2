"""#588 (owner, 2026-12-11): the Reflectivity tab's Qz list follows the selected frames, with no button press, in
the main window (MainWindow.refFollowFrames) and in the Experiment layout (choosing a series reduces all its frames).
"""
import logging
import time

import pytest

import sweep


@pytest.fixture(autouse=True)
def no_hidden_error(caplog):
    """The hook logs a failure instead of stopping the frame display: here, a logged failure fails the test."""
    caplog.set_level(logging.ERROR)
    yield
    assert [r for r in caplog.records if 'Qz list from the selected frames' in r.getMessage()] == []


def _select(w, qapp, scans, frames=None):
    """``scans`` (None: the scan selection left as it is, so the image list stays) and their ``frames`` (all)."""
    if scans is not None:
        sweep._select_scans(w, qapp, scans)
    sweep._select_images(w, qapp, frames)
    w.flushPendingSelection()
    qapp.processEvents()


def _rows(w):
    lst = w.ui.refQzListWidget
    return [lst.item(k).text() for k in range(lst.count())]


def _picked(w):
    return [it.text() for it in w.ui.refQzListWidget.selectedItems()]


def test_selected_frames_fill_the_qz_list_without_the_button_or_a_change_of_tab(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    n = len(w.selectedPilFramesNums)
    assert n > 3
    assert w.ui.PlotWidget.currentWidget() is not w.ui.refTab
    assert len(_rows(w)) == n                       # one row per frame (merge-same-Qz off)
    assert _picked(w) == []                         # no close-up computed on a tab not on show
    assert recorder.exceptions == []


def test_the_qz_chosen_and_the_data_list_stay_while_the_frames_do(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    w.ui.refQzListWidget.item(2).setSelected(True)
    qapp.processEvents()
    chosen = _picked(w)
    w.ui.refDataListWidget.addItem('a point the user accepted')
    _select(w, qapp, None)                          # the same frames again: nothing is redone
    assert _picked(w) == chosen and w.ui.refDataListWidget.count() == 1
    rows = list(range(4))                           # fewer frames, the one chosen among them: chosen again
    _select(w, qapp, None, rows)
    assert len(_rows(w)) == 4 and _picked(w) == chosen
    _select(w, qapp, None, [0, 1])                  # the one chosen gone: none chosen
    assert len(_rows(w)) == 2 and _picked(w) == []
    assert w.ui.refDataListWidget.count() == 1      # the data list is never touched by the selection
    assert recorder.exceptions == []


def test_no_frames_empty_the_list(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    assert _rows(w)
    w.ui.imageListWidget.clearSelection()
    w.flushPendingSelection()
    qapp.processEvents()
    assert _rows(w) == [] and w.refSortedFrameNums == {}
    w.ui.scanListWidget.clearSelection()
    w.flushPendingSelection()
    qapp.processEvents()
    assert _rows(w) == []
    _select(w, qapp, [0])                           # and back
    assert len(_rows(w)) == len(w.selectedPilFramesNums)
    assert recorder.exceptions == []


def test_a_ref_patch_result_is_kept_when_frames_change(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    w.refpatchindex = 1                             # as after Ref Patch: its result in the data list
    w.ui.refDataListWidget.addItem('a patched point')
    _select(w, qapp, None, [0, 1, 2])
    assert len(_rows(w)) == 3
    assert w.refpatchindex == 1 and w.ui.refDataListWidget.count() == 1
    assert recorder.exceptions == []


def test_the_button_still_goes_to_the_tab_and_starts_a_new_list(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    w.refpatchindex = 1
    w.ui.refDataListWidget.addItem('a patched point')
    w.ui.pilRefPushButton.click()
    qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab
    assert w.refpatchindex == 0 and w.ui.refDataListWidget.count() == 0
    assert len(_rows(w)) == len(w.selectedPilFramesNums) and _picked(w) == [_rows(w)[0]]
    from lss_core import addendum                   # the words moved to the button's Addendum entry (#647)
    assert 'already follows' in addendum.cached().entries['pilatus.to-reflectivity'].text
    _select(w, qapp, None)                          # the same frames: the button's first Qz stays chosen
    assert _picked(w) == [_rows(w)[0]]
    assert recorder.exceptions == []


def _settle(qapp, model, t=60):
    from expgui import refl as R
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        R.wait_workers(200)
        qapp.processEvents()
        if not model.running and not R._LIVE:
            break
    qapp.processEvents()


def test_the_experiment_layout_reduces_a_chosen_series_with_no_button(qapp, recorder, dataset, tmp_path):
    from PyQt5.QtWidgets import QComboBox
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, dataset, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    _settle(qapp, w.refl)
    try:
        m = w.refl
        m.result = None
        page = w.pages[('reflectivity', 'reduce')]
        combo = page.findChild(QComboBox, 'reflSeriesComboBox_reflectivity')
        combo.activated.emit(combo.currentIndex())  # the user picks the series: no Reduce pressed
        _settle(qapp, m)
        assert m.result is not None and m.scans == combo.itemData(combo.currentIndex())
        assert recorder.exceptions == []
    finally:
        w.close()


def test_a_qz_chosen_again_off_its_tab_gets_its_close_up_when_the_tab_is_shown(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    w.ui.refQzListWidget.item(2).setSelected(True)
    qapp.processEvents()
    chosen = _picked(w)
    qz = w.refQzSelected
    _select(w, qapp, None, list(range(4)))          # changed frames, the one chosen among them
    w.refQzSelected = None                          # set again only by the close-up's handler
    _select(w, qapp, None, list(range(5)))
    assert _picked(w) == chosen and w.refQzPending and w.refQzSelected is None   # nothing computed off its tab
    w.ui.PlotWidget.setCurrentWidget(w.ui.refTab)
    qapp.processEvents()
    assert w.refQzSelected == qz and not w.refQzPending
    _select(w, qapp, None, list(range(6)))          # on its tab: chosen again and drawn at once
    assert _picked(w) == chosen and not w.refQzPending
    assert recorder.exceptions == []


def test_a_read_stopped_by_cancel_leaves_no_list(loaded, qapp, recorder):
    """After a frame read stopped by Cancel (pilSelectedScanChanged's loop breaks, then calls refFollowFrames), a
    selected frame is not in pilData: no list, rather than one whose rows give "out of date". Made directly here:
    the Pilatus tab's own drawing of a stopped read is another matter (its own issue)."""
    w = loaded
    _select(w, qapp, [0])
    assert _rows(w)
    last = w.selectedPilFramesNums[-1]
    data, err = w.pilData.pop(last), w.pilErrorData.pop(last)          # the read stopped before the last frame
    w.refFollowFrames()
    assert _rows(w) == [] and w.refFollowed is None
    w.pilData[last], w.pilErrorData[last] = data, err                   # read again in full: the list is back
    w.refFollowFrames()
    assert len(_rows(w)) == len(w.selectedPilFramesNums)
    assert recorder.exceptions == []


def test_merge_same_qz_regroups_the_list_at_once(loaded, qapp, recorder):
    w = loaded
    _select(w, qapp, [0])
    box = w.ui.pilMergeSameQzCheckBox
    before = box.isChecked()
    box.setChecked(not before)
    qapp.processEvents()
    assert w.refFollowed is not None and w.refFollowed[1] is (not before)
    merged = len(w.pilFrameNumsWithSameQz)
    assert len(_rows(w)) == (merged if not before else len(w.selectedPilFramesNums))
    assert recorder.exceptions == []


def test_an_mca_scan_empties_the_list(loaded, qapp, recorder, dataset):
    w = loaded
    _select(w, qapp, [0])
    assert _rows(w)
    sweep.state_mca_frames(w, qapp, dataset)
    w.flushPendingSelection()
    qapp.processEvents()
    assert _rows(w) == []
    assert recorder.exceptions == []


def test_the_button_does_not_draw_the_old_list_s_pending_qz_first(loaded, qapp, recorder, monkeypatch):
    w = loaded
    _select(w, qapp, [0])
    w.ui.refQzListWidget.item(2).setSelected(True)
    qapp.processEvents()
    _select(w, qapp, None, list(range(4)))
    assert w.refQzPending and w.ui.PlotWidget.currentWidget() is not w.ui.refTab
    real, drawn = w.refFramesGone, []

    def gone(*a, **k):                              # the first thing a close-up does (refQzListSelectionChanged)
        drawn.append(1)
        return real(*a, **k)
    monkeypatch.setattr(w, 'refFramesGone', gone)
    w.refPlotWin()                                  # the button: one close-up, the new list's first Qz
    assert drawn == [1] and not w.refQzPending
    assert _picked(w) == [_rows(w)[0]]
    assert recorder.exceptions == []
