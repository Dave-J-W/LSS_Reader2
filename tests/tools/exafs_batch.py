"""Fit every EXAFS energy scan of a SPEC file and draw its reduced curve: does the reader fit them all?

    python tests/tools/exafs_batch.py --spec SPECFILE --out OUT [--scans 12,13] [--backgrounds quadratic,linear]
        [--half 0.275] [--line 5.23] [--workers 4]

The owner asked for it on 2026-12-08 ("confirm that we can fit all the exafs scans (and show me all of the reduced
plots) ... don't lose the capability"). For every ``escan`` of the file (or ``--scans``):

- **the line:** the main line (Ka1 or La1) of the K or L3 edge nearest the scan's first argument
  (``lss_core.exafs.edge_line``), or ``--line`` keV for every scan; the box is the line ± ``--half`` keV;
- **the window sum**, ``lss_core.exafs.exafs`` (the EXAFS output, the absorber factor at each point's energy);
- **Fit lines** for each of ``--backgrounds``, ``lss_core.exafs.fitted`` with the line named: the window's Fit
  lines on the scan's spectra as one series, the area on the window sum's scale. A scan whose fit raises is
  recorded as failed, with the error; ``fitted`` itself fits again without points that hold no count in the box
  (an aborted point), and says so.

Written to ``--out``: ``summary.csv`` (one row per scan and background: the points, what the fit says, the
fallback, the points left out, the fit over the window sum above the edge), an Athena/Larch column file per scan
for the sum and for each background (``<file>_<scan>_sum.dat``, ``..._fit_<background>.dat``), and
``exafs_pages.pdf`` with a PNG per page: twelve scans to a page, each its curves on one scale and each fit over
the window sum below. Run it on private data only into a folder outside the repository: the pages show the
curves. ``--workers`` scans in parallel processes; about 25 s a scan of 150 points of the 7-element detector on
the owner's PC, most of it reading the MCA file from the network share.
"""
import argparse
import csv
import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PER_PAGE = 12
COLOURS = {'quadratic': '#1f5fa8', 'linear': '#2a7f3f', 'constant': '#7b3294'}
FIELDS = ['scan', 'command', 'family', 'edge_keV', 'line_keV', 'box_lo_keV', 'box_hi_keV', 'points', 'background',
          'status', 'rows', 'notes', 'fit_over_sum_above_edge', 'seconds']


def energy_scans(exp):
    return [n for n in sorted(exp.scans) if exp.scans[n].command.split()[:1] == ['escan']]


def run_scan(spec, scan, backgrounds, half, line, out):
    """Everything for one scan, in a worker: (summary rows, curves for the pages)."""
    sys.path.insert(0, ROOT)
    from lss_core import exafs as ex
    from lss_core.experiment import Experiment
    exp = Experiment(spec)
    cmd = exp.scans[scan].command
    base = dict(scan=scan, command=cmd)
    try:
        e0 = float(cmd.split()[1])
    except (IndexError, ValueError):
        e0 = None
    found = ex.edge_line(e0) if e0 is not None else None
    if line is not None:
        fam, edge, lk = (found[0] if found else '', found[1] if found else e0, float(line))
    elif found:
        fam, edge, lk = found
    else:
        return [dict(base, status='no edge', notes='no K or L3 edge within %g keV of %s keV; give --line'
                     % (ex.EDGE_TOLERANCE_KEV, e0))], None
    box = (lk - half, lk + half)
    base.update(family=fam, edge_keV=edge, line_keV=lk, box_lo_keV=round(box[0], 4), box_hi_keV=round(box[1], 4))
    name = os.path.basename(spec)
    curves = dict(scan=scan, edge=edge, family=fam, absorber=exp.scans[scan].parameters.get('Absorber'), fits={})
    rows = []
    t0 = time.time()
    try:
        s = ex.exafs(exp, [scan], box)
        curves['sum'] = s.rows
        s.save(os.path.join(out, '%s_%d_sum.dat' % (name, scan)))
        rows.append(dict(base, background='window sum', status='ok', rows=len(s.rows), points=len(s.rows),
                         notes='; '.join(s.notes), seconds=round(time.time() - t0, 2)))
    except Exception as e:
        rows.append(dict(base, background='window sum', status='failed', notes='%s: %s' % (type(e).__name__, e)))
        s = None
    for bg in backgrounds:
        t0 = time.time()
        try:
            r = ex.fitted(exp, [scan], box, line_kev=lk, background=bg)
            r.save(os.path.join(out, '%s_%d_fit_%s.dat' % (name, scan, bg)))
            curves['fits'][bg] = r.rows
            ratio = ''
            if s is not None and len(r.rows):
                common = {round(e, 1): mu for e, mu in zip(s.rows[:, 0], s.rows[:, 3])}
                above = [(mu, common.get(round(e, 1))) for e, mu in zip(r.rows[:, 0], r.rows[:, 3])
                         if e > edge * 1000.0 + 20 and common.get(round(e, 1))]
                if above:
                    ratio = round(float(np.median([a / b for a, b in above])), 4)
            fb = bool((r.fits.get(scan) or {}).get('fallback'))
            rows.append(dict(base, background=bg, status='fallback' if fb else 'ok', rows=len(r.rows),
                             points=len(exp.spectra([scan])), notes='; '.join(r.notes),
                             fit_over_sum_above_edge=ratio, seconds=round(time.time() - t0, 2)))
        except Exception as e:
            rows.append(dict(base, background=bg, status='failed', seconds=round(time.time() - t0, 2),
                             notes='%s: %s | %s' % (type(e).__name__, e,
                                                    traceback.format_exc().strip().splitlines()[-3][:200])))
    return rows, curves


