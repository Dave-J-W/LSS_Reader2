"""Presets compared on one scan (lss_core/fitcore/compare.py, ``presets.compare``; #636 §4, the compare view that
replaces the Alternative fits tab). Synthetic series drawn as tests/test_fit_elements_presets.py draws them; the
scatter's shape fit faked (as tests/test_scatter_wiring.py fakes it) where only its sharing is tested."""
import math

import numpy as np
import pytest
from scipy import stats

from lss_core.fitcore import compare as C
from lss_core.fitcore import elements as E
from lss_core.fitcore import presets as P
from lss_core.fitcore import scatter as S
from lss_core.fitcore._deps import Cancelled
from test_fit_elements_presets import OPT, series


def _p(pid, name=None, **line):
    p = P.built_in(pid)
    p['sum']['escape'] = 'none'                   # the synthetic series have no escape
    if name:
        p['meta']['name'] = name
    for k, v in line.items():
        p['line'][k] = v
    return p


@pytest.fixture(scope='module')
def tailed():
    """A series drawn with a tail and a step (8 points), and the compare of four presets on it."""
    sp, tot, truth = series(n=8, seed=3, t=0.3, b=0.05, step=0.02)
    presets = [_p('gauss'), _p('tail'), _p('gauss', 'gauss+free tail', tail={'on': True, 'held': False}),
               _p('tail', 'tail free', tail={'on': True, 'held': False})]
    return sp, tot, truth, presets, C.compare(presets, tot, elements=sp, line_options=OPT)


# ---- the rows are the presets' own fits
def test_each_row_is_its_presets_fit_bit_for_bit(tailed):
    sp, tot, _, presets, c = tailed
    assert [r.name for r in c.rows] == ['gauss', 'tail', 'gauss+free tail', 'tail free']
    for p, r in zip(presets, c.rows):
        alone = E.fit_elements(sp, tot, P.to_options(p, OPT).elements)
        assert r.failed == '' and r.fit is not None
        assert repr(r.fit.combined) == repr(alone.combined)
        assert np.array_equal(r.areas, [q['area'] for q in alone.combined])
        assert np.array_equal(r.errors, [q['area_err'] for q in alone.combined])
        assert np.array_equal(r.fwhms, [t.peaks[0].fwhm for t in alone.total])
        assert np.array_equal(r.elements[2]['areas'], [t.peaks[0].area for t in alone.each[2]])
        assert c.results[r.name] is r.fit and c.timing[r.name] == r.seconds > 0


def test_the_dof_is_the_window_less_the_fitted_parameters(tailed):
    _, _, _, _, c = tailed
    n = c.row('gauss').fit.total[0].points
    # height, centre, FWHM, a constant and a slope; a freed tail adds its share and its length (the built-in tail
    # frees its length, pulled toward its law: #773, the owner 2026-12-19)
    for name, k in (('gauss', 5), ('tail', 6), ('gauss+free tail', 7), ('tail free', 7)):
        f = c.row(name).fit
        assert f.dof['total'] == [n - k] * len(f.total)
        assert all(d == n - k for el in f.dof['each'] for d in el)
        st = c.points[name]['elements'][1]
        assert np.all(st['n_params'] == k) and np.allclose(st['chi2'], st['chi2_dof'] * st['dof'])


def test_the_row_chi2_is_the_elements_added(tailed):
    _, _, _, _, c = tailed
    r = c.row('tail')
    st = c.points['tail']['elements']
    want = sum(s['chi2'] for s in st) / sum(s['dof'] for s in st)
    assert np.allclose(r.chi2_dof, want, rtol=1e-12)


# ---- D4: the nested pairs' F test
def test_nested_pairs_get_the_F_test_and_no_other_pair(tailed):
    _, _, _, presets, c = tailed
    got = {(q.a, q.b) for q in c.pairs}
    want = {(a['meta']['name'], b['meta']['name']) for a in presets for b in presets
            if a is not b and P.nested(a, b)}
    assert got == want == {('gauss', 'gauss+free tail')}
    q = c.pairs[0]
    a, b = c.points['gauss']['elements'], c.points['gauss+free tail']['elements']
    cb = sum(s['chi2'] for s in b)
    va, vb = sum(s['deviance'] for s in a), sum(s['deviance'] for s in b)
    da, db = sum(s['dof'] for s in a), sum(s['dof'] for s in b)
    assert np.array_equal(q.extra, da - db) and np.all(q.extra == 2 * 7)      # a tail's share and length per element
    F = np.maximum(va - vb, 0) / (da - db) / (cb / db)        # the deviance's drop over the Pearson chi2's scale
    assert np.allclose(q.F, F, rtol=1e-12)
    assert np.allclose(q.p, stats.f.sf(F, da - db, db), rtol=1e-12)
    assert q.median_p == pytest.approx(float(np.median(q.p)))
    assert q.median_p < 1e-6                                     # the drawn tail is warranted


