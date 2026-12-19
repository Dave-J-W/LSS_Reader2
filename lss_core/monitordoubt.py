"""Points where the monitor or the detector misbehaved, for every technique (#601; first built for EXAFS, #559, #531).

The owner, 2026-12-12: "The monitor rule is actually broadly applicable to all techniques, not just exafs, if properly
generalized"; "monc/monp should always be used too"; "level 2 as default, with global preference settable
(thresholds, thresholds used)"; and on starting it, "preferably both monc/monp and detector witness each have their
known bad behavior that flags points. hardware changes have to be accounted for (mostly slits) for monc/monp."

Two witnesses look at every point, and each flags the faults it can see.

**Monc/Monp, the monitor's witness.** Monp is upstream of S1 and Monc downstream (``docs/physics_notes.md``,
2026-11-16), so their ratio holds still while nothing between them changes. It moves where Monc misread, where the
beam moved on S1 (which the sample sees too, so dividing by Monc is right), and where the hardware between them
changed. Its tests:

- ``ratio``: Monc moved against Monp at a point, by ``ratio_step`` (3 %) or more and ``ratio_sigma`` (4) times the
  ratio's own scatter, off a line through its neighbours. Monc/Monp alone cannot say whether Monc misread or the
  beam moved on S1. On one real case it was the beam: a reflectivity point near the critical edge where Monc dipped
  8.3 % with Monp level fits the edge at -4.7 sigma divided by Monc and at -44.5 sigma divided by Monp (#601). So the
  detector decides where it can (``verdict``): it **confirms** the fault where it stood off the other way (Monc read
  low, the detector over Monc reads high), and **vetoes** it where it followed Monc. It decides where it lies nearer
  one reading than the other and 2 sigma or more from the other.
- ``ratio drift``: the ratio more than ``ratio_drift`` (10 %; 5 % strict) off a Theil-Sen line through its segment
  (Monc/Monp follows the deflector smoothly along a reflectivity scan: a line leaves 0.5 to 2 % on the owner's scans,
  3-4 % on the most curved); the detector's drift confirms or vetoes it as for a step. Where the witness changes for
  real (the EXAFS edge) its drift is not judged, so neither is the ratio's below level 3.
- ``beam``: the beam itself (Monp) changed during the point by ``beam`` (10 %; 2 % strict) or more against its
  neighbours' line, the points beside it not: a dump, a refill, the beam coming on, a glitch. A level that steps
  between points (the undulator's gap moving) divides out and is not flagged. Monc's amplifier lags and the detector's gate is
  not the scaler's, so such a point does not divide out: on one real point where 81 % of the beam went mid-count,
  Monc/Monp read 10 % high (#601).
- ``glitch``: a beam event (``beam_strict``) at the same position in at least ``glitch_scans`` (2) scans and
  ``glitch_share`` (half) of the scans of a set that cover it: a monochromator glitch. Every scan's points there are
  flagged (the owner, 2026-12-12: "glitch energies flagged across scans ... if possible").

**Hardware.** The lines are drawn within segments (``segments``) that break where the hardware changed: a slit
blade of S0 to S4, the Monc gain or the absorbers, between scans. A point is never judged by neighbours across such
a change, and the change itself flags nothing. What Monc did at a slit change (P29: in some configurations it missed
about a third of the added beam, ``lss_core/joinchecks.py``) is reported by the joins' own checks, which compare
against a known truth; no point is left out for it. A scan whose own motor moves the beam path upstream of Monc (a
slit, the deflector, a mirror, the energy by motor, ``beam_path_motor``) is an alignment scan and is not judged.

**The detector, its own witness.** A signal proportional to the flux on the sample, normalised as the data (over
Monc): in EXAFS, the elastic and Compton scatter over the beam energy +- 0.15 keV (#559). It stays level where the
sample saw what Monc saw. Its tests:

- ``step`` (#559): at a Monc drop (``monc_drop``, 5 %, below its neighbours' line), the witness more than
  ``witness_sigma`` (4) times its own scatter off its neighbours' line, up (Monc read low) or down (the detector
  lower still).
- ``drift`` (#559): the witness more than ``drift`` (10 %; 5 % strict) off a Theil-Sen line through its segment
  (EXAFS: its side of the edge): Monc and the sample parting slowly.
- ``spike``: the witness alone, one point, ``spike`` (10 %) or more and ``witness_sigma`` times its scatter off its
  neighbours, while Monc did not drop and Monc/Monp stayed level: the sample or the detector hiccupped.
- ``empty``: the detector recorded nothing (its witness window holds no count) where the monitor counted.
- ``drop``: any Monc drop, strict only.

Where the witness changes for real (``real``: the EXAFS edge, the critical angle in XFNTR) only the step test
judges it.

**Levels** (``LEVELS``; the default ``LEVEL`` 1, the owner's since 2026-12-15, level 2 before):

| Level | Name | Left out |
|---|---|---|
| 0 | none | nothing |
| 1 | steps | ``empty``; ``step``; a ``ratio`` step the detector confirms |
| 2 | drifts | also ``drift`` and ``ratio drift`` over 10 % unless the detector vetoes, a ``ratio`` step unless it vetoes, ``beam`` over 10 %, ``glitch``, ``spike`` |
| 3 | strict | also every ``drop``, every ``ratio`` step and drift, drifts over 5 %, ``beam`` over 2 % |

Level 2 is more exclusive than the steps alone, as the owner expected ("in all likelihood we should be more
exclusive", 2026-12-09): a point the detector cannot judge is left out when Monc/Monp doubts it. It was the
default until 2026-12-15, when the owner chose level 1 for 2.1.8 (menu, #601): on 43 private files level 2 left
out the first point of one rod scan in five, where Monc read about 5 % above Monp and the detector could not
judge, and the overlaps with the scan before showed Monc right there (721 points: -0.4 % divided by Monc,
+3.7 % by Monp; `docs/notes/2026-12-15-monitor-rule-level-1.md`).

**Settings** (``Settings``): the level, the tests used and every threshold, from the preference ``monitor_doubt``
(``Settings.from_prefs``; ``lss_core.preferences``). Scripts pass them explicitly.
"""
import dataclasses
from dataclasses import dataclass

