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


@pytest.mark.slow                    # about 19 s (#324: over 15 s leaves the quick suite)
def test_a_gaussian_line_is_one_line_of_its_stated_energy():
    c = bn.curve(9.25, bn.gauss_key(9.25), 'gaussian', 1000)
    with bn.gauss_lines([9.25]) as (key,):
        assert bn.mm.family_lines(key, 10.0) == [('Ka1', 9.25, 1.0)]
        assert bn.mm.main_line(key, 10.0)[0] == pytest.approx(9.25)
        spectra, n_line = c.sc.spectra()
        assert max(n_line) == pytest.approx(1000)
        s = spectra[int(np.argmax(n_line))]
        line = bn.mm.photopeak_family(s, key)
        assert np.sum(line) == pytest.approx(1000, rel=0.02)          # photopeak, less the escape and tail
        assert abs(s.energy[int(np.argmax(line))] - 9.25) < 0.03
    assert key not in bn.mm.TABLES['lines']                            # gone again on leaving


def test_the_shared_line_table_is_unchanged_by_the_design_and_a_curve():
    """The Gaussian lines never stay in synthetic.mca_more's shared table: not after design('all'), nor after a
    curve's spectra, box counts and fits."""
    import copy
    before = copy.deepcopy(bn.mm.TABLES['lines'])
    curves = bn.design('all')
    assert bn.mm.TABLES['lines'] == before
    g = next(c for c in curves if c.kind == 'gaussian')
    with bn.gauss_lines(bn._lines_of(g)):
        bn.box_counts(g)
    assert bn.mm.TABLES['lines'] == before
    with bn.gauss_lines([8.0]):
        with bn.gauss_lines([8.0]):               # nested: the inner call adds nothing, so removes nothing
            assert bn.gauss_key(8.0) in bn.mm.TABLES['lines']
        assert bn.gauss_key(8.0) in bn.mm.TABLES['lines']
    assert bn.mm.TABLES['lines'] == before


def test_the_scatter_in_the_box_takes_off_every_part_of_the_family():
    """box_counts' scatter is the expected counts less every part of the line's family (escapes, tail and shelf
    too), so it is the same at every signal; less only the photopeak, it would grow with the line."""
    lo, hi = [bn.box_counts(bn.design('Zn K', [s])[0]) for s in (1000, 100000)]
    assert hi['scatter_box_top'] == pytest.approx(lo['scatter_box_top'], rel=1e-9)
    assert hi['scatter_box_peak'] == pytest.approx(lo['scatter_box_peak'], rel=1e-9)
    assert hi['line_box_peak'] == pytest.approx(100 * lo['line_box_peak'], rel=1e-9)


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


def _other_streams():
    """Every seed index of the other benches' streams (the second entry of their default_rng keys, or the whole
    key's stream entry): the shootout's conditions and XFNTR series, the template's offset on them, xrf_trend's
    2 000 000 + ti on both benches, the real blanks' 13, the models' 15, xrf_real_series' 14, the walkthrough's 21,
    xrf_detect's 5200 / 5201, xrf_surface_excess' 5300 / 5301 and the EXAFS benches' conditions."""
    import xrf_trend as tr
    import xrf_exafs as xe
    import xrf_exafs_range as xr
    n = max(len(bn.xs.conditions()), len(bn.xs.series_conditions()), len(xe.conditions()),
            len(xr.conditions()[1]))
    out = set(range(n))
    out |= {ts.TEMPLATE_OFFSET + i for i in range(n)}
    for bench in ('synthetic', 'blanks'):
        out |= {tr.TREND_OFFSET + i for i in range(len(list(tr.design(bench))))}
    out |= {13, 14, 15, 21, 5200, 5201, 5300, 5301}
    return out


