"""#809 item 3: the Fit setup tab's previews take the model in force (``lss_core.fitpreview``). Under 'per-element' and
'fit-lines' the Sum is the one engine's (#739 step 9): the previews fit the series as the window does
(``sum_job``), refit a point of the Sum as the engine fits it there (``sum_held``, ``refit_sum``: the result's Sum at
that point to the bit, the spec's invariant), hand the engine's elements on without fitting them again
(``elements_sum``) and draw the Sum's Background from the engine's record. Under 'two-models' nothing changes.
Synthetic data only: test_fitlines_window's three-element file."""
import pickle
import warnings

import numpy as np
import pytest

from lss_core import fitlines, fitpreview as F, mcapresets, procjob
from lss_core import progress as pg

warnings.filterwarnings('ignore', category=RuntimeWarning)


def _setup(tmp_path, model='per-element', main='combined', base='gauss', **rows):
    from test_fitlines_window import _elements_spec
    from lss_core.experiment import Experiment
    exp = Experiment(_elements_spec(tmp_path))
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    pre = mcapresets.built_in(base)
    pre['fit'] = {'model': model, 'main': main}
    for path, value in rows.items():
        from lss_core.fitcore import presets as P
        P.set_path(pre, path.replace('__', '.'), value)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                      line_opts=fitlines.line_options({}), preset=pre, elements_extra=mcapresets.to_legacy(pre)[2])
    spectra, dt = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    return p, spectra, eo


def _run(job):
    fn, args, kw = job
    return fn(pg.Progress(), *args, **kw)


@pytest.mark.parametrize('model', ['per-element', 'fit-lines'])
def test_under_the_engine_a_points_refit_of_the_sum_is_the_results_sum_there_to_the_bit(tmp_path, model):
    p, spectra, eo = _setup(tmp_path, model)
    job = F.sum_job(p, spectra, eo)
    assert job[2] == p.engine_kwargs(spectra=spectra, element_options=eo)      # the window's first half
    both = _run(job)
    assert both['model'] == model and both['elements'] is not None
    held = F.sum_held(both, p.fit['poisson'])
    assert 'engine' in held and pickle.loads(pickle.dumps(held))['j'] == both['j']     # to the worker processes
    j = both['j']
    for k in range(len(p.data)):
        r = F.refit_sum((1, k, p.data[k], held))
        f = both['each'][k]
        assert (r['area'], r['d_area']) == (f.peaks[j].area, f.peaks[j].area_err), k
        assert r['fit'].peaks[0].centre == f.peaks[j].centre and r['fit'].peaks[0].fwhm == f.peaks[j].fwhm


def test_under_two_models_the_previews_fit_and_refit_the_sum_as_before(tmp_path):
    p, spectra, eo = _setup(tmp_path, 'two-models', 'sum')
    assert F.sum_job(p, spectra, eo) == (p.job(), (p.data, p.options), p.kwargs())
    both = _run(F.sum_job(p, spectra, eo))
    held = F.sum_held(both, True)
    assert held == F.held_from(both, True)
    for k in range(len(p.data)):
        a = F.refit_sum((1, k, p.data[k], held))
        b = F.refit_point((1, k, p.data[k], held))
        assert (a['area'], a['d_area'], a['words']) == (b['area'], b['d_area'], b['words'])
    assert F.elements_sum(both) is not both and F.elements_sum(both)['model'] == 'two-models'


def test_the_sums_key_holds_the_elements_rows_under_the_engine_only(tmp_path):
    # the line's step: a row the per-element fit reads; under 'two-models' the Sum (Fit lines) does not read it
    a, _s, _e = _setup(tmp_path / 'a', 'per-element')
    b, _s, _e = _setup(tmp_path / 'b', 'per-element', line__step__on=True)
    assert F.plan_key(a, 'd') != F.plan_key(b, 'd')
    c, _s, _e = _setup(tmp_path / 'c', 'two-models', 'sum')
    d, _s, _e = _setup(tmp_path / 'd', 'two-models', 'sum', line__step__on=True)
    assert F.plan_key(c, 'd') == F.plan_key(d, 'd')


