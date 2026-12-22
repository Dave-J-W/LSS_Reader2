"""#739, width law C, step 5 (main man's ruling of 2026-12-21): the Sum's rates reach Fit lines' held widths the same
way in the window, the Experiment layout and a recipe's remake. Each spectrum's rate is its summed elements' rates
weighted by their counts (``fitlines.sum_law``), read as the pile-up correction reads them; a single-element detector
gives none anywhere; a recipe saved without ``width_law=True`` is remade without them, as before.

Synthetic data only: the seven-element file of tests/test_fitlines_window.py and the one-detector XFNTR set of
tests/synth.py. Each fit's rates are caught where they enter ``fluorescence.fit_line_series``, so that the tests show
the same numbers reach every path, not only that the rows agree (on the seven-element file's line the rates move no
row unless the width is the detector's)."""
import dataclasses
import os

import numpy as np
import pytest

import sweep
from lss_core import fitlines, live, mcaelements, pileup
from lss_core.experiment import Experiment
from lss_core.fitcore import fluorescence as fluo


def _spy(monkeypatch):
    """Every call of fluorescence.fit_line_series from here on: its (rates, n_elements), in order."""
    calls, real = [], fluo.fit_line_series

    def spy(*a, **kw):
        calls.append((kw.get('rates'), kw.get('n_elements')))
        return real(*a, **kw)
    monkeypatch.setattr(fluo, 'fit_line_series', spy)
    return calls


def _expected(spec_dir, name='m', npts=3):
    """The seven-element file's Sum rates, made here from the file as the formula says: each point's elements'
    rates (counts per second, pileup.element_rates) weighted by their counts, sum r^2 / sum r."""
    es = mcaelements.read(os.path.join(spec_dir, 'vortex', '%s_1_mca' % name))
    r = pileup.element_rates(es)
    out = []
    for p in range(npts):
        row = r[p][np.isfinite(r[p])]
        out.append(float(np.sum(row ** 2) / np.sum(row)))
    return out


# ---- sum_law alone ----

def test_the_sum_s_rate_is_its_elements_weighted_by_their_counts():
    law = fitlines.sum_law([[1e5, 3e5], [2e5, np.nan, 2e5], None])
    assert law['n_elements'] == 2
    assert law['rates'][0] == pytest.approx((1e10 + 9e10) / 4e5)
    assert law['rates'][1] == pytest.approx(2e5)
    assert np.isnan(law['rates'][2])                     # no rate: the fit gives it the series' median
    assert fitlines.law_keywords(law) == dict(rates=law['rates'], n_elements=2)


@pytest.mark.parametrize('rows', [None, [None, None], [[np.nan, np.nan]], [[1e5], [2e5]], [[0.0, 0.0]]],
                         ids=['none', 'no data', 'no finite rate', 'one element', 'all zero'])
def test_no_rates_or_a_single_element_give_no_law(rows):
    assert fitlines.sum_law(rows) is None
    assert fitlines.law_keywords(None) == {} and fitlines.law_words(None) == ''


# ---- the plan ----

def _xf(tmp_path):
    import synth
    spec, _truth = synth.make_xfntr_dataset(tmp_path / 'xf')
    exp = Experiment(spec)
    scans = sorted(exp.scans)
    return exp, scans, exp.fluorescence(scans), [p for _s, _n, _d, p in exp.spectra(scans)]


def test_the_plan_passes_the_rates_to_the_reader_s_fit_only(tmp_path):
    """Given rates: Plan.law, the job's keywords and the one entry's sum carry them; the method from the conditions
    takes none (it chooses its own widths); no rates: none of them, the keywords as before."""
    exp, scans, flu, pars = _xf(tmp_path)
    rates = np.tile([[2e5, 3e5, 4e5]], (len(flu.spectra), 1))
    plan = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                         line_opts=fitlines.line_options({}), element_rates=rates)
    want = fitlines.sum_law(list(rates))
    assert plan.law == want and want['n_elements'] == 3
    assert plan.kwargs()['rates'] == want['rates'] and plan.kwargs()['n_elements'] == 3
    assert plan.engine_options().sum['rates'] == want['rates']
    rec = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                        line_opts=fitlines.line_options({}), element_rates=rates, recommended=True)
    assert rec.law is None and 'rates' not in rec.kwargs()
    none = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                         line_opts=fitlines.line_options({}))
    assert none.law is None and 'rates' not in none.kwargs() and 'rates' not in none.engine_options().sum


def test_a_single_element_file_gives_no_rates_in_the_layout_as_in_the_window(tmp_path):
    """The one-detector XFNTR set: the layout's rate source has one element per point, which the window does not
    read (mcaPileupEnts is None there), so the plan takes none from either; its recipe has no width_law."""
    exp, scans, flu, pars = _xf(tmp_path)
    rates = fitlines.result_rates(flu)
    assert rates is not None and rates.shape[1] == 1
    assert fitlines.result_law(flu) is None
    plan = fitlines.plan(flu.spectra, pars, fitlines.DEFAULT_OPTIONS, typed_range='5600:7200',
                         line_opts=fitlines.line_options({}), element_rates=rates)
    assert plan.law is None
    both = fitlines.run(plan)
    oc = fitlines.outcome(plan, both, list(range(len(flu.spectra))), pars, scans)
    assert 'width_law' not in oc.lines_fit and 'width_law' not in fitlines.recipe_line(oc.lines_fit)
    assert 'law in the rate' not in oc.command


# ---- the recipe's remake (#145) ----

