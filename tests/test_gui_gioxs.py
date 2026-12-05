"""The GIOXS dialog's averaging over groups of frames (Pilatus panel, GIOXS): each group's 1-D profile minus the
background's, found by the #448 survey (2026-12-05). The last group, when the frames don't divide evenly, was
taken from the previous group's subtracted profile (a second background subtraction), or raised NameError when it
was the only group."""
import numpy as np

import sweep


def _gioxs(w, qapp, frames, ave):
    sweep._select_images(w, qapp, frames)
    qapp.processEvents()
    w.gioxsDisplay()
    w.uipdgioxs.frameLineEdit.setText(str(ave))
    w.uipdgioxs.pointLineEdit.setText('1')
    w.pilGioxsRun()
    qapp.processEvents()
    return {k: np.array(v) for k, v in w.gioxsdata.items()}


def _with_background(w, qapp, dataset):
    sweep.state_spec_loaded(w, qapp, dataset)
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp, [1])
    w.addBGImagestoList()
    w.ui.backgroundListWidget.item(0).setSelected(True)
    qapp.processEvents()


def test_the_last_partial_group_is_its_own_frames_minus_the_background(loaded, qapp, recorder, dataset):
    w = loaded
    _with_background(w, qapp, dataset)
    # every group's Qz axis is the first selected frame's (pilSelected_Alpha[0]), so frame 3 alone is taken
    # as the second of [0, 3], one frame a group
    alone = _gioxs(w, qapp, [0, 3], 1)
    groups = _gioxs(w, qapp, [0, 2, 3], 2)               # [0, 2] and the partial [3]
    assert sorted(groups) == [0, 1]
    assert np.array_equal(groups[1], alone[1])
    assert w.gioxsname[1] == '_frame3-3_gio.txt'
    assert recorder.exceptions == []


def test_a_single_partial_group_is_reduced(loaded, qapp, recorder, dataset):
    w = loaded
    _with_background(w, qapp, dataset)
    alone = _gioxs(w, qapp, [3], 1)
    partial = _gioxs(w, qapp, [3], 2)                    # one frame, two asked for: the only group is partial
    assert recorder.exceptions == []
    assert np.array_equal(partial[0], alone[0])
