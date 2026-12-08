"""PILATUS3 frames as camserver wrote them: the header, the rate-correction table and the flat field (#387).

What camserver does to a pixel (MEASURED on the 200K, S/N 2-0325, 2026-12-02; ``docs/notes/`` and #394)::

    c      = round(T * inc_LUT(raw / T))     # rate correction; a full counter is clamped at Count_cutoff - 1
    q      = round(FF * 1024) / 1024         # the flat field, quantised to 1/1024
    stored = round(q * c)                    # the flat field AFTER the rate correction
    stored = -2                              # masked pixels

``inc_LUT`` is linear interpolation of "incoming as a function of observed" in one table of the
``ContinuousStandard_v1.1`` set, interpolated bilinearly in Vrf and in threshold/energy between the grid files.
The header does not give the Vrf autogain chose (``Gain_setting: autog (vrf = 1.000)``), but ``Count_cutoff``
fixes it: Count_cutoff = T * inc_LUT(N_FULL / T), solved for Vrf at the header's threshold/energy
(``identify_table``).

The calibration files are DECTRIS's, public by the owner's ruling (2026-12-02), in ``data/pilatus/``, keyed by
detector serial (``data/pilatus/detectors.json``). Coordinates here are those of the TIFF file (rows, columns =
195 x 487 for one module); ``presented`` turns a file-oriented array into the orientation ``images.read_pilatus``
gives (rotated by 270 degrees).
"""
import functools
import json
import math
import os
import re
import threading
from dataclasses import dataclass, field

import numpy as np

from .cache import file_key

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'pilatus')
N_FULL = 1048575                 # 2**20 - 1: a full PILATUS3 counter
HC_EV_A = 12398.42               # h c (eV angstrom), for the energy from the header's wavelength
VRF_GRID = (-0.400, -0.320, -0.259, -0.209, -0.159, -0.102, -0.052)      # ascending
TE_GRID = (0.3, 0.4, 0.5, 0.6, 0.7)
MASKED = -2                      # camserver's value for a pixel of its bad-pixel mask

_NUM = r'([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)'


@dataclass(frozen=True)
class Header:
    """The camserver header of one frame (``# Key value`` lines of the TIFF ImageDescription).

    Fields the file does not have are None; ``raw`` keeps every line by key.
    """
    exposure_s: float = None
    count_cutoff: int = None
    threshold_ev: float = None
    gain: str = None
    flat_field: str = None
    excluded_pixels: str = None
    trim_file: str = None
    lut_dir: str = None
    retrigger: int = None
    tau_s: float = None
    wavelength_a: float = None
    sensor_um: float = None
    raw: dict = field(default_factory=dict, compare=False)

    @property
    def serial(self):
        """The DECTRIS serial (e.g. '2-0325') from the flat-field or trim file name, else None."""
        for name in (self.flat_field, self.trim_file):
            m = re.search(r'p(\d+-\d{4})', name or '')
            if m:
                return m.group(1)
        return None

    @property
    def energy_ev(self):
        """The energy the threshold was set for: the flat field's ``_E<eV>_`` if named, else from the wavelength."""
        m = re.search(r'_E(\d+)_', self.flat_field or '')
        if m:
            return float(m.group(1))
        if self.wavelength_a:
            return HC_EV_A / self.wavelength_a
        return None

    @property
    def thr_over_e(self):
        e = self.energy_ev
        return self.threshold_ev / e if e and self.threshold_ev else None


def parse_header(text):
    """A ``Header`` from the camserver header text; None when the text has no camserver lines."""
    if not text:
        return None
    raw = {}
    for line in str(text).splitlines():
        line = line.strip()
        if not line.startswith('#'):
            continue
        m = re.match(r'#\s*([A-Za-z_]+)\s*[:=]?\s*(.*)$', line)
        if m:
            raw[m.group(1)] = m.group(2).strip()
    if 'Count_cutoff' not in raw and 'Exposure_time' not in raw:
        return None

    def num(key, conv=float):
        m = re.search(_NUM, raw.get(key, ''))
        return conv(float(m.group(1))) if m else None

    def word(key):
        v = raw.get(key, '').strip()
        return v or None

    sensor = re.search(r'thickness\s+' + _NUM, raw.get('Silicon', ''))
    return Header(exposure_s=num('Exposure_time'), count_cutoff=num('Count_cutoff', int),
                  threshold_ev=num('Threshold_setting'), gain=word('Gain_setting'), flat_field=word('Flat_field'),
                  excluded_pixels=word('Excluded_pixels'), trim_file=word('Trim_file'),
                  lut_dir=word('Ratecorr_lut_directory'), retrigger=num('Retrigger_mode', int),
                  tau_s=num('Tau'), wavelength_a=num('Wavelength'),
                  sensor_um=float(sensor.group(1)) * 1e6 if sensor else None, raw=raw)


