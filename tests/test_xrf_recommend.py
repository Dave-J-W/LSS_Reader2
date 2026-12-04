# tests/test_xrf_recommend.py: the hybrid recommender as a contestant (tests/tools/xrf_recommend.py), its held-out
# runs (fitbench.grid, fitbench.runs) and its page (fitbench.recommend_report). Its truth scan is the adapters' AST
# test (tests/test_fitbench_adapters.py: test_the_tuned_fits_read_no_truth).
import copy
import csv
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from fitbench import ROOT, adapters, grid, paired, recommend_report, rules
from fitbench.engines import ENGINES
from fitbench.methods import METHODS, RECOMMENDER_IDS

TOOLS = Path(__file__).resolve().parent / 'tools'


@pytest.fixture(scope='module')
def tools():
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import xrf_recommend
    import xrf_tune
    return xrf_tune, xrf_recommend


def _series(xt, name='smooth', seed=5):
    cond = xt.xs.conditions()[name]
    spec = cond.spectrum()
    rng = np.random.default_rng([seed, 1])
    return cond, [spec] * cond.series, [spec.draw(rng) for _ in range(cond.series)]


def _table(area, fallback, error=None, scale=1.0):
    """A one-cell rule table for the time series: the overall cell only."""
    cell = dict(levels={}, n_conditions=10, own=True, scores=[], error_scores=[], conditions=[], area_method=area,
                error_method=error or area, fallback=list(fallback), error_scale=scale, medians={},
                reason='any conditions: a test table', error_reason='', gate='', cell='overall')
    return rules.RuleTable(dict(types={'time_series': dict(cells=[cell])}))


@pytest.fixture
def table_of(tools, monkeypatch):
    _, xr = tools

    def use(tab):
        monkeypatch.setattr(xr, '_TABLE', [tab])
    return use


# ---- the interface ---------------------------------------------------------------------------------------------

def test_the_recommender_is_registered_and_dispatched(tools):
    xt, xr = tools
    assert xt.TUNED['recommender'] is xr.recommend_t
    assert {e.id: e.status for e in ENGINES}['recommender'] == 'in_repo'
    by = {m.id: m for m in METHODS}
    assert {'recommender:type=time_series', 'recommender:type=single_spectrum'} <= set(RECOMMENDER_IDS)
    for mid in RECOMMENDER_IDS:
        m = by[mid]
        assert m.engine == 'recommender' and set(m.choices.values()) == {None}
        assert adapters.engine_of(mid) == 'recommender' and adapters.choices_of(mid) == dict(m.choices)
        typ, _, reader = mid[len('recommender:type='):].partition('/reader=')
        assert adapters.knobs(mid) == {'type': typ, 'reader': reader or '0'}
        assert adapters.format_id('recommender', adapters.knobs(mid)) == mid
    assert 'recommender' not in adapters.IN_REPO          # it is not realised from choices: it delegates
    # every type it can be asked for has a rule
    assert set(xr.TYPES) <= set(rules.read().types)
    assert {v for k, _, vs in adapters.KNOBS['recommender'] for v in vs if k == 'type'} == set(xr.TYPES)
    assert {m for m in RECOMMENDER_IDS if m.endswith('/reader=1')} == {
        'recommender:type=%s/reader=1' % t for t in xr.READER_TYPES}
    ok, notes = xt.available(list(RECOMMENDER_IDS))
    assert ok == list(RECOMMENDER_IDS) and notes == []
    with pytest.raises(ValueError):
        xt.run_method('recommender:type=nosuch', *_series(xt))


def test_it_is_deterministic(tools):
    xt, xr = tools
    cond, spectra, counts = _series(xt)
    n = len(xr.LOG)
    a = xt.run_method('recommender:type=time_series', cond, spectra, [c.copy() for c in counts])
    b = xt.run_method('recommender:type=time_series', cond, spectra, [c.copy() for c in counts])
    assert a == b and len(a) == len(counts) and all(v is not None for v in a)
    assert xr.LOG[n] == xr.LOG[n + 1]
    row = xr.LOG[n]
    assert row['type'] == 'time_series' and row['area_method'] and row['given'] == len(counts)
    assert all(row['recognised_' + ax] for ax in xr.xc.AXES)


def test_it_falls_back_where_the_area_method_gives_no_number(tools, table_of, monkeypatch):
    xt, xr = tools
    cond, spectra, counts = _series(xt)
    window = xt.run_method('window', cond, spectra, counts)
    p1p3 = xt.run_method('p1p3', cond, spectra, counts)
    table_of(_table('bayes:win=2/series=1', ['window'], scale=2.0))
    # the area method gives a number for the even spectra only: the odd ones take the fallback's, unscaled
    real = xt.TUNED['bayes']

    def half(cond, spectra, counts, **kw):
        got = real(cond, spectra, counts, **kw)
        return [v if i % 2 == 0 else None for i, v in enumerate(got)]
    monkeypatch.setitem(xt.TUNED, 'bayes', half)
    out = xr.recommend_t(cond, spectra, counts)
    area = half(cond, spectra, counts, win='2', series='1')
    for i, v in enumerate(out):
        if i % 2 == 0:
            assert v == (area[i][0], area[i][1] * 2.0)          # the area method's, its error scaled
        else:
            assert v == window[i]
    row = xr.LOG[-1]
    assert row['filled'] == 'bayes:win=2/series=1 (5); window (5)' and row['given'] == len(counts)
    # no number at all from the area method nor the fallback: the reader's p1p3
    monkeypatch.setitem(xt.TUNED, 'bayes', lambda cond, spectra, counts, **kw: [None] * len(counts))
    table_of(_table('bayes:win=2/series=1', ['bayes:win=3/series=1']))
    assert xr.recommend_t(cond, spectra, counts) == p1p3
    assert xr.LOG[-1]['filled'] == 'p1p3 (10)' and 'no number for 10 of 10' in xr.LOG[-1]['notes']
    # a method that fails, or whose packages do not import here, is skipped and said
    table_of(_table('nosuch:a=1', ['window']))
    assert xr.recommend_t(cond, spectra, counts) == window
    assert 'nosuch:a=1: its packages do not import here' in xr.LOG[-1]['notes']


