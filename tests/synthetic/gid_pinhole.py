"""GID data on disk in pinhole geometry: a SPEC file of Det_Th scans (`ascan dth ...`) at one to seven Qz levels,
one or more scans per level, and their Pilatus 100K frames, drawn from a stated truth T(2θ, β) (#398; the unmet need
"GID data sets on disk (SPEC + frames) with pinhole geometry, several scans and levels" of docs/SYNTHETIC_DATA.md).

    from synthetic import gid_pinhole as gp
    spec, truth = gp.make_set(tmp_path, levels=3, scans_per_level=2, points=21, seed=1)
    exp = Experiment(spec)
    frames, det = exp.gid_frames(truth.scan_numbers())      # the geometry written, read back
    res = exp.gid(truth.scan_numbers())                      # the pinhole patch: levels joined
    truth.map_at(tt_deg, beta_deg)                           # the truth the map should show (first scan's scale)

**The truth.** Counts per monitor count and per unit of the reader's weight W = A(2θ_c)·P(2θ, β) (its footprint
area fraction and polarisation, `lss_core.pinhole.frame_weights`), so that the reader's default patch (area and
polarisation corrected, column response fitted) returns T itself, times the monitor and the first scan's scale:

    T(2θ, β) = Σ_k A_k exp(−½((2θ − c_k)/s_k)²) exp(−(Qz/w_k)²) + d₀ (1 + 0.2 (2θ − 16)) exp(−β/12°)

two Bragg rods (Gaussian in 2θ; falling with Qz = (2π/λ)(sin α + sin β) of the pixel, the rod's molecular form
factor) on smooth diffuse scatter. Positions, widths and amplitudes are invented (`RodTruth`); they copy no
measurement. A frame's expected counts are

    μ(r, c) = M · s_unit · W(r, c) · R(c) · lit(c) · T(2θ(r, c), β(r, c)),

with the pixel's exact (2θ, β) from `lss_core.pinhole.pixel_angles` (the reader's own geometry), M the frame's
monitor, ``s_unit`` the scale of the (level, scan) unit (what an absorber or a monitor reading does; the reader fits
it when it joins), R the column response (flat by default), and ``lit`` 1 on the columns the reader's footprint and
S5 windows use (`pinhole.frame_columns`) and 0 beside them (no sample scatter outside the footprint's view). The
frames are Poisson draws (``seed``), or the expected counts as float32 (``seed=None``).

**Geometry** (the Qz levels). Fixed incidence α (In_Rot, 0.0905°, as NX 11 and 12); level k has the arm raised to
Out_Rot = β0_k and its L column (and #Q) the Qz that goes with it, Qz = (2π/λ)(sin α + sin β0_k), grouped by the
reader at 3 decimals (``GIDParams.qz_decimals``). The first level is the specular one, β0 = α. With ``levels`` an
integer n the arm rises by `BETA_STEP_DEG` per level (3.5°, so that the β ranges overlap: a frame's rows 15..486
span 8.5°); with a list, the levels' Qz values. A level's scans split Det_Th's range into overlapping parts
(`overlap` of a part's length) or, with one scan, cover it.

**What copies a real layout and what is invented.** The file header (`#F #E #D #C #O0..#O9`), the `#S #D #T #G0 #G1
#G2 #Q #P0..#P9 #W #M #A #B0 #B1 #N #L` block of a scan, the motor names, the 17 columns, and the geometry numbers
(g_l1..3 560, 1238, 556 mm; direct beam at row 53, column 147 of the file; sample 551 mm and S4 271 mm from the
detector; S1 and S4 and S5 slits; 10 keV; 7 s per point; Monc around 1e6 counts) follow the public NX school scans
11 and 12 (`sample_data/NX_school/2026sep/20260923`, lines 665 onwards). Motor values the reader does not use
(Phi, mirror motors and so on) are NX's, held fixed. The dates, the Epoch column, the rods, the diffuse scatter,
the level scales and the frame files' compression are invented (real frames are uncompressed; `compress` only
changes the file size, never a pixel). The Pilatus column is the frame's sum.
"""
import math
import os
import time as _time
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from lss_core import pinhole as ph
from lss_core.gid import GIDParams, LEVEL_NAMES

WAVELENGTH = 1.23984                  # Å, '#W Wavelength 1.239840' (10 keV)
ENERGY_KEV = 10.0
ALPHA_DEG = 0.0905                    # In_Rot of NX 11
S2D, DP = 551.0, 271.0                # sample → detector, S4 → detector (#B1)
DB_ROW, DB_COL = 53, 147              # #B1: the file's row and column of the direct beam (reader: column 194 − 147)
G_L = (560.0, 1238.0, 556.0)          # #G0, 6th to 8th numbers
BETA_STEP_DEG = 3.5                   # arm rise per default Qz level
T0_EPOCH = 1790173797                 # #E of the NX file; any start does
MAX_LEVELS = len(LEVEL_NAMES)         # the reader's cap on the number of levels (19)

