"""The reflectivity atlas's data (#449; the owner, 2026-12-03: a plot that "illustrates everything that goes into the
reflectivity curve"; design: docs/superpowers/specs/2026-12-04-reflectivity-atlas-design.md).

``atlas(exp, result)`` gathers, from a ``ReflectivityResult`` made by ``Experiment.reflectivity`` and the
experiment it came from, what the atlas draws, without Qt or matplotlib and without reducing anything again:

- **per output point** (the curve as exported, ``result.ref``): Qz, R, R/R_F, the total and measurement errors and
  their parts (``error_budget.reflectivity``: the error budget's parts and colours), the scan(s) and frame(s)
  behind it (a point where two scans share a Qz has both), the monitor, the background's share of the signal box
  and the spot's distance from the box centre;
- **per scan**: its Qz range, absorber, slits, sample position (``#P``), and dose;
- **per join**: the overlap, the two curves as the patch saw them (after its drops), the factor used and the one
  fitted with their errors and source, the joint fit's window (points either side), order and χ², the join check's
  flags (``Experiment.join_checks``), and a **damage suspicion** (owner, 2026-12-04: "a suspicion from bad joint
  fit and slope differences is enough to flag for user inspection"): a poor joint fit (the guard had to shrink its
  window, or the χ² p below ``patching.ADEQUATE_P``) or a slope change across the join (``joinchecks``);
- **the edge**: the Qoff proposals (edge model with its curve, smooth with its objective) and σ_Q fitted with Qoff
  (``fresnel.fit_edge_resolution``).

Anything that cannot be gathered is left None and said in ``notes``: the atlas draws what it has.
"""
import math
from dataclasses import dataclass, field

import numpy as np

QZ_TOL = 1e-9                 # output points and frames share Qz exactly (error_budget.QZ_TOL)
SLIT_KEYS = ('S1T', 'S1B', 'S1L', 'S1R', 'S2T', 'S2B', 'S2L', 'S2R')
SPOT_KEYS = ('Sample_X', 'Tilt')
EDGE_BOOTSTRAP = 50           # the replicates of the edge fits (the window's Propose uses 50)


@dataclass
class ScanInfo:
    """One scan of the series: ``qz`` (min, max), ``absorber`` (the setting n), ``slits`` {blade: mm} and ``spot``
    {motor: value} from the ``#P`` header (only those it gives), ``dose`` (photons on the sample, or None)."""
    scan: int
    qz: tuple
    absorber: object = None
    slits: dict = field(default_factory=dict)
    spot: dict = field(default_factory=dict)
    dose: float = None


@dataclass
class AtlasJoin:
    """One join (0-based ``join``, as ``ReflectivityResult.joins``): the scans, the overlap's Qz range, the curves
    ``a`` (joined so far) and ``b`` (the new scan) as (N, 3) Qz, R, σ after the drops, the factor used and its error
    (``factor``), the fitted one (``fitted``, None when known or legacy), ``source``, the joint fit's ``order``,
    ``n_ext`` (points either side), ``chi2``, ``dof``, ``p``, the points it used (``ia`` in ``a``, ``ib`` in ``b``)
    and its curve (``fit_q``, ``fit_r``: on scan a's scale), the join check's ``flags``, ``check`` (the JoinCheck or
    None), and ``damage`` (bool) with ``damage_why`` (the tests that fired)."""
    join: int
    scan_a: int
    scan_b: int
    q_lo: float
    q_hi: float
    a: np.ndarray
    b: np.ndarray
    factor: tuple = None
    fitted: tuple = None
    source: str = ''
    note: str = ''
    order: int = None
    n_ext: int = None
    chi2: float = None
    dof: int = None
    p: float = None
    ia: np.ndarray = None
    ib: np.ndarray = None
    fit_q: np.ndarray = None
    fit_r: np.ndarray = None
    flags: list = field(default_factory=list)
    check: object = None
    damage: bool = False
    damage_why: list = field(default_factory=list)
    scale: float = None             # the output's R over curve a's (the chain's scale; the normalisation)

    def summary(self):
        """One line for a tooltip."""
        f = self.factor or self.fitted
        bits = ['join %d (S# %s → %s, Qz %.4f–%.4f)' % (self.join + 1, self.scan_a, self.scan_b, self.q_lo, self.q_hi)]
        if f is not None:
            bits.append('factor %.5g ± %.2f %% (%s)' % (f[0], 100 * f[1] / f[0] if f[0] else float('nan'),
                                                       self.source))
        if self.order is not None:
            bits.append('order %d, %d either side, χ² p %.2f' % (self.order, self.n_ext, self.p))
        if self.damage:
            bits.append('inspect: possible damage (%s)' % '; '.join(self.damage_why))
        bits += self.flags
        return ': '.join(bits[:2]) + ('; ' + '; '.join(bits[2:]) if len(bits) > 2 else '')


