"""#380 / C107: the within-scan correlation tool's estimators (tests/tools/within_scan_correlation.py).

The prediction for independent errors is exact; a correlated excess is filtered out of C63's mean z²; and the
lag pattern does not tell a correlated excess from an independent one (the study's finding, at a small size).
"""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'tools'))
import within_scan_correlation as W  # noqa: E402


def _water(nseries, seed, **kw):
    rng = np.random.default_rng(seed)
    return [sc for _ in range(nseries) for sc in W.synth_scans(rng, curves=(0,), **kw)]


def test_the_prediction_for_independent_errors_is_exact():
    """On water (no shape leaks) with the stated σ right, the mean products by lag equal the weights'
    prediction, and lag 0 is 1."""
    lg, _ = W.estimate(_water(120, 1, s=1.0))
    assert lg['s2'] == pytest.approx(1.0, abs=0.04)
    for ell in (1, 2, 3):
        assert lg['ratio'][ell] == pytest.approx(lg['predicted'][ell], abs=0.03)
    assert all(abs(lg['predicted'][ell]) < 1e-12 for ell in range(6, W.LAGS + 1))   # no shared point


def test_a_correlated_excess_is_filtered_out_of_the_6_point_variance_but_not_seen_in_the_pattern():
    """The whole excess (0.254 σ²) independent reads about 1.254; shared by neighbours (ρ 0.8) it reads near 1.
    Both have the same lag pattern within a few hundredths."""
    ind, _ = W.estimate(_water(150, 2, s=W.S_TRUE))
    cor, _ = W.estimate(_water(150, 3, s=1.0, B=math.sqrt(W.EXCESS), rho=0.8))
    assert ind['s2'] == pytest.approx(W.S_TRUE ** 2, abs=0.05)
    assert cor['s2'] < 1.12
    for ell in (1, 2, 3):
        assert cor['ratio'][ell] / cor['predicted'][ell] == pytest.approx(
            ind['ratio'][ell] / ind['predicted'][ell], abs=0.05)


def test_spaced_windows_and_wild_windows():
    """spaced_s2 returns every k; a wild point is left out with the windows sharing it."""
    scans = _water(20, 4, s=1.0)
    sp = W.spaced_s2(scans)
    assert set(sp) == set(W.SKIPS) and all(n > 0 for _, n in sp.values())
    q, y, s = scans[2]
    y = y.copy()
    y[len(y) // 2] *= 3.0
    t = W.windows(q, y, s)
    keep, z = W._kept(t, 1.0)
    assert (~keep).sum() >= 6 and np.abs(z[keep]).max() < W.TRIM