import numpy as np

LEVELS = {0: 'none', 1: 'steps', 2: 'drifts', 3: 'strict'}
LEVEL = 1                       # the owner, 2026-12-15 (level 2 until then)
# the tests, in the order a point's reason is given when several would leave it out
TESTS = ('off', 'empty', 'step', 'ratio', 'beam', 'glitch', 'spike', 'drop', 'drift', 'ratio drift')
NOTE_ORDER = ('empty', 'step', 'drift', 'drop', 'off', 'ratio', 'ratio drift', 'beam', 'glitch', 'spike')  # #559's first
DETECTOR_TESTS = ('empty', 'step', 'spike', 'drop', 'drift')
MONITOR_TESTS = ('off', 'ratio', 'ratio drift', 'beam', 'glitch')
MIN_MONITOR_CPS = 2000.0        # the owner, 2026-12-08: "if monc is below 2000 cps then don't bother with that data"
NEIGHBOURS = 5                  # each side, for the line through a point's neighbours (#559)
DECISIVE_SIGMA = 2.0            # the detector decides a Monc/Monp flag where it stands this many sigma from one reading


@dataclass(frozen=True)
class Settings:
    """The level, the tests used and their thresholds (ln units: 0.05 is about 5 %). Every field is a key of the
    preference ``monitor_doubt``."""
    level: int = LEVEL
    tests: tuple = TESTS
    monc_drop: float = 0.05         # a Monc drop: its rate this far or more below its neighbours' line (#559)
    witness_sigma: float = 4.0      # the step: the witness this many times its scatter off its neighbours' line
    witness_floor: float = 0.005    # the least scatter a witness is taken to have
    spike: float = 0.10             # the spike: the witness alone at least this far off its neighbours' line
    drift: float = 0.10             # the witness's drift, level 2
    drift_strict: float = 0.05      # and level 3
    ratio_step: float = 0.03        # a ratio step: Monc/Monp at least this far off its neighbours' line ...
    ratio_sigma: float = 4.0        # ... and this many times the ratio's scatter
    ratio_floor: float = 0.002      # the least scatter the ratio is taken to have
    ratio_drift: float = 0.10       # the ratio's drift off its segment's line, level 2
    ratio_drift_strict: float = 0.05    # and level 3
    beam: float = 0.10              # the beam (Monp) changed this much during the point, level 2
    beam_strict: float = 0.02       # and level 3; the glitch test's beam events
    neighbours: int = NEIGHBOURS
    drift_min_points: int = 8       # a segment with fewer usable points is not judged for drift (#559)
    glitch_scans: int = 2           # a glitch: beam events at one position in at least this many scans ...
    glitch_share: float = 0.5       # ... and this share of the scans that cover it

    @classmethod
    def from_prefs(cls, prefs=None):
        """Settings from the preference ``monitor_doubt`` (a dict; ``prefs`` may also be the whole preferences dict).
        A key that is unknown, or whose value has the wrong type or is out of range, keeps the default."""
        d = prefs or {}
        if 'monitor_doubt' in d and isinstance(d.get('monitor_doubt'), dict):
            d = d['monitor_doubt']
        kw = {}
        for f in dataclasses.fields(cls):
            if f.name not in d:
                continue
            v = d[f.name]
            if f.name == 'level':
                if isinstance(v, int) and not isinstance(v, bool) and v in LEVELS:
                    kw['level'] = v
            elif f.name == 'tests':
                if isinstance(v, (list, tuple)) and all(isinstance(t, str) for t in v):
                    kw['tests'] = tuple(t for t in TESTS if t in v)
            elif f.name in ('neighbours', 'drift_min_points', 'glitch_scans'):
                if isinstance(v, int) and not isinstance(v, bool) and v >= 1:
                    kw[f.name] = v
            elif isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
                kw[f.name] = float(v)
        return cls(**kw)

    def as_dict(self):
        """The settings as the preference stores them."""
        d = dataclasses.asdict(self)
        d['tests'] = list(self.tests)
        return d


SETTINGS = Settings()


