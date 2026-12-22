"""The detector's width measured from the run (#459): ``fluorescence.measure_noise`` on the elastic
peak, and Fit lines using it where the noise is not set (``fit_line_series(beam_kev=...)``)."""
import dataclasses
import math
import os
import warnings
import threading

import numpy as np
import pytest

from lss_core.fitcore import fluorescence as fluo, peaks
from synthetic import mca

warnings.filterwarnings('ignore', category=RuntimeWarning)
LINE = 8.05
K_STAT = 8 * math.log(2) * fluo.SI_EPS_KEV * fluo.SI_FANO      # keV: FWHM² = noise² + K_STAT × E


def _scatter(noise, e0=10.0, angle=90.0, elastic=2e5, tail=0.03, ratio=2.0, seed=0):
    det = mca.Detector(noise=noise, fano=fluo.SI_FANO, tail=tail, tail_slope=0.4, shelf=0.005)
    beam = mca.Beam(energy=e0, angle=angle, compton_ratio=ratio, compton_model='shells')
    s = mca.spectrum({}, elastic=elastic, beam=beam, detector=det, background=2.0)
    return s.energy, s.draw(np.random.default_rng(seed)).astype(float), det


def _series(noise, counts, n=10, seed=0, wide=1.0, elastic=2e4):
    """``n`` spectra (10 by default) of a 10 keV beam's scatter (``elastic`` photons each, 2e4 by default) and a
    Gaussian line of ``counts`` photons at 8.05 keV, ``wide`` × the detector's width there, on a flat background
    of 200 counts per channel near it."""
    det = mca.Detector(noise=noise, fano=fluo.SI_FANO, tail=0.03, tail_slope=0.4, shelf=0.005)
    beam = mca.Beam(energy=10.0, angle=90.0, compton_ratio=2.0, compton_model='shells')
    s = mca.spectrum({}, elastic=elastic, beam=beam, detector=det)
    w = (s.energy >= 7.0) & (s.energy <= 10.6)
    e, lam = np.asarray(s.energy, float)[w], np.asarray(s.expected, float)[w]
    sd = wide * det.fwhm(LINE) / (2 * math.sqrt(2 * math.log(2)))
    lam = lam + 200.0 * (np.abs(e - LINE) < 0.8) + counts * 0.01 * np.exp(-0.5 * ((e - LINE) / sd) ** 2) / (
        sd * math.sqrt(2 * math.pi))
    rng = np.random.default_rng(seed)
    return [np.column_stack([e, y, np.sqrt(np.maximum(y, 1))]) for y in (rng.poisson(lam).astype(float)
                                                                       for _ in range(n))]


def _options():
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw))


def _forced(*a, **k):
    """credible_line refusing every sum's line: the fallback forced (with no line the sum may show a credible noise
    bump, #441: not these tests' matter)."""
    return 'forced (test)'


# The median of five seeds' measured / true FWHM at 2e5 elastic photons, against the median of 40 seeds of the same
# spectrum (seeds base + 1000 k, k = 0 to 39, base = int(10 e0 + 100 noise); measured 2026-12-04 with this code).
# The SD of one spectrum's reading there: 0.6 % (10 keV, noise 0.12), 2.0 % (10 keV, 0.2), 0.8 % (6.1 keV, 0.1) and
# 1.9 % (9.2 keV, 0.16). MEDIAN_OF_FIVE is about 3 × the SD of a median of five on the noisiest (1.25 × 2.0 % / √5),
# so a 5 % change of the reading fails. The 6.1 keV spectrum (90°: the Compton peak 0.07 keV under the elastic, twice
# its size) is the bench's hardest corner: it reads 3 to 6 % wide on all 40 seeds, as the bench's 6.1 keV spectra
# read wide in the median (docs/studies/run_width/measure_synthetic.csv), a bias the stated error holds within 3 σ.
# Its 1.046 is a REGRESSION PIN, not the truth: a change that reads it nearer 1.00 must change this number with a
# reason. The cause (#459's second review, C1): the model's Compton peak, a symmetric pseudo-Voigt, against the
# generator's water-shell profile, cut at the beam energy, 0.07 keV under the elastic. Not the tail: the tail's decay
# ends at its 2 keV bound here, but with no tail drawn the five seeds read 1.052 to 1.066, the decay bounded at 0.6 or
# 1 keV leaves them at 1.03 to 1.06, and the grid reads alike at tails 0, 0.03 and 0.1. With the generator's
# hydrogenic Compton profile instead, at its default FWHM of 0.19 keV, this spectrum reads 3 % narrow (median 0.967
# of six seeds; 0.93 to 0.95 at noise 0.12 keV); at FWHM 0.116 keV (0.19 keV × E/10 keV, measure_compton.csv) it reads
# 13 % wide (1.133). With the shells at 120° (the Compton peak 0.11 keV under) it reads 1.00. The tail's decay at its
# bound is not refused: at 9.2 keV seed 108 it is at the bound and reads 0.989.
EXPECTED = {(10.0, 0.12): 0.992, (10.0, 0.2): 1.003, (6.1, 0.1): 1.046, (9.2, 0.16): 0.984}
MEDIAN_OF_FIVE = 0.03


@pytest.mark.parametrize('e0,noise', sorted(EXPECTED))
def test_the_elastic_gives_the_detector_width(e0, noise):
    base = int(10 * e0 + 100 * noise)
    ratios = []
    for k in range(5):
        e, y, det = _scatter(noise, e0=e0, seed=base + 1000 * k)
        m = fluo.measure_noise(e, y, e0, np.sqrt(np.maximum(y, 1)))
        assert m['used'], m['why']
        truth = det.fwhm(e0)
        ratios.append(m['fwhm'] / truth)
        assert abs(m['fwhm'] - truth) < 3 * m['fwhm_err']          # so on every one of the 40 seeds
        assert m['fwhm_err'] >= fluo.WIDTH_MODEL_SPREAD * m['fwhm'] * (1 - 1e-12)
        assert m['noise_kev'] == pytest.approx(math.sqrt(m['fwhm'] ** 2 - K_STAT * m['centre']), rel=1e-12)
    assert abs(float(np.median(ratios)) / EXPECTED[(e0, noise)] - 1) < MEDIAN_OF_FIVE, ratios


