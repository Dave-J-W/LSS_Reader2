"""A GID peak's d-spacing and coherence length, one formula for every caller (#399 part 3): the experiment layout's
GID pages, lss_core.dynamics.PeakTrack (a peak followed through a run) and dynamicstab's right axes.

- d = 2π / centre (Å, the centre in Å⁻¹), its error 2π σ / centre² (first order);
- the coherence length L = K · 2π / FWHM with Scherrer's K = 0.9 (Å), its error K · 2π σ / FWHM². Apparent: the
  instrument's resolution is not taken out.

The arithmetic is written exactly as PeakTrack wrote it before (same constants, same order of operations), so the
numbers are the same bit for bit. Also the peak table of Reduce & fit (``peak_rows``, ``cells``, ``write``) and its
two band defaults (``band_of``: the whole map; ``rod_band``: the strongest peak's centre ± FWHM/2). No Qt."""
import math
from dataclasses import dataclass, fields

import numpy as np

SCHERRER_K = 0.9           # Scherrer constant for the coherence length 0.9 × 2π / FWHM(Qxy)
TWO_PI = 2.0 * math.pi

COLUMNS = ('Group', 'Peak', 'Qxy (1/Å)', 'FWHM (1/Å)', 'Area', 'd (Å)', 'L (Å)')
HEADER = ('# cut\tgroup\tpeak\tcentre\tcentre_err\tfwhm\tfwhm_err\theight\theight_err\tarea\tarea_err\tshape'
          '\tcentre_err_distance\tcentre_err_total\td\td_err\tcoherence\tcoherence_err')


def d_spacing(centre, err):
    """(d, σ_d) of a centre (Å⁻¹) and its σ: 2π / centre and 2π σ / centre² (arrays or numpy scalars; a zero centre
    gives inf, not an exception)."""
    c, e = centre, err
    with np.errstate(all='ignore'):
        return TWO_PI / c, TWO_PI * e / c ** 2


def coherence_length(fwhm, err):
    """(L, σ_L) of a FWHM (Å⁻¹) and its σ: SCHERRER_K · 2π / FWHM and SCHERRER_K · 2π σ / FWHM² (apparent: the
    resolution is not taken out)."""
    w, e = fwhm, err
    with np.errstate(all='ignore'):
        return SCHERRER_K * TWO_PI / w, SCHERRER_K * TWO_PI * e / w ** 2


def _inverse(f):
    def g(x):
        x = np.asarray(x, float)
        with np.errstate(all='ignore'):
            return np.where(x > 0, f / np.where(x > 0, x, 1.0), np.nan)
    return g


# 2π/x and 2πK/x, NaN for x <= 0: no axis uses them since #599 (secondary_d and secondary_coherence below are finite
# everywhere); kept for the converters test_gidpeaks pins
axis_d = _inverse(TWO_PI)                          # a centre (Å⁻¹) read as d (Å), and back: f(f(x)) = x
axis_coherence = _inverse(SCHERRER_K * TWO_PI)     # a FWHM (Å⁻¹) read as L (Å), and back

AXIS_FLOOR = 1e-12                                 # Å⁻¹: where a secondary axis stops following 1/x (#599)


def _secondary(f):
    """``f / x`` for a matplotlib secondary axis (``secondary_yaxis(functions=(g, g))``), finite everywhere: x below
    AXIS_FLOOR (0, negative, -inf) and NaN are taken as AXIS_FLOOR, +inf gives 0. matplotlib maps the panel's limits
    through it on every draw and raises "Axis limits cannot be NaN or Inf" on a non-finite one, which axis_d's NaN
    for x <= 0 gave once an autoscaled or panned centre or FWHM panel reached 0 or below (#599, found by the private
    GID run). Where x > AXIS_FLOOR it is axis_d's (axis_coherence's) number, decreasing and its own inverse there
    (not below the floor); it is an
    axis's transform only: d and the coherence length themselves are d_spacing's and coherence_length's."""
    def g(x):
        x = np.asarray(x, float)
        x = np.maximum(np.where(np.isnan(x), AXIS_FLOOR, x), AXIS_FLOOR)
        return f / x
    return g


secondary_d = _secondary(TWO_PI)                         # the d axis beside a centre panel (Å⁻¹ → Å)
secondary_coherence = _secondary(SCHERRER_K * TWO_PI)    # the coherence axis beside a FWHM panel


@dataclass(eq=False)
class PeakRow:
    """One fitted peak of a cut: ``group`` and ``peak`` count from 1 (FitResult and its peaks); ``centre_err`` the
    fit's σ, ``centre_err_distance`` the S4–detector distance's (None: not known), ``centre_err_total`` the two in
    quadrature (the fit's alone without the distance's), which ``d_err`` is made from. Two rows are equal when every
    field is, a NaN equal to a NaN (a fit that gave no error): whether a row is already saved must not depend on
    NaN != NaN (the pre-flight scan, P17)."""
    group: int
    peak: int
    centre: float
    centre_err: float
    centre_err_distance: object
    centre_err_total: float
    fwhm: float
    fwhm_err: float
    height: float
    height_err: float
    area: float
    area_err: float
    shape: str
    d: float
    d_err: float
    coherence: float
    coherence_err: float

    def __eq__(self, other):
        if not isinstance(other, PeakRow):
            return NotImplemented
        for f in fields(self):
            a, b = getattr(self, f.name), getattr(other, f.name)
            if a == b or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b)):
                continue
            return False
        return True

    __hash__ = None


