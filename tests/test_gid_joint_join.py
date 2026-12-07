"""#263: the joint fit of a pinhole GID map's factors (``join_levels(method='joint')``,
``GIDParams.join_method``), an option beside the chain of pairwise joins.

Every (level, scan) unit's log scale is fitted at once by one multinomial likelihood over the map's (2θ, β)
cells: in a cell the counts split among the units that see it in proportion to W·e^ψ. The chain joins scans on
rows-summed 2θ profiles, so two scans that see a 2θ bin over different rows compare different averages of a
β-dependent intensity; on the synthetic three levels × two scans (intensity rising 10 % per degree of β) its
scan factors read +0.7 to +1.2 % high, about 20σ. Measured with 30 replicates: docs/notes/2026-12-01-gid-joint-join.md."""
import dataclasses
import math

import numpy as np
import pytest

from lss_core import gid as gm, pinhole as ph
from lss_core.experiment import Experiment
from test_gid_factor_errors import _level, _sigma, _two_scan_levels

SPEC = 'sample_data/NX_school/2026sep/20260923'
TRUTH = {'L1': 1.0, 'L2': 1 / 0.8, 'L3': 1 / 1.25}          # each level's first scan: the factor undoing its efficiency
SCAN = 1 / 0.9                                              # every second scan's, within its level


def test_joint_scales_on_known_cells():
    """Two units see the same cells; the second has half the efficiency: ψ = ln ½ (the scale that makes its
    exposure match), and its error from the information Σ n p (1 − p)."""
    rng = np.random.default_rng(3)
    lam = rng.uniform(50, 500, 4000)
    W = np.ones((2, 4000))
    N = np.array([rng.poisson(lam), rng.poisson(0.5 * lam)]).astype(float)
    fit = ph.joint_scales(N, W)
    assert fit['anchors'] == [0] and fit['cov'][0, 0] == 0
    n = N.sum()
    assert fit['psi'][1] == pytest.approx(math.log(N[1].sum() / N[0].sum()), abs=1e-9)
    assert math.sqrt(fit['cov'][1, 1]) == pytest.approx(math.sqrt(1 / N[0].sum() + 1 / N[1].sum()), rel=1e-6)
    assert abs(fit['psi'][1] - math.log(0.5)) < 4 * math.sqrt(fit['cov'][1, 1])
    assert 0.9 < fit['chi2'] / fit['dof'] < 1.1 and fit['dof'] == 4000 - 1
    W3 = np.zeros((3, 4000))
    W3[:2, :3000] = 1.0
    W3[2, 3000:] = 1.0
    lone = ph.joint_scales(np.vstack([N, np.ones((1, 4000))]) * (W3 > 0), W3)
    assert lone['anchors'] == [0, 2] and lone['groups'] == [[0, 1], [2]]      # a unit no cell links: its own anchor
    assert lone['cov'][2, 2] == 0 and lone['use'].sum() == 3000 and n > 0


@pytest.fixture(scope='module')
def both():
    infos, chain = _two_scan_levels(1000)
    log = []
    joint = ph.join_levels(infos, labels=['L1', 'L2', 'L3'], method='joint', log=log)
    return infos, chain, joint, log


def test_joint_reads_the_truth_and_the_chain_does_not(both):
    infos, chain, joint, _ = both
    info = joint[4]
    assert info['join_method'] == 'joint' and chain[4]['join_method'] == 'chain'
    for lab in ('L2', 'L3'):
        f, e = info['factors'][lab]
        assert abs(math.log(f / TRUTH[lab])) < 4 * e / f
    for lab, scans in info['scan_factors'].items():
        for sc, (f, e) in scans.items():
            t = SCAN if sc % 10 else 1.0
            assert abs(math.log(f / t)) < 4 * max(e / f, 1e-12)
    for lv in infos:                                       # the chain's scan joins: biased high, by about 20σ
        f, e = list(lv['factors'].values())[1]
        assert math.log(f / SCAN) > 0.005 and math.log(f / SCAN) > 10 * e / f
    assert 0.98 < info['joint']['chi2_dof'] < 1.02 and info['joint']['iterations'] < 10
    assert info['joint']['chi2_2theta_dof'] < 2       # 1.46: the peak's slope inside a 2θ bin, which units see apart
    assert len(info['joint']['groups']) == 1


