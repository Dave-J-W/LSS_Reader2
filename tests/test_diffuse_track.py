"""Experiment.diffuse_track (#399 part 4, Task 5; ruling 4 of the plan): the diffuse band's background-subtracted
intensity frame by frame against time, the experiment layout's GIXOS Dynamics. Per frame it is that frame's cut with
the background (Experiment.cut, Task 2), its points summed; the times are point_times'; the trend is
lss_core.trends.compare at its own defaults; the recipe is remade by lss_core.live.

The error of a frame's sum is checked twice: against the background-subtracted frame summed over the cut's pixels
directly (the monitor amplitudes of one frame added linearly, as the budget model has them), and against the spread
of Poisson replicates of a known truth (a monitor error drawn too), where the points summed in quadrature as if
independent come out too small. Data: the synthetic GIXOS set of tests/test_gioxs_core.py (tests/synthetic/
gid_pinhole), made in tmp_path."""
import os
import shutil

import numpy as np
import pytest

from lss_core import gioxs as gioxsmod
from lss_core import live, trends
from lss_core.errors import as_model
from lss_core.experiment import Experiment
from synthetic import gid_pinhole as gp
from test_gioxs_core import BACKGROUND, POINTS, SAMPLE, gixos_set
from lss_core.prereduce import PreReduction

BG_ALL = {3: list(range(POINTS))}


@pytest.fixture(scope='module')
def spec(tmp_path_factory):
    path, _truth = gixos_set(tmp_path_factory.mktemp('track'))
    return path


def _same_compare(a, b):
    assert a.best == b.best and a.stable == b.stable and set(a.fits) == set(b.fits)
    assert np.array_equal(a.t, b.t) and np.array_equal(a.y, b.y) and np.array_equal(a.sigma, b.sigma)
    for m in a.fits:
        assert a.fits[m].ok == b.fits[m].ok
        if a.fits[m].ok:
            assert np.array_equal(a.fits[m].params, b.fits[m].params)


def _clock(exp, frames):
    """Seconds since the first frame began, at the middle of each frame: the scan's point times plus half its count
    (Experiment.point_times and the Seconds column), by hand."""
    starts, mids = [], []
    for scan, point in frames:
        st = float(exp.point_times(scan).start[point])
        sec = float(exp.scans[scan].columns['Seconds'][point])
        starts.append(st)
        mids.append(st + sec / 2)
    return np.array(mids) - min(starts)


def test_the_track_is_each_frames_cut_summed_by_hand(spec):
    exp = Experiment(spec)
    tr = exp.diffuse_track(list(SAMPLE), background=list(BACKGROUND))
    frame0 = exp.gioxs_frame(list(SAMPLE))
    assert tr.band == gioxsmod.default_band(frame0.beam) and tr.direction == 'Pix V'      # the direct beam ± 4
    assert tr.background == BG_ALL and tr.background_factor == 1.0 and tr.scans == list(SAMPLE)
    cut = exp.cut(list(SAMPLE), 'Pix V', tr.band, summed=False, background=BG_ALL)
    assert len(cut.cuts) == len(tr.y) == POINTS * len(SAMPLE)
    assert np.array_equal(tr.y, [float(np.sum(np.asarray(c, float)[:, 1])) for c in cut.cuts])
    assert tr.labels == cut.labels and tr.frames == [(s, p) for s in SAMPLE for p in range(POINTS)]
    # the times: point_times plus half the count, on one clock over both scans
    assert tr.time == 'clock' and np.allclose(tr.t, _clock(exp, tr.frames), rtol=0, atol=1e-9)
    assert tr.t[0] > 0 and np.all(np.diff(tr.t) > 0)
    # compare is trends.compare of those numbers, with its defaults, given the frames' own errors
    _same_compare(tr.compare, trends.compare(tr.t, tr.y, tr.sigma_frame))
    assert np.all(tr.sigma > tr.sigma_frame) and tr.shared > 0
    assert np.allclose(tr.sigma ** 2, tr.sigma_frame ** 2 + tr.shared ** 2, rtol=1e-12)
    # a horizontal band of rows, without a background: the frames' errors are the whole errors
    tr2 = exp.diffuse_track(list(SAMPLE), (100, 140), direction='Pix H')
    cut2 = exp.cut(list(SAMPLE), 'Pix H', (100, 140), summed=False)
    assert np.array_equal(tr2.y, [float(np.sum(np.asarray(c, float)[:, 1])) for c in cut2.cuts])
    assert tr2.background is None and tr2.shared == 0.0 and np.array_equal(tr2.sigma, tr2.sigma_frame)
    _same_compare(tr2.compare, trends.compare(tr2.t, tr2.y, tr2.sigma))
    # a typed band, a factor, some points
    tr3 = exp.diffuse_track(list(SAMPLE), (40, 50), background=BG_ALL, background_factor=0.7,
                            points={1: [0, 2], 2: [1, 3]})
    cut3 = exp.cut(list(SAMPLE), 'Pix V', (40, 50), summed=False, background=BG_ALL, background_factor=0.7,
                   points={1: [0, 2], 2: [1, 3]})
    assert tr3.frames == [(1, 0), (1, 2), (2, 1), (2, 3)]
    assert np.array_equal(tr3.y, [float(np.sum(np.asarray(c, float)[:, 1])) for c in cut3.cuts])


