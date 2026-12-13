"""A Line/Area cut sums exactly the rows or columns it names, both ends included (#605, the bug report that the cuts
summed one row or column more than the range typed). An invariant: ``cuts.frame_cut`` is the main window's cut and
``Experiment.cut``'s, so this holds for both. Before the fix a cut of columns a–b summed a to b + 1."""
import math

import numpy as np
import pytest

from lss_core import cuts


def _det():
    from TwoDDetector import TwoDDetector
    det = TwoDDetector('Pilatus')
    det.NROWS, det.NCOLS = 487, 195                       # a 100K frame (set when a file is read)
    det.hroi, det.vroi = [0, 194], [0, 486]
    return det


def _geometry():
    a = math.radians(0.09)
    return cuts.Geometry(1.24, a, a, math.radians(2.0), 0.0, 551.0, 551.0, 97.0, 400.0)


@pytest.mark.parametrize('direction, axis', [('Pix V', 1), ('Pix H', 0)])
def test_a_pixel_cut_sums_its_range_and_not_the_pixel_past_it(direction, axis):
    det = _det()
    data = np.zeros((det.NROWS, det.NCOLS))
    lo, hi = 40, 50
    idx = [slice(None), slice(None)]
    for k, v in ((lo - 1, 1000.0), (lo, 1.0), (hi, 1.0), (hi + 1, 1000.0)):
        idx[axis] = k
        data[tuple(idx)] = v
    out = cuts.frame_cut(det, data, np.sqrt(data), direction, lo, hi, _geometry())
    assert np.all(out[:, 1] == 2.0)                       # the first and the last pixel of the range, nothing past


@pytest.mark.parametrize('direction, n', [('Pix V', 195), ('Pix H', 487)])
def test_a_range_past_the_edge_stops_at_the_last_pixel(direction, n):
    det = _det()
    data = np.ones((det.NROWS, det.NCOLS))
    out = cuts.frame_cut(det, data, data, direction, n - 5, n + 20, _geometry())
    assert np.all(out[:, 1] == 5.0)                       # the last five pixels


def test_a_q_h_cut_sums_the_rows_its_qz_range_names():
    """'Q H' turns its Qz range into rows (``cuts._qz_rows``, the band its diffuse axes use) and sums exactly those."""
    det, g = _det(), _geometry()
    data = np.ones((det.NROWS, det.NCOLS))
    lo, hi = 0.05, 0.08
    r0, r1 = cuts._qz_rows(lo, hi, g, det)
    assert 0 < r0 < r1 < det.NROWS - 1
    out = cuts.frame_cut(det, data, data, 'Q H', lo, hi, g)
    assert np.all(out[:, 1] == r1 - r0 + 1)


def test_a_q_v_cut_sums_the_columns_its_q_range_names():
    """'Q V' turns its Q range into columns by 2θ (the column of Q is int((2 arcsin(Qλ/4π) − Det_Th) D / p) + x0, as
    the cut's docstring gives it) and sums exactly those."""
    det, g = _det(), _geometry()
    data = np.ones((det.NROWS, det.NCOLS))
    lo, hi = 0.17, 0.20

    def col(q):
        return int((2.0 * math.asin(q * g.wavelength / 4.0 / math.pi) - g.dth) * g.distance / cuts.PIXEL_MM) + g.xcenter

    c0, c1 = col(lo), col(hi)
    assert 0 < c0 < c1 < det.NCOLS - 1
    out = cuts.frame_cut(det, data, data, 'Q V', lo, hi, g)
    assert np.all(out[:, 1] == c1 - c0 + 1)
