"""XRF burn test: a line that changes over time, and how well each method finds its rate (fitbench phase 5,
task 1; ``docs/superpowers/plans/2026-11-30-fitbench-phase5-types.md``).

    python tests/tools/xrf_trend.py --out OUT [--bench synthetic|blanks] [--methods p1,p1p3,...]
        [--replicates 50] [--jobs J] [--points 10] [--conditions a,b] [--blanks E10-k,...]

Run from the repository root. The reader's own methods run in any environment with numpy and scipy; the other
libraries need the shootout's environment (``docs/studies/xrf_shootout/README.md``), and a method whose package
is missing is skipped and said so. Every method goes through ``xrf_tune.run_method``, so every id of the grid
works (the reader's ``p1p3``, ``template:win=2/series=1``, ``bayes:win=2/series=1/width=detector``, ...). The
series change only the spectra, never the fit: each method is told what it is told on the shootout's benches.

**The series.** A ``TrendCond`` is a series of ``points`` spectra in time order, t = 0, 1, ..., points - 1 (one
step a spectrum). The line's photons follow N(t) = N0 exp(-t / tau), N0 and tau stated; the excitation scatter
stays the same along the series. The true rate is 1 / tau per step.

- **synthetic bench** (``--bench synthetic``): the shootout's conditions ``smooth``, ``hard`` and ``counts_300``
  (``xrf_shootout.conditions``), with tau equal to the series length and to 3 x it (names ``smooth|tau1x``,
  ``smooth|tau3x``, ...). Each point is the condition's own spectrum maker with the target line scaled to N(t)
  (``XCond.spectrum(scale_line=N(t) / N_cond)``; N0 is the condition's own line photons), drawn as Poisson
  counts. The methods are told the shootout's condition itself, unchanged, so a template fit's measured blank is
  the shootout's for that condition (an independent draw of its scatter alone, ``xrf_template_source``). The
  shootout has no ``counts_300``: it is ``counts_1000``'s spectrum (a clean Zn line on a flat 1 count a channel)
  with N0 = 300, which is the same spectrum maker (``SYNTHETIC``).
- **real-blanks bench** (``--bench blanks``): each of ``xrf_blanks``' ten clean blanks with each of its lines
  (``xrf_blanks.TARGETS``), thinned to ``BACKGROUND`` (1000) counts in the line's box, N0 = ``N0_RATIO`` (3) x
  those counts, the same two tau (names ``E10-k|Zn K|1000|3|tau1x``, ...). Each time point is a fresh thinning
  of the blank (``xrf_blanks.BlankCond``'s: a binomial draw with its p) plus the line's Poisson counts at N(t),
  with the detector measured on that blank. Two thinnings of one blank share a fraction p of their counts, so
  the background of the points of a series is slightly correlated, as it is between the replicates of
  ``xrf_blanks``. The methods are told ``BlankCond.cond`` (its blank id and thinning, so a template fit's blank
  is the partner blank thinned to the data's exposure, as on ``xrf_blanks``).

**The seeds** (the committed rules, with a stream of the tool's own): replicate ``rep`` of the trend condition
with index ``ti`` (its place in the full design of its bench, ``trend_index``, so a run of a few conditions
draws the same series as the full run) is drawn from ``default_rng([SEED, TREND_OFFSET + ti, rep])``, the
points in time order. SEED is ``xrf_shootout.SEED`` on the synthetic bench and ``xrf_blanks.SEED`` on the
blanks (both 20261125 as committed); ``TREND_OFFSET`` is 2 000 000, past the shootout's condition indices
(``[SEED, ci, rep]``), the XFNTR series' seed (20261126) and the measured blank's ``TEMPLATE_OFFSET``
(1 000 000 + ci; on the blanks ``[SEED, TEMPLATE_OFFSET, tag, rep]``) and the blanks' own ``[SEED, 13, ci,
rep]``, so a trend series is never one of their draws. Each series is fitted inside
``xrf_template_source.replicate(rep)``, so a template fit or Sherpa gets replicate ``rep``'s measured blank.

**The scorer** (``score``), per series: estimate = A exp(-r t) fitted by nonlinear weighted least squares, the
weights 1 / error^2 from each point's stated error (Levenberg-Marquardt steps from the start that a fit of
ln(estimate) against t gives; ``fit_exponential``, which gives no fit unless its convergence test is met). A
point fails only where it has no number, and is left out and counted; an estimate <= 0 is kept (cutting it would
bias the rate). A series whose points do not all state a finite, positive error (PyXRF's and Larch's plain ids
state none) is fitted by the same nonlinear fit with equal weights: it gives a rate, so a bias and a precision,
its SE from the residuals (sum res^2 / (n - 2)); it gives no pull, and ``unweighted_series`` counts such series.
A series with fewer than 3 points left, or whose fit does not converge, has no rate (a failed series). The rate
is r (a decay is positive); a weighted series' stated SE is from the fit's covariance, the stated errors alone
(not scaled by the misfit, whose chi^2 / dof is reported apart). Why not the log fit itself: its weights
(estimate / error)^2 use the noisy estimate, so a point drawn low weighs less, and the rate comes out low even for
an unbiased estimate with exact errors (-5.9 % on ``hard|tau1x``'s counts, growing with the noise). The nonlinear
fit's weights do not depend on the estimate where the stated error does not; where the error is itself drawn
from the data, it does: with the error √(observed counts), a point drawn low weighs more, and the rate comes out
high (measured: +4.4 % +- 0.6 % at N0 = 30, tau = the series length, no background, on 2000 series; +0.5 % at
N0 = 300). The rate needs no calibration on the clean twin: a constant scale k of the estimates
(and of their errors) only scales A. **The straight line in t**, a model-free check: the
estimates against t by weighted least squares (the same weights, 1 / error^2, or equal ones), its slope compared
with the slope of the same weighted line through the exponential fit's own curve at the same t.

Outputs, in ``--out``: ``trend_scores.csv`` (one row per condition x method, ``COLUMNS``), ``conditions.csv``
and ``log.txt`` (with each method's seconds a spectrum). Nothing else is written. All synthetic lines; the
blanks are the committed public ones.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))

import xrf_shootout as xs                   # noqa: E402
import xrf_tune as xt                       # noqa: E402  (sets xs.run_method to the grid's)
import xrf_template_source as ts            # noqa: E402
from synthetic import mca_more as mm        # noqa: E402

TREND_OFFSET = 2000000
# name: (the shootout's condition the methods are told, N0 or None for that condition's own line photons). The
# shootout has no counts_300; counts_1000's spectrum (a clean Zn line on a flat 1 count a channel) with N0 = 300
# is it: the fits never read a condition's line photons, and its measured blank (the flat count) is the same
SYNTHETIC = {'smooth': ('smooth', None), 'hard': ('hard', None), 'counts_300': ('counts_1000', 300.0)}
SYNTHETIC_DESCRIBE = {'counts_300': "clean Zn line on a flat 1 count a channel (counts_1000's spectrum)"}
TAU_FACTORS = (1, 3)                        # tau in series lengths
POINTS = 10                                 # the shootout's series length
BACKGROUND = 1000                           # the blanks: thinned counts in the line's box
N0_RATIO = 3.0                              # the blanks: N0 / those counts
DEFAULT_METHODS = ('window', 'p1', 'p1p3', 'p1p2p3')
MIN_POINTS = 3
COLUMNS = ('condition', 'bench', 'method', 'points', 'tau', 'rate_true', 'n_series', 'failed_points',
           'failed_series', 'unweighted_series', 'rate_bias', 'rate_bias_se', 'rate_sd', 'n_pull',
           'rate_pull_mean', 'rate_pull_sd', 'chi2_dof_median', 'line_sign_agree', 'line_ratio_median')


@dataclass
class TrendCond:
    """A series of ``points`` spectra in time order, the line's photons N0 exp(-t / tau). ``cond``: what the
    methods are told (the shootout's condition, or the blank's); ``blank``: the ``xrf_blanks.BlankCond`` whose
    thinnings are the background (the blanks bench), else None; ``n_cond``: the line photons ``cond``'s own
    spectrum holds (its scale 1)."""
    describe: str
    bench: str
    cond: xs.XCond
    n0: float
    tau: float
    points: int = POINTS
    blank: object = None
    n_cond: float = None

    @property
    def times(self):
        return np.arange(self.points, dtype=float)

    def photons(self):
        """N(t) at each point."""
        return self.n0 * np.exp(-self.times / self.tau)

    @property
    def rate(self):
        return 1.0 / self.tau

    def spectra(self):
        """The expected spectrum of each point: the condition's own maker, its line scaled to N(t)."""
        return [self.cond.spectrum(scale_line=n / self.n_cond) for n in self.photons()]

    def draw(self, spectra, rng):
        """One series of counts, the points in time order."""
        out = []
        for s in spectra:
            if self.blank is None:
                out.append(s.draw(rng))
            else:
                b = self.blank
                thin = rng.binomial(b.blank['counts'].astype(np.int64), b.p).astype(float)
                out.append(thin + rng.poisson(s.expected))
        return out


