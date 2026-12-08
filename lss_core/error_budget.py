"""A reflectivity point's error, split into its contributions (#213; the
owner, 2026-11-28: a window that "illustrates all the error contributions").

Per output point of a ``ReflectivityResult`` (the curve as exported,
``result.ref``):

- **counting, signal box**: Poisson on the counts in the specular box;
- **counting, background boxes**: Poisson on the two background boxes,
  (σ_L² + σ_R²)/4 since the background is their mean;
- **excess**: the within-scan excess of real data (C112): what the counting
  scale adds, √(s² − 1) × the counting part, and the excess fraction X of
  the net, in quadrature (s = 1.08 and X = 0.135 % by default since
  2026-12-08, #457; s = 1.12 alone before); zero under legacy errors or
  s = 1, X = 0;
- **monitor**: the monitor's uncertainty (budget: 0.04 % on each frame's
  whole net signal; legacy: each pixel's I²/M³, as the legacy files);
- **patch**: the scale factors that join the scans, from their covariance
  (``ReflectivityResult.covariance``: y · √(W Σ Wᵀ)ᵢᵢ). Correlated from
  point to point; the first scan, the reference, carries none;
- **between scans**: with ``reflectivity(between_scans=...)`` (#218,
  DATA_NEEDS 17c), each join's step error X, which is folded into its
  factor's error and so into Σ. Σ is linear in the joins' variances
  (``uncertainty.chain_covariance``), so Σ = Σ_fit + Σ_step exactly, with
  Σ_step the chain of the X alone: this part is y · √(W Σ_step Wᵀ)ᵢᵢ and
  **patch** keeps the rest. Zero when the option is off (the default).

The first four make the point's **measurement** error (``sigma_meas``, the
covariance's counting-and-monitor error). Each is that error times the
part's share at the frame(s) behind the point (frames at the same Qz,
merged, are combined by inverse variance), so they add in quadrature to it
exactly. With the patch and between-scan parts they add to ``sigma_total`` = √(diag C), the
covariance's total. ``sigma_file`` is the error column written to the
``_ref.txt`` file (the patch's folded column), shown beside them.

**GID** (``gid``, #245; Reflection guy's specification in
docs/notes/2026-11-29-error-contributions-gid-tab.md): a pinhole map's σ has
two parts, counting and the Qz-level join factors, which add in quadrature in
every bin; an integral adds the join part linearly over the cells of a level
(``lss_core.gid.summed_error``). ``GID_NOT_IN_SIGMA`` lists what it does not
hold.

What a point's error bar does not hold, and the window must say so: the
misses between scans (DATA_NEEDS 17b/17c) unless ``between_scans`` is on,
the Qz offset and the Qz resolution (shifts and blurs of Qz, not errors of
R).
"""
from dataclasses import dataclass, field

import numpy as np

PARTS = ('counting_signal', 'counting_background', 'excess', 'monitor', 'patch', 'between_scans')
LABELS = {'counting_signal': 'counting, signal box', 'counting_background': 'counting, background boxes',
          'excess': 'within-scan excess (counting scale, fraction)', 'monitor': 'monitor', 'patch': 'patch scale factors',
          'between_scans': 'between scans (step error, 17c)'}
MEASUREMENT = PARTS[:4]
QZ_TOL = 1e-9          # frames and output points share Qz exactly; this only absorbs float noise


