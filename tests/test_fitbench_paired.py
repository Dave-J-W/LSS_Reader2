# tests/test_fitbench_paired.py: the equal-terms grid (fitbench.grid) and its paired table and page
# (fitbench.paired). No engine is needed: the page is made from a small fixture.
import csv

import pytest

from fitbench import adapters, grid, paired
from fitbench.runs import GRID_RUNS, RUNS

V = grid.Variant('pymca', 'shape', 'tails', 'pymca:tails=0/bg=s30', 'pymca:tails=1/bg=s30')
XERAY_SERIES = grid.Variant('xeray', 'series', 'from_sum', 'xeray:win=2/wt=0', 'xeray:series=1')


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
        for v in [v for part in grid.PARTS for v in grid.variants(bench, part)]:
            a, b = adapters.choices_of(v.base), adapters.choices_of(v.method)
            if v.choice is None:                 # a named setting that is not a choice: no choice changes
                assert a == b and grid.setting_label(v.engine, v.option), v
                continue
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
        for a in ('--stage', 'grid', '--robust'):
            assert a in cmd
        # each bench gets only the arguments that act on it
        if bench == 'synthetic':
            assert cmd[cmd.index('--replicates') + 1] == '20' and cmd[cmd.index('--series-replicates') + 1] == '10'
            assert '--blank-replicates' not in cmd
        else:
            assert cmd[cmd.index('--blank-replicates') + 1] == '20'
            assert '--replicates' not in cmd and '--series-replicates' not in cmd
        assert cmd[cmd.index('--bench') + 1] == bench
        assert cmd[cmd.index('--methods') + 1] == ','.join(grid.methods(bench))
    with pytest.raises(ValueError):
        grid.args('nonesuch')


def test_the_grid_runs_are_kept_out_of_the_committed_runs():
    assert [r.id for r in GRID_RUNS] == ['grid_synthetic', 'grid_blanks', 'grid_synthetic_2', 'grid_blanks_2',
                                         'grid_synthetic_3', 'grid_blanks_3', 'grid_synthetic_4', 'grid_blanks_4']
    ids = {r.id for r in RUNS}
    folders = {r.folder for r in RUNS}
    for r in GRID_RUNS:
        assert r.id not in ids and r.folder not in folders
        assert r.folder.startswith('docs/studies/fitbench/equal_terms/')
        assert '--out' not in r.args and '--jobs' not in r.args
        assert not any(a[1:2] == ':' or a.startswith(('/', '~')) for a in r.args)
        assert r.seed == 20261125


def test_the_second_grid_part_holds_the_each_spectrum_bases_and_the_rerun():
    for bench in grid.BENCHES:
        v2 = grid.variants(bench, 2)
        # the each-spectrum bases fit each spectrum alone, with the first bases' other choices, and are runnable
        # tuned ids of their engine
        for e, b in grid.EACH_BASE.items():
            assert adapters.engine_of(b) == e and adapters.choices_of(b)['series'] == 'each'
            assert adapters.realise(e, adapters.choices_of(b), near=b) == (b, 'realised')
            assert adapters.choices_of(b) == dict(adapters.choices_of(grid.GRID_BASE[e]), series='each')
        # every part-2 change is from an each-spectrum base, or a re-run of the first grid's
        for v in v2:
            if v.base == grid.GRID_BASE[v.engine]:
                assert (v.engine, v.choice, v.option) in grid.RERUN and v in grid.variants(bench, 1)
            else:
                assert v.base == grid.EACH_BASE[v.engine]
        # the methods are the bases and variants once, the first grid's other bases not run again
        ms = grid.methods(bench, 2)
        assert len(ms) == len(set(ms))
        assert set(ms) == {v.base for v in v2} | {v.method for v in v2}
        assert 'pyxrf:bgw=0.5/wt=data' in ms and 'pyxrf:bgw=0.5/wt=data/esc=1' in ms
        assert 'xeray:win=2/wt=0' not in ms and 'pymca:tails=0/bg=s30' not in ms
        for m in ('readereach:m=p1p3', 'readereach:m=p1p2p3', 'readereach:m=p1', 'readereach:m=p1p3+credible'):
            assert m in ms, m
        # the first grid is as it ran
        assert 'readereach:m=p1p2p3' not in grid.methods(bench, 1)
        assert '--grid-name' not in grid.args(bench, 1)
        cmd = grid.command(bench, 'OUT', part=2)
        assert cmd[cmd.index('--grid-name') + 1] == grid.folder(bench, 2) == 'grid_%s_2' % bench
        assert cmd[cmd.index('--methods') + 1] == ','.join(ms)
        first = grid.command(bench, 'OUT')
        assert cmd[:cmd.index('--grid-name')] == first[:first.index('--methods')]   # the same per-bench args
    # Larch fitting each spectrum alone: synthetic bench only, its changes listed as left out on the blanks
    syn = grid.methods('synthetic', 2)
    for m in ('larch:scatter=full/each=1', 'larch:scatter=full/each=1/width=free', 'larch:scatter=full/each=1/bg=1'):
        assert m in syn, m
    assert not any(m.startswith('larch') for m in grid.methods('blanks', 2))
    left = [w for e, _, _, w in grid.not_runnable('blanks', 2) if e == 'larch']
    assert left and all('hours' in w for w in left)
    runs = {r.id: r for r in GRID_RUNS}
    for bench in grid.BENCHES:
        r1, r2 = runs['grid_' + bench], runs['grid_%s_2' % bench]
        assert r2.folder == 'docs/studies/fitbench/equal_terms/grid_%s_2' % bench
        assert r2.methods == tuple(grid.methods(bench, 2)) and r2.args == grid.args(bench, 2)
        assert (r2.seed, r2.sources, r2.experiments) == (r1.seed, r1.sources, r1.experiments)