def synthetic_cond(name, tau_factor, points=POINTS, n0=None, describe=None):
    """The trend of the shootout's condition ``name``: N0 its line's photons (or ``n0``), tau = tau_factor x
    points."""
    c = xs.conditions()[name]
    n_cond = float(c.lines[c.target])
    n0 = n_cond if n0 is None else float(n0)
    return TrendCond('%s, N0 %g, tau %g x the series' % (describe or c.describe, n0, tau_factor), 'synthetic', c,
                     n0, tau_factor * points, points, None, n_cond)


def synthetic_design(points=POINTS):
    return {'%s|tau%dx' % (n, f): synthetic_cond(base, f, points, n0, SYNTHETIC_DESCRIBE.get(n))
            for n, (base, n0) in SYNTHETIC.items() for f in TAU_FACTORS}


def blanks_design(points=POINTS, blanks=None):
    """Every clean blank x its lines, ``BACKGROUND`` box counts, N0 = ``N0_RATIO`` x them, each tau."""
    import xrf_blanks as xb
    out = {}
    for bid in (blanks or xb.CLEAN):
        b = xb.load_blank(os.path.join(xb.BLANKS, bid + '.csv'))
        for t in xb.TARGETS[b['beam']]:
            bc = xb.BlankCond(b, t, BACKGROUND, N0_RATIO)
            for f in TAU_FACTORS:
                name = '%s|%s|%d|%g|tau%dx' % (bid, t, BACKGROUND, N0_RATIO, f)
                out[name] = TrendCond('%s on blank %s, N0 %g, tau %g x the series' % (t, bid, bc.photons, f),
                                      'blanks', bc.cond, bc.photons, f * points, points, bc, bc.photons)
    return out


