"""The detector's width measured from the run (#459), and the sum-fit rule (#441, #446) judged again
with it. Synthetic and public data only (``docs/studies/run_width/``).

    python -m fitstudies.run_width measure [--jobs 8]
    python -m fitstudies.run_width run --out DIR [--fitcore REV] [--width run|default] [--jobs 8]
    python -m fitstudies.run_width run --out DIR --fitcore REV --width default --noise KEV --cases model [--jobs 8]
    python -m fitstudies.run_width figures --runs main=DIR,main_run=DIR,rule=DIR,rule_run=DIR

Run from the repository root, in the fitting environment.

**Part A, the measurement** (``measure``; writes ``measure_blanks.csv``, ``measure_synthetic.csv`` and
``measure_lines.csv`` into the study's folder): ``lss_core.fitcore.fluorescence.measure_noise`` on

- the public real blanks of ``tests/reference/mca_scatter`` (their whole spectra, σ = √counts), against the elastic FWHM of
  mca_scatter's full model of each (``docs/studies/mca_scatter/scatter_fits.csv``: fitted over 3 keV with the
  Compton profile of the scattering angle, tails, shelf and escape; Fano fixed at 0.115), and the default model's
  width (noise 0.12 keV) against the same; with curve_fit's covariance error beside the profile's, the profile's
  error again with the width held 10 and 20 % off (``fwhm_stat_err_p10``, ``_p20``), and the blank's own Fano
  factor where ``quantities.csv`` has one;
- the bench's synthetic spectra (``synthetic.mca``: water's Compton shells, a tail, a shelf, the escape) of known
  width: beams 6.1, 7.2, 9.2 and 10 keV, 2θ 75, 90 and 120°, noise 0.08, 0.12 and 0.20 keV, tails 0, 0.03 and 0.1
  (decay 0.4 keV), Compton/Rayleigh 0.8 and 2, and 2e4, 2e5 and 2e6 elastic photons (648 spectra, seeds
  ``[459, i]``), with curve_fit's covariance error beside the profile's;
- known lines beside the elastic (``lines_grid``, ``_lines_one``: Zn Kβ under a 10 keV beam's Compton peak, Fe Kβ
  0.8 detector widths under a 7.2 keV beam, a line at 9.9 keV on a 10 keV elastic, La L under a 6.1 keV beam),
  fitted, left out, or their channels left out;
- the Compton profile's shape (``compton_grid``, ``_compton_one``; ``measure_compton.csv``): the generator's water
  shells against its hydrogenic profile (FWHM 0.19 keV × E/10 keV), 6.1 and 10 keV, 90 and 120°.

**Part B, the options again** (``run``, once per code; ``figures`` reads the four runs): Fit lines
(``fit_line_series``: the box ±2 widths of the default model about Cu Kα at 8.05 keV, a quadratic background,
Poisson weights, the escape stripped; XeRay's fits beside left out) on series of 10 spectra, each of

- the scatter of a 10 keV beam at 90° (2e4 elastic photons, Compton/Rayleigh 2, water's shells) seen by a
  detector of noise ``noise`` (Fano 0.115, tail 0.03 of decay 0.4 keV, shelf 0.005, the escape at Reed's), from
  ``synthetic.mca``, on 7.0 to 10.6 keV;
- the old study's curved background under the line (200 counts per 0.01 keV channel at the line, ×(1 + (ΔE/0.4
  keV)²), tapered to 0 from 0.6 to 0.9 keV off the line, so that the elastic stands on its own scatter);
- a Gaussian line of ``counts`` photons at 8.05 keV, ``wide`` × the detector's width there.

The cases (``CASES``): the detector as the default model (noise 0.12 keV) and the line at its width; the detector
1.4 × the model's width at the line (noise ``NOISE_WIDE``; its elastic 1.36 × the model's) and the line at its width;
the detector as the model and the line alone 1.4 × its width. 600, 1500 and 6000 photons per spectrum, 200 series each
(seeds ``[459, 2, case, counts, rep]``), and no line on each of the first two detectors (120 series each).

And the real blanks of the held rule's study (``fitstudies.xrf_blanks``' design: the ten clean public blanks, their
lines, box backgrounds of 1000 and 3000 counts, lines of 0, 0.1, 0.3, 1 and 3 × those counts; 3 series each, its
seeds, so the same spectra): each spectrum the whole blank thinned, its elastic too, and the line drawn with the
blank's measured detector (its noise and its own Fano factor). Fit lines as there (a Gaussian, the escape stripped),
the noise not set. The truth: the line's photons × the reading of the same kind of fit on a noiseless twin (the
sum's free width; or, for a series that falls back, fixed at the drawn line's own width), so a reading at the true
width reads 0 and one at a wrong width shows as an error.

The codes: ``--fitcore`` the revision (the working tree's by default; the held rule's revision for the rule), ``--width
run`` passes the beam energy, so the noise is measured from the run, ``default`` does not (noise 0.12 keV, as the
reader does today unless the user sets it). Where the held rule's code falls back by its χ² test alone, Fit lines is
run again in the same code with the check off (``_sum_line``): the sum's own line, read as main would read it, for
option 3 (``widened``); its time is not in ``seconds``.

**What is kept**: per series (``series.csv``) whether it fell back and why, the sum's line, the noise used and
where from, the measured FWHM, the mean reading over the truth less 1, and for a χ²-only fallback the sum's line's
FWHM over the detector's (``sum_ratio``) and its mean reading over its truth less 1; per spectrum (``spectra.csv``)
the area, its error, ``width_err`` and the sum's line's area (``sum_area``) where read. The synthetic truth is the
line's photons × the channel width (keV).
"""
import os
import sys

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')
if os.environ.get('RUN_WIDTH_FITCORE'):             # a revision's fitcore, first on the path (``--fitcore``)
    sys.path.insert(0, os.environ['RUN_WIDTH_FITCORE'])

