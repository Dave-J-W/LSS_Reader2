"""F17 in the window (#237): a Pilatus 1M scan's frames are found in pilatus1m/ (its header's #B5), beside a 100K
scan whose frames stay in pilatus/; the frames say which detector made them; a missing pilatus1m/ is asked for
once, on its own."""
import os
import shutil

import numpy as np
import pytest

import sweep
from test_pilatus_1m import _write_1m, W, H

pytestmark = pytest.mark.gui


def _open(w, qapp, spec, tmp_path):
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    qapp.processEvents()


def test_both_detectors_list_their_frames(window, qapp, recorder, tmp_path):
    spec = _write_1m(str(tmp_path / 'data'))
    w = window
    _open(w, qapp, spec, tmp_path)
    home = os.path.dirname(spec)
    assert w.pilDirs == {'pilatus': os.path.join(home, 'pilatus'), 'pilatus1m': os.path.join(home, 'pilatus1m')}
    # one scan at a time (scans with different columns are not listed together, as before)
    def frames_of(row):
        sweep._select_scans(w, qapp, [row])
        qapp.processEvents()
        return [w.ui.imageListWidget.item(k).text() for k in range(w.ui.imageListWidget.count())]
    t1 = frames_of(w.scanRow(1))
    assert len(t1) == 3 and all(t.startswith('S# 1\t') and '1M' not in t for t in t1)
    assert all(os.sep + 'pilatus' + os.sep in p for p in w.pilFileNames)
    t2 = frames_of(w.scanRow(2))
    assert len(t2) == 4 and all(t.startswith('S# 2\t') and t.endswith('\tPilatus 1M') for t in t2)
    assert all(os.sep + 'pilatus1m' + os.sep in p for p in w.pilFileNames)
    assert w.pil_PDist[0] == w.pil_Dist[0]                     # no S4 distance in #B5: the sample-detector one
    sweep._select_images(w, qapp, [0])
    qapp.processEvents()
    assert np.shape(w.pilData[0]) == (W, H) and w.pilTitle(0).endswith('· Pilatus 1M')
    assert w.dataCounts({1: 3, 2: 4}) == {1: 3, 2: 4}         # frames on disk, each scan in its own folder (live)
    assert recorder.exceptions == []


def test_a_missing_1m_folder_is_asked_for_alone(window, qapp, recorder, tmp_path):
    spec = _write_1m(str(tmp_path / 'data'))
    shutil.rmtree(os.path.join(os.path.dirname(spec), 'pilatus1m'))
    w = window
    _open(w, qapp, spec, tmp_path)
    assert any('"pilatus1m" was not found' in m for m in recorder.messages)
    assert not any('"pilatus" was not found' in m for m in recorder.messages)      # the 100K folder is there
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    assert w.ui.imageListWidget.count() == 3                  # the 100K scan still lists its frames
    sweep._select_scans(w, qapp, [w.scanRow(2)])
    assert w.ui.imageListWidget.count() == 0                  # the 1M scan: its folder was not chosen
    assert recorder.exceptions == []


def test_ref_patch_finds_the_1m_spot_as_scripts_do(window, qapp, recorder, tmp_path):
    """#238 in the window: Ref Patch on a 1M scan finds the spot frame by frame as Experiment.reflectivity does
    (the same SpotTrack), here a following scan whose first frame lags 148 px; the ROI close-up of each frame puts
    its box where Ref Patch summed."""
    from synthetic import pilatus1m as p1m
    from lss_core.experiment import Experiment
    spec, truth = p1m.make_run(str(tmp_path / 'data'), kinds=('following',))
    w = window
    _open(w, qapp, spec, tmp_path)
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    mine = np.asarray(w.scanqzframe[1])
    ref = Experiment(spec).reflectivity([1], errors=w.errorModel, rrf=False)
    theirs = ref.per_scan[1]
    assert mine.shape == theirs.shape == (len(truth), 7)
    assert np.allclose(mine[:, [0, 1, 3, 5, 6]], theirs[:, [0, 1, 3, 5, 6]], rtol=1e-12, atol=0)
    assert np.all(mine[:, 1] > 0.5 * mine[:, 3])                # the box holds the spot, not background
    frames = list(w.selectedPilFramesNums)
    settings = w.pilRoiSettings()
    for p, i in enumerate(frames):
        roi = w.pilRoiOf(i, p, settings)
        assert isinstance(roi, dict), roi
        col, row, _ = ref.spots[(1, int(w.pilFrameNum[i]))]
        sb = dict(roi['boxes'])['signal']                       # rows r0:r1, columns c0:c1
        assert sb[0] <= row < sb[1] and sb[2] <= col < sb[3]
    assert recorder.exceptions == []


