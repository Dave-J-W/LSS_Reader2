"""XFNTR calibration and the surface excess (tests/tools/xrf_surface_excess.py, fitbench design studies, task 3):
the design's spectra, the yield fits of Gamma, the detection limit, and a small run with the reader's p1p3 (numpy and
scipy only)."""
import math
import os
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_surface_excess as se   # noqa: E402
from synthetic import mca_more as mm  # noqa: E402


@pytest.fixture(scope='module')
def design():
    return se.Design('xfntr_smooth')


def test_the_scale_puts_the_bulk_photons_at_the_reference_point(design):
    d = design
    assert d.qz[d.ref] == pytest.approx(se.REF_QZ)
    assert d.A * d.B[d.ref] == pytest.approx(se.BULK_PHOTONS)
    assert d.qc == pytest.approx(0.02175, abs=1e-4)
    assert list(d.below) == [q < d.qc for q in d.qz]
    assert np.allclose(d.line_photons(10.0, 2.0), 2.0 * d.A * (10.0 * d.S + d.B))


def test_the_spectra_from_the_bases_are_the_direct_build(design):
    """The curve's spectra, summed from three parts built once, equal mca_more.spectrum built per point (to
    rounding), and hold the design's line photons as the family's truth."""
    d = design
    s = d.spectra(5.0, 0.5)
    for i in (0, 9, len(d.qz) - 1):
        ref = d.spectrum(d.line_photons(5.0, 0.5)[i], d.scatter(0.5)[i], 0.5)
        assert np.allclose(s[i].expected, ref.expected, rtol=1e-12, atol=1e-9)
        assert set(s[i].parts) == set(ref.parts)
        assert mm.family_photons(s[i], d.cond.target) == pytest.approx(d.line_photons(5.0, 0.5)[i], rel=1e-12)


def test_the_draws_depend_only_on_their_own_level(design):
    """A slice of the grid draws what the full run draws: the seed holds the level, not its place in the grid."""
    a = se.draw(design, 0, 'sample', 5.0, 3)[1]
    b = se.draw(design, 0, 'sample', 5.0, 3)[1]
    c = se.draw(design, 0, 'cal', 5.0, 3)[1]
    assert all(np.array_equal(x, y) for x, y in zip(a, b))
    assert not all(np.array_equal(x, y) for x, y in zip(a, c))


@pytest.mark.parametrize('mode', se.MODES)
@pytest.mark.parametrize('cal_range', se.CAL_RANGES)
def test_noise_free_curves_give_the_true_gamma(design, mode, cal_range):
    d = design
    f, g = 0.5, 7.0
    nc = d.line_photons(0.0, f)[None, :]
    A, sA = se.fit_calibration(nc, np.sqrt(nc), d.B, f, None if cal_range == 'all' else d.below)
    assert A[0] == pytest.approx(d.A, rel=1e-12)
    ns = d.line_photons(g, 1.0)[None, :]
    gh, var, var_c = se.FITS[mode](ns, np.sqrt(ns), d.S, d.B, A, sA)
    assert gh[0] == pytest.approx(g, rel=1e-9)
    assert 0 < var_c[0] < var[0]


@pytest.mark.parametrize('mode', se.MODES)
def test_the_stated_error_and_the_calibrations_share_are_honest(design, mode):
    """Gaussian noise of the stated size on both curves, a short calibration below the edge only (so that its share
    is large): the pulls have SD 1, the stated share matches 1 - var(perfect calibration) / var. The errors are
    stated from the data, sqrt(N): the Poisson form the model weights take (k = 1 here, so g = 1; a bench method's
    slope of E² on N is checked against its own g = 1 / k by ``error_slopes``)."""
    d = design
    rng = np.random.default_rng(7)
    n, f, g = 4000, 0.25, 10.0
    mc = d.line_photons(0.0, f)
    ms = d.line_photons(g, 1.0)
    Nc = mc + rng.normal(0, 1, (n, len(mc))) * np.sqrt(mc)
    Ns = ms + rng.normal(0, 1, (n, len(ms))) * np.sqrt(ms)
    Ec, Es = np.sqrt(np.maximum(Nc, 1)), np.sqrt(np.maximum(Ns, 1))
    A, sA = se.fit_calibration(Nc, Ec, d.B, f, d.below)
    gh, var, var_c = se.FITS[mode](Ns, Es, d.S, d.B, A, sA)
    go = se.FITS[mode](Ns, Es, d.S, d.B, np.full(n, d.A), np.zeros(n))[0]
    pull = (gh - g) / np.sqrt(var)
    assert abs(pull.mean()) < 0.1
    assert np.std(pull, ddof=1) == pytest.approx(1.0, abs=0.05)
    share_emp = 1 - np.var(go, ddof=1) / np.var(gh, ddof=1)
    assert np.median(var_c / var) == pytest.approx(share_emp, abs=0.06)


