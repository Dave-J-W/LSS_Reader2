"""A Bayesian fit of the line area (fitbench phase 4, task 3): the posterior of the line's photons under a Poisson
likelihood, sampled by a random-walk Metropolis chain, for each spectrum of a series.

    bayes_t(cond, spectra, counts, win='2', series='1', prior='flat', width='sum', esc='1')
        -> [(estimate, error) | None], one per spectrum, in counts

**The model is the reader's** (``peaks.fit_series``, as ``xrf_shootout.reader`` runs it for ``p1p3``): a Gaussian
on a quadratic over the main line ± ``win`` FWHM of the detector, with the Si escapes taken off.

- ``series=1``: the centre and width come from a fit of the series' sum, then each spectrum is sampled with them
  fixed. The sum's fit is this tool's own, by Poisson likelihood on the raw counts (``_centre_width``): the
  centre within the stated line ± half a detector FWHM (``POS_FWHM``, the bound of the template fit and of
  Sherpa), the width within 0.5-2 x the detector's. (The reader's own
  sum fit, run on the hard scatter, often finds the elastic's escape edge at the window's edge and fails.)
- ``series=0``: each spectrum's own fit gives them.
- ``width=detector``: the width is the detector's (the reader's P2); only the centre is fitted.
- ``esc=1``: the Si escape of what was counted 1.740 keV higher, Reed's fraction x the detector's ``escape``, is a
  fixed term of the model (``_escape``: exactly what the reader's P3, ``fluorescence.strip_escape``, takes off).
  It is added to the expected counts rather than taken off the data, so the data stay Poisson counts.

With the centre c and width fixed, the expected counts in channel i are

    mu_i = A g_i + b0 + b1 u_i + b2 u_i^2 + escape_i,

- g_i: the Gaussian of unit area, times the channel width (so A is in counts, as every engine reports);
- u_i = (x_i - c) / half the window (it keeps the three background terms of one size).

**The posterior** of (A, b0, b1, b2):

- the Poisson likelihood of the raw counts, sum(y log mu - mu);
- ``prior=flat``: uniform on A >= 0 and on the background terms;
- ``prior=jeffreys``: A^(-1/2) on A >= 0 (Jeffreys' prior of a Poisson rate), background uniform;
- a point where any mu_i <= 0 has no probability.

**The sampler** (``SAMPLER``): a plain random-walk Metropolis chain in all four parameters, one chain per
spectrum, 10 000 steps of which the first 2 000 are burn-in.

- The chain starts at the maximum of the likelihood (Fisher scoring, area >= 0).
- The first Gaussian proposal is the inverse Fisher information there, times 2.38^2/4 (the optimal scale of a
  random walk in 4 dimensions), so the walk moves in the posterior's own scale and correlations.
- During the burn-in only, the proposal is re-estimated 7 times from the chain's own spread (or shrunk 5 x where
  a block accepted under 5 %). It is fixed after the burn-in, so the kept chain is a plain Metropolis chain.
- The acceptance comes out near 0.3 at every count level tried (30 to 1e5 line photons).
- The chains of a series' spectra run side by side as arrays (one step for all spectra at once), which is
  what makes it fast: about 0.03-0.04 s a spectrum for a series of 10, 0.2 s for a spectrum alone.
- No marginalising and no Laplace approximation: the background is sampled, not profiled, so the interval
  carries the background's uncertainty exactly as the model states it.

**What it reports:** the posterior median of A as the estimate, and half the central 68 % interval
(16th to 84th percentile) as the error.

- The effective sample size of A's chain is estimated by Geyer's initial monotone sequence.
- A chain with fewer than ``SAMPLER['min_ess']`` (200) effective samples is run once more, afresh and
  ``SAMPLER['longer']`` steps long; if it is still short, the spectrum gives no number.
- ``bayes_fit`` returns the whole summary: median, interval, effective samples, acceptance, centre, width.

**The seed.** A condition has no seed of its own: the benches seed their draws by the condition's place in the
design, which the engines are not told. The chain's seed is derived from ``SEED_OFFSET``, what the fit is
told (the target, the stated line and detector FWHM) and the counts themselves (CRC-32 of each); not the
condition's description, which is a label, not something a fit is told. So the same input always gives the same
numbers, and different replicates of a condition do not share their random numbers.

**Never the truth:** the function reads the condition's line, detector FWHM and escape scale and target, and
the channels' nominal energies; nothing else.
"""
import math
import os
import sys
import zlib

import numpy as np

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from lss_core.fitcore import fluorescence as fluo        # noqa: E402