def panel(fig, gs, c, rows):
    top = fig.add_subplot(gs[0])
    bot = fig.add_subplot(gs[1], sharex=top)
    bad = [r for r in rows if r.get('status') in ('failed', 'fallback', 'no edge') or 'left out' in (r.get('notes') or '')
           or 'without' in (r.get('notes') or '')]
    head = 'scan %d  %s  abs %s' % (c['scan'], c.get('family') or '?', c.get('absorber'))
    words = ['%s: %s' % (r['background'], r['status']) for r in bad if r.get('status') != 'ok']
    words += ['%s: points left out' % r['background'] for r in bad if r.get('status') == 'ok']
    top.set_title(head + ('\n' + ', '.join(words) if words else ''), fontsize=7, loc='left',
                  color='firebrick' if words else 'black')
    s = c.get('sum')
    if s is not None and len(s):
        s = s[np.argsort(s[:, 0], kind='stable')]       # in energy order: an aborted scan's last points sit at E0
        top.plot(s[:, 0], s[:, 3], '-', lw=0.7, color='#d95f02')
    lim = []
    for bg, f in c['fits'].items():
        if not len(f):
            continue
        f = f[np.argsort(f[:, 0], kind='stable')]
        col = COLOURS.get(bg, '#444444')
        if bg == 'quadratic':
            top.errorbar(f[:, 0], f[:, 3], yerr=f[:, 4], fmt='o', ms=1.6, lw=0.5, elinewidth=0.5, color=col)
        else:
            top.plot(f[:, 0], f[:, 3], '-', lw=0.8, color=col)
        if s is not None and len(s):
            common = {round(e, 1): mu for e, mu in zip(s[:, 0], s[:, 3])}
            pts = [(e, mu / common[round(e, 1)]) for e, mu in zip(f[:, 0], f[:, 3])
                   if common.get(round(e, 1))]
            if pts:
                pts = np.array(pts)
                bot.plot(pts[:, 0], pts[:, 1], '.', ms=1.5, color=col)
                lim.extend(pts[:, 1])
    if lim:
        lo, hi = np.percentile(lim, [1, 99])
        pad = 0.1 * (hi - lo) + 1e-3
        bot.set_ylim(lo - pad, hi + pad)
    for ax in (top, bot):
        if c.get('edge'):
            ax.axvline(c['edge'] * 1000.0, color='#bbbbbb', lw=0.5, ls=':')
    top.tick_params(labelsize=6, labelbottom=False)
    bot.tick_params(labelsize=6)
    bot.set_xlabel('incident energy (eV)', fontsize=6)
    top.set_ylabel('IF / I0', fontsize=6)
    bot.set_ylabel('fit / sum', fontsize=6)
    top.yaxis.get_offset_text().set_fontsize(6)


