"""#448: is a faint reflectivity point's error bar honest, and which error model to use at which background.

Synthetic counts with a known truth (no data files). One point is a signal box S ~ Poisson(s + b) and two side
boxes L, R ~ Poisson(b) of the same size, counts per box after a point's frames are summed. The reader's signal
is S - (L + R)/2. For every true signal s and background b, ``--repeats`` points are drawn and each error model
is asked how often its range holds s (aim 68.27 %, one sigma):

  A  today's error bar: net +- sqrt(S + (L + R)/4) (TwoDDetector.netROI, monitor term left out: it scales the
     signal and its error alike; the counting scale 1.12 left out: it is measured on real data's excess scatter)
  D  one count added to each box: net +- sqrt(S+1 + (L+1 + R+1)/4) (each box's rate as its flat-prior mean n+1)
  R  the reader since #448: D when the side boxes hold fewer than errors.LOW_BACKGROUND counts each on average
     (the measured background, (L + R)/2), A otherwise
  B  Feldman-Cousins' interval for a Gaussian bounded at 0, at A's sigma (lss_core.fitcore.confidence)
  C  Feldman-Cousins' interval for Poisson counts on a known background, the side-box average taken as known

Writes to ``--out``: coverage.csv (one row per background, signal and model), ranges.csv (the worst and mean
coverage over the signals, per background and model), and three slides:
  slide1_is_the_error_bar_honest.png      how a point's error bar is made, the test, where it fails, why
  slide2_what_could_be_written.png        the five models on example points and at three background levels
  slide3_ranges_and_the_rule.png          the background range where each model is honest, and the reader's rule
Slide 0 (on real runs: are faint points on a high background?) is ref_low_counts_real.py's (private data).

    python tests/tools/ref_low_counts.py [--out DIR] [--repeats N]
"""
import argparse
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT,) if p not in sys.path]
OUT_DEFAULT = os.path.join(ROOT, 'docs', 'studies', 'ref_low_counts')

CL = 0.6827
BACKGROUNDS = (0.0, 0.2, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 25.0, 100.0)
SIGNALS = (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 30.0)
C_MAX_B = 25.0            # model C is not computed above this background (slow, and it already fails at 25)
MODELS = ('A', 'D', 'R', 'B', 'C')
NAMES = {'A': 'A  today', 'D': 'D  one count added per box', 'R': 'R  the reader now (D below %g, else A)',
         'B': 'B  A, not below zero (FC Gaussian)', 'C': 'C  counting statistics (FC Poisson)'}
COLOURS = {'A': '#4a4a4a', 'D': '#7b3fa0', 'R': '#1f4e79', 'B': '#d9822b', 'C': '#2b8a3e'}
DARK, MID = '#b00020', '#1f4e79'


def sigma_a(S, L, R):
    return np.sqrt(S + (L + R) / 4.0)


def sigma_d(S, L, R):
    return np.sqrt(S + 1.0 + (L + R + 2.0) / 4.0)


def sigma_r(S, L, R, threshold):
    return np.where((L + R) / 2.0 < threshold, sigma_d(S, L, R), sigma_a(S, L, R))


def _fcp(pair):
    from lss_core.fitcore import confidence as fc
    return fc.poisson_interval(pair[0], pair[1], CL, monotone=False)


def poisson_ranges(pairs, procs):
    """C's interval for every distinct (n, b_hat), on ``procs`` worker processes (0.02-0.3 s each)."""
    pairs = sorted(pairs)
    if procs > 1 and len(pairs) > 50:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(procs) as ex:
            got = list(ex.map(_fcp, pairs, chunksize=16))
    else:
        got = [_fcp(p) for p in pairs]
    return dict(zip(pairs, got))


