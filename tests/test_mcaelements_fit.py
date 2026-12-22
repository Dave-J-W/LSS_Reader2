"""lss_core.mcaelements_fit (#570 task 4b): fit_elements runs fitbench's method (lss_core.fitcore.elements, xrf-fitbench
#50) beside the window's sum, which stays fluorescence.fit_line_series to the bit; from_fitcore turns fitbench's result
into the reader's ElementsFit. On synthetic seven-element files (tests/synthetic/mca_elements.py and elements_scan.py,
written under tmp_path), on a hand-made fitbench result, and in the worker. The series are made the way the window
makes one spectrum's (fluorescence.normalise_spectrum, as mainwindow.updateMcaPlotData calls it).

These replace the stand-in's tests (the elements each fitted by fit_line_series, areas summed) deliberately: that
method is gone. The tests of series_of and of the sum's path are kept."""
import dataclasses
import math

import numpy as np
import pytest

from synthetic import elements_scan as scan7
from synthetic import mca_elements as me
from lss_core import mcaelements as E
from lss_core import mcaelements_fit as F
from lss_core import procjob
from lss_core import progress as pg
from lss_core.fitcore import elements as FE
from lss_core.fitcore import fluorescence, peaks
from lss_core.fitcore.fluorescence import combine_channels
from lss_core.mcafiles import read_mca

SHARE = [1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7]
OPT = peaks.FitOptions(x_range=(4.6, 5.4))
GONE = 'stand-in' + ': line areas summed'          # the stand-in's method name, written so that a grep misses it here


@pytest.fixture(scope='module')
def es(tmp_path_factory):
    p = str(tmp_path_factory.mktemp('el') / 'a_1_mca')
    me.write_mca_elements(p, npts=3, share=SHARE, dt_factors=[1.0, 1.004, 1.012, 1.026, 1.0, 1.001, 1.02],
                          missing=((1, 3),))
    return E.read(p), p


def _series(es_):
    return F.series_of(es_, None, normalise='Monc')


# ---- series_of (kept) ------------------------------------------------------------------------------------------------

def test_series_of_is_what_the_window_makes_per_spectrum(es):
    e, path = es
    s = _series(e)
    data, par = read_mca(path)
    spectra = combine_channels([(data[j], par[j]) for j in range(data['NumOfScans'])], None)
    assert list(s['points']) == [0, 1, 2] and len(s['total']) == 3
    for k in range(3):
        d, pr = spectra[k]
        want = fluorescence.normalise_spectrum(d['Vortex'], pr, d['Monc'], pr['Calib'])
        assert np.array_equal(s['total'][k], want)
    # an element, by hand: x from its own #@CALIB, y = counts / Monc * (real/live = 1)
    i = e.elements.index(2)
    ch = np.arange(1, e.counts.shape[2] + 1)
    cal = e.calib[0, i]
    x = cal[0] + cal[1] * ch + cal[2] * ch ** 2
    got = s['each'][2][0]
    assert np.allclose(got[:, 0], x) and np.allclose(got[:, 1], e.counts[0, i] / e.monc[0])
    assert (got[:, 2] >= 0).all() and got[:, 2].max() > 0      # zero counts: zero sigma, as the window
    assert s['each'][3][1] is None                                    # element 3 is missing from point 1


def test_series_of_raw_counts_calib_and_subset(es):
    e, _ = es
    s = F.series_of(e, (0.0, 0.02, 0.0), elements=[1, 2], normalise=None)
    assert sorted(s['each']) == [1, 2]
    assert np.allclose(s['total'][0][:, 1], e.sum([1, 2])[0])
    assert np.allclose(s['total'][0][:, 2], np.sqrt(e.sum([1, 2])[0]))
    assert np.allclose(s['each'][1][0][:, 0], 0.02 * np.arange(1, 1001))
    f = F.series_of(e, lambda p, el: (0.0, 0.01 * el, 0.0), elements=[2], normalise=None)
    assert np.allclose(f['each'][2][0][:, 0], 0.02 * np.arange(1, 1001))


# ---- fit_elements on the small file: the sum's path (kept) and the fields --------------------------------------------

@pytest.fixture(scope='module')
def fit(es):
    e, _ = es
    s = _series(e)
    return s, F.fit_elements(s['each'], s['total'], dict(options=OPT))


def test_total_is_fit_line_series_on_the_sum_to_the_bit(fit):
    s, r = fit
    want = fluorescence.fit_line_series(s['total'], OPT)
    assert [f.peaks[want['j']].area for f in r.total['each']] == [f.peaks[want['j']].area for f in want['each']]
    assert r.total['ref'].peaks[0].centre == want['ref'].peaks[0].centre
    assert [f.area for f in r.total['xeray']] == [f.area for f in want['xeray']]
    assert r.total['step'] == want['step']


def test_the_method_is_fitbenchs(fit):
    s, r = fit
    assert r.method.startswith(FE.METHOD) and r.combined['method'] == r.method
    assert GONE not in r.method and 'stand-in' not in r.method


def test_every_field_is_there(fit):
    s, r = fit
    assert sorted(r.each) == [1, 2, 3, 4, 5, 6, 7] and sorted(r.flags) == sorted(r.each)
    for e, d in r.each.items():
        for k in ('centre', 'fwhm', 'height', 'height_err', 'area', 'area_err', 'chi2_dof', 'dof', 'background',
                  'I', 'dI'):
            assert np.shape(d[k]) == (3,), (e, k)
        assert len(d['results']) == 3
    assert np.isfinite(r.each[1]['height']).all() and (r.each[1]['height'] > 0).all()
    assert abs(r.each[1]['centre'][0] - 5.0) < 0.02
    assert np.isnan(r.each[3]['height'][1]) and np.isfinite(r.each[3]['height'][0])      # absent point: NaN
    assert r.each[3]['results'][1] is None and np.isnan(r.each[3]['I'][1])
    assert r.combined['I'].shape == r.combined['dI'].shape == (3,)
    for e, f in r.flags.items():
        assert f['centre_offset'].shape == f['summing_cost'].shape == (3,) and isinstance(f['notes'], list)
        assert len(f['words']) == 3 and all(isinstance(w, list) for w in f['words'])
    assert r.flags[3]['words'][1] == ['absent']
    assert len(r.total_results) == 3 and all(isinstance(t, peaks.FitResult) for t in r.total_results)
    assert r.total_I.shape == r.total_dI.shape == (3,) and np.isfinite(r.total_I).all()
    assert len(r.point_words) == 3
    assert 'ref' in r.total and len(r.total['each']) == 3


