"""XFNTR calibration and the surface excess (fitbench design studies, task 3; #276): how long to count the bulk
calibration curve, which pairing of spectrum-fit methods gives the best surface excess with honest errors, and the
surface excess's detection limit per method.

    python tests/tools/xrf_surface_excess.py --out OUT [--series xfntr_hard] [--methods a,b]
        [--replicates 200] [--gammas 0,1,2,3,4,6,8,10,15,20,25,30,40,50] [--factors 0.25,0.5,1,2,4] [--bulk-photons 1000] [--jobs J]
    python tests/tools/xrf_surface_excess.py --render OUT [--page PAGE] [--csv CSV]

Run from the repository root, in the shootout's environment for the libraries (the reader's own methods need only
numpy and scipy). Every spectrum is fitted through ``xrf_tune.run_method``, so every grid id works (``p1p3``,
``bayes:win=2/series=1``, ``pymca:tails=0/bg=s30/series=1``, ...). ``--render`` needs only numpy: it reads a run's
folder and writes the page (default ``docs/studies/fitbench/design/surface_excess.md``) and its small CSV (default
``docs/studies/fitbench/design/surface_excess.csv``).

**The model** (``synthetic.xfntr``, whose docstring has the physics): the line's yield per incident photon at Qz is

    Y(Qz) = |T(Qz)|^2 * (Gamma + c * Lambda(Qz)),

|T|^2 the field at the surface, Lambda the penetration depth of the intensity (no escape attenuation, the detector
sees the whole footprint: ``synthetic.xfntr``'s defaults, as the shootout's XFNTR series). Two shapes, known to the
analyst from the subphase's density and absorption: the surface term S(Qz) = |T|^2 and the bulk term B(Qz) =
|T|^2 * Lambda (in Angstrom). **Gamma, the surface excess, is stated in units of c x Angstrom**: Gamma / c is the
depth of bulk solution that holds as many ions per unit area as the surface excess (the module's "per Angstrom^2"
and "per Angstrom" in one unit). In ions per Angstrom^2 it is (Gamma / c in Angstrom) x c in ions per Angstrom^3; for c in
mol/L, x 6.022e-4 x c. Example: Gamma = 10 c Angstrom at 1 M is 6.0e-3 ions per Angstrom^2, one ion per 166 Angstrom^2;
at 1 mM it is 6.0e-6, one per 1.7e5 Angstrom^2.

**The curves.** On the Qz points of one of the shootout's XFNTR series (``xrf_shootout.series_conditions``; its
condition fixes the element, detector and scatter), the line's expected photons at point i are

    sample:       n_i = A * (Gamma * S_i + c * B_i),         counted for the sample's time (t = 1)
    calibration:  n_i = f * A * c * B_i,                     the same subphase, no surface excess, f x as long

with c = 1 in both and A set so that the bulk alone gives ``--bulk-photons`` (1000) at Qz = REF_QZ (0.020 1/A, the
last point below the critical edge). The excitation scatter at each point is the series' own (its elastic x
B / max B + its floor), x f for the calibration, as is the flat background; each spectrum is a Poisson draw.

**What each method is told:** the spectra and the condition (element, detector, beam), as on the bench. Its line
photons per point are divided by its k from the clean twin (``xrf_shootout.calibrate``), so that methods counting
different things are on one scale; for a pairing of one method with itself, k cancels exactly. **What the yield fit
is told:** the Qz points, the shapes S and B, c = 1 in both curves and f; never A or Gamma.

**The fit of Gamma** (``lss_core`` has no XFNTR surface-excess or yield fit; this is a plain weighted least squares
of the two-term model). **The weights** (``WEIGHTS`` 'model', ``_model_weights``) are 1 / the fitted model's
variance, not 1 / each point's stated error^2, which depends on the point's own counts and so biases a weighted
mean low (a point counted high gets a larger error and a smaller weight): the fit starts from the stated errors,
then is reweighted ``ITERATIONS`` (3) times with var_i = bg_i + g mu_i, mu_i the fitted model at point i, g = 1 / k
the Poisson variance of N per unit, and bg_i the background's variance at point i from a model
(``background_variance``): the median over the curve's replicates of E^2 - g N at that point (the stated
variance's part that is not the line's own counting), one value per point, so it carries no replicate's own
counting noise. This takes each stated error to have the form E^2 = g N + the background's variance, Poisson on the
line in the calibrated scale. **The error-form check** (``error_slopes``, in ``calibration.csv`` and on the page):
per point the slope of E^2 on N over every sample curve, its median over the points, against g = 1 / k (not 1: N
and E are divided by k, so a Poisson-stated error has slope 1 / k). Over 60 replicates of the hard series at
Gamma = 0 and 10 (run 2026-11-30), slope / g is 1.11 for p1p3 (k 0.872), 1.09 for p1p2p3 (k 0.869), 1.19 for the
Bayesian fit ``bayes:win=2/series=1`` (k 0.872), 1.005 for PyMca (k 0.994) and 0.71 for XeRay (k 0.872): XeRay
states less than Poisson for the line's own counting, so its E^2 - g N, read as the background's variance, is too
low (floored at 0) and its stated errors of Gamma too small.
Where a method states no error, E = sqrt(its raw estimate) / k (the square root formed on the raw photons, then
divided by k), and the rows say ``errors = assumed``. The parameters' variances are those of the last weights:

1. the calibration: one scale, a = sum(w B N) / sum(w B^2), its error 1 / sqrt(sum(w B^2)); A_hat = a / f. Over
   every Qz point (``cal_range = all``), or only those below the critical edge (``below``);
2. the sample, two ways:
   - ``fixed`` (the plan's): the bulk term fixed at A_hat * c * B, one free parameter,
     Gamma = sum(w S (N - A_hat B)) / (A_hat sum(w S^2)); its variance from the sample 1 / (A_hat^2 sum(w S^2)),
     from the calibration (dGamma/dA_hat)^2 var(A_hat), dGamma/dA_hat = -sum(w S N) / (A_hat^2 sum(w S^2));
   - ``free``: the sample's surface and bulk amplitudes both free (alpha, beta; the 2 x 2 normal equations), the
     calibration giving the scale only: Gamma = alpha / A_hat, variance var(alpha) / A_hat^2 + (alpha / A_hat^2)^2
     var(A_hat).
   A curve with fewer than 2 weighted points gives no Gamma (a failure).

**The design.** Gamma / c in Angstrom: ``--gammas`` (0, 1, 2, 3, 4, 6, 8, 10, 15, 20, 25, 30, 40, 50); the calibration's counting time f:
``--factors`` (0.25 to 4 x the sample's); the methods: ``--methods``, every pairing of a calibration method with a
sample method (the same and crossed). Replicate r of every Gamma is fitted with replicate r of the calibration at
each f (one calibration serves several samples, as in practice).

**The scores** (the truth, Gamma and A, is read only here), per series, mode, calibration range, f, pairing and
Gamma (``gamma_scores.csv``):

- ``bias`` (c Angstrom) and its SE, ``rel_bias`` (Gamma > 0), ``sd``, ``rmse``;
- ``pull_mean``, ``pull_sd``: of (Gamma_hat - Gamma) / its stated error (1 for honest errors);
- ``sigma_median``: the stated error's median;
- ``share_cal_stated``: the median share of the stated variance that comes from the calibration;
  ``share_cal_empirical``: 1 - var(Gamma_hat with the true A) / var(Gamma_hat), over the replicates (noisy, can be
  below 0); ``sd_perfect_cal``: the SD of Gamma_hat with the true A (the calibration's limit: infinite counting);
  ``sd_ratio``, sd / sd_perfect_cal, and ``sd_ratio_se``, its SE by the bootstrap over the same replicates (both
  SDs from one resample of the replicate indices; ``BOOTSTRAP`` resamples, seed ``BOOT_SEED`` + 1).

**How long to count the calibration** (``answer_rows``, the page): judged by sd / sd_perfect_cal, the SD of
Gamma_hat over a perfect calibration's (1 - 1 / ratio^2 is the calibration's share of the variance), at Gamma = 0,
10 and 20 c Angstrom (``AT_GAMMAS``) and at each method's detection limit (its gamma_95 at f = 1, the ratio and
its SE interpolated linearly in Gamma between the grid's levels, Gamma = 0 one of them in fixed mode); long enough
from the shortest f from which the ratio's upper bound, the ratio + 1.645 bootstrap SEs (``ratio_upper``), stays
within ``CLOSE`` (1.10), so that a ratio below it by chance alone does not count. The page's short answer is at Gamma = ``ANSWER_GAMMA`` (10 c Angstrom) and at the
limit. With the bulk free, the calibration gives only the scale (Gamma = alpha / A), so at Gamma = 0 its share is 0
by construction: there the row is ``NA_FREE`` ('not applicable at Gamma = 0') and the length is judged at Gamma > 0.

and per series, mode, range, f and pairing (``detection.csv``), from the Gamma = 0 curves:

- ``critical``: the Gamma_hat that 5 % of the Gamma = 0 curves exceed (their ceil(0.95 n)-th smallest; failures
  count as no detection); ``false_alarm_stated``: the share of Gamma = 0 curves with Gamma_hat / error > 1.645 (0.05
  for honest errors);
- ``power_G``: the share of curves at Gamma = G above ``critical``;
- ``gamma_50`` and ``gamma_95``: the Gamma found half of the time and 95 % of the time at 5 % false alarm, from
  one straight line in the probit of the power, Phi^-1(power) = a + b Gamma (on which a Gaussian estimate's power
  is straight), fitted by weighted least squares through every level whose power is strictly inside (0, 1), each
  weighted by 1 / its binomial variance on the probit scale (``crossing``; Gamma = 0 at its false alarm is one of
  them); a level at a power of 0 or 1 is left out, not clipped, since clipping pushes the crossing high. The
  detection limit is ``gamma_95`` (Currie's, alpha = beta = 5 %). Blank when the grid does not reach it. Each with its SE by the
  bootstrap over replicates (``BOOTSTRAP`` resamples of the replicate indices, the same indices at every Gamma,
  since they share the calibration; seed ``BOOT_SEED``). The page names apart a method whose Gamma_hat on the
  Gamma = 0 curves is biased by more than ``BIAS_SE`` (3) standard errors: its empirical threshold sits on a bias a
  user cannot know, so its gamma_95 is not a limit a measurement could reach.

**Seeds.** ``SEED`` is ``xrf_shootout.SEED`` (20261125 committed). The sample curve at Gamma, replicate r:
``default_rng([SEED, STREAM, si, round(1000 Gamma), r])``; the calibration at f: ``default_rng([SEED, STREAM + 1, si,
round(1000 f), r])``; si the series' index in ``xrf_shootout.series_conditions``. So a slice of the grid draws what
the full run draws. STREAM (5300) is no condition index of the other benches nor their streams (5200, 5201).

**Not eligible here:** the template fit and Sherpa's W take the shootout's measured blank for the series, which has
the sample's exposure; the calibration curves at f != 1 would get a blank of the wrong exposure. They run if asked
(each replicate inside ``xrf_template_source.replicate``), and the page says so.

**Time.** The full study of one series (the default methods, 200 replicates, 14 Gammas and 5 f) on 4 jobs: about
15 min, nearly all of it the spectrum fits (measured 2026-11-30: 0.04 s per spectrum for the five default methods
together, the Bayesian fit 0.027 of it); the scoring with its bootstraps, about 30 s.

Outputs (all synthetic): ``design.csv`` (the raw chain: per Qz, S, B, the bulk's and the surface's photons, the
scatter), ``calibration.csv`` (k per method), ``gamma_scores.csv``, ``detection.csv``, ``log.txt``; with ``--rows``,
``estimates.csv`` (every spectrum's estimate).
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import contextlib
import csv
import math
import sys
import time
from statistics import NormalDist
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))

import xrf_shootout as xs                   # noqa: E402
import xrf_tune as xt                       # noqa: E402  (its run_method knows every grid id)
import xrf_template_source as ts            # noqa: E402
from synthetic import mca_more as mm, xfntr  # noqa: E402

GAMMAS = (0.0, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0)    # Gamma / c, Angstrom
FACTORS = (0.25, 0.5, 1.0, 2.0, 4.0)                 # the calibration's counting time / the sample's
SERIES = ('xfntr_hard',)
DEFAULT_METHODS = ('p1p3', 'p1p2p3', 'bayes:win=2/series=1', 'pymca:tails=0/bg=s30/series=1', 'xeray')
BULK_PHOTONS = 1000.0                                # the bulk's line photons at REF_QZ, in the sample's time
REF_QZ = 0.020                                       # 1/Angstrom: the last series point below the critical edge
MODES = ('fixed', 'free')
CAL_RANGES = ('all', 'below')
STREAM = 5300
STATED_Z = 1.6448536269514722
ALARM = 0.05
BOOTSTRAP = 200
BOOT_SEED = 5302
PAGE = 'docs/studies/fitbench/design/surface_excess.md'
CSV = 'docs/studies/fitbench/design/surface_excess.csv'
AT_GAMMAS = (0.0, 10.0, 20.0)                        # the calibration's length is judged at these Gamma (c Angstrom)
ANSWER_GAMMA = 10.0                                  # ... and the short answer is given at this one
NA_FREE = 'not applicable at Γ = 0'                  # free mode at Gamma = 0: the calibration's share is 0 by construction
HONEST = (0.8, 1.25)                                 # a pull SD inside this is "honest" for the pairing's ranking
BIAS_SE = 3.0                                        # a Gamma = 0 bias beyond 3 SE: a false surface excess
CLOSE = 1.10                                         # the calibration is long enough: SD within 10 % of a perfect one
WEIGHTS = 'model'                                    # the yield fits' weights: the fitted model's variance ('stated')
ITERATIONS = 3                                       # ... reweighted this many times from the stated errors' start


# ---- the design --------------------------------------------------------------------------------------------------

class Design:
    """One series' Qz points and condition, the shapes S and B, and the scale A (photons per unit of yield)."""

    def __init__(self, name, bulk_photons=BULK_PHOTONS):
        self.name = name
        self.sc = xs.series_conditions()[name]
        self.cond = self.sc.cond
        self.bulk_photons = float(bulk_photons)
        self.qz = np.asarray(self.sc.qz, float)
        e = self.sc.sample.escape
        self.S = xfntr.yield_curve(self.qz, xfntr.Sample(1.0, 0.0, e))
        self.B = xfntr.yield_curve(self.qz, xfntr.Sample(0.0, 1.0, e))
        self.qc = float(4 * math.pi * math.sqrt(xfntr.xrr.R_E * self.sc.sample.rho / math.pi))
        self.below = self.qz < self.qc
        self.ref = int(np.argmin(np.abs(self.qz - REF_QZ)))
        self.A = self.bulk_photons / self.B[self.ref]

    def line_photons(self, gamma=0.0, f=1.0):
        """The line's expected photons per point: f A (Gamma S + B), c = 1."""
        return f * self.A * (gamma * self.S + self.B)

    def scatter(self, f=1.0):
        """The elastic scatter's photons per point: the series' own, x f."""
        return f * (self.sc.elastic * self.B / self.B.max() + self.sc.floor)

    def spectrum(self, line, elastic, f=1.0):
        """One point's expected spectrum, built directly (``mca_more.spectrum``: about 1 s with the Biggs Compton
        profile): the target's family ``line`` photons (other elements in the condition's proportion), the
        ``elastic`` scatter, the flat background x f."""
        c = self.cond
        ls = {k: (line if k == c.target else v * line / c.lines[c.target]) for k, v in c.lines.items()}
        return mm.spectrum(ls, elastic, c.beam, c.detector, c.background * f, c.slope * f, offset=c.offset,
                           gain=c.gain, compton=c.compton)

    def _bases(self):
        """The three parts every spectrum of the curve is a sum of, each built once: the lines at 1 photon of the
        target, the scatter at 1 elastic photon, the background at f = 1. ``mca_more.spectrum`` is linear in each."""
        if not hasattr(self, '_b'):
            c = self.cond
            ls = {k: v / c.lines[c.target] for k, v in c.lines.items()}
            kw = dict(offset=c.offset, gain=c.gain, compton=c.compton)
            self._b = (mm.spectrum(ls, 0.0, c.beam, c.detector, 0.0, 0.0, **kw),
                       mm.spectrum({}, 1.0, c.beam, c.detector, 0.0, 0.0, **kw),
                       mm.spectrum({}, 0.0, c.beam, c.detector, c.background, c.slope, **kw))
        return self._b

    def spectra(self, gamma=0.0, f=1.0):
        """The curve's expected spectra (``mca.Spectrum``), as ``spectrum`` would build each, from the bases."""
        lb, eb, bb = self._bases()
        out = []
        for a, b in zip(self.line_photons(gamma, f), self.scatter(f)):
            parts, photons = {}, {}
            for base, x in ((lb, a), (eb, b), (bb, f)):
                for k, v in base.parts.items():
                    parts[k] = parts.get(k, 0.0) + x * v
                for k, v in base.photons.items():
                    photons[k] = photons.get(k, 0.0) + x * v
            out.append(mm.mca.Spectrum(lb.energy, lb.energy_true, lb.calib, parts, photons, lb.beam, lb.detector,
                                       {k: v * a for k, v in lb.lines.items()}))
        return out


