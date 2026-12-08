"""#507: C112's within-scan excess against the setup and the sample height, the public side.

#507's two private scripts (in ``sample_data/private/xr/scripts/``, collect then analyse) write the derived tables
of ``docs/studies/excess_scatter/setup_height/``: ``setups.csv``, ``beamtime_setup.csv``, ``settings.csv``,
``alignment.csv``, ``correlations.csv``, ``binned.csv``, ``by_setup_cycle.csv``, ``plateau.csv`` and
``footprint.csv`` (hash labels, setup labels and run cycles only). This script reads those committed tables (all
but ``plateau.csv``, which the summary cites) and #504's ``by_cycle/per_beamtime.csv``, and draws
``setup_height.png``:

- (a) how the two height numbers of a scan are made (a schematic, no data);
- (b) the rank correlations, pooled within beamtimes, of each scan's X (two estimates) and faint excess with the time
  since its alignment, that alignment's change of centre, the S1 gap and how far its Sample_X sits from its
  beamtime's median, raw and with the counts and the Qz range held fixed, and of each set's X with its plateau
  below Qc and its footprint length; 95 % bootstrap over scans (sets);
- (c) model (c)'s X fitted per quartile of the time since alignment, (d) of the |change of centre|, the quartiles
  taken within beamtimes and pooled;
- (e) model (c)'s X per setup and cycle against its counting-only replays; (f) the faint s the same way;
- (g), (h) each beamtime's faint s over its replays and its X, by the setup ``beamtime_setup.csv`` gives it, with an
  exact rank test of the other setups against U1, pooled over the cycles and within them.

It also writes, beside the figure, ``setup_rank_test.csv`` (that test, on the beamtimes each version uses) and
``test_counts.csv`` (how many tests the tables hold and how many reach p < 0.05).

    python tests/tools/excess_setup_height.py [--tables docs/studies/excess_scatter/setup_height]
                                              [--by-cycle docs/studies/excess_scatter/by_cycle] [--out DIR]
"""
import argparse
import csv
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TABLES = os.path.join(ROOT, 'docs', 'studies', 'excess_scatter', 'setup_height')
BY_CYCLE = os.path.join(ROOT, 'docs', 'studies', 'excess_scatter', 'by_cycle')
RESP = (('X_eb', "X, shrunk to its run's population"), ('X_hat', "X, the scan's own maximum"),
        ('faint_S', 'faint s² excess (data less replay, S)'))
PRED = (('since_h', 'time since alignment'), ('abs_dF_um', '|change of centre|'), ('dF_um', 'change of centre'),
        ('s1_gap', 'S1 vertical gap'), ('sx_off_mm', 'Sample_X off its usual spot'))
SET_PRED = (('plateau_level', 'set: plateau below Qc'), ('footprint_mm', 'set: footprint length'))
SETUP_COLOURS = {'U1': '#2166ac', 'U2': '#e08214', 'U3': '#1b7837', 'all': '#444444'}
# each beamtime's quantity, its label, and the window count that marks it as resting on little (#504's columns)
BT_QUANT = (('s_over_rep_S_<1e4', "faint s over its replays' (S), #504's bin below 1e4 counts", 'windows_faint'),
            ('s_over_rep_M_<1e4', "faint s over its replays' (M), #504's bin below 1e4 counts", 'windows_faint'),
            ('x_c', 'X, model (c), per beamtime', 'windows_all'))
FEW_WINDOWS = 50                      # drawn open below this many windows (of the kind its quantity uses)


