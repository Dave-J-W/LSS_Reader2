"""The per-element fit's components that #636's presets switch on and off (lss_core/fitcore/presets.py): the tail
with no step ('gtail'), a shape freed in part, the background's terms in any combination, the scatter's parts and a
pull on one of the centre and the FWHM. Synthetic series drawn as tests/test_fit_elements_shapes.py draws them."""
import itertools
import math
import pickle
from dataclasses import replace

import numpy as np
import pytest
from scipy.special import erfc

from lss_core.fitcore import peaks
from lss_core.fitcore import scatter as S
from lss_core.fitcore.elements import ElementsOptions, TERMS, fit_elements
from synthetic import mca

X = np.round(np.arange(4.500, 5.5001, 0.010), 4)
DX = 0.010
SHIFTS = np.array([-5.0, 3.0, 6.0, 0.0, -4.0, -2.0, 4.0]) * 1e-3
WIDTHS = np.array([0.166, 0.158, 0.161, 0.168, 0.160, 0.163, 0.157])
SHARES = np.array([0.18, 0.12, 0.10, 0.16, 0.16, 0.12, 0.16])
CENTRE = 5.0
MONITOR = 1e5
SIG = 1 / math.sqrt(8 * math.log(2))
OPT = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1, x_range=(4.5, 5.5),
                       centres=(CENTRE,))


def hypermet(x, c, w, t, b, step):
    """The line per keV for unit area, the textbook form (as tests/test_fit_elements_shapes.py)."""
    s = w * SIG
    d = x - c
    g = np.exp(-0.5 * (d / s) ** 2) / (s * math.sqrt(2 * math.pi))
    tail = np.exp(d / b + s * s / (2 * b * b)) * erfc(d / (math.sqrt(2) * s) + s / (math.sqrt(2) * b)) / (2 * b)
    return (1 - t) * g + t * tail + step * erfc(d / (math.sqrt(2) * s)) / 2


