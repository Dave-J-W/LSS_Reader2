"""Where the reader spends its time, case by case: the speed survey after #398 (#406).

    python tests/tools/speed_survey.py core [CASE ...] [--repeats 5] [--profile] [--top 15]
    python tests/tools/speed_survey.py window [--profile] [--top 15]
    python tests/tools/speed_survey.py --list

``core``: calls of lss_core on the public NX school file and on larger SPEC files built from its scans (parse
time only), each warmed once, then the median of ``--repeats``. ``window``: what a user waits for in the window
(start, open, select scans and frames, patch, GID map, burn test, timeline), each step timed from the action until
Qt has handled its events, on the offscreen platform. ``--profile`` runs each case once more under cProfile and
prints the own time by place and the top functions. Not a Tools-window item: a command-line helper. Nothing is
written beside the sample data: outputs, logs and preferences go to a temporary folder, removed at exit.
The findings: docs/notes/2026-12-03-speed-survey.md.
"""
import argparse
import atexit
import cProfile
import io
import os
import pstats
import shutil
import statistics
import sys
import tempfile
import time
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
TMP = tempfile.mkdtemp(prefix='lss_speed_survey_')
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
PLACES = (('matplotlib', '/matplotlib/'), ('PyQt5', '/PyQt5/'), ('numpy', '/numpy/'), ('scipy', '/scipy/'),
          ('openpyxl', '/openpyxl/'), ('PIL', '/PIL/'), ('mainwindow.py', '/mainwindow.py'),
          ('mainwindow.py', '/burntabs.py'), ('mainwindow.py', '/reftab.py'),     # its tabs moved out of it (#525)
          ('lss_core', '/lss_core/'), ('spec_routines.py', '/spec_routines.py'), ('TwoDDetector.py', '/TwoDDetector.py'))


def _setup():
    os.chdir(ROOT)
    sys.path[:0] = [ROOT, os.path.join(ROOT, 'tests')]
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    os.environ.setdefault('MPLBACKEND', 'Agg')
    os.environ.setdefault('LSS_READER_LOG_DIR', os.path.join(TMP, 'logs'))
    os.environ.setdefault('LSS_READER_PREFS', os.path.join(TMP, 'prefs.json'))
    os.environ.setdefault('LSS_READER_SELECTION_DELAY_MS', '0')
    os.environ.setdefault('LSS_READER_LOCK_AT_OPEN', '0')
    os.environ['LSS_READER_DISK_CACHE'] = 'off'
    warnings.filterwarnings('ignore')


def big_spec(n_scans):
    """A SPEC file of ``n_scans`` scans, the NX file's scans repeated and renumbered (for the parse time only)."""
    path = os.path.join(TMP, 'big_%d.spec' % n_scans)
    if not os.path.exists(path):
        head, scans = [], []
        with open(NX) as f:
            for ln in f.read().split('\n'):
                if ln.startswith('#S '):
                    scans.append([ln])
                elif scans:
                    scans[-1].append(ln)
                else:
                    head.append(ln)
        out = list(head)
        for k in range(n_scans):
            s = scans[k % len(scans)]
            out.append(' '.join(['#S', str(k + 1)] + s[0].split()[2:]))
            out.extend(s[1:])
        with open(path, 'w') as f:
            f.write('\n'.join(out))
    return path


def core_cases():
    """{name: (setup, call)}: setup() makes the argument once, call(arg) is what is timed."""
    import numpy as np
    import spec_routines
    from lss_core.experiment import Experiment
    from lss_core import error_budget, patching, timeline, workbook
    from lss_core.fitcore import peaks
    held = {}

    def nx():
        if 'exp' not in held:
            held['exp'] = Experiment(NX)
        return held['exp']

    def ref():
        return nx().reflectivity([6, 7, 8, 9], errors='budget')

    def scan_curves():
        sp = spec_routines.specread(NX)
        out = []
        for n in sp.Data.get('ScanNums', []):
            d = sp.Data[n]
            # x: the first column that moves (H and K stay at 0 in a reflectivity scan, L moves), as the window
            # plots it; the Pilatus counts against it, as the window fits them on every scan plot
            cols = [k for k, v in d.items() if isinstance(v, np.ndarray) and len(v) > 1 and np.ptp(v) > 0]
            if 'Pilatus' in d and cols and cols[0] != 'Pilatus':
                y = d['Pilatus']
                out.append((d[cols[0]], y, np.sqrt(np.abs(y))))
        return out

    def fit_all(curves):
        return [peaks.fit_scan(x, y, s if np.all(s > 0) else None) for x, y, s in curves]

    def many_results(r, n=20):
        wb = workbook.Workbook(os.path.join(TMP, 'wb_%d.xlsx' % time.perf_counter_ns()))
        for k in range(n):
            wb.add_result('reflectivity', [6, 7, 8, 9], r.ref, ['Qz', 'R', 'dR'], label='r%d' % k)
        wb.save()
        return wb

    C = {
        'open_nx': (None, lambda _: Experiment(NX)),
        'ref_budget': (None, lambda _: ref()),
        'patch_chain': (lambda: patching.scans_from_reflectivity(ref()), lambda s: patching.chain(s)),
        'ref_covariance': (ref, lambda r: r.covariance()),
        'ref_save_contract': (ref, lambda r: r.save(os.path.join(TMP, 'dppc'), covariance='contract')),
        'ref_error_budget': (ref, lambda r: error_budget.reflectivity(r)),
        'join_checks': (None, lambda _: nx().join_checks([6, 7, 8, 9])),
        'gid_save': (lambda: nx().gid([11, 12]), lambda g: g.save(os.path.join(TMP, 'gidmap'))),
        'dose_summary14': (None, lambda _: nx().dose_summary(14, beam_mm=(1.0, 0.033))),
        'timeline_nx': (None, lambda _: timeline.build(nx())),
        'fit_scan_nx': (scan_curves, fit_all),
        'workbook_20_save': (ref, many_results),
        'workbook_open': (lambda: many_results(ref()).path, lambda p: workbook.Workbook(p).results()),
    }
    for n in (500, 2000, 5000):
        C['parse_%d_scans' % n] = ((lambda n=n: big_spec(n)), lambda p: spec_routines.specread(p))
    return C


