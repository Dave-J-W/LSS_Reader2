"""Settings of the GID patch (the window's "GID Patch"), in one place.

Every value here was a number written into the patch code; the defaults
are those numbers, so the patch is unchanged until a value is edited in
the GID worksheet (F61). Where each one acts:

- ``columns``: pixels summed across each frame around the direct-beam
  column (the window's H slit field); one profile per frame, placed at the
  frame's detector angle.
- ``row_min``, ``row_max``: detector rows used (β range), both included.
  ``row_max``'s default is the last row of a Pilatus 100K frame (486 of
  rows 0…486); ``GIDParams.for_detector(shape)`` gives another detector's
  last row, and ``Experiment.gid`` without ``params`` takes the frames'.
- ``qz_decimals``: frames are grouped into Qz levels by their Qz rounded
  to this many decimals (at most three levels: low, middle, high; any
  further level goes into "high").
- ``dth_decimals``: the detector angle (degrees) is rounded to this many
  decimals before frames are ordered and joined.
- ``area_correction``: divide by the illuminated footprint fraction seen
  through the slits (``calArea``); ``hard_slit_offset_mm`` is the 32 mm by
  which the sample-detector distance is shortened there with hard slits.
- ``polarisation``: divide by 1 − (sin 2θ cos β)².
- ``vjoin_kind``: interpolation of the β-integrated profiles in the
  vertical join (Qz levels); the horizontal join is linear.
- ``pinhole``: patch in pinhole geometry instead (lss_core.pinhole, F45):
  every usable column at its own 2θ; the default (owner, 2026-11-18: pinhole
  is how GID is measured); off gives the patch above exactly as before. ``pinhole_distance_mm``: S4 → detector, 0 for
  ``distance``'s (a value typed or calibrated by the worksheet's Fit wins); ``distance``: 'calibrate' (the
  default since 2026-12-06, #483: calibrated per set from single frames, the first Qz level that calibrates
  reliably, ``set_distance``; the header value where none does) or 'header' (the header value, before);
  ``response``: 'beam' (the default since 2026-12-06, #483: one profile along the beam axis shared by all
  frames, for a narrow Gaussian beam; owner, 2026-11-19), 'fit' (one factor per column, the default before)
  or 'none';
  ``arm_correction``: the g_l3 term in the vertical distance;
  ``min_frames``: 2θ bins seen by fewer frames are left out (map edges);
  ``transverse``: 2θ range of a map joined from several Qz levels,
  'intersection' (common to all, IDL) or 'union' (F62);
  ``footprint``: the usable columns' footprint window, 'exact' or 'idl'
  (P39); ``response`` 'physical' (owner, 2026-11-20): the column response
  from the geometry and the beam, with ``beam_centre_mm`` and
  ``beam_fwhm_um`` fitted unless given and ``beam_h_fwhm_mm``;
  ``apply_joins`` False: join factors fitted and reported, not applied
  (the data as collected); ``angles``: the pinhole map binned on each
  pixel's exact (2θ, β) ('exact', the default) or on the column's 2θ and
  the row's β ('per_axis', as before 2026-11-19; comparison C21);
  ``join_estimator``: the scans' and levels' factors by likelihood ('ml',
  the default since 2026-11-23, P46) or as the inverse-variance mean of the
  bins' ratios ('ivw', before; biased low when bins hold few counts);
  ``join_method``: 'chain' (the default: each scan joined to the scans
  before it on rows-summed 2θ profiles, each level to the levels below it
  on β profiles) or 'joint' (#263, an option: every (level, scan) unit's
  factor refitted at once on the map's (2θ, β) cells, by one multinomial
  likelihood; pinhole.joint_scales);
  ``unmatched_levels``: a Qz level whose rows share no β with the levels
  below it cannot be joined (nothing to fit its factor on); 'refuse' (the
  default) stops the patch, 'unscaled' (a stopgap, owner, 2026-11-26) adds
  it as collected, normalised as GIDParams.normalise says (per monitor by default), and marks the
  seam (``seam_note``; the joins table; a comment line in saved files).
"""
from dataclasses import dataclass, field, fields

from .images import PIXEL_MM, SHAPE_100K

ROW_MAX_100K = SHAPE_100K[0] - 1        # 486: the last row of a Pilatus 100K frame (487 rows as presented)


@dataclass
class GIDParams:
    columns: int = 3
    row_min: int = 15
    row_max: int = ROW_MAX_100K
    qz_decimals: int = 3
    dth_decimals: int = 3
    area_correction: bool = True
    hard_slit_offset_mm: float = 32.0
    polarisation: bool = True
    vjoin_kind: str = 'cubic'
    pinhole: bool = True
    pinhole_distance_mm: float = 0.0
    # #483 (owner, 2026-12-06, MQ-12: "yes, make response 'beam' with per-set distance calibration the default");
    # 'fit' and 'header' before. A recipe written before names neither, and remakes with them (lss_core.live)
    response: str = 'beam'
    distance: str = 'calibrate'
    arm_correction: bool = True
    min_frames: int = 2
    transverse: str = 'intersection'
    footprint: str = 'exact'          # pinhole footprint window: 'exact' (P39, D51) or 'idl' (PD_PIN_RANGE)
    beam_centre_mm: object = None     # response 'physical': beam centre on the sample along the beam (None: fitted)
    beam_fwhm_um: float = 0.0         # response 'physical': vertical FWHM (0: fitted), e.g. from a half-cut
    beam_h_fwhm_mm: float = 1.0       # response 'physical': horizontal FWHM (owner's estimate, 2026-11-19)
    apply_joins: bool = True          # False: scan and level factors fitted and reported, not applied (as collected)
    angles: str = 'exact'             # pinhole map binning: 'exact' per pixel, or 'per_axis' (before 2026-11-19; C21)
    join_estimator: str = 'ml'        # scan and level factors: 'ml' (likelihood, P46, 2026-11-23) or 'ivw' (before)
    join_method: str = 'chain'        # 'chain' (pairwise joins) or 'joint' (every scan and level refitted at once; #263)
    unmatched_levels: str = 'refuse'  # a level with no β overlap: 'refuse', or 'unscaled' (stopgap, seam marked)
    beam_levels: str = 'shared'       # response 'beam' (#500, 2026-12-07): one R(x) for the set, fitted on all its
    #                                   levels at once (pinhole.shared_beam), or 'each' level its own (#489's
    #                                   scale; before). A recipe that does not name it remakes with 'each'
    normalise: str = 'monitor'        # each frame per monitor ('monitor', as collected), × A(n) ('absorbers') or per
    #                                   incident photon ('photons'); the owner, 2026-11-29 (NORMALISE, frame_scale)
    absfac: object = None             # the absorber model for 'absorbers'/'photons': None, from each scan's energy
    gain: bool = field(default=False, repr=False)   # #921: each frame x its monitor's gain factor, S_ref/S
    calibrated_foils: bool = field(default=True, repr=False)   # #934: the calibrated foils where known (the preference)
    photons_dark: bool = field(default=True, repr=False)       # #936: per photon, Monc's dark rate subtracted
    # #937's two options (the GID page's Map box; off by default, the calibration as it was): the calibration's
    # strongest peak found per monitor alone, the frames' scale left out (absorbers, gain, per photon); and the
    # distance calibrated per Monc whatever is divided by. Each takes a setting out of the calibration's key, so a
    # switch of it reuses the calibration (15 of a switch's 17 s on NX 11).
    distance_peak_per_monitor: bool = field(default=False, repr=False)
    distance_per_monc: bool = field(default=False, repr=False)
    #                                   ('monitor' and 'absorbers'; 'photons' has it already); the Experiment layout
    #                                   sets it with the Monitors tab's gain. False: per monitor count as collected
    #                                   (the old window, and every recipe written before); shown by repr only when set

    def __repr__(self):
        """As the dataclass's own, with ``gain`` only when it is set (#921), so that the old window's recipes, which
        write the whole repr, read as they did."""
        parts = ['%s=%r' % (f.name, getattr(self, f.name)) for f in fields(self) if f.repr]
        if self.gain:
            parts.append('gain=True')
        for name in ('distance_peak_per_monitor', 'distance_per_monc'):   # #937: written only when on
            if getattr(self, name):
                parts.append('%s=True' % name)
        return '%s(%s)' % (type(self).__qualname__, ', '.join(parts))

    @classmethod
    def for_detector(cls, shape, **settings):
        """The defaults on frames of ``shape`` (rows, columns), with ``settings``
        on top: the last row used is the frames' last (486 on the Pilatus
        100K, so there the same as ``GIDParams()``)."""
        settings.setdefault('row_max', int(shape[0]) - 1)
        return cls(**settings)

    def changed(self):
        """Names of the settings that differ from the defaults."""
        d = GIDParams()
        return [f.name for f in fields(self) if getattr(self, f.name) != getattr(d, f.name)]


def reduced_chi2(x, y, yerr, fac):
    """χ²/dof of the overlap ratios y ± yerr about the fitted factor."""
    n = len(x)
    if n < 2:
        return float('nan')
    return float(sum(((yi - fac) / ei) ** 2 for yi, ei in zip(y, yerr)) / (n - 1))


# ---- the patch itself (moved from the window, 2026-11-19; one implementation
# for the window and Experiment.gid) ------------------------------------------

import numpy as np                                   # noqa: E402
from scipy.interpolate import griddata as _scipy_griddata, interp1d    # noqa: E402
from scipy.optimize import curve_fit                 # noqa: E402

LEVEL_NAMES = ['low Qz', 'middle Qz', 'high Qz'] + ['Qz level %d' % k for k in range(4, 20)]
NO_OVERLAP = 'Warning: no overlap area between two scans!'


class GIDError(Exception):
    """The patch stopped; the message is the one the window shows."""


# ---- normalisation of each frame (the owner, 2026-11-29; docs/notes/2026-11-29-owner-absorber-decisions.md) ----
# 'monitor': counts per monitor count, as the patch has always made them: no absorber factor (an audit found
#   it applied nowhere in GID Patch, docs/notes/2026-11-29-absorber-estimates-audit.md), so a map at one
#   setting has the right shape but its scale is low by A(n), and frames at different settings are combined
#   without it (absorber_note warns). The default, for now (owner).
# 'absorbers': × A(n) per frame, the absorbers taken out (lss_core.absorbers: the calibrated foils at
#   every Al energy (<= 15 keV), else 50 µm Al per unit, or GIDParams.absfac).
# 'photons': photons out per photon in: × A(n) × M/N, N the photons through the Monc chamber in the same time
#   (lss_core.flux.photon_factor, route D; its ±3.6 % bounds below 13 keV are a common scale, not in the error
#   bars). The monitor's dark rate is not subtracted (the frame's counting time is not carried; Monc's dark
#   rate is far below a beam's).
NORMALISE = ('monitor', 'absorbers', 'photons')
NORMALISE_LABELS = {'monitor': 'per monitor', 'absorbers': 'absorbers out', 'photons': 'per incident photon'}