def test_an_elastic_at_the_edge_of_its_search_is_not_used():
    # an energy axis off by more than the elastic's search (+-0.15 keV about the beam) used to give a confident wrong
    # width (+0.20 keV: 1.47 x the truth, used): its centre stops at the search's edge, which is now refused, with
    # words a user can act on, on either side
    e, y, det = _scatter(0.12)
    s = np.sqrt(np.maximum(y, 1))
    truth = det.fwhm(10.0)
    for shift in (-0.20, -0.17, 0.17, 0.20):
        m = fluo.measure_noise(e + shift, y, 10.0, s)
        assert not m['used'] and 'the energy calibration or the beam energy is off' in m['why'], (shift, m['why'])
    e4, y4, _ = _scatter(0.12, elastic=2e4)
    m = fluo.measure_noise(e4 + 0.25, y4, 10.0, np.sqrt(np.maximum(y4, 1)))
    assert not m['used'] and 'the energy calibration' in m['why']
    # within the search an axis off by up to 0.10 keV reads as well as at 0, and is used: within 3 % of the truth
    # (the bench's 5-95 % at 10 keV and 2e5 elastic photons is within 4 %, measure_synthetic.csv; this spectrum reads
    # 0.99 to 1.02 at every shift on its first five seeds)
    for shift in (-0.10, -0.05, 0.0, 0.05, 0.10):
        m = fluo.measure_noise(e + shift, y, 10.0, s)
        assert m['used'], (shift, m['why'])
        assert abs(m['fwhm'] / truth - 1) < 0.03, (shift, m['fwhm'] / truth)
        assert m['centre'] == pytest.approx(10.0 + shift, abs=0.01)


def test_a_width_at_its_bound_is_not_used():
    # a detector of noise 0.9 keV: the elastic is wider than the width's upper bound (3 x the default model's), the
    # fit stops on it, and that is refused as such (it used to be refused only because the profile failed)
    e, y, _ = _scatter(0.9)
    m = fluo.measure_noise(e, y, 10.0, np.sqrt(np.maximum(y, 1)))
    assert m['fwhm'] == pytest.approx(3.0 * fluo.detector_fwhm(10.0), rel=fluo.WIDTH_EDGE)
    assert not m['used'] and 'at its bound' in m['why'], m['why']


def _this_thread(real, stand_in):
    """curve_fit's stand-in for the calls made on this thread, the real curve_fit for any other: an earlier test's
    worker thread still fitting is neither counted nor changed (#851's flake, quick 3/4: 5 calls counted for 3)."""
    owner = threading.get_ident()
    return lambda *a, **k: (stand_in if threading.get_ident() == owner else real)(*a, **k)


def _counting(monkeypatch):
    """curve_fit counted, and its ``max_nfev`` noted, in measure_noise's fits."""
    import scipy.optimize
    real, calls = scipy.optimize.curve_fit, []

    def counted(*a, **k):
        calls.append(k.get('max_nfev'))
        return real(*a, **k)
    monkeypatch.setattr(scipy.optimize, 'curve_fit', _this_thread(real, counted))
    return calls


def test_a_parameter_at_its_bound_is_refused_before_the_profile(monkeypatch):
    # the elastic's centre or width at its bound decides the refusal from the best start alone: the chi2 profile's two
    # fits are not run (on a real energy scan's sum, its centre on the bound, they ran to 20000 evaluations each and
    # failed: 40 s of the reader's Fit lines, 2026-12-08), and the refusal reads as before
    e, y, _ = _scatter(0.12)
    s = np.sqrt(np.maximum(y, 1))
    calls = _counting(monkeypatch)
    m = fluo.measure_noise(e + 0.20, y, 10.0, s)
    assert not m['used'] and 'the energy calibration or the beam energy is off' in m['why']
    assert len(calls) == len(fluo.WIDTH_STARTS)
    assert m['fwhm_err'] is None and m['fwhm_stat_err'] is None and m['noise_err'] is None
    assert m['centre'] == pytest.approx(10.15, abs=fluo.ELASTIC_CENTRE_EDGE) and m['fwhm'] > 0
    del calls[:]
    e9, y9, _ = _scatter(0.9)
    m = fluo.measure_noise(e9, y9, 10.0, np.sqrt(np.maximum(y9, 1)))
    assert not m['used'] and 'at its bound' in m['why'] and len(calls) == len(fluo.WIDTH_STARTS)
    del calls[:]
    m = fluo.measure_noise(e, y, 10.0, s)                         # a measurement used: the profile runs
    assert m['used'] and len(calls) == len(fluo.WIDTH_STARTS) + 2 and m['fwhm_stat_err'] > 0
    assert set(calls) == {fluo.NOISE_FIT_MAX_NFEV}                # every fit stops at the cap


def test_the_profile_error_is_not_the_covariance():
    # the public blank E10-j: curve_fit's covariance overstates the width's error many times over the chi2 profile
    path = os.path.join('tests', 'reference', 'mca_scatter', 'E10-j.csv')
    from fitstudies import xrf_blanks as xb
    b = xb.load_blank(path)
    m = fluo.measure_noise(b['energy'], b['counts'], b['beam'], np.sqrt(np.maximum(b['counts'], 1)))
    assert m['used'], m['why']
    assert m['fwhm_stat_err'] < 0.02 * m['fwhm']
    assert m['fwhm_cov_err'] > 5 * m['fwhm_stat_err']
    assert 1.3 < m['fwhm'] / fluo.detector_fwhm(10.0) < 1.5      # the widest public detector: 1.44 x the model


