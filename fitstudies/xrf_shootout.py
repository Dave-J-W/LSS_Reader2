"""XRF shootout: the reader's ways of measuring a fluorescence line against
the open-source XRF packages, on synthetic MCA spectra with known truth
(2026-11-25; questions in ``docs/studies/xrf_shootout/QUESTIONS.md``).

    python -m fitstudies.xrf_shootout --out docs/studies/xrf_shootout [--design all]
        [--replicates 100] [--jobs 30] [--methods all|a,b] [--conditions a,b]

Run from the repository root, in an environment with PyMca5, scikit-beam
and xraylarch (``docs/studies/xrf_shootout/README.md`` says how it was
built). A method whose package is missing is skipped and said so.

**The contestants.** The reader's (``fitcore``):

- ``window``: Sum All over the box (``fluorescence.window_sum``);
- ``fit_data``: "Fit lines" with data weights (the default until 2026-11-24);
- ``p1``: "Fit lines" by Poisson likelihood (the default since 2026-11-24);
- ``p1p2p3``: ``p1`` with the width fixed at the detector's resolution and
  the Si escape peaks stripped (the reader's options);
- ``p1p2``, ``p1p3``: ``p1`` with one of the two options only (asked for by
  name with ``--methods``; not in ``all``).

All four work in the **box**, the main line ± 2 FWHM of the detector; the
fits are a Gaussian on a quadratic, centres and widths from the sum of the
series, each spectrum linear (``peaks.fit_series``).

The others, each configured as its own documentation and GUI suggest, with
the same knowledge the reader's options get (nominal calibration, the
detector's noise and Fano factor, the beam energy, the elements present):

- ``xeray``: XeRay (Z. Gong, Lee group, U. Chicago;
  github.com/ZhiliangGong/xeray, MATLAB), ported line for line from
  ``functions/fluoCurveFit.m`` and ``XeLineshape.m``: one Gaussian on a
  straight line over the box, **unweighted** least squares
  (``lsqnonlin``, trust-region-reflective, its bounds), area A·σ·√(2π),
  error √(Σ counts in the box). Each spectrum alone.
- ``pymca``: PyMca (V. A. Solé et al., Spectrochim. Acta B 62, 63 (2007);
  github.com/silx-kit/pymca), ``ClassMcaTheory``: the whole spectrum from
  1.5 keV below the lowest line to 0.6 keV above the beam, every line of
  every element present at PyMca's own ratios, Rayleigh and Compton
  peaks, Si escape peaks, SNIP background (width 30 channels), Gaussian
  peaks, statistical weights; zero and gain refined, noise and Fano fixed
  at the detector's. Each spectrum alone.
- ``pymca_tails``: the same with PyMca's Hypermet peaks (short tail, long
  tail and step, all refined: ``hypermetflag`` 15).
- ``pymca_snip60``, ``pymca_snip100``, ``pymca_poly``: ``pymca`` with a
  wider SNIP background (60 or 100 channels: 4 and 6 FWHM), or with no
  strip and PyMca's linear polynomial continuum (order 5) instead. The
  figures' "best PyMca" picks, per condition, whichever of the five PyMca
  settings came closest to the truth: the most generous PyMca.
- ``pyxrf``: PyXRF's engine (NSLS-II; scikit-beam's ``xrf_model``,
  github.com/scikit-beam/scikit-beam, which github.com/NSLS2/PyXRF calls):
  as PyXRF does for a map, a nonlinear fit of the summed series (strategy
  ``fit_with_tail``: Compton width, tail and angle free; SNIP background),
  then each spectrum by weighted non-negative least squares with that
  model. No errors are reported.
- ``larch``: Larch (M. Newville; github.com/xraypy/xraylarch),
  ``larch.xrf.xrf_model``: Hypermet peaks for lines and scatter (each
  scatter peak with its own width factor, tail and step), Si escape, a
  nonlinear fit of the summed series, then each spectrum by its
  ``decompose_spectrum`` (least squares on the fitted components, as its
  map tools do). No errors are reported.
- ``larch_each``: Larch's nonlinear fit of each spectrum alone, with its
  standard error.

**The truth and the calibration.** Every method counts something
different (one line, a family at its own tabulated ratios, with or without
tails), so each is calibrated once per condition on its **clean twin**:
the same element, detector and beam, no scatter, no other element, a flat
1 count per channel, 1e5 photons, noise-free. k = estimate / photons
there; a method's calibrated estimate is estimate / k, and its truth is
the family's photons. This is how intensities are calibrated in practice
(on a standard); what remains is what the scatter, the neighbours, the
counts and the calibration errors do. Uncalibrated numbers are kept as
``raw_bias``.

Outputs (all synthetic, so public): ``conditions.csv``, ``estimates.csv``
(every estimate), ``scores.csv`` (condition × method), ``series.csv``
(XFNTR curves), ``timing.csv``, ``log.txt``; with ``--robust``, also
``robust.csv`` (medians, robust pull spread and 68 % coverage per condition
× method, ``robust_score``; the series designs are not in it) and
``series_robust.csv`` (the pull SD of each XFNTR curve's strong points after
its free scale, plain and robust, per curve × method, ``series_robust``).
Every other file is the same with or without it.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker: 30
    os.environ.setdefault(_v, '1')     # workers × 32 OpenBLAS threads exhaust Windows' commit limit (measured)

import argparse
import collections
import copy
import csv
import hashlib
import json
import logging
import math
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

import numpy as np


from lss_core.fitcore import fluorescence as fluo, peaks           # noqa: E402
from synthetic import mca, mca_more as mm, xfntr            # noqa: E402

READER = ('window', 'fit_data', 'p1', 'p1p2p3')
SINGLE_OPTIONS = ('p1p2', 'p1p3')       # P1 with one option only: by name, not in 'all'
# the line fits with the check the app's fit makes since 2026-11-29 (#260): by name, not in 'all'
CREDIBLE = ('p1+credible', 'p1p2+credible', 'p1p3+credible', 'p1p2p3+credible')
# the free-width line fits as the app runs them (xrf-fitbench#31): the check and the line test, and where either
# fails, or the sum shows no line, the app's fallback (the line at the detector's width) instead of no number. By name,
# not in 'all'
FALLBACK = ('p1+fallback', 'p1p3+fallback')
OTHERS = ('xeray', 'pymca', 'pymca_tails', 'pyxrf', 'larch', 'larch_each', 'pymca_snip60', 'pymca_snip100', 'pymca_poly')
# PyMca's background settings: (strip with SNIP, SNIP width in channels, continuum). 'pymca' is SNIP 30 (2 FWHM),
# the variants a wider SNIP and no strip with PyMca's linear polynomial continuum (order 5) instead
PYMCA_BACKGROUND = {'pymca': (1, 30, 0), 'pymca_tails': (1, 30, 0), 'pymca_snip60': (1, 60, 0),
                    'pymca_snip100': (1, 100, 0), 'pymca_poly': (0, 30, 4)}
METHODS = READER + OTHERS
MONITOR = 1e7
TIME = (10.0, 10.0)
TWIN_PHOTONS = 1e5
COMMITTED_SEED = 20261125
# the conditions' draws; xrf_tune.py sets another for its tuning draw (in the environment, so workers see it)
SEED = int(os.environ.get('XRF_SHOOTOUT_SEED', COMMITTED_SEED))

SMOOTH_BEAM = mca.Beam(energy=10.0, angle=90.0, compton_ratio=1.0, core_scale=0.0)
HARD_BEAM = mca.Beam(energy=10.0, angle=90.0, compton_ratio=1.0, core_scale=1.0)
SMOOTH_DET = mca.Detector(tail=0.0, shelf=0.0, escape=0.0)
HARD_DET = mca.Detector(tail=0.01, tail_slope=0.15, shelf=2e-3, escape=1.0)
# Readout A at 10 keV, measured on real scatter-only blanks (docs/studies/mca_scatter/summary.md, medians):
# Fano 0.137 and noise 0.065 keV from the Ar Kα and elastic widths, tail 0.020 decaying over 0.64 keV,
# shelf 0, escape 0.82-1.02 x Reed (1 used), Compton/Rayleigh 2.0, O 1s wing 0.84 x water's.
MEASURED_DET = mca.Detector(noise=0.065, fano=0.137, tail=0.02, tail_slope=0.64, shelf=0.0, escape=1.0)
MEASURED_BEAM = mca.Beam(energy=10.0, angle=91.2, compton_ratio=2.0, core_scale=0.84)


@dataclass
class XCond:
    """One condition. ``target``: the family measured ('Zn K'); ``lines``:
    {family: photons} of everything present (the target included)."""
    describe: str
    factor: str
    target: str = 'Zn K'
    lines: dict = field(default_factory=lambda: {'Zn K': 1e3})
    elastic: float = 1e6
    beam: mca.Beam = SMOOTH_BEAM
    detector: mca.Detector = SMOOTH_DET
    background: float = 1.0
    slope: float = 0.0
    offset: float = 0.0
    gain: float = 0.0
    compton: str = 'biggs'
    box: float = 2.0
    series: int = 10
    calib: tuple = mca.CALIB       # keV = a + b·channel (channel 1 first); every method is told this one
    channels: int = mca.CHANNELS
    e_range: tuple = None          # (lo, hi) keV that the spectrum covers, when it is not the whole MCA
    # the real-blanks bench (xrf_blanks): the data's exposure as a fraction of the blank they were thinned from
    # (its p), as a user knows the exposure of each measurement; None elsewhere. Only the measured blank's source
    # (xrf_template_source) reads it
    thinning: float = None
    # the element lines' own response when it is not the scatter's (the real-tail conditions, tail_conditions());
    # None: ``detector`` for every source, as every other condition has it. The same noise and Fano as ``detector``
    line_detector: mca.Detector = None

    def spectrum(self, scale_line=1.0, elastic=None):
        ls = {k: v * (scale_line if k == self.target else 1.0) for k, v in self.lines.items()}
        more = {} if self.line_detector is None else dict(line_detector=self.line_detector)
        return mm.spectrum(ls, self.elastic if elastic is None else elastic, self.beam, self.detector,
                           self.background, self.slope, calib=self.calib, channels=self.channels,
                           offset=self.offset, gain=self.gain, compton=self.compton, **more)

    def twin(self):
        return replace(self, lines={self.target: TWIN_PHOTONS}, elastic=0.0, background=1.0, slope=0.0,
                       offset=0.0, gain=0.0)

    @property
    def line(self):
        return mm.main_line(self.target, self.beam.energy)[0]

    @property
    def fwhm(self):
        return self.detector.fwhm(self.line)

    def box_range(self):
        return self.line - self.box * self.fwhm, self.line + self.box * self.fwhm

    def fit_range(self):
        """The full-spectrum fitters' range: 1.5 keV below the lowest main
        line present to 0.6 keV above the beam."""
        lows = [mm.main_line(k, self.beam.energy)[0] for k in self.lines if mm.family_lines(k, self.beam.energy)]
        lo, hi = max(1.0, min(lows) - 1.5), self.beam.energy + 0.6
        if self.e_range:
            lo, hi = max(lo, self.e_range[0]), min(hi, self.e_range[1])
        return lo, hi

    @property
    def elements(self):
        return [k for k in self.lines if mm.family_lines(k, self.beam.energy)]


def _c(describe, factor, **kw):
    return XCond(describe, factor, **kw)


def conditions():
    """Every condition, by design."""
    hard = dict(beam=HARD_BEAM, detector=HARD_DET)
    d = {}
    # core: study B's cases, with the tabulated lines and Compton profiles
    d['clean'] = _c('Zn 1e4 photons, no scatter: the sanity check', 'core', lines={'Zn K': 1e4}, elastic=0.0)
    d['smooth'] = _c('Zn 1e3 on 1e6 elastic, valence Compton only, ideal detector', 'core')
    d['hard'] = _c('the hard case: Zn 1e3 on 1e6 elastic, water\'s Compton with its O 1s wing, '
                   'Si escapes, tail 1 %, shelf 0.2 %', 'core', **hard)
    d['hard_strong'] = _c('the hard case, Zn 1e4 (1e-2 of the elastic)', 'core', lines={'Zn K': 1e4}, **hard)
    d['hard_low'] = _c('the hard case, Zn 300 on 3e5 elastic', 'core', lines={'Zn K': 300}, elastic=3e5, **hard)
    d['hard_11keV'] = _c('the hard case at an 11 keV beam', 'beam energy', beam=replace(HARD_BEAM, energy=11.0),
                         detector=HARD_DET)
    d['hard_12keV'] = _c('the hard case at a 12 keV beam', 'beam energy', beam=replace(HARD_BEAM, energy=12.0),
                         detector=HARD_DET)
    d['hard_14keV'] = _c('the hard case at a 14 keV beam', 'beam energy', beam=replace(HARD_BEAM, energy=14.0),
                         detector=HARD_DET)
    d['fe_easy'] = _c('Fe 1e3 on 1e6 elastic: far from the scatter', 'core', target='Fe K', lines={'Fe K': 1e3}, **hard)
    # counts: a clean line, for the weighting
    for n in (30, 60, 100, 200, 400, 1000, 3000, 10000):
        d['counts_%g' % n] = _c('clean Zn line, %g photons' % n, 'counts', lines={'Zn K': float(n)}, elastic=0.0)
    # neighbours and overlaps
    for f in (0.3, 1.0, 3.0):
        d['zn_cu_%g' % f] = _c('Zn under the hard scatter with Cu at %g x Zn (Cu Kb 8.905 keV)' % f, 'overlap',
                               lines={'Zn K': 1e3, 'Cu K': 1e3 * f}, **hard)
    d['ga_by_zn'] = _c('Ga 1e2 beside Zn 1e3 at 12 keV (Zn Kb 9.57 keV, Ga Ka 9.25 keV)', 'overlap',
                       target='Ga K', lines={'Ga K': 1e2, 'Zn K': 1e3}, beam=replace(HARD_BEAM, energy=12.0),
                       detector=HARD_DET)
    d['co_by_fe'] = _c('Co 1e2 beside Fe 1e3 (Fe Kb 7.06 keV, Co Ka 6.93 keV)', 'overlap', target='Co K',
                       lines={'Co K': 1e2, 'Fe K': 1e3}, **hard)
    d['fe_by_mn'] = _c('Fe 1e3 with Mn 1e3 (Mn Kb 6.49 keV under Fe Ka 6.40 keV)', 'overlap', target='Fe K',
                       lines={'Fe K': 1e3, 'Mn K': 1e3}, **hard)
    d['as_by_pb'] = _c('As 1e3 with Pb 1e3 at 14 keV (Pb La 10.55 keV on As Ka 10.54 keV)', 'overlap',
                       target='As K', lines={'As K': 1e3, 'Pb L': 1e3}, beam=replace(HARD_BEAM, energy=14.0),
                       detector=HARD_DET)
    # other elements and families
    d['br_13.6keV'] = _c('Br 1e3 on 1e6 elastic at 13.6 keV, just above its K edge (13.47)', 'element',
                         target='Br K', lines={'Br K': 1e3}, beam=replace(HARD_BEAM, energy=13.6), detector=HARD_DET)
    d['br_14keV'] = _c('Br 1e3 on 1e6 elastic at 14 keV', 'element', target='Br K', lines={'Br K': 1e3},
                       beam=replace(HARD_BEAM, energy=14.0), detector=HARD_DET)
    d['sr_16.2keV'] = _c('Sr 1e3 on 1e6 elastic at 16.2 keV (K edge 16.1)', 'element', target='Sr K',
                         lines={'Sr K': 1e3}, beam=replace(HARD_BEAM, energy=16.2), detector=HARD_DET)
    d['er_L_10keV'] = _c('Er L lines (La 6.95 keV and a dozen more) 1e3 on 1e6 elastic at 10 keV', 'element',
                         target='Er L', lines={'Er L': 1e3}, **hard)
    d['lu_L_10keV'] = _c('Lu L lines (La 7.66 keV) 1e3 on 1e6 elastic at 10 keV', 'element', target='Lu L',
                         lines={'Lu L': 1e3}, **hard)
    # detector and calibration
    for o in (-0.02, 0.02):
        d['offset_%+g' % o] = _c('the hard case, calibration offset %+g keV' % o, 'calibration', offset=o, **hard)
    for g in (-0.003, 0.003):
        d['gain_%+g' % g] = _c('the hard case, calibration gain %+g' % g, 'calibration', gain=g, **hard)
    d['tail_3pc'] = _c('the hard case, tail 3 %', 'detector', beam=HARD_BEAM, detector=replace(HARD_DET, tail=0.03))
    d['shelf_0.5pc'] = _c('the hard case, shelf 0.5 %', 'detector', beam=HARD_BEAM, detector=replace(HARD_DET, shelf=5e-3))
    d['escape_x3'] = _c('the hard case, Si escape 3 x Reed', 'detector', beam=HARD_BEAM,
                        detector=replace(HARD_DET, escape=3.0))
    d['fwhm_250'] = _c('the hard case at 250 eV FWHM', 'detector', beam=HARD_BEAM,
                       detector=replace(HARD_DET, noise=math.sqrt(0.25 ** 2 - 8 * math.log(2) * HARD_DET.eps
                                                                  * HARD_DET.fano * 8.63)))
    # the Compton model
    d['hard_shells'] = _c('the hard case with the shell-model Compton (study B)', 'Compton model', compton='shells', **hard)
    d['hard_wing0.5'] = _c('the hard case with half the O 1s wing', 'Compton model',
                           beam=replace(HARD_BEAM, core_scale=0.5), detector=HARD_DET)
    d['single'] = _c('the hard case, one spectrum alone', 'series length', series=1, **hard)
    # the detector and scatter measured on real blanks (docs/studies/mca_scatter, readout A at 10 keV)
    for name, kw in (('measured', {}), ('measured_strong', dict(lines={'Zn K': 1e4})),
                     ('measured_12keV', dict(beam=replace(MEASURED_BEAM, energy=12.0)))):
        args = dict(beam=MEASURED_BEAM, detector=MEASURED_DET)
        args.update(kw)
        d[name] = _c('Zn %g on 1e6 elastic at %g keV, with readout A\'s measured detector and scatter (tail 2 %% over '
                     '0.64 keV, no shelf, Fano 0.137, noise 0.065 keV, Compton/Rayleigh 2.0, O 1s wing 0.84 x water\'s)'
                     % (args.get('lines', {'Zn K': 1e3})['Zn K'], args['beam'].energy), 'measured', **args)
    return d


@dataclass
class SeriesCond:
    describe: str
    cond: XCond
    sample: xfntr.Sample = field(default_factory=lambda: xfntr.Sample(surface=1.0, bulk=0.0))
    qz: tuple = tuple(np.round(np.linspace(0.006, 0.05, 23), 4))
    photons: float = 2e4
    elastic: float = 1e6
    floor: float = 2e4

    def spectra(self):
        qz = np.asarray(self.qz)
        y = xfntr.yield_curve(qz, self.sample)
        bulk = xfntr.yield_curve(qz, xfntr.Sample(0.0, 1.0, self.sample.escape))
        n_line = self.photons * y / y.max()
        n_el = self.elastic * bulk / bulk.max() + self.floor
        c = self.cond
        out = []
        for a, b in zip(n_line, n_el):
            ls = {k: (a if k == c.target else v * a / self.photons) for k, v in c.lines.items()}
            out.append(mm.spectrum(ls, b, c.beam, c.detector, c.background, c.slope, offset=c.offset, gain=c.gain,
                                   compton=c.compton))
        return out, n_line


def series_conditions():
    base = dict(factor='series', series=1)
    s = XCond('smooth', **base)
    h = XCond('hard', beam=HARD_BEAM, detector=HARD_DET, **base)
    return {
        'xfntr_smooth': SeriesCond('Zn at the surface, smooth scatter, 2e4 at Qc', s),
        'xfntr_smooth_weak': SeriesCond('the same, 2e3 at Qc', s, photons=2e3),
        'xfntr_hard': SeriesCond('Zn at the surface, the hard scatter', h),
        'xfntr_hard_12keV': SeriesCond('the hard series at a 12 keV beam', replace(h, beam=replace(HARD_BEAM, energy=12.0))),
        'xfntr_hard_cu': SeriesCond('the hard series with Cu at 30 % of Zn', replace(h, lines={'Zn K': 1e3, 'Cu K': 300})),
        'xfntr_br_14keV': SeriesCond('Br at the surface at 14 keV, the hard scatter', replace(
            h, target='Br K', lines={'Br K': 1e3}, beam=replace(HARD_BEAM, energy=14.0))),
        'xfntr_er_L': SeriesCond('Er L at the surface, 10 keV, the hard scatter', replace(h, target='Er L', lines={'Er L': 1e3})),
        'xfntr_measured': SeriesCond('Zn at the surface, 10 keV, readout A\'s measured detector and scatter',
                                     replace(h, beam=MEASURED_BEAM, detector=MEASURED_DET)),
    }


# ---- the real-tail conditions (2026-12-05) ----------------------------------------------------------------------------
# The detectors above give the lines almost no low-energy tail (0.1 % of a line's photons more than 2 FWHM below it
# in the hard case), where real readouts put 1-6 % there, so the synthetic bench may undervalue every tailed model
# (PyMca's tails lost on 40 of 43 synthetic conditions and won about half on the real blanks). These conditions draw
# the scatter with each readout's measured scatter tail and the element lines with that readout's measured line
# shape. They are kept out of conditions(), so no committed run moves: a run asks for them by name (--conditions;
# xrf-fitbench's fitbench.grid.TAILS_CONDITIONS). Not modelled: readout B's high-energy tail (0.7-11 % on its scatter), which the
# generator has no term for.
#
# Readout A (10 keV): scatter = MEASURED_DET (the medians of 7 scatter fits: tail 2.0 % over 0.64 keV, no shelf);
#   lines = the medians of the 'tail_shelf' fits of its 6 probes (fitstudies.xrf_blanks.LINE_SHAPES['line']['A']).
# Readout B: noise 0.105 keV and Fano 0.107 (the two widths' medians, docs/studies/mca_scatter/summary.md), scatter
#   tail 5.2 % over 0.338 keV and shelf 0.8 % (the medians of its 23 scatter fits, scatter_fits.csv), escape 1 x
#   Reed (hidden under Cu Ka at 10 keV, 1.0-1.2 x lower down); lines = the medians of the 'tail' fits of its 14
#   elements (LINE_SHAPES['line']['B']). Its beam is the hard one with the O 1s wing at 0.2 x water's (B's fits give
#   0-0.37 x) and Compton/Rayleigh 1 (B's 0.58-3.3).
READOUT_B_DET = mca.Detector(noise=0.105, fano=0.107, tail=0.052, tail_slope=0.338, shelf=0.008, escape=1.0)
READOUT_B_BEAM = replace(HARD_BEAM, core_scale=0.2)
REAL_TAILS = {
    'A': (MEASURED_BEAM, MEASURED_DET, replace(MEASURED_DET, tail=0.034, tail_slope=0.056, shelf=0.126)),
    'B': (READOUT_B_BEAM, READOUT_B_DET, replace(READOUT_B_DET, tail=0.458, tail_slope=0.058, shelf=0.0)),
}
# the real-tail conditions' seeds start here, past any length conditions() will reach, so they never share draws
TAILS_SEED_OFFSET = 1000


def tail_conditions():
    """The real-tail conditions, by name: for each readout, the hard case's line, a weak one, a strong one, Zn under
    a strong Cu (the Cu Kb tail on Zn Ka) and Co beside Fe (the Fe Kb tail on Co Ka), each at 10 keV."""
    d = {}
    for ro, (beam, det, line_det) in REAL_TAILS.items():
        kw = dict(beam=beam, detector=det, line_detector=line_det)
        shape = ('lines with readout %s\'s measured line shape (tail %g %% over %g keV, shelf %g %%), scatter with its '
                 'measured scatter tail (%g %% over %g keV)' % (ro, 100 * line_det.tail, line_det.tail_slope,
                                                                100 * line_det.shelf, 100 * det.tail, det.tail_slope))
        p = 'realtail_%s' % ro
        d[p] = _c('Zn 1e3 on 1e6 elastic, %s' % shape, 'real tails', **kw)
        d[p + '_low'] = _c('Zn 300 on 3e5 elastic, %s' % shape, 'real tails', lines={'Zn K': 300}, elastic=3e5, **kw)
        d[p + '_strong'] = _c('Zn 1e4 on 1e6 elastic, %s' % shape, 'real tails', lines={'Zn K': 1e4}, **kw)
        d[p + '_zn_cu_3'] = _c('Zn 1e3 with Cu 3e3 (Cu Kb 8.905 keV on Zn Ka 8.64), %s' % shape, 'real tails',
                               lines={'Zn K': 1e3, 'Cu K': 3e3}, **kw)
        d[p + '_co_by_fe'] = _c('Co 1e2 beside Fe 1e3 (Fe Kb 7.06 keV, Co Ka 6.93), %s' % shape, 'real tails',
                                target='Co K', lines={'Co K': 1e2, 'Fe K': 1e3}, **kw)
    return d


def condition_index(name):
    """The condition's place in the full list of conditions. It seeds the
    condition's random draws, so a run of a few conditions draws the same
    spectra for them as the full run does. A real-tail condition
    (tail_conditions) is seeded at TAILS_SEED_OFFSET plus its place there."""
    full = list(conditions())
    if name in full:
        return full.index(name)
    return TAILS_SEED_OFFSET + list(tail_conditions()).index(name)


def series_index(name):
    """The series' place in the full list of series: its draws' seed, as for
    condition_index."""
    return list(series_conditions()).index(name)


# ---- the reader's methods ------------------------------------------------------------

def _normalise(counts, cal):
    return fluo.normalise_spectrum(counts, {'Time': [0.0, TIME[0], TIME[1]]}, MONITOR, cal)


SCALE = MONITOR / (TIME[0] / TIME[1])


def reader(method, cond, spectra, counts):
    """The reader's method on a series: [(area, error) or None] per spectrum. A '+credible' id (CREDIBLE) is
    its line fit with the check the app's fit makes since 2026-11-29 (fluorescence.credible_line, #260): when the
    line found in the sum cannot be the element's (centre: the condition's line, noise: the detector's), every
    spectrum of the series gets no number; and, where the width was fitted (p1, p1p3), the app's test of
    2026-12-04 (#441, #446): no number either where the sum's line lowers the sum's χ² by no more
    than fluorescence.LINE_DELTA_CHI2 against the detector-width fit (``line_shown``). Where the app gives its
    fallback, these give none (tests/test_fitbench_credible.py).

    A '+fallback' id (FALLBACK; fit_data+fallback too, which no grid part runs, so no table names it: it is here for
    tests/test_fitbench_credible.py's number-for-number test) is the free-width fit with the app's check, line test
    and fallback (xrf-fitbench#31): where either refuses, or the sum shows no line, ``fluorescence._fallback_fits``
    on the spectra this fit read (stripped where it strips), at the detector's noise, stated as set: each spectrum's
    line at the detector's width, its height and background free over the box, at the condition's line ('asked'),
    at the line found in the sum where that describes the sum better ('centre'), or at the condition's line with the
    errors stretched by the misfit ('scaled'). Where the sum's line is shown, its numbers are the plain fit's. They
    are the app's number for number where the condition's escape scale is 1 (the app strips at 1 x Reed's, this at
    the detector's)."""
    base, _, check = method.partition('+')
    if check and (check not in ('credible', 'fallback') or base not in READER + SINGLE_OPTIONS or base == 'window'
                  or (check == 'fallback' and base not in FREE_WIDTH)):
        raise ValueError(method)
    if base == 'window':
        cal = spectra[0].calib
        lo, hi = cond.box_range()
        data = [_normalise(c, cal) for c in counts]
        return [(v * SCALE, e * SCALE) for v, e, _, _ in (fluo.window_sum(d, lo, hi) for d in data)]
    fit = reader_fit(base, cond, spectra, counts)
    ref, each, j, step = fit['ref'], fit['each'], fit['j'], fit['step']
    why = '' if each else 'no line in the sum'
    if check and not why:
        why = fluo.credible_line(ref, j, cond.line, cond.detector.noise)    # no number rather than a wrong one (#260)
        if not why and base in FREE_WIDTH and not line_shown(fit, cond):
            why = "the sum's line is not shown to differ from the detector's width (#441, #446)"
    if why and check == 'fallback':
        return fallback(base, cond, fit, why)
    if why:
        return [None] * len(counts)
    return [(r.peaks[j].area / step * SCALE, r.peaks[j].area_err / step * SCALE) for r in each]


FREE_WIDTH = ('fit_data', 'p1', 'p1p3')       # the reader's fits whose width is the sum's: the line test reads them


def fallback(method, cond, fit, why):
    """The app's fallback (fluorescence._fallback_fits, as fit_line_series calls it) for the reader's fit ``method``
    on a series whose sum's line ``reader_fit`` gave ``fit`` and the check or line test refused for ``why``: the
    spectra as that fit read them, the box and line of the condition, Poisson weights unless ``fit_data``, the
    detector's noise stated as set, and the line the check refused (``found_at``) where the sum had one. [(area,
    error) or None] per spectrum, as ``reader``."""
    lo, hi = cond.box_range()
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                         x_range=(lo, hi), window=50.0)
    found_at = float(fit['ref'].peaks[fit['j']].centre) if fit['each'] else None
    got = fluo._fallback_fits(fit['x'], fit['data'], None, o, cond.line, cond.detector.noise, method != 'fit_data',
                              why, found_at=found_at, noise_set=True)
    if isinstance(got, str):
        return [None] * len(fit['data'])
    _, each, j, _, _, _, _ = got
    step = fit['step']
    return [(r.peaks[j].area / step * SCALE, r.peaks[j].area_err / step * SCALE) for r in each]


def line_shown(fit, cond):
    """True where the sum's line of ``reader_fit``'s ``fit`` passes the app's line test (lss_core.fitcore.fluorescence,
    2026-12-04, #441, #446): its χ² lower than the detector-width fit's (at the condition's line and
    the detector's noise) by more than LINE_DELTA_CHI2."""
    at = (cond.line, fluo.detector_fwhm(cond.line, cond.detector.noise))
    return fluo.line_delta_chi2(fit['x'], fit['data'], None, 0.0, fit['ref'], fit['j'], at=at) > fluo.LINE_DELTA_CHI2


def reader_fit(method, cond, spectra, counts):
    """The reader's line fit ``method`` (a plain id, not 'window') on a series: dict(ref, each, j, step, x, data:
    the energies and the spectra fitted, stripped where the method strips), as peaks.fit_series gives them; j is
    None when the sum could not be fitted."""
    cal = spectra[0].calib
    data = [_normalise(c, cal) for c in counts]
    x = data[0][:, 0]
    step = float(np.median(np.abs(np.diff(x))))
    lo, hi = cond.box_range()
    kw = {}
    if method in ('p1p2p3', 'p1p3'):
        data = [fluo.strip_escape(d, cond.detector.escape) for d in data]
    if method in ('p1p2p3', 'p1p2'):
        kw['fwhm'] = fluo.detector_fwhm(cond.line, cond.detector.noise)
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                         x_range=(lo, hi), window=50.0, **kw)
    Y = [d[:, 1] for d in data]
    S = [d[:, 2] for d in data]
    ref, each = peaks.fit_series(x, Y, S, o, weights='data' if method == 'fit_data' else 'poisson')
    j = int(np.argmin([abs(p.centre - cond.line) for p in ref.peaks])) if each else None
    return dict(ref=ref, each=each, j=j, step=step, x=x, data=data)


# ---- XeRay (port) --------------------------------------------------------------------

def xeray(cond, spectra, counts):
    from scipy.optimize import least_squares
    e = spectra[0].energy
    lo, hi = cond.box_range()
    box = (e >= lo) & (e <= hi)
    x = e[box]
    step = float(np.median(np.diff(e)))
    out = []
    for c in counts:
        y = c[box]
        peak = cond.line
        base = np.mean([np.mean(y[:5]), np.mean(y[-5:])])
        rng = float(np.ptp(y))
        lb = np.array([0.0, peak - 0.2, 0.0, -np.inf, float(np.min(y))])
        ub = np.array([max(rng * 3, 1e-9), peak + 0.2, float(np.ptp(x)) / 2, np.inf, max(float(np.mean(y)), float(np.min(y)) + 1e-9)])
        a0 = np.array([rng, peak, float(np.ptp(x)) / 6, 0.0, base])
        span = np.where(np.isfinite(ub - lb), ub - lb, 1.0)
        a0 = np.clip(a0, lb + 1e-9 * span, ub - 1e-9 * span)      # lsqnonlin projects a start onto the bounds

        def f(a):
            return a[0] * np.exp(-((x - a[1]) / a[2]) ** 2 / 2) + a[3] * x + a[4] - y
        try:
            r = least_squares(f, a0, bounds=(lb, ub), method='trf')
            a = r.x
            area = a[0] * a[2] * math.sqrt(2 * math.pi) / step
            out.append((float(area), float(math.sqrt(max(np.sum(y), 1.0)))))
        except Exception:
            out.append(None)
    return out


# ---- PyMca ---------------------------------------------------------------------------

_PYMCA = {}


def _pymca_theory(cond, tails, background=(1, 30, 0)):
    from PyMca5.PyMcaPhysics.xrf import ClassMcaTheory
    key = (tuple(sorted(cond.elements)), cond.beam.energy, cond.detector.noise, cond.detector.fano, tails,
           cond.fit_range(), background, tuple(cond.calib))
    if key in _PYMCA:
        return _PYMCA[key]
    m = ClassMcaTheory.McaTheory()
    c = m.configure()
    c['peaks'] = {k.split()[0]: k.split()[1] for k in cond.elements}
    lo, hi = cond.fit_range()
    a, b, _ = cond.calib
    xmin, xmax = int(round((lo - a) / b)), int(round((hi - a) / b))
    c['fit'].update(energy=[cond.beam.energy], energyweight=[1.0], energyflag=[1], energyscatter=[1], scatterflag=1,
                    escapeflag=1, sumflag=0, stripflag=background[0], stripalgorithm=1, snipwidth=background[1],
                    continuum=background[2], linpolorder=5,
                    hypermetflag=15 if tails else 1, fitweight=1, xmin=xmin, xmax=xmax)
    for k in c['attenuators']:
        c['attenuators'][k][0] = 0
    c['detector'].update(zero=a, gain=b, noise=cond.detector.noise, fano=cond.detector.fano, fixednoise=1, fixedfano=1,
                         fixedzero=0, fixedgain=0)
    m.configure(c)
    _PYMCA[key] = (m, xmin, xmax)
    return _PYMCA[key]


def pymca(cond, spectra, counts, tails=False, background=(1, 30, 0)):
    m, xmin, xmax = _pymca_theory(cond, tails, background)
    group = '%s %s' % tuple(cond.target.split())
    a, b, _ = cond.calib
    x = np.arange(1, len(counts[0]) + 1, dtype=float)
    out = []
    for y in counts:
        try:
            m.setData(x, y, xmin=xmin, xmax=xmax, calibration=[a, b, 0.0])
            m.estimate()
            m.startfit(digest=0)
            r = m.digestresult()
            out.append((float(r[group]['fitarea']), float(r[group]['sigmaarea'])))
        except Exception:
            out.append(None)
    return out


# ---- PyXRF (scikit-beam) ---------------------------------------------------------------

def _sk_params(cond):
    from skbeam.core.fitting.base.parameter_data import get_para
    p = copy.deepcopy(get_para())
    a, b, _ = cond.calib
    p['e_offset']['value'], p['e_linear']['value'], p['e_quadratic']['value'] = a, b, 0.0
    p['fwhm_offset']['value'] = cond.detector.noise
    p['fwhm_fanoprime']['value'] = cond.detector.eps * cond.detector.fano / p['non_fitting_values']['epsilon']
    p['coherent_sct_energy']['value'] = cond.beam.energy
    p['coherent_sct_energy']['min'] = cond.beam.energy - 1
    p['coherent_sct_energy']['max'] = cond.beam.energy + 1
    p['compton_angle']['value'] = cond.beam.angle
    lo, hi = cond.fit_range()
    p['non_fitting_values']['energy_bound_low']['value'] = lo
    p['non_fitting_values']['energy_bound_high']['value'] = hi
    return p


# PyXRF's nonlinear fit of a series' sum, kept for the methods that make the same fit on the same draws
# (xrf-fitbench#7). 'pyxrf', 'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=model' and the first fit of
# 'pyxrf:bgw=0.5/wt=data/esc=1' differ only after it, and the fit is about all of their time.
# - The fit is a function of what the key hashes: ModelSpectrum deep-copies the parameter dict it is built from,
#   model_fit starts every fit from the model's make_params(), and MINPACK's leastsq is deterministic.
# - Only the fitted values are kept: update_parameter_dict reads nothing else of lmfit's result, so a kept fit hands
#   out exactly the numbers the fit would give again.
# - A few are kept per process: the methods of one replicate run one after another on the same draws.
SK_FITS_KEPT = 16
_SK_FITS = collections.OrderedDict()


def _sk_key(p, names, ch, y, w):
    """A hash of everything ``sk_sum_fit``'s result depends on: the parameter dict, the element lines and the
    arrays, bit for bit."""
    h = hashlib.sha256()
    h.update(json.dumps(p, sort_keys=True, default=repr).encode())
    h.update(json.dumps(list(names)).encode())
    for a in (ch, y, w):
        a = np.ascontiguousarray(a)
        h.update(repr((a.dtype.str, a.shape)).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def sk_sum_fit(xm, p, names, ch, y, w):
    """The fit of ``ModelSpectrum(p, names)`` (assembled) to ``y`` with ``weights=w``, as ``model_fit`` makes it,
    or the same fit made before in this process: an object with lmfit's ``values``, for ``update_parameter_dict``."""
    key = _sk_key(p, names, ch, y, w)
    values = _SK_FITS.get(key)
    if values is None:
        ms = xm.ModelSpectrum(p, names)
        ms.assemble_models()
        values = dict(ms.model_fit(ch, y, weights=w).values)
        _SK_FITS[key] = values
        while len(_SK_FITS) > SK_FITS_KEPT:
            _SK_FITS.popitem(last=False)
    else:
        _SK_FITS.move_to_end(key)
    return SimpleNamespace(values=dict(values))


def pyxrf(cond, spectra, counts):
    from skbeam.core.fitting import xrf_model as xm
    from skbeam.core.fitting.background import snip_method
    e = spectra[0].energy
    lo, hi = cond.fit_range()
    sel = (e >= lo) & (e <= hi)
    ch = np.arange(1, len(e) + 1, dtype=float)[sel]
    names = [k.replace(' ', '_') for k in cond.elements]
    target = cond.target.replace(' ', '_')
    p = _sk_params(cond)
    xm.set_parameter_bound(p, 'fit_with_tail')
    for k in ('e_offset', 'e_linear', 'e_quadratic', 'fwhm_offset', 'fwhm_fanoprime', 'coherent_sct_energy'):
        p[k]['bound_type'] = 'fixed'
    tot = np.sum(counts, axis=0)[sel]
    try:
        bg = snip_method(tot, p['e_offset']['value'], p['e_linear']['value'], 0.0,
                         width=p['non_fitting_values']['background_width'])
        r = sk_sum_fit(xm, p, names, ch, tot - bg, 1 / np.sqrt(np.maximum(tot, 1)))
        xm.update_parameter_dict(p, r)
    except Exception:
        return [None] * len(counts)
    out = []
    for y in counts:
        try:
            _, _, area = xm.linear_spectrum_fitting(ch, y[sel], p, elemental_lines=names, weights=1 / np.maximum(y[sel], 1))
            out.append((float(area.get(target, 0.0)), math.nan))
        except Exception:
            out.append(None)
    return out


# ---- Larch ---------------------------------------------------------------------------

# xraydb's material_mu as Larch's xrf_model calls it, kept per process (xrf-fitbench#8).
# - Every Larch fit works out the detector's attenuation and its escape scale with material_mu on the model's
#   energy grid. All the spectra of a condition share that grid. It is about a tenth of a fit (measured: 7 Larch
#   methods on a series of 10, 29.7 s -> 27.0 s).
# - material_mu is a function of its arguments (xraydb's static tables). So a kept result is what it would compute
#   again; it is handed out as a copy, the kept array never.
# - The wrapper replaces the name in larch.xrf.xrf_model, which imported it from xraydb. If Larch stops importing it
#   so, nothing is wrapped.
MU_KEPT = 64
_MU = collections.OrderedDict()


def _digest(h, v):
    """Feed ``v`` (scalars, arrays bit for bit, and tuples or lists of them) into the hash ``h``."""
    if isinstance(v, np.ndarray):
        h.update(repr(('array', v.dtype.str, v.shape)).encode())
        h.update(np.ascontiguousarray(v).tobytes())
    elif isinstance(v, (tuple, list)):
        h.update(repr((type(v).__name__, len(v))).encode())
        for x in v:
            _digest(h, x)
    else:
        h.update(repr((type(v).__name__, v)).encode())


def _kept_material_mu(fn):
    def material_mu(*args, **kwargs):
        h = hashlib.sha256()
        _digest(h, (args, tuple(sorted(kwargs.items()))))
        key = h.hexdigest()
        v = _MU.get(key)
        if v is None:
            v = fn(*args, **kwargs)
            _MU[key] = v
            while len(_MU) > MU_KEPT:
                _MU.popitem(last=False)
        else:
            _MU.move_to_end(key)
        return v.copy() if isinstance(v, np.ndarray) else v
    material_mu.kept_from = fn
    return material_mu


def larch_keep_mu():
    """Wrap Larch's ``material_mu`` with the per-process memo above, once."""
    import importlib
    lx = importlib.import_module('larch.xrf.xrf_model')     # the module (``larch.xrf.xrf_model`` is also a function)
    fn = getattr(lx, 'material_mu', None)
    if fn is not None and not hasattr(fn, 'kept_from'):
        lx.material_mu = _kept_material_mu(fn)


def _larch_pad(energy, y):
    """Larch's fit window (``xafsft.ftwindow``) indexes the energy array as
    if it started at 0 keV: a spectrum that starts higher (the real blanks
    start 2.5 keV below the beam) is padded with empty channels down to it.
    The full synthetic MCA starts at one channel and is left as it is."""
    energy = np.asarray(energy, float)
    step = float(np.median(np.diff(energy)))
    n0 = int(round(energy[0] / step))
    if n0 <= 10:
        return energy, np.asarray(y, float), 0
    pad = energy[0] - step * np.arange(n0, 0, -1)
    return np.concatenate([pad, energy]), np.concatenate([np.zeros(n0), np.asarray(y, float)]), n0


def _larch_model(cond, e_first=None):
    """Larch's model of ``cond``. The beam is given in keV, the unit of Larch's ``xrf_model`` ("energies are in
    keV"); until 2026-11-28 it was given in eV, so Larch saw a 10 MeV beam, counted every edge as excited and
    modelled lines the beam cannot excite (#144). The elements' starting amplitudes are set from the data by
    ``_larch_start``."""
    from larch.xrf.xrf_model import xrf_model
    larch_keep_mu()
    lo, hi = cond.fit_range()
    a, b, _ = cond.calib
    m = xrf_model(xray_energy=cond.beam.energy, count_time=1.0, energy_min=lo, energy_max=hi)
    m.set_detector(thickness=0.45, material='Si', cal_offset=a + b if e_first is None else e_first, cal_slope=b, vary_cal_offset=False,
                   vary_cal_slope=False, peak_step=1e-3, vary_peak_step=True, peak_tail=0.01, vary_peak_tail=True,
                   noise=cond.detector.noise / (2 * math.sqrt(2 * math.log(2))), vary_noise=False)
    m.add_scatter_peak(name='elastic', center=cond.beam.energy, amplitude=1e5, step=0.01, tail=0.5, sigmax=1.0,
                       vary_center=False)
    m.add_scatter_peak(name='compton1', center=cond.beam.compton, amplitude=1e5, step=0.01, tail=0.5, sigmax=1.5)
    for k in cond.elements:
        m.add_element(k.split()[0])
    m.add_escape(scale=1.0, vary=True)
    return m


def _larch_start(cond, m, energy, y):
    """Each element's starting amplitude from the data: the net counts within ±2 FWHM of its main line (a
    straight line between the window's edges taken off) over its model's counts there at amplitude 1. Larch
    starts every element at 1e6, about 10⁵ times too much with the beam in keV, and the fits then stop in bad
    minima. From the XRF session's ``parked/xrf_pathologies/larch_tune.py`` (``init``, #144)."""
    for k in cond.elements:
        m.params['amp_%s' % k.split()[0].lower()].value = 1.0
    m.fit_in_progress = False
    m.calc_spectrum(energy, params=m.params)
    for k in cond.elements:
        sym = k.split()[0]
        line = mm.main_line(k, cond.beam.energy)[0]
        fw = cond.detector.fwhm(line)
        w = (energy >= line - 2 * fw) & (energy <= line + 2 * fw)
        if w.sum() < 3:
            continue
        yy = y[w]
        edge = np.linspace(np.mean(yy[:3]), np.mean(yy[-3:]), len(yy))
        net = max(float(np.sum(yy - edge)), 0.05 * float(np.sum(yy)), 1.0)
        unit = float(np.sum(m.comps[sym][w]))
        if unit > 0:
            m.params['amp_%s' % sym.lower()].value = net / unit


def _larch_fit(cond, energy, y):
    energy, y, n0 = _larch_pad(energy, y)
    m = _larch_model(cond, energy[0] if n0 else None)
    _larch_start(cond, m, energy, np.asarray(y, float))
    lo, hi = cond.fit_range()
    res = m.fit_spectrum(SimpleNamespace(energy=energy, counts=y), energy_min=lo, energy_max=hi, max_nfev=3000)
    return m, res


def larch(cond, spectra, counts, each=False):
    e = spectra[0].energy
    sym = 'amp_' + cond.target.split()[0].lower()
    if each:
        out = []
        for y in counts:
            try:
                m, _ = _larch_fit(cond, e, y)
                p = m.result.params[sym]
                out.append((float(p.value), float(p.stderr) if p.stderr else math.nan))
            except Exception:
                out.append(None)
        return out
    try:
        m, res = _larch_fit(cond, e, np.sum(counts, axis=0))
    except Exception:
        return [None] * len(counts)
    key = cond.target.split()[0]
    names = list(m.eigenvalues.keys())
    j = names.index(key)
    lo, hi = cond.fit_range()
    e, _, n0 = _larch_pad(e, e)
    sel = (e >= lo) & (e <= hi)
    T = np.asarray(m.transfer_matrix, float)[sel]
    out = []
    for y in counts:
        y = _larch_pad(spectra[0].energy, y)[1]
        # Larch's own decompose_spectrum multiplies the counts, not the components, by its Hanning fit
        # window; this is the same least-squares step on the fit range alone, weighted by the counts
        try:
            yy = np.asarray(y, float)[sel]
            w = 1.0 / np.sqrt(np.maximum(yy, 1.0))
            coef = np.linalg.lstsq(T * w[:, None], yy * w, rcond=None)[0]
            out.append((float(coef[j]), math.nan))          # columns are component / amplitude
        except Exception:
            out.append(None)
    return out


def run_method(method, cond, spectra, counts):
    if method in READER + SINGLE_OPTIONS + CREDIBLE + FALLBACK:
        return reader(method, cond, spectra, counts)
    if method == 'xeray':
        return xeray(cond, spectra, counts)
    if method == 'pymca':
        return pymca(cond, spectra, counts)
    if method == 'pymca_tails':
        return pymca(cond, spectra, counts, tails=True)
    if method in PYMCA_BACKGROUND:
        return pymca(cond, spectra, counts, background=PYMCA_BACKGROUND[method])
    if method == 'pyxrf':
        return pyxrf(cond, spectra, counts)
    if method == 'larch':
        return larch(cond, spectra, counts)
    if method == 'larch_each':
        return larch(cond, spectra, counts, each=True)
    raise ValueError(method)


def available(methods):
    """The methods whose packages import, and a note for each missing one."""
    need = {'pymca': 'PyMca5', 'pymca_tails': 'PyMca5', 'pymca_snip60': 'PyMca5', 'pymca_snip100': 'PyMca5',
            'pymca_poly': 'PyMca5', 'pyxrf': 'skbeam', 'larch': 'larch', 'larch_each': 'larch'}
    ok, notes = [], []
    for m in methods:
        mod = need.get(m)
        if mod:
            try:
                __import__(mod)
            except Exception as exc:          # pragma: no cover - depends on the environment
                notes.append('%s skipped: %s does not import (%s)' % (m, mod, exc))
                continue
        ok.append(m)
    return ok, notes


def _quiet():
    logging.disable(logging.WARNING)
    warnings.filterwarnings('ignore')


# ---- running -------------------------------------------------------------------------

def calibrate(name, cond, methods):
    """k per method from the clean twin (noise-free; a series of 3 for the
    series methods). Returns {method: (k, seconds)}."""
    _quiet()
    t = cond.twin()
    s = t.spectrum()
    n = max(3, 1)
    counts = [s.expected.copy() for _ in range(n)]
    out = {}
    for m in methods:
        t0 = time.time()
        try:
            r = run_method(m, t, [s] * n, counts)
            v = [x[0] for x in r if x is not None]
            k = float(np.mean(v)) / TWIN_PHOTONS if v else math.nan
        except Exception:
            k = math.nan
        out[m] = (k, time.time() - t0)
    return name, out


def run_block(args):
    """``reps`` replicates of one condition. Returns rows (name, rep, k_spec,
    method, estimate, error, truth, seconds per spectrum)."""
    _quiet()
    name, cond, methods, reps, ci = args
    spec = cond.spectrum()
    truth = mm.family_photons(spec, cond.target)
    rows = []
    for rep in reps:
        rng = np.random.default_rng([SEED, ci, rep])
        counts = [spec.draw(rng) for _ in range(cond.series)]
        for m in methods:
            t0 = time.time()
            try:
                r = run_method(m, cond, [spec] * cond.series, counts)
            except Exception:
                r = [None] * cond.series
            dt = (time.time() - t0) / cond.series
            for k, v in enumerate(r):
                rows.append((name, rep, k, m, None if v is None else v[0], None if v is None else v[1], truth, dt))
    return rows


def run_series(args):
    _quiet()
    name, sc, methods, reps, ci = args
    spectra, n_line = sc.spectra()
    truth = [mm.family_photons(s, sc.cond.target) for s in spectra]
    rows = []
    for rep in reps:
        rng = np.random.default_rng([20261126, ci, rep])
        counts = [s.draw(rng) for s in spectra]
        for m in methods:
            try:
                r = run_method(m, sc.cond, spectra, counts)
            except Exception:
                r = [None] * len(spectra)
            for k, v in enumerate(r):
                rows.append((name, rep, k, m, None if v is None else v[0], None if v is None else v[1], truth[k], sc.qz[k]))
    return rows


def score(est_rows, ks, conds, methods):
    """scores per condition × method."""
    by = {}
    for name, rep, k, m, est, err, truth, dt in est_rows:
        by.setdefault((name, m), []).append((est, err, truth, dt))
    out = []
    for name, c in conds.items():
        for m in methods:
            rows = by.get((name, m), [])
            if not rows:
                continue
            kk = ks[name][m][0]
            good = [(e, s, t) for e, s, t, _ in rows if e is not None and np.isfinite(e)]
            n, nf = len(rows), len(rows) - len(good)
            r = dict(condition=name, factor=c.factor, method=m, n=n, failed=nf, k=kk,
                     sec_per_spectrum=float(np.mean([d for *_, d in rows])))
            if len(good) >= 3 and np.isfinite(kk) and kk > 0:
                est = np.array([g[0] for g in good]) / kk
                err = np.array([g[1] for g in good], float) / kk
                tru = np.array([g[2] for g in good])
                rel = est / tru - 1
                raw = np.array([g[0] for g in good]) / tru
                r.update(bias=float(rel.mean()), bias_se=float(rel.std(ddof=1) / math.sqrt(len(rel))),
                         rmse=float(math.sqrt(np.mean(rel ** 2))), sd=float(rel.std(ddof=1)), raw_ratio=float(raw.mean()))
                if np.all(np.isfinite(err)) and np.all(err > 0):
                    pull = (est - tru) / err
                    r.update(pull_mean=float(pull.mean()), pull_sd=float(pull.std(ddof=1)),
                             err_ratio=float(np.median(err / tru) / rel.std(ddof=1)) if rel.std(ddof=1) > 0 else math.nan)
            out.append(r)
    return out


ROBUST_COLUMNS = ('condition', 'method', 'n', 'failed', 'median_rel', 'median_pull', 'robust_pull_sd', 'coverage_68')


def robust_score(est_rows, ks, conds, methods, truth_known=True):
    """Robust scores per condition x method (``--robust``, written to
    ``robust.csv``; scores.csv is not changed by it). From the calibrated
    per-spectrum estimates (estimate / k, error / k):

    - ``n``: spectra; ``failed``: refusals and failures (no finite estimate),
      counted here and left out of everything below;
    - ``median_rel``: the median of (estimate - truth) / truth;
    - ``median_pull``: the median of the pulls (estimate - truth) / error;
    - ``robust_pull_sd``: 1.4826 x the median absolute deviation of the pulls
      (the standard deviation, for normal pulls, without the outliers' pull);
    - ``coverage_68``: the fraction of fitted spectra with |pull| <= 1.

    As in ``score``: nothing past ``failed`` with fewer than 3 fitted spectra
    or no usable k, and the pull columns only when every fitted spectrum has
    a finite, positive error. ``truth_known=False`` (no line injected, as in
    ``xrf_blanks``' zero conditions) writes ``n`` and ``failed`` only. Every
    row has every column; what cannot be said is blank."""
    by = {}
    for name, rep, k, m, est, err, truth, _ in est_rows:
        by.setdefault((name, m), []).append((est, err, truth))
    out = []
    for name in conds:
        for m in methods:
            rows = by.get((name, m), [])
            if not rows:
                continue
            good = [(e, s, t) for e, s, t in rows if e is not None and np.isfinite(e)]
            r = dict.fromkeys(ROBUST_COLUMNS)
            r.update(condition=name, method=m, n=len(rows), failed=len(rows) - len(good))
            kk = ks[name][m][0]
            if truth_known and len(good) >= 3 and np.isfinite(kk) and kk > 0:
                est = np.array([g[0] for g in good], float) / kk
                err = np.array([np.nan if g[1] is None else g[1] for g in good], float) / kk
                tru = np.array([g[2] for g in good], float)
                r['median_rel'] = float(np.median((est - tru) / tru))
                if np.all(np.isfinite(err)) and np.all(err > 0):
                    pull = (est - tru) / err
                    med = float(np.median(pull))
                    r.update(median_pull=med, robust_pull_sd=float(1.4826 * np.median(np.abs(pull - med))),
                             coverage_68=float(np.mean(np.abs(pull) <= 1)))
            out.append(r)
    return out


HONEST_COLUMNS = ('condition', 'method', 'n', 'failed', 'failure_rate', 'covered_68', 'coverage_68_all')


def answered(est, err):
    """Whether a spectrum was answered: a finite estimate with a finite, positive error. The one definition of a
    refusal (``honest_score`` and the ladder study's ``score_rows``): an estimate without a usable error is no
    answer, since no pull, z, interval or limit can be made from it, and it is what a refusing fit gives in the
    error column. (``robust_score`` and ``score`` keep their own counts, which the committed runs hold.)"""
    try:
        e, s = float(est), float(err)
    except (TypeError, ValueError):
        return False
    return math.isfinite(e) and math.isfinite(s) and s > 0


def honest_score(est_rows, ks, conds, methods, truth_known=True):
    """Honest coverage including refusals, per condition x method (``--honest``, written to ``honest.csv``; no
    other file changes with it). A refused spectrum is the worst outcome, so it counts as not covered:

    - ``n``, ``failed``: the spectra, and those not ``answered`` (no finite estimate, or one without a finite,
      positive error);
    - ``failure_rate``: failed / n;
    - ``covered_68``: the answered spectra with |pull| <= 1;
    - ``coverage_68_all``: covered_68 / n, over every spectrum (``robust_score``'s coverage_68 is over the fitted
      spectra only, so a method that refuses the hard ones looks honest on the rest).

    ``truth_known=False`` (no line injected) writes ``n``, ``failed`` and ``failure_rate`` only; without a usable k
    the coverage columns are blank. Every row has every column."""
    by = {}
    for name, rep, k, m, est, err, truth, _ in est_rows:
        by.setdefault((name, m), []).append((est, err, truth))
    out = []
    for name in conds:
        for m in methods:
            rows = by.get((name, m), [])
            if not rows:
                continue
            good = [(e, s, t) for e, s, t in rows if answered(e, s)]
            r = dict.fromkeys(HONEST_COLUMNS)
            r.update(condition=name, method=m, n=len(rows), failed=len(rows) - len(good),
                     failure_rate=(len(rows) - len(good)) / len(rows))
            kk = ks[name][m][0]
            if truth_known and np.isfinite(kk) and kk > 0:
                cov = sum(1 for e, s, t in good if abs((e / kk - t) / (s / kk)) <= 1)
                r.update(covered_68=cov, coverage_68_all=cov / len(rows))
            out.append(r)
    return out


def _series_curve(r, npts):
    """One series x method's rows ``r``: the replicates, the ratios R = estimate / truth and their stated
    errors E = error / truth (replicate x point; NaN where none), the truth per point, the mean curve, its SE,
    the strong points (truth >= 100 photons) and the one free scale (the mean curve's weighted mean over the
    strong points)."""
    reps = sorted(set(x[1] for x in r))
    R = np.full((len(reps), npts), np.nan)
    E = np.full((len(reps), npts), np.nan)
    T = np.zeros(npts)
    for rep, k, est, err, tru in ((x[1], x[2], x[4], x[5], x[6]) for x in r):
        T[k] = tru
        if est is not None and np.isfinite(est):
            R[reps.index(rep), k] = est / tru
            E[reps.index(rep), k] = (err / tru) if err is not None and np.isfinite(err) else np.nan
    mean = np.nanmean(R, axis=0)
    se = np.nanstd(R, axis=0, ddof=1) / np.sqrt(np.sum(np.isfinite(R), axis=0))
    strong = T >= 100
    w = np.where(strong & np.isfinite(mean) & (se > 0), 1 / np.maximum(se, 1e-12) ** 2, 0)
    scale = float(np.sum(w * mean) / np.sum(w)) if np.sum(w) > 0 else math.nan
    return reps, R, E, T, mean, se, strong, scale


def series_score(rows, ks, sconds, methods):
    """Per series × method: the mean curve over replicates divided by the
    truth, normalised by one free scale (weighted to the strong points);
    the worst point and χ²/dof of the per-replicate ratios."""
    out, curves = [], []
    for name, sc in sconds.items():
        for m in methods:
            r = [x for x in rows if x[0] == name and x[3] == m]
            if not r:
                continue
            npts = len(sc.qz)
            reps, R, E, T, mean, se, strong, scale = _series_curve(r, npts)
            fails = int(np.isnan(R).sum())
            ratio = mean / scale
            worst = float(np.nanmax(np.abs(ratio[strong] - 1))) if strong.any() else math.nan
            chi = (ratio - 1) / (se / scale)
            chi2 = float(np.nansum(chi[strong] ** 2) / max(np.sum(strong) - 1, 1))
            out.append(dict(series=name, method=m, failed=fails, scale=scale, worst=worst, chi2_dof=chi2,
                            reps=len(reps)))
            for k in range(npts):
                curves.append(dict(series=name, method=m, qz=sc.qz[k], truth=T[k], ratio=ratio[k], se=se[k] / scale))
    return out, curves


SERIES_ROBUST_COLUMNS = ('series', 'method', 'reps', 'n_pull', 'pull_mean', 'pull_sd', 'median_pull',
                         'robust_pull_sd')


def series_robust(rows, sconds, methods):
    """Honest errors per point of each XFNTR curve (``--robust``, written to
    ``series_robust.csv``; series_scores.csv is not changed by it). Per
    series x method, the pulls of every replicate's strong points (truth >=
    100 photons, as ``series_score``) after the same free scale s:
    (estimate / truth - s) / (error / truth), that is the point's ratio
    after the scale less 1 over its stated error after the scale.

    - ``n_pull``: the pulls (replicates x strong points with a number);
    - ``pull_mean``, ``pull_sd``: their mean and SD;
    - ``median_pull``, ``robust_pull_sd``: their median and 1.4826 x their
      median absolute deviation (the SD for normal pulls, without the
      outliers' pull).

    Only where every strong point with a number has a finite, positive
    error, at least 3 of them and a finite scale; else those columns are
    blank. Every row has every column."""
    out = []
    for name, sc in sconds.items():
        for m in methods:
            r = [x for x in rows if x[0] == name and x[3] == m]
            if not r:
                continue
            reps, R, E, T, mean, se, strong, scale = _series_curve(r, len(sc.qz))
            row = dict.fromkeys(SERIES_ROBUST_COLUMNS)
            row.update(series=name, method=m, reps=len(reps))
            Rs, Es = R[:, strong], E[:, strong]
            have = np.isfinite(Rs)
            ok = np.isfinite(Es[have]) & (Es[have] > 0)
            row['n_pull'] = int(have.sum()) if ok.all() else 0
            if np.isfinite(scale) and scale > 0 and ok.all() and have.sum() >= 3:
                pull = (Rs[have] - scale) / Es[have]
                med = float(np.median(pull))
                row.update(pull_mean=float(pull.mean()), pull_sd=float(pull.std(ddof=1)), median_pull=med,
                           robust_pull_sd=float(1.4826 * np.median(np.abs(pull - med))))
            out.append(row)
    return out


def write_csv(path, rows):
    if not rows:
        return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: ('%.6g' % v if isinstance(v, float) else v) for k, v in r.items()})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--design', default='all', help='all, conditions or series')
    ap.add_argument('--replicates', type=int, default=100)
    ap.add_argument('--series-replicates', type=int, default=40)
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--methods', default='all')
    ap.add_argument('--conditions', default=None, help='comma-separated names (default: all)')
    ap.add_argument('--chunk', type=int, default=10, help='replicates per task')
    ap.add_argument('--seed-index', default='full', choices=('full', 'filtered'),
                    help="'full' (default): seed each condition by its place in the full design, so a slice reproduces the full run; 'filtered': by its place in the asked-for list, as the tool did before 2026-11-29 (to remake a committed run that was itself a subset)")
    ap.add_argument('--rows', action='store_true', help='also write estimates.csv: every estimate (tens of MB)')
    ap.add_argument('--honest', action='store_true',
                    help='also write honest.csv: the failure rate and the 68 %% coverage over every spectrum, a refused '
                         'one counted as not covered (honest_score; no other file changes with it)')
    ap.add_argument('--robust', action='store_true',
                    help='also write robust.csv: medians, robust pull spread and 68 %% coverage per condition x method, '
                         'and series_robust.csv: the pull SD per XFNTR curve x method, plain and robust '
                         '(scores.csv, series_scores.csv and the other files are the same with or without it)')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    methods = list(METHODS) if a.methods == 'all' else a.methods.split(',')
    methods, notes = available(methods)
    conds = conditions()
    sconds = series_conditions()
    if a.conditions:
        want = set(a.conditions.split(','))
        conds = {k: v for k, v in dict(conds, **tail_conditions()).items() if k in want}   # real tails by name only
        sconds = {k: v for k, v in sconds.items() if k in want}
    if a.design == 'series':
        conds = {}
    if a.design == 'conditions':
        sconds = {}
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_shootout %s: %d conditions, %d series, methods %s, %d replicates (%d for series), %d jobs'
        % (time.strftime('%Y-%m-%d %H:%M:%S'), len(conds), len(sconds), ','.join(methods), a.replicates,
           a.series_replicates, a.jobs))
    for n in notes:
        say(n)
    t0 = time.time()
    allc = dict(conds)
    allc.update({k: v.cond for k, v in sconds.items()})
    ks = {}
    with ProcessPoolExecutor(a.jobs) as ex:
        for name, k in ex.map(calibrate, allc.keys(), allc.values(), [methods] * len(allc)):
            ks[name] = k
        say('calibrated %d conditions in %.0f s' % (len(ks), time.time() - t0))
        futs = []
        # each condition is seeded by its place in the full list, not in the asked-for one,
        # so a run of a few conditions draws the same spectra as the full run
        for fi, (name, c) in enumerate(conds.items()):
            ci = condition_index(name) if a.seed_index == 'full' else fi
            for start in range(0, a.replicates, a.chunk):
                futs.append(ex.submit(run_block, (name, c, methods, range(start, min(start + a.chunk, a.replicates)), ci)))
        for fi, (name, sc) in enumerate(sconds.items()):
            ci = series_index(name) if a.seed_index == 'full' else fi
            for start in range(0, a.series_replicates, max(1, a.chunk // 2)):
                futs.append(ex.submit(run_series, (name, sc, methods,
                                                   range(start, min(start + max(1, a.chunk // 2), a.series_replicates)), ci)))
        est, ser = [], []
        done = 0
        for f in as_completed(futs):
            rows = f.result()
            if rows and len(rows[0]) == 8 and rows[0][0] in sconds:
                ser += rows
            else:
                est += rows
            done += 1
            if done % max(1, len(futs) // 20) == 0:
                say('%d/%d tasks, %.0f s' % (done, len(futs), time.time() - t0))
    crow = [dict(condition=n, factor=c.factor, target=c.target, describe=c.describe, line_kev=c.line,
                 fwhm_kev=c.fwhm, box=c.box, series=c.series, beam_kev=c.beam.energy, compton=c.compton,
                 fit_range='%.2f-%.2f' % c.fit_range()) for n, c in conds.items()]
    write_csv(os.path.join(a.out, 'conditions.csv'), crow)
    write_csv(os.path.join(a.out, 'calibration.csv'),
              [dict(condition=n, method=m, k=v[0], seconds=v[1]) for n, d in ks.items() for m, v in d.items()])
    if a.rows:
        write_csv(os.path.join(a.out, 'estimates.csv'),
                  [dict(condition=r[0], rep=r[1], spectrum=r[2], method=r[3], estimate=r[4], error=r[5], truth=r[6],
                        sec=r[7]) for r in est])
    sc = score(est, ks, conds, methods)
    write_csv(os.path.join(a.out, 'scores.csv'), sc)
    if a.robust:
        write_csv(os.path.join(a.out, 'robust.csv'), robust_score(est, ks, conds, methods))
    if a.honest:
        write_csv(os.path.join(a.out, 'honest.csv'), honest_score(est, ks, conds, methods))
    if sconds:
        sv, curves = series_score(ser, ks, sconds, methods)
        write_csv(os.path.join(a.out, 'series_scores.csv'), sv)
        write_csv(os.path.join(a.out, 'series.csv'), curves)
        if a.robust:
            write_csv(os.path.join(a.out, 'series_robust.csv'), series_robust(ser, sconds, methods))
    say('done in %.0f s' % (time.time() - t0))
    log.close()


if __name__ == '__main__':
    main()
