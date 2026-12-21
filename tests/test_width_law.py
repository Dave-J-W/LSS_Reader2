"""The held width as a law in the count rate, anchored at the series' own width (LSS_Reader2 #739, width law C: the
owner's answer to mockup m08a, 2026-12-20, "C law looks best"; cards s111 and s115 on the owner's real scans).

Where a fit holds the line's width (Width 'detector', the fallback, the family's groups, the line test's expected
width), it holds FWHM(E, r)^2 = n^2 + c E + b r at each point's and each element's own output rate r, with the level
n taken from the series fit's own width where the series has a credible line. Known truth: seven elements drawn with
a set rate law (n0 = 85 eV, b = 0.020 keV^2 per Mcps, rates rising from 0.05 to 0.6 Mcps an element)."""
import math
from dataclasses import replace

import numpy as np
import pytest

from lss_core.fitcore import elements as E
from lss_core.fitcore import fluorescence as F
from test_fit_elements_presets import CENTRE, DX, MONITOR, OPT, SHARES, X

N0, B = 0.085, 0.020
N_PT = 8
RATES = np.outer(SHARES / SHARES.mean(), np.linspace(0.05, 0.6, N_PT))        # Mcps, (elements, points)
SIG = 1 / math.sqrt(8 * math.log(2))


def drawn_width(rate_mcps, n0=N0):
    return math.sqrt(n0 ** 2 + F.SI_C_KEV * CENTRE + B * rate_mcps)


def gauss(x, c, w):
    s = w * SIG
    return np.exp(-0.5 * ((x - c) / s) ** 2) / (s * math.sqrt(2 * math.pi))


def drawn(seed=3, area=90000.0, bg=(40.0, -10.0), n0=N0):
    """N_PT points of seven elements, each element's Gaussian line at the drawn law's width (level ``n0``) at its own
    rate. Returns (spectra, total, the true areas per point, the drawn widths (elements, points))."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    widths = np.vectorize(lambda r: drawn_width(r, n0))(RATES)
    for k in range(N_PT):
        a = area * (0.5 + k / N_PT)
        ys, vs, tr = 0.0, 0.0, 0.0
        for e, sh in enumerate(SHARES):
            mu = sh * a * DX * gauss(X, CENTRE, widths[e, k]) + sh * (bg[0] + bg[1] * u)
            c = rng.poisson(mu).astype(float)
            y, s = c / MONITOR, np.sqrt(np.maximum(c, 1.0)) / MONITOR
            spectra[e].append(np.column_stack([X, y, s]))
            tr += sh * a * DX / MONITOR
            ys, vs = ys + y, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
        truth.append(tr)
    return spectra, total, np.array(truth), widths


@pytest.fixture(scope='module')
def series():
    return drawn()


def fit(d, **kw):
    sp, tot = d[0], d[1]
    opt = E.ElementsOptions(line_options=OPT, strip_escapes=False, **kw)
    return E.fit_elements(sp, tot, opt)


def held(r):
    """(the sum's FWHM at each point, (elements, points) of each element's)."""
    return (np.array([q.peaks[0].fwhm for q in r.total]),
            np.array([[q.peaks[0].fwhm for q in r.each[e]] for e in range(len(r.each))]))


# ---- the law

def test_the_rate_term_is_added_in_quadrature_and_absent_by_default():
    for e in (1.5, 5.0, 9.0):
        assert F.detector_fwhm(e) == F.detector_fwhm(e, 0.12)                       # unchanged without a rate
        assert F.detector_fwhm(e, 0.1, rate_mcps=0.0) == F.detector_fwhm(e, 0.1)
        want = math.sqrt(0.1 ** 2 + F.SI_C_KEV * e + F.RATE_SLOPE * 0.4)
        assert F.detector_fwhm(e, 0.1, rate_mcps=0.4) == pytest.approx(want, rel=1e-12)
    assert F.RATE_SLOPE == pytest.approx(0.020) and F.NOISE_KEV_MULTI == pytest.approx(0.090)


def test_the_level_from_a_width_gives_that_width_back_at_its_rate():
    for w, e, r in ((0.16, 5.0, 0.3), (0.13, 2.0, 0.0), (0.2, 8.0, 0.6)):
        n = F.law_level(w, e, r)
        assert F.detector_fwhm(e, n, rate_mcps=r) == pytest.approx(w, rel=1e-9)
    assert F.law_level(0.05, 9.0, 2.0) == pytest.approx(F.LAW_LEVEL_FLOOR)        # never imaginary: floored


def test_the_anchored_law_gives_the_width_back_at_its_rate_and_is_the_level_form_above_its_floor():
    """FWHM^2 = W^2 + b (r - r_W): W at its own rate; where law_level's level is above its floor, the level form at
    every rate; where W lies under the law's Fano term alone (0.094 keV at 5 keV, as the seven-element synthetic
    file's line), W at its rate all the same, which the level form (floored) is not."""
    for w, e, r_w in ((0.16, 5.0, 0.3), (0.14, 5.25, 0.2), (0.2, 8.0, 0.6), (0.094, 5.0, 0.008)):
        assert F.anchored_fwhm(w, r_w, r_w, e) == pytest.approx(w, rel=1e-12)
        n = F.law_level(w, e, r_w)
        for r in (0.0, 0.1, 1.5):
            if n > F.LAW_LEVEL_FLOOR:
                assert F.anchored_fwhm(w, r_w, r, e) == pytest.approx(F.detector_fwhm(e, n, rate_mcps=r), rel=1e-9)
    assert F.detector_fwhm(5.0, F.law_level(0.094, 5.0, 0.008), rate_mcps=0.008) > 0.11      # floored: not W


