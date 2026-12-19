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


# ---- the main result: the rows and the files follow fit.main (#736's A, #739 step 9) --------------------------------

def _export(w, tmp_path, monkeypatch, name='run'):
    from PyQt5.QtWidgets import QFileDialog
    out = str(tmp_path / name)
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: (out, '')))
    w.mcaSaveIntData()
    with open(out + '_flu.txt') as f:
        return f.read().splitlines()


def _saved(w):
    got = []
    w.saveToWorkbook = lambda kind, items, **k: got.append((kind, items)) or []
    try:
        w.saveMcaToWorkbook()
    finally:
        del w.saveToWorkbook
    return [it for kind, items in got if kind == 'fluorescence' for it in items]


def test_the_files_line_names_the_main_result():
    from lss_core.fitcore import presets as P
    assert fitlines.main_line(None) == '' and fitlines.main_line({'each': []}) == ''
    assert fitlines.main_line({'main': 'sum'}) == "main result: " + P.MAINS['sum']
    words = ["something else", "the main result: Combined asked, but only one element was fitted, so the sum's fit "
                               "is the scan's"]
    assert fitlines.main_line({'main': 'sum', 'main_asked': 'combined', 'words': words}) == (
        "main result: the sum's fit (Combined asked, but only one element was fitted, so the sum's fit is the scan's)")
    # the review's M2 (deliberate): the files say what was written, plainly, not the choice's label
    assert fitlines.main_line({'main': 'combined'}) == "main result: Combined (the elements' fits added)"
    # S1 of the review: what was written, and why Combined (asked) was not
    assert fitlines.main_line({'main': 'combined', 'main_asked': 'combined'}, 'sum', 'stopped') == (
        "main result: the sum's fit (Combined asked, but the per-element fits were stopped)")
    assert fitlines.main_line({'main_asked': 'sum'}, 'sum') == "main result: " + P.MAINS['sum']


@pytest.mark.gui
def test_the_default_export_names_the_sum_and_keeps_its_rows(window, qapp, tmp_path, recorder, monkeypatch):
    """The default (every built-in: 'two-models', the sum the main result): the rows are the sum's, as before (the
    tests above), and _flu.txt and the workbook's 'fluorescence' item name it; one 'fluorescence' item, as before."""
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    lines = _export(w, tmp_path, monkeypatch)
    assert lines[0].startswith('#Flu Fit lines') and lines[1].startswith('#preset: ')
    assert lines[2] == "#main result: the sum's fit" and not lines[3].startswith('#')
    items = _saved(w)
    assert len(items) == 1 and items[0]['settings']['main'] == "main result: the sum's fit"
    assert items[0]['recipe']                                   # the sum's rows are scripted, as before
    assert recorder.exceptions == []


