"""The scatter's pieces and its wiring into fit_elements, one by one (#632, the ladder of per-element line
models; rungs 4 and 5, the scatter peak held): the shift's sign, the sizing window, the rate kernel's moments, the
rates per element, the held scatter in every model and refit, the dead-time factors, ``scatter_lines``, the sizing
fit and the shape fit's tests. The tests review of the pull request wrote them: each catches a one-line mutation that
tests/test_scatter.py let through. They reuse test_scatter.py's helpers. Quick: about 10 s in all on one process."""
import math

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import peaks
from lss_core.fitcore import scatter as S
from test_scatter import EDGE, LINE, TRUE, drawn, edge_scan, elements_fit, true_shape, window_share

LAW = dict(dr=(0.05, 0.2), shift=(0.004, 0.01), sigma=(0.01, 0.03), fhigh=(0.02, 0.06), lhigh=(0.08, 0.1),
           flow=(0.01, 0.03), llow=(0.05, 0.06))
WINDOW = (LINE - 0.4, LINE + 0.4)


def _shape(offset=0.0, ok=True, words=(), **kw):
    P = dict(TRUE, offset=offset, **kw)
    return S.ScatterShape(EDGE, P, {k: 0.0 for k in P}, 0.0, 1, ok=ok, words=list(words))


def _logit(p):
    return math.log(p / (1 - p))


def _inv_logit(z):
    return 1 / (1 + math.exp(-z))


def _options(**kw):
    opt = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1, x_range=WINDOW,
                           centres=(LINE,))
    return E.ElementsOptions(line_options=opt, strip_escapes=False, **kw).check()


# ---- the shift's sign
def test_the_shapes_shift_is_minus_its_offset_and_moves_the_parts_up():
    sh = _shape(offset=-0.02)
    assert sh.shift == pytest.approx(0.02)
    x = np.arange(1200) * 0.01
    e0 = EDGE + 0.2
    fe0, _ = S.scatter_parts(x, e0, true_shape())
    fe, _ = S.scatter_parts(x, e0, sh)
    np.testing.assert_allclose(fe, S.scatter_parts(x, e0, true_shape(), shift=0.02)[0], rtol=0, atol=1e-12)
    m = np.abs(x - e0) < 0.3
    centre = lambda f: float(np.sum(x[m] * f[m]) / f[m].sum())          # noqa: E731
    assert abs(centre(fe) - centre(fe0) - 0.02) < 1e-3


def test_held_scatter_starts_from_the_shapes_shift():
    # the shape's shift (50 eV) is the start; the point's fit moves it by at most 80 eV, so a sign slip cannot be
    # undone by the fit
    dk = 0.05
    x, y, scatter, _ = drawn(EDGE + 0.2, offset=-dk, seed=61)
    h = S.held_scatter(x, y, EDGE + 0.2, LINE + dk, _shape(offset=-dk))
    assert abs(h.shift - dk) < 0.002 and abs(window_share(x, h.scatter, scatter)) < 0.015 and not h.words
    x, y, _, _ = drawn(EDGE + 0.2, offset=-0.12, seed=67)       # 120 eV off: the fit stops at its limit, and says so
    h = S.held_scatter(x, y, EDGE + 0.2, LINE + 0.12, true_shape())
    assert abs(h.shift - S.SHIFT_LIM) < 0.002 and any('80 eV limit' in w for w in h.words)


# ---- the sizing window
def test_the_sizing_window_starts_above_the_line():
    sh = true_shape()
    e0 = EDGE + 0.2
    x, y, _, _ = drawn(e0, seed=60)
    h = S.held_scatter(x, y, e0, LINE, sh)                       # the line far below: from E0 - 0.5 keV
    assert abs(h.window[0] - (e0 - S.SIZE_LO)) < 0.011 and abs(h.window[1] - (e0 + S.SIZE_HI)) < 0.011
    line = e0 - 0.7                                              # a line 0.7 keV below the beam: from line + 0.45
    h = S.held_scatter(x, y, e0, line, sh)
    assert line + S.LINE_GAP < h.window[0] < line + S.LINE_GAP + 0.011


def test_the_sizes_are_the_elastic_and_compton_photons():
    e0 = EDGE + 0.2
    x = np.arange(1200) * 0.01
    fe, fc = S.scatter_parts(x, e0, true_shape())
    y = np.random.default_rng(62).poisson(1e6 * fe + 4e5 * fc + 1.0).astype(float)
    h = S.held_scatter(x, y, e0, LINE, true_shape())
    np.testing.assert_allclose(h.sizes, (1e6, 4e5), rtol=0.01)


