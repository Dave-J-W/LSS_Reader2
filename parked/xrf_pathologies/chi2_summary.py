import csv
import os
import sys

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C   # noqa: E402

R = list(csv.DictReader(open(os.path.join(HERE, 'out', 'chi2_rows.csv'), encoding='utf-8')))
f = lambda v: float(v) if v not in ('', None) else np.nan
by = {}
for r in R:
    by.setdefault(r['condition'], []).append(r)
wins = {r['condition']: r for r in csv.DictReader(open('docs/studies/xrf_shootout/wins.csv', encoding='utf-8'))}
out = []
print('%-14s %8s %6s %6s %6s | %6s %6s | %6s %7s' % ('condition', 'xbias', 'xchi', 'xflag', 'rchi', 'rflag', 'x>r*1.5',
                                                     'kept', 'keptbias'))
for name in C.ORDER:
    rows = by[name]
    t = f(rows[0]['truth'])
    xe = np.array([f(r['xeray']) for r in rows])
    xc = np.array([f(r['xeray_chi2']) / f(r['xeray_dof']) for r in rows])
    xp = np.array([stats.chi2.sf(f(r['xeray_chi2']), f(r['xeray_dof'])) for r in rows])
    rc = np.array([f(r.get('reader_chi2')) / f(r.get('reader_dof')) if r.get('reader_chi2') else np.nan for r in rows])
    rp = np.array([stats.chi2.sf(f(r['reader_chi2']), f(r['reader_dof'])) if r.get('reader_chi2') else np.nan
                   for r in rows])
    flag = xp < 0.01
    rel = xe / t - 1
    kept = ~flag
    both = np.isfinite(rc)
    worse = (xc > 1.5 * rc)[both] if both.any() else np.array([])
    d = dict(condition=name, xbias=float(np.mean(rel)), xchi=float(np.median(xc)), xflag=float(np.mean(flag)),
             rchi=float(np.nanmedian(rc)) if both.any() else np.nan,
             rflag=float(np.nanmean(rp[both] < 0.01)) if both.any() else np.nan,
             worse=float(np.mean(worse)) if worse.size else np.nan, kept=float(np.mean(kept)),
             keptbias=float(np.mean(rel[kept])) if kept.any() else np.nan,
             won=wins.get(name, {}).get('other_best') == 'xeray', n=len(rows))
    out.append(d)
    print('%-14s %+8.3f %6.2f %6.2f %6.2f | %6.2f %6.2f | %6.2f %+7.3f %s' % (
        name, d['xbias'], d['xchi'], d['xflag'], d['rchi'], d['rflag'], d['worse'], d['kept'], d['keptbias'],
        'WON' if d['won'] else ''))
import json
json.dump(out, open(os.path.join(HERE, 'out', 'chi2_summary.json'), 'w'), indent=1)
