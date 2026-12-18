"""#636 §4, the MCA tab's Compare presets, task 1: the GUI-free adapter (lss_core.mcacompare) on a test double of
fitbench's presets.compare (tests/fake_compare.py; the real one comes with gidder's sync). No fit is made here."""
import pickle
import threading

import numpy as np
import pytest
from scipy import stats

import fake_compare as FC
from lss_core import mcacompare as MC
from lss_core import mcapresets
from lss_core import plotstyle
from lss_core import procjob
from lss_core import progress as pg
from lss_core import workbook as workbookmod

LABEL = {i: mcapresets.label(mcapresets.built_in(i), False) for i in ('gauss', 'gauss-step', 'tail', 'gauss-scatter',
                                                                     'tail-scatter', 'tail-scatter-rate')}


def test_off_without_compare_and_on_with_it(monkeypatch):
    FC.remove(monkeypatch)
    assert MC.available() is False and MC.compare_function() is None
    plan, sp = FC.synthetic_plan(2)
    inp = MC.inputs([MC.named(mcapresets.built_in('gauss'), 'g')], plan, sp)
    with pytest.raises(ImportError, match=r'lss_core\.fitcore\.presets'):
        MC.compare_job(pg.Progress('t'), inp)
    fn = FC.install(monkeypatch)
    assert MC.available() is True and MC.compare_function() is fn
    assert MC.WAITS == "waits for the fit code's presets.compare (lss_core.fitcore.presets)"


def test_a_presets_module_that_fails_to_import_is_off_and_says_why(monkeypatch):
    real = MC.importlib.import_module

    def broken(name, *a, **k):
        if name == MC.PRESETS_MODULE:
            raise RuntimeError('a broken sync')
        return real(name, *a, **k)
    monkeypatch.setattr(MC.importlib, 'import_module', broken)
    assert MC.available() is False and 'a broken sync' in MC.import_error
    monkeypatch.setattr(MC.importlib, 'import_module', real)
    FC.install(monkeypatch)
    assert MC.available() is True and MC.import_error is None


def test_the_default_ids_are_built_ins_1_3_and_5():
    assert MC.DEFAULT_IDS == tuple(mcapresets.BUILT_IN[k]['meta']['id'] for k in (0, 2, 4))
    assert MC.DEFAULT_IDS == ('gauss', 'tail', 'tail-scatter')
    assert MC.MAX_PRESETS == len(plotstyle.PRESET_COLOURS) == 8
    assert len(set(plotstyle.PRESET_COLOURS)) == 8 and not {'k', '#000000'} & set(plotstyle.PRESET_COLOURS)


def test_choices_for_an_unedited_built_in_in_use():
    store, _ = mcapresets.save_user({}, 'mine', mcapresets.built_in('tail'))
    cs, used = MC.choices(mcapresets.built_in('tail-scatter'), store)
    assert [c.name for c in cs] == [LABEL[i] for i in LABEL] + ['mine']
    assert used == LABEL['tail-scatter']
    assert all(c.preset['meta']['name'] == c.name for c in cs)
    assert cs[0].tip == mcapresets.BUILT_IN_TIPS['gauss'] and cs[-1].tip
    # #719: the views show a built-in's as a short sentence with a pointer, and a user's own note as it is
    from views import mcapresettips
    assert mcapresettips.item_tip(cs[0].tip) == mcapresettips.built_in_tip('gauss')
    assert [mcapresettips.item_tip(c.tip) for c in cs[:6]] == [mcapresettips.built_in_tip(i) for i in LABEL]
    assert mcapresettips.item_tip(cs[-1].tip) == cs[-1].tip
    assert MC.default_picks(cs, used) == [LABEL['gauss'], LABEL['tail'], LABEL['tail-scatter']]   # the list's order


