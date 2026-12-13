"""GIOXS 1-D: the frames grouped, each group's Qz profile in a band of columns, minus a background profile, then
neighbouring points averaged, with exact errors.

The reduction of the main window's GIOXS dialog, moved here (#399 part 4) so that the window and the experiment layout
make one number:

- ``groups(n, aveframe)``: the dialog's groups of frames, ``aveframe`` frames each, then the remainder.
- ``profile``: a frame's intensity summed over a band of columns, against Qz, on every row
  (``TwoDDetector.plotHint``'s Q profile; ``band_sum`` and ``q_axis`` are its two halves, which plotHint shares).
- ``reduce``: each group's mean frame (``mean_frame``), its profile, minus the background's profile, averaged
  (``GIOXSResult``); the band, when none is given, the direct beam's column ± 4 (``default_band``).
- ``MeanFrame``: the mean frame, the direct beam and each frame's monitor and absorber, as the experiment layout's
  Raw data shows them (``Experiment.gioxs_frame``).
- ``save``: the dialog's Export (``<prefix>_frame<a>-<b>_gio.txt``, ``<prefix>_bg_gio.txt``).
- ``script`` and ``items``: the recipe ``exp.gioxs(...)`` that lss_core.live remakes, and the workbook items (kind
  'gioxs', one per group).

``Experiment.gioxs`` reads and normalises the frames from disk and calls ``reduce``; the window calls it with the
frames it holds.

**The subtraction and average (#448).** The window (``MainWindow.pilGioxsRun``) subtracts the background, cubic-interpolated onto the profile's Qz, and
averages ``avepoint`` neighbours. Its errors were √(σ² + σ_bg,interp²), σ_bg itself interpolated, then the
average's in quadrature as if the points were independent. Interpolated background points share the background's
points, so where the background's grid is coarser than the profile's the average's error was 0.85 × the spread,
and I ± σ covered 60 % (aim 68 %). Between the background's points the interpolated σ was 1.06 × too wide (71 %).
Here the interpolation is a linear operator W (cubic interpolation is linear in the values): a point's variance is
σ_i² + Σ_k W_ik² σ_bg,k², and an average's, over the points g of the group,

    Σ_g σ_g² / n² + Σ_k (Σ_g W_gk / n)² σ_bg,k²

so the errors are exact: 68 % in every case (synthetic, 2,000 draws each; COMPARISONS C122). The values are
those of before, computed as before. On equal grids W is the identity on the overlap and nothing changes.

No matrix product (BLAS) is used: only the diagonal is needed, and OpenBLAS under the CI's Haswell pin has crashed
in products on AMD Zen 4 runners (d970209; here once, 2026-12-06, in ``W diag Wᵀ``)."""
import os
from collections import namedtuple
from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import interp1d

COLUMNS = ['Qz', 'I', 'dI']
FORMAT = '%.4f\t%.4e\t%.4e'           # the dialog's Export
HALF_BAND = 4                         # the dialog's band: the direct beam's column ± 4


def _interpolation_matrix(x_from, x_to):
    """W with W @ y = interp1d(x_from, y, kind='cubic')(x_to) for every y."""
    eye = np.eye(len(x_from))
    return np.column_stack([interp1d(x_from, eye[j], kind='cubic')(x_to) for j in range(len(x_from))])


def subtract(data1, data2):
    """(x, y, σ, parts): ``data1`` (N, 3: x, y, σ) minus ``data2`` interpolated (cubic) onto data1's x where they
    overlap. y as MainWindow.pilGioxsSub computed it; σ exact; ``parts`` = (W, the profile's σ on the overlap, the
    background's σ), what ``average`` needs."""
    data1, data2 = np.asarray(data1, float), np.asarray(data2, float)
    x1, y1, s1 = data1[:, 0], data1[:, 1], data1[:, 2]
    x2, y2, s2 = data2[:, 0], data2[:, 1], data2[:, 2]
    ov = np.where(np.logical_and(x1 <= x2[-1], x1 >= x2[0]))
    x = x1[ov]
    y = y1[ov] - interp1d(x2, y2, kind='cubic')(x)
    if len(x1) == len(x2) and np.array_equal(x1, x2):
        W = np.eye(len(x2))[ov]
    else:
        W = _interpolation_matrix(x2, x)
    so = s1[ov]
    return x, y, np.sqrt(so ** 2 + np.sum(W ** 2 * s2 ** 2, axis=1)), (W, so, s2)


