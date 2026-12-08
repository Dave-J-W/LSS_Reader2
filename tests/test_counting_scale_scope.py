"""#264: the default error model's counting scale (× 1.12, measured on reflectivity ROI counts) applies to
reflectivity only. An MCA channel under the default keeps √N/M·tc and gains only the monitor term ("as coded",
documented in lss_core/errors.py and fluorescence.normalise_spectrum)."""
import numpy as np

from lss_core import errors

from lss_core.fitcore import fluorescence


def test_mca_channels_take_no_counting_scale():
    counts = np.array([0.0, 4.0, 100.0, 2500.0])
    par = {'Time': [0.0, 10.0, 9.0]}
    cal = (0.0, 0.01, 0.0)
    m = 1e5
    default = fluorescence.normalise_spectrum(counts, par, m, cal, errors=None)
    unscaled = fluorescence.normalise_spectrum(counts, par, m, cal, errors='budget')
    assert errors.DEFAULT.counting_scale == errors.DEFAULT_COUNTING_SCALE == 1.08      # #457, 2026-12-08
    assert errors.DEFAULT.excess_fraction == errors.DEFAULT_EXCESS_FRACTION == 0.00135  # the MCA takes neither
    assert np.array_equal(default, unscaled)
    tc = 10.0 / 9.0
    u = errors.DEFAULT.monitor.relative(m)
    assert np.allclose(default[:, 2], np.sqrt(counts / m ** 2 * tc ** 2 + (counts / m * tc) ** 2 * u ** 2))