def test_seed_indices_are_unique_and_never_another_streams():
    curves = bn.design('all')
    data = [c.ci for c in curves]
    blank = [ts.TEMPLATE_OFFSET + c.ci for c in curves]     # xrf_template_source's blank of each curve
    assert len(set(data)) == len(data)
    assert not set(blank) & set(data)                       # no blank index is any curve's data index
    others = _other_streams()
    assert not set(data) & others and not set(blank) & others
    # and the template source finds each curve's own index, so the blank it draws is that one
    c = curves[0]
    bn.register(c)
    assert ts._find(c.sc.cond)[1] == c.ci
    # a slice draws what the full run draws: the index depends only on the curve
    one = bn.design('Zn K', [3000])[0]
    assert one.ci == next(x.ci for x in curves if x.name == one.name)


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
    g = bn.curve(9.25, bn.gauss_key(9.25), 'gaussian', 1000)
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
    assert ('needed for lines from 8.63 to 9.25 keV (Zn K and the Gaussian line at 9.25 keV) at signals up to '
            "1 000 photons at the curve's peak.") in a['sentence']
    _assert_short(a['sentence'], 0.01)
    text = page.read_text(encoding='utf-8')
    assert (tmp_path / 'design' / bn.TABLE).is_file()
    for want in ('## The answer', '## The map', '## The chain', 'How each number is found', 'Fe K'):
        assert want in text
    assert str(tmp_path) not in text and ':\\' not in text and '/Users/' not in text     # no path in the page


def test_no_miss_says_so(tmp_path):
    _fake_run(tmp_path / 'run', 0.3)
    _, ans = bn.render(str(tmp_path / 'run'), str(tmp_path / 'p.md'))
    a = ans[0.01]
    assert a['z'] is None and a['sentence'].endswith(', no cell tried is shown to need a blank.')
    assert a['sentence'].startswith(bn.SYSTEMATIC % '1 %')
    assert ('(line x signal, 9 in all): blank needed 0; no blank needed 9; not decided 0; every fit misses and the '
            'blank does no better 0; a refusal counted as a miss 0') in a['counts_line']
    assert '- **Not decided**: none.' in a['details']


def test_undecided_cells_are_counted_and_named_never_called_not_needed(tmp_path):
    folder = tmp_path / 'run'
    _fake_run(folder, 0.3)
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    for r in rows:
        if r['curve'] in ('Zn K|300', 'Zn K|1000') and r['method'] == 'p1p3':
            r.update(worst=0.01, lower=0.001, upper=0.03)        # straddles 1 %: not decided
    bn.write_csv(str(folder / 'scores_main.csv'), rows)
    _, ans = bn.render(str(folder), str(tmp_path / 'p.md'))
    a = ans[0.01]
    assert a['undecided'] == [('Zn K', [300.0, 1000.0])]
    assert '- **Not decided**: 300, 1 000 photons on Zn K.' in a['details']
    assert 'no blank needed 7; not decided 2;' in a['counts_line']
    assert 'Zn K' not in a['sentence']
    zn = next(p for p in a['per_energy'] if p['family'] == 'Zn K')
    assert zn['meets'] == [3000.0] and zn['not_decided'] == [300.0, 1000.0]


def test_the_noise_free_fit_decides_whatever_the_repeats():
    """A method whose noise-free worst point is 0.8 % meets 1 % and misses 0.5 %, at 4 repeats as at 40, where the
    repeats alone would leave it undecided; a noise-free fit the repeats contradict, or the Bayesian sampler's,
    does not decide."""
    T = _truth()
    tilt = 0.008 * np.linspace(-1, 1, QZ)
    nf = [('c', k, 'm', (1 + tilt[k]) * T[k], T[k], 1.0) for k in range(QZ)]
    for reps in (4, 40):
        rng = np.random.default_rng(reps)
        s, _ = bn.score_curve(_rows(1 + tilt + rng.normal(0, 0.02, (reps, QZ)), T), QZ, nf, 'p1p3')
        assert s['decided_by'] == 'noise-free' and s['nf_agrees']
        assert s['nf_worst'] == pytest.approx(0.008, rel=0.05)
        assert bn.verdict(s, 0.01) == 'meets' and bn.verdict(s, 0.005) == 'misses'
        assert s['lower'] < 0.01 < s['upper']                  # the repeats alone: not decided
        for m in ('bayes:win=2/series=1/width=detector',) + bn.WITH_BLANK:
            b, _ = bn.score_curve(_rows(1 + tilt + rng.normal(0, 0.02, (reps, QZ)), T), QZ, nf, m)
            assert b['decided_by'] == 'repeats' and bn.verdict(b, 0.01) == 'not decided', m
    rng = np.random.default_rng(9)
    bent = 1 + 0.05 * np.linspace(-1, 1, QZ)                  # the repeats show 5 %, the noise-free fit 0.8 %
    s, _ = bn.score_curve(_rows(bent + rng.normal(0, 0.002, (40, QZ)), T), QZ, nf, 'p1p3')
    assert s['nf_agrees'] is False and s['decided_by'] == 'repeats' and bn.verdict(s, 0.01) == 'misses'


