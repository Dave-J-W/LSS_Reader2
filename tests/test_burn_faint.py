"""#448: the burn's stretched and separated readings of a faint peak.

Weighted by sqrt(observed counts), with the stretch w and shift delta free and A >= 0, the fit of a faint frame
read a peak where there was none: on 40-point frames (a Gaussian peak of FWHM 6 points, the shape known) with
10 counts a point of background and no peak, the mean reading was +38 counts and I +- sigma covered the truth in
38 % of frames; with 100 counts a point, +127 counts and 55 % (synthetic, 1,000 frames each, measured 2026-12-06).
burn._frame_fit now weights a frame of few counts by the fitted model and holds w = 1, delta = 0 (A free in sign)
where the peak is below HOLD_Z standard errors. A bright frame is fitted as before."""
import math

import numpy as np
import pytest

from lss_core import burn

N, FWHM = 40, 6.0
X = np.arange(N, dtype=float)
C = (N - 1) / 2
SHAPE = np.exp(-0.5 * ((X - C) / (FWHM / 2.3548)) ** 2)
AREA = float(SHAPE.sum())


def frames(rng, peak, bkg, draws, w=1.0, gain=1.0):
    """Poisson frames, normalised by ``gain`` (a monitor), with the reader's errors: sqrt(counts) × gain, zeros
    given the largest error, as _measure_frame does."""
    true = np.exp(-0.5 * ((X - C) / (FWHM / 2.3548 * w)) ** 2)
    lam = peak / true.sum() * true + bkg
    for _ in range(draws):
        n = rng.poisson(lam).astype(float)
        y, s = n * gain, np.sqrt(n) * gain
        s = np.where(s > 0, s, np.nan)
        yield y, np.where(np.isfinite(s), s, np.nanmax(s))


def reading(fit):
    p, pe, chi2, cov = fit[:4]
    aw = p[0] * p[2]
    aw_e = math.sqrt(max((p[2] * pe[0]) ** 2 + (p[0] * pe[2]) ** 2 + 2 * p[0] * p[2] * cov[0, 2], 0.0))
    return aw * AREA, aw_e * AREA


def study(peak, bkg, draws=300, seed=448, gain=1.0, w=1.0):
    est, sig, held = [], [], []
    for y, s in frames(np.random.default_rng(seed), peak, bkg, draws, w=w, gain=gain):
        f = burn._frame_fit(X, y, s, SHAPE, C)
        I, Ie = reading(f)
        est.append(I / gain)
        sig.append(Ie / gain)
        held.append(f[4])
    est, sig = np.array(est), np.array(sig)
    return est.mean(), est.std() / math.sqrt(draws), 100 * np.mean(np.abs(est - peak) <= sig), np.mean(held)


@pytest.mark.parametrize('bkg', [10.0, pytest.param(100.0, marks=pytest.mark.slow)])    # 100: 73 s on CI (#439)
def test_no_peak_reads_zero_within_its_error_and_the_errors_cover(bkg):
    mean, sem, cover, held = study(0, bkg)
    assert abs(mean) < 3.5 * sem + 0.5, (mean, sem)          # was +38 and +127
    assert 58 < cover < 80, cover                             # aim 68.3 %; was 38 and 55 %
    assert held > 0.95


def test_a_faint_peak_reads_its_counts():
    mean, sem, cover, _ = study(30, 10.0)                     # was 1.53 × the truth
    assert abs(mean - 30) < 3.5 * sem + 1.0, (mean, sem)
    assert 58 < cover < 80, cover


def test_a_monitor_normalised_frame_reads_the_same():
    """The errors follow counts on any scale (s² = k·y): the frame's k is found, the weights are the model's."""
    a = study(30, 10.0, draws=60, seed=7)
    b = study(30, 10.0, draws=60, seed=7, gain=3.7e-6)
    assert a[0] == pytest.approx(b[0], rel=1e-4) and a[2] == b[2]     # the optimiser's tolerance


def test_a_bright_frame_is_fitted_as_before():
    for y, s in frames(np.random.default_rng(3), 3000, 1000, 5, w=1.2):
        new = burn._frame_fit(X, y, s, SHAPE, C)
        old = burn._stretch_fit(X, y, s, X, SHAPE, C)
        assert not new[4]
        assert np.array_equal(new[0], old[0]) and np.array_equal(new[1], old[1])


def test_a_bright_stretched_peak_is_still_read_with_its_stretch():
    for y, s in frames(np.random.default_rng(5), 1000, 10, 20, w=1.4):
        f = burn._frame_fit(X, y, s, SHAPE, C)
        assert not f[4] and f[0][2] == pytest.approx(1.4, abs=0.15)


def test_errors_that_do_not_follow_counts_are_kept():
    rng = np.random.default_rng(1)
    y = rng.poisson(10 + 5 * SHAPE).astype(float)
    assert burn._counts_scale(y, np.sqrt(y)) == pytest.approx(1.0)
    assert burn._counts_scale(y, np.full(N, 2.0)) is None     # flat errors: another error model
    assert burn._counts_scale(y - 10, np.sqrt(y)) is None     # background subtracted: negative values


def test_a_burn_that_fades_away_keeps_its_intensities_and_drops_its_positions():
    """measure_gid on frames whose peak fades to nothing: the faint frames are held, their intensity is a number
    with its error (never refused), their position and FWHM are NaN (not measured), not the reference's."""
    rng = np.random.default_rng(11)
    q = 0.01 * X
    peaks = np.linspace(2000, 0, 12)
    profiles = []
    for pk in peaks:
        n = rng.poisson(pk / AREA * SHAPE + 20).astype(float)
        profiles.append(np.column_stack([q, n, np.sqrt(np.maximum(n, 1))]))
    for est in ('stretched', 'separated'):
        vals, ref, _w, fits = burn.measure_gid(profiles, None, None, est)
        I, Ie = vals['intensity']
        held = np.array([f.get('held', False) for f in fits])
        assert held[-1] and not held[0]
        assert np.all(np.isfinite(I)) and np.all(np.isfinite(Ie)) and np.all(Ie > 0)
        assert np.all(np.isnan(vals['centre'][0][held])) and np.all(np.isnan(vals['fwhm'][0][held]))
        assert np.all(np.isfinite(vals['centre'][0][~held]))
        assert abs(I[-1]) < 4 * Ie[-1]
