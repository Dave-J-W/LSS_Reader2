"""lss_core/fitcore/scatter.py: the scatter peak held under a line, rungs 4 and 5 of the ladder of line models (
#632, the task that puts the per-element line models into the reader). Known truth from tests/synthetic/mca.py: an edge scan
of the generator's hard case (a K line about 1 keV below the beam, its Kbeta under the scatter peak)."""
import math

import numpy as np
import pytest

from fitstudies import mca_scatter as MS
from lss_core.fitcore import scatter as S
from synthetic import mca

EL = 'Zn'                                       # tests/synthetic/mca.py's documented hard case
EDGE = mca.ELEMENTS[EL][0]
LINE = mca.line_energy(EL)
CAL = (0.0, 0.01, 0.0)
DET = mca.Detector(noise=0.12, tail=0.01, tail_slope=0.15, shelf=2e-3)
# the generator's own parameters, as the model names them: a shape known exactly
TRUE = dict(logA=0.0, logR=0.0, angle=95.0, core=1.0, doppler=1.0, noise=0.12, escape=1.0, tail=0.01, tail_slope=0.15,
            shelf=2e-3, bg0=0.0, bg1=0.0, offset=0.0, rtail=0.0, rtail_slope=0.1)


def drawn(beam_kev, line=True, offset=0.0, seed=0, channels=1200, kernel=None):
    """(x, counts, the drawn scatter per channel, the drawn line per channel) at one beam energy."""
    beam = mca.Beam(energy=float(beam_kev), angle=95.0, compton_model='shells')
    s = mca.spectrum({EL: 3e5} if line and beam_kev > EDGE else {}, elastic=1e6, beam=beam, detector=DET,
                     background=1.0, calib=CAL, channels=channels, offset=offset)
    scatter = s.part(sources=('Rayleigh', 'Compton'))
    lines = s.part(sources=(EL,))
    mu = s.expected
    if kernel is not None:                          # the count rate's blur, on the scatter only
        blurred = np.convolve(scatter, kernel, 'same')
        mu, scatter = mu - s.part(sources=('Rayleigh', 'Compton')) + blurred, blurred
    return s.energy, np.random.default_rng(seed).poisson(mu).astype(float), scatter, lines


def true_shape():
    return S.ScatterShape(EDGE, dict(TRUE), {k: 0.0 for k in TRUE}, 0.0, 1)


def window_share(x, held, truth):
    lw = (x > LINE - 0.15) & (x < LINE + 0.15)
    return held[lw].sum() / truth[lw].sum() - 1


# ---- the port
def test_the_port_matches_fitbench_scatter_model():
    x, y, _, _ = drawn(EDGE - 0.1, line=False)
    for e0 in (EDGE - 0.1, EDGE + 0.3):
        a = MS.ScatterModel(y, CAL, e0)
        b = S._Scatter(x, y, e0)
        assert np.array_equal(a.sel, b.sel) and a.lines == b.lines and a.names == b.names
        p, _, _ = a.start()
        for change in ({}, {'rtail': 0.03, 'escape': 3.0, 'tail': 0.05}, {'angle': 140.0, 'doppler': 1.5, 'offset': 0.02}):
            q = p.copy()
            for k, v in change.items():
                q[a.names.index(k)] = v
            q[len(MS.PNAMES):] = 50.0                    # every other line present
            np.testing.assert_allclose(b.mu(q), a.mu(q), rtol=1e-10)


