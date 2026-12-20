"""#738 Task 6 (B2a): the Fit setup tab's preview core, ``lss_core.fitpreview``. The default points each type of
experiment shows, the generations that keep only the latest settings' refits, the key of the settings the series'
sum depends on, and the refit of one point, which must equal Fit lines' fit at that point under the same settings
(the spec's invariant). Synthetic spectra only: a Cu Kα line on a flat background, Poisson noise."""
import math
import pickle
import warnings

import numpy as np
import pytest

from lss_core import fitpreview as F
from lss_core.fitcore import fluorescence as fluo, peaks
from lss_core.fitcore import presets as P

warnings.filterwarnings('ignore', category=RuntimeWarning)
LINE = 8.05                       # keV: Cu Kα


def _series(counts=(2e4,), n=8, seed=7, bg=200.0, width=1.0):
    """``n`` spectra on 7.0 to 9.0 keV (energy, counts, σ): a flat background of ``bg`` counts a channel and a line
    at 8.05 keV, ``width`` times the default detector's width, of ``counts[k % len(counts)]`` photons."""
    e = np.arange(7.0, 9.0, 0.01)
    sd = width * fluo.detector_fwhm(LINE) / (2 * math.sqrt(2 * math.log(2)))
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n):
        c = counts[k % len(counts)]
        lam = bg + c * 0.01 * np.exp(-0.5 * ((e - LINE) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
        y = rng.poisson(lam).astype(float)
        out.append(np.column_stack([e, y, np.sqrt(np.maximum(y, 1))]))
    return out


def _options(**kw):
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,),
                            x_range=(LINE - 2 * fw, LINE + 2 * fw), **kw)


# ---- default points

def test_an_energy_scan_crossing_an_edge_shows_the_weakest_below_it_just_above_it_the_hottest_and_the_last():
    levels = [5, 3, 4, 6, 6, 7, 8, 9, 40, 60, 90, 80, 70, 65]
    pts = F.default_points('energy-edge', levels, edge_index=7, panels=4)
    assert pts == [('weakest', 1), ('above edge', 8), ('hottest', 10), ('last', 13)]


def test_each_type_of_experiment_has_its_four_points():
    levels = list(range(1, 31))                     # 30 points rising: the hottest is the last
    assert F.default_points('energy', levels, panels=4) == [('first', 0), ('a third', 10), ('two thirds', 20),
                                                              ('last', 29)]
    lv = [1, 2, 5, 9, 30, 12, 8, 6, 5, 4, 3, 2]
    assert F.default_points('xfntr', lv, edge_index=3, panels=4) == [('low Qz', 0), ('near Qc', 3), ('peak', 4),
                                                                     ('high Qz', 11)]
    assert F.default_points('time', lv, panels=4) == [('first', 0), ('hottest', 4), ('middle', 6), ('last', 11)]
    assert F.default_points('limit', lv, panels=4) == [('weakest', 0), ('strongest', 4)]
    assert F.default_points('single', [7.0], panels=4) == [('the spectrum', 0)]


def test_fewer_panels_show_the_weakest_and_the_hottest_then_the_hottest():
    lv = [4, 2, 9, 30, 12, 8]
    assert F.default_points('time', lv, panels=2) == [('weakest', 1), ('hottest', 3)]
    assert F.default_points('energy', lv, panels=1) == [('hottest', 3)]


def test_the_panels_drop_to_the_spectra_there_are_and_never_repeat_a_point():
    assert F.default_points('energy', [3.0, 1.0, 2.0], panels=4) == [('first', 0), ('a third', 1), ('last', 2)]
    pts = F.default_points('time', [1, 2, 3, 9], panels=4)       # the hottest is the last: one point, not two
    assert [k for _, k in pts] == sorted(set(k for _, k in pts)) and len(pts) == 4
    assert dict(pts)['hottest'] == 3
    assert F.default_points('energy', [], panels=4) == []
    with pytest.raises(ValueError):
        F.default_points('burn', [1, 2], panels=4)


# ---- generations

def test_a_newer_generation_supersedes_the_older():
    g = F.Generations()
    a = g.next()
    b = g.next()
    assert g.current == b and not g.is_current(a) and g.is_current(b)


