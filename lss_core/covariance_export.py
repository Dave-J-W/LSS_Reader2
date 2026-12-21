"""Stitched reflectivity with its covariance, and the xmodfit sidecar files.

The contract is ``docs/handoff/19-lss-reader-covariance-contract.md``
(schema version 1; XModFit reads it): beside every ``<name>_ref.txt`` /
``<name>_rrf.txt`` a ``<name>_ref.cov.json`` / ``<name>_rrf.cov.json``
with the counting-only error ``sigma_meas`` (N), the region weights W
(N × K, rows sum to 1) and the covariance Σ (K × K, natural-log units,
anchor row and column zero) of the scans' log scale errors. The dataset
covariance is then C_log = diag((σ_meas/y)²) + W Σ Wᵀ. Why and how a fit
uses it: ``docs/reports/downstream_covariance.md``.

What is here:

* ``CovData``: x, y, σ_meas, W, Σ (and the error column written beside
  them) with the transforms a reduction applies, point for point
  (``take``/``sort``/``cut``, ``scale`` (normalisation), ``divide``
  (Fresnel), ``shift_x`` (Q_z offset), ``average`` (binning), ``concat``
  (two stitched sets joined by a further factor)); W and Σ follow each
  of them exactly (Σ is in log units, so scaling never changes it).
* ``legacy_chain``: the reader's legacy patch (``reflectivity.patch``)
  replayed with W and σ_meas carried beside it (hand-off §3.1, §3.3) and
  Σ from the legacy factors by the §3.4 recursion. Its data are the
  legacy chain's, bit for bit, so the legacy text files stay as they are.
* ``corrected_chain``: the hand-off's corrected chain (§3.2: each factor
  fitted against counting errors, absolute σ, inflate-only χ²; the same
  merge as the legacy one).
* ``from_stitched``: a ``patching.Stitched`` (the joint fit's output).
* ``finish``: the window's normalisation, sort, Q_z offset and Fresnel
  division (``reflectivity.finish``) applied to a ``CovData``.
* ``sidecar_dict``/``write_sidecar``/``save``: the files.

The reading side (validation as XModFit does it, χ², a reference GLS
fitter) is ``lss_core.gls``.
"""
import json
import math
import os
import subprocess
from dataclasses import dataclass, field, replace

import numpy as np

from . import stitching
from . import uncertainty as unc

FORMAT = 'xmodfit-covariance'
VERSION = 1
TEXT_FMT = '%.4e\t%.4e\t%.4e'      # the window's (and reflectivity.save's) format, hand-off T9


def producer_version():
    """`git describe` of this checkout, or 'unknown' (informational only)."""
    try:
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out = subprocess.run(['git', 'describe', '--always', '--dirty'], cwd=here, capture_output=True,
                             text=True, timeout=5)
        return out.stdout.strip() or 'unknown'
    except Exception:
        return 'unknown'


# ---- the data with its covariance ------------------------------------------------------------

@dataclass
class CovData:
    """N stitched points and their covariance (hand-off 19 §2.2, §3).

    ``x``, ``y``: the columns of the data file; ``sigma_meas``: counting-only
    error (same units as y); ``W``: N × K weights of each point on the scans'
    log scales; ``Sigma``: K × K covariance of those log scales; ``labels``:
    K names ('S<scan>'); ``yerr``: the error column written to the data file
    (None: √ of the covariance diagonal, ``sigma_total``); ``provenance``:
    free-form, written into the sidecar."""
    x: np.ndarray
    y: np.ndarray
    sigma_meas: np.ndarray
    W: np.ndarray
    Sigma: np.ndarray
    labels: list
    yerr: np.ndarray = None
    provenance: dict = field(default_factory=dict)
    parameters: dict = None      # optional top-level keys for a fitter's priors (#378; ``fit_parameters``)
    optional_terms: list = None  # terms a fitter may switch on, never in 'stitch' (#375; ``with_between_scans``)

    def __post_init__(self):
        self.x = np.asarray(self.x, float)
        self.y = np.asarray(self.y, float)
        self.sigma_meas = np.asarray(self.sigma_meas, float)
        self.W = np.atleast_2d(np.asarray(self.W, float))
        self.Sigma = np.atleast_2d(np.asarray(self.Sigma, float))
        if self.yerr is not None:
            self.yerr = np.asarray(self.yerr, float)
        self.labels = [str(v) for v in self.labels]
        n, k = len(self.x), len(self.labels)
        if not (len(self.y) == len(self.sigma_meas) == n):
            raise ValueError('x, y, sigma_meas lengths %d, %d, %d differ' % (n, len(self.y), len(self.sigma_meas)))
        if self.W.shape != (n, k) or self.Sigma.shape != (k, k):
            raise ValueError('W %s and Sigma %s do not fit N = %d, K = %d' % (self.W.shape, self.Sigma.shape, n, k))
        if self.yerr is not None and len(self.yerr) != n:
            raise ValueError('yerr has %d values for %d points' % (len(self.yerr), n))

    @property
    def n(self):
        return len(self.x)

    @property
    def k(self):
        return len(self.labels)

    def sigma_total(self):
        """√(σ_meas² + y²·W_i Σ W_iᵀ): the covariance's diagonal in data units
        (hand-off §3.4, the corrected error column)."""
        return unc.total_sigma(self.y, self.sigma_meas, self.W, self.Sigma)

    def error_column(self):
        return self.sigma_total() if self.yerr is None else self.yerr

    def covariance(self, space='log', model=None):
        """N × N covariance (``uncertainty.stitched_covariance``)."""
        return unc.stitched_covariance(self.y, self.sigma_meas, self.W, self.Sigma, space, model)

    def array(self):
        """(N, 3) x, y, error column: what the data file holds."""
        return np.column_stack([self.x, self.y, self.error_column()])

    # -- transforms: each returns a new CovData, point for point --------------------------------
    def take(self, idx):
        """Rows ``idx`` (indices or a boolean mask), in that order: sorting,
        dropping points, cutting a Q range. Σ and the labels stay (a scan
        whose points are all gone keeps a zero column of W: harmless)."""
        idx = np.asarray(idx)
        if idx.dtype == bool:
            idx = np.flatnonzero(idx)
        return replace(self, x=self.x[idx], y=self.y[idx], sigma_meas=self.sigma_meas[idx], W=self.W[idx],
                       yerr=None if self.yerr is None else self.yerr[idx], provenance=dict(self.provenance))

    def sort(self):
        return self.take(np.argsort(self.x))

    def cut(self, xmin=-np.inf, xmax=np.inf):
        return self.take((self.x >= xmin) & (self.x <= xmax))

    def scale(self, c):
        """Divide y and its errors by ``c`` (a number or N values: a
        normalisation, a Fresnel curve). In log units nothing else moves."""
        c = np.broadcast_to(np.asarray(c, float), self.y.shape)
        return replace(self, y=self.y / c, sigma_meas=self.sigma_meas / c,
                       yerr=None if self.yerr is None else self.yerr / c, provenance=dict(self.provenance))

    divide = scale

    def shift_x(self, dx):
        return replace(self, x=self.x + dx, provenance=dict(self.provenance))

    def average(self, groups, weights='inverse-variance'):
        """Average groups of points (binning, merging repeats). ``groups``: a
        list of index lists, one per output point. Within a group with
        normalised weights w_j: ȳ = Σ w_j y_j, σ_meas = √(Σ w_j² σ_j²), and
        the W row is the linearised one, Σ_j (w_j y_j/ȳ) W_j (the share of
        each point in ȳ: exact to first order in the log scales; it equals
        Σ w_j W_j when the y_j agree). ``weights``: 'inverse-variance' (1/σ_meas²)
        or 'equal'. x is the weighted mean; the error column, if set, is
        dropped (recomputed as σ_total)."""
        xs, ys, ss, Ws = [], [], [], []
        for g in groups:
            g = np.asarray(g, int)
            if weights == 'equal':
                w = np.ones(len(g))
            elif weights == 'inverse-variance':
                w = 1.0 / self.sigma_meas[g] ** 2
            else:
                raise ValueError("weights %r: 'inverse-variance' or 'equal'" % weights)
            w = w / w.sum()
            yb = float(np.sum(w * self.y[g]))
            xs.append(float(np.sum(w * self.x[g])))
            ys.append(yb)
            ss.append(float(np.sqrt(np.sum(w ** 2 * self.sigma_meas[g] ** 2))))
            share = w * self.y[g] / yb if yb != 0 else w
            Ws.append(share @ self.W[g])
        return replace(self, x=np.array(xs), y=np.array(ys), sigma_meas=np.array(ss), W=np.array(Ws), yerr=None,
                       provenance=dict(self.provenance))

    def concat(self, other, link_error, link_row=None):
        """Join two stitched sets into one: ``other`` (scaled onto this
        set's level by a factor whose log error is ``link_error``, fitted
        against this set's scans with weights ``link_row`` (K of self; None:
        the last scan, a one-hot chain step). Σ of the result:
        [[Σ₁, Σ₁ a 1ᵀ], [1 aᵀ Σ₁, Σ₂ + (aᵀ Σ₁ a + e²) 1 1ᵀ]], with ``other``'s
        own anchor now shifted by the link (its W columns keep their rows).
        Labels must not repeat (two reductions of the same scan are not
        independent and cannot be joined this way)."""
        dup = set(self.labels) & set(other.labels)
        if dup:
            raise ValueError('labels %s appear in both sets: they share scans, so their errors are not independent'
                             % sorted(dup))
        k1, k2 = self.k, other.k
        a = np.zeros(k1)
        if link_row is None:
            a[-1] = 1.0
        else:
            a = np.asarray(link_row, float)
        S1, S2 = self.Sigma, other.Sigma
        one = np.ones(k2)
        S = np.zeros((k1 + k2, k1 + k2))
        S[:k1, :k1] = S1
        S[:k1, k1:] = np.outer(S1 @ a, one)
        S[k1:, :k1] = S[:k1, k1:].T
        S[k1:, k1:] = S2 + (a @ S1 @ a + float(link_error) ** 2) * np.outer(one, one)
        W = np.zeros((self.n + other.n, k1 + k2))
        W[:self.n, :k1] = self.W
        W[self.n:, k1:] = other.W
        ye = None
        if self.yerr is not None and other.yerr is not None:
            ye = np.concatenate([self.yerr, other.yerr])
        return CovData(np.concatenate([self.x, other.x]), np.concatenate([self.y, other.y]),
                       np.concatenate([self.sigma_meas, other.sigma_meas]), W, S, self.labels + other.labels, ye,
                       {'joined': [self.provenance, other.provenance], 'link_error': float(link_error)})


