"""FROZEN: ``lss_core/fitcore/mca_checks.py`` as it was at ad0c255, before #419, kept unchanged but for this
paragraph so that ``tests/test_mca_widths.py`` can show the old width test failing on ``synthetic.mca_widths`` the
way it failed on the real spectrum, and ``fitstudies.mca_width_study`` measure it beside the new one (both moved
here from xrf-fitbench and ``tests/`` on 2026-12-16, #648). Imported by nothing else; do not fix it.

Checks of an MCA spectrum that the fits do not make (#408). GUI-free; each returns a plain message, '' when
all is well, for Fit lines to report.

- ``chann_mismatch(par, n_channels)``: SPEC's ``#@CHANN n first last reduction`` header against the number of
  channels the spectrum holds; ``chann_series(pars, n_channels)`` the same over a series, each message once. Fit
  lines reports it (the window's Messages; ``FluorescenceResult.checks`` in a script).
- ``channel_width_pattern(counts)``: a periodic pattern in the channel widths (period 2, 3, 4 or 8), tested on a
  series' sum of RAW counts, where the counts are high. **Not yet fit for real spectra (#419):** it passes every
  synthetic test, but on a real high-count spectrum with a known period-4 pattern the curvature-significance mask
  leaves too few channels to see it, and with that mask off the dispersion check refuses. Fit lines does not
  call it until that is fixed.

The width test. Some readouts' ADC channels alternate in width with a short period, so a smooth spectrum's
counts per channel carry a periodic modulation c_i = s_i (1 + a_(i mod p)). The method:

1. A smooth version m of the counts: the centred 2x24 moving average (25 channels, end weights 1/48). 24 is a
   multiple of every period tested, so m averages any such pattern out exactly and keeps straight lines exactly.
2. The high-passed counts d = c - m. Each class k mod p gives D_k = sum of d_i over the class, and
   x_k = D_k / S_k with S_k = sum of m_i: the class's fractional excess.
3. d is linear in the counts, so the covariance of the D_k under Poisson noise is exact:
   Cov(D_k, D_l) = sum_j Var(c_j) H_k(j) H_l(j), with H_k the class's indicator convolved with the filter and
   Var(c_j) = m_j for raw counts. The neighbours' noise that d shares is accounted for, not ignored.
   This needs raw counts. Counts that are not whole numbers are refused; whole numbers whose scatter is not
   Poisson (a spectrum multiplied by 2, a dead-time or normalisation factor that was rounded) are recognised
   by their dispersion (step 7) and refused too. For such data, give ``variance_scale`` (Var(c_j) =
   variance_scale * m_j); both refusals are then skipped.
4. chi2 of the x_k against a common value b, fitted by generalised least squares, with p - 1 dof. The test is
   against a common value rather than against 1: a peak's curvature makes m differ from s by a slowly varying
   amount that is nearly the same for every class, and b absorbs it, as it absorbs the mean width.
5. Only channels where m is at least ``min_counts``, at least 24 channels from either end (so that no channel's
   d, nor its variance, reaches the ends, where m is not defined: an overflowing last channel or a spike in the
   first one stays out), and not near a line. A line leaks into the classes: a Gaussian of sigma s channels puts
   a fraction exp(-2 pi^2 s^2 / p^2) of its counts at the pattern's frequency 1/p (below 1e-6 at p = 8 for
   s >= 7, but 0.7 at s = 1). Two criteria mask lines, each widened by the filter's half-width plus 4:
   - the relative second difference of a 9-channel average, at lag 4, above ``max_curvature`` (0.3): steep
     places at any count level;
   - the second difference of m at lag 12, over its Poisson standard deviation, above ``max_curvature_z`` (5):
     any curvature that the counts make significant. This catches narrow lines low on the background (sigma
     1 channel, height 0.5 to 1 times the background), whose relative curvature stays below 0.3 but whose
     leakage the counts resolve at 1e8. m is free of the pattern, so the pattern cannot mask itself. At high
     counts it masks wide lines too, which costs channels, not false alarms.
6. A period is significant when its p-value is below ``alpha`` / (number of periods) (Bonferroni) and its largest
   class amplitude is at least ``min_amplitude``. The reported period starts from L, the least common multiple of
   the significant ones, and steps down to the smallest q among the least common multiples of their subsets (a
   pattern of period 4 plus one of period 3 repeats every 12) whose period-q pattern, fitted to the L classes,
   leaves no significant residual (p at least the same Bonferroni level). So a pure period-2 pattern (also
   significant as 4 and 8) is reported as 2, and widths +3, -1, +1, -3 % (a period-2 part plus a period-4 one) as 4. A p-value that
   underflows is printed as p < 1e-300.
7. The dispersion phi: the median of e_i = (c_(i-48) - 4 c_(i-24) + 6 c_i - 4 c_(i+24) + c_(i+48))^2 /
   (m_(i-48) + 16 m_(i-24) + 36 m_i + 16 m_(i+24) + m_(i+48)), over the channels i whose five points are all kept,
   divided by the median of chi2(1). Lag 24 leaves every tested pattern out, and the fourth difference the
   spectrum's curvature. Raw counts give 1 (synthetic, 1e5 to 1e9 counts: median 1.00, standard deviation 0.06
   to 0.08 from seed to seed). Raw mode refuses outside 0.7 to 1.4, and inside it takes Var(c_j) = max(1, phi)
   m_j: never below Poisson, as errors are scaled by chi2/dof only when it is above 1.
"""
import math