_SPECTRA = {}


def _spectra(d, gamma, f):
    key = (d.name, d.bulk_photons, gamma, f)
    if key not in _SPECTRA:
        _SPECTRA[key] = d.spectra(gamma, f)
    return _SPECTRA[key]


def draw(d, si, kind, level, rep, seed=None):
    """Replicate ``rep`` of the sample curve at Gamma = ``level`` (``kind`` 'sample') or of the calibration at f =
    ``level`` ('cal'): the expected spectra and one Poisson draw of each."""
    seed = xs.SEED if seed is None else seed
    spectra = _spectra(d, level, 1.0) if kind == 'sample' else _spectra(d, 0.0, level)
    rng = np.random.default_rng([seed, STREAM + (kind == 'cal'), si, int(round(1000 * level)), rep])
    return spectra, [s.draw(rng) for s in spectra]


def run_task(args):
    """Every curve and method of ``reps`` replicates of one series. Rows (series, kind, level, rep, point, method,
    estimate, error, seconds per spectrum)."""
    xs._quiet()
    name, bulk_photons, methods, reps, si, gammas, factors, seed = args
    d = Design(name, bulk_photons)
    by_rep = any(str(m).startswith(xt._BY_REPLICATE) for m in methods)
    rows = []
    for rep in reps:
        with ts.replicate(rep) if by_rep else contextlib.nullcontext():
            for kind, levels in (('sample', gammas), ('cal', factors)):
                for level in levels:
                    spectra, counts = draw(d, si, kind, level, rep, seed)
                    for m in methods:
                        t0 = time.time()
                        try:
                            r = list(xt.run_method(m, d.cond, spectra, counts))
                        except Exception:
                            r = [None] * len(spectra)
                        if len(r) != len(spectra):
                            r = [None] * len(spectra)
                        dt = (time.time() - t0) / len(spectra)
                        for k, v in enumerate(r):
                            rows.append((name, kind, level, rep, k, m, None if v is None else v[0],
                                         None if v is None else v[1], dt))
    return rows