def design(bench, points=POINTS):
    return synthetic_design(points) if bench == 'synthetic' else blanks_design(points)


_NAMES = {}


def trend_index(name, bench):
    """The condition's place in the full design of its bench: its seed (the names do not depend on points)."""
    if bench not in _NAMES:
        _NAMES[bench] = list(design(bench))
    return _NAMES[bench].index(name)


def seed(bench):
    if bench == 'synthetic':
        return xs.SEED
    import xrf_blanks as xb
    return xb.SEED


def run_trend(args):
    """``reps`` series of one trend condition. Rows (name, rep, point, method, estimate, error, seconds a
    spectrum)."""
    xs._quiet()
    name, tc, methods, reps, ti = args
    spectra = tc.spectra()
    rows = []
    for rep in reps:
        rng = np.random.default_rng([seed(tc.bench), TREND_OFFSET + ti, rep])
        counts = tc.draw(spectra, rng)
        # a recommender among the methods: its log's condition and replicate, and each method it runs calibrated
        with ts.replicate(rep), xt.recommend_context(name, tc.cond, rep, methods):
            for m in methods:
                t0 = time.time()
                try:
                    r = xt.run_method(m, tc.cond, spectra, counts)
                except Exception:
                    r = [None] * tc.points
                dt = (time.time() - t0) / tc.points
                for k, v in enumerate(r):
                    rows.append((name, rep, k, m, None if v is None else v[0], None if v is None else v[1], dt))
    return rows