def test_the_anchored_law_never_holds_a_width_under_its_floor_over_a_wide_rate_range():
    """main man's case (2026-12-21): a series whose rate climbs to about 0.9 Mcps an element (a Sum near 6 Mcps), its
    width W anchored at the top: at its low end b (r_W - r) exceeds W^2 for a narrow line. Every held width is finite
    and at least the floor, the detector's narrowest width at the line (its Fano term at LAW_LEVEL_FLOOR's level, no
    rate) or W itself where W is narrower still."""
    rates = np.linspace(0.0, 0.9, 19)
    for w, e in ((0.094, 5.0), (0.12, 5.25), (0.14, 5.25), (0.16, 3.0)):
        floor = F.anchored_floor(w, e)
        assert floor == pytest.approx(min(w, math.sqrt(F.LAW_LEVEL_FLOOR ** 2 + F.SI_C_KEV * e)), rel=1e-12)
        got = np.array([F.anchored_fwhm(w, 0.9, r, e) for r in rates])
        assert np.all(np.isfinite(got)) and np.all(got >= floor * (1 - 1e-12)), (w, got)
        assert got[-1] == pytest.approx(w, rel=1e-12) and np.all(np.diff(got) >= 0)
        assert got[0] == pytest.approx(floor, rel=1e-12)                       # b r_W = 0.018 keV^2 > W^2 - floor^2


def test_the_law_s_held_widths_say_how_many_points_sit_at_its_floor():
    """``_law_widths`` on a series at rates 0.01 to 1.5 Mcps an element with a credible but narrow width (0.12 keV):
    the low-rate points sit at the floor, never under it; the record and the words count them. On the drawn series
    (n0 85 eV, as card s111's real lines) none does."""
    sp, tot = drawn()[:2]
    wide = np.outer(SHARES / SHARES.mean(), np.linspace(0.01, 1.5, N_PT)) * 1e6
    opt = E.ElementsOptions(line_options=OPT, width='detector')
    lr = E.law_rates(wide, sp, tot, OPT.x_range)[0]
    w = 0.12
    hw, words, rec = E._law_widths(opt, OPT, (CENTRE, w), True, (w, [w] * len(sp)), lr, '', tot, len(sp))
    floor = F.anchored_floor(w, CENTRE)
    every = np.array([hw['total']] + hw['elements'], float)
    assert np.all(np.isfinite(every)) and every.min() >= floor * (1 - 1e-12)
    assert rec['floored'] > 0 and rec['floored'] == int(np.sum(np.isclose(every, floor, rtol=1e-12, atol=0)))
    assert any("held width(s) at the law's floor" in t for t in words), words
    r = fit(series_drawn := drawn(), width='detector', rates=RATES * 1e6)
    assert r.series['held_width_law']['floored'] == 0 and len(series_drawn[1]) == N_PT


