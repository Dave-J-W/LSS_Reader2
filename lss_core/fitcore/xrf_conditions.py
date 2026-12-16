"""The conditions of an MCA spectrum or series, recognised from the data and its stated metadata alone (the fit
bench's hybrid recommender, step 1: docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md, section 7).

    recognise(energy, counts_or_series, line_kev, fwhm_kev, beam_kev, detector=None, family=None,
              neighbours=None, angle_deg=90.0, box=2.0, sigma=None) -> Conditions

``Conditions`` holds one level per axis of the bench (fitbench/levels.py: the same axis ids, level ids and
thresholds), the numbers each level was told from (``measures``) and why, in plain words (``reasons``). A level
that the data cannot tell is 'unknown', never guessed.

**What it reads.** The counts (raw, or normalised with ``sigma``), the energy axis (from the stated calibration),
the line asked for and the stated resolution at it, the beam energy and the scattering angle, the stated detector
(only its Fano factor ``fano``, for the resolution at other energies, and its Si escape multiple ``escape``: never
its tail or shelf, which the detector axis measures), the family's lines and the neighbours' lines from the tables
([(name, keV, relative intensity)], as ``tests/synthetic/mca_more.family_lines`` gives them). Nothing else: no
truth of any spectrum.

**How each axis is measured** (on the sum of the series, the Si escape spectrum stripped first, as the reader's fit
does: fluorescence.strip_escape):

- **signal:** the line's photons per spectrum: the window sum of the line's box (the line ± ``box`` FWHM) less the
  background fitted in that box (a quadratic under Gaussian lines at the stated energies and resolution, one
  common shift, Poisson weights) and less the neighbours' lines, each neighbour measured first in its own box (of
  its four strongest line groups clear of the target's box, the one that measures it with the smallest error),
  divided by the share of the family's photons that falls in the box. A straight background from side bands, as
  the plan first had it, does not hold on the Compton peak's low side: on the shootout's hard case at 10 keV it
  puts the background 14 000 counts a spectrum too high under a line of 1000. Levels by levels.py's thresholds:
  low < 100 <= mid <= 3000 < high.
- **scatter_proximity:** the line's distance from the Compton peak (the beam energy and the angle) in FWHM, as
  levels.py measures it: far > 5 >= near > 2 >= under. The background's level, slope and curvature under the line
  are measured too (``measures``) but do not set the level.
- **family_lines:** the family's other line groups of at least 3 % of the family and more than 1 FWHM from the
  line (closer ones are the line itself, like Ka2 beside Ka1), each fitted in its own box with the rest of the
  family held at the target's photons: one counts when it stands at 3 sigma. The nearest such line inside the box:
  'family_in_window'; within 3 FWHM beyond the box: 'family_beside_window'; else 'single'.
- **neighbours:** a neighbour family that stands at 3 sigma in its own box, with a line whose expected counts are at
  least 3 sigma of the target's box: within 0.6 FWHM of the line 'overlapping' (where 40 % of that line falls in
  the target's central FWHM); within 3 FWHM beyond the box 'nearby_strong' (the neighbour's photons at least the
  target's, levels.py's rule) or 'nearby_weak'; else 'none'. 'unknown' when no neighbours are stated
  (``neighbours=None``: nothing is known of other elements); a stated empty list or mapping says there are none.
- **detector:** Gaussian fits of the line's region (3 FWHM below to 2 above; every stated line at its energy, one
  common shift and width factor), leaving out the low side (0.75 to 2.5 FWHM below the line), on a quadratic and on
  a cubic background. The low side's excess over the fit, as a fraction of the line, is the tail; its error holds
  the counting error and how far the two backgrounds move it. 'tailed' when it stands at 3 sigma and is at least
  0.5 %; 'wider_than_resolution' when the width factor is over ``WIDER_ABOVE`` (1.6) at 3 sigma; 'gaussian' when neither and a 2 %
  tail would have stood at 3 sigma; else 'unknown'. Under a curved excitation scatter the background's form alone
  moves the low side by more than a 1-3 % tail, so on the bench's spectra this axis is mostly 'unknown'.
- **calibration:** the shift of the elastic (Rayleigh) peak from the beam energy where the spectrum holds it (a
  Gaussian for it and one for the Compton peak on a straight line), else the line's shift in its box fit: off when
  it is more than ``CALIBRATION_OFF`` FWHM and 3 sigma, and then 'offset_error', since one peak cannot tell
  an offset from a gain error. The line's shift is not used beside the elastic: a steep background pulls it (by
  0.1 FWHM on the Compton peak's low side at 10 keV). 'unknown' when there is no elastic peak and the line is too
  weak.
- **series:** one spectrum: 'single'. Else the sum's shape is held fixed and each spectrum scaled to it, away from
  the stated lines (a chi-square test of homogeneity on bins of at least 20 counts a spectrum): 'changing' when its
  misfit stands 5 sigma above chance, else 'stable'.

**Where the thresholds come from: the tuning half only.** The levels' own thresholds (signal, scatter proximity) are
levels.py's. The recogniser's own were set on the bench's tuning half alone (fitbench.rules.make_split: the
synthetic spectra's tuning conditions and the real blanks' tuning blanks E10-f, E9.2-c and E6.1-c), with every
threshold switched off and the bench's own draws (its seeds, replicates 0-4 of each synthetic condition and 0-1 of
each blank's with a line), 232 series, and for the series axis the tuning XFNTR curves too; no held-out spectrum
was looked at. The levels the truth implies are fitbench.levels'.

- ``CALIBRATION_OFF`` = 0.089 FWHM: midway, to two figures, between the largest shift of the elastic peak on a
  tuning spectrum whose energy scale is exact (0.058 FWHM, measured_12keV: the Compton peak beside it pulls the
  fitted peak) and the smallest on a tuning spectrum whose scale is off (0.119 FWHM, offset_-0.02; gain_-0.003
  gives 0.17). Every such shift has a sigma under 0.001 FWHM, so the 3 sigma test does not bind there. It was
  0.08, set with the held-out offset_+0.02 in view; set on the tuning half alone it moved to 0.089.
- ``ELASTIC_MIN`` = 1000 counts: on the tuning half a spectrum without an elastic peak holds at most 235 counts in
  its place (the background), and one with an elastic peak at least 3e5, so any value between gives the same
  levels there; 1000 is four times the largest empty one, and at 1000 counts a Gaussian peak's centre is measured to
  0.42 / sqrt(1000) = 0.013 FWHM by counting alone, under a third of ``CALIBRATION_OFF``. Unchanged.
- ``SERIES_Z`` = 5 sigma: the homogeneity test's z is a standard normal for a series whose scatter stays the same.
  On the tuning half the largest z of such a series is 2.45 (hard_shells; the blanks' largest 1.19), and the
  smallest of a series whose scatter changes (the tuning XFNTR curves xfntr_smooth, xfntr_hard, xfntr_hard_cu,
  xfntr_er_L, replicates 0-2 of their own draws) is 512, so any value between gives the same levels there; 5 is
  the usual five sigma, twice the largest stable one. Unchanged.
- ``TAIL_MIN`` = 0.5 %: half the smallest tail of the tuning half's tailed detectors (the hard case's 1 %; the
  measured detector's is 2 %, tail_3pc's 3 %, the tuning blanks' 1.8 to 5.2 %). On the tuning half every tail
  that stood at 3 sigma was at least 2.9 % of the line, so it does not bind there. Unchanged.
- ``TAIL_SEEN`` = 2 %: twice that smallest tail, and below the least 3 sigma any tailed tuning spectrum gave
  (2.6 %), so no tuning spectrum with a tailed detector is called 'gaussian'. Unchanged.
- ``WIDER_ABOVE`` = 1.6 (the width factor over the stated resolution): measured the same way (the tuning series
  above, 252 with the XFNTR curves), the width factor of the Gaussian fit stood at 3 sigma above 1 on 7 series not
  called tailed, at 1.08 to 1.50 (the largest E9.2-c|Ni K|3000|0.1, 1.50, sigma 0.16). No tuning spectrum has a line wider than its stated
  resolution (the bench states the true one), so every 'wider_than_resolution' there is wrong: at 1.25 three were
  (two tailed real blanks, E9.2-c|Ni K|3000 at 0.1 and 0.3, and zn_cu_0.3, whose Cu K line widens the fit), and any
  value above 1.50 gives none. Moved from 1.25 (set by hand) to 1.6, just above that largest one; the three are now
  'unknown' (a 2 % tail would not stand at 3 sigma on them).
- ``OVERLAP_FWHM`` = 0.6 (a neighbour's line within this of the line: 'overlapping'): on the tuning half the lines
  of the overlapping neighbour (as_by_pb's Pb L) lie 0.10 and 0.42 FWHM from the line, and the nearest line of a
  nearby one (co_by_fe's Fe Kb) 0.76 FWHM; any value between 0.42 and 0.76 gives the same levels there, and 0.6 is
  near the middle (0.59). Recognised: 5 of 5 overlapping, 5 of 5 nearby_strong right. Unchanged.
- ``BESIDE_FWHM`` = 3 (a neighbour's line, or a family line, within this beyond the box: 'nearby', 'beside the
  window'): on the tuning half the nearby neighbours' lines (zn_cu_0.3, zn_cu_3, co_by_fe, xfntr_hard_cu) lie 0.76
  to 3.25 FWHM from the line, at most 1.25 beyond the box of 2, and no stated neighbour's line lies farther within
  reach; the family axis's truth never says 'beside the window' there (levels.py tells only 'family_in_window').
  So any value of at least 1.25 gives the same levels on the tuning half, which cannot set it further. Unchanged.

How often the levels found this way are wrong on the tuning half, per axis, is on
docs/studies/fitbench/recommender.md (from ``docs/studies/fitbench/recognition_tuning.csv``, written by
xrf-fitbench's ``python -m engines.xrf_recommend --tuning-recognition``); the held-out half's is beside it.

numpy and scipy only.
"""
from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np

