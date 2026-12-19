"""Fit lines through the one entry of the fit (#739 step 9: the window's move onto ``fitcore.model``'s two halves,
``fit_sum`` then ``fit_rest``; step 9a, pull request #804, added the entry). Every built-in's model is 'two-models',
so the move must change no number: the window's rows, command and per-element rows, and the Experiment layout's
core path, are compared to the bit with the path before the move (``fluorescence.fit_line_series`` with
``Plan.kwargs``, the recommender's ``fit_line_series_recommended``, and ``mcaelements_fit.fit_elements`` with the
sum's result), run on the same plan in the same process. Synthetic data only (the XFNTR series and the
seven-element file of test_fitlines_window)."""
import numpy as np
import pytest

from lss_core import fitlines, mcaelements_fit, mcaelements_store, mcapresets, procjob
from lss_core import progress as pg
from lss_core.fitcore import fluorescence


def _old_sum(plan):
    """The sum as Fit lines fitted it before the move: ``plan.job()``'s core function with ``plan.kwargs()``."""
    kw = {k: v for k, v in plan.kwargs().items() if k != 'live'}
    fn = fluorescence.fit_line_series_recommended if plan.recommended else fluorescence.fit_line_series
    return fn(plan.data, plan.options, **kw)


def _same_rows(got, want):
    a, b = np.asarray(got, float), np.asarray(want, float)
    assert a.shape == b.shape and np.array_equal(a, b, equal_nan=True), (a, b)


def _spy(w):
    """Record each job the window runs in the background: (its name, args, kwargs, result)."""
    seen = []
    real = w.runInBackground

    def run(label, fn, *a, **k):
        out = real(label, fn, *a, **k)
        seen.append((fn.__name__, a, k, out))
        return out
    w.runInBackground = run
    return seen


def _plans(monkeypatch):
    got = []
    real = fitlines.plan

    def plan(*a, **k):
        p = real(*a, **k)
        got.append(p)
        return p
    monkeypatch.setattr(fitlines, 'plan', plan)
    return got


def _window_fit(w, qapp, monkeypatch):
    plans = _plans(monkeypatch)
    seen = _spy(w)
    try:
        w.mcaFitLines()
        qapp.processEvents()
    finally:
        del w.runInBackground
    return plans[-1], seen


@pytest.mark.gui
@pytest.mark.parametrize('recommended', [False, True])
def test_the_windows_fit_lines_through_the_entry_equals_the_fit_before_to_the_bit(window, qapp, tmp_path, recorder,
                                                                                    monkeypatch, recommended):
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    w.setPreference('mca_fit_recommended', recommended)
    plan, seen = _window_fit(w, qapp, monkeypatch)
    assert recorder.exceptions == []
    assert [s[0] for s in seen] == ['fit_line_series_recommended' if recommended else 'fit_line_series']
    assert seen[0][2]['po'] is not None and plan.preset is not None          # through the entry, with the preset
    both = seen[0][3]
    assert both['model'] == 'two-models' and both['main'] == 'sum'           # named at once: no element fitted
    old = _old_sum(plan)
    nums = list(w.mcaLineFits[2])
    out = fitlines.outcome(plan, old, nums, [w.mcaPar[n] for n in nums], w.selectedScanNums)
    _same_rows(w.mcaIntData, out.rows)                                       # every row, to the bit
    assert w.command == out.command
    assert [f.peaks[old['j']].area for f in old['each']] == [f.peaks[both['j']].area for f in both['each']]
    assert [f.area for f in old['xeray']] == [f.area for f in both['xeray']]


@pytest.mark.gui
def test_the_windows_elements_through_the_entry_equal_the_fit_before_to_the_bit(window, qapp, tmp_path, recorder,
                                                                              monkeypatch):
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    plan, seen = _window_fit(w, qapp, monkeypatch)
    assert recorder.exceptions == []
    assert [s[0] for s in seen] == ['fit_line_series', 'fit_elements_job']
    _name, a, k, rest = seen[1]
    spectra, data, options = a
    assert k['sum_result'] is seen[0][3] and rest['main'] == 'sum' and rest['model'] == 'two-models'
    old = _old_sum(plan)
    nums = list(w.mcaLineFits[2])
    pars = [w.mcaPar[n] for n in nums]
    _same_rows(w.mcaIntData, fitlines.outcome(plan, old, nums, pars, w.selectedScanNums).rows)
    efit = mcaelements_fit.fit_elements(spectra, data, options, sum_result=old)
    want = fitlines.elements_rows(efit, nums, pars, pileup=plan.pileup)[1]
    _same_rows(mcaelements_store.long_rows(w.mcaElementsData)[0], mcaelements_store.long_rows(want)[0])
    assert w.mcaElementsData.notes == want.notes


