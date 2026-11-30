"""The runner: the command that remakes a run, the comparison with the committed numbers, and the quick check's
slices (fitbench phase 2, task 5). No fitting library is needed: nothing here runs a tool."""
import csv
import os
import shutil
import sys

import pytest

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


# ---- what explains a difference, and the exit rule -------------------------------------------------------------

def _entry(method, field='bias', committed='1', new='2', condition='clean'):
    return dict(condition=condition, method=method, file='scores.csv', field=field, committed=committed, new=new)


def _res(differ=(), last_digit=(), missing=()):
    return dict(rows=1, fields=10, equal=10 - len(differ) - len(last_digit), differ=list(differ),
                last_digit=list(last_digit), missing=list(missing))


def test_explained_splits_by_the_changed_engines_and_never_explains_a_missing_row():
    run = RUN['shootout_run']                  # the reader and Larch changed after it
    res = _res(differ=[_entry('p1'), _entry('larch_each'), _entry('xeray')],
               missing=[dict(file='scores.csv', condition='clean', method='p1', side='committed only')])
    ex, un = runner.explained(run, res)
    assert [d['method'] for d in ex] == ['p1', 'larch_each']
    assert [d['method'] for d in un] == ['xeray', 'p1']
    assert un[1]['side'] == 'committed only'
    # a run with nothing changed explains nothing
    ex, un = runner.explained(RUN['shootout_pymca_run'], _res(differ=[_entry('pymca_snip60')]))
    assert ex == [] and len(un) == 1


def test_a_last_digit_apart_in_an_unchanged_engine_fails_the_check():
    run = RUN['shootout_run']
    v = runner.verdict(run, _res(last_digit=[_entry('p1', new='1.00001'), _entry('xeray', new='1.00001')]))
    assert [d['method'] for d in v['nondeterministic']] == ['xeray']
    assert v['failures'] == 1
    v = runner.verdict(run, _res(last_digit=[_entry('p1', new='1.00001')], differ=[_entry('window')]))
    assert v['failures'] == 0 and len(v['explained']) == 1
    v = runner.verdict(run, _res(missing=[dict(file='scores.csv', condition='clean', method='window',
                                               side='new only')]))
    assert v['failures'] == 1


# ---- the quick slice ---------------------------------------------------------------------------------------------

def _engine(method):
    from fitbench.registry import default_registry
    return default_registry().by_id('methods', method).engine


def _changed(run):
    return {e[0] for e in run.changed_since}


def _first_series(run):
    p = ROOT / run.folder / 'series_scores.csv'
    if not p.exists():
        return None
    with open(p, encoding='utf-8', newline='') as f:
        return next(csv.DictReader(f))['series']


def test_quick_slice_is_deterministic():
    assert [runner.quick_slice(r) for r in RUNS] == [runner.quick_slice(r) for r in RUNS]


def test_quick_slice_of_a_changed_run_compares_the_unchanged_engines_first():
    assert runner.quick_slice(RUN['shootout_run']) == (['clean', 'hard', 'xfntr_smooth'], ['xeray', 'pymca', 'window'])
    assert runner.quick_slice(RUN['blanks_run']) == (['E10-k', 'E9.2-a'], ['xeray', 'pymca', 'window'])
    # only the reader's methods: at most one of them
    assert runner.quick_slice(RUN['blanks_options_run'])[1] == ['p1p2']
    # a run with nothing changed keeps the cheapest methods
    assert runner.quick_slice(RUN['shootout_pymca_run'])[1] == ['pymca_snip60']
    for r in RUNS:
        conds, methods = runner.quick_slice(r)
        if not methods:
            continue
        assert 1 <= len(methods) <= 3, r.id
        changed = [m for m in methods if _engine(m) in _changed(r)]
        assert len(changed) <= 1, (r.id, methods)
        if changed:
            assert methods[-1] == changed[0], (r.id, methods)
        if any(_engine(m) not in _changed(r) for m in r.methods):
            assert _engine(methods[0]) not in _changed(r), (r.id, methods)


def test_quick_slice_has_a_curve_and_a_non_leading_condition():
    for r in RUNS:
        conds, _ = runner.quick_slice(r)
        if conds is None:
            continue
        assert 1 <= len(conds) <= 3, (r.id, conds)
        curve = _first_series(r)
        if curve:
            assert curve in conds, (r.id, conds)
        if runner._arg(r.args, '--seed-index') != 'filtered':
            third = runner._first_conditions(r, 3)[2]
            assert third in conds, (r.id, conds)
        runner.command(r, '.fitbench_cache/q', conds)      # the slice is one the tool takes
    assert runner.quick_slice(RUN['tuning_tune']) == (['clean', 'hard'], None)       # no curves in it
    assert runner.quick_slice(RUN['tuning_test']) == (['clean', 'hard', 'xfntr_smooth'], None)