# ---- the scorer -----------------------------------------------------------------------------------------------

def _wls(t, y, w):
    """y = a + b t by least squares with weights w (1 / sigma^2): (a, b, covariance from the weights alone,
    chi^2 / dof)."""
    X = np.column_stack([np.ones_like(t), t])
    A = X.T @ (X * w[:, None])
    cov = np.linalg.inv(A)
    beta = cov @ (X.T @ (w * y))
    res = y - X @ beta
    dof = max(len(t) - 2, 1)
    return beta[0], beta[1], cov, float(np.sum(w * res ** 2) / dof)


def _start(t, e, s):
    """A start for the exponential's fit: ln(estimate) against t by least squares, weighted (e / s)^2, over the
    points with an estimate > 0 (at least 2 of them); else a flat line at the weighted mean."""
    pos = e > 0
    if pos.sum() >= 2 and len(np.unique(t[pos])) >= 2:
        a, b = _wls(t[pos], np.log(e[pos]), (e[pos] / s[pos]) ** 2)[:2]
        return math.exp(a), -b
    w = 1.0 / s ** 2
    return float(np.sum(w * e) / np.sum(w)), 0.0


def fit_exponential(t, e, s, iterations=100):
    """est = A exp(-r t) by nonlinear least squares with weights 1 / s^2 (Levenberg-Marquardt steps from the
    log-fit start, ``_start``): (A, r, covariance of (A, r) from the weights alone, unscaled by the misfit,
    chi^2 / dof), or None unless the convergence test was met (chi^2 and every parameter steady to 1e-12 and
    1e-10 relative) within ``iterations`` steps and the fit is finite. The trial steps may overflow (a rate far
    off sends exp(-r t) to inf): such a step is refused, and numpy's warnings for it are silenced."""
    w = 1.0 / s ** 2
    p = np.array(_start(t, e, s), float)

    def resid(p):
        return e - p[0] * np.exp(-p[1] * t)

    def jac(p):
        x = np.exp(-p[1] * t)
        return np.column_stack([x, -p[0] * t * x])
    converged = False
    with np.errstate(over='ignore', invalid='ignore'):
        chi = float(np.sum(w * resid(p) ** 2))
        lam = 1e-3
        for _ in range(iterations):
            J = jac(p)
            A = J.T @ (J * w[:, None])
            g = J.T @ (w * resid(p))
            step = None
            for _ in range(30):
                try:
                    step = np.linalg.solve(A + lam * np.diag(np.diag(A)), g)
                except np.linalg.LinAlgError:
                    step = None
                    break
                q = p + step
                cq = float(np.sum(w * resid(q) ** 2)) if np.all(np.isfinite(q)) else math.inf
                if cq <= chi:
                    break
                lam *= 10.0
            else:
                step = None
            if step is None or not math.isfinite(cq):
                break
            done = abs(chi - cq) <= 1e-12 * max(chi, 1e-300) and np.all(np.abs(step) <= 1e-10 * (np.abs(p) + 1e-12))
            p, chi, lam = q, cq, max(lam / 10.0, 1e-12)
            if done:
                converged = True
                break
        if not converged:
            return None
        J = jac(p)
        try:
            cov = np.linalg.inv(J.T @ (J * w[:, None]))
        except np.linalg.LinAlgError:
            return None
    if not (np.all(np.isfinite(p)) and np.all(np.isfinite(cov)) and cov[1, 1] > 0):
        return None
    return float(p[0]), float(p[1]), cov, chi / max(len(t) - 2, 1)


