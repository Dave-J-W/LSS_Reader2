"""GISAXS: a frame's q map, the cuts of the map and the export, as the main window makes them.

The q map of the main window's "Show GISAXS" (``MainWindow.showPilGISAXS``), moved here (#399 part 5, the GISAXS
experiment of the experiment layout) so that the window and the layout make one number:

- ``Geometry``: what the map is made from, a frozen dataclass of the frame's geometry (distance, direct beam, angles,
  wavelength, pixel size, shape).
- ``qmap``: the frame's pixels placed at their (Qxy, Qz), then regridded linearly (scipy's ``griddata``, 1e-10 outside
  the data) onto a rectangular grid, as many Qxy bins as columns (``GISAXSMap``).
- ``GISAXSMap.W``: the same regridding as a sparse weight matrix, cells × pixels, from the Delaunay triangulation's
  barycentric coordinates: ``apply(values)`` is ``griddata(..., 'linear', fill_value=1e-10)`` of any frame's values,
  to rounding (1e-12). The map's data and error are made by scipy's ``griddata`` itself, as the window made them; W is
  there for what a cut's exact error needs (the cells share pixels).
- ``cut``, ``cut_covariance``: the GISAXS view's two cuts, a band summed and its exact error, and the cut points' covariance.
- ``save``: the window's Export (``_gisaxs.txt``).
- ``script`` and ``items``: the recipe ``exp.gisaxs(...)`` that lss_core.live remakes, and the workbook item (kind
  'gisaxs map': the recipe and a small ``summary``, no grid; the grid is written only by ``save``).

``Experiment.gisaxs`` reads and normalises the frames from disk and calls ``qmap``; the window calls ``qmap`` with the
frames it holds.

**The geometry is the window's** (#399 part 5, ruling 1), so that the layout and the window give one number:

- Vertical: the sample-detector distance ``distance`` and the direct beam's row, β = arctan(−(y_c − row) · pixel /
  distance) + arcsin(2 sin α − sin α_true).
- Horizontal: Det_Th plus arctan(−(x_c − column) · pixel / ``h_distance``), where ``h_distance`` (``horizontal_distance``)
  is the S4–S5 pinhole distance when the pinhole box is ticked and Det_Th is above 1°, and ``distance`` otherwise, as
  ``Experiment.cut`` and ``lss_core.pinhole`` take it (#682, the owner's a2 of 2026-12-20, provisional: until then the
  map took the pinhole distance at every Det_Th, and a GISAXS map's Det_Th is under 1°).
- The direct beam, from the SPEC header, is column ``ncols`` − 1 − DBPos[1] and row DBPos[0], as ``Experiment.cut``
  takes it (the window's GISAXS code also has a line that says ``ncols`` − DBPos[1], but it fails on a list and its
  error is swallowed: what the window has always used is the other).

**The cuts** sum every bin of the band, both ends included (as ``Experiment.cut`` does for pixels since #605;
the window's cut summed up to, but not including, the last bin at or below the upper limit).

**The cut's error is exact** (#399 part 5, ruling 2). Neighbouring cells interpolate the same pixels, so their errors
are not independent and adding the map's per-cell σ in quadrature (the window's cut) was wrong, too small in a qz cut (V, summed across
Qxy, where the cells are finer than the pixels and share them) and too large in a qy cut (H, summed down Qz, whose
grid rows match the pixel rows, so each cell interpolates two neighbouring pixels of its row and averages their noise). A band's sum is
Σ_p a_p d_p, a_p = Σ_{cells c of the band} W_cp, and for independent pixels its variance is Σ_p a_p² σ_p². Cells
outside the data's hull take the constant ``FILL``: it adds to the sum and nothing to the error. σ_p is the frame's
pixel error as ``qmap`` was given it, kept on the map (``pixel_error``): the counting part, which is the whole error
the map carries. ``Experiment.gisaxs`` and the window pass no per-frame monitor term (lss_core.errors.MonitorTerms) to
``qmap``, so nothing fully correlated across a frame is left out of it here; a map made from errors that carried such a
term would need it added linearly, which this cut does not do. ``cut_covariance`` is the covariance of the cut's
points from the same W. The map's own σ per cell stays the window's (the σ regridded linearly)."""

import os
from dataclasses import dataclass, field, replace

import numpy as np
from scipy import sparse
from scipy.spatial import QhullError

COLUMNS = ['Qxy', 'Qz', 'I', 'dI']
FORMAT = '%.4e\t%.4e\t%.4e\t%.4e'          # the window's Export
FILL = 1e-10                                 # what the regridding gives outside the data
MAP_DEFAULTS = (('raw_counts', False), ('distance', None), ('db_pos', None), ('pinhole', True), ('errors', None),
                ('absfac', None), ('monitor_gain', True), ('per_photon', False), ('background', None),
                ('background_factor', 1.0), ('ignore_negative', False),
                ('divide_by', None),      # ``script``'s keywords, in its order; divide_by (#921) only when not Monc
                ('pre', None))            # #933: a PreReduction in place of absfac ... divide_by (lss_core.prereduce)
DIRECTIONS = ('H', 'V')                      # H: a qy cut (a band in Qz); V: a qz cut (a band in Qxy)


@dataclass(frozen=True)
class Geometry:
    """What a frame's q map is made from: ``distance`` the sample-detector distance (mm) of the vertical angle,
    ``h_distance`` the distance (mm) of the horizontal angle (the S4–S5 pinhole distance, or ``distance``), the direct
    beam's column ``xcenter`` and row ``ycenter`` (pixels), ``alpha`` the nominal incidence and ``truealpha`` the true
    one (rad), ``dth`` the detector's in-plane angle (rad), ``wavelength`` (Å), ``pix_size`` (mm) and the frame's
    ``ncols`` and ``nrows``."""
    distance: float
    xcenter: float
    ycenter: float
    h_distance: float
    alpha: float
    truealpha: float
    dth: float
    wavelength: float
    pix_size: float
    ncols: int
    nrows: int


