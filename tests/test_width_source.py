"""Where the line's width comes from (lss_core/fitcore/elements.py, ``ElementsOptions.width``; LSS_Reader2 #739 step 3
of the one engine, the owner 2026-12-17: "every option should combine with every other, one engine"): the width
pulled toward the series fit's (today's, the default), held at the series' sums' fits, at the detector's or at a fixed
FWHM, on the sum at each point and on each element, alone and with what is already in (the core, the tail and step,
the held scatter, the presets' rows, fit_point, the window's sum fit). Synthetic: test_core_shape.py's series (seven
elements of drawn widths 0.157 to 0.168 keV) and test_scatter.py's edge scan."""
from dataclasses import replace

import numpy as np
import pytest

from lss_core import mcaelements_fit as M
from lss_core.fitcore import compare as C
from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as F
from lss_core.fitcore import presets as P
from test_core_shape import rel_and_pull, scatter_fit, series
from test_fit_elements_presets import CENTRE, OPT, WIDTHS

N_EL = len(WIDTHS)


@pytest.fixture(scope='module')
def gauss():
    """A Gaussian line (no tail, no step) on each element at its own width."""
    return series(n=6, eta=0.0, t=0.0, step=0.0)


@pytest.fixture(scope='module')
def scan():
    from test_scatter import edge_scan
    spectra, total, beams, (peak, peak_tail), shapes = edge_scan()
    return spectra, total, beams, peak, peak_tail, shapes


def fit(drawn, shape='gauss', core='gaussian', **kw):
    sp, tot, _ = drawn
    opt = E.ElementsOptions(line_options=replace(OPT, shape=core), strip_escapes=False, shape=shape, core=core, **kw)
    return E.fit_elements(sp, tot, opt)


def widths(r):
    """(the sum's FWHM at each point, [each element's at each point])."""
    return (np.array([q.peaks[0].fwhm for q in r.total]),
            [np.array([q.peaks[0].fwhm for q in r.each[e] if q is not None]) for e in range(len(r.each))])


# ---- the options

def test_the_width_is_pulled_by_default_and_every_built_in_keeps_it():
    assert E.ElementsOptions().width == 'pulled' and tuple(E.WIDTHS) == ('pulled', 'sum', 'detector', 'fixed')
    assert all(P.to_options(p).elements.width == 'pulled' for p in P.BUILT_IN)   # every built-in keeps its numbers


@pytest.mark.parametrize('kw, match', [
    (dict(width='free'), 'width'),
    (dict(width='fixed'), 'fixed_fwhm_kev'),
    (dict(width='fixed', fixed_fwhm_kev=float('nan')), 'fixed_fwhm_kev'),
    (dict(noise_kev=-0.01), 'noise_kev'),
])
def test_the_options_are_checked(kw, match):
    with pytest.raises(ValueError, match=match):
        E.ElementsOptions(**kw).check()


def test_the_noise_and_the_fixed_fwhm_do_nothing_while_the_width_is_pulled(gauss):
    """Bit for bit: with the width pulled, the detector's noise, the run's noise and a fixed FWHM are not read."""
    a, b = fit(gauss), fit(gauss, noise_kev=0.3, noise_from_run=True, fixed_fwhm_kev=0.25, beam_kev=10.0)
    assert a.method == b.method and a.notes == b.notes
    assert [c['area'] for c in a.combined] == [c['area'] for c in b.combined]
    assert [q.peaks[0].area_err for q in a.total] == [q.peaks[0].area_err for q in b.total]


# ---- the solver: a held width is not a parameter

def test_a_width_held_at_its_best_value_leaves_the_rest_of_the_fit_where_it_was(gauss):
    """At the free fit's optimum, holding the FWHM there moves nothing else (the others are at their optimum too);
    its row and column of the covariance are 0, the dof gain one, and the height's error does not grow (the width's
    uncertainty is out of it)."""
    sp, tot, _ = gauss
    x, y = tot[-1][:, 0], tot[-1][:, 1] * 1e5                 # the series' counts (the monitor is 1e5)
    u = (x - CENTRE) / 0.5
    lo, hi = E._bounds('own', (4.5, 5.5), (0.03, 0.5))
    free = E._Model(x, u, 'own')
    th, cov, chi2, dof, at, ok, share, _live = E._poisson_map(free, y, [y.max(), CENTRE, 0.16, 50.0, 0.0], lo, hi, None)
    held = E._Model(x, u, 'own', held_w=th[2])
    th_h, cov_h, chi2_h, dof_h, at_h, ok_h, _, _ = E._poisson_map(held, y, [y.max(), CENTRE, 0.2, 50.0, 0.0], lo, hi,
                                                                (CENTRE, 0.16, 0.015, 0.015))
    assert ok and ok_h and th_h[2] == th[2]
    assert np.allclose(th_h[[0, 1, 3, 4]], th[[0, 1, 3, 4]], rtol=1e-4, atol=1e-6)
    assert np.all(cov_h[2] == 0) and np.all(cov_h[:, 2] == 0)
    assert dof_h == dof + 1 and 2 not in at_h
    assert cov_h[0, 0] <= cov[0, 0]
    sh, _ = E._area_and_error(th_h, cov_h, 1.0, held)
    assert sh == pytest.approx(E._area_and_error(th, cov, 1.0, free)[0], rel=1e-4)


