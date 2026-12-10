"""The MCA elements fitted one by one at every point of a scan, after their sum (#570), beside Fit lines on the sum.

    python tests/tools/fit_elements_scan.py --out OUT [--spec SPEC [--scan N] [--window LO,HI]]
        [--background own|scale|held] [--pull 15,15 | --no-pull] [--channels 1,2,3]

The owner, 2026-12-10: "fit the sum as best as we can (don't hold parameters fixed, such as location), then use
that as a seed to fit the elements, but also don't hold the elements fixed". At every point of the scan:

- **Fit lines** on the sum: the window's fit (``FluorescenceResult.fit_lines``, as ``lss_core.exafs.fitted`` calls
  it: Poisson, the width auto, Si escapes stripped, the beam energy the first point's), its shape (centre and
  width) held across the series;
- **the elements** (``FluorescenceResult.fit_elements``): the sum fitted with nothing held, then each element's
  line alone, started from the sum's and nothing held, the areas added. ``--background``: each element its own
  straight background (own, the default), the sum's times a free scale, or the sum's held (its error carried);
  ``--pull``: the soft pull on the centre and the FWHM, eV (15,15 by default), which keeps a weak line from running
  off; ``--no-pull``: none. Each element is weighted by its counted events, from the Xspress3's dead-time factors in
  the file's ``#@DCT`` lines; ``--no-dead-time``: every factor taken as 1.

Without ``--spec``: a synthetic 7-element scan with a known truth (``tests/synthetic/elements_scan.py``) is written
into OUT and fitted, its truth in the table beside. With ``--spec`` (the reader's open file) and ``--scan``: that
scan, in the window LO,HI keV (default: an escan's edge line +- 0.275 keV, ``lss_core.exafs.edge_line``); without
``--scan``: every escan of the file, each into ``scan_<n>/``, and ``summary.csv`` (each scan's median differences,
or why it was not fitted). Points whose spectra are not finite (no monitor) are left out and counted.

Written to OUT: ``elements.csv`` (one row per point: both areas and errors, their difference in errors, the sum's
free fit, each element's area, centre, FWHM and flags) and ``elements.png`` (both areas along the scan, their
difference, each element's centre against the sum's, the FWHMs). Run it on private data only into a folder outside
the repository: the figure shows the scan.
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HALF_KEV = 0.275


def _finite(flu):
    keep = [k for k, s in enumerate(flu.spectra) if np.all(np.isfinite(np.asarray(s, float)))]
    if len(keep) < len(flu.spectra):
        flu.select(keep)
    return keep


def run(spec, scan, window, background='own', pull=(15.0, 15.0), channels=None, truth=None, dead_time=True):
    """Both fits on one scan: (table rows, curves for the figure, words)."""
    from lss_core.experiment import Experiment
    from lss_core.fitcore import peaks
    exp = Experiment(spec)
    flu = exp.fluorescence([scan], window=window, channels=channels, elements=True)
    if flu.elements is None:
        raise SystemExit('scan %d: a single-element file (or one element chosen): nothing to fit per element' % scan)
    n0 = len(flu.spectra)
    keep = _finite(flu)
    o = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, x_range=tuple(window))
    t0 = time.time()
    flu.fit_lines(o, poisson=True, detector_width=None, noise_kev=0.12, strip_escapes=True, noise_set=False,
                  beam_kev=float(flu.rows[0][2]) if flu.rows else None)
    fl_rows, t_lines = [list(r) for r in flu.rows], time.time() - t0
    fallback = (flu.lines or {}).get('fallback') or ''
    t0 = time.time()
    fit = flu.fit_elements(o, background=background, prior_kev=None if pull is None else
                           (pull[0] / 1000.0, pull[1] / 1000.0), dt_factors='file' if dead_time else None)
    t_el = time.time() - t0
    step = float(np.median(np.abs(np.diff(np.asarray(flu.spectra[0], float)[:, 0]))))
    nums = flu.elements['numbers']
    rows = []
    for k, (r0, r1) in enumerate(zip(fl_rows, flu.rows)):
        t = fit.total[k].peaks[0]
        row = dict(point=r0[0], qz=r0[1], energy_keV=r0[2], fit_lines=r0[3], fit_lines_err=r0[4],
                   elements=r1[3], elements_err=r1[4],
                   diff_in_errors=(r1[3] - r0[3]) / r1[4] if r1[4] > 0 else float('nan'),
                   sum_free=t.area / step, sum_free_err=t.area_err / step, sum_centre_keV=t.centre,
                   sum_fwhm_keV=t.fwhm, sum_flags='; '.join(fit.point_flags[k]))
        for e, num in enumerate(nums):
            p = fit.each[e][k].peaks[0]
            row.update({'e%d' % num: p.area / step, 'e%d_err' % num: p.area_err / step,
                        'e%d_centre_keV' % num: p.centre, 'e%d_fwhm_keV' % num: p.fwhm,
                        'e%d_flags' % num: '; '.join(fit.flags[e][k])})
        if truth is not None:
            j = keep[k]
            row['truth'] = float(truth['area'][:, j].sum() / truth['monitor'][j])
        rows.append(row)
    words = ['%d points%s; Fit lines %.1f s, the elements %.1f s' % (
        len(rows), '' if len(rows) == n0 else ' (%d with no finite spectrum left out)' % (n0 - len(rows)),
        t_lines, t_el), 'the elements: ' + fit.method + '; dead time: ' + (
        flu.elements.get('dt_source') or 'none' if dead_time else 'not used (--no-dead-time)')]
    if fallback:
        words.append('Fit lines: fallback: ' + fallback)
    if fit.notes:
        words.append(fit.notes)
    escan = exp.scans[scan].command.split()[:1] == ['escan']
    return rows, dict(nums=nums, escan=escan, scan=scan), words


def figure(rows, curves, words, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    x = np.array([r['energy_keV' if curves['escan'] else 'qz'] for r in rows], float)
    xl = 'beam energy (keV)' if curves['escan'] else 'Qz (1/Å)'
    order = np.argsort(x, kind='stable')
    x = x[order]
    col = lambda key: np.array([rows[i][key] for i in order], float)       # noqa: E731
    fig, ax = plt.subplots(4, 1, figsize=(9, 12), sharex=True)
    fig.subplots_adjust(top=0.89, bottom=0.06, left=0.11, right=0.97, hspace=0.12)
    fig.suptitle('Scan %d: the elements fitted one by one, beside Fit lines on the sum' % curves['scan'],
                 y=0.985, fontsize=12)
    fig.text(0.5, 0.955, 'Fit lines: the window\'s fit of the sum, its shape held over the scan.  Elements: each '
             'element\'s line fitted alone, nothing held, the areas added.', ha='center', fontsize=8.5)
    import textwrap
    for i, s in enumerate(words[:1] + textwrap.wrap(words[1], 150)[:2]):
        fig.text(0.5, 0.94 - 0.014 * i, s, ha='center', fontsize=8)
    a = ax[0]
    a.errorbar(x, col('fit_lines'), col('fit_lines_err'), fmt='o', ms=3, color='#1f5fa8', label='Fit lines (sum)')
    a.errorbar(x, col('elements'), col('elements_err'), fmt='s', ms=3, mfc='none', color='#d95f02',
               label='elements, added')
    if 'truth' in rows[0]:
        a.plot(x, col('truth'), '-', color='k', lw=1, label='truth (synthetic)')
    a.set_ylabel('line area (counts / monitor)')
    a.legend(fontsize=8, loc='best')
    d = col('diff_in_errors')
    d2 = (col('elements') - col('sum_free')) / col('elements_err')
    ax[1].plot(x, d, 'o', ms=3, color='#7b3294', label='elements - Fit lines')
    ax[1].plot(x, d2, '.', ms=4, color='0.45', label='elements - the sum fitted free')
    ax[1].axhline(0, color='k', lw=0.6)
    ax[1].set_ylabel('difference\n/ elements\' error')
    ax[1].legend(fontsize=8, loc='best')
    ax[1].set_title('elements - Fit lines: median %+.2f, the middle 90 %% %+.2f to %+.2f;   elements - the sum free: '
                    'median %+.2f' % (np.nanmedian(d), np.nanpercentile(d, 5), np.nanpercentile(d, 95),
                                      np.nanmedian(d2)), fontsize=9, loc='left')
    cmap = plt.get_cmap('viridis', len(curves['nums']))
    sc = col('sum_centre_keV')
    for e, num in enumerate(curves['nums']):
        ax[2].plot(x, 1000 * (col('e%d_centre_keV' % num) - sc), '.-', lw=0.6, ms=3, color=cmap(e),
                   label='element %d' % num)
        ax[3].plot(x, 1000 * col('e%d_fwhm_keV' % num), '.-', lw=0.6, ms=3, color=cmap(e))
    ax[3].plot(x, 1000 * col('sum_fwhm_keV'), 'k-', lw=1.2, label='the sum, free')
    ax[2].axhline(0, color='k', lw=0.6)
    ax[2].set_ylabel("element's centre - the sum's (eV)")
    ax[2].legend(fontsize=7, ncol=4, loc='best')
    ax[3].set_ylabel('FWHM (eV)')
    ax[3].legend(fontsize=8, loc='best')
    ax[3].set_xlabel(xl)
    for a in ax:
        a.grid(alpha=0.3)
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--out', required=True, help='output folder (outside the repository for private data)')
    ap.add_argument('--spec', default=None, help='the SPEC file (default: a synthetic 7-element scan)')
    ap.add_argument('--scan', type=int, default=None, help='the scan number (with --spec; default: every escan)')
    ap.add_argument('--window', default=None, help="the line's window LO,HI keV (default: an escan's edge line "
                                                    "+- 0.275 keV)")
    ap.add_argument('--background', default='own', choices=('own', 'scale', 'held'))
    ap.add_argument('--pull', default='15,15', help='the soft pull on the centre and the FWHM, eV')
    ap.add_argument('--no-pull', action='store_true', help='no pull: nothing held at all')
    ap.add_argument('--channels', default='', help='the elements to use, comma-separated (default: all)')
    ap.add_argument('--no-dead-time', action='store_true',
                    help="the elements' dead-time factors (#@DCT) not used as weights")
    a = ap.parse_args(argv)
    sys.path[:0] = [ROOT, os.path.join(ROOT, 'tests')]
    os.chdir(ROOT)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    pull = None if a.no_pull else tuple(float(v) for v in a.pull.split(','))
    channels = [int(c) for c in a.channels.split(',') if c.strip()] or None
    if a.spec is None:
        from synthetic import elements_scan
        spec, truth = elements_scan.write(os.path.join(out, 'synthetic'), n=16)
        return one(spec, 1, elements_scan.WINDOW, a, pull, channels, out, truth)
    from lss_core.experiment import Experiment
    spec = os.path.abspath(a.spec)
    window = tuple(float(v) for v in a.window.split(',')) if a.window else None
    if a.scan is not None:
        w = window or edge_window(Experiment(spec), a.scan)
        if w is None:
            ap.error('--window LO,HI: scan %d is not an escan near a K or L3 edge' % a.scan)
        return one(spec, a.scan, w, a, pull, channels, out)
    exp = Experiment(spec)
    scans = [n for n in sorted(exp.scans) if exp.scans[n].command.split()[:1] == ['escan']]
    if not scans:
        ap.error('--scan: the file holds no escan; name the scan to fit')
    summary = []
    for n in scans:
        w = window or edge_window(exp, n)
        row = dict(scan=n, window_lo_keV=w[0] if w else '', window_hi_keV=w[1] if w else '')
        if w is None:
            summary.append(dict(row, status="no K or L3 edge near the scan's energy: give --window"))
            continue
        try:
            rows = one(spec, n, w, a, pull, channels, os.path.join(out, 'scan_%d' % n))
            d = np.array([r['diff_in_errors'] for r in rows], float)
            d2 = np.array([(r['elements'] - r['sum_free']) / r['elements_err'] for r in rows], float)
            summary.append(dict(row, status='ok', points=len(rows), median_vs_fit_lines=round(float(np.nanmedian(d)), 3),
                                median_vs_sum_free=round(float(np.nanmedian(d2)), 3)))
        except Exception as e:                       # one scan's failure is recorded, the rest go on
            summary.append(dict(row, status='failed: %s: %s' % (type(e).__name__, e)))
    keys = ['scan', 'status', 'points', 'window_lo_keV', 'window_hi_keV', 'median_vs_fit_lines', 'median_vs_sum_free']
    with open(os.path.join(out, 'summary.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(summary)
    print(os.path.join(out, 'summary.csv'))
    return summary


def edge_window(exp, scan):
    """An escan's edge line +- HALF_KEV (lss_core.exafs.edge_line), or None."""
    from lss_core import exafs
    cmd = exp.scans[scan].command.split()
    try:
        found = exafs.edge_line(float(cmd[1])) if cmd[:1] == ['escan'] else None
    except (IndexError, ValueError):
        found = None
    return None if found is None else (found[2] - HALF_KEV, found[2] + HALF_KEV)


def one(spec, scan, window, a, pull, channels, out, truth=None):
    """One scan into ``out``: elements.csv and elements.png; returns the table's rows."""
    os.makedirs(out, exist_ok=True)
    rows, curves, words = run(spec, scan, window, a.background, pull, channels, truth, not a.no_dead_time)
    with open(os.path.join(out, 'elements.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    png = figure(rows, curves, words, os.path.join(out, 'elements.png'))
    d = np.array([r['diff_in_errors'] for r in rows], float)
    d2 = np.array([(r['elements'] - r['sum_free']) / r['elements_err'] for r in rows], float)
    for line in ['scan %d' % scan] + words + ['(elements - Fit lines) / error: median %+.2f' % np.nanmedian(d),
                                             '(elements - the sum fitted free) / error: median %+.2f' % np.nanmedian(d2),
                                             os.path.join(out, 'elements.csv'), png]:
        print(line.encode('ascii', 'replace').decode('ascii'))
    return rows


if __name__ == '__main__':
    main()