PINHOLE_MIN_DTH_DEG = 1.0          # Det_Th (deg) above which the pinhole distance is taken (Experiment.cut, pinhole)


def horizontal_distance(distance, pinhole_distance, dth, pinhole=True):
    """The distance (mm) of a GISAXS map's horizontal angle (``Geometry.h_distance``): ``pinhole_distance`` (the S4–S5
    distance, ``lss_core.experiment.pinhole_distance``) when ``pinhole`` and the detector's in-plane angle ``dth``
    (rad) is above PINHOLE_MIN_DTH_DEG, else ``distance`` (the header's S2D_Dist, or a typed one). #682 (the owner's
    a2 of 2026-12-20, provisional: "A2 but provisional since I don't really understand"): below Det_Th 1° the map
    takes the sample-detector distance, as ``Experiment.cut`` and ``lss_core.pinhole`` do there; the window and
    ``Experiment.gisaxs_frame`` both take it from here. It may be revisited when a direct-beam frame or a user's own
    calibration at a GISAXS setup is at hand."""
    if pinhole and abs(np.degrees(float(dth))) > PINHOLE_MIN_DTH_DEG:
        return float(pinhole_distance)
    return float(distance)


@dataclass
class GISAXSFrame:
    """The frame a GISAXS map is made from, before it is regridded (``Experiment.gisaxs_frame``): ``data`` and ``error``
    (rows × columns, per Monc or raw counts, the background subtracted, several frames summed as the map takes
    them), the ``geometry`` of the first frame, the frames' ``labels`` ('S# 1_F# 0'), the ``scans``, the ``settings``
    and each frame's ``monitor`` (Monc) and ``absorber`` number."""
    data: np.ndarray
    error: np.ndarray
    geometry: Geometry
    labels: list
    scans: list
    settings: dict
    monitor: list = field(default_factory=list)
    absorber: list = field(default_factory=list)
    provenance: object = field(default=None, repr=False, compare=False)     # lss_core.prereduce.Provenance (#938)


@dataclass
class GISAXSMap:
    """A GISAXS q map (``qmap``): ``qxy`` and ``qz`` the 2-D meshes of the grid's cells (Å⁻¹; Qz down the rows, Qxy
    across the columns), ``data`` and ``error`` the regridded intensity and σ (1e-10 outside the data), ``extent``
    [Qxy first, Qxy last, Qz first, Qz last], ``W`` the weight matrix (scipy.sparse CSR, cells × pixels, made on first
    use: a frame's ``values.ravel()`` regridded is ``W @ values.ravel()`` in the cells ``inside`` the data, ``apply``
    fills the rest),
    ``geometry`` what it was made from, and, when ``Experiment.gisaxs`` made it, the frames' ``labels`` ('S# 1_F# 0'),
    the ``scans``, the ``settings`` and the ``recipe`` that lss_core.live remakes; ``pixel_data`` and ``pixel_error`` the frame's values and σ that
    ``qmap`` was given (flat)."""
    qxy: np.ndarray
    qz: np.ndarray
    data: np.ndarray
    error: np.ndarray
    extent: list
    geometry: Geometry
    labels: list = field(default_factory=list)
    scans: list = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    recipe: str = ''
    pixel_data: object = field(default=None, repr=False)    # the frame's values and σ (flat, as ``ravel()``), kept by
    pixel_error: object = field(default=None, repr=False)   # qmap: what a cut's exact error is made from
    _tri: object = field(default=None, repr=False)          # the pixels' Delaunay triangulation, kept by qmap
    _weights: object = field(default=None, repr=False)      # (W, inside), made on first use
    _index: object = field(default=None, repr=False)        # the flat indices of the pixels triangulated (``qmap``:
                                                            # those with data), None for every pixel
    provenance: object = field(default=None, repr=False, compare=False)     # lss_core.prereduce.Provenance (#938)

    def _made(self):
        if self._weights is None and self._index is not None and len(self._index) == 0:
            npix = self.geometry.nrows * self.geometry.ncols      # no pixel with data (``qmap``): no weights at all
            self._weights = (sparse.csr_matrix((self.qxy.size, npix)), np.zeros(self.qxy.shape, bool))
        if self._weights is None:
            if self._tri is None:
                raise ValueError('this map holds no triangulation: it was not made by qmap')
            cells = np.column_stack((self.qxy.ravel(), self.qz.ravel()))
            W, inside = weights(self._tri, cells, self._index, self.geometry.nrows * self.geometry.ncols)
            self._weights = (W, inside.reshape(self.qxy.shape))
        return self._weights

    @property
    def good(self):
        """Which pixels of the frame are data (flat, as ``ravel()``): every one but those ``qmap`` left out, whose
        value or σ was not finite (a detector's masked pixels, #840), and every one when no map could be made of
        those left (fewer than 3, or all on one line)."""
        n = self.geometry.nrows * self.geometry.ncols
        if self._index is None:
            return np.ones(n, bool)
        out = np.zeros(n, bool)
        out[self._index] = True
        return out

    @property
    def ready(self):
        """True once the regridding weights are made (a cut or ``apply`` then starts at once)."""
        return self._weights is not None

    def prepare(self, progress=None):
        """Make the regridding weights now (the work of the first cut or ``apply``: ``find_simplex`` over every cell)
        and return this map, so that a worker can do it off the window's thread. ``progress`` (lss_core.progress): checked
        once before the build, so that Cancel stops it before it starts."""
        if progress is not None:
            progress.check()
        self._made()
        return self

    @property
    def W(self):
        """The weight matrix (scipy.sparse CSR, cells × pixels), made on first use from the triangulation ``qmap``
        kept (the map itself is made without it)."""
        return self._made()[0]

    @property
    def inside(self):
        """Which cells lie inside the data's hull (the others take ``FILL``), shaped as the grid."""
        return self._made()[1]

    def apply(self, values):
        """``values`` (a frame's pixels, any shape of the frame's size) regridded to the map's cells, as scipy's
        ``griddata`` (linear, 1e-10 outside the data) does, through ``W``."""
        out = self.W @ np.ravel(np.asarray(values, float))
        out[~self.inside.ravel()] = FILL
        return out.reshape(self.qxy.shape)

    def save(self, path_prefix):
        """Export the map as the window does (``save``); returns the path written."""
        return save(path_prefix, self)


