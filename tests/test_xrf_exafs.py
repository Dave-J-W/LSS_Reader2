"""The EXAFS-in-fluorescence bench (tests/tools/xrf_exafs.py, fitbench phase 5, task 3): its synthetic truth, its
normalisation, the excitation scatter that moves with the beam, and its determinism.

Building a scan's expected spectra takes about 50 s (80 points of Biggs' Compton scatter), so the tests share
one scan of Cu (cached per process)."""
import csv
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import xrf_exafs as xe          # noqa: E402
from synthetic import mca      # noqa: E402

COND = xe.conditions()['cu_300']


@pytest.fixture(scope='module')
def cu_scan():
    return xe.scan(COND)


def test_the_scan_has_80_points_from_150_below_to_600_above():
    d = xe.scan_offsets()
    assert len(d) == 80
    assert d[0] == pytest.approx(-150.0) and d[-1] == pytest.approx(600.0)
    assert np.all(np.diff(d) > 0)
    k = xe.k_of(d[d >= 30])
    assert np.allclose(np.diff(k), np.diff(k)[0])            # evenly spaced in k above the edge
    assert xe.k_of(100.0) == pytest.approx(math.sqrt(100.0 / 3.80998))


def test_the_truths_mu_has_the_stated_step():
    t = xe.TRUTH
    pre = lambda d: t['pre'] + t['pre_slope'] * d / 1000.0             # noqa: E731
    # far from the edge the arctangent is 0 below and 1 above (to Γ/(2π|d|), times the step's slope 1 + s d)
    for d in (-150.0, -50.0):
        assert xe.mu_smooth(d) - pre(d) == pytest.approx(0.0, abs=t['gamma_ev'] / (2 * math.pi * abs(d)) * 1.05)
    for d in (100.0, 600.0):
        want = t['step'] * (1 + t['post_slope'] * d / 1000.0)
        assert xe.mu_smooth(d) - pre(d) == pytest.approx(want, abs=t['gamma_ev'] / (2 * math.pi * d) * 1.05)
    assert xe.mu_smooth(0.0) - pre(0.0) == pytest.approx(0.5 * t['step'])
    assert xe.mu_above() == pytest.approx(t['pre'] + t['step'])
    # χ adds J χ(k) above the edge only
    d = np.array([-20.0, 0.0, 50.0, 300.0])
    assert np.allclose(xe.mu(d) - xe.mu_smooth(d), t['step'] * xe.chi_true(xe.k_of(d)) * (d > 0))
    # the line's photons: N0 μ/μ_above
    assert np.allclose(COND.photons(), COND.n0 * xe.mu(COND.offsets) / xe.mu_above())


def test_a_noise_free_scan_normalised_by_the_scorer_returns_the_true_chi_within_1_percent():
    for name, c in xe.conditions().items():
        r = xe.normalise(c.offsets, c.photons())
        assert r['ok']
        k = r['k']
        sel = xe.score_points(k)
        assert sel.sum() >= 40
        truth = xe.chi_true(k[sel]) * k[sel] ** 2
        assert xe.chi_rms(k, r['chi']) < 0.01 * np.sqrt(np.mean(truth ** 2)), name
        # and the step, N0 J / μ_above, within 1 %
        assert r['step'] == pytest.approx(c.n0 * xe.TRUTH['step'] / xe.mu_above(), rel=0.01), name


def test_the_normalisation_is_free_of_scale_and_skips_failed_points():
    d = COND.offsets
    y = COND.photons()
    a, b = xe.normalise(d, y), xe.normalise(d, 7.0 * y)
    assert b['step'] == pytest.approx(7.0 * a['step'])
    assert np.allclose(a['chi'], b['chi'], equal_nan=True)
    y2 = y.copy()
    y2[[3, 40, 70]] = np.nan
    c = xe.normalise(d, y2)
    assert c['ok'] and np.isnan(c['chi'][[40, 70]]).all()
    assert xe.chi_rms(c['k'], c['chi']) < 0.02 * np.sqrt(np.mean((xe.chi_true(c['k']) * c['k'] ** 2)[xe.score_points(c['k'])] ** 2))
    assert not xe.normalise(d, np.full(len(d), np.nan))['ok']


