"""lss_core/fitcore/elements.py: per-element fits that reach the model's floor (#705, the issue on per-element errors
near 1e-9 below the edge with the scatter held). The model is clipped at a floor of 1e-9 before the Poisson deviance.
On the owner's real energy scans the fits went there in two ways:
- an element's start (the sum's background times the element's side-band share, net of the held scatter) lay below
  zero in every channel with counts. There the deviance residuals do not change with the parameters, so the fit never
  moved from its start, and its Fisher errors, from a model of 1e-9, came out about 1e-5 of the honest ones;
- with a few counts in the window, a negative line dug into channels with no counts, where the clipped model cost
  nothing, and the Fisher information there, divided by 1e-9, made the error up to 9 times too small.
Synthetic spectra shaped as those: 59 channels of a few counts each, under a held scatter or not, mostly no line."""
import numpy as np
import pytest
from scipy.optimize import least_squares

from lss_core.fitcore import elements as E

X = np.round(np.arange(4.95, 5.535, 0.01), 3)
WINDOW = (X[0], X[-1])
U = (X - X.mean()) / (X[-1] - X[0])
LO = np.array([-np.inf, WINDOW[0], 0.03, -np.inf, -np.inf])
HI = np.array([np.inf, WINDOW[1], 0.5, np.inf, np.inf])


def _case(seed=0, line=0.0):
    held = 0.6 + 0.8 * np.exp(-(X - X[0]) / 0.25)          # the held scatter, falling across the window
    peak = line * np.exp(-4 * np.log(2) * (X - 5.235) ** 2 / 0.15 ** 2)
    n = np.random.default_rng(seed).poisson(held + 0.3 + peak).astype(float)
    m = E._Model(X, U, 'own', fixed=held, powers=(0, 1))
    return m, n, LO, HI


def _sparse(seed, bg=0.3):
    """A window of about 18 counts and no line, as at the real point whose area read -17 errors."""
    n = np.random.default_rng(1000 + seed).poisson(np.full(len(X), bg)).astype(float)
    return E._Model(X, U, 'own', powers=(0, 1)), n


def _old_fit(m, n, th0):
    """The objective and the errors before #705: the model clipped at the floor, every channel in the information."""
    def res(th):
        mu = np.maximum(m.mu(th), E._FLOOR)
        t = np.where(n > 0, n * np.log(np.maximum(n, E._FLOOR) / mu), 0.0)
        return np.sign(n - mu) * np.sqrt(np.maximum(2 * (mu - n + t), 0.0))
    span = np.where(np.isfinite(HI - LO), HI - LO, 0.0)
    th0 = np.clip(np.asarray(th0, float), LO + 1e-6 * span, HI - 1e-6 * span)
    th = least_squares(res, th0, bounds=(LO, HI), method='trf', x_scale='jac', max_nfev=4000).x
    mu = np.maximum(m.mu(th), E._FLOOR)
    J = m.jac(th)
    return th, np.linalg.pinv(J.T @ (J / mu[:, None]))


FLOORED = 1                                              # a sparse window whose model reaches 0 in empty channels
TRAPPED = [0.2, 5.235, 0.15, -3.2, 0.9]                  # a seed below zero in every channel, as on the real scan
SANE = [0.2, 5.235, 0.15, 0.3, 0.0]


@pytest.mark.parametrize('seed', range(4))
def test_a_seed_below_the_floor_leaves_it_for_the_fit_a_sane_seed_finds(seed):
    m, n, lo, hi = _case(seed, line=4.0)                  # a line, so that the fit has one optimum
    assert E._floored(m, n, np.array(TRAPPED), every=True)
    th, cov, chi2, dof, at, ok, share = E._poisson_map(m, n, TRAPPED, lo, hi, None)
    assert ok and not E._floored(m, n, th)
    ref = E._poisson_map(m, n, SANE, lo, hi, None)        # the same data from a start above the floor
    a, err = E._area_and_error(th, cov, 1.0, m)
    a_ref, err_ref = E._area_and_error(ref[0], ref[1], 1.0, m)
    assert abs(a - a_ref) < 0.05 * err_ref and abs(err / err_ref - 1) < 0.05


@pytest.mark.parametrize('seed', range(4))
def test_with_no_line_the_seed_below_the_floor_still_leaves_it_and_its_error_does_not_collapse(seed):
    """Below the edge, as on the real scan: no line, so the area is near 0 with a broad error."""
    m, n, lo, hi = _case(seed)
    th, cov, chi2, dof, at, ok, share = E._poisson_map(m, n, TRAPPED, lo, hi, None)
    assert ok and not E._floored(m, n, th) and chi2 < 5    # a fit, not chi2/dof near 1e9 on the floor
    a, err = E._area_and_error(th, cov, 1.0, m)
    assert err > 1e-2 and abs(a) < 3 * err                # on the floor it was about 3e-6