def theil_sen(x, y):
    """(slope, intercept) of the Theil-Sen line through (x, y): the median pairwise slope, the median intercept."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    dx = x[:, None] - x[None, :]
    dy = y[:, None] - y[None, :]
    m = dx > 0
    slope = float(np.median(dy[m] / dx[m])) if m.any() else 0.0
    return slope, float(np.median(y - slope * x))


def _log(v):
    v = np.asarray(v, float)
    out = np.full(v.shape, np.nan)
    pos = np.isfinite(v) & (v > 0)
    out[pos] = np.log(v[pos])
    return out


def local_deviation(v, x, half=NEIGHBOURS, segment=None):
    """ln v_k less a Theil-Sen line through ln v of the ``half`` points each side of k (in the series' order, k left
    out, only those of k's ``segment``), in ``x``, at x_k: the line of #559's study (s16, s27), which takes a few
    dropped neighbours among its ten in its stride. nan where v_k is not positive, where fewer than 3 neighbours are
    usable, and where the nearest neighbour is more than 3 neighbour spacings away (a point across a gap, a
    restarted scan's first point, is not judged by a line taken over the gap)."""
    x = np.asarray(x, float)
    lv = _log(v)
    n = len(lv)
    seg = np.zeros(n, int) if segment is None else np.asarray(segment)
    d = np.full(n, np.nan)
    for k in range(n):
        d[k] = _deviation_at(lv, x, k, half, seg)
    return d


def _deviation_at(lv, x, k, half, seg, leave=None):
    """``local_deviation`` at point k alone, on ln v ``lv``; ``leave``: points also left out of k's line."""
    n = len(lv)
    if not np.isfinite(lv[k]):
        return np.nan
    j = np.r_[np.arange(max(0, k - half), k), np.arange(k + 1, min(n, k + 1 + half))]
    keep = np.isfinite(lv[j]) & (seg[j] == seg[k])
    if leave is not None:
        keep &= ~leave[j]
    j = j[keep]
    if len(j) < 3:
        return np.nan
    xx, yy = x[j], lv[j]
    sp = float(np.median(np.abs(np.diff(np.sort(xx)))))
    if sp > 0 and np.min(np.abs(xx - x[k])) > 3 * sp:
        return np.nan
    slope, icpt = theil_sen(xx, yy)
    return lv[k] - (icpt + slope * x[k])


FEW_NEIGHBOURS = 4      # a line of 3 or 4 neighbours: one excursion among them bends it (#831)


def excursion_deviation(v, x, half=NEIGHBOURS, segment=None, cut=0.02, few=FEW_NEIGHBOURS):
    """``local_deviation``, with a line of ``few`` usable neighbours or fewer kept clear of the larger excursions in
    it: where a point stands ``cut`` or more off its line, it is left out of such a line of every point whose own
    excursion is smaller (#831). Among 3 or 4 neighbours (at a scan's end, or beside points the beam was off) one
    excursion is a third or a quarter of the line, past what the Theil-Sen line takes in its stride: a dump just
    before the beam went off read its three neighbours 0.5 to 0.9 (ln) off theirs, so the beam test took it for a step
    and kept it, and flagged them in its stead. A line of 5 neighbours or more is left as ``local_deviation`` takes it
    (the census of #831: leaving excursions out of those lines too moved about 1.6 % of level 3's points)."""
    x = np.asarray(x, float)
    lv = _log(v)
    n = len(lv)
    seg = np.zeros(n, int) if segment is None else np.asarray(segment)
    d = local_deviation(v, x, half, seg)
    a = np.abs(np.where(np.isfinite(d), d, 0.0))
    big = np.isfinite(d) & (a >= cut)
    if not big.any():
        return d
    out = d.copy()
    ok = np.isfinite(lv)
    for k in range(n):
        lo, hi = max(0, k - half), min(n, k + 1 + half)
        j = np.r_[np.arange(lo, k), np.arange(k + 1, hi)]
        j = j[ok[j] & (seg[j] == seg[k])]
        if len(j) > few:
            continue
        leave = big & (a > a[k])
        if leave[j].any():
            out[k] = _deviation_at(lv, x, k, half, seg, leave)
    return out


def segment_drift(x, v, segment, min_points=8):
    """ln v less a Theil-Sen line through every usable point of its segment (``segment`` < 0: not judged): the
    witness's drift test (#559, where the segments are the two sides of the edge). nan where not judged, and on a
    segment with fewer than ``min_points`` usable points."""
    x = np.asarray(x, float)
    lv = _log(v)
    seg = np.asarray(segment)
    d = np.full(len(lv), np.nan)
    for s in np.unique(seg[seg >= 0]):
        ok = (seg == s) & np.isfinite(lv)
        if ok.sum() >= min_points:
            slope, icpt = theil_sen(x[ok], lv[ok])
            d[ok] = lv[ok] - (icpt + slope * x[ok])
    return d


def ratio_drift(x, ratio, segment, min_points=8):
    """ln ``ratio`` (Monc/Monp) less a Theil-Sen line through every usable point of its segment, as the witness's
    drift (``segment_drift``): a stretch where Monc parts from Monp stands off it. On the owner's reflectivity, XFNTR
    and GID scans such a line leaves 0.5 to 2 % (the deflector's smooth trend, up to 3-4 % on a curved scan), so the
    10 % cut keeps clear of it; nan where not judged."""
    return segment_drift(x, ratio, segment, min_points)


def _scatter(d, floor):
    v = d[np.isfinite(d)]
    if len(v) < 5:
        return float('nan')
    return max(1.4826 * float(np.median(np.abs(v - np.median(v)))), floor)


def _nan(n):
    return np.full(n, np.nan)


@dataclass
class Doubt:
    """One series' tests per point (in the order measured), and what each point gives, so that ``out`` can cut again
    at another level or settings without reading the data again (the owner's bar, #558). nan: not judged."""
    x: np.ndarray                 # the axis the lines are drawn along (energy keV, Qz, time, index)
    d_monc: np.ndarray            # ln Monc's rate off its neighbours' line
    step: np.ndarray              # the witness off its neighbours' line, over ``sigma``
    drift: np.ndarray             # the witness off its segment's line (ln)
    sigma: float                  # the witness's scatter (1.4826 MAD, at least ``witness_floor``)
    witness: np.ndarray = None    # the witness itself (normalised as the data)
    rows: np.ndarray = None       # the row each point gives (EXAFS: as exafs.COLUMNS)
    absorber: np.ndarray = None   # EXAFS: the absorber factor of each row
    d_ratio: np.ndarray = None    # ln Monc/Monp off its neighbours' line
    ratio_sigma: float = float('nan')
    d_ratio_drift: np.ndarray = None    # ln Monc/Monp off its segment's Theil-Sen line
    d_beam: np.ndarray = None     # ln Monp's rate off its neighbours' line, clear of larger excursions (#831)
    empty: np.ndarray = None      # the detector recorded nothing where the monitor counted
    real: np.ndarray = None       # the witness changes for real here (judged by the step only)
    glitch: np.ndarray = None     # a glitch position of its set (``mark_glitches``)
    segment: np.ndarray = None    # the hardware segment of each point
    off: np.ndarray = None        # the beam was off: Monc below ``MIN_MONITOR_CPS`` (not judged otherwise)
    points: list = None           # each point's (scan, point index in its scan), for a series of scans

    def __post_init__(self):
        n = len(np.asarray(self.x))
        self.x = np.asarray(self.x, float)
        for name in ('d_monc', 'step', 'drift'):
            v = getattr(self, name)
            setattr(self, name, _nan(n) if v is None else np.asarray(v, float))
        for name in ('d_ratio', 'd_ratio_drift', 'd_beam'):
            v = getattr(self, name)
            setattr(self, name, _nan(n) if v is None else np.asarray(v, float))
        for name in ('empty', 'real', 'glitch', 'off'):
            v = getattr(self, name)
            setattr(self, name, np.zeros(n, bool) if v is None else np.asarray(v, bool))
        if self.segment is None:
            self.segment = np.zeros(n, int)

    def verdict(self, d, w, sigma):
        """+1 where the detector confirms a Monc fault of size ``d`` (ln, Monc/Monp's), -1 where it vetoes it (it
        followed Monc), 0 where it cannot decide. ``w``: the witness's own deviation (ln) there, ``sigma`` its
        scatter. Monc reading (1 + e) times the beam moves the ratio by +e and the witness (over Monc) by -e; the
        beam moving on S1 moves the ratio by +e and the witness not at all. The witness decides where it is nearer
        one of the two (within |d|/2) and ``DECISIVE_SIGMA`` (2) times its scatter or more from the other: one real
        EXAFS point whose ratio stepped 4.1 % while the witness moved 0.2 % (scatter 1.2 %) is a veto."""
        d = np.asarray(d, float)
        w = np.asarray(w, float)
        out = np.zeros(len(d), int)
        if not np.isfinite(sigma):
            return out
        ok = np.isfinite(d) & np.isfinite(w) & (d != 0)
        dd = np.where(ok, d, 0.0)
        ww = np.where(ok, w, 0.0)
        half, far = 0.5 * np.abs(dd), DECISIVE_SIGMA * float(sigma)
        out[ok & (np.abs(ww + dd) < half) & (np.abs(ww) >= far)] = 1
        out[ok & (np.abs(ww) < half) & (np.abs(ww + dd) >= far)] = -1
        return out

    def ratio_steps(self, settings=None):
        """Where Monc moved against Monp at a point (the ``ratio`` test before the detector's verdict)."""
        s = settings or SETTINGS
        d = self.d_ratio
        cut = max(float(s.ratio_step), float(s.ratio_sigma) * self.ratio_sigma) if np.isfinite(self.ratio_sigma) \
            else float(s.ratio_step)
        return np.isfinite(d) & (np.abs(np.where(np.isfinite(d), d, 0.0)) >= cut)

    @staticmethod
    def isolated(v, big):
        """Where ``big`` holds and the nearest judged points on each side (finite ``v``) stand less than half as far:
        a single point's excursion, not a level that stepped between points."""
        v = np.asarray(v, float)
        fin = np.flatnonzero(np.isfinite(v))
        out = np.zeros(len(v), bool)
        for k in np.flatnonzero(big):
            i = int(np.searchsorted(fin, k))
            nb = [fin[i - 1]] if i > 0 else []
            nb += [fin[i + 1]] if i + 1 < len(fin) and fin[i + 1] != k else ([fin[i + 2]] if i + 2 < len(fin) else [])
            out[k] = all(abs(v[j]) < 0.5 * abs(v[k]) for j in nb)
        return out

    def beams(self, cut):
        """Where the beam itself (Monp) changed during the point by ``cut`` or more: one point off its neighbours'
        line while the points beside it are not (a level that stepped between points, an undulator gap moving
        between them, divides out and is not flagged)."""
        b = self.d_beam
        big = np.isfinite(b) & (np.abs(np.where(np.isfinite(b), b, 0.0)) >= cut)
        return self.isolated(b, big)

    def spikes(self, settings=None):
        """Where the witness alone stood off its neighbours at one point (the ``spike`` test)."""
        s = settings or SETTINGS
        n = len(self.x)
        w = self.step * self.sigma if np.isfinite(self.sigma) else _nan(n)
        cut = max(float(s.spike), float(s.witness_sigma) * self.sigma) if np.isfinite(self.sigma) else np.inf
        big = np.isfinite(w) & (np.abs(np.where(np.isfinite(w), w, 0.0)) >= cut)
        big &= ~self.real & ~(np.isfinite(self.d_monc) & (self.d_monc <= -s.monc_drop))
        big &= ~(np.isfinite(self.d_ratio) & (np.abs(np.where(np.isfinite(self.d_ratio), self.d_ratio, 0.0))
                                              >= s.ratio_step))
        return self.isolated(w, big)

    def out(self, level=None, drift_cut=None, sigma=None, settings=None):
        """(left out, reason) per point at ``level`` (``LEVELS``; None: the settings' level) under ``settings``
        (None: the defaults). The reason is the first test of ``TESTS`` that leaves the point out, or ''.
        ``drift_cut`` (ln units, 0.10 for 10 %) replaces the witness drift's cut and turns that test on at levels 0
        and 1: the bar (#558). ``sigma`` replaces the step test's cut (0 turns it off)."""
        s = settings or SETTINGS
        level = s.level if level is None else level
        if level not in LEVELS:
            raise ValueError('monitor doubt level: one of %s' % sorted(LEVELS))
        used = set(s.tests)
        sig = float(s.witness_sigma if sigma is None else sigma)
        n = len(self.x)
        why = np.full(n, '', dtype=object)

        def put(mask, reason):
            if reason in used:
                why[(why == '') & np.asarray(mask, bool)] = reason

        def fin(a):
            return np.where(np.isfinite(a), a, 0.0)
        drop = np.isfinite(self.d_monc) & (self.d_monc <= -s.monc_drop)
        w = self.step * self.sigma if np.isfinite(self.sigma) else _nan(n)
        if level >= 1:
            put(self.off, 'off')
            put(self.empty, 'empty')
            if sig:
                put(drop & np.isfinite(self.step) & (np.abs(fin(self.step)) > sig), 'step')
            rs = self.ratio_steps(s)
            v = self.verdict(self.d_ratio, w, self.sigma)
            put(rs & (v > 0) if level == 1 else rs & (v >= 0) if level == 2 else rs, 'ratio')
        if level >= 2:
            put(self.beams(s.beam if level == 2 else s.beam_strict), 'beam')
            put(self.glitch, 'glitch')
            put(self.spikes(s), 'spike')
        if level >= 3:
            put(drop, 'drop')
        cut = drift_cut if drift_cut is not None else (s.drift if level == 2 else s.drift_strict if level >= 3
                                                       else None)
        if cut:
            put(np.isfinite(self.drift) & (np.abs(fin(self.drift)) > float(cut)), 'drift')
        if level >= 2:
            cut = s.ratio_drift if level == 2 else s.ratio_drift_strict
            rd = np.isfinite(self.d_ratio_drift) & (np.abs(fin(self.d_ratio_drift)) > cut)
            if level == 2:      # where the witness changes for real it cannot judge a drift (#559's edge rule)
                rd &= (self.verdict(self.d_ratio_drift, self.drift, self.sigma) >= 0) & ~self.real
            put(rd, 'ratio drift')
        return why != '', why

    def kept_by_detector(self, settings=None):
        """The ratio steps and drifts the detector vetoed (it followed Monc: the beam moved on S1): kept at levels 1
        and 2, and said so in the notes."""
        s = settings or SETTINGS
        n = len(self.x)
        w = self.step * self.sigma if np.isfinite(self.sigma) else _nan(n)
        a = self.ratio_steps(s) & (self.verdict(self.d_ratio, w, self.sigma) < 0)
        rd = np.isfinite(self.d_ratio_drift) & (np.abs(np.where(np.isfinite(self.d_ratio_drift),
                                                               self.d_ratio_drift, 0.0)) > s.ratio_drift)
        b = rd & (self.verdict(self.d_ratio_drift, self.drift, self.sigma) < 0)
        return a | b


def judge(x, monc_rate, monp_rate=None, witness=None, ratio=None, segment=None, wsegment=None, real=None,
          empty=None, settings=None, scatter_outside_real=False):
    """The ``Doubt`` of one series, its points in the order measured: ``x`` the axis its lines are drawn along;
    ``monc_rate``, ``monp_rate`` the monitors' counts per second (``monp_rate`` None: no Monc/Monp tests);
    ``witness`` the detector's witness normalised as the data, over Monc (None: no detector tests); ``ratio`` Monc/
    Monp itself where it is better taken from other columns than the two rates (None: their quotient); ``segment``
    the hardware segment of each point (``segments``; None: one); ``wsegment`` the witness's drift segments (< 0:
    not judged; None: no witness drift test); ``real`` where the witness changes for real; ``empty`` where the
    detector recorded nothing; ``scatter_outside_real``: the witness's scatter from the points outside ``real`` only
    (where it changes for real, its line misfits; EXAFS keeps #559's scatter over every point)."""
    s = settings or SETTINGS
    x = np.asarray(x, float)
    n = len(x)
    seg = np.zeros(n, int) if segment is None else np.asarray(segment, int)
    half = s.neighbours
    d_monc = local_deviation(monc_rate, x, half, seg)
    if witness is not None:
        wv = np.asarray(witness, float)
        dw = local_deviation(wv, x, half, seg)
        use = dw if not (scatter_outside_real and real is not None) else np.where(np.asarray(real, bool), np.nan, dw)
        sigma = _scatter(use, s.witness_floor)
        step = dw / sigma if np.isfinite(sigma) else _nan(n)
        drift = _nan(n) if wsegment is None else segment_drift(x, wv, wsegment, s.drift_min_points)
    else:
        wv, sigma, step, drift = None, float('nan'), _nan(n), _nan(n)
    d_ratio = dr_drift = d_beam = None
    rsig = float('nan')
    if monp_rate is not None:
        mp = np.asarray(monp_rate, float)
        r = np.asarray(ratio, float) if ratio is not None else np.asarray(monc_rate, float) / np.where(mp > 0, mp,
                                                                                                         np.nan)
        d_ratio = local_deviation(r, x, half, seg)
        rsig = _scatter(d_ratio, s.ratio_floor)
        dr_drift = ratio_drift(x, r, seg, s.drift_min_points)
        d_beam = excursion_deviation(mp, x, half, seg, s.beam_strict)    # #831: a dump does not bend its neighbours'
    return Doubt(x, d_monc, step, drift, sigma, witness=wv, d_ratio=d_ratio, ratio_sigma=rsig,
                 d_ratio_drift=dr_drift, d_beam=d_beam, empty=empty, real=real, segment=seg)


def mark_glitches(doubts, tol, settings=None):
    """Glitch positions of a set of series (``doubts``: {name: Doubt}): an x where at least ``glitch_scans`` series,
    and ``glitch_share`` of those whose x range covers it, had a beam event (Monp off its neighbours by
    ``beam_strict`` or more) within ``tol``. Sets each Doubt's ``glitch`` at its points within ``tol`` of one, and
    returns the positions (sorted)."""
    s = settings or SETTINGS
    events = []
    for name, d in doubts.items():
        events += [(float(d.x[k]), name) for k in np.flatnonzero(d.beams(s.beam_strict))]
    events.sort()
    found = []
    i = 0
    while i < len(events):
        j = i
        while j + 1 < len(events) and events[j + 1][0] - events[i][0] <= tol:
            j += 1
        group = events[i:j + 1]
        names = {g[1] for g in group}
        at = float(np.median([g[0] for g in group]))
        cover = [nm for nm, d in doubts.items() if len(d.x) and np.nanmin(d.x) - tol <= at <= np.nanmax(d.x) + tol]
        if len(names) >= s.glitch_scans and len(names) >= s.glitch_share * max(len(cover), 1):
            found.append(at)
            i = j + 1
        else:
            i += 1
    for d in doubts.values():
        g = np.zeros(len(d.x), bool)
        for at in found:
            g |= np.abs(d.x - at) <= tol
        d.glitch = g
    return found


# ---- hardware: segments, and scans whose own motor moves the beam path ----------------------------------------
SLIT_BLADES = tuple(s + b for s in ('S0', 'S1', 'S2', 'S3', 'S4') for b in ('T', 'B', 'L', 'R'))
SLIT_TOL = 1e-4                 # mm: a blade that moved less than this did not move
# a scan of one of these motors moves the beam upstream of Monc, or the slits: an alignment scan, not judged.
# Lower case; the scan command's motor names (ascan ih, a2scan s1t ..., ascan en, ...)
BEAM_PATH_MOTORS = ('ih', 'in_ht', 'in_rot', 'chi', 'phi', 'tth', 'two_thet', 'two_theta', 'theta', 'monot',
                    'mono_y', 'en', 'energy', 'mir1y', 'mir2y', 'mir1_pi', 'mir2_pi', 'mir_st', 'mir_sb', 'mir_sl',
                    'mir_sr')


def scan_motors(command):
    """The motors a SPEC scan command moves (lower case): ``ascan m ...``, ``a2scan m1 ... m2 ...``, ``dscan``,
    ``d2scan``, ``a3scan``; () for anything else (hklscan, escan, timescan, loopscan, getandsave_mca)."""
    w = (command or '').split()
    if not w:
        return ()
    n = {'ascan': 1, 'dscan': 1, 'lup': 1, 'a2scan': 2, 'd2scan': 2, 'a3scan': 3, 'd3scan': 3}.get(w[0], 0)
    return tuple(w[1 + 3 * i].lower() for i in range(n) if 1 + 3 * i < len(w))


def beam_path_motor(command):
    """The first motor of the scan ``command`` that moves the beam path upstream of Monc or a slit, or None: such a
    scan aligns the beamline, and its monitors and detector change by design."""
    for m in scan_motors(command):
        if m in BEAM_PATH_MOTORS or (len(m) == 3 and m[0] == 's' and m[1] in '01234' and m[2] in 'tblr'):
            return m
    return None


def hardware_key(params, gain=True, absorber=True):
    """The hardware a scan's header records that changes Monc/Monp or the witness between scans: every slit blade
    (to ``SLIT_TOL``), the Monc gain and the absorbers. Scans with equal keys can share a segment."""
    p = params or {}
    key = []
    for b in SLIT_BLADES:
        try:
            key.append(round(float(p[b]) / SLIT_TOL))
        except (KeyError, TypeError, ValueError):
            key.append(None)
    if gain:
        key.append(p.get('MoncGain'))
    if absorber:
        key.append(p.get('Absorber'))
    return tuple(key)


def segments(keys):
    """Segment ids along a series from each point's ``hardware_key``: a new segment wherever the key changes (a
    return to an earlier setting is a new segment too: the beam on the slits need not return with it)."""
    out = np.zeros(len(keys), int)
    s = 0
    for i in range(1, len(keys)):
        if keys[i] != keys[i - 1]:
            s += 1
        out[i] = s
    return out


# ---- notes ----------------------------------------------------------------------------------------------------
WHY = {     # each reason's words; %(w)s the witness ('the elastic'), %(m)s the monitor
    'off': 'where the beam was off (%(m)s below %(cps)g counts/s)',
    'empty': 'where the detector recorded nothing',
    'step': 'where %(m)s dropped and %(w)s over it stood more than %(sigma)g sigma off its neighbours',
    'ratio': 'where %(m)s moved against Monp by %(ratio_step)g %% or more',
    'beam': 'where the beam itself (Monp) changed by %(beam)g %% or more during the point',
    'glitch': 'at a glitch of the set (the beam changed there in several scans)',
    'spike': 'where the detector alone jumped by %(spike)g %% or more at one point',
    'drop': 'more %(m)s drops',
    'drift': 'where %(w)s over %(m)s drifted more than %(drift)g %% off its line%(where)s',
    'ratio drift': 'where %(m)s drifted against Monp more than %(ratio_drift)g %%',
}


def note(name, why, monitor='Monc', level=LEVEL, drift_cut=None, sigma=None, settings=None, kept=0,
         witness='the witness', drift_where=''):
    """The note of one series' points left out, by reason (#559's words for its own tests), and of the ratio flags
    the detector vetoed (``kept``)."""
    s = settings or SETTINGS
    n = int(np.sum(why != ''))
    cut = (s.drift if level == 2 else s.drift_strict) if drift_cut is None else drift_cut
    vals = dict(m=monitor, w=witness, where=drift_where, cps=MIN_MONITOR_CPS,
                sigma=float(s.witness_sigma if sigma is None else sigma),
                ratio_step=100 * s.ratio_step, drift=100 * float(cut), spike=100 * s.spike,
                beam=100 * (s.beam if level <= 2 else s.beam_strict),
                ratio_drift=100 * (s.ratio_drift if level <= 2 else s.ratio_drift_strict))
    parts = ['%d %s' % (int(np.sum(why == t)), WHY[t] % vals) for t in NOTE_ORDER if np.any(why == t)]
    head = '%s: ' % name
    if n:
        head += ('%d point%s left out where %s and the detector disagreed (level %d, %s%s): %s'
                 % (n, '' if n == 1 else 's', monitor, level, LEVELS[level],
                    '' if drift_cut is None else ', drift cut %g %%' % (100 * float(drift_cut)), '; '.join(parts)))
    if kept:
        head += ('%s%d point%s where %s moved against Monp kept, %s following %s (the beam moved on S1)'
                 % ('; ' if n else '', kept, '' if kept == 1 else 's', monitor, witness, monitor))
    return head


# ---- glue: a scan's doubt from its SPEC columns, for every technique -------------------------------------------
def as_settings(x=None):
    """``Settings`` from a Settings, the preference's dict (``{}``: the defaults) or None (the defaults)."""
    if isinstance(x, Settings):
        return x
    return Settings.from_prefs(x if isinstance(x, dict) else None)


def scan_axis(scan):
    """(name, values) of the axis a scan's points lie along (``experiment.Scan``): an hklscan's moving index (H, K or
    L), an escan's energy, an ascan's first motor, a loopscan's or timescan's Epoch, else the point number."""
    cols = scan.columns
    w = (scan.command or '').split()
    n = len(next(iter(cols.values()))) if cols else 0
    if w and w[0] == 'hklscan':
        try:
            moving = [ax for ax, a, b in (('H', w[1], w[2]), ('K', w[3], w[4]), ('L', w[5], w[6]))
                      if float(a) != float(b)]
        except (IndexError, ValueError):
            moving = []
        for ax in moving[:1]:
            if ax in cols:
                return ax, np.asarray(cols[ax], float)
    if w and w[0] == 'escan':
        for name in ('Energy', 'en'):
            if name in cols:
                return name, np.asarray(cols[name], float)
    motors = scan_motors(scan.command)
    for m in motors:
        for name in cols:
            if name.lower() == m:
                return name, np.asarray(cols[name], float)
    if motors and cols:                 # a mnemonic (dth for Det_Th): SPEC writes the scanned motor first
        name = next(iter(cols))
        return name, np.asarray(cols[name], float)
    if w and w[0] in ('loopscan', 'timescan') and 'Epoch' in cols:
        return 'Epoch', np.asarray(cols['Epoch'], float)
    return 'point', np.arange(n, dtype=float)


def real_change(x, witness, segment=None, cut=0.3, half=NEIGHBOURS):
    """Where the witness changes for real (the critical angle of an XFNTR scan, a sharp edge): runs of two or more
    consecutive points whose witness stands ``cut`` (30 %) or more off its neighbours' line, and one point each side.
    A single point off its line is not a change for real: it is what the step and spike tests judge."""
    d = local_deviation(witness, x, half, segment)
    big = np.isfinite(d) & (np.abs(np.where(np.isfinite(d), d, 0.0)) >= cut)
    n = len(d)
    out = np.zeros(n, bool)
    k = 0
    while k < n:
        if big[k]:
            j = k
            while j + 1 < n and big[j + 1]:
                j += 1
            if j > k:
                out[max(0, k - 1):min(n, j + 2)] = True
            k = j + 1
        else:
            k += 1
    return out


def _columns(scan):
    """(Monc's counts per second, Monp's or None, Monc/Monp or None, the count times) of a scan's points, or None
    without Monc and a count time."""
    cols = scan.columns
    mc = cols.get('Monc')
    t = cols.get('Seconds')
    if mc is None or t is None or len(mc) != len(t):
        return None
    mc, t = np.asarray(mc, float), np.asarray(t, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        rate = np.where(t > 0, mc / t, np.nan)
        mp = cols.get('Monp')
        if mp is None or len(mp) != len(t):
            return rate, None, None, t
        mp = np.asarray(mp, float)
        return rate, np.where(t > 0, mp / t, np.nan), np.where(mp > 0, mc / mp, np.nan), t


def scan_doubt(scan, witness=None, real='auto', empty=None, x=None, settings=None, drift=False):
    """The ``Doubt`` of one scan (``experiment.Scan``) from its SPEC columns: Monc, Monp and Seconds; None for an
    alignment scan (``beam_path_motor``) or one without Monc or a count time. ``witness``: the detector's witness per
    point, normalised as the data (over Monc), or None; ``real``: where it changes for real ('auto':
    ``real_change``); ``empty``: points whose detector recorded nothing; ``x``: the axis (None: ``scan_axis``);
    ``drift``: judge the witness's drift against one line through the scan (a time series at fixed geometry). Points
    whose Monc counted below ``MIN_MONITOR_CPS`` are marked ``off`` and judge nothing."""
    if beam_path_motor(scan.command):
        return None
    c = _columns(scan)
    if c is None:
        return None
    rate, mp, ratio, _t = c
    n = len(rate)
    off = ~(rate >= MIN_MONITOR_CPS)
    on = ~off
    xx = scan_axis(scan)[1] if x is None else np.asarray(x, float)
    w = None
    if witness is not None and len(witness) == n:
        w = np.where(on, np.asarray(witness, float), np.nan)
    rl = None
    if w is not None:
        rl = real_change(xx, w) if isinstance(real, str) and real == 'auto' else real
    emp = None if empty is None else np.asarray(empty, bool) & on
    d = judge(xx, np.where(on, rate, np.nan), None if mp is None else np.where(on, mp, np.nan), w,
              ratio=None if ratio is None else np.where(on, ratio, np.nan),
              wsegment=np.zeros(n, int) if (drift and w is not None) else None, real=rl, empty=emp,
              settings=settings, scatter_outside_real=True)
    d.off = off
    d.points = [(scan.number, k) for k in range(n)]
    return d


def series_doubt(scans, witness=None, x=None, settings=None, drift=True):
    """The ``Doubt`` of a series of scans of one point or a few each (``getandsave_mca``: single spectra taken one
    after another), judged as one series in the order given: its axis the points' Epoch (else their order), its
    segments broken where the hardware changed between scans (``hardware_key``), the witness's drift judged within
    each segment (fixed geometry: it should stay level). ``witness``: one value per point, in order. None when
    fewer than 3 points have Monc and a count time."""
    rates, mps, ratios, xs, keys, pts = [], [], [], [], [], []
    for sc in scans:
        c = _columns(sc)
        if c is None or beam_path_motor(sc.command):
            continue
        rate, mp, ratio, _t = c
        ep = sc.columns.get('Epoch')
        for k in range(len(rate)):
            rates.append(rate[k])
            mps.append(np.nan if mp is None else mp[k])
            ratios.append(np.nan if ratio is None else ratio[k])
            xs.append(float(ep[k]) if ep is not None and len(ep) == len(rate) else np.nan)
            keys.append(hardware_key(sc.parameters))
            pts.append((sc.number, k))
    if len(rates) < 3:
        return None
    rate = np.array(rates, float)
    off = ~(rate >= MIN_MONITOR_CPS)
    on = ~off
    xx = np.asarray(x, float) if x is not None else np.array(xs, float)
    if not np.all(np.isfinite(xx)):
        xx = np.arange(len(rate), dtype=float)
    seg = segments(keys)
    mp = np.array(mps, float)
    w = None
    if witness is not None and len(witness) == len(rate):
        w = np.where(on, np.asarray(witness, float), np.nan)
    d = judge(xx, np.where(on, rate, np.nan), None if np.all(np.isnan(mp)) else np.where(on, mp, np.nan), w,
              ratio=np.where(on, np.array(ratios, float), np.nan), segment=seg,
              wsegment=seg if (drift and w is not None) else None, settings=settings)
    d.off = off
    d.points = pts
    return d


@dataclass
class Report:
    """The monitor rule on a set of scans (``Experiment.monitor_doubt``): each scan's ``Doubt`` (keyed by its number),
    or one for a series of single points (keyed 'series'), and the settings it is cut with."""
    doubts: dict
    settings: Settings = SETTINGS
    witness: str = 'the witness'
    monitor: str = 'Monc'

    def reasons(self, level=None):
        """{(scan, point index): reason} of every point left out at ``level`` (None: the settings')."""
        out = {}
        for key, d in self.doubts.items():
            gone, why = d.out(level, settings=self.settings)
            pts = d.points or [(key, k) for k in range(len(d.x))]
            for k in np.flatnonzero(gone):
                out[tuple(pts[k])] = str(why[k])
        return out

    def left_out(self, level=None):
        """The (scan, point index) pairs left out at ``level``, sorted."""
        return sorted(self.reasons(level))

    def keep(self, scan, n, level=None):
        """The point indices of ``scan`` (of ``n`` points) kept at ``level``."""
        gone = {p for s, p in self.left_out(level) if s == scan}
        return [k for k in range(n) if k not in gone]

    def notes(self, level=None):
        """One sentence per scan (or series) with points left out, or ratio flags the detector vetoed."""
        s = self.settings
        level = s.level if level is None else level
        out = []
        for key, d in self.doubts.items():
            gone, why = d.out(level, settings=s)
            kept = int(np.sum(d.kept_by_detector(s) & ~gone)) if level in (1, 2) else 0
            if gone.any() or kept:
                name = 'scan %d' % key if isinstance(key, (int, np.integer)) else 'the series of single points'
                out.append(note(name, why, self.monitor, level, settings=s, kept=kept, witness=self.witness))
        return out