def test_the_fit_is_fitbenchs_converted(fit):
    """fit_elements is fitbench's fit_elements on the same series, then from_fitcore: the same numbers."""
    s, r = fit
    els = sorted(s['each'])
    fc = FE.fit_elements([s['each'][e] for e in els], s['total'],      # the default line model, rung 3 (#632); no
                         FE.ElementsOptions(line_options=OPT, shape=F.DEFAULT_SHAPE))   # beams, so no scatter held
    steps = {e: [np.nan if d is None else float(np.median(np.abs(np.diff(d[:, 0])))) for d in s['each'][e]]
             for e in els}
    want = F.from_fitcore(fc, els, steps, r.total)
    for e in els:
        assert np.array_equal(want.each[e]['I'], r.each[e]['I'], equal_nan=True)
    assert np.array_equal(want.combined['dI'], r.combined['dI'])


def test_options_may_be_the_bare_fit_options(es):
    e, _ = es
    s = _series(e)
    a = F.fit_elements({1: s['each'][1]}, s['total'], OPT)
    b = F.fit_elements({1: s['each'][1]}, s['total'], dict(options=OPT))
    assert np.array_equal(a.each[1]['area'], b.each[1]['area'])


def test_shifts_and_rate_are_recorded_not_used(fit):
    s, r = fit
    r2 = F.fit_elements(s['each'], s['total'], dict(options=OPT, shifts={1: np.zeros(3)}, rate={1: np.ones(3)}))
    for k in r.each:
        assert np.array_equal(r.each[k]['I'], r2.each[k]['I'], equal_nan=True)
    assert np.array_equal(r.combined['I'], r2.combined['I'])
    assert not any('recorded' in n for n in r.flags[1]['notes'])
    assert any('shifts_kev and rates are recorded' in n for n in r2.flags[1]['notes'])


# ---- from_fitcore on a hand-made fitbench result -----------------------------------------------------------------------

def _r(c, area, aerr, points=81, chi2=1.2, h=100.0):
    return peaks.FitResult([peaks.Peak(c, 0.001, 0.15, 0.002, h, 2.0, area, aerr)], np.array([3.0, -0.1]), 5.0, 0.5,
                           chi2, (4.5, 5.5), points, True, '')


def _hand(background='own', bg=0.0):
    """Elements 2 and 5 at two points; element 5 is absent at point 1. In 'held' each element's area_err has its own
    share of the background's error (extra) and the combined error has the correlated bg_err, as fitbench makes them."""
    stat = {2: (0.2, 0.25), 5: (0.3, None)}
    extra = {2: (0.05, 0.06), 5: (0.07, None)} if background == 'held' else {2: (0, 0), 5: (0, None)}
    err = {e: tuple(None if s is None else math.hypot(s, x) for s, x in zip(stat[e], extra[e])) for e in stat}
    total = [_r(5.000, 30.0, 0.5), _r(5.001, 31.0, 0.6)]
    each = [[_r(5.002, 10.0, err[2][0], chi2=1.1), _r(4.998, 11.0, err[2][1], chi2=1.3)],
            [_r(4.997, 20.0, err[5][0], chi2=0.9), None]]
    m = FE.METHOD + '; hand-made'
    combined = [dict(area=30.0, area_err=math.sqrt(0.2 ** 2 + 0.3 ** 2 + bg ** 2), bg_err=bg, method=m, n_elements=2,
                     centre_offsets_ev=[2.0, -3.0], excess_elements=0.1 + -0.1, excess_total=0.4),
                dict(area=11.0, area_err=math.sqrt(0.25 ** 2 + (bg / 2) ** 2), bg_err=bg / 2, method=m, n_elements=1,
                     centre_offsets_ev=[-3.0], excess_elements=0.3, excess_total=0.25)]
    flags = [[[], ['at its bound: fwhm']], [['pulled: the centre and width are mostly the pull\'s'], ['absent']]]
    return FE.ElementsFit(m, total, each, combined, flags, [[], ['not converged']], (5.0, 0.15), (4.5, 5.5),
                          FE.ElementsOptions(background=background), 'a note of fitbench\'s')


STEPS = {2: np.array([0.0100, 0.0100]), 5: np.array([0.0102, np.nan])}
SUM = dict(step=0.0101, each=[], j=0)


def test_from_fitcore_each_element_over_its_own_channel_width():
    fc = _hand()
    r = F.from_fitcore(fc, (2, 5), STEPS, SUM)
    assert r.method == fc.method and r.combined['method'] == fc.method
    assert np.allclose(r.each[2]['I'], [10.0 / 0.0100, 11.0 / 0.0100], rtol=1e-14)
    assert np.allclose(r.each[2]['dI'], [0.2 / 0.0100, 0.25 / 0.0100], rtol=1e-14)
    assert math.isclose(r.each[5]['I'][0], 20.0 / 0.0102, rel_tol=1e-14)        # element 5's own step, not 2's
    assert math.isclose(r.each[5]['dI'][0], 0.3 / 0.0102, rel_tol=1e-14)
    assert np.isnan(r.each[5]['I'][1]) and np.isnan(r.each[5]['dI'][1]) and r.each[5]['results'][1] is None
    assert r.each[2]['results'] == fc.each[0] and r.total_results == fc.total
    # the other numbers, from each FitResult
    assert r.each[2]['area'][0] == 10.0 and r.each[2]['centre'][0] == 5.002 and r.each[2]['chi2_dof'][1] == 1.3
    assert r.each[2]['fwhm'][0] == 0.15 and r.each[2]['height'][0] == 100.0 and r.each[2]['height_err'][0] == 2.0
    assert r.each[2]['area_err'][0] == 0.2
    assert math.isclose(r.each[2]['background'][0], 3.0 - 0.1 * (5.002 - 5.0) / 0.5)
    assert r.each[2]['dof'][0] == 81 - 5                                       # 'own': height, centre, FWHM, b0, b1
    assert np.isnan(r.each[5]['dof'][1])
    # the sum fitted free, the ratio's denominator: its area over the sum's step
    assert np.allclose(r.total_I, [30.0 / 0.0101, 31.0 / 0.0101]) and np.allclose(r.total_dI, [0.5 / 0.0101,
                                                                                            0.6 / 0.0101])
    assert r.total is SUM                                                     # the window's sum, unchanged