def frame_scale(f, normalise='monitor', absfac=None, calibrated_foils=True, dark=True):
    """(scale, note): what frame ``f`` (GIDFrame) per monitor is multiplied by for ``normalise``. Raises GIDError
    when the factor needed is not known (the absorbers at that energy, or the Monc gain for 'photons').
    ``calibrated_foils`` (#934): the preference, as every absorber factor takes it (``absorbers.model_for``).
    ``dark`` (#936, ``PreReduction.photons_dark``): per photon, Monc's dark rate is subtracted at the frame's scan rate
    (``GIDFrame.rate``), as the cuts and the curves take it; False, or no rate known: not subtracted (before). The
    product of ``frame_parts``."""
    g, a, pf, note = frame_parts(f, normalise, absfac, calibrated_foils, dark)
    if normalise == 'monitor':
        return g, note
    if normalise == 'absorbers':
        return a * g, note
    return a * pf, note


def frame_parts(f, normalise='monitor', absfac=None, calibrated_foils=True, dark=True):
    """(gain, absorber factor, per-photon factor or None, note): the factors ``frame_scale`` multiplies frame ``f``
    (GIDFrame) per monitor by, which a map's provenance records (#938). 'monitor': the gain alone, the absorbers kept
    in (factor 1); 'absorbers': the gain and A(n); 'photons': A(n) and Monc's counts per incident photon, which take
    Monc's gain in (the gain 1), its dark rate subtracted as ``dark`` says. Raises GIDError as ``frame_scale``."""
    if normalise not in NORMALISE:
        raise GIDError('normalise %r: one of %s' % (normalise, ', '.join(NORMALISE)))
    g = float(getattr(f, 'gain', 1.0) or 1.0)       # #921: GIDParams.gain (1 as collected)
    gtext = '' if g == 1.0 else '; gain ×%.4g' % g
    if normalise == 'monitor':
        return g, 1.0, None, gtext[2:]
    from . import absorbers as absmod, flux
    e = absmod.energy_kev(float(f.wavelength)) if f.wavelength else None
    n = int(f.absorber or 0)
    if n:
        model, how = absmod.model_for(e, n, absfac, calibrated_foils)       # #934: the one lookup
        if model is None:
            raise GIDError('scan %s: absorber %d in, and its factor is not known (%s); give the absorber factor'
                           % (f.scan, n, how))
        a = float(absmod.attenuation(model, n))
    else:
        a, how = 1.0, 'no absorber'
    if normalise == 'absorbers':
        return g, a, None, 'absorber %d: ×%.4g (%s)%s' % (n, a, how, gtext)
    rate = getattr(f, 'rate', None) if dark else None
    pf, flags = flux.photon_factor((f.params or {}).get('MoncGain'), e, rate)
    if pf is None:
        raise GIDError('scan %s: per incident photon is not possible: %s' % (f.scan, '; '.join(flags)))
    return 1.0, a, pf, 'absorber %d: ×%.4g (%s); per photon ×%.4g (Monc at %.2f keV, %s)' % (
        n, a, how, pf, e, 'dark subtracted at %.4g counts/s' % rate if rate else 'dark not subtracted')


def pre_of(params, pre):
    """The PreReduction a map made with ``params`` (GIDParams) was normalised as (#938, its provenance), where the map's
    normalisation came from ``params`` rather than the object (a script's ``Experiment.gid`` without ``pre``):
    ``pre``'s divisor, flat field and bad-pixel pass, with ``params``' normalise, gain, absfac, calibrated foils and
    per photon's dark rate (the inverse of PreReduction.gid_params)."""
    import dataclasses
    from .prereduce import _is_one
    out = params.normalise != 'monitor' and not _is_one(params.absfac)
    by = 'photons' if params.normalise == 'photons' else ('Monc' if pre.by == 'photons' else pre.by)
    g = bool(params.gain)
    return dataclasses.replace(pre, by=by, gain=g, gain_monp=g, absorbers=out, absfac=params.absfac if out else None,
                               calibrated_foils=bool(params.calibrated_foils),
                               photons_dark=bool(getattr(params, 'photons_dark', True)))


def provenance(frames, params, pre, distance=None):
    """The lss_core.prereduce.Provenance of a map of ``frames`` (GIDFrames as the map took them) normalised by
    ``params`` (GIDParams), ``pre`` the PreReduction it was made with (#938): per frame its divisor (``monitor``) and
    ``frame_parts``, what ``frame_scale`` multiplied it by. ``distance``: how the pinhole map set its S4–detector
    distance (``pinhole_patch``'s ``join_info['distance']``; None for the legacy patch), kept in the record's
    ``results`` (``distance_results``; #969 item 24)."""
    from .prereduce import Factors, Provenance, divided_by
    rows = []
    for f in frames:
        g, a, pf, _note = frame_parts(f, params.normalise, params.absfac, params.calibrated_foils,
                                      getattr(params, 'photons_dark', True))
        rows.append(Factors(int(f.scan), None if f.point is None else int(f.point), float(f.monitor), g, pf,
                            int(f.absorber or 0), a))
    return Provenance(pre, 'pilatus', tuple(rows), 'Experiment.gid', divided_by(pre, 'pilatus'),
                      results=distance_results(distance, frames))


def distance_results(distance, frames=()):
    """What a provenance keeps of the S4–detector distance a pinhole map was made at (#969 item 24; ``distance``,
    ``patch_distance``'s dict, as ``join_info['distance']`` holds it): {'distance_mm', 'distance_error_mm',
    'distance_source'}, the value and its error as the map used them: 'calibrated' (``set_distance``'s value and
    error), 'set' (typed, or the worksheet's Fit; no error) or 'header' (each frame's header value: the distance where
    every frame's header agrees, else None; no error). {} for None (the legacy patch)."""
    if not isinstance(distance, dict):
        return {}
    source = distance.get('source')
    value, error = distance.get('distance_mm'), distance.get('error_mm')
    if source == 'header':
        heads = {float(f.pdist) for f in frames}
        value = heads.pop() if len(heads) == 1 else None
    return {'distance_mm': None if value is None else float(value),
            'distance_error_mm': None if error is None else float(error), 'distance_source': source}


def absorber_note(frames, normalise='monitor'):
    """A warning when ``frames`` mix absorber settings and are combined per monitor, without the absorber
    factor (the owner, 2026-11-29: "for now only warn on mixed settings"); '' otherwise."""
    n = sorted({int(getattr(f, 'absorber', 0) or 0) for f in frames})   # a frame without one: no absorber
    if normalise != 'monitor' or len(n) < 2:
        return ''
    return ('frames at absorber settings %s are combined per monitor, without the absorber factor (A(n) differs '
            'between them): choose "absorbers out" or "per incident photon" to take it out'
            % ', '.join(str(k) for k in n))


@dataclass
class GIDFrame:
    """One Pilatus frame as the GID patch needs it. ``data``/``error``: the
    frame's raw counts and their errors; angles in radians; ``centre``:
    (column, row) of the direct beam; ``params``: the scan's SPEC header
    values (slits, g_l1..3). A background frame subtracted in the window
    (#466) comes as ``background`` (B, the window's normalised background,
    one array for all frames), ``background_var`` (σ_B²) and
    ``background_scale`` (k: this frame's raw counts per unit of B, the
    window's factor included); the patch subtracts kB from the counts and
    adds k²σ_B² to their variance. Before #466 ``data`` held the window's
    normalised frame minus the background, binned as if it were counts."""
    data: object
    error: object
    monitor: float
    absorber: float
    scan: int
    qz: float
    alpha: float
    true_alpha: float
    dth: float
    wavelength: float
    centre: tuple
    s2d: float
    pdist: float
    sh: float
    slits: tuple            # (S1 h, S1 v as the window sums it, S4 h, S5 h)
    params: dict
    background: object = None        # #466, see above
    background_var: object = None
    background_scale: float = 0.0
    gain: float = 1.0                # #921: the frame's monitor gain factor (GIDParams.gain); 1 as collected
    rate: float = None               # #936: its scan's Monc counts per second (monitor.scan_rate), per photon's dark
    monc: float = None               # #937: its Monc count, for a distance calibrated per Monc (None: not known)
    point: int = None                # #938: the frame's point in its scan (Frame.index), for the map's provenance


@dataclass
class FrameView:
    """One GID frame as the experiment layout's Raw data shows it (Experiment.gid_views, #399 part 3): where it is
    (``scan``, ``point``, ``path``), its Det_Th (degrees), Qz, monitor and absorber, ``shape`` (rows, columns), its
    pinhole geometry (``geom``, lss_core.pinhole.FrameGeometry) at ``distance_mm`` (the header's S4–detector distance
    unless the settings give one), its usable columns ``columns`` (lowest, highest; None: none) and their 2θ range
    ``usable_two_theta`` (degrees), and the 2θ and β (degrees) the whole frame covers, at its pixels' corners."""
    scan: int
    point: int
    path: str
    dth_deg: float
    qz: float
    monitor: float
    absorber: float
    shape: tuple
    geom: object
    distance_mm: float
    columns: tuple
    usable_two_theta: tuple
    two_theta: tuple
    beta: tuple


def net_frame(f):
    """(data, error) of GIDFrame ``f`` with its background subtracted (#466): N − kB and √(σ_N² + k²σ_B²) on
    the pixels counted; masked pixels (< 0) as they are. ``f.data``/``f.error`` when it has none."""
    if f.background is None:
        return f.data, f.error
    raw = np.asarray(f.data, float)
    k = float(f.background_scale)
    vb = np.asarray(f.background_var, float) if f.background_var is not None else 0.0
    use = raw >= 0
    return (np.where(use, raw - k * np.asarray(f.background, float), raw),
            np.where(use, np.sqrt(np.asarray(f.error, float) ** 2 + k * k * vb), np.asarray(f.error, float)))


def _polynomial(x, *p):
    return sum([p[i] * x ** i for i in range(len(p))])


def _log_join(log, label, kind, x, y, yerr, fac, facerr):
    if log is not None:
        log.append(dict(label=label, kind=kind, x_from=float(np.min(x)), x_to=float(np.max(x)),
                        points=int(len(x)), factor=float(fac), error=float(facerr),
                        chi2=reduced_chi2(x, y, yerr, fac)))


