"""Robust scores from the per-spectrum estimates (``--robust``, fitbench
phase 3 task 3): ``robust.csv`` beside ``scores.csv``, and every other output
the same with or without it. Only the reader's methods run here (no PyMca,
scikit-beam or Larch needed)."""
import csv
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_blanks as xb          # noqa: E402
import xrf_shootout as xs        # noqa: E402


def _read(path):
    with open(path, encoding='utf-8', newline='') as f:
        rd = csv.DictReader(f)
        return rd.fieldnames, list(rd)


def _rows(name, method, values, truth=100.0):
    """Estimate rows as the tools make them: (name, rep, spectrum, method, estimate, error, truth, seconds)."""
    return [(name, 0, i, method, e, s, truth, 0.01) for i, (e, s) in enumerate(values)]


def test_robust_score_by_hand():
    # k = 2: the calibrated estimates are 100, 110, 90, 130, 95 and the errors 10 each
    vals = [(200, 20), (220, 20), (180, 20), (260, 20), (190, 20), (None, None), (float('nan'), 20)]
    ks = {'c': {'m': (2.0, 0.0)}}
    (r,) = xs.robust_score(_rows('c', 'm', vals), ks, {'c': None}, ['m'])
    assert tuple(r) == xs.ROBUST_COLUMNS
    assert r['n'] == 7 and r['failed'] == 2                    # refusals and failures counted, not in the medians
    assert r['median_rel'] == pytest.approx(0.0)               # rel: 0, .1, -.1, .3, -.05
    assert r['median_pull'] == pytest.approx(0.0)              # pulls: 0, 1, -1, 3, -0.5
    assert r['robust_pull_sd'] == pytest.approx(1.4826 * 1.0)  # |pull - 0|: 0, 1, 1, 3, 0.5 -> median 1
    assert r['coverage_68'] == pytest.approx(4 / 5)            # |pull| <= 1 for all but the 3


def test_robust_score_leaves_blank_what_it_cannot_say():
    ks = {'c': {'m': (1.0, 0.0)}}
    no_err = _rows('c', 'm', [(100, None), (105, None), (95, None)])
    (r,) = xs.robust_score(no_err, ks, {'c': None}, ['m'])
    assert r['median_rel'] == pytest.approx(0.0)
    assert r['median_pull'] is None and r['robust_pull_sd'] is None and r['coverage_68'] is None
    (r,) = xs.robust_score(_rows('c', 'm', [(100, 10), (None, None)]), ks, {'c': None}, ['m'])
    assert (r['n'], r['failed'], r['median_rel']) == (2, 1, None)        # fewer than 3 fitted spectra
    (r,) = xs.robust_score(_rows('c', 'm', [(3, 1)] * 5, truth=0.0), ks, {'c': None}, ['m'], truth_known=False)
    assert (r['n'], r['failed']) == (5, 0)
    assert all(r[c] is None for c in xs.ROBUST_COLUMNS[4:])
    (r,) = xs.robust_score(_rows('c', 'm', [(100, 10)] * 5), {'c': {'m': (math.nan, 0.0)}}, {'c': None}, ['m'])
    assert r['median_rel'] is None                                       # no usable k


TIMING = ('sec_per_spectrum', 'seconds')      # wall clock: differs between any two runs (fitbench.runner.TIMING)


def _same(a, b, name):
    """The same columns, and the same values in every field but the wall-clock ones."""
    fa, ra = _read(os.path.join(a, name))
    fb, rb = _read(os.path.join(b, name))
    assert fa == fb, name
    strip = [[{k: v for k, v in r.items() if k not in TIMING} for r in rows] for rows in (ra, rb)]
    assert len(ra) == len(rb) and strip[0] == strip[1], name


def test_shootout_robust_adds_a_file_and_changes_nothing_else(tmp_path):
    base = ['--conditions', 'clean,counts_100,xfntr_smooth', '--methods', 'window,p1', '--replicates', '2',
            '--series-replicates', '2', '--jobs', '2']
    plain, rob = str(tmp_path / 'plain'), str(tmp_path / 'robust')
    xs.main(['--out', plain] + base)
    xs.main(['--out', rob] + base + ['--robust'])
    assert not os.path.exists(os.path.join(plain, 'robust.csv'))
    for name in ('scores.csv', 'series_scores.csv', 'series.csv', 'conditions.csv', 'calibration.csv'):
        _same(plain, rob, name)
    cols, rows = _read(os.path.join(rob, 'robust.csv'))
    assert tuple(cols) == xs.ROBUST_COLUMNS
    assert [(r['condition'], r['method']) for r in rows] == [(c, m) for c in ('clean', 'counts_100')
                                                             for m in ('window', 'p1')]
    _, scores = _read(os.path.join(rob, 'scores.csv'))
    n = {(r['condition'], r['method']): (r['n'], r['failed']) for r in scores}
    for r in rows:
        assert (r['n'], r['failed']) == n[r['condition'], r['method']]
        assert r['median_rel'] != '' and 0 <= float(r['coverage_68']) <= 1 and float(r['robust_pull_sd']) > 0