# ---- the yield fits ----------------------------------------------------------------------------------------------

def _arrays(est, err, k=1.0):
    """(N, E, assumed, g) in the calibrated scale (photons / k): N = est / k with NaN where there is no number; E
    the stated error / k, or, where none is stated, √(max(est, 1)) / k, the square root formed on the raw photons
    before dividing by k (``assumed`` True if any was); g = 1 / k, the Poisson variance of N per unit of N."""
    est = np.asarray(est, float)
    err = np.asarray(err, float)
    miss = np.isfinite(est) & ~(np.isfinite(err) & (err > 0))
    assumed = bool(miss.any())
    err = np.where(miss, np.sqrt(np.maximum(np.where(np.isfinite(est), est, 1.0), 1.0)), err)
    return est / k, err / k, assumed, 1.0 / k


def _ok(N, E, mask=None):
    ok = np.isfinite(N) & np.isfinite(E) & (E > 0)
    if mask is not None:
        ok &= mask
    return ok


def background_variance(N, E, ok, g):
    """The background's variance per point, from a model, not from the point's own error: the stated variance's
    part that is not the line's own counting, E² - g N, its median over the replicates (the rows) at that point,
    floored at 0. One value per point, the same for every replicate, so it carries no replicate's own counting
    noise (a point's own E² - g N does: a point counted high gets a larger variance and a smaller weight, which
    biases the fits low). A curve of one replicate gives its own values."""
    E2 = np.where(ok, E, np.nan) ** 2
    x = E2 - g * np.where(ok, N, np.nan)
    with np.errstate(invalid='ignore'), _quiet_nan():
        bg = np.nanmedian(x.reshape(-1, x.shape[-1]), axis=0)
    return np.maximum(np.nan_to_num(bg, nan=0.0), 0.0)


@contextlib.contextmanager
def _quiet_nan():
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        yield


def _model_weights(N, E, mu, ok, g, bg=None):
    """1 / the fitted model's variance per point: the background's variance at that point (``bg``, default
    ``background_variance``: the median over the replicates of E² - g N, the stated variance's part that the line's
    counts do not set) plus the line's Poisson variance at the model, g max(mu, 0). Where that is not positive, the
    stated variance. 0 off ``ok``."""
    E2 = np.where(ok, E, 1.0) ** 2
    if bg is None:
        bg = background_variance(N, E, ok, g)
    var = bg + g * np.maximum(mu, 0.0)
    var = np.where(var > 0, var, E2)
    return np.where(ok, 1.0 / var, 0.0)


def _stated_weights(E, ok):
    return np.where(ok, 1.0 / np.where(ok, E, 1.0) ** 2, 0.0)


def fit_calibration(N, E, B, f, mask=None, g=1.0, weights=None, iterations=None):
    """A_hat and its error per replicate (rows of N): the weighted scale of B, divided by f. NaN with fewer than 2
    weighted points. ``weights`` 'model' (``WEIGHTS``): started from the stated errors, then reweighted
    ``iterations`` (``ITERATIONS``) times by the fitted model's variance (``_model_weights``); 'stated': 1 / E²
    only."""
    weights = WEIGHTS if weights is None else weights
    iterations = ITERATIONS if iterations is None else iterations
    ok = _ok(N, E, mask)
    N0 = np.where(ok, N, 0.0)
    w = _stated_weights(E, ok)

    def solve(w):
        sbb = (w * B ** 2).sum(axis=-1)
        with np.errstate(invalid='ignore', divide='ignore'):
            return (w * B * N0).sum(axis=-1) / sbb, sbb
    a, sbb = solve(w)
    if weights == 'model':
        bg = background_variance(N, E, ok, g)
        for _ in range(iterations):
            w = _model_weights(N, E, np.nan_to_num(a)[..., None] * B, ok, g, bg)
            a, sbb = solve(w)
    with np.errstate(invalid='ignore', divide='ignore'):
        sa = 1.0 / np.sqrt(sbb)
    bad = ok.sum(axis=-1) < 2
    return np.where(bad, np.nan, a / f), np.where(bad, np.nan, sa / f)


def fit_fixed(N, E, S, B, A, sA, g=1.0, weights=None, iterations=None):
    """Gamma, its stated variance, the calibration's part of it, with the bulk fixed at A B (A, sA per replicate).
    The weights as ``fit_calibration``'s, the model A (Gamma S + B)."""
    weights = WEIGHTS if weights is None else weights
    iterations = ITERATIONS if iterations is None else iterations
    ok = _ok(N, E)
    N0 = np.where(ok, N, 0.0)
    A1 = np.asarray(A, float)
    A2 = A1[..., None]

    def solve(w):
        sss = (w * S ** 2).sum(axis=-1)
        with np.errstate(invalid='ignore', divide='ignore'):
            return (w * S * (N0 - A2 * B)).sum(axis=-1) / (A1 * sss), sss
    w = _stated_weights(E, ok)
    gam, sss = solve(w)
    if weights == 'model':
        bg = background_variance(N, E, ok, g)
        for _ in range(iterations):
            w = _model_weights(N, E, np.nan_to_num(A2 * (gam[..., None] * S + B)), ok, g, bg)
            gam, sss = solve(w)
    with np.errstate(invalid='ignore', divide='ignore'):
        var_s = 1.0 / (A1 ** 2 * sss)
        dgda = -(w * S * N0).sum(axis=-1) / (A1 ** 2 * sss)
    var_c = dgda ** 2 * np.asarray(sA, float) ** 2
    bad = ok.sum(axis=-1) < 2
    return np.where(bad, np.nan, gam), np.where(bad, np.nan, var_s + var_c), np.where(bad, np.nan, var_c)


def fit_free(N, E, S, B, A, sA, g=1.0, weights=None, iterations=None):
    """Gamma = alpha / A from the sample's free surface and bulk amplitudes; its variance and the calibration's
    part. The weights as ``fit_calibration``'s, the model alpha S + beta B."""
    weights = WEIGHTS if weights is None else weights
    iterations = ITERATIONS if iterations is None else iterations
    ok = _ok(N, E)
    N0 = np.where(ok, N, 0.0)

    def solve(w):
        a11 = (w * S * S).sum(axis=-1)
        a12 = (w * S * B).sum(axis=-1)
        a22 = (w * B * B).sum(axis=-1)
        y1 = (w * S * N0).sum(axis=-1)
        y2 = (w * B * N0).sum(axis=-1)
        det = a11 * a22 - a12 ** 2
        with np.errstate(invalid='ignore', divide='ignore'):
            return (a22 * y1 - a12 * y2) / det, (a11 * y2 - a12 * y1) / det, a22 / det, det
    w = _stated_weights(E, ok)
    alpha, beta, var_alpha, det = solve(w)
    if weights == 'model':
        bg = background_variance(N, E, ok, g)
        for _ in range(iterations):
            w = _model_weights(N, E, np.nan_to_num(alpha[..., None] * S + beta[..., None] * B), ok, g, bg)
            alpha, beta, var_alpha, det = solve(w)
    A = np.asarray(A, float)
    with np.errstate(invalid='ignore', divide='ignore'):
        gam = alpha / A
        var_c = (alpha / A ** 2) ** 2 * np.asarray(sA, float) ** 2
        var = var_alpha / A ** 2 + var_c
    bad = (ok.sum(axis=-1) < 2) | ~(det > 0)
    return np.where(bad, np.nan, gam), np.where(bad, np.nan, var), np.where(bad, np.nan, var_c)


FITS = {'fixed': fit_fixed, 'free': fit_free}


# ---- the scores --------------------------------------------------------------------------------------------------

def threshold(z0, alarm=ALARM):
    """The ceil((1 - alarm) n)-th smallest value of ``z0`` (NaN = no detection, as -inf): at most ``alarm`` of them
    lie above it."""
    z = np.sort(np.where(np.isfinite(z0), z0, -np.inf))
    if not len(z):
        return math.nan
    k = max(1, int(math.ceil((1.0 - alarm) * len(z) - 1e-9)))
    return float(z[k - 1])


def _probit(p, eps):
    return NormalDist().inv_cdf(min(max(float(p), eps), 1.0 - eps))