def test_from_fitcore_combined_is_the_elements_intensities_added():
    r = F.from_fitcore(_hand(), (2, 5), STEPS, SUM)
    assert math.isclose(r.combined['I'][0], 10.0 / 0.0100 + 20.0 / 0.0102, rel_tol=1e-14)
    assert math.isclose(r.combined['I'][1], 11.0 / 0.0100, rel_tol=1e-14)    # element 5 absent: the one present
    assert math.isclose(r.combined['dI'][0], math.hypot(0.2 / 0.0100, 0.3 / 0.0102), rel_tol=1e-14)
    assert math.isclose(r.combined['dI'][1], 0.25 / 0.0100, rel_tol=1e-14)


def test_from_fitcore_the_held_backgrounds_correlated_part():
    """'held': each element's own error carries its share of the background's (shown per element), the combined
    error its statistical parts in quadrature plus the correlated bg_err over the mean step, as fitbench's combined
    (which adds the elements' statistical errors, not the area_err that already holds their share)."""
    bg = 0.12
    fc = _hand('held', bg)
    r = F.from_fitcore(fc, (2, 5), STEPS, SUM)
    assert math.isclose(r.each[2]['dI'][0], math.hypot(0.2, 0.05) / 0.0100, rel_tol=1e-14)
    assert r.each[2]['dof'][0] == 81 - 3                                       # 'held': height, centre, FWHM
    mean = (0.0100 + 0.0102) / 2
    a2, a5 = math.hypot(0.2, 0.05), math.hypot(0.3, 0.07)
    share = (0.2 ** 2 + 0.3 ** 2) / (a2 ** 2 + a5 ** 2)                       # statistical part of the areas' errors
    want = math.sqrt(share * ((a2 / 0.0100) ** 2 + (a5 / 0.0102) ** 2) + (bg / mean) ** 2)
    assert math.isclose(r.combined['dI'][0], want, rel_tol=1e-12)
    # with one step for all, exactly fitbench's own combined error over that step
    one = {2: np.array([0.01, 0.01]), 5: np.array([0.01, np.nan])}
    r1 = F.from_fitcore(fc, (2, 5), one, SUM)
    assert math.isclose(r1.combined['dI'][0], fc.combined[0]['area_err'] / 0.01, rel_tol=1e-12)
    assert math.isclose(r1.combined['dI'][1], fc.combined[1]['area_err'] / 0.01, rel_tol=1e-12)
    assert r1.combined['dI'][0] > F.from_fitcore(_hand('held', 0.0), (2, 5), one, SUM).combined['dI'][0]
    assert F.from_fitcore(_hand('scale'), (2, 5), STEPS, SUM).each[2]['dof'][0] == 81 - 4


def test_from_fitcore_centre_offset_and_summing_cost():
    r = F.from_fitcore(_hand(), (2, 5), STEPS, SUM)
    assert np.allclose(r.flags[2]['centre_offset'], [5.002 - 5.000, 4.998 - 5.001])     # against the sum's free centre
    assert math.isclose(r.flags[5]['centre_offset'][0], 4.997 - 5.000) and np.isnan(r.flags[5]['centre_offset'][1])
    # gidder's reduced chi2 difference: the sum's excess minus the elements' (excess_total - excess_elements)
    for e in (2, 5):
        assert np.allclose(r.flags[e]['summing_cost'], [0.4 - 0.0, 0.25 - 0.3])


def test_from_fitcore_flags_words_and_notes():
    r = F.from_fitcore(_hand(), (2, 5), STEPS, SUM)
    assert r.flags[2]['words'] == [[], ['at its bound: fwhm']]
    assert r.flags[5]['words'][1] == ['absent'] and r.flags[5]['words'][0][0].startswith('pulled')
    assert r.point_words == [[], ['not converged']]
    for e in (2, 5):
        assert 'a note of fitbench\'s' in r.flags[e]['notes']
    assert any('at its bound' in n and '1 of 2' in n for n in r.flags[2]['notes'])
    assert any('absent' in n for n in r.flags[5]['notes']) and any('pulled' in n for n in r.flags[5]['notes'])


def test_from_fitcore_an_element_with_no_fit_at_all():
    fc = _hand()
    fc.each[1] = [None, None]
    fc.flags[1] = [['absent'], ['absent']]
    r = F.from_fitcore(fc, (2, 5), STEPS, SUM)
    assert np.isnan(r.each[5]['I']).all() and np.isnan(r.flags[5]['centre_offset']).all()
    assert np.allclose(r.combined['I'], [10.0 / 0.01, 11.0 / 0.01])


# ---- the dead-time factors --------------------------------------------------------------------------------------------

def test_dt_factors_nan_or_absent_are_one():
    spectra = {1: [np.zeros((3, 3)), None, np.zeros((3, 3))], 4: [np.zeros((3, 3))] * 3}
    got = F.dt_factors_of({1: [1.02, 1.5, np.nan], 4: [1.01, 1.03, 1.04]}, [1, 4], spectra, 3)
    assert got.shape == (2, 3)
    assert got.tolist() == [[1.02, 1.0, 1.0], [1.01, 1.03, 1.04]]          # absent (weight 0): 1; NaN: 1
    arr = F.dt_factors_of(np.array([[1.02, np.nan, 1.1], [1.0, 1.0, 1.0]]), [1, 4], spectra, 3)
    assert arr.tolist() == [[1.02, 1.0, 1.1], [1.0, 1.0, 1.0]]
    assert F.dt_factors_of(None, [1, 4], spectra, 3) is None
    assert F.dt_factors_of({4: [1.1, 1.1, 1.1]}, [1, 4], spectra, 3).tolist() == [[1.0] * 3, [1.1] * 3]


def test_a_nan_factor_does_not_poison_the_fit(es):
    e, _ = es
    s = _series(e)
    dt = {el: e.dt_factor[:, e.elements.index(el)].copy() for el in s['each']}
    dt[3][1] = np.nan                                       # absent there: NaN in the file's array
    dt[5][2] = np.nan
    r = F.fit_elements(s['each'], s['total'], dict(options=OPT, dt_factors=dt))
    assert np.isfinite(r.combined['I']).all() and np.isfinite(r.combined['dI']).all()
    assert np.isfinite(r.total_I).all()
    # the factors are used: they change the weights, so the numbers move a little
    r0 = F.fit_elements(s['each'], s['total'], dict(options=OPT))
    assert not np.array_equal(r.each[4]['dI'], r0.each[4]['dI'])


