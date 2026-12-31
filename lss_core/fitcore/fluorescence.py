"""Fluorescence (XFNTR) from MCA spectra, without the window.

Reproduces the window's MCA tab: each spectrum is put on an energy axis
(calibration from the file), divided by the monitor and multiplied by
real/live time; σ = √(N + N²/M)/M × real/live. "Sum All" adds the
normalised counts over an energy window and the errors in quadrature
(PHYSICS_ISSUES P2/P8 for what that does to the monitor term).

With an error model in 'budget' mode (lss_core.errors) the channel error is
√(τ²N/M² + y²·u_M²) and a window sum gets the monitor term once, on the
sum: var = Σ τ²N_c/M² + (Σ y_c)²·u_M².
Normalised spectra are multiplied by the nominal absorber factor
absfac**n of their scan (n from SPEC ``#A``, or from the last ``#A`` above
a scan that records none; owner, 2026-11-17, F50).
``save_flu`` writes the window's ``_flu.txt`` byte for byte.
"""
import os
import threading
from dataclasses import dataclass

import numpy as np

from ._deps import Cancelled, Foils, as_model, attenuation, ensure


EV_GAIN = 0.5      # a calibration gain above this per channel is in eV (no keV detector has 0.5 keV channels)


def kev_calibration(calibration):
    """The energy calibration (a, b, c of E = a + b·ch + c·ch²) in keV. Some files give #@CALIB in eV (a gain of a
    few eV per channel; ``docs/studies/mca_scatter``); a gain |b| above ``EV_GAIN`` is taken as eV and
    divided by 1000, as the studies do (``fitstudies/mca_scatter.energy_axis``). Fit lines' line widths, the check of
    the sum's line, XeRay's ±0.2 keV and the line markers all count in keV; on an eV axis the reader's fit was refused
    on every spectrum (#353: a 0.2 keV line read as 200 "keV" wide). (0, 1, 0) is the channel number itself (the
    MCA tab's default with "Calib=" unticked) and is left as it is."""
    a, b, c = (float(v) for v in calibration)
    if abs(b) > EV_GAIN and (a, b, c) != (0.0, 1.0, 0.0):
        return a / 1000.0, b / 1000.0, c / 1000.0
    return a, b, c


def first_channel(par):
    """The number of a spectrum's first channel, which the calibration counts from: the second number of SPEC's
    ``#@CHANN n first last reduction`` (``Par['FirstChannel']``, 0 in the files seen), else 1, as the reader always
    counted (owner, 2026-12-01: count from the file's first channel; #353)."""
    try:
        return int(par.get('FirstChannel', 1))
    except (AttributeError, TypeError, ValueError):
        return 1


def real_live(par):
    """A spectrum's dead-time factor, its real over its live time (``par['Time']``: preset, real, live; #@CTIME), the
    one copy every Vortex reduction takes (#934; the Xspress3 corrects its own dead time before this)."""
    return par['Time'][1] / par['Time'][2]


def normalise_spectrum(counts, par, monitor_value, calibration, errors=None, absorber=1.0, gain=1.0):
    """(N, 3) energy, normalised counts, error, as ``updateMcaPlotData``.
    ``errors``: error model (``errors.as_model``; None: the default, the
    budget model; 'legacy': as the window always did). The default's counting
    scale (× 1.12) is not applied here: it was measured on reflectivity ROI
    counts, not on MCA channels (#264), so a channel's counting error stays
    √N/M·tc and the default adds only the monitor term.
    ``absorber``: the nominal absorber factor absfac**n of the scan, applied
    to normalised spectra (value and error); the foils are before the sample
    and the monitor upstream of them (owner, 2026-11-17). ``gain``: the
    monitor-gain factor S_ref/S (lss_core.monitor), when that option is on.
    The energy axis is in keV, an eV calibration converted (``kev_calibration``), the channels numbered from the
    file's first (``first_channel``)."""
    y = np.array(counts, dtype='float')
    first = first_channel(par)
    x = np.arange(first, first + len(y))
    con, lin, qua = kev_calibration(calibration)
    x = con + lin * x + qua * x ** 2
    if monitor_value is None:
        return np.vstack((x, y, np.sqrt(y))).transpose()
    n = monitor_value
    tc = real_live(par)                           # real / live time (#934: one copy)
    model = as_model(errors)
    if model.budget:
        u = model.monitor.relative(n)
        out = np.vstack((x, y / n * tc, np.sqrt(y / n ** 2 * tc ** 2 + (y / n * tc) ** 2 * u ** 2))).transpose()
    else:
        out = np.vstack((x, y / n * tc, np.sqrt(y + y ** 2 / n) / n * tc)).transpose()
    if absorber * gain != 1.0:   # 1.0 leaves the numbers untouched (legacy files)
        out[:, 1:] *= absorber * gain
    return out


def absorber_factor(absfac, absorber):
    """absfac**n for a scan's absorber setting n (None: unknown, no factor);
    for calibrated foils (lss_core.absorbers.Foils) their factor at n."""
    if absorber is None:
        return 1.0
    if isinstance(absfac, Foils):
        return attenuation(absfac, absorber)
    return float(absfac) ** absorber


def window_sum(data, lo, hi, u=None):
    """Sum over [lo, hi] (clipped to the spectrum), as ``mcaSumAll``.
    Returns (intensity, error, lo_used, hi_used). ``u``: the spectrum's
    relative monitor uncertainty, for a spectrum normalised in budget mode;
    its monitor term is then taken off each channel and put on the sum."""
    ini = max(float(lo), data[0][0])
    fin = min(float(hi), data[-1][0])
    idx = np.where(np.logical_and(data[:, 0] <= fin, data[:, 0] >= ini))
    part = data[idx[0][0]:idx[0][-1] + 1]
    if u is None:
        return np.sum(part[:, 1]), np.sqrt(np.sum(part[:, 2] ** 2)), ini, fin
    total = np.sum(part[:, 1])
    counting = np.sum(np.clip(part[:, 2] ** 2 - (part[:, 1] * u) ** 2, 0, None))
    return total, np.sqrt(counting + (total * u) ** 2), ini, fin


def window_net(data, lo, hi, side=None):
    """A plain check of a line fit (#354): the sum over the window [lo, hi] minus a straight background from two side
    bands, [lo − side, lo) and (hi, hi + side] (``side`` default: half the window's width). The background under the
    window is the straight line through the two bands' mean values at their centres, summed over the window's
    channels; for bands of equal width either side it is n_w × (mean_left + mean_right) / 2. The error is the
    window's counting error and the bands' error on that background, in quadrature: σ² = Σ_w σ² + (n_w/2)²
    (Σ_L σ²/n_L² + Σ_R σ²/n_R²). Returns (net, error, background), in the window sum's units (Sum All's: a sum over
    channels), or NaNs where a band holds no channel. ``data``: (N, 3) energy, value, σ."""
    d = np.asarray(data, float)
    e, y, s = d[:, 0], d[:, 1], d[:, 2]
    lo, hi = float(min(lo, hi)), float(max(lo, hi))
    side = 0.5 * (hi - lo) if side is None else float(side)
    w = (e >= lo) & (e <= hi)
    left, right = (e >= lo - side) & (e < lo), (e > hi) & (e <= hi + side)
    nan = float('nan')
    if not (w.any() and left.any() and right.any()):
        return nan, nan, nan
    xl, xr = e[left].mean(), e[right].mean()
    ml, mr = y[left].mean(), y[right].mean()
    slope = (mr - ml) / (xr - xl)
    bg = float(np.sum(ml + slope * (e[w] - xl)))
    # the background's error: the line through two means, summed over the window
    t = (e[w] - xl) / (xr - xl)                           # 0 at the left band's centre, 1 at the right's
    var_l, var_r = np.sum(s[left] ** 2) / left.sum() ** 2, np.sum(s[right] ** 2) / right.sum() ** 2
    var_bg = float(np.sum(1 - t)) ** 2 * var_l + float(np.sum(t)) ** 2 * var_r
    net = float(np.sum(y[w])) - bg
    return net, float(np.sqrt(np.sum(s[w] ** 2) + var_bg)), bg


def partner_line(centre_kev, tolerance_kev=0.15):
    """The line a fitted line belongs to, and its partner (#354): for a K line Kα and Kβ, for an L line Lα and Lβ1,
    from ``xrf_lines.TABLE``. Returns dict(element ('Zn K'), family ('K' or 'L'), main, main_kev, partner,
    partner_kev) for the table's Kα or Lα nearest ``centre_kev`` within ``tolerance_kev``, else None. A line's
    energy is its strongest component's (Ka1, Kb1, La1, Lb1)."""
    from . import xrf_lines
    best = None
    for name, (_z, _edge, lines) in xrf_lines.TABLE.items():
        fam = name.split()[-1]
        main, partner = ('Ka1', 'Kb1') if fam == 'K' else ('La1', 'Lb1')
        if main not in lines or partner not in lines:
            continue
        d = abs(lines[main] - float(centre_kev))
        if d <= tolerance_kev and (best is None or d < best[0]):
            best = (d, dict(element=name, family=fam, main='Kα' if fam == 'K' else 'Lα', main_kev=lines[main],
                            partner='Kβ' if fam == 'K' else 'Lβ1', partner_kev=lines[partner]))
    return None if best is None else best[1]


def table_ratio(element):
    """The tabulated partner/main ratio of ``element`` ('Zn K'): Kβ/Kα, the emission rates of the KM and KN lines over
    those of the KL lines, from PyMca's tables (``PyMca5.PyMcaPhysics.xrf.Elements``; #354). Emission only: the
    detector's efficiency and the absorption on the way out differ between the two lines and are not in it. None for
    an L line (its subshells' vacancies would be needed), or where PyMca5 is not installed."""
    sym, fam = element.split()[0], element.split()[-1]
    if fam != 'K':
        return None
    try:
        from PyMca5.PyMcaPhysics.xrf import Elements
        el = Elements.Element[sym]
        rates = {line: el[line]['rate'] for line in el['K xrays']}
    except Exception:                                  # PyMca5 missing, or the element not in its table
        return None
    kl = sum(r for line, r in rates.items() if line.startswith('KL'))
    km = sum(r for line, r in rates.items() if line.startswith('KM') or line.startswith('KN') or line.startswith('KO'))
    return km / kl if kl > 0 else None


def save_flu(name, rows, command, x='qz'):
    """Write <name>_flu.txt as the window does. ``rows``: [frame, qz,
    energy, intensity, error]; ``x``: 'frame', 'qz' or 'energy'."""
    col = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    with open(name + '_flu.txt', 'w') as fid:
        fid.write('#' + str(command) + '\n')
        for r in rows:
            fid.write(str(r[col]) + '\t' + str(r[3]) + '\t' + str(r[4]) + '\n')


def save_flu_xeray(name, rows, command, x='qz'):
    """Write <name>_flu_xeray.txt as the window does after "Fit lines" (F110): XeRay's I and dI (columns
    5 and 6 of the rows), the rows where XeRay has no value left out."""
    col = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    with open(name + '_flu_xeray.txt', 'w') as f:
        f.write('#' + str(command) + ' -- XeRay\'s fit (the _flu.txt beside it holds the reader\'s)\n')
        for r in rows:
            if np.isfinite(r[5]):
                f.write(str(r[col]) + '\t' + str(r[5]) + '\t' + str(r[6]) + '\n')


def save_flu_pymca(name, rows, pymca, command, x='qz'):
    """Write <name>_flu_pymca.txt (the PyMca option, fitcore.xrf_pymca): PyMca's area and error per row, the
    rows where PyMca has no value left out. The header names the strip and the area as ``fit_spectra`` used them
    (#352: before, it said SNIP 15 whatever the strip)."""
    col = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    n, kev = pymca.get('snip'), pymca.get('snip_kev')
    strip = 'SNIP %d channels (%.3f keV)' % (n, kev) if n and kev else 'SNIP'
    area = {'main': ', the main line\'s area', 'family': ', the whole family\'s area'}.get(pymca.get('lines'), '')
    with open(name + '_flu_pymca.txt', 'w') as f:
        f.write('#' + str(command) + ' -- PyMca\'s fit, %s, %s%s (the _flu.txt beside it holds the reader\'s)\n'
                % (pymca.get('group'), strip, area))
        for r, v in zip(rows, pymca['fits']):
            if v is not None:
                f.write(str(r[col]) + '\t' + str(v[0]) + '\t' + str(v[1]) + '\n')


def save_flu_limits(name, rows, limits, step, command, x='qz'):
    """Write <name>_flu_limits.txt where Fit lines did not use the sum's line (#261, ``fit_line_series``' ``limits``;
    beside the fallback's numbers since #407, or where there is no number): per
    row the 95 % upper end, the area, its error and the lower end (in the units of _flu.txt), and 'limit' where
    the interval reaches zero (quote the upper end only) or 'interval'. Never a value of the line."""
    col = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    with open(name + '_flu_limits.txt', 'w') as f:
        f.write('#' + str(command) + ' -- no line credible: 95 % Feldman-Cousins intervals of the line\'s area at '
                'the detector\'s width (x, upper, area, error, lower, kind)\n')
        for r, v in zip(rows, limits):
            f.write('\t'.join([str(r[col])] + [str(v[k] / step) for k in ('upper', 'area', 'error', 'lower')]
                              + ['limit' if v['limit'] else 'interval']) + '\n')



def save_flu_width(name, rows, width_err, step, command, x='qz'):
    """Write <name>_flu_width.txt after Fit lines where the line's width was fitted on the series' sum (#420,
    ``fit_line_series``' ``width_err``): per row the reader's I and dI (as in _flu.txt) and dI_width, the error from
    the uncertainty of the sum's width, kept apart (the owner, 2026-12-04). dI_width is common to the series: it
    cancels in ratios and trends within it; for a single number, or a comparison with another series, add it to dI
    in quadrature."""
    col = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    with open(name + '_flu_width.txt', 'w') as f:
        f.write('#' + str(command) + ' -- the error from the sum\'s width, common to the series (x, I, dI, dI_width; '
                'add dI_width in quadrature for a single number, leave it out within the series)\n')
        for r, v in zip(rows, width_err):
            f.write('\t'.join([str(r[col]), str(r[3]), str(r[4]), str(v / step)]) + '\n')

# ---- Merge (the window's MCA "Merge"; owner's XFNTR rule, 2026-11-19) ------------

QZ_JITTER = 3e-5        # 1/Å: Qz jitter, added to merged errors on the Qz axis (owner, F65 step 5)
MATCH_FRACTION = 0.1    # default window: this fraction of the Qz grid step (F65 step 2)
# the experiment type of a selection (the window's mcaExperimentType, for the fit chosen from the conditions): Qz
# readbacks within QZ_LEVEL_STEP of the next are one level (repeat scans at one nominal Qz spread by more than
# QZ_JITTER; real XFNTR steps are about 1e-3 1/Å and larger), and an XFNTR curve has at least XFNTR_MIN_LEVELS
QZ_LEVEL_STEP = 5e-4    # 1/Å
XFNTR_MIN_LEVELS = 3


def qz_levels(values, step=QZ_LEVEL_STEP):
    """The distinct Qz levels of ``values`` (finite), ascending: sorted readbacks closer than ``step`` to the
    previous one belong to its level; each level is its readbacks' mean."""
    v = sorted(float(q) for q in values)
    groups = []
    for q in v:
        if groups and q - groups[-1][-1] <= step:
            groups[-1].append(q)
        else:
            groups.append([q])
    return [float(np.mean(g)) for g in groups]


def grid_step(values):
    """The grid step of a set of Qz values that may hold repeats with Qz
    jitter: the median of the spacings between sorted values, leaving out
    those under a fifth of the 90th percentile (the gaps between repeats of
    one target, ~3e-5 1/Å, against a step of ~1e-3). None with fewer than
    two distinct values."""
    v = np.sort(np.asarray(values, float))
    d = np.diff(v)
    d = d[d > 0]
    if not len(d):
        return None
    big = d[d >= 0.2 * np.percentile(d, 90)]
    return float(np.median(big))


def default_merge_window(rows, x='qz'):
    """0.1 × the Qz grid step for the Qz axis (1e-4 1/Å for a 0.001 step);
    0 for the frame and energy axes (only identical values merge)."""
    if x != 'qz':
        return 0.0
    step = grid_step([r[1] for r in rows])
    return MATCH_FRACTION * step if step else 0.0


def merge_rows(rows, x='qz', window=None, jitter=QZ_JITTER):
    """The MCA Merge: rows ([frame, qz, energy, I, σ], or with more (I, σ)
    pairs after them, such as the reader's fit beside XeRay's, F110) sorted
    on ``x`` and every row within ``window`` of the first row of a group
    merged into it with weights y/σ², each pair alone over the same groups
    (for counting errors ΣN/ΣM, pooled counts over pooled monitor; P7, kept
    by the owner). Values and the counting part of σ are the window's
    arithmetic exactly. On the Qz axis the Qz jitter is added to σ (owner's
    XFNTR rule, step 5): σ_j = I·|d ln I/dQz|·``jitter``, propagated through
    the same weights (√Σw²/Σw), d ln I/dQz from the merged curve by central
    differences. ``window`` None: the default (``default_merge_window``).
    Which scans to merge is the user's choice (one run, wavelength, sample
    and signal shape).

    A missing value (I or σ not finite, or σ ≤ 0: an accepted single fit
    has no XeRay value, a fit that failed) adds nothing to its group, and
    the group's other values of that pair merge as if it were not there;
    a group with no usable value keeps NaN (issue #151; before, one missing
    value made the whole group NaN for that pair)."""
    index = {'frame': 0, 'qz': 1, 'energy': 2}[x]
    if window is None:
        window = default_merge_window(rows, x)
    data = np.array(rows, dtype=float)
    data = data[np.argsort(data[:, index])]
    pairs = [(k, k + 1) for k in range(3, data.shape[1] - 1, 2)]

    def usable(v, s):
        return bool(np.isfinite(v) and np.isfinite(s) and s > 0)

    def weights(row):
        return {p: ([row[p[0]] / row[p[1]] ** 2] if usable(row[p[0]], row[p[1]]) else []) for p in pairs}
    out = [data[0].copy()]
    wsum = [weights(data[0])]
    for i in range(1, len(data)):
        if np.abs(data[i][index] - out[-1][index]) <= window:
            for vi, si in pairs:
                if not usable(data[i][vi], data[i][si]):
                    continue                                   # a missing value adds nothing (#151)
                if not usable(out[-1][vi], out[-1][si]):       # the group had no usable value yet: this one starts it
                    out[-1][vi], out[-1][si] = data[i][vi], data[i][si]
                    wsum[-1][(vi, si)] = [data[i][vi] / data[i][si] ** 2]
                    continue
                a = out[-1][vi] ** 2 / out[-1][si] ** 2
                b = data[i][vi] ** 2 / data[i][si] ** 2
                c = out[-1][vi] / out[-1][si] ** 2
                d = data[i][vi] / data[i][si] ** 2
                out[-1][vi] = (a + b) / (c + d)
                out[-1][si] = np.sqrt((a + b) / (c + d) ** 2)
                wsum[-1][(vi, si)].append(d)
        else:
            out.append(data[i].copy())
            wsum.append(weights(data[i]))
    out = np.array(out, dtype=float)
    if index == 1 and jitter and len(out) > 1:
        q = out[:, 1]
        for vi, si in pairs:
            v = out[:, vi]
            with np.errstate(divide='ignore', invalid='ignore'):
                slope = np.gradient(np.log(np.where(v > 0, v, np.nan)), q)
            frac = np.array([np.sqrt(np.sum(np.square(w[(vi, si)]))) / np.sum(w[(vi, si)])
                             if np.sum(w[(vi, si)]) != 0 else 1.0 for w in wsum])
            sj = np.abs(v * np.nan_to_num(slope)) * jitter * frac
            out[:, si] = np.sqrt(out[:, si] ** 2 + sj ** 2)
    return out


# ---- line fits: the reader's Poisson fit (the default) and XeRay beside it (owner, 2026-11-26; F110) ----

@dataclass
class XeRayFit:
    """XeRay's fit of one spectrum: the line's ``area`` in counts (area /
    channel width, the reader's convention) and XeRay's error ``area_err``,
    the line's ``centre`` and ``fwhm`` (keV), the straight background
    (``slope``, ``const``) over the ``window``; ``ok`` False with ``message``
    when the fit failed; ``step`` the channel width (keV)."""
    area: float
    area_err: float
    centre: float
    fwhm: float
    slope: float
    const: float
    window: tuple
    ok: bool = True
    message: str = ''
    step: float = 1.0

    def model(self, x):
        x = np.asarray(x, float)
        s = self.fwhm / (2 * np.sqrt(2 * np.log(2)))
        amp = self.area * self.step / (s * np.sqrt(2 * np.pi)) if s > 0 else 0.0
        return amp * np.exp(-((x - self.centre) / s) ** 2 / 2) + self.slope * x + self.const