import argparse                                  # noqa: E402
import csv                                       # noqa: E402
import glob                                      # noqa: E402
import itertools                                 # noqa: E402
import math                                      # noqa: E402
import shutil                                    # noqa: E402
import subprocess                                # noqa: E402
import tarfile                                   # noqa: E402
import tempfile                                  # noqa: E402
import time                                      # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402

import numpy as np                               # noqa: E402

STUDY = os.path.join('docs', 'studies', 'run_width')
LINE, BEAM, ANGLE = 8.05, 10.0, 90.0
E_LO, E_HI = 7.0, 10.6
ELASTIC, COMPTON_RATIO = 2e4, 2.0
DETECTOR = dict(fano=0.115, tail=0.03, tail_slope=0.4, shelf=0.005, escape=1.0)
BG, BG_CURVE, BG_FLAT, BG_ZERO = 200.0, 0.4, 0.6, 0.9      # counts per channel at the line; keV
COUNTS = (600, 1500, 6000)
SERIES, REPS, NOLINE_REPS = 10, 200, 120
BLANK_REPS = 3


def _noise_wide():
    """The noise (keV) of a detector 1.4 × the default model's width at the line (Fano 0.115)."""
    from lss_core.fitcore import fluorescence as fluo
    fw = 1.4 * fluo.detector_fwhm(LINE, 0.12)
    return math.sqrt(fw ** 2 - 8 * math.log(2) * fluo.SI_EPS_KEV * fluo.SI_FANO * LINE)


NOISE_WIDE = 0.2149                              # keV (_noise_wide(), rounded; a test checks it)
CASES = (('model', 0.12, 1.0), ('detector_wide', NOISE_WIDE, 1.0), ('line_wide', 0.12, 1.4))
CASE_LABELS = {'model': 'detector as the model, line at its width',
               'detector_wide': 'detector 1.4x the model (elastic 1.36x), line at its width',
               'line_wide': 'detector as the model, line alone 1.4x its width'}


# ---- Part A: the measurement ---------------------------------------------------------------------------------------

def _synthetic_one(args):
    import warnings
    warnings.simplefilter('ignore')
    from synthetic import mca
    from lss_core.fitcore import fluorescence as fluo
    i, e0, ang, noise, tail, ratio, n = args
    rng = np.random.default_rng([459, i])
    det = mca.Detector(noise=noise, fano=0.115, tail=tail, tail_slope=0.4, shelf=0.01)
    beam = mca.Beam(energy=e0, angle=ang, compton_ratio=ratio, compton_model='shells')
    s = mca.spectrum({}, elastic=n, beam=beam, detector=det, background=20.0 * n / 2e6)
    y = s.draw(rng).astype(float)
    m = fluo.measure_noise(s.energy, y, e0, np.sqrt(np.maximum(y, 1)))
    return dict(beam_kev=e0, angle_deg=ang, noise_kev=noise, tail=tail, compton_ratio=ratio, elastic=n,
                true_fwhm=repr(det.fwhm(e0)), fwhm=repr(m['fwhm']), fwhm_err=repr(m['fwhm_err']),
                fwhm_stat_err=repr(m['fwhm_stat_err']), noise=repr(m['noise_kev']), chi2_dof=repr(m['chi2_dof']),
                used=int(m['used']), why=m['why'], fwhm_cov_err=repr(m['fwhm_cov_err']))


def synthetic_grid():
    return list(itertools.product((6.1, 7.2, 9.2, 10.0), (75.0, 90.0, 120.0), (0.08, 0.12, 0.2), (0.0, 0.03, 0.1),
                                  (0.8, 2.0), (2e4, 2e5, 2e6)))


