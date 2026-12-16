"""The Si escape fitted, and the upper limit where Fit lines gives no number
(#261), on the public real blanks with synthetic lines (``xrf_blanks``).

    python tests/tools/xrf_escape_limits.py --out <folder> [--replicates 20] [--jobs 4]
        [--blanks E6.1-a,...] [--ratios 0,0.1,0.3,1,3] [--modes strip,auto,fit] [--window 50]

Run from the repository root. About 6 minutes on 4 CPUs with the defaults
(the ten clean blanks, 20 series of 10 spectra per condition).

**What is compared.** The reader's Fit lines (``fluorescence.fit_line_series``,
the series' default: width and centre from the sum, Poisson, the credible
check) with the Si escape

- ``strip``: stripped at Reed's fraction and place (the default, True);
- ``auto``: fitted on the sum where it matters and stands apart from the
  line (``fluorescence.fit_escape``'s gate), else stripped;
- ``fit``: always fitted.

For each, on the series it gives a number: the pull (area − truth)/error,
its mean and SD, the median relative error, and how often area ± error holds
the truth (0.68 is right). On the series it refuses (or where the sum shows no
line): the 95 % Feldman–Cousins interval of ``fluorescence.line_limits`` and
how often it holds the truth (0.95 is right). Also the limits computed on
*every* series, refused or not, which tests the limit's construction on many
more spectra.

**The box.** ±2 line widths around the line; a family line just beyond an edge (La L's Lβ1) is fitted as a
peak of its own, with the box widened past it (``edge_lines``, #365,
``docs/notes/2026-12-02-la-l-lb1-at-the-box-edge.md``).

**The truth.** As ``xrf_blanks``: the line family's photons injected, times
each estimator's own factor measured on the clean twin (the same line on a
flat count, noise-free), so a method is not blamed for counting Kα only.

**The fit's window** (``--window``, keV, the half width of ``FitOptions.window``): 50 (the default) covers the
box whatever happens; 0 is Fit lines' own setting, where ``fit_line_series`` sets the window (since #407 it
covers the box; before, the sum's window was 3 x the peak search's first width estimate, about +-1.1 FWHM).

**The fallback** (#407): where the check refuses or the sum shows no line, ``fit_line_series`` now fits every
spectrum at the detector's width with the centre at the asked energy and flags it (``fallback``). Those
spectra are scored apart (``fallback_*``: pull, 68 % coverage), against the truth times the factor of the
same fixed-shape fit on the clean twin; their 95 % limits are kept beside, as before. Before #407 they had
no number (``refused``).

The fallback's kind (#407 review): 'asked' (at the asked energy), 'centre' (the fixed-shape fit at the asked
energy did not describe the sum, so at the sum's line) or 'scaled' (errors times the square root of chi2/dof);
``fallback_centre`` and ``fallback_scaled`` count the spectra of the last two.

The fits are scored per beam energy and line ratio too (``report``'s last section): weak lines differ.

Outputs: ``conditions.csv`` (one row per condition × mode), ``summary.txt`` (per beam energy, then per line;
``--report-only`` rewrites it from ``conditions.csv``).
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))

from fitstudies import xrf_blanks as xb                                      # noqa: E402
from fitstudies import xrf_shootout as xs                                    # noqa: E402
from lss_core.fitcore import fluorescence as fluo, peaks             # noqa: E402

MODES = ('strip', 'auto', 'fit')
RATIOS = (0.0, 0.1, 0.3, 1.0, 3.0)
TWIN_SPECTRA = 3


EDGE_SPILL = 1.0      # line widths: a family line this close beyond the box spills over 1 % of itself into it
EDGE_STRENGTH = 0.3   # of the main line group's intensity: weaker spills are left to the background (Ti Kβ, 0.13,
                      # read worse fitted apart on the 6.1 keV blanks, measured 2026-12-02)


def edge_lines(bc):
    """keV of the target family's line groups just beyond the box (#365): centre within ``EDGE_SPILL`` line
    widths outside an edge, at least ``EDGE_STRENGTH`` of the strongest group, and the widened box (``_options``)
    staying ``box`` line widths below the beam (Cr Kβ on the broadest 6.1 keV blank would take the box into the
    elastic). La L's Lβ1 (5.04 keV, 0.58 of Lα) lies 0.03 keV above its box on E6.1-d, so 40 % of it falls
    inside: a single free-width peak takes part of it, by an amount that depends on the background's slope, and
    La L read up to +44 % high there."""
    c = bc.cond
    lo, hi = c.box_range()
    ceiling = c.beam.energy - c.box * c.fwhm
    groups = {}                                   # lines within 10 eV are one group, at their weighted energy
    for _, e, i in xb.mm.family_lines(c.target, c.beam.energy):
        g = groups.setdefault(round(e, 2), [0.0, 0.0])
        g[0], g[1] = g[0] + e * i, g[1] + i
    top = max(i for _, i in groups.values())
    return sorted(ei / i for ei, i in groups.values() if i >= EDGE_STRENGTH * top and
                  (hi < ei / i <= hi + EDGE_SPILL * c.fwhm or lo - EDGE_SPILL * c.fwhm <= ei / i < lo) and
                  ei / i + c.fwhm <= ceiling)


def _options(bc, window=50.0):
    """A box of ±``box`` line widths around the line, with any family line cut by an edge fitted as a peak of
    its own and the box widened to one line width beyond it (``edge_lines``, #365)."""
    lo, hi = bc.cond.box_range()
    edges = edge_lines(bc)
    for e in edges:
        lo, hi = min(lo, e - bc.cond.fwhm), max(hi, e + bc.cond.fwhm)
    return peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1 + len(edges),
                            centres=(bc.cond.line,) + tuple(edges), x_range=(lo, hi), window=float(window))