def test_rate_kernel_is_a_unit_blur():
    k = S.rate_kernel([0.0, math.log(0.02), -2.0, math.log(0.1), -3.0, math.log(0.05)])
    assert abs(k.sum() - 1) < 1e-12 and np.all(k >= 0)
    keps = (np.arange(len(k)) - len(k) // 2) * 0.01
    sh = S.rate_kernel([0.03, math.log(0.01), -9.0, math.log(0.1), -9.0, math.log(0.1)])
    assert abs(float(np.sum(sh * keps)) - 0.03) < 1e-3                # the shift moves the blur's centre


def test_the_rate_law_falls_to_no_blur_at_no_rate_added():
    law = S.RateLaw(dr=(0.05, 0.2), shift=(0.004, 0.01), sigma=(0.01, 0.03), fhigh=(0.02, 0.06), lhigh=(0.08, 0.1),
                    flow=(0.01, 0.03), llow=(0.05, 0.06))
    assert law.kernel(0.0) is None
    half = law.th(0.025)
    assert abs(half[0] - 0.002) < 1e-12 and abs(math.exp(half[1]) - 0.005) < 1e-12        # half the first row
    assert abs(law.th(0.3)[0] - 0.01) < 1e-12                                              # held past the last
    assert abs(law.kernel(0.1).sum() - 1) < 1e-12


def test_target_fit_reads_known_sizes():
    t = np.linspace(0, 1, 200)
    cols = [np.exp(-(t - 0.3) ** 2 / 0.01), np.exp(-(t - 0.7) ** 2 / 0.02), np.ones_like(t)]
    y = 400 * cols[0] + 150 * cols[1] + 5 * cols[2]
    mu, coef, dev, nfree = S.target_fit(y, cols)
    np.testing.assert_allclose(coef, [400, 150, 5], rtol=1e-6)
    _, coef2, _, _ = S.target_fit(y, cols + [-cols[0] + 2])            # never a negative size
    assert np.all(coef2 >= 0)


# ---- the held scatter against the drawn one
def test_held_scatter_reads_the_drawn_scatter_under_the_line():
    sh = true_shape()
    for k, de in enumerate((0.05, 0.15, 0.3, 0.45)):
        x, y, scatter, lines = drawn(EDGE + de, seed=k)
        h = S.held_scatter(x, y, EDGE + de, LINE, sh)
        assert abs(window_share(x, h.scatter, scatter)) < 0.015, de
        assert h.fitdev < 1.6 and abs(h.shift) < 0.003 and not h.words
        lw = (x > LINE - 0.15) & (x < LINE + 0.15)
        assert abs(h.scatter[lw].sum() - scatter[lw].sum()) < 0.002 * lines[lw].sum()


def test_held_scatter_finds_the_points_shift():
    sh = true_shape()
    for k, dk in enumerate((0.02, -0.035)):
        x, y, scatter, _ = drawn(EDGE + 0.2, offset=-dk, seed=10 + k)      # the peaks read dk high on the scale
        h = S.held_scatter(x, y, EDGE + 0.2, LINE + dk, sh)
        assert abs(h.shift - dk) < 0.002, (dk, h.shift)
        assert abs(window_share(x, h.scatter, scatter)) < 0.015


def test_with_the_line_just_below_the_beam_the_sizing_window_takes_in_the_whole_peak():
    # #810 C2 (card s104): with the line 0.5 keV below the beam the sizing window (from the line + LINE_GAP) started
    # at E0 - 0.05 keV, above the peak's low side; whenever that happens it now starts at E0 - 0.15, as it already
    # did when fewer than 10 channels were left
    sh = true_shape()
    e0 = EDGE - 0.1
    for k, gap in enumerate((0.5, 0.58)):
        line = e0 - gap
        x, _, scatter, _ = drawn(e0, line=False, seed=60 + k)
        mu = scatter + 1.0 + 3e5 * S._kgauss(x, line, 0.0, S.fwhm_kev(line, 0.12))
        y = np.random.default_rng(62 + k).poisson(mu).astype(float)
        h = S.held_scatter(x, y, e0, line, sh)
        assert h.ok and abs(h.window[0] - (e0 - 0.15)) < 0.011, (gap, h.window)
        assert any('would start above the peak' in w for w in h.words), h.words
        lw = (x > line - 0.15) & (x < line + 0.15)
        assert abs(h.scatter[lw].sum() / scatter[lw].sum() - 1) < 0.015, gap
    x, y, _, _ = drawn(e0, line=False, seed=64)                  # 0.15 keV farther down: the window as it was
    h = S.held_scatter(x, y, e0, e0 - 0.65, sh)
    assert abs(h.window[0] - (e0 - 0.2)) < 0.011 and not h.words, (h.window, h.words)


def test_rung_5_reads_a_blurred_scatter():
    law = S.RateLaw(dr=(0.05, 0.4), shift=(0.003, 0.012), sigma=(0.01, 0.04), fhigh=(0.02, 0.08), lhigh=(0.1, 0.12),
                    flow=(0.02, 0.06), llow=(0.08, 0.1))
    kern = law.kernel(0.3)
    sh = true_shape()
    x, y, scatter, _ = drawn(EDGE + 0.1, seed=20, kernel=kern)
    h5 = S.held_scatter(x, y, EDGE + 0.1, LINE, sh, kernel=kern)
    assert abs(window_share(x, h5.scatter, scatter)) < 0.015
    assert abs(h5.shift) < 0.003


def test_a_line_off_the_lists_needs_extra_lines():
    # a line inside the sizing window that neither KLINES nor LLINES has is read as scatter, unless given
    sh = true_shape()
    e0 = EDGE + 0.3
    x, _, scatter, lines = drawn(e0, seed=50)
    other = (e0 - 0.3, 1.0)                                   # one line 0.3 keV below the beam
    mu = scatter + lines + 1.0 + 4e4 * S._kgauss(x, other[0], 0.0, S.fwhm_kev(other[0], 0.12))
    y = np.random.default_rng(51).poisson(mu).astype(float)
    off = S.held_scatter(x, y, e0, LINE, sh)
    on = S.held_scatter(x, y, e0, LINE, sh, extra_lines=[[other]])
    assert abs(window_share(x, on.scatter, scatter)) < 0.015 and on.fitdev < 1.6
    assert abs(window_share(x, off.scatter, scatter)) > 0.03 or off.fitdev > 3


def test_a_failed_source_fit_is_held_and_flagged():
    P = dict(TRUE, logR=5.0)
    words = ['scatter shape: the Compton/elastic ratio at its bound (R 148): the source fit failed']
    sh = S.ScatterShape(EDGE, P, {k: 0.0 for k in P}, 0.0, 1, ok=False, words=words)
    x, y, _, _ = drawn(EDGE + 0.2)
    h = S.held_scatter(x, y, EDGE + 0.2, LINE, sh)
    assert np.all(np.isfinite(h.scatter)) and h.scatter.sum() > 0 and words[0] in h.words


def test_below_edge_sum_moves_the_points_to_their_mean_beam():
    pts, beams = [], [EDGE - 0.12, EDGE - 0.08, EDGE - 0.04, EDGE + 0.1]
    for k, b in enumerate(beams):
        x, y, _, _ = drawn(b, seed=30 + k)
        pts.append((x, y))
    xs, ys, e0, n = S.below_edge_sum(pts, beams, EDGE)
    assert n == 3 and abs(e0 - (EDGE - 0.08)) < 1e-12
    beam = mca.Beam(energy=e0, angle=95.0, compton_model='shells')
    mu = 3 * mca.spectrum({}, elastic=1e6, beam=beam, detector=DET, background=1.0, calib=CAL, channels=1200).expected
    m = np.abs(xs - e0) < 0.3                       # three points moved by whole channels: three drawn at the mean
    assert np.sum((ys[m] - mu[m]) ** 2 / mu[m]) / m.sum() < 1.5
    assert S.below_edge_sum(pts[3:], beams[3:], EDGE) is None


# ---- in fit_elements: the line's area with the scatter held (the shapes given: known, and quick)
MON = 1e5
NOISES = (0.115, 0.12, 0.13)
SHARES3 = (0.4, 0.3, 0.3)


def edge_scan(seed=5, below=(-0.12, -0.08), above=(0.05, 0.15, 0.3, 0.45), law=None, added=None, background=1.0):
    """Three elements of different noise; (spectra, total, beams, the line's Kalpha per point in the spectra's units
    as (photopeak, photopeak + the detector's low tail), the shapes [the sum's, each element's]). With ``law`` (a
    ``RateLaw``) and ``added`` (Mcps per point), each point's scatter is blurred by the law's kernel there.
    ``background``: the generator's flat background (counts per channel at the full scale)."""
    rng = np.random.default_rng(seed)
    beams = np.array([EDGE + d for d in below + above])
    spectra, total, truth, truth_t = [[] for _ in NOISES], [], [], []
    for k, b in enumerate(beams):
        beam = mca.Beam(energy=float(b), angle=95.0, compton_model='shells')
        kern = None if law is None else law.kernel(added[k])
        ys = vs = tr = tt = 0.0
        for e, (nz, sh) in enumerate(zip(NOISES, SHARES3)):
            det = mca.Detector(noise=nz, tail=0.01, tail_slope=0.15, shelf=2e-3)
            s = mca.spectrum({EL: 3e5 * sh} if b > EDGE else {}, elastic=1e6 * sh, beam=beam, detector=det,
                             background=background, calib=CAL, channels=1200)
            mu = s.expected
            if kern is not None:                    # the count rate's blur, on the scatter only
                sc = s.part(sources=('Rayleigh', 'Compton'))
                mu = mu - sc + np.convolve(sc, kern, 'same')
            c = rng.poisson(mu).astype(float)
            y, sg = c / MON, np.sqrt(np.maximum(c, 1.0)) / MON
            spectra[e].append(np.column_stack([s.energy, y, sg]))
            ys, vs = ys + y, vs + sg ** 2
            tr += s.photopeak(EL, 'Ka').sum() * 0.01 / MON
            tt += s.part(sources=('%s Ka1' % EL, '%s Ka2' % EL), kinds=('peak', 'tail')).sum() * 0.01 / MON
        total.append(np.column_stack([s.energy, ys, np.sqrt(vs)]))
        truth.append(tr)
        truth_t.append(tt)
    shapes = [S.ScatterShape(EDGE, dict(TRUE, noise=nz), {}, 0.0, 1) for nz in (0.12,) + NOISES]
    return spectra, total, beams, (np.array(truth), np.array(truth_t)), shapes


def elements_fit(spectra, total, beams, shapes, **kw):
    from lss_core.fitcore import peaks
    from lss_core.fitcore.elements import ElementsOptions, fit_elements
    opt = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                           x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    kw = dict(dict(scatter='model', beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes), **kw)
    return fit_elements(spectra, total, ElementsOptions(line_options=opt, strip_escapes=False, **kw))


def test_fit_elements_with_the_scatter_held_reads_the_line():
    spectra, total, beams, (peak, peak_tail), shapes = edge_scan()
    above = beams > EDGE
    for shape in ('gauss', 'tail'):
        r = elements_fit(spectra, total, beams, shapes, shape=shape)
        a = np.array([c['area'] for c in r.combined])[above]
        e = np.array([c['area_err'] for c in r.combined])[above]
        # the Gaussian lies between the photopeak and the photopeak with the line's detector tail (it takes part of
        # the tail: at the photopeak alone 7 of 9 other seeds failed); the tail rung counts the whole tail, within
        # 1.21 % of it over seeds 1 to 11 (the study's -0.1 % is a median). Its stated error is too small there: on
        # seed 1 (element 1's shape, held from its own sum, came out tail 0.025 over 0.42 keV against the drawn 0.01
        # over 0.15) it reads +1.2 % at a pull above 3.5, so it gets no upper pull bound
        lo, hi = peak[above], peak_tail[above]
        assert np.all(a > lo - 3.5 * e), (shape, a / lo - 1)
        if shape == 'tail':
            assert np.all(np.abs(a / hi - 1) < 0.015), a / hi - 1
        else:
            assert np.all(a < hi + 3.5 * e) and np.all(np.abs(a / lo - 1) < 0.02), (a / lo - 1, hi / lo - 1)
        assert 'the scatter peak held' in r.combined[0]['method'] and len(r.scatter['shapes']) == 4
        q = r.each[0][-1]
        x = spectra[0][-1][:, 0]
        w = (x > LINE - 0.4) & (x < LINE + 0.4)
        assert q.held_at(x[w]).sum() > 0 and np.all(q.model(x[w]) > q.background_at(x[w]))


def test_a_series_sums_line_far_from_the_one_asked_for_is_set_aside():
    # #810 C1 (card s104): a box reaching 1.3 keV above the line takes in the scatter peak's low side at the points
    # just above the edge. The series' sum's line sat there, 1 keV above the line, and each element started from it:
    # Combined read up to 1.8e5 times the truth. A sum's line farther from the line asked for than Fit lines'
    # CENTRE_TOLERANCE of the detector's width is now set aside, and the line starts where it was asked for (this
    # seed: Combined -0.5 to -1.5 %, the Sum's centres 0.012 keV high)
    from lss_core.fitcore import peaks
    from lss_core.fitcore.elements import ElementsOptions, fit_elements
    spectra, total, beams, (_, peak_tail), shapes = edge_scan()
    above = beams > EDGE
    opt = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                           x_range=(LINE - 0.9, LINE + 1.3), centres=(LINE,))
    r = fit_elements(spectra, total, ElementsOptions(line_options=opt, strip_escapes=False, scatter='model',
                                                     beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes,
                                                     shape='tail'))
    a = np.array([c['area'] for c in r.combined])[above]
    assert np.all(np.abs(a / peak_tail[above] - 1) < 0.025), a / peak_tail[above] - 1
    centres = np.array([q.peaks[0].centre for q, b in zip(r.total, beams) if b > EDGE])
    assert np.all(np.abs(centres - LINE) < 0.05), centres
    assert 'set aside, so the line starts at the energy asked for' in r.notes, r.notes


