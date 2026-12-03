"""Checks of an MCA spectrum that the fits do not make (#408). GUI-free; each returns a plain message, '' when
all is well, for Fit lines to report.

- ``chann_mismatch(par, n_channels)``: SPEC's ``#@CHANN n first last reduction`` header against the number of
  channels the spectrum holds.
- ``channel_width_pattern(counts)``: a periodic pattern in the channel widths (period 2, 3, 4 or 8), tested on a
  series' sum, where the counts are high.

The width test. Some readouts' ADC channels alternate in width with a short period, so a smooth spectrum's
counts per channel carry a periodic modulation c_i = s_i (1 + a_(i mod p)). The method:

1. A smooth version m of the counts: the centred 2x24 moving average (25 channels, end weights 1/48). 24 is a
   multiple of every period tested, so m averages any such pattern out exactly and keeps straight lines exactly.
2. The high-passed counts d = c - m. Each class k mod p gives D_k = sum of d_i over the class, and
   x_k = D_k / S_k with S_k = sum of m_i: the class's fractional excess.
3. d is linear in the counts, so the covariance of the D_k under Poisson noise is exact:
   Cov(D_k, D_l) = sum_j m_j H_k(j) H_l(j), with H_k the class's indicator convolved with the filter.
   The neighbours' noise that d shares is accounted for, not ignored.
4. chi2 of the x_k against a common value b, fitted by generalised least squares, with p - 1 dof. The test is
   against a common value rather than against 1: a peak's curvature makes m differ from s by a slowly varying
   amount that is nearly the same for every class, and b absorbs it, as it absorbs the mean width.
5. Only channels where m is at least ``min_counts``, away from the ends, and not near a narrow line (relative
   second difference of a 9-channel average above ``max_curvature``, widened by the filter's half-width).
   A Gaussian line of sigma s channels puts a fraction exp(-2 pi^2 s^2 / p^2) of its counts at the pattern's
   frequency; for s >= 7 that is below 1e-6 at p = 8, so wider lines stay in, and narrower ones are masked.
6. A period is significant when its p-value is below ``alpha`` / (number of periods) (Bonferroni) and its largest
   class amplitude is at least ``min_amplitude``. Of the significant ones the smallest p-value wins; then a
   divisor q of it is reported instead (the fundamental: a period-2 pattern is also a period-4 and -8 pattern)
   when the winner's classes, fitted with a period-q pattern, leave no significant residual.
"""
import numpy as np
from scipy import stats

HALF = 12                         # the 2x24 moving average spans 25 channels
_LCM = 24                         # a multiple of 2, 3, 4, 8


def _chann(par):
    try:
        v = [int(float(x)) for x in (par or {}).get('Chann', ())]
    except (TypeError, ValueError, AttributeError):
        return None
    return v if len(v) >= 3 else None


def chann_mismatch(par, n_channels):
    """'' or a plain message when SPEC's ``#@CHANN n first last reduction`` (``par['Chann']``, as
    ``mca_routines.mcaread`` keeps it) disagrees with the ``n_channels`` the spectrum holds. No header: ''."""
    v = _chann(par)
    if v is None:
        return ''
    n, first, last = v[:3]
    red = v[3] if len(v) > 3 and v[3] > 0 else 1
    span = (last - first) // red + 1
    held = int(n_channels)
    wrong = []
    if n != held:
        wrong.append('its count is %d' % n)
    if span != held:
        wrong.append('first %d to last %d%s gives %d' % (first, last, ' by %d' % red if red != 1 else '', span))
    msg = ''
    if wrong:
        msg = ('#@CHANN %s disagrees with the spectrum, which holds %d channels: %s. The reader numbers the '
               'channels from first = %d (#353), so the energy axis runs from channel %d to %d; if the header '
               'or the spectrum is wrong, the energies may be shifted or stretched.'
               % (' '.join(str(x) for x in v), held, '; '.join(wrong), first, first, first + held - 1))
    if red != 1:
        msg += ((' ' if msg else '') + '#@CHANN gives a reduction of %d: the reader numbers the channels one by '
                'one, and the calibration may refer to the unreduced channel numbers.' % red)
    return msg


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