def test_before_705_the_seed_below_the_floor_stayed_put_and_its_error_collapsed():
    """The defect itself, kept as a characterisation of the objective as it was."""
    m, n, lo, hi = _case(0)
    th, cov = _old_fit(m, n, TRAPPED)
    ref = E._poisson_map(m, n, SANE, lo, hi, None)
    assert np.allclose(th, TRAPPED)
    assert E._area_and_error(th, cov, 1.0, m)[1] < 1e-3 * E._area_and_error(ref[0], ref[1], 1.0, m)[1]


@pytest.mark.parametrize('seed', range(3))
def test_a_fit_that_stays_above_the_floor_is_as_before_705_bit_for_bit(seed):
    m, n, lo, hi = _case(seed, line=4.0)
    th, cov = E._poisson_map(m, n, SANE, lo, hi, None)[:2]
    assert not (m.mu(th) <= E._FLOOR).any()
    th0, cov0 = _old_fit(m, n, SANE)
    assert np.array_equal(th, th0) and np.array_equal(cov, cov0)


def test_the_data_start_is_above_the_floor_wherever_there_are_counts():
    m, n, lo, hi = _case(2)
    th = E._data_start(m, n, np.array(TRAPPED))
    assert th[0] >= 0 and th[4] == 0.0
    assert np.all(m.mu(th)[n > 0] > E._FLOOR)


def test_before_705_a_negative_line_dug_into_empty_channels_with_an_error_of_almost_0():
    """The second way, kept as a characterisation: of 300 such windows, 157 read areas more than 3 errors from 0 (141
    more than 10), and the smallest error was 2e-6 of the window's (gidder, 2026-12-16)."""
    m, n = _sparse(FLOORED)                               # one of them: an area of -8e5 errors, its error 2e-6
    th, cov = _old_fit(m, n, [0.0, 5.235, 0.15, 0.3, 0.0])
    a, err = E._area_and_error(th, cov, 1.0, m)
    assert (m.mu(th) <= E._FLOOR).any() and abs(a) > 1e3 * err and err < 1e-4


def test_sparse_windows_with_no_line_state_areas_within_their_errors_of_0():
    """Since #705: of 300 such windows none reads an area more than 3 errors from 0, and 98 % lie within 2 (gidder,
    2026-12-16); with 5 counts a channel, where the floor is never reached, nothing changed. Here 60 of them."""
    pulls, floored = [], 0
    for seed in range(60):
        m, n = _sparse(seed)
        th, cov = E._poisson_map(m, n, [0.0, 5.235, 0.15, 0.3, 0.0], LO, HI, None)[:2]
        a, err = E._area_and_error(th, cov, 1.0, m)
        assert err > 1e-3, seed                          # before, as small as 2e-6
        floored += bool((m.mu(th) <= E._FLOOR).any())
        pulls.append(abs(a) / err)
    pulls = np.array(pulls)
    assert floored > 10                                   # the case is met: the model touches 0 in empty channels
    assert np.max(pulls) < 3.5 and np.mean(pulls < 2) > 0.9, (np.max(pulls), np.mean(pulls < 2))
    assert np.mean(pulls < 1) > 0.3                       # and not by errors made huge (measured: 0.48 within 1)


def test_where_the_model_touched_the_floor_the_error_is_at_least_the_profile_likelihoods():
    """``_profiled``: the height's error is the wider side of the profile likelihood's half-width (the deviance up by
    1) where that is larger than the information's. Checked here against a profile computed on its own: at the stated
    error, on either side, the deviance has risen by at least 1, so the error covers the profile's interval."""
    m, n = _sparse(FLOORED)
    th, cov = E._poisson_map(m, n, [0.0, 5.235, 0.15, 0.3, 0.0], LO, HI, None)[:2]
    assert (m.mu(th) <= E._FLOOR).any()
    sd = np.sqrt(cov[0, 0])

    def resid(t):                                         # the deviance residuals, with the cost below the floor
        raw = m.mu(t)
        mu = np.maximum(raw, E._FLOOR)
        d = np.maximum(2 * (mu - n + np.where(n > 0, n * np.log(np.maximum(n, E._FLOOR) / mu), 0.0)), 0.0)
        sign = np.where(raw < E._FLOOR, np.where(n > 0, 1.0, -1.0), np.sign(n - mu))
        return sign * np.sqrt(d + 2 * np.maximum(E._FLOOR - raw, 0.0))
    d0 = float(np.sum(resid(th) ** 2))
    rise = []
    for sgn in (1, -1):                                  # the deviance at the stated error, the rest refitted
        h = th[0] + sgn * sd
        r = least_squares(lambda t: resid(np.r_[h, t]), th[1:], bounds=(LO[1:], HI[1:]), x_scale='jac')
        rise.append(float(np.sum(r.fun ** 2)) - d0)
    assert min(rise) > 0.95, rise                        # before #705 the error was 2e-6: a rise of about 0
