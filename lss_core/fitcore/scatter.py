"""The scatter peak under a line: what rungs 4 and 5 of the ladder of line models hold under it (LSS_Reader2 #632,
the task that puts the ladder of per-element line models into the reader for the next release).

A fluorescence line within about 1.5 keV of the beam energy E0 sits on the low side of the scatter peak: the elastic
(Rayleigh) and Compton scatter of the beam, spread by the detector into tails, a shelf and escape peaks. That low
side is not straight under the line, and close to the beam it is much larger than the line. A straight background
takes it only roughly. This module predicts it from the physics, sizes it away from the line, and hands it to
``elements.fit_elements``, which holds it under the line (``ElementsOptions.scatter``):

1. **The scatter's shape, where there is no line** (``fit_scatter_shape``). The spectra of the points below the
   line's absorption edge (``below_edge_sum``: moved to their mean beam energy by cumulative-count interpolation, and
   added) are fitted with F90's scatter model (``fitstudies/mca_scatter.py``, from xrf-fitbench, with the physics of
   ``tests/synthetic/mca.py``, ported here; ``tests/test_scatter.py`` checks the port against them):
   - A elastic photons at E0, and R A Compton photons from water's electron shells (the impulse approximation,
     hydrogenic profiles) at a free scattering angle, the O 1s part x ``core`` and every momentum width x
     ``doppler``;
   - every photon through the detector: a Gaussian photopeak with FWHM^2 = noise^2 + 8 ln2 eps F E, a low-side
     exponential tail, a shelf down to zero, the Si K escape (x Reed's fraction) and a high-side exponential tail;
   - the K and L lines of a fixed list whose energies fall in the region (each >= 0), a flat background and the
     calibration's offset;
   by Poisson maximum likelihood over E0 - 2.4 to E0 + 0.6 keV. A series with no point below the edge (a fixed
   beam) takes the shape from its own sum instead, its window starting above the line (``fit_elements``).
2. **At each point, that shape at the point's own beam energy** (``scatter_parts``): the elastic and Compton parts,
   each of unit size, drawn down under the line.
3. **Sized away from the line** (``held_scatter``): the two parts' sizes, and the point's shift of the energy scale
   (within +-80 eV of the shape's), are fitted on the point's spectrum from max(E0 - 0.5, line + 0.45) to E0 + 0.6 keV
   (the scatter peak and its high side, above the line's window; from E0 - 0.15 keV where line + 0.45 is above that,
   so that the window always takes in the peak, and ``line`` is the line asked for, not the fitted centre: #810's C2,
   card s104), by Poisson NNLS, with the region's other K and L
   lines (the line's own Kbeta among them), two straight ramps and the line's own high tail (exponentials of 0.1, 0.3
   and 1 keV) beside them. A point whose window lacks the data (fewer than 10 channels, a spectrum ending below
   E0 + 0.1 keV, counts not finite) is not sized: ``HeldScatter.ok`` is False and nothing is held there.
4. **Held under the line**: the sized scatter is added to the line and the straight background in the line's window
   and not fitted there (rung 4).
5. **Rung 5, the count rate**: at a higher count rate than the shape's source, the detector blurs the peak (pile-up
   and the shaping's ballistic losses): a Gaussian with exponential tails both sides, shifted (``rate_kernel``). Its
   parameters against the rate added (``RateLaw``: a table, interpolated, falling to no blur at none) blur both
   parts before they are sized. Without a law, rung 5 is rung 4; at no rate added, or less (a point counting slower
   than the shape's source), ``RateLaw.kernel`` gives None and the point is held unblurred.

What the study behind this found (#565: gidder's private cards s53 to s58 on seven-element EXAFS scans of one
detector, derived numbers only; LSS_Reader2 #565 is the task on structured residuals in strong-line fits):

- Predicting the scatter's low side below the edge (s56), from the scan's own below-edge sum: the model with the
  rate law (rule B) put the low side within its errors at rates under 0.2 Mcps and beat the scan's measured spectrum
  moved to the point (a "replica") above it.
- Above the edge, under the line (s58 and its rung-4 check of 2026-12-13), the line's area with the scatter held,
  against rule B: rung 4 (no rate blur) within -0.00 to +0.01 sigma below 0.1 Mcps, -0.19 to -0.43 sigma at 0.1 to
  0.4 Mcps and -0.40 sigma above 0.4 Mcps (36 % of points beyond 1 sigma there); about -0.1 % of the area where the
  model's source fit held. A replica under a line read the scatter about 26 % high: never hold a replica under a
  line, always the model.

The port, checked on the real scans (2026-12-13, private and local, every tenth of card s58's 38055 targets: 3806):
with the study's source shapes, its per-point shift and the line's own family beside the sizing, ``held_scatter``
gives card s58's rung-4 scatter again, its share of the line's window within 0.013 % of the window's counts at 95 %
(median relative difference +0.04 %), the sizing fit's deviance per degree of freedom 1.27 as the study's.

The known truth, on synthetic edge scans (public, remade by code): ``docs/studies/scatter_ladder/`` scores the held
scatter against the scatter drawn, and the line's area by rung (``fitcore/elements.py``'s module docs give its
numbers). The generator and this model share their physics, so that is the best case.

Caveats, each a difference between this code and what the study ran:

- **The per-point shift is fitted here on the scatter peak itself**; the study took it from a calibration of each
  element's energy scale against its count rate, made from the lines. On the real scans the fitted shift was the
  study's within about 1 eV below 0.1 Mcps (median +1.0 eV, 16 to 84 %: -0.6 to +2.9), but ran above it at higher
  rates (medians +4.3, +11.6 and +25.3 eV at 0.1 to 0.2, 0.2 to 0.4 and above 0.4 Mcps: the scatter peak's own shift
  with the rate). The held scatter's share of the line's window then moved by a median of +0.001, +0.02, +0.04 and
  +0.07 % of the window's counts (95 %: 0.04, 0.24, 0.26 and 0.53 %).
- **The other lines are a fixed list** (``KLINES``, ``LLINES``; Kbeta = 0.15 Kalpha for K, the L lines free each),
  plus what ``extra_lines`` (``ElementsOptions.scatter_lines``) adds. The study also had the line's own L family,
  subshell by subshell. Without it the sizing fit's deviance per degree of freedom was 2.6 against the study's 1.3 on
  the real scans and the share of the line's window moved by up to 0.11 % of its counts (95 %). A line on neither
  list, inside the sizing window, is taken as scatter.
- **The model's source fit can fail** (R at its bound, or deviance per degree of freedom above 100: ``ScatterShape.
  ok``). The study then held the replica; here the model is held anyway (a fit never refuses) and the point is
  flagged. In those scans rung 4 and the model with the replica's rate law agreed (both about 28 % below the
  replica).
- **The rate law is the detector's**: the study's table came from one seven-element SDD with an Xspress3X, from the
  differences between the scans' own spectra. No table is shipped here: that table is private, and whether to ship
  one is the owner's call, asked on LSS_Reader2 #632; until then a user's law is built from their own scans.
- **The Si escape**: ``fit_elements`` strips the escapes at Reed's fraction before this runs (``strip_escapes``),
  and the model's escape multiple then fits what is left (LSS_Reader2 #548 found Reed's fraction 1.3 to 1.6 times
  low). Since #548 part 2, Fit lines strips an energy scan across an edge at the scan's own factor on Reed's
  fraction, fitted below the edge (``ElementsOptions.escape_scale``), so less is left. The study checked the
  stripped path on synthetic scans only, where the generator draws the escape at exactly Reed's fraction.
- **A series with no point below the edge** (a fixed beam, or no edge given) takes the shape from its own points,
  above the line (on a moving beam, from the points of one beam only), and holds the escape there: the shape's low
  side under the line is then the model's extrapolation. Tested on synthetic scans (``tests/test_scatter.py``), not
  on real ones.
- **The held scatter's own error is not in the line's error**: it is held as a fixed term. On the synthetic scans,
  where the model is right, the pull SD with it held was 1.1 to 1.2 (``docs/studies/scatter_ladder/``); a wrong model's
  error (the caveats above) has no error bar at all.
"""
import json
import math
import os
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares, minimize_scalar, nnls
from scipy.special import erf, erfc, erfcx, ndtr