def test_exposure_time_and_what_cannot_be_made(spec):
    exp = Experiment(spec)
    tr = exp.diffuse_track(list(SAMPLE), time='exposure')
    sec = np.array([float(exp.scans[s].columns['Seconds'][p]) for s, p in tr.frames])
    assert tr.time == 'exposure' and np.allclose(tr.t, np.cumsum(sec) - sec / 2, rtol=0, atol=1e-12)
    assert any(n.startswith('exposure:') for n in tr.notes)
    with pytest.raises(ValueError, match='direction'):
        exp.diffuse_track(list(SAMPLE), direction='Q H')
    with pytest.raises(ValueError, match='time'):
        exp.diffuse_track(list(SAMPLE), time='dose')
    with pytest.raises(ValueError, match='rows'):
        exp.diffuse_track(list(SAMPLE), direction='Pix H')            # a horizontal band has no default
    with pytest.raises(ValueError, match='high not below low'):
        exp.diffuse_track(list(SAMPLE), (50, 40))


def test_a_frames_sum_error_is_the_background_subtracted_frame_summed_directly(spec):
    """The brute-force reference: each frame read, normalised and the background subtracted as Experiment.cut does
    it, summed over the cut's pixels (every row; the columns int(low) to int(high), both included, as the window's Line/Area
    Cuts take them), its variance the counting parts of all those pixels plus, in the budget model, each frame's
    monitor amplitude over the whole region squared (lss_core.errors.MonitorTerms)."""
    from TwoDDetector import TwoDDetector
    from lss_core import normalise as norm
    exp = Experiment(spec)
    model = as_model('budget')
    fac = 0.8
    band = (43.0, 51.0)
    tr = exp.diffuse_track(list(SAMPLE), band, background=BG_ALL, errors='budget', background_factor=fac)
    B, eB, bterms = exp._background_image(BG_ALL, 'budget', PreReduction())
    region = np.s_[:, int(band[0]):int(band[1]) + 1]
    det = TwoDDetector('Pilatus')
    det.errors = model
    want_y, want_var = [], []
    for k, f in enumerate(exp.frames(list(SAMPLE))):
        det.openFile(f.path)
        d, e, _af, _g = exp._frame_normalised(det, f, PreReduction(), model)
        t = norm.frame_terms(('', k), d, f.monitor, model)
        t.extend(bterms, -fac)
        want_y.append(float(np.sum((d - fac * B)[region])))
        want_var.append(float(np.sum(e[region] ** 2 + fac ** 2 * eB[region] ** 2)) + float(t.variance(region)))
    shared2 = float(np.sum(fac ** 2 * eB[region] ** 2)) + fac ** 2 * float(bterms.variance(region))
    assert np.allclose(tr.y, want_y, rtol=1e-12, atol=0)
    assert np.allclose(tr.sigma, np.sqrt(want_var), rtol=1e-9, atol=0)
    assert np.isclose(tr.shared, np.sqrt(shared2), rtol=1e-9)
    # the cut's points summed in quadrature, as if their monitor parts were independent: too small here
    cut = exp.cut(list(SAMPLE), 'Pix V', band, summed=False, background=BG_ALL, errors='budget',
                  background_factor=fac)
    naive = np.array([np.sqrt(np.sum(np.asarray(c, float)[:, 2] ** 2)) for c in cut.cuts])
    assert np.all(naive < 0.95 * tr.sigma)
    # in the legacy model there are no amplitudes: the points in quadrature are the error
    leg = exp.diffuse_track(list(SAMPLE), band, background=BG_ALL, errors='legacy')
    cut = exp.cut(list(SAMPLE), 'Pix V', band, summed=False, background=BG_ALL, errors='legacy')
    assert all(m == {} for m in cut.monitor)
    assert np.allclose(leg.sigma, [np.sqrt(np.sum(np.asarray(c, float)[:, 2] ** 2)) for c in cut.cuts], rtol=1e-12)