def test_parts_3_and_4_hold_the_new_engines():
    runs = {r.id: r for r in GRID_RUNS}
    for bench in grid.BENCHES:
        v3, v4 = grid.variants(bench, 3), grid.variants(bench, 4)
        assert {v.engine for v in v3} == {'template', 'bayes'} and {v.engine for v in v4} == {'sherpa'}
        assert grid.environment(3) == 'fitting' and grid.environment(4) == 'xrf-sherpa'
        ms3, ms4 = grid.methods(bench, 3), grid.methods(bench, 4)
        assert ms3[0] == 'template:win=2/series=1' and 'bayes:win=2/series=1' in ms3
        assert ms4[:2] == ['sherpa:stat=cash/bkg=poly', 'sherpa:stat=cash/bkg=template']
        assert set(ms3) == {v.base for v in v3} | {v.method for v in v3} and len(ms3) == len(set(ms3))
        assert set(ms4) == {v.base for v in v4} | {v.method for v in v4} and len(ms4) == len(set(ms4))
        assert not any(m.startswith('sherpa') for m in ms3) and all(m.startswith('sherpa') for m in ms4)
        # the one-factor changes
        got = {(v.engine, v.choice, v.option): v.method for v in v3 + v4 if v.choice}
        assert got[('bayes', 'width', 'fixed_resolution')] == 'bayes:win=2/series=1/width=detector'
        assert got[('bayes', 'escape', 'ignore')] == 'bayes:win=2/series=1/esc=0'
        assert got[('template', 'series', 'each')] == 'template:win=2/series=0'
        assert got[('sherpa', 'background', 'template')] == 'sherpa:stat=cash/bkg=template'
        # W is one factor from the second base only, and listed from the first with why
        w = [v for v in v4 if v.choice == 'statistics']
        assert w == [grid.Variant('sherpa', 'statistics', 'wstat', 'sherpa:stat=cash/bkg=template',
                                  'sherpa:stat=wstat/bkg=template')]
        nr = grid.not_runnable(bench, 4, with_base=True)
        assert [(e, ch, o, b) for e, ch, o, b, _ in nr] == [('sherpa', 'statistics', 'wstat',
                                                             'sherpa:stat=cash/bkg=poly')]
        assert 'second base' in nr[0][4]
        # the settings that are not choices, on both benches (on the real blanks the longer blank is a thinner
        # thinning of the other blank, with a number where it holds the counts)
        sets = {(v.engine, v.option) for v in v3 if v.choice is None}
        assert sets == {('template', 'smooth=5'), ('template', 'terr=1'), ('bayes', 'prior=jeffreys'),
                        ('template', 'exp=10')}
        assert not [x for x in grid.not_runnable(bench, 3) if x[1] is None]
        # their runs: the same per-bench arguments and seed as the first grid, each in its own sub-folder
        first = grid.command(bench, 'OUT')
        for part in (3, 4):
            r, r1 = runs['grid_%s_%d' % (bench, part)], runs['grid_' + bench]
            assert r.args == grid.args(bench, part) and r.methods == tuple(grid.methods(bench, part))
            assert (r.seed, r.sources, r.experiments) == (r1.seed, r1.sources, r1.experiments)
            cmd = grid.command(bench, 'OUT', part)
            assert cmd[cmd.index('--grid-name') + 1] == 'grid_%s_%d' % (bench, part)
            assert cmd[:cmd.index('--grid-name')] == first[:first.index('--methods')]
        assert 'xrf-sherpa' in runs['grid_%s_4' % bench].note


ESC = grid.Variant('pyxrf', 'escape', 'model', 'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=data/esc=1')
EACH_WIDTH = grid.Variant('reader', 'width', 'fixed_resolution', 'readereach:m=p1p3', 'readereach:m=p1p2p3')


def test_pairs_across_two_runs_never_mix_runs():
    # the base only in the first run, the variant only in the second: no pair
    assert paired.pairs([_row(EACH_WIDTH.base, 'c1', 'grid_synthetic'),
                         _row(EACH_WIDTH.method, 'c1', 'grid_synthetic_2')], variants=[EACH_WIDTH]) == []
    # both runs read together: every pair's two rows come from its own run
    r1 = [_row(ESC.base, 'c1', 'grid_synthetic', bias='0.02'), _row(ESC.method, 'c1', 'grid_synthetic'),
          _row(EACH_WIDTH.method, 'c1', 'grid_synthetic')]
    r2 = [_row(m, 'c1', 'grid_synthetic_2') for m in (ESC.base, ESC.method, EACH_WIDTH.base, EACH_WIDTH.method)]
    got = paired._judged('time_series', 'scores', [('grid_synthetic', 1, {'scores.csv': r1}),
                                                   ('grid_synthetic_2', 2, {'scores.csv': r2})])
    assert got and all(p['a']['run'] == p['b']['run'] == p['run'] for p, _, _ in got)
    assert {(p['method'], p['run']) for p, _, _ in got} == {(ESC.method, 'grid_synthetic_2'),
                                                            (EACH_WIDTH.method, 'grid_synthetic_2')}


def test_the_second_run_supersedes_the_first_where_a_change_is_in_both():
    p1 = dict(engine='pyxrf', choice='escape', option='model', base=ESC.base, run='grid_blanks', condition='c1')
    p1b = dict(p1, condition='c2')
    p2 = dict(p1, run='grid_blanks_2')
    other = dict(p1, choice='window', option='lines_1kev', condition='c1')
    got = paired.supersede([p1, p1b, other, p2], ['grid_blanks', 'grid_blanks_2'])
    # c1: the second run's pair; c2 (only in the first run) and a change of the first run only stay
    assert got == [p1b, other, p2]
    assert paired.supersede([p2, p1], ['grid_blanks', 'grid_blanks_2']) == [p2]
    # through the page's reading: a part-1 change found in the second run's rows is not paired there (that part
    # holds only the each-spectrum changes and the re-run); the re-run one replaces the first run's
    first_only = grid.Variant('pymca', 'shape', 'tails', 'pymca:tails=0/bg=s30', 'pymca:tails=1/bg=s30')
    assert first_only in grid.variants('blanks', 1) and first_only not in grid.variants('blanks', 2)
    rows = [ESC.base, ESC.method, first_only.base, first_only.method]
    runs = [('grid_blanks', 1, {'scores.csv': [_row(m, 'c1', 'grid_blanks') for m in rows]}),
            ('grid_blanks_2', 2, {'scores.csv': [_row(m, 'c1', 'grid_blanks_2') for m in rows]})]
    got = {(p['method'], p['run']) for p, _, _ in paired._judged('time_series', 'scores', runs)}
    assert got == {(ESC.method, 'grid_blanks_2'), (first_only.method, 'grid_blanks')}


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


