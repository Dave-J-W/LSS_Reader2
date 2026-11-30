"""When an XFNTR blank is needed (fitbench design studies, task 1; the owner's question of 2026-11-30, #276): for a
10 keV beam and a target sensitivity of the curve (0.5, 1 and 2 %), for which lines, and at what signal, does a fit
without a measured blank miss the target where a fit with one (a clean-water Qz sweep) meets it?

    python tests/tools/xrf_blank_need.py --out OUT [--energies all|8.63,Zn K,...] [--signals 100,300,...]
        [--methods all|a,b] [--replicates 40] [--jobs J] [--part NAME]
    python tests/tools/xrf_blank_need.py --render OUT [--page PAGE]

Run from the repository root. The fits run in the shootout's environment (PyMca there); Sherpa's W in its own
environment (``docs/notes/2026-11-30-sherpa-environment.md``), as a second part into the same OUT
(``--methods sherpa:stat=wstat/bkg=template --part sherpa``). A method whose packages do not import where the
tool runs is skipped and said so (``xrf_tune.available``). ``--render`` reads every part in OUT and writes the
page and its table (``blank_need.csv``, beside the page).

**The curves.** ``xrf_shootout.SeriesCond``'s XFNTR curve (23 points, Qz 0.006-0.05 1/Å; ions at the surface of
water, so the line follows |T(Qz)|², peaking at Qc), at a 10 keV beam, under the shootout's hard excitation
scatter (``xrf_shootout.HARD_BEAM``, ``HARD_DET``: 1e6 elastic photons at the top of the sweep plus a floor of
2e4, water's Compton with its O 1s wing, Si escapes, a 1 % tail and a 0.2 % shelf; the scatter follows the bulk's
yield along Qz). Only the line changes:

- **the line's energy**: every family of ``tests/synthetic/data/xrf_tables.json`` excited at 10 keV whose main
  line (Kα or Lα) lies between 2.9 and 9.6 keV, at its tabulated energies and ratios (Ca to Zn K; La, Gd, Er, Lu
  L); and, on a 0.25 keV grid from 3.0 to 9.5 keV, a **Gaussian line of stated energy** (one line, no Kβ, the
  detector's resolution; ``Line9.25 K`` and the like) at every grid energy farther than 0.125 keV from those
  lines. The Compton peak of the 10 keV beam is at 9.81 keV (90°);
- **the signal**: the line's photons at the curve's peak (Qc), ``--signals`` (100 to 100 000: the plan's 30 000
  left lines under the scatter's tail missing 1 % without a blank at every level in the trial, so the study goes
  one level further). The other points hold 0.09-1 x it; the scored points (``SCORED_SHARE``: at least 30 % of
  the peak's photons, 20 of the 23) hold 0.33-1 x it.

**The methods** (``xrf_tune.run_method``, the bench's ids), each told what the bench tells it (the line's family and
energy, the detector's resolution, the calibration):

- without a measured blank (``NO_BLANK``): the reader's ``p1p3`` and ``p1p2p3``, the Bayesian fit with the width
  fixed at the detector's (``bayes:win=2/series=1/width=detector``), PyMca's base (``pymca:tails=0/bg=s30``;
  only on real elements: PyMca fits elements from its own line tables, and a Gaussian line is none, so there
  it is not run);
- with one (``WITH_BLANK``): the template fit with a blank per Qz point (``template:win=2/series=1``) and Sherpa's
  W statistic on that blank (``sherpa:stat=wstat/bkg=template``). **The blank** is a clean-water Qz sweep: the
  same excitation scatter at every point, no line, an independent Poisson draw of one spectrum's exposure per
  point (``xrf_template_source``'s synthetic blank, one sweep per repeat).

**Seeds.** Each curve has its index ci = ``STREAM`` + 100 x (its line's energy in eV) + round(10 log10 signal), so
a slice draws what the full run draws. Its data are ``default_rng([20261126, ci, rep])`` (``xrf_shootout.
run_series``), its blank ``default_rng([20261126, 1 000 000 + ci, rep])`` (``xrf_template_source``): neither is
any draw of the shootout's (its series are ci 0-7). The template source finds a curve's index through its design
(``_find``), which knows only the shootout's curves, so this module wraps that lookup to know its own too
(``_find``, below); nothing else of the source changes.

**The score** of one curve x method (``score_curve``), from its repeats: per point the ratio estimate / truth,
its mean over the repeats and that mean's standard error se; one free scale (the mean ratios' weighted mean over
the scored points, as ``xrf_shootout.series_score``), so the calibration and any constant bias drop out; then the
bias of each scored point b = mean / scale - 1, and

- ``worst``: max |b| (``xrf_shootout.series_score``'s worst point, over the scored points);
- ``lower`` and ``upper``: max (|b| - q se) and max (|b| + q se) over the scored points, se / scale each, q
  (``bound_sds``) Student's t for repeats - 1 degrees of freedom, two-sided and Bonferroni over the scored points at
  a 5 % family-wise level (3.2 for 20 points and 40 repeats): the worst point's bias lies between them but in 5 %
  of curves;
- ``chi2_dof``: Σ (b / se)² over the scored points / (points - 1), ideal ν/(ν - 2) for ν = repeats - 1 (as
  ``fitbench.paired``'s chi-squared of the shape): whether the bias shows at this many repeats at all;
- ``point_sd``: the median over the scored points of one repeat's SD of the ratio after the scale: one curve's own
  counting noise per point (the target is on the bias; this is what counting longer must bring down).

Against a target t: **meets** where ``upper`` <= t; **misses** where ``lower`` > t; else **not decided** at this
many repeats. A curve with any scored point without a number in half its repeats or more **fails** (a miss, the
reason said).

**The answer** per cell (energy x signal) and target (``cell_verdict``): the group without a blank meets if any of
its methods meets (the best of them is enough), misses if every method misses or fails, else is not decided; the
group with a blank the same. Where the group without a blank misses, a **blank is needed** if the group with one
meets, or **needed, and more counts** if it does not meet yet but is surely better (``clearly_better``: its best
upper bound below the lowest lower bound without one); where it is no surely better, every fit misses for a reason
that is not the scatter (too few counts, the blank's own noise) and the cell is not counted as needing a blank.
Per target (``answer``), X and Y are the lowest and highest line energies with a cell needing a blank, the
elements are the tabulated lines among them, and Z is the highest signal tried at which a cell of theirs needs a
blank (per line in the page's tables).

Outputs of a run (``--part``, default ``main``): ``scores_PART.csv`` (one row per curve x method),
``points_PART.csv`` (every point of every curve x method: truth, mean ratio after the scale, se, SD),
``design_PART.csv`` (the curves: line, energy, signal, seed index, the line's photons and the scatter's counts in
the box at the peak and at the top of the sweep), ``log_PART.txt`` (with the seconds per spectrum of each
method). All synthetic.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import csv
import glob
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
import xrf_tune as xt                # noqa: E402  (patches xrf_shootout's run_method, run_series, available)
import xrf_template_source as ts     # noqa: E402

xs = xt.xs
mm = xs.mm

BEAM = xs.HARD_BEAM
DETECTOR = xs.HARD_DET
BEAM_KEV = BEAM.energy
SIGNALS = (100, 300, 1000, 3000, 10000, 30000, 100000)
TARGETS = (0.005, 0.01, 0.02)
GRID = (3.0, 9.5, 0.25)              # the Gaussian lines' grid (keV): first, last, step
REAL_RANGE = (2.9, 9.6)              # the real lines kept: main line in this range (keV)
SCORED_SHARE = 0.3                   # scored points: at least this share of the peak's photons
WEAKEST_SCORED = 0.329               # the weakest scored point's share of the peak (the curve's last)
NO_BLANK = ('p1p3', 'p1p2p3', 'bayes:win=2/series=1/width=detector', 'pymca:tails=0/bg=s30')
WITH_BLANK = ('template:win=2/series=1', 'sherpa:stat=wstat/bkg=template')
METHODS = NO_BLANK + WITH_BLANK
STREAM = 7000000
SERIES_SEED = ts.SERIES_SEED
GAUSS = 'Line'                       # a Gaussian line's family key: 'Line9.25 K'
FAILED_SHARE = 0.5                   # a scored point without a number in this share of repeats or more: fails
FAMILY = 0.05                        # the bounds: together, the worst point outside them in 5 % of curves
PAGE = os.path.join('docs', 'studies', 'fitbench', 'design', 'blank_need.md')
TABLE = 'blank_need.csv'


# ---- the lines ---------------------------------------------------------------------------------------------------

def gauss_key(energy):
    return '%s%.2f K' % (GAUSS, float(energy))


def is_gauss(key):
    return key.startswith(GAUSS)


def register_gauss(energy, beam_kev=BEAM_KEV):
    """A Gaussian line of stated energy as a family of ``synthetic.mca_more``'s tables (one line 'Ka1', relative
    intensity 1, its edge 0), so the synthetic spectra and every method see it as a line of that energy. In this
    process only (each worker registers the lines of its curves). Returns its key."""
    key = gauss_key(energy)
    if key not in mm.TABLES['lines']:
        e = round(float(energy), 2)
        mm.TABLES['lines'][key] = {'Z': 0, 'family': 'K', 'edge': 0.0, 'energies': {'Ka1': e},
                                   'beams': {'%g' % beam_kev: [['Ka1', e, 1.0]]}}
    return key


def real_lines(beam_kev=BEAM_KEV, lo=REAL_RANGE[0], hi=REAL_RANGE[1]):
    """[(main line keV, family)] of every tabulated family excited at the beam with its main line in [lo, hi]."""
    out = []
    for key in mm.TABLES['lines']:
        if is_gauss(key) or not mm.family_lines(key, beam_kev):
            continue
        e = mm.main_line(key, beam_kev)[0]
        if lo <= e <= hi:
            out.append((round(e, 3), key))
    return sorted(out)


def lines(energies='all', beam_kev=BEAM_KEV):
    """[(keV, family, 'element' | 'gaussian')] sorted by energy. 'all': the real lines and the grid's Gaussian
    lines farther than half a step from every real line; else a comma-separated list of families ('Zn K') and
    energies (a Gaussian line each)."""
    real = real_lines(beam_kev)
    if energies == 'all':
        lo, hi, step = GRID
        out = [(e, k, 'element') for e, k in real]
        for g in np.round(np.arange(lo, hi + step / 2, step), 3):
            if all(abs(g - e) > step / 2 for e, _ in real):
                out.append((float(g), gauss_key(g), 'gaussian'))
        return sorted(out)
    out = []
    for tok in filter(None, (t.strip() for t in str(energies).split(','))):
        if tok in mm.TABLES['lines'] and not is_gauss(tok):
            out.append((round(mm.main_line(tok, beam_kev)[0], 3), tok, 'element'))
        else:
            e = round(float(tok), 2)
            out.append((e, gauss_key(e), 'gaussian'))
    return sorted(out)


# ---- the curves --------------------------------------------------------------------------------------------------

_SPECTRA = {}                        # this process's expected spectra per curve (repr of its SeriesCond)
_SCATTER = {}                        # this process's excitation scatter per point, per scatter (``scatter_key``)


def scatter_key(sc):
    """What the excitation scatter of a curve depends on: not its line."""
    c = sc.cond
    return repr((tuple(sc.qz), sc.elastic, sc.floor, sc.sample, c.beam, c.detector, c.background, c.slope, c.offset,
                 c.gain, c.compton))


def scatter_rows(sc):
    """The expected excitation scatter alone of each point (``mca.Spectrum``), as ``xrf_shootout.SeriesCond.
    spectra`` and ``xrf_template_source._series_scatter`` build it; once per process per scatter, since building
    23 spectra with water's Compton profiles takes tens of seconds and every line and signal shares them."""
    key = scatter_key(sc)
    if key not in _SCATTER:
        qz = np.asarray(sc.qz)
        bulk = xs.xfntr.yield_curve(qz, xs.xfntr.Sample(0.0, 1.0, sc.sample.escape))
        n_el = sc.elastic * bulk / bulk.max() + sc.floor
        c = sc.cond
        _SCATTER[key] = [mm.spectrum({}, e, c.beam, c.detector, c.background, c.slope, offset=c.offset, gain=c.gain,
                                     compton=c.compton) for e in n_el]
    return _SCATTER[key]