def test_delta_is_against_the_reference(tailed):
    _, _, _, _, c = tailed
    assert c.reference == 'gauss'
    d, dk = c.delta('gauss')
    assert np.all(d == 0) and np.all(dk == 0)
    d, dk = c.delta('gauss+free tail')
    assert np.all(d < 0) and np.all(dk == 14)


# ---- the recommendation
def test_a_drawn_tail_recommends_a_tailed_preset(tailed):
    _, _, _, _, c = tailed
    assert c.recommended == 'tail'
    assert c.qaic['tail'] < c.qaic['gauss'] - 100
    assert 'lowest QAIC' in c.reason


def test_a_drawn_gaussian_recommends_the_gaussian():
    sp, tot, _ = series(n=8, seed=5)
    c = C.compare([_p('tail'), _p('gauss')], tot, elements=sp, line_options=OPT)
    assert c.recommended == 'gauss', (c.qaic, c.reason)


def _fake(rows, window=None, background='own'):
    """A Comparison built from (name, shape, chi2 per point, dof per point, n_params) without fits; the deviance taken
    equal to the chi2; ``window``: per name a window other than (0, 1)."""
    c = object.__new__(C.Comparison)
    c.rows, c.points, c.results, c.shape_from = [], {}, {}, {}
    c._data = ([None], None, True)
    for name, shape, chi2, dof, k in rows:
        fit = E.ElementsFit('', [], [], [], [], [], (0, 0), (window or {}).get(name, (0, 1)),
                            E.ElementsOptions(shape=shape, background=background))
        c.rows.append(C.Row(name, {}, [], '', 0.0, *([np.zeros(1)] * 7), fit=fit))
        c.results[name] = fit
        c.points[name] = dict(elements=[dict(chi2=np.array([chi2]), deviance=np.array([chi2]), dof=np.array([dof]),
                                             n_params=np.array([float(k)]))])
    c.reference = rows[0][0]
    return c


def test_a_simpler_preset_within_the_margin_is_recommended():
    # tail (held: 3 more parameters fitted once) beats gauss by 1 in QAIC: the gauss is taken, and the reason says why
    c = _fake([('gauss', 'gauss', 107.0, 100, 5), ('tail', 'tail', 100.0, 100, 5)])
    pick, why, q, unranked = c._recommend()
    assert unranked == {}
    assert q['gauss'] - q['tail'] == pytest.approx(1.0)
    assert pick == 'gauss' and 'within' in why and 'tail' in why
    c = _fake([('gauss', 'gauss', 109.0, 100, 5), ('tail', 'tail', 100.0, 100, 5)])
    assert c._recommend()[0] == 'tail'                          # 3 apart: the lowest
    # the misfit scale c is the smallest chi2/dof: a scan whose best fit has chi2/dof 4 needs 4 x the gain
    c = _fake([('gauss', 'gauss', 440.0, 100, 5), ('tail', 'tail', 400.0, 100, 5)])
    assert c._recommend()[0] == 'tail' and c._recommend()[2]['gauss'] == pytest.approx(110.0 + 10)
    c = _fake([('gauss', 'gauss', 420.0, 100, 5), ('tail', 'tail', 400.0, 100, 5)])
    assert c._recommend()[0] == 'gauss'                         # 105 + 10 against 100 + 16: the lowest


