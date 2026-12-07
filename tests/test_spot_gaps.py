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


def test_noise_of_a_dark_frame_is_not_a_spot_but_a_faint_spot_is():
    """#464 item 2: with a median box of 0, the old test asked for 5 counts in a 3 x 3 box, so a dark frame's
    2-count pixels were "found". The Poisson test about the region's mean box (at least 1 count) asks for 11."""
    rng = np.random.default_rng(464)
    img = rng.poisson(0.02, size=(60, 60)).astype(float)               # dark: about one count in 50 pixels
    img[30, 30], img[30, 31] = 2.0, 2.0                                # the brightest box: 4 counts of noise
    t = refl.SpotTrack(1.0, 0.0)
    _, found, _ = t.seed(img, (30, 30), 0.1)
    assert not found
    img[29:32, 29:32] += 4.0                                           # a faint spot: 36 more counts in the box
    _, found, _ = t.seed(img, (30, 30), 0.1)
    assert found


def test_a_bright_background_needs_its_poisson_excess():
    """On a background of 100 counts per box the spot needs about 5 sqrt(100) more, as before."""
    sums = np.full((20, 20), 100.0)
    sums[10, 10] = 140.0
    assert not refl.spot_beats(sums, 10, 10, 3)
    sums[10, 10] = 160.0
    assert refl.spot_beats(sums, 10, 10, 3)