# the real header's motor names (#O0..#O9 verbatim; #P names cut to 8 characters) with NX 11's values
_O_LINES = [
    '#O0      Chi     In_Ht    In_Rot  Sample_H    Det_Th    Out_Ht   Out_Rot  Two_Theta',
    '#O1      Phi  Sample_Th     MONOT     Theta    MONO_Y    Jack_D    Jack_U   Base_XT',
    '#O2 an_Sam_H  Sample_X      Tilt       S4T       S4B  XOut_Rot   XOut_Ht       S0T',
    '#O3      S0B       S0L       S0R       S1T       S1B       S1L       S1R       S2T',
    '#O4      S2B       S2L       S2R       S3T       S3B       S3L       S3R  Absorber',
    '#O5 X_Pinhole  Y_Pinhole     Mir1Y     Mir2Y   Mir1_Pi   Mir2_Pi    MIR_ST    MIR_SB',
    '#O6   MIR_SR    MIR_SL  MIR_HSize  MIR_HCen        en  MIR_VSize  MIR_VCen       S4L',
    '#O7      S4R       S5L       S5R    S6_GAP    S6_CEN    Out_Th   CCD_SHY   CCD_SHX',
    '#O8      S7T       S7B       S7L       S7R     CCD_X     CCD_Y   HHRM_1R   HHRM_2R',
    '#O9  HHRM_1Y   HHRM_2Y    HHRM_X',
]
_P_NAMES = [
    'Chi In_Ht In_Rot Sample_H Det_Th Out_Ht Out_Rot Two_Thet',
    'Phi Sample_T MONOT Theta MONO_Y Jack_D Jack_U Base_XT',
    'an_Sam_H Sample_X Tilt S4T S4B XOut_Rot XOut_Ht S0T',
    'S0B S0L S0R S1T S1B S1L S1R S2T',
    'S2B S2L S2R S3T S3B S3L S3R Absorber',
    'X_Pinhol Y_Pinhol Mir1Y Mir2Y Mir1_Pi Mir2_Pi MIR_ST MIR_SB',
    'MIR_SR MIR_SL MIR_HSiz MIR_HCen en MIR_VSiz MIR_VCen S4L',
    'S4R S5L S5R S6_GAP S6_CEN Out_Th CCD_SHY CCD_SHX',
    'S7T S7B S7L S7R CCD_X CCD_Y HHRM_1R HHRM_2R',
    'HHRM_1Y HHRM_2Y HHRM_X']
_P_VALUES = {
    'Chi': 0.242583, 'In_Ht': -0.883615, 'In_Rot': 0.0905, 'Sample_H': -1.9535, 'Det_Th': 14.0, 'Out_Ht': -1.0761,
    'Out_Rot': 0.0906, 'Two_Thet': 21.8805, 'Phi': 10.9404, 'Sample_T': 0.0, 'MONOT': 0.0, 'Theta': 0.0,
    'MONO_Y': 0.0, 'Jack_D': 0.0, 'Jack_U': 0.0, 'Base_XT': 0.0, 'an_Sam_H': -0.000115313, 'Sample_X': 14.0,
    'Tilt': -0.1, 'S4T': 51.0, 'S4B': 7.3, 'XOut_Rot': 0.00030625, 'XOut_Ht': 0.0, 'S0T': 0.1999, 'S0B': 0.1999,
    'S0L': 1.9998, 'S0R': 1.9998, 'S1T': 0.0499653, 'S1B': 0.0499653, 'S1L': 1.00025, 'S1R': 1.00025,
    'S2T': 1.00027, 'S2B': 1.00027, 'S2L': 0.999788, 'S2R': 0.999788, 'S3T': 1.00022, 'S3B': 1.0, 'S3L': 0.999863,
    'S3R': 0.999863, 'Absorber': 12.0, 'X_Pinhol': 0.019, 'Y_Pinhol': -10.0, 'Mir1Y': 54.0, 'Mir2Y': 123.0,
    'Mir1_Pi': 2000.0, 'Mir2_Pi': 1956.0, 'MIR_ST': 0.491, 'MIR_SB': -0.509, 'MIR_SR': 2.85, 'MIR_SL': -3.15,
    'MIR_HSiz': -29.4678, 'MIR_HCen': -18.7804, 'en': 10.0, 'MIR_VSiz': -30.7644, 'MIR_VCen': -21.7518,
    'S4L': 0.1, 'S4R': 0.1, 'S5L': 2.99986, 'S5R': 13.9999, 'S6_GAP': 0.050007, 'S6_CEN': 0.014007, 'Out_Th': 0.0,
    'CCD_SHY': 0.0, 'CCD_SHX': 0.0, 'S7T': -2.0, 'S7B': -2.0, 'S7L': 25.946, 'S7R': 26.0, 'CCD_X': 20.0,
    'CCD_Y': 79.9996, 'HHRM_1R': 4.07988, 'HHRM_2R': 5e-05, 'HHRM_1Y': 1.0, 'HHRM_2Y': -4.00001, 'HHRM_X': 220.002}