# ---- the sum's key

def test_the_sum_s_key_moves_with_a_row_the_sum_depends_on_and_not_with_one_it_does_not():
    p = P.built_in('tail-scatter')
    q = P.built_in('tail-scatter')
    P.set_path(q, 'line.step.on', not P.built_in('tail-scatter')['line']['step']['on'])   # the elements' fit only
    P.set_path(q, 'corrections.pileup', 'off')                                            # after the fit
    assert F.sum_key(p, 'd') == F.sum_key(q, 'd')
    P.set_path(q, 'sum.noise_kev', 0.2)
    assert F.sum_key(p, 'd') != F.sum_key(q, 'd')
    assert F.sum_key(p, 'd') != F.sum_key(p, 'e')                 # another series' data
    assert 'sum.shape' in F.SUM_ROWS and 'strip.elements' in F.SUM_ROWS and 'line.tail.on' not in F.SUM_ROWS


# ---- one point's refit

@pytest.mark.parametrize('escape', ['strip', 'none', 'fit'])
def test_a_point_s_refit_equals_fit_lines_at_that_point(escape):
    """The spec's invariant: the preview at point k is Fit lines' fit at k under the same settings, to the bit."""
    # a line 1.5 x the detector's width: the sum's own shape, which the owner's line test (#441, #446) keeps
    data = _series(counts=(2e4, 8e3, 3e4), n=9, width=1.5)
    r = fluo.fit_line_series(data, _options(), poisson=True, strip_escapes=escape)
    assert r['each'] and not r['fallback']
    held = F.held_from(r, poisson=True)
    pickle.loads(pickle.dumps(held))                              # it goes to the worker processes
    for k in (0, 4, 8):
        one = F.refit_point((3, k, data[k], held))
        p = r['each'][k].peaks[r['j']]
        assert one['generation'] == 3 and one['point'] == k
        assert one['area'] == p.area and one['d_area'] == p.area_err
        assert one['chi2_dof'] == r['each'][k].chi2_dof
        assert np.array_equal(one['model'][1], r['each'][k].model(one['model'][0]))


def test_a_point_s_refit_equals_the_fallback_s_too():
    """Fit lines' fallback (no line in the sum: the line at the detector's width at the asked energy)."""
    data = _series(counts=(0.0,), n=6, seed=11)
    r = fluo.fit_line_series(data, _options(), poisson=True)
    assert r['each'] and r['fallback']
    held = F.held_from(r, poisson=True)
    for k in range(len(data)):
        one = F.refit_point((1, k, data[k], held))
        p = r['each'][k].peaks[r['j']]
        assert one['area'] == p.area and one['d_area'] == p.area_err
        assert 'fallback' in one['words']


def test_the_components_add_up_to_the_model():
    data = _series(counts=(2e4,), n=4)
    r = fluo.fit_line_series(data, _options(), poisson=True)
    one = F.refit_point((1, 2, data[2], F.held_from(r, poisson=True)))
    x, model = one['model']
    comps = one['components']
    assert set(comps) == {'background', 'line 1'}
    assert np.allclose(comps['background'] + comps['line 1'], model, rtol=0, atol=1e-9 * np.max(np.abs(model)))
    assert x.min() >= r['ref'].window[0] - 1e-12 and x.max() <= r['ref'].window[1] + 1e-12


def test_no_fit_of_the_series_says_so_and_has_no_number():
    data = _series(counts=(0.0,), n=4, seed=3)
    r = fluo.fit_line_series(data, peaks.FitOptions(background='quadratic', n_peaks=1, x_range=_options().x_range),
                             poisson=True, limits_when_refused=False)   # no energy to fall back on: no number (#739 9b)
    assert not r['each']
    held = F.held_from(r, poisson=True)
    one = F.refit_point((2, 1, data[1], held))
    assert one['area'] is None and one['model'] is None and one['components'] == {}
    assert one['words'].startswith('no fit of the series\' sum')