def cal_area(areainfo, dth, hslit_px, hard_slit_offset_mm=32.0):
    """Footprint fraction seen through the slits at detector angle ``dth``
    (degrees): the window's ``calArea``, worked out at |dth| (#401: its corner bookkeeping holds for dth ≥ 0
    only; the footprint is symmetric across the beam, see ``pinhole.area_fraction``). ``areainfo``: S1 h,
    S1 v, S4 h, S5 h, true α, sample–detector, slit–detector."""
    s1y = areainfo[0]
    s4h = areainfo[2]
    s5h = areainfo[3]
    alpha = areainfo[4]
    s1x = areainfo[1] / np.sin(alpha)
    sam2d = areainfo[5] - hard_slit_offset_mm
    sli2s = areainfo[5] - areainfo[6]
    dth = abs(dth) * np.pi / 180.0
    if s5h > float(hslit_px) * PIXEL_MM:
        s5h = float(hslit_px) * PIXEL_MM
        sam2d = areainfo[5]
    phi = np.arcsin((s4h + s5h) / 2.0 / np.sqrt((s4h + s5h) ** 2 / 4.0 + (sam2d - sli2s) ** 2))
    dist = (s4h / 2.0 * sam2d + s5h / 2.0 * sli2s) / np.sqrt((s4h + s5h) ** 2 / 4.0 + (sam2d - sli2s) ** 2)
    seg = []
    seg.append([-s1x / 2.0, s1y / 2.0, -s1x / 2.0, -s1y / 2.0])
    seg.append([-s1x / 2.0, -s1y / 2.0, s1x / 2.0, -s1y / 2.0])
    seg.append([s1x / 2.0, -s1y / 2.0, s1x / 2.0, s1y / 2.0])
    seg.append([s1x / 2.0, s1y / 2.0, -s1x / 2.0, s1y / 2.0])
    conners = [[-s1x / 2, -s1y / 2], [s1x / 2, -s1y / 2], [s1x / 2, s1y / 2], [-s1x / 2, s1y / 2]]
    pointb = []
    pointt = []
    for i in range(4):
        if seg[i][0] == seg[i][2]:
            xtemp = seg[i][0]
            ybtemp = (xtemp * np.sin(dth - phi) - dist) / np.cos(dth - phi)
            yttemp = (xtemp * np.sin(dth + phi) + dist) / np.cos(dth + phi)
            pointb.append([xtemp, ybtemp] if ybtemp > -s1y / 2 and ybtemp < s1y / 2 else 'None')
            pointt.append([xtemp, yttemp] if yttemp > -s1y / 2 and yttemp < s1y / 2 else 'None')
        else:
            ytemp = seg[i][1]
            xbtemp = (ytemp * np.cos(dth - phi) + dist) / np.sin(dth - phi)
            xttemp = (ytemp * np.cos(dth + phi) - dist) / np.sin(dth + phi)
            pointb.append([xbtemp, ytemp] if xbtemp > -s1x / 2 and xbtemp < s1x / 2 else 'None')
            pointt.append([xttemp, ytemp] if xttemp > -s1x / 2 and xttemp < s1x / 2 else 'None')
    listb = []
    listt = []
    for i in range(4):
        if pointb[i] != 'None':
            listb.append(i)
        if pointt[i] != 'None':
            listt.append(i)
    bpop = []
    if len(listb) != 0:
        bpop = list(range(listb[0], listb[1]))
    if len(listt) != 0:
        tpop = list(range(listt[1], listt[0] + 4))
        for i in range(len(tpop)):
            bpop.append(tpop[i] - 4 if tpop[i] > 3 else tpop[i])
    bpop.sort(reverse=True)
    for i in bpop:
        conners.pop(i)
    for i in range(len(listb)):
        conners.append(pointb[listb[i]])
    for i in range(len(listt)):
        conners.append(pointt[listt[i]])
    conangle = np.array([np.arctan2(conners[i][1], conners[i][0]) for i in range(len(conners))])
    conorder = [conners[i] for i in np.argsort(conangle)]
    area = 0
    for i in range(len(conorder)):
        if i == len(conorder) - 1:
            area = area + conorder[i][0] * conorder[0][1] - conorder[i][1] * conorder[0][0]
        else:
            area = area + conorder[i][0] * conorder[i + 1][1] - conorder[i][1] * conorder[i + 1][0]
    return np.abs(area) / 2 / s1x / s1y


def sorted_scans(data):
    """Scan numbers ordered by their detector-angle range (the window's
    ``sortedScans(mtype='dth')``)."""
    if len(data) < 2:
        return list(data.keys())
    x = {k: sorted([data[k][0][0][0], data[k][-1][0][0]]) for k in data.keys()}
    return [k for k, _ in sorted(x.items(), key=lambda t: t[1])]


def hjoin(data1, data2, log=None, label='', warn=None):
    """Join two sets of profiles along 2θ (the legacy window's ``imagehjoin``, removed in #465)."""
    from interp_compat import interp2d_linear
    data1x = np.array([data1[i][0][0] for i in range(len(data1))])
    data1z = np.array([np.sum(data1[i][:, 2]) for i in range(len(data1))])
    data1zerr = np.array([np.sqrt(np.sum(data1[i][:, 3] ** 2)) for i in range(len(data1))])
    data2x = np.array([data2[i][0][0] for i in range(len(data2))])
    data2z = np.array([np.sum(data2[i][:, 2]) for i in range(len(data2))])
    data2zerr = np.array([np.sqrt(np.sum(data2[i][:, 3] ** 2)) for i in range(len(data2))])
    data1step = np.abs(data1x[0] - data1x[1])
    data2step = np.abs(data2x[0] - data2x[1])
    if data2x[0] >= data1x[-1]:
        if warn is not None:
            warn(NO_OVERLAP)
        return np.vstack((data1, data2))
    overlap2 = np.where(data2x <= data1x[-1])
    overlap1 = np.where(np.logical_and(data1x >= data2x[0], data1x <= data2x[overlap2[0][-1]]))
    f = interp1d(data2x[overlap2], data2z[overlap2], kind='linear')
    ferr = interp1d(data2x[overlap2], data2zerr[overlap2], kind='linear')
    nonzero = np.nonzero(f(data1x[overlap1]))
    overlap1z = data1z[overlap1][nonzero]
    overlap1zerr = data1zerr[overlap1][nonzero]
    overlap2z = f(data1x[overlap1])[nonzero]
    overlap2zerr = ferr(data1x[overlap1])[nonzero]
    x = data1x[overlap1][nonzero]
    y = overlap1z / overlap2z
    yerr = y * np.sqrt(((overlap1zerr / overlap1z) ** 2 + (overlap2zerr / overlap2z) ** 2))
    pfit, pcov = curve_fit(_polynomial, x, y, p0=[1], sigma=yerr)
    fac = pfit[0]
    facerr = pcov[0][0] ** 0.5
    _log_join(log, label, 'horizontal (2theta)', x, y, yerr, fac, facerr)
    for i in range(len(data2)):
        data2[i][:, 2] = data2[i][:, 2] * fac
        data2[i][:, 3] = np.sqrt(data2[i][:, 3] ** 2 * fac ** 2 + data2[i][:, 2] ** 2 * facerr ** 2 / fac ** 2)
    data = []
    for i in range(overlap1[0][0]):
        data.append(data1[i])
    if data1step <= data2step:
        data2zoverlap = np.array([np.hstack(data2[i][:, 2].T) for i in overlap2[0]]).T
        data2zerroverlap = np.array([np.hstack(data2[i][:, 3].T) for i in overlap2[0]]).T
        f2d = interp2d_linear(data2x[overlap2], data2[0][:, 1], data2zoverlap)
        f2derr = interp2d_linear(data2x[overlap2], data2[0][:, 1], data2zerroverlap)
        data3 = f2d(data1x[overlap1], data2[0][:, 1])
        data3err = f2derr(data1x[overlap1], data2[0][:, 1])
        for i in range(overlap1[0][0], overlap1[0][-1] + 1):
            data.append(np.vstack((data1[i][:, 0], data1[i][:, 1], (data1[i][:, 2] + data3[:, i - overlap1[0][0]]) / 2.0,
                                   np.sqrt(data1[i][:, 3] ** 2 + data3err[:, i - overlap1[0][0]] ** 2) / 2.0)).transpose())
    else:
        data1zoverlap = np.array([np.hstack(data1[i][:, 2].T) for i in overlap1[0]]).T
        data1zerroverlap = np.array([np.hstack(data1[i][:, 3].T) for i in overlap1[0]]).T
        f2d = interp2d_linear(data1x[overlap1], data1[0][:, 1], data1zoverlap)
        f2derr = interp2d_linear(data1x[overlap1], data1[0][:, 1], data1zerroverlap)
        data3 = f2d(data2x[overlap2], data1[0][:, 1])
        data3err = f2derr(data2x[overlap2], data1[0][:, 1])
        for i in range(overlap2[0][0], overlap2[0][-1] + 1):
            data.append(np.vstack((data2[i][:, 0], data2[i][:, 1], (data2[i][:, 2] + data3[:, i - overlap2[0][0]]) / 2.0,
                                   np.sqrt(data2[i][:, 3] ** 2 + data3err[:, i - overlap2[0][0]] ** 2) / 2.0)).transpose())
    if data1x[-1] >= data2x[-1]:
        for i in range(overlap1[0][-1] + 1, len(data1)):
            data.append(data1[i])
    else:
        for i in range(overlap2[0][-1] + 1, len(data2)):
            data.append(data2[i])
    return data


