"""EXAFS in fluorescence (fitbench phase 5, task 3): an energy scan across the target's K edge, one MCA spectrum
per point, every method's line photons per point normalised the same way, and judged by the edge step and χ(k).

    python tests/tools/xrf_exafs.py --out OUT [--methods window,p1p3,...] [--replicates 20] [--jobs J]
        [--conditions cu_300,zn_3000] [--chunk 2]

Run from the repository root, in the environment of the methods asked for (``xrf_shootout``'s; Sherpa in its own).
Every engine runs through ``xrf_tune.run_method`` with the ids the grid already uses: this tool changes the spectra,
never the fit. The synthetic bench only: there are no real scans across an edge.

**The truth is plainly synthetic.** Nothing below is a measured absorption spectrum.

- The scan: 80 incident energies E across the target's K edge E0 (``xrf_tables.json``: Cu 8.9789 keV, Zn
  9.6586 keV), from 150 eV below to 600 eV above: 15 points every 10 eV from E0 - 150 to E0 - 10 eV, 5 points at
  E0 - 5, E0, E0 + 5, + 10 and + 20 eV, and 60 points evenly spaced in k from E0 + 30 eV (k = 2.81 /Å) to E0 + 600
  eV (k = 12.55 /Å), as EXAFS scans are taken (``scan_offsets``).
- k = √(2m(E − E0))/ħ, that is k = √((E − E0) / 3.80998 eV Å²) (``K2E``, ħ²/2m of the electron).
- μ(E) = pre(E) + J (1 + s d) a(d) + J χ(k) [d > 0], with d = E − E0 in eV and the parameters of ``TRUTH``:
  - the pre-edge line pre(E) = 0: the target's K fluorescence below its edge is 0, so N(E) has a pre-edge level
    of 0 and only the arctangent's tail below the edge (1.6 % of the step at −10 eV, 0.1 % at −150 eV);
  - the edge step J = 1 with the arctangent a(d) = ½ + atan(2d/Γ)/π, Γ = 1 eV (its full width), and a post-edge
    slope s = −0.1 /keV;
  - χ(k) = Σ A_j exp(−2σ_j² k²) sin(2kR_j)/k, two shells: A = 0.5 and 0.25 /Å, R = 2.55 and 3.61 Å, σ² = 0.0085
    and 0.012 Å² (Cu metal's first two distances, no phase shifts, no amplitude function: k²χ has an RMS of
    1.08 /Å² over k 3-10).
- The line's photons reaching the detector at each point: N(E) = N0 μ(E)/μ_above, with μ_above = pre(E0) + J the
  smooth μ just above the edge. The family's lines keep the relative intensities tabulated for the scan's highest beam energy (Cu at 9.5
  keV, Zn at 10 keV) at every point, so the line's shape does not change across the scan; only its photons do.
- The excitation scatter moves with E: each point's spectrum is ``mca_more.spectrum`` at that point's beam energy
  (elastic at E, Compton below it, Biggs' water profiles), with readout A's measured detector and scatter
  (``xrf_shootout.MEASURED_DET`` and ``MEASURED_BEAM``: 91.2°, Compton/Rayleigh 2.0, O 1s wing 0.84), 1e4 elastic
  photons per point and 1 count per channel. Under the Cu Kα box that is about 750 counts at the scan's start and
  120 at its end (the Compton tail moves away), against 0.87 N0 of the line above the edge.
- Targets Cu K and Zn K at N0 = 300, 1000 and 3000: six conditions (``conditions``).

**What every method is told** (``ExafsCond.xcond``, a ``PointCond``: an ``xrf_shootout.XCond`` whose line and
elements are those of the scan's top beam, where the truth's line ratios are taken): the target, its photons above
the edge, the detector, and the beam energy.

- **The engines that read only the line** (the reader's fits, XeRay, the Bayes fit; also the template fit and Sherpa
  when they run) get one condition for the scan, with the beam at the scan's top, and fit the scan as one series of
  80 spectra: the line's centre and width from the scan's sum, as for any series. The line and its width do not
  change with the beam, so the beam they are told is not used.
- **The engines whose model holds the excitation scatter at the beam energy** (PyMca, PyXRF and Larch, plain and
  tuned: ``PER_POINT``) fit **each point alone, on this bench only**, each with its own condition: that point's
  beam energy, its Compton energy and its fit range (to the beam + 0.6 keV). One condition cannot hold 80 beam
  energies, so their series step (PyXRF's and Larch's shape from the sum) is not taken here. ``exafs_scores.csv``
  says which (``per_point`` 1 or 0).
- The calibration (below) is on the scan's one condition for every engine.
- ``xrf_tune``'s narrow ranges (PyMca's and PyXRF's ``range=narrow``, Larch's ``scatter=narrow``) take the family's
  lines at the beam energy from the tables, which have none below 9.0 keV (Cu) and 9.8 keV (Zn): those variants
  give no number at the points below that.

**The template fit and Sherpa's measured blank are not run here.** They need a no-line blank for each point (the
scatter at that point's beam energy), and ``xrf_template_source`` makes blanks only for the shootout's own designs:
a condition that is not one of them has no template (``template_reason``). The ids ``template:...`` and
``sherpa:...`` with ``bkg=template`` or ``stat=wstat`` are written to ``exafs_scores.csv`` with status
"not run here" and no numbers. Each scan is still fitted inside ``xrf_template_source.replicate(rep)``, so a
per-point blank, once ``xrf_template_source`` can make one, needs no change here but dropping the refusal.

**The calibration** (scorer's side): every method is calibrated on its clean twin, as in the shootout (the target
alone, 1e5 photons, no scatter, noise-free; ``calibrate``); estimate / k is then in photons of the family.

- The engines that read only the line get one k, from the twin of the scan's one condition
  (``xrf_shootout.calibrate``). A constant k leaves χ(k) unchanged.
- The ``PER_POINT`` engines (PyMca, PyXRF, Larch) get k(E), a function of the beam energy: their model holds the
  excitation scatter and the line's cross-section at the point's beam, and their scale can move with it, so one
  k would turn that drift into a false step and a false χ. k(E) is measured on the twin told each point's own
  beam energy (80 twin fits per target and method, each fitted alone as the scan's points are; cached per
  worker, ``_k_at``). A point whose twin gives no number (the narrow ranges below the tables' first beam) takes k
  interpolated linearly in E from the points that gave one. Each point's estimate is divided by its own k(E), so
  a scale that moves with the beam distorts neither the step nor χ. Measured on cu_3000 (2026-11-30): the twin's
  k(E) moves by 0.1 % across the scan for PyMca and PyXRF and by 17 % for Larch. An earlier k(E), from 9 beams
  interpolated in E, left Larch's k up to about 1.6 % off between the beams; at every point's own beam that is
  gone, but it was not what spoils Larch's χ: on cu_3000 without the excitation scatter (elastic and Compton 0),
  Larch's noise-free χ RMS is 0.92 with the 9 beams and 0.86 with every point (k²χ's own RMS 1.08), its
  estimates still 0.98 to 1.07 of k(E) x the truth from point to point; its noise-free step +2.6 % and +3.9 %.
  PyMca's and PyXRF's χ RMS moved by under 0.003 either way. What k(E) cannot undo: with the scatter, Larch's
  estimates on the scan (noise-free) scatter from −0.3 to 1.05 of k(E) x the truth from point to point above
  the edge, where the Compton peak (0.15 keV below the beam at 91°) crosses Cu Kβ; that is Larch's fit with the
  scatter, not a scale (without the scatter its noise-free step is within 5 %: tests/test_xrf_exafs.py), so
  Larch's EXAFS scores here are poor (its noise-free step about −83 %), and say so.
- ``exafs_scores.csv``'s ``k_cal`` is k at the scan's top beam and ``k_spread`` the largest k(E) of the points
  over the smallest (1 for one k).

**The normalisation** (``normalise``), the same for the truth and for every method's estimates, from the points
that gave a number:

- the pre-edge line, fitted over d = −150 to −30 eV, and the post-edge line over d = +150 to +600 eV. Where a
  method gives fewer than 3 numbers in the pre-edge range (the narrow ranges, which give none below the tables'
  first beam), the pre-edge level is taken as 0, as the truth's is, so that χ can still be made; but such a
  scan's step would then be the post-edge line alone against a truth fitted on both sides, so its step is not
  scored (``pre_edge``: 'fitted', or 'zero, no numbers below the edge: the step is not scored'; where the scans
  differ, in how many it was taken as 0, the step from the others);
- the edge step: the post-edge line minus the pre-edge line at E0;
- χ(E) = (y − b(E)) / step for d >= 30 eV, where b is a smooth background: a cubic in k (Chebyshev) whose k²-weighted
  difference from the data has no Fourier content below R = 1 Å (least squares on that content: AUTOBK's idea, M.
  Newville et al., Phys. Rev. B 47, 14126, 1993). The post-edge line alone as b leaves 6-40 % of k²χ's RMS
  (measured on the noise-free truth), from χ's own wiggles in the line's fit, the arctangent's tail and the k²
  weight; this background leaves 0.5 %;
- χ(E) on k, weighted by k², over k = 3-10 /Å (the scan's own points there: 42 of them). χ is scored only where
  every normalised scan of the row has a value at the first and the last of those points (it covers all of k
  3-10): a narrow range has no numbers below 9.0 keV (Cu) or 9.8 keV (Zn), so its Zn χ starts at k 6.1, and an
  RMS over k 6.1-10 is not comparable with one over 3-10. Otherwise χ's scores are blank, and ``chi_range`` says
  why (else 'k 3-10').

**The scores** per condition x method (``exafs_scores.csv``), over ``--replicates`` scans:

- the edge step's relative bias (calibrated step / the truth's step, both through ``normalise``, minus 1), its SE,
  and its relative SD over the scans; ``step_bias_nf``: the same of the method's noise-free scan (its expected
  counts as data);
- ``chi_rms``: the mean over scans of the RMS of k²χ(k) − the truth's k²χ(k) over k 3-10, its SE, and
  ``chi_rms_nf``: the same of the noise-free scan, the floor the noise adds to;
- ``chi_bias_rms``: the RMS of the mean k²χ over scans minus the truth (the part the noise does not average away);
- ``chi_noise``: the RMS over k 3-10 of k²χ's SD over the scans;
- failed points (no number) and failed scans (too few points to normalise);
- ``not_scored``: the score columns left blank because their input is missing on this row's points (not a
  failure of the method), each with the reason: 'step_bias, step_bias_se, step_sd: ...' (every scan's pre-edge
  taken as 0) and 'chi_rms, chi_rms_se, chi_bias_rms, chi_noise: ...' (χ short of k 3-10), joined by '; '.
  fitbench.paired reads it: such a score is "not scored here", never worse for the side that lacks it;
- ``per_point``: 1 where the method fitted each point alone (the engines that read the beam, calibrated by
  k(E)), 0 where it fitted the scan as one series (one k);
- ``pre_edge``: how the pre-edge level was taken (above).

**The seed stream:** scan ``rep`` of condition ``ci`` (its place in ``conditions()``, so a slice draws what the
full run draws) is ``numpy.random.default_rng([SEED, ci, rep])``, SEED = 20261203, the 80 spectra drawn in scan
order. No other bench uses this seed.

Outputs: ``exafs_scores.csv``, ``conditions.csv``, ``log.txt``. All synthetic, so public.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')

import argparse
import math
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field, replace

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
for _p in (os.path.join(_ROOT, 'tests'), _ROOT, _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import xrf_shootout as xs        # noqa: E402
import xrf_tune                  # noqa: E402  (its run_method, and xs.run_method set to it for the calibration)
import xrf_template_source       # noqa: E402
from synthetic import mca_more as mm   # noqa: E402

SEED = 20261203
K2E = 3.80998                    # ħ²/2m of the electron, eV Å²: k (/Å) = √(ΔE (eV) / K2E)
# the truth's μ(E), in units of the edge step (module docstring): pre-edge level and slope (/keV), step J,
# post-edge slope (/keV), arctangent full width (eV), and the shells (A /Å, R Å, σ² Å²)
TRUTH = dict(pre=0.0, pre_slope=0.0, step=1.0, post_slope=-0.1, gamma_ev=1.0,
             shells=((0.5, 2.55, 0.0085), (0.25, 3.61, 0.012)))
N0S = (300, 1000, 3000)
TARGETS = (('cu', 'Cu K'), ('zn', 'Zn K'))
ELASTIC = 1e4                    # elastic photons per point
# the normalisation (module docstring): ranges in eV from E0, the background's degree, R cut (Å) and k weight
PRE_RANGE = (-150.0, -30.0)
POST_RANGE = (150.0, 600.0)
CHI_FROM = 30.0
BKG = dict(degree=3, rbkg=1.0, kweight=2)
K_SCORE = (3.0, 10.0)
# methods that need the measured blank, which has no source for an energy scan (module docstring)
NOT_RUN = ('not run here: needs a no-line blank for each point of the scan, which xrf_template_source does not make '
           'for a condition outside the shootout\'s designs')


def scan_offsets():
    """The scan's E − E0 in eV: 80 points (module docstring)."""
    pre = np.linspace(-150.0, -10.0, 15)
    edge = np.array([-5.0, 0.0, 5.0, 10.0, 20.0])
    k = np.linspace(math.sqrt(30.0 / K2E), math.sqrt(600.0 / K2E), 60)
    return np.r_[pre, edge, K2E * k ** 2]


