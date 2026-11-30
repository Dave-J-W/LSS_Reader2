"""When an XFNTR blank is needed (tests/tools/xrf_blank_need.py, fitbench design studies, task 1): the design, the
seeds, the blank, the score and the verdicts, and the page. The reader's methods and the template fit only
(numpy and scipy); the libraries' engines are not run here."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))

import xrf_blank_need as bn      # noqa: E402
import xrf_template_source as ts  # noqa: E402

QZ = 23


def _rows(ratios, truth, method='m', name='c'):
    """Rows as run_curve gives them from a (repeats x points) array of estimate / truth."""
    out = []
    for rep, row in enumerate(ratios):
        for k, r in enumerate(row):
            est = None if r is None or not np.isfinite(r) else r * truth[k]
            out.append((name, rep, k, method, est, 1.0, truth[k], 0.006 + 0.002 * k))
    return out


def _truth():
    return np.linspace(1000.0, 330.0, QZ)


def test_the_design_covers_the_grid_with_real_lines_and_marked_gaussians():
    ls = bn.lines('all')
    keys = [k for _, k, _ in ls]
    for fam in ('Ca K', 'Ti K', 'Fe K', 'Cu K', 'Zn K', 'La L', 'Er L'):
        assert fam in keys
    assert 'Ga K' not in keys                  # its K edge is above 10 keV: not excited
    real = [e for e, _, kind in ls if kind == 'element']
    gauss = [e for e, _, kind in ls if kind == 'gaussian']
    assert min(e for e, _, _ in ls) == pytest.approx(3.0) and max(e for e, _, _ in ls) == pytest.approx(9.5)
    for g in gauss:                            # no Gaussian where a real line sits within half a step
        assert all(abs(g - e) > bn.GRID[2] / 2 for e in real)
    es = sorted(e for e, _, _ in ls)
    assert max(np.diff(es)) <= 1.6 * bn.GRID[2]    # no hole wider than about one and a half steps
    assert all(k.startswith(bn.GAUSS) for _, k, kind in ls if kind == 'gaussian')


def test_a_gaussian_line_is_one_line_of_its_stated_energy():
    key = bn.register_gauss(9.25)
    assert bn.mm.family_lines(key, 10.0) == [('Ka1', 9.25, 1.0)]
    assert bn.mm.main_line(key, 10.0)[0] == pytest.approx(9.25)
    c = bn.curve(9.25, key, 'gaussian', 1000)
    spectra, n_line = c.sc.spectra()
    assert max(n_line) == pytest.approx(1000)
    s = spectra[int(np.argmax(n_line))]
    line = bn.mm.photopeak_family(s, key)
    assert np.sum(line) == pytest.approx(1000, rel=0.02)          # photopeak, less the escape and tail
    assert abs(s.energy[int(np.argmax(line))] - 9.25) < 0.03


def test_the_shared_scatter_plus_the_line_is_the_shootouts_spectrum():
    """Series.spectra (the scatter built once, the line added) gives SeriesCond.spectra's expected counts and
    photons; the template source's scatter is the same scatter. Two points, to keep it quick."""
    c = bn.design('Zn K', [3000])[0]
    sc = bn.Series(c.sc.describe, c.sc.cond, qz=(0.012, 0.04), photons=3000.0)
    plain = bn.xs.SeriesCond(c.sc.describe, c.sc.cond, qz=(0.012, 0.04), photons=3000.0)
    (a, na), (b, nb) = sc.spectra(), plain.spectra()
    assert np.allclose(na, nb)
    for x, y in zip(a, b):
        assert np.allclose(x.expected, y.expected, rtol=1e-12, atol=1e-9)
        assert bn.mm.family_photons(x, 'Zn K') == pytest.approx(bn.mm.family_photons(y, 'Zn K'))
    e, mu = ts._series_scatter(sc)
    e2, mu2 = bn._SOURCE_SCATTER(sc)
    assert np.allclose(mu, mu2, rtol=1e-12)


def test_the_bounds_are_family_wise():
    assert bn.bound_sds(20, 39) == pytest.approx(3.23, abs=0.01)
    assert bn.bound_sds(20, 3) > 9                     # four repeats say little
    rng = np.random.default_rng(7)
    T = _truth()
    wrong = 0
    for _ in range(200):                               # unbiased curves: the lower bound above 0 in ~5 % or less
        s, _ = bn.score_curve(_rows(1 + rng.normal(0, 0.05, (10, QZ)), T), QZ)
        wrong += s['lower'] > 0
    assert wrong <= 25


def test_seeds_are_unique_and_never_the_shootouts():
    curves = bn.design('all')
    ci = [c.ci for c in curves]
    assert len(set(ci)) == len(ci)
    assert min(ci) > len(bn.xs.series_conditions()) and max(ci) < ts.TEMPLATE_OFFSET + bn.STREAM
    assert all(not (ts.TEMPLATE_OFFSET <= x < ts.TEMPLATE_OFFSET + 100) for x in ci)
    # a slice draws what the full run draws: the index depends only on the curve
    one = bn.design('Zn K', [3000])[0]
    assert one.ci == next(c.ci for c in curves if c.name == one.name)