# ---- each source, on the sum at each point and on each element

def test_a_fixed_width_is_held_at_every_point_and_element(gauss):
    r = fit(gauss, width='fixed', fixed_fwhm_kev=0.162)
    wt, we = widths(r)
    assert np.all(wt == 0.162) and all(np.all(w == 0.162) for w in we)
    assert all(q.peaks[0].fwhm_err == 0.0 for q in r.total)
    (s, sp_), (c, cp) = rel_and_pull(r, gauss[2])
    assert abs(s) < 0.005 and abs(c) < 0.005 and cp < 3, (s, c, cp)        # measured -0.21 %, -0.21 %, pull 1.04
    assert 'width: held at 0.162 keV' in r.method and 'none on the FWHM' in r.method
    assert "the areas' errors leave out its own uncertainty" in r.notes
    pulled = fit(gauss)
    assert r.dof['total'][0] == pulled.dof['total'][0] + 1                    # one parameter fewer
    assert r.fitted['total'][0] == pulled.fitted['total'][0] - 1
    assert r.dof['each'][0][0] == pulled.dof['each'][0][0] + 1


def test_the_detectors_width_is_each_parts_series_width_whatever_the_noise(gauss):
    """Width law C (#739; tests/test_width_law.py): held at each part's own series sum's width, moved by the rate
    (no rates here: that width at every point, as 'sum' holds it), so the noise no longer narrows it where the series
    has a credible line (before the law: noise 0.12 keV, 0.1614 keV, Combined -0.25 %; noise 0.10 keV, 0.1471 keV,
    -1.45 %). The noise sets the level where a part's series sum has no credible width (test_width_law)."""
    s_t, s_e = widths(fit(gauss, width='sum'))
    for noise in (0.12, 0.10):
        r = fit(gauss, width='detector', noise_kev=noise)
        wt, we = widths(r)
        assert np.allclose(wt, s_t, rtol=1e-12, atol=0) and all(np.allclose(x, y, rtol=1e-12, atol=0)
                                                                 for x, y in zip(we, s_e))
        c = rel_and_pull(r, gauss[2])[1][0]
        assert -0.005 < c < 0.005, (noise, c)
        assert "width: held at the detector's" in r.method
        assert 'the width held by the law in the rate' in r.notes and '(7 of the 8 parts)' not in r.notes
        assert 'credible (8 of the 8 parts)' in r.notes, r.notes


def test_the_noise_from_the_run(gauss, monkeypatch):
    """With ``noise_from_run`` the noise is measured from the elastic peak on the series' sum where the beam is given
    (``measure_run_noise``, as Fit lines' ``width_from_run``), only where a part's level comes from the noise (width
    law C, #739): with each part's series sum's width credible, nothing is measured. Without a beam, with a beam that
    moves over the series (an energy scan), or where the elastic gives no measurement, the noise as set, and the notes
    say why (``_noise_of``, which the law takes its noise from)."""
    seen = []

    def measured(x, data, beam, o, family=None):
        seen.append(beam)
        return dict(used=True, noise_kev=0.1, why='')
    monkeypatch.setattr(E, 'measure_run_noise', measured)
    r = fit(gauss, width='detector', noise_from_run=True, beam_kev=[10.0] * len(gauss[1]))
    assert seen == [] and 'credible (8 of the 8 parts)' in r.notes                  # not needed: not measured
    o = E.ElementsOptions(line_options=OPT).line_options

    def noise(**kw):
        return E._noise_of(E.ElementsOptions(line_options=OPT, width='detector', noise_from_run=True, **kw), o,
                           gauss[1])
    n, how, src = noise(beam_kev=[10.0] * len(gauss[1]))
    assert seen == [10.0] and (n, src) == (0.1, 'run') and "measured from the elastic peak on the series' sum" in how
    n, how, src = noise()
    assert (n, src) == (0.12, 'default') and 'no beam energy was given' in how
    n, how, _ = noise(beam_kev=np.linspace(9.9, 10.4, len(gauss[1])))
    assert seen == [10.0] and n == 0.12 and 'the beam moves over the series (0.5 keV)' in how   # not measured
    monkeypatch.setattr(E, 'measure_run_noise', lambda *a, **k: dict(used=False, why='no elastic peak'))
    n, how, _ = noise(beam_kev=10.0)
    assert n == 0.12 and 'no elastic peak' in how


