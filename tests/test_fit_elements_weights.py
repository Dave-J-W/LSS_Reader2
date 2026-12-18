"""The weights in the per-element fit, and Scale errors by sqrt(chi2/dof) removed (LSS_Reader2 #739 step 6 of the one
engine; the owner 2026-12-17: "every option should combine with every other, one engine"; and 2026-12-18, on the
scale: "I don't believe the sqrt(chi-squared/dof) is legit statistics. It was a legacy effect but not worth
preserving"). ``ElementsOptions.weights`` ('poisson' | 'data', Fit lines' names) is the Weights row's in both fits;
no option scales an error by the fit's chi2/dof any more, and an old recipe, script or preset that sets one still
loads, the value ignored with a word. Known truth: Poisson draws of a Gaussian line on three elements, the escape
scan of tests/test_escape_fit.py for the combinations, and its Fe K scan (scatter held, tail, the family's Kbeta, the
escape fitted) for all of them at once."""
import math
import warnings
from dataclasses import replace

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence, peaks
from lss_core.fitcore import presets as P

import test_escape_fit as TE

G = 4 * math.log(2)
X = np.round(np.arange(7.50, 8.6001, 0.005), 4)
LINE, FWHM = 8.05, 0.16
SHARES = (0.40, 0.35, 0.25)
BOX = (7.6, 8.5)


def drawn(seed=7, n=6, counts=400.0, level=40.0):
    """n points of three elements (``SHARES``): a Gaussian line of ``counts`` at its top (rising 15 % a point) on a
    sloping background, each channel drawn Poisson, its sigma the count's root (1 where it is 0). Returns (spectra,
    total)."""
    rng = np.random.default_rng(seed)
    spectra = [[] for _ in SHARES]
    total = []
    for k in range(n):
        mu = level + 3.0 * (X - 8.0) + counts * (1 + 0.15 * k) * np.exp(-G * ((X - LINE) / FWHM) ** 2)
        ys, vs = 0.0, 0.0
        for e, sh in enumerate(SHARES):
            c = rng.poisson(sh * mu).astype(float)
            s = np.sqrt(np.maximum(c, 1.0))
            spectra[e].append(np.column_stack([X, c, s]))
            ys, vs = ys + c, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
    return spectra, total


FO = peaks.FitOptions(n_peaks=1, centres=(LINE,), x_range=BOX)


def fit(data, **kw):
    return E.fit_elements(data[0], data[1], E.ElementsOptions(line_options=FO, **kw))


# --- the weights ---

def test_data_weights_read_the_line_within_its_errors_beside_poisson():
    """At Poisson scatter the data weights' combined areas read Poisson's within an error at every point (a few counts
    on thousands), with chi2/dof near 1 and errors within 30 % of Poisson's; the method's words say the weights, and
    Poisson's words are today's."""
    data = drawn(counts=900.0)
    fp, fd = fit(data), fit(data, weights='data')
    for cp, cd in zip(fp.combined, fd.combined):
        assert abs(cd['area'] - cp['area']) < cp['area_err'], (cd['area'], cp['area'], cp['area_err'])
        assert 0.7 < cd['area_err'] / cp['area_err'] < 1.3
    assert all(0.6 < r.chi2_dof < 1.6 for rs in fd.each for r in rs)
    assert "weights: least squares on the spectrum's own sigma" in fd.combined[0]['method']
    assert 'weights' not in fp.combined[0]['method']


def test_a_spectrum_whose_sigma_is_all_zero_or_less_has_a_number_and_a_finite_error():
    """Data weights take each channel's sigma from the spectrum; where none is a positive number (all 0, or negative)
    they take the scatter of neighbouring channels, and where a spectrum has no counts at all, one count per channel:
    every point then has a number and a finite, positive error, never a crash or a refusal."""
    sp, tot = drawn()
    sp = [list(rs) for rs in sp]
    sp[0][1] = np.column_stack([X, sp[0][1][:, 1], np.zeros(len(X))])            # sigma all 0
    sp[1][2] = np.column_stack([X, sp[1][2][:, 1], -np.ones(len(X))])            # sigma all negative
    sp[2][3] = np.column_stack([X, np.zeros(len(X)), np.zeros(len(X))])           # no counts, sigma 0
    f = E.fit_elements(sp, tot, E.ElementsOptions(line_options=FO, weights='data'))
    for rs in f.each:
        for r in rs:
            p = r.peaks[0]
            assert np.isfinite(p.area) and np.isfinite(p.area_err) and p.area_err > 0, (p.area, p.area_err)
    assert all(np.isfinite(c['area']) and np.isfinite(c['area_err']) and c['area_err'] > 0 for c in f.combined)
    k = 1.0
    assert np.array_equal(E._data_sigma(np.zeros(5), np.zeros(5), k), np.ones(5))          # one count per channel
    some = E._data_sigma(np.array([4.0, 0.0, 9.0, 1.0]), np.array([2.0, 0.0, 3.0, -1.0]), k)
    assert np.array_equal(some, np.array([2.0, 2.5, 3.0, 2.5]))                            # Fit lines' rule: the median
    noisy = E._data_sigma(np.array([10.0, 14.0, 9.0, 13.0, 11.0, 8.0]), np.zeros(6), k)
    assert np.all(noisy > 0) and np.all(np.isfinite(noisy)) and np.ptp(noisy) == 0