def test_robust_or_plain_pull_sd_is_decided_once_per_pair():
    # only the variant has half its fits failed: the robust pull SD for both, not plain against robust
    a = dict(pull_sd='3.0', robust_pull_sd='1.0')
    b = dict(failed='600', pull_sd='5.0', robust_pull_sd='1.02')
    s = _score('time_series', a, b, 'pull_sd')
    assert s['a'][0] == 1.0 and s['b'][0] == 1.02 and s['verdict'] == 'no clear change'
    assert 'robust pull SD for both' in s['note']
    # the same with the base mostly failed
    s = _score('time_series', b, a, 'pull_sd')
    assert s['a'][0] == 1.02 and s['b'][0] == 1.0
    # robust mode with the robust pull SD missing on one side, on a run without robust scores: not scored
    s = _score('time_series', dict(pull_sd='3.0'), b, 'pull_sd')
    assert s['verdict'] == 'not scored' and 'missing' in s['note'] and 'no robust scores' in s['note']
    s = _score('time_series', a, dict(failed='600', pull_sd='5.0'), 'pull_sd')
    assert s['verdict'] == 'not scored'
    # ... on a run with robust scores: the one-sided rule (the side without it is worse)
    rf = dict(robust_file='1')
    s = _score('time_series', dict(rf, pull_sd='3.0'), dict(rf, **b), 'pull_sd')
    assert s['verdict'] == 'helps' and s['missing'] == 'base' and s['note'] == 'the base gives no robust pull SD'
    s = _score('time_series', dict(rf, **a), dict(rf, failed='600', pull_sd='5.0'), 'pull_sd')
    assert s['verdict'] == 'hinders' and s['missing'] == 'variant'
    # missing on both sides: not scored even so
    s = _score('time_series', dict(rf, failed='600'), dict(rf, failed='600'), 'pull_sd')
    assert s['verdict'] == 'not scored' and 'both sides' in s['note']
    # robust_file comes from robust.csv having rows of the run
    rows = paired.merged([_row(V.base, run='r1'), _row(V.base, run='r2')],
                         [dict(run='r1', condition='other', method=V.base, robust_pull_sd='1')])
    assert [r.get('robust_file') for r in rows] == ['1', None]
    # neither mostly failed: the plain pull SD for both, even where robust.csv is joined
    s = _score('time_series', dict(failed='499', pull_sd='1.5', robust_pull_sd='1.0'),
               dict(pull_sd='1.0', robust_pull_sd='1.5'), 'pull_sd')
    assert s['verdict'] == 'helps' and s['a'][0] == 1.5


def test_a_score_only_one_side_gives_counts_against_the_other():
    s = _score('time_series', {}, dict(bias=''), 'bias')
    assert s['verdict'] == 'hinders' and s['missing'] == 'variant' and s['note'] == 'the variant gives no bias'
    s = _score('time_series', dict(pull_sd='nan'), {}, 'pull_sd')
    assert s['verdict'] == 'helps' and s['missing'] == 'base' and s['note'] == 'the base gives no pull SD'
    s = _score('time_series', dict(sd=''), dict(sd=''), 'precision')
    assert s['verdict'] == 'not scored' and s['missing'] is None
    assert paired.verdict('time_series', _pair({}, dict(bias=''))) == 'hinders'


def test_coverage_is_judged_against_068():
    assert _score('single_spectrum', dict(coverage_68='0.4'), dict(coverage_68='0.66'),
                  'coverage')['verdict'] == 'helps'
    assert _score('single_spectrum', dict(coverage_68='0.68'), dict(coverage_68='0.95'),
                  'coverage')['verdict'] == 'hinders'


def test_curve_scores_and_failures_and_false_signal():
    assert _score('xfntr', dict(worst='0.05', chi2_dof='3'), dict(worst='0.02', chi2_dof='1.1'),
                  'worst_point')['verdict'] == 'helps'
    assert _score('xfntr', dict(worst='0.05', chi2_dof='1.0'), dict(worst='0.05', chi2_dof='2.5'),
                  'shape_chi2')['verdict'] == 'hinders'
    # 0 against 300 of 1000 failed: the precision of the fitted is unchanged, but the failures rise clearly
    p = _pair(dict(failed='0'), dict(failed='300'))
    j = paired.judge('time_series', p)
    by = {s['score']: s['verdict'] for s in j['scores']}
    assert by['precision'] == 'no clear change' and by['failure_rate'] == 'hinders' and j['verdict'] == 'hinders'
    assert {s['score'] for s in j['scores']} == {'bias', 'precision', 'pull_sd', 'failure_rate'}
    assert _score('single_spectrum', dict(failed='300'), dict(failed='0'), 'failure_rate')['verdict'] == 'helps'
    assert _score('time_series', dict(failed='10'), dict(failed='12'), 'failure_rate')['verdict'] == 'no clear change'
    x = 'detection_limit'
    assert _score(x, dict(false_per100='10', false_sd='1'), dict(false_per100='-2', false_sd='1'),
                  'false_signal')['verdict'] == 'helps'
    assert _score(x, dict(false_per100='1', false_sd='1'), dict(false_per100='20', false_sd='1'),
                  'false_signal')['verdict'] == 'hinders'


def test_the_detection_threshold_folds_failures_in_as_zeros():
    import statistics
    fitted = [2 + v / statistics.stdev([-2, -1, 0, 1, 2]) for v in (-2, -1, 0, 1, 2)]   # mean 2, SD 1
    every = fitted + [0.0] * 5
    row = dict(n='10', failed='5', false_per100='2', false_sd='1')
    t, se, mean, sd, n, failed = paired.threshold(row)
    assert mean == pytest.approx(statistics.mean(every)) and sd == pytest.approx(statistics.stdev(every))
    assert t == pytest.approx(abs(statistics.mean(every)) + 3 * statistics.stdev(every))
    assert se == pytest.approx(((sd / 10 ** 0.5) ** 2 + 9 * (sd / (2 * 9) ** 0.5) ** 2) ** 0.5)
    # every blank refused: all zeros, a threshold of 0
    assert paired.threshold(dict(n='10', failed='10'))[:2] == (0.0, 0.0)
    # fewer than 3 fitted (the file gives no mean then): taken as none fitted, a threshold of 0
    assert paired.threshold(dict(n='10', failed='8'))[:2] == (0.0, 0.0)
    assert paired.threshold(dict(n='10', failed='9', false_per100='5', false_sd='1'))[:2] == (0.0, 0.0)
    # 3 fitted with no mean in the file: not scored
    assert paired.threshold(dict(n='10', failed='7')) is None
    # refusing half the blanks lowers the threshold against the same fitted estimates
    assert paired.threshold(row)[0] < paired.threshold(dict(row, failed='0'))[0]


def test_the_false_signal_falls_steadily_as_refusals_rise():
    # base: 0 of 200 failed, fitted mean 1, SD 1. The variant refuses more and more: the threshold never rises
    # (no jump at 3 fitted), and against the base every one of 197..200 failed helps
    x = 'detection_limit'
    base = dict(n='200', failed='0', false_per100='1', false_sd='1')

    def var(f):
        return dict(n='200', failed=str(f), **({} if 200 - f < 3 else dict(false_per100='1', false_sd='1')))
    ts = [paired.threshold(var(f))[0] for f in range(190, 201)]
    assert all(b <= a for a, b in zip(ts, ts[1:])), ts
    assert ts[-3:] == [0.0, 0.0, 0.0] and ts[-4] > 0                          # 198..200 at 0, 197 above
    verdicts = [_score(x, base, var(f), 'false_signal')['verdict'] for f in (197, 198, 199, 200)]
    assert verdicts == ['helps'] * 4