def _replicate(spec, mus, folder, rng, u_monitor):
    """A Poisson replicate of the noiseless set (its SPEC file ``spec``; ``mus``, {frame file name: expected counts}
    of the frames the test reads) in ``folder``: every frame's counts drawn from its expected counts times (1 + ε),
    ε ~ N(0, u_monitor) per frame, while the SPEC file's Monc stays as written: a monitor that misread the flux by ε."""
    os.makedirs(os.path.join(folder, 'pilatus'))
    shutil.copy(spec, os.path.join(folder, 'gixos'))
    for name, mu in mus.items():
        eps = u_monitor * rng.standard_normal()
        gp.write_frame(os.path.join(folder, 'pilatus', name), rng.poisson(mu * (1 + eps)).astype(np.int64), False)
    return os.path.join(folder, 'gixos')


def _own(dev, s):
    """Each frame's deviation about its replicate's mean, over its exact standard deviation when the frames'
    deviations are independent with σ ``s``: var(dev_i − mean) = s_i² (1 − 2/n) + Σ s_j² / n² (the one background
    drawn for all frames cancels in it)."""
    n = len(dev)
    return (dev - dev.mean()) / np.sqrt(s ** 2 * (1 - 2.0 / n) + np.sum(s ** 2) / n ** 2)


def _replicate_pulls(tmp_path, monkeypatch, replicates, seed):
    """(pulls, naive pulls, frames about their replicate's mean over σ_frame and over σ, each replicate's mean pull)
    of ``replicates`` Poisson replicates of a noiseless GIXOS set (one background frame, so that its shared part,
    half of σ here, is large enough to be seen; errors='budget'). Made cheap without changing what is checked: only
    the frames the track reads are written; trends.compare, which the replicates do not check, is not run; the
    points summed in quadrature (naive) come from the very cut the track summed, not a second one."""
    from lss_core import trends as trendsmod
    from lss_core.images import read_pilatus
    truth = gp.RodTruth(rods=(), tilt_per_deg=0.0, diffuse=2e-3)
    q = 1.001 * float(gp.level_betas(1)[0][0])
    noiseless, _t = gp.make_set(str(tmp_path / 'truth'), name='gixos', levels=[q, q], scans_per_level=2,
                                points=POINTS, dth=(0.3, 0.3), seed=None, truth=truth, level_scales=[1.0, 0.4],
                                sample_h=[None, gp._P_VALUES['Sample_H'] - 1.0], compress=False)
    bg = {3: [0]}
    kw = dict(background=bg, errors='budget')
    want = Experiment(noiseless).diffuse_track(list(SAMPLE), **kw).y
    src = os.path.join(os.path.dirname(noiseless), 'pilatus')
    used = ['gixos_SCAN-%d_%04d.tif' % (s, p) for s in SAMPLE for p in range(POINTS)] + ['gixos_SCAN-3_0000.tif']
    mus = {name: np.asarray(read_pilatus(os.path.join(src, name)), float) for name in used}
    cuts = []
    real_cut = Experiment.cut

    def cut(self, *a, **k):
        res = real_cut(self, *a, **k)
        cuts.append(res)
        return res
    monkeypatch.setattr(Experiment, 'cut', cut)
    monkeypatch.setattr(trendsmod, 'compare', lambda *a, **k: None)
    rng = np.random.default_rng(seed)
    pulls, naive_pulls, own_frame, own_whole, means = [], [], [], [], []
    for r in range(replicates):
        exp = Experiment(_replicate(noiseless, mus, str(tmp_path / ('r%d' % r)), rng, 4e-4))
        tr = exp.diffuse_track(list(SAMPLE), **kw)
        naive = np.array([np.sqrt(np.sum(np.asarray(c, float)[:, 2] ** 2)) for c in cuts[-1].cuts])
        dev = tr.y - want
        pulls += list(dev / tr.sigma)
        means.append(float(np.mean(dev / tr.sigma)))
        naive_pulls += list(dev / naive)
        own_frame += list(_own(dev, tr.sigma_frame))
        own_whole += list(_own(dev, tr.sigma))
    return np.array(pulls), np.array(naive_pulls), np.array(own_frame), np.array(own_whole), np.array(means)


