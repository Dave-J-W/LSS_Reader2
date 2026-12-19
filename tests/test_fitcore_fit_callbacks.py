"""Fit lines' callbacks, ``on_xeray`` and ``on_fit`` (``fluorescence.fit_line_series``; ``on_fit`` also in
``peaks.fit_series``): each fit handed over as it is made, for LSS_Reader2's window to draw it then. The result does
not depend on them."""
import math
import warnings

import numpy as np

from lss_core.fitcore import fluorescence as fluo, peaks

warnings.filterwarnings('ignore', category=RuntimeWarning)
LINE = 8.05


def _series(counts, n=6, seed=0):
    """``n`` spectra on 7.0 to 9.0 keV: a flat background of 200 counts a channel and a Gaussian line of ``counts``
    photons at 8.05 keV at the default detector's width."""
    e = np.arange(7.0, 9.0, 0.01)
    sd = fluo.detector_fwhm(LINE) / (2 * math.sqrt(2 * math.log(2)))
    lam = 200.0 + counts * 0.01 * np.exp(-0.5 * ((e - LINE) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
    rng = np.random.default_rng(seed)
    return [np.column_stack([e, y, np.sqrt(np.maximum(y, 1))]) for y in (rng.poisson(lam).astype(float)
                                                                       for _ in range(n))]


def _options():
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw))


def _areas(r):
    return [(f.peaks[r['j']].area, f.peaks[r['j']].area_err) for f in r['each']]


def test_fit_series_hands_over_each_spectrum_fit_as_made():
    data = _series(2e4)
    x = data[0][:, 0]
    seen = []
    ref, out = peaks.fit_series(x, [d[:, 1] for d in data], [d[:, 2] for d in data], _options(),
                                on_fit=lambda k, f: seen.append((k, f)))
    assert [k for k, _ in seen] == list(range(len(data)))
    assert all(f is g for (_, f), g in zip(seen, out))
    ref0, out0 = peaks.fit_series(x, [d[:, 1] for d in data], [d[:, 2] for d in data], _options())
    assert [f.peaks[0].area for f in out] == [f.peaks[0].area for f in out0]


def test_fit_lines_hands_over_xeray_and_the_readers_fits():
    # the sum's line unchecked (credible=False), so the series' fits are the result (checked, a line at the
    # detector's width falls back: the next test)
    data = _series(2e4)
    xr, fits = [], []
    got = fluo.fit_line_series(data, _options(), limits_when_refused=False, credible=False,
                               on_xeray=lambda k, f: xr.append((k, f)), on_fit=lambda k, f: fits.append((k, f)))
    plain = fluo.fit_line_series(data, _options(), limits_when_refused=False, credible=False)
    assert not got['fallback'] and got['each']
    assert [k for k, _ in xr] == list(range(len(data))) and all(f is g for (_, f), g in zip(xr, got['xeray']))
    assert [k for k, _ in fits] == list(range(len(data))) and all(f is g for (_, f), g in zip(fits, got['each']))
    assert _areas(got) == _areas(plain)                     # the callbacks change nothing
    assert [f.area for f in got['xeray']] == [f.area for f in plain['xeray']]


def test_the_fallback_hands_over_each_points_final_fit_once():
    # a line at the detector's width: the sum's line test refuses it (#441) and the fallback runs. Since #739 step 9b
    # (a deliberate change) Fit lines runs through the engine, which hands over each point's final fit once, the very
    # object the result holds, with the fallback's words; before, the series' fits were handed over, then the
    # fallback's
    data = _series(2e4)
    fits = []
    got = fluo.fit_line_series(data, _options(), limits_when_refused=False, on_fit=lambda k, f: fits.append((k, f)))
    plain = fluo.fit_line_series(data, _options(), limits_when_refused=False)
    n = len(data)
    assert got['fallback'] and got['fallback_kind'] == 'asked' and len(got['each']) == n
    assert [k for k, _ in fits] == list(range(n)) and all(f is g for (_, f), g in zip(fits, got['each']))
    assert [(f.peaks[0].area, f.peaks[0].area_err) for _, f in fits] == _areas(got) == _areas(plain)
    assert all('fallback: ' in g.message for g in got['each'])