@dataclass
class Series(xs.SeriesCond):
    """``xrf_shootout.SeriesCond`` whose expected spectra are the shared scatter (``scatter_rows``) plus the line
    alone (built with no elastic and no continuum), once per process per curve: the same expected counts as
    ``SeriesCond.spectra`` up to rounding (``tests/test_xrf_blank_need.py`` checks it), at a fraction of the cost.
    The shootout's ``run_series`` asks for them on every call, and the template fit's wrapper calls it once per
    repeat."""

    def spectra(self):
        key = repr(self)
        if key not in _SPECTRA:
            qz = np.asarray(self.qz)
            y = xs.xfntr.yield_curve(qz, self.sample)
            n_line = self.photons * y / y.max()
            c = self.cond
            out = []
            for a, sc_ in zip(n_line, scatter_rows(self)):
                ls = {k: (a if k == c.target else v * a / self.photons) for k, v in c.lines.items()}
                ln = mm.spectrum(ls, 0.0, c.beam, c.detector, 0.0, 0.0, offset=c.offset, gain=c.gain,
                                 compton=c.compton)
                parts = dict(sc_.parts)
                for k, v in ln.parts.items():
                    parts[k] = parts.get(k, 0.0) + v
                photons = dict(sc_.photons)
                for k, v in ln.photons.items():
                    photons[k] = photons.get(k, 0.0) + v
                out.append(xs.mca.Spectrum(sc_.energy, sc_.energy_true, sc_.calib, parts, photons, sc_.beam,
                                           sc_.detector, dict(ls)))
            _SPECTRA[key] = (out, n_line)
        return _SPECTRA[key]


