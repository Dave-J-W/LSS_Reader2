"""Trends over time: is a quantity constant, drifting, or decaying? (owner,
2026-11-21: burn tests, F22a 3-4).

Four models are fitted to (t, y, σ) and compared by an information
criterion:

==================  =====================================  ==
constant            c                                      1
linear              c + s·t                                2
exponential         a·exp(k·t)          (k < 0 decay)      2
double exponential  a1·exp(k1·t) + a2·exp(k2·t)            4
==================  =====================================  ==

The criterion is AICc, Akaike's criterion with the small-sample correction
(Hurvich & Tsai 1989), from the weighted χ² (for Gaussian errors −2 ln L =
χ² + const). When the errors understate the scatter (the most general model
still has χ²/dof = ĉ > 1) the comparison uses QAICc: χ²/ĉ and one more
parameter (Burnham & Anderson 2002, §6.2), and the parameter errors grow by
√ĉ. Without errors, σ is estimated from the scatter about the most general
model. Akaike weights exp(−Δ/2)/Σ give each model's relative support.

**The good regime** (owner): when a flat line describes the data as well as
a line, i.e. AICc(constant) − AICc(linear) ≤ 2 (Burnham & Anderson 2002,
§2.6: Δ ≤ 2 is substantial support), no change over the measured time is
detected, and the beam is not damaging the sample at the precision of the
test.

**How long until a 5 % change** (owner): the time t at which the model's
change since t = 0, |f(t) − f(0)| / scale, first reaches ``threshold``
(default 5 %; scale |f(0)|, or a given scale such as a peak's width for its
position). The *confident* value is a lower bound: parameters are drawn
from the fit's covariance (2000 draws, fixed seed) and the (1 −
confidence) quantile of the crossing times is taken, so with 95 %
confidence the change takes at least that long. It comes from the best
model that can change (constant excluded; when the constant wins, from the
best of the others, which then says how large a change the data still
allow). A time beyond the measured duration is an extrapolation of that
model and is marked as such.

**No timescale that only fits the noise** (the owner, 2026-11-28: "default
fits should not be allowed timescales that overfit noise"). An exponential's
or double exponential's time constant must be at least ``MIN_TAU_FRAMES``
spacings of the points (``min_tau``; 0 lifts the bound): a component faster
than that rests on one or two points. A fit pressed against the bound
(``TrendFit.at_bound``: the data want a faster, noise-sized component) is
kept and drawn but cannot be the default: the best model, the most general
model for the scatter, and the model behind the change time are taken from
the fits within the bound. **The user decides** ("display multiple fits of
dynamic data and let the user decide which is correct"): every model's fit
is kept, and ``TrendComparison.choose(model)`` takes the change time from
the model the user picks instead of the criterion's.

References: K. P. Burnham & D. R. Anderson, *Model Selection and
Multimodel Inference*, 2nd ed., Springer 2002
(https://doi.org/10.1007/b97636); C. M. Hurvich & C.-L. Tsai, Biometrika 76,
297 (1989) (https://doi.org/10.1093/biomet/76.2.297).
"""
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import curve_fit

MODELS = ('constant', 'linear', 'exponential', 'double exponential')
NPARAMS = {'constant': 1, 'linear': 2, 'exponential': 2, 'double exponential': 4}
STABLE_DELTA = 2.0        # AICc(constant) − AICc(linear) at or below this: no change detected
MIN_TAU_FRAMES = 3.0      # an exponential's time constant: at least this many point spacings (the owner, 2026-11-28)
DRAWS = 2000
SEED = 20261121


def _exp_term(a, k, t):
    """a·exp(k t) with k t kept within ±700, in place on one temporary (the same floats as
    ``a * np.exp(np.clip(k * t, -700, 700))``; the change-time grids are thousands of curves of 1500 points)."""
    e = k * t
    if not isinstance(e, np.ndarray):
        return a * np.exp(np.clip(e, -700, 700))
    np.maximum(e, -700, out=e)
    np.minimum(e, 700, out=e)
    np.exp(e, out=e)
    return a * e


def model_value(model, p, t):
    with np.errstate(over='ignore', invalid='ignore'):
        return _value(model, p, t)


def _value(model, p, t):
    t = np.asarray(t, float)
    if model == 'constant':
        return p[0] + 0.0 * t
    if model == 'linear':
        return p[0] + p[1] * t
    if model == 'exponential':
        return _exp_term(p[0], p[1], t)
    if model == 'double exponential':
        return _exp_term(p[0], p[1], t) + _exp_term(p[2], p[3], t)
    raise ValueError('unknown model %r (one of %s)' % (model, ', '.join(MODELS)))


def _f(model):
    """The model as curve_fit calls it, f(t, *p), without ``model_value``'s per-call checks and ``errstate`` (the
    caller sets that once around the whole fit): the same floats as ``model_value`` (np.clip is min of max), for
    the exponentials, which curve_fit evaluates a hundred times per fit (#398)."""
    if model == 'exponential':
        def f(t, a, k):
            return a * np.exp(np.minimum(np.maximum(k * t, -700), 700))
        return f
    if model == 'double exponential':
        def f(t, a1, k1, a2, k2):
            return a1 * np.exp(np.minimum(np.maximum(k1 * t, -700), 700)) \
                + a2 * np.exp(np.minimum(np.maximum(k2 * t, -700), 700))
        return f
    return lambda t, *p: model_value(model, p, t)


