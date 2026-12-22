"""#739 width law C: is a single spectrum's area closer to the truth under the law than under today's model? Known
truth on synthetic spectra (card s116: main man's condition before the merge, 2026-12-21).

A single spectrum with rates (no series to anchor on, #334) is fitted at the detector's width at its own rate:
FWHM^2 = 0.090^2 + c E + b r (b = RATE_SLOPE = 0.020 keV^2 per Mcps, r the Sum's rate). Before law C it was fitted at
today's model, FWHM^2 = 0.12^2 + c E, at every rate. Here both fit the same draws, through Fit lines' own path
(fitlines.plan and run, the default preset, the window's noise not set), the one difference being the Sum's rates
(``element_rates``: seven elements at r each, so the Sum's rate is r).

Each draw: one Cu K spectrum under a 10 keV beam (tests/synthetic/mca.spectrum: Ka1, Ka2 and Kb1 at their table
intensities, 10 eV channels), a flat background, Poisson counts; the fit's range the line's -0.53 to +0.425 keV
(card s116's census). Truth: the Ka photons (Ka1 + Ka2) x the channel width, in the area's units (keV x counts per
channel). The truths, each at rates 0.001 to 1.3 Mcps an element (the census's single spectra lie at 0.001 to 1.29):

  law        the law's own width, n0 = 0.090 keV, b = 0.020 (what the fit under the law holds: its best case)
  law_n76    n0 = 0.076 keV (card s111's narrowest real level), b = 0.020
  law_n112   n0 = 0.112 keV (card s111's widest), b = 0.020
  old        today's model right: n = 0.12 keV, no rate term (the law's worst case)
  law_tail   the law's width with a low-energy tail (10 % of each photon, decay 0.15 keV) and a 0.5 % shelf: a
             line that is not the fit's Gaussian

and two strengths: 'strong' (1e5 Cu K photons on 50 counts per channel, about 300 standard errors) and 'threshold'
(1e3 photons on 20 counts per channel, about 20: the census's strong-point cut). For each cell: the area's bias
(mean of area/truth - 1, with its standard error), its spread, the pull SD ((area - truth)/error; 1 is honest), the
coverage of +-1 and +-1.96 errors, the share fallen back, and the held FWHM beside the true one; and the noise-free
twin's bias (the expected spectrum fitted once).

    python tests/tools/width_law_singles.py [--repeats 100] [--jobs 2] [--out DIR] [--label s116c]

Writes results.csv, numbers.json, summary.md and <label>-width-law-singles.png to DIR
(docs/studies/width_law_singles)."""
import argparse
import csv
import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tests')]
from synthetic import mca as M                              # noqa: E402

OUT = os.path.join(ROOT, 'docs', 'studies', 'width_law_singles')
LISTED = (-0.53, 0.425)          # keV about the line: card s116's census range
N_EL = 7
RATES = (0.001, 0.01, 0.05, 0.1, 0.2, 0.37, 0.6, 0.9, 1.3)  # Mcps an element
TRUTHS = {
    'law': dict(n0=0.090, b=0.020),
    'law_n76': dict(n0=0.076, b=0.020),
    'law_n112': dict(n0=0.112, b=0.020),
    'old': dict(n0=0.12, b=0.0),
    'law_tail': dict(n0=0.090, b=0.020, tail=0.10, tail_slope=0.15, shelf=0.005),
}
LEVELS = {'strong': (1e5, 50.0), 'threshold': (1e3, 20.0)}  # (Cu K photons, background counts per channel)
FITS = ('today', 'law')
CU_KA = 8.0411                   # keV: the line asked for (Ka1 and Ka2 weighted by intensity, 100:51)


def truth_spectrum(truth, rate, level):
    t = TRUTHS[truth]
    det = M.Detector(noise=math.sqrt(t['n0'] ** 2 + t['b'] * rate), tail=t.get('tail', 0.0),
                     tail_slope=t.get('tail_slope', 0.15), shelf=t.get('shelf', 0.0), escape=0.0)
    photons, bg = LEVELS[level]
    s = M.spectrum({'Cu': photons}, beam=M.Beam(energy=10.0), detector=det, background=bg)
    ka = sum(v for k, v in s.photons.items() if k in ('Cu Ka1', 'Cu Ka2'))
    return s, ka * M.CALIB[1], det.fwhm(CU_KA)