def test_the_refit_does_not_depend_on_the_order_or_the_other_points():
    """Each item stands alone (what lets the pool run them in any order: invariant I48)."""
    data = _series(counts=(2e4, 9e3), n=6)
    held = F.held_from(fluo.fit_line_series(data, _options(), poisson=True), poisson=True)
    a = [F.refit_point((1, k, data[k], held))['area'] for k in range(6)]
    b = [F.refit_point((1, k, data[k], held))['area'] for k in reversed(range(6))][::-1]
    assert a == b


# ---- the per-element fit's key and the type of experiment (#738 Task 7a)

def test_the_element_key_ignores_the_point_level_rows_and_moves_with_the_rest():
    p = P.built_in('tail-scatter')
    q = P.built_in('tail-scatter')
    P.set_path(q, 'line.pull_share', 0.3)                     # point-level (fitcore.elements.point_options)
    P.set_path(q, 'line.pull_centre_ev', 25.0)
    P.set_path(q, 'corrections.pileup', 'off')                # after the fit
    assert F.element_key(p, 'd') == F.element_key(q, 'd')
    P.set_path(q, 'line.step.on', not P.built_in('tail-scatter')['line']['step']['on'])
    assert F.element_key(p, 'd') != F.element_key(q, 'd')
    assert F.element_key(p, 'd') != F.element_key(p, 'e')
    assert 'sum.noise_kev' in F.ELEMENT_ROWS and not set(F.ELEMENT_POINT_ROWS) & set(F.ELEMENT_ROWS)


def test_the_type_of_experiment_from_the_headers_and_beams():
    assert F.kind_of([{}])[0] == 'single'
    flat = [{'Q': [0, 0, 0.02]}] * 5
    assert F.kind_of(flat, [10.0] * 5)[:2] == ('time', None)
    xf = [{'Q': [0, 0, q]} for q in (0.01, 0.015, 0.02, 0.03)]
    kind, _edge, xs, name = F.kind_of(xf, [10.0] * 4)
    assert kind == 'xfntr' and xs == [0.01, 0.015, 0.02, 0.03] and name == 'Qz'
    beams = [8.9, 8.95, 9.0, 9.1, 9.3, 9.5]                   # across the Cu K edge, 8.98 keV, Cu Ka in the window
    kind, edge, xs, _ = F.kind_of([{}] * 6, beams, centre=LINE, window=(7.5, 8.5))
    assert kind == 'energy-edge' and edge == 1 and xs == beams
    assert F.kind_of([{}] * 3, [12.0, 12.5, 13.0], centre=LINE, window=(7.5, 8.5))[0] == 'energy'
    assert F.levels_of([np.array([[1.0, 2, 1], [2.0, 3, 1], [3.0, 4, 1]])], (1.5, 3.5)) == [7.0]


def test_an_elements_components_name_the_lines_core_tail_and_step_and_add_up():
    """The spec's Previews: components core, tail, step, background, held scatter, family lines (#738 Task 7a's
    review: core, tail and step were one line). test_scatter.py's synthetic edge scan, the tail shape."""
    import dataclasses as dc
    from lss_core.fitcore import elements as E
    from test_scatter import EDGE, LINE as ZN, edge_scan
    spectra, total, beams, _, shapes = edge_scan()
    line = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                            x_range=(ZN - 0.4, ZN + 0.4), centres=(ZN,))
    fit = E.fit_elements(spectra, total, E.ElementsOptions(line_options=line, strip_escapes=False, shape='tail',
                                                           scatter='model', beam_kev=beams, edge_kev=EDGE,
                                                           scatter_shapes=shapes))
    r = fit.each[0][5]
    x = total[5][:, 0]
    x = x[(x >= r.window[0]) & (x <= r.window[1])]
    parts = F.element_components(r, x)
    assert {'background', 'held scatter', 'core', 'tail', 'step'} <= set(parts)
    assert all(np.max(np.abs(parts[n])) > 0 for n in ('core', 'tail', 'step'))
    model = r.model(x)
    assert np.allclose(sum(parts.values()), model, rtol=0, atol=1e-9 * np.max(np.abs(model)))
    g = dc.replace(r, line_shape=dict(r.line_shape, kind='gauss'))
    assert set(F.element_components(g, x)) == {'background', 'held scatter', 'core'}