def k_of(d_ev):
    """k (/Å) of E − E0 (eV); 0 at and below the edge."""
    return np.sqrt(np.clip(np.asarray(d_ev, float), 0.0, None) / K2E)


def chi_true(k, truth=TRUTH):
    """The truth's χ(k), Σ A exp(−2σ²k²) sin(2kR)/k (its limit 2AR at k = 0)."""
    k = np.asarray(k, float)
    out = np.zeros_like(k)
    safe = np.where(k > 0, k, 1.0)
    for a, r, s2 in truth['shells']:
        out = out + np.where(k > 0, a * np.exp(-2 * s2 * k ** 2) * np.sin(2 * k * r) / safe, 2 * a * r)
    return out


def mu_smooth(d_ev, truth=TRUTH):
    """μ0(E): the pre-edge line plus the arctangent step with its post-edge slope, without χ."""
    d = np.asarray(d_ev, float)
    pre = truth['pre'] + truth['pre_slope'] * d / 1000.0
    a = 0.5 + np.arctan(2.0 * d / truth['gamma_ev']) / math.pi
    return pre + truth['step'] * (1.0 + truth['post_slope'] * d / 1000.0) * a


def mu(d_ev, truth=TRUTH):
    """The truth's μ(E) = μ0(E) + J χ(k) above the edge."""
    d = np.asarray(d_ev, float)
    return mu_smooth(d, truth) + truth['step'] * chi_true(k_of(d), truth) * (d > 0)