def test_threshold_and_crossing():
    assert se.threshold(np.arange(1.0, 101.0)) == 95.0
    assert se.threshold(np.array([np.nan] * 99 + [1.0])) == -math.inf
    assert se.crossing([0, 1, 2], [0.05, 0.5, 1.0], 0.5) == 1.0
    assert 1.0 < se.crossing([0, 1, 2], [0.05, 0.25, 0.75], 0.5) < 2.0       # one line through all three
    assert math.isnan(se.crossing([0, 1, 2], [0.05, 0.2, 0.4], 0.95))
    # on the probit scale: a Gaussian estimate's power, Phi((G - c) / s), is crossed exactly between any two levels
    from statistics import NormalDist
    nd = NormalDist()
    c, s_ = 3.0, 2.0
    lv = [0.0, 4.0, 8.0]
    pw = [nd.cdf((g - c) / s_) for g in lv]
    assert se.crossing(lv, pw, 0.95) == pytest.approx(c + 1.6448536 * s_, rel=1e-6)
    assert se.crossing(lv, pw, 0.5) == pytest.approx(c, rel=1e-6)
    assert se.crossing([0, 10, 20], [0.05, 0.5, 1.0], 0.95, n=200) < 20      # a power of 1 stays finite
    # one weighted probit line through the levels strictly inside (0, 1): a level saturated at a power of 1 is left
    # out, not clipped (clipping pushed the crossing high). An exact Gaussian, c = 6, s = 2: Gamma_95 = 9.29
    c, s_ = 6.0, 2.0
    g95 = c + 1.6448536 * s_
    lv = [0.0, 4.0, 8.0, 10.0, 15.0]
    pw = [nd.cdf((g - c) / s_) for g in lv]
    pw_sat = pw[:-1] + [1.0]                                                 # 15 c.A: every curve of 200 detected
    assert se.crossing(lv, pw_sat, 0.95, n=200) == pytest.approx(g95, rel=0.03)
    assert se.crossing(lv, pw, 0.95, n=200) == pytest.approx(g95, rel=1e-6)
    assert se.crossing(lv[:3] + [15.0], pw[:3] + [1.0], 0.95, n=200) == pytest.approx(g95, rel=0.03)
    # binomial weights: a level near 0.5 counts more than one near 0 or 1 (the probit's variance is smallest there)
    noisy = [nd.cdf((g - c) / s_) for g in lv]
    noisy[0] = 0.01                                                           # an outlier at a power near 0
    assert abs(se.crossing(lv, noisy, 0.95) - g95) < 0.25 * abs(lv[1] - lv[0])
    for g in (25.0, 30.0, 40.0):
        assert g in se.GAMMAS


def test_the_assumed_error_is_the_raw_square_root_over_k():
    N, E, assumed, g = se._arrays(np.array([400.0, 100.0]), np.array([np.nan, 5.0]), 4.0)
    assert assumed and g == 0.25
    assert N[0] == 100.0 and E[0] == pytest.approx(20.0 / 4.0)        # sqrt(400) / 4, not sqrt(400 / 4)
    assert E[1] == pytest.approx(5.0 / 4.0)                            # a stated error is divided by k