def test_an_xfntr_curves_near_qc_point_is_the_one_nearest_qc():
    """The review's finding 9: "near Qc" was always a third of the way; with the window's Qc it is the nearest."""
    xf = [{'Q': [0, 0, q]} for q in (0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.05, 0.06, 0.08)]
    kind, near, _xs, _ = F.kind_of(xf, [10.0] * 9, qc=0.0218)
    assert kind == 'xfntr' and near == 2
    assert F.kind_of(xf, [10.0] * 9)[1] is None
    pts = F.default_points('xfntr', [1, 2, 5, 9, 30, 12, 8, 6, 5], edge_index=near, panels=4)
    assert ('near Qc', 2) in pts


# ---- the Background plot's core (#738 Task 9): the hottest point's fit, never a fit of its own

def test_the_hottest_point_is_the_one_panels_rule_for_every_type_of_experiment():
    lv = [1, 2, 5, 9, 30, 12, 8, 6, 5, 4, 3, 2]
    for kind in ('energy-edge', 'energy', 'xfntr', 'time', 'limit'):
        assert F.hottest_of(kind, lv, edge_index=3) == 4, kind
    assert F.hottest_of('single', [7.0]) == 0
    assert F.hottest_of('time', []) is None


def test_a_point_s_refit_carries_the_fit_it_drew_and_keeps_its_other_keys():
    """The Background plot draws the panel's own fit (no fifth fit): the refit hands it over as 'fit'."""
    data = _series(counts=(2e4, 8e3, 3e4), n=6, width=1.5)
    r = fluo.fit_line_series(data, _options(), poisson=True)
    one = F.refit_point((1, 2, data[2], F.held_from(r, poisson=True)))
    assert {'generation', 'point', 'model', 'components', 'chi2_dof', 'area', 'd_area', 'words'} <= set(one)
    assert one['fit'].peaks[r['j']].area == r['each'][2].peaks[r['j']].area == one['area']


def _scatter_sum():
    """test_scatter.py's Zn edge scan, its sum fitted by Fit lines (the sum's fit never holds the scatter)."""
    from test_scatter import LINE as ZN, edge_scan
    spectra, total, beams, _, shapes = edge_scan()
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(ZN,), x_range=(ZN - 0.4, ZN + 0.4))
    return spectra, total, beams, shapes, fluo.fit_line_series(total, o, poisson=True)


def test_the_sum_s_background_is_background_pieces_of_fit_lines_result_or_of_the_panel_s_refit():
    from lss_core.fitcore import background_pieces as B
    _sp, total, beams, _sh, r = _scatter_sum()
    k = 5
    want = B.pieces(r, total[k], k, beam_kev=beams[k])
    got = F.background_of(r, k, total[k], beam_kev=beams[k])
    assert got['source'] == 'series' and not got['held']
    assert [it['name'] for it in got['items']] == [it['name'] for it in want['items']]
    for a, b in zip(got['items'], want['items']):
        assert np.array_equal(a['y'], b['y'], equal_nan=True)
    assert any('not held' in w for w in got['words'])
    one = F.refit_point((1, k, total[k], F.held_from(r, poisson=True)))
    via = F.background_of(r, k, total[k], refit=one, beam_kev=beams[k])
    assert via['source'] == 'refit'
    assert np.array_equal(via['total'], want['total'], equal_nan=True)       # the refit is Fit lines' fit, to the bit


def test_without_a_beam_energy_the_range_is_the_window_widened_by_1_kev_and_says_so():
    _sp, total, _b, _sh, r = _scatter_sum()
    got = F.background_of(r, 2, total[2], beam_kev=None)
    lo, hi = r['options'].x_range
    x = got['x_kev']
    assert x[0] >= lo - 1.0 - 1e-9 and x[-1] <= hi + 1.0 + 1e-9 and x[0] < lo - 0.9 and x[-1] > hi + 0.9
    assert any('no beam energy' in w for w in got['words'])


def test_no_series_fit_says_no_fit_yet():
    got = F.background_of(None, 0, np.zeros((5, 3)))
    assert got['items'] == [] and got['words'] == [F.NO_FIT_YET]


