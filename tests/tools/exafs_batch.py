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
  recorded as failed, with the error; ``fitted`` itself gives points that hold no count in the box 0 with one
  count's error and fits the rest, and says so.
- Both leave out points whose monitor counted below 2000 counts/s (``lss_core.exafs.MIN_MONITOR_CPS``; the owner,
  2026-12-08), and points where the monitor and the detector disagree, at the default level
  (``lss_core.exafs.MONC_LEVEL``: a monc drop whose elastic over the monitor stands more than 4 sigma off its
  neighbours, or the elastic over the monitor drifting more than 10 % off its line on its side of the edge; the
  owner, 2026-12-09), and say how many and why.
- **Cautions** (another line in the box): the sum's line more than 30 eV from the line asked for or wider than
  0.22 keV; the fit below the edge above 10 % of its level above; or the fit above the window sum (a fitted shape
  wider than the box). Computed on the last background asked for.

Written to ``--out``: ``summary.csv`` (one row per scan and background: the points, what the fit says, the
fallback, the points left out, the fit over the window sum above the edge, the cautions), an Athena/Larch column
file per scan for the sum and for each background (``<file>_<scan>_sum.dat``, ``..._fit_<background>.dat``), and
``exafs_pages.pdf``: a summary page, then four scans to a page (a PNG of each page beside it), each scan its
curves with ±1σ bands on one scale and each fit over the window sum below, a legend on both axes (with the
median relative σ above the edge, since on a full scan the bands are often thinner than the line, and the
scan's notes in red). A scan with no count in the box at any point says so instead of drawing its one-count
bands. Run it on private data only into a
folder outside the repository: the pages show the curves. ``--workers`` scans in parallel processes; about 25 s a
scan of 150 points of the 7-element detector on the owner's PC, most of it reading the MCA file from the share.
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
PER_PAGE = 4
COLOURS = {'quadratic': '#1f5fa8', 'linear': '#2a7f3f', 'constant': '#7b3294', 'sum': '#d95f02'}
FIELDS = ['scan', 'command', 'family', 'edge_keV', 'line_keV', 'box_lo_keV', 'box_hi_keV', 'points', 'background',
          'status', 'rows', 'notes', 'fit_over_sum_above_edge', 'sum_line_keV', 'sum_fwhm_keV', 'caution', 'seconds']
CAUTION_OFF_KEV, CAUTION_FWHM_KEV, CAUTION_PRE_EDGE, CAUTION_OVER_SUM = 0.03, 0.22, 0.10, 1.0


def energy_scans(exp):
    return [n for n in sorted(exp.scans) if exp.scans[n].command.split()[:1] == ['escan']]


def _by_energy(rows):
    return rows[np.argsort(rows[:, 0], kind='stable')] if rows is not None and len(rows) else rows


def over_sum(fit, s):
    """(energy, fit / sum, its σ) at the energies both hold: the σ from both curves' errors."""
    if fit is None or s is None or not len(fit) or not len(s):
        return np.zeros((0, 3))
    common = {round(e, 1): (mu, err) for e, mu, err in zip(s[:, 0], s[:, 3], s[:, 4])}
    out = []
    for e, mu, err in zip(fit[:, 0], fit[:, 3], fit[:, 4]):
        ms = common.get(round(e, 1))
        if ms and ms[0]:
            r = mu / ms[0]
            out.append((e, r, abs(r) * np.hypot(err / mu if mu else 0.0, ms[1] / ms[0]) if mu else err / ms[0]))
    return _by_energy(np.array(out).reshape(-1, 3))


def cautions(edge_kev, line_kev, sum_line, fit, s):
    """The words of each caution that fires (module docstring)."""
    out = []
    if sum_line is not None:
        c, w = sum_line
        if abs(c - line_kev) > CAUTION_OFF_KEV or w > CAUTION_FWHM_KEV:
            out.append("the sum's line is %+.0f eV from the line asked for, %.2f keV wide"
                       % (1000 * (c - line_kev), w))
    if fit is not None and len(fit):
        e, y = fit[:, 0], fit[:, 3]
        lo, hi = y[e < edge_kev * 1000 - 20], y[e > edge_kev * 1000 + 30]
        if len(lo) >= 5 and len(hi) >= 5 and np.median(hi) > 0 and np.median(lo) / np.median(hi) > CAUTION_PRE_EDGE:
            out.append('the fit below the edge is %.0f %% of its level above' % (100 * np.median(lo) / np.median(hi)))
        r = over_sum(fit, s)
        r = r[r[:, 0] > edge_kev * 1000 + 30] if len(r) else r
        if len(r) >= 3 and np.median(r[:, 1]) > CAUTION_OVER_SUM:
            out.append('the fit is %.2f x the window sum' % np.median(r[:, 1]))
    return out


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
    curves = dict(scan=scan, edge=edge, line=lk, family=fam, absorber=exp.scans[scan].parameters.get('Absorber'),
                  fits={}, words={}, sum=None, caution=[])
    rows = []
    t0 = time.time()
    try:
        s = ex.exafs(exp, [scan], box)
        curves['sum'] = _by_energy(s.rows)
        curves['words']['sum'] = list(s.notes)
        s.save(os.path.join(out, '%s_%d_sum.dat' % (name, scan)))
        rows.append(dict(base, background='window sum', status='ok', rows=len(s.rows), points=len(s.rows),
                         notes='; '.join(s.notes), seconds=round(time.time() - t0, 2)))
    except Exception as e:
        rows.append(dict(base, background='window sum', status='failed', notes='%s: %s' % (type(e).__name__, e)))
        curves['words']['sum'] = ['failed: %s' % e]
    for bg in backgrounds:
        t0 = time.time()
        try:
            r = ex.fitted(exp, [scan], box, line_kev=lk, background=bg)
            r.save(os.path.join(out, '%s_%d_fit_%s.dat' % (name, scan, bg)))
            fit = _by_energy(r.rows)
            curves['fits'][bg] = fit
            both = r.fits.get(scan) or {}
            fb = bool(both.get('fallback'))
            sl = None
            ref, j = both.get('ref'), both.get('j')
            if not fb and ref is not None and j is not None and getattr(ref, 'peaks', None):
                sl = (float(ref.peaks[j].centre), float(ref.peaks[j].fwhm))
            ratio = over_sum(fit, curves['sum'])
            ratio = ratio[ratio[:, 0] > edge * 1000 + 20] if len(ratio) else ratio
            words = cautions(edge, lk, sl, fit, curves['sum'])
            if bg == backgrounds[-1]:
                curves['caution'] = words
            curves['words'][bg] = (['fallback: the detector\'s width'] if fb else []) + list(r.notes)
            rows.append(dict(base, background=bg, status='fallback' if fb else 'ok', rows=len(r.rows),
                             points=len(exp.spectra([scan])), notes='; '.join(r.notes),
                             fit_over_sum_above_edge=round(float(np.median(ratio[:, 1])), 4) if len(ratio) else '',
                             sum_line_keV=round(sl[0], 4) if sl else '', sum_fwhm_keV=round(sl[1], 4) if sl else '',
                             caution='; '.join(words), seconds=round(time.time() - t0, 2)))
        except Exception as e:
            curves['words'][bg] = ['FAILED: %s: %s' % (type(e).__name__, e)]
            rows.append(dict(base, background=bg, status='failed', seconds=round(time.time() - t0, 2),
                             notes='%s: %s | %s' % (type(e).__name__, e,
                                                    traceback.format_exc().strip().splitlines()[-3][:200])))
    return rows, curves


def _short(word):
    """a note made short for a panel (None: not worth a line there)"""
    import re
    w = word.split(': ', 1)[1] if word.startswith('scan ') and ': ' in word else word
    m = re.match(r'(\d+) points? with (\w+) below ([\d.]+) counts/s left out', w)
    if m:
        return '%s point%s with %s < %s counts/s left out' % (m.group(1), '' if m.group(1) == '1' else 's',
                                                               m.group(2), m.group(3))
    if 'no count in the window' in w:
        return 'points with no count in the box set to 0'
    if w.startswith('fallback'):
        return "fallback: the detector's width at the line"
    if 'no Monc left out' in w or 'with no ' in w:
        return w
    return w if len(w) <= 60 else w[:57] + '...'


def _short_caution(w):
    """a caution's words made short for a legend line"""
    import re
    m = re.match(r"the sum's line is ([+-]?\d+) eV from the line asked for, ([\d.]+) keV wide", w)
    if m:
        return "the sum's line %s eV off, %s keV wide" % m.groups()
    m = re.match(r'the fit below the edge is (\d+) % of its level above', w)
    if m:
        return 'the fit below the edge %s %% of above' % m.group(1)
    m = re.match(r'the fit is ([\d.]+) x the window sum', w)
    if m:
        return 'the fit %s × the window sum' % m.group(1)
    return w


def _rel_sigma(f, edge_kev):
    """the median relative σ above the edge, in %"""
    if f is None or not len(f):
        return None
    w = (f[:, 0] > edge_kev * 1000 + 30) & (f[:, 3] > 0)
    return float(np.median(f[w, 4] / f[w, 3])) * 100 if w.sum() >= 3 else None


def panel(fig, cell, c, rows, backgrounds):
    from matplotlib.lines import Line2D
    gs = cell.subgridspec(2, 1, height_ratios=[3, 1.25], hspace=0.07)
    top = fig.add_subplot(gs[0])
    bot = fig.add_subplot(gs[1], sharex=top)
    el = c.get('family', '').split()[0] if c.get('family') else '?'
    shell = 'K' if c.get('family', '').endswith('K') else 'L$_3$'
    line = r'K$\alpha_1$' if shell == 'K' else r'L$\alpha_1$'
    n = max((r.get('points') or 0 for r in rows if r.get('background') != 'window sum'), default=0)
    top.set_title('Scan %d: %s %s %.3f keV, %s %.3f keV, absorber %s, %s points'
                  % (c['scan'], el, shell, c['edge'], line, c['line'], c.get('absorber'), n), fontsize=9, loc='left')
    s = c.get('sum')
    cur, band = [], []          # (lowest, highest) of each curve, and of its ±1σ band
    # a scan with no count in the box at any point (a closed absorber, say): its one-count errors, times the
    # absorber factor, would fill the panel, so its zeros are drawn without bands and the panel says why
    nothing = s is not None and len(s) > 0 and not np.any(s[:, 3])

    def tag(name, f):
        rs = _rel_sigma(f, c['edge'])
        med = '' if rs is None else ', median %s %%' % ('%.0f' % rs if rs >= 10 else '%.2g' % rs)
        return '%s (± 1σ%s)' % (name, med)

    def extent(f):
        cur.append((float(np.nanmin(f[:, 3])), float(np.nanmax(f[:, 3]))))
        band.append((float(np.nanmin(f[:, 3] - f[:, 4])), float(np.nanmax(f[:, 3] + f[:, 4]))))
    if s is not None and len(s):
        if not nothing:
            top.fill_between(s[:, 0], s[:, 3] - s[:, 4], s[:, 3] + s[:, 4], color=COLOURS['sum'], alpha=0.25, lw=0)
            extent(s)
        top.plot(s[:, 0], s[:, 3], '-', lw=0.9, color=COLOURS['sum'], label=tag('window sum', s))
    for bg in backgrounds:
        f = c['fits'].get(bg)
        if f is None or not len(f):
            continue
        col = COLOURS.get(bg, '#444444')
        if not nothing:
            top.fill_between(f[:, 0], f[:, 3] - f[:, 4], f[:, 3] + f[:, 4], color=col, alpha=0.3, lw=0)
            extent(f)
        top.plot(f[:, 0], f[:, 3], '-', lw=0.9, color=col,
                 label=tag('fit, %s background%s' % (bg, ' (default)' if bg == 'quadratic' else ''), f))
        r = over_sum(f, s)
        if len(r):
            bot.fill_between(r[:, 0], r[:, 1] - r[:, 2], r[:, 1] + r[:, 2], color=col, alpha=0.3, lw=0)
            bot.plot(r[:, 0], r[:, 1], '-', lw=0.8, color=col, label='%s / sum (± 1σ)' % bg)
    for ax in (top, bot):
        ax.axvline(c['edge'] * 1000.0, color='#888888', lw=0.7, ls=':',
                   label='edge' if ax is top else None)
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.2, lw=0.5)
    # the notes go into the legend as red lines, so they can never sit on it or on the data
    words = ['CAUTION: ' + _short_caution(w) for w in c.get('caution', [])]
    for key in ['sum'] + list(backgrounds):
        for w in c['words'].get(key, []):
            t = _short(w)
            if t and t not in words:
                words.append(t)
    words = words[:4]
    handles, labels = top.get_legend_handles_labels()
    handles += [Line2D([], [], color='none') for _ in words]
    # room above the curves for the legend: about 6.2 % of the axis per line, plus its frame
    room = min(0.062 * (len(labels) + len(words)) + 0.07, 0.6)
    if cur:
        # the limits hold the curves and their bands, but a band reaches at most 30 % of the curves' span past
        # them (a fallback fit's error can be several times its value): it then runs off the axis
        cmin, cmax = min(a for a, _ in cur), max(b for _, b in cur)
        span = max(cmax - cmin, abs(cmax), 1e-30)
        lo = max(min(a for a, _ in band), cmin - 0.3 * span)
        hi = min(max(b for _, b in band), cmax + 0.3 * span)
        lo -= 0.04 * (hi - lo)
        top.set_ylim(lo, lo + (hi - lo) / (1.0 - room))
    leg = top.legend(handles, labels + words, fontsize=6.8, loc='upper right', framealpha=0.9)
    for t in leg.get_texts()[len(labels):]:
        t.set_color('firebrick')
    # the ratio's limits from its points above the edge, so the noisy pre-edge does not set them,
    # and the top 30 % of the axis left for its one-line legend
    vals = np.concatenate([over_sum(c['fits'][bg], s)[:, 1] for bg in backgrounds if c['fits'].get(bg) is not None]
                          or [np.zeros(0)])
    es = np.concatenate([over_sum(c['fits'][bg], s)[:, 0] for bg in backgrounds if c['fits'].get(bg) is not None]
                        or [np.zeros(0)])
    above = vals[es > c['edge'] * 1000 + 20] if len(vals) else vals
    if len(above) >= 3:
        lo, hi = np.percentile(above, [1, 99])
        pad = 0.25 * (hi - lo) + 0.02
        lo, hi = min(lo - pad, -0.05), hi + pad
        bot.set_ylim(lo, lo + (hi - lo) / 0.7)
    elif len(vals):
        lo, hi = bot.get_ylim()
        bot.set_ylim(lo, lo + (hi - lo) / 0.7)
    plt = sys.modules['matplotlib.pyplot']
    plt.setp(top.get_xticklabels(), visible=False)
    top.set_ylabel(r'$I_F/I_0$' + '\n(line counts per monitor count)', fontsize=8.5)
    bot.set_ylabel('fit / sum', fontsize=8.5)
    bot.set_xlabel('incident energy (eV)', fontsize=8.5)
    if nothing:
        top.set_ylim(-1.0, -1.0 + 2.0 / (1.0 - room))
        top.text(0.5, 0.15, 'no count in the box at any of its %d points: nothing to draw\n'
                 '(one count\'s error, through absorber %s, is %.2g on this scale)'
                 % (len(s), c.get('absorber'), float(np.max(s[:, 4]))),
                 transform=top.transAxes, ha='center', va='center', fontsize=8, color='firebrick')
    if bot.get_legend_handles_labels()[0]:
        bot.legend(fontsize=6.8, loc='upper right', framealpha=0.9, ncol=len(backgrounds))
    else:
        bot.text(0.5, 0.5, 'no fit / sum: the window sum is 0' if nothing else 'no fit / sum',
                 transform=bot.transAxes, ha='center', va='center', fontsize=7.5, color='#666666')