def _fit(counts, nominal, rate, fit):
    from lss_core import fitlines, fitpreview, mcapresets
    from lss_core.fitcore import peaks
    pre = mcapresets.built_in(mcapresets.DEFAULT)
    fields, lo, extra, _ = mcapresets.to_legacy(pre)
    fo = dataclasses.replace(peaks.FitOptions(x_range=(CU_KA + LISTED[0], CU_KA + LISTED[1]), centres=(CU_KA,)),
                             **fields)
    lopt = fitlines.line_options({'mca_line_options': lo})
    weights = fitpreview._get(mcapresets.validate(pre)[0], 'statistics.weights')
    data = [np.column_stack([nominal, counts, np.sqrt(np.maximum(counts, 1.0))])]
    pars = [{'Energy': 10.0, 'Q': (0.0, 0.0, 0.0)}]
    kw = dict(element_rates=[[rate * 1e6] * N_EL]) if fit == 'law' else {}
    plan = fitlines.plan(data, pars, fo, line_opts=lopt, poisson=(weights != 'data'), elements_extra=extra,
                         preset=pre, beam=(10.0, '#Energy'), beams=[10.0], **kw)
    both = fitlines.run(plan)
    r = (both.get('each') or [None])[0]
    if r is None or not r.peaks:
        return None
    q = r.peaks[both.get('j', 0) or 0]
    return (float(q.area), float(q.area_err), float(q.fwhm), bool(both.get('fallback')))


def one_cell(args):
    truth, rate, level, repeats, seed = args
    s, area, fwhm_true = truth_spectrum(truth, rate, level)
    ti, ri, li = list(TRUTHS).index(truth), RATES.index(rate), list(LEVELS).index(level)
    out = dict(truth=truth, rate=rate, level=level, area=area, fwhm_true=fwhm_true)
    for fit in FITS:
        clean = _fit(s.expected, s.energy, rate, fit)
        rows = []
        for k in range(repeats):
            rng = np.random.default_rng([seed, ti, ri, li, k])            # the same draws for both fits
            rows.append(_fit(rng.poisson(s.expected).astype(float), s.energy, rate, fit))
        out[fit] = dict(clean=clean, rows=rows)
    return out


def summary(cell):
    res = []
    for fit in FITS:
        ok = [r for r in cell[fit]['rows'] if r is not None and r[1] > 0 and np.isfinite(r[0])]
        a = np.array([r[0] for r in ok]) / cell['area']
        e = np.array([r[1] for r in ok]) / cell['area']
        z = (a - 1.0) / e
        clean = cell[fit]['clean']
        res.append(dict(truth=cell['truth'], rate_mcps=cell['rate'], level=cell['level'], fit=fit, n=len(ok),
                        failed=len(cell[fit]['rows']) - len(ok),
                        bias=float(np.mean(a) - 1.0), bias_se=float(np.std(a, ddof=1) / math.sqrt(len(a))),
                        sd=float(np.std(a, ddof=1)), err=float(np.mean(e)), pull_sd=float(np.std(z, ddof=1)),
                        coverage_68=float(np.mean(np.abs(z) < 1.0)), coverage_95=float(np.mean(np.abs(z) < 1.96)),
                        fallback=float(np.mean([r[3] for r in ok])),
                        fwhm_held=float(np.median([r[2] for r in ok])), fwhm_true=cell['fwhm_true'],
                        clean_bias=float(clean[0] / cell['area'] - 1.0) if clean else float('nan')))
    return res