def test_xfntr_chi2_has_a_standard_error_from_its_points(tmp_path):
    syn, _ = _fixture(tmp_path)
    d = paired.load(syn, 'grid_synthetic')
    r = d['series_scores.csv'][0]
    assert (r['n'], r['points'], r['dof']) == ('40', '4', '2')      # 10 repeats x 4 points; 3 strong - 1
    assert float(r['chi2_dof']) == pytest.approx(3)                  # all strong points finite: unchanged
    # t^2 terms with nu = 10 - 1 = 9: ideal 9/7, variance 2 nu^2 (nu - 1) / ((nu - 2)^2 (nu - 4)) per term
    nu = 9
    ideal, var = nu / (nu - 2), 2 * nu ** 2 * (nu - 1) / ((nu - 2) ** 2 * (nu - 4))
    assert paired.chi2_ideal(nu) == (pytest.approx(ideal), pytest.approx(var))
    a = dict(worst='0.05', chi2_dof='3', dof='100', reps='10')
    b = dict(worst='0.05', chi2_dof='1.3', dof='100', reps='10')
    s = _score('xfntr', a, b, 'shape_chi2')
    assert s['a'][2] == pytest.approx((var / 100) ** 0.5) and s['threshold'] is not None
    assert s['a'][1] == pytest.approx(3 - ideal) and s['b'][1] == pytest.approx(1.3 - ideal)
    assert s['verdict'] == 'helps'
    # 1.0 is further from 9/7 than 1.3 is: with repeats, a chi-squared of 1 is not ideal
    s = _score('xfntr', dict(a, chi2_dof='1.3'), dict(a, chi2_dof='1.0'), 'shape_chi2')
    assert s['change'] > 0
    # nu <= 4: no standard error, the 50 % rule; nu <= 2: not given (both sides: not scored)
    s = _score('xfntr', dict(a, reps='5'), dict(b, reps='5'), 'shape_chi2')
    assert s['threshold'] is None and s['fraction'] == 0.5
    assert _score('xfntr', dict(a, reps='3'), dict(b, reps='3'), 'shape_chi2')['verdict'] == 'not scored'
    # without the curve's points: no standard error, and 50 % instead of 10 %
    s = _score('xfntr', dict(chi2_dof='1.0', reps='10'), dict(chi2_dof='1.3', reps='10'), 'shape_chi2')
    assert s['threshold'] is None and s['relative'] == pytest.approx(0.65) and s['verdict'] == 'no clear change'
    s = _score('xfntr', dict(chi2_dof='4', reps='10'), dict(chi2_dof='1.3', reps='10'), 'shape_chi2')   # > 50 % of 4
    assert s['verdict'] == 'helps'


def test_xfntr_chi2_is_rescaled_to_the_finite_strong_points(tmp_path):
    # 4 strong points, one failed on every repeat (ratio nan): the tool divided by 4 - 1, the finite give 3 - 1
    _write(tmp_path / 'series_scores.csv', [dict(series='s', method=m, failed=10, scale=1, worst=0.1, chi2_dof=2,
                                                 reps=10) for m in ('A', 'B')])
    pts = [(150, 1, 0.01), (300, 'nan', 'nan'), (600, 1, 0.01), (900, 1, 0.01), (50, 1, 0.01)]
    rows = [dict(series='s', method='A', qz=0, truth=t, ratio=r, se=e) for t, r, e in pts]
    # B: only one strong point finite, so its chi-squared is missing
    rows += [dict(series='s', method='B', qz=0, truth=t, ratio=r if t == 150 else 'nan', se=e) for t, r, e in pts]
    _write(tmp_path / 'series.csv', rows)
    a, b = paired.load(tmp_path, 'r')['series_scores.csv']
    assert (a['strong'], a['strong_finite'], a['dof']) == ('4', '3', '2')
    assert float(a['chi2_dof']) == pytest.approx(2 * 3 / 2) and a['chi2_dof_file'] == '2'
    assert b['chi2_dof'] == '' and b['dof'] == '' and paired.score('shape_chi2', b) is None


def test_an_xfntr_verdict_on_the_worst_point_alone_is_indicative():
    j = paired.judge('xfntr', _pair(dict(worst='0.05', chi2_dof='1.0'), dict(worst='0.02', chi2_dof='1.0')))
    assert j['verdict'] == 'helps' and j['indicative']
    j = paired.judge('xfntr', _pair(dict(worst='0.05', chi2_dof='3'), dict(worst='0.02', chi2_dof='1.0')))
    assert j['verdict'] == 'helps' and not j['indicative']


def test_refusals_on_the_weakest_line_count_as_failures():
    scores = [_row('A', 'b|t|1000|0.1', failed='10', ratio='0.1'), _row('A', 'b|t|1000|1', failed='0', ratio='1'),
              _row('B', 'b|t|1000|0.1', failed='400', ratio='0.1'), _row('B', 'b|t|1000|1', failed='0', ratio='1')]
    zero = [dict(run='r', condition='b|t|1000|0', method=m, n='1000', failed='0', false_per100='1', false_se='0.03',
                 false_sd='1') for m in 'AB']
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
    assert [s['verdict'] for s in j['scores']] == ['not scored'] * 3 + ['no clear change']   # + failure rate
    assert j['verdict'] == 'no clear change'
    # without the counts too, nothing is scored
    a = {k: v for k, v in a.items() if k not in ('n', 'failed')}
    b = {k: v for k, v in b.items() if k not in ('n', 'failed')}
    assert paired.verdict('time_series', paired.pairs([a, b], variants=[V])[0]) == 'not scored'
    # an empty or non-finite value on both sides too
    assert _score('time_series', dict(bias=''), dict(bias=''), 'bias')['verdict'] == 'not scored'
    assert _score('time_series', dict(bias='nan'), dict(bias='inf'), 'bias')['verdict'] == 'not scored'
    assert paired.verdict('exafs', _pair({}, {})) == 'not scored'


