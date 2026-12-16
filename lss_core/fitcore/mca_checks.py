"""Checks of an MCA spectrum that the fits do not make (#408). GUI-free; each returns a plain message, '' when
all is well, for Fit lines to report.

- ``chann_mismatch(par, n_channels)``: SPEC's ``#@CHANN n first last reduction`` header against the number of
  channels the spectrum holds; ``chann_series(pars, n_channels)`` the same over a series, each message once. Fit
  lines reports it (the window's Messages; ``FluorescenceResult.checks`` in a script).
- ``channel_width_pattern(counts)``: a periodic pattern in the channel widths (period 2, 3, 4 or 8), tested on a
  series' sum of RAW counts, where the counts are high. Fit lines does not call it. #419 rebuilt its masks and
  its scatter estimate after it failed on a real high-count spectrum with a known period-4 pattern (the
  curvature-significance mask left too few channels; with that mask off the dispersion check refused). The new
  test is measured on synthetic spectra like that one (``synthetic.mca_widths``, below); it has still to be
  checked on the real one.

The width test. Some readouts' ADC channels alternate in width with a short period, so a smooth spectrum's
counts per channel carry a periodic modulation c_i = s_i (1 + a_(i mod p)). Beside the pattern, every channel's
width may be off at random by a little (an ADC's differential non-linearity), which at high counts outweighs
Poisson's scatter: 0.3 % of 1e5 counts is 300, Poisson's 316. The method:

1. A smooth version m of the counts: the centred 2x24 moving average (25 channels, end weights 1/48). 24 is a
   multiple of every period tested, so m averages any such pattern out exactly and keeps straight lines exactly.
2. The high-passed counts d = c - m. Each class k mod p gives D_k = sum of w_i d_i over the class, and
   x_k = D_k / S_k with S_k = sum of w_i m_i: the class's fractional excess (w: step 5).
3. d is linear in the counts, so the covariance of the D_k is exact for a given Var(c_j):
   Cov(D_k, D_l) = sum_j Var(c_j) H_k(j) H_l(j), with H_k the class's weights convolved with the filter, and
   Var(c_j) = v m_j + tau m_j^2: Poisson's (v = 1 for raw counts) and the random widths' (tau, step 7). The
   neighbours' noise that d shares is accounted for, not ignored. This needs raw counts. Counts that are not
   whole numbers are refused; whole numbers whose scatter is not Poisson (a spectrum multiplied by 2, a rounded
   dead-time factor) are recognised by their dispersion (step 7) and refused too. For such data, give
   ``variance_scale`` (v); both refusals are then skipped.
4. chi2 of the x_k against a common value b, fitted by generalised least squares, with p - 1 dof. The test is
   against a common value rather than against 1: a peak's curvature makes m differ from s by a slowly varying
   amount that is nearly the same for every class, and b absorbs it, as it absorbs the mean width.
5. The channels: m at least ``min_counts``, at least 24 channels from either end (so that no channel's d, nor its
   variance, reaches the ends, where m is not defined: an overflowing last channel or a spike in the first one
   stays out), not steep, and not narrow. A line leaks into the classes: a Gaussian of sigma s channels puts a
   fraction exp(-2 pi^2 s^2 / p^2) of its counts at the pattern's frequency 1/p (below 1e-6 at p = 8 for s >= 7,
   0.7 at s = 1). Two criteria, each widened by HALF + 4 channels:
   - steep: the relative second difference of a 9-channel average, at lag 4, above ``max_curvature`` (0.3);
   - narrow: windows of the band filter F whose output is above ``max_curvature_z`` (5) times its standard
     deviation (Var(c_j) of step 3), wherever m is defined. F is (1 - z^p)^4 for each tested period that
     divides no other (8 and 3 by default: 45 channels), times (1 - z) until its zero at frequency 0 has order
     8: it is blind to every tested pattern times a cubic and to every polynomial of degree 7, so it sees what
     leaks (narrow lines, sharp edges) and not what does not. A line of sigma 15 channels or more is flat to it
     even at 1e9 counts and is kept; a narrow line low on the background (sigma 1, half the background high)
     is masked (the #408 tests, at 1e8 counts).
   The weights w are 1 inside the kept channels and fall to 0 over 48 channels at each edge (the kept channels
   eroded by 24, smoothed by a 49-channel Hann window), so that the mask's edges do not leak either.
   Before #419 the narrow criterion was the second difference of m at lag 12 over its Poisson standard
   deviation: at high counts every wide line was significant, and it kept 39, 30 and 22 % of the channels of
   ``synthetic.mca_widths`` at 1e7, 1e8 and 1e9 counts (median; now 94 to 99 %).
6. A period is significant when its p-value is below ``alpha`` / (number of periods) (Bonferroni) and its largest
   class amplitude is at least ``min_amplitude``. The reported period is the smallest q among the least common
   multiples of the significant ones (a pattern of period 4 plus one of period 3 repeats every 12) that
   explains each of them: for every significant p, the period-gcd(p, q) pattern fitted to p's classes leaves
   no significant residual (p-value at least the same Bonferroni level, or no class off by ``min_amplitude``).
   So a pure period-2 pattern (also significant as 4 and 8) is reported as 2, widths +3, -1, +1, -3 % (a
   period-2 part plus a period-4 one) as 4, and periods 3 and 4 together as 12 (fitted though not tested). The
   classes of q itself are fitted only for the period reported: a line of sigma 9 channels puts 6 % of its
   counts at frequency 1/24, so the 24 classes of an earlier version reported 3 and 4 as 24. A p-value that
   underflows is printed as p < 1e-300.
7. The scatter, from G = F (1 - z)^4 (49 channels, blinder than F to wide structure). Over the windows inside
   the kept channels, r = (G c)^2 / sum G^2 m is (phi + tau u) chi2(1) with u = sum G^2 m^2 / sum G^2 m (about
   the window's counts per channel): phi is the counts' scatter over Poisson's (``dispersion``), tau the random
   widths' variance (``width_scatter`` = sqrt(tau)). Both are fitted by Fisher scoring, each r cut at 9 times
   its predicted scale (robust to what the filter lets through of a line); the windows overlap, so the
   variances are those of independent windows times kappa = 1 + 2 sum of G's squared autocorrelations (10.9).
   - tau is *measured* when above 4 standard errors (at 1e9 counts on ``synthetic.mca_widths``: 0.22 to 0.37 %
     for 0.3 %; at 1e8 not yet). Then phi is the fit's intercept; else the mean of r over all windows, which
     then holds any width scatter (median 1.19 at 1e8, up to 1.5). Where every channel has many counts (1e9)
     the intercept is an extrapolation: 0.54 to 2.2 over 200 seeds of raw counts.
   - Raw counts are refused as scaled when the scatter at low counts is outside 0.7 to 1.4 beyond doubt: the
     intercept 2 standard errors either way when tau is measured; else where two bounds agree, the mean of r
     down to it less the largest width scatter the counts allow (tau plus 2 standard errors, at most (1 %)^2)
     times the mean u, and the intercept 2 standard errors either way.
   - The test's variance: v = phi when tau is measured (never below Poisson's 1), else 1, for raw counts;
     ``variance_scale`` otherwise. tau is fitted again with phi = v and taken one standard error high (at most
     (1 %)^2 unless measured): a width scatter the counts measure only roughly makes the test cautious, not
     bold (with tau itself a twin's p-values fell below 0.05 up to twice as often as they should).
   Before #419 the dispersion was the median of a lag-24 fourth difference, which the structure of a real
   spectrum at 25 to 100 channels and the random widths raised to 3 to 900 times Poisson's on
   ``synthetic.mca_widths`` with the narrow mask off, so raw counts were refused.

Measured (``python -m fitstudies.mca_width_study``, 200 seeds of ``synthetic.mca_widths`` at each of 1e7, 1e8 and 1e9
counts: a period-4 pattern of +2, -1, -2, +1 % drifting by +-30 %, random widths of 0.3 %): period 4 found in
200 of 200 at each level, never 8, none refused, largest class error 0.0025, 0.0011 and 0.0008; on the
pattern-free twins, with and without the random widths, no false alarm in 200 at any level (95 % upper bound
0.018; the nominal level is at most 1e-3), each period's p-values below 0.05 in 4 to 13 of 200 (10 expected).
The check before #419, on the same spectra: with its masks, period 4 in 199, 199 and 168 of 200 (32 refused at
1e9) on 39 to 22 % of the channels; masks off, all refused; masks off and the refusal bypassed, period 8 in 1,
22 and 177 of 200, and at 1e9 periods 2 and 3 below the Bonferroni level in 86 and 137 of 200. Twice the raw
counts are still refused (30 of 30 seeds at 1e7 and 1e8, 21 of 30 at 1e9, where no channel has few counts and
the low-count scatter is an extrapolation). About 5 ms a spectrum.
"""
import math

