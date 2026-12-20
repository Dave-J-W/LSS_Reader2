"""#840: a detector's masked pixels in the GISAXS q map (lss_core.gisaxs).

A Pilatus frame marks the pixels it has no count for with negative values: camserver's -2 (a bad pixel of a PILATUS3)
and the Pilatus 1M's -1 (its module gaps). Their σ, the square root of the count, is NaN (TwoDDetector reads
σ = √counts). The map regridded every pixel, so one such pixel made the σ of every cell around it NaN, and the private
GISAXS test (tests/test_private_expgui_gisaxs.py) failed with "the map is not finite where there are data" on real
frames of both detectors. A pixel whose value or σ is not finite is now not data: it is left out of the
triangulation, as the reflectivity boxes leave such pixels out and fill them in from the others (#463). The weight
matrix keeps a column for every pixel of the frame, empty for a masked one, so a cut's error is still exact over the
pixels that are data. A frame with no masked pixel gives the map it gave before, bit for bit
(tests/test_gisaxs_core.py)."""
import numpy as np
import pytest
from scipy.interpolate import griddata

from lss_core import gisaxs

BAD_PIXEL = (12, 30)            # (row, column) of a camserver -2 pixel
GAP_COLUMNS = slice(17, 19)     # two columns of the 1M's -1 module gap


def _geometry(ncols=41, nrows=60):
    return gisaxs.Geometry(1000.0, 8.5, 30.5, 800.0, 0.0024, 0.0021, 0.0, 1.2, 0.172, ncols, nrows)


def _masked_frame(rng, g, gap=True):
    """A Poisson frame with a -2 pixel and, with ``gap``, a -1 gap, its σ the square root of the count (NaN where it
    is negative), as TwoDDetector reads a frame. Returns (data, error, good)."""
    counts = rng.poisson(30.0, (g.nrows, g.ncols)).astype(float)
    counts[BAD_PIXEL] = -2.0
    if gap:
        counts[:, GAP_COLUMNS] = -1.0
    with np.errstate(invalid='ignore'):
        error = np.sqrt(counts)
    return counts, error, counts >= 0


def _reference(g, values, good, m):
    """scipy's griddata (linear, the fill outside) of ``values`` over the good pixels alone, on ``m``'s grid."""
    qxy_pix, qz_pix = gisaxs.pixel_q(g)
    pts = (qxy_pix[good], qz_pix[good])
    return griddata(pts, values[good], (m.qxy, m.qz), method='linear', fill_value=gisaxs.FILL)


@pytest.mark.parametrize('gap', [False, True], ids=['one bad pixel', 'and a module gap'])
def test_masked_pixels_are_left_out_of_the_map(gap):
    g = _geometry()
    d, e, good = _masked_frame(np.random.default_rng(11), g, gap)
    m = gisaxs.qmap(d, e, g)
    inside = m.inside
    assert inside.any()
    assert np.all(np.isfinite(m.data[inside])) and np.all(np.isfinite(m.error[inside]))
    for got, values in ((m.data, d), (m.error, e)):
        ref = _reference(g, values, good, m)
        assert np.allclose(got, ref, rtol=1e-12, atol=1e-12 * float(np.nanmax(np.abs(values))))
    assert np.all(m.data[~inside] == gisaxs.FILL) and np.all(m.error[~inside] == gisaxs.FILL)
    # W: a column for every pixel of the frame, none of a masked pixel's carries weight, each cell's weights sum to 1
    W = m.W.tocsc()
    assert W.shape == (m.qxy.size, g.nrows * g.ncols)
    assert np.all(np.diff(W.indptr)[~good.ravel()] == 0)
    assert np.allclose(np.asarray(m.W.sum(axis=1)).ravel()[inside.ravel()], 1.0, rtol=0, atol=1e-12)
    assert np.allclose(m.apply(d), m.data, rtol=1e-12, atol=1e-9)
    # the frame qmap was given is kept as it was given (a page shows it): the masked pixels as they were
    assert np.array_equal(m.pixel_data, d.ravel()) and np.array_equal(np.isnan(m.pixel_error), ~good.ravel())


def test_a_masked_value_never_reaches_a_cell():
    """A pixel with a σ that is not finite is left out whatever its value: a huge value there moves no cell."""
    g = _geometry()
    d, e, good = _masked_frame(np.random.default_rng(12), g, gap=False)
    big = d.copy()
    big[BAD_PIXEL] = 1e9
    a, b = gisaxs.qmap(d, e, g), gisaxs.qmap(big, e, g)
    assert np.array_equal(a.data, b.data) and np.array_equal(a.error, b.error)


@pytest.mark.parametrize('direction', ['H', 'V'])
def test_the_cut_its_covariance_and_the_band_moments_are_finite_and_exact_over_the_good_pixels(direction):
    g = _geometry()
    d, e, good = _masked_frame(np.random.default_rng(13), g)
    m = gisaxs.qmap(d, e, g)
    band = (m.qz[10, 0], m.qz[40, 0]) if direction == 'H' else (m.qxy[0, 5], m.qxy[0, 30])
    c = gisaxs.cut(m, direction, band)
    cov = gisaxs.cut_covariance(m, direction, band)
    bm = gisaxs.band_moments(m, direction, band)
    assert np.all(np.isfinite(c)) and np.all(np.isfinite(cov))
    assert np.isfinite(bm.y) and np.isfinite(bm.var_y) and np.isfinite(bm.position) and np.isfinite(bm.var_position)
    # the dense formula, over the good pixels: A diag(σ²) Aᵀ with A the band's weights
    _axis, cells = gisaxs._band(m, direction, band)
    A = np.asarray(gisaxs._band_weights(m, cells).todense())
    var = np.where(good.ravel(), np.nan_to_num(e.ravel()), 0.0) ** 2
    assert np.allclose(cov, (A * var) @ A.T, rtol=1e-12, atol=0)
    assert np.allclose(c[:, 2] ** 2, np.diag(cov), rtol=1e-12, atol=0)
    assert np.isclose(bm.var_y, cov.sum(), rtol=1e-12, atol=0)


