# tests/test_fitbench_paired.py: the equal-terms grid (fitbench.grid) and its paired table and page
# (fitbench.paired). No engine is needed: the page is made from a small fixture.
import csv

import pytest

from fitbench import adapters, grid, paired
from fitbench.runs import GRID_RUNS, RUNS

V = grid.Variant('pymca', 'shape', 'tails', 'pymca:tails=0/bg=s30', 'pymca:tails=1/bg=s30')


def _row(method, condition='c1', run='r', **kw):
    base = dict(run=run, condition=condition, method=method, n='1000', failed='0', bias='0.01', bias_se='0.001',
                sd='0.1', pull_sd='1.0')
    base.update({k: str(v) for k, v in kw.items()})
    return base


def _pair(a, b, variant=V):
    got = paired.pairs([_row(variant.base, **a), _row(variant.method, **b)], variants=[variant])
    assert len(got) == 1
    return got[0]


def _score(x, a, b, name):
    return next(s for s in paired.judge(x, _pair(a, b))['scores'] if s['score'] == name)


# ---- the grid -------------------------------------------------------------------------------------------------

def test_the_bases_are_valid_runnable_tuned_ids():
    for e, m in grid.GRID_BASE.items():
        assert adapters.engine_of(m) == e
        assert adapters.realise(e, adapters.choices_of(m), near=m) == (m, 'realised')
        if e != 'reader':
            assert ':' in m, m


def test_every_variant_is_one_factor_from_its_base():
    for bench in grid.BENCHES:
        for v in grid.variants(bench):
            a, b = adapters.choices_of(v.base), adapters.choices_of(v.method)
            assert {c for c in a if a[c] != b[c]} == {v.choice} and b[v.choice] == v.option, v


def test_methods_are_the_bases_and_variants_once():
    for bench in grid.BENCHES:
        ms = grid.methods(bench)
        assert len(ms) == len(set(ms))
        assert set(grid.GRID_BASE.values()) <= set(ms)
        assert set(ms) == set(grid.GRID_BASE.values()) | {v.method for v in grid.variants(bench)}
    assert 'pymca:tails=0/bg=s30/range=narrow' in grid.methods('synthetic')
    assert 'larch:scatter=full/each=1' in grid.methods('synthetic')
    assert not any('each=1' in m and m.startswith('larch') for m in grid.methods('blanks'))


def test_what_cannot_run_is_listed_with_its_reason():
    for bench in grid.BENCHES:
        listed = {(e, ch, o): why for e, ch, o, why in grid.not_runnable(bench)}
        assert all(listed.values())
        # PyMca's model weights come only with the series step; the reader has no data weights with escapes
        # stripped; PyXRF's plain id is another computation
        assert 'series from_sum' in listed[('pymca', 'statistics', 'model_weights')]
        assert 'fit_data' in listed[('reader', 'statistics', 'data_weights')]
        assert ('pyxrf', 'error', 'none') in listed
        # every one-factor change is either a variant or listed
        made = {(v.engine, v.choice, v.option) for v in grid.variants(bench)}
        for e, base in grid.GRID_BASE.items():
            for ch, o, _, _ in adapters.one_factor(e, base):
                assert ((e, ch, o) in made) != ((e, ch, o) in listed), (bench, e, ch, o)
    assert 'hours' in dict(((e, ch, o), w) for e, ch, o, w in grid.not_runnable('blanks'))[
        ('larch', 'series', 'each')]


def test_the_command_runs_the_tune_stage_grid_robustly():
    for bench in grid.BENCHES:
        cmd = grid.command(bench, 'OUT')
        assert cmd[:3] == [grid.TOOL, '--out', 'OUT']
        for a in ('--stage', 'grid', '--robust', '--replicates', '20', '--series-replicates', '10',
                  '--blank-replicates', '20'):
            assert a in cmd
        assert cmd[cmd.index('--bench') + 1] == bench
        assert cmd[cmd.index('--methods') + 1] == ','.join(grid.methods(bench))
    with pytest.raises(ValueError):
        grid.args('nonesuch')


