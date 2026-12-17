"""The per-scan tau check's ring-drift term (#728; the owner's answer of 2026-12-16, "known truth first, then code";
private cards s76 to s80): synthetic busy scans on the seven-element ring whose footprint drifts during the scan.

The drift is the one #710 measured on real scans: along one axis across the ring, the elements on one side gain share
and those opposite lose it, linearly in time, and the centre (D1) keeps its share. An element's rate moves with its
share (the photons it counts are the line's and the scatter's from the same footprint), which is what biases the
check without the term: within a block, ln(area) and the rate move together."""
import math
import types

import numpy as np
import pytest

from lss_core import pileup

RING = pileup.ring_of(range(1, 8))
COS = np.array([0.0 if a is None else math.cos(math.radians(a)) for a in RING])
SIN = np.array([0.0 if a is None else math.sin(math.radians(a)) for a in RING])


def _drifting(tau_s, drift_per_h=0.5, axis_deg=30.0, n=60, low_cps=4e5, top_cps=6e5, area=2e6, seed=0):
    """(areas, errors, rates, times) of one synthetic busy scan: points of 10 to 30 s (an EXAFS scan's growing count
    times), rates climbing slowly from ``low_cps`` to ``top_cps`` per element on average (as on the real busy scans,
    where the drift then moves the rates within a block about as much as the climb does), the elements' shares 0.7
    to 1.3 of the mean,
    each share drifting as drift_per_h cos(phi_e - axis) per hour (D1 not), the rate with it, each line's area its
    share times e^(-tau r) times ``area`` with Poisson noise."""
    rng = np.random.default_rng(seed)
    dt = np.linspace(10.0, 30.0, n)
    t = np.cumsum(dt) - dt[0]
    share = np.linspace(0.7, 1.3, 7)
    pattern = COS * math.cos(math.radians(axis_deg)) + SIN * math.sin(math.radians(axis_deg))
    move = np.exp(drift_per_h * pattern[None, :] * (t[:, None] / 3600.0))
    rates = np.linspace(low_cps, top_cps, n)[:, None] * share[None, :] * move
    expect = area * share[None, :] * move * np.exp(-tau_s * rates)
    areas = rng.poisson(expect).astype(float)
    return areas, np.sqrt(areas), rates, t + 1.8e9


@pytest.mark.parametrize('seed', range(4))
def test_a_ring_drift_biases_the_check_and_the_term_takes_it_out(seed):
    """s78's finding on known truth, s80's fix: a drift of 50 % of a share per hour pulls the check far off its error;
    with the points' times and the seven elements' ring, tau comes back, and so does the drift that was made."""
    a, s, r, t = _drifting(0.85e-6, seed=seed)
    plain = pileup.scan_tau(a, s, r)
    fitted = pileup.scan_tau(a, s, r, times_s=t, ring_deg=RING)
    assert abs(plain.tau_s - 0.85e-6) > 4 * plain.sigma_tau_s, (plain.tau_s, plain.sigma_tau_s)
    assert not plain.drift_fitted and plain.drift_per_h is None
    assert fitted.drift_fitted and abs(fitted.tau_s - 0.85e-6) < 3 * fitted.sigma_tau_s, (fitted.tau_s,
                                                                                             fitted.sigma_tau_s)
    assert abs(fitted.drift_per_h - 0.5) < 3 * fitted.drift_err_per_h
    assert abs((fitted.drift_axis_deg - 30.0 + 180) % 360 - 180) < 15
    assert fitted.sigma_tau_s > plain.sigma_tau_s          # its cost: the drift and tau share part of their leverage
    assert 'with its share drift fitted' in fitted.text and 'Here: fitted' in fitted.tooltip
    assert 'Here: not fitted' in plain.tooltip


@pytest.mark.parametrize('axis_deg', (0.0, 75.0, 200.0))
def test_the_axis_is_free(axis_deg):
    a, s, r, t = _drifting(0.85e-6, axis_deg=axis_deg, seed=7)
    res = pileup.scan_tau(a, s, r, times_s=t, ring_deg=RING)
    assert abs(res.tau_s - 0.85e-6) < 3 * res.sigma_tau_s
    assert abs((res.drift_axis_deg - axis_deg + 180) % 360 - 180) < 15


@pytest.mark.parametrize('drift', (0.0, 0.5))
def test_its_error_is_about_honest_with_the_term(drift):
    """40 seeds with no drift and with 50 %/h: the pulls spread about 1 (100 seeds when written: SDs 1.09 and 1.07,
    the check without the term 1.05; s80 on the real scans' structure: 0.86 to 0.97, means -0.15 to +0.09)."""
    pulls = []
    for seed in range(40):
        a, s, r, t = _drifting(0.85e-6, drift_per_h=drift, seed=500 + seed)
        res = pileup.scan_tau(a, s, r, times_s=t, ring_deg=RING)
        pulls.append((res.tau_s - 0.85e-6) / res.sigma_tau_s)
    assert 0.75 < np.std(pulls) < 1.3 and abs(np.mean(pulls)) < 0.45, (np.mean(pulls), np.std(pulls))