def pixel_q(g):
    """(Qxy, Qz) of every pixel of a frame, two (rows, columns) arrays: the window's arithmetic."""
    pix_x = np.arange(0, g.ncols)
    pix_y = np.arange(0, g.nrows)
    beta = (np.arctan(-(g.ycenter - pix_y) * g.pix_size / g.distance)
            + np.arcsin(2 * np.sin(g.alpha) - np.sin(g.truealpha)))                      # beta in rad
    theta = g.dth + np.arctan(-(g.xcenter - pix_x) * g.pix_size / g.h_distance)         # dth in rad
    theta, beta = np.meshgrid(theta, beta)
    # cos²α + cos²β − 2 cosα cosβ cos2θ = (cosα − cosβ)² + 2 cosα cosβ (1 − cos2θ) is never negative, but rounding takes
    # it a hair below 0 at the pixel where β = α and 2θ = 0: its square root was NaN there, and the bin count from the
    # Qxy span then raised (real frames with the direct beam on them, 2026-12-15). Clamped at 0: no other pixel changes
    arg = (np.cos(g.truealpha) ** 2 + np.cos(beta) ** 2 - 2 * np.cos(g.truealpha) * np.cos(beta) * np.cos(theta))
    qxy = 2.0 * np.pi / g.wavelength * np.sqrt(np.maximum(arg, 0.0))
    qz = 2.0 * np.pi / g.wavelength * (np.sin(g.truealpha) + np.sin(beta))
    return qxy, qz


def grid(qxy_pix, qz_pix):
    """The cells' (Qxy, Qz) meshes for the pixels' ``qxy_pix``, ``qz_pix``: as many Qxy bins as columns, scaled by the
    whole image's Qxy span over the first row's (last column − first). |Qxy| folds at the direct beam: with the beam
    centred the two ends have the same Qxy (zero: OverflowError), right of the centre the last the smaller (a
    negative count: ValueError). So the size of that difference is used, and the row's full span (max − min) when it
    is zero; unchanged left of the centre. Qz: the first column's."""
    row = qxy_pix[0]
    row_span = abs(row[-1] - row[0])
    if not (row_span > 0 and np.isfinite(row_span)):
        row_span = np.ptp(row)
    nqxy = len(row)
    if row_span > 0 and np.isfinite(row_span):
        nqxy = max(2, int(nqxy * (np.max(qxy_pix) - np.min(qxy_pix)) / row_span))
    qxyrange = np.linspace(np.min(qxy_pix), np.max(qxy_pix), nqxy)
    return np.meshgrid(qxyrange, qz_pix[:, 0])


def weights(tri, cells, index=None, npix=None):
    """(W, inside): the linear interpolation on the Delaunay triangulation ``tri`` (scipy.spatial.Delaunay of the
    pixels' (Qxy, Qz), in the order of the frame's ``ravel()``) as a sparse matrix, one row per cell of ``cells``
    ((N, 2): Qxy, Qz) and one column per pixel: a cell inside a triangle takes its three corners at their barycentric
    coordinates, the rows of cells outside the data are empty (``inside`` False; they take ``FILL``). The simplex is
    found as scipy's ``griddata`` finds it, so ``W @ values`` is its result to rounding. ``index``: where ``tri`` holds
    only some of the frame's pixels (``qmap`` leaves the masked ones out, #840), their flat indices in the frame; W
    then has ``npix`` columns, one per pixel of the frame, and a pixel left out has an empty one."""
    simplex = tri.find_simplex(cells)
    inside = simplex >= 0
    where = np.nonzero(inside)[0]
    s = simplex[inside]
    transform = tri.transform[s]                                       # (n, 3, 2): inverse matrix, then the origin
    b = np.einsum('nij,nj->ni', transform[:, :2, :], cells[inside] - transform[:, 2, :])
    bary = np.column_stack((b, 1.0 - b.sum(axis=1)))
    vertices = tri.simplices[s]
    if index is not None:
        vertices = np.asarray(index)[vertices]
    if npix is None:
        npix = len(tri.points)
    W = sparse.csr_matrix((bary.ravel(), (np.repeat(where, 3), vertices.ravel())), shape=(len(cells), npix))
    return W, inside