@dataclass
class Edge:
    """The edge: ``qoff`` in use, the 'edge' and 'smooth' ``Proposal``s (or None), the ``EdgeFit`` of Qoff and σ_Q
    (or None), on raw Qz (before the Qoff in use)."""
    qc: float
    qoff: float
    edge: object = None
    smooth: object = None
    resolution: object = None


@dataclass
class Atlas:
    """Everything the atlas draws (module docstring). Per output point arrays, in ``ref``'s order: ``qz`` (with the
    Qoff in use), ``r``, ``rrf`` (None without R/R_F), ``sigma`` (the total; the file's column when the parts are
    not known), ``sigma_meas``, ``parts`` {name: σ in units of R} or None, ``scans`` (a tuple per point, () when no
    frame matched), ``frames`` (a tuple of (scan, point) per point), ``scan`` (the first scan per point, −1 when
    none), ``monitor``, ``bg_share`` (B̄/S), ``roi_offset`` (px, or NaN). Then ``scan_info`` {scan: ScanInfo},
    ``order``, ``joins`` [AtlasJoin], ``edge`` (Edge or None), ``label``, ``notes``."""
    qz: np.ndarray
    r: np.ndarray
    rrf: np.ndarray
    sigma: np.ndarray
    sigma_meas: np.ndarray
    parts: dict
    scans: list
    frames: list
    scan: np.ndarray
    monitor: np.ndarray
    bg_share: np.ndarray
    roi_offset: np.ndarray
    scan_info: dict
    order: list
    joins: list
    edge: Edge = None
    label: str = ''
    notes: list = field(default_factory=list)
    qoff: float = 0.0             # the Qoff in use (in ``qz``)

    def scaled(self, rrf=False):
        """(y, σ, parts) on the R or the R/R_F scale (the parts and σ scaled with the point)."""
        if not rrf or self.rrf is None:
            return self.r, self.sigma, self.parts
        with np.errstate(invalid='ignore', divide='ignore'):
            k = np.where(self.r != 0, self.rrf / self.r, np.nan)
        parts = None if self.parts is None else {n: v * k for n, v in self.parts.items()}
        return self.rrf, self.sigma * k, parts

    def points_of(self, scan):
        """The indices of the output points that came (at least partly) from ``scan``."""
        return np.array([i for i, s in enumerate(self.scans) if scan in s], int)


def atlas(exp, result, checks=None, edge=True, label=''):
    """The ``Atlas`` of ``result`` (a ReflectivityResult of ``exp.reflectivity``). ``checks``: the join checks
    already made (``exp.join_checks(order, result=result)``), else made here; ``edge``: fit the edge too (about a
    second; False for a quick atlas)."""
    notes = []
    st = result.settings or {}
    qoff = float(st.get('qoff') or 0.0)
    ref = np.asarray(result.ref, float)
    # ``ref`` keeps the raw Qz (Qoff enters R/R_F only: reflectivity.finish); the atlas's Qz is with the Qoff in use,
    # as R/R_F's, so that ``qz - qoff`` below is the raw Qz the frames and the joins are matched at (until #864's
    # carryover found it, a Qoff other than 0 matched no point to its frame)
    raw_ref = ref[:, 0]
    qz, r = raw_ref + qoff, ref[:, 1]
    sigma = ref[:, 2].copy()
    rrf = None
    if result.rrf is not None and len(result.rrf) == len(ref):
        rrf = np.asarray(result.rrf, float)[:, 1]
    sigma_meas, parts = np.full(len(qz), np.nan), None
    try:
        from . import error_budget
        b = error_budget.reflectivity(result)
        if len(b.qz) == len(qz) and np.allclose(b.qz, raw_ref, rtol=0, atol=1e-9):
            sigma, sigma_meas, parts = np.asarray(b.sigma_total, float), np.asarray(b.sigma_meas, float), b.parts
            notes += b.notes
        else:
            notes.append('the error budget is on other points than the curve: its parts are not shown')
    except Exception as e:                                         # noqa: BLE001 (said; the atlas draws the rest)
        notes.append('error parts not known: %s' % e)
    order = [int(n) for n in result.order]
    dropped = _dropped(result, order)
    frames = _point_frames(result, qz - qoff, dropped, order)
    scans = [tuple(dict.fromkeys(s for s, _ in fr)) for fr in frames]
    first = np.array([s[0] if s else -1 for s in scans], int)
    if any(not s for s in scans):
        notes.append('%d point(s) matched no frame by Qz: drawn without a scan' % sum(1 for s in scans if not s))
    monitor, bg_share, offset = _point_tracks(exp, result, frames)
    info = {n: _scan_info(exp, result, n) for n in order}
    if checks is None:
        try:
            checks = exp.join_checks(order, result=result)
        except Exception as e:                                     # noqa: BLE001
            checks = []
            notes.append('join checks not made: %s' % e)
    joins = _joins(result, order, checks, notes)
    for j in joins:                       # the join's curve a (the chain's scale) onto the output's (normalised)
        raw = qz - qoff
        ks = [r[i] / j.a[k, 1] for k in range(len(j.a)) for i in np.nonzero(np.abs(raw - j.a[k, 0]) <= 1e-9)[0]
              if j.a[k, 1] > 0 and np.isfinite(r[i])]
        j.scale = float(np.median(ks)) if ks else None
    ed = None
    if edge:
        ed = _edge(exp, result, qz - qoff, r, sigma, qoff, notes)
    return Atlas(qz, r, rrf, sigma, sigma_meas, parts, scans, frames, first, monitor, bg_share, offset, info, order,
                 joins, ed, label, notes, qoff)