@pytest.mark.slow
def test_the_errors_cover_poisson_replicates_of_a_known_truth(tmp_path, monkeypatch):
    """Known truth: the noiseless set's track. Over 100 replicates (counts Poisson, each frame's flux off its Monc by
    the budget model's 0.04 %), the frames' sums scatter about the truth as ``sigma`` says (pulls' SD 1), and each
    frame about its replicate's mean (one background drawn for all, which cancels) as ``sigma_frame`` says; summed in
    quadrature as if independent, the cut's points give pulls 1.15 × larger here (the monitor part counted too
    small). Slow (about 10 s): the quick suite runs the smoke version below."""
    pulls, naive, own_frame, own_whole, m = _replicate_pulls(tmp_path, monkeypatch, 100, 20261212)
    sd = float(np.std(pulls))
    assert 0.93 < sd < 1.07, sd                                      # seeds 1-7 gave 0.976-1.032
    assert abs(m.mean()) < 3 * m.std() / np.sqrt(len(m)), (m.mean(), m.std())     # one background per replicate
    assert float(np.std(naive)) > 1.1 * sd                           # the points in quadrature: 1.15 × too small
    sdf = float(np.std(own_frame))
    assert 0.92 < sdf < 1.08, sdf                                    # 700 dof: ±2.7 % (1σ)
    assert float(np.std(own_whole)) < 0.9 * sdf                      # the whole errors: too large for the scatter
    #                                                                  between frames (× √(1 − 0.25) here)


def test_the_errors_cover_poisson_replicates_smoke(tmp_path, monkeypatch):
    """The replicate check above, small enough for the quick suite (12 replicates, 96 pulls): only the gross
    failures are looked for, a σ off by a third, or the points in quadrature not smaller than the exact sum's σ."""
    pulls, naive, own_frame, own_whole, _m = _replicate_pulls(tmp_path, monkeypatch, 12, 448)
    sd = float(np.std(pulls))
    assert 0.7 < sd < 1.35, sd
    assert float(np.std(naive)) > 1.1 * sd
    assert 0.7 < float(np.std(own_frame)) < 1.35
    assert float(np.std(own_whole)) < 0.9 * float(np.std(own_frame))


def test_the_recipe_is_remade_by_live(spec):
    exp = Experiment(spec)
    tr = exp.diffuse_track(list(SAMPLE), (40, 50), background=BG_ALL, background_factor=0.9, time='exposure')
    assert tr.recipe.startswith("track = exp.diffuse_track([1, 2], (40.0, 50.0), background={3: [0, 1, 2, 3]}, "
                                "direction='Pix V', time='exposure', errors=")
    for k in ('absfac=None', 'monitor_gain=True', 'per_photon=False', 'background_factor=0.9',
              'ignore_negative=False', 'db_pos=None'):
        assert k in tr.recipe
    assert 'diffuse_track' in live.METHODS and live.KINDS['diffuse_track'] == 'other'
    call, again, used, pts = live.remake(tr.recipe, list(SAMPLE), Experiment(spec))
    assert call.method == 'diffuse_track' and used == list(SAMPLE) and pts is None
    for a in ('t', 'y', 'sigma', 'sigma_frame'):
        assert np.array_equal(getattr(again, a), getattr(tr, a))
    assert again.recipe == tr.recipe and again.band == tr.band and again.time == 'exposure'
    kind, its = live.item_for(call, again, used)
    (k0, mine, rec), = gioxsmod.track_items(tr)
    assert kind == k0 == gioxsmod.TRACK_KIND == 'other' and rec == tr.recipe and len(its) == 1
    assert its[0]['label'] == mine['label'] == 'diffuse track, columns 40:50'
    assert np.array_equal(its[0]['data'], mine['data']) and its[0]['columns'] == ['t', 'I', 'dI', 'dI_frame']
    assert its[0]['trends'][0][0] == 'intensity' and its[0]['time_axis'] == 'exposure'
    from lss_core import workbook
    assert workbook.content_key(kind, **its[0]) == workbook.content_key(kind, **mine)   # remade: not stale
    # no background: written background=None, and the remake subtracts nothing
    tr0 = exp.diffuse_track(list(SAMPLE))
    assert 'background=None' in tr0.recipe and '(43.0, 51.0)' in tr0.recipe          # the band used, named
    _c, again0, _u, _p = live.remake(tr0.recipe, list(SAMPLE), Experiment(spec))
    assert np.array_equal(again0.y, tr0.y) and again0.background is None
