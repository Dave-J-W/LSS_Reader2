"""Pile-up correction and resolving time (lss_core.pileup, #409), against an event-level synthetic truth.

The generator does not use the module's formulae: it draws Poisson arrival times, merges photons closer than τ
to their predecessor into one event at the summed energy, and histograms the events (the last channel takes
everything beyond the axis, as an overflow bin). The module only sees the histograms and the live times.
"""
import itertools

import numpy as np
import pytest

from lss_core import pileup

GAIN = 0.01                     # keV per channel
N_CH = 2048                     # 0 to 20.47 keV: elastic + elastic (20 keV) is on the axis, triples overflow
ENERGY = np.arange(N_CH) * GAIN
BEAM = 10.0
CU = 8.04
CU_WINDOW = (7.7, 8.4)
TAU = 200e-9                    # s
LIVE = 4.0                      # s per spectrum
RATES = np.geomspace(2.5e3, 2.5e4, 8)   # input photons per live second: 10x; 2Rτ = 1 % at the top


def _sigma(e):
    return np.sqrt(0.12 ** 2 + 8 * np.log(2) * 3.65e-3 * 0.115 * np.maximum(e, 0)) / 2.3548


def simulate(rng, R, tau, live=LIVE, bg_rate=0.0):
    """One spectrum: (counts per channel, true Cu photons in the window, recorded events in the window)."""
    n = rng.poisson(R * live)
    t = np.sort(rng.uniform(0.0, live, n))
    kind = rng.choice(3, n, p=[0.35, 0.40, 0.25])        # elastic, Cu K alpha, Compton hump
    e = np.where(kind == 0, BEAM, np.where(kind == 1, CU, rng.normal(9.6, 0.15, n)))
    e = e + rng.normal(0.0, 1.0, n) * _sigma(e)          # each photon's measured energy
    start = np.ones(n, dtype=bool)
    start[1:] = np.diff(t) >= tau                         # a photon within τ of the previous one joins its event
    cid = np.cumsum(start) - 1
    ev = np.bincount(cid, weights=e) if n else np.zeros(0)
    if bg_rate:
        ev = np.concatenate((ev, rng.uniform(10.6, 20.4, rng.poisson(bg_rate * live))))
    ch = np.clip(np.rint(ev / GAIN).astype(int), 0, N_CH - 1)
    counts = np.bincount(ch, minlength=N_CH).astype(float)
    true_cu = int(np.sum((kind == 1) & (e >= CU_WINDOW[0]) & (e < CU_WINDOW[1])))
    rec_cu = int(np.sum((ev >= CU_WINDOW[0]) & (ev < CU_WINDOW[1])))
    return counts, true_cu, rec_cu


def series(seed, tau=TAU, rates=RATES, bg_rate=0.0, live=LIVE):
    rng = np.random.default_rng(seed)
    out = [simulate(rng, R, tau, live, bg_rate) for R in rates]
    spectra = np.array([o[0] for o in out])
    return spectra, np.array([o[1] for o in out]), np.array([o[2] for o in out]), np.full(len(rates), live)


# -- the model's algebra -------------------------------------------------------------------------------------

def test_input_rate_inverts_the_recorded_rate():
    R = np.array([1e3, 1e4, 1e5, 1e6])
    r = R * np.exp(-R * TAU)
    assert np.allclose(pileup.input_rate(r, TAU), R, rtol=1e-12)
    with pytest.raises(ValueError):
        pileup.input_rate(0.5 / TAU, TAU)


def test_correction_derivative_matches_finite_difference():
    r = np.array([1e3, 3e4, 3e5])
    f, _ = pileup.pileup_correction(r, TAU)
    d = 1e-12
    fd = (pileup.pileup_correction(r, TAU + d)[0] - pileup.pileup_correction(r, TAU - d)[0]) / (2 * d)
    _, sf = pileup.pileup_correction(r, TAU, sigma_tau=1.0)
    assert np.allclose(sf, fd, rtol=1e-5)
    assert np.allclose(f, np.exp(2 * pileup.input_rate(r, TAU) * TAU))
    # first order: F ≈ 1 + 2rτ
    assert abs(pileup.pileup_correction(1e3, TAU)[0] - (1 + 2e3 * TAU)) < 1e-6