def from_stitched(st, labels=None, provenance=None):
    """A ``patching.Stitched`` (joint fit or any other) as ``CovData``; the
    error column is √ of the covariance diagonal."""
    k = np.asarray(st.Sigma).shape[0]
    labels = labels or ['S%d' % (m + 1) for m in range(k)]
    return CovData(st.q, st.y, st.sigma_meas, st.W, st.Sigma, labels, None, dict(provenance or {}))


def chain_prior(order, prior, absorbers):
    """``patching.chain``'s keywords (``prior=(δ_0, C_prior)``, ``monitor_ratios``) for the foil prior of a
    reduction (``reflectivity.patch(prior=)``'s {join: (foil step, relative error, Monc/Monp)}) and its
    ``absorbers`` (Foils, {scan: setting}): the steps' correlated prior (``patching.foil_step_covariance``),
    joins without a foil step given zero variance (unused). {} when there is no prior."""
    from . import patching
    if not prior or not absorbers:
        return {}
    foils, setting = absorbers
    K1 = len(order) - 1
    js = [j for j in range(K1) if j in prior]
    mean = np.zeros(K1)
    Cp = np.zeros((K1, K1))
    if js:
        mean[js] = [math.log(prior[j][0]) for j in js]
        pairs = [(int(setting[order[j]]), int(setting[order[j + 1]])) for j in js]
        rel = np.array([prior[j][1] for j in js])
        Ck = patching.foil_step_covariance(foils, pairs)
        d = np.sqrt(np.clip(np.diag(Ck), 0, None))
        corr = np.divide(Ck, np.outer(d, d), out=np.zeros_like(Ck), where=np.outer(d, d) > 0)
        Cp[np.ix_(js, js)] = corr * np.outer(rel, rel)     # each join's own error (its Q_z scaling), foils' correlation
    return dict(prior=(mean, Cp), monitor_ratios=[prior[j][2] if j in prior else None for j in range(K1)])


def joint_covdata(per_scan, order, drops=None, factors=None, qc=0.0217, qoff=0.0, merge='coincident', **kw):
    """The joint-fit patch (``patching.chain``, its defaults unless ``kw``)
    of the scans in ``order`` as ``CovData``: every point as measured,
    scaled by its scan's factor, averaged only where Q_z coincide
    (``merge``); error column √diag C. ``drops`` as for the legacy patch,
    where they name points of single scans: indices ≥ 0 at join j drop
    points of scan order[j+1], negative ones at join 0 points of scan
    order[0]; negative ones at later joins name points of the legacy
    merged curve and are refused. ``factors`` (known ratios) are refused:
    the joint fit takes the foils as a prior instead (``patching.chain
    (prior=...)``)."""
    from . import patching
    if factors:
        raise ValueError('known factors are a legacy-patch option; the joint fit takes the foils as a prior')
    data = {k: np.atleast_2d(np.array(per_scan[k], float)) for k in order}
    for j in sorted(drops or {}):
        for action in _actions(drops, j):
            for d in sorted(action, key=abs, reverse=True):
                if d >= 0:
                    data[order[j + 1]] = np.delete(data[order[j + 1]], d, axis=0)
                elif j == 0:
                    data[order[0]] = np.delete(data[order[0]], d, axis=0)
                else:
                    raise ValueError('drop %d at join %d names a point of the merged legacy curve; give the joint '
                                     'patch drops of single scans' % (d, j))
    dark = {}                        # #376: a dark point's σ 0 is one count's error, as in the replayed chains
    scans = [patching.Scan(data[k][:, 0], data[k][:, 1], _one_count_floor(data[k], 'S%s' % k, dark), label='S%s' % k)
             for k in order]
    kw.setdefault('qc', qc)
    kw.setdefault('qoff', qoff)
    res = patching.chain(scans, **kw)
    st = res.stitch(scans, merge=merge)
    prov = dict(method='joint (%s)' % res.method, scans=[int(k) if isinstance(k, (int, np.integer)) else str(k)
                                                         for k in order],
                fac=[float(v) for v in res.factors], phi=[float(v) for v in res.phi],
                joins=[dict(delta=j.delta, err=j.err, err_counting=j.err_counting, chi2_dof=j.chi2 / max(j.dof, 1),
                            dof=j.dof, order=j.order, n_ext=j.n_ext, space=j.space, likelihood=j.likelihood,
                            prior=j.prior, prior_used=j.prior_used, z=j.z, why=j.why, flags=list(j.flags),
                            **({} if j.bootstrap is None else dict(err_sandwich=j.err_sandwich,
                                                                   bootstrap=dict(j.bootstrap))))
                       for j in res.joins], merge=merge,
                step_error='bootstrap' if any(j.bootstrap is not None for j in res.joins) else 'sandwich')
    if dark:
        prov['dark_points_one_count'] = dark
    return from_stitched(st, ['S%s' % k for k in order], prov)


# ---- the chains: legacy (replayed, tracked) and corrected (hand-off §3.2) --------------------

@dataclass
class JoinRecord:
    """One join of a tracked chain (the sidecar's provenance, hand-off §2.2):
    the scan joined, the factor used and its error δ (absolute; δ/fac is the
    log error that enters Σ), the counting error and χ²_red of the ratio fit,
    a_m (the mean W row of the existing points in the overlap), the legacy
    fit's own factor and error, where the factor came from ('fit' or
    'known'), and the overlap points where the error interpolation fell
    back to linear (§3.1)."""
    scan: object
    fac: float
    facerr: float
    facerr_counting: float
    chi2_red: float
    a: np.ndarray
    fac_legacy: float
    facerr_legacy: float
    source: str = 'fit'
    n_overlap: int = 0
    linear_fallback: list = field(default_factory=list)
    model: dict = None              # the joint fit's model at this join (order, window, space, ...; #395)