def read_header(path):
    """The ``Header`` of a PILATUS TIFF file, or None (no camserver header, or not a TIFF).

    Cached by (path, size, mtime), so it can be asked for every frame as often as needed.
    """
    try:
        key = file_key(path)
    except OSError:
        return None
    with _HEADER_LOCK:
        if key in _HEADERS:
            return _HEADERS[key]
    from PIL import Image
    try:
        with Image.open(key[0]) as im:
            text = im.tag_v2.get(270) if hasattr(im, 'tag_v2') else None
    except Exception:          # noqa: BLE001 - any unreadable file simply has no header
        text = None
    return remember_header(key, text)


def remember_header(key, text):
    """Store the header ``text`` of the file whose ``cache.file_key`` is ``key`` (so a reader that already has
    the file open, ``images._read``, saves ``read_header`` a second open). Returns its ``Header``."""
    h = parse_header(text)
    with _HEADER_LOCK:
        if len(_HEADERS) >= _HEADER_MAX:
            _HEADERS.pop(next(iter(_HEADERS)))
        _HEADERS[key] = h
    return h


_HEADERS = {}
_HEADER_MAX = 20000
_HEADER_LOCK = threading.Lock()


# ---- detectors and their calibration files -------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def detectors():
    with open(os.path.join(DATA, 'detectors.json'), encoding='utf-8') as f:
        d = json.load(f)
    d.pop('_about', None)
    return d


def detector(serial):
    """The calibration record of ``serial``, or None if the folder has none (or it is still pending)."""
    rec = detectors().get(serial)
    return None if rec is None or 'pending' in rec else rec


@functools.lru_cache(maxsize=None)
def _table_file(folder, vrf, te, retrigger):
    name = 'ratecorr_vrf_m0p%03d_thr_0p%03d%s.dat' % (round(abs(vrf) * 1000), round(te * 1000),
                                                       '_retrigger' if retrigger else '')
    a = np.loadtxt(os.path.join(DATA, folder, name))
    a.setflags(write=False)
    return a


def _bracket(grid, x):
    i = int(np.clip(np.searchsorted(grid, x), 1, len(grid) - 1))
    lo, hi = grid[i - 1], grid[i]
    return lo, hi, (x - lo) / (hi - lo)


def rate_table(vrf, te, folder='dec1775/ContinuousStandard_v1.1', retrigger=True):
    """(incoming, observed) in counts/s at (``vrf``, ``te``), bilinear between the four grid files.

    The four files share one incoming column; only the observed column is interpolated. Outside the grid
    the nearest cell is extrapolated linearly.
    """
    v0, v1, wv = _bracket(VRF_GRID, vrf)
    t0, t1, wt = _bracket(TE_GRID, te)
    a, b = _table_file(folder, v0, t0, retrigger), _table_file(folder, v1, t0, retrigger)
    c, d = _table_file(folder, v0, t1, retrigger), _table_file(folder, v1, t1, retrigger)
    obs = ((1 - wv) * (1 - wt) * a[:, 1] + wv * (1 - wt) * b[:, 1] + (1 - wv) * wt * c[:, 1]
           + wv * wt * d[:, 1])
    return a[:, 0], obs


def _monotonic(inc, obs):
    m = int(np.argmax(obs)) + 1      # past the maximum the counter paralyses: camserver uses the rising part
    return inc[:m], obs[:m]


def incoming(observed, vrf, te, **kw):
    """Incoming rate (counts/s) for an observed rate, as camserver's ``inc_LUT``."""
    inc, obs = _monotonic(*rate_table(vrf, te, **kw))
    return np.interp(observed, obs, inc)


def observed(incoming_rate, vrf, te, **kw):
    """The inverse of ``incoming``: the rate the counter sees for an incoming rate (below the maximum)."""
    inc, obs = _monotonic(*rate_table(vrf, te, **kw))
    return np.interp(incoming_rate, inc, obs)


def count_cutoff(exposure_s, vrf, te, **kw):
    """Camserver's ``Count_cutoff`` for these settings: T * inc_LUT(N_FULL / T) (not rounded)."""
    return exposure_s * float(incoming(N_FULL / exposure_s, vrf, te, **kw))