def test_a_recipe_saved_without_width_law_is_remade_without_rates(tmp_path, monkeypatch):
    """A recipe from before this change (no width_law) through Experiment.fit_lines: no rates reach the fit, on a
    file that has them; with width_law=True they do, the window's to the bit."""
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    calls = _spy(monkeypatch)
    exp = Experiment(spec)
    flu = exp.fluorescence(sorted(exp.scans))
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, x_range=(4.6, 5.4))
    flu.fit_lines(o, detector_width=True)
    assert calls == [(None, None)]
    flu = exp.fluorescence(sorted(exp.scans))
    flu.fit_lines(o, detector_width=True, width_law=True)
    assert calls[1][1] == 7 and calls[1][0] == pytest.approx(_expected(str(tmp_path)), rel=1e-12)


def test_the_rates_move_the_detector_s_width_and_nothing_else_here(tmp_path):
    """What the law changes on the seven-element file: under the width 'detector' the held width follows each
    point's rate (the law anchored at the series' own width), so the rows move; under the default width (the
    series' own) the line is kept at its fitted width and the rows are the same to the bit. ``width_law=False`` is
    the law's switch off (the owner's switch, 2026-12-21): the width 'detector' then holds the detector's width at
    the noise at every point, as before the law."""
    from test_fitlines_window import _elements_spec
    spec = _elements_spec(tmp_path)
    exp = Experiment(spec)
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, x_range=(4.6, 5.4))
    rows = {}
    for det in (None, True, False):
        for wl in (False, True):
            flu = exp.fluorescence(sorted(exp.scans))
            flu.fit_lines(o, detector_width=det, width_law=wl)
            rows[det, wl] = (np.asarray(flu.rows, float), [p.peaks[0].fwhm for p in flu.lines['each']])
    assert np.array_equal(rows[None, False][0], rows[None, True][0], equal_nan=True)
    assert not np.array_equal(rows[True, False][0], rows[True, True][0], equal_nan=True)
    w_off, w1, own = rows[True, False][1], rows[True, True][1], rows[False, False][1]
    assert len(set(w_off)) == 1 and len(set(own)) == 1       # off: one width; the width 'sum': the series' own
    at = (w_off[0] ** 2 - 0.12 ** 2) / fluo.SI_C_KEV         # off: the detector's at 0.12 keV, at the line (keV)
    assert 4.6 < at < 5.4, at
    assert abs(w_off[0] - own[0]) > 0.01                     # not the series' own
    w0 = own
    assert w1[0] <= w1[1] < w1[2]                            # the points' rates rise: so do the widths
    law = fitlines.result_law(exp.fluorescence(sorted(exp.scans)))
    s = fluo.series_rate([np.asarray(d, float) for d in exp.fluorescence(sorted(exp.scans)).spectra], (4.6, 5.4),
                         np.asarray(law['rates']) / 1e6)
    # FWHM^2 = W^2 + b (r - r_W), anchored at W; this synthetic line (about 0.094 keV) is narrower than the law's Fano
    # term alone at 5 keV, so the floor is W itself: the points under the series' rate hold W
    assert fluo.anchored_floor(w0[0], 5.0) == w0[0]
    for w, r in zip(w1, law['rates']):
        assert w ** 2 == pytest.approx(max(w0[0] ** 2 + fluo.RATE_SLOPE * (r / 1e6 - s), w0[0] ** 2), rel=1e-9)


@pytest.mark.gui
def test_window_recipe_and_layout_fit_with_the_same_rates_to_the_bit(window, qapp, tmp_path, recorder, monkeypatch):
    """main man's and gui man's ask: the window's Fit lines with rates (the seven-element file, the width 'detector'
    so that the rates move the rows), its recipe remade through Experiment.fit_lines, and the Experiment layout on
    the same spectra: the same rates reach each fit, and the rows are the same to the bit."""
    from test_expgui_fluo import _reduce_page, _window
    from test_fitlines_window import EL_RANGE, _elements_spec
    spec = _elements_spec(tmp_path)
    calls = _spy(monkeypatch)
    w = window
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    lo = dict(w.prefs.get('mca_line_options') or {}, width='detector')
    w.prefs['mca_line_options'] = lo
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(EL_RANGE)
    qapp.processEvents()
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    want = _expected(str(tmp_path))
    win_rates, win_n = calls[0]
    assert win_n == 7 and win_rates == pytest.approx(want, rel=1e-12)
    assert "the count rates for the width's law in the rate" in str(w.command) and w.mcaLinesFit.get('width_law')
    win_rows = np.asarray(w.mcaIntData, float)
    recipe = w.recipe(w.fluorescenceScript)
    assert 'width_law=True' in recipe and 'detector_width=True' in recipe
    n = len(calls)
    res = live.remake(recipe, w.mcaSumScript[0], Experiment(w.specFileName))[1]
    assert calls[n][0] == win_rates and calls[n][1] == 7         # the same numbers, to the bit
    assert np.array_equal(np.asarray(res.rows, float), win_rows, equal_nan=True)
    n = len(calls)
    lw = _window(qapp, spec, str(tmp_path / 'out'))
    try:
        m = lw.models['fluorescence']
        m.settings['line_options'] = fitlines.line_options({'mca_line_options': lo})
        _reduce_page(qapp, lw, m, sorted(m.exp.scans), EL_RANGE)
        r = m.result
        assert r.outcome is not None
        assert calls[n][0] == win_rates and calls[n][1] == 7
        assert np.array_equal(np.asarray(r.flu.rows, float)[:, 3:5], win_rows[:, 3:5], equal_nan=True)
    finally:
        lw.close()
    assert recorder.exceptions == []