@dataclass
class Breakdown:
    """Per output point: ``qz``, ``r``, the errors ``sigma_file`` (the file's
    column), ``sigma_meas`` and ``sigma_total``, and ``parts`` {name: array}
    in the units of R. ``shares(name)`` gives each part's share of the
    total variance."""
    qz: np.ndarray
    r: np.ndarray
    sigma_file: np.ndarray
    sigma_meas: np.ndarray
    sigma_total: np.ndarray
    parts: dict
    notes: list = field(default_factory=list)

    def shares(self, name):
        tot = np.square(self.sigma_total)
        with np.errstate(invalid='ignore', divide='ignore'):
            return np.where(tot > 0, np.square(self.parts[name]) / tot, np.nan)

    def relative(self, name):
        """The part as a fraction of R."""
        with np.errstate(invalid='ignore', divide='ignore'):
            return self.parts[name] / np.abs(self.r)

    def table(self):
        """Rows (qz, r, sigma_file, sigma_meas, sigma_total, then the parts in PARTS order)."""
        return np.column_stack([self.qz, self.r, self.sigma_file, self.sigma_meas, self.sigma_total]
                               + [self.parts[p] for p in PARTS])


def _frame_shares(result):
    """(qz, share of each measurement part, measurement variance) per frame."""
    rows = []
    for (scan, point), p in result.frame_parts.items():
        qz, parts = p[0], np.array(p[1:5], float)
        var = float(np.sum(parts ** 2))
        if var > 0:
            rows.append((float(qz), parts ** 2 / var, var))
    return rows


def _step_sigma(result, sigma):
    """Σ_step (K × K, log units): the chain covariance of the between-scan
    step errors alone (zeros when ``between_scans`` was off). The averaged
    chain: on the joins' own sensitivities a_m from the replayed chain. The
    stitched output (#379, #425): ``patching.chain`` adds X² to each step's
    variance after the fit and the prior, and Σ is linear in the steps'
    covariance, so Σ_step is the one-hot chain of the X alone
    (``covariance_export.between_scan_cov``, the sidecar's optional term);
    the output replayed without the terms must give Σ − Σ_step."""
    steps = (result.settings or {}).get('step_terms') or {}
    if not steps:
        return np.zeros_like(sigma)
    from . import covariance_export as ce, uncertainty as unc
    st = result.settings
    out = st.get('output')
    if out in ('stitched', 'points'):
        from .experiment import output_curve
        K = sigma.shape[0]
        sigma_step = ce.between_scan_cov(None, [float(steps.get(j, 0.0) or 0.0) for j in range(K - 1)])
        bare = output_curve(result.per_scan, result.order, st.get('drops'), out, None, st.get('foil_prior') or None,
                            result.absorbers, st.get('step_error', 'sandwich'))
        if not np.allclose(bare.Sigma + sigma_step, sigma, rtol=1e-9, atol=1e-15):
            raise ValueError('the stitched output replayed without the step terms does not give the covariance of '
                             'the result less theirs')
        return sigma_step
    chain = ce.tracked_chain(result.per_scan, result.order, st.get('drops'), st.get('factors'), 'joint', steps,
                             result.absorbers, st.get('foil_prior'))      # the foil prior as reduced (#395)
    if not np.allclose(chain.Sigma, sigma, rtol=1e-12, atol=0):
        raise ValueError('the replayed chain does not give the covariance of the result')
    return unc.chain_covariance([j.a for j in chain.joins], [steps.get(j, 0.0) for j in range(len(chain.joins))])


