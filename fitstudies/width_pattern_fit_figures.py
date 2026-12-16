"""The figure of ``docs/studies/width_pattern/`` (``python -m fitstudies.width_pattern_fit figures``), from its
``table.csv`` and ``clean.csv`` alone, and ``numbers.csv``: every value drawn."""
import csv
import os

import numpy as np

from fitstudies import width_pattern_fit as wp

COLOURS = {'as_is': '#1f4e79', 'divided': '#c55a11', 'rebinned': '#548235', 'oracle': '#7f7f7f'}
LABELS = {'as_is': 'as is (today)', 'divided': 'divided by the found widths', 'rebinned': 'rebinned by the period',
          'oracle': 'divided by the true widths'}
MARKERS = {'as_is': 'o', 'divided': 's', 'rebinned': '^', 'oracle': 'D'}


def _read(name):
    with open(os.path.join(wp.STUDY, name), newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    table, clean = _read('table.csv'), _read('clean.csv')
    numbers = []
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.6))
    conds = [(ev, s) for ev in wp.CHANNEL_EV for s in wp.SCALES]
    xs = {c: i for i, c in enumerate(conds)}
    off = {code: (k - 1.5) * 0.18 for k, code in enumerate(wp.CODES)}

    # (a) the pattern's exact effect: noise-free series, every seed
    ax = axes[0]
    for code in wp.CODES:
        for (ev, s), x in xs.items():
            v = [100 * float(r['clean_rel']) for r in clean if int(r['ev']) == ev and float(r['scale']) == s
                 and r['code'] == code]
            ax.plot(np.full(len(v), x + off[code]), v, MARKERS[code], color=COLOURS[code], ms=3.5, alpha=0.7,
                    label=LABELS[code] if (ev, s) == conds[0] else None)
            numbers += [dict(panel='a', ev=ev, scale=s, code=code, value=repr(x)) for x in v]
    for counts, shade in ((wp.COUNTS[-2], '0.95'), (wp.COUNTS[-1], '0.85')):
        err = 100 * float(np.median([float(t['series_err']) for t in table if float(t['counts']) == counts
                                     and t['code'] == 'as_is']))
        ax.axhspan(-err, err, color=shade, zorder=0, label='± a series mean\'s error at %.0e counts (median %.2f %%)'
                   % (counts, err))
        numbers.append(dict(panel='a', ev='', scale='', code='band', counts=repr(counts), value=repr(err)))
    ax.axhline(0, color='0.5', lw=0.8)
    ax.set_xticks(range(len(conds)))
    ax.set_xticklabels(['%d eV\n×%g' % c for c in conds], fontsize=8)
    ax.set_ylabel('reading of the noise-free series / its truth − 1  (%)')
    ax.set_title('(a) the pattern\'s exact effect on the Cu Kα area: one dot per spectrum\n(noise-free, the same at '
                 'every count level; pattern ×0, ×1 = ±2 %, ×2)', fontsize=10)
    ax.legend(fontsize=7.5, loc='lower left')

    # (b) the bias of the Poisson series in units of a series mean's error, ± 2 standard errors, at each count level
    for k, (ax, what, ylabel, title) in enumerate((
            (axes[1], 'bias', 'mean bias over 30 spectra / the error of a series\' mean',
             '(b) the bias averaged over 30 spectra, in a series mean\'s errors, ± 2 SE\n(Poisson, series of 10)'),
            (axes[2], 'pull_sd', 'pull SD  (1 = honest errors)',
             '(c) the pulls\' SD: (reading − truth) / error\n(Poisson, series of 10)'))):
        lv = {a: j for j, a in enumerate(wp.COUNTS)}
        for code in wp.CODES:
            for t in table:
                if t['code'] != code:
                    continue
                x = xs[(int(t['ev']), float(t['scale']))] + off[code] + (lv[float(t['counts'])] - 1.5) * 0.04
                se = float(t['series_err'])
                v = float(t[what]) / se if what == 'bias' else float(t[what])
                e = 2 * float(t['bias_se']) / se if what == 'bias' else 0.0
                ax.errorbar([x], [v], yerr=[e] if e else None, fmt=MARKERS[code], color=COLOURS[code], ms=4,
                            alpha=0.3 + 0.23 * lv[float(t['counts'])], lw=0.8,
                            label=LABELS[code] if (t['ev'], t['scale'], t['counts']) == (table[0]['ev'], table[0]['scale'],
                                                                                         table[0]['counts']) else None)
                numbers.append(dict(panel='bc'[k], ev=t['ev'], scale=t['scale'], code=code,
                                    value=repr(v), counts=t['counts'], err=repr(e)))
        ax.axhline(0 if what == 'bias' else 1, color='0.5', lw=0.8)
        if what == 'bias':
            for yv in (-1, 1):
                ax.axhline(yv, color='0.7', lw=0.8, ls=':')
        ax.set_xticks(range(len(conds)))
        ax.set_xticklabels(['%d eV\n×%g' % c for c in conds], fontsize=8)
        ax.set_ylabel(ylabel)
        ax.set_title(title + '; per code, left to right:\n1e3, 1e4, 1e5, 1e6 counts per spectrum (darker)',
                     fontsize=9)
    axes[2].legend(fontsize=7.5, loc='best')
    fig.suptitle('Does a periodic pattern in the channel widths need to change Fit lines? Synthetic spectra '
                 '(synthetic.mca_widths), Cu Kα at 10 keV beam energy', fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(wp.STUDY, 'fig1_width_pattern.png'), dpi=110)
    plt.close(fig)
    keys = ['panel', 'ev', 'scale', 'code', 'counts', 'value', 'err']
    with open(os.path.join(wp.STUDY, 'numbers.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')    # LF, as git stores it: equal bytes everywhere
        w.writeheader()
        for r in numbers:
            w.writerow({k: r.get(k, '') for k in keys})
    print('wrote %s' % os.path.join(wp.STUDY, 'fig1_width_pattern.png'))
