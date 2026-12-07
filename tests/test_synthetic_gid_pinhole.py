"""synthetic.gid_pinhole (#398): GID Det_Th scans at several Qz levels on disk, in the NX school header layout.

The round trip is the point: what ``Experiment.gid_frames`` reads back is the geometry the writer meant, and
``Experiment.gid`` patches the levels into the map the truth says it should (the truth binned as the reader bins
it, ``GIDTruth.binned_map``). Tolerances, each measured on these data (2026-12-03):

* a truth with no structure in 2θ (no rods, no tilt, a flat column response) comes back to 1e-6 per cell: the
  forward model (area fraction, polarisation, exact pixel angles, the footprint's columns) is the reader's;
* with rods, response 'none' and the truth binned as the reader bins it: median 1.000, 90 % of the cells within 1 %
  (5-95 %: 0.999-1.003), the worst cells at a map's border (few frames, the β resampling of the level join) 9 %;
* the truth at the cell's centre differed by up to 20 % on a rod's flank (the pixels of a cell sit at other
  offsets in it, by frame); since #501 (2026-12-07) the map's values are put on the cells' centres, and so is the
  binned truth (``on_centres``): the truth at the centre is then within 3.5 %, the binned truth within 2.7 %;
* the default patch fits the column response; with rods it trades some of their structure into it: 5-95 % of the
  cells within 5 % (the reader's, not the data's: measured, not a bound the generator guarantees);
* joins: the level factor is the truth's within 3 σ (σ the reader's own error) and the scan factor too.
"""
import hashlib
import math
import os

import numpy as np
import pytest

from lss_core import gid as gidmod
from lss_core.experiment import Experiment
from lss_core.gid import GIDParams
from synthetic import gid_pinhole as gp

# no response fitted, and the frames' own (header) distance: these tests check the binning, the joins and the
# response against the truth as written (#483's calibration has tests of its own, below)
NOFIT = dict(response='none', distance='header')


def _hash(folder):
    h = hashlib.sha256()
    for dirpath, _, names in sorted(os.walk(folder)):
        for n in sorted(names):
            h.update(n.encode())
            with open(os.path.join(dirpath, n), 'rb') as f:
                h.update(f.read())
    return h.hexdigest()


def _files(folder):
    return sorted(os.path.relpath(os.path.join(d, n), folder) for d, _, ns in os.walk(folder) for n in ns)


@pytest.fixture(scope='module')
def three(tmp_path_factory):
    """Three levels, one scan each, scales 1, 0.8, 0.64, expected counts."""
    root = str(tmp_path_factory.mktemp('gid3'))
    spec, truth = gp.make_set(root, levels=3, points=21, seed=None, level_scales=[1, 0.8, 0.64])
    return root, spec, truth, Experiment(spec)


@pytest.fixture(scope='module')
def three_map(three):
    root, spec, truth, exp = three
    res = exp.gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), **NOFIT))
    return res, truth.binned_map(res.x, res.y)


def test_what_the_reader_reads_back_is_the_geometry_written(three):
    root, spec, truth, exp = three
    assert sorted(exp.scans) == [1, 2, 3]
    assert [exp.scans[n].command for n in (1, 2, 3)] == ['ascan  dth 14 18  20 7'] * 3
    frames, det = exp.gid_frames([1, 2, 3])
    assert len(frames) == 63 == len(truth.frames)
    c = truth.constants
    for f, t in zip(frames, truth.frames):
        lv = truth.levels[t['level']]
        assert (f.scan, f.qz) == (t['scan'], pytest.approx(lv['qz'], abs=1e-6))
        assert f.dth == pytest.approx(math.radians(t['dth_deg']), abs=1e-9)
        assert f.centre == (194 - gp.DB_COL, gp.DB_ROW) and (f.s2d, f.pdist) == (gp.S2D, gp.DP)
        assert f.wavelength == pytest.approx(gp.WAVELENGTH) and f.monitor == t['monitor']
        assert f.true_alpha == pytest.approx(math.radians(c['alpha_deg']), abs=1e-8)
        assert f.slits == pytest.approx((2.0005, 0.0999306, 0.2, 16.99976))
        assert f.params['g_l3'] == gp.G_L[2] and f.params['g_l2'] - f.params['g_l1'] == 678.0
        assert f.data.shape == (487, 195)
    # the reader groups the frames into the levels written, with the arm raised as meant
    groups = gidmod.pinhole_frames(frames, GIDParams())
    assert [len(g) for g in groups] == [21, 21, 21]
    for g, lv in zip(groups, truth.levels):
        assert math.degrees(g[0].geom.beta0) == pytest.approx(lv['beta0_deg'], abs=1e-4)
        assert g[0].geom.c0 == 47.0 and g[0].geom.r0 == 53.0 and g[0].geom.d_pinhole == 271.0
        assert math.degrees(g[0].geom.dth) == pytest.approx(14.0) and math.degrees(g[-1].geom.dth) == pytest.approx(18.0)
    # Qz = (2π/λ)(sin α + sin β0), the specular level first
    assert truth.levels[0]['beta0_deg'] == pytest.approx(truth.constants['alpha_deg'], abs=1e-3)
    for lv in truth.levels:
        q = 2 * math.pi / gp.WAVELENGTH * (math.sin(math.radians(c['alpha_deg'])) + math.sin(math.radians(lv['beta0_deg'])))
        assert q == pytest.approx(lv['qz'], rel=1e-5)