def _mode_arg(mode):
    return True if mode == 'strip' else mode


def factors(bc, window=50.0, modes=MODES):
    """Per mode: (k of the fit's area, k of the limit's area, k of the fallback's area) per photon, from the
    clean twin. The fallback's: the same fit with the width fixed at the detector's and the centres fixed
    (where an edge line is fitted too, it takes the main line's width here: on the noise-free twin that moves
    the main line's factor by a negligible amount)."""
    import dataclasses
    tw = bc.cond.twin().spectrum()
    data = [xs._normalise(tw.expected.copy(), tw.calib) for _ in range(TWIN_SPECTRA)]
    o = _options(bc, window)
    noise = bc.cond.detector.noise
    fw = fluo.detector_fwhm(bc.cond.line, noise)
    ofix = dataclasses.replace(o, fwhm=fw, fix_centres=True)
    out = {}
    for m in modes:
        b = fluo.fit_line_series(data, o, strip_escapes=_mode_arg(m), noise_kev=noise, credible=False,
                                 limits_when_refused=False, noise_set=True)
        k_fit = b['each'][0].peaks[b['j']].area / xs.TWIN_PHOTONS if b['each'] else float('nan')
        lim = fluo.line_limits(data[:1], bc.cond.line, fw, o.x_range)
        bf = fluo.fit_line_series(data, ofix, strip_escapes=_mode_arg(m), noise_kev=noise, credible=False,
                                  limits_when_refused=False)
        k_fb = bf['each'][0].peaks[bf['j']].area / xs.TWIN_PHOTONS if bf['each'] else float('nan')
        out[m] = (k_fit, lim[0]['area'] / xs.TWIN_PHOTONS, k_fb)
    return out


def run_condition(args):
    name, reps = args[:2]
    window = args[2] if len(args) > 2 else 50.0
    modes = args[3] if len(args) > 3 else MODES
    folder = args[4] if len(args) > 4 else xb.BLANKS
    bid = name.split('|')[0]
    bc = xb.design((bid,), folder)[name]
    spec = bc.spectra()
    truth = xb.mm.family_photons(spec, bc.cond.target) if bc.photons > 0 else 0.0
    ks = factors(bc, window, modes)
    o = _options(bc, window)
    noise = bc.cond.detector.noise
    fw = fluo.detector_fwhm(bc.cond.line, noise)
    ci = xb.condition_index(name, folder, (bid,))
    rows = []
    for rep in reps:
        rng = np.random.default_rng([xb.SEED, 13, ci, rep])
        data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
        for m in modes:
            b = fluo.fit_line_series(data, o, strip_escapes=_mode_arg(m), noise_kev=noise, noise_set=True)
            t_fit, t_lim, t_fb = ks[m][0] * truth, ks[m][1] * truth, ks[m][2] * truth
            esc = b['escape']
            used = bool(esc and esc['used'])
            fb = bool(b.get('fallback'))
            every = fluo.line_limits(data, bc.cond.line, fw, o.x_range, esc if used else None)
            for i in range(len(data)):
                r = dict(condition=name, rep=rep, spectrum=i, mode=m, escape_fitted=used,
                         refused=not b['each'], fallback=fb, fallback_kind=b.get('fallback_kind', ''),
                         truth_fit=t_fb if fb else t_fit, truth_limit=t_lim)
                if b['each']:
                    p = b['each'][i].peaks[b['j']]
                    r.update(area=p.area, error=p.area_err)
                if b['limits']:
                    lim = b['limits'][i]
                    r.update(lower=lim['lower'], upper=lim['upper'])
                r.update(every_area=every[i]['area'], every_error=every[i]['error'],
                         every_lower=every[i]['lower'], every_upper=every[i]['upper'])
                rows.append(r)
    return rows