def mu_above(truth=TRUTH):
    """μ just above the edge, smooth: pre(E0) + J."""
    return truth['pre'] + truth['step']


@dataclass(frozen=True)
class ExafsCond:
    """One condition: the target family, N0 photons above the edge, the scatter and the detector."""
    describe: str
    target: str = 'Cu K'
    n0: float = 1000.0
    elastic: float = ELASTIC
    beam: object = xs.MEASURED_BEAM
    detector: object = xs.MEASURED_DET
    background: float = 1.0
    truth: dict = field(default_factory=lambda: TRUTH, hash=False, compare=False)

    @property
    def edge_kev(self):
        return float(mm.TABLES['lines'][self.target]['edge'])

    @property
    def offsets(self):
        return scan_offsets()

    @property
    def energies(self):
        """The beam energy of each point, keV."""
        return self.edge_kev + self.offsets / 1000.0

    @property
    def top(self):
        return replace(self.beam, energy=float(self.energies[-1]))

    def photons(self):
        """The truth: the family's photons reaching the detector at each point, N0 μ(E)/μ_above."""
        return self.n0 * mu(self.offsets, self.truth) / mu_above(self.truth)

    def xcond_at(self, energy):
        """What a PER_POINT engine is told at a beam of ``energy`` keV, a series of one: ``xcond(point)``'s for a
        beam that need not be a point of the scan (the calibration's beams)."""
        return PointCond(self.describe, 'exafs', target=self.target, lines={self.target: float(self.n0)},
                         elastic=self.elastic, beam=replace(self.beam, energy=float(energy)), detector=self.detector,
                         background=self.background, series=1, line_beam=float(self.energies[-1]))

    def xcond(self, point=None):
        """What a method is told (module docstring): a ``PointCond`` with the beam at point ``point``'s energy, a
        series of one; ``point`` None: the one condition of the whole scan (the beam at the scan's top), for the
        engines that read only the line, and for the calibration."""
        beam = self.top if point is None else replace(self.beam, energy=float(self.energies[point]))
        return PointCond(self.describe, 'exafs', target=self.target, lines={self.target: float(self.n0)},
                         elastic=self.elastic, beam=beam, detector=self.detector, background=self.background,
                         series=len(self.offsets) if point is None else 1, line_beam=float(self.energies[-1]))


