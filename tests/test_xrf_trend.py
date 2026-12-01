"""The burn-test series and its rate scorer (tests/tools/xrf_trend.py; fitbench phase 5, task 1). The reader's
methods only, so numpy and scipy are enough."""
import csv
import math
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_shootout as xs                # noqa: E402
import xrf_trend as tr                   # noqa: E402
import xrf_tune as xt                    # noqa: E402
from synthetic import mca_more as mm     # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def test_the_scorer_by_hand():
    """Exact N(t) with Poisson errors: the true rate, pull 0, the straight line on the exponential's. A missing
    point is left out and counted; an estimate <= 0 is kept. A series whose points do not all state a finite,
    positive error is fitted with equal weights: a rate, its SE from the residuals, no chi^2."""
    t = np.arange(10.0)
    n = 500 * np.exp(-t / 7.0)
    f = tr.fit_series(t, list(n), list(np.sqrt(n)))
    assert f['failed'] == 0 and f['used'] == 10 and f['weighted'] is True
    assert f['rate'] == pytest.approx(1 / 7.0, rel=1e-9)
    assert f['chi2_dof'] == pytest.approx(0.0, abs=1e-12)
    se = math.sqrt(1 / np.sum(n * (t - np.sum(n * t) / np.sum(n)) ** 2))     # 1 / sum w (t - t_w)^2, w = N
    assert f['se'] == pytest.approx(se, rel=1e-6)
    assert np.sign(f['line_slope']) == np.sign(f['exp_line_slope']) == -1
    assert f['line_slope'] == pytest.approx(f['exp_line_slope'], rel=1e-6)
    est, err = list(n), list(np.sqrt(n))
    est[2] = None
    g = tr.fit_series(t, est, err)
    assert g['failed'] == 1 and g['used'] == 9 and g['weighted'] and g['rate'] == pytest.approx(1 / 7.0, rel=1e-9)
    err[5], err[7] = 0.0, None                          # no stated error at two points: the series is unweighted
    g = tr.fit_series(t, est, err)
    assert g['failed'] == 1 and g['used'] == 9 and g['weighted'] is False and g['chi2_dof'] is None
    assert g['rate'] == pytest.approx(1 / 7.0, rel=1e-9)
    est, err = list(n), list(np.sqrt(n))
    est[9], est[8] = -3.0, 0.0                          # kept: no cut at 0
    h = tr.fit_series(t, est, err)
    assert h['failed'] == 0 and h['used'] == 10 and h['chi2_dof'] > 0
    assert tr.fit_series(t, [1.0, 2.0] + [None] * 8, [1.0] * 10) == dict(used=2, failed=8)
    noerr = tr.fit_series(t, list(n), [None] * 10)      # no errors: a rate, unweighted
    assert noerr['failed'] == 0 and noerr['weighted'] is False and noerr['rate'] == pytest.approx(1 / 7.0, rel=1e-9)


def test_an_unweighted_series_se_is_from_its_residuals():
    """Equal weights: the rate's SE is the covariance of the unit-weight fit scaled by the residuals' mean
    square, so over many series it matches the rates' own spread (Gaussian noise of SD 10 on 500 exp(-t/7))."""
    rng = np.random.default_rng(3)
    t = np.arange(10.0)
    n = 500 * np.exp(-t / 7.0)
    rates, ses = [], []
    for _ in range(1000):
        f = tr.fit_series(t, list(n + rng.normal(0, 10, 10)), [None] * 10)
        assert f['weighted'] is False
        rates.append(f['rate'])
        ses.append(f['se'])
    assert np.mean(ses) == pytest.approx(np.std(rates), rel=0.1)


def test_an_unconverged_fit_is_no_fit():
    """fit_exponential gives None unless its convergence test was met: one Levenberg-Marquardt step on a series
    with an outlier does not meet it. A step that overflows warns nothing."""
    import warnings
    t = np.arange(10.0)
    n = 500 * np.exp(-t / 7.0)
    e = n.copy()
    e[3] = 1e6
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert tr.fit_exponential(t, e, np.sqrt(n), iterations=1) is None
        e[3] = 1e4
        assert tr.fit_exponential(t, e, np.sqrt(n), iterations=1) is None
        assert tr.fit_exponential(t, e, np.sqrt(n)) is not None


