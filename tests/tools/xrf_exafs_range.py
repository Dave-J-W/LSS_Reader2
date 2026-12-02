"""EXAFS and the moving excitation line (fitbench design studies, #276, task 2): per target, beam range and
method, the k range over which χ(k) is usable, and the incident energy where the excitation scatter's Compton peak
crosses the family's Kβ (and Kα).

    python tests/tools/xrf_exafs_range.py --out OUT [--methods p1p3,...] [--replicates 20] [--jobs J]
        [--conditions cu_e600_n1000,...] [--targets cu,zn] [--n0 1000,10000] [--ranges 600,1000] [--chunk 2]
    python tests/tools/xrf_exafs_range.py --render OUT [--to docs/studies/fitbench/design]

The first form runs the study (the fitting environment: ``xrf_shootout``'s); the second reads a run folder and
writes the page ``exafs_range.md``, the small table ``exafs_range.csv`` and the figures (any environment with numpy
and matplotlib). Run from the repository root. Synthetic only, so public.

**What is simulated: ``tests/tools/xrf_exafs.py``'s bench, imported, not changed**, with more targets and a longer
scan. Its truth (``xe.TRUTH``: an arctangent step, a two-shell χ(k), no fluorescence below the edge), its scan of
one MCA spectrum per point with the excitation scatter at each point's own beam energy (``xe.scan``: Biggs' water
Compton profiles, readout A's measured detector and scatter at 91.2°, 1e4 elastic photons and 1 count per channel
per point), its per-point calibration (``xe.calibrate``: one k for the engines that read only the line, k(E) on
the noise-free twin at every point's beam for PyMca, PyXRF and Larch, ``xe.PER_POINT``), its plan of fits
(``xe.conds_for``: the ``PER_POINT`` engines fit each point alone, told its beam; the others fit the scan as one
series) and its normalisation (``xe.normalise``: pre-edge line over −150 to −30 eV, post-edge line over +150 to
+600 eV, a cubic-in-k background with no Fourier content below R = 1 Å, χ from +30 eV) are all xrf_exafs's.

- Targets (``TARGETS``): Fe, Ni, Cu, Zn, Ga and Br K, the edges of ``xrf_tables.json``.
- Two beam ranges (``RANGES``): to 600 eV above the edge (xrf_exafs's 80 points, k to 12.55 /Å) and to 1000 eV
  (the same 80 points and 22 more at the same k step, 0.1651 /Å, to +997.7 eV, k 16.18 /Å: 102 points). The
  shorter scan is the first 80 points of the longer, so the two differ only in what is fitted and normalised.
- N0, the family's photons per point just above the edge (``N0S``): 1e3, 1e4 and 1e5.
- The family's line ratios are the tables' at the scan's top beam (as xrf_exafs takes them), except Fe, whose
  top beams (7.712 and 8.112 keV) are below the tables' first beam for Fe (8.5 keV): Fe's line ratios, and the
  beam of its one condition, are the tables' at 8.5 keV (``RangeCond.line_beam``). The ratios change by under
  1 % over the tables' beams; they do not change along a scan.
- The template fit and Sherpa on the measured blank are not run, as in xrf_exafs (no blank for each point of a
  scan); asked for, they are written with xrf_exafs's refusal and no numbers.

**What each method is told:** xrf_exafs's ``PointCond``: the target, its photons above the edge, the detector,
and the beam (each point's own for the ``PER_POINT`` engines, the scan's top otherwise). Every fit goes through
``xrf_tune.run_method``. From xrf_exafs's notes, which hold here: Larch's estimates jump from point to point above
the edge where the Compton peak crosses the family's Kβ, which no calibration undoes, and its χ is poor; PyXRF
gives no number at some points below the edge (where the line is near 0); the narrow ranges give none below the
tables' first beam. A point with no number is left out of that scan's χ; a bin of k with too few left is refused.

**The score, per bin of k** (``K_BINS``: 1 /Å wide from 3 /Å; a bin needs ``MIN_POINTS`` scan points, each with a
value in at least half the scans and in 3): with C the scans' k²χ(k) (/Å², each scan normalised alone) and T the
truth's k²χ(k) at the same points (``xe.chi_true``),

- ``truth_rms``: RMS of T over the bin's points, the size of the signal there;
- ``noise``: RMS over the bin's points of C's SD over the scans (one scan's noise);
- ``bias``: RMS over the points of (C's mean over the scans − T), less the part of it the noise leaves in a mean
  of n scans, in quadrature: √max(0, bias_raw² − mean(SD²)/n) (``bias_raw`` is written too);
- ``floor_nf``: RMS of the method's noise-free scan (its expected counts as data) − T: the method's own floor;
- ``floor_bench``: RMS of the truth's photons, normalised the same way, − T: the bench's floor, every method's.

The normalisation passes a point's noise through as it is, but not at the start of χ: with Gaussian noise of
0.3 % of N0 per point on the truth's photons (60 scans, measured 2026-11-30, tests/test_xrf_exafs_range.py),
k²χ's noise is 0.3 % x k² within 20 % from k 4 /Å up, and 1.45 times that in k 3-4 /Å on the scan to +1000 eV
(1.15 times to +600 eV): the background's cubic is least pinned at its end, and more so over the longer k range.

**The usable-range rule** (``usable``): a bin is usable where noise < truth_rms and bias < truth_rms / 2. It is
refused (neither usable nor not) where it has too few points with values, or where the bench's own floor is not
below a tenth of truth_rms. The usable k range is the longest run of adjacent usable bins (ties: the lowest k),
from its first bin's lower edge to its last bin's upper edge or the scan's last point; ``stops`` says why the
next bin is not in it. The noise's SD is estimated from n scans: its relative standard error is about
1/√(2(n − 1)) per point, under 4 % over a bin's 6 points at n = 20, so a bin within about 10 % of the limit may
fall either side of it in another draw.

**The excitation scatter's crossing** (``crossings``, no fit): the Compton peak of a free electron at rest,
E' = E / (1 + E(1 − cos 2θ)/m c²) at 2θ = 91.2° (``mca.compton_energy``), against the family's Kα (the
intensity-weighted Kα1 + Kα2, ``mm.main_line``) and Kβ (every Kβ line, intensity-weighted) at the line beam:
the incident energy where E' equals each line (the inverse, E = E' / (1 − E'(1 − cos 2θ)/m c²)), its
E − E0 and k; the band of incident energy where E' is within the detector's FWHM at Kβ of Kβ; the closest the
peak comes to Kβ along the scan; and, from the expected spectra, the excitation scatter's counts in the Kα box
(``xcond().box_range()``, ± 2 FWHM) at the scan's first point, at the edge and at its last point. Biggs' profiles
spread the Compton peak over a few hundred eV, so the scatter reaches the line before the crossing.

**The seed stream:** scan ``rep`` of a condition is ``numpy.random.default_rng([SEED, ci, rep])``, SEED =
20261217, its points drawn in scan order, with ``ci`` the place of its target x N0 in the design (``conditions``'
second value), the same for both beam ranges: the scan to +600 eV is then the first 80 points of the scan to
+1000 eV, count for count, and the two ranges differ only in the 22 points added and in what is normalised
over them, not in the draw. No other bench uses this seed.

Outputs of a run: ``range_bins.csv`` (per condition x method x bin), ``ranges.csv`` (per condition x method),
``crossings.csv`` (per target x beam range), ``conditions.csv`` and ``log.txt``.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')

import argparse
import csv
import math
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, replace

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for _p in (os.path.join(_ROOT, 'tests'), _ROOT, _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import xrf_exafs as xe           # noqa: E402
import xrf_shootout as xs        # noqa: E402
import xrf_tune                  # noqa: E402
import xrf_template_source       # noqa: E402
from synthetic import mca        # noqa: E402
from synthetic import mca_more as mm   # noqa: E402

SEED = 20261217
TARGETS = (('fe', 'Fe K'), ('ni', 'Ni K'), ('cu', 'Cu K'), ('zn', 'Zn K'), ('ga', 'Ga K'), ('br', 'Br K'))
RANGES = (600, 1000)             # eV above the edge
N0S = (1000, 10000, 100000)
METHODS = ('p1p3', 'p1p2p3', 'xeray:series=1', 'bayes:win=2/series=1/width=detector', 'pymca:tails=0/bg=c2',
           'pyxrf:bgw=0.5/wt=data', 'larch:scatter=full/each=0', 'template:win=2/series=1')
K_STEP = (math.sqrt(600.0 / xe.K2E) - math.sqrt(xe.CHI_FROM / xe.K2E)) / 59    # xrf_exafs's k step, /Å
K_BINS = (3.0, 1.0)              # first bin's lower edge and the width, /Å
MIN_POINTS = 3
FLOOR_SHARE = 0.1                # the bench's floor must be below this share of the truth's RMS in a bin
NOISE_LIMIT = 1.0                # noise < this x truth_rms
BIAS_LIMIT = 0.5                 # bias < this x truth_rms
DEFAULT_TO = os.path.join('docs', 'studies', 'fitbench', 'design')


def scan_offsets(top_ev=600):
    """The scan's E − E0 (eV): xrf_exafs's 80 points, continued at its k step to ``top_ev``."""
    base = xe.scan_offsets()
    if top_ev <= 600:
        return base
    k0 = math.sqrt(xe.CHI_FROM / xe.K2E)
    n = int(math.floor((math.sqrt(top_ev / xe.K2E) - k0) / K_STEP + 1e-9)) + 1
    return np.r_[base, xe.K2E * (k0 + K_STEP * np.arange(60, n)) ** 2]


def first_beam(target):
    return min(float(b) for b in mm.TABLES['lines'][target]['beams'])


@dataclass(frozen=True)
class RangeCond(xe.ExafsCond):
    """xrf_exafs's condition with a scan to ``top_ev`` above the edge. Its ``beam``'s energy is set to the scan's
    top (``conditions``) only so that xrf_exafs's caches, keyed by the beam, keep the two ranges apart; every use
    replaces it with a point's own energy."""
    top_ev: float = 600.0

    @property
    def offsets(self):
        return scan_offsets(self.top_ev)

    @property
    def line_beam(self):
        """keV: the beam whose tabulated line ratios the scan's line keeps (its top, or the tables' first beam
        where the top is below it: Fe)."""
        return max(float(self.edge_kev + self.offsets[-1] / 1000.0), first_beam(self.target))

    @property
    def top(self):
        return replace(self.beam, energy=self.line_beam)

    def xcond_at(self, energy):
        return xe.PointCond(self.describe, 'exafs', target=self.target, lines={self.target: float(self.n0)},
                            elastic=self.elastic, beam=replace(self.beam, energy=float(energy)),
                            detector=self.detector, background=self.background, series=1,
                            line_beam=self.line_beam)

    def xcond(self, point=None):
        beam = self.top if point is None else replace(self.beam, energy=float(self.energies[point]))
        return xe.PointCond(self.describe, 'exafs', target=self.target, lines={self.target: float(self.n0)},
                            elastic=self.elastic, beam=beam, detector=self.detector, background=self.background,
                            series=len(self.offsets) if point is None else 1, line_beam=self.line_beam)


