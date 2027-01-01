"""Burn tests: does the sample change while the same spot stays in the beam?
(owner, 2026-11-21; F22a 3-4, P30).

A burn scan repeats one point (same Qz, same detector angle) and takes a
frame each time. The reader measures per frame

- reflectivity geometry (Det_Th ≈ 0): the reflected intensity, background-
  subtracted ROI per monitor count (the Ref Patch arithmetic,
  ``Experiment.reflectivity`` on the one scan);
- GID geometry: the strongest peak of the frame's horizontal profile (the
  rows where the mean frame's signal is summed, ``signal_rows``; all rows
  before 2026-11-24; per monitor, x in Qxy with the pinhole distance), fitted
  with ``lss_core.fitcore.peaks``: its integrated intensity, position and FWHM. The
  peak is found automatically on the mean of the frames (F22a 4: "largest
  peak by default"), or taken in a typed Qxy range (the override);

and fits each quantity over time with ``lss_core.trends`` (constant,
linear, exponential, double exponential, compared by AICc).

Errors: for GID the trends use the frames' errors only as relative
weights, their scale from the scatter of the frames about the most
general model (``trends.compare(errors='scatter')``): a relative change is
what matters, and the absolute σ of a sum, centroid or width is not
trusted (owner, 2026-11-21). Reflectivity keeps the counting errors.

Time (owner, 2026-11-21: the shutter closes between exposures by
default; wall time is better): ``time='clock'`` (default) measured start
times; ``time='exposure'`` the counting time alone. Details: since the first frame's exposure began, at the middle of each
frame's exposure. ``time='exposure'``: the counting time
accumulated, Σ Seconds of the earlier frames + half the frame's own, i.e.
the time the spot was certainly in the beam; ``time='clock'``: measured
start times (Tstart, or Epoch differences in older files) + half the
count time, which includes the overhead between frames (default) (shutter state
during it not recorded). Without per-point times, clock falls back to
exposure and says so.

What the change is measured against: the intensity and the width
relative to their own value at t = 0; the position against the peak's
width (a shift of 5 % of the FWHM), since a relative change of a Qxy near
1.5 Å⁻¹ means nothing. Whether a position change matters is the user's
judgment (owner, 2026-11-21): the position is shown, but it sets the
limit only when asked (``limit_quantities``).

Which scans are burn scans: by the standard of the beamline (owner,
2026-11-21), an ``ascan ih`` that does not move (start = end);
``lss_core.series.is_burn``.
"""
import math
from contextlib import closing
from dataclasses import dataclass, field, replace

import numpy as np

from lss_core import plotstyle as S        # the drawing's widths, read at call time (the line weight is a preference)

from .fitcore import peaks as peakmod
from . import procpool
from . import trends

QUANTITIES = {'reflectivity': ('intensity',), 'gid': ('intensity', 'centre', 'fwhm'),
              'fluorescence': ('intensity',)}
LABELS = {'intensity': 'Intensity', 'centre': 'Position', 'fwhm': 'FWHM', 'shoulder': 'Shoulder'}
DEFAULT_FIT = peakmod.FitOptions(shape='gaussian', background='linear', n_peaks=1)


@dataclass
class BurnResult:
    """One burn scan: per-frame values and their trend comparisons.
    ``values``: {quantity: (y, sigma)}; ``trends``: {quantity:
    trends.TrendComparison}; ``window``: the Qxy range fitted (GID);
    ``reference``: the fit of the mean profile that chose it."""
    scan: int
    kind: str                     # 'reflectivity' or 'gid'
    t: np.ndarray
    time: str
    points: list
    values: dict = field(default_factory=dict)
    trends: dict = field(default_factory=dict)
    window: tuple = None
    reference: object = None
    frame_fits: list = field(default_factory=list)
    profiles: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    threshold: float = 0.05
    seconds: np.ndarray = None    # count time of each frame
    rows: tuple = None            # GID: the detector rows summed (first, last), both included
    limit_quantities: tuple = ('intensity', 'fwhm')   # what sets the limit (position: the user's choice)
    axis: str = 'time'            # what the trends are fitted against: 'time' or 'dose' (F98)
    dose: np.ndarray = None       # the dose since the first frame began, at the middle of each (lss_core.dose)
    dose_unit: str = ''
    dose_total: float = None      # to the end of the last frame
    dose_scale: float = 1.0       # dose and dose_total are in units of this many (dose.engineering_scale)
    dose_notes: list = field(default_factory=list)
    companion: dict = None        # the other GID reading (COMPANION): estimator, values, trends, reference (#143)
    first_frame: dict = field(default_factory=dict)   # #188: {quantity: first_frame_check's dict} when flagged
    dynamics: object = None       # a fluorescence burn: its lss_core.dynamics.DynamicsResult (burn_fluorescence)
    provenance: object = field(default=None, repr=False, compare=False)   # lss_core.prereduce.Provenance (#938): the
    #                               settings and each frame's (or spectrum's) factors the burn's values were made with

    @property
    def x(self):
        """The axis the trends are fitted against: ``t``, or ``dose`` on the dose axis."""
        return self.dose if self.axis == 'dose' else self.t

    def x_unit(self):
        return self.dose_unit if self.axis == 'dose' else 's'

    def span(self):
        """The axis from 0 to the end of the last frame: ``duration()``, or the dose."""
        return float(self.dose_total) if self.axis == 'dose' else self.duration()

    def safe_time(self, quantities=None):
        """(time, quantity): the shortest confident time to a ``threshold``
        change over ``quantities`` (default ``limit_quantities``: intensity
        and width; the position only when the user asks) (math.inf: none
        within the horizon). On the dose axis, a dose (``x_unit()``)."""
        best = (math.inf, '')
        use = self.limit_quantities if quantities is None else quantities
        for q, c in self.limit_trends().items():
            if q not in use:
                continue
            if c.change is not None and np.isfinite(c.change.confident) and c.change.confident < best[0]:
                best = (c.change.confident, q)
        return best

    def limit_judged(self, quantities=None):
        """Whether a change time was estimated for any of the limit's quantities (``safe_time``'s): False when
        no trend could be fitted (e.g. every frame empty, #450 check D). Then an infinite ``safe_time`` means no
        limit, not "no change within the horizon"."""
        use = self.limit_quantities if quantities is None else quantities
        return any(c.change is not None for q, c in self.limit_trends().items() if q in use)

    def choose(self, quantity, model):
        """The user's model for ``quantity``'s change time (the owner,
        2026-11-28: "let the user decide which is correct"); None goes back
        to the criterion's. The limit follows (safe_time)."""
        return self.trends[quantity].choose(model)

    def choices(self):
        """{quantity: model} the user chose."""
        return {q: c.chosen for q, c in self.trends.items() if getattr(c, 'chosen', '')}

    def block_residuals(self, quantity, n=None, step=None):
        """``trends.block_residuals`` of one quantity against this burn's times (#716): the residuals of straight
        lines through windows of ``n`` frames (default trends.BLOCK_POINTS, 6) sliding by ``step`` (default
        trends.BLOCK_STEP, 1: the owner's sliding windows; ``step=n`` for back-to-back blocks) with their counting
        errors, and the pooled χ²/dof against counting. KeyError for a quantity the burn has no values of."""
        y, s = self.values[quantity]
        return trends.block_residuals(self.t, y, s, n=trends.BLOCK_POINTS if n is None else n,
                                      step=trends.BLOCK_STEP if step is None else step)

    def limit_trends(self):
        """The trends the limit (``safe_time``) comes from: the headline's
        (since 2026-11-29, the owner); with LIMIT_FROM set, that reading's
        when it is beside a separated headline (the interim rule of
        2026-11-28, before the timescale bound of #219/#224)."""
        c = self.companion
        if LIMIT_FROM and c and c.get('estimator') == LIMIT_FROM and self.reading() in SEPARATED_ESTIMATORS:
            return c['trends']
        return self.trends

    def limit_from(self):
        """The estimator the limit comes from ('' outside GID)."""
        return LIMIT_FROM if self.limit_trends() is not self.trends else self.reading()

    def duration(self):
        """Seconds from the first exposure's start to the last one's end
        (each t is the middle of its exposure, the first begins at 0)."""
        if not len(self.t):
            return 0.0
        half = self.seconds[-1] / 2 if self.seconds is not None else self.t[0]
        return float(self.t[-1] + half)

    def stable(self):
        """True when every quantity is better described by a constant."""
        v = [c.stable for c in self.trends.values() if c.stable is not None]
        return bool(v) and all(v)

    def summary(self):
        lines = ['Burn test, scan %d (%s), %d frames over %.0f s (%s time)'
                 % (self.scan, self.kind, len(self.t), self.duration(), self.time)]
        if self.axis == 'dose':
            lines[0] += ', %.3g %s (against dose)' % (self.dose_total, self.dose_unit)
        for q, c in self.trends.items():
            lines.append(c.summary())
        t, q = self.safe_time()
        if q:
            lines.append('limit: %s, %.0f%% change in ≥ %.3g %s (%.0f%% confidence)%s'
                         % (LABELS.get(q, q), 100 * self.threshold, t, self.x_unit(),
                            100 * self.limit_trends()[q].change.confidence,
                            ', from the %s reading' % ESTIMATOR_NAMES.get(self.limit_from(), self.limit_from())
                            if self.limit_trends() is not self.trends else ''))
        if self.companion:
            lines.append(companion_text(self))
        return '\n'.join(lines)

    def reading(self):
        """The estimator of the headline reading ('' outside GID)."""
        return (self.reference or {}).get('estimator', '') if isinstance(self.reference, dict) else ''

    def table(self):
        """Rows for the workbook's Fits sheet: one per quantity and model (``trends.trend_rows``)."""
        return trends.trend_rows(self.trends.items())

    def save(self, name, source=''):
        """Write the burn test as the old GUI's burn test Export writes it (burntabs.exportBurn, F95 B9; File ›
        Export… of a Dynamics page's burn test on show, #961 row 8): ``<name>_burn.txt``, the values over time (and
        dose) with their errors (``data``) under a line naming ``source`` (the SPEC file's name), the scan, the kind
        and the notes, and ``<name>_burn_trends.txt``, every model's fit and the change time (``table``). Returns
        the two paths."""
        cols, arr = self.data()
        head = '%s S# %d, %s burn; %s' % (source, self.scan, self.kind, '; '.join(self.notes) or 'no notes')
        return trends.save_pair(name, '_burn', head, cols, arr, self.table(),
                                '%s S# %d: the trend fits (one row per quantity and model)' % (source, self.scan))

    def data(self, quantities=('intensity', 'centre', 'fwhm')):
        """(columns, array): time and each of ``quantities`` it has, with its
        error. The shoulder's amplitude ('separated', the default since
        2026-11-28) is left out unless asked for: the workbook holds 8 columns
        per data vector, and its trend is in the trends table."""
        cols = ['time_s']
        arr = [self.t]
        if self.axis == 'dose':          # the time axis's files are as before
            cols.append('dose_' + self.dose_unit.replace(' ', '_').replace('/', '_per_'))
            arr.append(self.dose)
        for q, (y, s) in self.values.items():
            if quantities is not None and q not in quantities:
                continue
            cols += [q, q + '_err']
            arr += [y, s]
        return cols, np.column_stack(arr)


