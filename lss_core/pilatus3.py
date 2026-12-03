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
    return _read_header(key)


@functools.lru_cache(maxsize=4096)
def _read_header(key):
    from PIL import Image
    path = key[0]
    try:
        with Image.open(path) as im:
            text = im.tag_v2.get(270) if hasattr(im, 'tag_v2') else None
    except Exception:          # noqa: BLE001 - any unreadable file simply has no header
        return None
    return parse_header(text)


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
