"""Checks on the joins of a reflectivity patch that report and change nothing (DATA_NEEDS 17c, 2026-11-28).

**Slope change across a join** (the owner: "the giveaway is a markedly different slope across the join"). A join
fits one factor, a scale. When the sample, the beam on it or the background changed between the two scans, the
curve's shape changes too, which no factor can absorb. ``slope_change`` fits both scans' overlap points together
in ln R: a level for each scan, one slope and one curvature shared, and a slope change Δs for the later scan. Its
error is inflated by √max(1, χ²/dof) of that fit; ``z = Δs / σ``; ``flagged`` when |z| ≥ ``SLOPE_FLAG``. On the
owner's later beamtimes (docs/studies/excess_remedy_real/slopes/): at Qz 0.05–0.25 the flagged joins (9 %)
carried the misses (23 % against 3 %); above Qz 0.25 they carried the biggest steps (median 14 % against 3.5 %).

**Monc at a slit change** (PHYSICS_ISSUES P29). R is normalised by Monc, which should follow the beam when S1
opens. In some configurations it missed part of the added beam, and the later scan then reads too bright. Where
the truth is known (the calibrated foils, or 1 for the same absorber), a join across a slit change whose step
error d = ln(fitted) − ln(truth) is about −ln(Monc/Monp change) shows it: on the owner's data, in 4 of 14
beamtimes, d / ln(ratio) was −1.0 with steps of −33 to −45 %, and within a few per cent elsewhere
(docs/studies/excess_remedy_real/slits/). ``p29_join`` scores one join, ``p29_run`` a set of them.

**The sample moved between the scans** (#375). The people who ran the owner's later beamtimes moved the sample
sideways between scans, so the beam met a fresh, less dosed spot. ``sample_moves`` reports the change of
``SAMPLE_MOTORS`` (Sample_X, the translation, and Tilt) between the two scans' ``#P`` headers. Sample_H is left
out: the diffractometer moves it with the angle (with the arm heights and 2θ), so it changes at every join of a
reflectivity series (all 95 joins of one of the owner's files, 2026-12-03). A step at such a join is a real
level change between spots, which the fitted factor measures; what it cannot absorb is a change of shape, which
the slope check sees.

What it means for a stitched curve: nothing, when the joins are free. The free factor absorbs a constant
monitor error on the later scan, and the curve is normalised to its plateau. It matters for anything compared
across slit settings without a join (direct-beam or absolute normalisation, fluorescence or GID at other
slits), and for a foil prior, which the reader already refuses across a slit change.
"""
import math
from dataclasses import dataclass, field

import numpy as np

SLOPE_FLAG = 3.0
SLITS = tuple(s + b for s in ('S0', 'S1', 'S2', 'S3', 'S4') for b in ('T', 'B', 'L', 'R'))
P29_BAND = (-1.5, -0.5)       # d / ln(Monc/Monp change) of a join where Monc missed part of the added beam
P29_MIN_STEP = 0.10           # and |d| at least this (ln units)
P29_MIN_JOINS = 3             # joins across a slit change needed to judge a run
MONITOR_TOLERANCE = 0.03
SAMPLE_MOTORS = ('Sample_X', 'Tilt')    # sx (mm) and the tilt (deg); not Sample_H, which follows the angle
SAMPLE_MOVE_TOL = 1e-3                  # a change below this (mm or deg) is not a move


@dataclass
class JoinSlope:
    """The later scan's slope change across a join, in d ln R / dQz (1/Å⁻¹): ``dslope`` ± ``err``, ``z``, the
    fit's ``chi2_dof`` and points ``n``; ``drift`` how far the two scans part over the overlap (ln units)."""
    dslope: float
    err: float
    z: float
    chi2_dof: float
    n: int
    drift: float
    flagged: bool