def summarise(rows):
    by = {}
    for r in rows:
        by.setdefault((r['condition'], r['mode']), []).append(r)
    out = []
    for (name, m), rr in by.items():
        bid, target, bg, ratio = name.split('|')
        fitted = [r for r in rr if not r['refused'] and not r.get('fallback')]
        refused = [r for r in rr if r['refused']]
        fell = [r for r in rr if r.get('fallback') and not r['refused']]
        row = dict(condition=name, blank=bid, target=target, background=int(bg), ratio=float(ratio), mode=m,
                   spectra=len(rr), escape_fitted=float(np.mean([r['escape_fitted'] for r in rr])),
                   refused=len(refused), fallback=len(fell),
                   fallback_centre=sum(r.get('fallback_kind') == 'centre' for r in fell),
                   fallback_scaled=sum(r.get('fallback_kind') == 'scaled' for r in fell),
                   fitted=len(fitted))
        if fell:
            a = np.array([r['area'] for r in fell])
            s = np.array([r['error'] for r in fell])
            t = np.array([r['truth_fit'] for r in fell])
            p = (a - t) / s
            lo = np.array([r['lower'] for r in fell])
            hi = np.array([r['upper'] for r in fell])
            tl = np.array([r['truth_limit'] for r in fell])
            row.update(fallback_pull_mean=float(p.mean()), fallback_pull_sd=float(p.std()),
                       fallback_coverage_68=float(np.mean(np.abs(p) <= 1.0)),
                       fallback_limit_coverage_95=float(np.mean((tl >= lo) & (tl <= hi))))
        if fitted:
            a = np.array([r['area'] for r in fitted])
            s = np.array([r['error'] for r in fitted])
            t = np.array([r['truth_fit'] for r in fitted])
            p = (a - t) / s
            row.update(pull_mean=float(p.mean()), pull_sd=float(p.std()),
                       coverage_68=float(np.mean(np.abs(p) <= 1.0)),
                       median_rel=float(np.median(a / t - 1.0)) if t[0] > 0 else float('nan'))
        if refused:
            t = np.array([r['truth_limit'] for r in refused])
            lo = np.array([r['lower'] for r in refused])
            hi = np.array([r['upper'] for r in refused])
            row.update(refused_coverage_95=float(np.mean((t >= lo) & (t <= hi))))
        t = np.array([r['truth_limit'] for r in rr])
        lo = np.array([r['every_lower'] for r in rr])
        hi = np.array([r['every_upper'] for r in rr])
        a = np.array([r['every_area'] for r in rr])
        s = np.array([r['every_error'] for r in rr])
        row.update(every_coverage_95=float(np.mean((t >= lo) & (t <= hi))),
                   every_pull_mean=float(np.mean((a - t) / s)), every_pull_sd=float(np.std((a - t) / s)))
        out.append(row)
    out.sort(key=lambda r: (r['condition'], MODES.index(r['mode'])))
    return out


