"""Fit lines' plan takes the points' beams through the reader's gate (after LSS_Reader2 #809).

``fitlines.Plan.engine_options`` made the one entry's elements' part from ``presets.to_options`` with no beams, so its
words said "the scatter: the points' beam energies are not known" on every scan, and under Model 'per-element' with
no element given (the sum alone), where the engine fits with those options, it held no scatter and placed no family
even where the elements' own fit would. The plan now carries each spectrum's beam energy (``Plan.beams``; the window
and the Experiment layout read them with each scan's wavelength, ``fitlines.pars_beams``), and its elements' part and
words are the per-element fit's own (``mcaelements_fit.gated_options``: the preset behind the gate, ``line_model``).
No number moves under 'two-models' (every built-in) or 'fit-lines'. Zn K from the line table (its edge 9.6586 keV,
Ka1 8.6389 keV) is a worked case on synthetic spectra: no scan is read."""
import copy

import numpy as np
import pytest

from lss_core import fitlines, mcaelements_fit as F, mcapresets
from lss_core.fitcore import elements as FE
from lss_core.fitcore import peaks

ZN_KA1, ZN_EDGE = 8.6389, 9.6586
EDGE = list(np.linspace(ZN_EDGE - 0.15, ZN_EDGE + 0.4, 8))        # an energy scan across the Zn K edge
ABOVE = [10.0] * 8                                                  # a fixed beam above it
UNKNOWN = [float('nan')] * 8
OPTIONS = peaks.FitOptions(x_range=(8.3, 9.2), centres=(ZN_KA1,), n_peaks=1)


def _data(n=8):
    x = np.linspace(8.3, 9.2, 91)
    out = []
    for k in range(n):
        y = 40.0 + 2000.0 * (1 + 0.1 * k) * np.exp(-0.5 * ((x - ZN_KA1) / 0.07) ** 2)
        out.append(np.column_stack([x, y, np.sqrt(y)]))
    return out


def _same(a, b):
    """Two ElementsOptions equal field by field (numpy arrays by value)."""
    import dataclasses
    for f in dataclasses.fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            if x is None or y is None or not np.array_equal(np.asarray(x, float), np.asarray(y, float), equal_nan=True):
                return False
        elif x != y:
            return False
    return True


def _preset(model='two-models', base=None):
    p = copy.deepcopy(mcapresets.built_in(base or mcapresets.DEFAULT))
    p['fit'] = {'model': model, 'main': 'sum'}
    return p


def _plan(beams, model='two-models', pars_beams=None, **kw):
    pre = _preset(model)
    pars = [{'Energy': b} for b in (pars_beams if pars_beams is not None else beams)]
    return fitlines.plan(_data(len(pars)), pars, OPTIONS, line_opts=fitlines.line_options({}), preset=pre,
                         elements_extra=mcapresets.to_legacy(pre)[2], beams=beams, **kw)


@pytest.mark.parametrize('beams', [EDGE, ABOVE, UNKNOWN], ids=['edge', 'above', 'unknown'])
def test_the_plans_elements_part_and_words_are_the_per_element_fits_behind_the_gate(beams):
    plan = _plan(beams)
    po = plan.engine_options()
    eo, words = F.gated_options(fitlines.elements_options(plan, None, plan.beams), len(plan.data))
    assert _same(po.elements, eo) and list(po.words) == words
    assert not any(w.startswith(F._SAID_BY_THE_GATE) for w in po.words)    # the words of a plan without beams


def test_an_energy_scan_across_the_edge_holds_the_scatter_with_the_family_beside_it():
    eo = _plan(EDGE).engine_options().elements
    assert eo.scatter == 'model' and np.allclose(eo.beam_kev, EDGE) and eo.edge_kev == ZN_EDGE
    assert eo.scatter_lines is not None


@pytest.mark.parametrize('beams,why', [(ABOVE, 'no point of the scan is below the Zn K edge'),
                                       (UNKNOWN, 'no beam energy for every point')], ids=['above', 'unknown'])
def test_where_the_gate_holds_no_scatter_the_words_say_why(beams, why):
    po = _plan(beams).engine_options()
    assert po.elements.scatter == 'none' and po.elements.edge_kev is None
    said = [w for w in po.words if w.startswith('the scatter peak is not held under the line (')]
    assert len(said) == 1 and why in said[0]


