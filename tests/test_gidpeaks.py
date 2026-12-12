"""lss_core.gidpeaks: one formula for a GID peak's d-spacing and coherence length (#399 part 3), used by the
experiment layout's GID pages, lss_core.dynamics.PeakTrack and dynamicstab's right axes; bit for bit what PeakTrack
and the tab gave before. The peak table's rows, cells and file, and the two band defaults of Reduce & fit."""
import math

import numpy as np
import pytest

from lss_core import dynamics, gidpeaks
from lss_core.fitcore import peaks

_TWO_PI = 2.0 * math.pi           # dynamics' TWO_PI before the move
_K = 0.9                          # dynamics' SCHERRER_K before the move


def _old_d(c, e):                 # PeakTrack.value('d') before the move, verbatim
    with np.errstate(all='ignore'):
        return _TWO_PI / c, _TWO_PI * e / c ** 2


def _old_coherence(w, e):         # PeakTrack.value('coherence') before the move, verbatim
    with np.errstate(all='ignore'):
        return _K * _TWO_PI / w, _K * _TWO_PI * e / w ** 2


def _old_inv(f):                  # dynamicstab's local inv before the move, verbatim
    def g(x):
        x = np.asarray(x, float)
        with np.errstate(all='ignore'):
            return np.where(x > 0, f / np.where(x > 0, x, 1.0), np.nan)
    return g


VALUES = np.array([1.4637, 1.7135, 0.0, -0.3, np.nan, 1e-9, 12.5])
ERRORS = np.array([1e-4, 2e-3, 1e-3, 0.0, 1e-3, np.nan, 0.5])


def test_the_constants_are_one_and_the_same():
    assert gidpeaks.SCHERRER_K == _K and gidpeaks.TWO_PI == _TWO_PI
    assert dynamics.SCHERRER_K is gidpeaks.SCHERRER_K and dynamics.TWO_PI is gidpeaks.TWO_PI


def test_the_formulas_are_bit_for_bit_what_peaktrack_gave():
    for new, old in ((gidpeaks.d_spacing, _old_d), (gidpeaks.coherence_length, _old_coherence)):
        a, b = new(VALUES, ERRORS), old(VALUES, ERRORS)
        for x, y in zip(a, b):
            assert np.array_equal(x, y, equal_nan=True)
            assert x.tobytes() == y.tobytes()


def test_peaktrack_goes_through_the_one_formula(monkeypatch):
    n = len(VALUES)
    tr = dynamics.PeakTrack(1.46, np.ones(n), np.ones(n), np.ones(n), np.ones(n), VALUES, ERRORS, VALUES, ERRORS)
    for name, fn in (('d', _old_d), ('coherence', _old_coherence)):
        for x, y in zip(tr.value(name), fn(VALUES, ERRORS)):
            assert x.tobytes() == y.tobytes()
    seen = []
    monkeypatch.setattr(gidpeaks, 'd_spacing', lambda c, e: seen.append('d') or (c, e))
    monkeypatch.setattr(gidpeaks, 'coherence_length', lambda w, e: seen.append('L') or (w, e))
    tr.value('d')
    tr.value('coherence')
    assert seen == ['d', 'L']


def test_the_axis_converters_are_the_tab_s():
    x = np.array([0.0, -1.0, 1.4637, 0.05, np.nan])
    for new, f in ((gidpeaks.axis_d, _TWO_PI), (gidpeaks.axis_coherence, _K * _TWO_PI)):
        assert new(x).tobytes() == _old_inv(f)(x).tobytes()


def _fits(n_peaks=2):
    x = np.linspace(1.2, 1.7, 500)
    y = 10.0 + 900.0 * np.exp(-0.5 * ((x - 1.36) / 0.009) ** 2)
    if n_peaks > 1:
        y += 400.0 * np.exp(-0.5 * ((x - 1.4832) / 0.0125) ** 2)
    e = np.sqrt(y)
    return peaks.fit_all(x, y, e, peaks.FitOptions())


def test_peak_rows_take_the_total_centre_sigma_for_d():
    fits = _fits()
    assert sum(len(g.peaks) for g in fits) == 2
    dist = [[1e-3 for _p in g.peaks] for g in fits]
    rows = gidpeaks.peak_rows(fits, dist)
    flat = [p for g in fits for p in g.peaks]
    assert [(r.group, r.peak) for r in rows] == [(g + 1, k + 1) for g, gr in enumerate(fits)
                                                 for k in range(len(gr.peaks))]
    for r, p in zip(rows, flat):
        tot = float(np.hypot(p.centre_err, 1e-3))
        assert r.centre == p.centre and r.centre_err == p.centre_err
        assert r.centre_err_distance == 1e-3 and r.centre_err_total == pytest.approx(tot, rel=1e-12)
        assert r.d == _TWO_PI / p.centre and r.d_err == pytest.approx(_TWO_PI * tot / p.centre ** 2, rel=1e-12)
        assert r.coherence == _K * _TWO_PI / p.fwhm and r.coherence_err == _K * _TWO_PI * p.fwhm_err / p.fwhm ** 2
    plain = gidpeaks.peak_rows(fits)
    for r, p in zip(plain, flat):
        assert r.centre_err_distance is None and r.centre_err_total == p.centre_err
        assert r.d_err == _TWO_PI * p.centre_err / p.centre ** 2


def test_a_zero_centre_gives_inf_not_an_exception():
    class P:
        centre, centre_err, fwhm, fwhm_err, area, area_err, height, height_err, shape = (
            0.0, 0.1, 0.0, 0.1, 1.0, 0.1, 1.0, 0.1, 'gaussian')

    class G:
        peaks = [P()]
    r, = gidpeaks.peak_rows([G()])
    assert math.isinf(r.d) and math.isinf(r.coherence)


