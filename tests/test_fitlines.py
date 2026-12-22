"""lss_core.fitlines, Fit lines' orchestration without Qt (#399 part 2): the decisions before the fit, the fit in a
process (here a thread: LSS_READER_PROCESSES=0), the rows, command and notices after it, on synthetic spectra."""
import dataclasses

import numpy as np
import pytest

import synth
from lss_core import fitlines, procjob, progress as progressmod
from lss_core.experiment import Experiment
from lss_core.fitcore import peaks


def _xf(tmp_path):
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return exp, scans, flu, pars


def test_escape_key_and_tables():
    assert fitlines.escape_key(True) == 'strip' and fitlines.escape_key(False) == 'none'
    assert fitlines.escape_key('auto') == 'auto' and fitlines.escape_key('nonsense') == 'strip'
    assert fitlines.WIDTHS == {'auto': None, 'detector': True, 'sum': False}
    assert fitlines.ESCAPES == {'none': False, 'strip': True, 'auto': 'auto', 'fit': 'fit'}


def test_line_options_from_preferences():
    lo = fitlines.line_options({})
    assert lo['width'] == 'auto' and lo['detector_width'] is None and lo['noise_kev'] == 0.12
    assert fitlines.line_options({'mca_line_options': {'detector_width': True}})['width'] == 'detector'
    assert fitlines.line_options({'mca_line_options': {'width': 'odd'}})['width'] == 'auto'
    assert fitlines.poisson({}) is True and fitlines.poisson({'mca_fit_data_weights': True}) is False
    assert fitlines.noise_set(lo) is False


def test_options_from_saved_reads_old_ev():
    o, said = fitlines.options_from_saved({'centres': [6400.0]}, fitlines.DEFAULT_OPTIONS)
    assert o.centres == (6.4,) and 'read as eV' in said
    o, said = fitlines.options_from_saved({'centres': [6.4], 'x_units': 'keV'}, fitlines.DEFAULT_OPTIONS)
    assert o.centres == (6.4,) and said == ''


def test_experiment_type():
    assert fitlines.experiment_type([{'Q': [0, 0, 0.01]}])[0] == 'single_spectrum'
    kind, why = fitlines.experiment_type([{'Q': [0, 0, q]} for q in (0.01, 0.02, 0.03)])
    assert kind == 'xfntr' and 'XFNTR' in why
    assert fitlines.experiment_type([{'Q': [0, 0, 0.01]}] * 3)[0] == 'time_series'
    assert fitlines.experiment_type([{}, {}])[0] == 'time_series'


def test_beam_energy():
    assert fitlines.beam_energy([10.0, None], []) == (10.0, '#Energy of the first selected spectrum')
    kev, words = fitlines.beam_energy([None], [(3, 1.0)])
    assert kev == pytest.approx(12.398, rel=1e-3) and words == 'from the wavelength of scan 3'
    assert fitlines.beam_energy([None], [(3, None)]) == (None, '')


def test_plan_refuses_different_axes():
    a = np.column_stack([np.linspace(1, 10, 50), np.ones(50), np.ones(50)])
    b = a.copy()
    b[:, 0] += 0.5
    with pytest.raises(fitlines.Refused, match='different energy axes'):
        fitlines.plan([a, b], [{}, {}], fitlines.DEFAULT_OPTIONS)


def test_plan_reads_the_typed_range_and_drops_a_centre_outside(tmp_path):
    _exp, _scans, flu, pars = _xf(tmp_path)
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, centres=(9.0,))
    p = fitlines.plan(flu.spectra, pars, o, typed_range='5600:7200', line_opts=fitlines.line_options({}))
    assert p.options.x_range == (5.6, 7.2) and p.options.centres == ()
    assert any('outside the Range 5600:7200 eV' in t for t, _lvl in p.notices)
    assert p.job() is procjob.fit_line_series
    assert p.kwargs(live=True)['live'] is True


def test_run_and_outcome_equal_the_core_fit_lines(tmp_path):
    exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    out = fitlines.outcome(p, both, list(range(len(pars))), pars, scans)
    ref = exp.fluorescence(scans)
    ref.fit_lines(**{k: v for k, v in out.lines_fit.items() if k in fitlines.FIT_LINES_KEYS})
    np.testing.assert_allclose(np.asarray(out.rows, float), np.asarray(ref.rows, float), rtol=1e-10)
    assert out.command.startswith('Flu Fit lines, scans=[%s]' % ', '.join(str(n) for n in scans))
    assert out.empty == '' and out.notices[-1][0].startswith('Fit lines, %d spectra' % len(pars))
    flu.take_lines(both)
    np.testing.assert_allclose(np.asarray(flu.rows, float), np.asarray(out.rows, float), rtol=1e-12)


