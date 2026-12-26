"""The reflectivity atlas's data (#449, lss_core.atlas): every output point traced to its scan(s) and frame(s), the
error parts adding to the total, each join refitted as the patch fitted it, the damage suspicion (owner, 2026-12-04:
"a suspicion from bad joint fit and slope differences is enough to flag for user inspection"), the edge.

NX school scans 6-9 (public) and synthetic joins."""
import math
import os
from types import SimpleNamespace

import numpy as np
import pytest

from lss_core import atlas as A, patching
from lss_core.experiment import Experiment

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


@pytest.fixture(scope='module')
def nx():
    exp = Experiment(NX)
    r = exp.reflectivity([6, 7, 8, 9])
    return exp, r, A.atlas(exp, r)


@needs_nx
def test_a_qoff_other_than_zero_keeps_every_point_with_its_frames_and_shifts_the_qz(nx):
    """``result.ref`` keeps the raw Qz whatever the Qoff (it enters R/R_F only, ``reflectivity.finish``); the atlas's
    Qz is with the Qoff in use, as R/R_F's. Found by #864's carryover into the Experiment layout, which sets Qoff by
    itself: before, the atlas took ``ref``'s Qz as already shifted and matched no point to its frame (87 of 87 on these
    scans) and scaled no join, for any Qoff but 0."""
    exp, r0, a0 = nx
    qoff = -0.00029                                            # the NX edge's sharp-edge Qoff
    r = exp.reflectivity([6, 7, 8, 9], qoff=qoff)
    assert np.array_equal(np.asarray(r.ref, float)[:, 0], np.asarray(r0.ref, float)[:, 0])   # ref: the raw Qz
    a = A.atlas(exp, r)
    assert a.qoff == qoff and np.allclose(a.qz, a0.qz + qoff, rtol=0, atol=1e-12)
    assert a.frames == a0.frames and all(a.frames)
    assert [j.scale for j in a.joins] == pytest.approx([j.scale for j in a0.joins])
    assert a.parts is not None and not [n for n in a.notes if 'matched no frame' in n or 'other points' in n]


@needs_nx
def test_every_point_has_its_scans_and_frames(nx):
    exp, r, a = nx
    assert len(a.qz) == len(r.ref) and all(a.scans)
    assert list(a.order) == [6, 7, 8, 9]
    for i, (sc, fr) in enumerate(zip(a.scans, a.frames)):
        assert a.scan[i] == sc[0] and {s for s, _ in fr} == set(sc)
        for s, p in fr:                                         # the frame is at the point's Qz
            k = list(r.points[s]).index(p)
            assert np.atleast_2d(r.per_scan[s])[k, 0] == pytest.approx(a.qz[i], abs=1e-9)
    shared = [i for i, s in enumerate(a.scans) if len(s) == 2]
    assert len(shared) == 9                                     # three Qz shared at each of the three overlaps
    for i in shared:                                            # only inside an overlap
        s0, s1 = a.scans[i]
        assert a.scan_info[s1].qz[0] - 1e-9 <= a.qz[i] <= a.scan_info[s0].qz[1] + 1e-9
    assert sum(len(f) for f in a.frames) == sum(len(np.atleast_2d(r.per_scan[n])) for n in r.order)


@needs_nx
def test_the_parts_add_to_the_total_and_scale_to_rrf(nx):
    _, r, a = nx
    assert set(a.parts) == {'counting_signal', 'counting_background', 'excess', 'monitor', 'patch', 'between_scans'}
    tot = np.sqrt(sum(v ** 2 for v in a.parts.values()))
    assert np.allclose(tot, a.sigma, rtol=1e-10)
    y, s, parts = a.scaled(rrf=True)
    assert np.allclose(y, np.asarray(r.rrf)[:, 1])
    assert np.allclose(s / y, a.sigma / a.r)                    # the same relative error on either scale
    assert np.allclose(np.sqrt(sum(v ** 2 for v in parts.values())), s, rtol=1e-10)


@needs_nx
def test_the_tracks_and_the_scans(nx):
    exp, r, a = nx
    assert np.all(np.isfinite(a.monitor)) and np.all(a.monitor > 0)
    assert np.all(np.isfinite(a.bg_share)) and np.all(a.roi_offset >= 0)
    assert a.monitor[0] == pytest.approx(float(exp.scans[6].columns['Monc'][0]))
    absorbers = [a.scan_info[n].absorber for n in a.order]
    assert absorbers == sorted(absorbers, reverse=True)         # fewer foils as the reflectivity falls
    assert all('S1T' in a.scan_info[n].slits and 'Sample_X' in a.scan_info[n].spot for n in a.order)
    assert a.scan_info[8].slits['S1T'] > a.scan_info[7].slits['S1T']   # S1 opens at join 2 (the check's flag)
    assert any('slit moved' in f for f in a.joins[1].flags)


