"""Comparing saved reduced curves (F80, F105): the reflectivities of one
SPEC file's workbook, ordered by series, time or sample position, and their
ratios to a reference curve. No Qt: the window's Compare tab draws them.

Owner, 2026-11-23:
- F80: "We continue to take reflect data and compare the processed/reduced
  data together in reader from different sample areas or just as time goes
  by, to check stability of sample". Overlay the saved reflectivities by
  series, time or sx in one action, with their ratios to the first.
- F105 (Q-REF-5): a tab only for comparing reduced data, fed by the
  workbook, "provided the new data auto-update".

The ratio of two curves is taken on the reference's Qz points inside the
range both cover. The other curve is interpolated linearly in log R
against log Qz: above the critical edge reflectivity falls about as Qz⁻⁴
(the Fresnel law, R ≈ (Qc/2Qz)⁴), which that interpolation follows
exactly (measured: a power law on a coarse grid, 4 % off with log R
against Qz, 1e-12 against log Qz). The ratio's error adds the two relative
errors in quadrature: σ_r = r √((σ₁/R₁)² + (σ₂/R₂)²), the standard
propagation for a quotient of independent values (e.g. Bevington and
Robinson, *Data Reduction and Error Analysis*, 3rd ed., ch. 3; from
memory). It ignores the correlation the interpolation brings between
neighbouring points, so the errors of adjacent ratio points are not
independent.
"""
from dataclasses import dataclass, field

import numpy as np

ORDERS = ('series', 'time', 'sx')


@dataclass
class Entry:
    """One saved reduced curve: its workbook row and its data (columns Qz,
    R, dR, ...)."""
    rid: str
    version: int
    scans: list
    label: str
    saved: str
    note: str = ''
    series: str = ''
    stale: bool = False
    origin: str = ''
    sx: float = None
    data: np.ndarray = field(default=None, repr=False)

    def title(self):
        s = _scans_text(self.scans)
        return '%s v%d  S# %s%s' % (self.rid, self.version, s, '  (out of date)' if self.stale else '')


def _scans_text(scans):
    """'6–9' for a run of scans, '6, 8' otherwise."""
    if not scans:
        return ''
    scans = sorted(scans)
    if scans == list(range(scans[0], scans[-1] + 1)) and len(scans) > 2:
        return '%d–%d' % (scans[0], scans[-1])
    return ', '.join(str(s) for s in scans)


def entries(wb, kind='reflectivity', label='R', positions=None):
    """The saved curves of ``kind`` and ``label`` in workbook ``wb``
    (lss_core.workbook.Workbook), in the order saved. ``positions``: {scan:
    sx} to attach the sample position of each curve's first scan."""
    out = []
    for r in wb.results(kind):
        if label is not None and str(r.get('label') or '') != label:
            continue
        scans = [int(s) for s in str(r.get('scans') or '').split(',') if s.strip()]
        sx = None
        if positions and scans:
            v = positions.get(scans[0])
            sx = float(v) if isinstance(v, (int, float)) else None
        data = wb.data(r['id'])
        out.append(Entry(str(r['id']), int(r.get('version') or 0), scans, str(r.get('label') or ''),
                         str(r.get('saved') or ''), str(r.get('note') or ''), str(r.get('series') or ''),
                         bool(r.get('stale')), str(r.get('origin') or ''), sx, data))
    return out


def order(items, by='series'):
    """``items`` sorted by series (then first scan and version), by time
    saved, or by sx (curves without an sx last)."""
    if by not in ORDERS:
        raise ValueError('order by one of %s, not %r' % (ORDERS, by))
    if by == 'series':
        return sorted(items, key=lambda e: (e.series or '~', e.scans[:1], e.version))
    if by == 'time':
        return sorted(items, key=lambda e: e.saved)
    return sorted(items, key=lambda e: (e.sx is None, e.sx if e.sx is not None else 0.0, e.saved))


def ratio(ref, other):
    """(Qz, ratio, σ) of ``other`` over ``ref`` (arrays with columns Qz, R,
    dR) on ``ref``'s Qz points inside the range both cover; the other curve
    interpolated linearly in log R against log Qz. Points where either R or
    Qz is not positive are left out. Empty arrays when the ranges do not
    overlap."""
    a, b = np.asarray(ref, float), np.asarray(other, float)
    empty = (np.zeros(0),) * 3
    if a.ndim != 2 or b.ndim != 2 or len(a) < 1 or len(b) < 2 or a.shape[1] < 3 or b.shape[1] < 3:
        return empty
    b = b[np.argsort(b[:, 0])]
    b = b[(b[:, 1] > 0) & np.isfinite(b[:, 1]) & (b[:, 0] > 0)]
    if len(b) < 2:
        return empty
    inside = (a[:, 0] >= b[0, 0]) & (a[:, 0] <= b[-1, 0]) & (a[:, 1] > 0) & (a[:, 0] > 0)
    a = a[inside]
    if not len(a):
        return empty
    q = a[:, 0]
    lq, lqb = np.log(q), np.log(b[:, 0])
    y2 = np.exp(np.interp(lq, lqb, np.log(b[:, 1])))
    rel2 = np.interp(lq, lqb, b[:, 2] / b[:, 1])
    r = y2 / a[:, 1]
    s = np.abs(r) * np.sqrt((a[:, 2] / a[:, 1]) ** 2 + rel2 ** 2)
    return q, r, s


