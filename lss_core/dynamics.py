"""Interleaved GID and MCA runs over time: the Dynamics tab's data (F115, #206).

The experiment (owner, 2026-11-28) alternates detectors until the dynamics
are complete: GID scans, each several Pilatus frames at one detector angle,
and MCA scans of fluorescence spectra. This module puts both on one clock:

- **GID frames:** each frame's horizontal line cut (Qxy), summed over the
  run's signal rows (``burn.signal_rows`` on the mean frame of every GID
  scan, so that every frame is summed over the same rows), per Monc and
  absorber (``Experiment.cut``, 'Pix H' with axes 'Q'). The run's mean
  profile is fitted (``lss_core.fitcore.peaks``) and its peaks are followed. Each
  frame is fitted starting from the mean profile's centres, and a frame's
  peak is the one nearest each reference centre. That gives, per peak and
  frame, the area and height above the background, the Qxy centre, the
  d-spacing 2π/Qxy, the FWHM, and the coherence length
  ``SCHERRER_K`` · 2π/FWHM (Scherrer). The coherence length is the
  apparent one: the instrument's resolution is not taken out of the FWHM.
- **MCA spectra:** each spectrum's line area ± error by the MCA tab's "Fit
  lines" (``FluorescenceResult.fit_lines``: the reader's fit, and XeRay's
  beside it), per Monc.
- **Times:** each exposure's middle, in minutes since the first exposure
  began. GID frames use the scan's point times plus half the count
  (``burn.frame_times``' rule). MCA spectra use each block's ``#D``, read as
  the moment the spectrum was saved after counting (the owner, 2026-11-28),
  less half the real time. Both read their dates with
  the SPEC file's time zone.
- **Dose** (optional): the dose received since the run began, at the middle
  of each exposure, summed over GID frames and MCA spectra in time order
  (``lss_core.dose.scan_dose``). An MCA scan's header holds no wavelength,
  gain or motor positions, so it borrows them from the GID scan before it,
  as the notes say.

Scope 2 (#208), reflectivity and diffuse cuts beside MCA, adds more kinds
to the same time-ordered tables.
"""
import math
import os
from dataclasses import dataclass, field, replace

import numpy as np

from . import gidpeaks
from .gidpeaks import SCHERRER_K, TWO_PI     # one formula, lss_core.gidpeaks; the names stay here
QUANTITIES = ('area', 'height', 'centre', 'd', 'fwhm', 'coherence')
UNITS = {'area': 'Å⁻¹ / Monc', 'height': '/ Monc', 'centre': 'Å⁻¹', 'd': 'Å', 'fwhm': 'Å⁻¹', 'coherence': 'Å'}


@dataclass
class PeakTrack:
    """One GID peak followed through the frames: ``ref`` its centre in the
    run's mean profile; per frame (NaN where the frame's fit failed or had no
    peak near ``ref``) the area, height, centre and FWHM with their errors."""
    ref: float
    area: np.ndarray
    area_err: np.ndarray
    height: np.ndarray
    height_err: np.ndarray
    centre: np.ndarray
    centre_err: np.ndarray
    fwhm: np.ndarray
    fwhm_err: np.ndarray

    def value(self, name):
        """(values, errors) of one of ``QUANTITIES``: the d-spacing and the
        coherence length are derived, with their errors propagated to first order."""
        if name == 'd':
            return gidpeaks.d_spacing(self.centre, self.centre_err)
        if name == 'coherence':
            return gidpeaks.coherence_length(self.fwhm, self.fwhm_err)
        return getattr(self, name), getattr(self, name + '_err')


