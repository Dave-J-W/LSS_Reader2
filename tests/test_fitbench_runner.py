"""The runner: the command that remakes a run, the comparison with the committed numbers, and the quick check's
slices (fitbench phase 2, task 5). No fitting library is needed: nothing here runs a tool."""
import csv
import os
import shutil
import sys

from fitbench import ROOT, runner
from fitbench.runs import RUNS

RUN = {r.id: r for r in RUNS}


def _copy_scores(run, dest):
    """Copy a committed folder's score files into ``dest``."""
    dest.mkdir(parents=True, exist_ok=True)
    for name in runner.SCORE_FILES:
        p = ROOT / run.folder / name
        if p.exists():
            shutil.copyfile(p, dest / name)
    return dest


def _is_absolute(word):
    return os.path.isabs(word) or (len(word) > 1 and word[1] == ':') or word.startswith('/')


def test_command_replaces_the_conditions_and_holds_no_absolute_path(tmp_path):
    run = RUN['shootout_run']
    cmd = runner.command(run, ROOT / '.fitbench_cache' / 'x', conditions=['counts_100'])
    assert cmd[0] == (os.environ.get('FITBENCH_PYTHON') or sys.executable)
    assert cmd[1] == run.tool
    assert cmd.count('--conditions') == 1
    i = cmd.index('--conditions')
    assert cmd[i + 1] == 'counts_100'
    assert '--out' in cmd
    assert cmd[cmd.index('--out') + 1] == '.fitbench_cache/x'
    assert not any(_is_absolute(w) for w in cmd[1:]), cmd
    # the rest of the run's arguments are kept
    assert cmd[cmd.index('--replicates') + 1] == '100'
    assert cmd[cmd.index('--methods') + 1] == ','.join(run.methods)


def test_command_replaces_the_methods_and_adds_jobs():
    run = RUN['shootout_run']
    cmd = runner.command(run, '.fitbench_cache/y', methods=['window', 'p1'], jobs=2)
    assert cmd.count('--methods') == 1
    assert cmd[cmd.index('--methods') + 1] == 'window,p1'
    assert cmd[cmd.index('--jobs') + 1] == '2'
    # the run's own condition list stays, once
    assert cmd.count('--conditions') == 1


def test_command_of_a_blanks_run_slices_by_blank():
    run = RUN['blanks_run']
    cmd = runner.command(run, '.fitbench_cache/z', conditions=['E10-k'])
    assert cmd[cmd.index('--blanks') + 1] == 'E10-k'
    assert '--conditions' not in cmd


def test_compare_on_a_copy_is_all_equal(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    res = runner.compare(run, new)
    assert res['rows'] > 0
    assert res['differ'] == [] and res['missing'] == [] and res['last_digit'] == []
    assert res['equal'] == res['fields'] > 0


def test_compare_on_a_slice_counts_only_the_slice(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    res = runner.compare(run, new, conditions=['counts_100'], methods=['window', 'p1'])
    assert res['rows'] == 2
    assert res['differ'] == [] and res['missing'] == []


def _change(path, condition, method, field, value):
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    names = list(rows[0])
    old = None
    for r in rows:
        if r['condition'] == condition and r['method'] == method:
            old, r[field] = r[field], value
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=names, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    return old


def test_compare_reports_exactly_the_changed_field(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    old = _change(new / 'scores.csv', 'counts_100', 'p1', 'bias', '12345')
    res = runner.compare(run, new)
    assert res['differ'] == [dict(condition='counts_100', method='p1', file='scores.csv', field='bias',
                                  committed=old, new='12345')]
    assert res['missing'] == [] and res['last_digit'] == []
    assert res['equal'] == res['fields'] - 1


def test_compare_ignores_timing_and_reports_a_last_digit_apart(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    _change(new / 'scores.csv', 'clean', 'window', 'sec_per_spectrum', '99')
    # the committed pull_sd of clean/window is 0.985404: one unit in the sixth digit
    _change(new / 'scores.csv', 'clean', 'window', 'pull_sd', '0.985405')
    res = runner.compare(run, new)
    assert res['differ'] == []
    assert [(d['condition'], d['method'], d['field']) for d in res['last_digit']] == [('clean', 'window', 'pull_sd')]


def test_last_digit_rule():
    assert runner.last_digit_apart('0.985404', '0.985405')
    assert runner.last_digit_apart('1.01089', '1.0109')        # %g drops the trailing zero
    assert runner.last_digit_apart('9.34973e-05', '9.34972e-05')
    assert not runner.last_digit_apart('0.985404', '0.985406')
    assert not runner.last_digit_apart('0.985404', '0.985404')
    assert not runner.last_digit_apart('', '1')
    assert not runner.last_digit_apart('nan', 'nan')


def test_compare_reports_a_missing_row(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    p = new / 'scores.csv'
    with open(p, encoding='utf-8', newline='') as f:
        lines = f.readlines()
    with open(p, 'w', encoding='utf-8', newline='') as f:
        f.writelines(l for l in lines if not l.startswith('clean,core,window,'))
    res = runner.compare(run, new)
    assert res['missing'] == [dict(file='scores.csv', condition='clean', method='window', side='committed only')]
    assert res['differ'] == []


def test_quick_slice_is_deterministic():
    first = [runner.quick_slice(r) for r in RUNS]
    again = [runner.quick_slice(r) for r in RUNS]
    assert first == again
    assert runner.quick_slice(RUN['shootout_run']) == (['clean', 'smooth'], ['window', 'p1', 'xeray'])
    assert runner.quick_slice(RUN['shootout_pymca_run'])[1] == ['pymca_snip60']
    assert runner.quick_slice(RUN['blanks_run']) == (['E10-k', 'E10-f'], ['window', 'p1', 'xeray'])
    for r in RUNS:
        conds, methods = runner.quick_slice(r)
        assert conds is None or 1 <= len(conds) <= 2
        assert methods is None or 1 <= len(methods) <= 3


def test_cache_folder_depends_on_the_command_not_the_jobs():
    run = RUN['shootout_run']
    a = runner.cache_folder(run, conditions=['counts_100'], methods=['window'])
    b = runner.cache_folder(run, conditions=['counts_100'], methods=['window'])
    c = runner.cache_folder(run, conditions=['counts_200'], methods=['window'])
    assert a == b != c
    assert a.parent == ROOT / '.fitbench_cache' / 'shootout_run'


def test_reproduction_page_is_deterministic_and_has_no_path():
    results = [dict(run='shootout_run', slice='conditions clean, smooth; methods window, p1', rows=4, fields=40,
                    equal=39, last_digit=1, differ=0, missing=0, skipped=''),
               dict(run='real_series_run', skipped='needs private files that are not here')]
    a = runner.reproduction_page(results)
    assert a == runner.reproduction_page(results)
    assert 'shootout_run' in a and 'real_series_run' in a
    assert sys.executable not in a and str(ROOT) not in a
