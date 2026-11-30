"""The results table, with each condition mapped to the condition axes' levels (fitbench phase 2, task 4)."""
import csv

import pytest

from fitbench import ROOT
from fitbench.registry import default_registry


@pytest.fixture(scope='module')
def reg():
    return default_registry()


@pytest.fixture(scope='module')
def rows(reg):
    from fitbench import results
    return results.table(reg)


def _conditions(reg, run_id):
    run = reg.by_id('runs', run_id)
    with open(ROOT / run.folder / 'conditions.csv', encoding='utf-8', newline='') as f:
        return run, {r['condition']: r for r in csv.DictReader(f)}


def test_rows_for_every_public_run(reg, rows):
    have = {r['run'] for r in rows}
    for run in reg.runs:
        if not run.private:
            assert run.id in have, run.id


def test_row_keys(reg, rows):
    from fitbench import results
    keys = ['run', 'study', 'source', 'experiment', 'condition'] + [a.id for a in reg.axes] + \
           ['method', 'score', 'value']
    assert results.KEYS == keys
    assert all(list(r) == keys for r in rows[:50])
    levels = {a.id: {lv.id for lv in a.levels} | {'unknown'} for a in reg.axes}
    from fitbench.registry import SCORES
    for r in rows:
        assert r['score'] in SCORES
        for a, ok in levels.items():
            assert r[a] in ok, (r, a)


def test_a_known_value(reg, rows):
    with open(ROOT / reg.by_id('runs', 'shootout_run').folder / 'scores.csv', encoding='utf-8', newline='') as f:
        want = [r['bias'] for r in csv.DictReader(f) if r['condition'] == 'hard' and r['method'] == 'xeray']
    got = [r['value'] for r in rows if (r['run'], r['condition'], r['method'], r['score']) ==
           ('shootout_run', 'hard', 'xeray', 'bias')]
    assert len(want) == 1 and got == want
    one = [r for r in rows if (r['run'], r['condition'], r['method'], r['score']) ==
           ('shootout_run', 'hard', 'xeray', 'bias')][0]
    assert (one['source'], one['experiment']) == ('synthetic', 'single_spectrum')


def test_files_map_to_experiments(rows):
    seen = {(r['run'], r['experiment'], r['score']) for r in rows}
    assert ('shootout_run', 'xfntr', 'worst_point') in seen
    assert ('blanks_run', 'detection_limit', 'false_signal') in seen
    assert ('blanks_run', 'single_spectrum', 'precision') in seen


def test_signal_levels(reg):
    from fitbench.levels import levels
    run, conds = _conditions(reg, 'shootout_run')
    assert levels(run, conds['counts_30'])['signal'] == 'low'
    assert levels(run, conds['counts_100'])['signal'] == 'mid'
    assert levels(run, conds['clean'])['signal'] == 'high'
    assert levels(run, conds['hard'])['signal'] == 'mid'
    run, conds = _conditions(reg, 'blanks_run')
    assert levels(run, conds['E10-k|Zn K|1000|0.1'])['signal'] == 'mid'      # 100 photons


def test_other_levels(reg):
    from fitbench.levels import levels
    run, conds = _conditions(reg, 'shootout_run')
    assert levels(run, conds['single'])['series'] == 'single'
    assert levels(run, conds['hard'])['series'] == 'stable'
    assert levels(run, conds['offset_-0.02'])['calibration'] == 'offset_error'
    assert levels(run, conds['gain_+0.003'])['calibration'] == 'gain_error'
    assert levels(run, conds['fe_by_mn'])['neighbours'] == 'overlapping'
    assert levels(run, conds['er_L_10keV'])['family_lines'] == 'family_in_window'
    assert levels(run, conds['smooth'])['detector'] == 'gaussian'
    assert levels(run, conds['hard'])['detector'] == 'tailed'
    # a level the row cannot tell is unknown, never guessed
    assert levels(run, {})['signal'] == 'unknown'


def test_scatter_proximity():
    from fitbench.levels import scatter_proximity
    # Compton of a 10 keV beam at 90 degrees: 10 / (1 + 10/511) = 9.808 keV
    assert scatter_proximity({'line_kev': '8.63', 'beam_kev': '10', 'fwhm_kev': '0.18'}) == 'far'
    assert scatter_proximity({'line_kev': '9.3', 'beam_kev': '10', 'fwhm_kev': '0.18'}) == 'near'
    assert scatter_proximity({'line_kev': '9.7', 'beam_kev': '10', 'fwhm_kev': '0.18'}) == 'under'
    assert scatter_proximity({'line_kev': '9.7'}) == 'unknown'


def test_committed_pages_are_current(tmp_path):
    from fitbench import render
    render.main(['--out', str(tmp_path)])
    for name in ('catalog.md', 'gaps.csv'):            # results.csv is made locally and git-ignored (24 MB)
        committed = ROOT / 'docs' / 'studies' / 'fitbench' / name
        assert committed.exists(), name
        lf = lambda b: b.replace(b'\r\n', b'\n')         # a Windows checkout may hold CRLF; git stores LF
        assert lf(committed.read_bytes()) == lf((tmp_path / name).read_bytes()), \
            '%s is stale: run python -m fitbench.render' % name