def test_the_grid_runs_are_kept_out_of_the_committed_runs():
    assert [r.id for r in GRID_RUNS] == ['grid_synthetic', 'grid_blanks']
    ids = {r.id for r in RUNS}
    folders = {r.folder for r in RUNS}
    for r in GRID_RUNS:
        assert r.id not in ids and r.folder not in folders
        assert r.folder.startswith('docs/studies/fitbench/equal_terms/')
        assert '--out' not in r.args and '--jobs' not in r.args
        assert not any(a[1:2] == ':' or a.startswith(('/', '~')) for a in r.args)
        assert r.seed == 20261125


# ---- verdicts -------------------------------------------------------------------------------------------------

def test_bias_in_each_direction_and_its_threshold():
    # threshold 2 * sqrt(0.001^2 + 0.001^2) = 0.00283
    assert _score('time_series', {}, dict(bias='0.005'), 'bias')['verdict'] == 'helps'
    assert _score('time_series', {}, dict(bias='-0.015'), 'bias')['verdict'] == 'hinders'
    assert _score('time_series', {}, dict(bias='0.0125'), 'bias')['verdict'] == 'no clear change'
    assert _score('time_series', {}, dict(bias='0.0130'), 'bias')['verdict'] == 'hinders'


def test_precision_needs_ten_percent_and_the_spread():
    # se of an SD of 1000 fits: sd / sqrt(1998); 0.1 -> 0.0022, spread about 0.0064
    assert _score('time_series', {}, dict(sd='0.08'), 'precision')['verdict'] == 'helps'
    assert _score('time_series', {}, dict(sd='0.12'), 'precision')['verdict'] == 'hinders'
    assert _score('time_series', {}, dict(sd='0.105'), 'precision')['verdict'] == 'no clear change'  # < 10 %
    # 20 % relative but within the spread of 12 fits
    s = _score('time_series', dict(n='12'), dict(n='12', sd='0.12'), 'precision')
    assert s['verdict'] == 'no clear change' and abs(s['change']) > s['relative'] and abs(s['change']) < s['threshold']


def test_pull_sd_is_judged_against_one_and_robustly_where_half_fail():
    assert _score('time_series', dict(pull_sd='1.5'), dict(pull_sd='1.1'), 'pull_sd')['verdict'] == 'helps'
    assert _score('time_series', dict(pull_sd='0.95'), dict(pull_sd='0.6'), 'pull_sd')['verdict'] == 'hinders'
    assert _score('time_series', dict(pull_sd='0.8'), dict(pull_sd='1.2'), 'pull_sd')['verdict'] == 'no clear change'
    # 600 of 1000 failed: the robust pull SD is used, and without robust.csv it is not scored
    half = dict(failed='600', pull_sd='5')
    assert _score('time_series', half, half, 'pull_sd')['verdict'] == 'not scored'
    s = _score('time_series', dict(half, robust_pull_sd='2.0'), dict(half, robust_pull_sd='1.0'), 'pull_sd')
    assert s['verdict'] == 'helps' and 'robust' in s['a'][3]


def test_coverage_is_judged_against_068():
    assert _score('single_spectrum', dict(coverage_68='0.4'), dict(coverage_68='0.66'),
                  'coverage')['verdict'] == 'helps'
    assert _score('single_spectrum', dict(coverage_68='0.68'), dict(coverage_68='0.95'),
                  'coverage')['verdict'] == 'hinders'


def test_curve_scores_and_failures_and_false_signal():
    assert _score('xfntr', dict(worst='0.05', chi2_dof='3'), dict(worst='0.02', chi2_dof='1.1'),
                  'worst_point')['verdict'] == 'helps'
    assert _score('xfntr', dict(worst='0.05', chi2_dof='1.0'), dict(worst='0.05', chi2_dof='2'),
                  'shape_chi2')['verdict'] == 'hinders'
    assert _score('time_series', dict(failed='0'), dict(failed='300'), 'precision')['verdict'] == 'no clear change'
    x = 'detection_limit'
    assert _score(x, dict(false_per100='10', false_se='1'), dict(false_per100='-2', false_se='1'),
                  'false_signal')['verdict'] == 'helps'
    assert _score(x, dict(false_per100='1', false_se='1'), dict(false_per100='20', false_se='1'),
                  'false_signal')['verdict'] == 'hinders'