@dataclass
class DynamicsResult:
    """A run's GID frames and MCA spectra on one time axis (module docstring).

    ``t0``: Unix seconds of the first exposure's start, the axis's zero.
    ``frames``: (scan, point) of each GID frame in time order, ``t_gid`` their
    times in minutes, ``profiles`` their line cuts ((N, 3): Qxy, I, σ), ``fits``
    their peak fits, ``tracks`` the peaks followed. ``spectra``: (scan, point)
    of each MCA spectrum in time order, ``t_mca`` in minutes, ``line`` the
    reader's line area ± error, ``line_xeray`` XeRay's. ``dose_gid`` and
    ``dose_mca``: the dose at each exposure's middle (None when not asked or
    not known), in ``dose_unit``."""
    scans: list
    gid_scans: list
    mca_scans: list
    skipped: list
    t0: float
    frames: list = field(default_factory=list)
    t_gid: np.ndarray = None
    profiles: list = field(default_factory=list)
    rows: tuple = None
    mean_profile: np.ndarray = None
    reference: object = None
    fits: list = field(default_factory=list)
    tracks: list = field(default_factory=list)
    spectra: list = field(default_factory=list)
    t_mca: np.ndarray = None
    line: tuple = None
    line_xeray: tuple = None
    line_options: object = None
    dose_gid: np.ndarray = None
    dose_mca: np.ndarray = None
    dose_unit: str = ''
    notes: list = field(default_factory=list)
    provenance: object = field(default=None, repr=False, compare=False)   # lss_core.prereduce.Provenance (#938): a
    #                               part for the GID frames' factors and one for the MCA spectra's

    def spread(self, n=5):
        """Indices of ``n`` GID frames spread across the run's time range
        (the line-cut panel's default, owner 2026-11-28): the frames nearest
        n evenly spaced times from the first frame to the last, each once."""
        t = np.asarray(self.t_gid if self.t_gid is not None else [], float)
        if t.size <= n:
            return list(range(t.size))
        out = []
        for target in np.linspace(t[0], t[-1], n):
            order = np.argsort(np.abs(t - target), kind='stable')
            k = next(int(i) for i in order if int(i) not in out)
            out.append(k)
        return sorted(out)

    def table(self):
        """(header, rows) of the export: one row per exposure in time order,
        GID frames with every peak's quantities ± errors, MCA spectra with the
        line's areas ± errors (NaN where a column does not apply)."""
        head = ['t_min', 'dose', 'kind', 'scan', 'point']
        for k in range(len(self.tracks)):
            for q in QUANTITIES:
                head += ['p%d_%s' % (k + 1, q), 'p%d_%s_err' % (k + 1, q)]
        head += ['line_area', 'line_area_err', 'line_area_xeray', 'line_area_xeray_err']
        nan = float('nan')
        rows = []
        for i, (scan, point) in enumerate(self.frames):
            r = [float(self.t_gid[i]), nan if self.dose_gid is None else float(self.dose_gid[i]), 'gid', scan, point]
            for tr in self.tracks:
                for q in QUANTITIES:
                    v, e = tr.value(q)
                    r += [float(v[i]), float(e[i])]
            r += [nan] * 4
            rows.append(r)
        for j, (scan, point) in enumerate(self.spectra):
            r = [float(self.t_mca[j]), nan if self.dose_mca is None else float(self.dose_mca[j]), 'mca', scan, point]
            r += [nan] * (2 * len(QUANTITIES) * len(self.tracks))
            r += [float(self.line[0][j]), float(self.line[1][j]), float(self.line_xeray[0][j]),
                  float(self.line_xeray[1][j])]
            rows.append(r)
        rows.sort(key=lambda r: r[0])
        return head, rows

    def save(self, name):
        """Write ``<name>_dynamics.txt`` (the table, tab-separated, with the
        notes as comments) and return its path."""
        head, rows = self.table()
        path = name + '_dynamics.txt'
        with open(path, 'w') as f:
            f.write('# Dynamics (F115): GID frames and MCA spectra of scans %s on one time axis\n'
                    % ', '.join(str(n) for n in self.scans))
            f.write('# t_min: minutes since the first exposure began, at the middle of each exposure; dose: %s\n'
                    % (self.dose_unit or 'not asked'))
            f.write('# peaks: %s (reference centres in the mean profile, 1/A); d = 2 pi / centre; coherence = '
                    '%g x 2 pi / FWHM (apparent: resolution not removed)\n'
                    % (', '.join('p%d %.5g' % (k + 1, t.ref) for k, t in enumerate(self.tracks)) or 'none',
                       SCHERRER_K))
            for n in self.notes:
                f.write('# %s\n' % n)
            f.write('\t'.join(head) + '\n')
            for r in rows:
                f.write('\t'.join(v if isinstance(v, str) else ('%d' % v if isinstance(v, (int, np.integer))
                                                                else '%.6g' % v) for v in r) + '\n')
        return path


def _dth(scan):
    cols, p = scan.columns, scan.parameters
    if 'Det_Th' in cols:
        return float(np.asarray(cols['Det_Th'], float)[0])
    try:
        h, k = float(cols['H'][0]), float(cols['K'][0])
        return float(np.degrees(2.0 * np.arcsin(math.hypot(h, k) * p['Wavelength'] / 4.0 / math.pi)))
    except (KeyError, IndexError, TypeError, ValueError):
        return 0.0


# a step holds the geometry still; a scan that moves one of these is a map or a Qz scan (#216)
STEP_STILL = {'Det_Th': 1e-3, 'Two_Thet': 1e-3, 'H': 1e-4, 'K': 1e-4, 'L': 1e-4}   # degrees or 1/Å