def test_quick_slice_of_a_filtered_run_is_leading():
    assert runner.quick_slice(RUN['shootout_measured_run'])[0] == ['measured', 'measured_strong', 'xfntr_measured']
    assert runner.quick_slice(RUN['tuning_blanks_tune']) == (['E10-k'], None)
    with pytest.raises(ValueError):
        runner.command(RUN['shootout_measured_run'], '.fitbench_cache/q', ['measured_strong'])
    with pytest.raises(ValueError):
        runner.command(RUN['tuning_blanks_tune'], '.fitbench_cache/q', ['E9.2-a'])
    # a curve alone is a leading slice of the curves
    runner.command(RUN['shootout_measured_run'], '.fitbench_cache/q', ['xfntr_measured'])


def test_the_blanks_bench_runs_are_sliced_by_blank():
    blanks_bench = ('tuning_blanks_tune', 'tuning_blanks_test', 'tuning_blanks_line', 'probes_blanks',
                    'probe2_blanks', 'series_blanks', 'series_blanks_line')
    for rid in blanks_bench:
        run = RUN[rid]
        conds, methods = runner.quick_slice(run)
        assert methods is None and len(conds) == 1, rid
        cmd = runner.command(run, '.fitbench_cache/q', conds)
        assert cmd[cmd.index('--blanks') + 1] == conds[0], rid
        assert '--conditions' not in cmd, rid
    assert runner.quick_slice(RUN['tuning_blanks_test']) == (['E9.2-a'], None)
    cmd = runner.command(RUN['tuning_blanks_tune'], '.fitbench_cache/q', ['E10-k'])
    assert cmd[cmd.index('--seed-index') + 1] == 'filtered'


def test_tune_blanks_match_the_tool():
    text = (ROOT / 'tests' / 'tools' / 'xrf_tune.py').read_text(encoding='utf-8')
    line = next(l for l in text.splitlines() if l.startswith('TUNE_BLANKS = '))
    assert eval(line.split('=', 1)[1]) == runner.R.TUNE_BLANKS


# ---- the cache key ---------------------------------------------------------------------------------------------

def _fixed_fingerprint(monkeypatch, value='python 3.0.0; numpy 1.0'):
    monkeypatch.setattr(runner, 'environment_fingerprint', lambda: value)


def test_cache_folder_depends_on_the_command_not_the_jobs(monkeypatch):
    _fixed_fingerprint(monkeypatch)
    run = RUN['shootout_run']
    a = runner.cache_folder(run, conditions=['counts_100'], methods=['window'])
    b = runner.cache_folder(run, conditions=['counts_100'], methods=['window'])
    c = runner.cache_folder(run, conditions=['counts_200'], methods=['window'])
    assert a == b != c
    assert a.parent == ROOT / '.fitbench_cache' / 'shootout_run'


def test_cache_key_holds_no_interpreter_path_but_the_environment(monkeypatch):
    _fixed_fingerprint(monkeypatch)
    run = RUN['shootout_run']
    key = runner.cache_key(run, ['clean'], ['window'])
    assert runner.python() not in key and str(ROOT) not in key
    a = runner.cache_folder(run, ['clean'], ['window'])
    monkeypatch.setenv('FITBENCH_PYTHON', os.path.join('elsewhere', 'python'))
    assert runner.cache_folder(run, ['clean'], ['window']) == a
    _fixed_fingerprint(monkeypatch, 'python 3.0.0; numpy 2.0')
    assert runner.cache_folder(run, ['clean'], ['window']) != a


