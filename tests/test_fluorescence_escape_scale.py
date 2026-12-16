"""#548 part 2, the owner's rule (2026-12-09, by menu on the private card s29): one Si escape scale per energy scan,
fitted where the escape is alone below the edge (``fluorescence.escape_scale``) and held along the scan: Fit lines'
strip on both of its paths and its limits, the per-element fits and the compare (``escape_scale``), found by the Fit
lines plan that the window and the Experiment layout share (``fitlines.scan_escape``).

The spectra here are synthetic energy scans with a known escape: a Gaussian elastic peak at the beam, a flat
background, Nd's Lα line above its L3 edge (6.208 keV, ``exafs.edge_table``), and the escape: ``scale`` times Reed's
fraction of the noise-free counts 1.740 keV up, as ``strip_escape`` takes it off. Counts are Poisson."""
import numpy as np
import pytest

from lss_core import fitlines
from lss_core.fitcore import elements, fluorescence as fluo, peaks

EDGE, ND_LA = 6.208, 5.2302
E = np.arange(0.5, 8.0, 0.01)


def _spectrum(beam, scale, rng, elastic=4e5, background=20.0, line=3e4):
    sd = 0.055
    mu = background + elastic * 0.01 * np.exp(-0.5 * ((E - beam) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    if beam > EDGE:
        mu = mu + line * 0.01 * np.exp(-0.5 * ((E - ND_LA) / 0.06) ** 2) / (0.06 * np.sqrt(2 * np.pi))
    up = E + fluo.SI_KA_KEV
    esc = scale * np.array([fluo.si_escape_fraction(v) for v in up]) * np.interp(up, E, mu, right=0.0)
    y = rng.poisson(mu + esc).astype(float)
    return np.column_stack([E, y, np.sqrt(y)])


def _scan(scale, seed=0, n_below=12, n_above=20, **kw):
    rng = np.random.default_rng(seed)
    beams = np.concatenate([np.linspace(EDGE - 0.15, EDGE - 0.03, n_below), np.linspace(EDGE + 0.01, EDGE + 0.4,
                                                                                         n_above)])
    return [_spectrum(b, scale, rng, **kw) for b in beams], beams


def test_the_scale_comes_back_with_an_honest_error():
    pulls = []
    for seed in range(40):
        data, beams = _scan(1.3, seed)
        r = fluo.escape_scale(data, beams, EDGE)
        assert r['used'] and r['points'] == 12, r['why']
        pulls.append((r['scale'] - 1.3) / r['error'])
    pulls = np.array(pulls)
    assert abs(np.mean(pulls)) < 3 / np.sqrt(len(pulls))          # unbiased
    assert 0.7 < np.std(pulls) < 1.35, np.std(pulls)               # its error about right


def test_few_counts_do_not_pull_the_scale_low():
    """Weights from the counts read a scale low where the counts are few (0.7 to 1.2 on single elements of a quiet
    real scan whose sum reads 1.37); the fit weights by its model's Poisson variance after the first pass."""
    got = []
    for seed in range(30):
        data, beams = _scan(1.3, seed, elastic=2e4, background=0.5)
        r = fluo.escape_scale(data, beams, EDGE, max_error=1.0)
        got.append((r['scale'] if r['used'] else r['fitted'], r['error']))
    s, e = np.array(got).T
    assert abs(np.mean(s) - 1.3) < 3 * np.std(s) / np.sqrt(len(s)), (np.mean(s), np.std(s))


def test_only_points_below_the_edge_count():
    """Above the edge the line is excited and other lines may lie under the escape: they are not used. Doubling the
    escape above the edge leaves the scale as it was."""
    data, beams = _scan(1.3, 3)
    rng = np.random.default_rng(99)
    noisy = [d if b < EDGE else _spectrum(b, 2.6, rng) for d, b in zip(data, beams)]
    a, b = fluo.escape_scale(data, beams, EDGE), fluo.escape_scale(noisy, beams, EDGE)
    assert a['scale'] == b['scale'] and a['points'] == b['points'] == 12


@pytest.mark.parametrize('kw,why', [
    (dict(edge_kev=None), 'no edge'),
    (dict(beams=None), 'no beam energy'),
    (dict(n_below=2), "2 points below the edge"),
    (dict(max_error=1e-6), 'too unsure'),
])
def test_without_enough_below_the_edge_reeds_fraction_stays(kw, why):
    data, beams = _scan(1.3, 1, n_below=kw.pop('n_below', 12))
    args = dict(beams=beams, edge_kev=EDGE)
    args.update(kw)
    r = fluo.escape_scale(data, args.pop('beams'), args.pop('edge_kev'), **args)
    assert (r['used'], r['scale']) == (False, 1.0) and why in r['why'], r['why']


def test_fit_lines_strips_at_the_scale_given():
    """``fit_line_series``' ``escape_scale`` is the strip's: the same as fitting spectra stripped by hand at that
    scale; the result says the scale it used."""
    data, beams = _scan(1.3, 5)
    data = [d for d, b in zip(data, beams) if b > EDGE][:6]
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(ND_LA,), x_range=(4.95, 5.5))
    a = fluo.fit_line_series(data, o, escape_scale=1.3, credible=False)
    b = fluo.fit_line_series([fluo.strip_escape(d, 1.3) for d in data], o, strip_escapes=False, credible=False)
    c = fluo.fit_line_series(data, o, credible=False)
    j = a['j']
    assert [r.peaks[j].area for r in a['each']] == [r.peaks[j].area for r in b['each']]
    assert a['escape_scale'] == 1.3 and c['escape_scale'] == 1.0 and b['escape_scale'] == 1.0
    assert [r.peaks[j].area for r in a['each']] != [r.peaks[c['j']].area for r in c['each']]


def test_the_plan_finds_the_scan_s_scale_and_a_fixed_beam_keeps_reeds():
    data, beams = _scan(1.3, 7)
    pars = [{'Energy': float(b)} for b in beams]
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(ND_LA,), x_range=(4.95, 5.5))
    plan = fitlines.plan(data, pars, o, line_opts=fitlines.line_options({}))
    assert plan.escape['used'] and plan.escape['edge'][0] == 'Nd L'
    assert plan.fit['escape_scale'] == plan.escape['scale'] and abs(plan.escape['scale'] - 1.3) < 4 * plan.escape['error']
    assert any('Si escape: fitted below the edge' in t for t, _ in plan.notices)
    assert plan.kwargs()['escape_scale'] == plan.escape['scale']
    # a fixed beam above the edge: no scale, no words, the plan's keywords as before
    fixed = [{'Energy': 6.5} for _ in beams]
    p2 = fitlines.plan(data, fixed, o, line_opts=fitlines.line_options({}))
    assert p2.escape is None and 'escape_scale' not in p2.fit and not any('Si escape' in t for t, _ in p2.notices)
    # the escape not stripped, or fitted: no scale either
    for mode in ('none', 'fit'):
        p3 = fitlines.plan(data, pars, o, line_opts=dict(fitlines.line_options({}), strip_escape=mode))
        assert p3.escape is None and 'escape_scale' not in p3.fit


def test_the_recipe_carries_the_scale_only_where_it_is_not_one():
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(ND_LA,), x_range=(4.95, 5.5))
    lf = dict(options=o, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True)
    assert 'escape_scale' not in fitlines.recipe_line(lf)
    assert ', escape_scale=1.34)' in fitlines.recipe_line(dict(lf, escape_scale=1.34))


def test_the_per_element_options_take_the_scale():
    assert elements.ElementsOptions(escape_scale=1.3).check().escape_scale == 1.3
    for bad in (0.0, -1.0, float('nan')):
        with pytest.raises(ValueError, match='escape_scale'):
            elements.ElementsOptions(escape_scale=bad).check()