def moving(scan):
    """The geometry columns ``scan`` moves (``STEP_STILL``): a Det_Th map
    moves Det_Th (and H), an XFNTR scan moves L. A step of the dynamics moves
    none of them (``ascan ih`` over zero range, or ``getandsave_mca``)."""
    out = []
    for name, tol in STEP_STILL.items():
        v = scan.columns.get(name)
        if v is None:
            continue
        v = np.asarray(v, float)
        if v.size > 1 and np.all(np.isfinite(v)) and float(np.ptp(v)) > tol:
            out.append(name)
    return out


def classify(exp, scans):
    """(gid, mca, skipped) of ``scans``: Pilatus scans in GID geometry
    (Det_Th above ``burn.GID_BURN_MIN_DTH_DEG``), MCA scans (``#V``, or an MCA
    file beside the SPEC file), and the others with the reason. A scan that
    moves the geometry (``moving``: a Det_Th map, an XFNTR scan in L) is left
    out: the time series takes only steps at a fixed geometry (#216)."""
    from . import burn as burnmod
    gid, mca, skipped = [], [], []
    name = os.path.basename(exp.specfile)
    for n in sorted(int(s) for s in scans):
        sc = exp.scans.get(n)
        if sc is None:
            skipped.append((n, 'not in the file'))
            continue
        moved = moving(sc)
        if moved:
            skipped.append((n, 'moves %s (a map or a Qz scan, not a step at one geometry)' % ', '.join(moved)))
        elif sc.detector == 'Pilatus':
            if burnmod.is_gid(_dth(sc)):
                gid.append(n)
            else:
                skipped.append((n, 'a Pilatus scan at Det_Th %.3g° (GID is above %g°)'
                                % (_dth(sc), burnmod.GID_BURN_MIN_DTH_DEG)))
        elif sc.detector == 'Vortex' or os.path.exists(os.path.join(exp.mca_folder, '%s_%d_mca' % (name, n))):
            mca.append(n)
        else:
            skipped.append((n, 'neither Pilatus frames nor an MCA file'))
    return gid, mca, skipped


def _offset(exp, scan):
    from . import timing
    p = exp.scans[scan].parameters
    return timing.utc_offset(p.get('FileEpoch'), p.get('FileDate'))


def gid_times(exp, scan, points):
    """(start, middle) Unix seconds of the exposures ``points`` of a GID scan,
    and a note: the scan's point times (``Experiment.point_times``) plus half
    the count; without per-point times, the scan's #D plus the counts
    accumulated."""
    from . import timing
    cols = exp.scans[scan].columns
    sec = np.asarray(cols['Seconds'], float)[list(points)] if 'Seconds' in cols else np.zeros(len(points))
    try:
        pt = exp.point_times(scan)
    except Exception:
        pt = None
    if pt is not None and pt.start is not None:
        st = np.asarray(pt.start, float)[list(points)]
        return st, st + sec / 2, 'scan %d: point times (%s) + half the count' % (scan, pt.format)
    d = exp.scans[scan].parameters.get('Date')
    if not d:
        raise ValueError('scan %d: no per-point times and no #D' % scan)
    st = timing.parse_date(d) - (_offset(exp, scan) or 0.0) + np.concatenate([[0.0], np.cumsum(sec)[:-1]])
    return st, st + sec / 2, 'scan %d: #D + the counts accumulated (no per-point times)' % scan


def mca_times(exp, scan, pars):
    """(start, middle) Unix seconds of an MCA scan's spectra (their ``Par``
    dicts in order), and a note. Each block's #D is read as the moment the
    spectrum was saved, after counting (the owner, 2026-11-28): start = #D − real time.
    Blocks without #D: the scan's #D plus the real times accumulated."""
    from . import timing
    real = np.array([float(p.get('Time', [0, 0, 0])[1]) if len(p.get('Time', [])) > 1 else 0.0 for p in pars])
    off = _offset(exp, scan) or 0.0
    dates = [p.get('Date') for p in pars]
    if all(dates):
        try:
            end = np.array([timing.parse_date(d) for d in dates], float) - off
            st = end - real
            return st, st + real / 2, ('scan %d: each spectrum\'s #D read as saved after counting, less its real '
                                       'time (owner, 2026-11-28; 1 s precision)' % scan)
        except ValueError:
            pass
    d = exp.scans[scan].parameters.get('Date')
    if not d:
        raise ValueError('scan %d: no #D in its spectra or its header' % scan)
    st = timing.parse_date(d) - off + np.concatenate([[0.0], np.cumsum(real)[:-1]])
    return st, st + real / 2, 'scan %d: #D + the real times accumulated (no #D per spectrum)' % scan