def test_the_sizing_fit_is_the_columns_fit_and_its_deviance_per_degree_of_freedom():
    e0 = EDGE + 0.2
    x, y, _, _ = drawn(e0, seed=66)
    sh = true_shape()
    h = S.held_scatter(x, y, e0, LINE, sh, shift=0.0)
    m = (x >= h.window[0]) & (x <= h.window[1])
    fe, fc = S.scatter_parts(x, e0, sh, 0.0)
    nu = S.nuisance_columns(x, e0, LINE, 0.0, m, S._clamped(sh)['noise'])
    mu, c, dev, nfree = S.target_fit(y[m], [fe[m], fc[m]] + [q[m] for q in nu])
    assert h.fitdev == pytest.approx(dev / (m.sum() - nfree), rel=1e-6)
    np.testing.assert_allclose(h.sizes, c[:2], rtol=1e-6)
    u = x > e0 - 2.39                                            # scatter_parts' default reach (held_scatter's: further)
    np.testing.assert_allclose(h.scatter[u], (c[0] * fe + c[1] * fc)[u], rtol=1e-6, atol=1e-9)


def test_target_fit_is_poisson_maximum_likelihood():
    # at a Poisson maximum the score of each nonzero size is zero: sum col (1 - y / mu) = 0 (low counts, where the
    # first pass's weights 1 / y alone would not be)
    t = np.linspace(0, 1, 300)
    cols = [np.exp(-(t - 0.4) ** 2 / 0.005), np.ones_like(t), t]
    y = np.random.default_rng(63).poisson(20 * cols[0] + 3 + 2 * t).astype(float)
    mu, c, dev, nfree = S.target_fit(y, cols)
    assert nfree == 3
    for j in range(3):
        assert abs(np.sum(cols[j] * (1 - y / mu))) < 1e-3 * np.sum(cols[j]), j
    np.testing.assert_allclose(mu, np.array(cols).T @ c, rtol=1e-9)


# ---- the shape fit's verdict and start (the fit itself canned: the slow test alone runs it)
def _canned_fit(seen, logr, dev, dof=100):
    def fit(self, p0=None, angles=(70.0, 95.0, 120.0)):
        seen.append((None if p0 is None else dict(zip(self.names, p0)), tuple(angles)))
        p = self.start()[0]
        p[self.names.index('logR')] = logr
        return p, np.full(len(p), 0.1), float(dev), dof
    return fit


def test_fit_scatter_shape_flags_a_failed_fit_and_starts_from_another_shape(monkeypatch):
    x, y, seen = np.arange(1200) * 0.01, np.ones(1200), []
    monkeypatch.setattr(S._Scatter, 'fit', _canned_fit(seen, 0.0, 120.0))
    sh = S.fit_scatter_shape(x, y, EDGE - 0.1)
    assert sh.ok and not sh.words and sh.errors['logR'] == pytest.approx(0.1 * math.sqrt(1.2))   # x sqrt(dev/dof)
    assert seen[-1] == (None, (70.0, 95.0, 120.0))
    monkeypatch.setattr(S._Scatter, 'fit', _canned_fit(seen, S.LOGR_BOUND, 100.0))
    sh = S.fit_scatter_shape(x, y, EDGE - 0.1)
    assert not sh.ok and 'ratio at its bound' in sh.words[0]
    monkeypatch.setattr(S._Scatter, 'fit', _canned_fit(seen, 0.0, 101.0 * 100))
    sh = S.fit_scatter_shape(x, y, EDGE - 0.1)
    assert not sh.ok and 'deviance/dof 101' in sh.words[0]
    other = _shape(angle=120.0, noise=0.13, tail=0.02, offset=0.01)
    monkeypatch.setattr(S._Scatter, 'fit', _canned_fit(seen, 0.0, 100.0))
    S.fit_scatter_shape(x, y, EDGE - 0.1, start=other)
    p0, angles = seen[-1]
    assert angles == (120.0,) and p0['noise'] == 0.13 and p0['tail'] == 0.02 and p0['offset'] == 0.01