@dataclass
class TrackedChain:
    """A patched reflectivity with what the covariance needs.

    ``data``: (N, 3) Qz, R, error, before normalisation: for the legacy
    chain exactly ``reflectivity.patch``'s first three columns (error: the
    legacy total), for the corrected chain the corrected values (error:
    σ_meas); ``sigma_meas``, ``W`` (N × K), ``Sigma`` (K × K), ``labels``,
    ``joins`` (``JoinRecord``), ``method`` ('legacy' or 'corrected'),
    ``order`` (scan numbers in patch order)."""
    data: np.ndarray
    sigma_meas: np.ndarray
    W: np.ndarray
    Sigma: np.ndarray
    labels: list
    joins: list
    method: str
    order: list
    step_covariance: np.ndarray = None    # C_steps (K−1 × K−1, log) where known foil steps are correlated (#373)
    foil_correlated: list = field(default_factory=list)        # labels of the joins on correlated foil steps
    known_independent: list = field(default_factory=list)      # labels of known factors taken as independent
    dark_points: dict = field(default_factory=dict)            # label: points whose σ_meas is one count's (#376)

    def covdata(self, error_column='legacy'):
        """As ``CovData``: ``error_column`` 'legacy' keeps data[:, 2] as the
        file's error column (the legacy files, byte-identical); 'total'
        writes √diag(C) (the hand-off's corrected column)."""
        ye = self.data[:, 2].copy() if error_column == 'legacy' else None
        if error_column not in ('legacy', 'total'):
            raise ValueError("error_column %r: 'legacy' or 'total'" % error_column)
        return CovData(self.data[:, 0], self.data[:, 1], self.sigma_meas, self.W, self.Sigma, self.labels, ye,
                       self.provenance())

    def provenance(self):
        K = len(self.labels)
        fac, ferr, fcnt, chi, fl, fel = [1.0], [0.0], [0.0], [None], [1.0], [0.0]
        a = [[0.0] * K]
        for j in self.joins:
            fac.append(j.fac)
            ferr.append(j.facerr)
            fcnt.append(j.facerr_counting)
            chi.append(j.chi2_red)
            a.append([float(v) for v in j.a])
            fl.append(j.fac_legacy)
            fel.append(j.facerr_legacy)
        p = dict(fac=fac, facerr=ferr, facerr_counting=fcnt, chi2_red=chi, a=a, fac_legacy=fl, facerr_legacy=fel,
                 method=self.method, scans=[int(s) if isinstance(s, (int, np.integer)) else str(s) for s in self.order],
                 factor_source=['anchor'] + [j.source for j in self.joins])
        fb = {self.labels[m + 1]: j.linear_fallback for m, j in enumerate(self.joins) if j.linear_fallback}
        if fb:
            p['linear_interpolation_fallback'] = fb
        if any(j.model for j in self.joins):
            p['join_models'] = [None] + [j.model for j in self.joins]      # the joint fit at each join (#395)
        if self.step_covariance is not None:
            p['step_covariance'] = [[float(v) for v in row] for row in self.step_covariance]
            p['foil_correlated_joins'] = list(self.foil_correlated)
        if self.known_independent:
            p['known_factors_independent'] = list(self.known_independent)
        if self.dark_points:
            p['dark_points_one_count'] = dict(self.dark_points)
        if self.method == 'legacy':
            p['sigma_from'] = ('legacy factors; their error recomputed from counting errors, inflate-only '
                               '(hand-off §3.2 rule applied to the legacy weighted mean)')
        elif self.method == 'joint':
            p['sigma_from'] = ('joint-fit factors (reflectivity.join_factor); their error the counting spread of that '
                               'fit (its sensitivity to each point, counting errors only), inflated by the overlap '
                               'chi2 against counting errors; a_m from the same sensitivity')
        return p


def _cubic(x, y):
    return stitching.spline(x, y)        # cubic as the legacy join; linear on a scan of 2 or 3 points (#461)


def _interp_error(x2, s2, x):
    """σ of the new scan at the existing points: cubic, as the legacy code
    interpolates its error, linear where the cubic gives ≤ 0 or not finite
    (hand-off §3.1). Returns (values, indices where linear was used)."""
    v = _cubic(x2, s2)(x)
    bad = ~np.isfinite(v) | (v <= 0)
    if bad.any():
        v = np.where(bad, np.interp(x, x2, s2), v)
    return v, [int(i) for i in np.flatnonzero(bad)]


def _overlaps(x1, x2):
    overlap1 = np.where(x1 >= x2[0])[0]
    overlap2 = np.where(x2 <= x1[-1])[0]
    if len(overlap1) == 0 or len(overlap2) == 0:
        raise ValueError('the scans do not overlap in Qz')
    return overlap1, overlap2


def _ratio_counting(x1, y1, s1, x2, y2, s2, overlap1, fac=None, weights=None):
    """The hand-off §3.2 ratio fit against counting errors. r_i = y1_i /
    spline2(x_i) at the existing overlap points, r_err from σ_meas of both
    sides. With ``fac`` None: the weighted mean (absolute σ) and its error
    (Σ w)^(-1/2); with ``fac`` and ``weights`` given (the legacy fit), the
    counting variance of that weighted mean, Σ w² r_err² / (Σ w)². Then
    χ²_red = Σ ((r − fac)/r_err)² / (n − 1) (1 if n = 1) and facerr = counting
    error × max(1, √χ²_red). Returns (fac, facerr, facerr_counting, χ²_red,
    linear-fallback indices)."""
    x = x1[overlap1]
    f = _cubic(x2, y2)(x)
    fe, fb = _interp_error(x2, s2, x)
    r = y1[overlap1] / f
    rerr = r * np.sqrt((s1[overlap1] / y1[overlap1]) ** 2 + (fe / f) ** 2)
    if fac is None:
        w = 1.0 / rerr ** 2
        fac = float(np.sum(w * r) / np.sum(w))
        e_c = float(np.sum(w) ** -0.5)
    else:
        w = np.asarray(weights, float)
        e_c = float(np.sqrt(np.sum(w ** 2 * rerr ** 2)) / np.sum(w))
    n = len(r)
    chi2_red = float(np.sum(((r - fac) / rerr) ** 2) / (n - 1)) if n >= 2 else 1.0
    return fac, e_c * max(1.0, math.sqrt(chi2_red)), e_c, chi2_red, fb


def _legacy_weights(d1, d2, overlap1):
    """The weights 1/r_err² the legacy curve_fit uses (total errors, cubic)."""
    x = d1[overlap1, 0]
    f = _cubic(d2[:, 0], d2[:, 1])(x)
    fe = _cubic(d2[:, 0], d2[:, 2])(x)
    r = d1[overlap1, 1] / f
    rerr = r * np.sqrt((d1[overlap1, 2] / d1[overlap1, 1]) ** 2 + (fe / f) ** 2)
    return 1.0 / rerr ** 2


def _merge_rows(x1, s1, W1, x2, s2, m, overlap1, overlap2):
    """σ_meas and W of the merged points, row for row as stitching.join
    builds the data (hand-off §3.1, §3.3): the existing points below the
    overlap; the averaged overlap points (√(σ₁² + σ₂(x)²)/2, ½W₁ + ½e_m); the
    rest of whichever reaches further. ``s2`` is already scaled by fac."""
    K = W1.shape[1]
    e = np.zeros(K)
    e[m] = 1.0
    o0, o1 = overlap1[0], overlap1[-1]
    s3, fb = _interp_error(x2, s2, x1[overlap1])
    rng = np.arange(o0, o1 + 1)
    s_avg = np.sqrt(s1[rng] ** 2 + s3[rng - o0] ** 2) / 2.0
    W_avg = 0.5 * W1[rng] + 0.5 * e
    if x1[-1] >= x2[-1]:
        s_last, W_last = s1[o1 + 1:], W1[o1 + 1:]
    else:
        s_last = s2[overlap2[-1] + 1:]
        W_last = np.tile(e, (len(s_last), 1))
    return (np.concatenate([s1[:o0], s_avg, s_last]), np.vstack([W1[:o0], W_avg, W_last]), fb)


def _drop_rows(arrs, drops):
    """Apply one Drop action (reflectivity.apply_drops) to parallel arrays:
    ``arrs`` = (existing list, new list), each a list of arrays row-aligned."""
    old, new = list(arrs[0]), list(arrs[1])
    for d in sorted(drops, key=abs, reverse=True):
        if d >= 0:
            new = [np.delete(a, d, axis=0) for a in new]
        else:
            old = [np.delete(a, d, axis=0) for a in old]
    return old, new