def test_the_rate_is_unbiased_for_an_unbiased_estimate_with_exact_errors():
    """The review's case (hard|tau1x's counts: 880 line photons on 7231 background in the box): Gaussian
    estimates about N(t) with their exact errors. The log fit weighted by (estimate / error)^2 gave -5.9 %; the
    nonlinear fit's weights do not depend on the estimate where the stated error does not, as here (+0.1 % +-
    0.3 % on 4000 series). With the error √(observed counts) they do: +4.4 % at N0 = 30 (xrf_trend's docstring)."""
    rng = np.random.default_rng(5)
    t = np.arange(10.0)
    n = 880 * np.exp(-t / 10)
    s = np.sqrt(n + 7231)
    rel, pull = [], []
    for _ in range(1000):
        f = tr.fit_series(t, list(n + rng.normal(0, 1, 10) * s), list(s))
        rel.append(f['rate'] * 10 - 1)
        pull.append((f['rate'] - 0.1) / f['se'])
    rel = np.array(rel)
    assert abs(rel.mean()) < 3 * rel.std() / math.sqrt(len(rel)) + 0.005
    assert 0.9 < np.std(pull) < 1.1


def test_score_counts_failures_and_leaves_blank_what_it_cannot_say():
    tc = tr.synthetic_cond('clean', 1)
    n = tc.photons()
    rows = []
    for rep in range(3):
        for k in range(tc.points):
            v = n[k] * (1 + 0.01 * (rep - 1))
            rows.append(('c', rep, k, 'm', v, math.sqrt(v), 0.0))
            rows.append(('c', rep, k, 'noerr', v, None, 0.0))
            rows.append(('c', rep, k, 'dead', None if k > 1 else v, math.sqrt(v), 0.0))
    got = {r['method']: r for r in tr.score(rows, {'c': tc}, ['m', 'noerr', 'dead'])}
    assert all(tuple(r) == tr.COLUMNS for r in got.values())
    m = got['m']
    assert m['n_series'] == 3 and m['failed_points'] == 0 and m['failed_series'] == 0
    assert m['rate_bias'] == pytest.approx(0.0, abs=1e-9) and m['rate_pull_sd'] == pytest.approx(0.0, abs=1e-5)
    assert m['line_sign_agree'] == 1.0
    no = got['noerr']                     # no stated error: fitted unweighted, a rate but no pull
    assert no['failed_points'] == 0 and no['failed_series'] == 0 and no['unweighted_series'] == 3
    assert no['rate_bias'] == pytest.approx(0.0, abs=1e-9) and no['rate_sd'] == pytest.approx(0.0, abs=1e-9)
    assert no['n_pull'] == 0 and no['rate_pull_sd'] is None and no['chi2_dof_median'] is None
    assert m['unweighted_series'] == 0
    d = got['dead']
    assert d['failed_points'] == 3 * (tc.points - 2) and d['failed_series'] == 3 and d['rate_bias'] is None


@pytest.mark.parametrize('method', ['p1', 'p1p3'])
def test_a_noise_free_series_gives_the_true_rate(method):
    """The expected counts of the clean line, decaying with tau = the series length: the reader's line fit,
    through xrf_tune.run_method, gives 1 / tau; the truth (the family's photons) decays exactly so."""
    tc = tr.synthetic_cond('clean', 1)
    spectra = tc.spectra()
    truth = np.array([mm.family_photons(s, tc.cond.target) for s in spectra])
    assert np.allclose(np.diff(np.log(truth)), -1 / tc.tau, rtol=1e-12)
    r = xt.run_method(method, tc.cond, spectra, [s.expected.copy() for s in spectra])
    f = tr.fit_series(tc.times, [v[0] for v in r], [v[1] for v in r])
    assert f['rate'] == pytest.approx(tc.rate, rel=1e-4)


def test_the_window_rate_pull_is_honest_on_an_easy_condition():
    """The window sum on the clean Zn line (1e4 photons, no scatter) over 50 series: the rate's pull SD is near
    1 (its standard error over 50 series is about 0.1). The window counts the flat background in its box too,
    so the rate is a little low (about 1 %, -0.013 noise-free)."""
    tc = tr.synthetic_cond('clean', 1)
    rows = tr.run_trend(('clean|tau1x', tc, ['window'], range(50), 99))
    (r,) = tr.score(rows, {'clean|tau1x': tc}, ['window'])
    assert r['n_series'] == 50 and r['failed_points'] == 0 and r['n_pull'] == 50
    assert 0.75 < r['rate_pull_sd'] < 1.3
    assert -0.03 < r['rate_bias'] < 0.01
    assert r['line_sign_agree'] == 1.0 and r['line_ratio_median'] == pytest.approx(1.0, abs=0.02)