def test_an_element_s_background_through_the_window_s_per_element_fit_equals_background_pieces():
    """The window's per-element fit (mcaelements_fit.ElementsFit) keeps the record pieces() reads (its held, its count
    scales); at the hottest point the plot draws the same pieces as pieces() on the fit code's own fit, from the
    series or from a panel's refit of that point (fit_point, equal there to the bit)."""
    from lss_core import mcaelements_fit
    from lss_core.fitcore import background_pieces as B
    from test_scatter import elements_fit
    spectra, total, beams, shapes, r = _scatter_sum()
    fc = elements_fit(spectra, total, beams, shapes, shape='tail')
    steps = {e: np.full(len(total), 0.01) for e in (1, 2, 3)}
    efit = mcaelements_fit.from_fitcore(fc, [1, 2, 3], steps, r)
    k, e = 5, 1
    want = B.pieces(fc, spectra[e][k], k, element=e)
    assert {'elastic', 'compton'} <= {it['name'] for it in want['items']}
    got = F.background_of(efit, k, spectra[e][k], element=e)
    assert got['held'] and got['scatter_windows'] == want['scatter_windows']
    for a, b in zip(got['items'], want['items']):
        assert a['name'] == b['name'] and np.array_equal(a['y'], b['y'], equal_nan=True)
    one = F.refit_element((1, k, total[k], [spectra[q][k] for q in range(3)], efit.held, e, None))
    via = F.background_of(efit, k, spectra[e][k], refit=one, element=e)
    assert via['source'] == 'refit' and np.array_equal(via['total'], want['total'], equal_nan=True)