def xeray_fit(energy, y, sigma=None, x_range=None, centre=None):
    """XeRay's line fit (the Lee group's MATLAB tool for XFNTR,
    ``functions/fluoCurveFit.m`` and ``XeLineshape.m`` of
    github.com/ZhiliangGong/xeray, ported line for line in
    ``fitstudies/xrf_shootout.py``): a Gaussian on a straight line, fitted by
    unweighted least squares (scipy's 'trf', as MATLAB's lsqnonlin) inside
    ``x_range``, the centre within ±0.2 keV of ``centre`` (default: the
    highest channel). The area is in counts (area / channel width).

    XeRay's error is √(the counts in the window). For the reader's
    normalised spectra (σ_c = √N_c/k per channel) that is √(Σ σ_c²); without
    ``sigma``, √(Σ y). It leaves out the background's uncertainty, so it is
    too small where the background is large: the shootout's median pull SD
    1.92, up to 11.7 (``docs/studies/xrf_shootout/summary.md`` section 3).
    On the owner's real blanks it was accurate in 6 of 192 conditions (C66)
    and on real line shapes in 3 of 160 (C69), so since the owner's revision
    of F110 (2026-11-26) the reader's fit is the default and XeRay is
    reported beside it."""
    from scipy.optimize import least_squares
    e, y = np.asarray(energy, float), np.asarray(y, float)
    lo, hi = (float(np.min(e)), float(np.max(e))) if x_range is None else (min(x_range), max(x_range))
    box = (e >= lo) & (e <= hi)
    step = float(np.median(np.abs(np.diff(e)))) if len(e) > 1 else 1.0
    nan = float('nan')
    if box.sum() < 6:
        return XeRayFit(nan, nan, nan, nan, nan, nan, (lo, hi), False, 'too few channels in the window', step)
    x, yb = e[box], y[box]
    peak = float(x[int(np.argmax(yb))]) if centre is None else float(centre)
    base = float(np.mean([np.mean(yb[:5]), np.mean(yb[-5:])]))
    rng = float(np.ptp(yb))
    lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(yb))])
    ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf,
                   max(float(np.mean(yb)), float(np.min(yb)) + 1e-9)])
    a0 = np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base])
    span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
    a0 = np.clip(a0, lb + 1e-9 * span, ub - 1e-9 * span)       # lsqnonlin projects a start onto the bounds

    def f(a):
        return a[0] * np.exp(-((x - a[1]) / a[2]) ** 2 / 2) + a[3] * x + a[4] - yb
    try:
        a = least_squares(f, a0, bounds=(lb, ub), method='trf').x
    except (ValueError, np.linalg.LinAlgError) as err:
        return XeRayFit(nan, nan, nan, nan, nan, nan, (lo, hi), False,
                        'the fit failed (%s: %s)' % (type(err).__name__, err), step)
    area = float(a[0] * a[2] * np.sqrt(2 * np.pi) / step)
    if sigma is not None:
        err = float(np.sqrt(np.sum(np.square(np.asarray(sigma, float)[box]))))
    else:
        err = float(np.sqrt(max(float(np.sum(yb)), 1.0)))
    return XeRayFit(area, err, float(a[1]), float(2 * np.sqrt(2 * np.log(2)) * a[2]), float(a[3]), float(a[4]),
                    (lo, hi), True, '', step)


WIDTH_RANGE = (0.5, 2.5)    # × the detector model's FWHM at the line: the sum's line outside it is not credible (#259)
CENTRE_TOLERANCE = 0.5      # × that FWHM: the sum's line farther than this from the line asked for is not credible
# The owner's rule of 2026-12-04 (LSS_Reader2 #441, #446; it answers #365's open question too): the sum's line, its
# width and centre fitted, is used only where its χ² is lower than the detector-width fit's (the fallback's shape: a
# Gaussian at the detector's width at the energy asked, its height linear) by more than this, about 5σ (√25).
# Elsewhere the series is read at the detector's width (the fallback). With no line the two differ by about 2 (the
# free fit's two more parameters). Measured on series of 10 (docs/studies/sum_fit_choice/): a line at the detector's
# width, 600 to 6000 counts per spectrum, lowers it by a median of 1.4, at most 12.6 (600 series); no line, where the
# sum shows a credible one (13 of 240 series), a median of 2.4 to 3.0, at most 9.5; a line 1.4 × the detector's
# width, a median of 3.2 at 600 counts (none above 25), 14 at 1500 (15 of 200 above) and 175 at 6000 (all 200).
# The cost: such a wide line below about 6000 counts per spectrum is read at the detector's width, about 47 % low.
LINE_DELTA_CHI2 = 25.0


def credible_line(ref, j, centre, noise_kev=0.12, rate_mcps=0.0):
    """'' when line ``j`` of the sum's fit ``ref`` can be the element's line, else why not (#259). Near the
    detection limit the fit of the sum can lock onto noise: a "line" far narrower or wider than the detector
    makes, or away from the energy asked for. Every spectrum then inherits that shape, and the few that survive
    read the area low with error bars far too small (pulls of −3 to −12 on a public real blank with a synthetic
    Zn line at 10 % of the background; the credible fits there sit within 0.07 FWHM of the line, widths
    0.76–1.10 × the model's). The test uses the detector model (``detector_fwhm`` at ``noise_kev``) and the
    energy asked for, never a truth: the width within ``WIDTH_RANGE`` × the model's (real lines run to about
    1.65 ×, C69), the centre within ``CENTRE_TOLERANCE`` × that width of ``centre`` when one is given. #739, width
    law C: the model at the series' rate ``rate_mcps`` (``noise_kev`` then the law's level, ``held_level``)."""
    p = ref.peaks[j]
    expect = detector_fwhm(centre if centre is not None else p.centre, noise_kev, rate_mcps=rate_mcps)
    ratio = p.fwhm / expect if expect > 0 else float('nan')
    if not (WIDTH_RANGE[0] <= ratio <= WIDTH_RANGE[1]):
        return ('the line found in the sum is %.3g keV wide, %.2f × the detector\'s %.3g keV at %.3g keV (credible: '
                '%.1f to %.1f ×): it is not the element\'s line; below the detection limit, or the line is absent'
                % (p.fwhm, ratio, expect, centre if centre is not None else p.centre, WIDTH_RANGE[0], WIDTH_RANGE[1]))
    if centre is not None and abs(p.centre - centre) > CENTRE_TOLERANCE * expect:
        return ('the line found in the sum is at %.3f keV, %.3f keV from the %.3f keV asked for (credible: within '
                '%.2f keV): it is not the element\'s line; below the detection limit, or the line is absent'
                % (p.centre, abs(p.centre - centre), centre, CENTRE_TOLERANCE * expect))
    return ''


# The line test's other elements (the owner's choice of 2026-12-24 on LSS_Reader2 #762, "Fix the line test, then ship",
# after card s126: with #762's start, Fit lines' sum found the box's real peak and passed it as the line asked for,
# Mn Kβ as Fe Kα or Dy Lα and Fe Kβ as Er Lα, a false detection at 130 errors). The sum's line is refused where another
# element's group lies nearer it than the line asked for, or within OTHER_PART detector widths of it (two lines that
# close cannot be told apart by their centres: Mn Kβ1 and Dy Lα1 are 0.005 keV apart, and an energy scale can read
# 0.04 keV off, card s126), and the series' sum shows that element: another of its groups, at least OTHER_REL of
# the matched one's intensity and more than OTHER_APART widths from the sum's line, stands at OTHER_SIGMA or more on the
# sum as a peak (``band_net``: not a stronger line's flank), with its ratio to the line within 1/OTHER_RATIO
# to OTHER_RATIO times the table's (card s99's flag; the upper bound waived under the scatter peak, which adds counts
# there). Without that evidence a near group is not enough: a Dy sample with no Mn would lose its line to Mn Kβ half the
# time. The beam's own peaks count the same way: the scatter peak at the beam energy and the Compton peak (at 90
# degrees), where the sum shows them at OTHER_SIGMA. Where several near families are shown, the words name the one whose
# ratio is nearest the table's; the refusal is the same either way, but two families' coinciding lines can still name
# the wrong one (card s126: Eu's Lγ2,3 at 7.79 keV can read as Er's Lβ1). A refused line falls back as any other,
# never at the line the sum found, and (the owner's second choice that day, "Fit the other line too", after card s127:
# the refusal alone left the other element's counts under the asked line: the census lines it moved still read at a
# median 9.6 sigma) the fallback fits the named element's lines inside the box beside the asked line
# (``other_lines_options``): each group of OTHER_SHARE of its family or more, held at its table energy moved by the
# offset the sum shows on its evidence line (``band_centroid``; a scale read 0.04 keV low, card s126, moves a line
# by a quarter of the detector's width, and a split between lines that close follows it), at the detector's width,
# its area free. Lines just beyond the box are not fitted: with the box widened past them (#365's rule) the real
# lines' shapes, not quite the detector's Gaussian, moved the asked line by up to 12 errors (card s127c). The named
# lines are kept only where they lower the sum's BIC against the same fallback without them (``other_lines_kept``,
# OTHER_BIC; the owner's bar, a move by chi2 and an information criterion): on census s118 they raised it on 5 of the
# 155 refused lines, 4 of them boxes between two of the named element's strong lines whose flanks come in from
# outside, where the background polynomial bent below zero between them (card s127 (7)).
OTHER_PART = 0.25
OTHER_APART = 1.5
OTHER_REL = 0.25
OTHER_SIGMA = 5.0
OTHER_RATIO = 2.0
OTHER_SCATTER = 2.0     # detector widths: from this far below the Compton peak to this far above the beam, the scatter


def _groups_at(key, beam_kev, noise_kev, rate_mcps=0.0):
    """The family ``key``'s lines under a ``beam_kev`` beam (``family_rows``), gathered into the groups the detector
    cannot part (a line within half a detector width of the one before joins its group, as the per-element fit's
    family groups): [(its strongest line's name, the intensity-weighted keV, the summed intensity)]."""
    rows = sorted(family_rows(key, beam_kev), key=lambda r: r[1])
    groups = []
    for nm, e, i in rows:
        if groups and e - groups[-1][-1][1] <= 0.5 * detector_fwhm(e, noise_kev, rate_mcps=rate_mcps):
            groups[-1].append((nm, e, i))
        else:
            groups.append([(nm, e, i)])
    out = []
    for g in groups:
        tot = sum(i for _, _, i in g)
        if tot > 0:
            out.append((max(g, key=lambda r: r[2])[0], sum(e * i for _, e, i in g) / tot, tot))
    return out


def band_net(x, y, var, e, w):
    """(net counts, how many sigma they stand, whether ``e`` is a peak) of the spectrum (``x``, ``y``, variance
    ``var``) in one width ``w`` about ``e``, less the mean of the bands 1 to 1.5 widths either side (card s99's "seen").
    A peak: the strongest channel within 1.5 widths of ``e`` (a 5-channel mean) lies within half a width of it; a group
    on a far stronger line's flank has that line's top nearer the edge of its bands. (0, 0, False) where a band falls
    outside ``x`` or holds no channel."""
    x, y, var = np.asarray(x, float), np.asarray(y, float), np.asarray(var, float)
    if e - 1.5 * w < np.nanmin(x) or e + 1.5 * w > np.nanmax(x):
        return 0.0, 0.0, False
    m = (x >= e - w / 2) & (x <= e + w / 2)
    ml = (x >= e - 1.5 * w) & (x < e - w)
    mh = (x > e + w) & (x <= e + 1.5 * w)
    if not (m.any() and ml.any() and mh.any()):
        return 0.0, 0.0, False
    val = float(y[m].sum() - 0.5 * (y[ml].mean() + y[mh].mean()) * m.sum())
    near = (x >= e - 1.5 * w) & (x <= e + 1.5 * w)
    smooth = np.convolve(np.nan_to_num(y), np.ones(5) / 5.0, 'same')
    top = abs(float(x[near][int(np.argmax(smooth[near]))]) - e) <= w / 2
    return val, val / float(np.sqrt(max(var[m].sum(), 1e-300))), bool(top)


def other_element_line(ref, j, centre, data, beam_kev, noise_kev=0.12, family=None, rate_mcps=0.0):
    """'' when no other element explains line ``j`` of the sum's fit ``ref``, else why it is another element's line or
    the scatter peak (module notes at ``OTHER_PART``; the owner's choice of 2026-12-24 on #762). ``centre``: the line
    asked for (keV); ``data``: the series' spectra, (n, 3) arrays (x, y, sigma) on one axis, read as their sum;
    ``beam_kev``: the beam (keV), without which nothing is refused (the line table needs it); ``family``: the asked
    line's family, never counted as another element (None: ``guess_family``; where that finds none, a family with a
    group within ``FAMILY_GUESS_KEV`` of the asked energy is taken for the asked line's own). ``noise_kev`` and
    ``rate_mcps``: the detector's width, as ``credible_line`` takes it. The words of ``other_element_match``."""
    m = other_element_match(ref, j, centre, data, beam_kev, noise_kev, family, rate_mcps)
    return m['words'] if m else ''


def other_element_match(ref, j, centre, data, beam_kev, noise_kev=0.12, family=None, rate_mcps=0.0):
    """``other_element_line``'s finding: None, or a dict with ``words``, ``kind`` ('scatter' or 'element') and, for
    an element, ``family`` (its key, 'Eu L'), ``groups`` (its groups as ``_groups_at`` gives them: (name, keV,
    intensity)), ``group`` (the one near the sum's line), ``evidence`` (the group that shows it) and ``offset`` (keV:
    where the sum puts the evidence, ``band_centroid``, less its table energy; 0 where that is not found within
    ``OTHER_PART`` detector widths)."""
    if centre is None or not beam_kev or j is None or not data:
        return None
    c = float(ref.peaks[j].centre)
    beam = float(beam_kev)
    x = np.asarray(data[0], float)[:, 0]
    y, v = np.zeros(len(x)), np.zeros(len(x))
    for d in data:
        d = np.asarray(d, float)
        if len(d) != len(x):
            continue
        y += np.nan_to_num(d[:, 1])
        v += np.nan_to_num(d[:, 2]) ** 2

    def fw(e):
        return detector_fwhm(e, noise_kev, rate_mcps=rate_mcps)

    def net(e):
        return band_net(x, y, v, e, fw(e))

    reach = max(abs(c - float(centre)), OTHER_PART * fw(c))
    for name, e in (('the scatter peak at the beam energy', beam), ('the Compton peak (at 90 degrees)',
                                                                    compton_kev(beam))):
        _, sig_e, top_e = net(e)
        if abs(c - e) < reach and sig_e >= OTHER_SIGMA and top_e:
            return dict(kind='scatter', words=(
                'the line found in the sum is at %.3f keV, %.3f keV from the %.3f keV asked for and %.3f keV from '
                '%s (%.3f keV): it is the scatter, not the element\'s line'
                % (c, abs(c - float(centre)), float(centre), abs(c - e), name, e)))
    own = family or guess_family(float(centre), beam)
    peak = net(c)[0]
    if not peak > 0:
        return None
    scatter_lo, scatter_hi = compton_kev(beam) - OTHER_SCATTER * fw(beam), beam + OTHER_SCATTER * fw(beam)
    near = []
    family_lines('Ca K', beam)                    # loads the table
    for key in sorted(_FAMILY_LINES):
        if key == own:
            continue
        groups = _groups_at(key, beam, noise_kev, rate_mcps)
        if own is None and any(abs(e - float(centre)) <= FAMILY_GUESS_KEV for _, e, _ in groups):
            continue                              # perhaps the asked line's own family: never counted against it
        for g in groups:
            if abs(c - g[1]) < reach:
                near.append((abs(c - g[1]), key, g, groups))
    seen = []                                     # every near group whose family the sum shows; the words name the
    for dist, key, g, groups in near:             # one whose showing group's ratio is nearest the table's
        shows = [h for h in groups if h is not g and h[2] >= OTHER_REL * g[2] and abs(h[1] - c) > OTHER_APART * fw(c)]
        for h in shows:
            val, sig, top = net(h[1])
            rel = h[2] / g[2]
            ratio = val / peak
            under = scatter_lo <= h[1] <= scatter_hi
            if sig >= OTHER_SIGMA and top and rel / OTHER_RATIO <= ratio and (under or ratio <= OTHER_RATIO * rel):
                seen.append((abs(np.log(ratio / rel)), dist, key, g, h, sig, ratio, rel))
    if not seen:
        return None
    _, dist, key, g, h, sig, ratio, rel = min(seen, key=lambda t: (t[0], t[1], t[2]))
    el = key.split()[0]
    at = band_centroid(x, y, h[1], fw(h[1]))
    offset = at - h[1] if at is not None and abs(at - h[1]) <= OTHER_PART * fw(h[1]) else 0.0
    words = ('the line found in the sum is at %.3f keV, %.3f keV from the %.3f keV asked for and %.3f keV from %s %s '
             '(%.3f keV), and the sum shows %s: its %s at %.3f keV stands at %.0f sigma, %.2g x the line\'s counts (the '
             'table: %.2g x): it is %s\'s line, not the element\'s line'
             % (c, abs(c - float(centre)), float(centre), dist, el, g[0], g[1], el, h[0], h[1], sig, ratio, rel, el))
    return dict(kind='element', words=words, family=key, groups=_groups_at(key, beam, noise_kev, rate_mcps), group=g,
                evidence=h, sigma=float(sig), offset=float(offset))


OTHER_FIT = True        # the fallback fits the named element's lines beside the asked one (the owner, 2026-12-24)
OTHER_SHIFT = True      # ... each at its table energy moved by the offset the sum shows on its evidence line
OTHER_SHARE = 0.005     # its groups inside the box with this share of its family or more (the matched one always)
OTHER_BIC = True        # ... kept only where they lower the sum's BIC (other_lines_kept; card s127 (7))


def other_lines_options(options, match, noise_kev=0.12, rate_mcps=0.0):
    """The owner's choice of 2026-12-24 on #762 ("Fit the other line too"): ``options`` (``peaks.FitOptions``) with
    the lines of the element ``other_element_match`` named appended to its centres, so that the fallback fits them
    beside the line asked for, each held at its energy and the detector's width, its area free: every group of that
    element inside the box ``options.x_range`` with ``OTHER_SHARE`` of its family or more, and the matched group
    always, at its table energy plus ``match['offset']`` (``OTHER_SHIFT``). Returns (the options, [(name, keV)] of the
    lines added); with no element named, no box, or ``OTHER_FIT`` off, the options as given and []."""
    import dataclasses
    if not OTHER_FIT or not match or match.get('kind') != 'element' or not options.x_range or not options.centres:
        return options, []
    lo, hi = min(options.x_range), max(options.x_range)
    total = sum(g[2] for g in match['groups']) or 1.0
    off = float(match['offset']) if OTHER_SHIFT else 0.0
    el = match['family'].split()[0]
    added = []
    for g in match['groups']:
        e = float(g[1]) + off
        if (g == match['group'] or g[2] / total >= OTHER_SHARE) and lo <= e <= hi and \
                all(abs(e - float(c)) > 1e-6 for c in tuple(options.centres) + tuple(a[1] for a in added)):
            added.append(('%s %s' % (el, g[0]), e))
    if not added:
        return options, []
    return dataclasses.replace(options, centres=tuple(options.centres) + tuple(a[1] for a in added),
                               n_peaks=max(options.n_peaks, 1) + len(added)), added


def other_lines_words(match, named):
    """The words added to the refusal where ``other_lines_options`` added the lines ``named`` [(name, keV)] of the
    element ``match`` names (the engine's line test and ``tests/fit_lines_chain.py`` say the same)."""
    if not named:
        return ''
    el = match['family'].split()[0]
    at = ("the table's energies %+.3f keV, the offset the sum shows on %s %s" % (match['offset'], el, match['evidence'][0])
          if OTHER_SHIFT and match['offset'] else "the table's energ%s" % ('ies' if len(named) > 1 else 'y'))
    return ("; the fallback fits %s's line%s beside it (%s), held at %s and the detector's width, %s free"
            % (el, 's' if len(named) > 1 else '', ', '.join('%s %.3f keV' % a for a in named), at,
               'their areas' if len(named) > 1 else 'its area'))


def sum_bic(r):
    """The BIC of a fit of the sum ``r`` (a FitResult): chi2 + k ln n over its ``points`` channels, k its peaks and
    background terms, chi2 its ``chi2_dof`` times n - k (Pearson, at the fitted model's variance for Poisson weights;
    on census s118's 155 refused lines the Poisson deviance in its place orders every pair the same way, card s127
    (7)); nan where its chi2 is not finite or it has no options."""
    from . import peaks
    if r is None or getattr(r, 'options', None) is None:
        return float('nan')
    n, k = int(r.points), len(r.peaks) + len(peaks.background_powers(r.options))
    c = float(r.chi2_dof)
    if not np.isfinite(c) or n <= k:
        return float('nan')
    return c * (n - k) + k * float(np.log(n))


def other_lines_kept(named_fit, plain_fit, match, named):
    """Whether the fallback keeps the named element's lines ``named`` [(name, keV)] that ``other_lines_options``
    added (``match``: ``other_element_match``'s): where its fit of the sum with them, ``named_fit``, has the lower
    BIC (``sum_bic``) than the same fallback without them, ``plain_fit`` (FitResults, or None where that fallback gave
    no number), or OTHER_BIC is off. Returns (kept, the words added to the refusal where they are not); the engine's
    line test and ``tests/fit_lines_chain.py`` say the same."""
    if not OTHER_BIC or not named:
        return True, ''
    b1, b0 = sum_bic(named_fit), sum_bic(plain_fit)
    if np.isfinite(b1) and (not np.isfinite(b0) or b1 < b0):
        return True, ''
    el = match['family'].split()[0]
    return False, ("; fitting %s's line%s beside it (%s) does not lower the sum's BIC (chi2 + k ln n: %.6g against "
                   "%.6g without), so the asked line is fitted alone"
                   % (el, 's' if len(named) > 1 else '', ', '.join('%s %.3f keV' % a for a in named), b1, b0))


def plain_fallback(got, got0, why, more):
    """``_fallback_fits``' result ``got0`` (the fallback without the named lines, run with the refusal's words
    ``why``) with ``more`` (``other_lines_kept``'s words) after ``why`` in its words; a string stays a string."""
    if isinstance(got0, str):
        return got0
    words = got0[4]
    words = why + more + words[len(why):] if words.startswith(why) else words + more
    return tuple(got0[:4]) + (words,) + tuple(got0[5:])


DIP_BELOW = -1e-6       # a count: below this the sum's model is said to go below zero (sum_dips; #762's follow-up)


def sum_dips(ref, x, fdata):
    """Where the sum's fitted model goes below zero (#762's follow-up, card s127 (8): main 40 and #762 33 of the 728
    census lines; main man, 2026-12-24: "an unreported negative model isn't honest"). ``ref``: the sum's FitResult,
    its peaks and background (an escape template's term is not in it); ``fdata``: the spectra it fitted, summed with
    their errors in quadrature, in counts by the sum's own scale k = median(sigma^2 / y), as ``peaks._poisson_step``
    counts them. Over ``ref.window``: None where the model stays at or above ``DIP_BELOW`` counts, else dict(n: the
    channels below, of: the window's channels, min_counts, at_kev: where the model is lowest). It reads the fit only:
    no number moves."""
    if ref is None or getattr(ref, 'window', None) is None or not fdata:
        return None
    x = np.asarray(x, float)
    lo, hi = min(ref.window), max(ref.window)
    w = (x >= lo) & (x <= hi) & np.isfinite(x)
    if not w.any():
        return None
    y = np.sum([np.asarray(d, float)[:, 1] for d in fdata], axis=0)[w]
    s2 = np.sum([np.asarray(d, float)[:, 2] ** 2 for d in fdata], axis=0)[w]
    pos = np.isfinite(y) & np.isfinite(s2) & (y > 0) & (s2 > 0)
    k = float(np.median(s2[pos] / y[pos])) if pos.any() else 1.0
    if not (np.isfinite(k) and k > 0):
        k = 1.0
    m = np.asarray(ref.model(x[w]), float) / k
    below = np.isfinite(m) & (m < DIP_BELOW)
    if not below.any():
        return None
    i = int(np.argmin(np.where(np.isfinite(m), m, np.inf)))
    return dict(n=int(below.sum()), of=int(w.sum()), min_counts=float(m[i]), at_kev=float(x[w][i]))