def test_the_sums_width_holds_each_element_at_its_own(gauss):
    """Each element held at the FWHM fitted on its own sum, the sum at each point at the series' sum's: the elements'
    drawn widths come back within 3 eV (measured 0.1648, 0.1581, 0.1623, 0.1681, 0.1603, 0.1629, 0.1570 for
    0.166, 0.158, 0.161, 0.168, 0.160, 0.163, 0.157), each the same at every point, and the areas read as the pulled
    fit's (measured Combined -0.18 % and -0.19 %)."""
    r = fit(gauss, width='sum')
    wt, we = widths(r)
    assert np.all(wt == wt[0]) and all(np.all(w == w[0]) for w in we)
    assert np.all(np.abs(np.array([w[0] for w in we]) - WIDTHS) < 0.003), [w[0] for w in we]
    c = rel_and_pull(r, gauss[2])[1]
    assert abs(c[0]) < 0.005 and c[1] < 3, c
    assert "width: held at the series' sum's (each element's own sum's)" in r.method
    assert "the width held at the series' sums' fits" in r.notes


# ---- combinations with what is already in (rule 1 of the one engine's steps)

def test_the_sums_width_with_the_pseudo_voigt_core_and_the_tail():
    """A pseudo-Voigt line with a tail and a step, its width held at the series' sums' fits with the same model:
    Combined within 1 % of the truth with honest pulls, on the sum and on each element."""
    drawn = series(n=6, eta=0.4)
    r = fit(drawn, shape='tail', core='pseudo-voigt', width='sum')
    (s, sp_), (c, cp) = rel_and_pull(r, drawn[2])
    assert abs(s) < 0.01 and abs(c) < 0.01 and sp_ < 3 and cp < 3, (s, sp_, c, cp)
    wt, we = widths(r)
    assert np.all(wt == wt[0]) and all(np.all(w == w[0]) for w in we)
    assert 0.0 <= r.line_shape['total']['eta'] <= 1.0


@pytest.mark.parametrize('width, kw', [('sum', {}), ('detector', dict(noise_kev=0.12)),
                                       ('fixed', dict(fixed_fwhm_kev=0.19))])
def test_each_held_width_with_the_pseudo_voigt_core_the_tail_and_the_held_scatter(scan, width, kw):
    """Main man's combination for step 3: on the edge scan (three elements of detector noise 0.115, 0.12 and 0.13
    keV; the pulled sum's FWHM 0.182 to 0.188 keV), the pseudo-Voigt core with the tail, the step and the scatter held,
    its width held each way, gives finite areas and errors on the sum at each point and on each element, the held width
    at every one, within 1 % of the pulled width's areas above the edge, and Combined within 1 % of the photopeak with
    its tail. Measured: 'sum' (the elements 0.1845, 0.1847, 0.1946 keV) -0.09 to +0.06 %, Combined -0.18 to 0.00 %;
    'detector' (0.1857 keV) -0.34 to +0.02 %, -0.37 to -0.19 %; 'fixed' 0.19 keV -0.46 to +0.24 %, -0.28 to
    -0.02 %."""
    _, _, beams, _, peak_tail, _ = scan
    from test_scatter import EDGE
    above = beams > EDGE
    r = scatter_fit(scan, 'pseudo-voigt', shape='tail', width=width, **kw)
    ref = scatter_fit(scan, 'pseudo-voigt', shape='tail')
    hw = r.series['held_width']
    assert hw is not None and len(hw['elements']) == len(r.each)
    for k in range(len(r.total)):
        pairs = [(r.total[k], E._hw_at(hw['total'], k), ref.total[k])] + \
            [(r.each[e][k], E._hw_at(hw['elements'][e], k), ref.each[e][k]) for e in range(len(r.each))]
        for res, w, g in pairs:
            p = res.peaks[0]
            assert np.isfinite(p.area) and np.isfinite(p.area_err) and p.area_err > 0
            assert p.fwhm == w and p.fwhm_err == 0.0
            if above[k]:
                assert abs(p.area / g.peaks[0].area - 1) < 0.01, (width, k, p.area / g.peaks[0].area - 1)
    a = np.array([c['area'] for c in r.combined])[above]
    assert np.all(np.abs(a / peak_tail[above] - 1) < 0.01), a / peak_tail[above] - 1
    assert 'the scatter peak held' in r.combined[0]['method'] and 'width: held' in r.combined[0]['method']


# ---- the presets' rows act on both fits

