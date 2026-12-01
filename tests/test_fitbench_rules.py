# tests/test_fitbench_rules.py: the recommender's rule table (fitbench.rules). No engine is needed: the rule is
# checked on a small fixture written as run folders, and the split on the committed grid runs.
import csv
import json

import pytest

from fitbench import ROOT, paired, rules
from fitbench.levels import AXES

A, B, C = 'xeray:win=2/wt=0', 'pymca:tails=0/bg=s30', 'readereach:m=p1p3'
D = 'p1p3'      # takes the series step: not recommended for a single spectrum
COUNTS = ('counts_30', 'counts_60', 'counts_100', 'counts_200', 'counts_400', 'counts_1000', 'counts_3000',
          'counts_10000')
TUNING = ('counts_30', 'counts_100', 'counts_400', 'counts_3000')   # every second in design order, from the first

# per method: bias, bias SE, SD, pull SD, coverage. A and C level on |bias| within the SE; C has the smaller SD,
# A the better coverage and honest pulls; D the best of all but not recommended for a single spectrum.
GOOD = {A: (0.010, 0.001, 0.05, 1.0, 0.68), B: (0.050, 0.001, 0.05, 1.0, 0.60),
        C: (0.0105, 0.001, 0.02, 1.5, 0.50), D: (0.0, 0.001, 0.01, 1.0, 0.68)}
SCORE_COLS = ('condition', 'factor', 'method', 'n', 'failed', 'bias', 'bias_se', 'sd', 'pull_sd')
ROBUST_COLS = ('condition', 'method', 'n', 'failed', 'median_rel', 'median_pull', 'robust_pull_sd', 'coverage_68')