@dataclass(frozen=True)
class RateTable:
    """The rate-correction table a frame was corrected with, as identified from its ``Count_cutoff``."""
    vrf: float
    thr_over_e: float
    folder: str
    retrigger: bool
    residual_counts: float          # model cutoff minus the header's, at the solved Vrf

    def incoming(self, observed_rate):
        return incoming(observed_rate, self.vrf, self.thr_over_e, folder=self.folder, retrigger=self.retrigger)

    def observed(self, incoming_rate):
        return observed(incoming_rate, self.vrf, self.thr_over_e, folder=self.folder, retrigger=self.retrigger)

    def count_cutoff(self, exposure_s):
        return count_cutoff(exposure_s, self.vrf, self.thr_over_e, folder=self.folder, retrigger=self.retrigger)

    def loss(self, incoming_rate):
        """Fractional count loss 1 - observed/incoming at ``incoming_rate`` (counts/s)."""
        r = np.asarray(incoming_rate, float)
        return 1.0 - self.observed(r) / r


def solve_vrf(cutoff, exposure_s, te, folder='dec1775/ContinuousStandard_v1.1', retrigger=True):
    """The Vrf at which ``count_cutoff(exposure_s, Vrf, te)`` equals ``cutoff``; None outside the grid."""
    from scipy.optimize import brentq

    def f(v):
        return count_cutoff(exposure_s, v, te, folder=folder, retrigger=retrigger) - cutoff
    lo, hi = VRF_GRID[0], VRF_GRID[-1]
    try:
        return brentq(f, lo, hi, xtol=1e-9)
    except ValueError:              # no sign change: the cutoff is outside what the tables give
        return None


def identify_table(header, folder=None):
    """The ``RateTable`` of a frame, or None when the header lacks what it needs.

    Needs ``Count_cutoff``, the exposure time, the threshold and the energy (flat-field name or wavelength).
    ``folder`` defaults to the detector's own tables (by serial), else the dec1775 set.
    """
    if header is None or not header.count_cutoff or not header.exposure_s or header.thr_over_e is None:
        return None
    if folder is None:
        rec = detector(header.serial) if header.serial else None
        folder = rec['rate_tables'] if rec else 'dec1775/ContinuousStandard_v1.1'
    retrig = bool(header.retrigger) if header.retrigger is not None else True
    te = header.thr_over_e
    v = solve_vrf(header.count_cutoff, header.exposure_s, te, folder=folder, retrigger=retrig)
    if v is None:
        return None
    res = count_cutoff(header.exposure_s, v, te, folder=folder, retrigger=retrig) - header.count_cutoff
    return RateTable(vrf=round(v, 6), thr_over_e=te, folder=folder, retrigger=retrig, residual_counts=res)


# ---- flat field --------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=8)
def _ff_file(path):
    a = np.load(os.path.join(DATA, path))['ff'].astype(np.float64)
    a.setflags(write=False)
    return a


def flat_field(header, quantised=False):
    """The flat field of a frame, cut to the frame's rows (file orientation), or None if not in the folder.

    ``quantised`` gives round(FF * 1024) / 1024, the factor camserver multiplies by.
    """
    rec = detector(header.serial) if header is not None and header.serial else None
    if rec is None or not header.flat_field:
        return None
    ff = rec['flat_fields'].get(os.path.basename(header.flat_field))
    if ff is None:
        return None
    off = rec['ff_row_offset']
    a = _ff_file(ff['file'])[off:off + rec['frame_rows']]
    return quantise(a) if quantised else a.copy()


def quantise(ff):
    """round(FF * 1024) / 1024, rounding halves up (MEASURED: the 1/1024 grid; halves never occur in practice)."""
    return np.floor(np.asarray(ff, float) * 1024 + 0.5) / 1024


def camserver_mask(header):
    """Boolean mask (file orientation, the frame's rows) of camserver's bad-pixel mask, or None."""
    rec = detector(header.serial) if header is not None and header.serial else None
    if rec is None:
        return None
    off, n = rec['ff_row_offset'], rec['frame_rows']
    m = np.zeros((n, rec['file_columns']), bool)
    for r, c in rec['camserver_mask_file_pixels']:
        if off <= r < off + n:
            m[r - off, c] = True
    return m


@functools.lru_cache(maxsize=8)
def _presented_factors(serial, ff_name):
    """(FF, q) in the presented orientation for a detector and flat-field file, read-only; None if unknown."""
    h = Header(flat_field=ff_name, trim_file='p%s' % serial)
    ff = flat_field(h)
    if ff is None:
        return None
    ff = np.ascontiguousarray(presented(ff))
    q = quantise(ff)
    ff.setflags(write=False)
    q.setflags(write=False)
    return ff, q


