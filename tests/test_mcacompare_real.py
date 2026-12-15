"""#636 §4 (the compare view of #636, the task that puts the MCA fit options into presets) after gidder's sync: the
real fitcore.presets.compare through lss_core.mcacompare, on synthetic spectra (tests/fake_compare.synthetic_plan: two
elements, a line over a flat background). The key promise: a preset compared gives the per-element numbers Fit lines'
own per-element fit gives with that preset. Also the three places the view reads the real interface otherwise than the
first test double did (D4's line on a real nested Pair, the words and bounds inside each fit's statistics, D7 on a real
scatter source), so that a later sync that changes them turns a test red. Skipped before the sync."""
import dataclasses

import numpy as np
import pytest
from matplotlib.figure import Figure

import fake_compare as FC
from lss_core import fitlines, mcaelements_fit, mcaelements_store, mcapresets
from lss_core import mcacompare as MC
from lss_core import progress as pg
from views import mcacompare as CV

pytestmark = pytest.mark.skipif(not MC.available(), reason="before gidder's sync: no presets.compare")
P = 3


def _compared(ids):
    return _compared_named([MC.named(mcapresets.built_in(i), i) for i in ids])


def _tailed(d, tail):
    """Spectrum ``d`` with a low-side exponential tail under its line at 5 keV (``tail`` times the line's top, 0.15
    keV long), the counts rounded again: a line a free tail should be warranted on."""
    x = d[:, 0]
    y = np.round(d[:, 1] + tail * d[:, 1].max() * np.where(x < 5.0, np.exp((x - 5.0) / 0.15), 0.0))
    return np.column_stack([x, y, np.sqrt(np.maximum(y, 1.0))])


def _compared_named(named, tail=0.0):
    plan, spectra = FC.synthetic_plan(P)
    if tail:
        plan.data = [_tailed(d, tail) for d in plan.data]
        spectra = {e: [np.column_stack([d[:, 0], d[:, 1] / 2.0, d[:, 2] / np.sqrt(2.0)]) for d in plan.data]
                   for e in spectra}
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


def _free_tail():
    free = mcapresets.built_in('gauss')
    free['line']['tail'] = {'on': True, 'held': False}
    return free


def _d4_against_compare(cd):
    """D4 as drawn for 'Tail free' against the reference G, checked against compare's own numbers: the plotted trace
    is the elements' added deviance less G's (read straight from compare's points), the plotted line is compare's F
    test's 95 % point in deviance (F.isf(line_p; k, dof_b) k X2_b / dof_b from compare's points and Pair), and at
    every point the trace lies beyond the line exactly where compare's Pair.p is below line_p. Returns (p, ok)."""
    from scipy import stats
    cmp = cd.comparison
    fig = Figure(figsize=(8, 8))
    axes = CV.WARRANTED.build(fig)
    CV.WARRANTED.draw(axes, dict(waits=False, cmp=cd, why='', picked=0, xkey='frame', xlabel='frame'))
    trace = np.asarray(next(l for l in axes['dchi2'].lines if l.get_label() == 'Tail free').get_ydata(), float)
    line = np.asarray(next(l for l in axes['dchi2'].lines if l.get_gid() == 'lr line').get_ydata(), float)
    assert 'deviance' in axes['dchi2'].get_ylabel()
    pair = next(q for a, b, q in MC.nested_pairs(cd) if (a, b) == ('G', 'Tail free'))

    def added(name, key):
        return np.nansum([np.asarray(s[key], float) for s in cmp.points[name]['elements']], axis=0)
    np.testing.assert_allclose(trace, added('Tail free', 'deviance') - added('G', 'deviance'), rtol=1e-12)
    k = np.asarray(pair.extra, float)
    p = np.asarray(pair.p, float)
    assert k.shape == (P,) and p.shape == (P,)
    ok = (k > 0) & np.isfinite(p)
    assert ok.any()
    x2, dof = added('Tail free', 'chi2'), added('Tail free', 'dof')
    want = -stats.f.isf(cd.line_p, k, dof) * k * x2 / dof          # below 0: the reference is nested
    np.testing.assert_allclose(line[ok], want[ok], rtol=1e-12)
    beyond = trace < line                                           # the side the extra's gain falls on
    assert np.array_equal(beyond[ok], (p < cd.line_p)[ok]), (trace, line, p)
    return p, ok


def test_the_real_nested_pair_bounds_words_and_scatter_source():
    named = [MC.named(mcapresets.built_in('gauss'), 'G'), MC.named(_free_tail(), 'Tail free'),
             MC.named(mcapresets.built_in('tail-scatter'), 'TS')]
    _plan, _sp, cd = _compared_named(named)
    cmp = cd.comparison
    assert cd.drawn() == ['G', 'Tail free', 'TS'] and cd.reference == 'G'
    # D4: compare pairs G (nested) with the free tail; trace and line are compare's own test, per point
    assert [(a, b) for a, b, _p in MC.nested_pairs(cd)] == [('G', 'Tail free')]
    p, ok = _d4_against_compare(cd)
    assert not (p[ok] < cd.line_p).any()        # on these Gaussian lines the free tail is warranted nowhere
    # the words and bounds: read from each fit's statistics, where compare keeps them
    for n in cd.drawn():
        tot = cmp.points[n]['total']
        assert MC.point_lists(cd, n, 'at_bound') == [[str(w) for w in b] for b in tot['at_bound']]
        assert MC.point_lists(cd, n, 'words') == [[str(w) for w in ws] for ws in tot['words']]
    # D7: the synthetic scan has no beam energies, so the reader's gate holds no scatter and compare gives no source;
    # the page says so (no error, no curve)
    assert cmp.scatter_source('TS') is None and MC.source(cd, 'TS') is None
    fig = Figure(figsize=(8, 8))
    axes = CV.SCATTER.build(fig)
    CV.SCATTER.draw(axes, dict(waits=False, cmp=cd, why='', picked=0, xkey='frame', xlabel='frame'))
    assert CV.NO_HELD in [t.get_text() for t in axes['source'].texts]
    assert [t.get_text() for t in axes['sresid'].texts] == [CV.NO_RESID]


def test_the_real_nested_pair_line_where_the_tail_is_warranted():
    """The other side of D4's line: on lines drawn with a low tail, compare's F test calls the free tail warranted,
    and the plotted trace lies beyond the plotted line at the same points."""
    named = [MC.named(mcapresets.built_in('gauss'), 'G'), MC.named(_free_tail(), 'Tail free')]
    _plan, _sp, cd = _compared_named(named, tail=0.05)
    p, ok = _d4_against_compare(cd)
    assert (p[ok] < cd.line_p).all(), p
