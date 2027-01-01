"""A SPEC file and its image frames, read without the window.

    from lss_core.experiment import Experiment
    exp = Experiment('sample_data/NX_school/2026sep/20260923')
    exp.scans                          # {number: Scan}
    frames = exp.frames([6, 7, 8, 9])  # Frame records, in scan/point order
    result = exp.reflectivity([6, 7, 8, 9])
    result.save('dppc')                # dppc_ref.txt, dppc_rrf.txt
    result.save('dppc', covariance='sidecar')   # + dppc_ref.cov.json, dppc_rrf.cov.json (xmodfit)

Frames are matched to image files by the frame number in the file name,
and images are read through the shared cache (lss_core.images).
"""
import functools
import hashlib
import math
import os
from collections import namedtuple
from dataclasses import dataclass, field

import numpy as np

from . import burn as burnmod
from . import cuts as cutmod
from . import divisor
from . import prereduce
from .fitcore import fluorescence as fluo
from . import normalise as norm
from . import reflectivity as refl
from .errors import as_model
from .absorbers import ABSFAC_10KEV, energy_kev
from .flux import photon_factor
from .monitor import gain_factor, scan_rate


def absorber_setting(params):
    """A Pilatus scan's absorber setting n for the arithmetic: 0 (no factor)
    when ``#A`` is missing or unreadable (Absorber None). Such scans are
    scaled by the patch like any other (owner, 2026-11-19); only a known
    ratio is not available for their joins."""
    n = params.get('Absorber')
    return 0 if n is None else n


def pinhole_distance(params):
    """The S4 (pinhole)-detector distance of a scan's header (S7D_Dist). A Pilatus 1M scan's ``#B5`` carries none (its
    fourth field is always 0): no pinhole, so the sample-detector distance S2D_Dist, as the window takes it
    (MainWindow.updatePilImageList, pil_PDist; F17, #237, an assumption in OUTPUT_DECISIONS)."""
    return params.get('S7D_Dist', params['S2D_Dist'])


def _dkw(divide_by):
    """#921: ``divide_by`` as keywords for the reductions' inner calls, none for Monc (or None), so that an inner
    function replaced by a stand-in written before #921 is still called as it was."""
    return {} if divisor.is_default(divide_by) else {'divide_by': divide_by}


def _ff_unit(ff):
    """(monitor, absfac, absnum, gain) of FrameFactors ``ff``, as ``normalise.counts_per_unit`` takes them."""
    return ff.divisor, ff.absfac, ff.absorber, ff.gain


def _gid_params_of(params, pre):
    """GID's ``params`` (None, a dict or a GIDParams) with ``pre``'s normalisation (#933,
    PreReduction.gid_params): ``normalise``, ``gain``, ``absfac``, ``calibrated_foils`` and ``photons_dark`` set from
    it. A dict that names any of them is refused (ValueError), so that a setting is never dropped silently; a GIDParams
    has them replaced."""
    import dataclasses
    from . import gid as gidmod
    nkw = dict(pre.gid_params())
    nkw.setdefault('absfac', None)
    nkw.setdefault('calibrated_foils', True)
    nkw.setdefault('photons_dark', True)          # #936: GID's per-photon frame scale, as every per-photon factor
    if isinstance(params, gidmod.GIDParams):
        return dataclasses.replace(params, **nkw)
    clash = sorted(k for k in nkw if k in (params or {}))
    if clash:
        raise ValueError('give the normalisation as pre= or in params, not both: %s' % ', '.join(clash))
    return dict(params or {}, **nkw)


def _pilatus(pre, errors=None):
    """A TwoDDetector that reads frames as ``pre`` (lss_core.prereduce.PreReduction, #933) says, camserver's flat field
    exactly or as stored, its errors in the model ``errors`` (None: as TwoDDetector starts)."""
    from TwoDDetector import TwoDDetector
    det = TwoDDetector('Pilatus')
    det.exact_flat_field = pre.exact_flat_field
    if errors is not None:
        det.errors = errors
    return det


MONITOR_LIKE = ('seconds', 'epoch', 'time')     # #921: columns no absorber attenuates (with every 'Mon...' column)


def _curve_pre(monitor, monitor_gain, per_photon, absorbers_out):
    """The PreReduction a curve made with the old keywords amounts to (#938, its provenance): what it is divided by
    from its ``monitor`` column (Monc, Monp, the counting time or nothing; another monitor reads as Monc, and its
    provenance names it), the gain, per photon (Monc's only) and the absorbers."""
    name = None if not monitor else str(monitor).lower()
    by = {None: 'none', 'monc': 'Monc', 'monp': 'Monp', divisor.TIME_COLUMN.lower(): 'time'}.get(name, 'Monc')
    g = bool(monitor_gain)
    return prereduce.PreReduction(by='photons' if per_photon and by == 'Monc' else by, gain=g, gain_monp=g,
                                  absorbers=bool(absorbers_out))


def _monitor_like(name):
    """Whether a SPEC column is a monitor, a time or a clock: upstream of the absorbers or not a reading at all, so
    never divided by their transmission (#921; the owner: "three kinds of data: monitors, pilatus, vortex")."""
    n = str(name).lower()
    return n.startswith('mon') or n in MONITOR_LIKE


def monitor_factor(params, monitor_gain=False, per_photon=False, rate_hz=None):
    """(factor, known) on a value divided by Monc counts: 1 (counts), the
    gain factor S_ref/S (``monitor_gain``) or M/N per incident photon
    (``per_photon``, lss_core.flux.photon_factor; includes the gain). Not
    known (the gain or energy unknown, energy outside 5-30 keV): factor 1."""
    if per_photon:
        wl = params.get('Wavelength')
        e = energy_kev(wl) if isinstance(wl, (int, float)) and wl > 0 else None
        f, _ = photon_factor(params.get('MoncGain'), e, rate_hz)
        return (1.0, False) if f is None else (f, True)
    if monitor_gain:
        return (1.0, False) if params.get('MoncGain') is None else (gain_factor(params['MoncGain']), True)
    return 1.0, True


def _cut_monitor(det, direction):
    """{frame key: monitor amplitude per point} of the cut the TwoDDetector ``det`` just made in ``direction``
    (cuts.frame_cut: plotVint for 'Q H' and 'Pix H', plotHint for 'Q V' and 'Pix V'); {} outside the budget model."""
    amps = det.vintMonitor if cutmod._direction(direction) in (0, 2) else det.hintMonitor
    return {k: np.array(v, float) for k, v in (amps or {}).items()}


@dataclass
class Scan:
    number: int
    command: str
    detector: str
    columns: dict
    parameters: dict

    @property
    def detectors(self):
        """Every detector the scan's header names, in header order (F53, #147): ('Pilatus', 'Vortex') for a scan
        with both ``#B0`` and ``#V``. ``detector`` is the last one, as the window has always taken it."""
        found = tuple(self.parameters.get('Detectors') or ())
        return found or ((self.detector,) if self.detector else ())


@dataclass
class FrameListing:
    """The frame files of image folders, one listing per folder and SPEC file name, kept between calls
    (``Experiment.frames(..., listing=)``, #496): a folder is listed again only when its modification time
    changed, so that a live tick or a dose doesn't read a whole folder of frames once per scan (minutes on a
    network share). A file is a frame of scan n when its name is ``<spec file>_SCAN-<n>_...``, its point the
    number after the last '_' (as the reader always matched them, case-blind on Windows like glob there).

    ``once``: look at each folder at most once (no new stat) until ``new_pass()``: one dose, one ``frames`` call.
    Not thread-safe: one owner at a time (the window hands its listing to one worker at a time)."""

    def __init__(self, once=False):
        self._held = {}            # (folder, spec name) -> (mtime_ns or None, {scan: {point: path}})
        self._seen = set() if once else None
        self.listed = 0            # folders read so far (for tests and timings)

    def new_pass(self):
        """Start a pass in which each folder is looked at once (its modification time read once)."""
        self._seen = set()

    def files(self, folder, spec_name, scan):
        """{point: path} of scan ``scan``'s frame files in ``folder`` ({} for a missing folder)."""
        key = (folder, spec_name)
        held = self._held.get(key)
        if held is None or self._seen is None or key not in self._seen:
            try:
                mtime = os.stat(folder).st_mtime_ns
            except OSError:
                mtime = None
            if held is None or mtime is None or held[0] != mtime:
                held = self._held[key] = (mtime, self._list(folder, spec_name) if mtime is not None else {})
            if self._seen is not None:
                self._seen.add(key)
        return held[1].get(scan, {})

    def _list(self, folder, spec_name):
        import re
        name = re.compile(re.escape(spec_name) + r'_SCAN-(\d+)_', re.I if os.name == 'nt' else 0)
        index = {}
        self.listed += 1
        try:
            with os.scandir(folder) as it:
                for entry in it:
                    m = name.match(entry.name)
                    if m:
                        try:
                            j = int(entry.name.split('_')[-1].split('.')[0])
                        except ValueError:
                            continue
                        index.setdefault(int(m.group(1)), {})[j] = os.path.join(folder, entry.name)
        except OSError:
            return {}
        return index


@dataclass
class Frame:
    scan: int
    index: int            # point number within the scan
    path: str
    qz: float
    monitor: float
    absorber: int
    beam_xy: tuple        # (X, Y) direct-beam pixel from the SPEC header
    distance: float       # sample-detector distance, mm


@dataclass
class ReflectivityResult:
    per_scan: dict        # scan number -> (N, 7) rows, see lss_core.reflectivity
    order: list
    patched: np.ndarray   # (N, 3) Qz, R, sigma before normalisation
    ref: np.ndarray
    rrf: np.ndarray = None
    beam_offsets: list = field(default_factory=list)  # (scan, point, dx, dy) > 2 px from the expected pixel: the beam
    #                                                   pixel, or on the 1M the spot's prediction (SpotTrack, #238)
    method: str = refl.DEFAULT_PATCH_METHOD           # how the patch factors were fitted
    notes: list = field(default_factory=list)         # (join, note) left by the fit
    settings: dict = field(default_factory=dict)       # qc, qoff, norm_factor, rrf, drops, factors, method, mask
    points: dict = field(default_factory=dict)         # scan -> the point number of each row of per_scan (F92)
    masked: list = field(default_factory=list)         # (scan, point) left out by the mask
    frame_parts: dict = field(default_factory=dict)    # (scan, point) -> (qz, counting signal, counting background,
    #                                                    excess, monitor): each frame's error split (#213, error_budget)
    spots: dict = field(default_factory=dict)          # (scan, point) -> (col, row, found): where the ROI sat on a 1M
    #                                                    frame, and whether its spot was found there (#238, SpotTrack)
    absorbers: tuple = None                            # (Foils, {scan: absorber setting}): known foil ratios'
    #                                                    correlations in the covariance (#373); None when not known
    energy_kev: float = None                           # the first scan's energy: the sidecar's sQz (#378)
    join_minutes: dict = None                          # {join: minutes between the overlap points, or None}: the
    #                                                    between-scan term the sidecar offers (#375)
    join_moved: dict = None                            # {join: the sample moved between the scans, None not known}
    join_slope: dict = None                            # {join: the slope changed across it, None not judged}
    saturated: list = field(default_factory=list)      # (scan, point, n in the signal box, n in the background
    #                                                    boxes): points with full counters, lower bounds (#388)
    chip_boundary: list = field(default_factory=list)  # (scan, point) whose signal box touches a PILATUS3 chip
    #                                                    boundary (tier 3: larger pixels, charge sharing; #391)
    rate_rel: dict = None                              # scan -> the rate correction's relative error of each row of
    #                                                    per_scan (#388; NaN without camserver's errors), for the
    #                                                    sidecar's optional term 'rate_correction'
    chain: np.ndarray = None                           # the averaged chain (reflectivity.patch) the patch stepped
    #                                                    through; ``patched`` is the output (#379)
    output_covdata: object = None                      # the stitched output's CovData before normalisation, or
    #                                                    None for the averaged chain (#379)
    roi_offsets: dict = None                           # (scan, point) -> (dx, dy) px: the spot found from the
    #                                                    expected pixel, every frame (the atlas's track, #449)
    joins: list = None                                 # the averaged chain's joins as the patch made them
    #                                                    (reflectivity.patch's ``joins``: the two curves after the
    #                                                    drops, the factor and its source; the atlas, 2026-12-04)
    masked_boxes: list = field(default_factory=list)   # (scan, point, fraction): signal boxes with at least
    #                                                    reflectivity.MASKED_WARN of their pixels left out (#463)
    row_band: list = field(default_factory=list)       # (scan, point, qz, share) of every 1M frame: the share of its
    #                                                    box's net a flat band along the row accounts for (#506, a
    #                                                    flag: reflectivity.ROW_BAND_WARN; the net is as before)
    provenance: object = field(default=None, repr=False, compare=False)   # lss_core.prereduce.Provenance (#938): the
    #                                                    settings and each frame's factors it was made with

    @property
    def row_band_flagged(self):
        """(scan, point, qz, share) of the 1M frames whose box is at least ``ROW_BAND_WARN`` band (#506)."""
        return [r for r in self.row_band if r[3] >= refl.ROW_BAND_WARN]

    def covariance(self, method=None, error_column=None):
        """The stitched curve with its covariance, as written to the
        xmodfit sidecars (``lss_core.covariance_export``): (ref, rrf)
        ``CovData`` after the window's normalisation, sort, Q_z offset and
        Fresnel division (rrf None without R/R_F).

        ``method``: None (default) the curve this result gives
        (``settings['output']``, #379: 'stitched' or 'points' the stitched
        patch below, merged as the output was; 'averaged' the patch it was
        made with, ``self.method``: 'joint' or 'legacy', replayed with W and
        Σ carried beside it), so x and y are exactly ``self.ref``/``self.rrf``; or
        'legacy'/'joint' explicitly; 'corrected' (the hand-off's §3.2 chain);
        'stitched' (``lss_core.patching.chain``: every point as measured,
        averaged only where Q_z coincide). ``error_column``: 'legacy' (the
        patch's own folded column, as in the files) or 'total' (√diag C);
        default 'legacy' for the 'legacy'/'joint' replays, 'total' otherwise."""
        from . import covariance_export as ce
        st = self.settings
        out = st.get('output', 'averaged')          # results of before #379 are the averaged chain
        method = method or ('stitched' if out in ('stitched', 'points') else self.method)
        drops, factors = st.get('drops'), st.get('factors')
        steps = st.get('step_terms') or None
        prior = st.get('foil_prior') or None
        if method in ('legacy', 'joint'):
            cd = ce.tracked_chain(self.per_scan, self.order, drops, factors, method,
                                  steps if method == 'joint' else None,
                                  self.absorbers, prior if method == 'joint' else None).covdata(error_column or 'legacy')
        elif method == 'corrected':
            if steps:
                raise ValueError("the 'corrected' chain has no between-scan step error; use 'joint' or 'stitched'")
            cd = ce.corrected_chain(self.per_scan, self.order, drops, factors,
                                    self.absorbers).covdata(error_column or 'total')
        elif method == 'stitched' and out in ('stitched', 'points'):    # the output itself (#379)
            if error_column == 'legacy':
                raise ValueError("the 'stitched' output has no folded error column")
            cd = output_curve(self.per_scan, self.order, drops, out, steps, prior, self.absorbers,
                              st.get('step_error', 'sandwich'))      # results of before #374: the fit's own
        elif method == 'stitched':
            if error_column == 'legacy':
                raise ValueError("the 'stitched' output has no folded error column")
            from . import patching
            boot = patching.step_error_mode(st.get('step_error', 'sandwich')) == 'bootstrap'
            cd = ce.joint_covdata(self.per_scan, self.order, drops, factors, qc=st.get('qc', 0.0217),
                                  qoff=st.get('qoff', 0.0), step_terms=steps,
                                  fitter=patching.bootstrap_joint_factor if boot else None,
                                  **ce.chain_prior(self.order, prior, self.absorbers))
        else:
            raise ValueError("method %r: None, 'joint', 'legacy', 'corrected' or 'stitched'" % method)
        ref, rrf = ce.finish(cd, st.get('qc', 0.0217), st.get('qoff', 0.0), st.get('norm_factor'), st.get('rrf', True),
                             rf_smear=st.get('rf_smear'))
        # #375: the between-scan step error as an optional term: taken out of stitch when the patch used it
        # (between_scans on), else offered from BETWEEN_SCANS_SPLIT for a fitter to switch on
        applied = bool(st.get('between_scans')) and method in ('joint', 'stitched')
        table = st.get('between_scans') if applied else None
        minutes = st.get('join_minutes') or self.join_minutes or {}
        moved = st.get('join_moved') or self.join_moved or {}
        slope = st.get('join_slope') or self.join_slope
        q_los = {j: float(np.min(np.atleast_2d(np.asarray(self.per_scan[self.order[j + 1]], float))[:, 0]))
                 for j in range(len(self.order) - 1)}
        if slope is None:
            from . import joinchecks
            slope = joinchecks.join_slopes(self.per_scan, self.order)
        bs = (steps or {}) if applied else ce.between_scan_steps(self.per_scan, self.order, minutes, table, moved,
                                                                 slope)
        ref, rrf = ce.with_between_scans(ref, rrf, bs, applied, minutes, q_los, table, moved, slope)
        if self.rate_rel:                  # #388: the PILATUS3 rate correction's own error, offered, never applied
            ref, rrf = ce.with_rate_correction(ref, rrf, cd, ce.rate_weights(cd, self.per_scan, self.rate_rel))
        # #378: the fitter's priors as optional top-level keys (normalisation, Qoff as given, the edge's sQz)
        return ce.with_parameters(ref, rrf, ce.fit_parameters(ref, energy_kev=self.energy_kev,
                                                              qc=st.get('qc', 0.0217)))

    def save(self, name, covariance=None, method=None, combined=False):
        """<name>_ref.txt and <name>_rrf.txt as the window writes them.

        ``covariance`` (default None: just those files, unchanged):
        'sidecar' adds <name>_ref.cov.json / _rrf.cov.json describing the
        files written (``method`` default: the patch of this result, whose
        files are then byte for byte those of ``save(name)``); 'contract'
        writes the hand-off's two outputs (docs/handoff/19 §2.5): <name>_ref.txt
        / _rrf.txt from ``method`` (default: this result's patch) with the
        error column √diag C, their sidecars, and the legacy patch's files
        as <name>_ref_legacy.txt / _rrf_legacy.txt (byte for byte the
        legacy method's _ref.txt / _rrf.txt). ``combined``: also
        <name>_ref.json / _rrf.json (§2.6). Returns the paths written."""
        if covariance is None:
            refl.save(name, self.ref, self.rrf)
            return [name + '_ref.txt'] + ([name + '_rrf.txt'] if self.rrf is not None else [])
        from . import covariance_export as ce
        if covariance == 'sidecar':
            ref, rrf = self.covariance(method)
            return ce.save(name, ref, rrf, combined=combined)
        if covariance == 'contract':
            ref, rrf = self.covariance(method, 'total')
            lref, lrrf = self.covariance('legacy', 'legacy')
            return ce.save(name, ref, rrf, legacy=(lref.array(), None if lrrf is None else lrrf.array()),
                           combined=combined)
        raise ValueError("covariance %r: None, 'sidecar' or 'contract'" % covariance)


@dataclass
class CutResult:
    cuts: list            # (N, 3) x, I, sigma per frame, or one for the summed frames
    labels: list          # 'S# 1_F# 0' per frame, as the window's file names
    summed_label: str = None   # 'S# 1' when the frames were summed
    rejection: object = None   # lss_core.stack.Rejection when outliers were looked for (F40, reject=)
    # per cut, {frame key: monitor amplitude per point} in the budget error model ({} otherwise): the part of each
    # point's σ² that moves every point of a frame together (a frame's Monc), already in the cut's σ; what a sum over
    # the cut's points needs to add the same frame's amplitudes linearly (lss_core.gioxs.cut_total, #399 part 4)
    monitor: list = None
    # with a background: (the cut of background_factor × B, as each frame's cut had it subtracted, with σ; its
    # {key: monitor amplitude per point}), the part every frame shares; None without one. Cut at the first frame's
    # geometry: for a pixel cut ('Pix H', 'Pix V') that is every frame's part; a Q cut's pixels move with each
    # frame's geometry
    background: object = None
    # lss_core.prereduce.Provenance (#938): the settings and each frame's factors the cuts were made with
    provenance: object = field(default=None, repr=False, compare=False)

    def save(self, name):
        return cutmod.save(name, self.cuts, self.labels, self.summed_label)

    def fit(self, options=None):
        """Peaks of every cut (lss_core.fitcore.peaks.fit_all, as the window's "Fit
        peaks"): a list, per cut, of FitResult (one per group of peaks)."""
        from .fitcore import peaks
        return [peaks.fit_all(c[:, 0], c[:, 1], c[:, 2], options) for c in self.cuts]


@dataclass
class CurveResult:
    """One scan's column against another, as the window's SpecPlot saves it (#145): ``x``, ``y`` and its
    error (sqrt(N), or over a monitor sqrt(y/m^2 + y^2/m^3) times the gain factor), the workbook's
    ``columns`` and ``label``, and the scan-shape ``fit`` (lss_core.fitcore.peaks.fit_scan) when asked for;
    ``provenance`` (lss_core.prereduce.Provenance, #938): the settings and each point's factors."""
    scan: int
    x: np.ndarray
    y: np.ndarray
    err: np.ndarray
    columns: list
    label: str
    fit: object = None
    fit_label: str = ''
    provenance: object = field(default=None, repr=False, compare=False)


REF_OUTPUTS = ('stitched', 'points', 'averaged')
DEFAULT_REF_OUTPUT = 'stitched'      # owner, 2026-12-02 (#379): fit every factor, then merge the measured points
# #938: what a Reflectivity's provenance says of the gain (its rows' gain is 1 whatever the settings say)
REFL_NO_GAIN = "no gain or per-photon factor: Reflectivity's patch takes each scan's level out"
# #961 row 9: where the rest of what made R is, which the provenance's rows (the frames' own factors) do not hold
REFL_STITCH_NOTE = ("each scan's join factor and R's normalisation to 1 below Qc are in the exported _ref.cov.json: "
                    'terms[stitch].provenance.fac (one per scan of its scans) and normalisation.norm')


def refl_notes(notes, order):
    """Reflectivity's notes (``ReflectivityResult.notes``, (join or None, text)) as sentences for its provenance
    (#961 row 9): a join's numbered from 1 with its scans, as the atlas numbers them."""
    out = []
    for j, text in notes:
        if isinstance(j, (int, np.integer)) and 0 <= j < len(order) - 1:
            text = 'join %d (S# %s → S# %s): %s' % (j + 1, order[j], order[j + 1], text)
        elif j is not None:
            text = 'join %s: %s' % (j, text)
        out.append(str(text))
    return tuple(out)


def output_used(output, method, factors=None):
    """The curve ``Experiment.reflectivity`` (and the window's Ref Patch) gives for ``output`` (None: the
    default, 'stitched'): the legacy patch and known ratios (``factors``, which the stitched patch refuses)
    always give the averaged chain."""
    output = output or DEFAULT_REF_OUTPUT
    if output not in REF_OUTPUTS:
        raise ValueError('output %r: one of %s' % (output, ', '.join(REF_OUTPUTS)))
    if method == 'legacy' or factors:
        return 'averaged'
    return output


def output_curve(per_scan, order, drops, output, step_terms=None, prior=None, absorbers=None, step_error=None):
    """The stitched output before normalisation (#379, #341), as ``CovData``: every factor fitted
    (``patching.chain``, with the foil prior ``prior`` and the foils ``absorbers`` as the patch took them),
    every measured point scaled by its scan's factor, then (``output`` 'stitched') averaged where Q_z coincide
    or ('points') all kept; error column √diag C. ``covariance_export.joint_covdata``, which raises ValueError
    for drops of the merged curve. The factors are fitted as the patch's joint fits are (``patching``'s Qc and
    no Qoff, as ``reflectivity.join_factor``), so the output does not move with the reduction's Qc or Qoff.
    ``step_error`` (#374): 'bootstrap' (the default since 2026-12-08, ``patching.step_error_mode``): each step's
    error is the spread of the whole guard (``patching.bootstrap_joint_factor``); 'sandwich': the fit's own error,
    as before (the window's first stage)."""
    from . import covariance_export as ce, patching
    merge = {'stitched': 'coincident', 'points': 'none'}[output]
    fitter = patching.bootstrap_joint_factor if patching.step_error_mode(step_error) == 'bootstrap' else None
    return ce.joint_covdata(per_scan, order, drops, None, qc=patching.QC, qoff=0.0, merge=merge,
                            step_terms=step_terms or None, fitter=fitter, **ce.chain_prior(order, prior, absorbers))


from .fitcore.fluorescence import ref_centre     # noqa: E402,F401  (moved into fitcore, #447)


def _rates_at(source, idx, noise=False, times=False):
    """``FluorescenceResult.rate_source`` after ``select``: the rates of the points ``idx`` kept (#421), with
    ``noise`` their counting noise too, and with ``times`` (and ``noise``) the points' clock times (#728)."""
    if noise and times:
        rates, numbers, measured, kappa, t = source(noise=True, times=True)
        return np.asarray(rates)[idx], numbers, measured, np.asarray(kappa)[idx], np.asarray(t)[idx]
    if noise:
        rates, numbers, measured, kappa = source(noise=True)
        return np.asarray(rates)[idx], numbers, measured, np.asarray(kappa)[idx]
    rates, numbers, measured = source()
    return np.asarray(rates)[idx], numbers, measured


def width_check(raws, par):
    """(message, result) of lss_core.fitcore.mca_checks.channel_width_pattern on the sum of the raw counts ``raws``
    (one array per spectrum), the channels numbered from ``par``'s first (``fluorescence.first_channel``), as the
    energies are (#458). ``message``: '' unless the test found a period or refused; ``result``: the test's dict,
    None when it was not made (no spectra, or spectra of different lengths). What Fit lines reports beside the
    ``#@CHANN`` check; the fit is not changed."""
    try:
        raw = np.sum([np.asarray(r, dtype=float) for r in raws], axis=0)
    except (TypeError, ValueError):
        return '', None
    if not len(raws) or raw.ndim != 1:
        return '', None
    from .fitcore import mca_checks
    from .fitcore.fluorescence import first_channel
    r = mca_checks.channel_width_pattern(raw, first=first_channel(par))
    return (r['message'] if (r['found'] or r['refused']) else ''), r