def coverage(repeats, threshold, seed=448, procs=1):
    """Rows (b, s, model, coverage, mean width, share with width 0)."""
    from lss_core.fitcore import confidence as fc
    rng = np.random.default_rng(seed)
    belt = fc.gaussian_belt(CL)
    draws = {}
    for b in BACKGROUNDS:                    # every draw first, in a fixed order: the numbers do not depend on procs
        for s in SIGNALS:
            draws[b, s] = tuple(rng.poisson(m, repeats).astype(float) for m in (s + b, b, b))
    fcp = poisson_ranges({(int(n), bh) for (b, s), (S, L, R) in draws.items() if b <= C_MAX_B
                          for n, bh in zip(S, (L + R) / 2.0)}, procs)
    rows = []
    for b in BACKGROUNDS:
        for s in SIGNALS:
            S, L, R = draws[b, s]
            net = S - (L + R) / 2.0
            ranges = {}
            for m, sg in (('A', sigma_a(S, L, R)), ('D', sigma_d(S, L, R)), ('R', sigma_r(S, L, R, threshold))):
                ranges[m] = (net - sg, net + sg)
            sa = sigma_a(S, L, R)
            lo, hi = np.zeros(repeats), np.zeros(repeats)
            ok = sa > 0
            if ok.any():
                glo, ghi = fc.gaussian_intervals(net[ok] / sa[ok], CL, belt=belt)
                lo[ok], hi[ok] = np.asarray(glo) * sa[ok], np.asarray(ghi) * sa[ok]
            ranges['B'] = (lo, hi)
            if b <= C_MAX_B:
                c = np.array([fcp[int(n), bh] for n, bh in zip(S, (L + R) / 2.0)])
                ranges['C'] = (c[:, 0], c[:, 1])
            for m in MODELS:
                if m not in ranges:
                    continue
                lo, hi = ranges[m]
                rows.append((b, s, m, float(np.mean((lo <= s) & (s <= hi))), float(np.mean(hi - lo)),
                             float(np.mean(hi - lo <= 0))))
    return rows


def summarise(rows):
    """(b, model, worst coverage over the signals, mean coverage)."""
    out = []
    for b in BACKGROUNDS:
        for m in MODELS:
            c = [r[3] for r in rows if r[0] == b and r[2] == m]
            if c:
                out.append((b, m, min(c), float(np.mean(c))))
    return out


def lookup(rows, b, m):
    return np.array([r[3] for r in rows if r[0] == b and r[2] == m])