def test_without_times_or_the_ring_it_is_the_old_check_bit_for_bit():
    a, s, r, t = _drifting(0.85e-6, seed=11)
    plain = pileup.scan_tau(a, s, r)
    for kw in (dict(times_s=t), dict(ring_deg=RING), dict(times_s=t, ring_deg=[None, 0.0, 60.0, None, None, None, None]),
               dict(times_s=np.where(np.arange(len(t)) == 30, np.nan, t), ring_deg=RING)):
        res = pileup.scan_tau(a, s, r, **kw)
        assert not res.drift_fitted
        assert (res.tau_s, res.sigma_tau_s, res.chi2_dof, res.n_points, res.text) == \
            (plain.tau_s, plain.sigma_tau_s, plain.chi2_dof, plain.n_points, plain.text)


def test_times_without_spread_within_the_blocks_fall_back_to_the_old_check():
    a, s, r, _t = _drifting(0.85e-6, seed=12)
    flat = np.repeat(np.arange(20) * 100.0, 3)                # each block of 3 at one time: no drift to fit
    res = pileup.scan_tau(a, s, r, times_s=flat, ring_deg=RING)
    plain = pileup.scan_tau(a, s, r)
    assert not res.drift_fitted and res.tau_s == plain.tau_s


def test_shapes_of_the_times_and_the_ring_must_agree():
    a, s, r, t = _drifting(0.85e-6, n=12, seed=13)
    with pytest.raises(ValueError):
        pileup.scan_tau(a, s, r, times_s=t[:-1], ring_deg=RING)
    with pytest.raises(ValueError):
        pileup.scan_tau(a, s, r, times_s=t, ring_deg=RING[:6])


def test_ring_of_takes_the_seven_elements_in_any_order():
    assert pileup.ring_of([1, 2, 3, 4, 5, 6, 7]) == [None, 0.0, 60.0, 120.0, 180.0, 240.0, 300.0]
    assert pileup.ring_of([7, 6, 5, 4, 3, 2, 1]) == [300.0, 240.0, 180.0, 120.0, 60.0, 0.0, None]
    assert pileup.ring_of([1, 2, 3, 4, 5, 6]) is None and pileup.ring_of([0, 1, 2, 3, 4, 5, 6]) is None
    assert pileup.ring_of(['x']) is None and pileup.ring_of(None) is None


def test_the_per_element_fits_pass_the_times_with_their_columns():
    a, s, r, t = _drifting(0.85e-6, seed=14)
    names = [1, 2, 3, 4, 5, 6, 7]
    each = {e: {'area': a[:, j], 'area_err': s[:, j]} for j, e in enumerate(names)}
    fit = types.SimpleNamespace(each=each, combined={'I': np.zeros(len(a))})
    res = pileup.scan_tau_for_fit(fit, r, names, times_s=t)
    direct = pileup.scan_tau(a, s, r, times_s=t, ring_deg=RING)
    assert res.drift_fitted and (res.tau_s, res.sigma_tau_s) == (direct.tau_s, direct.sigma_tau_s)
    del each[4]                                             # six elements: no ring, the check as before
    fewer = pileup.scan_tau_for_fit(fit, r, names, times_s=t)
    assert fewer.n_elements == 6 and not fewer.drift_fitted
    listed = [[types.SimpleNamespace(peaks=[types.SimpleNamespace(area=a[p, j], area_err=s[p, j])])
               for p in range(len(a))] for j in range(7)]
    code = types.SimpleNamespace(each=listed, combined=[{}] * len(a))
    assert pileup.scan_tau_for_fit(code, r, names, times_s=t).drift_fitted
    assert not pileup.scan_tau_for_fit(code, r, times_s=t).drift_fitted     # columns not named: no ring


def test_the_correction_keeps_the_times():
    a, s, r, t = _drifting(0.85e-6, n=9, seed=15)
    corr = pileup.correction(r, times_s=t)
    assert np.array_equal(corr.times_s, t)
    assert pileup.correction(r).times_s is None


def test_a_busy_scan_through_the_experiment_takes_its_point_times(tmp_path):
    """The scripting API's path: ``FluorescenceResult.rate_source(noise=True, times=True)`` gives each point's clock
    time from the SPEC file, the correction keeps it, and ``scan_tau`` fits the drift term with it."""
    from synthetic import elements_scan as me
    from lss_core.experiment import Experiment
    path, _truth = me.write(str(tmp_path), n=24, seed=3, area=3e6, dt=[1.02] * 7, tau_s=0.85e-6)
    exp = Experiment(path)
    flu = exp.fluorescence([1], window=me.WINDOW, elements=True)
    rates, numbers, _measured, _kappa, times = flu.rate_source(noise=True, times=True)
    assert times.shape == (len(rates),) and np.isfinite(times).all() and np.all(np.diff(times) > 0)
    assert np.allclose(times, exp.point_times(1).start)
    assert np.array_equal(flu.pileup_correction(True).times_s, times)
    flu.fit_elements()
    res = flu.scan_tau()
    assert res.drift_fitted and abs(res.tau_s - 0.85e-6) < 3 * res.sigma_tau_s
    kept = flu.select(list(range(0, 24, 2))) if hasattr(flu, 'select') else None
    if kept is not None:
        r2, _n, _m, _k, t2 = kept.rate_source(noise=True, times=True)
        assert np.array_equal(t2, times[::2]) and len(r2) == 12