def crossing(levels, power, target, n=None):
    """The level at which ``power`` (rising with ``levels``) reaches ``target``: one straight line in the probit of
    the power, Φ⁻¹(power) = a + b level (on which a Gaussian estimate's power is straight in Gamma), fitted by
    weighted least squares through every level whose power is strictly inside (0, 1), each weighted by 1 / its
    binomial variance on the probit scale, φ(z)² n / (p (1 - p)) (n, the curves per level, cancels when the same
    at every level); then level = (Φ⁻¹(target) - a) / b. A level with a power of 0 or 1 carries no number on the
    probit scale (it is clipped, not measured), so it is left out of the fit rather than clipped. NaN where no power
    reaches ``target`` (the grid does not reach it) or the line cannot be fitted (fewer than 2 such levels, or a
    slope that is not positive). Where only one level lies inside, the neighbouring levels are interpolated in the
    probit with each power clipped to [1 / (2 n), 1 - 1 / (2 n)] (1e-3 without n), as a last resort."""
    lv = np.asarray(levels, float)
    pw = np.asarray(power, float)
    if not np.any(pw >= target):
        return math.nan
    nd = NormalDist()
    inside = (pw > 0) & (pw < 1)
    if inside.sum() >= 2:
        z = np.array([nd.inv_cdf(float(p)) for p in pw[inside]])
        phi = np.array([nd.pdf(float(v)) for v in z])
        w = phi ** 2 / (pw[inside] * (1 - pw[inside]))
        x = lv[inside]
        W = w.sum()
        xm, zm = (w * x).sum() / W, (w * z).sum() / W
        sxx = (w * (x - xm) ** 2).sum()
        if sxx > 0:
            slope = (w * (x - xm) * (z - zm)).sum() / sxx
            if slope > 0:
                return float(xm + (nd.inv_cdf(target) - zm) / slope)
        return math.nan
    eps = 0.5 / n if n else 1e-3
    for i, p in enumerate(pw):
        if p >= target:
            if i == 0:
                return float(lv[0])
            l0, l1 = lv[i - 1], lv[i]
            z0, z1, zt = _probit(pw[i - 1], eps), _probit(p, eps), _probit(target, eps)
            return float(l0 + (l1 - l0) * (zt - z0) / (z1 - z0)) if z1 > z0 else float(l1)
    return math.nan


def _detect(G0, Gs, levels):
    """critical, power per level, gamma_50, gamma_95 from Gamma_hat at Gamma = 0 (G0) and at each level (Gs)."""
    crit = threshold(G0)
    fa = float(np.mean(np.where(np.isfinite(G0), G0, -np.inf) > crit))
    power = [float(np.mean(np.where(np.isfinite(g), g, -np.inf) > crit)) for g in Gs]
    lv, pw = [0.0] + list(levels), [fa] + power
    n = len(G0)
    return crit, power, crossing(lv, pw, 0.5, n), crossing(lv, pw, 0.95, n)


def _sd(x):
    x = x[np.isfinite(x)]
    return float(np.std(x, ddof=1)) if len(x) > 1 else math.nan


def combine(rows, designs, ks, methods, gammas, factors):
    """{(series, method, kind, level): (N, E, assumed, g)} with N, E arrays (replicate x point), calibrated by k
    (``_arrays``), and g = 1 / k."""
    reps = sorted({r[3] for r in rows})
    ri = {r: i for i, r in enumerate(reps)}
    out = {}
    for name, d in designs.items():
        npts = len(d.qz)
        for m in methods:
            k = ks.get(name, {}).get(m, (math.nan,))[0]
            for kind, levels in (('sample', gammas), ('cal', factors)):
                for level in levels:
                    out[(name, m, kind, level)] = [np.full((len(reps), npts), np.nan),
                                                   np.full((len(reps), npts), np.nan), k]
    for name, kind, level, rep, pt, m, est, err, _ in rows:
        cell = out[(name, m, kind, level)]
        if est is not None and np.isfinite(est):
            cell[0][ri[rep], pt] = est
            cell[1][ri[rep], pt] = np.nan if err is None else err
    res = {}
    for key, (N, E, k) in out.items():
        ok = np.isfinite(k) and k > 0
        res[key] = _arrays(N, E, k) if ok else _arrays(N * np.nan, E * np.nan)
    return res, reps


def score(cells, designs, methods, gammas, factors, modes=MODES, ranges=CAL_RANGES, boot=BOOTSTRAP):
    """gamma_scores rows and detection rows (the module docstring)."""
    g_rows, d_rows = [], []
    levels = [g for g in gammas if g > 0]
    for name, d in designs.items():
        for mode in modes:
            fit = FITS[mode]
            for cr in ranges:
                mask = None if cr == 'all' else d.below
                for f in factors:
                    for mc in methods:
                        Nc, Ec, ac, gc = cells[(name, mc, 'cal', f)]
                        A, sA = fit_calibration(Nc, Ec, d.B, f, mask, g=gc)
                        for ms in methods:
                            Gh, G_or = {}, {}
                            for g in gammas:
                                Ns, Es, as_, gs = cells[(name, ms, 'sample', g)]
                                gh, var, var_c = fit(Ns, Es, d.S, d.B, A, sA, g=gs)
                                go, _, _ = fit(Ns, Es, d.S, d.B, np.full_like(A, d.A), np.zeros_like(sA), g=gs)
                                Gh[g], G_or[g] = gh, go
                                good = np.isfinite(gh) & np.isfinite(var) & (var > 0)
                                r = dict(series=name, mode=mode, cal_range=cr, f=f, cal_method=mc, sample_method=ms,
                                         gamma=g, n=len(gh), failed=int((~good).sum()),
                                         errors='assumed' if (ac or as_) else 'stated')
                                if good.sum() >= 3:
                                    x, s = gh[good], np.sqrt(var[good])
                                    pull = (x - g) / s
                                    sd = _sd(x)
                                    sdo = _sd(go[good])
                                    r.update(gamma_mean=float(x.mean()), bias=float(x.mean() - g),
                                             bias_se=sd / math.sqrt(len(x)),
                                             rel_bias=float(x.mean() / g - 1) if g > 0 else math.nan,
                                             sd=sd, rmse=float(math.sqrt(np.mean((x - g) ** 2))),
                                             pull_mean=float(pull.mean()), pull_sd=_sd(pull),
                                             sigma_median=float(np.median(s)),
                                             share_cal_stated=float(np.median(var_c[good] / var[good])),
                                             sd_perfect_cal=sdo,
                                             share_cal_empirical=float(1 - sdo ** 2 / sd ** 2) if sd > 0 else math.nan,
                                             sd_ratio=sd / sdo if sdo > 0 else math.nan,
                                             sd_ratio_se=ratio_se(x, go[good], boot))
                                g_rows.append(r)
                            if 0.0 not in Gh:
                                continue
                            G0 = Gh[0.0]
                            s0 = np.sqrt(cells_var0(fit, cells, name, ms, d, A, sA))
                            z0 = G0 / s0
                            crit, power, g50, g95 = _detect(G0, [Gh[g] for g in levels], levels)
                            r = dict(series=name, mode=mode, cal_range=cr, f=f, cal_method=mc, sample_method=ms,
                                     n=len(G0), failed=int((~np.isfinite(G0)).sum()), critical=crit,
                                     critical_stated=float(STATED_Z * np.nanmedian(s0)) if np.isfinite(s0).any()
                                     else math.nan,
                                     false_alarm_stated=float(np.mean(np.where(np.isfinite(z0), z0, -np.inf) > STATED_Z)),
                                     gamma_50=g50, gamma_95=g95)
                            for g, p in zip(levels, power):
                                r['power_%g' % g] = p
                            r.update(_boot(G0, [Gh[g] for g in levels], levels, boot))
                            d_rows.append(r)
    return g_rows, d_rows


def ratio_se(x, xo, resamples=BOOTSTRAP, seed=BOOT_SEED + 1):
    """The bootstrap SE of SD(x) / SD(xo), x and xo the same replicates' Gamma_hat with the calibration's A and with
    the true A: the replicates resampled together (the same indices in both), ``resamples`` times. NaN with fewer
    than 3 replicates or 2 resamples."""
    x, xo = np.asarray(x, float), np.asarray(xo, float)
    n = len(x)
    if n < 3 or resamples < 2:
        return math.nan
    i = np.random.default_rng([seed, n]).integers(0, n, (resamples, n))
    a, b = np.std(x[i], axis=1, ddof=1), np.std(xo[i], axis=1, ddof=1)
    r = a[b > 0] / b[b > 0]
    return float(np.std(r, ddof=1)) if len(r) > 1 else math.nan


def cells_var0(fit, cells, name, ms, d, A, sA):
    """The stated variance of Gamma_hat on the Gamma = 0 curves."""
    Ns, Es, _, gs = cells[(name, ms, 'sample', 0.0)]
    return fit(Ns, Es, d.S, d.B, A, sA, g=gs)[1]


def _boot(G0, Gs, levels, resamples=BOOTSTRAP, seed=BOOT_SEED):
    """SEs of critical, gamma_50 and gamma_95 by resampling the replicate indices (the same at every Gamma)."""
    n = len(G0)
    out = dict(critical_se=math.nan, gamma_50_se=math.nan, gamma_95_se=math.nan, gamma_95_reached=math.nan)
    if n < 2 or resamples < 2:
        return out
    rng = np.random.default_rng([seed])
    c, a, b = [], [], []
    for _ in range(resamples):
        i = rng.integers(0, n, n)
        cr, _, g50, g95 = _detect(G0[i], [g[i] for g in Gs], levels)
        c.append(cr)
        a.append(g50)
        b.append(g95)

    def se(v):
        v = np.asarray(v, float)
        v = v[np.isfinite(v)]
        return float(np.std(v, ddof=1)) if len(v) > 1 else math.nan
    out.update(critical_se=se(c), gamma_50_se=se(a), gamma_95_se=se(b),
               gamma_95_reached=float(np.mean(np.isfinite(b))))
    return out