def test_it_divides_each_method_by_the_bench_calibration(tools, table_of):
    xt, xr = tools
    cond, spectra, counts = _series(xt)
    table_of(_table('window', []))
    raw = xt.run_method('window', cond, spectra, counts)
    with xr.context(condition='smooth', replicate=3, purpose='data', k_of=lambda m: 4.0):
        got = xr.recommend_t(cond, spectra, counts)
    assert got == [(e / 4.0, s / 4.0) for e, s in raw]
    assert (xr.LOG[-1]['condition'], xr.LOG[-1]['replicate'], xr.LOG[-1]['purpose']) == ('smooth', 3, 'data')
    with xr.context(k_of=lambda m: 0.0):                    # no calibration: no number from it, the fallback's
        assert xr.recommend_t(cond, spectra, counts) == [None] * len(counts)
    assert 'no calibration' in xr.LOG[-1]['notes']


def test_unknown_levels_are_any_level(tools):
    """Unknown axes are taken as any level. The committed table now comes from the types runs: the time series'
    trend series have no level on any axis, so its one cell has every axis 'unknown' and agrees with any query (a
    recognised level included: before, the grid's time-series cells had known levels and a 'changing' series
    agreed with none, so it took the type's overall best; a deliberate change of this expectation). The case of a
    recognised level no cell has is now the single spectrum's, whose cells all have a stable or single series."""
    _, xr = tools
    tab = rules.read()
    cells = tab.types['time_series']['cells']
    big = max(cells[1:], key=lambda c: c['n_conditions'])
    # every axis unknown: the cell with the most tuning conditions among those that agree (all do)
    ch, how = xr.choose(tab, 'time_series', {a: 'unknown' for a in xr.xc.AXES})
    assert how.startswith('matched, the unknown axes') and ch.area_method == big['area_method']
    assert ch.n_conditions == big['n_conditions']
    # the big cell's levels but the detector unknown (the recogniser's usual answer): that cell
    q = {a: big['levels'].get(a, 'unknown') for a in xr.xc.AXES}
    q['detector'] = 'unknown'
    ch, how = xr.choose(tab, 'time_series', q)
    assert ch.area_method == big['area_method'] and ch.levels == big['levels']
    # a recognised level and the rest unknown: the big cell (its series stable) agrees with it. Since the trend's
    # conditions have levels (fitbench.levels.type_levels), the big cell's axes are known: a deliberate change
    q = {a: 'unknown' for a in xr.xc.AXES}
    q['series'] = big['levels']['series']
    assert big['levels']['series'] == 'stable' and big['levels']['detector'] == 'tailed'
    ch, how = xr.choose(tab, 'time_series', q)
    assert how.startswith('matched, the unknown axes') and ch.levels == big['levels']
    q['series'] = 'changing'
    ch, how = xr.choose(tab, 'time_series', q)
    assert how == "the type's overall best" and ch.area_method == cells[0]['area_method']
    # a recognised level no cell has: no cell agrees, so the type's overall best
    single = tab.types['single_spectrum']['cells']
    assert not any(c['levels'].get('series') in ('unknown', 'changing') for c in single[1:])
    ch, how = xr.choose(tab, 'single_spectrum', q)
    assert how == "the type's overall best" and ch.area_method == single[0]['area_method']
    with pytest.raises(ValueError):
        xr.choose(tab, 'nosuch', q)
    # everything known and matching a cell: rules.lookup's own choice
    full = dict(signal='mid', scatter_proximity='far', family_lines='single', neighbours='none', detector='tailed',
                calibration='exact', series='stable')
    ch, how = xr.choose(tab, 'time_series', full)
    assert how == 'matched' and ch == rules.lookup(tab, 'time_series', full) and ch.levels


def test_a_recogniser_failure_is_every_level_unknown(tools, monkeypatch):
    xt, xr = tools
    cond, spectra, counts = _series(xt)

    def boom(*a, **k):
        raise RuntimeError('no')
    monkeypatch.setattr(xr.xc, 'recognise', boom)
    out = xr.recommend_t(cond, spectra, counts, type='single_spectrum')
    assert all(v is not None for v in out)
    row = xr.LOG[-1]
    assert all(row['recognised_' + a] == 'unknown' for a in xr.xc.AXES) and 'failed' in row['recognition']


def test_what_it_is_told_is_the_stated_metadata(tools):
    xt, xr = tools
    cond, spectra, _ = _series(xt, 'zn_cu_1')
    told = xr.stated(cond, spectra)
    assert set(told) == {'energy', 'line_kev', 'fwhm_kev', 'beam_kev', 'angle_deg', 'detector', 'family',
                         'neighbours', 'box'}
    assert set(told['detector']) == {'fano', 'escape'}
    assert set(told['neighbours']) == {'Cu K'} and told['line_kev'] == cond.line
    # one element: the bench states an empty mapping, which the recogniser reads as no neighbours ('none'),
    # not as not stated ('unknown', the reader's case)
    cond, spectra, _ = _series(xt, 'smooth')
    assert xr.stated(cond, spectra)['neighbours'] == {}