def qmap(data, error, geometry):
    """The window's GISAXS q map (moved from ``MainWindow.showPilGISAXS``): the frame ``data`` (σ ``error``, rows ×
    columns, as normalised) regridded onto a rectangular (Qxy, Qz) grid of ``geometry`` (a ``Geometry``), linearly
    (``griddata``, ``fill_value`` 1e-10), data and error each; with the weight matrix ``W`` of the same regridding.
    Returns a ``GISAXSMap``.

    **Masked pixels** (#840): a pixel whose value or σ is not finite is not data and is left out of the triangulation,
    so the cells around it interpolate the pixels that are (as the reflectivity boxes fill a masked pixel in from the
    others, #463). They are a Pilatus's pixels with no count: camserver's -2 and the 1M's module gaps (-1), whose σ,
    the square root of the count, is NaN; before, each made the σ of every cell around it NaN. The grid is the
    geometry's, as before; a frame with every pixel finite gives the map it gave before, bit for bit."""
    from . import gid
    g = geometry
    data, error = np.asarray(data), np.asarray(error)
    if data.shape != (g.nrows, g.ncols) or error.shape != data.shape:
        raise ValueError('the frame is %s (σ %s), the geometry says %d rows × %d columns'
                         % (data.shape, error.shape, g.nrows, g.ncols))
    qxy_pix, qz_pix = pixel_q(g)
    qxy, qz = grid(qxy_pix, qz_pix)
    good = (np.isfinite(data) & np.isfinite(error)).ravel()
    index = None if good.all() else np.flatnonzero(good)
    extent = [qxy[0][0], qxy[0][-1], qz[0][0], qz[-1][0]]
    if index is None:
        points = (qxy_pix.ravel(), qz_pix.ravel())
        values, sigmas = data.ravel(), error.ravel()
    else:
        points = (qxy_pix.ravel()[index], qz_pix.ravel()[index])
        values, sigmas = data.ravel()[index], error.ravel()[index]
    held = {}                                       # the triangulation, made once for the data, σ and W
    try:
        if index is not None and len(index) < 3:
            raise QhullError('fewer than 3 pixels with data')
        binned = gid.griddata(points, values, (qxy, qz), method='linear', fill_value=FILL, triangulation=held)
        binned_err = gid.griddata(points, sigmas, (qxy, qz), method='linear', fill_value=FILL, triangulation=held)
    except QhullError:
        # no map can be made of the pixels with data: fewer than 3, or all on one line (a frame whose monitor read 0,
        # every pixel inf; #840's review): every cell the fill, none inside the data, W empty. A cut of it is the
        # fill with a 0 error, and a track's band finds no pixel under it (``band_moments``: no_pixel), as before,
        # when such a frame gave NaN cells, the track went on past it
        fill = np.full(qxy.shape, FILL)
        return GISAXSMap(qxy, qz, fill, fill.copy(), extent, g, pixel_data=data.ravel().astype(float),
                         pixel_error=error.ravel().astype(float), _index=np.zeros(0, np.intp))
    return GISAXSMap(qxy, qz, binned, binned_err, extent, g, pixel_data=data.ravel().astype(float),
                     pixel_error=error.ravel().astype(float), _tri=held['tri'], _index=index)


def _pixel_var(m):
    """The frame's pixel variances σ_p² (flat), 0 at the pixels ``qmap`` left out (no weight reaches them, and their
    σ is NaN: a sum over every pixel would be NaN, #840)."""
    v = np.asarray(m.pixel_error, float) ** 2
    return np.where(m.good, v, 0.0)


def _band(m, direction, range):
    """(axis, cells): the cut's x axis and, for each of its N points, the grid cells of the band ((N, k) indices into the
    flattened grid): every bin whose axis value lies in [low, high], both ends included (#605's rule for pixel cuts)."""
    if direction not in DIRECTIONS:
        raise ValueError('direction: one of %s, not %r' % (', '.join(DIRECTIONS), direction))
    low, high = float(range[0]), float(range[1])
    ncell = np.arange(m.qxy.size).reshape(m.qxy.shape)
    if direction == 'H':
        inside = np.nonzero((m.qz[:, 0] >= low) & (m.qz[:, 0] <= high))[0]
        if not len(inside):
            raise ValueError('no Qz bin lies in the band %g to %g' % (low, high))
        return m.qxy[0, :], ncell[inside, :].T
    inside = np.nonzero((m.qxy[0, :] >= low) & (m.qxy[0, :] <= high))[0]
    if not len(inside):
        raise ValueError('no Qxy bin lies in the band %g to %g' % (low, high))
    return m.qz[:, 0], ncell[:, inside]


def _band_weights(m, cells):
    """(N, pixels) sparse: row i the sum of W's rows over the band cells of cut point i, a_p of that point."""
    n, k = cells.shape
    select = sparse.csr_matrix((np.ones(cells.size), (np.repeat(np.arange(n), k), cells.ravel())),
                               shape=(n, m.qxy.size))
    return (select @ m.W).tocsr()


def cut(m, direction, range):
    """(N, 3): the GISAXS view's cut of ``m`` (a ``GISAXSMap``): x, the band summed, its error. ``direction`` 'H': a
    qy cut, along Qxy, the band a (low, high) range in Qz; 'V': a qz cut, along Qz, the band a range in Qxy. The band
    is every bin whose axis value lies in [low, high], both ends included (as ``Experiment.cut`` does for pixels since
    #605; the window's cut left the last bin out). The sum is the map's cells'. The error is exact: the variance of the
    sum, Σ_p a_p² σ_p², from the weight matrix and the frame's pixel σ (see the module's docstring), not the cells' σ
    added in quadrature, which ignored that neighbouring cells share pixels."""
    axis, cells = _band(m, direction, range)
    a = _band_weights(m, cells)
    var = a.multiply(a) @ _pixel_var(m)
    return np.column_stack((axis, np.sum(m.data.ravel()[cells], axis=1), np.sqrt(var)))


