"""#245 items 2 and 3 (from Reflection guy's #244): the factors' part of a pinhole GID map's error.

- The scans of a level are joined along 2θ by fitted factors; their errors reach the map since 2026-11-29
  (before, they were fitted, applied and only logged).
- The Qz-level factors are a chain: each level is fitted against the levels joined before it, and on cells
  whose scans were themselves joined, so the errors are correlated. Every (level, scan) unit's log scale is a
  linear sum of independent noises (each join's own fit error), and a bin is given √(hᵀ C h), h the units'
  shares of its weight. Before, it was Σ g_k · (own error)_k: linear, with no chain and no scan joins.
- Checked against replicates with a known truth (``test_replicates_agree_with_the_reported_errors``, slow)."""
import dataclasses
import math

import numpy as np
import pytest

from lss_core import gid as gm, pinhole as ph, uncertainty
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'
NR, NC = 487, 195


def test_factor_rel_one_part_independent_and_correlated():
    w = [np.array([1.0, 1.0, 0.0]), np.array([0.0, 1.0, 1.0])]
    one = ph.factor_rel(w, np.diag([0.0, 0.04 ** 2]))
    assert one == pytest.approx([0.0, 0.02, 0.04])                     # the share times the error
    two = ph.factor_rel(w, np.diag([0.03 ** 2, 0.04 ** 2]))
    assert two[1] == pytest.approx(math.hypot(0.015, 0.02))            # independent: in quadrature
    full = ph.factor_rel(w, np.array([[0.03 ** 2, 0.03 * 0.04], [0.03 * 0.04, 0.04 ** 2]]))
    assert full[1] == pytest.approx(0.035)                             # fully correlated: linear
    a = ph.chain_sensitivity([np.ones(4), 3 * np.ones(4)], 4 * np.ones(4), 100 * np.ones(4), 100 * np.ones(4),
                             np.array([True, True, False, False]))
    assert a == pytest.approx([0.25, 0.75])                            # the shares of the reference


SPLITS = {'short': (slice(0, 9), slice(5, 14)),           # quick (#439): about 5 s to patch
          'full': (slice(0, 21), slice(15, None))}        # as tests/test_gid_scan_join.py: 164 s on CI, nightly


@pytest.fixture(scope='module', params=['short', pytest.param('full', marks=pytest.mark.slow)])
def split11(request):
    """NX scan 11 split into two scans of one level: A frames 0–8 and B 5–13 (quick), or A 0–20 and B 15–40 (as
    tests/test_gid_scan_join.py, slow). (I, info, joins, σ): the patch's intensity and σ."""
    a, b = SPLITS[request.param]
    frames, _ = Experiment(SPEC).gid_frames([11])
    log = []
    patch, _, _, jinfo = gm.pinhole_patch(frames[a] + [dataclasses.replace(f, scan=f.scan + 1000) for f in frames[b]],
                                          gm.GIDParams(response='none'), log=log)
    return (np.array([p[:, 2] for p in patch]), jinfo, [x for x in log if x.get('kind') == 'horizontal (2theta)'],
            np.array([p[:, 3] for p in patch]))


def test_a_scan_joins_error_reaches_the_map(split11):
    I, info, joins, _ = split11
    assert len(joins) == 1
    rel = joins[0]['error'] / joins[0]['factor']
    r = info['scan_join_err'] / I
    ok = np.isfinite(r)
    assert 0 < rel < 0.05
    assert r[ok].max() == pytest.approx(rel, rel=1e-6)                 # where only B covers: B's factor error
    assert np.all(r[ok] <= rel * (1 + 1e-9)) and (r[ok] == 0).any()    # where only A (the reference): none
    assert np.allclose(info['join_err'], info['scan_join_err'], equal_nan=True)     # one level: no level part
    assert not np.nanmax(info['level_join_err']) > 0
    assert info['level_cov']['cov'].shape == (1, 1)


def test_the_patch_sigma_holds_it(split11):
    I, info, _, S = split11                         # the patch's own σ (it was made a second time, #439)
    ok = np.isfinite(S)
    fl = gm.cell_floor(info['counting_err'], info['one_count_err'])      # #448: a cell of 0-3 counts, one count
    assert (fl[ok] > 0).any()
    assert np.allclose(S[ok], np.sqrt(info['counting_err'] ** 2 + fl ** 2 + info['join_err'] ** 2)[ok], rtol=1e-12)
    assert (S[ok] > info['counting_err'][ok] * (1 + 1e-9)).any()       # larger than counting alone somewhere


def _level(dths_list, beta0, effs, rng, scan0, monitor=1e5):
    truth = lambda t, b: 2e-4 * (1 + 2 * np.exp(-((t - 16.5) / 0.3) ** 2)) * (1 + 0.1 * b)
    out = []
    for si, (dths, eff) in enumerate(zip(dths_list, effs)):
        for d in dths:
            g = ph.FrameGeometry(dth=math.radians(d), alpha=math.radians(0.09), beta0=math.radians(beta0),
                                 c0=47.0, r0=53.0, d_sample=551.0, d_pinhole=271.0, g_l3=556.0, wavelength=1.24)
            tt, bb = (np.degrees(a) for a in ph.pixel_angles(g, np.arange(NR), np.arange(NC)))
            out.append(ph.PinholeFrame(rng.poisson(monitor * eff * truth(tt, bb)).astype(float), monitor, g,
                                       (2.0, 0.1, 0.2, math.radians(0.09), 551.0, 271.0), (3.0, 14.0), 678.0,
                                       scan0 + si))
    return out