def test_rung_5_without_a_law_is_rung_4_and_says_so():
    spectra, total, beams, _, shapes = edge_scan(above=(0.2,))
    rates = np.full((len(NOISES), len(beams)), 1e5)
    r4 = elements_fit(spectra, total, beams, shapes)
    r5 = elements_fit(spectra, total, beams, shapes, scatter='model_rate', rates=rates)
    assert 'rung 5 asked with no rate law' in r5.notes
    assert 'recorded, not used' in r5.notes and 'rate blur (rung 5) only' not in r5.notes   # the notes agree
    assert [c['area'] for c in r5.combined] == [c['area'] for c in r4.combined]


def element_truth(peak, e):
    return peak * SHARES3[e] / sum(SHARES3)


@pytest.mark.parametrize('missing', [0, 1])
def test_a_shape_missing_holds_nothing_for_it_with_any_line_shape(missing):
    # the sum's shape (0) or element 1's (1) missing: never a refusal, with the Gaussian or the tail (the tail once
    # crashed on it), and the other sources still hold theirs
    spectra, total, beams, (peak, peak_tail), shapes = edge_scan()
    shapes = list(shapes)
    shapes[missing] = None
    above = beams > EDGE
    for shape, truth in (('gauss', peak), ('tail', peak_tail)):
        r = elements_fit(spectra, total, beams, shapes, shape=shape)
        assert 'could not be fitted' in r.notes and 'the scatter peak held' in r.combined[0]['method']
        a = np.array([c['area'] for c in r.combined])[above]
        assert np.all(np.abs(a / truth[above] - 1) < 0.03), (shape, a / truth[above] - 1)


