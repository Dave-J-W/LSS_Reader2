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


def drawn_width(rate_mcps):
    return math.sqrt(N0 ** 2 + F.SI_C_KEV * CENTRE + B * rate_mcps)


def gauss(x, c, w):
    s = w * SIG
    return np.exp(-0.5 * ((x - c) / s) ** 2) / (s * math.sqrt(2 * math.pi))


def drawn(seed=3, area=90000.0, bg=(40.0, -10.0)):
    """N_PT points of seven elements, each element's Gaussian line at the drawn law's width at its own rate. Returns
    (spectra, total, the true areas per point, the drawn widths (elements, points))."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    spectra = [[] for _ in SHARES]
    total, truth = [], []
    widths = np.vectorize(drawn_width)(RATES)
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
    assert np.allclose(w_el, s_el, rtol=1e-12, atol=0) and np.allclose(w_sum, s_sum, rtol=1e-12, atol=0)
    assert 'no rates given: every point holds' in r.notes, r.notes


# ---- the level where a part's series sum has no credible width: the noise

def _level_of(n_el, found=False, widths=None, **kw):
    """``_law_widths``' sum's width at the first point, the series' sum with no line (``found`` False)."""
    sp, tot = drawn()[:2]
    opt = E.ElementsOptions(line_options=OPT, width='detector', **kw)
    hw, words, rec = E._law_widths(opt, OPT, (CENTRE, 0.16), found, widths, None, 'no rates given', tot, n_el)
    return hw['total'][0], words, rec


def test_with_no_credible_width_the_level_is_the_noise_by_default_90_ev_on_several_elements():
    w, words, rec = _level_of(7)
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.090), rel=1e-12) and rec['source'] == 'default'
    assert any('0.090 keV on a detector of 7 elements' in x for x in words), words
    w, words, _ = _level_of(1)
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.12), rel=1e-12)            # one element: 0.12 keV kept
    assert any('0.12 keV on one element' in x for x in words), words
    w, _, rec = _level_of(7, noise_kev=0.10)                                        # a noise given: that level
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.10), rel=1e-12) and rec['source'] == 'set'
    w, _, rec = _level_of(7, found=True, widths=(0.9, [0.9] * 7))                   # a width outside the band
    assert w == pytest.approx(F.detector_fwhm(CENTRE, 0.090), rel=1e-12) and rec['source'] == 'default'
    w, _, rec = _level_of(7, found=True, widths=(0.17, [0.17] * 7))                 # a credible one: its own
    assert w == pytest.approx(0.17, rel=1e-12) and rec['source'] == 'series'


def test_a_measured_noise_is_moved_to_no_rate_at_the_series_rate(monkeypatch):
    monkeypatch.setattr(E, 'measure_run_noise', lambda *a, **k: dict(used=True, noise_kev=0.13, why=''))
    sp, tot = drawn()[:2]
    opt = E.ElementsOptions(line_options=OPT, width='detector', noise_from_run=True, beam_kev=10.0,
                            rates=RATES * 1e6)
    lr, _ = E._law_rates(opt, tot, sp, OPT.x_range, len(sp))
    hw, words, rec = E._law_widths(opt, OPT, (CENTRE, 0.16), False, None, lr, '', tot, len(sp))
    w_run = F.detector_fwhm(CENTRE, 0.13)                                           # the elastic's, at the run's rate
    at_series = F.detector_fwhm(CENTRE, rec['level_kev'], rate_mcps=lr['series'])
    assert rec['source'] == 'run' and at_series == pytest.approx(w_run, rel=1e-9)
    assert any("moved to no rate by the law at the series' rate" in x for x in words), words