def test_the_scale_variance_is_in_each_points_error():
    """The SE after the free scale: for a point outside the scale, se² + r² var(s) (larger than se alone); the
    per-point degrees of freedom follow each point's own values."""
    mean = np.array([1.0, 1.0, 1.0, 2.0])
    se = np.array([0.1, 0.1, 0.1, 0.1])
    w = np.array([100.0, 100.0, 100.0, 0.0])                  # the last point is not in the scale
    s, b, e = bn._after_scale(mean, se, w)
    var_s = 0.01 / 3
    assert s == pytest.approx(1.0) and b[3] == pytest.approx(1.0)
    assert e[3] == pytest.approx(math.sqrt(0.01 + 4 * var_s))
    assert e[0] == pytest.approx(math.sqrt(0.01 + var_s - 2 * var_s))   # in the scale: its covariance takes off
    T = _truth()
    r = np.ones((10, QZ))
    r[:3, 4] = np.nan                                          # 7 values at point 4: q for 6 degrees of freedom
    rng = np.random.default_rng(3)
    s, pts = bn.score_curve(_rows(r + rng.normal(0, 0.01, (10, QZ)), T), QZ)
    assert s['upper'] is not None
    n_use = sum(p['q'] is not None for p in pts)
    assert n_use == s['points']
    assert pts[4]['q'] == pytest.approx(bn.bound_sds(n_use, 6))
    for k, p in enumerate(pts):
        if p['q'] is not None and k != 4:
            assert p['q'] == pytest.approx(bn.bound_sds(n_use, 9))


def test_pymca_is_in_no_verdict_and_shown_apart(tmp_path):
    assert [bn.in_verdict(m) for m in bn.METHODS] == [True, True, True, False, True, True]
    folder = tmp_path / 'run'
    _fake_run(folder, 0.3)
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    extra = []
    for r in rows:
        if r['method'] == 'p1p3':
            x = dict(r, method='pymca:tails=0/bg=s30', worst=0.0001, lower=0.0, upper=0.0002)
            if r['kind'] == 'gaussian':
                x.update(not_run=1, worst='', lower='', upper='')
            extra.append(x)
            if r['curve'] == 'Zn K|300':
                r.update(worst=0.05, lower=0.04, upper=0.06)  # p1p3 misses; PyMca would meet, but is not counted
    bn.write_csv(str(folder / 'scores_main.csv'), rows + extra)
    cells, _ = bn.render(str(folder), str(tmp_path / 'p.md'))
    zn = next(c for c in cells if c['curve'] == 'Zn K|300')
    assert zn['without 1%'] == 'misses' and zn['cell 1%'] == bn.NEEDED
    assert zn['pymca:tails=0/bg=s30 1%'] == 'meets'
    text = (tmp_path / 'p.md').read_text(encoding='utf-8')
    assert '**`pymca:tails=0/bg=s30` on its own**' in text and 'is in no verdict' in text


@pytest.mark.slow                    # about 21 s (#324)
def test_a_small_run_of_the_reader_and_the_template_fit(tmp_path):
    """The whole path (the design, the workers, the blank, the score) on one curve, the reader's p1p3 and the
    template fit, 3 repeats: every scored point has a number and the scores are finite."""
    out = tmp_path / 'run'
    bn.main(['--out', str(out), '--energies', 'Zn K', '--signals', '3000', '--replicates', '3', '--chunk', '3',
             '--jobs', '1', '--methods', 'p1p3,template:win=2/series=1', '--max-replicates', '3'])
    rows = bn.read_csv(str(out / 'scores_main.csv'))
    assert {r['method'] for r in rows} == {'p1p3', 'template:win=2/series=1'}
    for r in rows:
        assert r['why'] == '' and math.isfinite(float(r['worst'])) and int(r['reps']) == 3
    d = bn.read_csv(str(out / 'design_main.csv'))[0]
    assert float(d['scatter_box_top']) > float(d['scatter_box_peak']) > 0