def _gauss_spectrum(lines, bg=50.0, lo=5.0, hi=10.0, sd=0.06, seed=3):
    """A synthetic spectrum (energy, counts, sigma) on ``lo`` to ``hi`` keV, 0.01 keV channels: a flat background of
    ``bg`` counts a channel and Gaussian lines ``[(keV, photons)]`` of standard deviation ``sd``, Poisson noise."""
    e = np.arange(lo, hi, 0.01)
    lam = np.full(len(e), bg)
    for c, n in lines:
        lam = lam + n * 0.01 * np.exp(-0.5 * ((e - c) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
    y = np.random.default_rng(seed).poisson(lam).astype(float)
    return np.column_stack([e, y, np.sqrt(np.maximum(y, 1))])


def test_a_line_the_model_does_not_cover_is_labelled_where_it_shows_and_hedged():
    """A peak 0.026 keV above Fe Kα (6.404 keV) on a flat background: labelled with a question, never a bare element
    name, and the marker on the peak found, not on the table's energy. The flat part labels nothing; a line the model
    covers is not labelled."""
    spec = _gauss_spectrum([(6.43, 4000.0)], bg=300.0, lo=5.0, hi=8.0)
    got = F.unmodelled_lines(spec, 5.0, 8.0, beam_kev=None)
    assert len(got) == 1, got
    assert abs(got[0]['energy'] - 6.43) < 0.01 and got[0]['kind'] == 'element'
    assert got[0]['label'].startswith('not modelled: ') and 'Fe Kα?' in got[0]['label']
    assert F.unmodelled_lines(spec, 5.0, 8.0, beam_kev=None, covered=(6.43,)) == []
    far = _gauss_spectrum([(6.52, 4000.0)], bg=300.0, lo=5.0, hi=8.0)       # 0.116 keV from Fe Kα: not it
    assert all('Fe Kα' not in g['label'] for g in F.unmodelled_lines(far, 5.0, 8.0, beam_kev=None))
    flat = np.column_stack([spec[:, 0], np.full(len(spec), 300.0), np.full(len(spec), math.sqrt(300.0))])
    assert F.unmodelled_lines(flat, 5.0, 8.0, beam_kev=10.0) == []


def test_a_weak_peak_between_4_and_5_sigma_is_labelled_at_the_default_4_sigma():
    """The owner's m03b answer (through main man, 2026-12-20, on #738): "Auto-detected peak labeling" beside the
    Background plot, 4σ by default; it took 5 σ before, and 3 σ for a morning (commit 0f8a4f00, replaced). A weak
    isolated peak standing 4.39 σ above its side bands is labelled at the default and at 3σ, not at 5σ."""
    assert F.LINE_Z == 4.0
    spec = _gauss_spectrum([(7.48, 380.0)], bg=300.0, lo=5.0, hi=8.0, seed=5)
    z = F._Profile(spec, F.LINE_FWHM_KEV).z
    i = int(np.argmin(abs(spec[:, 0] - 7.48)))
    peak_z = float(z[max(i - 3, 0):i + 4].max())
    assert 4.0 <= peak_z < 5.0, peak_z                        # between the new default and the old 5 σ

    def there(z):
        return any(abs(g['energy'] - 7.48) < 0.03 for g in F.unmodelled_lines(spec, 5.0, 8.0, beam_kev=None, z=z))
    assert any(abs(g['energy'] - 7.48) < 0.03 for g in F.unmodelled_lines(spec, 5.0, 8.0, beam_kev=None))
    assert there(4.0) and there(3.0) and not there(5.0)


def test_peak_labeling_off_labels_nothing_and_skips_the_search(monkeypatch):
    """"Auto-detected peak labeling" off: the Background plot's pieces carry no labels, and the peak search is not
    run (not a huge threshold standing in for off). Another threshold relabels the pieces made, with no fit and no
    pieces made again (``unmodelled_of``), to the same labels ``background_of`` gives at that threshold."""
    _sp, total, beams, _sh, r = _scatter_sum()
    k = 0
    on = F.background_of(r, k, total[k], beam_kev=beams[k])
    assert on['unmodelled'], on['unmodelled']                # the default labels something on this point
    for z in (3.0, 5.0):
        assert F.unmodelled_of(on, z) == F.background_of(r, k, total[k], beam_kev=beams[k], line_z=z)['unmodelled']
    assert F.unmodelled_of(on, F.LINE_Z) == on['unmodelled']

    def no_search(*a, **kw):
        raise AssertionError('the peak search ran with labeling off')
    monkeypatch.setattr(F, 'unmodelled_lines', no_search)
    off = F.background_of(r, k, total[k], beam_kev=beams[k], line_z=None)
    assert off['unmodelled'] == [] and off['items']
    assert F.unmodelled_of(on, None) == []


def test_relabelling_the_same_pieces_follows_the_threshold():
    """The m03r review's minor finding 1: ``unmodelled_of`` must use the threshold it is given, not the default. On
    the edge scan's point 4 with a weak peak added above the beam (60 photons, σ 0.06 keV, at 10.75 keV; 4.36 σ above
    its side bands), the same pieces label it at 3σ and 4σ, not at 5σ, as ``background_of`` does at each."""
    from test_scatter import MON
    _sp, total, beams, _sh, r = _scatter_sum()
    k, at = 4, 10.75
    d = np.array(total[k], float)
    e = d[:, 0]
    d[:, 1] += 60.0 * 0.01 * np.exp(-0.5 * ((e - at) / 0.06) ** 2) / (0.06 * math.sqrt(2 * math.pi)) / MON
    z = F._Profile(d, F.LINE_FWHM_KEV).z
    i = int(np.argmin(abs(e - at)))
    assert 4.0 <= float(z[i - 3:i + 4].max()) < 5.0
    on = F.background_of(r, k, d, beam_kev=beams[k])

    def there(labels):
        return sum(abs(g['energy'] - at) < 0.03 for g in labels)
    assert there(on['unmodelled']) == 1                     # the default, 4σ
    assert there(F.unmodelled_of(on, 3.0)) == there(F.unmodelled_of(on, 4.0)) == 1
    assert there(F.unmodelled_of(on, 5.0)) == 0
    for zz in (3.0, 5.0):
        assert F.unmodelled_of(on, zz) == F.background_of(r, k, d, beam_kev=beams[k], line_z=zz)['unmodelled']


def test_the_fitted_lines_own_si_escapes_are_named_as_escapes_not_elements():
    """The review's Cu probe: Cu Kα 8.048 and Kβ 8.905 keV with 0.6 % Si escapes, beam 9.2 keV, the model covering
    Kα. The Kβ escape (7.165 keV) was labelled "Fe Kβ" and "Dy Lβ1"; it is the escape of the 8.905 keV peak, and the
    Kα escape (6.308 keV) the fitted line's."""
    spec = _gauss_spectrum([(8.048, 2e6), (8.905, 2.6e5), (8.048 - 1.74, 1.2e4), (8.905 - 1.74, 1.56e3)])
    got = F.unmodelled_lines(spec, 5.5, 10.0, beam_kev=9.2, covered=(8.048,))
    near = {round(g['energy'], 1): g for g in got}
    assert 'Fe' not in ' '.join(g['label'] for g in got) and 'Dy' not in ' '.join(g['label'] for g in got), got
    k_b = [g for g in got if abs(g['energy'] - 7.165) < 0.03]
    k_a = [g for g in got if abs(g['energy'] - 6.308) < 0.03]
    assert len(k_b) == 1 and k_b[0]['kind'] == 'escape' and '8.9' in k_b[0]['label'], near
    assert len(k_a) == 1 and k_a[0]['kind'] == 'escape' and 'fitted line' in k_a[0]['label'], near


def test_the_compton_peaks_escape_is_labelled_as_such_on_the_edge_scan():
    """test_scatter.py's edge scan, point 0 (beam 9.539 keV): its peak at 7.65 keV was labelled "Co Kβ / Lu Lα"; it is
    the Compton peak's Si escape (the angle unknown on the sum fit: a band of angles), with no element guessed."""
    _sp, total, beams, _sh, r = _scatter_sum()
    got = F.background_of(r, 0, total[0], beam_kev=beams[0])['unmodelled']
    lo, hi = F._compton_band(beams[0], None)
    there = [g for g in got if g['kind'] == 'compton escape']
    assert len(there) == 1 and lo <= there[0]['energy'] + 1.74 <= hi, got
    assert there[0]['label'].startswith('Si escape of the Compton peak'), got
    assert [g for g in got if g['kind'] in ('element', 'unknown') and abs(g['energy'] - 7.65) < 0.1] == [], got


def test_the_addendum_states_the_labels_thresholds_and_the_scatter_exclusion():
    """The Background plot's Addendum entry repeats unmodelled_lines' thresholds and the scatter's region as the code
    has them (the review's finding 9: it said "within 0.45 keV of the beam"); a changed constant fails here until the
    entry follows it."""
    from lss_core import addendum as A
    A.cached.cache_clear()
    text = ' '.join(A.cached().entries['mca.fit-setup.background-plot'].text.split())
    for want in ('%g σ' % F.LINE_Z, 'within %g keV' % (F.LINE_FWHM_KEV / 2),
                 '%g to %g keV away' % (F.LINE_FWHM_KEV, 2 * F.LINE_FWHM_KEV),
                 'within %g keV of' % F.LINE_TOL_KEV, '± %g keV' % F.COMPTON_TOL_KEV,
                 '%g° to %g°' % F.COMPTON_ANGLES,
                 'from %g keV below the Compton band to %g keV above the beam' % (F.SCATTER_BELOW_KEV,
                                                                               F.SCATTER_ABOVE_KEV)):
        assert want in text, want


def test_an_element_absent_at_the_point_says_so():
    """The review's finding 8: an element with no spectrum at the hottest point read "no fit yet"."""
    from lss_core import mcaelements_fit
    from test_scatter import elements_fit
    spectra, total, beams, shapes, r = _scatter_sum()
    fc = elements_fit(spectra, total, beams, shapes, shape='gauss', scatter='none', beam_kev=None, edge_kev=None,
                      scatter_shapes=None)
    efit = mcaelements_fit.from_fitcore(fc, [1, 2, 3], {e: np.full(len(total), 0.01) for e in (1, 2, 3)}, r)
    got = F.background_of(efit, 5, None, element=1)
    assert got['items'] == [] and got['words'] == [F.ABSENT]
    assert F.background_of(None, 5, None, element=1)['words'] == [F.NO_FIT_YET]