# ---- the count rate's blur
def test_the_rate_kernel_is_centred_and_as_wide_as_asked():
    step, s, mu = 0.01, 0.02, 0.01
    k = S.rate_kernel([mu, math.log(s), -12.0, math.log(0.1), -12.0, math.log(0.1)], step=step)
    assert len(k) % 2 == 1                                       # odd: np.convolve(..., 'same') keeps it centred
    keps = (np.arange(len(k)) - len(k) // 2) * step
    m1 = float(np.sum(k * keps))
    assert abs(m1 - mu) < 1e-5
    assert abs(float(np.sum(k * (keps - m1) ** 2)) - (s ** 2 + step ** 2 / 12)) < 0.02 * s ** 2
    fp, lp, fm, lm = 0.1, 0.05, 0.05, 0.03                       # the tails move the mean by fp lp - fm lm
    k = S.rate_kernel([mu, math.log(s), _logit(fp), math.log(lp), _logit(fm), math.log(lm)], step=step)
    want = mu + fp * lp - fm * lm
    assert abs(float(np.sum(k * keps)) - want) < 2e-4
    d = np.zeros(301)
    d[150] = 1.0
    b = np.convolve(d, k, 'same')                                # as held_scatter applies it
    assert abs((float(np.sum(np.arange(301) * b)) - 150) * step - want) < 2e-4
    wide = S.rate_kernel([0.0, math.log(0.3), -2.0, math.log(0.2), -2.0, math.log(0.2)])
    assert abs(wide.sum() - 1) < 1e-12                           # sum 1 also where the blur reaches the grid's ends


def test_the_rate_law_scales_and_interpolates_every_parameter():
    law = S.RateLaw(**LAW)
    th = law.th(0.025)                                           # half the first row: shift, sigma, both shares halved
    assert th[0] == pytest.approx(0.002) and math.exp(th[1]) == pytest.approx(0.005)
    assert _inv_logit(th[2]) == pytest.approx(0.01) and _inv_logit(th[4]) == pytest.approx(0.005)
    assert math.exp(th[3]) == pytest.approx(0.08) and math.exp(th[5]) == pytest.approx(0.05)
    th = law.th(0.125)                                           # halfway between the rows
    assert th[0] == pytest.approx(0.007) and math.exp(th[1]) == pytest.approx(0.02)
    assert _inv_logit(th[2]) == pytest.approx(0.04) and _inv_logit(th[4]) == pytest.approx(0.02)
    assert math.exp(th[3]) == pytest.approx(0.09) and math.exp(th[5]) == pytest.approx(0.055)


# ---- the below-edge sum
def test_below_edge_sum_leaves_out_points_near_the_edge_and_missing_ones():
    x = np.arange(1200) * 0.01
    pts = [(x, np.ones(1200))] * 4 + [None]
    beams = [EDGE - 0.1, EDGE - 0.02, EDGE + 0.1, float('nan'), EDGE - 0.2]
    xs, ys, e0, n = S.below_edge_sum(pts, beams, EDGE)
    assert n == 1 and e0 == pytest.approx(EDGE - 0.1)


# ---- the wiring in fit_elements (recorded at held_scatter and the rate law: no line fits, quick)
@pytest.fixture(scope='module')
def scan5():
    """Five points: two below the edge (sources), one 20 eV below (not a source), two above; element 3 on 5 eV
    channels (each element keeps its own energies)."""
    spectra, total, beams, _, shapes = edge_scan(seed=8, below=(-0.12, -0.08, -0.02), above=(0.05, 0.1))
    fine = []
    for d in spectra[2]:
        x2 = np.repeat(d[:, 0], 2) + np.tile([-0.0025, 0.0025], len(d))
        fine.append(np.column_stack([x2, np.repeat(d[:, 1], 2) / 2, np.repeat(d[:, 2], 2) / math.sqrt(2)]))
    spectra = [spectra[0], spectra[1], fine]
    return spectra, total, beams, shapes


class _RecordingLaw(S.RateLaw):
    def kernel(self, dr, step=0.01):
        self.calls.append((float(dr), float(step)))
        return super().kernel(dr, step=step)


def _record_held(monkeypatch):
    calls = []
    real = S.held_scatter

    def held(x, counts, e0, line, shape, kernel=None, shift=None, extra_lines=None, parts=None):
        calls.append(dict(e0=e0, kernel=kernel, extra=extra_lines, parts=parts))
        return real(x, counts, e0, line, shape, kernel=kernel, shift=shift, extra_lines=extra_lines, parts=parts)
    monkeypatch.setattr(S, 'held_scatter', held)
    return calls


def test_rung_5_blurs_each_element_by_its_own_rate_against_its_sources(monkeypatch, scan5):
    spectra, total, beams, shapes = scan5
    rates = np.array([[1.0e5, 1.2e5, 5e5, 1e5, 3e5],             # its sources (points 1, 2) at 0.11 Mcps
                      [2.0e5, 2.0e5, 2e5, 2.5e5, 2e5],
                      [3.0e5, 3.0e5, 3e5, 3e5, 4e5]])
    law = _RecordingLaw(**LAW)
    law.calls = []
    held = _record_held(monkeypatch)
    opt = _options(scatter='model_rate', beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes, rate_law=law,
                   rates=rates)
    ht, he, it, ie, rec, notes = E._scatter_terms(total, spectra, None, WINDOW, LINE, opt)
    assert rec['rung5']
    want = [((rates[e, k] - rates[e, :2].mean()) / 1e6, (0.01, 0.01, 0.005)[e]) for e in range(3) for k in range(5)]
    assert len(law.calls) == len(want)                            # never for the sum (its elements run at their rates)
    for (dr, st), (dw, sw) in zip(law.calls, want):
        assert dr == pytest.approx(dw, abs=1e-12) and st == pytest.approx(sw, rel=1e-9)
    assert all(c['kernel'] is None for c in held[:5])            # the sum's points
    blurred = [[c['kernel'] is not None for c in held[5 + 5 * e:10 + 5 * e]] for e in range(3)]
    assert blurred == [[False, True, True, False, True], [False, False, False, True, False],
                       [False, False, False, False, True]]
    assert [i['blurred'] for i in ie[0]] == blurred[0] and not any(i['blurred'] for i in it)


def test_scatter_lines_go_to_the_points_above_their_edge(monkeypatch, scan5):
    spectra, total, beams, shapes = scan5
    g_edge, g_any = [(EDGE - 0.35, 1.0)], [(EDGE - 0.25, 0.5)]
    held = _record_held(monkeypatch)
    opt = _options(scatter='model', beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes,
                   scatter_lines=[(EDGE + 0.07, g_edge), (None, g_any)])
    E._scatter_terms(total, spectra, None, WINDOW, LINE, opt)
    got = [c['extra'] for c in held]
    want = [[g_any]] * 4 + [[g_edge, g_any]]                     # only the last point is above EDGE + 0.07
    assert got == want * 4                                       # the sum and each element


def test_each_elements_shape_starts_from_the_sums_and_a_fixed_beam_sizes_above_the_line(monkeypatch, scan5):
    spectra, total, beams, _ = scan5
    calls, made = [], []

    def fake(x, counts, e0, lo=2.4, hi=0.6, offset=None, angle0=None, lines=None, start=None, escape=None):
        calls.append(dict(e0=e0, lo=lo, start=start, escape=escape))
        sh = S.ScatterShape(e0, dict(TRUE), {}, 0.0, 1)     # its own (the elements' fits run on threads)
        made.append(sh)
        return sh
    monkeypatch.setattr(S, 'fit_scatter_shape', fake)
    E._scatter_terms(total, spectra, None, WINDOW, LINE, _options(scatter='model', beam_kev=beams, edge_kev=EDGE))
    assert len(calls) == 4 and calls[0]['start'] is None and all(c['start'] is made[0] for c in calls[1:])
    assert all(c['lo'] == 2.4 and c['e0'] == pytest.approx(EDGE - 0.1) and c['escape'] is None for c in calls)
    calls.clear()
    made.clear()
    # no edge given: the beam moves, so the points of one beam (the most counts) are the source, the window starts
    # above the line, and the escape, whose peaks then lie below the window, is held (at Reed's: not stripped here)
    E._scatter_terms(total, spectra, None, WINDOW, LINE, _options(scatter='model', beam_kev=beams))
    assert len(calls) == 4
    for c in calls:
        assert min(abs(c['e0'] - b) for b in beams) < 1e-9
        assert c['lo'] == pytest.approx(c['e0'] - (LINE + S.LINE_GAP)) and c['escape'] == 1.0


# ---- fit_elements with the scatter held (line fits: a few seconds each)
@pytest.fixture(scope='module')
def scan2():
    return edge_scan(above=(0.15, 0.3))


@pytest.mark.parametrize('background', ['held', 'scale'])
def test_the_scatter_is_held_with_the_shared_backgrounds(scan2, background):
    spectra, total, beams, (peak, peak_tail), shapes = scan2
    above = beams > EDGE
    r = elements_fit(spectra, total, beams, shapes, background=background)
    a = np.array([c['area'] for c in r.combined])[above]
    e = np.array([c['area_err'] for c in r.combined])[above]
    bg = np.array([c['bg_err'] for c in r.combined])[above]
    at = np.array([q.peaks[0].area for q in r.total])[above]
    et = np.array([q.peaks[0].area_err for q in r.total])[above]
    # the Gaussian lies between the photopeak and the photopeak with the line's detector tail (module docs): the
    # elements' and the sum's own fit (10 seeds: pulls 0.9 to 5.0 above the photopeak, -4.0 to +0.1 against the tail)
    assert np.all((a > peak[above] - 3.5 * e) & (a < peak_tail[above] + 3.5 * e)), (a / peak[above] - 1)
    assert np.all((at > peak[above] - 3.5 * et) & (at < peak_tail[above] + 3.5 * et)), (at / peak[above] - 1)
    assert np.all(bg < 0.002 * peak[above]), bg / peak[above]   # the background's perturbed refits hold it too
    x = spectra[0][-1][:, 0]
    w = (x > WINDOW[0]) & (x < WINDOW[1])
    assert r.each[0][-1].held_at(x[w]).sum() > 0


def test_every_model_of_the_window_holds_the_scatter(monkeypatch, scan2):
    # the sum's fit, the shape fits on the sums, each element's fit and the held background's perturbed refits
    spectra, total, beams, _, shapes = scan2
    built = []

    class Recording(E._Model):
        def __init__(self, x, u, kind, *a, fixed=None, **kw):
            built.append((kind, None if fixed is None else len(fixed), len(x)))
            super().__init__(x, u, kind, *a, fixed=fixed, **kw)
    monkeypatch.setattr(E, '_Model', Recording)
    elements_fit(spectra, total, beams, shapes, background='held', shape='gstep')
    assert len(built) > 4 * len(beams) and {k for k, _, _ in built} == {'own', 'held'}
    assert all(n == m for _, n, m in built), [b for b in built if b[1] != b[2]][:3]


def test_the_held_scatter_is_in_the_spectrums_units_and_the_dead_time_kept(scan2):
    spectra, total, beams, (peak, peak_tail), shapes = scan2
    r = elements_fit(spectra, total, beams, shapes)
    rd = elements_fit(spectra, total, beams, shapes, dt_factors=np.full((3, len(beams)), 1.25))
    # a dead-time factor only scales the counts: the areas stay (the pull's weight moves them by < 0.1 %)
    tol = 1e-3 * peak[-1]
    np.testing.assert_allclose([c['area'] for c in rd.combined], [c['area'] for c in r.combined], rtol=0, atol=tol)
    np.testing.assert_allclose([q.peaks[0].area for q in rd.total], [q.peaks[0].area for q in r.total], rtol=0,
                               atol=tol)
    d = spectra[0][-1]
    w = (d[:, 0] > WINDOW[0]) & (d[:, 0] < WINDOW[1])
    for q in (r.each[0][-1], rd.each[0][-1], r.total[-1]):
        dd = d if q is not r.total[-1] else total[-1]
        chi = float(np.mean(((q.model(dd[w, 0]) - dd[w, 1]) / dd[w, 2]) ** 2))
        assert chi < 2.0, chi                  # the model, held scatter and all, is the data (10 seeds: 0.78 to 1.37)


def test_a_shape_that_cannot_be_had_holds_nothing_and_says_so(scan2):
    spectra, total, beams, _, shapes = scan2
    bad = _shape(ok=False, words=['scatter shape: a test of the words'])
    r = elements_fit(spectra, total, beams, [shapes[0], None, bad, shapes[3]])
    assert 'scatter, element 1: the shape could not be fitted' in r.notes
    assert r.scatter['shapes'][1] is None and 'not fitted' in r.scatter['sources'][1]
    assert 'scatter, element 2: scatter shape: a test of the words' in r.notes
    assert 'scatter shape: a test of the words' in r.flags[1][-1]
    x = spectra[0][-1][:, 0]
    w = (x > WINDOW[0]) & (x < WINDOW[1])
    assert not len(getattr(r.each[0][-1], 'held', ())) and r.each[2][-1].held_at(x[w]).sum() > 0
    # every point gives a number with its error; above the edge a positive one. Below it there is no line, and the
    # element holding nothing fits the scatter as a broad line, its sign as the solver's start falls (#780)
    assert all(np.isfinite(c['area']) and c['area_err'] > 0 for c in r.combined)
    assert all(c['area'] > 0 for c, b in zip(r.combined, beams) if b > EDGE)


def test_the_parts_asked_reach_held_scatter(monkeypatch, scan5):
    spectra, total, beams, shapes = scan5
    held = _record_held(monkeypatch)
    opt = _options(scatter='model', beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes, scatter_parts=('compton',))
    E._scatter_terms(total, spectra, None, WINDOW, LINE, opt)
    assert held and all(c['parts'] == ('compton',) for c in held)
