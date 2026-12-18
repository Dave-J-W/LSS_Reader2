"""Each background piece of a fit over a wide range (LSS_Reader2 #738, task B3a of the Fit setup plan;
lss_core.fitcore.background_pieces), for gui man's Background plot. Synthetic: test_scatter.py's Zn edge scan, three
elements, the scatter held (rung 4), and a fixed beam with no scatter."""
import numpy as np
import pytest

from lss_core.fitcore import background_pieces as B
from lss_core.fitcore import fluorescence, peaks
from test_scatter import EDGE, LINE, edge_scan, elements_fit

ABOVE = 5          # the edge scan's last point: its beam 0.45 keV above the Zn K edge


@pytest.fixture(scope='module')
def scan():
    spectra, total, beams, _, shapes = edge_scan()
    return spectra, total, beams, shapes


@pytest.fixture(scope='module')
def held(scan):
    spectra, total, beams, shapes = scan
    return elements_fit(spectra, total, beams, shapes, shape='tail')


@pytest.fixture(scope='module')
def fixed_beam(scan):
    spectra, total, beams, _ = scan
    return elements_fit(spectra, total, beams, None, scatter='none', beam_kev=None, edge_kev=None,
                        scatter_shapes=None)


def _window_sum(out, fit_result):
    lo, hi = out['window']
    x = out['x_kev']
    inside = (x >= lo) & (x <= hi)
    in_fit = [it['y'] for it in out['items'] if it['in_fit']]
    return np.nansum(in_fit, axis=0)[inside], (fit_result.background_at(x[inside]) +
                                               getattr(fit_result, 'held_at', lambda q: 0 * q)(x[inside]))


def test_default_range_reaches_the_scatter_shape_window(scan, held):
    spectra, total, beams, _ = scan
    out = B.pieces(held, total[ABOVE], ABOVE)
    e0 = beams[ABOVE]
    step = 0.01
    assert out['x_kev'][0] <= min(LINE - 1.0, e0 - 2.4) + step
    assert out['x_kev'][-1] >= e0 + 0.8 - step
    assert out['scatter_windows']['shape'] == pytest.approx((e0 - 2.4, e0 + 0.6))


def test_each_piece_is_nan_outside_its_defined_range(scan, held):
    spectra, total, _, _ = scan
    for element, spec in ((None, total[ABOVE]), (0, spectra[0][ABOVE])):
        out = B.pieces(held, spec, ABOVE, element=element)
        assert {it['name'] for it in out['items']} >= {'polynomial', 'elastic', 'compton'}
        for it in out['items']:
            lo, hi = it['defined']
            outside = (out['x_kev'] < lo) | (out['x_kev'] > hi)
            assert np.all(np.isnan(it['y'][outside])), it['name']
            assert np.all(np.isfinite(it['y'][~outside])), it['name']


@pytest.mark.parametrize('element', [None, 0, 1, 2])
def test_inside_the_window_the_pieces_sum_to_the_fits_background(scan, held, element):
    """The scatter drawn again from its shape, shift and sizes is the one the fit held, to rounding."""
    spectra, total, _, _ = scan
    spec = total[ABOVE] if element is None else spectra[element][ABOVE]
    r = held.total[ABOVE] if element is None else held.each[element][ABOVE]
    got, want = _window_sum(B.pieces(held, spec, ABOVE, element=element), r)
    assert len(got) > 20 and np.allclose(got, want, rtol=1e-9, atol=1e-12 * np.max(np.abs(want)))


def test_below_the_edge_the_scatter_is_still_drawn_and_sums_in_the_window(scan, held):
    spectra, total, beams, _ = scan
    out = B.pieces(held, total[0], 0)
    assert beams[0] < EDGE and {'elastic', 'compton'} <= {it['name'] for it in out['items']}
    got, want = _window_sum(out, held.total[0])
    assert np.allclose(got, want, rtol=1e-9, atol=1e-12 * np.max(np.abs(want)))


def test_the_elastic_peaks_at_the_beam_and_the_polynomial_runs_off_outside_the_window(scan, held):
    """What the plot is for: over the wide range the held scatter follows the elastic peak; the polynomial, fitted
    in the window only, does not."""
    spectra, total, beams, _ = scan
    out = B.pieces(held, total[ABOVE], ABOVE)
    it = {i['name']: i for i in out['items']}
    x = out['x_kev']
    assert abs(x[np.nanargmax(it['elastic']['y'])] - beams[ABOVE]) < 0.05
    data = np.interp(x, total[ABOVE][:, 0], total[ABOVE][:, 1])
    near = np.abs(x - beams[ABOVE]) < 0.1
    scatter = it['elastic']['y'] + it['compton']['y']
    assert np.max(np.abs(scatter[near] - data[near])) < np.max(np.abs(it['polynomial']['y'][near] - data[near]))


def test_scatter_not_held_says_so(scan, fixed_beam):
    spectra, total, _, _ = scan
    out = B.pieces(fixed_beam, total[ABOVE], ABOVE)
    assert out['scatter_windows'] is None and any('not held' in w for w in out['words'])
    assert [it['name'] for it in out['items']] == ['polynomial']
    got, want = _window_sum(out, fixed_beam.total[ABOVE])
    assert np.allclose(got, want)
    assert out['x_kev'][0] <= LINE - 1.0 + 0.01 and out['x_kev'][-1] >= LINE + 1.0 - 0.01   # no beam: line +- 1


def test_the_stripped_escape_is_added_back_out_of_the_fit(scan):
    from lss_core.fitcore.elements import ElementsOptions, fit_elements
    spectra, total, beams, shapes = scan
    opt = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                           x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    r = fit_elements(spectra, total, ElementsOptions(line_options=opt, strip_escapes=True, scatter='model',
                                                      beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes))
    out = B.pieces(r, total[ABOVE], ABOVE)
    esc = [it for it in out['items'] if it['name'] == 'escape'][0]
    assert not esc['in_fit'] and not esc['fitted_inside_window']
    x = out['x_kev']
    peak = x[np.nanargmax(esc['y'])]
    assert abs(peak - (beams[ABOVE] - 1.740)) < 0.05       # the elastic's escape
    assert np.allclose(out['total'], np.nansum([i['y'] for i in out['items'] if i['in_fit']], axis=0))


def test_fit_lines_sum_fit_gives_its_polynomial_and_escape(scan):
    spectra, total, beams, _ = scan
    o = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    fit = fluorescence.fit_line_series([np.asarray(t, float) for t in total[1:]], o, beam_kev=float(beams[ABOVE]))
    out = B.pieces(fit, total[ABOVE], ABOVE - 1, beam_kev=beams[1:])
    names = [it['name'] for it in out['items']]
    assert names[0] == 'polynomial' and 'escape' in names
    assert any('not held in the sum fit' in w for w in out['words'])
    lo, hi = out['window']
    x = out['x_kev']
    inside = (x >= lo) & (x <= hi)
    assert np.allclose(out['total'][inside], fit['each'][ABOVE - 1].background_at(x[inside]))
    with pytest.raises(ValueError):
        B.pieces(fit, total[ABOVE], 0, element=0)


def test_a_point_with_no_fit_says_so(scan, held):
    spectra, total, _, _ = scan
    import copy
    r = copy.copy(held)
    r.total = list(held.total)
    r.total[ABOVE] = None
    out = B.pieces(r, total[ABOVE], ABOVE)
    assert out['items'] == [] and any('no fit' in w for w in out['words']) and np.all(np.isnan(out['total']))