def test_hash_inputs_cover_the_imports_and_the_data():
    shoot = runner.hash_inputs(RUN['shootout_run'])
    for p in ('tests/tools/xrf_shootout.py', 'lss_core/fluorescence.py', 'lss_core/peaks.py',
              'lss_core/absorbers.py', 'lss_core/errors.py', 'tests/synthetic/mca.py', 'tests/synthetic/mca_more.py',
              'tests/synthetic/xfntr.py'):
        assert p in shoot, p
    assert not any(p.startswith('tests/reference/') for p in shoot)
    blanks = runner.hash_inputs(RUN['blanks_run'])
    for p in ('tests/tools/xrf_blanks.py', 'tests/tools/xrf_shootout.py', 'tests/reference/mca_scatter/E10-k.csv',
              'docs/studies/xrf_models/lines/line_shapes.csv', 'docs/studies/mca_scatter/scatter_fits.csv'):
        assert p in blanks, p
    twins = runner.hash_inputs(RUN['scatter_models_generator'])
    assert any(p.startswith('docs/studies/xrf_models/scatter/twins_generator/') for p in twins)
    tune = runner.hash_inputs(RUN['tuning_test'])
    assert 'tests/tools/xrf_tune.py' in tune and 'docs/studies/xrf_shootout/tune/picks.json' in tune
    assert 'tests/tools/xrf_blanks.py' in runner.hash_inputs(RUN['tuning_blanks_test'])
    for r in RUNS:
        assert all(not _is_absolute(p) and (ROOT / p).is_file() for p in runner.hash_inputs(r)), r.id


def test_a_source_change_gives_a_new_cache_folder(tmp_path, monkeypatch):
    _fixed_fingerprint(monkeypatch)
    run = RUN['blanks_run']
    real = runner.cache_folder(run, ['E10-k'], ['xeray']).name
    for p in runner.hash_inputs(run):
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / p, tmp_path / p)
    (tmp_path / run.folder).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    assert runner.cache_folder(run, ['E10-k'], ['xeray']).name == real          # the copy holds every input
    for p in ('lss_core/peaks.py', 'tests/reference/mca_scatter/E10-k.csv'):
        f = tmp_path / p
        before = f.read_bytes()
        f.write_bytes(before + b'\n# changed\n')
        assert runner.cache_folder(run, ['E10-k'], ['xeray']).name != real, p
        f.write_bytes(before)
    assert runner.cache_folder(run, ['E10-k'], ['xeray']).name == real


def test_the_environment_is_asked_once(monkeypatch):
    calls = []

    class Done:
        returncode = 0
        stdout = 'python 3.11.4; numpy 1.26.0; scipy 1.11.0; PyMca5 absent; skbeam absent; larch absent\n'

    def fake(cmd, **kw):
        calls.append(cmd)
        return Done()
    monkeypatch.setattr(runner, '_FINGERPRINT', {})
    monkeypatch.setattr(runner.subprocess, 'run', fake)
    a = runner.environment_fingerprint()
    b = runner.environment_fingerprint()
    assert a == b == Done.stdout.strip()
    assert len(calls) == 1 and calls[0][0] == runner.python() and calls[0][1] == '-c'


# ---- the page ----------------------------------------------------------------------------------------------------

def _row(run, res, conditions=None, methods=None):
    return runner.result_row(run, res, runner.describe_slice(run, conditions, methods))


def test_reproduction_page_is_deterministic_and_has_no_path():
    results = [dict(run='shootout_run', slice='conditions clean, smooth; methods window, p1', rows=4, fields=40,
                    equal=39, last_digit=1, differ=0, missing=0, skipped=''),
               dict(run='real_series_run', skipped='needs private files that are not here')]
    a = runner.reproduction_page(results)
    assert a == runner.reproduction_page(results)
    assert 'shootout_run' in a and 'real_series_run' in a
    assert sys.executable not in a and str(ROOT) not in a


