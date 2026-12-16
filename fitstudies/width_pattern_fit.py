"""Does a periodic pattern in the channel widths need to change Fit lines? (#458.)

The reader's Fit lines runs ``lss_core.fitcore.mca_checks.channel_width_pattern`` on the raw counts' sum and reports what it
finds. The fit is not changed (#458). This study asks whether it should be changed. It runs Fit lines
on synthetic spectra whose channel widths carry a known pattern, beside their pattern-free twins, and compares
three codes against reading the spectra as they are. Synthetic data only.

    python -m fitstudies.width_pattern_fit run --out DIR [--reps 30] [--jobs 12]
    python -m fitstudies.width_pattern_fit report DIR       # docs/studies/width_pattern/: table.csv, clean.csv
    python -m fitstudies.width_pattern_fit figures           # docs/studies/width_pattern/fig1_*.png, numbers.csv

Run from the repository root.

**The spectra** are ``synthetic.mca_widths.make(rep)``: a 10 keV spectrum built like a real one, with Cu K at
xraylib's energies on lines, escapes, tails, Compton and continuum, the detector's noise 0.09 keV FWHM, and every
channel's width 1 + pattern[i mod 4] × drift(i) + e_i.
- The pattern is the module's (+2, −1, −2, +1 %), times 0 (none), 1 or 2.
- The drift is 0.3: the amplitude goes from 0.7 to 1.3 times across the spectrum.
- e_i is a random 0.3 % per channel, the same in the twin.
- The channels are 3, 10 or 20 eV wide (4096, 1229 or 614 of them, 12.3 keV in all).

Each series is 10 Poisson spectra. Its total is chosen so that Fit lines reads 1e3, 1e4, 1e5 or 1e6 counts of Cu Kα
per spectrum on the noise-free twin (its area, in counts × keV, over the channel's keV). The codes of one case fit
the same Poisson draws, so they are compared on the same noise. The draws of different pattern sizes are not paired:
numpy's Poisson sampler falls out of step when the expected counts change, so a difference between pattern sizes
carries both cells' noise. A pattern's exact effect, with no noise, is ``clean.csv``.

**Fit lines** is ``lss_core.fitcore.fluorescence.fit_line_series``, as the reader runs it on a series with a line asked for:
- the box is ±2 detector widths around Cu Kα (``mca_more.main_line``);
- a quadratic background, Poisson weights;
- the detector's noise given (0.09 keV);
- XeRay beside is left out, since it does not change the reader's fit.

**The codes:**
- ``as_is``: the spectra as they are (today's reader).
- ``divided``: when the width test finds a period on the series' raw sum (defaults; classes by array index), every
  spectrum's counts and σ are divided by (1 + the found amplitude of the channel's class). Otherwise as is.
- ``rebinned``: when the test finds period p, every p channels are summed into one (aligned to index 0; σ from
  the summed counts). Otherwise as is.
- ``oracle``: counts and σ divided by the true periodic widths (``truth.periodic``). This is the bound of what a
  correction could do.

**The truth.** It is each code's own reading of the noise-free twin series at the same total. That is the as-is
reading for every code but ``rebinned``, whose summed channels hold p times the counts each, so that its area is
about p times as large; its own reading per count of the twin rebinned the same way (fitted at 1e8 counts, as for
the others) times the total is its truth. ``clean.csv`` gives each code's reading of the noise-free patterned
series over that truth (the pattern's exact effect, no noise). ``series.csv`` gives the Poisson readings:
- the series' mean over truth, less 1, and the counting error of that mean (``mean_err_rel``); the width's error
  (``width_err_rel``), which the 10 spectra share and which does not average down, is given beside it, so a bias
  in units of the counting error alone reads larger, not smaller;
- the pulls (reading − truth) / error, with and without the width's error;
- the 68 % coverage of |pull| < 1;
- the sum fit's χ²/dof, whether the series fell back, and what the width test found.
"""
import os
import sys

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse                                  # noqa: E402
import csv                                       # noqa: E402
import math                                      # noqa: E402
import subprocess                                # noqa: E402
import time                                      # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402

import numpy as np                               # noqa: E402

STUDY = os.path.join('docs', 'studies', 'width_pattern')
CHANNEL_EV = (3, 10, 20)                         # channel widths; the spectrum spans 12.3 keV
SCALES = (0.0, 1.0, 2.0)                         # times synthetic.mca_widths.PATTERN
COUNTS = (1e3, 1e4, 1e5, 1e6)                    # Cu Kα counts per spectrum, as Fit lines reads the noise-free twin
SERIES = 10
CODES = ('as_is', 'divided', 'rebinned', 'oracle')
SEED = 458