def test_no_measurement_says_why():
    e, y, _ = _scatter(0.12)
    assert fluo.measure_noise(e, y, None)['why'] == 'no beam energy'
    assert not fluo.measure_noise(e, y, None)['used']
    w = e < 9.0                                                   # the spectra stop before the elastic
    got = fluo.measure_noise(e[w], y[w], 10.0)
    assert not got['used'] and 'do not reach the elastic' in got['why']
    flat = np.random.default_rng(1).poisson(50.0, len(e)).astype(float)
    got = fluo.measure_noise(e, flat, 10.0, np.sqrt(np.maximum(flat, 1)))     # no elastic peak: its width unmeasured
    assert not got['used'] and 'width is measured only to' in got['why'] and 'worse than 0.05' in got['why']
    assert 0.1 < got['fwhm_stat_err'] / got['fwhm'] < 1.0, got['fwhm_stat_err'] / got['fwhm']
    assert 'sum more spectra, or set the detector\'s noise' in got['why']


def test_the_refusals_say_what_to_do(monkeypatch):
    # #459 review 2, C4: each refusal says what happened and what the user can do
    e, y, _ = _scatter(0.12)
    s = np.sqrt(np.maximum(y, 1))
    ev = fluo.measure_noise(np.asarray(e) * 1000.0, y, 10.0, s)              # the axis in eV, the beam in keV
    assert not ev['used'] and 'too few channels about the elastic peak: 1 between 9.4 and 10.4 keV' in ev['why']
    assert 'it looks like eV, and it must be in keV' in ev['why']
    # the chi2 profile failing (its two fits at the width held +-3 % raise): no error, said as such, never "inf"
    import scipy.optimize
    real = scipy.optimize.curve_fit

    def no_profile(f, xx, yy, p0=None, **kw):
        if len(p0) == 10:                         # the profile's fits: the width held, one parameter fewer than 11
            raise RuntimeError('test')
        return real(f, xx, yy, p0=p0, **kw)
    with monkeypatch.context() as mp:
        mp.setattr(scipy.optimize, 'curve_fit', _this_thread(real, no_profile))
        got = fluo.measure_noise(e, y, 10.0, s)
    assert not got['used'] and got['fwhm_stat_err'] == float('inf')
    assert 'has no error' in got['why'] and 'inf' not in got['why'] and 'set the detector\'s noise' in got['why']
    # a line of the guessed family on the elastic: which line, which family, and that it can be given
    e9, y9, _ = _scatter(0.12, e0=9.7)
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(8.639,), x_range=(8.3, 9.0))
    m = fluo.measure_run_noise(e9, [np.column_stack([e9, y9, np.sqrt(np.maximum(y9, 1))])], 9.7, o)
    assert not m['used'] and m['why'].startswith("Zn K's Kb1 line at 9.572 keV lies on the elastic peak"), m['why']
    assert 'Zn K is the family guessed from the line asked for: give the family if the element is another' in m['why']
    given = fluo.measure_run_noise(e9, [np.column_stack([e9, y9, np.sqrt(np.maximum(y9, 1))])], 9.7, o,
                                   family='Zn K')
    assert given['why'].startswith("Zn K's Kb1 line at 9.572 keV") and 'guessed' not in given['why']


def test_measured_width_error_grows_away_from_the_elastic():
    m = dict(noise_kev=0.15, fwhm=0.21, fwhm_err=0.004, centre=10.0)
    near, far = fluo.measured_fwhm_err(9.5, m), fluo.measured_fwhm_err(3.0, m)
    assert 0 < near < far
    at = fluo.measured_fwhm_err(10.0, m)
    assert at == pytest.approx(0.21 * 0.004 / fluo.detector_fwhm(10.0, 0.15), rel=1e-9)


def test_fit_lines_takes_the_run_width_where_the_noise_is_not_set(monkeypatch):
    data = _series(0.17, 0)
    o = _options()
    monkeypatch.setattr(fluo, 'credible_line', _forced)
    r = fluo.fit_line_series(data, o, limits_when_refused=False, beam_kev=10.0)
    assert r['noise']['source'] == 'run'
    assert r['noise']['kev'] == pytest.approx(0.17, abs=0.02)
    assert r['fallback'] and 'width from the run' in r['fallback'] and 'is in width_err' in r['fallback']
    assert r['width_err'] is not None and all(np.isfinite(w) and w >= 0 for w in r['width_err'])
    assert r['options'].fwhm == pytest.approx(fluo.detector_fwhm(LINE, r['noise']['kev']), rel=1e-12)
    # the noise set: not measured; no beam energy, or width_from_run False: as before #459
    s = fluo.fit_line_series(data, o, limits_when_refused=False, beam_kev=10.0, noise_kev=0.15)
    assert s['noise']['source'] == 'set' and s['noise']['measured'] is None and s['width_err'] is None
    a = fluo.fit_line_series(data, o, limits_when_refused=False)
    b = fluo.fit_line_series(data, o, limits_when_refused=False, beam_kev=10.0, width_from_run=False)
    for t in (a, b):
        assert t['noise'] == dict(kev=0.12, source='default', measured=None)
        assert t['width_err'] is None and 'noise not set: the width is assumed' in t['fallback']
    assert [e.peaks[0].area for e in a['each']] == [e.peaks[0].area for e in b['each']]


def test_the_noise_says_where_it_came_from(monkeypatch):
    monkeypatch.setattr(fluo, 'credible_line', _forced)
    o = _options()
    full = _series(0.17, 0)
    cut = [d[d[:, 0] < 9.0] for d in full]                       # no elastic: the run's width cannot be measured
    given = fluo.fit_line_series(cut, o, limits_when_refused=False, beam_kev=10.0, noise_kev=0.15, noise_set=False)
    assert given['noise']['source'] == 'given' and given['noise']['kev'] == 0.15
    assert not given['noise']['measured']['used']
    assert fluo.fit_line_series(cut, o, limits_when_refused=False, noise_set=False)['noise'] == dict(
        kev=0.12, source='default', measured=None)
    assert fluo.fit_line_series(cut, o, limits_when_refused=False, noise_kev=0.15)['noise'] == dict(
        kev=0.15, source='set', measured=None)
    # a noise passed with noise_set False is replaced by the run's width where it can be measured
    run = fluo.fit_line_series(full, o, limits_when_refused=False, beam_kev=10.0, noise_kev=0.15, noise_set=False)
    assert run['noise']['source'] == 'run' and run['noise']['kev'] == pytest.approx(0.17, abs=0.02)   # the truth: 0.17