def read(path):
    with open(path, encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def settings_of(tables):
    """The private script's thresholds (settings.csv), by name."""
    return {r['name']: num(r['value']) for r in read(os.path.join(tables, 'settings.csv'))}


def forest_rows(corr, foot, setup):
    """(label, rho, lo, hi, partial, plo, phi, p, partial p, n, beamtimes) for the panel, in the panel's order."""
    out = []
    by = {(r['response'], r['predictor']): r for r in corr
          if r['scope'] == 'pooled within beamtimes' and r['setup'] == setup}
    for rk, rl in RESP:
        for pk, pl in PRED:
            r = by.get((rk, pk))
            if r is None or not math.isfinite(num(r.get('rho'))):
                continue
            out.append(('%s ~ %s' % (rl.split(' (')[0].split(',')[0] + ('' if rk != 'X_hat' else ' (own)'), pl),
                        num(r['rho']), num(r['rho_lo95']), num(r['rho_hi95']),
                        num(r['partial_rho']), num(r['partial_lo95']), num(r['partial_hi95']),
                        num(r['p_perm']), num(r['partial_p_perm']), int(num(r['scans'])), int(num(r['beamtimes']))))
    fb = {(r['response'], r['predictor']): r for r in foot if r['setup'] == setup}
    for rk in ('X_eb', 'X_hat'):
        for pk, pl in SET_PRED:
            r = fb.get((rk, pk))
            if r is None or not math.isfinite(num(r.get('rho'))):
                continue
            out.append(('%s ~ %s' % ('X' if rk == 'X_eb' else 'X (own)', pl), num(r['rho']), num(r['rho_lo95']),
                        num(r['rho_hi95']), math.nan, math.nan, math.nan, num(r['p_perm']), math.nan,
                        int(num(r['scans'])), int(num(r['beamtimes']))))
    return out


def ranks_of(v):
    """Ranks 1..n, ties averaged."""
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def exact_rank_test(vals, other, strata):
    """An exact two-sided rank test of the ``other`` beamtimes against the rest, within strata.

    T is the sum over strata of the others' centred rank fractions, (rank - (n + 1) / 2) / n, ranks taken within the
    stratum. Its null distribution is exact over every relabelling of the same number of beamtimes within each
    stratum, counted by rank sum (no list of combinations). A stratum with no other beamtime, or only others, carries
    no information and drops out. Returns (T, relabellings, p, the smallest p the test could give, the indices that
    entered)."""
    strata_idx = {}
    for i, s in enumerate(strata):
        strata_idx.setdefault(s, []).append(i)
    t_obs, terms, entered = 0.0, [], []
    for idx in strata_idx.values():
        n, k = len(idx), sum(1 for i in idx if other[i])
        if k in (0, n):
            continue
        entered += idx
        r2 = [int(round(2 * r)) for r in ranks_of([vals[i] for i in idx])]      # doubled ranks: integers
        ways = [dict() for _ in range(k + 1)]                                     # ways[j][doubled rank sum]
        ways[0][0] = 1
        for c, rr in enumerate(r2):
            for j in range(min(c + 1, k), 0, -1):
                for s, w in ways[j - 1].items():
                    ways[j][s + rr] = ways[j].get(s + rr, 0) + w
        centre = k * (n + 1) / 2.0
        terms.append({round((s / 2.0 - centre) / n, 10): w for s, w in ways[k].items()})
        t_obs += (sum(r2[j] for j, i in enumerate(idx) if other[i]) / 2.0 - centre) / n
    if not terms:
        return math.nan, 0, math.nan, math.nan, []
    dist = {0.0: 1}
    for opts in terms:
        nd = {}
        for t, w in dist.items():
            for o, wo in opts.items():
                key = round(t + o, 10)
                nd[key] = nd.get(key, 0) + w * wo
        dist = nd
    total = sum(dist.values())
    p = sum(w for t, w in dist.items() if abs(t) >= abs(t_obs) - 1e-9) / total
    top = max(abs(t) for t in dist)
    p_min = sum(w for t, w in dist.items() if abs(t) >= top - 1e-9) / total
    return t_obs, total, p, p_min, sorted(entered)


def median(v):
    v = sorted(v)
    if not v:
        return math.nan
    return v[len(v) // 2] if len(v) % 2 else 0.5 * (v[len(v) // 2 - 1] + v[len(v) // 2])


def beamtime_tests(bsetup, per_bt):
    """Each beamtime's faint s and X (#504's per_beamtime.csv) by its setup (beamtime_setup.csv): U1 against the
    other setups, pooled over the cycles and within them. Each row describes the beamtimes that test used. Returns
    (rows for setup_rank_test.csv, per-beamtime points for the panels)."""
    setup = {r['beamtime']: r['setup'] for r in bsetup}
    pts = []
    for r in per_bt:
        if r['beamtime'] not in setup:
            continue
        pts.append(dict(beamtime=r['beamtime'], cycle=r['run_cycle'], setup=setup[r['beamtime']],
                        windows_faint=num(r.get('n_<1e4')), windows_all=num(r.get('n_windows')),
                        **{k: num(r.get(k)) for k, _, _ in BT_QUANT}))
    out = []
    for k, lab, _ in BT_QUANT:
        use = [p for p in pts if math.isfinite(p[k])]
        vals = [p[k] for p in use]
        oth = [p['setup'] != 'U1' for p in use]
        for test, strata in (('pooled over cycles', ['all'] * len(use)), ('within cycles', [p['cycle'] for p in use])):
            t, total, p, p_min, entered = exact_rank_test(vals, oth, strata)
            u1 = sorted(vals[i] for i in entered if not oth[i])
            ov = [vals[i] for i in entered if oth[i]]
            out.append(dict(quantity=k, what=lab, test=test,
                            others=' and '.join(sorted(set(use[i]['setup'] for i in entered if oth[i]))),
                            cycles=' '.join(sorted(set(use[i]['cycle'] for i in entered))),
                            U1_beamtimes=len(u1), other_beamtimes=len(ov),
                            other_values=' '.join('%.4g' % v for v in ov),
                            U1_min=u1[0] if u1 else math.nan, U1_median=median(u1), U1_max=u1[-1] if u1 else math.nan,
                            U1_below_every_other=sum(1 for v in u1 if v < min(ov)) if ov else '',
                            U1_above_every_other=sum(1 for v in u1 if v > max(ov)) if ov else '',
                            T=t, relabellings=total, p_exact=p, p_smallest_possible=p_min))
    return out, pts


def test_counts(corr, foot, own_row):
    """How many tests correlations.csv and footprint.csv hold, and how many reach p < 0.05: per setup for the pooled
    rows, and per (response, predictor) for the per-beamtime rows, beside what chance alone gives (5 %)."""
    out = []
    pooled = [r for r in corr if r['scope'] == 'pooled within beamtimes'] + list(foot)
    for s in sorted(set(r['setup'] for r in pooled)):
        sub = [r for r in pooled if r['setup'] == s]
        for col, what in (('p_perm', 'raw'), ('partial_p_perm', 'counts and Qz range held')):
            ps = [num(r.get(col)) for r in sub]
            ps = [p for p in ps if math.isfinite(p)]
            out.append(dict(rows='pooled within beamtimes (scans and sets)', setup=s, response='all', predictor='all',
                            p=what, tests=len(ps), p_below_0_05=sum(1 for p in ps if p < 0.05),
                            expected_by_chance=0.05 * len(ps)))
    per = [r for r in corr if r['scope'] != 'pooled within beamtimes']
    for key in sorted(set((r['response'], r['predictor']) for r in per)):
        sub = [r for r in per if (r['response'], r['predictor']) == key]
        for col, what in (('p_perm', 'raw'), ('partial_p_perm', 'counts and Qz range held')):
            ps = [(num(r.get(col)), num(r.get('rho' if col == 'p_perm' else 'partial_rho'))) for r in sub]
            ps = [(p, rho) for p, rho in ps if math.isfinite(p)]
            out.append(dict(rows='per beamtime (%d scans or more), all setups' % own_row, setup='all',
                            response=key[0], predictor=key[1], p=what, tests=len(ps),
                            p_below_0_05=sum(1 for p, _ in ps if p < 0.05), expected_by_chance=0.05 * len(ps),
                            rho_above_0=sum(1 for _, rho in ps if rho > 0)))
    return out


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, keys, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: ('%.6g' % v if isinstance(v, float) else v) for k, v in r.items()})