def series(n=12, seed=1, area=60000.0, background=(40.0, -10.0, 0.0), t=0.0, b=0.06, step=0.0, noise=True):
    """n points, the line's area rising from 0.3 to 1.3 of ``area``; the background b0 + b1 u + b2 u^2 per element
    share. Returns (spectra, total, the true areas per point)."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    for k in range(n):
        a = area * (0.3 + k / n)
        ys, vs, tr = 0.0, 0.0, 0.0
        for e, (sh, dc, w) in enumerate(zip(SHARES, SHIFTS, WIDTHS)):
            bg = background[0] + background[1] * u + background[2] * u ** 2
            mu = sh * a * DX * hypermet(X, CENTRE + dc, w, t, b, step) + sh * bg
            c = rng.poisson(mu).astype(float) if noise else mu
            y, s = c / MONITOR, np.sqrt(np.maximum(c, 1.0)) / MONITOR
            spectra[e].append(np.column_stack([X, y, s]))
            tr += sh * a * DX / MONITOR
            ys, vs = ys + y, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
        truth.append(tr)
    return spectra, total, np.array(truth)


def fit(draw=None, **kw):
    sp, tot, truth = series(**(draw or {}))
    return fit_elements(sp, tot, ElementsOptions(line_options=OPT, strip_escapes=False, **kw)), truth


def errors(res, truth):
    a = np.array([r.peaks[0].area for r in res.total])
    e = np.array([r.peaks[0].area_err for r in res.total])
    return a / truth - 1, (a - truth) / e


# ---- the tail with no step
def test_gtail_reads_a_line_drawn_with_a_tail_and_no_step():
    draw = dict(t=0.3, b=0.05, step=0.0, n=16, seed=4)
    res, truth = fit(draw, shape='gtail')
    rel, pull = errors(res, truth)
    assert 'step' not in res.line_shape['total'] and set(res.line_shape['total']) == {'tail', 'tail_kev'}
    assert abs(np.median(rel)) < 0.004 and np.all(np.abs(pull) < 4)
    assert 0.2 < res.line_shape['total']['tail'] < 0.45
    g, _ = fit(draw, shape='gauss')
    assert abs(np.median(errors(g, truth)[0])) > 3 * abs(np.median(rel))          # the Gaussian misses the tail
    assert 'no step' in res.method


def test_gtail_is_tail_with_its_step_at_zero():
    """The two shapes draw the same counts when the step is 0, so they give the same model at the same parameters."""
    from lss_core.fitcore.elements import _line
    sp = dict(tail=0.3, tail_kev=0.05, step=0.0)
    a = _line(X, 2.0, 5.0, 0.16, 'gtail', sp)
    b = _line(X, 2.0, 5.0, 0.16, 'tail', sp)
    assert np.allclose(a, b, rtol=1e-12, atol=0)


# ---- a shape freed in part
def test_a_shape_freed_in_part_holds_the_rest():
    draw = dict(t=0.2, b=0.05, step=0.02, n=8, seed=2)
    res, truth = fit(draw, shape='tail', shape_free=('step',))
    assert res.line_shape['free_names'] == ('step',) and res.line_shape['free']
    held_t = res.line_shape['total']['tail']
    steps = []
    for r in res.total:
        assert r.line_shape['tail'] == held_t and r.line_shape['tail_kev'] == res.line_shape['total']['tail_kev']
        steps.append(r.line_shape['step'])
    assert len(set(steps)) > 1                                # fitted at each point
    assert 'step free at each point, the rest held' in res.method
    rel = errors(res, truth)[0]
    assert np.all(np.isfinite(rel)) and abs(np.median(rel)) < 0.01           # the drawn line's area, within 1 %


# ---- the background's terms
def _subsets():
    names = list(TERMS)
    return [tuple(c) for r in range(len(names) + 1) for c in itertools.combinations(names, r)]


@pytest.mark.parametrize('source', ['own', 'scale', 'held'])
def test_every_term_subset_gives_a_number_with_every_source(source):
    """16 subsets x 3 sources: each a number with a finite error at every point and element (never a refusal)."""
    sp, tot, truth = series(n=3, seed=7, background=(40.0, -10.0, 8.0))
    for terms in _subsets():
        res = fit_elements(sp, tot, ElementsOptions(line_options=OPT, strip_escapes=False, background=source,
                                                    terms=terms))
        for r in res.total + [q for row in res.each for q in row]:
            p = r.peaks[0]
            assert np.isfinite(p.area) and np.isfinite(p.area_err) and p.area_err > 0, (source, terms)
            assert len(r.background) == (max(TERMS[t] for t in terms) + 1 if terms else 0)
        assert np.all(np.isfinite([c['area'] for c in res.combined]))
        if not terms and source != 'own':
            assert 'with no term' in res.notes
        if terms != ('constant', 'slope'):
            assert 'background terms: %s' % (', '.join(terms) or 'none') in res.method
            assert 'straight' not in res.method
        else:                       # the default: the words before the terms came (#59), which recipes and the
            assert 'background terms' not in res.method     # reader's recorded window outputs carry
            assert ('own (each element its own straight background)' in res.method) == (source == 'own')


def test_a_curved_background_needs_its_curvature():
    draw = dict(background=(40.0, -10.0, 30.0), n=10, seed=3)
    straight, truth = fit(draw)
    curved, _ = fit(draw, terms=('constant', 'slope', 'curvature'))
    rs, rc = errors(straight, truth)[0], errors(curved, truth)[0]
    # seeds 1 to 12 (the tests review): the curved fit's median -0.31 to +0.56 %, the straight one's -1.19 to -1.70 %
    assert abs(np.median(rc)) < 0.008 and np.median(rs) < -0.010
    u = (X - 0.5 * (X[0] + X[-1])) / (0.5 * (X[-1] - X[0]))
    bg_true = (40.0 - 10.0 * u + 30.0 * u ** 2) / MONITOR             # the sum of the shares is 1
    bg_fit = curved.total[-1].background_at(X)
    assert np.max(np.abs(bg_fit - bg_true)) < 0.1 * np.max(bg_true)


def test_a_term_left_out_is_zero_in_the_result():
    draw = dict(background=(40.0, 0.0, 0.0), n=4, seed=9)
    res, truth = fit(draw, terms=('constant', 'curvature'))
    for r in res.total:
        assert len(r.background) == 3 and r.background[1] == 0.0
    assert abs(np.median(errors(res, truth)[0])) < 0.01


def test_the_default_terms_keep_todays_numbers():
    """terms=('constant', 'slope') is the default; naming it gives the same numbers, bit for bit. This compares the
    code with itself: today's numbers against main are guarded by tests/test_fit_elements_shapes.py's
    test_the_default_path_keeps_mains_numbers."""
    a, _ = fit(dict(n=4, seed=5))
    b, _ = fit(dict(n=4, seed=5), terms=('slope', 'constant'))
    assert [r.peaks[0].area for r in a.total] == [r.peaks[0].area for r in b.total]
    assert [c['area_err'] for c in a.combined] == [c['area_err'] for c in b.combined]


# ---- the pull on one only
def test_a_pull_of_inf_is_no_pull_on_that_one():
    draw = dict(n=4, seed=6)
    none, _ = fit(draw, prior_kev=None)
    inf, _ = fit(draw, prior_kev=(math.inf, math.inf))
    a0 = np.array([r.peaks[0].area for r in none.total])
    a1 = np.array([r.peaks[0].area for r in inf.total])
    assert np.allclose(a0, a1, rtol=1e-7, atol=0)
    half, _ = fit(draw, prior_kev=(math.inf, 0.015))
    assert 'none on the centre, 15 eV on the FWHM' in half.method
    assert 'no pull' in inf.method


# ---- the scatter's parts
EL = 'Zn'
EDGE = mca.ELEMENTS[EL][0]
LINE = mca.line_energy(EL)
DET = mca.Detector(noise=0.12, tail=0.01, tail_slope=0.15, shelf=2e-3)
TRUE = dict(logA=0.0, logR=0.0, angle=95.0, core=1.0, doppler=1.0, noise=0.12, escape=1.0, tail=0.01, tail_slope=0.15,
            shelf=2e-3, bg0=0.0, bg1=0.0, offset=0.0, rtail=0.0, rtail_slope=0.1)


def test_held_scatter_holds_the_parts_asked_and_sizes_both():
    beam = mca.Beam(energy=EDGE + 0.2, angle=95.0, compton_model='shells')
    s = mca.spectrum({EL: 3e5}, elastic=1e6, beam=beam, detector=DET, background=1.0, calib=(0.0, 0.01, 0.0),
                     channels=1200)
    y = np.random.default_rng(0).poisson(s.expected).astype(float)
    sh = S.ScatterShape(EDGE, dict(TRUE), {k: 0.0 for k in TRUE}, 0.0, 1)
    both = S.held_scatter(s.energy, y, EDGE + 0.2, LINE, sh)
    el = S.held_scatter(s.energy, y, EDGE + 0.2, LINE, sh, parts=('elastic',))
    co = S.held_scatter(s.energy, y, EDGE + 0.2, LINE, sh, parts=['compton'])
    assert both.sizes == el.sizes == co.sizes and both.shift == el.shift
    assert np.allclose(el.scatter + co.scatter, both.scatter, rtol=1e-12, atol=1e-12)
    assert el.scatter.sum() > 0 and co.scatter.sum() > 0
    assert np.array_equal(S.held_scatter(s.energy, y, EDGE + 0.2, LINE, sh, parts=('elastic', 'compton')).scatter,
                          both.scatter)
    with pytest.raises(ValueError):
        S.held_scatter(s.energy, y, EDGE + 0.2, LINE, sh, parts=('rayleigh',))


# ---- a preset's fit is the fit of its options
def test_rung_0_fits_as_fit_lines_did_bit_for_bit():
    """#739 step 1, rung 0's golden: Fit lines' fit under built-in fit-lines' options is the fit with the reader
    window's sum options of before (fitlines.DEFAULT_OPTIONS, the 0.12 keV noise, the escape stripped), number for
    number, on a series with its noise."""
    from lss_core import fitlines
    from lss_core.fitcore import fluorescence, presets
    _, total, _ = series(n=6, seed=5)
    po = presets.to_options(presets.built_in('fit-lines'), line_options=replace(fitlines.DEFAULT_OPTIONS,
                                                                                 x_range=(4.5, 5.5)))
    before = fluorescence.fit_line_series(total, replace(fitlines.DEFAULT_OPTIONS, x_range=(4.5, 5.5)), poisson=True,
                                          detector_width=None, noise_kev=0.12, strip_escapes=True)
    now = fluorescence.fit_line_series(total, poisson=True, **po.sum)
    assert po.fit == {'model': 'fit-lines', 'main': 'sum'}
    assert before['each'] and pickle.dumps(before) == pickle.dumps(now)     # every number, bit for bit


def test_the_gauss_preset_fits_as_fit_elements_at_its_defaults_bit_for_bit():
    from lss_core.fitcore import presets
    sp, tot, _ = series(n=6, seed=2)
    po = presets.to_options(presets.built_in('gauss'), line_options=OPT)
    a = fit_elements(sp, tot, po.elements)
    b = fit_elements(sp, tot, ElementsOptions(line_options=po.elements.line_options))
    for ra, rb in zip(a.total + [r for el in a.each for r in el], b.total + [r for el in b.each for r in el]):
        if ra is None or rb is None:
            assert ra is rb
            continue
        assert [(p.area, p.area_err, p.centre, p.fwhm) for p in ra.peaks] == \
            [(p.area, p.area_err, p.centre, p.fwhm) for p in rb.peaks]
    assert repr(a.combined) == repr(b.combined) and a.notes == b.notes


# ---- the tests review's mutants (each kills one change that no test above caught)
def test_no_term_fits_every_source_as_own():
    """With no term there is nothing for 'scale' or 'held' to scale: each fits as 'own' with no background."""
    sp, tot, _ = series(n=3, seed=7)
    got = {}
    for src in ('own', 'scale', 'held'):
        r = fit_elements(sp, tot, ElementsOptions(line_options=OPT, strip_escapes=False, background=src, terms=()))
        got[src] = [(q.peaks[0].area, q.peaks[0].area_err, q.chi2_dof) for row in r.each for q in row]
    assert got['scale'] == got['own'] and got['held'] == got['own']


def test_the_shape_fits_take_the_terms(monkeypatch):
    from lss_core.fitcore import elements as E
    seen = []
    real = E._fit_shape

    def spy(*a, **kw):
        seen.append(kw.get('powers', (0, 1)))
        return real(*a, **kw)
    monkeypatch.setattr(E, '_fit_shape', spy)
    fit(dict(n=3, seed=2, t=0.2, b=0.05), shape='gtail', terms=('constant', 'curvature'))
    assert seen and all(p == (0, 2) for p in seen)


def test_held_carries_every_terms_error(monkeypatch):
    """'held' carries the sum's background error along each of its terms: one Poisson map for the fit and one per
    term."""
    from lss_core.fitcore import elements as E
    held_calls = []
    real = E._poisson_map

    def spy(m, *a, **kw):
        if m.kind == 'held':
            held_calls.append(1)
        return real(m, *a, **kw)
    monkeypatch.setattr(E, '_poisson_map', spy)
    terms = ('constant', 'slope', 'curvature', 'cubic')
    res, _ = fit(dict(n=2, seed=3), background='held', terms=terms)
    n_fits = sum(q is not None for row in res.each for q in row)
    assert len(held_calls) == n_fits * (1 + len(terms))
