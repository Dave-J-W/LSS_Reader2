"""Rows made under every model, and Combined's, are scripted and remade (LSS_Reader2 #809 item 2).

Before, a recipe's ``flu.fit_lines(...)`` fitted as 'two-models' with the sum's rows, so rows made under Model
'per-element' or 'fit-lines', and Combined's rows, had no recipe (``fitlines.remake_refusal``) and Live did not remake
them. Their recipe now carries the preset as the call's ``preset=`` keyword (and ``elements=True`` on
``exp.fluorescence`` where the elements were fitted), and ``FluorescenceResult.fit_lines`` runs the one entry as the
window and the Experiment layout run it. Under 'two-models' with the sum's rows (every built-in) the recipe is as
before, its '# preset:' comment included. The data are the public synthetic seven-element series of the Fit lines
window's tests."""
import ast
import copy

import numpy as np
import pytest

from lss_core import fitlines, live, mcapresets
from lss_core.experiment import Experiment
from lss_core.fitcore import presets as fit_presets


@pytest.fixture(scope='module')
def spec(tmp_path_factory):
    from test_fitlines_window import _elements_spec
    return _elements_spec(tmp_path_factory.mktemp('elements'))


def _preset(model, main, base=None):
    p = mcapresets.built_in(base or mcapresets.DEFAULT)
    p['fit'] = {'model': model, 'main': main}
    return p


def _made(exp, scans, pre, combined, elements=True, recommended=False):
    """Fit lines' rows as the Experiment layout makes them (expgui.fluo: its plan, the one entry's two halves through
    fitlines' jobs, its beams), and Combined's in place of the sum's as the window makes them (``combined``).
    Returns (lines_fit, rows, the entry's result)."""
    flu = exp.fluorescence(scans, elements=elements)
    sp = exp.spectra(scans)
    pars = [p for _s, _n, _d, p in sp]
    beams = fitlines.pars_beams(pars, [exp.scans[s].parameters.get('Wavelength') for s, _n, _d, _p in sp],
                                [d for _s, _n, d, _p in sp], [s for s, _n, _d, _p in sp])
    lo = fitlines.line_options({})
    pu = fitlines.pileup_for_result(flu, lo)[0]
    plan = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='4600:5400', line_opts=lo,
                         preset=pre, elements_extra=mcapresets.to_legacy(pre)[2], pileup=pu, recommended=recommended)
    inputs = fitlines.elements_inputs(flu)
    eo = fitlines.elements_options(plan, inputs[1], beams) if inputs is not None else None
    if inputs is not None and plan.fits_elements_first():
        both = fitlines.run(plan, None, inputs[0], eo)
    else:
        both = fitlines.run(plan)
    frames = list(range(len(pars)))
    oc = fitlines.outcome(plan, both, frames, pars, scans)
    rows = oc.rows
    if inputs is not None:
        efit = fitlines.run_elements(inputs[0], plan.data, eo, both, po=plan.engine_options())
        if combined:
            assert both['main'] == 'combined'
            rows = fitlines.main_rows(rows, fitlines.elements_rows(efit, frames, pars, pileup=plan.pileup)[1])
    else:
        fitlines.name_main(both, plan, plan.data)
    return oc.lines_fit, rows, both


@pytest.mark.parametrize('model,main,combined', [('per-element', 'sum', False), ('fit-lines', 'sum', False),
                                                 ('per-element', 'combined', False),
                                                 ('per-element', 'combined', True), ('fit-lines', 'combined', True),
                                                 ('two-models', 'combined', True)])
def test_rows_made_under_each_model_remake_from_their_recipe_to_the_bit(spec, model, main, combined):
    """The rows of each model, the sum's or Combined's (and the sum's where Combined is asked: the layout's), with the
    pile-up correction on (the synthetic files are the seven-element detector's), remade by Live from their recipe,
    equal to the bit; the remade result names the preset and the result its rows hold."""
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    pre = _preset(model, main)
    lf, rows, both = _made(exp, scans, pre, combined)
    assert lf.get('pileup') and lf.get('elements') is (True if model != 'two-models' else None)
    assert fitlines.remake_refusal(lf, combined) == ''
    recipe = fitlines.fluorescence_recipe(scans, {}, lf, combined)
    assert 'elements=True' in recipe and '# preset:' not in recipe and '\n    preset={' in recipe
    assert ('sum_rows=True' in recipe) == (main == 'combined' and not combined)
    call, res, used, _pts = live.remake(recipe, scans, Experiment(spec))
    assert np.array_equal(np.asarray(res.rows, float), np.asarray(rows, float), equal_nan=True)
    assert res.preset == mcapresets.validate(pre)[0] == live.recipe_preset(recipe)
    assert res.elements_fit is not None and res.lines['model'] == model
    assert res.main == (fitlines.main_line(both, 'combined' if combined else 'sum') if main == 'combined' else '')


def test_without_the_elements_the_recipe_does_not_make_them(spec):
    """Under 'per-element' with the elements not fitted (the layout's Elements off), the recipe writes no
    elements=True and its remake fits the sum alone, as the rows were made."""
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    lf, rows, _both = _made(exp, scans, _preset('per-element', 'sum'), False, elements=False)
    assert 'elements' not in lf
    recipe = fitlines.fluorescence_recipe(scans, {}, lf)
    assert 'elements=True' not in recipe and 'preset={' in recipe
    _call, res, _used, _pts = live.remake(recipe, scans, Experiment(spec))
    assert np.array_equal(np.asarray(res.rows, float), np.asarray(rows, float), equal_nan=True)
    assert res.elements is None and len(res.lines['elements'].each) == 0


