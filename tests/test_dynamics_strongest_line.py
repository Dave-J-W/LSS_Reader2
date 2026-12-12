"""lss_core.dynamics.strongest_line reads the MCA calibration as Fit lines does
(``fitcore.fluorescence.normalise_spectrum``): an eV calibration converted to keV, the channels numbered from the
file's first. Before this, an eV calibration (most real files) gave an axis in eV that the 1 keV .. beam - 1 keV
window cut to a few channels, and no line was ever found."""
import numpy as np
import pytest

from lss_core import dynamics

LINE_KEV = 8.0


class _Exp:
    """Just what strongest_line reads: ``spectra(mca, channels)`` as (scan, num, data, par) tuples."""

    def __init__(self, calib, first=None, beam=10.0, n=2048):
        a, b, c = calib
        ch = np.arange(first if first is not None else 1, (first if first is not None else 1) + n)
        e = a + b * ch + c * ch ** 2
        kev = e / 1000.0 if abs(b) > 0.5 else e
        y = 20.0 + 5000.0 * np.exp(-0.5 * ((kev - LINE_KEV) / 0.08) ** 2)
        par = {'Calib': list(calib), 'Energy': beam}
        if first is not None:
            par['FirstChannel'] = first
        self._sp = [(None, 1, {'Vortex': y}, par)]

    def spectra(self, mca, channels=None):
        return self._sp


@pytest.mark.parametrize('calib', [(0.0, 0.01, 0.0), (0.0, 10.0, 0.0)], ids=['keV', 'eV'])
def test_the_line_is_found_in_kev_whatever_the_calibration_unit(calib):
    assert dynamics.strongest_line(_Exp(calib), [1]) == pytest.approx(LINE_KEV, abs=0.02)


def test_the_channels_count_from_the_files_first():
    # first channel 0: the axis starts one gain lower than counting from 1; the line stays where the file says
    assert dynamics.strongest_line(_Exp((0.0, 10.0, 0.0), first=0), [1]) == pytest.approx(LINE_KEV, abs=0.02)