def test_no_blank_method_is_ever_decided_by_an_exact_blank(monkeypatch):
    """The fits with a blank are decided by their repeats: no noise-free fit is run for them (an exact blank removes
    the blank's own noise, the very error a measured blank brings), the template source is never asked for an
    exact blank, and a noise-free row handed to their score does not decide it."""
    for m in bn.WITH_BLANK:
        assert bn.uses_blank(m) and not bn.noise_free_sound(m) and not bn.gets_noise_free_fit(m)
    for m in ('p1p3', 'p1p2p3', 'pymca:tails=0/bg=s30'):
        assert bn.noise_free_sound(m) and bn.gets_noise_free_fit(m)
    assert not bn.noise_free_sound('bayes:win=2/series=1/width=detector')
    assert bn.ts._ctx.__module__ == 'xrf_template_source'          # the source's own context: nothing adds 'exact'
    assert not hasattr(bn, 'noise_free')
    c = bn.design('Zn K', [3000])[0]
    bn.register(c)
    assert bn.ts.template_parts(c.sc.cond, None)[3] is True          # the blank a fit gets is a draw
    called, asked = [], []
    monkeypatch.setattr(bn.xt, 'run_method', lambda m, cond, spectra, counts: called.append(m) or
                        [(1.0, 1.0)] * len(spectra))
    real = bn.ts.template_parts
    monkeypatch.setattr(bn.ts, 'template_parts', lambda *a, **k: asked.append(a) or real(*a, **k))
    _, rows = bn.run_noise_free((c, ['p1p3'] + list(bn.WITH_BLANK)))
    assert called == ['p1p3'] and not asked
    assert {r[2] for r in rows} == {'p1p3'}


def _boxes(line_top, scatter_top):
    line = np.linspace(3 * line_top, line_top, QZ)
    return line, np.full(QZ, float(scatter_top))


def _n_formula(sd, replicates, cap, chunk, target=bn.DESIGN_TARGET):
    n = replicates
    for _ in range(3):
        q = bn.bound_sds(20, max(n - 1, 1))
        n = min(max(int(math.ceil((q * sd / (target / 3)) ** 2)), replicates), cap)
    return int(min(cap, chunk * math.ceil(n / chunk)))


def test_repeats_for_at_100_and_100000_photons_the_cap_and_the_chunks(monkeypatch):
    """The repeats of a method decided by its repeats: from the predicted SD at the weakest scored point (with the
    blank's variance for a fit with a blank), at least --replicates, at most the cap, rounded up to whole chunks."""
    c = bn.design('Zn K', [1000])[0]
    bayes, tmpl = 'bayes:win=2/series=1/width=detector', 'template:win=2/series=1'
    assert bn.repeats_for('p1p3', c, 40, 1000, 10) == 40              # decided by its noise-free fit: as asked
    # 100 photons at the peak (33 at the weakest scored point) under 2000 scatter counts: SD 1.4, the cap
    monkeypatch.setattr(bn, 'point_boxes', lambda c: _boxes(33.0, 2000.0))
    assert bn.predicted_sd(c) == pytest.approx(math.sqrt(2033.0) / 33.0)
    assert bn.predicted_sd(c, blank=True) == pytest.approx(math.sqrt(4033.0) / 33.0)
    assert bn.repeats_for(bayes, c, 40, 1000, 10) == 1000
    assert bn.repeats_for(tmpl, c, 40, 1000, 10) == 1000
    assert bn.repeats_for(bayes, c, 40, 995, 10) == 995               # the cap, even off the chunks
    # 100 000 photons (32 900 at the weakest point): SD 0.0058, the floor of 40
    monkeypatch.setattr(bn, 'point_boxes', lambda c: _boxes(32900.0, 2000.0))
    sd = math.sqrt(34900.0) / 32900.0
    assert _n_formula(sd, 40, 1000, 10) == 40
    assert bn.repeats_for(bayes, c, 40, 1000, 10) == 40
    # in between: the formula, rounded up to whole chunks; the blank's variance asks for more
    monkeypatch.setattr(bn, 'point_boxes', lambda c: _boxes(3290.0, 2000.0))
    sd, sdb = math.sqrt(5290.0) / 3290.0, math.sqrt(7290.0) / 3290.0
    nb, nt = bn.repeats_for(bayes, c, 40, 1000, 10), bn.repeats_for(tmpl, c, 40, 1000, 10)
    assert nb == _n_formula(sd, 40, 1000, 10) and nt == _n_formula(sdb, 40, 1000, 10)
    assert 40 < nb < nt < 1000 and nb % 10 == 0 and nt % 10 == 0
    q = bn.bound_sds(20, nb - 1)
    assert q * sd / math.sqrt(nb) < bn.DESIGN_TARGET / 3               # the design: q SE < 1 % / 3
    assert bn.repeats_for(bayes, c, 40, 1000, 25) % 25 == 0
    assert bn.repeats_for(bayes, c, 40, 1000, 7, sd=sd) == _n_formula(sd, 40, 1000, 7)