def pfmt(p, perms=None):
    """A permutation p: below 1/(perms + 1) means no shuffle reached the observed value."""
    if not math.isfinite(p):
        return 'n/a'
    if perms and p <= 1.0 / (perms + 1) + 1e-12:
        return '<%.3g' % (1.0 / perms)
    return '%.3f' % p


def beamtime_panel(ax, pts, tests, key, wkey, scale, ylabel, title):
    """Each beamtime's value by run cycle, coloured by setup; the exact tests, on the beamtimes each used, in the
    title."""
    pts = [p for p in pts if math.isfinite(p[key])]
    if not pts:
        ax.text(0.5, 0.5, 'no beamtimes', ha='center', transform=ax.transAxes)
        return
    cyc = sorted(set(p['cycle'] for p in pts))
    off = {'U1': -0.12}
    for p in pts:
        c = SETUP_COLOURS.get(p['setup'], 'k')
        few = not (p[wkey] >= FEW_WINDOWS)
        ax.plot([cyc.index(p['cycle']) + off.get(p['setup'], 0.12)], [scale * p[key]], 'o', color=c, ms=3.5,
                mfc='white' if few else c)
    for s in sorted(set(p['setup'] for p in pts)):
        ax.plot([], [], 'o', color=SETUP_COLOURS.get(s, 'k'), ms=3.5, label=s)
    ax.plot([], [], 'o', color='0.4', mfc='white', ms=3.5, label='open: under %d %s' % (
        FEW_WINDOWS, 'windows below 1e4 counts' if wkey == 'windows_faint' else 'windows'))
    if key.startswith('s_over'):
        ax.axhline(1.0, color='0.5', lw=0.6, ls=':')
    ax.set_xticks(range(len(cyc)))
    ax.set_xticklabels(cyc, fontsize=6.5)
    v = [scale * p[key] for p in pts]
    lo = min(0.0, min(v)) if scale == 100.0 else min(v) * 0.9
    ax.set_ylim(lo, lo + (max(v) - lo) * 1.35)
    ax.set_ylabel(ylabel, fontsize=7)
    lines = [title]
    for r in tests:
        if r['quantity'] != key or not r['others']:
            continue
        lines.append('%s against %d U1, %s: p %.3f (at best %.3f)' % (
            r['others'].replace(' and ', ', '), r['U1_beamtimes'], 'pooled' if r['test'].startswith('pooled')
            else 'within cycles', r['p_exact'], r['p_smallest_possible']))
    ax.set_title('\n'.join(lines), fontsize=7.2, loc='left')
    ax.legend(fontsize=5.5, loc='upper left', ncol=4, handletextpad=0.2, columnspacing=0.8)
    ax.tick_params(labelsize=6.5)