def _poisson_curves(d, f, g, n, seed):
    """The reviewer's case: Poisson counts of the line plus a background, the background taken off; errors stated
    from the data, sqrt(total)."""
    rng = np.random.default_rng(seed)
    bg = 0.0074 * d.scatter()
    mc, ms = d.line_photons(0.0, f), d.line_photons(g, 1.0)
    Tc, Ts = rng.poisson(mc + bg * f, (n, len(mc))), rng.poisson(ms + bg, (n, len(ms)))
    return (Tc - bg * f, np.sqrt(np.maximum(Tc, 1)), Ts - bg, np.sqrt(np.maximum(Ts, 1)))


@pytest.mark.parametrize('mode', se.MODES)
def test_the_model_weights_take_off_the_bias_of_data_dependent_errors(mode):
    """With weights 1 / the stated error² (which rise with each point's own counts) the calibration and Gamma come
    out low; reweighted by the fitted model's variance they are unbiased, and the pulls stay honest."""
    d = se.Design('xfntr_hard')
    n, f = 20000, 1.0
    Nc, Ec, Ns, Es = _poisson_curves(d, f, 0.0, n, 1)
    out = {}
    for w in ('stated', 'model'):
        A, sA = se.fit_calibration(Nc, Ec, d.B, f, weights=w)
        gh, var, _ = se.FITS[mode](Ns, Es, d.S, d.B, A, sA, weights=w)
        out[w] = (np.mean(A) / d.A - 1, np.std(A) / d.A / math.sqrt(n), gh.mean(), gh.std() / math.sqrt(n),
                  np.std(gh / np.sqrt(var)))
    rb, rb_se, gb, gb_se, _ = out['stated']
    assert gb < -5 * gb_se                                           # the stated weights: biased low
    rb, rb_se, gb, gb_se, pull = out['model']
    assert abs(rb) < 4 * rb_se and abs(gb) < 4 * gb_se               # the model's: no bias left
    assert pull == pytest.approx(1.0, abs=0.03)
    assert se.WEIGHTS == 'model' and 2 <= se.ITERATIONS <= 3


def _cells(d, sigma, gammas, factors, n=2000, seed=3, err=True):
    """Stub cells: the line photons with Gaussian noise of SD sigma x sqrt(photons), stated (or not) from the data,
    sigma x sqrt(N)."""
    rng = np.random.default_rng(seed)
    cells = {}
    for kind, levels in (('sample', gammas), ('cal', factors)):
        for lv in levels:
            m = d.line_photons(lv, 1.0) if kind == 'sample' else d.line_photons(0.0, lv)
            N = m + sigma * rng.normal(0, 1, (n, len(m))) * np.sqrt(m)
            E = sigma * np.sqrt(np.maximum(N, 1)) if err else np.full(N.shape, np.nan)
            cells[(d.name, 'stub', kind, lv)] = se._arrays(N, E)
    return cells


def test_score_on_a_stub_method(design):
    """Honest Gaussian estimates: no bias, pull SD 1, a 5 % critical level, and Gamma_95 at about 3.29 x the SD
    (Currie's detection limit for Gaussian errors)."""
    d = design
    gammas, factors = (0.0, 2.0, 4.0, 6.0, 8.0, 12.0), (1.0,)
    g_rows, d_rows = se.score(_cells(d, 1.0, gammas, factors), {d.name: d}, ['stub'], gammas, factors, boot=20)
    fixed = [r for r in g_rows if r['mode'] == 'fixed' and r['cal_range'] == 'all']
    assert len(fixed) == len(gammas)
    for r in fixed:
        assert abs(r['bias']) < 4 * r['bias_se']
        assert r['pull_sd'] == pytest.approx(1.0, abs=0.06)
        assert r['errors'] == 'stated'
    sd0 = next(r['sd'] for r in fixed if r['gamma'] == 0)
    det = next(r for r in d_rows if r['mode'] == 'fixed' and r['cal_range'] == 'all')
    assert det['false_alarm_stated'] == pytest.approx(0.05, abs=0.015)
    assert det['critical'] == pytest.approx(1.645 * sd0, rel=0.1)
    assert det['gamma_95'] == pytest.approx(3.29 * sd0, rel=0.03)
    assert det['gamma_50'] < det['gamma_95']


