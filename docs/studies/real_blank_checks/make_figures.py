"""Figures of the 2026-12-04 checks on private blanks (LSS_Reader2 #450, xrf-fitbench #18/#19), remade from the run
folders in one command. The runs read private blanks; the figures and numbers.csv hold only method ids, counts and
medians, and the owner released them for LSS_Reader2 (docs/notes/2026-12-04-real-blank-figures-public.md; F3:
docs/notes/2026-12-04-bias-coverage-figure-public.md).

    python make_figures.py [--worktrees DIR]      # in the xrf-shootout fitting environment, on the owner's PC

``--worktrees``: the folder holding the xrf-fitbench worktrees the runs were made in (default: four folders up from
this file, where they are on the owner's PC). Writes, next to this file:
  F1_no_partner.png   the detection pick on the private blank set: which fit gives the number, and what it is worth
  F2_water10.png      9 real 10 keV water blanks: no-number rate on bare blanks, |bias| and coverage with a line
  F3_bias_coverage.png  how a fit's bias and the size of its stated error together make its coverage: two example
                      fits (synthetic, made here), their replicates, the arithmetic, and the water runs of F2
  numbers.csv         every value drawn, one row per (figure, panel, group, method)

Every number is a median over conditions of a score the bench wrote (scores.csv, robust.csv, zero.csv,
recommend_log.csv); nothing is refitted here.

Layout rules (owner, 2026-12-04): every axis has its own label (a title never labels an axis), and no two texts
overlap. ``check_layout`` enforces the second: the script refuses to write a figure in which two texts overlap or a
text runs off the figure.
"""
import collections
import csv
import math
import os
import statistics as st
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.transforms
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.text import Text
from scipy.optimize import curve_fit
from scipy.special import ndtr

HERE = os.path.dirname(os.path.abspath(__file__))
F79 = os.path.abspath(sys.argv[sys.argv.index('--worktrees') + 1] if '--worktrees' in sys.argv
                      else os.path.join(HERE, '..', '..', '..', '..'))
CHK = os.path.join('private', 'checks', '2026-12-04')
# the runs, as data: (label, commit, folder)
RUNS = {
    'old': ('before #18', 'd49945b', os.path.join(F79, 'xfb-old-d49945b', CHK, 'check_old')),
    'new': ('#18', '38b71e3', os.path.join(F79, 'xfb-grid', CHK, 'check_new')),
    'r19': ('#19', 'ad0c255', os.path.join(F79, 'xfb-main-ad0c255', CHK, 'check_19')),
}
WIDE = os.path.join(F79, 'xfb-grid', CHK, 'check_wide')          # every engine's base fits, at 38b71e3
WATER = os.path.join(F79, 'xfb-main-ad0c255', CHK, 'water10_all')
BLANKS = os.path.join(F79, 'xfb-grid', 'private', 'blanks', 'blanks.csv')
DET = 'recommender:type=detection_limit'
# Okabe-Ito
COL = {'template:win=2/series=1/smooth=5': '#0072B2', 'pyxrf:bgw=0.5/wt=data/range=narrow': '#E69F00',
       'pymca:tails=0/bg=c2': '#D55E00', 'xeray:win=2/wt=0': '#009E73', 'larch:scatter=full/each=0/bg=1': '#CC79A7',
       'other': '#999999'}
CLIP = (-50, 30)    # F1 C's bias axis, %; points beyond are drawn at the edge and counted in the tick label
LINE_COL = {'Cu K': '#D55E00', 'Zn K': '#0072B2', 'Er L': '#009E73'}
HONEST = '#009E73'
# coverage_68 against 0.68: below, the stated error is too small (understated); above, too large (overstated)
UNDER, OVER = '#f6dce9', '#fbf0bd'          # their shading
UNDER_TXT, OVER_TXT = '#8a2b5c', '#7a6200'  # their labels
TOL = 0.05                                  # within 0.05 of 0.68 is called about right
OUT_ROWS = []


def verdict(c):
    if c is None:
        return 'no coverage'
    if c < 0.68 - TOL:
        return 'error understated'
    if c > 0.68 + TOL:
        return 'error overstated'
    return 'error about right'


