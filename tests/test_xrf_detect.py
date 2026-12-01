"""The detection limit (tests/tools/xrf_detect.py, fitbench phase 5, task 2): false alarms, calibrated
p-values and detection power. The reader's methods and stubs only (numpy and scipy)."""
import filecmp
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_blanks as xb          # noqa: E402
import xrf_detect as xd          # noqa: E402
import xrf_shootout as xs        # noqa: E402


def _rows(z_bare, z_line, err=1.0):
    """Rows as run_group gives them, one condition 'c' and method 'm': estimates z x err with error err."""
    rows = [('c', 0, i, 0, 'm', None if z is None else z * err, err, 0.0) for i, z in enumerate(z_bare)]
    for n, zs in z_line.items():
        rows += [('c', n, i, 0, 'm', None if z is None else z * err, err, 0.0) for i, z in enumerate(zs)]
    return rows


class _G:
    bench = 'synthetic'
    info = dict(base='c', target='Zn K')


def _score(rows):
    return xd.score(rows, {'c': _G()}, ['m'])[0]


def test_honest_gaussian_errors_give_calibrated_p_values():
    """A stub method with N(0, 1) estimates and error 1 on pure noise: 5 % and 1 % false alarms, a small KS
    distance, z of mean 0 and SD 1; the empirical threshold is the stated one."""
    rng = np.random.default_rng(1)
    n = 20000
    r = _score(_rows(rng.normal(0, 1, n), {k: rng.normal(0, 1, 100) for k in xd.PHOTONS}, err=3.0))
    assert r['n'] == n and r['failed'] == 0
    assert r['false_alarm_05'] == pytest.approx(0.05, abs=4 * r['false_alarm_05_se'])
    assert r['false_alarm_01'] == pytest.approx(0.01, abs=4 * r['false_alarm_01_se'])
    assert r['ks_distance'] < 1.63 / math.sqrt(n)              # the KS test's 1 % critical value
    assert r['z_mean'] == pytest.approx(0, abs=0.04) and r['z_sd'] == pytest.approx(1, abs=0.03)
    assert r['z_threshold'] == pytest.approx(xd.STATED_Z, abs=0.05)


def test_overconfident_errors_are_seen():
    """Errors half the true spread: the false alarm at the stated 5 % is far above 5 %, the KS distance large,
    and the empirical threshold near 2 x 1.645."""
    rng = np.random.default_rng(2)
    r = _score(_rows(rng.normal(0, 2, 5000), {k: rng.normal(0, 2, 50) for k in xd.PHOTONS}))
    assert r['false_alarm_05'] > 0.15 and r['ks_distance'] > 0.1
    assert r['z_threshold'] == pytest.approx(2 * xd.STATED_Z, rel=0.1)


def test_detection_power_rises_with_photons_on_a_stub():
    rng = np.random.default_rng(3)
    line = {k: rng.normal(math.sqrt(k) / 3, 1, 2000) for k in xd.PHOTONS}    # z grows as sqrt(photons)
    r = _score(_rows(rng.normal(0, 1, 2000), line))
    for kind in ('stated', 'empirical'):
        p = [r['power_%s_%d' % (kind, k)] for k in xd.PHOTONS]
        assert all(a < b for a, b in zip(p, p[1:])), (kind, p)
    assert r['power_stated_300'] > 0.99


def test_a_refusal_is_a_non_detection():
    """Half the spectra refused (no number), at no line and with a strong line: they count in n and failed, as
    p = 1 under no line and as missed lines; never dropped."""
    rng = np.random.default_rng(4)
    bare = [None if i % 2 else z for i, z in enumerate(rng.normal(0, 1, 4000))]
    line = {k: [None if i % 2 else 50.0 for i in range(400)] for k in xd.PHOTONS}
    r = _score(_rows(bare, line))
    assert r['n'] == 4000 and r['failed'] == 2000
    assert r['false_alarm_05'] == pytest.approx(0.025, abs=0.01)    # half of 5 %
    assert r['ks_distance'] > 0.45                                     # half the p-values sit at 1
    assert r['failed_300'] == 200
    assert r['power_stated_300'] == pytest.approx(0.5) and r['power_empirical_300'] == pytest.approx(0.5)
    # no error, or a zero or infinite one, is a non-detection too
    assert xd.zscore(3.0, None) is None and xd.zscore(3.0, 0.0) is None and xd.zscore(math.nan, 1.0) is None
    assert xd.p_value(None) == 1.0


def test_the_empirical_threshold_gives_at_most_5_percent():
    z = list(np.arange(100.0))
    t = xd.threshold(z)
    assert sum(v > t for v in z) == 5
    assert xd.threshold([None] * 99 + [1.0]) == -math.inf             # refuses 99 %: its refusal is its test


def test_a_method_that_refuses_everything_detects_nothing(monkeypatch):
    """Through the runner: a stub that never gives a number has no false alarms and no power, every spectrum
    counted."""
    monkeypatch.setattr(xd.xt, 'run_method', lambda m, cond, spectra, counts: [None] * len(counts))
    g, ci = xd.design('synthetic', ['smooth'])
    rows = xd.run_group(('smooth', g['smooth'], ['stub'], range(2), ci['smooth'], xs.COMMITTED_SEED))
    r = xd.score(rows, g, ['stub'])[0]
    assert r['n'] == 20 and r['failed'] == 20 and r['false_alarm_05'] == 0
    assert all(r['power_stated_%d' % k] == 0 and r['failed_%d' % k] == 20 for k in xd.PHOTONS)