from ._deps import parallel_map

ME_C2_KEV = 510.99895                 # electron rest energy (CODATA 2018)
ALPHA_INV = 137.035999                # 1/alpha: p_z in atomic units from units of mc
SI_KA_KEV = 1.740                     # Si Kalpha (X-ray Data Booklet Table 1-2: Kalpha1 1.73998)
SI_K_EDGE_KEV = 1.8389
EPS_SI_KEV = 0.00365                  # energy per electron-hole pair in Si (keV)
FANO_SI = 0.115
KB_KA = 0.15                          # the K lines' Kbeta / Kalpha in the model and the sizing (as F90)
GAUSS_BAND_SIGMA = 10.0               # Gaussian bins are made within this many sigma of their centre (synthetic/mca.py)

# Water's electron shells (synthetic/mca.py, study B): (name, electrons, orbital, Z_eff, binding keV)
WATER_SHELLS = (
    ('O 1s', 2, '1s', 7.658, 0.543),
    ('O 2s', 2, '2s', 2 * 2.246, 0.032),
    ('O 2p', 4, '2p', 2 * 2.227, 0.013),
    ('H 1s', 2, '1s', 1.2, 0.016),
)
# candidate K lines (keV): Kalpha (weighted), Kbeta, K edge -- X-ray Data Booklet values (engines/mca_scatter.py)
KLINES = {
    'Ar': (2.957, 3.190, 3.206), 'K': (3.313, 3.590, 3.608), 'Ca': (3.691, 4.013, 4.038),
    'Ti': (4.509, 4.932, 4.966), 'Cr': (5.411, 5.947, 5.989), 'Mn': (5.895, 6.490, 6.539),
    'Fe': (6.400, 7.058, 7.112), 'Co': (6.925, 7.649, 7.709), 'Ni': (7.472, 8.265, 8.333),
    'Cu': (8.041, 8.905, 8.979), 'Zn': (8.631, 9.572, 9.659), 'Ga': (9.243, 10.264, 10.367),
    'Ge': (9.876, 10.982, 11.103), 'As': (10.532, 11.726, 11.867), 'Se': (11.209, 12.496, 12.658),
    'Br': (11.909, 13.291, 13.474), 'Rb': (13.375, 14.961, 15.200), 'Sr': (14.142, 15.836, 16.105),
}
# L lines: Lalpha, Lbeta1, L3 edge (engines/mca_scatter.py)
LLINES = {'Pb': (10.551, 12.614, 13.035), 'Au': (9.713, 11.442, 11.919), 'Hg': (9.989, 11.823, 12.284),
          'W': (8.398, 9.672, 10.207), 'Pt': (9.442, 11.071, 11.564)}

PNAMES = ('logA', 'logR', 'angle', 'core', 'doppler', 'noise', 'escape', 'tail', 'tail_slope', 'shelf',
          'bg0', 'bg1', 'offset', 'rtail', 'rtail_slope')
SHAPE_NAMES = ('logR', 'angle', 'core', 'doppler', 'noise', 'escape', 'tail', 'tail_slope', 'shelf', 'rtail',
               'rtail_slope')
LOGR_BOUND, FIT_BAD = 4.5, 100.0      # the study's test of a failed source fit (s56): R at 90 x A, or dev/dof > 100
SIZE_LO, SIZE_HI, LINE_GAP = 0.5, 0.6, 0.45     # the sizing window: max(E0 - 0.5, line + 0.45) to E0 + 0.6 keV
#                                                 (from E0 - 0.15 where line + 0.45 is above that: #810's C2)
SHIFT_LIM = 0.08                      # the point's shift of the energy scale, within this of the shape's (keV)
_LN2 = math.log(2.0)
_FW2SIG = 1.0 / (2.0 * math.sqrt(2.0 * _LN2))
_S2 = math.sqrt(2.0)
_TRAPZ = getattr(np, 'trapezoid', None) or np.trapz
_K_FANO = 8 * math.log(2) * EPS_SI_KEV * FANO_SI        # the Fano term per keV, as fwhm_kev's product groups it
_SIG_PER_FWHM = 2.0 * math.sqrt(2.0 * math.log(2.0))


# ------------------------------------------------------------------------------------------------ the physics
def fwhm_kev(e_kev, noise):
    """A Si drift detector's FWHM (keV) at ``e_kev`` with electronic noise ``noise`` (keV)."""
    return math.sqrt(noise ** 2 + _K_FANO * max(float(e_kev), 0.0))


def reed_escape(e_kev, omega=0.050, jump=0.90, mu_k=350.0):
    """The Si K escape fraction at ``e_kev`` (Reed and Ware 1972, as synthetic/mca.py); 0 below the Si K edge."""
    if e_kev <= SI_K_EDGE_KEV:
        return 0.0
    mu_e = 33.9 * (10.0 / e_kev) ** 2.75
    a = mu_k / mu_e
    return 0.5 * omega * jump * (1.0 - a * math.log1p(1.0 / a))


def compton_energy(e0, angle_deg):
    """Energy (keV) of a photon of ``e0`` Compton-scattered through ``angle_deg`` by a free electron at rest."""
    return e0 / (1.0 + e0 / ME_C2_KEV * (1.0 - math.cos(math.radians(angle_deg))))


def compton_grid(e0, ec, de):
    """The energies (keV, rising) at which the scatter model sums the Compton photons: every ``de`` keV counted down
    from the beam ``e0`` (``e0`` - ``de``, ``e0`` - 2 ``de``, ...), from ``ec`` - 3 keV up to below min(``ec`` + 1,
    ``e0``), ``ec`` the Compton energy. Anchored at ``e0`` (#780), the points stay put as the angle moves ``ec``, so
    none crosses a water shell's cutoff (``shell_compton``: ``e0`` less its binding) and the model is continuous in
    the angle. Counted from ``ec`` (np.arange, before #780), a point crossing a cutoff switched a whole cell of that
    shell's photons on or off: the deviance jumped by up to 1.4e3 on a real scan, and the shape fit stopped on such a
    step (card s95). Points still enter and leave at the far ends, where the profile is negligible."""
    top, lo = min(ec + 1.0, e0), ec - 3.0
    k_max = int(math.floor((e0 - lo) / de))
    k_min = int(math.floor((e0 - top) / de)) + 1
    return e0 - de * np.arange(k_max, k_min - 1, -1, dtype=float)


def compton_pz(e0, e1, angle_deg):
    """The electron's momentum along the scattering vector (atomic units) for a photon scattered from ``e0`` to
    ``e1`` keV through ``angle_deg`` (the impulse approximation; synthetic/mca.py)."""
    c = math.cos(math.radians(angle_deg))
    e1 = np.asarray(e1, float)
    num = e0 * e1 * (1.0 - c) - ME_C2_KEV * (e0 - e1)
    den = ME_C2_KEV * np.sqrt(e0 ** 2 + e1 ** 2 - 2.0 * e0 * e1 * c)
    return ALPHA_INV * num / den


_PROF = {}


def _profile_table(orbital, z):
    """A hydrogenic orbital's Compton profile J(q) on its grid (synthetic/mca.hydrogenic_profile), cached."""
    k = (orbital, z)
    if k not in _PROF:
        n = {'1s': 1, '2s': 2, '2p': 2}[orbital]
        p0 = z / n
        p = np.linspace(0.0, 40.0 * p0, 20001)
        if orbital == '1s':
            rho = (p ** 2 + p0 ** 2) ** -4
        elif orbital == '2s':
            rho = (p ** 2 - p0 ** 2) ** 2 * (p ** 2 + p0 ** 2) ** -6
        else:
            rho = p ** 2 * (p ** 2 + p0 ** 2) ** -6
        tail = np.cumsum((rho * p)[::-1])[::-1]
        _PROF[k] = (p, tail / _TRAPZ(tail, p) / 2.0)
    return _PROF[k]