def test_a_point_level_edit_keeps_the_sums_key_and_the_refit_applies_it(tmp_path):
    """The pull's share is a point-level row: the series is not fitted again for it (the key stays); each point's refit
    of the Sum applies it, and equals what the engine fits there with it, to the bit."""
    a, spectra, eo = _setup(tmp_path / 'a', 'per-element')
    b, _s, eo_b = _setup(tmp_path / 'b', 'per-element', line__pull_share=0.3)
    assert F.plan_key(a, 'd') == F.plan_key(b, 'd')
    first, second = _run(F.sum_job(a, spectra, eo)), _run(F.sum_job(b, spectra, eo_b))
    now = second['elements'].options
    assert now.pull_share != first['elements'].options.pull_share
    held = F.sum_held(first)
    j = second['j']
    for k in range(len(a.data)):
        r = F.refit_sum((1, k, a.data[k], held, now))
        f = second['each'][k]
        assert (r['area'], r['d_area']) == (f.peaks[j].area, f.peaks[j].area_err), k


def test_the_engines_elements_are_handed_on_not_fitted_again(tmp_path):
    p, spectra, eo = _setup(tmp_path, 'per-element')
    both = _run(F.sum_job(p, spectra, eo))
    assert F.elements_sum(both) is both
    rest = procjob.fit_elements_job(pg.Progress(), spectra, p.data, eo, sum_result=F.elements_sum(both),
                                    po=p.engine_options(), named=True)
    efit = rest['elements']
    fc = both['elements']
    els = sorted(spectra)
    for i, e in enumerate(els):                   # the window's ElementsFit is the engine's run, converted
        assert [r.peaks[0].area for r in efit.each[e]['results']] == [r.peaks[0].area for r in fc.each[i]]


def test_the_sums_background_under_the_engine_draws_the_engines_record(tmp_path):
    p, spectra, eo = _setup(tmp_path, 'per-element', base='tail-scatter')
    both = _run(F.sum_job(p, spectra, eo))
    rest = procjob.fit_elements_job(pg.Progress(), spectra, p.data, eo, sum_result=F.elements_sum(both),
                                    po=p.engine_options(), named=True)
    k = len(p.data) - 1
    beam = fitlines.pars_beams([{'Energy': 10.0}])[0]
    got = F.background_of(both, k, p.data[k], beam_kev=beam)
    want = F.background_of(rest['elements'], k, p.data[k], element=None)
    assert got['items'] and got['source'] == 'series'
    assert [it['name'] for it in got['items']] == [it['name'] for it in want['items']]
    for a, b in zip(got['items'], want['items']):
        assert np.array_equal(a['y'], b['y'], equal_nan=True), a['name']
    one = F.refit_sum((1, k, p.data[k], F.sum_held(both)))
    via = F.background_of(both, k, p.data[k], refit=one)
    assert via['source'] == 'refit' and np.array_equal(via['total'], got['total'], equal_nan=True)


@pytest.mark.gui
@pytest.mark.parametrize('model', ['per-element', 'fit-lines'])
def test_the_panels_under_the_engine_show_the_engines_sum_at_each_point(qapp, recorder, model):
    """Through the panels (views/fitpreviews.py): the series fitted as the window's first half under the model in
    force, and each panel's Sum the result's there, to the bit."""
    from lss_core.fitcore import presets as P
    from test_fitpreview_views import ABOVE, BELOW, _view, make_series
    from test_scatter import edge_scan
    spectra, total, beams, _, _ = edge_scan(below=BELOW, above=ABOVE)
    pre = P.built_in('gauss')
    pre['fit'] = {'model': model, 'main': 'sum'}
    v = _view()
    v.set_settings(pre, at_once=True)
    v.set_series(make_series((spectra, total, list(beams))), 'energy-edge')
    assert v.wait_idle(60)
    result, held = v.sum_fit()
    assert result['model'] == model and 'engine' in held and v.calls == ['fit_line_series']
    for p in v.panel_widgets():
        fit = result['each'][p.point]
        assert p.result['area'] == fit.peaks[result['j']].area and p.result['d_area'] == fit.peaks[result['j']].area_err
        assert np.array_equal(p.result['model'][1], fit.model(p.result['model'][0]))
    assert recorder.exceptions == []


