"""The Bayesian fit of the line area (tests/tools/xrf_bayes.py, fitbench phase 4, task 3).

The spectra here are drawn from the fit's own model (a Gaussian on a quadratic), on the channels of the shootout's
condition ``clean`` (Zn Kα, the nominal calibration), so the truth is the Gaussian's area in counts and the tests
check the sampler and its intervals, not the model's fit to the detector's real line shape. The model's expected
counts are written out here from their definition, not taken from the tool."""
import math
import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import xrf_bayes as xb          # noqa: E402
import xrf_shootout as xs       # noqa: E402

COND = xs.conditions()['clean']
CHANNELS = np.arange(1, COND.channels + 1, dtype=float)
ENERGY = COND.calib[0] + COND.calib[1] * CHANNELS + COND.calib[2] * CHANNELS ** 2
SPEC = SimpleNamespace(energy=ENERGY)
STEP = float(COND.calib[1])


def expected(area, b0=50.0, b1=-5.0, b2=3.0, centre=None, fwhm=None):
    """Expected counts per channel: a Gaussian of ``area`` counts at the condition's line with the detector's
    FWHM, on b0 + b1 u + b2 u^2 with u = (E - line) / (2 FWHM)."""
    c = COND.line if centre is None else centre
    f = COND.fwhm if fwhm is None else fwhm
    s = f / (2 * math.sqrt(2 * math.log(2)))
    u = (ENERGY - c) / (2 * COND.fwhm)
    return (area * STEP / (s * math.sqrt(2 * math.pi)) * np.exp(-0.5 * ((ENERGY - c) / s) ** 2)
            + np.maximum(b0 + b1 * u + b2 * u * u, 0.0))


def test_a_noise_free_line_is_recovered_within_its_error():
    y = expected(3000.0)
    res = xb.bayes_fit(COND, [SPEC] * 3, [y] * 3, esc='0')
    for r in res:
        assert r['ok'], r['why']
        err = 0.5 * (r['hi'] - r['lo'])
        assert abs(r['median'] - 3000.0) < err, r
        assert abs(r['centre'] - COND.line) < 1e-3 and abs(r['fwhm'] / COND.fwhm - 1) < 1e-2
    got = xb.bayes_t(COND, [SPEC] * 3, [y] * 3, esc='0')
    assert [g[0] for g in got] == [r['median'] for r in res]


def test_the_escape_term_takes_off_an_escape_under_the_line():
    """A strong peak 1.740 keV above the line puts its Si escape under the line. With ``esc=1`` the escape (Reed's
    fraction of the counts above, as the reader's P3 strips it) is a fixed part of the model, and the line is
    recovered; without it the Gaussian takes the escape too."""
    base = expected(3000.0) + expected(3e6, b0=0.0, b1=0.0, b2=0.0, centre=COND.line + 1.740)
    y = base + xb._escape(ENERGY, base, 1.0)
    with_esc = xb.bayes_fit(replace_escape(1.0), [SPEC] * 3, [y] * 3, esc='1')[0]
    without = xb.bayes_fit(replace_escape(1.0), [SPEC] * 3, [y] * 3, esc='0')[0]
    err = 0.5 * (with_esc['hi'] - with_esc['lo'])
    assert abs(with_esc['median'] - 3000.0) < err, with_esc
    assert without['median'] - 3000.0 > 3 * err, without


def replace_escape(scale):
    from dataclasses import replace
    return replace(COND, detector=replace(COND.detector, escape=scale))


def test_at_zero_line_photons_the_estimate_is_near_zero_and_the_interval_reaches_zero():
    """With the area >= 0 (so the estimate and the interval are never negative, by construction; not tested), a
    central interval's lower end is a percentile of a positive quantity, so it never contains 0 exactly. 'Covers
    0' is read as: the interval reaches down to 0 within one error (16th percentile <= half the interval's
    width). Truncated-normal theory says that fails only where the unconstrained maximum
    is about 1.9 errors or more above 0, about 3 % of spectra; at least 90 % must pass."""
    rng = np.random.default_rng([20261130, 0])
    counts = [rng.poisson(expected(0.0)).astype(float) for _ in range(100)]
    res = xb.bayes_fit(COND, [SPEC] * 100, counts, esc='0')
    assert all(r['ok'] for r in res)
    # with no line, the estimate sits near 0: within two half-widths of its interval on at least 90 % of spectra
    # (measured 95 %; a background the model misses would push it up and fail this)
    near = np.mean([r['median'] <= (r['hi'] - r['lo']) for r in res])
    assert near >= 0.9, near
    reach = np.mean([r['lo'] <= 0.5 * (r['hi'] - r['lo']) for r in res])
    assert reach >= 0.9, reach


def test_the_same_input_gives_the_same_numbers():
    rng = np.random.default_rng([20261130, 1])
    counts = [rng.poisson(expected(500.0)).astype(float) for _ in range(5)]
    a = xb.bayes_t(COND, [SPEC] * 5, counts)
    b = xb.bayes_t(COND, [SPEC] * 5, [c.copy() for c in counts])
    assert a == b and all(v is not None for v in a)
    other = [counts[0] + 1.0] + counts[1:]              # other counts: another stream
    assert xb.bayes_t(COND, [SPEC] * 5, other)[1] != a[1]


def test_the_68_percent_interval_covers_the_truth_68_percent_of_the_time():
    """200 spectra, area 2000 counts on about 50 counts a channel (some 30 errors above the detection limit), one
    series: the truth lies in the central 68 % interval of 0.6-0.76 of them (± 2.4 binomial errors around 0.68)."""
    rng = np.random.default_rng([20261130, 2])
    mu = expected(2000.0)
    counts = [rng.poisson(mu).astype(float) for _ in range(200)]
    res = xb.bayes_fit(COND, [SPEC] * 200, counts, esc='0')
    assert all(r['ok'] for r in res)
    cover = np.mean([r['lo'] <= 2000.0 <= r['hi'] for r in res])
    assert 0.6 <= cover <= 0.76, cover
    med = np.array([r['median'] for r in res])
    assert abs(np.mean(med) - 2000.0) < 3 * np.std(med) / math.sqrt(200)


def test_a_chain_with_too_few_effective_samples_gives_no_number(monkeypatch):
    monkeypatch.setitem(xb.SAMPLER, 'steps', 500)
    monkeypatch.setitem(xb.SAMPLER, 'burn', 250)
    monkeypatch.setitem(xb.SAMPLER, 'longer', 600)          # the one longer chain is still far too short
    rng = np.random.default_rng([20261130, 3])
    counts = [rng.poisson(expected(500.0)).astype(float) for _ in range(3)]
    res = xb.bayes_fit(COND, [SPEC] * 3, counts)
    assert all(not r['ok'] and 'effective samples' in r['why'] for r in res)
    assert xb.bayes_t(COND, [SPEC] * 3, counts) == [None] * 3


@pytest.mark.parametrize('kw', [dict(prior='jeffreys'), dict(series='0'), dict(width='detector'), dict(win='1.5')])
def test_the_options_give_finite_honest_numbers(kw):
    rng = np.random.default_rng([20261130, 4])
    counts = [rng.poisson(expected(1000.0)).astype(float) for _ in range(5)]
    got = xb.bayes_t(COND, [SPEC] * 5, counts, **kw)
    for v in got:
        assert v is not None and v[0] >= 0 and v[1] > 0
        assert abs(v[0] - 1000.0) < 5 * v[1]


def test_an_unknown_option_is_refused():
    with pytest.raises(ValueError):
        xb.bayes_t(COND, [SPEC], [expected(100.0)], prior='uniform')
