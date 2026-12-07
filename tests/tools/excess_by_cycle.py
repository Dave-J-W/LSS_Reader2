"""#504 (addendum A9): C112's within-scan excess and C113's fixed-position noise by facility run cycle, the
public side.

The private scripts (``sample_data/private/xr/scripts/x504_*.py``) write the derived tables of
``docs/studies/excess_scatter/by_cycle/``: ``beamtimes.csv`` (each beamtime's hash label, run cycle, energy and
settings), ``per_beamtime.csv``, ``per_cycle.csv``, ``per_cycle_counts.csv``, ``group_tests.csv``,
``group_fits.csv``, ``group_permutation.csv`` and ``closure_by_beamtime.csv``. This script reads only those
committed tables and C113's ``series.csv`` and ``per_series.csv`` (no private file), and writes:

- ``time_stability_by_cycle.csv``: C113's series grouped by run cycle and by C113's own groups;
- ``closure_by_cycle.csv``: the per-beamtime closure summed up by cycle, only where a beamtime's excess is seen;
- ``trend.csv``: Spearman's rho, with a permutation p, of X per beamtime against the beamtimes' order in time, and
  of the counting scale against X;
- ``counting_scale.csv``: the counting scale per cycle and per beamtime, model (a)'s and model (c)'s (the
  calibrated one), under both truths;
- ``by_cycle.png``: (a) X per beamtime in time order with its bootstrap over scans, the counting-only replays and
  model (c) per cycle; (b) the counting scale s over replay by counts, per cycle; (c) C113's u at 10 s per series;
- with ``--columns``: the ``run_cycle`` column beside the beamtime label in C112's ``runs.csv`` and
  ``hierarchy.csv`` and C113's ``series.csv`` and ``per_series.csv``, in place (#504 item 1). Run it again
  after their private scripts remake them.

    python tests/tools/excess_by_cycle.py [--out DIR] [--tables docs/studies/excess_scatter/by_cycle] [--columns]
"""
import argparse
import csv
import io
import math
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'docs', 'studies', 'excess_scatter', 'by_cycle')
C112 = os.path.join(ROOT, 'docs', 'studies', 'excess_scatter', 'per_run')
C113 = os.path.join(ROOT, 'docs', 'studies', 'time_stability')
BINS = ('<1e4', '1e4-1e5', '1e5-1e6', '>=1e6')
COLOURS = {'2025-3': '#7b3294', '2026-1': '#1b7837', '2026-2': '#2166ac', '2026-3a': '#e08214', '2026-3b': '#b2182b'}