def exact_flat_field(frame, header):
    """The frame with camserver's flat field applied exactly (#390): FF * round(stored / q) per pixel.

    Camserver stores round(q * c) with q the flat field on a 1/1024 grid, so wherever c < 1 / (2 |1 - q|)
    (34-171 counts for FF 0.985-1.013, every count at the module edge) the rounding undoes the flat field and
    the pixel reads c, not FF * c. round(stored / q) recovers c exactly where q >= 1, and within one count
    (unbiased) in a fraction |1 - q| of pixels where q < 1; multiplying by the exact FF then applies the flat
    field at every count and removes the 1/1024 quantisation (simulated over 0-3e5 counts: bias from up to
    +-1.5 % to 0.000 %).

    ``frame`` is presented (as ``images.read_pilatus`` gives it). Negative pixels (camserver's -2) and pixels
    with no flat field (FF 0) are left as stored. Returns ``frame`` itself when the frame has no camserver
    header or its flat field is not in ``data/pilatus`` (other detectors, other thresholds), else a new
    float64 array.
    """
    if header is None or not header.serial or not header.flat_field:
        return frame
    f = _presented_factors(header.serial, os.path.basename(header.flat_field))
    if f is None or f[0].shape != np.shape(frame):
        return frame
    ff, q = f
    s = np.asarray(frame, np.float64)
    ok = (s >= 0) & (q > 0)
    out = s.copy()
    out[ok] = ff[ok] * np.floor(s[ok] / q[ok] + 0.5)
    return out


# ---- saturation and rate bands (#389) -------------------------------------------------------------------

# The owner's choice (2026-12-02, #389, in place of 1.1e6 cps): per frame, HARD = 0.95 x Count_cutoff / T, and
# bands on the peak pixel's rate. The error left after camserver's correction is modelled as 15 % of the loss
# it corrects (the table's error taken as 5-15 % of the loss; the 200K at 10 keV, 4.5 keV, Vrf -0.121).
HARD_FRACTION = 0.95
BANDS = ((5e4, 'green', 'loss <= 1.1 %, <= 0.16 % left after correction'),
         (1.5e5, 'target', 'loss <= 3.3 %, <= 0.5 % left after correction'),
         (5e5, 'amber', 'loss <= 9.3 %, <= 1.4 % left after correction'),
         (math.inf, 'red', 'loss > 9.3 %, > 1.4 % left after correction'))
TARGET_CPS = BANDS[1][0]


def hard_cps(header):
    """0.95 x Count_cutoff / Exposure_time (counts/s per pixel), or None without them."""
    if header is None or not header.count_cutoff or not header.exposure_s:
        return None
    return HARD_FRACTION * header.count_cutoff / header.exposure_s


def band(rate_cps):
    """The band ('green', 'target', 'amber', 'red') of a pixel rate (counts/s); None if not finite."""
    r = float(rate_cps)
    if not np.isfinite(r):
        return None
    for top, name, _ in BANDS:
        if r <= top:
            return name
    return 'red'


def band_text(name):
    for _, n, text in BANDS:
        if n == name:
            return text
    return ''


def saturated(values, header, exact=None):
    """Boolean mask of the pixels whose counter was full (#389), for a presented frame.

    Camserver clamps a full counter at Count_cutoff - 1 and then multiplies by the flat field, so a saturated
    pixel reads round(q x (C - 1)): below C wherever FF < 1. Exact test (the frame's flat field known): the
    recovered integer c >= C - 2, where c = values / FF for frames read with the flat field exact (``exact``,
    default ``images.FLAT_FIELD_EXACT``) and round(values / q) for frames as stored. Otherwise the conservative
    values >= 0.95 x C. None without a ``Count_cutoff``.
    """
    if header is None or not header.count_cutoff:
        return None
    v = np.asarray(values, float)
    cut = header.count_cutoff
    f = None
    if header.serial and header.flat_field:
        f = _presented_factors(header.serial, os.path.basename(header.flat_field))
    if f is None or f[0].shape != v.shape:
        return v >= HARD_FRACTION * cut
    if exact is None:
        from . import images
        exact = images.FLAT_FIELD_EXACT
    ff, q = f
    with np.errstate(divide='ignore', invalid='ignore'):
        c = v / ff if exact else np.floor(v / q + 0.5)
    return np.where(ff > 0, c >= cut - 2, v >= HARD_FRACTION * cut)


