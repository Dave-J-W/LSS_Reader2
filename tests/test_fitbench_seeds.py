"""A condition's random draws come from its place in the full design, not in
the list a run happens to ask for (fitbench phase 2, task 3). So a run of one
condition draws the same spectra as the full run, and a slice reproduces the
committed numbers."""
import csv
import os
import sys
from concurrent.futures import Future

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_blanks as xb          # noqa: E402
import xrf_shootout as xs        # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMITTED = os.path.join(ROOT, 'docs', 'studies', 'xrf_shootout', 'run', 'scores.csv')


def test_a_conditions_index_is_its_place_in_the_full_list():
    names = list(xs.conditions())
    for i, name in enumerate(names):
        assert xs.condition_index(name) == i


def test_a_series_index_is_its_place_in_the_full_series_list():
    names = list(xs.series_conditions())
    for i, name in enumerate(names):
        assert xs.series_index(name) == i


def test_a_blank_conditions_index_is_its_place_in_the_ten_blank_design():
    names = list(xb.design(xb.CLEAN))
    for i, name in enumerate(names):
        assert xb.condition_index(name) == i
    # a blank outside the clean ten comes after them, so it never takes a clean condition's draws
    extra = list(xb.design(('E10-d',)))
    assert xb.condition_index(extra[0], blanks=('E10-d',)) == len(names)


class _Pool:
    """Runs nothing: records the tasks a run would hand to its workers."""

    def __init__(self, *a, **k):
        self.tasks = []
        _Pool.last = self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def map(self, fn, *its):
        return map(fn, *its)

    def submit(self, fn, args):
        self.tasks.append((fn.__name__, args[0], args[-1]))
        f = Future()
        f.set_result([])
        return f


def _no_calibration(name, cond, methods):
    return name, {m: (1.0, 0.0) for m in methods}


def test_a_filtered_shootout_run_hands_its_tasks_the_full_list_indices(tmp_path, monkeypatch):
    monkeypatch.setattr(xs, 'ProcessPoolExecutor', _Pool)
    monkeypatch.setattr(xs, 'calibrate', _no_calibration)
    xs.main(['--out', str(tmp_path), '--conditions', 'counts_100,single,xfntr_hard', '--methods', 'window',
             '--replicates', '10', '--series-replicates', '5', '--jobs', '1'])
    seen = {(fn, name, ci) for fn, name, ci in _Pool.last.tasks}
    assert seen == {('run_block', 'counts_100', xs.condition_index('counts_100')),
                    ('run_block', 'single', xs.condition_index('single')),
                    ('run_series', 'xfntr_hard', xs.series_index('xfntr_hard'))}
    assert xs.condition_index('counts_100') != 0 and xs.series_index('xfntr_hard') != 0


def test_a_filtered_blanks_run_hands_its_tasks_the_full_design_indices(tmp_path, monkeypatch):
    monkeypatch.setattr(xb, 'ProcessPoolExecutor', _Pool)
    monkeypatch.setattr(xs, 'calibrate', _no_calibration)
    xb.main(['--out', str(tmp_path), '--blanks', 'E9.2-a', '--methods', 'window', '--replicates', '10',
             '--jobs', '1'])
    full = list(xb.design(xb.CLEAN))
    got = {name: ci for fn, name, ci in _Pool.last.tasks}
    assert got and all(n.startswith('E9.2-a|') for n in got)
    assert got == {n: full.index(n) for n in got}


def _rows(path, condition, methods):
    with open(path, encoding='utf-8', newline='') as f:
        return {r['method']: r for r in csv.DictReader(f) if r['condition'] == condition and r['method'] in methods}


def test_a_slice_reproduces_the_committed_numbers(tmp_path):
    # window and p1 need no fitting library; the committed run used the same seed and 100 replicates
    xs.main(['--out', str(tmp_path), '--conditions', 'counts_100', '--methods', 'window,p1', '--replicates', '100',
             '--design', 'conditions', '--jobs', '2'])
    want = _rows(COMMITTED, 'counts_100', ('window', 'p1'))
    got = _rows(os.path.join(str(tmp_path), 'scores.csv'), 'counts_100', ('window', 'p1'))
    assert set(want) == {'window', 'p1'} and set(got) == set(want)
    for m in want:
        for key, value in want[m].items():
            if key == 'sec_per_spectrum':
                continue        # time taken, not a result
            if (m, key) in LAST_DIGIT:
                # the same draws, but a later change to the reader's code moved this value by 2e-7 of itself
                # (0.7647915 when committed, 0.7647914 now), which flips the last printed digit
                assert got[m][key] in (value, LAST_DIGIT[(m, key)]), (m, key)
                continue
            if (m, key) in SUM_GRID:
                # the same draws; the sum's grid of starts and its tighter tolerance (2026-12-04, #441, #446;
                # xrf-fitbench's docs/studies/sum_fit_choice/) moved p1 by up to 2.2e-4 of itself: the committed
                # page is of the code before it, not rerun. Builds agree on the new value within about 1e-5 of it
                assert float(got[m][key]) == pytest.approx(float(SUM_GRID[(m, key)]), rel=2e-5), (m, key, value)
                continue
            assert got[m][key] == value, (m, key)


