"""Alignment arithmetic without a window: the g_l2 and g_l3 sample-height calibrations and the absorber ratio.

Moved out of ``MainWindow`` (``g_lfunction``, ``g_l2plot``, ``g_l3plot``, ``absratiofunction``, ``calabsrat``) so
that the dialogs and the Alignment page call one set of fits. The numbers are those the dialogs always printed:
``scipy.optimize.leastsq`` with the same starts, residuals and ``maxfev``. The dialogs' text lines are made here
too (``geometry_lines``, ``absorber_fields``), so that both windows print one copy of them.
"""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import leastsq


def incidence_deg(params):
    """The incidence angle (degrees) of a scan from its parameters, as the g_l dialogs of ``MainWindow`` compute it:
    round(degrees(arctan(round(Q[2], 3) * Wavelength / 4 / pi)), 5)."""
    return round(np.arctan(round(params['Q'][2], 3) * params['Wavelength'] / 4 / np.pi) * 180 / np.pi, 5)


def _residual(par, x, y):
    # MainWindow.g_lfunction: centre - offset + length * sin(alpha)
    return y - par[0] + par[1] * np.sin(x * np.pi / 180)


@dataclass
class GeometryFit:
    kind: str            # 'g_l2' or 'g_l3'
    alpha: np.ndarray    # incidence angles (deg)
    centre: np.ndarray   # the fitted scan centres (mm)
    offset: float        # fp[0]
    length: float        # fp[1]: g_l2 for 'g_l2'; g_l2 - g_l3 for 'g_l3'
    old_nominal: np.ndarray   # the centres the old lengths predict (the dialog's "Old Values" Sh/Oh Nom)
    new_nominal: np.ndarray   # offset - length * sin(alpha)

    def model(self, alpha):
        """offset - length * sin(alpha), alpha in degrees."""
        return self.offset - self.length * np.sin(np.asarray(alpha, dtype=float) * np.pi / 180)


def _check(alpha, centres):
    alpha = np.asarray(alpha, dtype=float)
    centres = np.asarray(centres, dtype=float)
    if centres.shape != alpha.shape:
        raise ValueError('one centre per scan is needed')
    if alpha.size < 2 or np.unique(alpha).size < 2:
        raise ValueError('at least two scans at different incident angles are needed')
    return alpha, centres


def _sin(alpha):
    return np.sin(alpha * np.pi / 180)


def fit_g_l2(alpha_deg, centres, g_l2):
    """Fit the sample-height centres against incidence angle for g_l2 (``MainWindow.g_l2plot``).
    ``g_l2`` is the old value per scan (or one number); the fit starts from the first."""
    alpha, centres = _check(alpha_deg, centres)
    g_l2 = np.broadcast_to(np.asarray(g_l2, dtype=float), alpha.shape)
    fp = leastsq(_residual, [0, g_l2[0]], args=(alpha, centres), maxfev=5000)[0]
    return GeometryFit('g_l2', alpha, centres, float(fp[0]), float(fp[1]),
                       -_sin(alpha) * g_l2, fp[0] - _sin(alpha) * fp[1])


def fit_g_l3(alpha_deg, centres, g_l2, g_l3):
    """Fit the detector-height centres against incidence angle for g_l2 - g_l3 (``MainWindow.g_l3plot``).
    ``g_l2`` and ``g_l3`` are the old values per scan (or single numbers); the fit starts from the first pair."""
    alpha, centres = _check(alpha_deg, centres)
    g_l2 = np.broadcast_to(np.asarray(g_l2, dtype=float), alpha.shape)
    g_l3 = np.broadcast_to(np.asarray(g_l3, dtype=float), alpha.shape)
    fp = leastsq(_residual, [0, g_l2[0] - g_l3[0]], args=(alpha, centres), maxfev=5000)[0]
    return GeometryFit('g_l3', alpha, centres, float(fp[0]), float(fp[1]),
                       _sin(alpha) * (g_l3 - g_l2), fp[0] - _sin(alpha) * fp[1])


def _abs_residual(par, x, y):
    # MainWindow.absratiofunction
    return y - np.log(par[0]) + x * np.log(par[1]) + par[2] * par[0] / par[1] ** x


@dataclass
class AbsorberRatio:
    absorber: np.ndarray
    y: np.ndarray        # log(counts / monc * mean(monc) / seconds)
    source: float        # fp[0]
    ratio: float         # fp[1]
    dead: float          # fp[2]
    converged: bool = True    # leastsq's ier in (1, 2, 3, 4) for the fit kept
    start: str = 'fixed'      # which start gave the fit kept: 'fixed' or 'data'

    def model(self, x):
        """source / ratio**x * exp(-dead * source / ratio**x)."""
        x = np.asarray(x, dtype=float)
        r = self.source / self.ratio ** x
        return r * np.exp(-self.dead * r)


