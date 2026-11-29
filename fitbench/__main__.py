"""python -m fitbench: check a run against its committed numbers, run the quick check of every public run, or
write the catalog page.

    python -m fitbench check RUN [--conditions a,b] [--methods m,n] [--jobs N]
    python -m fitbench check-quick [--jobs N]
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
    ex, un = runner.explained(run, res)
    if ex:
        print('  %d of the differences are explained: %s.' % (len(ex), run.changed_since[1]))
    return 1 if un else 0


def check_quick(a):
    results = []
    for run in RUNS:
        if run.private:
            print('%s: needs private files that are not in the repository: skipped.' % run.id)
            results.append(dict(run=run.id, skipped='needs private files that are not in the repository'))
            continue
        conditions, methods = runner.quick_slice(run)
        if conditions is None:
            print('%s: its tool takes no slice of conditions (check it whole with python -m fitbench check %s): '
                  'skipped.' % (run.id, run.id))
            results.append(dict(run=run.id, skipped='its tool takes no slice of conditions, so it can only be '
                                                    'checked whole (`python -m fitbench check %s`)' % run.id))
            continue
        folder, reused = runner.cached_rerun(run, conditions, methods, a.jobs)
        res = runner.compare(run, folder, conditions, methods)
        words = runner.describe_slice(run, conditions, methods)
        print('%s (%s)%s: %s' % (run.id, words, ', reused' if reused else '', runner.summary(res)))
        for line in runner.details(res, limit=10):
            print(line)
        ex, un = runner.explained(run, res)
        results.append(dict(run=run.id, slice=words, rows=res['rows'], fields=res['fields'], equal=res['equal'],
                            last_digit=len(res['last_digit']), differ=len(res['differ']),
                            missing=len(res['missing']), explained=len([d for d in ex if 'field' in d]),
                            unexplained=len(un), why=run.changed_since[1] if run.changed_since else ''))
    page = ROOT / REPRODUCTION
    page.parent.mkdir(parents=True, exist_ok=True)
    with open(page, 'w', encoding='utf-8', newline='\n') as f:
        f.write(runner.reproduction_page(results))
    print('wrote %s' % REPRODUCTION)
    return 1 if any(r.get('unexplained') for r in results) else 0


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
    sub.add_parser('render', help='write the catalog page (python -m fitbench.render)')
    a = ap.parse_args(argv)
    return check(a) if a.what == 'check' else check_quick(a)


if __name__ == '__main__':
    raise SystemExit(main())
