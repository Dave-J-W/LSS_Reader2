"""F53 (#147): a scan with both a Pilatus and a Vortex, in the Sources layer.

The owner's PC holds two real such scans (`docs/studies/stage4_inputs/summary.md`): horizontal sample-position
scans with a frame per point and a per-point MCA file. Their headers write ``#B0`` (the frames) and ``#B1``
before ``#V`` (the spectra), the order ``synthetic.interleaved.scan_text`` writes. Read from them (2026-12-01,
data session): the order of the header lines and the file names only.

- ``Scan.detectors`` names both, in header order; ``Scan.detector`` stays the last one ('Vortex'), as the
  window has always taken it, so nothing the window does changes.
- ``Experiment.frames`` gives the scan's frames (it refused: "not a Pilatus scan"), and ``Experiment.spectra``
  its spectra, from the same scan.
- A scan with one detector has that one alone.
"""
import os

import numpy as np
import pytest

import synth
from lss_core.experiment import Experiment
from synthetic import interleaved as il

NAME = 'both'
NPTS = 4
COLUMNS = ['Sample_X', 'H', 'K', 'L', 'Epoch', 'Seconds', 'Monc', 'Monb', 'Pilatus', 'Vortex']


@pytest.fixture(scope='module')
def spec(tmp_path_factory):
    root = str(tmp_path_factory.mktemp('both'))
    os.makedirs(os.path.join(root, 'pilatus'))
    os.makedirs(os.path.join(root, 'vortex'))
    motors = {m: 0.0 for m in il.MOTORS}
    rng = np.random.default_rng(3)
    text = il.file_header(NAME, il.T0_EPOCH)
    blocks = {1: ('pilatus',), 2: ('vortex',), 3: ('pilatus', 'vortex')}
    for n, kinds in blocks.items():
        rows = [[10.0 + k, 0, 0, 0.016, 30.0 * (n * NPTS + k), 10.0, 1e5, 1.1e5, 0, 0] for k in range(NPTS)]
        image = mca = None
        if 'pilatus' in kinds:
            image = '%s_SCAN-%d_0000.tif' % (NAME, n)
            for k in range(NPTS):
                img = synth.pilatus_image(peak=(il.C0, il.R0), amplitude=1000.0 * (k + 1))
                synth.write_pilatus_tif(os.path.join(root, 'pilatus', '%s_SCAN-%d_%04d.tif' % (NAME, n, k)), img)
        if 'vortex' in kinds:
            mca = '%s_%d_mca' % (NAME, n)
            spectra = [rng.poisson(5.0, 256) + (k + 1) * 100 * (np.arange(256) == 120) for k in range(NPTS)]
            il.mca_file(os.path.join(root, 'vortex', mca), NAME, n,
                        [il.T0_EPOCH + 30.0 * (n * NPTS + k) for k in range(NPTS)], spectra, 10.0, 100000)
        text += il.scan_text(n, 'ascan  sx 10 13  3 10', il.T0_EPOCH + 30.0 * n * NPTS, 10.0, motors, COLUMNS,
                             rows, image=image, mca=mca)
    path = os.path.join(root, NAME)
    with open(path, 'w', newline='\n') as f:
        f.write(text)
    return path


def test_the_scan_names_both_detectors(spec):
    exp = Experiment(spec)
    assert exp.scans[1].detectors == ('Pilatus',) and exp.scans[1].detector == 'Pilatus'
    assert exp.scans[2].detectors == ('Vortex',) and exp.scans[2].detector == 'Vortex'
    # header order: #B0 before #V, as in the real files; the last one stays the scan's detector
    assert exp.scans[3].detectors == ('Pilatus', 'Vortex')
    assert exp.scans[3].detector == 'Vortex'


def test_its_frames_and_its_spectra_both_load(spec):
    exp = Experiment(spec)
    frames = exp.frames([3])
    assert [f.index for f in frames] == list(range(NPTS))
    spectra = exp.spectra([3])
    assert [s[1] for s in spectra] == list(range(1, NPTS + 1))
    # the same points: frame k is spectrum k + 1 of the same scan
    assert all(s[0] == 3 for s in spectra) and all(f.scan == 3 for f in frames)


def test_a_vortex_only_scan_still_has_no_frames(spec):
    exp = Experiment(spec)
    with pytest.raises(ValueError, match='not a Pilatus scan'):
        exp.frames([2])