def _on_grid(profiles):
    """The profiles on the first one's Qxy grid (interpolated when grids
    differ): (x, Y, S) with Y, S of shape (frames, points)."""
    x = np.asarray(profiles[0][:, 0], float)
    order = np.argsort(x)
    Y, S = [], []
    for p in profiles:
        px, py, ps = (np.asarray(p[:, k], float) for k in range(3))
        if px.shape == x.shape and np.allclose(px, x):
            Y.append(py)
            S.append(ps)
        else:
            o = np.argsort(px)
            Y.append(np.interp(x, px[o], py[o], left=np.nan, right=np.nan))
            S.append(np.interp(x, px[o], ps[o], left=np.nan, right=np.nan))
    return x, np.array(Y), np.array(S), order


def follow_peaks(profiles, options=None):
    """(reference fit, per-frame fits, tracks, mean profile (N, 3)): the mean profile fitted with
    ``options`` (``peaks.FitOptions``; default Gaussians on a linear
    background, up to 3 peaks found), then each frame from the reference's
    centres. A frame's peak for a track is its fitted peak nearest the
    track's reference centre, within the larger of the two FWHMs."""
    from .fitcore import peaks
    o = options if options is not None else peaks.FitOptions()
    x, Y, S, _ = _on_grid(profiles)
    with np.errstate(all='ignore'):
        mean = np.nanmean(Y, axis=0)
        smean = np.sqrt(np.nansum(S ** 2, axis=0)) / np.maximum(np.sum(np.isfinite(Y), axis=0), 1)
    ok = np.isfinite(mean) & np.isfinite(smean)
    ref = peaks.fit(x[ok], mean[ok], np.where(smean[ok] > 0, smean[ok], np.nan) if np.all(smean[ok] > 0) else None, o)
    nf = len(profiles)
    if not ref.ok or not ref.peaks:
        return ref, [None] * nf, [], np.column_stack([x, mean, smean])
    refs = sorted(ref.peaks, key=lambda p: p.centre)
    fo = replace(o, centres=tuple(p.centre for p in refs), n_peaks=len(refs))
    tracks = [PeakTrack(p.centre, *[np.full(nf, np.nan) for _ in range(8)]) for p in refs]
    fits = []
    for i, prof in enumerate(profiles):
        px, py, ps = (np.asarray(prof[:, k], float) for k in range(3))
        good = np.isfinite(px) & np.isfinite(py)
        sig = ps[good] if np.all(ps[good] > 0) else None
        try:
            f = peaks.fit(px[good], py[good], sig, fo)
        except Exception:                            # a frame's failed fit leaves NaN, never stops the run
            fits.append(None)
            continue
        fits.append(f)
        if not f.ok:
            continue
        used = set()
        for tr, rp in zip(tracks, refs):
            best = None
            for j, p in enumerate(f.peaks):
                if j in used:
                    continue
                if abs(p.centre - rp.centre) <= max(p.fwhm, rp.fwhm) and (
                        best is None or abs(p.centre - rp.centre) < abs(f.peaks[best].centre - rp.centre)):
                    best = j
            if best is None:
                continue
            used.add(best)
            p = f.peaks[best]
            for name in ('area', 'height', 'centre', 'fwhm'):
                getattr(tr, name)[i] = getattr(p, name)
                getattr(tr, name + '_err')[i] = getattr(p, name + '_err')
    return ref, fits, tracks, np.column_stack([x, mean, smean])


LINE_HALF_KEV = 0.8        # the fit window either side of a line found by strongest_line


def strongest_line(exp, mca, channels=None):
    """The strongest fluorescence line of the MCA scans' summed spectra (keV),
    away from the elastic and Compton lines (below the beam energy less 1 keV,
    above 1 keV): where "Fit lines" starts when the user gave no line. None
    when nothing stands out (``peaks.find_peaks``). The axis is Fit lines'
    (``fluorescence.normalise_spectrum``): an eV calibration converted to keV,
    the channels numbered from the file's first."""
    from .fitcore import peaks
    from .fitcore.fluorescence import first_channel, kev_calibration
    sp = exp.spectra(mca, channels)
    total, energy, beam = None, None, []
    for scan, num, data, par in sp:
        y = np.asarray(data['Vortex'], float)
        c = kev_calibration(par.get('Calib', [0, 1, 0]))
        first = first_channel(par)
        ch = np.arange(first, first + len(y))
        e = c[0] + c[1] * ch + c[2] * ch ** 2
        if total is None:
            total, energy = y.copy(), e
        elif len(y) == len(total):
            total += y
        if par.get('Energy'):
            beam.append(float(par['Energy']))
    if total is None:
        return None
    top = (np.median(beam) if beam else energy.max()) - 1.0
    keep = (energy > 1.0) & (energy < top)
    if np.sum(keep) < 10:
        return None
    found = peaks.find_peaks(energy[keep], total[keep], np.sqrt(np.maximum(total[keep], 1.0)), max_peaks=1)
    return float(found[0]['centre']) if found else None


