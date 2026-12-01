"""Confidence intervals by the unified Neyman construction of Feldman and Cousins (#261).

G. J. Feldman and R. D. Cousins, "A Unified Approach to the Classical Statistical Analysis of Small Signals",
Phys. Rev. D 57, 3873 (1998), https://doi.org/10.1103/PhysRevD.57.3873 (arXiv:physics/9711021v2, read in full
2026-12-01; section, equation and table numbers below are the paper's).

**Why.** A result near a physical boundary (a line's area ≥ 0, a signal over a known background) needs an
interval that turns smoothly from an upper limit into a two-sided interval as the signal grows. Choosing between
the two after seeing the data ("flip-flopping", §III A) undercovers: about 85 % for a stated 90 %. The standard
upper limit can also be empty (a 90 % limit at x0 = −1.8 σ). The paper orders the outcomes x that join the
acceptance region at each µ by the likelihood ratio

    R = P(x|µ) / P(x|µ_best),   µ_best the physically allowed µ that makes x most likely     (Eq. 4.1),

and takes the confidence interval for a measured x0 as every µ whose acceptance region holds x0 (Fig. 1). The
intervals cover at the stated level by construction: exactly for a Gaussian, at least for the discrete Poisson
case, where some overcoverage can't be avoided. They are never empty. They also decouple the interval's
confidence level from a goodness-of-fit test (§IV C, ``gaussian_gof`` and ``poisson_gof``).

**What is here** (all GUI-free; numbers in the units of the measurement, σ = 1 by default):

- *Gaussian with the mean bounded below* (§IV B, Eqs. 3.1, 4.2–4.4, Table X): ``gaussian_acceptance``,
  ``gaussian_interval``, ``gaussian_intervals`` (many at once, from ``gaussian_belt``), ``gaussian_upper_limit``
  (the upper end), ``gaussian_gof``.
- *Poisson signal on a known background* (§IV A, Eq. 3.2, Tables I–IX): ``poisson_ranks`` (Table I),
  ``poisson_belt``, ``poisson_interval``, ``poisson_gof``, and the sensitivity of §VI (Table XII)
  ``poisson_sensitivity``.
- *The standard intervals and flip-flopping* (§II B, III; Eqs. 2.5, 2.6): ``standard_gaussian_upper``,
  ``standard_gaussian_central``, ``flip_flop_gaussian`` and ``gaussian_coverage``, which shows Fig. 4's 85 %.
- *The general method* (§V; Eqs. 5.4–5.7): ``delta_chi2_gauss`` (Eq. 5.5), ``delta_chi2_poisson`` (Eq. 5.6,
  after Baker and Cousins, Nucl. Instr. Meth. 221, 437 (1984)), ``mc_critical_value`` (the α quantile of the
  statistic over simulated experiments at one parameter point), and ``mc_region`` (the points whose data
  statistic is below it, Eq. 5.7). Any model with physical bounds can use them: give a simulator and a
  statistic.

**Checked** (``tests/test_confidence.py``): Table X at all four confidence levels, Tables I–IX and XII, the
paper's statements in the text (x = 1.28 at 90 %, 1.64 at x = 0, the 1/|x| fall, the 85 % of flip-flopping), and
the coverage: exact for the Gaussian, ≥ CL for the Poisson on a fine grid of µ.
"""
import math

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm, poisson

CL_1SIGMA = 0.6827                      # the paper's "68.27 %" (one Gaussian σ)
LEVELS = (CL_1SIGMA, 0.90, 0.95, 0.99)  # the confidence levels of the paper's tables
POISSON_STEP = 0.005                    # the µ grid of the paper's Poisson construction (§IV A)


# ---- Gaussian with the mean bounded below (§IV B) --------------------------------------------------------------

def _gaussian_bounds(mu, t):
    """The acceptance interval [x1, x2] (σ = 1, boundary at 0) whose ends have R = exp(−t²/2) (Eq. 4.3): on the
    right x2 = µ + t; on the left µ − t while that is ≥ 0, else where exp(xµ − µ²/2) = exp(−t²/2)."""
    x2 = mu + t
    x1 = mu - t
    if x1 < 0:
        x1 = -math.inf if mu <= 0 else (mu * mu - t * t) / (2.0 * mu)
    return x1, x2


