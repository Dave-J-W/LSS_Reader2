"""Alignment arithmetic without a window: the g_l2 and g_l3 sample-height calibrations and the absorber ratio.

Moved out of ``MainWindow`` (``g_lfunction``, ``g_l2plot``, ``g_l3plot``, ``absratiofunction``, ``calabsrat``) so
that the dialogs and the Alignment page call one set of fits. The numbers are those the dialogs always printed:
``scipy.optimize.leastsq`` with the same starts, residuals and ``maxfev``.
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
    if alpha.size < 2 or np.unique(alpha).size < 2:
        raise ValueError('at least two scans at different incident angles are needed')
    if centres.shape != alpha.shape:
        raise ValueError('one centre per scan is needed')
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

    def model(self, x):
        """source / ratio**x * exp(-dead * source / ratio**x)."""
        x = np.asarray(x, dtype=float)
        r = self.source / self.ratio ** x
        return r * np.exp(-self.dead * r)


def fit_absorber_ratio(absorber, counts, monc, seconds):
    """Fit the absorber ratio, source rate and dead time of an absorber scan (``MainWindow.calabsrat``)."""
    x = np.asarray(absorber, dtype=float)
    monc = np.asarray(monc, dtype=float)
    y = np.log(np.asarray(counts, dtype=float) / monc * (sum(monc) / float(len(monc))) / np.asarray(seconds, dtype=float))
    fp = leastsq(_abs_residual, [1.0e+10, 1.5, 1.0e-8], args=(x, y), maxfev=5000)[0]
    return AbsorberRatio(x, y, float(fp[0]), float(fp[1]), float(fp[2]))
