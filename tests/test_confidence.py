"""lss_core.fitcore.confidence against Feldman and Cousins, Phys. Rev. D 57, 3873 (1998) (arXiv:physics/9711021v2): its
tables (tests/reference/feldman_cousins/, transcribed from the paper 2026-12-01), the statements in its text, and
the coverage that defines a confidence interval (Eq. 2.3): exact for the Gaussian, at least the stated level for
the Poisson."""
import csv
import math
import os

import numpy as np
import pytest
from scipy.stats import norm, poisson

from lss_core.fitcore import confidence as fc

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'feldman_cousins')


def _rows(name):
    with open(os.path.join(REF, name), newline='') as f:
        return [r for r in csv.DictReader(line for line in f if not line.startswith('#'))]


# ---- Gaussian with the mean bounded below (§IV B, Table X) -----------------------------------------------------

def test_table_x_every_cell():
    """All 62 rows × 4 confidence levels of Table X, to the paper's 0.01."""
    cols = ('6827', '90', '95', '99')
    n = 0
    for r in _rows('table_x_gaussian.csv'):
        x0 = float(r['x0'])
        for cl, c in zip(fc.LEVELS, cols):
            lo, hi = fc.gaussian_interval(x0, cl)
            assert (round(lo, 2), round(hi, 2)) == (float(r['lo_' + c]), float(r['hi_' + c])), (x0, cl, lo, hi)
            n += 1
    assert n == 248


def test_the_texts_gaussian_statements():
    # §IV B: at µ = 0 the acceptance region is x1 = −∞, x2 = 1.28 at 90 %: below it, an upper limit
    x1, x2 = fc.gaussian_acceptance(0.0, 0.90)
    assert x1 == -math.inf and x2 == pytest.approx(1.2816, abs=1e-4)
    assert fc.gaussian_interval(1.27, 0.90)[0] == 0.0 < fc.gaussian_interval(1.29, 0.90)[0]
    # the 90 % upper limit at x = 0 is 1.64, the standard 95 % one, not 1.28
    assert fc.gaussian_interval(0.0, 0.90) == (0.0, pytest.approx(1.6449, abs=1e-4))
    # §IV C: x0 = −2.0 gives [0, 0.4] at 90 %; the upper limit falls as 1/|x| far below
    assert round(fc.gaussian_interval(-2.0, 0.90)[1], 1) == 0.4
    u6, u12 = fc.gaussian_upper_limit(-6.0, 0.90), fc.gaussian_upper_limit(-12.0, 0.90)
    assert u12 * 12 == pytest.approx(u6 * 6, rel=0.05)
    # far above the boundary the interval is the central one (Fig. 10 against Fig. 3)
    assert fc.gaussian_interval(6.0, 0.90) == pytest.approx(fc.standard_gaussian_central(6.0, 0.90), abs=1e-6)
    # §III A: the standard 90 % upper limit is empty (below 0) at x0 = −1.8; the unified one never is
    assert fc.standard_gaussian_upper(-1.8, 0.90) < 0 < fc.gaussian_upper_limit(-1.8, 0.90)


def test_scaled_and_shifted():
    """The units of the measurement: σ and the boundary scale and shift Table X."""
    lo, hi = fc.gaussian_interval(0.5, 0.95)
    assert fc.gaussian_interval(10.0 + 0.5 * 3.0, 0.95, sigma=3.0, boundary=10.0) == pytest.approx(
        (10.0 + 3.0 * lo, 10.0 + 3.0 * hi))
    with pytest.raises(ValueError):
        fc.gaussian_interval(0.0, 0.95, sigma=0.0)