SEED_OFFSET = 20261130           # fixed: mixed into every chain's seed (see the module's docstring)
# steps: the chain's length; burn: the first steps, dropped; block: during the burn-in, the proposal is re-estimated
# from the chain's spread at the end of every block (7 times), then fixed for the rest; min_ess: the fewest
# effective samples of the area that give a number; longer: a chain short of min_ess is run once more, afresh and
# this long (from the same random stream), and gives no number only if it is still short; scale: the proposal's
# scale, times the covariance.
SAMPLER = dict(steps=10000, burn=2000, min_ess=200, longer=30000, scale=2.38 ** 2 / 4, block=250)
STUCK = 0.05                     # a burn-in block accepting fewer than this: the proposal shrinks 5 x instead
# The first proposal is the inverse Fisher information at the maximum. Where a channel's mu there is near 0 (low
# counts: the quadratic touches zero at an edge) that information is nearly singular and the walk would barely
# move, so mu is floored at this many counts for the first proposal only (the burn-in's re-estimates replace it).
MU_FLOOR = 0.5
POS_FWHM = 0.5                   # the centre within ± this many detector FWHM of the stated line
PRIORS = ('flat', 'jeffreys')
WIDTHS = ('sum', 'detector')
_GAUSS_SIGMA = 2 * math.sqrt(2 * math.log(2))           # FWHM / sigma


def _seed(cond, counts):
    told = '%r|%r' % (float(cond.line), float(cond.fwhm))
    key = [SEED_OFFSET, zlib.crc32(cond.target.encode('utf-8')), zlib.crc32(told.encode('utf-8'))]
    key += [zlib.crc32(np.ascontiguousarray(c, dtype=float).tobytes()) for c in counts]
    return key


def _design(x, centre, fwhm, half, step):
    s = fwhm / _GAUSS_SIGMA
    g = np.exp(-0.5 * ((x - centre) / s) ** 2) * step / (s * math.sqrt(2 * math.pi))
    u = (x - centre) / half
    return np.column_stack([g, np.ones_like(x), u, u * u])


def _log_post(theta, Y, A, O, colsum, prior):
    """Log posterior (up to a constant) of theta (K, 4) for the K spectra Y (K, n), each with its own design
    A (K, n, 4), fixed escape term O (K, n) and column sums colsum (K, 4); -inf where it has none (area < 0, or
    some mu <= 0)."""
    mu = np.matmul(A, theta[:, :, None])[:, :, 0] + O
    with np.errstate(divide='ignore', invalid='ignore'):
        lp = np.sum(Y * np.log(mu), axis=1) - np.sum(theta * colsum, axis=1)
        if prior == 'jeffreys':
            lp -= 0.5 * np.log(theta[:, 0])
    bad = (theta[:, 0] < 0) | (np.min(mu, axis=1) <= 0) | ~np.isfinite(lp)
    lp[bad] = -np.inf
    return lp


def _maximum(y, A, o, prior):
    """The maximum of the Poisson likelihood (mu = A theta + o) with the area >= 0 (Fisher scoring, active set on
    the area, step halving to keep every mu > 0). Returns (theta, inverse Fisher information there). For
    ``prior=jeffreys`` the start of the chain is the likelihood's maximum all the same (a point of the support,
    nudged off area = 0)."""
    w = 1.0 / np.sqrt(np.maximum(y, 1.0))
    theta = np.linalg.lstsq(A * w[:, None], (y - o) * w, rcond=None)[0]
    if theta[0] < 0:
        theta[0] = 0.0
    if np.any(A @ theta + o <= 0):
        theta = np.array([0.0, max(float(np.mean(y)), 0.5), 0.0, 0.0])
    colsum = A.sum(axis=0)

    def ll(t):
        mu = A @ t + o
        return -np.inf if np.any(mu <= 0) else float(y @ np.log(mu) - colsum @ t)
    cur = ll(theta)
    for _ in range(100):
        mu = A @ theta + o
        grad = A.T @ (y / mu - 1.0)
        info = (A / mu[:, None]).T @ A
        free = np.ones(4, bool)
        if theta[0] <= 0 and grad[0] <= 0:
            free[0] = False                      # A sits at its bound and wants to go below it
        d = np.zeros(4)
        d[free] = np.linalg.solve(info[np.ix_(free, free)], grad[free])
        if free[0] and theta[0] + d[0] < 0:      # stop at the bound
            d *= theta[0] / -d[0] if d[0] else 1.0
        t, new = theta + d, ll(theta + d)
        k = 0
        while not new >= cur and k < 40:
            d *= 0.5
            t, new = theta + d, ll(theta + d)
            k += 1
        if not new >= cur:
            break
        theta, gain = t, new - cur
        cur = new
        if gain < 1e-10:
            break
    mu = np.maximum(A @ theta + o, MU_FLOOR)
    info = (A / mu[:, None]).T @ A               # expected information, mu floored (see MU_FLOOR)
    cov = np.linalg.inv(info + 1e-12 * np.diag(np.diag(info)))
    if prior == 'jeffreys' and theta[0] <= 0:
        theta = theta.copy()
        theta[0] = 1e-3 * math.sqrt(max(cov[0, 0], 1e-12))
        if np.any(A @ theta + o <= 0):
            theta[1] += float(np.max(-(A @ theta + o))) + 1e-6
    return theta, cov


