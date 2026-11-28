"""Interleaved GID/MCA runs: their shape, the MCA blocks' #D, and their dynamics (hand-off 11, F115).

A **private tool**. The owner (2026-11-28): the example run's details stay
private **in any form**, so nothing this writes about a private file is
published or committed, not even its summaries. The data sessions may use
it on the owner's PC to look at a run as the Dynamics tab (#206,
``lss_core.dynamics``) would read it. On public data (``--synthetic``, NX)
it is the check that the runner works. It finds the runs where GID scans
(Pilatus frames at Det_Th above 2°) and MCA scans alternate.

    python tests/tools/dynamics_survey.py --spec FILE... --out sample_data/private/dynamics_run
    python tests/tools/dynamics_survey.py --spec FILE --runs 40-79 --out ...      # a run given by hand
    python tests/tools/dynamics_survey.py --spec FILE... --line auto --out ...     # also each run's dynamics
    python tests/tools/dynamics_survey.py --synthetic --out DIR                    # the public check

Writes into ``--out``, every file **private** when the SPEC files are:

- ``runs.csv``: one row per run, labelled D01, D02, ..., with its shape:
  scans of each kind, frames and spectra per scan, count and real times,
  gaps, Det_Th's spread, MCA elements and channels, the time format, the
  share of MCA blocks with #D and #Energy, and the commands' first word.
- ``timing.csv``: when an MCA block's #D is written. The first block's #D
  after its scan's #D is about one real time when #D marks the end of
  counting (the owner, 2026-11-28: it does) and about 0 when it marks the
  start. The gap from the last block's #D to the next scan's #D gives a
  second view.
- ``dynamics.csv`` (with ``--line``): per run and quantity, relative changes
  over the run with their σ, the median relative error, the rank correlation
  with time, frames fitted, the median frame χ²/dof, and the GID area's
  correlation with the fluorescence line.
- ``runs_key.csv``: label → SPEC file, first and last scan, the line energy
  used, and any error.
- ``figures/`` (with ``--figures``): each run's panels as the tab draws them.

With private files, ``--out`` must be under ``sample_data/private/`` or
outside the repository. Only ``--synthetic`` and the NX school file may
write elsewhere.
"""
import argparse
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (ROOT, os.path.join(ROOT, 'tests')):
    if p not in sys.path:
        sys.path.insert(0, p)

from lss_core import dynamics, timing                 # noqa: E402
from lss_core.experiment import Experiment            # noqa: E402

MIN_PAIRS = 3          # a run alternates GID → MCA at least this often
END, START = (0.6, 2.5), 0.3     # #D verdicts: first block's offset in real times


def _kinds(exp, scans):
    gid, mca, _ = dynamics.classify(exp, scans)
    g, m = set(gid), set(mca)
    return {n: ('G' if n in g else 'M' if n in m else 'O') for n in scans}


def find_runs(exp, min_pairs=MIN_PAIRS, max_other=0, scans=None):
    """Runs of consecutive scans (by number) of GID and MCA kind, with at most
    ``max_other`` other scans inside, holding at least ``min_pairs`` GID → MCA
    alternations: a list of scan lists."""
    nums = sorted(exp.scans if scans is None else scans)
    kinds = _kinds(exp, nums)
    runs, cur, other = [], [], 0

    def close():
        r = list(cur)
        while r and kinds[r[-1]] == 'O':
            r.pop()
        pairs = sum(1 for a, b in zip(r, r[1:]) if kinds[a] == 'G' and kinds[b] == 'M')
        if pairs >= min_pairs:
            runs.append(r)

    for n in nums:
        k = kinds[n]
        if k in 'GM':
            cur.append(n)
            other = 0
        elif cur and other < max_other:
            cur.append(n)
            other += 1
        else:
            if cur:
                close()
            cur, other = [], 0
    if cur:
        close()
    return runs


def _stats(v):
    v = np.asarray([x for x in v if x is not None and np.isfinite(x)], float)
    if not v.size:
        return '', '', ''
    return '%g' % v.min(), '%g' % np.median(v), '%g' % v.max()


def _verb(command):
    return (command or '').split()[0] if command else ''