from . import fluorescence as fluo

UNKNOWN = 'unknown'
AXES = ('signal', 'scatter_proximity', 'family_lines', 'neighbours', 'detector', 'calibration', 'series')

# levels.py's thresholds (a test holds them equal)
LOW_BELOW = 100       # low < 100 <= mid <= 3000 < high (the line's photons)
HIGH_ABOVE = 3000
FAR_ABOVE = 5         # far > 5 FWHM >= near > 2 FWHM >= under (the line's distance from the Compton peak)
UNDER_AT_MOST = 2
ELECTRON_KEV = 511.0

# the recogniser's own
SIGNIFICANT = 3.0          # sigma: a line, a neighbour, a tail, a shift
BOX_LINE_MIN = 0.03        # a line of at least this share of its family gets a box of its own
STATED_LINE_MIN = 0.01     # the series test leaves out the boxes of every stated line of this share or more
RESOLVED_FWHM = 1.0        # a family line closer than this to the line is the line itself
BESIDE_FWHM = 3.0          # 'beside the window' / 'nearby': within this beyond the box; tuning half (docstring)
OVERLAP_FWHM = 0.6         # 'overlapping': within this of the line; tuning half (docstring)
REGION_BELOW, REGION_ABOVE = 3.0, 2.0        # FWHM: the region of the Gaussian fit
LOW_SIDE = (0.75, 2.5)                       # FWHM below the line: left out of the fit, its excess the tail
TAIL_MIN = 0.005           # the least tail called a tail (fraction of the line); tuning half (docstring)
TAIL_SEEN = 0.02           # 'gaussian' only where a tail this large would have stood at 3 sigma; tuning half
WIDER_ABOVE = 1.6          # width factor over the stated resolution; tuning half (docstring)
CALIBRATION_OFF = 0.089    # FWHM: a peak farther than this from its stated energy is off; tuning half (docstring)
ELASTIC_MIN = 1000.0       # counts in the sum's Rayleigh peak to use it for the calibration; tuning half
SERIES_BIN_COUNTS = 20.0   # per spectrum, for the homogeneity test
SERIES_Z = 5.0             # sigma: the series test's 'changing'; tuning half (docstring)