def test_the_excitation_scatters_elastic_peak_sits_at_each_points_beam_energy(cu_scan):
    spectra, photons = cu_scan
    assert np.allclose(photons, COND.photons())
    for s, e in zip(spectra, COND.energies):
        assert s.beam.energy == pytest.approx(e)
        el = s.part(sources=['Rayleigh'], kinds=('peak',))
        ch = s.energy_true[int(np.argmax(el))]
        assert abs(ch - e) <= 0.5 * (s.energy[1] - s.energy[0]) + 1e-9
        assert s.photons['Rayleigh'] == pytest.approx(COND.elastic)
        # the line has the truth's photons at every point, its lines where they always are
        assert sum(v for src, v in s.photons.items() if src.startswith('Cu K ')) == pytest.approx(s.lines['Cu K'])
    # the Compton scatter moves with the beam: its peak follows the Compton energy
    for s in (spectra[0], spectra[-1]):
        c = s.part(sources=['Compton valence'], kinds=('peak',))
        assert abs(s.energy_true[int(np.argmax(c))] - mca.compton_energy(s.beam.energy, COND.beam.angle)) < 0.05


def test_template_ids_are_not_run_here():
    assert xe.needs_blank('template:win=2/series=1')
    assert xe.needs_blank('sherpa:stat=cash/bkg=template')
    assert xe.needs_blank('sherpa:stat=wstat/bkg=template')
    assert not xe.needs_blank('sherpa:stat=cash/bkg=poly')
    assert not xe.needs_blank('bayes:win=2/series=1')
    assert not xe.needs_blank('p1p3')


def test_beam_reading_engines_get_each_points_beam_and_line_only_engines_one_condition():
    for m in ('pymca', 'pymca:tails=0/bg=s30', 'pyxrf:bgw=0.5/wt=data', 'larch', 'larch_each',
              'larch:scatter=full/each=0'):
        assert xe.per_point(m), m
        plan = xe.conds_for(COND, m)
        assert [pts for pts, _ in plan] == [[p] for p in range(80)]
        for (pts, c), e in zip(plan, COND.energies):
            assert c.beam.energy == pytest.approx(e) and c.series == 1
            assert c.beam.compton == pytest.approx(mca.compton_energy(e, COND.beam.angle))
            assert c.fit_range()[1] == pytest.approx(e + 0.6)
            # the line and the elements stay the scan's, below the tables' first beam too (Cu: 9.0 keV)
            assert c.elements == ['Cu K'] and c.line == pytest.approx(COND.xcond().line)
    for m in ('window', 'p1p3', 'p1p2p3', 'xeray', 'xeray:win=2/wt=0', 'bayes:win=2/series=1/width=detector',
              'readereach:m=p1p3', 'sherpa:stat=cash/bkg=poly'):
        assert not xe.per_point(m), m
        plan = xe.conds_for(COND, m)
        assert len(plan) == 1 and plan[0][0] == list(range(80)) and plan[0][1].series == 80
        assert plan[0][1].beam.energy == pytest.approx(COND.energies[-1])