def slides(rows, ranges, repeats, threshold, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from lss_core.fitcore import confidence as fc

    plt.rcParams.update({'font.size': 10, 'axes.titlesize': 11, 'axes.spines.top': False,
                         'axes.spines.right': False})
    se = np.sqrt(CL * (1 - CL) / repeats)
    xt = np.arange(len(SIGNALS))
    xl = ['%g' % v for v in SIGNALS]

    def band(ax, pct=True):
        f = 100 if pct else 1
        ax.axhspan(f * (CL - 2 * se), f * (CL + 2 * se), color='#dddddd', zorder=0)
        ax.axhline(f * CL, color='#888888', lw=0.8, zorder=0)

    def step(ax, n, title):
        ax.set_title('%d.  %s' % (n, title), loc='left', weight='bold')

    def header(fig, title, sub):
        fig.text(0.04, 0.955, title, fontsize=15, weight='bold')
        fig.text(0.04, 0.917, sub, fontsize=10, color='#333333')

    def footer(fig, text):
        fig.text(0.04, 0.012, text, fontsize=7.5, color='#666666')

    wobble = ('Synthetic counts, known truth, %d repeats per case (seed 448).  Grey band: 68 %% +- 2 standard errors.'
              % repeats)

    # ---------------------------------------------------------------------------------------------- slide 1
    fig = plt.figure(figsize=(14, 9.4))
    gs = fig.add_gridspec(3, 2, height_ratios=[1, 0.16, 1], hspace=0.38, wspace=0.2, left=0.06, right=0.98,
                          top=0.86, bottom=0.07)
    header(fig, '#448, slide 1:  Is a faint reflectivity point\'s error bar honest?',
           'Short answer: yes when the background is a few counts or more per box; no for the faintest points, '
           'where most of the counts are zero.')
    ax = fig.add_subplot(gs[0, 0])
    step(ax, 1, 'How one reflectivity point is measured')
    x = np.arange(0, 60)
    spot = 25 * np.exp(-0.5 * ((x - 30) / 2.5) ** 2)
    counts = np.random.default_rng(4).poisson(3.0 + spot)
    for lo, hi, c, lab in ((6, 18, '#8fb3d9', 'left side box\n(background only)'),
                           (24, 36, '#f2c98f', 'signal box\n(spot + background)'),
                           (42, 54, '#8fb3d9', 'right side box\n(background only)')):
        ax.add_patch(Rectangle((lo - 0.5, 0), hi - lo, 42, color=c, alpha=0.45, lw=0))
        ax.text((lo + hi) / 2 - 0.5, 36, lab, ha='center', va='center', fontsize=8.5)
    ax.bar(x, counts, width=0.9, color='#333333')
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 42)
    ax.set_xlabel('position across the detector (pixels)  -  an illustration, not real data')
    ax.set_ylabel('counts per pixel')
    tx = fig.add_subplot(gs[1, 0])
    tx.axis('off')
    tx.text(0.5, 1.0, 'The reader adds up the counts in each box.\n'
            'Signal = counts in the signal box  minus  the average of the two side boxes.\n'
            'Error bar = square root of (signal-box counts + a quarter of the side-box counts), '
            'from counting statistics.', transform=tx.transAxes, ha='center', va='top', fontsize=9,
            bbox=dict(fc='#f7f7f7', ec='#bbbbbb', lw=0.6))

    ax = fig.add_subplot(gs[0, 1])
    step(ax, 2, 'The test: fake points whose true signal we know')
    rng = np.random.default_rng(448)
    b0, s0, n0 = 1.0, 2.0, 40
    S = rng.poisson(s0 + b0, n0)
    L = rng.poisson(b0, n0)
    R = rng.poisson(b0, n0)
    net = S - (L + R) / 2
    sig = sigma_a(S, L, R)
    hit = np.abs(net - s0) <= sig
    for i in range(n0):
        ax.errorbar(i + 1, net[i], sig[i], fmt='o', ms=4, color=MID if hit[i] else DARK, elinewidth=1.2, capsize=2)
    ax.axhline(s0, color='black', lw=1.2)
    z = np.nonzero(sig == 0)[0]
    if len(z):
        ax.annotate('all boxes empty:\nerror bar 0', (z[0] + 1, 0), xytext=(z[0] - 6, -3.3), fontsize=8,
                    color=DARK, arrowprops=dict(arrowstyle='->', color=DARK))
    ax.text(n0 + 0.8, s0, ' true\n signal', va='center', fontsize=8.5)
    ax.set_xlim(0, n0 + 4)
    ax.set_xlabel('repeat number (the same point, measured again with new random counts)')
    ax.set_ylabel('measured signal (counts)')
    whole = lookup([r for r in rows if r[1] == s0], b0, 'A')[0]
    ax.text(0.01, 0.98, 'Example: true signal 2 counts, background 1 count per box.\n'
            'Blue: the error bar reaches the true signal (%d of %d = %.0f %%).  Red: it misses.\n'
            'Over all %d repeats of this case: %.0f %%.  (40 repeats wobble by about +-7 points.)'
            % (hit.sum(), n0, 100 * hit.mean(), repeats, 100 * whole), transform=ax.transAxes, va='top',
            fontsize=8.5)
    ax.set_ylim(-4, 9.5)
    tx = fig.add_subplot(gs[1, 1])
    tx.axis('off')
    tx.text(0.5, 1.0, 'An honest error bar reaches the truth about 68 %% of the time (the meaning of "one sigma").\n'
            'We repeat this %d times for each true signal and background, and count how often it does.' % repeats,
            transform=tx.transAxes, ha='center', va='top', fontsize=9, bbox=dict(fc='#f7f7f7', ec='#bbbbbb', lw=0.6))

    ax = fig.add_subplot(gs[2, 0])
    step(ax, 3, 'Result: how often today\'s error bar reaches the truth')
    band(ax)
    style = {0.2: (DARK, '-', 'o', 2.2), 1.0: (DARK, '--', 's', 1.4), 5.0: (MID, '-', '^', 1.0),
             25.0: (MID, '--', 'v', 1.0), 100.0: (MID, ':', 'd', 1.0)}
    for b, (c, ls, mk, lw) in style.items():
        ax.plot(xt, 100 * lookup(rows, b, 'A'), ls, marker=mk, color=c, lw=lw, ms=5,
                label='background %g count%s per box' % (b, '' if b == 1 else 's'))
    worst = 100 * lookup(rows, 0.2, 'A')
    ax.set_xticks(xt)
    ax.set_xticklabels(xl)
    ax.set_ylim(25, 100)
    ax.set_xlabel('true signal (counts in the signal box, after subtracting background)')
    ax.set_ylabel('how often the error bar reaches the truth (%)')
    ax.legend(fontsize=8, loc='upper right', ncol=2)
    ax.text(3.3, 30, 'grey band: 68 %%, give or take the\nrandom wobble of %d repeats' % repeats, fontsize=8,
            color='#555555')
    i = int(np.argmin(worst))
    ax.annotate('faint points: as low as %.0f %%' % worst[i], (xt[i], worst[i]), xytext=(2.4, 46), fontsize=9,
                color=DARK, weight='bold', arrowprops=dict(arrowstyle='->', color=DARK))

    ax = fig.add_subplot(gs[2, 1])
    step(ax, 4, 'Why: few counts give a small, unreliable error bar')
    for b, c, mk in ((0.2, DARK, 'o'), (1.0, '#e0707f', 's')):
        z = np.array([r[5] for r in rows if r[0] == b and r[2] == 'A'])
        ax.plot(xt, 100 * z, '-', marker=mk, color=c, lw=1.8,
                label='background %g count%s per box' % (b, '' if b == 1 else 's'))
    ax.set_xticks(xt)
    ax.set_xticklabels(xl)
    ax.set_ylim(0, 60)
    ax.set_xlabel('true signal (counts)')
    ax.set_ylabel('points where all three boxes are empty (%)')
    ax.legend(fontsize=8.5, loc='upper right')
    ax.text(0.53, 0.80, 'All three boxes empty: the point was written\n'
            'as reflectivity 0 with an error bar of 0, a\n'
            'claim of a perfect measurement. A fit that\n'
            'weights points by their error bars trusts it\n'
            'infinitely.\n\n'
            'In general a low count gives a small error\n'
            'bar, so the unluckiest points look the most\n'
            'precise.\n\n'
            'Background 5 or more per box: never empty.', transform=ax.transAxes, va='top', fontsize=8.8,
            bbox=dict(fc='white', ec=DARK, lw=0.7))
    footer(fig, wobble + '  Monitor noise left out (it scales signal and error alike); counts per box, a '
           'point\'s frames summed.')
    fig.savefig(os.path.join(out, 'slide1_is_the_error_bar_honest.png'), dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------------------------------------- slide 2
    fig = plt.figure(figsize=(14, 8.8))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.1, 1], hspace=0.55, wspace=0.22, left=0.06, right=0.98,
                          top=0.85, bottom=0.08)
    header(fig, '#448, slide 2:  What could be written for faint points instead',
           'Five ways to turn the same counts into a range for the true signal, and how often each holds the truth '
           'at three background levels.')
    ax = fig.add_subplot(gs[0, :])
    step(ax, 5, 'Five ways to give a range, on seven example points (each bar should hold the true signal 68 % of '
         'the time)')
    cases = [(0, 0, 0), (0, 1, 0), (1, 0, 0), (2, 0, 1), (3, 1, 0), (5, 1, 1), (12, 5, 6)]
    off = {'A': 0.32, 'D': 0.16, 'B': 0.0, 'C': -0.16}
    for i, (S_, L_, R_) in enumerate(cases):
        netv = S_ - (L_ + R_) / 2
        sa, sd = float(sigma_a(S_, L_, R_)), float(sigma_d(S_, L_, R_))
        y = len(cases) - 1 - i
        if sa > 0:
            lo, hi = fc.gaussian_interval(netv / sa, CL)
            lo, hi = lo * sa, hi * sa
        else:
            lo = hi = 0.0
        plo, phi = fc.poisson_interval(int(S_), (L_ + R_) / 2, CL, monotone=False)
        bars = {'A': (netv - sa, netv + sa), 'D': (netv - sd, netv + sd), 'B': (lo, hi), 'C': (plo, phi)}
        for m, (a, b_) in bars.items():
            ax.plot([a, b_], [y + off[m]] * 2, color=COLOURS[m], lw=4.5, solid_capstyle='butt')
            if b_ - a <= 0:
                ax.plot([a], [y + off[m]], '|', color=COLOURS[m], ms=11, mew=3)
        ax.text(0.005, y + 0.08, 'signal box %2d, side boxes %d and %d  ->  %+.1f +- %.1f' % (S_, L_, R_, netv, sa),
                va='center', fontsize=9, family="monospace", transform=ax.get_yaxis_transform())
        note = ''
        if sa == 0:
            note = '   <- all empty: A and B have zero width'
        elif plo == 0:
            note = '   <- C: "at most %.1f", an upper limit' % phi
        ax.text(max(phi, netv + sd) + 0.25, y + 0.08, note, va='center', fontsize=8.5, color='#444444')
    ax.axvline(0, color='#999999', lw=0.8)
    ax.set_xlim(-18, 32)
    ax.set_ylim(-0.6, len(cases) - 0.4)
    ax.set_yticks([])
    ax.spines['left'].set_visible(False)
    ax.set_xlabel('true signal (counts)')
    ax.text(0.995, 0.02, 'A (dark grey): today\'s error bar, signal +- error.\n'
            'D (purple): the same, with one count added to each box: never zero.\n'
            '      R, the reader now, is D when the side boxes average under %g counts, else A.\n'
            'B (orange): A\'s error bar, but the range may not go below zero\n'
            '      (Feldman & Cousins 1998, the normal-distribution version).\n'
            'C (green): a range from counting (Poisson) statistics, the side-box\n'
            '      average taken as the exact background (Feldman & Cousins, counting).' % threshold,
            transform=ax.transAxes, ha='right', va='bottom', fontsize=8.5, bbox=dict(fc='white', ec='#999999', lw=0.6))
    for k, (b, word) in enumerate(((0.2, 'very faint'), (1.0, 'faint'), (25.0, 'brighter'))):
        ax = fig.add_subplot(gs[1, k])
        if k == 0:
            pos = ax.get_position()
            fig.text(pos.x0, pos.y1 + 0.045, '6.  How often each way holds the truth, at three background levels',
                     fontsize=11, weight='bold')
        band(ax)
        for m, st in (('A', 'o-'), ('D', 'D-'), ('B', 's--'), ('C', '^:')):
            v = lookup(rows, b, m)
            if len(v):
                ax.plot(xt, 100 * v, st, color=COLOURS[m], ms=4, lw=1.4, label=NAMES[m] if k == 0 else None)
        ax.set_xticks(xt)
        ax.set_xticklabels(xl, fontsize=8)
        ax.set_ylim(25, 102)
        ax.set_xlabel('true signal (counts)')
        ax.text(0.5, 1.02, 'background %g count%s per box (%s)' % (b, '' if b == 1 else 's', word),
                transform=ax.transAxes, ha='center', fontsize=9.5)
        if k == 0:
            ax.set_ylabel('how often the range holds the truth (%)')
            ax.legend(fontsize=7.5, loc='lower right')
            ax.text(0.36, 0.97, 'A and B miss often.\nD and C hold it, on the safe side.', transform=ax.transAxes,
                    va='top', fontsize=8.5, color=DARK)
        elif k == 1:
            ax.text(0.03, 0.04, 'A starts to hold; D a little wide.', transform=ax.transAxes, va='bottom',
                    fontsize=8.5, color=MID)
        else:
            ax.text(0.03, 0.04, 'A, D and B all hold it. C misses: it treats\nthe side-box average as exact, but '
                    'it is\nonly measured.', transform=ax.transAxes, va='bottom', fontsize=8.5, color=COLOURS['C'])
    footer(fig, wobble + '  Feldman & Cousins, Phys. Rev. D 57, 3873 (1998).')
    fig.savefig(os.path.join(out, 'slide2_what_could_be_written.png'), dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------------------------------------- slide 3
    fig = plt.figure(figsize=(14, 8.8))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], width_ratios=[1.35, 1], hspace=0.5, wspace=0.18, left=0.06,
                          right=0.98, top=0.85, bottom=0.1)
    header(fig, '#448, slide 3:  The background range where each error model is honest, and the reader\'s rule',
           'Decision: below %g background counts per box the reader now adds one count to each box (D); above, '
           'today\'s error bar stays (A).' % threshold)
    bx = np.array(BACKGROUNDS)
    xb = np.where(bx > 0, bx, 0.07)

    def by_b(m, col):
        return np.array([next((r[col] for r in ranges if r[0] == b and r[1] == m), np.nan) for b in BACKGROUNDS])

    for row, (col, what) in enumerate(((2, 'the worst case over the true signals'), (3, 'the average over the true '
                                                                                       'signals'))):
        ax = fig.add_subplot(gs[row, 0])
        step(ax, 7 + row, 'How often each holds the truth: %s' % what)
        band(ax)
        ax.axvspan(0.05, threshold, color=COLOURS['D'], alpha=0.06, lw=0)
        ax.axvline(threshold, color=COLOURS['R'], lw=1, ls='--')
        for m, st in (('A', 'o-'), ('D', 'D-'), ('B', 's--'), ('C', '^:'), ('R', '-')):
            v = by_b(m, col)
            kw = dict(lw=3.2, alpha=0.45, zorder=1) if m == 'R' else dict(ms=4.5, lw=1.4, zorder=2)
            ax.plot(xb, 100 * v, st, color=COLOURS[m], label=NAMES[m] % threshold if m == 'R' else NAMES[m], **kw)
        ax.set_xscale('log')
        ax.set_xlim(0.05, 150)
        ax.set_xticks(xb)
        ax.set_xticklabels(['0'] + ['%g' % v for v in bx[1:]], fontsize=8)
        ax.minorticks_off()
        ax.set_ylim(25 if row == 0 else 55, 100)
        ax.set_xlabel('true background (counts per box; 0 drawn at the left)')
        ax.set_ylabel('holds the truth (%)')
        ax.text(threshold * 1.05, (96 if row == 0 else 97), ' threshold %g' % threshold, color=COLOURS['R'],
                fontsize=8.5)
        if row == 0:
            ax.legend(fontsize=7.5, loc='lower right', ncol=2)
    # the ranges, as a table in words
    ax = fig.add_subplot(gs[:, 1])
    ax.axis('off')
    step(ax, 9, 'Ranges for each error model')
    wa = by_b('A', 2)
    wd = by_b('D', 2)
    wr = by_b('R', 2)
    lo_bs = bx < threshold

    def span(v):
        lo, hi = round(100 * np.nanmin(v)), round(100 * np.nanmax(v))
        return '%d' % lo if lo == hi else '%d-%d' % (lo, hi)
    text = (
        'A  today\'s error bar (signal +- error)\n'
        '   honest from about %g counts per box up: its worst\n'
        '   case is %s %% there.  Below 1 count per box it\n'
        '   falls to %.0f %%, and up to half the points are written\n'
        '   with an error bar of 0.\n\n'
        'D  one count added to each box\n'
        '   honest or safe below %g counts per box: worst case\n'
        '   %s %%, never zero.  Above, a little wide (%.0f %%\n'
        '   on average at 5 counts), so it is not used there.\n\n'
        'R  the reader now: D below %g counts per box (measured\n'
        '   from the side boxes), A above.  Worst case %s %%\n'
        '   at every background.  A bright point on a dark\n'
        '   background: under 1 %% once its signal box holds\n'
        '   100 counts.\n\n'
        'B  Feldman-Cousins, Gaussian, not below zero: as good\n'
        '   as A from about 5 counts, and half as wide near zero;\n'
        '   it is a range, not one error bar, so it suits a limits\n'
        '   file, not the reflectivity column.  Not written today.\n\n'
        'C  Feldman-Cousins, counting statistics: good below\n'
        '   about 5 counts per box; misses (worst %.0f %%) by 25,\n'
        '   because the side boxes only measure the background.\n'
        '   Also a range, also not written today.\n\n'
        'On real runs (slide 0) 95 %% of faint points have 5 or\n'
        'more background counts per box: R changes the error bar\n'
        'of under 5 in 100 faint points.  No more time is\n'
        'needed on this question.'
        % (threshold, span(wa[~lo_bs]), 100 * np.nanmin(wa[bx < 1]),
           threshold, span(wd[lo_bs]),
           100 * by_b('D', 3)[list(bx).index(5.0)], threshold, span(wr),
           100 * by_b('C', 2)[list(bx).index(25.0)]))
    ax.text(0.0, 0.985, text, transform=ax.transAxes, va='top', fontsize=9, linespacing=1.22, family='monospace',
            bbox=dict(fc='#f7f7f7', ec='#bbbbbb', lw=0.6))
    footer(fig, wobble + '\nWorst case: the lowest coverage over true signals 0-30 counts.  The reader\'s rule: '
           'errors.LOW_BACKGROUND, TwoDDetector.countingParts.')
    fig.savefig(os.path.join(out, 'slide3_ranges_and_the_rule.png'), dpi=150)
    plt.close(fig)