def line_options(energy, half=LINE_HALF_KEV):
    """Fit lines' options for a line at ``energy`` keV: one peak there, a
    quadratic background, ± ``half`` keV."""
    from .fitcore import peaks
    return peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(energy - half, energy + half),
                            centres=(energy,))


NARROWEST_LINE = 0.5       # a line narrower than this × the detector's resolution is a noise spike (#217)


def line_not_found(both):
    """Why Fit lines' reference (the summed spectra) holds no real line, or
    '' when it does: no peak, a failed fit, or a peak narrower than
    ``NARROWEST_LINE`` × the silicon detector's FWHM at its energy
    (``fluorescence.detector_fwhm``). A window only about 2.5 line widths wide
    lets the background take the line's wings and the search find a spike
    of a few channels (#217: Zn Kα in (8.4, 8.9) keV fitted 0.028 keV wide,
    against 0.19 keV). Since LSS_Reader2 #739 step 9b Fit lines sets its own
    ``refused`` only on missing input (no line in the sum, and no line energy,
    box or channel to fall back on); everywhere else it gives a number, its
    words in ``fallback``."""
    from .fitcore.fluorescence import detector_fwhm
    ref, j = both.get('ref'), both.get('j')
    if both.get('fallback') and both.get('each'):     # #407: the fallback's number at the detector's width, or
        return ''                                     # with the fallback off the unchecked fit's (#739 step 9b)
    if both.get('refused'):            # since #739 step 9b only missing input: Fit lines had nothing to fall back on
        return 'no line found: %s. Widen the window (± %g keV or more) if the line is there' % (
            both['refused'], LINE_HALF_KEV)
    if ref is None or not getattr(ref, 'ok', False) or not ref.peaks or j is None:
        return 'no line found (%s)' % (getattr(ref, 'message', '') or 'no peak in the window')
    p = ref.peaks[j]
    need = NARROWEST_LINE * detector_fwhm(p.centre)
    if not p.fwhm >= need:
        return ('no line found: the peak of the summed spectra at %.3f keV is %.3f keV wide, under half the '
                'detector\'s resolution there (%.3f keV), a spike rather than a line. Widen the window (± %g keV '
                'or more)' % (p.centre, p.fwhm, 2 * need, LINE_HALF_KEV))
    return ''


def _borrowed(exp, scan, gid_scans):
    """The header an MCA scan's dose uses: its own, filled from the nearest
    GID scan before it (or after, when none is before) for what it lacks."""
    p = dict(exp.scans[scan].parameters)
    before = [g for g in gid_scans if g < scan]
    src = (before[-1] if before else (gid_scans[0] if gid_scans else None))
    if src is not None:
        for k, v in exp.scans[src].parameters.items():
            p.setdefault(k, v)
    return p, src