def _actions(drops, j):
    acts = (drops or {}).get(j)
    if not acts:
        return []
    if not isinstance(acts[0], (list, tuple)):
        acts = [acts]
    return acts


def _chain(per_scan, order, drops, factors, method, step_terms=None, absorbers=None, prior=None):
    if method not in ('legacy', 'corrected', 'joint'):
        raise ValueError("method %r: 'legacy', 'joint' or 'corrected'" % method)
    drops, factors, step_terms, prior = drops or {}, factors or {}, step_terms or {}, prior or {}
    if step_terms and method != 'joint':
        raise ValueError('a between-scan step error needs the joint patch')
    if prior and method != 'joint':
        raise ValueError('the foil prior needs the joint patch')
    from . import reflectivity as refl
    K = len(order)
    labels = ['S%s' % k for k in order]
    first = np.atleast_2d(np.array(per_scan[order[0]], dtype=float))
    data = first.copy()                                  # legacy: as reflectivity.patch (all columns)
    dark = {}
    sm = _one_count_floor(first, labels[0], dark)        # counting-only error of the merged data
    W = np.zeros((len(first), K))
    W[:, 0] = 1.0
    joins, a_rows, deltas, known, priors = [], [], [], {}, {}
    level = 1.0                                          # the earlier scan's level (reflectivity.patch's)
    for j, key in enumerate(order[1:]):
        m = j + 1
        new = np.atleast_2d(np.array(per_scan[key], dtype=float))
        sm2 = _one_count_floor(new, labels[m], dark)
        for action in _actions(drops, j):
            (data, sm, W), (new, sm2) = _drop_rows(((data, sm, W), (new, sm2)), action)
        d1, d2 = stitching._three_columns(data.copy()), stitching._three_columns(new.copy())
        x1, x2 = d1[:, 0], d2[:, 0]
        overlap1, overlap2 = _overlaps(x1, x2)
        a = W[overlap1].mean(axis=0)
        given = factors.get(j)
        source = 'fit'
        model = None
        if method == 'legacy':
            fac_l, ferr_l = stitching._fit_factor(x1, d1[:, 1], d1[:, 2], x2, d2[:, 1], d2[:, 2], overlap1)
            if given is None:
                fac, ferr, fcnt, chi, fb = _ratio_counting(x1, d1[:, 1], sm, x2, d2[:, 1], sm2, overlap1, fac=fac_l,
                                                           weights=_legacy_weights(d1, d2, overlap1))
            merged = stitching.join(d1.copy(), d2.copy(), mtype='merge', factor=given)
        elif method == 'joint':
            fac_l, ferr_l = stitching._fit_factor(x1, d1[:, 1], d1[:, 2], x2, d2[:, 1], d2[:, 2], overlap1)
            used = given
            if given is None:
                f_j, e_j, note = refl_join_factor(d1, d2)
                impossible = note.startswith('joint fit impossible')     # reflectivity.join_factor fell back to legacy
                pr = None
                if j in prior and not impossible:
                    r_k, rel_k, mon_k = prior[j]
                    pr = refl.foil_prior((f_j, e_j), (level * r_k, rel_k), mon_k)
                    pr = pr if pr['use'] else None
                used = refl.with_step_term(pr['factor'] if pr else (f_j, e_j), step_terms.get(j))
                if impossible:
                    fac, ferr, fcnt, chi, fb = _ratio_counting(x1, d1[:, 1], sm, x2, d2[:, 1], sm2, overlap1, fac=f_j,
                                                               weights=_legacy_weights(d1, d2, overlap1))
                    source = 'legacy fit (joint impossible)'
                else:
                    fac, ferr, fcnt, chi, a, fb, model = _joint_counting(d1, d2, sm, sm2, W, f_j)
                if pr:
                    # the step w (fitted step) + (1 - w) (foil step): the fit's a-row and counting spread weighted
                    # by w, the foil step's error by 1 - w (its correlation with other joins' foil steps: _step_covariance)
                    w = pr['w']
                    e_prev = np.zeros(K)
                    e_prev[m - 1] = 1.0
                    a = w * a + (1 - w) * e_prev
                    rel_post = math.hypot(w * ferr / fac, (1 - w) * rel_k)
                    rel_cnt = w * fcnt / fac
                    fac = pr['factor'][0]
                    ferr, fcnt = fac * rel_post, fac * rel_cnt
                    priors[j] = (1 - w, float(np.min(np.atleast_2d(np.array(per_scan[key], dtype=float))[:, 0])))
                    source = 'joint + foil prior (fit weight %.2f)' % w
            elif step_terms.get(j):
                used = refl.with_step_term(given, step_terms[j])
            merged = stitching.join(d1.copy(), d2.copy(), mtype='merge', factor=used)
        else:
            fac_l, ferr_l = math.nan, math.nan                # filled from the legacy chain (corrected_chain)
            if given is None:
                fac, ferr, fcnt, chi, fb = _ratio_counting(x1, d1[:, 1], sm, x2, d2[:, 1], sm2, overlap1)
        if given is not None:
            # a known ratio (the window's "Known ratio"): k = (level of the previous scan) × foil step,
            # so the step is taken from the previous scan in order, its log error err/k
            fac, ferr, fcnt, chi, fb, source = float(given[0]), float(given[1]), math.nan, None, [], 'known'
            known[j] = (ferr / fac, float(np.min(np.atleast_2d(np.array(per_scan[key], dtype=float))[:, 0])))
            a = np.zeros(K)
            a[m - 1] = 1.0
        if method == 'corrected':
            y2 = d2[:, 1] * fac
            s2s = sm2 * fac
            # the merge of stitching.join, on the corrected values (the counting error is carried)
            o0, o1 = overlap1[0], overlap1[-1]
            f2 = _cubic(x2, y2)
            y3 = f2(x1[overlap1])
            rng = np.arange(o0, o1 + 1)
            y_avg = (d1[rng, 1] + y3[rng - o0]) / 2.0
            if x1[-1] >= x2[-1]:
                x_last, y_last = x1[o1 + 1:], d1[o1 + 1:, 1]
            else:
                x_last, y_last = x2[overlap2[-1] + 1:], y2[overlap2[-1] + 1:]
            xm = np.concatenate([x1[:o0], x1[rng], x_last])
            ym = np.concatenate([d1[:o0, 1], y_avg, y_last])
        level = fac
        sm, W, fb2 = _merge_rows(x1, sm, W, x2, sm2 * fac, m, overlap1, overlap2)
        if method == 'corrected':
            data = np.column_stack([xm, ym, sm])
        else:
            data = merged
        if step_terms.get(j):                 # the step error between the scans (DATA_NEEDS 17c), after the fit
            ferr = refl.with_step_term((fac, ferr), step_terms[j])[1]
            source += ' + between-scan %.3g' % step_terms[j]
        if given is not None:
            model = None                      # a known factor: no fit was used
        joins.append(JoinRecord(key, fac, ferr, fcnt, chi, a, float(fac_l), float(ferr_l), source,
                                int(len(overlap1)), sorted(set(fb) | set(fb2)), model))
        a_rows.append(a)
        deltas.append(ferr / fac)
    C, foil_joins, independent = _step_covariance(order, deltas, known, absorbers, priors)
    if foil_joins:
        Sigma = unc.chain_covariance_full(a_rows, C)
    else:
        Sigma = unc.chain_covariance(a_rows, deltas) if K > 1 else np.zeros((1, 1))
    out = np.array(data[:, :3], dtype=float)
    if method == 'corrected':
        out[:, 2] = sm
    return TrackedChain(out, sm, W, Sigma, labels, joins, method, list(order),
                        C if foil_joins else None, [labels[j + 1] for j in foil_joins],
                        [labels[j + 1] for j in independent], dark)


def _one_count_floor(rows, label, dark):
    """σ_meas of a scan's rows, a dark point's 0 (every box empty, so no counting error) replaced by one count's
    error (#376: σ_meas 0 makes XModFit refuse the whole sidecar). One count's error is σ_S²/(S/M) of the scan's
    points with counts in the signal box (columns 3 and 4: 1/M for Poisson counts, the error model's scale
    included), their median. Only σ_meas: the patch and its error column are unchanged. ``dark`` collects
    {label: points floored}."""
    s = rows[:, 2].copy()
    bad = ~(s > 0)
    if not bad.any() or rows.shape[1] < 5:
        return s
    lit = (rows[:, 3] > 0) & (rows[:, 4] > 0)
    if not lit.any():
        return s
    s[bad] = float(np.median(rows[lit, 4] ** 2 / rows[lit, 3]))
    dark[label] = int(bad.sum())
    return s