def shape(exp, run):
    """The run's shape (module docstring), as a dict."""
    kinds = _kinds(exp, run)
    gid = [n for n in run if kinds[n] == 'G']
    mca = [n for n in run if kinds[n] == 'M']
    frames = {f: 0 for f in gid}
    for fr in exp.frames(gid) if gid else []:
        frames[fr.scan] += 1
    expected = {n: len(exp.scans[n].columns.get('Seconds', [])) for n in gid}
    sp = exp.spectra(mca) if mca else []
    per = {n: [] for n in mca}
    for scan, num, data, par in sp:
        per[scan].append((data, par))
    dth = [dynamics._dth(exp.scans[n]) for n in gid]
    secs = [float(s) for n in gid for s in exp.scans[n].columns.get('Seconds', [])]
    reals = [float(p.get('Time', [0, 0])[1]) for items in per.values() for _, p in items if len(p.get('Time', [])) > 1]
    elements = sorted({len(p.get('Channels', [])) or 1 for items in per.values() for _, p in items})
    channels = sorted({len(d.get('Vortex', [])) for items in per.values() for d, _ in items})
    blocks = [p for items in per.values() for _, p in items]
    # exposures in time order, for the gaps
    spans, notes = [], []
    for n in gid:
        try:
            idx = list(range(expected[n]))
            st, mid, _ = dynamics.gid_times(exp, n, idx)
            sec = np.asarray(exp.scans[n].columns['Seconds'], float)
            spans.append(('G', float(st[0]), float(st[-1] + sec[-1])))
        except (ValueError, KeyError, IndexError) as e:
            notes.append(str(e))
    for n in mca:
        try:
            st, mid, _ = dynamics.mca_times(exp, n, [p for _, p in per[n]])
            r = [float(p.get('Time', [0, 0])[1]) for _, p in per[n]]
            spans.append(('M', float(st[0]), float(st[-1] + r[-1])))
        except (ValueError, KeyError, IndexError) as e:
            notes.append(str(e))
    spans.sort(key=lambda s: s[1])
    g2m = [b[1] - a[2] for a, b in zip(spans, spans[1:]) if a[0] == 'G' and b[0] == 'M']
    m2g = [b[1] - a[2] for a, b in zip(spans, spans[1:]) if a[0] == 'M' and b[0] == 'G']
    out = dict(gid_scans=len(gid), mca_scans=len(mca), other_scans=len(run) - len(gid) - len(mca),
               pairs=sum(1 for a, b in zip(run, run[1:]) if kinds[a] == 'G' and kinds[b] == 'M'),
               frames_missing=sum(max(expected[n] - frames[n], 0) for n in gid),
               time_format=','.join(sorted({timing.time_format(exp.scans[n].columns) for n in gid})) or '',
               dth_spread_deg='%.4g' % (max(dth) - min(dth)) if dth else '',
               elements=','.join(map(str, elements)), channels=','.join(map(str, channels)),
               block_dates='%.3g' % (np.mean([bool(p.get('Date')) for p in blocks]) if blocks else 0.0),
               block_energy='%.3g' % (np.mean(['Energy' in p for p in blocks]) if blocks else 0.0),
               gid_commands=','.join(sorted({_verb(exp.scans[n].command) for n in gid})),
               mca_commands=','.join(sorted({_verb(exp.scans[n].command) for n in mca})),
               duration_min='%.4g' % ((spans[-1][2] - spans[0][1]) / 60.0) if spans else '',
               notes='; '.join(notes))
    for name, v in (('frames_per_gid', [frames[n] for n in gid]), ('spectra_per_mca', [len(per[n]) for n in mca]),
                    ('gid_count_s', secs), ('mca_real_s', reals), ('gap_gid_to_mca_s', g2m),
                    ('gap_mca_to_gid_s', m2g)):
        out[name + '_min'], out[name + '_median'], out[name + '_max'] = _stats(v)
    return out