def shell_compton(e0, angle_deg, doppler, e1):
    """Water's Compton photons per keV at ``e1`` per free-electron Compton photon: (valence, O 1s), each shell's
    J(p_z) |dp_z/dE| with every momentum width x ``doppler``, cut off below its binding (engines/mca_scatter.py)."""
    e1 = np.asarray(e1, float)
    pz = compton_pz(e0, e1, angle_deg)
    dpz = np.abs(np.gradient(pz, e1))
    total = sum(n for _, n, _, _, _ in WATER_SHELLS)
    val, core = np.zeros_like(e1), np.zeros_like(e1)
    for name, n, orb, z, b in WATER_SHELLS:
        p, j = _profile_table(orb, z)
        jj = np.interp(np.abs(pz / doppler), p, j, right=0.0) / doppler
        w = (n / total) * jj * dpz * (e0 - e1 > b)
        if name == 'O 1s':
            core += 1.0 * w
        else:
            val += w
    return val, core


def _gauss_rows(edges, c, s, f):
    """sum over rows of f x (the Gaussian (c, s) integrated over each bin of ``edges``), each row made only within
    ``GAUSS_BAND_SIGMA`` sigma of its centre (synthetic/mca._gauss_rows); None where the inputs fall outside that."""
    c, s, f = c[:, 0], s[:, 0], f[:, 0]
    if not (np.all(np.isfinite(c)) and np.all(np.isfinite(f)) and np.all(np.isfinite(s)) and np.all(s > 0)
            and np.all(np.diff(edges) > 0)):
        return None
    lo, hi = edges[:-1], edges[1:]
    j0 = np.searchsorted(hi, c - GAUSS_BAND_SIGMA * s, side='left')
    j1 = np.searchsorted(lo, c + GAUSS_BAND_SIGMA * s, side='right')
    out = np.zeros(len(lo))
    w = int(max(np.max(j1 - j0), 0))
    if w == 0:
        return out
    cols = j0[:, None] + np.arange(w)[None, :]
    keep = cols < j1[:, None]
    cols = np.minimum(cols, len(lo) - 1)
    r2s = (math.sqrt(2.0) * s)[:, None]
    # each row's erf at its w + 1 edges once: a bin's upper edge is the next one's lower edge, the same number
    ends = np.minimum(j0[:, None] + np.arange(w + 1)[None, :], len(edges) - 1)
    ef = erf((edges[ends] - c[:, None]) / r2s)
    g = 0.5 * (ef[:, 1:] - ef[:, :-1])
    out += np.bincount(cols[keep], weights=(f[:, None] * g)[keep], minlength=len(lo))
    return out


def _sigmas(e, noise):
    """``fwhm_kev`` at each row's energy, as sigma (a column): the same arithmetic, in one array operation."""
    return np.sqrt(noise ** 2 + _K_FANO * np.maximum(e[:, 0], 0.0))[:, None] / _SIG_PER_FWHM


def _response(edges, e, n, P):
    """The detector's response to ``n`` photons at energies ``e`` on bins ``edges``: {kind: counts per bin}, kinds
    peak, tail, shelf, escape and rtail (synthetic/mca._response and engines/mca_scatter._rtail). ``P``: the
    parameters noise, tail, tail_slope, shelf, escape (x Reed's fraction), rtail, rtail_slope."""
    e = np.atleast_1d(np.asarray(e, float))[:, None]
    n = np.atleast_1d(np.asarray(n, float))[:, None]
    lo, hi = edges[None, :-1], edges[None, 1:]
    mid, width = 0.5 * (lo + hi), hi - lo
    sig = _sigmas(e, P['noise'])
    esc = np.array([P['escape'] * reed_escape(v) for v in e[:, 0]])[:, None]
    p_peak = np.clip(1.0 - P['tail'] - P['shelf'] - esc, 0.0, 1.0)
    r2 = math.sqrt(2.0)
    out = {k: np.zeros(len(edges) - 1) for k in ('peak', 'tail', 'shelf', 'escape')}

    def gauss_sum(c, s, f):
        g = _gauss_rows(edges, c, s, f)
        if g is None:
            g = np.sum(f * 0.5 * (erf((hi - c) / (r2 * s)) - erf((lo - c) / (r2 * s))), axis=0)
        return g
    out['peak'] += gauss_sum(e, sig, n * p_peak)
    # The rows x bins arrays below are the cost of the scatter's fits (the Compton part has 300 to 400 rows): each is
    # made once and worked on in place. Every number is the one the plain expressions give (the same operations in
    # the same order: (e - mid) / s is -((mid - e) / s) exactly, and x * y is y * x), so the fits are unchanged.
    d = mid - e
    q = d / sig if (P['tail'] > 0 or P['rtail'] > 0) else None
    if P['tail'] > 0:
        b = P['tail_slope']
        z = q + sig / b
        z /= r2                                       # ((mid - e) / sig + sig / b) / r2
        a = d / b
        a += sig ** 2 / (2 * b ** 2)                  # (mid - e) / b + sig^2 / (2 b^2)
        t = _exp_erfc(z, a)
        t *= n * P['tail']
        t /= 2 * b
        t *= width
        out['tail'] += np.sum(t, axis=0)
    if P['shelf'] > 0:
        sh = d / (r2 * sig)
        sh = erfc(sh, out=sh)
        sh /= 2.0 * e
        if not np.all(mid > 0):
            sh = np.where(mid > 0, sh, 0.0)
        sh *= n * P['shelf']
        sh *= width
        out['shelf'] += np.sum(sh, axis=0)
    if np.any(esc > 0):
        ee = e - SI_KA_KEV
        out['escape'] += gauss_sum(ee, _sigmas(ee, P['noise']), n * esc)
    if P['rtail'] > 0:
        b = P['rtail_slope']
        z = np.subtract(sig / b, q)
        z /= r2                                       # ((e - mid) / sig + sig / b) / r2
        a = d / b
        a = np.subtract(sig ** 2 / (2 * b ** 2), a, out=a)      # (e - mid) / b + sig^2 / (2 b^2)
        t = _exp_erfc(z, a)
        t *= n * P['rtail']
        t /= 2 * b
        t *= width
        out['rtail'] = np.sum(t, axis=0)
        out['peak'] = out['peak'] * (1.0 - P['rtail'])
    return out


def _exp_erfc(z, a):
    """exp(a) erfc(z) per element, each side in its stable form: exp(a - z^2) erfcx(z) where z > 0, else
    exp(min(a, 700)) erfc(z) (the tails of ``_response``)."""
    with np.errstate(over='ignore', invalid='ignore'):
        pos = z > 0
        ex = np.exp(np.where(pos, a - z ** 2, np.minimum(a, 700)))
        sp = np.empty_like(z)
        sp[pos] = erfcx(z[pos])
        neg = ~pos
        sp[neg] = erfc(z[neg])
        ex *= sp
    return ex


def _edges_of(x):
    """Bin edges halfway between the channels, the end ones as far out as their neighbours."""
    x = np.asarray(x, float)
    if len(x) < 2:
        raise ValueError('a spectrum of fewer than 2 channels')
    m = 0.5 * (x[1:] + x[:-1])
    return np.concatenate([[x[0] - (m[0] - x[0])], m, [x[-1] + (x[-1] - m[-1])]])