def _write(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _conditions():
    with open(ROOT / 'docs/studies/fitbench/equal_terms/grid_synthetic/conditions.csv', encoding='utf-8',
              newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['condition'] in COUNTS]
    return list(rows[0]), rows


def _grid(tmp_path, change=None, extra=None):
    """A synthetic grid run (as grid_synthetic) on the counts factor; ``change``: {(condition, method): {col: v}};
    ``extra``: more methods, as GOOD gives them."""
    folder = tmp_path / 'grid_synthetic'
    cols, conds = _conditions()
    _write(folder / 'conditions.csv', cols, conds)
    scores, robust = [], []
    for c in COUNTS:
        for m, (b, se, sd, pull, cov) in dict(GOOD, **(extra or {})).items():
            s = dict(condition=c, factor='counts', method=m, n=200, failed=0, bias=b, bias_se=se, sd=sd,
                     pull_sd=pull)
            r = dict(condition=c, method=m, n=200, failed=0, median_rel=b, median_pull=0, robust_pull_sd=pull,
                     coverage_68=cov)
            for k, v in ((change or {}).get((c, m)) or {}).items():
                (s if k in s else r)[k] = v
            scores.append(s)
            robust.append(r)
    _write(folder / 'scores.csv', SCORE_COLS, scores)
    _write(folder / 'robust.csv', ROBUST_COLS, robust)
    return {'grid_synthetic': paired.load(folder, 'grid_synthetic')}


def _table(results):
    return rules.build(results, rules.make_split(results))


def _overall(table, x):
    return table.types[x]['cells'][0]


def test_the_fixture_methods_are_as_meant():
    assert all(paired.recommended('single_spectrum', m) for m in (A, B, C))
    assert not paired.recommended('single_spectrum', D)


def test_the_split_alternates_within_the_factor(tmp_path):
    s = rules.make_split(_grid(tmp_path))
    got = {c: s.half('synthetic', 'scores', c) for c in COUNTS}
    assert [c for c, h in got.items() if h == rules.TUNING] == list(TUNING)
    assert all(h == rules.HELD_OUT for c, h in got.items() if c not in TUNING)
    assert s.half('synthetic', 'scores', 'not_in_the_design') is None


def test_the_rule_on_a_small_fixture(tmp_path):
    t = _table(_grid(tmp_path))
    # time series (grid section: bias, precision, pull SD): D is allowed; it has the smallest |bias| outright
    ts = _overall(t, 'time_series')
    assert ts['n_conditions'] == 4 and ts['area_method'] == D
    # single spectrum: D is out; A and C level on |bias| within the SE, then the coverage decides for A
    ss = _overall(t, 'single_spectrum')
    assert ss['area_method'] == A and ss['fallback'] == [C, B]
    assert 'coverage' in ss['reason'] and '4 matching tuning conditions' in ss['reason']
    assert ss['error_method'] == A and ss['error_scale'] == 1.0     # its pulls are honest


def test_the_error_method_and_the_scale_when_they_differ(tmp_path):
    # without D, time series: A and C level on |bias|, C has the smaller SD: area C; the error bar: A's coverage
    change = {(c, D): {'bias': 0.5, 'coverage_68': 0.3} for c in COUNTS}
    t = _table(_grid(tmp_path, change))
    ts = _overall(t, 'time_series')
    assert ts['area_method'] == C and ts['error_method'] == A
    assert ts['error_scale'] == pytest.approx(1.5 / 1.0)
    assert '× 1.5' in ts['error_reason']


def test_a_held_out_row_cannot_change_the_table(tmp_path):
    base = _table(_grid(tmp_path / 'a')).to_json()
    held = {(c, B): {'bias': 0.0, 'sd': 0.001, 'coverage_68': 0.68} for c in COUNTS if c not in TUNING}
    assert _table(_grid(tmp_path / 'b', held)).to_json().replace('/b/', '/a/') == base
    tuned = {(c, B): {'bias': 0.0, 'sd': 0.001, 'coverage_68': 0.68} for c in TUNING}
    assert _table(_grid(tmp_path / 'c', tuned)).to_json() != base


def test_a_held_out_row_of_the_committed_grid_cannot_change_the_table():
    data = {k: v for k, v in paired.default_data().items() if k.startswith('grid_')}
    split = rules.make_split(data)
    base = rules.build(data, split).to_json()
    held = {c for c, _, h in split.synthetic['scores'] if h == rules.HELD_OUT}
    assert 'smooth' in held
    changed = {}
    for k, d in data.items():
        d = dict(d)
        d['scores.csv'] = [dict(r, bias='0', sd='0.0001', pull_sd='1') if r['condition'] in held else r
                           for r in d['scores.csv']]
        changed[k] = d
    assert rules.build(changed, rules.make_split(changed)).to_json() == base


def test_only_recommended_methods_are_chosen(tmp_path):
    t = _table(_grid(tmp_path))
    for c in t.types['single_spectrum']['cells']:
        for m in [c['area_method'], c['error_method']] + c['fallback']:
            assert paired.recommended('single_spectrum', m)
    data = {k: v for k, v in paired.default_data().items() if k.startswith('grid_')}
    t = _table(data)
    for x, tt in t.types.items():
        for c in tt['cells']:
            for m in [c['area_method'], c['error_method']] + c['fallback']:
                assert m is None or paired.recommended(x, m)


def test_a_cell_with_too_few_conditions_falls_back_to_the_overall_best(tmp_path):
    t = _table(_grid(tmp_path))
    cells = t.types['single_spectrum']['cells']
    low = [c for c in cells[1:] if c['levels']['signal'] == 'low']
    mid = [c for c in cells[1:] if c['levels']['signal'] == 'mid']
    assert len(low) == 1 and low[0]['n_conditions'] == 1 and not low[0]['own']
    assert low[0]['area_method'] == cells[0]['area_method'] and 'fewer than 3' in low[0]['reason']
    assert len(mid) == 1 and mid[0]['n_conditions'] == 3 and mid[0]['own']
    q = dict(mid[0]['levels'])
    got = rules.lookup(t, 'single_spectrum', q)
    assert got.own and got.n_conditions == 3 and got.area_method == mid[0]['area_method']
    assert got.reason.startswith('middling counts, far from the excitation scatter')
    q['signal'] = 'low'
    got = rules.lookup(t, 'single_spectrum', q)
    assert not got.own and got.area_method == cells[0]['area_method']
    got = rules.lookup(t, 'single_spectrum', {a: 'nothing like it' for a in AXES})
    assert not got.own and got.reason.startswith('no cell matches')
    # a type with no tuning rows yet gives no method, and says so
    got = rules.lookup(t, 'exafs', {})
    assert got.area_method is None and 'no rule' in got.reason


def _trend(tmp_path, run='types_synthetic'):
    """A types run with only the trend's files: six series conditions, every second one tuning."""
    folder = tmp_path / run
    names = ['%s|tau%dx' % (n, f) for n in ('smooth', 'hard', 'counts_300') for f in (1, 3)]
    _write(folder / 'trend' / 'conditions.csv', ('condition', 'bench', 'describe', 'points'),
           [dict(condition=n, bench='synthetic', describe='a trend', points=10) for n in names])
    cols = ('condition', 'bench', 'method', 'points', 'n_series', 'failed_points', 'failed_series', 'rate_bias',
            'rate_bias_se', 'rate_sd', 'n_pull', 'rate_pull_sd')
    rows = [dict(condition=n, bench='synthetic', method=m, points=10, n_series=20, failed_points=0,
                 failed_series=0, rate_bias=b, rate_bias_se=0.001, rate_sd=0.05, n_pull=20, rate_pull_sd=1.0)
            for n in names for m, b in ((A, 0.02), (B, 0.001), (C, 0.03))]
    _write(folder / 'trend' / 'trend_scores.csv', cols, rows)
    return names, {run: paired.load(folder, run)}


def test_a_types_run_is_used_for_its_type_when_it_appears(tmp_path):
    grid = _grid(tmp_path)
    assert _table(grid).types['time_series']['kind'] == 'scores'
    names, types = _trend(tmp_path)
    results = dict(grid, **types)
    split = rules.make_split(results)
    assert [c for c, _, h in split.synthetic['trend'] if h == rules.TUNING] == names[0::2]
    t = rules.build(results, split)
    ts = t.types['time_series']
    assert ts['kind'] == 'trend' and ts['n_conditions'] == 3
    assert ts['cells'][0]['area_method'] == B and 'rate bias' in ts['cells'][0]['reason']
    assert t.types['single_spectrum']['kind'] == 'scores'      # the other types keep the grid's rows


def test_the_blanks_split_halves_the_held_out_blanks_by_beam_energy():
    assert rules.TUNE_BLANKS == ('E10-k', 'E9.2-a', 'E9.2-b', 'E6.1-a', 'E6.1-b')     # read from xrf_tune's source
    assert rules.HELD_OUT_BLANKS == ('E10-f', 'E9.2-c', 'E9.2-d', 'E6.1-c', 'E6.1-d')
    assert rules.blank_halves() == (('E10-f', 'E9.2-c', 'E6.1-c'), ('E9.2-d', 'E6.1-d'))
    s = rules.Split()
    assert s.half('blanks', 'scores', 'E10-f|Zn K|1000|0.1') == rules.TUNING      # alone at 10 keV
    assert s.half('blanks', 'scores', 'E9.2-c|Zn K|1000|0.1') == rules.TUNING
    assert s.half('blanks', 'detect', 'E9.2-d|Zn K|1000') == rules.HELD_OUT
    assert s.half('blanks', 'trend', 'E6.1-d|Zn K|1000|3|tau1x') == rules.HELD_OUT
    assert s.half('blanks', 'scores', 'E9.2-a|Zn K|1000|0.1') == rules.TUNING     # a tuning blank, should one come
    assert s.half('blanks', 'scores', 'E1-x|Zn K|1000|0.1') is None
    # the held-out half has the 9.2 and 6.1 keV beams only
    assert {b.split('-')[0] for b in s.held_out_blanks} == {'E9.2', 'E6.1'}


def test_the_committed_blanks_now_give_tuning_rows():
    data = {k: v for k, v in paired.default_data().items() if k.startswith('grid_')}
    t = _table(data)
    assert 'blanks' in t.types['single_spectrum']['benches']
    for c in t.types['single_spectrum']['cells']:
        assert not any(x.startswith(('blanks: E9.2-d', 'blanks: E6.1-d')) for x in c['conditions'])


TEMPLATE_LONG = 'template:win=2/series=1/exp=10'       # needs a ten times longer blank: not eligible
TEMPLATE_SMOOTH = 'template:win=2/series=1/smooth=5'   # needs nothing more: eligible


def test_a_method_that_needs_an_input_a_user_may_not_have_is_never_chosen(tmp_path):
    assert not rules.eligible(TEMPLATE_LONG) and rules.eligible('template:win=2/series=1')
    for m in (TEMPLATE_SMOOTH, 'template:win=2/series=1/terr=1', 'bayes:win=2/series=1/prior=jeffreys', A):
        assert rules.eligible(m)
    best = (0.0, 0.001, 0.001, 1.0, 0.68)
    t = _table(_grid(tmp_path / 'a', extra={TEMPLATE_LONG: best}))
    ts = _overall(t, 'time_series')
    assert TEMPLATE_LONG not in [ts['area_method'], ts['error_method']] + ts['fallback']
    t = _table(_grid(tmp_path / 'b', extra={TEMPLATE_SMOOTH: best}))
    assert _overall(t, 'time_series')['area_method'] == TEMPLATE_SMOOTH
    text = rules.page(t)
    assert 'not eligible' in text and 'ten times' in text and 'Jeffreys' in text
    data = {k: v for k, v in paired.default_data().items() if k.startswith('grid_')}
    for x, tt in _table(data).types.items():
        for c in tt['cells']:
            assert all(rules.eligible(m) for m in [c['area_method'], c['error_method']] + c['fallback'] if m)


def test_the_failure_gate(tmp_path):
    # D, the best on every score, fails on 25 % of spectra: out of the time series; then C as without it
    t = _table(_grid(tmp_path / 'a', {(c, D): {'failed': 50} for c in COUNTS}))
    ts = _overall(t, 'time_series')
    assert D not in [ts['area_method'], ts['error_method']] + ts['fallback']
    assert ts['area_method'] == C and 'failure gate' in ts['reason']
    # 10 % exactly passes
    t = _table(_grid(tmp_path / 'b', {(c, D): {'failed': 20} for c in COUNTS}))
    assert _overall(t, 'time_series')['area_method'] == D


def test_where_no_method_passes_the_gate_the_lowest_failure_rate_does(tmp_path):
    fails = {A: 60, B: 100, C: 120, D: 80}
    t = _table(_grid(tmp_path, {(c, m): {'failed': f} for c in COUNTS for m, f in fails.items()}))
    ts = _overall(t, 'time_series')
    assert ts['area_method'] == A and ts['fallback'] == [] and ts['error_method'] == A
    assert 'no method passes the failure gate' in ts['reason']
    assert 'no method passes the failure gate' in rules.page(t)


def test_the_detection_limits_gate_reads_the_spectra_with_a_line(tmp_path):
    """Failures on the bare spectra (refusing a blank is right) do not fail the gate; those with a line do."""
    folder = tmp_path / 'types_synthetic'
    names = ['smooth', 'hard', 'hard_low', 'measured', 'extra_1', 'extra_2']
    _write(folder / 'detect' / 'conditions.csv', ('condition', 'bench', 'base', 'target'),
           [dict(condition=n, bench='synthetic', base=n, target='Zn K') for n in names])
    levels = (10, 30, 100, 300)
    cols = (('condition', 'bench', 'method', 'n', 'failed', 'false_alarm_05', 'false_alarm_05_se',
             'power_empirical_100', 'power_empirical_100_se', 'ks_distance', 'ks_distance_se', 'z_threshold')
            + tuple('n_%d' % k for k in levels) + tuple('failed_%d' % k for k in levels))
    rows = []
    for n in names:
        for m, bare_failed, line_failed in ((A, 200, 0), (B, 0, 100), (C, 0, 0)):
            r = dict(condition=n, bench='synthetic', method=m, n=200, failed=bare_failed, false_alarm_05=0.05,
                     false_alarm_05_se=0.01, power_empirical_100={A: 0.5, B: 0.9, C: 0.4}[m],
                     power_empirical_100_se=0.01, ks_distance=0.05, ks_distance_se=0.01, z_threshold=1.6)
            r.update({'n_%d' % k: 200 for k in levels})
            r.update({'failed_%d' % k: line_failed for k in levels})
            rows.append(r)
    _write(folder / 'detect' / 'detect_scores.csv', cols, rows)
    results = {'types_synthetic': paired.load(folder, 'types_synthetic')}
    dl = _overall(_table(results), 'detection_limit')
    # B has the best power but fails on half the spectra with a line; A refuses every bare spectrum, which is right
    assert dl['area_method'] == A and dl['fallback'] == [C] and 'failure gate' in dl['reason']


def test_the_committed_grid_runs_give_a_table_from_the_synthetic_tuning_half():
    data = {k: v for k, v in paired.default_data().items() if k.startswith('grid_')}
    split = rules.make_split(data)
    tuning = [c for c, _, h in split.synthetic['scores'] if h == rules.TUNING]
    assert len(tuning) == 24 and tuning[:3] == ['clean', 'hard', 'hard_low']
    t = rules.build(data, split)
    for x in ('single_spectrum', 'time_series', 'xfntr'):
        assert t.types[x]['cells'] and 'synthetic' in t.types[x]['benches']
    assert t.types['xfntr']['benches'] == ['synthetic']
    assert t.types['time_series']['kind'] == 'scores'
    assert not t.types['exafs']['cells']
    # until the types runs come, the detection limit has the grid's false signal on the tuning blanks alone
    assert t.types['detection_limit']['kind'] == 'detection' and t.types['detection_limit']['benches'] == ['blanks']
    assert rules.build(data, split).to_json() == t.to_json()        # deterministic


def test_the_committed_table_reads_and_holds_no_path():
    t = rules.read()
    text = (ROOT / rules.TABLE).read_text(encoding='utf-8') + (ROOT / rules.PAGE).read_text(encoding='utf-8')
    for bad in (':\\', ':/', '/Users/', '\\Users\\', str(ROOT)):
        assert bad not in text
    assert json.loads(t.to_json()) == t.data
    cell = t.types['single_spectrum']['cells'][0]
    assert {'levels', 'area_method', 'error_method', 'fallback', 'reason', 'n_conditions'} <= set(cell)
    assert rules.lookup(t, 'single_spectrum', {}).area_method == cell['area_method']


def test_the_page_states_the_rule_and_the_split(tmp_path):
    text = rules.page(_table(_grid(tmp_path)))
    assert '## The rule' in text and '## The split' in text
    assert 'counts_60' in text and 'E10-k' in text
    assert 'fewer than 3' in text


def test_honest_pulls_without_a_standard_error_are_within_ten_percent():
    assert rules.honest((1.05, None)) and rules.honest((0.91, None))
    assert not rules.honest((1.2, None)) and not rules.honest((None, None))
    assert rules.honest((1.05, 0.06)) and not rules.honest((1.05, 0.01))


def test_the_scale_is_the_area_methods_own_pull_sd_whatever_the_error_method(tmp_path):
    # area C (pull SD 1.5); the error method A by its coverage. Second review (a deliberate change of the rule): the
    # scale is C's own pull SD whenever C's pulls are not honest, whether or not the error method's pull SD is
    # nearer 1 (it was 1 where A's 2.0 was no nearer, so C's error went out unscaled)
    change = {(c, D): {'bias': 0.5, 'coverage_68': 0.3} for c in COUNTS}
    change.update({(c, A): {'pull_sd': 2.0, 'robust_pull_sd': 2.0} for c in COUNTS})
    ts = _overall(_table(_grid(tmp_path, change)), 'time_series')
    assert ts['area_method'] == C and ts['error_method'] == A
    assert ts['error_scale'] == 1.5 and 'not honest' in ts['error_reason'] and '× 1.5' in ts['error_reason']
    # honest pulls: scale 1
    ss = _overall(_table(_grid(tmp_path / 'h')), 'single_spectrum')
    assert ss['area_method'] == A and ss['error_scale'] == 1.0 and 'honest' in ss['error_reason']


def test_the_committed_table_scales_every_area_method_whose_pulls_are_not_honest():
    """The reviewer's case: the single spectrum's template:win=2/series=0 cells (pull SD 1.27 and 1.1) reported their
    own error unscaled; now every cell whose area method's pull SD is not honest has that pull SD as its scale.
    Each type is judged by the pull score it has (rules.PULL_SCORE by its kind of rows): since the table comes from
    the types runs, the time series' is the rate's pull SD (rate_pull_sd) from the trend runs, the XFNTR curve's the
    per-point pull SD, the single spectrum's the area's pull SD; the detection limit and EXAFS have none and keep
    scale 1."""
    t = rules.read()
    seen = 0
    assert t.types['time_series']['kind'] == 'trend' and rules.PULL_SCORE['trend'] == 'rate_pull_sd'
    for x, tt in t.types.items():
        pull = rules.PULL_SCORE.get(tt.get('kind'))
        for c in tt['cells']:
            if pull is None:
                assert c['error_scale'] == 1.0, (x, c['levels'])
                continue
            if not c['own']:
                continue
            m = c['medians'][c['area_method']][pull]
            pa = (m['value'], m['se'])
            if pa[0] is not None and not rules.honest(pa):
                assert c['error_scale'] == float('%.4g' % pa[0]), (x, c['levels'])
                seen += 1
    assert seen >= 2
    tpl = [c for c in t.types['single_spectrum']['cells'] if c['area_method'] == 'template:win=2/series=0']
    assert tpl and all(c['error_scale'] > 1.05 for c in tpl)


_UNITS = {}


def _cell_units(x, cell):
    """The committed tuning rows of a cell of the committed table (rules._section on the committed runs, the cell's
    conditions), for re-checking a cell's rule."""
    if x not in _UNITS:
        from fitbench.experiments import EXPERIMENTS
        data = paired.default_data()
        _UNITS[x] = rules._section(next(e for e in EXPERIMENTS if e.id == x), data, rules.make_split(data))
    kind, units = _UNITS[x]
    want = set(cell['conditions'])
    name = lambda u: u['condition'] if u['bench'] == 'synthetic' else '%s: %s' % (u['bench'], u['condition'])
    return kind, [u for u in units if name(u) in want]


def _all_beyond_the_bound(x, shipped_cell):
    """True where every reader's fit without the width from the detector that the cell could take (recommended, a
    row on all its conditions) has a median pull score beyond the bound (rules.MAX_PULL_SD): the deliberate case of
    a cell with no such last fallback (the reader then ends with its default)."""
    from fitbench.experiments import EXPERIMENTS
    full = next(c for c in rules.read().types[x]['cells'] if c['levels'] == shipped_cell['levels'])
    kind, units = _cell_units(x, full)
    pull = rules.PULL_SCORE.get(kind)
    xx = next(e for e in EXPERIMENTS if e.id == x)
    cand = [m for m in sorted({m for u in units for m in u['rows']})
            if rules.reader_own(m, x, False) and paired.recommended(xx, m) and rules.eligible(m, ())
            and all(m in u['rows'] for u in units)]
    vals = [rules._stats(units, m, pull)['value'][0] for m in cand]
    return bool(pull and cand) and all(v is not None and not (1 / rules.MAX_PULL_SD <= v <= rules.MAX_PULL_SD)
                                       for v in vals)


def test_the_readers_fallback_skips_a_fit_beyond_the_pull_bound(tmp_path):
    """The pull bound (step 8): a reader's fit whose median pull SD is beyond 3 (or below 1/3) is no last
    fallback, however it scores; the next of the reader's fits within the bound is, and the reason says so."""
    # C (readereach:m=p1p3) with pull SDs of 20 and the smallest |bias|; E (readereach:m=p1), honest, next on bias
    E = 'readereach:m=p1'
    t = _table(_grid(tmp_path, change={(c, C): {'pull_sd': 20, 'robust_pull_sd': 20} for c in COUNTS},
                     extra={E: (0.012, 0.001, 0.03, 1.0, 0.68)}))
    ss = _overall(t, 'single_spectrum')
    assert [r['method'] for r in ss['reader_fallback']] == [E]
    assert ss['reader_fallback'][0]['error_scale'] == 1.0
    assert 'left out by the pull bound' in ss['reader_fallback'][0]['reason']
    # within the bound (pull SD 2.9) it is kept, with its scale
    t = _table(_grid(tmp_path, change={(c, C): {'pull_sd': 2.9, 'robust_pull_sd': 2.9} for c in COUNTS},
                     extra={E: (0.012, 0.001, 0.03, 1.0, 0.68)}))
    assert [(r['method'], r['error_scale']) for r in _overall(t, 'single_spectrum')['reader_fallback']] == [(C, 2.9)]
    stats = {'a': {'pull_sd': dict(value=(3.5, None))}, 'b': {'pull_sd': dict(value=(0.2, None))},
             'c': {'pull_sd': dict(value=(1.2, None))}, 'd': {'pull_sd': dict(value=(None, None))}}
    kept, words = rules._pull_bound(stats, 'pull_sd')
    assert sorted(kept) == ['c', 'd'] and words.startswith('2 of the reader')
    assert rules._pull_bound(stats, None) == (stats, '')


def test_the_x17_scale_is_gone_from_the_committed_table():
    """Backlog (phase 6 held-out runs, item 3): the tailed single-spectrum cell's last reader fallback was
    readereach:m=p1p3 with an error scale of 17.25, its median pull SD set by degenerate fits on 6 of its 9 tuning
    conditions (pull SDs 13 to 33, 45 to 50 % failed) beside 1.5 to 1.9 on the other 3. No reader's fallback in the
    committed table now carries a scale beyond the bound, and that cell's pulls are as the page says."""
    t = rules.read()
    for x, tt in t.types.items():
        for c in tt['cells']:
            for r in c.get('reader_fallback') or ():
                assert 1 / rules.MAX_PULL_SD <= r['error_scale'] <= rules.MAX_PULL_SD, (x, c['levels'], r)
    cell = next(c for c in t.types['single_spectrum']['cells']
                if c.get('own') and 'tail_3pc' in c['conditions'] and c['n_conditions'] == 9)
    assert 'readereach:m=p1p3' not in [r['method'] for r in cell['reader_fallback']]
    _, units = _cell_units('single_spectrum', cell)
    pulls = sorted(paired.score('pull_sd', u['rows']['readereach:m=p1p3'])[0] for u in units)
    assert len(pulls) == 9 and sum(p > 10 for p in pulls) == 6 and all(1.4 < p < 2 for p in pulls[:3])
    assert 'pull bound' in (ROOT / rules.PAGE).read_text(encoding='utf-8')


def test_the_reader_is_never_offered_a_template_fit_as_runnable():
    """The committed table now comes from the types runs, where template fits win the time series and some single
    spectrum cells. They need a stated blank: the reader states none, so each cell of the reader's copy must end
    with fits the reader runs (its own, eligible with no states), at least one without the width from the
    detector (run with the noise not set); and reader_table refuses a cell whose last fallback is a template fit."""
    reader = json.loads((ROOT / rules.READER_TABLE).read_text(encoding='utf-8'))
    for x, t in reader['types'].items():
        for c in t['cells']:
            last = [r['method'] for r in c.get('reader_fallback') or ()]
            assert last and all(rules.reader_own(m, x) and rules.eligible(m, ()) for m in last), (x, c['levels'])
            assert (any(rules.reader_own(m, x, detector_width=False) for m in last)
                    or _all_beyond_the_bound(x, c)), (x, c['levels'])
    assert not rules.eligible('template:win=2/series=1/smooth=5', ())
    assert rules.eligible('template:win=2/series=1/smooth=5')
    bad = rules.read().data
    bad['types']['time_series']['cells'][0]['reader_fallback'] = [
        dict(method='template:win=2/series=1/smooth=5', error_scale=1.0, reason='a test')]
    with pytest.raises(ValueError, match='not a fit the reader can run'):
        rules.reader_table(bad)


def test_the_committed_tables_floats_have_4_significant_figures():
    def floats(o):
        if isinstance(o, float):
            yield o
        elif isinstance(o, dict):
            for v in o.values():
                yield from floats(v)
        elif isinstance(o, list):
            for v in o:
                yield from floats(v)
    for path in (ROOT / rules.TABLE, ROOT / rules.READER_TABLE):
        got = list(floats(json.loads(path.read_text(encoding='utf-8'))))
        assert got and all(float('%.4g' % v) == v for v in got), path.name


def test_a_template_fit_is_eligible_only_where_a_blank_is_stated():
    assert rules.eligible('template:win=2/series=1') and rules.eligible('template:win=2/series=1', rules.BENCH_STATES)
    assert not rules.eligible('template:win=2/series=1', states=())
    assert not rules.eligible('template:win=2/series=1/smooth=5', states=())
    assert rules.eligible('p1p3', states=()) and rules.eligible('bayes:win=2/series=1', states=())
    text = (ROOT / rules.PAGE).read_text(encoding='utf-8')
    assert 'eligible only for a caller that states one' in text and "the reader does not" in text


def test_the_readers_own_fits():
    assert rules.reader_own('p1p3', 'time_series') and rules.reader_own('p1p3+credible', 'xfntr')
    assert rules.reader_own('readereach:m=p1p2p3', 'single_spectrum')
    assert not rules.reader_own('readereach:m=p1p2p3', 'time_series')        # the reader fits a series whole
    assert not rules.reader_own('p1p2p3', 'time_series', detector_width=False)
    assert not rules.reader_own('window', 'time_series') and not rules.reader_own('bayes:win=2/series=1', 'xfntr')


def test_each_cell_ends_with_the_best_of_the_readers_own_fits(tmp_path):
    t = _table(_grid(tmp_path))
    # single spectrum: of the reader's own fits only C (readereach:m=p1p3; D takes the series step) is recommended;
    # its pull SD 1.5 is not honest, so its error scale is 1.5
    ss = _overall(t, 'single_spectrum')
    assert [(r['method'], r['error_scale']) for r in ss['reader_fallback']] == [(C, 1.5)]
    assert "the best of the reader's own fits" in ss['reader_fallback'][0]['reason']
    # time series: D (p1p3), honest
    ts = _overall(t, 'time_series')
    assert [(r['method'], r['error_scale']) for r in ts['reader_fallback']] == [(D, 1.0)]
    # the committed table: every cell of the reader's types has one the reader runs without the noise set
    shipped = json.loads((ROOT / rules.READER_TABLE).read_text(encoding='utf-8'))
    for x in ('time_series', 'single_spectrum', 'xfntr'):
        for c in shipped['types'][x]['cells']:
            ms = [r['method'] for r in c['reader_fallback']]
            assert ms and all(rules.reader_own(m, x) for m in ms)
            assert (any(rules.reader_own(m, x, detector_width=False) for m in ms)
                    or _all_beyond_the_bound(x, c)), (x, c['levels'])
    assert shipped['labels']['p1p3'] == rules.label('p1p3')
    assert shipped['level_words']['signal']['low'] == 'low counts'


def test_methods_tied_on_every_score_say_so(tmp_path):
    E = 'xeray:win=2/wt=1'
    assert paired.recommended('single_spectrum', E)
    ss = _overall(_table(_grid(tmp_path, extra={E: GOOD[A]})), 'single_spectrum')
    assert ss['area_method'] == A                       # the smaller id of the two
    assert 'tied with 1 other method on every score; chosen by the smaller |bias| (median 0.01' in ss['reason']
    assert ', then the id' in ss['reason']


def test_sherpa_is_not_eligible():
    assert not rules.eligible('sherpa:stat=cash/bkg=poly') and not rules.eligible('sherpa:stat=wstat/bkg=template')
    assert rules.eligible('template:win=2/series=1') and not rules.eligible('template:win=2/series=1/exp=10')
    for t in rules.read().types.values():
        for c in t['cells']:
            assert not any(str(m).startswith('sherpa:') for m in [c['area_method'], c['error_method']] + c['fallback'])
    assert 'Sherpa is an optional GPL engine' in (ROOT / rules.PAGE).read_text(encoding='utf-8')