def conditions(targets=None, n0s=N0S, ranges=RANGES):
    """({name: condition} of the design asked for, {name: seed index} of the whole design): the index is the
    condition's target x N0, whatever is asked, so a slice draws what the full run draws, and the two beam
    ranges of a target and N0 draw the same counts at their common points."""
    out = {}
    for tag, target in TARGETS:
        for top in RANGES:
            for n0 in N0S:
                name = '%s_e%d_n%d' % (tag, top, n0)
                edge = float(mm.TABLES['lines'][target]['edge'])
                beam = replace(xs.MEASURED_BEAM, energy=edge + float(scan_offsets(top)[-1]) / 1000.0)
                out[name] = RangeCond('%s across its K edge to +%d eV, N0 = %d above the edge' % (target, top, n0),
                                      target, float(n0), beam=beam, top_ev=float(top))
    pairs = []
    for c in out.values():
        if (c.target, c.n0) not in pairs:
            pairs.append((c.target, c.n0))
    idx = {n: pairs.index((c.target, c.n0)) for n, c in out.items()}      # the seed's index: target x N0
    keep = {n: c for n, c in out.items()
            if (targets is None or n.split('_')[0] in targets) and c.n0 in n0s and c.top_ev in ranges}
    return keep, idx


# ---- the excitation scatter's crossing ----------------------------------------------------------------------

def _a(angle):
    return (1.0 - math.cos(math.radians(angle))) / mca.ME_C2_KEV


