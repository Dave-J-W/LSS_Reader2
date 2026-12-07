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


def _write_1m_reflectivity(root, name='r1', short=(0, 0, 5, 0)):
    """A 1M reflectivity scan as #236 measured it: the spot on the beam's row, D tan 2α / p columns from the
    beam at smaller column index (in the reader's frame), each point ``short`` pixels nearer the beam than
    that (the measured shortfall far out), amplitudes known."""
    from lss_core import reflectivity as refl
    os.makedirs(os.path.join(root, 'pilatus1m'))
    yy, xx = np.mgrid[:H, :W]
    qz = np.array([0.02, 0.03, 0.04, 0.05])
    amp = np.array([5000.0, 2000.0, 800.0, 300.0])
    col_beam = H - BEAM_RAW[1] - 1                       # the beam's column in the reader's frame (442)
    rows = []
    for j, q in enumerate(qz):
        shift = refl.spot_shift(q, synth.WAVELENGTH, D_1M) + short[j]
        c = col_beam + shift                              # reader's column of the spot
        y_raw, x_raw = H - 1 - c, BEAM_RAW[0]             # back to the raw TIFF (reader: rot90 by 3)
        raw = 3 + amp[j] * np.exp(-((xx - x_raw) ** 2 + (yy - y_raw) ** 2) / (2 * 1.5 ** 2))
        raw[BEAM_RAW[1] - 2:BEAM_RAW[1] + 3, BEAM_RAW[0] - 2:BEAM_RAW[0] + 3] += 50   # a little direct beam
        Image.fromarray(np.round(raw).astype(np.int32)).save(
            os.path.join(root, 'pilatus1m', '%s_SCAN-%d_%04d.tif' % (name, 1, j)))
        rows.append([0, 0, q, 1.0, synth.MONITOR, 1.0e4])
    head = synth._header(1, 'hklscan 0 0 0 0 0.02 0.05 3 1', name, qz[0], image=False)
    head += ['#B0 %s_SCAN-1_0000.tif' % name, '#B5 %d %d %g 0' % (BEAM_RAW[0], BEAM_RAW[1], D_1M)]
    cols = ['H', 'K', 'L', 'Seconds', 'Monc', 'Pilatus1M']
    text = '\n'.join(head + ['#N %d' % len(cols), '#L ' + '  '.join(cols)]
                     + [' '.join('%.6g' % v for v in r) for r in rows]) + '\n\n'
    path = os.path.join(root, name)
    synth.write_spec(path, text)
    return path, qz, amp


def test_1m_reflectivity_finds_the_spot_along_the_row(tmp_path):
    """#238: the box follows the spot (D tan 2α / p along the row, 28–69 px
    here), found frame by frame (SpotTrack) even 5 px short of where its
    motion so far put it; the curve's shape is the spots' amplitudes. The
    100K's rule (the box at the beam pixel) finds nothing there."""
    from lss_core import reflectivity as refl
    from TwoDDetector import TwoDDetector
    path, qz, amp = _write_1m_reflectivity(str(tmp_path))
    exp = Experiment(path)
    r = exp.reflectivity([1], errors='legacy', rrf=False, low_qz_slit=False)
    net = r.per_scan[1][:, 1]
    assert np.allclose(net / net[0], amp / amp[0], rtol=0.01)
    # offsets from where the box expected the spot (#238, 2026-12-01; before, from D tan 2α / p: point 2 only):
    # the first frame's from the beam pixel, then each from the geometry fitted to the spots before it (#464,
    # 2026-12-07; before, the last spot scaled by Qz: 5 px at point 2), so the 5 px short spot of point 2 and the
    # step back out at point 3 are reported (> 2 px)
    assert [o[:3] for o in r.beam_offsets] == [(1, 0, -28), (1, 2, 4), (1, 3, -7)]
    assert all(found for (_, _, found) in r.spots.values()) and len(r.spots) == 4
    f = exp.frames([1])[0]
    det = TwoDDetector('Pilatus')
    img = np.asarray(images.read_pilatus(f.path), float)
    row, info = refl.frame_row(det, img, np.sqrt(img), f.monitor, f.beam_xy, f.qz, (21, 11), 0.5, 'H', f.distance,
                               False)
    assert abs(row[1]) < 0.02 * net[0]                               # the beam-pixel box misses the spot
    row, info = refl.frame_row(det, img, np.sqrt(img), f.monitor, f.beam_xy, f.qz, (21, 11), 0.5, 'H', f.distance,
                               False, axis='columns', shift=refl.spot_shift(f.qz, synth.WAVELENGTH, D_1M),
                               search=refl.SEARCH_1M)
    assert info['slit'] == [11, 21] and row[1] == pytest.approx(net[0])
    assert refl.spot_shift(0.02, synth.WAVELENGTH, D_1M) == pytest.approx(-27.5, abs=0.1)
    with pytest.raises(ValueError):
        refl.frame_row(det, img, np.sqrt(img), f.monitor, f.beam_xy, f.qz, (21, 11), 0.5, 'H', f.distance, False,
                       axis='diagonal')


