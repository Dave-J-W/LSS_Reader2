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
    assert runner.quick_slice(RUN['shootout_run']) == (['clean', 'hard', 'xfntr_smooth'], ['xeray', 'pymca', 'p1'])
    assert runner.quick_slice(RUN['blanks_run']) == (['E10-k', 'E9.2-a'], ['xeray', 'pymca', 'p1'])
    # only the reader's methods: at most one of them, its line fit
    assert runner.quick_slice(RUN['blanks_options_run'])[1] == ['p1p3']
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


def test_the_changed_method_of_a_reader_run_is_its_line_fit():
    """In a run made before a change to the reader, the one changed method in the slice is the reader's line fit
    (the first present of p1p3, p1, p1p2p3, fit_data, p1p2), not window; and a blanks run's slice holds E10-k,
    the blank whose condition moved most."""
    order = ('p1p3', 'p1', 'p1p2p3', 'fit_data', 'p1p2')
    seen = 0
    for r in RUNS:
        if 'reader' not in _changed(r):
            continue
        conds, methods = runner.quick_slice(r)
        if methods is None:
            continue
        seen += 1
        want = next(m for m in order if m in r.methods)
        assert methods[-1] == want, (r.id, methods)
        assert 'window' not in methods, (r.id, methods)
        if runner._blank_sliced(r):
            assert 'E10-k' in conds, (r.id, conds)
    assert seen == 10
    for rid in ('scatter_models_generator', 'line_shapes_line'):
        assert runner.quick_slice(RUN[rid]) == (['E10-k', 'E9.2-a'], ['xeray', 'pymca', 'p1p3'])
    # window only when the run has no line fit
    import dataclasses
    bare = dataclasses.replace(RUN['shootout_run'], methods=('window', 'xeray', 'pymca'))
    assert runner.quick_slice(bare)[1] == ['xeray', 'pymca', 'window']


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


def test_hash_inputs_cover_the_data_files_the_modules_open():
    for rid in ('shootout_run', 'blanks_run', 'tuning_test'):
        assert 'tests/synthetic/data/xrf_tables.json' in runner.hash_inputs(RUN[rid]), rid


def test_cache_key_covers_the_seed(monkeypatch):
    import dataclasses
    _fixed_fingerprint(monkeypatch)
    run = RUN['shootout_run']
    other = dataclasses.replace(run, seed=run.seed + 1)
    assert runner.cache_folder(run, ['clean'], ['window']) != runner.cache_folder(other, ['clean'], ['window'])


def test_the_fingerprint_names_the_build_and_holds_no_path(monkeypatch):
    """Asked of this interpreter for real: Python's full version, the platform, a hash of numpy's build
    configuration, and the versions of lmfit and xraylib; no path."""
    monkeypatch.setattr(runner, '_FINGERPRINT', {})
    monkeypatch.delenv('FITBENCH_PYTHON', raising=False)
    fp = runner.environment_fingerprint()
    import platform
    assert fp != 'unknown'
    assert sys.version in fp and platform.platform() in fp
    for part in ('numpy-build ', 'lmfit ', 'xraylib '):
        assert part in fp, (part, fp)
    build = fp.split('numpy-build ')[1].split(';')[0].strip()
    assert build == 'absent' or len(build) == 64, build
    for path in (sys.executable, sys.prefix, str(ROOT), os.path.dirname(sys.executable)):
        assert path not in fp


def test_an_unreadable_fingerprint_means_no_cache(tmp_path, monkeypatch):
    run = RUN['shootout_run']
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    _fixed_fingerprint(monkeypatch, 'python 3.0.0; numpy-build unknown')
    assert not runner.caching()
    assert runner.cache_key(run, ['clean'], ['window']) is None
    assert runner.cache_folder(run, ['clean'], ['window']) is None
    outs = []

    def fake(r, out, conditions=None, methods=None, jobs=None):
        outs.append(out)
        out.mkdir(parents=True, exist_ok=True)
        return out
    monkeypatch.setattr(runner, 'rerun', fake)
    folder, reused = runner.cached_rerun(run, ['clean'], ['window'])
    assert not reused and folder == outs[0]
    assert not (tmp_path / runner.CACHE).exists()          # nothing written to the cache
    folder2, reused2 = runner.cached_rerun(run, ['clean'], ['window'])
    assert not reused2 and len(outs) == 2                   # rerun every time
    shutil.rmtree(outs[0], ignore_errors=True)
    shutil.rmtree(outs[1], ignore_errors=True)
    # a fingerprint that failed outright is the same
    _fixed_fingerprint(monkeypatch, 'unknown')
    assert not runner.caching() and runner.cache_key(run) is None
    _fixed_fingerprint(monkeypatch)
    assert runner.caching() and runner.cache_key(run) is not None