def slope_change(a, b, flag=SLOPE_FLAG):
    """``JoinSlope`` of scans ``a`` and ``b`` (``patching.Scan``: q, y, sigma) over their overlap, or None with
    fewer than 3 usable overlap points on either side (or 7 together)."""
    lo, hi = float(np.min(b.q)), float(np.max(a.q))
    ka = (np.asarray(a.q) >= lo - 1e-9) & (np.asarray(a.q) <= hi + 1e-9)
    kb = (np.asarray(b.q) >= lo - 1e-9) & (np.asarray(b.q) <= hi + 1e-9)
    q = np.concatenate([np.asarray(a.q, float)[ka], np.asarray(b.q, float)[kb]])
    y = np.concatenate([np.asarray(a.y, float)[ka], np.asarray(b.y, float)[kb]])
    s = np.concatenate([np.asarray(a.sigma, float)[ka], np.asarray(b.sigma, float)[kb]])
    isb = np.concatenate([np.zeros(int(ka.sum())), np.ones(int(kb.sum()))])
    k = (y > 0) & (s > 0) & np.isfinite(y) & np.isfinite(s)
    q, y, s, isb = q[k], y[k], s[k], isb[k]
    if len(q) < 7 or (isb == 0).sum() < 3 or (isb == 1).sum() < 3:
        return None
    x = q - 0.5 * (q.min() + q.max())
    X = np.column_stack([1 - isb, isb, x, x * isb, x * x])
    w = y / s
    A = X * w[:, None]
    rhs = np.log(y) * w
    try:
        p, *_ = np.linalg.lstsq(A, rhs, rcond=None)
        C = np.linalg.inv(A.T @ A)
    except np.linalg.LinAlgError:
        return None
    r = rhs - A @ p
    dof = len(q) - 5
    chi = float(r @ r / dof)
    err = float(math.sqrt(C[3, 3]) * math.sqrt(max(1.0, chi)))
    z = float(p[3] / err) if err > 0 else math.nan
    return JoinSlope(float(p[3]), err, z, chi, int(len(q)), float(p[3] * (hi - lo)), bool(abs(z) >= flag))


def slope_flagged(a_rows, b_rows, flag=SLOPE_FLAG):
    """Whether the slope changed across the join of two scans' rows (columns Qz, R, error; unscaled is fine: the
    fit gives each scan its own level): ``slope_change(...).flagged``, None when it cannot be judged (fewer than 3
    overlap points a side, or no finite z). For ``patching.between_scan_term(slope=)`` (#375)."""
    from .patching import Scan
    try:
        da, db = np.atleast_2d(np.asarray(a_rows, float)), np.atleast_2d(np.asarray(b_rows, float))
        sl = slope_change(Scan(da[:, 0], da[:, 1], da[:, 2]), Scan(db[:, 0], db[:, 1], db[:, 2]), flag)
    except (IndexError, ValueError):
        return None
    return None if sl is None or not np.isfinite(sl.z) else bool(sl.flagged)


def join_slopes(per_scan, order, flag=SLOPE_FLAG):
    """{join: ``slope_flagged`` of its two scans} along ``order``."""
    return {j: slope_flagged(per_scan[order[j]], per_scan[order[j + 1]], flag) for j in range(len(order) - 1)}


def slit_changes(params_a, params_b, tol=1e-4):
    """{blade: change} of the S0–S4 slit blades between two scans' headers (only those that moved)."""
    out = {}
    for k in SLITS:
        try:
            v = float(params_b[k]) - float(params_a[k])
        except (KeyError, TypeError, ValueError):
            continue
        if abs(v) > tol:
            out[k] = v
    return out


def sample_moves(params_a, params_b, tol=SAMPLE_MOVE_TOL, motors=SAMPLE_MOTORS):
    """{motor: change} of the sample's position motors (``SAMPLE_MOTORS``) between two scans' headers, only those
    that moved by more than ``tol`` (#375)."""
    out = {}
    for k in motors:
        try:
            v = float(params_b[k]) - float(params_a[k])
        except (KeyError, TypeError, ValueError):
            continue
        if abs(v) > tol:
            out[k] = v
    return out


def sample_moved(params_a, params_b, tol=SAMPLE_MOVE_TOL, motors=SAMPLE_MOTORS):
    """Whether the sample moved between two scans (``sample_moves`` not empty); None when neither header gives
    any of ``motors`` in both scans (old files): not known (#375; ``patching.between_scan_term(moved=)``)."""
    known = False
    for k in motors:
        try:
            float(params_a[k]), float(params_b[k])
            known = True
        except (KeyError, TypeError, ValueError):
            pass
    return bool(sample_moves(params_a, params_b, tol, motors)) if known else None


def p29_join(step, mon_ratio, slits, band=P29_BAND, min_step=P29_MIN_STEP):
    """For a join across a slit change with a known truth: True when its step error ``step`` (ln) is about
    −ln(``mon_ratio``), as when Monc missed part of the added beam (P29); False when not; None when it cannot be
    judged (no slit moved, no monitor ratio, no step)."""
    if not slits or mon_ratio is None or step is None or not np.isfinite(step) or not mon_ratio > 0:
        return None
    lr = math.log(mon_ratio)
    if abs(lr) < MONITOR_TOLERANCE:
        return None
    return bool(abs(step) >= min_step and band[0] <= step / lr <= band[1])