def test_a_failed_measurement_keeps_the_default_and_says_why(monkeypatch):
    data = [d[d[:, 0] < 9.0] for d in _series(0.17, 0)]          # no elastic in the spectra
    monkeypatch.setattr(fluo, 'credible_line', _forced)
    r = fluo.fit_line_series(data, _options(), limits_when_refused=False, beam_kev=10.0)
    assert r['noise']['source'] == 'default' and r['noise']['kev'] == 0.12
    assert not r['noise']['measured']['used']
    assert 'not measured from the run: the spectra do not reach the elastic' in r['fallback']


def test_a_line_asked_on_the_elastic_keeps_the_default_and_says_why(monkeypatch):
    # the line asked for at 9.9 keV under a 10 keV beam cannot be told from the elastic: the noise is not measured,
    # the default is kept, and the fallback's words say why
    monkeypatch.setattr(fluo, 'credible_line', _forced)
    fw = fluo.detector_fwhm(9.9)
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(9.9,), x_range=(9.9 - 2 * fw, 9.9 + 2 * fw))
    r = fluo.fit_line_series(_series(0.17, 0), o, limits_when_refused=False, beam_kev=10.0)
    assert r['noise']['source'] == 'default' and r['noise']['kev'] == 0.12
    assert 'lies on the elastic peak' in r['noise']['measured']['why']
    assert 'not measured from the run: the line asked for at 9.9 keV lies on the elastic peak' in r['fallback']
    assert 'set the detector\'s noise' in r['fallback']


def test_a_single_spectrum_reads_at_the_run_width_with_its_error():
    # one spectrum of 2e5 elastic photons: the measurement is used on every seed (25 tried: its precision 1.5 to
    # 2.6 %, against the 5 % limit) and reads 0.97 to 1.03 of the true width (the bench at 10 keV and 2e5 photons:
    # within 4 %); at 2e4 photons a single spectrum's width is too uncertain to be used on about half the seeds
    data = _series(0.2, 3000, n=1, elastic=2e5)
    r = fluo.fit_line_series(data, _options(), limits_when_refused=False, beam_kev=10.0)
    assert r['noise']['source'] == 'run' and r['width_at'] == LINE
    truth = mca.Detector(noise=0.2, fano=fluo.SI_FANO).fwhm(10.0)
    assert abs(r['noise']['measured']['fwhm'] / truth - 1) < 0.05
    assert r['noise']['kev'] == pytest.approx(0.2, abs=0.02)
    assert r['options'].fwhm == pytest.approx(fluo.detector_fwhm(LINE, r['noise']['kev']), rel=1e-12)
    assert r['width_err'] is not None and r['width_err'][0] > 0


def test_width_err_is_half_the_change_of_the_area_over_the_width_error(monkeypatch):
    # width_err, the areas' error from the measured width's own error, against Fit lines again with the noise set
    # so that the line's FWHM is that width +- measured_fwhm_err: half the change of each area, within 2 % (a zero,
    # or a value in other units, fails)
    def check(data):
        r = fluo.fit_line_series(data, o, limits_when_refused=False, beam_kev=10.0)
        assert r['noise']['source'] == 'run' and r['width_at'] == LINE
        fw = fluo.detector_fwhm(LINE, r['noise']['kev'])
        sw = fluo.measured_fwhm_err(LINE, r['noise']['measured'])
        assert 0 < sw < fluo.WIDTH_ERR_CAP * fw
        got = []
        for f in (fw + sw, fw - sw):
            s = fluo.fit_line_series(data, o, limits_when_refused=False, noise_kev=math.sqrt(f ** 2 - K_STAT * LINE),
                                     noise_set=True)
            assert s['options'].fwhm == pytest.approx(f, rel=1e-9)
            got.append(np.array([e.peaks[s['j']].area for e in s['each']]))
        half = 0.5 * np.abs(got[0] - got[1])
        assert np.all(half > 0)
        assert np.asarray(r['width_err']) == pytest.approx(half, rel=0.02)

    o = _options()
    with monkeypatch.context() as mp:                             # a series read by the fallback
        mp.setattr(fluo, 'credible_line', _forced)
        check(_series(0.17, 1500))
    check(_series(0.17, 3000, n=1, elastic=2e5))                  # one spectrum, at the detector's width


def test_a_series_whose_sum_shows_the_line_keeps_its_own_width():
    # a line 1.4 x the detector's width at 6000 counts: its sum's line beats the detector's width by far more than
    # LINE_DELTA_CHI2 (#446), so it is read with its own width, with or without the width measured from the run
    data = _series(0.12, 6000, wide=1.4)
    with_run = fluo.fit_line_series(data, _options(), limits_when_refused=False, beam_kev=10.0)
    without = fluo.fit_line_series(data, _options(), limits_when_refused=False)
    assert not with_run['fallback'] and not without['fallback']
    assert with_run['delta_chi2'] > fluo.LINE_DELTA_CHI2 and without['delta_chi2'] > fluo.LINE_DELTA_CHI2
    assert with_run['noise']['source'] == 'run'
    assert [e.peaks[0].area for e in with_run['each']] == [e.peaks[0].area for e in without['each']]
    assert with_run['width_err'] == without['width_err']