def _counts(v):
    return '%.0f' % v if abs(v) >= 10 else '%.2g' % v


def dip_words(dips, escape=False):
    """The words for ``sum_dips``' result ``dips`` (the fallback's, the line test's notes, Fit lines' Messages pane);
    ``escape``: the sum's fit has an escape term, which the model read leaves out."""
    return ("the sum's model (its peaks and background%s) is below zero in %d of its %d channels, down to %s counts "
            "at %.4g keV: no count rate is negative, so the fit does not describe the sum there (#762)"
            % (', the escape term apart' if escape else '', dips['n'], dips['of'], _counts(dips['min_counts']),
               dips['at_kev']))


def dip_note(dips):
    """The Fit check's short note for ``sum_dips``' result (panel (a); about 30 characters, no sentence)."""
    return 'model < 0: %d ch, %s counts' % (dips['n'], _counts(dips['min_counts']).replace('-', '\u2212'))


def band_centroid(x, y, e, w):
    """Where the spectrum (``x``, ``y``) puts a peak near ``e`` (keV): the centroid of its counts above a straight
    line through the bands 1 to 1.5 widths ``w`` either side, over the channels within half a width of ``e``, taken
    twice (the second time about the first); None where nothing stands above that line or the bands leave the data."""
    x = np.asarray(x, float)
    y = np.nan_to_num(np.asarray(y, float))
    c = float(e)
    for _ in range(2):
        if c - 1.5 * w < np.nanmin(x) or c + 1.5 * w > np.nanmax(x):
            return None
        ml, mh = (x >= c - 1.5 * w) & (x < c - w), (x > c + w) & (x <= c + 1.5 * w)
        m = (x >= c - w / 2) & (x <= c + w / 2)
        if not (ml.any() and mh.any() and m.any()):
            return None
        xl, xh = float(x[ml].mean()), float(x[mh].mean())
        bl, bh = float(y[ml].mean()), float(y[mh].mean())
        net = y[m] - (bl + (bh - bl) * (x[m] - xl) / (xh - xl))
        net = np.clip(net, 0, None)
        if not net.sum() > 0:
            return None
        c = float((x[m] * net).sum() / net.sum())
    return c


FAMILY_LINES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'family_lines.json')
_FAMILY_LINES = {}
_FAMILY_LINES_LOCK = threading.Lock()   # fits run on several threads at once (#398)


def family_lines(key, beam_kev):
    """[(line, keV, relative intensity)] of the line family ``key`` ('La L', 'Zn K') under a beam of
    ``beam_kev`` keV, at the tabulated beam energy nearest below it (``data/family_lines.json``: xraylib's
    energies and intensities, photo-ionisation, yields, radiative rates and Coster–Kronig cascades; the
    synthetic spectra's own table, written by ``tests/tools/xrf_tables.py``). An L family is tabulated 0.1 eV
    above each of its L3, L2 and L1 edges and every 0.05 keV or less between L2 and L1 (#548), so the row taken
    never lies across an edge from the beam. [] where the family is not in the table, or the beam is below its
    edge or below every tabulated beam energy."""
    with _FAMILY_LINES_LOCK:
        if not _FAMILY_LINES:
            import json
            with open(FAMILY_LINES_FILE, encoding='utf-8') as f:
                _FAMILY_LINES.update(json.load(f)['lines'])
    entry = _FAMILY_LINES.get(key)
    if entry is None or beam_kev is None or not float(beam_kev) > entry['edge']:
        return []
    rows = [float(b) for b in entry['beams'] if float(b) <= float(beam_kev) + 1e-9]
    if not rows:
        return []
    return [(str(n), float(e), float(i)) for n, e, i in entry['beams']['%g' % max(rows)]]


# #365 (LSS_Reader2; docs/notes/2026-12-02-la-l-lb1-at-the-box-edge.md there): a line of the element's own family
# that lies just beyond Fit lines' box spills into it, and one free-width peak takes part of it. La L's Lβ1 (5.04
# keV, 0.58 of Lα) lies 0.03 keV above the box on the broadest public 6.1 keV blank: La L read up to +44 % high
# there. Such a line is fitted as a peak of its own, the box widened past it (``edge_lines``).
EDGE_SPILL = 1.0      # detector widths: a family line this close beyond the box spills over 1 % of itself into it
EDGE_STRENGTH = 0.3   # of the family's strongest line group: weaker spills are left to the background (Ti Kβ read
                      # worse fitted apart on the 6.1 keV blanks, LSS_Reader2's measurement of 2026-12-02; Ti Kβ and
                      # Cr Kβ, at the edge of some of those boxes, are 0.20 and 0.13 of their strongest group)


def edge_lines(centre, x_range, family, beam_kev, noise_kev=0.12):
    """keV of the family's line groups just beyond the box ``x_range`` around the element's line ``centre``
    (#365): lines within 10 eV are one group (``round(keV, 2)``), at their intensity-weighted energy; a group is
    kept where it is at least ``EDGE_STRENGTH`` of the strongest group, its centre lies within ``EDGE_SPILL``
    detector widths (``detector_fwhm`` at ``centre``) outside an edge, and the box widened one width past it stays
    clear of the beam (the group plus a width at most the beam energy less the box's half-width: Cr Kβ on the
    broadest 6.1 keV blank would take the box into the elastic). [] without a family, a beam energy, a line or a
    box. The rule of ``tests/tools/xrf_escape_limits.edge_lines``, on the detector's width."""
    lines = family_lines(family, beam_kev) if family and beam_kev else []
    if not lines or centre is None or not x_range:
        return []
    lo, hi = min(x_range), max(x_range)
    fw = detector_fwhm(centre, noise_kev)
    ceiling = float(beam_kev) - max(abs(centre - lo), abs(hi - centre))
    groups = {}
    for _, e, i in lines:
        g = groups.setdefault(round(e, 2), [0.0, 0.0])
        g[0], g[1] = g[0] + e * i, g[1] + i
    top = max(i for _, i in groups.values())
    return sorted(ei / i for ei, i in groups.values() if i > 0 and i >= EDGE_STRENGTH * top and
                  (hi < ei / i <= hi + EDGE_SPILL * fw or lo - EDGE_SPILL * fw <= ei / i < lo) and
                  ei / i + fw <= ceiling)


def line_delta_chi2(x, fdata, templates, scale, ref, j, at=None):
    """How much the sum's line ``j``, as the sum's fit ``ref`` (``peaks.fit_series``' first result) found it,
    lowers the sum's χ²: the χ² of the same fit with that line replaced (``at`` (centre, FWHM): by a Gaussian of
    that width at that centre, the detector-width fit Fit lines compares with ``LINE_DELTA_CHI2``; None: by
    nothing, the background alone), the background polynomial and any other line at its fitted centre and width,
    every height linear, less ``ref``'s own; both over ``ref``'s window with the σ the sum was fitted with
    (``fdata`` and the escape ``templates`` at ``scale`` as ``fit_line_series`` gave them to ``fit_series``)."""
    from . import peaks
    Y = np.asarray([d[:, 1] for d in fdata], float)
    tot = Y.sum(axis=0)
    if templates is not None and scale:
        tot = tot - scale * np.asarray(templates, float).sum(axis=0)
    st = peaks.noise_sigma(tot, np.sqrt(np.sum(np.asarray([d[:, 2] for d in fdata], float) ** 2, axis=0)))
    lo, hi = ref.window
    w = (x >= lo) & (x <= hi) & np.isfinite(x) & np.isfinite(tot) & np.isfinite(st)
    xw, yw, sw = x[w], tot[w], st[w]
    free = float(np.sum(((yw - ref.model(xw)) / sw) ** 2))
    o = ref.options or peaks.FitOptions()
    u = (xw - ref.x0) / ref.xs
    cols = [peaks._profile(xw, p.centre, p.fwhm, p.eta, p.shape) for k, p in enumerate(ref.peaks) if k != j]
    if at is not None:
        cols.append(peaks._profile(xw, float(at[0]), float(at[1]), 0.0, 'gaussian'))
    cols += [u ** k for k in peaks.background_powers(o)]
    if not cols:
        return float(np.sum((yw / sw) ** 2)) - free
    A = np.column_stack(cols) / sw[:, None]
    coef, *_ = np.linalg.lstsq(A, yw / sw, rcond=None)
    return float(np.sum((yw / sw - A @ coef) ** 2)) - free


def fit_line_series(data, options, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True,
                    credible=True, limits_when_refused=True, progress=None, fallback=True, noise_set=None,
                    family=None, beam_kev=None, width_from_run=True, measured_noise=None, on_fit=None, on_xeray=None,
                    escape_scale=1.0, target=None, family_lines='none', family_ratios='table', rates=None,
                    n_elements=None, width_law=True):
    """Both line fits of a series of normalised spectra (``data``: arrays of
    energy, y, σ on one energy axis), F110 (owner, 2026-11-26): both fits
    and both errors are reported. Revised the same day by the owner: the
    reader's fit is the default (the value plotted, merged and exported),
    with its width from the sum, and XeRay is reported beside it.

    **Through the engine** (LSS_Reader2 #739 step 9b; the owner, 2026-12-17: "every option should combine with
    every other, one engine"): the reader's fit is the per-element engine's rung 0 (``elements.fit_lines_options``
    from these arguments, ``elements.fit_elements`` on the series as the sum alone). Fit lines' own chain, below,
    runs inside it (the check, the line test, the fallback, the limits, the width's error, by these same
    functions), and each point is solved by Fit lines' step, so every number Fit lines gave is unchanged
    (``tests/test_line_test.py`` holds the engine to the chain as it ran before, ``tests/fit_lines_chain.py``).
    'each' holds the engine's fits, the line first ('j' 0), the very objects ``on_fit`` is given; 'ref' has its
    line first too. Where the line was not the strongest peak of the series' sum, the other peaks now follow it, in
    the series fit's order. Only the refusals changed (below).

    - **The reader's fit** (``peaks.fit_series``): Poisson likelihood
      (``poisson``), the Si escape spectrum stripped first
      (``strip_escapes``; at Reed's fraction times ``escape_scale``, the
      scan's own scale from ``escape_scale()`` on an energy scan, #548),
      the line's position and width fitted on the sum
      of the series and held for every spectrum, which then gets its height
      and background. On the owner's real data this is the most accurate:
      49 of 192 conditions on real blanks (C66, pull SD 1.08) and 34 of 160
      with real line shapes on the 7-element detector (C69, bias −1.3 %).
      ``detector_width`` fixes the width at the detector model's instead
      (Fano, ``noise_kev``), at the element's line (``options.centres[0]``)
      or, when no energy is given, at the median centre of XeRay's fits
      (``width_at`` says which energy was used): best on the synthetic
      shootout (C65), but about 6 % low with real line shapes (C69) and far
      off where the real width differs from the model's (0.68 of the area
      on the synthetic XFNTR set, whose line is 1.65 × the model's width;
      0.74 over its whole ±0.6 keV box since #407).
      ``detector_width`` None (the default since 2026-12-01; the owner, #334):
      the detector's width for a single spectrum, whose own width the fit can
      only take from noise (fitbench phases 3–4: it helped on 84 of 96
      real-blank conditions and never hindered), and the width from the sum
      for a series, as before; True or False chooses either for any data.
    - **XeRay** (``xeray_fit``) on each spectrum as it is, in the window
      ``options.x_range`` around the element's line ``options.centres[0]``.

    **The window** (#407): with a box ``options.x_range`` and no ``options.window`` (0, Fit lines' own), the
    reader's fit uses the whole box: its window is set to reach both edges from the line asked for (from any
    point of the box when no line is given and one line is fitted, ``options.n_peaks`` 1; with no line given
    and another number of lines the window is left to ``peaks.fit_all``, since a window as wide as the box
    would fit every line found as one group). Before, ``peaks.fit_all`` took 3 × the peak search's first width
    estimate, which on the series' sum is well below the real FWHM: the sum was fitted over about ±1.1 FWHM
    instead of the box, its width came out wide, the areas high, with errors 2–3 × the box fit's. With the
    width fixed at the detector's the window was 3 × that width, already wider than Fit lines' box of ±2 widths,
    so those fits do not change; only a box wider than ±3 widths is now fitted whole, as asked.

    **The family's lines at the box's edge** (#365): with the element's line family ``family`` ('La L') and the
    beam energy ``beam_kev`` (keV), a strong line of the family just beyond the box (``edge_lines``: La L's Lβ1 on
    the broadest public 6.1 keV blank, 40 % of it inside the box) is fitted as a peak of its own, its centre and
    width free like the element's, and the box is widened to one detector width past it, for the reader's fit, the
    check, the escape's fit and the fallback (which puts it at the detector's width too). XeRay and the limits keep
    the box as given, with the one line. Without ``family`` or ``beam_kev`` (the default), or with no such line,
    nothing changes. ``edge_lines`` in the result says which were added.

    **The family's groups** (``family_lines``, ``family_ratios``: ``elements.ElementsOptions``' own, with its meaning;
    LSS_Reader2 #739 (c), the owner's choice of 2026-12-19, which the built-in presets pass): with 'window' the
    family's groups inside the box, and those just past it by card s99's rule (the box widened past them), are fitted
    beside the line, where the series' sum shows one of them (card s99's flag); their heights by ``family_ratios``
    ('free': each its own). The line test's series fit then fits them all on the widened box, as the edge lines
    above, the check the same, and the fallback holds them beside the line at their own detector widths; at each point
    they follow the line's centre at their table distances. Where no group is placed
    (no family or beam, none strong enough near the box, or the flag), the family's lines at the box's edge as above:
    the numbers are as with 'none', to the bit. 'edge' places the family's groups just beyond the box by Fit lines'
    rule (#365), its heights by ``family_ratios``. 'none' (the default): as above.

    **Target** (``target``, a family of the line table, 'Nd L'; LSS_Reader2 #738's A2, ``fitcore.target``): the
    element and family the user chose. It is the noise mask's family (below) in place of the one
    ``guess_family`` would guess from the line asked for; ``family``, where also given, stays the family whose lines
    at the box's edge are fitted, and the mask's. None (the default): as before.

    ``strip_escapes``: True ('strip', the default) takes the Si escape off at
    Reed's fraction and place (``strip_escape``); False ('none') leaves it;
    'fit' fits the escape's size and offset on the sum (``fit_escape``) and
    gives each spectrum's fit the escape as a free term; 'auto' does so only
    where the escape matters and stands apart from the line (``fit_escape``'s
    gate), else strips (#261: on the public 6.1 keV blanks Ti K's bias went
    from −3σ to within ±0.5σ, and the 9.2 and 10 keV blanks are unchanged;
    ``docs/notes/2026-12-02-escape-fit-and-limits.md``).

    ``credible`` (default): do not use the sum's shape when the line found in
    the sum cannot be the element's (``credible_line``, #259) or is another
    element's line, or the scatter peak, that the sum shows
    (``other_element_line``, #762, the owner's choices of 2026-12-24; the
    fallback then fits that element's lines in the box beside the asked one,
    ``other_lines_options``), nor, where its
    width was fitted and a line energy and a box are given, when its χ² is
    lower than the detector-width fit's (a Gaussian at the detector's width at
    the asked energy) by no more than ``LINE_DELTA_CHI2`` (``line_delta_chi2``;
    the owner's rule of 2026-12-04, LSS_Reader2 #441, #446: the sum's own shape
    only where the sum shows it, so that a series reads the same on every
    machine); XeRay is reported either way. Then, or when the sum shows no
    line at all:

    - **the fallback** (``fallback``, the default; #407, the owner 2026-12-01:
      "Refusal is not an option for fitting"), where a line energy and a box
      are given: every spectrum is fitted with the shape fixed, the detector's
      width (``detector_fwhm`` at ``noise_kev``) at the asked energy, over the
      box, with the same escape handling and weights (``_fallback_fits``): a
      signed area with its error, flagged by ``fallback`` (why: the check's
      words, or 'no line in the sum'; then what was done, and that the error
      is conditional on the detector's width, the width's own uncertainty not
      in it; 'noise not set: the width is assumed' where ``noise_set`` is
      False; where it sets aside the Fit options' shape, width or window);
      ``refused`` stays ''. ``ref`` is the sum fitted the same way,
      ``options`` and ``width_at`` say so. Where that fixed-shape fit does not
      describe the sum (its χ²/dof above ``FALLBACK_MISFIT_CHI2``), it runs at the
      line the sum's own fit found, if that fit does, else each spectrum's
      errors are times √(its χ²/dof) where above 1 (``fallback_kind``:
      'asked', 'centre' or 'scaled');
    - **where Fit lines gave no number before** (#739 step 9b; the owner: a fit
      never refuses; ``docs/OUTPUT_DECISIONS.md``, 2026-12-18): the line asked
      for outside the box widened by a detector width on either side (the area
      at the asked energy from what the box holds of the line, with the
      limits), the fallback's own fit giving no number, as an error of zero
      (each point at the detector's width at the asked energy, a zero error
      floored), and ``fallback`` False (the sum's line as its fit found it,
      not checked, else the line at the asked energy): a number, ``refused``
      '', the words in ``fallback`` and ``notes``, and Fit lines' old reason in
      ``fit_lines_refused``;
    - only missing input still gives no number (no line in the sum, and no
      line energy, no box, or no channel in the box): the reason in
      ``refused`` and ``ref.message``, as before #407;
    - either way, with ``limits_when_refused`` (default), each spectrum's line
      area at the detector's width and the asked energy with a 95 %
      Feldman–Cousins interval (``line_limits``, #261) beside: an upper
      limit, flagged as such, where the interval reaches zero.

    Returns dict(xeray=[XeRayFit], ref, each, j (the element's line in each
    reader fit), step, options (as used by the reader's fit), width_at
    (keV; None when the width was left free), refused ('' or why there is no
    number), fallback ('' or why the fallback ran and how), fallback_kind
    ('' or 'asked', 'centre', 'scaled'), escape (``fit_escape``'s
    result, or None when not tried), escape_mode, escape_scale (#548: the
    factor on Reed's fraction the strip used, ``escape_scale``' argument;
    1.0 where nothing was stripped or the escape was fitted), limits ([] unless the sum's
    line was not used, or where the line asked for is outside the box;
    ``line_limits``' rows), width_err (#420: per spectrum, the area's error
    from the uncertainty of the sum's width, ``width_errors``, in the units
    of ``each``'s areas and kept apart from their ``area_err``: common to the
    series; None where the width was not fitted on the sum: the fallback, the
    detector's width, a fixed ``options.fwhm``, or no number; since #459 the
    fallback and the detector's width have it too where that width was
    measured from the run)), edge_lines ([keV] of the family's lines
    fitted as peaks of their own, #365; [] where none), noise (#459, below), delta_chi2
    (``line_delta_chi2`` of the sum's line against the detector-width fit,
    compared with ``LINE_DELTA_CHI2``; None where it was not computed: no
    check, the width not fitted, no line energy or box, no line in the sum, or
    a line ``credible_line`` refused), fit_lines_refused ('' or, where Fit lines
    before #739 step 9b gave no number, its reason; #739 step 9b), notes (the
    engine's words on the line test, the fallback and the noise; [] with no
    number).

    ``noise_set``: True where the user has set the detector's noise
    (``noise_was_set``; None, the default: a ``noise_kev`` other than 0.12
    counts as set).

    **The detector's width from the run** (#459; the owner, 2026-12-04): with ``width_from_run`` (the default),
    the beam energy ``beam_kev`` given and the noise not set, the noise is measured from the elastic peak's width
    on the series' sum (``measure_run_noise``: ``measure_noise`` with the lines asked for and their ``family``'s
    fitted beside the elastic) and, where the measurement is used, it replaces ``noise_kev`` for every detector width
    Fit lines takes:
    the single spectrum's fixed width, the line check, the family's lines at the box's edge, the escape's fit, the
    fallback and the limits. A width fitted on the sum is not changed. Where the line is read at that measured
    width (the fallback, or ``detector_width``), ``width_err`` holds the areas' error from the width's own
    uncertainty (``measured_fwhm_err``: the elastic's FWHM error, the model's spread and the Fano factor's over the
    distance from the elastic; ``width_errors``). With ``noise_set`` False a ``noise_kev`` passed in is not a set
    noise: it too is replaced by the run's width wherever the beam is given and the measurement is used. The
    result's ``noise`` says what was used: dict(kev, source ('set': the noise set; 'run': measured from the run;
    'given': a ``noise_kev`` other than the default 0.12 keV, passed with ``noise_set`` False and not replaced;
    'default': 0.12 keV), measured (``measure_noise``'s result, or None where it was not tried)). Without
    ``beam_kev``, with the noise set, or with ``width_from_run`` False, nothing changes. ``measured_noise``: a
    ``measure_run_noise`` result for these ``data``, ``options`` and ``family``, used instead of measuring again
    (``fit_line_series_recommended`` measures once for all the fits it tries).

    ``progress`` (an ``lss_core.progress.Progress``, #398): stepped once per spectrum in each part (XeRay, the
    reader's fit, the fallback, the limits), the parts weighted by their share of the time; ``Cancelled`` is
    raised between spectra once it is cancelled. The result does not depend on it.

    ``on_xeray`` and ``on_fit`` (functions, or None; for LSS_Reader2's Fit lines, which draws each fit as it comes
    in, 2026-12-08): ``on_xeray(k, fit)`` with spectrum ``k``'s ``XeRayFit`` as soon as it is made, and ``on_fit(k,
    fit)`` with its reader's fit at point ``k`` once it is made, the very object ``each[k]`` holds (#739 step 9b: once
    per point, the final fit; before, the series' fit and then the fallback's each called it). They show progress
    only: the returned ``each`` and ``xeray`` are the result, which does not depend on them.

    ``rates`` and ``n_elements`` (#739, width law C; the owner, 2026-12-20): each spectrum's output rate (counts per
    second; a multi-element detector's sum: its elements' weighted by their counts in the box) and the detector's
    number of elements. Where the fit holds the line's width (the fallback; the detector's width), it holds it by the
    law in the rate, FWHM^2 = n^2 + c E + b r, at each spectrum's rate; the level n by default 0.090 keV on a detector
    of more than one element where the rates are known, else 0.12 keV. None: no rate term (the widths held at the
    level as it is, and the width 'detector' on a series the series' own, as with the rates). ``width_law`` (the
    law's switch, "Line width follows the count rate"; the owner, 2026-12-21: optional, on by default): False holds
    every width as before the law (``rates`` and ``n_elements`` are then not read for it, and the width 'detector' on a
    series is the detector's at the noise), ``ElementsOptions.width_law``."""
    import dataclasses
    from . import elements as E
    prog = ensure(progress)
    prog.start(100, 'Fitting lines')
    n_spectra = len(data)
    x = np.asarray(data[0], float)[:, 0]
    step = float(np.median(np.abs(np.diff(x))))
    centre = options.centres[0] if options.centres else None
    xr = []
    with prog.stage(55, n_spectra, 'XeRay fits') as sp:
        for k, d in enumerate(data):
            xr.append(xeray_fit(x, d[:, 1], d[:, 2], options.x_range, centre))
            if on_xeray is not None:
                on_xeray(k, xr[-1])
            sp.step()
    data = [np.asarray(d, float) for d in data]
    if detector_width is None:                        # #334: the detector's width for one spectrum
        detector_width = n_spectra == 1
    at = None
    if detector_width and centre is None:             # no line asked for: at XeRay's median centre
        found = [f.centre for f in xr if f.ok]
        at = float(np.median(found)) if found else None
    eo = E.fit_lines_options(options, poisson=poisson, detector_width=bool(detector_width), noise_kev=noise_kev,
                             strip_escapes=strip_escapes, credible=credible, limits_when_refused=limits_when_refused,
                             fallback=fallback, noise_set=noise_set, family=family, beam_kev=beam_kev,
                             width_from_run=width_from_run, escape_scale=escape_scale, target=target,
                             detector_at_kev=at, family_lines=family_lines, family_ratios=family_ratios,
                             sum_rates=rates, n_elements=n_elements, width_law=width_law)
    point = None if on_fit is None else (lambda k, pf: on_fit(k, pf.total))
    try:
        with prog.stage(45, text='Line fits') as sp:
            fe = E.fit_elements([], data, eo, progress=sp, on_point=point, measured_noise=measured_noise)
    except E.LineTestStop as stop:                    # no line, and nothing to fall back on: no number, the reason
        r = stop.record
        prog.finish()
        ref = r['ref']
        if ref is not None and ref.ok:                # the sum's line was found, then refused
            ref = dataclasses.replace(ref, ok=False, message=r['refused'])
        mode = escape_mode(strip_escapes)
        return dict(xeray=xr, ref=ref, each=[], j=None, step=step, options=r['options'], width_at=r['width_at'],
                    refused=r['refused'], fallback='', fallback_kind='', escape=r['escape'], escape_mode=mode,
                    limits=[], escape_scale=float(escape_scale) if _stripped(mode, r['escape']) else 1.0,
                    width_err=None, edge_lines=r['edge_lines'], delta_chi2=r['delta_chi2'], noise=r['noise'],
                    fit_lines_refused=r['refused'], notes=[], sum_dips=None)
    prog.finish()
    return engine_result(fe, xr, step, strip_escapes, escape_scale)