def _ess(chains):
    """Effective sample size of each row of ``chains`` (K, N): Geyer's initial monotone sequence on the
    autocorrelation (FFT)."""
    K, N = chains.shape
    x = chains - chains.mean(axis=1, keepdims=True)
    f = np.fft.rfft(x, n=2 * N, axis=1)
    acf = np.fft.irfft(f * np.conj(f), axis=1)[:, :N]
    var = acf[:, :1]
    out = np.full(K, float(N))
    for k in range(K):
        if var[k, 0] <= 0:
            out[k] = 0.0                         # a chain that never moved
            continue
        r = acf[k] / var[k, 0]
        m = (N - 1) // 2
        pairs = r[0:2 * m:2] + r[1:2 * m:2]
        neg = np.nonzero(pairs <= 0)[0]
        pairs = pairs[:neg[0]] if len(neg) else pairs
        pairs = np.minimum.accumulate(pairs)
        tau = -1.0 + 2.0 * float(np.sum(pairs))
        out[k] = N / max(tau, 1.0 / N)
    return out


def _root(cov):
    """A square root L (L L^T = cov) of a symmetric matrix, its eigenvalues kept above 1e-12 of the largest:
    the proposal's transform, safe where the information is nearly singular."""
    lam, v = np.linalg.eigh(0.5 * (cov + cov.T))
    lam = np.maximum(lam, 1e-12 * max(float(np.max(lam)), 1e-300))
    return v * np.sqrt(lam)


def _sample(Y, A, O, prior, rng, steps, burn, scale, block):
    """Random-walk Metropolis, one chain per spectrum (row of Y, design A[k]), all chains stepped together.
    Returns the chains of the line's area after burn-in (K, steps - burn), the acceptance rate per chain and the
    maxima."""
    K = len(Y)
    starts, chol = np.empty((K, 4)), np.empty((K, 4, 4))
    for k in range(K):
        t, cov = _maximum(Y[k], A[k], O[k], prior)
        starts[k] = t
        chol[k] = _root(scale * cov)
    colsum = A.sum(axis=1)
    theta = starts.copy()
    lp = _log_post(theta, Y, A, O, colsum, prior)
    kept = np.empty((K, steps - burn))
    trace = np.empty((K, burn, 4))
    acc = np.zeros(K)
    stage = np.zeros(K)
    for i0 in range(0, steps, block):
        if 0 < i0 < burn:                        # burn-in only: the proposal from the last block's spread
            rate = stage / block
            for k in range(K):
                emp = np.cov(trace[k, i0 - block:i0].T)
                if rate[k] < STUCK or not (np.all(np.isfinite(emp)) and np.all(np.diag(emp) > 0)):
                    chol[k] = chol[k] * 0.2
                else:
                    chol[k] = _root(scale * emp)
            stage[:] = 0
        n = min(block, steps - i0)
        step = np.einsum('kij,nkj->nki', chol, rng.standard_normal((n, K, 4)))
        logu = np.log(rng.random((n, K)))
        for j in range(n):
            prop = theta + step[j]
            lpp = _log_post(prop, Y, A, O, colsum, prior)
            take = logu[j] < lpp - lp
            theta[take] = prop[take]
            lp[take] = lpp[take]
            i = i0 + j
            if i < burn:
                trace[:, i] = theta
                stage += take
            else:
                kept[:, i - burn] = theta[:, 0]
                acc += take
    return kept, acc / (steps - burn), starts


def _centre_width(cond, x, total, escape, half, step, width='sum'):
    """The series step: the centre and FWHM of the Gaussian that, on the quadratic, best fits ``total`` (the
    series' sum, or one spectrum) by Poisson likelihood, the line's area and background profiled out. Started at
    the condition's line and detector FWHM; bounded to the line ± ``POS_FWHM`` FWHM and to 0.5-2 x the FWHM (Nelder-Mead
    in those bounds). ``width=detector``: the FWHM is the detector's, only the centre is fitted. ``escape``: the
    fixed escape term in the window (zeros without it)."""
    from scipy.optimize import minimize
    line, fw = cond.line, cond.fwhm
    lo, hi = line - POS_FWHM * fw, line + POS_FWHM * fw

    def nll(p):
        A = _design(x, p[0], p[1] if len(p) > 1 else fw, half, step)
        t, _ = _maximum(total, A, escape, 'flat')
        mu = A @ t + escape
        return float(np.sum(mu) - total @ np.log(mu))
    if width == 'detector':
        r = minimize(nll, [line], method='Nelder-Mead', bounds=[(lo, hi)],
                     options=dict(xatol=1e-5, fatol=1e-6, maxiter=200))
        return float(r.x[0]), float(fw)
    r = minimize(nll, [line, fw], method='Nelder-Mead', bounds=[(lo, hi), (0.5 * fw, 2.0 * fw)],
                 options=dict(xatol=1e-5, fatol=1e-6, maxiter=400))
    return float(r.x[0]), float(r.x[1])