@dataclass
class FluorescenceResult:
    spectra: list         # (N, 3) energy, normalised counts, error, per spectrum
    rows: list            # [frame, qz, energy, intensity, error] per spectrum
    command: str
    unknown_gain: list = field(default_factory=list)   # scans with no known Monc gain
    checks: str = ''      # the spectra's #@CHANN headers against their channels (lss_core.fitcore.mca_checks.chann_series; #408),
                          # then what the channel-width test says of their raw counts' sum (width_check; #458)
    width: dict = None    # the channel-width test's whole result (mca_checks.channel_width_pattern; None: not made)

    pymca: dict = None    # after fit_lines(pymca=True): PyMca beside the reader's fit (lss_core.fitcore.xrf_pymca)
    elements: dict = None  # fluorescence(elements=True) on a multi-element file: numbers, spectra [element][point],
                           # calib_mismatch (#570); None otherwise
    window: tuple = None   # the window (keV) the rows were summed over
    elements_fit: object = None   # after fit_elements: lss_core.fitcore.elements.ElementsFit
    doubt: object = None   # fluorescence(monitor_doubt=...): the monitor rule's Report (#601, lss_core.monitordoubt)
    doubt_notes: list = None      # its notes: the points left out, and why
    preset: dict = None    # the MCA fit preset (lss_core.mcapresets) the fit lines were made under, set by the layout
                           # that fits in a process of its own (#636); None: none recorded
    rate_source: object = None   # () -> ((P, E) each element's rate, the element numbers, the detector tau was
                                 # measured on), read from the MCA files when the pile-up correction asks (#421);
                                 # (noise=True) adds the rates' counting noise (lss_core.pileup.element_rate_noise),
                                 # (noise=True, times=True) also the points' clock times (s; #728)
    pileup: object = None  # after fit_lines or fit_elements with pileup=: the correction applied
                           # (lss_core.pileup.Correction), None otherwise
    main: str = ''         # the files' line naming the result the rows hold (lss_core.fitlines.main_line), set by the
                           # layout where it is not the preset's main result (#739 step 9); '': no line, as before
    provenance: object = field(default=None, repr=False, compare=False)   # lss_core.prereduce.Provenance (#938): the
                           # settings and each spectrum's factors, one row per spectrum (``select`` keeps them in step)

    def header(self):
        """The files' header line: ``command``, and after a ``fit_lines`` whose numbers are its fallback (#407),
        ', fallback: <why and how>' (``lines['fallback']``), as the window's _flu.txt; after ``fit_elements``,
        ', elements: <the method>'."""
        fb = (getattr(self, 'lines', None) or {}).get('fallback')
        head = '%s, fallback: %s' % (self.command, fb) if fb else self.command
        head = '%s, elements: %s' % (head, self.elements_fit.method) if self.elements_fit is not None else head
        return head + self.pileup.words() if self.pileup is not None else head

    def preset_line(self):
        """The _flu.txt's second header line, '#preset: <the preset as JSON>' (#636), or '' with no preset: the same line
        the window writes."""
        from . import mcapresets
        return '#preset: %s' % mcapresets.to_json(self.preset) if self.preset else ''

    def save(self, name, x='qz'):
        head = self.header()
        pre = self.preset_line()
        top = head + '\n' + pre if pre else head
        top = top + '\n#' + self.main if self.main else top          # #739 step 9: the result the rows hold
        fluo.save_flu(name, self.rows, top, x=x)    # save_flu writes '#' + this
        if self.rows and len(self.rows[0]) >= 7:          # after fit_lines: XeRay's beside (F110), as the window
            fluo.save_flu_xeray(name, self.rows, head, x=x)
        if self.pymca and len(self.pymca['fits']) == len(self.rows):
            fluo.save_flu_pymca(name, self.rows, self.pymca, head, x=x)
        lim = (getattr(self, 'lines', None) or {}).get('limits')
        if lim and len(lim) == len(self.rows):           # the sum's line not used: the 95 % limits beside (#261, #407)
            fluo.save_flu_limits(name, self.rows, lim, self.lines['step'], head, x=x)
        we = (getattr(self, 'lines', None) or {}).get('width_err')
        if we and len(we) == len(self.rows):             # the sum's width fitted: its error beside, apart (#420)
            fluo.save_flu_width(name, self.rows, we, self.lines['step'], head, x=x)
        if self.pileup is not None and len(self.pileup.sum_factor) == len(self.rows):   # #421: the factors, apart
            from . import pileup as pileup_mod
            pileup_mod.save_factors(name, self.rows, self.pileup, head, x=x)

    def fit_lines(self, options=None, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True,
                  pymca=False, pymca_group=None, pymca_mode='series', credible=True, error_scale=1.0,
                  progress=None, noise_set=None, family=None, beam_kev=None, pileup=None, escape_scale=1.0,
                  fallback=True, limits_when_refused=True, width_from_run=True, target=None, preset=None,
                  sum_rows=False, family_lines='none', family_ratios='table', width_law=False):
        """The window's MCA "Fit lines" (F110; scriptable and remade live since #145): each spectrum's line
        two ways (lss_core.fitcore.fluorescence.fit_line_series), the rows becoming [frame, qz, energy, I, dI,
        I_xeray, dI_xeray], the reader's fit first (the default), NaN where a fit failed. ``options``:
        lss_core.fitcore.peaks.FitOptions, its ``x_range`` the line's window. Changes ``rows`` and returns the fits
        (``fit_line_series``' dict, also kept as ``lines``). ``family`` ('La L') and ``beam_kev``: with both, a
        strong line of the element's own family just beyond the box is fitted as a peak of its own (#365,
        fit_line_series; the window does not pass the family yet). ``beam_kev`` alone, with the noise not set
        (``noise_set``): the detector's noise is measured from the elastic peak's width on the series' sum and used in
        place of ``noise_kev`` (#459, fit_line_series' ``width_from_run``; ``lines['noise']`` says which noise was
        used and whence); the window passes it, and its recipe records it. ``pymca``: also PyMca's area of the main line (Kα1 +
        Kα2, or Lα: the reader's quantity, #352) with a SNIP 0.15 keV wide (15 channels of 10 eV, more on finer
        channels; lss_core.fitcore.xrf_pymca; the owner, 2026-11-29: an option), kept in ``pymca`` and saved as
        _flu_pymca.txt; ``pymca_group`` names the line family ('Zn K'; default: the family whose main line is
        nearest the line fitted); ``pymca_mode``: 'series' (the default: shapes from the series' sum) or 'each'
        (each spectrum alone; for series where the line changes a lot), lss_core.fitcore.xrf_pymca. ``credible``: the
        check of the sum's line (fit_line_series'; on by default); where it fails, or the sum shows no line, the
        rows hold fit_line_series' fallback (#407: the detector's width at the asked energy, flagged in
        ``lines['fallback']``), and the 95 % limits are kept beside in ``lines['limits']`` and saved as
        _flu_limits.txt (#261); ``save`` then adds ', fallback: <why>' to the files' header (``header``).
        ``noise_set``: whether the detector noise was set by the user (fit_line_series'; None: a noise other than
        0.12 keV counts as set; it changes only the fallback's words). ``strip_escapes``: True, False, 'auto' or
        'fit' (fit_line_series: 'auto' fits the Si escape where it matters, #261); ``error_scale``: the reader's fit's errors
        times this (1 by default: as fitted; ``lines['width_err']``, the error from the sum's width, #420, is not
        scaled and is saved apart as _flu_width.txt, before any merge). The window records both when its fit was
        chosen from the conditions (the preference 'mca_fit_recommended'), so that a remake gives the same fit. ``progress``: an
        lss_core.progress.Progress, stepped once per spectrum in each part of the fit (``Cancelled`` stops it
        between spectra; #398). ``pileup`` (#421, off by default here, so that a recipe saved without it is remade
        as it was; the window's default is 'auto'): every intensity times its spectrum's pile-up factor after the
        fit (``apply_pileup``): True for the tau measured on the seven-element Xspress3X, 'auto' the same on that
        detector's files and nothing on another's, or dict(tau_us=..., sigma_tau_us=...) as the window's recipe
        records it. ``escape_scale`` (#548): the factor on Reed's fraction the escape strip takes, an energy scan's own
        (``lss_core.fitlines.scan_escape``, which the window and the Experiment layout use; 1: Reed's).
        ``width_law`` (#739, width law C, its switch "Line width follows the count rate"; off by default here, so
        that a recipe saved without it, before the law or with the switch off, is remade as it was): True holds every
        held width by the law in the rate, with each spectrum's rate from the MCA files as the window and the
        Experiment layout give it (``lss_core.fitlines.result_law``); False holds them as before the law
        (fit_line_series' ``width_law``; with a ``preset``, its 'width.rate_law' is taken as this).
        ``fallback``, ``limits_when_refused``, ``width_from_run``: fit_line_series' switches, which a preset's Fit
        setup rows set (#738; on by default, as every recipe before them). ``target``: the family the user chose
        ('Nd L'; #738 A2's Target, ``lss_core.fitcore.target``), the noise mask's in place of the one guessed from the
        line asked for (fit_line_series'); None, as before. ``family_lines`` and ``family_ratios``: the family's
        groups beside the line (fit_line_series'; #739 (c): every built-in preset's 'window', with free ratios);
        'none' and 'table', as before.

        ``preset`` (#809 item 2): the MCA fit preset (lss_core.mcapresets, a dict) the fit is made under, validated and
        kept as ``preset``. The keywords above are the sum's fit as the window planned it (its recipe writes them);
        under 'two-models' with the sum's rows (every built-in) they are the whole fit, as without a preset. Where the
        preset's Fit section asks the one engine for these rows (``lss_core.fitlines.engine_route``: Model
        'per-element' or 'fit-lines', or Main result 'combined'), the fit runs through the one entry as the window
        and the Experiment layout run it (``_fit_lines_entry``), with the elements of a result made by
        ``fluorescence(..., elements=True)``: the rows hold the main result (Combined, the elements' fits added, where
        it is the scan's: two elements or more), ``lines`` the Sum's dict, ``elements_fit`` the per-element fit
        (lss_core.mcaelements_fit.ElementsFit) and ``main`` the files' line naming the result where Combined was asked.
        ``sum_rows``: the sum's rows even where Combined is the main result, as the Experiment layout writes them (and
        under 'two-models' then Fit lines' own fit). ``credible`` and ``error_scale`` are the method chosen from the
        conditions, which is not remade through the one entry (ValueError there; ``fitlines.remake_refusal``)."""
        from .fitcore import peaks
        o = options if options is not None else peaks.FitOptions(background='quadratic', n_peaks=1)
        law = None
        if width_law:           # #739 width law C: the Sum's rates, as the window took them (main man, 2026-12-21)
            from . import fitlines
            law = fitlines.result_law(self)
        p = None
        if preset is not None:
            from . import fitlines, mcapresets
            p = mcapresets.validate(preset)[0]
        if p is not None and fitlines.engine_route(p, combined=not sum_rows):
            both = self._fit_lines_entry(o, p, poisson=poisson, detector_width=detector_width, noise_kev=noise_kev,
                                         strip_escapes=strip_escapes, credible=credible, error_scale=error_scale,
                                         progress=progress, noise_set=noise_set, family=family, beam_kev=beam_kev,
                                         pileup=pileup, escape_scale=escape_scale, fallback=fallback,
                                         limits_when_refused=limits_when_refused, width_from_run=width_from_run,
                                         target=target, sum_rows=sum_rows, family_lines=family_lines,
                                         family_ratios=family_ratios, law=law, width_law=bool(width_law))
        else:
            both = fluo.fit_line_series([np.asarray(s, float) for s in self.spectra], o, poisson=poisson,
                                        detector_width=detector_width, noise_kev=noise_kev,
                                        strip_escapes=strip_escapes, credible=credible, progress=progress,
                                        noise_set=noise_set, family=family, beam_kev=beam_kev,
                                        escape_scale=escape_scale, fallback=fallback,
                                        limits_when_refused=limits_when_refused, width_from_run=width_from_run,
                                        target=target, family_lines=family_lines, family_ratios=family_ratios,
                                        width_law=bool(width_law),
                                        **({} if law is None else
                                           dict(rates=law['rates'], n_elements=law['n_elements'])))
            self.take_lines(both, error_scale)
            if pileup:
                self.apply_pileup(pileup)
            if p is not None:
                self.preset = p
        if pymca:                                 # as before, but the energies now read self.rows: the local
            from .fitcore import xrf_pymca        # ``rows`` went into take_lines
            centre = o.centres[0] if o.centres else (ref_centre(both))
            self.pymca = xrf_pymca.fit_spectra([np.asarray(s, float) for s in self.spectra],
                                               [r[2] for r in self.rows],
                                               centre_kev=centre, group=pymca_group, mode=pymca_mode)
        return both

    def _fit_lines_entry(self, o, p, poisson, detector_width, noise_kev, strip_escapes, credible, error_scale,
                         progress, noise_set, family, beam_kev, pileup, escape_scale, fallback, limits_when_refused,
                         width_from_run, target, sum_rows, family_lines='none', family_ratios='table', law=None,
                         width_law=False):
        """``fit_lines`` through the one entry (#809 item 2), as the window and the Experiment layout run Fit lines
        (#739 step 9): the keywords and the preset ``p`` (validated) make the window's plan (``fitlines.Plan``: its
        ``engine_options``, ``engine_kwargs`` and the elements' options, ``fitlines.elements_options``), whose job
        fits the first half (``model.fit_sum``) and the elements' job the second (``model.fit_rest``), with this
        result's elements (``fitlines.elements_inputs``) and their beams (``elements['beams']``, else the rows'
        energies), which the plan takes too (``Plan.beams``: its elements' options behind the reader's gate, after
        #809). The rows then follow, as the window makes them: the sum's (``take_lines``), the pile-up correction,
        and Combined's where it is the main result and ``sum_rows`` is False (``fitlines.main_rows``). Returns the
        Sum's dict, its 'main' named. ``width_law``: the law's switch (#739), the preset's 'width.rate_law' set to
        it."""
        import copy
        from . import fitlines, mcapresets, procjob
        from .fitcore import presets as fit_presets
        p = fit_presets.set_path(copy.deepcopy(p), 'width.rate_law', bool(width_law))   # #739: the recipe's switch
        if not credible or float(error_scale) != 1.0:
            raise ValueError('credible=False and error_scale are the method chosen from the conditions, which is not '
                             'remade through the one entry (lss_core.fitlines.remake_refusal)')
        asked = dict(family=family, fallback=fallback, limits_when_refused=limits_when_refused,
                     width_from_run=width_from_run, family_lines=family_lines, family_ratios=family_ratios)
        fit = dict(poisson=bool(poisson), detector_width=detector_width, strip_escapes=strip_escapes,
                   **{k: v for k, v in asked.items() if v != fitlines.PRESET_FIT_DEFAULTS[k]})
        if target:
            fit['target'] = target
        if float(escape_scale) != 1.0:
            fit['escape_scale'] = float(escape_scale)
        # the window's noise_set: the recipe names it only where it is not the guess from the noise
        ns = bool(noise_set) if noise_set is not None else abs(float(noise_kev) - fluo.NOISE_KEV_DEFAULT) > 1e-12
        beams = (self.elements or {}).get('beams')
        beams = [float(b) for b in (beams if beams is not None else [r[2] for r in self.rows])]
        plan = fitlines.Plan(data=[np.asarray(s, float) for s in self.spectra], options=o, fit=fit,
                             line_opts={'noise_kev': noise_kev}, noise_set=ns, beam_kev=beam_kev, beam_from='',
                             recommended=False, preset=p, elements_extra=mcapresets.to_legacy(p)[2], beams=beams,
                             law=law, width_law=bool(width_law))
        inputs = fitlines.elements_inputs(self)
        spectra = eo = None
        if inputs is not None:
            spectra, dt = inputs
            eo = fitlines.elements_options(plan, dt, beams)
        both = plan.job()(progress, plan.data, plan.options,
                          **plan.engine_kwargs(live=False, spectra=spectra, element_options=eo))
        efit = None
        if spectra is not None:
            efit = fitlines.take_main(both, procjob.fit_elements_job(progress, spectra, plan.data, eo, sum_result=both,
                                                                     po=plan.engine_options(), named=True))
        else:
            fitlines.name_main(both, plan, plan.data)
        self.take_lines(both, error_scale)
        if pileup:
            self.apply_pileup(pileup)
        written = 'sum'
        if efit is not None and both.get('main') == 'combined' and not sum_rows:
            pars = [{'Q': (0.0, 0.0, r[1]), 'Energy': r[2]} for r in self.rows]
            edata = fitlines.elements_rows(efit, [int(r[0]) - 1 for r in self.rows], pars, pileup=self.pileup)[1]
            if edata is not None:
                self.rows = fitlines.main_rows(self.rows, edata)
                written = 'combined'
        self.elements_fit = efit
        self.preset = p
        self.main = fitlines.main_line(both, written) if both.get('main_asked') == 'combined' else ''
        return both

    def take_lines(self, both, error_scale=1.0):
        """``fit_lines``' second half, for a fit made elsewhere (the experiment layout fits in a process of its own,
        lss_core.fitlines.run, #399): ``both``, fit_line_series' dict for these spectra, becomes the rows [frame, qz,
        energy, I, dI, I_xeray, dI_xeray] (the reader's fit first, NaN where a fit failed) and ``lines``;
        ``error_scale`` as ``fit_lines``'. ``pymca`` and ``elements_fit`` are cleared. Returns ``both``."""
        if error_scale != 1.0 and both['each']:
            both['each'] = fluo._scale_errors(both['each'], both['j'], float(error_scale))
        each, j, step, xr = both['each'], both['j'], both['step'], both['xeray']
        nan = float('nan')
        rows = []
        for k, (r0, f) in enumerate(zip(self.rows, xr)):
            r = each[k] if each else None
            fi, fe = (r.peaks[j].area / step, r.peaks[j].area_err / step) if r is not None and j is not None \
                else (nan, nan)
            xi, xe = (f.area, f.area_err) if f.ok else (nan, nan)
            rows.append([r0[0], r0[1], r0[2], fi, fe, xi, xe])
        self.rows = rows
        self.lines = both
        self.pymca = None
        self.elements_fit = None
        self.pileup = None
        return both

    def pileup_correction(self, pileup=True):
        """The pile-up correction of these spectra (lss_core.pileup.correction, #421) from each element's rate in the
        MCA files: ``pileup`` True for the tau measured on the seven-element Xspress3X (ValueError on another
        detector: lss_core.pileup.NO_TAU), 'auto' (the window's default, lss_core.pileup.PILEUP_DEFAULT) the same on
        that detector's files and None, uncorrected, on any other's or where the result has no per-element rates, or
        dict(tau_us=..., sigma_tau_us=...). ValueError where the result has no rates (not made by
        ``Experiment.fluorescence``) or they do not match the spectra."""
        from . import pileup as pileup_mod
        if pileup == 'auto' and self.rate_source is None:
            return None
        if self.rate_source is None:
            raise ValueError('pileup: no per-element rates; make the result with Experiment.fluorescence')
        # the noise and the points' times kept for the per-scan check (#727, #728)
        rates, numbers, measured, kappa, times = self.rate_source(noise=True, times=True)
        if len(rates) != len(self.spectra):
            raise ValueError("pileup: the MCA files' %d points are not the %d spectra" % (len(rates), len(self.spectra)))
        if pileup == 'auto':
            return pileup_mod.correction(rates, elements=numbers, rate_noise=kappa, times_s=times) if measured else None
        if pileup is True:
            if not measured:
                raise ValueError(pileup_mod.NO_TAU)
            return pileup_mod.correction(rates, elements=numbers, rate_noise=kappa, times_s=times)
        d = dict(pileup)
        sig = d.get('sigma_tau_us')
        return pileup_mod.correction(rates, float(d['tau_us']) * 1e-6, None if sig is None else float(sig) * 1e-6,
                                     elements=numbers, rate_noise=kappa, times_s=times)

    def scan_tau(self, **kw):
        """This scan's own pile-up loss tau, read from how its elements' lines part as their rates differ (#421's
        per-scan check, the owner's answer of 2026-12-16; ``lss_core.pileup.scan_tau``): from the per-element fits
        ``fit_elements`` made and each element's rate in the MCA files. A check beside the correction, not the
        correction: the result (``pileup.ScanTau``) compares it with the correction's tau and says where they
        differ beyond their errors. ``kw`` go to ``pileup.scan_tau`` (``block``, ``rate_min_cps``, a typed
        ``tau_s`` and ``sigma_tau_s``). The rates are counted from the same photons as the lines, so their counting
        noise goes with them (``pileup.element_rate_noise``; the check takes it out). ValueError before
        ``fit_elements`` or without per-element rates. The points' clock times (the SPEC file's, ``point_times``) go
        with them, so the check also fits the footprint's drift around the seven-element ring (#728)."""
        from . import pileup as pileup_mod
        if self.elements_fit is None:
            raise ValueError('scan_tau: run fit_elements first')
        if self.rate_source is None:
            raise ValueError('scan_tau: no per-element rates; make the result with Experiment.fluorescence')
        rates, numbers, _measured, kappa, times = self.rate_source(noise=True, times=True)
        if len(rates) != len(self.spectra):
            raise ValueError("scan_tau: the MCA files' %d points are not the %d spectra" % (len(rates), len(self.spectra)))
        return pileup_mod.scan_tau_for_fit(self.elements_fit, rates, [int(n) for n in numbers], rate_noise=kappa,
                                           times_s=times, **kw)

    def apply_pileup(self, pileup=True):
        """After ``fit_lines`` (or ``take_lines``): every intensity of the rows (the reader's fit and XeRay's), the
        limits and the width's error times the spectrum's pile-up factor (``pileup_correction``; the elements'
        factors weighted by their rates, lss_core.pileup.correct_rows), kept as ``pileup``; ``save`` writes the factors
        and their error to _flu_pileup.txt and the header says so. Returns the correction, or None where ``pileup``
        'auto' leaves these spectra uncorrected (``pileup_correction``)."""
        from . import pileup as pileup_mod
        corr = self.pileup_correction(pileup)
        if corr is None:
            return None
        f = corr.sum_factor
        self.rows = pileup_mod.correct_rows(self.rows, corr)
        lines = self.lines if self.lines is not None else {}
        if lines.get('limits') and len(lines['limits']) == len(f):
            lines['limits'] = [dict(v, **{k: float(v[k]) * float(g) for k in ('upper', 'area', 'error', 'lower')
                                          if k in v}) for v, g in zip(lines['limits'], f)]
        if lines.get('width_err') is not None and len(lines['width_err']) == len(f):
            lines['width_err'] = [float(v) * float(g) for v, g in zip(lines['width_err'], f)]
        self.pileup = corr
        return corr

    def fit_elements(self, options=None, background='own', prior_kev=(0.015, 0.015), fwhm_bounds=(0.03, 0.5),
                     strip_escapes=True, dt_factors='file', pull_share=0.5, shape=None, scatter=None, beams='rows',
                     pileup=None, target=None):
        """Each element's line fitted alone at every point, after the sum's (#570; the owner, 2026-12-10: "fit the
        sum as best as we can (don't hold parameters fixed, such as location), then use that as a seed to fit the
        elements, but also don't hold the elements fixed"): lss_core.fitcore.elements.fit_elements. Needs a result
        made by ``fluorescence(..., elements=True)`` from a multi-element file.

        At every point the sum's line is fitted with its height, centre, FWHM and straight background all free
        (Poisson maximum likelihood, started from the series fit), then each element's from the sum's, all free
        too. ``background``: 'own' (each element its own straight background, the default), 'scale' (the sum's
        background times a free scale) or 'held' (the sum's times the element's share of the side bands, its
        error carried into the areas'). ``prior_kev``: the soft pull on the centre and the FWHM, (15 eV, 15 eV) by
        default, which keeps a weak or absent line (below an edge) from running off and leaves a strong one alone;
        None: no pull. A point where the pull carries more than ``pull_share`` of the centre's or the width's
        information is flagged, as is a parameter at its bound (``fwhm_bounds``, keV; the centre within the
        window). ``options``: lss_core.fitcore.peaks.FitOptions for the series fit that starts it (its ``x_range``
        the window; None: the window the rows were summed over); ``dt_factors``: the Xspress3's dead-time factor
        f per element and point, which weights each element by its counted events (the counts are already x f):
        'file' (the default) the files' ``#@DCT`` factors (``elements['dt_factors']``, none where they could not
        be matched, ``elements['dt_source']`` says which), None every f taken as 1, or an array elements x points
        (as ``lss_core.mcaelements.ElementSpectra(...).dt_factor.T``).

        The line model (#632, the ladder of line models; ``lss_core.mcaelements_fit.line_model``): ``shape`` 'gauss'
        (rung 1, a Gaussian), 'gstep' (rung 2, with a step) or 'tail' (rung 3, a low-side tail and a step, fitted on
        the series' sums and held at each point); ``scatter`` 'none' or 'model' (rung 4, the scatter peak held under
        the line, which needs each point's beam energy and an edge the scan crosses, with points more than 30 eV
        below it and its main line in the window: ``mcaelements_fit.edge_crossed``; else it is not held and a note
        says why). None takes the window's default, rung 3 + 4 (the owner, 2026-12-13): ``mcaelements_fit``'s
        ``DEFAULT_SHAPE`` and ``DEFAULT_SCATTER``. ``beams``: each point's beam energy (keV): 'rows' (the default)
        the rows' energies, None none, or an array of the points. ``target``: a family of the line table ('Nd L';
        #738 A2's Target): the edge the scatter is held against, in place of ``edge_crossed``'s guess (``line_model``).

        The rows become [frame, qz, energy, I, dI]: I the elements' areas added, over the channel step (counts, as
        ``fit_lines``' rows), dI their errors in quadrature with the held background's correlated part. It never
        refuses: every point gets a number, and ``elements_fit.flags`` (per element and point) and
        ``elements_fit.point_flags`` (the sum's) say where a number leans on the pull or a bound. ``pileup`` (#421, off
        by default here, as ``fit_lines``'; True, 'auto' or a dict as there): each element's line times its own
        pile-up factor before the areas are added (``pileup_correction``; lss_core.pileup.correct_combined_areas),
        kept as ``pileup``. Returns the
        ``ElementsFit``, also kept as ``elements_fit``."""
        import dataclasses
        from .fitcore import peaks
        from .fitcore import elements as fe
        if not self.elements:
            raise ValueError('no elements to fit: make the result with fluorescence(..., elements=True) from a '
                             'multi-element file')
        o = options if options is not None else peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1)
        if o.x_range is None:
            if self.window is None:
                raise ValueError("options.x_range: give the line's window (keV)")
            o = dataclasses.replace(o, x_range=tuple(self.window))
        n_el, n_pt = len(self.elements['spectra']), len(self.spectra)
        if isinstance(dt_factors, str):
            if dt_factors != 'file':
                raise ValueError("dt_factors: 'file', None or an array elements x points")
            dt_factors = self.elements.get('dt_factors')
        if dt_factors is not None and np.shape(dt_factors) != (n_el, n_pt):
            raise ValueError('dt_factors: elements x points, (%d, %d), not %s (ElementSpectra(...).dt_factor is '
                             'points x elements: pass its .T)' % (n_el, n_pt, np.shape(dt_factors)))
        from . import mcaelements_fit as mef
        if isinstance(beams, str):
            if beams != 'rows':
                raise ValueError("beams: 'rows', None or an array of the points' beam energies (keV)")
            beams = [r[2] for r in self.rows]
        shape, scatter, beam_kev, edge_kev, lines, why = mef.line_model(
            mef.DEFAULT_SHAPE if shape is None else shape, mef.DEFAULT_SCATTER if scatter is None else scatter,
            beams, mef.centre_of(o), o.x_range, target=target)
        opt = fe.ElementsOptions(line_options=o, background=background, prior_kev=prior_kev, fwhm_bounds=fwhm_bounds,
                                 strip_escapes=strip_escapes, dt_factors=dt_factors, pull_share=pull_share,
                                 shape=shape, scatter=scatter, beam_kev=beam_kev, edge_kev=edge_kev,
                                 scatter_lines=lines)
        fit = fe.fit_elements(self.elements['spectra'], self.spectra, opt)
        if why:
            fit.notes = '; '.join(m for m in [fit.notes] + why if m)
        if self.elements.get('calib_mismatch'):
            fit.notes = '; '.join(m for m in (fit.notes, "the elements' energy calibrations differ: each is fitted on "
                                              "its own energies, and the areas added are divided by the first "
                                              "element's channel step") if m)
        x = np.asarray(self.spectra[0], float)[:, 0]
        step = float(np.median(np.abs(np.diff(x))))
        corr = self.pileup_correction(pileup) if pileup else None
        if corr is not None:
            from . import pileup as pileup_mod
            corr = corr.columns([int(e) for e in self.elements['numbers']])
            areas = pileup_mod.correct_combined_areas(fit.each, fit.combined, corr)
            self.rows = [[r0[0], r0[1], r0[2], a / step, e / step] for r0, (a, e) in zip(self.rows, areas)]
        else:
            self.rows = [[r0[0], r0[1], r0[2], c['area'] / step, c['area_err'] / step]
                         for r0, c in zip(self.rows, fit.combined)]
        self.elements_fit = fit
        self.lines = None
        self.pymca = None
        self.pileup = corr
        return fit

    def merge(self, window=None, x='qz', jitter=fluo.QZ_JITTER):
        """The window's "Merge" (lss_core.fitcore.fluorescence.merge_rows): rows
        within ``window`` on axis ``x`` merged; default window 0.1 × the Qz
        grid step; on the Qz axis the Qz jitter is added to the errors.
        Changes ``rows`` in place and returns them."""
        self.rows = [list(r) for r in fluo.merge_rows(self.rows, x, window, jitter)]
        return self.rows

    def select(self, points):
        """Keep only the spectra ``points`` (indices, in that order), with their rows and, after
        ``fluorescence(elements=True)``, their elements' spectra and dead-time factors. Returns self."""
        idx = [int(k) for k in points]
        self.spectra = [self.spectra[k] for k in idx]
        self.rows = [self.rows[k] for k in idx]
        if self.provenance is not None:          # #938: each spectrum's factors follow the spectra kept
            self.provenance = self.provenance.select(idx)
        if self.rate_source is not None:        # #421: the pile-up's rates follow the points kept
            self.rate_source = functools.partial(_rates_at, self.rate_source, idx)
        if self.elements:
            self.elements['spectra'] = [[sp[k] for k in idx] for sp in self.elements['spectra']]
            if self.elements.get('dt_factors') is not None:
                self.elements['dt_factors'] = np.asarray(self.elements['dt_factors'], float)[:, idx]
            if self.elements.get('beams') is not None:      # #809: the beams too
                self.elements['beams'] = [self.elements['beams'][k] for k in idx]
        return self