# ---- counting uncertainty, saturated points included (#388) ---------------------------------------------

K_RATE = 0.15          # the rate-correction systematic as a fraction of the loss corrected (assumption: 5-15 %)
SIGMA_FORMS = ('conservative', 'dead-time')


@dataclass(frozen=True)
class PixelErrors:
    """Per-pixel value and uncertainty of a PILATUS3 frame (``pixel_uncertainty``); arrays of the frame's shape.

    ``value`` is FF x c (NaN where masked); ``sigma_stat`` the counting part (NaN where masked or saturated);
    ``sigma_rate`` the rate-correction systematic, kept apart (correlated between pixels at similar rates);
    ``saturated`` marks full counters, whose value is a lower bound; ``masked`` camserver's -2 pixels, the
    mask file's and those without a flat field; ``raw`` the counts the counter saw, n; ``loss`` 1 - n / c.
    """
    value: np.ndarray
    sigma_stat: np.ndarray
    sigma_rate: np.ndarray
    saturated: np.ndarray
    masked: np.ndarray
    raw: np.ndarray
    loss: np.ndarray
    exposure_s: float
    form: str


@dataclass(frozen=True)
class BoxErrors:
    """A box's sum (``box_uncertainty``). ``lower_bound`` when any pixel is saturated: then ``sigma_stat`` is
    NaN, ``saturated_fraction`` is the saturated pixels' share of ``value``, and the point is to be left out of
    stitching and fits by default (owner, 2026-12-02: "the counting uncertainty on saturated points is
    estimated and propagated reusably")."""
    value: float
    sigma_stat: float
    sigma_rate: float
    n_pixels: int
    n_saturated: int
    n_masked: int
    saturated_fraction: float
    peak_cps: float
    band: str

    @property
    def lower_bound(self):
        return self.n_saturated > 0


def _slope(table, obs_rate):
    """d incoming / d observed of the table at ``obs_rate`` (counts/s), from the table's own segments."""
    inc, obs = _monotonic(*rate_table(table.vrf, table.thr_over_e, folder=table.folder, retrigger=table.retrigger))
    i = np.clip(np.searchsorted(obs, obs_rate, side='right'), 1, len(obs) - 1)
    return (inc[i] - inc[i - 1]) / (obs[i] - obs[i - 1])