def beam_for_compton(e_out, angle):
    """The incident energy (keV) whose Compton peak at ``angle`` is at ``e_out`` keV."""
    return e_out / (1.0 - e_out * _a(angle))


def family_energies(target, beam_kev):
    """(Kα, Kβ) keV: the intensity-weighted Kα1 + Kα2 and every Kβ line at a beam of ``beam_kev``."""
    ls = mm.family_lines(target, beam_kev)
    kb = [(e, i) for n, e, i in ls if n.startswith('Kb')]
    return mm.main_line(target, beam_kev)[0], sum(e * i for e, i in kb) / sum(i for _, i in kb)


def crossing(cond):
    """The Compton peak against the family's lines along the scan (module docstring); no counts."""
    e0 = cond.edge_kev
    ang = cond.beam.angle
    ka, kb = family_energies(cond.target, cond.line_beam)
    w = cond.detector.fwhm(kb)
    e = cond.energies
    comp = np.array([mca.compton_energy(x, ang) for x in e])
    out = dict(target=cond.target, top_ev=cond.top_ev, edge_kev=e0, line_beam_kev=cond.line_beam, angle=ang,
               ka_kev=ka, kb_kev=kb, fwhm_kb_kev=w)
    for tag, line in (('kb', kb), ('ka', ka)):
        ex = beam_for_compton(line, ang)
        d = (ex - e0) * 1000.0
        out.update({'%s_cross_kev' % tag: ex, '%s_cross_d_ev' % tag: d,
                    '%s_cross_k' % tag: float(xe.k_of(d)) if d > 0 else math.nan,
                    '%s_cross_where' % tag: ('below the scan' if d < cond.offsets[0] else
                                             'below the edge' if d < 0 else
                                             'before χ starts (+%g eV)' % xe.CHI_FROM if d < xe.CHI_FROM else
                                             'above the scan' if d > cond.offsets[-1] else 'in the EXAFS')})
    lo, hi = beam_for_compton(kb - w, ang), beam_for_compton(kb + w, ang)
    out.update(kb_band_d_lo_ev=(lo - e0) * 1000.0, kb_band_d_hi_ev=(hi - e0) * 1000.0)
    i = int(np.argmin(np.abs(comp - kb)))
    out.update(kb_closest_kev=float(comp[i] - kb), kb_closest_d_ev=float(cond.offsets[i]),
               compton_minus_ka_start_kev=float(comp[0] - ka), compton_minus_ka_top_kev=float(comp[-1] - ka))
    return out


def box_scatter(cond):
    """The excitation scatter's expected counts in the Kα box at the scan's first point, at the edge and at its
    last point (builds the scan's scatter: about 0.5 s a point)."""
    lo, hi = cond.xcond().box_range()
    sc = xe._scatter(cond)
    pts = {'start': 0, 'edge': int(np.argmin(np.abs(cond.offsets))), 'top': len(sc) - 1}
    out = {}
    for tag, p in pts.items():
        s = sc[p]
        sel = (s.energy >= lo) & (s.energy <= hi)
        out['box_scatter_%s' % tag] = float(np.sum(s.expected[sel]))
    out['box_lo_kev'], out['box_hi_kev'] = lo, hi
    return out


# ---- running ---------------------------------------------------------------------------------------------------

def _prime_scatter(cond, conds_all):
    """Fill xrf_exafs's scatter cache for ``cond`` from its target's longest scan, whose first points are the
    same beam energies (the shorter scan is its prefix), so a worker builds each target's scatter once."""
    key = (cond.target, cond.elastic, cond.beam, cond.detector, cond.background)
    if key in xe._SCATTER:
        return
    longest = max((c for c in conds_all if c.target == cond.target), key=lambda c: c.top_ev)
    if longest.top_ev == cond.top_ev:
        return
    full = xe._scatter(longest)
    n = len(cond.offsets)
    assert np.allclose(longest.energies[:n], cond.energies)
    xe._SCATTER[key] = full[:n]


def run_scans(args):
    """xrf_exafs's ``run_scans`` with this study's seed: rows (name, rep, point, method, estimate, error, s)."""
    xs._quiet()
    name, cond, methods, reps, ci, siblings = args
    _prime_scatter(cond, siblings)
    spectra, _ = xe.scan(cond)
    plan = {m: xe.conds_for(cond, m) for m in methods}
    rows = []
    for rep in ([None] if reps is None else reps):
        if rep is None:
            counts, tag = [s.expected.copy() for s in spectra], -1
        else:
            rng = np.random.default_rng([SEED, ci, rep])
            counts, tag = [s.draw(rng) for s in spectra], rep
        with xrf_template_source.replicate(max(tag, 0)):
            for m in methods:
                t0 = time.time()
                r = [None] * len(spectra)
                for pts, xc in plan[m]:
                    try:
                        got = xrf_tune.run_method(m, xc, [spectra[p] for p in pts], [counts[p] for p in pts])
                    except Exception:
                        got = [None] * len(pts)
                    for p, v in zip(pts, got):
                        r[p] = v
                dt = (time.time() - t0) / len(spectra)
                for p, v in enumerate(r):
                    rows.append((name, tag, p, m, None if v is None else v[0], None if v is None else v[1], dt))
    return rows


def calibrate(name, cond, methods, siblings):
    _prime_scatter(cond, siblings)
    return xe.calibrate(name, cond, methods)


def crossing_row(cond, siblings):
    _prime_scatter(cond, siblings)
    return dict(crossing(cond), **box_scatter(cond))


# ---- the score ---------------------------------------------------------------------------------------------------

def bins_of(k):
    """[(lo, hi, indices)] of the 1 /Å bins from K_BINS[0] that hold at least MIN_POINTS of the scan's points."""
    lo0, w = K_BINS
    out = []
    b = lo0
    kmax = float(np.nanmax(k))
    while b < kmax:
        idx = np.flatnonzero((k >= b) & (k < b + w))
        if len(idx) >= MIN_POINTS:
            out.append((b, b + w, idx))
        b += w
    return out


def _rms(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.sqrt(np.mean(x ** 2))) if len(x) else math.nan