def _step_covariance(order, deltas, known, absorbers, priors=None):
    """(C_steps, joins on correlated foil steps, known joins taken as independent) (#373). The steps' log errors on
    the diagonal, as before. A known factor whose relative error is the calibrated foils' step error at that join
    (``Foils.step`` of the two scans' settings, at the later scan's first Q_z: what the window's "Known ratio" and
    a recipe written from it give) is that foil step, and the steps of two such joins that change the same foil
    are correlated: their covariance from ``patching.foil_step_covariance``. ``absorbers``: (Foils, {scan:
    setting}), None when not known (every known factor independent, as before). ``priors``: {join: (1 − w, Q_z)},
    the joins where the foil prior was combined with the fit (#395): their step holds (1 − w) of the foil step,
    so their covariance with another foil step is (1 − w) times it."""
    from . import patching
    C = np.diag(np.square(np.asarray(deltas, float)))
    priors = priors or {}
    if not known and not priors:
        return C, [], []
    foils, setting = absorbers if absorbers else (None, {})
    found = []
    for j, (coef, qz) in sorted(priors.items()):
        na, nb = setting.get(order[j]), setting.get(order[j + 1])
        if foils is not None and isinstance(na, (int, np.integer)) and isinstance(nb, (int, np.integer)) and na != nb:
            found.append((j, int(na), int(nb), qz, coef))
    for j, (rel, qz) in sorted(known.items()):
        na, nb = setting.get(order[j]), setting.get(order[j + 1])
        if foils is None or not isinstance(na, (int, np.integer)) or not isinstance(nb, (int, np.integer)) or na == nb:
            continue
        try:
            step_rel = foils.step(int(na), int(nb), qz=qz)[1]
        except (ValueError, IndexError):
            continue
        if step_rel > 0 and math.isclose(rel, step_rel, rel_tol=1e-9):
            found.append((j, int(na), int(nb), qz, 1.0))
    found.sort()
    independent = sorted(set(known) - {f[0] for f in found})
    if len(found) < 2:                 # a single foil step has no other to be correlated with
        return C, [], independent
    Ck = patching.foil_step_covariance(foils, [(f[1], f[2]) for f in found], [f[3] for f in found])
    for p, (jp, *_, cp) in enumerate(found):
        for q, (jq, *_, cq) in enumerate(found):
            if p != q:
                C[jp, jq] = cp * cq * Ck[p, q]
    return C, [f[0] for f in found], independent


def refl_join_factor(d1, d2):
    """``reflectivity.join_factor(..., 'joint')``: the factor the default
    patch uses at a join (the same call, so the replay is bit for bit)."""
    from . import reflectivity as refl
    return refl.join_factor(d1, d2, 'joint')


def _joint_counting(d1, d2, sm1, sm2, W1, fac):
    """Σ's ingredients for a join made by the joint fit (``reflectivity.
    join_factor``), which fits the new scan against the stitched curve so
    far *with the error that curve carries* (earlier factors' errors folded
    in, P4). The factor used is kept; what enters Σ is the spread of that
    estimator under counting noise alone, so earlier factors' errors are
    not counted twice (they reach Σ through a_m, hand-off §3.2):

    * the fit's sensitivity h_i = dδ/d ln y_i at its own window and order
      (``JoinFit.sensitivity``) gives the counting error
      √(Σ h_i² (σ_meas,i/y_i)²) and the exact a_m = Σ_(i in a) h_i W_i
      (Σ h over the existing points is 1: a common shift moves δ by it);
    * the inflation max(1, √(χ²/dof)) is from the same model refitted with
      counting errors on both sides (the overlap's scatter against counting
      noise, as §3.2).

    Returns (fac, facerr, facerr_counting, χ²_red, a_m, [], the fit's model: order, window, space, likelihood,
    δ and its errors, χ², dof, the points used and the flags)."""
    from . import patching
    oa, ob = np.argsort(d1[:, 0], kind='stable'), np.argsort(d2[:, 0], kind='stable')
    a_used = patching.Scan(d1[:, 0], d1[:, 1], d1[:, 2])
    b = patching.Scan(d2[:, 0], d2[:, 1], d2[:, 2])
    jf = patching.joint_factor(a_used, b)
    if not math.isclose(jf.factor, fac, rel_tol=1e-12):
        raise ValueError('the joint fit did not reproduce the factor used (%r vs %r)' % (jf.factor, fac))
    ia, ib = oa[jf.ia], ob[jf.ib]
    na = len(jf.ia)
    h_a, h_b = jf.sensitivity[:na], jf.sensitivity[na:]
    def rel(s_, y_):                       # σ/y, 0 where y is 0 (a dark point: the fit does not use it, h = 0)
        return np.divide(s_, y_, out=np.zeros_like(s_), where=y_ != 0)
    e_c = float(np.sqrt(np.sum(h_a ** 2 * rel(sm1[ia], d1[ia, 1]) ** 2) + np.sum(h_b ** 2 * rel(sm2[ib], d2[ib, 1]) ** 2)))
    a = h_a @ W1[ia]
    a = a / a.sum()
    chi = jf.chi2 / jf.dof if jf.dof > 0 else 1.0
    try:
        r = patching._fit_once(patching.Scan(d1[:, 0], d1[:, 1], sm1), b, jf.order, jf.n_ext, jf.space, patching.QC,
                               0.0, jf.likelihood, None, 0.0)
        if r['dof'] > 0:
            chi = r['chi2'] / r['dof']
    except (ValueError, np.linalg.LinAlgError):
        pass
    model = dict(order=int(jf.order), n_ext=int(jf.n_ext), space=jf.space, likelihood=jf.likelihood,
                 delta=float(jf.delta), err=float(jf.err), err_counting=float(jf.err_counting), chi2=float(jf.chi2),
                 dof=int(jf.dof), points_a=int(na), points_b=int(len(jf.ib)), flags=list(jf.flags))
    return fac, fac * e_c * max(1.0, math.sqrt(chi)), fac * e_c, float(chi), a, [], model


def joint_chain(per_scan, order, drops=None, factors=None, step_terms=None, absorbers=None, prior=None):
    """The default patch since 2026-11-22 (``reflectivity.patch(method=
    'joint')``: each scan against everything joined so far, the factor from
    the joint fit, the overlap averaged, the factor's error folded into the
    points) with W, σ_meas and Σ carried beside it; ``data`` equals that
    patch bit for bit. Σ from the joint factors' counting spread
    (``_joint_counting``). ``prior``: as ``reflectivity.patch(prior=)`` (the foil prior, #395)."""
    return _chain(per_scan, order, drops, factors, 'joint', step_terms, absorbers, prior)


def tracked_chain(per_scan, order, drops=None, factors=None, method='joint', step_terms=None, absorbers=None,
                  prior=None):
    """``joint_chain`` or ``legacy_chain`` by the patch ``method`` used. ``absorbers``: (Foils, {scan: absorber
    setting}), so that known foil ratios that change the same foil are correlated in Σ (#373; ``_step_covariance``),
    and so are the joins where the foil ``prior`` was combined with the fit (#395)."""
    if method == 'legacy':
        if step_terms or prior:
            raise ValueError('a between-scan step error or the foil prior needs the joint patch')
        return legacy_chain(per_scan, order, drops, factors, absorbers)
    if method == 'joint':
        return joint_chain(per_scan, order, drops, factors, step_terms, absorbers, prior)
    raise ValueError("patch method %r: 'joint' or 'legacy'" % method)


def legacy_chain(per_scan, order, drops=None, factors=None, absorbers=None):
    """The legacy patch (``reflectivity.patch``: same inputs, same drops and
    known factors) with W, σ_meas and Σ carried beside it. ``data`` equals
    ``reflectivity.patch(...)[:, :3]`` bit for bit (tests). Σ uses the
    legacy factors with their error recomputed from counting errors and
    inflated when the overlap scatters (χ²_red > 1): the legacy estimator's
    own spread, not its ``absolute_sigma=False`` error, which can fall below
    counting noise (hand-off §3.2; ``docs/OUTPUT_DECISIONS.md``). The legacy
    error is in the provenance (``facerr_legacy``)."""
    return _chain(per_scan, order, drops, factors, 'legacy', absorbers=absorbers)