def pixel_uncertainty(values, header, table=None, exact=None, form='conservative', k=K_RATE, mask=None):
    """Value and uncertainty of every pixel of a presented PILATUS3 frame (#388), or None when the header or
    the frame's flat field is missing (the caller then keeps its own errors).

    Per pixel, from camserver's measured arithmetic (module docstring):
    - c = round(stored / q), or round(value / FF) for frames read with the flat field exact (``exact``,
      default ``images.FLAT_FIELD_EXACT``);
    - n = T x obs(c / T), the counts the counter saw (the table is one-to-one below its maximum); L = 1 - n / c;
    - sigma of c: ``form`` 'conservative' (default) g sqrt(n), g = d inc / d obs at n / T; 'dead-time'
      sqrt(c / (1 - L)). They agree within 3 % below 1e5 cps; the dispersion test of DATA_NEEDS settles it;
    - value FF x c; sigma_stat^2 = FF^2 sigma_c^2 + the roundings, each min(1/12, what it corrects^2): zero
      at low counts, where c = n and stored = c (as sqrt(stored) has always given 0 for an empty pixel), 1/12
      once the rate correction (c - n) or the flat field (|q - 1| c) moves the value by half a count; for
      exact values also the one-count slips where q < 1;
    - sigma_rate = k L value, separate;
    - saturated (c >= Count_cutoff - 2): the value is a lower bound, sigma_stat NaN.
    ``mask`` (presented, True = excluded) adds to camserver's -2 pixels.
    """
    if header is None or not header.count_cutoff or not header.exposure_s:
        return None
    if form not in SIGMA_FORMS:
        raise ValueError('form must be one of %s' % (SIGMA_FORMS,))
    f = _presented_factors(header.serial, os.path.basename(header.flat_field)) \
        if header.serial and header.flat_field else None
    s = np.asarray(values, float)
    if f is None or f[0].shape != s.shape:
        return None
    table = table or identify_table(header)
    if table is None:
        return None
    if exact is None:
        from . import images
        exact = images.FLAT_FIELD_EXACT
    ff, q = f
    t = float(header.exposure_s)
    masked = (s < 0) | ~(q > 0) | ~np.isfinite(s)
    if mask is not None:
        masked |= np.asarray(mask, bool)
    good = ~masked
    with np.errstate(divide='ignore', invalid='ignore'):
        c = np.where(good, np.floor((s / ff if exact else s / q) + 0.5), np.nan)
    sat = good & (c >= header.count_cutoff - 2)
    n = np.full(s.shape, np.nan)
    n[good] = t * table.observed(c[good] / t)
    with np.errstate(divide='ignore', invalid='ignore'):
        loss = np.where(good & (c > 0), 1.0 - n / c, 0.0)
        if form == 'conservative':
            g = np.ones(s.shape)
            g[good] = _slope(table, n[good] / t)
            sig_c = g * np.sqrt(np.maximum(n, 0.0))
        else:
            sig_c = np.sqrt(np.maximum(c, 0.0) / (1.0 - loss))
    value = np.where(good, ff * c, np.nan)
    # The two roundings. A rounding moves a value only where what it rounds is not already an integer: c =
    # round(T inc(n / T)) errs by at most the correction c - n, and stored = round(q c) by |q - 1| c. Each
    # variance is min(1/12, correction^2): 0 at low counts (c = n, stored = c), the uniform 1/12 once the
    # correction passes half a count. Where q < 1, recovering c slips one count in a fraction 1 - q, once
    # |q - 1| c reaches half a count.
    with np.errstate(invalid='ignore'):
        d1 = np.where(good, c - n, 0.0)
        d2 = np.where(good, (q - 1.0) * c, 0.0)
    r1, r2 = np.minimum(1 / 12, d1 ** 2), np.minimum(1 / 12, d2 ** 2)
    if exact:
        rounding = ff ** 2 * (r1 + np.maximum(0.0, 1 - q) * np.minimum(1.0, 4 * d2 ** 2))
    else:
        rounding = q ** 2 * r1 + r2
    sigma = np.sqrt(ff ** 2 * sig_c ** 2 + rounding)
    sigma = np.where(good & ~sat, sigma, np.nan)
    sigma_rate = np.where(good, k * loss * value, np.nan)
    return PixelErrors(value=value, sigma_stat=sigma, sigma_rate=sigma_rate, saturated=sat, masked=masked,
                       raw=n, loss=loss, exposure_s=t, form=form)


# #462: full counters of a frame whose flat field is not in lss_core/data/pilatus (a detector without a record).
SATURATION_Q_RANGE = (0.40, 1.07)   # q of camserver's 1/1024 grid that may occur: 2-0325's runs 0.426-1.054
SATURATION_TOL = 3.5                # counts of c: the rule's -2, plus stored's half-count rounding over q >= 0.40


def saturated_by_cutoff(values, header):
    """#462: the full counters of a frame as camserver stored it, from its header alone (no flat field), or None
    when the header gives no ``Count_cutoff``.

    A full counter stores round(q c) with c within 2 counts of ``Count_cutoff`` (``pixel_uncertainty``'s rule,
    c >= Count_cutoff - 2) and q the pixel's flat field on camserver's 1/1024 grid, so its stored value sits on
    one of the grid points k / 1024 x Count_cutoff, about Count_cutoff / 1024 counts apart. A pixel is marked
    when stored x 1024 / k, for the k nearest to it, lies within ``SATURATION_TOL`` counts of Count_cutoff, for
    k / 1024 in ``SATURATION_Q_RANGE``. Every full counter is marked. A pixel that is not full is marked too when
    its own value happens to fall on another q's grid point (about 7 values in each 1,200 of those above 0.4 x
    Count_cutoff, so a rate past 40 % of the counter's maximum): conservative, as the rate correction is steep
    there. Negative (masked) pixels are never marked."""
    if header is None or not header.count_cutoff:
        return None
    s = np.asarray(values, float)
    cut = float(header.count_cutoff)
    lo, hi = SATURATION_Q_RANGE
    with np.errstate(invalid='ignore'):
        k = np.floor(s * 1024.0 / cut + 0.5)
        cand = np.isfinite(s) & (k >= math.floor(lo * 1024)) & (k <= math.ceil(hi * 1024))
        c = np.where(cand, s * 1024.0 / np.where(cand, k, 1.0), 0.0)
    return cand & (np.abs(c - cut) <= SATURATION_TOL)


