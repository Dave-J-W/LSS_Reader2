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
gets 0 with one count's error, as the window sum gives it; the series is fitted without it, and the notes name it
(a scan of empty points only gets those rows and no fit). Until #626 such a point made the whole series' fit raise
(fitcore's Poisson step divided by its zero weights), and ``fitted`` caught that; fitcore now gives an empty
spectrum 0 with one count's error itself, and ``fitted`` sets such points aside before the fit, so its numbers
stay the window sum's. Measured on 180 real
energy scans (``docs/notes/2026-12-08-exafs-fit-lines.md``): every one fits with the line named; the
background under the line matters at the top of a scan (see the note).
"""
from dataclasses import dataclass, field

import numpy as np

from . import absorbers as absmod
from . import monitordoubt as md
from . import prereduce
from .fitcore import fluorescence as fluo
from .fitcore.target import BOOKLET_L3 as _MORE_L3
from .errors import as_model

COLUMNS = ('energy_eV', 'I0', 'IF', 'mu', 'mu_err')
# the owner, 2026-12-08: "if monc is below 2000 cps then don't bother with that data": a point whose monitor
# counted below this rate (counts per second of the block's real time) is left out, and the notes say how many
MIN_MONITOR_CPS = 2000.0
I0_DEFAULT = 'the monitor (gain-corrected)'       # what I0 is with Monc and its gain (the saved file's words)


def i0_words(monitor='Monc', monitor_gain=True, per_photon=False, divide_by=None, photons_dark=True):
    """(words, short) for what a point's I0 is (#936: the saved file and the command line said the monitor's words
    whatever it was divided by): the long words for the file's header, and the short name the command line adds
    ('' for the default, Monc with its gain)."""
    from . import divisor
    d = 'Monc' if divide_by is None else divisor.check(divide_by)
    if d == 'Monc' and per_photon:
        return ("Monc per incident photon at each point's energy%s"
                % (", its dark rate subtracted" if photons_dark else ''), 'Monc photons')
    if d == 'Monc':
        if monitor != 'Monc':
            return 'the monitor %s' % monitor, str(monitor)
        return (I0_DEFAULT, '') if monitor_gain else ('the monitor', 'Monc, no gain')
    if d == 'Monp':
        return ("Monp (the scan's own column)%s" % (', gain-corrected where its header records the gain'
                                                    if monitor_gain else ''), 'Monp')
    if d == 'time':
        return "the spectrum's real time (counts per second)", 'real time'
    return 'nothing (counts)', 'nothing'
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
    settings: object = None   # the ``monitordoubt.Settings`` the rows were cut with (None: the defaults)
    glitches: list = None     # the glitch energies (keV) of the set (``monitordoubt.mark_glitches``)
    i0: str = I0_DEFAULT      # what I0 is, as the saved file says it (#936: before, always the monitor's words)
    provenance: object = field(default=None, repr=False, compare=False)   # lss_core.prereduce.Provenance (#938): the
    #                           settings and each row's factors (a merged result: every point that went into it)

    def recut(self, level=None, drift_cut=None, sigma=None, settings=None):
        """The same scans cut again at another monc ``level`` or ``drift_cut`` (``MonitorDoubt.out``) without
        reading them again: the rows of every point judged, less those the new cut leaves out (points the fit
        gave no number stay out), and the notes to match. ``sigma``: the step's cut (None: the settings',
        ``WITNESS_SIGMA``; 0 turns the step test off); ``settings``: a ``monitordoubt.Settings`` (None: the
        result's). Only an unmerged result of ``exafs`` or ``fitted``."""
        if self.merged or self.doubt is None:
            raise ValueError('recut: an unmerged result of exafs() or fitted()')
        settings = self.settings if settings is None else settings
        s = settings or md.SETTINGS
        sigma = s.witness_sigma if sigma is None else sigma
        level = self.level if level is None else level
        rows, owners, factors, made = [], [], [], []
        notes = list(self.notes_base or [])
        if self.glitches:
            notes.append('glitches: the beam changed at %s keV in several of these scans'
                         % ', '.join('%.4f' % g for g in self.glitches))
        for scan, d in self.doubt.items():
            out, why = d.out(level, drift_cut, sigma, s)
            for k in range(len(d.energy_kev)):
                if not out[k] and np.isfinite(d.rows[k][3]):
                    rows.append(d.rows[k])
                    owners.append(scan)
                    factors.append(d.absorber[k])
                    if getattr(d, 'factors', None) is not None:     # #938: each point's factors, as applied
                        made.append(d.factors[k])
            kept = int(np.sum(d.kept_by_detector(s) & ~out)) if level in (1, 2) else 0
            if out.any() or kept:
                notes.append(_doubt_note(scan, why, self.monitor, level, drift_cut, sigma, s, kept))
        return ExafsResult(np.array(rows, float).reshape(-1, 5), owners, np.array(factors, float), self.window,
                           self.command, notes, fits=self.fits, doubt=self.doubt, level=level, drift_cut=drift_cut,
                           notes_base=self.notes_base, monitor=self.monitor, settings=settings,
                           glitches=self.glitches, i0=self.i0,
                           provenance=None if self.provenance is None else self.provenance.with_rows(made))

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
                           merged=True, i0=self.i0, provenance=self.provenance)     # #938: every point merged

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
            f.write('# line window: %g-%g keV; I0: %s; IF: the line counts, '
                    'x real/live time, x the absorber factor\n' % (tuple(self.window) + (self.i0,)))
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
# (s33). The rule for every technique since #601 (``lss_core.monitordoubt``, its docstring): these names are its
# EXAFS witness's, kept for scripts and tests. Module docstring, "A monitor and a detector that disagree".
MONC_DROP = md.SETTINGS.monc_drop           # a monc drop: ln(rate) this far or more below its neighbours' line
WITNESS_SIGMA = md.SETTINGS.witness_sigma   # the step: the elastic over the monitor this many times its scatter off
                                            # its line