# ---- private runs, rerun() and its environment -------------------------------------------------------------------

def test_missing_private(tmp_path, monkeypatch):
    real = RUN['real_series_run']
    assert runner.missing_private(RUN['shootout_run']) == ''
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    need = runner.missing_private(real)
    assert need and not _is_absolute(need)
    (tmp_path / need).mkdir(parents=True)
    assert runner.missing_private(real) == ''


def test_environment_sets_the_seeds_of_the_run(monkeypatch):
    monkeypatch.setenv('XRF_SHOOTOUT_SEED', '1')
    monkeypatch.setenv('XRF_BLANKS_SEED', '2')
    for rid in ('shootout_run', 'blanks_run'):
        env = runner._environment(RUN[rid])
        assert env['XRF_SHOOTOUT_SEED'] == env['XRF_BLANKS_SEED'] == str(RUN[rid].seed), rid
    env = runner._environment(RUN['tuning_test'])           # xrf_tune.py sets its own seeds per stage
    assert 'XRF_SHOOTOUT_SEED' not in env and 'XRF_BLANKS_SEED' not in env


def test_rerun_copies_the_picks_and_returns_the_output_folder(tmp_path, monkeypatch):
    calls = []

    def fake(cmd, cwd=None, env=None, check=None):
        calls.append(dict(cmd=cmd, cwd=cwd, env=env))
    monkeypatch.setattr(runner.subprocess, 'run', fake)
    run = RUN['tuning_test']
    out = tmp_path / 'out'
    folder = runner.rerun(run, out, conditions=['clean'])
    assert folder == out / os.path.basename(run.folder) == runner.output_folder(run, out)
    picks = sorted(p.name for p in (ROOT / run.folder).parent.glob('picks*.json'))
    assert picks and sorted(p.name for p in out.glob('picks*.json')) == picks
    for name in picks:
        assert (out / name).read_bytes() == ((ROOT / run.folder).parent / name).read_bytes()
    assert calls[0]['cwd'] == str(ROOT) and calls[0]['cmd'][1] == run.tool
    # a run of the shootout writes into ``out`` itself and copies no picks
    out2 = tmp_path / 'out2'
    assert runner.rerun(RUN['shootout_run'], out2, ['clean'], ['window']) == out2
    assert list(out2.glob('picks*.json')) == []
    assert calls[1]['env']['XRF_SHOOTOUT_SEED'] == str(RUN['shootout_run'].seed)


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


def test_the_page_lists_why_a_run_fails(tmp_path):
    """Under the table: every unexplained difference, missing row and field that is not deterministic, with run,
    file, condition, method, field, committed and new; at most 20 per run. A "not deterministic" column."""
    run = RUN['shootout_run']                 # the reader and Larch changed after it; XeRay and PyMca did not
    new = _copy_scores(run, tmp_path / 'new')
    old = _change(new / 'scores.csv', 'clean', 'xeray', 'bias', '12345')
    with open(new / 'scores.csv', encoding='utf-8', newline='') as f:
        sd = next(r for r in csv.DictReader(f) if r['condition'] == 'clean' and r['method'] == 'pymca')['pull_sd']
    from decimal import Decimal
    nudged = str(Decimal(sd) + runner._unit(Decimal(sd)))
    _change(new / 'scores.csv', 'clean', 'pymca', 'pull_sd', nudged)
    _change(new / 'scores.csv', 'clean', 'p1', 'bias', '777')          # explained: not listed
    conds, methods = ['clean'], ['xeray', 'pymca', 'p1']
    row = _row(run, runner.compare(run, new, conds, methods), conds, methods)
    assert row['nondeterministic'] == 1 and row['unexplained'] == 1
    page = runner.reproduction_page([row])
    header = next(l for l in page.splitlines() if l.startswith('| run |'))
    assert '| not deterministic |' in header
    table_row = next(l for l in page.splitlines() if l.startswith('| shootout_run |'))
    assert len(table_row.split('|')) == len(header.split('|'))
    assert '## Why a run fails' in page
    why = page[page.index('## Why a run fails'):page.index('## Not compared')]
    lines = [l for l in why.splitlines() if l.startswith('| shootout_run |')]
    assert len(lines) == 2
    xe = next(l for l in lines if 'xeray' in l)
    for word in ('scores', 'clean', 'xeray', 'bias', old, '12345', 'differs'):
        assert word in xe, (word, xe)
    pm = next(l for l in lines if 'pymca' in l)
    for word in ('pull_sd', sd, nudged, 'not deterministic'):
        assert word in pm, (word, pm)
    assert not any('| p1 |' in l for l in lines)
    # a missing row, and the limit of 20 per run
    many = [dict(condition='c%d' % i, method='xeray', file='scores.csv', field='bias', committed='1', new='2')
            for i in range(25)]
    res = dict(rows=25, fields=25, equal=0, last_digit=[], differ=many,
               missing=[dict(file='zero.csv', condition='clean', method='pymca', side='committed only')])
    row = _row(run, res)
    page = runner.reproduction_page([row])
    why = page[page.index('## Why a run fails'):page.index('## Not compared')]
    assert len([l for l in why.splitlines() if l.startswith('| shootout_run |')]) == 20
    assert 'shootout_run: and 6 more' in why
    page2 = runner.reproduction_page([_row(run, dict(res, differ=[]))])
    miss = next(l for l in page2.splitlines() if l.startswith('| shootout_run |') and 'row missing' in l)
    assert '| false signal | clean | pymca |' in miss and 'committed only' in miss
    assert sys.executable not in page and str(ROOT) not in page and str(tmp_path) not in page