@dataclass
class PointCond(xs.XCond):
    """``xrf_shootout.XCond`` whose line is the scan's: the family's main line (where a box is placed) and the
    elements present are those of ``line_beam`` (the scan's top, where the truth's line ratios are taken), not of
    ``beam``. A plain XCond takes them from its beam energy, and ``xrf_tables.json`` has no lines for a beam below
    the family's first tabulated energy (Cu 9.0 keV, Zn 9.8 keV): the target would be missing from the
    full-spectrum models at the points near the edge. The beam energy, its Compton energy and the fit range's top
    (beam + 0.6 keV) are the point's own."""
    line_beam: float = None

    def _lb(self):
        return self.beam.energy if self.line_beam is None else self.line_beam

    def spectrum_line(self, scan):
        """The expected spectrum of this condition's lines with the line shape of ``scan`` (an ``ExafsCond``: the
        family's tabulated ratios at the scan's top beam, ``_unit_line``, whatever this condition's beam), plus its
        elastic scatter and flat background at its own beam. For the twin (no scatter) that is the line and the
        flat count: the spectrum a PER_POINT engine is calibrated on at this beam."""
        unit = _unit_line(scan)
        bg = mm.spectrum({}, self.elastic, self.beam, self.detector, self.background)
        n = float(self.lines[self.target])
        parts = dict(bg.parts)
        photons = dict(bg.photons)
        for key, v in unit.parts.items():
            parts[key] = parts.get(key, 0.0) + v * n
        for src, v in unit.photons.items():
            photons[src] = photons.get(src, 0.0) + v * n
        return xs.mca.Spectrum(bg.energy, bg.energy_true, bg.calib, parts, photons, bg.beam, bg.detector,
                               {self.target: n})

    @property
    def line(self):
        return mm.main_line(self.target, self._lb())[0]

    @property
    def elements(self):
        return [k for k in self.lines if mm.family_lines(k, self._lb())]

    def fit_range(self):
        lows = [mm.main_line(k, self._lb())[0] for k in self.elements]
        lo, hi = max(1.0, min(lows) - 1.5), self.beam.energy + 0.6
        if self.e_range:
            lo, hi = max(lo, self.e_range[0]), min(hi, self.e_range[1])
        return lo, hi


def conditions():
    """The design, in its seeds' order."""
    out = {}
    for tag, target in TARGETS:
        for n0 in N0S:
            out['%s_%d' % (tag, n0)] = ExafsCond('%s across its K edge, N0 = %d above the edge' % (target, n0),
                                                 target, float(n0))
    return out


def condition_index(name):
    return list(conditions()).index(name)


_SCATTER = {}
_LINE = {}


