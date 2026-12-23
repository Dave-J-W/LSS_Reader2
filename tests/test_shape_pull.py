"""A soft pull on the shape parameters freed at each point (lss_core.fitcore.elements, ElementsOptions.shape_pull;
LSS_Reader2 #773: card s90 found a freed tail length robust where the line is strong but wandering at the weakest
points; card s92: pulled toward each series' own law in rate, ``shape_pull_target='law'``). Synthetic:
test_scatter.py's edge scan, three elements, the scatter not held.

Where the solver stops depends on the CPU's rounding (CI leaves its BLAS kernel unpinned, #482), so every check on a
fitted number has a tolerance from what bounds that stop (``_stop_tol``, ``_on_target``, ``_same_area``):

- an optimum inside the bounds and determined by the data: scipy's trf stops when the last step lowered the cost
  F = sum(r^2) / 2 by less than ftol F (ftol 1e-8, the default ``elements._poisson_map`` keeps); the cost left above
  the minimum is then of that size, so a number of standard error s stops within about s sqrt(2 ftol F) of it;
- a parameter pushed against its bound, or not determined at all (the tail length where there is no line): no
  termination test bounds the distance left. trf's steps toward an active bound shrink with the square root of the
  distance left (Coleman-Li scaling), and in a flat valley every point passes, so ftol and xtol fire wherever the
  steps get small. There the tolerance is what the result needs: an area to a tenth of its own error (that adds at
  most 0.5 % to the error in quadrature), a length to 1 eV on the bound's inner side and never past the bound."""
import dataclasses
import math

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from test_fit_point import NO_SCATTER, _options
from test_scatter import EDGE, edge_scan


@pytest.fixture(scope='module')
def scan():
    spectra, total, beams, _, shapes = edge_scan()
    return spectra, total, beams, shapes


def _fit(scan, **kw):
    spectra, total, beams, shapes = scan
    return E.fit_elements(spectra, total, _options(beams, shapes, **dict(NO_SCATTER, shape='tail', **kw)))


FTOL = 1e-8                    # scipy.optimize.least_squares' default, which elements._poisson_map keeps


def _cost(fit, e, k):
    """The fit's cost F = sum(r^2) / 2 at point k of the sum (``e`` None) or element ``e``, from its Pearson chi2
    (chi2/dof times dof; the deviance trf minimises is close to it)."""
    r, d = (fit.total[k], fit.dof['total'][k]) if e is None else (fit.each[e][k], fit.dof['each'][e][k])
    return 0.5 * r.chi2_dof * d


def _costs(fit, e):
    """``_cost`` at every point (NaN where the element is absent)."""
    return [np.nan if (fit.total[k] if e is None else fit.each[e][k]) is None else _cost(fit, e, k)
            for k in range(len(fit.total))]


def _stop_tol(fits, e, k):
    """Where two or more fits of point k may stop apart, with their optimum inside the bounds and determined: each
    within s sqrt(2 ftol F) of it (module docs), s its area's error; times 10, since ftol bounds the last step's
    reduction, the cost left after it can be about as much again, and the Pearson chi2 stands in for the deviance."""
    out = 0.0
    for fit in fits:
        r = fit.total[k] if e is None else fit.each[e][k]
        out += r.peaks[0].area_err * math.sqrt(2 * FTOL * _cost(fit, e, k))
    return 10 * out


def _same_area(a, b):
    """Two fits of one point whose stop no termination test bounds (a length on its bound or not determined): the
    same area to a tenth of its error (module docs)."""
    tol = 0.1 * max(a.peaks[0].area_err, b.peaks[0].area_err)
    assert abs(a.peaks[0].area - b.peaks[0].area) <= tol, (a.peaks[0].area, b.peaks[0].area, tol)


def test_no_pull_is_the_fit_as_before(scan):
    a = _fit(scan, shape_free=('tail_kev',))
    b = _fit(scan, shape_free=('tail_kev',), shape_pull=None)
    assert [c['area'] for c in a.combined] == [c['area'] for c in b.combined]
    assert a.method == b.method and 'pulled toward' not in a.method