def corrected_chain(per_scan, order, drops=None, factors=None, absorbers=None):
    """The hand-off's corrected chain (§3.1–3.4): the same merge, each
    factor the weighted mean of the overlap ratios against counting errors
    with absolute σ, error inflated by max(1, √χ²_red); only σ_meas is
    carried; the error column is built from the covariance at the end."""
    out = _chain(per_scan, order, drops, factors, 'corrected', absorbers=absorbers)
    try:
        leg = legacy_chain(per_scan, order, drops, factors)
        for j, jl in zip(out.joins, leg.joins):
            j.fac_legacy, j.facerr_legacy = jl.fac_legacy, jl.facerr_legacy
    except Exception:          # the legacy fit failed where this one did not: provenance only
        pass
    return out


# ---- the window's finishing steps ------------------------------------------------------------

def finish(cd, qc, qoff=0.0, norm_factor=None, rrf=True, rf_smear=None):
    """``reflectivity.finish`` (the window's ``updateRefPlotData``) on a
    ``CovData``: normalised to the highest point below Qc and by
    ``norm_factor``, then sorted by Qz (``ref``); and the same, in patch
    order, at Qz + ``qoff`` divided by R_F (``rrf``, None unless ``rrf``).
    x, y and the error column are ``reflectivity.finish``'s own arrays (so
    a legacy file written from them is byte-identical); σ_meas and W get
    the same normalisation, permutation and Fresnel division. ``rf_smear``:
    None (the sharp R_F) or {sigma_q, beta, energy_kev}, R_F smeared by the
    fitted Qz resolution (#864, ``reflectivity.finish``), said in the rrf's
    provenance. Returns (ref, rrf)."""
    from . import reflectivity as refl
    arr = cd.array()
    ref_arr, rrf_arr = refl.finish(arr, qc, qoff, norm_factor, rrf, rf_smear=rf_smear)
    sm = cd.sigma_meas.copy()
    prov = dict(cd.provenance, qc=float(qc), qoff=float(qoff),
                norm_factor=None if norm_factor is None else float(norm_factor))
    if arr[0, 0] < qc:
        norm = np.max(arr[np.where(arr[:, 0] < qc)][:, 1])
        sm = sm / norm
        prov['norm'] = float(norm)
        at = np.flatnonzero((arr[:, 0] < qc) & (arr[:, 1] == norm))
        if not len(at):     # a NaN among the points below Qc: np.max gives NaN, which equals no point (#453)
            raise ValueError('the points below Qc hold no finite reflectivity to normalise to (a NaN point: an '
                             'empty frame or a zero monitor?)')
        i = int(at[0])
        prov['norm_rel_err'] = float(cd.sigma_meas[i] / norm)     # its counting error: a free overall scale
    if norm_factor is not None:
        sm = sm / norm_factor
    keep = cd.yerr is not None
    perm = np.argsort(arr[:, 0])
    ref = CovData(ref_arr[:, 0], ref_arr[:, 1], sm[perm], cd.W[perm], cd.Sigma, cd.labels,
                  ref_arr[:, 2] if keep else None, dict(prov, kind='ref'))
    out = None
    if rrf:
        if rf_smear:
            from . import fresnel as _fresnel
            f = _fresnel.rf_of(rrf_arr[:, 0], qc, rf_smear)
            rprov = dict(prov, kind='rrf', rf_smear={k: float(v) for k, v in dict(rf_smear).items()})
        else:
            f = stitching.fresnel(rrf_arr[:, 0], qc)
            rprov = dict(prov, kind='rrf')
        out = CovData(rrf_arr[:, 0], rrf_arr[:, 1], sm / f, cd.W.copy(), cd.Sigma, cd.labels,
                      rrf_arr[:, 2] if keep else None, rprov)
    return with_parameters(ref, out, fit_parameters(ref, sqz=False))


# ---- the fitter's priors: optional top-level keys (#378, hand-off §2.6) ----------------------

QOFF_SPREAD_BETWEEN_SERIES = 7.8e-5   # Å⁻¹: the edge fit's Qoff moves this much between series of a run, 6 × its
#                                       own ± (docs/studies/qoff_resolution_real/summary.md): the honest error


def fit_parameters(ref, qoff=None, qoff_err=None, qoff_method=None, energy_kev=None, qc=None, beta=None, sqz=True,
                   seed=0, edge=None):
    """The optional top-level keys of a sidecar for a fitter's priors (#378; hand-off §2.6: no version bump,
    XModFit ignores keys it does not know), from ``ref`` (the finished R, ``finish``):

    * ``normalisation``: {norm (the highest point below Qc the curve was divided by), norm_rel_err (its counting
      error), norm_factor (the user's, or None)}: a free overall scale, not a term (§2.6), for a fitter that fixes
      the scale;
    * ``qoff``: {value (Å⁻¹, applied to _rrf), error (None when not known), method}: ``qoff`` (default: the
      provenance's), its ``qoff_err`` and ``qoff_method`` ('user', 'none' for 0 with no method given, 'edge fit
      with resolution', 'edge fit' or 'roughness' for a value the window set by itself, #864);
    * ``sqz`` (with ``sqz`` and ``energy_kev``): {value, error (Å⁻¹), method 'edge', chi2_dof, flag, usable}: the Qz
      resolution σ_Q fitted at the curve's critical edge (``fresnel.fit_edge_resolution`` at ``qc`` and ``beta``,
      None: water's), as the .ort's sQz (``orso.edge_sqz``: the same replicates and seed). ``usable`` is False
      where the .ort writes no sQz (``orso.SQZ_REFUSED_BY``); real edges miss the model (median χ²/dof 40,
      docs/studies/qoff_resolution_real), so the flags and χ²/dof are passed through. ``edge``: an ``EdgeFit``
      already made of this curve with the same settings (the window's, #864), used instead of fitting again."""
    prov = ref.provenance or {}
    norm = dict(norm=prov.get('norm'), norm_rel_err=prov.get('norm_rel_err'), norm_factor=prov.get('norm_factor'))
    q = float(prov.get('qoff', 0.0) if qoff is None else qoff)
    out = dict(normalisation=norm,
               qoff=dict(value=q, error=None if qoff_err is None else float(qoff_err),
                         method=qoff_method or ('user' if q else 'none')))
    if sqz and energy_kev:
        from . import fresnel, orso
        qc = fresnel.QC_WATER if qc is None else float(qc)
        if beta is None:          # the subphase whose Qc that is, else water (as the window's .ort header)
            sub = next((s_ for s_ in fresnel.SUBPHASES if abs(s_.qc - qc) < 5e-6), fresnel.subphase('water'))
            try:
                beta = fresnel.subphase_beta(sub, float(energy_kev))
            except (ValueError, KeyError):
                beta = None
        try:
            f = edge if edge is not None else fresnel.fit_edge_resolution(
                ref.x, ref.y, ref.error_column(), qc=qc, beta=beta, energy_kev=float(energy_kev),
                bootstrap=orso.SQZ_BOOTSTRAP, seed=seed)
            bad = [x for x in f.flags if x in orso.SQZ_REFUSED_BY]
            usable = bool(f.ok and not bad and np.isfinite(f.sigma_q) and f.sigma_q > 0)
            out['sqz'] = dict(value=float(f.sigma_q), error=float(f.sigma_q_err), method='edge',
                              chi2_dof=float(f.chi2_dof), flag=list(f.flags) + ([] if f.ok else [f.note]),
                              usable=usable)
        except (ValueError, np.linalg.LinAlgError) as err:
            out['sqz'] = dict(value=None, error=None, method='edge', chi2_dof=None, flag=['the edge fit failed: %s' % err],
                              usable=False)
    return out


# ---- the between-scan step error as an optional term (#375, DATA_NEEDS 17c) -------------------

BETWEEN_SCAN = 'between_scan'


