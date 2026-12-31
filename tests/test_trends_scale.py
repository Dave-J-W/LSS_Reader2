"""The trend fits do not depend on the scale of the data (#944, invariant I58 in docs/physics_notes.md): the
exponential and double exponential fitters work on y and σ divided by a power of two near the median of |y|
(trends._y_rescaled), so a rescaling by a power of two gives the same model, change time and relative parameters bit
for bit, and any other factor the same model and change time to the fit's tolerance."""
import math

import numpy as np
import pytest

from lss_core import trends


def _burn(seed=4):
    """A synthetic burn: a fall to 60 % with a 30 s time constant over 120 s, 2 % noise (its scale is 1)."""
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, 120.0, 4.0)
    y = 0.6 + 0.4 * np.exp(-t / 30.0)
    s = 0.02 * y
    return t, y + rng.normal(0, s), s


def _verdict(t, y, s):
    c = trends.compare(t, y, s)
    return c.best, (None if c.change is None else c.change.best), {m: f.chi2 for m, f in c.fits.items()}


@pytest.mark.parametrize('k', [-20, -7, 1, 7, 17, 30])
def test_a_power_of_two_changes_nothing(k):
    t, y, s = _burn()
    base = _verdict(t, y, s)
    c = 2.0 ** k
    got = _verdict(t, y * c, s * c)
    assert got[0] == base[0] and got[1] == base[1]                     # bit for bit
    assert got[2] == base[2]                                            # every model's chi2 too


@pytest.mark.parametrize('c', [1e-3, 0.37, 146005.0, 4.23e8])
def test_any_factor_gives_the_same_model_and_change_time(c):
    t, y, s = _burn()
    base = _verdict(t, y, s)
    got = _verdict(t, y * c, s * c)
    assert got[0] == base[0]
    assert got[1] == pytest.approx(base[1], rel=1e-6)


def test_the_amplitudes_and_their_covariance_follow_the_scale():
    t, y, s = _burn()
    c = 2.0 ** 17
    for model in ('exponential', 'double exponential'):
        p0, cov0, chi0 = trends.FITTERS[model](t, y, s)
        p1, cov1, chi1 = trends.FITTERS[model](t, y * c, s * c)
        d = np.ones(len(p0))
        d[0::2] = c
        assert np.array_equal(p1, p0 * d) and np.array_equal(cov1, cov0 * np.outer(d, d)) and chi1 == chi0
        assert math.isfinite(chi0)