AXES = ('time', 'dose')


def frame_times(columns, point_times, points, time='clock'):
    """(t, note): seconds since the first selected frame's exposure began,
    at the middle of each frame's exposure (module docstring)."""
    points = list(points)
    sec = columns.get('Seconds')
    sec = np.asarray(sec, float) if sec is not None else None
    if time not in ('exposure', 'clock'):
        raise ValueError("time %r: 'exposure' or 'clock'" % time)
    if sec is None:
        return np.arange(len(points), dtype=float), 'no Seconds column: frame number used as time'
    s = sec[points]
    if (time == 'clock' and point_times is not None and point_times.format in ('new', 'old')
            and point_times.start is not None):
        st = np.asarray(point_times.start, float)[points]
        return st - st[0] + s / 2, 'clock: measured start times + half the count time (%s)' % point_times.format
    note = 'exposure: counting time accumulated, at the middle of each frame'
    if time == 'clock':
        note = 'exposure: clock asked, but the scan has no per-point times; counting time accumulated'
    return np.concatenate([[0.0], np.cumsum(s)[:-1]]) + s / 2, note


# A burn test is a GID burn above this detector angle, a reflectivity burn
# at or below it (owner, 2026-11-23, Q10/F87: "Det_Th > 2°", not the 1°
# proposed; until then any Det_Th above 0.001° counted as GID). A macro role
# indicator, when the beamline macros write one, is to take precedence.
GID_BURN_MIN_DTH_DEG = 2.0


def is_gid(dth_deg):
    """A GID burn: Det_Th (degrees) above GID_BURN_MIN_DTH_DEG."""
    return abs(float(dth_deg)) > GID_BURN_MIN_DTH_DEG


def scan_dth_deg(scan, point=0):
    """Det_Th (degrees) of ``scan`` (a scan of lss_core.experiment: ``columns``, ``parameters``) at ``point``, as
    Experiment.burn reads it: the Det_Th column, else 2θ from the H and K columns and the wavelength. KeyError where
    neither is there (the window's routing then reads the header's Det_Th)."""
    cols = scan.columns
    if 'Det_Th' in cols:
        return float(cols['Det_Th'][point])
    return float(np.degrees(2.0 * np.arcsin(np.sqrt(cols['H'][point] ** 2 + cols['K'][point] ** 2)
                                            * scan.parameters['Wavelength'] / 4.0 / np.pi)))


# Experiment.burn's defaults a recipe leaves out (the estimator is always written, #143)
SCRIPT_DEFAULTS = (('time', 'clock'), ('threshold', 0.05), ('slit', (21, 11)), ('bg_offset', 0.5), ('direction', 'H'))


def script(scan, kw, every_point=None, extra='', choices=None):
    """A burn test's recipe, the Script pane's and the saved item's (#145; moved from the main window's
    burnShowScan): ``burn = exp.burn(scan, ...)`` with the keywords ``kw`` that are not Experiment.burn's defaults
    (``SCRIPT_DEFAULTS``, every trend model), ``points`` only where they are not ``every_point`` (the scan's frames),
    ``choose`` the user's models (``choices``, #219), then ``extra`` (the error model's keyword,
    lss_core.errors.script_kw), and ``print(burn.summary())``."""
    from . import trends
    args = dict(kw)
    if tuple(args.get('models', ())) == trends.MODELS:
        args.pop('models')
    for k, v in SCRIPT_DEFAULTS:
        if args.get(k) == v:
            args.pop(k)
    if every_point is not None and args.get('points') == list(every_point):
        args.pop('points')
    if choices:
        args['choose'] = choices
    head = 'from lss_core.fitcore.peaks import FitOptions\n' if 'fit' in args else ''
    return head + 'burn = exp.burn(%d%s%s)\nprint(burn.summary())' % (
        scan, ''.join(', %s=%r' % (k, v) for k, v in args.items()), ', ' + extra if extra else '')


# The burn dialog's choices. The owner, 2026-11-28 (#143): "Report both, with the best one as default", that is
# 'separated' as the default reading (it falls back to 'stretched' where no shoulder is kept, #191), with the
# other reading reported beside it (COMPANION; Experiment.burn). measure_gid's own default stays 'stretched'.
ESTIMATORS = ('separated', 'stretched', 'moments', 'fit')
DEFAULT_ESTIMATOR = 'separated'
COMPANION = {'separated': 'stretched', 'separated_held': 'stretched', 'stretched': 'separated'}
# The limit (safe time, the timeline's dose scale) came from the stretched reading beside a separated one from
# 2026-11-28 until the trend fits' timescale bound (#224); since 2026-11-29 (the owner: "Follow separated now") it
# follows the headline reading like the verdicts. '' : the headline's; a reading's name: that reading when beside.
LIMIT_FROM = ''
# P44 (2026-11-27): the broad shoulder separated from the peak, its amplitude free per frame ('separated') or
# held at 1 ('separated_held', a check; scripts only).
SEPARATED_ESTIMATORS = ('separated', 'separated_held')
SHOULDER_MAX_HEIGHT_ERROR = 0.5   # separate_shoulder: a shoulder whose height is known to worse than ±50 % is refused (#187)
SEPARATE_CORE = 1.5           # separate_shoulder: the shoulder is fitted outside ±1.5 FWHM of the peak
# The names until 2026-11-27 (owner: "too opaque"), still accepted everywhere a name is read, so saved
# workbooks, preferences and scripts keep working: 'template', 'split', 'split_fixed'.
ALIASES = {'template': 'stretched', 'split': 'separated', 'split_fixed': 'separated_held'}
# What the reader and the studies call each estimator.
ESTIMATOR_NAMES = {'stretched': 'shoulder stretched with the peak', 'separated': 'shoulder separated',
                   'separated_held': 'shoulder separated and held', 'moments': 'moments (legacy)',
                   'fit': 'one-Gaussian fit'}


def canonical(estimator):
    """An estimator's name today: an old name (``ALIASES``) becomes the new one; others are unchanged."""
    return ALIASES.get(estimator, estimator)

ROWS_FRACTION = 0.1        # signal_rows: the peak's row profile above this fraction of its maximum
ROWS_PAD = 2               # rows added on each side
ROWS_MIN_SIGNIFICANCE = 5.0   # the column peak and the row profile's maximum over their noise; below, no rows


def _noise(y):
    """Robust point-to-point noise of a profile: the median absolute
    difference of neighbours, as a standard deviation of one point."""
    d = np.diff(np.asarray(y, float))
    return float(1.4826 * np.median(np.abs(d - np.median(d))) / math.sqrt(2)) if d.size else 0.0