LAST_DIGIT = {('window', 'pull_sd'): '0.764791'}
# p1 on counts_100 since the sum's grid (the committed values: bias 0.0209033, bias_se 0.0069207, raw_ratio
# 0.897991, pull_mean 0.0534982, err_ratio 0.848647)
SUM_GRID = {('p1', 'bias'): '0.0209055', ('p1', 'bias_se'): '0.00692071', ('p1', 'raw_ratio'): '0.897993',
            ('p1', 'pull_mean'): '0.0535098', ('p1', 'err_ratio'): '0.848645'}


@pytest.fixture(autouse=True)
def _seed_is_the_committed_one(monkeypatch):
    monkeypatch.setattr(xs, 'SEED', xs.COMMITTED_SEED)
    monkeypatch.setattr(xb, 'SEED', 20261125)


def test_filtered_seed_index_remakes_a_subset_run(tmp_path):
    """A committed run that was itself a subset (the measured detector's run) was seeded by the place in the
    asked-for list: --seed-index filtered remakes it."""
    import csv
    from fitbench import ROOT
    import xrf_shootout as xs
    out = tmp_path / 'm'
    xs.main(['--out', str(out), '--conditions', 'measured', '--methods', 'window', '--replicates', '100',
             '--design', 'conditions', '--jobs', '2', '--seed-index', 'filtered'])
    new = [r for r in csv.DictReader(open(out / 'scores.csv', encoding='utf-8')) if r['method'] == 'window']
    old = [r for r in csv.DictReader(open(ROOT / 'docs/studies/xrf_shootout/run_measured/scores.csv',
                                          encoding='utf-8')) if r['method'] == 'window' and r['condition'] == 'measured']
    assert new and old and new[0]['bias'] == old[0]['bias']


# --- the real-blank tuning runs can be checked in slices (fitbench phase 2b, task 2) ---

import shutil                    # noqa: E402

import xrf_tune as xt            # noqa: E402

PICKS = os.path.join(ROOT, 'docs', 'studies', 'xrf_shootout', 'tune')


class _Recorded(Exception):
    """Stops the tune stage after its one xb.main call: what follows reads the run's scores."""


def _blank_calls(tmp_path, monkeypatch, stage, extra=(), stop=False):
    calls = []

    def record(argv):
        calls.append(list(argv))
        if stop:
            raise _Recorded

    monkeypatch.setattr(xb, 'main', record)
    monkeypatch.setenv('XRF_BLANKS_SEED', '20261125')
    for fn in ('picks.json', 'picks_blanks.json'):
        shutil.copy(os.path.join(PICKS, fn), str(tmp_path / fn))
    argv = ['--bench', 'blanks', '--stage', stage, '--out', str(tmp_path), '--jobs', '1'] + list(extra)
    if stop:
        with pytest.raises(_Recorded):
            xt.main(argv)
    else:
        xt.main(argv)
    return calls


def _blanks_arg(argv):
    return argv[argv.index('--blanks') + 1] if '--blanks' in argv else None


@pytest.mark.parametrize('stage', ['test', 'line', 'probe', 'probe2', 'series', 'series_line'])
def test_a_blanks_stage_passes_the_asked_for_blanks(tmp_path, monkeypatch, stage):
    calls = _blank_calls(tmp_path, monkeypatch, stage, ['--blanks', 'E10-k'])
    assert len(calls) == 1 and _blanks_arg(calls[0]) == 'E10-k'


@pytest.mark.parametrize('stage', ['test', 'line', 'probe', 'probe2', 'series', 'series_line'])
def test_without_blanks_a_blanks_stage_passes_no_blanks(tmp_path, monkeypatch, stage):
    calls = _blank_calls(tmp_path, monkeypatch, stage)
    assert len(calls) == 1 and '--blanks' not in calls[0]


def test_the_tune_stage_passes_its_blanks_that_were_asked_for_in_its_own_order(tmp_path, monkeypatch):
    calls = _blank_calls(tmp_path, monkeypatch, 'tune', ['--blanks', 'E10-k', '--seed-index', 'filtered'],
                         stop=True)
    assert _blanks_arg(calls[0]) == 'E10-k'
    assert calls[0][calls[0].index('--seed-index') + 1] == 'filtered'
    calls = _blank_calls(tmp_path, monkeypatch, 'tune', ['--blanks', 'E6.1-a,E10-k,E10-f'], stop=True)
    assert _blanks_arg(calls[0]) == 'E10-k,E6.1-a'


def test_without_blanks_the_tune_stage_passes_all_its_blanks(tmp_path, monkeypatch):
    calls = _blank_calls(tmp_path, monkeypatch, 'tune', stop=True)
    assert _blanks_arg(calls[0]) == ','.join(xt.TUNE_BLANKS)


def test_the_tune_stage_refuses_blanks_it_never_tunes_on(tmp_path, monkeypatch, capsys):
    with pytest.raises(SystemExit) as e:
        _blank_calls(tmp_path, monkeypatch, 'tune', ['--blanks', 'E10-f'])
    assert e.value.code != 0
    err = capsys.readouterr().err
    assert 'E10-f' in err and 'E10-k' in err


def test_blanks_is_refused_on_the_synthetic_bench(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(xs, 'main', lambda argv: pytest.fail('ran the synthetic bench'))
    with pytest.raises(SystemExit) as e:
        xt.main(['--stage', 'probe', '--out', str(tmp_path), '--blanks', 'E10-k'])
    assert e.value.code != 0 and '--blanks' in capsys.readouterr().err