def cut_covariance(m, direction, range):
    """(N, N): the covariance of the cut's N points (``cut``'s band and axis), C = A diag(σ²) Aᵀ with row i of A the sum
    of W's rows over the band cells of point i, σ the frame's pixel errors. Its diagonal is ``cut``'s σ²."""
    _axis, cells = _band(m, direction, range)
    a = _band_weights(m, cells)
    return (a @ sparse.diags(_pixel_var(m)) @ a.T).toarray()


def save(path_prefix, m):
    """Write ``m``'s cells as the window's GISAXS Export, ``<path_prefix>_gisaxs.txt``: a row per cell, Qz down the
    rows then Qxy along them, columns Qxy, Qz, I, σ as '%.4e' tab separated. Returns the path written. ``m`` needs
    only ``qxy``, ``qz``, ``data`` and ``error`` (the window's four arrays)."""
    path = os.fspath(path_prefix) + '_gisaxs.txt'
    rows = np.column_stack([np.ravel(np.asarray(a, float)) for a in (m.qxy, m.qz, m.data, m.error)])
    np.savetxt(path, rows, fmt=FORMAT)
    return path


def _plain_background(background):
    """``background`` as a recipe writes it: None, {scan: [points]} or [scans], in Python ints."""
    if not background:
        return None
    if isinstance(background, dict):
        return {int(s): [int(p) for p in pts] for s, pts in sorted(background.items(), key=lambda kv: int(kv[0]))}
    return sorted(int(s) for s in background)


def _map_kw(raw_counts, distance, db_pos, pinhole, errors, absfac, monitor_gain, per_photon, background,
            background_factor, ignore_negative, divide_by=None, pre=None):
    """The keywords of ``exp.gisaxs(...)`` as a recipe writes them, a list of 'name=value' texts. ``divide_by``
    (#921) is written only when it is not Monc, so that every recipe written before reads as it did. ``pre`` (#933,
    a PreReduction): its keywords in place of ``absfac`` ... ``divide_by`` (lss_core.prereduce.recipe), and
    ``pre=PreReduction(...)`` where they cannot say all of it."""
    from .errors import as_model, script_kw
    from . import divisor, prereduce
    nkw, extra = prereduce.recipe(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon,
                                  divide_by=divide_by)
    absfac, monitor_gain, per_photon, divide_by = (nkw['absfac'], nkw['monitor_gain'], nkw['per_photon'],
                                                   nkw['divide_by'])
    more = [divisor.script_kw(divide_by)] if divisor.script_kw(divide_by) else []
    if extra:
        more.append(extra)
    return ['raw_counts=%r' % bool(raw_counts),
            'distance=%r' % (None if distance is None else float(distance),),
            'db_pos=%r' % (None if db_pos is None else (float(db_pos[0]), float(db_pos[1])),),
            'pinhole=%r' % bool(pinhole), script_kw(as_model(errors)), 'absfac=%r' % (absfac,),
            'monitor_gain=%r' % bool(monitor_gain), 'per_photon=%r' % bool(per_photon),
            'background=%r' % (_plain_background(background),),
            'background_factor=%r' % float(background_factor), 'ignore_negative=%r' % bool(ignore_negative)] + more


def script(spec, scans, raw_counts=False, distance=None, db_pos=None, pinhole=True, errors=None, absfac=None,
           monitor_gain=True, per_photon=False, background=None, background_factor=1.0, ignore_negative=False,
           divide_by=None, pre=None):
    """The recipe of a GISAXS map, which lss_core.live remakes: ``gisaxs = exp.gisaxs(scans, raw_counts=...,
    distance=..., db_pos=..., pinhole=..., errors=..., absfac=..., monitor_gain=..., per_photon=...,
    background=..., background_factor=..., ignore_negative=...)`` and ``gisaxs.save('<SPEC name>')``. Every keyword
    ``Experiment.gisaxs`` reads is named, always, but ``points`` and ``progress`` (live carries a series that grows,
    and a remake is not stopped), ``background=None`` for none, so that a default changed later does not change a
    remake; ``errors`` as lss_core.errors.script_kw writes it (None: today's default model, named)."""
    kw = _map_kw(raw_counts, distance, db_pos, pinhole, errors, absfac, monitor_gain, per_photon, background,
                 background_factor, ignore_negative, divide_by, pre)
    name = os.path.basename(str(spec)) if spec else 'result'
    return 'gisaxs = exp.gisaxs(%r, %s)\ngisaxs.save(%r)' % (sorted(int(s) for s in scans), ', '.join(kw), name)


def cut_script(spec, scans, direction, range, **settings):
    """The recipe of a cut of the map, which lss_core.live remakes: ``gisaxs_cut = exp.gisaxs_cut(scans, direction,
    (low, high), <the map's keywords as ``script`` writes them>)`` and ``gisaxs_cut.save('<SPEC name>')``.
    ``settings``: the keywords of ``script`` (the map's), with its defaults."""
    if direction not in DIRECTIONS:
        raise ValueError('direction: one of %s, not %r' % (', '.join(DIRECTIONS), direction))
    kw = _map_kw(*[settings.pop(k, d) for k, d in MAP_DEFAULTS])
    if settings:
        raise TypeError('unknown map keywords: %s' % ', '.join(sorted(settings)))
    name = os.path.basename(str(spec)) if spec else 'result'
    return 'gisaxs_cut = exp.gisaxs_cut(%r, %r, (%r, %r), %s)\ngisaxs_cut.save(%r)' % (
        sorted(int(s) for s in scans), str(direction), float(range[0]), float(range[1]), ', '.join(kw), name)


