"""One point of a per-element fit alone (lss_core.fitcore.elements.fit_point and held_from, LSS_Reader2 #738: the Fit
setup panel's previews refit a few points of a fitted series). A point's refit equals the series' fit at that point to
the bit, as I52 holds for Fit lines' per-point refit. Synthetic: test_scatter.py's edge scan, three elements."""
import dataclasses

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import peaks
from test_scatter import EDGE, LINE, edge_scan


@pytest.fixture(scope='module')
def scan():
    spectra, total, beams, _, shapes = edge_scan()
    return spectra, total, beams, shapes


def _options(beams, shapes, **kw):
    """test_scatter.elements_fit's options, with any field replaceable (strip_escapes included)."""
    line = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                            x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    base = dict(line_options=line, strip_escapes=False, scatter='model', beam_kev=beams, edge_kev=EDGE,
                scatter_shapes=shapes)
    base.update(kw)
    return E.ElementsOptions(**base)


NO_SCATTER = dict(scatter='none', beam_kev=None, edge_kev=None, scatter_shapes=None)
# the window widened to the line's Kbeta, 0.94 keV above it (#739 step 4's cases)
WIDE = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                        x_range=(LINE - 0.4, LINE + 1.0), centres=(LINE,))
CASES = {
    'scatter held, tail': dict(shape='tail'),
    'scatter held, gauss': dict(shape='gauss'),
    'no scatter, gauss, escape stripped, an element absent': dict(NO_SCATTER, strip_escapes=True),
    'no scatter, tail with its step free, held background': dict(NO_SCATTER, shape='tail', shape_free=('step',),
                                                                 background='held'),
    'scatter held, tail length free and pulled': dict(shape='tail', shape_free=('tail_kev',),
                                                      shape_pull={'tail_kev': 0.01}),
    'scatter held, tail length free and pulled toward its law': dict(shape='tail', shape_free=('tail_kev',),
                                                                     shape_pull={'tail_kev': 0.01},
                                                                     shape_pull_target='law'),
    # the line's core (#739 step 2), with what was in before: the tail, the step and the held scatter; the share freed
    'scatter held, pseudo-Voigt core with the tail and step': dict(shape='tail', core='pseudo-voigt'),
    'no scatter, Lorentzian core': dict(NO_SCATTER, core='lorentzian'),
    'no scatter, pseudo-Voigt core, its share free and pulled': dict(NO_SCATTER, shape='gtail', core='pseudo-voigt',
                                                                     shape_free=('eta',), shape_pull={'eta': 0.2}),
    # where the width comes from (#739 step 3), with the core, the tail and the held scatter
    "scatter held, pseudo-Voigt core with the tail, the width held at the series' sums'": dict(
        shape='tail', core='pseudo-voigt', width='sum'),
    "no scatter, the width held at the detector's": dict(NO_SCATTER, width='detector', noise_kev=0.12),
    'no scatter, tail, a fixed width, an element absent': dict(NO_SCATTER, shape='gtail', width='fixed',
                                                               fixed_fwhm_kev=0.19),
    # several peaks and the family's lines (#739 step 4), the window widened to take Kbeta in (under the scatter peak),
    # with the tail and the held scatter
    "scatter held, tail, the family's lines with their ratios free, an element absent": dict(
        shape='tail', family='Zn K', family_lines='window', family_ratios='free', line_options=WIDE),
    "scatter held, the family's lines at the table's ratios, the family guessed": dict(
        family_lines='window', line_options=WIDE),
    "no scatter, tail, the series' other peak fitted": dict(
        NO_SCATTER, shape='gtail', peaks='series',
        line_options=peaks.FitOptions(shape='gaussian', background='linear', n_peaks=2, max_peaks=2,
                                      x_range=(LINE - 0.4, LINE + 1.0), centres=(LINE, 9.572))),
}


def _eq(a, b):
    """Equal to the bit: dataclasses field by field, arrays by value (NaN equal to NaN), floats exactly."""
    if dataclasses.is_dataclass(a) and not isinstance(a, type):
        return type(a) is type(b) and all(_eq(getattr(a, f.name), getattr(b, f.name))
                                          for f in dataclasses.fields(a))
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return np.asarray(a).shape == np.asarray(b).shape and np.array_equal(np.asarray(a), np.asarray(b),
                                                                            equal_nan=True)
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return type(a) is type(b) and len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and isinstance(b, float) and np.isnan(a) and np.isnan(b):
        return True
    return a == b


def _at(fit, k):
    """What fit_elements put at point k, in PointFit's fields."""
    n_el = len(fit.each)
    return E.PointFit(fit.total[k], [fit.each[e][k] for e in range(n_el)], [fit.flags[e][k] for e in range(n_el)],
                      fit.point_flags[k], fit.combined[k],
                      dict(total=fit.dof['total'][k], each=[fit.dof['each'][e][k] for e in range(n_el)]),
                      dict(total=fit.fitted['total'][k], each=[fit.fitted['each'][e][k] for e in range(n_el)]),
                      dict(total=fit.scale['total'][k], each=[fit.scale['each'][e][k] for e in range(n_el)]))