def test_refusals_on_the_weakest_line_count_as_failures():
    scores = [_row('A', 'b|t|1000|0.1', failed='10', ratio='0.1'), _row('A', 'b|t|1000|1', failed='0', ratio='1'),
              _row('B', 'b|t|1000|0.1', failed='400', ratio='0.1'), _row('B', 'b|t|1000|1', failed='0', ratio='1')]
    zero = [dict(run='r', condition='b|t|1000|0', method=m, n='1000', failed='0', false_per100='1', false_se='1')
            for m in 'AB']
    rows = paired.detection_rows(scores, zero)
    assert [(r['method'], r['weak_condition'], r['weak_failed']) for r in rows] == [
        ('A', 'b|t|1000|0.1', '10'), ('B', 'b|t|1000|0.1', '400')]
    v = grid.Variant('reader', 'refusal', 'refuse_not_credible', 'A', 'B')
    p = paired.pairs(rows, variants=[v])[0]
    j = paired.judge('detection_limit', p)
    by = {s['score']: s['verdict'] for s in j['scores']}
    assert by == {'false_signal': 'no clear change', 'detection_power': 'not scored', 'failure_rate': 'hinders'}
    assert j['verdict'] == 'hinders'


def test_mixed_and_combined_verdicts():
    p = _pair({}, dict(bias='0.001', sd='0.2'))
    assert paired.verdict('time_series', p) == 'mixed'
    p = _pair({}, dict(bias='0.001'))
    assert paired.verdict('time_series', p) == 'helps'
    assert paired.verdict('time_series', _pair({}, {})) == 'no clear change'


def test_a_missing_column_is_not_scored():
    a = {k: v for k, v in _row(V.base).items() if k not in ('bias', 'sd', 'pull_sd')}
    b = {k: v for k, v in _row(V.method).items() if k not in ('bias', 'sd', 'pull_sd')}
    p = paired.pairs([a, b], variants=[V])[0]
    j = paired.judge('time_series', p)
    assert [s['verdict'] for s in j['scores']] == ['not scored'] * 3 and j['verdict'] == 'not scored'
    # an empty or non-finite value too
    assert _score('time_series', dict(bias=''), {}, 'bias')['verdict'] == 'not scored'
    assert _score('time_series', dict(bias='nan'), {}, 'bias')['verdict'] == 'not scored'
    assert paired.verdict('exafs', _pair({}, {})) == 'not scored'


def test_inappropriate_choices_are_marked_not_recommended():
    v = grid.Variant('xeray', 'series', 'from_sum', 'xeray:win=2/wt=0', 'xeray:series=1')
    p = paired.pairs([_row(v.base), _row(v.method)], variants=[v])[0]
    assert not paired.judge('single_spectrum', p)['recommended']          # single spectra: each spectrum alone
    assert paired.judge('time_series', p)['recommended']
    v = grid.Variant('reader', 'refusal', 'refuse_not_credible', 'p1p3', 'p1p3+credible')
    p = paired.pairs([_row(v.base), _row(v.method)], variants=[v])[0]
    assert not paired.judge('detection_limit', p)['recommended']


def test_pairs_only_on_the_same_run_and_condition():
    rows = [_row(V.base, 'c1', 'r1'), _row(V.method, 'c1', 'r2'),      # other run: other draws
            _row(V.base, 'c2', 'r1'), _row(V.method, 'c3', 'r1'),      # other condition
            _row(V.base, 'c4', 'r1'), _row(V.method, 'c4', 'r1')]
    got = paired.pairs(rows, variants=[V])
    assert [(p['run'], p['condition']) for p in got] == [('r1', 'c4')]
    # robust.csv rows join their own run and condition only
    robust = [dict(run='r2', condition='c4', method=V.base, coverage_68='0.5'),
              dict(run='r1', condition='c4', method=V.base, coverage_68='0.6')]
    got = paired.pairs(rows, robust, variants=[V])
    assert got[0]['a']['coverage_68'] == '0.6' and 'coverage_68' not in got[0]['b']