def gaussian_acceptance(mu, cl=0.95):
    """[x1, x2], in units of σ, of the acceptance region at the true mean ``mu`` ≥ 0 (σ = 1, boundary 0):
    R(x1) = R(x2) and the probability between them is ``cl`` (Eq. 4.4). At µ = 0, x1 = −∞ and x2 = Φ⁻¹(cl)
    (1.28 at 90 %: below it the interval is an upper limit, §IV B)."""
    mu = float(mu)
    if mu < 0:
        raise ValueError('the mean is bounded below by 0 (shift the boundary in gaussian_interval)')

    def short(t):
        x1, x2 = _gaussian_bounds(mu, t)
        return norm.cdf(x2 - mu) - norm.cdf(x1 - mu) - cl
    t = brentq(short, 0.0, 40.0, xtol=1e-12)
    return _gaussian_bounds(mu, t)


def _gaussian_mu_where(x0, cl, which, mu_hi):
    """The µ at which the acceptance region's end ``which`` (0: x1, 1: x2) passes x0 (both ends rise with µ)."""
    f = lambda mu: gaussian_acceptance(mu, cl)[which] - x0
    return brentq(f, 0.0, mu_hi, xtol=1e-10)


def gaussian_interval(x0, cl=0.95, sigma=1.0, boundary=0.0):
    """The unified interval (µ1, µ2) for a Gaussian measurement ``x0`` with standard error ``sigma`` of a mean
    bounded below by ``boundary`` (Table X with σ = 1, boundary 0). ``x0`` may be unphysical (below the
    boundary): the interval is then an upper limit, never empty, falling as 1/|x0| far below (§IV B). µ1 is
    ``boundary`` (an upper limit) while x0 is below the acceptance region of µ = boundary, and the interval is
    two-sided above it. Quote the measured value and its error too (§VII)."""
    if sigma <= 0:
        raise ValueError('sigma must be > 0')
    x = (float(x0) - boundary) / sigma
    hi = max(x, 0.0) + 12.0
    mu2 = 0.0 if gaussian_acceptance(0.0, cl)[0] > x else _gaussian_mu_where(x, cl, 0, hi)
    mu1 = 0.0 if gaussian_acceptance(0.0, cl)[1] >= x else _gaussian_mu_where(x, cl, 1, hi)
    return boundary + sigma * mu1, boundary + sigma * mu2


def gaussian_belt(cl=0.95, mu_max=15.0, step=0.001):
    """The confidence belt (Fig. 10): (µ grid, x1, x2) of the acceptance regions on ``[0, mu_max]`` (σ = 1)."""
    mu = np.arange(0.0, mu_max + step / 2, step)
    lo, hi = np.zeros_like(mu), np.full_like(mu, 40.0)
    for _ in range(80):                                   # bisection on t for every µ at once (as gaussian_acceptance)
        t = 0.5 * (lo + hi)
        x1 = np.where(t <= mu, mu - t, np.where(mu > 0, (mu * mu - t * t) / (2.0 * np.maximum(mu, 1e-300)), -np.inf))
        short = norm.cdf(t) - norm.cdf(x1 - mu) < cl
        lo, hi = np.where(short, t, lo), np.where(short, hi, t)
    t = 0.5 * (lo + hi)
    x1 = np.where(t <= mu, mu - t, np.where(mu > 0, (mu * mu - t * t) / (2.0 * np.maximum(mu, 1e-300)), -np.inf))
    return mu, x1, mu + t


def gaussian_intervals(x0, cl=0.95, sigma=1.0, boundary=0.0, belt=None):
    """``gaussian_interval`` for many measurements at once (arrays µ1, µ2): the belt computed once on a 0.001
    grid of µ and inverted by interpolation (both ends rise with µ), within about 1e-6 σ of the exact values.
    ``belt``: a ``gaussian_belt(cl)`` to reuse; it must reach µ above the largest x0."""
    x = (np.atleast_1d(np.asarray(x0, float)) - boundary) / sigma
    mu, x1, x2 = belt if belt is not None else gaussian_belt(cl, mu_max=max(float(x.max()), 0.0) + 12.0)
    mu2 = np.where(x < x1[1], 0.0, np.interp(x, x1[1:], mu[1:]))      # x1 is −∞ at µ = 0
    below = x < x1[1]
    if below.any():                                                     # far below: x1 ≈ (µ² − t0²)/2µ, t0 at µ → 0
        t0 = norm.ppf(cl)
        mu2 = np.where(below, (np.sqrt(x * x + t0 * t0) + x), mu2)    # the root of µ² − 2xµ − t0² = 0 (Eq. 4.3)
    mu1 = np.where(x <= x2[0], 0.0, np.interp(x, x2, mu))
    return boundary + sigma * mu1, boundary + sigma * mu2


def gaussian_upper_limit(x0, cl=0.95, sigma=1.0, boundary=0.0):
    """The upper end µ2 of ``gaussian_interval``: the limit to quote when the interval reaches the boundary."""
    return gaussian_interval(x0, cl, sigma, boundary)[1]