@dataclass
class RunCheck:
    """``p29_run``'s verdict over the joins of one file: the slit-change joins judged, how many show P29, the
    median d / ln(ratio) and median step (ln), and a sentence."""
    judged: int
    affected: int
    median_ratio: float
    median_step: float
    affected_run: bool
    verdict: str


def p29_run(checks, min_joins=P29_MIN_JOINS, band=P29_BAND, min_step=P29_MIN_STEP):
    """``RunCheck`` from ``JoinCheck``s: the run is flagged when at least ``min_joins`` slit-change joins with a known
    truth have a median d / ln(Monc/Monp) inside ``band`` and a median |d| of at least ``min_step``."""
    use = [c for c in checks if c.p29 is not None]
    if len(use) < min_joins:
        return RunCheck(len(use), 0, math.nan, math.nan, False,
                        'not judged: %d join(s) across a slit change with a known truth (%d needed)' % (len(use), min_joins))
    ratios = np.array([c.step / math.log(c.mon_ratio) for c in use])
    steps = np.array([c.step for c in use])
    med, meds = float(np.median(ratios)), float(np.median(np.abs(steps)))
    hit = bool(band[0] <= med <= band[1] and meds >= min_step)
    n = sum(1 for c in use if c.p29)
    if hit:
        verdict = ('Monc missed part of the added beam at slit changes (P29): %d of %d slit-change joins step by '
                   'about −ln(Monc/Monp), median %+.0f %%. Patch freely across them; do not compare across slit '
                   'settings without a join.' % (n, len(use), 100 * float(np.median(steps))))
    else:
        verdict = ('Monc followed the slit changes: median step %+.1f %% over %d joins (d / ln ratio %.2f).'
                   % (100 * float(np.median(steps)), len(use), med))
    return RunCheck(len(use), n, med, float(np.median(steps)), hit, verdict)


@dataclass
class JoinCheck:
    """One join of a series, checked: the scans, the overlap, the fitted factor and its error (ln), the truth
    where known ('foils' or 'same absorber', its ln value and error), the step error ``step`` = ln(fitted) − ln(truth)
    and its pull ``z``, the slit blades that moved, Monc/Monp across the join, the minutes between the overlap
    points, the slope change, the P29 verdict and the flags as words."""
    join: int
    scan_a: object
    scan_b: object
    q_lo: float
    q_hi: float
    delta: float
    err: float
    absorber_a: object = None
    absorber_b: object = None
    truth: str = None
    known: float = None
    known_err: float = None
    step: float = None
    z: float = None
    slits: dict = field(default_factory=dict)
    mon_ratio: float = None
    minutes: float = None
    slope: JoinSlope = None
    p29: bool = None
    flags: list = field(default_factory=list)
    moved: dict = field(default_factory=dict)       # the sample's motors that moved (sample_moves, #375)

    def summary(self):
        f = '; '.join(self.flags) or 'no flag'
        t = '' if self.step is None else ', step %+.1f %% against the %s (z %+.1f)' % (100 * self.step, self.truth, self.z)
        return 'join %d (%s→%s, Qz %.3f–%.3f): factor %.4f ± %.2f %%%s: %s' % (
            self.join, self.scan_a, self.scan_b, self.q_lo, self.q_hi, math.exp(self.delta), 100 * self.err, t, f)


def flags_of(c):
    out = []
    if c.slope is not None and c.slope.flagged:
        out.append('slope changes across the join (z %+.1f): the sample or beam changed between the scans' % c.slope.z)
    if c.slits:
        out.append('slit moved (%s)' % ', '.join(sorted({k[:2] for k in c.slits})))
    if c.moved:
        out.append('sample moved (%s): the beam is on another spot' % ', '.join('%s %+.3g' % kv
                                                                                for kv in sorted(c.moved.items())))
    if c.p29:
        out.append('step ≈ −ln(Monc/Monp ×%.2f): Monc missed part of the added beam (P29)' % c.mon_ratio)
    if c.z is not None and np.isfinite(c.z) and abs(c.z) > 3:
        out.append('more than 3 errors from the %s' % c.truth)
    return out
