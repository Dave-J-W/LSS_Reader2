"""The line's core (lss_core/fitcore/elements.py, ``ElementsOptions.core``; LSS_Reader2 #739 step 2 of the one engine,
the owner 2026-12-17: "every option should combine with every other, one engine"): Fit lines' three shapes, the
Gaussian, the Lorentzian and the pseudo-Voigt, in the per-element fit, each with the tail and the step, on the sum at
each point and on each element, alone and with what is already in (the held scatter, the shape freed, the presets'
one shape, the compare's parts). Synthetic: a pseudo-Voigt line with a tail and a step drawn on the grid of
tests/test_fit_elements_presets.py, and test_scatter.py's edge scan."""
import math
from dataclasses import replace

import numpy as np
import pytest
from scipy.special import erfc

from lss_core.fitcore import compare as C
from lss_core.fitcore import elements as E
from lss_core.fitcore import peaks
from lss_core.fitcore import presets as P
from test_fit_elements_presets import CENTRE, DX, MONITOR, OPT, SHARES, SHIFTS, SIG, WIDTHS, X
from test_scatter import EDGE, LINE, edge_scan

GAREA = math.sqrt(math.pi / (4 * math.log(2)))


def pv_line(x, c, w, eta, t, b, step):
    """The line per keV for unit area, written out apart from the code: a pseudo-Voigt core of FWHM w and Lorentzian
    share eta (a share 1 - t of the area), a Hypermet tail on the Gaussian of that FWHM (share t), and a step (per
    keV of the area, not in it)."""
    s = w * SIG
    d = x - c
    g = np.exp(-0.5 * (d / s) ** 2)
    lor = 1.0 / (1.0 + (2 * d / w) ** 2)
    core = (eta * lor + (1 - eta) * g) / (w * (eta * math.pi / 2 + (1 - eta) * GAREA))
    tail = np.exp(d / b + s * s / (2 * b * b)) * erfc(d / (math.sqrt(2) * s) + s / (math.sqrt(2) * b)) / (2 * b)
    return (1 - t) * core + t * tail + step * erfc(d / (math.sqrt(2) * s)) / 2


