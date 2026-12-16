"""lss_core.fitcore.elements.fit_elements (xrf-fitbench#50, #570): the 7-element sum fitted with nothing held,
then each element started from it, nothing held (the owner, 2026-12-10). Synthetic spectra with a known truth."""
import math

import numpy as np
import pytest

from lss_core.fitcore import elements
from lss_core.fitcore.elements import ElementsOptions, fit_elements
from lss_core.fitcore import peaks

X = np.round(np.arange(4.500, 5.5001, 0.010), 4)
SHIFTS = np.array([-5.0, 3.0, 6.0, 0.0, -4.0, -2.0, 4.0]) * 1e-3      # keV, each element's line from the mean
WIDTHS = np.array([0.166, 0.158, 0.161, 0.168, 0.160, 0.163, 0.157])   # keV FWHM
SHARES = np.array([0.18, 0.12, 0.10, 0.16, 0.16, 0.12, 0.16])
CENTRE = 5.0
MONITOR = 1e5
G = 4 * math.log(2)


def gauss(x, c, w):
    return np.exp(-G * (x - c) ** 2 / w ** 2)


def series(n=30, seed=1, area=20000.0, background=(40.0, -10.0), line=True):
    """n points; at point k the line's area (counts, all elements) rises from 0.3 to 1.3 of ``area``. Returns
    (spectra [element][point] of (N, 3) energy/value/sigma, total [point], true areas per point in value units,
    true areas per element and point)."""
    rng = np.random.default_rng(seed)
    u = (X - X.mean()) / (X.max() - X.mean())
    spectra = [[] for _ in SHARES]
    total, truth, truth_el = [], [], np.zeros((len(SHARES), n))
    for k in range(n):
        a = area * (0.3 + k / n) if line else 0.0
        ys, vs = 0.0, 0.0
        for e, (sh, dc, w) in enumerate(zip(SHARES, SHIFTS, WIDTHS)):
            h = sh * a / (w * math.sqrt(math.pi / G)) * 0.010        # counts per 10 eV channel at the top
            mu = h * gauss(X, CENTRE + dc, w) + sh * (background[0] + background[1] * u)
            c = rng.poisson(mu).astype(float)
            y, s = c / MONITOR, np.sqrt(np.maximum(c, 1.0)) / MONITOR
            spectra[e].append(np.column_stack([X, y, s]))
            truth_el[e, k] = h * w * math.sqrt(math.pi / G) / MONITOR
            ys, vs = ys + y, vs + s ** 2
        total.append(np.column_stack([X, ys, np.sqrt(vs)]))
        truth.append(truth_el[:, k].sum())
    return spectra, total, np.array(truth), truth_el


OPT = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1, x_range=(4.5, 5.5),
                       centres=(CENTRE,))


def run(**kw):
    sp, tot, truth, truth_el = series(**{k: kw.pop(k) for k in list(kw) if k in ('n', 'seed', 'area', 'line')})
    res = fit_elements(sp, tot, ElementsOptions(line_options=OPT, **kw))
    return res, truth, truth_el


def test_every_part_is_there():
    res, truth, _ = run(n=6)
    assert len(res.total) == 6 and len(res.each) == 7 and all(len(e) == 6 for e in res.each)
    assert len(res.combined) == 6 and len(res.flags) == 7 and len(res.point_flags) == 6
    for c in res.combined:
        assert set(('area', 'area_err', 'method')) <= set(c)
        assert 'background: own' in c['method']
    for r in res.total + [r for e in res.each for r in e]:
        assert r.ok and len(r.peaks) == 1 and np.isfinite(r.peaks[0].area) and r.peaks[0].area_err > 0


def test_the_sum_free_reads_the_truth():
    res, truth, _ = run(n=30)
    a = np.array([r.peaks[0].area for r in res.total])
    e = np.array([r.peaks[0].area_err for r in res.total])
    pull = (a - truth) / e
    assert abs(pull.mean()) < 3 / math.sqrt(len(pull)) + 0.25
    assert 0.6 < pull.std() < 1.5
    # nothing held: the sum's width is the blend of 7 shifted lines, wider than their mean
    assert np.median([r.peaks[0].fwhm for r in res.total]) > WIDTHS.mean()


def test_each_element_finds_its_own_line():
    res, _, truth_el = run(n=20)
    for e in range(7):
        c = np.array([r.peaks[0].centre for r in res.each[e]])
        ce = np.array([r.peaks[0].centre_err for r in res.each[e]])
        w = np.array([r.peaks[0].fwhm for r in res.each[e]])
        assert abs(np.median(c) - (CENTRE + SHIFTS[e])) < 4 * np.median(ce) / math.sqrt(len(c)) + 2e-4
        assert abs(np.median(w) - WIDTHS[e]) < 0.004
        a = np.array([r.peaks[0].area for r in res.each[e]])
        ae = np.array([r.peaks[0].area_err for r in res.each[e]])
        assert 0.5 < np.std((a - truth_el[e]) / ae) < 1.6