def rows(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def fnum(s):
    return float(s) if s not in ('', None) else None


def med(v):
    v = [x for x in v if x is not None]
    return st.median(v) if v else None


def has_partner():
    return {r['id']: bool(r['partner'].strip()) for r in rows(BLANKS)}


def line_scores(folder):
    """{(condition, method): dict(bias, cov, pull_sd, err_ratio, blank, target, n, failed)} for conditions with a
    line."""
    rob = {(r['condition'], r['method']): r for r in rows(os.path.join(folder, 'robust.csv'))}
    out = {}
    for r in rows(os.path.join(folder, 'scores.csv')):
        k = (r['condition'], r['method'])
        rb = rob.get(k, {})
        out[k] = dict(bias=fnum(r['bias']), cov=fnum(rb.get('coverage_68')), pull_sd=fnum(r['pull_sd']),
                      err_ratio=fnum(r['err_ratio']), blank=r['blank'], target=r['target'], n=int(r['n']),
                      failed=int(r['failed']))
    return out


def filled_by(folder):
    """{condition: the fit that gave the detection pick's number on most replicates}"""
    c = collections.defaultdict(collections.Counter)
    for r in rows(os.path.join(folder, 'recommend_log.csv')):
        if r['type'] == 'detection_limit' and r['purpose'] == 'data':
            c[r['condition']][r['filled'].split(' (')[0]] += 1
    return {k: v.most_common(1)[0][0] for k, v in c.items()}


def short(m):
    return {'template:win=2/series=1/smooth=5': 'template (partner blank)',
            'pyxrf:bgw=0.5/wt=data/range=narrow': 'pyxrf narrow',
            'pymca:tails=0/bg=c2': 'pymca c2', 'xeray:win=2/wt=0': 'xeray win=2/wt=0',
            'larch:scatter=full/each=0/bg=1': 'larch full/bg=1'}.get(m, m)


def side_name(side):
    return 'partner' if side else 'no partner'


# ---- the layout guard -----------------------------------------------------------------------------------------

def _texts(fig):
    """Every text the figure draws: titles, axis labels, tick labels, legends, figure texts and annotations."""
    ticks = set()                    # every tick label object, the axis' spare ones included (never drawn)
    drawn = []                       # the tick labels drawn: at a tick inside the view
    for ax in fig.axes:
        for axis, lim, i in ((ax.xaxis, ax.get_xlim(), 0), (ax.yaxis, ax.get_ylim(), 1)):
            for tk in axis.get_major_ticks() + axis.get_minor_ticks():
                ticks.update((id(tk.label1), id(tk.label2)))
            lo, hi = sorted(lim)
            for t in (axis.get_majorticklabels() + axis.get_minorticklabels()):
                if t.get_visible() and t.get_text().strip() and lo <= t.get_position()[i] <= hi:
                    drawn.append(t)
    out = [t for t in fig.findobj(Text)
           if id(t) not in ticks and t.get_visible() and t.get_text().strip()]
    return out + drawn


def check_layout(fig, name):
    """Refuse (SystemExit) a figure in which two texts overlap or a text runs off the figure; say which."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    boxes = [(t, t.get_window_extent(r)) for t in _texts(fig)]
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


# ---- F1 -------------------------------------------------------------------------------------------------------

def fig1():
    part = has_partner()
    fig = plt.figure(figsize=(15, 12.5))
    fig.text(0.01, 0.988, 'F1. The detection pick (recommender:type=detection_limit) on the private blank set: '
             'which fit gives the number, and what it is worth', fontsize=13, weight='bold', va='top')
    fig.text(0.01, 0.963, 'Held-out half: 3 real blanks, 72 conditions with an injected line (1 blank with a measured '
             'partner blank: 24 conditions; 2 without: 48), 20 replicates x 10 spectra each.', fontsize=9.5,
             va='top')
    top = fig.add_gridspec(1, 2, left=0.115, right=0.985, top=0.92, bottom=0.62, wspace=0.42,
                           width_ratios=[1, 1.75])
    bottom = fig.add_gridspec(1, 1, left=0.07, right=0.985, top=0.45, bottom=0.21)

    # A: which fit the detection pick handed each line condition to, per run x partner. Not a score (B and C are):
    # the detection pick is a recommender; for each condition its rule table names one fit, and that fit's number
    # is the pick's. A row is every line condition of one case; a cell counts the conditions one fit got.
    ax = fig.add_subplot(top[0, 0])
    fits = ['xeray:win=2/wt=0', 'larch:scatter=full/each=0/bg=1', 'template:win=2/series=1/smooth=5',
            'pyxrf:bgw=0.5/wt=data/range=narrow', 'pymca:tails=0/bg=c2']
    cases = []
    for key in ('old', 'new', 'r19'):
        lab, sha, folder = RUNS[key]
        fb = filled_by(folder)
        ls = line_scores(folder)
        for side in (True, False):
            conds = [c for (c, m) in ls if m == DET and part.get(ls[(c, m)]['blank']) == side]
            cases.append(('%s (%s)\n%s' % (sha, lab, side_name(side)), sha, side,
                          collections.Counter(fb.get(c, 'other') for c in conds), len(conds)))
    if any(set(cnt) - set(fits) for *_, cnt, _ in cases):
        fits.append('other')
    for i, (_, sha, side, cnt, n) in enumerate(cases):
        for j, m in enumerate(fits):
            k = cnt.get(m, 0)
            if k:
                ax.add_patch(Rectangle((j - 0.46, i - 0.43), 0.92, 0.86, color=COL.get(m, COL['other']),
                                       alpha=min(1.0, 0.2 + 0.8 * k / n), lw=0))
                OUT_ROWS.append(('F1', 'A conditions by filling fit', '%s %s %s' % (sha, side_name(side), m), m, k))
            ax.text(j, i, '%d of %d' % (k, n) if k else '0', ha='center', va='center', fontsize=8,
                    color='white' if k / n > 0.5 else ('black' if k else '#aaaaaa'))
    for h in (1.5, 3.5):
        ax.axhline(h, color='#888888', lw=0.8)
    ax.set_xlim(-0.5, len(fits) - 0.5)
    ax.set_ylim(len(cases) - 0.5, -0.5)
    ax.set_xticks(range(len(fits)))
    ax.set_xticklabels([short(m).replace(' ', '\n', 1) for m in fits], fontsize=8)
    ax.set_yticks(range(len(cases)))
    ax.set_yticklabels([c[0] for c in cases], fontsize=8)
    ax.set_xlabel('the fit that gave the number (the one used on most of a condition\'s 20 replicates)', fontsize=9)
    ax.set_ylabel('fitbench commit; does the blank have a partner?')
    ax.set_title('A. Which fit the detection pick handed each line condition to', fontsize=10)
    ax.text(0.5, -0.27, 'Not a score: B and C say how good the numbers are. The detection pick is a\n'
            'recommender: for each line condition its rule table names one fit, and that\n'
            'fit\'s number is the pick\'s. A row is every line condition of one case (24 with\n'
            'a partner blank, 48 without); a cell counts the conditions handed to that fit.',
            transform=ax.transAxes, ha='center', va='top', fontsize=8, linespacing=1.25)

    # B: coverage_68 per condition, run x partner
    ax = fig.add_subplot(top[0, 1])
    xt, xl, x = [], [], 0
    for key in ('old', 'new', 'r19'):
        lab, sha, folder = RUNS[key]
        ls = line_scores(folder)
        for side in (True, False):
            v = [s['cov'] for (c, m), s in ls.items() if m == DET and part.get(s['blank']) == side and s['cov']
                 is not None]
            jit = [x + 0.25 * ((i * 0.618) % 1 - 0.5) for i in range(len(v))]
            ax.scatter(jit, v, s=12, color='#0072B2' if side else '#D55E00', alpha=0.7, lw=0)
            mv = med(v)
            ax.plot([x - 0.3, x + 0.3], [mv, mv], color='k', lw=2)
            OUT_ROWS.append(('F1', 'B coverage_68', '%s %s' % (sha, side_name(side)), DET, mv))
            xt.append(x)
            xl.append('%s\n%s\n%s (%d)\nmedian %.3f\n%s' % (sha, lab, side_name(side), len(v), mv,
                                                       verdict(mv).replace('error ', '')))
            x += 1
        x += 0.5
    ax.axhspan(-0.25, 0.68, color=UNDER, lw=0, zorder=0)
    ax.axhspan(0.68, 1.25, color=OVER, lw=0, zorder=0)
    ax.axhline(0.68, color=HONEST, lw=1.2, ls='--')
    tr = matplotlib.transforms.blended_transform_factory(ax.transAxes, ax.transData)
    ax.text(0.5, 1.14, 'above 0.68: the stated error is too large (overstated): more than 68 % of fits fall within '
            '1 sigma', transform=tr, ha='center', va='center', fontsize=8, color=OVER_TXT, weight='bold')
    ax.text(0.5, -0.14, 'below 0.68: the stated error is too small (understated): fewer than 68 % of fits fall '
            'within 1 sigma', transform=tr, ha='center', va='center', fontsize=8, color=UNDER_TXT, weight='bold')
    ax.set_xticks(xt)
    ax.set_xticklabels(xl, fontsize=8)
    ax.set_xlim(-0.6, x - 0.9)
    ax.set_ylim(-0.25, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_xlabel('fitbench commit; partner blank or not, line conditions; median coverage')
    ax.set_ylabel('coverage_68\n(fraction of fits with |error| < stated sigma)')
    ax.set_title('B. Is the stated error honest? Each dot one condition, the bar its median', fontsize=10)
    ax.legend(handles=[Line2D([], [], color=HONEST, ls='--', label='0.68: an honest 1-sigma error'),
                       Line2D([], [], color='k', lw=2, label='median'),
                       Line2D([], [], marker='o', ls='', color='#0072B2', label='blank with a partner'),
                       Line2D([], [], marker='o', ls='', color='#D55E00', label='blank without one'),
                       Patch(color=UNDER, label='pink: the stated error is too small (understated)'),
                       Patch(color=OVER, label='yellow: the stated error is too large (overstated)')],
              fontsize=7.5, loc='upper center', bbox_to_anchor=(0.5, -0.31), ncol=3, frameon=False)

    # C: bias per condition without a partner: the fallbacks at ad0c255 against every engine's base fit
    ax = fig.add_subplot(bottom[0, 0])
    ls19 = line_scores(RUNS['r19'][2])
    fb19 = filled_by(RUNS['r19'][2])
    lsw = line_scores(WIDE)
    groups = []
    for m in ('pyxrf:bgw=0.5/wt=data/range=narrow', 'pymca:tails=0/bg=c2'):
        conds = [c for (c, mm), s in ls19.items() if mm == DET and not part.get(s['blank']) and fb19.get(c) == m]
        groups.append(('detection pick,\nfilled by\n%s' % short(m), len(conds), [ls19[(c, DET)] for c in conds],
                       COL[m], 'detection pick at ad0c255, filled by ' + m))
    nop = sorted({c for (c, mm), s in ls19.items() if mm == DET and not part.get(s['blank'])})
    for m, src in (('bayes:win=2/series=1/width=detector', lsw), ('bayes:win=2/series=1', lsw),
                   ('xeray:win=2/wt=0', ls19), ('p1p2p3', ls19), ('p1p3', ls19),
                   ('pyxrf:bgw=0.5/wt=data/range=narrow', lsw), ('pymca:tails=0/bg=c2', lsw),
                   ('larch:scatter=full/each=0', lsw)):
        ss = [src[(c, m)] for c in nop if (c, m) in src]
        groups.append((m.replace('/', '/\n').replace(':', ':\n', 1) + '\nalone', len(ss), ss, '#555555', m))
    labels = []
    for i, (lab, n, ss, col, gid) in enumerate(groups):
        v = [100 * s['bias'] for s in ss if s['bias'] is not None]
        cov = med([s['cov'] for s in ss])
        jit = [i + 0.3 * ((j * 0.618) % 1 - 0.5) for j in range(len(v))]
        inside = [(a, b) for a, b in zip(jit, v) if CLIP[0] <= b <= CLIP[1]]
        ax.scatter([a for a, _ in inside], [b for _, b in inside], s=10, color=col, alpha=0.6, lw=0)
        below = [a for a, b in zip(jit, v) if b < CLIP[0]]
        above = [a for a, b in zip(jit, v) if b > CLIP[1]]
        for pts, lim, mk in ((below, CLIP[0], 'v'), (above, CLIP[1], '^')):   # beyond the axis: at its edge
            if pts:
                ax.scatter(pts, [lim] * len(pts), s=18, marker=mk, color=col, lw=0, clip_on=False)
        mv = med(v)
        ax.plot([i - 0.35, i + 0.35], [mv, mv], color='k', lw=2)
        labels.append('%s\n(%d)\n\nmedian %+.1f %%\ncoverage %.2f\n(%s)\nbeyond: %d up, %d down'
                      % (lab, n, mv, cov, verdict(cov), len(above), len(below)))
        grp = '%d no-partner line conditions' % n
        OUT_ROWS.append(('F1', 'C median bias % (no partner)', grp, gid, mv))
        OUT_ROWS.append(('F1', 'C median coverage_68 (no partner)', grp, gid, cov))
    ax.axhline(0, color='k', lw=0.8)
    ax.axvline(1.5, color='#bbbbbb', lw=1)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(labels, fontsize=7, linespacing=1.05)
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.set_ylim(*CLIP)
    ax.set_xlabel('fit (no-partner line conditions); its median bias and coverage; points beyond the axis, drawn '
                  'as triangles at its edge')
    ax.set_ylabel('relative bias of the area (%)\n(mean over a condition\'s 200 fits)')
    ax.set_title('C. Without a partner blank: each fit\'s bias on the same 48 conditions (left of the grey line: the '
                 'detection pick at ad0c255, by the fit that gave its number; right: each engine alone, at 38b71e3)',
                 fontsize=10)

    fig.text(0.01, 0.075, 'HOW EACH NUMBER IS MADE: the bench (engines.xrf_tune --bench blanks --stage grid '
             '--blank-replicates 20 --robust) injects a known line on each real blank and fits 20 replicates x 10 '
             'spectra. Per condition:\nbias = mean relative error of the area (scores.csv); coverage_68 = fraction '
             'of fits with |error| < stated sigma (robust.csv). The fit that gives the detection pick\'s number is '
             'recommend_log.csv\'s "filled":\nthe template needs a measured partner blank at the same energy and '
             'readout; without one, the table\'s fallbacks fill in. The engines alone are at 38b71e3 (base fits, '
             'unchanged by #19).\nCoverage above 0.68: the stated error is too large (overstated); below 0.68: too '
             'small (understated); within %.2f of 0.68: about right.' % TOL, fontsize=8, va='top', linespacing=1.3)
    fig.text(0.01, 0.022, 'NOT SHOWN: the bare-blank detection threshold (a low threshold is not detection power: '
             'power is in the committed public detect runs); the tune half; the time-series and single-spectrum '
             'picks; any spectrum or blank name (private).', fontsize=8, va='top', color='#7a0000')
    check_layout(fig, 'F1_no_partner.png')
    fig.savefig(os.path.join(HERE, 'F1_no_partner.png'), dpi=130)
    plt.close(fig)


# ---- F2 -------------------------------------------------------------------------------------------------------

F2_GROUPS = [
    ('engines alone', ['bayes:win=2/series=1/width=detector', 'template:win=2/series=1/smooth=5',
                       'xeray:win=2/wt=0', 'pymca:tails=0/bg=c2']),
    ('the recommenders', ['recommender:type=detection_limit', 'recommender:type=time_series',
                          'recommender:type=time_series/reader=1', 'recommender:type=single_spectrum',
                          'recommender:type=single_spectrum/reader=1']),
    ("the reader's fit options (fitbench ids)", ['p1p3', 'p1p2p3', 'p1p3+credible', 'readereach:m=p1p3',
                                                 'readereach:m=p1p2p3']),
]


def fig2():
    ls = line_scores(WATER)
    zero = rows(os.path.join(WATER, 'zero.csv'))
    present = {m for (_, m) in ls}
    listed = {m for _, ms in F2_GROUPS for m in ms}
    if present - listed:
        raise SystemExit('F2: methods in the run but not in F2_GROUPS: %s' % sorted(present - listed))
    rowsy, ticks, heads = [], [], []          # (y, method); tick labels; header rows
    y = 0
    for head, ms in F2_GROUPS:
        heads.append(y)
        ticks.append((y, head))
        y += 1
        for m in ms:
            if m in present:
                rowsy.append((y, m))
                ticks.append((y, m))
                y += 1
    nrow = y
    lines = ['Cu K', 'Zn K', 'Er L']
    fig = plt.figure(figsize=(15, 9.6))
    fig.text(0.01, 0.985, 'F2. Nine real 10 keV pure-water blanks (private set water10): what each method gives '
             'on Cu K, Zn K and Er L', fontsize=13, weight='bold', va='top')
    fig.text(0.01, 0.955, 'Every blank has a measured partner blank; none was in the rule table\'s tuning. Per '
             'line: 72 conditions with an injected line, 18 bare-blank conditions; 20 replicates x 10 spectra each.',
             fontsize=9.5, va='top')
    gs = fig.add_gridspec(1, 3, left=0.215, right=0.985, top=0.855, bottom=0.235, wspace=0.16)
    panels = [('A. Bare blanks (no line injected)', 'nonum', (-0.03, 1.03), None,
               'fits with no number\n(fraction of 200 per condition)'),
              ('B. With an injected line', 'abias', (0.004, 10.0), None,
               '|relative bias| of the area\n(log scale)'),
              ('C. With an injected line', 'cov', (-0.03, 1.03), 0.68,
               'coverage_68\n(fraction of fits with |error| < stated sigma)')]
    for j, (title, kind, xlim, ref, xlabel) in enumerate(panels):
        ax = fig.add_subplot(gs[0, j])
        for yy, m in rowsy:
            for k, ln in enumerate(lines):
                if kind == 'nonum':
                    v = [int(r['failed']) / int(r['n']) for r in zero if r['method'] == m and r['target'] == ln
                         and int(r['n'])]
                elif kind == 'abias':
                    v = [abs(s['bias']) for (c, mm), s in ls.items() if mm == m and s['target'] == ln
                         and s['bias'] is not None]
                else:
                    v = [s['cov'] for (c, mm), s in ls.items() if mm == m and s['target'] == ln
                         and s['cov'] is not None]
                if not v:
                    continue
                q = sorted(v)
                lo, hi = q[int(0.25 * (len(q) - 1))], q[int(0.75 * (len(q) - 1))]
                if not (xlim[0] <= lo and hi <= xlim[1]):
                    raise SystemExit('F2 %s: %s %s spans %.3g-%.3g, beyond the axis' % (kind, m, ln, lo, hi))
                yv = yy + (k - 1) * 0.24
                ax.plot([lo, hi], [yv, yv], color=LINE_COL[ln], lw=1.5, alpha=0.6)
                ax.plot(st.median(v), yv, 'o', color=LINE_COL[ln], ms=5)
                OUT_ROWS.append(('F2', title, ln, m, st.median(v)))
        if ref is not None:
            ax.axvspan(xlim[0], ref, color=UNDER, lw=0, zorder=0)
            ax.axvspan(ref, xlim[1], color=OVER, lw=0, zorder=0)
            ax.axvline(ref, color=HONEST, ls='--', lw=1)
            # the first group's header row holds no data: the two sides are named there
            ax.text((xlim[0] + ref) / 2, heads[0], 'stated error too small\n(understated)', ha='center',
                    va='center', fontsize=7.5, color=UNDER_TXT, weight='bold')
            ax.text((ref + xlim[1]) / 2, heads[0], 'too large\n(overstated)', ha='center', va='center',
                    fontsize=7.5, color=OVER_TXT, weight='bold')
        if kind == 'abias':
            ax.set_xscale('log')
        ax.set_xlim(*xlim)
        ax.set_ylim(nrow - 0.5, -0.5)
        ax.set_yticks([t for t, _ in ticks])
        if j == 0:
            ax.set_yticklabels([lab for _, lab in ticks], fontsize=8)
            for t, (yy, _) in zip(ax.get_yticklabels(), ticks):
                if yy in heads:
                    t.set_fontweight('bold')
                    t.set_fontstyle('italic')
            ax.set_ylabel('method (bold: its group)')
        else:
            ax.set_yticklabels([])
            ax.set_ylabel('method (rows as in A)')
        for h in heads[1:]:
            ax.axhline(h - 0.5, color='#cccccc', lw=0.8)
        ax.grid(axis='x', color='#eeeeee')
        ax.set_xlabel(xlabel)
        ax.set_title(title, fontsize=10)
    handles = ([Line2D([], [], marker='o', ls='', color=LINE_COL[ln], label='%s: median over conditions' % ln)
                for ln in lines]
               + [Line2D([], [], color='#777777', lw=1.5, alpha=0.6, label='the middle half (25-75 %) of conditions'),
                  Line2D([], [], color=HONEST, ls='--', label='0.68: an honest 1-sigma error'),
                  Patch(color=UNDER, label='C, pink: the stated error is too small (understated)'),
                  Patch(color=OVER, label='C, yellow: the stated error is too large (overstated)')])
    fig.legend(handles=handles, loc='upper left', bbox_to_anchor=(0.215, 0.94), ncol=4, fontsize=8, frameon=False)
    fig.text(0.01, 0.1, 'HOW EACH NUMBER IS MADE: engines.xrf_tune --bench blanks --stage grid --blank-dir '
             'private/water10 --blanks <all 9> --blank-replicates 20 --robust at xrf-fitbench ad0c255.\nA: zero.csv '
             'failed / n on the bare blanks: a "failed" fit gave no finite number. B: scores.csv |bias|, the mean '
             'relative error of the area per condition. C: robust.csv coverage_68.\nThe reader\'s fit options '
             '(p1p3 ..., readereach) run on fitcore at ad0c255 with their gates; the reader\'s never-refuse path is '
             'reader=1. C: coverage above 0.68, the stated error is too large (overstated); below 0.68, too small '
             '(understated).', fontsize=8, va='top', linespacing=1.3)
    fig.text(0.01, 0.03, 'NOT SHOWN: detection power (the bare-blank threshold is not power; power is in the '
             'committed public detect runs, where the template leads); any spectrum or blank name (private); the '
             'split by blank.', fontsize=8, va='top', color='#7a0000')
    check_layout(fig, 'F2_water10.png')
    fig.savefig(os.path.join(HERE, 'F2_water10.png'), dpi=130)
    plt.close(fig)


# ---- F3 -------------------------------------------------------------------------------------------------------
# Fit bias and error coverage. A and B: a worked example made here (synthetic, nothing private): one Cu Ka line on a
# sloping background, fitted two ways, then replicates of it. C: the arithmetic for Gaussian scatter. D: the real
# 10 keV water runs of F2 in the same terms.
EX = dict(area=1000.0, centre=8.040, fwhm=0.160, b0=50.0, b1=-10.0)  # counts; keV; keV; counts/channel; that per keV
EX_GAIN = 0.010          # keV per channel
EX_NARROW = 0.85         # fit 2 holds the width at this fraction of the true width (a wrong detector width)
EX_REPS = 400
EX_SEED = 450
FIT_COL = {1: '#0072B2', 2: '#E69F00'}
# bias in true spreads: the curves of C, and D's colour classes (a point's |bias| rounds to the nearest level)
BIAS_LEVELS = ((0.0, '#000000'), (0.5, '#56B4E9'), (1.0, '#CC79A7'), (2.0, '#D55E00'))
BIAS_EDGES = (0.25, 0.75, 1.5)
RATIO_LIM = (0.1, 10.0)  # C and D: stated error / true spread; D draws points beyond at the edge and counts them


def coverage(ratio, bias):
    """The share of fits within their stated error (|pull| < 1) when the fits scatter as a Gaussian: ``ratio`` =
    stated error / true spread, ``bias`` = (mean fit - truth) / true spread. A pull is (bias + spread x z) / stated
    error, so |pull| < 1 is -ratio - bias < z < ratio - bias."""
    return ndtr(np.asarray(ratio) - bias) - ndtr(-np.asarray(ratio) - bias)


def _line(e, area, centre, fwhm, b0, b1):
    s = fwhm / 2.3548
    return (area * EX_GAIN * np.exp(-0.5 * ((e - centre) / s) ** 2) / (s * math.sqrt(2 * math.pi))
            + b0 + b1 * (e - 8.0))


def _ex_fit(e, y, width=None):
    """(area, its stated error, the fitted curve) of one Gaussian on a straight background, the width free
    (width=None) or held at ``width`` keV. Least squares weighted by the counts, then again by the first fit's
    curve, so a low channel does not pull the line down. Starts near the truth: a demonstration, not a fit engine."""
    if width is None:
        f, p0 = _line, [800.0, 8.03, 0.15, 45.0, 0.0]
    else:
        def f(e_, a, c, b0, b1):
            return _line(e_, a, c, width, b0, b1)
        p0 = [800.0, 8.03, 45.0, 0.0]
    sig = np.sqrt(np.maximum(y, 1.0))
    for _ in range(2):
        p, cov = curve_fit(f, e, y, p0=p0, sigma=sig, absolute_sigma=True, maxfev=20000)
        p0, sig = p, np.sqrt(np.maximum(f(e, *p), 1.0))
    return float(p[0]), float(math.sqrt(cov[0, 0])), f(e, *p)


def pull_stats(pull):
    """As the bench's robust.csv: median pull, pull spread (1.4826 x the median absolute deviation), coverage
    (|pull| <= 1); and in C and D's terms, stated error / true spread = 1 / spread and bias = median / spread."""
    pull = np.asarray(pull, float)
    m = float(np.median(pull))
    sd = 1.4826 * float(np.median(np.abs(pull - m)))
    return dict(med=m, sd=sd, cov=float(np.mean(np.abs(pull) <= 1)), ratio=1 / sd, bias=m / sd)


def bias_class(b):
    return BIAS_LEVELS[sum(abs(b) >= x for x in BIAS_EDGES)]


def example():
    """The worked example: replicates of one spectrum, each fitted with the width free (fit 1) and with it held too
    narrow (fit 2). Returns the energies, the true curve, the first replicate with its two fits, and per fit the
    arrays of areas and stated errors."""
    e = EX_GAIN * np.arange(700, 901)                      # 7.00 .. 9.00 keV
    lam = _line(e, **EX)
    rng = np.random.default_rng(EX_SEED)
    first, out = None, {1: ([], []), 2: ([], [])}
    for k in range(EX_REPS):
        y = rng.poisson(lam).astype(float)
        f1 = _ex_fit(e, y)
        f2 = _ex_fit(e, y, EX_NARROW * EX['fwhm'])
        if k == 0:
            first = (y, f1, f2)
        for i, f in ((1, f1), (2, f2)):
            out[i][0].append(f[0])
            out[i][1].append(f[1])
    return e, lam, first, {i: (np.array(a), np.array(s)) for i, (a, s) in out.items()}


def fig3():
    e, lam, (y0, f1, f2), fits = example()
    pulls = {i: (a - EX['area']) / s for i, (a, s) in fits.items()}
    # the least scale of fit 2's error (steps of 0.05) that brings its coverage to 0.68
    k2 = next(round(k, 2) for k in np.arange(1.0, 8.0, 0.05) if np.mean(np.abs(pulls[2] / k) <= 1) >= 0.68)
    cases = [(1, 1.0, '1. fit 1 (width free), its own error'),
             (1, 1.5, '2. fit 1, its error made 1.5x larger'),
             (2, 1.0, '3. fit 2 (width held %.2fx too narrow), its own error' % EX_NARROW),
             (2, k2, '4. fit 2, its error made %.2fx larger (the least that reaches 0.68)' % k2)]
    stats = [dict(pull_stats(pulls[i] / k), fit=i, k=k, label=lab) for i, k, lab in cases]
    spread = {i: 1.4826 * float(np.median(np.abs(a - np.median(a)))) for i, (a, _) in fits.items()}
    serr = {i: float(np.median(s)) for i, (_, s) in fits.items()}
    off = {i: float(np.median(a)) - EX['area'] for i, (a, _) in fits.items()}
    for s in stats:
        OUT_ROWS.append(('F3', 'B example (synthetic)', s['label'], 'coverage_68', round(s['cov'], 4)))
        OUT_ROWS.append(('F3', 'B example (synthetic)', s['label'], 'median_pull', round(s['med'], 4)))
        OUT_ROWS.append(('F3', 'B example (synthetic)', s['label'], 'pull_spread', round(s['sd'], 4)))
    for i in (1, 2):
        OUT_ROWS.append(('F3', 'B example (synthetic)', 'fit %d' % i, 'true spread (counts)', round(spread[i], 2)))
        OUT_ROWS.append(('F3', 'B example (synthetic)', 'fit %d' % i, 'median stated error (counts)',
                         round(serr[i], 2)))
        OUT_ROWS.append(('F3', 'B example (synthetic)', 'fit %d' % i, 'median area - truth (counts)', round(off[i], 2)))

    H = 15.4                                    # inches; Y(): a height given in inches from the top

    def Y(inch):
        return 1 - inch / H

    fig = plt.figure(figsize=(15, H))
    fig.text(0.01, Y(0.12), 'F3. Fit bias and error coverage: how far the fits sit from the truth, and how large their '
             'stated error is, together make the coverage', fontsize=13, weight='bold', va='top')
    fig.text(0.01, Y(0.45), 'Coverage = the share of fits whose stated error reaches the truth (|fit - truth| < stated '
             'error); an honest 1-sigma error gives 0.68.\nA and B are a worked example made here (synthetic, nothing '
             'private); C is the arithmetic; D is the real water runs of F2.', fontsize=9.5, va='top',
             linespacing=1.3)
    top = fig.add_gridspec(1, 2, left=0.06, right=0.985, top=Y(1.45), bottom=Y(5.5), wspace=0.2,
                           width_ratios=[1, 1.15])
    gA = top[0, 0].subgridspec(2, 1, height_ratios=[3, 1], hspace=0.06)
    gB = top[0, 1].subgridspec(4, 1, hspace=0.1)
    bottom = fig.add_gridspec(1, 2, left=0.06, right=0.985, top=Y(6.75), bottom=Y(9.85), wspace=0.2)

    # A: one spectrum (the first replicate, not chosen) and its two fits, with their residuals
    ax = fig.add_subplot(gA[0])
    ax.plot(e, y0, '.', color='#555555', ms=3.5, label='counts: one spectrum (replicate 1 of %d, not chosen)' % EX_REPS)
    ax.plot(e, lam, color='k', lw=1.2, ls='--', label='the truth: area %.0f counts, FWHM %.3f keV'
            % (EX['area'], EX['fwhm']))
    for i, f, how in ((1, f1, 'width free'), (2, f2, 'width held at %.3f keV (%.2fx the truth)'
                                                       % (EX_NARROW * EX['fwhm'], EX_NARROW))):
        ax.plot(e, f[2], color=FIT_COL[i], lw=1.6,
                label='fit %d, %s: area %.0f +/- %.0f counts' % (i, how, f[0], f[1]))
    ax.set_xlim(7.0, 9.0)
    ax.set_ylim(0, 1.45 * y0.max())
    ax.set_ylabel('counts per 0.010 keV channel')
    ax.tick_params(labelbottom=False)
    ax.legend(loc='upper left', fontsize=8, frameon=False)
    ax.set_title('A. Two fits of one line: one with its width free, one with the width held too narrow', fontsize=10)
    ar = fig.add_subplot(gA[1], sharex=ax)
    for i, f in ((1, f1), (2, f2)):
        ar.plot(e, (y0 - f[2]) / np.sqrt(np.maximum(f[2], 1.0)), color=FIT_COL[i], lw=0.8)
    ar.axhline(0, color='k', lw=0.6)
    ar.set_ylim(-4.5, 4.5)
    ar.set_xlabel('energy (keV)')
    ar.set_ylabel('(counts - fit)\n/ sqrt(fit)')

    # B: the replicates, as pulls, one row per case
    bins = np.arange(-6.0, 4.0001, 0.25)
    axb = None
    for r, s in enumerate(stats):
        a = fig.add_subplot(gB[r], sharex=axb) if axb else fig.add_subplot(gB[r])
        axb = axb or a
        p = np.clip(pulls[s['fit']] / s['k'], bins[0] + 1e-9, bins[-1] - 1e-9)
        h, _, _ = a.hist(p, bins=bins, color=FIT_COL[s['fit']], alpha=1.0 if s['k'] == 1 else 0.55, lw=0)
        a.axvspan(-1, 1, color='#d9efe6', zorder=0)
        a.axvline(0, color='k', lw=0.7)
        a.axvline(s['med'], color='#333333', lw=1.0, ls=':')
        a.set_ylim(0, 2.3 * h.max())
        a.set_ylabel('fits')
        a.text(0.01, 0.95, '%s\ncoverage %.2f (%s); bias %+.2f spreads; error %.2fx the true spread'
               % (s['label'], s['cov'], verdict(s['cov']).replace('error ', ''), s['bias'], s['ratio']),
               transform=a.transAxes, fontsize=8, va='top')
        if r < len(stats) - 1:
            a.tick_params(labelbottom=False)
        if r == 0:
            a.set_title('B. %d replicates of that spectrum: where each fit lands, in units of its stated error\n'
                        '(green band: |pull| < 1, the fit within its error; dotted line: the median pull)'
                        % EX_REPS, fontsize=10)
    a.set_xlim(bins[0], bins[-1])
    a.set_xlabel('pull = (fitted area - true area) / stated error')

    # C: the arithmetic
    ratio = np.geomspace(*RATIO_LIM, 400)
    for ax, title in ((fig.add_subplot(bottom[0, 0]), 'C. The arithmetic: coverage from the bias and the size of '
                       'the stated error\n(Gaussian scatter; bias and stated error in units of the fits\' true '
                       'spread)'),
                      (fig.add_subplot(bottom[0, 1]), None)):
        ax.axhspan(0, 0.68, color=UNDER, zorder=0, lw=0)
        ax.axhspan(0.68, 1.0, color=OVER, zorder=0, lw=0)
        ax.axhline(0.68, color=HONEST, ls='--', lw=1.0)
        ax.axvline(1.0, color='#777777', lw=0.8, ls=':')
        ax.set_xscale('log')
        ax.set_xlim(*RATIO_LIM)
        ax.set_ylim(0, 1.0)
        ax.set_xticks([0.1, 0.25, 0.5, 1, 2, 4, 10])
        ax.set_xticklabels(['0.1x', '0.25x', '0.5x', '1x', '2x', '4x', '10x'])
        ax.minorticks_off()
        ax.set_xlabel('stated error / true spread of the fits   (1x: the size is honest; above: overstated)')
        ax.set_ylabel('coverage (share of fits with |fit - truth| < stated error)')
        if title:
            ax.set_title(title, fontsize=10)
            axC = ax
        else:
            axD = ax
    handles = []
    for b, col in BIAS_LEVELS:
        cv = coverage(ratio, b)
        axC.plot(ratio, cv, color=col, lw=1.8)
        x68 = float(np.interp(0.68, cv, ratio))
        axC.plot([x68], [0.68], 'o', color=col, ms=5)
        handles.append(Line2D([], [], color=col, lw=1.8, marker='o', ms=5,
                              label='bias %.1f spreads: 0.68 at an error %.2fx the spread' % (b, x68)))
        OUT_ROWS.append(('F3', 'C arithmetic', 'bias %.1f spreads' % b, 'stated error / spread at 0.68', round(x68, 3)))
    for s in stats:
        mk = 'o' if s['fit'] == 1 else 's'
        axC.plot([s['ratio']], [s['cov']], mk, ms=8, mec=FIT_COL[s['fit']], mew=1.6,
                 mfc=FIT_COL[s['fit']] if s['k'] == 1 else 'white')
    handles += [Line2D([], [], marker='o', ls='', ms=8, color=FIT_COL[1], label='B, cases 1 (filled) and 2 (open)'),
                Line2D([], [], marker='s', ls='', ms=8, color=FIT_COL[2], label='B, cases 3 (filled) and 4 (open)'),
                Line2D([], [], color=HONEST, ls='--', label='0.68: an honest 1-sigma error'),
                Patch(color=UNDER, label='pink: fewer than 68 % within their error'),
                Patch(color=OVER, label='yellow: more than 68 % within their error')]
    axC.legend(handles=handles, loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=8, frameon=False)

    # D: the water runs of F2, each fit on each line condition one dot
    pts = []
    for r in rows(os.path.join(WATER, 'robust.csv')):
        mp, sd, cv = fnum(r['median_pull']), fnum(r['robust_pull_sd']), fnum(r['coverage_68'])
        if None in (mp, sd, cv) or sd <= 0:
            continue
        pts.append((1 / sd, mp / sd, cv, r['method'], r['condition']))
    x = np.array([p[0] for p in pts])
    b = np.array([p[1] for p in pts])
    c = np.array([p[2] for p in pts])
    n_fit, n_cond = len({p[3] for p in pts}), len({p[4] for p in pts})
    dev = np.abs(coverage(x, b) - c)
    lo, hi = int(np.sum(x < RATIO_LIM[0])), int(np.sum(x > RATIO_LIM[1]))
    xc = np.clip(x, RATIO_LIM[0] * 1.02, RATIO_LIM[1] / 1.02)
    hd = []
    for lev, col in BIAS_LEVELS:
        sel = np.array([bias_class(v)[0] == lev for v in b])
        axD.scatter(xc[sel], c[sel], s=7, color=col, alpha=0.45, lw=0)
        axD.plot(ratio, coverage(ratio, lev), color=col, lw=1.0, alpha=0.8)
        n_ok = int(np.sum(c[sel] >= 0.68))
        rng_txt = {0.0: '< 0.25', 0.5: '0.25-0.75', 1.0: '0.75-1.5', 2.0: '>= 1.5'}[lev]
        hd.append(Line2D([], [], marker='o', ls='', color=col, ms=5,
                         label='bias %s spreads: %d dots, %d at coverage 0.68 or more' % (rng_txt, sel.sum(), n_ok)))
        OUT_ROWS.append(('F3', 'D water10_all', 'bias %s spreads' % rng_txt, 'dots', int(sel.sum())))
        OUT_ROWS.append(('F3', 'D water10_all', 'bias %s spreads' % rng_txt, 'dots at coverage >= 0.68', n_ok))
    OUT_ROWS.append(('F3', 'D water10_all', 'formula vs coverage_68', 'median |difference|',
                     round(float(np.median(dev)), 4)))
    OUT_ROWS.append(('F3', 'D water10_all', 'formula vs coverage_68', '90th percentile |difference|',
                     round(float(np.percentile(dev, 90)), 4)))
    hd.append(Line2D([], [], color='#777777', lw=1.0, label='lines: C\'s curves, in the same colours'))
    hd.append(Line2D([], [], ls='', label='C\'s formula, from each dot\'s median pull and pull spread, gives its '
                     'coverage to within %.2f (median; 90 %%: %.2f)' % (np.median(dev), np.percentile(dev, 90))))
    if lo or hi:
        hd.append(Line2D([], [], ls='', label='at the edges: %d dots below 0.1x, %d above 10x' % (lo, hi)))
    axD.legend(handles=hd, loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=1, fontsize=8, frameon=False)
    axD.set_title('D. The real runs (F2\'s 10 keV water blanks): %d dots = %d fits x %d line conditions\n'
                  '(each dot from 200 spectra; axes as in C; colour: the dot\'s bias, rounded to C\'s curves)'
                  % (len(pts), n_fit, n_cond), fontsize=10)

    fig.text(0.01, Y(11.85), 'READ IT LIKE THIS', fontsize=10, weight='bold', va='top')
    fig.text(0.01, Y(12.1),
             '- Coverage mixes two things: how far the fits sit from the truth on average (the bias), and how large '
             'the stated error is beside the fits\' own scatter (the spread).\n'
             '   One number cannot tell them apart.\n'
             '- A bias costs coverage at any error size: every coloured curve in C lies below the black one. To get '
             '0.68 back, the error must grow (the dots on C\'s 0.68 line):\n'
             '   for a bias of one spread or more, to about the bias plus half a spread. Then 0.68 is the right number '
             'for the wrong reason: in B, case 4 reaches 0.68\n'
             '   while its median fit still sits %.1f stated errors low.\n'
             '- A tighter spread makes the same bias in counts a larger bias in spreads. Fit 2 scatters less than '
             'fit 1 (%.0f against %.0f counts) but sits %.0f counts low,\n'
             '   %.1f of its spreads, so its own error covers only %.2f.\n'
             '- An overstated error with no bias is the safe side (B, case 2: %.2f, the fits centred on the truth). '
             'Coverage cannot see the bias\'s sign: reading high\n'
             '   and reading low score the same.\n'
             '- So read coverage beside the bias, which keeps its sign and size (F1 C gives each fit\'s median '
             'relative error with its sign, F2 B its size). High coverage with no bias:\n'
             '   an error on the safe side. High coverage with a bias: a bias covered by a large error.'
             % (abs(stats[3]['med']), spread[2], spread[1], abs(off[2]), abs(stats[2]['bias']), stats[2]['cov'],
                stats[1]['cov']),
             fontsize=9, va='top', linespacing=1.35)
    fig.text(0.01, Y(14.1), 'HOW EACH NUMBER IS MADE: A, B: made here, nothing private: Cu Ka at %.3f keV, FWHM %.3f '
             'keV, %.0f counts, on %.0f counts per %.3f keV channel falling %.0f per keV; Poisson counts, seed %d; '
             'each fit a Gaussian on a straight line\nby least squares (scipy curve_fit, weighted by the counts and '
             'then by the first fit\'s curve), its stated error from the fit\'s covariance. pull = (fitted area - %.0f) '
             '/ stated error; pull spread = 1.4826 x the median absolute\ndeviation of the pulls; coverage = the '
             'share with |pull| <= 1; bias in spreads = median pull / pull spread; stated error / true spread = 1 / '
             'pull spread (as the bench\'s robust.csv). C: coverage = Phi(r - b) - Phi(-r - b),\nr = stated error / '
             'true spread, b = bias / true spread. D: water10_all robust.csv (xrf-fitbench ad0c255, every fit\'s '
             'estimate and error calibrated on its clean twin): median_pull, robust_pull_sd, coverage_68; r and b as '
             'in B. Bare-blank\nconditions have no truth and give no dot.'
             % (EX['centre'], EX['fwhm'], EX['area'], EX['b0'], EX_GAIN, -EX['b1'], EX_SEED, EX['area']),
             fontsize=8, va='top', linespacing=1.3)
    fig.text(0.01, Y(14.97), 'NOT SHOWN: which fit each dot of D is (F2 B and C give each fit\'s medians); the sign of D\'s '
             'biases (C\'s curves are the same for either sign); the runs at 18-20 keV (F1); any spectrum or blank '
             'name (private).', fontsize=8, va='top', color='#7a0000')
    check_layout(fig, 'F3_bias_coverage.png')
    fig.savefig(os.path.join(HERE, 'F3_bias_coverage.png'), dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    for f in [BLANKS, WIDE, WATER] + [r[2] for r in RUNS.values()]:
        if not os.path.exists(f):
            raise SystemExit('missing input: %s' % f)
    fig1()
    fig2()
    fig3()
    with open(os.path.join(HERE, 'numbers.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['figure', 'panel', 'group', 'method', 'value'])
        w.writerows(OUT_ROWS)
    print('wrote F1_no_partner.png, F2_water10.png, F3_bias_coverage.png, numbers.csv')