_SOURCE_SCATTER = ts._series_scatter


def _series_scatter(sc):
    """``xrf_template_source._series_scatter`` for this tool's curves (``Series``): the shared scatter rows, the
    same expected counts the source builds."""
    if not isinstance(sc, Series):
        return _SOURCE_SCATTER(sc)
    rows = scatter_rows(sc)
    return rows[0].energy, np.array([r.expected for r in rows])


ts._series_scatter = _series_scatter


@dataclass
class Curve:
    name: str
    energy: float
    family: str
    kind: str
    signal: float
    ci: int
    sc: object                       # xrf_shootout.SeriesCond


def seed_index(energy, signal):
    return STREAM + 100 * int(round(1000 * float(energy))) + int(round(10 * math.log10(float(signal))))


def curve(energy, family, kind, signal):
    if kind == 'gaussian':
        register_gauss(energy)
    describe = '%s (%.3f keV, %s) at %g photons at the peak, 10 keV, the hard scatter' % (
        family, energy, 'a Gaussian line of stated energy' if kind == 'gaussian' else 'tabulated lines', signal)
    cond = xs.XCond(describe, 'blank_need', target=family, lines={family: float(signal)}, beam=BEAM,
                    detector=DETECTOR, series=1)
    sc = Series(describe, cond, photons=float(signal))
    return Curve('%s|%g' % (family, signal), float(energy), family, kind, float(signal), seed_index(energy, signal), sc)


def design(energies='all', signals=SIGNALS):
    """Every curve, energy by energy, signals within."""
    return [curve(e, k, kind, s) for e, k, kind in lines(energies) for s in signals]


# the template source finds a curve's seed index through its design; this one's curves are added to that lookup
_MINE = []                           # [(XCond, ci, SeriesCond)]
_SOURCE_FIND = ts._find


def register(c):
    """``c`` known to the template source's lookup (in this process)."""
    if not any(x[0] == c.sc.cond for x in _MINE):
        _MINE.append((c.sc.cond, c.ci, c.sc))


def _find(cond):
    for x, ci, sc in _MINE:
        if x == cond:
            return 'series', ci, sc
    return _SOURCE_FIND(cond)


ts._find = _find


def box_counts(c):
    """The line's photons and the excitation scatter's expected counts in the line's box (main line ± 2 FWHM), at
    the curve's peak and at the top of the sweep."""
    spectra, n_line = c.sc.spectra()
    lo, hi = c.sc.cond.box_range()
    k_peak, k_top = int(np.argmax(n_line)), len(spectra) - 1
    out = {}
    for tag, k in (('peak', k_peak), ('top', k_top)):
        s = spectra[k]
        box = (s.energy >= lo) & (s.energy <= hi)
        line = mm.photopeak_family(s, c.family)
        out['line_box_%s' % tag] = float(np.sum(line[box]))
        out['scatter_box_%s' % tag] = float(np.sum(s.expected[box] - line[box]))
    return out


# ---- running -----------------------------------------------------------------------------------------------------

def uses_blank(method):
    return method.startswith('template:') or (method.startswith('sherpa:') and 'bkg=template' in method)


