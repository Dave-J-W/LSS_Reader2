"""Width law C's switch, "Line width follows the count rate" (LSS_Reader2 #739; the owner, 2026-12-21: "Just make it
optional, and on by default it seems to generally improve").

On, the default: wherever a fit holds a line's width (the fallback, the line test's expected width, the family's
groups' width ratio, the width 'detector', one spectrum's detector model) it holds the law in the count rate. Off:
every one of them is held as before the law, the detector's width at the noise as it is (0.12 keV by default), no
rate term, and the width 'detector' on a series the detector's, not the series' own. The preset's row
'width.rate_law' sets it; the recipe names `width_law=True` only where the switch is on and the law can move the fit,
so a recipe without it (saved before the law, or with the switch off) is remade with every width as before it."""
import copy
import dataclasses

import numpy as np
import pytest

from lss_core import fitlines
from lss_core.experiment import Experiment
from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as F
from lss_core.fitcore import presets
from test_fit_elements_presets import CENTRE, OPT
from test_width_law import RATES, drawn, fit, held

OLD = F.detector_fwhm(CENTRE, 0.12)          # the width held before the law: the detector's at the default noise


@pytest.fixture(scope='module')
def series():
    return drawn()


@pytest.fixture(scope='module')
def weak():
    """A weak line the line test refuses (the fallback), drawn by the law at its default level, 0.090 keV."""
    return drawn(area=3000.0, n0=F.NOISE_KEV_MULTI)


def areas(r):
    return np.array([c['area'] for c in r.combined])


# ---- the preset's row

def _preset(on=True):
    p = copy.deepcopy(presets.built_in('gauss'))
    p.setdefault('width', {})['rate_law'] = on
    return p


def test_the_switch_is_a_width_row_on_by_default_acting_on_both_fits():
    row = next(o for o in presets.OPTIONS if o.path == 'width.rate_law')
    assert (row.kind, row.default, row.label, row.tab, row.tier, row.acts_on, row.status) == \
        ('flag', True, 'Line width follows the count rate', 'width', 'main', 'both', None)
    for on in (True, False):
        po = presets.to_options(_preset(on))
        assert po.extra['width_law'] is on and po.elements.width_law is on


def test_a_preset_saved_before_the_switch_reads_it_on_without_a_word():
    p = copy.deepcopy(presets.built_in('gauss'))
    p['width'].pop('rate_law', None)
    got, words = presets.validate(p)
    assert got['width']['rate_law'] is True
    assert not [w for w in words if 'rate_law' in w or 'count rate' in w], words


# ---- the engine: off holds every width as before the law

def test_off_the_fallback_holds_one_width_at_0_12_kev_as_with_no_rates(weak):
    off = fit(weak, line_test='on', rates=RATES * 1e6, width_law=False)
    bare = fit(weak, line_test='on')                                   # no rates: the width before the law
    assert off.line_test['fallback_kind'] == 'asked' and 'law' not in off.line_test
    w_sum, w_el = held(off)
    assert np.all(w_el == OLD) and np.all(w_sum == OLD)
    assert np.array_equal(areas(off), areas(bare))                    # to the bit
    on = fit(weak, line_test='on', rates=RATES * 1e6)
    assert not np.array_equal(areas(on), areas(off))                   # on (the default), the law moves them


def test_off_the_width_detector_on_a_series_is_the_detector_s_not_the_series_own(series):
    for rates in (RATES * 1e6, None):
        off = fit(series, width='detector', rates=rates, width_law=False)
        w_sum, w_el = held(off)
        assert np.all(w_el == OLD) and np.all(w_sum == OLD), (rates is None, w_sum)
        assert off.series['held_width_law'] is None
        assert "the width held at the detector's" in off.notes and 'by the law in the rate' not in off.notes
    on_c0 = held(fit(series, width='detector'))                        # on with no rates: the series' own (C0)
    own = held(fit(series, width='sum'))
    assert np.array_equal(on_c0[0], own[0]) and np.array_equal(on_c0[1], own[1])