def test_the_log_parts_are_joined_sorted(tools, tmp_path, monkeypatch):
    _, xr = tools
    monkeypatch.setenv(xr.LOG_ENV, str(tmp_path))
    rows = [dict(condition=c, replicate=r, purpose='data', type='time_series') for c, r in
            (('b', 10), ('a', 2), ('b', 9))]
    for r in rows:
        xr._log(r)
    assert len(list(tmp_path.glob('recommend_log.part*.csv'))) == 1
    path = xr.merge_logs(str(tmp_path))
    assert not list(tmp_path.glob('recommend_log.part*.csv'))
    with open(path, encoding='utf-8', newline='') as f:
        got = [(r['condition'], r['replicate']) for r in csv.DictReader(f)]
    assert got == [('a', '2'), ('b', '9'), ('b', '10')]
    assert xr.merge_logs(str(tmp_path)) is None


# ---- the held-out runs -------------------------------------------------------------------------------------

def test_the_heldout_runs_are_on_the_heldout_half_only():
    tab = rules.read()
    split = tab.data['split']
    held = set(split['synthetic']['scores']['held_out']) | set(split['synthetic']['series']['held_out'])
    tune = set(split['synthetic']['scores']['tuning']) | set(split['synthetic']['series']['tuning'])
    assert set(grid.HELDOUT_CONDITIONS['synthetic']) == held and not held & tune
    assert set(grid.HELDOUT_CONDITIONS['blanks']) == set(split['blanks']['held_out'])
    assert not set(grid.HELDOUT_CONDITIONS['blanks']) & set(split['blanks']['tuning'])
    # the split the committed results give is the same (rules.make_split, from names and factors alone)
    s = rules.make_split(paired.default_data())
    for c in grid.HELDOUT_CONDITIONS['synthetic']:
        kind = 'series' if c.startswith('xfntr_') else 'scores'
        assert s.half('synthetic', kind, c) == rules.HELD_OUT, c
    for b in grid.HELDOUT_CONDITIONS['blanks']:
        assert s.half('blanks', 'scores', b + '|Zn K|1000|0.1') == rules.HELD_OUT, b
    from fitbench.runs import GRID_RUNS
    runs = {r.id: r for r in GRID_RUNS}
    for bench in grid.BENCHES:
        r = runs[grid.heldout_folder(bench)]
        assert paired.is_heldout(r) and r.args == grid.heldout_args(bench) and r.env is None
        assert r.methods == tuple(grid.heldout_methods(bench))
        flag = '--conditions' if bench == 'synthetic' else '--blanks'
        assert r.args[r.args.index(flag) + 1].split(',') == list(grid.HELDOUT_CONDITIONS[bench])
        assert r.args[r.args.index('--grid-name') + 1] == grid.heldout_folder(bench)
        a = list(grid.args(bench))
        assert r.args[:len(grid.BENCH_ARGS[bench]) + 4] == tuple(a[:len(grid.BENCH_ARGS[bench]) + 4])
        assert paired._bench_of(r) == bench
        # neither the equal-terms page nor the rule table reads it
        assert r.id not in [x.id for x, _ in paired.grid_runs(bench) + paired.types_runs(bench)]
        assert r.id not in paired.default_data()


def test_the_heldout_runs_hold_every_engines_base_and_best_variant():
    side = recommend_report.side_methods()
    for bench in grid.BENCHES:
        ms = list(grid.HELDOUT_SIDE[bench]) + list(grid.HELDOUT_SHERPA[bench])
        assert sorted(ms) == sorted(side[bench]) and len(ms) == len(set(ms)), bench
        assert all(adapters.engine_of(m) == 'sherpa' for m in grid.HELDOUT_SHERPA[bench])
        assert not any(adapters.engine_of(m) == 'sherpa' for m in grid.HELDOUT_SIDE[bench])
        ms = grid.heldout_methods(bench)
        assert ms[:len(grid.HELDOUT_RECOMMENDERS[bench])] == list(grid.HELDOUT_RECOMMENDERS[bench])
        assert set(grid.HELDOUT_RECOMMENDERS[bench]) <= set(RECOMMENDER_IDS) and len(ms) == len(set(ms))
        for e, base in grid.ENGINE_BASE.items():
            assert base in ms or base in grid.HELDOUT_SHERPA[bench], (bench, e)


