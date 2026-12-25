"""The sum fit's background as any set of its terms (``peaks.FitOptions.terms``, #636: the owner asked
for every component of the model, every background component included, to be switchable in any combination). None,
the default, fits every power up to ``background``'s order exactly as before; a set that is a whole order goes the
same way, so it gives the same numbers bit for bit."""
import json
import math
import sys
import threading
import warnings

import numpy as np
import pytest
import scipy
import scipy.optimize

from lss_core.fitcore import elements, fluorescence as fluo, peaks

warnings.filterwarnings('ignore', category=RuntimeWarning)
LINE = 8.05
E = np.arange(7.6, 8.5, 0.005)
X0, XS = 0.5 * (E.min() + E.max()), 0.5 * (E.max() - E.min())
SD = fluo.detector_fwhm(LINE) / (2 * math.sqrt(2 * math.log(2)))


def _line(area):
    return area * np.exp(-0.5 * ((E - LINE) / SD) ** 2) / (SD * math.sqrt(2 * math.pi))


def _bg(coef):
    """A background of dense coefficients ``coef`` in u = (x - x0) / xs over the whole of ``E``."""
    return np.polyval(np.asarray(coef, float)[::-1], (E - X0) / XS)


def _opts(**kw):
    """One line at ``LINE``, its window the whole of ``E`` (so the fit's x0 and xs are ``X0`` and ``XS``)."""
    return peaks.FitOptions(n_peaks=1, centres=(LINE,), window=1.0, **kw)


def _same(a, b):
    assert [(p.centre, p.fwhm, p.height, p.area, p.area_err) for p in a.peaks] == \
        [(p.centre, p.fwhm, p.height, p.area, p.area_err) for p in b.peaks]
    assert np.array_equal(a.background, b.background) and a.chi2_dof == b.chi2_dof


def test_terms_none_is_the_default_and_a_whole_order_is_that_order_bit_for_bit():
    assert peaks.FitOptions().terms is None
    rng = np.random.default_rng(3)
    lam = _line(3e3) + _bg([150, -20, 30])
    y = rng.poisson(lam).astype(float)
    s = np.sqrt(np.maximum(y, 1))
    for name, terms in (('none', ()), ('constant', ('constant',)), ('linear', ('slope', 'constant')),
                        ('quadratic', ('constant', 'slope', 'curvature'))):
        _same(peaks.fit(E, y, s, _opts(background=name)), peaks.fit(E, y, s, _opts(background='cubic', terms=terms)))


def test_a_curvature_without_the_slope_is_fitted_as_asked():
    y = _line(5e3) + _bg([100, 0, 40])                     # noise-free: a constant and a curvature, no slope
    s = np.sqrt(y)
    res = peaks.fit(E, y, s, _opts(terms=('constant', 'curvature')))
    assert res.ok, res.message
    assert (res.x0, res.xs) == pytest.approx((X0, XS))
    assert len(res.background) == 3 and res.background[1] == 0.0             # the slope not fitted: held at 0
    assert res.background[[0, 2]] == pytest.approx([100, 40], rel=1e-6)
    assert res.peaks[0].area == pytest.approx(5e3, rel=1e-6)
    assert np.allclose(res.model(E), y, rtol=1e-8)


def test_a_slope_alone_and_a_cubic_alone_start_and_fit():
    for terms, coef in ((('slope',), [0, 30, 0, 0]), (('cubic',), [0, 0, 0, 25])):
        y = _line(5e3) + _bg(coef) + 1.0                   # 1 count a channel left to the fit's residual
        res = peaks.fit(E, y, None, _opts(terms=terms))
        assert res.ok, res.message
        assert len(res.background) == max(p for p, v in enumerate(coef) if v) + 1   # dense up to the highest term
        fitted = [p for p, v in enumerate(coef) if v]
        assert all(res.background[p] == 0.0 for p in range(len(res.background)) if p not in fitted)
        assert res.background[fitted[0]] == pytest.approx(coef[fitted[0]], rel=1e-6)    # measured: 5e-10
        assert res.peaks[0].area == pytest.approx(5e3, rel=1e-3)        # measured: 8e-5 (the unfitted count)