def test_up_to_the_readers_cap_of_levels(tmp_path):
    q, b = gp.level_betas(7)
    assert len(q) == 7 and np.all(np.diff(b) > 3.4) and q[0] < 0.017
    with pytest.raises(ValueError):
        gp.level_betas(gp.MAX_LEVELS + 1)
    with pytest.raises(ValueError):
        gp.level_betas([0.001])                      # below the specular level
    spec, truth = gp.make_set(str(tmp_path), levels=7, points=3, dth=(15.0, 16.0), seed=None)
    frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
    assert len(gidmod.pinhole_frames(frames, GIDParams())) == 7
    spec2, t2 = gp.make_set(str(tmp_path / 'q'), levels=[0.0161, 0.2, 0.45], points=3, dth=(15.0, 16.0), seed=None)
    assert [round(lv['qz'], 4) for lv in t2.levels] == [0.0161, 0.2, 0.45]


def test_a_truth_without_structure_comes_back_exactly(tmp_path):
    """No rods, no tilt, flat response, two levels: the forward model is the reader's own to 1e-6."""
    flat = gp.RodTruth(rods=(), diffuse=1e-5, tilt_per_deg=0.0, beta_decay_deg=1e9)
    spec, truth = gp.make_set(str(tmp_path), levels=2, points=11, seed=None, truth=flat)
    res = Experiment(spec).gid(truth.scan_numbers())                 # the default patch ('beam' since #483)
    ref = truth.map_at(res.x, res.y)
    ok = np.isfinite(res.data)
    assert ok.sum() > 10000
    assert np.max(np.abs(res.data[ok] / ref[ok] - 1)) < 1e-6
    assert res.warnings == []


def test_the_map_is_the_truth_binned_as_the_reader_bins_it(three, three_map):
    root, spec, truth, exp = three
    res, ref = three_map
    ok = np.isfinite(res.data) & np.isfinite(ref)
    rel = res.data[ok] / ref[ok]
    assert ok.sum() > 50000
    assert np.median(rel) == pytest.approx(1.0, abs=0.003)
    assert np.mean(np.abs(rel - 1) < 0.01) > 0.90
    assert np.percentile(rel, 5) > 0.99 and np.percentile(rel, 95) < 1.01
    assert np.max(np.abs(rel - 1)) < 0.15                              # the border cells
    # #501: the map's values sit on the cells' centres, so the truth there (map_at) is near them too, off by half
    # its second derivative times the pixels' spread in a cell (measured 2026-12-07: 95 % within 1.1 %, at most
    # 3.5 %, on a steep rod's flank); the truth's mean over each cell's pixels, the map before #501, is off by up
    # to 22 % (it was the reference, and map_at was off by more than 10 %)
    pt = truth.map_at(res.x, res.y)
    rel_pt = np.abs(res.data[ok] / pt[ok] - 1)
    assert np.percentile(rel_pt, 95) < 0.02 and np.max(rel_pt) < 0.06
    old = truth.binned_map(res.x, res.y, on_centres=False)
    assert np.max(np.abs(res.data[ok] / old[ok] - 1)) > 0.1
    # two rods: the brightest cell is on the stronger one, at its 2θ
    k = np.unravel_index(np.nanargmax(res.data), res.data.shape)
    assert res.x[k] == pytest.approx(truth.truth.rods[0].centre_deg, abs=0.1)


def test_level_factors_are_the_truths(three, three_map):
    """The levels were written with scales 1, 0.8, 0.64 (an absorber, a monitor reading); the join divides them out."""
    root, spec, truth, exp = three
    res, _ = three_map
    fac = res.info['join']['factors']
    for name, want in (('middle Qz', 1 / 0.8), ('high Qz', 1 / 0.64)):
        f, e = fac[name]
        assert abs(f - want) < 3 * e and e < 0.04 * want, (name, f, e, want)