def test_the_parts_add_up(both):
    _, _, (tt, beta, I, S, info), _ = both
    ok = np.isfinite(S)
    assert np.allclose(_sigma(info)[ok], S[ok], rtol=1e-12)
    assert np.allclose(np.hypot(info['level_join_err'], info['scan_join_err']), info['join_err'], equal_nan=True)
    assert np.nanmax(info['level_join_err'] / I) > 0 and np.nanmax(info['scan_join_err'] / I) > 0
    C = info['unit_cov']['cov']
    assert C.shape == (6, 6) and np.all(C[0] == 0) and np.linalg.eigvalsh(C).min() > -1e-15
    L = info['level_cov']['cov']
    assert L.shape == (3, 3) and L[1, 1] == pytest.approx((info['factors']['L2'][1] / info['factors']['L2'][0]) ** 2)


def test_the_log_says_which_factors_were_applied(both):
    _, _, _, log = both
    assert {e['kind'] for e in log if e['applied']} == {'joint (2theta, beta)'}
    old = [e for e in log if e['kind'] == 'vertical (beta)']
    assert len(old) == 2 and all(not e['applied'] and 'superseded' in e['message'] for e in old)
    assert [e['label'] for e in log if e['applied']] == ['L1 scan 10', 'L1 scan 11', 'L2 scan 20', 'L2 scan 21',
                                                        'L3 scan 30', 'L3 scan 31']


def test_one_level_with_two_scans():
    """One level: no level part; the scan factor refitted on the level's own cells."""
    rng = np.random.default_rng(5)
    lv = _level([np.arange(14.0, 16.01, 0.1), np.arange(15.5, 18.01, 0.1)], 0.09, (1.0, 0.9), rng, 10)
    info = ph.level_map(lv, 15, 486, response='none', area=False, pol=False)[4]
    chain = ph.join_levels([info], labels=['L1'])
    tt, beta, I, S, j = ph.join_levels([info], labels=['L1'], method='joint')
    assert j['join_method'] == 'joint' and j['factors'] == {}
    assert np.array_equal(beta, chain[1]) and np.array_equal(tt, chain[0])
    f, e = j['scan_factors']['L1'][11]
    assert abs(math.log(f / SCAN)) < 4 * e / f
    assert not np.nanmax(j['level_join_err']) > 0 and np.nanmax(j['scan_join_err']) > 0
    ok = np.isfinite(S)
    assert np.allclose(_sigma(j)[ok], S[ok], rtol=1e-12)


def test_a_level_no_cell_links_keeps_its_scale():
    """'unscaled' levels (no β overlap): the joint fit can't tie them either; each is its own group's anchor,
    and the level stays as collected (factor 1, no error)."""
    rng = np.random.default_rng(9)
    d = [np.arange(14.0, 17.01, 0.25)]
    levels = [_level(d, b, (e,), rng, 10 * (k + 1)) for k, (b, e) in enumerate(((0.09, 1.0), (12.0, 0.8)))]
    edges = ph.shared_edges([f for lv in levels for f in lv])
    infos = [ph.level_map(lv, 15, 486, response='none', area=False, pol=False, edges=edges)[4] for lv in levels]
    chain = ph.join_levels(infos, labels=['L1', 'L2'], unmatched='unscaled')
    joint = ph.join_levels(infos, labels=['L1', 'L2'], unmatched='unscaled', method='joint')
    info = joint[4]
    assert info['join_method'] == 'joint' and len(info['joint']['groups']) == 2
    assert np.allclose(joint[2], chain[2], equal_nan=True)
    assert info['unscaled_seams'] and info['factors']['L2'][0] == 1.0 and math.isnan(info['factors']['L2'][1])
    assert not np.nanmax(info['join_err']) > 0


def test_bad_method_and_as_collected():
    infos, _ = _two_scan_levels(1001)
    with pytest.raises(ValueError, match="'chain' or 'joint'"):
        ph.join_levels(infos, method='pairwise')
    a = ph.join_levels(infos, labels=['L1', 'L2', 'L3'], apply=False, method='joint')
    b = ph.join_levels(infos, labels=['L1', 'L2', 'L3'], apply=False)
    assert a[4]['join_method'] == 'chain' and np.allclose(a[2], b[2], equal_nan=True)