def test_gaussian_coverage_is_exact():
    """Eq. 2.3 by Monte Carlo: the 95 % intervals hold the true mean in 95 % of experiments at every µ
    (200 000 experiments each: ±0.0005), the upper limit alone in ≥ 95 %."""
    xs = np.linspace(-6, 10, 1601)
    lo, hi = fc.gaussian_intervals(xs, 0.95)
    for x in (-6.0, -2.3, 0.0, 1.61, 1.7, 4.0, 10.0):                 # the vectorised form is the exact one
        assert np.interp(x, xs, lo) == pytest.approx(fc.gaussian_interval(x, 0.95)[0], abs=2e-4)
        assert np.interp(x, xs, hi) == pytest.approx(fc.gaussian_interval(x, 0.95)[1], abs=2e-4)
    assert fc.gaussian_intervals([-30.0], 0.95)[1][0] == pytest.approx(fc.gaussian_interval(-30.0, 0.95)[1], rel=1e-3)
    rng = np.random.default_rng(3)
    for mu in (0.1, 0.5, 1.0, 2.0, 4.0):
        x = rng.normal(mu, 1.0, 200_000)
        cover = np.mean((np.interp(x, xs, lo) <= mu) & (mu <= np.interp(x, xs, hi)))
        assert abs(cover - 0.95) < 0.003, (mu, cover)
        assert np.mean(mu <= np.interp(x, xs, hi)) >= 0.95


def test_flip_flopping_undercovers():
    """§III A, Fig. 4: Physicist X's 90 % intervals cover 85 % for 1.36 < µ < 4.28; the unified ones don't
    flip-flop. At µ = 2 the implied acceptance region is [2 − 1.28, 2 + 1.64]."""
    assert fc.gaussian_coverage(2.0, fc.flip_flop_gaussian) == pytest.approx(norm.cdf(1.6449) - norm.cdf(-1.2816),
                                                                             abs=2e-3)
    assert fc.gaussian_coverage(2.0, fc.flip_flop_gaussian) == pytest.approx(0.85, abs=0.005)
    assert fc.gaussian_coverage(0.5, fc.flip_flop_gaussian) > 0.89


def test_gaussian_gof():
    """§IV C: P(x ≤ x0 | µ = 0); Table X's italics are where it is below 1 % (x0 < −2.33)."""
    assert fc.gaussian_gof(-2.3) > 0.01 > fc.gaussian_gof(-2.4)
    assert fc.gaussian_gof(0.0) == pytest.approx(0.5)


# ---- Poisson signal on a known background (§IV A, Tables I–IX, XII) --------------------------------------------

def test_table_i():
    """Table I: b = 3, µ = 0.5, 90 %: every column, and the acceptance region n = [0, 6]."""
    r = fc.poisson_ranks(0.5, 3.0, 0.90)
    want = [  # n, P(n|µ), µ_best, P(n|µ_best), R, rank
        (0, .030, 0., .050, .607, 6), (1, .106, 0., .149, .708, 5), (2, .185, 0., .224, .826, 3),
        (3, .216, 0., .224, .963, 2), (4, .189, 1., .195, .966, 1), (5, .132, 2., .175, .753, 4),
        (6, .077, 3., .161, .480, 7), (7, .039, 4., .149, .259, 0), (8, .017, 5., .140, .121, 0),
        (9, .007, 6., .132, .050, 0), (10, .002, 7., .125, .018, 0), (11, .001, 8., .119, .006, 0)]
    for n, p, best, pbest, ratio, rank in want:
        assert round(r['p'][n], 3) == p and r['mu_best'][n] == best and round(r['p_best'][n], 3) == pbest
        assert round(r['r'][n], 3) == ratio and r['rank'][n] == rank, n
    assert (r['n1'], r['n2']) == (0, 6)


ENTRIES = [  # (table, cl, b, n0): a spread of every table, and the entries the second pathology shapes
    ('II', 0.6827, 0.0, 6), ('II', 0.6827, 1.5, 0), ('II', 0.6827, 2.0, 0), ('II', 0.6827, 3.0, 4),
    ('III', 0.6827, 9.0, 11), ('IV', 0.90, 0.0, 0), ('IV', 0.90, 3.0, 1), ('IV', 0.90, 3.5, 2),
    ('IV', 0.90, 3.0, 10), ('V', 0.90, 10.0, 15), ('VI', 0.95, 2.0, 5), ('VII', 0.95, 12.0, 20),
    ('VIII', 0.99, 0.5, 9), ('IX', 0.99, 6.0, 14)]


