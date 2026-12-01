"""synthetic.pilatus1m (#338): synthetic Pilatus 1M reflectivity scans of the three real kinds.

- The reader reads them as 1M scans, with each scan's own geometry.
- The spot is where the truth says: noiseless frames give the truth's centroid.
- Each kind moves as on real frames: the still detector by D tan 2α / p, the following stage 3-4 px from the beam,
  the pre-2019 series the other way with a sideways drift.
- They look like the real frames: the same statistics measured on real frames (``CALIBRATION``) fall in the real
  ranges.
- The mask is the 1M's, and the output is deterministic.
- The reader's 1M box (#238, ``SpotTrack``) follows all three kinds, frame by frame.
"""
import math

import numpy as np
import pytest
from PIL import Image

from lss_core import images
from lss_core import reflectivity as refl
from lss_core.experiment import Experiment
from synthetic import pilatus1m as p1m


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    return p1m.make_run(str(tmp_path_factory.mktemp('p1m')))


@pytest.fixture(scope='module')
def clean(tmp_path_factory):
    return p1m.make_run(str(tmp_path_factory.mktemp('p1m_clean')), noise=False)


def _stats(path, f):
    """The real frames' statistics (private measure_spots.py), on the TIFF as stored: sigma along / across from
    the 7 x 7 core's second moments, the streak's share (a 5-wide strip 6-60 px out, of a 121 x 31 box), the
    background per pixel and the net over it."""
    a = np.asarray(Image.open(path)).astype(float)
    a[a < 0] = 0
    r, c = int(round(f.file_row)), int(round(f.file_col))
    band = np.concatenate([a[r - 15:r + 16, c - 80:c - 40].ravel(), a[r - 15:r + 16, c + 40:c + 80].ravel()])
    bg = np.median(band)
    core = np.clip(a[r - 3:r + 4, c - 3:c + 4] - bg, 0, None)
    rr, cc = np.mgrid[-3:4, -3:4]
    s = core.sum()
    mr, mc = (rr * core).sum() / s, (cc * core).sum() / s
    sa = math.sqrt(((rr - mr) ** 2 * core).sum() / s)
    sx = math.sqrt(((cc - mc) ** 2 * core).sum() / s)
    strip = (a[r + 6:r + 61, c - 2:c + 3] - bg).sum() + (a[r - 60:r - 5, c - 2:c + 3] - bg).sum()
    tot = (a[r - 60:r + 61, c - 15:c + 16] - bg).sum()
    net = (a[r - 15:r + 16, c - 15:c + 16] - bg).sum()
    return sa, sx, strip / tot, bg / f.seconds, net / max(bg, 0.5)


def test_the_reader_reads_three_1m_scans(run):
    spec, truth = run
    exp = Experiment(spec)
    assert sorted(exp.scans) == [1, 2, 3]
    for n, kind in zip((1, 2, 3), ('moving', 'following', 'reversed')):
        k = p1m.PRESETS[kind]
        p = exp.scans[n].parameters
        assert p['DetectorModel'] == 'Pilatus 1M' and p['ImageFolder'] == 'pilatus1m'
        assert list(p['DBPos']) == list(k.beam) and p['S2D_Dist'] == k.distance
        frames = exp.frames([n])
        assert len(frames) == len(k.qz)
        assert images.read_pilatus(frames[0].path).shape == (p1m.W, p1m.H)       # 981 x 1043 as presented
    assert len(truth) == 6 + 9 + 12


def test_noiseless_spots_sit_at_the_truth(clean):
    _, truth = clean
    for f in truth:
        img = np.asarray(images.read_pilatus(f.path, cache=False), float)
        r, c = int(round(f.reader_row)), int(round(f.reader_col))
        w = np.clip(img[r - 2:r + 3, c - 2:c + 3] - f.background, 0, None)
        rr, cc = np.mgrid[r - 2:r + 3, c - 2:c + 3]
        assert abs((rr * w).sum() / w.sum() - f.reader_row) < 0.35, f
        assert abs((cc * w).sum() / w.sum() - f.reader_col) < 0.35, f
        assert img[r, c] > 10 * max(f.background, 1)          # real faint frames: about 9x


def test_each_kind_moves_as_on_real_frames(run):
    _, truth = run
    by = {k: [f for f in truth if f.kind == k] for k in p1m.PRESETS}
    # moving: D tan 2α / p toward smaller reader columns, the reader's own prediction, 740 px per Å⁻¹
    k = p1m.PRESETS['moving']
    beam_col = p1m.H - 1 - k.beam[1]
    for f in by['moving']:
        assert f.reader_col - beam_col == pytest.approx(refl.spot_shift(f.qz, k.wavelength, k.distance), abs=1e-6)
        assert not f.tracking
    slope = np.polyfit([f.qz for f in by['moving']], [f.file_row - k.beam[1] for f in by['moving']], 1)[0]
    assert 735 < slope < 760                                     # real: 742-758 px per Å⁻¹
    # following: 3.5 px from the beam, except the first frame, still where a still detector would put it
    k = p1m.PRESETS['following']
    first, rest = by['following'][0], by['following'][1:]
    assert not first.tracking and first.file_row - k.beam[1] == pytest.approx(
        p1m.still_shift(0.2, k.wavelength, k.distance)) and 140 < first.file_row - k.beam[1] < 155
    assert all(f.tracking and 3 <= f.file_row - k.beam[1] <= 4 for f in rest)
    # reversed: toward smaller file rows (larger reader columns), 450 px per Å⁻¹, 47 px per Å⁻¹ sideways
    k = p1m.PRESETS['reversed']
    for f in by['reversed']:
        assert f.file_row - k.beam[1] == pytest.approx(-450 * f.qz)
        assert f.file_col - k.beam[0] == pytest.approx(47 * f.qz)
        assert f.reader_col > p1m.H - 1 - k.beam[1]