def schematic(ax, qz_tol):
    """How a scan's time since alignment and its alignment's change of centre are made (no data)."""
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis('off')
    ax.plot([0.3, 9.7], [2.6, 2.6], color='0.3', lw=1)
    ax.text(9.7, 2.35, 'time, within one SPEC file', ha='right', va='top', fontsize=6.5, color='0.3')
    for x, lab in ((1.3, 'height scan k-1\ncentre F$_{k-1}$'), (4.6, 'height scan k\ncentre F$_k$')):
        ax.plot([x], [2.6], marker='v', ms=9, color='#b2182b')
        ax.text(x, 2.95, lab, ha='center', va='bottom', fontsize=6.5, color='#b2182b')
    for x in (6.1, 7.2, 8.3):
        ax.plot([x, x + 0.9], [2.6, 2.6], color='#2166ac', lw=5, solid_capstyle='butt')
    ax.text(7.7, 2.95, 'reflectivity scans\n(each: its X, faint s)', ha='center', va='bottom', fontsize=6.5,
            color='#2166ac')
    ax.annotate('', xy=(7.2, 1.75), xytext=(4.6, 1.75), arrowprops=dict(arrowstyle='<->', lw=0.8))
    ax.text(5.9, 1.5, "time since alignment\n(to that scan's start)", ha='center', va='top', fontsize=6.5)
    ax.annotate('', xy=(4.6, 4.45), xytext=(1.3, 4.45), arrowprops=dict(arrowstyle='<->', lw=0.8, color='#b2182b'))
    ax.text(2.95, 4.6, 'change of centre\nF$_k$ - F$_{k-1}$', ha='center', va='bottom', fontsize=6.5, color='#b2182b')
    ax.text(0.3, 6.95, "F: spec's CEN of a height scan less the users' set lines (a fixed frame).\n"
            'k-1 and k: the same fill and Qz (within %g 1/A). Scans with a half-cut\n'
            'or a sample change (O2 opening, idle gap) since k are left out.' % qz_tol,
            ha='left', va='top', fontsize=6)
    ax.set_title('(a) the two height numbers of a scan (schematic, no data)', fontsize=8, loc='left')