def test_two_scans_per_level_and_their_factors(tmp_path):
    spec, truth = gp.make_set(str(tmp_path), levels=2, scans_per_level=2, points=15, seed=None,
                              scan_scales=[1.0, 1.1], level_scales=[1.0, 0.9])
    exp = Experiment(spec)
    assert truth.scan_numbers() == [1, 2, 3, 4] and truth.scan_numbers(level=1) == [3, 4]
    # the two scans of a level cover overlapping Det_Th ranges
    s1, s2 = truth.scans[1], truth.scans[2]
    assert s1['dth_start'] == 14.0 and s2['dth_stop'] == 18.0 and s2['dth_start'] < s1['dth_stop']
    res = exp.gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), **NOFIT))
    for lvl in res.info['levels']:
        first, second = sorted(lvl['factors'])
        f, e = lvl['factors'][second]
        assert abs(f * 1.1 - 1) < 0.04, (f, e)          # measured -2.7 %: the rods' steep flanks (module docstring)
    f, e = res.info['join']['factors']['middle Qz']
    assert abs(f * 0.9 - 1) < 0.04
    ref = truth.binned_map(res.x, res.y)
    ok = np.isfinite(res.data) & np.isfinite(ref)
    rel = res.data[ok] / ref[ok]
    assert np.median(rel) == pytest.approx(1.0, abs=0.01) and np.mean(np.abs(rel - 1) < 0.02) > 0.85


def test_a_stopped_scan_writes_its_first_frames_under_its_planned_command(tmp_path):
    """#500: NX's scan 12 (``dth 14 18 40``) stopped after 4 frames; ``stopped`` draws a level that way."""
    spec, truth = gp.make_set(str(tmp_path), levels=2, points=41, seed=None, stopped=gp.NX_STOPPED)
    with open(spec, encoding='utf-8') as f:
        text = f.read()
    second = text.split('#S 2 ')[1]
    assert second.startswith(' ascan  dth 14 18  40 7')                      # the planned scan, as NX 12's
    assert sum(1 for ln in second.splitlines() if ln[:1].isdigit()) == 4
    assert truth.scans[2]['points'] == 4 and truth.scans[2]['planned_points'] == 41
    assert truth.scans[2]['dth_stop'] == pytest.approx(14.3)
    frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
    byqz = gidmod.pinhole_frames(frames, GIDParams.for_detector((487, 195)))
    assert [len(lv) for lv in byqz] == [41, 4]
    with pytest.raises(ValueError):
        gp.make_set(str(tmp_path / 'bad'), levels=2, points=41, stopped=(None, 42))


def test_scan_factors_are_exact_where_the_truth_has_no_structure(tmp_path):
    flat = gp.RodTruth(rods=(), diffuse=1e-5, tilt_per_deg=0.0, beta_decay_deg=1e9)
    spec, truth = gp.make_set(str(tmp_path), levels=1, scans_per_level=3, points=11, seed=None, truth=flat,
                              scan_scales=[1.0, 1.1, 0.9], overlap=0.5)
    res = Experiment(spec).gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), **NOFIT))
    f = res.info['levels'][0]['factors']
    assert f[2][0] == pytest.approx(1 / 1.1, rel=1e-6) and f[3][0] == pytest.approx(1 / 0.9, rel=1e-6)


def test_the_beams_light_uses_a_mapping_of_its_own(monkeypatch):
    """The generator puts a beam's light on the footprint point each column sees from its own flat geometry
    (gp.beam_axis_points), not from the reader's pinhole.source_positions, so that an error in the reader's
    mapping does not cancel in a study (#483 review). The two agree within 0.1 mm on NX's three levels (measured:
    0.09 mm at β0 7.1°, the arm's tilt that the flat geometry leaves out)."""
    from lss_core import pinhole as ph
    worst = 0.0
    for beta0 in gp.level_betas(3)[1]:
        for dth in np.arange(10.0, 24.0, 1.0):
            g = gp._geometry(dth, math.radians(gp.ALPHA_DEG), math.radians(gp.ALPHA_DEG), math.radians(beta0), 1.0)
            pf = ph.PinholeFrame(np.zeros((1, 195)), 1.0, g, (1, 1, 1, 0, gp.S2D, gp.DP), (0, 0), 0, 0)
            ours, theirs = gp.beam_axis_points(g), ph.source_positions([pf], 195)[0]
            ok = np.isfinite(ours) & np.isfinite(theirs) & (np.abs(theirs) < 60)
            assert ok.sum() > 100
            worst = max(worst, float(np.max(np.abs(ours - theirs)[ok])))
    assert worst < 0.1

    def refused(*a, **k):
        raise AssertionError('the generator called the reader\'s mapping')
    monkeypatch.setattr(ph, 'source_positions', refused)
    assert np.isfinite(gp.beam_light(pf, gp.NX_BEAM)).all()