def test_tau_zero_changes_nothing():
    r = np.array([1e2, 1e4, 1e6])
    f, sf = pileup.pileup_correction(r, 0.0)
    assert np.array_equal(f, np.ones(3)) and np.array_equal(sf, np.zeros(3))
    c, s = pileup.correct_counts([10.0, 20.0, 30.0], [1.0, 2.0, 3.0], r, 0.0)
    assert np.array_equal(c, [10.0, 20.0, 30.0]) and np.array_equal(s, [1.0, 2.0, 3.0])


def test_sum_fraction_of_two_lines():
    # half at 8, half at 10 keV: pairs sum to 16 (1/4), 18 (1/2), 20 (1/4)
    c = np.zeros(N_CH)
    c[800] = c[1000] = 1000.0
    assert pileup.sum_fraction(c, ENERGY, 10.5, 19.0) == pytest.approx(0.75)
    assert pileup.sum_fraction(c, ENERGY, 10.5, 20.47) == pytest.approx(1.0)
    assert pileup.sum_fraction(c, ENERGY, 17.0, 20.47) == pytest.approx(0.75)


def test_noiseless_counts_above_give_tau_exactly():
    """Expected counts above the beam from the model's own formula return τ to rounding: the fit's algebra."""
    rng = np.random.default_rng(1)
    shape = np.zeros(N_CH)
    shape[[300, 804, 1000]] = [0.3, 0.3, 0.4]          # a 3 keV line too: some pairs and triples stay below
    p2, p3 = pileup.sum_fractions(shape, ENERGY, 10.6, 20.465)
    # by hand: of the pairs only 3 + 3 (6 keV) is below the window, so p2 = 1 − 0.3²; triples by enumeration
    w = {3.0: 0.3, 8.04: 0.3, 10.0: 0.4}
    want3 = sum(w[a] * w[b] * w[c] for a, b, c in itertools.product(w, repeat=3) if 10.6 <= a + b + c < 20.465)
    assert p2 == pytest.approx(1 - 0.09) and p3 == pytest.approx(want3)
    r = np.geomspace(2e3, 2e4, 6)
    live = np.full(6, 4.0)
    spectra = np.outer(r * live, shape)
    spectra[:, -1] = rng.integers(0, 1000, 6)         # overflow junk, ignored
    # the sum counts (put at 18 keV) are part of N themselves: iterate to the self-consistent expected value
    for _ in range(8):
        N = spectra[:, :-1].sum(axis=1)
        q = (N / live) / pileup.input_rate(N / live, TAU)
        spectra[:, 1800] = N * ((1 - q) * q * p2 + (1 - q) ** 2 * p3)
    res = pileup.measure_tau(spectra, ENERGY, BEAM, live, fwhm_kev=0.2)
    assert res.ok, res.message
    assert res.tau == pytest.approx(TAU, rel=1e-6)


# -- recovery on the event-level truth -----------------------------------------------------------------------

def test_tau_recovered_with_honest_errors_over_seeds():
    pulls, rel = [], []
    for seed in range(60):
        spectra, _, _, live = series(100 + seed)
        res = pileup.measure_tau(spectra, ENERGY, BEAM, live)
        assert res.ok, res.message
        pulls.append((res.tau - TAU) / res.sigma_tau)
        rel.append(res.sigma_tau / res.tau)
    pulls = np.array(pulls)
    within1, within2 = np.sum(np.abs(pulls) < 1), np.sum(np.abs(pulls) < 2)
    # 68 % and 95 % expected: 41 and 57 of 60; binomial bounds about 3 SD wide
    assert 30 <= within1 <= 52, pulls
    assert within2 >= 53, pulls
    assert abs(pulls.mean()) < 0.45                   # bias under ~0.45 σ (3.5 SE of the mean of 60)
    assert 0.7 < pulls.std(ddof=1) < 1.35
    assert np.median(rel) < 0.06                      # τ to a few % from 8 spectra


