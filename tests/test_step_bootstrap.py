"""#374: the step error of the whole guard, by a parametric bootstrap (the default since 2026-12-08, owner).

The guard picks its rung from the data, so the rung follows the noise and the chosen fit's own (sandwich) error
misses that spread: factor pulls 1.07-1.12 on nx_like (#374). ``patching.bootstrap_joint_factor`` reruns the
whole guard on parametric draws. The suite runs with ``LSS_READER_STEP_ERROR=sandwich`` (tests/conftest.py);
these tests turn the bootstrap on.
"""
import numpy as np
import pytest

from lss_core import covariance_export as ce, patching
from synthetic import xrr, xrr_scans as xs


def _scans(seed=3, plan=None):
    bl = xs.Beamline(**xs.REAL_MONITOR)
    r = xs.measure(xrr.film(25.0, 0.39, 3.5), (plan or xs.nx_like_plan)(), beamline=bl, seed=seed,
                   errors='counting+monitor')
    scans = [patching.Scan(np.asarray(r.per_scan[k])[:, 0], np.asarray(r.per_scan[k])[:, 1],
                           np.asarray(r.per_scan[k])[:, 2], label='S%s' % k) for k in r.order]
    return r, scans


def test_the_default_is_the_bootstrap_and_the_suite_runs_the_fits_own(monkeypatch):
    assert patching.step_error_mode() == 'sandwich'                     # the suite's switch
    monkeypatch.delenv('LSS_READER_STEP_ERROR')
    assert patching.step_error_mode() == 'bootstrap' == patching.DEFAULT_STEP_ERROR
    assert patching.step_error_mode('sandwich') == 'sandwich'
    with pytest.raises(ValueError):
        patching.step_error_mode('jackknife')


def test_delta_is_the_guards_and_the_fits_own_error_is_kept():
    _, s = _scans()
    plain = patching.joint_factor(s[0], s[1])
    boot = patching.bootstrap_joint_factor(s[0], s[1])
    assert boot.delta == plain.delta and boot.order == plain.order and boot.n_ext == plain.n_ext
    assert boot.err_sandwich == plain.err and plain.bootstrap is None
    info = boot.bootstrap
    assert patching.BOOT_FIRST <= info['draws'] + info['failed'] <= patching.BOOT_CAP
    assert info['eps'] <= patching.BOOT_EPS * 1.05 or info['draws'] + info['failed'] >= patching.BOOT_CAP
    assert boot.err > 0 and np.isfinite(boot.err)


def test_the_same_data_give_the_same_error():
    """Seeded from the data: an export is reproducible, and the joins' order and the worker processes do not
    matter (each join is seeded by its own two scans)."""
    _, s = _scans()
    a = patching.bootstrap_joint_factor(s[0], s[1])
    b = patching.bootstrap_joint_factor(s[0], s[1])
    assert a.err == b.err and a.bootstrap == b.bootstrap
    c = patching.chain(s, fitter=patching.bootstrap_joint_factor)
    assert c.joins[0].err == a.err
    assert c.method == 'joint_factor+bootstrap'
    assert np.allclose(np.diag(c.C_steps), [j.err ** 2 for j in c.joins], rtol=1e-12, atol=0)


def test_where_the_generator_fits_badly_the_fits_own_error_is_the_floor(monkeypatch):
    """Where the largest window's curve does not describe the data (p < ADEQUATE_P), the draws are too clean to
    trust: the error is at least the fit's own. Forced here by asking for p > 1."""
    _, s = _scans()
    monkeypatch.setattr(patching, 'ADEQUATE_P', 1.1)
    j = patching.bootstrap_joint_factor(s[0], s[1])
    assert j.err >= j.err_sandwich
    assert j.bootstrap['floored'] == (j.err == j.err_sandwich)


def test_no_generator_keeps_the_fits_own_error(monkeypatch):
    _, s = _scans()
    monkeypatch.setattr(patching, 'bootstrap_generator', lambda *a, **k: None)
    j = patching.bootstrap_joint_factor(s[0], s[1])
    assert j.err == j.err_sandwich and 'fallback' in j.bootstrap


def test_the_output_and_its_covariance_say_which_and_differ_only_in_sigma():
    r, _ = _scans()
    plain = ce.joint_covdata(r.per_scan, r.order, None, None, qc=patching.QC, qoff=0.0, merge='coincident')
    boot = ce.joint_covdata(r.per_scan, r.order, None, None, qc=patching.QC, qoff=0.0, merge='coincident',
                            fitter=patching.bootstrap_joint_factor)
    assert plain.provenance['step_error'] == 'sandwich' and boot.provenance['step_error'] == 'bootstrap'
    assert np.array_equal(plain.x, boot.x) and np.array_equal(plain.y, boot.y)
    assert not np.allclose(plain.Sigma, boot.Sigma)
    j = boot.provenance['joins'][0]
    assert j['err_sandwich'] == plain.provenance['joins'][0]['err'] and j['bootstrap']['draws'] > 0