def forest(ax, rows, title, perms):
    y = list(range(len(rows)))[::-1]
    for yy, r in zip(y, rows):
        lab, rho, lo, hi, pr, plo, phi, p, pp, n, nb = r
        ax.plot([lo, hi], [yy + 0.12, yy + 0.12], color='#2166ac', lw=1.2)
        ax.plot([rho], [yy + 0.12], 'o', color='#2166ac', ms=4)
        if math.isfinite(pr):
            ax.plot([plo, phi], [yy - 0.12, yy - 0.12], color='#b2182b', lw=1.2)
            ax.plot([pr], [yy - 0.12], 'o', mfc='white', color='#b2182b', ms=4)
        ax.text(1.02, yy, 'n %d in %d bt, p %s%s' % (n, nb, pfmt(p, perms),
                                                     '' if not math.isfinite(pp) else ' / %s' % pfmt(pp, perms)),
                transform=ax.get_yaxis_transform(), fontsize=6, va='center')
    ax.axvline(0, color='0.5', lw=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=6.5)
    lim = max(0.3, max(abs(v) for r in rows for v in (r[2], r[3], r[5], r[6]) if math.isfinite(v)) * 1.1)
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("Spearman's ρ, pooled within beamtimes (95 % bootstrap)\n"
                  'right: scans (sets) in beamtimes, permutation p within beamtimes, raw / held', fontsize=7)
    ax.plot([], [], 'o-', color='#2166ac', ms=4, label='raw')
    ax.plot([], [], 'o-', mfc='white', color='#b2182b', ms=4, label='counts and Qz range held fixed')
    ax.legend(fontsize=6, loc='lower left')
    ax.set_title(title, fontsize=8, loc='left')
    ax.tick_params(labelsize=6.5)


def binned_panel(ax, rows, setup, pred, xlabel, title):
    """Model (c)'s X on the windows of each within-beamtime quartile of ``pred``, pooled (raw: Qz not held)."""
    sub = sorted([r for r in rows if r['setup'] == setup and r['predictor'] == pred], key=lambda r: int(r['quartile']))
    if not sub:
        ax.text(0.5, 0.5, 'no rows', ha='center', transform=ax.transAxes)
        return
    x = [num(r['x_median']) for r in sub]
    m = [100 * num(r['X_c']) for r in sub]
    lo = [100 * num(r['X_c_lo95']) for r in sub]
    hi = [100 * num(r['X_c_hi95']) for r in sub]
    c = SETUP_COLOURS[setup]
    for xx, a, b in zip(x, lo, hi):
        ax.plot([xx, xx], [a, b], color=c, lw=1.4)
    ax.plot(x, m, 'o-', color=c, ms=4, label='X of the quartile, 95 %% bootstrap over scans (%s boot)' % sub[0]['boot'])
    for xx, mm, r in zip(x, m, sub):
        ax.annotate('%s scans' % r['scans'], (xx, mm), textcoords='offset points', xytext=(4, 4), fontsize=5.5)
    ax.set_ylim(0, max(v for v in hi if math.isfinite(v)) * 1.3)
    ax.set_xlabel(xlabel, fontsize=7)
    ax.set_ylabel('X, model (c) (%)', fontsize=7)
    ax.set_title(title, fontsize=8, loc='left')
    ax.legend(fontsize=6, loc='upper left')
    ax.tick_params(labelsize=6.5)