def test_an_edited_preset_in_use_is_an_item_of_its_own_first():
    p = mcapresets.built_in('tail-scatter')
    p['background']['terms'] = ['constant']
    cs, used = MC.choices(p, {})
    assert used == cs[0].name and used.startswith('In use: ') and '(modified)' in used
    assert mcapresets.same(cs[0].preset, p) and 'terms: constant' in cs[0].tip
    assert MC.default_picks(cs, used) == [used, LABEL['gauss'], LABEL['tail'], LABEL['tail-scatter']]
    cs2, used2 = MC.choices(p, {'%s' % used: p})          # a user preset of that very name: names stay unique
    assert len({c.name for c in cs2}) == len(cs2)


def test_a_saved_user_preset_in_use_is_its_own_item():
    mine = mcapresets.built_in('gauss')
    mine['line']['pull_centre_ev'] = 5.0
    store, _ = mcapresets.save_user({}, 'mine', mine)
    cs, used = MC.choices(store['mine'], store)
    assert used == 'mine' and not cs[0].name.startswith('In use')


def _inputs(monkeypatch, beams=None, P=3):
    plan, sp = FC.synthetic_plan(P)
    ps = [MC.named(mcapresets.built_in(i), LABEL[i]) for i in MC.DEFAULT_IDS]
    return plan, sp, MC.inputs(ps, plan, sp, {1: [1.0, 1.01, 1.02][:P], 2: [1.0] * P}, beams)


def test_inputs_are_fit_lines_per_element_inputs(monkeypatch):
    plan, sp, inp = _inputs(monkeypatch)
    assert [p['meta']['name'] for p in inp.presets] == [LABEL[i] for i in MC.DEFAULT_IDS]
    assert inp.spectra is not plan.data and all(np.array_equal(a, b) for a, b in zip(inp.spectra, plan.data))
    assert inp.numbers == (1, 2) and len(inp.elements) == 2
    assert all(np.array_equal(inp.elements[k][i], sp[e][i]) for k, e in enumerate((1, 2)) for i in range(3))
    assert inp.line_options is plan.options
    assert inp.dt_factors.shape == (2, 3) and inp.dt_factors[0, 2] == pytest.approx(1.02)
    assert inp.reference == LABEL['gauss']                       # no reference given: the first
    assert inp.beam_kev is None and inp.edge_kev is None and inp.scatter_lines is None
    assert any('no beam energy for every point' in n for n in inp.notes)
    pickle.loads(pickle.dumps(inp))


def test_the_gate_on_the_held_scatter_passes_its_beams_edge_and_lines(monkeypatch):
    seen = []

    def gate(shape, scatter, beams, centre, window, target=None):     # target: #738 A2, the plan's Target
        seen.append((shape, scatter, list(beams), centre, window, target))
        return shape, 'model', np.asarray(beams, float), 4.9, [(4.9, [(5.0, 1.0)])], []
    monkeypatch.setattr(MC.mcaelements_fit, 'line_model', gate)
    _plan, _sp, inp = _inputs(monkeypatch, beams=[4.8, 5.0, 5.2])
    assert seen == [('tail', 'model', [4.8, 5.0, 5.2], 5.0, (4.6, 5.4), None)]
    assert np.allclose(inp.beam_kev, [4.8, 5.0, 5.2]) and inp.edge_kev == 4.9
    assert inp.scatter_lines == [(4.9, [(5.0, 1.0)])]


def test_no_element_series_compares_the_sum_as_one_element(monkeypatch):
    plan, _sp = FC.synthetic_plan(2)
    inp = MC.inputs([MC.named(mcapresets.built_in('gauss'), 'g')], plan, {}, None)
    assert inp.elements is None and inp.numbers == () and inp.dt_factors is None


def test_the_job_calls_compare_and_its_result_pickles(monkeypatch):
    calls = []
    FC.install(monkeypatch, calls=calls)
    _plan, _sp, inp = _inputs(monkeypatch)
    cmp = MC.compare_job(pg.Progress('t'), inp)
    assert len(calls) == 1
    c = calls[0]
    assert c['presets'] is inp.presets and c['spectra'] is inp.spectra and c['total'] is None
    assert c['elements'] is inp.elements and c['line_options'] is inp.line_options and c['rates'] is None
    assert c['dt_factors'] is inp.dt_factors and c['reference'] == inp.reference
    assert c['escape_scale'] == 1.0                              # no scale of the scan's own: Reed's
    assert [r.name for r in cmp.rows] == [p['meta']['name'] for p in inp.presets]
    back = pickle.loads(pickle.dumps(cmp))
    assert np.array_equal(back.rows[1].areas, cmp.rows[1].areas)