def from_curve(qz, r, sigma, label='', rrf=None):
    """A light ``Atlas`` of a curve alone (a reflectivity saved in the workbook, an exported file): no scans, frames,
    joins or parts; for the comparison view (#449)."""
    qz, r, sigma = (np.asarray(v, float) for v in (qz, r, sigma))
    n = len(qz)
    nan = np.full(n, np.nan)
    return Atlas(qz, r, None if rrf is None else np.asarray(rrf, float), sigma, nan.copy(), None, [()] * n,
                 [()] * n, np.full(n, -1, int), nan.copy(), nan.copy(), nan.copy(), {}, [], [], None, label, [])


def _dropped(result, order):
    """{(scan, point)} the patch's drops removed, with the masked and saturated points left out before it."""
    from . import reflectivity as refl
    gone = set((int(s), int(p)) for s, p in (result.masked or []))
    drops = (result.settings or {}).get('drops') or {}
    if drops and result.points:
        try:
            gone |= set(refl.drop_points(result.per_scan, order, result.points, drops)[0])
        except Exception:                                          # noqa: BLE001 (then only the masked)
            pass
    return gone


def _point_frames(result, raw_qz, dropped, order):
    """Per output point, the (scan, point) frames at its Qz (raw: before the Qoff in use), in the series' order."""
    rows = []
    for n in order:
        d = np.atleast_2d(np.asarray(result.per_scan[n], float))
        pts = list(result.points.get(n, range(len(d)))) if result.points else list(range(len(d)))
        for k in range(len(d)):
            key = (n, int(pts[k]) if k < len(pts) else k)
            if key not in dropped:
                rows.append((float(d[k, 0]), key))
    fq = np.array([q for q, _ in rows]) if rows else np.zeros(0)
    out = []
    for q in raw_qz:
        hit = np.nonzero(np.abs(fq - q) <= max(QZ_TOL, 1e-9 * abs(q)))[0] if len(fq) else []
        out.append(tuple(rows[k][1] for k in hit))
    return out


def _point_tracks(exp, result, frames):
    """(monitor, B̄/S, ROI offset in px) per output point, the mean over its frames (NaN where not known)."""
    n = len(frames)
    mon, share, off = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    rows = {}
    for s in result.order:
        d = np.atleast_2d(np.asarray(result.per_scan[s], float))
        pts = list(result.points.get(s, range(len(d)))) if result.points else list(range(len(d)))
        for k in range(len(d)):
            rows[(int(s), int(pts[k]) if k < len(pts) else k)] = d[k]
    offsets = getattr(result, 'roi_offsets', None) or {}
    for i, fr in enumerate(frames):
        m, b, o = [], [], []
        for key in fr:
            row = rows.get(key)
            if row is not None and row.shape[0] >= 7 and row[3] > 0:
                b.append(0.5 * (row[5] + row[6]) / row[3])
            try:
                col = exp.scans[key[0]].columns
                monc = col.get('Monc', col.get('monc'))
                if monc is not None:
                    m.append(float(monc[key[1]]))
            except (KeyError, IndexError, TypeError, AttributeError):
                pass
            if key in offsets:
                dx, dy = offsets[key]
                o.append(math.hypot(dx, dy))
        mon[i] = np.mean(m) if m else np.nan
        share[i] = np.mean(b) if b else np.nan
        off[i] = np.mean(o) if o else np.nan
    return mon, share, off