def test_the_seed_stream_is_the_tools_own():
    """[SEED, TREND_OFFSET + index, rep], the index the condition's place in the full design: never one of the
    shootout's draws ([SEED, ci, rep]) nor the measured blank's ([SEED, 1 000 000 + ci, rep])."""
    names = list(tr.synthetic_design())
    assert names == ['smooth|tau1x', 'smooth|tau3x', 'hard|tau1x', 'hard|tau3x', 'counts_300|tau1x',
                     'counts_300|tau3x']
    assert tr.trend_index('hard|tau3x', 'synthetic') == 3
    assert tr.TREND_OFFSET > tr.ts.TEMPLATE_OFFSET + 1000
    tc = tr.synthetic_design()['smooth|tau1x']
    spectra = tc.spectra()
    rng = np.random.default_rng([xs.SEED, tr.TREND_OFFSET + 0, 4])
    want = [s.draw(rng) for s in spectra]
    seen = {}

    def spy(m, cond, sp, counts):
        seen['counts'] = counts
        return [(1.0, 1.0)] * len(counts)
    old = xt.run_method
    try:
        tr.xt.run_method = spy
        tr.run_trend(('smooth|tau1x', tc, ['x'], [4], 0))
    finally:
        tr.xt.run_method = old
    assert all(np.array_equal(a, b) for a, b in zip(seen['counts'], want))
    assert tc.cond == xs.conditions()['smooth']          # the methods are told the shootout's condition
    c300 = tr.synthetic_design()['counts_300|tau1x']
    assert c300.n0 == 300 and c300.cond == xs.conditions()['counts_1000']
    assert mm.family_photons(c300.spectra()[0], 'Zn K') == pytest.approx(
        300 * mm.family_photons(xs.conditions()['counts_1000'].spectrum(), 'Zn K') / 1000, rel=1e-12)


def test_the_blanks_series_are_fresh_thinnings_with_the_line_at_n_t():
    d = tr.blanks_design(blanks=('E9.2-a',))
    assert list(d) == ['E9.2-a|%s|1000|3|tau%dx' % (t, f) for t in ('Cu K', 'Ni K') for f in (1, 3)]
    tc = d['E9.2-a|Cu K|1000|3|tau1x']
    assert tc.n0 == 3000 and tc.cond.factor == 'E9.2-a' and tc.cond.thinning == tc.blank.p
    spectra = tc.spectra()
    counts = tc.draw(spectra, np.random.default_rng(1))
    assert len(counts) == tc.points and not np.array_equal(counts[0], counts[1])
    lo, hi = tc.cond.box_range()
    box = (spectra[0].energy >= lo) & (spectra[0].energy <= hi)
    line = np.array([s.expected[box].sum() for s in spectra])
    assert np.allclose(line / line[0], np.exp(-tc.times / tc.tau), rtol=1e-9)
    assert abs(np.mean([c[box].sum() for c in counts]) - (1000 + line.mean())) < 6 * math.sqrt(1000 + line[0])


def _run(out, *extra):
    tr.main(['--out', out, '--conditions', 'smooth|tau1x,counts_300', '--methods', 'window,p1',
             '--replicates', '4', '--jobs', '2'] + list(extra))


def test_the_outputs_are_deterministic(tmp_path):
    """Two runs, one in tasks of 2 series and one of 1: the same files, row for row."""
    a, b = str(tmp_path / 'a'), str(tmp_path / 'b')
    _run(a, '--chunk', '2')
    _run(b, '--chunk', '1')
    for name in ('trend_scores.csv', 'conditions.csv'):
        with open(os.path.join(a, name), encoding='utf-8') as fa, open(os.path.join(b, name), encoding='utf-8') as fb:
            assert fa.read() == fb.read(), name
    rows = _read(os.path.join(a, 'trend_scores.csv'))
    assert tuple(rows[0]) == tr.COLUMNS
    assert [(r['condition'], r['method']) for r in rows] == [
        (c, m) for c in ('smooth|tau1x', 'counts_300|tau1x', 'counts_300|tau3x') for m in ('window', 'p1')]
    cond = _read(os.path.join(a, 'conditions.csv'))
    assert [r['seed_index'] for r in cond] == [str(tr.TREND_OFFSET + i) for i in (0, 4, 5)]


@pytest.mark.skipif(shutil.which('git') is None, reason='needs git')
def test_no_committed_file_changes(tmp_path):
    """A run writes its three files into --out and nothing else: no tracked file of the repository changes."""
    def status():
        return subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout
    before = status()
    out = str(tmp_path / 'run')
    _run(out)
    assert status() == before
    assert sorted(os.listdir(out)) == ['conditions.csv', 'log.txt', 'trend_scores.csv']