def gaussian_gof(x0, sigma=1.0, boundary=0.0):
    """The goodness-of-fit analogue of §IV C: P(x ≤ x0 | µ = boundary). Below 1 % (Table X's italics) the
    measurement is unlikely for every physical µ, and the interval must be read with caution."""
    return float(norm.cdf((float(x0) - boundary) / sigma))


def standard_gaussian_upper(x0, cl=0.90, sigma=1.0):
    """The standard upper limit (Eq. 2.5): x0 + Φ⁻¹(cl)·σ, which is below 0 (empty) for x0 < −Φ⁻¹(cl)·σ."""
    return float(x0) + norm.ppf(cl) * sigma


def standard_gaussian_central(x0, cl=0.90, sigma=1.0):
    """The standard central interval (Eq. 2.6): x0 ± Φ⁻¹((1 + cl)/2)·σ."""
    z = norm.ppf(0.5 + cl / 2.0) * sigma
    return float(x0) - z, float(x0) + z


def flip_flop_gaussian(x0, cl=0.90, threshold=3.0):
    """Physicist X's policy of §III A (σ = 1): an upper limit below ``threshold`` σ and a central interval above
    it, with a negative measurement taken as 0 for the limit. Not a confidence interval: see
    ``gaussian_coverage`` (85 % for 1.36 < µ < 4.28 at 90 %, Fig. 4)."""
    if x0 < threshold:
        return 0.0, standard_gaussian_upper(max(x0, 0.0), cl)
    lo, hi = standard_gaussian_central(x0, cl)
    return max(lo, 0.0), hi


def gaussian_coverage(mu, interval, xs=None, sigma=1.0):
    """P(µ ∈ interval(x) | µ) for x ~ N(µ, σ²), integrated on a fine grid of x: the fraction of experiments whose
    interval holds the true ``mu``. ``interval`` maps x0 to (µ1, µ2)."""
    if xs is None:
        xs = np.linspace(mu - 9 * sigma, mu + 9 * sigma, 18001)
    inside = np.array([lo <= mu <= hi for lo, hi in (interval(x) for x in xs)], float)
    w = norm.pdf(xs, mu, sigma)
    integrate = getattr(np, 'trapezoid', None) or np.trapz        # NumPy 2 renamed it
    return float(integrate(inside * w, xs) / integrate(w, xs))


# ---- Poisson signal on a known background (§IV A) --------------------------------------------------------------

def poisson_ranks(mu, b, cl=0.90, n_max=None):
    """Table I for signal mean ``mu`` on background ``b``: per n, (P(n|µ), µ_best = max(0, n − b), P(n|µ_best),
    R, rank), and the acceptance region [n1, n2]. The ns join in decreasing R (ties: the more probable first)
    until their summed P(n|µ) reaches ``cl``; rank is 0 for those left out."""
    n_max = int(n_max if n_max is not None else max(20, mu + b + 12 * math.sqrt(mu + b + 1)))
    n = np.arange(n_max + 1)
    p = poisson.pmf(n, mu + b)
    best = np.maximum(0.0, n - b)
    pbest = poisson.pmf(n, best + b)
    r = p / pbest
    order = np.argsort(_order_key(r, p), kind='stable')
    total = np.cumsum(p[order])
    k = int(np.searchsorted(total, cl - 1e-12)) + 1
    rank = np.zeros(len(n), int)
    rank[order[:k]] = np.arange(1, k + 1)
    acc = n[rank > 0]
    return dict(n=n, p=p, mu_best=best, p_best=pbest, r=r, rank=rank, n1=int(acc.min()), n2=int(acc.max()))


def _order_key(r, p):
    """Sort key for the ns: decreasing R, ties (R equal to 12 digits) broken by the more probable n first."""
    return -np.round(r, 12) - 1e-14 * p


def _accepted(mu, b, cl, n):
    """Boolean (len(mu), len(n)): n in the acceptance region at each µ (vectorised Table I construction)."""
    mu = np.atleast_1d(np.asarray(mu, float))
    p = poisson.pmf(n[None, :], (mu + b)[:, None])
    r = p / poisson.pmf(n, np.maximum(0.0, n - b) + b)[None, :]
    order = np.argsort(_order_key(r, p), axis=1, kind='stable')
    csum = np.cumsum(np.take_along_axis(p, order, axis=1), axis=1)
    k = (csum < cl - 1e-12).sum(axis=1) + 1                    # the first k in rank order reach cl
    take = np.arange(len(n))[None, :] < k[:, None]
    acc = np.zeros_like(take)
    np.put_along_axis(acc, order, take, axis=1)
    return acc