def test_the_line_test_compares_with_the_width_the_fallback_reads_at(monkeypatch):
    # #459 with the rule of #441/#446: where the noise is not set, the line test's detector-width fit is at the run's
    # width, and the fallback it sends the series to reads at that same width (a line at the detector's width, 3000
    # counts per spectrum, a detector of noise 0.17 keV against the default 0.12)
    seen = []
    real = fluo.line_delta_chi2

    def spy(*a, **k):
        seen.append(k['at'])
        return real(*a, **k)
    monkeypatch.setattr(fluo, 'line_delta_chi2', spy)
    r = fluo.fit_line_series(_series(0.17, 3000), _options(), limits_when_refused=False, beam_kev=10.0)
    nk = r['noise']['kev']
    fw = fluo.detector_fwhm(LINE, nk)
    assert r['noise']['source'] == 'run' and nk == pytest.approx(0.17, abs=0.02)
    assert len(seen) == 1 and seen[0][0] == LINE and seen[0][1] == pytest.approx(fw, rel=1e-12)
    assert r['delta_chi2'] is not None and r['fallback'] and 'lowers its chi2' in r['fallback']
    assert ('the detector\'s %.3g keV' % fw) in r['fallback']
    assert r['options'].fwhm == pytest.approx(fw, rel=1e-12)


def _single_spectrum_to_credible():
    """The shipped table with every single-spectrum cell as the table of 921ac2e had it: the detector-width fit
    (held where the noise is not set), then the reader's '+credible' fit, which falls back on a spectrum with no
    line, so that the reader's fit as set runs after it. Since the table rebuilt on 921ac2e those cells reach the plain
    readereach:m=p1p3 instead, which reads the sum's own shape and does not fall back (xrf-fitbench#31)."""
    import copy
    t = copy.deepcopy(fluo.read_rules())
    for c in t['types']['single_spectrum']['cells']:
        c.update(area_method='readereach:m=p1p2p3', error_scale=1.0, fallback=['readereach:m=p1p3+credible'],
                 fallback_scales=[1.0], reader_fallback=[])
    return t


def _series_chain_to_credible():
    """The shipped table with every time-series cell as ``_single_spectrum_to_credible``'s chain, the sum's width:
    the detector-width fit (held where the noise is not set), then the free-width '+credible' fit, which falls back
    on a series with no line, so that the reader's fit as set runs after it."""
    import copy
    t = copy.deepcopy(fluo.read_rules())
    for c in t['types']['time_series']['cells']:
        c.update(area_method='p1p2p3', error_scale=1.0, fallback=['p1p3+credible'], fallback_scales=[1.0],
                 reader_fallback=[])
    return t


def test_the_recommended_path_measures_the_width_from_the_run(monkeypatch):
    r = fluo.fit_line_series_recommended(_series(0.17, 6000), _options(), beam_kev=10.0)
    assert r['noise']['source'] == 'run'
    assert r['noise']['kev'] == pytest.approx(0.17, abs=0.02)
    # once per series (#459 review 2, C5): one spectrum with no line, where the table's method falls back and the
    # reader's fit as set runs after it: two fits, one measurement, passed to both; the result as fit_line_series
    # gives it measuring by itself. The table is fixed here, so that the path does not hang on the shipped table's
    # choice
    data = _series(0.17, 0, n=1, elastic=2e5)
    table = _single_spectrum_to_credible()
    seen, fits = [], []
    real_noise, real_fit = fluo.measure_noise, fluo.fit_line_series
    monkeypatch.setattr(fluo, 'measure_noise', lambda *a, **k: seen.append(1) or real_noise(*a, **k))
    monkeypatch.setattr(fluo, 'fit_line_series', lambda *a, **k: fits.append(k.get('measured_noise')) or
                        real_fit(*a, **k))
    # Since #484 one spectrum keeps the detector's width, so its free-width '+credible' fallback is
    # held with the noise not set, as the detector-width area method is: the fit as set alone runs (before: the
    # '+credible' fit ran, fell back, and the fit as set ran after it, two fits on one measurement)
    r = fluo.fit_line_series_recommended(data, _options(), beam_kev=10.0, rules=table)
    assert len(seen) == 1 and len(fits) == 1 and all(m is not None and m['used'] for m in fits)
    assert r['method'] == 'default' and r['noise']['source'] == 'run'
    alone = real_fit(data, _options(), beam_kev=10.0, **r['fit'])
    assert [e.peaks[0].area for e in r['each']] == [e.peaks[0].area for e in alone['each']]
    assert r['noise']['kev'] == alone['noise']['kev']
    # the detector-width fits are still not run on the run's width, and the words say so (C5)
    held = [w for m, w in r['tried'] if 'p1p2' in m and w.startswith('not run')]
    assert held and all('the width measured from the run (#459) is not used for this choice' in w for w in held)
    assert all('takes the width from the noise set, not from the run' in w for w in held)
    assert ('readereach:m=p1p3+credible', "run at the detector's width instead: " + fluo.ONE_SPECTRUM_WIDTH) \
        in r['tried']
    # a series: the free-width '+credible' fit runs, falls back on no line, and the fit as set runs after it: two
    # fits on the one measurement
    seen.clear()
    fits.clear()
    series = _series(0.17, 0, n=3, elastic=2e5)
    r = fluo.fit_line_series_recommended(series, _options(), beam_kev=10.0, rules=_series_chain_to_credible())
    assert len(seen) == 1 and len(fits) >= 2 and all(m is not None and m['used'] for m in fits)
    assert r['method'] == 'default' and r['noise']['source'] == 'run'
    assert any(m == 'p1p3+credible' and w.startswith('ran and fell back') for m, w in r['tried'])
    # the noise set: no measurement at all
    seen.clear()
    fluo.fit_line_series_recommended(data, _options(), beam_kev=10.0, noise_kev=0.17, noise_set=True, rules=table)
    assert seen == []


# origin/main 6a7bdd9's fit_line_series on these spectra (its fluorescence.py loaded as a module of this fitcore,
# whose other modules are unchanged since; 2026-12-04): the fallback forced, on a series of 10 (spectra 0, 4 and 9:
# area, error) and on one spectrum, its centre fixed (area, error, the width used). The heights are linear, so these
# do not hang on an optimiser's path.
GOLDEN_012 = ([(10.378376790402816, 1.5329938579715119), (11.587636047418998, 1.5267652281400363),
               (11.149768829526447, 1.5330267087358624)], (21.670070626919145, 1.6310498006922938),
              0.18203594499487838)