def _mask(c, m, min_counts, max_curvature):
    n = len(c)
    ok = np.isfinite(m) & (np.nan_to_num(m) >= min_counts)
    ok[:HALF] = ok[n - HALF:] = False
    s9 = _smooth(c, 8)
    k = np.full(n, np.inf)
    with np.errstate(divide='ignore', invalid='ignore'):
        k[4:n - 4] = np.abs(s9[8:] - 2 * s9[4:n - 4] + s9[:n - 8]) / s9[4:n - 4]
    bad = ~(np.nan_to_num(k, nan=np.inf) <= max_curvature) & np.isfinite(m)
    bad &= np.nan_to_num(m) >= min_counts          # only steep places among the counted ones widen the mask
    if bad.any():
        w = HALF + 4
        bad = np.convolve(bad.astype(float), np.ones(2 * w + 1), mode='same') > 0
    return ok & ~bad


def _period_stats(c, m, mask, p, first):
    g = _kernel()
    d = c - np.nan_to_num(m)
    idx = (np.arange(len(c)) + first) % p
    D, S, H = np.zeros(p), np.zeros(p), []
    mvar = np.nan_to_num(m)                             # Poisson variance, from the smooth (expected) counts
    for k in range(p):
        ind = (mask & (idx == k)).astype(float)
        D[k], S[k] = (d * ind).sum(), (np.nan_to_num(m) * ind).sum()
        H.append(ind - np.convolve(ind, g, mode='same'))   # g is symmetric: d's dependence on each c_j
    H = np.array(H)
    C = (H * mvar) @ H.T
    if np.any(S <= 0):
        return None
    x = D / S
    V = C / np.outer(S, S)
    return x, V


def _gls(x, V, M):
    """chi2 of x against M theta, theta fitted by generalised least squares."""
    Vi = np.linalg.pinv(V, rcond=1e-12, hermitian=True)
    A = M.T @ Vi @ M
    th = np.linalg.solve(A, M.T @ Vi @ x)
    r = x - M @ th
    return float(r @ Vi @ r), th


def channel_width_pattern(counts, periods=(2, 3, 4, 8), alpha=1e-3, min_amplitude=0.003, min_counts=20.0,
                          max_curvature=0.3, first=0):
    """Test a spectrum (best a series' sum; a 2-D array is summed over its first axis) for a periodic pattern
    in its channel widths. ``first``: the number of the first channel, so that the classes are numbered by
    channel number mod p.

    Returns dict(found, period, amplitude, significance, message, tests):
    ``amplitude`` the fractional excess of each class (channel number mod period) over their common value,
    ``significance`` the p-value of the reported period (before Bonferroni), ``tests`` {p: (chi2, dof, p-value,
    largest |amplitude|)} for every period. Not found: period None, amplitude None, message ''."""
    c = np.asarray(counts, dtype=float)
    if c.ndim == 2:
        c = c.sum(axis=0)
    c = np.nan_to_num(c.ravel())
    out = dict(found=False, period=None, amplitude=None, significance=None, message='', tests={})
    if any(_LCM % p for p in periods):
        raise ValueError('periods must divide %d' % _LCM)
    if len(c) < 4 * _LCM:
        return out
    m = _smooth(c, _LCM)
    mask = _mask(c, m, min_counts, max_curvature)
    if mask.sum() < 4 * _LCM:
        return out
    fits = {}
    for p in periods:
        s = _period_stats(c, m, mask, p, first)
        if s is None:
            continue
        x, V = s
        chi2, th = _gls(x, V, np.ones((p, 1)))
        amp = x - th[0]
        pv = float(stats.chi2.sf(chi2, p - 1))
        fits[p] = (x, V, amp)
        out['tests'][p] = (chi2, p - 1, pv, float(np.abs(amp).max()))
    level = alpha / max(len(periods), 1)
    sig = [p for p, t in out['tests'].items() if t[2] < level and t[3] >= min_amplitude]
    if not sig:
        return out
    best = min(sig, key=lambda p: (out['tests'][p][2], -out['tests'][p][0] / out['tests'][p][1], p))
    for q in sorted(sig):
        if q < best and best % q == 0:
            x, V, _ = fits[best]
            M = np.zeros((best, q))
            M[np.arange(best), np.arange(best) % q] = 1.0
            chi2, _ = _gls(x, V, M)
            if stats.chi2.sf(chi2, best - q) >= 0.01:
                best = q
                break
    amp = fits[best][2]
    pv = out['tests'][best][2]
    out.update(found=True, period=best, amplitude=amp, significance=pv)
    out['message'] = ('The channel widths repeat every %d channels: channel number mod %d = %s hold %s %% more '
                      'counts than their neighbours (p = %.1g, from the counts in %d channels). A box sum barely '
                      'changes; a per-channel fit sees it as structure (chi2/dof above 1).'
                      % (best, best, ', '.join(str(k) for k in range(best)),
                         ', '.join('%+.1f' % (100 * a) for a in amp), pv, int(mask.sum())))
    return out