def test_a_xeray_failure_names_its_reason_in_the_notice(tmp_path, monkeypatch):
    """#694: every XeRay fit failed in one CI shard, and the notice gave only their count, so the log could not say
    why. XeRay's message now names the exception, and the notice gives the first failure's message."""
    import scipy.optimize

    def refuse(*_a, **_k):
        raise np.linalg.LinAlgError('SVD did not converge')
    monkeypatch.setattr(scipy.optimize, 'least_squares', refuse)       # xeray_fit imports it when it runs
    exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    assert [f.message for f in both['xeray']] == ['the fit failed (LinAlgError: SVD did not converge)'] * len(pars)
    out = fitlines.outcome(p, both, list(range(len(pars))), pars, scans)
    assert ('XeRay beside it, %d of its fits failed (the first: the fit failed (LinAlgError: SVD did not '
            'converge)).' % len(pars)) in out.notices[-1][0]


def test_run_stops_when_cancelled(tmp_path):
    _exp, _scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    prog = progressmod.Progress('Fit lines', track=False)
    prog.cancel()
    with pytest.raises(progressmod.Cancelled):
        fitlines.run(p, prog)


def test_failure_texts(tmp_path):
    _exp, _scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200')
    assert fitlines.failure_text(p, procjob.JobFailed('boom')).startswith(
        'Fit lines: the fitting process failed (boom)')
    assert fitlines.failure_text(p, ValueError('no line\nmore')) == \
        'Fit lines: no fit in the range 5600:7200 (no line). Is the line inside the Range (eV)?'


def test_recipe_line_and_recipe_remake(tmp_path):
    from lss_core import live
    exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    out = fitlines.outcome(p, fitlines.run(p), list(range(len(pars))), pars, scans)
    line = fitlines.recipe_line(out.lines_fit)
    assert line.startswith('flu.fit_lines(peaks.FitOptions(') and line.endswith(')\n')
    recipe = fitlines.fluorescence_recipe(scans, dict(errors=None, absfac=None, monitor_gain=True), out.lines_fit)
    _call, res, used, _pts = live.remake(recipe, scans, exp)
    np.testing.assert_allclose(np.asarray(res.rows, float), np.asarray(out.rows, float), rtol=1e-10)


def test_fluorescence_keywords_as_the_window_and_every_one():
    from lss_core.errors import as_model, script_kw
    e = script_kw(as_model(None))
    assert fitlines.fluorescence_keywords((5.6, 7.2)) == ['window=(5.6, 7.2)', e, 'monitor_gain=False']
    assert fitlines.fluorescence_keywords((5.6, 7.2), monitor=None, gain='photons', channels=[1, 2]) == \
        ['window=(5.6, 7.2)', 'monitor=None', e, 'per_photon=True', 'channels=[1, 2]']
    assert fitlines.fluorescence_keywords((5.6, 7.2), gain=True, every=True) == \
        ['window=(5.6, 7.2)', "monitor='Monc'", e, 'absfac=None', 'monitor_gain=True']


def _elements(tmp_path):
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return spec, exp, scans, flu, pars


def test_elements_after_the_sum(tmp_path):
    from lss_core import mcaelements_store
    spec, exp, scans, flu, pars = _elements(tmp_path)
    spectra, dt = fitlines.elements_inputs(flu)
    assert sorted(spectra) == list(flu.elements['numbers']) and all(len(v) == len(pars) for v in spectra.values())
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    efit = fitlines.run_elements(spectra, p.data, fitlines.elements_options(p, dt), both)
    total, d, notice = fitlines.elements_rows(efit, list(range(len(pars))), pars)
    assert notice == '' and d is not None and list(d.frame) == [1, 2, 3]
    d.key = fitlines.elements_key(spec, scans, flu)
    item = fitlines.elements_item(d, scans, 'Flu Fit lines, scans=[1]')
    assert item['label'].startswith('Flu Fit lines, scans=[1] -- per-element fits of')
    assert item['recipe'].startswith('# per-element fits of') and item['settings']['key']['scans'] == scans
    arr, cols = mcaelements_store.long_rows(d)
    np.testing.assert_array_equal(item['data'], arr)


def test_elements_inputs_none_for_one_element(tmp_path):
    _exp, _scans, flu, _pars = _xf(tmp_path)
    assert fitlines.elements_inputs(flu) is None