def series(n=8, seed=2, area=60000.0, eta=0.4, t=0.25, b=0.05, step=0.02, bg=(40.0, -10.0)):
    """n points of seven elements (test_fit_elements_presets' shares, shifts and widths), the line's area rising from
    0.3 to 1.2 of ``area``, on a straight background. Returns (spectra, total, the true areas per point: the core's
    and the tail's, the whole curve's, also beyond the window)."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    for k in range(n):
        a = area * (0.3 + k / n)
        ys, vs, tr = 0.0, 0.0, 0.0
        for e, (sh, dc, w) in enumerate(zip(SHARES, SHIFTS, WIDTHS)):
            mu = sh * a * DX * pv_line(X, CENTRE + dc, w, eta, t, b, step) + sh * (bg[0] + bg[1] * u)
            c = rng.poisson(mu).astype(float)
            y, s = c / MONITOR, np.sqrt(np.maximum(c, 1.0)) / MONITOR
            spectra[e].append(np.column_stack([X, y, s]))
            tr += sh * a * DX / MONITOR
            ys, vs = ys + y, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
        truth.append(tr)
    return spectra, total, np.array(truth)


def fit(drawn, core, shape='tail', **kw):
    sp, tot, _ = drawn
    opt = E.ElementsOptions(line_options=replace(OPT, shape=core), strip_escapes=False, shape=shape, core=core, **kw)
    return E.fit_elements(sp, tot, opt)


def rel_and_pull(r, truth):
    """(median of area / truth - 1, largest |pull|) of the sum at each point and of the elements combined."""
    a = np.array([q.peaks[0].area for q in r.total])
    e = np.array([q.peaks[0].area_err for q in r.total])
    ca = np.array([c['area'] for c in r.combined])
    ce = np.array([c['area_err'] for c in r.combined])
    return ((float(np.median(a / truth - 1)), float(np.max(np.abs((a - truth) / e)))),
            (float(np.median(ca / truth - 1)), float(np.max(np.abs((ca - truth) / ce)))))


@pytest.fixture(scope='module')
def pv04():
    return series(eta=0.4)


@pytest.fixture(scope='module')
def lorentz():
    return series(eta=1.0, t=0.2)


# ---- the core itself

def test_the_cores_are_fit_lines_shapes_and_the_gaussian_is_the_default():
    assert tuple(E.CORES) == peaks.SHAPES
    assert E.ElementsOptions().core == 'gaussian'
    assert all(P.to_options(p).elements.core == 'gaussian' for p in P.BUILT_IN)   # every built-in keeps its numbers


@pytest.mark.parametrize('core, eta', [('gaussian', 0.0), ('lorentzian', 1.0), ('pseudo-voigt', 0.3)])
def test_each_core_is_fit_lines_profile_and_area(core, eta):
    x = np.linspace(4.0, 6.0, 2001)
    sp = {} if core == 'gaussian' else {'core': core, 'eta': 0.3}
    got = E._line(x, 2.0, 5.0, 0.16, 'gauss', sp)
    np.testing.assert_allclose(got, 2.0 * peaks._profile(x, 5.0, 0.16, eta, core), rtol=1e-12, atol=1e-14)
    assert math.isclose(2.0 * 0.16 * E._unit_area(sp), peaks._area(2.0, 0.16, eta, core), rel_tol=1e-14)


@pytest.mark.parametrize('core', ['lorentzian', 'pseudo-voigt'])
def test_the_tail_is_a_share_of_the_line_and_the_step_is_not(core):
    """On every core the line's area L = h w a / (1 - tail), a the core's area per unit height and FWHM: the tail
    holds tail x L, and the step stands step x L per keV far below the line (as on the Gaussian core)."""
    h, c, w = 3.0, 5.0, 0.16
    sp = dict(core=core, eta=0.3, tail=0.25, tail_kev=0.05, step=0.4)
    L = h * w * E._unit_area(sp) / (1 - 0.25)
    x = np.arange(c - 3.0, c + 1.0, 1e-4)
    tail = E._line(x, h, c, w, 'gtail', sp) - E._line(x, h, c, w, 'gauss', sp)
    assert math.isclose(float(np.sum(tail)) * 1e-4, 0.25 * L, rel_tol=1e-4)
    stepped = E._line(np.array([c - 1.5]), h, c, w, 'tail', sp) - E._line(np.array([c - 1.5]), h, c, w, 'gtail', sp)
    assert math.isclose(float(stepped[0]), 0.4 * L, rel_tol=1e-9)


def test_the_options_check_the_core_and_its_share():
    with pytest.raises(ValueError, match='core'):
        E.ElementsOptions(core='voigt').check()
    with pytest.raises(ValueError, match='shape_free'):
        E.ElementsOptions(shape_free=('eta',)).check()               # a Gaussian has no Lorentzian share
    with pytest.raises(ValueError, match='shape_pull'):
        E.ElementsOptions(core='lorentzian', shape_free=True, shape_pull={'eta': 0.1}).check()
    E.ElementsOptions(core='pseudo-voigt', shape='gtail', shape_free=('eta',), shape_pull={'eta': 0.1}).check()
    assert E._pars_of('tail', 'pseudo-voigt') == ('tail', 'tail_kev', 'step', 'eta')
    assert E._pars_of('gauss', 'lorentzian') == ()


# ---- known truth: a pseudo-Voigt line with a tail and a step

def test_the_pseudo_voigt_core_reads_a_pseudo_voigt_line_with_its_tail_and_step(pv04):
    """Measured (seed 2, 8 points): the pseudo-Voigt core read the sum -0.23 % (median, largest |pull| 1.8) and the
    elements combined -0.05 % (1.4), eta 0.41 on the series' sum against the drawn 0.4; the Gaussian core with the
    same tail and step read -10.6 % (|pull| up to 26): a tenth of the line lies in the Lorentzian's wings."""
    r = fit(pv04, 'pseudo-voigt')
    (rs, ps), (rc, pc) = rel_and_pull(r, pv04[2])
    assert abs(rs) < 0.006 and ps < 4 and abs(rc) < 0.006 and pc < 4, (rs, ps, rc, pc)
    assert abs(r.line_shape['total']['eta'] - 0.4) < 0.05 and r.line_shape['core'] == 'pseudo-voigt'
    for res in [r.total[3]] + [r.each[e][3] for e in range(len(SHARES))]:
        assert res.peaks[0].shape == 'pseudo-voigt' and 0.0 <= res.peaks[0].eta <= 1.0
        assert res.line_shape['eta'] == res.peaks[0].eta                       # held at the sums' eta
    assert 'line: a pseudo-Voigt' in r.combined[0]['method'] and 'a low-side tail' in r.combined[0]['method']
    (rg, _), _ = rel_and_pull(fit(pv04, 'gaussian'), pv04[2])
    assert rg < -0.05, rg


def test_the_lorentzian_core_reads_a_lorentzian_line_and_the_pseudo_voigt_finds_it(lorentz):
    """Measured: the Lorentzian core -0.29 % on the sum (|pull| up to 1.6), the pseudo-Voigt's eta at its bound 1."""
    (rs, ps), (rc, pc) = rel_and_pull(fit(lorentz, 'lorentzian'), lorentz[2])
    assert abs(rs) < 0.006 and ps < 4 and abs(rc) < 0.006 and pc < 4, (rs, ps, rc, pc)
    r = fit(lorentz, 'pseudo-voigt')
    assert r.line_shape['total']['eta'] > 0.95


def test_eta_freed_at_each_point_follows_the_line(pv04):
    """The share freed at each point (shape_free) is fitted there: each point has its own, near the drawn 0.4."""
    r = fit(pv04, 'pseudo-voigt', shape='gtail', shape_free=('eta',))
    etas = np.array([q.line_shape['eta'] for q in r.total])
    assert len(set(etas.tolist())) == len(etas) and abs(np.median(etas) - 0.4) < 0.08, etas
    assert 'eta free at each point' in r.combined[0]['method']