def summary_lines(name, results, backgrounds):
    done = [(rows, c) for rows, c in results if c is not None]
    lines = ['%s: every energy scan, fitted' % name, '',
             'ENERGY SCANS  %d   (no edge found: %d)' % (len(results), len(results) - len(done))]
    fam = {}
    for _, c in done:
        fam[c['family']] = fam.get(c['family'], 0) + 1
    lines.append('EDGES  ' + ', '.join('%s x%d' % kv for kv in sorted(fam.items())))
    allrows = [r for rows, _ in results for r in rows]
    for bg in ['window sum'] + list(backgrounds):
        mine = [r for r in allrows if r.get('background') == bg]
        lines += ['', ('THE WINDOW SUM (lss_core.exafs.exafs)' if bg == 'window sum' else
                       'FIT LINES, %s BACKGROUND, THE LINE NAMED (lss_core.exafs.fitted)' % bg.upper())]
        lines.append('  failed: %d %s' % (sum(r['status'] == 'failed' for r in mine),
                                          [r['scan'] for r in mine if r['status'] == 'failed'] or ''))
        if bg != 'window sum':
            lines.append('  on the fallback (the detector\'s width, flagged): %d %s'
                         % (sum(r['status'] == 'fallback' for r in mine),
                            [r['scan'] for r in mine if r['status'] == 'fallback'] or ''))
        slow = [r['scan'] for r in mine if 'counts/s left out' in (r.get('notes') or '')]
        empty = [r['scan'] for r in mine if 'no count in the window' in (r.get('notes') or '')]
        lines.append('  points with the monitor below 2000 counts/s left out, in %d scans %s' % (len(slow), slow or ''))
        if bg != 'window sum':
            lines.append('  points with no count in the box set to 0 (one count\'s error), in %d scans %s'
                         % (len(empty), empty or ''))
    cau = [c['scan'] for _, c in done if c.get('caution')]
    lines += ['', 'CAUTION, another line in the box (the sum\'s line over 30 eV off or over 0.22 keV wide; the fit',
              '  below the edge over 10 %% of above; or the fit above the window sum): %d scans %s' % (len(cau), cau or '')]
    if len(backgrounds) >= 2:
        q, l = backgrounds[0], backgrounds[-1]
        v = []
        for rows, c in done:
            if c.get('caution') or any(r.get('status') == 'fallback' for r in rows):
                continue
            a, b = c['fits'].get(q), c['fits'].get(l)
            if a is None or b is None or len(a) < 40 or len(a) != len(b):
                continue
            with np.errstate(divide='ignore', invalid='ignore'):
                rr = a[-20:, 3] / b[-20:, 3]
            rr = rr[np.isfinite(rr)]
            if len(rr):
                v.append(float(np.median(rr)))
        if v:
            lines += ['', '%s / %s BACKGROUND, the last 20 points of each full scan (no fallback, no caution):'
                      % (q.upper(), l.upper()),
                      '  %d scans: median %.3f, range %.3f to %.3f' % (len(v), np.median(v), min(v), max(v))]
    lines += ['', 'SCALE  I_F / I_0: the line area (or the window sum) x real/live time x the absorber factor at each',
              "  point's energy, over the monitor at the reference gain. The window sum keeps the background under",
              '  the line and the fits take it out, so fit / sum is near 0 below the edge. Bands: ± 1σ, the counting',
              "  error and the monitor's term; the fit's own error for the fits."]
    return lines