def vjoin(data1, data2, kind='cubic', log=None, label='', warn=None):
    """Join two Qz levels along β (the legacy window's ``imagevjoin``, removed in #465)."""
    from interp_compat import interp2d_linear
    data1y = data1[0][:, 1]
    data2y = data2[0][:, 1]
    if data1y[-1] < data2y[0]:
        if warn is not None:
            warn(NO_OVERLAP)
        return np.vstack((data1, data2))
    data1x = np.array([data1[i][0][0] for i in range(len(data1))])
    data2x = np.array([data2[i][0][0] for i in range(len(data2))])
    data2z = np.array([np.hstack(data2[i][:, 2]) for i in range(len(data2))]).T
    data2zerr = np.array([np.hstack(data2[i][:, 3]) for i in range(len(data2))]).T
    fdata2 = interp2d_linear(data2x, data2y, data2z)
    fdata2err = interp2d_linear(data2x, data2y, data2zerr)
    data2znew = fdata2(data1x, data2y)
    data2zerrnew = fdata2err(data1x, data2y)
    data2new = [np.vstack((data1x[0] * np.ones_like(data2y), data2y, data2znew[:, 0], data2zerrnew[:, 0])).transpose()]
    for i in range(1, len(data1x)):
        data2new.append(np.vstack((data1x[i] * np.ones_like(data2y), data2y, data2znew[:, i], data2zerrnew[:, i])).transpose())
    data2 = data2new
    overlap1 = np.where(data1y >= data2y[0])
    overlap2 = np.where(data2y <= data1y[-1])
    data1zint = np.array([np.sum([data1[i][j, 2] for i in range(len(data1))]) for j in overlap1[0]])
    data1zinterr = np.array([np.sqrt(np.sum([data1[i][j, 3] ** 2 for i in range(len(data1))])) for j in overlap1[0]])
    data2zint = np.array([np.sum([data2[i][j, 2] for i in range(len(data2))]) for j in overlap2[0]])
    data2zinterr = np.array([np.sqrt(np.sum([data2[i][j, 3] ** 2 for i in range(len(data2))])) for j in overlap2[0]])
    f = interp1d(data2y[overlap2], data2zint, kind=kind)
    ferr = interp1d(data2y[overlap2], data2zinterr, kind=kind)
    nonzero = np.nonzero(f(data1y[overlap1][:-1]))
    overlap1z = data1zint[:-1][nonzero]
    overlap1zerr = data1zinterr[:-1][nonzero]
    overlap2z = f(data1y[overlap1][:-1])[nonzero]
    overlap2zerr = ferr(data1y[overlap1][:-1])[nonzero]
    x = data1y[overlap1][:-1][nonzero]
    y = overlap1z / overlap2z
    yerr = y * np.sqrt(((overlap1zerr / overlap1z) ** 2 + (overlap2zerr / overlap2z) ** 2))
    pfit, pcov = curve_fit(_polynomial, x, y, p0=[1], sigma=yerr)
    fac = pfit[0]
    facerr = pcov[0][0] ** 0.5
    _log_join(log, label, 'vertical (beta)', x, y, yerr, fac, facerr)
    for i in range(len(data2)):
        data2[i][:, 2] = data2[i][:, 2] * fac
        data2[i][:, 3] = np.sqrt(data2[i][:, 3] ** 2 * fac ** 2 + data2[i][:, 2] ** 2 * facerr ** 2 / fac ** 2)
    data2zoverlap = np.array([np.hstack(data2[i][:, 2][:overlap2[0][-1] + 1].T) for i in range(len(data2))]).T
    data2zerroverlap = np.array([np.hstack(data2[i][:, 3][:overlap2[0][-1] + 1].T) for i in range(len(data2))]).T
    f2d = interp2d_linear(data1x, data2y[overlap2], data2zoverlap)
    f2derr = interp2d_linear(data1x, data2y[overlap2], data2zerroverlap)
    data3 = f2d(data1x, data1y[overlap1][:-1])
    data3err = f2derr(data1x, data1y[overlap1][:-1])
    data1z = np.array([np.hstack(data1[i][:, 2]) for i in range(len(data1))])
    data1zerr = np.array([np.hstack(data1[i][:, 3]) for i in range(len(data1))])
    data2z = np.array([np.hstack(data2[i][:, 2]) for i in range(len(data2))])
    data2zerr = np.array([np.hstack(data2[i][:, 3]) for i in range(len(data2))])
    data = [np.vstack((data1y[0] * np.ones_like(data1x), data1x, data1z[:, 0], data1zerr[:, 0])).transpose()]
    for i in range(1, overlap1[0][0]):
        data.append(np.vstack((data1y[i] * np.ones_like(data1x), data1x, data1z[:, i], data1zerr[:, i])).transpose())
    for i in range(overlap1[0][0], overlap1[0][-1]):
        data.append(np.vstack((data1y[i] * np.ones_like(data1x), data1x, (data1z[:, i] + data3.T[:, i - overlap1[0][0]]) / 2.0,
                               np.sqrt(data1zerr[:, i] ** 2 + data3err.T[:, i - overlap1[0][0]] ** 2) / 2.0)).transpose())
    for i in range(overlap2[0][-1], len(data2[0])):
        data.append(np.vstack((data2y[i] * np.ones_like(data1x), data1x, data2z[:, i], data2zerr[:, i])).transpose())
    dataz = np.array([np.hstack(data[i][:, 2]) for i in range(len(data))])
    datazerr = np.array([np.hstack(data[i][:, 3]) for i in range(len(data))])
    datay = np.array([data[i][0][0] for i in range(len(data))])
    datanew = [np.vstack((data1x[0] * np.ones_like(datay), datay, dataz[:, 0], datazerr[:, 0])).transpose()]
    for i in range(1, len(data1x)):
        datanew.append(np.vstack((data1x[i] * np.ones_like(datay), datay, dataz[:, i], datazerr[:, i])).transpose())
    return datanew


def legacy_patch(frames, params, det, log=None, warn=None):
    """The window's "GID Patch" with the pinhole box off: ``params.columns``
    summed around the direct beam per frame, one profile per frame at its
    detector angle, area and polarisation corrections, scans joined along 2θ
    per Qz level and levels along β. ``det``: a TwoDDetector (its error
    model applies). Returns (patch, levels); patch is the list of [2θ, β,
    I, σ] columns the map is made from. Raises GIDError with the window's
    message where it would stop."""
    gp = params
    hslit = float(gp.columns)
    dic = [{}, {}, {}]
    areainfo = {}
    averagemonc = {}
    qzfmt = '.%df' % gp.qz_decimals
    qztol = 10.0 ** -gp.qz_decimals
    qz = np.sort(list(set([float(format(f.qz, qzfmt)) for f in frames])))
    for f in frames:
        averagemonc.setdefault(f.scan, []).append(f.monitor)
    for f in frames:
        xc, yc = f.centre
        left, right = xc - (hslit - 1) / 2, xc + (hslit - 1) / 2
        scale = frame_scale(f, gp.normalise, gp.absfac, gp.calibrated_foils, getattr(gp, 'photons_dark', True))[0]
        data, error = net_frame(f)                                   # #466: a background subtracted
        det.plotHint({0: data}, {0: error}, absnum=[f.absorber], cen=[xc, yc], hroi=[left, right],
                     vroi=[gp.row_min, gp.row_max], ax_type='Angles', wavelength=[f.wavelength], s2d_dist=[f.s2d],
                     sh=[f.sh], alpha=f.alpha, truealpha=f.true_alpha, mon=[f.monitor],
                     gain=None if scale == 1.0 else [scale])
        h = det.hintData
        ckey = f.scan
        if ckey not in areainfo:
            areainfo[ckey] = [f.slits[0], f.slits[1], f.slits[2], f.slits[3], f.true_alpha, f.s2d, f.pdist]
        dth = float(format(f.dth * 180 / np.pi, '.%df' % gp.dth_decimals)) ** np.ones_like(h[:, 0])
        m = np.average(averagemonc[ckey])
        if np.abs(f.qz - qz[0]) < qztol:
            k = 0
        elif np.abs(f.qz - qz[1]) < qztol:
            k = 1
        else:
            k = 2
        # every frame back to counts with its scan's mean monitor; the first
        # frame of each high-Qz scan was left per monitor, ~1/M of its
        # neighbours (P36, fixed 2026-11-23)
        dic[k].setdefault(ckey, []).append(np.vstack((dth, h[:, 0], h[:, 1] * m, h[:, 2] * m)).transpose())
    keys = [sorted_scans(d) for d in dic]
    levels = []
    for name, ks, d in zip(LEVEL_NAMES, keys, dic):
        for s in ks:
            for p in d[s]:
                areacorr = cal_area(areainfo[s], p[:, 0][0], hslit, gp.hard_slit_offset_mm) if gp.area_correction else 1.0
                pol = (1 - (np.sin(p[:, 0] * np.pi / 180) * np.cos(p[:, 1] * np.pi / 180)) ** 2) if gp.polarisation else 1.0
                p[:, 2] = p[:, 2] / areacorr / pol
                p[:, 3] = p[:, 3] / areacorr / pol
        if len(ks):
            levels.append((name, list(ks), sum(len(d[s]) for s in ks),
                           min(p[0, 0] for s in ks for p in d[s]), max(p[0, 0] for s in ks for p in d[s])))
    joined = []
    for k, name in enumerate(LEVEL_NAMES[:3]):
        ks, d = keys[k], dic[k]
        if len(ks) > 1:
            try:
                data = hjoin(d[ks[0]], d[ks[1]], log, name, warn)
                for i in range(2, len(ks)):
                    data = hjoin(data, d[ks[i]], log, name, warn)
            except Exception:
                raise GIDError('Warning: One or more of selected scans do not have enough points for the horizontal patching!')
        elif len(ks) == 1:
            # a level's one scan is its own (P37, fixed 2026-11-23: the high
            # level took the middle level's first key, a KeyError or the
            # wrong data unless the same scan had frames at both levels)
            data = d[ks[0]]
        elif k == 0:
            data = d[ks[0]]                  # no frame at all: IndexError, as the window
        else:
            data = []
        joined.append(data)
    patch = joined[0]
    for data, label in ((joined[1], 'low + middle Qz'), (joined[2], '+ high Qz')):
        if len(data) != 0:
            try:
                patch = vjoin(patch, data, gp.vjoin_kind, log, label, warn)
            except Exception:
                raise GIDError('Warning: One or more of selected scans do not have enough points for the vertical patching!')
    return patch, levels


def pinhole_frames(frames, params):
    """lss_core.pinhole frames for ``frames``, grouped by Qz level."""
    from . import pinhole
    gp = params
    qzfmt = '.%df' % gp.qz_decimals
    groups = {}
    for f in frames:
        groups.setdefault(float(format(f.qz, qzfmt)), []).append(f)
    out = []
    for qz in sorted(groups):
        level = []
        for f in groups[qz]:
            p = f.params
            dp = gp.pinhole_distance_mm or float(f.pdist)
            g = pinhole.FrameGeometry(dth=float(f.dth), alpha=float(f.true_alpha),
                                      beta0=float(np.arcsin(2 * np.sin(f.alpha) - np.sin(f.true_alpha))),
                                      c0=float(f.centre[0]), r0=float(f.centre[1]), d_sample=float(f.s2d),
                                      d_pinhole=dp, g_l3=float(p.get('g_l3', 0.0)) if gp.arm_correction else 0.0,
                                      wavelength=float(f.wavelength))
            areainfo = (p['S1L'] + p['S1R'], p['S1T'] + p['S1B'], p['S4L'] + p['S4R'], float(f.true_alpha),
                        float(f.s2d), dp)
            scale = frame_scale(f, gp.normalise, gp.absfac, gp.calibrated_foils,   # 1 per monitor (the default)
                                getattr(gp, 'photons_dark', True))[0]
            level.append(pinhole.PinholeFrame(np.asarray(f.data, float), float(f.monitor), g, areainfo,
                                              (p['S5L'], p['S5R']), p.get('g_l2', 0.0) - p.get('g_l1', 0.0), int(f.scan),
                                              footprint=gp.footprint, scale=scale, background=f.background,
                                              background_var=f.background_var,
                                              background_scale=float(f.background_scale)))
        out.append(level)
    return out


