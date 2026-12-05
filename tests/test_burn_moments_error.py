"""#448 item 2: the burn's 'moments' intensity error carries the baseline's own error.

The moments estimator (the legacy burn test's arithmetic, ``lss_core.burn``) sums the window's points minus a
straight line through the means of its first and last three points. That net sum is linear in the points,
c @ y, so its error is sqrt(sum c^2 s^2). Before 2026-12-05 it was sqrt(sum s^2), which leaves the baseline's
error out. On synthetic Poisson profiles (40 points, a peak of 100 counts on 10 counts a point) it covered 36 %
(aim 68.27 %). Over peaks of 0-10^4 counts on 0-100 a point and 20-80 points it covered 21-69 %, the less the
larger the background, at every count level. With the baseline's error it covers 64-70 % (the lowest at a peak
of 10 counts on no background, where Poisson's discreteness dominates)."""
import numpy as np
import pytest

from lss_core import burn


def _profiles(rng, n, npts=40, peak=100.0, bg=10.0, fwhm=6.0):
    x = np.arange(npts, dtype=float)
    sd = fwhm / 2.3548
    mu = bg + peak * np.exp(-0.5 * ((x - npts / 2) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    y = rng.poisson(mu, size=(n, npts)).astype(float)
    return x, mu, [np.column_stack((x, yy, np.sqrt(np.maximum(yy, 1.0)))) for yy in y]


def test_the_net_weights_reproduce_the_baseline_subtraction():
    rng = np.random.default_rng(1)
    for n in (8, 9, 20, 41):
        x = np.sort(rng.uniform(0, 3, n))
        y = rng.normal(5, 2, n)
        c = burn._baseline_net_weights(x)
        assert c @ y == pytest.approx(np.sum(y - burn._baseline(x, y)), rel=1e-12, abs=1e-12)
    x = np.full(8, 1.0)                                                   # one x: the baseline is the head's mean
    y = np.arange(8.0)
    assert burn._baseline_net_weights(x) @ y == pytest.approx(np.sum(y - burn._baseline(x, y)))


def test_moments_intensity_error_is_the_net_sums_and_covers():
    rng = np.random.default_rng(448)
    x, mu, prof = _profiles(rng, 2000)
    v, ref, window, _ = burn.measure_gid(prof, qxy_range=(x[0], x[-1]), estimator='moments')
    xw = ref['x']
    assert len(xw) == len(x)                                             # the whole profile is the window
    c = burn._baseline_net_weights(xw)
    step = 1.0
    a, ae = np.array(v['intensity'][0]), np.array(v['intensity'][1])
    y = np.array([p[:, 1] for p in prof])
    s = np.array([p[:, 2] for p in prof])
    assert a == pytest.approx(y @ c * step)
    assert ae == pytest.approx(np.sqrt((s ** 2) @ (c ** 2)) * step)
    truth = float(mu @ c) * step
    coverage = np.mean(np.abs(a - truth) <= ae)
    assert 0.64 <= coverage <= 0.72, coverage
    old = np.mean(np.abs(a - truth) <= np.sqrt((s ** 2).sum(1)) * step)  # without the baseline's error
    assert old < 0.45, old