import numpy as np
from scipy import stats

HALF = 12                         # the 2x24 moving average spans 25 channels
_LCM = 24                         # a multiple of 2, 3, 4, 8
_DISPERSION = (0.7, 1.4)          # raw counts: refused when their scatter at low counts lies beyond this range
_BAND_ORDER = 4                   # the band filter's zeros at every pattern frequency (and 8 at frequency 0)
_TAPER = 24                       # channels over which the weights rise from 0 to 1 at each edge of the kept ones
_MEDIAN_CHI2_1 = float(stats.chi2.ppf(0.5, 1))
_TAU_CAP = 0.01 ** 2              # a width scatter the counts cannot measure is held to at most 1 % per channel
_MEASURED = 4.0                   # the width scatter is measured when above this many standard errors
_CUT = 9.0                        # the scatter's means take e/A at most 9 times the scale (|z| 3)
# min(X, 9) for X ~ chi2(1): its mean, and n times the relative variance of a mean of n of them
_CUT_MEAN = float(stats.chi2.cdf(_CUT, 3) + _CUT * stats.chi2.sf(_CUT, 1))
_CUT_REL_VAR = float((3.0 * stats.chi2.cdf(_CUT, 5) + _CUT ** 2 * stats.chi2.sf(_CUT, 1)) / _CUT_MEAN ** 2 - 1.0)