# ---- Width 'detector': the law at each point's and element's rate, from the series' own width

def test_the_detector_width_follows_the_drawn_rate_law_at_every_point_and_element(series):
    r = fit(series, width='detector', rates=RATES * 1e6)
    _w_sum, w_el = held(r)
    dev = 1e3 * (w_el - series[3])
    assert np.max(np.abs(dev)) < 3.0, np.round(dev, 1)                             # eV
    assert np.all(np.diff(w_el, axis=1) > 0)                                       # rising with the rate
    assert 'the width held by the law in the rate' in r.notes, r.notes
    assert "rates: used for the held width's law" in r.notes and 'not used by this method' not in r.notes, r.notes


def test_the_law_reads_the_areas_closer_than_one_held_width(series):
    truth = series[2]
    law = fit(series, width='detector', rates=RATES * 1e6)
    one = fit(series, width='fixed', fixed_fwhm_kev=F.detector_fwhm(CENTRE, 0.12))  # today's held width
    rel_law = np.array([c['area'] for c in law.combined]) / truth - 1
    rel_one = np.array([c['area'] for c in one.combined]) / truth - 1
    assert np.max(np.abs(rel_law)) < 0.01 and abs(np.mean(rel_law)) < 0.003, rel_law
    gap = rel_one - rel_law                        # the same spectra: their noise cancels, the widths' bias stays
    assert gap[0] > 0.005 and gap[-1] < -0.005, gap  # one width: too wide at the low rates, too narrow at the high
    assert np.all(np.diff(gap) < 0.002), gap       # and falling with the rate


def test_with_no_rates_the_detector_width_is_the_series_own_at_every_point(series):
    r = fit(series, width='detector')
    w_sum, w_el = held(r)
    assert np.ptp(w_el, axis=1).max() < 1e-12 and np.ptp(w_sum) < 1e-12           # one width each: no rate
    s_sum, s_el = held(fit(series, width='sum'))                                   # each at its own series sum's
    assert np.array_equal(w_el, s_el) and np.array_equal(w_sum, s_sum)             # C0 is the width 'sum', to the bit
    assert 'no rates given: every point holds' in r.notes, r.notes


# ---- the level where a part's series sum has no credible width: the noise

def _level_of(n_el, found=False, widths=None, rated=False, **kw):
    """``_law_widths``' sum's width at the first point, its words and record, the series' sum with no line
    (``found`` False); with the drawn rates (``rated``) or none."""
    sp, tot = drawn()[:2]
    opt = E.ElementsOptions(line_options=OPT, width='detector', **kw)
    lr = E.law_rates(RATES * 1e6, sp, tot, OPT.x_range)[0] if rated else None
    hw, words, rec = E._law_widths(opt, OPT, (CENTRE, 0.16), found, widths, lr, '' if rated else 'no rates given',
                                   tot, n_el)
    return hw['total'][0], words, rec


def test_with_no_credible_width_the_level_is_the_noise_by_default_90_ev_on_several_elements_with_rates():
    _, words, rec = _level_of(7, rated=True)
    assert rec['level_kev'] == 0.090 and rec['source'] == 'default'
    assert any('0.090 keV on a detector of 7 elements' in x for x in words), words
    w, words, rec = _level_of(7)                         # no rates: 0.090 keV is the law's level at no rate, so 0.12
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.12), rel=1e-12) and rec['source'] == 'default'
    assert any('no rates, so not' in x for x in words), words
    w, words, _ = _level_of(1)
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.12), rel=1e-12)            # one element: 0.12 keV kept
    assert any('0.12 keV on one element' in x for x in words), words
    w, _, rec = _level_of(7, noise_kev=0.10)                                        # a noise given: that level
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.10), rel=1e-12) and rec['source'] == 'set'
    _, _, rec = _level_of(7, found=True, widths=(0.9, [0.9] * 7), rated=True)       # a width outside the band
    assert rec['level_kev'] == 0.090 and rec['source'] == 'default'
    w, _, rec = _level_of(7, found=True, widths=(0.17, [0.17] * 7))                 # a credible one: its own
    assert w == pytest.approx(0.17, rel=1e-12) and rec['source'] == 'series'