def test_under_fit_lines_the_element_refits_take_the_series_own_options(tmp_path):
    """gui man's finding after #809 item 3: under 'fit-lines' (rung 0) the element refits were handed the preset's
    per-element options, which rung 0 never reads (its options come from the sum section); they are now the series'
    own (None). Under 'per-element' they are the window's, made as the fit makes them."""
    from lss_core import mcaelements_fit
    p, spectra, eo = _setup(tmp_path, 'fit-lines', 'sum')
    both = _run(F.sum_job(p, spectra, eo))
    assert F.element_point_options(p, spectra, p.data, eo, both) is None
    q, spectra, eo = _setup(tmp_path, 'per-element', 'sum')
    both = _run(F.sum_job(q, spectra, eo))
    got = F.element_point_options(q, spectra, q.data, eo, both)
    assert F.same_options(got, mcaelements_fit.elements_options_of(spectra, q.data, eo, both))


@pytest.mark.gui
@pytest.mark.parametrize('rows', [{}, {'line.pull_centre_ev': 25.0, 'line.pull_share': 0.2,
                                       'line.fwhm_bounds_kev': [0.05, 0.4]}], ids=['defaults', 'edited'])
def test_under_fit_lines_each_element_panel_is_the_engines_fit_there_to_the_bit(qapp, recorder, rows):
    """Through the panels: under 'fit-lines' each element's panel is the element's fit at that point as the window's
    second half gives it, to the bit, with the preset's point-level rows at their defaults or saved otherwise (rung 0
    reads none of them). Before, fit_point refused the preset's per-element options they were handed, so an element's
    refits never landed and its panels kept the Sum's fit (here about 2.5 times one element's area)."""
    from lss_core.fitcore import presets as P
    from test_fitpreview_views import ABOVE, BELOW, _view, make_series
    from test_scatter import edge_scan
    spectra, total, beams, _, _ = edge_scan(below=BELOW, above=ABOVE)
    pre = P.built_in('gauss')
    pre['fit'] = {'model': 'fit-lines', 'main': 'sum'}
    for path, value in rows.items():
        P.set_path(pre, path, value)
    v = _view()
    v.set_settings(pre, at_once=True)
    v.set_series(make_series((spectra, total, list(beams))), 'energy-edge')
    assert v.wait_idle(60)
    result, _held = v.sum_fit()
    s = v.series()
    els = sorted(s.elements)
    plan = v._now['plan']
    eopts = s.element_inputs()[1](plan)
    v.set_fitted(result, plan, s)                      # as Fit lines hands its run over: the Sum, then the elements
    efit = procjob.fit_elements_job(pg.Progress(), s.element_inputs()[0], s.data, eopts,
                                    sum_result=F.elements_sum(result))
    v.set_fitted_elements(efit, eopts)
    assert v.wait_idle(60) and [c[1] for c in v.element_choices()][1:] == els
    for e in els[:2]:
        v.set_choice(e)
        assert v.wait_idle(60) and v.choice() == e
        for w in v.panel_widgets():
            k = w.point
            assert w.result['area'] == efit.each[e]['area'][k], (e, k)
            fit = efit.each[e]['results'][k]
            assert np.array_equal(w.result['model'][1], fit.model(w.result['model'][0]))
    assert v.calls == ['fit_line_series']               # the engine's elements, handed on, never fitted again
    assert recorder.exceptions == []