def test_inappropriate_choices_are_marked_not_recommended():
    v = grid.Variant('xeray', 'series', 'from_sum', 'xeray:win=2/wt=0', 'xeray:series=1')
    p = paired.pairs([_row(v.base), _row(v.method)], variants=[v])[0]
    assert not paired.judge('single_spectrum', p)['recommended']          # single spectra: each spectrum alone
    assert paired.judge('time_series', p)['recommended']
    v = grid.Variant('reader', 'refusal', 'refuse_not_credible', 'p1p3', 'p1p3+credible')
    p = paired.pairs([_row(v.base), _row(v.method)], variants=[v])[0]
    # refusing a series whose line cannot be the element's is a refusal, which the detection limit counts
    # as a non-detection, so it is appropriate there (spec section 5)
    assert paired.judge('detection_limit', p)['recommended']
    # decided by the variant alone: a change away from an inappropriate base is not marked
    v = grid.Variant('xeray', 'series', 'each', 'xeray:series=1', 'xeray:win=2/wt=0')
    p = paired.pairs([_row(v.base), _row(v.method)], variants=[v])[0]
    assert paired.judge('single_spectrum', p)['recommended']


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
        ('clean', 'core', var, 200, 0, 0.0, 0.001, 0.01, 1.0),
        # XeRay with the series step: inappropriate for single spectra
        ('clean', 'core', XERAY_SERIES.base, 200, 0, 0.0, 0.001, 0.01, 1.0),
        ('clean', 'core', XERAY_SERIES.method, 200, 0, 0.0, 0.001, 0.01, 1.0))])
    _write(syn / 'robust.csv', [dict(condition='clean', method=m, n=200, failed=0, median_rel=0, median_pull=0,
                                     robust_pull_sd=1, coverage_68=0.68) for m in (base, var)])
    _write(syn / 'series_scores.csv', [dict(series='xfntr_smooth', method=m, failed=0, scale=1, worst=w,
                                            chi2_dof=c, reps=10) for m, w, c in ((base, 0.05, 3), (var, 0.01, 1))])
    _write(syn / 'series.csv', [dict(series='xfntr_smooth', method=m, qz=q, truth=t, ratio=1, se=0.01)
                                for m in (base, var) for q, t in ((0.01, 50), (0.02, 150), (0.03, 300), (0.04, 900))])
    _write(syn / 'conditions.csv', [
        dict(condition='counts_100', factor='counts', target='Zn K', describe='Zn 100 photons', line_kev=8.6,
             fwhm_kev=0.19, series=10, beam_kev=10),
        dict(condition='clean', factor='core', target='Zn K', describe='Zn 1e4 photons, no scatter',
             line_kev=8.6, fwhm_kev=0.19, series=10, beam_kev=10)])
    _write(bl / 'scores.csv', [dict(condition='E10-f|Zn K|1000|0.1', method=m, n=200, failed=f, bias=0.0,
                                    bias_se=0.01, sd=0.1, pull_sd=1.0, ratio=0.1) for m, f in ((base, 0), (var, 50))])
    _write(bl / 'zero.csv', [dict(condition='E10-f|Zn K|1000|0', method=m, n=200, failed=0, false_per100=1,
                                  false_se=0.07, false_sd=1) for m in (base, var)])
    return syn, bl


def test_the_page_renders_from_a_small_fixture(tmp_path):
    syn, bl = _fixture(tmp_path)
    data = {'synthetic': paired.load(syn, 'grid_synthetic'), 'blanks': paired.load(bl, 'grid_blanks')}
    text = paired.page(data)
    assert text == paired.page(data)                       # deterministic
    assert text.startswith('# Equal terms') and text.endswith('\n') and '\r' not in text
    assert 'PyMca, line shape: Gaussian → Gaussian with tails' in text
    assert '## Not runnable one-factor changes' in text
    # reasons in the options' words, not ids
    assert ("the nearest it can run with statistics: least squares with weights from a first fit's model also has "
            'series: the series step instead of each spectrum fitted alone') in text
    main = text.split('## Appendix')[0]
    for word in ('None', 'badness', 'METHODS', 'tuned twin', 'plain reference id', "shootout's own",
                 'from_sum', 'model_weights', '`pymca:', 'fitbench.', 'xrf_tune'):
        assert word not in main, word
    assert ' scatter' not in main.replace('excitation scatter', '')
    assert 'does not apply' in main
    assert '√(max(p (1 − p), 1/n) / n)' in main and 'independent' in main
    assert 'variant gives no' in main and '|M| + 3 S' in main
    xf = main.split('## XFNTR')[1].split('## Burn test')[0]
    assert 'number of curves' in xf and 'level columns are empty' in xf and 'no pull column' in xf
    assert 'pymca:tails=1/bg=s30' in text.split('## Appendix')[1]
    run_line = next(t for t in text.splitlines() if t.startswith('- `grid_synthetic`'))
    assert '--replicates 20' in run_line and '--blank-replicates' not in run_line
    assert 'takes hours there' in text
    assert '## How a verdict is made' in text and '**A worked pair.**' in text
    assert 'not recommended for this type' not in text.split('## Single spectrum')[0].split('## Burn test')[1]
    # the inappropriate variant is marked under single spectrum, on its row with results
    single = main.split('## Single spectrum')[1].split('## Detection limit')[0]
    synth_single = single.split('### Synthetic')[1].split('###')[0]
    xrow = next(t for t in synth_single.splitlines() if t.startswith('| XeRay, series:'))
    assert 'not recommended for this type' in xrow and 'no results in the run' not in xrow
    assert 'series step' in single and 'second grid run' in single and 'next grid run' not in single
    assert 'reader, from each spectrum fitted alone, …' in single
    # a grid change with no pairs is listed, not dropped
    prow = next(t for t in synth_single.splitlines() if t.startswith('| PyXRF,'))
    assert 'no results in the run' in prow
    assert 'catalog.md' in main and 'only they declare' in main
    # what each type judges, and what not
    burn = main.split('## Burn test')[1].split('## Single spectrum')[0]
    assert 'Judged here:' in burn and 'no trend' in burn
    det = main.split('## Detection limit')[1].split('## EXAFS')[0]
    assert 'calibrated p-values and detection power' in det and 'weakest line' in det
    # plain words: the glossary before the first type, settings not knobs, relative units
    assert main.index('## Words used here') < main.index('## XFNTR')
    for word in ('**Pull**', '**The series step**', '**Base**', '**Variant**', '**One factor**', '**Setting**',
                 '**XFNTR and Qz**', '**SNIP strip**', '**se₁, se₂**'):
        assert word in main, word
    assert 'knob' not in main
    assert 'SD of estimate/truth − 1' in main and 'the SD of the estimates;' not in main
    assert 'fraction of the truth' in main and 'except the series-length conditions' in main
    assert 'except the error, which comes from the fit' in main
    assert 'ν/(ν − 2)' in main
    assert 'No data yet' in text.split('## EXAFS')[1]
    for word in ('C:\\', '/Users/', 'python.exe', '.venvs'):
        assert word not in text