WITNESS_HALF_KEV = 0.15     # the elastic's window: the beam energy +- this (a wider low side gained nothing, s33)
WITNESS_NEIGHBOURS = md.NEIGHBOURS          # each side, for the line through the neighbours
WITNESS_FLOOR = md.SETTINGS.witness_floor   # the least scatter a scan's sigma is taken to have (ln units)
DRIFT_EDGE_EV = (-20.0, 50.0)   # the edge region, judged by the step only: the elastic over the monitor changes
                                # there for real (the edge's absorption; s33's drift panel)
DRIFT_MIN_POINTS = md.SETTINGS.drift_min_points     # a side of the edge with fewer usable points is not judged
GLITCH_TOL_KEV = 0.002      # beam events within 2 eV in several scans of a set: one glitch (#601)
# the levels (s33; on 23738 points of 180 real scans 42, 271 and 1450 left out by #559's tests): which tests leave a
# point out (lss_core.monitordoubt.LEVELS, its table)
MONC_LEVELS = {
    0: dict(name='none', step=False, drift=None, every_drop=False),
    1: dict(name='steps', step=True, drift=None, every_drop=False),     # a step at a monc drop
    2: dict(name='drifts', step=True, drift=0.10, every_drop=False),    # and a drift over 10 %
    3: dict(name='strict', step=True, drift=0.05, every_drop=True),     # every monc drop, and a drift over 5 %
}
MONC_LEVEL = md.LEVEL       # the default, level 1 since 2026-12-15 (the owner: one default for every technique)
_theil_sen = md.theil_sen


def local_deviation(v, e, half=WITNESS_NEIGHBOURS):
    """``lss_core.monitordoubt.local_deviation`` over the whole scan (one segment)."""
    return md.local_deviation(v, e, half)


def _edge_segments(e_kev, edge_kev):
    """(the witness's drift segments, the edge region) of one scan: 0 below the edge + ``DRIFT_EDGE_EV[0]`` eV, 1
    above it + ``DRIFT_EDGE_EV[1]``, -1 between (judged by the step only); (None, None) when the edge is not
    known."""
    if edge_kev is None:
        return None, None
    fe = 1000.0 * (np.asarray(e_kev, float) - float(edge_kev))
    seg = np.where(fe < DRIFT_EDGE_EV[0], 0, np.where(fe > DRIFT_EDGE_EV[1], 1, -1))
    return seg, seg < 0