@dataclass
class Conditions:
    """One level per axis (``AXES``; the level ids of fitbench/conditions.py, or 'unknown'), the numbers they
    were told from (``measures``) and why (``reasons``, per axis, plain words)."""
    signal: str = UNKNOWN
    scatter_proximity: str = UNKNOWN
    family_lines: str = UNKNOWN
    neighbours: str = UNKNOWN
    detector: str = UNKNOWN
    calibration: str = UNKNOWN
    series: str = UNKNOWN
    measures: dict = field(default_factory=dict)
    reasons: dict = field(default_factory=dict)

    def levels(self):
        """{axis id: level id}, as fitbench.levels.levels gives them."""
        return {a: self.__dict__[a] for a in AXES}


# ---- the stated metadata ------------------------------------------------------------------------------------

def _stated(detector, key):
    """The stated detector's ``key`` (a mapping's item or an object's field), None when it states none."""
    if detector is None:
        return None
    d = detector if isinstance(detector, Mapping) else vars(detector)
    v = d.get(key)
    return None if v is None else float(v)


def compton_kev(beam_kev, angle_deg=90.0):
    return beam_kev / (1 + beam_kev / ELECTRON_KEV * (1 - np.cos(np.radians(angle_deg))))


def _resolution(line_kev, fwhm_kev, detector):
    """FWHM (keV) at any energy: the stated FWHM at the line, scaled by the Si law with the stated Fano factor
    (fluorescence.SI_FANO when none is stated)."""
    fano = _stated(detector, 'fano') or fluo.SI_FANO
    k = 8 * np.log(2) * fluo.SI_EPS_KEV * fano
    noise2 = max(fwhm_kev ** 2 - k * line_kev, (0.2 * fwhm_kev) ** 2)

    def fwhm(e):
        return float(np.sqrt(noise2 + k * max(float(e), 0.0)))
    return fwhm


def _lines(lines):
    return [(str(n), float(e), float(r)) for n, e, r in (lines or ())]


def _families(line_kev, family, neighbours):
    """[(name, [(line, keV, share)])], the target first; shares normalised to the family's sum."""
    out = [('target', _lines(family) or [('line', float(line_kev), 1.0)])]
    if isinstance(neighbours, Mapping):
        items = list(neighbours.items())
    else:
        items = [('neighbour %d' % i, v) for i, v in enumerate(neighbours or ())]
    out += [(str(k), _lines(v)) for k, v in items if _lines(v)]
    norm = []
    for name, ls in out:
        tot = sum(r for _, _, r in ls) or 1.0
        norm.append((name, [(n, e, r / tot) for n, e, r in ls]))
    return norm


# ---- boxes and their fits -----------------------------------------------------------------------------------

def _gauss(e, centre, fwhm, step):
    s = fwhm / (2 * np.sqrt(2 * np.log(2)))
    return np.exp(-0.5 * ((e - centre) / s) ** 2) / (s * np.sqrt(2 * np.pi)) * step