def test_the_blank_is_the_same_scatter_without_the_line_an_independent_draw():
    c = bn.design('Zn K', [3000])[0]
    bn.register(c)
    assert ts.template_reason(c.sc.cond) is None
    e, blank = ts.template_for(c.sc.cond)
    assert blank.shape == (QZ, len(e))
    e2, mu = ts._series_scatter(c.sc)
    assert np.all(blank >= 0) and np.all(blank == np.round(blank))      # Poisson counts
    assert abs(blank.sum() / mu.sum() - 1) < 0.01                       # the same scatter, no line
    spectra, _ = c.sc.spectra()
    lo, hi = c.sc.cond.box_range()
    box = (e >= lo) & (e <= hi)
    k = len(spectra) - 1
    exp_scatter = spectra[k].expected[box] - bn.mm.photopeak_family(spectra[k], 'Zn K')[box]
    assert blank[k][box].sum() == pytest.approx(exp_scatter.sum(), rel=0.05)
    with ts.replicate(1):
        other = ts.template_for(c.sc.cond)[1]
    assert not np.array_equal(other, blank)                              # one sweep per repeat


def test_an_unbiased_curve_meets_and_a_bent_one_misses():
    rng = np.random.default_rng(5)
    T = _truth()
    good, _ = bn.score_curve(_rows(1 + rng.normal(0, 0.002, (40, QZ)), T), QZ)
    assert bn.verdict(good, 0.01) == 'meets'
    bend = 1.03 * (1 + 0.05 * np.linspace(-1, 1, QZ))                      # a 5 % tilt on a 3 % scale
    bad, _ = bn.score_curve(_rows(bend + rng.normal(0, 0.002, (40, QZ)), T), QZ)
    assert bad['scale'] == pytest.approx(1.03, rel=0.01)                   # the scale takes the constant
    assert bad['worst'] == pytest.approx(0.05, abs=0.005)
    assert bn.verdict(bad, 0.02) == 'misses'
    assert bad['chi2_dof'] > 10 * good['chi2_dof']
    noisy, _ = bn.score_curve(_rows(1 + rng.normal(0, 0.1, (4, QZ)), T), QZ)
    assert bn.verdict(noisy, 0.01) == 'not decided'


def test_the_bounds_hold_the_worst_point_and_the_scored_points_are_the_strong_ones():
    rng = np.random.default_rng(6)
    T = np.r_[[90.0, 160.0], _truth()[2:]]
    s, pts = bn.score_curve(_rows(1 + rng.normal(0, 0.01, (20, QZ)), T), QZ)
    assert s['lower'] <= s['worst'] <= s['upper']
    assert s['points'] == sum(t >= bn.SCORED_SHARE * T.max() for t in T)
    assert [p['scored'] for p in pts][:2] == [False, False]
    assert s['point_sd'] == pytest.approx(0.01, rel=0.3)


def test_a_curve_without_numbers_fails_and_counts_as_a_miss():
    r = np.ones((10, QZ))
    r[:6, 5] = np.nan
    s, _ = bn.score_curve(_rows(r, _truth()), QZ)
    assert s['why'].startswith('fails') and bn.verdict(s, 0.01) == 'fails'
    assert bn.group_verdict([dict(s, method='a', not_run='')], 0.01)[0] == 'misses'


def _row(method, upper, lower, blank='without'):
    return dict(method=method, upper=upper, lower=lower, not_run='', blank=blank)


def test_group_and_cell_verdicts():
    t = 0.01
    assert bn.group_verdict([_row('a', 0.05, 0.03), _row('b', 0.008, 0.001)], t) == ('meets', 'b')
    assert bn.group_verdict([_row('a', 0.05, 0.03), _row('b', 0.04, 0.02)], t) == ('misses', 'b')
    assert bn.group_verdict([_row('a', 0.05, 0.03), _row('b', 0.02, 0.005)], t)[0] == 'not decided'
    assert bn.group_verdict([dict(method='p', not_run=1)], t) == ('not run', None)
    assert bn.cell_verdict('misses', 'meets') == 'blank needed'
    assert bn.cell_verdict('meets', 'misses') == 'no blank needed'
    assert bn.cell_verdict('misses', 'not decided') == bn.NO_HELP
    assert bn.cell_verdict('misses', 'not decided', better=True) == bn.NEEDED_MORE
    assert bn.cell_verdict('misses', 'not run').startswith('misses without a blank')
    no = [_row('a', 0.08, 0.05), _row('b', 0.06, 0.04)]
    assert bn.clearly_better(no, [_row('t', 0.03, 0.0, 'with')])
    assert not bn.clearly_better(no, [_row('t', 0.05, 0.0, 'with')])     # the blank's bound overlaps theirs
    assert bn.clearly_better([dict(method='a', not_run='', lower='', upper='')], [_row('t', 0.5, 0.0, 'with')])