def average(x, y, parts, avepoint):
    """(N, 3): ``avepoint`` neighbours averaged (the last group of fewer, as MainWindow.aveData did), σ exact."""
    W, so, s2 = parts
    n = len(x)
    if avepoint <= 1:
        return np.column_stack([x, y, np.sqrt(so ** 2 + np.sum(W ** 2 * s2 ** 2, axis=1))])
    starts = np.arange(0, n, avepoint)
    sizes = np.minimum(starts + avepoint, n) - starts
    B = np.add.reduceat(W, starts, axis=0) / sizes[:, None]          # each group's mean row of W
    var = np.add.reduceat(so ** 2, starts) / sizes ** 2 + np.sum(B ** 2 * s2 ** 2, axis=1)
    groups = [slice(a, a + m) for a, m in zip(starts, sizes)]
    return np.column_stack([[np.average(x[g]) for g in groups], [np.average(y[g]) for g in groups],
                            np.sqrt(np.maximum(var, 0.0))])


def subtract_and_average(data1, data2, avepoint):
    """The GIOXS 1-D product of one group of frames: subtract, then average (N, 3: Qz, I, σ)."""
    x, y, _s, parts = subtract(data1, data2)
    return average(x, y, parts, int(avepoint))


# ---- the reduction, moved from MainWindow.pilGioxsRun (#399 part 4) --------------------------------------------

Geometry = namedtuple('Geometry', 'wavelength distance alpha truealpha cen', defaults=(None,))
Geometry.__doc__ = """What a profile's Qz axis is made from: ``wavelength`` (Å), ``distance`` the sample–detector
distance (mm, the header's S2D_Dist, as the window), ``alpha`` the nominal incidence (rad, from the frame's L),
``truealpha`` the true incidence (rad, lss_core.cuts.true_incidence) and ``cen`` (column, row) the direct beam's
pixel. A background's ``cen`` None: the sample frames' (the window cuts the background at the sample's beam)."""


def groups(n, aveframe):
    """The window's groups of ``n`` frames: ``aveframe`` frames each, in order, then the remainder (fewer) last, as
    slices. ``aveframe`` None: all in one group (the dialog's default); more than ``n``: one group of all."""
    n = int(n)
    if n <= 0:
        return []
    m = n if aveframe is None else int(aveframe)
    if m < 1:
        raise ValueError('aveframe must be at least 1, not %r' % (aveframe,))
    full, rest = divmod(n, m)
    out = [slice(m * i, m * (i + 1)) for i in range(full)]
    if rest:
        out.append(slice(m * full, n))
    return out


def band_sum(det, band, rows):
    """(I, σ, monitor parts) of the image ``det`` holds (``det.imageData``, ``det.errorData``): each row of ``rows``
    summed over the columns of ``band`` (both pairs inclusive, taken as int), σ in quadrature, and in the budget error
    model the monitor amplitudes of ``det.monitorTerms`` over the region added to σ² (TwoDDetector._profileMonitor);
    {} otherwise. The sum ``TwoDDetector.plotHint`` makes."""
    hroi = list(map(int, band))
    vroi = list(map(int, rows))
    region = np.s_[vroi[0]:vroi[1] + 1, hroi[0]:hroi[1] + 1]
    hint = np.sum(det.imageData[region], axis=1)
    hinterr = np.sqrt(np.sum(det.errorData[region] ** 2, axis=1))
    mon = det._profileMonitor(region, 1)
    if mon:
        hinterr = np.sqrt(hinterr ** 2 + det._squares(mon))
    return hint, hinterr, mon


def q_axis(offsets, pix_size, wavelength, distance, alpha, truealpha):
    """Qz (Å⁻¹) of the rows ``offsets`` pixels below the direct beam's row: the exit angle arctan(offset · pixel /
    distance) above the beam's, arcsin(2 sin α − sin α_true), and Qz = (2π/λ)(sin β + sin α_true)
    (TwoDDetector.plotHint's Q axis, unchanged)."""
    y1 = np.arctan((np.asarray(offsets) * pix_size) / distance)
    return (np.sin(y1 + np.arcsin(2 * np.sin(alpha) - np.sin(truealpha))) + np.sin(truealpha)) * 2 * np.pi / wavelength


def profile(det, data, error, band, cen, wavelength, distance, alpha, truealpha, terms=None):
    """(N, 3): Qz, I, σ of the normalised frame ``data`` (σ ``error``) summed over the columns ``band`` (low, high,
    both included), on every row: TwoDDetector.plotHint(data, error, hroi=band, cen=cen, ax_type='Q', ...) on a
    TwoDDetector ``det`` (its pixel size and error model; ``terms`` the frame's monitor parts in the budget model,
    None: none, as the window passes). ``det`` is left as plotHint leaves it (imageData, hintData)."""
    det.sumFiles(data, error, terms=terms)          # no monitor: the data taken as normalised, as plotHint
    rows = [0, np.shape(det.imageData)[0] - 1]
    hint, hinterr, det.hintMonitor = band_sum(det, band, rows)
    y = q_axis(np.arange(rows[0] - cen[1], rows[1] - cen[1] + 1), det.pix_size, wavelength, distance, alpha,
               truealpha)
    det.hintData = np.vstack((y, hint, hinterr)).transpose()
    return det.hintData