def test_one_point_alone_with_data_weights_and_a_change_of_weights_refused():
    """With data weights the series' own options give one point's numbers to the bit; other weights change what the
    series fixes (the series fit that starts each point), so ``fit_point`` refuses them and names them."""
    data = drawn()
    base = E.ElementsOptions(line_options=FO, weights='data')
    f = E.fit_elements(data[0], data[1], base)
    k = 2
    one = E.fit_point(data[1][k], [rs[k] for rs in data[0]], E.held_from(f), k)
    assert one.combined == f.combined[k]
    assert [r.peaks[0].area_err for r in one.each] == [rs[k].peaks[0].area_err for rs in f.each]
    with pytest.raises(ValueError, match='weights'):
        E.fit_point(data[1][k], [rs[k] for rs in data[0]], E.held_from(f), k, replace(base, weights='poisson'))
    assert 'weights' not in E.point_options(base)


COMBOS = {
    'pseudo-voigt core': dict(core='pseudo-voigt'),
    'width detector': dict(width='detector'),
    'width sum': dict(width='sum'),
    'tail and step, step free': dict(shape='tail', shape_free=('step',)),
    'background held': dict(background='held'),
    'background scale, curved': dict(background='scale', terms=('constant', 'slope', 'curvature')),
    'escape fitted': dict(strip_escapes='fit'),
    'escape auto': dict(strip_escapes='auto'),
    'no pull': dict(prior_kev=None),
}


@pytest.fixture(scope='module')
def escape_scan():
    return TE.series(seed=3)


@pytest.mark.parametrize('name', list(COMBOS))
def test_data_weights_combine_with_every_option(escape_scan, name):
    """Data weights with each option of steps 1 to 5 in turn (the escape scan: a line one detector width above the
    scatter's Si escape): every point of the sum and each element has a number and a finite error above 0; the
    combined reads within 3 errors of the same options with Poisson weights and, where the options model the scan as
    it was drawn (the escape fitted: it was drawn at 1.3 x Reed's fraction), within 3 errors of the truth; the method
    says the weights. (A model the scan was not drawn with reads it off under either weights alike: a pseudo-Voigt
    core or a tail and step 6 to 10 % high, a curved scaled background low, the escape stripped at Reed's fraction 2
    to 4 % low at the weak points.)"""
    kw = dict(COMBOS[name])
    mode = kw.pop('strip_escapes', True)
    fd = TE.fit(escape_scan, mode, weights='data', **kw)
    fp = TE.fit(escape_scan, mode, **kw)
    for rs in [fd.total] + fd.each:
        for r in rs:
            assert np.isfinite(r.peaks[0].area) and np.isfinite(r.peaks[0].area_err) and r.peaks[0].area_err > 0
    ca = np.array([c['area'] for c in fd.combined])
    ce = np.array([c['area_err'] for c in fd.combined])
    pa = np.array([c['area'] for c in fp.combined])
    assert np.all(np.abs(ca - pa) < 3 * ce), (ca - pa) / ce
    if mode != True:                                     # noqa: E712 (True is the strip, a mode of its own)
        assert np.all(np.abs(ca - escape_scan[2]) < 3 * ce), (ca - escape_scan[2]) / ce
    assert "weights: least squares on the spectrum's own sigma" in fd.combined[0]['method']


def test_data_weights_with_the_scatter_held_the_tail_the_familys_kbeta_and_the_escape_fitted():
    """All of steps 1 to 5 at once (tests/test_escape_fit.py's Fe K scan: the scatter held, the tail, the family's
    Kbeta inside the window at a free ratio, the escape fitted) with data weights: on the sum and each element every
    point has its two peaks, the held scatter and the escape's term, a number and a finite error; the combined reads
    within 1.5 % and 4 errors of the truth."""
    sp, tot, truth, shapes, edge, line = TE.fe_scan()
    fo = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                          x_range=(line - 0.45, line + 0.85), centres=(line,))
    eo = E.ElementsOptions(line_options=fo, scatter='model', beam_kev=[TE.FE_BEAM] * len(tot), edge_kev=edge,
                           scatter_shapes=shapes, shape='tail', family='Fe K', family_lines='window',
                           family_ratios='free', strip_escapes='fit', weights='data')
    f = E.fit_elements(sp, tot, eo)
    ca = np.array([c['area'] for c in f.combined])
    ce = np.array([c['area_err'] for c in f.combined])
    assert np.all(np.isfinite(ce)) and np.all(ce > 0)
    assert np.all(np.abs(ca / truth - 1) < 0.015) and np.all(np.abs((ca - truth) / ce) < 4), (ca / truth - 1)
    for rs in [f.total] + f.each:
        for r in rs:
            assert len(r.peaks) == 2 and len(r.held) and r.escape and np.isfinite(r.peaks[0].area_err)