def bin_scores(k, C, nf, bench, truth):
    """Per bin (dicts): the score of module docstring. ``C`` scans x points of k²χ (NaN where none), ``nf`` the
    noise-free scan's k²χ (or None), ``bench`` the truth's own normalised k²χ, ``truth`` the truth's k²χ."""
    n = C.shape[0]
    out = []
    for lo, hi, idx in bins_of(k):
        row = dict(bin_lo=lo, bin_hi=hi, k_first=float(k[idx[0]]), k_last=float(k[idx[-1]]), points=len(idx),
                   scans=n)
        cnt = np.sum(np.isfinite(C[:, idx]), axis=0) if n else np.zeros(len(idx), int)
        good = idx[cnt >= max(3, math.ceil(0.5 * n))] if n else idx[:0]
        row['truth_rms'] = _rms(truth[idx])
        row['floor_bench'] = _rms(bench[idx] - truth[idx])
        if nf is not None:
            row['floor_nf'] = _rms(nf[idx] - truth[idx])
        if len(good) < MIN_POINTS:
            row.update(usable='refused', why='no χ: %d of %d points have a value in half the scans and in 3'
                       % (len(good), len(idx)))
            out.append(row)
            continue
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            mean = np.nanmean(C[:, good], axis=0)
            sd = np.nanstd(C[:, good], axis=0, ddof=1)
            m = np.sum(np.isfinite(C[:, good]), axis=0)
        t = truth[good]
        tr = _rms(t)
        raw = _rms(mean - t)
        bias = math.sqrt(max(0.0, raw ** 2 - float(np.mean(sd ** 2 / m))))
        row.update(truth_rms=tr, noise=_rms(sd), bias=bias, bias_raw=raw, points_used=len(good))
        if not row['floor_bench'] < FLOOR_SHARE * tr:
            row.update(usable='refused', why="the bench's own floor %.3g is not below %.0f %% of the truth's RMS"
                       % (row['floor_bench'], 100 * FLOOR_SHARE))
        else:
            why = []
            if not row['noise'] < NOISE_LIMIT * tr:
                why.append('noise')
            if not bias < BIAS_LIMIT * tr:
                why.append('bias')
            row.update(usable='no' if why else 'yes', why=' and '.join(why))
        out.append(row)
    return out


def usable_range(rows):
    """(lo, hi, stops) of the longest run of adjacent usable bins (ties: the lowest); (None, None, why) if none.
    ``hi`` is the last bin's upper edge, or the scan's last point where that bin is the scan's last."""
    best, cur = [], []
    for r in rows:
        if r.get('usable') == 'yes' and (not cur or abs(cur[-1]['bin_hi'] - r['bin_lo']) < 1e-9):
            cur = cur + [r]
        elif r.get('usable') == 'yes':
            cur = [r]
        else:
            cur = []
        if len(cur) > len(best):
            best = cur
    if not best:
        reasons = sorted({r.get('why', '') for r in rows if r.get('why')})
        return None, None, 'no usable bin (%s)' % ('; '.join(reasons) or 'no bins')
    last = best[-1] is rows[-1]
    lo, hi = best[0]['bin_lo'], (min(best[-1]['bin_hi'], best[-1]['k_last']) if last else best[-1]['bin_hi'])
    after = [r for r in rows if r['bin_lo'] >= best[-1]['bin_hi'] - 1e-9]
    stops = ('the end of the scan (k %.2f /Å)' % best[-1]['k_last'] if not after else
             'k %g-%g: %s' % (after[0]['bin_lo'], after[0]['bin_hi'], after[0].get('why') or after[0]['usable']))
    return lo, hi, stops


def method_chi(rows, kcal, cond):
    """(k, C scans x points of k²χ, the noise-free scan's k²χ or None, counts dict) of one condition x method,
    each scan divided by its calibration (xrf_exafs's k(E) or one k) and normalised alone."""
    d = cond.offsets
    k = xe.k_of(d)
    got = kcal or (math.nan, 0.0)
    kp = got[2] if len(got) > 2 and got[2] is not None else np.full(len(d), got[0])
    cal = bool(np.all(np.isfinite(kp) & (kp > 0)))
    vals = xe._values(rows, len(d))
    if cal:
        vals = {r: v / kp for r, v in vals.items()}
    nf = vals.pop(-1, None)
    reps = sorted(vals)
    res = [xe.normalise(d, vals[r]) for r in reps]
    ok = [x for x in res if x['ok']]
    C = np.array([x['chi'] * k ** 2 for x in ok]) if ok else np.empty((0, len(d)))
    nfc = None
    if nf is not None:
        z = xe.normalise(d, nf)
        if z['ok']:
            nfc = z['chi'] * k ** 2
    info = dict(scans=len(reps), failed_points=int(sum(np.sum(~np.isfinite(vals[r])) for r in reps)),
                failed_scans=len(res) - len(ok), calibrated=int(cal))
    return k, C, nfc, info


def score(rows, ks, conds, methods, skipped=()):
    """(bin rows, range rows)."""
    by = {}
    for r in rows:
        by.setdefault((r[0], r[3]), []).append(r)
    brows, rrows = [], []
    for name, c in conds.items():
        d = c.offsets
        k = xe.k_of(d)
        truth = xe.chi_true(k, c.truth) * k ** 2
        tn = xe.normalise(d, c.photons())
        bench = tn['chi'] * k ** 2
        base = dict(condition=name, target=c.target, top_ev=c.top_ev, n0=c.n0)
        for m in skipped:
            rrows.append(dict(base, method=m, status=xe.NOT_RUN, per_point=int(xe.per_point(m))))
        for m in methods:
            rr = by.get((name, m), [])
            if not rr:
                continue
            kk, C, nfc, info = method_chi(rr, ks.get(name, {}).get(m), c)
            bs = bin_scores(kk, C, nfc, bench, truth)
            for b in bs:
                brows.append(dict(base, method=m, per_point=int(xe.per_point(m)), **b))
            lo, hi, stops = usable_range(bs)
            rrows.append(dict(base, method=m, status='ok', per_point=int(xe.per_point(m)), **info,
                              k_lo='' if lo is None else lo, k_hi='' if hi is None else hi, stops=stops,
                              sec_per_spectrum=float(np.mean([x[6] for x in rr]))))
    return brows, rrows


BIN_COLUMNS = ('condition', 'target', 'top_ev', 'n0', 'method', 'per_point', 'bin_lo', 'bin_hi', 'k_first', 'k_last',
               'points', 'points_used', 'scans', 'truth_rms', 'noise', 'bias', 'bias_raw', 'floor_nf', 'floor_bench',
               'usable', 'why')