def default_band(cen):
    """The dialog's band: the direct beam's column ``cen[0]`` ± HALF_BAND (low, high), as ``Experiment.gioxs`` takes it
    when no band is given."""
    xc = cen[0]
    return (xc - HALF_BAND, xc + HALF_BAND)


def mean_frame(frames, errors):
    """(mean, σ) of the normalised ``frames`` (σ ``errors``): Σ frames / n and √Σσ² / n, summed in order, as ``reduce``
    makes each group's frame (and the experiment layout's Raw data shows it, ``Experiment.gioxs_frame``)."""
    n = len(frames)
    if n == 0:
        raise ValueError('no frames to average')
    data = frames[0]
    err2 = errors[0] ** 2
    for j in range(1, n):
        data = data + frames[j]
        err2 = err2 + errors[j] ** 2
    return data / n, np.sqrt(err2) / n


FrameInfo = namedtuple('FrameInfo', 'scan point qz monitor absorber')
FrameInfo.__doc__ = """One frame of a ``MeanFrame``: its scan and point, Qz (the SPEC file's L), monitor count (Monc) and
absorber number, as the SPEC file gives them."""


@dataclass
class MeanFrame:
    """The frames of a GIOXS set as the experiment layout's Raw data shows them (``Experiment.gioxs_frame``):
    ``image`` (rows × columns) the mean of the normalised frames (``mean_frame``: each frame per Monc, times its
    absorber factor and Monc gain, as ``Experiment.gioxs`` reads it), ``error`` its σ, ``beam`` the direct beam's
    (column, row) from DBPos (or the ``db_pos`` given), ``band`` the dialog's band about it (``default_band``) and
    ``frames`` a ``FrameInfo`` per frame."""
    image: np.ndarray
    error: np.ndarray
    beam: tuple
    band: tuple
    frames: list

    @property
    def shape(self):
        return tuple(np.shape(self.image))


def average_only(prof, avepoint):
    """(N, 3): ``prof`` with ``avepoint`` neighbours averaged as ``average`` does, nothing subtracted (no background)."""
    prof = np.asarray(prof, float)
    n = len(prof)
    return average(prof[:, 0], prof[:, 1], (np.zeros((n, 0)), prof[:, 2], np.zeros(0)), int(avepoint))


@dataclass
class GIOXSResult:
    """The GIOXS profiles of a set of frames (``reduce``, ``Experiment.gioxs``).

    ``profiles``: (label, (N, 3) Qz, I, σ) per group, labelled as the window's legend ('F #<a>-<b>', the group's
    first and last frame); ``background``: the background's (M, 3) profile, or None (nothing subtracted); ``names``:
    the window's export endings, '_frame<a>-<b>_gio.txt'; ``band`` (low, high) columns; ``aveframe`` as given (None:
    all frames in one group); ``avepoint``; ``scans``: the scans reduced (``Experiment.gioxs``), for the workbook."""
    profiles: list
    background: object
    names: list
    band: tuple
    aveframe: object
    avepoint: int
    scans: list = field(default_factory=list)

    def save(self, path_prefix):
        """Export the profiles as the window's dialog does (``save``); returns the paths written."""
        return save(path_prefix, self)