def shares(pr):
    sums, tot = {}, 0.0
    for (fname, _l, func), v in pstats.Stats(pr).stats.items():
        f = fname.replace('\\', '/')
        lab = next((name for name, key in PLACES if key in f), None)
        if lab is None:
            lab = 'numpy' if fname == '~' and 'numpy' in func else 'other (builtins, stdlib, compiled code)'
        sums[lab] = sums.get(lab, 0.0) + v[2]
        tot += v[2]
    return tot, sorted(sums.items(), key=lambda kv: -kv[1])


def report(pr, top):
    tot, sh = shares(pr)
    print('    profiled %.3f s; own time: %s' % (tot, ', '.join('%s %.0f%%' % (k, 100 * v / tot) for k, v in sh[:7])))
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats('cumulative').print_stats(top)
    body = s.getvalue().split('\n')
    i = next((k for k, ln in enumerate(body) if ln.strip().startswith('ncalls')), 0)
    print('\n'.join('      ' + ln.replace(ROOT + os.sep, '')[:170] for ln in body[i:i + top + 1]))


def run_core(names, repeats, profile, top):
    C = core_cases()
    for name in names or list(C):
        setup, call = C[name]
        arg = setup() if setup else None
        call(arg)                                              # warm: imports, caches
        ts = []
        for _ in range(repeats):
            t = time.perf_counter()
            call(arg)
            ts.append(time.perf_counter() - t)
        print('RESULT %-22s median %.4f s  (min %.4f, max %.4f, n=%d)' % (name, statistics.median(ts), min(ts),
                                                                         max(ts), len(ts)), flush=True)
        if profile:
            pr = cProfile.Profile()
            pr.enable()
            call(arg)
            pr.disable()
            report(pr, top)


def run_window(profile, top):
    t0 = time.perf_counter()
    from PyQt5 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['speed-survey'])
    raised = []
    sys.excepthook = lambda t, v, tb: raised.append((t, v, tb))
    QtWidgets.QMessageBox.exec_ = lambda self, *a, **k: QtWidgets.QMessageBox.Ok      # no modal dialog waits
    QtWidgets.QDialog.exec_ = lambda self, *a, **k: 0
    import mainwindow
    import sweep
    print('STEP %-52s %7.3f s' % ('import PyQt5 and mainwindow', time.perf_counter() - t0))

    def step(label, fn, again=None):
        t = time.perf_counter()
        fn()
        app.processEvents()
        print('STEP %-52s %7.3f s' % (label, time.perf_counter() - t), flush=True)
        if profile and again is not None:
            pr = cProfile.Profile()
            pr.enable()
            again()
            app.processEvents()
            pr.disable()
            report(pr, top)

    held = {}

    def make():
        held['w'] = mainwindow.MainWindow()
        held['w'].show()
    step('MainWindow() and show', make)
    w = held['w']
    step('open the NX SPEC file', lambda: w.openSpecFile(fname=NX), lambda: w.openSpecFile(fname=NX))
    w.directory = TMP

    def scans(nums):
        return lambda: (sweep._select_scans(w, app, [w.scanRow(n) for n in nums]), w.flushPendingSelection())
    for n in (6, 7, 8, 9):
        step('select scan %d (its frames: Select All)' % n, scans([n]), scans([n]))
    step('select 1 frame', lambda: sweep._select_images(w, app, [0]), lambda: sweep._select_images(w, app, [1]))
    step('select scans 6-9 (96 frames)', scans([6, 7, 8, 9]), scans([9, 8, 7, 6]))

    def patch():
        w.ui.pilRefPatchPushButton.click()
        app.processEvents()
        for _ in range(3):
            w.uirefpatch.nextPushButton.click()
            app.processEvents()
    step('reflectivity patch of 6-9, 3 joins accepted', patch, patch)

    def gid():
        scans([11, 12])()
        if w.gidJob is not None:
            w.gidJob.wait(300)
        w.gidPatchPushButton.click()
    step('select GID scans 11+12, wait for the patch, show it', gid, gid)
    step('select burn scan 15, run its burn test', lambda: (scans([15])(), w.burnTrends()),
         lambda: (scans([15])(), w.burnTrends()))
    step('timeline, read again', lambda: w.updateTimeline(force=True), lambda: w.updateTimeline(force=True))
    print('EXCEPTIONS %d' % len(raised))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', nargs='?', choices=('core', 'window'), default='core')
    ap.add_argument('cases', nargs='*', help='core: the cases to run (default: all; --list names them)')
    ap.add_argument('--repeats', type=int, default=5)
    ap.add_argument('--profile', action='store_true')
    ap.add_argument('--top', type=int, default=15)
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args(argv)
    _setup()
    if a.list:
        print('\n'.join(core_cases()))
        return
    if a.what == 'window':
        run_window(a.profile, a.top)
    else:
        run_core(a.cases, a.repeats, a.profile, a.top)


if __name__ == '__main__':
    main()