def frame_saturation(path, values):
    """#462: ``PixelErrors`` for a frame with a camserver header whose flat field is not in
    ``lss_core/data/pilatus`` but which has full counters (``saturated_by_cutoff``), so that its points are
    flagged and left out as a known detector's are (#388). Only ``saturated`` and ``masked`` (its negative pixels)
    carry information: ``value`` is the frame as stored, ``sigma_stat`` sqrt(value) (NaN at the full counters),
    ``sigma_rate``, ``raw`` and ``loss`` None, ``form`` 'saturation only'. None when the frame has no header, no
    Count_cutoff or no full counter."""
    h = read_header(path)
    sat = saturated_by_cutoff(values, h)
    if sat is None or not sat.any():
        return None
    s = np.asarray(values, float)
    masked = ~(s >= 0)
    with np.errstate(invalid='ignore'):
        sigma = np.where(~masked & ~sat, np.sqrt(np.maximum(s, 0.0)), np.nan)
    return PixelErrors(value=np.where(masked, np.nan, s), sigma_stat=sigma, sigma_rate=None, saturated=sat,
                       masked=masked, raw=None, loss=None, exposure_s=float(h.exposure_s or 1.0),
                       form='saturation only')


def box_uncertainty(pe, box):
    """Sum of a box of ``PixelErrors`` (#388). ``box`` = (r0, r1, c0, c1) numpy slices, or a boolean mask.

    value = sum of the unmasked pixels; sigma_stat^2 = sum of sigma_stat^2 (NaN when any pixel is saturated:
    the value is then a lower bound); sigma_rate = sum of sigma_rate (fully correlated, conservative); masked
    pixels are left out and counted."""
    if isinstance(box, tuple):
        sel = np.zeros(pe.value.shape, bool)
        r0, r1, c0, c1 = box
        sel[r0:r1, c0:c1] = True
    else:
        sel = np.asarray(box, bool)
    use = sel & ~pe.masked
    v = pe.value[use]
    total = float(np.sum(v)) if v.size else 0.0
    nsat = int(np.sum(pe.saturated[use]))
    sig = float(np.sqrt(np.sum(pe.sigma_stat[use] ** 2))) if nsat == 0 else math.nan
    frac = float(np.sum(pe.value[use & pe.saturated]) / total) if nsat and total > 0 else 0.0
    peak = float(np.max(v)) / pe.exposure_s if v.size else 0.0
    return BoxErrors(value=total, sigma_stat=sig, sigma_rate=float(np.sum(pe.sigma_rate[use])),
                     n_pixels=int(use.sum()), n_saturated=nsat, n_masked=int(np.sum(sel & pe.masked)),
                     saturated_fraction=frac, peak_cps=peak, band=band(peak))


_ERRORS = None
_ERRORS_LOCK = threading.Lock()