def test_a_miss_the_blank_does_not_cure_is_left_out_of_the_answer(tmp_path):
    """Every fit misses by the same few-count bias, with a blank too: not 'blank needed'."""
    folder = tmp_path / 'run'
    _fake_run(folder, 0.3)
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    for r in rows:
        if r['curve'] == 'Fe K|300':
            r.update(worst=0.05, lower=0.04, upper=0.06)
    bn.write_csv(str(folder / 'scores_main.csv'), rows)
    cells, ans = bn.render(str(folder), str(tmp_path / 'p.md'))
    fe = next(c for c in cells if c['curve'] == 'Fe K|300')
    assert fe['cell 1%'] == bn.NO_HELP and ans[0.01]['z'] is None
    assert bn.cell_verdict('not decided', 'meets') == 'not decided'


def test_pymca_is_not_run_on_a_gaussian_line_only():
    g = bn.curve(9.25, bn.register_gauss(9.25), 'gaussian', 1000)
    z = bn.design('Zn K', [1000])[0]
    assert bn.runs_on('pymca:tails=0/bg=s30', g) and bn.runs_on('pymca:tails=0/bg=s30', z) is None
    assert bn.runs_on('p1p3', g) is None and bn.runs_on('template:win=2/series=1', g) is None
    assert [bn.uses_blank(m) for m in bn.METHODS] == [False] * 4 + [True] * 2
    assert not bn.uses_blank('sherpa:stat=cash/bkg=poly')


def _fake_run(folder, misses_below):
    """A run folder by hand: two lines, three signals; without a blank the worst point is 30 photons' worth
    (bias 30 / signal), with one 0.1 %; tight bounds."""
    os.makedirs(folder, exist_ok=True)
    scores, design = [], []
    for fam, e, kind in (('Zn K', 8.631, 'element'), ('Line9.25 K', 9.25, 'gaussian'), ('Fe K', 6.4, 'element')):
        for s in (300.0, 1000.0, 3000.0):
            name = '%s|%g' % (fam, s)
            design.append(dict(curve=name, family=fam, kind=kind, energy_kev=e, signal=s, ci=1, line_box_peak=s,
                               scatter_box_peak=5e4, line_box_top=s / 3, scatter_box_top=1e5))
            bias = (misses_below / s) if fam != 'Fe K' else 0.001
            for m, w in (('p1p3', bias), ('template:win=2/series=1', 0.001)):
                scores.append(dict(curve=name, family=fam, kind=kind, energy_kev=e, signal=s, method=m,
                                   blank='with' if bn.uses_blank(m) else 'without', not_run='', reps=40, worst=w,
                                   lower=w * 0.9, upper=w * 1.1, why=''))
    bn.write_csv(os.path.join(folder, 'scores_main.csv'), scores)
    bn.write_csv(os.path.join(folder, 'design_main.csv'), design)


def test_the_answer_names_the_range_the_elements_and_the_signal(tmp_path):
    _fake_run(tmp_path / 'run', 30.0)          # 30/300 = 10 %, 3 %, 1 %
    page = tmp_path / 'design' / 'blank_need.md'
    rows, ans = bn.render(str(tmp_path / 'run'), str(page))
    a = ans[0.01]
    assert (a['low'], a['high']) == (8.631, 9.25)
    assert a['elements'] == ['Zn K'] and a['gaussians'] == ['9.25']
    assert a['z'] == 1000.0                    # 3 % at 1000 misses; 1 % +- 10 % at 3000 is not decided
    assert ans[0.02]['z'] == 1000.0 and ans[0.005]['z'] == 3000.0
    assert 'between 8.63 and 9.25 keV (Zn K; Gaussian lines at 9.25 keV) at signals up to 1 000' in a['sentence']
    text = page.read_text(encoding='utf-8')
    assert (tmp_path / 'design' / bn.TABLE).is_file()
    for want in ('## The answer', '## The map', '## The chain', 'How each number is found', 'Fe K'):
        assert want in text
    assert str(tmp_path) not in text and ':\\' not in text and '/Users/' not in text     # no path in the page


def test_no_miss_says_so(tmp_path):
    _fake_run(tmp_path / 'run', 0.3)
    _, ans = bn.render(str(tmp_path / 'run'), str(tmp_path / 'p.md'))
    assert ans[0.01]['z'] is None and 'no line tried needs a blank' in ans[0.01]['sentence']


def test_a_small_run_of_the_reader_and_the_template_fit(tmp_path):
    """The whole path (the design, the workers, the blank, the score) on one curve, the reader's p1p3 and the
    template fit, 3 repeats: every scored point has a number and the scores are finite."""
    out = tmp_path / 'run'
    bn.main(['--out', str(out), '--energies', 'Zn K', '--signals', '3000', '--replicates', '3', '--chunk', '3',
             '--jobs', '1', '--methods', 'p1p3,template:win=2/series=1'])
    rows = bn.read_csv(str(out / 'scores_main.csv'))
    assert {r['method'] for r in rows} == {'p1p3', 'template:win=2/series=1'}
    for r in rows:
        assert r['why'] == '' and math.isfinite(float(r['worst'])) and int(r['reps']) == 3
    d = bn.read_csv(str(out / 'design_main.csv'))[0]
    assert float(d['scatter_box_top']) > float(d['scatter_box_peak']) > 0