def summary(m):
    """What the workbook keeps of the map ``m`` in place of its grid (``items``): ``shape`` [Qz rows, Qxy columns],
    ``extent`` (the map's: Qxy first, Qxy last, Qz first, Qz last), ``qxy_range`` and ``qz_range`` [min, max] (1/Å),
    ``cells`` (all of them) and ``finite_cells`` (I and σ both finite), ``total`` (Σ I over the finite cells, the 1e-10
    fill of the cells outside the data included) and the ``geometry`` the map was made with (``Geometry``'s fields).
    Plain Python numbers, so that it is written as JSON."""
    from dataclasses import asdict
    data, error = np.asarray(m.data, float), np.asarray(m.error, float)
    finite = np.isfinite(data) & np.isfinite(error)
    qxy, qz = np.asarray(m.qxy, float), np.asarray(m.qz, float)
    geometry = {k: (int(v) if isinstance(v, (int, np.integer)) else float(v)) for k, v in asdict(m.geometry).items()}
    return dict(shape=[int(n) for n in data.shape], extent=[float(v) for v in m.extent],
                qxy_range=[float(np.nanmin(qxy)), float(np.nanmax(qxy))],
                qz_range=[float(np.nanmin(qz)), float(np.nanmax(qz))],
                cells=int(data.size), finite_cells=int(np.count_nonzero(finite)), total=float(np.sum(data[finite])),
                geometry=geometry)


def items(m, recipe):
    """The workbook items of the map ``m`` (kind 'gisaxs map', one): label 'GISAXS map', the settings with the map's
    ``summary`` under 'map_summary', and the ``recipe`` (``script``). **No grid:** the map (Qxy, Qz, I, σ per cell) is
    written only by Export (``save``, ``_gisaxs.txt``), and the recipe remakes it (lss_core.live). A whole grid in
    the workbook took seconds per save in the window's thread and megabytes per series (the final review of #399
    part 5, the GISAXS experiment of the experiment layout; the controller's ruling)."""
    return [dict(scans=list(m.scans), label='GISAXS map', settings=dict(m.settings, map_summary=summary(m)),
                 recipe=recipe)]


CUT_COLUMNS = {'H': ['Qxy', 'I', 'dI'], 'V': ['Qz', 'I', 'dI']}


@dataclass
class GISAXSCut:
    """A cut of a GISAXS q map (``Experiment.gisaxs_cut``): ``data`` (N, 3) x (Qxy for 'H', Qz for 'V'), the band summed
    and its exact error (``cut``), the ``direction`` and ``range`` (low, high) of the band, the ``scans`` and frame
    ``labels``, the map's ``settings``, ``map_recipe`` (what remakes the map) and ``recipe`` (what remakes this cut,
    ``cut_script``). ``map`` is the ``GISAXSMap`` it was cut from; ``covariance`` the (N, N) covariance of its points."""
    data: np.ndarray
    direction: str
    range: tuple
    scans: list
    labels: list
    settings: dict
    map_recipe: str
    recipe: str
    map: object = field(default=None, repr=False)
    summed_label: str = None        # 'S# 2' when several frames were summed (the file is then ``_sumcut.txt``)
    _covariance: object = field(default=None, repr=False)

    @property
    def covariance(self):
        """The covariance of the cut's points (``cut_covariance``), made on first use and kept."""
        if self._covariance is None:
            self._covariance = cut_covariance(self.map, self.direction, self.range)
        return self._covariance

    def save(self, name):
        """Write the cut as the other cuts are written (``lss_core.cuts.save``): ``name + 'S# 2_F# 0' + '_cut.txt'``, or
        ``name + 'S# 2' + '_sumcut.txt'`` for summed frames. Returns the paths."""
        from . import cuts
        return cuts.save(name, [self.data], self.labels, self.summed_label)


def cut_items(c, recipe=None):
    """The workbook items of the cut ``c`` (kind 'gisaxs cut', one): label 'GISAXS cut, <direction> <low>:<high>' as the
    window labels its cuts, columns x (Qxy or Qz), I, dI, the settings and the ``recipe`` (default the cut's own)."""
    rec = c.recipe if recipe is None else recipe
    settings = dict(c.settings, direction=c.direction, range=[float(c.range[0]), float(c.range[1])])
    return [dict(scans=list(c.scans), data=np.asarray(c.data, float), columns=list(CUT_COLUMNS[c.direction]),
                 label='GISAXS cut, %s %g:%g' % (c.direction, c.range[0], c.range[1]), settings=settings,
                 recipe=rec)]


def make_cut(m, direction, range, spec, scans, **settings):
    """The ``GISAXSCut`` of the map ``m`` over ``range`` in ``direction`` (``cut``), with the recipe that remakes it
    (``cut_script`` of the SPEC file ``spec``, the ``scans`` and the map's keywords ``settings``) and the map's own
    labels, scans, settings and recipe: the one place a cut is assembled, for ``Experiment.gisaxs_cut`` and for a page
    that makes the cuts of a map it already holds. ``summed_label`` is 'S# <first scan>' when several frames were summed
    (the file is then ``_sumcut.txt``)."""
    data = cut(m, direction, range)
    band = (float(range[0]), float(range[1]))
    return GISAXSCut(data=data, direction=direction, range=band, scans=list(m.scans), labels=list(m.labels),
                     settings=dict(m.settings), map_recipe=m.recipe,
                     recipe=cut_script(spec, scans, direction, band, **settings), map=m,
                     summed_label='S# %d' % min(int(s) for s in scans) if len(m.labels) > 1 else None)