def test_off_one_spectrum_keeps_the_detector_model_at_0_12_kev(series):
    sp, tot = series[0], series[1]
    one = E.fit_elements([s[:1] for s in sp], tot[:1],
                         E.ElementsOptions(line_options=OPT, strip_escapes=False, width='detector',
                                           rates=RATES[:, :1] * 1e6, width_law=False))
    assert one.total[0].peaks[0].fwhm == OLD and one.series['held_width_law'] is None


def test_off_the_family_s_groups_take_one_ratio_at_the_noise():
    import test_family_lines as FL
    sp, tot, _ = FL.series(FL.X_CU, FL.CU_LINES, seed=5)
    n_el, n_pt = len(sp), len(tot)
    rates = np.outer(np.linspace(0.9, 1.1, n_el), np.linspace(0.1, 0.6, n_pt)) * 1e6
    off = E.fit_elements(sp, tot, FL.cu_options(n_pt, family_lines='window', family='Cu K', width='detector',
                                                rates=rates, width_law=False))
    ratios = {c['s'][0] for c in off.series['companions']}
    e0 = FL.CU_A[0]
    de = off.series['companions'][0]['de'][0]
    assert ratios == {F.detector_fwhm(e0 + de, 0.12) / F.detector_fwhm(e0, 0.12)}


def test_fit_lines_off_with_rates_is_the_fit_without_them(weak):
    """Fit lines' fit (fit_line_series, the window's Sum) under the default width: off with the Sum's rates is the
    fit without rates to the bit, as before the law; on, the fallback holds the law at each point's rate."""
    lr = E.law_rates(RATES * 1e6, weak[0], weak[1], OPT.x_range)[0]
    kw = dict(rates=list(lr['total'] * 1e6), n_elements=len(weak[0]))
    off = F.fit_line_series(weak[1], OPT, strip_escapes=False, width_law=False, **kw)
    bare = F.fit_line_series(weak[1], OPT, strip_escapes=False)
    on = F.fit_line_series(weak[1], OPT, strip_escapes=False, **kw)
    a = [[q.peaks[d['j']].area for q in d['each']] for d in (off, bare, on)]
    assert off['fallback'] and a[0] == a[1] and a[0] != a[2]
    assert off['notes'] == bare['notes'] and off.get('held_width_law') is None


# ---- Fit lines: the plan, its words and its recipe; the remake (#145)

def _xf7(tmp_path):
    from test_fitlines_window import _elements_spec
    exp = Experiment(_elements_spec(tmp_path))
    scans = sorted(exp.scans)
    flu = exp.fluorescence(scans)
    pars = [p for _s, _n, _d, p in exp.spectra(scans)]
    return exp, scans, flu, pars


def _plan(flu, pars, on, detector=None, rates=True):
    lopt = fitlines.line_options({})
    if detector is not None:
        lopt = dict(lopt, detector_width=detector)
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, x_range=(4.6, 5.4))
    return fitlines.plan(flu.spectra, pars, o, line_opts=lopt, preset=_preset(on),
                         element_rates=fitlines.result_rates(flu) if rates else None)


def test_the_plan_takes_the_switch_from_the_preset(tmp_path):
    _exp, _scans, flu, pars = _xf7(tmp_path)
    on, off = _plan(flu, pars, True), _plan(flu, pars, False)
    assert on.width_law and on.law is not None and not on.rates_unused and on.law_acts()
    assert not off.width_law and off.law is None and off.rates_unused and off.law_acts()
    assert off.kwargs()['width_law'] is False and 'rates' not in off.kwargs()
    assert 'width_law' not in on.kwargs() and on.kwargs()['n_elements'] == 7
    assert off.engine_options().sum['width_law'] is False and off.engine_options().elements.width_law is False
    assert on.engine_options().elements.width_law is True


def _outcome(plan, flu, pars, scans):
    both = fitlines.run(plan)
    return fitlines.outcome(plan, both, list(range(len(flu.spectra))), pars, scans)