@dataclass
class GIDResult:
    """A GID map as the window makes it (lss_core.gid). ``x``, ``y``: 2θ and
    β meshes (degrees); ``data``, ``err``: the map; ``joins``: one entry per
    join (label, kind, overlap, points, factor ± error, χ²/dof); ``levels``:
    (name, scans, frames, 2θ from, 2θ to) per Qz level; ``info``: the
    pinhole patch's per-level and join details (None for the legacy one)."""
    x: np.ndarray
    y: np.ndarray
    data: np.ndarray
    err: np.ndarray
    joins: list
    levels: list
    params: object
    alpha: float
    wavelength: float
    relax: bool = False
    info: dict = None
    frame_shape: tuple = None     # (rows, columns) of the frames the map was made from (the recipe's row_max check)
    # lss_core.prereduce.Provenance (#938): the settings and each frame's factors the map was made with
    provenance: object = field(default=None, repr=False, compare=False)

    def products(self, axes='Q'):
        """The window's plotted and saved arrays in 'Angles' or 'Q', made once for these axes and kept (#399 part 3:
        a cut, its fit and a rod each made them again, 2 to 4 s a call); made again when the map's arrays, its join
        details or its geometry are other objects than those they were made from. The arrays returned are read-only
        views, those of ``err_parts`` too (copy one to change it); the dict, and its ``err_parts`` dict, are the
        caller's own."""
        from . import gid as gidmod
        src = (self.x, self.y, self.data, self.err, self.info, self.alpha, self.wavelength, self.relax)
        kept = self.__dict__.setdefault('_products', {})
        hit = kept.get(axes)
        if hit is None or not all(a is b or (np.isscalar(a) and np.isscalar(b) and a == b)
                                  for a, b in zip(hit[0], src)):
            parts = gidmod.error_parts(((self.info or {}).get('join')), np.shape(self.data))
            made = gidmod.products(self.x, self.y, self.data, self.err, axes, self.alpha, self.wavelength,
                                   self.relax, parts=parts)

            def frozen(v):
                if isinstance(v, np.ndarray):
                    v = v.view()
                    v.flags.writeable = False
                elif isinstance(v, dict):
                    v = {k: frozen(a) for k, a in v.items()}
                return v
            kept[axes] = (src, frozen(made))
            hit = kept[axes]
        return {k: dict(v) if isinstance(v, dict) else v for k, v in hit[1].items()}

    def cut(self, direction, range):
        """A cut of the map in Q, as the window's GID cut (#145): ``direction`` 'Q H' (or 'H') sums the Qz
        rows within ``range`` (1/Å) along Qxy, 'Q V' (or 'V') sums the Qxy columns within it along Qz. The
        window's arithmetic exactly: from the first row (column) at or above range[0] up to, but not
        including, the last one at or below range[1]. Returns (N, 3): x, the sum, its error: √Σσ², or for a
        pinhole map with level joins √(Σ counting² + (Σ join)²), the join part common to a level (#245), with
        one count added once where the cut's counting variance is below 3.5 counts² (#448). Raises ValueError,
        with a sentence, when the band holds no row (column) of the map."""
        from . import gid as gidmod
        p = self.products('Q')
        return gidmod.cut_map(p['x'], p['y'], p['data'], p['err'], p.get('err_parts'), direction, range)   # #598

    def distance_error(self, centre, range=None, axes='Q'):
        """The σ an in-plane centre fitted on this map takes from the S4–detector distance's error (#498,
        lss_core.gid.centre_distance_error): ``centre`` the Qxy (1/Å) of a peak of the 'Q H' cut over the Qz
        ``range`` (its middle gives β; None: β = 0), or with ``axes`` 'Angles' its 2θ (degrees). Add it to the
        fit's σ in quadrature. None where the distance's error is not known (the header's or a typed distance)
        or the map is no pinhole patch."""
        from . import gid as gidmod
        ji = (self.info or {}).get('join')
        if axes == 'Angles':
            return gidmod.centre_distance_error(ji, centre)
        beta = 0.0 if range is None else gidmod.cut_beta(range, self.alpha, self.wavelength)
        return gidmod.centre_distance_error(ji, centre, 'Q', self.alpha, self.wavelength, beta)

    def fit_cut(self, direction, range, options=None):
        """Peaks of a cut of the map (``cut``), as the window's "Fit peaks" on its GID cut
        (lss_core.fitcore.peaks.fit_all): a list of FitResult, one per group of peaks. Their centres' σ are the
        fit's; ``cut_distance_errors`` gives the S4–detector distance's part (#498, #503)."""
        from .fitcore import peaks
        c = self.cut(direction, range)
        return peaks.fit_all(c[:, 0], c[:, 1], c[:, 2], options)

    def cut_distance_errors(self, direction, range, groups):
        """#503: per FitResult of ``groups`` (``fit_cut``), per peak, the σ its centre takes from the S4–detector
        distance's error (``distance_error``; add it to the fit's in quadrature), as the window's fit of its GID
        cut gives it; None for a 'Q V' cut (centres along Qz are not covered), or when no centre has one (the
        header's or a typed distance, the legacy patch)."""
        if not str(direction).split()[-1].upper().startswith('H'):
            return None
        out = [[self.distance_error(p.centre, range) for p in g.peaks] for g in groups]
        return out if any(d is not None for row in out for d in row) else None

    def save(self, name, axes=None):
        """The window's "Save GID" files; ``axes`` defaults to the one given
        to Experiment.gid."""
        from . import gid as gidmod
        return gidmod.save(name, self.products(axes or self.axes), note=gidmod.seam_note((self.info or {}).get('join')))

    @property
    def unscaled_seams(self):
        """Seams joined without a factor (GIDParams.unmatched_levels 'unscaled'); [] otherwise."""
        return list(((self.info or {}).get('join') or {}).get('unscaled_seams') or [])


def _hasher(lines=()):
    """A digest of lines read from a SPEC file, open for more (#414, #505): whether the part an update goes on from
    is unchanged. The digest of lines[:b] is that of lines[:a] updated with lines[a:b], so a refresh hashes the
    file once, not twice."""
    h = hashlib.blake2b(digest_size=16)
    h.update(''.join(lines).encode('utf-8', 'surrogatepass'))
    return h


def _digest(text):
    """A digest of text read from a SPEC file (``_hasher``'s, of the same text)."""
    return hashlib.blake2b(text.encode('utf-8', 'surrogatepass'), digest_size=16).digest()


FrameAngles = namedtuple('FrameAngles', 'wavelength alpha incidence two_theta centre')