def test_the_levels_share_the_bare_draw_and_add_the_line():
    """Each level is the bare series plus a Poisson draw of the line alone, whose mean is the line's expected
    counts; the synthetic line's family photons are the level's."""
    from synthetic import mca_more as mm
    g, ci = xd.design('synthetic', ['hard'])
    g = g['hard']
    d = xd.draw(g, ci['hard'], 0, xs.COMMITTED_SEED)
    for n in xd.PHOTONS:
        extra = np.array(d[n]) - np.array(d[0])
        assert np.all(extra >= 0)
        assert extra.sum() / xd.SERIES == pytest.approx(g.levels[n][2].sum(), rel=4 / math.sqrt(n * xd.SERIES))
        assert mm.family_photons(g.levels[n][1], 'Zn K') == pytest.approx(n, rel=1e-6)
    assert g.levels[0][0] == xs.conditions()['hard']          # the methods are told the shootout's own condition


def test_the_blanks_levels_are_xrf_blanks_conditions():
    g, ci = xd.design('blanks', blanks=('E9.2-a',), backgrounds=(1000,))
    assert list(g) == ['E9.2-a|Cu K|1000', 'E9.2-a|Ni K|1000']
    full, cif = xd.design('blanks', blanks=xb.CLEAN)
    assert all(ci[n] == cif[n] for n in g)                   # a slice is seeded as the full run
    one = g['E9.2-a|Ni K|1000']
    assert one.levels[0][0].thinning == pytest.approx(one.info['p'])
    assert one.levels[300][0].lines == {'Ni K': pytest.approx(300.0)}
    d = xd.draw(one, ci['E9.2-a|Ni K|1000'], 0)
    lo, hi = one.levels[0][0].box_range()
    e = one.levels[0][1].energy
    box = (e >= lo) & (e <= hi)
    assert np.mean([s[box].sum() for s in d[0]]) == pytest.approx(1000, rel=0.1)


def _run(out, jobs):
    xd.main(['--out', str(out), '--methods', 'p1p3,p1p3+credible', '--replicates', '2', '--jobs', str(jobs),
             '--conditions', 'hard_low'])


def test_outputs_are_deterministic(tmp_path, monkeypatch):
    monkeypatch.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _run(tmp_path / 'a', 1)
    _run(tmp_path / 'b', 2)
    for f in ('detect_scores.csv', 'conditions.csv'):
        assert filecmp.cmp(tmp_path / 'a' / f, tmp_path / 'b' / f, shallow=False), f
    import csv
    with open(tmp_path / 'a' / 'detect_scores.csv', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    assert [r['method'] for r in rows] == ['p1p3', 'p1p3+credible']
    assert all(int(r['n']) == 20 and int(r['n_300']) == 20 and int(r['replicates']) == 2 for r in rows)
    p1p3 = rows[0]
    assert float(p1p3['power_stated_300']) > float(p1p3['power_stated_10'])     # a real fit: more photons, more found


def test_the_standard_error_is_over_replicates():
    """A series refused whole is one event, not ten: the error over replicates is about sqrt(10) x the binomial
    one when the hits come in whole series."""
    hits = [r % 2 == 0 for r in range(40) for _ in range(10)]
    reps = [r for r in range(40) for _ in range(10)]
    f, se = xd._frac(hits, reps)
    f0, se0 = xd._frac(hits)
    assert f == f0 == 0.5
    assert se / se0 == pytest.approx(math.sqrt(10), rel=0.05)


def test_the_ks_distances_standard_error_is_a_bootstrap_over_replicates():
    """ks_distance_se: 200 resamples of whole series, with replacement, from the tool's own seed. On 200 runs of
    20 calibrated series of 10 (each series with a shared offset of SD 0.3, as a shared fit gives), the mean
    bootstrap SE is near the KS distance's own spread over the runs (measured: 0.028 against 0.022; the old
    bound 0.5 / sqrt(20) = 0.11 was 4 to 5 times too large). Deterministic, and NaN with one replicate."""
    rng = np.random.default_rng(7)
    reps = list(np.repeat(np.arange(20), 10))
    ks, se = [], []
    for _ in range(200):
        z = (rng.normal(0, 0.3, (20, 1)) + rng.normal(0, 1, (20, 10))).ravel()
        p = [xd.p_value(v) for v in z]
        ks.append(xd.ks_uniform(p))
        se.append(xd.ks_bootstrap_se(p, reps))
    assert 0.7 < np.mean(se) / np.std(ks) < 1.6
    assert np.mean(se) < 0.5 * 0.5 / math.sqrt(20)
    assert xd.ks_bootstrap_se(p, reps) == xd.ks_bootstrap_se(p, reps)
    assert math.isnan(xd.ks_bootstrap_se(p, [0] * len(p))) and math.isnan(xd.ks_bootstrap_se(p, None))
    last = z
    rows = [('c', 0, r, i % 10, 'm', v, 1.0, 0.0) for i, (r, v) in enumerate(zip(reps, last))]
    rows += [('c', n, r, i % 10, 'm', v, 1.0, 0.0) for n in xd.PHOTONS for i, (r, v) in enumerate(zip(reps, last))]
    got = _score(rows)
    assert got['replicates'] == 20 and math.isfinite(got['ks_distance_se'])
