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
  2-10.52 keV with #363, owner's "Yes, extend them"; 2-15 keV since 2026-12-11), else n × 50 µm Al in six binary-weighted foils (owner,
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
- **A monitor and a detector that disagree** (#531; the owner, 2026-12-09: "Leave them out", for "Monc drops
  only"; then "in all likelihood we should be more exclusive ... let's pick ~3 thresholds ... and then allow
  user to drag a bar to exclude doubtful data points"). The witness is the elastic scatter: its counts over the
  beam energy ± 0.15 keV, normalised as the line's (over the monitor). Where the sample saw what the monitor saw
  it stays level, and dividing by the monitor corrects the line too. Two tests:
  - **step:** at a monc drop (the monitor's rate ``MONC_DROP``, 5 %, or more below a Theil-Sen line through the 5
    points each side, ``local_deviation``), the witness more than ``WITNESS_SIGMA`` (4) times its scan's own
    scatter (1.4826 MAD, at least 0.5 %) off the same kind of line, up (the monitor read low) or down (the
    detector lower still);
  - **drift:** the witness more than a cut off a Theil-Sen line through every point on its side of the edge
    (``witness_drift``): a stretch where the two part slowly, which a line through neighbours follows (one real
    scan's monitor fell to 0.31 of its level over its last 28 points while the sample's flux fell to 0.47, and
    mu rose 42 %). The edge region (-20 to +50 eV) is judged by the step only.

  ``monc_level`` (``MONC_LEVELS``) picks the tests: 0 none; 1 the step; 2 the step and a drift over 10 %, the
  default; 3 every monc drop, and a drift over 5 %. ``drift_cut`` sets the drift's cut instead (the bar), and
  ``ExafsResult.recut`` cuts again without reading the scans again; the result's ``doubt`` holds each scan's
  tests per point. On 23738 points of 180 real energy scans (private, s33) the levels leave out 42 (0.18 %), 271
  (1.1 %) and 1450 (6.1 %). A wider window on the scatter's low side gained nothing there: near the edge it
  would take in the sample's own lines, and the witness's scatter (1.0 %) is the monitor's and the beam's, not
  the counts' (0.5 %). The notes say how many points each scan lost, and why.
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
    doubt: dict = None        # each scan's ``MonitorDoubt``, with every judged point's row (``recut``)
    level: int = None         # the monc level the rows were cut at (``MONC_LEVELS``)
    drift_cut: float = None   # the drift cut that replaced the level's (the bar), or None
    notes_base: list = None   # the notes but the monitor-and-detector ones
    monitor: str = 'Monc'

    def recut(self, level=None, drift_cut=None, sigma=None):
        """The same scans cut again at another monc ``level`` or ``drift_cut`` (``MonitorDoubt.out``) without
        reading them again: the rows of every point judged, less those the new cut leaves out (points the fit
        gave no number stay out), and the notes to match. ``sigma``: the step's cut (None: ``WITNESS_SIGMA``; 0
        turns the step test off). Only an unmerged result of ``exafs`` or ``fitted``."""
        sigma = WITNESS_SIGMA if sigma is None else sigma
        if self.merged or self.doubt is None:
            raise ValueError('recut: an unmerged result of exafs() or fitted()')
        level = self.level if level is None else level
        rows, owners, factors = [], [], []
        notes = list(self.notes_base or [])
        for scan, d in self.doubt.items():
            out, why = d.out(level, drift_cut, sigma)
            for k in range(len(d.energy_kev)):
                if not out[k] and np.isfinite(d.rows[k][3]):
                    rows.append(d.rows[k])
                    owners.append(scan)
                    factors.append(d.absorber[k])
            if out.any():
                notes.append(_doubt_note(scan, why, self.monitor, level, drift_cut, sigma))
        return ExafsResult(np.array(rows, float).reshape(-1, 5), owners, np.array(factors, float), self.window,
                           self.command, notes, fits=self.fits, doubt=self.doubt, level=level, drift_cut=drift_cut,
                           notes_base=self.notes_base, monitor=self.monitor)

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


# #531, the owner, 2026-12-09: "Leave them out", for "Monc drops only" (s27); "in all likelihood we should be more
# exclusive ... let's pick ~3 thresholds ... and then allow user to drag a bar to exclude doubtful data points"
# (s33). Module docstring, "A monitor and a detector that disagree".
MONC_DROP = 0.05            # a monc drop: ln(rate) this far or more below its neighbours' line
WITNESS_SIGMA = 4.0         # the step: the elastic over the monitor this many times its scan's scatter off its line
WITNESS_HALF_KEV = 0.15     # the elastic's window: the beam energy +- this (a wider low side gained nothing, s33)
WITNESS_NEIGHBOURS = 5      # each side, for the line through the neighbours
WITNESS_FLOOR = 0.005       # the least scatter a scan's sigma is taken to have (ln units)
DRIFT_EDGE_EV = (-20.0, 50.0)   # the edge region, judged by the step only: the elastic over the monitor changes
                                # there for real (the edge's absorption; s33's drift panel)
DRIFT_MIN_POINTS = 8        # a side of the edge with fewer usable points is not judged for drift
# the levels (s33; on 23738 points of 180 real scans 42, 271 and 1450 left out): which tests leave a point out
MONC_LEVELS = {
    0: dict(name='none', step=False, drift=None, every_drop=False),
    1: dict(name='steps', step=True, drift=None, every_drop=False),     # a step at a monc drop
    2: dict(name='drifts', step=True, drift=0.10, every_drop=False),    # and a drift over 10 %
    3: dict(name='strict', step=True, drift=0.05, every_drop=True),     # every monc drop, and a drift over 5 %
}
MONC_LEVEL = 2              # the default: more exclusive than the steps alone, as the owner expected


def _theil_sen(x, y):
    """(slope, intercept) of the Theil-Sen line through (x, y): the median pairwise slope, the median intercept."""
    dx = x[:, None] - x[None, :]
    dy = y[:, None] - y[None, :]
    m = dx > 0
    slope = float(np.median(dy[m] / dx[m])) if m.any() else 0.0
    return slope, float(np.median(y - slope * x))


def local_deviation(v, e, half=WITNESS_NEIGHBOURS):
    """ln v_k less a Theil-Sen line (the median pairwise slope, the median intercept) through ln v of the ``half``
    points each side of k (in the scan's order, k left out), in energy ``e``, at e_k: the study's (s16, s27) line,
    which takes a few dropped neighbours among its ten in its stride. nan where v_k is not positive, where fewer
    than 3 neighbours are usable, and where the nearest neighbour is more than 3 neighbour spacings away (a point
    across a gap, a restarted scan's first point, is not judged by a line taken over the gap)."""
    v = np.asarray(v, float)
    e = np.asarray(e, float)
    lv = np.full(len(v), np.nan)
    pos = np.isfinite(v) & (v > 0)
    lv[pos] = np.log(v[pos])
    d = np.full(len(v), np.nan)
    for k in range(len(v)):
        if not np.isfinite(lv[k]):
            continue
        j = np.r_[np.arange(max(0, k - half), k), np.arange(k + 1, min(len(v), k + 1 + half))]
        j = j[np.isfinite(lv[j])]
        if len(j) < 3:
            continue
        x, y = e[j], lv[j]
        sp = float(np.median(np.abs(np.diff(np.sort(x)))))
        if sp > 0 and np.min(np.abs(x - e[k])) > 3 * sp:
            continue
        slope, icpt = _theil_sen(x, y)
        d[k] = lv[k] - (icpt + slope * e[k])
    return d


def witness_drift(e_kev, witness, edge_kev):
    """ln ``witness`` less a Theil-Sen line through every point on its side of the edge: below the edge +
    ``DRIFT_EDGE_EV[0]`` eV, or above it + ``DRIFT_EDGE_EV[1]``. A stretch where the monitor and the detector part
    (a monitor that falls for a scan's last 28 points while the sample's flux does not, s33) stands off that line,
    where a line through neighbours follows it. nan in the edge region, on a side with fewer than
    ``DRIFT_MIN_POINTS`` usable points, where the witness is not positive, and everywhere when ``edge_kev`` is
    None."""
    e = np.asarray(e_kev, float)
    w = np.asarray(witness, float)
    d = np.full(len(e), np.nan)
    if edge_kev is None:
        return d
    lw = np.full(len(w), np.nan)
    pos = np.isfinite(w) & (w > 0)
    lw[pos] = np.log(w[pos])
    fe = 1000.0 * (e - float(edge_kev))
    for side in (fe < DRIFT_EDGE_EV[0], fe > DRIFT_EDGE_EV[1]):
        ok = side & np.isfinite(lw)
        if ok.sum() >= DRIFT_MIN_POINTS:
            slope, icpt = _theil_sen(e[ok], lw[ok])
            d[ok] = lw[ok] - (icpt + slope * e[ok])
    return d


@dataclass
class MonitorDoubt:
    """One scan's tests of its monitor against its detector, per point judged (every point with a monitor that is
    not slow, in the scan's order), and the row each point gives, so that ``ExafsResult.recut`` can leave out
    more or fewer of them without reading the scan again (the owner's bar)."""
    energy_kev: np.ndarray
    d_monc: np.ndarray        # the monitor rate against its neighbours' line (ln; ``local_deviation``)
    step: np.ndarray          # the witness against its neighbours' line, over the scan's sigma
    drift: np.ndarray         # the witness against its side of the edge's line (ln; ``witness_drift``); nan: not judged
    sigma: float              # the witness's scatter (1.4826 MAD, at least WITNESS_FLOOR); nan: too few points
    witness: np.ndarray = None    # the elastic over the monitor itself (normalised as the line's)
    rows: np.ndarray = None   # (N, 5): each point's row as COLUMNS; nan where the fit gave no number
    absorber: np.ndarray = None

    def out(self, level=MONC_LEVEL, drift_cut=None, sigma=WITNESS_SIGMA):
        """(left out, reason) per point at ``level`` (``MONC_LEVELS``). The reason: 'step' (a monc drop whose
        witness stands more than ``sigma`` off its neighbours), 'drift' (the witness more than the cut off its
        side's line), 'drop' (any other monc drop, at level 3) or ''. ``drift_cut`` (ln units, 0.10 for 10 %)
        replaces the level's cut, and turns the drift test on at levels 0 and 1: the bar."""
        if level not in MONC_LEVELS:
            raise ValueError('monc_level: one of %s' % sorted(MONC_LEVELS))
        L = MONC_LEVELS[level]
        n = len(self.energy_kev)
        why = np.full(n, '', dtype=object)
        drop = np.isfinite(self.d_monc) & (self.d_monc <= -MONC_DROP)
        if L['every_drop']:
            why[drop] = 'drop'
        if L['step'] and sigma:
            why[drop & np.isfinite(self.step) & (np.abs(self.step) > float(sigma))] = 'step'
        cut = L['drift'] if drift_cut is None else drift_cut
        if cut:
            why[(why == '') & np.isfinite(self.drift) & (np.abs(self.drift) > float(cut))] = 'drift'
        return why != '', why


def monitor_doubt(e_kev, rate, witness, edge_kev=None):
    """``MonitorDoubt`` of one scan (no rows): ``rate`` the monitor's counts per second, ``witness`` the elastic's
    counts normalised as the line's (over the monitor), each per point in the scan's order; ``edge_kev`` the edge
    (None: no drift test)."""
    e = np.asarray(e_kev, float)
    dm = local_deviation(rate, e)
    dw = local_deviation(witness, e)
    v = dw[np.isfinite(dw)]
    s = max(1.4826 * float(np.median(np.abs(v - np.median(v)))), WITNESS_FLOOR) if len(v) >= 5 else float('nan')
    return MonitorDoubt(e, dm, dw / s, witness_drift(e, witness, edge_kev), s, np.asarray(witness, float))


def witness_outliers(e_kev, rate, witness, sigma=WITNESS_SIGMA):
    """The indices of one scan's points the step test leaves out (level 1): ``rate`` the monitor's counts per
    second, ``witness`` the elastic's counts normalised as the line's (over the monitor), each per point in the
    scan's order. A point is left out where its rate is ``MONC_DROP`` or more below its neighbours' line
    (``local_deviation``) and its witness stands more than ``sigma`` times the scan's scatter (1.4826 MAD of the
    witness's deviations, at least ``WITNESS_FLOOR``) off its own line: the rule of the study the owner chose from
    (s27, option (a)). Empty when ``sigma`` is 0 or None, or fewer than 5 points can be judged."""
    if not sigma:
        return []
    out, _ = monitor_doubt(e_kev, rate, witness).out(level=1, sigma=sigma)
    return [int(k) for k in np.flatnonzero(out)]


def _witness(spectrum, e_kev, tc, a, i0):
    """The elastic's counts over the beam energy +- ``WITNESS_HALF_KEV``, normalised as the line's (x real/live
    time x the absorber factor / the monitor). nan where the spectrum does not hold the whole window (a spectrum
    cut below the beam has no elastic to witness with), so that point is not judged."""
    lo, hi = e_kev - WITNESS_HALF_KEV, e_kev + WITNESS_HALF_KEV
    if not (i0 > 0) or lo < spectrum[0][0] or hi > spectrum[-1][0]:
        return float('nan')
    el = float(fluo.window_sum(spectrum, lo, hi)[0])
    return el * tc * a / i0


def _rate(m, par):
    """The monitor's counts per second of the block's real time; nan where the real time is not known."""
    try:
        t = float(par['Time'][1])
    except (KeyError, IndexError, TypeError, ValueError):
        return float('nan')
    return m / t if t > 0 else float('nan')


def _doubt_note(scan, why, monitor, level, drift_cut, sigma):
    """The note of one scan's points left out where its monitor and its detector disagreed, by reason."""
    n = int(np.sum(why != ''))
    parts = []
    k = int(np.sum(why == 'step'))
    if k:
        parts.append('%d where %s dropped and the elastic over it stood more than %g sigma off its neighbours'
                     % (k, monitor, float(sigma)))
    k = int(np.sum(why == 'drift'))
    if k:
        cut = MONC_LEVELS[level]['drift'] if drift_cut is None else drift_cut
        parts.append('%d where the elastic over %s drifted more than %g %% off its line on its side of the edge'
                     % (k, monitor, 100 * float(cut)))
    k = int(np.sum(why == 'drop'))
    if k:
        parts.append('%d more %s drops' % (k, monitor))
    return ('scan %d: %d point%s left out where %s and the detector disagreed (level %d, %s%s): %s'
            % (scan, n, '' if n == 1 else 's', monitor, level, MONC_LEVELS[level]['name'],
               '' if drift_cut is None else ', drift cut %g %%' % (100 * float(drift_cut)), '; '.join(parts)))


def scan_start_kev(exp, scan):
    """The scan's start energy (keV), its command's first argument (an ``escan``'s), or None: the one parse of it
    (``_scan_edge``, ``default_box``)."""
    try:
        return float(exp.scans[scan].command.split()[1])
    except (AttributeError, IndexError, KeyError, ValueError):
        return None


def _scan_edge(exp, scan):
    """The K or L3 edge (keV) nearest the scan's first energy (an ``escan``'s first argument), or None."""
    e0 = scan_start_kev(exp, scan)
    r = None if e0 is None else edge_line(e0)
    return None if r is None else r[1]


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
          calibrated_foils=True, absfac=None, errors=None, min_monitor_cps=MIN_MONITOR_CPS,
          witness_sigma=WITNESS_SIGMA, monc_level=MONC_LEVEL, drift_cut=None):
    """The EXAFS curve of the energy scans ``scans`` of ``exp`` (an ``Experiment``): see the module
    docstring. ``window``: the line's (lo, hi) in keV; ``absorbers``: 'point' or 'scan'; ``absfac``: a fixed
    factor per unit (or ``absorbers.Foils``) for every point instead; ``errors``: as ``fluorescence`` (the
    monitor's term from the budget model, or Poisson in 'legacy'); ``min_monitor_cps``: points whose monitor
    counted below this rate are left out (``MIN_MONITOR_CPS``, the owner's 2000 counts/s; 0 keeps them);
    ``monc_level``: which points where the monitor and the detector disagree are left out (``MONC_LEVELS``: 0
    none, 1 steps, 2 and drifts, the default, 3 strict); ``drift_cut``: the drift test's cut instead of the
    level's (ln units, 0.10 for 10 %); ``witness_sigma``: the step test's cut (``WITNESS_SIGMA``, 4 sigma; 0 turns
    it off). The result's ``recut`` cuts again at another level or drift cut."""
    if absorbers not in ('point', 'scan'):
        raise ValueError("absorbers: 'point' or 'scan'")
    if monc_level not in MONC_LEVELS:
        raise ValueError('monc_level: one of %s' % sorted(MONC_LEVELS))
    from .experiment import monitor_factor
    model = as_model(errors)
    notes = []
    no_monitor, mismatch, slow = {}, {}, {}
    cand = []           # (scan, row, absorber factor, energy keV, monitor rate, witness): judged per scan below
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
        cand.append((scan, [e_kev * 1000.0, i0, ifl, mu, err], a, e_kev, _rate(m, par),
                     _witness(s, e_kev, tc, a, i0)))
    by = {}
    for c in cand:
        by.setdefault(c[0], []).append(c)
    doubt = {}
    for scan, cc in by.items():                     # #531: each scan's monitor against its detector
        d = monitor_doubt([c[3] for c in cc], [c[4] for c in cc], [c[5] for c in cc], _scan_edge(exp, scan))
        d.rows = np.array([c[1] for c in cc], float).reshape(-1, 5)
        d.absorber = np.array([c[2] for c in cc], float)
        doubt[scan] = d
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
    return ExafsResult(np.zeros((0, 5)), [], np.zeros(0), tuple(window), command, [], doubt=doubt,
                       level=monc_level, notes_base=notes, monitor=monitor).recut(monc_level, drift_cut,
                                                                                  witness_sigma)