def test_a_tight_pull_holds_the_freed_length_and_a_loose_one_frees_it(scan):
    held = _fit(scan)
    free = _fit(scan, shape_free=('tail_kev',))
    tight = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 1e-7})
    loose = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 1e3})
    # the tight pull keeps each point's length at the held one (the sum's series value, each element's own)
    _on_target(_lengths(tight.total), np.full(len(tight.total), held.line_shape['total']['tail_kev']), 1e-7,
               _costs(tight, None))
    for e in range(len(tight.each)):
        _on_target(_lengths(tight.each[e]), np.full(len(tight.each[e]), held.line_shape['elements'][e]['tail_kev']),
                   1e-7, _costs(tight, e))
    # the length held either way, so the areas agree: to where the fits stop where the held length is inside its
    # bounds (the optimum is determined, also where there is no line), to a tenth of the error where the tight pull
    # pushes it against a bound (here the sum's and one element's held lengths sit on the lower bound)
    lo, hi = E._SHAPE_BOUNDS['tail_kev']
    inside = 0
    for e in [None] + list(range(len(tight.each))):
        v = held.line_shape['total']['tail_kev'] if e is None else held.line_shape['elements'][e]['tail_kev']
        bounded = abs(v - lo) < 1e-12 or abs(v - hi) < 1e-12
        inside += not bounded
        for k in range(len(tight.total)):
            a, b = (tight.total[k], held.total[k]) if e is None else (tight.each[e][k], held.each[e][k])
            if bounded:
                _same_area(a, b)
            else:
                assert abs(a.peaks[0].area - b.peaks[0].area) <= _stop_tol((tight, held), e, k), (e, k)
    assert inside, 'every held length is on a bound: the check by where the fits stop never runs'
    # the loose pull is the free fit, point by point. Freed, the length runs to a bound at some points and is not
    # determined below the edge (no line), so no termination test bounds where either fit stops: a tenth of the error
    lines = 0
    for lo_s, fr_s in [(loose.total, free.total)] + list(zip(loose.each, free.each)):
        for a, b in zip(lo_s, fr_s):
            _same_area(a, b)
        b = np.array([r.peaks[0].area for r in fr_s])
        lines += int((np.abs(b) > 0.2 * np.max(np.abs(b))).sum())
    assert lines, 'no point has a line: the check never meets one'
    assert 'pulled toward the held values: tail length 0 eV' in tight.method
    # freed (free, tight, loose), the length is a fitted parameter at every point of the sum and each element, one more
    # than held, so the checks above compare a freed fit with a held one. On this scan the freed length leaves the
    # held one only where the solver wanders (where it starts on a bound or is not determined, card s90: to the 0.5 keV
    # bound on one CPU, nowhere on CI's; where the held length is inside its bounds, freeing it moves it under 0.1 eV),
    # so no check that is the same on every CPU can show the length check catching a pull that does not hold; the
    # parameter count, the same on every CPU, is that check's premise instead
    for fit in (free, tight, loose):
        assert [f - h for f, h in zip(fit.fitted['total'], held.fitted['total'])] == [1] * len(held.total)
        for fe, he in zip(fit.fitted['each'], held.fitted['each']):
            assert all(f - h == 1 for f, h in zip(fe, he) if f is not None and h is not None)


def test_the_pull_keeps_a_weak_points_length_near_the_held_value(scan):
    """Card s90's wandering: freed, the length at a point with no line (below the edge) is not determined, and goes
    where the solver stops (to its upper bound on one CPU; on CI's it stays at its start, the held value). Pulled
    softly (2 eV here), the pull alone sets it: on the held value, whatever the freed fit does."""
    beams = scan[2]
    held = _fit(scan)
    pulled = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 0.002})
    target = held.line_shape['total']['tail_kev']
    below = [k for k, b in enumerate(beams) if b < EDGE]
    assert below
    _on_target(np.array([pulled.total[k].line_shape['tail_kev'] for k in below]), np.full(len(below), target), 0.002,
               [_cost(pulled, None, k) for k in below])