class Experiment:
    def __init__(self, specfile, image_folder='pilatus', mca_folder='vortex'):
        from spec_routines import specread          # no Qt is needed
        self.specfile = os.path.abspath(specfile)
        self.folder = os.path.join(os.path.dirname(self.specfile), image_folder)
        self.mca_folder = os.path.join(os.path.dirname(self.specfile), mca_folder)
        # the beam's fits of each height and slit scan, keyed by what they are made from (#494): shared with the
        # Experiments refreshed() makes (a shallow copy), so a live tick refits only the scans that are new or grew
        self._beam_fits = {}
        self._take(specread(self.specfile))

    def _take(self, r, prev=None, hashed=None):
        """Hold a reading of the SPEC file (``specread``): its Data and Par, its scans, and where a reading of the
        file grown since goes on from (``refreshed``: the line of the last scan, and a digest of the lines above
        it).

        ``prev``, ``hashed`` (``refreshed``, #505): the Experiment this reading goes on from, and ``(line, hasher)``,
        the digest of the file's lines above ``line`` already taken. A scan that is not ``prev``'s last, and whose
        Data and Par entries are the objects ``prev`` held, keeps ``prev``'s Scan: a live read re-reads only the
        last scan and leaves the others' entries as they were. So a tick at 3,000 scans builds one Scan, not 3,000.
        The Scans are shared with ``prev``: read them, don't change them."""
        self._data, self._par = r.Data, r.Par
        held, pd, pp, last = {}, {}, {}, None
        if prev is not None:
            held, pd, pp = prev.scans, prev._data, prev._par
            nums = pd.get('ScanNums') or []
            last = nums[-1] if nums else None
        self.scans = {}
        for n in sorted(set(r.Data.get('ScanNums', []))):
            d, p = r.Data[n], r.Par[n]
            s = held.get(n) if n != last else None
            if s is not None and pd.get(n) is d and pp.get(n) is p:
                self.scans[n] = s
                continue
            cols = {k: v for k, v in d.items() if isinstance(v, np.ndarray)}
            self.scans[n] = Scan(n, d['ScanLine'].split(None, 2)[-1].strip(), p.get('Detector'), cols, p)
        end = getattr(r, 'endLineNum', 0) or 0
        lines = getattr(r, 'SpecFileFull', ())
        if hashed is not None and hashed[0] <= end:
            h = hashed[1]
            h.update(''.join(lines[hashed[0]:end]).encode('utf-8', 'surrogatepass'))
            self._read = (end, h.digest())
        else:
            self._read = (end, _digest(''.join(lines[:end])))
        self._series = None                 # series_info(): worked out once per reading of the file (#476)
        self._series_was = None if prev is None else prev._series   # kept when no scan changed (#505)

    def series_info(self, cache=None):
        """(ScanInfo list, every series, scan -> the scan whose #D starts its series' clock), for this reading of
        the file: ``lss_core.series.scan_info`` and ``all_series`` worked out once (#476). Before, ``point_times``
        ran both over the whole file for every scan it was asked about, so the timeline of N scans cost N² (3.6
        minutes at 3,000 scans). The result is shared: read it, don't change it. A file grown since is a new
        reading (``refreshed``), with its own. ``cache``: scan_info's, kept by the caller between readings of a
        growing file (#493, #502); used only by the call that works them out. A reading by ``refreshed`` in which no
        scan's ScanInfo changed shares the reading's before (#505): ``all_series`` is a function of them alone."""
        if self._series is None:
            from . import series as sermod
            info = sermod.scan_info(self._data, self._par, cache=cache)
            was, self._series_was = self._series_was, None
            if was is not None and was[0] == info:   # a tick on which no scan changed: the same series (#505)
                self._series = was
                return was
            groups = sermod.all_series(info)
            first = {}
            for g in groups:                    # a scan's first series in all_series' order, as before
                members = set(g.scans.values()) | set(n for n, _ in g.aux)
                # the sh scans before a series (#381) don't move its start: the time since the macro started is as
                # it was before they joined the series
                start = set(g.scans.values()) | set(n for n, r in g.aux if r != 'sh')
                for m in members:
                    first.setdefault(m, min(start or members))
            self._series = (info, groups, first)
        return self._series

    def refreshed(self):
        """This Experiment brought up to date with its SPEC file, as a new Experiment (#414): its scans are those
        of ``Experiment(specfile)`` read now, bit for bit. When the file has only grown since (a live run), only
        the last scan read and what follows it are read, as the window's live updates read them; when the lines
        above it changed, the file is read again in full. This Experiment is left as it was, so a thread still
        using it is not disturbed. Its folders are this one's."""
        from spec_routines import specread
        import copy
        end, before = self._read
        r = h = None
        if end > 0 and 'NumOfScans' in self._data:
            data = dict(self._data)                     # the reader adds to these: copies, this one's stay as they are
            data['ScanNums'] = list(self._data.get('ScanNums', []))
            try:
                r = specread(self.specfile, startLineNum=end, endScanNum=data['NumOfScans'], data=data,
                             par=dict(self._par))
            except Exception:                           # read in full below, as a new Experiment would
                r = None
            if r is not None and len(r.SpecFileFull) >= end:
                h = _hasher(r.SpecFileFull[:end])
            if r is not None and (h is None or h.digest() != before):
                r = None                                # not grown but changed: what was read may not stand
        new = copy.copy(self)
        if r is not None:
            new._take(r, prev=self, hashed=(end, h))     # the scans that did not change keep their objects (#505)
        else:
            new._take(specread(self.specfile))
        return new

    def point_times(self, scan):
        """When each point of ``scan`` was measured (lss_core.timing.PointTimes):
        new files from Tstart/Tend and #U SeriesT0; old files from the scan's
        #D plus Epoch differences, and the time since the macro started from
        the #D of the first scan of the series lss_core.series infers (its
        '#U Series' lines when present). Never fails for a missing column:
        the result's ``format`` and ``notes`` say what was available."""
        from . import timing
        p = self.scans[scan].parameters
        offset = timing.utc_offset(p.get('FileEpoch'), p.get('FileDate'))
        first_date = None
        if timing.time_format(self.scans[scan].columns) == 'old':
            first = self.series_info()[2]
            if scan in first:
                first_date = self.scans[first[scan]].parameters.get('Date')
        return timing.point_times(self.scans[scan].columns, p.get('Date'), offset,
                                  series_t0=p.get('SeriesT0'), series_first_date=first_date)

    def absorber_model(self, scan, calibrated_foils=True):
        """The absorber factor model of scan ``scan``, from its energy (SPEC ``#W``), as the window's "from E"
        (``absorbers.for_energy``; the owner, 2026-11-29: scripts follow the energy as the window does): the
        calibrated foils at every Al energy (<= 15 keV), else 50 µm Al per unit at the energy. A scan with no absorber in
        needs none (1.0); one with absorbers in at an energy whose foils are not known raises ValueError (give
        ``absfac=``)."""
        from . import absorbers as absmod
        p = self.scans[scan].parameters
        wl = p.get('Wavelength')
        e = energy_kev(wl) if isinstance(wl, (int, float)) and wl > 0 else None
        model, why = absmod.model_for(e, absorber_setting(p), None, calibrated_foils)    # #934: the one lookup
        if model is not None:
            return model
        raise ValueError('scan %d has absorber %s in, and its factor is not known (%s): give absfac='
                         % (scan, absorber_setting(p), why))

    def image_folder(self, scan):
        """Where scan ``scan``'s frames are: the folder its header names (a Pilatus 1M scan's ``#B5``:
        ``pilatus1m/``, F17) beside the SPEC file, else the Experiment's image folder (``pilatus/``)."""
        sub = self.scans[scan].parameters.get('ImageFolder')
        return os.path.join(os.path.dirname(self.specfile), sub) if sub else self.folder

    def frames(self, scans, listing=None, divide_by=None):
        """Frame records of the Pilatus scans ``scans`` that have an image (100K frames in ``pilatus/``, 1M
        frames in ``pilatus1m/``, by the scan's header). A scan with both a Pilatus and a Vortex (F53) counts:
        its frames are here and its spectra in ``spectra``. ``listing``: a FrameListing kept between calls (a
        folder listed again only when it changed, #496); by default each folder is listed once per call.
        ``divide_by`` (#921, lss_core.divisor): what each record's ``monitor`` holds, the frame's Monc (None, the
        default), Monp, counting time (the Seconds column) or 1 ('none')."""
        out = []
        listing = listing if listing is not None else FrameListing(once=True)
        for n in sorted(scans):
            files = self.frame_files(n, listing)
            scan = self.scans[n]
            if divisor.is_default(divide_by):
                monc = scan.columns.get('Monc', scan.columns.get('monc'))
            else:
                monc = divisor.scan_values(scan.columns, divide_by, len(scan.columns['L']))
            p = scan.parameters
            for j, qz in enumerate(scan.columns['L']):
                if j in files:
                    out.append(Frame(n, j, files[j], float(qz), float(monc[j]),
                                     absorber_setting(p), (p['DBPos'][1], p['DBPos'][0]),
                                     float(p['S2D_Dist'])))
        return out

    def frame_files(self, n, listing=None):
        """{point: path} of Pilatus scan ``n``'s frames on disk, for its points only (what ``frames`` makes its
        records of, without reading the header values a record needs). ValueError where ``frames`` raises it: not
        a Pilatus scan, or no Monc or L column. ``listing``: as ``frames``."""
        scan = self.scans[n]
        if 'Pilatus' not in scan.detectors:
            raise ValueError('scan %d is not a Pilatus scan' % n)
        monc = scan.columns.get('Monc', scan.columns.get('monc'))
        if monc is None or 'L' not in scan.columns:
            raise ValueError(self._missing_columns(n, [c for c, v in (('Monc', monc), ('L', scan.columns.get('L')))
                                                       if v is None]))
        listing = listing if listing is not None else FrameListing(once=True)
        files = listing.files(self.image_folder(n), os.path.basename(self.specfile), n)
        return {j: files[j] for j in range(len(scan.columns['L'])) if j in files}

    def every_frame(self, scans):
        """{scan: [points]} of every frame of ``scans`` on disk, in ascending order (``frame_files``): what a
        background given as scans means to ``gioxs``, ``gisaxs``, ``gisaxs_frame``, ``gisaxs_track`` and
        ``diffuse_track``, and what the experiment layout's pages pass for one (expgui.base.background_points)."""
        return {int(s): sorted(self.frame_files(int(s))) for s in scans}

    def _no_frames(self, scans):
        """Which of ``scans`` have no frame, and where they were looked for (#461)."""
        name = os.path.basename(self.specfile)
        folders = sorted({self.image_folder(n) for n in scans})
        return 'no frame found for scan%s %s (no file %s_SCAN-<scan>_* in %s)' % (
            's' if len(scans) > 1 else '', ', '.join(str(n) for n in scans), name, ' or '.join(folders))

    def _missing_columns(self, n, missing):
        """Why scan ``n`` lacks the columns ``missing``: the reader keeps a column only when every row has a value
        for it, so a row shorter than #L (a half-written one-point scan, or a label with a space) loses the later
        columns (Local yokel's survey: KeyError 'monc' on one-point Det_Th scans)."""
        p = self.scans[n].parameters
        why = []
        if p.get('LabelMismatch'):
            why.append('#L names %d columns but its rows hold %d values (a half-written row, or a label with a space '
                       'in it)' % tuple(p['LabelMismatch']))
        if p.get('DroppedRows'):
            why.append('incomplete rows were dropped (%s)' % (p['DroppedRows'],))
        if p.get('NoLLine'):
            why.append('its header has no #L line (SPEC aborted it before its first point, or is still writing it)')
        elif not self.scans[n].columns:
            why.append('it holds no data row')
        return 'scan %d has no %s column%s%s' % (n, ' or '.join(missing), 's' if len(missing) > 1 else '',
                                                 (': ' + '; '.join(why)) if why else '')

    def qres_run(self, qc=None, subphase=None, cache=None, progress=None, **reduce):
        """The Qz resolution of this SPEC file's run (#864; the owner, 2026-12-22: "Add per-run median"):
        ``lss_core.qres_run.run_resolution``, the median σ_Q, per energy, of the Qres and Qoff joint fit over the
        first scan of every reflectivity series that crosses the edge. ``qc``: the subphase's Qc (default water's);
        ``subphase``: a ``fresnel.SUBPHASES`` entry for the absorption (default the one whose Qc is ``qc``);
        ``reduce``: what ``reflectivity`` takes for each edge (default ``errors='budget'``); ``cache``: a dict for the
        edges fitted (default the process's, so that a grown file is fitted only where it gained an edge);
        ``progress``: one step per edge, Cancel between edges. Returns a ``RunResolution`` (``summary()``, ``as_dict()``, ``at(energy_kev)``)."""
        from . import fresnel, qres_run
        return qres_run.run_resolution(self, fresnel.QC_WATER if qc is None else qc, subphase=subphase,
                                       reduce=reduce or None, cache=cache, progress=progress)

    def reflectivity(self, scans, slit=(21, 11), bg_offset=0.5, direction='H',
                     qc=0.0217, qoff=0.0, norm_factor=None, rrf=True,
                     drops=None, merge_repeats=False, merge=None, repeats='monitors', low_qz_slit=False, points=None,
                     bad_pixel_iterations=0, bad_pixel_factor=1, errors=None, factors=None,
                     method=refl.DEFAULT_PATCH_METHOD, mask=None, roi_bad_pixel_factor=None, between_scans=None,
                     foil_prior=True, workers=None, saturated='exclude', output=None, step_error=None,
                     monitor_doubt=None, rf_smear=None, divide_by=None, absorbers_out=False, pre=None):
        """Specular reflectivity of ``scans``, as the window's Ref Patch with
        the same settings (defaults are the window's defaults for Pilatus
        data). ``drops``: {join number: [indices]} as typed into the patch
        dialog (several presses: a list of lists). ``merge_repeats``: merge
        all repeated scans first; ``merge``: merge only these groups;
        ``repeats``: how, 'monitors' (default since 2026-11-23, F81: counts
        and monitors summed point by point, ΣN/ΣM) or 'mean' (the legacy
        average of the normalised repeats). ``points``: {scan: [point numbers]} to use only
        some points of a scan (as when only some frames are selected).
        ``errors``: error model; None (default since 2026-11-28): budget with
        the counting part x 1.12 (lss_core.errors.DEFAULT); 'legacy' (the
        legacy files), 'budget' or an lss_core.errors.ErrorModel. ``factors``: {join number:
        (factor, error)} used instead of the fitted patch factor there, as
        when the window uses the known absorber ratio. ``method``: how the
        patch factors are fitted, 'joint' (default since 2026-11-22) or
        'legacy' (the window's files before then, byte for byte;
        ``lss_core.reflectivity.join_factor``). ``mask``: (scan, point)
        pairs left out (F92, ``lss_core.masks``), after repeats are merged:
        a point of a repeat merged into the group's first scan masks that
        point of the merged scan (where the window's drops are made);
        ``drops`` then apply to what is left. ``roi_bad_pixel_factor``: a
        bad-pixel pass over each frame's three ROI boxes with this factor
        (reflectivity.roi_bad_pixel_pass, C62's arithmetic; F95 B3, off by default until rule 12).
        ``between_scans``: an extra step error between two joined scans, what
        changes on the sample or beam between them (DATA_NEEDS 17c): None
        (default) on for the joint patch since 2026-12-08 (owner, #520;
        ``patching.DEFAULT_BETWEEN_SCANS``), off for the legacy one; False
        off; True the measured table, split by whether the
        sample moved between the scans (``patching.BETWEEN_SCANS_SPLIT``, #375:
        moved with a changed slope across the join (joinchecks.slope_flagged),
        3.3 % at 0.05–0.25 once the overlap points are a minute or more apart
        and 12 % above 0.25; moved otherwise, 0.80 % and 5.6 %; not moved, none below 0.25
        and 5.6 % above; none below Qz 0.05); or a table of the same form (a
        dict of 'moved', 'still' and optionally 'moved_slope' rows, or one set
        of rows for every join, as
        ``patching.BETWEEN_SCANS_17C``). Each join's X goes into its factor's
        error, so the curve's error column and ``covariance`` both carry it;
        the values barely change (a step widens the merged curve's error
        column, which weights the next join's overlap fit: the scans after
        a second stepped join move by about 1e-4 of R, #375; with a step at
        one join only, they never change). The joint patch only. ``settings`` keeps the
        terms used ('step_terms'), each join's minutes ('join_minutes'),
        whether the sample moved ('join_moved') and whether the slope changed
        ('join_slope').
        ``foil_prior`` (default True since 2026-12-02, #395; the window's
        preference): at each fitted join the calibrated foils' ratio is
        combined with the fitted factor (``reflectivity.foil_prior``), except
        across a slit change (Monc/Monp moved by more than 3 %, or no Monp) or
        where the two disagree by more than 3 sigma. The joint patch only (the
        legacy files never change); ``settings['foil_prior']`` keeps each
        join's foil step, its error and Monc/Monp.

        A scan whose header names the Pilatus 1M has its spot found frame by
        frame, seeded by its frames before (``reflectivity.SpotTrack``, #238);
        ``spots`` says where each box sat and whether the spot was found.

        ``saturated`` (#388, default 'exclude' since 2026-12-03): a point whose signal or background box holds a
        full counter (a PILATUS3 frame with its camserver header and flat field, read with the flat field exact;
        ``pilatus3.pixel_uncertainty``; #462: or, for a detector without a record, from the header's Count_cutoff
        alone, ``pilatus3.saturated_by_cutoff``) is a lower bound, so it is left out before the patch, as a masked point
        is; 'keep' keeps it. Either way ``saturated`` lists (scan, point, n in the signal box, n in the
        background boxes), and ``settings['saturated']`` says which. On such frames (#391) camserver's -2 pixels
        and the module edge (2 pixels) never enter a box, nor the edge ramp (2-7 pixels in) a background box: each
        box is summed over its other pixels times n / m. ``chip_boundary`` lists the points whose signal box
        touches a chip boundary (a warning: larger pixels, charge sharing). #463: a frame without a detector record
        (the Pilatus 1M) leaves its negative pixels (module gaps -1, bad pixels) out the same way;
        ``masked_boxes`` lists (scan, point, fraction) where a signal box lost at least ``MASKED_WARN`` of its
        pixels so. ``row_band`` (#506; owner, 2026-12-07: flag it only) gives (scan, point, qz, share) for every 1M
        frame: the share of its box's net that a flat band along the beam's row accounts for, which the background
        boxes across the row leave in (``reflectivity.row_band_share``). ``row_band_flagged`` holds those at
        ``ROW_BAND_WARN`` or more, and a note says how many. The net is not changed.

        ``output`` (#379, #341; None is 'stitched', the default since 2026-12-03): the curve ``patched``, ``ref``
        and ``rrf`` hold. 'stitched': every factor fitted (``patching.chain``), every measured point scaled by its
        scan's factor, averaged only where Q_z coincide, error column √diag C (owner, 2026-12-02); 'points': the
        same with every point kept as measured (owner, #142 B2); 'averaged': the chain the patch steps through
        (``reflectivity.patch``: each scan merged into the curve so far, as before 2026-12-03). The legacy patch,
        known ratios (``factors``) and drops of the merged curve give 'averaged' (a note says why); the chain is
        always ``chain``, and ``settings['output']`` says which curve was given.

        ``step_error`` (#374; None is 'bootstrap', the default since 2026-12-08, owner): the stitched output's step
        errors. 'bootstrap': each join's error is the spread of the whole guard over parametric draws
        (``patching.bootstrap_joint_factor``: about 1 ms a draw, 150-1000 draws a join, on the worker processes),
        which takes in the guard's choice of rung; 'sandwich': the chosen fit's own error, as before (about 10 %
        small on series like NX's). ``settings['step_error']`` says which.

        ``workers``: threads that read the frames beforehand (None: lss_core.progress.workers(); 1: one at a
        time). The values never depend on it (#398).

        ``monitor_doubt`` (#601; None: not applied, nor ever with the legacy patch): the monitor rule's settings
        (``monitordoubt.Settings`` or the preference's dict, ``{}`` the defaults, level 1): each scan's Monc against
        Monp and its background boxes over Monc (below 1.5 Qc, where the background changes for real, judged by the
        step test only). The points it leaves out are left out before the patch, as masked points are;
        ``res.doubt`` holds the rule's Report and the notes say which and why. ``rf_smear``: None (the sharp R_F,
        the legacy files') or {sigma_q, beta, energy_kev}: R/R_F divided by R_F smeared by that Qz resolution (#864,
        the window's 'R_F with resolution'); kept in ``res.settings`` so a save and a remake use it again.
        ``divide_by`` (#921, lss_core.divisor; None: Monc, as always): what each frame is divided by, Monc, Monp, the
        counting time ('time', the Seconds column) or nothing ('none'). The patch still joins the scans and R is set
        to 1 below Qc, so no gain applies; the monitor rule still judges Monc against Monp and the background over
        Monc. Not Monc: ``res.settings['divide_by']`` says which. ``absorbers_out`` (#921, the Experiment layout's
        absorbers badge): every scan's rows (and their error parts) over its absorbers' transmission, 1/T(n) from
        ``absorber_model`` (so the scans' levels are relative efficiencies), with the foil prior's steps moved into
        those units (1 for the calibrated foils), so that R and R/R_F are the same either way (I57). Typed ``factors``
        are, as always, the scale between the rows being joined, so with the absorbers out they are in the corrected
        units the Patching page shows (a recipe carries both); a typed ``norm_factor`` divides R after its
        normalisation to 1 below Qc, so it needs no change. ``res.settings['absorbers_out']`` says so. ValueError for
        a scan whose absorbers' factor is not known. ``pre`` (#933, lss_core.prereduce): the whole normalisation in
        one object, in place of ``divide_by``, ``absorbers_out`` and the bad-pixel pass, with its flat field and its
        calibrated foils (its gain and per photon do not apply: the patch takes each scan's level out)."""
        pre = prereduce.of(pre, divide_by=divide_by, absorbers_out=absorbers_out,
                           bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor)
        divide_by, absorbers_out = pre.divide_by, pre.absorbers
        bad_pixel_iterations, bad_pixel_factor = pre.bad_pixel_iterations, pre.bad_pixel_factor
        det = _pilatus(pre, divisor.error_model(as_model(errors), divide_by))
        if saturated not in ('exclude', 'keep'):
            raise ValueError("saturated: 'exclude' or 'keep'")
        per_scan, offsets, mons, pts, parts, tracks, spots = {}, [], {}, {}, {}, {}, {}
        full = []                          # (scan, point, n signal, n background): full counters in the boxes (#388)
        chips = []                         # (scan, point): signal box on a chip boundary (#391)
        lost = []                          # (scan, point, fraction): signal box largely left out (#463)
        band = []                          # (scan, point, qz, share): a 1M box's share of band along the row (#506)
        rates = {}                         # (scan, point): the rate correction's relative error (#388)
        roi_offsets = {}                   # (scan, point): the spot from the expected pixel, every frame (#449)
        frames = self.frames(scans, **_dkw(divide_by))    # one listing of the folders (a round trip each on a share)
        no_frame = sorted(set(scans) - {f.scan for f in frames})
        if len(no_frame) == len(set(scans)):           # #461: was an IndexError in the patch
            raise ValueError(self._no_frames(no_frame))
        frames = [f for f in frames if points is None or f.scan not in points or f.index in points[f.scan]]
        self._prefetch(frames, workers)
        for f in frames:
            det.openFile(f.path, bad_pix=bad_pixel_iterations, bad_fac=bad_pixel_factor)
            image, error = det.imageData, det.errorData
            first = f.scan not in per_scan
            sp = self.scans[f.scan].parameters
            geo = {}
            if sp.get('DetectorModel') == 'Pilatus 1M':      # #238: the spot found frame by frame along the row
                if f.scan not in tracks:
                    tracks[f.scan] = refl.SpotTrack(sp['Wavelength'], f.distance)
                geo = dict(axis='columns', track=tracks[f.scan])
            pe = det.pixelErrors
            row, info = refl.frame_row(det, image, error, f.monitor, f.beam_xy, f.qz,
                                      slit, bg_offset, direction, f.distance,
                                      low_qz_slit=(first or low_qz_slit),
                                      roi_bad_pixel_factor=roi_bad_pixel_factor,
                                      saturated=pe.saturated if pe is not None else None,
                                      sigma_rate=pe.sigma_rate if pe is not None else None, **geo)
            if 'rate_rel' in info:
                rates[(f.scan, f.index)] = info['rate_rel']
            nsat = info.get('saturated', (0, 0, 0))
            if any(nsat):
                full.append((f.scan, f.index, nsat[0], nsat[1] + nsat[2]))
            if info.get('chip_boundary'):
                chips.append((f.scan, f.index))
            if info.get('masked', 0.0) >= refl.MASKED_WARN:
                lost.append((f.scan, f.index, info['masked']))
            if 'row_band' in info:
                band.append((f.scan, f.index, float(f.qz), info['row_band']))
            per_scan[f.scan] = row if first else np.vstack((per_scan[f.scan], row))
            mons.setdefault(f.scan, []).append(f.monitor)
            pts.setdefault(f.scan, []).append(f.index)
            parts[(f.scan, f.index)] = (f.qz,) + tuple(info['parts'])      # #213: the error's parts (error_budget)
            if 'found' in info:
                spots[(f.scan, f.index)] = (int(info['centre'][0]), int(info['centre'][1]), bool(info['found']))
            off = info['offset']
            roi_offsets[(f.scan, f.index)] = (float(off[0]), float(off[1]))
            if abs(off[0]) > 2 or abs(off[1]) > 2:
                offsets.append((f.scan, f.index, off[0], off[1]))
        per_scan = {k: np.atleast_2d(v) for k, v in per_scan.items()}
        doubt = None
        if monitor_doubt is not None and method != 'legacy':     # #601: before repeats are merged
            doubt = self._reflectivity_doubt(per_scan, pts, monitor_doubt, qc, **_dkw(divide_by))
        ab_unknown = {}
        if absorbers_out:                          # #921: every scan's rows over its absorbers' transmission
            afac = self._absorber_factors(per_scan, ab_unknown, pre.calibrated_foils, pre.absfac)   # unknown: kept in
            per_scan = {k: np.column_stack((v[:, :1], v[:, 1:] * afac[k])) for k, v in per_scan.items()}
            parts = {key: (pv[0],) + tuple(float(x) * afac[key[0]] for x in pv[1:]) for key, pv in parts.items()}
        if repeats not in ('monitors', 'mean'):
            raise ValueError("repeats: 'monitors' or 'mean'")
        weights = mons if repeats == 'monitors' else None
        alias = {}                         # a repeat merged away -> the scan it went into
        groups = refl.identical_groups(per_scan) if merge_repeats else []
        for group in groups + [list(g) for g in merge or []]:     # by hand too, as in the window
            refl.merge_identical(per_scan, list(group), weights)
            for m in group[1:]:
                alias[m] = group[0]
        pts0 = {k: list(v) for k, v in pts.items()}  # #669: every pass maps repeats through the lists as merged
        masked = self._apply_mask(per_scan, pts, alias, mask, pts0) if mask else []
        gone = [(s_, p_, 'masked') for s_, p_ in masked]      # #961 row 9: each frame read and left out, and why
        if full and saturated == 'exclude':          # lower bounds: out of the patch and the fits (#388)
            gone += [(s_, p_, 'saturated') for s_, p_ in
                     self._apply_mask(per_scan, pts, alias, [(s_, p_) for s_, p_, _, _ in full], pts0)]
        if doubt is not None and doubt.left_out():    # #601: the monitor rule's points, as masked ones
            why = doubt.reasons() if callable(getattr(doubt, 'reasons', None)) else {}    # each one's test
            gone += [(s_, p_, 'monitor rule (%s)' % why[(s_, p_)] if (s_, p_) in why else 'monitor rule')
                     for s_, p_ in self._apply_mask(per_scan, pts, alias, doubt.left_out(), pts0)]
        if not per_scan:
            raise ValueError('points= leaves no frame of scans %s' % ', '.join(str(n) for n in sorted(scans)))
        order = refl.order_scans(per_scan)
        notes = [] if doubt is None else [(None, t) for t in doubt.notes()]
        for n_ in sorted(ab_unknown):              # #921: the absorbers kept in where their factor is not known
            notes.append((None, 'scan %d: its absorbers kept in, their factor not known at its energy (R is the '
                                'same)' % n_))
        if no_frame:
            notes.append((None, self._no_frames(no_frame) + ': left out'))
        nb = sum(1 for r in band if r[3] >= refl.ROW_BAND_WARN)
        if nb:
            notes.append((None, "%d 1M frame%s with %d %% or more of the box's net in a band along the row (#506; "
                          'flagged, kept as measured)' %(nb, 's' if nb != 1 else '', round(100 * refl.ROW_BAND_WARN))))
        if between_scans is None:              # the default: on for the joint patch since 2026-12-08 (owner, #520)
            from . import patching as _patching
            between_scans = _patching.DEFAULT_BETWEEN_SCANS if method != 'legacy' else False
        kept, kept_pts = refl.without_dropped(per_scan, order, pts, drops)    # the term reads the kept rows (#520)
        step_terms, minutes = self._between_scans(kept, order, kept_pts, between_scans, method)
        if not between_scans:                   # still wanted: the sidecar offers the term (#375)
            minutes = self._join_minutes(per_scan, order, pts)
        prior = self._foil_prior(per_scan, order) if foil_prior and method != 'legacy' else {}
        given_factors, given_norm = factors, norm_factor
        if absorbers_out:                          # #921: the foils' steps in the rows' new units (1 for the foils);
            ab = afac                              # typed factors are the rows' own (as the Patching page shows them)
            prior = {j: (float(v[0]) * ab[order[j]] / ab[order[j + 1]],) + tuple(v[1:]) for j, v in prior.items()}
        joins = []
        patched = refl.patch(per_scan, order, drops, factors, method=method, notes=notes, step_terms=step_terms,
                             prior=prior, joins=joins)
        chain = patched
        used = output_used(output, method, factors)
        from . import patching as _patching
        step_mode = _patching.step_error_mode(step_error)      # #374: the stitched output's step errors
        cd = None
        if used != 'averaged':
            try:
                cd = output_curve(per_scan, order, drops, used, step_terms, prior, self._foil_settings(order),
                                  step_mode)
            except ValueError as e:                # drops of the merged curve: the chain is the output (#379)
                notes.append((None, 'the averaged chain is the output: %s' % e))
                used = 'averaged'
        elif factors and method != 'legacy' and output != 'averaged':
            notes.append((None, 'the averaged chain is the output: known ratios are a legacy-patch option'))
        if cd is not None:                         # its own error column, √diag C after the normalisation
            from . import covariance_export as ce
            patched = cd.array()
            rcd, fcd = ce.finish(cd, qc, qoff, norm_factor, rrf, rf_smear=rf_smear)
            ref, out_rrf = rcd.array(), (fcd.array() if fcd is not None else None)
        else:
            ref, out_rrf = refl.finish(patched[:, :3] if patched.shape[1] > 3 else patched,
                                       qc, qoff, norm_factor, rrf, rf_smear=rf_smear)
        moved = self._join_moved(order)
        from . import joinchecks
        slope = joinchecks.join_slopes(per_scan, order)
        extra = (dict(between_scans=between_scans, step_terms=step_terms, join_minutes=minutes, join_moved=moved,
                      join_slope=slope) if between_scans else {})
        if prior:
            extra['foil_prior'] = prior
        if rf_smear:                                # #864: R/R_F divided by R_F smeared by this resolution
            extra['rf_smear'] = {k: float(v) for k, v in dict(rf_smear).items()}
        if not divisor.is_default(divide_by):       # #921: what the frames were divided by, when not Monc
            extra['divide_by'] = divisor.check(divide_by)
        if absorbers_out:                           # #921: rows over the absorbers' transmission
            extra['absorbers_out'] = True
        res = ReflectivityResult(per_scan, order, patched, ref, out_rrf, offsets, method, notes,
                                  dict(qc=qc, qoff=qoff, norm_factor=given_norm, rrf=rrf, drops=drops,
                                       factors=given_factors, method=method, repeats=repeats, output=used,
                                       step_error=step_mode, mask=[list(sp) for sp in masked] if mask else None, saturated=saturated,
                                       **extra),
                                  {k: list(pts[k]) for k in per_scan}, masked, parts, spots,
                                  self._foil_settings(order) if factors or prior else None,
                                  self._energy_kev(order), minutes, moved, slope, full, chips,
                                  {k: np.array([rates.get((k, p), np.nan) for p in pts[k]]) for k in per_scan}
                                  if rates else None)
        res.chain, res.output_covdata, res.joins = chain, cd, joins
        res.roi_offsets = roi_offsets
        res.masked_boxes = lost
        res.row_band = band
        res.doubt = doubt
        import dataclasses
        res.provenance = dataclasses.replace(prereduce.frame_provenance(   # #938: each frame read, its divisor and
            self, frames, pre, 'Experiment.reflectivity', absorber_factors=afac if absorbers_out else {},  # absorbers
            notes=(REFL_NO_GAIN,) + refl_notes(notes, order) + (REFL_STITCH_NOTE,), errors=as_model(errors)),
            left_out=self._refl_left_out(gone, per_scan, order, pts, drops, alias, pts0))    # #961 rows 2 and 9
        return res

    @staticmethod
    def _refl_left_out(gone, per_scan, order, pts, drops, alias, pts0):
        """#961 row 9: ((scan, point, why), ...) of the frames ``reflectivity`` read and its curve does not use:
        ``gone``, those the mask, the saturated exclusion and the monitor rule took out (in that order: the first to
        take a frame out is its reason), then those dropped at a join ('dropped at join j', numbered from 1); a
        frame of a repeat merged into another scan follows the point it went into. Drops that cannot be placed point
        by point (``reflectivity.drop_points``) are left unnamed."""
        out = list(gone)
        if drops:
            try:
                removed, _ = refl.drop_points(per_scan, order, pts, drops)
            except ValueError:
                removed = []
            k = 0
            for j in range(len(order) - 1):
                n = sum(len(a) for a in refl._drop_actions(drops, j))
                out += [(s_, p_, 'dropped at join %d' % (j + 1)) for s_, p_ in removed[k:k + n]]
                k += n
        why = {(s_, p_): w for s_, p_, w in out}
        for m in sorted(alias):                  # a repeat merged away: its point at the same place as the one it
            tgt = alias[m]                       # went into (Experiment._apply_mask)
            while tgt in alias:
                tgt = alias[tgt]
            for i, p_ in enumerate(pts0.get(m, ())):
                if i < len(pts0.get(tgt, ())) and (tgt, pts0[tgt][i]) in why:
                    out.append((m, p_, '%s (merged into scan %s)' % (why[(tgt, pts0[tgt][i])], tgt)))
        return tuple((int(s_), int(p_), str(w)) for s_, p_, w in out)

    def _reflectivity_doubt(self, per_scan, pts, settings, qc, divide_by=None):
        """``reflectivity(monitor_doubt=)``: the rule's Report on the frames read, each scan's background boxes over
        Monc (its rows' last two columns) the witness, below 1.5 ``qc`` (and where ``real_change`` finds it) taken
        as changing for real. Rows divided by something else (``divide_by``, #921) are put back over Monc first, so
        that the rule's witness means what it always did."""
        from . import monitordoubt as md
        s = md.as_settings(settings)
        doubts = {}
        for n, rows in per_scan.items():
            sc = self.scans[n]
            npts = len(sc.columns.get('Monc', ()))
            back = np.ones(npts)
            if not divisor.is_default(divide_by):     # value over the divisor -> over Monc: x divisor / Monc
                back = divisor.scan_values(sc.columns, divide_by, npts) / np.asarray(sc.columns['Monc'], float)
            w, q = np.full(npts, np.nan), np.full(npts, np.nan)
            for i, p_ in enumerate(pts.get(n, [])):
                if 0 <= p_ < npts:
                    w[p_], q[p_] = (rows[i, 5] + rows[i, 6]) * back[p_], rows[i, 0]
            x = md.scan_axis(sc)[1]
            real = (np.isfinite(q) & (q < 1.5 * qc)) | md.real_change(x, w)
            d = md.scan_doubt(sc, witness=w, real=real, settings=s)
            if d is not None:
                read = np.zeros(npts, bool)
                read[[p_ for p_ in pts.get(n, []) if 0 <= p_ < npts]] = True
                d.off = d.off & read            # only the frames read are reported
                doubts[n] = d
        return md.Report(doubts, s, witness='the background')

    def _energy_kev(self, order):
        """The first scan's energy (keV) from its wavelength, or None."""
        from . import absorbers as absmod
        wl = self.scans[order[0]].parameters.get('Wavelength') if order and order[0] in self.scans else None
        return absmod.energy_kev(wl) if isinstance(wl, (int, float)) and wl > 0 else None

    def _absorber_factors(self, scans, unknown=None, calibrated_foils=True, absfac=None):
        """{scan: 1/T(n)}, what a count of each of ``scans`` is multiplied by to take its absorbers out (#921): its
        ``#A`` setting (0, no factor, where ``#A`` is missing: ``absorber_setting``, the owner 2026-11-19) through
        ``absorber_model`` (the calibrated foils at its energy). A factor not known at the scan's energy (absorbers in
        above 15 keV) raises ValueError, unless ``unknown`` is a dict: that scan then keeps its absorbers in (1.0) and
        ``unknown[scan]`` says why. ``calibrated_foils`` (#933): as ``absorber_model`` takes it (the preference);
        ``absfac`` (#934): a factor per unit or Foils given, in place of each scan's own model."""
        from .absorbers import attenuation
        out = {}
        for n in scans:
            setting = absorber_setting(self.scans[n].parameters)
            if not setting:
                out[n] = 1.0
                continue
            try:
                out[n] = float(attenuation(absfac if absfac is not None else self.absorber_model(n, calibrated_foils),
                                           setting))
            except ValueError as e:
                if unknown is None:
                    raise
                out[n], unknown[n] = 1.0, str(e)
        return out

    def _foil_prior(self, per_scan, order):
        """{join: (foil step, relative error, Monc/Monp)} for ``reflectivity.patch(prior=)``, as the window's foil
        prior takes them: the calibrated foils at the scans' energy, joins whose two scans share the wavelength."""
        fs = self._foil_settings(order)
        if fs is None:
            return {}
        mons, wls = {}, {}
        for j in range(len(order) - 1):
            ca, cb = self.scans[order[j]].columns, self.scans[order[j + 1]].columns
            if all(k in ca and k in cb for k in ('L', 'Monc', 'Monp')):
                mons[j] = refl.monitor_change(ca['L'], ca['Monc'], ca['Monp'], cb['L'], cb['Monc'], cb['Monp'])
            wls[j] = (self.scans[order[j]].parameters.get('Wavelength'),
                      self.scans[order[j + 1]].parameters.get('Wavelength'))
        first = {k: float(np.atleast_2d(per_scan[k])[0, 0]) for k in order}
        out = refl.foil_priors(order, fs[0], fs[1], mons, first)
        return {j: v for j, v in out.items() if wls[j][0] == wls[j][1]}

    def _foil_settings(self, order):
        """(the calibrated Foils at the scans' energy, {scan: absorber setting}) for the covariance of known foil
        ratios (#373), as the window's "Known ratio" takes them; None where the energy or the foils are not known."""
        from . import absorbers as absmod
        wl = self.scans[order[0]].parameters.get('Wavelength') if order and order[0] in self.scans else None
        if not isinstance(wl, (int, float)) or not wl > 0:
            return None
        foils = absmod.calibrated(absmod.energy_kev(wl))
        if foils is None:
            return None
        return foils, {k: self.scans[k].parameters.get('Absorber') for k in order if k in self.scans}

    def _between_scans(self, per_scan, order, pts, table, method):
        """({join: X}, {join: minutes}) for ``reflectivity(between_scans=)``; ({}, {}) when off."""
        from . import patching
        if not table:
            return {}, {}
        if method == 'legacy':
            raise ValueError('a between-scan step error needs the joint patch (the legacy files never change)')
        table = patching.between_scan_table(table)
        minutes = self._join_minutes(per_scan, order, pts)
        moved = self._join_moved(order)
        from . import joinchecks
        slope = joinchecks.join_slopes(per_scan, order)
        terms = {}
        for j in range(len(order) - 1):
            x = patching.between_scan_term(float(per_scan[order[j + 1]][:, 0].min()), minutes[j], table, moved[j],
                                           slope[j])
            if x:
                terms[j] = x
        return terms, minutes

    def _join_moved(self, order):
        """{join: whether the sample moved between its two scans (joinchecks.sample_moved), None not known}."""
        from . import joinchecks as jc
        out = {}
        for j in range(len(order) - 1):
            a, b = self.scans.get(order[j]), self.scans.get(order[j + 1])
            out[j] = None if a is None or b is None else jc.sample_moved(a.parameters, b.parameters)
        return out

    def _join_minutes(self, per_scan, order, pts):
        """{join: minutes from the earlier scan's overlap points to the later's (medians), or None}
        (``patching.join_minutes``)."""
        from . import patching
        return patching.join_minutes(per_scan, order, pts, lambda k: self.point_times(k).start)

    def join_checks(self, scans, result=None, **kw):
        """Each join of the reflectivity ``scans`` checked (``lss_core.joinchecks``; reports, changes nothing):
        the joint fit of each scan against the one before it (as ``patching.chain``), the truth where it is known
        (the calibrated foils' step, or 1 when both scans have the same absorber), the slit blades that moved,
        Monc/Monp across the join, the minutes between the overlap points, the slope change across the join, the
        sample's motors that moved (Sample_X, Tilt: #375) and the P29 verdict. ``result``: a ``reflectivity`` result of these scans to reuse; ``kw`` go to ``reflectivity``.
        The points the result's ``drops`` removed are left out of each join's fit (2026-12-04; before, the checks
        refitted every point).
        Returns a list of ``joinchecks.JoinCheck``."""
        from . import absorbers, joinchecks as jc, patching
        r = result if result is not None else self.reflectivity(scans, **kw)
        order = list(r.order)
        sc = patching.scans_from_reflectivity(r, order)
        drops = (r.settings or {}).get('drops') or {}
        if drops and r.points:                   # the points the patch's drops removed, out of the checks too
            gone = set(refl.drop_points(r.per_scan, order, r.points, drops)[0])
            sc = []
            for n in order:
                d = np.atleast_2d(np.asarray(r.per_scan[n], float))
                keep = np.array([(int(n), int(p)) not in gone for p in r.points[n]], bool)
                sc.append(patching.Scan(d[keep, 0], d[keep, 1], d[keep, 2], label='S# %d' % n))
        minutes = self._join_minutes(r.per_scan, order, r.points) if r.points else {}
        p0 = self.scans[order[0]].parameters
        energy = absorbers.energy_kev(p0['Wavelength']) if p0.get('Wavelength') else None
        foils = absorbers.calibrated(energy) if energy else None
        out = []
        for m in range(1, len(order)):
            a, b = sc[m - 1], sc[m]
            na, nb = order[m - 1], order[m]
            pa, pb = self.scans[na].parameters, self.scans[nb].parameters
            try:
                f = patching.joint_factor(a, b)
            except (ValueError, np.linalg.LinAlgError):
                continue
            c = jc.JoinCheck(m, na, nb, float(np.min(b.q)), float(np.max(a.q)), float(f.delta), float(f.err),
                             pa.get('Absorber'), pb.get('Absorber'))
            if c.absorber_a is not None and c.absorber_b is not None:
                if c.absorber_a == c.absorber_b:
                    c.truth, c.known, c.known_err = 'same absorber', 0.0, 0.0
                elif foils is not None:
                    ratio, rel = foils.step(c.absorber_a, c.absorber_b, qz=c.q_lo)
                    c.truth, c.known, c.known_err = 'foils', math.log(ratio), rel
            if c.truth is not None and r.settings.get('absorbers_out'):   # #921: rows over T(n): truth with them
                ab = self._absorber_factors([na, nb], {})
                c.known = c.known + math.log(ab[na] / ab[nb])
            if c.truth is not None:
                c.step = c.delta - c.known
                c.z = c.step / math.hypot(c.err, c.known_err)
            c.slits = jc.slit_changes(pa, pb)
            c.moved = jc.sample_moves(pa, pb)
            ca, cb = self.scans[na].columns, self.scans[nb].columns
            if all(k in ca and k in cb for k in ('L', 'Monc', 'Monp')):
                c.mon_ratio = refl.monitor_change(ca['L'], ca['Monc'], ca['Monp'], cb['L'], cb['Monc'], cb['Monp'])
            c.minutes = minutes.get(m - 1)
            c.slope = jc.slope_change(a, b)
            c.p29 = jc.p29_join(c.step, c.mon_ratio, c.slits)
            c.flags = jc.flags_of(c)
            out.append(c)
        return out

    def p29_check(self, **kw):
        """``joinchecks.RunCheck`` over every reflectivity series of the file (``lss_core.series``): did Monc follow
        the slit changes in this run (P29)? Returns (RunCheck, the JoinChecks used). ``kw`` go to ``reflectivity``."""
        from . import joinchecks as jc
        checks = []
        for s in self.series_info()[1]:
            if s.kind != 'reflectivity' or len(s.data_scans) < 2:
                continue
            try:
                checks += self.join_checks(list(s.data_scans), **kw)
            except Exception:                   # a series that cannot be reduced is left out
                continue
        return jc.p29_run(checks), checks

    @staticmethod
    def _apply_mask(per_scan, pts, alias, mask, ref=None):
        """Leave the masked points out of ``per_scan`` (and ``pts``) in place;
        returns the (scan, point) pairs left out, sorted. A point of a repeat
        merged away masks the point at the same position of the scan it went
        into; masked points of scans not in the reduction are ignored.
        ``ref``: the point lists before any pass left points out (default
        ``pts``), through which positions are mapped, so that a second pass
        (saturated points, the monitor rule) maps a repeat's point to the same
        point as the first would have (#669: mapped through a list an earlier
        pass had shortened, it left out the wrong one)."""
        from . import masks as maskmod
        ref = pts if ref is None else ref
        want = {}
        for s_, p_ in maskmod.Mask(mask):
            tgt = s_
            while tgt in alias:
                tgt = alias[tgt]
            if tgt != s_:
                if s_ not in ref or p_ not in ref[s_] or tgt not in ref:
                    continue
                p_ = ref[tgt][ref[s_].index(p_)]
            want.setdefault(tgt, set()).add(p_)
        masked = []
        for s_ in sorted(want):
            if s_ not in per_scan:
                continue
            keep = [i for i, p_ in enumerate(pts[s_]) if p_ not in want[s_]]
            masked += [(s_, p_) for p_ in pts[s_] if p_ in want[s_]]
            if keep:
                per_scan[s_] = per_scan[s_][keep]
                pts[s_] = [pts[s_][i] for i in keep]
            else:
                del per_scan[s_]
        return sorted(masked)

    def cut(self, scans, direction, range, axes='Pixels', summed=False, points=None, sum_mode='monitors',
            absfac=None, errors=None, monitor_gain=True, distance=None, db_pos=None,
            pinhole=True, bad_pixel_iterations=0, bad_pixel_factor=1, per_photon=False, reject=False,
            workers=None, background=None, background_factor=1.0, ignore_negative=False, progress=None,
            divide_by=None, pre=None):
        """Line cuts of the frames of ``scans``, as the window's Line/Area
        Cuts tab with the same settings (lss_core.cuts). ``direction``: one of
        cuts.DIRECTIONS ('Q H', 'Q V', 'Pix H', 'Pix V'); ``range``: (low,
        high) in Qz, Qxy or pixels; ``axes``: 'Pixels', 'Angles' or 'Q' (pixel
        cuts only), or a diffuse-cut axis for any cut it fits (F97,
        cuts.DIFFUSE_AXES: 'beta', 'beta-alpha', 'Qz' for vertical cuts,
        'Qxy' for horizontal ones); ``summed``: cut the mean of the frames (the window's
        "Sum"). Frames are divided by their monitor and multiplied by the
        absorber factor ``absfac`` (a number per unit, or
        lss_core.absorbers.Foils; None, the default since 2026-11-29: each scan's
        own, from its energy as the window's "from E", ``absorber_model``). In the budget error model (the default) a
        frame's raw counts are divided once by its normalisation number M / (A(n) × gain): a frame's cut is the cut of
        its counts divided by it, frames summed are Σ N / Σ n (#935, ``_cut_counts``), equal to normalising every pixel
        of every frame first to rounding (1e-12 relative, the owner's tolerance for this refactor); the legacy error
        model, the legacy mean and a background clipped by ``ignore_negative`` keep that per-pixel arithmetic.
        ``points``: {scan: [point numbers]}
        to use only some frames. Geometry from the SPEC header, unless
        ``distance`` (mm) and ``db_pos`` (column, row of the direct beam) are
        given, as when the window's "use SPEC values" box is unticked;
        ``pinhole`` (default, as the window): frames at Det_Th > 1° take the
        S4-detector distance (S7D_Dist) for the horizontal Angles/Q axis. ``errors``,
        ``monitor_gain``, ``per_photon``: as for ``fluorescence`` (the
        monitor rate for the dark term is the scan's median Monc/Seconds).
        ``sum_mode`` (with ``summed``): 'monitors', the frames summed and
        normalised once, ΣN/ΣM (F91, the default since 2026-11-23); 'mean', the
        legacy mean of the normalised frames. ``reject`` (with ``summed`` and
        'monitors'; F40): False (default) every pixel of every frame; True, or
        a false-alarm budget p (True: lss_core.stack.P_FALSE), leave out each
        pixel of a frame that Poisson cannot explain from the other frames
        (lss_core.stack.find) before summing; the result's ``rejection`` says
        what was left out. ``workers``: threads that read the frames beforehand (see ``reflectivity``).
        ``background``: the window's selected Background frames, {scan: [points]} (``gid_background`` makes the
        image B, σ_B with the same ``absfac``, ``errors``, ``monitor_gain``, ``per_photon`` and bad-pixel settings);
        each normalised frame, before any summing, becomes frame − ``background_factor`` × B, with variance
        σ² + factor² σ_B² and, in the budget model, B's monitor part added at −factor, as the window does when a
        background is selected; ``ignore_negative`` then sets negative pixels to 0 (its "ignore negative" box).
        None: nothing changes. The subtraction is lss_core.normalise.subtract_background, which the window calls too.
        ``progress``: an lss_core.progress.Progress checked before each background frame and each frame is read
        (once cancelled the call raises Cancelled); None: never stopped. ``pre`` (#933, lss_core.prereduce): the
        whole normalisation in one object, in place of ``absfac``, ``monitor_gain``, ``per_photon``,
        ``divide_by`` and the bad-pixel pass (which then stay at their defaults); its flat field too. The result's
        ``provenance`` (#938) gives the settings and each frame's factors."""
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by,
                           bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor)
        model = divisor.error_model(as_model(errors), pre.divide_by)     # #921: what is divided by
        det = _pilatus(pre, model)
        lo, hi = float(range[0]), float(range[1])
        frames = [f for f in self.frames(scans, **_dkw(pre.divide_by))
                  if points is None or f.scan not in points or f.index in points[f.scan]]
        if not frames:
            raise ValueError('no frames with images in scans %s' % list(scans))
        if reject and not (summed and sum_mode == 'monitors'):
            raise ValueError("reject= needs summed=True and sum_mode='monitors' (F40)")
        if summed and sum_mode not in ('monitors', 'mean'):
            raise ValueError("sum_mode must be 'monitors' or 'mean'")
        self._prefetch(frames, workers)
        bg = fac = None
        if background:
            fac = float(background_factor)
            bg = self._background_image(background, errors, pre, progress)
        if model.budget and not (summed and sum_mode == 'mean') and not (bg is not None and ignore_negative):
            res = self._cut_counts(det, frames, pre, model, bg, fac, direction, lo, hi, axes, summed, reject,
                                   distance, db_pos, pinhole, progress, scans)
        else:
            res = self._cut_pixels(det, frames, pre, model, bg, fac, direction, lo, hi, axes, summed, sum_mode,
                                   reject, ignore_negative, distance, db_pos, pinhole, progress, scans)
        res.provenance = prereduce.frame_provenance(                # #938; #961 row 4: the background's frames too
            self, frames, pre, 'Experiment.cut', errors=model,
            background=self._background_frames(background, pre) if background else None, background_factor=fac)
        return res

    def _cut_pixels(self, det, frames, pre, model, bg, fac, direction, lo, hi, axes, summed, sum_mode, reject,
                    ignore_negative, distance, db_pos, pinhole, progress, scans):
        """``cut`` in the per-pixel arithmetic: the legacy error model (its I²/M³ term is per pixel), the legacy mean,
        and a background clipped by ignore_negative (the clip is per pixel and per frame); ``_cut_counts`` otherwise."""
        from .errors import MonitorTerms
        data, errs, terms, geoms, labels, norms, counts, afs = [], [], [], [], [], [], [], []
        for k, f in enumerate(frames):
            if progress is not None:
                progress.check()
            det.openFile(f.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
            if reject:
                counts.append(np.array(det.imageData, float))
            d, e, af, g = self._frame_normalised(det, f, pre, model)
            afs.append(af)
            norms.append(cutmod.frame_normaliser(f.monitor, af, f.absorber, g))
            t_k = norm.frame_terms(('', k), d, f.monitor, model) if model.budget else None
            if bg is not None:
                d, e, t_k = norm.subtract_background(d, e, bg[0], bg[1], fac, ignore_negative, t_k, bg[2])
            data.append(d)
            errs.append(e)
            terms.append(t_k)
            geoms.append(self._cut_geometry(f, det.NCOLS, distance, db_pos, pinhole, axes))
            labels.append('S# %d_F# %d' % (f.scan, f.index))
        if summed:
            share = cutmod.sum_weights(norms, legacy=sum_mode == 'mean')
            t = None
            if model.budget:
                t = MonitorTerms()
                for x, wk in zip(terms, share):
                    if x is not None:
                        t.extend(x, wk)
            rej = None
            if reject:
                from . import stack
                rej = stack.find(counts, norms, p_false=stack.P_FALSE if reject is True else float(reject))
                d, e = stack.masked_sum(data, errs, norms, rej.mask)
            else:
                d, e = (cutmod.mean_frame(data, errs) if sum_mode == 'mean'
                        else cutmod.sum_frames(data, errs, norms))
            out = cutmod.frame_cut(det, d, e, direction, lo, hi, geoms[0], axes, absfac=afs[0],
                                   absnum=frames[0].absorber, terms=t)
            mon = [_cut_monitor(det, direction)]
            return CutResult([out], labels, 'S# %d' % min(scans), rej, mon,
                             self._background_cut(det, bg, fac, direction, lo, hi, geoms[0], axes, model)
                             if bg is not None else None)
        out, mon = [], []
        for d, e, g, f, t, af in zip(data, errs, geoms, frames, terms, afs):
            out.append(cutmod.frame_cut(det, d, e, direction, lo, hi, g, axes, absfac=af, absnum=f.absorber, terms=t))
            mon.append(_cut_monitor(det, direction))
        return CutResult(out, labels, monitor=mon,
                         background=(self._background_cut(det, bg, fac, direction, lo, hi, geoms[0], axes, model)
                                     if bg is not None else None))

    def _cut_counts(self, det, frames, pre, model, bg, fac, direction, lo, hi, axes, summed, reject, distance, db_pos,
                    pinhole, progress, scans):
        """``cut`` in the counts form (#935, stage 3 of the pre-reduction refactor #929), for the budget error model
        without the legacy mean or a clipped background: no pixel of a frame is normalised on its own. Each frame's
        raw counts are divided once by its normalisation number n = M / (A(n) × gain) (``_frame_unit``).

        - **A frame alone:** the cut of its raw counts, with its monitor terms on those counts, divided by n
          (cuts.frame_cut is linear in the counts, their σ and the monitor amplitudes). With a background, the cut of
          factor × B at the frame's geometry (``_background_cut``, CutResult.background's) is taken off it, its
          variance added and B's monitor amplitudes added at −1: B is subtracted from each frame before it is cut,
          as before, by linearity.
        - **Frames summed:** Σ N / Σ n (cuts.CountSum; the owner's F91), the background taken from the sum
          (``CountSum.result``), the frames' monitor terms on their raw counts at u_M / Σ n; with ``reject``, the
          pixels stack.find leaves out are left out of both sums (``CountSum.of``).

        The numbers are those of the per-pixel arithmetic to rounding (1e-12 relative, the owner's tolerance for this
        refactor; docs/OUTPUT_DECISIONS.md); the results' structure and their monitor terms mean what they did."""
        from .errors import MonitorTerms
        labels, geoms, kept, out, mon = [], [], [], [], []
        total = cutmod.CountSum() if summed and not reject else None
        held = ([], [], []) if reject else None          # each frame's raw counts, variance and n, for stack.find
        pixel_cut = cutmod._direction(direction) in (2, 3)     # B's pixels are the same at every frame's geometry
        bgcut = None
        for k, f in enumerate(frames):
            if progress is not None:
                progress.check()
            det.openFile(f.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
            counts, errs = det.imageData, det.errorData
            n, af = self._frame_unit(f, pre)
            g = self._cut_geometry(f, det.NCOLS, distance, db_pos, pinhole, axes)
            geoms.append(g)
            labels.append('S# %d_F# %d' % (f.scan, f.index))
            if summed:
                kept.append((('', k), counts, f.monitor, af))
                if reject:
                    held[0].append(np.array(counts, float))
                    held[1].append(np.square(np.asarray(errs, dtype=float)))
                    held[2].append(n)
                else:
                    total.add(counts, errs, n)
                continue
            c = np.array(cutmod.frame_cut(det, counts, errs, direction, lo, hi, g, axes, absfac=af, absnum=f.absorber,
                                          terms=norm.frame_terms(('', k), counts, f.monitor, model)), float)
            c[:, 1], c[:, 2] = norm.divide_counts(c[:, 1], c[:, 2], n)
            amps = {key: a / n for key, a in _cut_monitor(det, direction).items()}
            if bg is not None:
                if bgcut is None or not pixel_cut:
                    bgcut = self._background_cut(det, bg, fac, direction, lo, hi, g, axes, model)
                bc, bamps = bgcut
                c[:, 1] = c[:, 1] - bc[:, 1]
                c[:, 2] = np.sqrt(c[:, 2] ** 2 + bc[:, 2] ** 2)
                amps.update((key, -a) for key, a in bamps.items())
            out.append(c)
            mon.append(amps)
        if not summed:
            shared = None
            if bg is not None:
                shared = (bgcut if pixel_cut else
                          self._background_cut(det, bg, fac, direction, lo, hi, geoms[0], axes, model))
            return CutResult(out, labels, monitor=mon, background=shared)
        rej = None
        if reject:
            from . import stack
            rej = stack.find(held[0], held[2], p_false=stack.P_FALSE if reject is True else float(reject))
            total = cutmod.CountSum.of(held[0], held[1], held[2], rej.mask)
        total.check()
        d, e = total.result() if bg is None else total.result(bg[0], bg[1], fac)
        whole = 0.0                                      # Σ n over every frame: the monitor terms' share, as before
        for n in total.weights:
            whole += n
        t = MonitorTerms()
        for i, (key, counts, monitor, _af) in enumerate(kept):
            t.extend(norm.frame_terms(key, counts, monitor, model, 1.0 / whole))
            if i == 0 and bg is not None:
                t.extend(bg[2], -fac)                    # B's monitor part, once, after the first frame's
        out = cutmod.frame_cut(det, d, e, direction, lo, hi, geoms[0], axes, absfac=kept[0][3],
                               absnum=frames[0].absorber, terms=t)
        return CutResult([out], labels, 'S# %d' % min(scans), rej, [_cut_monitor(det, direction)],
                         self._background_cut(det, bg, fac, direction, lo, hi, geoms[0], axes, model)
                         if bg is not None else None)

    def _cut_geometry(self, f, ncols, distance=None, db_pos=None, pinhole=True, axes='Pixels'):
        """cuts.Geometry of frame ``f`` as ``cut`` takes it: ``_frame_angles`` (``ncols`` the detector's columns), the
        sample-detector distance S2D_Dist or ``distance``, and with ``pinhole`` the S4-detector distance for the angle,
        Q and diffuse axes of frames above Det_Th 1°."""
        p = self.scans[f.scan].parameters
        wl, alpha, incidence, dth, (xc, yc) = self._frame_angles(f, ncols, db_pos)
        dist = p['S2D_Dist'] if distance is None else float(distance)
        if pinhole and axes in ('Angles', 'Q') + cutmod.DIFFUSE_AXES and np.degrees(dth) > 1.0:
            dist = pinhole_distance(p)
        return cutmod.Geometry(wl, alpha, incidence, dth, -p['g_l2'] * np.tan(alpha), dist, p['S2D_Dist'], xc, yc)

    def _frame_unit(self, f, pre):
        """(n, absorber factor) of frame ``f`` (a Frame of ``frames``) under ``pre``: its normalisation number n = M /
        (A(n) × gain) (normalise.counts_per_unit of prereduce.frame_factors), what its raw counts are divided by in
        the counts form (#935) and its weight in Sum All, and the absorber factor model."""
        ff = prereduce.frame_factors(self, f, pre)
        return norm.counts_per_unit(*_ff_unit(ff)), ff.absfac

    def _normalised_counts(self, counts, errors, f, pre, model):
        """(R, σ_R) of the raw ``counts`` (σ ``errors``) of frame ``f``, a whole frame or the pixels a reduction uses:
        in the budget model divided once by the frame's normalisation number (normalise.divide_counts, #935); in the
        legacy model the per-pixel arithmetic of ``_frame_normalised`` (normalise.normalise_frame), which works pixel
        by pixel, so a region of it is that region of the whole frame's, bit for bit."""
        if model.budget:
            return norm.divide_counts(counts, errors, self._frame_unit(f, pre)[0])
        ff = prereduce.frame_factors(self, f, pre)
        return norm.normalise_frame(counts, errors, ff.divisor, ff.absfac, ff.absorber, model=model, gain=ff.gain)

    @staticmethod
    def _background_cut(det, bg, fac, direction, lo, hi, g, axes, model):
        """(cut, {key: monitor amplitudes}) of ``fac`` × the background image ``bg`` (B, σ_B, B's monitor terms), cut
        as each frame was in ``cut`` at the geometry ``g`` (the first frame's; a pixel cut's pixels do not depend on
        it, a Q cut's do): the part every frame's cut had subtracted, which all of them share (CutResult.background)."""
        from .errors import MonitorTerms
        t = None
        if model.budget:
            t = MonitorTerms()
            t.extend(bg[2], fac)
        c = cutmod.frame_cut(det, fac * bg[0], fac * bg[1], direction, lo, hi, g, axes, terms=t)
        return np.array(c, float), _cut_monitor(det, direction)

    def _frame_normalised(self, det, f, pre, model):
        """(R, σ_R, absorber factor, gain) of the frame ``f`` just read into ``det``: divided by its monitor (what
        ``pre``, a PreReduction, divides by: ``frames`` put it in ``f.monitor``), times its absorber factor
        (``_frame_absfac``) and the gain of what it is divided by (``_scan_gain``), σ_R in the error model ``model``
        (norm.normalise_frame; the window's sumFiles of one frame). How ``cut``, ``gioxs`` and ``gisaxs_frame``
        normalise a frame in the legacy error model, with the legacy mean and with a background clipped by
        ``ignore_negative``; the budget model's paths divide the counts they use once (``_normalised_counts``,
        ``_cut_counts``, #935)."""
        ff = prereduce.frame_factors(self, f, pre)          # #934: the frame's factors, worked out in one place
        d, e = norm.normalise_frame(det.imageData, det.errorData, ff.divisor, ff.absfac, ff.absorber, model=model,
                                    gain=ff.gain)
        return d, e, ff.absfac, ff.gain

    def _frame_absfac(self, scan, pre):
        """The absorber factor of ``scan``'s frames as ``pre`` asks (#933): the factor ``pre`` gives, 1.0 with the
        absorbers kept in, else the scan's own model at its energy (``absorber_model``, the calibrated foils as
        ``pre`` prefers)."""
        af = pre.frame_absfac
        return af if af is not None else self.absorber_model(scan, pre.calibrated_foils)

    def _gioxs_geometry(self, f, ncols, db_pos=None):
        """lss_core.gioxs.Geometry of frame ``f`` as the window's GIOXS takes it: the header's wavelength and
        sample–detector distance (S2D_Dist), α from the frame's L, the true incidence (cuts.true_incidence), and the
        direct beam (column, row) from DBPos (column ``ncols`` − 1 − DBPos[1], row DBPos[0]) or ``db_pos``."""
        from . import gioxs as gioxsmod
        p = self.scans[f.scan].parameters
        wl, alpha, incidence, _tth, centre = self._frame_angles(f, ncols, db_pos, two_theta=False)
        return gioxsmod.Geometry(wl, p['S2D_Dist'], alpha, incidence, centre)

    def _frame_angles(self, f, ncols, db_pos=None, two_theta=True):
        """FrameAngles of frame ``f`` (a Frame of ``frames``): the header's wavelength (Å); α from the frame's Qz
        (arcsin(Qz λ / 4π), rad); the true incidence (cuts.true_incidence); 2θ (rad) from the Det_Th column, else from H
        and K (None when ``two_theta`` is False); the direct beam's (column, row): column ``ncols`` − 1 − DBPos[1], row
        DBPos[0], or ``db_pos`` (column, row) where given. The one place ``cut``, GIOXS, GISAXS and GID take a
        frame's geometry (#684)."""
        p = self.scans[f.scan].parameters
        cols = self.scans[f.scan].columns
        wl = p['Wavelength']
        alpha = np.arcsin(f.qz * wl / 4.0 / np.pi)
        dth = None
        if two_theta:
            if 'Det_Th' in cols:
                dth = cols['Det_Th'][f.index] * np.pi / 180.0
            else:
                dth = 2.0 * np.arcsin(np.sqrt(cols['H'][f.index] ** 2 + cols['K'][f.index] ** 2) * wl / 4.0 / np.pi)
        centre = ((float(ncols) - 1 - p['DBPos'][1], p['DBPos'][0]) if db_pos is None
                  else (float(db_pos[0]), float(db_pos[1])))
        return FrameAngles(wl, alpha, cutmod.true_incidence(cols, f.index, wl, p['In_Rot']), dth, centre)

    def _gioxs_chosen(self, scans, points, pre):
        """[(place, Frame)] of the frames of ``scans`` (only ``points``, {scan: [points]}, where given), ``place`` the
        frame's row among all the frames of ``scans`` (the window's frame list), listed with ``pre``'s divisor."""
        listed = self.frames(scans, **_dkw(pre.divide_by))
        chosen = [(k, f) for k, f in enumerate(listed)
                  if points is None or f.scan not in points or f.index in points[f.scan]]
        if not chosen:
            raise ValueError('no frames with images in scans %s' % list(scans))
        return chosen

    def _gioxs_frames(self, scans, points, errors, pre, progress, columns=None, chosen=None):
        """([(place, Frame)], normalised frames, their σ, the detector's columns) of the frames of ``scans`` (only
        ``points``, {scan: [points]}, where given; ``_gioxs_chosen``, or ``chosen`` as it lists them), each read and
        normalised as ``cut`` normalises one frame (``_normalised_counts``: in the budget model its counts divided once
        by its normalisation number, #935). ``columns``: a slice of the columns to keep, the band ``gioxs`` sums, so
        that only those pixels are normalised and kept (#935); None, the whole frame (``gioxs_frame``). ``progress``:
        checked first, updated as each frame is read and checked after the last. How ``gioxs`` and ``gioxs_frame``
        read their frames. ``pre``: the PreReduction (#933), its bad-pixel pass included (none by default, as
        before)."""
        if progress is not None:
            progress.check()
        model = divisor.error_model(as_model(errors), pre.divide_by)     # #921
        det = _pilatus(pre, model)
        if chosen is None:
            chosen = self._gioxs_chosen(scans, points, pre)
        self._prefetch([f for _k, f in chosen])
        data, errs = [], []
        for i, (_k, f) in enumerate(chosen):
            if progress is not None:
                progress.update(i, len(chosen), 'GIOXS: frame %d of %d' % (i + 1, len(chosen)))
            det.openFile(f.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
            counts, sigma = det.imageData, det.errorData
            if columns is not None:
                counts, sigma = counts[:, columns], sigma[:, columns]
            d, e = self._normalised_counts(counts, sigma, f, pre, model)
            data.append(d)
            errs.append(e)
        if progress is not None:
            progress.check()
        return chosen, data, errs, det.NCOLS

    def gioxs_frame(self, scans, points=None, errors=None, absfac=None, monitor_gain=True, per_photon=False,
                    db_pos=None, progress=None, divide_by=None, pre=None):
        """The frames of ``scans`` as the experiment layout's GIOXS Raw data shows them (#399 part 4): their mean
        (lss_core.gioxs.mean_frame of the frames read and normalised as ``gioxs`` reads them: the frame whose columns
        ``gioxs`` sums when all the frames make one group), the direct beam's (column, row) from DBPos or ``db_pos``,
        the dialog's band about it (gioxs.default_band) and each frame's scan, point, Qz, Monc and absorber. It
        reads every frame, so a page calls it in a worker. Returns a lss_core.gioxs.MeanFrame. ``divide_by``
        (#921): what each frame is divided by, as for ``gioxs``; ``pre`` (#933) as for ``gioxs``."""
        from . import gioxs as gioxsmod
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by)
        chosen, data, errs, ncols = self._gioxs_frames(scans, points, errors, pre, progress)
        image, error = gioxsmod.mean_frame(data, errs)
        cen = self._gioxs_geometry(chosen[0][1], ncols, db_pos).cen
        beam = (float(cen[0]), float(cen[1]))
        info = [gioxsmod.FrameInfo(int(f.scan), int(f.index), float(f.qz), float(f.monitor), int(f.absorber))
                for _k, f in chosen]
        return gioxsmod.MeanFrame(image, error, beam, gioxsmod.default_band(beam), info, provenance=(   # #938
            prereduce.frame_provenance(self, [f for _k, f in chosen], pre, 'Experiment.gioxs_frame',
                                       errors=as_model(errors))))

    def gioxs(self, scans, background=None, band=None, aveframe=None, avepoint=1, errors=None, absfac=None,
              monitor_gain=True, per_photon=False, db_pos=None, points=None, progress=None, divide_by=None, pre=None):
        """GIOXS profiles of the frames of ``scans``, as the main window's GIOXS dialog makes them (lss_core.gioxs,
        moved from MainWindow.pilGioxsRun; #399 part 4): each frame read and normalised as ``cut`` normalises it
        (``absfac``, ``monitor_gain``, ``per_photon``, ``errors``), the frames grouped ``aveframe`` at a time (None:
        all in one group, the dialog's default), each group's mean frame summed over the columns ``band`` (low,
        high, both included; None: the direct beam's column ± 4, from DBPos or ``db_pos``, as the dialog) against
        Qz (the header distance, every group at the first frame's geometry, as the window), minus the background's
        profile, and ``avepoint`` neighbours averaged (exact errors, #448).

        ``background``: the background frames, {scan: [points]} or [scans] (all their frames), averaged into the
        window's background image (``gid_background``) and summed in the same columns and on the same rows as the
        sample, at the sample's geometry (its incidence, distance and direct beam, whatever incidence the background
        frames record: a background taken with the sample lowered often records α ≈ 0), so subtracted pixel row by
        pixel row; None or empty: nothing subtracted. ``points``: {scan: [points]} to use only some frames; the names
        and labels number the frames by their place among all the frames of ``scans`` (the window's frame list's
        rows). ``progress``: an lss_core.progress.Progress, updated as each frame is read, checked before each
        background frame and before the reduction; once cancelled the call raises Cancelled. Returns a
        lss_core.gioxs.GIOXSResult. ``divide_by`` (#921, lss_core.divisor; None: Monc): what each frame is divided by,
        Monc, Monp, the counting time or nothing, with that divisor's gain (``monitor_gain``). ``pre`` (#933,
        lss_core.prereduce): the whole normalisation in one object, in place of ``absfac``, ``monitor_gain``,
        ``per_photon`` and ``divide_by``, with its flat field and bad-pixel pass (none by default, as before)."""
        from . import gioxs as gioxsmod
        from .errors import MonitorTerms
        from .images import read_pilatus
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by)
        if progress is not None:
            progress.check()
        chosen = self._gioxs_chosen(scans, points, pre)
        ncols = np.shape(read_pilatus(chosen[0][1].path, exact_flat_field=False))[1]     # the frame's size only
        geometry = self._gioxs_geometry(chosen[0][1], ncols, db_pos)
        if band is None:
            band = gioxsmod.default_band(geometry.cen)
        # #935: only the band's columns are read on, normalised and averaged (a profile sums nothing else). The slice
        # is the one gioxs.band_sum takes, so a region of the frame is the pixels it summed, and a crop's own columns
        # are its band; the profiles' rows, and so their Qz, are the whole frame's
        lo, hi = gioxsmod.band_columns(band)
        cols = np.s_[lo:hi + 1]
        chosen, data, errs, ncols = self._gioxs_frames(scans, points, errors, pre, progress, cols, chosen)
        inner = (0, np.shape(data[0])[1] - 1)
        model = divisor.error_model(as_model(errors), pre.divide_by)
        # #607 (the owner's b2, 2026-12-20): in the budget model each frame's monitor part, as the window's sumFiles
        # of one frame keeps it (the cut's frame_terms), so that the profiles' errors carry the monitor term
        terms = ([norm.frame_terms(('', k), d, f.monitor, model) for (k, f), d in zip(chosen, data)]
                 if model.budget else None)
        bg = bg_error = bg_terms = None
        if background:
            if isinstance(background, dict):
                want = {int(s): [int(p) for p in pts] for s, pts in background.items()}
            else:
                want = self.every_frame(background)
            bg, bg_error, bg_terms = self._background_image(want, errors, pre, progress)   # gid_background's
            bg, bg_error = bg[:, cols], bg_error[:, cols]
            if not model.budget:
                bg_terms = None
            if bg_terms is not None:
                crop = MonitorTerms()
                crop.terms = [(key, c[:, cols], cu) for key, c, cu in bg_terms.terms]
                bg_terms = crop
            if progress is not None:
                progress.check()
        res = gioxsmod.reduce(data, errs, geometry, bg, bg_error, inner, aveframe, avepoint,
                              labels=[k for k, _f in chosen], terms=terms, bg_terms=bg_terms)
        res.band = tuple(band)                          # the frame's columns, not the crop's
        res.scans = sorted(int(s) for s in scans)
        res.provenance = prereduce.frame_provenance(     # #938; #961 row 4: the background's frames, taken off at 1
            self, [f for _k, f in chosen], pre, 'Experiment.gioxs', errors=model,
            background=self._background_frames(want, pre) if background else None)
        if progress is not None:
            progress.update(len(chosen), len(chosen), 'GIOXS: done')
        return res

    def gisaxs_frame(self, scans, points=None, raw_counts=False, distance=None, db_pos=None, pinhole=True,
                     errors=None, absfac=None, monitor_gain=True, per_photon=False, background=None,
                     background_factor=1.0, ignore_negative=False, progress=None, held_background=None, listing=None,
                     divide_by=None, pre=None):
        """The frame ``gisaxs`` regrids, made but not regridded (#399 part 5): the frames of ``scans`` read and
        normalised as ``gisaxs`` reads them (every argument as ``gisaxs`` takes it), several summed (ΣN/ΣM per Monc, the mean of raw
        counts; in the budget model the raw counts summed and divided once, cuts.CountSum, #935), the background
        subtracted, and the geometry of the first frame, without the q map (the Delaunay
        triangulation and the regridding), which a page that only shows the frame does not need. Returns a
        lss_core.gisaxs.GISAXSFrame: ``data`` and ``error`` (rows × columns, what ``qmap`` is given), ``geometry``,
        the frames' ``labels``, the ``scans``, the ``settings`` and each frame's ``monitor`` and ``absorber``.
        ``progress``: checked before the background and each frame (a call that is cancelled raises Cancelled).
        ``held_background``: the background image ``_background_image`` made, (B, σ_B, terms), for a caller that reads
        the frames of a series one at a time (``gisaxs_track``) and would otherwise read the background frames again
        for each; ``background`` still says which frames it is, for the settings. ``listing``: a FrameListing handed to
        ``frames`` (a series read frame by frame lists the image folder once, not once per frame). ``pre`` (#933): as
        for ``gisaxs``."""
        from . import gisaxs as gisaxsmod
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by)
        model = as_model(errors) if raw_counts else divisor.error_model(as_model(errors), pre.divide_by)
        det = _pilatus(pre, model)
        chosen = [f for f in self.frames(scans, listing, **_dkw(None if raw_counts else pre.divide_by))
                  if points is None or f.scan not in points or f.index in points[f.scan]]
        if not chosen:
            raise ValueError('no frames with images in scans %s' % list(scans))
        if raw_counts and background:
            raise ValueError('background= is subtracted from the frames per Monc: not with raw_counts=True')
        if progress is not None:
            progress.check()
        self._prefetch(chosen)
        bg = None
        if background:
            if held_background is not None:
                bg = held_background
            else:
                bg = self._background_image(self._gisaxs_background_frames(background), errors, pre, progress)
        fac = float(background_factor)
        # #935: in the budget model the frames' raw counts are summed and divided once, Σ N / Σ n (one frame: N / n),
        # the background taken from that (cuts.CountSum); the legacy model and a background clipped by
        # ignore_negative keep the per-pixel arithmetic
        counts_form = not raw_counts and model.budget and not (bg is not None and ignore_negative)
        total = cutmod.CountSum() if counts_form else None
        data, errs, norms = [], [], []
        for i, f in enumerate(chosen):
            if progress is not None:
                progress.update(i, len(chosen), 'GISAXS: frame %d of %d' % (i + 1, len(chosen)))
            det.openFile(f.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
            if counts_form:
                total.add(det.imageData, det.errorData, self._frame_unit(f, pre)[0])
                continue
            if raw_counts:
                d, e = np.array(det.imageData, float), np.array(det.errorData, float)
            else:
                d, e, af, g = self._frame_normalised(det, f, pre, model)
                norms.append(cutmod.frame_normaliser(f.monitor, af, f.absorber, g))
                if bg is not None:
                    d, e, _t = norm.subtract_background(d, e, bg[0], bg[1], fac, ignore_negative)
            data.append(d)
            errs.append(e)
        if progress is not None:
            progress.check()
        if counts_form:
            if len(chosen) > 1:
                total.check()                              # sum_frames' rule; one frame is divided as it is
            d, e = total.result() if bg is None else total.result(bg[0], bg[1], fac)
        elif len(data) == 1:
            d, e = data[0], errs[0]
        elif raw_counts:
            d, e = cutmod.mean_frame(data, errs)
        else:
            d, e = cutmod.sum_frames(data, errs, norms)
        f = chosen[0]
        p = self.scans[f.scan].parameters
        wl, alpha, incidence, dth, (xc, yc) = self._frame_angles(f, det.NCOLS, db_pos)
        dist = p['S2D_Dist'] if distance is None else float(distance)
        geometry = gisaxsmod.Geometry(dist, xc, yc, gisaxsmod.horizontal_distance(dist, pinhole_distance(p), dth, pinhole),
                                      alpha, incidence, dth, wl, det.pix_size,
                                      int(det.NCOLS), int(det.NROWS))
        settings = dict(raw_counts=bool(raw_counts), distance=None if distance is None else float(distance),
                        db_pos=None if db_pos is None else [float(db_pos[0]), float(db_pos[1])], pinhole=bool(pinhole),
                        summed=len(chosen) > 1, background=bg is not None, background_factor=fac,
                        ignore_negative=bool(ignore_negative))
        if not raw_counts and not divisor.is_default(pre.divide_by):       # #921: what each frame was divided by
            settings['divide_by'] = divisor.check(pre.divide_by)
        return gisaxsmod.GISAXSFrame(d, e, geometry, ['S# %d_F# %d' % (g.scan, g.index) for g in chosen],
                                     sorted(int(s) for s in scans), settings, [float(g.monitor) for g in chosen],
                                     [int(g.absorber) for g in chosen], provenance=prereduce.frame_provenance(
                                         self, chosen, pre, 'Experiment.gisaxs_frame', raw=bool(raw_counts),
                                         errors=model, background_factor=fac, background=(   # #938; #961 row 4
                                             self._background_frames(self._gisaxs_background_frames(background),
                                                                     pre, listing) if background else None)))

    def gisaxs(self, scans, points=None, raw_counts=False, distance=None, db_pos=None, pinhole=True, errors=None,
               absfac=None, monitor_gain=True, per_photon=False, background=None, background_factor=1.0,
               ignore_negative=False, progress=None, divide_by=None, pre=None):
        """The GISAXS q map of the frames of ``scans``, as the main window's "Show GISAXS" makes it (lss_core.gisaxs,
        moved from MainWindow.showPilGISAXS; #399 part 5): each frame read and normalised as ``cut`` normalises it
        (per Monc, times the absorber factor ``absfac`` and the Monc gain ``monitor_gain`` / ``per_photon``, σ in the
        model ``errors``); several frames are summed as the window's Sum All, the frames' counts and monitors summed
        and normalised once, ΣN/ΣM (cuts.CountSum in the budget model, #935; cuts.sum_frames in the legacy one).
        ``raw_counts`` (the window's preference ``gisaxs_raw_counts``): the
        raw counts instead, their mean when several; no background then. The map is made at the first frame's geometry
        and regridded linearly onto a (Qxy, Qz) grid (``gisaxs.qmap``).

        The geometry is the window's (lss_core.gisaxs): the header's sample-detector distance S2D_Dist and DBPos, or
        ``distance`` (mm) and ``db_pos`` (column, row of the direct beam) as the window's typed ones; ``pinhole``
        (True, as the window's box): the horizontal angle takes the S4–S5 pinhole distance above Det_Th 1°, the header
        distance below it and otherwise (``gisaxs.horizontal_distance``; #682, the owner's a2 of 2026-12-20,
        provisional). ``points``: {scan: [point numbers]} to use only some frames.

        ``background``: {scan: [points]} or [scans] (all their frames), the Background frames, made into the image B
        (``gid_background``) and subtracted from each normalised frame, before any summing, at ``background_factor``
        (σ² + factor² σ_B²; ``ignore_negative`` then sets negative pixels to 0), as ``cut`` does; None or empty:
        nothing subtracted. ``progress``: an lss_core.progress.Progress checked before the background and each frame
        (a call that is cancelled raises Cancelled). Returns a lss_core.gisaxs.GISAXSMap with its ``recipe``.
        ``pre`` (#933, lss_core.prereduce): the whole normalisation in one object, in place of ``absfac``,
        ``monitor_gain``, ``per_photon`` and ``divide_by``, with its flat field and bad-pixel pass."""
        from . import gisaxs as gisaxsmod
        prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by)
        fr = self.gisaxs_frame(scans, points, raw_counts, distance, db_pos, pinhole, errors, absfac, monitor_gain,
                               per_photon, background, background_factor, ignore_negative, progress,
                               **_dkw(divide_by), **({} if pre is None else {'pre': pre}))
        m = gisaxsmod.qmap(fr.data, fr.error, fr.geometry)
        m.labels, m.scans, m.settings = list(fr.labels), list(fr.scans), dict(fr.settings)
        m.provenance = prereduce.Provenance.combined([fr.provenance], 'Experiment.gisaxs')          # #938: the frame's
        m.recipe = gisaxsmod.script(self.specfile, scans, raw_counts, distance, db_pos, pinhole, errors, absfac,
                                    monitor_gain, per_photon, background, background_factor, ignore_negative,
                                    divide_by, pre)
        if progress is not None:
            progress.update(len(fr.labels), len(fr.labels), 'GISAXS: done')
        return m

    def gisaxs_cut(self, scans, direction, range, **map_kw):
        """A cut of the GISAXS q map of ``scans``, as the main window's GISAXS view cuts it (lss_core.gisaxs.cut; #399
        part 5): ``direction`` 'H' (a qy cut, along Qxy, the band a (low, high) range in Qz) or 'V' (a qz cut, along Qz,
        the band a range in Qxy), every bin of the band summed, both ends included, with the exact error of the
        regridding. ``map_kw``: what ``gisaxs`` takes (``points``, ``raw_counts``, ``distance``, ``db_pos``,
        ``pinhole``, ``errors``, ``absfac``, ``monitor_gain``, ``per_photon``, ``background``, ``background_factor``,
        ``ignore_negative``, ``progress``). Returns a lss_core.gisaxs.GISAXSCut with its ``recipe`` and the map's."""
        from . import gisaxs as gisaxsmod
        if direction not in gisaxsmod.DIRECTIONS:
            raise ValueError('direction: one of %s, not %r' % (', '.join(gisaxsmod.DIRECTIONS), direction))
        m = self.gisaxs(scans, **map_kw)
        return gisaxsmod.make_cut(m, direction, range, self.specfile, scans,
                                  **{k: map_kw[k] for k, _d in gisaxsmod.MAP_DEFAULTS if k in map_kw})

    def _gisaxs_background_frames(self, background):
        """{scan: [points]} of ``background`` ({scan: [points]} or [scans], all their frames), as ``gisaxs_frame`` reads it."""
        if isinstance(background, dict):
            return {int(s): [int(p) for p in pts] for s, pts in background.items()}
        return self.every_frame(background)

    def gisaxs_track(self, scans, direction, range, time='clock', **map_kw):
        """A GISAXS band's intensity and position frame by frame against time (#399 part 5, the experiment layout's GISAXS
        Dynamics): per frame, the q map of that frame alone (``gisaxs`` of that frame, every keyword as ``gisaxs`` takes
        it, so each frame's map is made with its own header's geometry) and its cut in ``direction`` ('H': a qy cut, the
        band a (low, high) range in Qz; 'V': a qz cut, the band a range in Qxy; as ``gisaxs_cut``), both ends included.
        Where consecutive frames share a geometry the first one's triangulation and weights are reused
        (lss_core.gisaxs.remap: the same numbers as a map of its own). Returns a lss_core.gisaxs.Track, with the
        ``provenance`` of the frames it read, each as its map took it, and of the background (#961 row 8).

        **Intensity** ``y`` is the cut's points summed (the band summed over the cut's axis too, over its whole range),
        ``sigma`` its exact error, from the cut's covariance: σ_y² = 1ᵀ C 1, not Σ σ_i², since the points share pixels
        (lss_core.gisaxs.band_moments). With a ``background``, its error is common to the frames (one B is
        subtracted from all): where all frames share one geometry it moves every frame's sum together, so it can
        neither make a trend nor hide one. Where the frames' geometries differ, each frame's map regrids B with its
        own geometry, so the background's part is only partly common: ``sigma_frame``, what ``trends.compare`` is
        given (with its defaults), leaves out the whole of ``shared``, including the uncommon remainder, a slight
        understatement of the frames' independent error. ``shared`` is the background's part, per frame (the same
        in each where the geometry is). With ``ignore_negative`` the clamp is not
        linear, and the shared part is that of B before it, an approximation the notes say. Without a background the
        two are equal.

        **Position** ``position`` is the intensity-weighted centroid x̄ = Σ x_i I_i / Σ I_i of the cut's points along its
        axis (Qxy for 'H', Qz for 'V'), ``position_sigma`` its error by the delta method on the cut's full
        covariance. It is model-free (no fit, no threshold) and moves with whatever lies under the band, the
        background included. Where Σ I is not above 0 it is NaN, and ``notes`` says which frames. Where no pixel of the
        frame lies under the band at all (every bin of it is the fill outside the data) there is no measurement: the
        sum, its error and the position are NaN (never a 0 error to ``trends.compare``), and ``notes`` names the
        frames.

        ``time``: 'clock' (the default) or 'exposure', as ``diffuse_track`` (``_track_times``). ``map_kw``: what
        ``gisaxs`` takes but ``points`` is applied to the frames (``points``, ``raw_counts``, ``distance``, ``db_pos``,
        ``pinhole``, ``errors``, ``absfac``, ``monitor_gain``, ``per_photon``, ``background``, ``background_factor``,
        ``ignore_negative``, ``progress``)."""
        from . import gisaxs as gisaxsmod
        from . import trends
        if direction not in gisaxsmod.DIRECTIONS:
            raise ValueError('direction: one of %s, not %r' % (', '.join(gisaxsmod.DIRECTIONS), direction))
        if time not in gisaxsmod.TRACK_TIMES:
            raise ValueError('time: one of %s, not %r' % (', '.join(gisaxsmod.TRACK_TIMES), time))
        known = {k for k, _d in gisaxsmod.MAP_DEFAULTS} | {'points', 'progress'}
        if set(map_kw) - known:
            raise TypeError('unknown keywords: %s' % ', '.join(sorted(set(map_kw) - known)))
        points = map_kw.pop('points', None)
        progress = map_kw.pop('progress', None)
        kw = dict(gisaxsmod.MAP_DEFAULTS)
        kw.update(map_kw)
        band = (float(range[0]), float(range[1]))
        listing = FrameListing(once=True)                  # the image folders listed once for the whole series
        frames = [f for f in self.frames(scans, listing)
                  if points is None or f.scan not in points or f.index in points[f.scan]]
        if not frames:
            raise ValueError('no frames with images in scans %s' % list(scans))
        if kw['raw_counts'] and kw['background']:
            raise ValueError('background= is subtracted from the frames per Monc: not with raw_counts=True')
        fac = float(kw['background_factor'])
        bg_frames, held, shared_pix = None, None, None
        if kw['background']:
            bg_frames = self._gisaxs_background_frames(kw['background'])
            if progress is not None:
                progress.check()
            held = self._background_image(bg_frames, kw['errors'],
                                          prereduce.of(kw['pre'], absfac=kw['absfac'], monitor_gain=kw['monitor_gain'],
                                                       per_photon=kw['per_photon'], divide_by=kw['divide_by']),
                                          progress)
            shared_pix = (fac * np.asarray(held[1], float)) ** 2
        frame_kw = {k: v for k, v in kw.items()}
        n = len(frames)
        rows, labels, last, made = [], [], None, []
        for i, f in enumerate(frames):
            if progress is not None:
                progress.update(i, n, 'GISAXS track: frame %d of %d' % (i + 1, n))
                progress.check()                           # (gisaxs_frame gets none: its 'frame 1 of 1' would overwrite)
            fr = self.gisaxs_frame([f.scan], {f.scan: [f.index]}, held_background=held, listing=listing, **frame_kw)
            if last is not None and last.geometry == fr.geometry:
                m = gisaxsmod.remap(last, fr.data, fr.error)
            else:
                m = gisaxsmod.qmap(fr.data, fr.error, fr.geometry)
            last = m
            m.labels, m.scans, m.settings = list(fr.labels), list(fr.scans), dict(fr.settings)
            rows.append(gisaxsmod.band_moments(m, direction, band, None if shared_pix is None else shared_pix.ravel()))
            labels += fr.labels
            made.append(fr.provenance)
        if progress is not None:
            progress.update(n, n, 'GISAXS track: done')
        y = np.array([r.y for r in rows])
        var = np.array([r.var_y for r in rows])
        shared = np.sqrt(np.array([r.shared_y for r in rows]))
        position = np.array([r.position for r in rows])
        position_sigma = np.sqrt(np.array([r.var_position for r in rows]))
        sigma = np.sqrt(var)
        sigma_frame = np.sqrt(np.maximum(var - shared ** 2, 0.0))
        t, used, notes = self._track_times(frames, time)
        if kw['background'] and kw['ignore_negative']:
            notes.append('ignore negative: the background\'s shared part is that of B before the clamp (approximate)')
        empty = [lab for lab, r in zip(labels, rows) if r.no_pixel]
        if empty:
            notes.append('no pixel lies under the band in %s: no sum and no position (the band holds only the fill '
                         'outside the frame\'s data)' % ', '.join(empty))
        lost = [lab for lab, x, r in zip(labels, position, rows) if not np.isfinite(x) and not r.no_pixel]
        if lost:
            notes.append('no position for %s: the band\'s sum is not above 0 there, so its centroid is not defined'
                         % ', '.join(lost))
        bad = int(sum(1 for v, r in zip(y, rows) if not np.isfinite(v) and not r.no_pixel))
        if bad:
            notes.append('%d frame(s) without a finite sum' % bad)
        recipe = gisaxsmod.track_script(self.specfile, scans, direction, band, time,
                                        **{k: kw[k] for k, _d in gisaxsmod.MAP_DEFAULTS})
        settings = dict(raw_counts=bool(kw['raw_counts']), distance=kw['distance'],
                        db_pos=None if kw['db_pos'] is None else [float(kw['db_pos'][0]), float(kw['db_pos'][1])],
                        pinhole=bool(kw['pinhole']))
        return gisaxsmod.Track(scans=sorted(int(s) for s in scans), t=t, y=y, sigma=sigma, sigma_frame=sigma_frame,
                               shared=shared, position=position, position_sigma=position_sigma, labels=labels,
                               frames=[(int(f.scan), int(f.index)) for f in frames], band=band, direction=direction,
                               time=used, background=bg_frames, background_factor=fac,
                               compare=trends.compare(t, y, sigma_frame), settings=settings, recipe=recipe,
                               notes=notes,      # #961 row 8: the frames read, each as its map took it, and the
                               provenance=prereduce.Provenance.combined(made, 'Experiment.gisaxs_track'))  # background

    def diffuse_track(self, scans, band=None, background=None, direction='Pix V', time='clock', errors=None,
                      absfac=None, monitor_gain=True, per_photon=False, background_factor=1.0, ignore_negative=False,
                      db_pos=None, points=None, divide_by=None, pre=None):
        """The diffuse band's intensity frame by frame against time (#399 part 4, the experiment layout's GIXOS
        Dynamics; ruling 4 of its plan): per frame, ``cut`` of that frame alone in ``direction`` over ``band`` with the
        ``background`` subtracted (each normalised frame − ``background_factor`` × B, ``ignore_negative``, as the
        window's Line/Area Cuts with a background), its points summed; the times from ``point_times``; and
        lss_core.trends.compare of the frames with its own defaults. Returns a lss_core.gioxs.Track, with the cut's
        ``provenance``: its frames' and its background's (#961 row 8).

        ``band``: (low, high) pixels, the columns of a vertical cut ('Pix V', the default) or the rows of a horizontal
        one ('Pix H'); None (vertical only): the GIOXS dialog's band, the direct beam's column ± 4 (gioxs.default_band,
        from DBPos or ``db_pos``). The cut takes its pixels as the window's Line/Area Cuts do: from int(low) to
        int(high), both included (#605). ``background``: {scan: [points]} or [scans] (all their frames); None or empty: nothing
        subtracted. ``errors``, ``absfac``, ``monitor_gain``, ``per_photon``, ``points``: as ``cut``.

        ``time``: 'clock' (the default), the wall time at the middle of each frame's exposure, from each scan's point
        times (lss_core.dynamics.gid_times: ``point_times`` plus half the count, or the scan's #D plus the counts
        before it where it has none), in seconds since the first frame began; or 'exposure', the counting time
        accumulated over the frames in order, at the middle of each (as ``burn``'s). Where the clock cannot be read,
        the counting time is used, and the track's ``time`` and ``notes`` say so.

        **The error of a frame's sum is exact.** A cut's points are sums over disjoint pixels, so their counting parts
        are independent and add in quadrature (the background's too: B's pixels are independent). In the budget error
        model a frame's monitor part moves every point of that frame together, and B's monitor parts every point of
        every frame: summed in quadrature as if independent, they would come out too small. So the monitor amplitudes
        of each frame key (CutResult.monitor) are summed linearly over the points, then the keys in quadrature
        (gioxs.cut_total), which is the variance of the background-subtracted frame summed over the cut's pixels
        directly. ``sigma`` is that error, the whole error of each point. Its part from the background (``shared``:
        fac × B summed, its counting and its monitor parts, CutResult.background) is the same in every frame, since
        one B is subtracted from all: it moves every point together, so it can neither make a trend nor hide one.
        ``sigma_frame`` is the rest, independent from frame to frame, and it is what ``compare`` is given; without a
        background the two are equal. With ``ignore_negative`` the clamp is not linear: the shared part is then that
        of B before it, an approximation the notes say."""
        from . import gioxs as gioxsmod
        from . import trends
        if direction not in gioxsmod.TRACK_DIRECTIONS:
            raise ValueError('direction: one of %s, not %r' % (', '.join(gioxsmod.TRACK_DIRECTIONS), direction))
        if time not in gioxsmod.TRACK_TIMES:
            raise ValueError('time: one of %s, not %r' % (', '.join(gioxsmod.TRACK_TIMES), time))
        frames = [f for f in self.frames(scans)
                  if points is None or f.scan not in points or f.index in points[f.scan]]
        if not frames:
            raise ValueError('no frames with images in scans %s' % list(scans))
        if band is None:
            if direction != 'Pix V':
                raise ValueError('a horizontal track needs its rows: band=(low, high)')
            from .images import read_pilatus
            ncols = np.shape(read_pilatus(frames[0].path))[1]
            band = gioxsmod.default_band(self._gioxs_geometry(frames[0], ncols, db_pos).cen)
        band = (float(band[0]), float(band[1]))
        if not band[1] >= band[0]:
            raise ValueError('the band is (low, high), high not below low, not %r' % (band,))
        bg = None
        if background:
            bg = ({int(s): sorted(int(p) for p in pts) for s, pts in background.items()} if isinstance(background, dict)
                  else self.every_frame(background))
        fac = float(background_factor)
        npre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by)
        c = self.cut(list(scans), direction, band, axes='Pixels', summed=False, points=points, errors=errors,
                     db_pos=db_pos, background=bg, background_factor=fac, ignore_negative=bool(ignore_negative),
                     pre=npre)
        y, var = np.empty(len(c.cuts)), np.empty(len(c.cuts))
        for k, (cut_k, mon_k) in enumerate(zip(c.cuts, c.monitor)):
            y[k], var[k] = gioxsmod.cut_total(cut_k, mon_k)
        shared = 0.0
        notes = []
        if c.background is not None:
            shared = float(np.sqrt(max(gioxsmod.cut_total(*c.background)[1], 0.0)))
            if ignore_negative:
                notes.append('ignore negative: the background\'s shared part is that of B before the clamp '
                             '(approximate)')
        sigma = np.sqrt(var)
        sigma_frame = np.sqrt(np.maximum(var - shared ** 2, 0.0))
        t, used, tnotes = self._track_times(frames, time)
        notes = tnotes + notes
        bad = int(np.sum(~np.isfinite(y)))
        if bad:
            notes.append('%d frame(s) without a finite sum (a pixel without a value in the band)' % bad)
        recipe = gioxsmod.track_script(scans, band, bg, direction, time, errors, fac, bool(ignore_negative), absfac,
                                       monitor_gain, per_photon, db_pos, divide_by, pre)
        return gioxsmod.Track(scans=sorted(int(s) for s in scans), t=t, y=y, sigma=sigma, sigma_frame=sigma_frame,
                              shared=shared, labels=list(c.labels), frames=[(int(f.scan), int(f.index)) for f in frames],
                              band=band, direction=direction, time=used, background=bg, background_factor=fac,
                              compare=trends.compare(t, y, sigma_frame), recipe=recipe, notes=notes,
                              provenance=prereduce.Provenance.combined(        # #961 row 8: the cut's frames and
                                  [c.provenance], 'Experiment.diffuse_track'))   # its background

    def _track_times(self, frames, time):
        """(t, the axis used, notes) of ``frames`` (in their order) for ``diffuse_track``: 'clock', seconds since the
        first frame began at the middle of each exposure (lss_core.dynamics.gid_times, scan by scan, on one clock);
        'exposure', the counting time (Seconds) accumulated over the frames in order, at the middle of each, or the
        frame number where there is no Seconds column; the clock falls back to the counting time where it cannot be
        read."""
        from . import dynamics as dynmod
        by = {}
        for f in frames:
            by.setdefault(int(f.scan), []).append(int(f.index))
        notes = []
        if time == 'clock':
            try:
                starts, mids = [], []
                for scan, idx in by.items():
                    st, mid, note = dynmod.gid_times(self, scan, idx)
                    starts.append(np.asarray(st, float))
                    mids.append(np.asarray(mid, float))
                    notes.append(note)
                st = np.concatenate(starts)
                return np.concatenate(mids) - float(np.min(st)), 'clock', notes
            except (ValueError, KeyError) as e:
                notes = ['clock asked, but %s: counting time accumulated' % e]
        sec = []
        for f in frames:
            col = self.scans[f.scan].columns.get('Seconds')
            sec.append(float(col[f.index]) if col is not None else np.nan)
        s = np.asarray(sec, float)
        if not np.all(np.isfinite(s)):
            return np.arange(len(frames), dtype=float), 'exposure', notes + ['no Seconds column: frame number used as '
                                                                            'time']
        notes.append('exposure: counting time accumulated, at the middle of each frame')
        return np.concatenate([[0.0], np.cumsum(s)[:-1]]) + s / 2, 'exposure', notes

    def gid_frames(self, scans, points=None, db_pos=None, bad_pixel_iterations=0, bad_pixel_factor=1,
                   errors=None, workers=None, divide_by=None, pre=None):
        """lss_core.gid.GIDFrame for the frames of ``scans`` (in the window's
        list order), with the values the window takes from the SPEC file;
        and the detector object the legacy patch sums with. ``workers``: threads that read the frames
        beforehand (see ``reflectivity``). ``divide_by`` (#921): what each frame's ``monitor`` holds (``frames``).
        ``pre`` (#933): a PreReduction in place of ``divide_by`` and the bad-pixel pass, with its flat field."""
        pre = prereduce.of(pre, divide_by=divide_by, bad_pixel_iterations=bad_pixel_iterations,
                           bad_pixel_factor=bad_pixel_factor)
        divide_by, bad_pixel_iterations, bad_pixel_factor = (pre.divide_by, pre.bad_pixel_iterations,
                                                             pre.bad_pixel_factor)
        from . import gid as gidmod
        det = _pilatus(pre, divisor.error_model(as_model(errors), divide_by))
        out = []
        frames = [f for f in self.frames(sorted(scans), **_dkw(divide_by))
                  if points is None or f.scan not in points or f.index in points[f.scan]]
        self._prefetch(frames, workers)
        rates = {}                         # #936: each scan's Monc rate, for per photon's dark (gid.frame_scale)
        for f in frames:
            det.openFile(f.path, bad_pix=bad_pixel_iterations, bad_fac=bad_pixel_factor)
            p = self.scans[f.scan].parameters
            if f.scan not in rates:
                rates[f.scan] = scan_rate(self.scans[f.scan].columns)
            moncs = self.scans[f.scan].columns.get('Monc', self.scans[f.scan].columns.get('monc'))
            wl, alpha, incidence, dth, centre = self._frame_angles(f, det.NCOLS, db_pos)
            out.append(gidmod.GIDFrame(np.array(det.imageData), np.array(det.errorData), f.monitor, f.absorber,
                                       f.scan, f.qz, alpha, incidence,
                                       dth, wl, centre, p['S2D_Dist'], pinhole_distance(p), p['Sample_H'],
                                       (p['S1L'] + p['S1R'], p['S1T'] + p['S1B'], p['S4L'] + p['S4R'], p['S5L'] + p['S5R']),
                                       p, rate=rates[f.scan],
                                       monc=float(moncs[f.index]) if moncs is not None else None,   # #937
                                       point=int(f.index)))                                          # #938
        if not out:
            raise ValueError('no frames with images in scans %s' % list(scans))
        return out, det

    def gid_views(self, scans, params=None, divide_by=None, pre=None):
        """The frames of ``scans`` as the experiment layout's Raw data shows them (lss_core.gid.FrameView, in the
        window's list order): each frame's place, Det_Th, Qz, monitor and absorber, its pinhole geometry (``params``:
        GIDParams or a dict of settings, as Experiment.gid; by default the header's S4–detector distance), its usable
        columns (lss_core.pinhole.frame_columns) and their 2θ range (pinhole.frame_range), and the 2θ and β the frame
        covers (pinhole.pixel_angles, exact, at the pixels' corners). It reads every frame's image (gid_frames does:
        the geometry needs each frame's header and image), so a page calls it in a worker (expgui.gid.views_job),
        never in the GUI thread; no image is kept (gid_view_image reads one again)."""
        from . import gid as gidmod
        from . import pinhole
        pre = prereduce.of(pre, divide_by=divide_by)                       # #933
        frames, _det = self.gid_frames(scans, pre=pre)                     # #921: each view over the divisor
        listed = list(self.frames(sorted(scans), **_dkw(pre.divide_by)))
        if params is None or isinstance(params, dict):
            gp = gidmod.GIDParams.for_detector(np.shape(frames[0].data), **(params or {}))
        else:
            gp = params
        out = []
        for lf, f in zip(listed, frames):
            pf = gidmod.pinhole_frames([f], gp)[0][0]
            nrows, ncols = np.shape(f.data)
            cols = np.asarray(pinhole.frame_columns(pf, ncols))
            tth, beta = pinhole.pixel_angles(pf.geom, np.arange(-0.5, nrows), np.arange(-0.5, ncols))
            usable = pinhole.frame_range(pf, ncols) if len(cols) else None
            out.append(gidmod.FrameView(
                int(f.scan), int(lf.index), lf.path, float(np.degrees(f.dth)), float(f.qz), float(f.monitor),
                float(f.absorber), (int(nrows), int(ncols)), pf.geom, float(pf.geom.d_pinhole),
                (int(cols.min()), int(cols.max())) if len(cols) else None,
                (float(usable[0]), float(usable[1])) if usable is not None else None,
                (float(np.degrees(np.nanmin(tth))), float(np.degrees(np.nanmax(tth)))),
                (float(np.degrees(np.nanmin(beta))), float(np.degrees(np.nanmax(beta))))))
        return out

    def gid_view_image(self, view, absorbers_out=False, pre=None):
        """(the frame's counts as normalised, 2θ edges, β edges) of the frame ``view`` (gid_views): its Pilatus image
        as TwoDDetector reads it, divided by the frame's monitor (the divisor gid_views listed it with), and the 2θ and
        β (degrees) of its pixels' corners ((rows + 1) × (columns + 1), lss_core.pinhole.pixel_angles, exact), for a
        map fixed in 2θ. ``pre`` (#933): a PreReduction in place of ``absorbers_out``, with its flat field, bad-pixel
        pass and calibrated foils, and (#961) the divisor's gain or per incident photon, as every reduction's frame
        takes it (``_scan_gain``: Monc's S_ref/S or M/N, its dark rate as ``pre`` says; Monp's gain where its header
        records it); ``view`` is then to be listed with ``pre``'s divisor (``gid_views(..., pre=pre)``). Without
        ``pre``, counts per monitor count, no gain, as before."""
        from . import pinhole
        given = pre is not None
        pre = prereduce.of(pre, absorbers_out=absorbers_out)
        absorbers_out = pre.absorbers
        gain = self._scan_gain(int(view.scan), pre) if given else 1.0      # #961: the divisor's gain or per photon
        det = _pilatus(pre)
        det.openFile(view.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
        img = np.array(det.imageData, float)
        with np.errstate(all='ignore'):
            img = img / view.monitor
            if gain != 1.0:
                img = img * gain
        if absorbers_out and int(getattr(view, 'absorber', 0) or 0) > 0:    # #921: the absorbers out
            from .absorbers import attenuation
            try:
                img = img * float(attenuation(pre.absfac if pre.absfac is not None
                                              else self.absorber_model(int(view.scan), pre.calibrated_foils),
                                              int(view.absorber)))
            except ValueError:                     # not known at the scan's energy: the frame as collected
                pass
        nrows, ncols = img.shape
        tth, beta = pinhole.pixel_angles(view.geom, np.arange(-0.5, nrows), np.arange(-0.5, ncols))
        return img, np.degrees(tth), np.degrees(beta)

    def gid_background(self, background, errors=None, absfac=None, monitor_gain=True, per_photon=False,
                       bad_pixel_iterations=0, bad_pixel_factor=1, progress=None, divide_by=None, pre=None):
        """(B, σ_B): the window's background image from the frames ``background`` ({scan: [points]}), as its
        Background list makes it (#469): each frame divided by its monitor, times its absorber factor (``absfac``,
        default the first background scan's own, ``absorber_model``) and its Monc gain (``monitor_gain``,
        ``per_photon``), and averaged (TwoDDetector.sumFiles; σ_B in the error model ``errors``). ``progress``: an
        lss_core.progress.Progress checked before each frame is read (Cancelled once cancelled). ``divide_by``
        (#921): what each frame is divided by, as for ``gid``. ``pre`` (#933, lss_core.prereduce): the whole
        normalisation in one object, in place of ``absfac`` ... ``divide_by`` and the bad-pixel pass."""
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by,
                           bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor)
        B, eB, _terms = self._background_image(background, errors, pre, progress)
        return B, eB

    def _background_image(self, background, errors, pre, progress=None):
        """(B, σ_B, monitor terms of B) as ``gid_background`` makes them; the terms (budget model; the window's
        ``bgMonitorTerms``) are what ``cut`` needs to carry B's monitor part. ``progress``: checked before each
        frame is read. ``pre`` (#933, a PreReduction): what each frame is divided by (``frames``), with its gain, its
        absorber factor (the first background scan's own by default), the bad-pixel pass and the flat field."""
        det = _pilatus(pre, divisor.error_model(as_model(errors), pre.divide_by))
        frames = self._background_frames(background, pre)
        af = self._frame_absfac(frames[0].scan, pre)
        data, errs, absn, mons, gains = {}, {}, [], [], []
        for k, f in enumerate(frames):
            if progress is not None:
                progress.check()
            det.openFile(f.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
            data[k], errs[k] = np.array(det.imageData), np.array(det.errorData)
            absn.append(f.absorber)
            mons.append(f.monitor)
            gains.append(self._scan_gain(f.scan, pre))
        det.sumFiles(data, errs, absfac=af, absnum=absn, mon=mons, gain=gains, tag='bg')
        return np.array(det.imageData), np.array(det.errorData), det.monitorTerms

    def _background_frames(self, background, pre, listing=None):
        """The Frames of ``background`` ({scan: [points]}) that have an image, listed with ``pre``'s divisor: the ones
        ``_background_image`` averages, and a result's record names (#961 row 4, ``prereduce.background_part``).
        ValueError where there are none. ``listing``: as ``frames``."""
        want = {int(s): [int(p) for p in pts] for s, pts in background.items()}
        frames = [f for f in self.frames(sorted(want), listing, **_dkw(pre.divide_by)) if f.index in want[f.scan]]
        if not frames:
            raise ValueError('no background frames with images in %s' % (background,))
        return frames

    def _scan_gain(self, scan, pre):
        """The gain factor of ``scan``'s frames for what ``pre`` (#933, a PreReduction) divides by, as ``cut`` takes
        it: Monc's (``monitor_factor``: S_ref/S, or per incident photon), else ``divisor.gain`` (#921: Monp's from its
        header line, 1 for the counting time and nothing)."""
        cols = self.scans[scan].columns
        if not divisor.is_default(pre.divide_by):
            return divisor.gain(self.scans[scan].parameters, pre.divide_by, pre.monitor_gain, pre.per_photon)[0]
        return monitor_factor(self.scans[scan].parameters, pre.monitor_gain, pre.per_photon,
                              scan_rate(cols) if pre.per_photon and pre.photons_dark else None)[0]

    def gid(self, scans, params=None, axes='Q', relax=False, points=None, db_pos=None, errors=None,
            bad_pixel_iterations=0, bad_pixel_factor=1, background=None, background_factor=1.0, absfac=None,
            monitor_gain=True, per_photon=False, progress=None, monitor_doubt=None, divide_by=None, pre=None):
        """GID map of the frames of ``scans``, as the window's "GID Patch"
        (``relax``: "GID Patch Relax") with the GID worksheet's settings
        ``params`` (lss_core.gid.GIDParams; default: pinhole geometry, as
        the window, and the frames' last row, ``GIDParams.for_detector``; a dict: those defaults with its settings,
        as a recipe without ``params`` remakes, #483). ``axes``: 'Q' or 'Angles', what ``save`` writes;
        ``points``, ``db_pos`` (typed direct beam, column and row), the
        bad-pixel settings and ``errors`` (legacy patch only) as the window.
        ``background`` (#469): the window's background frames, {scan: [points]}, taken out of every frame at
        ``background_factor`` as #466 does: B (``gid_background``) times k = factor × M / (a · gain) subtracted
        from the frame's counts, k²σ_B² added to their variance. ``absfac``, ``monitor_gain``, ``per_photon``
        and ``errors`` (σ_B's model) then say how the frames are normalised, as the window did; without a
        background they change nothing. Raises lss_core.gid.GIDError where the window shows a message and
        stops. ``progress``: an lss_core.progress.Progress checked before the patch, as each Qz level is mapped,
        after the join and before returning; once cancelled the call raises Cancelled (#399 part 3, the page's
        Stop); without it nothing changes. The per-level check is the pinhole patch's; the legacy patch is checked
        only before and after. ``monitor_doubt`` (#601; None: not applied): the monitor rule's settings
        (``monitordoubt.Settings`` or the preference's dict, ``{}`` the defaults): each scan's Monc against Monp (no
        detector witness yet); the frames of the points it leaves out are not used, and ``res.doubt`` and
        ``res.doubt_notes`` say which and why. ``divide_by`` (#921, lss_core.divisor; None: Monc): what each frame is
        divided by, Monc, Monp, the counting time or nothing; per incident photon (``params`` normalise 'photons')
        needs Monc. ``params``' ``gain`` (GIDParams.gain) multiplies each frame by the gain of what it is divided by
        (S_ref/S: Monc's, Monp's where its header records it, 1 for the counting time and nothing). ``pre`` (#933,
        lss_core.prereduce): the whole normalisation in one object, for the map (``params``' ``normalise``, ``gain``
        and ``absfac``, which it sets: a dict that names any of them is refused) and the background (in place of
        ``absfac`` ... ``divide_by`` and the bad-pixel pass), with its flat field."""
        import dataclasses
        from . import gid as gidmod
        if progress is not None:
            progress.check()
        given = pre
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by,
                           bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor)
        if given is not None:                               # #933: the map's normalisation is pre's
            params = _gid_params_of(params, pre)
        divide_by = pre.divide_by
        wanted = params.normalise if isinstance(params, gidmod.GIDParams) else dict(params or {}).get('normalise')
        if wanted == 'photons' and not divisor.is_default(divide_by):      # #921: said before any frame is read
            raise ValueError('per incident photon needs Monc, not %s' % divisor.LABELS[divisor.check(divide_by)])
        doubt = None
        if monitor_doubt is not None:
            doubt = self.monitor_doubt(scans, monitor_doubt, witness=None)
            points = self._doubt_points(scans, points, doubt)
        frames, det = self.gid_frames(scans, points, db_pos, errors=errors, pre=pre)
        if background:
            B, eB = self.gid_background(background, errors, pre=pre)
            VB = eB ** 2
            frames = [dataclasses.replace(f, background=B, background_var=VB, background_scale=float(
                background_factor) * norm.counts_per_unit(*_ff_unit(prereduce.frame_factors(self, f, pre))))
                for f in frames]
        if params is None or isinstance(params, dict):     # the frames' last row; a dict: settings on top (#483)
            gp = gidmod.GIDParams.for_detector(np.shape(frames[0].data), **(params or {}))
        else:
            gp = params
        if gp.gain and gp.normalise != 'photons':           # #921: each frame x its divisor's gain ('photons' has it)
            gained = dataclasses.replace(pre, by=pre.by if pre.by != 'photons' else 'Monc', gain=True, gain_monp=True)
            frames = [dataclasses.replace(f, gain=float(self._scan_gain(f.scan, gained))) for f in frames]
        log, warnings = [], []
        info = None
        note = gidmod.absorber_note(frames, gp.normalise)
        if note:
            warnings.append(note)
        if gp.pinhole:
            tell = None
            if progress is not None:
                def tell(stage, k, n):
                    progress.update(k, n, 'GID map: %s' % ('Qz level %d of %d' % (k + 1, n) if stage == 'level'
                                                           else 'levels joined'))
            patch, levels, level_info, jinfo = gidmod.pinhole_patch(frames, gp, log=log, progress=tell)
            info = dict(levels=level_info, join=jinfo)
        else:
            patch, levels = gidmod.legacy_patch(frames, gp, det, log=log, warn=warnings.append)
        if progress is not None:
            progress.check()
        X, Y, D, E = gidmod.map_arrays(patch)
        res = GIDResult(X, Y, D, E, log, levels, gp, frames[0].true_alpha, frames[0].wavelength, bool(relax), info,
                        frame_shape=tuple(int(n) for n in np.shape(frames[0].data)))
        res.axes = axes
        res.warnings = warnings
        res.doubt = doubt
        res.doubt_notes = doubt.notes() if doubt is not None else None
        res.provenance = gidmod.provenance(frames, gp, pre if given is not None else gidmod.pre_of(gp, pre),  # #938
                                           (info or {}).get('join', {}).get('distance'))   # #969 item 24: D_p
        if background:                                      # #961 row 4: the background's frames, as B was made
            res.provenance = prereduce.with_background(res.provenance, prereduce.background_part(
                self, self._background_frames(background, pre), pre, background_factor,
                divisor.error_model(as_model(errors), pre.divide_by)))
        return res

    def monitor_doubt(self, scans, monitor_doubt=None, witness='auto'):
        """The monitor rule (#601, ``lss_core.monitordoubt``) on ``scans``, reporting only: each scan of three points
        or more judged on its own (an alignment scan of a beam-path motor is not), scans of one or two points
        (single spectra) as one series. ``monitor_doubt``: the settings (a ``monitordoubt.Settings``, the
        preference's dict, or None: the defaults). ``witness``: 'auto' (the elastic in a fluorescence scan's MCA
        spectra, the beam energy +- 0.15 keV, normalised as its spectra: over Monc, x real/live time and the
        absorber factor), None (Monc/Monp alone) or {scan: one value per point}. Returns a ``monitordoubt.Report``,
        whose ``left_out``, ``keep`` and ``notes`` give the points and the words at a level."""
        from . import monitordoubt as md
        s = md.as_settings(monitor_doubt)
        doubts, singles, single_w = {}, [], []
        for n in sorted(int(k) for k in scans):
            sc = self.scans[n]
            npts = len(sc.columns.get('Monc', ()))
            w = witness.get(n) if isinstance(witness, dict) else (self._elastic_witness(n) if witness == 'auto'
                                                                  else None)
            if npts >= 3:
                d = md.scan_doubt(sc, witness=w, settings=s)
                if d is not None:
                    doubts[n] = d
            elif npts:
                singles.append(sc)
                single_w += list(w) if w is not None and len(w) == npts else [np.nan] * npts
        if singles:
            d = md.series_doubt(singles, witness=None if np.all(np.isnan(single_w)) else single_w, settings=s)
            if d is not None:
                doubts['series'] = d
        return md.Report(doubts, s, witness='the elastic' if witness == 'auto' else 'the witness')

    def _doubt_points(self, scans, points, doubt):
        """``points`` ({scan: [point indices]}, None: every point) less those ``doubt`` (a ``monitordoubt.Report``)
        leaves out."""
        gone = set(doubt.left_out())
        out = {}
        for n in scans:
            n = int(n)
            have = points[n] if points and n in points else range(len(self.scans[n].columns.get('Monc', ())))
            out[n] = [int(k) for k in have if (n, int(k)) not in gone]
        if points:
            out.update({k: v for k, v in points.items() if int(k) not in out})
        return out

    def _elastic_witness(self, scan, spectra=None):
        """The elastic of each of ``scan``'s MCA spectra (the beam energy +- 0.15 keV, the spectrum's #Energy, else
        the scan's wavelength), on the normalised spectra (``fluorescence``'s, or ``spectra`` given), one value per
        SPEC point; None for a scan without MCA spectra, or whose spectra do not match its points."""
        from . import absorbers as absmod
        from .exafs import WITNESS_HALF_KEV
        if spectra is None:
            if not os.path.isfile(os.path.join(self.mca_folder, '%s_%d_mca' % (os.path.basename(self.specfile),
                                                                               scan))):
                return None
            try:
                flu = self.fluorescence([scan])
            except (OSError, KeyError, ValueError, IndexError):
                return None
            spectra, pars = flu.spectra, [None] * len(flu.spectra)
            try:
                pars = [p for _s, _n, _d, p in self.spectra([scan])]
            except (OSError, KeyError, ValueError, IndexError):
                pass
        else:
            spectra, pars = spectra
        n = len(self.scans[scan].columns.get('Monc', ()))
        if len(spectra) != n:
            return None
        wl = self.scans[scan].parameters.get('Wavelength')
        e_scan = absmod.energy_kev(wl) if isinstance(wl, (int, float)) and wl > 0 else None
        out = []
        for sp, par in zip(spectra, pars):
            e = par.get('Energy') if isinstance(par, dict) else None
            e = float(e) if isinstance(e, (int, float)) and e > 0 else e_scan
            sp = np.asarray(sp, float)
            if e is None or e - WITNESS_HALF_KEV < sp[0, 0] or e + WITNESS_HALF_KEV > sp[-1, 0]:
                out.append(np.nan)
            else:
                out.append(float(fluo.window_sum(sp, e - WITNESS_HALF_KEV, e + WITNESS_HALF_KEV)[0]))
        return np.array(out, float)

    def curve(self, scan, x, y, monitor=None, monitor_gain=True, per_photon=False, fit=False, absorbers_out=False,
              pre=None):
        """Column ``y`` of ``scan`` against column ``x``, as the window's SpecPlot plots and saves it (#145):
        divided by column ``monitor`` (times the Monc gain factor or per incident photon, as the window's
        options; Monp's gain where its header records it) when one is given, but never by itself (#921: y Monc with
        monitor Monc is Monc as recorded), and a counting time (the Seconds column) with no error of its own;
        ``absorbers_out`` (#921): a detector's column (not a monitor, a time or a clock, which no absorber attenuates)
        over the absorbers' transmission, 1/T(n) at each point's setting (the scan's Absorber column where it has
        one, else its #A), so an absorber scan reads as relative efficiencies;
        ``fit``: the scan-shape fit of the SpecPlot (a peak, an edge or a box;
        a sample-height scan against its own motor with the height-scan options). Remade live when the scan
        gains points. ``pre`` (#933, lss_core.prereduce): the whole normalisation in one object
        (``PreReduction.curve_kw``: the monitor column, its gain, per photon, the absorbers), in place of
        ``monitor_gain``, ``per_photon`` and ``absorbers_out``; ``monitor``, if given, must be its column."""
        from .fitcore import peaks
        cal, given_af, dark = True, None, True
        if pre is not None:
            prereduce.of(pre, monitor_gain=monitor_gain, per_photon=per_photon, absorbers_out=absorbers_out)
            given_af = pre.absfac                  # #934: a factor the object gives, as every other reduction takes it
            ckw = pre.curve_kw()
            if monitor is not None and monitor != ckw['monitor']:
                raise ValueError('monitor %r: pre= divides by %r; give one or the other' % (monitor, ckw['monitor']))
            monitor, monitor_gain = ckw['monitor'], ckw['monitor_gain']
            per_photon, absorbers_out, cal = ckw['per_photon'], ckw['absorbers_out'], pre.calibrated_foils
            dark = pre.photons_dark                # #936: per photon's dark rate as the object says
        s = self.scans[int(scan)]
        if x not in s.columns or y not in s.columns or (monitor and monitor not in s.columns):
            missing = [c for c in (x, y, monitor) if c and c not in s.columns]
            raise ValueError('scan %d has no column %s' % (int(scan), ', '.join(missing)))
        xv, yv = np.asarray(s.columns[x], float), np.asarray(s.columns[y], float)
        err = np.sqrt(np.abs(yv))
        cols = [x, y, 'd' + y]
        made = pre if pre is not None else _curve_pre(monitor, monitor_gain, per_photon, absorbers_out)   # #938
        if monitor and monitor == y:          # #921: a column is never divided by itself (Monc as the detector)
            monitor = None
        m, g, a = None, 1.0, None             # #938: the divisor, its gain and the absorbers' factors, as applied
        photon = bool(per_photon) and bool(monitor) and str(monitor).lower() == 'monc'
        if monitor:
            m = np.asarray(s.columns[monitor], float)
            if (monitor_gain or per_photon) and str(monitor).lower() == 'monc':
                g, _ = monitor_factor(s.parameters, monitor_gain=monitor_gain or per_photon, per_photon=per_photon,
                                      rate_hz=scan_rate(s.columns) if per_photon and dark else None)
            elif monitor_gain and monitor == 'Monp':            # #921: Monp's gain, where its header records it
                g = divisor.gain(s.parameters, 'Monp', True)[0]
            if monitor == divisor.TIME_COLUMN:                  # #921: a counting time carries no error of its own
                err = np.sqrt(np.abs(yv)) / m * g
            else:
                err = np.sqrt(yv / m ** 2 + yv ** 2 / m ** 3) * g
            yv = yv / m * g
            cols = [x, '%s/%s' % (y, monitor), 'd(%s/%s)' % (y, monitor)]
        setting = s.columns.get('Absorber')      # each point's setting: the scan's Absorber column, else its #A
        n_abs = (np.asarray(setting, float) if setting is not None else
                 np.full(len(yv), float(absorber_setting(s.parameters) or 0)))
        if absorbers_out and not _monitor_like(y) and y != x:     # #921: a detector's reading, the absorbers out
            from .absorbers import attenuation
            if np.any(n_abs > 0):
                try:
                    model = given_af if given_af is not None else self.absorber_model(int(scan), cal)
                except ValueError:                 # not known at the scan's energy: kept in, said in the column
                    cols = [cols[0], cols[1] + ' (absorbers in: factor not known)', cols[2]]
                else:
                    a = np.array([float(attenuation(model, int(round(k)))) if k > 0 else 1.0 for k in n_abs])
                    yv, err = yv * a, err * a
                    cols = [cols[0], cols[1] + ' x 1/T(n)', cols[2] + ' x 1/T(n)']
        res = CurveResult(int(scan), xv, yv, err, cols, '%s vs %s%s' % (y, x, ' / ' + monitor if monitor else ''),
                          provenance=prereduce.Provenance(made, 'columns', tuple(prereduce.Factors.of(   # #938
                              scan, k, None if m is None else m[k], g, n_abs[k], 1.0 if a is None else a[k],
                              photons=photon) for k in range(len(yv))), 'Experiment.curve', monitor or 'nothing'))
        if fit:
            first = next(iter(s.columns), None)
            kw = peaks.height_scan_options() if peaks.is_height_scan(s.command) and x == first else {}
            res.fit = peaks.fit_scan(xv, yv, err if np.all(err > 0) else None, **kw)
            res.fit_label = '%s vs %s' % (y, x)
        return res

    def burn(self, scan, points=None, time='clock', qxy_range=None, rows='mean', fit=None,
             models=None, threshold=0.05, confidence=0.95, slit=(21, 11), bg_offset=0.5, direction='H',
             errors=None, db_pos=None, bad_pixel_iterations=0, bad_pixel_factor=1, overdispersion=True,
             estimator=burnmod.DEFAULT_ESTIMATOR, trend_errors=None, limit=('intensity', 'fwhm'), axis='time',
             dose_unit='photons', beam_mm=None, shutter='closed', companion=True, choose=None, progress=None,
             monitor_doubt=None, divide_by=None, absfac=None, absorbers_out=False, monitor_gain=None,
             per_photon=None, pre=None):
        """Burn test of one Pilatus scan (lss_core.burn): per frame the
        reflected intensity (Det_Th 0; ``slit``, ``bg_offset``,
        ``direction`` as Ref Patch) or the strongest GID peak's intensity,
        position and FWHM (``qxy_range`` to choose another peak; ``rows``
        (low, high) pixel rows summed, both included: 'mean' (default since
        2026-11-24, Q-BURN-6) the rows where the mean frame's signal is,
        lss_core.burn.signal_rows, all rows when no peak stands out; None
        all rows (before); ``fit``: a
        peaks.FitOptions, for ``estimator`` 'fit'; ``estimator``: 'separated' (the default since 2026-11-28,
        the owner: the shoulder separated from the peak, falling back to 'stretched' where none is kept; 'split'
        until 2026-11-27), 'stretched' ('template' until 2026-11-27), 'separated_held', 'moments' (the legacy
        arithmetic) or 'fit' (lss_core.burn.measure_gid); ``companion`` (GID, default True): the other reading
        of lss_core.burn.COMPANION is measured too and reported beside it (``result.companion``); ``choose``:
        {quantity: model} the user picked for its change time (the owner, 2026-11-28),
        all per monitor count; then each quantity over
        ``time`` ('clock', default, the wall time; or 'exposure') compared by AICc over ``models``
        (lss_core.trends.MODELS), with the time until a ``threshold``
        change at ``confidence``. ``points``: point numbers to use. ``monitor_doubt`` (#601;
        None: not applied): the monitor rule's settings (``{}`` the defaults): the points whose Monc moved against
        Monp, or whose beam changed mid-count, are left out (a flux change read as burn, P30); ``res.doubt`` says
        which.
        ``trend_errors``: 'scatter' (default for GID: the frames' errors
        only as relative weights, their scale from the scatter, since a
        relative change is what matters; owner, 2026-11-21) or 'given'
        (default for reflectivity: counting errors as they are). ``limit``:
        the quantities whose 5 % time sets ``safe_time`` (add 'centre' for
        the position: the user's judgment). ``axis``: what the trends are
        fitted against, 'time' (default) or 'dose' (F98: the dose received
        since the first frame began, at the middle of each frame,
        lss_core.dose; ``dose_unit`` 'photons' or 'monitor', ``beam_mm``
        (width, height) for photons/mm², ``shutter`` 'open' for fast mode);
        the limit is then a dose. The dose
        is worked out whenever it can be (``res.dose``), whatever the axis.
        ``progress`` (#302, the window draws the burn as it is measured): called
        as ``progress('start', res)`` once the frames' times are known,
        ``progress('profiles', res)`` (GID) once each frame's line cut is read,
        ``progress('values', res)`` (reflectivity) once the intensities are,
        then as lss_core.burn.measure_gid and analyse call it ('fit', 'trend')
        for the reading asked for (not its companion). It may raise to stop the
        burn test; without it the result is the same, bit for bit."""
        from . import burn as burnmod
        from . import trends
        sc = self.scans[scan]
        doubt = None
        if monitor_doubt is not None:      # #601: the frames whose Monc or beam misbehaved are not used (P30)
            doubt = self.monitor_doubt([scan], monitor_doubt, witness=None)
            points = self._doubt_points([scan], None if points is None else {scan: list(points)}, doubt)[scan]
        if pre is not None:                # #933: one object for both geometries' reductions, passed on as it is
            prereduce.of(pre, divide_by=divide_by, absfac=absfac, absorbers_out=absorbers_out,
                         monitor_gain=monitor_gain, per_photon=per_photon,
                         bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor)
            divide_by = pre.divide_by
        frames = [f for f in self.frames([scan], **_dkw(divide_by)) if points is None or f.index in points]
        if len(frames) < 3:
            raise ValueError('scan %d: a burn test needs at least 3 frames with images (%d)' % (scan, len(frames)))
        idx = [f.index for f in frames]
        cols = sc.columns
        dth = burnmod.scan_dth_deg(sc, idx[0])
        kind = 'gid' if burnmod.is_gid(dth) else 'reflectivity'
        try:
            pt = self.point_times(scan)
        except Exception:                     # times are a nicety: exposure time still works
            pt = None
        t, note = burnmod.frame_times(cols, pt, idx, time)
        used = 'clock' if note.startswith('clock:') else 'exposure'     # the axis actually used
        res = burnmod.BurnResult(scan, kind, t, used, idx, notes=[note], threshold=threshold,
                                 limit_quantities=tuple(limit),
                                 seconds=np.asarray(cols['Seconds'], float)[idx] if 'Seconds' in cols else None)
        if axis not in burnmod.AXES:
            raise ValueError('axis %r: one of %s' % (axis, ', '.join(burnmod.AXES)))
        try:
            d = self.dose(scan, idx, unit=dose_unit, beam_mm=beam_mm, shutter=shutter)
            from . import dose as dosemod
            sc_ = dosemod.engineering_scale(d.total())      # the axis in 1e12 photons etc.: lss_core.dose
            res.dose, res.dose_total, res.dose_scale = d.cumulative() / sc_, d.total() / sc_, sc_
            res.dose_unit, res.dose_notes = dosemod.scaled_unit(d.unit, sc_), list(d.notes)
        except (ValueError, KeyError) as e:   # dose.DoseError is a ValueError
            res.dose_notes = ['dose not known: %s' % e]
            if axis == 'dose':
                raise
        res.axis = axis
        if progress is not None:
            progress('start', res)
        if kind == 'reflectivity':
            nkw = (dict(pre=pre) if pre is not None else
                   dict(bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor,
                        **_dkw(divide_by), **({'absorbers_out': True} if absorbers_out else {})))
            r = self.reflectivity([scan], slit=slit, bg_offset=bg_offset, direction=direction,
                                  points={scan: idx}, errors=errors, rrf=False, **nkw)
            res.provenance = prereduce.Provenance.combined([r.provenance], 'Experiment.burn')      # #938: its frames'
            rows_ = r.per_scan[scan]
            res.values['intensity'] = (rows_[:, 1].astype(float), rows_[:, 2].astype(float))
            if progress is not None:
                progress('values', res)
        else:
            from . import cuts as cutmod
            from .images import read_pilatus
            last = np.shape(read_pilatus(frames[0].path))[0] - 1
            lo, hi = 0, last
            if isinstance(rows, str):
                if rows != 'mean':
                    raise ValueError("rows: 'mean', None or (low, high), not %r" % (rows,))
                found = burnmod.signal_rows(self.mean_frame(frames, pre=pre))
                if found is None:
                    res.notes.append('rows: all (no peak stands out in the mean frame)')
                else:
                    lo, hi = found
                    res.notes.append('rows %d-%d: where the mean frame\'s signal is (Q-BURN-6)' % found)
            elif rows is not None:
                if len(rows) != 2:
                    raise ValueError('rows: (first, last), not %r' % (rows,))
                lo, hi = int(rows[0]), int(rows[1])
            res.rows = (max(int(lo), 0), min(int(hi), last))
            nkw = (dict(pre=pre) if pre is not None else
                   dict(bad_pixel_iterations=bad_pixel_iterations, bad_pixel_factor=bad_pixel_factor,
                        **_dkw(divide_by), **{k: v for k, v in (('absfac', absfac), ('monitor_gain', monitor_gain),
                                                               ('per_photon', per_photon)) if v is not None}))
            c = self.cut([scan], 'Pix H', (lo, hi), axes='Q', points={scan: idx}, errors=errors, db_pos=db_pos,
                         **nkw)
            res.provenance = prereduce.Provenance.combined([c.provenance], 'Experiment.burn')      # #938: its frames'
            res.profiles = [np.asarray(p, float) for p in c.cuts]
            if progress is not None:
                progress('profiles', res)
            res.values, res.reference, res.window, res.frame_fits = burnmod.measure_gid(res.profiles, qxy_range, fit,
                                                                                         estimator, progress=progress)
            bad = sum(1 for f in res.frame_fits if not f['ok'])
            if bad:
                res.notes.append('%d frame(s) whose peak fit failed are left out' % bad)
        te = trend_errors or ('scatter' if kind == 'gid' else 'given')
        res.trend_errors = te
        res.trends = burnmod.analyse(res.x, res.values, models or trends.MODELS, threshold, confidence, overdispersion,
                                     errors=te, progress=progress)
        res.notes += burnmod.first_frame_notes(res, models=models or trends.MODELS, overdispersion=overdispersion,
                                               errors=te)      # #188: flagged, not left out
        for q, m in (choose or {}).items():                # the user's models (#219)
            if q in res.trends:
                res.choose(q, m)
        other = burnmod.COMPANION.get(burnmod.canonical(estimator)) if companion and kind == 'gid' else None
        if other:                                        # #143: report both readings
            vals, ref2, _w, _fits = burnmod.measure_gid(res.profiles, qxy_range, fit, other)
            res.companion = dict(estimator=other, values=vals, reference=ref2,
                                 trends=burnmod.analyse(res.x, vals, models or trends.MODELS, threshold, confidence,
                                                        overdispersion, errors=te))
        res.doubt = doubt
        return res

    def dynamics(self, scans, **kw):
        """A run's GID frames and MCA spectra on one time axis (lss_core.dynamics.run on this file, F115), so that a
        saved run has a recipe lss_core.live remakes (``run = exp.dynamics([...], fit=FitOptions(...), dose=...)``;
        lss_core.dynamics.recipe writes it). Keywords as dynamics.run's."""
        from . import dynamics as dynmod
        return dynmod.run(self, scans, **kw)

    def beam_height(self, scans=None, near=None, counter='Pilatus', monitor='Monc'):
        """The beam's height at the sample for the dose (lss_core.dose,
        BeamHeight): 1.0645 × the median rising-edge FWHM of the accepted
        sample-height scans among ``scans`` (default every height scan of
        the file), or, with ``near`` a scan number, of the NEAR_SCANS nearest
        height scans with that scan's S1 gap; the study's default where none
        is accepted and its conditions hold."""
        from . import dose as dosemod
        from .fitcore import peaks
        cand = [n for n in sorted(self.scans if scans is None else scans)
                if peaks.is_height_scan(self.scans[n].command) and counter in self.scans[n].columns]
        ref = self.scans[near].parameters if near is not None else (self.scans[cand[0]].parameters if cand else
                                                                     next(iter(self.scans.values())).parameters)
        if near is not None:
            gap = dosemod.s1_gap_mm(ref)
            cand = [n for n in cand if gap is not None and dosemod.s1_gap_mm(self.scans[n].parameters) is not None
                    and abs(dosemod.s1_gap_mm(self.scans[n].parameters) - gap) < 1e-3]
        edges, refused = [], []
        for n in cand:
            x, y, s = dosemod.height_scan_data(self.scans[n].columns, counter, monitor)
            e = self._beam_fit(('edge', n), (x, y, s), lambda: dosemod.rising_edge(x, y, s, scan=n))
            (edges if e.ok else refused).append(e)
        if near is not None:
            edges = sorted(edges, key=lambda e: (abs(e.scan - near), e.scan))[:dosemod.NEAR_SCANS]
        if not edges:
            h = dosemod.default_height(ref)
            h.refused = refused
            return h
        fw = float(np.median([e.fwhm for e in edges]))
        spread = (float(np.std([e.fwhm for e in edges], ddof=1)) / fw) if len(edges) > 1 else None
        return dosemod.BeamHeight(fw * dosemod.HEIGHT_PER_RISE_FWHM, 'height scans', spread, edges, refused,
                                  'median rising FWHM %.4f mm of scans %s' % (fw, ', '.join(str(e.scan) for e in edges)))

    def _beam_fit(self, key, arrays, fit):
        """``fit()`` of one scan for beam_height / beam_width, kept by ``key`` and a digest of the ``arrays`` it is
        made from (#494): the same values give the same fit, so a scan is fitted once for this file however often
        the dose asks (8 s at 3,000 scans before). The kept fits are shared: read them, don't change them."""
        import hashlib
        h = hashlib.blake2b(digest_size=16)
        for a in arrays:
            a = np.ascontiguousarray(np.asarray(a, float))
            h.update(str(a.shape).encode())
            h.update(a.tobytes())
        cache = self.__dict__.setdefault('_beam_fits', {})
        k = key + (h.digest(),)
        got = cache.get(k)
        if got is None:
            got = cache[k] = fit()
        return got

    def beam_width(self, scans=None, counter='Pilatus', monitor=None, motors=None):
        """The beam's width at the sample for the dose (lss_core.dose,
        BeamWidth, F109): √(2π)σx from the median FWHM of the accepted S1
        horizontal slit scans among ``scans`` (default every scan of
        ``motors``, dose.S1_H_MOTORS), each fitted by ``dose.slit_profile``
        (a peak corrected for the scan's S1 gap, an edge, or a box); the
        owner's 1 mm prefill when none is accepted. ``monitor``: None (the
        default) uses the counter as recorded, since a monitor downstream of
        S1 would divide the profile out."""
        from . import dose as dosemod
        motors = tuple(m.lower() for m in (motors or dosemod.S1_H_MOTORS))
        cand = [n for n in sorted(self.scans if scans is None else scans)
                if (scans is not None or dosemod.is_slit_scan(self.scans[n].command, motors))
                and counter in self.scans[n].columns]
        good, refused = [], []
        for n in cand:
            cols = self.scans[n].columns
            x = np.asarray(cols[next(iter(cols))], float)
            c = np.asarray(cols[counter], float)
            m = np.ones_like(c) if monitor is None else np.asarray(cols[monitor], float)
            y, s, gap = c / m, np.sqrt(np.maximum(c, 1.0) + (0.01 * c) ** 2) / m, dosemod.s1_hgap_mm(self.scans[n].parameters)
            pr = self._beam_fit(('slit', n, gap), (x, y, s),
                                lambda: dosemod.slit_profile(x, y, s, gap_mm=gap, scan=n))
            (good if pr.ok else refused).append(pr)
        if not good:
            w = dosemod.default_width()
            w.refused = refused
            return w
        fw = float(np.median([p.fwhm for p in good]))
        return dosemod.BeamWidth(fw / dosemod.GAUSS_FWHM_PER_SIGMA * dosemod.WIDTH_PER_SIGMA, 'slit scans', fw, good,
                                 refused, 'median FWHM %.4f mm of S1 slit scans %s'
                                 % (fw, ', '.join(str(p.scan) for p in good)))

    def dose_summary(self, scan, points=None, beam_mm=None, unit='photons', absfac=None, monitor='Monc',
                     shutter='closed', extent=None, top=None):
        """The dose ``scan`` (its ``points``) gave the sample as peak, average
        and the split of F109 (lss_core.dose.dose_map, DoseSummary).
        ``beam_mm`` (width, height), √(2π)σ each; default the width from
        ``beam_width()`` and the height from ``beam_height(near=scan)``."""
        from . import dose as dosemod
        notes = []
        if beam_mm is None:
            bw, bh = self.beam_width(), self.beam_height(near=scan)
            if bh.height_mm is None:
                raise dosemod.DoseError('no beam height: %s; give beam_mm=(width, height)' % bh.note)
            beam_mm = (bw.width_mm, bh.height_mm)
            notes += ['width: %s' % (bw.note or bw.source), 'height: %s' % (bh.note or bh.source)]
        d = self.dose(scan, points, unit=unit, absfac=absfac, monitor=monitor, shutter=shutter)
        sc = self.scans[scan]
        alpha = dosemod.point_incidence(sc.columns, sc.parameters, d.points)
        unit_name = 'photons' if d.unit == 'photons' else d.unit
        r = dosemod.dose_map(d.per_point, np.sin(alpha), beam_mm[0], beam_mm[1],
                             dosemod.EXTENT_SHARE if extent is None else extent,
                             dosemod.TOP_AREA_SHARE if top is None else top, unit=unit_name)
        r.notes = list(d.notes) + notes + r.notes
        return r

    def dose(self, scan, points=None, unit='photons', beam_mm=None, absfac=None, monitor='Monc', shutter='closed',
             calibrated_foils=True):
        """The dose each point of ``scan`` gives the sample (lss_core.dose.scan_dose:
        photons, or Monc counts at 5 µA/V with the absorbers taken out; per mm²
        of footprint with ``beam_mm``, the beam's (width, height); ``shutter``
        'open' in fast mode, from the scan's per-point times). ``calibrated_foils`` (#934): the preference, as
        every absorber factor takes it."""
        from . import dose as dosemod
        sc = self.scans[scan]
        pt = self.point_times(scan) if shutter == 'open' else None
        return dosemod.scan_dose(sc.columns, sc.parameters, points, unit=unit, beam_mm=beam_mm, absfac=absfac,
                                 monitor=monitor, scan=scan, shutter=shutter, point_times=pt,
                                 calibrated_foils=calibrated_foils)

    def _prefetch(self, frames, workers=None, progress=None):
        """Read the frames' files concurrently into the memory cache (images.prefetch), so that the serial
        loop that follows reads from memory (#398). Values are unchanged."""
        from .images import prefetch
        return prefetch([f.path for f in frames], workers=workers, progress=progress)

    def mean_frame(self, frames, workers=None, pre=None):
        """The mean of ``frames``' images per monitor count (rows × columns, as
        read), e.g. for burn.signal_rows. ``pre`` (#933): its flat field (None: the global) and its bad-pixel pass
        (#935: TwoDDetector.removeBadPix on each frame, as openFile does; none by default, the frames as read)."""
        from .images import read_pilatus
        self._prefetch(frames, workers)
        exact = None if pre is None else pre.exact_flat_field
        passes = 0 if pre is None else int(pre.bad_pixel_iterations)
        det = _pilatus(pre) if passes else None

        def one(f):
            image = np.asarray(read_pilatus(f.path, exact_flat_field=exact), float)
            if passes:
                image = det.removeBadPix(np.array(image), iteration=passes, factor=pre.bad_pixel_factor)[0]
            return image / f.monitor
        return np.mean([one(f) for f in frames], axis=0)

    def spectra(self, scans, channels=None):
        """(scan, spectrum number, Data, Par) for every MCA spectrum of the
        fluorescence scans ``scans``, in the window's list order. Files of a
        multi-element detector give one spectrum per point, the elements in
        ``channels`` summed (None: all; lss_core.fitcore.fluorescence.combine_channels)."""
        from .mcafiles import read_mca
        out = []
        name = os.path.basename(self.specfile)
        for n in scans:
            data, par = read_mca(os.path.join(self.mca_folder, '%s_%d_mca' % (name, n)))   # parsed once per file version
            spec = fluo.combine_channels([(data[j], par[j]) for j in range(data['NumOfScans'])], channels)
            for j, (d, p) in enumerate(spec):
                out.append((n, j + 1, d, p))
        return out

    def burn_fluorescence(self, scans, window=None, options=None, channels=None, monitor='Monc', errors=None,
                          threshold=0.05, confidence=0.95, poisson=True, detector_width=None, noise_kev=0.12,
                          strip_escapes=True, divide_by=None, absfac=None, monitor_gain=None, per_photon=None,
                          pre=None):
        """A fluorescence burn test (#399; a recipe method): the line of the MCA spectra of ``scans`` against time
        (lss_core.dynamics.run, Fit lines on each spectrum) analysed as every burn test is (burn.from_line,
        burn.analyse with this method's ``threshold`` and ``confidence``, those of ``burn``). ``window``: the line's
        range (keV), with ``options`` (peaks.FitOptions; default: a quadratic background, one peak) or alone; neither:
        the strongest line (dynamics' own choice, said in the notes). ``poisson`` ... ``strip_escapes``: Fit lines'
        keywords. Returns the BurnResult, its DynamicsResult as ``dynamics``. Raises ValueError, before any fit,
        for a scan of the file whose MCA file is not in the MCA folder beside the SPEC file (a burn of the Vortex
        alone is routed 'burn-fluo' by its header; its spectra may not have been copied)."""
        import dataclasses
        from . import burn as burnmod
        from . import dynamics as dynmod
        from .fitcore import peaks
        scans = sorted(int(s) for s in ([scans] if np.ndim(scans) == 0 else scans))
        name = os.path.basename(self.specfile)
        missing = [n for n in scans if n in self.scans and
                   not os.path.exists(os.path.join(self.mca_folder, '%s_%d_mca' % (name, n)))]
        if missing:
            raise ValueError('no MCA file of scan%s %s in the folder %r beside the SPEC file: a fluorescence burn '
                             'test fits the line of its spectra' % ('' if len(missing) == 1 else 's',
                                                                    ', '.join(map(str, missing)),
                                                                    os.path.basename(self.mca_folder)))
        opts = options
        if window is not None:
            opts = dataclasses.replace(opts or peaks.FitOptions(background='quadratic', n_peaks=1),
                                       x_range=(float(window[0]), float(window[1])))
        dyn = dynmod.run(self, scans, mca_options=opts, channels=channels, monitor=monitor, errors=errors,
                         line_kw=dict(poisson=poisson, detector_width=detector_width, noise_kev=noise_kev,
                                      strip_escapes=strip_escapes),
                         **_dkw(divide_by), **{k: v for k, v in (('absfac', absfac), ('monitor_gain', monitor_gain),
                                                                ('per_photon', per_photon), ('pre', pre))
                                               if v is not None})
        # each spectrum's count time from its own header (#@CTIME, Par 'Time'[1], as dynamics' dose reads it): keyed
        # by (scan, spectrum number), the 1-based numbers dyn.spectra holds; a getandsave_mca scan has no columns
        times = {(int(s), int(n)): (par.get('Time') or [None, None])[1]
                 for s, n, _d, par in self.spectra(scans, channels)}
        try:
            seconds = [float(times[(int(s), int(n))]) for s, n in dyn.spectra]
        except (KeyError, TypeError, ValueError):
            seconds = None
        res = burnmod.from_line(dyn, threshold=threshold, confidence=confidence, seconds=seconds)
        res.dynamics = dyn
        res.provenance = prereduce.Provenance.combined([dyn.provenance], 'Experiment.burn_fluorescence')     # #938
        return res

    def exafs(self, scans, window=None, fitted=False, line_kev=None, **kw):
        """The EXAFS curve of energy scans ``scans`` (lss_core.exafs; a recipe method, #399): the line's counts
        summed over ``window`` (keV; None: ``exafs.default_box``, the edge's line ± 0.275 keV) per point, or, with
        ``fitted``, each point's line fitted (``exafs.fitted``, ``line_kev`` its energy). ``kw``: those functions'
        keywords (channels, monitor, monitor_gain, absorbers, absfac, errors, ...). Returns the ExafsResult."""
        from . import exafs as exafsmod
        scans = sorted(int(s) for s in scans)
        if window is None:
            window = exafsmod.default_box(self, scans)
        if fitted:
            return exafsmod.fitted(self, scans, tuple(window), line_kev=line_kev, **kw)
        return exafsmod.exafs(self, scans, tuple(window), **kw)

    def fluorescence(self, scans, window=(1, 1000), monitor='Monc',
                     calibration=None, errors=None, absfac=None, monitor_gain=True,
                     per_photon=False, channels=None, elements=False, monitor_doubt=None, divide_by=None, pre=None):
        """Fluorescence intensity per spectrum, as the window's "Sum All".

        ``window``: energy range (keV with the file's calibration);
        ``monitor``: 'Monc', 'Monb', 'Mond' or None; ``calibration``:
        (constant, linear, quadratic) to override the file's; ``errors``:
        error model as for ``reflectivity``; ``absfac``: transmission factor
        per absorber unit (default 50 µm Al at 10 keV, lss_core.absorbers); normalised spectra are multiplied by absfac**n,
        n the scan's absorber setting (``Scan.parameters['Absorber']``; for
        getandsave_mca scans the last #A above them). ``monitor_gain``: also
        divide by the `Monc` gain, i.e. by M·S/S_ref instead of M
        (lss_core.monitor; only with monitor='Monc'); on by default since
        2026-12-01, as in the window (the owner, #333; False: as before,
        divided by M alone); scans whose gain is
        unknown get no factor and are listed in ``result.unknown_gain``.
        ``per_photon``: divide by the incident photons instead (F54;
        lss_core.flux.photon_factor: xray_fluxor route D, Monc dark 50 Hz,
        each spectrum's rate Monc / real time; bounds ±3.6 % below 13 keV, a
        common scale not in the errors); includes the gain. Scans where it is
        not known (gain or energy unknown) get no factor and are listed in
        ``result.unknown_gain``. ``result.checks``: '' or what the spectra's
        ``#@CHANN`` headers say against the channels they hold
        (lss_core.fitcore.mca_checks.chann_series, as the window's Fit lines reports
        it; #408), then what the channel-width test says of the spectra's raw
        counts' sum when it finds a period or refuses (``width_check``; #458),
        its whole result in ``result.width``. ``elements``: also each element of a multi-element file (those in
        ``channels``) normalised alone, the same way, in ``result.elements`` (#570): ``numbers`` (the elements),
        ``spectra`` (per element, the series of (N, 3) spectra on its own energies, the points as the sum's),
        ``calib_mismatch``, ``dt_factors`` (elements x points, the Xspress3's dead-time factors from the files'
        ``#@DCT`` lines, lss_core.mcaelements; None where they cannot be matched to the points) and ``dt_source``
        (where they came from, or why there are none), ``beams`` (each point's beam energy, keV, as the Experiment
        layout reads it, for the scatter held: ``_element_beams``, #809; None where it does not match the points);
        None on a single-element file. For
        ``FluorescenceResult.fit_elements``; the sum's numbers are the same either way.
        ``monitor_doubt`` (#601; None: not applied): the monitor rule's settings (``monitordoubt.Settings`` or the
        preference's dict, ``{}`` the defaults, level 1): each scan's Monc against Monp and the elastic of its spectra
        (``Experiment.monitor_doubt``); the points it leaves out are taken out of ``spectra``, ``rows`` and
        ``elements`` (``select``), and ``result.doubt`` and ``result.doubt_notes`` say which and why.
        ``divide_by`` (#921, lss_core.divisor; None: ``monitor`` as given): what every spectrum is divided by, in
        place of ``monitor``: Monc; Monp, from the scan's own Monp column (the MCA files record only Monc, Monb and
        Mond), one spectrum to a point; the counting time, each spectrum's own real time (so counts x real/live over
        real time: counts per live second); or nothing. Real/live and the absorbers stay; the gain is that of what is
        divided by. ``result.divide_by`` says which. ``pre`` (#933, lss_core.prereduce): the whole normalisation in one
        object, in place of ``absfac``, ``monitor_gain``, ``per_photon`` and ``divide_by``: its Monc divides by
        ``monitor`` as given, anything else in its place.
        """
        given = pre
        pre = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by)
        if given is None and divide_by is not None and divisor.is_default(divide_by):
            monitor = 'Monc'                 # divide_by='Monc' given: Monc, whatever ``monitor`` says (as before)
        dv = divide_by if given is None else pre.divide_by
        model = divisor.error_model(as_model(errors), pre.divide_by)
        spectra, rows, unknown, pars, raws, ini, fin, slow, factors = self._normalised(
            scans, window, monitor, calibration, model, pre, channels)
        command = ('Flu Sum, scans=[' + ', '.join(str(n) for n in sorted(scans))
                   + '], energy range=[' + str(ini) + ':' + str(fin) + ']')
        from .fitcore import mca_checks
        checks = mca_checks.chann_series(pars, [len(s) for s in spectra])
        said, width = width_check(raws, pars[0]) if pars else ('', None)       # #458
        checks = ' '.join(m for m in (checks, said) if m)
        result = FluorescenceResult(spectra, rows, command, unknown, checks=checks, width=width,
                                    window=(float(window[0]), float(window[1])),
                                    provenance=prereduce.Provenance(pre, 'vortex', tuple(factors),   # #938: each
                                                                    'Experiment.fluorescence',      # spectrum's
                                                                    self._spectra_divisor(pre, monitor)))
        result.divide_by = None if dv is None else divisor.check(dv)          # #921
        result.rate_source = functools.partial(self._element_rates, list(scans), channels)   # #421, read when asked
        nums = list(pars[0].get('Channels') or []) if (elements and pars) else []
        if len(nums) > 1:
            per = [self._normalised(scans, window, monitor, calibration, model, pre, [e])[0] for e in nums]
            if any(len(p) != len(spectra) for p in per):
                raise ValueError('elements: not every element has a spectrum at every point (%s against the sum\'s %d)'
                                 % ([len(p) for p in per], len(spectra)))
            dt, why = self._dt_factors(scans, nums, len(spectra))
            result.elements = dict(numbers=nums, spectra=per, calib_mismatch=any(p.get('CalibMismatch') for p in pars),
                                   dt_factors=dt, dt_source=why)
        ruled = False
        if monitor_doubt is not None:
            from . import monitordoubt as mdmod
            ruled = mdmod.as_settings(monitor_doubt).level >= 1      # the rule leaves beam-off points out itself
            self._fluorescence_doubt(result, scans, pars, monitor_doubt)
        if pre.slow_points_out and not ruled:          # #936: as EXAFS, the option (on by default)
            self._slow_out(result, slow)
        if result.elements is not None:
            beams = self._element_beams(scans, channels, result.doubt)
            result.elements['beams'] = beams if len(beams) == len(result.spectra) else None
        return result

    def _element_beams(self, scans, channels, doubt=None):
        """Each point's beam energy (keV, NaN where not known) for the per-element fits' scatter held (#809 item 2):
        as the Experiment layout reads it (lss_core.fitlines.pars_beams with each scan's wavelength, the spectra's
        counts and scans; #642, #658), the points the monitor rule left out (``doubt``) left out too."""
        from . import fitlines
        sp = self.spectra(scans, channels)
        if doubt is not None and doubt.left_out():
            gone = set(doubt.left_out())
            sp = [e for e in sp if (int(e[0]), int(e[1]) - 1) not in gone]
        return fitlines.pars_beams([p for _s, _n, _d, p in sp],
                                   [self.scans[s].parameters.get('Wavelength') for s, _n, _d, _p in sp],
                                   [d for _s, _n, d, _p in sp], [s for s, _n, _d, _p in sp])

    def _fluorescence_doubt(self, result, scans, pars, settings):
        """``fluorescence(monitor_doubt=)``: the rule on ``result``'s spectra (their elastic the witness), the points
        it leaves out taken out of ``result``."""
        idx, by = [], {}
        for n in scans:                                   # the spectra's order (``spectra``)
            n = int(n)
            k0 = len(idx)
            m = sum(1 for _ in range(len(self.scans[n].columns.get('Monc', ()))))
            idx += [(n, j) for j in range(m)]
            by[n] = (k0, m)
        if len(idx) != len(result.spectra):               # spectra and points do not match: nothing to judge
            result.doubt_notes = ['monitor doubt: the spectra do not match the scans\' points, not judged']
            return
        if divisor.is_default(getattr(result, 'divide_by', None)):
            wit = {n: self._elastic_witness(n, (result.spectra[k0:k0 + m], pars[k0:k0 + m]))
                   for n, (k0, m) in by.items()}
        else:                                             # #921: the witness over Monc, as the rule means it
            wit = {n: self._elastic_witness(n) for n in by}
        rep = self.monitor_doubt(list(by), settings, {n: w for n, w in wit.items() if w is not None})
        gone = set(rep.left_out())
        keep = [k for k, p in enumerate(idx) if p not in gone]
        if len(keep) < len(idx):
            result.select(keep)
        result.doubt, result.doubt_notes = rep, rep.notes()

    def _element_rates(self, scans, channels, noise=False, times=False):
        """((P, E) each element's rate, counts already times the dead-time factor over the preset count time, NaN
        where absent (lss_core.pileup.element_rates); the element numbers (those in ``channels``, None: all); True
        when every file is from the detector the pile-up's tau was measured on), from the scans' MCA files, the points
        in turn as ``fluorescence`` reads them (#421); with ``noise``, also (P, E) the rates' counting noise
        (lss_core.pileup.element_rate_noise), which the per-scan check takes; with ``times`` (and ``noise``), also
        (P,) each point's clock time (Unix s, ``point_times``' start; NaN for a scan whose SPEC points are not its MCA
        points or have no time), for the check's drift term (#728). OSError or ValueError where a file cannot be read
        so."""
        from . import mcaelements, pileup
        name = os.path.basename(self.specfile)
        parts, kappas, files, clocks, numbers = [], [], [], [], None
        for n in scans:
            es = mcaelements.read(os.path.join(self.mca_folder, '%s_%d_mca' % (name, n)))
            use = [e for e in es.elements if not channels or e in channels]
            if numbers is None:
                numbers = use
            elif use != numbers:
                raise ValueError('scan %d: other elements than the first scan\'s' % n)
            parts.append(pileup.element_rates(es, use))
            kappas.append(pileup.element_rate_noise(es, use))
            files.append(es)
            if times:
                clocks.append(self._clock(n, len(parts[-1])))
        rates = np.concatenate(parts, axis=0) if parts else np.zeros((0, 0))
        out = (rates, list(numbers or []), pileup.measured_detector([(es, 0) for es in files]))
        if noise:
            out += (np.concatenate(kappas, axis=0) if kappas else np.zeros((0, 0)),)
            if times:
                out += (np.concatenate(clocks) if clocks else np.zeros(0),)
        return out

    def _clock(self, scan, n_points):
        """(n_points,) when each point of ``scan`` began counting (Unix s, ``point_times``), or NaNs where the SPEC
        file has no times for it or a different number of points (#728: the per-scan check then fits no drift)."""
        try:
            start = self.point_times(scan).start
        except (KeyError, ValueError, TypeError, AttributeError):
            start = None
        if start is None or len(start) != n_points:
            return np.full(n_points, np.nan)
        return np.asarray(start, float)

    def _dt_factors(self, scans, numbers, n_points):
        """(elements x points, words): the Xspress3's dead-time factors f from the MCA files' ``#@DCT`` lines
        (lss_core.mcaelements, the one parse of them), where the flag says the counts were multiplied by f
        ('Enable'), else 1; (None, why) where a file cannot be read that way or its points are not the spectra's."""
        from . import mcaelements
        name = os.path.basename(self.specfile)
        parts = []
        for n in scans:
            try:
                es = mcaelements.read(os.path.join(self.mca_folder, '%s_%d_mca' % (name, n)))
            except (OSError, ValueError) as e:
                return None, 'scan %d: %s' % (n, e)
            if any(e not in es.elements for e in numbers):
                return None, 'scan %d: not every element is in the file' % n
            idx = [es.elements.index(e) for e in numbers]
            f = np.asarray(es.dt_factor, float)[:, idx]
            parts.append(np.where(np.asarray(es.dtc)[:, idx] == 'Enable', f, 1.0))
        f = np.concatenate(parts, axis=0) if parts else np.zeros((0, len(numbers)))
        if f.shape[0] != n_points or not np.all(np.isfinite(f)) or np.any(f <= 0):
            return None, "the #@DCT factors do not match the spectra's points (an element absent at a point?)"
        return f.T, ('#@DCT, f %.5g to %.5g' % (f.min(), f.max())) if np.any(f != 1.0) else 'none in the files (f = 1)'

    def _slow_out(self, result, slow):
        """#936: leave out the points whose Monc counted below ``prereduce.SLOW_CPS`` per second of real time (a beam
        off or slow; ``slow``, one bool per spectrum), as EXAFS does, and say how many in ``result.doubt_notes``."""
        keep = [k for k, s in enumerate(slow) if not s]
        if len(keep) == len(slow):
            return
        result.select(keep)
        n = len(slow) - len(keep)
        note = ('%d point%s whose Monc counted below %g counts/s (a beam off or slow) left out'
                % (n, '' if n == 1 else 's', prereduce.SLOW_CPS))
        result.doubt_notes = list(result.doubt_notes or []) + [note]

    @staticmethod
    def _spectra_divisor(pre, monitor):
        """What ``fluorescence``'s spectra are divided by (#938, its provenance): the monitor given where ``pre``
        divides by Monc ('nothing' for none), else 'Monp', 'real time' or 'nothing'."""
        if pre.divide_by is None:
            return str(monitor) if monitor else 'nothing'
        return prereduce.divided_by(pre, 'vortex')

    def _normalised(self, scans, window, monitor, calibration, model, pre, channels):
        """``fluorescence``'s spectra and rows, the elements in ``channels`` summed: (spectra, rows, scans of
        unknown gain, Par, raw counts, the window's first and last channel energies, slow: one bool per spectrum,
        its Monc below ``prereduce.SLOW_CPS`` counts per second of real time, and each spectrum's factors as applied,
        a ``prereduce.Factors``, #938). ``pre`` (#933, a PreReduction): what
        every spectrum is divided by, in place of ``monitor`` where it is not Monc (#921), with its gain, per photon
        (its dark rate as ``photons_dark`` says) and the absorbers; an empty window's error is one count's where
        ``empty_window_one_count`` (#936)."""
        divide_by, monitor_gain, per_photon = pre.divide_by, pre.monitor_gain, pre.per_photon
        spectra, rows, unknown, pars, raws, slow, factors = [], [], [], [], [], [], []
        ini = fin = None
        listed = self.spectra(scans, channels)
        if divide_by is not None:
            monitor = None
        if divisor.check(divide_by) == 'Monp':            # one spectrum to a point: the scan's own Monp column
            counts = {}
            for scan, _num, _data, _par in listed:
                counts[scan] = counts.get(scan, 0) + 1
            monp = {}
            for scan, n in counts.items():
                col = self.scans[scan].columns.get('Monp')
                if col is None or len(col) != n:
                    raise ValueError('scan %d: its spectra cannot be divided by Monp: the MCA files record only Monc, '
                                     'and the scan has %s Monp readings for %d spectra'
                                     % (scan, 'no' if col is None else len(col), n))
                monp[scan] = np.asarray(col, float)
        for k, (scan, num, data, par) in enumerate(listed):
            raws.append(data['Vortex'])
            cal = calibration if calibration is not None else par['Calib']
            mon = None if monitor is None else data[monitor]
            if not divisor.is_default(divide_by):
                d = divisor.check(divide_by)
                mon = (float(monp[scan][num - 1]) if d == 'Monp' else
                       float(par['Time'][1]) if d == 'time' else 1.0)
            p = self.scans[scan].parameters
            a = fluo.absorber_factor(self._frame_absfac(scan, pre), p.get('Absorber'))
            g = 1.0
            photon = per_photon and monitor == 'Monc'          # #938: g is then Monc's counts per incident photon
            if divisor.check(divide_by) == 'Monp' and monitor_gain:
                g, known = divisor.gain(p, 'Monp', True)
                if not known and scan not in unknown:
                    unknown.append(scan)
            if (monitor_gain or per_photon) and monitor == 'Monc':
                rate = None
                if per_photon and pre.photons_dark:
                    try:
                        rate = float(mon) / float(par['Time'][1])
                    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError):
                        rate = None
                g, known = monitor_factor(p, monitor_gain, per_photon, rate)
                if not known and scan not in unknown:
                    unknown.append(scan)
            s = fluo.normalise_spectrum(data['Vortex'], par, mon, cal, model, a, g)
            u = float(model.monitor.relative(mon)) if (model.budget and mon is not None) else None
            inten, err, ini, fin = fluo.window_sum(s, window[0], window[1], u)
            if pre.empty_window_one_count and not err:     # #936: no count in the window: one count's error, as EXAFS
                raw = fluo.normalise_spectrum(data['Vortex'], par, None, cal)
                if not fluo.window_sum(raw, window[0], window[1])[0]:
                    err = 1.0 if mon is None else fluo.real_live(par) * a * g / float(mon)
            try:
                rate_c = float(data['Monc']) / float(par['Time'][1])
            except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError):
                rate_c = None
            slow.append(rate_c is not None and rate_c < prereduce.SLOW_CPS)
            energy = par.get('Energy', 10.0)
            spectra.append(s)
            pars.append(par)
            rows.append([k + 1, par['Q'][2], energy, inten, err])
            factors.append(prereduce.Factors.of(scan, num - 1, None, absorber=p.get('Absorber')) if mon is None else
                           prereduce.Factors.of(scan, num - 1, mon, g, p.get('Absorber'), a, fluo.real_live(par),
                                                photons=photon))      # #938: nothing is applied without a divisor
        return spectra, rows, unknown, pars, raws, ini, fin, slow, factors


def experiment_now(spec, held=None):
    """(key, Experiment) of SPEC file ``spec`` as it is now (#414): ``held``, the last such pair, when the file has
    not changed since; else its Experiment brought up to date (Experiment.refreshed: only what the file gained is
    read, as a new object) or, for another file, a new reading. ``key``: (absolute path, st_mtime_ns, st_size), the
    file stat'ed before it is read. No Qt: the window's workers call it (the timeline's, #477; the reading ahead at
    a file's opening, #743 step 4), and the window's ``experimentNow`` (mainwindow) is it."""
    spec = os.path.abspath(spec)
    st = os.stat(spec)
    key = (spec, st.st_mtime_ns, st.st_size)
    if held is not None and held[0] == key:
        return held
    exp = held[1].refreshed() if held is not None and held[0][0] == spec else Experiment(spec)
    return key, exp