DISTANCES = ('calibrate', 'header')
DISTANCE_WORDS = {'calibrate': 'calibrated per set (header where it cannot be)', 'header': 'the header value'}
# what a recipe written before #483 (2026-12-06) meant by naming neither setting (lss_core.live.remake)
BEFORE_483 = {'response': 'fit', 'distance': 'header'}
# and one written before #500 (2026-12-07) by not naming beam_levels: each level its own light
BEFORE_500 = {'beam_levels': 'each'}
_DISTANCE_CACHE, _DISTANCE_CACHE_SIZE = {}, 16
_DISTANCE_LOCK = None


def script_settings(gp, shape):
    """The names a GID recipe must give for the settings ``gp`` on frames of ``shape``: those that differ from
    GIDParams()'s, or the last row alone when only it differs from what exp.gid takes without params (the frames'
    last row: the 100K's 486 typed on a larger detector); for a pinhole map also the settings whose defaults #483
    and #500 changed, always named so that a recipe of today remakes as it was made (moved from the main window's
    gidScriptSettings)."""
    changed = gp.changed()
    if not changed and gp != GIDParams.for_detector(shape):
        changed = ['row_max']
    if gp.pinhole:
        changed += [k for k in list(BEFORE_483) + list(BEFORE_500) if k not in changed]
    return changed


def script(scans, axes, gp, shape, relax=False, points=None, more=(), more_head='', name='result'):
    """The lss_core call that remakes a GID map (moved from the main window's gidScript, #145): ``exp.gid(scans,
    axes=..., params=GIDParams(...), relax=True, points={...}, <more>)`` and ``gid.save(name)``. ``gp`` the settings
    on frames of ``shape`` (``script_settings`` names them); ``points`` {scan: frames} where not every frame was
    used; ``more`` further keywords as text (the window's background frames, error model, typed direct beam, bad
    pixels), ``more_head`` the import lines they need."""
    kw = ['axes=%r' % axes]
    changed = script_settings(gp, shape)
    head = ''
    if changed:
        head = 'from lss_core.gid import GIDParams\n'
        kw.append('params=GIDParams(%s)' % ', '.join('%s=%r' % (k, getattr(gp, k)) for k in changed))
    if relax:
        kw.append('relax=True')
    if points:
        kw.append('points=%r' % points)
    kw += list(more)
    return more_head + head + 'gid = exp.gid(%r, %s)\ngid.save(%r)' % (list(scans), ', '.join(kw), name)


def cut_script(map_recipe, direction, lo, hi, fit=None):
    """A GID cut's recipe: the map's (``script``) and ``cut = gid.cut(direction, (lo, hi))`` (#145); with ``fit`` (a
    FitOptions) the cut's peak fits after it, ``fits = gid.fit_cut(...)`` (#503), which lss_core.live remakes with
    their centres' S4–detector distance σ (moved from the main window's saveCutsToWorkbook)."""
    gidcut = '%r, (%r, %r)' % (direction, lo, hi)
    recipe = map_recipe + '\ncut = gid.cut(%s)' % gidcut
    if fit is not None:
        recipe = 'from lss_core.fitcore import peaks\n' + recipe + '\nfits = gid.fit_cut(%s, peaks.%r)' % (gidcut, fit)
    return recipe


def cut_item(scans, direction, range_text, data, axes='Q', fits=None, distance=None, label='GID cut'):
    """The workbook item of a GID cut (kind 'gid cut'), as the main window's Save writes it (moved from its
    saveCutsToWorkbook): label '<label>, <direction> <range>', columns '<Q> x', I, dI, the settings it was made
    with, its peak fits (``fits``, GIDResult.fit_cut's) and their centres' S4–detector distance σ (``distance``,
    GIDResult.cut_distance_errors'; kept only where some peak has one, #503). The recipe is the caller's."""
    it = dict(scans=list(scans), data=np.asarray(data, float), columns=[direction.split()[0] + ' x', 'I', 'dI'],
              label='%s, %s %s' % (label, direction, range_text),
              settings=dict(direction=direction, range=range_text, axes=axes),
              fits=[(label, fits)] if fits is not None else [])
    if fits is not None and distance and any(v is not None for row in distance if row is not None for v in row):
        it['fit_distance'] = {label: distance}
    return it


def _plain(v):
    """``v`` with NumPy scalars as Python numbers, in tuples and lists too: their repr is the value's, whichever made
    it (the window's frames carry ``np.float64(…)``, the scripting API's plain floats, #439)."""
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, (tuple, list)):
        return tuple(_plain(x) for x in v)
    return v


def _distance_key(frames, params):
    """What a set's calibration depends on: each frame's counts, background and geometry, its gain and its scale
    (what the frame per monitor is multiplied by, ``frame_scale``, which ``strongest_peak`` weighs the frames by: left
    out until #937, so a calibration made with one absorber model was given for another), and the settings that
    make the levels' frames (``pinhole_frames``) and the rows the light is fitted on; a hash of the arrays, so
    that an edited frame is calibrated again. Numbers by value (``_plain``), so that the same set read by the
    window and by the scripting API has one key."""
    import hashlib
    h = hashlib.sha1()
    per_monitor = bool(getattr(params, 'distance_peak_per_monitor', False))
    for f in calibration_frames(frames, params):
        for a in (f.data, f.background, f.background_var):
            if a is not None:
                h.update(np.ascontiguousarray(a, dtype=float).tobytes())
        # the scale only where the strongest peak reads it (#937: not with the peak found per monitor alone)
        scale, gain = (1.0, 1.0) if per_monitor else (
            frame_scale(f, params.normalise, params.absfac, params.calibrated_foils,
                        getattr(params, 'photons_dark', True))[0], f.gain)          # #936: per photon's dark too
        h.update(repr(_plain((f.monitor, f.absorber, f.scan, f.qz, f.alpha, f.true_alpha, f.dth, f.wavelength,
                              f.centre, f.s2d, f.pdist, f.background_scale, gain, scale))
                      + tuple(sorted((k, repr(_plain(v))) for k, v in f.params.items()))).encode())
    p = params
    h.update(repr((p.qz_decimals, p.arm_correction, 'per monitor' if per_monitor else p.normalise,
                   'per monitor' if per_monitor else repr(p.absfac), p.footprint, p.row_min,
                   p.row_max)).encode())                        # the rows the light is fitted on
    return h.hexdigest()


def calibration_frames(frames, params):
    """The frames the distance is calibrated on (#937, the GID page's two options, both off by default): with
    ``distance_per_monc`` each frame's monitor is its Monc count (``GIDFrame.monc``, where known), whatever the map
    divides by, since the distance is geometry; else the frames as they are."""
    if not getattr(params, 'distance_per_monc', False):
        return frames
    import dataclasses
    return [dataclasses.replace(f, monitor=float(f.monc)) if f.monc else f for f in frames]


def calibration_levels(byqz, params):
    """``pinhole_frames``' levels as the strongest peak reads them for the calibration (#937): with
    ``distance_peak_per_monitor`` each frame's scale is 1, the peak found per monitor alone (``level_light`` and
    the single frames' fits already leave the scale out); else the levels as they are."""
    if not getattr(params, 'distance_peak_per_monitor', False):
        return byqz
    import dataclasses
    return [[dataclasses.replace(f, scale=1.0) for f in level] for level in byqz]


REFIT_LIGHT_MM = 0.5   # a calibration this far from the header fits the light again at the calibrated distance


def _level_at(level, d_mm):
    """The level's frames with the S4–detector distance ``d_mm`` in their geometry and footprint inputs, as
    ``pinhole_frames`` makes them at that distance."""
    import dataclasses
    return [dataclasses.replace(f, geom=dataclasses.replace(f.geom, d_pinhole=float(d_mm)),
                                areainfo=tuple(f.areainfo[:5]) + (float(d_mm),)) for f in level]


def calibrate_level(level, params=None, peak_deg=None, with_light=False):
    """``pinhole.calibrate_distance`` on one Qz level (``pinhole_frames``' frames at the header value), with the
    light each column received divided out of the single frames (#483: ``pinhole.level_light``, the response
    'beam' fitted on the level, rows ``params``' row_min..row_max). The light is fitted at the header distance;
    where the calibration lands more than ``REFIT_LIGHT_MM`` from it, the light is fitted again at the calibrated
    distance and the frames calibrated with that (once: the review of #483 found the coverage of the error
    0.4 with the header 5 mm short and 0.9 with it right, from a light fitted on a blurred S(2θ)). On a synthetic
    NX-like beam the frames as they are calibrate 3 mm short whatever the header, with errors of 0.2-0.4 mm, and
    the light divided out finds the true distance; with uniform light both find it (docs/studies/
    gid_defaults_483, C125). Where the level gives no beam profile, the frames as they are (the result's
    ``light`` False). The set's calibration (``set_distance``) and the window's Fit both call this.
    ``peak_deg``: the peak to calibrate on (None: the strongest, ``pinhole.calibrate_distance``);
    ``with_light``: return (the calibration, the light divided out or None), for the GID method survey."""
    from . import pinhole
    gp = params or GIDParams()
    rows = (gp.row_min, min(gp.row_max, level[0].counts.shape[0] - 1))

    def light_of(lv):
        try:
            return pinhole.level_light(lv, *rows)
        except (ValueError, IndexError, ZeroDivisionError):
            return None
    light = light_of(level)
    c = pinhole.calibrate_distance(level, peak_deg=peak_deg, light=light)
    if light is not None and c.reliable and abs(c.distance_mm - c.header_mm) > REFIT_LIGHT_MM:
        again = light_of(_level_at(level, c.distance_mm))
        if again is not None:
            c2 = pinhole.calibrate_distance(level, peak_deg=peak_deg, light=again)
            if c2.reliable:
                c, light = c2, again
    return (c, light) if with_light else c