def test_a_method_undecided_at_the_cap_is_left_out_of_the_group_and_named(tmp_path):
    t = 0.01
    capped = dict(_row('bayes', 0.03, 0.002), capped=1)
    assert bn.left_out([capped, _row('a', 0.05, 0.03)], t) == ['bayes']
    assert bn.group_verdict([_row('a', 0.05, 0.03), _row('b', 0.04, 0.02), capped], t) == ('misses', 'b')
    assert bn.group_verdict([_row('a', 0.05, 0.03), dict(_row('bayes', 0.03, 0.002))], t)[0] == 'not decided'
    decides = dict(_row('bayes', 0.05, 0.02), capped=1)                # its lower bound decides: it stays in
    assert bn.left_out([decides], t) == [] and bn.group_verdict([decides], t)[0] == 'misses'
    assert bn.group_verdict([capped], t)[0] == 'not decided'           # every method left out: not decided
    folder = tmp_path / 'run'
    _fake_run(folder, 30.0)
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    extra = [dict(r, method='bayes:win=2/series=1/width=detector', worst=0.01, lower=0.001, upper=0.03, capped=1)
             for r in rows if r['method'] == 'p1p3']
    bn.write_csv(str(folder / 'scores_main.csv'), rows + extra)
    cells, ans = bn.render(str(folder), str(tmp_path / 'p.md'))
    zn = next(c for c in cells if c['curve'] == 'Zn K|300')
    assert zn['without 1%'] == 'misses' and zn['cell 1%'] == bn.NEEDED
    assert zn['left out 1%'] == 'bayes:win=2/series=1/width=detector'
    assert ans[0.01]['z'] == 1000.0
    assert (next(x for x in ans[0.01]['details'] if 'Bayesian' in x) ==
            '    - Bayesian fit (`bayes:win=2/series=1/width=detector`): 300–3 000 photons on Fe K, Zn K, Line9.25 K.')
    assert 'bayes' not in ans[0.01]['sentence']
    text = (tmp_path / 'p.md').read_text(encoding='utf-8')
    assert 'sized for a 1 % design target' in text and '0.67 x this 0.5 % target' in text
    # every blank fit left out at the cap: the cell is not decided, not "the blank does no better"
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    for r in rows:
        if r['curve'] == 'Zn K|300' and r['method'] == 'template:win=2/series=1':
            r.update(worst=0.01, lower=0.001, upper=0.03, capped=1)
    bn.write_csv(str(folder / 'scores_main.csv'), rows)
    cells, _ = bn.render(str(folder), str(tmp_path / 'p.md'))
    zn = next(c for c in cells if c['curve'] == 'Zn K|300')
    assert zn['without 1%'] == 'misses' and zn['with 1%'] == 'not decided' and zn['cell 1%'] == 'not decided'


def test_refusals_are_counted_and_named_and_the_target_is_on_the_systematic_error(tmp_path):
    folder = tmp_path / 'run'
    _fake_run(folder, 0.3)
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    for r in rows:
        if r['curve'] == 'Fe K|300' and r['method'] == 'p1p3':
            r.update(worst='', lower='', upper='', why='fails: 3 scored point(s) without a number')
    bn.write_csv(str(folder / 'scores_main.csv'), rows)
    cells, ans = bn.render(str(folder), str(tmp_path / 'p.md'))
    fe = next(c for c in cells if c['curve'] == 'Fe K|300')
    assert fe['without 1%'] == 'misses' and fe['refused 1%'] == 'p1p3'
    a = ans[0.01]
    assert a['refused'] == [('Fe K', 300.0, 'p1p3')]
    assert a['counts_line'].endswith('a refusal counted as a miss 1 (each also counted before).')
    assert '    - `p1p3`: 300 photons on Fe K.' in a['details']
    assert a['sentence'].startswith('For a 10 keV beam and a 1 % target on the systematic error (the worst '
                                    "point's bias after one free scale; counting noise not included)")