import numpy as np
from scipy import stats

HALF = 12                         # the 2x24 moving average spans 25 channels
_LCM = 24                         # a multiple of 2, 3, 4, 8
_DISPERSION = (0.7, 1.4)          # raw counts: the dispersion found must lie in this range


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


def _mask(c, m, min_counts, max_curvature, max_curvature_z, vscale):
    n = len(c)
    ok = np.isfinite(m) & (np.nan_to_num(m) >= min_counts)
    ok[:2 * HALF] = ok[n - 2 * HALF:] = False       # no d (nor its variance) that reaches where m is NaN
    # steep: relative second difference of a 9-channel average, where that average has counts
    s9 = _smooth(c, 8)
    k = np.full(n, np.nan)
    with np.errstate(divide='ignore', invalid='ignore'):
        k[4:n - 4] = np.abs(s9[8:] - 2 * s9[4:n - 4] + s9[:n - 8]) / s9[4:n - 4]
    bad = (np.nan_to_num(s9) >= min_counts) & ~(np.nan_to_num(k, nan=np.inf) <= max_curvature)
    # significant: the second difference of m at lag 12 over its Poisson standard deviation
    g = _kernel()
    h = np.zeros(4 * HALF + 1)
    h[:2 * HALF + 1] += g
    h[HALF:3 * HALF + 1] -= 2 * g
    h[2 * HALF:] += g
    if n > len(h):
        dm = np.convolve(c, h, mode='valid')
        var = vscale * np.convolve(np.maximum(c, 0), h * h, mode='valid')
        with np.errstate(divide='ignore', invalid='ignore'):
            z = np.abs(dm) / np.sqrt(var)
        bad[2 * HALF:n - 2 * HALF] |= np.nan_to_num(z) > max_curvature_z
    if bad.any():
        w = HALF + 4
        bad = np.convolve(bad.astype(float), np.ones(2 * w + 1), mode='same') > 0
    return ok & ~bad


def _dispersion(c, m, mask):
    L = _LCM
    i = np.flatnonzero(mask)
    i = i[(i >= 2 * L) & (i < len(c) - 2 * L)]
    i = i[mask[i - 2 * L] & mask[i - L] & mask[i + L] & mask[i + 2 * L]]   # all five points kept: no line
    if len(i) < 50:
        return None
    v = m[i - 2 * L] + 16 * m[i - L] + 36 * m[i] + 16 * m[i + L] + m[i + 2 * L]
    keep = np.isfinite(v) & (v > 0)
    if keep.sum() < 50:
        return None
    i, v = i[keep], v[keep]
    e = (c[i - 2 * L] - 4 * c[i - L] + 6 * c[i] - 4 * c[i + L] + c[i + 2 * L]) ** 2 / v
    return float(np.median(e) / stats.chi2.ppf(0.5, 1))