def report(table):
    lines = []
    for beam in sorted({r['blank'].split('-')[0] for r in table}, key=lambda b: -float(b[1:])):
        lines.append('== %s keV blanks' % beam[1:])
        for m in [m for m in MODES if any(r['mode'] == m for r in table)]:
            rr = [r for r in table if r['mode'] == m and r['blank'].startswith(beam + '-')]
            pm = np.array([r['pull_mean'] for r in rr if 'pull_mean' in r and r['ratio'] > 0])
            ps = np.array([r['pull_sd'] for r in rr if 'pull_sd' in r and r['ratio'] > 0])
            nref = sum(r['refused'] for r in rr)
            n = sum(r['spectra'] for r in rr)
            rc = [r['refused_coverage_95'] for r in rr if 'refused_coverage_95' in r]
            ec = np.array([r['every_coverage_95'] for r in rr if r['ratio'] <= 0.3])
            esc = np.mean([r['escape_fitted'] for r in rr])
            rel = [float(r['median_rel']) for r in rr if _num(r, 'median_rel') and float(r['ratio']) >= 1]
            c68 = [float(r['coverage_68']) for r in rr if _num(r, 'coverage_68') and float(r['ratio']) > 0]
            nfb = sum(int(r.get('fallback') or 0) for r in rr)
            fpm = [float(r['fallback_pull_mean']) for r in rr if _num(r, 'fallback_pull_mean')]
            fps = [float(r['fallback_pull_sd']) for r in rr if _num(r, 'fallback_pull_sd')]
            fc = [float(r['fallback_coverage_68']) for r in rr if _num(r, 'fallback_coverage_68')]
            lines.append('%-5s  bias (median rel., ratio >= 1) median %+.3f, |max| %.3f; 68%% coverage median %.3f | '
                         'fallback %d spectra: pull mean (mean over conditions) %s, pull SD median %s, 68%% coverage '
                         'mean %s' % (
                             m, np.median(rel) if rel else np.nan, np.abs(rel).max() if rel else np.nan,
                             np.median(c68) if c68 else np.nan, nfb,
                             '%+.2f' % np.mean(fpm) if fpm else '-', '%.2f' % np.median(fps) if fps else '-',
                             '%.3f' % np.mean(fc) if fc else '-'))
            lines.append('%-5s  fitted series: |pull mean| mean %.2f, max %.2f; pull SD median %.2f | refused %d of %d '
                         'spectra, their 95%% coverage %s | limits on every series (ratio <= 0.3): coverage mean %.3f, '
                         'min %.2f | escape fitted in %.0f%% of series' % (
                             m, np.abs(pm).mean() if len(pm) else np.nan, np.abs(pm).max() if len(pm) else np.nan,
                             np.median(ps) if len(ps) else np.nan, nref, n,
                             '%.3f (%d conditions)' % (np.mean(rc), len(rc)) if rc else '-',
                             ec.mean(), ec.min(), 100 * esc))
    lines.append('')
    lines.append('== per line: |pull mean| mean/max of the fitted series (ratio > 0), pull SD median, median relative '
                 'error at ratio >= 1, coverage of the limits on every series (ratio <= 0.3) mean/min, coverage on '
                 'the refused spectra, refused spectra')
    keys = sorted({(r['blank'].split('-')[0], r['target']) for r in table}, key=lambda k: (-float(k[0][1:]), k[1]))
    modes = [m for m in MODES if any(r['mode'] == m for r in table)]
    for beam, target in keys:
        for m in modes:
            rr = [r for r in table if r['mode'] == m and r['target'] == target and r['blank'].startswith(beam + '-')]
            pm = np.abs([float(r['pull_mean']) for r in rr if _num(r, 'pull_mean') and float(r['ratio']) > 0])
            ps = [float(r['pull_sd']) for r in rr if _num(r, 'pull_sd') and float(r['ratio']) > 0]
            rel = [float(r['median_rel']) for r in rr if _num(r, 'median_rel') and float(r['ratio']) >= 1]
            ec = np.array([float(r['every_coverage_95']) for r in rr if float(r['ratio']) <= 0.3])
            rc = [float(r['refused_coverage_95']) for r in rr if _num(r, 'refused_coverage_95')]
            lines.append('%-5s %-5s %-5s %5.2f/%5.2f  %4.2f  %+6.3f  %.3f/%.2f  %s  %d' % (
                beam, target, m, pm.mean() if len(pm) else np.nan, pm.max() if len(pm) else np.nan,
                np.median(ps) if ps else np.nan, np.median(rel) if rel else np.nan, ec.mean(), ec.min(),
                '%.3f' % np.mean(rc) if rc else '-', sum(int(r['refused']) for r in rr)))
    lines.append('')
    lines.append('== per beam energy and line ratio, the series that read the sum\'s line (not the fallback): '
                 'fitted spectra, median relative error (median over conditions), pull mean (mean over '
                 'conditions), pull SD (median), 68% coverage (median) | fallback spectra (centre, scaled)')
    for beam in sorted({r['blank'].split('-')[0] for r in table}, key=lambda b: -float(b[1:])):
        for m in modes:
            for ratio in sorted({float(r['ratio']) for r in table}):
                rr = [r for r in table if r['mode'] == m and float(r['ratio']) == ratio
                      and r['blank'].startswith(beam + '-')]
                nf = sum(int(r.get('fitted') or 0) for r in rr)
                rel = [float(r['median_rel']) for r in rr if _num(r, 'median_rel')]
                pm = [float(r['pull_mean']) for r in rr if _num(r, 'pull_mean')]
                ps = [float(r['pull_sd']) for r in rr if _num(r, 'pull_sd')]
                c68 = [float(r['coverage_68']) for r in rr if _num(r, 'coverage_68')]
                lines.append('%-5s %-5s ratio %-4g fitted %5d  rel %s  pull mean %s  SD %s  68%% %s | fallback %d '
                             '(%d, %d)' % (
                                 beam, m, ratio, nf, '%+.3f' % np.median(rel) if rel else '   -  ',
                                 '%+.2f' % np.mean(pm) if pm else '  -  ', '%.2f' % np.median(ps) if ps else ' -  ',
                                 '%.3f' % np.median(c68) if c68 else '  -  ',
                                 sum(int(r.get('fallback') or 0) for r in rr),
                                 sum(int(r.get('fallback_centre') or 0) for r in rr),
                                 sum(int(r.get('fallback_scaled') or 0) for r in rr)))
    return '\n'.join(lines) + '\n'