def _profile(e, lines, fwhm, step, shift=0.0, scale=1.0):
    """Counts per channel of one photon of a family (its Gaussian lines)."""
    out = np.zeros_like(e)
    for _, c, r in lines:
        out += r * _gauss(e, c + shift, scale * fwhm(c), step)
    return out


def _clusters(lines, fwhm, least):
    """Line groups (keV, share) of a family: lines within half a FWHM merged, groups under ``least`` dropped."""
    groups = []
    for _, c, r in sorted(lines, key=lambda t: t[1]):
        if groups and c - groups[-1][0] / groups[-1][1] < 0.5 * fwhm(c):
            groups[-1] = (groups[-1][0] + c * r, groups[-1][1] + r)
        else:
            groups.append((c * r, r))
    return [(w / r, r) for w, r in groups if r >= least]


def _own_lines(lines, line_kev, half, e, fwhm, box):
    """Where a neighbour family can be measured: its line groups outside the target's box (else all of them), on
    the spectrum, the four strongest."""
    groups = [(r, c) for c, r in _clusters(lines, fwhm, BOX_LINE_MIN)
              if e.min() + box * fwhm(c) <= c <= e.max() - box * fwhm(c)]
    clear = [t for t in groups if abs(t[1] - line_kev) > half + box * fwhm(t[1])]
    return [c for _, c in sorted(clear or groups, reverse=True)[:4]]


def _box_fit(e, y, centre, half, comps, fwhm, step):
    """A box (centre ± half) fitted as the reader's fit is (Poisson weights, two passes): Gaussian lines at the
    stated energies and resolution with one common shift (within half a FWHM), on a quadratic background.
    ``comps``: [(key, lines, amplitude or None)], a held amplitude kept, a free one fitted; only components with
    a line that reaches the box (within 2 FWHM of it) take part. Returns dict(amp, sigma ({key: photons}, the
    held ones' sigma 0), inbox ({key: counts in the box per photon}), box_sum, bg_sum) or None."""
    from scipy.optimize import least_squares
    inside = (e >= centre - half) & (e <= centre + half)
    if inside.sum() < 6:
        return None
    x, yk = e[inside], y[inside]
    Fc = fwhm(centre)
    # a free component must put at least 2 % of its photons in the box (else its amplitude is not measured here)
    parts = [(k, ls, a) for k, ls, a in comps
             if ls and any(centre - half - 2 * fwhm(c) <= c <= centre + half + 2 * fwhm(c) for _, c, _ in ls)
             and (a is not None or _profile(x, ls, fwhm, step).sum() >= 0.02)]
    free = [k for k, _, a in parts if a is None]
    if not free:
        return None
    nf = len(free)
    u = (x - centre) / Fc

    def model(t):
        mo = t[nf + 1] + t[nf + 2] * u + t[nf + 3] * u ** 2
        j = 0
        for k, ls, a in parts:
            amp = t[1 + j] if a is None else a
            j += a is None
            mo = mo + amp * _profile(x, ls, fwhm, step, t[0])
        return mo
    b0 = np.polyfit(u, yk, 1)
    top = max(float(yk.max() - np.median(yk)), 1.0) * Fc / step * 1.06
    t = np.r_[0.0, [top] * nf, max(b0[1], 0.0), b0[0], 0.0]
    lb = np.r_[-0.5 * Fc, [-np.inf] * (nf + 3)]
    ub = np.r_[0.5 * Fc, [np.inf] * (nf + 3)]
    sig = np.sqrt(np.maximum(yk, 1.0))
    try:
        for _ in range(3):
            r = least_squares(lambda tt: (model(tt) - yk) / sig, t, bounds=(lb, ub), method='trf', x_scale='jac',
                              max_nfev=400)
            t = r.x
            sig = np.sqrt(np.maximum(model(t), 1.0))
    except (ValueError, np.linalg.LinAlgError):
        return None
    cov = np.linalg.pinv(r.jac.T @ r.jac)
    amp, sigma, inbox = {}, {}, {}
    j = 0
    for k, ls, a in parts:
        if a is None:
            amp[k], sigma[k] = float(t[1 + j]), float(np.sqrt(max(cov[1 + j, 1 + j], 0.0)))
            j += 1
        else:
            amp[k], sigma[k] = float(a), 0.0
        inbox[k] = float(_profile(x, ls, fwhm, step, t[0]).sum())
    bg = t[nf + 1] + t[nf + 2] * u + t[nf + 3] * u ** 2
    return dict(amp=amp, sigma=sigma, inbox=inbox, box_sum=float(yk.sum()), bg_sum=float(bg.sum()),
                shift=float(t[0]), shift_sigma=float(np.sqrt(max(cov[0, 0], 0.0))))


# ---- the Gaussian fit of the line region --------------------------------------------------------------------