def run(exp, scans, rows='mean', fit=None, mca_options=None, channels=None, monitor='Monc', errors=None,
        dose=None, beam_mm=None, line_kw=None, divide_by=None, absfac=None, monitor_gain=None, per_photon=None,
        pre=None):
    """The Dynamics tab's data for ``scans`` (module docstring): a
    ``DynamicsResult``. ``rows``: 'mean' (the run's signal rows,
    ``burn.signal_rows``; all rows when no peak stands out), None (all), or
    (first, last); ``fit``: ``peaks.FitOptions`` for the GID peaks;
    ``mca_options``: ``peaks.FitOptions`` of the MCA tab's Fit lines (its
    ``x_range`` the line's window); ``channels``: the elements summed (multi-
    element files); ``errors``: the error model; ``dose``: None, 'photons' or
    'monitor' (``lss_core.dose``), per mm² with ``beam_mm``; ``line_kw``: more
    options for ``FluorescenceResult.fit_lines`` (poisson, detector_width, ...). ``divide_by``, ``absfac`` (#921): what
    the GID frames' cuts and the MCA spectra are divided by, and their absorbers (absfac 1: kept in), as the
    reductions take them; the dose stays a count of photons from Monc."""
    from . import divisor
    _more = {} if divisor.is_default(divide_by) else {'divide_by': divide_by}
    if pre is not None:                            # #933: the whole normalisation in one object, passed on as it is
        from . import prereduce
        prereduce.of(pre, divide_by=divide_by, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon)
        _more = {'pre': pre}
    for k, v in (() if pre is not None else (('absfac', absfac), ('monitor_gain', monitor_gain),
                                              ('per_photon', per_photon))):
        if v is not None:
            _more[k] = v
    from . import burn as burnmod
    from . import dose as dosemod
    from .images import read_pilatus
    gid, mca, skipped = classify(exp, scans)
    res = DynamicsResult(sorted(int(s) for s in scans), gid, mca, skipped, 0.0)
    for n, why in skipped:
        res.notes.append('scan %d left out: %s' % (n, why))
    if not gid and not mca:
        raise ValueError('none of scans %s is a GID or MCA scan' % ', '.join(str(n) for n in res.scans))
    starts = []
    made = []                                      # #938: each reduction's provenance, joined at the end
    # ---- GID frames
    frames, t_mid, profiles, gid_dose = [], [], [], []
    if gid:
        recs = exp.frames(gid)
        by_scan = {}
        for f in recs:
            by_scan.setdefault(f.scan, []).append(f)
        gid = [n for n in gid if n in by_scan]
        for n in res.gid_scans:
            if n not in by_scan:
                res.notes.append('scan %d left out: no frames on disk' % n)
        res.gid_scans = gid
        if gid:
            last = np.shape(read_pilatus(recs[0].path))[0] - 1
            lo, hi = 0, last
            if isinstance(rows, str):
                if rows != 'mean':
                    raise ValueError("rows: 'mean', None or (first, last), not %r" % (rows,))
                found = burnmod.signal_rows(exp.mean_frame(recs, pre=pre))      # #934: its flat field
                if found is None:
                    res.notes.append('GID rows: all (no peak stands out in the mean frame of the run)')
                else:
                    lo, hi = found
                    res.notes.append('GID rows %d-%d: where the run\'s mean frame has its signal' % found)
            elif rows is not None:
                lo, hi = int(rows[0]), int(rows[1])
            res.rows = (max(int(lo), 0), min(int(hi), last))
            for n in gid:
                idx = [f.index for f in by_scan[n]]
                c = exp.cut([n], 'Pix H', res.rows, axes='Q', points={n: idx}, errors=errors, **_more)
                made.append(c.provenance)
                st, mid, note = gid_times(exp, n, idx)
                res.notes.append(note)
                starts.append(float(st[0]))
                if dose:
                    try:
                        d = exp.dose(n, idx, unit=dose, beam_mm=beam_mm)
                        gid_dose.append((d.per_point, d.to_middle, d.unit))
                    except (ValueError, KeyError) as e:
                        gid_dose.append(None)
                        res.notes.append('scan %d: dose not known (%s)' % (n, e))
                for k, p in enumerate(c.cuts):
                    frames.append((n, idx[k]))
                    t_mid.append(float(mid[k]))
                    profiles.append(np.asarray(p, float))
    # ---- MCA spectra
    spectra, s_mid, mca_dose = [], [], []
    line = xr = None
    if mca:
        flu = exp.fluorescence(mca, monitor=monitor, errors=errors, channels=channels, **_more)
        made.append(flu.provenance)
        opts = mca_options
        if opts is None:                   # #217: the strongest line, not the whole spectrum (which gave a flat 0.13)
            e = strongest_line(exp, mca, channels)
            opts = line_options(e) if e is not None else None
            res.notes.append('MCA: no line given; %s' % ('the strongest line, %.3f keV, fitted ± %g keV'
                                                          % (e, LINE_HALF_KEV) if e is not None else
                                                          'no line stands out in the summed spectra, none fitted'))
        if opts is not None:
            both = flu.fit_lines(opts, **(line_kw or {}))
            why = line_not_found(both)
            if both.get('fallback') and not why:     # #407: flagged, not refused (the note's words are the fallback's)
                if both.get('fallback_kind'):        # the fallback ran ('asked', 'centre' or 'scaled')
                    res.notes.append("MCA, the reader's fit: the fallback, the line fitted at the detector's width (%s)"
                                     % both['fallback'])
                else:                                # the fallback off (#739 step 9b): both['fallback'] already says
                    res.notes.append("MCA, the reader's fit: %s" % both['fallback'])   # the number is the unchecked fit
            if why:                        # the reader's fit says so instead of a near-zero area (#217)
                res.notes.append('MCA, the reader\'s fit: %s' % why)
                for r in flu.rows:
                    r[3] = r[4] = float('nan')
        else:
            for r in flu.rows:
                r[3:] = [float('nan')] * 4
        res.line_options = opts
        sp = exp.spectra(mca, channels)
        by = {}
        for (scan, num, data, par) in sp:
            by.setdefault(scan, []).append((num, data, par))
        for n in mca:
            items = by.get(n, [])
            if not items:
                res.notes.append('scan %d left out: no spectra in its MCA file' % n)
                continue
            st, mid, note = mca_times(exp, n, [p for _, _, p in items])
            res.notes.append(note)
            starts.append(float(st[0]))
            for (num, data, par), m in zip(items, mid):
                spectra.append((n, num))
                s_mid.append(float(m))
            if dose:
                params, src = _borrowed(exp, n, gid)
                cols = {'Monc': [float(d.get('Monc', np.nan)) for _, d, _ in items],
                        'Seconds': [float(p.get('Time', [0, 0])[1]) for _, _, p in items],
                        'L': [float(p.get('Q', [0, 0, 0])[2]) for _, _, p in items]}
                try:
                    d = dosemod.scan_dose(cols, params, unit=dose, beam_mm=beam_mm, scan=n,
                                          calibrated_foils=True if pre is None else pre.calibrated_foils)   # #934
                    mca_dose.append((d.per_point, d.to_middle, d.unit))
                    if src is not None:
                        res.notes.append('scan %d: dose with the wavelength, gain and motors of GID scan %d'
                                         % (n, src))
                except (ValueError, KeyError) as e:
                    mca_dose.append(None)
                    res.notes.append('scan %d: dose not known (%s)' % (n, e))
        rows_ = [list(r) + [float('nan')] * (7 - len(r)) for r in flu.rows]
        line = (np.array([r[3] for r in rows_], float), np.array([r[4] for r in rows_], float))
        xr = (np.array([r[5] for r in rows_], float), np.array([r[6] for r in rows_], float))
    res.t0 = min(starts) if starts else 0.0
    # time order
    og = np.argsort(np.asarray(t_mid, float), kind='stable')
    res.frames = [frames[i] for i in og]
    res.t_gid = (np.asarray(t_mid, float)[og] - res.t0) / 60.0
    res.profiles = [profiles[i] for i in og]
    om = np.argsort(np.asarray(s_mid, float), kind='stable')
    res.spectra = [spectra[i] for i in om]
    res.t_mca = (np.asarray(s_mid, float)[om] - res.t0) / 60.0
    if line is not None:
        res.line = (line[0][om], line[1][om])
        res.line_xeray = (xr[0][om], xr[1][om])
    if res.profiles:
        res.reference, res.fits, res.tracks, res.mean_profile = follow_peaks(res.profiles, fit)
        if not res.tracks:
            res.notes.append('GID: no peak found in the run\'s mean profile (%s)' % res.reference.message)
    if dose:
        _cumulative_dose(res, gid, mca, frames, spectra, og, om, gid_dose, mca_dose, dose)
    from .prereduce import Provenance
    res.provenance = Provenance.combined(made, 'Experiment.dynamics')
    return res