def block_timing(exp, run):
    """The #D question for one run (module docstring): per MCA scan, the first
    block's #D after the scan's #D and the next scan's #D after the last
    block's, each in real times; their medians and a verdict."""
    kinds = _kinds(exp, run)
    mca = [n for n in run if kinds[n] == 'M']
    first, after, real_all = [], [], []
    nums = sorted(exp.scans)
    sp = exp.spectra(mca) if mca else []
    per = {n: [] for n in mca}
    for scan, num, data, par in sp:
        per[scan].append(par)
    for n in mca:
        pars = per[n]
        if not pars or not all(p.get('Date') for p in pars):
            continue
        off = dynamics._offset(exp, n) or 0.0
        d = exp.scans[n].parameters.get('Date')
        if not d:
            continue
        t_scan = timing.parse_date(d) - off
        blocks = [timing.parse_date(p['Date']) - off for p in pars]
        r = [float(p.get('Time', [0, 0])[1]) for p in pars]
        if not r[0] > 0:
            continue
        real_all += r
        first.append((blocks[0] - t_scan) / r[0])
        later = [m for m in nums if m > n]
        if later and exp.scans[later[0]].parameters.get('Date'):
            t_next = timing.parse_date(exp.scans[later[0]].parameters['Date']) - (dynamics._offset(exp, later[0]) or 0.0)
            after.append((t_next - blocks[-1]) / r[-1])
    med = float(np.median(first)) if first else float('nan')
    verdict = ('no #D in the blocks' if not first else 'end' if END[0] <= med <= END[1]
               else 'start' if med < START else 'unclear')
    return dict(mca_scans_read=len(first), real_s_median='%g' % np.median(real_all) if real_all else '',
                first_block_after_scan_in_real='%.3g' % med if first else '',
                first_block_after_scan_in_real_min='%.3g' % min(first) if first else '',
                first_block_after_scan_in_real_max='%.3g' % max(first) if first else '',
                next_scan_after_last_block_in_real='%.3g' % float(np.median(after)) if after else '',
                verdict=verdict)


def auto_line(exp, mca, channels=None):
    """The run's strongest line (keV), as the Dynamics tab finds it (``dynamics.strongest_line``)."""
    return dynamics.strongest_line(exp, mca, channels)


