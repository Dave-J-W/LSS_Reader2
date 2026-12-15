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
- ``cut``: the GISAXS view's two cuts, a band summed and its error in quadrature.
- ``save``: the window's Export (``_gisaxs.txt``).
- ``script`` and ``items``: the recipe ``exp.gisaxs(...)`` that lss_core.live remakes, and the workbook item (kind
  'gisaxs map').

``Experiment.gisaxs`` reads and normalises the frames from disk and calls ``qmap``; the window calls ``qmap`` with the
frames it holds.

**The geometry is the window's** (#399 part 5, ruling 1), so that the layout and the window give one number:

- Vertical: the sample-detector distance ``distance`` and the direct beam's row, β = arctan(−(y_c − row) · pixel /
  distance) + arcsin(2 sin α − sin α_true).
- Horizontal: Det_Th plus arctan(−(x_c − column) · pixel / ``h_distance``), where ``h_distance`` is the S4–S5 pinhole
  distance when the window's pinhole box is ticked (at every Det_Th, which is not ``Experiment.cut``'s rule: it takes
  the pinhole distance only above Det_Th 1°) and ``distance`` otherwise.
- The direct beam, from the SPEC header, is column ``ncols`` − 1 − DBPos[1] and row DBPos[0], as ``Experiment.cut``
  takes it (the window's GISAXS code also has a line that says ``ncols`` − DBPos[1], but it fails on a list and its
  error is swallowed: what the window has always used is the other).