def measure_blanks():
    """Rows of ``measure_noise`` on each public blank with a row in mca_scatter's fits; ``fano``: the blank's own
    Fano factor from two widths (Ar Kα and the elastic) where ``docs/studies/mca_scatter/quantities.csv`` has one."""
    from fitstudies import xrf_blanks as xb
    from lss_core.fitcore import fluorescence as fluo
    fits = {r['id']: r for r in _read(xb.FITS)}
    fano = {r['example']: r['value'] for r in _read(xb.QUANTITIES) if r['quantity'] == 'fano_from_ArKa_and_elastic'}
    rows = []
    for path in sorted(glob.glob(os.path.join(xb.BLANKS, '*.csv'))):
        b = xb.load_blank(path)
        if b['id'] not in fits:
            continue
        f = fits[b['id']]
        sg = np.sqrt(np.maximum(b['counts'], 1))
        m = fluo.measure_noise(b['energy'], b['counts'], b['beam'], sg)
        wider = {}
        saved = fluo.WIDTH_PROFILE_STEP
        for step in (0.10, 0.20):                     # the profile further out: is the χ² still a parabola there?
            fluo.WIDTH_PROFILE_STEP = step
            try:
                wider['fwhm_stat_err_p%d' % round(100 * step)] = repr(
                    fluo.measure_noise(b['energy'], b['counts'], b['beam'], sg)['fwhm_stat_err'])
            finally:
                fluo.WIDTH_PROFILE_STEP = saved
        rows.append(dict(id=b['id'], beam_kev=b['beam'], readout=b['readout'], scatter_fit_ok=f['fit_ok'],
                         scatter_fwhm=f['elastic_fwhm_keV'], scatter_fwhm_err=f['elastic_fwhm_err_keV'],
                         default_fwhm=repr(fluo.detector_fwhm(b['beam'], 0.12)), fwhm=repr(m['fwhm']),
                         fwhm_err=repr(m['fwhm_err']), fwhm_stat_err=repr(m['fwhm_stat_err']),
                         fwhm_cov_err=repr(m['fwhm_cov_err']), centre=repr(m['centre']),
                         noise=repr(m['noise_kev']), chi2_dof=repr(m['chi2_dof']), used=int(m['used']), why=m['why'],
                         fano=fano.get(b['id'], ''), **wider))
    return rows


# ---- Part A: known lines beside the elastic ----------------------------------------------------------------------
# Each spectrum: a 10 keV beam (7.2 keV for Fe) of 2e5 elastic photons, Compton/Rayleigh 2, water's shells; a detector
# of noise 0.12 keV (Fano 0.115, tail 0.03 of decay 0.4 keV, shelf 0.005); measure_noise run on it several ways
# (``LINE_VARIANTS``): 'fitted' (the family's lines of at least 1 % and the line asked for, as known lines), 'left_out'
# (no lines), 'masked' (Zn Kβ's channels left out, one default-model FWHM either side), 'asked' (the line asked for as
# a known line: the code as it is) and 'fitted_anyway' (the same with LINE_ON_ELASTIC set to 0 for this fit alone:
# what the rule that stops it prevents). The kinds: 'zn', Zn K at 0, 0.5, 1 and 2 × the elastic's photons (Zn Kβ at
# 9.57 keV under the Compton peak), 90°, 24 spectra a level; 'fe', Fe K at 0.25, 0.5 and 1 × under a 7.2 keV beam
# (Fe Kβ at 7.06 keV, 0.8 detector widths under it), 90° and 120°, 16 a level; 'on_elastic', a Gaussian line at 9.9
# keV of 0.25, 0.5 and 1 × the elastic's photons at the detector's width, 90°, 16 a level; 'la' (#459's second
# review, C2), La L under a 6.1 keV beam at 90°, its Lα1 0, 0.5 and 2 × the elastic's photons, every La line (its share
# in ``family_rows('La L', 6.1)``) drawn through the generator's own detector response (the elastic's tail and shelf),
# the line asked for La Lα1 (4.651 keV), 16 a level. Seeds [459, 3, i].
LINE_VARIANTS = {'zn': ('fitted', 'left_out', 'masked'), 'fe': ('fitted', 'left_out'),
                 'on_elastic': ('left_out', 'fitted_anyway', 'asked'), 'la': ('fitted', 'left_out')}
ZN_KB, ON_ELASTIC_KEV, LA_BEAM = 9.572, 9.9, 6.1


def lines_grid():
    out = [('zn', lv, 90.0, r) for lv in (0.0, 0.5, 1.0, 2.0) for r in range(24)]
    out += [('fe', lv, ang, r) for ang in (90.0, 120.0) for lv in (0.25, 0.5, 1.0) for r in range(16)]
    out += [('on_elastic', lv, 90.0, r) for lv in (0.25, 0.5, 1.0) for r in range(16)]
    out += [('la', lv, 90.0, r) for lv in (0.0, 0.5, 2.0) for r in range(16)]     # appended: the seeds above unchanged
    return out


def _with_lines(s, det, rows, photons):
    """The expected counts of spectrum ``s`` with lines [(name, keV, share)] of ``photons`` × share each, drawn
    through the generator's own detector response ``det`` (as it draws the elastic: its tail, shelf and escape)."""
    from synthetic import mca
    lam = np.asarray(s.expected, float).copy()
    a, b, q = s.calib
    ch = np.arange(0.5, len(lam) + 1.0, 1.0)
    acc = {k: np.zeros(len(lam)) for k in ('peak', 'tail', 'shelf', 'escape')}
    mca._response(a + b * ch + q * ch ** 2, [e for _, e, _ in rows], [photons * i for _, _, i in rows], det, acc)
    return lam + sum(acc.values())