def test_check_state_from_the_core(tmp_path):
    _exp, scans, flu, pars = _xf(tmp_path)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                      line_opts=fitlines.line_options({}))
    both = fitlines.run(p)
    out = fitlines.outcome(p, both, list(range(len(pars))), pars, scans)
    strip = fitlines.check_strip(out.lines_fit, True)
    from lss_core.fitcore import fluorescence, xrf_lines
    st = fitlines.check_base(p.data, list(range(len(pars))), [q[1] for q in out.rows], scans, beam_kev=10.0,
                             strip=strip)
    spectra = st['spectra']
    assert st['labels'][0] == '1 Qz=%.4f' % out.rows[0][1] and st['xlabel'] == 'Energy (eV)'
    # M10 of part 2's final review: the beam's markers, the elastic and its Si escape
    assert st['markers'] == [(10.0, 'elastic'), (xrf_lines.escape_kev(10.0), 'elastic esc')]

    def partner(pl, half, fw, c):
        return fitlines.partner_areas(p.data, pl, half, fw, c, out.lines_fit, fitlines.DEFAULT_OPTIONS)
    st = fitlines.check_fits(st, out.each, out.j, out.rows, 1, 0.3, partner)
    assert st['rows']['xname'] == 'qz' and len(st['rows']['net']) == len(pars)
    assert st['view'][0] < st['view'][1]
    main = out.each[0].peaks[out.j]
    assert [m[1] for m in st['markers'][:4]] == ['elastic', 'elastic esc', 'line', 'line esc']
    assert st['view'][1] >= 10.0 + 0.3                                  # the elastic in view
    # the partner line's ratio: its areas over the line's, each spectrum, with their errors in quadrature
    pl = fluorescence.partner_line(main.centre)
    assert pl is not None and st['partner']['partner'] == pl['partner']
    a2, e2 = partner(pl, 0.3, main.fwhm, main.centre)
    a1 = np.array([f.peaks[out.j].area for f in out.each])
    e1 = np.array([f.peaks[out.j].area_err for f in out.each])
    np.testing.assert_allclose(st['partner']['ratio'], a2 / a1, rtol=1e-12)
    np.testing.assert_allclose(st['partner']['ratio_err'], np.abs(a2 / a1) * np.hypot(e2 / a2, e1 / a1), rtol=1e-12)
    assert len(st['partner']['ratio']) == len(pars) and np.all(np.isfinite(st['partner']['ratio']))
    assert (pl['partner_kev'], pl['partner']) in st['markers']
    fitlines.check_x(st, out.rows, 0)
    assert st['rows']['xname'] == 'frame' and list(st['rows']['x']) == [r[0] for r in out.rows]
    empty = fitlines.check_fits(fitlines.check_base(spectra, [0], [0.01], scans[:1]), None, None, [], 1)
    assert empty['partner_why'].startswith('run Fit lines')


def test_plan_keeps_elements_extra(tmp_path):
    from lss_core import mcapresets
    _exp, _scans, flu, pars = _xf(tmp_path)
    lopt = fitlines.line_options({})
    p0 = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200', line_opts=lopt)
    assert p0.elements_extra == {}
    base = fitlines.elements_options(p0, {})
    assert 'background' not in base and 'prior_kev' not in base and 'fwhm_bounds' not in base
    held = mcapresets.built_in('gauss')
    held['background']['source'] = 'held'
    extra = mcapresets.to_legacy(mcapresets.validate(held)[0])[2]
    assert list(extra) == ['preset'] and extra['preset']['background']['source'] == 'held'   # #636: the preset whole
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200', line_opts=lopt,
                      elements_extra=extra)
    assert p.elements_extra == extra
    eo = fitlines.elements_options(p, {})
    assert eo['preset'] == extra['preset'] and eo['preset']['background']['source'] == 'held'
    assert {k: v for k, v in eo.items() if k not in extra} == base


def test_the_elements_command_names_extras_only_when_not_default():
    from lss_core import mcapresets
    from lss_core.fitcore import elements as FE
    d = type('D', (), dict(method='fitbench', elements=[1, 2], notes={}))()
    default = mcapresets.to_legacy(mcapresets.built_in('gauss'))[2]
    assert fitlines.elements_extra_words(default) == ''
    assert fitlines.elements_extra_words(mcapresets.to_legacy(mcapresets.built_in(mcapresets.DEFAULT))[2]) == ''
    assert fitlines.elements_extra_words({}) == ''
    scale = mcapresets.built_in('gauss')
    scale['background']['source'] = 'scale'
    assert fitlines.elements_extra_words(mcapresets.to_legacy(scale)[2]) == 'background: scale'
    # a script's own keys, as before presets
    w = fitlines.elements_extra_words(dict(background='scale', prior_kev=(0.02, 0.02), fwhm_bounds=(0.04, 0.4)))
    assert w == 'background: scale, pulls 20/20 eV, FWHM 40-400 eV'
    assert FE.ElementsOptions().background == default['preset']['background']['source']
    # #636, fix round 1 (I1): the parts in which the preset differs from its built-in (mcapresets.edits), the line
    # and the scatter too, joined by '; '; as coded in fa51f25f only the background, terms, pulls and bounds were named
    q = mcapresets.built_in('gauss')
    q['background'].update(source='scale', terms=['constant', 'curvature'])
    q['line'].update(pull_centre_ev=20.0, pull_fwhm_ev=0.0, fwhm_bounds_kev=[0.04, 0.4])
    assert fitlines.elements_extra_words(mcapresets.to_legacy(q)[2]) == (
        'background: scale; terms: constant, curvature; pulls: 20/none eV; FWHM bounds: 40-400 eV')
    q['line'].update(pull_centre_ev=0.0)
    assert 'pulls: none' in fitlines.elements_extra_words(mcapresets.to_legacy(q)[2])
    assert fitlines.elements_command('Flu', d, mcapresets.to_legacy(q)[2]).endswith(
        'pulls: none; FWHM bounds: 40-400 eV)')
    ts = mcapresets.built_in('tail-scatter')
    ts['background']['scatter']['compton'] = False
    ts['line']['tail']['held'] = False
    extra = mcapresets.to_legacy(ts)[2]
    assert fitlines.elements_extra_words(extra) == 'tail free; scatter: elastic only'
    assert fitlines.elements_command('Flu', d, extra) == (
        'Flu -- per-element fits of elements 1,2 (method: fitbench; tail free; scatter: elastic only)')
    rate = mcapresets.to_legacy(mcapresets.built_in('tail-scatter-rate'))[2]
    assert fitlines.elements_extra_words(rate) == ''                       # an unedited built-in


