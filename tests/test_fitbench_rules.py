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


def test_the_scale_is_the_area_methods_own_pull_sd_only_where_the_error_method_is_nearer_1(tmp_path):
    # area C (pull SD 1.5); the error method A by its coverage. A's pull SD 1.0 is nearer 1: scale 1.5, so that
    # C's scaled pulls have SD 1 (test_the_error_method_and_the_scale_when_they_differ). A's 2.0 is not: scale 1.
    change = {(c, D): {'bias': 0.5, 'coverage_68': 0.3} for c in COUNTS}
    change.update({(c, A): {'pull_sd': 2.0, 'robust_pull_sd': 2.0} for c in COUNTS})
    ts = _overall(_table(_grid(tmp_path, change)), 'time_series')
    assert ts['area_method'] == C and ts['error_method'] == A
    assert ts['error_scale'] == 1.0 and 'is no nearer 1' in ts['error_reason']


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