def test_the_heldout_types_runs_are_on_the_heldout_half_only(tools):
    """Backlog (phase 6 held-out runs, item 1): the types runs on the held-out half. Each tool's names are the
    committed split's held-out half of that tool's kind (rules.json, and rules.make_split on the committed runs):
    the trend's tau3x series, the detection limit's hard and measured, the EXAFS scans, the XFNTR curves; on the
    real blanks the held-out blanks. xrf_tune's slice hands each tool only its own names (the trend not 'hard',
    the detection limit's condition, though hard|tau1x's base)."""
    xt, _ = tools
    split = rules.read().data['split']
    s = rules.make_split(paired.default_data())
    sl = xt.types_slice(','.join(grid.HELDOUT_TYPES_CONDITIONS['synthetic']))
    for tool, kind in (('trend', 'trend'), ('detect', 'detect'), ('exafs', 'exafs'), ('xfntr', 'series')):
        assert sl[tool] == list(split['synthetic'][kind]['held_out']), tool
        assert all(s.half('synthetic', kind, c) == rules.HELD_OUT for c in sl[tool]), tool
    assert sorted(sum(sl.values(), [])) == sorted(grid.HELDOUT_TYPES_CONDITIONS['synthetic'])
    assert grid.HELDOUT_TYPES_CONDITIONS['blanks'] == tuple(split['blanks']['held_out'])
    for c in ('E9.2-d|Cu K|1000|3|tau1x', 'E6.1-d|La L|3000'):
        assert s.half('blanks', 'trend' if 'tau' in c else 'detect', c) == rules.HELD_OUT
    # a full trend name beside its base asks for that series alone; a base alone for all its series
    assert xt.types_slice('hard|tau3x,hard')['trend'] == ['hard|tau3x']
    assert xt.types_slice('hard')['trend'] == ['hard'] and xt.types_slice('hard')['detect'] == ['hard']
    from fitbench.runs import GRID_RUNS
    runs = {r.id: r for r in GRID_RUNS}
    for bench in grid.BENCHES:
        r = runs[grid.heldout_types_folder(bench)]
        assert paired.is_heldout(r) and r.env is None and r.args == grid.heldout_types_args(bench)
        assert r.methods == tuple(grid.heldout_types_methods(bench))
        a = list(r.args)
        assert a[a.index('--stage') + 1] == 'types' and a[a.index('--types-name') + 1] == r.id
        flag = '--conditions' if bench == 'synthetic' else '--blanks'
        assert a[a.index(flag) + 1].split(',') == list(grid.HELDOUT_TYPES_CONDITIONS[bench])
        # the types runs' own arguments, so the same draws (the tools seed each condition by its full design)
        t = list(grid.types_args(bench))
        assert a[a.index('--trend-replicates'):a.index(flag)] == t[t.index('--trend-replicates'):t.index('--methods')]
        assert r.id not in [x.id for x, _ in paired.grid_runs(bench) + paired.types_runs(bench)]
        assert r.id not in paired.default_data()


def test_the_heldout_types_runs_hold_every_engines_base_and_best_variant():
    side = recommend_report.side_methods(sections=recommend_report.TYPES_SECTIONS)
    for bench in grid.BENCHES:
        ms = list(grid.HELDOUT_TYPES_SIDE[bench]) + list(grid.HELDOUT_TYPES_SHERPA[bench])
        assert sorted(ms) == sorted(side[bench]) and len(ms) == len(set(ms)), bench
        assert all(adapters.engine_of(m) == 'sherpa' for m in grid.HELDOUT_TYPES_SHERPA[bench])
        assert not any(adapters.engine_of(m) == 'sherpa' for m in grid.HELDOUT_TYPES_SIDE[bench])
        ms = grid.heldout_types_methods(bench)
        assert ms[:len(grid.HELDOUT_TYPES_RECOMMENDERS[bench])] == list(grid.HELDOUT_TYPES_RECOMMENDERS[bench])
        assert set(grid.HELDOUT_TYPES_RECOMMENDERS[bench]) <= set(RECOMMENDER_IDS) and len(ms) == len(set(ms))


def test_a_types_tool_runs_only_its_own_recommender(tools):
    xt, _ = tools
    ms = ','.join(grid.heldout_types_methods('synthetic'))
    got = {t: xt.tool_methods(ms, t).split(',') for t in xt.TOOL_TYPE}
    rec = lambda t: [m for m in got[t] if m.startswith('recommender:')]
    assert rec('trend') == ['recommender:type=time_series', 'recommender:type=time_series/reader=1']
    assert rec('detect') == ['recommender:type=detection_limit']
    assert rec('xfntr') == ['recommender:type=xfntr', 'recommender:type=xfntr/reader=1']
    assert rec('exafs') == []
    for t in got:
        assert [m for m in got[t] if not m.startswith('recommender:')] == list(grid.HELDOUT_TYPES_SIDE['synthetic'])
    # a committed types run's methods (no recommender) are passed on whole
    plain = ','.join(grid.methods('synthetic', 3))
    assert all(xt.tool_methods(plain, t) == plain for t in xt.TOOL_TYPE)
    # the context the trend and detection-limit tools fit a replicate in: nothing without a recommender
    import xrf_recommend
    cond = xt.xs.conditions()['smooth']
    with xt.recommend_context('smooth', cond, 3, ['p1p3']):
        assert 'k_of' not in xrf_recommend._CONTEXT
    with xt.recommend_context('smooth', cond, 3, ['recommender:type=time_series']):
        assert xrf_recommend._CONTEXT['condition'] == 'smooth' and xrf_recommend._CONTEXT['replicate'] == 3
        assert xrf_recommend._CONTEXT['purpose'] == 'data' and callable(xrf_recommend._CONTEXT['k_of'])
    assert 'k_of' not in xrf_recommend._CONTEXT


