"""Pile-up correction and resolving time (lss_core.pileup, #409), against an event-level synthetic truth.

The generator does not use the module's formulae. It draws Poisson arrivals, merges a photon that comes within
τ of the previous photon of an event into it at the summed energy, and histograms the events (the last channel
takes everything beyond the axis, as an overflow bin). Two live clocks:

- 'free': live = real; arrivals over the live time, a photon within τ of its predecessor joins its event;
- 'stops_at_trigger': the live clock stops at each trigger for a dead period (2 µs) longer than any chain, so
  triggers are Poisson over the live time and each one's followers (exponential gaps in real time, chained
  while each gap is under τ) join it; photons in the rest of the dead time are lost and not counted, and the
  truth is the photons that arrived in live time.

The module only sees the histograms and the live times.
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
FREE, STOPS = 'free', 'stops_at_trigger'


def _sigma(e):
    return np.sqrt(0.12 ** 2 + 8 * np.log(2) * 3.65e-3 * 0.115 * np.maximum(e, 0)) / 2.3548


def _photons(rng, n, harmonic=0.0):
    """Kinds (0 elastic, 1 Cu K alpha, 2 Compton hump, 3 the beam's second harmonic) and measured energies."""
    p = np.array([0.35, 0.40, 0.25, 0.0])
    p[:3] *= 1 - harmonic
    p[3] = harmonic
    kind = rng.choice(4, n, p=p)
    e = np.choose(kind, [np.full(n, BEAM), np.full(n, CU), rng.normal(9.6, 0.15, n), np.full(n, 2 * BEAM)])
    return kind, e + rng.normal(0.0, 1.0, n) * _sigma(e)


def simulate(rng, R, tau, live=LIVE, bg_rate=0.0, clock=FREE, harmonic=0.0):
    """One spectrum: (counts per channel, true Cu photons in the window, recorded events in the window)."""
    n = rng.poisson(R * live)
    kind, e = _photons(rng, n, harmonic)
    if clock == FREE:
        t = np.sort(rng.uniform(0.0, live, n))
        start = np.ones(n, dtype=bool)
        start[1:] = np.diff(t) >= tau                     # a photon within τ of the previous one joins its event
        cid = np.cumsum(start) - 1
        ev = np.bincount(cid, weights=e) if n else np.zeros(0)
    else:                                                 # n triggers in live time; followers in the dead time
        ev = e.copy()
        active = np.arange(n)
        while active.size:
            active = active[rng.exponential(1.0 / R, active.size) < tau]
            ev[active] += _photons(rng, active.size, harmonic)[1]
    if bg_rate:
        ev = np.concatenate((ev, rng.uniform(10.6, 20.4, rng.poisson(bg_rate * live))))
    ch = np.clip(np.rint(ev / GAIN).astype(int), 0, N_CH - 1)
    counts = np.bincount(ch, minlength=N_CH).astype(float)
    true_cu = int(np.sum((kind == 1) & (e >= CU_WINDOW[0]) & (e < CU_WINDOW[1])))
    rec_cu = int(np.sum((ev >= CU_WINDOW[0]) & (ev < CU_WINDOW[1])))
    return counts, true_cu, rec_cu


def series(seed, tau=TAU, rates=RATES, bg_rate=0.0, live=LIVE, clock=FREE, harmonic=0.0):
    rng = np.random.default_rng(seed)
    out = [simulate(rng, R, tau, live, bg_rate, clock, harmonic) for R in rates]
    spectra = np.array([o[0] for o in out])
    return spectra, np.array([o[1] for o in out]), np.array([o[2] for o in out]), np.full(len(rates), live)


# -- the model's algebra -------------------------------------------------------------------------------------

def test_input_rate_inverts_the_recorded_rate():
    R = np.array([1e3, 1e4, 1e5, 1e6])
    r = R * np.exp(-R * TAU)
    assert np.allclose(pileup.input_rate(r, TAU), R, rtol=1e-12)
    with pytest.raises(ValueError):
        pileup.input_rate(0.5 / TAU, TAU)
    assert np.array_equal(pileup.input_rate(r, TAU, clock=STOPS), r)     # the stopped clock: r = R
    with pytest.raises(ValueError):
        pileup.input_rate(r, TAU, clock='paralysable')


@pytest.mark.parametrize('clock,k', [(FREE, 2), (STOPS, 1)])
def test_correction_derivative_matches_finite_difference(clock, k):
    r = np.array([1e3, 3e4, 3e5])
    f, _ = pileup.pileup_correction(r, TAU, clock=clock)
    d = 1e-12
    fd = (pileup.pileup_correction(r, TAU + d, clock=clock)[0]
          - pileup.pileup_correction(r, TAU - d, clock=clock)[0]) / (2 * d)
    _, sf = pileup.pileup_correction(r, TAU, sigma_tau=1.0, clock=clock)
    assert np.allclose(sf, fd, rtol=1e-5)
    assert np.allclose(f, np.exp(k * pileup.input_rate(r, TAU, clock) * TAU))
    assert abs(pileup.pileup_correction(1e3, TAU, clock=clock)[0] - (1 + k * 1e3 * TAU)) < 1e-6


def test_the_correction_needs_a_clock():
    with pytest.raises(TypeError):
        pileup.pileup_correction(1e4, TAU)
    with pytest.raises(TypeError):
        pileup.correct_counts(10.0, 1.0, 1e4, TAU)


def test_tau_zero_changes_nothing():
    r = np.array([1e2, 1e4, 1e6])
    for clock, k in ((FREE, 2), (STOPS, 1)):
        f, sf = pileup.pileup_correction(r, 0.0, clock=clock)
        assert np.array_equal(f, np.ones(3)) and np.array_equal(sf, np.zeros(3))
        c, s, common = pileup.correct_counts([10.0, 20.0, 30.0], [1.0, 2.0, 3.0], r, 0.0, clock=clock)
        assert np.array_equal(c, [10.0, 20.0, 30.0]) and np.array_equal(s, [1.0, 2.0, 3.0])
        assert np.array_equal(common, np.zeros(3))
        # τ = 0 with an error: F = 1, but σ_F = k r σ_τ is not 0
        _, sf = pileup.pileup_correction(r, 0.0, 1e-8, clock=clock)
        assert np.allclose(sf, k * r * 1e-8)


def test_correct_counts_keeps_the_common_error_apart():
    c, s, common = pileup.correct_counts([100.0, 400.0], [10.0, 20.0], [1e4, 2e4], TAU, 2e-8, clock=FREE)
    f, sf = pileup.pileup_correction([1e4, 2e4], TAU, 2e-8, clock=FREE)
    assert np.allclose(c, f * [100.0, 400.0]) and np.allclose(s, f * [10.0, 20.0])
    assert np.allclose(common, sf * [100.0, 400.0])


def test_sum_fraction_of_two_lines():
    # half at 8, half at 10 keV: pairs sum to 16 (1/4), 18 (1/2), 20 (1/4)
    c = np.zeros(N_CH)
    c[800] = c[1000] = 1000.0
    assert pileup.sum_fraction(c, ENERGY, 10.5, 19.0) == pytest.approx(0.75)
    assert pileup.sum_fraction(c, ENERGY, 10.5, 20.47) == pytest.approx(1.0)
    assert pileup.sum_fraction(c, ENERGY, 17.0, 20.47) == pytest.approx(0.75)


@pytest.mark.parametrize('clock', [FREE, STOPS])
def test_noiseless_counts_above_give_tau_exactly(clock):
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
        rr = N / live
        q = rr / pileup.input_rate(rr, TAU) if clock == FREE else np.exp(-rr * TAU)
        spectra[:, 1800] = N * ((1 - q) * q * p2 + (1 - q) ** 2 * p3)
    res = pileup.measure_tau(spectra, ENERGY, BEAM, live, fwhm_kev=0.2, clock=clock)
    assert res.ok, res.message
    assert res.tau == pytest.approx(TAU, rel=1e-6)


# -- recovery on the event-level truth -----------------------------------------------------------------------

def _pulls(seeds, clock):
    pulls, rel = [], []
    for seed in seeds:
        spectra, _, _, live = series(seed, clock=clock)
        res = pileup.measure_tau(spectra, ENERGY, BEAM, live, clock=clock)
        assert res.ok, res.message
        assert not {'window_on_line', 'high_chi2', 'capped'} & set(res.flags), res.message
        pulls.append((res.tau - TAU) / res.sigma_tau)
        rel.append(res.sigma_tau / res.tau)
    return np.array(pulls), np.array(rel)


def test_tau_recovered_with_honest_errors_over_seeds():
    pulls, rel = _pulls(range(100, 160), FREE)
    within1, within2 = np.sum(np.abs(pulls) < 1), np.sum(np.abs(pulls) < 2)
    # 68 % and 95 % expected: 41 and 57 of 60; binomial bounds about 3 SD wide
    assert 30 <= within1 <= 52, pulls
    assert within2 >= 53, pulls
    assert abs(pulls.mean()) < 0.45                   # bias under ~0.45 σ (3.5 SE of the mean of 60)
    assert 0.7 < pulls.std(ddof=1) < 1.35
    assert np.median(rel) < 0.06                      # τ to a few % from 8 spectra


def test_tau_recovered_with_a_clock_that_stops_at_the_trigger():
    pulls, rel = _pulls(range(300, 360), STOPS)
    within1, within2 = np.sum(np.abs(pulls) < 1), np.sum(np.abs(pulls) < 2)
    assert 30 <= within1 <= 52, pulls
    assert within2 >= 53, pulls
    assert abs(pulls.mean()) < 0.45
    assert np.median(rel) < 0.06


@pytest.mark.parametrize('clock,k', [(FREE, 2), (STOPS, 1)])
def test_corrected_line_counts_match_the_truth_at_each_rate(clock, k):
    zs, ratio_raw, ratio_cor, ratio_wrong, n_true = [], [], [], [], 0
    wrong = STOPS if clock == FREE else FREE
    for seed in range(20):
        spectra, true_cu, rec_cu, live = series(500 + seed, clock=clock)
        res = pileup.measure_tau(spectra, ENERGY, BEAM, live, clock=clock)
        assert res.ok, res.message
        r = pileup.recorded_rate(spectra, ENERGY, live)
        cor, stat, common = pileup.correct_counts(rec_cu, np.sqrt(rec_cu), r, res.tau, res.sigma_tau,
                                                  clock=clock)
        f, sf = pileup.pileup_correction(r, res.tau, res.sigma_tau, clock=clock)
        p0 = 1.0 / f
        # recorded = binomial thinning of the truth: var = N_true P0 (1 − P0); plus the common τ error
        sd = np.sqrt(f ** 2 * true_cu * p0 * (1 - p0) + common ** 2)
        zs.append((cor - true_cu) / sd)
        n_true = n_true + true_cu
        ratio_raw.append(rec_cu / true_cu)
        ratio_cor.append(cor / true_cu)
        ratio_wrong.append(pileup.correct_counts(rec_cu, 0 * rec_cu, r, res.tau, clock=wrong)[0] / true_cu)
    zs = np.array(zs)
    assert np.mean(np.abs(zs) < 2) > 0.9, zs
    ratio_raw, ratio_cor = np.mean(ratio_raw, axis=0), np.mean(ratio_cor, axis=0)
    ratio_wrong = np.mean(ratio_wrong, axis=0)
    expected_loss = 1 - np.exp(-k * RATES * TAU)
    se = np.sqrt(expected_loss / n_true)              # binomial SE of the lost share, 20 seeds: 0.6 to 1.1e-4
    assert np.all(np.abs(1 - ratio_raw - expected_loss) < 4 * se)   # the generator loses what the clock says
    assert np.all(np.abs(ratio_cor - 1) < 4 * se)                   # and the right correction restores it
    # the wrong clock is off by about Rτ (0.5 %) at the top rate, over or under
    assert abs(ratio_wrong[-1] - 1) > 0.003 and np.sign(ratio_wrong[-1] - 1) == (1 if clock == STOPS else -1)


@pytest.mark.parametrize('clock,k', [(FREE, 2), (STOPS, 1)])
def test_clock_exponent_tells_the_clocks_apart(clock, k):
    """At a fixed sample the line's counts per monitor (∝ R) and live second fall as e^(−kRτ)."""
    rates = np.geomspace(2.5e4, 2.5e5, 5)            # a wider reach than the series above: Rτ to 0.05
    spectra, true_cu, rec_cu, live = series(77, rates=rates, clock=clock)
    r = pileup.recorded_rate(spectra, ENERGY, live)
    norm = rec_cu / live / rates
    kk, sk, msg = pileup.clock_exponent(norm, np.sqrt(rec_cu) / live / rates, r, TAU)
    assert abs(kk - k) < max(3 * sk, 0.25), msg
    assert sk < 0.3 and ('nearest ' + clock) in msg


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
    assert 'background' in plain.flags and 'consider background=True' in plain.message
    assert plain.tau > TAU                                    # the background reads as pile-up through the origin
    res = pileup.measure_tau(spectra, ENERGY, BEAM, live, background=True)
    assert res.ok
    assert abs(res.tau - TAU) < 3 * res.sigma_tau
    assert abs(res.background - 20.0) < 3 * res.sigma_background


def test_a_share_of_the_counts_above_the_beam_is_fitted_and_flagged():
    """Beam harmonics (here 2E, at 20 keV, where elastic + elastic sums land too) give counts above the beam
    in proportion to the counts, not to counts x rate; the rate span tells them from pile-up."""
    h = 3e-4
    spectra, _, _, live = series(43, harmonic=h, live=20.0)
    plain = pileup.measure_tau(spectra, ENERGY, BEAM, live)
    assert 'harmonic' in plain.flags and 'consider harmonic=True' in plain.message
    assert plain.tau > TAU * 1.05
    res = pileup.measure_tau(spectra, ENERGY, BEAM, live, harmonic=True)
    assert abs(res.tau - TAU) < 3 * res.sigma_tau, res.message
    assert abs(res.harmonic - h) < 3 * res.sigma_harmonic, res.message
    assert res.harmonic > 3 * res.sigma_harmonic


# -- wrong inputs: flagged, never a crash --------------------------------------------------------------------

def test_a_wrong_beam_energy_is_flagged():
    spectra, _, _, live = series(11)
    low = pileup.measure_tau(spectra, ENERGY, 9.5, live)        # the window starts on the elastic line's tail
    assert low.ok and 'window_on_line' in low.flags and 'check beam_kev' in low.message
    assert 'high_chi2' in low.flags
    lower = pileup.measure_tau(spectra, ENERGY, 9.0, live)      # the window holds the elastic line
    assert lower.ok and 'capped' in lower.flags and 'window_on_line' in lower.flags
    r_max = pileup.recorded_rate(spectra, ENERGY, live).max()
    assert lower.tau == pytest.approx(pileup.CAP_RT / r_max)
    assert 'zero' not in lower.flags
    assert np.isfinite(lower.sigma_tau)
    right = pileup.measure_tau(spectra, ENERGY, BEAM, live)
    assert not {'window_on_line', 'high_chi2', 'capped'} & set(right.flags), right.message


def test_an_ev_axis_is_converted_and_a_beam_off_the_axis_is_refused():
    spectra, _, _, live = series(12)
    kev = pileup.measure_tau(spectra, ENERGY, BEAM, live)
    ev = pileup.measure_tau(spectra, ENERGY * 1000.0, BEAM, live)
    assert ev.ok and 'ev_axis' in ev.flags and 'eV' in ev.message
    assert ev.tau == pytest.approx(kev.tau, rel=1e-9)
    off = pileup.measure_tau(spectra, ENERGY * 1000.0, 10000.0, live)
    assert not off.ok and 'keV' in off.message and 'outside' in off.message
    off = pileup.measure_tau(spectra, ENERGY, 30.0, live)
    assert not off.ok and 'outside' in off.message


def test_weak_evidence_gives_a_number_with_a_warning():
    spectra, _, _, live = series(7)
    two = pileup.measure_tau(spectra[3:5], ENERGY, BEAM, live[3:5])
    assert two.ok and 'few_spectra' in two.flags and two.sigma_tau > 0
    assert abs(two.tau - TAU) < 4 * two.sigma_tau
    one = pileup.measure_tau(spectra[-1:], ENERGY, BEAM, live[-1:], background=True)
    assert one.ok and 'dropped' in one.flags and one.background is None
    s2, _, _, l2 = series(8, rates=np.geomspace(1e4, 1.4e4, 5))
    narrow = pileup.measure_tau(s2, ENERGY, BEAM, l2)
    assert narrow.ok and 'narrow_span' in narrow.flags
    span = narrow.rate.max() / narrow.rate.min()
    assert ('%.3gx' % span) in narrow.message
    nb = pileup.measure_tau(s2, ENERGY, BEAM, l2, background=True)
    assert nb.ok and np.isfinite(nb.sigma_tau)
    s3, _, _, l3 = series(9, rates=np.geomspace(1e2, 1e3, 5), live=1.0)
    few = pileup.measure_tau(s3, ENERGY, BEAM, l3)
    assert few.ok and set(few.flags) & {'few_counts', 'no_counts'} and few.sigma_tau > 0
    assert few.tau - 2 * few.sigma_tau < TAU < few.tau + 4 * few.sigma_tau


def test_no_counts_above_gives_zero_with_an_upper_limit():
    shape = np.zeros(N_CH)
    shape[[804, 1000]] = [400.0, 600.0]
    spectra = np.array([shape, 3 * shape, 9 * shape])
    res = pileup.measure_tau(spectra, ENERGY, BEAM, np.ones(3))
    assert res.ok and res.tau == 0.0 and 'no_counts' in res.flags
    N = spectra[:, :-1].sum(axis=1)
    x = N * N * pileup.sum_fraction(shape, ENERGY, res.window_kev[0], res.window_kev[1])
    assert res.sigma_tau == pytest.approx(-np.log(0.32) / x.sum())


def test_none_only_when_nothing_can_be_computed():
    spectra, _, _, live = series(10)
    assert not pileup.measure_tau(np.zeros((0, N_CH)), ENERGY, BEAM, np.zeros(0)).ok
    empty = pileup.measure_tau(spectra, ENERGY, 20.3, live)                 # the window is past the axis
    assert not empty.ok and 'no channel' in empty.message
    only3 = np.zeros((3, N_CH))
    only3[:, 300] = [1e3, 3e3, 9e3]                                          # 3 keV: no pair reaches 10.6 keV
    nopair = pileup.measure_tau(only3, ENERGY, BEAM, np.ones(3))
    assert not nopair.ok and 'no pair' in nopair.message