# ---- end to end on a 7-element scan with a known truth ----------------------------------------------------------------

@pytest.fixture(scope='module')
def seven(tmp_path_factory):
    import os
    path, truth = scan7.write(str(tmp_path_factory.mktemp('seven')), n=12, seed=3)
    es_ = E.read(os.path.join(os.path.dirname(path), 'vortex', '%s_1_mca' % scan7.NAME))
    s = F.series_of(es_, None, normalise='Monc', first_channel=0)
    o = peaks.FitOptions(x_range=scan7.WINDOW, centres=(scan7.LINE_KEV,), n_peaks=1)
    return s, truth, F.fit_elements(s['each'], s['total'], dict(options=o))


def test_end_to_end_combined_is_the_sum_within_its_error(seven):
    s, truth, r = seven
    sum_I = np.array([f.peaks[r.total['j']].area for f in r.total['each']]) / r.total['step']
    sum_dI = np.array([f.peaks[r.total['j']].area_err for f in r.total['each']]) / r.total['step']
    d = (r.combined['I'] - sum_I) / r.combined['dI']
    assert np.isfinite(d).all()
    assert np.mean(np.abs(d) < 1) >= 0.68 and np.all(np.abs(d) < 3), d           # the window's sum (fit_line_series)
    f = (r.combined['I'] - r.total_I) / r.combined['dI']
    assert np.all(np.abs(f) < 1), f                                                # the sum fitted the same way
    want = truth['area'].sum(axis=0) / truth['monitor']
    assert np.all(np.abs(r.combined['I'] - want) < 3 * r.combined['dI'])
    assert np.all(sum_dI > 0)


def test_end_to_end_each_ratio_is_its_share(seven):
    s, truth, r = seven
    for k, e in enumerate(sorted(r.each)):
        ratio = r.each[e]['I'] / r.total_I
        err = np.abs(ratio) * np.hypot(r.each[e]['dI'] / r.each[e]['I'], r.total_dI / r.total_I)
        assert np.all(np.abs(ratio - scan7.SHARES[k]) < 3 * err), (e, ratio)
        assert abs(np.mean(ratio) - scan7.SHARES[k]) < 0.01, (e, np.mean(ratio))
    shares = sum(r.each[e]['I'] for e in r.each) / r.total_I
    assert np.allclose(shares, 1.0, atol=0.02)                                     # the shares add to about 1


def test_end_to_end_centres_against_the_sums(seven):
    """Rung 1's centres (a Gaussian): the default tail rung's centre is its core's, which a tail fitted on the sum of
    elements drawn a few eV apart moves (fitcore.elements' docs: compare its areas, not its centres)."""
    s, truth, r0 = seven
    o = peaks.FitOptions(x_range=scan7.WINDOW, centres=(scan7.LINE_KEV,), n_peaks=1)
    r = F.fit_elements(s['each'], s['total'], dict(options=o, shape='gauss', scatter='none'))
    for k, e in enumerate(sorted(r.each)):
        off = r.flags[e]['centre_offset']
        sum_c = np.array([t.peaks[0].centre for t in r.total_results])
        assert np.allclose(off, r.each[e]['centre'] - sum_c)
        assert abs(np.median(off) - (scan7.SHIFTS_KEV[k] - np.median(scan7.SHIFTS_KEV))) < 0.004, (e, off)


# The elements' channel widths differ (#@CALIB's lin, up to 10 % apart), each offset to put the line at 5 keV: each
# element's I is its area over its own width, and the combined stays within its error of the sum (task 4b review)
LINS = np.array([0.0100, 0.0108, 0.0092, 0.0104, 0.0096, 0.0110, 0.0090])     # keV per channel


@pytest.fixture(scope='module')
def widths(tmp_path_factory):
    p = str(tmp_path_factory.mktemp('widths') / 'w_1_mca')
    me.write_mca_elements(p, npts=6, share=SHARE, calib_lins=LINS, calib_offsets=5.0 - 501 * LINS, seed=0)
    es_ = E.read(p)
    s = F.series_of(es_, None, normalise='Monc')
    return es_, F.fit_elements(s['each'], s['total'], dict(options=OPT))


def test_unequal_channel_widths_each_element_over_its_own(widths):
    es_, r = widths
    line = 400.0 * math.sqrt(2 * math.pi) * 4.0 * (1 + 0.5 * np.arange(6))     # the writer's line counts, share 1
    for k, e in enumerate(sorted(r.each)):
        assert np.allclose(r.each[e]['I'] * LINS[k], r.each[e]['area'], rtol=1e-9), e      # its own width
        truth = SHARE[k] * line / es_.monc
        pull = (r.each[e]['I'] - truth) / r.each[e]['dI']
        assert np.all(np.abs(pull) < 3), (e, pull)
        if abs(LINS[k] / LINS[0] - 1) >= 0.08:          # the first element's width instead: off at every point
            wrong = (r.each[e]['area'] / LINS[0] - truth) / r.each[e]['dI']
            assert np.all(np.abs(wrong) > 3), (e, wrong)


def test_unequal_channel_widths_combined_is_the_sum_within_its_error(widths):
    _es, r = widths
    sum_I = np.array([f.peaks[r.total['j']].area for f in r.total['each']]) / r.total['step']
    assert np.all(np.abs(r.combined['I'] - sum_I) < r.combined['dI'])          # the window's sum
    assert np.all(np.abs(r.combined['I'] - r.total_I) < r.combined['dI'])      # fitbench's free sum
    assert np.allclose(r.combined['I'], sum(r.each[e]['I'] for e in r.each), rtol=1e-12)


# ---- the job and the worker -----------------------------------------------------------------------------------------

def test_the_job_gives_the_same_result_and_reports_progress(fit):
    s, r = fit
    p = pg.Progress()
    j = procjob.fit_elements_job(p, s['each'], s['total'], dict(options=OPT))
    assert p.fraction == 1.0
    for k in r.each:
        assert np.array_equal(r.each[k]['I'], j.each[k]['I'], equal_nan=True)
    assert np.array_equal(r.combined['I'], j.combined['I']) and j.method == r.method


def test_the_job_stops_on_cancel(es):
    e, _ = es
    s = _series(e)
    p = pg.Progress()
    p.cancel()
    with pytest.raises(pg.Cancelled):
        procjob.fit_elements_job(p, s['each'], s['total'], dict(options=OPT))