GID_COLUMNS = ['Det_Th', 'H', 'K', 'L', 'Epoch', 'Monb', 'Monp', 'Pil300K', 'Vortex', 'Apex2', 'YAP', 'Pilatus1M',
               'Mond', 'PSD', 'Seconds', 'Monc', 'Pilatus']


def _date(epoch):
    return _time.strftime('%a %b %d %H:%M:%S %Y', _time.gmtime(epoch))


def _r(x):
    """``x`` as the file will hold it (six significant digits), so that the model uses what the reader will read."""
    return float('%.6g' % x)


# ---- the file layout (shared with synthetic.beamtime) ----------------------------------------------------------
def file_header(name, epoch=T0_EPOCH):
    """``#F #E #D #C #O0..#O9`` as the NX file's header."""
    return '\n'.join(['#F %s' % name, '#E %d' % int(epoch), '#D %s' % _date(epoch), '#C surf  User = synthetic']
                     + _O_LINES) + '\n\n'


def p_block(values=None):
    """``#P0..#P9`` (names, then the values on the next ``#`` line) with NX's values, ``values`` on top."""
    v = dict(_P_VALUES)
    v.update(values or {})
    out = []
    for k, names in enumerate(_P_NAMES):
        ns = names.split()
        out.append('#P%d %s' % (k, ' '.join('%-8s' % n for n in ns)))
        out.append('#    ' + ' '.join('%.6g' % v[n] for n in ns))
    return out


def scan_text(num, command, epoch, ctime, columns, rows, motors=None, qz=0.0, hk=(0.0, 0.0), image=None,
              absorber=12, wavelength=WAVELENGTH, gain='5 uA/V', dbpos=(DB_ROW, DB_COL), s2d=S2D, dp=DP, g_l=G_L):
    """One scan's text in the NX layout. ``rows``: the data lines (sequences matching ``columns``); ``image``: the
    first frame's file name (a ``#B0`` and ``#B1`` line), or None for a scan without frames."""
    out = ['#S %d  %s' % (num, command), '#D %s' % _date(epoch), '#T %g  (Seconds)' % ctime,
           '#G0 0 1 1 1 90 %g %g %g 1.92359 0 1 0 0 0 0 0 0 0' % tuple(g_l), '#G1 0', '#G2 0',
           '#Q %.6g %.6g %.6g' % (hk[0], hk[1], qz)]
    out += p_block(motors)
    out += ['#W Wavelength  %.6f' % wavelength, '#M Monc Gain %s' % gain, '#A Absorber %d' % absorber]
    if image:
        out += ['#B0 %s' % image, '#B1  %d %d %.6f %.6f ' % (dbpos[0], dbpos[1], s2d, dp)]
    out += ['#N %d' % len(columns), '#L ' + '  '.join(columns)]
    out += [' '.join('%.0f' % v if c == 'Epoch' else '%.6g' % v for c, v in zip(columns, r)) for r in rows]
    return '\n'.join(out) + '\n\n'


def write_frame(path, image, compress=True):
    """A frame as the detector writes it, as ``synth.write_pilatus_tif`` (the reader's rotation undone): int32
    for whole numbers, float32 for expected counts; deflate-compressed unless ``compress`` is False (the pixels
    read back are the same; real files are not compressed)."""
    a = np.asarray(image)
    a = a.astype(np.int32) if np.array_equal(a, np.round(a)) else a.astype(np.float32)
    im = Image.fromarray(np.ascontiguousarray(np.rot90(a, 1)))
    if compress:
        im.save(path, compression='tiff_adobe_deflate')
    else:
        im.save(path)
    return path


# ---- the truth -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Rod:
    centre_deg: float        # 2θ of the Bragg rod
    sigma_deg: float         # its Gaussian width in 2θ
    amplitude: float         # counts per monitor count, per unit weight, at Qz 0
    qz_width: float          # the rod's fall: exp(−(Qz/qz_width)²)