def _cumulative_dose(res, gid, mca, frames, spectra, og, om, gid_dose, mca_dose, unit):
    """The dose since the run began at the middle of each exposure, every
    exposure (GID frames and MCA spectra) counted in time order."""
    parts = [d for d in gid_dose + mca_dose if d is not None]
    if len(parts) != len(gid_dose) + len(mca_dose) or not parts:
        res.notes.append('dose: not known for every scan, so no dose axis')
        return
    units = {d[2] for d in parts}
    if len(units) > 1:
        res.notes.append('dose: the scans give different units (%s), so no dose axis' % ', '.join(sorted(units)))
        return
    per = list(np.concatenate([np.asarray(d[0], float) for d in gid_dose])) if gid_dose else []
    mid = list(np.concatenate([np.asarray(d[1], float) if d[1] is not None else np.asarray(d[0], float) / 2
                               for d in gid_dose])) if gid_dose else []
    per_m = list(np.concatenate([np.asarray(d[0], float) for d in mca_dose])) if mca_dose else []
    mid_m = list(np.concatenate([np.asarray(d[1], float) if d[1] is not None else np.asarray(d[0], float) / 2
                                 for d in mca_dose])) if mca_dose else []
    # every exposure in time order: (time, dose during it, dose to its middle, kind, index in its own list)
    tg = res.t_gid
    tm = res.t_mca
    ev = [(float(tg[k]), per[i], mid[i], 'g', k) for k, i in enumerate(og)]
    ev += [(float(tm[k]), per_m[i], mid_m[i], 'm', k) for k, i in enumerate(om)]
    ev.sort(key=lambda e: e[0])
    total, dg, dm = 0.0, np.full(len(tg), np.nan), np.full(len(tm), np.nan)
    for t, d, h, kind, k in ev:
        (dg if kind == 'g' else dm)[k] = total + h
        total += d
    res.dose_gid, res.dose_mca, res.dose_unit = dg, dm, units.pop()