def between_scan_steps(per_scan, order, minutes=None, table=None, moved=None, slope=None):
    """{join: X} of every join of ``order`` from ``patching.between_scan_term`` (the later scan's first Q_z,
    ``minutes`` {join: minutes or None}, ``moved`` {join: the sample moved, None not known} and ``slope`` {join:
    the slope changed, None not judged}; None: ``joinchecks.join_slopes`` of ``per_scan``; ``table`` None:
    ``patching.BETWEEN_SCANS_SPLIT``); 0 where none applies."""
    from . import joinchecks, patching
    table = patching.between_scan_table(table)
    minutes = {int(k): v for k, v in (minutes or {}).items()}
    moved = {int(k): v for k, v in (moved or {}).items()}
    slope = joinchecks.join_slopes(per_scan, order) if slope is None else {int(k): v for k, v in slope.items()}
    return {j: patching.between_scan_term(float(np.min(np.atleast_2d(per_scan[order[j + 1]])[:, 0])), minutes.get(j),
                                          table, moved.get(j), slope.get(j))
            for j in range(len(order) - 1)}


def between_scan_cov(a_rows, steps):
    """Σ (K × K, log) that the step errors ``steps`` (one relative X per join) add to the scales of a chain whose
    join m has sensitivity row ``a_rows[m-1]`` (None: one-hot, each scan on the one before it, as
    ``patching.chain``): the §3.4 recursion with C = diag(X²). Σ is linear in C, and the step error only adds X² to
    each join's own variance (``reflectivity.with_step_term``), so a chain made with the terms has Σ = (Σ without
    them) + this, exactly."""
    x = np.asarray(steps, float)
    K = x.size + 1
    if a_rows is None:
        a_rows = [np.eye(K)[m - 1] for m in range(1, K)]
    return unc.chain_covariance_full(a_rows, np.diag(x ** 2)) if K > 1 else np.zeros((1, 1))


def with_between_scans(ref, rrf, steps, applied, minutes=None, q_los=None, table=None, moved=None, slope=None):
    """``ref`` and ``rrf`` (None passes through) with the between-scan step error as an optional term (#375):
    {join: X} ``steps``. ``applied``: True when the reduction used them (``reflectivity(between_scans=...)``):
    their part is then in ``Sigma`` and the error column, and the sidecar takes it out of 'stitch' and gives it as
    the optional term; False: the reduction did not, and the term is only offered (a fitter may switch it on).
    The term's sensitivity rows are the chain's (provenance 'a'), else one-hot (``patching.chain``). ``slope``
    {join: the slope changed across it, None not judged}: provenance, and the 95 % level of a moved one."""
    from . import patching
    if ref.k <= 1:
        return ref, rrf
    K = ref.k
    x = [float(steps.get(j, steps.get(str(j), 0.0)) or 0.0) for j in range(K - 1)]   # str keys: from JSON
    if not any(x):
        return ref, rrf                        # no join where a step error applies (all below Qz 0.05)
    a = (ref.provenance or {}).get('a')
    a_rows = [np.asarray(r, float) for r in a[1:]] if a and len(a) == K else None
    cov = between_scan_cov(a_rows, x)
    table = patching.between_scan_table(table)
    minutes = {int(k): v for k, v in (minutes or {}).items()}
    moved = {int(k): v for k, v in (moved or {}).items()}
    slope = {int(k): v for k, v in (slope or {}).items()}
    q_los = q_los or {}
    t95 = (patching.BETWEEN_SCANS_SPLIT_95 if table == patching.BETWEEN_SCANS_SPLIT else
           patching.BETWEEN_SCANS_17C_95 if table == patching.BETWEEN_SCANS_17C else None)
    x95 = [patching.between_scan_term(q_los[j], minutes.get(j), t95, moved.get(j), slope.get(j))
           if t95 is not None and j in q_los and x[j] else None for j in range(K - 1)]

    def rows(t):
        return [[lo, None if hi == math.inf else hi, v, after] for lo, hi, v, after in t]
    prov = dict(source='DATA_NEEDS 17c: docs/studies/excess_remedy_real/joins/summary.md (#375)',
                applied=bool(applied), steps=x, steps_95=x95,
                joins=[ref.labels[j + 1] for j in range(K - 1)],
                minutes=[minutes.get(j) for j in range(K - 1)],
                sample_moved=[moved.get(j) for j in range(K - 1)],
                slope_changed=[slope.get(j) for j in range(K - 1)],
                table=({k: rows(v) for k, v in table.items()} if isinstance(table, dict) else rows(table)),
                tails='heavier than a Gaussian: the 95 % level (steps_95) is 2-10 x the 68 % value (steps)',
                note=('in the reduction (between_scans on): taken out of stitch, which is the patch without it'
                      if applied else 'not in the reduction (between_scans off): offered for a fitter to switch on'))
    term = dict(name=BETWEEN_SCAN, cov=cov, applied=bool(applied), provenance=prov)
    ref = replace(ref, optional_terms=_with_term(ref.optional_terms, term))
    return ref, (None if rrf is None else replace(rrf, optional_terms=_with_term(rrf.optional_terms, dict(term))))


def _with_term(terms, term):
    """``terms`` (None: none) with ``term`` added, in place of one of the same name (#388: the between-scan and
    rate-correction terms are made apart and must not wipe each other out)."""
    return [t for t in (terms or []) if t.get('name') != term['name']] + [term]


RATE_CORRECTION = 'rate_correction'


def rate_weights(cd, per_scan, rate_rel, rtol=1e-9):
    """The relative rate-correction error (#388) of each point of ``cd``, the patch's own points before
    ``finish`` (its order, unnormalised), from the frame each came from: ``rate_rel`` {scan: one value per row of
    ``per_scan[scan]``} (``ReflectivityResult.rate_rel``; NaN, no camserver errors, counts as 0). A point is
    matched to the rows at its Qz; where scans overlap at one Qz, to the row whose y / R is nearest its scan's own
    (the patch scales each scan by one factor; merged points take the nearer of the two). A point no row
    matches gets 0."""
    keys, q, R, rel = [], [], [], []
    for k, r in (rate_rel or {}).items():
        if k not in per_scan:
            continue
        a = np.atleast_2d(np.asarray(per_scan[k], float))
        r = np.asarray(r, float)
        for i in range(min(len(a), len(r))):
            keys.append(k)
            q.append(a[i, 0])
            R.append(a[i, 1])
            rel.append(r[i])
    x, y = np.asarray(cd.x, float), np.asarray(cd.y, float)
    out = np.zeros(len(x))
    if not keys:
        return out
    q, R, rel = np.array(q), np.array(R), np.nan_to_num(np.array(rel), nan=0.0)
    cands = [np.flatnonzero(np.abs(q - xi) <= rtol * max(1.0, abs(xi))) for xi in x]
    ratios = {}
    for i, c in enumerate(cands):
        if len(c) == 1 and R[c[0]] > 0 and y[i] > 0:
            ratios.setdefault(keys[c[0]], []).append(y[i] / R[c[0]])
    fac = {k: float(np.median(v)) for k, v in ratios.items()}
    for i, c in enumerate(cands):
        if len(c) == 1:
            out[i] = rel[c[0]]
        elif len(c) > 1:
            score = [abs(np.log(y[i] / R[j] / fac[keys[j]])) if keys[j] in fac and R[j] > 0 and y[i] > 0 else np.inf
                     for j in c]
            out[i] = rel[c[int(np.argmin(score))]] if np.isfinite(min(score)) else float(np.max(rel[c]))
    return out


def with_rate_correction(ref, rrf, pre, rel):
    """``ref`` and ``rrf`` (``finish(pre, ...)``; None passes through) with the PILATUS3 rate correction's own
    error as the optional term 'rate_correction' (#388): ``rel`` the relative error of each point of ``pre`` (in
    its order, ``rate_weights``). One multiplicative label, weights ``rel`` (N × 1), cov [[1]]: fully correlated
    over the dataset, the conservative reading of a systematic that is the same sign at every rate. Never in the
    reduction, so never taken out of 'stitch': only offered, for a fitter to switch on. Unchanged when every
    weight is 0 (no frame with camserver's errors)."""
    from . import pilatus3
    rel = np.nan_to_num(np.asarray(rel, float), nan=0.0)
    if len(rel) != len(pre.x) or not np.any(rel > 0):
        return ref, rrf
    prov = dict(source='docs/studies/pilatus3_detector/summary.md section 4 (#388)',
                model='per pixel: k L value, L the fraction camserver\'s rate correction added, k = %g (an '
                      'assumption: 5-15 %%; DATA_NEEDS 28); per point: the sum over the signal box over the net '
                      '(the background boxes left out)' % pilatus3.K_RATE,
                k=pilatus3.K_RATE, max=float(np.max(rel)), median=float(np.median(rel[rel > 0])),
                applied=False, correlation='fully correlated over the dataset (conservative)',
                note='not in the reduction nor in the error column: offered for a fitter to switch on')

    def term(w):
        return dict(name=RATE_CORRECTION, cov=np.ones((1, 1)), applied=False, labels=[RATE_CORRECTION],
                    weights=np.asarray(w, float).reshape(-1, 1), provenance=dict(prov))
    perm = np.argsort(np.asarray(pre.x, float))          # finish's order for ref
    ref = replace(ref, optional_terms=_with_term(ref.optional_terms, term(rel[perm])))
    if rrf is not None:
        rrf = replace(rrf, optional_terms=_with_term(rrf.optional_terms, term(rel)))
    return ref, rrf