def _lines_one(args):
    import warnings
    warnings.simplefilter('ignore')
    from synthetic import mca
    from lss_core.fitcore import fluorescence as fluo
    i, kind, level, ang, rep = args
    rng = np.random.default_rng([459, 3, i])
    det = mca.Detector(noise=0.12, fano=0.115, tail=0.03, tail_slope=0.4, shelf=0.005)
    e0 = {'fe': 7.2, 'la': LA_BEAM}.get(kind, BEAM)
    beam = mca.Beam(energy=e0, angle=ang, compton_ratio=COMPTON_RATIO, compton_model='shells')
    el = 2e5
    family, asked = {'zn': ('Zn K', 8.639), 'fe': ('Fe K', 6.404), 'on_elastic': (None, ON_ELASTIC_KEV),
                     'la': ('La L', 4.651)}[kind]
    elem = family.split()[0] if family and kind != 'la' else None      # the generator draws K lines only
    s = mca.spectrum({elem: level * el} if elem and level > 0 else {}, elastic=el, beam=beam, detector=det,
                     background=2.0)
    e = np.asarray(s.energy, float)
    lam = np.asarray(s.expected, float)
    if kind == 'la' and level > 0:                   # La's Lα1 ``level`` × the elastic, the others in their shares
        rows = fluo.family_rows(family, e0)
        top = max(i for _, _, i in rows)
        lam = _with_lines(s, det, [(n, en, i / top) for n, en, i in rows], level * el)
    if kind == 'on_elastic':
        step = float(np.median(np.diff(e)))
        sd = det.fwhm(ON_ELASTIC_KEV) / (2 * math.sqrt(2 * math.log(2)))
        lam = lam + level * el * step * np.exp(-0.5 * ((e - ON_ELASTIC_KEV) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
    y = rng.poisson(lam).astype(float)
    sg = np.sqrt(np.maximum(y, 1))
    known = [asked] + ([en for _, en, f in fluo.family_rows(family, e0) if f >= 0.01] if family else [])
    rows = []
    for v in LINE_VARIANTS[kind]:
        kw = dict(fitted=dict(lines=known), left_out={}, masked=dict(mask=[(ZN_KB, fluo.detector_fwhm(ZN_KB))]),
                  asked=dict(lines=(asked,)), fitted_anyway=dict(lines=(asked,)))[v]
        saved = fluo.LINE_ON_ELASTIC
        if v == 'fitted_anyway':
            fluo.LINE_ON_ELASTIC = 0.0
        try:
            m = fluo.measure_noise(e, y, e0, sg, **kw)
        finally:
            fluo.LINE_ON_ELASTIC = saved
        rows.append(dict(kind=kind, level=level, angle_deg=ang, rep=rep, variant=v, beam_kev=e0,
                         true_fwhm=repr(det.fwhm(e0)), fwhm=repr(m['fwhm']), fwhm_err=repr(m['fwhm_err']),
                         used=int(m['used']), why=m['why']))
    return rows


# ---- Part A: the Compton profile's shape ---------------------------------------------------------------------------
# #459's second review (C1, C2, S6): at 6.1 keV and 90° the Compton peak sits 0.07 keV under the elastic, and the
# measurement there reads the bench's spectra 3 to 5 % wide. The same spectrum (noise 0.12 keV, tail 0.03 of decay 0.4
# keV, shelf 0.005, 2e5 elastic photons, Compton/Rayleigh 2, background 2) with the generator's two Compton profiles:
# water's shells (the bench's) and its hydrogenic profile, FWHM 0.19 keV × E/10 keV (the scale measure_noise starts
# its Doppler width from); 6.1 and 10 keV, 90 and 120°, 16 a cell, seeds [459, 6, i].
def compton_grid():
    return [(p, e0, ang, r) for p in ('shells', 'hydrogenic') for e0 in (LA_BEAM, BEAM) for ang in (90.0, 120.0)
            for r in range(16)]


def _compton_one(args):
    import warnings
    warnings.simplefilter('ignore')
    from synthetic import mca
    from lss_core.fitcore import fluorescence as fluo
    i, profile, e0, ang, rep = args
    det = mca.Detector(noise=0.12, fano=0.115, tail=0.03, tail_slope=0.4, shelf=0.005)
    beam = mca.Beam(energy=e0, angle=ang, compton_ratio=COMPTON_RATIO, compton_model=profile,
                    compton_fwhm=0.19 * e0 / 10.0)
    s = mca.spectrum({}, elastic=2e5, beam=beam, detector=det, background=2.0)
    y = s.draw(np.random.default_rng([459, 6, i])).astype(float)
    m = fluo.measure_noise(s.energy, y, e0, np.sqrt(np.maximum(y, 1)))
    return dict(profile=profile, beam_kev=e0, angle_deg=ang, rep=rep, true_fwhm=repr(det.fwhm(e0)),
                fwhm=repr(m['fwhm']), fwhm_err=repr(m['fwhm_err']), used=int(m['used']), why=m['why'])


def cmd_measure(a):
    import warnings
    warnings.simplefilter('ignore')
    os.makedirs(STUDY, exist_ok=True)
    t0 = time.time()
    blanks = measure_blanks()
    _write(os.path.join(STUDY, 'measure_blanks.csv'), blanks)
    grid = synthetic_grid()
    with ProcessPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(_synthetic_one, [(i,) + g for i, g in enumerate(grid)], chunksize=4))
        lines = [r for got in ex.map(_lines_one, [(i,) + g for i, g in enumerate(lines_grid())], chunksize=4)
                 for r in got]
        comp = list(ex.map(_compton_one, [(i,) + g for i, g in enumerate(compton_grid())], chunksize=4))
    _write(os.path.join(STUDY, 'measure_synthetic.csv'), rows)
    _write(os.path.join(STUDY, 'measure_lines.csv'), lines)
    _write(os.path.join(STUDY, 'measure_compton.csv'), comp)
    print('measured: %d blanks, %d synthetic spectra, %d fits beside known lines, %d Compton-profile spectra in %.0f s'
          % (len(blanks), len(rows), len(lines), len(comp), time.time() - t0))


# ---- Part B: one code's series ----------------------------------------------------------------------------------

_SCATTER = {}


def scatter(noise):
    """(energy axis, expected scatter counts) on E_LO..E_HI of the detector of ``noise`` (cached)."""
    if noise not in _SCATTER:
        from synthetic import mca
        det = mca.Detector(noise=noise, **DETECTOR)
        beam = mca.Beam(energy=BEAM, angle=ANGLE, compton_ratio=COMPTON_RATIO, compton_model='shells')
        s = mca.spectrum({}, elastic=ELASTIC, beam=beam, detector=det)
        w = (s.energy >= E_LO) & (s.energy <= E_HI)
        _SCATTER[noise] = (np.asarray(s.energy, float)[w], np.asarray(s.expected, float)[w])
    return _SCATTER[noise]


def background(e):
    """The old study's curved background under the line (counts per channel), tapered to 0 away from it."""
    d = np.abs(e - LINE)
    taper = np.where(d <= BG_FLAT, 1.0, np.where(d >= BG_ZERO, 0.0,
                                                 np.cos(0.5 * np.pi * (d - BG_FLAT) / (BG_ZERO - BG_FLAT)) ** 2))
    return BG * (1 + ((e - LINE) / BG_CURVE) ** 2) * taper


def series(rng, noise, wide, counts, n=SERIES):
    """``n`` spectra (energy, counts, σ) of one series (module docstring)."""
    from lss_core.fitcore import fluorescence as fluo
    e, sc = scatter(noise)
    step = float(np.median(np.diff(e)))
    sd = wide * fluo.detector_fwhm(LINE, noise) / (2 * math.sqrt(2 * math.log(2)))
    lam = sc + background(e) + counts * step * np.exp(-0.5 * ((e - LINE) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))
    return [np.column_stack([e, y, np.sqrt(np.maximum(y, 1))]) for y in (rng.poisson(lam).astype(float)
                                                                       for _ in range(n))]


def box_options():
    from lss_core.fitcore import fluorescence as fluo, peaks
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw))


