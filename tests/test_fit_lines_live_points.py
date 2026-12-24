"""#743 (drawing Fit lines' results as they come): each point of Fit lines as its job makes it (fitlines.LivePoint,
emitted by procjob's two jobs with ``live``) is the landed result's point to the bit. That is the sum's row of
``fitlines.outcome``, each element's and Combined's row of ``fitlines.elements_rows``' ElementsData, and the main
rows where Combined is the main result. It is tested under 'two-models' (the elements in the second job) and
'per-element' (in the first), with the pile-up correction and without, in a thread and in a process. Synthetic data
only (test_fitlines_window's seven-element file)."""
import dataclasses
import pickle

import numpy as np
import pytest

from lss_core import fitlines, mcapresets, procjob
from lss_core import progress as pg
from lss_core.experiment import Experiment


def _plan(tmp_path, model, pileup=True):
    """The window's plan of the seven-element file under ``model``, Combined asked as the main result; with
    ``pileup`` the default correction (the file is the seven-element Xspress3X's), else none."""
    from test_fitlines_window import _elements_spec
    exp = Experiment(_elements_spec(tmp_path))
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    lo = fitlines.line_options({})
    pu = fitlines.pileup_for_result(flu, lo)[0] if pileup else None
    assert (pu is not None) == pileup
    pre = mcapresets.built_in(mcapresets.DEFAULT)
    pre['fit'] = {'model': model, 'main': 'combined'}
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400', line_opts=lo, pileup=pu,
                      preset=pre, elements_extra=mcapresets.to_legacy(pre)[2])
    spectra, dt = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(p, dt, fitlines.pars_beams(pars))
    return p, spectra, eo, pars


def _points(partials):
    """{k: LivePoint} of a job's partials, each point once."""
    got = {}
    for item in partials:
        if item[0] == 'point':
            assert item[1] not in got and item[2].k == item[1]
            got[item[1]] = item[2]
    return got


def _in_thread(fn, args, kwargs):
    prog = pg.Progress()
    return fn(prog, *args, **kwargs), list(prog.partials)


def _in_process(fn, args, kwargs):
    t = procjob.ProcessTask(fn, args, kwargs, label='Fit lines', track=False)
    return t.get(300), list(t.partials)


def _both_jobs(p, spectra, eo, run):
    """The window's two jobs, live, through ``run(fn, args, kwargs) -> (result, partials)``."""
    kw = p.engine_kwargs(live=True, spectra=spectra, element_options=eo)
    assert kw['live'] and kw['pileup'] is p.pileup
    both, first = run(procjob.fit_line_series, (p.data, p.options), kw)
    rest, second = run(procjob.fit_elements_job, (spectra, p.data, eo),
                       dict(sum_result=both, po=kw['po'], named=True, live=True, pileup=p.pileup))
    return both, _points(first), rest, _points(second)


def _check(p, spectra, eo, pars, both, first, rest, second, model):
    n = len(pars)
    frames = list(range(n))
    out = fitlines.outcome(p, both, frames, pars, [1])
    plain = procjob.fit_line_series(pg.Progress(), p.data, p.options,
                                    **p.engine_kwargs(spectra=spectra, element_options=eo))
    want = np.asarray(fitlines.outcome(p, plain, frames, pars, [1]).rows, float)
    assert np.array_equal(np.asarray(out.rows, float), want, equal_nan=True)   # the result does not depend on live
    assert sorted(first) == frames                       # every point of the sum, once
    for k, row in enumerate(out.rows):
        assert first[k].stage == 'sum' and first[k].fit is not None
        assert np.array_equal(np.array(first[k].sum, float), np.array(row[3:7], float), equal_nan=True), k
    efit = fitlines.take_main(both, rest)
    edata = fitlines.elements_rows(efit, frames, pars, pileup=p.pileup)[1]
    els = second if model == 'two-models' else first     # the job that fitted the elements
    other = first if model == 'two-models' else second
    assert sorted(els) == frames and all(other[k].each is None for k in other)
    if model != 'two-models':
        assert second == {}                              # the second job fits nothing more there
    for k in frames:
        lp = els[k]
        assert sorted(lp.each) == list(edata.elements)
        for e in edata.elements:
            assert np.array_equal(np.array(lp.each[e], float),
                                  np.array([edata.each[e]['I'][k], edata.each[e]['dI'][k]], float),
                                  equal_nan=True), (k, e)
            assert lp.words[e] == efit.flags[e]['words'][k], (k, e)
            assert np.array_equal(np.array(lp.cost, float), np.array(efit.flags[e]['summing_cost'][k], float),
                                  equal_nan=True), (k, e)
        assert np.array_equal(np.array(lp.combined, float), np.array([edata.combined_I[k], edata.combined_dI[k]]),
                              equal_nan=True), k
        assert np.array_equal(np.array(lp.total, float), np.array([edata.total_I[k], edata.total_dI[k]]),
                              equal_nan=True), k
    assert both['main'] == 'combined'                    # asked, and seven elements fitted
    main = fitlines.main_rows(out.rows, edata)
    for k in frames:
        assert np.array_equal(np.array(main[k][3:5], float), np.array(els[k].combined, float), equal_nan=True), k