def setup_cycle_panel(ax, rows, key, rep_key, rep_hi, lo_key, hi_key, scale, ylabel, title):
    sub = [r for r in rows if r['cycle'] != 'all'] + [r for r in rows if r['cycle'] == 'all']
    xs = list(range(len(sub)))
    for x, r in zip(xs, sub):
        c = SETUP_COLOURS.get(r['setup'], 'k')
        v, lo, hi = (scale * num(r[k]) for k in (key, lo_key, hi_key))
        ax.plot([x, x], [lo, hi], color=c, lw=1.4)
        ax.plot([x], [v], 'o', color=c, ms=5, mfc=c if r['cycle'] != 'all' else 'white')
        for tn, mk in (('M', '_'), ('S', 'x')):
            ax.plot([x + 0.22], [scale * num(r[rep_hi % tn])], mk, color='0.4', ms=6)
        ax.plot([x + 0.22], [scale * num(r[rep_key % 'S'])], '.', color='0.4', ms=4)
    ax.set_xticks(xs)
    ax.set_xticklabels(['%s %s' % (r['setup'], r['cycle']) for r in sub], fontsize=6, rotation=35, ha='right')
    top = max(max(scale * num(r[hi_key]), scale * num(r[rep_hi % 'M']), scale * num(r[rep_hi % 'S'])) for r in sub)
    bottom = min(scale * num(r[lo_key]) for r in sub)
    ax.set_ylim(min(0.0, bottom) if scale == 100.0 else bottom * 0.9, top * 1.45)
    ax.set_ylabel(ylabel, fontsize=7)
    ax.set_title(title, fontsize=8, loc='left')
    ax.plot([], [], 'o-', color='0.2', ms=4, label='data, 95 % bootstrap over scans (open: all cycles)')
    ax.plot([], [], '_', color='0.4', ms=6, label="replays' 97.5 % (M)")
    ax.plot([], [], 'x', color='0.4', ms=6, label="replays' 97.5 % (S)")
    ax.plot([], [], '.', color='0.4', ms=4, label="replays' median (S)")
    ax.legend(fontsize=5.5, loc='upper left', ncol=1)
    ax.tick_params(labelsize=6.5)


