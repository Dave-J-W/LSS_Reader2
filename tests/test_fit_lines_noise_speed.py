"""Fit lines' detector width measured from the run (#459) on a sum whose elastic peak sits off its search, as on an
energy scan, where the beam moves across the series: it is refused from the best start alone, before the chi2
profile, whose two fits ran to 20000 evaluations each there (41.7 of Fit lines' 43.3 s on a real scan, 2026-12-08;
#524). And the callbacks the window can draw each fit with (xrf-fitbench #47). The fit itself is xrf-fitbench's
(lss_core/fitcore, ``tests/test_fitcore_run_width.py`` and ``tests/test_fitcore_fit_callbacks.py`` there)."""
import numpy as np
import threading
import scipy.optimize

from lss_core.fitcore import fluorescence as fluo, peaks

E = np.arange(8.4, 11.0, 0.01)


def _scatter(elastic_kev, seed=0, line=0.0):
    """A 10 keV beam's scatter drawn with its elastic peak at ``elastic_kev``: the elastic (FWHM 0.2 keV), a broad
    Compton peak 0.2 keV under it, on a flat background; and a line of height ``line`` at 9.0 keV."""
    g = lambda c, fw, a: a * np.exp(-0.5 * ((E - c) / (fw / 2.3548)) ** 2)
    lam = 40.0 + g(elastic_kev, 0.2, 2e4) + g(elastic_kev - 0.2, 0.45, 8e3) + g(9.0, fluo.detector_fwhm(9.0), line)
    y = np.random.default_rng(seed).poisson(lam).astype(float)
    return [np.column_stack([E, y, np.sqrt(np.maximum(y, 1))])]


def _this_thread(real, stand_in):
    """curve_fit's stand-in for the calls made on this thread, the real curve_fit for any other: an earlier test's
    worker thread still fitting is neither counted nor changed (#851's flake, quick 3/4: 5 calls counted for 3)."""
    owner = threading.get_ident()
    return lambda *a, **k: (stand_in if threading.get_ident() == owner else real)(*a, **k)


def _box():
    return peaks.FitOptions(background='linear', n_peaks=1, centres=(9.0,), x_range=(8.6, 9.3))


def test_an_elastic_off_its_search_is_refused_before_the_profile(monkeypatch):
    real, calls = scipy.optimize.curve_fit, []

    def counted(*a, **k):
        calls.append(k.get('max_nfev'))
        return real(*a, **k)
    monkeypatch.setattr(scipy.optimize, 'curve_fit', _this_thread(real, counted))
    data = _scatter(10.2)                                  # 0.2 keV above the 10 keV beam: beyond its +-0.15 search
    m = fluo.measure_run_noise(E, data, 10.0, _box())
    assert not m['used'] and 'the energy calibration or the beam energy is off' in m['why'], m['why']
    assert len(calls) == len(fluo.WIDTH_STARTS)            # the starts only: no profile
    assert m['fwhm_err'] is None and m['noise_err'] is None
    assert set(calls) == {fluo.NOISE_FIT_MAX_NFEV}
    del calls[:]
    m = fluo.measure_run_noise(E, _scatter(10.0), 10.0, _box())     # on the beam: measured, the profile run
    assert len(calls) == len(fluo.WIDTH_STARTS) + 2 and m['fwhm_err'] is not None


def test_fit_lines_hands_over_each_fit_as_made():
    data = [_scatter(10.0, seed=k, line=500.0)[0] for k in range(3)]
    xr, fits = [], []
    got = fluo.fit_line_series(data, _box(), limits_when_refused=False, credible=False,
                               on_xeray=lambda k, f: xr.append(k), on_fit=lambda k, f: fits.append((k, f)))
    assert xr == [0, 1, 2] and [k for k, _ in fits] == [0, 1, 2]
    assert all(f is g for (_, f), g in zip(fits, got['each']))