def test_elements_item_settings_carry_the_preset(tmp_path):
    """#636: the per-element item's settings hold the preset in full when one is given, and nothing extra without."""
    from lss_core import mcapresets
    spec, exp, scans, flu, pars = _elements(tmp_path)
    spectra, dt = fitlines.elements_inputs(flu)
    p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400',
                      line_opts=fitlines.line_options({}), preset=mcapresets.built_in('gauss'))
    assert mcapresets.same(p.preset, mcapresets.built_in('gauss'))
    both = fitlines.run(p)
    efit = fitlines.run_elements(spectra, p.data, fitlines.elements_options(p, dt), both)
    total, d, notice = fitlines.elements_rows(efit, list(range(len(pars))), pars)
    d.key = fitlines.elements_key(spec, scans, flu)
    item = fitlines.elements_item(d, scans, 'Flu Fit lines, scans=[1]', preset=p.preset)
    assert item['settings']['preset'] == p.preset
    assert mcapresets.from_json(mcapresets.to_json(item['settings']['preset'])) == p.preset
    assert 'preset' not in fitlines.elements_item(d, scans, 'Flu Fit lines, scans=[1]')['settings']


def test_the_command_and_recipe_name_the_preset_only_when_there_is_one(tmp_path):
    """#636: with a preset the command ends with its summary (and what the reader left out), the recipe has a comment
    line before the call, and lines_fit has 'preset' without joining the keywords fit_lines takes; without one,
    both are as before."""
    from lss_core import mcapresets
    _exp, scans, flu, pars = _xf(tmp_path)
    lopt = fitlines.line_options({})
    assert 'preset' not in fitlines.FIT_LINES_KEYS
    made = {}
    edited = mcapresets.built_in('tail-scatter')
    edited['background']['scatter']['compton'] = False
    for name, pre in (('none', None), ('gauss', mcapresets.built_in('gauss')),
                      ('rate', mcapresets.built_in('tail-scatter-rate')), ('edited', edited)):
        p = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200', line_opts=lopt,
                          preset=pre)
        made[name] = fitlines.outcome(p, fitlines.run(p), list(range(len(pars))), pars, scans)
    assert 'preset' not in made['none'].lines_fit and 'preset' not in made['none'].command
    assert not fitlines.recipe_line(made['none'].lines_fit).startswith('#')
    assert made['gauss'].command == made['none'].command + ", preset 'gauss'"
    # the preset in full, but width law C's switch only where the law can act (#739; main man, 2026-12-21): this
    # one-detector set has no rates and the default width, so its record is the built-in without width.rate_law
    want = mcapresets.built_in('gauss')
    assert want['width'].pop('rate_law') is True
    assert made['gauss'].lines_fit['preset'] == want
    assert made['rate'].command.endswith(')')
    assert "preset 'tail-scatter-rate' (left out: the rate blur" in made['rate'].command
    # fix round 1 (I1): an edited built-in names what differs from it, per element
    assert made['edited'].command == (made['none'].command +
                                      ", preset 'tail-scatter' (per element: scatter: elastic only)")
    line = fitlines.recipe_line(made['gauss'].lines_fit)
    assert line.startswith('# preset: {') and line.count(chr(10)) == 2
    bare = {k: v for k, v in made['gauss'].lines_fit.items() if k != 'preset'}
    assert line.split(chr(10), 1)[1] == fitlines.recipe_line(bare)
    assert set(fitlines.FIT_LINES_KEYS) <= set(made['gauss'].lines_fit)
