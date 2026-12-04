"""Time two checkouts of the reader against each other, case by case (#398): each run a fresh process, the two
checkouts interleaved, the median of ``--repeats`` runs. Not a Tools-window item (a helper of the command line).

    git worktree add ../before <commit>                 # the code to compare with
    python tests/tools/bench_compare.py --before ../before --after . --repeats 5
    python tests/tools/bench_compare.py --before ../before --after . ref_cold_latency bt:gid btfit:mca

Cases (``--list``): on the public NX set, ``ref_cold`` (reflectivity of scans 6-9, the memory cache emptied),
``ref_cold_latency`` (the same with 20 ms added to every frame read: a network drive), ``ref_warm``,
``gid_warm`` (``exp.gid([11, 12])``, made once before), ``burn15``, ``burn14``, ``mca_series`` (Fit lines'
``fit_line_series`` on 50 synthetic spectra); on the synthetic beamtime (``tests/synthetic/beamtime.py``, built
once and cached; ``--size``, or ``--beamtime DIR`` for one already written), ``bt:<data set>`` (its manifest's call,
cold), ``btwarm:<data set>``, ``btlat:<data set>`` (20 ms a frame file) and ``btfit:mca`` (the MCA series read and
Fit lines). The disk cache is off. Every run's result is printed as it comes; ``--out FILE`` also appends them as
JSON lines. The code measured needs none of the generator: the manifest is read as JSON.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NX_CASES = ('ref_cold', 'ref_cold_latency', 'ref_warm', 'gid_warm', 'burn15', 'burn14', 'mca_series')
BT_CASES = ('bt:xrr_water', 'btlat:xrr_water', 'bt:gid', 'btwarm:gid', 'bt:burn_gid', 'bt:burn_xrr', 'bt:dynamics',
            'bt:p1m', 'btlat:p1m', 'btfit:mca', 'bt:escan', 'bt:sh')
LATENCY = 0.02


def one(root, case, beamtime_root):
    """One case in this process, on the checkout ``root``: prints ``RESULT <case> <seconds>``."""
    import warnings
    os.chdir(root)
    sys.path[:0] = [root, os.path.join(root, 'tests')]
    os.environ['LSS_READER_DISK_CACHE'] = 'off'
    os.environ.setdefault('LSS_READER_LOG_DIR', os.path.join(os.path.expanduser('~'), '.lss_bench_logs'))
    warnings.filterwarnings('ignore')
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot  # noqa: F401  (first imports are not what is measured)
    import scipy.optimize  # noqa: F401
    import scipy.stats  # noqa: F401
    from lss_core import images
    from lss_core.experiment import Experiment
    import TwoDDetector  # noqa: F401

    def timed(f):
        t = time.perf_counter()
        f()
        return time.perf_counter() - t

    def slow_reads():
        orig = images._read

        def slow(path):
            time.sleep(LATENCY)                 # a network drive's wait per file (a sleep waits as the network does)
            return orig(path)
        images._read = slow

    kind = case.split(':')[0]
    if kind in ('bt', 'btwarm', 'btlat', 'btfit'):
        from lss_core import dynamics, exafs
        from lss_core.fitcore import peaks
        name = case.split(':')[1]
        with open(os.path.join(beamtime_root, 'beamtime.json'), encoding='utf-8') as f:
            d = next(x for x in json.load(f)['datasets'] if x['name'] == name)
        exp = Experiment(d['spec'] if os.path.isabs(d['spec']) else os.path.join(beamtime_root, d['spec']))
        env = {'exp': exp, 'np': np, 'dynamics': dynamics, 'exafs': exafs, 'peaks': peaks}
        call = d['call']
        if kind == 'btfit':                     # Fit lines (the window's default fit) on what the call read
            call = ('(%s).fit_lines(peaks.FitOptions(shape="gaussian", background="quadratic", n_peaks=1, '
                    'centres=(8.638,), x_range=(8.1, 9.2)))' % call)
        if kind == 'btlat':
            slow_reads()
        if kind in ('btwarm', 'btfit'):
            eval(call, env)
        if kind != 'btwarm':
            images.CACHE.clear()
        dt = timed(lambda: eval(call, env))
    else:
        exp = Experiment(os.path.join(root, 'sample_data', 'NX_school', '2026sep', '20260923'))
        if case in ('ref_cold', 'ref_cold_latency'):
            if case == 'ref_cold_latency':
                slow_reads()
            images.CACHE.clear()
            dt = timed(lambda: exp.reflectivity([6, 7, 8, 9]))
        elif case == 'ref_warm':
            exp.reflectivity([6, 7, 8, 9])
            dt = timed(lambda: exp.reflectivity([6, 7, 8, 9]))
        elif case == 'gid_warm':
            exp.gid([11, 12])
            dt = timed(lambda: exp.gid([11, 12]))
        elif case in ('burn15', 'burn14'):
            n = int(case[4:])
            exp.burn(n)
            dt = timed(lambda: exp.burn(n))
        elif case == 'mca_series':
            sys.path.insert(0, HERE)
            import xrf_blanks as xb
            import xrf_shootout as xs
            from lss_core.fitcore import fluorescence as fluo, peaks
            name = 'E10-k|Zn K|1000|1'
            bc = xb.design((name.split('|')[0],))[name]
            spec = bc.spectra()
            data = []
            for rep in range(5):
                rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
                data += [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
            o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(bc.cond.line,),
                                 x_range=bc.cond.box_range(), window=50.0)
            fluo.fit_line_series(data[:3], o, strip_escapes=False)
            dt = timed(lambda: fluo.fit_line_series(data, o, strip_escapes=False))
        else:
            raise SystemExit('unknown case %r (--list)' % case)
    print('RESULT', case, '%.4f' % dt, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('cases', nargs='*', help='cases to run (default: all; --list)')
    ap.add_argument('--before', help='the checkout to compare with')
    ap.add_argument('--after', default=os.path.dirname(os.path.dirname(HERE)), help='the checkout measured (default: this one)')
    ap.add_argument('--repeats', type=int, default=5)
    ap.add_argument('--size', default='medium', help='the synthetic beamtime: small, medium or large')
    ap.add_argument('--beamtime', help='a synthetic beamtime already written (its folder, with beamtime.json)')
    ap.add_argument('--out', help='append each run to this file as a JSON line')
    ap.add_argument('--list', action='store_true', help='list the cases and stop')
    ap.add_argument('--one', nargs=2, metavar=('ROOT', 'CASE'), help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.list:
        print('\n'.join(NX_CASES + BT_CASES))
        return
    if a.one:
        one(os.path.abspath(a.one[0]), a.one[1], a.beamtime)
        return
    if not a.before:
        ap.error('--before is needed (a checkout to compare with)')
    cases = a.cases or list(NX_CASES + BT_CASES)
    broot = a.beamtime
    if broot is None and any(':' in c for c in cases):
        sys.path[:0] = [os.path.dirname(HERE)]
        from synthetic import beamtime
        broot = beamtime.cached(a.size).root
    roots = (('before', os.path.abspath(a.before)), ('after', os.path.abspath(a.after)))
    res, out = {}, open(a.out, 'a') if a.out else None
    for c in cases:
        for r in range(a.repeats):
            for label, root in roots:
                cmd = [sys.executable, os.path.abspath(__file__), '--one', root, c]
                if broot:
                    cmd += ['--beamtime', broot]
                p = subprocess.run(cmd, capture_output=True, text=True)
                line = [x for x in p.stdout.splitlines() if x.startswith('RESULT')]
                if not line:
                    print('FAILED', label, c, p.stderr[-800:], flush=True)
                    continue
                t = float(line[0].split()[-1])
                res.setdefault((c, label), []).append(t)
                print('run', c, label, r, '%.4f' % t, flush=True)
                if out:
                    out.write(json.dumps(dict(case=c, label=label, rep=r, seconds=t, root=root)) + '\n')
                    out.flush()
    print('\n| Case | Before (s) | After (s) | Faster |\n|---|---|---|---|')
    for c in cases:
        b, f = res.get((c, 'before')), res.get((c, 'after'))
        if b and f:
            mb, mf = statistics.median(b), statistics.median(f)
            print('| %s | %.3f | %.3f | %.2f × |' % (c, mb, mf, mb / mf))


if __name__ == '__main__':
    main()