def test_fit_series_and_each_spectrum_hold_the_absent_terms_at_zero():
    rng = np.random.default_rng(5)
    lam = _line(4e3) + _bg([80, 0, 25])
    ys = [rng.poisson(lam).astype(float) for _ in range(4)]
    ss = [np.sqrt(np.maximum(y, 1)) for y in ys]
    ref, out = peaks.fit_series(E, ys, ss, _opts(terms=('constant', 'curvature')))
    assert ref.ok and len(out) == 4
    for f in [ref] + out:
        assert len(f.background) == 3 and f.background[1] == 0.0
    # over 200 seeds the mean area's error has an sd of 5.6e-4 (worst 1.6e-3): about 9 sd
    assert np.mean([f.peaks[0].area for f in out]) == pytest.approx(4e3, rel=0.005)


def _line_series(fwhm_scale, area, seed):
    """Five Poisson spectra of a line ``fwhm_scale`` times the detector's width over a constant and a curvature, and
    Fit lines' options with those two terms in a box of 3 detector widths a side."""
    fw = fluo.detector_fwhm(LINE)
    sd = fwhm_scale * SD
    lam = area * np.exp(-0.5 * ((E - LINE) / sd) ** 2) / (sd * math.sqrt(2 * math.pi)) + _bg([150, 0, 40])
    rng = np.random.default_rng(seed)
    data = [np.column_stack([E, y, np.sqrt(np.maximum(y, 1))])
            for y in (rng.poisson(lam).astype(float) for _ in range(5))]
    o = peaks.FitOptions(background='quadratic', terms=('constant', 'curvature'), n_peaks=1, centres=(LINE,),
                         x_range=(LINE - 3 * fw, LINE + 3 * fw))
    return data, o


def test_fit_line_series_carries_the_terms_into_the_fallback():
    data, o = _line_series(1.0, 200.0, 7)           # a weak line at the detector's width: read there (the fallback)
    r = fluo.fit_line_series(data, o, strip_escapes=False)
    assert r['fallback'] and r['each'] and all(f.background[1] == 0.0 for f in r['each'])
    # over 20 seeds the mean area's error has an sd of 3.4e-3 (worst 5.9e-3)
    assert np.mean([f.peaks[r['j']].area for f in r['each']]) == pytest.approx(200.0, rel=0.03)


def test_fit_line_series_carries_the_terms_into_the_sums_own_shape():
    data, o = _line_series(1.4, 2e3, 7)             # wider than the detector's: the sum's own shape (Δχ² ~1e5)
    r = fluo.fit_line_series(data, o, strip_escapes=False)
    assert not r['fallback'] and r['each'] and all(f.background[1] == 0.0 for f in r['each'])
    # over 20 seeds the mean area's error has an sd of 1.1e-3 (worst 2.4e-3)
    assert np.mean([f.peaks[r['j']].area for f in r['each']]) == pytest.approx(2e3, rel=0.01)


def test_bad_terms_are_refused_by_check():
    for bad in ('constant', ('constant', 'constant'), ('quartic',), (2,)):
        with pytest.raises(ValueError):
            peaks.FitOptions(terms=bad).check()
    peaks.FitOptions(terms=()).check()
    peaks.FitOptions(terms=['slope', 'cubic']).check()


def test_terms_round_trip_through_a_stored_dict():
    o = peaks.FitOptions(background='quadratic', terms=('constant', 'curvature'))
    d = json.loads(json.dumps(peaks.options_to_dict(o)))
    assert d['terms'] == ['constant', 'curvature']
    back = peaks.options_from_dict(d)
    assert back.terms == ('constant', 'curvature') and back.background == 'quadratic'
    assert peaks.options_from_dict(peaks.options_to_dict(peaks.FitOptions())).terms is None


