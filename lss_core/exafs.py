"""EXAFS output from energy scans (F36, #150; the owner's Q-EXAFS-1, 2026-11-23): the fluorescence line's
counts per monitor against the incident energy, with the dead-time and absorber corrections, written as a
column file that Athena and Larch read.

What the owner asked for, and what is here:

- **Line intensity per Monc against energy:** ``exafs`` sums each point's spectrum over the line's energy
  ``window`` (keV), the elements in ``channels`` summed (EXAFS: all seven, D49), as the MCA tab's "Sum All"
  does; the incident energy is each MCA block's ``#Energy``.
- **Dead time:** × real/live time per point (``#@CTIME``), as ``fluorescence.normalise_spectrum``; the
  7-element Xspress3 corrects its own (D48), and its real and live times are then equal.
- **Absorbers:** ``Monc`` is upstream of the foils (owner, 2026-11-17 and 2026-11-24; measured in hand-off
  02); the factor at an energy is ``absorbers.for_energy``'s: the calibrated foils by default (extended to
  2-10.52 keV with #363, owner's "Yes, extend them"), else n × 50 µm Al in six binary-weighted foils (owner,
  2026-11-18). So the counts are multiplied by the absorber factor, and **in an energy scan that factor
  changes along the scan**, because the foils' transmission does: one unit's (calibrated foil 0) factor goes
  from 5.23 to 3.49 across 6.06-6.68 keV. ``absorbers='point'`` (the default) takes it at each point's energy (``absorbers.for_energy``);
  'scan' takes the scan's ``#W`` energy for every point, as ``Experiment.fluorescence`` does, which tilts
  the curve by n × that change. **Checked on real energy scans** (``docs/notes/2026-12-01-exafs-output.md``):
  the elastic and Compton scatter, which has no edge, follows the per-point foil transmission across the
  scan: a log-log slope of 1.00 ± 0.02 against the model's 1 with the calibrated foils, 1.08 ± 0.01 with the
  nominal 50 µm Al (one run, 7.1-7.8 keV, settings 4, 5, 7 and 8, five scans;
  ``docs/notes/2026-12-02-measured-foils-hold-at-7-kev.md``; a first estimate there, 1.16 ± 0.04, is
  superseded).
- **What is not corrected:** the monitor chamber's efficiency and the air between sample and detector both
  change with energy too. They are smooth across the scan; in the scatter check they leave a factor 1.7-1.9
  between the scan's ends that is the same at every absorber setting. Athena's or Larch's pre- and post-edge
  normalisation takes such a smooth factor out.
- **The monitor's gain:** as ``fluorescence`` (``monitor_gain``, the SR570's #M line).
- **A slow monitor:** a point whose monitor counted below ``MIN_MONITOR_CPS`` (2000 counts per second of the
  block's real time) is left out, and the notes say how many (the owner, 2026-12-08: "if monc is below 2000
  cps then don't bother with that data"; a beam dump, a scan's aborted last point, the points SPEC writes
  after an abort). ``min_monitor_cps=0`` keeps them.
- **Several elements:** their spectra are added channel by channel (``fluorescence.combine_channels``). Where
  their energy calibrations differ, the sum is on the first element's axis, which blurs the line: the result's
  notes and the file's header say so.
- **A file for Athena/Larch:** ``ExafsResult.save``: '#' header lines (the provenance), then columns
  energy (eV), I0, IF, mu = IF / I0 and its error. I0 is the monitor (gain-corrected); IF the line's counts,
  dead-time and absorber corrected, so that mu is what ``fluorescence`` gives per spectrum.

Not here (fitting, left to Athena or Larch as the owner prefers): the edge energy E0, the pre-edge and
post-edge lines, the normalisation to the edge step, the background spline and χ(k). ``merge`` adds scans of
one sample point by point (ΣIF / ΣI0, F81's rule), which Athena would otherwise do; points of one scan that
fall within its tolerance (a fixed-energy scan) become one row, and its notes say so.

**The line fitted instead of summed** (``fitted``; the owner, 2026-12-08: "confirm that we can fit all the exafs
scans ... don't lose the capability"): each scan's spectra go through the window's Fit lines
(``FluorescenceResult.fit_lines``, its defaults) as one series, and the fitted area replaces the window sum, on
the same scale: the area of the normalised spectrum (× real/live time, × the scan's absorber factor, over the
monitor and its gain) times the per-point factor over the scan's. The window sum keeps the background under the
line; the fit takes it out, so below the edge the fit gives about 0 where the sum gives the background. Points
with no monitor or a slow one are left out, as in ``exafs``. **A point whose spectrum holds no count in the box**
makes the whole series' fit raise (fitcore ``peaks._poisson_step`` divides by its zero weights, LinAlgError);
``fitted`` then gives such points 0 with one count's error, as the window sum does, fits the series again
without them, and its notes name them (a scan of empty points only gets those rows and no fit). Measured on 180 real
energy scans (``docs/notes/2026-12-08-exafs-fit-lines.md``): every one fits with the line named; the
background under the line matters at the top of a scan (see the note).
"""
from dataclasses import dataclass, field