def test_off_the_window_says_so_and_the_recipe_names_nothing_where_the_law_acts(tmp_path):
    _exp, scans, flu, pars = _xf7(tmp_path)
    off = _outcome(_plan(flu, pars, False), flu, pars, scans)
    assert fitlines.LAW_OFF_WORDS in off.command and 'count rates for the width' not in off.command
    assert 'width_law' not in off.lines_fit and 'width_law' not in fitlines.recipe_line(off.lines_fit)
    assert off.lines_fit['preset']['width']['rate_law'] is False           # the record says the switch, where it acts
    on = _outcome(_plan(flu, pars, True), flu, pars, scans)
    assert fitlines.LAW_OFF_WORDS not in on.command and 'count rates for the width' in on.command
    assert on.lines_fit['width_law'] is True and ', width_law=True' in fitlines.recipe_line(on.lines_fit)
    assert on.lines_fit['preset']['width']['rate_law'] is True


def test_where_the_law_cannot_act_the_text_and_recipe_are_the_same_on_and_off(tmp_path):
    """No rates and the default width: the switch changes nothing, so neither the window's text nor the recipe
    names it: no width_law, and no rate_law in the recipe's preset record (main man, 2026-12-21). They stay as before
    the law, byte for byte."""
    _exp, scans, flu, pars = _xf7(tmp_path)
    got = [_outcome(_plan(flu, pars, on, rates=False), flu, pars, scans) for on in (True, False)]
    assert not got[0].lines_fit.get('width_law') and not got[1].lines_fit.get('width_law')
    recipes = [fitlines.recipe_line(g.lines_fit) for g in got]
    assert recipes[0] == recipes[1] and 'rate_law' not in recipes[0]
    assert 'rate_law' not in got[0].lines_fit['preset']['width']
    # off, the command names the preset's edited row, as for any row edited from its built-in (mcapresets.edits)
    assert got[1].command == got[0].command.replace("preset 'gauss'",
                                                    "preset 'gauss' (per element: line width follows the count rate: "
                                                    "off)")
    assert fitlines.LAW_OFF_WORDS not in got[1].command
    assert np.array_equal(np.asarray(got[0].rows, float), np.asarray(got[1].rows, float), equal_nan=True)


def test_width_detector_with_no_rates_is_named_on_and_said_off(tmp_path):
    """The width 'detector' with no rates: on holds a series' own width (the law at no rate), so the recipe names
    width_law=True; off holds the detector's, and the window says the law is off."""
    _exp, scans, flu, pars = _xf7(tmp_path)
    on = _outcome(_plan(flu, pars, True, detector=True, rates=False), flu, pars, scans)
    off = _outcome(_plan(flu, pars, False, detector=True, rates=False), flu, pars, scans)
    assert on.lines_fit['width_law'] is True and "width the series' own" in on.command
    assert 'width_law' not in off.lines_fit and fitlines.LAW_OFF_WORDS in off.command
    assert ', width from the detector at' in off.command


@pytest.mark.parametrize('on', [True, False], ids=['on', 'off'])
@pytest.mark.parametrize('detector', [None, True], ids=['auto', 'detector'])
def test_the_recipe_remakes_the_window_s_fit_to_the_bit(tmp_path, on, detector):
    """#145: the window's rows (the plan under the preset's switch) and the recipe's remake (Experiment.fit_lines
    with the keywords the recipe names) agree to the bit, with the switch on and off, the width 'auto' and
    'detector', on the seven-element file (its rates: the law can act)."""
    exp, scans, flu, pars = _xf7(tmp_path)
    plan = _plan(flu, pars, on, detector=detector)
    oc = _outcome(plan, flu, pars, scans)
    lf = oc.lines_fit
    again = exp.fluorescence(scans)
    kw = {k: lf[k] for k in fitlines.FIT_LINES_KEYS if k in lf}
    if lf.get('width_law'):
        kw['width_law'] = True
    again.fit_lines(**kw)
    assert np.array_equal(np.asarray(oc.rows, float)[:, 3:], np.asarray(again.rows, float)[:, 3:], equal_nan=True)