def test_a_stored_dict_without_terms_or_with_bad_ones_keeps_the_rest():
    assert peaks.options_from_dict({'background': 'cubic'}).terms is None             # saved before terms
    for bad in (['quartic'], 'constant', ['slope', 'slope'], 3):
        o = peaks.options_from_dict({'background': 'cubic', 'terms': bad, 'max_peaks': 2})
        assert o.terms is None and o.background == 'cubic' and o.max_peaks == 2


def test_the_elements_and_the_sum_share_one_table_of_terms():
    assert elements.TERMS is peaks.TERMS


def _this_thread(real, stand_in):
    """curve_fit's stand-in for the calls made on this thread, the real curve_fit for any other: an earlier test's
    worker thread still fitting is neither counted nor changed (#851's flake, quick 3/4: 5 calls counted for 3)."""
    owner = threading.get_ident()
    return lambda *a, **k: (stand_in if threading.get_ident() == owner else real)(*a, **k)


# The tests below come from the mutation review of the terms' commit (35 mutants, 14 survived the tests above);
# each kills one or more survivors.

def _spy(monkeypatch):
    """Every curve_fit call's (f, x, y, p0, sigma), in order (``_fit_group`` imports curve_fit at each call)."""
    calls, real = [], scipy.optimize.curve_fit

    def spy(f, x, y, p0=None, sigma=None, **kw):
        calls.append((f, np.asarray(x, float), np.asarray(y, float), np.array(p0, float),
                      None if sigma is None else np.asarray(sigma, float)))
        return real(f, x, y, p0=p0, sigma=sigma, **kw)
    monkeypatch.setattr(scipy.optimize, 'curve_fit', _this_thread(real, spy))
    return calls


def test_fit_series_each_spectrum_recovers_a_curvature_without_the_slope():
    """Each spectrum's columns are the terms' own powers (the absent slope reads 0 whatever was fitted)."""
    y = _line(4e3) + _bg([80, 0, 25])                         # noise-free: a constant and a curvature
    ks = (0.5, 1.0, 1.5)
    ys = [k * y for k in ks]
    ref, out = peaks.fit_series(E, ys, [np.sqrt(v) for v in ys], _opts(terms=('constant', 'curvature')))
    assert ref.ok and len(out) == 3
    for f, k in zip(out, ks):
        assert f.background[1] == 0.0
        assert f.background[[0, 2]] == pytest.approx([80 * k, 25 * k], rel=1e-6)
        assert f.peaks[0].area == pytest.approx(4e3 * k, rel=1e-6)


def test_line_delta_chi2_refits_with_the_terms_only():
    """Fit lines' χ² test refits the sum with the terms asked: a slope they leave out would otherwise explain it."""
    y = _line(4e3) + _bg([80, 30, 25])                        # a slope the terms leave out
    fdata = [np.column_stack([E, v, np.sqrt(v)]) for v in (y, y)]
    o = _opts(background='quadratic', terms=('constant', 'curvature'))
    ref, _ = peaks.fit_series(E, [d[:, 1] for d in fdata], [d[:, 2] for d in fdata], o)
    p = ref.peaks[0]
    d = fluo.line_delta_chi2(E, fdata, None, 0, ref, 0, at=(p.centre, p.fwhm))
    assert abs(d) < 1.0        # the same model refitted gains nothing; with the slope's column it gains ~1e3


def test_the_fallbacks_channel_count_counts_the_terms():
    """A box big enough for the terms asked is not refused as too small for the whole order."""
    y = _line(4e3) + 50.0
    fdata = [np.column_stack([E, y, np.sqrt(y)])]
    box = (LINE - 0.0125, LINE + 0.0075)                      # 4 channels: enough for a height and a constant
    assert int(np.sum((E >= box[0]) & (E <= box[1]))) == 4
    o = peaks.FitOptions(background='cubic', terms=('constant',), n_peaks=1, centres=(LINE,), x_range=box)
    got = fluo._fallback_fits(E, fdata, None, o, LINE, fluo.NOISE_KEV_DEFAULT, True, 'test')
    assert not isinstance(got, str), got


