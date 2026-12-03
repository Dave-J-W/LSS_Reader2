"""Hand-off 19's contract tests 5 and 6, against XModFit's own code (#377), vendored unchanged in
``tests/vendor/xmodfit/`` (commit and licence in its README):

- **test 5:** ``covariance_export.corrected_chain`` against XModFit's oracle ``lss_reference.reduce``, which
  re-implements the corrected chain from the contract's text (§3.1–3.4). On grids whose overlap points coincide,
  x and W are exact and y, σ_meas, Σ and the factors agree to rounding. Where they don't, the contract allows the
  error interpolation to differ (§3.4: cubic here, the oracle's spline), so σ_meas and the factors agree closely,
  not exactly;
- **test 6:** the sidecars ``covariance_export.save`` writes after ``finish``, for every patch path, load in
  XModFit's ``covariance_core.load_covariance`` and match their text files (``match_problems``).

``tests/test_covariance_export.py`` keeps its own independent oracle (``_oracle``), written before XModFit's was
public."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vendor', 'xmodfit'))

import covariance_core as cc          # noqa: E402
import lss_reference as oracle        # noqa: E402
from lss_core import covariance_export as ce   # noqa: E402
from synthetic import xrr, xrr_scans as xs     # noqa: E402

PLANS = {'standard': lambda: xs.standard_plan(4), 'staggered': lambda: xs.standard_plan(4, grid='staggered'),
         'nx': xs.nx_like_plan, 'back': xs.reaching_back_plan}
COINCIDENT = ('standard', 'back')


def _reduced(plan, seed=3):
    return xs.measure(xrr.film(25.0, 0.39, 3.5), PLANS[plan](), beamline=xs.Beamline(**xs.REAL_MONITOR), seed=seed,
                      errors='counting+monitor')


@pytest.mark.parametrize('plan', list(PLANS))
def test_5_the_corrected_chain_is_xmodfits_oracle(plan):
    r = _reduced(plan)
    o = oracle.reduce([dict(x=r.per_scan[k][:, 0], y=r.per_scan[k][:, 1], sigma=r.per_scan[k][:, 2])
                       for k in r.order])
    tc = ce.corrected_chain(r.per_scan, r.order)
    fac = np.array([1.0] + [j.fac for j in tc.joins])
    assert np.array_equal(o['x'], tc.data[:, 0]) and np.array_equal(o['weights'], tc.W)
    if plan in COINCIDENT:
        assert np.allclose(tc.data[:, 1], o['y'], rtol=1e-14, atol=0)
        assert np.allclose(tc.sigma_meas, o['sigma_meas'], rtol=1e-14, atol=0)
        assert np.allclose(fac, o['fac'], rtol=1e-14, atol=0)
        assert np.allclose(tc.Sigma, o['Sigma'], rtol=1e-12, atol=1e-20)
    else:            # §3.4: the error interpolation may differ (measured 2026-12-02, seed 3: σ_meas 2.1e-4, y and the
        #              factors 1.2e-6, Σ 3.0e-4 at most, relative)
        assert np.allclose(tc.data[:, 1], o['y'], rtol=5e-6, atol=0)
        assert np.allclose(tc.sigma_meas, o['sigma_meas'], rtol=5e-4, atol=0)
        assert np.allclose(fac, o['fac'], rtol=5e-6, atol=0)
        assert np.allclose(tc.Sigma, o['Sigma'], rtol=1e-3, atol=1e-12)


def _covdata(r, method):
    if method in ('joint', 'legacy'):
        return ce.tracked_chain(r.per_scan, r.order, method=method).covdata('legacy')
    if method == 'corrected':
        return ce.corrected_chain(r.per_scan, r.order).covdata('total')
    return ce.joint_covdata(r.per_scan, r.order)


@pytest.mark.parametrize('norm', [None, 2.5])
@pytest.mark.parametrize('method', ['joint', 'legacy', 'corrected', 'stitched'])
@pytest.mark.parametrize('plan', list(PLANS))
def test_6_the_sidecars_load_in_xmodfit(plan, method, norm, tmp_path):
    r = _reduced(plan)
    ref, rrf = ce.finish(_covdata(r, method), 0.0217, 3e-4, norm, True)
    name = str(tmp_path / 'sample')
    ce.save(name, ref, rrf)
    for tag in ('ref', 'rrf'):
        c = cc.load_covariance('%s_%s.cov.json' % (name, tag))
        d = np.atleast_2d(np.loadtxt('%s_%s.txt' % (name, tag)))
        assert not c.match_problems(d[:, 0], d[:, 1]), (tag, c.match_problems(d[:, 0], d[:, 1]))