def test_the_weights_row_and_the_mca_window_pass_the_weights_through():
    """The Weights row acts on both fits now (its "sum fit only" label goes) and reaches the per-element fit through
    ``to_options`` and the MCA window's ``preset_options``; a script's Fit lines keyword ``poisson=False`` reaches it
    too. The default is today's: Poisson."""
    from lss_core import mcaelements_fit as F
    from views.fitsetupcontrols import short_tip
    rows = {o.path: o for o in P.OPTIONS}
    assert rows['statistics.weights'].acts_on == 'both' and short_tip(rows['statistics.weights']) == 'Weights.'
    assert P.to_options(P.built_in('gauss'), FO).elements.weights == 'poisson'
    p = P.built_in('gauss')
    p['statistics']['weights'] = 'data'
    assert P.to_options(p, FO).elements.weights == 'data'
    assert F.preset_options(p, FO, None, 'strip')[0].weights == 'data'
    inputs = dict(mode='strip', esc=1.0, dt=None, shifts=None, rates=None)
    assert F._options_of(FO, dict(poisson=False), {}, inputs, None)[0].weights == 'data'
    assert F._options_of(FO, {}, {}, inputs, None)[0].weights == 'poisson'
    assert F._options_of(FO, dict(poisson=False), dict(preset=P.built_in('gauss')), inputs, None)[0].weights == 'data'


def test_the_options_are_checked():
    with pytest.raises(ValueError, match='weights'):
        E.ElementsOptions(weights='cash').check()
    assert E.ElementsOptions().weights == 'poisson'


# --- Scale errors by sqrt(chi2/dof), removed ---

def test_scale_errors_is_gone_and_old_recipes_scripts_and_presets_still_load():
    """No row, no fit option and no per-element option scales the errors by sqrt(chi2/dof). An old recipe's text or a
    script that passes ``FitOptions(scale_errors=...)`` still runs: False silently, True with a warning, the value
    ignored, and the options' text no longer holds it. A stored preset that sets the row on loads, with a word; one
    that sets it off loads without one."""
    assert 'statistics.scale_errors' not in {o.path for o in P.OPTIONS}
    assert 'scale_errors' not in P.validate(P.built_in('gauss'))[0]['statistics']
    assert not hasattr(E.ElementsOptions(), 'scale_errors')
    assert 'scale_errors' not in {f.name for f in __import__('dataclasses').fields(peaks.FitOptions)}
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        old = peaks.FitOptions(n_peaks=1, fwhm=0.0, scale_errors=False)
    assert old == peaks.FitOptions(n_peaks=1) and 'scale_errors' not in repr(old)
    with pytest.warns(UserWarning, match='removed on 2026-12-18'):
        on = peaks.FitOptions(n_peaks=1, scale_errors=True)
    assert on == peaks.FitOptions(n_peaks=1)
    assert eval(repr(on), {'FitOptions': peaks.FitOptions}) == on
    p = P.built_in('gauss')
    p['statistics']['scale_errors'] = True
    q, words = P.validate(p)
    assert any('Scale errors by sqrt(chi2/dof): removed' in w for w in words) and 'scale_errors' not in q['statistics']
    p['statistics']['scale_errors'] = False
    assert not any('Scale errors' in w for w in P.validate(p)[1])


def test_no_fit_lines_error_is_scaled_by_its_misfit_any_more():
    """Fit lines' per-spectrum errors are each fit's own: the same with an old recipe's ``scale_errors=True`` as
    without it, on a series whose counts scatter twice their Poisson sd (chi2/dof about 4), to the bit."""
    rng = np.random.default_rng(5)
    tot = []
    for k in range(4):
        mu = 40.0 + 600.0 * (1 + 0.15 * k) * np.exp(-G * ((X - LINE) / FWHM) ** 2)
        c = np.maximum(np.round(mu + 2.0 * (rng.poisson(mu) - mu)), 0.0)
        tot.append(np.column_stack([X, c, np.sqrt(np.maximum(c, 1.0))]))
    with pytest.warns(UserWarning):
        old = peaks.FitOptions(n_peaks=1, centres=(LINE,), x_range=BOX, scale_errors=True)
    r0 = fluorescence.fit_line_series(tot, FO, strip_escapes=False)
    r1 = fluorescence.fit_line_series(tot, old, strip_escapes=False)
    assert min(r.chi2_dof for r in r0['each']) > 2.0
    for a, b in zip(r0['each'], r1['each']):
        assert (b.peaks[0].area_err, b.peaks[0].centre_err) == (a.peaks[0].area_err, a.peaks[0].centre_err)