def _num(r, k):
    v = r.get(k)
    return v not in (None, '') and np.isfinite(float(v))


def read_table(path):
    """conditions.csv back as the rows ``report`` takes."""
    with open(path, encoding='utf-8') as f:
        out = list(csv.DictReader(f))
    for r in out:
        for k in ('background', 'spectra', 'refused', 'fallback', 'fallback_centre', 'fallback_scaled', 'fitted'):
            r[k] = int(r.get(k) or 0)
        for k in ('ratio', 'escape_fitted', 'every_coverage_95'):
            r[k] = float(r[k])
        for k in ('pull_mean', 'pull_sd', 'median_rel', 'refused_coverage_95', 'coverage_68', 'fallback_pull_mean',
                  'fallback_pull_sd', 'fallback_coverage_68', 'fallback_limit_coverage_95'):
            if r.get(k) in ('', None):
                r.pop(k, None)
            else:
                r[k] = float(r[k])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--replicates', type=int, default=20)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--blanks', default=None, help='blank ids (default: the ten clean ones, or every blank of '
                    'the blanks.csv of --folder)')
    ap.add_argument('--folder', default=xb.BLANKS, help='the folder of the blanks (#396: tests/reference/'
                    'mca_scatter_new_energies; its blanks.csv names the lines, its own scatter fits give the detector)')
    ap.add_argument('--ratios', default=','.join('%g' % r for r in RATIOS))
    ap.add_argument('--window', type=float, default=50.0,
                    help='FitOptions.window, keV (50: covers the box; 0: Fit lines\' own, set by fit_line_series)')
    ap.add_argument('--modes', default=','.join(MODES), help='escape modes, of %s' % ','.join(MODES))
    ap.add_argument('--report-only', action='store_true',
                    help='rewrite summary.txt from the conditions.csv already in --out, without fitting')
    a = ap.parse_args(argv)
    if a.report_only:
        table = read_table(os.path.join(a.out, 'conditions.csv'))
        text = report(table)
        n = len({r['condition'] for r in table})
        with open(os.path.join(a.out, 'summary.txt'), 'w', encoding='utf-8') as f:
            f.write('xrf_escape_limits: %d conditions, %d series of 10 each\n' % (
                n, table[0]['spectra'] // 10 if table else 0))
            f.write(text)
        print(text)
        return
    if a.blanks:
        blanks = tuple(b for b in a.blanks.split(',') if b)
    elif os.path.abspath(a.folder) == os.path.abspath(xb.BLANKS):
        blanks = xb.CLEAN
    else:
        blanks = tuple(r['id'] for r in xb._table(os.path.join(a.folder, 'blanks.csv')))
    ratios = {float(r) for r in a.ratios.split(',')}
    names = [n for n in xb.design(blanks, a.folder) if float(n.split('|')[3]) in ratios]
    os.makedirs(a.out, exist_ok=True)
    modes = tuple(m for m in a.modes.split(',') if m)
    jobs = [(n, range(a.replicates), a.window, modes, a.folder) for n in names]
    with ProcessPoolExecutor(a.jobs) as ex:
        rows = [r for rr in ex.map(run_condition, jobs, chunksize=1) for r in rr]
    table = summarise(rows)
    keys = list(dict.fromkeys(k for r in table for k in r))
    with open(os.path.join(a.out, 'conditions.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys, restval='')
        w.writeheader()
        for r in table:
            w.writerow({k: ('%.4g' % v if isinstance(v, float) else v) for k, v in r.items()})
    text = report(table)
    with open(os.path.join(a.out, 'summary.txt'), 'w', encoding='utf-8') as f:
        f.write('xrf_escape_limits: %d conditions, %d series of 10 each, window %g, modes %s\n' % (
            len(names), a.replicates, a.window, ','.join(modes)))
        f.write(text)
    print(text)


if __name__ == '__main__':
    main()
