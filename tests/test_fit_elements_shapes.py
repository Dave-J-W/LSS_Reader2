"""lss_core.fitcore.elements' line shapes (#632, the ladder of line models): 'gstep' (a Gaussian and a step) and
'tail' (a Gaussian, a low-side tail and a step), beside today's 'gauss'. Synthetic series with a known truth drawn
by the plain Hypermet formula, not by the code under test."""
import math
import sys

import numpy as np
import pytest
import scipy
from scipy.special import erfc

from lss_core.fitcore import elements, peaks
from lss_core.fitcore.elements import ElementsOptions, fit_elements

X = np.round(np.arange(4.500, 5.5001, 0.010), 4)
DX = 0.010
SHIFTS = np.array([-5.0, 3.0, 6.0, 0.0, -4.0, -2.0, 4.0]) * 1e-3
WIDTHS = np.array([0.166, 0.158, 0.161, 0.168, 0.160, 0.163, 0.157])
SHARES = np.array([0.18, 0.12, 0.10, 0.16, 0.16, 0.12, 0.16])
CENTRE = 5.0
MONITOR = 1e5
SIG = 1 / math.sqrt(8 * math.log(2))      # sigma / FWHM


def hypermet(x, c, w, t, b, step):
    """The line per keV for unit area: (1 - t) Gaussian + t exp-tail (x) Gaussian + step erfc / 2, the textbook form
    (finite here: b >= 0.02 keV and x within 0.5 keV of c)."""
    s = w * SIG
    d = x - c
    g = np.exp(-0.5 * (d / s) ** 2) / (s * math.sqrt(2 * math.pi))
    tail = np.exp(d / b + s * s / (2 * b * b)) * erfc(d / (math.sqrt(2) * s) + s / (math.sqrt(2) * b)) / (2 * b)
    return (1 - t) * g + t * tail + step * erfc(d / (math.sqrt(2) * s)) / 2