GOLDEN_015 = ([(12.314254734680532, 1.800490657428359), (13.637344247427754, 1.7921309853729468),
               (13.173861648075269, 1.7993296206969052)], (25.576832344966252, 1.9057190774518267),
              0.203069163759982)


@pytest.mark.parametrize('kw,golden', [
    ({}, GOLDEN_012),                                             # no beam energy
    (dict(beam_kev=10.0, noise_kev=0.15), GOLDEN_015),            # the noise set by its value
    (dict(beam_kev=10.0, noise_set=True), GOLDEN_012),            # the noise set at the default value
    (dict(beam_kev=10.0, width_from_run=False), GOLDEN_012)])     # the width from the run turned off
def test_without_the_run_width_the_numbers_are_as_before(monkeypatch, kw, golden):
    monkeypatch.setattr(fluo, 'credible_line', _forced)
    o = _options()
    r = fluo.fit_line_series(_series(0.17, 1500, n=10, seed=7), o, limits_when_refused=False, **kw)
    s = fluo.fit_line_series(_series(0.17, 3000, n=1, seed=7), dataclasses.replace(o, fix_centres=True),
                             limits_when_refused=False, **kw)
    got = ([(r['each'][i].peaks[0].area, r['each'][i].peaks[0].area_err) for i in (0, 4, 9)],
           (s['each'][0].peaks[0].area, s['each'][0].peaks[0].area_err), s['options'].fwhm)

    def flat(g):
        return [v for pair in g[0] for v in pair] + list(g[1]) + [g[2]]
    assert flat(got) == pytest.approx(flat(golden), rel=1e-9)
    assert r['noise']['measured'] is None and s['noise']['measured'] is None


def test_the_wide_detector_constant():
    from fitstudies import run_width
    assert run_width.NOISE_WIDE == pytest.approx(run_width._noise_wide(), abs=1e-4)


def _zn_spectrum(seed):
    det = mca.Detector(noise=0.12, fano=fluo.SI_FANO, tail=0.03, tail_slope=0.4, shelf=0.005)
    beam = mca.Beam(energy=10.0, angle=90.0, compton_ratio=2.0, compton_model='shells')
    s = mca.spectrum({'Zn': 4e5}, elastic=2e5, beam=beam, detector=det, background=2.0)
    e = np.asarray(s.energy, float)
    y = s.draw(np.random.default_rng(seed)).astype(float)
    return e, y, det.fwhm(10.0)


def test_a_family_line_under_the_compton_peak_is_fitted_with_it():
    # Zn Kβ (9.57 keV) under a 10 keV beam's Compton peak, Zn's K lines twice the elastic. On 24 seeds (100 to 123):
    # fitted as a known line, 0.976 to 1.002 of the true width (median 0.990); left out of the model, 0.932 to 0.961
    # (median 0.947). The median of five seeds: fitted within 2 %, left out below 0.97
    assert fluo.guess_family(8.639, 10.0) == 'Zn K' and fluo.guess_family(7.0, 10.0) is None
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(8.639,), x_range=(8.3, 9.0))
    fitted, alone = [], []
    for seed in range(100, 105):
        e, y, truth = _zn_spectrum(seed)
        data = [np.column_stack([e, y, np.sqrt(np.maximum(y, 1))])]
        f = fluo.measure_run_noise(e, data, 10.0, o)
        a = fluo.measure_noise(e, y, 10.0, np.sqrt(np.maximum(y, 1)))
        assert f['used'] and a['used'], (f['why'], a['why'])
        fitted.append(f['fwhm'] / truth)
        alone.append(a['fwhm'] / truth)
    assert abs(float(np.median(fitted)) - 1) < 0.02, fitted
    assert float(np.median(alone)) < 0.97, alone
    # a family given that is not the guess: Cu Kα asked on this Zn spectrum, the family Zn K given, fits Zn Kβ beside
    # the elastic (the same fit as above); without it, the guess is Cu K, whose lines do not reach the elastic's
    # window, and the width reads as with no line fitted
    e, y, truth = _zn_spectrum(100)
    data = [np.column_stack([e, y, np.sqrt(np.maximum(y, 1))])]
    cu = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(8.048,), x_range=(7.7, 8.4))
    assert fluo.guess_family(8.048, 10.0) == 'Cu K'
    given = fluo.measure_run_noise(e, data, 10.0, cu, family='Zn K')
    assert given['used'] and given['fwhm'] == fluo.measure_run_noise(e, data, 10.0, o)['fwhm']
    assert abs(given['fwhm'] / truth - 1) < 0.02
    guessed = fluo.measure_run_noise(e, data, 10.0, cu)
    assert guessed['fwhm'] == fluo.measure_noise(e, y, 10.0, np.sqrt(np.maximum(y, 1)))['fwhm']
    # a line nearer the beam than LINE_ON_ELASTIC (0.75) detector widths cannot be told from the elastic: no
    # measurement, and why
    for at in (9.9, 10.0, 10.1):
        on = fluo.measure_noise(e, y, 10.0, np.sqrt(np.maximum(y, 1)), lines=(at,))
        assert not on['used'] and 'lies on the elastic peak' in on['why']