@dataclass(frozen=True)
class RodTruth:
    """T(2θ, β): two rods on diffuse scatter (module docstring)."""
    rods: tuple = (Rod(15.45, 0.10, 1.2e-4, 0.9), Rod(16.85, 0.14, 7.5e-5, 0.6))
    diffuse: float = 1.2e-6
    tilt_per_deg: float = 0.2            # the diffuse level's slope in 2θ about 16°
    beta_decay_deg: float = 12.0
    alpha_deg: float = ALPHA_DEG
    wavelength: float = WAVELENGTH

    def qz(self, beta_deg):
        a, b = math.radians(self.alpha_deg), np.radians(beta_deg)
        return 2 * np.pi / self.wavelength * (math.sin(a) + np.sin(b))

    def __call__(self, tt_deg, beta_deg):
        tt, bb = np.broadcast_arrays(np.asarray(tt_deg, float), np.asarray(beta_deg, float))
        qz = self.qz(bb)
        out = self.diffuse * np.clip(1 + self.tilt_per_deg * (tt - 16.0), 0, None) * np.exp(-np.clip(bb, 0, None) / self.beta_decay_deg)
        for r in self.rods:
            out = out + r.amplitude * np.exp(-0.5 * ((tt - r.centre_deg) / r.sigma_deg) ** 2) * np.exp(-(qz / r.qz_width) ** 2)
        return out


NX_BEAM = (5.7, 40.0)                # NX 11's beam as response 'physical' fits it: centre 5.7 mm, 64 µm high (#483)
NX_STOPPED = (None, 4)               # NX 11 + 12's layout (#500): scan 12 (dth 14 18 40) stopped after 4 frames


def beam_axis_points(g, ncols=195):
    """Where on the beam axis (mm) each column of a frame of geometry ``g`` looks through S4, worked out here in
    the horizontal plane and not with `pinhole.source_positions` (the #483 review: the generator's light made with
    the reader's own mapping would hide an error in it). The pixel of column c lies (c − c0)·p across the arm at
    the sample–detector distance D; the S4 line crosses the arm at D − D_p; the ray through both meets the beam
    axis at x = (D − D_p)(cos 2θ₀ − sin 2θ₀ · v_x / v_y), v = D_p·h + (c − c0)·p·k, h = (cos, sin) of Det_Th and k
    = h turned by 90°. D is the header's plus the arm's rise to the level (g_l3 (1/cos β0 − 1), #G0); the arm's
    tilt by β0 is left out, which the reader's ``ray_geometry`` keeps: the two agree within 0.1 mm on NX's three
    levels (β0 up to 7°; tests/test_synthetic_gid_pinhole.py). NaN where the ray runs along the beam axis or
    meets it beyond S4."""
    d, Dp = g.dth, g.d_pinhole
    D = g.d_sample + g.g_l3 * (1.0 / math.cos(g.beta0) - 1.0)
    u = (np.arange(ncols, dtype=float) - g.c0) * ph.PIXEL_MM
    vx, vy = Dp * math.cos(d) - u * math.sin(d), Dp * math.sin(d) + u * math.cos(d)
    with np.errstate(invalid='ignore', divide='ignore'):
        x = (D - Dp) * (math.cos(d) - math.sin(d) * vx / vy)
    return np.where(vy * math.sin(d) > 0, x, np.nan)


def beam_light(pf, beam, ncols=195):
    """The light a Gaussian beam puts on the footprint point each column of frame ``pf`` looks at (#483):
    exp(−4 ln 2 ((x − centre)/FWHM)²), x the point on the beam axis (mm) from `beam_axis_points`, ``beam``
    (centre, FWHM) in mm along the beam axis (`NX_BEAM`: NX 11's 64 µm-high beam at α 0.0905°, about 40 mm along
    the footprint). The column-to-beam-axis mapping moves with Det_Th, so this is no column response: what the
    reader's response 'beam' models and 'fit' cannot follow. 0 where no ray runs forward."""
    c, fw = beam
    x = beam_axis_points(pf.geom, ncols)
    with np.errstate(invalid='ignore'):
        return np.where(np.isfinite(x), np.exp(-4 * math.log(2) * ((x - c) / fw) ** 2), 0.0)


def smooth_response(ncols=195, depth=0.35):
    """A column response with mean 1 (a smooth dip towards the edges and a slope), to show that the fit finds it."""
    c = np.arange(ncols)
    r = 1.0 - depth * ((c - ncols / 2) / (ncols / 2)) ** 2 + 0.1 * (c - ncols / 2) / ncols
    return r / r.mean()