def test_a_method_without_errors_is_marked_assumed(design):
    d = design
    gammas, factors = (0.0, 5.0), (1.0,)
    g_rows, _ = se.score(_cells(d, 1.0, gammas, factors, n=50, err=False), {d.name: d}, ['stub'], gammas, factors,
                         boot=0)
    assert {r['errors'] for r in g_rows} == {'assumed'}


def test_a_small_run_and_its_page(tmp_path, monkeypatch):
    """The reader's p1p3 on two replicates: the outputs are written, are the same on a second run, and the page and
    its CSV hold no path of this machine."""
    monkeypatch.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ['--series', 'xfntr_smooth', '--methods', 'p1p3', '--replicates', '3', '--gammas', '0,10,20',
            '--factors', '0.5,1', '--jobs', '1', '--chunk', '3', '--bootstrap', '5']
    for run in ('a', 'b'):
        se.main(['--out', str(tmp_path / run)] + args)
    for name in ('design.csv', 'calibration.csv', 'gamma_scores.csv', 'detection.csv'):
        assert (tmp_path / 'a' / name).read_text(encoding='utf-8') == (tmp_path / 'b' / name).read_text(
            encoding='utf-8')
    rows = se.read_csv(str(tmp_path / 'a' / 'gamma_scores.csv'))
    assert len(rows) == 2 * 2 * 2 * 3          # modes x ranges x factors x gammas (one pairing)
    page, csv_path = tmp_path / 'page.md', tmp_path / 'answer.csv'
    se.main(['--render', str(tmp_path / 'a'), '--page', str(page), '--csv', str(csv_path)])
    text = page.read_text(encoding='utf-8') + csv_path.read_text(encoding='utf-8')
    assert '## The answer in short' in text and 'c·Å' in text
    assert 'How long to count the calibration** at Γ = 10 c·Å' in text
    ans = se.read_csv(str(csv_path))
    free0 = {r['sd_ratio_G0'] for r in ans if r['mode'] == 'free'}
    assert free0 == {se.NA_FREE}                                     # free mode at Gamma = 0: not applicable
    assert all(r['sd_ratio_G20'] not in ('', se.NA_FREE) for r in ans)
    assert all(math.isfinite(float(r['sd_ratio_G20'])) for r in ans)
    assert 'not applicable at Γ = 0' in text
    assert not re.search(r'[A-Za-z]:[\\/]|/Users/|/home/|\\Users\\', text)
    assert str(tmp_path) not in text


def test_the_background_variance_is_a_per_point_model_not_each_points_own():
    """bg per point: the median over the replicates of E² - g N, the same for every replicate; a replicate counted
    high does not get a smaller weight from its own counts."""
    N = np.array([[100.0, 50.0], [120.0, 40.0], [80.0, 60.0]])
    E = np.sqrt(N + np.array([10.0, 4.0]))                      # E² = N + bg, g = 1
    bg = se.background_variance(N, E, np.isfinite(N), 1.0)
    assert bg == pytest.approx([10.0, 4.0])
    w = se._model_weights(N, E, np.full_like(N, 100.0), np.isfinite(N), 1.0)
    assert np.allclose(w[:, 0], w[0, 0])                         # one weight per point at a common model
    assert se.background_variance(N, np.sqrt(0.5 * N), np.isfinite(N), 1.0) == pytest.approx([0.0, 0.0])