def test_the_repeats_use_the_design_weights_as_the_noise_free_fit():
    """One definition of the worst point after one free scale: with the design weights given, the repeats' scale
    is their weighted mean, and a noise-free row set's own weights are the same."""
    T = _truth()
    tilt = 0.02 * np.linspace(-1, 1, QZ)
    rng = np.random.default_rng(4)
    R = 1 + tilt + rng.normal(0, 0.001, (40, QZ))
    w = np.linspace(1.0, 5.0, QZ)
    s, _ = bn.score_curve(_rows(R, T), QZ, None, 'p1p3', w)
    scored = T >= bn.SCORED_SHARE * T.max()
    m = R.mean(axis=0)
    want = np.sum(np.where(scored, w, 0) * m) / np.sum(np.where(scored, w, 0))
    assert s['scale'] == pytest.approx(want, rel=1e-9)
    assert s['worst'] == pytest.approx(np.max(np.abs(m[scored] / want - 1)), rel=1e-9)
    nf = [('c', k, 'p1p3', (1 + tilt[k]) * T[k], T[k], w[k]) for k in range(QZ)]
    s2, _ = bn.score_curve(_rows(R, T), QZ, nf, 'p1p3')
    assert s2['scale'] == pytest.approx(want, rel=1e-9)



def _assert_short(sentence, target):
    """The answer's first line: one short sentence, on the systematic error, naming the range, the lines and the
    highest signal, and no undecided cell, refusal or method."""
    assert sentence.startswith(bn.SYSTEMATIC % ('%g %%' % (100 * target)))
    assert sentence.count('. ') == 0 and sentence.endswith('.') and len(sentence.split()) <= 70
    assert ' a Qz-sweep blank on clean water is needed for lines from ' in sentence
    assert "photons at the curve's peak." in sentence
    for word in ('not decided', 'refus', 'left out', 'p1p3', 'bayes', 'template', 'Of the'):
        assert word not in sentence


def _expand(text, per, grid):
    """The cells (line, signal) a compact list ('300–3 000 photons on every line up to 7.47 keV but Ca K; ...')
    stands for: the inverse of the page's grouping."""
    order = [p['family'] for p in per]
    energy = {p['family']: p['energy_kev'] for p in per}
    cells = set()
    if text == 'none':
        return cells
    for group in text.split('; '):
        sigs, lines = group.split(' photons on ')
        ss = []
        for tok in sigs.split(', '):
            if '–' in tok:
                a, b = (float(x.replace(' ', '')) for x in tok.split('–'))
                ss += [g for g in grid if a <= g <= b]
            else:
                ss.append(float(tok.replace(' ', '')))
        if lines.startswith('every line'):
            head, _, but = lines.partition(' but ')
            lo, hi = -1.0, 99.0
            if ' up to ' in head:
                hi = float(head.split(' up to ')[1].split()[0])
            elif ' from ' in head:
                lo, hi = (float(x) for x in head.split(' from ')[1].replace(' keV', '').split(' to '))
            fs = [f for f in order if lo - 0.005 <= energy[f] <= hi + 0.005 and f not in but.split(', ')]
        else:
            fs = lines.split(', ')
        cells |= {(f, s) for f in fs for s in ss}
    return cells


def _item(details, lead):
    line = next(x for x in details if x.startswith(lead))
    return line[len(lead):].rstrip('.')


def test_the_compact_lists_stand_for_exactly_their_cells():
    per = [dict(family='L%d' % i, energy_kev=3.0 + 0.25 * i) for i in range(12)]
    grid = [100.0, 300.0, 1000.0, 3000.0, 10000.0]
    rng = np.random.default_rng(3)
    for trial in range(200):
        n = int(rng.integers(1, 40))
        cells = {(per[int(rng.integers(0, 12))]['family'], grid[int(rng.integers(0, 5))]) for _ in range(n)}
        if trial % 3 == 0:          # a block of every line at some signals, with a few holes
            cells |= {(p['family'], s) for p in per[:9] for s in grid[1:4]} - {('L4', 300.0), ('L7', 1000.0)}
        text = bn._cells_text(sorted(cells), per, grid)
        assert _expand(text, per, grid) == cells, text
    assert bn._cells_text([], per, grid) == 'none'
    assert bn._span([300.0, 1000.0, 3000.0, 100000.0], grid + [30000.0, 100000.0]) == '300–3 000, 100 000'
    assert bn._lines_text(['L0', 'L1', 'L2', 'L4', 'L5'], per) == 'every line up to 4.25 keV but L3'


