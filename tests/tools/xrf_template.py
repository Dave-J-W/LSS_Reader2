"""The template fit (fitbench phase 4): a separately measured blank as the shape of the excitation scatter, under
a Gaussian line, by Poisson likelihood.

    template_t(cond, spectra, counts, win='2', series='1', exp='1', smooth='0', terr='0')
        -> [(estimate, error) | None] per spectrum

The tuned tools' signature (``xrf_tune``: ``name_t(cond, spectra, counts, **settings)``), estimates in counts
as the others. The blank comes from ``xrf_template_source.template_parts(cond, None)``: on the synthetic bench an
independent draw of the condition's excitation scatter, one per replicate series, on the real-blanks bench
another blank of the same beam energy thinned to the data's exposure (see that module). Where there is none,
every spectrum gets ``None`` (``xrf_template_source.template_reason`` says why).

**The model**, over the main line ± ``win`` FWHM of the detector (the condition's stated line and resolution):
``mu = a·T + A·g``, with T the blank resampled onto the data's channels (counts per keV interpolated, times the
channel width) and g a Gaussian of unit area per channel (centre c, width σ), so A is the line's counts. The fit
maximises the Poisson likelihood ``Σ y·ln mu − mu``; A may go negative where every mu stays positive (no floor at
zero, so the false signal on a bare blank is not pushed up).

- ``series='1'`` (default): c and σ from the fit of the series' sum (the summed template, its one scale, the line),
  then each spectrum is fitted for its two amplitudes a and A, c and σ held;
- ``series='0'``: each spectrum alone, all four free.

c is kept within ± 0.5 FWHM of the stated line, σ within 0.5–2 × the stated resolution's. **The error** is from
the curvature of the likelihood at its maximum: the observed information ``Jᵀ diag(y/mu²) J`` (exact for the two
amplitudes), its inverse's A element.

**The blank's own noise.** The defaults use the blank as measured, the realistic case, so the bench measures its
cost. Three settings measure the remedies:

- ``exp`` (default 1, a whole number): a blank of ``exp`` times one spectrum's exposure, scaled down by ``exp``.
  On the synthetic bench it is the sum of ``exp`` unit blanks drawn in turn on the replicate's seed stream, the
  first of them the default blank. On the real blanks it is the partner thinned by ``exp`` times the default
  thinning (the default thinning plus a further draw of the counts it left), which exists only where that is at
  most 1: elsewhere no number, with the reason (the partner holds too few counts);
- ``smooth`` (default 0, raw): the blank smoothed, before it is resampled, by a centred moving average of
  ``smooth`` channels (an even number taken one wider), the edges averaged over what the window still covers;
- ``terr`` (default 0): '1' adds the blank's counting noise to the error, to first order. The likelihood's
  gradient is zero at the fit, so the parameters move with the template as dθ/dT = −H⁻¹ ∂grad/∂T; the line's
  sensitivity to each raw blank channel (through the scale, the smoothing and the resampling, all linear) squared,
  times that channel's Poisson variance (its counts), summed, is added to the variance. In the series step only
  the spectrum's own two amplitudes move (centre and width held), plus their move through the centre and width
  the sum's fit took from the summed blank. One blank serves every spectrum of a series, so their errors are
  correlated through it. **The first-order term falls short where the box is sparse**: against the Monte Carlo
  spread over redrawn blanks it is about 0.73 x the spread on the smooth case's sparse box at one exposure (1.0 x
  at ten exposures, and on the hard case's fuller box), since the likelihood is not near its quadratic there
  (``tests/test_xrf_template.py``, ``test_terr_matches_the_spread_over_blank_draws``).

Reads only the condition's stated line, resolution and calibration (``cond.line``, ``cond.fwhm``, the spectra's
``energy``), the counts, and the blank.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xrf_template_source as ts   # noqa: E402

SQ2PI = math.sqrt(2 * math.pi)
FWHM_SIGMA = 2 * math.sqrt(2 * math.log(2))


def resample(t_energy, t_counts, energy):
    """The blank's counts on the data's channels: counts per keV interpolated at the data's channel energies,
    times the data's channel width (1-D or 2-D blank)."""
    te = np.asarray(t_energy, float)
    tc = np.asarray(t_counts, float)
    tstep = np.gradient(te)
    step = np.gradient(np.asarray(energy, float))
    if tc.ndim == 1:
        if len(te) == len(energy) and np.allclose(te, energy, rtol=0, atol=1e-9):
            return tc.copy()
        return np.interp(energy, te, tc / tstep, left=0.0, right=0.0) * step
    return np.array([resample(te, row, energy) for row in tc])


