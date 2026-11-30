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