def level_betas(levels, alpha_deg=ALPHA_DEG, wavelength=WAVELENGTH):
    """(Qz, β0 in degrees) of each level: ``levels`` an integer (the arm rising by BETA_STEP_DEG from the specular
    level) or a list of Qz values (Å⁻¹; the first at least the specular Qz)."""
    sa = math.sin(math.radians(alpha_deg))
    if isinstance(levels, (int, np.integer)):
        if not 1 <= levels <= MAX_LEVELS:
            raise ValueError('levels: 1 to %d (the reader names no more)' % MAX_LEVELS)
        b = alpha_deg + BETA_STEP_DEG * np.arange(levels)
        qz = 2 * np.pi / wavelength * (sa + np.sin(np.radians(b)))
    else:
        qz = np.asarray(levels, float)
        if not 1 <= len(qz) <= MAX_LEVELS:
            raise ValueError('levels: 1 to %d values' % MAX_LEVELS)
        s = qz * wavelength / (2 * np.pi) - sa
        if np.any(s < sa - 1e-12) or np.any(s >= 1):
            raise ValueError('a level\'s Qz must be at least the specular one (%.5f) and reachable' %
                             (4 * np.pi / wavelength * sa))
        b = np.degrees(np.arcsin(np.clip(s, -1, 1)))
    return np.array([_r(q) for q in qz]), np.array([_r(x) for x in b])


@dataclass
class GIDTruth:
    """What was written: the truth function, every level, scan and frame, and the geometry's numbers."""
    truth: RodTruth
    levels: list                     # dicts: index, qz, beta0_deg, scale (the first scan's), scans (numbers)
    scans: dict                      # number -> dict(level, part, dth_start, dth_stop, points, planned_points, scale, seconds)
    frames: list                     # dicts: scan, index, level, dth_deg, monitor, scale, counts_in_columns
    name: str = ''
    seed: object = None
    noise: bool = True
    response: object = None          # the column response written (None: flat)
    constants: dict = field(default_factory=dict)
    beam: object = None              # (centre, FWHM) mm of the beam's light along its axis (`beam_light`), or None
    row_min: int = 15                # the reader's default rows (GIDParams)
    row_max: int = 486

    def scan_numbers(self, level=None):
        return sorted(n for n, s in self.scans.items() if level is None or s['level'] == level)

    def unit_scale(self, scan):
        """The (level, scan) unit's scale: counts per monitor count relative to T."""
        return self.scans[scan]['scale']

    def map_at(self, tt_deg, beta_deg):
        """The map a patch should show, per monitor count times the mean monitor: the first scan's scale × T."""
        first = self.scans[self.scan_numbers()[0]]['scale']
        mean_m = float(np.mean([f['monitor'] for f in self.frames]))
        return mean_m * first * self.truth(tt_deg, beta_deg)

    def binned_map(self, X, Y, scans=None, on_centres=True):
        """The truth binned as the reader bins it: on the cells of a map (``X``, ``Y``: the 2θ and β meshes of
        ``Experiment.gid``'s result, β rows × 2θ columns, regular grids; degrees), the weighted mean of T over the
        pixels of every frame that fall in the cell, weighted by what the reader divides by (monitor × area ×
        polarisation × column response × the beam's light × the unit's scale over the first unit's), times the
        first scan's scale and the mean monitor: what a perfect patch returns (with a beam, up to one factor: the
        reader's response normalises the light its own way). That mean is T at the pixels' mean 2θ, which sits up
        to 0.1 cell off the cell's centre (#501); ``on_centres`` (the default, as the reader's map since #501)
        moves it onto the centre to first order, less the pixels' W-weighted mean offset from the centre times
        their W-weighted mean ∂T/∂2θ (a central difference of T, ± 1e-4°): this code's own, apart from the
        reader's. False: the mean as it is, as the reader's map before #501. Differs from ``map_at`` (T at the
        cell's centre) where T curves within a cell (then by half its second derivative times the pixels' spread;
        with ``on_centres`` False also by their mean offset, up to about 10 % on a rod's flank). Cells no pixel
        falls in are NaN."""
        X, Y = np.asarray(X, float), np.asarray(Y, float)
        xs, ys = X[0], Y[:, 0]
        dx, dy = float(np.median(np.diff(xs))), float(np.median(np.diff(ys)))
        xe = np.r_[xs - dx / 2, xs[-1] + dx / 2]
        ye = np.r_[ys - dy / 2, ys[-1] + dy / 2]
        use = set(self.scan_numbers() if scans is None else scans)
        s0 = self.scans[self.scan_numbers()[0]]['scale']
        a_true = math.radians(self.constants['alpha_deg'])
        num, den = np.zeros((len(ys), len(xs))), np.zeros((len(ys), len(xs)))
        off, slope = np.zeros_like(num), np.zeros_like(num)
        for f in self.frames:
            if f['scan'] not in use:
                continue
            lv = self.levels[f['level']]
            an = math.asin(lv['qz'] * self.constants['wavelength'] / (4 * math.pi))
            b0 = math.asin(2 * math.sin(an) - math.sin(a_true))
            tt, bb, w, lit, pf = frame_model(f['dth_deg'], an, a_true, b0, self.constants['wavelength'], f['monitor'], f['scan'])
            w = w * f['monitor'] * (f['scale'] / s0) * lit[None, :]
            if self.response is not None:
                w = w * self.response[None, :]
            if self.beam is not None:
                w = w * beam_light(pf, self.beam)[None, :]
            tt, bb = np.degrees(tt), np.degrees(bb)
            t = self.truth(tt, bb)
            sel = w > 0
            hn, _, _ = np.histogram2d(bb[sel], tt[sel], bins=[ye, xe], weights=(w * t)[sel])
            hd, _, _ = np.histogram2d(bb[sel], tt[sel], bins=[ye, xe], weights=w[sel])
            num += hn
            den += hd
            if on_centres:
                rel = tt - xs[np.clip(np.digitize(tt, xe) - 1, 0, len(xs) - 1)]
                dt = (self.truth(tt + 1e-4, bb) - self.truth(tt - 1e-4, bb)) / 2e-4
                off += np.histogram2d(bb[sel], tt[sel], bins=[ye, xe], weights=(w * rel)[sel])[0]
                slope += np.histogram2d(bb[sel], tt[sel], bins=[ye, xe], weights=(w * dt)[sel])[0]
        mean_m = float(np.mean([f['monitor'] for f in self.frames if f['scan'] in use]))
        with np.errstate(invalid='ignore', divide='ignore'):
            m = np.where(den > 0, num / den, np.nan)
            if on_centres:
                m = m - np.where(den > 0, off / den * slope / den, 0.0)
            return m * s0 * mean_m

    def true_factors(self):
        """Each scan's scale relative to the first scan's: what the reader's join factor undoes (factor ≈ the
        first's scale over this one's, ``1 / ratio`` here)."""
        s0 = self.scans[self.scan_numbers()[0]]['scale']
        return {n: self.scans[n]['scale'] / s0 for n in self.scan_numbers()}