def test_cancel_between_the_sum_and_fitbenchs_fit(es, monkeypatch):
    e, _ = es
    s = _series(e)
    p = pg.Progress()
    real = fluorescence.fit_line_series
    called = []
    monkeypatch.setattr(F.fluorescence, 'fit_line_series', lambda *a, **k: (p.cancel(), real(*a, **k))[1])
    monkeypatch.setattr(F.elements, 'fit_elements', lambda *a, **k: called.append(1))
    with pytest.raises(pg.Cancelled):
        F.fit_elements(s['each'], s['total'], dict(options=OPT), progress=p)
    assert called == []


def test_the_job_in_a_process(fit, es):
    """Through a worker process, the dead-time factors sent as the window sends them ({element: [f per point]}, NaN
    where the element is absent): the same numbers as in this process."""
    import pickle
    s, r0 = fit
    e, _ = es
    dt = {el: [float(v) for v in e.dt_factor[:, e.elements.index(el)]] for el in s['each']}
    assert np.isnan(dt[3][1])                               # element 3 is absent at point 1
    opts = dict(options=OPT, dt_factors=dt)
    r = F.fit_elements(s['each'], s['total'], opts)
    pickle.loads(pickle.dumps(r))
    pickle.loads(pickle.dumps(opts))
    procjob.stop()
    try:
        t = procjob.ProcessTask(procjob.fit_elements_job, (s['each'], s['total'], opts),
                                label='Fit elements', track=False)
        j = t.get(180)
    finally:
        procjob.stop()
    assert np.array_equal(r.combined['I'], j.combined['I']) and j.method == r.method
    assert np.array_equal(r.combined['dI'], j.combined['dI'])
    for k in r.each:
        assert np.array_equal(r.each[k]['dI'], j.each[k]['dI'], equal_nan=True)
    assert not np.array_equal(j.each[4]['dI'], r0.each[4]['dI'])       # the factors reached the worker
    assert all(isinstance(x, peaks.FitResult) for x in j.total_results)


def test_the_stand_ins_name_is_gone_from_the_code():
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    hits = []
    for folder in ('.', 'lss_core', 'ngui', 'views', 'lss_toolbox'):
        base = os.path.join(root, folder)
        if not os.path.isdir(base):
            continue
        for name in os.listdir(base):
            if name.endswith(('.py', '.ui', '.json', '.yaml')):
                with open(os.path.join(base, name), encoding='utf-8', errors='replace') as f:
                    if GONE in f.read():
                        hits.append(os.path.join(folder, name))
    assert hits == []


def test_a_sum_result_given_is_kept_and_the_sum_not_fitted_again(fit, monkeypatch):
    """Fit lines fits and draws the sum first, then passes its result (owner, 2026-12-10): only fitbench's stage
    runs, and the elements are the same as with the sum fitted here."""
    s, r = fit
    tres = r.total

    def no(*a, **k):
        raise AssertionError('the sum was fitted again')
    monkeypatch.setattr(fluorescence, 'fit_line_series', no)
    r2 = F.fit_elements(s['each'], s['total'], dict(options=OPT), sum_result=tres)
    assert r2.total is tres
    for e in r.each:
        assert np.array_equal(r.each[e]['I'], r2.each[e]['I'], equal_nan=True)
    assert np.array_equal(r.combined['I'], r2.combined['I'], equal_nan=True)
    assert np.array_equal(r.total_I, r2.total_I, equal_nan=True)


# ---- the preset's elements extras (#636, the MCA fit options as presets) ----------------------------------------------

def _capture_options(monkeypatch):
    seen = []
    real = FE.fit_elements

    def spy(lists, total, eo, *a, **k):
        seen.append(eo)
        return real(lists, total, eo, *a, **k)
    monkeypatch.setattr(FE, 'fit_elements', spy)
    return seen


def test_elements_extra_reaches_elements_options(fit, monkeypatch):
    s, r = fit
    seen = _capture_options(monkeypatch)
    extra = dict(background='scale', prior_kev=(0.02, 0.02), fwhm_bounds=(0.04, 0.4))
    F.fit_elements(s['each'], s['total'], dict(options=OPT, **extra), sum_result=r.total)
    assert seen[0].background == 'scale'
    assert tuple(seen[0].prior_kev) == (0.02, 0.02)
    assert tuple(seen[0].fwhm_bounds) == (0.04, 0.4)


def test_absent_extras_leave_fitcores_defaults(fit, monkeypatch):
    s, r = fit
    seen = _capture_options(monkeypatch)
    F.fit_elements(s['each'], s['total'], dict(options=OPT), sum_result=r.total)
    d = FE.ElementsOptions()
    assert (seen[0].background, tuple(seen[0].prior_kev), tuple(seen[0].fwhm_bounds)) == (
        d.background, tuple(d.prior_kev), tuple(d.fwhm_bounds))


def test_default_extras_change_nothing(fit):
    """The default preset's extras, with #773's tail law taken out, are the reader's per-element default since #640
    (rung 3 + 4): bit for bit. With it (the default since the owner's answer of 2026-12-19) each element's tail
    length is pulled toward its law, and the notes say so."""
    from lss_core import mcapresets
    s, r = fit
    a = F.fit_elements(s['each'], s['total'], dict(options=OPT), sum_result=r.total)
    b = F.fit_elements(s['each'], s['total'], dict(options=OPT, **_preset(mcapresets.DEFAULT, **NO_LAW)),
                       sum_result=r.total)
    for e in a.each:
        for k in ('area', 'area_err', 'centre'):
            assert np.array_equal(a.each[e][k], b.each[e][k], equal_nan=True)
    assert np.array_equal(a.combined['I'], b.combined['I'], equal_nan=True)
    assert a.method == b.method
    c = F.fit_elements(s['each'], s['total'], dict(options=OPT, **_preset(mcapresets.DEFAULT)), sum_result=r.total)
    assert not np.array_equal(c.combined['I'], a.combined['I'], equal_nan=True)
    assert any('shape pull: toward each law' in n for n in c.flags[1]['notes']), c.flags[1]['notes']