def _scatter(cond):
    """The expected scatter at each point's beam energy (cached per worker: about 0.5 s a point)."""
    key = (cond.target, cond.elastic, cond.beam, cond.detector, cond.background)
    if key not in _SCATTER:
        _SCATTER[key] = [mm.spectrum({}, cond.elastic, replace(cond.beam, energy=float(e)), cond.detector,
                                     cond.background) for e in cond.energies]
    return _SCATTER[key]


def _unit_line(cond):
    """One photon of the family at the scan's top beam (its tabulated line ratios), no scatter, no background."""
    key = (cond.target, cond.beam, cond.detector)
    if key not in _LINE:
        _LINE[key] = mm.spectrum({cond.target: 1.0}, 0.0, cond.top, cond.detector, 0.0)
    return _LINE[key]


def scan(cond):
    """(spectra, photons): one expected ``mca.Spectrum`` per point (the scatter at its own beam energy plus the line
    with N(E) photons), and the truth's photons."""
    n = cond.photons()
    unit = _unit_line(cond)
    out = []
    for s, ni in zip(_scatter(cond), n):
        parts = dict(s.parts)
        photons = dict(s.photons)
        for key, v in unit.parts.items():
            parts[key] = parts.get(key, 0.0) + v * ni
        for src, v in unit.photons.items():
            photons[src] = photons.get(src, 0.0) + v * ni
        out.append(xs.mca.Spectrum(s.energy, s.energy_true, s.calib, parts, photons, s.beam, s.detector,
                                   {cond.target: float(ni)}))
    return out, n


# ---- the normalisation ---------------------------------------------------------------------------------------

def _line(d, y, rng):
    sel = (d >= rng[0]) & (d <= rng[1]) & np.isfinite(y)
    if sel.sum() < 3:
        return None
    return np.polyfit(d[sel], y[sel], 1)


def _background(k, y, degree, rbkg, kweight):
    """The smooth background b(k) whose k-weighted difference from y has least Fourier content at R <= rbkg."""
    t = (k - k.min()) / (k.max() - k.min()) * 2.0 - 1.0
    B = np.polynomial.chebyshev.chebvander(t, degree)
    R = np.arange(0.0, rbkg + 1e-9, 0.05)
    dk = np.gradient(k)
    F = np.exp(2j * k[None, :] * R[:, None]) * (k ** kweight * dk)[None, :]
    M, v = F @ B, F @ y
    c = np.linalg.lstsq(np.vstack([M.real, M.imag]), np.r_[v.real, v.imag], rcond=None)[0]
    return B @ c


PRE_FITTED = 'fitted'
PRE_ZERO = 'zero, no numbers below the edge: the step is not scored'
CHI_FULL = 'k 3-10'
STEP_COLS = ('step_bias', 'step_bias_se', 'step_sd')
CHI_COLS = ('chi_rms', 'chi_rms_se', 'chi_bias_rms', 'chi_noise')


def normalise(d_ev, y):
    """The normalisation of a scan's values ``y`` (NaN where a point gave no number) at E − E0 = ``d_ev``:
    dict(ok, step, k, chi, pre_edge) with ``chi`` NaN below CHI_FROM and at failed points (module docstring).
    ``pre_edge``: PRE_FITTED, or PRE_ZERO where fewer than 3 points of the pre-edge range have a number (the
    level is then taken as 0)."""
    d = np.asarray(d_ev, float)
    y = np.asarray(y, float)
    chi = np.full(len(d), np.nan)
    pre, post = _line(d, y, PRE_RANGE), _line(d, y, POST_RANGE)
    how = PRE_FITTED
    if pre is None:
        pre, how = np.zeros(2), PRE_ZERO
    use = (d >= CHI_FROM) & np.isfinite(y)
    if post is None or use.sum() < BKG['degree'] + 4:
        return dict(ok=False, step=math.nan, k=k_of(d), chi=chi, pre_edge=how)
    step = float(np.polyval(post, 0.0) - np.polyval(pre, 0.0))
    k = k_of(d)
    if not step > 0:
        return dict(ok=False, step=step, k=k, chi=chi, pre_edge=how)
    b = _background(k[use], y[use], BKG['degree'], BKG['rbkg'], BKG['kweight'])
    chi[use] = (y[use] - b) / step
    return dict(ok=True, step=step, k=k, chi=chi, pre_edge=how)


def score_points(k):
    return (k >= K_SCORE[0]) & (k <= K_SCORE[1])


def chi_span(k, chi):
    """(lowest, highest) k of the score's points with a value; None if none."""
    sel = score_points(k) & np.isfinite(chi)
    return (float(k[sel].min()), float(k[sel].max())) if sel.any() else None


def covers(k, chi):
    """True where χ has a value at the first and the last of the score's points (all of k 3-10)."""
    pts = np.flatnonzero(score_points(k))
    return bool(len(pts)) and bool(np.isfinite(chi[pts[0]]) and np.isfinite(chi[pts[-1]]))


def chi_rms(k, chi, truth=TRUTH):
    """RMS of k²χ − the truth's k²χ over the score's points that have a value (NaN if none)."""
    sel = score_points(k) & np.isfinite(chi)
    if not sel.any():
        return math.nan
    return float(np.sqrt(np.mean(((chi[sel] - chi_true(k[sel], truth)) * k[sel] ** 2) ** 2)))