def _gauss(x, c, s, step):
    return step / (s * SQ2PI) * np.exp(-0.5 * ((x - c) / s) ** 2)


def _nll(y, mu):
    if np.any(mu <= 0):
        return math.inf
    return float(np.sum(mu - y * np.log(mu)))


def amplitudes(y, T, g, start=None):
    """The two amplitudes (a, A) of mu = a·T + A·g maximising the Poisson likelihood (Newton, step halved to
    keep every mu positive); returns (a, A, mu, nll) or None."""
    y = np.asarray(y, float)
    D = np.column_stack([T, g])
    if start is None:
        w = 1.0 / np.maximum(y, 1.0)
        p = np.linalg.lstsq(D * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
        tot = max(float(y.sum()), 1.0)
        p = np.array([max(p[0], 1e-3 * tot / max(float(T.sum()), 1e-12)), max(p[1], 1e-3 * tot)])
    else:
        p = np.array(start, float)
    mu = D @ p
    if np.any(mu <= 0):
        p = np.array([max(p[0], 1e-6), max(p[1], 1e-6 * max(float(y.sum()), 1.0))])
        mu = D @ p
        if np.any(mu <= 0):
            return None
    f = _nll(y, mu)
    for _ in range(60):
        grad = D.T @ (1.0 - y / mu)
        H = (D * (y / mu ** 2)[:, None]).T @ D + 1e-12 * np.eye(2) * max(float(np.trace(D.T @ D)), 1.0)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            return None
        t = 1.0
        while t > 1e-8:
            q = p - t * step
            mq = D @ q
            fq = _nll(y, mq)
            if fq <= f:
                break
            t *= 0.5
        else:
            break
        done = abs(f - fq) < 1e-10 * max(1.0, abs(f))
        p, mu, f = q, mq, fq
        if done:
            break
    return p[0], p[1], mu, f


def _profile(y, T, x, step, c0, s0, fw):
    """c, σ maximising the likelihood with the amplitudes profiled out; (c, s, a, A, mu) or None."""
    from scipy.optimize import minimize
    lo_c, hi_c = c0 - 0.5 * fw, c0 + 0.5 * fw
    lo_s, hi_s = 0.5 * s0, 2.0 * s0

    def f(v):
        c, s = v
        if not (lo_c <= c <= hi_c and lo_s <= s <= hi_s):
            return 1e300
        r = amplitudes(y, T, _gauss(x, c, s, step))
        return 1e300 if r is None else r[3]
    r = minimize(f, [c0, s0], method='Nelder-Mead', bounds=[(lo_c, hi_c), (lo_s, hi_s)],
                 options=dict(xatol=1e-6, fatol=1e-9, maxiter=400,
                              initial_simplex=[[c0, s0], [c0 + 0.1 * fw, s0], [c0, 1.15 * s0]]))
    c, s = r.x
    got = amplitudes(y, T, _gauss(x, c, s, step))
    if got is None:
        return None
    return c, s, got[0], got[1], got[2]


def _jacobian(T, x, step, c, s, A, free_shape):
    g = _gauss(x, c, s, step)
    cols = [T, g]
    if free_shape:
        z = (x - c) / s
        cols += [A * g * z / s, A * g * (z ** 2 - 1) / s]
    return np.column_stack(cols)


def _inverse(H):
    try:
        return np.linalg.inv(H)
    except np.linalg.LinAlgError:
        return np.linalg.pinv(H)


def _error(y, T, x, step, c, s, a, A, mu, free_shape, noise=None):
    """The A error from the observed information Jᵀ diag(y/mu²) J (two amplitudes, or all four). With ``noise`` =
    (L, var), L the box's template channels as a linear map of the raw blank's channels and var their Poisson
    variances, the blank's own counting noise is added to first order: dθ/dT = −H⁻¹ ∂grad/∂T, and
    Var_T(A) = Σ_j (dA/draw_j)² var_j."""
    J = _jacobian(T, x, step, c, s, A, free_shape)
    H = (J * (y / mu ** 2)[:, None]).T @ J
    cov = _inverse(H)
    v = float(cov[1, 1])
    if not (np.isfinite(v) and v > 0):
        return math.nan
    if noise is not None:
        L, var = noise
        M = J.T * (a * y / mu ** 2)[None, :]          # d grad_k / d T_i = d_ki·a·y_i/mu_i², plus (1 − y_i/mu_i) for a
        M[0] += 1.0 - y / mu
        dA = -(cov @ M)[1]                             # dA/dT_i over the box's channels
        vt = float(np.sum((dA @ L) ** 2 * var))
        if np.isfinite(vt):
            v += vt
    return math.sqrt(v)


def _sensitivity(y, T, x, step, c, s, a, A, mu, free_shape):
    """dθ/dT over the box's channels (rows: a, A[, c, s]): −H⁻¹ ∂grad/∂T, from the zero gradient at the fit."""
    J = _jacobian(T, x, step, c, s, A, free_shape)
    cov = _inverse((J * (y / mu ** 2)[:, None]).T @ J)
    M = J.T * (a * y / mu ** 2)[None, :]
    M[0] += 1.0 - y / mu
    return -(cov @ M)


def _series_template_var(y, T, x, step, c, s, a, A, mu, dcs, noises, k, shared):
    """The series step's variance of A_k from the blank: directly (its own two amplitudes, c and σ held) and
    through the centre and width the sum's fit took from the summed blank (``dcs``: their dθ/dT_sum).
    ``shared``: one blank for every spectrum (T_sum = n·T), else one blank row per spectrum."""
    g = _gauss(x, c, s, step)
    z = (x - c) / s
    dg = np.column_stack([g * z / s, g * (z ** 2 - 1) / s])           # ∂g/∂c, ∂g/∂σ
    D = np.column_stack([T, g])
    w = y / mu ** 2
    cov = _inverse((D * w[:, None]).T @ D)
    direct = _sensitivity(y, T, x, step, c, s, a, A, mu, False)[1]   # ∂A_k/∂T_k, c and σ held
    K = (D * (w * A)[:, None]).T @ dg                                 # ∂grad/∂(c, σ): d_j·y/mu²·A·∂g
    K[1] += (1.0 - y / mu) @ dg                                       # plus ∂d_A/∂(c, σ)·(1 − y/mu)
    via = -(cov @ K)[1] @ dcs                                         # ∂A_k/∂T_sum through c and σ
    n = len(noises)
    if shared:
        L, var = noises[k]
        return float(np.sum(((direct + n * via) @ L) ** 2 * var))
    vt = 0.0
    for m, (L, var) in enumerate(noises):
        d = (direct + via) if m == k else via
        vt += float(np.sum((d @ L) ** 2 * var))
    return vt


def _box_map(e_t, pipe, margin, lo, hi, box):
    """(L, columns): L[i, k] = d T_box,i / d raw_columns[k], the template pipeline restricted to the box."""
    cols = np.nonzero((e_t >= lo - margin) & (e_t <= hi + margin))[0]
    L = np.empty((int(box.sum()), len(cols)))
    unit = np.zeros(len(e_t))
    for k, j in enumerate(cols):
        unit[j] = 1.0
        L[:, k] = pipe(unit)[box]
        unit[j] = 0.0
    return L, cols


def fit(cond, energy, counts, template, win='2', series='1', noise=None):
    """The fit itself, given the blank already on the data's channels (``template``: 1-D, or 2-D one row per
    spectrum). [(A, error) | None] per spectrum. ``noise`` = (blank energy, raw blank counts, the linear pipeline
    raw → template on the data's channels, margin keV) adds the blank's counting noise to the errors."""
    e = np.asarray(energy, float)
    fw = float(cond.fwhm)
    half = float(win) * fw
    box = (e >= cond.line - half) & (e <= cond.line + half)
    n = len(counts)
    if box.sum() < 5:
        return [None] * n
    x = e[box]
    step = float(np.median(np.diff(e)))
    tmpl = np.asarray(template, float)
    rows = [tmpl[box]] * n if tmpl.ndim == 1 else [r[box] for r in tmpl]
    if any(float(np.sum(t)) <= 0 for t in rows):
        return [None] * n
    ys = [np.asarray(c, float)[box] for c in counts]
    noises = [None] * n
    if noise is not None:
        e_t, raw, pipe, margin = noise
        L, cols = _box_map(np.asarray(e_t, float), pipe, margin, float(x[0]), float(x[-1]), box)
        raw = np.asarray(raw, float)
        noises = [(L, np.maximum(raw[cols] if raw.ndim == 1 else raw[k][cols], 0.0)) for k in range(n)]
    s0 = fw / FWHM_SIGMA
    out = []
    if series == '1':
        T_sum = np.sum(rows, axis=0)
        y_sum = np.sum(ys, axis=0)
        ref = _profile(y_sum, T_sum, x, step, cond.line, s0, fw)
        if ref is None:
            return [None] * n
        c, s = ref[0], ref[1]
        g = _gauss(x, c, s, step)
        dcs = None
        if noise is not None:                          # how the sum's centre and width move with the summed blank
            dcs = _sensitivity(y_sum, T_sum, x, step, c, s, ref[2], ref[3], ref[4], True)[2:4]
        for k, (y, T) in enumerate(zip(ys, rows)):
            r = amplitudes(y, T, g)
            if r is None:
                out.append(None)
                continue
            a, A, mu, _ = r
            err = _error(y, T, x, step, c, s, a, A, mu, False)
            if dcs is not None and np.isfinite(err):
                vt = _series_template_var(y, T, x, step, c, s, a, A, mu, dcs, noises, k, raw.ndim == 1)
                if np.isfinite(vt):
                    err = math.sqrt(err ** 2 + vt)
            out.append((float(A), err))
        return out
    for y, T, nz in zip(ys, rows, noises):
        r = _profile(y, T, x, step, cond.line, s0, fw)
        if r is None:
            out.append(None)
            continue
        c, s, a, A, mu = r
        out.append((float(A), _error(y, T, x, step, c, s, a, A, mu, True, nz)))
    return out


def smoothed(counts, width):
    """A centred moving average of ``width`` channels (an even width taken one wider, so that it is centred), the
    edges averaged over the channels the window still covers; ``width`` 0 or 1: unchanged. 1-D, or 2-D by row."""
    w = int(width)
    v = np.asarray(counts, float)
    if w <= 1:
        return v
    if w % 2 == 0:
        w += 1
    if v.ndim == 2:
        return np.array([smoothed(r, w) for r in v])
    k = np.ones(w)
    return np.convolve(v, k, mode='same') / np.convolve(np.ones_like(v), k, mode='same')


def template_t(cond, spectra, counts, win='2', series='1', exp='1', smooth='0', terr='0'):
    """The template fit, the tuned tools' signature: [(line counts, error) | None] per spectrum. ``exp``: the
    blank's exposure in spectra (on the real blanks, where the partner has the counts for it); ``smooth``:
    a centred moving average of that many channels (0: raw); ``terr='1'``: the blank's noise in the error."""
    ctx = None if float(exp) == 1.0 else {'exposure': float(exp)}
    got = ts.template_parts(cond, ctx)
    if got is None:
        return [None] * len(counts)
    e_t, raw, scale, noisy = got
    e = spectra[0].energy
    width = int(smooth)

    def pipe(r):
        return resample(e_t, smoothed(np.asarray(r, float) * scale, width), e)
    noise = None
    if terr == '1' and noisy:
        noise = (e_t, raw, pipe, (width / 2 + 2) * float(np.max(np.abs(np.diff(e_t)))))
    return fit(cond, e, counts, pipe(raw), win, series, noise)