def _table(table, b, n0):
    for r in _rows('tables_ii_ix_poisson.csv'):
        if r['table'] == table and float(r['b']) == b and int(r['n0']) == n0:
            return float(r['lo']), float(r['hi'])
    raise KeyError((table, b, n0))


@pytest.mark.parametrize('table,cl,b,n0', ENTRIES)
def test_poisson_tables(table, cl, b, n0):
    lo, hi = fc.poisson_interval(n0, b, cl)
    assert (round(lo, 2), round(hi, 2)) == _table(table, b, n0)


DIFFER = {'II': 1, 'III': 2, 'IV': 0, 'V': 8, 'VI': 1, 'VII': 10, 'VIII': 2, 'IX': 11}   # measured 2026-12-01


@pytest.mark.slow
@pytest.mark.parametrize('table', sorted(DIFFER))
def test_poisson_tables_every_entry(table):
    """Every interval of Tables II–IX (1680 in all; measured 2026-12-01: every lower end equal after rounding to
    0.01, 1645 upper ends equal, and 35 upper limits 0.01 below the table's, never above, counted per table in
    ``DIFFER``). The 35 sit where the second pathology of §IV A shapes µ2: the paper searched b on 0.001 steps over
    [0, 25] with finer searches, and its values there are slightly longer than the least non-increasing µ2(b)
    computed here. Both cover: lengthening an interval only adds coverage."""
    rows = [r for r in _rows('tables_ii_ix_poisson.csv') if r['table'] == table]
    assert len(rows) == 210
    differ = 0
    for r in rows:
        lo, hi = fc.poisson_interval(int(r['n0']), float(r['b']), float(r['cl']))
        assert round(lo, 2) == float(r['lo']), r
        d = round(float(r['hi']) - round(hi, 2), 2)
        assert d in (0.0, 0.01), (r, hi)
        differ += d > 0
    assert differ == DIFFER[table]


def test_the_texts_poisson_statements():
    # §IV C: n0 = 1, b = 3 gives [0, 1.88] at 90 %; §VI: n0 = 2, b = 3.5 a limit of 2.7 and a sensitivity of 4.6
    assert round(fc.poisson_interval(1, 3.0, 0.90)[1], 2) == 1.88
    assert round(fc.poisson_interval(2, 3.5, 0.90)[1], 1) == 2.7
    assert round(fc.poisson_sensitivity(3.5, 0.90), 1) == 4.6
    # §IV A, Fig. 7: for b = 3 at 90 % the lower end is 0 for n ≤ 4, and not for n = 5 ... (Table IV: 0.15 at 6)
    assert all(fc.poisson_interval(n, 3.0, 0.90, monotone=False)[0] == 0.0 for n in range(5))
    assert fc.poisson_interval(6, 3.0, 0.90, monotone=False)[0] > 0
    # the second pathology: the raw upper end dips with b and jumps back; forced non-increasing
    raw = fc.poisson_interval(0, 2.0, fc.CL_1SIGMA, monotone=False)[1]
    assert raw < 0.2 < fc.poisson_interval(0, 2.0, fc.CL_1SIGMA)[1]


# slow (#439): 14 s on the runner; a study/table depth check, nightly. Table X, I and the Poisson spot checks stay in quick.
@pytest.mark.slow
def test_table_xii_sensitivity():
    """Table XII at a few backgrounds (each is the mean of µ2 over experiments with no signal)."""
    want = {r['b']: r for r in _rows('table_xii_sensitivity.csv')}
    for b, col, cl in (('0.0', 's_90', 0.90), ('3.0', 's_90', 0.90), ('1.0', 's_95', 0.95)):
        assert fc.poisson_sensitivity(float(b), cl, monotone=True) == pytest.approx(float(want[b][col]), abs=0.011)