def test_the_page_reads_the_heldout_types_run(tmp_path):
    """The detection limit and the rate on the held-out half from a fixture held-out types run: the recommender's
    rows copy p1p3's of the committed types run on the held-out blanks, so its medians are p1p3's; the grid's
    false-signal and per-spectrum sections stay as their own labelled sections."""
    data = paired.default_data()
    t = data['types_blanks']
    held = lambda c: c.split('|')[0] in grid.HELDOUT_CONDITIONS['blanks']
    h = {'conditions.csv': [r for r in t['conditions.csv'] if held(r['condition'])], 'log': [
        dict(condition='E9.2-d|Cu K|1000|3|tau3x', replicate='0', purpose='data', type='time_series', spectra='10',
             given='10', area_method='p1p3', filled='p1p3 (10)', tool='trend',
             **{'recognised_' + a: 'unknown' for a in recommend_report.L.AXES})]}
    for kind, (rid, extra) in (('trend', ('recommender:type=time_series', 'recommender:type=time_series/reader=1')),
                               ('detect', ('recommender:type=detection_limit', None))):
        f = paired.TYPE_FILES[kind]
        h[f] = [dict(r, method=m, run=grid.heldout_types_folder('blanks')) for r in t[f]
                if r['method'] == 'p1p3' and held(r['condition']) for m in (rid, extra) if m]
        h[f] += [dict(r, run=grid.heldout_types_folder('blanks')) for r in t[f]
                 if r['method'] == 'p1p3' and held(r['condition'])]
    for typ, kind in (('time_series', 'trend'), ('detection_limit', 'detect')):
        st = recommend_report.standing('blanks', typ, kind, h, data)
        names = [m for _, _, m, _ in st['entries']]
        assert names[0] == recommend_report.recommender_id(typ) and 'p1p3' in names
        assert st['conditions'] == 10
        i = names.index('p1p3')
        for name, n, cells in st['scores']:
            assert cells[0][0] == cells[i][0], name
        froms = dict((m, f) for _, _, m, f in st['entries'])
        assert froms[names[0]] == froms['p1p3'] == grid.heldout_types_folder('blanks')
        assert 'types_blanks_4' in froms['sherpa:stat=wstat/bkg=template']
    text = recommend_report.page({b: None for b in grid.BENCHES}, data, types={'blanks': h, 'synthetic': None})
    for words in ("### Detection limit, real blanks with a synthetic line: false alarms, detection power",
                  "### Detection limit, real blanks with a synthetic line: the false signal (the grid runs)",
                  "### Burn test, real blanks with a synthetic line: the rate over the series",
                  "### Burn test, real blanks with a synthetic line: each spectrum's estimate (the grid runs)",
                  "the trend series (each condition's levels its base", "the experiment types' series"):
        assert words in text, words
    assert '`heldout_types_synthetic` has no results' in text
    assert '"smooth|tau3x,hard|tau3x' in text            # the command quotes the names with '|'


# ---- the page ------------------------------------------------------------------------------------------------

def _log_row(cond, rep, typ, area, filled, rec):
    row = dict(condition=cond, replicate=str(rep), purpose='data', type=typ, spectra='10', given='10',
               area_method=area, filled=filled)
    row.update({'recognised_' + a: v for a, v in rec.items()})
    return row


def test_the_recognition_errors_and_the_choices():
    truth = {'conditions.csv': [dict(condition='smooth', factor='core', target='Zn K',
                                     describe='Zn 1e3 on 1e6 elastic, valence Compton only, ideal detector',
                                     line_kev='8.63106', fwhm_kev='0.185714', box='2', series='10', beam_kev='10')]}
    lv = recommend_report.L.levels(None, truth['conditions.csv'][0])
    wrong_signal = dict(lv, signal='low' if lv['signal'] != 'low' else 'high', detector='unknown')
    log = [_log_row('smooth', 0, 'time_series', 'p1p2p3', 'p1p2p3 (10)', lv),
           _log_row('smooth', 0, 'single_spectrum', 'readereach:m=p1p2p3', 'readereach:m=p1p2p3 (10)', lv),
           _log_row('smooth', 1, 'time_series', 'bayes:win=2/series=1', 'bayes:win=2/series=1 (6); p1p3 (4)',
                    wrong_signal),
           dict(_log_row('smooth', '', 'time_series', 'x', 'x (3)', lv), purpose='calibration')]
    conf = recommend_report.confusion(log, truth)
    assert sum(conf['signal'].values()) == 2                     # each series once, the calibration left out
    n, known, wrong, unknown = recommend_report.rates(conf['signal'])
    assert (n, known, wrong, unknown) == (2, 2, 1, 0)
    if lv['detector'] != 'unknown':
        assert recommend_report.rates(conf['detector'])[3] == 1
    chosen, gave = recommend_report.choices(log)
    assert chosen['time_series'] == {'p1p2p3': 1, 'bayes:win=2/series=1': 1}
    assert gave['time_series'] == {'p1p2p3': 10, 'bayes:win=2/series=1': 6, 'p1p3': 4}


def test_the_page_says_the_table_saw_only_the_tuning_half(tmp_path):
    text = recommend_report.page({b: None for b in grid.BENCHES})
    assert 'built only on the tuning half' in text and 'Not run yet' in text
    for bench in grid.BENCHES:
        assert '--grid-name %s' % grid.heldout_folder(bench) in text
    assert not re.search(r'(^|[\s`(])[A-Za-z]:[\\/]', text)          # no local path
    committed = ROOT / recommend_report.PAGE
    assert committed.exists()
    out = tmp_path / 'recommender.md'
    from fitbench.__main__ import main
    assert main(['recommender', '--out', str(out)]) == 0
    lf = lambda b: b.replace(b'\r\n', b'\n')
    assert lf(committed.read_bytes()) == lf(out.read_bytes()), 'recommender.md is stale: python -m fitbench recommender'