import numpy as np

from . import absorbers as absmod
from .fitcore import fluorescence as fluo
from .errors import as_model

COLUMNS = ('energy_eV', 'I0', 'IF', 'mu', 'mu_err')
# the owner, 2026-12-08: "if monc is below 2000 cps then don't bother with that data": a point whose monitor
# counted below this rate (counts per second of the block's real time) is left out, and the notes say how many
MIN_MONITOR_CPS = 2000.0
MERGE_TOL_EV = 0.1           # points of different scans closer than this in energy are merged


@dataclass
class ExafsResult:
    rows: np.ndarray          # (N, 5): energy (eV), I0, IF, mu, mu_err, as COLUMNS
    scans: list               # the scan of each row
    absorber: np.ndarray      # the absorber factor applied to each row's IF
    window: tuple
    command: str
    notes: list = field(default_factory=list)
    merged: bool = False
    fits: dict = None         # after ``fitted``: each scan's Fit lines result (fit_line_series' dict)

    def merge(self, tol_ev=MERGE_TOL_EV):
        """One row per energy: rows of different scans within ``tol_ev`` added as ΣIF / ΣI0 (the counts
        and monitors summed; mu's error from the summed counts and monitors). Several points of one scan in a
        row (a fixed-energy scan, or steps finer than ``tol_ev``) are merged too, and the notes say so."""
        order = np.argsort(self.rows[:, 0], kind='stable')
        out, groups, owners = [], [], []
        for i in order:
            row = self.rows[i]
            if groups and abs(row[0] - groups[-1][0][0]) <= tol_ev:
                groups[-1].append(row)
                owners[-1].append(self.scans[i])
            else:
                groups.append([row])
                owners.append([self.scans[i]])
        notes = list(self.notes)
        folded = {}
        for o in owners:
            for scan in set(o):
                if o.count(scan) > 1:
                    folded[scan] = folded.get(scan, 0) + o.count(scan)
        for scan, k in sorted(folded.items()):
            notes.append('scan %d: %d points within %g eV of another of its own merged into one row (a '
                         'fixed-energy scan?)' % (scan, k, tol_ev))
        for g in groups:
            g = np.array(g)
            i0, ifl = g[:, 1].sum(), g[:, 2].sum()
            mu = ifl / i0
            # σ_mu² = Σ (I0_i σ_mu,i)² / (Σ I0)²: each row's IF error carried into the sum, the monitors
            # taken as exact in the sum (their own term is in each σ_mu,i)
            err = np.sqrt(np.sum((g[:, 1] * g[:, 4]) ** 2)) / i0
            out.append([np.average(g[:, 0], weights=g[:, 1]), i0, ifl, mu, err])
        return ExafsResult(np.array(out).reshape(-1, 5), sorted(set(self.scans)), np.full(len(out), np.nan),
                           self.window, self.command + ', merged (sum IF / sum I0, %g eV)' % tol_ev, notes,
                           merged=True)

    def save(self, path):
        """A column file Athena and Larch read (``larch.io.read_ascii``: the last '#' line names the columns).
        Several scans unmerged would be one file whose energy restarts at each scan, which Athena and Larch
        read as one scan going back and forth: ``merge()`` them first, or save each scan on its own."""
        if not self.merged and len(set(self.scans)) > 1:
            raise ValueError('rows of %d scans: merge() them first, or save each scan on its own'
                             % len(set(self.scans)))
        with open(path, 'w', newline='\n', encoding='utf-8') as f:
            f.write('# LSS_Reader EXAFS output (lss_core.exafs)\n')
            f.write('# %s\n' % self.command)
            f.write('# line window: %g-%g keV; I0: the monitor (gain-corrected); IF: the line counts, '
                    'x real/live time, x the absorber factor\n' % tuple(self.window))
            for n in self.notes:
                f.write('# %s\n' % n)
            f.write('# ' + '  '.join(COLUMNS) + '\n')
            for row in self.rows:
                f.write('%.3f  %.6g  %.6g  %.6g  %.4g\n' % tuple(row))
        return path