def test_no_background_term_round_trips_as_none_of_them():
    o = peaks.FitOptions(background='cubic', terms=())
    back = peaks.options_from_dict(json.loads(json.dumps(peaks.options_to_dict(o))))
    assert back.terms == () and peaks.background_powers(back) == ()


def test_a_bad_stored_set_takes_the_defaults_terms():
    base = peaks.FitOptions(background='quadratic', terms=('constant', 'curvature'))
    for bad in (['quartic'], ['slope', 'slope'], 'constant', 3):
        assert peaks.options_from_dict({'terms': bad}, default=base).terms == ('constant', 'curvature')


def test_options_to_dict_stores_the_terms_as_a_list():
    d = peaks.options_to_dict(peaks.FitOptions(terms=('slope', 'cubic')))
    assert type(d['terms']) is list and d['terms'] == ['slope', 'cubic']


def test_an_empty_string_is_not_a_set_of_terms():
    with pytest.raises(ValueError):
        peaks.FitOptions(terms='').check()
    assert peaks.options_from_dict({'terms': ''}).terms is None


def test_an_iterator_or_a_dict_is_not_a_set_of_terms():
    """The code review: reading an iterator to check it used it up, and the fit then had no background, silently."""
    for bad in ((t for t in ('constant', 'slope')), iter(['constant']), {'constant': 1}, {}, {'constant'}):
        with pytest.raises(ValueError):
            peaks.FitOptions(terms=bad).check()
    base = peaks.FitOptions(background='quadratic', terms=('constant', 'curvature'))
    for bad in ({}, {'constant': 1}):
        assert peaks.options_from_dict({'terms': bad}, default=base).terms == ('constant', 'curvature')
    from lss_core.fitcore.elements import ElementsOptions
    for kw in ({'terms': (t for t in ('constant',))}, {'terms': {'constant': 1}},
               {'shape': 'tail', 'shape_free': (n for n in ('tail',))},
               {'scatter_parts': (q for q in elements.SCATTER_PARTS)}):
        with pytest.raises(ValueError):
            ElementsOptions(**kw).check()
    ElementsOptions(terms=['constant'], shape='tail', shape_free=['tail'], scatter_parts=['elastic']).check()


def test_background_name_says_what_is_fitted():
    assert peaks.background_name(peaks.FitOptions(background='quadratic')) == 'quadratic'
    assert peaks.background_name(peaks.FitOptions(background='cubic', terms=('cubic', 'slope'))) == 'slope + cubic'
    assert peaks.background_name(peaks.FitOptions(background='cubic', terms=())) == 'none'


def test_the_grids_starts_are_linear_optima_over_the_terms(monkeypatch):
    """White-box: at every grid start whose height is above its floor, the background is the weighted linear optimum
    over the terms' own columns (``start_at``), so its normal equations hold."""
    calls = _spy(monkeypatch)
    y = _line(4e3) + _bg([80, 30, 25])
    peaks.fit(E, y, np.sqrt(y), _opts(terms=('constant', 'curvature')), multistart=True)
    grid = [c for i, c in enumerate(calls) if c[4] is not None and i and calls[i - 1][4] is not None]
    assert len(grid) >= len(peaks.START_CENTRES) * len(peaks.START_WIDTHS) - 1
    checked = 0
    for f, x, yy, p0, sg in grid:
        if p0[0] <= 1.001e-6 * np.abs(yy).max():               # the height raised to its floor: not an optimum
            continue
        u = (x - 0.5 * (x.min() + x.max())) / (0.5 * (x.max() - x.min()))
        r = (yy - f(x, *p0)) / sg
        for col in (u ** 0, u ** 2):
            c = col / sg
            assert abs(c @ r) <= 1e-8 * np.linalg.norm(c) * np.linalg.norm(r) + 1e-9
        checked += 1
    assert checked >= 4


@pytest.mark.parametrize('terms', [('slope',), ('constant', 'curvature'), ('slope', 'cubic'), ('curvature',),
                                   ('constant', 'slope', 'cubic')])