def test_experiment_records_the_step_error_and_its_covariance_replays_it():
    """Experiment.reflectivity(step_error=...) is recorded in settings, and covariance() replays that one, so the
    sidecar's x, y and error column are the result's own. NX school 6-9 (public)."""
    import os
    from lss_core.experiment import Experiment
    nx = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'sample_data', 'NX_school', '2026sep', '20260923')
    if not os.path.exists(nx):
        pytest.skip('NX_school data not present')
    exp = Experiment(nx)
    s = exp.reflectivity([6, 7, 8, 9])
    b = exp.reflectivity([6, 7, 8, 9], step_error='bootstrap')
    assert s.settings['step_error'] == 'sandwich' and b.settings['step_error'] == 'bootstrap'
    # The foil prior is combined with the steps by weights from their variances (unc.combine), so where it is
    # used the factors move a little with the step error: 0.027 % at most here (2026-12-08); the first scan's
    # points, which no step moves, are the same.
    assert np.array_equal(s.ref[:, 0], b.ref[:, 0])
    assert np.allclose(s.ref[:, 1], b.ref[:, 1], rtol=1e-3, atol=0)
    first = b.ref[:, 1] == s.ref[:, 1]
    assert first.sum() >= 10
    assert np.all(b.ref[:, 2] >= 0) and np.median(b.ref[~first, 2] / s.ref[~first, 2]) > 1.0
    ref, _ = b.covariance()
    assert np.array_equal(ref.array(), b.ref[:, :3])


@pytest.mark.slow
def test_the_bootstrap_brings_the_factor_pulls_to_one_on_nx_like():
    """#374's acceptance: on nx_like, 100 noise draws (REAL_MONITOR), the factor pulls' SD with the fit's own
    error is above 1 (1.11-1.19 per scan, 40 draws, 2026-12-08), with the bootstrap's within [0.88, 1.10]
    pooled, its errors about 15 % larger. Each draw takes about 0.7 s (3 joins, about 215 draws a join)."""
    bl = xs.Beamline(**xs.REAL_MONITOR)
    ps, pb, ratio = [], [], []
    for seed in range(100):
        r = xs.measure(xrr.film(25.0, 0.39, 3.5), xs.nx_like_plan(), beamline=bl, seed=seed,
                       errors='counting+monitor')
        truth = np.array([np.log(r.scans[k].scale / r.scans[r.order[0]].scale) for k in r.order])[1:]
        got = {}
        for name, fitter in (('s', None), ('b', patching.bootstrap_joint_factor)):
            cd = ce.joint_covdata(r.per_scan, r.order, None, None, qc=patching.QC, qoff=0.0, merge='coincident',
                                  fitter=fitter)
            got[name] = (np.log(np.array(cd.provenance['fac']))[1:], np.sqrt(np.diag(cd.Sigma))[1:])
        ps.append((got['s'][0] - truth) / got['s'][1])
        pb.append((got['b'][0] - truth) / got['b'][1])
        ratio.append(got['b'][1] / got['s'][1])
    sd_s, sd_b = np.std(np.ravel(ps), ddof=1), np.std(np.ravel(pb), ddof=1)
    assert 0.88 <= sd_b <= 1.10, (sd_s, sd_b)
    assert sd_s > sd_b and np.mean(ratio) > 1.05, (sd_s, sd_b, np.mean(ratio))


def test_a_recipe_from_before_remakes_with_the_fits_own_error(monkeypatch):
    """A reflectivity recipe written before 2026-12-08 has no step_error=: it remakes with the fit's own error, as
    it was made, so a saved result does not turn stale (live.remake; the window's recipe always says which)."""
    import os
    from lss_core import live
    from lss_core.experiment import Experiment
    nx = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      'sample_data', 'NX_school', '2026sep', '20260923')
    if not os.path.exists(nx):
        pytest.skip('NX_school data not present')
    monkeypatch.delenv('LSS_READER_STEP_ERROR')                     # the bootstrap is the default here
    exp = Experiment(nx)
    _, old, _, _ = live.remake("ref = exp.reflectivity([6, 7, 8, 9], errors='budget')\nref.save('x')",
                               [6, 7, 8, 9], exp)
    assert old.settings['step_error'] == 'sandwich'
    _, new, _, _ = live.remake("ref = exp.reflectivity([6, 7, 8, 9], errors='budget', step_error='bootstrap')\n"
                               "ref.save('x')", [6, 7, 8, 9], exp)
    assert new.settings['step_error'] == 'bootstrap'