def peak_rows(groups, distance=None):
    """A PeakRow per fitted peak of ``groups`` (lss_core.fitcore.peaks.FitResult list, GIDResult.fit_cut's), with
    ``distance`` (GIDResult.cut_distance_errors': per group, per peak, a σ or None; None for none)."""
    rows = []
    for g, fr in enumerate(groups):
        for k, p in enumerate(fr.peaks):
            de = None
            if distance is not None and g < len(distance) and distance[g] is not None and k < len(distance[g]):
                de = distance[g][k]
            # d's σ comes from the total centre σ (fit and distance in quadrature, ruling 5), unlike PeakTrack's
            # fit-only σ
            tot = float(p.centre_err) if de is None else float(np.hypot(p.centre_err, de))
            d, d_err = d_spacing(np.float64(p.centre), np.float64(tot))
            L, L_err = coherence_length(np.float64(p.fwhm), np.float64(p.fwhm_err))
            rows.append(PeakRow(g + 1, k + 1, float(p.centre), float(p.centre_err), None if de is None else float(de),
                                tot, float(p.fwhm), float(p.fwhm_err), float(p.height), float(p.height_err),
                                float(p.area), float(p.area_err), str(p.shape), float(d), float(d_err), float(L),
                                float(L_err)))
    return rows


def cells(row):
    """The texts of ``row`` under ``COLUMNS`` (the page's table)."""
    return ['%d' % row.group, '%d' % row.peak, '%.5g ± %.2g' % (row.centre, row.centre_err_total),
            '%.4g ± %.2g' % (row.fwhm, row.fwhm_err), '%.4g ± %.2g' % (row.area, row.area_err),
            '%.5g ± %.2g' % (row.d, row.d_err), '%.4g ± %.2g' % (row.coherence, row.coherence_err)]


def write(path, rows, label='GID cut'):
    """The peak table as text: ``HEADER``, then a line per row (the columns of the main window's "Export the peak
    fits", with the group, and d, its σ, the coherence length and its σ after them). Returns ``path``."""
    with open(path, 'w') as f:
        f.write(HEADER + '\n')
        for r in rows:
            f.write('%s\t%d\t%d\t%s\t%s\t%s\t%s\t%s\n' % (
                label, r.group, r.peak,
                '\t'.join('%.8g' % v for v in (r.centre, r.centre_err, r.fwhm, r.fwhm_err, r.height, r.height_err,
                                                 r.area, r.area_err)),
                r.shape, '' if r.centre_err_distance is None else '%.8g' % r.centre_err_distance,
                '%.8g' % r.centre_err_total,
                '\t'.join('%.8g' % v for v in (r.d, r.d_err, r.coherence, r.coherence_err))))
    return path


def band_of(values):
    """(lo, hi) over every finite value of ``values`` (a map's Qz rows or Qxy columns), rounded outward to 1e-4."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if not v.size:
        raise ValueError('the map has no finite values on this axis')
    return (math.floor(float(v.min()) * 1e4) / 1e4, math.ceil(float(v.max()) * 1e4) / 1e4)


EMPTY_BAND = 'no rows in this band'     # what the page says of a cut that sums no row (column) of the map


def rows_summed(axis, band):
    """How many rows (columns) of the map's ``axis`` GIDResult.cut sums over ``band``, by its arithmetic: from the
    first at or above band[0] up to, but not including, the last at or below band[1]. 0 when the band falls between
    two rows or holds one row only (the core then gives a cut of zeros, as tests/test_gid_error_parts.py pins): the
    page says EMPTY_BAND instead of fitting or saving zeros."""
    a = np.sort(np.asarray(axis, float))       # an axis may run downwards; the count is the same
    at_lo, at_hi = np.where(a >= float(band[0]))[0], np.where(a <= float(band[1]))[0]
    if not len(at_lo) or not len(at_hi):
        return 0
    return max(0, int(at_hi[-1] - at_lo[0]))


def rod_band(groups):
    """(lo, hi) Qxy of the strongest fitted peak of ``groups`` (largest area): its centre ± FWHM/2, rounded outward
    to 1e-4; None when no peak was fitted."""
    best = None
    for fr in groups or []:
        for p in fr.peaks:
            if np.isfinite(p.area) and np.isfinite(p.centre) and np.isfinite(p.fwhm) and p.fwhm > 0 and (
                    best is None or p.area > best.area):
                best = p
    if best is None:
        return None
    return band_of([best.centre - best.fwhm / 2.0, best.centre + best.fwhm / 2.0])


def clamp_band(band, extent):
    """``band`` (lo, hi) kept inside ``extent`` (lo, hi; a map's band_of): (max of the lows, min of the highs), or None
    when nothing is left (the band wholly outside, or touching it at one edge only)."""
    lo, hi = max(float(band[0]), float(extent[0])), min(float(band[1]), float(extent[1]))
    return (lo, hi) if lo < hi else None


def band_text(band):
    """'lo:hi' of a band, 4 decimals (the field's and the saved item's text)."""
    return '%.4f:%.4f' % (float(band[0]), float(band[1]))


def parse_band(text):
    """(lo, hi) of a typed 'lo:hi' band, None for an empty field; ValueError with a sentence otherwise."""
    t = str(text or '').strip()
    if not t:
        return None
    parts = t.split(':')
    if len(parts) != 2:
        raise ValueError('type the band as lo:hi (1/Å), not %r' % t)
    try:
        lo, hi = float(parts[0]), float(parts[1])
    except ValueError:
        raise ValueError('type the band as two numbers lo:hi (1/Å), not %r' % t) from None
    if not hi > lo:
        raise ValueError('the band\'s hi must be above its lo (%r)' % t)
    return (lo, hi)