def _stripped(mode, escape):
    """Whether the result's ``escape_scale`` is the strip's: 'strip' and 'auto' (as before), and 'fit' where the
    escape was not used (none under the box, or the guard, #739), so that the result says the scale the spectra
    were stripped at."""
    return mode in ('strip', 'auto') or (mode == 'fit' and not (escape or {}).get('used'))


def engine_result(fe, xeray, step, strip_escapes=True, escape_scale=1.0):
    """``fit_line_series``' dict from an engine run ``fe`` (an ``elements.ElementsFit``; LSS_Reader2 #739 step 9b:
    rung 0's, and ``fitcore.model``'s for its other models), with XeRay's fits ``xeray``, the channel width ``step``
    and the escape as asked (``strip_escapes``, ``escape_scale``). 'each' is the engine's sum at each point
    (``ElementsFit.total``), the line first ('j' 0); 'ref' the series fit of the sum (``ElementsFit.series_ref``),
    its line first too. With the line test the record gives 'options', 'width_at', 'fallback', 'fallback_kind',
    'limits', 'width_err', 'edge_lines', 'delta_chi2', 'noise', 'notes' and 'sum_dips' (``sum_dips``: where the
    sum's model goes below zero, or None); 'refused' is '' (there is a number), and
    where Fit lines gave no number before 9b, 'fit_lines_refused' holds its reason and 'fallback' the words (with
    the fallback off: that the number is the unchecked fit). Without it (``line_test`` 'off') the run's own options,
    shape and noise."""
    import dataclasses
    from .elements import UNCHECKED
    lt = fe.line_test or {}
    eo = fe.options
    mode = escape_mode(strip_escapes)
    ref, jr = fe.series_ref, lt.get('j')
    if ref is not None and jr:                        # the line first, as in each point's fit
        ref = dataclasses.replace(ref, peaks=[ref.peaks[jr]] + [p for i, p in enumerate(ref.peaks) if i != jr])
    fallback = lt.get('fallback', '')
    if lt.get('unchecked'):                           # the fallback off: say the number is the unchecked fit
        fallback = next((n for n in lt.get('notes', ()) if n.startswith(UNCHECKED)), UNCHECKED)
    if 'width_at' in lt:
        width_at = lt['width_at']
    else:
        width_at = float(fe.shape[0]) if eo.width == 'detector' else None
    noise = lt.get('noise') or dict(kev=float(eo.noise_kev), source='set' if eo.noise_set else 'given', measured=None)
    each = list(fe.total)
    return dict(xeray=xeray, ref=ref, each=each, j=0 if each else None, step=float(step),
                options=lt.get('options') or eo.line_options, width_at=width_at, refused='', fallback=fallback,
                fallback_kind=lt.get('fallback_kind', ''), escape=(fe.series or {}).get('escape'), escape_mode=mode,
                limits=list(lt.get('limits') or []),
                escape_scale=float(escape_scale) if _stripped(mode, (fe.series or {}).get('escape')) else 1.0,
                width_err=lt.get('width_err'), edge_lines=list(lt.get('edge_lines') or []),
                delta_chi2=lt.get('delta_chi2'), noise=noise, fit_lines_refused=lt.get('refused', ''),
                notes=list(lt.get('notes') or []), held_width_law=(fe.series or {}).get('held_width_law'),
                sum_dips=lt.get('sum_dips'))


FAMILY_GUESS_KEV = 0.05      # the family of the line asked for: its strongest line within this of it (#459's mask)


def family_rows(key, beam_kev):
    """``family_lines`` of ``key`` under a ``beam_kev`` beam; for a K family whose edge the beam is above but whose
    lowest tabulated beam it is below (Zn K: its edge at 9.659 keV, its first beam 9.8 keV; Fe K: 7.112 and 8.5
    keV), the lines at that lowest beam: a K line's energy and share of its family do not depend on the beam above
    the K edge. #459. An L family needs no such step: its rows begin 0.1 eV above its L3 edge (#548)."""
    rows = family_lines(key, beam_kev)
    if rows or not key or not str(key).endswith(' K') or not beam_kev:
        return rows
    entry = _FAMILY_LINES.get(key)
    if entry is None or not float(beam_kev) > entry['edge']:
        return []
    low = min(entry['beams'], key=float)
    return [(str(n), float(e), float(i)) for n, e, i in entry['beams'][low]]


def guess_family(centre, beam_kev, tolerance=FAMILY_GUESS_KEV):
    """The family ('Zn K') of ``data/family_lines.json`` whose strongest line under a ``beam_kev`` beam
    (``family_rows``) lies nearest ``centre`` (keV), within ``tolerance``; None where none does."""
    if centre is None or not beam_kev:
        return None
    family_lines('Ca K', beam_kev)                    # loads the table
    best = None
    for key in sorted(_FAMILY_LINES):
        rows = family_rows(key, beam_kev)
        if not rows:
            continue
        e = max(rows, key=lambda r: r[2])[1]
        d = abs(e - float(centre))
        # the nearest family wins; on an exact tie the first in the table's sorted keys. Two families' strongest
        # lines lie within the tolerance of each other in the table: Co Kα1 (6.9303 keV) and Er Lα1 (6.9486), and
        # above Pb's L3 edge As Kα1 (10.5436) and Pb Lα1 (10.5512): a line asked for between them takes the nearer,
        # so a caller who knows the element passes ``family`` instead
        if d <= tolerance and (best is None or d < best[0]):
            best = (d, key)
    return best[1] if best else None


def measure_run_noise(x, data, beam_kev, options, family=None):
    """``measure_noise`` on the sum of the series ``data`` (arrays of energy, y, σ on the axis ``x``; their σ in
    quadrature), its known ``lines`` the lines asked for (``options.centres``) and the lines of at least 1 % of
    ``family`` (``family_rows``; where none is given, the family the first line asked for belongs to,
    ``guess_family``: Zn Kβ at 9.57 keV lies under a 10 keV beam's Compton peak). #459. Where one of those lines
    lies on the elastic, the words say which, and for a guessed family that the family can be given."""
    tot = np.sum([np.asarray(d, float)[:, 1] for d in data], axis=0)
    st = np.sqrt(np.sum([np.asarray(d, float)[:, 2] ** 2 for d in data], axis=0))
    lines = [float(c) for c in (options.centres or ())]
    words = {round(c, 6): ('the line asked for', SET_NOISE) for c in lines}
    fam = family or guess_family(lines[0] if lines else None, beam_kev)
    if fam:
        todo = SET_NOISE if family else ('%s is the family guessed from the line asked for: give the family if the '
                                         'element is another, or %s' % (fam, SET_NOISE))
        for n, e, i in family_rows(fam, beam_kev):
            if i >= 0.01:
                lines.append(e)
                words.setdefault(round(e, 6), ('%s\'s %s line' % (fam, n), todo))
    return measure_noise(x, tot, beam_kev, st, lines=lines, line_words=words)


# #420: the width's step in width_errors is capped at this fraction of the fitted width. Uncapped (±σ_w, the lower
# width clamped at 0.3 w), the term over-covers where the sum's width is barely determined: on the public blanks'
# series with σ_w ≥ 0.5 of the model's width, RMS pull 0.57 and 97 % within ±1σ; capped at 0.25, 0.78 and 88 %.
# Below σ_w = 0.25 w nothing changes (docs/notes/2026-12-04-width-error-column.md).
WIDTH_ERR_CAP = 0.25


def width_errors(x, fdata, templates, scale, o, ref, j, poisson):
    """#420: each spectrum's line area error from the uncertainty of the width fitted on the series' sum
    (``fit_line_series``' ``width_err``; the owner, 2026-12-04: its own column, not folded into each error).

    The series is refitted twice with the sum's shape held (``peaks.fit_series(reference=)``: centres, shapes and
    the other lines' widths as fitted), the element's line (``ref.peaks[j]``) at w + s and at w − s, where w is the
    sum's FWHM and s its error σ_w, capped at ``WIDTH_ERR_CAP`` × w; the term is half the change of each area, in
    the units of ``each``'s areas. No area moves.

    It is common to the series: every spectrum's area moves the same way with the width, so it cancels in ratios
    and trends within one series, and adds (in quadrature with each spectrum's own error) to a single number or a
    comparison with another series. The centre's uncertainty is not in it. Zeros where σ_w is zero; NaN where it is
    not finite (the width's error unknown)."""
    import dataclasses
    from . import peaks
    p = ref.peaks[j]
    n = len(fdata)
    sw = float(p.fwhm_err)
    if not np.isfinite(sw):
        return [float('nan')] * n
    s = min(sw, WIDTH_ERR_CAP * float(p.fwhm))
    if s <= 0:
        return [0.0] * n

    def areas(fw):
        r = dataclasses.replace(ref, peaks=[dataclasses.replace(q, fwhm=fw) if k == j else q
                                            for k, q in enumerate(ref.peaks)])
        _, each = peaks.fit_series(x, [d[:, 1] for d in fdata], [d[:, 2] for d in fdata], o,
                                   weights='poisson' if poisson else 'data', templates=templates,
                                   template_scale=scale, reference=r)
        return np.array([e.peaks[j].area for e in each])

    return [float(v) for v in 0.5 * np.abs(areas(p.fwhm + s) - areas(p.fwhm - s))]


# the fallback's fixed-shape fit of the sum with a χ²/dof above this does not describe it (peaks.MISFIT_CHI2's 10).
# Not a p-value: the public real blanks' own backgrounds, with no line, give the sum's fit a χ²/dof above 2 in 55 % of
# the series that fall back and up to 21 (E6.1-d; 523 series, #407 review), so a p-value acts on background structure
# the box's quadratic does not follow; a strong line off the asked energy gives thousands (3128 in the review's case).
FALLBACK_MISFIT_CHI2 = 10.0
NOISE_KEV_DEFAULT = 0.12    # keV: fit_line_series' default detector noise; a noise other than it counts as set
OUTSIDE_BOX = ('the line asked for (%.4g keV) is outside the box (%.4g to %.4g keV, with one detector width either '
               'side): no fallback number, and no limits')


def _in_box(centre, x_range, noise_kev):
    """True when ``centre`` lies within the box ``x_range`` widened by one detector width (``detector_fwhm``) on
    either side: outside it the fallback's line has almost nothing of itself in the box and reads 0 ± 0."""
    fw = detector_fwhm(centre, noise_kev)
    return min(x_range) - fw <= centre <= max(x_range) + fw


def _misfit(r):
    """True where the linear fit ``r`` (``peaks.fit_series``' FitResult: Pearson χ² at the fitted model's variance
    for Poisson weights) does not describe its data: χ²/dof above ``FALLBACK_MISFIT_CHI2`` (or not finite)."""
    c = float(r.chi2_dof)
    return not (np.isfinite(c) and c <= FALLBACK_MISFIT_CHI2)


def _times_sqrt_chi2(r):
    """FitResult ``r`` with each peak's height and area errors times √(χ²/dof) where that is above 1."""
    import dataclasses
    f = float(np.sqrt(r.chi2_dof)) if np.isfinite(r.chi2_dof) and r.chi2_dof > 1 else 1.0
    if f == 1.0:
        return r
    return dataclasses.replace(r, peaks=[dataclasses.replace(p, height_err=p.height_err * f, area_err=p.area_err * f)
                                         for p in r.peaks])


def edge_options(options, family, beam_kev, noise_kev):
    """#365, the family's lines at the box's edge (``fit_line_series``' ``family`` and ``beam_kev``; LSS_Reader2 #739
    step 8: the per-element fit's line test calls it too): ``options`` (``peaks.FitOptions``) with each strong line of
    ``family`` just beyond the box (``edge_lines``, not within half a detector width of a line asked for) appended to
    its centres as a peak of its own, and the box widened to one detector width (``detector_fwhm`` at ``noise_kev``)
    past it. Returns (the options, [keV] of the lines added); without ``family``, ``beam_kev``, a line asked for or a
    box, or with no such line, the options as given and []."""
    import dataclasses
    centre = options.centres[0] if options.centres else None
    edges = []
    if family and beam_kev and centre is not None and options.x_range:
        fw = detector_fwhm(centre, noise_kev)
        edges = [e for e in edge_lines(centre, options.x_range, family, beam_kev, noise_kev)
                 if all(abs(e - float(c)) > 0.5 * fw for c in options.centres)]
        if edges:
            lo, hi = min(options.x_range), max(options.x_range)
            for e in edges:
                lo, hi = min(lo, e - fw), max(hi, e + fw)
            options = dataclasses.replace(options, x_range=(lo, hi), centres=tuple(options.centres) + tuple(edges),
                                          n_peaks=options.n_peaks + len(edges))
    return options, edges


def line_test_refusal(ref, j, fw, delta_chi2, centre):
    """The words of the line test's refusal (``LINE_DELTA_CHI2``; the owner's rule, #441, #446): the sum's line
    ``j`` of ``ref`` lowers the chi2 by only ``delta_chi2`` against a line at the detector's width ``fw`` at the
    asked ``centre``. ``fit_line_series`` and the per-element fit's line test (LSS_Reader2 #739 step 8) say the
    same."""
    return ('the line found in the sum (%.4g keV, %.3g keV wide, %.2f x the detector\'s %.3g keV) '
            'lowers its chi2 by %.3g against the line at the detector\'s width at the asked %.4g keV, '
            'not more than %g (about 5 sigma): its shape is not shown to differ from the detector\'s'
            % (ref.peaks[j].centre, ref.peaks[j].fwhm, ref.peaks[j].fwhm / fw, fw, delta_chi2, centre,
               LINE_DELTA_CHI2))


FALLBACK_ETA = 0.5    # a pseudo-Voigt fallback's Lorentzian share where its fit on the sum fails (the fit's own start)


def fallback_shape(x, options, e, noise_kev, rate_mcps=0.0, series_rate_mcps=None, eta=None):
    """The fallback's fixed shape at the energy ``e`` (``_fallback_fits``; LSS_Reader2 #739 step 8: the per-element
    fit's line test calls it too): the options it fits with (the Fit options' own core, ``options.shape``, since the
    owner's answer of 2026-12-19 (#739: "the fallback keeps the user's core"; a Gaussian whatever the core before), of
    the detector's width, ``detector_fwhm`` at ``noise_kev``, at ``e``, any other line asked for inside the box
    ``options.x_range`` at its own detector width, the centres held, the window from ``e`` to both edges of the box)
    and the shape (``peaks.FitResult``, its peaks' heights and areas 0, the centres given and so with no error, over
    the box's channels of ``x``). ``eta``: a pseudo-Voigt's Lorentzian share (``_fallback_eta``; None:
    ``FALLBACK_ETA``). Returns (options, shape). #739, width law C: the line's width at the rate ``rate_mcps``
    (Mcps), the other lines' at the series' rate ``series_rate_mcps`` (the same where None): ``noise_kev`` is then
    the law's level."""
    import dataclasses
    from . import peaks
    lo, hi = min(options.x_range), max(options.x_range)
    w = (x >= lo) & (x <= hi) & np.isfinite(x)
    xw = x[w]
    others = [float(c) for c in options.centres[1:] if lo <= c <= hi]
    lines = [float(e)] + others
    reach = max(abs(e - lo), abs(hi - e))
    r_o = rate_mcps if series_rate_mcps is None else series_rate_mcps
    widths = [detector_fwhm(e, noise_kev, rate_mcps=rate_mcps)] + [detector_fwhm(c, noise_kev, rate_mcps=r_o)
                                                                    for c in others]
    core = options.shape if options.shape in peaks.SHAPES else 'gaussian'
    share = {'gaussian': 0.0, 'lorentzian': 1.0}.get(core, FALLBACK_ETA if eta is None else float(eta))
    o = dataclasses.replace(options, shape=core, fwhm=widths[0], fix_centres=True,
                            n_peaks=len(lines), centres=(float(e),) + tuple(options.centres[1:]), window=reach)
    pk = [peaks.Peak(c, float('nan'), wc, 0.0, 0.0, 0.0, 0.0, 0.0, core, share)
          for c, wc in zip(lines, widths)]        # #627: a given centre, never fitted: no error, not an exact 0.0
    shape = peaks.FitResult(pk, np.zeros(0), float(0.5 * (xw.min() + xw.max())),
                            float(max(0.5 * (xw.max() - xw.min()), 1e-300)), float('nan'),
                            (float(xw.min()), float(xw.max())), int(w.sum()), True, '', o)
    return o, shape


def _fallback_eta(x, fdata, options, e, noise_kev, rate_mcps=0.0):
    """A pseudo-Voigt fallback's Lorentzian share (the fallback keeps the user's core, #739, the owner 2026-12-19):
    fitted on the series' sum (``fdata`` added, their sigma in quadrature) with the centres and widths held as
    ``fallback_shape`` holds them at ``e`` (width law C: at the series' rate ``rate_mcps``, ``noise_kev`` the law's
    level), its heights and background free (least squares); ``FALLBACK_ETA`` where that fit fails or finds no line.
    Returns (the share, words)."""
    from . import peaks
    o, _shape = fallback_shape(x, options, e, noise_kev, rate_mcps)
    y = np.sum([np.asarray(d, float)[:, 1] for d in fdata], axis=0)
    s = np.sqrt(np.sum([np.asarray(d, float)[:, 2] ** 2 for d in fdata], axis=0))
    try:
        r = peaks.fit(x, y, s, o)
    except Exception:                                  # the share only: never let it stop the fallback
        r = None
    if r is None or not r.ok or not r.peaks or not np.isfinite(r.peaks[0].eta) or not r.peaks[0].height > 0:
        return FALLBACK_ETA, "the pseudo-Voigt's Lorentzian share %g (its fit on the sum found no line)" % FALLBACK_ETA
    eta = float(r.peaks[0].eta)
    return eta, "the pseudo-Voigt's Lorentzian share %.3g, fitted on the sum at the fallback's centre and width" % eta