@pytest.mark.parametrize('pileup', [True, False], ids=['pile-up', 'no pile-up'])
@pytest.mark.parametrize('model', ['two-models', 'per-element'])
def test_each_live_point_is_the_landed_point_to_the_bit(tmp_path, model, pileup):
    p, spectra, eo, pars = _plan(tmp_path, model, pileup)
    both, first, rest, second = _both_jobs(p, spectra, eo, _in_thread)
    _check(p, spectra, eo, pars, both, first, rest, second, model)


@pytest.fixture
def no_spare():
    procjob.stop()
    yield
    procjob.stop()


@pytest.mark.parametrize('model', ['two-models', 'per-element'])
def test_in_a_process_the_points_are_the_threads(tmp_path, model, no_spare):
    """The same jobs in processes of their own (worker processes on): the points pickle, and are the same numbers."""
    p, spectra, eo, pars = _plan(tmp_path, model, True)
    both, first, rest, second = _both_jobs(p, spectra, eo, _in_process)
    _check(p, spectra, eo, pars, both, first, rest, second, model)
    _b, tfirst, _r, tsecond = _both_jobs(p, spectra, eo, _in_thread)
    for mine, theirs in ((first, tfirst), (second, tsecond)):
        assert sorted(mine) == sorted(theirs)
        for k in mine:
            a, b = mine[k], theirs[k]
            assert (a.sum is None) == (b.sum is None)
            assert a.sum is None or np.array_equal(np.array(a.sum), np.array(b.sum), equal_nan=True)
            assert a.combined is None or np.array_equal(np.array(a.combined), np.array(b.combined), equal_nan=True)


def test_a_live_point_pickles_with_its_fits(tmp_path):
    p, spectra, eo, _pars = _plan(tmp_path, 'per-element', True)
    _both, first, _rest, _second = _both_jobs(p, spectra, eo, _in_thread)
    lp = first[0]
    again = pickle.loads(pickle.dumps(lp))
    assert again.k == 0 and again.sum == lp.sum and again.combined == lp.combined
    assert sorted(again.results) == sorted(lp.results) and again.fit.peaks[0].area == lp.fit.peaks[0].area


def test_the_recommended_fit_is_live_with_the_pileup_and_its_numbers_do_not_depend_on_it(tmp_path):
    """(d), the owner's m743d (2026-12-20; #743 (d)): the method chosen from the conditions is drawn live too, each
    method tried announced, and its points corrected with the plan's pile-up as the landing corrects them. This test
    held the opposite until (d) was built (nothing live, no pile-up passed). The result is the same to the bit with
    and without live, and the last method's points are the landed rows' intensities to the bit (their errors are
    the method's error scale times at the landing)."""
    p, spectra, eo, pars = _plan(tmp_path, 'two-models', True)
    rec = dataclasses.replace(p, recommended=True)
    kw = rec.engine_kwargs(live=True, spectra=spectra, element_options=eo)
    assert kw['live'] is True and kw['pileup'] is rec.pileup and kw['recommend'] is True
    assert 'pileup' not in p.engine_kwargs(live=False)
    both, partials = _in_thread(rec.job(), (rec.data, rec.options), kw)
    plain = rec.job()(pg.Progress(), rec.data, rec.options,
                      **rec.engine_kwargs(live=False, spectra=spectra, element_options=eo))
    frames = list(range(len(pars)))
    out = np.asarray(fitlines.outcome(rec, both, frames, pars, [1]).rows, float)
    want = np.asarray(fitlines.outcome(rec, plain, frames, pars, [1]).rows, float)
    assert np.array_equal(out, want, equal_nan=True)             # the result does not depend on live
    tries = [i for i, item in enumerate(partials) if item[0] == 'method']
    assert tries and tries[0] == 0 and [partials[i][1] for i in tries] == list(range(1, len(tries) + 1))
    last = _points(partials[tries[-1]:])
    assert sorted(last) == frames
    for k in frames:
        assert last[k].stage == 'sum' and last[k].sum[0] == out[k][3], k