**The cuts** sum every bin of the band, both ends included (as ``Experiment.cut`` does for pixels since #605;
the window's cut summed up to, but not including, the last bin at or below the upper limit)."""
import os
from dataclasses import dataclass, field

import numpy as np
from scipy import sparse

COLUMNS = ['Qxy', 'Qz', 'I', 'dI']
FORMAT = '%.4e\t%.4e\t%.4e\t%.4e'          # the window's Export
FILL = 1e-10                                 # what the regridding gives outside the data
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


@dataclass
class GISAXSMap:
    """A GISAXS q map (``qmap``): ``qxy`` and ``qz`` the 2-D meshes of the grid's cells (Å⁻¹; Qz down the rows, Qxy
    across the columns), ``data`` and ``error`` the regridded intensity and σ (1e-10 outside the data), ``extent``
    [Qxy first, Qxy last, Qz first, Qz last], ``W`` the weight matrix (scipy.sparse CSR, cells × pixels, made on first
    use: a frame's ``values.ravel()`` regridded is ``W @ values.ravel()`` in the cells ``inside`` the data, ``apply``
    fills the rest),
    ``geometry`` what it was made from, and, when ``Experiment.gisaxs`` made it, the frames' ``labels`` ('S# 1_F# 0'),
    the ``scans``, the ``settings`` and the ``recipe`` that lss_core.live remakes."""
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
    _tri: object = field(default=None, repr=False)          # the pixels' Delaunay triangulation, kept by qmap
    _weights: object = field(default=None, repr=False)      # (W, inside), made on first use

    def _made(self):
        if self._weights is None:
            if self._tri is None:
                raise ValueError('this map holds no triangulation: it was not made by qmap')
            cells = np.column_stack((self.qxy.ravel(), self.qz.ravel()))
            W, inside = weights(self._tri, cells)
            self._weights = (W, inside.reshape(self.qxy.shape))
        return self._weights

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
    qxy = 2.0 * np.pi / g.wavelength * np.sqrt(np.cos(g.truealpha) ** 2 + np.cos(beta) ** 2
                                               - 2 * np.cos(g.truealpha) * np.cos(beta) * np.cos(theta))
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


def weights(tri, cells):
    """(W, inside): the linear interpolation on the Delaunay triangulation ``tri`` (scipy.spatial.Delaunay of the
    pixels' (Qxy, Qz), in the order of the frame's ``ravel()``) as a sparse matrix, one row per cell of ``cells``
    ((N, 2): Qxy, Qz) and one column per pixel: a cell inside a triangle takes its three corners at their barycentric
    coordinates, the rows of cells outside the data are empty (``inside`` False; they take ``FILL``). The simplex is
    found as scipy's ``griddata`` finds it, so ``W @ values`` is its result to rounding."""
    simplex = tri.find_simplex(cells)
    inside = simplex >= 0
    where = np.nonzero(inside)[0]
    s = simplex[inside]
    transform = tri.transform[s]                                       # (n, 3, 2): inverse matrix, then the origin
    b = np.einsum('nij,nj->ni', transform[:, :2, :], cells[inside] - transform[:, 2, :])
    bary = np.column_stack((b, 1.0 - b.sum(axis=1)))
    vertices = tri.simplices[s]
    npix = len(tri.points)
    W = sparse.csr_matrix((bary.ravel(), (np.repeat(where, 3), vertices.ravel())), shape=(len(cells), npix))
    return W, inside


def qmap(data, error, geometry):
    """The window's GISAXS q map (moved from ``MainWindow.showPilGISAXS``): the frame ``data`` (σ ``error``, rows ×
    columns, as normalised) regridded onto a rectangular (Qxy, Qz) grid of ``geometry`` (a ``Geometry``), linearly
    (``griddata``, ``fill_value`` 1e-10), data and error each; with the weight matrix ``W`` of the same regridding.
    Returns a ``GISAXSMap``."""
    from . import gid
    g = geometry
    data, error = np.asarray(data), np.asarray(error)
    if data.shape != (g.nrows, g.ncols) or error.shape != data.shape:
        raise ValueError('the frame is %s (σ %s), the geometry says %d rows × %d columns'
                         % (data.shape, error.shape, g.nrows, g.ncols))
    qxy_pix, qz_pix = pixel_q(g)
    qxy, qz = grid(qxy_pix, qz_pix)
    points = (qxy_pix.ravel(), qz_pix.ravel())
    held = {}                                       # the triangulation, made once for the data, σ and W
    binned = gid.griddata(points, data.ravel(), (qxy, qz), method='linear', fill_value=FILL, triangulation=held)
    binned_err = gid.griddata(points, error.ravel(), (qxy, qz), method='linear', fill_value=FILL, triangulation=held)
    extent = [qxy[0][0], qxy[0][-1], qz[0][0], qz[-1][0]]
    return GISAXSMap(qxy, qz, binned, binned_err, extent, g, _tri=held['tri'])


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


def cut(m, direction, range):
    """(N, 3): the GISAXS view's cut of ``m`` (a ``GISAXSMap``): x, the band summed, its error. ``direction`` 'H': a
    qy cut, along Qxy, the band a (low, high) range in Qz; 'V': a qz cut, along Qz, the band a range in Qxy. The band
    is every bin whose axis value lies in [low, high], both ends included (as ``Experiment.cut`` does for pixels since
    #605; the window's cut left the last bin out). The error is the cells' σ in quadrature, as the window's."""
    axis, cells = _band(m, direction, range)
    return np.column_stack((axis, np.sum(m.data.ravel()[cells], axis=1),
                            np.sqrt(np.sum(m.error.ravel()[cells] ** 2, axis=1))))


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


def script(spec, scans, raw_counts=False, distance=None, db_pos=None, pinhole=True, errors=None, absfac=None,
           monitor_gain=True, per_photon=False, background=None, background_factor=1.0, ignore_negative=False):
    """The recipe of a GISAXS map, which lss_core.live remakes: ``gisaxs = exp.gisaxs(scans, raw_counts=...,
    distance=..., db_pos=..., pinhole=..., errors=..., absfac=..., monitor_gain=..., per_photon=...,
    background=..., background_factor=..., ignore_negative=...)`` and ``gisaxs.save('<SPEC name>')``. Every keyword
    ``Experiment.gisaxs`` reads is named, always, but ``points`` and ``progress`` (live carries a series that grows,
    and a remake is not stopped), ``background=None`` for none, so that a default changed later does not change a
    remake; ``errors`` as lss_core.errors.script_kw writes it (None: today's default model, named)."""
    from .errors import as_model, script_kw
    kw = ['raw_counts=%r' % bool(raw_counts),
          'distance=%r' % (None if distance is None else float(distance),),
          'db_pos=%r' % (None if db_pos is None else (float(db_pos[0]), float(db_pos[1])),),
          'pinhole=%r' % bool(pinhole), script_kw(as_model(errors)), 'absfac=%r' % (absfac,),
          'monitor_gain=%r' % bool(monitor_gain), 'per_photon=%r' % bool(per_photon),
          'background=%r' % (_plain_background(background),),
          'background_factor=%r' % float(background_factor), 'ignore_negative=%r' % bool(ignore_negative)]
    name = os.path.basename(str(spec)) if spec else 'result'
    return 'gisaxs = exp.gisaxs(%r, %s)\ngisaxs.save(%r)' % (sorted(int(s) for s in scans), ', '.join(kw), name)


def items(m, recipe):
    """The workbook items of the map ``m`` (kind 'gisaxs map', one): label 'GISAXS map', the map (Qxy, Qz, I, σ, as a
    grid), the settings and the ``recipe`` (``script``)."""
    return [dict(scans=list(m.scans), map_xyz=(m.qxy, m.qz, m.data, m.error), label='GISAXS map',
                 settings=dict(m.settings), recipe=recipe)]