def test_blanks_robust_adds_a_file_and_changes_nothing_else(tmp_path):
    base = ['--blanks', 'E9.2-a', '--methods', 'window,p1', '--replicates', '2', '--jobs', '2']
    plain, rob = str(tmp_path / 'plain'), str(tmp_path / 'robust')
    xb.main(['--out', plain] + base)
    xb.main(['--out', rob] + base + ['--robust'])
    assert not os.path.exists(os.path.join(plain, 'robust.csv'))
    for name in ('scores.csv', 'zero.csv', 'conditions.csv', 'calibration.csv'):
        _same(plain, rob, name)
    cols, rows = _read(os.path.join(rob, 'robust.csv'))
    assert tuple(cols) == xs.ROBUST_COLUMNS
    design = list(xb.design(('E9.2-a',)))
    assert [(r['condition'], r['method']) for r in rows] == [(c, m) for c in design for m in ('window', 'p1')]
    zero = [r for r in rows if r['condition'].endswith('|0')]
    assert zero and len(zero) < len(rows)
    for r in zero:                                   # no line: no truth, so n and failed only
        assert int(r['n']) == 20 and r['failed'] != ''
        assert all(r[c] == '' for c in xs.ROBUST_COLUMNS[4:])
    for r in rows:
        if r not in zero:
            assert r['median_rel'] != '' and r['coverage_68'] != ''


def _series_rows(name, method, ratios, errors, truth):
    """XFNTR rows as run_series makes them: (name, rep, point, method, estimate, error, truth, qz)."""
    out = []
    for rep, (rr, ee) in enumerate(zip(ratios, errors)):
        for k, (q, e, t) in enumerate(zip(rr, ee, truth)):
            out.append((name, rep, k, method, None if q is None else q * t, None if e is None else e * t, t, 0.01 * k))
    return out


class _Curve:
    def __init__(self, n):
        self.qz = [0.01 * k for k in range(n)]


def test_series_robust_by_hand():
    # two strong points (truth 200, 400) and a weak one (50, left out); the scale is 2 (both strong points'
    # mean ratio 2, equal weights), so each pull is (ratio - 2) / error
    truth = [50.0, 200.0, 400.0]
    ratios = [[9.0, 2.2, 1.8], [9.0, 1.8, 2.2], [9.0, 2.0, 2.0], [9.0, 2.0, 2.0]]
    errors = [[0.1, 0.2, 0.2]] * 4
    (r,) = xs.series_robust(_series_rows('s', 'm', ratios, errors, truth), {'s': _Curve(3)}, ['m'])
    assert tuple(r) == xs.SERIES_ROBUST_COLUMNS
    pulls = [1.0, -1.0, -1.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    assert (r['reps'], r['n_pull']) == (4, 8)
    assert r['pull_mean'] == pytest.approx(0.0, abs=1e-12)
    m = sum(pulls) / 8
    assert r['pull_sd'] == pytest.approx(math.sqrt(sum((p - m) ** 2 for p in pulls) / 7))
    assert r['median_pull'] == pytest.approx(0.0, abs=1e-12)
    assert r['robust_pull_sd'] == pytest.approx(1.4826 * 0.5)    # |pull|: four 0 and four 1, median 0.5
    # a point with a number but no error: no pulls (as robust.csv); a failed point is left out of them
    errors_none = [[0.1, 0.2, 0.2]] * 3 + [[0.1, None, 0.2]]
    (r,) = xs.series_robust(_series_rows('s', 'm', ratios, errors_none, truth), {'s': _Curve(3)}, ['m'])
    assert r['n_pull'] == 0 and r['pull_sd'] is None and r['robust_pull_sd'] is None
    failed = [rr[:] for rr in ratios]
    failed[0][1] = None
    (r,) = xs.series_robust(_series_rows('s', 'm', failed, errors, truth), {'s': _Curve(3)}, ['m'])
    assert r['n_pull'] == 7 and r['pull_sd'] is not None


def test_shootout_robust_writes_the_curves_pulls_and_leaves_the_curves_files_byte_identical(tmp_path):
    base = ['--conditions', 'xfntr_smooth', '--methods', 'window,p1', '--series-replicates', '3', '--jobs', '2',
            '--design', 'series']
    plain, rob = str(tmp_path / 'plain'), str(tmp_path / 'robust')
    xs.main(['--out', plain] + base)
    xs.main(['--out', rob] + base + ['--robust'])
    assert not os.path.exists(os.path.join(plain, 'series_robust.csv'))
    for name in ('series_scores.csv', 'series.csv'):     # no wall clock in them: every byte
        with open(os.path.join(plain, name), 'rb') as f:
            a = f.read()
        with open(os.path.join(rob, name), 'rb') as f:
            assert f.read() == a, name
    _same(plain, rob, 'calibration.csv')                # the same but its seconds
    assert sorted(os.listdir(rob)) == sorted(os.listdir(plain) + ['series_robust.csv'])
    cols, rows = _read(os.path.join(rob, 'series_robust.csv'))
    assert tuple(cols) == xs.SERIES_ROBUST_COLUMNS
    assert [(r['series'], r['method']) for r in rows] == [('xfntr_smooth', 'window'), ('xfntr_smooth', 'p1')]
    _, curve = _read(os.path.join(rob, 'series.csv'))
    strong = sum(float(p['truth']) >= 100 for p in curve if p['method'] == 'window')
    for r in rows:
        assert r['reps'] == '3' and 0 < int(r['n_pull']) <= 3 * strong
        assert float(r['pull_sd']) > 0 and float(r['robust_pull_sd']) >= 0