def _n_grid(mu_max, b):
    return np.arange(int(mu_max + b + 12 * math.sqrt(mu_max + b + 1)) + 1)


def poisson_belt(b, cl=0.90, mu_max=None, step=POISSON_STEP, mu_min=0.0):
    """The confidence belt (Fig. 7) for background ``b``: (µ grid, n1, n2), the acceptance region's ends at each
    µ on ``[mu_min, mu_max]`` in steps of ``step`` (the paper's 0.005)."""
    mu_max = float(mu_max if mu_max is not None else 60.0)
    mu = np.round(np.arange(mu_min, mu_max + step / 2, step), 10)
    n = _n_grid(mu_max, b)
    acc = _accepted(mu, b, cl, n)
    n1 = np.argmax(acc, axis=1)
    n2 = len(n) - 1 - np.argmax(acc[:, ::-1], axis=1)
    return mu, n1, n2


def _holds(n0, mu, b, cl):
    n = _n_grid(mu, b)
    return bool(_accepted([mu], b, cl, n)[0, n0]) if n0 < len(n) else False


def _edge(n0, b, cl, inside, outside, tol=1e-7):
    """Bisect between a µ whose region holds n0 and one whose region does not: the belt's edge (where the tables'
    rounded values come from; the grid only finds which segment)."""
    while abs(outside - inside) > tol:
        mid = 0.5 * (inside + outside)
        if _holds(n0, mid, b, cl):
            inside = mid
        else:
            outside = mid
    return 0.5 * (inside + outside)


def _upper_raw(n0, b, cl, step, lo, hi):
    """The top-most µ in [lo, hi] whose region holds n0, its edge bisected; None when no grid µ there holds it.
    ``hi`` is widened while the window's top still holds n0."""
    while True:
        mu, n1, n2 = poisson_belt(b, cl, mu_max=hi, step=step, mu_min=lo)
        held = (n1 <= n0) & (n0 <= n2)
        if not held.any():
            return None
        if not held[-1]:
            break
        lo, hi = hi - step, hi + max(2.0, hi - lo)
    i = int(np.nonzero(held)[0].max())
    return _edge(n0, b, cl, float(mu[i]), float(mu[i + 1]))


def _raw_interval(n0, b, cl, step, belt=None, refine=True):
    """(µ1, µ2) for n0 on the belt: the bottom-most and the top-most µ whose region holds n0 (the first pathology
    of §IV A, a set of µ that is not simply connected, taken as the paper does), each edge bisected between grid
    points when ``refine``."""
    if belt is None:
        belt = poisson_belt(b, cl, mu_max=n0 + 6 * math.sqrt(n0 + 1) + 6, step=step)
    mu, n1, n2 = belt
    held = (n1 <= n0) & (n0 <= n2)
    if not held.any():
        return 0.0, 0.0
    i, j = int(np.nonzero(held)[0].min()), int(np.nonzero(held)[0].max())
    lo, hi = float(mu[i]), float(mu[j])
    if refine:
        if i > 0:
            lo = _edge(n0, b, cl, lo, float(mu[i - 1]))
        if j < len(mu) - 1:
            hi = _edge(n0, b, cl, hi, float(mu[j + 1]))
    return lo, hi


def poisson_interval(n0, b, cl=0.90, step=POISSON_STEP, monotone=True, b_scan=3.0, b_step=0.01, window=1.5):
    """The unified interval (µ1, µ2) for ``n0`` events observed on a known mean background ``b`` (Tables II–IX).

    ``monotone`` handles the second pathology of §IV A. µ2 should not rise with b, but the discreteness of n makes
    it a sawtooth that dips and jumps back (n0 = 0 at 68.27 %: 0.145 at b = 2.00, 0.405 at 2.05). The paper forces
    it non-increasing by lengthening intervals, so µ2(b) is the largest µ2 at any b' in [b, b + ``b_scan``]. The
    scan steps b' by ``b_step``, looks for µ2 only in ``window`` above the running maximum, and bisects each
    upward jump in b to its top (the paper searched b on 0.001 steps with finer searches). The ends are the belt's
    edges, bisected between the 0.005 grid points, so they round to the tables' 0.01. Values with ``poisson_gof``
    below 1 % are the tables' italics."""
    n0 = int(n0)
    mu1, mu2 = _raw_interval(n0, b, cl, step)
    if not monotone or b_scan <= 0:
        return mu1, mu2
    best = mu2
    prev_b, prev = b, mu2
    for bb in np.round(np.arange(b + b_step, b + b_scan + b_step / 2, b_step), 10):
        up = _upper_raw(n0, float(bb), cl, step, max(best - 2 * step, 0.0), best + window)
        if up is not None and up > prev + 1e-6:                 # a jump between prev_b and bb: find its top
            lo_b, hi_b = prev_b, float(bb)
            for _ in range(30):
                mid = 0.5 * (lo_b + hi_b)
                v = _upper_raw(n0, mid, cl, step, max(best - 2 * step, 0.0), best + window)
                if v is not None and v > prev + 1e-6:
                    hi_b, up = mid, v
                else:
                    lo_b = mid
        if up is not None:
            best = max(best, up)
        prev_b, prev = float(bb), (up if up is not None else -1.0)
    return mu1, best


