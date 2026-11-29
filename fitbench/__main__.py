"""python -m fitbench: check a run against its committed numbers, run the quick check of every public run, make
a post-change baseline of a run, or write the catalog page.

    python -m fitbench check RUN [--conditions a,b] [--methods m,n] [--jobs N]
    python -m fitbench check-quick [--jobs N]
    python -m fitbench baseline RUN [--jobs N]
    python -m fitbench render [--out FOLDER]

The tools run with the interpreter named by FITBENCH_PYTHON (unset: this one)."""
import argparse
import sys

from fitbench import ROOT, runner
from fitbench.runs import RUNS

REPRODUCTION = 'docs/studies/fitbench/reproduction.md'


def _list(s):
    return [x for x in s.split(',') if x] if s else None


def _run(run_id):
    for r in RUNS:
        if r.id == run_id:
            return r
    raise SystemExit('no run %r; the runs are: %s' % (run_id, ', '.join(r.id for r in RUNS)))


def check(a):
    run = _run(a.run)
    conditions, methods = _list(a.conditions), _list(a.methods)
    need = runner.missing_private(run)
    if need:
        print('%s needs private files that are not here (%s): not checked.' % (run.id, need))
        return 0
    _, methods_ok = runner.can_slice(run)
    if not runner.caching():
        print(runner.NOT_CACHED[0].upper() + runner.NOT_CACHED[1:] + '.')
    try:        # a tool that takes no method list reruns every method; the comparison keeps the asked-for ones
        folder, reused = runner.cached_rerun(run, conditions, methods if methods_ok else None, a.jobs)
    except ValueError as e:
        raise SystemExit(str(e))
    res = runner.compare(run, folder, conditions, methods)
    print('%s (%s)%s:' % (run.id, runner.describe_slice(run, conditions, methods),
                          ', from an earlier identical rerun' if reused else ''))
    print('  ' + runner.summary(res))
    for line in runner.details(res):
        print(line)
    v = runner.verdict(run, res)
    if res.get('baseline'):
        print('  %s compared against the baseline made at commit %s.'
              % (', '.join(res['baseline']['engines']), res['baseline']['commit']))
    if v['explained']:
        print('  %d of the differences are explained by changes after the run:' % len(v['explained']))
        for engine, commit, reason in run.changed_since:
            print('    %s (%s): %s' % (engine, commit, reason))
    if v['nondeterministic']:
        print('  %d fields one unit apart in the last digit in engines that did not change: not deterministic.'
              % len(v['nondeterministic']))
    print('  ' + ('fails the check: %d unexplained' % v['failures'] if v['failures'] else 'passes the check'))
    return 1 if v['failures'] else 0


def check_quick(a):
    results = []
    cached = runner.caching()
    if not cached:
        print(runner.NOT_CACHED[0].upper() + runner.NOT_CACHED[1:] + '.')
    for run in RUNS:
        need = runner.missing_private(run)          # a private run is checked where its files are present
        if need:
            print('%s: needs private files that are not here (%s): skipped.' % (run.id, need))
            results.append(dict(run=run.id, skipped='needs private files that are not here'))
            continue
        conditions, methods = runner.quick_slice(run)
        if conditions is None:
            print('%s: its tool takes no slice of conditions (check it whole with python -m fitbench check %s): '
                  'skipped.' % (run.id, run.id))
            results.append(dict(run=run.id, skipped='its tool takes no slice of conditions, so it can only be '
                                                    'checked whole (`python -m fitbench check %s`)' % run.id))
            continue
        words = runner.describe_slice(run, conditions, methods)
        try:
            folder, reused = runner.cached_rerun(run, conditions, methods, a.jobs)
        except Exception as e:          # a tool that fails is a row; the check goes on to the next run
            err = runner.error_line(e)
            print('%s (%s): not compared: %s' % (run.id, words, err))
            results.append(dict(run=run.id, slice=words, error=err))
            continue
        res = runner.compare(run, folder, conditions, methods)
        print('%s (%s)%s: %s' % (run.id, words, ', reused' if reused else '', runner.summary(res)))
        for line in runner.details(res, limit=10):
            print(line)
        results.append(runner.result_row(run, res, words))
    page = ROOT / REPRODUCTION
    page.parent.mkdir(parents=True, exist_ok=True)
    with open(page, 'w', encoding='utf-8', newline='\n') as f:
        f.write(runner.reproduction_page(results, cached=cached))
    print('wrote %s' % REPRODUCTION)
    return 1 if any(r.get('error') or r.get('failures') for r in results) else 0


def baseline(a):
    run = _run(a.run)
    try:
        methods = runner.baseline_methods(run)
    except ValueError as e:
        raise SystemExit(str(e))
    need = runner.missing_private(run)
    if need:
        raise SystemExit('%s needs private files that are not here (%s): no baseline made.' % (run.id, need))
    dirty = runner.uncommitted(runner.hash_inputs(run))
    if dirty:
        print('warning: files the run depends on have uncommitted changes (%s); baseline.json names the commit '
              'HEAD, which does not hold them.' % ', '.join(dirty))
    print('%s: remaking every condition for methods %s (engines %s).'
          % (run.id, ', '.join(methods), ', '.join(sorted(runner.changed_engines(run)))))
    if not runner.caching():
        print(runner.NOT_CACHED[0].upper() + runner.NOT_CACHED[1:] + '.')
    try:
        folder = runner.make_baseline(run, a.jobs)
    except ValueError as e:
        raise SystemExit(str(e))
    meta = runner.read_baseline(run)
    print('wrote the baseline of %s (commit %s) into %s' % (run.id, meta['commit'], runner._rel(folder)))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['render']:
        from fitbench import render
        return render.main(argv[1:])
    ap = argparse.ArgumentParser(prog='python -m fitbench', description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='what', required=True)
    c = sub.add_parser('check', help='remake a run (or a slice) and compare it with the committed numbers')
    c.add_argument('run')
    c.add_argument('--conditions', default=None, help='a,b: a slice of conditions (blank ids for the blanks tool)')
    c.add_argument('--methods', default=None, help='m,n: a slice of methods')
    c.add_argument('--jobs', type=int, default=None)
    q = sub.add_parser('check-quick', help='a small slice of every public run; writes %s' % REPRODUCTION)
    q.add_argument('--jobs', type=int, default=None)
    b = sub.add_parser('baseline', help='remake the methods of the changed engines of a run made before a change to '
                                        'their code, and keep them as its baseline under %s/<run>/'
                                        % runner.BASELINES)
    b.add_argument('run')
    b.add_argument('--jobs', type=int, default=None)
    sub.add_parser('render', help='write the catalog page (python -m fitbench.render)')
    a = ap.parse_args(argv)
    return {'check': check, 'check-quick': check_quick, 'baseline': baseline}[a.what](a)


if __name__ == '__main__':
    raise SystemExit(main())
