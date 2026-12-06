"""F40 in the window (#234): "Reject outliers" beside "Sum All" leaves out of the sum the pixels lss_core.stack
finds in the frames' raw counts. The summed image changes only at those pixels; the summed cut is the core's
exp.cut(..., summed=True, reject=True), and its script says reject=True; with the legacy mean it is not applied,
and says why."""
import os

import numpy as np
import pytest

import sweep
import synth
from lss_core import cuts
from lss_core.experiment import Experiment

pytestmark = pytest.mark.gui

SPIKE = (300, 40)          # (row, column) as read: on the background (about 2 counts), away from the rod
MONITORS = np.array([1.0, 1.2, 0.9, 1.1, 1.0]) * synth.MONITOR


def _stack(root, seed=7, spike=80):
    """One GID scan of five Poisson frames at the same conditions (the synthetic burn's rod, not fading),
    uneven monitors, and a spike of ``spike`` counts in the third frame."""
    os.makedirs(os.path.join(root, 'pilatus'))
    n = len(MONITORS)
    z = np.zeros(n)
    rows = np.column_stack([z, z, z, z + 0.02, z + synth.GID_BURN_DTH, z + 10.0, MONITORS, z + 1000.0])
    cols = ['In_Ht', 'H', 'K', 'L', 'Det_Th', 'Seconds', 'Monc', 'Pilatus']
    spec = synth.write_spec(os.path.join(root, 'stack'),
                            [synth.spec_scan(1, 'stack', cols, rows, command='ascan  ih 0 0  %d 10' % (n - 1))])
    rng = np.random.default_rng(seed)
    for j in range(n):
        img = rng.poisson(synth.gid_burn_image() * MONITORS[j] / synth.MONITOR).astype(float)
        if j == 2:
            img[SPIKE] += spike
        synth.write_pilatus_tif(os.path.join(root, 'pilatus', 'stack_SCAN-1_%04d.tif' % j), img)
    return spec


def _said(recorder, text):
    return [m for m in recorder.messages if text in m]


def test_reject_outliers_leaves_the_spike_out(window, qapp, recorder, tmp_path):
    spec = _stack(str(tmp_path / 'data'))
    w = window
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path / 'out')
    w.pilMovieTimer.timeout.disconnect(w.pilMovieTick)
    sweep._select_scans(w, qapp, [0])
    sweep._select_images(w, qapp)
    w.flushPendingSelection()
    qapp.processEvents()
    frames = list(w.selectedPilFramesNums)
    assert len(frames) == 5
    box = w.pilRejectCheckBox
    assert not box.isChecked() and not box.isEnabled()          # off by default, and only with Sum All
    w.ui.gixSumCheckBox.setChecked(True)
    qapp.processEvents()
    assert box.isEnabled() and w.pilStackRejection(frames) is None
    plain = np.array(w.sumData)
    box.setChecked(True)
    qapp.processEvents()
    rej = w.pilRejectCache[1]
    assert rej is not None and rej.per_frame() == [0, 0, 1, 0, 0] and rej.mask[2][SPIKE]
    said = _said(recorder, 'Reject outliers')
    assert len(said) == 1 and '1 pixel left out of 5 frames (per frame: 0, 0, 1, 0, 0' in said[0]
    assert w.pilFrames.state()['frames'][0]['title'] == 'Sum of 5 frames, 1 pixel left out'
    # the summed image: the spike's pixel from the other four frames (ΣN/ΣM over them), every other pixel as before
    d = [w.pilFrameNormalised(i)[0] for i in frames]
    norms = [w.pilNormaliser(i) for i in frames]
    keep = [0, 1, 3, 4]
    assert w.sumData[SPIKE] == pytest.approx(sum(norms[k] * d[k][SPIKE] for k in keep) / sum(norms[k] for k in keep),
                                             rel=1e-12)
    others = np.ones(plain.shape, bool)
    others[SPIKE] = False
    assert np.array_equal(w.sumData[others], plain[others]) and plain[SPIKE] > 5 * w.sumData[SPIKE]
    # the summed cut through the spike is the core's, and its script replays it
    w.ui.pilCutDirComboBox.setCurrentIndex(cuts.DIRECTIONS.index('Pix V'))
    w.ui.pilIntRangeLineEdit.setText('35:45')
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    assert w.cutLabel[-1] == 'summed cuts, outliers left out'
    core = Experiment(spec).cut([1], 'Pix V', (35, 45), summed=True, reject=True)
    assert core.rejection.per_frame() == [0, 0, 1, 0, 0]
    assert np.allclose(w.cutData[-1], core.cuts[0], rtol=1e-10, atol=0)
    assert 'summed=True' in w.cutScript('x') and 'reject=True' in w.cutScript('x')
    assert len(_said(recorder, 'Reject outliers')) == 1            # said once: the image and the cut share it
    # the legacy mean of Sum All: not applied, and why
    w.prefs['sum_all_legacy_average'] = True
    w.update2dPlots()
    qapp.processEvents()
    assert w.pilRejectCache[1] is None and 'legacy mean' in _said(recorder, 'Reject outliers: not applied')[-1]
    mean = cuts.mean_frame([w.pilFrameNormalised(i)[0] for i in frames], [w.pilFrameNormalised(i)[1] for i in frames])
    assert np.array_equal(w.sumData, mean[0])
    w.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    assert w.cutRejection is None and 'reject=True' not in w.cutScript('x')
    w.ui.gixSumCheckBox.setChecked(False)
    qapp.processEvents()
    assert not box.isEnabled() and box.isChecked()                  # kept for the next Sum All
    assert recorder.exceptions == []