def test_presets_fitted_to_other_channels_are_not_ranked():
    # a narrower window has fewer channels and a smaller chi2 for nothing: it is named, not ranked, and no delta
    c = _fake([('gauss', 'gauss', 200.0, 100, 5), ('narrow', 'gauss', 90.0, 45, 5), ('tail', 'tail', 160.0, 100, 5)],
              window={'narrow': (0.25, 0.75)})
    pick, why, q, unranked = c._recommend()
    assert pick == 'tail' and set(q) == {'gauss', 'tail'} and list(unranked) == ['narrow']
    assert 'not ranked: narrow' in why and 'other channels' in unranked['narrow']
    d, dk = c.delta('narrow')
    assert np.all(np.isnan(d)) and np.all(np.isnan(dk))
    d, dk = c.delta('tail')
    assert d[0] == pytest.approx(-40.0) and dk[0] == 0


def test_the_shared_backgrounds_count_the_sums_terms():
    # 'scale' and 'held' follow the sum's background, fitted at each point: its terms count once per point, and
    # 'held''s side-band share once per element and point (k: 5 own + 2 terms + 1 share = 8 for one element)
    own = _fake([('a', 'gauss', 100.0, 100, 5)])
    sc = _fake([('a', 'gauss', 100.0, 100, 5)], background='scale')
    held = _fake([('a', 'gauss', 100.0, 100, 5)], background='held')
    q = [f._recommend()[2]['a'] for f in (own, sc, held)]
    assert q[1] - q[0] == pytest.approx(2 * 2) and q[2] - q[0] == pytest.approx(2 * 3)


# ---- never a refusal: Stop and failures
def test_stop_keeps_the_presets_finished(monkeypatch):
    sp, tot, _ = series(n=4, seed=1)
    real, calls = E.fit_elements, []

    def fit(*a, **kw):
        calls.append(1)
        if len(calls) == 2:
            raise Cancelled()
        return real(*a, **kw)
    monkeypatch.setattr(E, 'fit_elements', fit)
    c = C.compare([_p('gauss'), _p('tail'), _p('gauss-step')], tot, elements=sp, line_options=OPT)
    assert len(calls) == 2 and c.stopped
    assert [r.failed for r in c.rows] == ['', 'stopped', 'stopped']
    assert c.rows[0].fit is not None and np.all(np.isfinite(c.rows[0].areas))
    assert np.all(np.isnan(c.rows[1].areas)) and c.rows[2].seconds == 0.0
    assert any('stopped' in w for w in c.words) and c.recommended == 'gauss'


def test_a_preset_that_raises_is_a_failed_row_and_the_rest_run(monkeypatch):
    sp, tot, _ = series(n=4, seed=1)
    real, calls = E.fit_elements, []

    def fit(*a, **kw):
        calls.append(1)
        if len(calls) == 1:
            raise ValueError('bad luck')
        return real(*a, **kw)
    monkeypatch.setattr(E, 'fit_elements', fit)
    c = C.compare([_p('gauss'), _p('tail')], tot, elements=sp, line_options=OPT)
    assert c.rows[0].failed == 'ValueError: bad luck' and c.rows[0].fit is None
    assert c.rows[1].failed == '' and not c.stopped and c.recommended == 'tail'
    assert c.pairs == [] and c.curves('gauss', 0) is None
    # the reference defaults to the first preset that gave a fit
    assert c.reference == 'tail' and np.all(c.delta('tail')[0] == 0)


def test_a_reference_that_failed_is_replaced_and_said(monkeypatch):
    sp, tot, _ = series(n=3, seed=1)
    real, calls = E.fit_elements, []

    def fit(*a, **kw):
        calls.append(1)
        if len(calls) == 2:
            raise ValueError('bad luck')
        return real(*a, **kw)
    monkeypatch.setattr(E, 'fit_elements', fit)
    c = C.compare([_p('gauss'), _p('tail')], tot, elements=sp, line_options=OPT, reference='tail')
    assert c.reference == 'gauss' and any("reference 'tail' gave no fit" in w for w in c.words)


def test_a_raise_in_the_statistics_is_a_failed_row(monkeypatch):
    sp, tot, _ = series(n=3, seed=1)
    real, calls = C._points_of, []

    def pts(*a, **kw):
        calls.append(1)
        if len(calls) == 1:
            raise IndexError('odd fit')
        return real(*a, **kw)
    monkeypatch.setattr(C, '_points_of', pts)
    c = C.compare([_p('gauss'), _p('tail')], tot, elements=sp, line_options=OPT)
    assert c.rows[0].failed == 'IndexError: odd fit' and c.rows[0].fit is None and 'gauss' not in c.points
    assert c.rows[1].failed == '' and c.recommended == 'tail'