@dataclass
class TrendFit:
    """One model fitted: parameters (``names``) and covariance (already
    scaled by ĉ when ĉ > 1), χ², the criterion, its Δ to the best and the
    Akaike weight."""
    model: str
    params: np.ndarray = None
    cov: np.ndarray = None
    chi2: float = math.nan
    n: int = 0
    ok: bool = False
    message: str = ''
    criterion: float = math.nan
    bic: float = math.nan
    delta: float = math.nan
    weight: float = 0.0
    at_bound: bool = False        # a time constant at its lower bound (min_tau): the data want faster, the noise

    @property
    def k(self):
        return NPARAMS[self.model]

    @property
    def dof(self):
        return self.n - self.k

    @property
    def chi2_dof(self):
        return self.chi2 / self.dof if self.dof > 0 else math.nan

    @property
    def names(self):
        return {'constant': ('c',), 'linear': ('c', 's'), 'exponential': ('a', 'k'),
                'double exponential': ('a1', 'k1', 'a2', 'k2')}[self.model]

    @property
    def errors(self):
        if self.cov is None:
            return np.full(self.k, math.nan)
        return np.sqrt(np.maximum(np.diag(self.cov), 0))

    def __call__(self, t):
        return model_value(self.model, self.params, t)

    def describe(self):
        if not self.ok:
            return '%s: %s' % (self.model, self.message or 'not fitted')
        parts = []
        for nm, v, e in zip(self.names, self.params, self.errors):
            if nm.startswith('k') and v != 0:
                parts.append('τ%s = %.3g ± %.2g' % (nm[1:], -1 / v, e / v ** 2))
            else:
                parts.append('%s = %.4g ± %.2g' % (nm, v, e))
        return '%s: %s; χ²/dof %.2f%s' % (self.model, ', '.join(parts), self.chi2_dof,
                                           '; τ at its lower bound' if self.at_bound else '')


@dataclass
class ChangeTime:
    """Time until the change reaches ``threshold`` × scale: ``best`` from
    the fitted parameters, ``confident`` the lower bound at ``confidence``,
    both in the units of t (math.inf: not within ``horizon``); ``model``:
    the model they come from; ``extrapolated``: beyond the measured time."""
    threshold: float
    scale: float
    model: str
    best: float
    confident: float
    confidence: float
    horizon: float
    duration: float

    @property
    def extrapolated(self):
        return self.confident > self.duration

    def text(self, unit='s'):
        def fmt(v):
            return '> %.3g %s' % (self.horizon, unit) if math.isinf(v) else '%.3g %s' % (v, unit)
        return ('%.0f%% change: ≥ %s at %.0f%% confidence (best estimate %s; %s model%s)'
                % (100 * self.threshold, fmt(self.confident), 100 * self.confidence, fmt(self.best),
                   self.model, ', extrapolated' if self.extrapolated else ''))


@dataclass
class TrendComparison:
    """The four (or chosen) models fitted to one quantity over time."""
    t: np.ndarray
    y: np.ndarray
    sigma: np.ndarray
    fits: dict = field(default_factory=dict)
    c_hat: float = 1.0
    scatter_factor: float = None  # errors='scatter': the factor the given errors were scaled by
    criterion: str = 'AICc'
    best: str = ''
    stable: bool = None          # None when constant or linear was not fitted
    delta_constant_linear: float = math.nan
    change: ChangeTime = None
    label: str = ''
    notes: list = field(default_factory=list)
    min_tau: float = 0.0          # the exponentials' lower bound on τ (0: none)
    chosen: str = ''              # the model the user chose for the change time ('' : the criterion's)
    change_args: dict = field(default_factory=dict)

    def choose(self, model):
        """Take the change time from ``model`` (the user's choice; None or ''
        goes back to the criterion's), as compare computed it."""
        if not model:
            self.chosen = ''
            if self.change_args.get('auto') is not None:
                self.change = self.change_args['auto']
            return self.change
        f = self.fits.get(model)
        if f is None or not f.ok:
            raise ValueError('model %r was not fitted here' % model)
        a = self.change_args
        self.change_args.setdefault('auto', self.change)
        self.chosen = model
        self.change = change_time(f, a['threshold'], a['scale'], a['confidence'], a['horizon'], a['duration'],
                                  t0=a['t0'])
        return self.change

    def ranked(self):
        return sorted((f for f in self.fits.values() if f.ok), key=lambda f: f.criterion)

    def verdict(self):
        if self.stable is None:
            return 'stability not judged (constant and linear both needed)'
        if self.stable:
            text = ('stable: a constant describes it as well as a line (%s difference %.1f ≤ %g)'
                    % (self.criterion, self.delta_constant_linear, STABLE_DELTA))
            other = self.fits.get(self.best)
            if self.best not in ('constant', 'linear') and other is not None:
                low = min(self.fits[m].criterion for m in ('constant', 'linear'))
                text += ('; but the %s model is better by %.1f: a change a line misses (an early fast one?)'
                         % (self.best, low - other.criterion))
            return text
        return 'changing: a line beats a constant by %.1f in %s' % (self.delta_constant_linear, self.criterion)

    def summary(self, unit='s'):
        lines = ['%s%s; best %s' % (self.label + ': ' if self.label else '', self.verdict(), self.best)]
        if self.change is not None:
            lines.append(self.change.text(unit))
        if self.scatter_factor is not None:
            lines.append('errors from the scatter (× %.2f the given ones)' % self.scatter_factor)
        if self.c_hat > 1:
            lines.append('scatter %.2f× the errors: %s with ĉ = %.2f' % (math.sqrt(self.c_hat), self.criterion,
                                                                          self.c_hat))
        return '; '.join(lines)

    def table(self):
        """One row per model: model, k, χ²/dof, criterion, Δ, weight, parameters."""
        return [dict(model=f.model, k=f.k, chi2_dof=f.chi2_dof, criterion=f.criterion, delta=f.delta,
                     weight=f.weight, bic=f.bic, ok=f.ok, message=f.message,
                     params='; '.join('%s=%.6g±%.3g' % (n, v, e) for n, v, e in zip(f.names, f.params, f.errors))
                     if f.ok else '')
                for f in (self.fits[m] for m in MODELS if m in self.fits)]