def test_under_a_shared_background_an_element_follows_the_sum():
    # background 'held' (each element's straight background is the sum's x its share). The sum's shape missing: the
    # sum holds its elements' held scatters, added (before: element 1 read -4 % to -2 %, pulls to -13). Element 1's
    # missing: it fits its own straight background (before: +2 % to +6 %, pulls to +8)
    spectra, total, beams, (peak, _), shapes = edge_scan()
    above = beams > EDGE
    t1 = element_truth(peak, 0)[above]
    r = elements_fit(spectra, total, beams, [None] + list(shapes[1:]), background='held')
    a1 = np.array([q.peaks[0].area for q in r.each[0]])[above]
    assert np.all(np.abs(a1 / t1 - 1) < 0.012), a1 / t1 - 1
    assert all(any("the sum holds its elements' held scatters" in w for w in fl) for fl in r.point_flags)
    r = elements_fit(spectra, total, beams, [shapes[0], None] + list(shapes[2:]), background='held')
    a1 = np.array([q.peaks[0].area for q in r.each[0]])[above]
    assert np.all(np.abs(a1 / t1 - 1) < 0.025), a1 / t1 - 1
    assert all(any('its own straight background' in w for w in fl) for fl in r.flags[0])
    assert 'not at every point and element' in r.combined[0]['method']