def cases():
    out = []
    for k, (name, noise, wide) in enumerate(CASES):
        for counts in COUNTS:
            out += [(name, counts, rep) for rep in range(REPS)]
        if wide == 1.0:
            out += [(name, 0, rep) for rep in range(NOLINE_REPS)]
    from fitstudies import xrf_blanks as xb
    out += [('real_blank', name, rep) for name in xb.design() for rep in range(BLANK_REPS)]
    return out


def _no_xeray(*a, **k):
    from lss_core.fitcore import fluorescence as fluo
    nan = float('nan')
    return fluo.XeRayFit(nan, nan, nan, nan, nan, nan, (nan, nan), False, 'not run (run_width)', nan)


_BLANKS = {}


def _blank(name):
    """(BlankCond, its spectrum, its options, its factors {fit, fallback}) of a blank condition, cached: the held
    rule's study's (fitstudies/sum_fit_choice.py in the held commit cd87a6d, not on this branch while the rule is held;
    ``git show cd87a6d:fitstudies/sum_fit_choice.py``), the fallback's factor at the drawn line's own width (the blank's
    measured noise and its own Fano factor, as the line was drawn), so that a reading at the true width reads 0."""
    if name not in _BLANKS:
        import dataclasses
        from fitstudies import xrf_blanks as xb, xrf_shootout as xs
        from lss_core.fitcore import fluorescence as fluo, peaks
        bc = xb.design((name.split('|')[0],))[name]
        spec = bc.spectra()
        o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(bc.cond.line,),
                             x_range=bc.cond.box_range())
        noise = bc.cond.detector.noise
        tw = bc.cond.twin().spectrum()
        twin = [xs._normalise(tw.expected.copy(), tw.calib) for _ in range(3)]
        fw = bc.cond.detector.fwhm(bc.cond.line)       # the line's own width: the blank's noise and Fano
        k = {}
        for kind, oo in (('fit', o), ('fallback', dataclasses.replace(o, fwhm=fw, fix_centres=True))):
            b = fluo.fit_line_series(twin, oo, noise_kev=noise, credible=False, limits_when_refused=False,
                                     noise_set=True)
            k[kind] = b['each'][0].peaks[b['j']].area / xs.TWIN_PHOTONS if b['each'] else float('nan')
        _BLANKS[name] = (bc, spec, o, k)
    return _BLANKS[name]