def fit_series(t, est, err):
    """One series: dict(used, failed, weighted, rate, se, chi2_dof, line_slope, exp_line_slope), or dict(used,
    failed) alone where fewer than MIN_POINTS points have a number or the fit does not converge. A point is used
    where it has a finite estimate (of any sign: no cut at 0, which would bias the rate); else it failed. The rate
    is r of est = A exp(-r t) fitted by nonlinear least squares (``fit_exponential``).

    - Where every used point has a finite, positive stated error (``weighted`` True): weights 1 / error^2, and
      ``se`` from the fit's covariance, the stated errors alone; ``chi2_dof`` the misfit.
    - Else (``weighted`` False: the method states no error, or not at every point): the same fit with equal
      weights, and ``se`` from the residuals (the covariance scaled by their mean square, sum res^2 / (n - 2));
      ``chi2_dof`` None, since there is no stated error to judge the misfit by. Such a series gives a bias and a
      precision but no pull."""
    t = np.asarray(t, float)
    e = np.array([np.nan if v is None else v for v in est], float)
    s = np.array([np.nan if v is None else v for v in err], float)
    ok = np.isfinite(e)
    failed = int(len(e) - ok.sum())
    if ok.sum() < MIN_POINTS:
        return dict(used=int(ok.sum()), failed=failed)
    t, e, s = t[ok], e[ok], s[ok]
    weighted = bool(np.all(np.isfinite(s) & (s > 0)))
    if not weighted:
        s = np.ones_like(e)
    got = fit_exponential(t, e, s)
    if got is None:
        return dict(used=int(ok.sum()), failed=failed)
    amp, rate, cov, chi2 = got
    var = cov[1, 1] if weighted else cov[1, 1] * chi2      # unweighted: chi2 / dof is the residuals' mean square
    if not (math.isfinite(var) and var >= 0):
        return dict(used=int(ok.sum()), failed=failed)
    w_lin = 1.0 / s ** 2
    lin = _wls(t, e, w_lin)[1]
    curve = amp * np.exp(-rate * t)
    exp_lin = _wls(t, curve, w_lin)[1]
    return dict(used=int(ok.sum()), failed=failed, weighted=weighted, rate=rate, se=math.sqrt(var),
                chi2_dof=chi2 if weighted else None, line_slope=lin, exp_line_slope=exp_lin)


def score(rows, conds, methods):
    """One row per condition x method (``COLUMNS``; what cannot be said is blank). ``rate_bias``: the mean over
    series of fitted rate / true rate - 1, ``rate_sd`` its SD over series (every series fitted, weighted or
    not); ``unweighted_series``: how many of them were fitted with equal weights (``fit_series``: no stated
    error at every point); ``rate_pull_*``: (fitted - true) / stated SE over the weighted series only (an
    unweighted series' SE is from its residuals, not a stated error), ``n_pull`` of them; ``line_sign_agree``: the fraction of series where the straight line's
    slope has the exponential's sign; ``line_ratio_median``: the median of the straight line's slope over the
    slope of the same line through the exponential fit."""
    by = {}
    for name, rep, k, m, est, err, _ in rows:
        by.setdefault((name, m), {}).setdefault(rep, {})[k] = (est, err)
    out = []
    for name, tc in conds.items():
        for m in methods:
            series = by.get((name, m))
            if not series:
                continue
            r = dict.fromkeys(COLUMNS)
            r.update(condition=name, bench=tc.bench, method=m, points=tc.points, tau=float(tc.tau),
                     rate_true=tc.rate, n_series=len(series))
            fits = []
            for rep in sorted(series):
                pts = series[rep]
                est = [pts.get(k, (None, None))[0] for k in range(tc.points)]
                err = [pts.get(k, (None, None))[1] for k in range(tc.points)]
                fits.append(fit_series(tc.times, est, err))
            good = [f for f in fits if 'rate' in f]
            r.update(failed_points=sum(f['failed'] for f in fits), failed_series=len(fits) - len(good),
                     unweighted_series=sum(not f['weighted'] for f in good))
            if len(good) >= 2:
                rel = np.array([f['rate'] for f in good]) / tc.rate - 1
                r.update(rate_bias=float(rel.mean()), rate_bias_se=float(rel.std(ddof=1) / math.sqrt(len(rel))),
                         rate_sd=float(rel.std(ddof=1)))
                sign = [np.sign(f['line_slope']) == np.sign(f['exp_line_slope']) for f in good]
                ratio = [f['line_slope'] / f['exp_line_slope'] for f in good if f['exp_line_slope'] != 0]
                r.update(line_sign_agree=float(np.mean(sign)),
                         line_ratio_median=float(np.median(ratio)) if ratio else None)
                wt = [f for f in good if f['weighted']]
                r['n_pull'] = len(wt)
                if len(wt) >= 2:
                    pull = np.array([(f['rate'] - tc.rate) / f['se'] for f in wt])
                    r.update(rate_pull_mean=float(pull.mean()), rate_pull_sd=float(pull.std(ddof=1)),
                             chi2_dof_median=float(np.median([f['chi2_dof'] for f in wt])))
            out.append(r)
    return out