def _number(x):
    try:
        return int(float(x))
    except (TypeError, ValueError, OverflowError):
        return None


def _chann(par):
    """``par['Chann']`` as a list of four ints or None (a field missing or not a finite number), or None when
    there is no header or no field of it is a number."""
    raw = par.get('Chann') if isinstance(par, dict) else None
    if raw is None or isinstance(raw, str):
        return None
    try:
        v = [_number(x) for x in list(raw)[:4]]
    except TypeError:
        return None
    if all(x is None for x in v):
        return None
    return v + [None] * (4 - len(v))


def chann_mismatch(par, n_channels):
    """'' or a plain message when SPEC's ``#@CHANN n first last reduction`` (``par['Chann']``, as
    ``mca_routines.mcaread`` keeps it, a field it could not read as None) disagrees with the ``n_channels`` the
    spectrum holds. The count is compared whenever it is there; first to last whenever both are. No header: ''."""
    v = _chann(par)
    if v is None:
        return ''
    n, first, last, red = v
    held = int(n_channels)
    notes = []
    r = 1
    if red is not None:
        if red > 0:
            r = red
        else:
            notes.append('#@CHANN gives a reduction of %d, which is not possible; it is taken as 1.' % red)
    wrong = []
    if n is not None and n != held:
        wrong.append('its count is %d' % n)
    if first is not None and last is not None:
        span = (last - first) // r + 1
        if span != held:
            wrong.append('first %d to last %d%s gives %d' % (first, last, ' by %d' % r if r != 1 else '', span))
    f = first if first is not None else 1
    head = ' '.join('?' if x is None else str(x) for x in v)
    msg = ''
    if wrong:
        msg = ('#@CHANN %s disagrees with the spectrum, which holds %d channels: %s. The reader numbers the '
               'channels one by one from %s (#353), %d to %d; if the header or the spectrum is wrong, the energies '
               'may be shifted or stretched.'
               % (head, held, '; '.join(wrong), 'first = %d' % first if first is not None else
                  '1 (no first channel in the header)', f, f + held - 1))
    if r != 1:
        notes.append('#@CHANN gives a reduction of %d: the spectrum\'s channels are the unreduced channels %d, %d, '
                     '..., %d, but the reader numbers them one by one (%d, %d, ..., %d), so a calibration made on '
                     'unreduced channel numbers puts the energies wrong.'
                     % (r, f, f + r, f + (held - 1) * r, f, f + 1, f + held - 1))
    return ' '.join([msg] + notes if msg else notes)