def witness_drift(e_kev, witness, edge_kev):
    """ln ``witness`` less a Theil-Sen line through every point on its side of the edge: below the edge +
    ``DRIFT_EDGE_EV[0]`` eV, or above it + ``DRIFT_EDGE_EV[1]`` (``monitordoubt.segment_drift``). A stretch where the
    monitor and the detector part (a monitor that falls for a scan's last 28 points while the sample's flux does not,
    s33) stands off that line, where a line through neighbours follows it. nan in the edge region, on a side with
    fewer than ``DRIFT_MIN_POINTS`` usable points, where the witness is not positive, and everywhere when
    ``edge_kev`` is None."""
    seg, _ = _edge_segments(e_kev, edge_kev)
    if seg is None:
        return np.full(len(np.asarray(e_kev)), np.nan)
    return md.segment_drift(e_kev, witness, seg, DRIFT_MIN_POINTS)


class MonitorDoubt(md.Doubt):
    """One scan's ``monitordoubt.Doubt``, its axis the beam energy (keV, ``energy_kev``), with each judged point's
    row as COLUMNS (nan where the fit gave no number) and absorber factor, so that ``ExafsResult.recut`` can leave
    out more or fewer of them without reading the scan again (the owner's bar). Built as before #601:
    ``MonitorDoubt(energy_kev, d_monc, step, drift, sigma, ...)``."""

    def __init__(self, energy_kev, d_monc=None, step=None, drift=None, sigma=float('nan'), witness=None, rows=None,
                 absorber=None, **kw):
        super().__init__(energy_kev, d_monc, step, drift, sigma, witness=witness, rows=rows, absorber=absorber, **kw)

    @property
    def energy_kev(self):
        return self.x


def monitor_doubt(e_kev, rate, witness, edge_kev=None, monp_rate=None, ratio=None, empty=None, settings=None):
    """``MonitorDoubt`` of one scan (no rows): ``rate`` the monitor's counts per second, ``witness`` the elastic's
    counts normalised as the line's (over the monitor), each per point in the scan's order; ``edge_kev`` the edge
    (None: no drift test); ``monp_rate``, ``ratio``: Monp's counts per second and Monc/Monp (#601; None: no Monc/Monp
    tests); ``empty``: points whose detector recorded nothing."""
    seg, real = _edge_segments(e_kev, edge_kev)
    d = md.judge(e_kev, rate, monp_rate, witness, ratio=ratio, wsegment=seg, real=real, empty=empty,
                 settings=settings)
    return MonitorDoubt(d.x, d.d_monc, d.step, d.drift, d.sigma, witness=d.witness, d_ratio=d.d_ratio,
                        ratio_sigma=d.ratio_sigma, d_ratio_drift=d.d_ratio_drift, d_beam=d.d_beam, empty=d.empty,
                        real=d.real, segment=d.segment)


_judge_scan = monitor_doubt      # exafs() and fitted() take a ``monitor_doubt`` argument, which hides the name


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


def _empty(spectrum, witness, rate):
    """The detector recorded nothing at this point while the beam was on (#601's ``empty``): its spectrum holds no
    count, or the elastic's window (where the spectrum holds it) none, and its monitor counted at least
    ``MIN_MONITOR_CPS`` per second. A point with the beam off and no count (an aborted scan's last, kept with
    ``min_monitor_cps=0``) stays 0 with one count's error, as before (#531)."""
    return bool(rate >= MIN_MONITOR_CPS) and (witness == 0 or not np.any(np.asarray(spectrum, float)[:, 1]))


def _rate(m, par):
    """The monitor's counts per second of the block's real time; nan where the real time is not known."""
    try:
        t = float(par['Time'][1])
    except (KeyError, IndexError, TypeError, ValueError):
        return float('nan')
    return m / t if t > 0 else float('nan')


def _monp(exp, scan, n):
    """(Monp's counts per second, Monc/Monp) of the scan's points from its SPEC columns (#601: "monc/monp should
    always be used too"; the MCA blocks hold Monc only), or (None, None) where the scan has no Monp column or its
    columns do not hold one row per spectrum (``n``)."""
    cols = exp.scans[scan].columns
    mp, mc = cols.get('Monp'), cols.get('Monc')
    if mp is None or mc is None or len(mp) != n:
        return None, None
    mp = np.asarray(mp, float)
    t = cols.get('Seconds')
    t = np.asarray(t, float) if t is not None and len(t) == n else np.ones(n)
    with np.errstate(divide='ignore', invalid='ignore'):
        rate = np.where(t > 0, mp / t, np.nan)
        ratio = np.where(mp > 0, np.asarray(mc, float) / mp, np.nan)
    return rate, ratio


