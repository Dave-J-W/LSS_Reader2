"""#448, slide 0: on real reflectivity runs, do faint points sit on a high background? (private data)

Reads the owner's runs listed in ``--list`` (SPEC files relative to ``--share``; on the owner's PC the patch
survey's list, sample_data/private/xr/patch/files.txt). Every reflectivity series of a run (the patch survey's
finder, ref_patch_survey.find_sets; at most ``--max-sets`` per run, spread over the run) is reduced by the reader
itself (Experiment.reflectivity, budget errors). After each frame's boxes are summed, the raw counts in each box are
recovered from the detector's own sums: counts = (box sum / its counting error)^2, since the counting variance is
the counts times the same scale squared (whole counts where they are low; large values can be "effective" counts
when a point's frames differ in monitor). A box of 0 counts has sum 0 and error 0, hence 0.

Writes to ``--out`` (public: aggregates only, runs numbered, never named; no curve, image or Qz of a single run):
  slide0_real_backgrounds.png   background per box against Qz and signal (all runs pooled, binned), faint
                                points' background, and the split run by run
  real_summary.csv              per run: points, faint points by background (under 1, 1-5, 5 or more counts per box)
and the per-point table to ``--points`` (private: keep it under sample_data/private/).

    python tests/tools/ref_low_counts_real.py [--list FILE] [--share DIR] [--out DIR] [--points CSV]
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT, HERE) if p not in sys.path]
OUT_DEFAULT = os.path.join(ROOT, 'docs', 'studies', 'ref_low_counts')
LIST_DEFAULT = os.path.join(ROOT, 'sample_data', 'private', 'xr', 'patch', 'files.txt')
POINTS_DEFAULT = os.path.join(ROOT, 'sample_data', 'private', 'xr', 'ref_low_counts', 'points.csv')
SHARE_DEFAULT = os.environ.get('LSS_PRIVATE_SHARE', '')   # the private share; no default here
COLUMNS = ['run', 'set', 'qz', 'S', 'L', 'R']


def counts(v, c):
    return 0.0 if c <= 0 else (v / c) ** 2


def one_run(job):
    """(rows, message) for one run: every frame's (run, set, qz, S, L, R) in raw counts per box."""
    k, spec, max_sets = job
    import warnings
    warnings.filterwarnings('ignore')
    from lss_core import reflectivity as refl
    from lss_core.experiment import Experiment
    import ref_patch_survey as rps
    rows, cur = [], {}
    orig = refl.frame_row

    def wrapped(detector, image, error, monitor, beam_xy, qz, *a, **kw):
        out = orig(detector, image, error, monitor, beam_xy, qz, *a, **kw)
        v, c = detector.roiParts['values'], detector.roiParts['counting']
        rows.append((k, cur['set'], float(qz), counts(v[0], c[0]), counts(v[2], c[1]), counts(v[4], c[2])))
        return out
    refl.frame_row = wrapped
    try:
        try:
            sets = rps.find_sets(spec)
        except Exception as e:               # noqa: BLE001 (a run that cannot be read is reported, not fatal)
            return rows, 'run %d: %s' % (k, type(e).__name__)
        if len(sets) > max_sets:
            idx = np.linspace(0, len(sets) - 1, max_sets).round().astype(int)
            sets = [sets[i] for i in sorted(set(idx))]
        t0, failed = time.time(), 0
        for j, (_, sp, scans) in enumerate(sets):
            cur['set'] = j
            try:
                Experiment(sp).reflectivity(scans, errors='budget')
            except Exception:                # noqa: BLE001
                failed += 1
        return rows, 'run %d: %d series (%d failed), %.0f s' % (k, len(sets), failed, time.time() - t0)
    finally:
        refl.frame_row = orig                # one run's wrapper must not stay under the next run's


def collect(files, share, max_sets, procs):
    jobs = [(k + 1, os.path.join(share, rel), max_sets) for k, rel in enumerate(files)]
    rows = []
    if procs > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(procs) as ex:
            for r, msg in ex.map(one_run, jobs):
                rows += r
                print(msg, flush=True)
    else:
        for job in jobs:
            r, msg = one_run(job)
            rows += r
            print(msg, flush=True)
    return rows