def measured_frames(frames):
    """The frames as measured: a background frame left out (#467), as the response is fitted. The distance is
    calibrated on these, so that a background frame (one with its own peaks, or a scale off in its last bits)
    leaves the set's distance, and so the bins each level keeps, as they are without it."""
    import dataclasses
    return [dataclasses.replace(f, background=None, background_var=None, background_scale=0.0)
            if f.background is not None else f for f in frames]


def set_distance(byqz, params=None):
    """The S4–detector distance of a set (#483; the owner, 2026-12-06): calibrated from single frames
    (``calibrate_level``: the light each column received divided out) on the first Qz level that calibrates
    reliably, as the GID method survey took it (``docs/studies/gid_method_survey``, C60, measured before #483
    with the frames as they are: reliable on 30 % of levels; at the calibrated distance the single frames agree
    better and the patched peak's centre agrees with them within 2σ in 91 % of sets, against 65 % at the header
    value). ``byqz``: ``pinhole_frames``' levels at the header value; ``params``: the rows the light is fitted
    on. Returns a dict: ``source`` 'calibrated' or 'header', ``distance_mm`` (None for the header),
    ``error_mm``, ``header_mm``, ``level`` (the level's name), ``frames``, ``chi2_dof`` and ``light`` (divided
    out or not) of the calibration, ``tried`` [(level, why not)], and ``calibration``: the level's
    ``pinhole.DistanceCalibration`` (the first level's that gave one where none is reliable; None where none
    did)."""
    header = float(byqz[0][0].geom.d_pinhole) if byqz and byqz[0] else float('nan')
    tried, first = [], None
    for k, level in enumerate(byqz):
        name = LEVEL_NAMES[k]
        try:
            c = calibrate_level(level, params)
        except (ValueError, IndexError) as e:
            tried.append((name, str(e)))
            continue
        if c.reliable:
            return dict(source='calibrated', distance_mm=float(c.distance_mm), error_mm=float(c.error_mm),
                        header_mm=float(c.header_mm), level=name, frames=int(c.frames), chi2_dof=float(c.chi2_dof),
                        light=bool(c.light), tried=tried, calibration=c)
        tried.append((name, c.why))
        first = first or (name, c)
    return dict(source='header', distance_mm=None, error_mm=None, header_mm=header,
                level=first[0] if first else None, frames=0, chi2_dof=None, light=False, tried=tried,
                calibration=first[1] if first else None)


def calibrate_frames(frames, params):
    """``set_distance`` on a set's frames as the patch calibrates them (``patch_distance`` with ``distance``
    'calibrate' and no distance typed: the background left out, ``params`` as the patch takes them, the levels
    walked, the result kept for the patch): the worksheet's Fit calls this, so that Fit and the default agree."""
    import dataclasses
    return patch_distance(frames, dataclasses.replace(params, distance='calibrate', pinhole_distance_mm=0.0))[1]


def patch_distance(frames, params, byqz=None):
    """(distance in mm to patch at, or 0.0 for each frame's header value; how it was set, a dict as
    ``set_distance``'s with ``source`` 'set' for a distance typed or calibrated by the worksheet's Fit, 'header'
    for ``distance`` 'header', else ``set_distance``'s). The calibration is kept for the last sets patched
    (``_DISTANCE_CACHE``), so that the window's live re-patches pay it once per selection."""
    global _DISTANCE_LOCK
    import threading
    gp = params
    if gp.distance not in DISTANCES:
        raise GIDError("distance %r: use %s" % (gp.distance, ' or '.join("'%s'" % d for d in DISTANCES)))
    if gp.pinhole_distance_mm:
        return float(gp.pinhole_distance_mm), dict(source='set', distance_mm=float(gp.pinhole_distance_mm),
                                                   error_mm=None, header_mm=float(frames[0].pdist), level=None,
                                                   frames=0, chi2_dof=None, light=False, tried=[],
                                                   calibration=None)
    if gp.distance == 'header':
        return 0.0, dict(source='header', distance_mm=None, error_mm=None, header_mm=float(frames[0].pdist),
                         level=None, frames=0, chi2_dof=None, light=False, calibration=None,
                         tried=[('every level', "the setting 'header'")])
    if _DISTANCE_LOCK is None:
        _DISTANCE_LOCK = threading.Lock()
    measured = measured_frames(frames)       # the counts as measured, as the response is fitted (#467)
    if any(f is not g for f, g in zip(frames, measured)):
        byqz = None
    key = _distance_key(measured, gp)
    with _DISTANCE_LOCK:
        got = _DISTANCE_CACHE.get(key)
    if got is None:
        calibrated = calibration_frames(measured, gp)          # #937: per Monc, where the setting asks
        if calibrated is not measured:
            byqz = None
        got = set_distance(calibration_levels(byqz if byqz is not None else pinhole_frames(calibrated, gp), gp), gp)
        with _DISTANCE_LOCK:
            if len(_DISTANCE_CACHE) >= _DISTANCE_CACHE_SIZE:
                _DISTANCE_CACHE.pop(next(iter(_DISTANCE_CACHE)))
            _DISTANCE_CACHE[key] = got
    got = dict(got, tried=list(got['tried']))
    return (got['distance_mm'] or 0.0), got


def pinhole_patch(frames, params, log=None, progress=None, workers=None):
    """GID patch in pinhole geometry (F45, F62; lss_core.pinhole). Returns
    (patch, levels, level_info, join_info). ``progress`` (#303, the window
    patches in the background): called as ``progress('level', k, n)`` as
    levels are mapped (k counts the levels finished, 0 to n-1), ``progress('joined', n, n)`` once the levels are
    joined; without it nothing changes. The Qz levels are mapped on threads (#398;
    ``workers``, else ``LSS_READER_WORKERS`` or the CPU count, see lss_core.progress); the result, the log and
    the error raised do not depend on the number of workers (the log lists the levels in order, and the
    error is that of the first level that cannot be mapped). The S4–detector distance (#483): ``patch_distance``,
    the set's calibrated distance by default; how it was set is ``join_info['distance']``, and how far each
    bin moves in 2θ per mm of it ``join_info['two_theta_per_mm']`` (#498, ``centre_distance_error``)."""
    import dataclasses
    from . import pinhole
    from .progress import parallel_map
    import threading
    gp = params
    if gp.beam_levels not in ('each', 'shared'):
        raise GIDError("beam_levels: 'each' or 'shared', not %r" % (gp.beam_levels,))
    byqz = pinhole_frames(frames, params)
    if len(byqz) > len(LEVEL_NAMES):
        raise GIDError('The selected frames lie at %d Qz levels; a GID patch takes at most %d (the frames of '
                       'detector-angle scans at a few Qz), not one frame per Qz as in a reflectivity scan.'
                       % (len(byqz), len(LEVEL_NAMES)))
    d_mm, distance = patch_distance(frames, gp, byqz)
    if d_mm and not gp.pinhole_distance_mm:            # the set's calibrated distance, for every frame
        gp = dataclasses.replace(gp, pinhole_distance_mm=d_mm)
        byqz = pinhole_frames(frames, gp)
    edges = pinhole.shared_edges([f for level in byqz for f in level])
    # #489: with the response 'beam', every level's R(x) after the first matched to the first level's over the
    # stretch of the beam axis all of them light, so that the join between levels sees one scale of the light,
    # not the mean light over each level's own stretch; the first level's map is as it is on its own
    # #500: one light for the set, fitted on all its levels at once; then no level's light is matched to another's
    light = None
    if gp.response == 'beam' and gp.beam_levels == 'shared':
        try:
            light = pinhole.shared_beam(byqz, gp.row_min, gp.row_max, edges, gp.area_correction, gp.polarisation,
                                        gp.angles)
        except ValueError as e:
            raise GIDError('One light for the set (beam_levels \'shared\') could not be fitted: %s.' % e)
    stretch = pinhole.common_beam_stretch(byqz) if gp.response == 'beam' and light is None else None
    norm = [None]
    infos, level_info, levels = [], [], []
    log = [] if log is None else log
    lock, finished = threading.Lock(), [0]

    def map_level(k):
        level, own = byqz[k], []
        scans = sorted(set(int(f.scan) for f in level))
        try:
            try:
                res = pinhole.level_map(level, gp.row_min, gp.row_max, response=gp.response,
                                        area=gp.area_correction, pol=gp.polarisation, log=own,
                                        min_frames=gp.min_frames, edges=edges,
                                        beam_centre_mm=gp.beam_centre_mm, beam_fwhm_um=gp.beam_fwhm_um or None,
                                        beam_h_fwhm_mm=gp.beam_h_fwhm_mm, apply_joins=gp.apply_joins,
                                        angles=gp.angles, join_estimator=gp.join_estimator,
                                        beam_norm=norm[0] if k else None, beam_light=light)
            except ValueError as e:
                raise GIDError('The %s level (scans %s) could not be mapped: %s.' % (LEVEL_NAMES[k], scans, e))
            if np.size(res[0]) == 0:
                # a level with no column seen by min_frames frames (one frame per Qz: a reflectivity
                # scan) used to fail on tt.min() with a numpy error (the GUI manager's sweep, 2026-11-24)
                raise GIDError('The %s level (%d frame%s, scans %s) has no detector column seen by %d frames or '
                               'more: nothing to patch. A GID patch needs several frames of a detector-angle scan '
                               'at each Qz; reflectivity frames (one per Qz) cannot be patched.'
                               % (LEVEL_NAMES[k], len(level), '' if len(level) == 1 else 's', scans, gp.min_frames))
            out = (res, scans, own, None)
        except GIDError as e:
            out = (None, scans, own, e)
        if progress is not None and out[3] is None:
            with lock:                                # as levels finish: k counts up whichever finishes first
                progress('level', finished[0], len(byqz))
                finished[0] += 1
        return out

    if stretch is None:
        mapped = parallel_map(map_level, range(len(byqz)), workers=workers)
    else:                                             # the first level's light first: the others match it
        first = map_level(0)
        shared = pinhole.shared_light((first[0][4].get('beam') if first[0] else None), stretch)
        norm[0] = None if shared is None else (stretch[0], stretch[1], shared)
        mapped = [first] + list(parallel_map(map_level, range(1, len(byqz)), workers=workers))
    for k, (res, scans, own, err) in enumerate(mapped):
        log.extend(own)
        if err is not None:
            raise err
        tt, beta, I, S, info = res
        for e in (log if k == 0 else own):
            e.setdefault('label', LEVEL_NAMES[k])
        level_info.append(dict(level=LEVEL_NAMES[k], **info))
        infos.append(info)
        levels.append((LEVEL_NAMES[k], scans, len(byqz[k]), float(tt.min()), float(tt.max())))
    try:
        tt, beta, I, S, jinfo = pinhole.join_levels(infos, transverse=gp.transverse, log=log,
                                                    labels=[LEVEL_NAMES[k] for k in range(len(byqz))],
                                                    apply=gp.apply_joins, estimator=gp.join_estimator,
                                                    unmatched=gp.unmatched_levels, method=gp.join_method)
    except ValueError as e:
        hint = ''
        if 'does not overlap in beta' in str(e) and gp.unmatched_levels == 'refuse':
            hint = (' The setting "Join levels without overlap (unscaled)" adds such a level as collected, with '
                    'its seam marked; its scale is then not checked against the level below.')
        raise GIDError('The Qz levels could not be joined: %s.%s' % (e, hint))
    patch = [np.vstack((np.full(len(beta), t), beta, I[b], S[b])).T for b, t in enumerate(tt)]
    jinfo['distance'] = {k: v for k, v in distance.items() if k != 'calibration'}   # plain values only
    jinfo['beam_norm'] = None if norm[0] is None else dict(stretch_mm=(float(norm[0][0]), float(norm[0][1])),
                                                           first_level_mean=float(norm[0][2]))   # #489
    jinfo['beam_levels'] = (gp.beam_levels if light is not None else 'each') if gp.response == 'beam' else None   # #500
    if progress is not None:
        progress('joined', len(byqz), len(byqz))
    return patch, levels, level_info, jinfo