def _by_chi2(b):
    """True where Fit lines' result ``b`` fell back by the held rule's χ² test alone (its sum's line passed the
    width and centre check): only the held rule's code says 'lowers its chi2'."""
    return 'lowers its chi2' in (b['fallback'] or '')


def _sum_line(fit, data, o, kw):
    """The sum's own line where the held rule fell back by its χ² test alone: Fit lines again in the same code with
    ``credible=False`` (no check, so no χ² test: the sum's line, from the same grid of starts, read as main would
    read it). (its FWHM over the detector's width there, [each spectrum's area]); (nan, []) where it gives none."""
    from lss_core.fitcore import fluorescence as fluo
    s = fit(data, o, credible=False, limits_when_refused=False, **kw)
    if not s['each'] or s['j'] is None:
        return float('nan'), []
    nz = (s.get('noise') or {}).get('kev', 0.12)
    p = s['ref'].peaks[s['j']]
    return float(p.fwhm) / fluo.detector_fwhm(o.centres[0], nz), [float(r.peaks[s['j']].area) for r in s['each']]


def _series_row(b, truth_of, case, counts, rep, dt, extra=None, sum_line=None, truth_line=None):
    """(series row, [spectrum rows]) of Fit lines' result ``b``; ``truth_of``: the truth, or a function of whether
    the series fell back giving it; ``sum_line``: ``_sum_line``'s result where the held rule fell back by its χ²
    test alone (else None), against ``truth_line`` (the truth of a reading with the sum's line)."""
    j, ref = b['j'], b['ref']
    fell = bool(b['fallback'])
    truth = truth_of(fell) if callable(truth_of) else truth_of
    we = b.get('width_err') or [0.0] * len(b['each'])
    areas = [r.peaks[j].area for r in b['each']]
    errs = [r.peaks[j].area_err for r in b['each']]
    ratio, sums = sum_line if sum_line is not None else (float('nan'), [])
    sp = [dict(case=case, counts=counts, rep=rep, spectrum=i, area=repr(float(a)), area_err=repr(float(e)),
               width_err=repr(float(w)), sum_area=repr(sums[i]) if i < len(sums) else '')
          for i, (a, e, w) in enumerate(zip(areas, errs, we))]
    nz = b.get('noise') or {}
    m = nz.get('measured') or {}
    p = ref.peaks[j] if (j is not None and ref.peaks) else None
    words = b['fallback'] or b['refused'] or ''
    row = dict(case=case, counts=counts, rep=rep, truth=repr(truth), fallback=int(fell),
               why=('delta_chi2' if 'lowers its chi2' in words else 'width' if 'keV wide' in words else
                    'centre' if 'keV from the' in words else 'no_line' if 'no line in the sum' in words else
                    'other' if words else ''),
               fwhm=repr(float(p.fwhm)) if p else '', noise_kev=repr(nz.get('kev', 0.12)),
               noise_source=nz.get('source', 'default'), measured_fwhm=repr(m.get('fwhm')) if m else '',
               measured_why=m.get('why', '') if m else '',
               mean_rel=repr(float(np.mean(areas)) / truth - 1) if truth > 0 and areas else '',
               sum_ratio=repr(ratio) if sums else '',
               sum_mean_rel=repr(float(np.mean(sums)) / truth_line - 1) if truth_line and sums else '',
               n=len(areas), seconds='%.3f' % dt, **(extra or {}))
    return row, sp


def run_blank(case, width):
    """One real-blank series (module docstring)."""
    from fitstudies import xrf_blanks as xb, xrf_shootout as xs
    from lss_core.fitcore import fluorescence as fluo
    _, name, rep = case
    bc, spec, o, k = _blank(name)
    rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
    data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
    photons = xb.mm.family_photons(spec, bc.cond.target) if bc.photons > 0 else 0.0
    kw = dict(beam_kev=bc.cond.beam.energy, strip_escapes=True) if width == 'run' else dict(strip_escapes=True)
    t0 = time.time()
    b = fluo.fit_line_series(data, o, limits_when_refused=False, **kw)
    dt = time.time() - t0
    sl = _sum_line(fluo.fit_line_series, data, o, kw) if _by_chi2(b) else None
    # the truth: the line's photons x the reading of the same kind of fit on the noiseless twin (the sum's free
    # width; or, where the series fell back, the line's own width)
    return _series_row(b, lambda fell: k['fallback' if fell else 'fit'] * photons, 'real_blank', bc.ratio,
                       '%s|%d' % (name, rep), dt, extra=dict(blank=name), sum_line=sl,
                       truth_line=k['fit'] * photons)