def test_percent_has_two_significant_digits():
    assert runner._percent(1e-5) == '0.001 %'
    assert runner._percent(0.123) == '12 %'
    assert runner._percent(0.0156) == '1.6 %'
    assert runner._percent(12.34) == '1,200 %'
    assert runner._percent(0) == '0 %'
    assert runner._percent(float('inf')) == 'from zero'


def test_the_page_says_when_nothing_was_cached():
    rows = [dict(run='shootout_pymca_run', slice='s', rows=1, fields=1, equal=1, last_digit=0, differ=0, missing=0)]
    assert 'not cached' not in runner.reproduction_page(rows)
    page = runner.reproduction_page(rows, cached=False)
    assert page.count('not cached') == 1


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
    monkeypatch.setattr(runner, 'caching', lambda: True)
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


def test_cli_check_quick_checks_private_runs_where_their_files_are(tmp_path, monkeypatch, capsys):
    runs = ('real_series_run', 'shootout_pymca_run')
    cli = _cli(monkeypatch, tmp_path, runs)
    monkeypatch.setattr(runner, 'missing_private', lambda r: 'sample_data/private/x' if r.private else '')
    assert cli.main(['check-quick']) == 0
    page = _page(tmp_path)
    assert 'real_series_run: needs private files that are not here' in page
    assert 'sample_data' not in page                       # no path on the page
    # the files are here: it is decided as `check` does (its tool takes no slice of conditions)
    monkeypatch.setattr(runner, 'missing_private', lambda r: '')
    assert cli.main(['check-quick']) == 0
    page = _page(tmp_path)
    assert 'needs private files' not in page
    assert 'real_series_run: its tool takes no slice of conditions' in page


def test_cli_check_quick_says_once_when_nothing_is_cached(tmp_path, monkeypatch, capsys):
    cli = _cli(monkeypatch, tmp_path, ('shootout_run', 'shootout_pymca_run'))
    monkeypatch.setattr(runner, 'caching', lambda: False)
    assert cli.main(['check-quick']) == 0
    assert capsys.readouterr().out.count('not cached') == 1
    assert _page(tmp_path).count('not cached') == 1
    monkeypatch.setattr(runner, 'caching', lambda: True)
    assert cli.main(['check-quick']) == 0
    assert 'not cached' not in capsys.readouterr().out
    assert 'not cached' not in _page(tmp_path)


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


# ---- post-change baselines -------------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _no_committed_baselines(tmp_path, monkeypatch):
    """Every test sees an empty baselines folder unless it makes one, so that baselines committed later do not
    change what these tests compare against."""
    monkeypatch.setattr(runner, 'BASELINES', (tmp_path / 'baselines').as_posix())


FINGERPRINT = ('python 3.11.5 (main, Sep 11 2023) [MSC v.1916 64 bit (AMD64)]; platform Windows-10-10.0.26200-SP0; '
               'numpy-build 0123456789abcdef; numpy 1.26.4; scipy 1.11.4; lmfit 1.3.2; xraylib 4.1.4; '
               'PyMca5 5.9.3; skbeam 0.0.26; larch 0.9.80')