def test_a_set_of_terms_starts_from_the_weighted_linear_fit_of_the_seeds_shape(monkeypatch, terms):
    """White-box (#762, a deliberate change): the first fit starts at the seed's centre and width with the height and
    every term the weighted linear least squares of that shape, as each grid start has them, the height floored at
    1e-6 of the largest count. Before #762 the constant and the slope came from the window's three edge channels a
    side, the other terms at 0, and the height was the count at the seed less that line: about 0 for a weak line under
    a curved background, which left the centre's first step to the rounding of the derivatives."""
    calls = _spy(monkeypatch)
    y = _line(5e3) + _bg([100, 30, 40])
    peaks.fit(E, y, np.sqrt(y), _opts(terms=terms))
    f, x, yy, p0, sg = calls[0]
    powers = sorted(peaks.TERMS[t] for t in terms)
    u = (x - 0.5 * (x.min() + x.max())) / (0.5 * (x.max() - x.min()))
    shape = np.exp(-0.5 * ((x - p0[1]) / (p0[2] / (2 * math.sqrt(2 * math.log(2))))) ** 2)
    a = np.column_stack([shape] + [u ** k for k in powers])
    w = np.sqrt(yy)
    coef = np.linalg.lstsq(a / w[:, None], yy / w, rcond=None)[0]
    assert p0[3:] == pytest.approx(coef[1:], rel=1e-9, abs=1e-9)
    assert p0[0] == pytest.approx(max(coef[0], 1e-6 * np.abs(yy).max()), rel=1e-9)


# The default path's numbers pinned to the parent's (xrf-fitbench 9248319, before FitOptions.terms), as float.hex,
# made on Windows with numpy 2.5.5, scipy 1.18.1 and one BLAS thread. The test above that compares the default path
# with a whole order runs both in the same code, so a change to both passes it. A one-ulp change moves these numbers
# by 6e-9 to 1.3e-7, so a tolerance would be brittle across BLAS kernels and still miss some: they are held to 1e-6
# everywhere (gross changes only), and to the bit here against PINNED_762. #762 (every start from the weighted linear
# fit of its shape, the exact Jacobian) moved them by at most 1.45e-7, measured: a deliberate change, its numbers
# made the same way. Remake PINNED_762 on a numpy or scipy upgrade, or with a change that moves the peak fits.
GOLDEN_HERE = sys.platform == 'win32' and np.__version__ == '2.5.5' and scipy.__version__ == '1.18.1'
PARENT_9248319 = {
    ('fit', 'linear'): (['0x1.765778a6ef9bep+11'], ['0x1.76275f0d7b653p+2'],
                        ['0x1.4f3a138c7f55cp+7', '-0x1.50554dd52f8d4p+4']),
    ('fit', 'quadratic'): (['0x1.774e82792d3dfp+11'], ['0x1.87ea5efbdc4cbp+2'],
                           ['0x1.2a4b3e05c2d76p+7', '-0x1.53d322973faaep+4', '0x1.dc7cd70ad0072p+4']),
    ('series', 'linear'): (['0x1.f2ab8a6f96d98p+11', '0x1.f1d46d7252c3bp+11', '0x1.f3396e04b1c6fp+11',
                            '0x1.f39bccc22a4b6p+11'],
                           ['0x1.21bb7b228531ep+2', '0x1.2187ec2ef0e5fp+2', '0x1.21f921ae76fb0p+2',
                            '0x1.21f0de85fae0fp+2'],
                           ['0x1.83f424028f822p+8', '0x1.2106424340744p+5']),
    ('series', 'quadratic'): (['0x1.f389059482d86p+11', '0x1.f28f57ca36811p+11', '0x1.f3e38dfa8e0fdp+11',
                               '0x1.f49190c2cde1dp+11'],
                              ['0x1.2d581cd8fa58ap+2', '0x1.2d38f9826f8bbp+2', '0x1.2dbfa6dce91dap+2',
                               '0x1.2d71e8ce68440p+2'],
                              ['0x1.48da52881b674p+8', '0x1.24c49e5acb7dcp+5', '0x1.7277ee4ceaff0p+6']),
}