def _doubt_note(scan, why, monitor, level, drift_cut, sigma, settings=None, kept=0):
    """The note of one scan's points left out where its monitor and its detector disagreed, by reason
    (``monitordoubt.note``, the elastic the witness)."""
    return md.note('scan %d' % scan, why, monitor, level, drift_cut, sigma, settings, kept, witness='the elastic',
                   drift_where=' on its side of the edge')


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


def _pre_keywords(pre, absfac, monitor_gain, per_photon, divide_by, calibrated_foils):
    """#933: (absfac, monitor_gain, per_photon, divide_by, calibrated_foils) as ``exafs`` and ``fitted`` read them:
    as given with no ``pre``, so that a call reads as it always did; with ``pre`` (lss_core.prereduce.PreReduction,
    the keywords then at their defaults: ValueError otherwise), its own, as the Experiment layout passed them."""
    from . import prereduce
    obj = prereduce.of(pre, absfac=absfac, monitor_gain=monitor_gain, per_photon=per_photon, divide_by=divide_by,
                       calibrated_foils=calibrated_foils)
    if pre is None:
        return absfac, monitor_gain, per_photon, divide_by, calibrated_foils, obj
    return obj.frame_absfac, obj.monitor_gain, obj.per_photon, obj.divide_by, obj.calibrated_foils, obj


def _absorber(exp, scan, energy_kev, mode, calibrated_foils, absfac):
    p = exp.scans[scan].parameters
    n = p.get('Absorber')
    if absfac is not None:
        return fluo.absorber_factor(absfac, n)
    if not n:
        return 1.0
    if mode == 'scan':
        return fluo.absorber_factor(exp.absorber_model(scan, calibrated_foils), n)
    model, why = absmod.model_for(energy_kev, n, None, calibrated_foils)     # #934: the one lookup, at the point's energy
    if model is None:
        raise ValueError('scan %d has absorber %s in, and its factor at %.3f keV is not known (%s): give absfac='
                         % (scan, n, energy_kev, why))
    return fluo.absorber_factor(model, n)


