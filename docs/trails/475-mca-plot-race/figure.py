"""The race's figure and table: per step, the median of the replicates (marker) and their range (bar) against the
number of spectra, one colour per candidate; and a markdown table of the medians."""
import csv
import sys
from collections import defaultdict

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

src, png, md = sys.argv[1:4]
rows = list(csv.DictReader(open(src)))
STEPS = [('build', 'first drawing'), ('selection', 'selection change'), ('log_on', 'log y on'),
         ('zoom', 'zoom'), ('repaint', 'repaint (nothing changed)')]
NAMES = {'A': 'A  pyqtgraph as shipped', 'B': 'B  pyqtgraph, antialiased', 'C': 'C  matplotlib, tuned',
         'D': 'D  matplotlib as before #475', 'E': 'E  pyqtgraph, antialiased, 1 px lines'}
COL = {'A': 'tab:blue', 'B': 'tab:green', 'C': 'tab:orange', 'D': '0.6', 'E': 'tab:purple'}
data = defaultdict(list)
for r in rows:
    for s, _ in STEPS:
        data[(r['cand'], int(r['n']), s)].append(float(r[s]))
ns = sorted({int(r['n']) for r in rows})
CANDS = sorted({r['cand'] for r in rows})
fig, axes = plt.subplots(1, len(STEPS), figsize=(19, 4.6), constrained_layout=True)
for ax, (s, title) in zip(axes, STEPS):
    for c in CANDS:
        xs, med, lo, hi = [], [], [], []
        for n in ns:
            v = data.get((c, n, s))
            if not v:
                continue
            xs.append(n * (1 + 0.06 * CANDS.index(c)))      # a small offset so the bars don't overlap
            med.append(np.median(v)); lo.append(min(v)); hi.append(max(v))
        med, lo, hi = map(np.array, (med, lo, hi))
        ax.errorbar(xs, med, [med - lo, hi - med], fmt='o-', color=COL[c], ms=4, lw=1.2, capsize=2,
                    label=NAMES[c], alpha=0.6 if c == 'D' else 1.0)
    ax.set_xscale('log'); ax.set_yscale('log')
    ax.set_xlabel('spectra drawn'); ax.set_title(title)
    ax.axhline(0.1, color='0.8', lw=0.8, ls=':')
    ax.grid(True, which='major', color='0.92')
axes[0].set_ylabel('seconds until painted (median, range of replicates)')
axes[0].legend(loc='upper left', fontsize='small', frameon=False)
reps = max(len(v) for v in data.values())
fig.suptitle('MCA spectra plot: like-for-like race, synthetic 2048-channel spectra, 3022 x 600 px, Windows Qt, '
             'each run a fresh process, candidates in turn; %d replicates%s. Dotted: 0.1 s'
             % (reps, ' (D: 2 at 300 and 1000)' if 'D' in CANDS else ''), fontsize=10)
fig.savefig(png, dpi=110)

with open(md, 'w', encoding='utf-8') as f:
    f.write('| spectra | step | ' + ' | '.join(NAMES[c] for c in CANDS) + ' |\n')
    f.write('|---|---|' + '---|' * len(CANDS) + '\n')
    for n in ns:
        for s, title in STEPS:
            m = [np.median(data[(c, n, s)]) if data.get((c, n, s)) else float('nan') for c in CANDS]
            f.write('| %d | %s | ' % (n, title) + ' | '.join('%.3f' % v for v in m) + ' |\n')
print('ok')