def test_the_standing_puts_the_recommender_beside_the_engines(tmp_path):
    """The held-out table from a fixture held-out run: the recommender's row copies p1p2p3's on two held-out
    conditions of the synthetic grid, so its medians are p1p2p3's."""
    data = paired.default_data()
    g = data['grid_synthetic']
    held = [c for c in grid.HELDOUT_CONDITIONS['synthetic'][:3]]
    rows = [dict(r, method='recommender:type=time_series', run='heldout_synthetic')
            for r in g['scores.csv'] if r['method'] == 'p1p2p3' and r['condition'] in held]
    robust = [dict(r, method='recommender:type=time_series', run='heldout_synthetic')
              for r in g['robust.csv'] if r['method'] == 'p1p2p3' and r['condition'] in held]
    tuning = [dict(r, method='recommender:type=time_series', run='heldout_synthetic', bias='9')
              for r in g['scores.csv'] if r['method'] == 'p1p2p3' and r['condition'] == 'clean']
    h = {'scores.csv': rows + tuning, 'robust.csv': robust, 'conditions.csv': g['conditions.csv'], 'log': []}
    st = recommend_report.standing('synthetic', 'time_series', 'scores', h, data)
    names = [m for _, _, m, _ in st['entries']]
    assert names[0] == 'recommender:type=time_series' and 'p1p2p3' in names
    assert st['conditions'] == len(held)                 # the tuning condition 'clean' is never scored
    i = names.index('p1p2p3')
    for name, n, cells in st['scores']:
        assert cells[0][0] == cells[i][0], name
    assert not math.isnan(st['scores'][0][2][0][0])
    text = recommend_report.page({'synthetic': copy.deepcopy(h), 'blanks': None}, data)
    assert "**the bench's recommender**" in text and '**the recommender**' not in text


# ---- review round 1 ---------------------------------------------------------------------------------------------

def _two_cell_table():
    """A wide cell (10 conditions) and a narrower one inside it (4): the narrower names one more level."""
    def cell(levels, n, area):
        return dict(levels=levels, n_conditions=n, own=True, scores=[], error_scores=[], conditions=[],
                    area_method=area, error_method=area, fallback=[], error_scale=1.0, medians={},
                    reason='%s: a test cell' % area, error_reason='', gate='')
    unknown = {a: 'unknown' for a in rules.L.AXES}
    wide = dict(unknown, signal='mid', series='stable', detector='tailed')
    narrow = dict(wide, calibration='exact')
    cells = [dict(cell({}, 20, 'p1p3'), cell='overall'), cell(wide, 10, 'window'), cell(narrow, 4, 'p1p2p3')]
    return rules.RuleTable(dict(min_conditions=3, types={'time_series': dict(cells=cells)}))


def test_the_filling_cell_itself_is_chosen(tools):
    """An unknown axis: the agreeing cell with the most conditions is the choice; the levels it fills in do not then
    select a narrower cell (before the review, filling the detector from the wide cell picked the narrow one).
    The reader's lookup is the same."""
    import json
    from lss_core.fitcore import fluorescence as fluo
    _, xr = tools
    tab = _two_cell_table()
    q = dict({a: 'unknown' for a in xr.xc.AXES}, signal='mid', series='stable', calibration='exact')
    ch, how = xr.choose(tab, 'time_series', q)
    assert how == 'matched, the unknown axes taken as any level' and ch.area_method == 'window'
    assert ch.n_conditions == 10 and ch.reason.startswith('window: a test cell')
    mine = json.loads(rules.reader_table(tab))
    got, how2 = fluo.choose_rule(mine, 'time_series', q)
    assert (got['area_method'], got['n_conditions'], how2) == ('window', 10, how)
    # all known: the narrow cell matches and names more levels
    full = dict(q, detector='tailed', family_lines='single', neighbours='none', scatter_proximity='far')
    assert xr.choose(tab, 'time_series', full)[0].area_method == 'p1p2p3'


def test_the_error_method_runs_only_where_needed(tools, table_of, monkeypatch):
    xt, xr = tools
    cond, spectra, counts = _series(xt)
    window = xt.run_method('window', cond, spectra, counts)
    p1p3 = xt.run_method('p1p3', cond, spectra, counts)
    runs = []
    real = xr.run

    def counted(method, *a):
        runs.append(method)
        return real(method, *a)
    monkeypatch.setattr(xr, 'run', counted)
    # the area method gives every error: the error method is not run, even with a scale
    table_of(_table('window', [], error='p1p3', scale=1.5))
    out = xr.recommend_t(cond, spectra, counts)
    assert runs == ['window'] and out == [(e, s * 1.5) for e, s in window]
    # the area method gives no error for the odd spectra: the error method runs once, for those
    real_run = xt.run_method

    def no_odd_errors(method, *a):
        got = real_run(method, *a)
        if method == 'window':
            return [(v[0], math.nan if i % 2 else v[1]) for i, v in enumerate(got)]
        return got
    monkeypatch.setattr(xt, 'run_method', no_odd_errors)
    runs.clear()
    out = xr.recommend_t(cond, spectra, counts)
    assert runs == ['window', 'p1p3']
    assert all(out[i][1] == (p1p3[i][1] if i % 2 else window[i][1] * 1.5) for i in range(len(out)))