def _too_slow(m, par, min_cps):
    """True when the monitor ``m`` counted below ``min_cps`` per second of the block's real time (#@CTIME);
    False when no rate is asked for or the real time is not known."""
    if not min_cps:
        return False
    try:
        t = float(par['Time'][1])
    except (KeyError, IndexError, TypeError, ValueError):
        return False
    return t > 0 and m / t < float(min_cps)


def _slow_note(scan, k, monitor, min_cps):
    return ('scan %d: %d point%s with %s below %g counts/s left out' % (scan, k, '' if k == 1 else 's', monitor,
                                                                      float(min_cps)))


def _absorber(exp, scan, energy_kev, mode, calibrated_foils, absfac):
    p = exp.scans[scan].parameters
    n = p.get('Absorber')
    if absfac is not None:
        return fluo.absorber_factor(absfac, n)
    if not n:
        return 1.0
    if mode == 'scan':
        return fluo.absorber_factor(exp.absorber_model(scan, calibrated_foils), n)
    model, why = absmod.for_energy(energy_kev, calibrated_foils)
    if model is None:
        raise ValueError('scan %d has absorber %s in, and its factor at %.3f keV is not known (%s): give absfac='
                         % (scan, n, energy_kev, why))
    return fluo.absorber_factor(model, n)


def exafs(exp, scans, window, channels=None, monitor='Monc', monitor_gain=True, absorbers='point',
          calibrated_foils=True, absfac=None, errors=None, min_monitor_cps=MIN_MONITOR_CPS):
    """The EXAFS curve of the energy scans ``scans`` of ``exp`` (an ``Experiment``): see the module
    docstring. ``window``: the line's (lo, hi) in keV; ``absorbers``: 'point' or 'scan'; ``absfac``: a fixed
    factor per unit (or ``absorbers.Foils``) for every point instead; ``errors``: as ``fluorescence`` (the
    monitor's term from the budget model, or Poisson in 'legacy'); ``min_monitor_cps``: points whose monitor
    counted below this rate are left out (``MIN_MONITOR_CPS``, the owner's 2000 counts/s; 0 keeps them)."""
    if absorbers not in ('point', 'scan'):
        raise ValueError("absorbers: 'point' or 'scan'")
    from .experiment import monitor_factor
    model = as_model(errors)
    rows, owners, factors, notes = [], [], [], []
    no_monitor, mismatch, slow = {}, {}, {}
    for scan, num, data, par in exp.spectra(scans, channels):
        if par.get('CalibMismatch'):
            mismatch[scan] = mismatch.get(scan, 0) + 1
        if par.get('Energy') is None:
            raise ValueError('scan %d, point %s: its MCA block has no #Energy line, so the point has no energy'
                             % (scan, num))
        e_kev = float(par['Energy'])
        m = float(data[monitor])
        if not m > 0:                               # a beam dump, a gap: the point has no mu; left out, said
            no_monitor[scan] = no_monitor.get(scan, 0) + 1
            continue
        if _too_slow(m, par, min_monitor_cps):      # the owner's 2000 counts/s: left out, said
            slow[scan] = slow.get(scan, 0) + 1
            continue
        s = fluo.normalise_spectrum(data['Vortex'], par, None, par['Calib'])     # energy axis, raw counts
        n_counts = float(fluo.window_sum(s, window[0], window[1])[0])
        tc = par['Time'][1] / par['Time'][2]
        a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
        g = 1.0
        if monitor_gain and monitor == 'Monc':
            g, known = monitor_factor(exp.scans[scan].parameters, True, False, None)
            if not known:
                g = 1.0
                note = 'scan %d: Monc gain unknown, no gain factor' % scan
                if note not in notes:
                    notes.append(note)
        i0 = m / g                                  # the monitor on the reference gain's scale
        ifl = n_counts * tc * a
        mu = ifl / i0
        if model.budget:
            u = float(model.monitor.relative(m))
        else:
            u = 1.0 / np.sqrt(m)
        # the counting error from the counts themselves (at least one), not as mu x a relative error, which
        # is 0 at a point with no counts (review of #363); the monitor's term as before
        err = np.sqrt(max(n_counts, 1.0) * (tc * a) ** 2 + (ifl * u) ** 2) / i0
        rows.append([e_kev * 1000.0, i0, ifl, mu, err])
        owners.append(scan)
        factors.append(a)
    for scan, k in sorted(mismatch.items()):
        notes.append('scan %d: %d point%s whose elements have different energy calibrations, summed on the first '
                     "one's axis" % (scan, k, '' if k == 1 else 's'))
    for scan, k in sorted(no_monitor.items()):
        notes.append('scan %d: %d point%s with no %s left out' % (scan, k, '' if k == 1 else 's', monitor))
    for scan, k in sorted(slow.items()):
        notes.append(_slow_note(scan, k, monitor, min_monitor_cps))
    command = ('EXAFS, scans=[%s], window=[%g:%g] keV, absorbers=%s, channels=%s'
               % (', '.join(str(n) for n in sorted(scans)), window[0], window[1],
                  'fixed' if absfac is not None else absorbers, 'all' if not channels else list(channels)))
    return ExafsResult(np.array(rows, float).reshape(-1, 5), owners, np.array(factors), tuple(window), command,
                       notes)