def series(kind, n=24, seed=1, area=60000.0, background=(40.0, -10.0), t=0.15, b=0.06, step=0.02, noise=True):
    """As test_fit_elements.series, the line drawn with ``kind``'s shape (the same shape in every element)."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    tt = t if kind == 'tail' else 0.0
    st = step if kind in ('tail', 'gstep') else 0.0
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    for k in range(n):
        a = area * (0.3 + k / n)
        ys, vs, tr = 0.0, 0.0, 0.0
        for e, (sh, dc, w) in enumerate(zip(SHARES, SHIFTS, WIDTHS)):
            mu = sh * a * DX * hypermet(X, CENTRE + dc, w, tt, b, st) + sh * (background[0] + background[1] * u)
            c = rng.poisson(mu).astype(float) if noise else mu
            y, s = c / MONITOR, np.sqrt(np.maximum(c, 1.0)) / MONITOR
            spectra[e].append(np.column_stack([X, y, s]))
            tr += sh * a * DX / MONITOR
            ys, vs = ys + y, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
        truth.append(tr)
    return spectra, total, np.array(truth)


OPT = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1, x_range=(4.5, 5.5),
                       centres=(CENTRE,))


def fit(kind_drawn, shape, **kw):
    sp, tot, truth = series(kind_drawn, **{k: kw.pop(k) for k in list(kw)
                                           if k in ('n', 'seed', 'area', 't', 'b', 'step', 'noise')})
    return fit_elements(sp, tot, ElementsOptions(line_options=OPT, shape=shape, strip_escapes=False, **kw)), truth


def pulls(res, truth):
    a = np.array([r.peaks[0].area for r in res.total])
    e = np.array([r.peaks[0].area_err for r in res.total])
    return (a - truth) / e, a / truth - 1


# ---- the line itself
def test_tail_matches_the_textbook_formula():
    x = np.linspace(4.5, 5.5, 401)
    for w, t, b, step in [(0.16, 0.15, 0.06, 0.02), (0.08, 0.5, 0.02, 0.0), (0.3, 0.05, 0.3, 0.1)]:
        area = 1.0
        h = area * (1 - t) / (w * elements._GAREA)
        got = elements._line(x, h, 5.0, w, 'tail', dict(tail=t, tail_kev=b, step=step))
        want = hypermet(x, 5.0, w, t, b, step)
        assert np.allclose(got, want, rtol=1e-10, atol=1e-12)


def test_tail_never_overflows():
    x = np.linspace(3.0, 9.0, 2001)                   # far above the line, a short tail on a narrow core
    y = elements._line(x, 1.0, 5.0, 0.03, 'tail', dict(tail=0.8, tail_kev=0.005, step=0.2))
    assert np.all(np.isfinite(y)) and np.all(y >= 0)


def test_the_area_holds_the_core_and_tail_not_the_step():
    x = np.linspace(2.0, 8.0, 60001)
    for kind, sp in [('gstep', dict(step=0.1)), ('tail', dict(tail=0.3, tail_kev=0.08, step=0.1))]:
        m = elements._Model(x, x, 'held', B=(0.0, 0.0), held=0.0, shape=kind, sp=sp)
        th = np.array([2.0, 5.0, 0.15])
        area = m.area(th)[0]
        no_step = elements._line(x, 2.0, 5.0, 0.15, kind, dict(sp, step=0.0))
        trapezoid = getattr(np, 'trapezoid', None) or np.trapz
        assert abs(trapezoid(no_step, x) - area) < 1e-5 * area
        assert np.all(m.mu(th) - no_step >= -1e-12)         # the step only adds, below the line


# ---- the fits on series with a known truth
def test_tail_shape_reads_the_truth_where_the_gaussian_reads_low():
    res, truth = fit('tail', 'tail', n=24)
    p, rel = pulls(res, truth)
    assert abs(p.mean()) < 3 / math.sqrt(len(p)) + 0.3
    assert 0.5 < p.std() < 1.6
    sp = res.line_shape['total']
    assert abs(sp['tail'] - 0.15) < 0.04 and abs(sp['tail_kev'] / 0.06 - 1) < 0.3 and abs(sp['step'] - 0.02) < 0.01
    g, truth_g = fit('tail', 'gauss', n=24)
    pg, relg = pulls(g, truth_g)
    assert pg.mean() < -1.5            # the Gaussian leaves part of the tail out (s46 by rate: -0.67, -0.24, -0.01 %)
    assert abs(np.median(rel)) < abs(np.median(relg)) / 3


def test_gstep_shape_reads_the_truth():
    res, truth = fit('gstep', 'gstep', n=24)
    p, rel = pulls(res, truth)
    assert abs(p.mean()) < 3 / math.sqrt(len(p)) + 0.3
    assert 0.5 < p.std() < 1.6
    assert abs(res.line_shape['total']['step'] - 0.02) < 0.015     # the step's scatter over seeds is about 0.004


def test_a_large_step_is_read_not_clipped():
    # the step's bound is 1 (card s48's table); a step of 0.4, drawn, is read there and not held at a lower bound
    res, truth = fit('gstep', 'gstep', n=12, step=0.4)
    assert abs(res.line_shape['total']['step'] - 0.4) < 0.05 and 'bound' not in res.notes


def test_each_element_reads_its_share():
    res, truth = fit('tail', 'tail', n=12)
    for e, sh in enumerate(SHARES):
        a = np.array([r.peaks[0].area for r in res.each[e]])
        er = np.array([r.peaks[0].area_err for r in res.each[e]])
        z = (a - sh * truth) / er
        assert abs(np.median(z)) < 1.5
    comb = np.array([c['area'] for c in res.combined])
    tot = np.array([r.peaks[0].area for r in res.total])
    err = np.array([c['area_err'] for c in res.combined])
    assert np.median(np.abs(comb - tot) / err) < 1.0


def test_the_shaped_result_draws_the_line():
    res, truth = fit('tail', 'tail', n=4, noise=False, area=3e5)
    sp, tot, _ = series('tail', n=4, noise=False, area=3e5)
    for k, r in enumerate(res.total):
        assert isinstance(r, elements.ShapedFitResult)
        x = tot[k][:, 0]
        want = tot[k][:, 1]
        assert np.max(np.abs(r.model(x) - want)) < 2e-3 * want.max()


def test_shape_free_stays_in_its_bounds():
    res, truth = fit('tail', 'tail', n=8, shape_free=True)
    for r in res.total + [r for e in res.each for r in e]:
        ls = r.line_shape
        for nm in elements._SHAPE_PARS['tail']:        # the tail shape's three (eta is a pseudo-Voigt core's)
            lo, hi = elements._SHAPE_BOUNDS[nm]
            assert lo - 1e-9 <= ls[nm] <= hi + 1e-9
    assert res.line_shape['free'] and 'free at each point' in res.combined[0]['method']


def test_a_free_tail_at_zero_keeps_its_derivative():
    # a free tail that runs to 0 ends at 1e-13 or so; its central difference then reaches t < 0, where the line must
    # still carry the tail term (it is linear in t), or the column halves and the area errors blow up (review of #54)
    x = X
    u = (x - x.mean()) / (x.max() - x.mean())
    m = elements._Model(x, u, 'own', shape='tail', free=('tail', 'tail_kev', 'step'))
    cols = [m.jac([1.0, CENTRE, 0.16, 0.1, 0.0, t, 0.06, 0.02])[:, 5] for t in (1e-13, 0.0, 1e-6)]
    assert np.allclose(cols[0], cols[2], rtol=1e-4, atol=1e-9 * np.abs(cols[2]).max())
    assert np.allclose(cols[1], cols[2], rtol=1e-4, atol=1e-9 * np.abs(cols[2]).max())


def test_held_background_works_with_a_shape():
    res, truth = fit('gstep', 'gstep', n=8, background='held')
    assert all(c['bg_err'] > 0 for c in res.combined)
    p, rel = pulls(res, truth)
    assert np.all(np.isfinite(p))


def test_the_default_is_todays_fit():
    res, truth = fit('gauss', 'gauss', n=4)
    assert all(type(r) is peaks.FitResult for r in res.total)
    assert res.line_shape['kind'] == 'gauss' and 'line:' not in res.combined[0]['method']


# main's numbers before the shapes (xrf-fitbench 94833cf), the default Gaussian path: each point's combined area, its
# error and the sum's area, as float.hex. Equal bit for bit on the machine that made them (Windows, scipy 1.18.1, one
# BLAS thread), where the test holds them to 1e-9. Elsewhere the optimiser's path differs in the last digits. Measured:
# CI on Linux, the sum's area by 4.4e-9; OpenBLAS's other kernels on the bench's machine (OPENBLAS_CORETYPE
# Sandybridge, Nehalem, Prescott), the areas by at most 2.8e-9 and the errors by at most 5.3e-8 (the held
# background's). The bugs this test is for move them by as much (the Gaussian path routed through the shaped code:
# 1.6e-8; the sum's dead-time weight by the mean: 6.5e-9), so they are caught on the bench's machine, where every
# change is tested before it is pushed. Elsewhere the test holds each number to ten times its largest measured gap:
# the areas to 5e-8, the errors to 5e-7.
GOLDEN_HERE = sys.platform == 'win32' and scipy.__version__ == '1.18.1'
GOLDEN_RTOL = 1e-9 if GOLDEN_HERE else 5e-8
GOLDEN_RTOL_ERR = 1e-9 if GOLDEN_HERE else 5e-7
MAIN_94833CF = {
    'own': (
        ['0x1.d6248563afa4fp-11', '0x1.873a3b7dd93a6p-10', '0x1.138d263c8dd3ap-9',
         '0x1.607d58261b1e7p-9', '0x1.ae36e3cea6454p-9'],
        ['0x1.6923daf8cc076p-17', '0x1.beb53672a0a9fp-17', '0x1.031e6b07f5b31p-16',
         '0x1.220e7d4e94accp-16', '0x1.3d5e534b83445p-16'],
        ['0x1.d572fc305b070p-11', '0x1.87406c10aededp-10', '0x1.1381a90ca87c5p-9',
         '0x1.605bacba80ec2p-9', '0x1.ae126a147b1fdp-9'],
    ),
    'scale': (
        ['0x1.d61ca8e423c63p-11', '0x1.874617e0d2bbcp-10', '0x1.138910a43dd3cp-9',
         '0x1.607e5c1d606cap-9', '0x1.ae349a00e2c1bp-9'],
        ['0x1.69237a7b985bfp-17', '0x1.beb599c43c064p-17', '0x1.031eb11caabe7p-16',
         '0x1.220d5557b103fp-16', '0x1.3d5f317fab750p-16'],
        ['0x1.d572fc305b070p-11', '0x1.87406c10aededp-10', '0x1.1381a90ca87c5p-9',
         '0x1.605bacba80ec2p-9', '0x1.ae126a147b1fdp-9'],
    ),
    'held': (
        ['0x1.d5ea87d18f7b4p-11', '0x1.87475d54e9fc3p-10', '0x1.1386764bea396p-9',
         '0x1.606e87b6d8da6p-9', '0x1.ae28f438dd898p-9'],
        ['0x1.694d151db7ca5p-17', '0x1.beffd2f7c7886p-17', '0x1.033dbe8e1ac78p-16',
         '0x1.2221b88ae1425p-16', '0x1.3d523443cf7b9p-16'],
        ['0x1.d572fc305b070p-11', '0x1.87406c10aededp-10', '0x1.1381a90ca87c5p-9',
         '0x1.605bacba80ec2p-9', '0x1.ae126a147b1fdp-9'],
    ),
    'nopull': (
        ['0x1.d6245b20d2560p-11', '0x1.873589b634182p-10', '0x1.138c1985c66c1p-9',
         '0x1.607d03adc7a5bp-9', '0x1.ae36b0330b44cp-9'],
        ['0x1.6a13773934f03p-17', '0x1.bf112236450e1p-17', '0x1.033634a914768p-16',
         '0x1.221ed61b628bap-16', '0x1.3d68d2c0a9425p-16'],
        ['0x1.d570da72dd2a6p-11', '0x1.873face52a234p-10', '0x1.13818ad2e08b4p-9',
         '0x1.605be8138c460p-9', '0x1.ae1273b8e746dp-9'],
    ),
    'dt': (
        ['0x1.d624bc309380ep-11', '0x1.873ab395ec84dp-10', '0x1.138d5fdee76f8p-9',
         '0x1.607d95ba729fcp-9', '0x1.ae3705e14a56ap-9'],
        ['0x1.73cd7f4272cd7p-17', '0x1.ce05a2d26b5a6p-17', '0x1.0d47148f7dfd5p-16',
         '0x1.2ee3f2dea6ef1p-16', '0x1.4cdf140a7f004p-16'],
        ['0x1.d5731cb9d362fp-11', '0x1.8740794d377dfp-10', '0x1.1381ab6a074fcp-9',
         '0x1.605ba759baf0dp-9', '0x1.ae1269179f925p-9'],
    ),
}


def test_the_default_path_keeps_mains_numbers():
    sp, tot, _ = series('gauss', n=5, seed=11, area=30000.0)
    dt = np.array([[1.0 + 0.02 * e + 0.01 * k for k in range(5)] for e in range(len(sp))])
    sets = {'own': dict(), 'scale': dict(background='scale'), 'held': dict(background='held'),
            'nopull': dict(prior_kev=None), 'dt': dict(dt_factors=dt)}
    how = ("%s: the default path's numbers moved from main's. They were made on Windows with scipy 1.18.1; if only a "
           "numpy or scipy upgrade moved them, remake them by running this series on a worktree of origin/main "
           "(each value's float.hex) and replace MAIN_94833CF; if the code moved them, the default path is broken")
    for name, kw in sets.items():
        r = fit_elements(sp, tot, ElementsOptions(line_options=OPT, strip_escapes=False, **kw))
        a, e, t = (np.array([float.fromhex(v) for v in col]) for col in MAIN_94833CF[name])
        np.testing.assert_allclose([c['area'] for c in r.combined], a, rtol=GOLDEN_RTOL, err_msg=how % name)
        np.testing.assert_allclose([c['area_err'] for c in r.combined], e, rtol=GOLDEN_RTOL_ERR, err_msg=how % name)
        np.testing.assert_allclose([q.peaks[0].area for q in r.total], t, rtol=GOLDEN_RTOL, err_msg=how % name)


# ---- the reviews' tests (the fix round): the errors' derivatives, the shared backgrounds, the edge cases

# the Jacobian and the area's gradient against finite differences, every background, shapes held and free
@pytest.mark.parametrize('kind', ['own', 'scale', 'held'])
@pytest.mark.parametrize('shape,free', [('gstep', ()), ('tail', ()), ('gstep', ('step',)),
                                        ('tail', ('tail', 'tail_kev', 'step'))])
def test_jacobian_and_area_gradient_match_finite_differences(kind, shape, free):
    x = np.linspace(4.5, 5.5, 101)
    u = (x - 5.0) / 0.5
    sp = dict(tail=0.2, tail_kev=0.06, step=0.03)
    m = elements._Model(x, u, kind, B=np.array([30.0, -5.0]), held=0.4, shape=shape, sp=sp, free=free)
    th = [500.0, 5.003, 0.16] + {'own': [12.0, -3.0], 'scale': [0.7], 'held': []}[kind] + [sp[nm] for nm in free]
    th = np.array(th)
    J, A = m.jac(th), m.area(th)[1]
    for i in range(len(th)):
        h = 1e-5 * max(abs(th[i]), 1e-2)
        qp, qm = th.copy(), th.copy()
        qp[i] += h
        qm[i] -= h
        np.testing.assert_allclose(J[:, i], (m.mu(qp) - m.mu(qm)) / (2 * h), rtol=1e-5, atol=1e-6 * np.abs(J).max())
        assert A[i] == pytest.approx((m.area(qp)[0] - m.area(qm)[0]) / (2 * h), rel=1e-6, abs=1e-9)


# shape_free frees, held holds: each fit carries the shape it was fitted with
def test_shape_free_frees_and_held_holds():
    held, _ = fit('tail', 'tail', n=6)
    for k in range(6):
        assert held.total[k].line_shape == dict(held.line_shape['total'], kind='tail')
        for e in range(7):
            assert held.each[e][k].line_shape == dict(held.line_shape['elements'][e], kind='tail')
    free, _ = fit('tail', 'tail', n=6, shape_free=True)
    tails = [r.line_shape['tail'] for r in free.total]
    assert np.ptp(tails) > 1e-3 and tails[0] != free.line_shape['total']['tail']


# the shared backgrounds read the truth with a shape (not only "finite")
@pytest.mark.parametrize('background', ['scale', 'held'])
@pytest.mark.parametrize('shape', ['gstep', 'tail'])
def test_shared_backgrounds_read_the_truth_with_a_shape(background, shape):
    res, truth = fit(shape, shape, n=8, background=background)
    comb = np.array([c['area'] for c in res.combined])
    err = np.array([c['area_err'] for c in res.combined])
    assert np.all(np.abs(comb - truth) < 4 * err)
    for e, sh in enumerate(SHARES):
        a = np.array([r.peaks[0].area for r in res.each[e]])
        assert abs(np.median(a / (sh * truth)) - 1) < 0.03


# _summed: a point on other energies is moved onto the first present point's channels, its counts kept
def test_summed_moves_a_point_on_other_energies_keeping_its_counts():
    x = np.linspace(4.5, 5.5, 101)                      # 10 eV channels
    ramp = 1.0 + np.arange(101.0)
    xs, tot = elements._summed([None, (x, np.zeros_like(x)), (x + 0.004, ramp)], 4.5, 5.5)
    assert np.array_equal(xs, x)
    # channel i takes 0.6 of the shifted point's channel i and 0.4 of its channel i - 1
    np.testing.assert_allclose(tot[1:], 0.6 * ramp[1:] + 0.4 * ramp[:-1], rtol=1e-9)
    assert tot.sum() == pytest.approx(ramp.sum() - 0.4 * ramp[-1], rel=1e-9)   # only what lies past x's last edge
    assert elements._summed([None, None], 4.5, 5.5) is None


# an element absent at every point keeps the sum's shape and is left out
def test_an_element_absent_everywhere_takes_the_sums_shape():
    sp, tot, truth = series('tail', n=4)
    sp[2] = [None] * 4
    res = fit_elements(sp, tot, ElementsOptions(line_options=OPT, shape='tail', strip_escapes=False))
    assert res.line_shape['elements'][2] == res.line_shape['total']
    assert all(r is None for r in res.each[2]) and all(c['n_elements'] == 6 for c in res.combined)


# a tail beyond its 0.8 bound: held at the bound, said so, still a number
def test_a_tail_past_its_bound_is_held_there_and_said():
    res, truth = fit('tail', 'tail', n=6, t=0.9)
    assert res.line_shape['total']['tail'] == pytest.approx(0.8, abs=1e-6)
    assert 'the sum: the shape on the sum: at its bound: tail' in res.notes
    p, rel = pulls(res, truth)
    assert np.all(np.isfinite(p)) and np.all(np.abs(rel) < 0.02)


# no line at all with the tail shape: never refuses
def test_no_line_with_the_tail_shape_still_gives_a_number():
    res, truth = fit('tail', 'tail', n=6, area=0.0)
    for r in res.total + [r for e in res.each for r in e]:
        p = r.peaks[0]
        assert r.ok and np.isfinite(p.area) and p.area_err > 0 and abs(p.area / p.area_err) < 5


# the combined error is the elements' errors added (own background: no background term)
def test_the_combined_error_adds_the_elements_shaped_errors():
    res, _ = fit('tail', 'tail', n=3)
    for k, c in enumerate(res.combined):
        each = [res.each[e][k].peaks[0].area_err for e in range(7)]
        assert c['area_err'] == pytest.approx(float(np.sqrt(np.sum(np.square(each)))), rel=1e-12)


# the held background's error refits the same shaped model (no larger than the statistical error here)
def test_the_held_background_error_refits_the_shape():
    res, _ = fit('gstep', 'gstep', n=4, background='held')
    for k, c in enumerate(res.combined):
        assert 0 < c['bg_err'] < 0.6 * c['area_err']

def test_the_shape_fit_keeps_its_best_start(monkeypatch):
    # every start but the last returns its starting values unfitted (finite, "converged"): the shape kept must be
    # the last start's fit, the one real fit, whatever the starts' order
    sp, tot, _ = series('tail', n=4)
    x = tot[0][:, 0]
    n = np.sum([d[:, 1] for d in tot], axis=0) * MONITOR
    args = (x, n, (4.5, 5.5), 'tail', 5.0, 0.16, (0.03, 0.5))
    real = elements._poisson_map
    starts = dict(elements._SHAPE_STARTS)
    monkeypatch.setattr(elements, '_SHAPE_STARTS', {k: (v[-1],) for k, v in starts.items()})
    want, _ = elements._fit_shape(*args)                 # the last start alone, fitted
    monkeypatch.setattr(elements, '_SHAPE_STARTS', starts)
    n_starts = int(np.prod([len(starts[k]) for k in elements._SHAPE_PARS['tail']]))
    calls = []

    def unfitted(m, nn, th0, lo, hi, prior):
        calls.append(1)
        out = list(real(m, nn, th0, lo, hi, prior))
        if len(calls) < n_starts:
            out[0] = np.asarray(th0, float)
        return tuple(out)

    monkeypatch.setattr(elements, '_poisson_map', unfitted)
    got, _ = elements._fit_shape(*args)
    assert len(calls) == n_starts and got == want


def test_an_unknown_shape_is_refused():
    with pytest.raises(ValueError, match='shape'):
        ElementsOptions(shape='voigt').check()
