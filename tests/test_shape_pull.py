"""A soft pull on the shape parameters freed at each point (lss_core.fitcore.elements, ElementsOptions.shape_pull;
LSS_Reader2 #773: card s90 found a freed tail length robust where the line is strong but wandering at the weakest
points). Synthetic: test_scatter.py's edge scan, three elements, the scatter not held."""
import dataclasses

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from test_fit_point import NO_SCATTER, _options
from test_scatter import edge_scan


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
        np.testing.assert_allclose(a[off], b[off], rtol=1e-5)          # the optimiser stops ~3e-6 apart
        np.testing.assert_allclose(a[~off], b[~off], atol=1e-3 * np.max(np.abs(b)))
        strict += int(off.sum())
    assert strict, 'no point has a line: the strict half of the check never runs'
    assert 'pulled toward the held values: tail length 0 eV' in tight.method
    assert not np.allclose(_areas(free)[0], ch, rtol=1e-6)   # freeing the length moves the areas: the test can tell


def test_the_pull_keeps_a_weak_points_length_off_its_bound(scan):
    """Card s90's wandering: freed, the length of a point with no line (below the edge) runs to its bound; pulled
    softly (2 eV here), it stays within a few widths of the held value."""
    held = _fit(scan)
    free = _fit(scan, shape_free=('tail_kev',))
    pulled = _fit(scan, shape_free=('tail_kev',), shape_pull={'tail_kev': 0.002})
    hi = E._SHAPE_BOUNDS['tail_kev'][1]
    target = held.line_shape['total']['tail_kev']
    ran = [k for k in range(len(free.total)) if free.total[k].line_shape['tail_kev'] > 0.9 * hi]
    assert ran, 'no point ran to the bound: the test does not reach the case'
    for k in ran:
        assert abs(pulled.total[k].line_shape['tail_kev'] - target) < 3 * 0.002, k


@pytest.mark.parametrize('pull, why', [({'tail_kev': 0.0}, 'positive'), ({'tail_kev': float('nan')}, 'positive'),
                                       ({'width': 0.01}, 'names'), (0.01, 'dict')])
def test_a_bad_pull_is_refused(scan, pull, why):
    spectra, total, beams, shapes = scan
    with pytest.raises(ValueError, match='shape_pull'):
        E.ElementsOptions(**dict(NO_SCATTER, shape='tail', shape_pull=pull)).check()