def candidate_lines(e0, lo_kev, hi_kev):
    """The K and L lines of ``KLINES`` and ``LLINES`` whose edge is below ``e0`` and whose Kalpha, Kbeta (or the
    Kalpha's Si escape) or Lalpha, Lbeta fall within lo_kev to hi_kev: [(name, first keV, second keV)], L lines
    named with an 'L'."""
    out = []
    for el, (ka, kb, edge) in KLINES.items():
        if edge < e0 and ((lo_kev < ka < hi_kev) or (lo_kev < kb < hi_kev) or (lo_kev < ka - SI_KA_KEV < hi_kev)):
            out.append((el, ka, kb))
    for el, (la, lb, edge) in LLINES.items():
        if edge < e0 and ((lo_kev < la < hi_kev) or (lo_kev < lb < hi_kev)):
            out.append((el + 'L', la, lb))
    return out


class _Scatter:
    """F90's scatter model (``fitstudies.mca_scatter.ScatterModel``) on the channels of ``x`` within
    e0 - lo to e0 + hi keV, the bins halfway between the channels. ``fix``: parameters held (name: value)."""

    def __init__(self, x, counts, e0, lo=2.4, hi=0.6, lines=None, de=0.01, fix=None):
        x = np.asarray(x, float)
        self.e0 = float(e0)
        self.sel = np.where((x > self.e0 - lo) & (x < self.e0 + hi))[0]
        if len(self.sel) < 10:
            raise ValueError('fewer than 10 channels between E0 - %.2f and E0 + %.2f keV' % (lo, hi))
        self.x = x[self.sel]
        self.n = np.asarray(counts, float)[self.sel]
        self.de = de
        self.edges0 = _edges_of(x)[self.sel[0]:self.sel[-1] + 2]
        reg_lo, reg_hi = self.e0 - lo - 0.2, self.e0 + hi + 0.2
        self.lines = candidate_lines(self.e0, reg_lo, reg_hi) if lines is None else list(lines)
        self.fix = {'bg1': 0.0}
        self.fix.update(fix or {})
        self.names = list(PNAMES) + ['line_' + c[0] for c in self.lines]

    def parts(self, p):
        P = dict(zip(self.names, p))
        P.update(self.fix)
        edges = self.edges0 + P['offset']
        out = {}
        out['elastic'] = _response(edges, [self.e0], [math.exp(P['logA'])], P)
        e1 = compton_grid(self.e0, compton_energy(self.e0, P['angle']), self.de)
        val, core = shell_compton(self.e0, P['angle'], P['doppler'], e1)
        nc = math.exp(P['logA']) * math.exp(P['logR'])
        out['compton'] = _response(edges, e1, nc * (val + P['core'] * core) * self.de, P)
        for (el, ka, kb) in self.lines:
            amp = P['line_' + el]
            if amp > 0:
                out['line ' + el] = _response(edges, [ka, kb], [amp, amp * KB_KA], P)
        mid = 0.5 * (edges[:-1] + edges[1:])
        out['background'] = {'flat': np.clip(P['bg0'] + P['bg1'] * (mid - self.e0), 0, None)}
        return out

    def mu(self, p):
        tot = np.zeros(len(self.x))
        for d in self.parts(p).values():
            for v in d.values():
                tot += v
        return np.maximum(tot, 1e-9)

    def resid(self, p):
        return _devres(self.n, self.mu(p))

    def dmu(self, p):
        """The model's total before its floor at 1e-9, and its derivative with respect to every parameter it is
        linear in or a plain exponential of (#641, the task on the scatter fit's Jacobian): (total, {name: column}).
        The names are the sizes logA and logR, each line's amplitude, the Compton core's weight, the escape, tail,
        shelf and high-tail fractions, and bg0 and bg1; ``JAC_BY_STEPS`` lists the rest (stepped in ``fit``).

        Each part's photons are spread by ``_unit_rows``: the unit responses of each kind, before their fractions.
        A column is then a sum over rows of the part's photons times a row's derivative, so a fraction at 0 needs no
        division by it. A line at amplitude 0 (its lower bound, drawn as absent) takes the derivative from above,
        and so does the flat background at 0 and a peak share at the edge of its clip."""
        P = dict(zip(self.names, p))
        P.update(self.fix)
        edges = self.edges0 + P['offset']
        rt = P['rtail']
        nb = len(self.x)
        tot = np.zeros(nb)
        acc = {k: np.zeros(nb) for k in ('tail', 'shelf', 'escape', 'rtail')}

        def rows(e):
            G, T, Sh, X, Rt, pk, inside, reed = _unit_rows(edges, e, P)
            g = ((1.0 - rt) * inside) * G
            U = ((1.0 - rt) * pk) * G + P['tail'] * T + P['shelf'] * Sh + (P['escape'] * reed) * X + rt * Rt
            return U, {'tail': T - g, 'shelf': Sh - g, 'escape': reed * (X - g), 'rtail': Rt - pk * G}

        def add(n, dU):
            for k in acc:
                acc[k] += n @ dU[k]
        cols = {}
        A = math.exp(P['logA'])
        U, dU = rows([self.e0])
        el = A * U[0]
        add(np.array([A]), dU)
        e1 = compton_grid(self.e0, compton_energy(self.e0, P['angle']), self.de)
        val, core = shell_compton(self.e0, P['angle'], P['doppler'], e1)
        nc = A * math.exp(P['logR'])
        U, dU = rows(e1)
        n = nc * (val + P['core'] * core) * self.de
        co = n @ U
        add(n, dU)
        cols['core'] = (nc * core * self.de) @ U
        cols['logA'] = el + co
        cols['logR'] = co.copy()
        tot += el
        tot += co
        unit = np.array([1.0, KB_KA])
        for (name, ka, kb) in self.lines:
            U, dU = rows([ka, kb])
            col = unit @ U
            cols['line_' + name] = col
            amp = P['line_' + name]
            if amp > 0:
                tot += amp * col
                add(amp * unit, dU)
        mid = 0.5 * (edges[:-1] + edges[1:])
        flat = P['bg0'] + P['bg1'] * (mid - self.e0)
        tot += np.clip(flat, 0, None)
        on = (flat >= 0).astype(float)
        cols['bg0'] = on
        cols['bg1'] = on * (mid - self.e0)
        cols.update(acc)
        return tot, cols

    def start(self):
        n, e = self.n, self.x
        top = (e > self.e0 - 0.15) & (e < self.e0 + 0.15)
        A = max(n[top].sum(), 10.0)
        bg = max(np.percentile(n, 10), 0.1)
        p = [math.log(A), math.log(1.0), 95.0, 1.0, 1.0, 0.12, 1.0, 0.01, 0.15, 2e-3, bg, 0.0, 0.0, 0.01, 0.1]
        p += [10.0] * len(self.lines)
        lo = [math.log(A) - 6, math.log(0.01), 30.0, 0.0, 0.3, 0.03, 0.0, 0.0, 0.02, 0.0, 0.0, -1e5, -0.15, 0.0, 0.01]
        hi = [math.log(A) + 6, math.log(100.0), 175.0, 5.0, 3.0, 0.5, 20.0, 0.3, 1.5, 0.05, 1e6, 1e5, 0.15, 0.3, 1.0]
        lo += [0.0] * len(self.lines)
        hi += [1e12] * len(self.lines)
        return np.array(p, float), np.array(lo, float), np.array(hi, float)

    def fit(self, p0=None, angles=(70.0, 95.0, 120.0)):
        """Poisson maximum likelihood from each starting angle, the best kept: (p, errors, deviance, dof). The
        Jacobian is in closed form where the model is linear or exponential in a parameter (``dmu``), and stepped for
        ``JAC_BY_STEPS`` (LSS_Reader2 #641: about 2.5 times fewer model evaluations than stepping every parameter;
        the numbers moved far inside their errors, ``docs/OUTPUT_DECISIONS.md``)."""
        p, lo, hi = self.start()
        if p0 is not None:
            p = np.clip(p0, lo, hi)
        for k, v in self.fix.items():
            if k in self.names:
                p[self.names.index(k)] = v
        free = [i for i, k in enumerate(self.names) if k not in self.fix]
        pf = p.copy()
        ia = self.names.index('angle')
        lo_f, hi_f = lo[free], hi[free]

        def one(angle0):
            last = {}           # this start's last residuals, for its Jacobian's steps (each start on its own thread)

            def r(xv):
                q = pf.copy()
                q[free] = xv
                out = self.resid(q)
                last['x'], last['r'] = np.array(xv, float), out
                return out

            def jac(xv):
                return self._jacobian(np.asarray(xv, float), pf, free, lo_f, hi_f, last)
            x0 = p[free].copy()
            if 'angle' not in self.fix:
                x0[free.index(ia)] = angle0
            return least_squares(r, x0, jac=jac, bounds=(lo_f, hi_f), x_scale='jac', max_nfev=400)
        # the starts run side by side on threads (each its own fit, the same numbers), the best taken in start order
        best = None
        for sol in parallel_map(one, angles if 'angle' not in self.fix else (p[ia],)):
            if best is None or sol.cost < best.cost:
                best = sol
        pf[free] = best.x
        try:
            err = np.sqrt(np.clip(np.diag(np.linalg.pinv(best.jac.T @ best.jac)), 0, None))
        except np.linalg.LinAlgError:
            err = np.full(len(free), np.nan)
        perr = np.full(len(pf), np.nan)
        perr[free] = err
        dev = float(np.sum(self.resid(pf) ** 2))
        return pf, perr, dev, len(self.n) - len(free)

    def _jacobian(self, xv, pf, free, lo_f, hi_f, last):
        """The deviance residuals' Jacobian at the free parameters ``xv`` (#641): the closed-form columns of ``dmu``
        through d(residual)/d(mu), and a forward step for each of ``JAC_BY_STEPS``, as scipy's '2-point' steps them
        (sqrt(eps) x max(1, |x|), turned back inside a bound). ``last``: the residuals ``least_squares`` asked for
        last, used where they were taken at ``xv``."""
        q = pf.copy()
        q[free] = xv
        if 'x' in last and np.array_equal(last['x'], xv):
            r0 = last['r']
        else:
            r0 = self.resid(q)
        tot, cols = self.dmu(q)
        dr = _ddevres(self.n, tot)
        J = np.empty((len(self.n), len(free)))
        for j, i in enumerate(free):
            name = self.names[i]
            if name in cols:
                J[:, j] = dr * cols[name]
                continue
            x0 = xv[j]
            h = _STEP * (1.0 if x0 >= 0 else -1.0) * max(1.0, abs(x0))
            if not lo_f[j] <= x0 + h <= hi_f[j]:
                h = -h
            qq = q.copy()
            qq[i] = x0 + h
            J[:, j] = (self.resid(qq) - r0) / (qq[i] - x0)
        return J