def _read(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def test_the_bench_is_deterministic(cu_scan, tmp_path):
    """The same scans whatever the chunking, and the same file twice (in this process: the scan is cached)."""
    args = ['--methods', 'window,template:win=2/series=1', '--replicates', '3', '--jobs', '1',
            '--conditions', 'cu_300']
    xe.main(['--out', str(tmp_path / 'a'), '--chunk', '1'] + args)
    xe.main(['--out', str(tmp_path / 'b'), '--chunk', '3'] + args)
    rows = _read(tmp_path / 'a' / 'exafs_scores.csv')
    other = _read(tmp_path / 'b' / 'exafs_scores.csv')
    drop = lambda rs: [{k: v for k, v in r.items() if k != 'sec_per_spectrum'} for r in rs]    # noqa: E731
    assert drop(rows) == drop(other)                 # every column but the seconds
    assert [r['method'] for r in rows] == ['template:win=2/series=1', 'window']
    assert rows[0]['status'].startswith('not run here') and rows[0]['chi_rms'] == ''
    w = rows[1]
    assert rows[0]['per_point'] == '0' and w['per_point'] == '0'
    assert w['status'] == 'ok' and int(w['scans']) == 3 and int(w['points']) == 80
    for col in ('step_bias', 'step_sd', 'step_bias_nf', 'chi_rms', 'chi_rms_nf', 'chi_noise', 'chi_bias_rms'):
        assert math.isfinite(float(w[col])), col
    assert float(w['chi_rms']) > float(w['chi_rms_nf'])
    assert (tmp_path / 'a' / 'conditions.csv').is_file() and (tmp_path / 'a' / 'log.txt').is_file()
    # the draws are the seed stream's
    spectra, _ = cu_scan
    rng = np.random.default_rng([xe.SEED, xe.condition_index('cu_300'), 1])
    want = [s.draw(rng) for s in spectra]
    rows = xe.run_scans(('cu_300', COND, ['window'], [1], 0))
    again = xe.run_scans(('cu_300', COND, ['window'], [1], 0))
    assert [r[:6] for r in rows] == [r[:6] for r in again]      # all but the seconds
    import xrf_tune
    got = xrf_tune.run_method('window', COND.xcond(), spectra, want)
    assert [r[4] for r in rows] == [g[0] for g in got]


def test_the_truth_has_no_fluorescence_below_the_edge_and_the_pre_edge_falls_back_to_zero():
    """The target's fluorescence below its edge is 0: the pre-edge line is 0, only the arctangent's tail is left
    (under 2 % of the step at -10 eV). A method with fewer than 3 numbers in the pre-edge range has its pre-edge
    level taken as 0, and says so."""
    assert xe.TRUTH['pre'] == 0 and xe.TRUTH['pre_slope'] == 0
    d = COND.offsets
    y = COND.photons()
    assert np.all(y[d <= -10] < 0.02 * COND.n0)
    a = xe.normalise(d, y)
    assert a['pre_edge'] == xe.PRE_FITTED
    y2 = y.copy()
    y2[d < 0] = np.nan                                  # no numbers below the edge (a narrow range)
    b = xe.normalise(d, y2)
    assert b['ok'] and b['pre_edge'] == xe.PRE_ZERO == 'zero, no numbers below the edge: the step is not scored'
    assert b['step'] == pytest.approx(a['step'], rel=0.01)
    assert np.allclose(a['chi'], b['chi'], equal_nan=True, rtol=0.02, atol=0.02)


def _narrow(cond, below_kev):
    """Rows of a method that gives the truth (k = 1) except no number below ``below_kev`` (a narrow range: none
    below the tables' first beam), noise-free (rep -1) and two scans."""
    n = cond.photons()
    rows = []
    for rep in (-1, 0, 1):
        for p, e in enumerate(cond.energies):
            rows.append(('c', rep, p, 'm', None if e < below_kev else float(n[p]), 1.0, 0.0))
    return rows


def test_a_zero_pre_edge_leaves_the_step_unscored_and_a_short_k_range_leaves_chi_unscored():
    """The review's case: a narrow range has no numbers below 9.0 keV (Cu: 20 of 80 points) or 9.8 keV (Zn: 40 of
    80). Its pre-edge is taken as 0, so its step is not scored (blank, the reason in pre_edge and not_scored);
    on Zn its χ starts at k 6.1, so χ's scores are blank too, with the reason in chi_range and not_scored. Cu's
    χ still covers k 3-10 and is scored."""
    cu = xe.conditions()['cu_300']
    zn = xe.conditions()['zn_300']
    one = {'c': {'m': (1.0, 0.0)}}
    (r,) = xe.score(_narrow(cu, 9.0), one, {'c': cu}, ['m'])
    assert r['failed_points'] == 2 * 20 and r['pre_edge'] == xe.PRE_ZERO
    for col in xe.STEP_COLS + ('step_bias_nf',):
        assert col not in r, col
    assert r['not_scored'].startswith('step_bias, step_bias_se, step_sd: ')
    assert r['chi_range'] == xe.CHI_FULL and r['chi_rms'] == pytest.approx(r['chi_rms_nf'])
    (z,) = xe.score(_narrow(zn, 9.8), one, {'c': zn}, ['m'])
    assert z['failed_points'] == 2 * 40
    for col in xe.STEP_COLS + xe.CHI_COLS + ('step_bias_nf', 'chi_rms_nf'):
        assert col not in z, col
    assert z['chi_range'].startswith('k 6.') and 'not scored (needs all of k 3-10)' in z['chi_range']
    assert 'chi_rms, chi_rms_se, chi_bias_rms, chi_noise: ' in z['not_scored']
    (w,) = xe.score(_narrow(zn, 0.0), one, {'c': zn}, ['m'])          # every point: everything scored
    assert w['not_scored'] == '' and w['chi_range'] == xe.CHI_FULL and w['step_bias'] == pytest.approx(0, abs=0.01)
    # fitbench.paired reads not_scored: such a score is not scored here, not worse
    from fitbench import paired
    assert paired.not_scored_here('edge_step_bias', z) and paired.not_scored_here('chi_rms', z)
    assert paired.not_scored_here('chi_noise', r) is None and paired.not_scored_here('edge_step_bias', w) is None
    a = {k: str(v) for k, v in w.items()}
    b = {k: str(v) for k, v in z.items()}
    for name in ('edge_step_bias', 'chi_rms', 'chi_noise'):
        got = paired.compare(name, dict(a, run='r', method='base'), dict(b, run='r', method='narrow'))
        assert got['verdict'] == 'not scored' and got['missing'] == 'variant', name
        assert got['note'].startswith('not scored here: the variant'), got['note']


def test_a_per_point_engines_k_is_a_function_of_the_beam():
    """score divides each point by its own k(E) where the calibration gives one: a scale that moves with the beam
    leaves the step and χ as they are."""
    d = COND.offsets
    n = COND.photons()
    drift = np.linspace(0.5, 4.5, len(d))                    # a scale 9 times larger at the top than at the start
    rows = [('cu_300', -1, p, 'm', float(n[p] * drift[p]), 1.0, 0.0) for p in range(len(d))]
    rows += [('cu_300', 0, p, 'm', float(n[p] * drift[p]), 1.0, 0.0) for p in range(len(d))]
    (one,) = xe.score(rows, {'cu_300': {'m': (4.5, 0.0)}}, {'cu_300': COND}, ['m'])
    (per,) = xe.score(rows, {'cu_300': {'m': (4.5, 0.0, drift, 9.0)}}, {'cu_300': COND}, ['m'])
    assert abs(one['step_bias_nf']) > 0.1 and one['chi_rms_nf'] > 0.1
    floor = xe.chi_rms(xe.k_of(d), xe.normalise(d, n)['chi'])      # the truth's own 0.5 %
    assert per['step_bias_nf'] == pytest.approx(0.0, abs=1e-9) and per['chi_rms_nf'] == pytest.approx(floor, rel=1e-6)
    assert per['k_spread'] == 9.0 and one['k_spread'] == 1.0 and per['pre_edge'] == xe.PRE_FITTED


def _engines():
    out = []
    for lib, m in (('PyMca5', 'pymca'), ('skbeam', 'pyxrf'), ('larch', 'larch')):
        try:
            __import__(lib)
        except Exception:
            continue
        out.append(m)
    return out


@pytest.fixture(scope='module')
def per_point_scores():
    """The PER_POINT engines on the noise-free cu_3000, each with its k(E) at every point's beam (the fitting
    environment only)."""
    ms = _engines()
    if len(ms) < 3:
        pytest.skip('needs PyMca5, scikit-beam and larch (the fitting environment)')
    c = xe.conditions()['cu_3000']
    ks = xe.calibrate('cu_3000', c, ms)[1]
    rows = xe.run_scans(('cu_3000', c, ms, None, xe.condition_index('cu_3000')))
    return {r['method']: r for r in xe.score(rows, {'cu_3000': ks}, {'cu_3000': c}, ms)}, ks


@pytest.mark.parametrize('method', ['pymca', 'pyxrf', 'larch'])
def test_each_per_point_engine_gives_a_usable_normalised_scan_with_its_k_of_e(per_point_scores, method):
    """Each PER_POINT engine, k(E) from the twin at every point's own beam applied, gives a scan the normaliser
    takes, each within its own measured bounds (2026-11-30, noise-free cu_3000; k²χ's RMS is 1.08): PyMca's step
    +0.4 %, χ RMS 0.32; PyXRF gives no number below the edge, so its step is not scored, χ RMS 0.040; Larch's step
    -83 %, χ RMS 105 (the Compton peak crossing Cu Kβ: the strict xfail below)."""
    rows, ks = per_point_scores
    r = rows[method]
    assert r['per_point'] == 1 and r['failed_points'] == 0
    assert len(ks[method]) == 4 and np.all(np.isfinite(ks[method][2])) and ks[method][3] >= 1
    assert r['chi_range'] == xe.CHI_FULL and math.isfinite(r['chi_rms_nf'])
    if method == 'pymca':
        assert abs(r['step_bias_nf']) < 0.02 and r['chi_rms_nf'] < 0.5 * r['chi_truth_rms']
    elif method == 'pyxrf':
        assert 'step_bias_nf' not in r and r['chi_rms_nf'] < 0.1 * r['chi_truth_rms']
    else:
        assert -0.95 < r['step_bias_nf'] < -0.7 and r['chi_rms_nf'] > 10 * r['chi_truth_rms']


@pytest.fixture(scope='module')
def larch_without_scatter():
    """Larch on the noise-free cu_3000 with the excitation scatter's elastic and Compton set to 0 (no scatter),
    calibrated by k(E) at every point (the fitting environment only; about 90 s)."""
    if 'larch' not in _engines():
        pytest.skip('needs larch (the fitting environment)')
    from dataclasses import replace
    base = xe.conditions()['cu_3000']
    c = replace(base, elastic=0.0, beam=replace(base.beam, compton_ratio=0.0))
    ks = xe.calibrate('noscatter', c, ['larch'])[1]
    rows = xe.run_scans(('noscatter', c, ['larch'], None, xe.condition_index('cu_3000')))
    return xe.score(rows, {'noscatter': ks}, {'noscatter': c}, ['larch'])[0]


def test_larchs_noise_free_step_is_within_5_percent_without_the_excitation_scatter(larch_without_scatter):
    """The xfail's reason, its first half: with no excitation scatter (elastic and Compton 0) Larch's noise-free
    step is within 5 % (measured +3.9 %), so the calibration and the normalisation are not what fails."""
    r = larch_without_scatter
    assert r['pre_edge'] == xe.PRE_FITTED and abs(r['step_bias_nf']) < 0.05


@pytest.mark.xfail(strict=True, reason="with the excitation scatter, Larch's per-point estimates scatter from -0.3 to "
                                       "1.05 of the truth above the edge (the Compton peak crossing Cu Kβ): not a "
                                       "scale, so k(E) cannot undo it; without the scatter the step is within 5 % "
                                       "(the test above)")
def test_larchs_noise_free_step_is_within_5_percent_with_the_excitation_scatter(per_point_scores):
    rows, _ = per_point_scores
    assert abs(rows['larch']['step_bias_nf']) < 0.05