# L3 edges the fitcore line table (xrf_lines.TABLE) does not hold, with their La1 (keV; X-ray data booklet,
# tables 1-1 and 1-2): lanthanide L3 edges between the table's Gd and Lu and below them
_MORE_L3 = {'Nd L': (6.208, 5.2302), 'Sm L': (6.7162, 5.6361), 'Eu L': (6.9769, 5.8457), 'Tb L': (7.514, 6.2728),
            'Dy L': (7.7901, 6.4952)}
EDGE_TOLERANCE_KEV = 0.06


def edge_line(e0_kev, tolerance_kev=EDGE_TOLERANCE_KEV):
    """(family, edge keV, main line keV) of the K or L3 edge nearest ``e0_kev`` (an ``escan``'s first argument),
    the main line Ka1 or La1, or None when no edge is within ``tolerance_kev``. The families of fitcore's line
    table (``xrf_lines.TABLE``) and the lanthanides of ``_MORE_L3``."""
    from .fitcore import xrf_lines
    edges = {k: (v[1], v[2].get('Ka1', v[2].get('La1'))) for k, v in xrf_lines.TABLE.items()}
    edges.update(_MORE_L3)
    name = min(edges, key=lambda k: abs(edges[k][0] - e0_kev))
    if abs(edges[name][0] - e0_kev) > tolerance_kev:
        return None
    return name, edges[name][0], edges[name][1]


def _empty_in_box(spectrum, window):
    s = np.asarray(spectrum, float)
    w = (s[:, 0] >= window[0]) & (s[:, 0] <= window[1])
    return not np.any(s[w, 1])