def _period_stats(c, m, mask, p, first, vscale):
    g = _kernel()
    m0 = np.nan_to_num(m)
    d = c - m0
    idx = (np.arange(len(c)) + first) % p
    D, S, H = np.zeros(p), np.zeros(p), []
    for k in range(p):
        ind = (mask & (idx == k)).astype(float)
        D[k], S[k] = (d * ind).sum(), (m0 * ind).sum()
        H.append(ind - np.convolve(ind, g, mode='same'))   # g is symmetric: d's dependence on each c_j
    H = np.array(H)
    # variance from the smooth (expected) counts. einsum without BLAS, not `@`: with OPENBLAS_CORETYPE=Haswell (CI's
    # pin, #407) OpenBLAS 0.3.34 segfaults in this (p x 4096) @ (4096 x p) product on AMD EPYC Zen 4/5 runners
    # (9V74: 12 of 12 runs of test_mca_checks; 9V45: at p = 24, contiguous or not); p <= 24, so it costs nothing.
    C = np.einsum('ik,jk->ij', H * (vscale * m0), H, optimize=False)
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

    Returns dict(found, period, amplitude, significance, message, tests, dispersion, refused):
    ``amplitude`` the fractional excess of each class (channel number mod period) over their common value,
    ``significance`` the p-value of the reported period (before Bonferroni), ``tests`` {p: (chi2, dof, p-value,
    largest |amplitude|)} for every period (and for the least common multiples of significant ones that were
    fitted though not tested, such as 12), ``dispersion`` the scatter of the counts over Poisson's (about 1 for raw counts),
    ``refused`` True when the counts are not raw counts (``message`` says why). Not found: period None,
    amplitude None, and message '' unless refused."""
    c = np.asarray(counts, dtype=float)
    if c.ndim == 2:
        c = c.sum(axis=0)
    c = np.nan_to_num(c.ravel())
    out = dict(found=False, period=None, amplitude=None, significance=None, message='', tests={},
               dispersion=None, refused=False)
    if any(_LCM % p for p in periods):
        raise ValueError('periods must divide %d' % _LCM)
    raw = variance_scale is None
    vscale = 1.0 if raw else float(variance_scale)
    if raw and (np.any(c < 0) or np.any(c != np.round(c))):
        out.update(refused=True, message='The channel-width test needs raw counts (whole numbers); these are not, '
                   'so it was not made. Give it the raw counts, or the variance scale of these.')
        return out
    if len(c) < 4 * _LCM:
        return out
    m = _smooth(c, _LCM)
    mask = _mask(c, m, min_counts, max_curvature, max_curvature_z, vscale)
    if mask.sum() < 4 * _LCM:
        return out
    disp = _dispersion(c, m, mask)
    out['dispersion'] = disp
    if raw and disp is not None and not _DISPERSION[0] <= disp <= _DISPERSION[1]:
        out.update(refused=True, message='The channel-width test needs raw counts: these scatter %.2f times as much '
                   'as Poisson counts would (raw counts give 1), so they look scaled, and the test was not made.'
                   % disp)
        return out
    if raw and disp is not None:
        vscale = max(1.0, disp)                     # never below Poisson; above it, the scatter found
    fits = {}

    def fit(p):
        s = _period_stats(c, m, mask, p, first, vscale)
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
    top = lcms[-1]
    if top not in fits and fit(top) is None:
        top = sig[-1]
    best = top
    x, V, _ = fits[top]
    for q in lcms:
        if q < top and top % q == 0:
            M = np.zeros((top, q))
            M[np.arange(top), np.arange(top) % q] = 1.0
            chi2, _ = _gls(x, V, M)
            if stats.chi2.sf(chi2, top - q) >= level and (q in fits or fit(q) is not None):
                best = q                            # what is left is not significant either
                break
    amp = fits[best][2]
    pv = out['tests'][best][2]
    out.update(found=True, period=best, amplitude=amp, significance=pv)
    out['message'] = ('The channel widths repeat every %d channels: the channels whose number mod %d is %s hold '
                      '%s %% counts against the classes\' common level (%s, from the counts in %d channels). A '
                      'box sum barely changes; a per-channel fit sees it as structure (chi2/dof above 1).'
                      % (best, best, ', '.join(str(k) for k in range(best)),
                         ', '.join('%+.1f' % (100 * a) for a in amp), _fmt_p(pv), int(mask.sum())))
    return out