def test_a_measured_noise_is_moved_to_no_rate_at_the_series_rate(monkeypatch):
    monkeypatch.setattr(E, 'measure_run_noise', lambda *a, **k: dict(used=True, noise_kev=0.13, why=''))
    sp, tot = drawn()[:2]
    opt = E.ElementsOptions(line_options=OPT, width='detector', noise_from_run=True, beam_kev=10.0,
                            rates=RATES * 1e6)
    lr, _ = E.law_rates(opt.rates, sp, tot, OPT.x_range)
    hw, words, rec = E._law_widths(opt, OPT, (CENTRE, 0.16), False, None, lr, '', tot, len(sp))
    w_run = F.detector_fwhm(CENTRE, 0.13)                                           # the elastic's, at the run's rate
    at_series = F.detector_fwhm(CENTRE, rec['level_kev'], rate_mcps=lr['series'])
    assert rec['source'] == 'run' and at_series == pytest.approx(w_run, rel=1e-9)
    assert any("moved to no rate at the series' rate" in x for x in words), words


# ---- the fallback: the law at each point's and element's rate, its level from the noise

def test_the_level_where_no_series_width_is_used():
    assert F.held_level(0.12, 'default', 7, 0.3) == (F.NOISE_KEV_MULTI, 'the default level, 0.090 keV on a detector '
                                                                         'of 7 elements')
    assert F.held_level(0.12, 'default', 7, None) == (0.12, '')         # no rates: 0.090 keV is the level at no rate
    assert F.held_level(0.12, 'default', 1, 0.3) == (0.12, '')          # one element: 0.12 keV kept
    assert F.held_level(0.10, 'set', 7, 0.3) == (0.10, '') and F.held_level(0.10, 'given', 7, 0.3) == (0.10, '')
    lev, words = F.held_level(0.13, 'run', 7, 0.3)                      # measured at the series' rate: moved
    assert lev == pytest.approx(math.sqrt(0.13 ** 2 - F.RATE_SLOPE * 0.3), rel=1e-12) and 'moved to no rate' in words
    assert F.held_level(0.13, 'run', 7, None) == (0.13, '') and F.held_level(0.13, 'run', 7, 0.0) == (0.13, '')
    assert F.held_level(0.05, 'run', 7, 2.0)[0] == pytest.approx(F.LAW_LEVEL_FLOOR)


def test_a_series_fit_with_each_spectrum_at_the_sums_shape_is_the_fit_without_one_to_the_bit(series):
    from lss_core.fitcore import peaks
    tot = series[1]
    o, shape = F.fallback_shape(X, OPT, CENTRE, 0.12)
    y, s = [d[:, 1] for d in tot], [d[:, 2] for d in tot]
    ref_a, each_a = peaks.fit_series(X, y, s, o, reference=shape)
    ref_b, each_b = peaks.fit_series(X, y, s, o, reference=shape, references=[shape] * len(tot))
    assert repr(ref_a) == repr(ref_b) and repr(each_a) == repr(each_b)
    with pytest.raises(ValueError, match='one shape per spectrum'):
        peaks.fit_series(X, y, s, o, references=[shape] * len(tot))


@pytest.fixture(scope='module')
def weak():
    """A weak line (the line test refuses it: the fallback at the asked energy) drawn by the law at its default
    level on seven elements, 0.090 keV."""
    return drawn(area=3000.0, n0=F.NOISE_KEV_MULTI)