def test_the_rung_1_preset_asks_for_a_gaussian(fit, monkeypatch):
    from lss_core import mcapresets
    s, r = fit
    seen = _capture_options(monkeypatch)
    extra = mcapresets.to_legacy(mcapresets.built_in('gauss'))[2]
    g = F.fit_elements(s['each'], s['total'], dict(options=OPT, **extra), sum_result=r.total)
    assert (seen[0].shape, seen[0].scatter) == ('gauss', 'none')
    assert FE.LINE_SHAPES['tail'] not in g.method and '; line:' not in g.method          # rung 1: no shape terms
    d = F.fit_elements(s['each'], s['total'], dict(options=OPT), sum_result=r.total)
    assert FE.LINE_SHAPES['tail'] in d.method                                            # the default: rung 3


# ---- the line model (#632, the ladder of line models; the owner, 2026-12-13: rung 3 + 4 by default). Zn K from the
# line table (its edge 9.6586 keV, Ka1 8.6389 keV) is only a worked case: no scan is read.
ZN_KA1, ZN_EDGE = 8.6389, 9.6586


def test_the_default_line_model_is_rung_3_with_4():
    assert (F.DEFAULT_SHAPE, F.DEFAULT_SCATTER) == ('tail', 'model')


def test_an_edge_scan_holds_the_scatter_with_the_family_beside_it():
    beams = np.linspace(ZN_EDGE - 0.15, ZN_EDGE + 0.4, 12)
    shape, scatter, b, edge, lines, notes = F.line_model('tail', 'model', beams, ZN_KA1)
    assert (shape, scatter, notes) == ('tail', 'model', [])
    assert np.array_equal(b, beams) and edge == ZN_EDGE
    assert len(lines) == 1 and lines[0][0] == ZN_EDGE
    keV = [e for e, _ in lines[0][1]]
    assert any(abs(e - ZN_KA1) < 1e-6 for e in keV) and any(abs(e - 9.572) < 1e-6 for e in keV)    # Ka1 and Kb1


def test_the_family_is_the_edge_the_scan_crosses_with_its_line_in_the_window():
    """The real EXAFS scans' window is not centred on the line, so the family comes from the edge the beam crosses
    whose main line is inside the window, not from the window's middle."""
    beams = np.linspace(ZN_EDGE - 0.15, ZN_EDGE + 0.4, 12)
    assert F.edge_crossed(beams, None, (8.3, 9.2))[0] == 'Zn K'               # the middle, 8.75, is 0.11 keV off Ka1
    out = F.line_model('tail', 'model', beams, None, (8.3, 9.2))
    assert out[1] == 'model' and out[3] == ZN_EDGE
    assert F.edge_crossed(beams, None, (7.0, 7.5)) is None                     # Ka1 outside the window
    assert F.edge_crossed(beams[beams > ZN_EDGE], ZN_KA1) is None              # no point below the edge
    assert F.edge_crossed(np.linspace(ZN_EDGE - 0.02, ZN_EDGE + 0.4, 9), ZN_KA1) is None   # none 30 eV below it


def test_a_lanthanide_l3_edge_scan_holds_the_scatter_with_its_l3_lines_beside_it():
    """#548: a lanthanide L3 edge the EXAFS view knows (Nd here, from ``exafs._MORE_L3``) has family rows between
    its L3 and L1 edges, so the scatter is held with the family's lines beside it, its L3-M1 line (under the
    escape's path on real scans) among them, and no note. Before, the table had no Nd and the note said so."""
    from lss_core import exafs
    edge, la1 = exafs.edge_table()['Nd L']
    beams = np.linspace(edge - 0.15, edge + 0.4, 12)             # up to 6.608 keV: below Nd's L2 edge (6.72 keV)
    shape, scatter, b, e, lines, notes = F.line_model('tail', 'model', beams, la1)
    assert (scatter, e, notes) == ('model', edge, [])
    keV = [x for x, _ in lines[0][1]]
    assert any(abs(x - la1) < 1e-4 for x in keV)
    assert any(abs(x - 4.6326) < 1e-4 for x in keV)                # L3-M1
    assert not any(abs(x - 5.7216) < 1e-4 for x in keV)            # L2-M4 (Lβ1): the beam stays below L2


def test_a_family_the_line_table_lacks_lines_for_is_held_without_them(monkeypatch):
    """An edge the EXAFS view knows (exafs.edge_table) with no family rows: the scatter is held, its family's other
    lines are not given, and a note says what that costs. The family here is made up."""
    from lss_core import exafs
    table = dict(exafs.edge_table(), **{'Xx L': (4.5, 3.9)})
    monkeypatch.setattr(exafs, 'edge_table', lambda: table)
    beams = np.linspace(4.3, 4.9, 10)
    shape, scatter, b, edge, lines, notes = F.line_model('tail', 'model', beams, 3.9, (3.6, 4.2))
    assert (scatter, edge, lines) == ('model', 4.5, None)
    assert len(notes) == 1 and "Xx L family's own other lines are not in the line table" in notes[0]


@pytest.mark.parametrize('beams,centre,why', [
    (None, ZN_KA1, 'no beam energy for every point'),
    ([9.5, np.nan, 9.9], ZN_KA1, 'no beam energy for every point'),
    ([9.5, 9.9], None, 'no line or window is asked for'),
    ([9.5, 9.9], 4.1, 'crosses no edge of the line table'),      # no main line within 0.4 keV of 4.1
    (np.full(5, 10.0), ZN_KA1, 'no point of the scan is below the Zn K edge'),
], ids=['no-beams', 'a-beam-missing', 'no-centre', 'no-family', 'fixed-beam-above-the-edge'])
def test_without_what_it_needs_the_scatter_is_not_held_and_a_note_says_why(beams, centre, why):
    shape, scatter, b, edge, lines, notes = F.line_model('tail', 'model', beams, centre)
    assert (shape, scatter, b, edge, lines) == ('tail', 'none', None, None, None)
    assert len(notes) == 1 and why in notes[0] and 'rung 3' in notes[0]


def test_rung_1_asks_for_nothing():
    assert F.line_model('gauss', 'none', None, None) == ('gauss', 'none', None, None, None, [])


def test_the_centre_is_the_line_asked_for_else_the_window_middle():
    assert F.centre_of(peaks.FitOptions(x_range=(8.4, 8.9), centres=(8.6389,))) == 8.6389
    assert F.centre_of(peaks.FitOptions(x_range=(8.4, 8.9))) == pytest.approx(8.65)
    assert F.centre_of(peaks.FitOptions()) is None and F.centre_of(None) is None