def _abs_try(start, x, y):
    with np.errstate(all='ignore'):
        fp, _, _, _, ier = leastsq(_abs_residual, start, args=(x, y), maxfev=5000, full_output=True)
        ssq = float(np.sum(_abs_residual(fp, x, y) ** 2))
    return fp, (ier in (1, 2, 3, 4)), (ssq if np.isfinite(ssq) else np.inf)


def fit_absorber_ratio(absorber, counts, monc, seconds):
    """Fit the absorber ratio, source rate and dead time of an absorber scan (``MainWindow.calabsrat``).

    The window's fixed start [1e10, 1.5, 1e-8] stalls (ratio near 0.97) for source rates below about 1e8, so a
    second fit starts from the data: the source from the first point, the ratio from a straight line through the
    log rates, no dead time. The fit with the smaller sum of squares is kept; the fixed start is kept whenever it
    converged and the data start is not clearly better. A fit that did not converge is returned with
    ``converged=False``, never refused."""
    x = np.asarray(absorber, dtype=float)
    monc = np.asarray(monc, dtype=float)
    y = np.log(np.asarray(counts, dtype=float) / monc * (sum(monc) / float(len(monc))) / np.asarray(seconds, dtype=float))
    fixed = _abs_try([1.0e+10, 1.5, 1.0e-8], x, y)
    best, start = fixed, 'fixed'
    good = np.isfinite(y)
    if good.sum() >= 2 and np.unique(x[good]).size >= 2:
        slope = np.polyfit(x[good], y[good], 1)[0]
        seed = [float(np.exp(y[good][np.argmin(x[good])])), max(float(np.exp(-slope)), 1.01), 1.0e-12]
        data = _abs_try(seed, x, y)
        margin = 1e-9 * float(np.sum((y[good] - y[good].mean()) ** 2)) if fixed[1] else 0.0
        if data[2] < fixed[2] - margin:
            best, start = data, 'data'
    fp = best[0]
    return AbsorberRatio(x, y, float(fp[0]), float(fp[1]), float(fp[2]), bool(best[1]), start)


# ---------------------------------------------------------------- the dialogs' text (one copy for both windows)

def geometry_lines(fit, labels, g_l2, g_l3=None):
    """The text lines of a g_l2 or g_l3 calibration (``fit.kind``), as ``MainWindow.g_l2plot`` / ``g_l3plot`` and
    the experiment layout's Alignment page write them: the old and the new values per scan (Scan, Alpha, the
    nominal and the fitted centre, nominal - centre), each block followed by an empty line (''), then the old and
    the new length and the offset.

    ``labels``: what the Scan column prints for each scan, in ``fit``'s order (the main window prints the scan
    number plus one, a leftover of row indices; the Alignment page the scan number). ``g_l2`` (and, for g_l3,
    ``g_l3``): the old values per scan, as the fit was given them. Plain text, no Qt: each window writes the lines
    its own way."""
    g_l2 = np.broadcast_to(np.asarray(g_l2, dtype=float), np.shape(fit.alpha))
    nom, cen = ('Sh Nom', 'Sh Cen') if fit.kind == 'g_l2' else ('Oh Nom', 'Oh Cen')
    out = []
    for title, nominal in ((':Old Values:', fit.old_nominal), (':New Values:', fit.new_nominal)):
        out += [title, '-----------------------------------------', 'Scan \t Alpha \t %s \t %s \t N-C' % (nom, cen)]
        for j, label in enumerate(labels):
            out.append('%s \t %.5f \t %.4f\t %.4f \t %.4f ' % (label, fit.alpha[j], nominal[j], fit.centre[j],
                                                               nominal[j] - fit.centre[j]))
        out.append('')
    if fit.kind == 'g_l2':
        out += ['old g_l2\t= %.3f' % g_l2[0], 'new g_l2\t= %.3f' % fit.length, 'offset\t= %.3f' % fit.offset]
    else:
        g_l3 = np.broadcast_to(np.asarray(g_l3, dtype=float), np.shape(fit.alpha))
        out += ['old (g_l2-g_l3)\t= %.3f' % (g_l2[0] - g_l3[0]), 'new (g_l2-g_l3)\t= %.3f' % fit.length,
                'offset\t\t= %.3f' % fit.offset]
    return out


def absorber_fields(label, fit):
    """The fields of the absorber-ratio dialog (``MainWindow.calabsrat``) for ``fit`` (``fit_absorber_ratio``):
    (scan, ratio, source, dead time) as text; ``label`` is what the scan field shows (the main window prints the
    scan number plus one, the Alignment page the scan number). " (not converged)" follows a ratio whose fit did
    not converge."""
    return ('%s' % label, '%s%s' % (fit.ratio, '' if fit.converged else ' (not converged)'), '%.3e' % fit.source,
            '%.3e' % fit.dead)


def absorber_lines(label, fit):
    """``absorber_fields`` one per line, each named as in the dialog (the Alignment page's text box)."""
    scan, ratio, source, dead = absorber_fields(label, fit)
    return ['Scan:\t%s' % scan, 'Absorber Ratio:\t%s' % ratio, 'I_source (ph/s):\t%s' % source,
            'Dead time (S):\t%s' % dead]