def _rates(scan):
    n_pt = len(scan[1])
    return np.outer([1.0, 1.2, 0.8], np.linspace(1e5, 6e5, n_pt))     # made up, rising along the scan


def _on_target(got, want, width, costs):
    """A pull of width ``width`` (keV) holds each length on its target (``costs``: each point's F). Inside the bounds,
    to 1e-6 keV plus 10 width sqrt(2 ftol F): the CPU moves the stop by at most width sqrt(2 ftol F) (module docs;
    the pull's width bounds the length's error from above; 10 as in ``_stop_tol``), and 1e-6 keV holds the pull's
    balance with the data, the same on every CPU (4e-8 keV at most here). On a bound, to 1e-3 keV on its inner side
    and never past it: no termination test bounds the distance left there (module docs; CI's CPUs stopped 0.027 eV
    and 0.12 eV short)."""
    lo, hi = E._SHAPE_BOUNDS['tail_kev']
    on_lo, on_hi = np.abs(want - lo) < 1e-12, np.abs(want - hi) < 1e-12
    tol = np.where(on_lo | on_hi, 1e-3, 1e-6 + 10 * width * np.sqrt(2 * FTOL * np.asarray(costs, float)))
    assert np.all(np.abs(got - want) <= tol), (got, want)
    assert np.all(got[on_lo] >= lo) and np.all(got[on_hi] <= hi), (got, want)      # never past the bound


def _lengths(rs):
    return np.array([np.nan if r is None else r.line_shape['tail_kev'] for r in rs])


def test_two_passes_says_whether_every_point_is_fitted_twice(scan, monkeypatch):
    """``elements.two_passes`` (#810: the guard refits in each pass, ``presets.slow_warning``) is whether
    ``fit_elements`` fits the points twice: the law's first pass, then the pulled one. Only the law target with a
    freed length and a pull on it does; the law target with no pull, a pull toward the held value, and no pull at
    all fit them once."""
    passes = []
    real = E._points

    def counted(*a, **kw):
        passes.append(1)
        return real(*a, **kw)

    monkeypatch.setattr(E, '_points', counted)
    spectra, total, beams, shapes = scan
    cases = ((True, dict(shape_free=('tail_kev',), shape_pull={'tail_kev': 0.01}, shape_pull_target='law')),
             (False, dict(shape_free=('tail_kev',), shape_pull_target='law')),
             (False, dict(shape_free=('tail_kev',), shape_pull={'tail_kev': 0.01})),
             (False, dict(shape_free=('tail_kev',))))
    for twice, kw in cases:
        o = _options(beams, shapes, **dict(NO_SCATTER, shape='tail', **kw))
        assert E.two_passes(o) is twice, kw
        passes.clear()
        E.fit_elements(spectra, total, o)
        assert len(passes) == (2 if twice else 1), kw


def test_the_law_target_with_no_pull_is_the_free_fit(scan):
    """With nothing pulled the law's first pass is the fit: the same as the length free, to the bit."""
    free = _fit(scan, shape_free=('tail_kev',))
    law = _fit(scan, shape_free=('tail_kev',), shape_pull_target='law')
    assert [c['area'] for c in law.combined] == [c['area'] for c in free.combined]
    assert law.method == free.method
    assert law.series['pull_targets']['total']['tail_kev'].shape == (len(free.total),)