def runs_on(method, c):
    """None if ``method`` runs on curve ``c``, else why not."""
    if c.kind == 'gaussian' and method.startswith(('pymca', 'pyxrf', 'larch')):
        return 'not run: it fits elements from its own line tables, and a Gaussian line of stated energy is none'
    return None


def run_curve(task):
    """One curve's repeats ``reps`` for ``methods``: rows (name, rep, point, method, estimate, error, truth, qz) and
    the seconds per spectrum of each method."""
    c, methods, reps = task
    if c.kind == 'gaussian':
        register_gauss(c.energy)
    register(c)
    rows, secs = [], {}
    for m in methods:
        t0 = time.time()
        rows += xt.run_series((c.name, c.sc, [m], list(reps), c.ci))
        secs[m] = (time.time() - t0) / max(1, len(reps) * len(c.sc.qz))
    return c.name, rows, secs


# ---- the score ---------------------------------------------------------------------------------------------------

def bound_sds(points, nu, family=FAMILY):
    """How many standard errors the bounds stand from each point: Student's t with ``nu`` degrees of freedom (the
    se is the repeats' own), two-sided, Bonferroni over the ``points`` scored points, so an unbiased curve has its
    worst point outside the bounds in at most ``family`` of curves (3.2 for 20 points and 40 repeats)."""
    from scipy.stats import t
    return float(t.ppf(1 - family / 2 / max(points, 1), max(nu, 1)))


def score_curve(rows, npts):
    """One curve x method's rows: dict of the score (see the module's docstring) and the per-point list."""
    reps = sorted(set(r[1] for r in rows))
    R = np.full((len(reps), npts), np.nan)
    T = np.zeros(npts)
    Q = np.zeros(npts)
    for rep, k, est, tru, qz in ((r[1], r[2], r[4], r[6], r[7]) for r in rows):
        T[k], Q[k] = tru, qz
        if est is not None and np.isfinite(est) and tru > 0:
            R[reps.index(rep), k] = est / tru
    scored = T >= SCORED_SHARE * T.max() if T.max() > 0 else np.zeros(npts, bool)
    have = np.sum(np.isfinite(R), axis=0)
    out = dict(reps=len(reps), points=int(scored.sum()), failed=int(np.sum(~np.isfinite(R))), worst=None,
               worst_qz=None, lower=None, upper=None, chi2_dof=None, chi2_ideal=None, point_sd=None, scale=None,
               why='')
    pts = [dict(qz=float(Q[k]), truth=float(T[k]), scored=bool(scored[k]), n=int(have[k]), ratio=None, se=None,
                sd=None) for k in range(npts)]
    if len(reps) < 3:
        out['why'] = 'fewer than 3 repeats'
        return out, pts
    bad = scored & (have < (1 - FAILED_SHARE) * len(reps) + 1e-9)
    if bad.any() or not np.any(scored & (have >= 2)):
        out['why'] = 'fails: %d scored point(s) without a number in half the repeats or more' % int(bad.sum())
        return out, pts
    with np.errstate(invalid='ignore', divide='ignore'):
        mean = np.nanmean(R, axis=0)
        sd = np.nanstd(R, axis=0, ddof=1)
        se = sd / np.sqrt(have)
    w = np.where(scored & np.isfinite(mean) & (se > 0), 1 / np.maximum(se, 1e-12) ** 2, 0.0)
    if np.sum(w) <= 0:
        out['why'] = 'no scored point with a spread'
        return out, pts
    scale = float(np.sum(w * np.nan_to_num(mean)) / np.sum(w))
    b = mean / scale - 1
    e = se / scale
    use = scored & np.isfinite(b) & np.isfinite(e)
    j = int(np.argmax(np.where(use, np.abs(b), -1)))
    nu = len(reps) - 1
    q = bound_sds(int(use.sum()), nu)
    out.update(scale=scale, worst=float(abs(b[j])), worst_qz=float(Q[j]),
               lower=float(np.max(np.abs(b[use]) - q * e[use])), upper=float(np.max(np.abs(b[use]) + q * e[use])),
               sds=q,
               chi2_dof=float(np.sum((b[use] / e[use]) ** 2) / max(int(use.sum()) - 1, 1)),
               chi2_ideal=nu / (nu - 2) if nu > 2 else None, point_sd=float(np.median(sd[use] / scale)))
    for k in range(npts):
        if np.isfinite(b[k]):
            pts[k].update(ratio=float(mean[k] / scale), se=float(e[k]), sd=float(sd[k] / scale))
    return out, pts


def verdict(row, target):
    """'meets', 'misses', 'fails', 'not decided' or 'not run' of one score row against ``target``."""
    if row.get('not_run'):
        return 'not run'
    if row.get('upper') in (None, ''):
        return 'fails'
    if float(row['upper']) <= target:
        return 'meets'
    if float(row['lower']) > target:
        return 'misses'
    return 'not decided'


def group_verdict(rows, target):
    """A group of methods on one curve: meets if any meets; misses if every one that ran missed or failed; else
    not decided. With none run: 'not run'. Returns (verdict, the best method's id: the lowest upper bound)."""
    ran = [r for r in rows if not r.get('not_run')]
    if not ran:
        return 'not run', None
    vs = [verdict(r, target) for r in ran]
    scored = [r for r in ran if r.get('upper') not in (None, '')]
    best = min(scored, key=lambda r: float(r['upper']))['method'] if scored else ran[0]['method']
    if 'meets' in vs:
        return 'meets', min((r for r, v in zip(ran, vs) if v == 'meets'), key=lambda r: float(r['upper']))['method']
    if all(v in ('misses', 'fails') for v in vs):
        return 'misses', best
    return 'not decided', best


NEEDED = 'blank needed'
NEEDED_MORE = 'blank needed, and more counts'
NO_HELP = 'both miss: the blank does no better'