# ---------------------------------------------------------------- the band against time (Dynamics)
TRACK_TIMES = ('clock', 'exposure')       # as Experiment.burn's time=
TRACK_KIND = 'other'                      # the workbook kind: a time series with its trends, as the GIXOS track's
TRACK_COLUMNS = ['t', 'I', 'dI', 'dI_frame', 'position', 'dposition']


def remap(m, data, error):
    """The map of another frame of the geometry ``m`` was made at: ``data`` and ``error`` (the frame's rows × columns, as
    ``qmap`` takes them) regridded with ``m``'s triangulation and weight matrix, which depend on the geometry alone, so a
    series of frames taken at one geometry builds them once. The numbers are ``qmap``'s to rounding (``W @ values``
    is scipy's ``griddata``, 1e-12). The frame's labels, scans, settings, recipe and provenance are not carried over:
    the caller names them. A frame masked at other pixels than ``m``'s (``qmap`` leaves out the pixels with no finite value or
    σ, #840) has another triangulation: it gets a map of its own, ``qmap``'s."""
    g = m.geometry
    data, error = np.asarray(data, float), np.asarray(error, float)
    if data.shape != (g.nrows, g.ncols) or error.shape != data.shape:
        raise ValueError('the frame is %s (σ %s), the geometry says %d rows × %d columns'
                         % (data.shape, error.shape, g.nrows, g.ncols))
    if not np.array_equal((np.isfinite(data) & np.isfinite(error)).ravel(), m.good):
        return qmap(data, error, g)
    m.W                                                   # made here, so every map made from this one shares it
    return replace(m, data=m.apply(data), error=m.apply(error), labels=[], scans=[], settings={}, recipe='',
                   pixel_data=data.ravel().copy(), pixel_error=error.ravel().copy(), provenance=None)


@dataclass
class BandMoments:
    """What one frame's cut band gives (``band_moments``): ``y`` the cut's points summed and ``var_y`` its variance,
    ``position`` the intensity-weighted centroid of the points along the cut's axis (NaN where their sum is not
    above 0) and ``var_position`` its variance, and ``shared_y`` and ``shared_position`` the parts of the two
    variances that come from the ``shared`` pixel variance asked for (0 without one)."""
    y: float
    var_y: float
    position: float
    var_position: float
    shared_y: float = 0.0
    shared_position: float = 0.0
    no_pixel: bool = False          # no pixel lies under the band: y, var_y and the position are NaN


def band_moments(m, direction, range, shared=None):
    """The band's intensity and position in one frame's map ``m`` (a ``GISAXSMap`` with its pixel σ), as ``cut`` takes
    the band (``direction``, ``range``: every bin whose axis value lies in it, both ends included).

    **Intensity** y = Σ_i I_i, the cut's N points summed, so the band summed over the cut's axis too. Its variance is
    exact, from the cut's covariance C (``cut_covariance``): σ_y² = 1ᵀ C 1, which is not Σ σ_i²: the points share
    pixels. Written through A (point i of the cut is Σ_p A_ip d_p) it is Σ_p (Σ_i A_ip)² σ_p², which needs no N × N
    matrix.

    **Position** x̄ = Σ x_i I_i / Σ I_i, the intensity-weighted centroid along the cut's axis (Qxy for 'H', Qz for
    'V'), a moment of the points, so model-free: no fit, no threshold, and it moves with whatever lies under the
    band, the background included. Its variance is the delta method on the cut's full covariance, gᵀ C g with
    g_i = (x_i − x̄) / Σ I, again through A: Σ_p (Σ_i A_ip g_i)² σ_p². Where Σ I is not above 0 the centroid is not
    defined: ``position`` and ``var_position`` are NaN (a ratio of sums that may have either sign has no meaning
    as a position).

    **No pixel under the band:** where every weight of the band's points is 0 (all its bins lie outside the data's
    hull, so the sum is only the fill, N × 1e-10, and its variance exactly 0), nothing was measured: ``y``,
    ``var_y``, the position and their variances are NaN and ``no_pixel`` is True. No threshold: the test is that no
    pixel has any weight.

    ``shared``: the variance (per pixel, flat, as ``m.pixel_error ** 2``) of a part of the frame's error that other
    frames share (the background subtracted from every frame), pushed through the same weights; its parts of the two
    variances are returned beside them."""
    axis, cells = _band(m, direction, range)
    a = _band_weights(m, cells)
    var_pix = _pixel_var(m)
    shared = None if shared is None else np.where(m.good, np.asarray(shared, float).ravel(), 0.0)
    intensity = np.sum(m.data.ravel()[cells], axis=1)
    y = float(np.sum(intensity))
    u = np.asarray(a.sum(axis=0)).ravel()                  # Σ_i A_ip: the pixel's weight in the sum
    if not np.any(u):
        return BandMoments(np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, True)
    var_y = float(np.sum(u ** 2 * var_pix))
    shared_y = 0.0 if shared is None else float(np.sum(u ** 2 * shared))
    position = var_x = shared_x = np.nan
    if np.isfinite(y) and y > 0:
        position = float(np.sum(axis * intensity) / y)
        v = a.T @ ((axis - position) / y)                  # Σ_i A_ip g_i
        var_x = float(np.sum(v ** 2 * var_pix))
        shared_x = 0.0 if shared is None else float(np.sum(v ** 2 * shared))
    return BandMoments(y, var_y, position, var_x, shared_y, shared_x)