def reduce(frames, errors, geometry, bg, bg_error, bg_geometry, band, aveframe=None, avepoint=1, labels=None):
    """The window's GIOXS reduction (moved from MainWindow.pilGioxsRun): the normalised ``frames`` (σ ``errors``),
    in order, grouped (``groups``); each group's mean frame (Σ frames / n, √Σσ² / n), its profile in the columns
    ``band`` at ``geometry`` (a ``Geometry``; every group takes it, as the window takes its first frame's), minus
    the background frame ``bg`` (σ ``bg_error``)'s profile at ``bg_geometry`` (its ``cen`` None: the sample's),
    interpolated onto it, and ``avepoint`` neighbours averaged (``subtract_and_average``, exact errors, #448).
    ``bg`` None: nothing subtracted, the neighbours still averaged. ``labels``: the frames' numbers in the names
    and labels (default 0, 1, …; the window gives its frame list's rows). Returns a ``GIOXSResult``."""
    from TwoDDetector import TwoDDetector
    n = len(frames)
    if n == 0:
        raise ValueError('no frames to reduce')
    if len(errors) != n:
        raise ValueError('one error frame per frame: %d frames, %d errors' % (n, len(errors)))
    avepoint = int(avepoint)
    if avepoint < 1:
        raise ValueError('avepoint must be at least 1, not %r' % (avepoint,))
    labels = list(range(n)) if labels is None else list(labels)
    if len(labels) != n:
        raise ValueError('one label per frame: %d frames, %d labels' % (n, len(labels)))
    if bg is not None and bg_geometry is None:
        raise ValueError('a background needs its geometry: bg_geometry is None')
    if bg is not None and bg_error is None:
        raise ValueError('a background needs its errors: bg_error is None')
    det = TwoDDetector('Pilatus')
    g = Geometry(*geometry)
    cen = list(g.cen)
    bgprof = None
    if bg is not None:
        b = Geometry(*bg_geometry)
        bgprof = profile(det, bg, bg_error, band, cen if b.cen is None else list(b.cen), b.wavelength, b.distance,
                         b.alpha, b.truealpha)
    profiles, names = [], []
    for sl in groups(n, aveframe):
        data, err = mean_frame(frames[sl], errors[sl])
        prof = profile(det, data, err, band, cen, g.wavelength, g.distance, g.alpha, g.truealpha)
        out = subtract_and_average(prof, bgprof, avepoint) if bgprof is not None else average_only(prof, avepoint)
        first, last = str(labels[sl.start]), str(labels[sl.stop - 1])
        profiles.append(('F #%s-%s' % (first, last), out))
        names.append('_frame%s-%s_gio.txt' % (first, last))
    return GIOXSResult(profiles, bgprof, names, tuple(band), aveframe, avepoint)


def save(path_prefix, result):
    """Write ``result``'s profiles as the window's GIOXS Export: ``<path_prefix><name>`` per group and
    ``<path_prefix>_bg_gio.txt`` for the background (none without one), columns Qz, I, σ as '%.4f\\t%.4e\\t%.4e'.
    Returns the paths written."""
    prefix = os.fspath(path_prefix)
    paths = []
    for (_label, data), name in zip(result.profiles, result.names):
        paths.append(prefix + name)
        np.savetxt(paths[-1], data, fmt=FORMAT)
    if result.background is not None:
        paths.append(prefix + '_bg_gio.txt')
        np.savetxt(paths[-1], result.background, fmt=FORMAT)
    return paths


def _plain_background(background):
    """``background`` as a recipe writes it: None, {scan: [points]} or [scans], in Python ints."""
    if not background:
        return None
    if isinstance(background, dict):
        return {int(s): [int(p) for p in pts] for s, pts in sorted(background.items(), key=lambda kv: int(kv[0]))}
    return sorted(int(s) for s in background)


def script(spec, scans, background, band, aveframe, avepoint, errors):
    """The recipe of a GIOXS reduction, which lss_core.live remakes: ``gioxs = exp.gioxs(scans, background=...,
    band=..., aveframe=..., avepoint=..., errors=...)`` and ``gioxs.save('<SPEC name>')``. Every setting is named,
    ``background=None`` for none (nothing subtracted), so that a default changed later does not change a remake;
    ``errors`` as lss_core.errors.script_kw writes it (None: today's default model, named)."""
    from .errors import as_model, script_kw
    kw = ['background=%r' % (_plain_background(background),),
          'band=%r' % (None if band is None else (float(band[0]), float(band[1])),),
          'aveframe=%r' % (None if aveframe is None else int(aveframe),),
          'avepoint=%d' % int(avepoint),
          script_kw(as_model(errors))]
    name = os.path.basename(str(spec)) if spec else 'result'
    return 'gioxs = exp.gioxs(%r, %s)\ngioxs.save(%r)' % (sorted(int(s) for s in scans), ', '.join(kw), name)


def items(result, recipe):
    """The workbook items of ``result`` (kind 'gioxs', one per group): label 'GIOXS <group>', columns Qz, I, dI,
    the settings (band, aveframe, avepoint, whether a background was subtracted) and the ``recipe`` (``script``)."""
    settings = dict(band=[float(v) for v in result.band], aveframe=result.aveframe, avepoint=int(result.avepoint),
                    background=result.background is not None)
    return [dict(scans=list(result.scans), data=np.asarray(data, float)[:, :3], columns=list(COLUMNS),
                 label='GIOXS %s' % label, settings=dict(settings), recipe=recipe)
            for label, data in result.profiles]