def chann_series(pars, n_channels):
    """``chann_mismatch`` over a series: ``pars`` and ``n_channels`` per spectrum (each spectrum's header against
    its own count). One string, '' when all is well: each distinct message once, in the order met, with
    '(k of n spectra)' after it when it does not concern them all. What Fit lines reports (#408)."""
    pars, counts = list(pars), list(n_channels)
    seen = {}
    for p, n in zip(pars, counts):
        m = chann_mismatch(p, n)
        if m:
            seen[m] = seen.get(m, 0) + 1
    total = len(pars)
    return ' '.join(m if k == total else '%s (%d of %d spectra)' % (m, k, total) for m, k in seen.items())


def _kernel():
    g = np.full(2 * HALF + 1, 1.0 / _LCM)
    g[0] = g[-1] = 0.5 / _LCM
    return g


def _smooth(c, length):
    """Centred 2xlength moving average (length even), NaN where it does not fit."""
    h = length // 2
    g = np.full(length + 1, 1.0 / length)
    g[0] = g[-1] = 0.5 / length
    out = np.full(len(c), np.nan)
    if len(c) > length:
        out[h:len(c) - h] = np.convolve(c, g, mode='valid')
    return out


def _widen(bad, w):
    return np.convolve(bad.astype(float), np.ones(2 * w + 1), mode='same') > 0 if bad.any() else bad


def _base(c, m, min_counts, max_curvature):
    """The channels the test may use before the narrow places are looked for: m defined and at least
    ``min_counts``, at least 24 channels from either end, and not steep."""
    n = len(c)
    ok = np.isfinite(m) & (np.nan_to_num(m) >= min_counts)
    ok[:2 * HALF] = ok[n - 2 * HALF:] = False       # no d (nor its variance) that reaches where m is NaN
    # steep: relative second difference of a 9-channel average, where that average has counts
    s9 = _smooth(c, 8)
    k = np.full(n, np.nan)
    with np.errstate(divide='ignore', invalid='ignore'):
        k[4:n - 4] = np.abs(s9[8:] - 2 * s9[4:n - 4] + s9[:n - 8]) / s9[4:n - 4]
    bad = (np.nan_to_num(s9) >= min_counts) & ~(np.nan_to_num(k, nan=np.inf) <= max_curvature)
    return ok & ~_widen(bad, HALF + 4)


def _band(periods):
    """The band filter F: (1 - z^p)^4 for each tested period that divides no other one (8 and 3 for the default
    periods: 45 channels, 25 taps), times (1 - z) as often as it takes to make its zero at frequency 0 of order 8.
    Its output is free of any polynomial of degree 7 and of any tested pattern times a cubic. Unit norm."""
    top = sorted({p for p in periods if not any(q != p and q % p == 0 for q in periods)})
    f = np.array([1.0])
    for p in top:
        x = np.zeros(p + 1)
        x[0], x[-1] = 1.0, -1.0
        for _ in range(_BAND_ORDER):
            f = np.convolve(f, x)
    for _ in range(max(0, 2 * _BAND_ORDER - _BAND_ORDER * len(top))):
        f = np.convolve(f, [1.0, -1.0])
    return f / np.sqrt(np.sum(f ** 2))


