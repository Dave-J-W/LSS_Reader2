"""The bad-pixel pass on every Pilatus path (#935, part 2 of stage 3 of the pre-reduction refactor #929; the owner
approved it on 2026-12-31, docs/notes/2026-12-27-pre-reduction-walkthrough.md section 6, item 5).

GIXOS (its profiles and its Raw view's frame), GISAXS (a frame and its map) and the GID Raw view read the pass from
``PreReduction.bad_pixel_iterations`` and ``bad_pixel_factor``, as the cuts and Reflectivity do: each frame is read
through ``TwoDDetector.openFile``, whose ``removeBadPix`` replaces a pixel above (2 + 2i)/i x factor x the mean of its
four neighbours, and above (√(frame mean) + 2)², by that mean. Stage 1 (#933) gave these paths the object; the
Pilatus tab passes it where its keywords cannot say it (#941, tests/test_expgui_pilatus_tab_reaches.py).

Here one hot pixel is put on the first frame of the synthetic GIXOS set (tests/test_gioxs_core.py): with a pass of one
iteration every path replaces it by its neighbours' mean; at the default, 0 iterations, every path keeps it, and its
numbers are those of a pass of 0 given explicitly, bit for bit, so nothing moves at the default.
"""
import numpy as np
import pytest
from PIL import Image

from lss_core.experiment import Experiment
from lss_core.prereduce import PreReduction
from synthetic import gid_pinhole as gp
from test_gioxs_core import gixos_set

HOT = 1.0e6                               # counts: about 1e4 times the set's
ROW, COL = 300, 194 - gp.DB_COL           # reader's pixel: in the GIOXS band (the direct beam's column), mid-frame
ONE = PreReduction(bad_pixel_iterations=1)
NONE = PreReduction(bad_pixel_iterations=0)
PASSES = (None, NONE, ONE)                # the default, a pass of 0 given, a pass of 1


@pytest.fixture(scope='module')
def hot(tmp_path_factory):
    """The GIXOS set with a hot pixel at (ROW, COL) of scan 1's first frame, written as the detector would (the
    reader's rotation undone)."""
    spec, _truth = gixos_set(tmp_path_factory.mktemp('hot'))
    path = Experiment(spec).frames([1])[0].path
    with Image.open(path) as im:
        raw = np.asarray(im).copy()
    shown = np.rot90(raw, 3).copy()                     # as lss_core.images.read_pilatus presents it
    assert shown[ROW, COL] < HOT / 100
    shown[ROW, COL] = HOT
    Image.fromarray(np.ascontiguousarray(np.rot90(shown, 1)).astype(raw.dtype)).save(path)
    return Experiment(spec)


def _neighbours(a):
    return float(np.mean([a[ROW - 1, COL], a[ROW + 1, COL], a[ROW, COL - 1], a[ROW, COL + 1]]))


def _kept_then_replaced(plain, one):
    """At the default the pixel stands far above its neighbours; with a pass of 1 it is their mean."""
    assert plain[ROW, COL] > 1e3 * _neighbours(plain)
    assert one[ROW, COL] == pytest.approx(_neighbours(one), rel=1e-9)


def test_the_default_is_no_pass():
    assert PreReduction().bad_pixel_iterations == 0 and PreReduction().bad_pixel_factor == 1


def test_a_gisaxs_frame_and_map_take_the_pass(hot):
    plain, zero, one = (hot.gisaxs_frame([1], points={1: [0]}, pre=p) for p in PASSES)
    assert np.array_equal(plain.data, zero.data) and np.array_equal(plain.error, zero.error)
    assert plain.data[ROW, COL] == pytest.approx(HOT / hot._frame_unit(hot.frames([1])[0], PreReduction())[0],
                                                 rel=1e-12)            # one frame, divided once
    _kept_then_replaced(plain.data, one.data)
    m0, m1 = (hot.gisaxs([1], points={1: [0]}, pre=p) for p in (None, ONE))
    assert np.nanmax(m0.data) > 100 * np.nanmax(m1.data)               # the hot pixel's bins are gone