# L3 edges the fitcore line table (xrf_lines.TABLE) does not hold, with their La1 (keV; X-ray data booklet,
# tables 1-1 and 1-2): lanthanide L3 edges between the table's Gd and Lu and below them
_MORE_L3 = {'Nd L': (6.208, 5.2302), 'Sm L': (6.7162, 5.6361), 'Eu L': (6.9769, 5.8457), 'Tb L': (7.514, 6.2728),
            'Dy L': (7.7901, 6.4952)}
EDGE_TOLERANCE_KEV = 0.06


def edge_table():
    """{family: (its K or L3 edge, its main line Ka1 or La1), keV}: the families of fitcore's line table
    (``xrf_lines.TABLE``) and the lanthanides of ``_MORE_L3``."""
    from .fitcore import xrf_lines
    edges = {k: (v[1], v[2].get('Ka1', v[2].get('La1'))) for k, v in xrf_lines.TABLE.items()}
    edges.update(_MORE_L3)
    return edges


def edge_line(e0_kev, tolerance_kev=EDGE_TOLERANCE_KEV):
    """(family, edge keV, main line keV) of the K or L3 edge nearest ``e0_kev`` (an ``escan``'s first argument),
    the main line Ka1 or La1, or None when no edge is within ``tolerance_kev``. The families of ``edge_table``."""
    edges = edge_table()
    name = min(edges, key=lambda k: abs(edges[k][0] - e0_kev))
    if abs(edges[name][0] - e0_kev) > tolerance_kev:
        return None
    return name, edges[name][0], edges[name][1]