def test_poisson_coverage_at_least_the_level():
    """Eq. 2.3 for a discrete n: P(µ ∈ [µ1(n), µ2(n)] | µ) ≥ 90 % at every µ, here b = 3 on a fine grid of µ,
    computed exactly over n. Overcoverage can't be avoided (§III B), but it stays small."""
    b, cl = 3.0, 0.90
    iv = [fc.poisson_interval(n, b, cl, monotone=False) for n in range(40)]
    worst = 1.0
    for mu in np.linspace(0.0, 12.0, 241):
        cover = sum(poisson.pmf(n, mu + b) for n, (lo, hi) in enumerate(iv) if lo <= mu <= hi)
        assert cover >= cl - 1e-9, (mu, cover)
        worst = min(worst, cover)
    assert worst < 0.92


def test_poisson_gof():
    assert fc.poisson_gof(0, 5.0) == pytest.approx(math.exp(-5.0))
    assert fc.poisson_gof(1, 3.0) == pytest.approx(4 * math.exp(-3.0))


# ---- the general method (§V) -----------------------------------------------------------------------------------

def test_the_statistics_are_minus_two_log_r():
    """Eq. 5.6 for one bin is −2 ln R of Table I; Eq. 5.5 for one Gaussian measurement is −2 ln R of Eq. 4.3."""
    r = fc.poisson_ranks(0.5, 3.0, 0.90)
    for n in range(8):
        d = fc.delta_chi2_poisson([n], [3.0], [0.5], [r['mu_best'][n]])
        assert d == pytest.approx(-2 * math.log(r['r'][n]), rel=1e-9)
    for x, mu in ((1.3, 0.4), (-0.7, 1.1)):
        rx = math.exp(-(x - mu) ** 2 / 2) if x >= 0 else math.exp(x * mu - mu * mu / 2)
        assert fc.delta_chi2_gauss([x], [0.0], [mu], [max(x, 0.0)], [1.0]) == pytest.approx(-2 * math.log(rx))


# slow (#439): 11 s on the runner; a study/table depth check, nightly. test_mc_region_does_not_depend_on_the_order_of_points stays in quick.
@pytest.mark.slow
def test_the_monte_carlo_construction_reproduces_table_x():
    """mc_region with a simulator and −2 ln R as the statistic (Eqs. 5.4, 5.7) finds the interval of Table X:
    the general machinery, checked against the exact answer at 90 %."""
    def simulate(mu, rng):
        return rng.normal(mu, 1.0)

    def statistic(x, mu):
        return fc.delta_chi2_gauss([x], [0.0], [mu], [max(x, 0.0)], [1.0])

    grid = np.round(np.arange(0.0, 4.01, 0.05), 3)
    for x0 in (-1.0, 0.5, 2.0):
        inside = fc.mc_region(grid, x0, simulate, statistic, cl=0.90, n_experiments=4000, seed=int(10 * x0 + 50))
        lo, hi = fc.gaussian_interval(x0, 0.90)
        assert grid[inside].max() == pytest.approx(hi, abs=0.12) and grid[inside].min() == pytest.approx(lo, abs=0.12)


def test_mc_region_does_not_depend_on_the_order_of_points():
    def simulate(mu, rng):
        return rng.normal(mu, 1.0)

    def statistic(x, mu):
        return fc.delta_chi2_gauss([x], [0.0], [mu], [max(x, 0.0)], [1.0])
    grid = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    a = fc.mc_region(grid, 0.3, simulate, statistic, n_experiments=500, seed=1)
    b = fc.mc_region(grid[::-1], 0.3, simulate, statistic, n_experiments=500, seed=1)
    assert (a == b[::-1]).all() and a[0] and not a[-1]