def test_the_cells_and_the_file(tmp_path):
    fits = _fits()
    rows = gidpeaks.peak_rows(fits, [[1e-3 for _p in g.peaks] for g in fits])
    cells = gidpeaks.cells(rows[0])
    assert len(cells) == len(gidpeaks.COLUMNS)
    assert cells[0] == '1' and cells[1] == '1' and '±' in cells[2] and '±' in cells[5]
    path = str(tmp_path / 'x_peaks.txt')
    gidpeaks.write(path, rows)
    lines = open(path).read().splitlines()
    assert lines[0] == gidpeaks.HEADER
    assert lines[0].split('\t')[-6:] == ['centre_err_distance', 'centre_err_total', 'd', 'd_err', 'coherence',
                                         'coherence_err']
    first = lines[1].split('\t')
    assert first[0] == 'GID cut' and first[1] == '1' and first[2] == '1'
    assert float(first[3]) == pytest.approx(rows[0].centre, rel=1e-7)
    assert float(first[-4]) == pytest.approx(rows[0].d, rel=1e-7)
    assert len(lines) == 1 + len(rows)


def test_the_band_defaults():
    assert gidpeaks.band_of(np.array([-0.04423, 0.5, 1.21998])) == (-0.0443, 1.2200)
    assert gidpeaks.band_of(np.array([np.nan, 0.2, 0.3])) == (0.2, 0.3)
    for empty in ([], [np.nan, np.nan]):
        with pytest.raises(ValueError, match='no finite values'):
            gidpeaks.band_of(np.array(empty))
    fits = _fits()
    big = max((p for g in fits for p in g.peaks), key=lambda p: p.area)
    lo, hi = gidpeaks.rod_band(fits)
    assert lo == pytest.approx(big.centre - big.fwhm / 2, abs=1e-4)
    assert hi == pytest.approx(big.centre + big.fwhm / 2, abs=1e-4)
    assert lo <= big.centre - big.fwhm / 2 and hi >= big.centre + big.fwhm / 2         # rounded outward
    assert gidpeaks.rod_band([]) is None
    assert gidpeaks.band_text((-0.0443, 1.22)) == '-0.0443:1.2200'
    assert gidpeaks.parse_band(' 0.1 : 0.25 ') == (0.1, 0.25)
    assert gidpeaks.parse_band('') is None
    for bad in ('1', 'a:b', '0.3:0.1', '0.2:0.2'):
        with pytest.raises(ValueError):
            gidpeaks.parse_band(bad)


def test_the_rows_a_cut_sums():
    y = np.array([0.0, 0.1, 0.2, 0.3, 0.4])
    assert gidpeaks.rows_summed(y, (0.1, 0.3)) == 2              # rows 1 and 2: the last inside is not summed
    assert gidpeaks.rows_summed(y, (0.12, 0.18)) == 0            # between two rows
    assert gidpeaks.rows_summed(y, (0.2, 0.2)) == 0              # one row: the core's cut is zeros
    assert gidpeaks.rows_summed(y[::-1], (0.1, 0.3)) == 2 and gidpeaks.rows_summed(y[::-1], (0.12, 0.18)) == 0
    assert gidpeaks.rows_summed(y, (0.5, 0.9)) == 0 and gidpeaks.EMPTY_BAND == 'no rows in this band'


def test_the_secondary_axes_transforms_are_finite_everywhere():
    """#599: a secondary d or coherence axis whose centre or FWHM panel reaches 0 or below made the drawing raise
    "Axis limits cannot be NaN or Inf". The secondary axes' transforms are finite everywhere and, where x > 0, give
    the numbers of axis_d and axis_coherence (which stay as pinned above); they stay decreasing."""
    x = np.array([-1.0, 0.0, np.nan, 2.0, -np.inf, np.inf, 1.4637, 1e-13])
    for new, old in ((gidpeaks.secondary_d, gidpeaks.axis_d),
                     (gidpeaks.secondary_coherence, gidpeaks.axis_coherence)):
        y = new(x)
        assert np.all(np.isfinite(y))
        assert np.array_equal(y[[3, 6]], old(x)[[3, 6]])
        grid = np.array([-2.0, 0.0, 1e-12, 0.5, 1.0, 2.0])
        assert np.all(np.diff(new(grid)) <= 0)
        assert new(np.array([2.0]))[0] == pytest.approx(old(np.array([2.0]))[0], rel=0)
        assert new(new(np.array([1.4637])))[0] == pytest.approx(1.4637, rel=1e-15)


def test_a_band_clamped_to_the_map():
    """The rod's default band (the strongest peak's) kept inside the map's extent; None when nothing is left."""
    assert gidpeaks.clamp_band((1.2, 1.6), (1.3, 1.5)) == (1.3, 1.5)
    assert gidpeaks.clamp_band((1.35, 1.6), (1.3, 1.5)) == (1.35, 1.5)
    assert gidpeaks.clamp_band((1.35, 1.4), (1.3, 1.5)) == (1.35, 1.4)
    assert gidpeaks.clamp_band((1.6, 1.7), (1.3, 1.5)) is None
    assert gidpeaks.clamp_band((1.0, 1.3), (1.3, 1.5)) is None                 # touching at one edge: nothing left


def test_a_row_with_nan_errors_equals_its_copy():
    import dataclasses
    fits = _fits(1)
    r, = gidpeaks.peak_rows(fits)
    bad = dataclasses.replace(r, centre_err=float('nan'), centre_err_total=float('nan'), d_err=float('nan'))
    assert bad == dataclasses.replace(bad) and [bad] == [dataclasses.replace(bad)]
    assert bad != r and r == dataclasses.replace(r)
    assert dataclasses.replace(r, centre=r.centre + 1e-6) != r