@pytest.mark.gui
def test_combined_as_the_main_result_takes_the_rows_and_keeps_the_sums(window, qapp, tmp_path, recorder,
                                                                       monkeypatch):
    """A preset whose main result is Combined (no longer greyed since #739 step 9): after the elements, the result
    rows take Combined's I and dI (XeRay's beside), _flu.txt and the workbook name it, and the sum's rows are kept and
    saved beside (both always saved). Both are scripted (#809 item 2; before, Combined's rows had no recipe): Combined's
    recipe carries the preset and makes the elements, and Live remakes its rows to the bit."""
    import copy
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': 'two-models', 'main': 'combined'}
    w.mcaPresetApply(p)
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    d = w.mcaElementsData
    assert d is not None and w.mcaMainCombined and w.mcaMainResult['main'] == 'combined'
    rows, sums = np.asarray(w.mcaIntData, float), np.asarray(w.mcaSumRows, float)
    assert np.array_equal(rows[:, 3], d.combined_I, equal_nan=True)
    assert np.array_equal(rows[:, 4], d.combined_dI, equal_nan=True)
    assert np.array_equal(rows[:, [0, 1, 2, 5, 6]], sums[:, [0, 1, 2, 5, 6]], equal_nan=True)
    assert not np.array_equal(rows[:, 3], sums[:, 3])
    assert w.mcaElementsPaired() is d                               # the elements still go with these rows
    lines = _export(w, tmp_path, monkeypatch)
    assert lines[2] == "#main result: Combined (the elements' fits added)"
    with open(str(tmp_path / 'run') + '_flu_xeray.txt') as f:              # the review's M2: says where each is
        assert "the _flu.txt beside it holds Combined; the reader's fit of the sum is in run_sum_flu.txt" in f.readline()
    main, beside = _saved(w)
    assert main['settings']['main'].startswith('main result: Combined')
    assert '\n    preset={' in main['recipe'] and 'elements=True' in main['recipe']
    assert np.array_equal(main['data'][:, 3], d.combined_I, equal_nan=True)
    assert 'not the main result' in beside['label'] and beside['recipe']
    assert 'preset=' not in beside['recipe'].replace('# preset:', '') and 'elements=True' not in beside['recipe']
    assert np.array_equal(beside['data'], sums, equal_nan=True)
    res = _remade(w, main['recipe'])
    assert np.array_equal(np.asarray(res.rows, float), rows, equal_nan=True)
    assert res.main == "main result: Combined (the elements' fits added)"
    res = _remade(w, beside['recipe'])                              # the sum's, as before
    assert np.array_equal(np.asarray(res.rows, float), sums, equal_nan=True)
    w.mcaSumAll()                                                   # new rows: no main result named
    assert not w.mcaMainCombined and w.mcaMainLine() == ''
    assert recorder.exceptions == []


@pytest.mark.gui
def test_combined_asked_with_one_element_names_the_sum_and_says_why(window, qapp, tmp_path, recorder, monkeypatch):
    import copy
    from test_fitlines_window import _open_xf
    w = _open_xf(window, qapp, tmp_path)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': 'two-models', 'main': 'combined'}
    w.mcaPresetApply(p)
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert not w.mcaMainCombined and w.mcaMainResult['main'] == 'sum'
    lines = _export(w, tmp_path, monkeypatch)
    assert lines[2] == ("#main result: the sum's fit (Combined asked, but no element was fitted, so the sum's fit is "
                        "the scan's)")
    assert recorder.exceptions == []


# ---- the fix round of the review (B1 ...) ----------------------------------------------------------------------------

def _elements_plan(tmp_path, preset_id=None, fit=None):
    from test_fitlines_window import _elements_spec
    from lss_core.experiment import Experiment
    spec = _elements_spec(tmp_path)
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    pre = mcapresets.built_in(preset_id or mcapresets.DEFAULT)
    if fit:
        pre['fit'] = dict(fit)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                      line_opts=fitlines.line_options({}), preset=pre, elements_extra=mcapresets.to_legacy(pre)[2])
    spectra, dt = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    return p, spectra, eo


def test_the_elements_job_never_writes_into_the_sum_result_it_is_given(tmp_path):
    """B1 of the review: the second half (mcaelements_fit.fit_rest) handed the caller's sum result to model.fit_rest,
    which wrote the elements and the main result into it; a second call on the same sum (the previews' refit after an
    edit, worker processes off) then returned the first call's elements. Each call now fits on its own copy."""
    import copy
    p, spectra, eo = _elements_plan(tmp_path)
    both = fitlines.run(p)
    keys = sorted(both)
    first = procjob.fit_elements_job(pg.Progress(), spectra, p.data, eo, sum_result=both)
    assert sorted(both) == keys and both.get('elements') is None and 'main' not in both
    other = copy.deepcopy(eo)
    pre = copy.deepcopy(other['preset'])
    pre['line']['step']['on'] = not pre['line']['step']['on']
    other['preset'] = pre
    again = procjob.fit_elements_job(pg.Progress(), spectra, p.data, other, sum_result=both)
    fresh = procjob.fit_elements_job(pg.Progress(), spectra, p.data, other, sum_result=fitlines.run(p))
    assert np.array_equal(again.combined['I'], fresh.combined['I'])
    assert not np.array_equal(again.combined['I'], first.combined['I'])
    assert sorted(both) == keys