PINNED_762 = {
    ('fit', 'linear'): (['0x1.765778a71f462p+11'], ['0x1.76276018a24a3p+2'],
                        ['0x1.4f3a1387f13d2p+7', '-0x1.50554dee9775cp+4']),
    ('fit', 'quadratic'): (['0x1.774e8276d17bap+11'], ['0x1.87ea5fbb9ff91p+2'],
                           ['0x1.2a4b3e5fb06fbp+7', '-0x1.53d32246cf63ep+4', '0x1.dc7cd283660b5p+4']),
    ('series', 'linear'): (['0x1.f2ab8a6fb9993p+11', '0x1.f1d46d72756d7p+11', '0x1.f3396e04d5347p+11',
                            '0x1.f39bccc24c2cfp+11'],
                           ['0x1.21bb7b228c8f2p+2', '0x1.2187ec2ef859cp+2', '0x1.21f921ae7e876p+2',
                            '0x1.21f0de86021aep+2'],
                           ['0x1.83f423f9a12a6p+8', '0x1.2106419c221a2p+5']),
    ('series', 'quadratic'): (['0x1.f3890594c5fa9p+11', '0x1.f28f57ca79c5dp+11', '0x1.f3e38dfad17ddp+11',
                               '0x1.f49190c310345p+11'],
                              ['0x1.2d581cd90f51ap+2', '0x1.2d38f98284ffbp+2', '0x1.2dbfa6dcfeb75p+2',
                               '0x1.2d71e8ce7d1b1p+2'],
                              ['0x1.48da523449435p+8', '0x1.24c49ea432aa5p+5', '0x1.7277f0875b062p+6']),
}


def test_the_default_path_keeps_the_parents_numbers():
    rng = np.random.default_rng(3)
    y = rng.poisson(_line(3e3) + _bg([150, -20, 30])).astype(float)
    s = np.sqrt(np.maximum(y, 1))
    rng = np.random.default_rng(5)
    lam = _line(4e3) + _bg([80, 10, 25])
    ys = [rng.poisson(lam).astype(float) for _ in range(4)]
    ss = [np.sqrt(np.maximum(v, 1)) for v in ys]
    for (kind, name), cols in PARENT_9248319.items():
        o = _opts(background=name)
        if kind == 'fit':
            r = peaks.fit(E, y, s, o)
            got = ([r.peaks[0].area], [r.peaks[0].area_err], r.background)
        else:
            ref, each = peaks.fit_series(E, ys, ss, o)
            got = ([f.peaks[0].area for f in each], [f.peaks[0].area_err for f in each], ref.background)
        for g, want, mine in zip(got, cols, PINNED_762[(kind, name)]):
            np.testing.assert_allclose(g, [float.fromhex(v) for v in want], rtol=1e-6)
            if GOLDEN_HERE:
                assert np.array_equal(np.asarray(g, float), [float.fromhex(v) for v in mine]), \
                    (kind, name, [float(v).hex() for v in g])


def test_options_text_leaves_terms_out_while_unset():
    """Recipes and scripts carry ``repr(FitOptions)`` (the reader's command text and saved recipes). With ``terms``
    None, the default, the text is the one written before the field came, so a recipe saved now runs on a reader that
    predates it and the reader's recorded window outputs keep their text; set, ``terms`` is written and remakes the
    options."""
    assert repr(peaks.FitOptions(background='quadratic', n_peaks=1)) == (
        "FitOptions(shape='gaussian', background='quadratic', n_peaks=1, max_peaks=3, min_prominence=5.0, window=0.0, "
        "x_range=None, centres=(), fix_centres=False, fwhm=0.0)")          # scale_errors removed, #739 step 6
    for terms in (('constant', 'slope'), ()):
        o = peaks.FitOptions(n_peaks=1, terms=terms)
        assert repr(o).endswith(', terms=%r)' % (terms,))
        assert eval(repr(o), {'FitOptions': peaks.FitOptions}) == o
    assert eval(repr(peaks.FitOptions()), {'FitOptions': peaks.FitOptions}) == peaks.FitOptions()