JAC_BY_STEPS = ('angle', 'doppler', 'noise', 'tail_slope', 'offset', 'rtail_slope')   # #641: not in closed form
_STEP = float(np.finfo(float).eps ** 0.5)          # scipy's '2-point' relative step


def _unit_rows(edges, e, P):
    """The detector's unit responses to one photon at each energy of ``e`` on bins ``edges`` (#641), each kind
    before its fraction, rows x bins: (G the photopeak's Gaussian, T the low tail, S the shelf, X the escape peak's
    Gaussian, R the high tail, the rows' peak share before the high tail, where that share lies inside its clip, and
    each row's Reed's fraction). The expressions of ``_response``, whose sum over kinds with their fractions they
    give, made dense (every bin of every row) for ``_Scatter.dmu``."""
    e = np.atleast_1d(np.asarray(e, float))[:, None]
    lo, hi = edges[None, :-1], edges[None, 1:]
    mid, width = 0.5 * (lo + hi), hi - lo
    sig = _sigmas(e, P['noise'])
    reed = np.array([reed_escape(v) for v in e[:, 0]])[:, None]
    share = 1.0 - P['tail'] - P['shelf'] - P['escape'] * reed
    p_peak = np.clip(share, 0.0, 1.0)
    inside = ((share > 0.0) & (share < 1.0)).astype(float)
    r2 = math.sqrt(2.0)
    G = 0.5 * np.diff(erf((edges[None, :] - e) / (r2 * sig)), axis=1)
    ee = e - SI_KA_KEV
    X = 0.5 * np.diff(erf((edges[None, :] - ee) / (r2 * _sigmas(ee, P['noise']))), axis=1)
    d = mid - e
    q = d / sig
    b = P['tail_slope']
    T = _exp_erfc((q + sig / b) / r2, d / b + sig ** 2 / (2 * b ** 2)) / (2 * b) * width
    S = erfc(d / (r2 * sig)) / (2.0 * e) * width
    if not np.all(mid > 0):
        S = np.where(mid > 0, S, 0.0)
    b = P['rtail_slope']
    R = _exp_erfc((sig / b - q) / r2, sig ** 2 / (2 * b ** 2) - d / b) / (2 * b) * width
    return G, T, S, X, R, p_peak, inside, reed


def _devres(y, mu):
    """Deviance residuals of counts ``y`` against ``mu`` (Poisson)."""
    mu = np.maximum(mu, 1e-9)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = np.where(y > 0, y * np.log(np.maximum(y, 1e-300) / mu), 0.0)
    return np.sign(y - mu) * np.sqrt(np.maximum(2 * (mu - y + t), 0))


def _ddevres(y, tot):
    """d(``_devres``)/d(model) for counts ``y`` at the model's total ``tot`` before its floor (#641): 0 where the
    floor at 1e-9 holds; else -(1 - y/mu) sign(mu - y) / sqrt(D) with D the unit deviance, which near y = mu is
    -(1 + (y/mu - 1)/6) / sqrt(mu) to second order (used within 1e-3, where D loses its digits)."""
    mu = np.maximum(tot, 1e-9)
    u = y / mu
    with np.errstate(divide='ignore', invalid='ignore'):
        t = np.where(y > 0, y * np.log(np.maximum(y, 1e-300) / mu), 0.0)
        D = np.maximum(2 * (mu - y + t), 0)
        full = -np.abs(1.0 - u) / np.sqrt(D)
    near = -(1.0 + (u - 1.0) / 6.0) / np.sqrt(mu)
    out = np.where(np.abs(u - 1.0) < 1e-3, near, full)
    return np.where(tot > 1e-9, out, 0.0)


# ------------------------------------------------------------------------------------------------ the shape
@dataclass
class ScatterShape:
    """The scatter's shape from a fit where there is no line (module docs, 1). ``params``: every model parameter
    (``PNAMES`` and the other lines' sizes); ``errors``: their errors, scaled by sqrt(deviance / dof) where that
    exceeds 1; ``ok``: the study's test of a usable source fit (R below its bound, deviance / dof <= 100);
    ``words``: what to flag."""
    e0: float
    params: dict
    errors: dict
    dev: float
    dof: int
    lines: tuple = ()
    ok: bool = True
    words: list = field(default_factory=list)

    @property
    def shift(self):
        """Where the scatter appears on the spectrum's energy scale relative to E0 (keV): minus the fitted offset."""
        return -float(self.params['offset'])