def distance_per_mm(join_info, two_theta_deg):
    """∂2θ/∂D at ``two_theta_deg`` (degrees per mm of S4–detector distance, #498): how far a feature of a pinhole
    patch at that 2θ moves when the distance the map was made at is 1 mm longer, interpolated linearly between
    the patch's bins (``pinhole.cell_offsets``; outside them the nearest bin's). None for a map without it (the
    legacy patch, one made before #498)."""
    d = (join_info or {}).get('two_theta_per_mm')
    if not d or len(d['two_theta_deg']) == 0:
        return None
    return np.interp(two_theta_deg, d['two_theta_deg'], d['per_mm'])


def centre_distance_error(join_info, centre, axes='Angles', alpha=None, wavelength=None, beta_deg=0.0,
                          error_mm=None):
    """The σ an in-plane centre fitted on a pinhole patch takes from the S4–detector distance's error (#498):
    |∂2θ/∂D|·σ_D. The map is made at one distance, and its cells' σ leave that distance's error out
    (``error_budget.GID_NOT_IN_SIGMA``): every feature moves together when the distance is off, so this is no
    error of a cell, but it is one of a fitted centre (add it to the fit's σ in quadrature: they are
    independent). ``centre``: 2θ in degrees (``axes`` 'Angles'), or Qxy in 1/Å ('Q') at exit angle ``beta_deg``,
    incidence ``alpha`` (rad) and ``wavelength`` (Å), as ``products`` maps it; then σ in 1/Å. σ_D:
    ``error_mm``, else the calibrated distance's (join_info['distance']['error_mm']). None where neither is
    known (the header's or a typed distance: the reader does not know their error) or the map holds no
    ∂2θ/∂D (``distance_per_mm``). Centres along Qz (β) are not covered: the distance moves β by < 0.005° per
    mm (``pinhole.two_theta_per_mm``)."""
    if error_mm is None:
        dist = (join_info or {}).get('distance') or {}
        error_mm = dist.get('error_mm') if dist.get('source') == 'calibrated' else None
    if error_mm is None or not np.isfinite(error_mm):
        return None
    if axes == 'Angles':
        per = distance_per_mm(join_info, centre)
        return None if per is None else float(abs(per) * error_mm)
    if axes != 'Q':
        raise ValueError("axes %r: 'Angles' or 'Q'" % (axes,))
    k0 = 2 * np.pi / wavelength
    ca, cb = np.cos(alpha), np.cos(np.radians(beta_deg))
    c2t = np.clip((ca ** 2 + cb ** 2 - (centre / k0) ** 2) / (2 * ca * cb), -1.0, 1.0)
    tt = np.degrees(np.arccos(c2t))
    per = distance_per_mm(join_info, tt)
    if per is None or not centre:
        return None
    dq_dtt = k0 ** 2 * ca * cb * np.sin(np.radians(tt)) / centre            # 1/Å per radian of 2θ
    return float(abs(dq_dtt * np.radians(per)) * error_mm)


def cut_beta(qz_range, alpha, wavelength):
    """The exit angle β (degrees) at the middle of an H cut's Qz range (1/Å), Qz = k0 (sin α + sin β) as
    ``products`` maps it; ``alpha`` in rad, ``wavelength`` in Å. For ``centre_distance_error``."""
    qz = 0.5 * (float(qz_range[0]) + float(qz_range[1]))
    return float(np.degrees(np.arcsin(np.clip(qz * wavelength / (2 * np.pi) - np.sin(alpha), -1.0, 1.0))))


def map_arrays(patch):
    """(2θ mesh, β mesh, intensity, error) of a patch (degrees), as the
    window's map."""
    x = [patch[i][0][0] for i in range(len(patch))]
    y = list(patch[0][:, 1])
    X, Y = np.meshgrid(x, y)
    D = np.array([np.hstack(patch[i][:, 2]) for i in range(len(patch))]).T
    E = np.array([np.hstack(patch[i][:, 3]) for i in range(len(patch))]).T
    return X, Y, D, E


def error_parts(join_info, shape=None):
    """(counting, join, one_count): the parts of a pinhole map's error in the map's layout (β rows × 2θ columns,
    as ``map_arrays``), from ``pinhole.join_levels``' info; None when the info does not hold them (the legacy
    patch, an older map) or ``shape`` differs. ``one_count`` is the σ of one count in each cell (#448); a map
    made before it gives (counting, join). σ² = counting² + floor² + join² per bin, floor = ``cell_floor``
    (one count where the cell's counting variance is below ``pinhole.LOW_COUNTS``); the join part is common to
    every cell of a level (#245, from #244)."""
    if not join_info or join_info.get('counting_err') is None or join_info.get('join_err') is None:
        return None
    c, j = np.asarray(join_info['counting_err'], float).T, np.asarray(join_info['join_err'], float).T
    if shape is not None and (c.shape != tuple(shape) or j.shape != tuple(shape)):
        return None
    if join_info.get('one_count_err') is None:
        return c, j
    u = np.asarray(join_info['one_count_err'], float).T
    return (c, j, u) if u.shape == c.shape else (c, j)


def _count_var(c, u):
    """The counting variance in counts² of cells (counting part ``c``, the σ of one count ``u``) and where it is
    known (u finite and positive: a cell the patch filled, or outside the data, has none)."""
    c, u = np.asarray(c, float), np.asarray(u, float)
    ok = np.isfinite(u) & (u > 0) & np.isfinite(c)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(ok, (c / np.where(ok, u, 1.0)) ** 2, 0.0), ok


def cell_floor(counting, one_count):
    """The part one count adds to each cell's σ (#448): its ``one_count`` where its counting variance is below
    ``pinhole.LOW_COUNTS`` counts², else 0."""
    from .pinhole import LOW_COUNTS
    var, ok = _count_var(counting, one_count)
    return np.where(ok & (var < LOW_COUNTS), np.asarray(one_count, float), 0.0)


def block_floor(counting, one_count, axis=0, floor=None):
    """The part one count adds to the error of a sum of cells along ``axis`` (#448): where the cells' counting
    variance summed is below ``pinhole.LOW_COUNTS`` counts², the largest σ of one count among its cells (one
    count, wherever it would fall: never below a cell's own floor, so while the sum stays under 3.5 counts a cell
    added to it cannot shrink its error); else 0, as a single cell's floor goes at 3.5 counts. Past 3.5 counts a
    sum can read a smaller σ than an empty cell in it whose one count is large (a cell barely exposed: one count
    there is conservative for its rate). Such sums are rare (0.2-1.5 % of the sums on synthetic maps) and still
    hold the truth 63-75 % of the time, at a median 0.88-1.02 × their true σ (C123), so the floor is not raised
    to that cell's σ. A block of no cells adds 0. A
    block of one cell is that cell: its ``floor`` where given (``cell_floor`` on Angles; on the Q grid what the
    interpolated σ holds beyond its counting and join parts, ``products``), so that a one-row cut is the map's σ;
    else ``cell_floor``."""
    from .pinhole import LOW_COUNTS
    c = np.asarray(counting, float)
    if floor is not None and c.shape[axis] == 1:
        return np.take(np.nan_to_num(np.asarray(floor, float)), 0, axis=axis)
    var, ok = _count_var(c, one_count)
    u = np.where(ok, np.asarray(one_count, float), 0.0)
    # initial=0: a block of no cells (a cut whose range holds no row) adds nothing, as its other parts
    return np.where(np.sum(var, axis=axis) < LOW_COUNTS, np.max(u, axis=axis, initial=0.0), 0.0)


def with_floor(parts):
    """``parts`` with the cells' floors as a fourth part: (counting, join, one_count, ``cell_floor``); as they
    are when they hold no one_count (a map made before #448) or a floor already."""
    if parts is None or len(parts) != 3:
        return parts
    return tuple(parts) + (cell_floor(parts[0], parts[2]),)


def cut_parts(err_parts, index):
    """The parts of a block of the map (``index``: what selects it, e.g. ``np.s_[a:b, :]``) for
    ``summed_error``, from a products' ``err_parts`` dict; None without one."""
    if err_parts is None:
        return None
    return tuple(err_parts[k][index] for k in ('counting', 'join', 'one_count', 'floor')
                 if err_parts.get(k) is not None)


def summed_error(err, parts=None, axis=0):
    """The error of a sum of map cells along ``axis`` (arrays already cut to the block summed): √Σσ² over the
    cells, or, with ``parts`` = (counting, join), √(Σ counting² + (Σ join)²): the level-join part is common to a
    level's cells, so it adds linearly (#245; Reflection guy's #244: on NX 11+12 the β-integrated error was 4 %
    too small, up to 6 %). Linear over the cells of different levels too, as the map's own σ adds them. With
    ``parts`` = (counting, join, one_count[, floor]) (#448), one count is added once for the block, where its
    counting variance is below 3.5 counts² (``block_floor``), not the one count of each faint cell: per cell, a
    sum of many faint cells would get an error up to several times too large (C123: 6.8 times for 64 rows of 1-2
    counts)."""
    if parts is None:
        return np.sqrt(np.sum(np.asarray(err) ** 2, axis=axis))
    c, j = parts[0], parts[1]
    var = np.sum(np.asarray(c) ** 2, axis=axis) + np.sum(np.asarray(j), axis=axis) ** 2
    if len(parts) > 2:
        var = var + block_floor(c, parts[2], axis, parts[3] if len(parts) > 3 else None) ** 2
    return np.sqrt(var)