def trend_rows(comparisons):
    """One row per quantity and model of ``comparisons`` ([(quantity, TrendComparison)]): its ``table()`` row with the
    quantity, whether the model is the best and the comparison stable, and the change time where the model is the
    change's. A burn test's rows (``BurnResult.table``) and a Dynamics track's (#961 row 8)."""
    rows = []
    for q, c in comparisons:
        for r in c.table():
            r = dict(r, quantity=q, best=(r['model'] == c.best), stable=c.stable)
            if c.change is not None and r['model'] == c.change.model:
                r.update(change_threshold=c.change.threshold, change_time=c.change.best,
                         change_time_confident=c.change.confident, confidence=c.change.confidence)
            rows.append(r)
    return rows


def save_pair(name, ending, head, columns, data, rows, title):
    """Write ``<name><ending>.txt``, ``data``'s ``columns`` tab-separated at %.6g under the ``#`` lines ``head`` and
    the columns' names, and ``<name><ending>_trends.txt``, the ``#`` line ``title``, the keys of ``rows``
    (``trend_rows``) in the order met and a line per row (a float at %.6g, None empty): the pair the old GUI's burn
    test Export writes (burntabs.exportBurn, F95 B9), in UTF-8, which File › Export… writes for a Dynamics page's run
    on show (#961 row 8). Returns the two paths."""
    values, fits = name + ending + '.txt', name + ending + '_trends.txt'
    np.savetxt(values, data, fmt='%.6g', delimiter='\t', header='%s\n%s' % (head, '\t'.join(columns)),
               encoding='utf-8')
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(fits, 'w', encoding='utf-8') as f:
        f.write('# %s\n' % title)
        f.write('\t'.join(keys) + '\n')
        for r in rows:
            f.write('\t'.join('' if r.get(k) is None else ('%.6g' % r[k] if isinstance(r.get(k), float) else str(r[k]))
                              for k in keys) + '\n')
    return [values, fits]


# ---- fitting ----------------------------------------------------------------

def _wls(A, y, w):
    """Weighted linear least squares: (p, cov, chi2)."""
    Aw = A * w[:, None]
    yw = y * w
    p, *_ = np.linalg.lstsq(Aw, yw, rcond=None)
    r = yw - Aw @ p
    try:
        cov = np.linalg.inv(Aw.T @ Aw)
    except np.linalg.LinAlgError:
        cov = np.linalg.pinv(Aw.T @ Aw)
    return p, cov, float(r @ r)


def _fit_constant(t, y, s):
    w = 1 / s
    p, cov, chi2 = _wls(np.ones((t.size, 1)), y, w)
    return p, cov, chi2


# An axis whose values exceed this (a dose in photons, ~1e12; F98) is fitted by the linear model against
# t / 2**k and transformed back: [1, t] loses all precision there (its normal matrix has a condition
# number ~ t**2). Axes below it (times in seconds) are fitted as before, bit for bit (2026-11-24).
LINEAR_RESCALE_ABOVE = 1e5


def _fit_linear(t, y, s):
    T = float(np.max(np.abs(t))) if t.size else 0.0
    if not T > LINEAR_RESCALE_ABOVE or not np.isfinite(T):
        return _wls(np.column_stack([np.ones_like(t), t]), y, 1 / s)
    c = 2.0 ** -math.floor(math.log2(T))
    p, cov, chi2 = _wls(np.column_stack([np.ones_like(t), t * c]), y, 1 / s)
    d = np.array([1.0, c])
    return p * d, cov * np.outer(d, d), chi2