def _fake_baseline_rerun(monkeypatch, tmp_path, calls):
    """cached_rerun replaced by a copy of the committed score files (every method, as a whole rerun of the run's
    own list would give); records what it was asked for."""
    def fake(run, conditions=None, methods=None, jobs=None):
        calls.append(dict(run=run.id, conditions=conditions, methods=methods, jobs=jobs))
        return _copy_scores(run, tmp_path / 'rerun' / run.id), False
    monkeypatch.setattr(runner, 'cached_rerun', fake)
    monkeypatch.setattr(runner, 'environment_fingerprint', lambda: FINGERPRINT)
    monkeypatch.setattr(runner, 'head_commit', lambda: 'abc1234')


def _methods_in(path):
    with open(path, encoding='utf-8', newline='') as f:
        return {r['method'] for r in csv.DictReader(f)}


def _header(path):
    with open(path, encoding='utf-8', newline='') as f:
        return next(csv.reader(f))


def test_baseline_methods_are_the_changed_engines_methods():
    assert runner.baseline_methods(RUN['shootout_run']) == ['window', 'fit_data', 'p1', 'p1p2p3', 'larch',
                                                            'larch_each']
    assert runner.baseline_methods(RUN['blanks_options_run']) == ['p1p2', 'p1p3']


def test_baseline_writes_only_the_changed_engines_methods(tmp_path, monkeypatch):
    calls = []
    _fake_baseline_rerun(monkeypatch, tmp_path, calls)
    run = RUN['shootout_run']
    folder = runner.make_baseline(run, jobs=3)
    assert folder == runner.baseline_folder(run)
    want = ['window', 'fit_data', 'p1', 'p1p2p3', 'larch', 'larch_each']
    # the run whole (every condition), only the changed engines' methods
    assert calls == [dict(run=run.id, conditions=None, methods=want, jobs=3)]
    names = sorted(p.name for p in folder.iterdir())
    assert names == ['baseline.json', 'scores.csv', 'series_scores.csv']
    for name in ('scores.csv', 'series_scores.csv'):
        assert _methods_in(folder / name) == set(want)
        assert _header(folder / name) == _header(ROOT / run.folder / name)
        assert b'\r\n' not in (folder / name).read_bytes()
    meta = runner.read_baseline(run)
    assert meta['run'] == run.id and meta['commit'] == 'abc1234'
    assert meta['engines'] == ['larch', 'reader'] and meta['methods'] == want
    assert meta['environment']['numpy'] == '1.26.4' and meta['environment']['larch'] == '0.9.80'
    assert 'numpy-build' not in meta['environment']


def test_baseline_of_a_blanks_run_writes_its_false_signal(tmp_path, monkeypatch):
    _fake_baseline_rerun(monkeypatch, tmp_path, [])
    run = RUN['blanks_options_run']
    folder = runner.make_baseline(run)
    assert sorted(p.name for p in folder.iterdir()) == ['baseline.json', 'scores.csv', 'zero.csv']
    assert _methods_in(folder / 'zero.csv') == {'p1p2', 'p1p3'}


def test_baseline_json_holds_no_path(tmp_path, monkeypatch):
    _fake_baseline_rerun(monkeypatch, tmp_path, [])
    # a fingerprint part that would carry a path is left out
    monkeypatch.setattr(runner, 'environment_fingerprint',
                        lambda: FINGERPRINT + '; extra C:\\Users\\someone\\env\\python.exe')
    run = RUN['blanks_options_run']
    text = (runner.make_baseline(run) / 'baseline.json').read_text(encoding='utf-8')
    for word in (str(ROOT), ROOT.as_posix(), sys.executable, runner.python(), str(tmp_path), 'Users', '\\'):
        assert word not in text, word
    import json
    meta = json.loads(text)
    assert set(meta) == {'run', 'commit', 'engines', 'methods', 'environment'}
    for v in meta['environment'].values():
        assert not any(_is_absolute(w) for w in v.split()), v


def test_baseline_refuses_a_run_without_changed_since_or_without_a_method_list(tmp_path, monkeypatch):
    import dataclasses
    from fitbench.runs import READER_CHANGED
    calls = []
    _fake_baseline_rerun(monkeypatch, tmp_path, calls)
    with pytest.raises(ValueError, match='changed_since'):
        runner.make_baseline(RUN['shootout_pymca_run'])
    tune = dataclasses.replace(RUN['tuning_test'], changed_since=READER_CHANGED)
    with pytest.raises(ValueError, match='method list'):
        runner.make_baseline(tune)
    assert calls == []
    assert not (tmp_path / 'baselines').exists()