def _fallback_fits(x, fdata, templates, options, centre, noise_kev, poisson, why, progress=None, found_at=None,
                   noise_set=None, measured=None, on_fit=None, rates_mcps=None, series_rate_mcps=None,
                   n_elements=None):
    """Fit lines' fallback (#407; xrf-fitbench's never-refuse rung, its PR #4, in its simplest form), where
    the sum's line is not credible (#259) or the sum shows none: every spectrum fitted with the shape fixed, the
    Fit options' core (a Gaussian before the owner's answer of 2026-12-19, #739; a pseudo-Voigt's share fitted on
    the sum, ``_fallback_eta``) of the detector's width (``detector_fwhm`` at ``noise_kev``) at each asked line, the
    element's
    (``centre``) first and any other ``options.centres`` inside the box, over the whole box ``options.x_range``,
    with ``options.background`` and, when given, the escape ``templates`` as a free term (the spectra
    ``fdata`` as ``fit_line_series`` prepared them: stripped, or not). The heights are linear
    (``peaks.fit_series(reference=)``, Poisson where ``poisson``), so an area may come out negative: its sign
    and error are kept, never clipped. Each spectrum's error is conditional on the detector's width. Where that
    width was measured from the run (``measured``, ``measure_noise``'s result, used; #459), the width's own
    uncertainty is carried apart, in ``fit_line_series``' ``width_err``, and the words say so; otherwise it is in no
    error (``noise_set`` False then adds that the width is an assumption, and why the run's width was not used).

    **The fit of the sum is read** (#407 review): where its χ²/dof is above ``FALLBACK_MISFIT_CHI2``, the fixed
    shape does not describe the sum (a strong line off the asked energy, a line far wider than the detector's).
    Then, where the sum's own fit found a line inside the box (``found_at``, the line the check refused), the
    fallback runs there, at the detector's width at that energy, if that fit describes the sum (and better than at
    the asked energy); else it stays at
    the asked energy and each spectrum's errors are times √(its χ²/dof) where that is above 1 (never below:
    fit-statistics-pitfalls 4).

    **The width by the law in the rate** (#739, width law C; the owner, 2026-12-20): the width is
    ``detector_fwhm`` at the law's level (``held_level``: the noise as set, given or measured from the run, the last
    moved to no rate; by default 0.090 keV on a detector of more than one element, ``n_elements``, else 0.12 keV)
    and, with ``rates_mcps`` (one rate per spectrum, Mcps: the sum's, its elements' weighted by their counts),
    each spectrum's line at its own rate and the sum's, and the other lines', at the series' rate
    (``series_rate_mcps``; where None, ``series_rate`` over the box). With neither, the width is the detector's at
    the noise, as before.

    Returns (sum's FitResult, [FitResult], j, the options used, the words of ``fit_line_series``' ``fallback``,
    the energy the width was taken at, the kind: 'asked', 'centre' or 'scaled'), or a string (why there is no
    number) when the box holds too few channels or an error comes out zero or not finite."""
    import dataclasses
    from . import peaks
    lo, hi = min(options.x_range), max(options.x_range)
    w = (x >= lo) & (x <= hi) & np.isfinite(x)
    nb = len(peaks.background_powers(options))
    others = [float(c) for c in options.centres[1:] if lo <= c <= hi]
    if w.sum() < 1 + len(others) + nb + 2:
        return 'the box holds too few channels (%d) for the fallback\'s fit' % int(w.sum())
    given = abs(float(noise_kev) - NOISE_KEV_DEFAULT) > 1e-12
    if noise_set is None:
        noise_set = given
    run = measured is not None and bool(measured.get('used'))
    source = 'run' if run else 'set' if noise_set else 'given' if given else 'default'
    r, r_w = None, 0.0                                # #739, width law C: each spectrum's rate and the series'
    if rates_mcps is not None:
        r = np.asarray(rates_mcps, float).ravel()
        if len(r) != len(fdata):
            raise ValueError('rates_mcps: %d rates for %d spectra' % (len(r), len(fdata)))
        ok = np.isfinite(r) & (r >= 0)
        r_w = float(series_rate_mcps) if series_rate_mcps is not None else \
            series_rate(fdata, (lo, hi), np.where(ok, r, 0.0))
        r = np.where(ok, r, r_w)
    level, level_words = held_level(noise_kev, source, n_elements, None if r is None else r_w)
    xw = x[w]
    prog = ensure(progress)
    prog.start(3)

    shares = {}

    def at(e, sp):
        eta = None
        if options.shape == 'pseudo-voigt':           # the fallback keeps the user's core (#739, the owner 2026-12-19)
            eta, shares[e] = _fallback_eta(x, fdata, options, e, level, r_w)
        o, shape = fallback_shape(x, options, e, level, r_w, eta=eta)
        refs = None if r is None else [fallback_shape(x, options, e, level, float(rk), r_w, eta=eta)[1] for rk in r]
        return peaks.fit_series(x, [d[:, 1] for d in fdata], [d[:, 2] for d in fdata], o,
                                weights='poisson' if poisson else 'data', templates=templates, progress=sp,
                                reference=shape, on_fit=on_fit, references=refs) + (o,)

    def width_words(e):
        if r is None:
            return 'the detector\'s width (%.3g keV)' % detector_fwhm(e, level)
        ws = [detector_fwhm(e, level, rate_mcps=float(rk)) for rk in r]
        return ('the detector\'s width by the law in the rate (%.3g keV at the series\' rate, %.3g Mcps; %.3g to '
                '%.3g keV over the spectra, each at its own rate; #739, width law C)'
                % (detector_fwhm(e, level, rate_mcps=r_w), r_w, min(ws), max(ws)))

    with prog.stage(2, text='Fallback fits') as sp:
        ref, each, o = at(float(centre), sp)
    e_used, kind = float(centre), 'asked'
    fw = detector_fwhm(centre, level, rate_mcps=r_w)
    how = ('each spectrum fitted with the line at %s and the asked energy (%.4g keV)' % (width_words(centre), centre))
    if _misfit(ref):                                  # the fixed shape does not describe the sum: read it
        bad = 'the fit at the asked %.4g keV does not describe the sum (chi2/dof %.3g, above %g)' % (
            centre, ref.chi2_dof, FALLBACK_MISFIT_CHI2)
        moved = None
        if found_at is not None and lo <= found_at <= hi and abs(found_at - centre) > 1e-9:
            with prog.stage(1, text='Fallback fits') as sp:
                moved = at(float(found_at), sp)
        if moved is not None and not _misfit(moved[0]) and moved[0].chi2_dof < ref.chi2_dof:
            ref, each, o = moved
            e_used, kind = float(found_at), 'centre'
            fw = detector_fwhm(found_at, level, rate_mcps=r_w)
            how = ('%s, so each spectrum fitted with the line at %s at the sum\'s line, '
                   '%.4g keV (%+.3g keV from the asked energy; chi2/dof there %.3g)'
                   % (bad, width_words(found_at), found_at, found_at - centre, moved[0].chi2_dof))
        else:
            kind = 'scaled'
            ref = _times_sqrt_chi2(ref)
            each = [_times_sqrt_chi2(r) for r in each]
            how = ('%s%s, so each spectrum\'s error is times the square root of its own chi2/dof where above 1: '
                   'the line at %s and the asked energy'
                   % (bad, ', nor at the sum\'s line at %.4g keV (chi2/dof %.3g)' % (found_at, moved[0].chi2_dof)
                      if moved is not None else '', width_words(centre)))
    set_aside = []
    if options.fwhm and abs(options.fwhm - fw) > 1e-9 * fw:
        set_aside.append('width (%.3g keV)' % options.fwhm)
    if options.window and options.window < max(abs(e_used - lo), abs(hi - e_used)) - 1e-12:
        set_aside.append('window (+-%.3g keV)' % options.window)
    if measured is not None and measured.get('used'):     # #459: the width measured from the run
        own = 'the width\'s own uncertainty, measured, is in width_err'
        noise_words = ('; the detector\'s width from the run: noise %.3g keV, from the elastic peak\'s width on the '
                       'sum (#459)' % noise_kev)
    else:
        own = 'the width\'s own uncertainty is not in it'
        noise_words = '' if noise_set else '; noise not set: the width is assumed%s' % (
            ' (not measured from the run: %s)' % measured['why'] if measured is not None else '')
    core = options.shape if options.shape in ('lorentzian', 'pseudo-voigt') else 'gaussian'
    if core != 'gaussian':                             # the user's core kept (#739, the owner 2026-12-19)
        share = ' (%s)' % shares[e_used] if e_used in shares else ''
        how += '; the line a %s, the Fit options\' core%s' % (core, share)
    if level_words:                                   # #739, width law C: the level is not the noise as it is
        noise_words += '; %s (#739, width law C)' % level_words
    words = '%s; %s, its area by %s with its sign; its error is conditional on that width (%s)%s%s (#407)' % (
                why, how, 'Poisson likelihood' if poisson else 'weighted least squares', own, noise_words,
                '; it sets aside the Fit options\' %s: a %s over the whole box' % (', '.join(set_aside),
                                                                                   'Gaussian' if core == 'gaussian'
                                                                                   else core)
                if set_aside else '')
    dips = sum_dips(ref, x, fdata)                    # #762's follow-up: a model below zero is said
    if dips:
        words += '; ' + dip_words(dips, templates is not None)
    prog.finish()
    errs = [r.peaks[0].area_err for r in each]
    if not each or not all(np.isfinite(e) and e > 0 for e in errs):
        return ('the fallback\'s error came out zero or not finite (%d of %d spectra): the box holds too little of '
                'the line' % (sum(not (np.isfinite(e) and e > 0) for e in errs), len(errs)))
    msg = 'fallback: ' + words
    ref = dataclasses.replace(ref, message=msg)
    each = [dataclasses.replace(r, message='%s; %s' % (r.message, msg)) for r in each]
    return ref, each, 0, o, words, e_used, kind


# ---- the fit method chosen from the conditions (fitbench phase 6, task 4; on by default, LSS_Reader2 #485) ----

RULES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'fit_rules.json')
RECOMMEND_TYPES = ('time_series', 'single_spectrum', 'xfntr', 'detection_limit')
# the bench's ids of the reader's own fits (xrf-fitbench's fitbench/methods.py, fitstudies/xrf_shootout.reader_fit) as
# fit_line_series options; '+credible' adds the check of the sum's line (credible_line) and, where the width is
# free, the line test (line_delta_chi2, LINE_DELTA_CHI2); '+fallback' (a free width only; xrf-fitbench #31) is the
# same, with the fallback's number kept where they refuse (``keeps_fallback``): the fit as Fit lines runs it
READER_FITS = {
    'fit_data': dict(poisson=False, detector_width=False, strip_escapes=False),
    'p1': dict(poisson=True, detector_width=False, strip_escapes=False),
    'p1p2': dict(poisson=True, detector_width=True, strip_escapes=False),
    'p1p3': dict(poisson=True, detector_width=False, strip_escapes=True),
    'p1p2p3': dict(poisson=True, detector_width=True, strip_escapes=True),
}
_ENGINE_WORDS = {
    'bayes': "the Bayesian fit, which lives in the fit bench (xrf-fitbench's engines/xrf_bayes.py) and is not "
             'ported to the reader',
    'template': "the template fit, which lives in the fit bench (xrf-fitbench's engines/xrf_template.py) and is not "
                'ported to the reader',
    'sherpa': 'Sherpa, which is not part of the reader',
    'pymca': 'a tuned PyMca fit of the bench, which the reader does not run (its PyMca beside is another fit)',
    'pyxrf': 'PyXRF, which is not part of the reader',
    'larch': 'Larch, which is not part of the reader',
    'xeray': 'a tuned XeRay variant of the bench, which the reader does not run',
    'window': 'the window sum, which is not a line fit',
    'reader_ladder': "the fit that never refuses, which lives in the fit bench (xrf-fitbench's "
                     'engines/xrf_reader_ladder.py) and is not ported to the reader yet',
}
_RULES = {}


def read_rules(path=None):
    """The reader's copy of the recommender's rule table (``RULES_FILE``, made from
    docs/studies/fitbench/rules.json by fitbench.rules.reader_table; a test holds them equal). Read once."""
    import json
    p = path or RULES_FILE
    if p not in _RULES:
        with open(p, encoding='utf-8') as f:
            _RULES[p] = json.load(f)
    return _RULES[p]


def _cell_matches(cell, q, unknown):
    return all(q.get(a) == v for a, v in cell['levels'].items() if v != unknown)


def _lookup(rules, experiment_type, q):
    """(cell, matched) as fitbench.rules.lookup chooses it: of the cells whose every known level is ``q``'s, the
    one with at least min_conditions tuning conditions, then the most known levels, then the most conditions;
    none: the type's overall cell (the first)."""
    unknown, least = rules['unknown'], rules['min_conditions']
    cells = rules['types'][experiment_type]['cells']
    best, key = cells[0], None
    for c in cells[1:]:
        if _cell_matches(c, q, unknown):
            k = (c['n_conditions'] >= least, sum(v != unknown for v in c['levels'].values()), c['n_conditions'])
            if key is None or k > key:
                best, key = c, k
    return best, key is not None


def choose_rule(rules, experiment_type, levels):
    """(cell, how) for the recognised ``levels`` ({axis: level}), as the bench's recommender chooses
    (xrf-fitbench's engines/xrf_recommend.choose; a test there holds the two equal): an unknown axis is taken as any level, the
    cell agreeing with every known level that has the most tuning conditions (one of at least min_conditions
    first, then the most levels it names) is the choice, that cell itself; with no unknown axis, the lookup
    (``_lookup``). ``how``: 'matched',
    'matched, the unknown axes taken as any level' or "the type's overall best"."""
    unknown, axes, least = rules['unknown'], rules['axes'], rules['min_conditions']
    t = rules['types'].get(experiment_type)
    if not t or not t.get('cells'):
        raise ValueError('no rule for the type %r' % experiment_type)
    q = {a: levels.get(a, unknown) for a in axes}
    free = [a for a in axes if q[a] == unknown]
    best, best_key = None, None
    if free:
        for c in t['cells'][1:]:
            lv = c['levels']
            if any(lv.get(a, unknown) not in (unknown, q[a]) for a in axes if a not in free):
                continue
            k = (c['n_conditions'] >= least, c['n_conditions'], sum(v != unknown for v in lv.values()))
            if best_key is None or k > best_key:
                best, best_key = c, k
    if best is not None:                # that cell itself: the levels it fills in never pick a narrower cell
        return best, 'matched, the unknown axes taken as any level'
    got, matched = _lookup(rules, experiment_type, q)
    if matched and got['levels']:
        return got, 'matched'
    return got, "the type's overall best"


def reader_method(method_id, n_spectra):
    """(fit_line_series options {poisson, detector_width, strip_escapes, credible}, '') for a bench method id the
    reader can run, else (None, why not). ``readereach:m=X`` (X with each spectrum alone) is X on one spectrum.
    '+credible' and '+fallback' (on a fit whose width is the sum's) both run with ``credible``; a '+fallback' id's
    fallback is its number (``keeps_fallback``)."""
    mid = str(method_id or '')
    if mid.startswith('readereach:m='):
        if n_spectra != 1:
            return None, ('%s fits each spectrum alone, which the reader\'s fit of a series does not do'
                          % mid)
        mid = mid[len('readereach:m='):]
    base, _, check = mid.partition('+')
    if base in READER_FITS and (check in ('', 'credible')
                                or (check == 'fallback' and not READER_FITS[base]['detector_width'])):
        return dict(READER_FITS[base], credible=bool(check)), ''
    engine = base.split(':', 1)[0]
    return None, '%s is %s' % (mid or 'no method', _ENGINE_WORDS.get(engine, 'not one of the reader\'s fits'))


ONE_SPECTRUM_WIDTH = (
    "one spectrum's own width comes only from its noise, so the fit keeps the detector's width, as Fit lines does "
    "for one spectrum (#334); with the width free, a calibration off by 0.3 % (gain) or 0.02 keV (offset) let it run "
    "to 0.25-0.41 keV and read 2.8 x the line with errors 3 x too small (LSS_Reader2 #484)")


def one_spectrum_twin(method_id):
    """The detector's-width form of a free-width reader fit, for one spectrum (LSS_Reader2 #484, #486): the same
    weights and escape stripping with the width from the detector, with the line check where the id had it
    ('+credible': a '+fallback' id's fallback is the detector's width already); ``readereach:`` kept. None where the
    reader has no such fit (``fit_data``: data weights)."""
    mid = str(method_id or '')
    each = mid.startswith('readereach:m=')
    base, _, check = (mid[len('readereach:m='):] if each else mid).partition('+')
    o = READER_FITS.get(base)
    if o is None:
        return None
    want = dict(o, detector_width=True)
    twin = next((b for b, f in READER_FITS.items() if f == want), None)
    if twin is None:
        return None
    return ('readereach:m=' if each else '') + twin + ('+credible' if check in ('credible', 'fallback') else '')


def keeps_fallback(method_id):
    """True for a '+fallback' id (xrf-fitbench #31): the reader's fit as Fit lines runs it, whose fallback (the line at
    the detector's width where the check or the line test refuses the sum's line) is its number, as the bench
    measured it; another id that falls back is passed over for the next."""
    return str(method_id or '').endswith('+fallback')


def _scale_errors(each, j, scale):
    import dataclasses
    out = []
    for r in each:
        ps = list(r.peaks)
        ps[j] = dataclasses.replace(ps[j], area_err=ps[j].area_err * scale)
        out.append(dataclasses.replace(r, peaks=ps))
    return out


DETECTOR_WIDTH_NEEDS = ('fixes the width at the detector\'s resolution, which this path takes only from a noise the '
                        'user has set, and the noise has not been set; the width measured from the run (#459) is not '
                        'used for this choice yet. Setting the noise (Fit lines options: Detector noise) allows it, '
                        'and every fit then takes the width from the noise set, not from the run')
NO_LINE_CHECK = ('it runs without the check of the sum\'s line (#259) and without the line test (#441, #446): it '
                 'reads with the line found in the sum even where that line cannot be the element\'s or is not shown '
                 'to differ from the detector\'s width, where the reader\'s fit as set (the default) reads at the '
                 'detector\'s width')


def noise_was_set(line_options, default_kev):
    """True where the user has set the detector's noise: the Fit lines options' 'noise_set' (the window's preference
    'mca_line_options'), or, where that key is absent (options kept before it existed), a noise other than the
    default ``default_kev``."""
    lo = dict(line_options or {})
    if 'noise_set' in lo:
        return bool(lo['noise_set'])
    try:
        return abs(float(lo.get('noise_kev', default_kev)) - float(default_kev)) > 1e-12
    except (TypeError, ValueError):
        return False


def _method_words(rules, m):
    """A method id in plain words, from the shipped table's labels: 'label (id)'; the id where it has none."""
    lab = (rules or {}).get('labels', {}).get(m) if m else None
    return '%s (%s)' % (lab, m) if lab and lab != m else str(m)


def _reader_fit_words(m):
    """Plain words for one of the reader's own fit ids from its options (``reader_method``); None for any other.
    They name one spectrum's detector's-width twin, which the table doesn't label (LSS_Reader2 #484)."""
    fit, _ = reader_method(m, 1)
    if fit is None:
        return None
    return ', '.join(p for p in (
        "The reader's Poisson fit" if fit['poisson'] else "The reader's fit with data weights",
        "width fixed at the detector's resolution" if fit['detector_width'] else None,
        'Si escape peaks stripped' if fit['strip_escapes'] else None,
        "with Fit lines' check of the sum's line and its line test" if fit['credible'] else None,
        'each spectrum alone' if m.startswith('readereach:') else None) if p)


def _level_words(rules, axis, level):
    w = (rules or {}).get('level_words', {}).get(axis, {}).get(level)
    return w or '%s %s' % (axis.replace('_', ' '), str(level).replace('_', ' '))