def test_a_tight_pull_holds_each_point_at_its_law_made_from_the_free_lengths(scan):
    """The law is the free fit's lengths where the sum's line stands, weighted by area and smoothed in the input rate
    (here 4 such points at 4 rates: a straight line); a tight pull holds every point on it."""
    rates = _rates(scan)
    free = _fit(scan, shape_free=('tail_kev',), rates=rates)
    law = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 1e-7}, shape_pull_target='law', rates=rates)
    tg = law.series['pull_targets']
    at = np.array([[r.peaks[0].area, r.peaks[0].area_err] for r in free.total])
    strong = at[:, 0] > 20 * at[:, 1]
    assert 2 < strong.sum() < len(strong), 'the edge scan should have points with and without the line'
    want, deg = E._law(rates.sum(0), _lengths(free.total), np.where(strong, at[:, 0], np.nan))
    assert deg == 1
    np.testing.assert_allclose(tg['total']['tail_kev'], np.clip(want, *E._SHAPE_BOUNDS['tail_kev']), rtol=1e-12)
    for e in range(len(free.each)):
        ae = np.array([r.peaks[0].area for r in free.each[e]])
        want_e, _ = E._law(rates[e], _lengths(free.each[e]), np.where(strong, ae, np.nan))
        np.testing.assert_allclose(tg['elements'][e]['tail_kev'], np.clip(want_e, *E._SHAPE_BOUNDS['tail_kev']),
                                   rtol=1e-12)
        _on_target(_lengths(law.each[e]), tg['elements'][e]['tail_kev'], 1e-7, _costs(law, e))
    _on_target(_lengths(law.total), tg['total']['tail_kev'], 1e-7, _costs(law, None))
    assert "pulled toward each one's own law in rate from a first pass: tail length 0 eV" in law.method
    assert 'over the input rate' in law.notes and 'degree 1' in law.notes


def test_without_rates_the_law_is_in_the_dead_time_factor_then_a_constant(scan):
    n_pt = len(scan[1])
    c = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 0.01}, shape_pull_target='law')
    assert 'a constant' in c.notes
    for a in [c.series['pull_targets']['total']['tail_kev']] + [t['tail_kev'] for t in
                                                                 c.series['pull_targets']['elements']]:
        assert np.ptp(a) == 0.0
    dt = np.outer([1.0, 1.1, 1.2], np.linspace(1.01, 1.3, n_pt))
    d = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 0.01}, shape_pull_target='law', dt_factors=dt)
    assert 'dead-time factor' in d.notes and np.ptp(d.series['pull_targets']['total']['tail_kev']) > 0


def test_the_law_itself():
    """A quadratic is found again; flat beyond the rates it was fitted on; the weak points (under half the median
    weight) and NaNs left out; fewer distinct rates lower the degree; nothing usable gives none."""
    x = np.linspace(1.0, 2.0, 9)
    y = 0.05 + 0.01 * x - 0.003 * x ** 2
    w = np.ones_like(x)
    got, deg = E._law(x, y, w)
    assert deg == 2
    np.testing.assert_allclose(got, y, atol=1e-12)
    xo = np.concatenate([x, [0.5, 3.0, np.nan]])
    yo = np.concatenate([y, [9.0, 9.0, 9.0]])
    wo = np.concatenate([w, [np.nan, 0.1, 1.0]])         # left out: no weight, a weak point, no rate
    got, deg = E._law(xo, yo, wo)
    assert deg == 2
    np.testing.assert_allclose(got[:9], y, atol=1e-12)
    assert got[9] == pytest.approx(y[0], abs=1e-12) and got[10] == pytest.approx(y[-1], abs=1e-12)
    assert got[11] == pytest.approx(np.average(np.concatenate([y, [9.0]]), weights=np.ones(10)))
    assert E._law(x[:4], y[:4], w[:4])[1] == 1
    assert E._law(x[:2], y[:2], w[:2])[1] == 0
    assert E._law(None, y, w)[1] == 0
    assert E._law(x, y, np.full_like(x, np.nan)) == (None, None)


@pytest.mark.parametrize('pull, why', [({'tail_kev': 0.0}, 'positive'), ({'tail_kev': float('nan')}, 'positive'),
                                       ({'width': 0.01}, 'names'), (0.01, 'dict')])