def clearly_better(no_blank_rows, with_blank_rows):
    """True where the best fit with a blank is surely better than every fit without one: its upper bound below the
    lowest lower bound of the fits without (both scored); False otherwise."""
    lo = [float(r['lower']) for r in no_blank_rows if not r.get('not_run') and r.get('lower') not in (None, '')]
    hi = [float(r['upper']) for r in with_blank_rows if not r.get('not_run') and r.get('upper') not in (None, '')]
    failed = [r for r in no_blank_rows if not r.get('not_run') and r.get('lower') in (None, '')]
    if not hi:
        return False
    return min(hi) < min(lo) if lo else bool(failed)


def cell_verdict(no_blank, with_blank, better=False):
    """One cell and target: 'no blank needed' (a fit without a blank meets); NEEDED (every fit without one misses,
    one with a blank meets); NEEDED_MORE (every fit without one misses, the blank fit is surely better but does not
    meet the target yet: it needs a blank and more counts); NO_HELP (every fit without one misses and the blank fit
    is no surely better: the miss is not the scatter's, the blank is not what is needed); 'misses without a blank
    (no blank fit run)'; else 'not decided'."""
    if no_blank == 'meets':
        return 'no blank needed'
    if no_blank == 'misses':
        if with_blank == 'meets':
            return NEEDED
        if with_blank == 'not run':
            return 'misses without a blank (no blank fit run)'
        return NEEDED_MORE if better else NO_HELP
    return 'not decided'


# ---- the run -----------------------------------------------------------------------------------------------------