def fit_line_series_recommended(data, options, poisson=True, detector_width=False, noise_kev=0.12,
                                strip_escapes=True, credible=True, beam_kev=None, experiment_type=None,
                                rules=None, angle_deg=90.0, noise_set=False, progress=None, escape_scale=1.0,
                                target=None, runner=None, on_fit=None, on_method=None):
    """``fit_line_series`` with its method chosen from the conditions (on by default in the window since
    2026-12-06, the owner, LSS_Reader2 #485: the preference 'mca_fit_recommended'; fitbench phase 6, task 4). The
    inputs are
    ``fit_line_series``', plus the beam energy (keV, None when not known), the experiment type
    (``RECOMMEND_TYPES``; default 'time_series' for a series, 'single_spectrum' for one spectrum), the
    scattering angle, and ``noise_set``: True where the user has set the detector's noise (``noise_was_set``).
    Each ``fit_line_series`` call here gets the beam energy (#459): with ``noise_set`` False the detector's width
    is then measured from the run, once for all the fits tried (``measure_run_noise``, passed on as
    ``measured_noise``), and a ``noise_kev`` passed in is replaced by the run's width wherever the beam is given and
    the measurement is used. Two things here still take ``noise_kev`` and ``noise_set`` as given: the resolution
    the conditions are recognised with (step 1), and the refusal of the detector-width fits where the noise is not
    set (step 3; its words, ``DETECTOR_WIDTH_NEEDS``, say so). ``progress`` (#398) is passed to each fit tried (it
    starts again with each); ``Cancelled`` is never caught here. ``target``: the family the user chose
    (``fit_line_series``', LSS_Reader2 #738's A2), the run's width measured with its lines masked. ``runner``: the
    fit each method runs, called as ``fit_line_series`` is and giving its dict (None: ``fit_line_series``;
    ``fitcore.model`` passes the one engine's, LSS_Reader2 #739 step 9a). ``on_method`` and ``on_fit`` (functions,
    or None; LSS_Reader2 #743's live display, the owner's ruling (d) of 2026-12-20: the recommended fit drawn live,
    then redrawn once; they show progress only, and the result does not depend on them): ``on_method(method)`` as
    each fit tried starts ('default' for the reader's fit as set, else the table's method id), so that a window can
    clear what the last try drew; then ``on_fit(k, fit)`` with point k's fit as that fit makes it (passed to the
    runner, as ``fit_line_series``' own ``on_fit``). Nothing is called at the end: the result is the accepted fit's,
    or the fit as set, which already ran.

    1. **Recognise the conditions** (fitcore.xrf_conditions.recognise) from what the reader knows: the energy
       axis, the counts (normalised, with their σ), the line (``options.centres[0]``; when none is given, the line
       the reader's fit as set finds, ``ref_centre``), the resolution there from
       the noise setting (``detector_fwhm``), the beam energy, and the escape setting (escape multiple 1 when
       stripping, else 0). No family or neighbour lines are stated, so those axes are 'unknown' (taken as any
       level by the lookup). Where the noise is not set, the detector axis is 'unknown' too: the resolution is then
       an assumption, so neither a line wider than it nor a tail measured against it says anything of the
       detector.
    2. **Look up the reader's copy of the rule table** (``read_rules``; ``choose_rule``).
    3. **Run the table's area method, then its fallbacks, then the reader's last fallbacks, in order** (the
       cell's ``reader_fallback``: the best of the reader's own fits by the table's rule, fitbench.rules step 8),
       each one the reader has: one of its own fits (``READER_FITS``, '+credible', '+fallback', ``readereach`` on
       one spectrum), by its ``fit_line_series`` options. A fit with the width from the detector (``p1p2``,
       ``p1p2p3``) is used only where ``noise_set``: with the default noise its width is an assumption. **One
       spectrum keeps the detector's width** (LSS_Reader2 #484, a defect fixed at once under #486): a free-width
       choice runs as its detector's-width form (``one_spectrum_twin``: 'readereach:m=p1p3+fallback' as
       'readereach:m=p1p2p3+credible'), its errors as fitted (scale 1: the table's scale is the free width's),
       and with the noise not set it is passed over, so the fit as set runs (the detector's width for one
       spectrum, from the run where it is measured, #459). Each fit is
       tried on its own: one that raises is recorded ('failed: <reason>') and the next is tried. The first that
       gives a number is the result; the area method's errors are times the cell's ``error_scale``, a table
       fallback's times its own in the cell (``fallback_scales``, by the same rule; 1 in a table without them), a
       reader's last fallback's times its own. A method's scale in a cell is the same whichever of these it is.
       The Bayesian and template fits, and the other packages, are not in the reader, and are passed over. A fit whose number is ``fit_line_series``' fallback
       (the detector's width at the asked energy: #407, the sum's line not credible or absent; #441 and #446,
       its shape not lowering χ² by more than ``LINE_DELTA_CHI2`` against the detector's width) is passed over
       for the next ('ran and fell back ...'); where every one falls back, the reader's fit as set runs (with the
       user's escape setting; its own fallback where it falls back too), its errors as fitted (the table's
       error scale is the method's, not the fallback's). A plain id with a free width ('p1', 'p1p3') runs with
       ``credible=False``, neither the check nor the line test: it falls back only where the sum cannot be fitted
       at all (no start gives an acceptable result), and otherwise gives the sum's own shape, whatever it is. A
       '+fallback' id ('p1p3+fallback'; xrf-fitbench #31) is the fit as Fit lines runs it: the check and the line
       test, and its fallback is its number (``keeps_fallback``), not passed over, as the bench measured it.
    4. **Otherwise, and on any other failure** (no line energy, no beam energy, the recogniser or the lookup
       failing, none of the methods in the reader or giving a number), ``fit_line_series`` with the arguments as
       given.

    Returns ``fit_line_series``' dict plus ``method`` (the bench id run, or 'default': the reader's fit as set),
    ``chosen`` (the table's area method, or None), ``conditions`` (xrf_conditions.Conditions, or None),
    ``reason`` (plain words: what was recognised, what the table chose and why, what was tried and why, what
    ran), ``tried`` ([(method id, what happened)]), ``fit`` (the ``fit_line_series`` options that ran),
    ``error_scale`` (applied to the errors that ran), ``experiment_type`` and ``label`` (the method that ran in
    plain words, from the table's labels)."""
    as_set = dict(poisson=poisson, detector_width=detector_width, strip_escapes=strip_escapes, credible=credible)
    fit_one = runner or fit_line_series
    live = {} if on_fit is None else {'on_fit': on_fit}       # no hook: each fit is called exactly as before

    def run(method, *args, **kw):
        if on_method is not None:
            on_method(method)
        return fit_one(*args, **kw, **live)
    n = len(data)
    kind = experiment_type or ('time_series' if n > 1 else 'single_spectrum')
    cond, chosen, said, tried, first = None, None, [], [], []
    table = {}
    run_noise = []

    def run_width():
        """The run's width, measured once for every fit here (#459; C5 of its second review); None where it is not
        measured (the noise set, or no beam energy), as ``fit_line_series`` would not measure it then."""
        if not run_noise:
            run_noise.append(measure_run_noise(np.asarray(data[0], float)[:, 0], data, beam_kev, options, target)
                             if beam_kev and not noise_set else None)
        return run_noise[0]

    def as_set_fit():
        if not first:                         # the fit as set runs once at most (also for the line's energy)
            first.append(run('default', data, options, noise_kev=noise_kev, progress=progress, noise_set=noise_set,
                             beam_kev=beam_kev, measured_noise=run_width(), escape_scale=escape_scale, **as_set))
        return dict(first[0])

    def default(why):
        both = as_set_fit()
        both.update(method='default', chosen=chosen, conditions=cond, experiment_type=kind, fit=dict(as_set),
                    tried=list(tried), error_scale=1.0, label="the reader's fit as set",
                    reason=' '.join(said + ['The reader\'s fit as set ran: %s.' % why]))
        return both

    try:
        from . import xrf_conditions as xc
        if kind not in RECOMMEND_TYPES:
            return default('there is no rule for the type %r' % kind)
        if beam_kev is None or not np.isfinite(float(beam_kev)) or float(beam_kev) <= 0:
            return default('the beam energy is not known (the spectra\'s header gives none), so the conditions '
                           'cannot be recognised and the table is not asked')
        line = options.centres[0] if options.centres else None
        if line is None:                      # no energy typed: the line the reader's fit as set finds
            line = ref_centre(as_set_fit())
            if line is None:
                return default('no line energy is given and the fit finds none, so the conditions cannot be '
                               'recognised')
            said.append('The line: %.4g keV, found by the reader\'s fit as set (no energy was given).' % line)
        e = np.asarray(data[0], float)[:, 0]
        Y = np.array([np.asarray(d, float)[:, 1] for d in data])
        S = np.array([np.asarray(d, float)[:, 2] for d in data])
        cond = xc.recognise(e, Y, float(line), detector_fwhm(line, noise_kev), float(beam_kev),
                            detector={'escape': 1.0 if strip_escapes else 0.0}, angle_deg=angle_deg, sigma=S)
        if not noise_set:                     # the resolution is an assumption: the detector is not told
            measured = cond.detector
            cond.detector = xc.UNKNOWN
            cond.reasons['detector'] = (
                'the detector noise has not been set, so the resolution is an assumption: neither a line wider '
                'than it nor a tail measured against it tells the detector' +
                ('' if measured == xc.UNKNOWN else ' (against the assumed noise it read %s)'
                 % measured.replace('_', ' ')))
        table = rules if rules is not None else read_rules()
        lv = cond.levels()
        known = [a for a in xc.AXES if lv[a] != xc.UNKNOWN]
        said.append('Recognised: %s%s.' % (', '.join(_level_words(table, a, lv[a]) for a in known) or 'nothing',
                                           '; unknown: %s' % ', '.join(a.replace('_', ' ') for a in xc.AXES
                                                                       if a not in known)
                                           if len(known) < len(xc.AXES) else ''))
        cell, how = choose_rule(table, kind, lv)
        chosen = cell.get('area_method')
        reason = cell.get('reason', '')
        if cell.get('error_reason'):
            reason += '; ' + cell['error_reason']
        said.append('Table (%s, %s): %s.' % (kind.replace('_', ' '), how, reason.rstrip('.')))
        last = [r for r in cell.get('reader_fallback') or () if r.get('method')]
        roles = {}
        order = []
        own = list(cell.get('fallback_scales') or [])
        for k, m in enumerate([chosen] + list(cell.get('fallback') or [])):
            if m and m not in roles:
                roles[m] = ('the area method', float(cell.get('error_scale') or 1.0)) if k == 0 else \
                    ('fallback %d' % k, float(own[k - 1] or 1.0) if k - 1 < len(own) else 1.0)
                order.append(m)
        for r in last:
            if r['method'] not in roles:
                roles[r['method']] = ("the reader's last fallback", float(r.get('error_scale') or 1.0))
                order.append(r['method'])
        fell = []

        def accept(m, role, scale, fit, both):
            if scale != 1.0:
                both['each'] = _scale_errors(both['each'], both['j'], scale)
            if tried:
                said.append('Tried first: %s.' % '; '.join('%s (%s)' % t for t in tried))
            said.append('Ran %s (%s), the reader\'s fit with %s%s.' % (
                _method_words(table, m), role, ', '.join(t for t, on in (
                    ('Poisson weights', fit['poisson']), ('data weights', not fit['poisson']),
                    ('the width from the detector', fit['detector_width']),
                    ('the width from the sum', not fit['detector_width']),
                    ('Si escapes stripped', fit['strip_escapes']),
                    ('the check of the sum\'s line', fit['credible']),
                    ('the line at the detector\'s width where the sum does not show its own', keeps_fallback(m)))
                    if on),
                ', its errors times %.4g (the table\'s error scale)' % scale if scale != 1.0 else ''))
            if not fit['credible']:
                said.append('Note: %s.' % NO_LINE_CHECK)
            if both.get('fallback'):          # a '+fallback' id's number from its fallback (#31)
                said.append('It read the line at the detector\'s width: %s.' % both['fallback'].rstrip('.'))
            tried.append((m, 'ran'))
            both.update(method=m, chosen=chosen, conditions=cond, experiment_type=kind, fit=fit, tried=list(tried),
                        error_scale=scale, reason=' '.join(said), label=_method_words(table, m))
            return both

        ran = set()
        for m in order:
            role, scale = roles[m]
            fit, why = reader_method(m, n)
            if fit is not None and n == 1 and not fit['detector_width']:
                # LSS_Reader2 #484 (a defect fixed at once, #486): one spectrum keeps the detector's width (#334)
                twin = one_spectrum_twin(m)
                tried.append((m, 'run at the detector\'s width instead: %s' % ONE_SPECTRUM_WIDTH))
                if twin is None or twin in ran:
                    continue
                if not (table.get('labels') or {}).get(twin):     # the table labels no twin: words from its options
                    table = dict(table, labels=dict(table.get('labels') or {}, **{twin: _reader_fit_words(twin)}))
                m, fit, scale, role = twin, dict(fit, detector_width=True), 1.0, role + ", at the detector's width"
            ran.add(m)
            if fit is not None and fit['detector_width'] and not noise_set:
                fit, why = None, '%s %s' % (m, DETECTOR_WIDTH_NEEDS)
            if fit is None:
                tried.append((m, 'not run: %s' % why))
                continue
            try:
                both = run(m, data, options, noise_kev=noise_kev, progress=progress, noise_set=noise_set,
                           beam_kev=beam_kev, measured_noise=run_width(), escape_scale=escape_scale, **fit)
            except Cancelled:
                raise
            except Exception as exc:          # this fit alone: the next one is tried
                tried.append((m, 'failed: %s: %s' % (exc.__class__.__name__, exc)))
                continue
            if not both['each']:
                tried.append((m, 'ran and gave no number (%s)' % (both['ref'].message or both['refused']
                                                                   or 'no line found')))
                continue
            if both.get('fallback') and not keeps_fallback(m):
                # #407: a number, but not from the sum's line: the next method may read the line itself
                tried.append((m, 'ran and fell back to the detector\'s width (%s)' % both['fallback']))
                fell.append(m)
                continue
            return accept(m, role, scale, fit, both)
        if fell:                              # none read the sum's line: the fit as set, the user's escape mode
            said.append('Tried: %s.' % '; '.join('%s (%s)' % t for t in tried))
            return default('every table method that ran (%s) fell back to the detector\'s width, so the reader\'s '
                           'fit as set ran (the Fit options\' escape and width setting), with its own fallback where '
                           'it falls back too, its errors as fitted' % ', '.join(fell))
        if tried:
            said.append('Tried: %s.' % '; '.join('%s (%s)' % t for t in tried))
        return default('none of the table\'s methods (%s) could be used here' % (', '.join(order) or 'none'))
    except Cancelled:
        raise
    except Exception as exc:                  # never worse than the reader's own fit
        return default('the recommender failed (%s: %s)' % (exc.__class__.__name__, exc))


def recommended_words(both):
    """The tooltip of a ``fit_line_series_recommended`` result: the method that ran, then the reason."""
    m = both.get('method')
    if m != 'default':
        head = 'Fit method chosen from the conditions: %s.' % (both.get('label') or m)
        if not (both.get('fit') or {}).get('credible', True):
            head += ' Without the check of the sum\'s line (#259): where the line found cannot be the element\'s, ' \
                    'it still gives a number.'
    elif not both.get('chosen'):
        head = ('Fit method chosen from the conditions: none chosen, so the reader\'s fit as set '
                'ran (why below).')
    else:
        head = ('Fit method chosen from the conditions: the table chose %s, but neither it nor its '
                'fallbacks could be used here, so the reader\'s fit as set ran (why below).' % both['chosen'])
    return head + '\n' + both.get('reason', '').replace('`', '')      # the table's reasons are Markdown


def recommended_command(both):
    """The Script recipe's and the notify's words for what ran: the method (plain words and id) where a table
    method ran, else "none ran; the reader's fit as set"."""
    if both.get('method', 'default') == 'default':
        return "the method chosen from the conditions: none ran; the reader's fit as set"
    return 'the method chosen from the conditions: %s' % (both.get('label') or both['method'])


# ---- multi-element detectors (owner, 2026-11-19) ------------------------------------

def combine_channels(spectra, channels=None):
    """One spectrum per scan point from a multi-element file, summing the
    elements in ``channels`` (None or empty: all). ``spectra``: [(Data, Par)]
    of one MCA file in file order; a point's elements are consecutive blocks
    with ascending ``#@CHANNEL`` (a new point starts when the channel number
    does not increase). Monitor, times, Qz, energy and calibration are the
    first selected element's (the same for all elements of a point on the
    7-element Xspress3, which corrects its own dead time). Single-element
    files are returned unchanged. Owner: EXAFS sums all elements; XFNTR uses
    the central one."""
    chans = [p.get('Channel') for _, p in spectra]
    if all(c is None for c in chans) or len(set(c for c in chans if c is not None)) < 2:
        return list(spectra)
    groups, cur, last = [], [], None
    for d, p in spectra:
        c = p.get('Channel')
        if cur and (c is None or last is None or c <= last):
            groups.append(cur)
            cur = []
        cur.append((d, p))
        last = c
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        chosen = [(d, p) for d, p in g if not channels or p.get('Channel') in channels]
        if not chosen:
            continue
        d0, p0 = chosen[0]
        total = np.sum([np.asarray(d['Vortex'], float) for d, _ in chosen], axis=0)
        d = dict(d0)
        d['Vortex'] = list(total)
        p = dict(p0)
        p['Channels'] = [q.get('Channel') for _, q in chosen]
        if any(q.get('Calib') != p0.get('Calib') for _, q in chosen):
            p['CalibMismatch'] = True
        out.append((d, p))
    return out



# ---- line-fit options for silicon detectors (F90 P2, P3; the owner, 2026-11-24: options, not defaults) ----

SI_KA_KEV = 1.740            # Si Kα (X-ray Data Booklet Table 1-2: Kα1 1.73998 keV)
SI_K_EDGE_KEV = 1.8389
SI_EPS_KEV = 0.00365         # energy per electron-hole pair in Si
SI_FANO = 0.115              # Fano factor (from memory; 0.11-0.12 in the literature)


SI_C_KEV = 8 * np.log(2) * SI_EPS_KEV * SI_FANO   # keV: c in FWHM^2 = noise^2 + c E, the Fano term's slope

# ---- the held width as a law in the count rate (LSS_Reader2 #739, width law C; the owner's answer to mockup m08a,
# 2026-12-20, "C law looks best"). On the owner's real scans (cards s111, s115) a line's FWHM^2 grows linearly with its
# detector element's own output rate, by 0.0155 to 0.028 keV^2 per Mcps on every detector with a law (0.018 to 0.023
# on the 7-element detector), and one shipped slope follows the free widths as well as each beamtime's own. Where a fit
# holds a width it holds the law at each point's and each element's own rate, its level n taken from the series fit's
# own width (``law_level``) where the series has a credible line, else from the noise.
RATE_SLOPE = 0.020          # keV^2 per Mcps of an element's own output rate (card s115)
NOISE_KEV_MULTI = 0.090     # keV: the law's default level on a multi-element detector (card s115: the 7-element
#                             beamtimes' lines at +0 to +3 eV from it; three single-element beamtimes' lines need 105
#                             to 130 eV, so a single element keeps NOISE_KEV_DEFAULT, 0.12 keV)
LAW_LEVEL_FLOOR = 0.03      # keV: the least level a width gives (a width at or below its Fano term alone)


def detector_fwhm(e_kev, noise_kev=0.12, fano=SI_FANO, eps=SI_EPS_KEV, rate_mcps=0.0, slope=RATE_SLOPE):
    """FWHM (keV) of a silicon detector's photopeak at ``e_kev``:
    √(noise² + 8 ln2 ε F E), with ``noise_kev`` the electronic noise FWHM
    (calibrate it on a strong peak, e.g. the elastic line: noise² = FWHM² −
    8 ln2 ε F E0). P2: the "Fit lines" width fixed at this value at the
    element's line removes the trade-off of a free width against the
    background (C42). ``rate_mcps``: the detector element's own output rate
    (Mcps); above 0, ``slope`` × it is added to FWHM² (#739, width law C:
    the noise is then the law's level at no rate)."""
    w2 = noise_kev ** 2 + 8 * np.log(2) * eps * fano * max(float(e_kev), 0.0)
    if rate_mcps is not None and float(rate_mcps) > 0:
        w2 = w2 + float(slope) * float(rate_mcps)
    return float(np.sqrt(w2))


def law_level(fwhm_kev, e_kev, rate_mcps=0.0, slope=RATE_SLOPE, fano=SI_FANO, eps=SI_EPS_KEV):
    """The law's level (keV) that gives ``fwhm_kev`` at ``e_kev`` and ``rate_mcps`` (#739, width law C): the noise n
    with ``detector_fwhm(e_kev, n, rate_mcps=rate_mcps) == fwhm_kev``, floored at ``LAW_LEVEL_FLOOR``."""
    n2 = float(fwhm_kev) ** 2 - 8 * np.log(2) * eps * fano * max(float(e_kev), 0.0) - \
        float(slope) * max(float(rate_mcps or 0.0), 0.0)
    return float(np.sqrt(max(n2, LAW_LEVEL_FLOOR ** 2)))


def anchored_floor(fwhm_kev, e_kev):
    """The least FWHM (keV) the law anchored at ``fwhm_kev`` holds at ``e_kev`` (#739, width law C; main man's ask,
    2026-12-21): the detector's narrowest width there, its Fano term at ``LAW_LEVEL_FLOOR``'s level and no rate, or
    the anchor itself where that is narrower still (a line narrower than the detector allows, as some synthetic ones
    are). So a point at a rate far under the series' never holds a width narrower than both."""
    return min(float(fwhm_kev), float(np.sqrt(LAW_LEVEL_FLOOR ** 2 + SI_C_KEV * max(float(e_kev), 0.0))))


def anchored_fwhm(fwhm_kev, rate_at_mcps, rate_mcps, e_kev, slope=RATE_SLOPE):
    """The law's FWHM (keV) at ``rate_mcps`` anchored at a width ``fwhm_kev`` seen at ``rate_at_mcps`` (#739, width
    law C: a series' own width at its series rate), at the line's energy ``e_kev``: FWHM^2 = fwhm^2 + b (r - r_at),
    at least ``anchored_floor``. Above its floor that is ``detector_fwhm`` at ``law_level``'s level, and it is the
    width itself at r_at even where the width lies below the law's Fano term alone, so the law follows the series'
    own width at every rate."""
    r = max(float(rate_mcps or 0.0), 0.0) - max(float(rate_at_mcps or 0.0), 0.0)
    return float(np.sqrt(max(float(fwhm_kev) ** 2 + float(slope) * r, anchored_floor(fwhm_kev, e_kev) ** 2)))


def held_level(noise_kev, source, n_elements=None, series_rate_mcps=None, slope=RATE_SLOPE):
    """The law's level (keV) where a part's own series width is not used (#739, width law C: the fallback, and the
    width 'detector' where the series' width is not credible), and words, '' where it is the noise as it is.
    ``series_rate_mcps``: the series' rate, None where no rates are known. ``source``: 'set' or 'given', the noise as
    it is; 'run' (measured from the elastic peak on the series' sum, so at the series' rate), moved to no rate by the
    law; 'default', ``NOISE_KEV_MULTI`` on a detector of more than one element (``n_elements``) where the rates are
    known, else the noise, 0.12 keV: 0.090 keV is the law's level at no rate, the width with the rate's share added
    (card s115), so without the rates it would hold a width narrower than any beamtime's at its rates; on one element
    card s115's three single-element beamtimes' lines need 105 to 130 eV."""
    n = float(noise_kev)
    if source == 'default':
        if (n_elements or 0) > 1 and series_rate_mcps is not None:
            return NOISE_KEV_MULTI, 'the default level, %.3f keV on a detector of %d elements' % (
                NOISE_KEV_MULTI, n_elements)
        return n, ''
    r = 0.0 if series_rate_mcps is None else float(series_rate_mcps)
    if source == 'run' and r > 0:
        lev = float(np.sqrt(max(n ** 2 - float(slope) * r, LAW_LEVEL_FLOOR ** 2)))
        return lev, "the measured noise %.3g keV moved to no rate at the series' rate (%.3g Mcps): %.3g keV" % (
            n, r, lev)
    return n, ''


def window_counts(arrays, lo, hi):
    """Each spectrum's counts in the window (lo, hi) (#739, width law C): (y / sigma)^2 summed over its channels with
    sigma > 0, the counts of a Poisson spectrum scaled by any monitor; 0 for a spectrum that is None."""
    out = []
    for d in arrays:
        if d is None:
            out.append(0.0)
            continue
        d = np.asarray(d, float)
        x, y, s = d[:, 0], d[:, 1], d[:, 2]
        m = (x >= lo) & (x <= hi) & (s > 0) & np.isfinite(y)
        out.append(float(np.sum((y[m] / s[m]) ** 2)))
    return np.array(out)


def series_rate(data, x_range, rates_mcps):
    """The series' rate (Mcps; #739, width law C): each spectrum's rate ``rates_mcps`` weighted by its counts in the
    box ``x_range`` (``window_counts``; the whole axis where None), the plain mean where none has counts there."""
    r = np.asarray(rates_mcps, float)
    lo, hi = (min(x_range), max(x_range)) if x_range else (-np.inf, np.inf)
    c = window_counts(data, lo, hi)
    return float(np.sum(c * r) / np.sum(c)) if np.sum(c) > 0 else float(np.mean(r))