def test_the_page_reads_the_second_run_and_labels_its_changes(tmp_path):
    syn, bl = _fixture(tmp_path)
    syn2 = tmp_path / 'grid_synthetic_2'
    syn2.mkdir()
    cols = ('condition', 'factor', 'method', 'n', 'failed', 'bias', 'bias_se', 'sd', 'pull_sd')
    _write(syn2 / 'scores.csv', [dict(zip(cols, r)) for r in (
        ('clean', 'core', EACH_WIDTH.base, 200, 0, 0.05, 0.001, 0.01, 1.0),
        ('clean', 'core', EACH_WIDTH.method, 200, 0, 0.0, 0.001, 0.01, 1.0),
        ('clean', 'core', ESC.base, 200, 0, 0.0, 0.001, 0.01, 1.0),
        ('clean', 'core', ESC.method, 200, 0, 0.0, 0.001, 0.01, 1.0))])
    data = {'grid_synthetic': paired.load(syn, 'grid_synthetic'), 'grid_blanks': paired.load(bl, 'grid_blanks'),
            'grid_synthetic_2': paired.load(syn2, 'grid_synthetic_2')}
    text = paired.page(data)
    main = text.split('## Appendix')[0]
    assert 'Synthetic spectra, second grid run: scored below.' in main
    assert 'Real blanks with a synthetic line, second grid run: not run yet.' in main
    assert "the second run's pairs replace the first's" in main
    single = main.split('## Single spectrum')[1].split('## Detection limit')[0]
    synth = single.split('### Synthetic')[1].split('###')[0]
    row = next(t for t in synth.splitlines()
               if t.startswith('| reader, from each spectrum fitted alone, line width: free → fixed'))
    assert row.split('|')[2].strip() == '1'                          # helps on the one condition
    esc = next(t for t in synth.splitlines() if t.startswith('| PyXRF, escape peaks:'))
    assert esc.split('|')[5].strip() == '1'                          # no clear change, from the second run
    blank = single.split('### Real blanks')[1].split('###')[0]
    assert 'its run is not made yet' in blank
    assert '--grid-name grid_synthetic_2' in text.split('## Appendix')[1]


TEMPLATE_EACH = grid.Variant('template', 'series', 'each', 'template:win=2/series=1', 'template:win=2/series=0')
TEMPLATE_SMOOTH = grid.Variant('template', None, 'smooth=5', 'template:win=2/series=1',
                               'template:win=2/series=1/smooth=5')
SHERPA_W = grid.Variant('sherpa', 'statistics', 'wstat', 'sherpa:stat=cash/bkg=template',
                        'sherpa:stat=wstat/bkg=template')
W_ROW = 'from the second base, statistics: Poisson likelihood → W statistic against a measured background'


def test_all_engines_side_by_side_renders_from_a_fixture(tmp_path):
    cols = ('condition', 'factor', 'method', 'n', 'failed', 'bias', 'bias_se', 'sd', 'pull_sd')
    syn, syn3, syn4 = tmp_path / 'grid_synthetic', tmp_path / 'grid_synthetic_3', tmp_path / 'grid_synthetic_4'
    for d in (syn, syn3, syn4):
        d.mkdir()
    # the first grid: PyMca's base and its tails (helps on counts_100)
    _write(syn / 'scores.csv', [dict(zip(cols, r)) for r in (
        ('counts_100', 'counts', V.base, 200, 0, 0.05, 0.01, 0.2, 1.4),
        ('counts_100', 'counts', V.method, 200, 0, 0.0, 0.01, 0.2, 1.0),
        ('clean', 'core', V.base, 200, 0, 0.0, 0.001, 0.01, 1.0),
        ('clean', 'core', V.method, 200, 0, 0.0, 0.001, 0.01, 1.0))])
    # the template fit: its base, the series step taken away (helps on both conditions), and a smoothed blank
    _write(syn3 / 'scores.csv', [dict(zip(cols, r)) for r in (
        ('counts_100', 'counts', TEMPLATE_EACH.base, 200, 0, 0.08, 0.01, 0.2, 1.4),
        ('counts_100', 'counts', TEMPLATE_EACH.method, 200, 0, 0.0, 0.01, 0.2, 1.0),
        ('counts_100', 'counts', TEMPLATE_SMOOTH.method, 200, 0, 0.08, 0.01, 0.2, 1.4),
        ('clean', 'core', TEMPLATE_EACH.base, 200, 0, 0.05, 0.001, 0.01, 1.0),
        ('clean', 'core', TEMPLATE_EACH.method, 200, 0, 0.0, 0.001, 0.01, 1.0),
        ('clean', 'core', TEMPLATE_SMOOTH.method, 200, 0, 0.05, 0.001, 0.01, 1.0))])
    _write(syn4 / 'scores.csv', [dict(zip(cols, r)) for r in (
        ('counts_100', 'counts', 'sherpa:stat=cash/bkg=poly', 200, 0, 0.02, 0.01, 0.2, 1.1),
        ('counts_100', 'counts', SHERPA_W.base, 200, 0, 0.03, 0.01, 0.2, 1.1),
        ('counts_100', 'counts', SHERPA_W.method, 200, 0, 0.04, 0.01, 0.2, 1.1),
        ('clean', 'core', 'sherpa:stat=cash/bkg=poly', 200, 0, 0.01, 0.001, 0.01, 1.0),
        ('clean', 'core', SHERPA_W.base, 200, 0, 0.01, 0.001, 0.01, 1.0),
        ('clean', 'core', SHERPA_W.method, 200, 0, 0.01, 0.001, 0.01, 1.0))])
    data = {'grid_synthetic': paired.load(syn, 'grid_synthetic'),
            'grid_synthetic_3': paired.load(syn3, 'grid_synthetic_3'),
            'grid_synthetic_4': paired.load(syn4, 'grid_synthetic_4')}
    text = paired.page(data)
    assert text == paired.page(data)
    main = text.split('## Appendix')[0]
    assert 'Synthetic spectra, third grid run (the template fit and the Bayesian fit): scored below.' in main
    assert 'fourth grid run (Sherpa, in its own environment): scored below' in main
    # the new changes, labelled in words; the settings as settings
    assert 'Template fit, series: the series step → each spectrum fitted alone' in main
    assert 'Template fit, a setting that is not a choice: the blank smoothed over 5 channels' in main
    assert "Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic" in main
    assert 'a ten times longer blank' in main and 'the other blank thinned ten times less' in main
    assert 'one per replicate series' in main and 'part of its noise is shared by every replicate' in main
    assert 'about 0.73 times the spread over redrawn blanks' in main
    assert 'W statistic needs the measured blank' in main
    # the side-by-side table: bases and the best variant, each score's median and wins, with units
    side = main.split('## All engines side by side')[1].split('## Not runnable')[0]
    assert 'the one with the most "helps" less "hinders" verdicts against it' in side
    assert 'no variant is shown where none helps more often than it hinders' in side
    single = side.split('### Single spectrum, synthetic spectra')[1].split('###')[0]
    lines = [t for t in single.splitlines() if t.startswith('|')]
    header = lines[0]
    assert '|bias| (fraction of the truth; 2 conditions)' in header
    assert '|coverage − 0.68| (fraction of spectra; 0 conditions)' in header      # no robust scores here
    rows = {tuple(c.strip() for c in t.split('|')[1:3]): [c.strip() for c in t.split('|')[3:-1]] for t in lines[2:]}
    assert set(rows) == {('PyMca', 'base'), ('PyMca', 'best variant: line shape: Gaussian → Gaussian with tails '
                                                       '(helps on 1, hinders on 0)'),
                         ('Template fit', 'base'),
                         ('Template fit', 'best variant: series: the series step → each spectrum fitted alone '
                                          '(helps on 2, hinders on 0)'),
                         ('Sherpa', 'base'),
                         # Sherpa's second base and its W, each a row of its own, in words
                         ('Sherpa', "second base: Cash's statistic on the measured blank"),
                         ('Sherpa', W_ROW)}
    # |bias| medians over the two conditions: PyMca 0.025, its variant 0, the template 0.065, without the series
    # step 0, Sherpa 0.015; wins: the two variants at 0 on both, PyMca's base at 0 on clean
    assert rows[('PyMca', 'base')][0] == '0.025 (1)'                # level with the variants on clean
    assert rows[('Template fit', 'base')][0] == '0.065 (0)'
    assert rows[('Sherpa', 'base')][0] == '0.015 (0)'
    assert rows[('Sherpa', "second base: Cash's statistic on the measured blank")][0] == '0.02 (0)'
    assert rows[('Sherpa', W_ROW)][0] == '0.025 (0)'
    best = [v for k, v in rows.items() if k[1].startswith('best variant')]
    assert all(v[0] == '0 (2)' for v in best)
    assert '2 conditions where every row has results' in single
    # no XeRay, PyXRF, Larch or reader rows: they have no results in the fixture
    assert 'XeRay' not in single and 'Bayesian fit' not in single
    # the appendix gives each run's environment
    app = text.split('## Appendix')[1]
    run4 = next(t for t in app.splitlines() if t.startswith('- `grid_synthetic_4`'))
    assert "Sherpa's environment (xrf-sherpa)" in run4 and '--grid-name grid_synthetic_4' in run4
    run3 = next(t for t in app.splitlines() if t.startswith('- `grid_synthetic_3`'))
    assert 'the fitting environment' in run3
    assert '`sherpa:stat=cash/bkg=template`' in app
    for word in ('C:\\', '/Users/', 'python.exe', '.venvs'):
        assert word not in text