# ---- the command line -----------------------------------------------------------------------------------------

def _condition_rows(conds):
    out = []
    for n, tc in conds.items():
        c = tc.cond
        r = dict(condition=n, bench=tc.bench, describe=tc.describe, target=c.target, line_kev=c.line,
                 fwhm_kev=c.fwhm, beam_kev=c.beam.energy, points=tc.points, n0=tc.n0, tau=float(tc.tau),
                 rate_true=tc.rate, n_last=float(tc.photons()[-1]), blank='', background='', p='',
                 seed_index=TREND_OFFSET + trend_index(n, tc.bench))
        if tc.blank is not None:
            r.update(blank=tc.blank.blank['id'], background=tc.blank.background, p=tc.blank.p)
        out.append(r)
    return out


def _wanted(name, want):
    return name in want or name.split('|')[0] in want


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--bench', default='synthetic', choices=('synthetic', 'blanks'))
    ap.add_argument('--methods', default=','.join(DEFAULT_METHODS),
                    help="comma-separated ids of the grid (xrf_tune.run_method), e.g. p1p3,template:win=2/series=1")
    ap.add_argument('--replicates', type=int, default=50, help='series per condition')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--points', type=int, default=POINTS, help='spectra per series (tau scales with it)')
    ap.add_argument('--conditions', default=None,
                    help='comma-separated names, or their first field (smooth, E10-k): default all')
    ap.add_argument('--blanks', default=None, help='blanks bench: comma-separated blank ids (default: the ten clean)')
    ap.add_argument('--chunk', type=int, default=5, help='series per task')
    a = ap.parse_args(argv)
    if a.blanks and a.bench != 'blanks':
        ap.error('--blanks is for the blanks bench only (--bench blanks)')
    if a.points < MIN_POINTS:
        ap.error('--points must be at least %d' % MIN_POINTS)
    os.makedirs(a.out, exist_ok=True)
    methods, notes = xt.available(a.methods.split(','))
    conds = design(a.bench, a.points)
    if a.blanks:
        want = set(a.blanks.split(','))
        conds = {k: v for k, v in conds.items() if k.split('|')[0] in want}
    if a.conditions:
        want = set(a.conditions.split(','))
        conds = {k: v for k, v in conds.items() if _wanted(k, want)}
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_trend %s: bench %s, %d conditions, methods %s, %d series of %d points, %d jobs'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), a.bench, len(conds), ','.join(methods), a.replicates, a.points,
           a.jobs))
    for n in notes:
        say(n)
    t0 = time.time()
    rows = []
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = []
        for name, tc in conds.items():
            ti = trend_index(name, a.bench)
            for start in range(0, a.replicates, a.chunk):
                futs.append(ex.submit(run_trend, (name, tc, methods,
                                                  range(start, min(start + a.chunk, a.replicates)), ti)))
        done = 0
        for f in as_completed(futs):
            rows += f.result()
            done += 1
            if done % max(1, len(futs) // 20) == 0:
                say('%d/%d tasks, %.0f s' % (done, len(futs), time.time() - t0))
    order = {n: i for i, n in enumerate(conds)}
    mi = {m: i for i, m in enumerate(methods)}
    rows.sort(key=lambda r: (order[r[0]], r[1], mi[r[3]], r[2]))
    for m in methods:
        dts = [r[6] for r in rows if r[3] == m]
        if dts:
            say('%s: %.3g s a spectrum' % (m, float(np.mean(dts))))
    xs.write_csv(os.path.join(a.out, 'conditions.csv'), _condition_rows(conds))
    xs.write_csv(os.path.join(a.out, 'trend_scores.csv'), score(rows, conds, methods))
    say('done in %.0f s' % (time.time() - t0))
    log.close()


if __name__ == '__main__':
    main()