RANGE_COLUMNS = ('condition', 'target', 'top_ev', 'n0', 'method', 'status', 'per_point', 'calibrated', 'scans',
                 'failed_points', 'failed_scans', 'k_lo', 'k_hi', 'stops', 'sec_per_spectrum')


def write(path, rows, cols):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(cols), extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({c: _fmt(r.get(c, '')) for c in cols})


def _fmt(v):
    if isinstance(v, float):
        return '' if not math.isfinite(v) else '%.6g' % v
    return v


def run(a):
    os.makedirs(a.out, exist_ok=True)
    asked = a.methods.split(',')
    skipped = [m for m in asked if xe.needs_blank(m)]
    methods, notes = xrf_tune.available([m for m in asked if not xe.needs_blank(m)])
    conds, idx = conditions(a.targets.split(',') if a.targets else None,
                            tuple(float(x) for x in a.n0.split(',')) if a.n0 else N0S,
                            tuple(float(x) for x in a.ranges.split(',')) if a.ranges else RANGES)
    if a.conditions:
        allc = conditions()[0]
        want = a.conditions.split(',')
        bad = [w for w in want if w not in allc]
        if bad:
            raise SystemExit('unknown conditions: %s' % ', '.join(bad))
        conds = {n: allc[n] for n in want}
    sib = list(conds.values())
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_exafs_range %s: %d conditions, methods %s, %d scans each, %d jobs, seed %d'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), len(conds), ','.join(methods), a.replicates, a.jobs, SEED))
    for n in notes:
        say(n)
    for m in skipped:
        say('%s %s' % (m, xe.NOT_RUN))
    t0 = time.time()
    tasks = []
    for name, c in conds.items():
        tasks.append((name, c, methods, None, idx[name], sib))
        for s in range(0, a.replicates, max(1, a.chunk)):
            tasks.append((name, c, methods, list(range(s, min(s + max(1, a.chunk), a.replicates))), idx[name], sib))
    # one crossing row per target x range (N0 does not enter it)
    firsts = {}
    for name, c in conds.items():
        firsts.setdefault((c.target, c.top_ev), c)
    ks, rows, cross = {}, [], []
    if a.jobs <= 1:
        cross = [crossing_row(c, sib) for c in firsts.values()]
        for name, c in conds.items():
            ks[name] = calibrate(name, c, methods, sib)[1]
        for t in tasks:
            rows += run_scans(t)
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            cross = list(ex.map(crossing_row, firsts.values(), [sib] * len(firsts)))
            for name, k in ex.map(calibrate, conds.keys(), conds.values(), [methods] * len(conds),
                                  [sib] * len(conds)):
                ks[name] = k
            say('crossings and calibration in %.0f s' % (time.time() - t0))
            futs = [ex.submit(run_scans, t) for t in tasks]
            for i, f in enumerate(as_completed(futs), 1):
                rows += f.result()
                if i % max(1, len(futs) // 10) == 0:
                    say('%d/%d tasks, %.0f s' % (i, len(futs), time.time() - t0))
    rows.sort(key=lambda r: (r[0], r[1], r[3], r[2]))
    for name in conds:
        for m in methods:
            v = ks[name][m]
            say('calibration %s %s: k = %.6g (%.1f s)' % (name, m, v[0], v[1]))
    brows, rrows = score(rows, ks, conds, methods, skipped)
    write(os.path.join(a.out, 'range_bins.csv'), brows, BIN_COLUMNS)
    write(os.path.join(a.out, 'ranges.csv'), rrows, RANGE_COLUMNS)
    xs.write_csv(os.path.join(a.out, 'crossings.csv'), cross)
    xs.write_csv(os.path.join(a.out, 'conditions.csv'), [
        dict(condition=n, target=c.target, describe=c.describe, edge_kev=c.edge_kev, top_ev=c.top_ev, n0=c.n0,
             points=len(c.offsets), beam_lo_kev=float(c.energies[0]), beam_hi_kev=float(c.energies[-1]),
             line_beam_kev=c.line_beam, k_max=float(xe.k_of(c.offsets[-1])), elastic=c.elastic,
             background=c.background, angle=c.beam.angle, compton_ratio=c.beam.compton_ratio,
             replicates=a.replicates, seed_index=idx[n]) for n, c in conds.items()])
    say('done in %.0f s' % (time.time() - t0))
    log.close()


# ---- the page --------------------------------------------------------------------------------------------------

def _read(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return math.nan
    return v


SHORT = {'p1p3': 'p1p3', 'p1p2p3': 'p1p2p3', 'xeray:series=1': 'XeRay (series)',
         'bayes:win=2/series=1/width=detector': 'Bayes (width fixed)', 'pymca:tails=0/bg=c2': 'PyMca',
         'pyxrf:bgw=0.5/wt=data': 'PyXRF', 'larch:scatter=full/each=0': 'Larch'}


def _short(m):
    return SHORT.get(m, m)


def _range_text(r):
    if r['status'] != 'ok':
        return 'not run'
    lo, hi = _f(r['k_lo']), _f(r['k_hi'])
    return 'none' if not math.isfinite(lo) else '%g-%.3g' % (lo, hi)


def summary_rows(ranges, cross):
    """The small CSV: per target x range x N0 x method, the usable k range and the crossing."""
    cx = {(c['target'], _f(c['top_ev'])): c for c in cross}
    out = []
    for r in ranges:
        c = cx.get((r['target'], _f(r['top_ev'])), {})
        out.append(dict(target=r['target'], top_ev=r['top_ev'], n0=r['n0'], method=r['method'], status=r['status'],
                        k_lo=r.get('k_lo', ''), k_hi=r.get('k_hi', ''), stops=r.get('stops', ''),
                        failed_points=r.get('failed_points', ''), scans=r.get('scans', ''),
                        kb_cross_kev=c.get('kb_cross_kev', ''), kb_cross_d_ev=c.get('kb_cross_d_ev', ''),
                        kb_cross_k=c.get('kb_cross_k', ''), ka_cross_kev=c.get('ka_cross_kev', ''),
                        ka_cross_where=c.get('ka_cross_where', '')))
    return out


def _figure_noise(bins, cross, n0, top, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    tg = [t for _, t in TARGETS if any(b['target'] == t for b in bins)]
    meths = []
    for b in bins:
        if b['method'] not in meths:
            meths.append(b['method'])
    cols = plt.rcParams['axes.prop_cycle'].by_key()['color']
    ncol = min(3, len(tg)) or 1
    nrow = int(math.ceil(len(tg) / ncol)) or 1
    fig, axes = plt.subplots(nrow, ncol, figsize=(4.6 * ncol, 3.6 * nrow + 1.2), squeeze=False)
    cx = {(c['target'], _f(c['top_ev'])): c for c in cross}
    scans = ''
    for ax, t in zip(axes.flat, tg):
        sel = [b for b in bins if b['target'] == t and _f(b['n0']) == n0 and _f(b['top_ev']) == top]
        if not sel:
            ax.text(0.5, 0.5, 'not run at this N0 and range', ha='center', transform=ax.transAxes)
            continue
        scans = sel[0]['scans']
        ref = [b for b in sel if b['method'] == sel[0]['method']]
        kc = [(_f(b['bin_lo']) + min(_f(b['bin_hi']), _f(b['k_last']))) / 2 for b in ref]
        ax.plot(kc, [_f(b['truth_rms']) for b in ref], 'k-', lw=2, label="the truth's own RMS (noise limit)")
        ax.plot(kc, [_f(b['floor_bench']) for b in ref], 'k:', lw=1.2, label="the bench's floor (truth normalised)")
        refused = []
        for i, m in enumerate(meths):
            mb = [b for b in sel if b['method'] == m]
            x = [(_f(b['bin_lo']) + min(_f(b['bin_hi']), _f(b['k_last']))) / 2 for b in mb]
            ax.plot(x, [_f(b['noise']) for b in mb], '-', marker='osv^Dxp*'[i % 8], ms=4, mfc='none',
                    color=cols[i % len(cols)], label='%s: noise' % _short(m))
            ax.plot(x, [_f(b['floor_nf']) for b in mb], '--', lw=0.9, color=cols[i % len(cols)],
                    label='%s: noise-free floor' % _short(m))
            nr = [b for b in mb if b['usable'] == 'refused']
            if nr:
                refused.append('%s: %d bin%s refused' % (_short(m), len(nr), 's' if len(nr) > 1 else ''))
        c = cx.get((t, top))
        title = '%s, edge %.4g keV' % (t, _f(c['edge_kev']) if c else math.nan)
        if c and math.isfinite(_f(c.get('kb_cross_k'))):
            ax.axvline(_f(c['kb_cross_k']), color='0.5', lw=0.8)
            title += '\nCompton on Kβ at %.4g keV (k %.2f /Å)' % (_f(c['kb_cross_kev']), _f(c['kb_cross_k']))
        elif c:
            title += '\nCompton on Kβ at %.4g keV: %s' % (_f(c['kb_cross_kev']), c['kb_cross_where'])
        ax.set_title(title, fontsize=9)
        ax.set_yscale('log')
        ax.set_xlabel('k (/Å)')
        ax.set_ylabel('k²χ(k) RMS in a 1 /Å bin (/Å²)')
        ax.grid(alpha=0.3)
        if refused:
            ax.text(0.02, 0.02, 'REFUSED (no χ, or the bench floor too high):\n' + '\n'.join(refused), fontsize=6,
                    transform=ax.transAxes, va='bottom')
    for ax in list(axes.flat)[len(tg):]:
        ax.axis('off')
    h, lab = axes.flat[0].get_legend_handles_labels()
    fig.legend(h, lab, loc='lower center', ncol=4, fontsize=7, frameon=False)
    import textwrap
    head = textwrap.wrap('One scan\'s k²χ(k) noise (SD over %s scans) against k: N0 = %d photons per point above '
                         'the edge, beam to +%d eV, 1e4 elastic photons per point. A bin is usable where the noise is '
                         'under the black line (and the bias under half of it, not drawn).' % (scans, n0, top),
                         width=int(55 * ncol))
    fig.suptitle('\n'.join(head), fontsize=9, y=0.995)
    nleg = int(math.ceil(len(lab) / 4))
    fig.tight_layout(rect=(0, 0.035 * nleg + 0.02, 1, 1 - 0.03 * len(head) / nrow))
    fig.savefig(path, dpi=110)
    plt.close(fig)


def _figure_cross(cross, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    cs = {}
    for c in cross:
        if c['target'] not in cs or _f(c['top_ev']) > _f(cs[c['target']]['top_ev']):
            cs[c['target']] = c
    tg = [t for _, t in TARGETS if t in cs]
    ncol = min(3, len(tg)) or 1
    nrow = int(math.ceil(len(tg) / ncol)) or 1
    fig, axes = plt.subplots(nrow, ncol, figsize=(4.6 * ncol, 3.3 * nrow + 0.6), squeeze=False)
    for ax, t in zip(axes.flat, tg):
        c = cs[t]
        e0, ang = _f(c['edge_kev']), _f(c['angle'])
        d = scan_offsets(_f(c['top_ev']))
        e = e0 + d / 1000.0
        comp = [mca.compton_energy(x, ang) for x in e]
        kb, ka, w = _f(c['kb_kev']), _f(c['ka_kev']), _f(c['fwhm_kb_kev'])
        ax.plot(d, comp, 'C0-', label='Compton peak (free electron, %.1f°)' % ang)
        ax.plot(d, e, 'C1-', lw=0.8, label='elastic (the beam)')
        ax.axhspan(kb - w, kb + w, color='C3', alpha=0.15, label='Kβ ± detector FWHM')
        ax.axhline(kb, color='C3', lw=1)
        ax.axhline(ka, color='C2', lw=1, label='Kα (main line)')
        ax.axvline(0, color='k', lw=0.6)
        ax.set_title('%s: Compton on Kβ at E = %.4g keV (E − E0 = %+.0f eV)\nscatter in Kα box: %.0f counts at '
                     '−150 eV, %.0f at the edge, %.0f at the top'
                     % (t, _f(c['kb_cross_kev']), _f(c['kb_cross_d_ev']), _f(c['box_scatter_start']),
                        _f(c['box_scatter_edge']), _f(c['box_scatter_top'])), fontsize=8)
        ax.set_xlabel('E − E0, incident energy above the edge (eV)')
        ax.set_ylabel('photon energy (keV)')
        ax.grid(alpha=0.3)
    for ax in list(axes.flat)[len(tg):]:
        ax.axis('off')
    h, lab = axes.flat[0].get_legend_handles_labels()
    fig.legend(h, lab, loc='lower center', ncol=5, fontsize=7, frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=110)
    plt.close(fig)


OUT_OF_SCAN = ('below the scan', 'above the scan')     # a crossing's place outside the scan (``crossing``)


def compton_shift_range(cross):
    """The Compton shift, the beam less its Compton peak, at the crossings in ``crossings.csv`` rows: at each
    crossing the Compton peak sits on the line, so the shift is the beam there less the line. Returns {'kb': (lowest,
    highest) keV over the Kβ crossings inside their scans, 'ka': (lowest, highest) over the Kα crossings (below every
    scan)}, kept apart: a target's Kα crossing lies at a lower beam than its Kβ one, so its shift is smaller, and it
    is not a shift any scan sees. NaNs where no row has such a crossing."""
    out = {}
    for tag in ('kb', 'ka'):
        sh = []
        for c in cross:
            e, line = _f(c.get('%s_cross_kev' % tag)), _f(c.get('%s_kev' % tag))
            inside = c.get('%s_cross_where' % tag) not in OUT_OF_SCAN
            if math.isfinite(e) and math.isfinite(line) and (tag == 'ka' or inside):
                sh.append(e - line)
        out[tag] = (min(sh), max(sh)) if sh else (math.nan, math.nan)
    return out


def render(run_dir, to):
    """Write ``exafs_range.md``, ``exafs_range.csv`` and the figures into ``to`` from a run folder. No path of
    either is written into any file."""
    ranges = _read(os.path.join(run_dir, 'ranges.csv'))
    bins = _read(os.path.join(run_dir, 'range_bins.csv'))
    cross = _read(os.path.join(run_dir, 'crossings.csv'))
    conds = _read(os.path.join(run_dir, 'conditions.csv'))
    os.makedirs(to, exist_ok=True)
    for r in ranges:                     # the range from the bins as written, by the rule of this file
        if r['status'] != 'ok':
            continue
        bs = [dict(b, bin_lo=_f(b['bin_lo']), bin_hi=_f(b['bin_hi']), k_last=_f(b['k_last'])) for b in bins
              if b['condition'] == r['condition'] and b['method'] == r['method']]
        lo, hi, stops = usable_range(bs)
        r.update(k_lo='' if lo is None else _fmt(lo), k_hi='' if hi is None else _fmt(hi), stops=stops)
    summ = summary_rows(ranges, cross)
    write(os.path.join(to, 'exafs_range.csv'), summ, list(summ[0]) if summ else ['target'])
    n0s = sorted({_f(r['n0']) for r in ranges})
    tops = sorted({_f(r['top_ev']) for r in ranges})
    meths = []
    for r in sorted(ranges, key=lambda r: r['status'] != 'ok'):       # the refused methods last
        if r['method'] not in meths:
            meths.append(r['method'])
    figs = []
    _figure_cross(cross, os.path.join(to, 'exafs_range_crossing.png'))
    for n0 in n0s:
        top = max(tops)
        name = 'exafs_range_noise_n%d.png' % n0
        _figure_noise(bins, cross, n0, top, os.path.join(to, name))
        figs.append((n0, top, name))
    reps = conds[0]['replicates'] if conds else '?'
    L = []
    L.append('# EXAFS in fluorescence: the usable k range and the moving excitation line')
    L.append('')
    L.append('Generated by `python tests/tools/xrf_exafs_range.py --render OUT` from a run of '
             '`tests/tools/xrf_exafs_range.py --out OUT` (seed %d, %s scans per condition). Synthetic only. '
             'The tool\'s docstring holds the full chain; this page gives it in short.' % (SEED, reps))
    L.append('')
    L.append('## The answer')
    L.append('')
    shift = compton_shift_range(cross)

    def _rng(t):
        lo_, hi_ = shift[t]
        return '%.2f-%.2f keV' % (lo_, hi_) if math.isfinite(lo_) else 'none in the run'
    L.append('**Where the excitation scatter crosses the lines.** The Compton peak of the excitation scatter sits '
             'below the beam by E²(1 − cos 2θ)/mc² (the beam at each crossing less the line it crosses, from '
             '`crossings.csv`: %s at the Kβ crossings inside the scans; %s at the Kα crossings, all below the '
             'scans, at lower beams) and moves up with the beam, so along every ' % (_rng('kb'), _rng('ka'))
             + 'scan it passes the family\'s Kβ just above the edge. Kα is crossed far below the edge, never in a '
             'scan. Detector FWHM at Kβ and the scatter\'s counts in the Kα box (± 2 FWHM) are the expected '
             'values of the bench\'s spectra (1e4 elastic photons per point).')
    L.append('')
    L.append('| target | edge E0 (keV) | Kβ (keV) | Compton on Kβ at E (keV) | E − E0 (eV) | k (/Å) | within '
             'one FWHM of Kβ (E − E0, eV) | Compton on Kα at E (keV) | scatter in Kα box at −150 eV / edge / '
             'top (counts) |')
    L.append('|---|---|---|---|---|---|---|---|---|')
    order = [t for _, t in TARGETS]
    longest = {}
    for c in cross:
        if c['target'] not in longest or _f(c['top_ev']) > _f(longest[c['target']]['top_ev']):
            longest[c['target']] = c
    for t in order:
        c = longest.get(t)
        if not c:
            continue
        L.append('| %s | %.4f | %.4f (FWHM %.3f) | %.4f | %+.0f | %s | %+.0f to %+.0f | %.3f (%s) | %.0f / %.0f / '
                 '%.0f (to +%g eV) |' % (
                     t, _f(c['edge_kev']), _f(c['kb_kev']), _f(c['fwhm_kb_kev']), _f(c['kb_cross_kev']),
                     _f(c['kb_cross_d_ev']), '%.2f' % _f(c['kb_cross_k']) if math.isfinite(_f(c['kb_cross_k']))
                     else c['kb_cross_where'], _f(c['kb_band_d_lo_ev']), _f(c['kb_band_d_hi_ev']),
                     _f(c['ka_cross_kev']), c['ka_cross_where'], _f(c['box_scatter_start']),
                     _f(c['box_scatter_edge']), _f(c['box_scatter_top']), _f(c['top_ev'])))
    L.append('')
    L.append('![The Compton peak against Kα and Kβ along each scan](exafs_range_crossing.png)')
    L.append('')
    L.append('**The usable k range** (/Å), per target, beam range and method: the longest run of 1 /Å bins where '
             'one scan\'s k²χ noise is below the truth\'s own RMS in the bin and its bias below half of it. '
             '"none": no bin passes; "not run": refused (below). The edges are at 1 /Å resolution.')
    for n0 in n0s:
        L.append('')
        L.append('### N0 = %d photons of the family per point above the edge' % n0)
        L.append('')
        L.append('| target | beam to (eV above E0) | ' + ' | '.join(_short(m) for m in meths) + ' |')
        L.append('|---|---|' + '---|' * len(meths))
        for t in order:
            for top in tops:
                rr = {r['method']: r for r in ranges if r['target'] == t and _f(r['n0']) == n0
                      and _f(r['top_ev']) == top}
                if not rr:
                    continue
                L.append('| %s | +%g | ' % (t, top) + ' | '.join(_range_text(rr[m]) if m in rr else '' for m in meths)
                         + ' |')
    L.append('')
    L.append('Why each range stops, and every failed point, are in `exafs_range.csv` (`stops`, `failed_points`).')
    L.append('')
    L.append('## The figures: χ(k) noise against k')
    L.append('')
    L.append('One panel per target, the longer beam range. Each method\'s noise (one scan\'s SD of k²χ, RMS in the '
             'bin), its noise-free floor (its noise-free scan against the truth, dashed: what no count of scans '
             'removes), the truth\'s own RMS (the noise limit, black) and the bench\'s floor (the truth normalised '
             'by the same steps, dotted: the error of the normalisation itself). The grey vertical line is where '
             'the Compton peak crosses Kβ. Refused bins are not drawn and are listed in the panel.')
    for n0, top, name in figs:
        L.append('')
        L.append('![k²χ noise against k, N0 = %d, beam to +%g eV](%s)' % (n0, top, name))
    L.append('')
    L.append('## The chain')
    L.append('')
    L.append('- **Simulated:** `tests/tools/xrf_exafs.py`\'s bench, imported unchanged: a plainly synthetic μ(E) '
             '(arctangent step, two-shell χ(k), no fluorescence below the edge), one MCA spectrum per point with '
             'the excitation scatter (Biggs\' water Compton profiles, measured detector, 91.2°, 1e4 elastic photons) '
             'at the point\'s own beam. Targets Fe, Ni, Cu, Zn, Ga, Br K. The scan: 15 points from −150 to −10 eV, '
             '5 across the edge, then even in k (0.1651 /Å) from +30 eV to +600 eV (80 points, k 12.55 /Å) or to '
             '+997.7 eV (102 points, k 16.18 /Å); the shorter is the first 80 points of the longer, count for count '
             '(the same seed), so the two ranges differ in what is normalised, not in the draw. Fe\'s line '
             'ratios are the tables\' at 8.5 keV (its scans end below the tables\' first Fe beam).')
    L.append('- **What each method is told:** the target, N0, the detector and the beam (each point\'s for PyMca, '
             'PyXRF and Larch, which fit each point alone; the scan\'s top for the others, which fit the scan as '
             'one series). Every fit is `xrf_tune.run_method` with the bench\'s ids. Calibration: one k on the '
             'noise-free twin, or k(E) at every point\'s beam for the three per-point engines.')
    L.append('- **How each number is scored:** each scan normalised alone as xrf_exafs does (pre- and post-edge '
             'lines, the post-edge over +150 to +600 eV in both ranges, a cubic-in-k background with no content '
             'below R = 1 Å). In each 1 /Å bin from k = 3 /Å: noise = RMS of the SD over scans; bias = RMS of the '
             'mean over scans minus the truth, less the noise left in the mean (in quadrature); the noise-free floor '
             'and the bench\'s floor as above. Usable: noise < truth RMS and bias < truth RMS / 2. The normalisation '
             'passes a point\'s noise through as it is from k 4 /Å up (within 20 %, measured on Gaussian noise), but '
             'raises it in k 3-4 /Å, by 1.45 times on the scan to +1000 eV and 1.15 times to +600 eV: the '
             'background\'s end is least pinned.')
    L.append('- **Refusals:** a bin with fewer than %d points that have a value in half the scans (and in 3) is '
             'refused ("no χ"), as is a bin where the bench\'s own floor is not below %d %% of the truth\'s RMS. '
             'The template fit and Sherpa on the measured blank are not run: they need a no-line blank at each '
             'point\'s beam, which the bench does not make.' % (MIN_POINTS, round(100 * FLOOR_SHARE)))
    L.append('- **Uncertainty:** the noise is estimated from %s scans: about %.0f %% standard error per point, '
             'under %.0f %% over a bin, so a bin within about 10 %% of a limit can fall either side in another draw; '
             'a range edge is uncertain by about one bin (1 /Å).' % (
                 reps, 100 / math.sqrt(2 * max(1, _f(reps) - 1)) if math.isfinite(_f(reps)) else math.nan,
                 100 / math.sqrt(2 * max(1, _f(reps) - 1) * 6) if math.isfinite(_f(reps)) else math.nan))
    L.append('')
    with open(os.path.join(to, 'exafs_range.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--out', help='run the study into this folder')
    g.add_argument('--render', help='render the page from this run folder')
    ap.add_argument('--to', default=os.path.join(_ROOT, DEFAULT_TO), help='where --render writes (default: the '
                    "repository's docs/studies/fitbench/design)")
    ap.add_argument('--methods', default=','.join(METHODS), help='comma-separated ids of xrf_tune.run_method')
    ap.add_argument('--replicates', type=int, default=20, help='scans per condition')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2), help='worker processes')
    ap.add_argument('--conditions', default=None, help='comma-separated names (default: the whole design)')
    ap.add_argument('--targets', default=None, help='comma-separated tags (fe,ni,cu,zn,ga,br)')
    ap.add_argument('--n0', default=None, help='comma-separated N0 (default 1000,10000,100000)')
    ap.add_argument('--ranges', default=None, help='comma-separated eV above the edge (default 600,1000)')
    ap.add_argument('--chunk', type=int, default=2, help='scans per task')
    a = ap.parse_args(argv)
    if a.render:
        render(a.render, a.to)
    else:
        run(a)


if __name__ == '__main__':
    main()
