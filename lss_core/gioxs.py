"""GIOXS 1-D: the frames grouped, each group's Qz profile in a band of columns, minus a background profile, then
neighbouring points averaged, with exact errors.

The reduction of the main window's GIOXS dialog, moved here (#399 part 4) so that the window and the experiment layout
make one number:

- ``groups(n, aveframe)``: the dialog's groups of frames, ``aveframe`` frames each, then the remainder.
- ``profile``: a frame's intensity summed over a band of columns, against Qz, on every row
  (``TwoDDetector.plotHint``'s Q profile; ``band_sum`` and ``q_axis`` are its two halves, which plotHint shares).
- ``reduce``: each group's mean frame (``mean_frame``), its profile, minus the background's profile on the same
  rows, averaged (``GIOXSResult``); the band, when none is given, the direct beam's column ± 4 (``default_band``);
  the columns a band sums, ``band_columns``.
- ``MeanFrame``: the mean frame, the direct beam and each frame's monitor and absorber, as the experiment layout's
  Raw data shows them (``Experiment.gioxs_frame``).
- ``save``: the dialog's Export (``<prefix>_frame<a>-<b>_gio.txt``, ``<prefix>_bg_gio.txt``).
- ``script`` and ``items``: the recipe ``exp.gioxs(...)`` that lss_core.live remakes, and the workbook items (kind
  'gioxs', one per group).
- ``Track``, ``cut_total``, ``track_script`` and ``track_items``: the diffuse band's intensity frame by frame against
  time (``Experiment.diffuse_track``, the experiment layout's GIXOS Dynamics), its recipe ``exp.diffuse_track(...)``
  that lss_core.live remakes, and its workbook item (kind 'other', with its trends).

``Experiment.gioxs`` reads and normalises the frames from disk and calls ``reduce``; the window calls it with the
frames it holds.

**The background is taken on the sample's rows** (2026-12-12, from the final review of #399 part 4). The background's
profile is summed over the same pixels as the sample's and given the sample frames' Qz axis (their incidence, true
incidence, distance, wavelength and direct beam), so it is subtracted pixel row by pixel row, as the diffuse cut
subtracts its background image pixel by pixel. Before, the window gave the background's profile the axis of its own
recorded incidence and interpolated it onto the sample's Qz. A background taken with the sample lowered often records
α ≈ 0: on its own axis it then sat about 2α_true away in exit angle (about 11 rows at 551 mm for α_true ≈ 0.1°), and
the subtraction took it from the wrong rows. With the same geometry for both, nothing changes.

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


def average(x, y, parts, avepoint, monitor=()):
    """(N, 3): ``avepoint`` neighbours averaged (the last group of fewer, as MainWindow.aveData did), σ exact.
    ``monitor``: the budget model's monitor amplitudes on the points (one array per frame, ``monitor_parts``; none:
    the counting part only, as before #607). A frame's monitor moves all its points together, so its amplitude is
    averaged as the values are, then added to each average's σ² (with one point per group: added to each point's own
    σ², as the diffuse cut and the Dynamics track add it)."""
    W, so, s2 = parts
    n = len(x)
    monitor = [np.asarray(a, float) for a in monitor]
    if avepoint <= 1:
        var = so ** 2 + np.sum(W ** 2 * s2 ** 2, axis=1)
        if monitor:
            var = var + np.sum([a ** 2 for a in monitor], axis=0)
        return np.column_stack([x, y, np.sqrt(var)])
    starts = np.arange(0, n, avepoint)
    sizes = np.minimum(starts + avepoint, n) - starts
    B = np.add.reduceat(W, starts, axis=0) / sizes[:, None]          # each group's mean row of W
    var = np.add.reduceat(so ** 2, starts) / sizes ** 2 + np.sum(B ** 2 * s2 ** 2, axis=1)
    if monitor:
        var = var + np.sum([(np.add.reduceat(a, starts) / sizes) ** 2 for a in monitor], axis=0)
    groups = [slice(a, a + m) for a, m in zip(starts, sizes)]
    return np.column_stack([[np.average(x[g]) for g in groups], [np.average(y[g]) for g in groups],
                            np.sqrt(np.maximum(var, 0.0))])


def subtract_and_average(data1, data2, avepoint, monitor=None, bg_monitor=None):
    """The GIOXS 1-D product of one group of frames: subtract, then average (N, 3: Qz, I, σ). ``monitor`` and
    ``bg_monitor``: {frame: amplitude per point} of the profile ``data1`` and of the background ``data2``
    (``monitor_parts``; None: none, as before #607); the background's are taken onto the profile's points as its
    values are (W), and both kinds averaged by ``average``."""
    x, y, _s, parts = subtract(data1, data2)
    amps = []
    if monitor:
        x1, x2 = np.asarray(data1, float)[:, 0], np.asarray(data2, float)[:, 0]
        ov = np.where(np.logical_and(x1 <= x2[-1], x1 >= x2[0]))
        amps += [np.asarray(a, float)[ov] for a in monitor.values()]
    if bg_monitor:
        W = parts[0]                                       # no matrix product (BLAS): see the module's docstring
        amps += [np.sum(W * np.asarray(b, float)[None, :], axis=1) for b in bg_monitor.values()]
    return average(x, y, parts, int(avepoint), amps)


def monitor_parts(terms, band, nrows):
    """{frame key: amplitude per row} of a profile in the columns ``band`` (``band_columns``) on rows 0 … ``nrows``
    − 1, from the MonitorTerms ``terms`` of the frame it sums (the budget model's monitor part of each frame: the
    relative monitor σ times the frame's share of each row's sum); {} for None. TwoDDetector._profileMonitor's
    amplitudes, kept apart from σ so that ``average`` can average them as the values."""
    if terms is None or len(terms) == 0:
        return {}
    lo, hi = band_columns(band)
    return terms.amplitudes(np.s_[0:int(nrows), lo:hi + 1], axis=1)


def mean_terms(terms):
    """MonitorTerms of the mean of the frames whose terms are ``terms`` (each frame's at 1/n, as ``mean_frame``
    averages the frames); None when none is given (a list of None: another error model)."""
    from .errors import MonitorTerms
    given = [t for t in terms if t is not None]
    if not given:
        return None
    out = MonitorTerms()
    for t in given:
        out.extend(t, 1.0 / len(terms))
    return out


# ---- the reduction, moved from MainWindow.pilGioxsRun (#399 part 4) --------------------------------------------

Geometry = namedtuple('Geometry', 'wavelength distance alpha truealpha cen')
Geometry.__doc__ = """What a profile's Qz axis is made from: ``wavelength`` (Å), ``distance`` the sample–detector
distance (mm, the header's S2D_Dist, as the window), ``alpha`` the nominal incidence (rad, from the frame's L),
``truealpha`` the true incidence (rad, lss_core.cuts.true_incidence) and ``cen`` (column, row) the direct beam's
pixel. The sample frames' geometry; the background's profile takes it too (``reduce``)."""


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


def band_columns(band):
    """(first, last) column that a band (low, high) sums, both included: each end taken as int, as ``band_sum`` (and
    so ``TwoDDetector.plotHint``) takes them. A band about a fractional direct beam, (42.3, 50.3), sums columns 42 to
    50; whatever draws or names a band uses this, so that what is shown is what is summed."""
    return int(band[0]), int(band[1])


def band_sum(det, band, rows):
    """(I, σ, monitor parts) of the image ``det`` holds (``det.imageData``, ``det.errorData``): each row of ``rows``
    summed over the columns of ``band`` (both pairs inclusive, taken as int: ``band_columns``), σ in quadrature, and in
    the budget error model the monitor amplitudes of ``det.monitorTerms`` over the region added to σ²
    (TwoDDetector._profileMonitor); {} otherwise. The sum ``TwoDDetector.plotHint`` makes."""
    hroi = list(band_columns(band))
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
    added to σ; None: none. ``reduce`` passes none and keeps the monitor amplitudes apart, ``monitor_parts``, so that
    averaged points average them as the values). ``det`` is left as plotHint leaves it (imageData, hintData)."""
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
    provenance: object = field(default=None, repr=False, compare=False)     # lss_core.prereduce.Provenance (#938)

    @property
    def shape(self):
        return tuple(np.shape(self.image))


def average_only(prof, avepoint, monitor=None):
    """(N, 3): ``prof`` with ``avepoint`` neighbours averaged as ``average`` does, nothing subtracted (no background);
    ``monitor`` as ``subtract_and_average`` takes it."""
    prof = np.asarray(prof, float)
    n = len(prof)
    return average(prof[:, 0], prof[:, 1], (np.zeros((n, 0)), prof[:, 2], np.zeros(0)), int(avepoint),
                   list((monitor or {}).values()))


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
    provenance: object = field(default=None, repr=False, compare=False)     # lss_core.prereduce.Provenance (#938)

    def save(self, path_prefix):
        """Export the profiles as the window's dialog does (``save``); returns the paths written."""
        return save(path_prefix, self)


def reduce(frames, errors, geometry, bg, bg_error, band, aveframe=None, avepoint=1, labels=None, terms=None,
           bg_terms=None):
    """The window's GIOXS reduction (moved from MainWindow.pilGioxsRun): the normalised ``frames`` (σ ``errors``),
    in order, grouped (``groups``); each group's mean frame (Σ frames / n, √Σσ² / n), its profile in the columns
    ``band`` at ``geometry`` (a ``Geometry``; every group takes it, as the window takes its first frame's), minus
    the background frame ``bg`` (σ ``bg_error``)'s profile in the same columns at the same ``geometry``, so on the
    same rows and Qz (the module's docstring says why), and ``avepoint`` neighbours averaged
    (``subtract_and_average``; its errors exact since #448, the fix that carries the background's shared points into
    the average's error). ``bg`` None: nothing subtracted, the neighbours still averaged. ``labels``: the frames'
    numbers in the names and labels (default 0, 1, …; the window gives its frame list's rows).

    ``terms``: each frame's MonitorTerms in the budget error model, and ``bg_terms`` the background image's (#607, the
    owner's b2 of 2026-12-20): the errors of the profiles and of the background's profile then carry the model's
    monitor term (0.04 % of Monc by default), as the diffuse cut and the Dynamics track do. A frame's term moves all
    its points together; it is added to each point's own error, and averaged as the values where points are averaged
    (``average``). None: the counting part only (other error models). The values do not depend on them. Returns a
    ``GIOXSResult``."""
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
    if bg is not None and bg_error is None:
        raise ValueError('a background needs its errors: bg_error is None')
    if terms is not None and len(terms) != n:
        raise ValueError('one MonitorTerms (or None) per frame: %d frames, %d terms' % (n, len(terms)))
    det = TwoDDetector('Pilatus')
    g = Geometry(*geometry)
    cen = list(g.cen)
    nrows = np.shape(frames[0])[0]
    bgprof = bgshown = None
    bgmon = {}
    if bg is not None:                  # on the sample's rows and Qz: subtracted pixel row by pixel row
        bgprof = profile(det, bg, bg_error, band, cen, g.wavelength, g.distance, g.alpha, g.truealpha)
        bgshown = bgprof
        bgmon = monitor_parts(bg_terms, band, nrows)
        if bgmon:                       # the background's own profile, as shown and saved, with its monitor term
            bgshown = average_only(bgprof, 1, bgmon)
    profiles, names = [], []
    for sl in groups(n, aveframe):
        data, err = mean_frame(frames[sl], errors[sl])
        prof = profile(det, data, err, band, cen, g.wavelength, g.distance, g.alpha, g.truealpha)
        mon = monitor_parts(mean_terms(terms[sl]), band, nrows) if terms is not None else {}
        out = (subtract_and_average(prof, bgprof, avepoint, mon, bgmon) if bgprof is not None
               else average_only(prof, avepoint, mon))
        first, last = str(labels[sl.start]), str(labels[sl.stop - 1])
        profiles.append(('F #%s-%s' % (first, last), out))
        names.append('_frame%s-%s_gio.txt' % (first, last))
    return GIOXSResult(profiles, bgshown, names, tuple(band), aveframe, avepoint)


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


def script(spec, scans, background, band, aveframe, avepoint, errors, absfac=None, monitor_gain=True,
           per_photon=False, db_pos=None, divide_by=None, pre=None):
    """The recipe of a GIOXS reduction, which lss_core.live remakes: ``gioxs = exp.gioxs(scans, background=...,
    band=..., aveframe=..., avepoint=..., errors=..., absfac=..., monitor_gain=..., per_photon=..., db_pos=...)`` and
    ``gioxs.save('<SPEC name>')``. Every keyword ``Experiment.gioxs`` reads is named, always, but ``points`` and
    ``progress`` (live carries a series that grows, and a remake is not stopped), ``background=None`` for none
    (nothing subtracted), so that a default changed later does not change a remake; ``errors`` as
    lss_core.errors.script_kw writes it (None: today's default model, named). ``divide_by`` (#921) is written only
    when it is not Monc, so that every recipe written before reads as it did. ``pre`` (#933, a PreReduction): its
    keywords in their place, and ``pre=PreReduction(...)`` where they cannot say all of it (prereduce.recipe)."""
    from .errors import as_model, script_kw
    from . import divisor, prereduce
    nkw, extra = prereduce.recipe(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon,
                                  divide_by=divide_by)
    absfac, monitor_gain, per_photon, divide_by = (nkw['absfac'], nkw['monitor_gain'], nkw['per_photon'],
                                                   nkw['divide_by'])
    kw = ['background=%r' % (_plain_background(background),),
          'band=%r' % (None if band is None else (float(band[0]), float(band[1])),),
          'aveframe=%r' % (None if aveframe is None else int(aveframe),),
          'avepoint=%d' % int(avepoint),
          script_kw(as_model(errors)), 'absfac=%r' % (absfac,), 'monitor_gain=%r' % bool(monitor_gain),
          'per_photon=%r' % bool(per_photon),
          'db_pos=%r' % (None if db_pos is None else (float(db_pos[0]), float(db_pos[1])),)]
    if divisor.script_kw(divide_by):
        kw.append(divisor.script_kw(divide_by))
    if extra:
        kw.append(extra)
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


# ---------------------------------------------------------------- the diffuse band against time (Dynamics)

TRACK_DIRECTIONS = ('Pix V', 'Pix H')     # the band: columns (a vertical cut) or rows (a horizontal one)
TRACK_TIMES = ('clock', 'exposure')       # as Experiment.burn's time=
TRACK_KIND = 'other'                      # the workbook kind (a time series with its trends, not a burn test)
TRACK_COLUMNS = ['t', 'I', 'dI', 'dI_frame']


@dataclass
class Track:
    """The diffuse band's intensity frame by frame (Experiment.diffuse_track): per frame (``frames``, (scan,
    point); ``labels`` 'S# 1_F# 0' as the cut's), ``t`` (s, on the axis ``time``: 'clock' or 'exposure'), ``y`` the
    frame's cut summed over its points, ``sigma`` its whole error, ``sigma_frame`` its part independent from frame to
    frame, and ``shared`` (a number) the part every frame has from the one background subtracted (σ² = σ_frame² +
    shared²); ``band`` (low, high) the cut's range in ``direction``; the ``background`` ({scan: [points]}, None:
    none) and its factor; ``compare`` lss_core.trends.compare(t, y, sigma_frame) with its defaults; ``recipe`` the
    call that lss_core.live remakes; ``notes`` how the times were read and anything left out; ``provenance`` (#961
    row 8) the lss_core.prereduce.Provenance of the frames it cut, the background's part beside them (the cut's)."""
    scans: list
    t: np.ndarray
    y: np.ndarray
    sigma: np.ndarray
    sigma_frame: np.ndarray
    shared: float
    labels: list
    frames: list
    band: tuple
    direction: str
    time: str
    background: object
    background_factor: float
    compare: object
    recipe: str = ''
    notes: list = field(default_factory=list)
    provenance: object = field(default=None, repr=False, compare=False)     # lss_core.prereduce.Provenance (#961)


def cut_total(cut, monitor):
    """(value, variance) of the points of one cut (N, 3: x, I, σ) summed, with ``monitor`` its {frame key: monitor
    amplitude per point} (lss_core.experiment.CutResult.monitor; {} outside the budget model). Each point's σ² is its
    counting part plus its amplitudes squared; the counting parts of different points are of disjoint pixels, so they
    add, and the amplitudes of one key move every point together, so they add linearly before they are squared:
    Σ_p (σ_p² − Σ_k a_kp²) + Σ_k (Σ_p a_kp)². Without amplitudes: the points in quadrature."""
    c = np.asarray(cut, float)
    s2 = c[:, 2] ** 2
    linear = 0.0
    for a in (monitor or {}).values():
        a = np.asarray(a, float)
        s2 = s2 - a ** 2
        linear += float(np.sum(a)) ** 2
    return float(np.sum(c[:, 1])), float(np.sum(s2)) + linear


def save_track(track, name, source=''):
    """Write the diffuse track ``track`` as a burn test's pair (lss_core.trends.save_pair; File › Export… of GIXOS &
    diffuse › Dynamics, #961 row 8): ``<name>_track.txt``, each frame's t, I, dI and dI_frame (``TRACK_COLUMNS``,
    the columns its workbook item holds) under a line naming ``source`` (the SPEC file's name), the track, its
    scans, its background and its notes, and ``<name>_track_trends.txt``, the trend models of its intensity. Returns
    the two paths."""
    from . import trends
    bg = ('background S# %s at factor %g' % (','.join(str(s) for s in sorted(track.background)),
                                             track.background_factor)
          if track.background else 'no background')
    label = track_label(track)
    head = '%s %s, scans %s, %s; %s' % (source, label, ','.join(str(s) for s in track.scans), bg,
                                        '; '.join(track.notes) or 'no notes')
    data = np.column_stack([track.t, track.y, track.sigma, track.sigma_frame])
    rows = trends.trend_rows([('intensity', track.compare)])
    return trends.save_pair(name, '_track', head, TRACK_COLUMNS, data, rows,
                            '%s %s: the trend fits of its intensity (one row per model)' % (source, label))


def track_label(track):
    """'diffuse track, columns 43:51' (rows for a horizontal band): the workbook item's label. It names the columns
    (or rows) the band starts and ends on as the cut takes them (``band_columns``: a band (42.3, 50.3) is 'columns
    42:50'); the recipe keeps the band as given."""
    lo, hi = band_columns(track.band)
    return 'diffuse track, %s %d:%d' % ('columns' if track.direction == 'Pix V' else 'rows', lo, hi)


def track_script(scans, band, background, direction, time, errors, background_factor=1.0, ignore_negative=False,
                 absfac=None, monitor_gain=True, per_photon=False, db_pos=None, divide_by=None, pre=None):
    """The recipe of a diffuse track, which lss_core.live remakes: ``track = exp.diffuse_track(scans, (lo, hi),
    background=..., direction=..., time=..., ...)``. Every keyword the call reads but ``points`` is named (live carries
    a series that grows), ``background=None`` for none, so that a default changed later does not change a remake;
    ``errors`` as lss_core.errors.script_kw writes it (None: today's default model, named). ``divide_by`` (#921) is
    written when it is not Monc (#933: before, a track divided by another monitor remade per Monc); ``pre`` (#933, a
    PreReduction): its keywords in place of ``absfac`` ... ``divide_by`` (lss_core.prereduce.recipe)."""
    from .errors import as_model, script_kw
    from . import divisor, prereduce
    nkw, extra = prereduce.recipe(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon,
                                  divide_by=divide_by)
    absfac, monitor_gain, per_photon, divide_by = (nkw['absfac'], nkw['monitor_gain'], nkw['per_photon'],
                                                   nkw['divide_by'])
    bg = None if not background else _plain_background(background)
    kw = ['background=%r' % (bg,), 'direction=%r' % str(direction), 'time=%r' % str(time),
          script_kw(as_model(errors)), 'absfac=%r' % (absfac,), 'monitor_gain=%r' % bool(monitor_gain),
          'per_photon=%r' % bool(per_photon), 'background_factor=%r' % float(background_factor),
          'ignore_negative=%r' % bool(ignore_negative),
          'db_pos=%r' % (None if db_pos is None else (float(db_pos[0]), float(db_pos[1])),)]
    if divisor.script_kw(divide_by):
        kw.append(divisor.script_kw(divide_by))
    if extra:
        kw.append(extra)
    return 'track = exp.diffuse_track(%r, (%r, %r), %s)' % (sorted(int(s) for s in scans), float(band[0]),
                                                            float(band[1]), ', '.join(kw))


def track_items(track, recipe=None):
    """[(kind, item, recipe)] of ``track``: one item of kind TRACK_KIND, columns t, I, dI, dI_frame, labelled by
    ``track_label``, with its settings, its trend comparison (the workbook's Trends sheet, quantity 'intensity', over
    the track's time axis) and the ``recipe`` (default the track's own)."""
    rec = track.recipe if recipe is None else recipe
    settings = dict(band=[float(v) for v in track.band], direction=track.direction, time=track.time,
                    background=track.background is not None, background_factor=float(track.background_factor),
                    shared=float(track.shared))
    item = dict(scans=list(track.scans), data=np.column_stack([track.t, track.y, track.sigma, track.sigma_frame]),
                columns=list(TRACK_COLUMNS), label=track_label(track), settings=settings,
                trends=[('intensity', track.compare)], time_axis=track.time)
    return [(TRACK_KIND, item, rec)]