def workbook_items(res, shape):
    """The workbook items of a run ``res`` (F115), as the main window's Save of Dynamics writes them (the workbook
    keeps at most 8 columns a result): per peak, its area and height, and its centre and FWHM (d and the coherence
    length follow from them, lss_core.gidpeaks); and the line's areas; each with the time, the dose, the scan and the
    point. ``shape``: the peak shape fitted, kept in the settings."""
    nan = np.nan
    dg = res.dose_gid if res.dose_gid is not None else np.full(len(res.frames), nan)
    dm = res.dose_mca if res.dose_mca is not None else np.full(len(res.spectra), nan)
    head = ['t_min', 'dose', 'scan', 'point']
    settings = dict(shape=shape, rows=list(res.rows) if res.rows else [],
                    line=(list(res.line_options.centres) if res.line_options is not None and res.line_options.centres
                          else []), notes='; '.join(res.notes)[:900])
    items = []
    sc = np.array([f[0] for f in res.frames], float)
    pt = np.array([f[1] for f in res.frames], float)
    gscans = sorted(res.gid_scans)
    for k, tr in enumerate(res.tracks):
        for a, b in (('area', 'height'), ('centre', 'fwhm')):
            va, ea = tr.value(a)
            vb, eb = tr.value(b)
            items.append(dict(scans=gscans, data=np.column_stack([res.t_gid, dg, sc, pt, va, ea, vb, eb]),
                              columns=head + [a, a + '_err', b, b + '_err'], settings=settings,
                              label='Dynamics (F115), peak %d at %.4g 1/A: %s and %s over time'
                                    % (k + 1, tr.ref, a, b)))
    if res.line is not None and len(res.spectra):
        ms = np.array([s_[0] for s_ in res.spectra], float)
        mp = np.array([s_[1] for s_ in res.spectra], float)
        items.append(dict(scans=sorted(res.mca_scans),
                          data=np.column_stack([res.t_mca, dm, ms, mp, res.line[0], res.line[1], res.line_xeray[0],
                                                res.line_xeray[1]]),
                          columns=head + ['line', 'line_err', 'line_xeray', 'line_xeray_err'], settings=settings,
                          label='Dynamics (F115): the fluorescence line over time'))
    return items


def recipe(scans, fit=None, mca_options=None, dose=None, errors=None, rows='mean', divide_by=None, absfac=None,
           monitor_gain=None, per_photon=None, pre=None):
    """A run's recipe, ``run = exp.dynamics(scans, ...)`` (Experiment.dynamics, which lss_core.live remakes), with the
    keywords given: ``rows`` only where it is not 'mean' (run's default), and ``errors``, the error model the run was
    made with (None, 'legacy', 'budget', a dict or an ErrorModel; lss_core.errors.as_model), as
    lss_core.errors.script_kw writes it, whenever it is given: a caller that made the run passes it, so that the
    recipe still remakes the run after run's default changes (lss_core.live: a recipe names its error model). The
    main window's Script pane keeps its own ``dynamics.run(exp, ...)`` line."""
    kw = [(k, v) for k, v in (('fit', fit), ('mca_options', mca_options), ('dose', dose)) if v is not None]
    if not (isinstance(rows, str) and rows == 'mean'):
        kw.append(('rows', None if rows is None else (int(rows[0]), int(rows[1]))))
    text = ''.join(', %s=%r' % kv for kv in kw)
    if errors is not None:
        from .errors import as_model, script_kw
        text += ', ' + script_kw(as_model(errors))
    from . import divisor                          # #921: written only away from Monc and the absorbers taken out
    if divisor.script_kw(divide_by):
        text += ', ' + divisor.script_kw(divide_by)
    for k, v in (('absfac', absfac), ('monitor_gain', monitor_gain), ('per_photon', per_photon)):
        if v is not None:
            text += ', %s=%r' % (k, v)
    if pre is not None:                            # #933: the object, where the keywords above could not say it
        text += ', pre=%r' % (pre,)
    head = 'from lss_core.fitcore.peaks import FitOptions\n' if fit is not None or mca_options is not None else ''
    return head + 'run = exp.dynamics(%r%s)' % (sorted(int(s) for s in scans), text)