def draw(rows, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 10, 'axes.titlesize': 11, 'axes.spines.top': False,
                         'axes.spines.right': False})
    DARK, AMBER, MID, CLEAR = '#b00020', '#d9822b', '#1f4e79', '#444444'
    a = np.array(rows, float)
    ok = np.all(np.isfinite(a[:, 2:6]), axis=1) & np.any(a[:, 3:6] != 0, axis=1)
    n_bad = int((~ok).sum())                 # a box sum not finite, or every box empty: left out, and said so
    a = a[ok]
    run, st, qz, S, L, R = (a[:, i] for i in range(6))
    run = run.astype(int)
    B = (L + R) / 2.0
    net = S - B
    sig = np.sqrt(S + (L + R) / 4.0)
    faint = net < 2 * sig
    nf = int(faint.sum())
    zones = (faint & (B < 1), faint & (B >= 1) & (B < 5), faint & (B >= 5))
    p_lo, p_mid, p_hi = (100.0 * z.sum() / max(nf, 1) for z in zones)
    floor = 0.1

    def bplot(y):
        return np.where(y > 0, y, floor)

    fig = plt.figure(figsize=(14, 9.4))
    gs = fig.add_gridspec(2, 2, hspace=0.42, wspace=0.2, left=0.06, right=0.98, top=0.78, bottom=0.09)
    fig.text(0.04, 0.957, '#448, slide 0:  On real runs, is the background high on faint points?', fontsize=15,
             weight='bold')
    fig.text(0.04, 0.92, 'The owner\'s expectation: faint points sit on a high background, so the low-count problem '
             'of slides 1-3 rarely arises.', fontsize=10, color='#333333')
    lo_runs = sorted(set(run[faint & (B < 5)]))
    verdict = ('Answer: %s.  Of %d faint points, %.1f %% have 5 or more background counts per box (error bar '
               'honest);\n%.1f %% have 1 to 5 and %.1f %% under 1, all in %s.'
               % ('right' if p_hi >= 90 else ('mostly right' if p_hi >= 70 else 'partly right'), nf, p_hi, p_mid,
                  p_lo, ' and '.join('run %d' % k for k in lo_runs) or 'no run'))
    fig.text(0.04, 0.872, verdict, fontsize=10.5, weight='bold', color=MID if p_hi >= 70 else DARK)
    fig.text(0.04, 0.84, 'Data: %d private reflectivity runs (up to 8 series each, %d series, %d points), reduced '
             'by the reader itself; counts per box recovered from its own box sums. "Faint" = signal less than two '
             'error bars above zero.' % (len(set(run)), len(set(zip(run, st))), len(qz)), fontsize=8.8,
             color='#555555')

    # panels 1 and 2 are binned (owner, 2026-12-05): a scatter of every point let one series be traced as a streak,
    # so each cell gives only how many points fall in it (grey) and how many of them are faint (red number)
    from matplotlib.colors import LogNorm
    yedges = np.array([floor * 0.5, 1, 5, 10, 1e2, 1e3, 1e4, 1e5, 1e6, max(1e7, B.max() * 2)])
    yb = bplot(B)

    def binned(ax, x, xedges, xlabel, logx):
        h_all, _, _ = np.histogram2d(x, yb, bins=(xedges, yedges))
        h_faint, _, _ = np.histogram2d(x[faint], yb[faint], bins=(xedges, yedges))
        mesh = ax.pcolormesh(xedges, yedges, np.where(h_all > 0, h_all, np.nan).T, cmap='Greys',
                             norm=LogNorm(1, max(h_all.max(), 10)), alpha=0.55, lw=0)
        for i in range(len(xedges) - 1):
            for j in range(len(yedges) - 1):
                if h_faint[i, j]:
                    xc = np.sqrt(xedges[i] * xedges[i + 1]) if logx else 0.5 * (xedges[i] + xedges[i + 1])
                    ax.text(xc, np.sqrt(yedges[j] * yedges[j + 1]), '%d' % h_faint[i, j], ha='center',
                            va='center', fontsize=7, color=DARK, weight='bold')
        for y, c in ((1, DARK), (5, MID)):
            ax.axhline(y, color=c, lw=0.8, ls='--')
        ax.set_yscale('log')
        ax.set_ylim(yedges[0], yedges[-1])
        if logx:
            ax.set_xscale('log')
        ax.set_xlim(xedges[0], xedges[-1])
        ax.set_xlabel(xlabel)
        return mesh

    ax = fig.add_subplot(gs[0, 0])
    ax.set_title('1.  Background per box against Qz (all runs pooled, binned)', loc='left', weight='bold')
    mesh = binned(ax, qz, np.arange(0, max(qz.max(), 0.2) + 0.2, 0.2), 'Qz (1/A), cells 0.2 wide', False)
    ax.set_ylabel('background counts per box (0 in the bottom row)')
    fig.colorbar(mesh, ax=ax, pad=0.01, fraction=0.04).set_label('points in the cell', fontsize=8)
    ax.text(0.99, 0.02, 'grey: points in the cell\nred number: faint points in it\ndashed lines: 1 and 5 counts '
            'per box\n(slide 3: today\'s error bar\nhonest from ~3)', transform=ax.transAxes, ha='right', va='bottom',
            fontsize=8, color='#555555', bbox=dict(fc='white', ec='none', alpha=0.85, pad=1.5))

    ax = fig.add_subplot(gs[0, 1])
    ax.set_title('2.  Background per box against the point\'s signal (binned)', loc='left', weight='bold')
    sx = np.clip(net, 0.1, None)
    mesh = binned(ax, sx, np.array([0.05, 1] + [10.0 ** k for k in range(1, 10)]),
                  'signal counts (signal box minus background; 0.1 or less in the left column)', True)
    ax.set_ylabel('background counts per box')
    fig.colorbar(mesh, ax=ax, pad=0.01, fraction=0.04).set_label('points in the cell', fontsize=8)
    # the line where signal = 2 error bars: x = 2 sqrt(x + 1.5 B), i.e. B = (x^2 - 4x) / 6 (S = x + B, sigma^2 =
    # S + (L + R)/4); faint points lie to its left
    xs = np.logspace(np.log10(4.05), 9, 400)
    ax.plot(xs, (xs ** 2 - 4 * xs) / 6, color='black', lw=1.3)
    ax.annotate('signal = 2 error bars\nleft: faint, right: clear', xy=(60, (3600 - 240) / 6), xytext=(8, 2e5),
                fontsize=8, va='center', ha='center', arrowprops=dict(arrowstyle='->', color='black', lw=0.9),
                bbox=dict(fc='white', ec='#999999', lw=0.5, alpha=0.9))
    ax.text(0.02, 0.03, 'Slide 1\'s problem case: bottom left\n(little signal AND little background)',
            transform=ax.transAxes, ha='left', va='bottom', fontsize=8.5, color=DARK,
            bbox=dict(fc='white', ec='none', alpha=0.85, pad=1.5))

    ax = fig.add_subplot(gs[1, 0])
    ax.set_title('3.  Faint points only: how much background do they have?', loc='left', weight='bold')
    bf = B[faint]
    top = max(B.max(), 10) * 1.5
    edges = np.logspace(np.log10(0.5), np.log10(top), 30)
    hb, e = np.histogram(bf[bf > 0], bins=edges)
    h0 = int((bf == 0).sum())
    centres = np.sqrt(e[:-1] * e[1:])
    ax.bar(e[:-1], hb, width=np.diff(e), align='edge', edgecolor='white', lw=0.4,
           color=[DARK if c < 1 else (AMBER if c < 5 else MID) for c in centres])
    ax.bar([0.18], [h0], width=0.12, color=DARK)
    ax.set_xscale('log')
    ax.set_xlim(0.1, e[-1])
    ax.set_xlabel('background counts per box (bar at the far left: exactly 0)')
    ax.set_ylabel('number of faint points')
    ax.set_ylim(0, 2.3 * max(hb.max(), h0, 1))
    ax.text(0.02, 0.97, 'under 1 count per box:  %.1f %%  (%d points)\n1 to 5:  %.1f %%  (%d)\n5 or more:  %.1f %%  '
            '(%d)' % (p_lo, zones[0].sum(), p_mid, zones[1].sum(), p_hi, zones[2].sum()),
            transform=ax.transAxes, ha='left', va='top', fontsize=9, bbox=dict(fc='white', ec='#999999', lw=0.6))

    ax = fig.add_subplot(gs[1, 1])
    ax.set_title('4.  The same split, run by run (runs numbered, not named)', loc='left', weight='bold')
    ids = sorted(set(run[faint]))
    y = np.arange(len(ids))[::-1]
    for yi, k in zip(y, ids):
        m = faint & (run == k)
        n = m.sum()
        f = [(m & z).sum() / n for z in (B < 1, (B >= 1) & (B < 5), B >= 5)]
        ax.barh(yi, 100 * f[0], color=DARK)
        ax.barh(yi, 100 * f[1], left=100 * f[0], color=AMBER)
        ax.barh(yi, 100 * f[2], left=100 * (f[0] + f[1]), color=MID)
        ax.text(101, yi, '%d' % n, va='center', fontsize=7)
    ax.set_yticks(y)
    ax.set_yticklabels(['run %d' % k for k in ids], fontsize=7)
    ax.set_xlim(0, 108)
    ax.set_xlabel("share of the faint points (%): red under 1, amber 1-5, blue 5 or more counts per box", fontsize=9)
    ax.text(1.0, 1.0, 'faint points', transform=ax.transAxes, ha='right', va='bottom', fontsize=7)
    fig.text(0.04, 0.012, 'From private runs; aggregates only (runs numbered, no curve or image).  Counts per box = '
             '(box sum / its counting error)^2 from the reader\'s own reduction: whole counts where they are low;\n'
             'large values can be "effective" counts when a point\'s frames differ in monitor.  %d points left out '
             '(a non-finite box, or every box empty).  tests/tools/ref_low_counts_real.py.' % n_bad, fontsize=7.5, color='#666666')
    fig.savefig(os.path.join(out, 'slide0_real_backgrounds.png'), dpi=150)
    plt.close(fig)
    with open(os.path.join(out, 'real_summary.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['run', 'points', 'faint', 'faint_bg_under_1', 'faint_bg_1_to_5', 'faint_bg_5_or_more'])
        for k in sorted(set(run)):
            m = run == k
            w.writerow([k, int(m.sum()), int((faint & m).sum())] + [int((z & m).sum()) for z in zones])
    print('faint %d: under 1 %.1f %%, 1-5 %.1f %%, 5 or more %.1f %%; points %d; left out %d'
          % (nf, p_lo, p_mid, p_hi, len(qz), n_bad))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--list', default=LIST_DEFAULT, help='SPEC files, one per line, relative to --share (private)')
    ap.add_argument('--share', default=SHARE_DEFAULT, help='folder the list is relative to (default: $LSS_PRIVATE_SHARE)')
    ap.add_argument('--out', default=OUT_DEFAULT, help='folder of the public slide and summary')
    ap.add_argument('--points', default=POINTS_DEFAULT, help='the per-point table (private); read instead of '
                    'reducing again when it exists and --again is not given')
    ap.add_argument('--again', action='store_true', help='reduce the runs again even if --points exists')
    ap.add_argument('--max-sets', type=int, default=8, help='series per run at most (default 8)')
    ap.add_argument('--procs', type=int, default=4, help='runs reduced at once (default 4)')
    a = ap.parse_args(argv)
    os.chdir(ROOT)                           # the reader's .ui files and the survey's paths are relative
    if os.path.exists(a.points) and not a.again:
        with open(a.points) as f:
            rows = [tuple(float(r[c]) for c in COLUMNS) for r in csv.DictReader(f)]
    else:
        if not a.share:
            ap.error('give --share (or set LSS_PRIVATE_SHARE): the folder the private list is relative to')
        with open(a.list) as f:
            files = [x.strip() for x in f if x.strip()]
        rows = collect(files, a.share, a.max_sets, a.procs)
        os.makedirs(os.path.dirname(a.points), exist_ok=True)
        with open(a.points, 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            w.writerows(rows)
    os.makedirs(a.out, exist_ok=True)
    draw(rows, a.out)


if __name__ == '__main__':
    main()