def test_a_stop_keeps_the_presets_finished(monkeypatch):
    gate = dict(reached=threading.Event(), go=threading.Event())
    FC.install(monkeypatch, gate=gate)
    _plan, _sp, inp = _inputs(monkeypatch)
    t = procjob.start(MC.compare_job, (inp,), label='cmp', soft_stop_s=procjob.SOFT_STOP_S)
    try:
        assert gate['reached'].wait(30)
        t.cancel()
    finally:
        gate['go'].set()
    cmp = t.get(30)
    assert t.error is None and cmp.stopped
    assert [r.failed for r in cmp.rows] == ['', 'stopped', 'stopped']


def test_build_keeps_the_rows_names_reference_and_steps(monkeypatch):
    cd = FC.compare_data(monkeypatch, reference=LABEL['tail'])
    assert cd.names == tuple(LABEL[i] for i in MC.DEFAULT_IDS) and cd.row_names == cd.names
    assert cd.reference == LABEL['tail'] and cd.P == 4 and cd.numbers == (1, 2)
    assert [cd.colour(n) for n in cd.names] == list(plotstyle.PRESET_COLOURS[:3])
    assert cd.drawn() == list(cd.names) and cd.failed_names() == []
    assert cd.scatter_names() == [LABEL['tail-scatter']]
    assert np.allclose(cd.steps[1], cd.steps[2]) and np.isfinite(cd.sum_step)
    assert cd.seconds == 1.5 and not cd.stopped and cd.line_p == 0.05
    assert np.allclose(cd.rates, np.linspace(0.05, 0.2, 4))


def test_build_refuses_rows_not_one_per_preset(monkeypatch):
    FC.install(monkeypatch)
    _plan, _sp, inp = _inputs(monkeypatch)
    cmp = MC.compare_job(pg.Progress('t'), inp)
    cmp.rows = cmp.rows[:2]
    with pytest.raises(ValueError, match='2 rows for 3 presets'):
        MC.build(cmp, inp, [1, 2, 3], {})


def test_along_by_hand(monkeypatch):
    cd = FC.compare_data(monkeypatch)          # reference: the first, gauss; areas (1 + 0.01 k) times the same
    g, t = MC.along(cd, cd.names[0]), MC.along(cd, cd.names[1])
    assert np.allclose(g['vs_ref_pct'], 0.0) and np.allclose(t['vs_ref_pct'], 1.0)
    assert np.allclose(t['vs_ref_sigma'], (t['area'] - g['area']) / g['err'])
    a = t['area']
    assert np.allclose(t['median_pct'], 100.0 * (a / np.median(a) - 1.0))
    assert np.allclose(t['chi2_dof'], 1.1 + 0.01 * np.arange(4))