def _rates(T, n=81, kmax=math.inf):
    """Trial rates k for the exponentials: ±1/τ with τ from T/50 (or
    1/kmax, the lower bound, if longer) to 100 T."""
    hi = min(50 / T, kmax)
    lo = min(1 / (100 * T), hi / 10)
    r = np.geomspace(lo, hi, n // 2)
    return np.concatenate([-r[::-1], [0.0], r])


def _min_spacing_tau(t, frames=MIN_TAU_FRAMES):
    """``frames`` × the median spacing of the sorted points (0 for fewer than 2)."""
    d = np.diff(np.sort(np.asarray(t, float)))
    d = d[d > 0]
    return float(frames * np.median(d)) if d.size else 0.0


def _fit_exponential(t, y, s, kmax=math.inf):
    """a·exp(k t): k on a grid with a by linear least squares (variable
    projection), then refined with curve_fit from the best grid point;
    |k| ≤ kmax (1/min_tau)."""
    T = max(t.max() - t.min(), 1e-12)
    w = 1 / s
    best = None
    for k in _rates(T, kmax=kmax):
        p, _, chi2 = _wls(np.exp(k * t)[:, None], y, w)
        if best is None or chi2 < best[0]:
            best = (chi2, p[0], k)
    p0 = [best[1], best[2]]
    kw = {} if not np.isfinite(kmax) else dict(bounds=([-np.inf, -kmax], [np.inf, kmax]))
    try:
        with np.errstate(over='ignore', invalid='ignore'):
            p, cov = curve_fit(_f('exponential'), t, y, p0=p0, sigma=s, absolute_sigma=True, maxfev=20000, **kw)
    except (RuntimeError, ValueError):
        p, cov = np.array(p0), None
    chi2 = float(np.sum(((y - model_value('exponential', p, t)) / s) ** 2))
    if chi2 > best[0] * (1 + 1e-9):           # the refinement went astray: keep the grid point
        p = np.array(p0)
        chi2 = best[0]
        cov = None
    if cov is None or not np.all(np.isfinite(cov)):
        cov = _numeric_cov('exponential', p, t, s)
    return np.asarray(p, float), cov, chi2


# The grid's screening: pairs whose batched χ² is within this fraction of the least are fitted again exactly, one
# at a time, and the loop picks among them. Measured 2026-12-03 (#398): the batched χ² differs from the loop's by
# at most 4.6e-11 of it, over 150 flat, linear and exponential curves × 820 pairs, condition numbers up to 1e10;
# 1e-6 leaves a margin of 20 000.
GRID_TIE = 1e-6


def _grid_double_loop(t, y, w, ks, pairs=None):
    """The grid of rate pairs one at a time: the least χ² (first in the order of ``pairs`` among equals) as
    (χ², a1, k1, a2, k2), None when no pair has a usable (cond ≤ 1e10) design matrix."""
    best = None
    if pairs is None:
        pairs = [(a, b) for a in range(len(ks)) for b in range(a + 1, len(ks))]
    for a, b in pairs:
        k1, k2 = ks[a], ks[b]
        A = np.column_stack([np.exp(k1 * t), np.exp(k2 * t)])
        if np.linalg.cond(A * w[:, None]) > 1e10:
            continue
        p, _, chi2 = _wls(A, y, w)
        if best is None or chi2 < best[0]:
            best = (chi2, p[0], k1, p[1], k2)
    return best


def _grid_double(t, y, w, ks):
    """The best pair of rates of the grid for the double exponential, amplitudes by linear least squares. All the
    pairs are screened at once (one batched SVD gives each pair's condition number and χ²), then the pairs
    within ``GRID_TIE`` of the least are fitted again as before, in the old order, so the choice, and the
    amplitudes it starts from, are the one-at-a-time loop's bit for bit (2026-12-03, #398)."""
    I, J = np.triu_indices(len(ks), 1)                   # the pairs in the loop's order
    with np.errstate(all='ignore'):
        E = np.exp(ks[:, None] * t[None, :])
        if not np.all(np.isfinite(E)) or not np.all(np.isfinite(w)):
            return _grid_double_loop(t, y, w, ks)
        Aw = np.stack([E[I], E[J]], axis=2) * w[None, :, None]
        try:
            U, sv, Vh = np.linalg.svd(Aw, full_matrices=False)
        except np.linalg.LinAlgError:
            return _grid_double_loop(t, y, w, ks)
        cond = sv[:, 0] / sv[:, 1]
        yw = y * w
        c = np.einsum('pni,n->pi', U, yw) / sv
        p = np.einsum('pji,pj->pi', Vh, c)
        r = yw[None, :] - np.einsum('pni,pi->pn', Aw, p)
        chi2 = np.einsum('pn,pn->p', r, r)
        usable = ~(cond > 1e10)                           # as the loop: a NaN condition number is let through
    if not usable.any() or not np.all(np.isfinite(chi2[usable])):
        return _grid_double_loop(t, y, w, ks)
    lo = chi2[usable].min()
    near = np.flatnonzero(usable & (chi2 <= lo * (1 + GRID_TIE) + 1e-300))
    return _grid_double_loop(t, y, w, ks, [(I[i], J[i]) for i in near])


def _fit_double(t, y, s, kmax=math.inf):
    """a1·exp(k1 t) + a2·exp(k2 t): (k1, k2) on a grid with the amplitudes
    by linear least squares, then refined; k1 is the faster (|k1| ≥ |k2|);
    |k| ≤ kmax (1/min_tau)."""
    T = max(t.max() - t.min(), 1e-12)
    w = 1 / s
    ks = _rates(T, 41, kmax)
    best = _grid_double(t, y, w, ks)
    if best is None:
        raise RuntimeError('no usable pair of rates')
    p0 = list(best[1:])
    kw = {} if not np.isfinite(kmax) else dict(bounds=([-np.inf, -kmax, -np.inf, -kmax], [np.inf, kmax, np.inf, kmax]))
    try:
        with np.errstate(over='ignore', invalid='ignore'):
            p, cov = curve_fit(_f('double exponential'), t, y, p0=p0, sigma=s, absolute_sigma=True, maxfev=40000, **kw)
    except (RuntimeError, ValueError):
        p, cov = np.array(p0), None
    chi2 = float(np.sum(((y - model_value('double exponential', p, t)) / s) ** 2))
    if not np.isfinite(chi2) or chi2 > best[0] * (1 + 1e-9):
        p, chi2, cov = np.array(p0), best[0], None
    if abs(p[1]) < abs(p[3]):
        p = np.array([p[2], p[3], p[0], p[1]])
        if cov is not None:
            idx = [2, 3, 0, 1]
            cov = cov[np.ix_(idx, idx)]
    if cov is None or not np.all(np.isfinite(cov)):
        cov = _numeric_cov('double exponential', p, t, s)
    return np.asarray(p, float), cov, chi2


def _numeric_cov(model, p, t, s):
    """(JᵀWJ)⁻¹ from a numerical Jacobian, for when curve_fit gave none."""
    p = np.asarray(p, float)
    J = np.empty((t.size, p.size))
    for j in range(p.size):
        h = 1e-6 * max(abs(p[j]), 1e-12) if p[j] != 0 else 1e-9
        dp = np.zeros_like(p)
        dp[j] = h
        J[:, j] = (model_value(model, p + dp, t) - model_value(model, p - dp, t)) / (2 * h)
    J = J / s[:, None]
    try:
        return np.linalg.inv(J.T @ J)
    except np.linalg.LinAlgError:
        return np.linalg.pinv(J.T @ J)


def _rescaled(fitter):
    """An exponential fitter run on t / 2**k when |t| exceeds
    LINEAR_RESCALE_ABOVE (a dose in photons, ~1e12: the bounded fit loses
    precision there), its rates and their covariance transformed back. Axes
    below it (seconds) are fitted as they are."""
    def fit(t, y, s, kmax=math.inf):
        T = float(np.max(np.abs(t))) if t.size else 0.0
        if not T > LINEAR_RESCALE_ABOVE or not np.isfinite(T):
            return fitter(t, y, s, kmax)
        c = 2.0 ** -math.floor(math.log2(T))
        p, cov, chi2 = fitter(t * c, y, s, kmax / c if np.isfinite(kmax) else math.inf)
        d = np.ones(len(p))
        d[1::2] = c                       # (amplitude, rate) pairs: a rate in 1/(t c) is c × a rate in 1/t
        return p * d, cov * np.outer(d, d), chi2
    return fit


def _y_rescaled(fitter):
    """An exponential fitter run on y and its σ divided by a power of two near the size of the data (the median of
    |y|), its amplitudes and their covariance multiplied back (#944). The bounded refinement (``curve_fit``'s
    trust region, ``x_scale`` 1) then sees amplitudes of order one whatever the unit, so the fit, the model chosen
    and the change times do not depend on the scale of the intensities (invariant I58: before, NX scan 7's burn
    divided by its absorbers' transmission, x1.46e5, chose another model). A power of two divides exactly, so data
    of order one are fitted as before, bit for bit, and a rescaling by a power of two changes nothing at all."""
    def fit(t, y, s, kmax=math.inf):
        a = np.abs(np.asarray(y, float))
        a = a[np.isfinite(a) & (a > 0)]
        m = float(np.median(a)) if a.size else 0.0
        c = 2.0 ** round(math.log2(m)) if m > 0 and np.isfinite(m) else 1.0
        if c == 1.0 or not np.isfinite(c) or c == 0.0:
            return fitter(t, y, s, kmax)
        p, cov, chi2 = fitter(t, y / c, s / c, kmax)
        d = np.ones(len(p))
        d[0::2] = c                       # (amplitude, rate) pairs: an amplitude in units of c
        return p * d, cov * np.outer(d, d), chi2
    return fit


FITTERS = {'constant': _fit_constant, 'linear': _fit_linear,
           'exponential': _y_rescaled(_rescaled(_fit_exponential)),
           'double exponential': _y_rescaled(_rescaled(_fit_double))}


def _criterion(chi2, k, n, c_hat):
    """AICc (c_hat = 1) or QAICc (c_hat > 1, one more parameter) and BIC."""
    kk = k + (1 if c_hat > 1 else 0)
    x = chi2 / c_hat
    corr = 2 * kk * (kk + 1) / (n - kk - 1) if n - kk - 1 > 0 else math.inf
    return x + 2 * kk + corr, x + kk * math.log(n)


def compare(t, y, sigma=None, models=MODELS, threshold=0.05, scale=None, confidence=0.95,
            horizon=None, label='', overdispersion=True, t0=None, errors='given', min_tau=None):
    """Fit ``models`` to (t, y ± sigma) and compare them (module docstring).

    ``scale``: what the change is measured against (default |f(0)| of the
    model used, i.e. a relative change); ``horizon``: how far the change
    time is searched (default 100 × the measured duration); ``t0``: when
    the change is counted from (default the first point's time; burn tests
    pass 0, the start of the first exposure);
    ``overdispersion``: use QAICc when the scatter exceeds the errors;
    ``errors``: 'given' (σ as absolute errors) or 'scatter' (σ only as
    relative weights between points, their scale taken from the scatter
    about the most general model: for relative changes, where the
    absolute σ of a derived quantity is not trusted; owner, 2026-11-21).
    Points with a non-finite value or error, or error ≤ 0, are dropped (noted).
    ``min_tau``: the exponentials' shortest time constant, in t's units
    (default MIN_TAU_FRAMES × the median spacing of the points; 0: none)."""
    t = np.asarray(t, float)
    y = np.asarray(y, float)
    models = [m for m in MODELS if m in models]
    for m in models:
        if m not in MODELS:
            raise ValueError('unknown model %r' % m)
    notes = []
    if sigma is None:
        s = None
        good = np.isfinite(t) & np.isfinite(y)
    else:
        s = np.asarray(sigma, float)
        good = np.isfinite(t) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    if not np.all(good):
        notes.append('%d point(s) without a usable value or error dropped' % int(np.sum(~good)))
    t, y = t[good], y[good]
    order = np.argsort(t, kind='stable')
    t, y = t[order], y[order]
    if s is not None:
        s = s[good][order]
    out = TrendComparison(t, y, s, label=label, notes=notes)
    out.min_tau = _min_spacing_tau(t) if min_tau is None else float(min_tau)
    kmax = 1.0 / out.min_tau if out.min_tau > 0 else math.inf
    n = t.size
    if n < 3:
        out.notes.append('fewer than 3 points: nothing fitted')
        return out
    estimate_sigma = s is None
    if estimate_sigma:
        s = np.ones(n)
    for m in models:
        f = TrendFit(m, n=n)
        if n <= f.k:
            f.message = 'needs more than %d points' % f.k
        else:
            try:
                f.params, f.cov, f.chi2 = (FITTERS[m](t, y, s, kmax) if m in ('exponential', 'double exponential')
                                           else FITTERS[m](t, y, s))
                f.ok = bool(np.all(np.isfinite(f.params)) and np.isfinite(f.chi2))
                if f.ok and np.isfinite(kmax) and m in ('exponential', 'double exponential'):
                    rates = f.params[1::2]
                    f.at_bound = bool(np.any(np.abs(rates) >= kmax * (1 - 1e-6)))
                if not f.ok:
                    f.message = 'did not converge'
            except (RuntimeError, ValueError, np.linalg.LinAlgError) as e:
                f.message = 'failed: %s' % e
        out.fits[m] = f
    fitted = [f for f in out.fits.values() if f.ok]
    if not fitted:
        return out
    allowed = [f for f in fitted if not f.at_bound] or fitted     # a fit at the τ bound cannot be the default
    if len(allowed) < len(fitted):
        out.notes.append('%s at the shortest time constant allowed (%.3g): shown, not used by default'
                         % (', '.join(f.model for f in fitted if f.at_bound), out.min_tau))
    general = max(allowed, key=lambda f: (f.k, -f.chi2))
    if errors not in ('given', 'scatter'):
        raise ValueError("errors %r: 'given' or 'scatter'" % errors)
    if estimate_sigma or errors == 'scatter':
        var = general.chi2 / general.dof if general.dof > 0 else np.var(y)
        var = var if var > 0 and np.isfinite(var) else 1.0
        for f in fitted:
            f.chi2 /= var
            f.cov = f.cov * var
        out.sigma = s = s * math.sqrt(var)
        out.scatter_factor = math.sqrt(var)
        out.notes.append('errors estimated from the scatter about the %s model' % general.model
                         if estimate_sigma else
                         'errors scaled to the scatter about the %s model (× %.2f): only their ratios used'
                         % (general.model, math.sqrt(var)))
    elif overdispersion and general.dof > 0 and general.chi2_dof > 1:
        out.c_hat = general.chi2_dof
        out.criterion = 'QAICc'
        for f in fitted:
            f.cov = f.cov * out.c_hat
    for f in fitted:
        f.criterion, f.bic = _criterion(f.chi2, f.k, n, out.c_hat)
    lo = min(f.criterion for f in fitted)
    tot = 0.0
    for f in fitted:
        f.delta = f.criterion - lo
        f.weight = math.exp(-0.5 * f.delta)
        tot += f.weight
    for f in fitted:
        f.weight /= tot
    out.best = min(allowed, key=lambda f: f.criterion).model
    c, l = out.fits.get('constant'), out.fits.get('linear')
    if c is not None and l is not None and c.ok and l.ok:
        out.delta_constant_linear = c.criterion - l.criterion
        out.stable = out.delta_constant_linear <= STABLE_DELTA
    changing = [f for f in allowed if f.model != 'constant']
    if changing:
        use = min(changing, key=lambda f: f.criterion)
        const = out.fits.get('constant')
        lin = out.fits.get('linear')
        if (const is not None and const.ok and const.criterion <= use.criterion and lin is not None and lin.ok):
            # nothing beats the constant: the bound is on a steady drift the data still allow,
            # not on a curved model that the data do not support
            use = lin
        start = float(t.min()) if t0 is None else float(t0)
        duration = float(t.max() - start)
        hz = horizon if horizon is not None else 100 * max(duration, 1e-12)
        out.change = change_time(use, threshold, scale, confidence, hz, duration, t0=start)
        out.change_args = dict(threshold=threshold, scale=scale, confidence=confidence, horizon=hz,
                               duration=duration, t0=start)
    return out


def _crossings(model, P, threshold, scale, grid, t0):
    """First time after ``t0`` at which |f(t) − f(t0)| / scale reaches
    ``threshold``, for each parameter row of ``P`` (math.inf: not on the
    grid; nan: no usable scale). Linear interpolation between grid points."""
    P = np.atleast_2d(np.asarray(P, float))
    cols = [P[:, j:j + 1] for j in range(P.shape[1])]
    f = model_value(model, cols, grid[None, :])
    f0 = model_value(model, cols, np.array([[t0]]))[:, :1]
    sc = np.abs(f0) if scale is None else np.full_like(f0, float(scale))
    with np.errstate(invalid='ignore', divide='ignore'):
        r = np.abs(f - f0) / sc
    hit = r >= threshold
    any_ = hit.any(axis=1)
    j = np.where(any_, hit.argmax(axis=1), 0)
    rows = np.arange(P.shape[0])
    jm = np.maximum(j - 1, 0)
    a, b = r[rows, jm], r[rows, j]
    with np.errstate(invalid='ignore', divide='ignore'):
        frac = np.where(b > a, (threshold - a) / (b - a), 0.0)
    tc = np.where(j == 0, grid[0], grid[jm] + frac * (grid[j] - grid[jm])) - t0
    tc = np.where(any_, tc, math.inf)
    bad = ~np.isfinite(sc[:, 0]) | (sc[:, 0] == 0)
    return np.where(bad, math.nan, tc)


def change_time(fit, threshold=0.05, scale=None, confidence=0.95, horizon=None, duration=None, t0=0.0,
                draws=DRAWS, seed=SEED):
    """ChangeTime for one fitted model (module docstring)."""
    if horizon is None:
        horizon = 100.0 * (duration or 1.0)
    grid = t0 + np.concatenate([[0.0], np.geomspace(horizon * 1e-6, horizon, 1500)])
    best = float(_crossings(fit.model, fit.params[None, :], threshold, scale, grid, t0)[0])
    rng = np.random.default_rng(seed)
    try:
        samples = rng.multivariate_normal(fit.params, fit.cov, size=draws, method='svd')
    except (ValueError, np.linalg.LinAlgError):
        samples = np.tile(fit.params, (draws, 1))
    times = _crossings(fit.model, samples, threshold, scale, grid, t0)
    times = times[~np.isnan(times)]
    conf = float(np.quantile(times, 1 - confidence)) if times.size else math.nan
    return ChangeTime(threshold, scale if scale is not None else abs(float(fit(np.array([t0]))[0])), fit.model,
                      best, conf, confidence, horizon, duration if duration is not None else 0.0)


# ---- comparing the models (#219; the owner, 2026-11-29: "make it easy to compare fit models rather than stressing
#      about which to trust") ----------------------------------------------------------------------------------------

PLAUSIBLE = 0.05      # a model with at least this Akaike weight counts as plausible in ``agreement`` (an assumption)


@dataclass
class ModelRow:
    """One model of a comparison, side by side with the others: its ``support`` (Akaike weight), χ²/dof, the
    change time it gives (``change``, a ChangeTime, or None), whether its time constant sits at the lower bound,
    whether it is the criterion's best and whether the user chose it."""
    model: str
    ok: bool
    support: float
    chi2_dof: float
    change: object
    at_bound: bool
    best: bool
    chosen: bool
    describe: str


def model_rows(comparison):
    """A ModelRow per fitted model of ``comparison`` (a TrendComparison), in ``MODELS`` order, each with the change
    time computed from that model alone (as ``choose`` would)."""
    a = comparison.change_args or {}
    rows = []
    for m in MODELS:
        f = comparison.fits.get(m)
        if f is None:
            continue
        ch = None
        if f.ok and a:
            try:
                ch = change_time(f, a['threshold'], a['scale'], a['confidence'], a['horizon'], a['duration'],
                                 t0=a.get('t0', 0.0))
            except (KeyError, ValueError, np.linalg.LinAlgError):
                ch = None
            if ch is not None and m == 'constant':      # a constant never changes: no change within any horizon
                ch.best = ch.confident = math.inf
        rows.append(ModelRow(m, f.ok, float(f.weight) if f.ok else 0.0, f.chi2_dof, ch, bool(f.at_bound),
                             m == comparison.best, m == comparison.chosen, f.describe()))
    return rows


def agreement(rows, min_support=PLAUSIBLE):
    """How much the choice of model matters: (low, high, models) of the confident change times of the plausible
    models (support ≥ ``min_support``, not at the τ bound), math.inf for one that reaches no change within its
    horizon; None when no model is plausible."""
    use = [r for r in rows if r.ok and r.support >= min_support and not r.at_bound and r.change is not None]
    if not use:
        return None
    times = [r.change.confident for r in use]
    return min(times), max(times), [r.model for r in use]


def agreement_text(rows, unit='s', min_support=PLAUSIBLE):
    """One sentence: how far the plausible models' change times are apart."""
    ag = agreement(rows, min_support)
    if ag is None:
        return 'no model has %d %% support' % round(100 * min_support)
    lo, hi, models = ag
    fmt = lambda v: 'beyond the horizon' if math.isinf(v) else '%.3g %s' % (v, unit)
    if len(models) == 1:
        return 'one plausible model (%s): ≥ %s' % (models[0], fmt(lo))
    if math.isinf(lo):
        return '%d plausible models; none reaches the change within the horizon' % len(models)
    if math.isinf(hi):
        return '%d plausible models: from ≥ %s to beyond the horizon' % (len(models), fmt(lo))
    return '%d plausible models: ≥ %s to ≥ %s, within ×%.2g of each other' % (len(models), fmt(lo), fmt(hi),
                                                                          hi / lo if lo > 0 else math.inf)


# ---- #716: the points' scatter against their counting errors, from short straight lines ----
BLOCK_POINTS = 6            # the owner, 2026-12-16: "the residuals of every 6-point linear fit"
BLOCK_STEP = 1              # the owner, 2026-12-16: sliding windows (each point in up to 6 lines), not blocks
BLOCK_MIN_POINTS = 3        # a line needs at least this many points (1 degree of freedom)
RANGE_DRAWS = 20000         # Monte Carlo draws for the counting-alone range of overlapping windows
RANGE_SEED = 716


@dataclass
class BlockResiduals:
    """``block_residuals``'s result. One entry per (window, point): ``t``, ``y``, ``sigma`` (the point's counting
    error, as given), ``residual`` (y − that window's line), ``sigma_residual`` (the residual's own expected
    error, σ·√(1 − h) for the point's leverage h in that window's fit), ``window`` (the window's index) and
    ``index`` (the point's index among the points kept, so the entries of one point can be gathered). With sliding
    windows a point has up to ``n`` entries. Per window: ``starts``/``ends`` (first and last time),
    ``window_chi2``, ``window_dof``. Pooled: ``chi2`` = Σ window χ², ``dof`` = Σ (m − 2), ``ratio`` = chi2/dof
    (≈ 1 when the points scatter as their errors say) and its central ``range`` for counting alone, and
    ``factor`` = √ratio: the errors would have to be this many times larger to explain the scatter (``extra``:
    √max(ratio − 1, 0), the extra term in quadrature in units of the counting error). ``left_out``: points
    without a finite value and positive error, and (blocks only) a last block shorter than ``BLOCK_MIN_POINTS``;
    ``notes`` say so."""
    t: np.ndarray
    y: np.ndarray
    sigma: np.ndarray
    residual: np.ndarray
    sigma_residual: np.ndarray
    window: np.ndarray
    index: np.ndarray
    starts: np.ndarray
    ends: np.ndarray
    window_chi2: np.ndarray
    window_dof: np.ndarray
    chi2: float
    dof: int
    ratio: float
    range: tuple
    factor: float
    extra: float
    points: int
    n: int = BLOCK_POINTS
    step: int = BLOCK_STEP
    left_out: int = 0
    notes: list = field(default_factory=list)

    def summary(self):
        """One line for a legend: 'χ²/dof 1.42 (counting alone: 0.71–1.35) over 16 sliding 6-point lines; scatter
        ×1.19 the counting error'."""
        if not self.dof:
            return 'no line of %d points to fit' % BLOCK_POINTS
        kind = 'sliding %d-point lines' % self.n if self.step < self.n else '%d-point blocks' % self.n
        return ('χ²/dof %.3g (counting alone: %.3g–%.3g) over %d %s; scatter ×%.3g the counting error'
                % (self.ratio, self.range[0], self.range[1], len(self.window_dof), kind, self.factor))


def _windows(m, n, step, min_points):
    """[(a, b)] index ranges of the windows over m points, and the number of points left without one. Windows of
    n points every ``step``; with step < n they cover every point once m ≥ n. With step = n (blocks) a last,
    shorter block of at least ``min_points`` is fitted too. Fewer than n points in all: one window of them all
    when there are at least ``min_points``."""
    if m < n:
        return ([(0, m)], 0) if m >= min_points else ([], m)
    wins = [(a, a + n) for a in range(0, m - n + 1, step)]
    end = wins[-1][1]
    if end < m:
        if step >= n and m - end >= min_points:
            wins.append((end, m))
        elif step < n:
            wins.append((m - n, m))                    # the last points get a window ending on them
        else:
            return wins, m - end
    return wins, 0


def _counting_range(lams, dof, confidence):
    """The central ``confidence`` range of Σ λ_i z_i² / dof (z standard normal): the pooled χ²/dof for counting
    alone when windows overlap, where the window χ² are not independent and the plain χ² law is too narrow. The
    λ are the eigenvalues of the sum of the windows' residual projectors (whitened); their sum is dof."""
    lams = lams[lams > 1e-12]
    rng = np.random.default_rng(RANGE_SEED)
    q = np.zeros(RANGE_DRAWS)
    for k in range(0, lams.size, 256):
        part = lams[k:k + 256]
        q += (rng.standard_normal((RANGE_DRAWS, part.size)) ** 2) @ part
    lo, hi = np.quantile(q / dof, [(1 - confidence) / 2, (1 + confidence) / 2])
    return float(lo), float(hi)


def block_residuals(t, y, sigma, n=BLOCK_POINTS, step=BLOCK_STEP, min_points=BLOCK_MIN_POINTS, confidence=0.95):
    """The residuals of straight lines fitted to windows of ``n`` consecutive points (time order), weighted by
    ``sigma``, and their pooled χ² against the counting errors (#716, the owner, 2026-12-16: a burn's points
    against their counting uncertainty, "similar to the 'extra scatter' 'noise' issues"). Short lines follow slow
    trends, so what is left is the point-to-point scatter, to be read against σ.

    ``step`` = 1 (the default, the owner's choice): sliding windows, so a point is in up to n lines and has a
    residual from each. Overlapping windows make the window χ² correlated: the pooled χ²/dof still averages 1 for
    counting alone, but its ``range`` is then the exact law of the quadratic form (a weighted sum of χ²₁, from the
    eigenvalues of the summed residual projectors; Monte Carlo, fixed seed), not the plain χ² law. ``step`` = n:
    consecutive blocks, one residual per point, the plain χ² law with Σ(m − 2) degrees of freedom; a last block of
    ``min_points`` to n − 1 points is fitted too, a shorter one left out. Returns a BlockResiduals."""
    from scipy.stats import chi2 as chi2_dist
    t, y, s = (np.asarray(a, float).ravel() for a in (t, y, sigma))
    if not (t.size == y.size == s.size):
        raise ValueError('t, y and sigma differ in length (%d, %d, %d)' % (t.size, y.size, s.size))
    n, step = int(n), int(step)
    if n < 3 or not 1 <= step <= n:
        raise ValueError('n must be at least 3 and step from 1 to n (n %d, step %d)' % (n, step))
    ok = np.isfinite(t) & np.isfinite(y) & np.isfinite(s) & (s > 0)
    notes = []
    if not ok.all():
        notes.append('%d of %d points left out: no finite value or positive error' % (int((~ok).sum()), ok.size))
    order = np.argsort(t[ok], kind='stable')
    t, y, s = t[ok][order], y[ok][order], s[ok][order]
    m = t.size
    wins, short = _windows(m, n, step, min_points)
    if short and wins:
        notes.append('the last %d point(s) left out: fewer than %d for a line' % (short, min_points))
    elif not wins:
        notes.append('fewer than %d points: no line to fit' % min_points)
    M = np.zeros((m, m)) if step < n and wins else None
    cols = {k: [] for k in ('t', 'y', 's', 'r', 'sr', 'w', 'i')}
    starts, ends, wchi, wdof = [], [], [], []
    for j, (a, b) in enumerate(wins):
        tt, yy, ss = t[a:b], y[a:b], s[a:b]
        tc = tt - tt.mean()                                    # centred: the normal matrix stays well conditioned
        A = np.column_stack([np.ones_like(tc), tc])
        w = 1.0 / ss
        p, cov, c2 = _wls(A, yy, w)
        r = yy - A @ p
        Aw = A * w[:, None]
        H = Aw @ cov @ Aw.T                                    # whitened hat matrix of this window
        h = np.diag(H)
        if M is not None:
            M[a:b, a:b] += np.eye(b - a) - H
        for key, v in (('t', tt), ('y', yy), ('s', ss), ('r', r), ('sr', ss * np.sqrt(np.clip(1 - h, 0, None))),
                       ('w', np.full(b - a, j)), ('i', np.arange(a, b))):
            cols[key].append(v)
        starts.append(tt[0])
        ends.append(tt[-1])
        wchi.append(c2)
        wdof.append(b - a - 2)
    cat = {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in cols.items()}
    dof = int(sum(wdof))
    chi2 = float(sum(wchi))
    if dof > 0:
        ratio = chi2 / dof
        if M is not None:
            rng_ = _counting_range(np.linalg.eigvalsh(M), dof, confidence)
        else:
            lo, hi = chi2_dist.ppf([(1 - confidence) / 2, (1 + confidence) / 2], dof) / dof
            rng_ = (float(lo), float(hi))
    else:
        ratio, rng_ = math.nan, (math.nan, math.nan)
    covered = np.unique(cat['i']).size if cat['i'].size else 0
    return BlockResiduals(t=cat['t'], y=cat['y'], sigma=cat['s'], residual=cat['r'], sigma_residual=cat['sr'],
                          window=cat['w'].astype(int), index=cat['i'].astype(int), starts=np.array(starts),
                          ends=np.array(ends), window_chi2=np.array(wchi), window_dof=np.array(wdof, int),
                          chi2=chi2, dof=dof, ratio=float(ratio), range=rng_,
                          factor=float(math.sqrt(ratio)) if dof > 0 else math.nan,
                          extra=float(math.sqrt(max(ratio - 1.0, 0.0))) if dof > 0 else math.nan,
                          points=int(covered), n=n, step=step, left_out=int((~ok).sum()) + (m - covered),
                          notes=notes)
