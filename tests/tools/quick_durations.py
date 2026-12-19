"""Each test module's measured time, from pytest's junit files, for the split of CI's quick suite (#673).

Run from the repository root:

    gh run download <run id> -p "quick-junit-*" -D junit
    python tests/tools/quick_durations.py junit

writes ``tests/quick_durations.json``: ``{"tests/test_x.py": seconds, ...}``, each module's summed test time,
sorted by module and rounded to 0.1 s. ``tests/conftest.py``'s ``shard_of`` reads it to fill CI's four parts
longest first, a module kept whole in one part. With several files, a module's time is its median over the
files it appears in. A module runs whole in one part of a run, so the four files of one run give it one value
each run, and the files of several runs smooth out one slow runner.
"""
import argparse
import glob
import json
import os
import statistics
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'tests', 'quick_durations.json')


def module_of(classname, root=ROOT):
    """The test file of a junit testcase's classname: ``tests.test_x`` or ``tests.test_x.TestY`` ->
    ``tests/test_x.py``. The longest dotted prefix that is a file under ``root`` wins; without one, the class
    names (capitalised parts) are dropped from the end."""
    parts = classname.split('.')
    for k in range(len(parts), 0, -1):
        path = '/'.join(parts[:k]) + '.py'
        if os.path.isfile(os.path.join(root, path)):
            return path
    while len(parts) > 1 and parts[-1][:1].isupper():
        parts.pop()
    return '/'.join(parts) + '.py'


def module_times(junit_path, root=ROOT):
    """{module: summed test time} of one junit file. A module skipped at collection (a testcase without a
    classname, and without a time) is left out, so the split gives it the median rather than nothing."""
    times = {}
    for case in ET.parse(junit_path).getroot().iter('testcase'):
        if case.get('classname'):
            module = module_of(case.get('classname'), root)
            times[module] = times.get(module, 0.0) + float(case.get('time') or 0.0)
    return times


def merged(tables):
    """{module: median of its time over the tables it appears in}, rounded to 0.1 s and sorted by module."""
    seen = {}
    for table in tables:
        for module, t in table.items():
            seen.setdefault(module, []).append(t)
    return {m: round(statistics.median(ts), 1) for m, ts in sorted(seen.items())}


def junit_files(paths):
    """The given files, and every .xml file in the given folders and their subfolders (as `gh run download`
    writes a run's artifacts: one subfolder each)."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, '**', '*.xml'), recursive=True))
        else:
            files.append(p)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('junit', nargs='+', help='junit files, or folders holding them (searched with subfolders)')
    ap.add_argument('-o', '--out', default=OUT, help='the JSON file to write (default: tests/quick_durations.json)')
    args = ap.parse_args(argv)
    files = junit_files(args.junit)
    if not files:
        ap.error('no junit files in %s' % ' '.join(args.junit))
    table = merged(module_times(f) for f in files)
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(table, f, indent=1)
        f.write('\n')
    print('%d modules from %d file(s), %.0f s in all -> %s' % (len(table), len(files), sum(table.values()),
                                                              os.path.relpath(args.out).replace(os.sep, '/')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