def _scatter(e, A, B, sel, kappa, phi=None):
    """The two parts of the counts' variance, Var(G c) = phi A + tau B, over the windows ``sel`` (e = (G c)^2,
    A = sum G^2 m, B = sum G^2 m^2). None with fewer than 50 windows. Else a dict:

    - ``pooled``, ``se_pooled``: the scale with tau = 0 (the cut mean of r below), and ``u_mean``, the mean u;
    - ``phi``, ``tau``, ``se_phi``, ``se_tau``: the two-part fit (``pooled`` and 0 when its tau is not above 0;
      tau alone, with phi = 1, when its intercept is not);
    - ``measured``: tau above _MEASURED standard errors.

    ``phi`` given: dict(phi, tau, se_tau, measured), tau alone, held to at most _TAU_CAP unless measured.

    Fisher scoring, window by window: r = e / A is (phi + tau u) chi2(1) with u = B / A (about the window's counts
    per channel). Each r is cut at 9 times its predicted scale and divided by what the cut leaves of chi2(1)'s
    mean (robust to what the filter lets through of a line), then fitted by least squares with weights
    1 / (phi + tau u)^2. The windows overlap, so the variances are those of independent windows times ``kappa``
    (the filter's 1 + 2 sum of its squared autocorrelations; on synthetic spectra the spread of tau from seed to
    seed is 0.9 to 1.25 times the standard error this gives)."""
    i = np.flatnonzero(sel & (A > 0))
    if len(i) < 50:
        return None
    r, u = e[i] / A[i], B[i] / A[i]
    q = kappa * _CUT_REL_VAR

    def solve(ph, ta, free_ph, free_ta):
        """Fisher scoring of the free ones of (phi, tau) from (ph, ta); (phi, tau, se_phi, se_tau), None when
        the two cannot be told apart."""
        for _ in range(8 if free_ph and free_ta else 6):
            pred = np.maximum(ph + ta * u, 1e-6)
            y = pred * np.minimum(r / pred, _CUT) / _CUT_MEAN          # cut; the cut's bias undone
            wt = 1.0 / pred ** 2
            s0, s1, s2 = wt.sum(), (wt * u).sum(), (wt * u * u).sum()
            if free_ph and free_ta:
                det = s0 * s2 - s1 * s1
                if not det > 0:
                    return None
                sy, suy = (wt * y).sum(), (wt * u * y).sum()
                ta, ph = (s0 * suy - s1 * sy) / det, (s2 * sy - s1 * suy) / det
            elif free_ta:
                ta = max((wt * u * (y - ph)).sum() / s2, 0.0)
            else:
                ph = max((wt * (y - ta * u)).sum() / s0, 1e-6)
            if free_ta and not ta > 0:
                return float(ph), 0.0, 0.0, 0.0
        if free_ph and free_ta:
            return float(ph), float(ta), math.sqrt(q * s2 / det), math.sqrt(q * s0 / det)
        if free_ta:
            return float(ph), float(ta), 0.0, math.sqrt(q / s2)
        return float(ph), float(ta), math.sqrt(q / s0), 0.0

    if phi is not None:
        _, ta, _, se_ta = solve(float(phi), 0.0, False, True)
        measured = ta > _MEASURED * se_ta
        return dict(phi=float(phi), tau=ta if measured else min(ta, _TAU_CAP), se_tau=se_ta, measured=measured)
    pooled, _, se0, _ = solve(max(float(np.median(r)) / _MEDIAN_CHI2_1, 1e-6), 0.0, True, False)
    out = dict(pooled=pooled, se_pooled=se0, u_mean=float(np.mean(u)), phi=pooled, tau=0.0, se_phi=se0,
               se_tau=0.0, measured=False)
    s = solve(pooled, 0.0, True, True)
    if s is None or not s[1] > 0:
        return out
    ph, ta, se_ph, se_ta = s
    if not ph > 0:                                  # the excess so large that the intercept is lost: Poisson's
        ph, ta, se_ph, se_ta = solve(1.0, 0.0, False, True)
    out.update(phi=ph, tau=ta, se_phi=se_ph, se_tau=se_ta, measured=ta > _MEASURED * se_ta)
    return out