def write_csv(path, rows, keys=None):
    if keys is None:
        keys = []
        for r in rows:
            keys += [k for k in r if k not in keys]
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: ('%.6g' % v if isinstance(v, float) else ('' if v is None else v)) for k, v in r.items()})


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def run(a):
    os.makedirs(a.out, exist_ok=True)
    asked = list(METHODS) if a.methods == 'all' else [m for m in a.methods.split(',') if m]
    methods, notes = xt.available(asked)
    curves = design(a.energies, [float(s) for s in a.signals.split(',')])
    log = open(os.path.join(a.out, 'log_%s.txt' % a.part), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_blank_need %s: %d curves (%d energies x %d signals), methods %s, %d repeats, %d jobs, part %s'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), len(curves), len({c.energy for c in curves}),
           len({c.signal for c in curves}), ','.join(methods), a.replicates, a.jobs, a.part))
    for n in notes:
        say(n)
    write_csv(os.path.join(a.out, 'design_%s.csv' % a.part),
              [dict(curve=c.name, family=c.family, kind=c.kind, energy_kev=c.energy, signal=c.signal, ci=c.ci,
                    **box_counts(c)) for c in curves])
    t0 = time.time()
    tasks = []
    for c in curves:
        ms = [m for m in methods if runs_on(m, c) is None]
        for start in range(0, a.replicates, a.chunk):
            if ms:
                tasks.append((c, ms, range(start, min(start + a.chunk, a.replicates))))
    rows, secs = {}, {}
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(run_curve, t) for t in tasks]
        for n, f in enumerate(as_completed(futs), 1):
            name, r, s = f.result()
            rows.setdefault(name, []).extend(r)
            for m, v in s.items():
                secs.setdefault(m, []).append(v)
            if n % max(1, len(futs) // 20) == 0:
                say('%d/%d tasks, %.0f s' % (n, len(futs), time.time() - t0))
    scores, points = [], []
    for c in curves:
        for m in methods:
            base = dict(curve=c.name, family=c.family, kind=c.kind, energy_kev=c.energy, signal=c.signal, method=m,
                        blank='with' if uses_blank(m) else 'without')
            why = runs_on(m, c)
            if why:
                scores.append(dict(base, not_run=1, why=why))
                continue
            r = [x for x in rows.get(c.name, []) if x[3] == m]
            s, pts = score_curve(r, len(c.sc.qz))
            scores.append(dict(base, not_run='', **s))
            points += [dict(curve=c.name, method=m, point=k, **p) for k, p in enumerate(pts)]
    write_csv(os.path.join(a.out, 'scores_%s.csv' % a.part), scores)
    write_csv(os.path.join(a.out, 'points_%s.csv' % a.part), points)
    for m in methods:
        if secs.get(m):
            say('%s: %.3f s per spectrum (median over tasks)' % (m, float(np.median(secs[m]))))
    say('done in %.0f s' % (time.time() - t0))
    log.close()


# ---- the page ----------------------------------------------------------------------------------------------------

def load(folder):
    """Every part's scores, points and design in ``folder``, merged (a curve x method in two parts: the later part
    by name wins)."""
    scores, points, design_rows = {}, {}, {}
    for path in sorted(glob.glob(os.path.join(folder, 'scores_*.csv'))):
        for r in read_csv(path):
            scores[(r['curve'], r['method'])] = r
    for path in sorted(glob.glob(os.path.join(folder, 'points_*.csv'))):
        for r in read_csv(path):
            points.setdefault((r['curve'], r['method']), []).append(r)
    for path in sorted(glob.glob(os.path.join(folder, 'design_*.csv'))):
        for r in read_csv(path):
            design_rows[r['curve']] = r
    return scores, points, design_rows


def cells(scores, design_rows, targets=TARGETS):
    """One row per curve: the raw counts, each method's worst point and bounds, each group's and the cell's verdict
    per target."""
    by = {}
    for (name, m), r in scores.items():
        by.setdefault(name, []).append(r)
    out = []
    for name, rs in by.items():
        d = design_rows.get(name, {})
        r0 = rs[0]
        row = dict(curve=name, family=r0['family'], kind=r0['kind'], energy_kev=float(r0['energy_kev']),
                   signal=float(r0['signal']))
        for k in ('line_box_peak', 'scatter_box_peak', 'line_box_top', 'scatter_box_top'):
            row[k] = float(d[k]) if d.get(k) not in (None, '') else None
        reps = [int(r['reps']) for r in rs if r.get('reps') not in (None, '')]
        row['repeats'] = min(reps) if reps else None
        for r in sorted(rs, key=lambda r: r['method']):
            m = r['method']
            if r.get('not_run'):
                row['%s worst' % m] = 'not run'
                continue
            row['%s worst' % m] = float(r['worst']) if r.get('worst') not in (None, '') else r.get('why') or 'fails'
            row['%s upper' % m] = float(r['upper']) if r.get('upper') not in (None, '') else None
            row['%s lower' % m] = float(r['lower']) if r.get('lower') not in (None, '') else None
        no = [r for r in rs if r['blank'] == 'without']
        wi = [r for r in rs if r['blank'] == 'with']
        for t in targets:
            vn, bn = group_verdict(no, t)
            vw, bw = group_verdict(wi, t)
            tag = '%g%%' % (100 * t)
            row['without %s' % tag] = vn
            row['best without %s' % tag] = bn
            row['with %s' % tag] = vw
            row['best with %s' % tag] = bw
            row['cell %s' % tag] = cell_verdict(vn, vw, clearly_better(no, wi))
        out.append(row)
    return sorted(out, key=lambda r: (r['energy_kev'], r['signal']))


def answer(rows, target):
    """The plain answer for one target: dict(low, high, elements, gaussians, per_energy, gaps, z, sentence). A line
    needs a blank at a signal where the cell is NEEDED or NEEDED_MORE (every fit without a blank misses, and the
    blank fit meets or is surely better); X and Y are the lowest and highest such energies, Z the highest such
    signal at any of them."""
    tag = '%g%%' % (100 * target)
    by_e = {}
    for r in rows:
        by_e.setdefault((r['energy_kev'], r['family'], r['kind']), []).append(r)
    per = []
    for (e, fam, kind), rs in sorted(by_e.items()):
        rs = sorted(rs, key=lambda r: r['signal'])
        cell = {r['signal']: r['cell %s' % tag] for r in rs}
        need = [s_ for s_, v in cell.items() if v in (NEEDED, NEEDED_MORE)]
        per.append(dict(energy_kev=e, family=fam, kind=kind, needed_up_to=max(need) if need else None,
                        blank_meets=[s_ for s_, v in cell.items() if v == NEEDED],
                        blank_more=[s_ for s_, v in cell.items() if v == NEEDED_MORE],
                        no_help=[s_ for s_, v in cell.items() if v == NO_HELP],
                        not_decided=[s_ for s_, v in cell.items() if v == 'not decided'],
                        meets=[s_ for s_, v in cell.items() if v == 'no blank needed']))
    hit = [p for p in per if p['needed_up_to'] is not None]
    if not hit:
        return dict(low=None, high=None, elements=[], gaussians=[], per_energy=per, gaps=[], z=None,
                    sentence='For a 10 keV beam and a %s target, no line tried needs a blank: at no energy and '
                             'signal do all the fits without one miss the target where a fit with one does surely '
                             'better.' % tag)
    low, high = hit[0]['energy_kev'], hit[-1]['energy_kev']
    elements = [p['family'] for p in hit if p['kind'] == 'element']
    gaussians = ['%.2f' % p['energy_kev'] for p in hit if p['kind'] == 'gaussian']
    gaps = [p for p in per if low <= p['energy_kev'] <= high and p['needed_up_to'] is None]
    z = max(p['needed_up_to'] for p in hit)
    top = max(r['signal'] for r in rows)
    if z >= top:
        upto = ('at every signal tried up to the highest, %s photons at the curve\'s peak (so the boundary lies '
                'higher)' % _n(z))
    else:
        upto = 'at signals up to %s photons at the curve\'s peak' % _n(z)
    sentence = ('For a 10 keV beam and a %s target, a Qz-sweep blank on clean water is needed for lines between '
                '%.2f and %.2f keV (%s%s) %s; the scored points of such a curve hold %s photons and more. There '
                'every fit without a blank misses the target, and the fit with one meets it or does surely better.'
                % (tag, low, high, ', '.join(elements) or 'no tabulated element',
                   ('; Gaussian lines at %s keV' % ', '.join(gaussians)) if gaussians else '', upto,
                   _n(z * WEAKEST_SCORED)))
    return dict(low=low, high=high, elements=elements, gaussians=gaussians, per_energy=per, gaps=gaps, z=z,
                sentence=sentence)


def _n(v):
    if v is None:
        return ''
    v = float(v)
    return '{:,.0f}'.format(v).replace(',', ' ') if v >= 100 else '%.3g' % v


def _pc(v):
    return '' if v in (None, '') or isinstance(v, str) else '%.2f %%' % (100 * float(v))


SYMBOL = {NEEDED: 'B', NEEDED_MORE: 'b', NO_HELP: 'X', 'no blank needed': '.', 'not decided': '?'}


def _symbol(v):
    if v in SYMBOL:
        return SYMBOL[v]
    if v.startswith('misses without a blank'):
        return 'x'
    return '?'


def render(folder, page=PAGE):
    scores, points, design_rows = load(folder)
    if not scores:
        raise SystemExit('no scores_*.csv in the run folder')
    rows = cells(scores, design_rows)
    out_dir = os.path.dirname(page) or '.'
    os.makedirs(out_dir, exist_ok=True)
    write_csv(os.path.join(out_dir, TABLE), rows)
    methods = sorted({m for _, m in scores})
    signals = sorted({r['signal'] for r in rows})
    energies = sorted({(r['energy_kev'], r['family'], r['kind']) for r in rows})
    reps = sorted({r['repeats'] for r in rows if r['repeats']})
    L = []
    L.append('# When an XFNTR blank is needed (10 keV beam)')
    L.append('')
    L.append('Generated by `tests/tools/xrf_blank_need.py --render` from a run of the same tool (fitbench design '
             'studies, task 1; #276). Synthetic curves; every number below is remade by the run.')
    L.append('')
    L.append('## The answer')
    L.append('')
    ans = {t: answer(rows, t) for t in TARGETS}
    for t in TARGETS:
        L.append('- ' + ans[t]['sentence'])
    L.append('')
    L.append('How each number is found: **X** and **Y** are the lowest and highest line energies at which, at '
             'some signal tried, every fit without a blank misses the target while the fit with a blank meets it or '
             'does surely better (its upper bound below their lower bounds); **Z** is the highest signal tried at '
             'which that still happens at any of those energies (per line in the tables below). "Misses" means the '
             'worst point\'s bias is above the target by more than its bound (q standard errors of each point: '
             'Student\'s t of the repeats, Bonferroni over the scored points, a 5 %% chance together for an '
             'unbiased curve; q = 3.2 for 20 points and 40 repeats); "meets", below it by more than that. Where '
             'every fit misses and the blank does no better, the miss is not the scatter\'s (too few counts, or '
             'the blank\'s own noise) and those cells are left out of X, Y and Z. The signals tried are %s photons '
             'at the curve\'s peak; a boundary lies between two of them, not at one. Repeats per curve: %s.'
             % (', '.join(_n(s) for s in signals), ', '.join(str(r) for r in reps) or 'none'))
    L.append('')
    for t in TARGETS:
        a = ans[t]
        tag = '%g%%' % (100 * t)
        L.append('### %s target: per line' % tag)
        L.append('')
        L.append('Signals in photons at the curve\'s peak. "Blank needed": every fit without a blank misses; the '
                 'blank fit meets, or does surely better but needs more counts too ("and more counts").')
        L.append('')
        L.append('| line | keV | kind | blank needed up to | blank needed at | blank needed, and more counts, at | '
                 'every fit misses, the blank no better, at | not decided at | no blank needed at |')
        L.append('|---|---|---|---|---|---|---|---|---|')

        def js(v):
            return ', '.join(_n(x) for x in v) or '-'
        for p in a['per_energy']:
            L.append('| %s | %.3f | %s | %s | %s | %s | %s | %s | %s |' % (
                p['family'], p['energy_kev'], 'tabulated' if p['kind'] == 'element' else 'Gaussian (stated energy)',
                _n(p['needed_up_to']) or 'never', js(p['blank_meets']), js(p['blank_more']), js(p['no_help']),
                js(p['not_decided']), js(p['meets'])))
        L.append('')
        if a['gaps']:
            L.append('Between X and Y, these lines need no blank at any signal tried: %s.'
                     % ', '.join('%s (%.2f keV)' % (p['family'], p['energy_kev']) for p in a['gaps']))
            L.append('')
    L.append('## The map')
    L.append('')
    L.append('One row per line, one column per signal (photons in the line at the curve\'s peak). **B**: a blank is '
             'needed (every fit without one misses, a fit with one meets); **b**: a blank is needed and more counts '
             'too (every fit without one misses, the fit with one is surely better but does not meet yet); **X**: '
             'every fit misses and the blank does no better; **x**: every fit without a blank misses, no fit with '
             'one was run; **.**: some fit without a blank meets; **?**: not decided at this many repeats. Each '
             'cell is "1 % / 0.5 % / 2 %".')
    L.append('')
    L.append('| line | keV | ' + ' | '.join(_n(s) for s in signals) + ' |')
    L.append('|---|---|' + '---|' * len(signals))
    for e, fam, kind in energies:
        cells_ = []
        for s in signals:
            r = next((x for x in rows if x['family'] == fam and x['signal'] == s), None)
            cells_.append('' if r is None else ' / '.join(_symbol(r['cell %g%%' % (100 * t)]) for t in (0.01, 0.005,
                                                                                                         0.02)))
        L.append('| %s%s | %.3f | %s |' % (fam, '' if kind == 'element' else ' (G)', e, ' | '.join(cells_)))
    L.append('')
    L.append('## The chain')
    L.append('')
    L.append('**What was simulated.** `xrf_shootout.SeriesCond`\'s XFNTR curve: 23 points, Qz 0.006-0.05 1/Å, ions '
             'at the surface of water (the line follows |T(Qz)|², 0.09-1 x its peak at Qc), at a 10 keV beam under '
             'the hard excitation scatter (1e6 elastic photons at the top of the sweep plus a floor of 2e4, '
             'water\'s Compton at 9.81 keV with its O 1s wing, Si escapes, a 1 % tail, a 0.2 % shelf). The line '
             'is a tabulated family (its own Kβ and ratios) or, between them, a Gaussian line of stated energy '
             '(one line, the detector\'s resolution), marked (G). Poisson counts, an independent draw per repeat.')
    L.append('')
    L.append('**The raw counts** at a few cells (the line\'s photons and the scatter\'s expected counts in the line\'s '
             'box, main line ± 2 FWHM; at the peak, Qc, and at the top of the sweep, where the scatter is '
             'largest):')
    L.append('')
    L.append('| line | keV | signal | line in box, peak | scatter in box, peak | line in box, top | scatter in box, '
             'top |')
    L.append('|---|---|---|---|---|---|---|')
    top = max(signals) if signals else None
    for e, fam, kind in energies:
        r = next((x for x in rows if x['family'] == fam and x['signal'] == top), None)
        if r is None or r['scatter_box_peak'] is None:
            continue
        L.append('| %s | %.3f | %s | %s | %s | %s | %s |' % (fam, e, _n(top), _n(r['line_box_peak']),
                                                             _n(r['scatter_box_peak']), _n(r['line_box_top']),
                                                             _n(r['scatter_box_top'])))
    L.append('')
    L.append('The scatter in the box does not change with the signal; the line\'s photons scale with it.')
    L.append('')
    L.append('**What each method was told** (`xrf_tune.run_method`, the bench\'s ids): the line\'s family and '
             'energy, the detector\'s resolution, the calibration. Without a measured blank: %s. With one: %s, '
             'given a clean-water Qz sweep, an independent draw of the same scatter at every point with no line '
             'and one spectrum\'s exposure (`xrf_template_source`), one sweep per repeat. PyMca is not run on a '
             'Gaussian line (it fits elements from its own tables). Methods in this run: %s.'
             % (', '.join('`%s`' % m for m in NO_BLANK), ', '.join('`%s`' % m for m in WITH_BLANK),
                ', '.join('`%s`' % m for m in methods)))
    L.append('')
    L.append('**How each number is scored.** Per point, estimate / truth, its mean over the repeats and the standard '
             'error of that mean; one free scale (their weighted mean over the scored points: the points holding at '
             'least %d %% of the peak\'s photons, 20 of 23), so a constant bias and the calibration drop out; the '
             'bias of each point after it. The worst point is the largest |bias|; its bounds are '
             'max(|bias| - q SE) and max(|bias| + q SE) over the points (q as above). Against a target: meets if '
             'the upper bound is at most the target, misses if the lower bound is above it, else not decided. A '
             'curve with a scored point without a number in half its repeats fails (a miss). A group (with or '
             'without a blank) meets if any of its methods meets, misses if every one misses or fails. The chi-squared of the shape, Σ (bias / SE)² / '
             '(points - 1), ideal ν/(ν - 2) for ν = repeats - 1, says whether the bias shows at all at this many '
             'repeats; one repeat\'s SD per point is the curve\'s own counting noise, which the target does not '
             'include (it falls with counting time; the bias without a blank does not).'
             % round(100 * SCORED_SHARE))
    L.append('')
    ex = _example(rows, points)
    if ex:
        L += ex
    L.append('## Every curve x method')
    L.append('')
    L.append('The worst point after the free scale (and its bounds) per method, in `%s` beside this page, with the '
             'verdicts per target.' % TABLE)
    L.append('')
    L.append('| line | signal | ' + ' | '.join('`%s`' % m for m in methods) + ' |')
    L.append('|---|---|' + '---|' * len(methods))
    for r in rows:
        vals = []
        for m in methods:
            w = r.get('%s worst' % m)
            if isinstance(w, float):
                vals.append('%s (%s-%s)' % (_pc(w), _pc(max(0.0, r['%s lower' % m])), _pc(r['%s upper' % m])))
            else:
                vals.append(str(w or ''))
        L.append('| %s | %s | %s |' % (r['family'], _n(r['signal']), ' | '.join(vals)))
    L.append('')
    with open(page, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L))
    return rows, ans


