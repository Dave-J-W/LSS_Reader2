"""lss_core/fitcore/scatter.py: the closed-form Jacobian columns of the scatter peak's shape fits (#641, the task that
gives ``_Scatter.fit`` its Jacobian in closed form where the model is linear or exponential in a parameter, about
twice fewer model evaluations). Each column of ``_Scatter.dmu`` is checked against central finite differences of the
model at random points inside the bounds; a fraction at 0, a line at amplitude 0 and the flat background at 0 against
forward differences, the side the bounds allow; and the residuals' Jacobian against scipy's own '2-point' one."""
import numpy as np
import pytest

from lss_core.fitcore import scatter as S
from test_scatter import EDGE, drawn

FRACTIONS = ('tail', 'shelf', 'escape', 'core')
EPS = float(np.finfo(float).eps)


def _model(seed=0, beam=None):
    beam = EDGE - 0.1 if beam is None else beam
    x, y, _, _ = drawn(beam, line=False, seed=seed)
    return S._Scatter(x, y, beam)


def _point(sm, rng, zero=()):
    """A random point well inside the bounds (each parameter 10 % to 90 % of its range; the sizes near the start,
    the slopes and widths within the physical range), with the parameters ``zero`` at their lower bound of 0."""
    p, lo, hi = sm.start()
    q = p.copy()
    for i, name in enumerate(sm.names):
        if name in ('logA', 'bg0', 'bg1') or name.startswith('line_'):
            continue
        q[i] = lo[i] + (hi[i] - lo[i]) * rng.uniform(0.1, 0.9)
    q[sm.names.index('tail')] = rng.uniform(0.0, 0.1)
    q[sm.names.index('escape')] = rng.uniform(0.0, 5.0)
    q[sm.names.index('rtail')] = rng.uniform(0.01, 0.1)
    for name in sm.names:
        if name.startswith('line_'):
            q[sm.names.index(name)] = rng.uniform(1.0, 300.0)
    for name in zero:
        q[sm.names.index(name)] = 0.0
    return q


def _total(sm, q):
    tot = np.zeros(len(sm.x))
    for d in sm.parts(q).values():
        for v in d.values():
            tot += v
    return tot


def _check(sm, q, one_sided=(), skip=()):
    tot, cols = sm.dmu(q)
    np.testing.assert_allclose(tot, _total(sm, q), rtol=1e-9, atol=1e-9 * tot.max())
    assert set(cols) == {n for n in sm.names if n not in S.JAC_BY_STEPS}
    for name, col in cols.items():
        if name in skip or name in sm.fix:          # a held parameter (bg1 at 0) does not move the model
            continue
        i = sm.names.index(name)
        h = 1e-6 * max(1.0, abs(q[i]))
        up = q.copy()
        up[i] += h
        if name in one_sided:
            fd = (_total(sm, up) - tot) / h
        else:
            dn = q.copy()
            dn[i] -= h
            fd = (_total(sm, up) - _total(sm, dn)) / (2 * h)
        scale = max(np.abs(fd).max(), np.abs(col).max(), 1e-12)
        noise = 50 * EPS * np.abs(tot).max() / h            # the finite difference's own rounding
        np.testing.assert_allclose(col, fd, rtol=0, atol=2e-5 * scale + noise, err_msg=name)


def test_each_closed_form_column_matches_finite_differences_inside_the_bounds():
    rng = np.random.default_rng(641)
    for beam in (EDGE - 0.1, EDGE + 0.3):
        sm = _model(beam=beam)
        assert len(sm.lines) > 0                       # the line columns are checked too
        for _ in range(4):
            _check(sm, _point(sm, rng))


@pytest.mark.parametrize('name', FRACTIONS)
def test_a_fraction_at_zero_takes_its_column_from_above(name):
    rng = np.random.default_rng(6410)
    sm = _model()
    _check(sm, _point(sm, rng, zero=(name,)), one_sided=(name,))


def test_a_line_at_zero_and_the_background_at_zero_take_theirs_from_above():
    rng = np.random.default_rng(6411)
    sm = _model()
    lines = tuple(n for n in sm.names if n.startswith('line_'))
    q = _point(sm, rng, zero=lines + ('bg0',))
    _check(sm, q, one_sided=lines + ('bg0',), skip=('bg1',))     # bg1 (held at 0) has a kink there


def test_the_peak_share_clipped_at_zero_has_no_slope_in_the_fractions():
    sm = _model()
    q = _point(sm, np.random.default_rng(6412))
    q[sm.names.index('tail')] = 0.9                   # beyond its bound of 0.3, so that the share is clipped
    q[sm.names.index('shelf')] = 0.2
    _check(sm, q)


def test_the_residuals_jacobian_matches_scipy_s_two_point_one():
    from scipy.optimize._numdiff import approx_derivative
    sm = _model()
    p, lo, hi = sm.start()
    q = _point(sm, np.random.default_rng(6413))
    free = [i for i, k in enumerate(sm.names) if k not in sm.fix]
    pf = q.copy()

    def r(xv):
        z = pf.copy()
        z[free] = xv
        return sm.resid(z)
    xv = q[free]
    ours = sm._jacobian(xv, pf, free, lo[free], hi[free], {})
    theirs = approx_derivative(r, xv, method='2-point', bounds=(lo[free], hi[free]))
    r0 = r(xv)
    for j, i in enumerate(free):
        scale = max(np.abs(theirs[:, j]).max(), 1e-12)
        if sm.names[i] in S.JAC_BY_STEPS:                  # the same steps, so the same numbers
            atol = 1e-12 * scale
        else:                                             # scipy's step: its truncation and its rounding
            atol = 1e-4 * scale + 50 * EPS * np.abs(r0).max() / (S._STEP * max(1.0, abs(xv[j])))
        np.testing.assert_allclose(ours[:, j], theirs[:, j], rtol=0, atol=atol, err_msg=sm.names[i])


def test_the_residuals_derivative_near_and_at_zero_counts():
    y = np.array([0.0, 0.0, 5.0, 5.0, 5.0, 1e4, 1e4])
    mu = np.array([1e-12, 0.3, 5.0, 5.0 * (1 + 2e-4), 7.0, 1e4 * (1 - 5e-4), 9e3])
    h = 1e-5 * mu
    fd = (S._devres(y, mu + h) - S._devres(y, mu - h)) / (2 * h)
    d = S._ddevres(y, mu)
    assert d[0] == 0.0                                 # the floor at 1e-9 holds there
    np.testing.assert_allclose(d[1:], fd[1:], rtol=1e-4)