# ---- the page -------------------------------------------------------------------------------------------------

def _write(path, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _fixture(tmp_path):
    syn, bl = tmp_path / 'grid_synthetic', tmp_path / 'grid_blanks'
    syn.mkdir()
    bl.mkdir()
    base, var = V.base, V.method
    cols = ('condition', 'factor', 'method', 'n', 'failed', 'bias', 'bias_se', 'sd', 'pull_sd')
    _write(syn / 'scores.csv', [dict(zip(cols, r)) for r in (
        ('counts_100', 'counts', base, 200, 0, 0.05, 0.01, 0.2, 1.4),
        ('counts_100', 'counts', var, 200, 0, 0.0, 0.01, 0.2, 1.0),
        ('clean', 'core', base, 200, 0, 0.0, 0.001, 0.01, 1.0),
        ('clean', 'core', var, 200, 0, 0.0, 0.001, 0.01, 1.0))])
    _write(syn / 'robust.csv', [dict(condition='clean', method=m, n=200, failed=0, median_rel=0, median_pull=0,
                                     robust_pull_sd=1, coverage_68=0.68) for m in (base, var)])
    _write(syn / 'series_scores.csv', [dict(series='xfntr_smooth', method=m, failed=0, scale=1, worst=w,
                                            chi2_dof=c, reps=10) for m, w, c in ((base, 0.05, 3), (var, 0.01, 1))])
    _write(syn / 'conditions.csv', [
        dict(condition='counts_100', factor='counts', target='Zn K', describe='Zn 100 photons', line_kev=8.6,
             fwhm_kev=0.19, series=10, beam_kev=10),
        dict(condition='clean', factor='core', target='Zn K', describe='Zn 1e4 photons, no scatter',
             line_kev=8.6, fwhm_kev=0.19, series=10, beam_kev=10)])
    _write(bl / 'scores.csv', [dict(condition='E10-f|Zn K|1000|0.1', method=m, n=200, failed=f, bias=0.0,
                                    bias_se=0.01, sd=0.1, pull_sd=1.0, ratio=0.1) for m, f in ((base, 0), (var, 50))])
    _write(bl / 'zero.csv', [dict(condition='E10-f|Zn K|1000|0', method=m, n=200, failed=0, false_per100=1,
                                  false_se=1) for m in (base, var)])
    return syn, bl


def test_the_page_renders_from_a_small_fixture(tmp_path):
    syn, bl = _fixture(tmp_path)
    data = {'synthetic': paired.load(syn, 'grid_synthetic'), 'blanks': paired.load(bl, 'grid_blanks')}
    text = paired.page(data)
    assert text == paired.page(data)                       # deterministic
    assert text.startswith('# Equal terms') and text.endswith('\n') and '\r' not in text
    assert 'PyMca, line shape: Gaussian → Gaussian with tails' in text
    assert '## Not runnable one-factor changes' in text and 'series from_sum' in text
    assert 'takes hours there' in text
    assert '## How a verdict is made' in text and '**A worked pair.**' in text
    assert 'not recommended for this type' not in text.split('## Single spectrum')[0].split('## Burn test')[1]
    assert 'No data yet' in text.split('## EXAFS')[1]
    for word in ('C:\\', '/Users/', 'python.exe', '.venvs'):
        assert word not in text


def test_the_page_renders_with_nothing_run(tmp_path):
    text = paired.page({'synthetic': None, 'blanks': None})
    assert 'Not run yet' in text and 'not run yet' in text
    assert 'no worked example' in text


def test_the_command_writes_the_page(tmp_path):
    from fitbench.__main__ import main
    syn, bl = _fixture(tmp_path)
    out = tmp_path / 'page.md'
    assert main(['equal-terms', '--synthetic', str(syn), '--blanks', str(bl), '--out', str(out)]) == 0
    assert out.read_text(encoding='utf-8').startswith('# Equal terms')