def reflectivity(result):
    """The Breakdown of ``result`` (a ReflectivityResult made by
    Experiment.reflectivity, which keeps each frame's parts)."""
    if not result.frame_parts:
        raise ValueError('the result keeps no frame parts (made before #213, or not by Experiment.reflectivity)')
    cd = result.covariance(error_column='total')[0]
    qz, y = cd.x, cd.y
    meas = np.asarray(cd.sigma_meas, float)
    sigma_step = _step_sigma(result, cd.Sigma)
    log_var = np.einsum('ik,kl,il->i', cd.W, cd.Sigma - sigma_step, cd.W)     # var of the point's log scale
    step_var = np.einsum('ik,kl,il->i', cd.W, sigma_step, cd.W)
    patch = np.abs(y) * np.sqrt(np.clip(log_var, 0.0, None))
    between = np.abs(y) * np.sqrt(np.clip(step_var, 0.0, None))
    total = np.sqrt(meas ** 2 + patch ** 2 + between ** 2)
    frames = _frame_shares(result)
    fq = np.array([f[0] for f in frames])
    shares = np.zeros((len(qz), 4))
    unmatched = 0
    for i, q in enumerate(qz):
        hit = [k for k in np.nonzero(np.abs(fq - q) <= QZ_TOL)[0]]
        if not hit:
            unmatched += 1
            shares[i] = np.nan
            continue
        w = np.array([1.0 / frames[k][2] for k in hit])          # inverse variance, as merged frames combine
        shares[i] = np.sum([w[j] ** 2 * frames[k][1] * frames[k][2] for j, k in enumerate(hit)], axis=0)
        shares[i] /= np.sum(shares[i])
    parts = {name: meas * np.sqrt(shares[:, j]) for j, name in enumerate(MEASUREMENT)}
    parts['patch'] = patch
    parts['between_scans'] = between
    notes = []
    if unmatched:
        notes.append('%d point(s) matched no frame by Qz (Qz²?); their measurement parts are not split' % unmatched)
    sigma_file = np.asarray(result.ref[:, 2], float) if len(result.ref) == len(qz) else np.full(len(qz), np.nan)
    return Breakdown(np.asarray(qz, float), np.asarray(y, float), sigma_file, meas, total, parts, notes)


# ---- GID (#245 item 4; Reflection guy's specification, docs/notes/2026-11-29-error-contributions-gid-tab.md) ----

GID_PARTS = ('counting', 'level_joins', 'scan_joins')
GID_LABELS = {'counting': 'counting', 'level_joins': 'Qz-level join factors', 'scan_joins': 'scan join factors (along 2θ)'}


@dataclass
class GIDBreakdown:
    """A pinhole GID map's error by contribution (``gid``). ``x``, ``y``: the grid (2θ and β in degrees, or Qxy
    and Qz); ``data``, ``err``: the map and its σ; ``parts`` {name: map}, which add in quadrature to ``err`` in
    every bin. ``h`` and ``v``: the integrals over the vertical (h, against x) and horizontal (v, against y) axis,
    each a dict of ``x``, ``sum``, ``counting`` (in quadrature over the cells), ``level_joins`` and ``scan_joins``
    (each added linearly over the cells: common to a level, a scan), ``joins`` (the factors' part of each bin,
    √(level² + scan²), added linearly: what the integral's σ holds), ``level_joins_quadrature`` (what the
    integral's σ held before 2026-11-29, #245) and ``total`` = √(counting² + joins²), the integral's σ.
    ``notes``: what σ does not hold."""
    axes: str
    x: np.ndarray
    y: np.ndarray
    data: np.ndarray
    err: np.ndarray
    parts: dict
    h: dict
    v: dict
    notes: list = field(default_factory=list)

    def shares(self, name):
        """The part's share of each bin's variance."""
        tot = np.square(self.err)
        with np.errstate(invalid='ignore', divide='ignore'):
            return np.where(tot > 0, np.square(self.parts[name]) / tot, np.nan)


GID_NOT_IN_SIGMA = ('the monitor (0.04 %, negligible against the counting)',
                    'the absorber factor (not applied per monitor; GIDParams.normalise)',
                    'the S4 distance (a shift and blur of 2θ; in a fitted in-plane centre\'s σ in the window and '
                    'GIDResult.distance_error, #498)',
                    'the move of each cell onto its bin\'s centre (#501): its neighbours\' counting noise, 0.2 % of a '
                    'cell\'s variance (median; 95 % within 1.7 %, at most 20 %) on NX 11 + 12', 'stray light (not subtracted)',
                    'the background (the error of subtracted frames is not propagated)',
                    'a within-scan excess (no counting scale for GID)', 'drift between repeated levels')


