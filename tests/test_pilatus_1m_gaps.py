"""#463: the Pilatus 1M stores its module gaps as -1 and its bad pixels negative too. A box over some of them sums its
other pixels times n / m (as PILATUS3 frames leave tiers 0-1 out, #391), so that no -1 enters the value and no
sqrt(-1) the error; the fraction left out is reported. Real public frames: sample_data/pilatus1m_released/."""
import os

import numpy as np
import pytest

from lss_core import images
from lss_core import reflectivity as refl
from lss_core.pilatus3 import TIER_NONE
from TwoDDetector import TwoDDetector

HERE = os.path.dirname(os.path.abspath(__file__))
FRAME = os.path.join(os.path.dirname(HERE), 'sample_data', 'pilatus1m_released', 'moving_1_first.tif')
pytestmark = pytest.mark.skipif(not os.path.exists(FRAME), reason='released 1M frames not present')


def _opened():
    det = TwoDDetector('Pilatus')
    det.openFile(FRAME)
    return det


def _straddling(f, half=5, lo=0.1, hi=0.5):
    """(column, row) of a (2 half + 1)² box holding a fraction lo-hi of negative pixels, near the frame's centre."""
    neg = f < 0
    r0, c0 = f.shape[0] // 2, f.shape[1] // 2
    for d in range(0, 300):
        for r, c in ((r0 + d, c0), (r0, c0 + d), (r0 - d, c0), (r0, c0 - d)):
            frac = neg[r - half:r + half + 1, c - half:c + half + 1].mean()
            if lo <= frac <= hi:
                return c, r
    raise AssertionError('no box across a gap')


def test_negative_pixels_are_tier_zero_on_a_frame_without_a_record():
    det = _opened()
    f = images.read_pilatus(FRAME)
    assert det.pixelTiers is not None and det.pixelTiers.shape == f.shape
    assert np.array_equal(det.pixelTiers == 0, f < 0) and set(np.unique(det.pixelTiers)) == {0, TIER_NONE}


def test_a_box_across_a_gap_sums_the_rest_scaled_and_its_error_is_finite():
    det = _opened()
    f = np.asarray(images.read_pilatus(FRAME), float)
    c, r = _straddling(f)
    v, e = det.sumROI(slit=[13, 13], cen=[c, r])[:2]
    box = f[det.roiParts['boxes'][0]]                                # the box sumROI made (13 x 13 here)
    assert 0 < (box < 0).mean() < 1
    ok = box >= 0
    assert v == pytest.approx(box[ok].sum() * box.size / ok.sum(), rel=1e-12)
    assert np.isfinite(e) and e == pytest.approx(np.sqrt(box[ok].sum()) * box.size / ok.sum(), rel=1e-12)


def test_frame_row_reports_the_fraction_left_out():
    det = _opened()
    f = np.asarray(images.read_pilatus(FRAME), float)
    c, r = _straddling(f, half=5, lo=0.3, hi=0.6)
    row, info = refl.frame_row(det, det.imageData, det.errorData, 1e5, (c, r), 0.1, [13, 13], 2.0, 'H', 1000.0, False,
                               search=0)
    box = f[det.roiParts['boxes'][0]]
    assert info['masked'] == pytest.approx(float((box < 0).mean()), abs=1e-12)
    assert np.all(np.isfinite(row[1:5]))


def test_the_legacy_read_still_sums_every_pixel(monkeypatch):
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    det = _opened()
    assert det.pixelTiers is None