def main(argv=None):
    from lss_core.errors import LOW_BACKGROUND
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DEFAULT, help='output folder (default docs/studies/ref_low_counts)')
    ap.add_argument('--repeats', type=int, default=4000, help='synthetic points per background and signal '
                    '(default 4000; 1000 is a quick look)')
    ap.add_argument('--threshold', type=float, default=LOW_BACKGROUND,
                    help='background counts per box below which R uses D (default: the reader\'s, %g)'
                    % LOW_BACKGROUND)
    ap.add_argument('--procs', type=int, default=max(1, (os.cpu_count() or 2) - 1),
                    help='worker processes for C\'s Poisson intervals (default: the CPUs less one)')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    rows = coverage(a.repeats, a.threshold, procs=a.procs)
    ranges = summarise(rows)
    with open(os.path.join(a.out, 'coverage.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['background_per_box', 'signal', 'model', 'coverage', 'mean_width', 'share_zero_width'])
        w.writerows([(b, s, m, '%.4f' % c, '%.3f' % wd, '%.4f' % z) for b, s, m, c, wd, z in rows])
    with open(os.path.join(a.out, 'ranges.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['background_per_box', 'model', 'worst_coverage', 'mean_coverage'])
        w.writerows([(b, m, '%.4f' % lo, '%.4f' % mn) for b, m, lo, mn in ranges])
    slides(rows, ranges, a.repeats, a.threshold, a.out)
    print('background  ' + '  '.join('%-11s' % m for m in MODELS) + '  (worst / mean coverage, %)')
    for b in BACKGROUNDS:
        cells = []
        for m in MODELS:
            r = [x for x in ranges if x[0] == b and x[1] == m]
            cells.append('%4.0f / %4.0f' % (100 * r[0][2], 100 * r[0][3]) if r else '     -     ')
        print('%10g  %s' % (b, '  '.join(cells)))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