# ---- running --------------------------------------------------------------------------------------------------

def needs_blank(method):
    """True for an id that needs the measured blank (the template fit; Sherpa on the blank or with W)."""
    if ':' not in method:
        return False
    lib, o = xrf_tune.parse(method)
    return lib == 'template' or (lib == 'sherpa' and (o.get('bkg') == 'template' or o.get('stat') == 'wstat'))


# the engines whose model holds the excitation scatter at the beam energy (they read cond.beam, its Compton energy
# or cond.fit_range: xrf_shootout's pymca, pyxrf and larch and xrf_tune's tuned versions). The beam changes along the
# scan, so they fit each point alone, with that point's own condition (per_point 1). The reader's fits, XeRay, the
# Bayes fit, the template fit and Sherpa read only the line, its width and the detector: they keep the series step
# with the scan's one condition (per_point 0).
PER_POINT = ('pymca', 'pyxrf', 'larch')


def per_point(method):
    """True for an engine that is fitted point by point here (``PER_POINT``)."""
    return xrf_tune.library(method) in PER_POINT


def conds_for(cond, method):
    """[(points, condition)]: what ``method`` is run on, one call of ``run_method`` each."""
    if per_point(method):
        return [([p], cond.xcond(p)) for p in range(len(cond.offsets))]
    return [(list(range(len(cond.offsets))), cond.xcond())]


def run_scans(args):
    """Scans ``reps`` of condition ``name`` (index ``ci``); ``reps`` None: the noise-free scan (rep −1, the
    expected counts as data). Rows (name, rep, point, method, estimate, error, seconds per spectrum)."""
    xs._quiet()
    name, cond, methods, reps, ci = args
    spectra, _ = scan(cond)
    plan = {m: conds_for(cond, m) for m in methods}
    rows = []
    for rep in ([None] if reps is None else reps):
        if rep is None:
            counts, tag = [s.expected.copy() for s in spectra], -1
        else:
            rng = np.random.default_rng([SEED, ci, rep])
            counts, tag = [s.draw(rng) for s in spectra], rep
        with xrf_template_source.replicate(max(tag, 0)):
            for m in methods:
                t0 = time.time()
                r = [None] * len(spectra)
                for pts, xc in plan[m]:
                    try:
                        got = xrf_tune.run_method(m, xc, [spectra[p] for p in pts], [counts[p] for p in pts])
                    except Exception:
                        got = [None] * len(pts)
                    for p, v in zip(pts, got):
                        r[p] = v
                dt = (time.time() - t0) / len(spectra)
                for p, v in enumerate(r):
                    rows.append((name, tag, p, m, None if v is None else v[0], None if v is None else v[1], dt))
    return rows


_KCAL = {}


def _k_at(method, cond, energy):
    """k of a PER_POINT engine on the twin told a beam of ``energy`` keV (one spectrum, as each point is fitted):
    estimate / ``xrf_shootout.TWIN_PHOTONS``, NaN where it gives no number. Cached per worker: the twin depends on
    the target, the beam (its energy, angle and scatter ratios), the detector and the scan's top beam, not on N0,
    so the three N0 of a target share it."""
    key = (method, cond.target, cond.beam, cond.detector, float(cond.energies[-1]), float(energy))
    if key not in _KCAL:
        tw = cond.xcond_at(float(energy)).twin()
        s = tw.spectrum_line(cond)
        k = math.nan
        try:
            r = xrf_tune.run_method(method, tw, [s], [s.expected.copy()])
            if r and r[0] is not None and np.isfinite(r[0][0]):
                k = float(r[0][0]) / xs.TWIN_PHOTONS
        except Exception:
            pass
        _KCAL[key] = k
    return _KCAL[key]


def calibrate(name, cond, methods):
    """(name, {method: (k at the scan's top beam, seconds, k per point or None[, largest / smallest k])}). The
    engines that read only the line: one k, ``xrf_shootout.calibrate`` on the twin of the scan's one condition (k
    per point None). The ``PER_POINT`` engines: k(E) on the twin told each point's own beam (80 twin fits per
    target and method, ``_k_at``); a point whose twin gives no number takes k interpolated linearly in E from the
    points that gave one (held at the end values beyond them); NaN everywhere where none did (module
    docstring)."""
    xs._quiet()
    one = [m for m in methods if not per_point(m)]
    out = {m: tuple(v) + (None,) for m, v in (xs.calibrate(name, cond.xcond(), one)[1].items() if one else ())}
    e = cond.energies
    for m in methods:
        if not per_point(m):
            continue
        t0 = time.time()
        ks = np.array([_k_at(m, cond, x) for x in e])
        good = np.isfinite(ks) & (ks > 0)
        if good.any():
            kp = np.interp(e, e[good], ks[good])
            out[m] = (float(kp[-1]), time.time() - t0, kp, float(ks[good].max() / ks[good].min()))
        else:
            out[m] = (math.nan, time.time() - t0, np.full(len(e), np.nan))
    return name, out


