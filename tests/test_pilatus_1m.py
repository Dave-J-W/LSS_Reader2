"""F17 (Stage 4, #147): a Pilatus 1M scan is read. Its header holds ``#B0``
(the frame name) and ``#B5 x y distance 0`` instead of ``#B1``, and its frames
are in ``pilatus1m/`` beside the SPEC file (the owner's files,
docs/studies/detector_inventory/skeletons.md). The Pilatus 1M is 981 × 1043
pixels (width × height); the reader presents it rotated, 981 rows and 1043
columns, as it does the 100K.

``#B5``'s x and y are read as ``#B1``'s are on the 100K, the raw TIFF's column
and row. Confirmed on real 1M frames (#236, 2026-11-29): on direct-beam scans of
two beamtimes the expected pixel is the beam's to 0 px (centroid within 0.8 px);
the other readings miss by 2 to 102 px
(docs/notes/2026-11-29-pilatus-1m-orientation.md)."""
import os

import numpy as np
import pytest
from PIL import Image

import synth
from lss_core import detector_qoff, images
from lss_core.experiment import Experiment

W, H = 981, 1043                 # Pilatus 1M, pixels (width, height): the raw TIFF is H rows × W columns
BEAM_RAW = (400, 600)            # the beam's raw TIFF column (x) and row (y)
D_1M = 1200.0


def _write_1m(root, name='m1', points=4, with_100k=True):
    os.makedirs(os.path.join(root, 'pilatus1m'))
    os.makedirs(os.path.join(root, 'pilatus'))
    yy, xx = np.mgrid[:H, :W]
    qz = np.linspace(0.02, 0.05, points)
    rows = []
    for j, q in enumerate(qz):
        raw = 2 + 3000.0 * np.exp(-((xx - BEAM_RAW[0]) ** 2 + (yy - BEAM_RAW[1]) ** 2) / 8.0)
        Image.fromarray(np.round(raw).astype(np.int32)).save(
            os.path.join(root, 'pilatus1m', '%s_SCAN-%d_%04d.tif' % (name, 2, j)))
        rows.append([0, 0, q, 1.0, synth.MONITOR, 1.0e4])
    head = synth._header(2, 'hklscan 0 0 0 0 0.02 0.05 3 1', name, qz[0], image=False)
    head += ['#B0 %s_SCAN-2_0000.tif' % name, '#B5 %d %d %g 0' % (BEAM_RAW[0], BEAM_RAW[1], D_1M)]
    cols = ['H', 'K', 'L', 'Seconds', 'Monc', 'Pilatus1M']
    text = '\n'.join(head + ['#N %d' % len(cols), '#L ' + '  '.join(cols)]
                     + [' '.join('%.6g' % v for v in r) for r in rows]) + '\n\n'
    if with_100k:                 # a 100K scan in the same file: its frames stay in pilatus/
        q1 = np.linspace(0.02, 0.03, 3)
        for j in range(3):
            synth.write_pilatus_tif(os.path.join(root, 'pilatus', '%s_SCAN-1_%04d.tif' % (name, j)),
                                    synth.pilatus_image(peak=(synth.DB_X, synth.DB_Y)))
        text = synth.spec_scan(1, name, ['H', 'K', 'L', 'Seconds', 'Monc'],
                               [[0, 0, q, 1, synth.MONITOR] for q in q1]) + text
    path = os.path.join(root, name)
    synth.write_spec(path, text)
    return path


def test_a_1m_scan_finds_its_frames_and_geometry(tmp_path):
    exp = Experiment(_write_1m(str(tmp_path)))
    p = exp.scans[2].parameters
    assert p['ImageFolder'] == 'pilatus1m' and p['DetectorModel'] == 'Pilatus 1M'
    assert list(p['DBPos']) == list(BEAM_RAW) and p['S2D_Dist'] == D_1M and exp.scans[2].detector == 'Pilatus'
    frames = exp.frames([2])
    assert len(frames) == 4 and all(os.sep + 'pilatus1m' + os.sep in f.path for f in frames)
    assert frames[0].distance == D_1M
    img = images.read_pilatus(frames[0].path)
    assert img.shape == (W, H)                                    # 981 rows, 1043 columns
    col, row = detector_qoff.expected_pixel(img, frames[0].beam_xy)
    r, c = np.unravel_index(np.argmax(img), img.shape)
    assert (row, col) == (r, c)                                   # #B5 lands on the beam, as #B1 does
    assert exp.image_folder(1).endswith(os.sep + 'pilatus') and len(exp.frames([1])) == 3


def test_a_100k_file_is_unchanged(tmp_path):
    exp = Experiment(synth.make_dataset(str(tmp_path)))
    for n in exp.scans:
        assert 'ImageFolder' not in exp.scans[n].parameters
        if exp.scans[n].detector == 'Pilatus':
            assert exp.image_folder(n) == exp.folder