def test_side_by_side_from_a_fixture():
    rows = [_row(TEMPLATE_EACH.base, 'c1', 'grid_synthetic_3', bias='0.1'),
            _row(TEMPLATE_EACH.method, 'c1', 'grid_synthetic_3', bias='0.0'),
            _row(TEMPLATE_EACH.base, 'c2', 'grid_synthetic_3', bias='0.3'),
            _row(TEMPLATE_EACH.method, 'c2', 'grid_synthetic_3', bias='0.2'),
            _row('bayes:win=2/series=1', 'c1', 'grid_synthetic_3', bias='0.05'),
            _row('bayes:win=2/series=1', 'c2', 'grid_synthetic_3', bias='0.5')]
    runs = [('grid_synthetic_3', 3, {'scores.csv': rows})]
    judged = paired._judged(paired.EXPERIMENTS[1], 'scores', runs)
    sb = paired.side_by_side('time_series', 'scores', runs, judged)
    assert [(e, w, m) for e, w, m, _ in sb['entries']] == [
        ('template', 'base', TEMPLATE_EACH.base), ('template', 'best variant', TEMPLATE_EACH.method),
        ('bayes', 'base', 'bayes:win=2/series=1')]
    bias = dict((n, (k, c)) for n, k, c in sb['scores'])['bias']
    assert bias[0] == 2 and bias[1] == [(0.2, 0), (0.1, 2), (0.275, 0)]
    assert sb['conditions'] == 2
    assert paired.side_by_side('time_series', 'scores', [('grid_synthetic_3', 3, None)], []) is None


def test_the_best_variant_is_from_the_base_recommended_and_helps_more_than_it_hinders():
    def pair(v, verdict, ok=True):
        return (dict(engine=v.engine, choice=v.choice, option=v.option, base=v.base, method=v.method),
                dict(verdict=verdict, recommended=ok), None)
    smooth = TEMPLATE_SMOOTH
    each = TEMPLATE_EACH
    terr = grid.Variant('template', None, 'terr=1', each.base, 'template:win=2/series=1/terr=1')
    # helps - hinders ranks: the smoothed blank helps 3 and hinders 2 (+1); the series step taken away helps 2
    # and hinders 0 (+2), so it wins though it helps fewer times
    judged = ([pair(smooth, paired.HELPS)] * 3 + [pair(smooth, paired.HINDERS)] * 2
              + [pair(each, paired.HELPS)] * 2)
    assert paired._best_variants(judged, 'synthetic')['template'][0] == each
    # one not recommended for the type is never the best, however often it helps
    judged = [pair(each, paired.HELPS, ok=False)] * 5 + [pair(smooth, paired.HELPS)]
    assert paired._best_variants(judged, 'synthetic')['template'][0] == smooth
    # none where no variant helps more often than it hinders
    judged = [pair(smooth, paired.HELPS), pair(smooth, paired.HINDERS), pair(terr, paired.HINDERS)]
    assert 'template' not in paired._best_variants(judged, 'synthetic')
    # a variant changed from another base of the engine (Sherpa's W, from its second base) is never shown
    # against the side-by-side base
    assert SHERPA_W.base != grid.ENGINE_BASE['sherpa']
    assert 'sherpa' not in paired._best_variants([pair(SHERPA_W, paired.HELPS)] * 4, 'synthetic')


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


# ---- not run here: a variant whose input cannot be made on a condition ----------------------------------------

TEMPLATE_EXP = grid.Variant('template', None, 'exp=10', 'template:win=2/series=1', 'template:win=2/series=1/exp=10')
# the twelve blank x line x background cells where the other blank holds too few counts for a ten times longer
# blank (all at background 3000)
TOO_FEW = {'E10-k|Cu K|3000', 'E10-f|Cu K|3000', 'E9.2-a|Ni K|3000', 'E9.2-b|Ni K|3000', 'E9.2-c|Cu K|3000',
           'E9.2-c|Ni K|3000', 'E9.2-d|Cu K|3000', 'E9.2-d|Ni K|3000', 'E6.1-a|Ti K|3000', 'E6.1-a|La L|3000',
           'E6.1-b|Ti K|3000', 'E6.1-b|La L|3000'}
CELLS = [(b, t) for b, ts in (('E10-k', 'Zn K,Cu K'), ('E10-f', 'Zn K,Cu K'), ('E9.2-a', 'Cu K,Ni K'),
                              ('E9.2-b', 'Cu K,Ni K'), ('E9.2-c', 'Cu K,Ni K'), ('E9.2-d', 'Cu K,Ni K'),
                              ('E6.1-a', 'Cr K,Ti K,La L'), ('E6.1-b', 'Cr K,Ti K,La L'),
                              ('E6.1-c', 'Cr K,Ti K,La L'), ('E6.1-d', 'Cr K,Ti K,La L')) for t in ts.split(',')]