def _xf_plan(tmp_path, preset=None, recommended=False):
    import synth
    from lss_core.experiment import Experiment
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                         line_opts=fitlines.line_options({}), preset=preset, recommended=recommended)


@pytest.mark.parametrize('preset', [None, mcapresets.DEFAULT, mcapresets.TODAY])
def test_the_layouts_run_through_the_entry_equals_the_fit_before_to_the_bit(tmp_path, preset):
    """fitlines.run, the Experiment layout's (and the window's) first half, with no preset and under two built-ins."""
    plan = _xf_plan(tmp_path, mcapresets.built_in(preset) if preset else None)
    both, old = fitlines.run(plan), _old_sum(plan)
    for key in ('j', 'step', 'width_at', 'refused', 'fallback', 'limits', 'width_err', 'noise'):
        assert both[key] == old[key], key
    for f, g in zip(both['each'], old['each']):
        assert [(p.area, p.area_err, p.centre, p.fwhm) for p in f.peaks] == \
            [(p.area, p.area_err, p.centre, p.fwhm) for p in g.peaks]
    assert [(f.area, f.area_err) for f in both['xeray']] == [(f.area, f.area_err) for f in old['xeray']]
    assert fitlines.name_main(both, plan, plan.data)['main'] == 'sum'


def test_the_layouts_elements_through_the_entry_equal_the_fit_before_to_the_bit(tmp_path):
    from test_fitlines_window import _elements_spec
    from lss_core.experiment import Experiment
    spec = _elements_spec(tmp_path)
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    lo = fitlines.line_options({})
    pu = fitlines.pileup_for_result(flu, lo)[0]
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400', line_opts=lo, pileup=pu,
                      preset=mcapresets.built_in(mcapresets.DEFAULT),
                      elements_extra=mcapresets.to_legacy(mcapresets.built_in(mcapresets.DEFAULT))[2])
    spectra, dt = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    both = fitlines.run(p, None, spectra, eo)
    new = fitlines.run_elements(spectra, p.data, eo, both, po=p.engine_options())
    assert both['main'] == 'sum' and both['model'] == 'two-models'
    old = mcaelements_fit.fit_elements(spectra, p.data, eo, sum_result=_old_sum(p))
    frames = list(range(len(pars)))
    a = fitlines.elements_rows(new, frames, pars, pileup=p.pileup)[1]
    b = fitlines.elements_rows(old, frames, pars, pileup=p.pileup)[1]
    _same_rows(mcaelements_store.long_rows(a)[0], mcaelements_store.long_rows(b)[0])
    assert a.notes == b.notes


def test_the_one_model_and_combined_run_through_the_window_s_jobs(tmp_path):
    """'per-element' (the one model) fits the elements in the first half (with the window's own options, the reader's
    gate), and the second half names Combined the main result where two elements or more were fitted; a failure of the
    engine's stage leaves the sum and names the sum's (fitlines.take_main)."""
    from test_fitlines_window import _elements_spec
    from lss_core.experiment import Experiment
    spec = _elements_spec(tmp_path)
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    pre = mcapresets.built_in('gauss')
    pre['fit'] = {'model': 'per-element', 'main': 'combined'}
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                      line_opts=fitlines.line_options({}), preset=pre, elements_extra=mcapresets.to_legacy(pre)[2])
    spectra, dt = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    kw = p.engine_kwargs(spectra=spectra, element_options=eo)
    assert kw['spectra'] is spectra and kw['element_options'] is eo
    both = procjob.fit_line_series(pg.Progress(), p.data, p.options, **kw)
    assert both['model'] == 'per-element' and len(both['elements'].each) == len(spectra)
    rest = procjob.fit_elements_job(pg.Progress(), spectra, p.data, eo, sum_result=both, po=kw['po'], named=True)
    assert rest['main'] == 'combined' and rest['model'] == 'per-element'
    efit = fitlines.take_main(both, rest)
    assert both['main'] == 'combined' and np.isfinite(efit.combined['I']).all()
    assert all(np.isfinite(efit.each[e]['I']).all() for e in spectra)
    lone = procjob.fit_elements_job(pg.Progress(), {}, p.data, eo, sum_result=dict(both, elements=None), po=kw['po'],
                                   named=True)
    assert lone['main'] == 'sum' and any('no element was fitted' in w for w in lone['words'])
