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
the scored points, as ``xrf_shootout.series_score``), so the calibration and any constant bias drop out, weighted
by the design's predicted variance of each point (line² / (line + scatter) in the box; ``noise_free_weights``), so
the weights depend on no draw and are the noise-free fit's own: one definition of "the worst point after one free
scale" for both; then the bias of each scored point b = mean / scale - 1, its SE e with the scale's own variance
and its covariance with the point to first order (``_after_scale``), and

- ``worst``: max |b| (``xrf_shootout.series_score``'s worst point, over the scored points);
- ``lower`` and ``upper``: max (|b| - q e) and max (|b| + q e) over the scored points, q (``bound_sds``) Student's
  t for each point's own number of values - 1 degrees of freedom, two-sided and Bonferroni over the scored points
  at a 5 % family-wise level (3.2 for 20 points and 40 repeats): the worst point's bias lies between them but in
  5 % of curves;
- ``chi2_dof``: Σ (b / se)² over the scored points / (points - 1), ideal ν/(ν - 2) for ν = repeats - 1 (as
  ``fitbench.paired``'s chi-squared of the shape): whether the bias shows at this many repeats at all;
- ``point_sd``: the median over the scored points of one repeat's SD of the ratio after the scale: one curve's own
  counting noise per point (the target is on the bias; this is what counting longer must bring down).

**The noise-free fit** (``run_noise_free``, ``score_noise_free``): each method without a blank fitted once to the
curve's expected counts as the data, the standard way to read an estimator's systematic error without the counting
noise. It is scored as the repeats, with the same design weights: ``nf_worst`` is its worst |bias| over the scored
points. **A fit with a blank gets none**: given the exact blank (the expected scatter), its noise-free fit removes
the very error a measured blank brings, the blank's own counting noise passing through the nonlinear fit (review of
2026-11-30: the template fit on Zn K at 1000 photons, 0.02 % noise-free against 7.9 % (3.9-12 %) over its repeats;
on a Gaussian line at 9.25 keV at 3000, 0.00 % against 4.9 %, which had it meet 1 % wrongly).

**The rule** (``verdict``). For a method without a blank, its systematic error is its noise-free fit's, so the
number of repeats does not set it: against a target t the method **meets** where ``nf_worst`` <= t and **misses**
where it is above (``decided_by`` = 'noise-free'). The repeats give the noise as context (``point_sd``) and check
the noise-free fit: it decides only where, at every scored point, the repeats' mean bias lies within q e of the
noise-free bias (``nf_agrees``), and only for a method whose noise-free fit is a measure of its bias
(``noise_free_sound``). That is not so (``NOT_NOISE_FREE``) for the **Bayesian sampler** (its estimate on the
expected counts is one Markov chain's posterior median, which carries the chain's own Monte Carlo error and the
median's offset from the mean over draws) nor for the **fits with a blank** (above). Where the noise-free fit does
not decide, the repeats' bounds do: **meets** where ``upper`` <= t; **misses** where ``lower`` > t; else **not
decided**. So that they can, the repeats of the methods decided by their repeats are scaled per curve
(``repeats_for``): n with q SE < ``DESIGN_TARGET`` / 3 (1 % / 3, the same for every target: 2/3 of the 0.5 %
target, 1/3 of 1 %, 1/6 of 2 %) at the weakest scored point, from the predicted SD √(line + scatter) / line in its
box, and for a fit with a blank √(line + scatter + scatter / ``BLANK_EXPOSURE``) / line (the blank's own variance,
one spectrum's exposure), which makes n go as 1 / signal where the line outweighs the scatter (1 / signal² under
it); at least ``--replicates``, at most ``--max-replicates`` (``MAX_REPLICATES``, 1000; ``capped`` where the cap
is reached). A curve with any scored point without a number in half its repeats or more **fails**: a refusal,
counted as a miss, the reason said.

**The answer** per cell (energy x signal) and target (``cell_verdict``), **on the methods common to both kinds of
line** (``in_verdict``: those that run on the tabulated and the Gaussian lines alike, so PyMca, which runs on
tabulated lines only, is in no verdict and is shown apart on the page), and on the methods that can be decided: a
method still not decided at the cap of repeats is left out of its group's verdict (``left_out``) and named in the
answer, unless its bounds decide (its lower bound above the target: it misses, and stays in). The group without a
blank meets if any of its methods meets (the best of them is enough), misses if every method misses or fails, else
is not decided; the group with a blank the same. Where the group without a blank misses, a **blank is needed** if
the group with one meets, or **needed, and more counts** if it does not meet yet but is surely better
(``clearly_better``: its best upper bound below the lowest lower bound without one); where it is no surely better,
every fit misses for a reason that is not the scatter (too few counts, the blank's own noise) and the cell is not
counted as needing a blank. Per target (``answer``), X and Y are the lowest and highest line energies with a cell
needing a blank, the elements are the tabulated lines among them, and Z is the highest signal tried at which a cell
of theirs needs a blank (per line in the page's tables). Every answer says that its target is on the systematic
error (the worst point's bias after one free scale, the counting noise not included), counts its cells, names the
undecided ones, counts and names the cells whose miss is a refusal (``refused``: a method without a number), and
names the methods left out at the cap; "no blank needed" is said only of a cell where a fit without a blank meets
the target.

Outputs of a run (``--part``, default ``main``): ``scores_PART.csv`` (one row per curve x method),
``points_PART.csv`` (every point of every curve x method: truth, mean ratio after the scale, se, SD, q, the
noise-free bias), ``noisefree_PART.csv`` (every noise-free estimate, its truth and the scale's weight),
``design_PART.csv`` (the curves: line, energy, signal, seed index, the line's photons and the scatter's counts in
the box at the peak and at the top of the sweep, the predicted SD at the weakest scored point without and with the
blank's variance), ``log_PART.txt`` (with the seconds per spectrum of each method). All synthetic.

**The Gaussian lines** are added to ``synthetic.mca_more``'s shared table only inside ``gauss_lines`` (around a
curve's spectra and fits) and removed on leaving, so the table is as it was after any call of this module.

**Time.** The full study (203 curves, ``--replicates 40``) on 4 workers. The main part (the default methods but
Sherpa): the reader's methods and PyMca, 40 repeats each, about 15 min; the template fit, its repeats now scaled
per curve with the blank's variance (``repeats_for``: 140 020 curve repeats in all, 1000 at every signal up to 3000
photons; 0.002 s per spectrum, measured 2026-11-30), about 30 min; the Bayesian fit (137 040 curve repeats, 1000 at
every signal up to 3000 photons; about 0.5 s per curve repeat), about 5 h; the noise-free fits are one fit per
curve x method without a blank (seconds). About 5.75 h. Sherpa's W, in its own environment as a second part: the
same 140 020 curve repeats at about 0.01 s per spectrum (``docs/studies/fitbench/equal_terms/grid_blanks_4``), about
2.25 h more. About 8 h in all.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import contextlib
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
NOT_NOISE_FREE = ('bayes:', 'template:', 'sherpa:')   # decided by their repeats (``noise_free_sound``)
DESIGN_TARGET = 0.01                 # such a method's repeats per curve: q SE < this / 3 (``repeats_for``)
BLANK_EXPOSURE = 1.0                 # the blank's exposure, in the data's (``xrf_template_source``'s default)
MAX_REPLICATES = 1000                # ... but at most this many
PAGE = os.path.join('docs', 'studies', 'fitbench', 'design', 'blank_need.md')
TABLE = 'blank_need.csv'
# The page's "What follows" (#324's review): a caveat that the run cannot see, written as prose, not remade.
WHAT_FOLLOWS = [
    '## What follows',
    '',
    '- **These answers are for synthetic excitation scatter.** A real clean-water Qz sweep at 10 keV, row 27 of '
    '`docs/DATA_NEEDS.md`, is the test of them on real scatter.',
    '- **"No blank needed" below about 8 keV may be optimistic on real scatter.** The synthetic scatter puts the Si '
    'escape exactly where Reed\'s fraction puts it, at its size. On the public 6.1 keV blanks the real escape stands '
    '8-36 eV lower and is 1.26-1.36 x Reed\'s fraction (#364, `docs/notes/2026-12-02-escape-fit-and-limits.md`). '
    'Wherever an escape sits in a line\'s box, a fit without a blank may miss where this page says it meets.',
    '- **How much it matters is not measured yet.** A rerun of this tool with the reader\'s fits given '
    '`strip_escapes=\'auto\'` would show it; it has not been run.',
    '',
]


# ---- the lines ---------------------------------------------------------------------------------------------------

def gauss_key(energy):
    return '%s%.2f K' % (GAUSS, float(energy))


def is_gauss(key):
    return key.startswith(GAUSS)


def _gauss_entry(energy, beam_kev=BEAM_KEV):
    e = round(float(energy), 2)
    return {'Z': 0, 'family': 'K', 'edge': 0.0, 'energies': {'Ka1': e}, 'beams': {'%g' % beam_kev: [['Ka1', e, 1.0]]}}


@contextlib.contextmanager
def gauss_lines(energies, beam_kev=BEAM_KEV):
    """Inside it, a Gaussian line of each stated energy is a family of ``synthetic.mca_more``'s tables (one line
    'Ka1', relative intensity 1, its edge 0), so the synthetic spectra and every method see it as a line of that
    energy. The shared table ``mm.TABLES['lines']`` is restored on leaving: only the keys this call added are
    removed (a key already there is left as it was). Yields the keys."""
    table = mm.TABLES['lines']
    keys, added = [], []
    for e in energies:
        key = gauss_key(e)
        keys.append(key)
        if key not in table:
            table[key] = _gauss_entry(e, beam_kev)
            added.append(key)
    try:
        yield keys
    finally:
        for key in added:
            table.pop(key, None)


def _lines_of(c):
    """The Gaussian energies curve ``c`` needs in the tables (none for a tabulated line)."""
    return [c.energy] if c.kind == 'gaussian' else []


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


def point_boxes(c):
    """Per point of curve ``c``: (the line's photopeak photons, the excitation scatter's expected counts) in the
    line's box (main line ± 2 FWHM). The scatter is everything in the box but the line's family: every part of the
    family is taken off (``s.part(sources=[family])``: its photopeaks, escapes, tail and shelf), not only its
    photopeak. Needs the curve's Gaussian line in the tables (``gauss_lines``)."""
    spectra, _ = c.sc.spectra()
    lo, hi = c.sc.cond.box_range()
    line, scatter = [], []
    for s in spectra:
        box = (s.energy >= lo) & (s.energy <= hi)
        line.append(float(np.sum(mm.photopeak_family(s, c.family)[box])))
        scatter.append(float(np.sum((s.expected - s.part(sources=[c.family]))[box])))
    return np.array(line), np.array(scatter)


def box_counts(c):
    """The line's photons and the excitation scatter's expected counts in the line's box, at the curve's peak and
    at the top of the sweep (``point_boxes``)."""
    _, n_line = c.sc.spectra()
    line, scatter = point_boxes(c)
    k_peak, k_top = int(np.argmax(n_line)), len(line) - 1
    out = {}
    for tag, k in (('peak', k_peak), ('top', k_top)):
        out['line_box_%s' % tag] = float(line[k])
        out['scatter_box_%s' % tag] = float(scatter[k])
    return out


def noise_free_weights(c):
    """The weights of the noise-free fit's free scale, per point: 1 / the ratio's Poisson variance predicted from
    the expected counts in the box, line² / (line + scatter). They depend only on the design, never on a draw."""
    line, scatter = point_boxes(c)
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where(line > 0, line ** 2 / np.maximum(line + scatter, 1e-12), 0.0)


def predicted_sd(c, blank=False):
    """One repeat's predicted SD of the ratio at the curve's weakest scored point (the top of the sweep), from the
    expected counts in the box: √(line + scatter) / line; with a blank (``blank`` True), the blank's own variance
    too, scaled to the data's exposure, √(line + scatter + scatter / BLANK_EXPOSURE) / line (the blank's counting
    noise passes into the estimate once it is subtracted or fitted as the background)."""
    line, scatter = point_boxes(c)
    return _sd_from(line[-1], scatter[-1], blank)


def _sd_from(line, scatter, blank=False):
    var = line + scatter + (scatter / BLANK_EXPOSURE if blank else 0.0)
    return float(math.sqrt(var) / line) if line > 0 else math.inf


# ---- running -----------------------------------------------------------------------------------------------------

def uses_blank(method):
    return method.startswith('template:') or (method.startswith('sherpa:') and 'bkg=template' in method)


def runs_on(method, c):
    """None if ``method`` runs on curve ``c`` (a Curve, or its kind: 'element' or 'gaussian'), else why not."""
    kind = c if isinstance(c, str) else c.kind
    if kind == 'gaussian' and method.startswith(('pymca', 'pyxrf', 'larch')):
        return 'not run: it fits elements from its own line tables, and a Gaussian line of stated energy is none'
    return None


def in_verdict(method):
    """True for a method that runs on both kinds of line (tabulated and Gaussian), so every cell is decided on the
    same methods; PyMca (tabulated lines only) is shown apart and is in no verdict."""
    return runs_on(method, 'element') is None and runs_on(method, 'gaussian') is None


def noise_free_sound(method):
    """True where the noise-free fit (the expected counts as the data) gives the method's systematic error: a fit
    that is a deterministic function of the counts, accepts non-integer ones and needs no blank. Not
    (``NOT_NOISE_FREE``):

    - the Bayesian sampler: its estimate on the expected counts is one Markov chain's posterior median, which
      carries the chain's own Monte Carlo error and the median's offset from the mean over draws;
    - the fits with a blank (the template fit, Sherpa's W): with the exact blank, a noise-free fit removes the very
      error a measured blank brings, its own counting noise passing through the nonlinear fit (Zn K at 1000
      photons: 0.02 % noise-free against 7.9 % over 200 repeats, review of 2026-11-30). They are not given a
      noise-free fit at all (``run_noise_free``).

    Their verdicts come from their repeats, scaled per curve (``repeats_for``)."""
    return not method.startswith(NOT_NOISE_FREE)


def gets_noise_free_fit(method):
    """True for a method fitted once to the expected counts (``run_noise_free``): every method but those with a
    blank, which would need an exact blank, and an exact blank is not what a measurement has. The Bayesian fit's
    noise-free fit is context only (``noise_free_sound``)."""
    return not uses_blank(method)


def repeats_for(method, c, replicates, cap, chunk, target=DESIGN_TARGET, sd=None):
    """The repeats of ``method`` on curve ``c``: ``replicates`` for a method decided by its noise-free fit; for one
    decided by its repeats (``noise_free_sound`` False), as many as make q SE < target / 3 at the weakest scored
    point, n = (q x the predicted SD / (target / 3))², q = ``bound_sds`` for 20 points and n repeats; the
    predicted SD (``predicted_sd``; ``sd`` if given) carries the blank's own variance for a method with a blank. It
    goes as 1 / √signal where the line outweighs the scatter in its box, so n goes as 1 / signal there (1 / signal²
    under the scatter). At least ``replicates``, at most ``cap``, rounded up to whole tasks of ``chunk`` (and the
    cap with them)."""
    if noise_free_sound(method):
        return replicates
    if sd is None:
        sd = predicted_sd(c, uses_blank(method))
    n = replicates
    for _ in range(3):                   # q depends a little on n
        q = bound_sds(20, max(n - 1, 1))
        n = int(math.ceil((q * sd / (target / 3.0)) ** 2)) if math.isfinite(sd) else cap
        n = min(max(n, replicates), cap)
    return int(min(cap, chunk * math.ceil(n / chunk)))


def run_curve(task):
    """One curve's repeats ``reps`` for ``methods``: rows (name, rep, point, method, estimate, error, truth, qz) and
    the seconds per spectrum of each method."""
    c, methods, reps = task
    register(c)
    rows, secs = [], {}
    with gauss_lines(_lines_of(c)):
        for m in methods:
            t0 = time.time()
            rows += xt.run_series((c.name, c.sc, [m], list(reps), c.ci))
            secs[m] = (time.time() - t0) / max(1, len(reps) * len(c.sc.qz))
    return c.name, rows, secs


def run_noise_free(task):
    """One curve's noise-free fits: each method told the expected counts as the data. Only the methods without a
    blank (``gets_noise_free_fit``): a fit with a blank is never given an exact blank. Rows (name, point, method,
    estimate, truth, weight)."""
    c, methods = task
    methods = [m for m in methods if gets_noise_free_fit(m)]
    register(c)
    rows = []
    with gauss_lines(_lines_of(c)):
        spectra, _ = c.sc.spectra()
        truth = [mm.family_photons(s, c.family) for s in spectra]
        w = noise_free_weights(c)
        counts = [s.expected.copy() for s in spectra]
        for m in methods:
            with ts.replicate(0):
                try:
                    r = list(xt.run_method(m, c.sc.cond, spectra, counts))
                except Exception:
                    r = [None] * len(spectra)
            if len(r) != len(spectra):
                r = [None] * len(spectra)
            for k, v in enumerate(r):
                rows.append((c.name, k, m, None if v is None else v[0], truth[k], float(w[k])))
    return c.name, rows


# ---- the score ---------------------------------------------------------------------------------------------------

def bound_sds(points, nu, family=FAMILY):
    """How many standard errors the bounds stand from each point: Student's t with ``nu`` degrees of freedom (the
    se is the repeats' own), two-sided, Bonferroni over the ``points`` scored points, so an unbiased curve has its
    worst point outside the bounds in at most ``family`` of curves (3.2 for 20 points and 40 repeats)."""
    from scipy.stats import t
    return float(t.ppf(1 - family / 2 / max(points, 1), max(nu, 1)))


def _after_scale(mean, se, w):
    """The bias of each point after one free scale s = Σ w m / Σ w (the weights ``w``, 0 off the scored points),
    b = m / s - 1, and its SE to first order with the scale's own variance and its covariance with the point:
    var(b) = (se² + r² var(s) - 2 r cov(m, s)) / s², r = m / s, var(s) = Σ w² se² / (Σ w)², cov(m_k, s) =
    w_k se_k² / Σ w (0 for a point not in the scale). Returns (s, b, e)."""
    W = np.sum(w)
    s = float(np.sum(w * np.nan_to_num(mean)) / W)
    se0 = np.nan_to_num(se)
    var_s = float(np.sum(w ** 2 * se0 ** 2) / W ** 2)
    cov = w * se0 ** 2 / W
    r = mean / s
    with np.errstate(invalid='ignore'):
        e = np.sqrt(np.maximum(se ** 2 + r ** 2 * var_s - 2 * r * cov, 0.0)) / abs(s)
    return s, r - 1, e


def score_noise_free(nf_rows, scored, npts):
    """The noise-free fit of one curve x method (rows of ``run_noise_free``): (worst |bias| after its free scale over
    the scored points, its Qz index, the per-point bias, the weights) or Nones where a scored point has no number.
    The scale's weights are the design's (``noise_free_weights``), never a draw's."""
    est = np.full(npts, np.nan)
    tru = np.zeros(npts)
    w = np.zeros(npts)
    for _, k, _, e, t, wk in nf_rows:
        k = int(k)
        tru[k], w[k] = float(t), float(wk)
        if e not in (None, '') and np.isfinite(float(e)) and float(t) > 0:
            est[k] = float(e) / float(t)
    if not nf_rows or np.any(scored & ~np.isfinite(est)):
        return None, None, None, w
    ws = np.where(scored, w, 0.0)
    if np.sum(ws) <= 0:
        return None, None, None, w
    s = float(np.sum(ws * est) / np.sum(ws))
    b = est / s - 1
    j = int(np.argmax(np.where(scored, np.abs(b), -1)))
    return float(abs(b[j])), j, b, w


def score_curve(rows, npts, nf_rows=None, method='', weights=None):
    """One curve x method's rows (and its noise-free rows): dict of the score (see the module's docstring) and the
    per-point list. The free scale's weights are the design's (``weights``, ``noise_free_weights``; else the
    noise-free rows' own, which are the same), as the noise-free fit's: one definition of "the worst point after
    one free scale" for both. Only without either (tests on hand-made rows) the inverse of each point's SE²."""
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
               nf_worst=None, nf_worst_qz=None, nf_agrees=None, decided_by='repeats', why='')
    nf_w, nf_j, nf_b, nf_wts = score_noise_free(nf_rows or [], scored, npts) if nf_rows else (None,) * 4
    if nf_w is not None:
        out.update(nf_worst=nf_w, nf_worst_qz=float(Q[nf_j]))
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
    if weights is None and nf_rows:
        weights = nf_wts
    if weights is not None:
        w = np.where(scored & np.isfinite(mean), np.asarray(weights, float), 0.0)
    else:
        w = np.where(scored & np.isfinite(mean) & (se > 0), 1 / np.maximum(se, 1e-12) ** 2, 0.0)
    if np.sum(w) <= 0:
        out['why'] = 'no scored point with a spread'
        return out, pts
    scale, b, e = _after_scale(mean, se, w)
    use = scored & np.isfinite(b) & np.isfinite(e) & (have >= 2)
    j = int(np.argmax(np.where(use, np.abs(b), -1)))
    nu = np.maximum(have - 1, 1)                      # per point: its own values - 1
    q = np.array([bound_sds(int(use.sum()), int(n)) for n in nu])
    nu_all = len(reps) - 1
    out.update(scale=scale, worst=float(abs(b[j])), worst_qz=float(Q[j]),
               lower=float(np.max(np.abs(b[use]) - q[use] * e[use])),
               upper=float(np.max(np.abs(b[use]) + q[use] * e[use])),
               sds=float(np.median(q[use])),
               chi2_dof=float(np.sum((b[use] / e[use]) ** 2) / max(int(use.sum()) - 1, 1)),
               chi2_ideal=nu_all / (nu_all - 2) if nu_all > 2 else None,
               point_sd=float(np.median(sd[use] / scale)))
    if nf_b is not None:
        # do the repeats agree with the noise-free fit? the repeats' bias after a scale with the same (design)
        # weights, against the noise-free bias, within the same family-wise bounds at every scored point
        ws = np.where(use, nf_wts, 0.0)
        if np.sum(ws) > 0:
            _, b2, e2 = _after_scale(mean, se, ws)
            agree = bool(np.all(np.abs(b2[use] - nf_b[use]) <= q[use] * e2[use]))
            out['nf_agrees'] = agree
            if noise_free_sound(method) and agree:
                out['decided_by'] = 'noise-free'
    for k in range(npts):
        if np.isfinite(b[k]):
            pts[k].update(ratio=float(mean[k] / scale), se=float(e[k]), sd=float(sd[k] / scale),
                          q=float(q[k]) if use[k] else None,
                          nf_bias=None if nf_b is None or not np.isfinite(nf_b[k]) else float(nf_b[k]))
    return out, pts


def bounds(row):
    """(lower, upper) of one scored row's worst point: the noise-free fit's worst |bias| twice where it decides the
    row (``decided_by`` 'noise-free': a systematic error, no counting noise left in it), else the repeats' bounds;
    None where the row has no score."""
    if row.get('not_run') or row.get('upper') in (None, ''):
        return None
    if row.get('decided_by') == 'noise-free' and row.get('nf_worst') not in (None, ''):
        v = float(row['nf_worst'])
        return v, v
    return float(row['lower']), float(row['upper'])


def verdict(row, target):
    """'meets', 'misses', 'fails', 'not decided' or 'not run' of one score row against ``target``. Decided by its
    noise-free fit where that is sound and agrees with the repeats (meets: the noise-free worst |bias| <= target;
    misses: above it), else by the repeats' bounds (meets: upper <= target; misses: lower > target)."""
    if row.get('not_run'):
        return 'not run'
    bd = bounds(row)
    if bd is None:
        return 'fails'
    if bd[1] <= target:
        return 'meets'
    if bd[0] > target:
        return 'misses'
    return 'not decided'


def left_out(rows, target):
    """The methods of a group left out of its verdict at ``target``: those whose repeats reached the cap
    (``capped``) and that are still not decided there. A capped method whose bounds decide (its lower bound above
    the target, or its upper bound at most it) stays in."""
    return [r['method'] for r in rows if not r.get('not_run') and str(r.get('capped', '')) in ('1', 'True')
            and verdict(r, target) == 'not decided']


def group_verdict(rows, target):
    """A group of methods on one curve, on the methods that can be decided: those left out (``left_out``: still not
    decided at the cap of repeats) are set aside and named on the page. Meets if any meets; misses if every one
    that ran missed or failed; else not decided (so also where every method is left out). With none run: 'not run'.
    Returns (verdict, the best method's id: the lowest upper bound)."""
    ran = [r for r in rows if not r.get('not_run')]
    if not ran:
        return 'not run', None
    out = set(left_out(ran, target))
    if out and len(out) == len(ran):
        return 'not decided', min(ran, key=lambda r: bounds(r)[1])['method']
    ran = [r for r in ran if r['method'] not in out]
    vs = [verdict(r, target) for r in ran]
    scored = [r for r in ran if bounds(r) is not None]
    best = min(scored, key=lambda r: bounds(r)[1])['method'] if scored else ran[0]['method']
    if 'meets' in vs:
        return 'meets', min((r for r, v in zip(ran, vs) if v == 'meets'), key=lambda r: bounds(r)[1])['method']
    if all(v in ('misses', 'fails') for v in vs):
        return 'misses', best
    return 'not decided', best


NEEDED = 'blank needed'
NEEDED_MORE = 'blank needed, and more counts'
NO_HELP = 'both miss: the blank does no better'


def clearly_better(no_blank_rows, with_blank_rows):
    """True where the best fit with a blank is surely better than every fit without one: its upper bound below the
    lowest lower bound of the fits without (both scored); False otherwise."""
    lo = [bounds(r)[0] for r in no_blank_rows if bounds(r) is not None]
    hi = [bounds(r)[1] for r in with_blank_rows if bounds(r) is not None]
    failed = [r for r in no_blank_rows if not r.get('not_run') and bounds(r) is None]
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
    say('xrf_blank_need %s: %d curves (%d energies x %d signals), methods %s, %d repeats (up to %d for a method '
        'decided by its repeats), %d jobs, part %s'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), len(curves), len({c.energy for c in curves}),
           len({c.signal for c in curves}), ','.join(methods), a.replicates, a.max_replicates, a.jobs, a.part))
    for n in notes:
        say(n)
    design_out, n_reps, weights = [], {}, {}
    for c in curves:
        with gauss_lines(_lines_of(c)):
            row = dict(curve=c.name, family=c.family, kind=c.kind, energy_kev=c.energy, signal=c.signal, ci=c.ci,
                       **box_counts(c))
            row['predicted_sd_top'] = predicted_sd(c)
            row['predicted_sd_top_blank'] = predicted_sd(c, blank=True)
            weights[c.name] = noise_free_weights(c)
            for m in methods:
                if runs_on(m, c) is None:
                    n_reps[(c.name, m)] = repeats_for(m, c, a.replicates, a.max_replicates, a.chunk)
        design_out.append(row)
    write_csv(os.path.join(a.out, 'design_%s.csv' % a.part), design_out)
    t0 = time.time()
    tasks = []
    for c in curves:
        ms = [m for m in methods if runs_on(m, c) is None]
        top = max([n_reps[(c.name, m)] for m in ms] or [0])
        for start in range(0, top, a.chunk):
            here = [m for m in ms if start < n_reps[(c.name, m)]]
            if here:
                tasks.append((c, here, range(start, min(start + a.chunk, top))))
    nf_tasks = [(c, [m for m in methods if runs_on(m, c) is None and gets_noise_free_fit(m)]) for c in curves]
    rows, nf, secs = {}, {}, {}
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(run_noise_free, t) for t in nf_tasks if t[1]]
        for f in as_completed(futs):
            name, r = f.result()
            nf.setdefault(name, []).extend(r)
        say('noise-free fits: %d curves, %.0f s' % (len(futs), time.time() - t0))
        futs = [ex.submit(run_curve, t) for t in tasks]
        for n, f in enumerate(as_completed(futs), 1):
            name, r, s = f.result()
            rows.setdefault(name, []).extend(r)
            for m, v in s.items():
                secs.setdefault(m, []).append(v)
            if n % max(1, len(futs) // 20) == 0:
                say('%d/%d tasks, %.0f s' % (n, len(futs), time.time() - t0))
    scores, points, nf_out = [], [], []
    for c in curves:
        for m in methods:
            base = dict(curve=c.name, family=c.family, kind=c.kind, energy_kev=c.energy, signal=c.signal, method=m,
                        blank='with' if uses_blank(m) else 'without', in_verdict=int(in_verdict(m)))
            why = runs_on(m, c)
            if why:
                scores.append(dict(base, not_run=1, why=why))
                continue
            r = [x for x in rows.get(c.name, []) if x[3] == m and x[1] < n_reps[(c.name, m)]]
            q = [x for x in nf.get(c.name, []) if x[2] == m]
            s, pts = score_curve(r, len(c.sc.qz), q, m, weights[c.name])
            capped = not noise_free_sound(m) and n_reps[(c.name, m)] >= a.max_replicates
            scores.append(dict(base, not_run='', capped=int(capped), **s))
            points += [dict(curve=c.name, method=m, point=k, **p) for k, p in enumerate(pts)]
            nf_out += [dict(curve=c.name, method=m, point=x[1], estimate=x[3], truth=x[4], weight=x[5]) for x in q]
    write_csv(os.path.join(a.out, 'scores_%s.csv' % a.part), scores)
    write_csv(os.path.join(a.out, 'points_%s.csv' % a.part), points)
    write_csv(os.path.join(a.out, 'noisefree_%s.csv' % a.part), nf_out)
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
            row['%s noise-free' % m] = float(r['nf_worst']) if r.get('nf_worst') not in (None, '') else None
            row['%s decided by' % m] = r.get('decided_by') or 'repeats'
        no = [r for r in rs if r['blank'] == 'without' and in_verdict(r['method'])]
        wi = [r for r in rs if r['blank'] == 'with' and in_verdict(r['method'])]
        apart = [r for r in rs if not in_verdict(r['method']) and not r.get('not_run')]
        for t in targets:
            vn, bn = group_verdict(no, t)
            vw, bw = group_verdict(wi, t)
            tag = '%g%%' % (100 * t)
            out_ = left_out(no, t) + left_out(wi, t)
            no_t = [r for r in no if r['method'] not in out_]
            wi_t = [r for r in wi if r['method'] not in out_]
            row['without %s' % tag] = vn
            row['best without %s' % tag] = bn
            row['with %s' % tag] = vw
            row['best with %s' % tag] = bw
            row['cell %s' % tag] = cell_verdict(vn, vw, clearly_better(no_t, wi_t))
            ran_w = [r for r in wi if not r.get('not_run')]
            if vn == 'misses' and ran_w and not [r for r in wi_t if not r.get('not_run')]:
                # every blank fit left out at the cap: no verdict on the blank
                row['cell %s' % tag] = 'not decided'
            row['left out %s' % tag] = ','.join(out_)
            row['refused %s' % tag] = ','.join(r['method'] for r in no_t + wi_t if verdict(r, t) == 'fails')
            for r in apart:                  # PyMca: tabulated lines only, shown apart, in no verdict
                row['%s %s' % (r['method'], tag)] = verdict(r, t)
        out.append(row)
    return sorted(out, key=lambda r: (r['energy_kev'], r['signal']))


def answer(rows, target):
    """The plain answer for one target: dict(low, high, elements, gaussians, per_energy, gaps, z, undecided,
    n_cells, counts, refused, left_out, sentence, counts_line, details, elsewhere). A line needs a blank at a signal
    where the cell is NEEDED or NEEDED_MORE (every fit without a blank misses, and the blank fit meets or is surely
    better); X and Y are the lowest and highest such energies, Z the highest such signal at any of them.
    ``sentence`` is the short answer; ``counts_line`` counts every cell; ``details`` (markdown lines) names the
    undecided cells, the cells the blank does no better, the refusals and the methods left out at the cap;
    ``elsewhere`` says where no blank is needed and names the exceptions. ``block`` is all four, for the page."""
    tag = '%g%%' % (100 * target)
    signals = sorted({r['signal'] for r in rows})
    by_e = {}
    for r in rows:
        by_e.setdefault((r['energy_kev'], r['family'], r['kind']), []).append(r)
    known = (NEEDED, NEEDED_MORE, NO_HELP, 'not decided', 'no blank needed')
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
                        meets=[s_ for s_, v in cell.items() if v == 'no blank needed'],
                        no_fit=[s_ for s_, v in cell.items() if v not in known]))
    other = [(r['family'], r['signal'], r['cell %s' % tag]) for r in rows if r['cell %s' % tag] not in known]
    refused = [(r['family'], r['signal'], r['refused %s' % tag]) for r in rows
               if r.get('refused %s' % tag) and r['cell %s' % tag] != 'no blank needed']
    out = [(r['family'], r['signal'], r['left out %s' % tag]) for r in rows if r.get('left out %s' % tag)]
    counts = dict(needed=sum(len(p['blank_meets']) + len(p['blank_more']) for p in per),
                  needed_more=sum(len(p['blank_more']) for p in per),
                  meets=sum(len(p['meets']) for p in per),
                  not_decided=sum(len(p['not_decided']) for p in per),
                  no_help=sum(len(p['no_help']) for p in per),
                  no_fit=len(other), refused=len(refused))
    n_cells = counts['needed'] + counts['meets'] + counts['not_decided'] + counts['no_help'] + counts['no_fit']
    counts['cells'] = n_cells
    head = SYSTEMATIC % ('%g %%' % (100 * target))
    hit = [p for p in per if p['needed_up_to'] is not None]
    res = dict(per_energy=per, undecided=_cells_of(per, 'not decided'), n_cells=n_cells, counts=counts,
               refused=refused, left_out=out)
    if not hit:
        res.update(low=None, high=None, elements=[], gaussians=[], gaps=[], z=None,
                   sentence='%s, no cell tried is shown to need a blank.' % head)
    else:
        low, high = hit[0]['energy_kev'], hit[-1]['energy_kev']
        elements = [p['family'] for p in hit if p['kind'] == 'element']
        gaussians = ['%.2f' % p['energy_kev'] for p in hit if p['kind'] == 'gaussian']
        gaps = [p for p in per if low <= p['energy_kev'] <= high and p['needed_up_to'] is None]
        z = max(p['needed_up_to'] for p in hit)
        if z >= signals[-1]:
            upto = 'at signals up to the highest tried, %s photons at the curve\'s peak' % _n(z)
        else:
            upto = 'at signals up to %s photons at the curve\'s peak' % _n(z)
        res.update(low=low, high=high, elements=elements, gaussians=gaussians, gaps=gaps, z=z,
                   sentence='%s, a Qz-sweep blank on clean water is needed for lines from %.2f to %.2f keV (%s) %s.'
                            % (head, low, high, _which(hit, per), upto))
    res['counts_line'] = _counts_line(counts)
    res['details'] = _details(res, signals)
    res['elsewhere'] = _elsewhere(res, signals)
    res['block'] = [res['sentence'], '', res['counts_line'], ''] + res['details'] + ['', res['elsewhere']]
    return res


SYSTEMATIC = ('For a 10 keV beam and a %s target on the systematic error (the worst point\'s bias after one free '
              'scale; counting noise not included)')


def design_note(target, design=DESIGN_TARGET):
    """What the repeats of the methods decided by their repeats were sized for, against ``target``: q SE < design
    / 3 at the weakest scored point, so the bounds stand within that of the worst point's bias, a share of this
    target."""
    half = design / 3.0
    return ('The repeats of the methods decided by their repeats (the Bayesian fit and the fits with a blank) were '
            'sized for a %g %% design target: q SE < %.2g %% at the weakest scored point, %.2g x this %g %% target, '
            'so a worst point within about %.2g %% of it can stay not decided.'
            % (100 * design, 100 * half, half / target, 100 * target, 100 * half))


def _cells_of(per, key):
    """[(line, [signals])] of the lines with cells of ``key`` ('not decided', 'no_help', 'meets', ...)."""
    k = {'not decided': 'not_decided'}.get(key, key)
    return [(p['family'], p[k]) for p in per if p[k]]


def _join(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]


def _which(hit, per):
    """The lines needing a blank, compactly: the tabulated ones by name, the Gaussian ones as a span of energies
    where they are every Gaussian line in it."""
    elements = [p['family'] for p in hit if p['kind'] == 'element']
    g = [p['energy_kev'] for p in hit if p['kind'] == 'gaussian']
    parts = list(elements)
    if g:
        every = [p['energy_kev'] for p in per if p['kind'] == 'gaussian' and g[0] <= p['energy_kev'] <= g[-1]]
        if len(g) >= 3 and every == g:
            parts.append('the Gaussian lines at %.2f–%.2f keV' % (g[0], g[-1]))
        else:
            parts.append('the Gaussian line%s at %s keV' % ('s' if len(g) > 1 else '',
                                                           ', '.join('%.2f' % e for e in g)))
    return _join(parts)


def _counts_line(c):
    more = ' (%d of them needing more counts too)' % c['needed_more'] if c['needed_more'] else ''
    nofit = '; every fit without a blank misses, no fit with one %d' % c['no_fit'] if c['no_fit'] else ''
    return ('**Cells** (line x signal, %d in all): blank needed %d%s; no blank needed %d; not decided %d; every fit '
            'misses and the blank does no better %d%s; a refusal counted as a miss %d (each also counted before).'
            % (c['cells'], c['needed'], more, c['meets'], c['not_decided'], c['no_help'], nofit, c['refused']))


def _span(sigs, grid):
    """Signals compactly: a run of 3 or more neighbours in the grid tried as 'a–b', the rest listed."""
    idx = sorted(grid.index(s) for s in sigs)
    runs, cur = [], [idx[0]]
    for i in idx[1:]:
        if i == cur[-1] + 1:
            cur.append(i)
        else:
            runs.append(cur)
            cur = [i]
    runs.append(cur)
    out = []
    for r in runs:
        if len(r) >= 3:
            out.append('%s–%s' % (_n(grid[r[0]]), _n(grid[r[-1]])))
        else:
            out += [_n(grid[i]) for i in r]
    return ', '.join(out)


def _lines_text(lines, per):
    """Lines compactly: 'every line from A to B keV but C, D' where the lines are (nearly) every line in a span of
    energy, else by name."""
    order = [p['family'] for p in per]
    idx = sorted(order.index(f) for f in lines)
    if len(idx) >= 4:
        span = order[idx[0]:idx[-1] + 1]
        missing = [f for f in span if f not in lines]
        if len(missing) <= max(1, len(idx) // 3):
            lo, hi = per[idx[0]]['energy_kev'], per[idx[-1]]['energy_kev']
            if idx[0] == 0 and idx[-1] == len(order) - 1:
                text = 'every line'
            elif idx[0] == 0:
                text = 'every line up to %.2f keV' % hi
            else:
                text = 'every line from %.2f to %.2f keV' % (lo, hi)
            return text + (' but %s' % ', '.join(missing) if missing else '')
    return ', '.join(order[i] for i in idx)


def cell_groups(cells, by='line'):
    """[(signals, lines)] of the cells ``cells`` ((line, signal)): by='line', the lines sharing the same signals
    together; by='signal', the signals sharing the same lines. Either way every cell is in exactly one group."""
    if by == 'signal':
        by_sig = {}
        for f, s in cells:
            by_sig.setdefault(s, set()).add(f)
        groups = {}
        for s, fs in by_sig.items():
            groups.setdefault(frozenset(fs), []).append(s)
        return [(tuple(sorted(ss)), sorted(fs)) for fs, ss in groups.items()]
    by_line = {}
    for f, s in cells:
        by_line.setdefault(f, set()).add(s)
    groups = {}
    for f, ss in by_line.items():
        groups.setdefault(tuple(sorted(ss)), []).append(f)
    return list(groups.items())


def _cells_text(cells, per, grid):
    """Cells compactly: '300–3 000 photons on every line up to 7.47 keV; 30 000 photons on Zn K', grouped by
    line or by signal, whichever is shorter."""
    if not cells:
        return 'none'
    order = [p['family'] for p in per]
    texts = []
    for by in ('line', 'signal'):
        groups = sorted(cell_groups(cells, by), key=lambda g: (g[0][0], min(order.index(f) for f in g[1])) if
                        by == 'signal' else (min(order.index(f) for f in g[1]), g[0]))
        texts.append('; '.join('%s photons on %s' % (_span(list(ss), grid), _lines_text(fs, per))
                               for ss, fs in groups))
    return min(texts, key=len)


METHOD_NAMES = {'bayes': 'Bayesian fit', 'template': 'Template fit with a blank',
                'sherpa': 'Sherpa\'s W fit with a blank'}


def _method(m):
    name = METHOD_NAMES.get(m.split(':')[0])
    return '%s (`%s`)' % (name, m) if name else '`%s`' % m


def by_method(entries):
    """{method: [(line, signal)]} of ``entries`` ((line, signal, 'm1,m2')), each method on its own."""
    by = {}
    for f, s, ms in entries:
        for m in ms.split(','):
            if m:
                by.setdefault(m, []).append((f, s))
    return by


def _details(a, grid):
    per = a['per_energy']
    cells = lambda k: [(p['family'], s) for p in per for s in p[k]]
    L = ['Signals in photons at the curve\'s peak.', '',
         '- **Not decided**: %s.' % _cells_text(cells('not_decided'), per, grid),
         '- **Every fit misses and the blank does no better**: %s.' % _cells_text(cells('no_help'), per, grid)]
    if a['counts']['no_fit']:
        L.append('- **Every fit without a blank misses, no fit with one**: %s.'
                 % _cells_text(cells('no_fit'), per, grid))
    ref, out = by_method(a['refused']), by_method(a['left_out'])
    L.append('- **Refusals** (a method gave no number at a scored point; counted as a miss)%s'
             % (', by method:' if ref else ': none.'))
    L += ['    - %s: %s.' % (_method(m), _cells_text(ref[m], per, grid)) for m in sorted(ref)]
    L.append('- **Left out at the cap of repeats** (still not decided at %s repeats; out of their group\'s verdict)%s'
             % (_n(MAX_REPLICATES), ', by method:' if out else ': none.'))
    L += ['    - %s: %s.' % (_method(m), _cells_text(out[m], per, grid)) for m in sorted(out)]
    if a['z'] is not None:
        L.append('- **Scored points**: at %s photons at the curve\'s peak, the scored points of a curve hold %s '
                 'photons and more.' % (_n(a['z']), _n(a['z'] * WEAKEST_SCORED)))
    return L


def _exceptions(ps, grid):
    out = []
    for p in ps:
        bits = [(k, p[key]) for k, key in (('blank needed', 'blank_meets'), ('blank needed, and more counts',
                                                                           'blank_more'),
                                           ('not decided', 'not_decided'), ('the blank does no better', 'no_help'),
                                           ('no fit with a blank', 'no_fit')) if p[key]]
        if bits:
            out.append('%s (%s)' % (p['family'], '; '.join('%s at %s' % (k, _span(v, grid)) for k, v in bits)))
    return out


def _elsewhere(a, grid):
    """Where no blank is needed: the lines below X (and above Y), the cells a fit without a blank meets there,
    the exceptions by name."""
    per = a['per_energy']
    if a['low'] is None:
        parts = [('At every line', per)]
    else:
        parts = [('Below %.2f keV (%s, the lowest line needing a blank)' % (a['low'], a['per_energy'][
            [p['energy_kev'] for p in per].index(a['low'])]['family']), [p for p in per if p['energy_kev'] < a['low']]),
                 ('Above %.2f keV' % a['high'], [p for p in per if p['energy_kev'] > a['high']])]
    say = ['**Where no blank is needed.**']
    for lead, ps in parts:
        if not ps:
            continue
        n = sum(len(p[k]) for p in ps for k in ('blank_meets', 'blank_more', 'no_help', 'not_decided', 'meets',
                                                 'no_fit'))
        m = sum(len(p['meets']) for p in ps)
        ex = _exceptions(ps, grid)
        most = ('at every signal tried' if m == n else 'at most signals' if m > n / 2 else
                'at some signals' if m else 'at no signal tried')
        who = 'the %d lines meet' % len(ps) if len(ps) > 1 else 'the one line meets'
        say.append('%s, %s the target without a blank %s: a fit without one meets in %d of %s %d cells.'
                   % (lead, who, most, m, 'their' if len(ps) > 1 else 'its', n))
        if ex:
            say.append('The exceptions: %s.' % '; '.join(ex))
    if a['gaps']:
        say.append('Between %.2f and %.2f keV, %s are not shown to need a blank (per line in the tables below).'
                   % (a['low'], a['high'], ', '.join(p['family'] for p in a['gaps'])))
    return ' '.join(say)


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
        L.append('### %g %% target' % (100 * t))
        L.append('')
        L += ans[t]['block']
        L.append('')
    L.append('### How each number is found')
    L.append('')
    L.append('**X** and **Y** are the lowest and highest line energies at which, at '
             'some signal tried, every fit without a blank misses the target while the fit with a blank meets it or '
             'does surely better (its upper bound below their lower bounds); **Z** is the highest signal tried at '
             'which that still happens at any of those energies (per line in the tables below). **The target is on '
             'the systematic error**: the worst |bias| over the scored points after one free scale, the counting '
             'noise not included. **For a method without a blank, its systematic error is its noise-free fit\'s**: '
             'the method fitted to the expected counts; it meets the target where that is at most the target and '
             'misses where it is above, whatever the number of repeats. The repeats give the noise as context (one '
             'repeat\'s SD per point) and check the noise-free fit: where their mean bias differs from it at a scored '
             'point by more than its bound (q standard errors: Student\'s t of that point\'s repeats, Bonferroni over '
             'the scored points, a 5 %% chance together; q = 3.2 for 20 points and 40 repeats), the cell is decided '
             'by the repeats\' bounds instead ("misses": the worst point\'s bias above the target by more than its '
             'bound; "meets", below it by more than that; else **not decided**). Both use one free scale, weighted '
             'by the design\'s predicted variance of each point. **Decided by their repeats only**: the Bayesian '
             'sampler (its estimate on the expected counts is one chain\'s posterior median, with the chain\'s own '
             'Monte Carlo error) and **the fits with a blank** (the template fit, Sherpa\'s W): given the exact '
             'blank, their noise-free fit removes the very error a measured blank brings, its own counting noise '
             'passing through the nonlinear fit, so they get no noise-free fit at all. Their repeats are scaled per '
             'curve so that q SE < 1 %% / 3 at the weakest scored point, from the predicted SD with the blank\'s own '
             'variance for a fit with one (n goes as 1 / signal where the line outweighs the scatter), up to %d. A '
             'method still not decided at that cap is **left out** of its group\'s verdict, which is made on the '
             'methods that can be decided, and is named in the answer; one whose bounds decide at the cap stays in. '
             'A scored point without a number in half the repeats or more is a **refusal**, counted as a miss and '
             'named in the answer. Every cell is decided on the same methods, those that run on both kinds of line '
             '(%s); PyMca runs on tabulated lines only, so it is shown apart (its own table below) and is in no '
             'verdict. Where every fit misses and the blank does no better, the miss is not the scatter\'s (too few '
             'counts, or the blank\'s own noise) and those cells are left out of X, Y and Z. "No blank needed" is '
             'said only where a fit without a blank meets the target; every undecided cell is named in the answer. '
             'The signals tried are %s photons at the curve\'s peak; a boundary lies between two of them, not at '
             'one. Repeats per curve: %s (the fewest of its methods).'
             % (MAX_REPLICATES, ', '.join('`%s`' % m for m in methods if in_verdict(m)),
                ', '.join(_n(s) for s in signals), ', '.join(str(r) for r in reps) or 'none'))
    L.append('')
    for t in TARGETS:
        a = ans[t]
        tag = '%g%%' % (100 * t)
        L.append('### %s target: per line' % tag)
        L.append('')
        L.append('Signals in photons at the curve\'s peak. "Blank needed": every fit without a blank misses; the '
                 'blank fit meets, or does surely better but needs more counts too ("and more counts"). '
                 + design_note(t))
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
        clear = [p for p in a['gaps'] if p['meets'] and not (p['not_decided'] or p['no_help'])]
        rest = [p for p in a['gaps'] if p not in clear]
        if clear:
            L.append('Between X and Y, at every signal tried a fit without a blank meets the target (no blank '
                     'needed) for: %s.' % ', '.join('%s (%.2f keV)' % (p['family'], p['energy_kev']) for p in clear))
            L.append('')
        if rest:
            L.append('Between X and Y, these lines are not shown to need a blank, but not every cell is "no blank '
                     'needed": %s.' % '; '.join(
                         '%s (%.2f keV): not decided at %s, every fit misses at %s, no blank needed at %s'
                         % (p['family'], p['energy_kev'], js(p['not_decided']), js(p['no_help']), js(p['meets']))
                         for p in rest))
            L.append('')
    L += WHAT_FOLLOWS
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
    apart = [m for m in methods if not in_verdict(m)]
    for m in apart:
        L.append('**`%s` on its own** (tabulated lines only; in no verdict above, since it does not run on the '
                 'Gaussian lines): **.** meets, **x** misses or fails, **?** not decided; "1 %% / 0.5 %% / 2 %%".' % m)
        L.append('')
        L.append('| line | keV | ' + ' | '.join(_n(s) for s in signals) + ' |')
        L.append('|---|---|' + '---|' * len(signals))
        sym = {'meets': '.', 'misses': 'x', 'fails': 'x', 'not decided': '?', 'not run': '-'}
        for e, fam, kind in energies:
            if kind != 'element':
                continue
            cells_ = []
            for s in signals:
                r = next((x for x in rows if x['family'] == fam and x['signal'] == s), None)
                cells_.append('' if r is None or ('%s 1%%' % m) not in r else ' / '.join(
                    sym.get(r['%s %g%%' % (m, 100 * t)], '?') for t in (0.01, 0.005, 0.02)))
            L.append('| %s | %.3f | %s |' % (fam, e, ' | '.join(cells_)))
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
    L.append('"Scatter in the box" is everything expected in the box but the line\'s family (every part of the '
             'family is taken off: its photopeaks, its escapes, its tail and shelf), so it is the excitation scatter '
             'alone and does not change with the signal; the line\'s photons (its photopeaks) scale with it.')
    L.append('')
    L.append('**What each method was told** (`xrf_tune.run_method`, the bench\'s ids): the line\'s family and '
             'energy, the detector\'s resolution, the calibration. Without a measured blank: %s. With one: %s, '
             'given a clean-water Qz sweep, an independent draw of the same scatter at every point with no line '
             'and one spectrum\'s exposure (`xrf_template_source`), one sweep per repeat. The noise-free fit of each '
             'method without a blank is told the expected counts as the data; a fit with a blank gets no noise-free '
             'fit (an exact blank is not what a measurement has). '
             'PyMca is not run on a Gaussian line (it fits elements from its own tables), so it is in no verdict '
             'and is shown apart. Methods in this run: %s.'
             % (', '.join('`%s`' % m for m in NO_BLANK), ', '.join('`%s`' % m for m in WITH_BLANK),
                ', '.join('`%s`' % m for m in methods)))
    L.append('')
    L.append('**How each number is scored.** Per point, estimate / truth, its mean over the repeats and the standard '
             'error of that mean; one free scale (their weighted mean over the scored points: the points holding at '
             'least %d %% of the peak\'s photons, 20 of 23), so a constant bias and the calibration drop out; the '
             'bias of each point after it (the scale weighted by the design\'s predicted variance of each point, '
             'line² / (line + scatter) in the box, so it depends on no draw); each point\'s SE carries the free scale\'s own variance and its covariance '
             'with the point (first order). The worst point is the largest |bias|; its bounds are '
             'max(|bias| - q SE) and max(|bias| + q SE) over the points (q per point, from its own number of values '
             '- 1). The noise-free fit is scored the same way, with the same weights. Against a '
             'target, as above: by the noise-free worst point where it decides, else meets if the upper bound is at '
             'most the target, misses if the lower bound is above it, else not decided. A '
             'curve with a scored point without a number in half its repeats fails (a miss). A group (with or '
             'without a blank) meets if any of its methods meets, misses if every one misses or fails, on the methods '
             'that can be decided (one still not decided at the cap of repeats is left out and named). The '
             'chi-squared of the shape, Σ (bias / SE)² / '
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
    L.append('Per method: the noise-free worst point (**nf**, marked * where it decides the cell), then the repeats\' '
             'worst point after the free scale and its bounds; in `%s` beside this page, with the verdicts per '
             'target.' % TABLE)
    L.append('')
    L.append('| line | signal | ' + ' | '.join('`%s`' % m for m in methods) + ' |')
    L.append('|---|---|' + '---|' * len(methods))
    for r in rows:
        vals = []
        for m in methods:
            w = r.get('%s worst' % m)
            nf = r.get('%s noise-free' % m)
            pre = '' if nf is None else 'nf %s%s; ' % (_pc(nf), '*' if r.get('%s decided by' % m) == 'noise-free'
                                                       else '')
            if isinstance(w, float):
                vals.append('%s%s (%s-%s)' % (pre, _pc(w), _pc(max(0.0, r['%s lower' % m])), _pc(r['%s upper' % m])))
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
    ap.add_argument('--max-replicates', type=int, default=MAX_REPLICATES,
                    help='the most repeats of a method decided by its repeats (the Bayesian fit), per curve')
    ap.add_argument('--chunk', type=int, default=10, help='repeats per task')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--part', default='main', help='the name of this run\'s files in the run folder')
    a = ap.parse_args(argv)
    if a.render:
        rows, ans = render(a.render, a.page)
        for t in TARGETS:
            print('\n'.join(ans[t]['block']) + '\n')
        return
    if not a.out:
        ap.error('--out or --render')
    run(a)


if __name__ == '__main__':
    main()