def pages(out, name, results, backgrounds):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'axes.titlesize': 9.5, 'axes.labelsize': 8.5,
                         'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42})
    done = [(rows, c) for rows, c in results if c is not None]
    path = os.path.join(out, 'exafs_pages.pdf')
    with PdfPages(path) as pdf:
        fig = plt.figure(figsize=(11, 8.5))
        fig.text(0.06, 0.94, '\n'.join(summary_lines(name, results, backgrounds)), va='top', ha='left',
                 family='DejaVu Sans Mono', fontsize=8.5)
        fig.savefig(os.path.join(out, 'exafs_page_00_summary.png'), dpi=110)
        pdf.savefig(fig)
        plt.close(fig)
        n = len(done)
        npages = (n + PER_PAGE - 1) // PER_PAGE
        for k in range(0, n, PER_PAGE):
            chunk = done[k:k + PER_PAGE]
            fig = plt.figure(figsize=(11, 8.5))
            outer = fig.add_gridspec(2, 2, hspace=0.3, wspace=0.22, left=0.075, right=0.985, top=0.9, bottom=0.07)
            for i, (rows, c) in enumerate(chunk):
                panel(fig, outer[i // 2, i % 2], c, rows, backgrounds)
            fig.suptitle('%s  —  scans %d to %d  (page %d of %d)' % (name, chunk[0][1]['scan'], chunk[-1][1]['scan'],
                                                                   k // PER_PAGE + 1, npages),
                         fontsize=11, x=0.075, ha='left', y=0.975)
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
    for line in summary_lines(os.path.basename(spec), results, backgrounds):     # the console may be cp1252
        print(line.replace('±', '+-').replace('σ', 'sigma').encode('ascii', 'replace').decode('ascii'))
    if not a.no_pages:
        print(pages(out, os.path.basename(spec), results, backgrounds))
    return results


if __name__ == '__main__':
    main()