def figure(rows, path, label):
    """Rows: the bias and the 68 % coverage at each strength; columns: the truths."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    truths, levels = list(TRUTHS), list(LEVELS)
    fig, ax = plt.subplots(2 * len(levels), len(truths), figsize=(3.4 * len(truths), 2.9 * 2 * len(levels)),
                           sharex=True, squeeze=False)
    colour = dict(today='tab:red', law='tab:blue')
    words = dict(today="today's model: 0.12 keV, no rate term", law="the law: 0.090 keV and b r at the Sum's rate")
    k = 0
    for i, lev in enumerate(levels):
        for j, tr in enumerate(truths):
            for row, what in ((2 * i, 'bias'), (2 * i + 1, 'coverage')):
                a = ax[row, j]
                k = row * len(truths) + j + 1
                for fit in FITS:
                    sel = [r for r in rows if r['truth'] == tr and r['level'] == lev and r['fit'] == fit]
                    x = [r['rate_mcps'] for r in sel]
                    if what == 'bias':
                        a.errorbar(x, [100 * r['bias'] for r in sel], [100 * r['bias_se'] for r in sel], marker='o',
                                   ms=3, color=colour[fit], capsize=2, label=words[fit] + ' (the draws, +-1 SE)')
                        a.plot(x, [100 * r['clean_bias'] for r in sel], ls=':', color=colour[fit],
                               label=words[fit] + ' (noise-free)')
                    else:
                        a.plot(x, [100 * r['coverage_68'] for r in sel], 'o-', ms=3, color=colour[fit])
                if what == 'bias':
                    a.axhline(0.0, color='k', lw=0.6)
                    a.set_ylabel('area bias, %% (%s)' % lev if j == 0 else '')
                else:
                    a.axhline(68.3, color='k', lw=0.6, ls='--')
                    a.set_ylim(-3, 103)
                    a.set_ylabel('68 %% coverage, %% (%s)' % lev if j == 0 else '')
                a.set_xscale('log')
                a.set_title('%s%d  truth %s, %s: %s' % (label, k, tr, lev, what), fontsize=8)
    for a in ax[-1]:
        a.set_xlabel("the Sum's rate, Mcps an element")
    h, lb = ax[0, 0].get_legend_handles_labels()
    fig.legend(h, lb, loc='lower center', ncol=2, fontsize=8, frameon=False)
    fig.text(0.005, 0.998, label, fontsize=18, fontweight='bold', va='top')
    fig.suptitle("Width law C on single spectra: synthetic Cu Ka, the same draws fitted at today's model and at the "
                 "law (dashed: the 68.3 % an honest error holds)", fontsize=10, y=0.998)
    fig.tight_layout(rect=(0, 0.05, 1, 0.985))
    fig.savefig(path, dpi=100)
    plt.close(fig)


def verdict(rows):
    """Per (truth, level): at how many rates the law's |bias| is the smaller, each fit's largest |bias| and mean 68 %
    coverage, and at the two lowest rates (0.001 and 0.01 Mcps) the largest |bias| of each."""
    out = []
    for tr in TRUTHS:
        for lev in LEVELS:
            t = {r['rate_mcps']: r for r in rows if (r['truth'], r['level'], r['fit']) == (tr, lev, 'today')}
            w = {r['rate_mcps']: r for r in rows if (r['truth'], r['level'], r['fit']) == (tr, lev, 'law')}
            x = sorted(set(t) & set(w))
            if not x:
                continue
            low = [v for v in x if v <= 0.01]
            out.append(dict(truth=tr, level=lev, rates=len(x),
                            law_closer=sum(abs(w[v]['bias']) < abs(t[v]['bias']) for v in x),
                            today_max=max(abs(t[v]['bias']) for v in x), law_max=max(abs(w[v]['bias']) for v in x),
                            today_cov=float(np.mean([t[v]['coverage_68'] for v in x])),
                            law_cov=float(np.mean([w[v]['coverage_68'] for v in x])),
                            today_low=max([abs(t[v]['bias']) for v in low], default=float('nan')),
                            law_low=max([abs(w[v]['bias']) for v in low], default=float('nan')),
                            fallback=max(max(t[v]['fallback'], w[v]['fallback']) for v in x)))
    return out


def write_summary(rows, ver, path, label, repeats, seed):
    pct = lambda v: '%.1f' % (100 * v)                                      # noqa: E731
    L = ['# Width law C on single spectra: known truth (#739, card s116)', '',
         "Written by `tests/tools/width_law_singles.py` (%d draws a cell, seed %d); the method is that file's "
         "docstring. A single spectrum with rates is fitted at the detector's width at the Sum's rate under width law "
         "C (0.090 keV and b r), at today's model before it (0.12 keV, no rate term). The same draws are fitted both "
         "ways through Fit lines' own path; the truth is the Ka photons drawn." % (repeats, seed), '',
         '![%s](%s-width-law-singles.png)' % (label, label), '',
         '## Which fit is closer to the truth', '',
         "Per truth and strength: the rates where the law's area bias is the smaller in size, each fit's largest "
         'bias in size and mean 68 % coverage over the rates (68.3 is honest), and the largest bias in size at 0.001 '
         'and 0.01 Mcps, where the two widths differ least.', '',
         '| truth | strength | the law closer | largest bias in size today, % | the law, % | 68 % coverage today, % | '
         'the law, % | at 0.001-0.01 Mcps today, % | the law, % | most fallen back, % |',
         '|---|---|---|---|---|---|---|---|---|---|']
    for v in ver:
        L.append('| %s | %s | %d of %d | %s | %s | %s | %s | %s | %s | %s |' % (
            v['truth'], v['level'], v['law_closer'], v['rates'], pct(v['today_max']), pct(v['law_max']),
            pct(v['today_cov']), pct(v['law_cov']), pct(v['today_low']), pct(v['law_low']), pct(v['fallback'])))
    L += ['', '## Every cell', '',
          '| truth | strength | rate, Mcps | fit | bias, % | +-SE | pull SD | 68 % cov. | 95 % cov. | held FWHM, eV | '
          'true FWHM, eV | noise-free bias, % |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        L.append('| %s | %s | %g | %s | %s | %s | %.2f | %s | %s | %.1f | %.1f | %s |' % (
            r['truth'], r['level'], r['rate_mcps'], r['fit'], pct(r['bias']), pct(r['bias_se']), r['pull_sd'],
            pct(r['coverage_68']), pct(r['coverage_95']), 1e3 * r['fwhm_held'], 1e3 * r['fwhm_true'],
            pct(r['clean_bias'])))
    L += ['', '### Regenerating', '', '    python tests/tools/width_law_singles.py --repeats %d --jobs 2' % repeats, '',
          'About 8 minutes on 2 jobs; `--repeats 20` gives the pattern in under 2.', '']
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--repeats', type=int, default=100)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--seed', type=int, default=739)
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--label', default='s116c')
    ap.add_argument('--truths', default=','.join(TRUTHS))
    ap.add_argument('--levels', default=','.join(LEVELS))
    ap.add_argument('--rates', default=','.join('%g' % r for r in RATES))
    a = ap.parse_args(argv)
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    rates = [float(r) for r in a.rates.split(',')]
    jobs = [(t, r, lv, a.repeats, a.seed) for t in a.truths.split(',') for lv in a.levels.split(',') for r in rates]
    t0 = time.time()
    if a.jobs > 1:
        with Pool(a.jobs) as pool:
            cells = pool.map(one_cell, jobs, chunksize=1)
    else:
        cells = [one_cell(j) for j in jobs]
    rows = [r for c in cells for r in summary(c)]
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, 'results.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(a.out, 'numbers.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(repeats=a.repeats, seed=a.seed, seconds=round(time.time() - t0, 1), rows=rows), f, indent=1)
    if set(a.truths.split(',')) == set(TRUTHS) and set(a.levels.split(',')) == set(LEVELS):
        figure(rows, os.path.join(a.out, '%s-width-law-singles.png' % a.label), a.label)
    write_summary(rows, verdict(rows), os.path.join(a.out, 'summary.md'), a.label, a.repeats, a.seed)
    return rows


if __name__ == '__main__':
    main()