def test_stop_before_the_first_preset_lists_every_preset_stopped():
    from lss_core.progress import Progress
    sp, tot, _ = series(n=3, seed=1)
    prog = Progress()
    prog.cancel()
    c = C.compare([_p('gauss'), _p('tail')], tot, elements=sp, line_options=OPT, progress=prog)
    assert c.stopped and [r.failed for r in c.rows] == ['stopped', 'stopped']
    assert c.recommended is None and c.reason == 'no preset gave a fit'


# ---- inputs
def test_no_elements_fits_the_sum_as_one_element():
    sp, tot, _ = series(n=4, seed=2)
    c = C.compare([_p('gauss')], tot, line_options=OPT)
    alone = E.fit_elements([tot], tot, P.to_options(_p('gauss'), OPT).elements)
    assert np.array_equal(c.rows[0].areas, [q['area'] for q in alone.combined])
    assert len(c.rows[0].elements) == 1 and any('one element' in w for w in c.words)
    empty = C.compare([_p('gauss')], tot, elements=[], line_options=OPT)      # [] is no elements, never a crash
    assert np.array_equal(empty.rows[0].areas, c.rows[0].areas) and empty.recommended == 'gauss'


def test_rung_0_is_a_row_that_says_it_fits_no_element_and_the_rest_run():
    """Rung 0 (#739) has no per-element model: its row says so (compare.RUNG0) and is never the reference."""
    sp, tot, _ = series(n=4, seed=2)
    c = C.compare([_p('fit-lines'), _p('gauss')], tot, elements=sp, line_options=OPT)
    assert [r.failed for r in c.rows] == [C.RUNG0, ''] and np.isnan(c.rows[0].areas).all()
    assert c.recommended == 'gauss'


def test_the_sum_as_one_element_averages_the_elements_dead_time_factors():
    sp, tot, _ = series(n=4, seed=2)
    f7 = np.full((7, 4), 1.1)
    c = C.compare([_p('gauss')], tot, line_options=OPT, dt_factors=f7, rates=np.full((7, 4), 1e5))
    one = C.compare([_p('gauss')], tot, line_options=OPT, dt_factors=np.full((1, 4), 1.1))
    assert np.allclose(c.rows[0].centre_errs, one.rows[0].centre_errs, rtol=1e-6)    # not sqrt(7) x as large
    assert np.allclose(c.rows[0].chi2_dof, one.rows[0].chi2_dof, rtol=1e-6)   # not 7 x as small
    assert any('dead-time factors averaged' in w for w in c.words)
    assert any('rates left out' in w for w in c.words)


def test_names_built_ins_unknown_and_duplicates():
    sp, tot, _ = series(n=3, seed=2)
    c = C.compare(['Tail (Hypermet)', 'no such preset', _p('gauss'), _p('gauss')], tot, elements=sp,
                  line_options=OPT, reference='gauss')
    assert [r.name for r in c.rows] == ['tail', 'no such preset', 'gauss', 'gauss (2)']
    assert any('not a built-in' in w for w in c.rows[1].words)
    assert c.reference == 'gauss'
    assert any('gauss, gauss (2)' in w and 'fit the same' in w for w in c.words)


def test_presets_differing_only_in_the_sum_fits_noise_are_said_to_fit_the_same():
    sp, tot, _ = series(n=3, seed=2)
    a, b = _p('gauss', 'a'), _p('gauss', 'b')
    b['sum']['noise_kev'] = 0.2
    c = C.compare([a, b], tot, elements=sp, line_options=OPT)
    assert np.array_equal(c.rows[0].areas, c.rows[1].areas)
    assert any(w.startswith('a, b fit the same here') for w in c.words)
    b['line']['pull_centre_ev'] = 30.0
    assert not C._same_here([('a', P.validate(a)[0], []), ('b', P.validate(b)[0], [])])