def _values(rows, npts):
    """{rep: array of estimates (NaN where none)} of one condition x method."""
    by = {}
    for _, rep, p, _, est, _, _ in rows:
        a = by.setdefault(rep, np.full(npts, np.nan))
        if est is not None and np.isfinite(est):
            a[p] = est
    return by


def score(rows, ks, conds, methods, skipped=()):
    """exafs_scores rows, per condition x method."""
    by = {}
    for r in rows:
        by.setdefault((r[0], r[3]), []).append(r)
    out = []
    for name, c in conds.items():
        d = c.offsets
        truth = normalise(d, c.photons())
        k = truth['k']
        sel = score_points(k)
        tchi = chi_true(k[sel], c.truth) * k[sel] ** 2
        base = dict(condition=name, target=c.target, n0=c.n0)
        for m in skipped:
            out.append(dict(base, method=m, status=NOT_RUN, per_point=int(per_point(m))))
        for m in methods:
            rr = by.get((name, m), [])
            if not rr:
                continue
            got = ks.get(name, {}).get(m, (math.nan, 0.0))
            kk = got[0]
            kp = got[2] if len(got) > 2 and got[2] is not None else np.full(len(d), kk)
            cal = bool(np.all(np.isfinite(kp) & (kp > 0)))
            vals = _values(rr, len(d))
            if cal:                                      # each point's own k: k(E), or the one k
                vals = {r: v / kp for r, v in vals.items()}
            nf = vals.pop(-1, None)
            reps = sorted(vals)
            res = [normalise(d, vals[r]) for r in reps]
            ok = [x for x in res if x['ok']]
            zero = sum(x['pre_edge'] == PRE_ZERO for x in res)
            stepped = [x for x in ok if x['pre_edge'] == PRE_FITTED]       # a zero pre-edge's step is not scored
            full = all(covers(k, x['chi']) for x in ok)
            row = dict(base, method=m, status='ok', per_point=int(per_point(m)), scans=len(reps), points=len(d),
                       failed_points=int(sum(np.sum(~np.isfinite(vals[r])) for r in reps)),
                       failed_scans=len(res) - len(ok), step_truth=truth['step'], k_cal=kk,
                       k_spread=got[3] if len(got) > 3 else (1.0 if cal else math.nan),
                       pre_edge=(PRE_FITTED if not zero else PRE_ZERO if zero == len(res)
                                 else 'zero in %d of %d scans (no numbers below the edge; their step is not '
                                      'scored), else fitted' % (zero, len(res))),
                       sec_per_spectrum=float(np.mean([x[6] for x in rr])), chi_truth_rms=float(np.sqrt(np.mean(tchi ** 2))))
            why = []
            if ok and not stepped:
                why.append('%s: every scan\'s pre-edge taken as 0 (no numbers below the edge), so no step to '
                           'score' % ', '.join(STEP_COLS))
            if stepped and cal:
                st = np.array([x['step'] for x in stepped]) / truth['step']
                row.update(step_bias=float(st.mean() - 1))
                if len(st) > 1:
                    row.update(step_bias_se=float(st.std(ddof=1) / math.sqrt(len(st))), step_sd=float(st.std(ddof=1)))
            if nf is not None:
                n = normalise(d, nf)
                if n['ok']:
                    if cal and n['pre_edge'] == PRE_FITTED:
                        row.update(step_bias_nf=float(n['step'] / truth['step'] - 1))
                    if covers(k, n['chi']):
                        row.update(chi_rms_nf=chi_rms(k, n['chi'], c.truth))
                    if not ok:                           # no scans: the range is the noise-free scan's
                        sp = chi_span(k, n['chi'])
                        row['chi_range'] = (CHI_FULL if covers(k, n['chi']) else
                                            'k %.2f-%.2f only: not scored (needs all of k 3-10)' % sp if sp
                                            else 'no χ in k 3-10: not scored')
            if ok and not full:
                spans = [chi_span(k, x['chi']) for x in ok]
                lo = max(sp[0] for sp in spans if sp) if any(spans) else math.nan
                hi = min(sp[1] for sp in spans if sp) if any(spans) else math.nan
                row['chi_range'] = ('k %.2f-%.2f only: not scored (needs all of k 3-10)' % (lo, hi)
                                    if math.isfinite(lo) else 'no χ in k 3-10: not scored')
                why.append('%s: χ does not cover all of k 3-10 (%s)' % (', '.join(CHI_COLS),
                                                                       row['chi_range'].split(':')[0]))
            elif ok:
                row['chi_range'] = CHI_FULL
            if ok and full:
                rms = np.array([chi_rms(k, x['chi'], c.truth) for x in ok])
                rms = rms[np.isfinite(rms)]
                if len(rms):
                    row.update(chi_rms=float(rms.mean()))
                    if len(rms) > 1:
                        row.update(chi_rms_se=float(rms.std(ddof=1) / math.sqrt(len(rms))))
                C = np.array([x['chi'][sel] * k[sel] ** 2 for x in ok])
                with warnings.catch_warnings():          # a k point failed in every scan: NaN, left out
                    warnings.simplefilter('ignore', RuntimeWarning)
                    mean = np.nanmean(C, axis=0)
                    sd = np.nanstd(C, axis=0, ddof=1) if len(ok) > 1 else np.full(len(mean), np.nan)
                good = np.isfinite(mean)
                if good.any():
                    row.update(chi_bias_rms=float(np.sqrt(np.mean((mean[good] - tchi[good]) ** 2))))
                g = np.isfinite(sd)
                if g.any():
                    row.update(chi_noise=float(np.sqrt(np.mean(sd[g] ** 2))))
            row['not_scored'] = '; '.join(why)
            out.append(row)
    return out