def test_reproduction_page_says_what_was_not_compared_and_what_is_large(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    old = float(_change(new / 'scores.csv', 'clean', 'p1', 'bias', '0'))
    _change(new / 'scores.csv', 'clean', 'p1', 'bias', '%g' % (old * 3 + 1))
    conds, methods = ['clean'], ['p1', 'xeray']
    res = runner.compare(run, new, conds, methods)
    row = _row(run, res, conds, methods)
    assert row['files'] == ['scores'] and row['left_out'] == ['XFNTR curves']
    assert row['largest']['field'] == 'bias' and row['largest']['condition'] == 'clean'
    assert row['explained'] == 1 and row['unexplained'] == 0
    page = runner.reproduction_page([row, dict(run='real_series_run', skipped='needs private files'),
                                     dict(run='probes_blanks', error='the tool stopped with exit status 1')])
    assert 'large: to look at' in page
    large = page[page.index('large: to look at'):].splitlines()[0]
    assert 'shootout_run' in large and 'bias' in large and 'clean' in large
    nc = page[page.index('## Not compared'):]
    assert 'real_series_run: needs private files' in nc
    assert 'probes_blanks' in nc and 'exit status 1' in nc
    assert 'shootout_run' in nc and 'XFNTR curves' in nc
    assert 'No whole run has been checked' in nc
    assert 'exit 1' in page.lower() or 'exits with 1' in page.lower()
    assert 'probes_blanks' in page[:page.index('## Not compared')]          # a failed tool is a row
    assert sys.executable not in page and str(ROOT) not in page and str(tmp_path) not in page


def test_reproduction_page_names_the_runs_not_reproduced(tmp_path):
    run = RUN['shootout_pymca_run']
    new = _copy_scores(run, tmp_path / 'new')
    _change(new / 'scores.csv', 'clean', 'pymca_snip60', 'bias', '12345')
    res = runner.compare(run, new, ['clean'], ['pymca_snip60'])
    page = runner.reproduction_page([_row(run, res, ['clean'], ['pymca_snip60'])])
    assert 'Not reproduced: shootout_pymca_run.' in page


# ---- the command line ------------------------------------------------------------------------------------------

def _cli(monkeypatch, tmp_path, runs, change=None, fail=()):
    import subprocess
    import fitbench.__main__ as cli

    def fake(run, conditions=None, methods=None, jobs=None):
        if run.id in fail:
            raise subprocess.CalledProcessError(1, [runner.python(), run.tool])
        dest = _copy_scores(run, tmp_path / 'reruns' / run.id)
        if change and run.id == change[0]:
            change[1](dest)
        return dest, False
    monkeypatch.setattr(runner, 'cached_rerun', fake)
    monkeypatch.setattr(cli, 'RUNS', tuple(RUN[r] for r in runs))
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    return cli


def _page(tmp_path):
    import fitbench.__main__ as cli
    return (tmp_path / cli.REPRODUCTION).read_text(encoding='utf-8')


def test_cli_check_quick_exit_codes(tmp_path, monkeypatch):
    runs = ('shootout_run', 'real_series_run', 'shootout_pymca_run')
    cli = _cli(monkeypatch, tmp_path, runs)
    assert cli.main(['check-quick']) == 0
    assert 'shootout_pymca_run' in _page(tmp_path)
    # an explained difference passes
    cli = _cli(monkeypatch, tmp_path, runs,
               change=('shootout_run', lambda d: _change(d / 'scores.csv', 'clean', 'window', 'bias', '777')))
    assert cli.main(['check-quick']) == 0
    # a difference in an unchanged engine fails
    cli = _cli(monkeypatch, tmp_path, runs,
               change=('shootout_run', lambda d: _change(d / 'scores.csv', 'clean', 'xeray', 'bias', '777')))
    assert cli.main(['check-quick']) == 1
    # a last digit apart in an unchanged engine fails (the committed pull_sd of clean/xeray, one unit up)
    def last_digit(d):
        p = d / 'scores.csv'
        with open(p, encoding='utf-8', newline='') as f:
            v = next(r for r in csv.DictReader(f) if r['condition'] == 'clean' and r['method'] == 'xeray')['pull_sd']
        from decimal import Decimal
        x = Decimal(v)
        _change(p, 'clean', 'xeray', 'pull_sd', str(x + runner._unit(x)))
    cli = _cli(monkeypatch, tmp_path, runs, change=('shootout_run', last_digit))
    assert cli.main(['check-quick']) == 1
    # a tool that fails is a row; the check goes on to the next run, and fails
    cli = _cli(monkeypatch, tmp_path, runs, fail=('shootout_run',))
    assert cli.main(['check-quick']) == 1
    page = _page(tmp_path)
    assert 'exit status 1' in page and 'shootout_pymca_run |' in page
    assert sys.executable not in page and runner.python() not in page


def test_cli_check_exit_codes(tmp_path, monkeypatch):
    def drop(d):
        p = d / 'scores.csv'
        with open(p, encoding='utf-8', newline='') as f:
            lines = f.readlines()
        with open(p, 'w', encoding='utf-8', newline='') as f:
            f.writelines(l for l in lines if not l.startswith('clean,core,window,'))
    cli = _cli(monkeypatch, tmp_path, ('shootout_run',))
    assert cli.main(['check', 'shootout_run', '--conditions', 'clean', '--methods', 'window,xeray']) == 0
    cli = _cli(monkeypatch, tmp_path, ('shootout_run',), change=('shootout_run', drop))
    assert cli.main(['check', 'shootout_run', '--conditions', 'clean', '--methods', 'window,xeray']) == 1