def test_nx_two_levels_the_ratio_drifts_along_two_theta():
    """NX 11 + 12 (two levels, one scan each), as coded 2026-12-01: the joint fit reads 1.057 ± 0.012 where the
    chain reads 1.088 ± 0.014. The two levels' ratio is not constant along 2θ even after the column response
    (the upper level reads 0.67–1.23 of the fit per 2θ bin). Per cell χ² stays near 1 (a few counts each);
    summed per 2θ bin it is 3.9 per dof. The chain weights each cell alike, the joint fit by its counts (most
    at high 2θ, where the ratio is lowest). With the physical response the drift is smaller (2.2 per dof),
    and the factor 1.116 (joint) or 1.127 (chain): the response, not the method, moves it most."""
    frames, _ = Experiment(SPEC).gid_frames([11, 12])
    # the response fitted at the header's distance, as before #483: this test is about the join's method
    gp = gm.GIDParams.for_detector(np.shape(frames[0].data), **gm.BEFORE_483)
    chain = gm.pinhole_patch(frames, gp)[3]
    log = []
    joint = gm.pinhole_patch(frames, dataclasses.replace(gp, join_method='joint'), log=log)[3]
    (fc, ec), (fj, ej) = list(chain['factors'].values())[1], list(joint['factors'].values())[1]
    assert joint['join_method'] == 'joint'
    # 1.0878 and 1.0569 before the flat field was applied exactly (#390, 2026-12-03): 1.0864 and 1.0555
    assert fc == pytest.approx(1.0864, abs=5e-4) and fj == pytest.approx(1.0555, abs=5e-4)
    assert ej == pytest.approx(0.0117, abs=5e-4) and ec == pytest.approx(0.0136, abs=5e-4)
    x = joint['joint']
    assert 0.95 < x['chi2_dof'] < 1.05 and x['chi2_2theta_dof'] > 3
    assert any(e['kind'] == 'joint (2theta, beta)' and e['applied'] for e in log)


@pytest.mark.slow
def test_replicates_agree_with_the_joint_errors():
    """12 replicates of three levels × two scans: each unit's factor (level × scan) scatters by about what its
    error says, and misses the truth by less than 0.1 % (the chain's scan factors: +0.7 to +0.9 %, 20σ).
    Measured with 30 replicates (the note): bias 0.01–0.05 %, pull SD 0.95–1.15 per unit. The small bias is
    the peak's slope inside a 2θ bin, which the units see at different places; a scan's factor within its
    level has the smallest error, so there it reaches 1–2σ (pooled with the rest, the pulls' SD reads 1.7)."""
    X, E = [], []
    for r in range(12):
        infos, _ = _two_scan_levels(1100 + r)
        info = ph.join_levels(infos, labels=['L1', 'L2', 'L3'], method='joint')[4]
        units = info['unit_cov']['units']
        f = [info['factors'][lab][0] * info['scan_factors'][lab][sc][0] for lab, sc in units]
        X.append(np.log(f)[1:])
        E.append(np.sqrt(np.diag(info['unit_cov']['cov']))[1:])
    truth = np.log([SCAN, TRUTH['L2'], TRUTH['L2'] * SCAN, TRUTH['L3'], TRUTH['L3'] * SCAN])
    assert [u for u in units[1:]] == [('L1', 11), ('L2', 20), ('L2', 21), ('L3', 30), ('L3', 31)]
    X, E = np.array(X), np.array(E)
    assert np.all(np.abs(X.mean(axis=0) - truth) < 1e-3)
    sd = ((X - truth) / E).std(axis=0, ddof=1)
    assert np.all(sd < 1.6) and 0.75 < math.sqrt(np.mean(sd ** 2)) < 1.35


@pytest.mark.parametrize('method', ['chain', 'joint'])
def test_a_faint_map_has_no_cell_of_sigma_zero_on_every_join_path(method):
    """#448 on the join paths (the code review of c95eba25): at a monitor of 300 most cells count 0-3, and
    every path (levels chained or refitted at once, and one level of two scans) writes σ > 0 in every cell,
    rebuilt from its three parts."""
    infos, _ = _two_scan_levels(448, monitor=300)
    for levels in (infos, infos[:1]):
        tt, beta, I, S, info = ph.join_levels(levels, labels=['L1', 'L2', 'L3'][:len(levels)], method=method)
        ok = np.isfinite(S)
        var = (info['counting_err'] / info['one_count_err']) ** 2
        assert np.mean(var[ok] < ph.LOW_COUNTS) > 0.5                     # mostly faint cells
        assert np.all(S[ok] > 0) and (S[ok][var[ok] < 0.5] > 0).all()
        assert np.allclose(_sigma(info)[ok], S[ok], rtol=1e-12)