def error_slopes(cells, designs, methods, gammas):
    """The error-form check, per series and method: per Qz point, the least-squares slope of E² on N over every
    sample curve (the replicates at every Gamma, pooled), then its median over the points. A stated error of the
    form E² = g N + the background's variance (Poisson on the line, as the model weights take it) has slope g = 1 /
    k in the calibrated scale (N = estimate / k, E = error / k), so the check is the slope over g, 1 for that form.
    Rows (series, method, e2_slope, g, e2_slope_over_g); NaN for a method with assumed errors."""
    out = []
    for name, d in designs.items():
        for m in methods:
            Ns, Es, g, assumed = [], [], math.nan, False
            for gam in gammas:
                N, E, a_, g = cells[(name, m, 'sample', gam)]
                Ns.append(N)
                Es.append(E)
                assumed = assumed or a_
            N, E = np.vstack(Ns), np.vstack(Es)
            slopes = []
            for i in range(N.shape[1]):
                ok = np.isfinite(N[:, i]) & np.isfinite(E[:, i])
                x, y = N[ok, i], E[ok, i] ** 2
                if len(x) > 2 and np.var(x) > 0:
                    slopes.append(float(np.cov(x, y, ddof=1)[0, 1] / np.var(x, ddof=1)))
            sl = float(np.median(slopes)) if slopes and not assumed else math.nan
            out.append(dict(series=name, method=m, e2_slope=sl, g=g,
                            e2_slope_over_g=sl / g if math.isfinite(sl) and g > 0 else math.nan))
    return out


def design_rows(d):
    """The raw chain per Qz: the shapes, the photons of the bulk and of 10 c Angstrom of surface excess, the scatter."""
    out = []
    for i, q in enumerate(d.qz):
        out.append(dict(series=d.name, qz=float(q), below_qc=bool(d.below[i]), S=float(d.S[i]), B_angstrom=float(d.B[i]),
                        bulk_photons=float(d.A * d.B[i]), surface_photons_10A=float(d.A * 10 * d.S[i]),
                        surface_over_bulk_10A=float(10 * d.S[i] / d.B[i]), scatter_photons=float(d.scatter()[i])))
    return out


def seconds(rows):
    t = {}
    for *_, m, est, err, dt in rows:
        t.setdefault(m, []).append(dt)
    return {m: float(np.mean(v)) for m, v in t.items()}


# ---- the run -----------------------------------------------------------------------------------------------------

def _floats(s):
    return tuple(float(x) for x in s.split(',') if x.strip())