def fitted(exp, scans, window, line_kev=None, background='quadratic', options=None, channels=None,
           monitor='Monc', monitor_gain=True, absorbers='point', calibrated_foils=True, absfac=None, errors=None,
           min_monitor_cps=MIN_MONITOR_CPS, **fit):
    """The EXAFS curve of ``scans`` with each point's line fitted (the window's Fit lines) instead of summed over
    ``window`` (keV): see the module docstring. Each scan is fitted as one series. ``line_kev``: the line's energy
    (names the line, which turns on Fit lines' check of the sum's line and its fallback, #407; None: the range
    only, as the window does unless its Fit options name a centre); ``background``: Fit lines' background;
    ``options``: a whole ``peaks.FitOptions`` instead (its ``x_range`` is set to ``window`` when None); ``fit``:
    ``FluorescenceResult.fit_lines``' keywords, over the window's defaults (Poisson, the width auto, 0.12 keV
    noise not set, Si escapes stripped, the beam energy the scan's first #Energy, #459). The other arguments as
    ``exafs``, ``min_monitor_cps`` too: points whose monitor counted below it are left out before the fit. Returns an ``ExafsResult`` whose IF is the fitted area on ``exafs``' scale, whose mu_err is the
    fit's error, and whose ``fits`` holds each scan's Fit lines result; points the fit gave no number are left
    out, and the notes say so, with each scan's fallback (#407) and the points left out."""
    import dataclasses
    from .fitcore import peaks
    from .experiment import monitor_factor
    if absorbers not in ('point', 'scan'):
        raise ValueError("absorbers: 'point' or 'scan'")
    window = (float(window[0]), float(window[1]))
    if options is None:
        o = peaks.FitOptions(background=background, n_peaks=1, x_range=window,
                             centres=[float(line_kev)] if line_kev is not None else [])
    else:
        o = options if options.x_range is not None else dataclasses.replace(options, x_range=window)
    rows, owners, factors, notes, fits = [], [], [], [], {}
    for scan in scans:
        pts = exp.spectra([scan], channels)
        flu = exp.fluorescence([scan], window=window, monitor=monitor, errors=errors, absfac=absfac,
                               monitor_gain=monitor_gain, channels=channels)
        p = exp.scans[scan].parameters
        g = 1.0
        if monitor_gain and monitor == 'Monc':
            g, known = monitor_factor(p, True, False, None)
            if not known:
                g = 1.0
                notes.append('scan %d: Monc gain unknown, no gain factor' % scan)
        a_flu = fluo.absorber_factor(absfac if absfac is not None else exp.absorber_model(scan), p.get('Absorber'))
        keep, none, slow = [], 0, 0
        for k, (_, num, data, par) in enumerate(pts):
            if par.get('Energy') is None:
                raise ValueError('scan %d, point %s: its MCA block has no #Energy line, so the point has no energy'
                                 % (scan, num))
            m = float(data[monitor])
            if not m > 0:
                none += 1
            elif _too_slow(m, par, min_monitor_cps):
                slow += 1
            else:
                keep.append(k)
        if none:
            notes.append('scan %d: %d point%s with no %s left out' % (scan, none, '' if none == 1 else 's', monitor))
        if slow:
            notes.append(_slow_note(scan, slow, monitor, min_monitor_cps))
        spectra, frows = flu.spectra, flu.rows

        def select(idx):
            flu.spectra = [spectra[k] for k in idx]
            flu.rows = [frows[k] for k in idx]
        select(keep)
        kw = dict(poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True, noise_set=False,
                  beam_kev=float(pts[keep[0]][3]['Energy']) if keep else None)
        kw.update(fit)
        if not keep:
            continue
        empty = []
        try:
            both = flu.fit_lines(o, **kw)
        except np.linalg.LinAlgError:
            empty = [k for k in keep if _empty_in_box(spectra[k], window)]
            if not empty:
                raise
            keep = [k for k in keep if k not in empty]
            notes.append('scan %d: the fit raised with point%s %s in (no count in the window: an aborted point?); '
                         '%s 0 with one count\'s error, as the window sum, and the scan fitted without %s'
                         % (scan, '' if len(empty) == 1 else 's', ', '.join(str(pts[k][1]) for k in empty),
                            'it is' if len(empty) == 1 else 'they are', 'it' if len(empty) == 1 else 'them'))
            select(keep)
            both = flu.fit_lines(o, **kw) if keep else None
        fits[scan] = both
        if both is not None and both.get('fallback'):
            notes.append('scan %d: fallback: %s' % (scan, both['fallback']))
        fitted_rows = dict(zip(keep, flu.rows)) if both is not None else {}
        nan = 0
        for k in sorted(set(keep) | set(empty)):
            _, _, data, par = pts[k]
            e_kev = float(par['Energy'])
            a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
            i0 = float(data[monitor]) / g
            if k in fitted_rows:
                area, err = float(fitted_rows[k][3]), float(fitted_rows[k][4])
                if not np.isfinite(area):
                    nan += 1
                    continue
                mu, mu_err = area * a / a_flu, err * a / a_flu
            else:                       # no count in the window: 0, the error one count's (``exafs``' rule)
                tc = par['Time'][1] / par['Time'][2]
                mu, mu_err = 0.0, tc * a / i0
            rows.append([e_kev * 1000.0, i0, mu * i0, mu, mu_err])
            owners.append(scan)
            factors.append(a)
        if nan:
            notes.append('scan %d: %d point%s the fit gave no number left out' % (scan, nan, '' if nan == 1 else 's'))
    command = ('EXAFS Fit lines, scans=[%s], window=[%g:%g] keV, line=%s, background=%s, absorbers=%s, channels=%s'
               % (', '.join(str(n) for n in sorted(scans)), window[0], window[1],
                  'the range only' if not o.centres else '%g keV' % o.centres[0], o.background,
                  'fixed' if absfac is not None else absorbers, 'all' if not channels else list(channels)))
    return ExafsResult(np.array(rows, float).reshape(-1, 5), owners, np.array(factors), window, command, notes,
                       fits=fits)