def test_the_answer_is_short_then_counts_then_lists_and_every_cell_is_on_the_page(tmp_path):
    """The short sentence, then one line of counts, then the lists (undecided, the blank no better, refusals and
    left-out methods by method), then where no blank is needed: every such cell is on the page."""
    folder = tmp_path / 'run'
    _fake_run(folder, 30.0)
    rows = bn.read_csv(str(folder / 'scores_main.csv'))
    for r in rows:
        if r['curve'] == 'Zn K|3000' and r['method'] == 'p1p3':
            r.update(worst=0.01, lower=0.001, upper=0.03)                         # not decided
        if r['curve'] == 'Fe K|300':
            r.update(worst=0.05, lower=0.04, upper=0.06)                          # the blank no better
        if r['curve'] == 'Line9.25 K|300' and r['method'] == 'p1p3':
            r.update(worst='', lower='', upper='', why='fails: 3 scored point(s) without a number')
    extra = [dict(r, method='bayes:win=2/series=1/width=detector', worst=0.01, lower=0.001, upper=0.03, capped=1)
             for r in rows if r['method'] == 'p1p3' and r['curve'] in ('Fe K|1000', 'Fe K|3000', 'Zn K|1000')]
    bn.write_csv(str(folder / 'scores_main.csv'), rows + extra)
    page = tmp_path / 'p.md'
    cells, ans = bn.render(str(folder), str(page))
    text = page.read_text(encoding='utf-8')
    a = ans[0.01]
    _assert_short(a['sentence'], 0.01)
    assert a['block'][0] == a['sentence'] and a['block'][2] == a['counts_line']
    c = a['counts']
    assert c['cells'] == 9 == c['needed'] + c['meets'] + c['not_decided'] + c['no_help'] + c['no_fit']
    assert a['counts_line'] == ('**Cells** (line x signal, 9 in all): blank needed %d; no blank needed %d; not '
                                'decided %d; every fit misses and the blank does no better %d; a refusal counted '
                                'as a miss %d (each also counted before).'
                                % (c['needed'], c['meets'], c['not_decided'], c['no_help'], c['refused']))
    assert (c['not_decided'], c['no_help'], c['refused']) == (2, 1, 1)
    per, grid = a['per_energy'], sorted({r['signal'] for r in cells})
    want = {'- **Not decided**: ': {(p['family'], s) for p in per for s in p['not_decided']},
            '- **Every fit misses and the blank does no better**: ': {(p['family'], s) for p in per
                                                                       for s in p['no_help']},
            '    - `p1p3`: ': {(f, s) for f, s, m in a['refused'] if 'p1p3' in m.split(',')},
            '    - Bayesian fit (`bayes:win=2/series=1/width=detector`): ': {(f, s) for f, s, m in a['left_out']
                                                                             if 'bayes' in m}}
    assert want['- **Not decided**: '] == {('Zn K', 3000.0), ('Line9.25 K', 3000.0)}
    assert want['    - `p1p3`: '] == {('Line9.25 K', 300.0)}
    assert want['    - Bayesian fit (`bayes:win=2/series=1/width=detector`): '] == {
        ('Fe K', 1000.0), ('Fe K', 3000.0), ('Zn K', 1000.0)}
    for lead, cells_ in want.items():
        assert _expand(_item(a['details'], lead), per, grid) == cells_, lead
    for line in a['block']:
        assert line in text                                                       # all of it on the page
    assert a['elsewhere'].startswith('**Where no blank is needed.** Below 8.63 keV (Zn K, the lowest line needing '
                                     'a blank), the one line meets the target')
    assert 'Fe K (the blank does no better at 300)' in a['elsewhere']
    sec = text[text.index('### 1 % target'):text.index('### 2 % target')]
    assert sec.index(a['sentence']) < sec.index(a['counts_line']) < sec.index(a['details'][2]) < sec.index(
        a['elsewhere'])