def run(a):
    os.makedirs(a.out, exist_ok=True)
    methods, notes = xt.available(a.methods.split(','))
    gammas = tuple(sorted(set(_floats(a.gammas))))
    factors = tuple(sorted(set(_floats(a.factors))))
    if any(g < 0 for g in gammas) or any(f <= 0 for f in factors):
        raise SystemExit('--gammas must be >= 0 and --factors > 0')
    names = a.series.split(',')
    designs = {n: Design(n, a.bulk_photons) for n in names}
    sis = {n: xs.series_index(n) for n in names}
    seed = xs.SEED
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_surface_excess %s: series %s, methods %s, %d replicates, Gamma/c %s A, f %s, bulk photons %g at Qz %g, '
        'seed %d stream %d, %d jobs' % (time.strftime('%Y-%m-%d %H:%M:%S'), ','.join(names), ','.join(methods),
                                        a.replicates, ','.join('%g' % g for g in gammas),
                                        ','.join('%g' % f for f in factors), a.bulk_photons, REF_QZ, seed, STREAM,
                                        a.jobs))
    for n in notes:
        say(n)
    for m in methods:
        if str(m).startswith(xt._BY_REPLICATE):
            say('%s: its measured blank has the sample\'s exposure, not the calibration\'s at f != 1' % m)
    t0 = time.time()
    tasks = [(n, a.bulk_photons, methods, range(s, min(s + a.chunk, a.replicates)), sis[n], gammas, factors, seed)
             for n in names for s in range(0, a.replicates, a.chunk)]
    rows, ks = [], {}
    if a.jobs <= 1:
        for n, d in designs.items():
            ks[n] = xt.calibrate(n, d.cond, methods)[1]
        for i, t in enumerate(tasks, 1):
            rows += run_task(t)
            say('%d/%d tasks, %.0f s' % (i, len(tasks), time.time() - t0))
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            for n, k in ex.map(xt.calibrate, list(designs), [d.cond for d in designs.values()],
                               [methods] * len(designs)):
                ks[n] = k
            futs = [ex.submit(run_task, t) for t in tasks]
            for i, f in enumerate(as_completed(futs), 1):
                rows += f.result()
                if i % max(1, len(futs) // 20) == 0:
                    say('%d/%d tasks, %.0f s' % (i, len(futs), time.time() - t0))
    say('spectra fitted in %.0f s' % (time.time() - t0))
    cells, _ = combine(rows, designs, ks, methods, gammas, factors)
    g_rows, d_rows = score(cells, designs, methods, gammas, factors, boot=a.bootstrap)
    slopes = {(r['series'], r['method']): r for r in error_slopes(cells, designs, methods, gammas)}
    xs.write_csv(os.path.join(a.out, 'design.csv'), [r for d in designs.values() for r in design_rows(d)])
    xs.write_csv(os.path.join(a.out, 'calibration.csv'),
                 [dict(series=n, method=m, k=v[0], **{c: slopes.get((n, m), {}).get(c, math.nan)
                                                     for c in ('e2_slope', 'g', 'e2_slope_over_g')})
                  for n, d in ks.items() for m, v in d.items()])
    xs.write_csv(os.path.join(a.out, 'gamma_scores.csv'), g_rows)
    xs.write_csv(os.path.join(a.out, 'detection.csv'), d_rows)
    if a.rows:
        xs.write_csv(os.path.join(a.out, 'estimates.csv'),
                     [dict(series=r[0], kind=r[1], level=r[2], rep=r[3], point=r[4], method=r[5], estimate=r[6],
                           error=r[7]) for r in rows])
    for m, s in seconds(rows).items():
        say('%s: %.4f s per spectrum' % (m, s))
    say('done in %.0f s' % (time.time() - t0))
    log.close()


# ---- the page ----------------------------------------------------------------------------------------------------

def read_csv(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _f(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return math.nan
    return x


def _n(v, fmt='%.3g'):
    x = _f(v)
    return '–' if not math.isfinite(x) else fmt % x


def _pm(v, se, fmt='%.3g'):
    x, s = _f(v), _f(se)
    if not math.isfinite(x):
        return 'not reached'
    return (fmt % x) + ('' if not math.isfinite(s) else ' ± ' + (fmt % s))


def _table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def _log_head(folder):
    p = os.path.join(folder, 'log.txt')
    if not os.path.exists(p):
        return [], {}
    lines = open(p, encoding='utf-8').read().splitlines()
    secs = {}
    for ln in lines:
        if ln.endswith('s per spectrum') and ': ' in ln:
            m, _, v = ln.rpartition(': ')
            secs[m] = v
    return lines[:1], secs


def answer_rows(g_rows, d_rows):
    """The page's small CSV: per series, mode, range, f and method with itself, the sensitivity (SD of Gamma_hat at
    Gamma = 0, and with a perfect calibration), the calibration's share, the honesty and the detection limits."""
    det = {(r['series'], r['mode'], r['cal_range'], r['f'], r['cal_method'], r['sample_method']): r for r in d_rows}
    out = []
    for r in g_rows:
        if r['cal_method'] != r['sample_method'] or _f(r['gamma']) != 0:
            continue
        key = (r['series'], r['mode'], r['cal_range'], r['f'], r['cal_method'], r['sample_method'])
        same = [x for x in g_rows if (x['series'], x['mode'], x['cal_range'], x['f'], x['cal_method'],
                                      x['sample_method']) == key]
        pulls = [_f(x['pull_sd']) for x in same if math.isfinite(_f(x.get('pull_sd')))]
        rmse = [_f(x['rmse']) for x in same if math.isfinite(_f(x.get('rmse')))]
        dr = det.get(key, {})
        lim = _limit_f1(det, key)
        ratios = _ratios_at(same, lim)
        out.append(dict(series=r['series'], mode=r['mode'], cal_range=r['cal_range'], f=r['f'],
                        method=r['sample_method'], errors=r['errors'], sd_gamma0_A=r.get('sd', ''),
                        sd_perfect_cal_A=r.get('sd_perfect_cal', ''),
                        sd_ratio=_f(r.get('sd')) / _f(r.get('sd_perfect_cal')) if _f(r.get('sd_perfect_cal')) > 0
                        else math.nan, sd_ratio_se=r.get('sd_ratio_se', ''),
                        share_cal_stated=r.get('share_cal_stated', ''), bias_gamma0_A=r.get('bias', ''),
                        bias_gamma0_se=r.get('bias_se', ''),
                        pull_sd_median=float(np.median(pulls)) if pulls else math.nan,
                        rmse_mean_A=float(np.mean(rmse)) if rmse else math.nan,
                        false_alarm_stated=dr.get('false_alarm_stated', ''), critical_A=dr.get('critical', ''),
                        gamma_50_A=dr.get('gamma_50', ''), gamma_50_se=dr.get('gamma_50_se', ''),
                        gamma_95_A=dr.get('gamma_95', ''), gamma_95_se=dr.get('gamma_95_se', ''),
                        limit_f1_A=lim, **ratios))
    return out


def _limit_f1(det, key):
    """The method's detection limit (Gamma_95) at f = 1 in the same series, mode and range: where the
    calibration's length is judged at the limit."""
    for r in det.values():
        if (r['series'], r['mode'], r['cal_range'], r['cal_method'], r['sample_method']) == (
                key[0], key[1], key[2], key[4], key[5]) and _f(r['f']) == 1.0:
            return _f(r.get('gamma_95'))
    return math.nan


def _ratio(r):
    sd, sp = _f(r.get('sd')), _f(r.get('sd_perfect_cal'))
    return sd / sp if sp > 0 and math.isfinite(sd) else math.nan


def _ratio_se(r):
    return _f(r.get('sd_ratio_se'))


def _ratios_at(same, limit):
    """The SD of Gamma_hat over a perfect calibration's (``sd_ratio``; 1 - 1 / ratio² is the calibration's share
    of the variance), its bootstrap SE (``sd_ratio_..._se``) and the stated share, at each Gamma of ``AT_GAMMAS``
    and at the detection limit ``limit`` (the ratio and its SE linear in Gamma between the grid's levels; in fixed
    mode Gamma = 0 is a level too, so a limit below the first Gamma > 0 is still interpolated), for one key's rows
    ``same`` (one per Gamma). In free mode at Gamma = 0 the calibration's share is 0 by construction (Gamma = alpha
    / A with alpha about 0), so there it is 'not applicable' and Gamma = 0 is no anchor."""
    by = sorted(((_f(x['gamma']), x) for x in same), key=lambda t: t[0])
    out = {}
    free = bool(same) and same[0]['mode'] == 'free'
    for g in AT_GAMMAS:
        x = next((r for gg, r in by if gg == g), None)
        tag = '%g' % g
        if free and g == 0:
            out['sd_ratio_G%s' % tag] = NA_FREE
            out['sd_ratio_G%s_se' % tag] = NA_FREE
            out['share_cal_stated_G%s' % tag] = NA_FREE
            continue
        out['sd_ratio_G%s' % tag] = _ratio(x) if x else math.nan
        out['sd_ratio_G%s_se' % tag] = _ratio_se(x) if x else math.nan
        out['share_cal_stated_G%s' % tag] = _f(x.get('share_cal_stated')) if x else math.nan
    pos = [(gg, r) for gg, r in by if (gg > 0 or (gg == 0 and not free)) and math.isfinite(_ratio(r))]
    gs = [gg for gg, _ in pos]
    if math.isfinite(limit) and gs and gs[0] <= limit <= gs[-1]:
        out['sd_ratio_limit'] = float(np.interp(limit, gs, [_ratio(r) for _, r in pos]))
        out['sd_ratio_limit_se'] = float(np.interp(limit, gs, [_ratio_se(r) for _, r in pos]))
        out['share_cal_stated_limit'] = float(np.interp(limit, gs, [_f(r.get('share_cal_stated')) for _, r in pos]))
    else:
        out['sd_ratio_limit'] = math.nan
        out['sd_ratio_limit_se'] = math.nan
        out['share_cal_stated_limit'] = math.nan
    return out


def render(folder, page=PAGE, csv_path=CSV):
    g_rows = read_csv(os.path.join(folder, 'gamma_scores.csv'))
    d_rows = read_csv(os.path.join(folder, 'detection.csv'))
    des = read_csv(os.path.join(folder, 'design.csv'))
    cal = read_csv(os.path.join(folder, 'calibration.csv'))
    head, secs = _log_head(folder)
    ans = answer_rows(g_rows, d_rows)
    os.makedirs(os.path.dirname(csv_path) or '.', exist_ok=True)
    xs.write_csv(csv_path, ans)
    series = sorted({r['series'] for r in g_rows})
    methods = []
    for r in g_rows:
        if r['sample_method'] not in methods:
            methods.append(r['sample_method'])
    factors = sorted({_f(r['f']) for r in g_rows})
    gammas = sorted({_f(r['gamma']) for r in g_rows})
    n_rep = max((int(_f(r['n'])) for r in g_rows), default=0)
    L = []
    L.append('# XFNTR calibration and the surface excess')
    L.append('')
    L.append('Generated by `python tests/tools/xrf_surface_excess.py --render RUN` from a run of the same tool '
             '(fitbench design studies, task 3; #276). All data are synthetic. Do not edit by hand.')
    L.append('')
    if head:
        L.append('The run: `%s`' % head[0].split(': ', 1)[-1])
        L.append('')
    L.append('## The answer in short')
    L.append('')
    L += _short(ans, g_rows, series, methods)
    L.append('')
    L.append('## What was simulated')
    L.append('')
    L.append('The model is `synthetic.xfntr`\'s: the line\'s yield at Qz is |T|² · (Γ + c · Λ(Qz)), |T|² the field at '
             'the surface and Λ the penetration depth of the intensity (no escape attenuation; the detector sees the '
             'whole footprint). Its two shapes are the surface term S = |T|² and the bulk term B = |T|² · Λ (Å).')
    L.append('')
    L.append('**Γ, the surface excess, is in units of c · Å**: Γ / c is the depth of bulk solution that holds as many '
             'ions per unit area as the surface. In ions per Å² it is (Γ / c in Å) × c in ions per Å³, i.e. '
             '× 6.022e-4 × c in mol/L: 10 c·Å is 6.0e-3 ions per Å² (one per 166 Å²) at 1 M, and 6.0e-6 ions per Å² '
             '(one per 1.7e5 Å²) at 1 mM. Below the critical edge Λ is about 50 Å, so 10 c·Å of surface excess adds '
             'about a fifth to the bulk\'s own signal there; above it Λ grows to 10⁴–10⁵ Å and the surface is lost '
             'in the bulk.')
    L.append('')
    L.append('Expected photons in the sample curve (the sample\'s counting time, c = 1, the bulk scaled to its '
             'photons at Qz = %g 1/Å); the calibration curve is the bulk column × f. The scatter column is the '
             'excitation scatter\'s photons in the spectrum (the series\' elastic scatter × B / max B plus its floor; '
             '× f for the calibration).' % REF_QZ)
    L.append('')
    for s in series:
        rows = [r for r in des if r['series'] == s]
        L.append('**%s**' % s)
        L.append('')
        L.append(_table(['Qz (1/Å)', 'below Qc', 'S', 'B (Å)', 'bulk photons', 'surface photons at Γ = 10 c·Å',
                         'surface / bulk at 10 c·Å', 'scatter photons'],
                        [[_n(r['qz'], '%.4f'), r['below_qc'], _n(r['S']), _n(r['B_angstrom']),
                          _n(r['bulk_photons'], '%.4g'), _n(r['surface_photons_10A'], '%.3g'),
                          _n(r['surface_over_bulk_10A'], '%.2g'), _n(r['scatter_photons'], '%.3g')] for r in rows]))
        L.append('')
    L.append('Γ / c on the grid (Å): %s. The calibration\'s counting time f (× the sample\'s): %s. %d replicate '
             'curves of each, each a Poisson draw of every spectrum.' % (', '.join('%g' % g for g in gammas),
                                                                        ', '.join('%g' % f for f in factors), n_rep))
    L.append('')
    L.append('## What each method was told')
    L.append('')
    L.append('Each spectrum-fit method gets the spectra and the condition (element, detector, beam), as on the bench, '
             'and is run through `xrf_tune.run_method`. Its line photons per point are divided by its k from the '
             'clean twin, so that methods counting different things share one scale (for a method paired with '
             'itself k cancels exactly). The yield fit gets the Qz points, the shapes S and B, c = 1 in both curves '
             'and f; never the scale A or Γ.')
    L.append('')
    L.append(_table(['method', 'k (twin)', 'E² slope on N', 'slope / g (1: Poisson form)', 'seconds per spectrum'],
                    [[('`%s`' % m), _n(next((r['k'] for r in cal if r['method'] == m), ''), '%.4g'),
                      _n(next((r.get('e2_slope') for r in cal if r['method'] == m), ''), '%.3g'),
                      _n(next((r.get('e2_slope_over_g') for r in cal if r['method'] == m), ''), '%.3g'),
                      secs.get(m, '–').replace(' s per spectrum', '')] for m in methods]))
    L.append('')
    L.append('The error-form check: per Qz point the slope of E² on N over every sample curve, its median over the '
             'points, against g = 1 / k (the slope of a stated error E² = g N + the background variance, the form '
             'the model weights take). Below 1, the method states less than Poisson for the line\'s own counting, so '
             'E² − g N, read as the background variance, comes out too low (floored at 0), and the stated errors '
             'of Γ are too small: the pulls show it.')
    L.append('')
    L.append('## How each number is made')
    L.append('')
    L.append('`lss_core` has no XFNTR surface-excess fit, so this is a plain weighted least squares of the two-term '
             'model. Its weights are 1 / the fitted model\'s variance, not 1 / each point\'s stated error² (which '
             'depends on the point\'s own counts and biases a weighted mean low): started from the stated errors, '
             'then reweighted %d times with var = bg + model / k: bg the background variance at that Qz point from '
             'a model, the median over the curve\'s replicates of E² − N / k (the stated variance\'s part that is not '
             'the line\'s own counting), one value per point, not each point\'s own; model / k the line\'s Poisson '
             'variance at the model, k the method\'s calibration. Where a method '
             'states no error, E = √(raw estimate) / k, and the tables mark it *assumed*.' % ITERATIONS)
    L.append('')
    L.append('1. **The calibration** (bulk only, f × the sample\'s time): one scale of B, a = Σ w B N / Σ w B², '
             'error 1 / √(Σ w B²); A = a / f. Over every Qz point (*all*), or only those below the critical edge '
             '(*below*).')
    L.append('2. **The sample**, *fixed*: the bulk term fixed at A · B; Γ = Σ w S (N − A B) / (A Σ w S²). Its '
             'variance from the sample is 1 / (A² Σ w S²), from the calibration (∂Γ/∂A)² var(A), '
             '∂Γ/∂A = −Σ w S N / (A² Σ w S²). *free*: the sample\'s surface and bulk amplitudes both free, Γ = '
             'surface amplitude / A; the calibration gives the scale only.')
    L.append('3. **The scores** (the truth read only here): Γ\'s bias (c·Å) and SD over the replicates, its pull '
             '(Γ̂ − Γ) / stated error (SD 1 for honest errors), the calibration\'s share of the stated variance, and '
             'the SD with the true A (a perfect calibration). **The detection limit**: the critical Γ̂ that 5 % of '
             'the Γ = 0 curves exceed; the power at each Γ is the share of curves above it; Γ₅₀ and Γ₉₅ are the Γ '
             'found half and 95 % of the time, from one straight line in the probit of the power, Φ⁻¹(power) (on '
             'which a Gaussian estimate\'s power is straight in Γ), fitted through every level whose power is '
             'strictly between 0 and 1 (Γ = 0 at its false alarm among them), each weighted by 1 / its binomial '
             'variance; a level at a power of 0 or 1 is left out. Γ₉₅ is the '
             'detection limit (Currie\'s, 5 % false alarm and 5 % misses). The ± are bootstrap SEs over the '
             'replicates (the same resample at every Γ, as they share the calibration).')
    L.append('')
    for s in series:
        L += _calibration_section(s, ans, factors, methods)
        L += _pairing_section(s, g_rows, methods)
        L += _limit_section(s, ans, d_rows, methods)
    L.append('## Refusals and limits')
    L.append('')
    fails = [r for r in g_rows if int(_f(r['failed']) or 0) > 0]
    if fails:
        L.append('Curves with no Γ (fewer than 2 points with a number, or no finite error): %d of %d score cells '
                 'have some; they count as no detection in the limits.' % (len(fails), len(g_rows)))
    else:
        L.append('Every curve gave a Γ.')
    L.append('')
    L.append('- One synthetic model: a sharp interface, no escape attenuation, the whole footprint seen, the same '
             'bulk concentration in the calibration and the sample, the shapes S and B known exactly. A real subphase '
             'whose density or absorption is off changes B\'s shape, which this study does not test.')
    L.append('- The template fit and Sherpa\'s W statistic are not eligible: their measured blank is the shootout\'s, '
             'with the sample\'s exposure, so a calibration at f ≠ 1 would get one of the wrong exposure.')
    L.append('- Methods with *assumed* errors state none; their pulls judge √estimate, not the method.')
    L.append('')
    os.makedirs(os.path.dirname(page) or '.', exist_ok=True)
    with open(page, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')


def _same(ans, s, mode, cr, f=None):
    return [r for r in ans if r['series'] == s and r['mode'] == mode and r['cal_range'] == cr
            and (f is None or _f(r['f']) == f)]


def _at_key(at):
    """The answer row's column of the SD ratio at ``at``: a Gamma of ``AT_GAMMAS`` or 'limit'."""
    return 'sd_ratio_limit' if at == 'limit' else 'sd_ratio_G%g' % float(at)


def ratio_upper(row, col):
    """The upper bound of an answer row's SD ratio in column ``col``: the ratio + ``STATED_Z`` (1.645) x its
    bootstrap SE (one-sided 95 %); NaN where either is missing."""
    r, e = _f(row.get(col)), _f(row.get(col + '_se'))
    return r + STATED_Z * e if math.isfinite(r) and math.isfinite(e) else math.nan


def _enough_f(ans, s, mode, cr, m, factors, at=None):
    """The shortest f from which the SD of Gamma_hat at ``at`` (a Gamma, or 'limit': the method's detection
    limit; default ``ANSWER_GAMMA``) stays within CLOSE x the perfect calibration's, judged by the ratio's upper
    bound (``ratio_upper``: + 1.645 bootstrap SEs), so a ratio that is below CLOSE by chance alone does not count.
    NaN where it never does, or where the ratio is not applicable (free mode at Gamma = 0)."""
    at = ANSWER_GAMMA if at is None else at
    col = _at_key(at)
    rows = {_f(r['f']): r for r in _same(ans, s, mode, cr) if r['method'] == m}
    ok = [f for f in factors if f in rows and ratio_upper(rows[f], col) <= CLOSE]
    for f in factors:
        if f in rows and all(g in ok for g in factors if g >= f and g in rows):
            return f
    return math.nan


def _short(ans, g_rows, series, methods):
    L = []
    for s in series:
        base = _same(ans, s, 'fixed', 'all', 1.0)
        if not base:
            continue
        factors = sorted({_f(r['f']) for r in ans if r['series'] == s})
        lim = sorted((r for r in base if math.isfinite(_f(r['gamma_95_A']))), key=lambda r: _f(r['gamma_95_A']))
        L.append('**%s** (the bulk counted %s; Γ in c·Å):' % (s, 'from ×%g to ×%g the sample\'s time'
                                                             % (factors[0], factors[-1])))
        L.append('')
        for cr, what in (('all', 'a calibration over every Qz point'), ('below', 'a calibration below the critical '
                                                                                   'edge only')):
            for at, where in ((ANSWER_GAMMA, 'at Γ = %g c·Å' % ANSWER_GAMMA),
                              ('limit', 'at each method\'s detection limit (its Γ₉₅ at f = 1)')):
                enough = []
                for m in methods:
                    f = _enough_f(ans, s, 'fixed', cr, m, factors, at)
                    enough.append('`%s` %s' % (m, ('×%g' % f) if math.isfinite(f) else
                                                 'longer than ×%g (or not reached)' % factors[-1]))
                L.append('- **How long to count the calibration** %s (%s, bulk fixed from it): Γ̂\'s SD comes within '
                         '%d %% of a perfect calibration\'s from %s the sample\'s counting time.'
                         % (where, what, round(100 * (CLOSE - 1)), '; '.join(enough)))
        best = _best_pair(s, g_rows)
        if best:
            L.append('- **The best pairing** (f = 1, all points, bulk fixed): calibration `%s`, sample `%s`, mean '
                     'RMSE %.3g c·Å over the Γ grid, pull SD %.3g (median over Γ).' % best)
        if lim:
            clean = [r for r in lim if not _biased(r)]
            off = [r for r in lim if _biased(r)]
            L.append('- **The detection limit** (Γ₉₅, 5 %% false alarm, f = 1, all points, bulk fixed): %s.' % (
                '; '.join('`%s` %s c·Å' % (r['method'], _pm(r['gamma_95_A'], r['gamma_95_se'])) for r in clean)
                or 'no method without a bias at Γ = 0'))
            if off:
                L.append('- **Not usable as they stand** (a surface excess found where there is none): %s. Their '
                         'empirical threshold sits on that bias, which a user cannot know, so their Γ₉₅ (%s) is not a '
                         'limit a measurement could reach.' % (
                             '; '.join('`%s` %s c·Å at Γ = 0' % (r['method'], _pm(r['bias_gamma0_A'],
                                                                                  r['bias_gamma0_se'])) for r in off),
                             '; '.join('%s c·Å' % _n(r['gamma_95_A']) for r in off)))
        L.append('')
    return L


def _biased(r, n_se=BIAS_SE):
    """An answer row whose Gamma = 0 bias is more than ``n_se`` standard errors from 0."""
    b, e = _f(r.get('bias_gamma0_A')), _f(r.get('bias_gamma0_se'))
    return math.isfinite(b) and math.isfinite(e) and abs(b) > n_se * e


def _pair_stats(s, g_rows, mode='fixed', cr='all', f=1.0):
    by = {}
    for r in g_rows:
        if r['series'] == s and r['mode'] == mode and r['cal_range'] == cr and _f(r['f']) == f:
            by.setdefault((r['cal_method'], r['sample_method']), []).append(r)
    out = []
    for (mc, ms), rr in by.items():
        rm = [_f(r['rmse']) for r in rr if math.isfinite(_f(r.get('rmse')))]
        ps = [_f(r['pull_sd']) for r in rr if math.isfinite(_f(r.get('pull_sd')))]
        rb = [abs(_f(r['rel_bias'])) for r in rr if math.isfinite(_f(r.get('rel_bias')))]
        out.append((mc, ms, float(np.mean(rm)) if rm else math.nan, float(np.median(ps)) if ps else math.nan,
                    float(np.max(rb)) if rb else math.nan, rr[0]['errors']))
    return out


def _best_pair(s, g_rows):
    st = [x for x in _pair_stats(s, g_rows) if math.isfinite(x[2]) and HONEST[0] <= x[3] <= HONEST[1]
          and x[5] == 'stated']
    if not st:
        return None
    b = min(st, key=lambda x: x[2])
    return b[0], b[1], b[2], b[3]


def _calibration_section(s, ans, factors, methods):
    L = ['## %s: how long to count the calibration' % s, '']
    L.append('The SD of Γ̂ over the SD with a perfect calibration (the true A), against the calibration\'s counting '
             'time f, the method paired with itself, at Γ = %s c·Å and at each method\'s detection limit (its Γ₉₅ '
             'at f = 1, the SD ratio interpolated linearly in Γ between the grid\'s levels). That ratio is the '
             'calibration\'s share: 1 - 1 / ratio² of Γ̂\'s variance comes from it. In brackets, the calibration\'s '
             'median share of the stated variance. The calibration is long enough where the SD is within %d %% of '
             'the perfect one from that f on, judged by the ratio\'s upper bound (the ratio + 1.645 bootstrap SEs '
             'over the same replicates ≤ %.2f), so that a ratio below it by chance does not count; in fixed mode Γ = '
             '0 is one of the levels the ratio at the limit is interpolated between. With the bulk free in the sample, the calibration gives '
             'only the scale, Γ = α / A, so at Γ = 0 (α about 0) its share is 0 by construction: that row is "not '
             'applicable at Γ = 0" there, and the length is judged at Γ > 0.'
             % (', '.join('%g' % g for g in AT_GAMMAS), round(100 * (CLOSE - 1)), CLOSE))
    L.append('')
    for mode in MODES:
        for cr in CAL_RANGES:
            rows = _same(ans, s, mode, cr)
            if not rows:
                continue
            L.append('*bulk %s, calibration over %s*' % ('fixed from the calibration' if mode == 'fixed'
                                                         else 'free in the sample', 'every point' if cr == 'all'
                                                         else 'the points below the critical edge'))
            L.append('')
            head = (['method', 'at Γ (c·Å)', 'SD at Γ = 0, perfect calibration (c·Å)'] +
                    ['f = %g' % f for f in factors] + ['long enough from'])
            body = []
            for m in methods:
                mr = {_f(r['f']): r for r in rows if r['method'] == m}
                if not mr:
                    continue
                any_r = next(iter(mr.values()))
                for at in list(AT_GAMMAS) + ['limit']:
                    col = _at_key(at)
                    scol = col.replace('sd_ratio', 'share_cal_stated')
                    label = ('%g' % at) if at != 'limit' else 'the limit, %s' % _n(any_r.get('limit_f1_A'))
                    perfect = _n(any_r['sd_perfect_cal_A']) if at == 0 else ''
                    if any_r.get(col) == NA_FREE:
                        body.append(['`%s`' % m, label, perfect] + [NA_FREE] * len(factors) + [NA_FREE])
                        continue
                    cells = []
                    for f in factors:
                        r = mr.get(f)
                        x = _f(r.get(col)) if r is not None else math.nan
                        cells.append('–' if not math.isfinite(x) else '%.3f ± %s (%s %%)' % (
                            x, _n(r.get(col + '_se'), '%.2g'), _n(100 * _f(r.get(scol)), '%.2g')))
                    ef = _enough_f(ans, s, mode, cr, m, factors, at)
                    body.append(['`%s`' % m, label, perfect] + cells +
                                [('×%g' % ef) if math.isfinite(ef) else 'not in the grid'])
            L.append(_table(head, body))
            L.append('')
    L.append('Each cell: the SD of Γ̂ over the SD with a perfect calibration ± its bootstrap SE and, in brackets, '
             'the calibration\'s median share of the stated variance; "the limit" is the method\'s Γ₉₅ at f = 1 (c·Å), "–" where the '
             'grid does not reach it. The SD of Γ̂ itself at Γ = 0 (the sensitivity) is in the CSV beside this page.')
    L.append('')
    return L


def _pairing_section(s, g_rows, methods):
    L = ['## %s: which pairing of methods' % s, '']
    L.append('f = 1, the calibration over every point, the bulk fixed from it. Every pairing (calibration method, '
             'sample method): the mean RMSE of Γ̂ over the Γ grid (c·Å), the median pull SD over Γ (1 for honest '
             'errors) and the largest |relative bias| over Γ > 0. Ranked by the RMSE; a pairing is *honest* where its '
             'pull SD is within %g–%g and its errors are stated.' % HONEST)
    L.append('')
    st = sorted(_pair_stats(s, g_rows), key=lambda x: (x[2] if math.isfinite(x[2]) else math.inf))
    body = [['`%s`' % mc, '`%s`' % ms, _n(rm), _n(ps), _n(rb, '%.2g'), e,
             'yes' if (e == 'stated' and math.isfinite(ps) and HONEST[0] <= ps <= HONEST[1]) else 'no']
            for mc, ms, rm, ps, rb, e in st]
    L.append(_table(['calibration', 'sample', 'mean RMSE (c·Å)', 'pull SD', 'max |rel. bias|', 'errors', 'honest'],
                    body))
    L.append('')
    L.append('Per Γ, for the pairings of a method with itself (bias ± SE and SD in c·Å, pull SD):')
    L.append('')
    gammas = sorted({_f(r['gamma']) for r in g_rows if r['series'] == s})
    body = []
    for m in methods:
        cells = []
        for g in gammas:
            r = next((x for x in g_rows if x['series'] == s and x['mode'] == 'fixed' and x['cal_range'] == 'all'
                      and _f(x['f']) == 1.0 and x['cal_method'] == m and x['sample_method'] == m
                      and _f(x['gamma']) == g), None)
            cells.append('–' if r is None else '%s, %s, %s' % (_pm(r.get('bias'), r.get('bias_se')),
                                                               _n(r.get('sd')), _n(r.get('pull_sd'))))
        body.append(['`%s`' % m] + cells)
    L.append(_table(['method'] + ['Γ = %g' % g for g in gammas], body))
    L.append('')
    return L


def _limit_section(s, ans, d_rows, methods):
    L = ['## %s: the detection limit' % s, '']
    L.append('From the Γ = 0 curves (c·Å; f = 1, the method paired with itself): the stated false alarm (should be '
             '5 %), the empirical critical Γ̂, and Γ₅₀ and Γ₉₅ at 5 % false alarm (± bootstrap SE). Γ₉₅ is the '
             'detection limit.')
    L.append('')
    for mode in MODES:
        for cr in CAL_RANGES:
            rows = [r for r in _same(ans, s, mode, cr, 1.0)]
            if not rows:
                continue
            L.append('*bulk %s, calibration over %s*' % ('fixed from the calibration' if mode == 'fixed'
                                                         else 'free in the sample', 'every point' if cr == 'all'
                                                         else 'the points below the critical edge'))
            L.append('')
            body = [['`%s`' % r['method'], _pm(r['bias_gamma0_A'], r['bias_gamma0_se']),
                     _n(100 * _f(r['false_alarm_stated']), '%.3g') + ' %',
                     _n(r['critical_A']), _pm(r['gamma_50_A'], r['gamma_50_se']),
                     _pm(r['gamma_95_A'], r['gamma_95_se']), r['errors']] for r in rows]
            L.append(_table(['method', 'bias at Γ = 0', 'stated false alarm', 'critical Γ̂', 'Γ₅₀', 'Γ₉₅ (the limit)',
                             'errors'], body))
            L.append('')
    pw = [r for r in d_rows if r['series'] == s and r['mode'] == 'fixed' and r['cal_range'] == 'all'
          and _f(r['f']) == 1.0 and r['cal_method'] == r['sample_method']]
    if pw:
        keys = [k for k in pw[0] if k.startswith('power_')]
        L.append('The power behind them (bulk fixed, every point, f = 1): the share of curves above the critical Γ̂.')
        L.append('')
        L.append(_table(['method'] + ['Γ = %s' % k[6:] for k in keys],
                        [['`%s`' % r['sample_method']] + [_n(r[k], '%.2f') for k in keys] for r in pw]))
        L.append('')
    return L


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=None, help='the run\'s folder')
    ap.add_argument('--render', default=None, metavar='RUN', help='write the page and its CSV from a run\'s folder')
    ap.add_argument('--page', default=PAGE)
    ap.add_argument('--csv', default=CSV)
    ap.add_argument('--series', default=','.join(SERIES), help='comma-separated xrf_shootout XFNTR series')
    ap.add_argument('--methods', default=','.join(DEFAULT_METHODS), help='comma-separated method ids (any grid id)')
    ap.add_argument('--replicates', type=int, default=200)
    ap.add_argument('--gammas', default=','.join('%g' % g for g in GAMMAS), help='Gamma / c in Angstrom; include 0')
    ap.add_argument('--factors', default=','.join('%g' % f for f in FACTORS),
                    help="the calibration's counting time / the sample's")
    ap.add_argument('--bulk-photons', type=float, default=BULK_PHOTONS,
                    help="the bulk's line photons at Qz = %g in the sample's time" % REF_QZ)
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2), help='1: in this process')
    ap.add_argument('--chunk', type=int, default=10, help='replicates per task')
    ap.add_argument('--bootstrap', type=int, default=BOOTSTRAP, help='resamples for the detection limits\' SEs')
    ap.add_argument('--rows', action='store_true', help='also write estimates.csv: every estimate')
    a = ap.parse_args(argv)
    if a.render:
        render(a.render, a.page, a.csv)
        return
    if not a.out:
        ap.error('--out or --render is needed')
    run(a)


if __name__ == '__main__':
    main()