def test_the_bench_calibrate_wrapper(tools, table_of, monkeypatch):
    xt, xr = tools
    cond = xt.xs.conditions()['smooth']
    seen = []

    def stub(name, c, methods):
        seen.append((name, list(methods), dict(xr._CONTEXT)))
        return name, {m: (2.0, 0.0) for m in methods}
    monkeypatch.setattr(xt, '_ORIGINAL_CALIBRATE', stub)
    assert xt.calibrate('smooth', cond, ['window']) == ('smooth', {'window': (2.0, 0.0)})
    assert seen == [('smooth', ['window'], {})]          # no recommender: passed through, no context
    monkeypatch.undo()
    table_of(_table('window', []))
    xt._K.clear()
    name, ks = xt.calibrate('smooth', cond, ['recommender:type=time_series'])
    assert ks['recommender:type=time_series'][0] == pytest.approx(1.0, rel=1e-9)   # each method divided by its k
    assert xr._CONTEXT == {}


def test_each_replicate_runs_in_the_recommenders_context(tools):
    xt, xr = tools
    cond = xt.xs.conditions()['smooth']
    calls = []

    def run(args):
        calls.append((list(args[3]), dict(xr._CONTEXT)))
        return [('row', r) for r in args[3]]
    rows = xt._each_replicate(run, ('smooth', cond, ['recommender:type=time_series'], [0, 1], 0))
    assert rows == [('row', 0), ('row', 1)] and [c[0] for c in calls] == [[0], [1]]
    for rep, (_, ctx) in enumerate(calls):
        assert (ctx['condition'], ctx['replicate'], ctx['purpose']) == ('smooth', rep, 'data')
        assert callable(ctx['k_of'])
    calls.clear()
    xt._each_replicate(run, ('smooth', cond, ['window'], [0, 1], 0))
    assert calls == [([0, 1], {})]                       # no method reads the replicate: one run, no context
    assert xr._CONTEXT == {}


def test_recommend_log_joins_the_workers_parts(tools, tmp_path, monkeypatch):
    import os
    xt, xr = tools
    monkeypatch.delenv(xr.LOG_ENV, raising=False)
    with xt.recommend_log(str(tmp_path / 'none'), 'window,p1p3'):
        assert xr.LOG_ENV not in os.environ
    assert not (tmp_path / 'none').exists()
    folder = tmp_path / 'run'
    with xt.recommend_log(str(folder), 'window,recommender:type=time_series'):
        assert os.environ[xr.LOG_ENV] == os.path.abspath(str(folder))
        xr._log(dict(condition='a', replicate=1, purpose='data', type='time_series'))
    assert xr.LOG_ENV not in os.environ
    assert (folder / xr.LOG_FILE).exists() and not list(folder.glob('recommend_log.part*.csv'))


def test_the_tuning_recognition_is_on_the_tuning_half_and_on_the_page():
    """The committed recognition of the tuning half (where the recogniser's thresholds were set): no held-out
    condition in it, and the page shows it."""
    rows = recommend_report.read_tuning_recognition()
    assert rows
    t = rules.read().data['split']
    held = set(t['synthetic']['scores']['held_out']) | set(t['synthetic'].get('series', {}).get('held_out', ()))
    assert not {r['condition'] for r in rows if r['bench'] == 'synthetic'} & held
    assert all(r['condition'].split('|')[0] in t['blanks']['tuning'] for r in rows if r['bench'] == 'blanks')
    text = (ROOT / recommend_report.PAGE).read_text(encoding='utf-8')
    assert '## Its recognition on the tuning half' in text
    assert "recogniser's thresholds" in text and 'set on the tuning half' in text


# ---- review round 2 ---------------------------------------------------------------------------------------------

def test_the_readers_option_is_the_readers_own_code_path(tools, monkeypatch):
    """recommender:type=X/reader=1 calls lss_core.fitcore.fluorescence.fit_line_series_recommended on the spectra, with the
    noise set (the bench states the detector), no neighbours, and the reader's default as the last resort; its
    numbers are that function's, times the bench's scale, divided by the bench's calibration of what ran."""
    from lss_core.fitcore import fluorescence as fluo, peaks
    xt, xr = tools
    cond, spectra, counts = _series(xt)
    calls = []
    real = fluo.fit_line_series_recommended

    def spy(data, options, **kw):
        calls.append(kw)
        return real(data, options, **kw)
    monkeypatch.setattr(fluo, 'fit_line_series_recommended', spy)
    out = xt.run_method('recommender:type=time_series/reader=1', cond, spectra, counts)
    assert len(calls) == 1 and calls[0]['noise_set'] is True and calls[0]['experiment_type'] == 'time_series'
    assert calls[0]['beam_kev'] == cond.beam.energy and calls[0]['noise_kev'] == cond.detector.noise
    assert 'neighbours' not in calls[0] and 'rules' not in calls[0]       # the reader's copy of the table
    data = [xt.xs._normalise(c, spectra[0].calib) for c in counts]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                         x_range=cond.box_range(), window=50.0)
    both = real(data, o, noise_kev=cond.detector.noise, beam_kev=cond.beam.energy, experiment_type='time_series',
                noise_set=True)
    want = [(r.peaks[both['j']].area / both['step'] * xt.xs.SCALE, r.peaks[both['j']].area_err / both['step']
             * xt.xs.SCALE) for r in both['each']]
    assert out == want and len(out) == len(counts)
    row = xr.LOG[-1]
    assert row['reader'] == '1' and row['given'] == len(counts)
    assert row['filled'].startswith(xr._reader_bench_id(both, 'time_series'))
    assert row['recognised_neighbours'] == 'unknown'                       # the reader states none
    # one spectrum at a time for a single spectrum, each divided by the k of what ran there
    calls.clear()
    with xr.context(k_of=lambda m: 2.0):
        one = xt.run_method('recommender:type=single_spectrum/reader=1', cond, spectra, counts)
    assert len(calls) == len(counts) and all(c['experiment_type'] == 'single_spectrum' for c in calls)
    assert all(v is not None for v in one)
    assert xr.LOG[-1]['filled'].startswith('readereach:m=')
    with pytest.raises(ValueError):
        xr.recommend_t(cond, spectra, counts, type='detection_limit', reader='1')
    with pytest.raises(ValueError):
        xr.recommend_t(cond, spectra, counts, reader='2')


