"""#464 item 1: on the Pilatus 1M, peakLocate's centroid over a window holding gap pixels (-1) and a few counts could
sum to nearly 0 and fly off (6.6e16 px on a real frame), and SpotTrack recorded it. Masked pixels (tier 0) now weigh
nothing, a centroid outside its window falls back to the brightest pixel, and a track never records a centre
outside the frame. Synthetic frames (known truth)."""
import numpy as np

from lss_core import reflectivity as refl
from lss_core.pilatus3 import TIER_NONE
from TwoDDetector import TwoDDetector


def _frame():
    """50 x 50, a gap of -1 three columns wide (cols 25-27), 11 counts in two pixels just left of it: the 5 x 5
    window about the brightest pixel (cols 22-26) holds ten -1s, so it sums to 11 - 10 = 1."""
    img = np.zeros((50, 50))
    img[:, 25:28] = -1.0
    img[25, 24] = 6.0
    img[24, 24] = 5.0
    return img


def _det(img, tiers=None):
    det = TwoDDetector('Pilatus')
    det.pixelTiers = tiers
    return det


def test_masked_pixels_weigh_nothing_in_the_centroid():
    img = _frame()
    tiers = np.where(img < 0, 0, TIER_NONE).astype(np.int16)
    det = _det(img, tiers)
    c, r = det.peakLocate(img, np.sqrt(np.abs(img)), cen=[24, 25], mon=1.0, window=3)
    assert (c, r) == (24, round((25 * 6 + 24 * 5) / 11))          # the counts' own centroid


def test_a_centroid_outside_its_window_falls_back_to_the_brightest_pixel():
    img = _frame()
    det = _det(img)                                                  # no tiers (the legacy read): every pixel weighs
    c, r = det.peakLocate(img, np.sqrt(np.abs(img)), cen=[24, 25], mon=1.0, window=3)
    assert (c, r) == (24, 25)


def test_a_track_never_records_a_centre_outside_the_frame():
    t = refl.SpotTrack(1.0, 1000.0)
    assert not t.add(0.1, (6.6e16, 10), (5, 5), (50, 50))
    assert not t.add(0.1, (float('nan'), 10), (5, 5), (50, 50))
    assert t.history == []
    assert t.add(0.1, (20, 10), (5, 5), (50, 50)) and t.history == [(0.1, 15.0, 5.0)]