def exafs(exp, scans, window, channels=None, monitor='Monc', monitor_gain=True, absorbers='point',
          calibrated_foils=True, absfac=None, errors=None, min_monitor_cps=MIN_MONITOR_CPS,
          witness_sigma=None, monc_level=None, drift_cut=None, monitor_doubt=None, divide_by=None,
          per_photon=False, pre=None):
    """The EXAFS curve of the energy scans ``scans`` of ``exp`` (an ``Experiment``): see the module
    docstring. ``window``: the line's (lo, hi) in keV; ``absorbers``: 'point' or 'scan'; ``absfac``: a fixed
    factor per unit (or ``absorbers.Foils``) for every point instead; ``errors``: as ``fluorescence`` (the
    monitor's term from the budget model, or Poisson in 'legacy'); ``min_monitor_cps``: points whose monitor
    counted below this rate are left out (``MIN_MONITOR_CPS``, the owner's 2000 counts/s; 0 keeps them);
    ``monc_level``: which points where the monitor and the detector disagree are left out (``MONC_LEVELS``: 0
    none, 1 steps, 2 and drifts, the default, 3 strict; None: the settings' level); ``drift_cut``: the drift test's
    cut instead of the level's (ln units, 0.10 for 10 %); ``witness_sigma``: the step test's cut (None: the
    settings', ``WITNESS_SIGMA``, 4 sigma; 0 turns it off); ``monitor_doubt``: the tests used and their thresholds
    (a ``monitordoubt.Settings`` or the preference's dict; None: the defaults). Where the scan's SPEC columns
    hold Monp, Monc/Monp is judged too (#601, ``lss_core.monitordoubt``), and the energies where the beam changed
    in several scans are flagged in all of them (glitches). The result's ``recut`` cuts again at another level or
    drift cut. ``divide_by`` (#921, lss_core.divisor; None: ``monitor`` as given): what each point's line is divided
    by, I0: Monc, Monp (the scan's own column, one spectrum to a point), the spectrum's real time, or nothing (the
    owner: monitor normalisation has no EXAFS exception). The beam checks (a monitor at 0, below
    ``min_monitor_cps``) and the monitor rule's witness still read the file's monitor. ``per_photon`` (#921): Monc
    per incident photon at each point's own energy (lss_core.flux.photon_factor, the gain included), so that mu is
    counts per photon across the edge, where Monc's photons per count change with the energy. ``pre`` (#933,
    lss_core.prereduce): the whole normalisation in one object, in place of ``absfac``, ``monitor_gain``,
    ``per_photon``, ``divide_by`` and ``calibrated_foils``."""
    if absorbers not in ('point', 'scan'):
        raise ValueError("absorbers: 'point' or 'scan'")
    absfac, monitor_gain, per_photon, divide_by, calibrated_foils, obj = _pre_keywords(
        pre, absfac, monitor_gain, per_photon, divide_by, calibrated_foils)
    if not obj.slow_points_out:                     # #936: the option off keeps the points of a slow Monc
        min_monitor_cps = 0
    s_ = settings = md.as_settings(monitor_doubt)
    monc_level = s_.level if monc_level is None else monc_level
    if monc_level not in MONC_LEVELS:
        raise ValueError('monc_level: one of %s' % sorted(MONC_LEVELS))
    from .experiment import monitor_factor
    from . import divisor
    model = divisor.error_model(as_model(errors), divide_by)
    dv = divisor.check(divide_by) if divide_by is not None else None
    notes = []
    no_monitor, mismatch, slow = {}, {}, {}
    cand = []           # (scan, row, absorber factor, energy keV, monitor rate, witness, point, empty): per scan below
    every = exp.spectra(scans, channels)
    count = {}
    for scan, *_ in every:
        count[scan] = count.get(scan, 0) + 1
    for scan, num, data, par in every:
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
        tc = fluo.real_live(par)
        a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
        g = 1.0
        if monitor_gain and monitor == 'Monc':
            g, known = monitor_factor(exp.scans[scan].parameters, True, False, None)
            if not known:
                g = 1.0
                note = 'scan %d: Monc gain unknown, no gain factor' % scan
                if note not in notes:
                    notes.append(note)
        i0_witness = m / g                          # the monitor on the reference gain's scale (the rule's witness)
        photon = per_photon and monitor == 'Monc' and (dv is None or dv == 'Monc')
        if photon:
            g = _photon_g(exp, scan, e_kev, notes, _rate(m, par) if obj.photons_dark else None)   # #921, #936
        i0 = m / g
        dm, gi = m, g                               # #938: the divisor and the gain it was divided by
        if dv is not None and dv != 'Monc':         # #921: I0 is what every experiment divides by
            if dv == 'Monp':
                col = exp.scans[scan].columns.get('Monp')
                if col is None or len(col) != count[scan]:
                    raise ValueError('scan %d: its spectra cannot be divided by Monp: the MCA files record only Monc, '
                                     'and the scan has %s Monp readings for %d spectra'
                                     % (scan, 'no' if col is None else len(col), count[scan]))
                dm = float(col[int(num) - 1])
                gp, known = divisor.gain(exp.scans[scan].parameters, 'Monp', monitor_gain)
                i0, gi = dm / gp, gp
            else:
                dm = float(par['Time'][1]) if dv == 'time' else 1.0
                i0, gi = dm, 1.0
        ifl = n_counts * tc * a
        mu = ifl / i0
        if model.budget:
            u = float(model.monitor.relative(dm))
        else:
            u = 1.0 / np.sqrt(dm)
        # the counting error from the counts themselves (at least one), not as mu x a relative error, which
        # is 0 at a point with no counts (review of #363); the monitor's term as before
        err = np.sqrt((max(n_counts, 1.0) if obj.empty_window_one_count else n_counts) * (tc * a) ** 2
                      + (ifl * u) ** 2) / i0        # #936: one count's error at least, the option (on by default)
        w, r = _witness(s, e_kev, tc, a, i0_witness), _rate(m, par)     # the rule's witness: over the monitor
        cand.append((scan, [e_kev * 1000.0, i0, ifl, mu, err], a, e_kev, r, w, int(num) - 1, _empty(s, w, r),
                     prereduce.Factors.of(scan, int(num) - 1, dm, gi, exp.scans[scan].parameters.get('Absorber'), a,
                                          tc, photons=photon)))
    by = {}
    for c in cand:
        by.setdefault(c[0], []).append(c)
    doubt = {}
    for scan, cc in by.items():                     # #531, #601: each scan's monitor against Monp and its detector
        rate, ratio = _monp(exp, scan, count[scan])
        k = [c[6] for c in cc]
        d = _judge_scan([c[3] for c in cc], [c[4] for c in cc], [c[5] for c in cc], _scan_edge(exp, scan),
                          None if rate is None else rate[k], None if ratio is None else ratio[k],
                          [c[7] for c in cc], s_)
        d.rows = np.array([c[1] for c in cc], float).reshape(-1, 5)
        d.absorber = np.array([c[2] for c in cc], float)
        d.factors = [c[8] for c in cc]              # #938: each point's factors, which ``recut`` keeps with its row
        doubt[scan] = d
    glitches = md.mark_glitches(doubt, GLITCH_TOL_KEV, s_) if len(doubt) > 1 else []
    for scan, k in sorted(mismatch.items()):
        notes.append('scan %d: %d point%s whose elements have different energy calibrations, summed on the first '
                     "one's axis" % (scan, k, '' if k == 1 else 's'))
    for scan, k in sorted(no_monitor.items()):
        notes.append('scan %d: %d point%s with no %s left out' % (scan, k, '' if k == 1 else 's', monitor))
    for scan, k in sorted(slow.items()):
        notes.append(_slow_note(scan, k, monitor, min_monitor_cps))
    words, short = i0_words(monitor, monitor_gain, per_photon, divide_by, obj.photons_dark)
    command = ('EXAFS, scans=[%s], window=[%g:%g] keV, absorbers=%s, channels=%s%s'
               % (', '.join(str(n) for n in sorted(scans)), window[0], window[1],
                  'fixed' if absfac is not None else absorbers, 'all' if not channels else list(channels),
                  ', I0=%s' % short if short else ''))
    return ExafsResult(np.zeros((0, 5)), [], np.zeros(0), tuple(window), command, [], doubt=doubt,
                       level=monc_level, notes_base=notes, monitor=monitor, settings=settings,
                       glitches=glitches, i0=words, provenance=_provenance(obj, 'Experiment.exafs', monitor, dv)
                       ).recut(monc_level, drift_cut, witness_sigma)