def poisson_gof(n0, b):
    """The goodness-of-fit analogue of §IV C: P(n ≤ n0 | µ = 0, b). Below 1 %, the tables' italics."""
    return float(poisson.cdf(int(n0), b))


def poisson_sensitivity(b, cl=0.90, step=POISSON_STEP, monotone=False, tail=1e-7):
    """The sensitivity of §VI (Table XII): the mean upper limit µ2 over experiments with background ``b`` and no
    signal, Σ_n P(n|0, b) µ2(n, b). Report it beside an upper limit when fewer events are seen than the
    background predicts."""
    n_hi = int(poisson.isf(tail, b)) + 1
    belt = poisson_belt(b, cl, mu_max=n_hi + 6 * math.sqrt(n_hi + 1) + 6, step=step)
    total = 0.0
    for n0 in range(n_hi + 1):
        mu2 = poisson_interval(n0, b, cl, step, monotone=True)[1] if monotone else _raw_interval(n0, b, cl, step, belt)[1]
        total += poisson.pmf(n0, b) * mu2
    return total


# ---- the general method (§V) -----------------------------------------------------------------------------------

def delta_chi2_gauss(n, b, mu, mu_best, sigma):
    """Eq. 5.5: Σ_i [(n_i − b_i − µ_i)² − (n_i − b_i − µbest_i)²] / σ_i², the ordering in the Gaussian regime."""
    n, b, mu, mu_best, sigma = (np.asarray(v, float) for v in (n, b, mu, mu_best, sigma))
    return float(np.sum(((n - b - mu) ** 2 - (n - b - mu_best) ** 2) / sigma ** 2))


def delta_chi2_poisson(n, b, mu, mu_best):
    """Eq. 5.6, the likelihood form for Poisson bins (Baker and Cousins 1984), usable in all cases:
    2 Σ_i [µ_i − µbest_i + n_i ln((µbest_i + b_i)/(µ_i + b_i))], with 0 · ln(·) = 0."""
    n, b, mu, mu_best = (np.asarray(v, float) for v in (n, b, mu, mu_best))
    with np.errstate(divide='ignore', invalid='ignore'):
        lg = np.where(n > 0, n * np.log((mu_best + b) / (mu + b)), 0.0)
    return float(2.0 * np.sum(mu - mu_best + lg))


def mc_critical_value(theta, simulate, statistic, cl=0.90, n_experiments=2000, rng=None):
    """Δχ²_c(θ) of §V B: the ``cl`` quantile of ``statistic(data, theta)`` over ``n_experiments`` experiments
    ``simulate(theta, rng)`` drawn at the parameter point ``theta``. ``statistic`` is −2 ln R with the best fit
    restricted to the physical region (Eqs. 5.4–5.6): a fit allowed into the unphysical region breaks the
    coverage. Far from boundaries and with one parameter it approaches the χ²(1) quantile (2.71 at 90 %); near
    a boundary, or with multiple minima, it does not, which is why it is simulated."""
    rng = rng if rng is not None else np.random.default_rng(0)
    vals = np.array([statistic(simulate(theta, rng), theta) for _ in range(int(n_experiments))], float)
    return float(np.quantile(vals, cl))


def mc_region(thetas, data, simulate, statistic, cl=0.90, n_experiments=2000, seed=0):
    """Eq. 5.7: the parameter points θ whose data statistic is below their own Δχ²_c(θ), as a boolean array over
    ``thetas`` (one point per entry: a number, or a tuple for several parameters). Each point draws its
    experiments from a generator seeded by ``seed`` and the point's own value, so the region does not depend on
    the order or the spacing of the points."""
    out = []
    for theta in thetas:
        key = np.frombuffer(np.atleast_1d(np.asarray(theta, float)).tobytes(), np.uint32)
        crit = mc_critical_value(theta, simulate, statistic, cl, n_experiments,
                                 np.random.default_rng([int(seed)] + [int(v) for v in key]))
        out.append(statistic(data, theta) < crit)
    return np.array(out, bool)