def test_a_bad_pull_is_refused(scan, pull, why):
    spectra, total, beams, shapes = scan
    with pytest.raises(ValueError, match='shape_pull'):
        E.ElementsOptions(**dict(NO_SCATTER, shape='tail', shape_pull=pull)).check()


def test_a_bad_target_is_refused(scan):
    with pytest.raises(ValueError, match='shape_pull_target'):
        E.ElementsOptions(**dict(NO_SCATTER, shape='tail', shape_pull_target='sum')).check()


class _Tailed:
    """A line on a flat background whose tail (a share ``share`` of the height, decaying over L keV above the centre)
    the counts see only where ``share`` > 0: theta = (height, centre, FWHM, L), the indices _poisson_map's pull and
    shape pull read (1 and 2 the centre and the FWHM, 3 the freed shape parameter)."""
    x = np.linspace(4.5, 5.5, 201)

    def __init__(self, share):
        self.share = share

    def mu(self, th):
        h, c, w, L = th
        s = w / 2.3548200450309493
        core = np.exp(-0.5 * ((self.x - c) / s) ** 2)
        tail = np.where(self.x >= c, np.exp(-(self.x - c) / L), 0.0)
        return 5.0 + h * (core + self.share * tail)

    def jac(self, th):
        th = np.asarray(th, float)
        cols = []
        for i in range(len(th)):
            d = np.zeros_like(th)
            d[i] = 1e-7 * max(abs(th[i]), 1e-3)
            cols.append((self.mu(th + d) - self.mu(th - d)) / (2 * d[i]))
        return np.column_stack(cols)


_LO, _HI = np.array([0.0, 4.6, 0.02, 0.005]), np.array([1e6, 5.4, 0.5, 0.5])     # L within (0.005, 0.5), the tail's


def test_a_length_its_pull_put_on_its_targets_bound_is_not_flagged():
    """#773: an element whose held tail share is 0 has no tail in its counts, so nothing measures its length; its law's
    target was the bound (the first pass's lengths went there), and with the pull its only force the solver stops
    within about 1e-5 of the span of the target, the flag's own width (module docs above). No 'at its bound' there:
    the pull, not the data, put it on the bound. The fit window's synthetic golden scan had two such elements."""
    m = _Tailed(0.0)
    n = np.random.default_rng(7).poisson(m.mu([400.0, 5.0, 0.12, 0.08])).astype(float)
    for target in (0.005, 0.5):                                   # either bound
        for start in (0.05, target):          # from inside, or from the bound (the old flag fired there: within 1e-5)
            th, _cov, _chi2, _dof, at, ok, _sh = E._poisson_map(m, n, np.array([300.0, 5.01, 0.11, start]), _LO, _HI,
                                                                None, shape_prior=[(3, target, 0.010)])
            assert ok and abs(th[3] - target) < 0.001, (target, start, th[3])   # by the bound, where its pull put it
            assert 3 not in at, (target, start, th[3], at)


def test_a_length_the_data_push_onto_a_bound_is_still_flagged():
    """The other way: a tail the counts do see, shorter than the bound allows (L 1 eV, the bound 5 eV), with a weak
    pull toward 50 eV inside the bounds: the data push the length onto its lower bound against its pull, and the flag
    says so (the golden scan's element 6 at its last point). Without any pull, the same."""
    m = _Tailed(0.5)
    n = np.random.default_rng(11).poisson(m.mu([400.0, 5.0, 0.12, 0.001])).astype(float)
    for prior in ([(3, 0.05, 1.0)], None):
        th, _cov, _chi2, _dof, at, ok, _sh = E._poisson_map(m, n, np.array([300.0, 5.01, 0.11, 0.05]), _LO, _HI,
                                                            None, shape_prior=prior)
        assert ok and th[3] - _LO[3] < 1e-5 * (_HI[3] - _LO[3]), (prior, th[3])
        assert 3 in at, (prior, th[3], at)