def fit_scatter_shape(x, counts, e0, lo=2.4, hi=0.6, offset=None, angle0=None, lines=None, start=None, escape=None):
    """Fit the scatter model to ``counts`` on energies ``x`` (keV) at beam energy ``e0`` over e0 - lo to e0 + hi
    (module docs, 1). ``offset``: hold the calibration's offset there (keV; None: free within +-0.15); ``escape``:
    hold the Si escape's multiple of Reed's fraction there (None: free, 0 to 20; hold it when the escape peaks,
    near e0 - 1.74 keV, lie below the window, where nothing else sets it);
    ``angle0``: one start at this scattering angle (None: three, at 70, 95 and 120 degrees); ``lines``: the other
    lines, [(name, keV, keV)] (None: ``candidate_lines``); ``start``: a ``ScatterShape`` (another spectrum's, of the
    same detector) whose shape parameters and angle start a single fit, the sizes started from these counts.
    Returns a ``ScatterShape``."""
    fix = {} if offset is None else {'offset': float(offset)}
    if escape is not None:
        fix['escape'] = float(escape)
    sm = _Scatter(x, counts, e0, lo=lo, hi=hi, lines=lines, fix=fix)
    p0 = None
    angles = (70.0, 95.0, 120.0) if angle0 is None else (float(angle0),)
    if start is not None:
        p0, _, _ = sm.start()
        for q in SHAPE_NAMES + ('offset',):
            p0[sm.names.index(q)] = float(start.params[q])
        angles = (float(start.params['angle']) if angle0 is None else float(angle0),)
    p, perr, dev, dof = sm.fit(p0, angles=angles)
    perr = perr * math.sqrt(max(1.0, dev / max(dof, 1)))
    P = dict(zip(sm.names, (float(v) for v in p)))
    E = dict(zip(sm.names, (float(v) for v in perr)))
    words = []
    if P['logR'] >= LOGR_BOUND:
        words.append('scatter shape: the Compton/elastic ratio at its bound (R %.0f): the source fit failed' %
                     math.exp(P['logR']))
    if dev / max(dof, 1) > FIT_BAD:
        words.append('scatter shape: deviance/dof %.0f above %.0f: the source fit failed' % (dev / max(dof, 1),
                                                                                            FIT_BAD))
    ok = not words
    # a shape parameter at a bound (a lower bound of 0, a part absent, is not one; nor a decay length of an absent
    # tail): flagged, not failed
    _, lo_b, hi_b = sm.start()
    for q in SHAPE_NAMES:
        if q == 'logR' or q not in sm.names or q in sm.fix:
            continue
        if (q == 'tail_slope' and P['tail'] < 1e-6) or (q == 'rtail_slope' and P['rtail'] < 1e-6):
            continue
        i = sm.names.index(q)
        tol = 1e-3 * max(hi_b[i] - lo_b[i], 1e-12)
        if P[q] >= hi_b[i] - tol or (lo_b[i] != 0.0 and P[q] <= lo_b[i] + tol):
            words.append('scatter shape: %s at its bound (%.3g)' % (q, P[q]))
    return ScatterShape(float(e0), P, E, dev, int(dof), tuple(c[0] for c in sm.lines), ok, words)


def _clamped(shape):
    """The shape's parameters within the model's bounds (as the study's prediction drew them)."""
    P = {q: float(shape.params[q]) for q in SHAPE_NAMES}
    P['angle'] = min(max(P['angle'], 30.0), 175.0)
    for q in ('core', 'doppler', 'escape', 'tail', 'shelf', 'rtail'):
        P[q] = max(P[q], 0.0)
    P['doppler'] = max(P['doppler'], 1e-3)
    P['noise'] = max(P['noise'], 0.03)
    P['tail_slope'] = max(P['tail_slope'], 0.02)
    P['rtail_slope'] = max(P['rtail_slope'], 0.01)
    P['rtail'] = min(P['rtail'], 0.3)
    return P


def scatter_parts(x, e0, shape, shift=None, lo=2.4, hi=0.605):
    """The shape at beam energy ``e0``, each part of unit size (A = 1), on the channels of ``x`` within e0 - lo to
    e0 + hi (zero elsewhere), the scatter moved to ``e0 + shift`` on the spectrum's scale (None: the shape's own
    shift): (elastic, compton) per channel (module docs, 2)."""
    x = np.asarray(x, float)
    P = _clamped(shape)
    P.update(logA=0.0, bg0=0.0, bg1=0.0, offset=-(shape.shift if shift is None else float(shift)))
    sm = _Scatter(x, np.zeros(len(x)), e0, lo=lo, hi=hi, lines=[], fix=P)
    p = np.array([P[nm] for nm in sm.names])
    parts = sm.parts(p)
    fe, fc = np.zeros(len(x)), np.zeros(len(x))
    fe[sm.sel] = sum(parts['elastic'].values())
    fc[sm.sel] = sum(parts['compton'].values())
    return fe, fc


def below_edge_sum(spectra, beams, edge_kev, margin=0.03):
    """The points below the edge, added: ``spectra`` [(x, counts) per point, or None], ``beams`` their beam energies
    (keV). The points with a beam below ``edge_kev - margin`` are moved to their mean beam energy (cumulative-count
    interpolation, as ``engines/mca_scatter.rebin_shift``) on the first one's channels and added. Returns
    (x, counts, e0, number of points), or None when no point is below."""
    keep = [k for k, (s, b) in enumerate(zip(spectra, beams))
            if s is not None and b is not None and np.isfinite(b) and b < edge_kev - margin]
    if not keep:
        return None
    e0 = float(np.mean([beams[k] for k in keep]))
    x = np.asarray(spectra[keep[0]][0], float)
    y = np.zeros(len(x))
    for k in keep:
        xs, ys = np.asarray(spectra[k][0], float), np.asarray(spectra[k][1], float)
        y += _regrid(ys, xs, x, e0 - float(beams[k]))
    return x, y, e0, len(keep)


def _regrid(T, xs, x, dk):
    """Counts on the channels ``xs`` moved up by ``dk`` keV onto the channels ``x`` (cumulative-count
    interpolation; zero where ``xs`` has no channels)."""
    es, ed = _edges_of(xs), _edges_of(x)
    cum = np.concatenate([[0.0], np.cumsum(T)])
    return np.diff(np.interp(ed - dk, es, cum, left=0.0, right=cum[-1]))


# ------------------------------------------------------------------------------------------------ the count rate
def rate_kernel(th, step=0.01, half=0.8):
    """The count rate's blur on a grid of ``step`` keV out to +-``half``: a Gaussian with exponential tails above and
    below, shifted, every piece integrated over each channel (sum 1). ``th``: (shift keV, ln sigma, logit of the
    high tail's share, ln its decay length, logit of the low tail's share, ln its decay length)."""
    m = int(round(half / step))
    keps = np.arange(-m, m + 1) * step
    mu, ls, fp, lp, fm, lm = (float(v) for v in th)
    s = math.exp(ls)
    fp, fm = 1 / (1 + math.exp(-fp)), 1 / (1 + math.exp(-fm))
    if fp + fm > 1.0:                   # the tails' shares past 1 (a law may give each up to 0.9): scaled to 1
        fp, fm = fp / (fp + fm), fm / (fp + fm)
    lo, hi = keps - step / 2, keps + step / 2
    gk = ndtr((hi - mu) / s) - ndtr((lo - mu) / s)
    gk /= max(gk.sum(), 1e-30)
    g0 = ndtr(hi / s) - ndtr(lo / s)
    lp, lm = math.exp(lp), math.exp(lm)
    a = np.maximum(lo, mu)
    xp = np.where(hi > a, lp * (np.exp(-(a - mu) / lp) - np.exp(-(hi - mu) / lp)), 0.0)
    b = np.minimum(hi, mu)
    xm = np.where(b > lo, lm * (np.exp((b - mu) / lm) - np.exp((lo - mu) / lm)), 0.0)
    ep = np.convolve(xp, g0, 'same')
    em = np.convolve(xm, g0, 'same')
    ep /= max(ep.sum(), 1e-30)
    em /= max(em.sum(), 1e-30)
    return max(1 - fp - fm, 0.0) * gk + fp * ep + fm * em