WIDTH_ROWS = ('sum.fixed_fwhm_kev', 'sum.width', 'sum.noise_kev', 'width.from_run')


def test_the_width_rows_act_on_both_fits():
    rows = {o.path: o for o in P.OPTIONS}
    assert all(rows[p].acts_on == 'both' for p in WIDTH_ROWS)           # their "sum fit only" labels go (#739 step 3)


@pytest.mark.parametrize('width, fixed, want', [
    ('auto', 0.0, 'pulled'), ('sum', 0.0, 'sum'), ('detector', 0.0, 'detector'),
    ('auto', 0.18, 'fixed'), ('sum', 0.18, 'fixed'),
    ('detector', 0.18, 'detector'),            # Fit lines: the detector's width replaces a fixed FWHM
])
def test_the_presets_width_is_the_per_element_width(width, fixed, want):
    p = P.built_in('tail')
    P.set_path(p, 'sum.width', width)
    P.set_path(p, 'sum.fixed_fwhm_kev', fixed)
    P.set_path(p, 'sum.noise_kev', 0.11)
    eo = P.to_options(p).elements
    assert eo.width == want and eo.noise_kev == 0.11 and eo.fixed_fwhm_kev == fixed
    assert eo.noise_from_run == (want == 'detector')        # read only there, so every built-in's options are as before
    words = ' '.join(P.describe(p))
    assert ("Each element's width" in words) == (want != 'pulled')


def test_the_run_noise_gets_the_beam_without_the_scatter():
    """The detector's width with the noise from the run needs the beam energies, which only the held scatter took
    before: they are passed where it is asked, not otherwise, and energies in eV are refused with words. The family's
    lines need them too (every built-in's since #739 (c)): there they pass for those alone, the noise not read."""
    p = P.built_in('tail')
    eo = P.to_options(p, beam_kev=[10.0, 10.1]).elements                             # the family's lines: 'window'
    assert p['family']['mode'] == 'window' and list(eo.beam_kev) == [10.0, 10.1] and not eo.noise_from_run
    P.set_path(p, 'family.mode', 'none')                                              # the run's noise alone, below
    assert P.to_options(p, beam_kev=[10.0, 10.1]).elements.beam_kev is None          # the width pulled: not read
    P.set_path(p, 'sum.width', 'detector')
    assert list(P.to_options(p, beam_kev=[10.0, 10.1]).elements.beam_kev) == [10.0, 10.1]
    po = P.to_options(p, beam_kev=[10000.0, 10100.0])
    assert po.elements.beam_kev is None and any('looks like eV' in w for w in po.words)
    P.set_path(p, 'width.from_run', False)
    assert P.to_options(p, beam_kev=[10.0, 10.1]).elements.beam_kev is None


def test_the_window_takes_the_sums_measured_noise():
    """In the window both fits hold the one detector width: the per-element fit takes the noise Fit lines' sum fit
    measured from the run's elastic, where it measured it."""
    eo = E.ElementsOptions(width='detector', noise_from_run=True)
    got, notes = M._sum_noise(eo, dict(noise=dict(kev=0.105, source='run', measured=None)))
    assert got.noise_kev == 0.105 and not got.noise_from_run and '0.105 keV' in notes[0]
    for tres in (dict(noise=dict(kev=0.12, source='default', measured=None)), {}, None):
        assert M._sum_noise(eo, tres) == (eo, [])
    pulled = E.ElementsOptions(noise_from_run=True)
    assert M._sum_noise(pulled, dict(noise=dict(kev=0.105, source='run')))[0] is pulled


def test_the_compare_counts_a_width_fitted_on_each_elements_sum():
    assert C._held_count(E.ElementsOptions(width='sum')) == C._held_count(E.ElementsOptions()) + 1
    assert C._held_count(E.ElementsOptions(width='detector')) == C._held_count(E.ElementsOptions())


def test_the_bounds_are_a_series_option_where_the_width_is_fitted_on_the_sums(gauss):
    """With the width held at the series' sums' fits, the FWHM bounds shape that fit: fit_point refuses a change of
    them (the series must be fitted again), where with the width pulled on a Gaussian line they are a point option."""
    assert 'fwhm_bounds' in E.point_options(E.ElementsOptions())
    assert 'fwhm_bounds' not in E.point_options(E.ElementsOptions(width='sum'))
    sp, tot, _ = gauss
    opt = E.ElementsOptions(line_options=OPT, strip_escapes=False, width='sum')
    fit_ = E.fit_elements(sp, tot, opt)
    with pytest.raises(ValueError, match='fwhm_bounds'):
        E.fit_point(tot[0], [s[0] for s in sp], E.held_from(fit_), 0, replace(opt, fwhm_bounds=(0.05, 0.4)))
