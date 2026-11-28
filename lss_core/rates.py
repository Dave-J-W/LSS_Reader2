"""Per-second values for display (F20, #192). The default stays per monitor
count (owner, 2026-11-15, PROJECT_CONTEXT Q1). A per-second value is an
additional view: the raw counts N of a point divided by its counting time t
(SPEC ``Seconds``), with the same relative error as N. Where the per-photon
option exists (the Monc monitor, F54), the monitor's per-second value is the
incident flux in photons/s instead (owner, 2026-11-27,
``docs/notes/2026-11-27-per-second-values-owner-answers.md``). Nothing here
changes an exported number.
"""
import numpy as np

from lss_core.flux import photons_per_second


def per_second(counts, seconds):
    """(N/t, √|N|/t) per point: counts per second with the Poisson error of
    the counts. A point whose time is not positive or not finite gives NaN."""
    n = np.asarray(counts, dtype=float)
    t = np.asarray(seconds, dtype=float) * np.ones_like(n)
    ok = np.isfinite(t) & (t > 0)
    with np.errstate(all='ignore'):
        rate = np.where(ok, n / np.where(ok, t, 1.0), np.nan)
        err = np.where(ok, np.sqrt(np.abs(n)) / np.where(ok, t, 1.0), np.nan)
    return rate, err


def monitor_photons_per_second(counts, seconds, energy_kev, sensitivity, lane='MonC'):
    """(photons/s, error) per point of the Monc monitor: ``flux.photons_per_second``
    (xray_fluxor route D: (M/t − dark) q(E) S/(500 nA/V), gas at the table's
    conditions), with the same relative error as the counts: the error is
    the change of the flux for N + √N counts. None when the sensitivity or the
    energy is unknown or outside the table (5–30 keV). The flux's common
    scale bounds (±3.6 % below 13 keV) are not in the error bars."""
    if sensitivity is None or energy_kev is None:
        return None
    n = np.asarray(counts, dtype=float)
    t = np.asarray(seconds, dtype=float) * np.ones_like(n)
    best = np.full(n.shape, np.nan)
    err = np.full(n.shape, np.nan)
    try:
        for k in range(n.size):
            if not (np.isfinite(t.flat[k]) and t.flat[k] > 0 and np.isfinite(n.flat[k])):
                continue
            b = photons_per_second(n.flat[k], t.flat[k], energy_kev, sensitivity, lane)[0]
            up = photons_per_second(n.flat[k] + np.sqrt(abs(n.flat[k])), t.flat[k], energy_kev, sensitivity, lane)[0]
            best.flat[k], err.flat[k] = b, up - b
    except ValueError:              # the energy outside the table
        return None
    return best, err