def linear_ratio(ref, other):
    """(x, ratio, σ) of ``other`` over ``ref`` (arrays with columns x, y and, optionally, dy) on every one of
    ``ref``'s x points: ``other`` interpolated linearly in y against x (``np.interp``, its points sorted by x), NaN
    outside the x range ``other`` covers, where ``ref``'s y is 0, and where either is not finite. For scan curves and
    cuts (#399), whose y may be 0 or negative; ``ratio`` is the log-log one of reflectivities. σ adds the two errors
    in quadrature, the other's interpolated likewise: σ_r = √((σ₂/y₁)² + (y₂σ₁/y₁²)²); NaN when either curve has no
    dy column."""
    a, b = np.asarray(ref, float), np.asarray(other, float)
    if a.ndim != 2 or a.shape[1] < 2:
        return (np.zeros(0),) * 3
    x = a[:, 0]
    out, sig = np.full(len(x), np.nan), np.full(len(x), np.nan)
    if b.ndim != 2 or b.shape[1] < 2 or not len(b):
        return x, out, sig
    good = np.isfinite(b[:, 0]) & np.isfinite(b[:, 1])
    b = b[good]
    b = b[np.argsort(b[:, 0], kind='stable')]
    if not len(b):
        return x, out, sig
    inside = np.isfinite(x) & np.isfinite(a[:, 1]) & (a[:, 1] != 0) & (x >= b[0, 0]) & (x <= b[-1, 0])
    y1, y2 = a[inside, 1], np.interp(x[inside], b[:, 0], b[:, 1])
    out[inside] = y2 / y1
    if a.shape[1] > 2 and b.shape[1] > 2:
        s1, s2 = a[inside, 2], np.interp(x[inside], b[:, 0], b[:, 2])
        sig[inside] = np.sqrt((s2 / y1) ** 2 + (y2 * s1 / y1 ** 2) ** 2)
    return x, out, sig


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


def peak_positions(wb, rids=None, positions=None, kind='gid cut'):
    """Every fitted peak of the saved items of ``kind`` in workbook ``wb`` (``rids``: of those ids only), from its
    Fits sheet, in the order saved: dicts with ``rid``, ``scans``, ``curve`` (the fitted curve's label), ``peak``
    (from 1, within its fit), ``centre``, ``sigma`` (``centre_err_total`` where written, the fit's and the
    S4–detector distance's σ in quadrature, #503; else ``centre_err``), ``fwhm`` and ``sx`` (``positions`` {scan:
    position} of the item's first scan, else None). A failed fit's row (peak 0, no centre, workbook._add_fit) is no
    peak and is left out."""
    want = None if rids is None else {str(r) for r in rids}
    out = []
    for r in wb.fits():
        rid = str(r['id'])
        if r.get('kind') != kind or (want is not None and rid not in want):
            continue
        try:
            if int(r.get('peak') or 0) < 1:
                continue
        except (TypeError, ValueError):
            continue
        scans = [int(s) for s in str(r.get('scans') or '').split(',') if s.strip()]
        sigma = r.get('centre_err_total')
        if sigma is None or sigma == '':
            sigma = r.get('centre_err')
        sx = None
        if positions and scans:
            v = positions.get(scans[0])
            sx = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        out.append(dict(rid=rid, scans=scans, curve=str(r.get('curve') or ''), peak=int(r.get('peak') or 0),
                        centre=_float(r.get('centre')), sigma=_float(sigma), fwhm=_float(r.get('fwhm')), sx=sx))
    return out


def normalise_at(curve, x0):
    """``curve`` (columns x, y and, optionally, dy) divided by its y at ``x0``: y0, interpolated linearly between the
    two points around ``x0`` (the points sorted by x). y becomes y/y0 (exactly 1 where a point lies at ``x0``).
    The uncertainty of y0 is propagated: dy becomes |y/y0| sqrt((dy/y)^2 + (dy0/y0)^2), dy0 interpolated like y0.
    The same dy0 counts at every point, including the one at ``x0`` itself, where y and y0 are the same number and
    their errors are fully correlated (the true error there is 0): that overstates the error at ``x0`` (up to a
    factor sqrt(2)), and elsewhere ignores the correlation, which also errs toward too large (owner's preference:
    errors err toward overestimating). A point with a non-finite x is dropped (y and dy NaN); points with a
    non-finite y or dy are not used for y0 or dy0. All y and dy NaN where ``x0`` is not finite or outside the x range
    the usable points cover, or y0 is 0 or not finite. For XFNTR curves compared at Qc (#399), where only the shape
    is compared."""
    c = np.array(curve, float)
    if c.ndim != 2 or not len(c):
        return c
    x, y = c[:, 0], c[:, 1]
    bad_x = ~np.isfinite(x)
    use = ~bad_x & np.isfinite(y)
    ok = bool(np.isfinite(x0)) and use.any() and x[use].min() <= x0 <= x[use].max()
    if ok:
        o = np.argsort(x[use], kind='stable')
        y0 = float(np.interp(x0, x[use][o], y[use][o]))
        ok = np.isfinite(y0) and y0 != 0
    if not ok:
        c[:, 1:] = np.nan
        return c
    if c.shape[1] > 2:
        sig = c[:, 2]
        use2 = use & np.isfinite(sig)
        if use2.any() and x[use2].min() <= x0 <= x[use2].max():
            o = np.argsort(x[use2], kind='stable')
            s0 = float(np.interp(x0, x[use2][o], sig[use2][o]))
        else:
            s0 = np.nan
        c[:, 2] = np.sqrt(sig ** 2 / y0 ** 2 + y ** 2 * s0 ** 2 / y0 ** 4)
    c[:, 1] = y / y0
    c[bad_x, 1:] = np.nan
    return c