def _region_fit(e, y, fams, fwhm, step, line_kev, start, leave_out, deg=2):
    """Least squares (Poisson weights from the model, two passes) of the region: every stated line in it, one
    shift and width factor, one amplitude per family, a polynomial background of degree ``deg`` in
    (E - line) / FWHM. Returns dict
    (theta, cov, model(e_subset), keep) or None."""
    from scipy.optimize import least_squares
    F0 = fwhm(line_kev)
    region = (e >= line_kev - REGION_BELOW * F0) & (e <= line_kev + REGION_ABOVE * F0)
    keep = region & ~leave_out
    if keep.sum() < 10:
        return None
    lo, hi = line_kev - (REGION_BELOW + 2) * F0, line_kev + (REGION_ABOVE + 2) * F0
    used = [i for i, (_, ls) in enumerate(fams) if any(lo <= c <= hi for _, c, _ in ls)]
    if 0 not in used:
        return None
    x, yk = e[region], y[region]
    u = (x - line_kev) / F0
    nf = len(used)

    def model(t, xx=None):
        xx = x if xx is None else xx
        uu = (xx - line_kev) / F0
        m = np.polyval(t[nf + 2:][::-1], uu)
        for j, i in enumerate(used):
            m = m + t[2 + j] * _profile(xx, fams[i][1], fwhm, step, t[0], t[1])
        return m
    mask = keep[region]
    b0 = np.polyfit(u[mask], yk[mask], 1) if mask.sum() > 2 else [0.0, float(np.median(yk))]
    t0 = np.r_[0.0, 1.0, [max(float(start[i]), 1.0) for i in used], b0[1], b0[0], [0.0] * (deg - 1)]
    lb = np.r_[-F0, 0.5, [-np.inf] * (nf + deg + 1)]
    ub = np.r_[F0, 3.0, [np.inf] * (nf + deg + 1)]
    sig = np.sqrt(np.maximum(yk, 1.0))
    t = t0
    try:
        for _ in range(2):
            r = least_squares(lambda tt: ((model(tt) - yk) / sig)[mask], t, bounds=(lb, ub), method='trf',
                              x_scale='jac', max_nfev=400)
            t = r.x
            sig = np.sqrt(np.maximum(model(t), 1.0))
        r = least_squares(lambda tt: ((model(tt) - yk) / sig)[mask], t, bounds=(lb, ub), method='trf',
                          x_scale='jac', max_nfev=400)
    except (ValueError, np.linalg.LinAlgError):
        return None
    t = r.x
    cov = np.linalg.pinv(r.jac.T @ r.jac)
    return dict(theta=t, cov=cov, model=model, used=used, x=x, y=yk, region=region, nf=nf, F0=F0)


def _sum_model_error(fit, sel):
    """sigma of the model's sum over channels ``sel`` of the region, from the fit's covariance."""
    t = fit['theta']
    base = fit['model'](t)[sel].sum()
    g = np.zeros(len(t))
    for k in range(len(t)):
        h = 1e-6 * max(abs(t[k]), 1e-3)
        tt = t.copy()
        tt[k] += h
        g[k] = (fit['model'](tt)[sel].sum() - base) / h
    return float(np.sqrt(max(g @ fit['cov'] @ g, 0.0)))


def _elastic_shift(e, y, beam_kev, angle_deg, fwhm):
    """(shift keV, sigma) of the Rayleigh peak from the beam energy, or None: a Gaussian for it and one for the
    Compton peak on a straight line, over the Compton peak - 3 FWHM to the beam + 3 FWHM."""
    from scipy.optimize import least_squares
    Fb = fwhm(beam_kev)
    ec = compton_kev(beam_kev, angle_deg)
    region = (e >= ec - 3 * Fb) & (e <= beam_kev + 3 * Fb)
    if region.sum() < 12 or beam_kev + 2 * Fb > e.max():
        return None
    x, yk = e[region], y[region]
    step = float(np.median(np.diff(e)))
    top = (x >= beam_kev - 0.5 * Fb) & (x <= beam_kev + 0.5 * Fb)
    if yk[top].sum() < ELASTIC_MIN:
        return None

    def model(t):
        return (t[0] * _gauss(x, beam_kev + t[1], t[2] * Fb, step) + t[3] * _gauss(x, ec + t[4], t[5] * Fb, step)
                + t[6] + t[7] * (x - beam_kev))
    a0 = float(yk[top].sum()) * 1.3
    t0 = np.array([a0, 0.0, 1.0, a0, 0.0, 2.0, float(np.min(yk)), 0.0])
    lb = np.array([0.0, -Fb, 0.5, 0.0, -2 * Fb, 0.5, -np.inf, -np.inf])
    ub = np.array([np.inf, Fb, 3.0, np.inf, 2 * Fb, 8.0, np.inf, np.inf])
    sig = np.sqrt(np.maximum(yk, 1.0))
    try:
        r = least_squares(lambda t: (model(t) - yk) / sig, t0, bounds=(lb, ub), method='trf', x_scale='jac',
                          max_nfev=600)
        sig = np.sqrt(np.maximum(model(r.x), 1.0))
        r = least_squares(lambda t: (model(t) - yk) / sig, r.x, bounds=(lb, ub), method='trf', x_scale='jac',
                          max_nfev=600)
    except (ValueError, np.linalg.LinAlgError):
        return None
    cov = np.linalg.pinv(r.jac.T @ r.jac)
    if r.x[0] < ELASTIC_MIN:
        return None
    return float(r.x[1]), float(np.sqrt(max(cov[1, 1], 0.0))), Fb