def test_rows_of_another_model_are_scripted_but_the_recommenders_choice_says_why(tmp_path):
    """B2 of the review: rows of Model 'per-element' or 'fit-lines' (selectable since step 9) were scripted and remade
    by Live as Fit lines' two-models sum, another method, and were refused a recipe until scripts could remake the
    model. Since #809 item 2 a recipe remakes them through the one entry (tests/test_fit_lines_preset_recipe.py), so
    there is no refusal; the method chosen from the conditions there keeps one, and says why (fitlines.remake_refusal).
    The default keeps its recipe."""
    p, spectra, eo = _elements_plan(tmp_path, fit={'model': 'per-element', 'main': 'sum'})
    assert fitlines.remake_refusal({'preset': p.preset}) == ''
    assert fitlines.remake_refusal({'preset': p.preset, 'recommended': True}) == \
        "scripts can't remake the method chosen from the conditions under the 'per-element' model yet"
    assert fitlines.remake_refusal({'preset': mcapresets.built_in(mcapresets.DEFAULT)}) == ''
    assert fitlines.remake_refusal({}) == '' and fitlines.remake_refusal(None) == ''


def _remade(w, recipe):
    from lss_core import live
    from lss_core.experiment import Experiment
    return live.remake(recipe, w.mcaSumScript[0], Experiment(w.specFileName))[1]


@pytest.mark.gui
def test_the_windows_rows_of_another_model_remake_from_their_recipe(window, qapp, tmp_path, recorder):
    """#809 item 2 (before, B2 of the review: no recipe, and Fit lines said so): the window's rows under 'per-element'
    are scripted, the preset as the recipe's preset= keyword and the elements made (elements=True), saved with that
    recipe, and Live remakes them to the bit."""
    import copy
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': 'per-element', 'main': 'sum'}
    w.mcaPresetApply(p)
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    recipe = w.recipe(w.fluorescenceScript)
    assert '\n    preset={' in recipe and 'elements=True' in recipe and '# preset:' not in recipe
    assert not any("can't remake" in str(m) for m in recorder.messages)
    res = _remade(w, recipe)
    assert np.array_equal(np.asarray(res.rows, float), np.asarray(w.mcaIntData, float), equal_nan=True)
    assert res.preset == mcapresets.validate(w.mcaLinesFit['preset'])[0]
    items = _saved(w)
    assert items and items[0]['recipe'] == recipe
    assert recorder.exceptions == []


def test_the_layouts_rows_of_another_model_are_saved_with_a_recipe_that_remakes_them(qapp, recorder, tmp_path):
    """#809 item 2 (before, B2 of the review: saved without a recipe): the Experiment layout's rows under 'per-element'
    are saved with their recipe, the preset as its preset= keyword and the elements made where the layout fitted
    them, and Live remakes the rows to the bit."""
    from lss_core import live
    from lss_core.experiment import Experiment
    from test_expgui_fluo import _reduce_page, _window
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        pre = mcapresets.built_in(mcapresets.DEFAULT)
        pre['fit'] = {'model': 'per-element', 'main': 'sum'}
        m.settings['preset'] = pre
        m.settings['elements_extra'] = mcapresets.to_legacy(pre)[2]
        _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
        r = m.result
        assert r.outcome is not None and r.no_remake == ''
        assert not any("can't remake" in t for t, _lv in r.notices)
        items = m.items()
        assert items and items[0][0] == 'fluorescence'
        recipe = items[0][1]['recipe']
        assert '\n    preset={' in recipe and ('elements=True' in recipe) == bool(r.flu.elements)
        _call, res, _used, _pts = live.remake(recipe, r.scans, Experiment(spec))
        assert np.array_equal(np.asarray(res.rows, float), np.asarray(r.flu.rows, float), equal_nan=True)
    finally:
        w.close()
    assert recorder.exceptions == []


def _combined_window(window, qapp, tmp_path):
    import copy
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    p = copy.deepcopy(w.mcaPreset)
    p['fit'] = {'model': 'two-models', 'main': 'combined'}
    w.mcaPresetApply(p)
    return w