def _provenance(pre, reduction, monitor, divide_by):
    """The Provenance ``exafs`` and ``fitted`` start from (#938): the settings, what each point is divided by (the
    monitor given, Monp, the spectrum's real time or nothing); ``recut`` adds the rows of the points it keeps."""
    from . import prereduce
    d = 'Monc' if divide_by is None else divide_by
    return prereduce.Provenance(pre, 'vortex', (), reduction,
                                str(monitor) if d == 'Monc' else prereduce.divided_by(pre, 'vortex'))


# _MORE_L3 (imported above): lanthanide L3 edges with their La1 (keV; X-ray data booklet, tables 1-1 and 1-2), the
# EXAFS view's own. edge_table puts them over fitcore's line table (xrf_lines.TABLE), which holds these families too
# since #548 with xraylib's values (the same edges within 0.1 eV, La1 within 0.3 eV). They live in fitcore.target since
# #738's Target (A2), which gives the same edges to every fit path
EDGE_TOLERANCE_KEV = 0.06


def edge_table():
    """{family: (its K or L3 edge, its main line Ka1 or La1), keV}: the families of fitcore's line table
    (``xrf_lines.TABLE``) and the lanthanides of ``_MORE_L3`` (``fitcore.target.edge_table``)."""
    from .fitcore import target
    return target.edge_table()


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


def _divisor(exp, scan, k, data, par, monitor, g, divide_by, monitor_gain):
    """#921: (divisor, its gain) of a point, whose I0, what its line is divided by, is the one over the other: the
    file's monitor and its gain ``g``, else Monp from the scan's own column (point ``k``) and its gain, the spectrum's
    real time, or 1 for nothing (lss_core.divisor), with a gain of 1. Apart since #938, for the point's provenance."""
    from . import divisor
    d = divisor.check(divide_by)
    if d == 'Monc':
        return float(data[monitor]), g
    if d == 'Monp':
        col = exp.scans[scan].columns.get('Monp')
        if col is None or not 0 <= int(k) < len(col):
            raise ValueError('scan %d: its spectra cannot be divided by Monp: the MCA files record only Monc, and the '
                             'scan has no Monp reading for point %d' % (scan, int(k)))
        return float(col[int(k)]), divisor.gain(exp.scans[scan].parameters, 'Monp', monitor_gain)[0]
    return (float(par['Time'][1]) if d == 'time' else 1.0), 1.0