# ---- the combination: the pseudo-Voigt core with the tail, the step and the held scatter

@pytest.fixture(scope='module')
def scan():
    spectra, total, beams, (peak, peak_tail), shapes = edge_scan()
    return spectra, total, beams, peak, peak_tail, shapes


def scatter_fit(scan, core, **kw):
    spectra, total, beams, _, _, shapes = scan
    line = peaks.FitOptions(shape=core, background='linear', n_peaks=1, max_peaks=1,
                            x_range=(LINE - 0.4, LINE + 0.4), centres=(LINE,))
    return E.fit_elements(spectra, total, E.ElementsOptions(
        line_options=line, strip_escapes=False, scatter='model', beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes,
        core=core, **kw))


def test_the_pseudo_voigt_core_with_the_tail_and_the_held_scatter_on_the_sum_and_on_an_element(scan):
    """Main man's combination for step 2: on the edge scan (a Gaussian detector line with its own low tail) the
    pseudo-Voigt core with the tail, the step and the scatter held reads what the Gaussian core reads there, on the
    sum at each point and on each element, with finite errors and the scatter held under the line. Measured: eta 0.016
    on the series' sum, the areas within 0.43 % of the Gaussian core's (median +0.27 %), Combined within 0.19 % of the
    photopeak with its tail (the Gaussian core's within 0.27 %)."""
    _, _, beams, _, peak_tail, _ = scan
    above = beams > EDGE
    pv = scatter_fit(scan, 'pseudo-voigt', shape='tail')
    ga = scatter_fit(scan, 'gaussian', shape='tail')
    assert 'line: a pseudo-Voigt' in pv.combined[0]['method'] and 'the scatter peak held' in pv.combined[0]['method']
    for k in np.flatnonzero(above):
        for r, g in [(pv.total[k], ga.total[k])] + [(pv.each[e][k], ga.each[e][k]) for e in range(len(pv.each))]:
            p = r.peaks[0]
            assert isinstance(r, E.ShapedFitResult) and p.shape == 'pseudo-voigt' and 0.0 <= p.eta <= 1.0
            assert np.isfinite(p.area_err) and p.area_err > 0 and len(r.held) and np.any(r.held[1] > 0)
            assert abs(p.area / g.peaks[0].area - 1) < 0.01, (k, p.area / g.peaks[0].area - 1)
    a = np.array([c['area'] for c in pv.combined])[above]
    assert np.all(np.abs(a / peak_tail[above] - 1) < 0.01), a / peak_tail[above] - 1
    assert pv.line_shape['total']['eta'] < 0.1                      # a Gaussian line: little Lorentzian share


def test_the_lorentzian_core_with_the_tail_and_the_held_scatter_gives_a_number(scan):
    """A fit never refuses: the Lorentzian core under the held scatter, on a Gaussian line, gives finite areas and
    errors everywhere. Measured: Combined +6.9 to +7.4 % above the photopeak with its tail, 32 to 33 of its errors:
    a Lorentzian is the wrong core for a Gaussian line, and its wings take part of the scatter's low side."""
    r = scatter_fit(scan, 'lorentzian', shape='gtail')
    for k in range(len(r.total)):
        for res in [r.total[k]] + [r.each[e][k] for e in range(len(r.each))]:
            assert np.isfinite(res.peaks[0].area) and np.isfinite(res.peaks[0].area_err) and res.peaks[0].area_err > 0
            assert res.peaks[0].shape == 'lorentzian' and res.peaks[0].eta == 1.0


# ---- the presets: one shape for both fits

def test_the_presets_peak_shape_is_the_per_element_core():
    row = next(o for o in P.OPTIONS if o.path == 'sum.shape')
    assert row.acts_on == 'both'                     # its "sum fit only" label goes (#739 step 2)
    p = P.built_in('tail-scatter')
    P.set_path(p, 'sum.shape', 'pseudo-voigt')
    po = P.to_options(p)
    assert po.elements.core == 'pseudo-voigt' and po.sum['options'].shape == 'pseudo-voigt'
    assert po.elements.shape == 'tail'


def test_the_compare_draws_each_cores_parts(pv04):
    """The compare's one-point plot (D1) on the pseudo-Voigt core: the core, the tail, the step and the background
    add up to the model, and its table carries eta."""
    sp, tot, _ = pv04
    p = P.built_in('tail')
    p['sum']['escape'] = 'none'
    P.set_path(p, 'sum.shape', 'pseudo-voigt')
    c = C.compare([p], tot, elements=sp, line_options=OPT)
    for element in (None, 2):
        d = c.curves('tail', 3, element)
        np.testing.assert_allclose(d['core'] + d['tail'] + d['step'] + d['background'] + d['held'], d['model'],
                                   rtol=1e-10, atol=1e-12)
        assert np.all(d['tail'] >= -1e-12) and np.any(d['tail'] > 0) and np.any(d['core'] > 0)
    assert np.all(np.isfinite(c.points['tail']['total']['eta'])) and np.all(c.points['tail']['total']['eta'] >= 0)