def test_a_family_is_guessed_between_its_edge_and_its_first_tabulated_beam():
    # the table gives a family's lines from its first tabulated beam up (Zn K: 9.8 keV; its edge 9.659 keV): a beam
    # between the two used to give no family, so Zn Kβ was not fitted beside the elastic. A K line's energy and
    # share do not depend on the beam above the edge, so the first beam's lines are taken there
    first = fluo.family_lines('Zn K', 9.8)
    for beam in (9.7, 9.75, 9.79):
        assert fluo.family_lines('Zn K', beam) == []             # the table's own reading is unchanged (#365)
        assert fluo.family_rows('Zn K', beam) == first
        assert fluo.guess_family(8.639, beam) == 'Zn K'
    assert fluo.family_rows('Zn K', 9.6) == [] and fluo.guess_family(8.639, 9.6) is None    # below the edge
    assert fluo.guess_family(6.404, 7.2) == 'Fe K'               # Fe K: its edge 7.112 keV, its first beam 8.5 keV
    # an L family between its L3 (7.243 keV) and L2 edges: since #548 its L3 lines from the row just above L3 (before,
    # none: the table began above L1), its L3-M1 line among them and no L2 line (Lβ1)
    gd = {n for n, _, _ in fluo.family_rows('Gd L', 7.5)}
    assert gd and 'Ll' in gd and 'La1' in gd and 'Lb1' not in gd
    assert fluo.family_rows('Gd L', 7.5) == fluo.family_lines('Gd L', 7.2429)
    # under a 9.7 keV beam Zn Kβ (9.572 keV) lies on the elastic: the width is then not measured (before, Kβ was
    # left out of the model and the width read from the elastic with Kβ beside it)
    e, y, _ = _scatter(0.12, e0=9.7)
    data = [np.column_stack([e, y, np.sqrt(np.maximum(y, 1))])]
    o = peaks.FitOptions(background='quadratic', n_peaks=1, centres=(8.639,), x_range=(8.3, 9.0))
    m = fluo.measure_run_noise(e, data, 9.7, o)
    assert not m['used'] and "Kb1 line at 9.572 keV lies on the elastic peak (the beam 9.7 keV" in m['why']


def _fe_spectrum(seed):
    det = mca.Detector(noise=0.12, fano=fluo.SI_FANO, tail=0.03, tail_slope=0.4, shelf=0.005)
    beam = mca.Beam(energy=7.2, angle=120.0, compton_ratio=2.0, compton_model='shells')
    s = mca.spectrum({'Fe': 1e5}, elastic=2e5, beam=beam, detector=det, background=2.0)
    e = np.asarray(s.energy, float)
    y = s.draw(np.random.default_rng(seed)).astype(float)
    return e, y, det.fwhm(7.2)


def test_a_line_near_the_elastic_is_fitted_where_it_can_be_told_from_it():
    # Fe Kβ (7.058 keV) 0.8 detector widths under a 7.2 keV beam at 120°. On 24 seeds (301 to 324): fitted, 0.976 to
    # 1.022 of the true width (median 1.002); left out of the model, 0.939 to 0.971 (median 0.954). The median of
    # five seeds: fitted within 3 %, left out below 0.975
    assert abs(7.05798 - 7.2) > fluo.LINE_ON_ELASTIC * fluo.detector_fwhm(7.2)
    fitted, alone = [], []
    for seed in range(301, 306):
        e, y, truth = _fe_spectrum(seed)
        sg = np.sqrt(np.maximum(y, 1))
        f = fluo.measure_noise(e, y, 7.2, sg, lines=(6.40384, 6.39084, 7.05798))
        a = fluo.measure_noise(e, y, 7.2, sg)
        assert f['used'], f['why']
        fitted.append(f['fwhm'] / truth)
        alone.append(a['fwhm'] / truth)
    assert abs(float(np.median(fitted)) - 1) < 0.03, fitted
    assert float(np.median(alone)) < 0.975, alone


LA_KA = 4.651


def _la_spectrum(seed, la1, noise=0.12, elastic=2e5):
    """(energy, counts, the true FWHM at the beam) of a 6.1 keV beam's scatter at 90° and La L with its Lα1 ``la1``
    × the elastic's photons, every La line (``family_rows('La L', 6.1)``, in its share) drawn through the generator's
    own detector response: the elastic's tail (0.03 of decay 0.4 keV) and shelf, as measure_noise's model gives each
    known line the elastic's tail."""
    det = mca.Detector(noise=noise, fano=fluo.SI_FANO, tail=0.03, tail_slope=0.4, shelf=0.005)
    beam = mca.Beam(energy=6.1, angle=90.0, compton_ratio=2.0, compton_model='shells')
    s = mca.spectrum({}, elastic=elastic, beam=beam, detector=det, background=2.0)
    lam = np.asarray(s.expected, float).copy()
    if la1 > 0:
        a, b, q = s.calib
        ch = np.arange(0.5, len(lam) + 1.0, 1.0)
        rows = fluo.family_rows('La L', 6.1)
        top = max(i for _, _, i in rows)
        acc = {k: np.zeros(len(lam)) for k in ('peak', 'tail', 'shelf', 'escape')}
        mca._response(a + b * ch + q * ch ** 2, [e for _, e, _ in rows], [la1 * elastic * i / top for _, _, i in rows],
                      det, acc)
        lam = lam + sum(acc.values())
    y = np.random.default_rng(seed).poisson(lam).astype(float)
    return np.asarray(s.energy, float), y, det.fwhm(6.1)


def _la_options(x_range=None):
    fw = fluo.detector_fwhm(LA_KA)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LA_KA,),
                            x_range=x_range or (LA_KA - 2 * fw, LA_KA + 2 * fw))


# La L at 6.1 keV and 90° (#365's case on the public blanks; #459 review 2, C2): the family (guessed from La Lα) puts
# Lβ2 (5.38 keV) and Lγ1 (5.79 keV) beside the elastic. The median of ten seeds (600 to 609, 2026-12-05) of measured /
# true FWHM: no La in the spectrum, the family fitted, 1.016 (0.990 to 1.029), left out 1.047 (1.033 to 1.057); La
# Lα1 twice the elastic, fitted, 0.961 (0.950 to 0.966; pulls −2.4 to −1.6). REGRESSION PINS, not the truth: the
# reading at 6.1 keV and 90° follows the Compton peak's shape (C1, above). The 4 % narrow reading with La present is
# Lγ1's, under the Compton peak's low side (only Lγ1 drawn and fitted: 0.967): with the generator's hydrogenic Compton
# profile instead (FWHM 0.19 keV), Lγ1 moves the reading the other way (0.948 without La, 0.990 with Lγ1 alone). La
# left out of the model reads 1.12 at half the elastic and passes every check; at twice the elastic it misfits
# (chi2/dof above 30).
LA_EXPECTED = {'absent_fitted': 1.016, 'absent_left_out': 1.047, 'present_fitted': 0.961}