COLUMNS = ('condition', 'target', 'n0', 'method', 'status', 'per_point', 'scans', 'points', 'failed_points', 'failed_scans',
           'step_truth', 'step_bias', 'step_bias_se', 'step_sd', 'step_bias_nf', 'chi_rms', 'chi_rms_se', 'chi_rms_nf',
           'chi_bias_rms', 'chi_noise', 'chi_truth_rms', 'k_cal', 'k_spread', 'pre_edge', 'chi_range', 'not_scored',
           'sec_per_spectrum')


def write_scores(path, rows):
    xs.write_csv(path, [{c: r.get(c, '') for c in COLUMNS} for r in rows])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--methods', default=','.join(xs.READER),
                    help="comma-separated ids of xrf_tune.run_method (default: the reader's)")
    ap.add_argument('--replicates', type=int, default=20, help='scans per condition')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2),
                    help='worker processes (1: in this process)')
    ap.add_argument('--conditions', default=None, help='comma-separated names (default: all six)')
    ap.add_argument('--chunk', type=int, default=2, help='scans per task')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    asked = a.methods.split(',')
    skipped = [m for m in asked if needs_blank(m)]
    methods, notes = xrf_tune.available([m for m in asked if not needs_blank(m)])
    conds = conditions()
    if a.conditions:
        want = a.conditions.split(',')
        bad = [w for w in want if w not in conds]
        if bad:
            raise SystemExit('unknown conditions: %s (have %s)' % (', '.join(bad), ', '.join(conds)))
        conds = {k: v for k, v in conds.items() if k in want}
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_exafs %s: %d conditions, methods %s, %d scans of %d points each, %d jobs, seed %d'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), len(conds), ','.join(methods), a.replicates, len(scan_offsets()),
           a.jobs, SEED))
    say('truth (synthetic): %r' % (TRUTH,))
    for n in notes:
        say(n)
    for m in skipped:
        say('%s %s' % (m, NOT_RUN))
    t0 = time.time()
    tasks = []
    for name, c in conds.items():
        ci = condition_index(name)
        tasks.append((name, c, methods, None, ci))
        for s in range(0, a.replicates, max(1, a.chunk)):
            tasks.append((name, c, methods, list(range(s, min(s + max(1, a.chunk), a.replicates))), ci))
    ks, rows = {}, []
    if a.jobs <= 1:
        for name, c in conds.items():
            ks[name] = calibrate(name, c, methods)[1]
        for t in tasks:
            rows += run_scans(t)
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            for name, k in ex.map(calibrate, conds.keys(), conds.values(), [methods] * len(conds)):
                ks[name] = k
            say('calibrated %d conditions in %.0f s' % (len(ks), time.time() - t0))
            futs = [ex.submit(run_scans, t) for t in tasks]
            for i, f in enumerate(as_completed(futs), 1):
                rows += f.result()
                if i % max(1, len(futs) // 10) == 0:
                    say('%d/%d tasks, %.0f s' % (i, len(futs), time.time() - t0))
    rows.sort(key=lambda r: (r[0], r[1], r[3], r[2]))
    for name in conds:
        for m in methods:
            v = ks[name][m]
            say('calibration %s %s: k = %.6g%s (%.1f s)' % (
                name, m, v[0], ' at the top beam, k(E) at each point\'s beam, largest / smallest %.3g' % v[3]
                if len(v) > 3 else '', v[1]))
    crow = []
    for n, c in conds.items():
        xc = c.xcond()
        crow.append(dict(condition=n, target=c.target, describe=c.describe, edge_kev=c.edge_kev, n0=c.n0,
                         points=len(c.offsets), beam_lo_kev=float(c.energies[0]), beam_hi_kev=float(c.energies[-1]),
                         elastic=c.elastic, background=c.background, angle=c.beam.angle,
                         compton_ratio=c.beam.compton_ratio, line_kev=xc.line, fwhm_kev=xc.fwhm, box=xc.box,
                         seed_index=condition_index(n)))
    xs.write_csv(os.path.join(a.out, 'conditions.csv'), crow)
    write_scores(os.path.join(a.out, 'exafs_scores.csv'), score(rows, ks, conds, methods, skipped))
    say('done in %.0f s' % (time.time() - t0))
    log.close()


if __name__ == '__main__':
    main()