def _taper(kept, t=None):
    """Weights in [0, 1]: the kept channels eroded by t, smoothed by a Hann window of 2t + 1 channels. 0 outside the
    kept channels, rising smoothly over 2t channels at each edge of them."""
    t = _TAPER if t is None else t
    k = kept.astype(float)
    core = np.convolve(k, np.ones(2 * t + 1), mode='same') > 2 * t + 0.5
    h = np.hanning(2 * t + 3)[1:-1]
    w = np.convolve(core.astype(float), h / h.sum(), mode='same')
    return np.clip(w, 0.0, 1.0) * kept


def _period_stats(c, m, w, p, first, var):
    """(x, V): each class's fractional excess x_k = D_k / S_k with D_k = sum of w d over the class and S_k = sum of
    w m, and their covariance for Var(c_j) = ``var``."""
    g = _kernel()
    m0 = np.nan_to_num(m)
    d = c - m0
    idx = (np.arange(len(c)) + first) % p
    D, S, H = np.zeros(p), np.zeros(p), []
    for k in range(p):
        ind = w * (idx == k)
        D[k], S[k] = (d * ind).sum(), (m0 * ind).sum()
        H.append(ind - np.convolve(ind, g, mode='same'))   # g is symmetric: D's dependence on each c_j
    H = np.array(H)
    # einsum without BLAS, not `@`: with OPENBLAS_CORETYPE=Haswell (CI's pin, #407) OpenBLAS 0.3.34 segfaults in
    # this (p x 4096) @ (4096 x p) product on AMD EPYC Zen 4/5 runners (9V74: 12 of 12 runs of test_mca_checks;
    # 9V45: at p = 24, contiguous or not); p <= 24, so it costs nothing.
    C = np.einsum('ik,jk->ij', H * var, H, optimize=False)
    if np.any(S <= 0):
        return None
    return D / S, C / np.outer(S, S)


def _gls(x, V, M):
    """chi2 of x against M theta, theta fitted by generalised least squares."""
    Vi = np.linalg.pinv(V, rcond=1e-12, hermitian=True)
    A = M.T @ Vi @ M
    th = np.linalg.solve(A, M.T @ Vi @ x)
    r = x - M @ th
    return float(r @ Vi @ r), th


def _fmt_p(pv):
    return 'p < 1e-300' if pv < 1e-300 else 'p = %.1g' % pv