def test_the_two_models_sum_recipe_is_as_before():
    """Every built-in ('two-models', the sum's rows): the '# preset:' comment, no preset= keyword, no elements=True;
    so too Combined asked with the sum's rows (the layout's, or the window's where the elements did not come)."""
    lf = dict(options=fitlines.DEFAULT_OPTIONS, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True)
    for pre in (mcapresets.built_in(mcapresets.DEFAULT), _preset('two-models', 'combined')):
        text = fitlines.fluorescence_recipe([1, 2], {}, dict(lf, preset=pre, elements=True))
        assert '# preset: {' in text and 'preset=' not in text.replace('# preset:', '')
        assert 'elements=True' not in text and 'sum_rows' not in text
        assert not fitlines.engine_route(pre)
    assert fitlines.engine_route(_preset('two-models', 'combined'), combined=True)


def _awkward():
    """A preset under the one entry whose floats are not short decimals (0.1 + 0.2, 1/3): a repr that rounded them
    would show here."""
    p = _preset('per-element', 'combined')
    p['line']['pull_centre_ev'] = 0.1 + 0.2
    p['line']['fwhm_bounds_kev'] = [1.0 / 3.0, 0.5]
    q = mcapresets.validate(p)[0]
    assert q['line']['pull_centre_ev'] == 0.1 + 0.2 and q['line']['fwhm_bounds_kev'][0] == 1.0 / 3.0
    return p


@pytest.mark.parametrize('pre', [_awkward()] + [dict(copy.deepcopy(b), fit={'model': m, 'main': 'combined'})
                                                for b in fit_presets.BUILT_IN for m in ('per-element', 'fit-lines')],
                         ids=lambda p: '%s-%s' % (p['meta'].get('id'), p['fit']['model']))
def test_the_preset_literal_runs_back_to_the_same_validated_dict(pre):
    """gui man's condition on #809 item 2: the preset= literal is written sorted and wrapped, and the recipe text,
    run (ast) or parsed (live.parse, live.recipe_preset), gives back the same validated dict, every float to the bit."""
    want = mcapresets.validate(pre)[0]
    lit = fitlines.preset_literal(pre)
    assert ast.literal_eval(lit) == want
    lines = lit.splitlines()
    assert len(lines) > 1 and max(len(fitlines.PRESET_INDENT + t) for t in lines) <= 125
    def keys_sorted(d):                     # literal_eval keeps the text's order: every dict's keys sorted
        return list(d) == sorted(d) and all(keys_sorted(v) for v in d.values() if isinstance(v, dict))
    assert keys_sorted(ast.literal_eval(lit))
    lf = dict(options=fitlines.DEFAULT_OPTIONS, poisson=True, detector_width=None, noise_kev=0.12,
              strip_escapes=True, preset=pre, elements=True)
    recipe = fitlines.fluorescence_recipe([1, 2], {}, lf)
    assert live.parse(recipe).lines['preset'] == want == live.recipe_preset(recipe)    # floats compared exactly
    # a remade version's own recipe (live.with_scans: ast.unparse, which drops comments) keeps the keyword
    assert live.recipe_preset(live.with_scans(recipe, [1, 2, 3])) == want


def test_the_method_chosen_from_the_conditions_keeps_its_refusal(spec):
    """gui man's condition: what is still not remade keeps remake_refusal's words. Through the one entry the
    recommender's choice is not remade (its recipe holds the chosen method, not the plan it chose from); elsewhere
    there is no refusal. fit_lines refuses the recommender's keywords there."""
    per = _preset('fit-lines', 'sum')
    assert fitlines.remake_refusal({'preset': per}) == ''
    assert fitlines.remake_refusal({'preset': per, 'recommended': True}) == \
        "scripts can't remake the method chosen from the conditions under the 'fit-lines' model yet"
    two = _preset('two-models', 'combined')
    assert fitlines.remake_refusal({'preset': two, 'recommended': True}) == ''
    assert fitlines.remake_refusal({'preset': two, 'recommended': True}, combined=True) == \
        "scripts can't remake the method chosen from the conditions under Combined yet"
    assert fitlines.remake_refusal({'preset': mcapresets.built_in(mcapresets.DEFAULT), 'recommended': True}) == ''
    assert fitlines.remake_refusal({}) == '' and fitlines.remake_refusal(None) == ''
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    lf, _rows, _both = _made(exp, scans, per, False, recommended=True)
    assert lf['recommended'] is True and fitlines.remake_refusal(lf) != ''
    flu = exp.fluorescence(scans, elements=True)
    with pytest.raises(ValueError, match='method chosen from the conditions'):
        flu.fit_lines(lf['options'], credible=False, preset=per)


def test_the_elements_beams_are_the_layouts_and_follow_a_selection(spec):
    """fluorescence(elements=True) keeps each point's beam as the Experiment layout reads it (fitlines.pars_beams),
    which the scatter held takes; select keeps them with their points."""
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans, elements=True)
    sp = exp.spectra(scans)
    want = fitlines.pars_beams([p for *_x, p in sp], [exp.scans[s].parameters.get('Wavelength') for s, *_x in sp],
                               [d for _s, _n, d, _p in sp], [s for s, *_x in sp])
    assert np.array_equal(np.asarray(flu.elements['beams'], float), np.asarray(want, float), equal_nan=True)
    flu.select([2, 0])
    assert flu.elements['beams'] == [want[2], want[0]]
    assert exp.fluorescence(scans).elements is None