# ---- the series ---------------------------------------------------------------------------------------------

def _series_z(Y, keep):
    """(z, chi2, dof): the chi-square test of homogeneity of the spectra's shapes over the channels ``keep``,
    on bins of at least SERIES_BIN_COUNTS counts a spectrum."""
    T = Y[:, keep]
    mean = T.mean(axis=0)
    edges, acc = [0], 0.0
    for k, v in enumerate(mean):
        acc += v
        if acc >= SERIES_BIN_COUNTS:
            edges.append(k + 1)
            acc = 0.0
    if len(edges) < 3:
        return None
    edges[-1] = T.shape[1]
    B = np.add.reduceat(T, edges[:-1], axis=1)
    rows, cols = B.sum(axis=1, keepdims=True), B.sum(axis=0, keepdims=True)
    exp = rows * cols / B.sum()
    ok = exp > 0
    chi2 = float(np.sum(((B - exp) ** 2 / np.where(ok, exp, 1.0))[ok]))
    dof = (B.shape[0] - 1) * (B.shape[1] - 1)
    return (chi2 - dof) / np.sqrt(2 * dof), chi2, dof


# ---- the entry point ----------------------------------------------------------------------------------------

def _level_signal(p):
    if p < LOW_BELOW:
        return 'low'
    return 'mid' if p <= HIGH_ABOVE else 'high'