# ---- the detector's width measured from the run (LSS_Reader2 #459; the owner, 2026-12-04) ----
# Fit lines' detector width (the fallback, the single spectrum's fixed width, the line check, the limits) comes from
# the noise of its options, 0.12 keV unless the user sets it. On the 13 public real blanks the elastic peak is 0.875
# to 1.441 × that model's width at the beam (mca_scatter's full model, docs/studies/mca_scatter/scatter_fits.csv;
# docs/studies/run_width/numbers.csv, blanks_full_over_default), and the Fano factors of the five with their own from
# two widths (Ar Kα and the elastic; docs/studies/mca_scatter/quantities.csv) are 0.100 to 0.139: the elastic's
# width is the detector's. So where the user has not set the noise and the beam energy is known, the noise is
# measured on the series' sum from the elastic's width (``measure_noise``; docs/studies/run_width/).
ELASTIC_WINDOW = (-0.6, 0.4)   # keV about the beam: the elastic's fit window (the reader ladder's, xrf_reader_ladder)
ELASTIC_SEARCH_KEV = 0.15      # the elastic's centre within this of the beam energy
ELASTIC_CENTRE_EDGE = 0.01     # keV: a centre this near the edge of that search is at its bound: not used
WIDTH_EDGE = 1e-3              # × the bound: a FWHM this near either of its bounds is at its bound: not used
ELASTIC_MISFIT = 30.0          # the window's χ²/dof at most this (mca_scatter's fit_ok: deviance/dof < 30)
WIDTH_PRECISION = 0.05         # the elastic's FWHM measured to this fraction of itself (its statistical error) at worst
WIDTH_MODEL_SPREAD = 0.02      # × the FWHM: the model's own error, added in quadrature (its SD on the bench's spectra)
NOISE_RANGE_KEV = (0.03, 0.6)  # a measured noise outside it is not used. Below about 12.4 keV the ceiling never acts:
                               # the width's upper bound (3 × the default model's FWHM at the beam) is reached first,
                               # at a noise of √(9 × 0.12² + 8 k E) keV (k = 8 ln2 ε F): 0.49 keV at 6.1 keV, 0.59 at
                               # 12 keV, 0.60 at 12.4 keV; such a width is refused as at its bound. The floor acts at
                               # every beam (the lower bound, 0.3 × that FWHM, gives a noise of 0 above 0.6 keV)
WIDTH_STARTS = (0.75, 1.0, 1.5)  # × the default model's width at the beam: the elastic's width is started from each
WIDTH_PROFILE_STEP = 0.03      # the width's statistical error from the χ² at (1 ± this) × the fitted width
# each of measure_noise's fits stops after this many evaluations (a start that reaches it is skipped; a profile fit
# that reaches it leaves the width without an error, not used). On the 1509 measurements of run_width's study sets
# (synthetic, lines, Compton, the 13 public blanks), no fit that converged needed more than 2283 (a start, the
# lines set; the profile's fits at most 570), and none failed, so every one of them reads the same as at the 20000
# it was (2026-12-08, the reader's Fit lines too slow: a fit that does not converge cost up to 2 ms an evaluation,
# 40 s for two of them)
NOISE_FIT_MAX_NFEV = 5000
FANO_SPREAD = 0.02             # the Fano factor's uncertainty about SI_FANO, for the width's error away from the beam
LINE_REACH = 2.0               # detector widths beyond the window: a known line nearer than this is fitted with it
LINE_ON_ELASTIC = 0.75         # detector widths: a known line nearer the beam than this cannot be told from the elastic
ELECTRON_KEV = 510.999


def compton_kev(e0_kev, angle_deg=90.0):
    """The Compton peak's energy (keV) for a beam of ``e0_kev`` scattered by ``angle_deg`` off a free electron."""
    return float(e0_kev) / (1.0 + float(e0_kev) / ELECTRON_KEV * (1.0 - np.cos(np.radians(angle_deg))))


def _low_tail(v, c, fwhm, slope):
    """A Gaussian of FWHM ``fwhm`` at ``c`` convolved with an exponential of decay length ``slope`` (keV) toward low
    energy, 1 at ``c``: the detector's low-energy tail (incomplete charge collection)."""
    from scipy.special import erfc
    from . import peaks
    sd = fwhm / peaks._G

    def raw(u):
        return np.exp(u / slope + 0.5 * (sd / slope) ** 2) * 0.5 * erfc((u / sd + sd / slope) / np.sqrt(2.0))
    at = raw(np.zeros(1))[0]
    return raw(np.asarray(v, float) - c) / at if at > 0 else np.zeros(len(np.atleast_1d(v)))


def _inside(p, lb, ub):
    """``p`` moved strictly inside the bounds [lb, ub] (curve_fit refuses a start on a bound)."""
    p = np.array(p, float)
    span = np.where(np.isfinite(ub - lb), ub - lb, np.maximum(1.0, np.abs(np.where(np.isfinite(lb), lb, ub))))
    tiny = 1e-9 * span
    return np.minimum(np.maximum(p, np.where(np.isfinite(lb), lb + tiny, -np.inf)),
                      np.where(np.isfinite(ub), ub - tiny, np.inf))


SET_NOISE = 'set the detector\'s noise (Fit lines options: Detector noise)'     # what a user can do where it fails


def measure_noise(x, total, beam_kev, sigma=None, mask=(), fano=SI_FANO, eps=SI_EPS_KEV, lines=(), line_words=None):
    """The detector's electronic noise (FWHM, keV) measured from the elastic peak's width on ``total``, the sum of
    a series' spectra on the energy axis ``x`` (keV), ``sigma`` its σ (None: the channels' scatter). #459.
    ``line_words`` ({keV rounded to 6 places: (what the line is, what to do)}) names a line of ``lines`` in the words
    of a line on the elastic (``measure_run_noise``: the line asked for, or the family's line and whether the family
    was guessed).

    **The model**, over ``ELASTIC_WINDOW`` about the beam (``beam_kev``), by weighted least squares (the counts
    there are thousands a channel):

    - the elastic: a Gaussian (centre within ``ELASTIC_SEARCH_KEV`` of the beam, FWHM free from 0.3 to 3 × the
      default model's there) with a low-energy tail (``_low_tail``: its share of the peak's height 0 to 0.5, its
      decay length 0.05 to 2 keV);
    - the Compton peak: a pseudo-Voigt (its centre the elastic's times a ratio bounded by the Compton energies at
      150° less 0.05 keV and at 45° over the beam's, so that it moves with the elastic as a gain or an offset of the
      energy axis would move it: the public 6.1 keV blanks' elastic sits 0.04 to 0.05 keV above their stated beam,
      numbers.csv's blank_*_centre_minus_beam; its
      FWHM the elastic's and a Doppler width of 0 to 1 keV in quadrature, since the detector broadens both alike;
      its Lorentzian share 0 to 1, for the profile's long wings), with the same tail;
    - each of ``lines`` (keV: the lines asked for and their family's) within ``LINE_REACH`` detector widths of the
      window: a peak of free height at its energy (moved with the elastic's centre, as a gain would move it), the
      detector's width there from the elastic's noise, with the same tail. Zn Kβ (9.57 keV) lies under a 10 keV
      beam's Compton peak: on 24 synthetic spectra a level, Zn's K lines 0 to twice the elastic, the width reads
      0.988 to 0.996 of the truth in the median (SD at most 0.9 %) with it fitted, 0.950 at twice the elastic with
      it left out of the model, and with its channels left out instead two to four times the scatter. Fe Kβ (7.06
      keV), 0.8 detector widths under a 7.2 keV beam, fitted: 0.995 to 1.005 at 90° and 0.998 to 1.009 at 120°
      (left out: 0.950 to 0.956 at 120°). A line nearer the beam than ``LINE_ON_ELASTIC`` detector widths is not
      told from the elastic with confidence (left out, a line at 9.9 keV of the elastic's size under a 10 keV beam
      reads the width 1.13 × and passes every check): the noise is then not measured. These from
      docs/studies/run_width/measure_lines.csv (numbers.csv, lines_*);
    - a straight line.

    It is started from each of ``WIDTH_STARTS`` × the default model's width; the lowest χ² is kept, the first start
    on a tie. Channels within ``mask`` ([(keV, half-width keV)]) are left out. On the bench's 648 synthetic spectra
    (water's Compton shells, tails, shelf; beams of 6.1 to 10 keV, 2θ of 75 to 120°) it reads the true FWHM to a
    median of 1.000, SD 0.027 (5-95 %: 0.962-1.052), 1.1 to 2.3 % wide at 6.1 keV and 0.5 to 0.7 % narrow at 9.2
    and 10 keV (the median at each level of photons); on the 13 public real blanks it agrees with mca_scatter's
    full model (fitted over 3 keV) within 0.91 to 1.02 (docs/studies/run_width/measure_synthetic.csv,
    measure_blanks.csv; numbers.csv).

    The noise is √(FWHM² − 8 ln2 ε F E) at the elastic's centre E, with the Fano factor ``fano``. ``fwhm_err`` is
    the fit's statistical error (from the χ² profile: the fit again with the width held at (1 ±
    ``WIDTH_PROFILE_STEP``) × its value; times √(χ²/dof) where above 1) and ``WIDTH_MODEL_SPREAD`` × the FWHM in
    quadrature; ``noise_err`` follows from it. On the synthetic spectra that error holds the true FWHM in 70, 75 and
    80 % of them at 2e4, 2e5 and 2e6 elastic photons (68 % is honest; above it errs toward too large).

    Returns dict(noise_kev, noise_err, fwhm, fwhm_err (keV, at the elastic), fwhm_stat_err (the statistical part),
    fwhm_cov_err (curve_fit's covariance error of the FWHM, kept beside the profile's for comparison), centre (keV),
    chi2_dof, used (True where the noise may be used), why ('' or why not)). Not used: no beam energy, the spectra do
    not reach the window, a known line on the elastic, fewer than 16 channels in it, the fit fails, the elastic's
    centre within ``ELASTIC_CENTRE_EDGE`` of the edge of its search (the energy calibration or the beam energy is off;
    such an axis gave a confident wrong width before #459's review), its FWHM within
    ``WIDTH_EDGE`` of a bound (at either bound the profile is not run: the three errors are None), the FWHM's
    statistical error above ``WIDTH_PRECISION`` of it, the window's χ²/dof above
    ``ELASTIC_MISFIT``, or the noise outside ``NOISE_RANGE_KEV``."""
    from scipy.optimize import curve_fit
    from . import peaks
    out = dict(noise_kev=None, noise_err=None, fwhm=None, fwhm_err=None, fwhm_stat_err=None, fwhm_cov_err=None,
               centre=None, chi2_dof=None, used=False, why='')
    try:
        e0 = float(beam_kev)
    except (TypeError, ValueError):
        e0 = float('nan')
    if not (np.isfinite(e0) and e0 > 0):
        return dict(out, why='no beam energy')
    x = np.asarray(x, float)
    y = np.asarray(total, float)
    fin = np.isfinite(x) & np.isfinite(y)
    lo, hi = e0 + ELASTIC_WINDOW[0], e0 + ELASTIC_WINDOW[1]
    step = float(np.median(np.abs(np.diff(x[fin])))) if fin.sum() > 1 else 0.0
    if fin.sum() < 2 or np.max(x[fin]) < hi - 2 * step or np.min(x[fin]) > lo + 2 * step:
        return dict(out, why='the spectra do not reach the elastic peak (%.4g to %.4g keV about the %.4g keV beam)'
                    % (lo, hi, e0))
    fw0 = detector_fwhm(e0, NOISE_KEV_DEFAULT, fano, eps)
    w = fin & (x >= lo) & (x <= hi)
    known = []
    for c in sorted({round(float(c), 6) for c in lines}):
        if abs(c - e0) <= LINE_ON_ELASTIC * fw0:
            what, todo = (line_words or {}).get(c, ('a line asked for, or of its family,', SET_NOISE))
            return dict(out, why='%s at %.4g keV lies on the elastic peak (the beam %.4g keV; nearer than %g detector '
                        'widths): the elastic\'s width cannot be told from it, so the noise is not measured; %s'
                        % (what, c, e0, LINE_ON_ELASTIC, todo))
        if lo - LINE_REACH * fw0 <= c <= hi + LINE_REACH * fw0:
            known.append(c)
    for c, half in mask:
        w &= np.abs(x - float(c)) > float(half)
    if w.sum() < 16:
        why = 'too few channels about the elastic peak: %d between %.4g and %.4g keV, 16 needed' % (
            int(w.sum()), lo, hi)
        top = float(np.max(np.abs(x[fin])))
        if top > 100 * e0:                            # an axis in eV beside a beam in keV
            why += ('; the energy axis reaches %.5g, %.0f times the beam energy: it looks like eV, and it must be in '
                    'keV' % (top, top / e0))
        elif step > (hi - lo) / 16:
            why += ('; the axis\'s step (%.3g) is too coarse for the window: the axis and the beam energy must both be '
                    'in keV' % step)
        elif len(mask):
            why += '; the mask leaves out the rest'
        return dict(out, why='%s; %s' % (why, SET_NOISE))
    xw, yw = x[w], y[w]
    s = peaks.noise_sigma(yw, None if sigma is None else np.asarray(sigma, float)[w])
    k_stat = 8 * np.log(2) * eps * fano

    def g(v, c, f):
        return np.exp(-0.5 * ((v - c) * peaks._G / f) ** 2)

    def model(v, ar, cr, fr, ac, qc, wc, eta, tf, ts, b0, b1, *heights):
        fc = np.hypot(fr, wc)
        cc = qc * cr                                  # the Compton peak moves with the elastic, as a gain moves both
        elastic = (1 - tf) * g(v, cr, fr) + tf * _low_tail(v, cr, fr, ts)
        compton = (1 - eta) * g(v, cc, fc) + eta / (1.0 + ((v - cc) / (0.5 * fc)) ** 2)
        compton = (1 - tf) * compton + tf * _low_tail(v, cc, fc, ts)
        val = ar * elastic + ac * compton + b0 + b1 * (v - e0)
        if heights:
            n2 = max(fr ** 2 - k_stat * cr, 0.0)
            for c, a in zip(known, heights):
                ck = c * cr / e0
                fk = np.sqrt(n2 + k_stat * ck)
                val = val + a * ((1 - tf) * g(v, ck, fk) + tf * _low_tail(v, ck, fk, ts))
        return val

    near = np.abs(xw - e0) <= 0.05
    base = float(np.min(yw))
    top = float(np.max(yw[near])) - base if near.any() else float(np.max(yw)) - base
    top = max(top, 1e-300)
    q_lo, q_hi = (compton_kev(e0, 150.0) - 0.05) / e0, compton_kev(e0, 45.0) / e0     # × the elastic's centre
    q90 = min(max(compton_kev(e0, 90.0) / e0, q_lo), q_hi)
    dop = min(0.19 * e0 / 10.0, 0.99)
    bounds = ([0.0, e0 - ELASTIC_SEARCH_KEV, 0.3 * fw0, 0.0, q_lo, 0.0, 0.0, 0.0, 0.05, -np.inf, -np.inf]
              + [0.0] * len(known),
              [np.inf, e0 + ELASTIC_SEARCH_KEV, 3.0 * fw0, np.inf, q_hi, 1.0, 1.0, 0.5, 2.0, np.inf, np.inf]
              + [np.inf] * len(known))
    best = None
    with np.errstate(over='ignore', invalid='ignore', under='ignore'):
        for k in WIDTH_STARTS:
            p0 = _inside([top, e0, k * fw0, 0.5 * top, q90, dop, 0.3, 0.03, 0.4, base, 0.0] + [0.05 * top] * len(known),
                         np.array(bounds[0], float), np.array(bounds[1], float))
            try:
                p, cov = curve_fit(model, xw, yw, p0=p0, sigma=s, bounds=bounds, x_scale='jac',
                                   max_nfev=NOISE_FIT_MAX_NFEV)
            except Exception:                         # noqa: BLE001 (a start that fails is skipped)
                continue
            chi2 = float(np.sum(((yw - model(xw, *p)) / s) ** 2))
            if np.isfinite(chi2) and (best is None or chi2 < best[0] - 1e-9 * max(1.0, abs(best[0]))):
                best = (chi2, p, cov)
    if best is None:
        return dict(out, why='the elastic peak\'s fit failed from every start; %s' % SET_NOISE)
    chi2, p, cov = best
    dof = max(len(xw) - len(p), 1)
    chi2_dof = chi2 / dof
    fwhm, centre = float(p[2]), float(p[1])
    cov_err =float(np.sqrt(cov[2, 2])) if np.ndim(cov) == 2 and np.isfinite(cov[2, 2]) and cov[2, 2] >= 0 else \
        float('inf')
    stat = 8 * np.log(2) * eps * fano * centre
    noise = float(np.sqrt(fwhm ** 2 - stat)) if fwhm ** 2 > stat else 0.0
    out = dict(out, noise_kev=noise, fwhm=fwhm, fwhm_cov_err=cov_err, centre=centre, chi2_dof=float(chi2_dof))
    # a parameter at its bound is not a measurement: the bound decided it, so the profile below is not run (its
    # errors stay None). It is also where the profile is slow: with the centre on its bound its two fits ran to
    # 20000 evaluations each and failed, 40 s on a real energy scan's sum (the elastic moving across the scan)
    if ELASTIC_SEARCH_KEV - abs(centre - e0) <= ELASTIC_CENTRE_EDGE:
        return dict(out, why='the elastic peak sits %+.3g keV from the beam energy (%.4g keV against %.4g keV), at '
                    'the edge of its search (+-%g keV): the energy calibration or the beam energy is off; correct '
                    'it, or %s' % (centre - e0, centre, e0, ELASTIC_SEARCH_KEV, SET_NOISE))
    if fwhm - bounds[0][2] <= WIDTH_EDGE * bounds[0][2] or bounds[1][2] - fwhm <= WIDTH_EDGE * bounds[1][2]:
        return dict(out, why='the elastic peak\'s width is at its bound (%.3g keV, the bounds %.3g to %.3g keV): the '
                    'bound decided it, not the data; %s' % (fwhm, bounds[0][2], bounds[1][2], SET_NOISE))
    # the width's error from the χ² profile: the fit again with the width held at (1 ± WIDTH_PROFILE_STEP) × its
    # value, the rest free from the best fit; curve_fit's covariance (kept as fwhm_cov_err) overstates it many times
    # where the elastic, the Compton peak and the tail trade against each other (the public blanks:
    # docs/studies/run_width/measure_blanks.csv, fwhm_cov_err against fwhm_stat_err)
    keep = [k for k in range(len(p)) if k != 2]
    lb, ub = np.array(bounds[0], float)[keep], np.array(bounds[1], float)[keep]
    side = []
    with np.errstate(over='ignore', invalid='ignore', under='ignore'):
        for f in (1 - WIDTH_PROFILE_STEP, 1 + WIDTH_PROFILE_STEP):
            held = fwhm * f

            def fixed(v, *q):
                return model(v, q[0], q[1], held, *q[2:])
            try:
                q, _ = curve_fit(fixed, xw, yw, p0=_inside(p[keep], lb, ub), sigma=s,
                                 bounds=(lb, ub), x_scale='jac', max_nfev=NOISE_FIT_MAX_NFEV)
                side.append(min(float(np.sum(((yw - fixed(xw, *q)) / s) ** 2)), chi2 + 1e300))
            except Exception:                         # noqa: BLE001 (no profile: no error, the width not used)
                side.append(float('nan'))
    curv = (0.5 * (side[0] + side[1]) - chi2) / (WIDTH_PROFILE_STEP * fwhm) ** 2
    stat_err = float(np.sqrt(max(1.0, chi2_dof) / curv)) if np.isfinite(curv) and curv > 0 else float('inf')
    fwhm_err = float(np.hypot(stat_err, WIDTH_MODEL_SPREAD * fwhm))
    noise_err = float(fwhm * fwhm_err / noise) if noise > 0 else float('inf')
    out = dict(out, noise_err=noise_err, fwhm_err=fwhm_err, fwhm_stat_err=stat_err)
    if not np.isfinite(stat_err):
        return dict(out, why='the elastic peak\'s width has no error: its chi2 does not rise when the width is held '
                    '%g %% either side of the fit (the profile failed or is flat), so the width is not measured; %s'
                    % (100 * WIDTH_PROFILE_STEP, SET_NOISE))
    if not stat_err <= WIDTH_PRECISION * fwhm:
        return dict(out, why='the elastic peak\'s width is measured only to %.2g of itself, worse than %g: too few '
                    'counts in the elastic peak; sum more spectra, or %s'
                    % (stat_err / fwhm, WIDTH_PRECISION, SET_NOISE))
    if not chi2_dof <= ELASTIC_MISFIT:
        return dict(out, why='the elastic peak\'s fit does not describe the window (chi2/dof %.3g, above %g): '
                    'another peak or an edge there? %s'
                    % (chi2_dof, ELASTIC_MISFIT, SET_NOISE[0].upper() + SET_NOISE[1:]))
    if not NOISE_RANGE_KEV[0] <= noise <= NOISE_RANGE_KEV[1]:
        return dict(out, why='the noise from the elastic peak (%.3g keV) is outside %g to %g keV; %s'
                    % (noise, NOISE_RANGE_KEV[0], NOISE_RANGE_KEV[1], SET_NOISE))
    return dict(out, used=True)


def measured_fwhm_err(e_kev, measured, fano=SI_FANO, eps=SI_EPS_KEV):
    """The error (keV) of the detector's FWHM at ``e_kev`` from a noise ``measured`` on the elastic
    (``measure_noise``): the elastic's FWHM error (statistical and the model's) carried to ``e_kev``, and the Fano
    factor's spread (``FANO_SPREAD``) over the distance from the elastic, in quadrature. #459."""
    fw = detector_fwhm(e_kev, measured['noise_kev'], fano, eps)
    fit = measured['fwhm'] * measured['fwhm_err'] / fw
    spread = 8 * np.log(2) * eps * abs(float(measured['centre']) - float(e_kev)) * FANO_SPREAD / (2 * fw)
    return float(np.hypot(fit, spread))


def si_escape_fraction(e_kev, omega=0.050, jump=0.90, mu_k=350.0):
    """Si K escape probability for a photon of ``e_kev`` absorbed in a thick
    detector at normal incidence (S. J. B. Reed and N. G. Ware, J. Phys. E 5,
    582, 1972): ½ ω_K (1 − 1/r) [1 − (μ_K/μ_E) ln(1 + μ_E/μ_K)], with
    ω_K(Si) = 0.050, 1 − 1/r = 0.90, μ_K = 350 cm²/g (Si Kα in Si) and
    μ_E = 33.9 (10/E)^2.75 cm²/g. The constants are from memory: about 0.10 %
    at 10 keV and 0.15 % at 8.6 keV. 0 below the Si K edge."""
    if e_kev <= SI_K_EDGE_KEV:
        return 0.0
    mu_e = 33.9 * (10.0 / e_kev) ** 2.75
    a = mu_k / mu_e
    return 0.5 * omega * jump * (1.0 - a * np.log1p(1.0 / a))


