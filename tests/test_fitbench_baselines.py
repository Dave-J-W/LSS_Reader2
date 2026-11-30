"""The committed post-change baselines (docs/studies/fitbench/baselines/<run>/): every run with ``changed_since``
has one, holding exactly the methods of its changed engines and covering exactly the committed rows of those
methods. These tests read the real committed folder: they must not use test_fitbench_runner.py's autouse fixture
that points the runner at an empty baselines folder, and the first test checks that nothing does."""
import csv
import json

import pytest

from fitbench import ROOT, runner
from fitbench.runs import RUNS

COMMITTED = 'docs/studies/fitbench/baselines'
CHANGED = [r for r in RUNS if r.changed_since]


def _keys(path, keys, methods):
    """The rows' keys (condition or series, method, and a count for a repeated key) of ``methods``."""
    with open(path, encoding='utf-8', newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['method'] in methods]
    return set(runner._keyed(rows, keys))


def test_these_tests_read_the_committed_baselines():
    assert runner.BASELINES == COMMITTED
    assert runner.baseline_folder(CHANGED[0]) == ROOT / COMMITTED / CHANGED[0].id
    assert CHANGED


@pytest.mark.parametrize('run', CHANGED, ids=[r.id for r in CHANGED])
def test_a_committed_baseline_holds_the_changed_engines_methods_and_every_committed_row(run):
    folder = ROOT / COMMITTED / run.id
    assert (folder / runner.BASELINE_JSON).is_file(), '%s has changed_since but no committed baseline' % run.id
    meta = json.loads((folder / runner.BASELINE_JSON).read_text(encoding='utf-8'))
    methods = runner.baseline_methods(run)
    assert meta['run'] == run.id
    assert meta['engines'] == sorted(runner.changed_engines(run))
    assert meta['methods'] == methods
    for name in runner.SCORE_FILES:
        committed = ROOT / run.folder / name
        mine = folder / name
        if not committed.exists():
            assert not mine.exists(), (run.id, name)
            continue
        assert mine.exists(), (run.id, name)
        keys = runner.KEYS[name]
        assert _keys(mine, keys, set(methods)) == _keys(committed, keys, set(methods)), (run.id, name)
        with open(mine, encoding='utf-8', newline='') as f:
            assert {r['method'] for r in csv.DictReader(f)} <= set(methods), (run.id, name)


@pytest.mark.parametrize('run', CHANGED, ids=[r.id for r in CHANGED])
def test_a_committed_baseline_says_how_far_it_moved_and_keeps_no_long_versions(run):
    folder = ROOT / COMMITTED / run.id
    meta = json.loads((folder / runner.BASELINE_JSON).read_text(encoding='utf-8'))
    summary, moves = runner.versus_committed(run)
    assert meta['versus_committed'] == summary, '%s: versus_committed is stale' % run.id
    with open(folder / runner.MOVES, encoding='utf-8', newline='') as f:
        listed = len(list(csv.DictReader(f)))
    assert listed == summary['moved_over_50_percent'] + summary['number_appeared_or_vanished'] == len(moves)
    env = meta['environment']
    assert ' ' not in env['python'] and env['python'].count('.') == 2
    assert env['platform'].count('-') == 1
    # build hashes only when recorded at the baseline's own making (the ones made at acc0890 predate them)
    for name in ('numpy-build', 'scipy-build'):
        assert name not in env or len(env[name]) == 64, (run.id, name)