def pages(out, name, results, backgrounds):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    done = [(rows, c) for rows, c in results if c is not None]
    path = os.path.join(out, 'exafs_pages.pdf')
    with PdfPages(path) as pdf:
        n = len(done)
        for k in range(0, n, PER_PAGE):
            chunk = done[k:k + PER_PAGE]
            fig = plt.figure(figsize=(16, 11))
            outer = fig.add_gridspec(3, 4, hspace=0.45, wspace=0.28, left=0.05, right=0.99, top=0.92, bottom=0.05)
            for i, (rows, c) in enumerate(chunk):
                panel(fig, outer[i // 4, i % 4].subgridspec(2, 1, height_ratios=[3, 1], hspace=0.05), c, rows)
            key = ', '.join('%s = Fit lines, %s background%s' % (
                {'quadratic': 'blue', 'linear': 'green', 'constant': 'purple'}.get(b, 'grey'), b,
                ' (the default), with its error' if b == 'quadratic' else '') for b in backgrounds)
            fig.suptitle('%s, scans %d-%d (page %d of %d): %s; orange = window sum (the EXAFS output); below, each '
                         'fit / sum' % (name, chunk[0][1]['scan'], chunk[-1][1]['scan'], k // PER_PAGE + 1,
                                        (n + PER_PAGE - 1) // PER_PAGE, key), fontsize=9, x=0.05, ha='left')
            fig.savefig(os.path.join(out, 'exafs_page_%02d.png' % (k // PER_PAGE + 1)), dpi=110)
            pdf.savefig(fig)
            plt.close(fig)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--spec', required=True, help='the SPEC file; its MCA files in vortex/ beside it')
    ap.add_argument('--out', required=True, help='output folder (outside the repository for private data)')
    ap.add_argument('--scans', default='', help='comma-separated scan numbers (default: every escan)')
    ap.add_argument('--backgrounds', default='quadratic,linear',
                    help="Fit lines' backgrounds to run, comma-separated (quadratic is the window's default)")
    ap.add_argument('--half', type=float, default=0.275, help="the box's half width around the line, keV")
    ap.add_argument('--line', type=float, default=None, help='the line (keV) for every scan, instead of the edge\'s')
    ap.add_argument('--workers', type=int, default=1, help='scans fitted in parallel processes')
    ap.add_argument('--no-pages', action='store_true', help='the summary and the column files only')
    a = ap.parse_args(argv)
    sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    from lss_core.experiment import Experiment
    spec = os.path.abspath(a.spec)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    scans = [int(s) for s in a.scans.split(',') if s.strip()] or energy_scans(Experiment(spec))
    backgrounds = [b.strip() for b in a.backgrounds.split(',') if b.strip()]
    args = [(spec, n, backgrounds, a.half, a.line, out) for n in scans]
    if a.workers > 1:
        with ProcessPoolExecutor(a.workers) as pool:
            results = list(pool.map(run_scan, *zip(*args)))
    else:
        results = [run_scan(*x) for x in args]
    with open(os.path.join(out, 'summary.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, FIELDS, extrasaction='ignore')
        w.writeheader()
        for rows, _ in results:
            w.writerows(rows)
    fitrows = [r for rows, _ in results for r in rows if r.get('background') in backgrounds]
    for bg in backgrounds:
        mine = [r for r in fitrows if r['background'] == bg]
        print('%s background: %d scans, %d failed, %d on the fallback, %d with points left out'
              % (bg, len(mine), sum(r['status'] == 'failed' for r in mine),
                 sum(r['status'] == 'fallback' for r in mine), sum('left out' in (r.get('notes') or '')
                                                                  or 'without' in (r.get('notes') or '')
                                                                  for r in mine)))
    if not a.no_pages:
        print(pages(out, os.path.basename(spec), results, backgrounds))
    return results


if __name__ == '__main__':
    main()