def _write_baseline(run, change=None):
    """A baseline of ``run`` made from its committed files (the changed engines' methods), optionally with one
    field changed: change = (file, condition, method, field, value)."""
    folder = runner.baseline_folder(run)
    folder.mkdir(parents=True)
    methods = runner.baseline_methods(run)
    for name in runner.SCORE_FILES:
        p = ROOT / run.folder / name
        if not p.exists():
            continue
        with open(p, encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
        with open(folder / name, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(r for r in rows if r['method'] in methods)
    if change:
        _change(folder / change[0], *change[1:])
    import json
    with open(folder / 'baseline.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dict(run=run.id, commit='abc1234', engines=sorted(runner.changed_engines(run)), methods=methods,
                       environment={}), f)
    return folder


def test_compare_uses_a_baseline_and_fails_on_a_difference_there(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    # the new numbers equal the baseline: nothing differs, nothing is "explained"
    _write_baseline(run, change=('scores.csv', 'clean', 'p1', 'bias', '777'))
    _change(new / 'scores.csv', 'clean', 'p1', 'bias', '777')
    res = runner.compare(run, new, ['clean'], ['p1', 'xeray', 'larch'])
    assert res['baseline'] == dict(commit='abc1234', engines=['larch', 'reader'])
    assert res['differ'] == [] and res['missing'] == []
    v = runner.verdict(run, res)
    assert v['failures'] == 0 and v['explained'] == []
    # a difference from the baseline in a changed engine is unexplained
    _change(new / 'scores.csv', 'clean', 'larch', 'bias', '12345')
    res = runner.compare(run, new, ['clean'], ['p1', 'xeray', 'larch'])
    assert [(d['method'], d['field'], d['against']) for d in res['differ']] == [('larch', 'bias', 'baseline')]
    v = runner.verdict(run, res)
    assert v['failures'] == 1 and v['explained'] == []
    # an unchanged engine is still compared with the committed files
    _change(new / 'scores.csv', 'clean', 'xeray', 'bias', '12345')
    res = runner.compare(run, new, ['clean'], ['p1', 'xeray', 'larch'])
    xe = next(d for d in res['differ'] if d['method'] == 'xeray')
    assert 'against' not in xe
    assert runner.verdict(run, res)['failures'] == 2


def test_without_a_baseline_a_changed_engine_stays_explained(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    _change(new / 'scores.csv', 'clean', 'p1', 'bias', '777')
    res = runner.compare(run, new, ['clean'], ['p1'])
    assert not res.get('baseline')
    v = runner.verdict(run, res)
    assert v['failures'] == 0 and len(v['explained']) == 1


def test_the_page_says_which_engines_were_compared_against_a_baseline(tmp_path):
    run = RUN['shootout_run']
    new = _copy_scores(run, tmp_path / 'new')
    _write_baseline(run, change=('scores.csv', 'clean', 'p1', 'bias', '777'))
    res = runner.compare(run, new, ['clean'], ['p1', 'xeray'])
    row = _row(run, res, ['clean'], ['p1', 'xeray'])
    other = RUN['blanks_options_run']
    row2 = _row(other, runner.compare(other, _copy_scores(other, tmp_path / 'n2'), ['E10-k'], ['p1p3']),
                ['E10-k'], ['p1p3'])
    page = runner.reproduction_page([row, row2])
    assert 'Not reproduced: shootout_run.' in page
    sec = page[page.index('## Baselines'):]
    line = next(l for l in sec.splitlines() if l.startswith('- shootout_run'))
    assert 'larch, reader' in line and 'abc1234' in line
    line2 = next(l for l in sec.splitlines() if l.startswith('- blanks_options_run'))
    assert 'no baseline' in line2 and 'reader' in line2
    why = page[page.index('## Why a run fails'):]
    assert 'baseline' in next(l for l in why.splitlines() if l.startswith('| shootout_run |'))
    assert str(tmp_path) not in page and str(ROOT) not in page


def test_cli_baseline(tmp_path, monkeypatch, capsys):
    import fitbench.__main__ as cli
    calls = []
    _fake_baseline_rerun(monkeypatch, tmp_path, calls)
    monkeypatch.setattr(runner, 'missing_private', lambda r: '')
    assert cli.main(['baseline', 'blanks_options_run', '--jobs', '2']) == 0
    assert calls[0]['methods'] == ['p1p2', 'p1p3'] and calls[0]['jobs'] == 2
    out = capsys.readouterr().out
    assert 'p1p2, p1p3' in out and 'abc1234' in out
    assert runner.python() not in out and str(ROOT) not in out
    with pytest.raises(SystemExit, match='changed_since'):
        cli.main(['baseline', 'shootout_pymca_run'])