def test_the_seven_added_equal_the_sum():
    res, truth, _ = run(n=20)
    for c, t in zip(res.combined, res.total):
        assert abs(c['area'] - t.peaks[0].area) < 0.5 * t.peaks[0].area_err
        assert 0.85 < c['area_err'] / t.peaks[0].area_err < 1.15


def test_never_refuses_without_a_line():
    res, _, _ = run(n=8, line=False)
    for k, t in enumerate(res.total):
        p = t.peaks[0]
        assert t.ok and np.isfinite(p.area) and p.area_err > 0
        assert abs(p.area / p.area_err) < 5
        # the soft pull keeps a line that is not there at the series' place and width, and says so
        assert abs(p.centre - res.shape[0]) < 0.15 and 0.05 < p.fwhm < 0.4
        assert any('pull' in f for f in res.point_flags[k])
    assert all(np.isfinite(c['area']) and c['area_err'] > 0 for c in res.combined)


def test_without_the_pull_a_missing_line_wanders():
    res, _, _ = run(n=8, line=False, prior_kev=None)
    assert all(t.ok for t in res.total)                  # still a number, never a refusal
    assert not any('pull' in f for fl in res.point_flags for f in fl)


def test_held_background_carries_its_error():
    own, _, _ = run(n=10, background='own')
    held, _, _ = run(n=10, background='held')
    for c, k in zip(held.combined, range(10)):
        stat = math.sqrt(sum(held.each[e][k].peaks[0].area_err ** 2 for e in range(7)))
        assert c['area_err'] >= stat * 0.999
        assert 'sum\'s background' in c['method']
    assert held.combined[0]['bg_err'] > 0 and own.combined[0]['bg_err'] == 0


def test_scaled_background_runs():
    res, truth, _ = run(n=6, background='scale')
    a = np.array([c['area'] for c in res.combined])
    e = np.array([c['area_err'] for c in res.combined])
    assert np.all(np.abs(a - truth) < 5 * e)


def test_dead_time_factors_widen_the_errors():
    plain, _, _ = run(n=4)
    f = np.full((7, 4), 1.02)
    dt, _, _ = run(n=4, dt_factors=f)
    for e in range(7):
        for k in range(4):
            r = dt.each[e][k].peaks[0].area_err / plain.each[e][k].peaks[0].area_err
            assert r == pytest.approx(math.sqrt(1.02), rel=0.02)


def test_shifts_and_rates_are_accepted_and_recorded():
    sh = np.zeros((7, 3))
    rt = np.ones((7, 3))
    res, _, _ = run(n=3, shifts_kev=sh, rates=rt)
    assert res.options.shifts_kev is sh and res.options.rates is rt
    assert 'not used' in res.notes


def test_a_bound_is_reported():
    res, _, _ = run(n=4, fwhm_bounds=(0.03, 0.12))
    assert all(any('bound' in f and 'fwhm' in f for f in res.point_flags[k]) for k in range(4))
    assert all(abs(t.peaks[0].fwhm - 0.12) < 1e-4 for t in res.total)


def test_the_window_is_the_box_without_a_centre():
    import dataclasses
    sp, tot, _, _ = series(n=4)
    res = fit_elements(sp, tot, ElementsOptions(line_options=dataclasses.replace(OPT, centres=())))
    assert res.window[0] == pytest.approx(4.50, abs=0.006) and res.window[1] == pytest.approx(5.5, abs=0.006)


def test_background_option_is_checked():
    with pytest.raises(ValueError):
        ElementsOptions(background='shared').check()


def test_the_series_shape_is_the_pull_centre():
    sp, tot, _, _ = series(n=12, seed=3)
    res = fit_elements(sp, tot, ElementsOptions(line_options=OPT))
    c = np.median([t.peaks[0].centre for t in res.total])
    assert abs(res.shape[0] - c) < 0.002 and res.shape[1] > 0.1
    assert res.window[0] >= 4.5 - 1e-9 and res.window[1] <= 5.5 + 1e-9
    assert elements.METHOD in res.combined[0]['method']


def test_an_absent_element_is_left_out_of_that_point():
    """None for an element at a point (absent there): its fit is None, its flags ['absent'], and the combined adds
    the elements present, the dead-time weights too."""
    sp, tot, _, _ = series(n=5)
    sp[2][1] = None
    res = fit_elements(sp, tot, ElementsOptions(line_options=OPT, dt_factors=np.ones((7, 5))))
    assert res.each[2][1] is None and res.flags[2][1] == ['absent'] and res.each[2][0] is not None
    assert res.combined[1]['n_elements'] == 6 and res.combined[0]['n_elements'] == 7
    six = sum(res.each[e][1].peaks[0].area for e in range(7) if e != 2)
    assert res.combined[1]['area'] == pytest.approx(six)