@dataclass
class RateLaw:
    """The scatter's count-rate law (module docs, 5): at each rate added ``dr`` (Mcps, increasing) the kernel's
    shift (keV), Gaussian sigma (keV), the high and low tails' shares and decay lengths (keV). Interpolated in the
    rate added; below the first row the shift, the sigma and both shares fall in proportion to it, to no blur at
    none (the study's anchored law)."""
    dr: tuple
    shift: tuple
    sigma: tuple
    fhigh: tuple
    lhigh: tuple
    flow: tuple
    llow: tuple

    def th(self, dr):
        xs = np.asarray(self.dr, float)
        v = {q: float(np.interp(max(float(dr), 0.0), xs, np.asarray(getattr(self, q), float)))
             for q in ('shift', 'sigma', 'fhigh', 'lhigh', 'flow', 'llow')}
        if dr < xs[0]:
            f = max(float(dr), 0.0) / xs[0]
            for q in ('shift', 'sigma', 'fhigh', 'flow'):
                v[q] *= f

        def logit(f):
            f = min(max(f, 1e-4), 0.9)
            return math.log(f / (1 - f))
        return np.array([v['shift'], math.log(max(v['sigma'], 0.002)), logit(v['fhigh']), math.log(v['lhigh']),
                         logit(v['flow']), math.log(v['llow'])])

    def kernel(self, dr, step=0.01):
        """The blur at a rate added ``dr`` (Mcps) on channels of ``step`` keV; None at no rate added."""
        return None if dr <= 0 else rate_kernel(self.th(dr), step=step)

    def to_json(self, note=''):
        """The law as JSON (``RATE_LAW_KIND``, version 1, its rows and a ``note``), for a preset's law file."""
        d = {'kind': RATE_LAW_KIND, 'version': 1, 'note': str(note)}
        d.update({q: [float(v) for v in getattr(self, q)] for q in _LAW_FIELDS})
        return json.dumps(d, indent=1)

    @classmethod
    def from_json(cls, text):
        """The law in ``text`` (``to_json``'s form, or a dict of it). Raises ValueError naming what is wrong: a kind
        or version not this one's, a row missing, not a flat list of numbers (no strings, booleans or nested lists) or
        not finite, the rows of unequal length, ``dr`` not increasing from above 0, a shift beyond ``LAW_MAX_SHIFT``
        (the kernel spans only ``rate_kernel``'s +-0.8 keV), a sigma below ``LAW_MIN_SIGMA`` or a decay length not
        above 0, a share outside 0 to ``LAW_MAX_SHARE`` (the values ``th`` would otherwise clamp without a word). A
        number too large for a float and JSON nested too deep to read are ValueErrors too, so that a bad file never
        stops the import of the shipped table or a fit."""
        try:
            d = json.loads(text) if isinstance(text, (str, bytes)) else text
        except RecursionError:
            raise ValueError('a rate law nested too deep to read') from None
        if not isinstance(d, dict):
            raise ValueError('a rate law is a JSON object')
        if d.get('kind', RATE_LAW_KIND) != RATE_LAW_KIND:
            raise ValueError('kind %r: not a %s' % (d.get('kind'), RATE_LAW_KIND))
        if d.get('version', 1) != 1:
            raise ValueError('version %r: this fitcore reads version 1' % (d.get('version'),))
        rows = {}
        for q in _LAW_FIELDS:
            v = d.get(q)
            if v is None or (isinstance(v, (list, tuple)) and not len(v)):
                raise ValueError('%s: missing, empty or not finite' % q)
            if not isinstance(v, (list, tuple)) or not all(isinstance(t, (int, float)) and not isinstance(t, bool)
                                                           for t in v):
                raise ValueError('%s: not a list of numbers' % q)
            try:
                a = np.asarray(v, float)
            except OverflowError:
                raise ValueError('%s: missing, empty or not finite' % q) from None
            if not np.all(np.isfinite(a)):
                raise ValueError('%s: missing, empty or not finite' % q)
            rows[q] = a
        n = len(rows['dr'])
        if any(len(a) != n for a in rows.values()):
            raise ValueError('the rows differ in length: %s' % ', '.join('%s %d' % (q, len(a)) for q, a in rows.items()))
        if rows['dr'][0] <= 0 or np.any(np.diff(rows['dr']) <= 0):
            raise ValueError('dr: increasing, from above 0 (Mcps added)')
        if np.any(np.abs(rows['shift']) > LAW_MAX_SHIFT):
            raise ValueError('shift: within %g keV of 0 (the kernel spans +-0.8 keV)' % LAW_MAX_SHIFT)
        if np.any(rows['sigma'] < LAW_MIN_SIGMA):
            raise ValueError('sigma: above 0 (keV), at least %g' % LAW_MIN_SIGMA)
        for q in ('lhigh', 'llow'):
            if np.any(rows[q] <= 0):
                raise ValueError('%s: above 0 (keV)' % q)
        for q in ('fhigh', 'flow'):
            if np.any((rows[q] < 0) | (rows[q] > LAW_MAX_SHARE)):
                raise ValueError('%s: a share, 0 to %g' % (q, LAW_MAX_SHARE))
        return cls(**{q: tuple(float(v) for v in a) for q, a in rows.items()})


RATE_LAW_KIND = 'xrf-fitbench scatter.RateLaw'
# a law file's limits (RateLaw.from_json): the kernel spans +-0.8 keV, so its core must sit well inside; th clamps a
# sigma below 0.002 keV and a share above 0.9, so a file asking for either is refused rather than changed unsaid
LAW_MAX_SHIFT = 0.5
LAW_MIN_SIGMA = 0.002
LAW_MAX_SHARE = 0.9
_LAW_FIELDS = ('dr', 'shift', 'sigma', 'fhigh', 'lhigh', 'flow', 'llow')
RATE_LAWS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'rate_laws.json')


def _rate_law_table():
    """``data/rate_laws.json`` as a dict; {} where the file is absent. A byte-order mark is read past (an editor's
    'UTF-8 with BOM'); JSON nested too deep to read is a ValueError."""
    if not os.path.exists(RATE_LAWS_FILE):
        return {}
    with open(RATE_LAWS_FILE, encoding='utf-8-sig') as fh:
        try:
            return json.load(fh)
        except RecursionError:
            raise ValueError('%s: nested too deep to read' % RATE_LAWS_FILE) from None


def shipped_rate_laws():
    """The detectors' count-rate laws shipped in ``data/rate_laws.json`` ({detector: ``RateLaw``}; LSS_Reader2 #636's
    detector choice); {} where the file is absent. Shipped since LSS_Reader2 #630: the 15-ID-C seven-element
    detector's law fitted below the edge (the default, rule B's law) and its law fitted on the model above the edge
    (rule B's before #630); each law's ``note`` says how it was derived and over what rates. A law the file holds
    that ``RateLaw.from_json`` refuses raises, naming the detector: a shipped table must be right."""
    out = {}
    for name, d in (_rate_law_table().get('detectors') or {}).items():
        try:
            out[str(name)] = RateLaw.from_json(d)
        except ValueError as ex:
            raise ValueError('%s, detector %r: %s' % (RATE_LAWS_FILE, name, ex)) from None
    return out


def shipped_default_detector():
    """The detector whose shipped law built-in preset tail-scatter-rate names: the table's ``default`` where it is
    one of ``shipped_rate_laws``, else None (no table, or a default the table does not hold)."""
    name = _rate_law_table().get('default')
    return name if isinstance(name, str) and name in shipped_rate_laws() else None


def rate_law_of(detector):
    """The shipped count-rate law of ``detector`` (``shipped_rate_laws``); KeyError naming those shipped."""
    laws = shipped_rate_laws()
    if detector not in laws:
        raise KeyError('no shipped rate law for %r (shipped: %s)' % (detector, ', '.join(sorted(laws)) or 'none'))
    return laws[detector]


# ------------------------------------------------------------------------------------------------ the sizing
def target_fit(y, cols):
    """Poisson fit of y = sum c_j cols_j with every c_j >= 0, by reweighted NNLS: (mu, coefficients, deviance,
    number of nonzero coefficients)."""
    Mx = np.array(cols, float).T
    scale = np.maximum(Mx.max(0), 1e-30)
    Mx = Mx / scale
    w = 1.0 / np.maximum(y, 1.0)
    c = np.zeros(Mx.shape[1])
    mu = np.maximum(Mx @ c, 1e-9)
    for _ in range(12):
        sw = np.sqrt(w)
        c, _ = nnls(Mx * sw[:, None], y * sw, maxiter=2000)
        mu = np.maximum(Mx @ c, 1e-9)
        w = 1.0 / mu
    with np.errstate(divide='ignore', invalid='ignore'):
        t = np.where(y > 0, y * np.log(np.maximum(y, 1e-300) / mu), 0.0)
    return mu, c / scale, float(2 * np.sum(mu - y + t)), int((c > 0).sum())


