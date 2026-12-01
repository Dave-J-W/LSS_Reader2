# tests/test_fitbench_paired.py: the equal-terms grid (fitbench.grid) and its paired table and page
# (fitbench.paired). No engine is needed: the page is made from a small fixture.
import csv
import math

import pytest

from fitbench import adapters, grid, paired, rules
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


def _cmp(a, b, name):
    """One score of a pair, whatever type scores it (the rules are the score's own)."""
    p = _pair(a, b)
    return paired.compare(name, p['a'], p['b'])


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
                                         'grid_synthetic_3', 'grid_blanks_3', 'grid_synthetic_4', 'grid_blanks_4',
                                         # phase 5: the experiment types' runs, one per grid part and bench
                                         'types_synthetic', 'types_blanks', 'types_synthetic_2', 'types_blanks_2',
                                         'types_synthetic_3', 'types_blanks_3', 'types_synthetic_4',
                                         'types_blanks_4',
                                         # phase 6: the recommender's held-out runs (not grid parts)
                                         'heldout_synthetic', 'heldout_blanks',
                                         'heldout_types_synthetic', 'heldout_types_blanks']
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
    got = paired._judged('single_spectrum', 'scores', [('grid_synthetic', 1, {'scores.csv': r1}),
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
    got = {(p['method'], p['run']) for p, _, _ in paired._judged('single_spectrum', 'scores', runs)}
    assert got == {(ESC.method, 'grid_blanks_2'), (first_only.method, 'grid_blanks')}


# ---- verdicts -------------------------------------------------------------------------------------------------

def test_bias_in_each_direction_and_its_threshold():
    # threshold 2 * sqrt(0.001^2 + 0.001^2) = 0.00283
    assert _cmp({}, dict(bias='0.005'), 'bias')['verdict'] == 'helps'
    assert _cmp({}, dict(bias='-0.015'), 'bias')['verdict'] == 'hinders'
    assert _cmp({}, dict(bias='0.0125'), 'bias')['verdict'] == 'no clear change'
    assert _cmp({}, dict(bias='0.0130'), 'bias')['verdict'] == 'hinders'


def test_precision_needs_ten_percent_and_the_spread():
    # se of an SD of 1000 fits: sd / sqrt(1998); 0.1 -> 0.0022, spread about 0.0064
    assert _cmp({}, dict(sd='0.08'), 'precision')['verdict'] == 'helps'
    assert _cmp({}, dict(sd='0.12'), 'precision')['verdict'] == 'hinders'
    assert _cmp({}, dict(sd='0.105'), 'precision')['verdict'] == 'no clear change'  # < 10 %
    # 20 % relative but within the spread of 12 fits
    s = _cmp(dict(n='12'), dict(n='12', sd='0.12'), 'precision')
    assert s['verdict'] == 'no clear change' and abs(s['change']) > s['relative'] and abs(s['change']) < s['threshold']


def test_pull_sd_is_judged_against_one_and_robustly_where_half_fail():
    assert _cmp(dict(pull_sd='1.5'), dict(pull_sd='1.1'), 'pull_sd')['verdict'] == 'helps'
    assert _cmp(dict(pull_sd='0.95'), dict(pull_sd='0.6'), 'pull_sd')['verdict'] == 'hinders'
    assert _cmp(dict(pull_sd='0.8'), dict(pull_sd='1.2'), 'pull_sd')['verdict'] == 'no clear change'
    # 600 of 1000 failed: the robust pull SD is used, and without robust.csv it is not scored
    half = dict(failed='600', pull_sd='5')
    assert _cmp(half, half, 'pull_sd')['verdict'] == 'not scored'
    s = _cmp(dict(half, robust_pull_sd='2.0'), dict(half, robust_pull_sd='1.0'), 'pull_sd')
    assert s['verdict'] == 'helps' and 'robust' in s['a'][3]


def test_robust_or_plain_pull_sd_is_decided_once_per_pair():
    # only the variant has half its fits failed: the robust pull SD for both, not plain against robust
    a = dict(pull_sd='3.0', robust_pull_sd='1.0')
    b = dict(failed='600', pull_sd='5.0', robust_pull_sd='1.02')
    s = _cmp(a, b, 'pull_sd')
    assert s['a'][0] == 1.0 and s['b'][0] == 1.02 and s['verdict'] == 'no clear change'
    assert 'robust pull SD for both' in s['note']
    # the same with the base mostly failed
    s = _cmp(b, a, 'pull_sd')
    assert s['a'][0] == 1.02 and s['b'][0] == 1.0
    # robust mode with the robust pull SD missing on one side, on a run without robust scores: not scored
    s = _cmp(dict(pull_sd='3.0'), b, 'pull_sd')
    assert s['verdict'] == 'not scored' and 'missing' in s['note'] and 'no robust scores' in s['note']
    s = _cmp(a, dict(failed='600', pull_sd='5.0'), 'pull_sd')
    assert s['verdict'] == 'not scored'
    # ... on a run with robust scores: the one-sided rule (the side without it is worse)
    rf = dict(robust_file='1')
    s = _cmp(dict(rf, pull_sd='3.0'), dict(rf, **b), 'pull_sd')
    assert s['verdict'] == 'helps' and s['missing'] == 'base' and s['note'] == 'the base gives no robust pull SD'
    s = _cmp(dict(rf, **a), dict(rf, failed='600', pull_sd='5.0'), 'pull_sd')
    assert s['verdict'] == 'hinders' and s['missing'] == 'variant'
    # missing on both sides: not scored even so
    s = _cmp(dict(rf, failed='600'), dict(rf, failed='600'), 'pull_sd')
    assert s['verdict'] == 'not scored' and 'both sides' in s['note']
    # robust_file comes from robust.csv having rows of the run
    rows = paired.merged([_row(V.base, run='r1'), _row(V.base, run='r2')],
                         [dict(run='r1', condition='other', method=V.base, robust_pull_sd='1')])
    assert [r.get('robust_file') for r in rows] == ['1', None]
    # neither mostly failed: the plain pull SD for both, even where robust.csv is joined
    s = _cmp(dict(failed='499', pull_sd='1.5', robust_pull_sd='1.0'),
               dict(pull_sd='1.0', robust_pull_sd='1.5'), 'pull_sd')
    assert s['verdict'] == 'helps' and s['a'][0] == 1.5


def test_a_score_only_one_side_gives_counts_against_the_other():
    s = _cmp({}, dict(bias=''), 'bias')
    assert s['verdict'] == 'hinders' and s['missing'] == 'variant' and s['note'] == 'the variant gives no bias'
    s = _cmp(dict(pull_sd='nan'), {}, 'pull_sd')
    assert s['verdict'] == 'helps' and s['missing'] == 'base' and s['note'] == 'the base gives no pull SD'
    s = _cmp(dict(sd=''), dict(sd=''), 'precision')
    assert s['verdict'] == 'not scored' and s['missing'] is None
    assert paired.verdict('single_spectrum', _pair({}, dict(bias=''))) == 'hinders'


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
    # 0 against 300 of 1000 failed: the bias of the fitted is unchanged, but the failures rise clearly
    p = _pair(dict(failed='0'), dict(failed='300'))
    j = paired.judge('single_spectrum', p)
    by = {s['score']: s['verdict'] for s in j['scores']}
    assert by['bias'] == 'no clear change' and by['failure_rate'] == 'hinders' and j['verdict'] == 'hinders'
    assert {s['score'] for s in j['scores']} == {'bias', 'coverage', 'pull_sd', 'failure_rate'}
    assert paired.compare('precision', p['a'], p['b'])['verdict'] == 'no clear change'
    assert _score('single_spectrum', dict(failed='300'), dict(failed='0'), 'failure_rate')['verdict'] == 'helps'
    assert _cmp(dict(failed='10'), dict(failed='12'), 'failure_rate')['verdict'] == 'no clear change'
    # the false signal on bare blanks (zero.csv): no type scores it since phase 5, its rule stands
    assert _cmp(dict(false_per100='10', false_sd='1'), dict(false_per100='-2', false_sd='1'),
                'false_signal')['verdict'] == 'helps'
    assert _cmp(dict(false_per100='1', false_sd='1'), dict(false_per100='20', false_sd='1'),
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
    verdicts = [_cmp(base, var(f), 'false_signal')['verdict'] for f in (197, 198, 199, 200)]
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
    by = {s: paired.compare(s, p['a'], p['b'])['verdict'] for s in ('false_signal', 'failure_rate')}
    assert by == {'false_signal': 'no clear change', 'failure_rate': 'hinders'}


def test_mixed_and_combined_verdicts():
    p = _pair({}, dict(bias='0.001', pull_sd='2.0'))
    assert paired.verdict('single_spectrum', p) == 'mixed'
    p = _pair({}, dict(bias='0.001'))
    assert paired.verdict('single_spectrum', p) == 'helps'
    assert paired.verdict('single_spectrum', _pair({}, {})) == 'no clear change'


def test_a_missing_column_is_not_scored():
    a = {k: v for k, v in _row(V.base).items() if k not in ('bias', 'sd', 'pull_sd')}
    b = {k: v for k, v in _row(V.method).items() if k not in ('bias', 'sd', 'pull_sd')}
    p = paired.pairs([a, b], variants=[V])[0]
    j = paired.judge('single_spectrum', p)
    assert [s['verdict'] for s in j['scores']] == ['not scored'] * 3 + ['no clear change']   # + failure rate
    assert j['verdict'] == 'no clear change'
    # without the counts too, nothing is scored
    a = {k: v for k, v in a.items() if k not in ('n', 'failed')}
    b = {k: v for k, v in b.items() if k not in ('n', 'failed')}
    assert paired.verdict('single_spectrum', paired.pairs([a, b], variants=[V])[0]) == 'not scored'
    # an empty or non-finite value on both sides too
    assert _cmp(dict(bias=''), dict(bias=''), 'bias')['verdict'] == 'not scored'
    assert _cmp(dict(bias='nan'), dict(bias='inf'), 'bias')['verdict'] == 'not scored'
    # rows of another kind give none of a type's own scores (EXAFS: the edge step and chi), only the failures
    j = paired.judge('exafs', _pair({}, {}))
    assert [s['verdict'] for s in j['scores']] == ['not scored'] * 3 + ['no clear change']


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
    assert 'variant gives no' in main and '0.5 / √n' not in main
    xf = main.split('## XFNTR')[1].split('## Burn test')[0]
    assert 'number of curves' in xf and 'level columns are empty' in xf and 'after the curve' in xf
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
    assert 'Judged here:' in burn and "the rate's pull SD" in burn and 'Not judged yet' not in burn
    assert 'Not run yet: no pairs' in burn                    # the types runs are not in the fixture
    det = main.split('## Detection limit')[1].split('## EXAFS')[0]
    assert 'Kolmogorov–Smirnov distance' in det and 'at 100 photons' in det and 'Not judged yet' not in det
    # the grid runs' verdicts kept as sections of their own, each saying what it is judged from
    grid_burn = burn.split("### Each spectrum's estimate (the grid runs)")[1]
    assert 'Judged from the grid runs (scores.csv' in grid_burn and 'This is not the trend' in grid_burn
    assert "the relative bias (the mean of estimate/truth − 1), the SD of estimate/truth − 1, the pull SD, the "            "failure rate of each spectrum's estimate" in grid_burn
    row = next(t for t in grid_burn.split('#### Synthetic')[1].splitlines() if t.startswith('| PyMca, line shape'))
    assert [c.strip() for c in row.split('|')[2:4]] == ['1', '0']             # counts_100: the bias falls
    assert burn.index("### The rate over the series (the experiment types' runs)") < burn.index(
        "### Each spectrum's estimate (the grid runs)")
    assert "Judged from the experiment types' runs (trend/trend_scores.csv)" in burn
    grid_det = det.split('### The false signal (the grid runs)')[1]
    assert 'zero.csv' in grid_det and 'Refusing every blank therefore scores well on false signal' in grid_det
    assert 'the failure rate (on the weakest line)' in grid_det
    assert 'This bench has no data of this type in this section.' in grid_det.split('#### Synthetic')[1]
    assert '| PyMca, line shape' in grid_det.split('#### Real blanks')[1]
    assert 'unbounded with Gaussian errors' in det and 'conditional on the empirical threshold' in det
    assert 'refuses ≥ 95 % of blanks' in det
    side = main.split('## All engines side by side')[1].split('## Not runnable')[0]
    assert "### Burn test, each spectrum's estimate (the grid runs), synthetic spectra" in side
    assert '### Detection limit, the false signal (the grid runs), real blanks with a synthetic line' in side
    assert 'detection threshold (photons per 100 background counts' in side
    assert "The detection threshold (the grid runs' false signal) is |M| + 3 S" in main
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
    exafs = main.split('## EXAFS')[1].split('\n## ')[0]
    assert 'Not run yet: no pairs' in exafs and 'fit each point of the scan alone' in exafs
    assert 'This bench has no data of this type.' in exafs.split('### Real blanks')[1]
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
    judged = paired._judged('single_spectrum', 'scores', runs)
    sb = paired.side_by_side('single_spectrum', 'scores', runs, judged)
    assert [(e, w, m) for e, w, m, _ in sb['entries']] == [
        ('template', 'base', TEMPLATE_EACH.base), ('template', 'best variant', TEMPLATE_EACH.method),
        ('bayes', 'base', 'bayes:win=2/series=1')]
    bias = dict((n, (k, c)) for n, k, c in sb['scores'])['bias']
    assert bias[0] == 2 and bias[1] == [(0.2, 0), (0.1, 2), (0.275, 0)]
    assert sb['conditions'] == 2
    assert paired.side_by_side('single_spectrum', 'scores', [('grid_synthetic_3', 3, None)], []) is None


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


def test_the_grid_reads_the_types_runs_names():
    """The detection limit's names (blank|line|background: its bare blank) and the trend's
    (blank|line|background|N0 ratio|tau) are asked of the blank's source as the grid's are: the ten times longer
    blank cannot be made at 3000 counts of E10-k's Cu K box, and it can at the trend's 1000."""
    why = grid.input_missing('blanks', TEMPLATE_EXP.method, 'E10-k|Cu K|3000')
    assert why and 'too few counts' in why
    assert grid.input_missing('blanks', TEMPLATE_EXP.method, 'E10-k|Cu K|1000') is None
    assert grid.input_missing('blanks', TEMPLATE_EXP.method, 'E10-k|Cu K|1000|3|tau1x') is None
    assert grid.input_missing('blanks', TEMPLATE_EXP.method, 'E10-k|Zn K|1000|3|tau3x') is None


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
    judged = paired._judged('single_spectrum', 'scores', runs)
    got = {p['condition']: (j['verdict'], p.get('not_run')) for p, j, _ in judged}
    verdict, why = got['E10-k|Cu K|3000|0.1']
    assert verdict == paired.NOT_RUN_HERE and 'too few counts' in why
    assert got['E10-k|Cu K|1000|0.1'] == (paired.HINDERS, None)
    det = paired._judged('detection_limit', 'detection', runs)
    assert [(p['condition'], j['verdict']) for p, j, _ in det] == [('E10-k|Cu K|3000|0', paired.NOT_RUN_HERE)]
    # without the reason (a method that ran and failed) the zero condition's false signal would read "helps"
    fs = paired.compare('false_signal', det[0][0]['a'], det[0][0]['b'])
    assert fs['verdict'] == paired.HELPS
    text = paired.page(data)
    ts = text.split('## Single spectrum')[1].split('\n## ')[0].split('### Real blanks')[1]
    row = next(t for t in ts.splitlines() if t.startswith('| Template fit, a setting that is not a choice: a ten'))
    cells = [c.strip() for c in row.split('|')[1:-1]]
    assert cells[1:6] == ['0', '1', '0', '0', '0'] and 'not run here on 1' in cells[-1]
    apart = ts.split('Not run here: ')[1]
    assert 'counted neither as failures nor as helps' in apart
    line = next(t for t in apart.splitlines() if r'E10-k\|Cu K\|3000' in t)
    assert 'too few counts' in line and '| 1 |' in line


def test_the_side_by_side_leaves_out_a_condition_where_a_row_is_not_run(tmp_path):
    """Where a shown row's input cannot be made, the condition is left out of every row's median, and counted."""
    data = _not_run_fixture(tmp_path)
    runs = [('grid_blanks_3', 3, data['grid_blanks_3'])]
    v = TEMPLATE_EXP
    helps = [(dict(engine=v.engine, choice=v.choice, option=v.option, base=v.base, method=v.method),
              dict(verdict=paired.HELPS, recommended=True), None)]
    sb = paired.side_by_side('single_spectrum', 'scores', runs, helps)
    assert [(e, w, m) for e, w, m, _ in sb['entries']] == [('template', 'base', v.base),
                                                          ('template', 'best variant', v.method)]
    assert sb['conditions'] == 1 and sb['not_run'] == 1


# ---- phase 5: the experiment types' own scores -------------------------------------------------------------------

TREND = dict(points='10', n_series='20', failed_points='0', failed_series='0', rate_bias='0.01',
             rate_bias_se='0.01', rate_sd='0.1', n_pull='20', rate_pull_sd='1.0')
DETECT = dict(n='200', failed='0', replicates='20', false_alarm_05='0.05', false_alarm_05_se='0.01', ks_distance='0.05',
              ks_distance_se='0.025', power_empirical_100='0.8', power_empirical_100_se='0.02', z_threshold='1.7',
              n_10='200', failed_10='0', n_30='200', failed_30='0', n_100='200', failed_100='0', n_300='200',
              failed_300='0')
EXAFS = dict(status='ok', per_point='0', scans='10', points='80', failed_points='0', failed_scans='0',
             step_bias='0.01', step_bias_se='0.005', chi_rms='1.0', chi_rms_se='0.05', chi_rms_nf='0.2',
             chi_noise='0.5')


def _typed(kind, **kw):
    """A row of a types file as ``load`` gives it (with its n and failed)."""
    r = dict(dict(trend=TREND, detect=DETECT, exafs=EXAFS)[kind], **{k: str(v) for k, v in kw.items()})
    paired._type_counts(kind, r)
    return r


def _tcmp(kind, a, b, name):
    ra, rb = _typed(kind, **a), _typed(kind, **b)
    return paired.compare(name, dict(ra, run='r', condition='c', method=V.base),
                          dict(rb, run='r', condition='c', method=V.method))


def test_each_type_scores_what_its_type_needs():
    assert paired.scored('time_series') == ('rate_bias', 'rate_precision', 'rate_pull_sd', 'failure_rate')
    assert paired.scored('detection_limit') == ('false_alarm', 'detection_power', 'calibration', 'failure_rate')
    assert paired.scored('exafs') == ('edge_step_bias', 'chi_rms', 'chi_noise', 'failure_rate')
    assert paired.scored('xfntr') == ('worst_point', 'shape_chi2', 'pull_sd', 'failure_rate')
    assert paired.scored('single_spectrum') == ('bias', 'coverage', 'pull_sd', 'failure_rate')    # unchanged
    assert paired.DATA == {'time_series': {'synthetic': 'trend', 'blanks': 'trend'},
                           'single_spectrum': {'synthetic': 'scores', 'blanks': 'scores'},
                           'xfntr': {'synthetic': 'series'},
                           'detection_limit': {'synthetic': 'detect', 'blanks': 'detect'},
                           'exafs': {'synthetic': 'exafs'}}
    for x in ('time_series', 'detection_limit', 'exafs'):
        for s in paired.scored(x):
            assert s in paired.SCORE_WORDS and s in paired.SCORE_UNITS and s in paired.DISTANCE_WORDS, s


def test_the_rate_scores_directions_and_standard_errors():
    # rate bias: |bias|, the file's SE, the 2-sigma rule alone (2 x sqrt(2) x 0.01 = 0.0283)
    v, d, se, _ = paired.score('rate_bias', _typed('trend', rate_bias='-0.04'))
    assert (v, d, se) == (-0.04, 0.04, 0.01)
    assert _tcmp('trend', dict(rate_bias='0.05'), dict(rate_bias='-0.01'), 'rate_bias')['verdict'] == 'helps'
    assert _tcmp('trend', dict(rate_bias='0.01'), dict(rate_bias='0.035'), 'rate_bias')['verdict'] == 'no clear change'
    assert _tcmp('trend', dict(rate_bias='0.01'), dict(rate_bias='0.045'), 'rate_bias')['verdict'] == 'hinders'
    # rate precision: the SD itself, SE SD / sqrt(2 (series fitted - 1)), the failed series left out
    v, d, se, _ = paired.score('rate_precision', _typed('trend', rate_sd='0.1', failed_series='4'))
    assert (v, d) == (0.1, 0.1) and se == pytest.approx(0.1 / (2 * 15) ** 0.5)
    assert _tcmp('trend', {}, dict(rate_sd='0.05'), 'rate_precision')['verdict'] == 'helps'
    assert _tcmp('trend', {}, dict(rate_sd='0.105'), 'rate_precision')['verdict'] == 'no clear change'
    # rate pull SD: |pull SD - 1|, SE from its n_pull series
    v, d, se, _ = paired.score('rate_pull_sd', _typed('trend', rate_pull_sd='0.6', n_pull='11'))
    assert (v, d) == (0.6, pytest.approx(0.4)) and se == pytest.approx(0.6 / (2 * 10) ** 0.5)
    assert _tcmp('trend', dict(rate_pull_sd='2.0'), dict(rate_pull_sd='1.05'), 'rate_pull_sd')['verdict'] == 'helps'
    assert paired.score('rate_pull_sd', _typed('trend', rate_pull_sd='')) is None   # unweighted: no pull
    # the failure rate: every point of every series
    r = _typed('trend', failed_points='50')
    assert (r['n'], r['failed']) == ('200.0', '50.0')
    v, d, se, _ = paired.score('failure_rate', r)
    assert v == 0.25 and se == pytest.approx((0.25 * 0.75 / 200) ** 0.5)
    assert _tcmp('trend', {}, dict(failed_points='50'), 'failure_rate')['verdict'] == 'hinders'


def test_the_detection_scores_directions_and_standard_errors():
    # false alarms: |fraction - 0.05| at the stated 5 %, the file's SE (over the replicates)
    v, d, se, _ = paired.score('false_alarm', _typed('detect', false_alarm_05='0.2'))
    assert (v, se) == (0.2, 0.01) and d == pytest.approx(0.15)
    assert _tcmp('detect', dict(false_alarm_05='0.2'), {}, 'false_alarm')['verdict'] == 'helps'
    assert _tcmp('detect', {}, dict(false_alarm_05='0.0'), 'false_alarm')['verdict'] == 'hinders'    # too few
    assert _tcmp('detect', {}, dict(false_alarm_05='0.06'), 'false_alarm')['verdict'] == 'no clear change'
    # detection power at 100 photons at the empirical threshold: 1 - power, the file's SE
    v, d, se, note = paired.score('detection_power', _typed('detect', power_empirical_100='0.6'))
    assert (v, se) == (0.6, 0.02) and d == pytest.approx(0.4) and '1.7' in note
    assert paired.POWER_PHOTONS == 100 and '100 photons' in paired.SCORE_WORDS['detection_power']
    assert _tcmp('detect', dict(power_empirical_100='0.5'), {}, 'detection_power')['verdict'] == 'helps'
    assert _tcmp('detect', {}, dict(power_empirical_100='0.78'), 'detection_power')['verdict'] == 'no clear change'
    # calibration: the KS distance itself, SE the file's ks_distance_se (xrf_detect's bootstrap over the
    # replicates: the series of 10 bare spectra share their fit, so whole series are resampled)
    v, d, se, _ = paired.score('calibration', _typed('detect', ks_distance='0.3', ks_distance_se='0.03'))
    assert (v, d, se) == (0.3, 0.3, 0.03)
    assert paired.score('calibration', _typed('detect', ks_distance='0.3', ks_distance_se=''))[2] is None
    assert not hasattr(paired, 'KS_SE')                  # no 0.5 / sqrt(replicates) bound any more
    # 0.30 -> 0.05 with SEs 0.025: a change of 0.25 against 2 x sqrt(2) x 0.025 = 0.071, clear (with the old bound
    # 0.5 / sqrt(20) = 0.11 it was not: 0.32)
    assert _tcmp('detect', dict(ks_distance='0.3'), {}, 'calibration')['verdict'] == 'helps'
    assert _tcmp('detect', dict(ks_distance='0.1'), {}, 'calibration')['verdict'] == 'no clear change'
    assert _tcmp('detect', dict(ks_distance='0.3', ks_distance_se='0.2'), {}, 'calibration')['verdict'] == \
        'no clear change'                                # the file's SE is what decides
    # the failure rate: the spectra with a line only (a refusal on a bare blank is right); the bare counts apart
    r = _typed('detect', failed='200', failed_10='200')
    assert (r['n'], r['failed'], r['n_bare'], r['failed_bare']) == ('800.0', '200.0', '200', '200')
    assert paired.score('failure_rate', r)[0] == pytest.approx(0.25)
    assert paired.score('failure_rate', _typed('detect', failed='200'))[0] == 0      # refusing every blank: no failure
    assert _tcmp('detect', {}, dict(failed_10='200', failed_30='200'), 'failure_rate')['verdict'] == 'hinders'
    # a method that refuses at least 95 % of the blanks: its threshold -inf, said in words
    note = paired.score('detection_power', _typed('detect', z_threshold='-inf'))[3]
    assert note == 'no threshold: it refuses ≥ 95 % of blanks, so any number it gives counts as a detection'


def test_the_exafs_scores_directions_and_standard_errors():
    v, d, se, _ = paired.score('edge_step_bias', _typed('exafs', step_bias='-0.03'))
    assert (v, d, se) == (-0.03, 0.03, 0.005)
    assert _tcmp('exafs', dict(step_bias='0.05'), {}, 'edge_step_bias')['verdict'] == 'helps'
    assert _tcmp('exafs', {}, dict(step_bias='-0.015'), 'edge_step_bias')['verdict'] == 'no clear change'
    v, d, se, note = paired.score('chi_rms', _typed('exafs'))
    assert (v, d, se) == (1.0, 1.0, 0.05) and 'noise-free 0.2' in note
    assert _tcmp('exafs', {}, dict(chi_rms='1.5'), 'chi_rms')['verdict'] == 'hinders'
    assert _tcmp('exafs', {}, dict(chi_rms='1.08'), 'chi_rms')['verdict'] == 'no clear change'   # < 10 %
    v, d, se, _ = paired.score('chi_noise', _typed('exafs', failed_scans='1'))
    assert (v, d) == (0.5, 0.5) and se == pytest.approx(0.5 / (2 * 8) ** 0.5)
    assert _tcmp('exafs', {}, dict(chi_noise='0.2'), 'chi_noise')['verdict'] == 'helps'
    r = _typed('exafs', failed_points='80')
    assert (r['n'], r['failed']) == ('800.0', '80.0') and paired.score('failure_rate', r)[0] == 0.1


def test_xfntr_pulls_per_point_are_judged_from_the_types_runs_series_robust(tmp_path):
    """The grid's curves get their pulls per point from the types run of the same part (its
    xfntr/series_robust.csv, the same curves fitted again with --robust); a grid run's own series_robust.csv is not
    read; without the types run's file the pull SD is not judged, and the page says so."""
    syn, _ = _fixture(tmp_path)
    v = V
    pulls = [dict(series='xfntr_smooth', method=m, reps=10, n_pull=30, pull_mean=0, pull_sd=p, median_pull=0,
                  robust_pull_sd=p) for m, p in ((v.base, 2.0), (v.method, 1.1))]
    _write(syn / 'series_robust.csv', pulls)                   # the grid run's own: not read
    types = tmp_path / 'types_synthetic'
    (types / 'xfntr').mkdir(parents=True)
    d = paired.load(syn, 'grid_synthetic')
    assert all('pull_sd' not in r and 'robust_file' not in r for r in d['series_scores.csv'])
    data = paired.with_pulls({'grid_synthetic': d, 'types_synthetic': paired.load(types, 'types_synthetic')})
    assert 'pulls_from' not in data['grid_synthetic']
    text = paired.page(data)
    x = text.split('## XFNTR')[1].split('\n## ')[0]
    assert paired.NO_PULLS in x and 'Not judged yet: the pull SD per point' in x
    assert 'Judged here: the worst point of the curve, the chi-squared of its shape, the failure rate.' in x
    _write(types / 'xfntr' / 'series_robust.csv', pulls)
    t = paired.load(types, 'types_synthetic')
    assert t[paired.PULLS] is not None and paired.PULLS == 'xfntr/series_robust.csv'
    data = paired.with_pulls({'grid_synthetic': d, 'types_synthetic': t})
    assert data['grid_synthetic']['pulls_from'] == 'types_synthetic'
    assert all('pull_sd' not in r for r in d['series_scores.csv'])          # the loaded rows are not changed
    rows = {r['method']: r for r in data['grid_synthetic']['series_scores.csv']}
    assert rows[v.base]['pull_sd'] == '2.0' and rows[v.base]['robust_file'] == '1'
    s = paired.score('pull_sd', rows[v.base])
    assert s[:2] == (2.0, 1.0) and s[2] == pytest.approx(2.0 / (2 * 29) ** 0.5)       # from its 30 pulls
    p = paired.pairs(data['grid_synthetic']['series_scores.csv'], variants=[v])[0]
    by = {x['score']: x['verdict'] for x in paired.judge('xfntr', p)['scores']}
    assert by['pull_sd'] == 'helps'
    x = paired.page(data).split('## XFNTR')[1].split('\n## ')[0]
    assert paired.NO_PULLS not in x and 'the pull SD' in x.split('Judged here: ')[1].split('\n')[0]
    assert 'judged from the pulls of the experiment types\' run of the same part' in x


EXAFS_NOT_RUN = ("not run here: needs a no-line blank for each point of the scan, which xrf_template_source does not "
                 "make for a condition outside the shootout's designs")
T_BASE, T_EXP = TEMPLATE_EXP.base, TEMPLATE_EXP.method


def _types_fixture(tmp_path):
    """A synthetic and a blanks types run of part 3 (the template fit), each tool in its own sub-folder, as the
    stage 'types' writes them: two trend conditions, a detection condition on each bench (on the blanks one at a
    background where the ten times longer blank cannot be made) and the EXAFS scans with the template not run."""
    syn, bl = tmp_path / 'types_synthetic_3', tmp_path / 'types_blanks_3'
    for d in (syn / 'trend', syn / 'detect', syn / 'exafs', bl / 'trend', bl / 'detect'):
        d.mkdir(parents=True)

    def trend(cond, bench, m, **kw):
        return dict(dict(condition=cond, bench=bench, method=m, tau=10, rate_true=0.1, **TREND), **kw)
    _write(syn / 'trend' / 'trend_scores.csv', [
        trend('smooth|tau1x', 'synthetic', T_BASE, rate_bias=0.08), trend('smooth|tau1x', 'synthetic', T_EXP),
        trend('hard|tau1x', 'synthetic', T_BASE), trend('hard|tau1x', 'synthetic', T_EXP, rate_pull_sd=2.0)])
    _write(syn / 'trend' / 'conditions.csv', [dict(condition='smooth|tau1x', bench='synthetic', describe='x'),
                                              dict(condition='hard|tau1x', bench='synthetic', describe='x')])
    _write(syn / 'detect' / 'detect_scores.csv', [
        dict(dict(condition='hard', bench='synthetic', base='hard', target='Zn K', method=m, **DETECT), **kw)
        for m, kw in ((T_BASE, dict(false_alarm_05=0.3)), (T_EXP, {}))])
    exafs = [dict(condition='cu_300', target='Cu K', n0=300, method=m, **EXAFS)
             for m in ('p1p3', 'pymca:tails=0/bg=s30')]
    exafs[1]['per_point'] = '1'
    exafs += [dict({k: '' for k in exafs[0]}, condition='cu_300', target='Cu K', n0=300, method=m, status=EXAFS_NOT_RUN,
                   per_point=0) for m in (T_BASE, T_EXP)]
    _write(syn / 'exafs' / 'exafs_scores.csv', exafs)
    _write(bl / 'trend' / 'trend_scores.csv', [trend('E10-k|Zn K|1000|3|tau1x', 'blanks', m) for m in (T_BASE, T_EXP)])
    _write(bl / 'detect' / 'detect_scores.csv', [
        dict(dict(condition='E10-k|Cu K|3000', bench='blanks', base='E10-k', target='Cu K', method=m, **DETECT), **kw)
        for m, kw in ((T_BASE, {}), (T_EXP, dict(failed=200, **{'failed_%d' % n: 200 for n in (10, 30, 100, 300)})))])
    _write(bl / 'detect' / 'conditions.csv', [dict(condition='E10-k|Cu K|3000', bench='blanks', base='E10-k',
                                                   target='Cu K', background=3000)])
    return {'types_synthetic_3': paired.load(syn, 'types_synthetic_3'),
            'types_blanks_3': paired.load(bl, 'types_blanks_3')}


def test_a_types_row_whose_status_is_not_ok_is_not_run_here_with_its_reason(tmp_path):
    data = _types_fixture(tmp_path)
    rows = {r['method']: r for r in data['types_synthetic_3']['exafs_scores.csv']}
    why = paired.row_not_run('synthetic', T_BASE, rows[T_BASE])
    assert why.startswith('needs a no-line blank') and not why.startswith('not run here')
    assert paired.row_not_run('synthetic', 'p1p3', rows['p1p3']) is None
    assert 'n' not in rows[T_BASE] and rows['p1p3']['n'] == '800.0'       # no counts where it did not run
    assert paired.row_not_run('synthetic', 'x', dict(condition='c', status='skipped')) == 'skipped'
    runs = [('types_synthetic_3', 3, data['types_synthetic_3'])]
    got = paired._judged('exafs', 'exafs', runs)
    assert [(p['method'], j['verdict']) for p, j, _ in got] == [(T_EXP, paired.NOT_RUN_HERE)]
    assert got[0][1]['reason'].startswith('needs a no-line blank')
    # the side-by-side leaves the never-run template out and keeps the others' conditions
    sb = paired.side_by_side('exafs', 'exafs', runs, got)
    assert [m for _, _, m, _ in sb['entries']] == ['p1p3', 'pymca:tails=0/bg=s30']
    assert sb['conditions'] == 1 and sb['never_run'] == sorted([T_BASE, T_EXP])
    # on the real blanks the detection limit's ten times longer blank where it cannot be made (3000 counts)
    det = paired._judged('detection_limit', 'detect', [('types_blanks_3', 3, data['types_blanks_3'])])
    assert [(p['condition'], j['verdict']) for p, j, _ in det] == [('E10-k|Cu K|3000', paired.NOT_RUN_HERE)]
    assert 'too few counts' in det[0][0]['not_run']


def test_the_page_renders_the_types_from_fixtures(tmp_path):
    data = _types_fixture(tmp_path)
    text = paired.page(data)
    assert text == paired.page(data)
    main = text.split('## Appendix')[0]
    for word in ('None', 'fitbench.', 'xrf_tune'):
        assert word not in main, word
    for word in ('C:\\', '/Users/', 'python.exe', '.venvs'):
        assert word not in text, word
    assert 'Synthetic spectra, the experiment types\' series, with the methods of the third grid run: scored ' \
           'below.' in main
    assert 'Real blanks with a synthetic line, the experiment types\' series, with the methods of the first grid ' \
           'run: not run yet.' in main
    burn = main.split('## Burn test')[1].split('\n## ')[0]
    row = next(t for t in burn.split('### Synthetic')[1].split('###')[0].splitlines()
               if t.startswith('| Template fit, a setting that is not a choice: a ten'))
    # smooth: the rate bias falls (helps); hard: the rate pull SD moves away from 1 (hinders)
    assert [c.strip() for c in row.split('|')[2:7]] == ['1', '1', '0', '0', '0']
    assert 'a number of series conditions' in burn and 'level columns are empty' in burn
    det = main.split('## Detection limit')[1].split('\n## ')[0]
    syn_det = det.split('### Synthetic')[1].split('###')[0]
    row = next(t for t in syn_det.splitlines() if t.startswith('| Template fit, a setting that is not a choice: a ten'))
    assert [c.strip() for c in row.split('|')[2:7]] == ['1', '0', '0', '0', '0']      # fewer false alarms
    bl_det = det.split('### Real blanks')[1]
    assert 'not run here on 1' in bl_det and 'too few counts' in bl_det.split('Not run here: ')[1]
    exafs = main.split('## EXAFS')[1].split('\n## ')[0]
    assert 'fit each point of the scan alone' in exafs and 'per_point' in exafs
    assert 'not run here on 1' in exafs and 'needs a no-line blank' in exafs.split('Not run here: ')[1]
    # the side-by-side tables give the types' scores, the photon level of the power stated
    side = main.split('## All engines side by side')[1].split('## Not runnable')[0]
    ex = side.split('### EXAFS in fluorescence, synthetic spectra')[1].split('###')[0]
    assert '|edge-step bias|' in ex and 'χ(k) RMS' in ex and 'not in the table: `template:' in ex
    dl = side.split('### Detection limit, synthetic spectra')[1].split('###')[0]
    assert '1 − detection power' in dl and '|false alarms − 0.05|' in dl and 'KS distance' in dl
    assert 'detection power at 100 photons' in main and '0.5 / √n' not in main
    assert 'bootstrap of 200 resamples of whole series' in main
    app = text.split('## Appendix')[1]
    t3 = next(t for t in app.splitlines() if t.startswith('- `types_synthetic_3`'))
    assert '--stage types' in t3 and '--exafs-replicates 20' in t3 and 'the fitting environment' in t3
    assert '--series-replicates 10' in t3
    t4 = next(t for t in app.splitlines() if t.startswith('- `types_blanks_4`'))
    assert "Sherpa's environment (xrf-sherpa)" in t4 and '--exafs-replicates' not in t4


NO_STEP = ("step_bias, step_bias_se, step_sd: every scan's pre-edge taken as 0 (no numbers below the edge), so no "
           "step to score")


def test_a_row_not_scored_here_is_left_out_of_its_side_by_side_column_only(tmp_path):
    """Plain PyXRF gives no edge step (no numbers below the edge, marked "not scored here"): it is left out of the
    edge-step column, which keeps the other rows' conditions, and is counted in the header and named under the
    table; a missing step not so marked (XeRay on cu_300) still drops that condition for every row."""
    syn = tmp_path / 'types_synthetic'
    (syn / 'exafs').mkdir(parents=True)
    ex = []
    for cond, steps in (('cu_300', ('0.01', '0.03', '')), ('cu_1000', ('0.02', '0.01', '0.05')),
                        ('zn_300', ('0.04', '0.02', '0.03'))):
        # PyMca's tails, level with its base (so no best variant), to give the page a pair to judge
        for m, step in zip(('p1p3', V.base, 'xeray:win=2/wt=0', V.method), steps + (steps[1],)):
            ex.append(dict(EXAFS, condition=cond, target='Cu K', n0=300, method=m, step_bias=step, not_scored=''))
        ex.append(dict(EXAFS, condition=cond, target='Cu K', n0=300, method='pyxrf:bgw=0.5/wt=data', step_bias='',
                       step_bias_se='', not_scored=NO_STEP, chi_rms='0.5'))
    _write(syn / 'exafs' / 'exafs_scores.csv', ex)
    data = {'types_synthetic': paired.load(syn, 'types_synthetic')}
    runs = [('types_synthetic', 1, data['types_synthetic'])]
    sb = paired.side_by_side('exafs', 'exafs', runs, paired._judged('exafs', 'exafs', runs))
    ms = [m for _, _, m, _ in sb['entries']]
    assert ms == ['p1p3', 'xeray:win=2/wt=0', 'pymca:tails=0/bg=s30', 'pyxrf:bgw=0.5/wt=data']
    by = {n: (k, c) for n, k, c in sb['scores']}
    # the edge step: over cu_1000 and zn_300 (cu_300 lost to XeRay's unmarked blank), PyXRF out of the column
    k, cells = by['edge_step_bias']
    assert k == 2
    assert cells[0] == (0.03, 0) and cells[1] == (0.04, 0) and cells[2] == (0.015, 2) and cells[3] == (None, 0)
    assert sb['not_scored'] == {'edge_step_bias': {3: "every scan's pre-edge taken as 0 (no numbers below the "
                                                      "edge), so no step to score"}}
    # the χ(k) RMS: every row on all three conditions, PyXRF the best on each
    k, cells = by['chi_rms']
    assert k == 3 and cells[3] == (0.5, 3) and cells[0] == (1.0, 0)
    side = paired.page(data).split('## All engines side by side')[1].split('## Not runnable')[0]
    table = side.split('### EXAFS in fluorescence, synthetic spectra')[1].split('###')[0]
    lines = [t for t in table.splitlines() if t.startswith('|')]
    assert '|edge-step bias| (fraction of the true step; 2 scan conditions, 1 row not scored here)' in lines[0]
    assert 'χ(k) RMS (k² χ, Å⁻²; 3 scan conditions)' in lines[0]
    pyxrf = next(t for t in lines if t.startswith('| PyXRF | base'))
    assert [c.strip() for c in pyxrf.split('|')[3:5]] == ['not scored here: no numbers below the edge', '0.5 (3)']
    assert ('Left out of the |edge-step bias| column, not scored here (a missing input, not a failure): PyXRF, '
            "base (every scan's pre-edge taken as 0 (no numbers below the edge), so no step to score).") in table
    assert 'Left out of the χ(k) RMS' not in table


def test_the_command_reads_any_run_by_its_id(tmp_path):
    from fitbench.__main__ import main
    _types_fixture(tmp_path)
    out = tmp_path / 'page.md'
    assert main(['equal-terms', '--run', 'types_synthetic_3=%s' % (tmp_path / 'types_synthetic_3'),
                 '--out', str(out)]) == 0
    assert 'the methods of the third grid run: scored below' in out.read_text(encoding='utf-8')
    with pytest.raises(SystemExit):
        main(['equal-terms', '--run', 'nonesuch=%s' % tmp_path, '--out', str(out)])


def test_the_types_runs_run_each_parts_methods_by_the_stage_types():
    from fitbench.runs import GRID_RUNS
    runs = {r.id: r for r in GRID_RUNS}
    for bench in grid.BENCHES:
        for part in grid.PARTS:
            r = runs[grid.types_folder(bench, part)]
            g = runs[grid.folder(bench, part)]
            assert r.args == grid.types_args(bench, part) and r.methods == g.methods == tuple(grid.methods(bench, part))
            assert r.env == g.env and r.seed == g.seed and r.sources == g.sources
            assert r.folder == 'docs/studies/fitbench/equal_terms/' + grid.types_folder(bench, part)
            cmd = grid.types_command(bench, 'OUT', part)
            assert cmd[:3] == ['tests/tools/xrf_tune.py', '--out', 'OUT']
            assert cmd[cmd.index('--stage') + 1] == 'types' and cmd[cmd.index('--bench') + 1] == bench
            assert cmd[cmd.index('--types-name') + 1] == grid.types_folder(bench, part)
            assert cmd[cmd.index('--trend-replicates') + 1] == '20' and cmd[cmd.index('--trend-points') + 1] == '10'
            assert cmd[cmd.index('--detect-replicates') + 1] == '20'
            assert cmd[cmd.index('--methods') + 1] == ','.join(grid.methods(bench, part))
            if bench == 'synthetic':
                assert cmd[cmd.index('--exafs-replicates') + 1] == '20'
                assert cmd[cmd.index('--series-replicates') + 1] == '10'
                # xfntr: the pulls per point only (the grid run's curves give the other scores)
                assert set(r.experiments) == {'time_series', 'detection_limit', 'exafs', 'xfntr'}
                assert 'for XFNTR this run supplies the pulls only' in r.note
            else:
                assert '--exafs-replicates' not in cmd and 'exafs' not in r.experiments
                assert 'xfntr' not in r.experiments
                assert '--series-replicates' not in cmd
            assert '--robust' not in cmd
    # the curves' repeats are the synthetic grid's own argument, not a copy of it
    syn = grid.BENCH_ARGS['synthetic']
    assert grid.TYPES_XFNTR_ARGS == ('--series-replicates', syn[syn.index('--series-replicates') + 1])
    assert grid.types_tools('synthetic') == ['trend', 'detect', 'exafs', 'xfntr'] and grid.types_tools(
        'blanks') == ['trend', 'detect']
    assert runs['types_synthetic_4'].env == runs['types_blanks_4'].env == 'xrf-sherpa'
    assert [r.id for r, _ in paired.types_runs('blanks')] == ['types_blanks'] + [
        'types_blanks_%d' % p for p in (2, 3, 4)]
    assert all(not paired._is_types(r) for r, _ in paired.grid_runs('synthetic'))


def test_the_stage_types_runs_each_tool_with_the_parts_methods(tmp_path, monkeypatch):
    """xrf_tune.py's stage 'types' as grid.types_command gives it: each tool with the part's methods, its replicates
    and its own sub-folder; the trend and the detection limit on the held-out blanks; EXAFS on the synthetic bench
    only. The tools themselves are not run here (their own tests do)."""
    import os
    import sys
    tools = str(paired.ROOT / 'tests' / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import xrf_blanks as xb
    import xrf_detect
    import xrf_exafs
    import xrf_shootout as xs
    import xrf_trend
    import xrf_tune as xt
    for v in ('XRF_SHOOTOUT_SEED', 'XRF_BLANKS_SEED'):
        monkeypatch.setenv(v, '1')
    monkeypatch.setattr(xs, 'SEED', xs.SEED)
    monkeypatch.setattr(xb, 'SEED', xb.SEED)
    calls = []
    for name, mod in (('trend', xrf_trend), ('detect', xrf_detect), ('exafs', xrf_exafs), ('xfntr', xs)):
        monkeypatch.setattr(mod, 'main', lambda argv, name=name: calls.append((name, argv)))
    for bench in grid.BENCHES:
        calls.clear()
        xt.main(['--out', str(tmp_path), '--jobs', '2'] + list(grid.types_args(bench, 3)))
        assert [c[0] for c in calls] == grid.types_tools(bench)
        ms = ','.join(grid.methods(bench, 3))
        for name, argv in calls:
            assert argv[argv.index('--out') + 1] == os.path.join(str(tmp_path), grid.types_folder(bench, 3), name)
            assert argv[argv.index('--methods') + 1] == ms and argv[argv.index('--jobs') + 1] == '2'
            assert '--conditions' not in argv                         # no slice: every tool's whole design
            if name == 'xfntr':                 # the curves again: the series design alone, robust, 10 repeats
                assert argv[argv.index('--design') + 1] == 'series' and '--robust' in argv
                assert argv[argv.index('--series-replicates') + 1] == '10'
                continue
            reps = argv[argv.index('--replicates') + 1]
            assert reps == {'trend': '20', 'detect': '20', 'exafs': '20'}[name]
            if name != 'exafs':
                assert argv[argv.index('--bench') + 1] == bench
            if bench == 'blanks':
                assert argv[argv.index('--blanks') + 1] == ','.join(xt.HELD_OUT)
            else:
                assert '--blanks' not in argv
        trend = dict(calls)['trend']
        assert trend[trend.index('--points') + 1] == '10'
        assert os.environ['XRF_SHOOTOUT_SEED'] == os.environ['XRF_BLANKS_SEED'] == str(xs.COMMITTED_SEED)
    # a slice of the synthetic bench reaches each tool as the names it knows; a tool that knows none is not run
    calls.clear()
    xt.main(['--out', str(tmp_path), '--jobs', '2', '--conditions', 'smooth|tau3x,hard,cu_300,xfntr_smooth']
            + list(grid.types_args('synthetic', 3)))
    got = {name: argv[argv.index('--conditions') + 1] for name, argv in calls}
    assert got == {'trend': 'smooth|tau3x,hard', 'detect': 'hard', 'exafs': 'cu_300', 'xfntr': 'xfntr_smooth'}
    calls.clear()
    xt.main(['--out', str(tmp_path), '--jobs', '2', '--conditions', 'zn_1000'] + list(grid.types_args('synthetic', 3)))
    assert [(name, argv[argv.index('--conditions') + 1]) for name, argv in calls] == [('exafs', 'zn_1000')]
    # on the blanks the slice is a list of blank ids, passed to the trend and the detection limit
    calls.clear()
    xt.main(['--out', str(tmp_path), '--jobs', '2', '--blanks', 'E10-f'] + list(grid.types_args('blanks', 3)))
    assert [(name, argv[argv.index('--blanks') + 1]) for name, argv in calls] == [('trend', 'E10-f'),
                                                                                ('detect', 'E10-f')]
    with pytest.raises(SystemExit):
        xt.main(['--out', str(tmp_path), '--stage', 'types'])                  # needs --methods


def test_a_slice_of_a_types_run_runs_only_its_conditions(tmp_path):
    """The runner's command for a slice of a types run carries the slice (the tool takes it), and the trend tool
    given it runs those conditions only (two series of one cheap method)."""
    import csv
    import sys
    from fitbench import runner
    from fitbench.runs import GRID_RUNS
    run = next(r for r in GRID_RUNS if r.id == 'types_synthetic')
    assert runner.can_slice(run) == (True, False)
    cmd = runner.command(run, tmp_path, conditions=['smooth|tau1x'])
    assert cmd[cmd.index('--conditions') + 1] == 'smooth|tau1x' and '--stage' in cmd
    blanks = next(r for r in GRID_RUNS if r.id == 'types_blanks')
    cmd = runner.command(blanks, tmp_path, conditions=['E10-f'])
    assert cmd[cmd.index('--blanks') + 1] == 'E10-f'
    tools = str(paired.ROOT / 'tests' / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import xrf_tune as xt
    assert xt.types_slice('smooth|tau1x')['detect'] == []                  # the detection limit is not run
    import xrf_trend
    out = tmp_path / 'trend'
    xrf_trend.main(['--out', str(out), '--methods', 'window', '--replicates', '2', '--jobs', '1',
                    '--conditions', ','.join(xt.types_slice('smooth|tau1x')['trend'])])
    with open(out / 'trend_scores.csv', encoding='utf-8', newline='') as f:
        assert [r['condition'] for r in csv.DictReader(f)] == ['smooth|tau1x']
    for name in ('trend/trend_scores.csv', 'detect/detect_scores.csv', 'exafs/exafs_scores.csv',
                 'xfntr/series_robust.csv'):
        assert name in runner.SCORE_FILES and name in runner.FILE_LABELS
    assert runner.KEYS['xfntr/series_robust.csv'] == ('series', 'method')
    assert runner.KEYS['trend/trend_scores.csv'] == runner.KEYS['detect/detect_scores.csv'] == ('condition',
                                                                                                'method')


def test_the_grid_and_types_runs_are_not_reachable_from_check():
    """What runner's docstring says: check and check-quick take fitbench.runs.RUNS only, and no grid or types run
    is among them, so `python -m fitbench check types_synthetic` refuses it (the types runs are made by
    grid.types_command, by hand)."""
    from fitbench import __main__ as cli, runner
    ids = {r.id for r in RUNS}
    assert not ids & {r.id for r in GRID_RUNS}
    assert {grid.types_folder(b, p) for b in grid.BENCHES for p in grid.PARTS} <= {r.id for r in GRID_RUNS}
    with pytest.raises(SystemExit, match="no run 'types_synthetic'"):
        cli._run('types_synthetic')
    assert 'not checked here' in runner.__doc__.replace('\n', ' ').lower() or \
        'neither ``check`` nor' in runner.__doc__.replace('\n', ' ')
    assert 'grid.types_command' in runner.__doc__.replace('\n', ' ')


def _fitting_env():
    for lib in ('PyMca5', 'skbeam', 'larch'):
        try:
            __import__(lib)
        except Exception:
            return False
    return True


@pytest.mark.skipif(not _fitting_env(), reason='needs the fitting environment (PyMca5, scikit-beam, larch), where '
                                               'the committed grid ran')
def test_the_types_xfntr_rerun_equals_the_committed_grid_rows(tmp_path):
    """The types stage's XFNTR rerun (the curves again, the series design with --robust, the grid's repeats) of
    one curve and one cheap method, as grid.types_args gives it, writes the committed grid run's row of that curve
    and method: the same draws, the same fit (about 15 s)."""
    import os
    import sys
    tools = str(paired.ROOT / 'tests' / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import xrf_tune as xt
    args = list(grid.types_args('synthetic', 1))
    args[args.index('--methods') + 1] = 'p1p3'
    assert xt.types_slice('xfntr_smooth') == dict(trend=[], detect=[], exafs=[], xfntr=['xfntr_smooth'])
    cwd = os.getcwd()
    try:
        os.chdir(paired.ROOT)
        xt.main(['--out', str(tmp_path), '--jobs', '2', '--conditions', 'xfntr_smooth'] + args)
    finally:
        os.chdir(cwd)

    def rows(path):
        with open(path, encoding='utf-8', newline='') as f:
            return {(r['series'], r['method']): r for r in csv.DictReader(f)}
    new = rows(tmp_path / grid.types_folder('synthetic', 1) / 'xfntr' / 'series_scores.csv')
    old = rows(paired.ROOT / 'docs' / 'studies' / 'fitbench' / 'equal_terms' / grid.folder('synthetic', 1)
               / 'series_scores.csv')
    key = ('xfntr_smooth', 'p1p3')
    assert list(new) == [key] and new[key] == old[key]


def test_the_trend_and_detection_limit_conditions_have_their_bases_levels():
    """Backlog (phase 6 held-out runs, item 2): a trend's and a detection limit's condition takes its base
    condition's levels (the bench's first grid run's conditions.csv row), the signal the trend's mean photons over
    its points or the detection power's line (fitbench.levels.type_levels)."""
    from fitbench import levels as L
    assert L.DETECT_PHOTONS == paired.POWER_PHOTONS
    rows = {r['condition']: r for r in paired.default_data()['types_synthetic']['conditions.csv']}
    g = {r['condition']: r for r in paired.default_data()['grid_synthetic']['conditions.csv']}
    lv = L.type_levels('trend', 'hard|tau3x', rows['hard|tau3x'])
    assert dict(lv, signal=None) == dict(L.levels(None, g['hard']), signal=None)
    assert L.trend_photons(rows['hard|tau3x']) == pytest.approx(1000 * sum(
        math.exp(-t / 30) for t in range(10)) / 10)
    assert lv['signal'] == 'mid' and lv['detector'] == 'tailed'
    # counts_300 draws counts_1000's spectrum (xrf_trend.SYNTHETIC)
    assert L.base_of('trend', 'counts_300|tau1x') == 'counts_1000'
    assert L.type_levels('trend', 'counts_300|tau1x', rows['counts_300|tau1x'])['calibration'] == 'exact'
    assert L.type_levels('detect', 'hard')['detector'] == 'tailed'
    # the real blanks: the trend's base is the grid's condition; the detection limit's any of its ratios
    assert L.base_of('trend', 'E6.1-d|Cr K|1000|3|tau1x') == 'E6.1-d|Cr K|1000|3'
    b = L.type_levels('detect', 'E6.1-d|Cr K|3000')
    assert b['scatter_proximity'] == 'near' and b['signal'] == 'mid' and b['series'] == 'stable'
    assert L.type_levels('trend', 'E6.1-d|Cr K|1000|3|tau1x', None)['signal'] == L.UNKNOWN   # no row: no photons
    assert all(v == L.UNKNOWN for v in L.type_levels('exafs', 'cu_300').values())
    assert all(v == L.UNKNOWN for v in L.type_levels('trend', 'nosuch|tau1x', {}).values())
    # the rule table's time series and detection limit now have cells of their own beside the overall one
    t = rules.read()
    for x in ('time_series', 'detection_limit'):
        own = [c for c in t.types[x]['cells'][1:] if c['own']]
        assert own and any(v != L.UNKNOWN for v in own[0]['levels'].values()), x