def test_a_point_that_cannot_be_sized_holds_nothing_and_says_so():
    x, y, _, _ = drawn(EDGE + 0.3)
    cut = x < EDGE + 0.3 - 0.2
    h = S.held_scatter(x[cut], y[cut], EDGE + 0.3, LINE, true_shape())
    assert not h.ok and not h.scatter.any() and 'nothing held' in h.words[-1]
    # in fit_elements: element 1's last spectrum ends short of the scatter peak (once an IndexError or -17 %)
    spectra, total, beams, (_, peak_tail), shapes = edge_scan(above=(0.05, 0.3))
    d = spectra[0][-1]
    spectra[0][-1] = d[d[:, 0] < beams[-1] - 0.2]
    r = elements_fit(spectra, total, beams, shapes, shape='tail')
    assert any('nothing held' in w for w in r.flags[0][-1])
    assert np.all(np.isfinite([c['area'] for c in r.combined]))


def test_rates_not_finite_or_in_mcps_are_flagged():
    law = S.RateLaw(dr=(0.05, 0.4), shift=(0.003, 0.012), sigma=(0.01, 0.04), fhigh=(0.02, 0.08), lhigh=(0.1, 0.12),
                    flow=(0.02, 0.06), llow=(0.08, 0.1))
    added = (0.0, 0.0, 0.0, 0.3)
    spectra, total, beams, _, shapes = edge_scan(seed=7, above=(0.05, 0.1), law=law, added=added)
    rates = np.tile(1e6 * (0.1 + np.array(added)), (len(NOISES), 1))
    rates[0, 3] = np.nan                       # at a point above the edge
    rates[1, 0] = np.nan                       # at one of the shape's source points
    r = elements_fit(spectra, total, beams, shapes, scatter='model_rate', rate_law=law, rates=rates)
    assert any('no finite rate at this point' in w for w in r.flags[0][3])
    assert np.all(np.isfinite([c['area'] for c in r.combined]))
    r = elements_fit(spectra, total, beams, shapes, scatter='model_rate', rate_law=law, rates=rates / 1e6)
    assert 'in Mcps' in r.notes