def read(path):
    with open(path, encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


def num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return math.nan
    return x


def beamtimes(out):
    return {r['beamtime']: r for r in read(os.path.join(out, 'beamtimes.csv'))}


# ------------------------------------------------------------------------------------ item 1: the columns
def add_column(path, key, cycle_of):
    """Insert (or refresh) a ``run_cycle`` column right after ``key``; every other cell is kept as written."""
    with open(path, encoding='utf-8', newline='') as fh:
        text = fh.read()
    nl = '\r\n' if '\r\n' in text else '\n'
    rows = [r for r in csv.reader(io.StringIO(text, newline='')) if r]    # quoted fields may hold newlines
    head = rows[0]
    if 'run_cycle' in head:
        j = head.index('run_cycle')
        rows = [r[:j] + r[j + 1:] for r in rows]
        head = rows[0]
    i = head.index(key)
    out = [head[:i + 1] + ['run_cycle'] + head[i + 1:]]
    for r in rows[1:]:
        out.append(r[:i + 1] + [cycle_of(r)] + r[i + 1:])
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        csv.writer(fh, lineterminator=nl).writerows(out)


def columns(bts):
    cyc = {b: r['run_cycle'] for b, r in bts.items()}
    runs = read(os.path.join(C112, 'runs.csv'))
    bt_of_run = {r['run']: r['beamtime'] for r in runs}
    head =next(csv.reader([open(os.path.join(C112, 'runs.csv'), encoding='utf-8').readline()]))
    ib = head.index('beamtime')
    add_column(os.path.join(C112, 'runs.csv'), 'beamtime', lambda r: 'all' if r[ib] == 'all' else cyc[r[ib]])
    head = next(csv.reader([open(os.path.join(C112, 'hierarchy.csv'), encoding='utf-8').readline()]))
    il = head.index('label')
    add_column(os.path.join(C112, 'hierarchy.csv'), 'label',     # a beamtime, a run, or a pooled row ('')
               lambda r: cyc.get(r[il]) or cyc.get(bt_of_run.get(r[il]), ''))
    for name in ('series.csv', 'per_series.csv'):
        p = os.path.join(C113, name)
        head = next(csv.reader([open(p, encoding='utf-8').readline()]))
        k = head.index('beamtime')
        add_column(p, 'beamtime', lambda r, k=k: cyc[r[k]])


# ------------------------------------------------------------------------------------ item 4: C113 by cycle
LOW_BG = 0.5        # C113: where the background is half the box or more, the net is small and its relative u
#                     means little (one reads -670 %)
MIN_MEDIAN = 3      # a median of fewer series is not given
LIN = 0.5           # panel (c)'s y axis is linear within +-LIN %


def c113_series(bts):
    """C113's per_series rows, each with its background share from series.csv."""
    bg = {r['series']: num(r['background_share']) for r in read(os.path.join(C113, 'series.csv'))}
    rows = read(os.path.join(C113, 'per_series.csv'))
    for r in rows:
        r['background_share'] = bg[r['series']]
        r['run_cycle'] = bts[r['beamtime']]['run_cycle']
    return rows


def time_stability_rows(bts):
    """Per cycle and C113 group: how many series show an excess at 2 s and 10 s (the interval above 0), include
    0 or lie below; the median and range of u over the series with background share under LOW_BG."""
    rows = c113_series(bts)
    out = []
    for c in sorted({r['run_cycle'] for r in rows}):
        for g in sorted({r['group'] for r in rows if r['run_cycle'] == c}):
            sel = [r for r in rows if r['run_cycle'] == c and r['group'] == g]
            low = [r for r in sel if r['background_share'] < LOW_BG]
            row = dict(run_cycle=c, group=g, series=len(sel), beamtimes=len({r['beamtime'] for r in sel}),
                       energy_keV=' '.join(sorted({bts[r['beamtime']]['energy_keV'] for r in sel})),
                       counts_per_frame_median='%.3g' % st.median(num(r['counts_per_frame']) for r in sel),
                       low_background=len(low))
            for T in ('2s', '10s'):
                have = [r for r in sel if math.isfinite(num(r['u_%s' % T])) and math.isfinite(num(r['u_%s_lo' % T]))]
                row['u_%s_measured' % T] = len(have)
                row['u_%s_above_0' % T] = sum(1 for r in have if num(r['u_%s_lo' % T]) > 0)
                row['u_%s_below_0' % T] = sum(1 for r in have if num(r['u_%s_hi' % T]) < 0)
                u = [num(r['u_%s' % T]) for r in have if r['background_share'] < LOW_BG]
                ok = len(u) >= MIN_MEDIAN
                row['u_%s_low_bg_median_pct' % T] = '%.3g' % st.median(u) if ok else ''
                row['u_%s_low_bg_min_pct' % T] = '%.3g' % min(u) if u else ''
                row['u_%s_low_bg_max_pct' % T] = '%.3g' % max(u) if u else ''
            out.append(row)
    return out


MIN_CLOSURE_WINDOWS = 10   # a beamtime's counts bin with fewer windows is left out of the closure by cycle


def closure_rows(tables):
    """The per-beamtime closure by cycle, over each cycle's beamtimes with at least MIN_CLOSURE_WINDOWS windows in
    the counts bin: a share only where the data's s sits above its counting-only replays' 84th percentile under
    both truths (the excess is seen); the share is the mean of the two truths' shares; its median and range over
    those beamtimes."""
    rows = [r for r in read(os.path.join(tables, 'closure_by_beamtime.csv')) if r['counts'] in BINS]
    res = []
    for c in sorted({r['run_cycle'] for r in rows}):
        for b in BINS:
            sel = [r for r in rows if r['run_cycle'] == c and r['counts'] == b
                   and num(r['windows']) >= MIN_CLOSURE_WINDOWS]
            seen = [r for r in sel if all(num(r['s_data']) > num(r['s_counting_%s_hi' % t]) for t in ('M', 'S'))]
            sh = [st.mean([num(r['share_M']), num(r['share_S'])]) for r in seen
                  if all(math.isfinite(num(r['share_%s' % t])) for t in ('M', 'S'))]
            res.append(dict(run_cycle=c, counts=b, beamtimes=len(sel), excess_seen=len(seen),
                            share_median='%.2f' % st.median(sh) if sh else '',
                            share_min='%.2f' % min(sh) if sh else '', share_max='%.2f' % max(sh) if sh else ''))
    return res


MIN_WINDOWS = 200   # the trend's second subset: beamtimes whose X rests on at least this many windows
PERMUTATIONS = 20000
X_AT_BOUND = 1e-6   # model (c)'s X below this is the fit at its bound, 0: such X tie at 0 in the ranks


def _ranks(v):
    import numpy as np
    order = np.argsort(v, kind='stable')
    r = np.empty(len(v))
    r[order] = np.arange(len(v))
    for x in set(v):                     # ties share their mean rank
        same = [i for i, y in enumerate(v) if y == x]
        r[same] = np.mean(r[same])
    return r


def _x(r):
    x = num(r['x_c'])
    return 0.0 if x < X_AT_BOUND else x


def _spearman(a, b, seed=504):
    """Spearman's rho of two equal-length lists of finite numbers, with a two-sided permutation p, (b + 1) / (m + 1)
    over m shuffles of the first."""
    import numpy as np
    k, x = _ranks(a), _ranks(b)
    rho = float(np.corrcoef(k, x)[0, 1])
    rng = np.random.default_rng(seed)
    perm = np.array([np.corrcoef(rng.permutation(k), x)[0, 1] for _ in range(PERMUTATIONS)])
    return rho, (int(np.sum(np.abs(perm) >= abs(rho) - 1e-12)) + 1) / (PERMUTATIONS + 1)


def trend_rows(tables):
    """Spearman's rho, with a permutation p, per beamtime: model (c)'s X against the beamtimes' time order (a drift
    over time, beside the per-cycle step tests), for all and for those with >= MIN_WINDOWS windows; and model (a)'s
    counting scale (s over its replays' median, truth M) against X (does the scale follow X?). Beamtimes whose X
    or scale is missing are left out; X at its bound counts as 0."""
    pb = [r for r in read(os.path.join(tables, 'per_beamtime.csv'))
          if math.isfinite(num(r['x_c'])) and math.isfinite(num(r['scale_over_rep_M']))]
    out = []
    for pair, name, sel, a_of, b_of in (
            ('X against order in time', 'all beamtimes', pb, lambda r: int(r['order']), _x),
            ('X against order in time', 'beamtimes with >= %d windows' % MIN_WINDOWS,
             [r for r in pb if int(r['n_windows']) >= MIN_WINDOWS], lambda r: int(r['order']), _x),
            ('counting scale (a, M) against X', 'all beamtimes', pb, _x, lambda r: num(r['scale_over_rep_M']))):
        rho, p = _spearman([a_of(r) for r in sel], [b_of(r) for r in sel])
        out.append(dict(pair=pair, subset=name, beamtimes=len(sel), spearman_rho='%.3f' % rho,
                        p_permutation='%.4f' % p, permutations=PERMUTATIONS))
    return out


def counting_scale_rows(tables):
    """The counting scale, s over its counting-only replays' median, per cycle and per beamtime, under both truths:
    model (a)'s (s alone: it takes up X where X shows) and model (c)'s (s beside X: the calibrated counting scale
    that a separate X term would sit on). (a)'s is the tables' own ``scale_over_rep``; (c)'s is the ratio of
    their 4-digit s, so good to about 0.001."""
    out = []
    for level, name in (('cycle', 'per_cycle.csv'), ('beamtime', 'per_beamtime.csv')):
        for r in read(os.path.join(tables, name)):
            row = dict(level=level, label=r.get('beamtime', r['run_cycle']), run_cycle=r['run_cycle'],
                       order=r.get('order', ''), windows=r['n_windows'], x_c_pct='%.4g' % (100 * num(r['x_c'])))
            for t in ('M', 'S'):
                row['scale_a_%s' % t] = r['scale_over_rep_%s' % t]
            for t in ('M', 'S'):
                row['scale_c_%s' % t] = '%.3f' % (num(r['s_c']) / num(r['s_c_rep_%s' % t]))
            out.append(row)
    return out


def write(path, rows):
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


# ------------------------------------------------------------------------------------------------ figure
def figure(tables, out_dir, bts):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    pb = read(os.path.join(tables, 'per_beamtime.csv'))
    pc = read(os.path.join(tables, 'per_cycle_counts.csv'))
    gt = read(os.path.join(tables, 'group_tests.csv'))
    pcy_all = read(os.path.join(tables, 'per_cycle.csv'))
    pcy = [r for r in pcy_all if r['run_cycle'] in COLOURS]
    gp = read(os.path.join(tables, 'group_permutation.csv'))
    tr = [r for r in read(os.path.join(out_dir, 'trend.csv')) if r['pair'] == 'X against order in time']
    fig, ax = plt.subplots(3, 1, figsize=(11.5, 14.5))
    fig.subplots_adjust(left=0.085, right=0.985, top=0.875, bottom=0.05, hspace=0.47)
    fig.text(0.08, 0.985, '#504: the excess by facility run cycle (C112\'s 17 beamtimes, C113\'s series)',
             fontsize=13, weight='bold', va='top')
    fig.text(0.08, 0.966, 'Every private beamtime is after the 2025-12-01 upgrade line, so no "before" group exists. '
             'Beamtimes in time order; cycles from the APS schedules.', fontsize=9.5, va='top')

    # (a) X per beamtime
    a = ax[0]
    xs = []
    for r in pb:
        k = int(r['order']); c = r['run_cycle']; col = COLOURS[c]
        x = 100 * num(r['x_c'])
        a.plot([k, k], [100 * num(r['x_c_boot_2p5']), 100 * num(r['x_c_boot_97p5'])], color=col, lw=1)
        a.plot([k, k], [100 * num(r['x_c_boot_lo']), 100 * num(r['x_c_boot_hi'])], color=col, lw=4, alpha=0.6)
        a.plot(k, x, 'o', color=col, ms=6, zorder=3)
        hi = 100 * max(num(r['x_c_rep_M_hi']), num(r['x_c_rep_S_hi']))
        a.fill_between([k - 0.35, k + 0.35], 0, hi, color='0.85', zorder=0)
        xs.append((k, c))
    for r in pcy:                                    # model (c) on each cycle's windows: the summary's section 1
        ks = [k for k, c in xs if c == r['run_cycle']]
        if ks:
            a.plot([min(ks) - 0.4, max(ks) + 0.4], [100 * num(r['x_c'])] * 2, color=COLOURS[r['run_cycle']], lw=2,
                   ls='--')
    one = [r for r in pcy_all if r['run_cycle'] == 'all'][0]
    a.axhline(100 * num(one['x_c']), color='k', lw=0.8, ls=':')
    a.set_xticks([k for k, _ in xs])
    a.set_xticklabels([r['beamtime'] for r in pb], rotation=45, ha='right', fontsize=8)
    a.set_ylabel('X, model (c), % of R per point')
    t1 = [r for r in gt if r['subset'] == 'all' and r['free'] == 'X']
    words = '; '.join('%s → %s: Δln L %.1f for %s more (simulated null 95 %%: %.1f; p %s)' % (
        r['null'], r['alternative'], num(r['dlnl']), r['extra_parameters'], num(r['null_95']),
        ('< %.2f' % (1 / num(r['n_null']))) if num(r['p_null']) == 0 else '%.2f' % num(r['p_null'])) for r in t1)
    p1 = [r for r in gp if r['subset'] == 'all' and r['free'] == 'X'][0]
    perm = ('one → cycle against the cycle labels shuffled among whole beamtimes (%s shuffles): shuffled median %.1f, '
            '95 %% %.1f; p %.3f' % (p1['shuffles'], num(p1['shuffled_median']), num(p1['shuffled_95']),
                                    num(p1['p_shuffled'])))
    trend = 'Spearman ρ of X per beamtime against time order: ' + '; '.join('%s (%s: %s; permutation p %.2f)' % (
        r['spearman_rho'], r['subset'], r['beamtimes'], num(r['p_permutation'])) for r in tr)
    a.set_title('(a) X per beamtime: dot = fit, thick bar = bootstrap over scans 16–84 %%, thin = 2.5–97.5 %%; '
                'grey = counting-only replays\' 84 %% (no excess);\ndashed = model (c) on each cycle\'s windows, '
                'dotted = on all windows (%.3f %%).\n%s\n%s.\n%s' % (100 * num(one['x_c']), words, perm, trend),
                fontsize=8.5, loc='left')
    handles = [plt.Line2D([], [], color=COLOURS[c], marker='o', ls='', label=c) for c in COLOURS if c != '2026-3b']
    a.legend(handles=handles, fontsize=8, ncol=4, loc='upper right', title='run cycle', title_fontsize=8)
    a.text(0.995, 0.03, 'NOT SHOWN: 2026-3b (B079d) has no C112 run.', transform=a.transAxes, ha='right', fontsize=8)
    a.set_xlim(0.3, len(pb) + 0.7)
    a.set_ylim(0, max(100 * num(r['x_c_boot_97p5']) for r in pb) * 1.08)

    # (b) the counting scale by counts, per cycle
    b = ax[1]
    drawn = [c for c in list(COLOURS) + ['all'] if any(r['run_cycle'] == c for r in pc)]
    offset = {c: 0.06 * (i - (len(drawn) - 1) / 2) for i, c in enumerate(drawn)}     # side by side, 'all' too
    for c in sorted({r['run_cycle'] for r in pc}):
        sel = {r['counts']: r for r in pc if r['run_cycle'] == c}
        xx = [i for i, nm in enumerate(BINS) if nm in sel]
        yM = [num(sel[BINS[i]]['s_ratio_M']) for i in xx]
        yS = [num(sel[BINS[i]]['s_ratio_S']) for i in xx]
        y = [(m + s) / 2 for m, s in zip(yM, yS)]
        col = COLOURS.get(c, 'k')
        lab = '%s (%s windows)' % (c, sum(int(sel[BINS[i]]['n']) for i in xx))
        b.errorbar([i + offset[c] for i in xx], y,
                   yerr=[[m - min(p, q) for m, p, q in zip(y, yM, yS)], [max(p, q) - m for m, p, q in zip(y, yM, yS)]],
                   color=col, marker='o' if c != 'all' else 's', ls='-' if c != 'all' else '--', lw=1.5 if c != 'all' else 1,
                   capsize=3, label=lab)
    b.axhline(1, color='0.5', lw=0.8)
    b.set_xticks(range(len(BINS)))
    b.set_xticklabels(['%s counts per point' % nm for nm in BINS])
    b.set_xlim(-0.5, len(BINS) - 0.5)
    b.set_ylabel('model (a)\'s s, data / counting-only replay')
    b.set_title('(b) The counting scale by counts, per cycle: dot = mean of the two truths (slab model M, spline S), '
                'bar = the two truths\' span; 1 = counting alone', fontsize=8.5, loc='left')
    b.legend(fontsize=8, ncol=3, loc='upper left')

    # (c) C113's u at 10 s per series: the still and bright series, and the faint ones with a small background
    c_ = ax[2]
    ps = c113_series(bts)
    keep = [r for r in ps if r['group'] in ('still', 'bright 10 s')
            or (r['group'].startswith('faint') and r['background_share'] < LOW_BG)]
    left = [r for r in ps if r not in keep]
    k = 0
    ticks, labels, ys = [], [], []
    for c in sorted({r['run_cycle'] for r in keep}):
        sel = sorted([r for r in keep if r['run_cycle'] == c],
                     key=lambda r: (int(bts[r['beamtime']]['order']), r['series']))
        x0, n = k, 0
        for r in sel:
            u, lo, hi = num(r['u_10s']), num(r['u_10s_lo']), num(r['u_10s_hi'])
            if not math.isfinite(u):
                continue
            mk = 'o' if r['group'].startswith('faint') else ('s' if r['group'] == 'still' else 'D')
            c_.errorbar(k, u, yerr=[[u - lo], [hi - u]] if math.isfinite(lo) else None, color=COLOURS[c], marker=mk,
                        ms=4, lw=1, capsize=2)
            ys += [lo, hi]
            k += 1; n += 1
        ticks.append((x0 + k - 1) / 2)
        labels.append('%s\n%d series, %s keV' % (c, n, ' '.join(sorted({bts[r['beamtime']]['energy_keV'] for r in sel}))))
        k += 1.5
    c_.axhline(0, color='0.5', lw=0.8)
    c_.set_xticks(ticks); c_.set_xticklabels(labels, fontsize=8.5)
    ys = [y for y in ys if math.isfinite(y)]
    # one faint series reads 24 %, the still series 0.03-0.2 %: a linear axis would flatten them, so linear
    # within +-LIN % and logarithmic beyond
    c_.set_yscale('symlog', linthresh=LIN, linscale=2)
    c_.set_ylim(min(min(ys) * 1.6, -LIN), max(ys) * 1.6)
    tk = [t for t in (-20, -10, -5, -2, -1, -0.5, -0.25, 0, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50)
          if c_.get_ylim()[0] <= t <= c_.get_ylim()[1]]
    c_.set_yticks(tk); c_.set_yticklabels(['%g' % t for t in tk])
    c_.minorticks_off()
    c_.grid(axis='y', color='0.92', lw=0.6)
    c_.set_ylabel('u at T = 10 s, %% (excess over counting)\nlinear within ±%g %%, log beyond' % LIN)
    c_.set_title('(c) C113\'s fixed-position series at 10 s, by cycle, with C113\'s intervals:\ncircle = faint 10 s '
                 'frames with background share < %.1f; square = still, bright 1 s frames; diamond = bright 10 s '
                 'frames' % LOW_BG, fontsize=8.5, loc='left')
    c_.text(0.995, 0.03, 'NOT SHOWN: 2025-3 has no fixed-position series;\n%d faint series with background share '
            '>= %.1f (their net is small,\nits relative u means little: C113); %d changing or other series of B079d.'
            % (sum(1 for r in left if r['group'].startswith('faint')), LOW_BG,
               sum(1 for r in left if not r['group'].startswith('faint'))),
            transform=c_.transAxes, ha='right', va='bottom', fontsize=8)
    fig.savefig(os.path.join(out_dir, 'by_cycle.png'), dpi=110)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', default=OUT, help='where the figure and the two summary tables go')
    ap.add_argument('--tables', default=OUT, help='the committed by_cycle tables the private scripts wrote')
    ap.add_argument('--columns', action='store_true',
                    help='also add run_cycle to C112\'s runs.csv and hierarchy.csv and C113\'s series tables, '
                         'in place in the repository')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    bts = beamtimes(a.tables)
    if a.columns:
        columns(bts)
    write(os.path.join(a.out, 'time_stability_by_cycle.csv'), time_stability_rows(bts))
    write(os.path.join(a.out, 'closure_by_cycle.csv'), closure_rows(a.tables))
    write(os.path.join(a.out, 'trend.csv'), trend_rows(a.tables))
    write(os.path.join(a.out, 'counting_scale.csv'), counting_scale_rows(a.tables))
    figure(a.tables, a.out, bts)
    print('wrote', a.out)


if __name__ == '__main__':
    sys.exit(main())