def test_the_readers_bench_id(tools):
    _, xr = tools
    as_set = dict(poisson=True, detector_width=False, strip_escapes=True, credible=True)
    assert xr._reader_bench_id(dict(method='default', fit=as_set), 'time_series') == 'p1p3+credible'
    assert xr._reader_bench_id(dict(method='default', fit=as_set), 'single_spectrum') == 'readereach:m=p1p3+credible'
    assert xr._reader_bench_id(dict(method='p1p2p3', fit={}), 'xfntr') == 'p1p2p3'
    assert xr._reader_bench_id(dict(method='readereach:m=p1p2p3', fit={}), 'single_spectrum') == \
        'readereach:m=p1p2p3'


def test_the_heldout_runs_score_the_readers_option_beside_the_benchs():
    for bench, types in (('synthetic', ('time_series', 'single_spectrum', 'xfntr')),
                         ('blanks', ('time_series', 'single_spectrum'))):
        got = {m for m in grid.HELDOUT_RECOMMENDERS[bench] if m.endswith('/reader=1')}
        assert got == {recommend_report.reader_option_id(t) for t in types}, bench
        assert all(recommend_report.recommender_id(t) in grid.HELDOUT_RECOMMENDERS[bench] for t in types)


def test_the_page_shows_both_recommenders():
    data = paired.default_data()
    g = data['grid_synthetic']
    held = list(grid.HELDOUT_CONDITIONS['synthetic'][:3])
    rows, robust = [], []
    for mid, like in (('recommender:type=time_series', 'p1p2p3'), ('recommender:type=time_series/reader=1', 'p1p3')):
        rows += [dict(r, method=mid, run='heldout_synthetic') for r in g['scores.csv']
                 if r['method'] == like and r['condition'] in held]
        robust += [dict(r, method=mid, run='heldout_synthetic') for r in g['robust.csv']
                   if r['method'] == like and r['condition'] in held]
    h = {'scores.csv': rows, 'robust.csv': robust, 'conditions.csv': g['conditions.csv'],
         'log': [dict(_log_row('smooth', 0, 'time_series', 'p1p2p3', 'p1p2p3 (10)', {}), reader='0'),
                 dict(_log_row('smooth', 0, 'time_series', 'bayes:win=2/series=1', 'p1p3 (10)', {}), reader='1')]}
    st = recommend_report.standing('synthetic', 'time_series', 'scores', h, data)
    assert [e[0] for e in st['entries'][:2]] == [recommend_report.RECOMMENDER, recommend_report.READER_OPTION]
    text = recommend_report.page({'synthetic': copy.deepcopy(h), 'blanks': None}, data)
    assert "**the bench's recommender**" in text and "**the reader's option**" in text
    assert "the bench's recommender is" in text and "the reader's option is" in text
    assert 'lies between' not in text and 'names a Sherpa method' not in text
    chosen, gave = recommend_report.choices(h['log'])
    assert gave["time_series (the reader's option)"] == {'p1p3': 10} and gave['time_series'] == {'p1p2p3': 10}
    # the confusion is the bench's recommender's recognition alone
    assert sum(recommend_report.confusion(h['log'], h)['signal'].values()) == 1


def test_the_page_says_the_calibration_axis_reads_most_real_blanks_as_an_offset():
    rows = recommend_report.read_tuning_recognition()
    blanks = [r for r in rows if r['bench'] == 'blanks']
    off = sum(r['recognised_calibration'] == 'offset_error' for r in blanks)
    text = (ROOT / recommend_report.PAGE).read_text(encoding='utf-8')
    assert 'reads %d of the %d tuning real-blank series as offset_error' % (off, len(blanks)) in text
    assert (off, len(blanks)) == (80, 112)


@pytest.mark.slow
def test_a_few_rows_of_the_tuning_recognition_are_current(tools):
    """Recompute a few rows of recognition_tuning.csv (the recogniser on the tuning half, drawn as
    ``tuning_recognition`` draws them: replicate 0 of each) and compare them with the committed file."""
    _, xr = tools
    committed = {(r['bench'], r['condition'], r['replicate']): r for r in recommend_report.read_tuning_recognition()}
    got = xr.tuning_recognition(replicates=(1, 1))
    picks = [r for r in got if r['condition'] in ('clean', 'zn_cu_0.3', 'as_by_pb', 'xfntr_smooth')
             or r['condition'].startswith('E9.2-c|Ni K|3000|')]
    assert len(picks) >= 4
    for r in picks:
        want = committed[(r['bench'], r['condition'], str(r['replicate']))]
        assert {k: str(v) for k, v in r.items()} == {k: want[k] for k in r}, r['condition']
