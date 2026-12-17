"""#724 (the nightly sweep of 2026-12-16): the Reflectivity tab's points (refData) and their labels (refInfo, the scan
and comment beside each point of the point-by-point mode, refpatchindex 0) fell out of step, and the next redraw
raised IndexError in updateRefPlotData. The walk's way there: Ref Patch, the plain reflectivity button while the patch
window is still open (point mode, the points cleared), then Next until the patch finishes, which wrote its output
into the point mode with no labels. Synthetic data set: scans 1 and 2 are one reflectivity series (tests/synth.py)."""
import pytest

pytestmark = pytest.mark.gui


def _settle(qapp, n=10):
    for _ in range(n):
        qapp.processEvents()


def _series(w, qapp):
    import sweep
    sweep._select_scans(w, qapp, [w.scanRow(1), w.scanRow(2)])
    sweep._select_images(w, qapp)
    _settle(qapp)


def _finish_patch(w, qapp):
    d = w.uirefpatch
    for _ in range(8):
        if not d.isVisible():
            break
        d.nextPushButton.click()
        _settle(qapp)
    assert not d.isVisible()


def _labels_in_step(w):
    """In the point mode every point has its label; in the patch mode the labels are not used."""
    return w.refpatchindex != 0 or len(w.refInfo) == len(w.refData)


def test_the_reflectivity_button_during_a_patch_keeps_points_and_labels_in_step(loaded, qapp, recorder, tmp_path):
    w = loaded
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    _series(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    _settle(qapp)
    assert w.refpatchindex == 1 and w.uirefpatch.isVisible()
    w.ui.pilRefPushButton.click()                   # the walk's step: the point mode while the patch window is open
    _settle(qapp)
    assert w.refpatchindex == 0 and w.refData == [] and _labels_in_step(w)
    _finish_patch(w, qapp)                          # the patch's output: shown as a patch, not as unlabelled points
    assert len(w.refData) > 2 and w.refpatchindex == 1 and _labels_in_step(w)
    w.updateRefPlotData()
    assert w.ui.refNormRefListWidget.count() == len(w.refData) + 1    # the header and one row a point
    assert recorder.exceptions == []


def test_labels_of_an_earlier_point_mode_do_not_reach_new_points(loaded, qapp, recorder, tmp_path):
    """Point mode with a point added, then Ref Patch, then the point mode again: the old point's label is gone with
    its point, so a point added now is labelled with its own scan, not the earlier one's."""
    w = loaded
    w.directory = str(tmp_path)
    w.prefs['auto_save'] = False
    _series(w, qapp)
    w.ui.pilRefPushButton.click()
    _settle(qapp)
    w.refData.append([0.05, 1.0, 0.1])              # one point and its label, as Add makes them (addRefDataList)
    w.refInfo.append('#earlier\tpoint\t#Comments:old')
    w.ui.pilRefPatchPushButton.click()
    _settle(qapp)
    _finish_patch(w, qapp)
    assert w.refpatchindex == 1 and len(w.refData) > 2
    w.ui.pilRefPushButton.click()                   # back to the point mode: the patch's points cleared
    _settle(qapp)
    assert w.refpatchindex == 0 and w.refData == [] and w.refInfo == []
    qc = float(w.ui.refQcLineEdit.text())
    w.refData.append([0.5 * qc, 2.0, 0.2])          # below Qc: the list's rows are drawn (normalised to it)
    w.refInfo.append('#new\tpoint\t#Comments:mine')
    w.updateRefPlotData()
    rows = [w.ui.refNormRefListWidget.item(k).text() for k in range(w.ui.refNormRefListWidget.count())]
    assert rows[1:] and all('#new' in r for r in rows[1:]) and not any('#earlier' in r for r in rows)
    assert recorder.exceptions == []