@dataclass
class Track:
    """A GISAXS band's intensity and position frame by frame (``Experiment.gisaxs_track``): per frame (``frames``,
    (scan, point); ``labels`` 'S# 1_F# 0'), ``t`` (s, on the axis ``time``: 'clock' or 'exposure'), ``y`` the band
    summed over the frame's cut with ``sigma`` its whole exact error, ``sigma_frame`` its part independent from frame to
    frame and ``shared`` the part the one background subtracted gives it (σ² = σ_frame² + shared²; 0 without a
    background). ``shared`` is an array, one value per frame, unlike ``gioxs.Track.shared``, a number: each frame's map
    regrids B with its own geometry, so the part is the same in every frame only where the frames share one geometry.
    Where they differ it is only partly common, and ``sigma_frame`` (what ``compare`` is given) leaves out all of
    ``shared`` including the uncommon remainder, a slight understatement. ``position``
    the intensity-weighted centroid of the cut's points along its axis (Qxy for 'H', Qz for 'V'; NaN where the band's
    sum is not above 0, the ``notes`` say so) with ``position_sigma`` its whole error. ``direction`` and ``band``
    (low, high) as ``cut``; the ``background`` ({scan: [points]}, None: none) and its factor; ``settings`` the map's;
    ``compare`` lss_core.trends.compare(t, y, sigma_frame) with its defaults; ``recipe`` the call that lss_core.live
    remakes; ``notes`` how the times were read and what was left out; ``provenance`` (#961 row 8) the
    lss_core.prereduce.Provenance of the frames it read, each as its map took it, the background's part beside them."""
    scans: list
    t: np.ndarray
    y: np.ndarray
    sigma: np.ndarray
    sigma_frame: np.ndarray
    shared: np.ndarray
    position: np.ndarray
    position_sigma: np.ndarray
    labels: list
    frames: list
    band: tuple
    direction: str
    time: str
    background: object
    background_factor: float
    compare: object
    settings: dict = field(default_factory=dict)
    recipe: str = ''
    notes: list = field(default_factory=list)
    provenance: object = field(default=None, repr=False, compare=False)     # lss_core.prereduce.Provenance (#961)


def track_script(spec, scans, direction, range, time='clock', **settings):
    """The recipe of a GISAXS track, which lss_core.live remakes: ``gisaxs_track = exp.gisaxs_track(scans, direction,
    (low, high), time=..., <the map's keywords as ``script`` writes them>)``. Every keyword the call reads but ``points``
    and ``progress`` is named, ``background=None`` for none, so that a default changed later does not change a
    remake. ``settings``: the keywords of ``script`` (the map's), with its defaults."""
    if direction not in DIRECTIONS:
        raise ValueError('direction: one of %s, not %r' % (', '.join(DIRECTIONS), direction))
    if time not in TRACK_TIMES:
        raise ValueError('time: one of %s, not %r' % (', '.join(TRACK_TIMES), time))
    kw = _map_kw(*[settings.pop(k, d) for k, d in MAP_DEFAULTS])
    if settings:
        raise TypeError('unknown map keywords: %s' % ', '.join(sorted(settings)))
    return 'gisaxs_track = exp.gisaxs_track(%r, %r, (%r, %r), time=%r, %s)' % (
        sorted(int(s) for s in scans), str(direction), float(range[0]), float(range[1]), str(time), ', '.join(kw))


def save_track(track, name, source=''):
    """Write the GISAXS track ``track`` as a burn test's pair (lss_core.trends.save_pair; File › Export… of
    GISAXS › Dynamics, #961 row 8): ``<name>_track.txt``, each frame's t, I, dI, dI_frame, position and dposition
    (``TRACK_COLUMNS``, the columns its workbook item holds) under a line naming ``source`` (the SPEC file's name),
    the track, its scans, its background and its notes, and ``<name>_track_trends.txt``, the trend models of its
    intensity. Returns the two paths."""
    from . import trends
    bg = ('background S# %s at factor %g' % (','.join(str(s) for s in sorted(track.background)),
                                             track.background_factor)
          if track.background else 'no background')
    label = track_label(track)
    head = '%s %s, scans %s, %s; %s' % (source, label, ','.join(str(s) for s in track.scans), bg,
                                        '; '.join(track.notes) or 'no notes')
    data = np.column_stack([track.t, track.y, track.sigma, track.sigma_frame, track.position, track.position_sigma])
    rows = trends.trend_rows([('intensity', track.compare)])
    return trends.save_pair(name, '_track', head, TRACK_COLUMNS, data, rows,
                            '%s %s: the trend fits of its intensity (one row per model)' % (source, label))


def track_label(track):
    """'GISAXS track, H 0.1:0.2': the workbook item's label, the cut's direction and band as the cut's own label has them."""
    return 'GISAXS track, %s %g:%g' % (track.direction, track.band[0], track.band[1])


def track_items(track, recipe=None):
    """[(kind, item, recipe)] of ``track``: one item of kind TRACK_KIND, columns t, I, dI, dI_frame, position and
    dposition, labelled by ``track_label``, with its settings, its trend comparison (the workbook's Trends sheet,
    quantity 'intensity', over the track's time axis) and the ``recipe`` (default the track's own)."""
    rec = track.recipe if recipe is None else recipe
    settings = dict(track.settings, band=[float(v) for v in track.band], direction=track.direction, time=track.time,
                    background=track.background is not None, background_factor=float(track.background_factor))
    data = np.column_stack([track.t, track.y, track.sigma, track.sigma_frame, track.position, track.position_sigma])
    item = dict(scans=list(track.scans), data=data, columns=list(TRACK_COLUMNS), label=track_label(track),
                settings=settings, trends=[('intensity', track.compare)], time_axis=track.time)
    return [(TRACK_KIND, item, rec)]