def test_stats_lists_bounds_and_curves(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    g, t, ts = cd.names
    assert np.isnan(MC.stat(cd, g, 'tail')).all() and np.allclose(MC.stat(cd, t, 'tail'), 0.15)
    assert np.allclose(MC.stat(cd, ts, 'elastic'), 10.0 + np.arange(4))
    assert MC.point_lists(cd, t, 'at_bound') == [['tail'], [], [], []]
    assert MC.bound_mask(cd, g).tolist() == [False] * 4 and MC.bound_mask(cd, t).tolist() == [True, False, False, False]
    assert MC.point_lists(cd, t, 'words')[1] == ['fake words %s 2' % t, 'pulled: centre']
    c = MC.curves(cd, ts, 2)
    assert np.allclose(c['background'] + c['core'] + c['tail'] + c['step'] + c['held'], c['model'])
    top = MC.tops(cd, g)
    assert np.allclose(top, [np.nanmax(MC.curves(cd, g, i)['model']) for i in range(4)])
    d, k = MC.delta(cd, t)                     # the two elements added, as the real compare adds them
    assert np.allclose(k, 2.0) and np.isfinite(d).all()


def test_the_likelihood_ratio_line_only_on_nested_pairs(monkeypatch):
    free = mcapresets.built_in('gauss')
    free['line']['tail'] = {'on': True, 'held': False}
    cd = FC.compare_data(monkeypatch, presets=[('G', mcapresets.built_in('gauss')), ('Tail free', free),
                                               ('T', mcapresets.built_in('tail'))])
    assert [(a, b) for a, b, _p in MC.nested_pairs(cd)] == [('G', 'Tail free')]
    y, pair = MC.lr_line(cd, 'Tail free')        # the reference G is nested in it: Δχ² below 0 is the extra's gain
    # compare's F test's 95 % point per point, as a drop in χ²: F⁻¹(0.95; k, dof_b) k X2_b / dof_b, the two
    # elements added (the double: one extra parameter per element, each element's χ²/dof the sum's, 1 + 0.1 + 0.01 i)
    n_b = MC.stat(cd, 'Tail free', 'dof')
    c_b = 1.1 + 0.01 * np.arange(4)
    assert np.allclose(pair.extra, 2.0)
    assert np.allclose(y, -stats.f.ppf(0.95, 2, 2 * n_b) * 2 * c_b) and pair.median_p == 0.3
    assert MC.lr_line(cd, 'T') is None and MC.lr_line(cd, 'G') is None


def test_the_scatter_source(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    s = MC.source(cd, cd.names[2])
    assert s['words'].startswith('the sum: the below-edge sum') and s['fitted_by'] == cd.names[2]
    # fitcore's ScatterShape keeps no source sum (no x, data or model): the arrays are None, the fit's numbers words
    assert s['x'] is None and s['data'] is None and s['model'] is None and s['resid'] is None
    assert s['dev_dof'] == pytest.approx(1.1) and s['shape_words'] == ['fake shape words']
    assert MC.source(cd, cd.names[0]) is None


def test_health_and_summary_rows(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    g, t, ts = cd.names
    h = {r['preset']: r for r in MC.health_rows(cd)}
    assert h[t]['at_bound'] == 1 and h[t]['pulled'] == 1 and h[g]['at_bound'] == 0
    assert h[ts]['no_error'] == 1 and h[g]['no_error'] == 0 and h[g]['failed'] == ''
    assert [k for k in MC.HEALTH_KEYS] == ['at_bound', 'not_converged', 'no_error', 'pulled', 'seconds']
    s = {r['preset']: r for r in MC.summary_rows(cd)}
    assert s[g]['area_vs_ref_pct'] == pytest.approx(0.0) and s[t]['area_vs_ref_pct'] == pytest.approx(1.0)
    assert s[t]['chi2_dof'] == pytest.approx(np.median(1.1 + 0.01 * np.arange(4)))
    assert s[t]['abs_r1'] == pytest.approx(0.05) and s[ts]['runs_z'] == pytest.approx(0.4)
    assert s[g]['reference'] and s[g]['recommended'] and not s[t]['recommended']
    assert s[t]['qaic'] == pytest.approx(101.0)
    assert MC.SUMMARY_KEYS == ('area_vs_ref_pct', 'chi2_dof', 'abs_r1', 'runs_z', 'at_bound', 'seconds')


def test_a_failed_preset_is_kept_as_a_row_and_not_drawn(monkeypatch):
    cd = FC.compare_data(monkeypatch, fail=(LABEL['tail'],))
    assert cd.failed_names() == [LABEL['tail']] and LABEL['tail'] not in cd.drawn()
    assert MC.curves(cd, LABEL['tail'], 0) is None
    s = {r['preset']: r for r in MC.summary_rows(cd)}
    assert s[LABEL['tail']]['failed'] == 'ValueError: a test failure' and np.isnan(s[LABEL['tail']]['chi2_dof'])


def test_the_workbook_item_round_trips_and_the_workbook_keeps_seven_sheets(monkeypatch, tmp_path):
    cd = FC.compare_data(monkeypatch)
    item = MC.workbook_item(cd, [12, 11])
    assert item['label'] == 'Compare' and item['columns'] == list(MC.SUMMARY_KEYS) and item['scans'] == [11, 12]
    assert MC.KIND == 'preset compare' and MC.KIND in workbookmod.KINDS
    wb = workbookmod.Workbook(str(tmp_path / 'x_reader.xlsx'))
    rid = wb.add_result(MC.KIND, **item)
    wb.save()
    back = workbookmod.Workbook(str(tmp_path / 'x_reader.xlsx'))
    assert back.wb.sheetnames == list(workbookmod.SHEETS)
    data = np.asarray(back.data(rid), float)
    assert data.shape[0] == 3
    import json
    st = json.loads(back.results(kind=MC.KIND)[0]['settings'])
    assert st['presets'] == list(cd.names) and st['reference'] == cd.reference
    assert st['recommended'] == cd.reference and len(st['preset_json']) == 3
    assert mcapresets.same(mcapresets.from_json(st['preset_json'][1]), mcapresets.built_in('tail'))


def test_elements_data_of_a_preset_with_a_fit(monkeypatch):
    cd = FC.compare_data(monkeypatch, P=3, fit_factory=FC.real_fit)
    d = MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy'])
    assert d is not None and d.elements == (1, 2) and np.allclose(d.frame, [1, 2, 3])
    for e in (1, 2):                 # the line stands at every point: an area over the channel width, finite
        assert np.isfinite(d.each[e]['I']).all() and (d.each[e]['I'] > 0).all()
    from lss_core import mcameta
    meta = mcameta.element_checks(d)
    assert np.isfinite(meta['fwhm_ev'][1]).all()


def test_elements_data_of_takes_fit_lines_pile_up_correction(monkeypatch):
    """Element checks' selector sets a compared preset against Fit lines' rows, which carry the pile-up correction
    (#421): the preset's fit is corrected as fitlines.elements_rows corrects Fit lines' own, so "does the sum lose
    anything?" compares like with like. pileup=None leaves it as it was."""
    from lss_core import mcaelements_fit, mcaelements_store, mcameta
    from lss_core import pileup as pu
    cd = FC.compare_data(monkeypatch, P=3, fit_factory=FC.real_fit)
    name = cd.names[0]
    plain = MC.elements_data_of(cd, name, cd.x['q'], cd.x['energy'])
    by_hand = mcaelements_store.build(mcaelements_fit.from_fitcore(cd.row(name).fit, cd.numbers, cd.steps,
                                                                   {'step': cd.sum_step}),
                                      list(cd.frame), cd.x['q'], cd.x['energy'])
    for e in (1, 2):                                      # pileup=None: the conversion as before
        assert np.array_equal(plain.each[e]['I'], by_hand.each[e]['I'], equal_nan=True)
    assert np.array_equal(plain.total_I, by_hand.total_I, equal_nan=True)
    rates = np.array([[1e5, 2e5], [2e5, 3e5], [3e5, 1e5]])       # cps per element: factors 1.09 to 1.29
    corr = pu.correction(rates, 0.85e-6, 0.1e-6, elements=[1, 2])
    assert (corr.factor > 1.05).all()
    d = MC.elements_data_of(cd, name, cd.x['q'], cd.x['energy'], pileup=corr)
    for j, e in enumerate((1, 2)):                        # each element's line times its own factor
        assert np.allclose(d.each[e]['I'], plain.each[e]['I'] * corr.factor[:, j])
    assert np.isfinite(plain.total_I).all()
    assert np.allclose(d.total_I, plain.total_I * corr.sum_factor)     # the sum's free fit times the sum's factor
    # Fit lines' rows corrected the same way (pileup.correct_rows): the loss reads the same as uncorrected throughout
    rows = [[f, q, 10.0, I * 0.98, 0.01 * I] for f, q, I in zip(cd.frame, cd.x['q'], plain.total_I)]
    want = mcameta.element_checks(plain, np.asarray(rows, float))['loss_sum']
    got = mcameta.element_checks(d, np.asarray(pu.correct_rows(rows, corr), float))['loss_sum']
    mixed = mcameta.element_checks(plain, np.asarray(pu.correct_rows(rows, corr), float))['loss_sum']
    assert np.allclose(got, want) and not np.allclose(mixed, want)


def test_summed_rates_by_hand():
    """D6's x, one implementation for both views: (P, E) cps summed per point in Mcps, the dead-time factors divided
    out where given (the layout's rates keep them in), NaN where no element has a rate, None where no point has."""
    r = np.array([[1e5, 2e5], [np.nan, 4e5], [np.nan, np.nan]])
    assert np.allclose(MC.summed_rates(r), [0.3, 0.4, np.nan], equal_nan=True)
    f = np.array([[1.0, 2.0], [1.0, 2.0], [np.nan, 0.0]])
    assert np.allclose(MC.summed_rates(r, f), [0.2, 0.2, np.nan], equal_nan=True)
    assert MC.summed_rates(np.full((2, 3), np.nan)) is None and MC.summed_rates(np.zeros((0, 2))) is None


class _Spectra:
    """Two elements' rates at three points, as ElementSpectra.rate gives them (element 7 absent at point 1)."""
    elements = [1, 7]

    def rate(self):
        return np.array([[1e5, 3e5], [2e5, np.nan], [4e5, 1e5]])


def test_point_rates_and_result_rates_line_up_by_element():
    es = _Spectra()
    pr = MC.point_rates([(es, 0), (es, 1), (es, 2)], [1, 3, 7])      # element 3 is not in the file: NaN
    assert np.allclose(pr, [[1e5, np.nan, 3e5], [2e5, np.nan, np.nan], [4e5, np.nan, 1e5]], equal_nan=True)

    class Flu:
        def rate_source(self):          # pileup.element_rates' convention: the counts times f
            return np.array([[2e5, 6e5], [4e5, np.nan], [8e5, 2e5]]), [1, 7], True
    rates, f = MC.result_rates(Flu(), {7: [2.0, 2.0, 2.0], 1: [2.0, 2.0, 2.0], 5: [9.0] * 3})
    assert np.allclose(MC.summed_rates(rates, f), MC.summed_rates(es.rate()))    # f out: the window's numbers
    rates, f = MC.result_rates(Flu(), None)                                         # no factors: 1
    assert np.allclose(f, 1.0)

    class Gone:
        def rate_source(self):
            raise OSError('the MCA file is gone')
    assert MC.result_rates(Gone(), None) == (None, None) and MC.result_rates(object(), None) == (None, None)


def test_elements_data_of_none_without_a_fit(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    assert MC.elements_data_of(cd, cd.names[0], cd.x['q'], cd.x['energy']) is None


def test_done_text(monkeypatch):
    cd = FC.compare_data(monkeypatch)
    text = MC.done_text(cd)
    assert text.startswith('Compare: 3 of 3 presets fitted') and 'reference %s' % cd.reference in text
    assert "Fit lines' results are unchanged" in text and '"To workbook"' in text
    layout = MC.done_text(cd, workbook=False)      # the experiment layout has no "To workbook" (#636 §4, task 6)
    assert 'To workbook' not in layout and 'nothing of the comparison is saved' in layout
    cd.stopped = True
    assert '(stopped)' in MC.done_text(cd)


def test_the_scans_own_escape_scale_reaches_compare(monkeypatch):
    """#753: Fit lines strips the Si escape at the scan's own scale where it measured one (#548, ``plan.fit``), and
    its per-element fits with it; Compare presets stripped at Reed's fraction, so the preset in use read areas a
    little off Fit lines'. The inputs carry the plan's scale, the job passes it to compare."""
    calls = []
    FC.install(monkeypatch, calls=calls)
    plan, sp = FC.synthetic_plan(3)
    plan.fit['escape_scale'] = 0.83
    inp = MC.inputs([MC.named(mcapresets.built_in(i), LABEL[i]) for i in MC.DEFAULT_IDS], plan, sp, None)
    assert inp.escape_scale == 0.83
    MC.compare_job(pg.Progress('t'), inp)
    assert calls[0]['escape_scale'] == 0.83
    pickle.loads(pickle.dumps(inp))