def _errors_cache():
    global _ERRORS
    with _ERRORS_LOCK:
        if _ERRORS is None:
            from .cache import MemoryCache, default_budget_bytes
            _ERRORS = MemoryCache(default_budget_bytes() // 4)
        return _ERRORS


def frame_errors(path, values):
    """``pixel_uncertainty`` of the frame in ``path`` read with the flat field exact (``values``, as
    ``images.read_pilatus`` returns it), conservative form, cached per file like the frames: about 5 ms a
    frame to compute, and the window reads every selected frame again at each selection. ``raw`` and ``loss``
    are left out (None) to keep the cache small. None for a frame without a camserver header or a flat field
    in ``lss_core/data/pilatus``."""
    def load(p):
        pe = pixel_uncertainty(values, read_header(p), exact=True)
        if pe is None:
            return _NO_ERRORS
        for a in (pe.value, pe.sigma_stat, pe.sigma_rate, pe.saturated, pe.masked):
            a.setflags(write=False)             # shared through the cache
        return PixelErrors(value=pe.value, sigma_stat=pe.sigma_stat, sigma_rate=pe.sigma_rate,
                           saturated=pe.saturated, masked=pe.masked, raw=None, loss=None,
                           exposure_s=pe.exposure_s, form=pe.form)
    out = _errors_cache().get_or_load(path, load, lambda e: 0 if e is _NO_ERRORS else sum(
        a.nbytes for a in (e.value, e.sigma_stat, e.sigma_rate, e.saturated, e.masked)))
    return None if out is _NO_ERRORS else out


_NO_ERRORS = object()


# ---- per-pixel mask tiers (#391) ------------------------------------------------------------------------

# Measured on 887 frames (4.5 keV) and the 4.5 keV flat field of the 200K (S/N 2-0325), 2026-12-02. File
# coordinates of the 195 x 487 module. A pixel takes the lowest tier that applies; 0 = none (TIER_NONE).
TIER_NONE = 99
TIERS = {
    0: 'camserver bad-pixel mask (-2 in every frame): excluded everywhere',
    1: 'module edge, 2 pixels deep (FF 0.60, 0.75; 1 count wrong in 25-40 % of cases, low counts up to +59 % '
       'high): excluded everywhere',
    2: 'edge ramp, 2-7 pixels from the edge (FF 0.86-0.99; large corrections of unknown accuracy): excluded '
       'from background boxes, allowed in a signal box',
    3: 'chip-boundary triplets (larger pixels, FF about 0.98, charge sharing): not masked; a warning when a '
       'signal box touches one',
    4: 'interior pixel (outside tiers 0-3) with FF > 1.032 or < 0.847: corrected by the flat field; information '
       'only (76 at 4.5 keV; the 164 of the 2026-12-02 survey included the edge ramp)',
}
CHIP_COLUMNS = tuple(c for start in (59, 120, 181, 242, 303, 364, 425) for c in range(start, start + 3))
CHIP_ROWS = (96, 97, 98)
EDGE_DEPTH = 2
RAMP_DEPTH = 8           # tier 2: distance 2..7 from the module edge
T4_LIMITS = (0.847, 1.032)


@functools.lru_cache(maxsize=8)
def _tiers_file(serial, ff_name):
    rec = detector(serial)
    if rec is None:
        return None
    n_rows, n_cols = rec['frame_rows'], rec['file_columns']
    rows = np.arange(n_rows)[:, None]
    cols = np.arange(n_cols)[None, :]
    dist = np.minimum(np.minimum(rows, n_rows - 1 - rows), np.minimum(cols, n_cols - 1 - cols))
    t = np.full((n_rows, n_cols), TIER_NONE, np.int16)
    h = Header(flat_field=ff_name, trim_file='p%s' % serial)
    ff = flat_field(h) if ff_name else None
    if ff is not None:
        interior = dist >= RAMP_DEPTH
        t[interior & ((ff > T4_LIMITS[1]) | (ff < T4_LIMITS[0]))] = 4
    chip = np.zeros_like(t, bool)
    chip[:, list(CHIP_COLUMNS)] = True
    chip[list(CHIP_ROWS), :] = True
    t[chip] = 3
    t[(dist >= EDGE_DEPTH) & (dist < RAMP_DEPTH)] = 2
    t[dist < EDGE_DEPTH] = 1
    cam = camserver_mask(h)
    if cam is not None:
        t[cam] = 0
    t.setflags(write=False)
    return t


def mask_tiers(header, oriented='presented'):
    """The tier (0-4, ``TIER_NONE`` elsewhere) of every pixel of a frame of this detector, or None for a
    detector without a record (#391). ``oriented``: 'presented' (as ``images.read_pilatus``) or 'file'."""
    if header is None or not header.serial:
        return None
    t = _tiers_file(header.serial, os.path.basename(header.flat_field) if header.flat_field else '')
    if t is None:
        return None
    return presented(t) if oriented == 'presented' else t


def excluded(tiers, role='signal'):
    """Boolean mask of pixels left out of a box of this ``role`` ('signal' or 'background'): tiers 0 and 1
    everywhere, tier 2 from background boxes."""
    t = np.asarray(tiers)
    if role == 'background':
        return t <= 2
    if role == 'signal':
        return t <= 1
    raise ValueError("role must be 'signal' or 'background'")


def touches_chip_boundary(tiers, box):
    """True when the box (r0, r1, c0, c1) holds a tier-3 pixel: the warning of #391."""
    r0, r1, c0, c1 = box
    return bool(np.any(np.asarray(tiers)[r0:r1, c0:c1] == 3))


def presented(a):
    """A file-oriented array in the orientation ``images.read_pilatus`` presents frames (rot90 by 3)."""
    return np.rot90(np.asarray(a), 3)


def file_oriented(a):
    """The inverse of ``presented``."""
    return np.rot90(np.asarray(a), 1)


def simulate_stored(raw_counts, exposure_s, table, ff):
    """What camserver stores for true ``raw_counts`` (counts seen by the counter, per pixel) — the measured
    arithmetic, for tests and studies. Counters at or above N_FULL are clamped at Count_cutoff - 1."""
    raw = np.asarray(raw_counts, float)
    cut = round(table.count_cutoff(exposure_s))
    c = np.floor(exposure_s * table.incoming(raw / exposure_s) + 0.5)
    c = np.where(raw >= N_FULL, cut - 1, np.minimum(c, cut - 1))
    return np.floor(quantise(ff) * c + 0.5)