def test_la_l_beside_a_6_1_kev_elastic():
    assert fluo.guess_family(LA_KA, 6.1) == 'La L'
    got = {k: [] for k in LA_EXPECTED}
    for seed in range(600, 605):
        for la1, fitted, left in ((0.0, 'absent_fitted', 'absent_left_out'), (2.0, 'present_fitted', None)):
            e, y, truth = _la_spectrum(seed, la1)
            sg = np.sqrt(np.maximum(y, 1))
            f = fluo.measure_run_noise(e, [np.column_stack([e, y, sg])], 6.1, _la_options())
            assert f['used'], f['why']
            assert abs(f['fwhm'] - truth) < 3 * f['fwhm_err']                # within 3 sigma, every seed
            got[fitted].append(f['fwhm'] / truth)
            if left:
                a = fluo.measure_noise(e, y, 6.1, sg)
                assert a['used'], a['why']
                got[left].append(a['fwhm'] / truth)
    for k, v in got.items():
        assert abs(float(np.median(v)) / LA_EXPECTED[k] - 1) < MEDIAN_OF_FIVE, (k, v)
    assert max(got['present_fitted']) < 0.98 < min(got['absent_left_out'])   # the two pins apart on every seed


def test_the_run_width_reaches_every_user_of_the_detector_width(monkeypatch):
    # #459 review 2, C6: the measured noise reaches the line check, the family's lines at the edge, the escape's fit,
    # the fallback and the limits. La L at 6.1 keV, a detector of noise 0.2 keV (three spectra, La Lα1 the elastic's
    # size), the box 4.40 to 4.85 keV about La Lα: La Lβ1 (5.042 keV) lies 0.19 keV beyond it, within one detector
    # width at the run's noise (0.23 keV at Lα) but not at the default's (0.159 keV), so with the run's width it is
    # fitted as an edge line of its own (#365) and without it is not
    data = []
    for seed in (700, 701, 702):
        e, y, _ = _la_spectrum(seed, 1.0, noise=0.2)
        data.append(np.column_stack([e, y, np.sqrt(np.maximum(y, 1))]))
    o = _la_options(x_range=(4.40, 4.85))
    seen = {}

    def spy(name, real, pick):
        def f(*a, **k):
            seen.setdefault(name, []).append(pick(a, k))
            return real(*a, **k)
        return f
    monkeypatch.setattr(fluo, 'edge_lines', spy('edge', fluo.edge_lines, lambda a, k: a[4]))
    monkeypatch.setattr(fluo, 'fit_escape', spy('escape', fluo.fit_escape, lambda a, k: a[2]))
    monkeypatch.setattr(fluo, 'line_limits', spy('limits', fluo.line_limits, lambda a, k: a[2]))
    monkeypatch.setattr(fluo, 'credible_line', lambda ref, j, centre, noise_kev=0.12, rate_mcps=0.0: seen.setdefault(
        'rate', []).append(rate_mcps) or seen.setdefault('credible', []).append(noise_kev) or 'forced (test)')
    #                                                                     the fallback forced: the limits run
    # the escape's guard opened (#739, card s108): the sum's fitted escape, 12.1 x Reed's fraction here, is used as
    # found, as before the guard, so that the fallback stays at the asked energy; the guard as shipped is below
    guard = fluo.ESCAPE_SIZE_FACTOR
    monkeypatch.setattr(fluo, 'ESCAPE_SIZE_FACTOR', float('inf'))
    r = fluo.fit_line_series(data, o, beam_kev=6.1, family='La L', strip_escapes='fit')
    nk = r['noise']['kev']
    assert r['noise']['source'] == 'run' and 0.17 < nk < 0.23, nk
    fw = fluo.detector_fwhm(LA_KA, nk)
    assert seen['credible'] == [nk] and seen['edge'] == [nk] and seen['rate'] == [0.0]   # no rates: no rate term
    assert seen['escape'] == [pytest.approx(fw, rel=1e-12)] and seen['limits'] == [pytest.approx(fw, rel=1e-12)]
    assert r['fallback'] and r['options'].fwhm == pytest.approx(fw, rel=1e-12) and r['width_err'] is not None
    assert r['edge_lines'] == [pytest.approx(5.0421, abs=1e-4)]
    seen.clear()
    d = fluo.fit_line_series(data, o, beam_kev=6.1, family='La L', strip_escapes='fit', width_from_run=False)
    assert d['noise']['source'] == 'default' and d['edge_lines'] == [] and seen['edge'] == [0.12]
    assert seen['escape'] == [pytest.approx(fluo.detector_fwhm(LA_KA), rel=1e-12)]
    # the guard as shipped: the escape's 12.1 x is no escape's, so the spectra are stripped at Reed's fraction; the
    # fit at the asked energy then no longer describes the sum (chi2/dof above FALLBACK_MISFIT_CHI2), and the fallback
    # runs at the sum's line as #407's review asks; the run's width reaches it there, at the energy it fitted
    monkeypatch.setattr(fluo, 'ESCAPE_SIZE_FACTOR', guard)
    seen.clear()
    g = fluo.fit_line_series(data, o, beam_kev=6.1, family='La L', strip_escapes='fit')
    assert g['noise']['source'] == 'run' and g['noise']['kev'] == nk
    assert g['escape']['guarded'] and not g['escape']['used'] and 'too large (the guard' in g['escape']['why']
    assert seen['escape'] == [pytest.approx(fw, rel=1e-12)] and seen['credible'] == [nk] and seen['edge'] == [nk]
    assert g['fallback_kind'] == 'centre' and abs(g['width_at'] - LA_KA) < 0.01, (g['fallback_kind'], g['width_at'])
    assert g['options'].fwhm == pytest.approx(fluo.detector_fwhm(g['width_at'], nk), rel=1e-12)
    assert g['width_err'] is not None and g['edge_lines'] == [pytest.approx(5.0421, abs=1e-4)]