def _escape(e, c, scale):
    """The Si escape counts in each channel, from the counts themselves: what ``fluorescence.strip_escape`` (the
    reader's P3) takes off, Reed's fraction x ``scale`` of the counts 1.740 keV above."""
    d = np.column_stack([e, c, np.sqrt(np.maximum(c, 0.0))])
    return c - fluo.strip_escape(d, scale)[:, 1]


def _check(series, prior, width, esc):
    for name, v, allowed in (('series', series, ('0', '1')), ('prior', prior, PRIORS), ('width', width, WIDTHS),
                             ('esc', esc, ('0', '1'))):
        if v not in allowed:
            raise ValueError('%s %r: use one of %s' % (name, v, ', '.join(allowed)))


def bayes_fit(cond, spectra, counts, win='2', series='1', prior='flat', width='sum', esc='1'):
    """The posterior summary per spectrum: dict(median, lo, hi, ess, accept, centre, fwhm, ok, why). ``lo`` and
    ``hi`` are the 16th and 84th percentiles of the line's photons."""
    _check(series, prior, width, esc)
    e = np.asarray(spectra[0].energy, float)
    half = float(win) * cond.fwhm
    box = (e >= cond.line - half) & (e <= cond.line + half)
    x = e[box]
    step = float(np.median(np.abs(np.diff(e))))
    counts = [np.asarray(c, float) for c in counts]
    Y = np.array([c[box] for c in counts])
    if esc == '1':
        O = np.array([_escape(e, c, cond.detector.escape)[box] for c in counts])
    else:
        O = np.zeros_like(Y)
    if series == '1':
        shapes = [_centre_width(cond, x, Y.sum(axis=0), O.sum(axis=0), half, step, width)] * len(counts)
    else:
        shapes = [_centre_width(cond, x, y, o, half, step, width) for y, o in zip(Y, O)]
    rng = np.random.default_rng(_seed(cond, counts))
    A = np.array([_design(x, c, f, half, step) for c, f in shapes])
    kept, acc, _ = _sample(Y, A, O, prior, rng, SAMPLER['steps'], SAMPLER['burn'], SAMPLER['scale'],
                           SAMPLER['block'])
    ess = _ess(kept)
    q = np.percentile(kept, [16, 50, 84], axis=1)
    short = np.nonzero(ess < SAMPLER['min_ess'])[0]
    if len(short) and SAMPLER['longer'] > SAMPLER['steps']:       # once: a longer chain for those short of samples
        k2, a2, _ = _sample(Y[short], A[short], O[short], prior, rng, SAMPLER['longer'], SAMPLER['burn'],
                            SAMPLER['scale'], SAMPLER['block'])
        ess[short], acc[short] = _ess(k2), a2
        q[:, short] = np.percentile(k2, [16, 50, 84], axis=1)
    out = []
    for k, (centre, fwhm) in enumerate(shapes):
        ok = bool(ess[k] >= SAMPLER['min_ess'])
        out.append(dict(median=float(q[1, k]), lo=float(q[0, k]), hi=float(q[2, k]), ess=float(ess[k]),
                        accept=float(acc[k]), centre=centre, fwhm=fwhm, ok=ok,
                        why='' if ok else 'only %.0f effective samples (fewer than %d)' % (ess[k], SAMPLER['min_ess'])))
    return out


def bayes_t(cond, spectra, counts, win='2', series='1', prior='flat', width='sum', esc='1'):
    """The tuned tools' signature: [(posterior median, half the central 68 % interval) | None], in counts. A
    spectrum whose chain has too few effective samples, or a series whose fit fails, gives None."""
    _check(series, prior, width, esc)
    try:
        res = bayes_fit(cond, spectra, counts, win, series, prior, width, esc)
    except (ValueError, np.linalg.LinAlgError, FloatingPointError):
        return [None] * len(counts)
    return [None if not r['ok'] else (r['median'], 0.5 * (r['hi'] - r['lo'])) for r in res]