def _fit_with_elements_job(w, qapp, instead):
    """Fit lines with the elements' job replaced by ``instead(real, label, fn, a, k)``."""
    real = w.runInBackground

    def run(label, fn, *a, **k):
        if fn.__name__ == 'fit_elements_job':
            return instead(real, label, fn, a, k)
        return real(label, fn, *a, **k)
    w.runInBackground = run
    try:
        w.mcaFitLines()
        qapp.processEvents()
    finally:
        del w.runInBackground


@pytest.mark.gui
@pytest.mark.parametrize('path', ['stopped', 'failed', 'dropped', 'process failed'])
def test_the_main_result_line_names_what_was_written_when_the_elements_do_not_come(window, qapp, tmp_path, recorder,
                                                                                    monkeypatch, path):
    """S1 of the review: under Main result Combined the files' line said Combined although the elements' result was
    dropped (the rows the sum's), and said nothing after a Stop or a failure. It now names what was written: the
    sum's, and why Combined is not."""
    from lss_core.fitcore import elements as FE
    w = _combined_window(window, qapp, tmp_path)

    def instead(real, label, fn, a, k):
        if path == 'stopped':
            raise pg.Cancelled()
        if path == 'process failed':
            raise procjob.JobFailed('a test')
        out = real(label, fn, *a, **k)
        if path == 'dropped':
            w.mcaIntData = [list(r) for r in w.mcaIntData]      # a merge while the elements ran
        return out
    if path == 'failed':
        fit = FE.fit_elements

        def boom(spectra, *a, **k):
            if spectra:
                raise RuntimeError('a test')
            return fit(spectra, *a, **k)
        monkeypatch.setattr(FE, 'fit_elements', boom)
    _fit_with_elements_job(w, qapp, instead)
    assert recorder.exceptions == []
    assert not w.mcaMainCombined and w.mcaElementsData is None
    why = {'stopped': 'the per-element fits were stopped', 'failed': 'the per-element fits failed',
           'process failed': 'the per-element fits failed',
           'dropped': 'the per-element fits were dropped (the rows changed meanwhile)'}[path]
    assert w.mcaMainLine() == "main result: the sum's fit (Combined asked, but %s)" % why


