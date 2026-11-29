"""A reflectivity point's error, split into its contributions (#213; the
owner, 2026-11-28: a window that "illustrates all the error contributions").

Per output point of a ``ReflectivityResult`` (the curve as exported,
``result.ref``):

- **counting, signal box**: Poisson on the counts in the specular box;
- **counting, background boxes**: Poisson on the two background boxes,
  (σ_L² + σ_R²)/4 since the background is their mean;
- **excess**: what the counting scale adds, √(s² − 1) × the counting part
  (s = 1.12 by default since 2026-11-28: the within-scan scatter of real
  data, C63; DATA_NEEDS 17a); zero under legacy errors or s = 1;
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

What a point's error bar does not hold, and the window must say so: the
misses between scans (DATA_NEEDS 17b/17c) unless ``between_scans`` is on,
the Qz offset and the Qz resolution (shifts and blurs of Qz, not errors of
R).
"""
from dataclasses import dataclass, field

import numpy as np

PARTS = ('counting_signal', 'counting_background', 'excess', 'monitor', 'patch', 'between_scans')
LABELS = {'counting_signal': 'counting, signal box', 'counting_background': 'counting, background boxes',
          'excess': 'within-scan excess (counting scale)', 'monitor': 'monitor', 'patch': 'patch scale factors',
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
    step errors alone (zeros when ``between_scans`` was off), on the joins'
    own sensitivities a_m from the replayed chain."""
    steps = (result.settings or {}).get('step_terms') or {}
    if not steps:
        return np.zeros_like(sigma)
    from . import covariance_export as ce, uncertainty as unc
    st = result.settings
    chain = ce.tracked_chain(result.per_scan, result.order, st.get('drops'), st.get('factors'), 'joint', steps)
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