def test_the_fitted_column_response_stays_within_a_few_percent(tmp_path):
    """As coded: the response fitted per column (the default before #483) on frames with a smooth column response
    and rods. The fit trades part of the rods' structure into the response (a degeneracy of the method, not of the
    data)."""
    spec, truth = gp.make_set(str(tmp_path), levels=2, points=21, seed=None, response='smooth')
    res = Experiment(spec).gid(truth.scan_numbers(), params=GIDParams.for_detector((487, 195), response='fit',
                                                                                distance='header'))
    ref = truth.binned_map(res.x, res.y)
    ok = np.isfinite(res.data) & np.isfinite(ref)
    rel = res.data[ok] / ref[ok]
    assert np.median(rel) == pytest.approx(1.0, abs=0.02)
    assert np.mean(np.abs(rel - 1) < 0.05) > 0.85


def test_counts_in_equal_counts_used(three, three_map):
    """I21: the pinhole binning conserves counts. The counts the writer put in the columns the reader uses (rows
    15 to 486) are the counts each level's map used (expected counts: float32 sums, to 1e-5)."""
    root, spec, truth, exp = three
    res, _ = three_map
    for k, lvl in enumerate(res.info['levels']):
        put = sum(f['counts_in_columns'] for f in truth.frames if f['level'] == k)
        assert lvl['counts_used'] == pytest.approx(put, rel=1e-5)
        assert lvl['counts_used'] > 2e4
    # nothing outside the footprint's columns: the unused columns are empty
    f0 = exp.gid_frames([1])[0][0]
    lo, hi = truth.frames[0]['columns']
    assert np.all(f0.data[:, :lo] == 0) and np.all(f0.data[:, hi + 1:] == 0) and f0.data[:, lo:hi + 1].sum() > 0


def test_poisson_counts_follow_the_expectation_and_the_seed(tmp_path):
    kw = dict(levels=2, points=5, dth=(15.5, 17.0), monitor_jitter=0.0)
    a = str(tmp_path / 'a')
    spec, truth = gp.make_set(a, seed=3, **kw)
    exp = Experiment(spec)
    ex_spec, ex = gp.make_set(str(tmp_path / 'e'), seed=None, **kw)
    ee = Experiment(ex_spec)
    n_noisy = sum(f.data.sum() for f in exp.gid_frames(truth.scan_numbers())[0])
    n_exp = sum(f.data.sum() for f in ee.gid_frames(ex.scan_numbers())[0])
    assert n_exp > 5e4
    assert abs(n_noisy - n_exp) < 5 * math.sqrt(n_exp)                  # Poisson: 5 σ of the total
    frames = exp.gid_frames([1])[0]
    assert all(float(f.data.sum()) == int(f.data.sum()) and f.data.min() >= 0 for f in frames)   # whole counts
    spec2, _ = gp.make_set(str(tmp_path / 'b'), seed=3, **kw)
    spec3, _ = gp.make_set(str(tmp_path / 'c'), seed=4, **kw)
    assert _hash(a) == _hash(str(tmp_path / 'b')) != _hash(str(tmp_path / 'c'))
    assert _files(a) == _files(str(tmp_path / 'b'))
    # a seeded set writes only under its root
    assert all(not os.path.isabs(p) and '..' not in p for p in _files(a))
    assert 'gid' in _files(a)


def test_compression_changes_the_files_not_the_pixels(tmp_path):
    kw = dict(levels=1, points=3, dth=(15.5, 16.0), seed=2, monitor_jitter=0.0)
    s1, _ = gp.make_set(str(tmp_path / 'z'), compress=True, **kw)
    s2, _ = gp.make_set(str(tmp_path / 'n'), compress=False, **kw)
    a, b = Experiment(s1).gid_frames([1])[0], Experiment(s2).gid_frames([1])[0]
    assert all(np.array_equal(x.data, y.data) for x, y in zip(a, b))
    size = lambda r: sum(os.path.getsize(os.path.join(r, 'pilatus', n)) for n in os.listdir(os.path.join(r, 'pilatus')))
    assert size(str(tmp_path / 'z')) < 0.5 * size(str(tmp_path / 'n'))


def test_the_truth_is_stated(three):
    root, spec, truth, exp = three
    t = truth.truth
    assert len(t.rods) == 2 and truth.noise is False and truth.true_factors() == {1: 1.0, 2: 0.8, 3: 0.64}
    # rods: Gaussian in 2θ, falling with Qz
    q = t(np.array([15.45, 15.45]), np.array([0.0, 8.0]))
    assert q[0] > q[1] > 0
    assert t(15.45, 0.0) > 10 * t(14.0, 0.0)