def test_remap_of_a_frame_masked_elsewhere_is_its_own_map():
    """``remap`` reuses the held map's triangulation only for a frame masked at the same pixels; a frame masked
    elsewhere (another bad pixel) gets a map of its own, as ``qmap`` makes it."""
    g = _geometry()
    rng = np.random.default_rng(14)
    d1, e1, _good1 = _masked_frame(rng, g)
    first = gisaxs.qmap(d1, e1, g)
    d2, e2, _good2 = _masked_frame(rng, g)                     # masked at the same pixels
    same = gisaxs.remap(first, d2, e2)
    assert same.W is first.W
    own = gisaxs.qmap(d2, e2, g)
    assert np.allclose(same.data, own.data, rtol=1e-12, atol=0) and np.allclose(same.error, own.error, rtol=1e-12, atol=0)
    d3, e3, good3 = _masked_frame(rng, g)
    d3[40, 5] = -2.0                                           # one more bad pixel
    with np.errstate(invalid='ignore'):
        e3 = np.sqrt(d3)
    other = gisaxs.remap(first, d3, e3)
    want = gisaxs.qmap(d3, e3, g)
    assert np.all(np.isfinite(other.error[other.inside]))
    assert np.array_equal(other.data, want.data) and np.array_equal(other.error, want.error)
    assert np.array_equal(other.inside, want.inside)


@pytest.mark.parametrize('case', ['monitor 0', 'one row', 'two pixels'])
def test_a_frame_with_no_map_to_make_gives_the_fill_and_no_pixel_under_any_band(case):
    """Fewer than 3 pixels with data, or all on one line, make no triangulation. A frame whose monitor read 0 (every
    pixel inf) is one; before #840 its map was NaN and a track went on past it. ``qmap`` gives every cell the fill,
    none inside the data and an empty W, so it never raises: a cut is the fill with a 0 error, ``band_moments`` finds
    no pixel under the band, and ``remap`` of another frame makes that frame's own map (#840's review)."""
    g = _geometry()
    rng = np.random.default_rng(15)
    d = rng.poisson(30.0, (g.nrows, g.ncols)).astype(float)
    with np.errstate(divide='ignore', invalid='ignore'):
        if case == 'monitor 0':
            d, e = d / 0.0, np.sqrt(d) / 0.0
        else:
            d[1:, :] = -1.0                                    # every row masked but the first
            if case == 'two pixels':
                d[0, 2:] = -2.0
            e = np.sqrt(d)
    m = gisaxs.qmap(d, e, g)
    assert np.all(m.data == gisaxs.FILL) and np.all(m.error == gisaxs.FILL)
    assert not m.inside.any() and m.W.shape == (m.qxy.size, g.nrows * g.ncols) and m.W.nnz == 0
    assert not m.good.any()                                    # no pixel is used: none counts as data
    c = gisaxs.cut(m, 'H', (m.qz[10, 0], m.qz[40, 0]))
    assert np.allclose(c[:, 1], 31 * gisaxs.FILL, rtol=1e-12, atol=0) and np.all(c[:, 2] == 0.0)
    bm = gisaxs.band_moments(m, 'V', (m.qxy[0, 5], m.qxy[0, 30]))
    assert bm.no_pixel and np.isnan(bm.y) and np.isnan(bm.var_y)
    full = rng.poisson(30.0, (g.nrows, g.ncols)).astype(float)
    e_full = np.sqrt(full)
    again = gisaxs.remap(m, full, e_full)
    assert again.inside.any() and np.array_equal(again.data, gisaxs.qmap(full, e_full, g).data)


def test_experiment_gisaxs_of_a_frame_with_masked_pixels_is_finite_where_there_are_data(tmp_path):
    """Through ``Experiment.gisaxs``, ``gisaxs_cut`` and ``gisaxs_track``, from frames on disk: one frame of the
    synthetic beamtime rewritten with a -2 pixel and a -1 gap, as the private frames of #840 have them."""
    import synth
    from lss_core.experiment import Experiment
    spec = synth.make_dataset(tmp_path)
    exp = Experiment(spec)
    frames = exp.frames([2])
    from lss_core.images import read_pilatus
    img = np.array(read_pilatus(frames[0].path), dtype=np.int32)
    img[BAD_PIXEL] = -2
    img[:, GAP_COLUMNS] = -1
    synth.write_pilatus_tif(frames[0].path, img)
    exp = Experiment(spec)                                     # read again: no cached frame
    for points in ({2: [0]}, {2: [0, 1, 2]}):
        with np.errstate(invalid='ignore'):                    # TwoDDetector's √counts of a -2 (the frame's σ)
            m = exp.gisaxs([2], points=points)
            c = exp.gisaxs_cut([2], 'H', (m.qz[10, 0], m.qz[40, 0]), points=points)
        inside = m.inside
        assert np.all(np.isfinite(m.data[inside])) and np.all(np.isfinite(m.error[inside])), points
        assert np.all(np.isfinite(c.data)), points
    with np.errstate(invalid='ignore'):
        t = exp.gisaxs_track([2], 'H', (m.qz[10, 0], m.qz[40, 0]), points={2: [0, 1, 2]})
    assert np.all(np.isfinite(t.y)) and np.all(np.isfinite(t.sigma)) and np.all(np.isfinite(t.position_sigma))
