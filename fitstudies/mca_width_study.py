"""The channel-width test of ``lss_core.fitcore.mca_checks`` before and after #419, on ``synthetic.mca_widths``.

Each seed gives one spectrum (the default period-4 pattern of +2, -1, -2, +1 %, drift 0.3, random width scatter
0.3 %), its pattern-free twin (the same random widths), and the twin of the same seed without width scatter.
Each is drawn (Poisson) at 1e7, 1e8 and 1e9 counts and tested by:

- ``old``: the check as it was at ad0c255 (``fitstudies/mca_checks_before_419.py``), defaults;
- ``old, masks off``: the same with the curvature-significance mask off (``max_curvature_z=inf``) and the
  dispersion refusal bypassed (``variance_scale=1``), on the patterned spectra only: what it then finds;
- ``new``: ``lss_core.fitcore.mca_checks.channel_width_pattern``, defaults.

A false alarm is a twin reported as found. The test's nominal level is ``alpha`` = 1e-3 over its four periods
(Bonferroni: at most alpha); each period's p-values should be uniform on a twin, so the fraction below 0.05 is
given beside 0.05. Intervals are Clopper-Pearson 95 %.

    python -m fitstudies.mca_width_study --seeds 200 --jobs 8 [--csv runs.csv]

Public and synthetic only; about 2 s per seed on one core. Until 2026-12-16 (#648) this was xrf-fitbench's
``scripts/mca_width_study.py``.
"""
import argparse
import csv
import os
from multiprocessing import Pool

import numpy as np
from scipy import stats

from lss_core.fitcore import mca_checks as new
from synthetic import mca_widths as mw

from fitstudies import mca_checks_before_419 as old

LEVELS = (1e7, 1e8, 1e9)
PERIODS = (2, 3, 4, 8)
CHECKS = {
    'old': lambda c: old.channel_width_pattern(c),
    'old, masks off': lambda c: old.channel_width_pattern(c, max_curvature_z=np.inf, variance_scale=1.0),
    'new': lambda c: new.channel_width_pattern(c),
}


def _kept(check, c, r):
    """The channels the test used: the new check's weights; the old one's mask, made again."""
    if check == 'new':
        return 0 if r['weights'] is None else int(np.sum(r['weights'] > 0))
    z = np.inf if check == 'old, masks off' else 5.0
    return int(old._mask(c, old._smooth(c, old._LCM), 20.0, 0.3, z, 1.0).sum())


def _row(seed, total, kind, check, c, r, truth=None):
    w = r.get('weights')
    row = dict(seed=seed, total=total, kind=kind, check=check, found=bool(r['found']), period=r['period'] or 0,
               refused=bool(r['refused']), dispersion=r['dispersion'], width_scatter=r.get('width_scatter'),
               kept=_kept(check, c, r), amp_err=None, sig_periods='')
    tests = r['tests']
    for p in PERIODS:
        row['p%d' % p] = tests[p][2] if p in tests else None
    lvl = 1e-3 / len(PERIODS)
    row['sig_periods'] = ' '.join(str(p) for p in sorted(tests) if tests[p][2] < lvl and tests[p][3] >= 0.003)
    if truth is not None and r['found'] and r['period'] == truth.period:
        want = truth.amplitude(w, widths=truth.periodic)
        row['amp_err'] = float(np.abs(np.asarray(r['amplitude']) - want).max())
    return row


def work(seed):
    rows = []
    spec, plain = mw.make(seed), mw.make(seed, scatter=0.0)
    for j, total in enumerate(LEVELS):
        draws = (('pattern', spec.draw(np.random.default_rng([seed, j, 0]), total), spec.truth),
                 ('twin', spec.draw(np.random.default_rng([seed, j, 1]), total, twin=True), None),
                 ('twin, no width scatter', plain.draw(np.random.default_rng([seed, j, 2]), total, twin=True), None))
        for kind, c, truth in draws:
            for name, f in CHECKS.items():
                if name == 'old, masks off' and kind != 'pattern':
                    continue
                rows.append(_row(seed, total, kind, name, c, f(c), truth))
    return rows


def _ci(k, n):
    lo = stats.beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0
    hi = stats.beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return '%d/%d [%.3f, %.3f]' % (k, n, lo, hi)


def _q(x, fmt='%.3f'):
    x = np.array([v for v in x if v is not None], float)
    if not len(x):
        return '-'
    return (fmt + ' [' + fmt + ', ' + fmt + ']') % (np.median(x), x.min(), x.max())


def summary(rows):
    out = []
    for total in LEVELS:
        out.append('\n## %.0e counts' % total)
        for check in CHECKS:
            for kind in ('pattern', 'twin', 'twin, no width scatter'):
                rr = [r for r in rows if r['total'] == total and r['check'] == check and r['kind'] == kind]
                if not rr:
                    continue
                n = len(rr)
                per = {}
                for r in rr:
                    key = 'refused' if r['refused'] else (r['period'] if r['found'] else 'none')
                    per[key] = per.get(key, 0) + 1
                sig = {}
                for r in rr:
                    for p in r['sig_periods'].split():
                        sig[p] = sig.get(p, 0) + 1
                line = '%-15s %-23s n %d | outcome %s' % (check, kind, n, ', '.join(
                    '%s: %d' % kv for kv in sorted(per.items(), key=lambda kv: str(kv[0]))))
                if kind == 'pattern':
                    line += ' | significant (p < alpha/4, amplitude >= 0.003): %s' % (
                        ', '.join('%s: %d' % kv for kv in sorted(sig.items(), key=lambda kv: int(kv[0]))) or '-')
                    line += ' | amplitude error (found as 4) %s' % _q([r['amp_err'] for r in rr], '%.4f')
                else:
                    line += ' | false alarms %s (nominal at most 0.001)' % _ci(sum(r['found'] for r in rr), n)
                    made = [r for r in rr if not r['refused'] and r['p4'] is not None]
                    line += ' | p < 0.05: ' + ', '.join('%d: %d/%d' % (p, sum(r['p%d' % p] < 0.05 for r in made),
                                                                        len(made)) for p in PERIODS)
                line += ' | kept channels %s | dispersion %s | width scatter %s' % (
                    _q([r['kept'] for r in rr], '%.0f'), _q([r['dispersion'] for r in rr]),
                    _q([r['width_scatter'] for r in rr], '%.4f'))
                out.append(line)
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--seeds', type=int, default=200)
    ap.add_argument('--first-seed', type=int, default=0)
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument('--csv', default=None, help='write every row here')
    a = ap.parse_args(argv)
    seeds = range(a.first_seed, a.first_seed + a.seeds)
    with Pool(a.jobs) as pool:
        rows = [r for rr in pool.imap_unordered(work, seeds) for r in rr]
    rows.sort(key=lambda r: (r['total'], r['kind'], r['check'], r['seed']))
    if a.csv:
        with open(a.csv, 'w', newline='') as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    print('# mca_width_study: seeds %d to %d' % (seeds.start, seeds.stop - 1))
    print(summary(rows))


if __name__ == '__main__':
    main()