def test_the_fallback_holds_the_law_at_each_points_and_elements_rate(weak):
    r = fit(weak, line_test='on', rates=RATES * 1e6)
    law = r.line_test['law']
    assert r.line_test['fallback_kind'] == 'asked' and law['level_kev'] == F.NOISE_KEV_MULTI
    assert law['source'] == 'default' and r.series['held_width_law']['level_kev'] == F.NOISE_KEV_MULTI
    w_sum, w_el = held(r)
    assert np.allclose(w_el, weak[3], rtol=1e-12, atol=0)                         # the drawn widths, each element
    lr = E.law_rates(RATES * 1e6, weak[0], weak[1], OPT.x_range)[0]
    assert np.allclose(w_sum, [F.detector_fwhm(CENTRE, F.NOISE_KEV_MULTI, rate_mcps=v) for v in lr['total']],
                       rtol=1e-12, atol=0)                                         # the sum's at its weighted rate
    assert "its width by the law in the rate" in r.notes and 'over the spectra, each at its own rate' in r.notes
    assert "rates: used for the held width's law" in r.notes, r.notes


def test_fit_lines_alone_falls_back_at_the_law_with_the_sum_s_rates(weak):
    """Fit lines alone (the window's Sum under 'two-models', step 5: no elements, the Sum's rates): the fallback holds
    the law at each point's Sum rate, and its words name the sum's widths alone (before the fix they raised on the
    empty elements' list)."""
    lr = E.law_rates(RATES * 1e6, weak[0], weak[1], OPT.x_range)[0]
    both = F.fit_line_series(weak[1], OPT, strip_escapes=False, rates=list(lr['total'] * 1e6), n_elements=len(SHARES))
    assert both['fallback'] and both['held_width_law']['rates'] is True
    w = [q.peaks[both['j']].fwhm for q in both['each']]
    assert np.allclose(w, [F.detector_fwhm(CENTRE, F.NOISE_KEV_MULTI, rate_mcps=v) for v in lr['total']],
                       rtol=1e-12, atol=0)
    said = [n for n in both['notes'] if 'its width by the law in the rate' in n]
    assert said and "the sum's" in said[0] and "the elements'" not in said[0], both['notes']


def test_with_no_rates_the_fallback_holds_one_width_at_0_12_kev(weak):
    r = fit(weak, line_test='on')
    assert r.line_test['fallback_kind'] == 'asked' and 'law' not in r.line_test
    w_sum, w_el = held(r)
    assert np.all(w_el == F.detector_fwhm(CENTRE, 0.12)) and np.all(w_sum == F.detector_fwhm(CENTRE, 0.12))


def test_the_fallbacks_law_reads_the_areas_closer_than_its_one_width(weak):
    truth = weak[2]
    law = fit(weak, line_test='on', rates=RATES * 1e6)
    one = fit(weak, line_test='on')
    gap = (np.array([c['area'] for c in one.combined]) - np.array([c['area'] for c in law.combined])) / truth
    assert gap[0] > 0.03 and gap[-1] < -0.03, gap  # one width: too wide at the low rates, too narrow at the high
    assert np.all(np.diff(gap) < 0), gap           # falling with the rate


# ---- the line test: its expected width at the law; Width 'detector' anchored at the series' kept line

def test_the_line_tests_expected_width_is_the_law_at_the_series_rate():
    o, shape = F.fallback_shape(X, OPT, CENTRE, F.NOISE_KEV_MULTI)
    p = shape.peaks[0]
    wide = replace(shape, peaks=[replace(p, fwhm=2.6 * p.fwhm)])       # 2.6 x the law's width at no rate
    assert 'not the element' in F.credible_line(wide, 0, CENTRE, F.NOISE_KEV_MULTI)
    r = 1.0                                                             # at 1 Mcps the law's width is wider: credible
    assert 2.6 * p.fwhm / F.detector_fwhm(CENTRE, F.NOISE_KEV_MULTI, rate_mcps=r) <= F.WIDTH_RANGE[1]
    assert F.credible_line(wide, 0, CENTRE, F.NOISE_KEV_MULTI, rate_mcps=r) == ''
    assert F.credible_line(wide, 0, CENTRE, 0.12) == F.credible_line(wide, 0, CENTRE, 0.12, rate_mcps=0.0)


