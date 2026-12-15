"""#636 §4 after gidder's sync: the real fitcore.presets.compare through lss_core.mcacompare, on synthetic spectra
(tests/fake_compare.synthetic_plan: two elements, a line over a flat background). The key promise: a preset compared
gives the per-element numbers Fit lines' own per-element fit gives with that preset. Skipped before the sync."""
import dataclasses

import numpy as np
import pytest

import fake_compare as FC
from lss_core import fitlines, mcaelements_fit, mcaelements_store, mcapresets
from lss_core import mcacompare as MC
from lss_core import progress as pg

pytestmark = pytest.mark.skipif(not MC.available(), reason="before gidder's sync: no presets.compare")
P = 3


def _compared(ids):
    plan, spectra = FC.synthetic_plan(P)
    named = [MC.named(mcapresets.built_in(i), i) for i in ids]
    inp = MC.inputs(named, plan, spectra, {e: [1.0] * P for e in spectra})
    frame = np.arange(1.0, P + 1)
    x = dict(frame=frame, q=np.zeros(P), energy=np.full(P, 10.0))
    return plan, spectra, MC.build(MC.compare_job(pg.Progress('t'), inp), inp, frame, x)


def test_a_preset_compared_gives_fit_lines_per_element_numbers():
    plan, spectra, cd = _compared(('tail', 'gauss'))
    assert cd.drawn() == ['tail', 'gauss'] and not cd.stopped
    # Fit lines with that preset in force, as the window has it: the preset's sum section in the Fit options
    # (mainwindow puts mcapresets.to_legacy's fields into mcaFitOptions whenever a preset is chosen) and the preset
    # for the per-element fits. compare puts each preset's sum section into the line options itself
    # (fitcore.presets.to_options), so without the first the two sides fit from different series starts.
    plan.options = dataclasses.replace(plan.options, **mcapresets.to_legacy(cd.presets[0])[0])
    plan.elements_extra = {'preset': cd.presets[0]}
    dt = {e: [1.0] * P for e in spectra}
    fit = mcaelements_fit.fit_elements(spectra, plan.data, fitlines.elements_options(plan, dt))
    want = mcaelements_store.build(fit, list(cd.frame), cd.x['q'], cd.x['energy'])
    got = MC.elements_data_of(cd, 'tail', cd.x['q'], cd.x['energy'])
    assert got is not None and got.elements == want.elements
    for e in want.elements:
        np.testing.assert_allclose(got.each[e]['I'], want.each[e]['I'], rtol=1e-9, equal_nan=True)
        np.testing.assert_allclose(got.each[e]['dI'], want.each[e]['dI'], rtol=1e-9, equal_nan=True)


def test_the_real_comparison_has_every_field_the_pages_read():
    _plan, _sp, cd = _compared(MC.DEFAULT_IDS)
    for n in cd.drawn():
        for key in ('chi2', 'dof', 'n_params', 'chi2_dof', 'n', 'r1', 'runs_z', 'area', 'centre', 'fwhm'):
            assert np.isfinite(MC.stat(cd, n, key)).all(), (n, key)
        c = MC.curves(cd, n, 0)
        assert {'x', 'data', 'sigma', 'model', 'background', 'held', 'core', 'tail', 'step', 'pearson'} <= set(c)
        assert np.allclose(c['background'] + c['core'] + c['tail'] + c['step'] + c['held'], c['model'])
    assert MC.summary_rows(cd) and MC.health_rows(cd)
