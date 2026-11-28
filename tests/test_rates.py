"""F20 (#192): per-second values for display (lss_core.rates) and the ROI's
raw counts per second (lss_core.display.roi_rates)."""
import numpy as np
import pytest

from lss_core import display, flux, rates
from TwoDDetector import TwoDDetector


def test_per_second_is_counts_over_time_with_the_counts_relative_error():
    r, e = rates.per_second([100.0, 400.0, 0.0, 9.0], [2.0, 4.0, 1.0, 0.0])
    assert r[:3].tolist() == [50.0, 100.0, 0.0] and np.isnan(r[3])          # t = 0: no value
    assert e[:3].tolist() == [5.0, 5.0, 0.0] and np.isnan(e[3])
    assert e[0] / r[0] == pytest.approx(np.sqrt(100.0) / 100.0)                # the same relative error as N
    r1, e1 = rates.per_second([10.0, 20.0], 2.0)                               # one time for every point
    assert r1.tolist() == [5.0, 10.0]


def test_the_monitor_in_photons_per_second():
    """Monc with its gain and energy known: lss_core.flux route D per point; the error is the flux of N + √N
    less that of N, so its relative size is √N/(N − D t)."""
    n, t, e, s = np.array([2.0e5, 4.0e5]), np.array([1.0, 2.0]), 10.0, 5e-6
    best, err = rates.monitor_photons_per_second(n, t, e, s)
    want = [flux.photons_per_second(n[k], t[k], e, s)[0] for k in range(2)]
    assert best.tolist() == pytest.approx(want, rel=1e-12)
    d = flux.DARK_MONC_HZ
    assert (err / best).tolist() == pytest.approx((np.sqrt(n) / (n - d * t)).tolist(), rel=1e-9)
    assert rates.monitor_photons_per_second(n, t, e, None) is None              # gain unknown
    assert rates.monitor_photons_per_second(n, t, None, s) is None              # energy unknown
    assert rates.monitor_photons_per_second(n, t, 40.0, s) is None              # outside 5-30 keV


def test_roi_rates_are_the_raw_box_sums_over_the_time():
    """Raw counts in sumROI's boxes / Seconds; × Seconds / Monc they are sumROI's own sums of the frame per
    Monc (S, B1, B2 exactly), so the per-second view and the reduction count the same pixels."""
    rng = np.random.default_rng(3)
    img = rng.poisson(20.0, (60, 80)).astype(float)
    img[28:33, 38:43] += 500.0
    err = np.sqrt(img)
    slit, cen, bg, mon, t = [7, 5], [40, 30], 2.0, 1.0e5, 2.0
    boxes = display.roi_boxes(slit, cen, bg, 'H')
    r = display.roi_rates([img], [err], [t], boxes)
    s = [float(np.sum(img[b[0]:b[1], b[2]:b[3]])) for _, b in boxes]
    assert r[0] == s[0] / t and r[2] == s[1] / t and r[4] == s[2] / t
    assert r[6] == pytest.approx((s[0] - (s[1] + s[2]) / 2) / t)
    assert r[1] == pytest.approx(np.sqrt(s[0]) / t)                             # Poisson: σ = √N
    assert r[7] == pytest.approx(np.sqrt(s[0] + (s[1] + s[2]) / 4) / t)        # netROI's error
    d = TwoDDetector('Pilatus')
    d.peakLocate(img, err, cen=cen, mon=mon)
    vals = d.sumROI(slit=slit, cen=cen, dir='H', bg=bg)
    for k in (0, 2, 4):
        assert r[k] * t / mon == pytest.approx(vals[k], rel=1e-12)
    # two frames: pooled counts over the pooled time
    r2 = display.roi_rates([img, img], [err, err], [t, 3.0 * t], boxes)
    assert r2[0] == pytest.approx(2 * s[0] / (4 * t))
    assert display.roi_rates([img], [err], [None], boxes) is None
    assert display.roi_rates([img], [err], [0.0], boxes) is None
    assert ' /s' in display.roi_numbers_text(r, ' /s') and '/s' not in display.roi_numbers_text(r)