def figure(tables, out, by_cycle=BY_CYCLE):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import textwrap
    st = settings_of(tables)
    corr = read(os.path.join(tables, 'correlations.csv'))
    foot = read(os.path.join(tables, 'footprint.csv'))
    binned = read(os.path.join(tables, 'binned.csv'))
    grp = read(os.path.join(tables, 'by_setup_cycle.csv'))
    setups = read(os.path.join(tables, 'setups.csv'))
    tests, pts = beamtime_tests(read(os.path.join(tables, 'beamtime_setup.csv')),
                                read(os.path.join(by_cycle, 'per_beamtime.csv')))
    os.makedirs(out, exist_ok=True)
    write_csv(os.path.join(out, 'setup_rank_test.csv'), tests)
    write_csv(os.path.join(out, 'test_counts.csv'), test_counts(corr, foot, int(st['min_scans_own_row'])))
    fig = plt.figure(figsize=(13.5, 13.5))
    gs = fig.add_gridspec(4, 3, height_ratios=[1.0, 1.0, 1.0, 1.0], width_ratios=[1.0, 1.15, 1.0], hspace=0.62,
                          wspace=0.75, left=0.06, right=0.97, top=0.945, bottom=0.06)
    schematic(fig.add_subplot(gs[0, 0]), st['qz_tol'])
    rows = forest_rows(corr, foot, 'U1')
    forest(fig.add_subplot(gs[:, 1]), rows, '(b) setup U1: rank correlations, pooled within its beamtimes of %d+ '
           'scans (sets)' % int(st['min_scans_per_beamtime']), int(st['permutations']))
    binned_panel(fig.add_subplot(gs[1, 0]), binned, 'U1', 'since_h', 'time since alignment, quartile median (h)',
                 '(c) U1: X by quartile of the time since alignment (raw)')
    binned_panel(fig.add_subplot(gs[2, 0]), binned, 'U1', 'abs_dF_um', '|change of centre|, quartile median (µm)',
                 '(d) U1: X by quartile of the |change of centre| (raw)')
    setup_cycle_panel(fig.add_subplot(gs[0, 2]), grp, 'X_c', 'X_c_rep_%s',
                      'X_c_rep_%s_hi95', 'X_c_lo95', 'X_c_hi95', 100.0, 'X, model (c) (%)',
                      '(e) X per setup and cycle')
    setup_cycle_panel(fig.add_subplot(gs[1, 2]), grp, 's_faint', 's_faint_rep_%s', 's_faint_rep_%s_hi95',
                      's_faint_lo95', 's_faint_hi95', 1.0,
                      'faint s, model (a), %g-%g counts' % (st['faint_from'], st['faint_to']),
                      '(f) the faint s per setup and cycle')
    beamtime_panel(fig.add_subplot(gs[2, 2]), pts, tests, 's_over_rep_S_<1e4', 'windows_faint', 1.0,
                   "faint s / replays' (S), below 1e4 counts", "(g) each beamtime's faint s by setup (#504's table)")
    beamtime_panel(fig.add_subplot(gs[3, 2]), pts, tests, 'x_c', 'windows_all', 100.0, 'X, model (c) (%)',
                   "(h) each beamtime's X by setup (#504's table)")
    ax = fig.add_subplot(gs[3, 0])
    ax.axis('off')
    lines = ['SETUPS: what the SPEC headers tell apart.', 'The trough or cell is not recorded.', '']
    for r in setups:
        if r['cycle'] == 'all':
            lines += ['    ' + t if i else '%s  %s' % (r['setup'], t) for i, t in enumerate(textwrap.wrap(
                '%s beamtime%s, %s scans (%s on the surface of their last alignment): %s' % (
                    r['beamtimes'], '' if r['beamtimes'] == '1' else 's', r['scans'], r['scans_aligned'], r['what']),
                44))]
    others = [(r['setup'], r['beamtimes']) for r in setups if r['cycle'] == 'all' and r['setup'] != 'U1']
    held = [(r['setup'], r['timings']) for r in read(os.path.join(tables, 'alignment.csv'))
            if r.get('timings', '').startswith('withheld')]
    parts = []
    if others:
        parts.append("%s's correlations (%s beamtimes: in correlations.csv)" % (
            ' and '.join(s for s, _ in others), ' and '.join(b for _, b in others)))
    if held:
        parts.append("%s's quartiles and timing quantiles (%s; one run's timings are its data)" % (
            ' and '.join(s for s, _ in held), held[0][1]))
    parts.append('the faint s under truth M (in correlations.csv)')
    lines += ['', 'NOT SHOWN:'] + ['  ' + t for t in textwrap.wrap('; '.join(parts) + '.', 46)]
    ax.text(0, 1, '\n'.join(lines), va='top', ha='left', fontsize=6.5, family='monospace')
    runs = sum(int(num(r['runs'])) for r in setups if r['cycle'] == 'all')
    fig.suptitle("#507: C112's within-scan excess against the setup and the sample height "
                 '(%d private runs, derived numbers only)' % runs, fontsize=10, x=0.06, ha='left')
    path = os.path.join(out, 'setup_height.png')
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--tables', default=TABLES)
    ap.add_argument('--by-cycle', default=BY_CYCLE, help="#504's tables (per_beamtime.csv)")
    ap.add_argument('--out', default=None)
    a = ap.parse_args(argv)
    print(figure(a.tables, a.out or a.tables, a.by_cycle))


if __name__ == '__main__':
    main()