# ---- the writer ------------------------------------------------------------------------------------------------
def _geometry(dth_deg, alpha_rad, alpha_true_rad, beta0_rad, wavelength):
    """The reader's FrameGeometry (``gid.pinhole_frames``) for what the header says."""
    return ph.FrameGeometry(dth=math.radians(dth_deg), alpha=alpha_true_rad, beta0=beta0_rad,
                            c0=float(194 - DB_COL), r0=float(DB_ROW), d_sample=S2D, d_pinhole=DP, g_l3=G_L[2],
                            wavelength=wavelength)


def frame_model(dth_deg, alpha_nom, a_true, beta0, wavelength, monitor, scan=0):
    """What the reader derives from a frame's header: (2θ, β) in radians of every pixel, the weights W = A·P
    (per unit monitor), the 0/1 mask of the columns it uses, and the PinholeFrame."""
    g = _geometry(dth_deg, alpha_nom, a_true, beta0, wavelength)
    tt, bb = ph.pixel_angles(g, np.arange(487), np.arange(195))
    areainfo = (_r(_P_VALUES['S1L']) + _r(_P_VALUES['S1R']), _r(_P_VALUES['S1T']) + _r(_P_VALUES['S1B']),
                _r(_P_VALUES['S4L']) + _r(_P_VALUES['S4R']), a_true, S2D, DP)
    w = ph.frame_weights(g, 487, 195, 1.0, areainfo, 0, 486, True, True, angles=(tt, bb))
    pf = ph.PinholeFrame(np.zeros((487, 195)), float(monitor), g, areainfo,
                         (_r(_P_VALUES['S5L']), _r(_P_VALUES['S5R'])), G_L[1] - G_L[0], scan)
    lit = np.zeros(195)
    lit[ph.frame_columns(pf, 195)] = 1.0
    return tt, bb, w, lit, pf


def _parts(first, last, k, overlap):
    """Det_Th range (start, stop) of part j of k covering [first, last] with the parts overlapping by ``overlap`` of
    their length."""
    if k == 1:
        return [(first, last)]
    length = (last - first) / (k - (k - 1) * overlap)
    step = length * (1 - overlap)
    return [(first + j * step, first + j * step + length) for j in range(k)]