def test_fit_elements_passes_the_line_model_to_fitbench(monkeypatch, fit):
    """The window's path (mcaelements_fit.fit_elements, as procjob runs it) gives fitbench the shape, the scatter, the
    beams, the edge and the family's lines; the defaults where the options name none."""
    s, r = fit
    seen = []

    def spy(spectra, total, eo, progress=None):
        seen.append(eo)
        raise RuntimeError('stop here')
    monkeypatch.setattr(F.elements, 'fit_elements', spy)
    beams = np.linspace(ZN_EDGE - 0.1, ZN_EDGE + 0.3, len(s['total']))
    o = peaks.FitOptions(x_range=(8.4, 8.9), centres=(ZN_KA1,), n_peaks=1)
    out = F.fit_elements(s['each'], s['total'], dict(options=o, beams=beams), sum_result=r.total)
    assert out.failed and 'stop here' in out.failed
    eo = seen[0]
    assert (eo.shape, eo.scatter, eo.edge_kev) == ('tail', 'model', ZN_EDGE)
    assert np.array_equal(eo.beam_kev, beams) and eo.scatter_lines[0][0] == ZN_EDGE
    F.fit_elements(s['each'], s['total'], dict(options=o, beams=beams, shape='gauss', scatter='none'),
                   sum_result=r.total)
    assert (seen[1].shape, seen[1].scatter, seen[1].beam_kev) == ('gauss', 'none', None)


def test_without_beams_the_notes_say_the_scatter_is_not_held(fit):
    s, r = fit
    assert r.method and any('the scatter peak is not held under the line (no beam energy' in n
                            for n in r.flags[1]['notes'])


def test_the_stage_label_says_a_held_scatter_takes_about_half_a_minute():
    # gidder on #636: with the scatter peak held, fitbench's stage took ~50 s; xrf-fitbench #56 (the scatter's fits
    # made faster with the same numbers, and the progress passed in) brought it to about half a minute
    assert F.stage_label('model') == 'Fitting the elements (about half a minute)'
    assert F.stage_label('none') == 'Fitting the elements'


def _watch_steps(monkeypatch, on_step=None):
    """Record (the stage's text, whether its root is the caller's Progress, the root's fraction) at every step."""
    seen = []
    real = pg.Progress.step

    def step(self, n=1, text=None):
        root = self
        while root._parent is not None:
            root = root._parent
        if on_step is not None:
            on_step(self, root)
        real(self, n, text)
        seen.append((self._text, root, root.fraction))
    monkeypatch.setattr(pg.Progress, 'step', step)
    return seen


def test_fitbenchs_stage_steps_the_callers_bar(fit, monkeypatch):
    """Since xrf-fitbench #56 fitcore's fit_elements takes the progress: the window's bar moves inside fitbench's
    stage (the second half of the job), not only at its ends."""
    s, _ = fit
    seen = _watch_steps(monkeypatch)
    p = pg.Progress()
    F.fit_elements(s['each'], s['total'], dict(options=OPT), progress=p)
    inside = [f for t, root, f in seen if t == 'each point']
    assert inside and all(root is p for t, root, f in seen if t == 'each point')
    assert all(0.5 <= f < 1.0 for f in inside) and len(set(inside)) == len(inside)
    assert p.fraction == 1.0


def test_a_cancel_inside_fitbenchs_stage_stops_it(fit, monkeypatch):
    """A Cancel while fitbench fits the points stops the job there (before #56 fitbench ran to its end)."""
    s, _ = fit
    p = pg.Progress()
    _watch_steps(monkeypatch, on_step=lambda st, root: p.cancel() if st._text == 'each point' else None)
    called = []
    real = F.from_fitcore
    monkeypatch.setattr(F, 'from_fitcore', lambda *a, **k: (called.append(1), real(*a, **k))[1])
    with pytest.raises(pg.Cancelled):
        F.fit_elements(s['each'], s['total'], dict(options=OPT), progress=p)
    assert called == []


# ---- the preset through fitcore.presets.to_options (#636; the plan "presets on fitcore", task 1) ---------------------

def _spy_stop(monkeypatch):
    """Capture the ElementsOptions fitbench is given, and stop there (the fit's result is not needed)."""
    seen = []

    def spy(spectra, total, eo, progress=None):
        seen.append(eo)
        raise RuntimeError('stop here')
    monkeypatch.setattr(F.elements, 'fit_elements', spy)
    return seen


def _differs(a, b, but=()):
    """The first field in which two ElementsOptions differ (numpy arrays by value), or None; ``but``: fields left
    out."""
    import dataclasses
    for f in dataclasses.fields(a):
        if f.name in but:
            continue
        x, y = getattr(a, f.name), getattr(b, f.name)
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            if x is None or y is None or not np.array_equal(x, y):
                return f.name
        elif x != y:
            return f.name
    return None


def _preset(pid, **change):
    from lss_core import mcapresets
    p = mcapresets.built_in(pid)
    for path, v in change.items():
        sec, *keys = path.split('__')
        d = p[sec]
        for k in keys[:-1]:
            d = d[k]
        d[keys[-1]] = v
    return mcapresets.to_legacy(p)[2]


#: the tail's law, the default since the owner's answer of 2026-12-19 (#773), as the engine takes it; and the preset's
#: rows that take it out again (the tail as #640's default held it)
LAW = dict(shape_free=('tail_kev',), shape_pull={'tail_kev': 0.010}, shape_pull_target='law')
NO_LAW = dict(line__free_length=False, line__pull_length_ev=0.0, line__pull_target='held')