def _photon_g(exp, scan, e_kev, notes, rate_hz=None):
    """#921: Monc counts per incident photon at energy ``e_kev`` (lss_core.flux.photon_factor, the scan's Monc gain
    included); 1, said once in ``notes``, where the gain or the energy is unknown or outside the table. ``rate_hz``
    (#936): the point's Monc counts per second of real time, whose dark rate is then subtracted, as Fluorescence and
    the cuts do (``PreReduction.photons_dark``, on by default); None: not subtracted (before #936)."""
    from .flux import photon_factor
    if rate_hz is not None and not np.isfinite(rate_hz):     # the real time not known: no dark rate to subtract
        rate_hz = None
    f, _ = photon_factor(exp.scans[scan].parameters.get('MoncGain'), e_kev, rate_hz)
    if f is None:
        note = 'scan %d: per incident photon unknown (Monc gain or energy), Monc counts kept' % scan
        if note not in notes:
            notes.append(note)
        return 1.0
    return float(f)


def fitted(exp, scans, window, line_kev=None, background='quadratic', options=None, channels=None,
           monitor='Monc', monitor_gain=True, absorbers='point', calibrated_foils=True, absfac=None, errors=None,
           min_monitor_cps=MIN_MONITOR_CPS, witness_sigma=None, monc_level=None, drift_cut=None, monitor_doubt=None,
           divide_by=None, per_photon=False, pre=None, **fit):
    """The EXAFS curve of ``scans`` with each point's line fitted (the window's Fit lines) instead of summed over
    ``window`` (keV): see the module docstring. Each scan is fitted as one series. ``line_kev``: the line's energy
    (names the line, which turns on Fit lines' check of the sum's line and its fallback, #407; None: the range
    only, as the window does unless its Fit options name a centre); ``background``: Fit lines' background;
    ``options``: a whole ``peaks.FitOptions`` instead (its ``x_range`` is set to ``window`` when None); ``fit``:
    ``FluorescenceResult.fit_lines``' keywords, over the window's defaults (Poisson, the width auto, 0.12 keV
    noise not set, Si escapes stripped, the beam energy the scan's first #Energy, #459). The other arguments as
    ``exafs``, ``min_monitor_cps``, ``monc_level``, ``drift_cut``, ``witness_sigma`` and ``monitor_doubt`` too: points whose monitor
    counted below it are left out before the fit; points whose monitor and detector disagreed (the elastic their
    witness) are fitted with the rest (their spectra are sound: only the monitor they are divided by is off) and
    left out after, so that ``recut`` can cut again without fitting again. Returns an ``ExafsResult`` whose IF is
    the fitted area on ``exafs``' scale, whose mu_err is the fit's error, and whose ``fits`` holds each scan's Fit
    lines result; points the fit gave no number are left out, and the notes say so, with each scan's fallback
    (#407) and the points left out."""
    import dataclasses
    from .fitcore import peaks
    from .experiment import monitor_factor
    from . import divisor
    absfac, monitor_gain, per_photon, divide_by, calibrated_foils, obj = _pre_keywords(
        pre, absfac, monitor_gain, per_photon, divide_by, calibrated_foils)
    if not obj.slow_points_out:                     # #936
        min_monitor_cps = 0
    if absorbers not in ('point', 'scan'):
        raise ValueError("absorbers: 'point' or 'scan'")
    s_ = settings = md.as_settings(monitor_doubt)
    monc_level = s_.level if monc_level is None else monc_level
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
        # #936: the inner reduction keeps every point (this one leaves out its own slow points, below, paired with
        # these spectra by place) and is not per photon (applied below at each point's energy)
        inner = dataclasses.replace(obj, by='Monc' if obj.by == 'photons' else obj.by, slow_points_out=False)
        flu = exp.fluorescence([scan], window=window, monitor=monitor, errors=errors, channels=channels,
                               pre=inner)                                                 # #921, #933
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
        judged = list(keep)                         # #531, #601: each judged point's monitor against its detector
        ens, rts, wit, emp = [], [], [], []
        for k in judged:
            _, _, data, par = pts[k]
            e_kev, m = float(par['Energy']), float(data[monitor])
            s = fluo.normalise_spectrum(data['Vortex'], par, None, par['Calib'])
            a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
            ens.append(e_kev)
            rts.append(_rate(m, par))
            wit.append(_witness(s, e_kev, fluo.real_live(par), a, m / g))
            emp.append(_empty(s, wit[-1], rts[-1]))
        mp_rate, mp_ratio = _monp(exp, scan, len(pts))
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
        empty = [k for k in keep if _empty_in_box(spectra[k], window)]
        if empty:                       # no count in the window: the window sum's 0 and one count's error, not fitted
            keep = [k for k in keep if k not in empty]
            notes.append('scan %d: point%s %s held no count in the window (an aborted point?); %s 0 with one count\'s '
                         'error, as the window sum, and the scan fitted without %s'
                         % (scan, '' if len(empty) == 1 else 's', ', '.join(str(pts[k][1]) for k in empty),
                            'it is' if len(empty) == 1 else 'they are', 'it' if len(empty) == 1 else 'them'))
            select(keep)
        both = flu.fit_lines(o, **kw) if keep else None
        fits[scan] = both
        if both is not None and both.get('fallback'):
            notes.append('scan %d: fallback: %s' % (scan, both['fallback']))
        fitted_rows = dict(zip(keep, flu.rows)) if both is not None else {}
        nan = 0
        rows, factors, made = [], [], []
        for k in judged:                # every judged point's row; nan where the fit gave none (left out)
            _, num, data, par = pts[k]
            e_kev = float(par['Energy'])
            a = _absorber(exp, scan, e_kev, absorbers, calibrated_foils, absfac)
            dm, gi = _divisor(exp, scan, k, data, par, monitor, g, divide_by, monitor_gain)    # #921
            i0 = dm / gi
            ph = 1.0                    # #921: per photon, the line's area x f(E) / g at this point's energy
            photon = per_photon and monitor == 'Monc' and divisor.check(divide_by) == 'Monc'
            if photon:
                f = _photon_g(exp, scan, e_kev, notes, _rate(float(data[monitor]), par) if obj.photons_dark else None)
                ph, i0, gi = f / g, float(data[monitor]) / f, f
            made.append(prereduce.Factors.of(scan, int(num) - 1, dm, gi, p.get('Absorber'), a, fluo.real_live(par),
                                             photons=photon))      # #938: each point's factors, as applied
            if k in fitted_rows:
                area, err = float(fitted_rows[k][3]), float(fitted_rows[k][4])
                if not np.isfinite(area):
                    nan += 1
                mu, mu_err = area * a / a_flu * ph, err * a / a_flu * ph
            elif k in empty:            # no count in the window: 0, the error one count's (``exafs``' rule)
                tc = fluo.real_live(par)
                mu, mu_err = 0.0, tc * a / i0
            else:
                mu = mu_err = float('nan')
            rows.append([e_kev * 1000.0, i0, mu * i0, mu, mu_err])
            factors.append(a)
        d = _judge_scan(ens, rts, wit, _scan_edge(exp, scan), None if mp_rate is None else mp_rate[judged],
                          None if mp_ratio is None else mp_ratio[judged], emp, s_)
        d.rows = np.array(rows, float).reshape(-1, 5)
        d.absorber = np.array(factors, float)
        d.factors = made
        doubt[scan] = d
        if nan:
            notes.append('scan %d: %d point%s the fit gave no number left out' % (scan, nan, '' if nan == 1 else 's'))
    words, short = i0_words(monitor, monitor_gain, per_photon, divide_by, obj.photons_dark)
    command = ('EXAFS Fit lines, scans=[%s], window=[%g:%g] keV, line=%s, background=%s, absorbers=%s, channels=%s%s'
               % (', '.join(str(n) for n in sorted(scans)), window[0], window[1],
                  'the range only' if not o.centres else '%g keV' % o.centres[0], o.background,
                  'fixed' if absfac is not None else absorbers, 'all' if not channels else list(channels),
                  ', I0=%s' % short if short else ''))
    glitches = md.mark_glitches(doubt, GLITCH_TOL_KEV, s_) if len(doubt) > 1 else []
    return ExafsResult(np.zeros((0, 5)), [], np.zeros(0), window, command, [], fits=fits, doubt=doubt,
                       level=monc_level, notes_base=notes, monitor=monitor, settings=settings, glitches=glitches,
                       i0=words, provenance=_provenance(obj, 'Experiment.exafs, fitted', monitor, divide_by)
                       ).recut(monc_level, drift_cut, witness_sigma)