def test_gisaxs_raw_counts_take_the_pass(hot):
    """Raw counts divide by nothing, and their frame takes the pass as every Pilatus view's does (#947 item 4; the
    owner, 2026-12-31: "of course, that's why we are working in a per-data-type paradigm now"): the hot pixel is its
    counts as read at the default, its neighbours' mean with a pass of 1."""
    plain, zero, one = (hot.gisaxs_frame([1], points={1: [0]}, raw_counts=True, pre=p) for p in PASSES)
    assert np.array_equal(plain.data, zero.data) and np.array_equal(plain.error, zero.error)
    assert plain.data[ROW, COL] == pytest.approx(HOT, rel=1e-12)       # the counts themselves, divided by nothing
    _kept_then_replaced(plain.data, one.data)


def test_the_gid_raw_view_takes_the_pass(hot):
    """gid_view_image's own default keeps the absorbers in (absorbers_out=False), so its default is compared with
    the object saying the same."""
    views = hot.gid_views([1])
    assert [v.path for v in hot.gid_views([1], pre=ONE)] == [v.path for v in views]
    plain = hot.gid_view_image(views[0])[0]
    zero, one = (hot.gid_view_image(views[0], pre=PreReduction(absorbers=False, bad_pixel_iterations=k))[0]
                 for k in (0, 1))
    assert np.array_equal(plain, zero, equal_nan=True)
    _kept_then_replaced(plain, one)
    out = hot.gid_view_image(views[0], absorbers_out=True)[0]                  # the absorbers badge's default
    assert np.array_equal(out, hot.gid_view_image(views[0], pre=NONE)[0], equal_nan=True)
    _kept_then_replaced(out, hot.gid_view_image(views[0], pre=ONE)[0])


def test_the_gixos_raw_frame_takes_the_pass(hot):
    """The mean of scan 1's four frames: the hot pixel is a quarter of the first one's there."""
    plain, zero, one = (hot.gioxs_frame([1], pre=p) for p in PASSES)
    assert np.array_equal(plain.image, zero.image) and np.array_equal(plain.error, zero.error)
    assert plain.image[ROW, COL] > 1e2 * _neighbours(plain.image)
    assert one.image[ROW, COL] < 10 * _neighbours(one.image)


def test_a_gixos_profile_takes_the_pass(hot):
    """The band's sum at the hot pixel's row falls by about a quarter of its normalised counts with the pass."""
    plain, zero, one = (hot.gioxs([1], pre=p).profiles[0][1] for p in PASSES)
    assert np.array_equal(plain, zero)
    n = hot._frame_unit(hot.frames([1])[0], PreReduction())[0]
    assert plain[ROW, 1] - one[ROW, 1] == pytest.approx(HOT / n / 4, rel=0.01)
    near = np.r_[ROW - 3:ROW, ROW + 1:ROW + 4]
    assert np.all(plain[near, 1] < 10 * one[ROW, 1])                   # the row is now as its neighbours


def test_a_cut_takes_the_pass_as_before(hot):
    """The cut and Reflectivity had the pass before: here the cut of the same frame, as the reference."""
    plain, zero, one = (hot.cut([1], 'Pix H', (ROW, ROW), points={1: [0]}, pre=p).cuts[0] for p in PASSES)
    assert np.array_equal(plain, zero)
    n = hot._frame_unit(hot.frames([1])[0], PreReduction())[0]
    assert plain[COL, 1] == pytest.approx(HOT / n, rel=1e-12)
    assert one[COL, 1] < 1e-3 * plain[COL, 1]


def test_the_mean_frame_that_finds_a_burns_rows_takes_the_pass(hot):
    """Experiment.mean_frame (the burn's GID geometry and Dynamics find their signal rows in it, burn.signal_rows)
    read the frames without the pass until #935: now with it where the object asks, and as read by default."""
    frames = hot.frames([1])
    plain, zero, one = (hot.mean_frame(frames, pre=p) for p in PASSES)
    assert np.array_equal(plain, zero)
    assert plain[ROW, COL] > 1e2 * _neighbours(plain)
    assert one[ROW, COL] < 10 * _neighbours(one)
    # the frames as read, then the pass, as TwoDDetector.openFile reads them (bad_pix=1)
    from TwoDDetector import TwoDDetector
    det = TwoDDetector('Pilatus')
    want = []
    for f in frames:
        det.openFile(f.path, bad_pix=1, bad_fac=1)
        want.append(np.asarray(det.imageData, float) / f.monitor)
    assert np.array_equal(one, np.mean(want, axis=0))