def channel_width_pattern(counts, periods=(2, 3, 4, 8), alpha=1e-3, min_amplitude=0.003, min_counts=20.0,
                          max_curvature=0.3, max_curvature_z=5.0, first=0, variance_scale=None):
    """Test a spectrum of RAW counts (best a series' sum; a 2-D array is summed over its first axis) for a
    periodic pattern in its channel widths. ``first``: the number of the first channel, so that the classes are
    numbered by channel number mod p. ``variance_scale``: None (raw counts: refused unless they are whole
    numbers with Poisson scatter), or the factor v in Var(c_j) = v * c_j for counts that are not raw.

    Returns dict(found, period, amplitude, significance, message, tests, dispersion, width_scatter, weights,
    refused): ``amplitude`` the fractional excess of each class (channel number mod period) over their common
    value, ``significance`` the p-value of the reported period (before Bonferroni), ``tests`` {p: (chi2, dof,
    p-value, largest |amplitude|)} for every period (and for the least common multiples of significant ones that
    were fitted though not tested, such as 12), ``dispersion`` the scatter of the counts over Poisson's where the
    counts are low (about 1 for raw counts; where the width scatter is not measured, the mean scatter, which then
    holds it: step 7 of the module's docstring), ``width_scatter`` the random scatter of the channels' widths
    that the counts' excess scatter at high counts gives (0 unless measured: above 4 standard errors; the test
    allows for it either way), ``weights`` the weight of each channel in the class sums (0 where it was not used;
    None when the test was not made), ``refused`` True when the counts are not raw counts (``message`` says why).
    Not found: period None, amplitude None, and message '' unless refused. ``max_curvature`` and
    ``max_curvature_z`` are the steep and narrow masks' thresholds (step 5)."""
    c = np.asarray(counts, dtype=float)
    if c.ndim == 2:
        c = c.sum(axis=0)
    c = np.nan_to_num(c.ravel())
    out = dict(found=False, period=None, amplitude=None, significance=None, message='', tests={},
               dispersion=None, width_scatter=None, weights=None, refused=False)
    if any(_LCM % p for p in periods):
        raise ValueError('periods must divide %d' % _LCM)
    raw = variance_scale is None
    vscale = 1.0 if raw else float(variance_scale)
    if raw and (np.any(c < 0) or np.any(c != np.round(c))):
        out.update(refused=True, message='The channel-width test needs raw counts (whole numbers); these are not, '
                   'so it was not made. Give it the raw counts, or the variance scale of these.')
        return out
    F = _band(periods)                              # finds narrow places
    G = np.convolve(F, [1.0, -4.0, 6.0, -4.0, 1.0])    # the same and blinder to wide ones: measures the scatter
    G /= np.sqrt(np.sum(G ** 2))
    if len(c) < max(4 * _LCM, len(G) + 4 * HALF + 1):
        return out
    m = _smooth(c, _LCM)
    m0 = np.nan_to_num(m)
    base = _base(c, m, min_counts, max_curvature)

    def band(f):
        """The filter's output squared in every window of len(f) channels, the two parts of its variance, and
        which windows lie inside a set of channels."""
        e = np.convolve(c, f, mode='valid') ** 2
        a = np.convolve(m0, f * f, mode='valid')
        b = np.convolve(m0 * m0, f * f, mode='valid')
        return e, a, b, lambda kept: np.convolve(kept.astype(float), np.ones(len(f)), mode='valid') > len(f) - 0.5

    eF, aF, bF, inF = band(F)
    eG, aG, bG, inG = band(G)
    kappa = float(np.sum(np.correlate(G, G, mode='full') ** 2))

    def scatter(kept):
        """The scatter of G's output over the windows inside ``kept``: the dispersion, the range the scale at low
        counts may lie in (what the refusal judges), and the variance Var(c_j) = v m_j + tau m_j^2 the test uses.

        Width scatter measured: the dispersion is the two-part fit's intercept, its range 2 standard errors
        either way, and v that intercept (never below Poisson's 1) for raw counts. Not measured: the dispersion
        is the pooled mean, which then holds any excess; the range is where two bounds agree, the pooled mean
        down to it less the largest width scatter the counts allow (the slope plus 2 standard errors, at most
        _TAU_CAP) times the mean u, and the intercept 2 standard errors either way; v is 1 for raw counts.
        Either way ``variance_scale`` replaces v, and tau is refitted with v.
        ``tau_test``, the tau of the test's variance, is that tau plus one standard error (at most _TAU_CAP
        unless measured): a width scatter the counts measure only roughly makes the test cautious, not bold
        (with tau itself, a twin's p-values fell below 0.05 up to twice as often as they should)."""
        s = _scatter(eG, aG, bG, inG(kept), kappa)
        if s is None:
            return dict(dispersion=None, lo=None, hi=None, v=vscale, tau=0.0, tau_test=0.0, measured=False)
        k = 2.0 * s['se_phi']
        if s['measured']:
            disp = s['phi']
            lo, hi, v = disp - k, disp + k, max(1.0, disp)
        else:
            disp = s['pooled']
            lo = max(disp - min(s['tau'] + 2.0 * s['se_tau'], _TAU_CAP) * s['u_mean'], s['phi'] - k)
            hi, v = min(disp, s['phi'] + k), 1.0
        v = v if raw else vscale
        t = _scatter(eG, aG, bG, inG(kept), kappa, v)
        up = t['tau'] + t['se_tau']
        return dict(dispersion=disp, lo=lo, hi=hi, v=v, tau=t['tau'], measured=t['measured'],
                    tau_test=up if t['measured'] else min(up, _TAU_CAP))

    s = scatter(base)
    v, tau = s['v'], s['tau']                       # the narrow places are judged against the scatter found
    # narrow places: windows whose output is significant beyond the scatter found, wherever m is defined (a narrow
    # line beside a steep place is found too)
    with np.errstate(divide='ignore', invalid='ignore'):
        z = np.sqrt(eF / (v * aF + tau * bF))
    hot = inF(np.isfinite(m)) & (np.nan_to_num(z) > max_curvature_z)
    narrow = np.zeros(len(c), bool)
    if hot.any():
        narrow = _widen(np.convolve(hot.astype(float), np.ones(len(F)), mode='full') > 0, HALF + 4)
    kept = base & ~narrow
    w = _taper(kept)
    if w.sum() < 4 * _LCM:
        return out
    s = scatter(kept)
    v, tau = s['v'], s['tau']
    phi = out['dispersion'] = s['dispersion']
    if raw and phi is not None and (s['lo'] > _DISPERSION[1] or s['hi'] < _DISPERSION[0]):
        out.update(refused=True, message='The channel-width test needs raw counts: these scatter %.2f times as much '
                   'as Poisson counts would (raw counts give 1), so they look scaled, and the test was not made.'
                   % phi)
        return out
    out.update(width_scatter=math.sqrt(tau) if s['measured'] else 0.0, weights=w)
    var = v * m0 + s['tau_test'] * m0 * m0
    fits = {}

    def fit(p):
        s = _period_stats(c, m, w, p, first, var)
        if s is None:
            return None
        x, V = s
        chi2, th = _gls(x, V, np.ones((p, 1)))
        amp = x - th[0]
        fits[p] = (x, V, amp)
        out['tests'][p] = (chi2, p - 1, float(stats.chi2.sf(chi2, p - 1)), float(np.abs(amp).max()))
        return fits[p]

    for p in periods:
        fit(p)
    level = alpha / max(len(periods), 1)
    sig = sorted(p for p, t in out['tests'].items() if t[2] < level and t[3] >= min_amplitude)
    if not sig:
        return out
    lcms = {1}                                      # the periods the significant ones make together
    for p in sig:
        lcms |= {q * p // math.gcd(q, p) for q in lcms}
    lcms = sorted(lcms - {1})

    def explains(q):
        """A period-q pattern accounts for every significant period p: the period-gcd(p, q) pattern fitted to p's
        classes leaves nothing significant there, or nothing of min_amplitude."""
        for p in sig:
            g = math.gcd(p, q)
            if g == p:
                continue
            x, V, _ = fits[p]
            M = np.zeros((p, g))
            M[np.arange(p), np.arange(p) % g] = 1.0
            chi2, th = _gls(x, V, M)
            if stats.chi2.sf(chi2, p - g) < level and np.abs(x - M @ th).max() >= min_amplitude:
                return False
        return True

    best = next((q for q in lcms if explains(q) and (q in fits or fit(q) is not None)), sig[-1])
    amp = fits[best][2]
    pv = out['tests'][best][2]
    out.update(found=True, period=best, amplitude=amp, significance=pv)
    out['message'] = ('The channel widths repeat every %d channels: the channels whose number mod %d is %s hold '
                      '%s %% counts against the classes\' common level (%s, from the counts in %d channels). A '
                      'box sum barely changes; a per-channel fit sees it as structure (chi2/dof above 1).'
                      % (best, best, ', '.join(str(k) for k in range(best)),
                         ', '.join('%+.1f' % (100 * a) for a in amp), _fmt_p(pv), int((w > 0).sum())))
    if out['width_scatter'] >= 0.001:
        out['message'] += (' Beside the pattern the widths scatter at random by about %.1f %% from channel to channel '
                           '(the counts scatter more than Poisson counts where they are high); the test allows '
                           'for it.' % (100 * out['width_scatter']))
    return out