def cut_map(x, y, data, err, err_parts, direction, range):
    """A cut of a GID map in Q (#145; one copy for both windows since #598): ``x``, ``y``, ``data``, ``err`` the
    map's Qxy and Qz grids, values and σ (as ``products('Q')`` gives them, rows along Qz), ``err_parts`` its error
    parts or None. ``direction`` 'Q H' (or 'H') sums the Qz rows within ``range`` (1/Å) along Qxy, 'Q V' (or 'V')
    sums the Qxy columns within it along Qz: from the first row (column) at or above range[0] up to, but not
    including, the last one at or below range[1] (the window's arithmetic since the original program). Returns (N,
    3): x, the sum, its error (``summed_error``: √Σσ², or with level joins √(Σ counting² + (Σ join)²), and one count
    added once where the cut's counting variance is below 3.5 counts², #245, #448). Raises ValueError, with a
    sentence, when the band holds no row (column) of the map."""
    x, y, d, e = (np.asarray(a, float) for a in (x, y, data, err))
    lo, hi = float(range[0]), float(range[1])

    def ends(axis, what):
        at_lo, at_hi = np.where(axis >= lo)[0], np.where(axis <= hi)[0]
        if not len(at_lo) or not len(at_hi):
            raise ValueError('the %s band %g:%g is outside the map (%s %.4g to %.4g 1/Å)'
                             % (what, lo, hi, what, np.nanmin(axis), np.nanmax(axis)))
        return at_lo[0], at_hi[-1]
    if str(direction).split()[-1].upper().startswith('H'):
        ini, fin = ends(y[:, 0], 'Qz')
        blk = cut_parts(err_parts, np.s_[ini:fin, :])
        return np.vstack((x[0, :], np.sum(d[ini:fin, :], axis=0), summed_error(e[ini:fin, :], blk, 0))).T
    ini, fin = ends(x[0, :], 'Qxy')
    blk = cut_parts(err_parts, np.s_[:, ini:fin])
    return np.vstack((y[:, 0], np.sum(d[:, ini:fin], axis=1), summed_error(e[:, ini:fin], blk, 1))).T


def griddata(points, values, xi, method='linear', fill_value=np.nan, triangulation=None):
    """scipy's ``griddata`` with one addition (#398): ``triangulation``, a dict kept by the caller, holds the
    Delaunay triangulation of ``points`` for the next call with the same points (it is most of the time of a
    linear regridding; the map's data, errors and error parts share it). The numbers are scipy's."""
    if triangulation is None or method != 'linear':
        return _scipy_griddata(points, values, xi, method=method, fill_value=fill_value)
    from scipy.spatial import Delaunay
    from scipy.interpolate import LinearNDInterpolator
    if 'tri' not in triangulation:
        triangulation['tri'] = Delaunay(np.column_stack(points) if isinstance(points, tuple) else points)
    return LinearNDInterpolator(triangulation['tri'], values, fill_value=fill_value)(xi)


def products(X, Y, D, E, axes, alpha, wavelength, relax=False, parts=None):
    """What the window plots and saves for a map: for axes 'Angles' the map
    itself, for 'Q' the map regridded on (Qxy, Qz) (``relax``: the largest
    rectangle, filled with 1e-10, as "GID Patch Relax"); with h (integrated
    over the vertical axis), v (over the horizontal one) and four vertical
    slices vc. ``alpha``: true incidence angle (rad) of the first frame.
    ``parts``: the error's (counting, join[, one_count]) parts
    (``error_parts``); then the integrals add the join part linearly and one
    count once per faint block (``summed_error``, #245, #448), and the result
    holds ``err_parts`` on its grid: with one_count (regridded like σ, NaN
    outside the data), also each cell's floor: ``cell_floor`` on Angles; on
    the Q grid what σ holds beyond its counting and join parts,
    √(σ² − counting² − join²) of the regridded arrays, never negative (σ is
    a norm of its parts, and a linear interpolation of a norm is at least the
    norm of the interpolated parts). So a one-row cut is the map's σ on
    either grid (#448)."""
    parts = None if parts is None else tuple(parts)[:3]          # a floor given is remade on the grid
    pp = None
    if axes == 'Angles':
        x, y, d, e = X, Y, D, E
        if parts is not None:
            pp = with_floor(parts)
    elif axes == 'Q':
        k0 = 2 * np.pi / wavelength
        xq = k0 * np.sqrt(np.cos(alpha) ** 2 + np.cos(Y / 180 * np.pi) ** 2
                          - 2 * np.cos(alpha) * np.cos(Y / 180 * np.pi) * np.cos(X / 180 * np.pi))
        yq = k0 * (np.sin(alpha) + np.sin(Y / 180 * np.pi))
        if not relax:
            r = np.where(np.logical_and(xq[0] < xq[-1][-1], xq[0] > xq[-1][0]))
            if r[0].size == 0:
                # the rows share no Qxy range (frames that are not a GID series): the grid would be
                # empty and the integrals below raised IndexError (the GUI manager's sweep, 2026-11-24)
                raise GIDError('The map\'s rows share no Qxy range, so it cannot be regridded in Q (frames of a '
                               'GID series are needed). GID Patch Relax fills the corners, or show it in Angles.')
            qxy, qz = np.meshgrid(xq[0][r], yq[:, 0])
            tri = {}                                    # one triangulation for every array (#398)
            d = griddata((xq.ravel(), yq.ravel()), D.ravel(), (qxy, qz), method='linear', triangulation=tri)
            e = griddata((xq.ravel(), yq.ravel()), E.ravel(), (qxy, qz), method='linear', triangulation=tri)
            if parts is not None:
                pp = tuple(griddata((xq.ravel(), yq.ravel()), np.asarray(a).ravel(), (qxy, qz), method='linear',
                                    triangulation=tri) for a in parts)
        else:
            # as many bins as the first row has columns, scaled by the whole map's Qxy span over that row's:
            # its last − first, in size (it can run backwards), its full span when that is zero, the column
            # count when that is zero too (the same guard as Show GISAXS, 2026-11-23)
            row_span = abs(xq[0][-1] - xq[0][0])
            if not (row_span > 0 and np.isfinite(row_span)):
                row_span = np.ptp(xq[0])
            n = len(xq[0])
            if row_span > 0 and np.isfinite(row_span):
                n = max(2, int(n * (np.max(xq) - np.min(xq)) / row_span))
            r = np.linspace(np.min(xq), np.max(xq), n)
            qxy, qz = np.meshgrid(r, yq[:, 0])
            tri = {}
            d = griddata((xq.ravel(), yq.ravel()), D.ravel(), (qxy, qz), method='linear', fill_value=1e-10,
                         triangulation=tri)
            e = griddata((xq.ravel(), yq.ravel()), E.ravel(), (qxy, qz), method='linear', fill_value=1e-10,
                         triangulation=tri)
            if parts is not None:
                pp = tuple(griddata((xq.ravel(), yq.ravel()), np.asarray(a).ravel(), (qxy, qz), method='linear',
                                    fill_value=f, triangulation=tri) for a, f in zip(parts, (1e-10, 0.0, np.nan)))
        x, y = qxy, qz
        if pp is not None and len(pp) == 3:
            with np.errstate(invalid='ignore'):
                pp = pp + (np.sqrt(np.clip(np.asarray(e) ** 2 - pp[0] ** 2 - pp[1] ** 2, 0.0, None)),)
    else:
        raise ValueError("axes must be 'Angles' or 'Q'")
    h = np.vstack((x[0, :], np.sum(d, axis=0), summed_error(e, pp, 0))).transpose()
    v = np.vstack((y[:, 0], np.sum(d, axis=1), summed_error(e, pp, 1))).transpose()
    vc_ran = np.linspace(np.where(y[:, 0] > 0)[0][0], np.where(y[:, 0] > 0)[0][-1], 5)
    if axes == 'Angles':
        vc_ran = list(map(int, vc_ran))
    vc = {}
    for i in range(4):
        a, b = int(vc_ran[i]), int(vc_ran[i + 1])
        blk = None if pp is None else tuple(p_[a:b, :] for p_ in pp)
        vc[i] = np.vstack((x[0, :], np.sum(d[a:b, :], axis=0), summed_error(e[a:b, :], blk, 0))).transpose()
    out = dict(axes=axes, x=x, y=y, data=d, err=e, h=h, v=v, vc=vc)
    if pp is not None:
        out['err_parts'] = dict(zip(('counting', 'join', 'one_count', 'floor'), pp))
    return out


def seam_note(join_info):
    """One line saying which Qz levels were joined unscaled (``join_levels``
    with unmatched='unscaled'), or '' when none was: the label a map carries
    when its scale across a seam was not checked."""
    seams = (join_info or {}).get('unscaled_seams') or []
    if not seams:
        return ''
    parts = ['%s on %s at beta %.2f-%.2f deg (edge ratio %.3g)' % (s['level'], s['below'], s['beta_below_deg'],
                                                                  s['beta_above_deg'], s['edge_ratio'])
             for s in seams]
    return ('UNSCALED ACROSS %d SEAM%s: no beta overlap, levels added as collected (normalisation only, '
            'no join factor, sigma counting only): %s' % (len(seams), '' if len(seams) == 1 else 'S', '; '.join(parts)))


def save(name, prod, note=''):
    """The three files of the window's "Save GID": horizontal and vertical
    integrals and the 2D map as rows (x, y, I, σ). File names as the window
    (including its '_agnle2d' spelling, which users' scripts may expect).
    ``note`` (``seam_note``): a '#' comment line at the top of each file;
    without one the files are as before, byte for byte."""
    kw = dict(header=note) if note else {}
    if prod['axes'] == 'Q':
        tags = ('_qxy_gid.txt', '_qz_gid.txt', '_q2d_gid.txt')
    else:
        tags = ('_dth_gid.txt', '_beta_gid.txt', '_agnle2d_gid.txt')
    x, y, d, e = prod['x'], prod['y'], prod['data'], prod['err']
    data2d = []
    for i in range(len(d)):
        for j in range(len(d[0])):
            data2d.append([x[i][j], y[i][j], d[i][j], e[i][j]])
    np.savetxt(name + tags[0], prod['h'], fmt='%.4e\t%.4e\t%.4e', **kw)
    np.savetxt(name + tags[1], prod['v'], fmt='%.4e\t%.4e\t%.4e', **kw)
    np.savetxt(name + tags[2], np.array(data2d), fmt='%.4e\t%.4e\t%.4e\t%.4e', **kw)
    return [name + t for t in tags]