def _change(t, v, e, k=3):
    """(relative change, σ): the mean of the last k points over the mean of
    the first k, less 1, with σ from the points' errors."""
    ok = np.isfinite(v) & np.isfinite(e)
    t, v, e = np.asarray(t)[ok], np.asarray(v)[ok], np.asarray(e)[ok]
    if v.size < 2 * k:
        k = max(v.size // 2, 1)
    if v.size < 2:
        return float('nan'), float('nan')
    a, b = v[:k].mean(), v[-k:].mean()
    sa, sb = np.sqrt(np.sum(e[:k] ** 2)) / k, np.sqrt(np.sum(e[-k:] ** 2)) / k
    r = b / a
    return float(r - 1.0), float(abs(r) * np.hypot(sa / a, sb / b))


def _rank_r(t, v):
    ok = np.isfinite(v)
    if np.sum(ok) < 3:
        return float('nan')
    from scipy.stats import spearmanr
    return float(spearmanr(np.asarray(t)[ok], np.asarray(v)[ok])[0])


def summary(res):
    """Rows of one run's dynamics (module docstring)."""
    rows = []

    def add(quantity, peak, t, v, e, extra=None):
        ch, cs = _change(t, v, e)
        with np.errstate(all='ignore'):
            rel = np.abs(np.asarray(e) / np.asarray(v))
        r = dict(quantity=quantity, peak=peak, n=int(np.sum(np.isfinite(v))), change=ch, change_sigma=cs,
                 median_rel_err=float(np.nanmedian(rel)) if np.any(np.isfinite(rel)) else float('nan'),
                 rank_r_time=_rank_r(t, v))
        r.update(extra or {})
        rows.append(r)
    for k, tr in enumerate(res.tracks):
        for q in dynamics.QUANTITIES:
            v, e = tr.value(q)
            add(q, k + 1, res.t_gid, v, e, dict(frames_fitted=float(np.mean(np.isfinite(v)))))
    if res.line is not None and len(res.spectra):
        add('line', '', res.t_mca, res.line[0], res.line[1])
        add('line_xeray', '', res.t_mca, res.line_xeray[0], res.line_xeray[1])
        if res.tracks:
            a = res.tracks[0].area
            ok = np.isfinite(a)
            if np.sum(ok) >= 3 and len(res.t_mca) >= 3:
                ai = np.interp(res.t_mca, np.asarray(res.t_gid)[ok], a[ok])
                inside = (res.t_mca >= np.asarray(res.t_gid)[ok][0]) & (res.t_mca <= np.asarray(res.t_gid)[ok][-1])
                if np.sum(inside) >= 3:
                    rows.append(dict(quantity='area_vs_line_r', peak=1, n=int(np.sum(inside)),
                                     change=float(np.corrcoef(ai[inside], res.line[0][inside])[0, 1])))
    chi = [f.chi2_dof for f in res.fits if f is not None and f.ok and np.isfinite(f.chi2_dof)]
    if chi:
        rows.append(dict(quantity='frame_chi2_dof_median', peak='', n=len(chi), change=float(np.median(chi))))
    return rows


def _figure(res, path):
    """The tab's panels for one run (frame-by-frame curves)."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    n = 2 + len(dynamics.QUANTITIES) // 2 + (1 if res.line is not None else 0)
    fig, ax = plt.subplots(n, 1, figsize=(8, 2.2 * n), constrained_layout=True)
    for k in res.spread(5):
        p = res.profiles[k]
        ax[0].plot(p[:, 0], p[:, 1], label='%.1f min' % res.t_gid[k])
    ax[0].legend(fontsize=7)
    if res.profiles:
        x = res.profiles[0][:, 0]
        Y = np.array([np.interp(x, p[:, 0], p[:, 1]) for p in res.profiles])
        ax[1].pcolormesh(res.t_gid, x, Y.T, shading='nearest')
    for j, pair in enumerate((('area', 'height'), ('centre', 'd'), ('fwhm', 'coherence'))):
        a = ax[2 + j]
        for tr in res.tracks:
            v, e = tr.value(pair[0])
            a.errorbar(res.t_gid, v, e, fmt='o-', ms=3)
        a.set_ylabel(pair[0])
    if res.line is not None:
        ax[-1].errorbar(res.t_mca, res.line[0], res.line[1], fmt='s-', ms=3)
        ax[-1].set_ylabel('line')
    ax[-1].set_xlabel('minutes')
    fig.savefig(path, dpi=110)
    plt.close(fig)


def _write(path, rows, head=None):
    head = head or (list(rows[0]) if rows else [])
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=head, extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow({k: ('%.6g' % v if isinstance(v, float) else v) for k, v in r.items()})


def survey(out, specs, runs_by_hand=None, line=None, min_pairs=MIN_PAIRS, max_other=0, figures=False):
    """Write the tables (module docstring) for the SPEC files ``specs``;
    ``runs_by_hand``: 'first-last' (one file only); ``line``: None, 'auto' or
    keV. Returns (runs rows, timing rows, dynamics rows, key rows)."""
    os.makedirs(out, exist_ok=True)
    runs_rows, timing_rows, dyn_rows, key = [], [], [], []
    label_n = 0
    for spec in specs:
        try:
            exp = Experiment(spec)
        except Exception as e:                      # a file the reader cannot open is a key row, not a silence
            key.append(dict(label='', file=spec, first_scan='', last_scan='', line_kev='', error=repr(e)))
            continue
        if runs_by_hand:
            a, b = (int(x) for x in runs_by_hand.split('-'))
            runs = [[n for n in sorted(exp.scans) if a <= n <= b]]
        else:
            runs = find_runs(exp, min_pairs, max_other)
        for run in runs:
            label_n += 1
            label = 'D%02d' % label_n
            k = dict(label=label, file=os.path.abspath(spec), first_scan=run[0], last_scan=run[-1], line_kev='',
                     error='')
            try:
                r = dict(run=label)
                r.update(shape(exp, run))
                runs_rows.append(r)
                t = dict(run=label)
                t.update(block_timing(exp, run))
                timing_rows.append(t)
                if line is not None:
                    gid, mca, _ = dynamics.classify(exp, run)
                    e = auto_line(exp, mca) if line == 'auto' else float(line)
                    k['line_kev'] = '' if e is None else '%.4g' % e
                    opts = dynamics.line_options(e) if e is not None else None
                    res = dynamics.run(exp, run, mca_options=opts)
                    for d in summary(res):
                        d = dict(d)
                        d['run'] = label
                        dyn_rows.append(d)
                    if figures:
                        os.makedirs(os.path.join(out, 'figures'), exist_ok=True)
                        _figure(res, os.path.join(out, 'figures', '%s.png' % label))
            except Exception as e:
                k['error'] = repr(e)
                if runs_rows and runs_rows[-1].get('run') == label:
                    runs_rows[-1]['notes'] = 'failed (the key has the error)'
                else:
                    runs_rows.append(dict(run=label, notes='failed (the key has the error)'))
            key.append(k)
    shape_head = ['run', 'gid_scans', 'mca_scans', 'other_scans', 'pairs']
    for name in ('frames_per_gid', 'spectra_per_mca', 'gid_count_s', 'mca_real_s', 'gap_gid_to_mca_s',
                 'gap_mca_to_gid_s'):
        shape_head += [name + '_min', name + '_median', name + '_max']
    shape_head += ['frames_missing', 'time_format', 'dth_spread_deg', 'elements', 'channels', 'block_dates',
                   'block_energy', 'gid_commands', 'mca_commands', 'duration_min', 'notes']
    _write(os.path.join(out, 'runs.csv'), runs_rows, shape_head)
    _write(os.path.join(out, 'timing.csv'), timing_rows,
           ['run', 'mca_scans_read', 'real_s_median', 'first_block_after_scan_in_real',
            'first_block_after_scan_in_real_min', 'first_block_after_scan_in_real_max',
            'next_scan_after_last_block_in_real', 'verdict'])
    if line is not None:
        _write(os.path.join(out, 'dynamics.csv'), dyn_rows,
               ['run', 'quantity', 'peak', 'n', 'change', 'change_sigma', 'median_rel_err', 'rank_r_time',
                'frames_fitted'])
    _write(os.path.join(out, 'runs_key.csv'), key, ['label', 'file', 'first_scan', 'last_scan', 'line_kev', 'error'])
    return runs_rows, timing_rows, dyn_rows, key


def guard(out, specs, synthetic=False):
    """Refuse an --out inside the repository (but sample_data/private/) for private files."""
    out = os.path.abspath(out)
    public = synthetic or all(os.path.abspath(s).startswith(os.path.join(ROOT, 'sample_data', 'NX_school'))
                              for s in specs)
    if out.startswith(ROOT + os.sep) and not public and not out.startswith(os.path.join(ROOT, 'sample_data',
                                                                                          'private')):
        sys.exit('private data: --out must be under sample_data/private/ or outside the repository')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--spec', nargs='+', default=[], help='SPEC files to search for interleaved runs')
    ap.add_argument('--runs', default=None, help='first-last: one run given by hand (one file only)')
    ap.add_argument('--line', default=None, help="also each run's dynamics, the line at this energy (keV) or 'auto'")
    ap.add_argument('--min-pairs', type=int, default=MIN_PAIRS, help='GID → MCA alternations a run needs '
                    '(default %d)' % MIN_PAIRS)
    ap.add_argument('--max-other', type=int, default=0, help='other scans allowed inside a run (default 0)')
    ap.add_argument('--figures', action='store_true', help="each run's panels in --out/figures")
    ap.add_argument('--synthetic', action='store_true', help='survey the synthetic run (tests/synthetic/dynamics.py) '
                    'written into --out/synthetic_run: the public check')
    a = ap.parse_args(argv)
    specs = list(a.spec)
    if a.synthetic:
        from synthetic import dynamics as sd
        spec, _ = sd.make_run(os.path.join(a.out, 'synthetic_run'))
        specs.append(spec)
    if not specs:
        ap.error('give --spec FILE... or --synthetic')
    if a.runs and len(specs) != 1:
        ap.error('--runs needs exactly one file')
    guard(a.out, specs, a.synthetic and not a.spec)
    runs, timing_rows, dyn, key = survey(a.out, specs, a.runs, a.line, a.min_pairs, a.max_other, a.figures)
    print('%d run(s) found; tables in %s (private when the SPEC files are: nothing is published, owner '
          '2026-11-28)' % (len(runs), a.out))
    for t in timing_rows:
        print('%s: MCA #D %s' % (t['run'], t['verdict']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