def channels_of(ev):
    return int(round(12.288 / (ev / 1000.0)))


def spectrum(rep, ev, scale):
    """The ``WidthSpectrum`` of a case (``rep`` its seed)."""
    from synthetic import mca_widths as mw
    pattern = None if scale == 0 else tuple(scale * np.asarray(mw.PATTERN))
    return mw.make(rep, channels=channels_of(ev), calib=(0.0, ev / 1000.0, 0.0), pattern=pattern)


def line_kev():
    from synthetic import mca_more
    return float(mca_more.main_line('Cu K', 10.0)[0])


def box_options():
    from lss_core.fitcore import fluorescence as fluo, peaks
    from synthetic import mca_widths as mw
    e = line_kev()
    fw = fluo.detector_fwhm(e, mw.DETECTOR_NOISE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(e,), x_range=(e - 2 * fw, e + 2 * fw))


def _arrays(energy, ys):
    return [np.column_stack([energy, y, np.sqrt(np.maximum(y, 1.0))]) for y in ys]


def rebin(energy, ys, p):
    """Every ``p`` channels summed into one (aligned to index 0, a partial block at the end dropped): (energy, ys)."""
    n = (len(energy) // p) * p
    e = energy[:n].reshape(-1, p).mean(axis=1)
    return e, [np.asarray(y, float)[:n].reshape(-1, p).sum(axis=1) for y in ys]


def apply_code(code, w, ys, test):
    """The series ``ys`` (raw counts) as the code fits it: a list of (N, 3) arrays."""
    energy = w.energy
    if code == 'oracle':
        f = w.truth.periodic
        return [np.column_stack([energy, y / f, np.sqrt(np.maximum(y, 1.0)) / f]) for y in ys]
    if code == 'as_is' or not test['found']:
        return _arrays(energy, ys)
    p = int(test['period'])
    if code == 'divided':
        f = 1.0 + np.asarray(test['amplitude'], float)[np.arange(len(energy)) % p]
        return [np.column_stack([energy, y / f, np.sqrt(np.maximum(y, 1.0)) / f]) for y in ys]
    e, rb = rebin(energy, ys, p)
    return _arrays(e, rb)


def fit(data):
    """Fit lines on a series: (areas, errors, width errors, χ²/dof of the sum, fell back)."""
    from lss_core.fitcore import fluorescence as fluo
    from synthetic import mca_widths as mw
    b = fluo.fit_line_series(data, box_options(), noise_kev=mw.DETECTOR_NOISE, limits_when_refused=False)
    j = b['j']
    areas = np.array([r.peaks[j].area for r in b['each']])
    errs = np.array([r.peaks[j].area_err for r in b['each']])
    we = np.asarray(b.get('width_err') or [0.0] * len(areas), float)
    return areas, errs, we, float(b['ref'].chi2_dof), bool(b['fallback'])


def _no_xeray(*a, **k):
    from lss_core.fitcore import fluorescence as fluo
    nan = float('nan')
    return fluo.XeRayFit(nan, nan, nan, nan, nan, nan, (nan, nan), False, 'not run (width_pattern_fit)', nan)


def _init():
    """The pool's workers' start (``cmd_run``): the study reads the reader's fit only, so XeRay's fits beside it are
    not run there, and warnings are quiet. Only in those processes, which end with the pool: ``run_rep`` called in a
    process that goes on (a test) once left Fit lines' XeRay replaced for the rest of that process (#694)."""
    import warnings
    warnings.filterwarnings('ignore')
    from lss_core.fitcore import fluorescence as fluo
    fluo.xeray_fit = _no_xeray


def run_rep(args):
    """Every case of one spectrum seed and channel width: (series rows, clean rows)."""
    rep, ev = args
    from lss_core.fitcore import mca_checks
    twin_w = spectrum(rep, ev, 0.0)
    clean1 = [twin_w.truth.twin * 1e8] * 3                       # the noise-free twin, 1e8 counts in all
    a1 = float(np.mean(fit(_arrays(twin_w.energy, clean1))[0])) / 1e8   # Fit lines' area (counts x keV) per count
    kev = ev / 1000.0                                            # its area of n counts is n x the channel's keV
    series_rows, clean_rows = [], []
    rebinned_a1 = {}

    def truth_of(code, test, area):
        """The code's own reading of the noise-free twin at ``area``: the area itself but where the channels are
        rebinned (by the period ``test`` found; as is when it found none). The rebinned reading per count is
        fitted at 1e8 counts, as ``a1`` is: three copies at a low total fall back to the detector's width (the
        Δχ² rule), which moved the truth by up to 5 % at 1e3 counts (review of 3ea44e2)."""
        if code != 'rebinned' or not test['found']:
            return area
        p = int(test['period'])
        if p not in rebinned_a1:
            e, rb = rebin(twin_w.energy, clean1, p)
            rebinned_a1[p] = float(np.mean(fit(_arrays(e, rb))[0])) / 1e8
        return rebinned_a1[p] * area / a1

    for scale in SCALES:
        w = spectrum(rep, ev, scale) if scale else twin_w
        pat = [w.expected * (COUNTS[-1] * kev / a1)] * 3            # noise-free: the pattern's exact effect
        ctest = mca_checks.channel_width_pattern(np.sum(pat, axis=0) * SERIES / 3.0, variance_scale=1.0)
        for code in CODES:
            truth = truth_of(code, ctest, COUNTS[-1] * kev)
            c = float(np.mean(fit(apply_code(code, w, pat, ctest))[0]))
            clean_rows.append(dict(ev=ev, scale=scale, rep=rep, code=code, clean_rel=repr(c / truth - 1),
                                   found=int(ctest['found']), period=ctest['period'] or ''))
        for ai, counts in enumerate(COUNTS):
            area = counts * kev
            total = area / a1
            rng = np.random.default_rng([SEED, ev, ai, rep])         # the same draws for every pattern size
            ys = [rng.poisson(w.expected * total).astype(float) for _ in range(SERIES)]
            test = mca_checks.channel_width_pattern(np.sum(ys, axis=0))
            for code in CODES:
                truth = truth_of(code, test, area)
                areas, errs, we, chi2, fell = fit(apply_code(code, w, ys, test))
                pulls = (areas - truth) / errs
                pw = (areas - truth) / np.sqrt(errs ** 2 + we ** 2)
                amp = test['amplitude']
                series_rows.append(dict(
                    ev=ev, scale=scale, counts=counts, rep=rep, code=code, n=len(areas),
                    mean_rel=repr(float(np.mean(areas) / truth - 1)), mean_err_rel=repr(float(
                        np.sqrt(np.mean(errs ** 2) / len(areas)) / truth)),
                    width_err_rel=repr(float(np.sqrt(np.mean(we ** 2)) / truth)),
                    pull_mean=repr(float(np.mean(pulls))), pull_sd=repr(float(np.std(pulls))),
                    pullw_sd=repr(float(np.std(pw))), cov68=int(np.sum(np.abs(pulls) < 1)),
                    chi2_dof=repr(chi2), fallback=int(fell), found=int(test['found']), refused=int(test['refused']),
                    period=test['period'] or '', amp_err=repr(float(np.max(np.abs(np.asarray(amp) - w.truth.amplitude(
                        test['weights']))))) if scale and test['found'] and test['period'] == 4 else ''))
    return series_rows, clean_rows


def _write(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')    # LF, as git stores it
        wr.writeheader()
        wr.writerows(rows)


def _read(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _rev():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return '?'


def cmd_run(a):
    os.makedirs(a.out, exist_ok=True)
    jobs = [(rep, ev) for ev in CHANNEL_EV for rep in range(a.reps)]
    t0 = time.time()
    series, clean = [], []
    with ProcessPoolExecutor(a.jobs, initializer=_init) as ex:
        for s, c in ex.map(run_rep, jobs):
            series += s
            clean += c
    _write(os.path.join(a.out, 'series.csv'), series)
    _write(os.path.join(a.out, 'clean.csv'), clean)
    with open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8') as f:
        f.write('width_pattern_fit run: reps %d, jobs %d, revision %s\n%.0f s\n' % (a.reps, a.jobs, _rev(),
                                                                                  time.time() - t0))
    print('wrote %d series rows, %d clean rows to %s in %.0f s' % (len(series), len(clean), a.out, time.time() - t0))


def _f(v):
    return float(v) if v not in ('', None) else float('nan')


def table(series):
    """One row per (channel width, pattern size, counts, code): the readings over all series."""
    keys = sorted({(int(r['ev']), float(r['scale']), float(r['counts']), r['code']) for r in series},
                  key=lambda k: (k[0], k[1], k[2], CODES.index(k[3])))
    out = []
    for ev, scale, counts, code in keys:
        rs = [r for r in series if int(r['ev']) == ev and float(r['scale']) == scale and float(r['counts']) == counts
              and r['code'] == code]
        m = np.array([_f(r['mean_rel']) for r in rs])
        err = np.array([_f(r['mean_err_rel']) for r in rs])
        n = sum(int(r['n']) for r in rs)
        sd = np.sqrt(np.sum([int(r['n']) * (_f(r['pull_sd']) ** 2 + _f(r['pull_mean']) ** 2) for r in rs]) / n
                     - (np.sum([int(r['n']) * _f(r['pull_mean']) for r in rs]) / n) ** 2)
        out.append(dict(ev=ev, scale=scale, counts=int(counts), code=code, series=len(rs),
                        bias=repr(float(np.mean(m))), bias_se=repr(float(np.std(m, ddof=1) / math.sqrt(len(m)))),
                        series_err=repr(float(np.median(err))),
                        width_err=repr(float(np.median([_f(r['width_err_rel']) for r in rs]))), pull_sd=repr(float(sd)),
                        coverage_68=repr(sum(int(r['cov68']) for r in rs) / n),
                        chi2_dof=repr(float(np.median([_f(r['chi2_dof']) for r in rs]))),
                        fallback=sum(int(r['fallback']) for r in rs), found=sum(int(r['found']) for r in rs),
                        refused=sum(int(r['refused']) for r in rs)))
    return out


def spectra(rows, clean):
    """One spectrum's bias, set against a series mean's error: a user's series is of one spectrum, whose pattern
    effect is its own noise-free reading (``clean.csv``, the same at every count level), not the mean over the
    seeds. One row per (channel width, pattern size, counts, code): how many seeds' |clean_rel| exceed the cell's
    series error, and the largest |clean_rel| over it."""
    out = []
    for t in rows:
        c = np.abs([_f(r['clean_rel']) for r in clean if int(r['ev']) == int(t['ev'])
                    and float(r['scale']) == float(t['scale']) and r['code'] == t['code']])
        se = _f(t['series_err'])
        out.append(dict(ev=t['ev'], scale=t['scale'], counts=t['counts'], code=t['code'], seeds=len(c),
                        over_1=int(np.sum(c > se)), largest=repr(float(np.max(c) / se))))
    return out


def cmd_report(a):
    if os.path.abspath(a.dir).replace('\\', '/').split('/').count('private'):
        raise SystemExit('report: refusing a run under private/')
    series = _read(os.path.join(a.dir, 'series.csv'))
    clean = _read(os.path.join(a.dir, 'clean.csv'))
    os.makedirs(STUDY, exist_ok=True)
    rows = table(series)
    _write(os.path.join(STUDY, 'table.csv'), rows)
    _write(os.path.join(STUDY, 'clean.csv'), clean)
    _write(os.path.join(STUDY, 'spectra.csv'), spectra(rows, clean))
    with open(os.path.join(a.dir, 'log.txt'), encoding='utf-8') as f:
        log = f.read()
    with open(os.path.join(STUDY, 'log.txt'), 'w', encoding='utf-8') as f:
        f.write(log)
    for r in rows:
        print('%2d eV x%.0f %7d %-8s bias %+.4f ± %.4f (series err %.4f) pull SD %.2f cov %.2f chi2 %.2f fb %d '
              'found %d refused %d' % (r['ev'], r['scale'], r['counts'], r['code'], _f(r['bias']), _f(r['bias_se']),
                                       _f(r['series_err']), _f(r['pull_sd']), _f(r['coverage_68']),
                                       _f(r['chi2_dof']), r['fallback'], r['found'], r['refused']))


def cmd_figures(a):
    from fitstudies import width_pattern_fit_figures as figs
    figs.main()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--out', required=True)
    r.add_argument('--reps', type=int, default=30)
    r.add_argument('--jobs', type=int, default=12)
    r.set_defaults(func=cmd_run)
    s = sub.add_parser('report')
    s.add_argument('dir')
    s.set_defaults(func=cmd_report)
    g = sub.add_parser('figures')
    g.set_defaults(func=cmd_figures)
    a = p.parse_args(argv)
    a.func(a)


if __name__ == '__main__':
    main()