# ---- D1: one point's curves
def test_the_curves_parts_add_up_to_the_model(tailed):
    _, _, _, _, c = tailed
    for name, e in (('tail', 3), ('tail', None), ('gauss', 0)):
        cv = c.curves(name, 5, e)
        res = c.row(name).fit.total[5] if e is None else c.row(name).fit.each[e][5]
        assert len(cv['x']) == res.points
        assert np.allclose(cv['model'], res.model(cv['x']), rtol=1e-12, atol=0)
        parts = cv['background'] + cv['core'] + cv['tail'] + cv['step'] + cv['held']
        assert np.allclose(parts, cv['model'], rtol=1e-10, atol=1e-15)
        dof = c.row(name).fit.dof['total'][5] if e is None else c.row(name).fit.dof['each'][e][5]
        assert np.sum(cv['pearson'] ** 2) == pytest.approx(res.chi2_dof * dof, rel=1e-9)   # the fit's own chi2
        x, m, bg = c.curve(name, 5, e)
        assert np.array_equal(x, cv['x']) and np.array_equal(m, cv['model']) and np.array_equal(bg, cv['background'])
    cv = c.curves('gauss', 5, 0)
    assert np.all(cv['tail'] == 0) and np.all(cv['step'] == 0)
    cv = c.curves('tail', 5, 0)
    assert cv['tail'].sum() > 0 and cv['step'].sum() > 0


def test_point_stats_read_the_fits(tailed):
    _, _, _, _, c = tailed
    st = c.points['tail']['elements'][4]
    f = c.row('tail').fit
    assert np.array_equal(st['area'], [r.peaks[0].area for r in f.each[4]])
    assert np.all(st['tail'] == f.line_shape['elements'][4]['tail'])
    assert np.all(np.isnan(st['elastic']))                       # no scatter held
    assert np.all(np.abs(st['r1']) < 0.5) and np.all(np.isfinite(st['runs_z']))
    gs = c.points['gauss']['elements'][4]
    assert np.median(gs['runs_z']) < np.median(st['runs_z'])     # the Gaussian misses the tail: longer runs
    assert np.all(st['n_params'] == f.fitted['each'][4]) and np.all(st['deviance'] > 0)
    assert st['words'] == f.flags[4] and c.points['tail']['total']['words'] == f.point_flags


def test_the_residuals_keep_the_channels_without_counts():
    # the reader leaves sigma at 0 where a channel has no counts, but the fit scores those channels (n = 0): the
    # runs test and the residuals read the fit's own Pearson residuals, on every channel
    sp, tot, _ = series(n=3, seed=4)
    k0, rng = 1e-5, np.random.default_rng(11)          # the series' count scale: value = k0 x counts
    low = [[np.column_stack([d[:, 0], k0 * c_, k0 * np.sqrt(c_)])
            for d in el for c_ in [rng.poisson(np.maximum(d[:, 1], 0) / k0 / 10.0).astype(float)]] for el in sp]
    tlow = [np.column_stack([low[0][k][:, 0], sum(el[k][:, 1] for el in low),
                             k0 * np.sqrt(sum(el[k][:, 1] for el in low) / k0)]) for k in range(3)]
    c = C.compare([_p('gauss')], tlow, elements=low, line_options=OPT)
    f = c.row('gauss').fit
    zero = 0
    for e in range(7):
        for k in range(3):
            if f.each[e][k] is None:
                continue
            cv = c.curves('gauss', k, e)
            zero += int(np.sum(cv['sigma'] == 0))
            assert np.all(cv['model'] > 0) and np.all(np.isfinite(cv['pearson']))
            assert np.sum(cv['pearson'] ** 2) == pytest.approx(f.each[e][k].chi2_dof * f.dof['each'][e][k], rel=1e-9)
            n = cv['data'] / f.scale['each'][e][k]
            u = cv['model'] / f.scale['each'][e][k]
            dev = 2 * np.sum(np.where(n > 0, n * np.log(np.where(n > 0, n, 1) / u), 0) - (n - u))
            assert c.points['gauss']['elements'][e]['deviance'][k] == pytest.approx(dev, rel=1e-12)
    assert zero > 100                                         # many channels without counts were scored
    st = c.points['gauss']['elements'][0]
    assert np.all(np.isfinite(st['runs_z'])) and np.all(np.isfinite(st['r1']))


def test_lag1_and_runs():
    alt = np.array([1.0, -1.0] * 20)
    assert C.lag1(alt) == pytest.approx(-39 / 40) and C.runs_z(alt) > 5
    block = np.array([1.0] * 20 + [-1.0] * 20)
    assert C.lag1(block) > 0.9 and C.runs_z(block) < -5
    r = np.random.default_rng(0).standard_normal(4000)
    assert abs(C.lag1(r)) < 4 / math.sqrt(4000) and abs(C.runs_z(r)) < 4
    assert math.isnan(C.runs_z([1.0, 1.0, -1.0])) and math.isnan(C.lag1([1.0, 2.0]))
    assert C.runs_z(np.r_[block, np.nan]) == C.runs_z(block) and C.lag1(np.r_[np.nan, block]) == C.lag1(block)