def with_parameters(ref, rrf, parameters):
    """``ref`` and ``rrf`` (None passes through) with ``parameters`` (``fit_parameters``) as their top-level keys."""
    ref = replace(ref, parameters=dict(parameters))
    return ref, (None if rrf is None else replace(rrf, parameters=dict(parameters)))


# ---- writing ----------------------------------------------------------------------------------

def _floats(a):
    return [float(v) for v in np.asarray(a, float).ravel()]


def _jsonable(v):
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, np.ndarray):
        return _jsonable(v.tolist())
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        v = float(v)
        return v if math.isfinite(v) else None
    return v


def sidecar_dict(cd, data_file=None, combined=False, meta=None):
    """The schema-v1 dictionary of ``cd`` (hand-off §2.2). One term, 'stitch',
    unless K = 1 (single scan: ``terms: []``, §3.5). ``combined``: add the
    §2.6 ``data`` block (the combined ``<name>_ref.json`` file). Arrays are
    written as full-precision floats; ``x`` and ``y`` must be the arrays of
    the data file (``finish`` gives them)."""
    problems = check(cd)
    if problems:
        raise ValueError('not writing a covariance that XModFit would refuse: ' + '; '.join(problems))
    out = {'format': FORMAT, 'version': VERSION,
           'producer': {'name': 'LSS_Reader', 'version': producer_version()}}
    if data_file:
        out['data_file'] = os.path.basename(data_file)
    out['x'] = _floats(cd.x)
    out['y'] = _floats(cd.y)
    out['sigma_meas'] = _floats(cd.sigma_meas)
    terms, optional = [], []
    S = 0.5 * (cd.Sigma + cd.Sigma.T)
    weights = [_floats(r) for r in cd.W]
    for t in cd.optional_terms or []:            # #375: never folded into stitch; a fitter switches it on
        own = t.get('labels') is not None        # #388: a term with its own labels and weights (rate_correction)
        if not own and cd.k <= 1:
            continue
        C = 0.5 * (np.asarray(t['cov'], float) + np.asarray(t['cov'], float).T)
        if t.get('applied'):
            if own:
                raise ValueError('optional term %r: only a term on the scans\' labels can be in stitch' % t['name'])
            S = S - C
        optional.append({'name': t['name'], 'scope': 'dataset', 'kind': 'multiplicative',
                         'applied': bool(t.get('applied')), 'labels': list(t['labels']) if own else list(cd.labels),
                         'weights': ([_floats(r) for r in np.asarray(t['weights'], float).reshape(len(cd.x), -1)]
                                     if own else weights),
                         'cov': [_floats(r) for r in C],
                         'provenance': _jsonable(t.get('provenance') or {})})
    if cd.k > 1:
        terms.append({'name': 'stitch', 'scope': 'dataset', 'kind': 'multiplicative', 'labels': list(cd.labels),
                      'weights': weights, 'cov': [_floats(r) for r in S],
                      'provenance': _jsonable(cd.provenance)})
    out['terms'] = terms
    if optional:
        out['optional_terms'] = optional
    out['error_column'] = ('legacy total error (factor errors folded per point; use sigma_meas with the covariance)'
                           if cd.yerr is not None else 'sqrt of the covariance diagonal (hand-off §3.4)')
    if cd.k <= 1:
        out['provenance'] = _jsonable(cd.provenance)
    for key, value in (cd.parameters or {}).items():      # #378: optional top-level keys (hand-off §2.6)
        if key not in out:
            out[key] = _jsonable(value)
    if combined:
        m = {'kind': cd.provenance.get('kind')}
        m.update(meta or {})
        out['data'] = {'yerr': _floats(cd.error_column()),
                       'columns': {'Qz': 'x', 'R/RF' if cd.provenance.get('kind') == 'rrf' else 'R': 'y',
                                   'R_err': 'yerr'},
                       'meta': _jsonable(m)}
    return out


def write_sidecar(path, cd, data_file=None, combined=False, meta=None):
    d = sidecar_dict(cd, data_file, combined, meta)
    with open(path, 'w') as f:
        json.dump(d, f)
    return path


def check(cd):
    """What XModFit's loader would refuse (hand-off §2.3), as messages
    (empty: fine). ``lss_core.gls.problems`` checks a written file."""
    p = []
    if not np.all(np.isfinite(cd.x)):
        p.append('x not finite')
    if not np.all(np.isfinite(cd.y)):
        p.append('y not finite')
    if not (np.all(np.isfinite(cd.sigma_meas)) and np.all(cd.sigma_meas > 0)):
        p.append('sigma_meas not finite and > 0 everywhere')
    if not np.all(np.isfinite(cd.W)):
        p.append('weights not finite')
    if cd.k > 1:
        S = cd.Sigma
        if not np.all(np.isfinite(S)):
            p.append('cov not finite')
        else:
            mx = np.max(np.abs(S)) if S.size else 0.0
            if np.max(np.abs(S - S.T)) > 1e-12 * mx:
                p.append('cov not symmetric')
            ev = np.linalg.eigvalsh(0.5 * (S + S.T))
            if ev.size and ev.min() < -1e-10 * max(ev.max(), 0.0):
                p.append('cov not positive semi-definite (smallest eigenvalue %.3g)' % ev.min())
    return p


def write_text(path, cd):
    """The 3-column data file, as the window writes it (%.4e, tabs)."""
    np.savetxt(path, cd.array(), fmt=TEXT_FMT)
    return path


def save(name, ref, rrf=None, legacy=None, combined=False, meta=None):
    """Write ``<name>_ref.txt`` (+ ``_rrf.txt``) from ``ref``/``rrf``
    (``CovData`` as ``finish`` gives them), their sidecars
    ``<name>_ref.cov.json`` / ``_rrf.cov.json``, and with ``legacy`` =
    (ref array, rrf array or None) the legacy files ``<name>_ref_legacy.txt``
    / ``_rrf_legacy.txt`` (the hand-off's two outputs, §2.5; no sidecar).
    ``combined``: also ``<name>_ref.json`` / ``_rrf.json`` (§2.6). The
    sidecars are built from the same arrays as the text files, and a sidecar
    that would not match its file (§2.3: x and y within 1e-4) is not
    written. Returns the paths written."""
    paths = []
    for tag, cd in (('ref', ref), ('rrf', rrf)):
        if cd is None:
            continue
        txt = '%s_%s.txt' % (name, tag)
        write_text(txt, cd)
        back = np.atleast_2d(np.loadtxt(txt))
        ok = (back.shape[0] == cd.n and np.allclose(back[:, 0], cd.x, rtol=1e-4, atol=0)
              and np.allclose(back[:, 1], cd.y, rtol=1e-4, atol=0))
        paths.append(txt)
        if not ok:
            raise ValueError('%s does not match its covariance point for point; no sidecar written' % txt)
        paths.append(write_sidecar('%s_%s.cov.json' % (name, tag), cd, txt, meta=meta))
        if combined:
            paths.append(write_sidecar('%s_%s.json' % (name, tag), cd, txt, combined=True, meta=meta))
    if legacy is not None:
        lref, lrrf = legacy
        np.savetxt(name + '_ref_legacy.txt', lref, fmt=TEXT_FMT)
        paths.append(name + '_ref_legacy.txt')
        if lrrf is not None:
            np.savetxt(name + '_rrf_legacy.txt', lrrf, fmt=TEXT_FMT)
            paths.append(name + '_rrf_legacy.txt')
    return paths