def test_under_the_line_test_the_detector_width_is_anchored_at_the_kept_line(series):
    r = fit(series, width='detector', line_test='on', centre='held', rates=RATES * 1e6)
    assert r.line_test['fallback_kind'] == '' and not r.line_test['refused']
    assert r.series['held_width_law']['source'] == 'series'                        # the sum's own width, credible
    _w_sum, w_el = held(r)
    dev = 1e3 * (w_el - series[3])
    assert np.max(np.abs(dev)) < 3.0, np.round(dev, 1)                             # eV
    plain = fit(series, width='detector', line_test='on', centre='held')            # no rates: C0, the width 'sum'
    same = fit(series, width='sum', line_test='on', centre='held')
    assert [held(plain)[0].tolist(), held(plain)[1].tolist()] == [held(same)[0].tolist(), held(same)[1].tolist()]
    assert [c['area'] for c in plain.combined] == [c['area'] for c in same.combined]


def test_one_spectrum_keeps_the_detector_model_at_its_rate(series):
    sp, tot = series[0], series[1]
    one = E.fit_elements([s[:1] for s in sp], tot[:1], E.ElementsOptions(line_options=OPT, strip_escapes=False,
                                                                         width='detector', rates=RATES[:, :1] * 1e6))
    rec = one.series['held_width_law']
    assert rec['source'] == 'default' and rec['level_kev'] == F.NOISE_KEV_MULTI    # #334: no anchor on one spectrum
    lr = E.law_rates(RATES[:, :1] * 1e6, [s[:1] for s in sp], tot[:1], OPT.x_range)[0]
    assert one.total[0].peaks[0].fwhm == F.detector_fwhm(CENTRE, F.NOISE_KEV_MULTI, rate_mcps=float(lr['total'][0]))


# ---- the family's groups: the width's ratio at each point's rate

def test_a_groups_width_ratio_is_the_law_at_the_points_rate():
    plan = dict(groups={'a': dict(inten=[1.0], kev=[8.05], name='Ka1'), 'b': dict(inten=[0.2], kev=[8.9], name='Kb1')},
                main='a', selected=['b'], top=[1.0])
    plain = E._companions_at(plan, 0, 'table', 0.12)
    assert plain['s'] == [F.detector_fwhm(8.9, 0.12) / F.detector_fwhm(8.05, 0.12)]
    assert E._companions_at(plan, 0, 'table', 0.12, rate_mcps=0.0) == plain        # no rate: as before
    at = E._companions_at(plan, 0, 'table', 0.090, rate_mcps=0.4)
    assert at['s'] == [F.detector_fwhm(8.9, 0.090, rate_mcps=0.4) / F.detector_fwhm(8.05, 0.090, rate_mcps=0.4)]


def test_the_family_s_groups_take_the_law_where_the_width_holds_it():
    import test_family_lines as FL
    sp, tot, _ = FL.series(FL.X_CU, FL.CU_LINES, seed=5)
    n_el, n_pt = len(sp), len(tot)
    rates = np.outer(np.linspace(0.9, 1.1, n_el), np.linspace(0.1, 0.6, n_pt)) * 1e6
    got = E.fit_elements(sp, tot, FL.cu_options(n_pt, family_lines='window', family='Cu K', width='detector',
                                                rates=rates))
    lr = E.law_rates(rates, sp, tot, FL.cu_options(n_pt).line_options.x_range)[0]
    comps = got.series['companions']
    plan_e = [(c['de'][0], c['s'][0]) for c in comps]
    e0 = FL.CU_A[0]
    for k, (de, s) in enumerate(plan_e):                  # the default level on three elements with rates, 0.090
        want = F.detector_fwhm(e0 + de, F.NOISE_KEV_MULTI, rate_mcps=float(lr['total'][k])) / \
            F.detector_fwhm(e0, F.NOISE_KEV_MULTI, rate_mcps=float(lr['total'][k]))
        assert s == pytest.approx(want, rel=1e-3), (k, s, want)
    assert np.all(np.diff([s for _, s in plan_e]) < 0)    # the rate's share shrinks the energy term's ratio
    none = E.fit_elements(sp, tot, FL.cu_options(n_pt, family_lines='window', family='Cu K', width='detector'))
    assert len({c['s'][0] for c in none.series['companions']}) == 1   # no rates: one ratio, the noise's