def test_a_shared_background_takes_its_share_without_the_scatter():
    # under 'held', each element's share of the sum's straight background is taken from the side bands with the held
    # scatter taken out (before, with the scatter in: element 1 read 0.2 % below its 'own' fit)
    spectra, total, beams, _, shapes = edge_scan(background=30.0)
    above = beams > EDGE
    a = {}
    for bg in ('own', 'held'):
        r = elements_fit(spectra, total, beams, shapes, background=bg)
        a[bg] = np.array([q.peaks[0].area for q in r.each[0]])[above]
    assert np.all(np.abs(a['held'] / a['own'] - 1) < 0.001), a['held'] / a['own'] - 1


def test_one_beam_takes_a_fixed_beam_whole_and_a_moving_beam_one_band():
    from lss_core.fitcore.elements import _one_beam
    x = np.arange(0.0, 12.0, 0.01)
    pt, hot = (x, np.ones_like(x)), (x, 5.0 * np.ones_like(x))
    assert _one_beam([pt] * 4, np.full(4, 10.0)) == ([0, 1, 2, 3], 0.0)
    used, spread = _one_beam([pt, hot, pt, None], np.array([10.0, 10.2, 10.4, 10.6]))
    assert used == [1] and spread == pytest.approx(0.4)


def test_the_rate_kernel_sums_to_one_when_the_tails_shares_pass_one():
    logit = math.log(0.9 / 0.1)
    k = S.rate_kernel((0.005, math.log(0.02), logit, math.log(0.1), logit, math.log(0.1)))
    assert k.sum() == pytest.approx(1.0, abs=1e-6)


def test_rung_5_in_fit_elements_blurs_where_the_rate_differs():
    # the scatter blurred by a made-up law at the last point only (0.3 Mcps added); the same data fitted by rung 4
    # and rung 5. Rung 5 equals rung 4 where no rate is added, and holds the blurred scatter at the last point
    # (fitstudies/scatter_ladder.py scores both against the truth: rung 5 reads the line as an unblurred scan does)
    law = S.RateLaw(dr=(0.05, 0.4), shift=(0.003, 0.012), sigma=(0.01, 0.04), fhigh=(0.02, 0.08), lhigh=(0.1, 0.12),
                    flow=(0.02, 0.06), llow=(0.08, 0.1))
    added = (0.0, 0.0, 0.0, 0.3)
    spectra, total, beams, _, shapes = edge_scan(seed=7, above=(0.05, 0.1), law=law, added=added)
    rates = np.tile(1e6 * (0.1 + np.array(added)), (len(NOISES), 1))
    r4 = elements_fit(spectra, total, beams, shapes, rates=rates)
    r5 = elements_fit(spectra, total, beams, shapes, scatter='model_rate', rate_law=law, rates=rates)
    a4, a5 = ([c['area'] for c in r.combined] for r in (r4, r5))
    assert a5[:3] == a4[:3]
    assert 0.003 < a5[3] / a4[3] - 1 < 0.005             # 0.37 to 0.40 % over 12 seeds
    assert 'recorded, not used' in r4.notes and 'rate blur (rung 5) only' in r5.notes
    assert 'recorded, not used' not in r5.notes and r5.scatter['rung5'] and not r4.scatter['rung5']