@needs_nx
def test_each_join_refitted_as_the_patch_fitted_it(nx):
    _, r, a = nx
    assert [j.join for j in a.joins] == [0, 1, 2]
    for j, rec in zip(a.joins, r.joins):
        assert (j.scan_a, j.scan_b) == (r.order[j.join], r.order[j.join + 1])
        f = patching.joint_factor(patching.Scan(*j.a.T), patching.Scan(*j.b.T))
        assert rec['fitted'][0] == pytest.approx(math.exp(f.delta), rel=1e-12)
        assert j.order == f.order and j.n_ext == f.n_ext == patching.N_EXT
        assert j.ia.max() < len(j.a) and j.ib.max() < len(j.b)
        assert j.q_lo == pytest.approx(j.b[0, 0]) and j.q_hi == pytest.approx(j.a[-1, 0])
        assert len(j.fit_q) == len(j.fit_r) and np.all(j.fit_r > 0)
        assert not j.damage and j.p >= patching.ADEQUATE_P      # NX's joins are clean
        assert 'join %d' % (j.join + 1) in j.summary()


@needs_nx
def test_the_edge(nx):
    _, r, a = nx
    e = a.edge
    assert e.edge.ok and e.edge.curve(np.array([0.02, 0.03])) is not None
    assert e.smooth is not None and e.resolution.ok
    assert abs(e.edge.qoff - e.resolution.qoff) < 5 * max(e.edge.sigma, e.resolution.qoff_err, 1e-5)


@needs_nx
def test_the_edge_fit_is_the_same_and_kept_across_a_change_above_the_edge(nx, monkeypatch):
    """fresnel.fit_edge_resolution keeps its fit by the points it fits: the same numbers as the whole curve's fit,
    and a curve changed above the edge (a join edited in the atlas) reuses the kept fit instead of a new
    bootstrap."""
    from lss_core import fresnel
    exp, r, a = nx
    q, y, s = a.qz - a.qoff, np.asarray(a.r, float), np.asarray(a.sigma, float)
    ok = np.isfinite(y) & np.isfinite(s) & (s > 0) & (y > 0)
    whole = fresnel._fit_edge_resolution(q[ok], y[ok], s[ok], a.edge.qc, None, float(r.energy_kev or 10.0), None,
                                         fresnel.EDGE_Q_MAX, A.EDGE_BOOTSTRAP, 0, 2.0, 0.0)
    assert (whole.qoff, whole.sigma_q, whole.sigma_q_err) == (a.edge.resolution.qoff, a.edge.resolution.sigma_q,
                                                              a.edge.resolution.sigma_q_err)
    made = []
    real = fresnel._fit_edge_resolution
    monkeypatch.setattr(fresnel, '_fit_edge_resolution', lambda *args: made.append(1) or real(*args))
    y2 = np.where(q > 0.05, 2 * y, y)                           # changed above the edge only
    e2 = A._edge(exp, r, q, y2, s, a.qoff, [])
    assert made == [] and e2.resolution.sigma_q == a.edge.resolution.sigma_q


@needs_nx
def test_a_dropped_point_is_on_no_point():
    exp = Experiment(NX)
    d = exp.reflectivity([6, 7, 8, 9], drops={0: [0]})       # scan 7's first point, at join 0
    a = A.atlas(exp, d, edge=False)
    every = {f for fr in a.frames for f in fr}
    assert (7, 0) not in every and (7, 1) in every
    assert a.edge is None


def _scan(q, r, rel=0.01):
    return np.column_stack([q, r, rel * r])


def _fake(a, b, scan_b=2):
    rec = dict(join=0, scan=scan_b, a=a, b=b, fitted=None, factor=(1.0, 0.01), source='fit', note='', step=None)
    return SimpleNamespace(joins=[rec])


def test_damage_flagged_on_a_bent_join_not_on_a_clean_one():
    rng = np.random.default_rng(3)
    qa, qb = np.linspace(0.05, 0.10, 21), np.linspace(0.09, 0.15, 25)
    truth = lambda q: patching.fresnel(q) * np.exp(-q * 12.0)                      # noqa: E731
    noisy = lambda q, k=1.0: truth(q) * k * (1 + 0.004 * rng.standard_normal(len(q)))   # noqa: E731
    clean = A._joins(_fake(_scan(qa, noisy(qa)), _scan(qb, noisy(qb, 3.0))), [1, 2], [], [])[0]
    assert not clean.damage and clean.damage_why == []
    bend = np.exp(-60.0 * (qb - 0.09))                                              # the later scan falls faster
    bent = A._joins(_fake(_scan(qa, noisy(qa)), _scan(qb, noisy(qb, 3.0) * bend)), [1, 2], [], [])[0]
    assert bent.damage and any('joint fit' in w for w in bent.damage_why)


def test_damage_flagged_on_the_checks_slope():
    qa, qb = np.linspace(0.05, 0.10, 21), np.linspace(0.09, 0.15, 25)
    r = lambda q: patching.fresnel(q) * np.exp(-q * 12.0)                          # noqa: E731
    check = SimpleNamespace(join=1, flags=['slope changes across the join (z +4.0)'],
                            slope=SimpleNamespace(flagged=True, z=4.0))
    j = A._joins(_fake(_scan(qa, r(qa)), _scan(qb, r(qb))), [1, 2], [check], [])[0]
    assert j.damage and j.damage_why == ['the slope changes across the join (z +4.0)']
    assert j.flags == check.flags and j.check is check