def test_the_grid_knows_where_the_longer_blank_cannot_be_made():
    """Asked of the blank's own source for each of the 48 cells: the ten times longer blank cannot be made in the
    twelve, and every other method that reads a blank (the template fit's base, Sherpa on the blank) can be made
    everywhere; a method that reads no blank, the synthetic bench and an unknown condition never refuse."""
    missing = set()
    for bid, target in CELLS:
        for bg in (1000, 3000):
            for ratio in (0, 0.1):
                cond = '%s|%s|%d|%g' % (bid, target, bg, ratio)
                why = grid.input_missing('blanks', TEMPLATE_EXP.method, cond)
                if why:
                    assert 'too few counts' in why and 'more than 1' in why
                    missing.add(cond.rsplit('|', 1)[0])
                for m in (TEMPLATE_EXP.base, 'sherpa:stat=cash/bkg=template', SHERPA_W.method):
                    assert grid.input_missing('blanks', m, cond) is None, (m, cond)
    assert missing == TOO_FEW
    assert grid.input_missing('blanks', V.method, 'E10-k|Cu K|3000|0') is None
    assert grid.input_missing('synthetic', TEMPLATE_EXP.method, 'hard') is None
    assert grid.input_missing('blanks', TEMPLATE_EXP.method, 'c1') is None
    # the thinning is the run's own, from its conditions.csv row: a thinning of 0.5 leaves too few counts anywhere
    assert grid.input_missing('blanks', TEMPLATE_EXP.method, 'E10-k|Zn K|1000|0') is None
    assert grid.input_missing('blanks', TEMPLATE_EXP.method, 'E10-k|Zn K|1000|0', {'p': '0.5'})
    assert grid.blank_asked(TEMPLATE_EXP.method) == {'exposure': 10.0} and grid.blank_asked(V.method) is None
    assert grid.blank_asked('sherpa:stat=cash/bkg=poly') is None and grid.blank_asked(SHERPA_W.method) == {}


def _not_run_fixture(tmp_path):
    d = tmp_path / 'grid_blanks_3'
    d.mkdir()
    base, var = TEMPLATE_EXP.base, TEMPLATE_EXP.method
    cols = ('condition', 'method', 'n', 'failed', 'bias', 'bias_se', 'sd', 'pull_sd', 'ratio')
    _write(d / 'scores.csv', [dict(zip(cols, r)) for r in (
        ('E10-k|Cu K|3000|0.1', base, 200, 0, 0.01, 0.01, 0.1, 1.0, 0.1),
        ('E10-k|Cu K|3000|0.1', var, 200, 200, '', '', '', '', 0.1),          # no blank of 10 x can be made
        ('E10-k|Cu K|1000|0.1', base, 200, 0, 0.01, 0.01, 0.1, 1.0, 0.1),
        ('E10-k|Cu K|1000|0.1', var, 200, 200, '', '', '', '', 0.1))])       # it can: these failures count
    _write(d / 'zero.csv', [dict(condition='E10-k|Cu K|3000|0', method=m, n=200, failed=f, **kw) for m, f, kw in (
        (base, 0, dict(false_per100=2, false_se=0.07, false_sd=1)), (var, 200, {}))])
    return {'grid_blanks_3': paired.load(d, 'grid_blanks_3')}


def test_a_variant_whose_input_cannot_be_made_is_not_run_here(tmp_path):
    """The longer blank's refusals where it cannot be made are neither failures (which would read "hinders") nor a
    false signal of 0 (which would read "helps"): those pairs are not run here, listed apart with the reason.
    Where it can be made, its failures count as any method's."""
    data = _not_run_fixture(tmp_path)
    runs = [('grid_blanks_3', 3, data['grid_blanks_3'])]
    judged = paired._judged('time_series', 'scores', runs)
    got = {p['condition']: (j['verdict'], p.get('not_run')) for p, j, _ in judged}
    verdict, why = got['E10-k|Cu K|3000|0.1']
    assert verdict == paired.NOT_RUN_HERE and 'too few counts' in why
    assert got['E10-k|Cu K|1000|0.1'] == (paired.HINDERS, None)
    det = paired._judged('detection_limit', 'detection', runs)
    assert [(p['condition'], j['verdict']) for p, j, _ in det] == [('E10-k|Cu K|3000|0', paired.NOT_RUN_HERE)]
    # without the reason (a method that ran and failed) the zero condition's false signal would read "helps"
    fs = next(x for x in paired.judge('detection_limit', det[0][0])['scores'] if x['score'] == 'false_signal')
    assert fs['verdict'] == paired.HELPS
    text = paired.page(data)
    ts = text.split('## Burn test / time series')[1].split('\n## ')[0].split('### Real blanks')[1]
    row = next(t for t in ts.splitlines() if t.startswith('| Template fit, a setting that is not a choice: a ten'))
    cells = [c.strip() for c in row.split('|')[1:-1]]
    assert cells[1:6] == ['0', '1', '0', '0', '0'] and 'not run here on 1' in cells[-1]
    apart = ts.split('Not run here: ')[1]
    assert 'counted neither as failures nor as helps' in apart
    line = next(t for t in apart.splitlines() if r'E10-k\|Cu K\|3000' in t)
    assert 'too few counts' in line and '| 1 |' in line
    dl = text.split('## Detection limit')[1].split('\n## ')[0]
    row = next(t for t in dl.splitlines() if t.startswith('| Template fit, a setting that is not a choice: a ten'))
    assert [c.strip() for c in row.split('|')[2:7]] == ['0', '0', '0', '0', '0']
    assert r'E10-k\|Cu K\|3000' in dl.split('Not run here: ')[1]


def test_the_side_by_side_leaves_out_a_condition_where_a_row_is_not_run(tmp_path):
    """Where a shown row's input cannot be made, the condition is left out of every row's median, and counted."""
    data = _not_run_fixture(tmp_path)
    runs = [('grid_blanks_3', 3, data['grid_blanks_3'])]
    v = TEMPLATE_EXP
    helps = [(dict(engine=v.engine, choice=v.choice, option=v.option, base=v.base, method=v.method),
              dict(verdict=paired.HELPS, recommended=True), None)]
    sb = paired.side_by_side('time_series', 'scores', runs, helps)
    assert [(e, w, m) for e, w, m, _ in sb['entries']] == [('template', 'base', v.base),
                                                          ('template', 'best variant', v.method)]
    assert sb['conditions'] == 1 and sb['not_run'] == 1