def run_series(case, width, set_noise=None):
    """One series of Fit lines (module docstring); ``set_noise`` (keV): the noise set by the user at that value
    instead (``--noise``: the held rule at the run's median noise, to test the cause of its cost)."""
    from lss_core.fitcore import fluorescence as fluo
    if case[0] == 'real_blank':
        return run_blank(case, width)
    name, counts, rep = case
    k = [c[0] for c in CASES].index(name)
    _, noise, wide = CASES[k]
    data = series(np.random.default_rng([459, 2, k, counts, rep]), noise, wide, counts)
    step = float(np.median(np.diff(data[0][:, 0])))
    truth = counts * step
    kw = dict(beam_kev=BEAM) if width == 'run' else {}
    if set_noise:
        kw = dict(noise_kev=set_noise, noise_set=True)
    o = box_options()
    t0 = time.time()
    b = fluo.fit_line_series(data, o, limits_when_refused=False, **kw)
    dt = time.time() - t0
    sl = _sum_line(fluo.fit_line_series, data, o, kw) if _by_chi2(b) else None
    return _series_row(b, truth, name, counts, rep, dt, sum_line=sl, truth_line=truth)


def _block(args):
    import warnings
    warnings.filterwarnings('ignore')
    cs, width, set_noise = args
    from lss_core.fitcore import fluorescence as fluo
    fluo.xeray_fit = _no_xeray
    return [run_series(c, width, set_noise) for c in cs]


def _extract(rev):
    """A temporary folder holding lss_core, its fitcore with it, at the reader's git revision ``rev``."""
    d = tempfile.mkdtemp(prefix='run_width_')
    tar = os.path.join(d, 'src.tar')
    with open(tar, 'wb') as f:
        subprocess.run(['git', 'archive', rev, 'lss_core'], stdout=f, check=True)
    with tarfile.open(tar) as t:
        t.extractall(d, filter='data')
    os.remove(tar)
    return d


def cmd_run(a):
    os.makedirs(a.out, exist_ok=True)
    tmp = None
    if a.fitcore:
        tmp = _extract(a.fitcore)
        os.environ['RUN_WIDTH_FITCORE'] = tmp
    cs = cases()
    if a.cases:
        cs = [c for c in cs if c[0] in a.cases.split(',')]
    if a.noise and any(c[0] == 'real_blank' for c in cs):
        raise SystemExit('--noise is for the synthetic cases only (give --cases)')
    blocks = [(cs[i:i + 20], a.width, a.noise) for i in range(0, len(cs), 20)]
    t0 = time.time()
    rows, sp = [], []
    with ProcessPoolExecutor(a.jobs) as ex:
        for got in ex.map(_block, blocks):
            for r, s in got:
                rows.append(r)
                sp += s
    _write(os.path.join(a.out, 'series.csv'), rows)
    _write(os.path.join(a.out, 'spectra.csv'), sp)
    with open(os.path.join(a.out, 'run.txt'), 'w', encoding='utf-8') as f:
        f.write('python %s\nfitcore %s\nwidth %s\nseries %d, %.0f s on %d processes\n' % (
            sys.executable, a.fitcore or 'working tree', a.width, len(rows), time.time() - t0, a.jobs))
        if a.noise or a.cases:
            f.write('noise set %s keV\ncases %s\n' % (a.noise or 'no', a.cases or 'all'))
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d series in %.0f s -> %s' % (len(rows), time.time() - t0, a.out))


# ---- tables ---------------------------------------------------------------------------------------------------------

def _write(path, rows):
    fields = list(rows[0])
    for r in rows:
        fields += [k for k in r if k not in fields]
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, restval='')
        w.writeheader()
        w.writerows(rows)