_FRACTIONS = {}
_FRACTIONS_LOCK = threading.Lock()      # fits run on several threads at once (the window's remakes, #398)


def _escape_fractions(up):
    """``si_escape_fraction`` at each energy of ``up``. A series has one energy axis, so the fractions (a Python
    loop of 800 calls) are worked out once per axis and kept (the last few), the same floats each time (#398)."""
    up = np.ascontiguousarray(up, float)
    key = up.tobytes()
    with _FRACTIONS_LOCK:
        f = _FRACTIONS.get(key)
    if f is None:
        f = np.array([si_escape_fraction(v) for v in up])
        f.setflags(write=False)
        with _FRACTIONS_LOCK:
            while len(_FRACTIONS) >= 8:
                _FRACTIONS.pop(next(iter(_FRACTIONS)))
            _FRACTIONS[key] = f
    return f


def strip_escape(data, scale=1.0):
    """Si escape stripping of a spectrum (N, 3: energy, value, σ), P3: the
    escape of what was measured at E + 1.740 keV, Reed's fraction × ``scale``
    of it, comes off at E (AXIL and PyMca correct escapes this way). σ gets
    the subtracted part's error; a zero σ (no counts) stays zero, as the
    reader leaves it. Under 10 keV the elastic's escape at 8.26 keV lies
    under Zn Kα: stripping cut its bias on "Fit lines" from +45 % to about
    4 % (C42). The fraction is the detector's; ``scale`` corrects Reed's."""
    d = np.array(data, dtype=float, copy=True)
    e, y, s = d[:, 0], d[:, 1], d[:, 2]
    up = e + SI_KA_KEV
    f = scale * _escape_fractions(up)
    order = np.argsort(e)
    yu = np.interp(up, e[order], y[order], right=0.0)
    su = np.interp(up, e[order], s[order], right=0.0)
    d[:, 1] = y - f * yu
    d[:, 2] = np.where(s > 0, np.sqrt(s ** 2 + (f * su) ** 2), 0.0)
    return d


# #548 part 2, the owner's rule (2026-12-09, by menu on the private card s29): one escape scale per energy scan,
# fitted where the escape is alone, below the edge, and held along the scan
ESCAPE_SCALE_BELOW_KEV = 0.020   # a point is below the edge when its beam is this far under it (s29, study K3)
ESCAPE_SCALE_WINDOW = (0.25, 0.15)   # keV below and above the elastic's escape (beam - 1.740 keV) fitted at a point
ESCAPE_SCALE_MIN_POINTS = 3      # points below the edge needed for a scale
ESCAPE_SCALE_MAX_ERROR = 0.10    # a scale less sure than this keeps Reed's fraction (study K3 kept scans to +-0.10)


def escape_scale(data, beams, edge_kev, below_kev=ESCAPE_SCALE_BELOW_KEV, window=ESCAPE_SCALE_WINDOW,
                 min_points=ESCAPE_SCALE_MIN_POINTS, max_error=ESCAPE_SCALE_MAX_ERROR):
    """One Si escape scale for an energy scan (#548 part 2; the owner's rule of 2026-12-09): the factor on Reed's
    fraction (``si_escape_fraction``) that ``strip_escape``'s ``scale`` takes, fitted where the escape is alone.

    ``data``: the scan's spectra (arrays of energy, y, σ), ``beams``: each one's beam energy (keV), ``edge_kev``: the
    edge the scan crosses. At the points whose beam is ``below_kev`` or more under the edge, the line is not excited,
    and the elastic's escape (beam − 1.740 keV) stands alone. There one weighted least-squares fit is made: the strip's
    own template (``escape_template`` at Reed's place, shift 0, so that the scale is the one that strips best) times
    a scale shared by those points, on a straight background of each point's own, over ``window`` keV below and above
    the escape. Its error is the fit's, scaled by sqrt(chi2/dof) where that is over 1.

    Returns dict(used, scale, error, points, chi2_dof, why). ``scale`` is 1.0 (Reed's fraction, as before) and
    ``used`` False where there is no edge or no beam for every point, fewer than ``min_points`` points below the edge,
    or an error over ``max_error`` or a scale not above 0; ``why`` says which. On the private card s29 the fit read
    1.32, 1.34 and 1.32 (± 0.01) on three real L-edge scans; study K3, 1.08 to 1.54 (10 to 90 %) on 96 real scans."""
    from . import peaks
    out = dict(used=False, scale=1.0, error=float('nan'), points=0, chi2_dof=float('nan'), why='')
    b = None if beams is None else np.asarray(beams, float).reshape(-1)
    if edge_kev is None or b is None or len(b) != len(data) or not np.all(np.isfinite(b)):
        out['why'] = 'no edge, or no beam energy for every spectrum'
        return out
    lo_w, hi_w = window
    pts = []                                          # (template, y, background columns, variance per unit, σ)
    for d, beam in zip(data, b):
        if not beam < float(edge_kev) - below_kev:
            continue
        d = np.asarray(d, float)
        esc = beam - SI_KA_KEV
        w = (d[:, 0] >= esc - lo_w) & (d[:, 0] <= esc + hi_w)
        if w.sum() < 12:
            continue
        t = escape_template(d)[w]
        if not np.any(t > 0):
            continue
        y = d[w, 1]
        s = d[w, 2] if d.shape[1] > 2 else np.sqrt(np.maximum(y, 0.0))
        pos = (y > 0) & (s > 0)
        k = float(np.median(s[pos] ** 2 / y[pos])) if pos.any() else 1.0    # the variance of one unit: a count's
        pts.append((t, y, np.column_stack([np.ones(w.sum()), d[w, 0] - esc]), k, peaks.noise_sigma(y, s)))
    out['points'] = len(pts)
    if len(pts) < min_points:
        out['why'] = ('%d point%s below the edge with the escape in the spectrum (%d needed): Reed\'s fraction kept'
                      % (len(pts), '' if len(pts) == 1 else 's', min_points))
        return out
    # weighted least squares, each point's straight background profiled out; first with the data's own errors, then
    # three passes weighted by the model's Poisson variance (weights from the counts read a scale low where the counts
    # are few: 0.7 to 1.2 on single elements of a quiet real scan whose sum reads 1.37)
    sig = [p[4] for p in pts]
    scale, stt, rows = None, 0.0, []
    for _ in range(4):
        stt = sty = 0.0
        rows = []
        for (t, y, X, k, _s), sg in zip(pts, sig):
            q, _ = np.linalg.qr(X / sg[:, None])
            tt, yy = t / sg, y / sg
            tt, yy = tt - q @ (q.T @ tt), yy - q @ (q.T @ yy)
            stt += float(tt @ tt)
            sty += float(tt @ yy)
            rows.append((tt, yy, q, t, y, k, sg))
        if not stt > 0:
            break
        scale = sty / stt
        sig = []
        for tt, yy, q, t, y, k, sg in rows:
            model = scale * t + (q @ (q.T @ ((y - scale * t) / sg))) * sg     # the escape on its background
            sig.append(np.sqrt(k * np.maximum(model, k)))                     # at least one count's variance
    if scale is None or not stt > 0:
        out['why'] = 'the escape template is flat below the edge: Reed\'s fraction kept'
        return out
    chi2 = sum(float(np.sum((yy - scale * tt) ** 2)) for tt, yy, *_ in rows)
    dof = sum(len(yy) - 2 for _, yy, *_ in rows) - 1
    chi2_dof = chi2 / dof if dof > 0 else float('nan')
    error = float(np.sqrt(1.0 / stt) * np.sqrt(max(chi2_dof, 1.0) if np.isfinite(chi2_dof) else 1.0))
    out.update(scale=float(scale), error=error, chi2_dof=float(chi2_dof))
    if not scale > 0 or not error <= max_error:
        out.update(scale=1.0, why="the escape below the edge reads %.2f ± %.2f × Reed's fraction on %d points, too "
                   "unsure (over ± %.2f or not above 0): Reed's fraction kept" % (scale, error, len(rows), max_error))
        out['fitted'] = float(scale)
        return out
    out.update(used=True, why="fitted below the edge on %d points: %.2f ± %.2f × Reed's fraction, held along the scan"
               % (len(rows), scale, error))
    return out


# ---- the Si escape fitted, and an upper limit where Fit lines gives no number (#261) ----------------------------

ESCAPE_MODES = ('none', 'strip', 'auto', 'fit')
ESCAPE_SHIFTS = np.round(np.arange(-0.020, 0.0601, 0.004), 4)    # keV, added to Si Kα: the escape's offset searched
ESCAPE_GATE = 0.7       # 'auto' uses the escape fitted when Reed's escape at its peak in the box is this × the box's
#                         median count or more, the fitted line taken off first
ESCAPE_APART = 0.75     # ... and that peak lies at least this many FWHM from the line (else the two trade, Ni at 9.2 keV)
ESCAPE_BELOW = 0.30     # keV: the sum's escape fit reaches this far below the escape's peak in the box
ESCAPE_ABOVE = 0.15     # keV: ... and this far above it
ESCAPE_SIZE_FACTOR = 5.0   # the guard (#739, the owner 2026-12-19): a fitted escape is kept only within this factor
#                         of the strip's size (Reed's fraction times the scan's own scale, else his). Card s108: 96
#                         real scans whose own scale was measured to 0.10 read 0.86 to 1.61 x his fraction; the
#                         sum's simple model reads a drawn 1.3 as 3.6 (tests/test_escape_fit.py's Fe K scan, where
#                         each point then finds 1.4: kept); 'auto''s real passes that are no escape read 6.8 or more,
#                         or negative (stripped at any factor from 2 to 6)
LIMIT_CL = 0.95         # the confidence level of the limits


def escape_mode(strip_escapes):
    """The escape treatment named by ``fit_line_series``'s ``strip_escapes``: True is 'strip' (Reed's fraction
    taken off, ``strip_escape``), False 'none', or one of ``ESCAPE_MODES`` by name."""
    mode = {True: 'strip', False: 'none'}.get(strip_escapes, strip_escapes)
    if mode not in ESCAPE_MODES:
        raise ValueError('strip_escapes %r: use True, False or one of %s' % (strip_escapes, ', '.join(ESCAPE_MODES)))
    return mode


def escape_template(data, shift=0.0):
    """The Si escape spectrum of ``data`` (N, ≥2: energy, value): Reed's fraction (``si_escape_fraction``) of
    what was counted at E + 1.740 keV + ``shift``, on the data's energies, in the data's units. ``strip_escape``
    takes this off at ``shift`` 0; ``fit_escape`` fits its size and its offset."""
    d = np.asarray(data, float)
    e, y = d[:, 0], d[:, 1]
    up = e + SI_KA_KEV + shift
    f = _escape_fractions(up)
    order = np.argsort(e)
    return f * np.interp(up, e[order], y[order], right=0.0)


def _unit_gaussian(e, centre, fwhm):
    """A Gaussian of unit area (per keV): its coefficient in a fit is the line's area, as ``peaks.Peak.area``."""
    sd = fwhm / (2.0 * np.sqrt(2.0 * np.log(2.0)))
    return np.exp(-0.5 * ((e - centre) / sd) ** 2) / (sd * np.sqrt(2.0 * np.pi))


def _linear_poisson(A, y, s):
    """A linear model fitted to one spectrum by Poisson maximum likelihood (``peaks._poisson_step``). Returns
    (coef, cov, deviance in counts). A column of zeros gets coefficient 0."""
    from . import peaks
    keep = [k for k in range(A.shape[1]) if np.any(np.abs(A[:, k]) > 0)]
    coef = np.zeros(A.shape[1])
    cov = np.full((A.shape[1], A.shape[1]), 0.0)
    Ak = A[:, keep]
    s0 = peaks.noise_sigma(y, s)
    c0 = np.linalg.lstsq(Ak / s0[:, None], y / s0, rcond=None)[0]
    c, sm = peaks._poisson_step(Ak, y, s0, c0)
    cv = np.linalg.pinv((Ak / sm[:, None]).T @ (Ak / sm[:, None]))
    coef[keep] = c
    cov[np.ix_(keep, keep)] = cv
    pos = y > 0
    k = float(np.median(s0[pos] ** 2 / y[pos])) if pos.any() else 1.0
    n, mu = y / k, np.maximum(Ak @ c, 1e-12 * k) / k
    dev = 2.0 * float(np.sum(mu - n + np.where(n > 0, n * np.log(np.maximum(n, 1e-300) / mu), 0.0)))
    return coef, cov, dev


def fit_escape(data, centre, fwhm, x_range, force=False, shifts=ESCAPE_SHIFTS, strip_scale=1.0):
    """The Si escape under a line, fitted on a spectrum of many counts (the series' sum), #261.

    On the public 6.1 keV blanks the escape of the elastic and Compton peaks is a bump as high as the continuum,
    one line width below Ti Kα (4.51 keV) and two below La Lα, and it stands 8–36 eV lower than E − 1.740 keV
    (the calibration's, or the detector's) and 1.2–1.4 × Reed's fraction. Stripped at Reed's place and size, it
    leaves a residual of ±2–7σ on the full blank under the line, and the line reads 2–4σ off at 3000 counts in
    the box (``docs/notes/2026-12-02-escape-fit-and-limits.md``). Fitted here, the residual is flat.

    The fit: the line (a Gaussian of ``fwhm`` at ``centre``), the escape template (``escape_template``) and a
    cubic, by Poisson likelihood over the box widened to hold the escape's bump, for each offset in ``shifts``;
    the offset of the least deviance is kept. Without ``force`` the result is used only where the escape matters
    and can be told from the line (the gate): Reed's escape at its peak in the box is at least ``ESCAPE_GATE`` ×
    the median of the sum's counts in the box, the fitted line taken off (``escape_ratio``: 0.80–1.46 under Ti K
    and La L on the 6.1 keV blanks, at most 0.62 at 9.2 and 10 keV, lines from none to 3 × the background), and
    that peak lies ``ESCAPE_APART`` FWHM or more from the line. At 9.2 and 10 keV a free escape only adds noise (Ni Kα sits on the elastic's escape at 9.2 keV, 0.3
    FWHM away, and the two trade; Cu K at 10 keV reads worse). The threshold was set on these ten blanks, the
    only public ones: an assumption elsewhere.

    The guard (#739, the owner's answer of 2026-12-19, "Fall back to stripping"), forced or through the gate: a
    size negative, or outside ``ESCAPE_SIZE_FACTOR`` of the strip's (``strip_scale`` × Reed's fraction: the scan's
    own scale, else his), is not an escape, and the result is not used (``guarded``): the spectra are stripped at
    the strip's size, as without the fit. On two real seven-element energy scans the forced fit on the sum read
    -8.4 and -6.4 × Reed's fraction (card s100), where 96 real scans whose own scale was measured to 0.10 read
    0.86 to 1.61 × (card s108); the factor leaves room for the sum's simple model, which reads a drawn 1.3 as 3.6
    beside a Kbeta, the tail and the held scatter (each point's own fit then finds 1.4). Returns
    dict(used, guarded, shift, scale, escape_ratio, apart, window, deviance_gain (against shift 0, Reed's place),
    peak_ratio (Reed's template at its peak in the box against the box's median), why)."""
    d = np.asarray(data, float)
    e, y = d[:, 0], d[:, 1]
    s = d[:, 2] if d.shape[1] > 2 else None
    lo, hi = x_range
    box = (e >= lo) & (e <= hi)
    out = dict(used=False, guarded=False, shift=0.0, scale=1.0, escape_ratio=0.0, peak_ratio=0.0,
               apart=float('nan'), window=None, deviance_gain=0.0, why='')
    t0 = escape_template(d)
    if not box.any() or not np.any(t0[box] > 0):
        out['why'] = 'no escape under the box'
        return out
    med = float(np.median(y[box]))
    out['peak_ratio'] = float(t0[box].max() / med) if med > 0 else float('inf')
    peak = float(e[box][int(np.argmax(t0[box]))])
    wlo, whi = min(lo, peak - ESCAPE_BELOW), max(hi, peak + ESCAPE_ABOVE)
    w = (e >= wlo) & (e <= whi)
    ew = e[w]
    u = (ew - centre) / max(ew[-1] - ew[0], 1e-9)
    g = _unit_gaussian(ew, centre, fwhm)
    poly = [u ** k for k in range(4)]
    best, dev0 = None, None
    for sh in shifts:
        t = escape_template(d, sh)[w]
        if not np.any(t > 0):
            continue
        coef, _, dev = _linear_poisson(np.column_stack([g, t] + poly), y[w], None if s is None else s[w])
        if abs(sh) < 1e-9:
            dev0 = dev
        if best is None or dev < best[0]:
            best = (dev, float(sh), coef, t)
    if best is None:
        out['why'] = 'no escape under the box'
        return out
    dev, shift, coef, t = best
    inbox = (ew >= lo) & (ew <= hi)
    rest = float(np.median((y[w] - coef[0] * g)[inbox]))   # the box's counts, the fitted line taken off
    out.update(shift=shift, scale=float(coef[1]), window=(float(wlo), float(whi)),
               escape_ratio=float(t0[box].max() / rest) if rest > 0 else float('inf'), apart=abs(peak - centre) / fwhm,
               deviance_gain=float(dev0 - dev) if dev0 is not None else float('nan'))
    if not force and out['escape_ratio'] < ESCAPE_GATE:
        out['why'] = 'the escape is %.2f × the box\'s counts at its peak (fitted from %.2f): stripped' % (
            out['escape_ratio'], ESCAPE_GATE)
        return out
    if not force and out['apart'] < ESCAPE_APART:
        out['why'] = ('the escape lies %.2f FWHM from the line (fitted from %.2f): the two cannot be told apart; '
                      'stripped' % (out['apart'], ESCAPE_APART))
        return out
    lo_s, hi_s = float(strip_scale) / ESCAPE_SIZE_FACTOR, float(strip_scale) * ESCAPE_SIZE_FACTOR
    if not lo_s <= out['scale'] <= hi_s:                # the guard (#739, the owner 2026-12-19)
        out.update(guarded=True, why='the escape fitted on the sum, %.2f × Reed\'s fraction %+.0f eV from his '
                   'place, is %s (the guard, #739: a fitted escape is kept within %g × the strip\'s %.3g × his '
                   'fraction): stripped' % (out['scale'], 1e3 * shift, 'negative' if out['scale'] < 0 else
                                            'too small' if out['scale'] < lo_s else 'too large',
                                            ESCAPE_SIZE_FACTOR, float(strip_scale)))
        return out
    out.update(used=True, why='fitted on the sum: %+.0f eV from Reed\'s place, %.2f × his fraction (%.2f × the '
               'box\'s counts at its peak)' % (1e3 * shift, out['scale'], out['escape_ratio']))
    return out


def line_limits(data, centre, fwhm, x_range, escape=None, cl=LIMIT_CL, background='quadratic', progress=None,
                escape_scale=1.0):
    """Each spectrum's line area with its error and its unified (Feldman–Cousins) interval at ``cl`` (#261), for
    a line whose shape the sum cannot give: the area of a Gaussian of ``fwhm`` (the detector's) at ``centre``
    (the line asked for), with the box's background and, when ``escape`` (a ``fit_escape`` result) was used,
    the escape at its fitted offset as a free term (else Reed's strip, as Fit lines). Poisson likelihood
    (``peaks._poisson_step``), then ``confidence.gaussian_intervals`` for a mean bounded at zero (Feldman and
    Cousins 1998, §IV B; https://doi.org/10.1103/PhysRevD.57.3873): an upper limit when the interval reaches
    zero, never empty, also for a negative area. Measured coverage on the public blanks:
    ``docs/notes/2026-12-02-escape-fit-and-limits.md``. Returns [dict(area, error, lower, upper, limit)], with
    ``limit`` True when the interval reaches zero (an upper limit: show ``upper`` only, flagged)."""
    from . import confidence
    nb = {'constant': 1, 'linear': 2, 'quadratic': 3, 'cubic': 4}[background]
    rows = []
    prog = ensure(progress)
    prog.start(len(data))
    for d in data:
        prog.step()                                   # (Cancelled between spectra)
        d = np.asarray(d, float)
        use = escape is not None and escape.get('used')
        dd = d if use else strip_escape(d, escape_scale)
        e, y = dd[:, 0], dd[:, 1]
        s = dd[:, 2] if dd.shape[1] > 2 else None
        m = (e >= x_range[0]) & (e <= x_range[1])
        if m.sum() < nb + 3:                          # the box holds too few channels for the fit: no interval
            rows.append(dict(area=float('nan'), error=float('nan')))
            continue
        em = e[m]
        u = (em - centre) / max(x_range[1] - x_range[0], 1e-9)
        cols = [_unit_gaussian(em, centre, fwhm)] + [u ** k for k in range(nb)]
        if use:
            cols.append(escape_template(d, escape['shift'])[m])
        coef, cov, _ = _linear_poisson(np.column_stack(cols), y[m], None if s is None else s[m])
        a, sa = float(coef[0]), float(np.sqrt(max(cov[0, 0], 0.0)))
        rows.append(dict(area=a, error=sa))
    sig = np.array([r['error'] for r in rows])
    ok = sig > 0
    if ok.any():
        x = np.array([r['area'] for r in rows])[ok] / sig[ok]
        lo, hi = confidence.gaussian_intervals(x, cl)
        for r, l, h in zip([r for r, g in zip(rows, ok) if g], lo, hi):
            r.update(lower=float(l * r['error']), upper=float(h * r['error']), limit=bool(l <= 0.0))
    for r in rows:
        r.setdefault('lower', float('nan'))
        r.setdefault('upper', float('nan'))
        r.setdefault('limit', False)
    return rows


def ref_centre(lines):
    """The line's centre in a fit_line_series result: the reader's fit of the sum, else XeRay's median."""
    ref, j = lines.get('ref'), lines.get('j')
    if ref is not None and j is not None and getattr(ref, 'peaks', None):
        return float(ref.peaks[j].centre)
    found = [f.centre for f in lines.get('xeray') or [] if getattr(f, 'ok', False)]
    return float(np.median(found)) if found else None