@pytest.mark.parametrize('kind', ['following', 'reversed'])
def test_analyze_on_a_1m_frame_finds_the_spot_as_ref_patch_does(window, qapp, recorder, tmp_path, kind):
    """#347: on a Pilatus 1M frame the Reflectivity tab's Analyze starts from the spot Ref Patch finds (the
    scan's SpotTrack), with the slit and background direction turned with the 1M's frame; a typed centre still
    wins. Checked against Experiment.reflectivity's boxes (ref.spots) on a followed and a reversed scan."""
    from synthetic import pilatus1m as p1m
    from lss_core.experiment import Experiment
    spec, truth = p1m.make_run(str(tmp_path / 'data'), kinds=(kind,))
    w = window
    _open(w, qapp, spec, tmp_path)
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    sweep._select_images(w, qapp)
    w.ui.pilRefPushButton.click()
    qapp.processEvents()
    ref = Experiment(spec).reflectivity([1], errors=w.errorModel, rrf=False)
    typed_dir = str(w.ui.refBGDirComboBox.currentText())
    checked = 0
    for row in (1, w.ui.refQzListWidget.count() - 1):
        w.ui.refQzListWidget.clearSelection()
        w.ui.refQzListWidget.item(row).setSelected(True)
        qapp.processEvents()
        w.ui.refAnalyzePushButton.click()
        qapp.processEvents()
        i = w.selFrameNums[0]
        col, r, found = ref.spots[(1, int(w.pilFrameNum[i]))]
        assert w.cen == [col, r], (row, w.cen, (col, r))
        beam = w.pilatus.NCOLS - w.pilX[i] - 1
        assert w.dir != typed_dir                       # turned with the frame, as frame_row sums it
        checked += abs(col - beam) > 3
    assert checked                                      # at least one frame's spot away from the beam pixel
    w.ui.refCenCheckBox.setChecked(True)                # a typed centre wins
    w.ui.refCenLineEdit.setText('%d,%d' % (beam, w.pilY[i]))
    w.ui.refAnalyzePushButton.click()
    qapp.processEvents()
    assert w.cen == [beam, w.pilY[i]]
    assert recorder.exceptions == []


def test_ref_patch_flags_a_band_along_the_row_as_scripts_do(window, qapp, recorder, tmp_path):
    """#506 (owner, 2026-12-07: flag it only): a 1M scan with a flat band along the beam's row. Ref Patch lists the
    same shares as Experiment.reflectivity, says which frames are half band or more, marks them once the patch is
    on show, counts them in the provenance tip and saves the shares with the R; the curve is as without the flag."""
    from synthetic import pilatus1m as p1m
    from lss_core.experiment import Experiment
    from lss_core import reflectivity
    from test_row_band import BAND, QUIET
    spec, truth = p1m.make_run(str(tmp_path / 'data'), kinds=('following',), seed=5, band=BAND, **QUIET)
    w = window
    _open(w, qapp, spec, tmp_path)
    w.prefs['auto_save'] = False
    sweep._select_scans(w, qapp, [w.scanRow(1)])
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    ref = Experiment(spec).reflectivity([1], errors=w.errorModel, rrf=False)
    assert [r[:2] for r in w.refRowBand] == [r[:2] for r in ref.row_band]
    assert np.allclose([r[3] for r in w.refRowBand], [r[3] for r in ref.row_band], rtol=1e-12, atol=0)
    flagged = sorted((s, p) for s, p, _, _ in ref.row_band_flagged)
    assert flagged and len(flagged) < len(truth)
    assert sorted((f['scan'], f['frame']) for f in w.refFlagsPending if f['kind'] == 'band') == flagged
    said = [m for m in recorder.messages if 'band along the beam' in m]
    assert len(said) == 1 and 'open circle' in said[0]
    if hasattr(w, 'uirefpatch'):                              # Finish, when a patch window opened
        w.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert getattr(w, 'refpatchindex', 0) == 1, getattr(w, 'refpatchindex', None)
    assert len(w.refFlagMarks.get('band', [])) == len({truth[p].qz for _, p in flagged})
    labels = [l.get_label() for l in w.ui.refRefDataPlotwidget.canvas.ax.get_lines()]
    assert 'band along the row: half the box or more' in labels
    assert 'band along the row in %d frame' % len(flagged) in w.refProvenanceLabel.toolTip()
    saved = w.refWorkbookItems(covariance=False)[0]['settings']['row_band']
    assert [tuple(r[:2]) for r in saved] == [r[:2] for r in ref.row_band]
    assert reflectivity.ROW_BAND_WARN == 0.5
    assert recorder.exceptions == []