def test_the_default_preset_gives_the_options_the_reader_built_before(fit, monkeypatch):
    """The default preset through to_options is, field by field, the ElementsOptions the reader built from #640's
    extras (shape 'tail', scatter 'model' and the default background, pulls and bounds), but for the tail's length,
    freed and pulled 10 eV toward each series' own law (#773, the owner's answer of 2026-12-19), and for the family's
    lines: since the owner's choice of 2026-12-19 (#739 (c), card s99) every built-in asks for them, 'window' with
    free ratios, placed where the beams let the family be guessed (here Zn K), and passes the beams for them alone
    where no scatter is held. On a scan crossing the Zn K edge, where the scatter is held, and with no beams, where it
    is not."""
    s, r = fit
    seen = _spy_stop(monkeypatch)
    o = peaks.FitOptions(x_range=(8.4, 8.9), centres=(ZN_KA1,), n_peaks=1)
    beams = np.linspace(ZN_EDGE - 0.1, ZN_EDGE + 0.3, len(s['total']))
    old = dict(shape='tail', scatter='model', background='own', prior_kev=(0.015, 0.015), fwhm_bounds=(0.03, 0.5))
    dt = {e: [1.0, 1.01, 1.02] for e in s['each']}
    assert list(_preset('tail-scatter')) == ['preset']       # the extras' shape since #636's move (fails on the old)
    family = ('family_lines', 'family', 'family_ratios')
    for b in (beams, None):
        for extra in (old, _preset('tail-scatter')):
            F.fit_elements(s['each'], s['total'], dict(options=o, beams=b, dt_factors=dt, strip_escapes=True, **extra),
                           sum_result=r.total)
        assert {k: getattr(seen[-1], k) for k in LAW} == LAW
        assert _differs(dataclasses.replace(seen[-2], **LAW), seen[-1], but=family) is None, \
            _differs(dataclasses.replace(seen[-2], **LAW), seen[-1], but=family)
        assert (seen[-2].family_lines, seen[-2].family, seen[-2].family_ratios) == ('none', None, 'table')
        placed = b is not None                  # with no beams there is no family to place
        assert (seen[-1].family_lines, seen[-1].family_ratios) == ('window' if placed else 'none', 'free')
        assert seen[-1].family == ('Zn K' if placed else None)
    assert seen[0].scatter == 'model' and seen[2].scatter == 'none'
    for extra in (dict(shape='gauss', scatter='none'), _preset('gauss')):        # rung 1 too
        F.fit_elements(s['each'], s['total'], dict(options=o, beams=beams, **extra), sum_result=r.total)
    assert _differs(seen[-2], seen[-1], but=family + ('beam_kev',)) is None
    assert seen[-2].beam_kev is None and np.array_equal(seen[-1].beam_kev, beams)      # for the family alone
    assert seen[-1].scatter == 'none' and seen[-1].edge_kev is None and seen[-1].family_lines == 'window'


def test_a_free_tail_a_tail_without_its_step_and_one_scatter_part_reach_fitcore(fit, monkeypatch):
    """(c) of the plan: the parts left out before reach fitcore as asked (as coded before: each was fitted as
    today's, with "(left out: ...)")."""
    s, r = fit
    seen = _spy_stop(monkeypatch)
    o = peaks.FitOptions(x_range=(8.4, 8.9), centres=(ZN_KA1,), n_peaks=1)
    beams = np.linspace(ZN_EDGE - 0.1, ZN_EDGE + 0.3, len(s['total']))

    def run(extra, b=beams):
        F.fit_elements(s['each'], s['total'], dict(options=o, beams=b, **extra), sum_result=r.total)
        return seen[-1]
    eo = run(_preset('tail', line__tail__held=False))
    assert (eo.shape, eo.shape_free) == ('tail', ('tail', 'tail_kev'))
    eo = run(_preset('tail', line__step__on=False))
    assert (eo.shape, eo.shape_free) == ('gtail', ('tail_kev',))       # #773: the built-in frees the tail's length
    eo = run(_preset('gauss-step', line__step__held=False))
    assert (eo.shape, eo.shape_free) == ('gstep', ('step',))
    eo = run(_preset('tail-scatter', background__scatter__compton=False))
    assert (eo.scatter, eo.scatter_parts, eo.edge_kev) == ('model', ('elastic',), ZN_EDGE)
    eo = run(_preset('tail-scatter', background__scatter__other_lines='none'))
    assert eo.scatter == 'model' and eo.scatter_lines is None
    eo = run(_preset('gauss', background__terms=['constant', 'curvature']))
    assert eo.terms == ('constant', 'curvature')
    eo = run(_preset('gauss', background__source='held', line__pull_fwhm_ev=0.0))
    assert eo.background == 'held' and eo.prior_kev == (0.015, math.inf)
    eo = run(_preset('tail-scatter-rate'), b=beams)             # no law named: held without the rate blur
    assert eo.scatter == 'model' and eo.rate_law is None


def test_with_a_preset_and_no_beams_the_notes_say_the_scatter_is_not_held(fit):
    """(d): the reader's gate (line_model) holds no scatter without beams, and says so once, as before."""
    s, r = fit
    for extra in (_preset('tail-scatter'), _preset('tail-scatter', **NO_LAW)):
        out = F.fit_elements(s['each'], s['total'], dict(options=OPT, **extra), sum_result=r.total)
        notes = out.flags[1]['notes']
        assert sum('the scatter peak is not held under the line (no beam energy' in n for n in notes) == 1
        assert not any(n.startswith('the scatter:') for n in notes)   # fitcore's words the gate already said
    assert notes == r.flags[1]['notes']             # without #773's law: the notes of the fit with no preset


def test_a_scan_crossing_no_edge_holds_no_scatter_whatever_the_preset(fit, monkeypatch):
    """Rule 16: the reader holds the scatter only on scans that cross an edge (line_model). fitcore alone would
    hold it on a fixed beam above the edge, from the series' points above the line; the gate stays in front."""
    s, r = fit
    seen = _spy_stop(monkeypatch)
    o = peaks.FitOptions(x_range=(8.4, 8.9), centres=(ZN_KA1,), n_peaks=1)
    F.fit_elements(s['each'], s['total'], dict(options=o, beams=np.full(len(s['total']), 10.0),
                                               **_preset('tail-scatter')), sum_result=r.total)
    # the beams pass for the family's lines alone (every built-in's since #739 (c)); none with the family off
    assert (seen[0].scatter, seen[0].edge_kev, seen[0].family_lines) == ('none', None, 'window')
    assert np.array_equal(seen[0].beam_kev, np.full(len(s['total']), 10.0))
    F.fit_elements(s['each'], s['total'], dict(options=o, beams=np.full(len(s['total']), 10.0),
                                               **_preset('tail-scatter', family__mode='none')),
                   sum_result=r.total)
    assert (seen[-1].scatter, seen[-1].beam_kev, seen[-1].edge_kev) == ('none', None, None)
    eo, notes = F.preset_options(_preset('tail-scatter')['preset'], o, np.full(3, 10.0), 'strip')
    assert eo.scatter == 'none' and len(notes) == 1 and 'no point of the scan is below the Zn K edge' in notes[0]


def test_the_rung_names_a_tail_without_its_step():
    assert F.RUNG['gtail'] == '3'
    notes = F.line_model('gtail', 'model', None, ZN_KA1)[5]
    assert 'as rung 3 of the ladder' in notes[0]
    assert F.stage_label('model_rate') == F.stage_label('model')