def test_the_plan_reads_the_files_energy_where_no_beams_are_given():
    plan = _plan(None, pars_beams=EDGE)
    assert np.allclose(plan.beams, EDGE)
    assert plan.engine_options().elements.scatter == 'model'


def _spy(monkeypatch):
    seen = []

    def spy(spectra, total, eo, progress=None, on_point=None):
        seen.append((list(spectra), eo))
        raise RuntimeError('stop here')
    monkeypatch.setattr(FE, 'fit_elements', spy)
    return seen


def test_under_per_element_the_sum_alone_fits_with_the_options_the_elements_would_get(monkeypatch):
    """The engine fits the sum alone (no element given) with the plan's gated options, the very options it is given
    where the window's own options for the elements are passed (``fit_sum``'s path with the elements)."""
    from lss_core import procjob
    plan = _plan(EDGE, 'per-element')
    seen = _spy(monkeypatch)
    for spectra, eopts in ((None, None), (None, fitlines.elements_options(plan, None, plan.beams))):
        with pytest.raises(RuntimeError, match='stop here'):
            procjob.fit_line_series(None, plan.data, plan.options,
                                    **plan.engine_kwargs(spectra=spectra, element_options=eopts))
    (alone, a), (given, b) = seen
    assert alone == given == []
    assert _same(a, b) and a.scatter == 'model' and np.allclose(a.beam_kev, EDGE)


@pytest.mark.parametrize('model', ['two-models', 'fit-lines'])
def test_under_the_other_models_the_sum_alone_does_not_depend_on_the_beams(model):
    """'two-models' (every built-in) fits the sum with Fit lines' own fit and 'fit-lines' with rung 0, neither from
    the elements' part: the same numbers, to the bit, whatever the beams."""
    got = []
    for beams in (EDGE, UNKNOWN):
        both = fitlines.run(_plan(beams, model))
        got.append([(p.area, p.area_err, p.centre, p.fwhm) for r in both['each'] for p in r.peaks])
    assert got[0] == got[1] and got[0]


def test_the_experiment_layout_gives_the_plan_its_beams(monkeypatch, tmp_path):
    """``FluorescenceResult.fit_lines`` through the one entry gives the plan the beams its elements' fit takes (the
    elements' own, else the rows' energies), so that the sum alone is gated as the window gates it."""
    from test_fitlines_window import _elements_spec
    from lss_core.experiment import Experiment
    exp = Experiment(_elements_spec(tmp_path))
    scans = sorted(exp.scans)
    made = []
    real = fitlines.Plan.engine_options

    def keep(self):
        made.append(self)
        return real(self)
    monkeypatch.setattr(fitlines.Plan, 'engine_options', keep)
    for elements in (True, False):
        made.clear()
        flu = exp.fluorescence(scans, elements=elements)
        want = flu.elements['beams'] if elements else [r[2] for r in flu.rows]
        flu.fit_lines(peaks.FitOptions(x_range=(4.6, 5.4)), preset=_preset('per-element'))
        assert made and np.allclose(made[0].beams, np.asarray(want, float), equal_nan=True)

@pytest.mark.gui
def test_the_windows_plan_carries_the_beams_its_elements_get(window, qapp, tmp_path, recorder, monkeypatch):
    """The main window's Fit lines (``mcaLinesPlan``) gives the plan each spectrum's beam energy as its elements' fit
    gets them (the files' #Energy, checked against each scan's wavelength), so that the plan's elements' part is
    gated on the same beams."""
    from test_fitlines_window import _open_elements
    from test_gui_mca_one_entry import _window_fit
    w = _open_elements(window, qapp, tmp_path)
    plan, seen = _window_fit(w, qapp, monkeypatch)
    assert recorder.exceptions == []
    jobs = [s for s in seen if s[0] == 'fit_elements_job']
    assert jobs, [s[0] for s in seen]
    beams = jobs[0][1][2]['beams']
    assert np.all(np.isfinite(plan.beams)) and np.array_equal(np.asarray(plan.beams, float), np.asarray(beams, float))