def recognise(energy, counts_or_series, line_kev, fwhm_kev, beam_kev, detector=None, family=None, neighbours=None,
              angle_deg=90.0, box=2.0, sigma=None):
    """The conditions of a spectrum (1-D counts) or series (2-D, one spectrum a row) on the axis ``energy`` (keV,
    from the stated calibration): module docstring. ``line_kev``: the line asked for; ``fwhm_kev``: the stated
    resolution there; ``beam_kev``, ``angle_deg``: the beam and the scattering angle; ``detector``: the stated
    detector (a mapping or an object with fields; only ``fano`` and ``escape`` are read); ``family``: the target family's lines and
    ``neighbours`` the other elements' ({name: lines} or [lines]), each [(name, keV, relative intensity)];
    ``box``: the line's box, ± this many FWHM; ``sigma``: the counts' errors when they are normalised counts (each
    spectrum is then rescaled to counts by its sum over its summed variance)."""
    e = np.asarray(energy, float)
    Y = np.atleast_2d(np.asarray(counts_or_series, float))
    if sigma is not None:
        S = np.atleast_2d(np.asarray(sigma, float))
        k = Y.sum(axis=1) / np.maximum((S ** 2).sum(axis=1), 1e-300)
        Y = Y * k[:, None]
    nspec = Y.shape[0]
    y = Y.sum(axis=0)
    line_kev, fwhm_kev, beam_kev = float(line_kev), float(fwhm_kev), float(beam_kev)
    fwhm = _resolution(line_kev, fwhm_kev, detector)
    step = float(np.median(np.abs(np.diff(e))))
    fams = _families(line_kev, family, neighbours)
    out = Conditions()
    m, why = out.measures, out.reasons
    m['spectra'] = nspec

    # the Si escape spectrum off, as the reader's fit does
    esc = _stated(detector, 'escape')
    esc = 1.0 if esc is None else esc
    if esc > 0:
        y = fluo.strip_escape(np.column_stack([e, y, np.sqrt(np.maximum(y, 0.0))]), esc)[:, 1]

    # scatter proximity (from the metadata, as levels.py)
    ec = compton_kev(beam_kev, angle_deg)
    d = abs(ec - line_kev) / fwhm_kev
    m.update(compton_kev=float(ec), compton_fwhm=float(d), elastic_fwhm=float(abs(beam_kev - line_kev) / fwhm_kev))
    out.scatter_proximity = 'far' if d > FAR_ABOVE else ('near' if d > UNDER_AT_MOST else 'under')
    why['scatter_proximity'] = ('the line is %.1f FWHM from the Compton peak at %.3f keV (beam %.3g keV, %.4g deg)'
                                % (d, ec, beam_kev, angle_deg))

    # signal: each neighbour measured in its own box, then the target's box with the neighbours held there
    half = box * fwhm_kev
    p, sp = np.zeros(len(fams)), np.zeros(len(fams))
    for i in range(1, len(fams)):
        best = None                     # of its boxes, the one that measures it best (its shift not at the bound)
        for c in _own_lines(fams[i][1], line_kev, half, e, fwhm, box):
            f = _box_fit(e, y, c, box * fwhm(c), [(k, ls, None) for k, (_, ls) in enumerate(fams)], fwhm, step)
            if (f is not None and i in f['amp'] and f['sigma'][i] > 0 and abs(f['shift']) < 0.45 * fwhm(c)
                    and (best is None or f['sigma'][i] < best[1])):
                best = (f['amp'][i], f['sigma'][i])
        if best is not None:
            p[i], sp[i] = best
    comps = [(0, fams[0][1], None)] + [(i, fams[i][1], p[i]) for i in range(1, len(fams))]
    tf = _box_fit(e, y, line_kev, half, comps, fwhm, step)
    if tf is None or 0 not in tf['amp'] or tf['inbox'][0] <= 0:
        why['signal'] = 'the line\'s box is not on the spectrum'
        return out
    held = sum(tf['amp'][k] * tf['inbox'][k] for k in tf['amp'] if k != 0)
    net = tf['box_sum'] - tf['bg_sum'] - held
    p[0], sp[0] = net / tf['inbox'][0], tf['sigma'][0]
    pt, st = float(p[0]), float(sp[0])
    tbox = float(np.sqrt(max(tf['box_sum'], 1.0)))
    m.update(photons=pt / nspec, photons_sigma=st / nspec, box_net=float(net), box_counts=float(tf['box_sum']),
             line_fit_photons=float(tf['amp'][0]) / nspec)
    out.signal = _level_signal(pt / nspec)
    why['signal'] = ('%.4g photons a spectrum (sigma %.2g): the box\'s window sum less the background fitted in it '
                     '(a quadratic under Gaussian lines at the stated energies and resolution)%s'
                     % (pt / nspec, st / nspec, ' and the neighbours\' lines measured in their own boxes'
                        if len(fams) > 1 else ''))

    # family lines, each group measured in its own box with the rest of the family held at the target's photons
    found = []
    for c, r in _clusters(fams[0][1], fwhm, BOX_LINE_MIN):
        if abs(c - line_kev) <= RESOLVED_FWHM * fwhm_kev or c < e.min() or c > e.max():
            continue
        mine = [t for t in fams[0][1] if abs(t[1] - c) < 0.5 * fwhm(c)]
        rest = [t for t in fams[0][1] if t not in mine]
        cs = [('group', mine, None), ('rest', rest, pt)] + [(i, fams[i][1], p[i]) for i in range(1, len(fams))]
        f = _box_fit(e, y, c, box * fwhm(c), cs, fwhm, step)
        if f is None or 'group' not in f['amp'] or not f['sigma']['group'] > 0:
            continue
        z = f['amp']['group'] / f['sigma']['group']
        if z >= SIGNIFICANT:
            found.append((abs(c - line_kev) / fwhm_kev, c, float(z)))
    if len(fams[0][1]) <= 1 and family is None:
        why['family_lines'] = 'no family lines stated'
    elif not found:
        out.family_lines = 'single'
        why['family_lines'] = 'no other line of the family stands at 3 sigma in its own box'
    else:
        dmin, c, z = min(found)
        out.family_lines = ('family_in_window' if dmin <= box else
                            'family_beside_window' if dmin <= box + BESIDE_FWHM else 'single')
        why['family_lines'] = ('the family\'s line at %.3f keV is %.1f FWHM from the line, %.1f sigma in its box'
                               % (c, dmin, z))
    m['family_lines_found'] = [(float(c), float(dd), z) for dd, c, z in found]

    # neighbours
    if neighbours is None:
        why['neighbours'] = "no other element's lines stated (an empty list states none)"
    elif len(fams) == 1:
        out.neighbours = 'none'
        why['neighbours'] = 'no other element stated'
    else:
        best, best_why = 'none', 'no stated neighbour stands at 3 sigma with a line within reach'
        rank = {'none': 0, 'nearby_weak': 1, 'nearby_strong': 2, 'overlapping': 3}
        m['neighbour_photons'] = {}
        for i in range(1, len(fams)):
            name, ls = fams[i]
            m['neighbour_photons'][name] = (float(p[i]) / nspec, float(sp[i]) / nspec)
            if not (sp[i] > 0 and p[i] >= SIGNIFICANT * sp[i]):
                continue
            for _, c, r in ls:
                dd = abs(c - line_kev) / fwhm_kev
                if p[i] * r < SIGNIFICANT * tbox:
                    continue
                if dd <= OVERLAP_FWHM:
                    lev = 'overlapping'
                elif dd <= box + BESIDE_FWHM:
                    lev = 'nearby_strong' if p[i] >= p[0] else 'nearby_weak'
                else:
                    continue
                if rank[lev] > rank[best]:
                    best = lev
                    best_why = ('%s\'s line at %.3f keV is %.2f FWHM from the line; %s has %.3g photons a spectrum '
                                'to the target\'s %.3g' % (name, c, dd, name, p[i] / nspec, p[0] / nspec))
        out.neighbours, why['neighbours'] = best, best_why

    # detector: Gaussian fits of the line's region without its low side, on a quadratic and on a cubic background
    low = (e >= line_kev - LOW_SIDE[1] * fwhm_kev) & (e <= line_kev - LOW_SIDE[0] * fwhm_kev)
    fits = [_region_fit(e, y, fams, fwhm, step, line_kev, p, low, deg) for deg in (2, 3)]
    if all(f is not None for f in fits) and pt > SIGNIFICANT * st:
        got = []
        for fit in fits:
            t, cv = fit['theta'], fit['cov']
            sel = low[fit['region']]
            excess = float(fit['y'][sel].sum() - fit['model'](t)[sel].sum())
            err = float(np.sqrt(np.sum(np.maximum(fit['model'](t)[sel], 1.0)) + _sum_model_error(fit, sel) ** 2))
            got.append((excess, err, float(t[1]), float(np.sqrt(max(cv[1, 1], 0.0)))))
        excess = got[0][0]
        spread = abs(got[0][0] - got[1][0])          # how much the background's form moves the excess
        err = float(np.hypot(max(got[0][1], got[1][1]), spread))
        width = min(got[0][2], got[1][2])
        swidth = float(np.hypot(max(got[0][3], got[1][3]), abs(got[0][2] - got[1][2])))
        amp = pt
        tail = excess / amp if amp > 0 else float('nan')
        m.update(tail_fraction=tail, tail_sigma=err / amp if amp > 0 else float('nan'), width_factor=width,
                 width_sigma=swidth, tail_background_spread=spread / amp if amp > 0 else float('nan'))
        t = fits[0]['theta']
        nf = fits[0]['nf']
        m.update(background_level=float(t[nf + 2]), background_slope_per_kev=float(t[nf + 3] / fits[0]['F0']),
                 background_curvature=float(t[nf + 4] / fits[0]['F0'] ** 2))
        if amp > 0 and excess > SIGNIFICANT * err and tail >= TAIL_MIN:
            out.detector = 'tailed'
            why['detector'] = ('the low side holds %.2g %% of the line over the Gaussian fit (%.1f sigma, the '
                               'background\'s form included)' % (100 * tail, excess / err))
        elif width > WIDER_ABOVE and width - 1 > SIGNIFICANT * swidth:
            out.detector = 'wider_than_resolution'
            why['detector'] = 'the line is %.2f x the stated resolution (sigma %.2g)' % (width, swidth)
        elif amp > 0 and SIGNIFICANT * err <= TAIL_SEEN * amp:
            out.detector = 'gaussian'
            why['detector'] = ('no tail on the low side (%.2g %% of the line, sigma %.2g %%), width %.2f x the '
                               'stated' % (100 * tail, 100 * err / amp, width))
        else:
            why['detector'] = ('cannot tell: a %g %% tail would stand at %.1f sigma only (the counts and the '
                               'background\'s form under the line)'
                               % (100 * TAIL_SEEN, TAIL_SEEN * amp / err if err > 0 else 0.0))
    else:
        why['detector'] = 'the line is not measured (too weak, or its region is off the spectrum)'

    # calibration: the elastic peak's shift where the spectrum holds it (strong, at the stated beam energy), else
    # the line's in its box fit (the line's shift is pulled by a steep background: 0.1 FWHM on the Compton
    # peak's low side at 10 keV, so it is not used beside the elastic)
    el = _elastic_shift(e, y, beam_kev, angle_deg, fwhm)
    line_ok = (pt > SIGNIFICANT * st and tf['shift_sigma'] < CALIBRATION_OFF * fwhm_kev / SIGNIFICANT
               and abs(tf['shift']) < 0.49 * fwhm_kev)
    ref = None
    if el is not None:
        ref = ('the elastic peak', beam_kev, el[0], el[1], el[2])
    elif line_ok:
        ref = ('the line', line_kev, tf['shift'], tf['shift_sigma'], fwhm_kev)
    m['shifts'] = [(n, c, s, sd) for n, c, s, sd, _ in ([ref] if ref else [])]
    if line_ok:
        m['line_shift'] = (tf['shift'], tf['shift_sigma'])
    if ref is None:
        why['calibration'] = 'no peak measured well enough (no elastic peak, and the line too weak)'
    else:
        n, _, s, sd, f = ref
        words = '%s %+.4f keV from its stated energy (%.3f FWHM, sigma %.2g)' % (n, s, s / f, sd)
        if abs(s) > CALIBRATION_OFF * f and abs(s) > SIGNIFICANT * sd:
            out.calibration = 'offset_error'
            why['calibration'] = ('off by more than %.3g FWHM: %s. One peak cannot tell an offset from a gain error; '
                                  'an offset is said' % (CALIBRATION_OFF, words))
        else:
            out.calibration, why['calibration'] = 'exact', words

    # series
    if nspec == 1:
        out.series, why['series'] = 'single', 'one spectrum'
    else:
        keep = (e > 1.0) & (e < beam_kev + 3 * fwhm(beam_kev))
        for _, ls in fams:
            for _, c, r in ls:
                if r >= STATED_LINE_MIN:
                    keep &= np.abs(e - c) > box * fwhm(c)
        z = _series_z(Y, keep)
        if z is None:
            why['series'] = 'too few counts away from the lines to test'
        else:
            m.update(series_z=float(z[0]), series_chi2=float(z[1]), series_dof=int(z[2]))
            out.series = 'changing' if z[0] > SERIES_Z else 'stable'
            why['series'] = ('the scatter\'s shape, fixed from the sum, misfits the spectra by %.1f sigma '
                             '(chi2 %.0f on %d)' % (z[0], z[1], z[2]))
    return out