def test_the_bias_at_gamma_0_with_a_lower_error_slope():
    """The reviewer's case: Poisson line plus a background estimated from sidebands, its errors stated from the
    data; a method whose E² slope on N is 0.7 instead of g = 1 keeps Gamma = 0 unbiased with the per-point model of
    the background variance (the point's own E² - g N biased it)."""
    d = se.Design('xfntr_hard')
    rng = np.random.default_rng(1)
    n = 20000
    bg = 0.0074 * d.scatter()

    def curves(slope):
        m = d.line_photons(0.0, 1.0)
        T, Sb = rng.poisson(m + bg, (n, len(m))), rng.poisson(2 * bg, (n, len(m)))
        N = T - Sb / 2.0
        E2 = T + Sb / 4.0 + (slope - 1.0) * N
        return N, np.sqrt(np.maximum(E2, 1))
    for slope in (1.0, 0.7):
        Nc, Ec = curves(slope)
        Ns, Es = curves(slope)
        A, sA = se.fit_calibration(Nc, Ec, d.B, 1.0)
        gh, var, _ = se.FITS['fixed'](Ns, Es, d.S, d.B, A, sA)
        assert abs(np.mean(A) / d.A - 1) < 4 * np.std(A) / d.A / math.sqrt(n)
        assert abs(gh.mean()) < 4 * gh.std() / math.sqrt(n), slope


def test_the_sd_ratio_has_a_bootstrap_se_and_its_upper_bound_decides():
    rng = np.random.default_rng(5)
    xo = rng.normal(0, 1, 400)
    x = xo + rng.normal(0, 0.3, 400)                              # SD ratio about 1.04
    e = se.ratio_se(x, xo, 200)
    assert 0 < e < 0.02
    assert math.isnan(se.ratio_se(x[:2], xo[:2]))
    row = {'sd_ratio_G10': 1.05, 'sd_ratio_G10_se': 0.04}
    assert se.ratio_upper(row, 'sd_ratio_G10') == pytest.approx(1.05 + 1.6448536 * 0.04)
    ans = [dict(series='s', mode='fixed', cal_range='all', method='m', f=f, sd_ratio_G10=r, sd_ratio_G10_se=e_)
           for f, r, e_ in ((0.5, 1.2, 0.01), (1.0, 1.05, 0.04), (2.0, 1.03, 0.01), (4.0, 1.01, 0.01))]
    assert se._enough_f(ans, 's', 'fixed', 'all', 'm', [0.5, 1.0, 2.0, 4.0], 10.0) == 2.0   # 1.05 + 1.645 x 0.04 > 1.1


def test_gamma_0_anchors_the_ratio_at_the_limit_in_fixed_mode_only():
    def rows(mode):
        return [dict(mode=mode, gamma=g, sd=sd, sd_perfect_cal=1.0, sd_ratio_se=0.01, share_cal_stated=0.1)
                for g, sd in ((0.0, 1.3), (10.0, 1.1), (20.0, 1.05))]
    fixed = se._ratios_at(rows('fixed'), 5.0)
    assert fixed['sd_ratio_limit'] == pytest.approx(1.2)          # between Gamma = 0 and 10
    assert fixed['sd_ratio_limit_se'] == pytest.approx(0.01)
    free = se._ratios_at(rows('free'), 5.0)
    assert math.isnan(free['sd_ratio_limit']) and free['sd_ratio_G0'] == se.NA_FREE


def test_the_error_form_check_compares_the_slope_with_one_over_k(design):
    """A stub method stating Poisson errors on the raw photons, k = 0.8: in the calibrated scale its slope of E² on
    N is g = 1 / k = 1.25, and the check gives 1."""
    d = design
    rng = np.random.default_rng(2)
    k, cells = 0.8, {}
    for g in (0.0, 10.0):
        m = d.line_photons(g, 1.0) * k
        raw = rng.poisson(m + 30.0, (400, len(m))) - 30.0
        cells[(d.name, 'stub', 'sample', g)] = se._arrays(raw, np.sqrt(np.maximum(raw + 30.0, 1)), k)
    r = se.error_slopes(cells, {d.name: d}, ['stub'], (0.0, 10.0))[0]
    assert r['g'] == pytest.approx(1.25)
    assert r['e2_slope'] == pytest.approx(1.25, rel=0.1)
    assert r['e2_slope_over_g'] == pytest.approx(1.0, rel=0.1)
