"""A soft pull on the shape parameters freed at each point (lss_core.fitcore.elements, ElementsOptions.shape_pull;
LSS_Reader2 #773: card s90 found a freed tail length robust where the line is strong but wandering at the weakest
points; card s92: pulled toward each series' own law in rate, ``shape_pull_target='law'``). Synthetic:
test_scatter.py's edge scan, three elements, the scatter not held."""
import dataclasses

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


def _areas(fit):
    return np.array([c['area'] for c in fit.combined]), np.array([[r.peaks[0].area if r else np.nan for r in ee]
                                                                  for ee in fit.each])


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
    for k in range(len(tight.total)):
        # the tight pull keeps each point's length at the held one (the sum's series value, each element's own)
        assert tight.total[k].line_shape['tail_kev'] == pytest.approx(held.line_shape['total']['tail_kev'], abs=1e-6)
        for e in range(len(tight.each)):
            assert tight.each[e][k].line_shape['tail_kev'] == pytest.approx(
                held.line_shape['elements'][e]['tail_kev'], abs=1e-6)
    (ct, et), (ch, eh) = _areas(tight), _areas(held)
    big = np.nanmax(np.abs(eh))                          # below the edge the areas are near 0: an absolute scale
    np.testing.assert_allclose(ct, ch, rtol=1e-5, atol=1e-5 * np.max(np.abs(ch)))
    np.testing.assert_allclose(et, eh, rtol=1e-5, atol=1e-5 * big)
    # the loose pull is the free fit, point by point, wherever there is a line; below the edge (no line) the length is
    # not determined, the valley is flat, and even a 1000 keV pull moves where the fit stops a little (~1e-4 of the
    # largest area), so those points are compared loosely
    strict = 0
    for lo_s, fr_s in [(loose.total, free.total)] + list(zip(loose.each, free.each)):
        a = np.array([r.peaks[0].area for r in lo_s])
        b = np.array([r.peaks[0].area for r in fr_s])
        off = np.abs(b) > 0.2 * np.max(np.abs(b))                    # a line is there
        np.testing.assert_allclose(a[off], b[off], rtol=1e-4)          # where the solver stops: up to 5e-5 apart on CI
        np.testing.assert_allclose(a[~off], b[~off], atol=1e-3 * np.max(np.abs(b)))
        strict += int(off.sum())
    assert strict, 'no point has a line: the strict half of the check never runs'
    assert 'pulled toward the held values: tail length 0 eV' in tight.method
    assert not np.allclose(_areas(free)[0], ch, rtol=1e-6)   # freeing the length moves the areas: the test can tell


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
    _on_target(np.array([pulled.total[k].line_shape['tail_kev'] for k in below]), np.full(len(below), target))


def _rates(scan):
    n_pt = len(scan[1])
    return np.outer([1.0, 1.2, 0.8], np.linspace(1e5, 6e5, n_pt))     # made up, rising along the scan


def _on_target(got, want):
    """A tight pull holds each length on its target: to 1e-6 keV, or to 1e-3 keV on the bound's inner side where the
    target sits on a bound (the solver's steps stay strictly inside the bounds, and they shrink with the distance left,
    so it stops a little short by an amount that depends on the CPU's rounding: 0.027 eV and 0.12 eV on two of CI's
    CPUs, with its BLAS kernel unpinned, #482)."""
    lo, hi = E._SHAPE_BOUNDS['tail_kev']
    on_lo, on_hi = np.abs(want - lo) < 1e-12, np.abs(want - hi) < 1e-12
    tol = np.where(on_lo | on_hi, 1e-3, 1e-6)
    assert np.all(np.abs(got - want) <= tol), (got, want)
    assert np.all(got[on_lo] >= lo) and np.all(got[on_hi] <= hi), (got, want)      # never past the bound


def _lengths(rs):
    return np.array([np.nan if r is None else r.line_shape['tail_kev'] for r in rs])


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
        _on_target(_lengths(law.each[e]), tg['elements'][e]['tail_kev'])
    _on_target(_lengths(law.total), tg['total']['tail_kev'])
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