def test_at_bound_names_come_from_the_words():
    assert C._bounds_named(['at its bound: fwhm, tail', 'not converged']) == ['fwhm', 'tail']
    assert C._bounds_named([]) == []


# ---- the scatter's shape fitted once for the presets that share it
def test_the_scatter_shape_is_fitted_once_and_the_numbers_are_the_presets_own(monkeypatch):
    from test_scatter import EDGE, LINE, TRUE, edge_scan
    spectra, total, beams, _, _ = edge_scan(seed=8, below=(-0.12, -0.08), above=(0.1, 0.3))
    calls = []

    def fake(x, counts, e0, lo=2.4, hi=0.6, offset=None, angle0=None, lines=None, start=None, escape=None):
        calls.append(e0)
        return S.ScatterShape(e0, dict(TRUE), {}, 0.0, 1)
    monkeypatch.setattr(S, 'fit_scatter_shape', fake)
    opt = E.peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                             x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    gs, ts = _p('gauss-scatter'), _p('tail-scatter')
    c = C.compare([gs, ts, _p('gauss')], total, elements=spectra, line_options=opt, beam_kev=beams, edge_kev=EDGE)
    assert len(calls) == 4                                       # the sum's and three elements', once
    assert all(r.failed == '' for r in c.rows)
    assert c.row('tail-scatter').fit.scatter['shapes'] == c.row('gauss-scatter').fit.scatter['shapes']
    calls.clear()
    alone = E.fit_elements(spectra, total, P.to_options(ts, opt, beam_kev=beams, edge_kev=EDGE).elements)
    assert len(calls) == 4
    assert repr(c.row('tail-scatter').fit.combined) == repr(alone.combined)
    st = c.points['tail-scatter']['elements'][0]
    assert np.all(np.isfinite(st['elastic'][beams > EDGE])) and np.all(np.isfinite(st['shift_kev'][beams > EDGE]))
    src = c.scatter_source('tail-scatter', 1)
    assert src['shape'] is c.row('tail-scatter').fit.scatter['shapes'][2] and 'element 2' in src['source']
    assert src['fitted_by'] == 'gauss-scatter' and 'fitted once, by gauss-scatter' in src['source']
    assert 'the shape given' not in src['source']
    assert c.scatter_source('gauss-scatter', 1)['fitted_by'] == 'gauss-scatter'
    assert c.scatter_source('gauss') is None
    cv = c.curves('tail-scatter', 3, 0)
    assert cv['held'].sum() > 0
    assert np.allclose(cv['background'] + cv['core'] + cv['tail'] + cv['step'] + cv['held'], cv['model'],
                       rtol=1e-10, atol=1e-15)


def test_a_shape_that_cannot_be_had_is_shared_too(monkeypatch):
    # one element's shape fit fails: the shapes are still shared (that element's is None, as it would be again)
    from test_scatter import EDGE, LINE, TRUE, edge_scan
    spectra, total, beams, _, _ = edge_scan(seed=8, below=(-0.12, -0.08), above=(0.1, 0.3))
    calls = []

    def fake(x, counts, e0, lo=2.4, hi=0.6, offset=None, angle0=None, lines=None, start=None, escape=None):
        calls.append(e0)
        if len(calls) == 2:
            raise RuntimeError('no shape')
        return S.ScatterShape(e0, dict(TRUE), {}, 0.0, 1)
    monkeypatch.setattr(S, 'fit_scatter_shape', fake)
    opt = E.peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                             x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    c = C.compare([_p('gauss-scatter'), _p('tail-scatter')], total, elements=spectra, line_options=opt,
                  beam_kev=beams, edge_kev=EDGE)
    assert len(calls) == 4 and all(r.failed == '' for r in c.rows)
    sh = c.row('gauss-scatter').fit.scatter['shapes']
    assert sum(x is None for x in sh) == 1 and c.row('tail-scatter').fit.scatter['shapes'] == sh
    assert c.shape_from == {'tail-scatter': 'gauss-scatter'}