def _smooth(y, n=5):
    k = np.ones(n) / n
    return np.convolve(np.pad(y, n // 2, mode='edge'), k, mode='valid')


def signal_rows(mean, fraction=ROWS_FRACTION, pad=ROWS_PAD):
    """(first, last) detector rows of a GID burn where the mean frame's
    signal is (owner, 2026-11-23, Q-BURN-6: "GID-burn detector rows default
    from the mean frame"), both included; None when no peak stands out
    (then all rows are summed, as before).

    ``mean``: the mean of the burn's frames per monitor count, rows ×
    columns. The rule:

    1. a 3 × 3 median of the mean frame, so that a hot pixel is not a peak;
    2. the column profile (summed over rows) less its median: the peak's
       columns are the run around the strongest column above half its
       height, widened by that run's width on each side;
    3. the row profile of those columns less as many columns of each row's
       median (the background beside the peak), smoothed over 5 rows: the
       peak's own profile along the rows (β);
    4. the rows: the run around that profile's maximum where it stays above
       ``fraction`` of the maximum, widened by ``pad`` rows, inside the
       frame. For a rod falling exponentially with β, a fraction of 0.1
       keeps 90 % of its counts and leaves out rows of background only
       (below the horizon, above where the rod has faded).

    The peak is the strongest in the mean frame, as the burn's own
    automatic choice is; with a typed Qxy range the rows are still this
    peak's."""
    from scipy.ndimage import median_filter
    a = np.nan_to_num(np.asarray(mean, float))
    m = median_filter(a, size=3, mode='nearest')
    nrows, ncols = m.shape
    cp = m.sum(axis=0)
    cp = cp - np.median(cp)
    c = int(np.argmax(cp))
    cu = a.sum(axis=0)                  # noise from the unfiltered frame (the median correlates neighbours)
    if cp[c] <= 0 or cp[c] < ROWS_MIN_SIGNIFICANCE * _noise(cu):
        return None
    lo = c
    while lo > 0 and cp[lo - 1] > cp[c] / 2:
        lo -= 1
    hi = c
    while hi < ncols - 1 and cp[hi + 1] > cp[c] / 2:
        hi += 1
    w = hi - lo + 1
    cols = np.arange(max(lo - w, 0), min(hi + w, ncols - 1) + 1)
    rp = _smooth(m[:, cols].sum(axis=1) - len(cols) * np.median(m, axis=1))
    raw = a[:, cols].sum(axis=1) - len(cols) * np.median(a, axis=1)
    r = int(np.argmax(rp))
    if rp[r] <= 0 or rp[r] < ROWS_MIN_SIGNIFICANCE * _noise(raw) / math.sqrt(5):     # the 5-row mean's noise
        return None
    top = fraction * rp[r]
    a = r
    while a > 0 and rp[a - 1] > top:
        a -= 1
    b = r
    while b < nrows - 1 and rp[b + 1] > top:
        b += 1
    return max(a - pad, 0), min(b + pad, nrows - 1)


def _illuminated(y, frac=0.05, inset=2):
    """(first, last) index of the lit part of a profile: above ``frac`` of
    its maximum or half its median, whichever is lower, ``inset`` points in
    from the edges of the frame's shadow. The median term (2026-11-24) keeps
    the lit floor lit beside a peak more than 20 times stronger, which the
    maximum alone would leave out (the window then shrank to the peak); it
    changes nothing where the floor is above 10 % of the maximum (NX 14, 15:
    12-15 %)."""
    idx = np.flatnonzero(y > min(frac * np.nanmax(y), 0.5 * np.nanmedian(y)))
    if idx.size < 2 * inset + 5:
        return 0, len(y) - 1
    return int(idx[0] + inset), int(idx[-1] - inset)


def _baseline(x, y, k=3):
    """The straight line through the means of the first and last ``k``
    points (the legacy burn test's background)."""
    xl, xr = np.mean(x[:k]), np.mean(x[-k:])
    yl, yr = np.mean(y[:k]), np.mean(y[-k:])
    return yl + (yr - yl) * (x - xl) / (xr - xl) if xr != xl else np.full_like(x, yl)


def _baseline_net_weights(x, k=3):
    """c with ``sum(y - _baseline(x, y, k)) == c @ y`` for every y: the baseline is linear in y, so the net sum's
    error is exactly ``sqrt(sum(c**2 s**2))`` (#448). Each of the first and last ``k`` points enters the baseline
    with weight 1/k, through the line's value at every x."""
    x = np.asarray(x, float)
    n = len(x)
    c = np.ones(n)
    xl, xr = np.mean(x[:k]), np.mean(x[-k:])
    t = (x - xl) / (xr - xl) if xr != xl else np.zeros(n)
    head, tail = np.arange(n)[:k], np.arange(n)[-k:]
    c[head] -= np.sum(1.0 - t) / len(head)
    c[tail] -= np.sum(t) / len(tail)
    return c


def _half_width(x, y):
    """FWHM of a peak-only profile by walking down from its maximum."""
    k = int(np.argmax(y))
    half = y[k] / 2
    i = k
    while i > 0 and y[i] > half:
        i -= 1
    j = k
    while j < len(y) - 1 and y[j] > half:
        j += 1
    xl = x[i] + (half - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i]) if y[i + 1] != y[i] else x[i]
    xr = x[j - 1] + (y[j - 1] - half) * (x[j] - x[j - 1]) / (y[j - 1] - y[j]) if y[j - 1] != y[j] else x[j]
    return float(xr - xl)


def choose_window(x, mean, err, qxy_range=None, options=None):
    """(low, high) of Qxy around the strongest peak of the mean profile
    (3 FWHM each side, kept inside the lit columns), or ``qxy_range``."""
    lo_i, hi_i = _illuminated(mean)
    if qxy_range is not None:
        return (min(qxy_range), max(qxy_range)), None
    o = options or DEFAULT_FIT
    found = peakmod.find_peaks(x[lo_i:hi_i + 1], mean[lo_i:hi_i + 1], err[lo_i:hi_i + 1],
                               max_peaks=3, min_prominence=o.min_prominence)
    if not found:
        raise ValueError('no peak stands %.1f sigma above the background in the mean profile'
                         % o.min_prominence)
    pk = max(found, key=lambda d: d['height'])
    lo = max(pk['centre'] - 3 * pk['fwhm'], x[lo_i])
    hi = min(pk['centre'] + 3 * pk['fwhm'], x[hi_i])
    return (float(lo), float(hi)), pk


def separate_shoulder(x, shape, centre, fwhm, core=SEPARATE_CORE, why=None):
    """Separate the mean shape (what stretched fits) into a broad shoulder and the peak (P44,
    2026-11-27). A Gaussian plus a line is fitted to ``shape`` (the mean
    profile less its chord) outside |x − centre| < core·fwhm, where the peak
    has fallen to nothing; the shoulder S is that Gaussian, the peak
    P = shape − Gaussian − line (the line goes to each frame's own straight
    background). The Gaussian must be wider than the peak (σ ≥ 1.5 FWHM).

    Returns (S, P, params), params (height, centre, σ) of the shoulder; or
    (zeros, shape, None) when fewer than 8 points lie outside the core, the
    fit fails or finds no shoulder: separated is then stretched.

    Not a shoulder (#187, 2026-11-27), also (zeros, shape, None): a Gaussian
    whose height is not determined by the points beside the peak (its
    relative error from the fit's covariance above SHOULDER_MAX_HEIGHT_ERROR).
    That happens when the Gaussian is much broader than the window, where it
    is only a curvature and its height trades off against the line: S, its
    area and B then mean nothing. A broad shoulder that the points do pin
    down is kept, however tall or wide (synthetic: σ up to 0.10 against a
    window half-width of 0.048, heights to ±25 %). The fit itself is
    unchanged, so every kept shoulder gives the same numbers as before.
    ``why``: a list; the reason a fit was refused is appended to it."""
    from scipy.optimize import curve_fit
    x = np.asarray(x, float)
    shape = np.asarray(shape, float)
    out = np.abs(x - centre) > core * fwhm
    none = (np.zeros_like(shape), shape, None)
    if np.sum(out) < 8 or not fwhm > 0:
        return none

    def g(xx, h, m, sg, a, b):
        return h * np.exp(-0.5 * ((xx - m) / sg) ** 2) + a + b * (xx - centre)
    h0 = max(float(np.max(shape[out])), 1e-12)
    span = float(x[-1] - x[0])
    try:
        p, cov = curve_fit(g, x[out], shape[out], p0=[h0, centre, 3 * fwhm, 0.0, 0.0],
                         bounds=([0, x[0], 1.5 * fwhm, -np.inf, -np.inf], [np.inf, x[-1], 10 * span, np.inf, np.inf]),
                         maxfev=20000)
    except (RuntimeError, ValueError):
        return none
    S = p[0] * np.exp(-0.5 * ((x - p[1]) / p[2]) ** 2)
    if not np.all(np.isfinite(p)) or not np.any(S > 1e-3 * np.max(np.abs(shape))):
        return none
    rel = math.sqrt(cov[0, 0]) / p[0] if cov is not None and np.isfinite(cov[0, 0]) and p[0] > 0 else math.inf
    if not rel <= SHOULDER_MAX_HEIGHT_ERROR:
        if why is not None:
            why.append('its height is not determined (± %.0f %% of it; σ %.3g against a window half-width of %.3g): '
                       'it trades off against the line' % (100 * rel if np.isfinite(rel) else math.inf, p[2], 0.5 * span))
        return none
    return S, shape - g(x, *p), (float(p[0]), float(p[1]), float(p[2]))


split_shoulder = separate_shoulder          # the names until 2026-11-27, for scripts that use them
SPLIT_ESTIMATORS = SEPARATED_ESTIMATORS


def _stretch_fit(x, y, s, xt, mt, c, extra=None, extra_free=True, p0=None):
    """Fit y ≈ A·mt(c + (x − c − δ)/w) + b0 + b1(x − c): (A, δ, w, b0, b1)
    with errors, χ²/dof and covariance. ``extra`` (on x; P44's shoulder S):
    a column added unstretched, with a free amplitude B (parameters A, δ, w,
    B, b0, b1) or, ``extra_free`` False, with B = 1 (parameters as without).
    ``p0``: where the fit starts (default A = 1, δ = 0, w = 1, B = 1, b = 0)."""
    from scipy.interpolate import CubicSpline
    from scipy.optimize import curve_fit
    spline = CubicSpline(xt, mt, bc_type='natural', extrapolate=False)     # smooth in δ and w: a usable covariance
    free = extra is not None and extra_free
    fixed = np.zeros_like(x) if extra is None or extra_free else np.asarray(extra, float)

    def ev(u, nu=0):
        v = spline(u, nu)
        return np.where(np.isfinite(v), v, 0.0)

    def model(xx, A, d, w, *rest):
        B, b0, b1 = rest if free else (0.0,) + tuple(rest)
        return A * ev(c + (xx - c - d) / w) + (B * extra if free else fixed) + b0 + b1 * (xx - c)

    def jac(xx, A, d, w, *rest):           # analytic: a numerical step in δ near 0 is too small to trust
        u = c + (xx - c - d) / w
        dv = ev(u, 1)
        cols = [ev(u), -A * dv / w, -A * dv * (xx - c - d) / w ** 2]
        if free:
            cols.append(np.asarray(extra, float))
        return np.column_stack(cols + [np.ones_like(xx), xx - c])
    step = float(np.median(np.diff(xt)))
    lo = [0, -20 * step, 0.3] + ([-np.inf] if free else []) + [-np.inf, -np.inf]
    hi = [np.inf, 20 * step, 3.0] + ([np.inf] if free else []) + [np.inf, np.inf]
    if p0 is None:
        p0 = [1.0, 0.0, 1.0] + ([1.0] if free else []) + [0.0, 0.0]
    p, cov = curve_fit(model, x, y, p0=p0, sigma=s, absolute_sigma=True, jac=jac, bounds=(lo, hi), maxfev=20000)
    chi2 = float(np.sum(((y - model(x, *p)) / s) ** 2)) / max(len(x) - len(p), 1)
    return p, np.sqrt(np.maximum(np.diag(cov), 0)), chi2, cov


# #448: a faint peak. Weighted by its own sqrt(counts) (Neyman's chi^2) the fit reads low where counts are few, and
# with the stretch w and shift delta free and A >= 0 it fits noise as a peak: on synthetic frames of 0-30 counts on
# 10-100 counts a point, 'stretched' read +38 and +127 counts where there were none and covered 38-57 %. Now the
# weights come from the fitted model where the errors follow counts (s^2 = k·y), and where the peak is below
# HOLD_Z standard errors w and delta are held at 1 and 0 and A is free in sign: a linear fit, unbiased, with its
# error exact (bias within 2 counts, coverage 65-75 %; at 100 counts or more as before, within 0.5 %).
HOLD_Z = 3.0
FEW_COUNTS = 100.0


def _counts_scale(y, s):
    """k with s² = k·y on this frame (errors that follow counts, as Poisson errors of a normalised frame do), or
    None where they don't (another error model, background subtracted): the fit then keeps the errors given."""
    y, s = np.asarray(y, float), np.asarray(s, float)
    ok = (y > 0) & np.isfinite(s) & (s > 0)
    if ok.sum() < max(5, len(y) // 2) or np.any(y < 0):
        return None
    r = s[ok] ** 2 / y[ok]
    k = float(np.median(r))
    if not k > 0 or float(np.median(np.abs(r / k - 1.0))) > 0.05:
        return None
    return k


def _stretch_model(x, p, mt, c, extra=None, extra_free=True):
    from scipy.interpolate import CubicSpline
    v = CubicSpline(x, mt, bc_type='natural', extrapolate=False)(c + (x - c - p[1]) / p[2])
    m = p[0] * np.where(np.isfinite(v), v, 0.0) + p[-2] + p[-1] * (x - c)
    if extra is not None:
        m = m + (p[3] if extra_free else 1.0) * np.asarray(extra, float)
    return m


def _held_fit(x, y, sm, mt, c, extra, extra_free, n):
    """w = 1 and δ = 0 held, A free in sign: weighted linear least squares (p, cov, χ²/dof) in _stretch_fit's
    parameters (``n`` of them), δ and w with errors 0."""
    free = extra is not None and extra_free
    cols = [np.asarray(mt, float)] + ([np.asarray(extra, float)] if free else []) + [np.ones_like(x), x - c]
    yy = y - (np.asarray(extra, float) if extra is not None and not extra_free else 0.0)
    X = np.column_stack(cols) / sm[:, None]
    beta = np.linalg.lstsq(X, yy / sm, rcond=None)[0]
    idx = [0] + ([3] if free else []) + [n - 2, n - 1]
    p = np.zeros(n)
    p[2] = 1.0
    p[idx] = beta
    cov = np.zeros((n, n))
    cov[np.ix_(idx, idx)] = np.linalg.pinv(X.T @ X)
    r = yy / sm - X @ beta
    return p, cov, float(r @ r) / max(len(x) - len(idx), 1)


def _frame_fit(x, y, s, mt, c, extra=None, extra_free=True):
    """_stretch_fit for one burn frame, with #448's model weights and weak-peak hold: (p, errors, χ²/dof, cov,
    held). ``held``: the peak was below HOLD_Z, δ and w are held at 0 and 1 (their errors 0) and A is free in sign."""
    p, pe, chi2, cov = _stretch_fit(x, y, s, x, mt, c, extra, extra_free)
    k = _counts_scale(y, s)
    sm = s
    # Neyman's bias is about a count a point: only a frame with few counts in some point is reweighted. A bright
    # frame keeps its fit (NX 14 and 15, 1,200 counts a point and more, as before bit for bit: other weights can
    # land a frame of chi^2/dof 2 in another of its minima)
    if k is not None and float(np.min(y)) / k < FEW_COUNTS:
        # started from the held fit, not from A = 1: the same fit whatever the frame's scale (a monitor's)
        q, qc, _ = _held_fit(x, y, s, mt, c, extra, extra_free, len(p))
        q[0] = max(q[0], math.sqrt(max(qc[0, 0], 0.0)), 1e-12)
        try:
            p, pe, chi2, cov = _stretch_fit(x, y, s, x, mt, c, extra, extra_free, p0=list(q))
        except (RuntimeError, ValueError):
            pass
        for _ in range(3):
            # k·model is the variance; half a count (k/2 in the frame's units, variance k²/2) where the model is ~0
            sm = np.sqrt(np.maximum(k * _stretch_model(x, p, mt, c, extra, extra_free), 0.5 * k * k))
            p, pe, chi2, cov = _stretch_fit(x, y, sm, x, mt, c, extra, extra_free, p0=list(p))
    if pe[0] > 0 and p[0] / pe[0] >= HOLD_Z:
        return p, pe, chi2, cov, False
    p, cov, chi2 = _held_fit(x, y, sm, mt, c, extra, extra_free, len(p))
    return p, np.sqrt(np.maximum(np.diag(cov), 0)), chi2, cov, True


def frame_model(reference, detail, xx):
    """The curve the 'stretched' or a separated estimator fitted to one frame,
    on ``xx`` inside the window: ``reference`` and one entry of the details
    measure_gid returned. Separated: (peak, shoulder, background) as well, the
    three parts of the curve. None for other estimators or a failed frame."""
    from scipy.interpolate import CubicSpline
    est = canonical(reference.get('estimator'))
    if est not in ('stretched',) + SEPARATED_ESTIMATORS or not detail.get('ok', False):
        return None
    xx = np.asarray(xx, float)
    xw = reference['x']
    mt = reference['peak'] if est in SEPARATED_ESTIMATORS else reference['shape']
    c = reference['peak_centre'] if est in SEPARATED_ESTIMATORS else reference['centre']
    spline = CubicSpline(xw, mt, bc_type='natural', extrapolate=False)
    p = detail['params']
    A, d, w = p[:3]
    b0, b1 = p[-2:]
    v = spline(c + (xx - c - d) / w)
    peak = A * np.where(np.isfinite(v), v, 0.0)
    back = b0 + b1 * (xx - c)
    if est not in SEPARATED_ESTIMATORS:
        return peak + back
    if reference.get('shoulder') is None:          # no shoulder found: separated is then stretched
        sh = np.zeros_like(xx)
    else:
        B = p[3] if est == 'separated' else 1.0
        h, m, sg = reference['shoulder']
        sh = B * h * np.exp(-0.5 * ((xx - m) / sg) ** 2)
    return peak + sh + back, (peak, sh, back)


def _measure_frame(job):
    """One frame of ``measure_gid``: ((intensity, error, position, error, FWHM, error, shoulder, error), the frame's
    detail). ``job`` is (the measurement's context, the frame: its window's rows, or for ``fit`` the whole profile).
    A module-level function of one frame, so that the worker processes (#424, ``lss_core.procpool``) and the loop
    run the same code on each frame alone."""
    ctx, prof = job
    estimator, xw, step, c_ref = ctx['estimator'], ctx['xw'], ctx['step'], ctx['c_ref']
    reference, S, o, window = ctx['reference'], ctx['S'], ctx['options'], ctx['window']
    shape = reference['shape']
    nan6 = (math.nan,) * 6

    def put(a, ae, c, ce, w, we, b=math.nan, be=math.nan):
        return (a, ae, c, ce, w, we, b, be)
    rows = prof[ctx['sel']] if estimator == 'fit' else prof
    y, s = np.array(rows[:, 1]), np.array(rows[:, 2])      # contiguous, as prof[sel, 1] and prof[sel, 2] were
    s = np.where(s > 0, s, np.nan)
    s = np.where(np.isfinite(s), s, np.nanmax(s) if np.any(np.isfinite(s)) else 1.0)
    if estimator == 'stretched':
        try:
            p, pe, chi2, cov, held = _frame_fit(xw, y, s, shape, c_ref)
            # the stretched shape's area is w × the shape's: integrated intensity A·w·area
            aw = p[0] * p[2]
            aw_e = math.sqrt(max((p[2] * pe[0]) ** 2 + (p[0] * pe[2]) ** 2 + 2 * p[0] * p[2] * cov[0, 2], 0.0))
            # a held frame (#448) measured no position or width: NaN, not the reference's with an error of 0
            value = put(aw * reference['area'], aw_e * reference['area'],
                        *((math.nan,) * 4 if held else (c_ref + p[1], pe[1], p[2] * reference['fwhm'],
                                                        pe[2] * reference['fwhm'])))
            detail = dict(ok=True, chi2_dof=chi2, params=p, errors=pe, held=held)
        except (RuntimeError, ValueError) as e:
            value = put(*nan6)
            detail = dict(ok=False, message=str(e))
    elif estimator in SEPARATED_ESTIMATORS:
        ref = reference
        try:
            p, pe, chi2, cov, held = _frame_fit(xw, y, s, ref['peak'], ref['peak_centre'], S,
                                                extra_free=estimator == 'separated')
            aw = p[0] * p[2]
            aw_e = math.sqrt(max((p[2] * pe[0]) ** 2 + (p[0] * pe[2]) ** 2 + 2 * p[0] * p[2] * cov[0, 2], 0.0))
            free = S is not None and estimator == 'separated'
            b, be = (p[3] * ref['shoulder_area'], pe[3] * ref['shoulder_area']) if free else (math.nan, math.nan)
            value = put(aw * ref['peak_area'], aw_e * ref['peak_area'],
                        *((math.nan,) * 4 if held else (ref['peak_centre'] + p[1], pe[1], p[2] * ref['peak_fwhm'],
                                                        pe[2] * ref['peak_fwhm'])), b, be)
            detail = dict(ok=True, chi2_dof=chi2, params=p, errors=pe, held=held,
                          shoulder=(float(p[3]), float(pe[3])) if free else (1.0, 0.0))
        except (RuntimeError, ValueError) as e:
            value = put(*nan6)
            detail = dict(ok=False, message=str(e))
    elif estimator == 'fit':
        fo = replace(o, n_peaks=1, x_range=window, centres=(reference['centre'],), fix_centres=False,
                     window=0.5 * (window[1] - window[0]))
        r = peakmod.fit(prof[:, 0], prof[:, 1], prof[:, 2], fo)
        pk = r.peaks[0] if (r.peaks and r.ok) else None
        if pk is None:
            value = put(*nan6)
        else:
            value = put(pk.area, pk.area_err, pk.centre, pk.centre_err, pk.fwhm, pk.fwhm_err)
        detail = dict(ok=pk is not None, chi2_dof=r.chi2_dof, message=r.message, result=r)
    else:
        yb = y - _baseline(xw, y)
        tot = float(np.sum(yb))
        var = s ** 2
        cen = float(np.sum(yb * xw) / tot)
        cen_e = math.sqrt(float(np.sum((xw - cen) ** 2 * var))) / abs(tot)
        m2 = float(np.sum(yb * (xw - cen) ** 2) / tot)
        m2_e = math.sqrt(float(np.sum(((xw - cen) ** 2 - m2) ** 2 * var))) / abs(tot)
        g = 2 * math.sqrt(2 * math.log(2))
        ok = m2 > 0
        # #448: the error of the net sum with the baseline's own error, sum(c^2 s^2); sqrt(sum s^2) left it out
        # and covered 21-50 % (aim 68 %) wherever the background was comparable to the peak
        tot_e = math.sqrt(float(np.sum(_baseline_net_weights(xw) ** 2 * var)))
        value = put(tot * step, tot_e * step, cen, cen_e,
                    g * math.sqrt(m2) if ok else math.nan, g * m2_e / (2 * math.sqrt(m2)) if ok else math.nan)
        detail = dict(ok=ok)
    return value, detail


def measure_gid(profiles, qxy_range=None, options=None, estimator='stretched', progress=None):
    """Per-frame intensity, position and FWHM of the strongest peak of the
    profiles ((N, 3) arrays x, I, σ on one x grid).

    The window: 3 FWHM either side of the strongest peak of the mean
    profile, inside the lit columns, or ``qxy_range`` (the legacy test
    worked well once its range was constrained like this; owner,
    2026-11-21). Estimators:

    - ``stretched`` (default; "shoulder stretched with the peak", called
      ``template`` until 2026-11-27): the mean profile less its straight baseline
      (the legacy background) is the peak's shape; each frame is fitted as
      A × that shape shifted by δ and stretched by w, on its own straight
      background: every frame measured relative to the mean of the frames.
      Integrated intensity = A·w × the shape's area, position = the shape's
      centroid + δ, FWHM = w × the shape's FWHM. A faint frame (#448,
      ``_frame_fit``) is weighted by its fitted model, and below HOLD_Z σ
      its w and δ are held at 1 and 0 (A free in sign): its position and
      FWHM are then NaN, and its detail says ``held``;
    - ``moments`` (the legacy burn test's arithmetic): the straight line
      through the first and last three points of the window removed, then
      the sum (× point spacing), the centroid and 2.355 × the r.m.s. width.
      Its position and width are those of everything in the window, so a
      steady shoulder under the peak dilutes a peak's shift (synthetic:
      0.004 Å⁻¹ read as 0.0023) and the 5 % time comes out too long;
    - ``fit``: ``lss_core.fitcore.peaks.fit`` with ``options`` (one peak), its area,
      centre and FWHM. A single Gaussian does not describe a pinhole
      frame's peak (sharp, on a broad shoulder; χ²/dof 10–40 on NX).

    - ``separated`` and ``separated_held`` ("shoulder separated", "shoulder
      separated and held"; ``split`` and ``split_fixed`` until 2026-11-27;
      P44, not yet in the burn dialog): the broad shoulder separated from the
      peak (``separate_shoulder``). Each frame is A × the peak's shape, shifted by
      δ and stretched by w, plus B × the shoulder, unstretched, on its own
      straight background; B free per frame (``separated``, its intensity
      B × the shoulder's area as the quantity ``shoulder``) or 1
      (``separated_held``: a steady shoulder). Intensity, position and FWHM
      are the peak's alone: A·w × its area, its centroid + δ, w × its FWHM.
      ``stretched`` stretches the shoulder with the peak, so it reads a
      broadening as a gain in area (synthetic: +15 % for a 30 % broadening)
      and a fading peak as fading less; separating it removes that (P44,
      docs/studies/burn_shoulder/). The owner (2026-11-26): it is not known
      whether the shoulder changes under the beam, so both are reported.

    On NX scans 14 and 15 stretched and moments agree on intensity (stable)
    and width; stretched is about 3 × more precise in position.

    Returns (values, reference, window, per-frame details). ``reference``
    holds the window's x and the mean frame's shape (stretched and separated:
    ``frame_model`` redraws each frame's fit from them); separated adds the
    shoulder (height, centre, σ, or None when none was found and separated
    is then stretched), and the peak's profile, area, centroid and FWHM.
    An old name (``ALIASES``) is accepted; ``reference['estimator']`` holds
    the new one. ``progress`` (#302, the window's live burn test): called as
    ``progress('fit', k, n, values_so_far, reference, detail)`` after frame k of n
    is fitted; it may raise to stop the measurement."""
    estimator = canonical(estimator)
    if estimator not in ESTIMATORS + SEPARATED_ESTIMATORS:
        raise ValueError('estimator %r: one of %s' % (estimator, ', '.join(ESTIMATORS + SEPARATED_ESTIMATORS)))
    o = DEFAULT_FIT if options is None else options
    x = profiles[0][:, 0]
    mean = np.mean([p[:, 1] for p in profiles], axis=0)
    err = np.sqrt(np.sum([p[:, 2] ** 2 for p in profiles], axis=0)) / len(profiles)
    window, found = choose_window(x, mean, err, qxy_range, o)
    sel = (x >= window[0]) & (x <= window[1])
    if np.sum(sel) < 8:
        raise ValueError('the Qxy window %.4g:%.4g holds %d points (at least 8 needed)'
                         % (window[0], window[1], int(np.sum(sel))))
    xw = x[sel]
    step = float(np.median(np.abs(np.diff(xw))))
    shape = mean[sel] - _baseline(xw, mean[sel])
    c_ref = float(np.sum(shape * xw) / np.sum(shape)) if np.sum(shape) > 0 else float(np.mean(xw))
    reference = dict(centre=c_ref, fwhm=_half_width(xw, shape), area=float(np.sum(shape) * step),
                     window=window, found=found, estimator=estimator, x=xw, shape=shape)
    names = ('intensity', 'centre', 'fwhm')
    S = None
    if estimator in SEPARATED_ESTIMATORS:
        c0, w0 = (found['centre'], found['fwhm']) if found else (float(xw[np.argmax(shape)]), reference['fwhm'])
        why = []
        S, P, sp = separate_shoulder(xw, shape, c0, w0, SEPARATE_CORE, why)  # read at call time: a study may vary it
        cP = float(np.sum(P * xw) / np.sum(P)) if np.sum(P) > 0 else c_ref
        reference.update(shoulder=sp, shoulder_refused=why[0] if why else None, peak=P, peak_centre=cP,
                         peak_area=float(np.sum(P) * step),
                         peak_fwhm=_half_width(xw, P), shoulder_area=float(np.sum(S) * step))
        if sp is None:
            S = None
        elif estimator == 'separated':
            names += ('shoulder',)
    vals = {k: ([], []) for k in names}
    details = []

    def put(a, ae, c, ce, w, we, b=math.nan, be=math.nan):
        for k, v, e in (('intensity', a, ae), ('centre', c, ce), ('fwhm', w, we), ('shoulder', b, be)):
            if k in vals:
                vals[k][0].append(v)
                vals[k][1].append(e)
    ctx = dict(estimator=estimator, xw=xw, sel=sel, step=step, c_ref=c_ref, reference=reference, S=S, options=o,
               window=window)
    jobs = [(ctx, prof if estimator == 'fit' else prof[sel]) for prof in profiles]
    # #424: the frames on the worker processes when they are running (the moments are too quick to send), else
    # one by one here; either way each frame by _measure_frame alone, in frame order (the same numbers, I47)
    with closing(procpool.ordered_map(_measure_frame, jobs, pool=estimator != 'moments')) as frames:
        for k_frame, (value, detail) in enumerate(frames):
            put(*value)
            details.append(detail)
            if progress is not None:                    # a copy: the caller may keep it (another thread)
                progress('fit', k_frame, len(profiles), {q: (list(a), list(b)) for q, (a, b) in vals.items()},
                         reference, detail)
    values = {k: (np.array(a, float), np.array(b, float)) for k, (a, b) in vals.items()}
    return values, reference, window, details


def analyse(t, values, models=trends.MODELS, threshold=0.05, confidence=0.95, overdispersion=True,
            errors='given', progress=None):
    """trends.compare for each quantity; the position against the mean
    FWHM; ``errors`` as trends.compare ('scatter' for GID burns).
    ``progress`` (#302): called as ``progress('trend', quantity, comparison)``
    as each quantity's trends are done; it may raise to stop."""
    out = {}
    width = None
    if 'fwhm' in values:
        w = values['fwhm'][0]
        width = float(np.nanmean(w)) if np.any(np.isfinite(w)) else None
    for q, (y, s) in values.items():
        scale = width if q == 'centre' else None
        if q == 'centre' and scale is None:
            continue
        out[q] = trends.compare(t, y, s, models=models, threshold=threshold, scale=scale,
                                confidence=confidence, label=LABELS.get(q, q), overdispersion=overdispersion,
                                t0=0.0, errors=errors)
        if progress is not None:
            progress('trend', q, out[q])
    return out


def from_line(dyn, threshold=0.05, confidence=0.95, models=None, seconds=None):
    """A fluorescence burn test (#399, the experiment layout's Fluorescence › Dynamics): the fitted line of a run's
    MCA spectra against time (``dyn``, lss_core.dynamics.run's DynamicsResult), analysed as every burn test is
    (``analyse``, errors 'given': the line's own errors). t: each spectrum's middle in seconds from the first one's
    start (``dyn.t_mca`` × 60). A spectrum whose line has no finite value or error is left out, and a note says
    how many. ``seconds``: each spectrum's count time (``duration``), or None. Raises ValueError without a line or
    with fewer than 3 spectra that have one."""
    if dyn.line is None or dyn.t_mca is None or not len(dyn.t_mca):
        raise ValueError("no line was fitted in the spectra: give the line's window")
    t = np.asarray(dyn.t_mca, float) * 60.0
    y, s = (np.asarray(v, float) for v in dyn.line)
    ok = np.isfinite(t) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    notes = list(dyn.notes)
    if not ok.all():
        notes.append('%d of %d spectra left out: their line has no finite value or error' % (int((~ok).sum()), len(ok)))
    if ok.sum() < 3:
        raise ValueError('a burn test needs 3 spectra with a line; %d have one' % int(ok.sum()))
    values = {'intensity': (y[ok], s[ok])}
    tr = analyse(t[ok], values, models=trends.MODELS if models is None else models, threshold=threshold,
                 confidence=confidence, errors='given')
    points = [int(p) for (_scan, p), keep in zip(dyn.spectra, ok) if keep]
    return BurnResult(scan=int(dyn.mca_scans[0]), kind='fluorescence', t=t[ok], time='clock', points=points,
                      values=values, trends=tr, notes=notes, threshold=threshold,
                      seconds=None if seconds is None else np.asarray(seconds, float)[ok],
                      limit_quantities=('intensity',))


def fluorescence_script(scans, **kw):
    """The recipe (lss_core.live) of ``Experiment.burn_fluorescence(scans, **kw)``: errors= always written; an
    ``options`` FitOptions written as peaks.FitOptions(...)."""
    from .errors import as_model, script_kw
    kw = dict(kw)
    errors = script_kw(as_model(kw.pop('errors', None)))
    head = 'from lss_core.fitcore import peaks\n' if kw.get('options') is not None else ''
    words = []
    for k in sorted(kw):
        v = kw[k]
        if v is None:
            continue
        if k == 'window':
            words.insert(0, 'window=(%r, %r)' % (float(v[0]), float(v[1])))
        elif k == 'options':
            words.append('options=peaks.%r' % (v,))
        else:
            words.append('%s=%r' % (k, v))
    words.append(errors)
    return '%sres = exp.burn_fluorescence(%r, %s)\n' % (head, sorted(int(s) for s in scans), ', '.join(words))


def verdicts(trends_):
    """{quantity: 'stable' | 'changing' | 'best <model>'} of a trends dict."""
    out = {}
    for q, c in trends_.items():
        out[q] = (('stable' if c.stable else 'changing') if c.stable is not None else
                  'best %s' % c.best if c.best else NO_FIT)
    return out


def companion_text(res):
    """'Beside it, <reading>: intensity stable, FWHM changing' for the other GID reading (#143)."""
    c = res.companion
    v = verdicts(c['trends'])
    parts = ['%s %s' % (LABELS.get(q, q), v[q]) for q in ('intensity', 'centre', 'fwhm') if q in v]
    head = verdicts(res.trends)
    differ = [LABELS.get(q, q) for q in ('intensity', 'fwhm') if q in v and q in head and v[q] != head[q]]
    return ('beside it, %s: %s%s' % (ESTIMATOR_NAMES.get(c['estimator'], c['estimator']), ', '.join(parts),
                                     ' (differs on %s)' % ', '.join(differ) if differ else ''))


# #188 (2026-11-27): a first frame far from the next ones flattens the weighted line (a private GID burn: its
# first frame 0.50 of the next three, about 30 sigma low; the intensity's linear change -2.9 % with it, -12.9 %
# without). It is flagged, not left out: leaving it out changes verdicts, which is the owner's decision.
FIRST_FRAME_NEXT = 3          # the first frame is compared with the median of the next this many
FIRST_FRAME_SIGMA = 5.0       # flagged when more than this many of its sigma away ...
FIRST_FRAME_FRACTION = 0.2    # ... and more than this fraction of that median
FIRST_FRAME_QUANTITIES = ('intensity', 'fwhm')


def linear_change(fit, span):
    """(change, sigma) over ``span`` of the linear model c + s t, relative
    to its value at 0: s span / c (nan when the model is not fitted)."""
    if fit is None or not fit.ok or fit.params is None or fit.cov is None:
        return math.nan, math.nan
    c, sl = float(fit.params[0]), float(fit.params[1])
    if c == 0 or not np.isfinite(c):
        return math.nan, math.nan
    jac = np.array([-sl * span / c ** 2, span / c])
    return sl * span / c, float(math.sqrt(max(float(jac @ np.asarray(fit.cov)[:2, :2] @ jac), 0.0)))


def first_frame_check(x, y, s, span, comparison=None, next_frames=FIRST_FRAME_NEXT, k=FIRST_FRAME_SIGMA,
                      fraction=FIRST_FRAME_FRACTION, **compare_kw):
    """Is the first frame far from the next ones (#188)? Its value against
    the median of the next ``next_frames`` usable frames: flagged when it is
    more than ``k`` of its sigma and more than ``fraction`` of that median
    away. None when it is not (or too few frames). Otherwise a dict:
    ``ratio`` (first / median), ``z`` (in its sigma), ``with`` and
    ``without``, the linear model's change over ``span`` with every frame
    (``comparison``, the burn's own trends.compare, else refitted) and
    without the first; ``compare_kw`` go to trends.compare (models,
    overdispersion, errors, as the burn used)."""
    x, y, s = (np.asarray(a, float) for a in (x, y, s))
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    if not ok.size or not ok[0] or ok.sum() < next_frames + 3:
        return None
    m = float(np.median(y[1:][ok[1:]][:next_frames]))
    if m == 0 or not np.isfinite(m):
        return None
    ratio, z = float(y[0] / m), float((y[0] - m) / s[0])
    if abs(ratio - 1) <= fraction or abs(z) <= k:
        return None
    kw = dict(compare_kw, t0=0.0)
    if comparison is None:
        comparison = trends.compare(x[ok], y[ok], s[ok], **kw)
    without = trends.compare(x[ok][1:], y[ok][1:], s[ok][1:], **kw)
    return {'ratio': ratio, 'z': z, 'next_frames': int(next_frames),
            'with': linear_change(comparison.fits.get('linear'), span),
            'without': linear_change(without.fits.get('linear'), span)}


def first_frame_notes(res, **compare_kw):
    """Check ``res``'s first frame for each of FIRST_FRAME_QUANTITIES
    (``first_frame_check``), record what is flagged in ``res.first_frame``
    and return one note per flagged quantity (the frame is kept)."""
    out = []
    for q in FIRST_FRAME_QUANTITIES:
        if q not in res.values:
            continue
        y, s = res.values[q]
        f = first_frame_check(res.x, y, s, res.span(), res.trends.get(q), **compare_kw)
        if f is None:
            continue
        res.first_frame[q] = f
        (w, we), (wo, woe) = f['with'], f['without']
        out.append('first frame: %s %.2f × the next %d frames\' (%+.0f σ); linear change over the burn '
                   '%+.1f %% ± %.1f with it, %+.1f %% ± %.1f without (kept; #188)'
                   % (LABELS.get(q, q), f['ratio'], f['next_frames'], f['z'], 100 * w, 100 * we, 100 * wo, 100 * woe))
    return out

STYLES = {'constant': ':', 'linear': '--', 'exponential': '-.', 'double exponential': '-'}
# #432 (the owner, 2026-12-03): "less saturated than pure RGB", and each quantity's colour the same in its panel and
# in its caption. Before: matplotlib's C0, C2, C3
COLOURS = {'intensity': '#3f6fa3', 'centre': '#4f8f5c', 'fwhm': '#b5524a'}
UNITS = {'reflectivity': {'intensity': 'Reflected intensity / Monc'},
         'gid': {'intensity': 'Intensity / Monc', 'centre': r'Position $Q_{xy}$ [$\AA^{-1}$]',
                 'fwhm': r'FWHM [$\AA^{-1}$]'},
         'fluorescence': {'intensity': 'Line intensity / Monc'}}
# the intensity's name on its panel; what it is divided by follows from the result's provenance (``ylabel``, #961)
NAMES = {'reflectivity': 'Reflected intensity', 'gid': 'Intensity', 'fluorescence': 'Line intensity'}
KIND_DATA = {'reflectivity': 'pilatus', 'gid': 'pilatus', 'fluorescence': 'vortex'}


def ylabel(res, q):
    """The y label of quantity ``q``'s panel (``plot``): ``UNITS``', but the intensity's in the words of the
    normalisation its values were made with (#961: it read "/ Monc" whatever the Experiment layout's badges said), from
    ``res.provenance`` (``Provenance.unit``): what they are divided by on the first line, the absorbers on the second,
    'Intensity / Monc / gain\nabsorbers out', 'Reflected intensity / Monp\nabsorbers in', 'Line intensity
    (counts)\nabsorbers out'. A result without a provenance keeps ``UNITS``' label."""
    base = UNITS.get(res.kind, {}).get(q, q)
    prov = getattr(res, 'provenance', None)
    if q != 'intensity' or prov is None or res.kind not in NAMES:
        return base
    if prov.parts:                                 # a run of frames and spectra: the part the intensity comes from
        prov = next((p for p in prov.parts if p.kind == KIND_DATA[res.kind]), None)
        if prov is None:
            return base
    words, absorbers = prov.unit()
    name = NAMES[res.kind]
    return '%s\n%s' % ('%s %s' % (name, words) if words.startswith('/') else '%s (%s)' % (name, words), absorbers)
SHORT = {'constant': 'const', 'linear': 'lin', 'exponential': 'exp', 'double exponential': 'dbl'}
NO_FIT = 'no model fitted'       # a trend with too few usable frames (#400): said, never a KeyError


def short(model):
    """The short name of a trend model; ``NO_FIT`` for none ('' or None: nothing could be fitted, #400)."""
    return SHORT.get(model, model) if model else NO_FIT


def normaliser(c, quantity):
    """(reference, scale, label) for the right-hand axis in percent:
    intensity and FWHM as % of the best model's value at t = 0; the
    position as its shift from t = 0 in % of the mean FWHM (the scale its
    5 % change is measured against)."""
    f = c.fits.get(c.best)
    ref = float(f(np.array([0.0]))[0]) if f is not None and f.ok else float(np.nanmean(c.y))
    if quantity == 'centre' and c.change is not None:
        return ref, c.change.scale, 'shift, % of FWHM'
    return ref, ref, '% of t = 0'


def summary_text(res):
    """The text beside the panels: per quantity the verdict, the best
    model, each model's Δ and the 5 % time; then the limit and the settings."""
    return '\n'.join(t for _role, t, _q in summary_lines(res))


def summary_lines(res):
    """``summary_text`` as (role, text, quantity) lines, for the plot to set apart (#432, the owner, 2026-12-03:
    each quantity a larger header, its judgement set apart under it): role 'head' (the quantity), 'verdict'
    ('stable' or 'changing'), 'body', 'section' (the limit and the settings' first line) or 'blank'."""
    out = []
    for q, c in res.trends.items():
        out.append(('head', LABELS.get(q, q), q))
        if c.stable is not None:
            out.append(('verdict', '  %s' % ('stable' if c.stable else 'changing'), q))
            out.append(('body', '  const − lin %+.1f' % c.delta_constant_linear, q))
        out.append(('body', '  best: %s' % short(c.best), q))
        ds = ['%s %.1f' % (short(m), f.delta) for m, f in c.fits.items() if f.ok]
        for i in range(0, len(ds), 2):
            out.append(('body', ('  Δ%s: ' % c.criterion if i == 0 else ' ' * (5 + len(c.criterion)))
                        + ', '.join(ds[i:i + 2]), q))
        ch = c.change
        if ch is not None:
            u = res.x_unit() if hasattr(res, 'x_unit') else 's'
            t = '> %.3g %s' % (ch.horizon, u) if math.isinf(ch.confident) else '%.3g %s' % (ch.confident, u)
            out.append(('body', '  %.0f %% in ≥ %s' % (100 * ch.threshold, t), q))
            out.append(('body', '    (%s%s)' % (short(ch.model), ', extrap.' if ch.extrapolated else ''), q))
        out.append(('blank', '', None))
    t, q = res.safe_time()
    lt = res.limit_trends() if hasattr(res, 'limit_trends') else res.trends
    if q:
        out.append(('section', 'Limit (%s): %s' % (', '.join(LABELS.get(x, x).lower() for x in res.limit_quantities
                                                            if x in res.trends), LABELS.get(q, q).lower()), None))
        out.append(('body', '  %.0f %% in ≥ %.3g %s' % (100 * res.threshold, t,
                                                        res.x_unit() if hasattr(res, 'x_unit') else 's'), None))
        out.append(('body', '  (%.0f %% confidence)' % (100 * lt[q].change.confidence), None))
        if lt is not res.trends:
            out.append(('body', '  (from %s)' % res.limit_from(), None))
    elif res.trends and not res.limit_judged():
        out.append(('section', 'No limit', None))
        out.append(('body', '  no trend fitted', None))
    elif res.trends:
        out.append(('section', 'No %.0f %% change' % (100 * res.threshold), None))
        out.append(('body', '  within the horizon', None))
    out.append(('blank', '', None))
    out.append(('body', '%d frames, %.0f s' % (len(res.t), res.duration()), None))
    out.append(('body', 'time: %s' % res.time, None))
    if getattr(res, 'axis', 'time') == 'dose':
        out.append(('body', 'against dose: %.3g %s' % (res.dose_total, res.dose_unit), None))
    est = (res.reference or {}).get('estimator') if isinstance(res.reference, dict) else None
    if est:
        out.append(('body', 'estimator: %s' % est, None))
    comp = getattr(res, 'companion', None)
    if comp:                                    # the other GID reading, reported beside it (#143)
        out.append(('body', 'beside it, %s:' % comp['estimator'], None))
        for q, v in verdicts(comp['trends']).items():
            out.append(('body', '  %s %s' % (LABELS.get(q, q).lower(), v), None))
    if getattr(res, 'trend_errors', None):
        out.append(('body', 'errors: %s' % res.trend_errors, None))
    if res.window is not None:
        out.append(('body', 'Qxy %.3f–%.3f' % tuple(res.window), None))
    if getattr(res, 'rows', None) is not None:
        out.append(('body', 'rows %d–%d' % tuple(res.rows), None))
    return out


def _sizes(fontsize):
    """Text sizes (pt) of the burn plot: the compact ones it was drawn with
    (``fontsize`` None: the committed figures), or, given a base size (the
    window's, owner 2026-11-26: tick and axis labels at least the size of
    the tab labels), ticks and axis labels at the base and the rest in the
    same proportions as before."""
    if fontsize is None:
        return dict(axis=8, tick=7, second=7, legend=6, summary=7, title=9, resid=6)
    b = float(fontsize)
    return dict(axis=b, tick=b, second=b, legend=0.8 * b, summary=0.75 * b, title=1.1 * b, resid=0.8 * b)


def _residual_panel(ax, c, col, fs=None):
    """The best model's residuals above one burn panel (F74)."""
    fs = fs or _sizes(None)
    from lss_core import residuals as resid
    f = c.fits[c.best]
    rax = resid.panel(ax, True)
    resid.draw(rax, c.t, c.y, f(c.t), c.sigma, color=col)
    dof = max(int(f.n) - len(np.atleast_1d(f.params)), 1)
    rax.text(0.99, 0.92, resid.chi2_label('best: %s' % c.best, f.chi2 / dof), transform=rax.transAxes,
             ha='right', va='top', fontsize=fs['resid'])
    rax.tick_params(labelsize=fs['resid'])
    rax.yaxis.label.set_fontsize(fs['resid'])
    return rax


SUMMARY_ROLES = {           # #432: (size × the summary's, weight, style, monospace)
    'head': (1.45, 'bold', 'normal', False),
    'verdict': (1.15, 'bold', 'italic', False),
    'section': (1.15, 'bold', 'normal', False),
    'body': (1.0, 'normal', 'normal', True),
    'blank': (0.6, 'normal', 'normal', True),
}
SUMMARY_GID = 'burn-summary'      # its texts are sized here, not by burnview.free_text


def draw_summary(ax, lines, size, column=0.25):
    """The summary ``lines`` (``summary_lines``) as a column of texts at the top left of ``ax`` (axes off): each
    quantity's name a larger header in its colour (COLOURS), its verdict under it in bold italic of the same
    colour, the details small in grey monospace (#432). Made smaller as a whole when the column (``column``: its
    fraction of the figure's width) or the figure's height would not hold it. Returns the texts."""
    fig = ax.figure
    H = fig.get_figheight() * 72.0 * 0.92
    W = fig.get_figwidth() * 72.0 * column
    need = sum(1.25 * SUMMARY_ROLES[r][0] * size for r, _t, _q in lines)
    wide = max((0.62 * len(t) * SUMMARY_ROLES[r][0] * size for r, t, _q in lines if t), default=1.0)
    k = min(1.0, H / max(need, 1.0), W / max(wide, 1.0))
    k = max(k, 5.0 / size) if size > 0 else 1.0
    out, y = [], 0.0
    for role, t, q in lines:
        mult, weight, style, mono = SUMMARY_ROLES[role]
        fsz = mult * size * k
        if role != 'blank' and t:
            colour = COLOURS.get(q, '0.15') if role in ('head', 'verdict') else ('0.15' if role == 'section' else '0.3')
            txt = ax.annotate(t.strip() if role in ('head', 'verdict') else t, (0.0, 1.0), xycoords='axes fraction',
                              xytext=(0, -y), textcoords='offset points', va='top', ha='left', fontsize=fsz,
                              fontweight=weight, fontstyle=style, color=colour,
                              family='monospace' if mono else None, annotation_clip=False)
            txt.set_gid(SUMMARY_GID)
            txt.set_in_layout(False)
            out.append(txt)
        y += 1.25 * fsz
    return out


def plot(res, fig, title='', residuals=False, fontsize=None):
    """Draw a burn result into a matplotlib figure: one panel per quantity
    (GID: intensity, position, FWHM; reflectivity: intensity), the values
    with their errors and every fitted model (the best thick), a dotted
    vertical line at the confident change time; on the right of each panel
    the same quantity normalised, in percent (``normaliser``), with the
    threshold marked; the summary as text to the right of the panels.
    ``residuals``: above each panel, the residuals of its best model,
    (y − fit)/σ, with χ²/dof (F74, lss_core.residuals; off by default).
    ``fontsize``: the base text size (pt; ``_sizes``); None keeps the compact
    sizes of the committed figures. Returns the data axes."""
    from matplotlib.colors import to_rgba
    fs = _sizes(fontsize)
    fig.clf()
    qs = [q for q in ('intensity', 'centre', 'fwhm') if q in res.values]
    gs = fig.add_gridspec(len(qs), 2, width_ratios=[3.4, 1.0], wspace=0.42, hspace=0.12)
    tt = np.linspace(0, res.span(), 300)
    axes = []
    for k, q in enumerate(qs):
        ax = fig.add_subplot(gs[k, 0], sharex=axes[0] if axes else None)
        axes.append(ax)
        col = COLOURS[q]
        y, s = res.values[q]
        ax.errorbar(res.x, y, s, fmt='o', color=col, mfc=col, mec=col, ms=S.MARKER_MS, mew=S.MARKER_MEW,
                    elinewidth=S.ERROR_LW, ecolor=to_rgba(col, S.ERROR_ALPHA), capsize=0)
        if q in (res.first_frame or {}):          # #188: a first frame far from the next ones, kept
            ax.plot(res.x[:1], y[:1], 'o', mfc='none', mec='k', ms=9, mew=2 * S.MARKER_MEW)
        ax.set_ylabel(ylabel(res, q), color=col, fontsize=fs['axis'])
        ax.tick_params(axis='y', colors=col, labelsize=fs['tick'])
        ax.tick_params(axis='x', labelsize=fs['tick'])
        c = res.trends.get(q)
        if c is None:
            continue
        for m, f in c.fits.items():
            if f.ok:
                best = m == (getattr(c, 'chosen', '') or c.best)    # the user's model when chosen (#219)
                ax.plot(tt, f(tt), STYLES[m], color=col, lw=S.FIT_LW if best else 0.6 * S.FIT_LW,
                        alpha=1.0 if best else 0.45)       # the best model thicker than the others
        if residuals and c.best in c.fits and c.fits[c.best].ok:
            _residual_panel(ax, c, col, fs)
        ch = c.change
        if ch is not None and np.isfinite(ch.confident) and ch.confident <= tt[-1]:
            ax.axvline(ch.confident, color=col, ls=(0, (1, 3)), lw=S.REF_LW)
        ref, scale, lab = normaliser(c, q)
        if np.isfinite(ref) and np.isfinite(scale) and scale != 0:
            if q == 'centre':
                fwd, inv = (lambda v, r=ref, sc=scale: 100 * (v - r) / sc), (lambda p, r=ref, sc=scale: r + p * sc / 100)
                marks = (-100 * res.threshold, 100 * res.threshold)
            else:
                fwd, inv = (lambda v, sc=scale: 100 * v / sc), (lambda p, sc=scale: p * sc / 100)
                marks = (100 * (1 - res.threshold), 100 * (1 + res.threshold))
            sec = ax.secondary_yaxis('right', functions=(fwd, inv))
            sec.set_ylabel(lab, fontsize=fs['second'], color='0.35')
            sec.tick_params(labelsize=fs['second'], colors='0.35')
            for mk in marks:
                ax.axhline(inv(mk), color='0.6', lw=S.REF_LW, ls=(0, (4, 4)))
        if k < len(qs) - 1:
            ax.tick_params(axis='x', labelbottom=False)
    if res.axis == 'dose':
        axes[-1].set_xlabel('Dose since the first frame (%s)' % res.dose_unit, fontsize=fs['axis'])
    else:
        axes[-1].set_xlabel('Time %s (s)' % ('under the beam' if res.time == 'exposure' else 'by the clock'),
                            fontsize=fs['axis'])
    from matplotlib.lines import Line2D
    axes[0].legend(handles=[Line2D([], [], color='k', ls=ls, lw=S.FIT_LW, label=m) for m, ls in STYLES.items()
                            if any(m in c.fits and c.fits[m].ok for c in res.trends.values())],
                   fontsize=fs['legend'], frameon=False, ncol=4, loc='lower left', bbox_to_anchor=(0.0, 1.0))
    text = fig.add_subplot(gs[:, 1])
    text.axis('off')
    draw_summary(text, summary_lines(res), fs['summary'], column=1.0 / 4.4)
    if title:
        if fontsize is None:
            fig.suptitle(title, fontsize=fs['title'])
        else:                          # top right, above the summary, clear of the legend over the first panel
            fig.suptitle(title, fontsize=fs['title'], x=0.99, ha='right')
    return axes