def test_corrected_line_counts_match_the_truth_at_each_rate():
    zs, ratio_raw, ratio_cor = [], [], []
    for seed in range(20):
        spectra, true_cu, rec_cu, live = series(500 + seed)
        res = pileup.measure_tau(spectra, ENERGY, BEAM, live)
        assert res.ok, res.message
        r = pileup.recorded_rate(spectra, ENERGY, live)
        cor, _ = pileup.correct_counts(rec_cu, np.sqrt(rec_cu), r, res.tau, res.sigma_tau)
        f, sf = pileup.pileup_correction(r, res.tau, res.sigma_tau)
        p0 = 1.0 / f
        # recorded = binomial thinning of the truth: var = N_true P0 (1 − P0); plus the common τ error
        sd = np.sqrt(f ** 2 * true_cu * p0 * (1 - p0) + (rec_cu * sf) ** 2)
        zs.append((cor - true_cu) / sd)
        ratio_raw.append(rec_cu / true_cu)
        ratio_cor.append(cor / true_cu)
    zs = np.array(zs)
    assert np.mean(np.abs(zs) < 2) > 0.9, zs
    ratio_raw, ratio_cor = np.mean(ratio_raw, axis=0), np.mean(ratio_cor, axis=0)
    expected_loss = 1 - np.exp(-2 * RATES * TAU)
    assert np.allclose(1 - ratio_raw, expected_loss, atol=3e-4)     # the generator loses what the model says
    assert 1 - ratio_raw[-1] > 0.008                                 # about 1 % lost at the top rate
    assert np.all(np.abs(ratio_cor - 1) < 3e-4)                      # and the correction restores it


def test_no_pileup_series_gives_tau_consistent_with_zero():
    for seed in range(5):
        spectra, true_cu, rec_cu, live = series(900 + seed, tau=0.0, live=LIVE)
        assert np.array_equal(true_cu, rec_cu)
        res = pileup.measure_tau(spectra, ENERGY, BEAM, live, min_above=0)
        assert res.ok
        assert res.tau == 0.0 or abs(res.tau) < 3 * res.sigma_tau


def test_background_above_the_beam_is_fitted_and_flagged():
    spectra, _, _, live = series(42, bg_rate=20.0)
    plain = pileup.measure_tau(spectra, ENERGY, BEAM, live)
    assert 'background' in plain.message and 'significant' in plain.message
    assert plain.tau > TAU                                    # the background reads as pile-up through the origin
    res = pileup.measure_tau(spectra, ENERGY, BEAM, live, background=True)
    assert res.ok
    assert abs(res.tau - TAU) < 3 * res.sigma_tau
    assert abs(res.background - 20.0) < 3 * res.sigma_background


def test_refuses_without_enough_evidence():
    spectra, _, _, live = series(7)
    narrow = pileup.measure_tau(spectra[3:5], ENERGY, BEAM, live[3:5])
    assert not narrow.ok and 'usable spectra' in narrow.message
    s2, _, _, l2 = series(8, rates=np.geomspace(1e4, 1.4e4, 5))
    assert not pileup.measure_tau(s2, ENERGY, BEAM, l2).ok
    assert 'span' in pileup.measure_tau(s2, ENERGY, BEAM, l2).message
    s3, _, _, l3 = series(9, rates=np.geomspace(1e2, 1e3, 5), live=1.0)
    few = pileup.measure_tau(s3, ENERGY, BEAM, l3)
    assert not few.ok and 'counts above' in few.message and few.tau is None