def make_set(root, name='gid', levels=3, scans_per_level=1, points=41, dth=(14.0, 18.0), seed=None, truth=None,
             monitor=1.0e6, ctime=7.0, level_scales=None, scan_scales=None, overlap=0.3, response=None,
             first_scan=1, compress=True, monitor_jitter=0.002, t0=T0_EPOCH, frames_dir='pilatus', header_dp=None,
             beam=None, stopped=None, sample_h=None):
    """Write ``root``/``name`` (SPEC) and ``root``/``frames_dir``/``name``_SCAN-n_####.tif: Det_Th scans at
    ``levels`` Qz levels (an integer 1..19, or a list of Qz values; module docstring), ``scans_per_level`` scans
    each, ``points`` frames per scan (the first scan alone: NX's 41 over 14°..18°).

    ``seed``: Poisson counts (None: the expected counts as float32, and no monitor jitter). ``truth``: a
    `RodTruth` (the default's rods otherwise). ``level_scales``: per level, the scale of its counts per monitor
    count (default 1 for the first level and 1 for the others: the map then needs no join factor; give for
    instance ``[1, 0.8, 0.64]``); ``scan_scales``: the same per scan within a level, multiplying (default 1).
    ``response``: a column response (array of 195, mean 1) or ``'smooth'`` (`smooth_response`), default flat.
    ``monitor_jitter``: the monitor's relative scatter between points (seeded). ``header_dp``: the S4-detector
    distance the scans' ``#B1`` states (mm; default the true `DP` the frames are drawn at), so that a header off
    by a known amount tests a distance calibration (#483). ``beam``: (centre, FWHM) in mm of the beam's light along
    its axis (`beam_light`, `NX_BEAM`), multiplying each frame's columns by the light on the footprint point they see,
    normalised to mean 1 over the frames' lit columns (default None: uniform light). ``stopped`` (#500): per level,
    the points each of its scans wrote before it stopped (None: all ``points``), the scan's command line still the
    planned one, as NX's scan 12 (`NX_STOPPED`: ``dth 14 18 40``, stopped after 4 frames at 14.0-14.3°).
    ``sample_h`` (#399 part 4): per level, the Sample_H its scans' headers state (mm; None: NX's), so that a level
    can be a scan taken with the sample lowered, as a GIXOS background is (only the header changes: the counts
    are the level's scale times the truth, ``level_scales``).
    Returns (SPEC path, `GIDTruth`)."""
    root = str(root)
    truth = truth or RodTruth()
    qzs, betas = level_betas(levels, truth.alpha_deg, truth.wavelength)
    nlev = len(qzs)
    if isinstance(response, str):
        if response != 'smooth':
            raise ValueError("response: an array, 'smooth' or None")
        response = smooth_response()
    resp = None if response is None else np.asarray(response, float)
    lscale = np.ones(nlev) if level_scales is None else np.asarray(level_scales, float)
    if len(lscale) != nlev:
        raise ValueError('level_scales: one per level (%d)' % nlev)
    nstop = [points if stopped is None or stopped[k] is None else int(stopped[k]) for k in range(nlev)]
    if stopped is not None and (len(stopped) != nlev or not all(1 <= n <= points for n in nstop)):
        raise ValueError('stopped: one per level (%d), each None or 1..points' % nlev)
    if sample_h is not None and len(sample_h) != nlev:
        raise ValueError('sample_h: one per level (%d)' % nlev)
    sscale = np.ones(scans_per_level) if scan_scales is None else np.asarray(scan_scales, float)
    if len(sscale) != scans_per_level:
        raise ValueError('scan_scales: one per scan of a level (%d)' % scans_per_level)
    os.makedirs(os.path.join(root, frames_dir), exist_ok=True)
    alpha_in = _r(truth.alpha_deg)                                   # In_Rot as written
    a_true = math.radians(alpha_in)
    beam_norm = 1.0
    if resp is not None or beam is not None:
        # the reader fits the response up to its mean over the columns it uses: normalise to that, so that the
        # map's scale is the truth's (the beam's light: to its mean over the frames' lit columns, the scale then
        # the truth's only roughly, since the reader's 'beam' normalises over its bins on the beam axis)
        used, light = np.zeros(195, bool), []
        for q, b, nk in zip(qzs, betas, nstop):
            an = math.asin(q * truth.wavelength / (4 * math.pi))
            b0 = math.asin(2 * math.sin(an) - math.sin(a_true))
            for d0, d1 in _parts(dth[0], dth[1], scans_per_level, overlap):
                for d in np.linspace(_r(d0), _r(d1), points)[:nk]:
                    pf = ph.PinholeFrame(np.zeros((1, 195)), 1.0, _geometry(_r(d), an, a_true, b0, truth.wavelength),
                                         (_r(_P_VALUES['S1L']) + _r(_P_VALUES['S1R']), _r(_P_VALUES['S1T']) + _r(_P_VALUES['S1B']),
                                          _r(_P_VALUES['S4L']) + _r(_P_VALUES['S4R']), a_true, S2D, DP),
                                         (_r(_P_VALUES['S5L']), _r(_P_VALUES['S5R'])), G_L[1] - G_L[0], 0)
                    cols = ph.frame_columns(pf, 195)
                    used[cols] = True
                    if beam is not None:
                        light.append(beam_light(pf, beam)[cols])
        if resp is not None:
            resp = resp / resp[used].mean()
        if beam is not None:
            beam_norm = float(np.mean(np.concatenate(light)))
    texts, scans, levels_out, frames = [], {}, [], []
    num = first_scan
    epoch = float(t0) + 3600.0
    for k in range(nlev):
        qz_k, beta_k = qzs[k], betas[k]
        alpha_nom = math.asin(qz_k * truth.wavelength / (4 * math.pi))             # as gid_frames: from the L column
        beta0 = math.asin(2 * math.sin(alpha_nom) - math.sin(a_true))               # as pinhole_frames
        level = dict(index=k, qz=float(qz_k), beta0_deg=float(math.degrees(beta0)), scale=float(lscale[k]), scans=[])
        for j, (d0, d1) in enumerate(_parts(dth[0], dth[1], scans_per_level, overlap)):
            d0, d1 = _r(d0), _r(d1)
            dths = np.array([_r(x) for x in np.linspace(d0, d1, points)])
            scale = float(lscale[k] * sscale[j])
            rng = np.random.default_rng([0 if seed is None else int(seed), num]) if seed is not None else None
            mons = np.round(monitor * (1 + (monitor_jitter * rng.standard_normal(points) if rng is not None
                                            else np.zeros(points))))
            rows = []
            for i, d in enumerate(dths[:nstop[k]]):
                tt, bb, w, lit, _pf = frame_model(d, alpha_nom, a_true, beta0, truth.wavelength, mons[i], num)
                mu = mons[i] * scale * w * lit[None, :] * truth(np.degrees(tt), np.degrees(bb))
                if resp is not None:
                    mu = mu * resp[None, :]
                if beam is not None:
                    mu = mu * (beam_light(_pf, beam) / beam_norm)[None, :]
                img = rng.poisson(mu).astype(np.int64) if rng is not None else mu
                write_frame(os.path.join(root, frames_dir, '%s_SCAN-%d_%04d.tif' % (name, num, i)), img, compress)
                t = epoch + i * (ctime + 3.0)
                rows.append([d, 4 * math.pi * math.sin(math.radians(d) / 2) / truth.wavelength, 0.0, qz_k,
                             t - t0, 0, 0.67 * mons[i], 29, 29254, 0, 0, 0, 0, 0, ctime, mons[i], float(img.sum())])
                frames.append(dict(scan=num, index=i, level=k, dth_deg=float(d), monitor=float(mons[i]), scale=scale,
                                   columns=(int(np.flatnonzero(lit)[0]), int(np.flatnonzero(lit)[-1])),
                                   counts_in_columns=float(img[15:487][:, lit > 0].sum())))
            motors = dict(In_Rot=alpha_in, Det_Th=dths[0], Out_Rot=_r(math.degrees(beta0)),
                          Sample_X=_P_VALUES['Sample_X'] - j, Out_Ht=_P_VALUES['Out_Ht'] + 0.5 * k)
            if sample_h is not None and sample_h[k] is not None:
                motors['Sample_H'] = float(sample_h[k])
            texts.append(scan_text(num, 'ascan  dth %g %g  %d %g' % (dths[0], dths[-1], points - 1, ctime), epoch, ctime,
                                   GID_COLUMNS, rows, motors, qz=qz_k, hk=(rows[0][1], 0.0),
                                   image='%s_SCAN-%d_0000.tif' % (name, num),
                                   dp=DP if header_dp is None else float(header_dp)))
            scans[num] = dict(level=k, part=j, dth_start=float(dths[0]), dth_stop=float(dths[nstop[k] - 1]),
                              points=nstop[k], planned_points=points, scale=scale, seconds=ctime)
            level['scans'].append(num)
            epoch += nstop[k] * (ctime + 3.0) + 60.0
            num += 1
        levels_out.append(level)
    spec = os.path.join(root, name)
    with open(spec, 'w', newline='\n') as f:
        f.write(file_header(name, t0))
        f.writelines(texts)
    consts = dict(wavelength=truth.wavelength, alpha_deg=alpha_in, s2d=S2D, dp=DP,
                  header_dp=DP if header_dp is None else float(header_dp), g_l=list(G_L), db_row=DB_ROW,
                  db_col=DB_COL, ctime=ctime, monitor=monitor, qz_decimals=GIDParams().qz_decimals,
                  beam_norm=beam_norm)
    return spec, GIDTruth(truth, levels_out, scans, frames, name, seed, seed is not None,
                          None if resp is None else resp, consts,
                          None if beam is None else (float(beam[0]), float(beam[1])))