def _integral(xc, d, c, lv, sc, axis, u=None, fl=None):
    from . import gid as gidmod
    j = np.sqrt(np.square(lv) + np.square(sc))
    jl = np.sum(j, axis=axis)
    cq = np.sqrt(np.sum(np.square(c), axis=axis) + (0.0 if u is None else gidmod.block_floor(c, u, axis, fl) ** 2))
    return dict(x=xc, sum=np.sum(d, axis=axis), counting=cq, level_joins=np.sum(lv, axis=axis),
                scan_joins=np.sum(sc, axis=axis), joins=jl,
                level_joins_quadrature=np.sqrt(np.sum(np.square(lv), axis=axis)), total=np.sqrt(cq ** 2 + jl ** 2))


def _join_split(result, axes, j):
    """(level, scan): the factors' part ``j`` of each bin split as the join info's level and scan parts, which
    add in quadrature to it; on the Q grid regridded as ``products`` regrids σ. All level when the info holds no
    split (a map made before 2026-11-29)."""
    info = (result.info or {}).get('join') or {}
    if info.get('scan_join_err') is None or info.get('level_join_err') is None:
        return j, np.zeros_like(j)
    from . import gid as gidmod
    lv, sc = (np.asarray(info[k], float).T for k in ('level_join_err', 'scan_join_err'))
    if axes == 'Q':
        p = gidmod.products(result.x, result.y, result.data, result.err, 'Q', result.alpha, result.wavelength,
                            result.relax, parts=(lv, sc))['err_parts']
        lv, sc = np.asarray(p['counting'], float), np.asarray(p['join'], float)
    with np.errstate(invalid='ignore', divide='ignore'):
        tot = np.sqrt(np.square(lv) + np.square(sc))
        f = np.where(tot > 0, sc / np.where(tot > 0, tot, 1.0), 0.0)       # the scan part's share, rebuilt on j
    f = np.clip(np.nan_to_num(f), 0.0, 1.0)
    return j * np.sqrt(1 - f ** 2), j * f


def gid(result, axes='Angles'):
    """The GIDBreakdown of ``result`` (an ``Experiment.gid`` result of the pinhole patch, which keeps its error's
    parts) on its ``axes`` grid ('Angles' or 'Q', as ``result.products``). In every bin
    σ² = counting² + level_joins² + scan_joins² exactly (on Angles); the integrals add the factors' part
    linearly (``gid.summed_error``). The scan-join part is propagated since 2026-11-29 (#245 item 2); a map made
    before then has none (zero). ``counting`` holds the one count a faint cell adds (#448, ``gid.cell_floor``),
    and in the integrals the one count a faint block adds (``gid.block_floor``)."""
    from . import gid as gidmod
    p = result.products(axes)
    ep = p.get('err_parts')
    if ep is None:
        raise ValueError('the map keeps no error parts (the legacy patch, or made before #245)')
    x, y = np.asarray(p['x'], float), np.asarray(p['y'], float)
    d, e = np.asarray(p['data'], float), np.asarray(p['err'], float)
    c, j = np.asarray(ep['counting'], float), np.asarray(ep['join'], float)
    u = None if ep.get('one_count') is None else np.asarray(ep['one_count'], float)
    fl = None if u is None else np.asarray(ep['floor'] if ep.get('floor') is not None else gidmod.cell_floor(c, u),
                                           float)
    cell = c if u is None else np.sqrt(c ** 2 + fl ** 2)
    lv, sc = _join_split(result, axes, j)
    out = GIDBreakdown(axes, x, y, d, e, {'counting': cell, 'level_joins': lv, 'scan_joins': sc},
                       _integral(x[0, :], d, c, lv, sc, 0, u, fl), _integral(y[:, 0], d, c, lv, sc, 1, u, fl),
                       list(GID_NOT_IN_SIGMA))
    if axes == 'Q':
        out.notes.insert(0, 'on the Q grid the parts are regridded linearly like σ, so they rebuild it only '
                            'approximately; on Angles exactly')
    return out
