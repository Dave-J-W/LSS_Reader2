"""Join checks that report and change nothing (lss_core.joinchecks; DATA_NEEDS 17c): the slope change across a join
and the P29 check of Monc at slit changes.

Invariants: a pure scale between two scans gives no slope change (z within noise); a slope put on the later scan is
recovered with its sign; a step of −ln(Monc/Monp) across a slit change is flagged as P29, a step of 0 is not; a run
is judged only with enough slit-change joins; join_checks changes no reflectivity number."""
import math

import numpy as np
import pytest

import synth  # noqa: F401
from lss_core import joinchecks as jc, patching
from lss_core.experiment import Experiment
from synthetic import xrr, xrr_images as xi, xrr_scans as xs


def _pair(scale=0.8, slope=0.0, seed=1, rel=0.003):
    g = np.random.default_rng(seed)
    qa = np.linspace(0.10, 0.20, 21)
    qb = np.linspace(0.16, 0.30, 29) + 0.0025          # staggered: no shared Qz
    curve = lambda q: np.exp(-30 * q - 40 * q * q)
    ya = curve(qa) * (1 + rel * g.standard_normal(qa.size))
    yb = scale * curve(qb) * np.exp(slope * (qb - 0.18)) * (1 + rel * g.standard_normal(qb.size))
    return patching.Scan(qa, ya, rel * ya), patching.Scan(qb, yb, rel * yb)


def test_a_pure_scale_is_not_a_slope_change():
    zs = [jc.slope_change(*_pair(seed=s)).z for s in range(40)]
    assert abs(np.mean(zs)) < 0.5 and 0.6 < np.std(zs) < 1.6
    assert sum(abs(z) >= jc.SLOPE_FLAG for z in zs) <= 2


def test_a_slope_change_is_recovered_with_its_sign():
    for slope in (-8.0, 8.0):
        r = jc.slope_change(*_pair(slope=slope))
        assert r.flagged and np.sign(r.dslope) == np.sign(slope)
        assert abs(r.dslope - slope) < 3 * r.err


def test_too_few_overlap_points_give_none():
    a, b = _pair()
    k = b.q <= a.q.max()
    short = patching.Scan(np.concatenate([b.q[k][:2], b.q[~k]]), np.concatenate([b.y[k][:2], b.y[~k]]),
                          np.concatenate([b.sigma[k][:2], b.sigma[~k]]))
    assert jc.slope_change(a, short) is None


def test_slit_changes_lists_only_moved_blades():
    pa = dict(S1T=0.10, S1B=0.10, S4T=2.0, S4B=2.0, Sample_H=1.0)
    pb = dict(S1T=0.15, S1B=0.15, S4T=2.0, S4B=2.0)
    assert jc.slit_changes(pa, pb) == pytest.approx({'S1T': 0.05, 'S1B': 0.05})


def test_p29_join():
    slits = {'S1T': 0.05, 'S1B': 0.05}
    assert jc.p29_join(-math.log(1.4), 1.4, slits) is True          # the step is the monitor change
    assert jc.p29_join(-0.01, 1.8, slits) is False                    # Monc followed
    assert jc.p29_join(-math.log(1.4), 1.4, {}) is None               # no slit moved: not judged
    assert jc.p29_join(-0.3, None, slits) is None                     # no monitor ratio


def _check(step, ratio, slits=True):
    c = jc.JoinCheck(1, 1, 2, 0.3, 0.35, step, 0.01, 16, 16, 'same absorber', 0.0, 0.0, step, step / 0.01,
                     {'S1T': 0.05} if slits else {}, ratio)
    c.p29 = jc.p29_join(step, ratio, c.slits)
    return c


def test_p29_run_flags_a_run_whose_slit_joins_step_by_the_monitor():
    bad = [_check(-math.log(r), r) for r in (1.35, 1.4, 1.45, 1.5)]
    good = [_check(-0.02, r) for r in (1.8, 1.85, 1.9, 1.9)]
    assert jc.p29_run(bad).affected_run and jc.p29_run(bad).affected == 4
    assert not jc.p29_run(good).affected_run
    assert not jc.p29_run(bad[:2]).affected_run and 'not judged' in jc.p29_run(bad[:2]).verdict
    assert not jc.p29_run([_check(-0.3, 1.4, slits=False)] * 5).affected_run     # steady joins are not judged


def test_join_checks_on_a_synthetic_series_change_nothing(tmp_path):
    d = xs.measure(xrr.bare_water(), xs.chain_plan([(0.015, 0.06, 0.0025), (0.05, 0.28, 0.005), (0.26, 0.4, 0.01)],
                                                   overlap=3), seed=5)
    exp = Experiment(xi.render(d, tmp_path, 'xrr'))
    scans = sorted(d.scans)
    before = exp.reflectivity(scans)
    checks = exp.join_checks(scans, result=before)
    after = exp.reflectivity(scans)
    assert np.array_equal(before.ref, after.ref)
    assert len(checks) == len(scans) - 1
    for c in checks:
        assert c.slits == {} and c.p29 is None and c.summary().startswith('join %d' % c.join)
    run, used = exp.p29_check()
    assert not run.affected_run and 'not judged' in run.verdict


def test_sample_moves_reports_the_translation_and_tilt_not_the_height():
    """#375: Sample_X and Tilt that moved between two scans' headers; Sample_H follows the angle at every join of a
    reflectivity series, so it is not a move; a change under SAMPLE_MOVE_TOL is none."""
    pa = {'Sample_X': 10.0, 'Sample_H': 1.2, 'Tilt': 0.0}
    pb = {'Sample_X': 11.5, 'Sample_H': 1.9, 'Tilt': 0.0005}
    assert jc.sample_moves(pa, pb) == {'Sample_X': pytest.approx(1.5)}
    assert jc.sample_moves(pa, dict(pb, Tilt=0.02))['Tilt'] == pytest.approx(0.02)
    assert jc.sample_moves(pa, dict(pa)) == {} and jc.sample_moves({}, pb) == {}
    c = jc.JoinCheck(1, 1, 2, 0.1, 0.12, 0.0, 0.01, moved=jc.sample_moves(pa, pb))
    assert any(f.startswith('sample moved (Sample_X +1.5)') for f in jc.flags_of(c))