def test_spots_stay_out_of_the_gaps(run):
    _, truth = run
    for f in truth:
        r = int(round(f.file_row))
        assert all(not (a - 3 <= r <= b + 3) for a, b in p1m.GAP_ROWS), f
        c = int(round(f.file_col))
        assert all(not (a - 3 <= c <= b + 3) for a, b in p1m.GAP_COLS), f


def test_they_look_like_the_real_frames(run):
    """The statistics measured on real frames, measured the same way on the synthetic ones, fall in the real
    ranges (CALIBRATION; a margin of 15 % on the widths, for one draw)."""
    _, truth = run
    for kind, cal in p1m.CALIBRATION.items():
        fs = [f for f in truth if f.kind == kind and (f.tracking or kind != 'following')]
        st = np.array([_stats(f.path, f) for f in fs])
        lo, hi = cal['sigma_along']
        assert lo * 0.85 <= np.median(st[:, 0]) <= hi * 1.15, (kind, st[:, 0])
        lo, hi = cal['sigma_across']
        assert lo * 0.85 <= np.median(st[:, 1]) <= hi * 1.15, (kind, st[:, 1])
        lo, hi = cal['streak_share']
        assert lo - 0.03 <= np.median(st[:, 2]) <= hi, (kind, st[:, 2])
        bg = cal['background_per_px_s']
        lo, hi = (bg, bg) if np.isscalar(bg) else bg
        # the median pixel of a Poisson background is an integer: compare within one count per frame
        assert lo - 1.0 / fs[0].seconds <= np.median(st[:, 3]) <= hi + 1.0 / fs[0].seconds, (kind, st[:, 3])
        lo, hi = cal['net_over_bg_px']
        assert lo / 3 <= st[:, 4].min() and st[:, 4].max() <= hi * 3, (kind, st[:, 4])


def test_mask_and_determinism(tmp_path):
    spec, truth = p1m.make_run(str(tmp_path / 'a'), kinds=('moving',), seed=7)
    _, truth2 = p1m.make_run(str(tmp_path / 'b'), kinds=('moving',), seed=7)
    a = np.asarray(Image.open(truth[0].path))
    b = np.asarray(Image.open(truth2[0].path))
    assert a.dtype == np.int32 and a.shape == (p1m.H, p1m.W)
    assert (a == b).all()
    for r0, r1 in p1m.GAP_ROWS:
        assert (a[r0:r1 + 1] == -1).all()
    for c0, c1 in p1m.GAP_COLS:
        assert (a[:, c0:c1 + 1] == -1).all()
    assert (a == -2).sum() == 200
    _, truth3 = p1m.make_run(str(tmp_path / 'c'), kinds=('moving',), seed=8)
    assert not (np.asarray(Image.open(truth3[0].path)) == a).all()


def test_the_reader_follows_the_moving_spot(clean):
    """Today's 1M box (#239) finds a still detector's spot: the net values go as the spots' counts."""
    spec, truth = clean
    exp = Experiment(spec)
    r = exp.reflectivity([1], errors='legacy', rrf=False, low_qz_slit=False)
    net = r.per_scan[1][:, 1]
    counts = np.array([f.counts for f in truth if f.scan == 1])
    # the box holds the spot's core; its share is the same in every frame (same shape), so ratios agree
    assert np.allclose(net / net[0], counts / counts[0], rtol=0.02)


def _box_holds_the_spot(spec, truth, scan):
    exp = Experiment(spec)
    r = exp.reflectivity([scan], errors='legacy', rrf=False, low_qz_slit=False)
    net = r.per_scan[scan][:, 1]
    counts = np.array([f.counts for f in truth if f.scan == scan])
    return np.allclose(net / net[0], counts / counts[0], rtol=0.05) and net.min() > 0


def test_the_reader_follows_a_following_scan(clean):
    """#238 fixed: the spot stays by the beam pixel after a first frame 148 px out (the stage not yet moved)."""
    assert _box_holds_the_spot(*clean, 2)


def test_the_reader_follows_a_reversed_scan(clean):
    """#238 fixed: the pre-2019 spot moves the other way, by less, and sideways."""
    assert _box_holds_the_spot(*clean, 3)


@pytest.mark.parametrize('seed', [0, 1, 2])
@pytest.mark.parametrize('lag', [True, False])
def test_every_frames_spot_is_found_where_the_truth_puts_it(tmp_path, seed, lag):
    """With noise, each kind, the first frame of a following scan lagging or not: the ROI's centre is the true
    spot's nearest pixel (within 1 px; 0.75 px at worst over seeds 0-5 when measured, 2026-12-01)."""
    spec, truth = p1m.make_run(str(tmp_path), seed=seed, first_frame_lag=lag)
    exp = Experiment(spec)
    spots = {}
    for n in (1, 2, 3):                        # the kinds don't overlap in Qz: one scan at a time
        spots.update(exp.reflectivity([n], errors='legacy', rrf=False, low_qz_slit=False).spots)
    assert len(spots) == len(truth)
    for f in truth:
        col, row, found = spots[(f.scan, f.point)]
        assert found and abs(col - f.reader_col) <= 1 and abs(row - f.reader_row) <= 1, (f, col, row)