def _example(rows, points):
    """A worked curve: the cell nearest the 1 % boundary (the best fit without a blank's worst point nearest
    1 %), its points for the best method of each group."""
    cand = []
    for r in rows:
        b = r.get('best without 1%')
        w = r.get('%s worst' % b) if b else None
        if isinstance(w, float) and r.get('best with 1%'):
            cand.append((abs(math.log(max(w, 1e-6) / 0.01)), r))
    if not cand:
        return []
    r = min(cand, key=lambda x: x[0])[1]
    L = ['**A worked curve:** %s at %s photons at the peak, the best fit without a blank (`%s`) and with one (`%s`): '
         'per point, the truth (photons), the mean ratio after the free scale ± its SE, and one repeat\'s SD.'
         % (r['family'], _n(r['signal']), r['best without 1%'], r['best with 1%']), '',
         '| Qz (1/Å) | truth (photons) | scored | without: ratio ± SE | without: SD | with: ratio ± SE | with: SD |',
         '|---|---|---|---|---|---|---|']
    a = sorted(points.get((r['curve'], r['best without 1%']), []), key=lambda p: int(p['point']))
    b = {int(p['point']): p for p in points.get((r['curve'], r['best with 1%']), [])}

    def f(p):
        if p is None or p.get('ratio') in (None, ''):
            return 'no number', ''
        return '%.4f ± %.4f' % (float(p['ratio']), float(p['se'])), '%.3f' % float(p['sd'])
    for p in a:
        q = b.get(int(p['point']))
        x, y = f(p), f(q)
        L.append('| %.4f | %s | %s | %s | %s | %s | %s |' % (float(p['qz']), _n(float(p['truth'])),
                                                             'yes' if p['scored'] == 'True' else 'no', x[0], x[1],
                                                             y[0], y[1]))
    L.append('')
    return L


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', help='the run folder')
    ap.add_argument('--render', metavar='RUN', help='write the page and its table from a run folder')
    ap.add_argument('--page', default=PAGE, help='the page to write with --render')
    ap.add_argument('--energies', default='all', help="'all' or a comma-separated list of families and keV")
    ap.add_argument('--signals', default=','.join('%g' % s for s in SIGNALS),
                    help="photons in the line at the curve's peak, comma separated")
    ap.add_argument('--methods', default='all')
    ap.add_argument('--replicates', type=int, default=40)
    ap.add_argument('--chunk', type=int, default=10, help='repeats per task')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--part', default='main', help='the name of this run\'s files in the run folder')
    a = ap.parse_args(argv)
    if a.render:
        rows, ans = render(a.render, a.page)
        for t in TARGETS:
            print(ans[t]['sentence'])
        return
    if not a.out:
        ap.error('--out or --render')
    run(a)


if __name__ == '__main__':
    main()