def _series(scan, case):
    spectra, total, beams, shapes = scan
    spectra = [list(s) for s in spectra]
    if 'absent' in case:
        spectra[1][2] = None
    return spectra, total, _options(beams, shapes, **CASES[case])


@pytest.mark.parametrize('case', list(CASES))
def test_every_point_alone_equals_the_series_fit_to_the_bit(scan, case):
    spectra, total, opt = _series(scan, case)
    fit = E.fit_elements(spectra, total, opt)
    held = E.held_from(fit)
    assert held['options'] is fit.options and held['n_points'] == len(total)
    for k in range(len(total)):
        got = E.fit_point(total[k], [sp[k] for sp in spectra], held, k)
        assert _eq(got, _at(fit, k)), (case, k)
    if 'absent' in case:
        assert got is not None and E.fit_point(total[2], [sp[2] for sp in spectra], held, 2).each[1] is None


@pytest.mark.parametrize('case, name, value', [
    ('scatter held, tail', 'prior_kev', (0.005, 0.03)),
    # #810 (card s123): the weak points are below the edge, where the cheap model pulls nothing; a share of 0 flags
    # every pulled point above it
    ('scatter held, tail', 'pull_share', 0.0),
    ('scatter held, gauss', 'fwhm_bounds', (0.05, 0.4)),
    ('scatter held, tail length free and pulled', 'shape_pull', {'tail_kev': 0.001}),
    ('scatter held, tail length free and pulled toward its law', 'shape_pull', {'tail_kev': 0.001}),
    ('no scatter, Lorentzian core', 'fwhm_bounds', (0.05, 0.4)),     # no shape fitted on the sums: per point
    ('no scatter, pseudo-Voigt core, its share free and pulled', 'shape_pull', {'eta': 0.01}),
])
def test_a_point_level_change_equals_the_series_fitted_with_it(scan, case, name, value):
    """Changing a point-level option leaves everything held_from fixes as it was, and one point refitted with it
    equals the series fitted with it at that point, to the bit (the method's words follow the pull)."""
    spectra, total, opt = _series(scan, case)
    assert name in E.point_options(opt)
    new = dataclasses.replace(opt, **{name: value})
    fit0 = E.fit_elements(spectra, total, opt)
    fit1 = E.fit_elements(spectra, total, new)
    h0, h1 = E.held_from(fit0), E.held_from(fit1)
    assert set(h0) == set(h1)
    for key in h0:
        if key not in ('options', 'method'):
            assert _eq(h0[key], h1[key]), key
    changed = False
    for k in range(len(total)):
        got = E.fit_point(total[k], [sp[k] for sp in spectra], h0, k, new)
        assert _eq(got, _at(fit1, k)), (name, k)
        changed |= not _eq(got, _at(fit0, k))                # pull_share moves only the words
    assert changed, '%s changed nothing: the test does not reach the per-point step' % name
    assert (fit1.method != fit0.method) == (name in ('prior_kev', 'shape_pull'))


@pytest.mark.parametrize('name, value', [
    ('shape', 'gauss'),
    ('terms', ('constant',)),
    ('scatter_parts', ('elastic',)),
    ('fwhm_bounds', (0.05, 0.4)),            # with a tail the series' shapes are fitted within the bounds
    ('escape_scale', 1.3),
    ('core', 'pseudo-voigt'),                # the core changes the shapes fitted on the sums (#739 step 2)
    ('width', 'sum'),                        # the width held at every point (#739 step 3)
    ('noise_kev', 0.2),
])
def test_a_series_level_change_is_refused(scan, name, value):
    spectra, total, opt = _series(scan, 'scatter held, tail')
    fit = E.fit_elements(spectra, total, opt)
    with pytest.raises(ValueError, match=name):
        E.fit_point(total[0], [sp[0] for sp in spectra], E.held_from(fit), 0, dataclasses.replace(opt, **{name: value}))


def test_with_the_law_target_the_centre_pull_is_series_level(scan):
    """The law's first pass fits every point with prior_kev, so a law series refuses one point with another."""
    spectra, total, opt = _series(scan, 'scatter held, tail length free and pulled toward its law')
    assert 'prior_kev' not in E.point_options(opt) and 'shape_pull' in E.point_options(opt)
    fit = E.fit_elements(spectra, total, opt)
    with pytest.raises(ValueError, match='prior_kev'):
        E.fit_point(total[0], [sp[0] for sp in spectra], E.held_from(fit), 0,
                    dataclasses.replace(opt, prior_kev=(0.005, 0.03)))


def test_a_fit_without_its_series_record_and_a_point_outside_it_are_refused(scan):
    spectra, total, opt = _series(scan, 'no scatter, tail with its step free, held background')
    fit = E.fit_elements(spectra, total, opt)
    with pytest.raises(ValueError, match='fit the series again'):
        E.held_from(dataclasses.replace(fit, series={}))
    with pytest.raises(IndexError):
        E.fit_point(total[0], [sp[0] for sp in spectra], E.held_from(fit), len(total))