def _read(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


CODES = (('main', 'main as it is:\nnoise 0.12 keV'), ('main_run', 'main, the width\nfrom the run'),
         ('rule', 'the held rule:\nnoise 0.12 keV'), ('rule_run', 'the held rule, the\nwidth from the run'),
         ('rule_run_wide', 'as before, the error\nwidened (option 3)'))


def widened(rule):
    """The held study's option 3 on the held rule's run ``rule`` (series rows, spectrum rows): where a series fell
    back by the rule's χ² test alone (its sum's line passed the width and centre check: why 'delta_chi2') and the
    sum's fitted line is wider than the detector's width there (``sum_ratio`` above 1), each spectrum's
    ``width_err`` gets, in quadrature, the distance between the series' two mean readings: at the detector's width
    (``area``) and with the sum's own line (``sum_area``, read in the same run and code, ``_sum_line``). Every
    other series is as the rule's run read it. No reading moves."""
    rs, rp = rule
    key = lambda r: (r['case'], r['counts'], r['rep'])                       # noqa: E731
    mean = {}
    for r in rp:
        if r.get('sum_area', '') != '':
            m = mean.setdefault(key(r), ([], []))
            m[0].append(_f(r['area']))
            m[1].append(_f(r['sum_area']))
    grow = {key(r): abs(np.mean(mean[key(r)][0]) - np.mean(mean[key(r)][1])) for r in rs
            if r['why'] == 'delta_chi2' and _f(r.get('sum_ratio')) > 1 and key(r) in mean}
    spec = [dict(r, width_err=repr(math.hypot(_f(r['width_err']), grow.get(key(r), 0.0)))) for r in rp]
    return rs, spec, len(grow)


def options_table(runs):
    """[row] per (case, counts, code): series, median error of the series' mean reading, coverage (share of
    spectra with |area − truth| < √(area_err² + width_err²)), series read from the sum's line, noise used (median),
    series measured from the run, and (the held rule's runs) series that fell back by the χ² test alone and those
    of them whose sum's line was wider than the detector's. With 'rule_run' among ``runs``, 'rule_run_wide'
    (``widened``) too, with the series whose error it widened."""
    out = []
    loaded = {code: (_read(os.path.join(folder, 'series.csv')), _read(os.path.join(folder, 'spectra.csv')))
              for code, folder in runs.items()}
    if 'rule_run' in loaded:
        loaded['rule_run_wide'] = widened(loaded['rule_run'])[:2]
    for code, (ser, spec) in loaded.items():
        truth = {(r['case'], r['counts'], r['rep']): _f(r['truth']) for r in ser}
        by = {}
        for r in ser:
            by.setdefault((r['case'], float(r['counts'])), []).append(r)
        cov = {}
        for s in spec:
            t = truth[(s['case'], s['counts'], s['rep'])]
            e = math.hypot(_f(s['area_err']), _f(s['width_err']))
            cov.setdefault((s['case'], float(s['counts'])), []).append(abs(_f(s['area']) - t) < e)
        for key, rs in by.items():
            rel = [_f(r['mean_rel']) for r in rs if r['mean_rel'] != '']
            chi2 = [r for r in rs if r['why'] == 'delta_chi2']
            out.append(dict(code=code, case=key[0], counts=key[1], series=len(rs),
                            median_error=float(np.median(rel)) if rel else float('nan'),
                            coverage=float(np.mean(cov[key])), from_line=sum(1 - int(r['fallback']) for r in rs),
                            noise=float(np.median([_f(r['noise_kev']) for r in rs])),
                            from_run=sum(r['noise_source'] == 'run' for r in rs), by_chi2=len(chi2),
                            by_chi2_wider=sum(_f(r.get('sum_ratio')) > 1 for r in chi2),
                            seconds=float(np.mean([_f(r['seconds']) for r in rs]))))
    return out


# ---- figures -----------------------------------------------------------------------------------------------------

def check_layout(fig, name):
    """Refuse (SystemExit) a figure in which two texts overlap or a text runs off the figure; say which."""
    import matplotlib.text
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    texts = [t for t in fig.findobj(matplotlib.text.Text) if t.get_visible() and t.get_text().strip()]
    boxes = [(t, t.get_window_extent(r)) for t in texts]
    bad = []
    for t, b in boxes:
        if b.x0 < -0.5 or b.y0 < -0.5 or b.x1 > W + 0.5 or b.y1 > H + 0.5:
            bad.append('off the figure: %r' % t.get_text()[:50])
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1], boxes[j][1]
            if a.x0 < b.x1 - 0.5 and b.x0 < a.x1 - 0.5 and a.y0 < b.y1 - 0.5 and b.y0 < a.y1 - 0.5:
                bad.append('overlap: %r / %r' % (boxes[i][0].get_text()[:40], boxes[j][0].get_text()[:40]))
    if bad:
        raise SystemExit('%s not written, its layout fails:\n  %s' % (name, '\n  '.join(bad)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('measure')
    m.add_argument('--jobs', type=int, default=8)
    r = sub.add_parser('run')
    r.add_argument('--out', required=True)
    r.add_argument('--fitcore', default='')
    r.add_argument('--width', choices=('run', 'default'), default='run')
    r.add_argument('--jobs', type=int, default=8)
    r.add_argument('--noise', type=float, default=None, help='keV: the noise set at this value (synthetic cases)')
    r.add_argument('--cases', default='', help='only these cases (CASES names, comma-separated)')
    f = sub.add_parser('figures')
    f.add_argument('--runs', required=True, help='main=DIR,main_run=DIR,rule=DIR,rule_run=DIR')
    a = ap.parse_args(argv)
    if a.cmd == 'measure':
        cmd_measure(a)
    elif a.cmd == 'run':
        cmd_run(a)
    else:
        from fitstudies import run_width_figures
        run_width_figures.make(dict(kv.split('=', 1) for kv in a.runs.split(',')))


if __name__ == '__main__':
    main()