@pytest.mark.gui
def test_after_a_combined_save_the_shown_result_is_combined(window, qapp, tmp_path, recorder):
    """S2 of the review: the sum's rows, saved beside Combined, became the workbook's shown 'fluorescence' result, so
    Live remade and showed the sum in Combined's place. The beside item is marked and never the shown one."""
    from lss_core import workbook as workbookmod
    w = _combined_window(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    assert w.mcaMainCombined
    w.saveMcaToWorkbook()
    wb = workbookmod.Workbook(w.workbookPath())
    saved = {r['id']: r for r in wb.results('fluorescence')}
    shown = saved[w.shownResults['fluorescence']]
    assert 'not the main result' not in str(shown['label'])
    beside = [r for r in saved.values() if 'not the main result' in str(r['label'])]
    assert len(beside) == 1
    assert not w.isShownItem('fluorescence', dict(settings=dict(beside=True)))
    assert w.isShownItem('fluorescence', dict(settings=dict(command='x')))
    assert recorder.exceptions == []


def _rows_of(path):
    return np.loadtxt(path, comments='#', ndmin=2)


@pytest.mark.gui
def test_under_combined_the_export_writes_the_sums_rows_and_companions_too(window, qapp, tmp_path, recorder,
                                                                         monkeypatch):
    """S3 of the review: under Combined, the main result, no exported file held the sum's rows, nor its limits,
    width error and pile-up factors (their error from tau). They now go to <name>_sum_flu.txt and its companions
    (<name>_sum_flu_width.txt, _pileup, _limits where they apply), as the sum gets them by default; the default's
    file set does not change (the next test)."""
    import glob
    import os
    w = _combined_window(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    assert w.mcaMainCombined
    _export(w, tmp_path, monkeypatch)
    stem = str(tmp_path / 'run')
    sums = np.asarray(w.mcaSumRows, float)
    got = _rows_of(stem + '_sum_flu.txt')
    assert np.allclose(got[:, 1], sums[:, 3], rtol=1e-12) and np.allclose(got[:, 2], sums[:, 4], rtol=1e-12)
    with open(stem + '_sum_flu.txt') as f:
        head = [ln for ln in f.read().splitlines() if ln.startswith('#')]
    assert any(ln.startswith("#result: the sum's fit, beside the main result") for ln in head)
    names = {os.path.basename(p) for p in glob.glob(stem + '_sum_flu*.txt')}
    assert w.mcaLineWidthErr and w.mcaLinePileup is not None          # the seven-element Xspress3X file: both apply
    assert names == {'run_sum_flu.txt', 'run_sum_flu_width.txt', 'run_sum_flu_pileup.txt'}
    assert any('run_sum_flu.txt' in str(m) for m in recorder.messages)
    assert recorder.exceptions == []


@pytest.mark.gui
def test_the_default_export_writes_no_sum_file(window, qapp, tmp_path, recorder, monkeypatch):
    import glob
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    _export(w, tmp_path, monkeypatch)
    assert not glob.glob(str(tmp_path / 'run_sum*'))
    assert recorder.exceptions == []


@pytest.mark.parametrize('main', ['combined', 'sum'])
def test_the_layout_under_combined_says_it_writes_the_sum(qapp, recorder, tmp_path, main):
    """S5 of the review: the Experiment layout accepted Main result Combined (no longer greyed) and silently wrote the
    sum's rows. It still writes the sum's (a fix, not the feature), now with the '#main result:' line saying so and
    why, and a notice; under the default nothing changes."""
    import os
    from test_expgui_fluo import _reduce_page, _window
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    w = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = w.models['fluorescence']
        pre = mcapresets.built_in(mcapresets.DEFAULT)
        pre['fit'] = {'model': 'two-models', 'main': main}
        m.settings['preset'] = pre
        m.settings['elements_extra'] = mcapresets.to_legacy(pre)[2]
        page = _reduce_page(qapp, w, m, sorted(m.exp.scans), '4600:5400')
        r = m.result
        assert r.outcome is not None and r.elements is not None
        paths = page.export_to(str(tmp_path / 'export' / 'e'))
        flu = [p for p in paths if p.endswith(os.sep + 'e_flu.txt') or p.endswith('/e_flu.txt')][0]
        with open(flu) as f:
            head = [ln for ln in f.read().splitlines() if ln.startswith('#')]
        said = [ln for ln in head if ln.startswith('#main result:')]
        if main == 'combined':
            assert said == ["#main result: the sum's fit (Combined asked, but the Experiment layout writes the sum's "
                            "rows; Combined is written by the main window's Fit lines)"]
            assert any("Combined is written by the main window's Fit lines" in t for t, _lv in r.notices)
            assert np.array_equal(np.asarray(r.flu.rows, float)[:, 3], np.asarray(r.outcome.rows, float)[:, 3],
                                  equal_nan=True)                  # the sum's rows, as before
        else:
            assert said == [] and len(head) == 2                    # the default's header as before
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_previews_keys_and_refits_follow_the_model(tmp_path):
    """S6 of the review: the previews filed the engine's sum (Model 'per-element') under Fit lines' key, and an
    element-only edit then started the elements' job on that sum, which only named the main result and returned the
    old engine elements. The sum's key now holds the preset's fit section and, under the engine, every row the elements
    read but the point-level ones (#809 item 3, a deliberate change of this test: an element-only edit moves the
    sum's key, test_fitpreview_engine.py, so the engine's sum and its elements are always the settings now, and
    fitpreview.elements_sum hands them on, not fitted again; before, it stripped the elements, as 'two-models', and
    the job refitted them). The two-models job still refits for new settings."""
    from lss_core import fitpreview as FP
    two, spectra, eo = _elements_plan(tmp_path)
    one = _elements_plan(tmp_path, fit={'model': 'per-element', 'main': 'sum'})[0]
    comb = _elements_plan(tmp_path, fit={'model': 'two-models', 'main': 'combined'})[0]
    keys = {FP.plan_key(p, 'd') for p in (two, one, comb)}
    assert len(keys) == 3
    both = procjob.fit_line_series(pg.Progress(), one.data, one.options,
                                   **one.engine_kwargs(spectra=spectra, element_options=eo))
    assert both['model'] == 'per-element' and both['elements'] is not None
    assert FP.elements_sum(both) is both                                     # the engine's elements, handed on
    ready = dict(both, elements=None, model='two-models')                    # a two-models sum: refitted
    import copy
    other = copy.deepcopy(eo)
    other['preset'] = copy.deepcopy(other['preset'])
    other['preset']['line']['step']['on'] = not other['preset']['line']['step']['on']
    a = procjob.fit_elements_job(pg.Progress(), spectra, one.data, eo, sum_result=ready)
    b = procjob.fit_elements_job(pg.Progress(), spectra, one.data, other, sum_result=ready)
    assert not np.array_equal(a.combined['I'], b.combined['I'])              # refitted for the new settings


def test_the_recommended_notice_only_where_the_elements_differ_in_method():
    """M2 of the review: ELEMENTS_RECOMMENDED says the sum and Combined differ in method; under another model the
    recommender runs the engine for both, so it is not said."""
    assert fitlines.elements_recommended_notice({'model': 'two-models'}) == fitlines.ELEMENTS_RECOMMENDED
    assert fitlines.elements_recommended_notice({}) == fitlines.ELEMENTS_RECOMMENDED
    assert fitlines.elements_recommended_notice({'model': 'per-element'}) == ''


@pytest.mark.gui
def test_save_says_why_the_sums_rows_are_not_beside_after_an_edit(window, qapp, tmp_path, recorder):
    """M3 of the review: after a merge or a deleted row the sum's rows no longer pair with Combined's, and Save left
    them out without a word. It says so now."""
    w = _combined_window(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    assert len(_saved(w)) == 2
    w.mcaIntData = [list(r) for r in w.mcaIntData][:-1]                  # a row deleted
    seen = len(recorder.messages)
    items = _saved(w)
    assert len(items) == 1
    assert any("the sum's rows are not saved beside Combined" in str(m) for m in recorder.messages[seen:])
    assert recorder.exceptions == []


@pytest.mark.gui
def test_one_fit_lines_builds_the_entrys_options_once(window, qapp, tmp_path, recorder, monkeypatch):
    """M4 of the review: Plan.engine_options ran presets.to_options three times per Fit lines (the first half's
    keywords, the elements' po, the main result named); it is made once per plan and handed on."""
    from test_fitlines_window import _open_elements
    w = _open_elements(window, qapp, tmp_path)
    plan, seen = _window_fit(w, qapp, monkeypatch)
    assert recorder.exceptions == []
    assert plan.engine_options() is plan.engine_options()
    assert seen[0][2]['po'] is seen[1][2]['po'] is plan.engine_options()


def test_the_fallback_notice_and_the_limits_label_say_what_the_engine_does():
    """#805's list (the labels the engine made untrue; #805 is step 9b of #739, Fit lines on the one engine): with
    the Fallback off the number is the unchecked fit, and a line outside the box is read at the asked energy, so
    the Messages pane no longer says "absent / not credible" for them; the Limits row no longer says "refused"."""
    from lss_core.fitcore import elements, presets
    off = fitlines.fallback_words(elements.UNCHECKED + ": no line in the sum; the line as the sum's fit found it")
    assert 'unchecked fit' in off and 'absent' not in off and "detector's width" not in off
    box = fitlines.fallback_words(fluorescence.OUTSIDE_BOX % (9.0, 5.6, 7.2) + '; the fallback')
    assert 'outside the box' in box and 'not credible' not in box
    assert 'absent' in fitlines.fallback_words('no line in the sum (a test)')
    assert 'not credible' in fitlines.fallback_words('the line is 3 detector widths wide')
    row = next(o for o in presets.OPTIONS if o.path == 'statistics.limits')
    assert 'refused' not in row.label and 'not used' in row.label
