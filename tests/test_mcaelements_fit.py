"""lss_core.mcaelements_fit (#570 task 2): the stand-in fit_elements (heights summed), on synthetic seven-element files
(Task 1's writer, written under tmp_path), and its job in the worker. The series are made the way the window makes
one spectrum's (fluorescence.normalise_spectrum, as mainwindow.updateMcaPlotData calls it)."""
import math

import numpy as np
import pytest

from synthetic import mca_elements as me
from lss_core import mcaelements as E
from lss_core import mcaelements_fit as F
from lss_core import procjob
from lss_core import progress as pg
from lss_core.fitcore import fluorescence, peaks
from lss_core.fitcore.fluorescence import combine_channels
from lss_core.mcafiles import read_mca

SHARE = [1.0, 0.9, 1.1, 1.3, 0.8, 1.0, 0.7]
OPT = peaks.FitOptions(x_range=(4.6, 5.4))


@pytest.fixture(scope='module')
def es(tmp_path_factory):
    p = str(tmp_path_factory.mktemp('el') / 'a_1_mca')
    me.write_mca_elements(p, npts=3, share=SHARE, dt_factors=[1.0, 1.004, 1.012, 1.026, 1.0, 1.001, 1.02],
                          missing=((1, 3),))
    return E.read(p), p


def _series(es_):
    return F.series_of(es_, None, normalise='Monc')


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


@pytest.fixture(scope='module')
def fit(es):
    e, _ = es
    s = _series(e)
    return s, F.fit_elements(s['each'], s['total'], dict(options=OPT))


def test_every_field_is_there(fit):
    s, r = fit
    assert r.method == 'stand-in: line areas summed' and r.combined['method'] == r.method
    assert sorted(r.each) == [1, 2, 3, 4, 5, 6, 7] and sorted(r.flags) == sorted(r.each)
    for e, d in r.each.items():
        for k in ('centre', 'fwhm', 'height', 'height_err', 'area', 'area_err', 'chi2_dof', 'dof', 'background'):
            assert d[k].shape == (3,), (e, k)
    assert np.isfinite(r.each[1]['height']).all() and (r.each[1]['height'] > 0).all()
    assert abs(r.each[1]['centre'][0] - 5.0) < 0.02
    assert np.isnan(r.each[3]['height'][1]) and np.isfinite(r.each[3]['height'][0])      # absent point: NaN
    assert r.combined['I'].shape == r.combined['dI'].shape == (3,)
    for e, f in r.flags.items():
        assert f['centre_offset'].shape == f['summing_cost'].shape == (3,) and isinstance(f['notes'], list)
    assert 'ref' in r.total and len(r.total['each']) == 3


def test_total_is_fit_line_series_on_the_sum_to_the_bit(fit):
    s, r = fit
    want = fluorescence.fit_line_series(s['total'], OPT)
    assert [f.peaks[want['j']].area for f in r.total['each']] == [f.peaks[want['j']].area for f in want['each']]
    assert r.total['ref'].peaks[0].centre == want['ref'].peaks[0].centre
    assert [f.area for f in r.total['xeray']] == [f.area for f in want['xeray']]


def test_combined_is_the_elements_added(fit):
    s, r = fit
    step = r.total['step']
    es_ = sorted(r.each)
    area = np.array([[r.each[e]['area'][p] for e in es_] for p in range(3)])
    aerr = np.array([[r.each[e]['area_err'][p] for e in es_] for p in range(3)])
    assert np.isfinite(area).sum(axis=1).tolist() == [7, 6, 7]
    assert np.allclose(r.combined['I'], np.nansum(area, axis=1) / step, rtol=1e-12)
    assert np.allclose(r.combined['dI'], np.sqrt(np.nansum(aerr ** 2, axis=1)) / step, rtol=1e-12)


def test_flags_hold_the_two_numbers(fit):
    s, r = fit
    es_ = sorted(r.each)
    area = np.array([r.each[e]['area'] for e in es_])
    cen = np.array([r.each[e]['centre'] for e in es_])
    w = np.where(np.isfinite(area), np.clip(area, 0, None), 0.0)
    mean = (w * np.nan_to_num(cen)).sum(0) / w.sum(0)
    for k, e in enumerate(es_):
        off = r.flags[e]['centre_offset']
        ok = np.isfinite(cen[k])
        assert np.allclose(off[ok], (cen[k] - mean)[ok])
    assert np.isnan(r.flags[3]['centre_offset'][1])
    tot = r.total['each']
    for p in range(3):
        n = tot[p].points - len(tot[p].background) - len(tot[p].peaks)
        e_sum = sum(r.each[e]['dof'][p] * (r.each[e]['chi2_dof'][p] - 1.0)
                    for e in es_ if np.isfinite(r.each[e]['dof'][p]))
        want = n * (tot[p].chi2_dof - 1.0) - e_sum
        for e in es_:
            assert math.isclose(r.flags[e]['summing_cost'][p], want, rel_tol=1e-9, abs_tol=1e-9)


def test_shifts_and_rate_change_nothing_and_are_noted(fit):
    s, r = fit
    r2 = F.fit_elements(s['each'], s['total'], dict(options=OPT, method='shift', shifts={1: np.zeros(3)},
                                                    rate={1: np.ones(3)}))
    for k in r.each:
        for q in r.each[k]:
            if q == 'results':          # the kept FitResults: the same fits (#570 task 4)
                assert [x.chi2_dof if x else None for x in r.each[k][q]] == [x.chi2_dof if x else None for x in r2.each[k][q]]
                continue
            assert np.array_equal(r.each[k][q], r2.each[k][q], equal_nan=True)
    assert np.array_equal(r.combined['I'], r2.combined['I'])
    assert all('ignored' not in n for n in r.flags[1]['notes'])
    for el in r2.flags:
        text = ' '.join(r2.flags[el]['notes'])
        assert 'method' in text and 'shifts' in text and 'rate' in text and 'ignored' in text


def test_options_may_be_the_bare_fit_options(es):
    e, _ = es
    s = _series(e)
    a = F.fit_elements({1: s['each'][1]}, s['total'], OPT)
    b = F.fit_elements({1: s['each'][1]}, s['total'], dict(options=OPT))
    assert np.array_equal(a.each[1]['area'], b.each[1]['area'])


def test_the_job_gives_the_same_result_and_reports_progress(fit):
    s, r = fit
    p = pg.Progress()
    j = procjob.fit_elements_job(p, s['each'], s['total'], dict(options=OPT))
    assert p.fraction == 1.0
    for k in r.each:
        assert np.array_equal(r.each[k]['area'], j.each[k]['area'], equal_nan=True)
    assert np.array_equal(r.combined['I'], j.combined['I'])


def test_the_job_stops_on_cancel(es):
    e, _ = es
    s = _series(e)
    p = pg.Progress()
    p.cancel()
    with pytest.raises(pg.Cancelled):
        procjob.fit_elements_job(p, s['each'], s['total'], dict(options=OPT))


def test_the_job_in_a_process(fit):
    s, r = fit
    procjob.stop()
    try:
        t = procjob.ProcessTask(procjob.fit_elements_job, (s['each'], s['total'], dict(options=OPT)),
                                label='Fit elements', track=False)
        j = t.get(180)
    finally:
        procjob.stop()
    assert np.array_equal(r.combined['I'], j.combined['I']) and j.method == r.method