def test_rung_5_with_the_shipped_law():
    # piece 7 of #636: the seven-element detector's law fitted below the edge (#630) drawn into the scan
    # and fitted: rung 5 equals rung 4 where no rate is added and holds the blurred scatter where it is
    law = S.rate_law_of(S.shipped_default_detector())
    added = (0.0, 0.0, 0.0, 0.3)
    spectra, total, beams, (_, peak_tail), shapes = edge_scan(seed=7, above=(0.05, 0.1), law=law, added=added)
    rates = np.tile(1e6 * (0.1 + np.array(added)), (len(NOISES), 1))
    r4 = elements_fit(spectra, total, beams, shapes, rates=rates)
    r5 = elements_fit(spectra, total, beams, shapes, scatter='model_rate', rate_law=law, rates=rates)
    a4, a5 = ([c['area'] for c in r.combined] for r in (r4, r5))
    assert a5[:3] == a4[:3] and np.all(np.isfinite(a5))
    assert 0.017 < a5[3] / a4[3] - 1 < 0.022             # 1.91 to 1.97 % over 30 seeds
    # and nearer the truth drawn (the photopeak and its tail): in 30 of 30 seeds, medians -0.4 % against -2.3 %
    assert abs(a5[3] / peak_tail[3] - 1) < abs(a4[3] / peak_tail[3] - 1)
    assert 'rate blur (rung 5) only' in r5.notes and r5.scatter['rung5']


def test_the_scatter_needs_the_beam_energy():
    from lss_core.fitcore.elements import ElementsOptions
    with pytest.raises(ValueError, match='beam_kev'):
        ElementsOptions(scatter='model').check()
    with pytest.raises(ValueError, match='scatter'):
        ElementsOptions(scatter='replica').check()
    with pytest.raises(ValueError, match='looks like eV'):
        ElementsOptions(scatter='model', beam_kev=[9700.0]).check()


# ---- the shape from a fit (slow: about a minute for the fit)
@pytest.mark.slow
def test_the_whole_chain_from_the_below_edge_sum():
    beams = list(np.r_[np.arange(EDGE - 0.15, EDGE - 0.03, 0.02), np.arange(EDGE + 0.05, EDGE + 0.45, 0.1)])
    pts, truth = [], []
    for k, b in enumerate(beams):
        x, y, scatter, _ = drawn(b, seed=40 + k)
        pts.append((x, y))
        truth.append(scatter)
    xs, ys, e0, n = S.below_edge_sum(pts, beams, EDGE)
    sh = S.fit_scatter_shape(xs, ys, e0)
    assert sh.ok and abs(sh.params['angle'] - 95.0) < 2.0 and abs(sh.params['noise'] - 0.12) < 0.005
    for k, b in enumerate(beams):
        if b > EDGE:
            h = S.held_scatter(pts[k][0], pts[k][1], b, LINE, sh)
            assert abs(window_share(pts[k][0], h.scatter, truth[k])) < 0.015


@pytest.mark.slow
def test_a_moving_beam_with_no_point_below_the_edge_takes_one_band():
    # no point below the edge, the beam moving over 0.8 keV above it: the shape from the points of one beam, the most
    # counts (before, every point moved to the mean beam and added smeared the line into the shape's window: the
    # tail rung's area off by -8.5 % to +9 %, pulls to -4107), and the Si escape held, since its peaks lie below that
    # window (left free, it ran to its bound of 20 and landed under the line at other beams: -5.4 % to +5.8 %)
    spectra, total, beams, (_, peak_tail), _ = edge_scan(seed=9, below=(), above=tuple(0.05 + np.linspace(0, 0.8, 6)))
    r = elements_fit(spectra, total, beams, None, shape='tail')
    assert all('the beam moves' in s for s in r.scatter['sources']), r.scatter['sources']
    a = np.array([c['area'] for c in r.combined])
    assert np.all(np.abs(a / peak_tail - 1) < 0.015), a / peak_tail - 1


@pytest.mark.slow
def test_a_shape_parameter_at_its_bound_is_flagged_not_failed():
    beam = mca.Beam(energy=EDGE - 0.1, angle=95.0, compton_model='shells')
    det = mca.Detector(noise=0.12, tail=0.01, tail_slope=0.15, shelf=0.1)    # the shelf past the model's 0.05
    s = mca.spectrum({}, elastic=1e6, beam=beam, detector=det, background=1.0, calib=CAL, channels=1200)
    y = np.random.default_rng(3).poisson(s.expected).astype(float)
    sh = S.fit_scatter_shape(s.energy, y, EDGE - 0.1, angle0=95.0)
    assert sh.ok and any('shelf at its bound' in w for w in sh.words), sh.words