def _kgauss(x, e_true, shift, fw):
    """A unit-area Gaussian of FWHM ``fw`` at ``e_true``, binned on the channels of ``x`` moved up by ``shift``."""
    c = (_edges_of(x) - shift - e_true) / (fw * _FW2SIG * _S2)
    return 0.5 * np.diff(erf(c))


def nuisance_columns(x, e0, line, shift, mask, noise, extra_lines=None):
    """What else is in the sizing window (module docs, 3): each K line of ``candidate_lines`` (Kalpha + 0.15 Kbeta),
    each L line's Lalpha and Lbeta apart, two ramps across the window, and the line's high tail as exponentials of
    0.1, 0.3 and 1 keV from the line (above the edge the line is strong: its high tail and its partial pile-up).
    ``extra_lines``: more groups of lines, each [(keV, relative intensity), ...] one column (e.g. the line's own
    family, subshell by subshell, as the study had it)."""
    xm = x[mask]
    lo, hi = float(xm[0]), float(xm[-1])
    cols = []
    for name, a, b in candidate_lines(e0, lo - 0.2, hi + 0.2):
        if not ((lo - 0.2 < a < hi + 0.2) or (lo - 0.2 < b < hi + 0.2)):
            continue
        if name.endswith('L'):
            cols += [_kgauss(x, a, shift, fwhm_kev(a, noise)), _kgauss(x, b, shift, fwhm_kev(b, noise))]
        else:
            cols.append(_kgauss(x, a, shift, fwhm_kev(a, noise)) + KB_KA * _kgauss(x, b, shift, fwhm_kev(b, noise)))
    for group in extra_lines or ():
        cols.append(sum(w * _kgauss(x, e, shift, fwhm_kev(e, noise)) for e, w in group))
    cols += [np.where(mask, (x - lo) / (hi - lo), 0.0), np.where(mask, (hi - x) / (hi - lo), 0.0)]
    for s in (0.1, 0.3, 1.0):
        cols.append(np.where(x > line + shift, np.exp(-(x - line - shift) / s), 0.0))
    return [c for c in cols if np.any(c[mask] > 0)]


@dataclass
class HeldScatter:
    """The scatter sized at one point (module docs, 3): ``scatter`` (counts per channel on the point's channels:
    the parts held, both by default, at their fitted sizes), ``shift`` (keV, where the scatter sat on the point's
    scale), ``sizes`` (elastic A, Compton R A), ``window`` (keV) and ``fitdev`` (the sizing's deviance per degree of
    freedom there), ``words``: what to flag; ``ok``: False when the point could not be sized (its ``scatter`` zeros,
    the words saying why), so that nothing is held there; ``drawn``: (low, high) keV over which the parts were drawn
    (``scatter_parts``' range; zero outside it), so that they can be drawn again over a wide range (LSS_Reader2
    #738's Background plot, ``background_pieces``)."""
    scatter: np.ndarray
    shift: float
    sizes: tuple
    window: tuple
    fitdev: float
    words: list = field(default_factory=list)
    ok: bool = True
    drawn: tuple = ()


def held_scatter(x, counts, e0, line, shape, kernel=None, shift=None, extra_lines=None, parts=None):
    """The scatter under the line at one point (module docs, 2 and 3): ``x``, ``counts`` the point's whole spectrum
    (keV, counts), ``e0`` its beam energy, ``line`` the line's centre on that scale, ``shape`` a ``ScatterShape``,
    ``kernel``: the count rate's blur on the channels (``RateLaw.kernel``; None: rung 4), ``shift``: hold the
    scatter's shift there (keV; None: fitted within +-80 eV of the shape's); ``extra_lines``: more lines in the
    sizing window (``nuisance_columns``); ``parts``: the parts held, any of 'elastic' and 'compton' (None: both).
    Both parts are sized either way (``sizes``); ``scatter`` holds only those in ``parts``. Returns a
    ``HeldScatter``."""
    parts = ('elastic', 'compton') if parts is None else tuple(parts)
    bad = [q for q in parts if q not in ('elastic', 'compton')]
    if bad:
        raise ValueError('parts %r: any of elastic, compton' % (parts,))
    x = np.asarray(x, float)
    y = np.asarray(counts, float)
    words = []
    s0 = shape.shift if shift is None else float(shift)

    def nothing(why):
        return HeldScatter(np.zeros(len(x)), s0, (0.0, 0.0), (math.nan, math.nan), math.nan,
                           words + ['scatter: %s; nothing held' % why], ok=False)
    if not (np.isfinite(e0) and np.isfinite(line)):
        return nothing('the beam energy or the line not finite')
    if not len(x) or float(np.max(x)) < e0 + 0.1:
        return nothing('the spectrum ends below E0 + 0.1 keV, short of the scatter peak')
    lo_m = max(min(e0 - float(x[0]) - 0.01, e0 - line + 2.4), 0.6)
    fe, fc = scatter_parts(x, e0, shape, s0, lo_m, SIZE_HI + 0.005)
    if kernel is not None:
        fe, fc = np.convolve(fe, kernel, 'same'), np.convolve(fc, kernel, 'same')
    mask = (x > max(e0 - SIZE_LO, line + LINE_GAP)) & (x < e0 + SIZE_HI)
    few = mask.sum() < 10
    if few or line + LINE_GAP > e0 - 0.15:     # C2 (#810, card s104): the window always takes in the peak
        mask = (x > e0 - 0.15) & (x < e0 + SIZE_HI)
        words.append('scatter: the line within %.2f keV of the beam; sized on the peak and its high side only' %
                     LINE_GAP if few else
                     'scatter: the line %.2f keV below the beam, so the sizing window (from the line + %.2f keV) '
                     'would start above the peak\'s low side; sized on the peak and its high side only'
                     % (e0 - line, LINE_GAP))
    if mask.sum() < 10:
        return nothing('%d channels in the sizing window, fewer than 10' % int(mask.sum()))
    if not (np.all(np.isfinite(y[mask])) and np.all(np.isfinite(fe)) and np.all(np.isfinite(fc))):
        return nothing('counts or the drawn scatter not finite in the sizing window')
    noise = _clamped(shape)['noise']

    def cols_at(d):
        me, mc = (_regrid(fe, x, x, d), _regrid(fc, x, x, d)) if d else (fe, fc)
        nu = nuisance_columns(x, e0, line, s0 + d, mask, noise, extra_lines)
        return [me[mask], mc[mask]] + [c[mask] for c in nu], me, mc

    d = 0.0
    if shift is None:
        res = minimize_scalar(lambda dd: target_fit(y[mask], cols_at(dd)[0])[2], bounds=(-SHIFT_LIM, SHIFT_LIM),
                              method='bounded', options=dict(xatol=3e-4))
        d = float(res.x)
        if abs(d) > 0.95 * SHIFT_LIM:
            words.append('scatter: its shift at the %.0f eV limit' % (1e3 * SHIFT_LIM))
    cols, me, mc = cols_at(d)
    mu, coef, dev, nfree = target_fit(y[mask], cols)
    if not shape.ok:
        words += shape.words
    xm = x[mask]
    pe, pc = 'elastic' in parts, 'compton' in parts
    held = (coef[0] * me + coef[1] * mc if pe and pc else coef[0] * me if pe else coef[1] * mc if pc else
            np.zeros(len(x)))
    return HeldScatter(held, s0 + d, (float(coef[0]), float(coef[1])),
                       (float(xm[0]), float(xm[-1])), dev / max(int(mask.sum()) - nfree, 1), words,
                       drawn=(float(e0 - lo_m), float(e0 + SIZE_HI + 0.005)))