DEFAULT_BOX_HALF_KEV = 0.275    # keV: the box around the edge's line (tests/tools/exafs_batch.py's --half, #531)


def default_box(exp, scans, half_kev=DEFAULT_BOX_HALF_KEV):
    """(lo, hi) keV: the summing box ``exafs`` uses when none is given (the experiment layout, #399): the line of the
    edge nearest the first scan's start energy (``scan_start_kev``; ``edge_line``) ± ``half_kev``, as the batch tool
    chooses it. Raises ValueError, saying to give window=, for a scan with no start energy to read or an energy with
    no edge of the table within EDGE_TOLERANCE_KEV, or for no scans."""
    scans = sorted(int(s) for s in scans)
    if not scans:
        raise ValueError('no scans given: the box is read from the first energy scan\'s start energy (or give '
                         'window=(lo, hi) keV)')
    n = scans[0]
    e0 = scan_start_kev(exp, n)
    if e0 is None:
        raise ValueError('scan %d has no start energy (an escan\'s first number): give window=(lo, hi) keV' % n)
    found = edge_line(e0)
    if found is None:
        raise ValueError('no edge of the table within %g keV of %g keV: give window=(lo, hi) keV'
                         % (EDGE_TOLERANCE_KEV, e0))
    line = float(found[2])
    return (line - half_kev, line + half_kev)