def _scan_info(exp, result, n):
    d = np.atleast_2d(np.asarray(result.per_scan[n], float))
    info = ScanInfo(int(n), (float(np.min(d[:, 0])), float(np.max(d[:, 0]))))
    try:
        p = exp.scans[n].parameters
    except (KeyError, AttributeError):
        return info
    from .experiment import absorber_setting
    try:
        info.absorber = absorber_setting(p)
    except Exception:                                              # noqa: BLE001
        info.absorber = None
    for keys, out in ((SLIT_KEYS, info.slits), (SPOT_KEYS, info.spot)):
        for k in keys:
            try:
                out[k] = float(p[k])
            except (KeyError, TypeError, ValueError):
                pass
    try:
        info.dose = float(np.nansum(exp.dose(n).per_point))
    except Exception:                                              # noqa: BLE001 (no dose model: not drawn)
        info.dose = None
    return info


def _joins(result, order, checks, notes):
    from . import patching
    out = []
    by_join = {c.join - 1: c for c in checks or []}               # JoinCheck counts joins from 1
    for rec in result.joins or []:
        j = int(rec['join'])
        a, b = np.asarray(rec['a'], float), np.asarray(rec['b'], float)
        sa, sb = order[j], int(rec['scan'])
        q_lo, q_hi = float(np.min(b[:, 0])), float(np.max(a[:, 0]))
        aj = AtlasJoin(j, sa, sb, q_lo, q_hi, a, b, rec.get('factor'), rec.get('fitted'), rec.get('source', ''),
                       rec.get('note') or '')
        try:
            sca, scb = patching.Scan(a[:, 0], a[:, 1], a[:, 2]), patching.Scan(b[:, 0], b[:, 1], b[:, 2])
            f = patching.joint_factor(sca, scb)
            aj.order, aj.n_ext, aj.chi2, aj.dof = int(f.order), int(f.n_ext), float(f.chi2), int(f.dof)
            aj.p = _p(f.chi2, f.dof)
            aj.ia, aj.ib = np.asarray(f.ia, int), np.asarray(f.ib, int)
            rung = patching.rung_fit(sca, scb, f.order, f.n_ext)
            lo, hi = min(a[aj.ia, 0].min(), b[aj.ib, 0].min()), max(a[aj.ia, 0].max(), b[aj.ib, 0].max())
            aj.fit_q = np.linspace(lo, hi, 80)
            aj.fit_r = _rung_r(rung, aj.fit_q)
        except Exception as e:                                     # noqa: BLE001 (a legacy-only join: no window)
            notes.append('join %d: the joint fit not redrawn (%s)' % (j + 1, e))
        c = by_join.get(j)
        if c is not None:
            aj.check, aj.flags = c, list(c.flags)
        why = []
        if aj.n_ext is not None and aj.n_ext < patching.N_EXT:
            why.append('the joint fit needed a smaller window (%d either side)' % aj.n_ext)
        if aj.p is not None and aj.p < patching.ADEQUATE_P:
            why.append('the joint fit is poor (χ² p %.3f)' % aj.p)
        if c is not None and c.slope is not None and c.slope.flagged:
            why.append('the slope changes across the join (z %+.1f)' % c.slope.z)
        aj.damage, aj.damage_why = bool(why), why
        out.append(aj)
    return out


def _p(chi2, dof):
    from scipy.stats import chi2 as C2
    return float(C2.sf(chi2, dof)) if dof > 0 else 1.0


def _rung_r(rung, q):
    """The rung's curve as R on scan a's scale (``RungFit.curve`` is ln R/R_F or ln R, by its ``space``)."""
    from . import patching
    y = rung.curve(q)
    if rung.space == 'rrf':
        return np.exp(y) * patching.fresnel(q, patching.QC)
    return np.exp(y)


def _edge(exp, result, raw_qz, r, sigma, qoff, notes):
    from . import fresnel
    st = result.settings or {}
    qc = float(st.get('qc') or fresnel.QC_WATER)
    ed = Edge(qc, qoff)
    ok = np.isfinite(r) & np.isfinite(sigma) & (sigma > 0) & (r > 0)
    q, y, s = raw_qz[ok], r[ok], sigma[ok]
    for method, boot in (('edge', EDGE_BOOTSTRAP), ('smooth', 0)):
        try:
            setattr(ed, method, fresnel.propose_qoff(q, y, s, qc=qc, method=method, bootstrap=boot))
        except Exception as e:                                     # noqa: BLE001
            notes.append('Qoff (%s) not proposed: %s' % (method, e))
    try:
        energy = float(result.energy_kev) if result.energy_kev else 10.0
        ed.resolution = fresnel.fit_edge_resolution(q, y, s, qc=qc, energy_kev=energy, bootstrap=EDGE_BOOTSTRAP)
    except Exception as e:                                         # noqa: BLE001
        notes.append('σ_Q not fitted: %s' % e)
    return ed