@pytest.fixture(scope='module')
def three():
    """Three Qz levels (β0 0.09°, 2°, 4°: the third overlaps both below it), one scan each."""
    rng = np.random.default_rng(7)
    d = [np.arange(14.0, 18.01, 0.2)]
    levels = [_level(d, b, (e,), rng, 10 * (k + 1)) for k, (b, e) in enumerate(((0.09, 1.0), (2.0, 0.8), (4.0, 1.25)))]
    edges = ph.shared_edges([f for lv in levels for f in lv])
    infos = [ph.level_map(lv, 15, 486, response='none', area=False, pol=False, edges=edges)[4] for lv in levels]
    return ph.join_levels(infos, labels=['L1', 'L2', 'L3'])


def test_the_level_factors_are_a_chain(three):
    tt, beta, I, S, info = three
    cov = info['level_cov']['cov']
    assert info['level_cov']['levels'] == ['L1', 'L2', 'L3']
    assert np.all(cov[0] == 0) and np.all(cov[:, 0] == 0)                 # the anchor
    f = info['factors']
    r2, r3 = f['L2'][1] / f['L2'][0], f['L3'][1] / f['L3'][0]
    assert cov[1, 1] == pytest.approx(r2 ** 2)                            # fitted against L1 alone
    assert cov[2, 2] > r3 ** 2 and cov[1, 2] > 0                          # against L1 + L2: inherits L2's error
    a = cov[1, 2] / cov[1, 1]                                             # L3's sensitivity to L2
    assert 0 < a < 1 and cov[2, 2] == pytest.approx(a ** 2 * cov[1, 1] + r3 ** 2)
    assert np.allclose(np.hypot(info['level_join_err'], info['scan_join_err']), info['join_err'], equal_nan=True)
    assert not np.nanmax(info['scan_join_err']) > 0                      # one scan per level
    rel = info['level_join_err'] / I
    assert np.nanmax(rel) <= math.sqrt(max(cov[1, 1], cov[2, 2])) * (1 + 1e-9)
    assert np.allclose(_sigma(info), S, equal_nan=True)


def test_two_levels_as_before():
    """Two levels: √(gᵀΣg) is the share times the factor's error, as before 2026-11-29 (the NX numbers of
    tests/test_gid_error_parts.py hold)."""
    cov = uncertainty.chain_covariance([np.array([1.0, 0.0])], [0.014])
    w = [np.array([3.0, 1.0]), np.array([1.0, 1.0])]
    assert ph.factor_rel(w, cov) == pytest.approx([0.25 * 0.014, 0.5 * 0.014])


def _sigma(info):
    """The map's σ from its parts: counting, the one count a cell of 0-3 counts adds (#448), the joins."""
    fl = gm.cell_floor(info['counting_err'], info['one_count_err'])
    return np.sqrt(info['counting_err'] ** 2 + fl ** 2 + info['join_err'] ** 2)


def _two_scan_levels(seed, monitor=1e5):
    rng = np.random.default_rng(seed)
    dA, dB = np.arange(14.0, 16.01, 0.1), np.arange(15.5, 18.01, 0.1)
    levels = [_level([dA, dB], b, (e, 0.9 * e), rng, 10 * (k + 1), monitor)
              for k, (b, e) in enumerate(((0.09, 1.0), (2.0, 0.8), (4.0, 1.25)))]
    edges = ph.shared_edges([f for lv in levels for f in lv])
    infos = [ph.level_map(lv, 15, 486, response='none', area=False, pol=False, edges=edges)[4] for lv in levels]
    return infos, ph.join_levels(infos, labels=['L1', 'L2', 'L3'])


def test_scan_joins_reach_the_level_factors():
    infos, (tt, beta, I, S, info) = _two_scan_levels(1000)
    assert [len(i['scan_chain']['scans']) for i in infos] == [2, 2, 2]
    assert len(info['unit_cov']['units']) == 6 and info['unit_cov']['units'][1] == ('L1', 11)
    f = info['factors']
    cov = info['level_cov']['cov']
    assert cov[1, 1] > 1.3 * (f['L2'][1] / f['L2'][0]) ** 2               # its fit, plus the scans' noise there
    assert np.nanmax(info['scan_join_err'] / I) > 0 and np.nanmax(info['level_join_err'] / I) > 0
    assert np.allclose(np.hypot(info['level_join_err'], info['scan_join_err']), info['join_err'], equal_nan=True)
    assert np.allclose(_sigma(info), S, equal_nan=True)


@pytest.mark.slow
def test_replicates_agree_with_the_reported_errors():
    """Known truth, 12 replicates of three levels × two scans (Poisson): the whole map's sum scatters by about
    what its σ says (counting in quadrature, the factors' part linearly). Measured 2026-11-29 with 100
    replicates: docs/notes/2026-11-29-gid-factor-errors.md. The old σ (levels only, linear, no chain) was
    0.61 of the scatter in 30 replicates; counting alone 0.30."""
    tot, sig, sigq = [], [], []
    for r in range(12):
        _, (tt, beta, I, S, info) = _two_scan_levels(1000 + r)
        tot.append(np.nansum(I))
        sig.append(math.sqrt(np.nansum(info['counting_err'] ** 2) + np.nansum(info['join_err']) ** 2))
        sigq.append(math.sqrt(np.nansum(S ** 2)))
    sd = np.std(tot, ddof=1)
    assert 0.65 < np.mean(sig) / sd < 1.5
    assert np.mean(sigq) / sd < 0.5                                        # √Σσ² would claim far too little