def script_line(scans, window, fitted=False, **kw):
    """The recipe (lss_core.live) of ``Experiment.exafs(scans, window, fitted, **kw)``: errors= always written (a
    recipe without it would be remade with another default)."""
    from .errors import as_model, script_kw
    kw = dict(kw)
    errors = script_kw(as_model(kw.pop('errors', None)))
    words = ['window=(%r, %r)' % (float(window[0]), float(window[1])), 'fitted=%r' % bool(fitted)]
    words += ['%s=%r' % (k, kw[k]) for k in sorted(kw) if kw[k] is not None]
    words.append(errors)
    return 'res = exp.exafs(%r, %s)\n' % (sorted(int(s) for s in scans), ', '.join(words))


def _empty_in_box(spectrum, window):
    s = np.asarray(spectrum, float)
    w = (s[:, 0] >= window[0]) & (s[:, 0] <= window[1])
    return not np.any(s[w, 1])


def fitted(exp, scans, window, line_kev=None, background='quadratic', options=None, channels=None,
           monitor='Monc', monitor_gain=True, absorbers='point', calibrated_foils=True, absfac=None, errors=None,
           min_monitor_cps=MIN_MONITOR_CPS, witness_sigma=WITNESS_SIGMA, monc_level=MONC_LEVEL, drift_cut=None,
           **fit):
    """The EXAFS curve of ``scans`` with each point's line fitted (the window's Fit lines) instead of summed over
    ``window`` (keV): see the module docstring. Each scan is fitted as one series. ``line_kev``: the line's energy
    (names the line, which turns on Fit lines' check of the sum's line and its fallback, #407; None: the range
    only, as the window does unless its Fit options name a centre); ``background``: Fit lines' background;
    ``options``: a whole ``peaks.FitOptions`` instead (its ``x_range`` is set to ``window`` when None); ``fit``:
    ``FluorescenceResult.fit_lines``' keywords, over the window's defaults (Poisson, the width auto, 0.12 keV
    noise not set, Si escapes stripped, the beam energy the scan's first #Energy, #459). The other arguments as
    ``exafs``, ``min_monitor_cps``, ``monc_level``, ``drift_cut`` and ``witness_sigma`` too: points whose monitor
    counted below it are left out before the fit; points whose monitor and detector disagreed (the elastic their
    witness) are fitted with the rest (their spectra are sound: only the monitor they are divided by is off) and
    left out after, so that ``recut`` can cut again without fitting again. Returns an ``ExafsResult`` whose IF is
    the fitted area on ``exafs``' scale, whose mu_err is the fit's error, and whose ``fits`` holds each scan's Fit
    lines result; points the fit gave no number are left out, and the notes say so, with each scan's fallback
    (#407) and the points left out."""
    import dataclasses
    from .fitcore import peaks
    from .experiment import monitor_factor
    if absorbers not in ('point', 'scan'):
        raise ValueError("absorbers: 'point' or 'scan'")
    if monc_level not in MONC_LEVELS:
        raise ValueError('monc_level: one of %s' % sorted(MONC_LEVELS))
    window = (float(window[0]), float(window[1]))
    if options is None:
        o = peaks.FitOptions(background=background, n_peaks=1, x_range=window,
                             centres=[float(line_kev)] if line_kev is not None else [])
    else:
        o = options if options.x_range is not None else dataclasses.replace(options, x_range=window)
    notes, fits, doubt = [], {}, {}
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
        judged = list(keep)                         # #531: each judged point's monitor against its detector
        ens, rts, wit = [], [], []
        for k in judged:
            _, _, data, par = pts[k]
            e_kev, m = float(par['Energy']), float(data[monitor])
            s = fluo.normalise_spectrum(data['Vortex'], par, None, par['Calib'])
            a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
            ens.append(e_kev)
            rts.append(_rate(m, par))
            wit.append(_witness(s, e_kev, par['Time'][1] / par['Time'][2], a, m / g))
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
        rows, factors = [], []
        for k in judged:                # every judged point's row; nan where the fit gave none (left out)
            _, _, data, par = pts[k]
            e_kev = float(par['Energy'])
            a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
            i0 = float(data[monitor]) / g
            if k in fitted_rows:
                area, err = float(fitted_rows[k][3]), float(fitted_rows[k][4])
                if not np.isfinite(area):
                    nan += 1
                mu, mu_err = area * a / a_flu, err * a / a_flu
            elif k in empty:            # no count in the window: 0, the error one count's (``exafs``' rule)
                tc = par['Time'][1] / par['Time'][2]
                mu, mu_err = 0.0, tc * a / i0
            else:
                mu = mu_err = float('nan')
            rows.append([e_kev * 1000.0, i0, mu * i0, mu, mu_err])
            factors.append(a)
        d = monitor_doubt(ens, rts, wit, _scan_edge(exp, scan))
        d.rows = np.array(rows, float).reshape(-1, 5)
        d.absorber = np.array(factors, float)
        doubt[scan] = d
        if nan:
            notes.append('scan %d: %d point%s the fit gave no number left out' % (scan, nan, '' if nan == 1 else 's'))
    command = ('EXAFS Fit lines, scans=[%s], window=[%g:%g] keV, line=%s, background=%s, absorbers=%s, channels=%s'
               % (', '.join(str(n) for n in sorted(scans)), window[0], window[1],
                  'the range only' if not o.centres else '%g keV' % o.centres[0], o.background,
                  'fixed' if absfac is not None else absorbers, 'all' if not channels else list(channels)))
    return ExafsResult(np.zeros((0, 5)), [], np.zeros(0), window, command, [], fits=fits, doubt=doubt,
                       level=monc_level, notes_base=notes, monitor=monitor).recut(monc_level, drift_cut,
                                                                                  witness_sigma)