def _spot_frame(spot=None, hot=None, shape=(60, 400), bg=2.0, amp=400.0, seed=0):
    """A frame in the reader's orientation: Poisson background, a spot (col, row) of σ 1.5 px, a hot pixel."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    lam = np.full(shape, bg)
    if spot is not None:
        lam = lam + amp * np.exp(-((xx - spot[0]) ** 2 + (yy - spot[1]) ** 2) / (2 * 1.5 ** 2))
    img = rng.poisson(lam).astype(float)
    if hot is not None:
        img[hot[1], hot[0]] = hot[2]
    return img


def test_spot_track_predicts_from_the_geometry_and_searches_about_it():
    """SpotTrack (#238): the first frame searched D tan 2α / p either way along the row; later frames about where
    the geometry fitted to the spots so far puts it (#464), ``half_window`` either way; offsets in the reader's
    frame."""
    from lss_core import reflectivity as refl
    t = refl.SpotTrack(synth.WAVELENGTH, D_1M)
    beam = [200, 30]
    s = abs(refl.spot_shift(0.02, synth.WAVELENGTH, D_1M))
    c0, c1, r0, r1 = t.region(beam, 0.02, (60, 400))
    assert (c0, c1) == (int(np.floor(200 - s)) - refl.SEARCH_1M, int(np.ceil(200 + s)) + refl.SEARCH_1M)
    assert (r0, r1) == (30 - refl.SEARCH_1M, 30 + refl.SEARCH_1M)
    assert t.predict(0.02) == (0.0, 0.0)
    t.add(0.02, (180, 31), beam)
    pc, pr = t.predict(0.04)            # a spot 20 px out where a still 1M puts it 27.5: coupling 0.27, roll 3°
    assert pc == pytest.approx(-40.0, abs=0.5) and 0.9 <= pr <= 2.0   # one spot cannot tell a roll from the beam
    #                                                                  pixel's error: about twice along, 1-2 px across
    h = t.half_window(0.04)
    assert refl.GEOM_WINDOW < h <= refl.SEARCH_1M
    c0, c1, r0, r1 = t.region(beam, 0.04, (60, 400))
    assert c0 <= 200 + pc - h + 1 and c1 >= 200 + pc + h - 1 and r0 <= 32 - h + 1 and r1 >= 32 + h - 1
    assert t.region(beam, 0.04, (40, 170))[1] == 169             # inside the frame


def test_spot_track_outlasts_a_hot_pixel_and_a_dark_frame():
    """A hot pixel 3 × the spot's peak loses to the spot's 3 × 3 box; a frame with no spot is not found (the ROI at
    the prediction) and leaves the track as it was, so the next frame's spot is found."""
    from lss_core import reflectivity as refl
    from TwoDDetector import TwoDDetector
    det = TwoDDetector('Pilatus')
    t = refl.SpotTrack(synth.WAVELENGTH, D_1M)
    beam_xy = (400 - 200 - 1, 30)                              # the reader's beam pixel (200, 30)
    img = _spot_frame(spot=(170, 30), hot=(230, 35, 1200.0))
    assert t.follow(det, img, np.sqrt(img), 1.0, beam_xy, 0.03) == (170, 30)
    dark = _spot_frame(seed=1)
    start, found, _ = t.seed(dark, [200, 30], 0.04)
    assert not found and start == [160, 30]                    # the prediction: -30 px x 0.04 / 0.03
    assert t.follow(det, dark, np.sqrt(dark), 1.0, beam_xy, 0.04) is None and len(t.history) == 1
    img = _spot_frame(spot=(160, 30), seed=2)
    row, info = refl.frame_row(det, img, np.sqrt(img), 1.0, beam_xy, 0.04, (21, 11), 0.5, 'H', D_1M, False,
                               axis='columns', track=t)
    assert info['found'] and info['centre'] == (160, 30) and info['expected'] == (160, 30)
    assert info['search'][0] <= 160 <= info['search'][1] and len(t.history) == 2
    with pytest.raises(ValueError):
        refl.frame_row(det, img, np.sqrt(img), 1.0, beam_xy, 0.04, (21, 11), 0.5, 'H', D_1M, False, track=t)
