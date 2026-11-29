"""The runner: remake a run (or a slice of it: some conditions, some methods) through its tool into a scratch
folder, and compare the new score files with the committed ones, field by field.

The fitting environment is the interpreter named by the environment variable FITBENCH_PYTHON (unset: the current
one). It is never written into a committed file. Reruns are kept under .fitbench_cache/<run>/<hash of the
command> (git-ignored), and a second identical check reuses the folder.

How each tool takes a slice:
- xrf_shootout.py: --conditions and --methods replace the run's own lists;
- xrf_blanks.py: a slice of conditions is a list of blank ids (--blanks), since its conditions are named
  blank|line|background|ratio; --methods replaces the run's list;
- xrf_tune.py, synthetic bench: --conditions is passed on to the shootout; its stages take no method list, so
  every method of the stage is rerun;
- xrf_tune.py, blanks bench: its stages take no slice at all, only the whole run;
- xrf_real_series.py: --methods; no slice of series.
"""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fitbench import ROOT
from fitbench import runs as R

SCORE_FILES = ('scores.csv', 'series_scores.csv', 'zero.csv')
KEYS = {'scores.csv': ('condition', 'method'), 'series_scores.csv': ('series', 'method'),
        'zero.csv': ('condition', 'method')}
TIMING = ('sec_per_spectrum', 'seconds')        # wall-clock fields: never compared
CACHE = '.fitbench_cache'
DONE = 'fitbench_done.json'                     # written into a cache folder once its rerun has finished
QUICK_METHODS = ('window', 'p1', 'xeray')       # the cheapest methods, preferred by the quick check
# what a private run needs (repository-relative), so the runner can say it is not here
PRIVATE_NEEDS = {R.REAL: os.path.join('sample_data', 'private', 'mca_scatter_cloud', 'mca_spectra')}


def python():
    """The fitting environment's interpreter."""
    return os.environ.get('FITBENCH_PYTHON') or sys.executable


def _arg(args, flag):
    """The value after ``flag`` in ``args``, or None."""
    args = list(args)
    return args[args.index(flag) + 1] if flag in args else None


def _set(args, flag, value):
    """``args`` with ``flag``'s value replaced by ``value``, or with ``flag value`` appended."""
    args = list(args)
    if flag in args:
        args[args.index(flag) + 1] = value
    else:
        args += [flag, value]
    return args


def can_slice(run):
    """(conditions, methods): whether the run's tool takes a slice of each."""
    if run.tool == R.SHOOTOUT or run.tool == R.BLANKS:
        return True, True
    if run.tool == R.TUNE_TOOL:
        return _arg(run.args, '--bench') != 'blanks', False
    if run.tool == R.REAL:
        return False, True
    return False, False


def _rel(path):
    """``path`` relative to the repository root with forward slashes when it lies inside it."""
    p = Path(path)
    if p.is_absolute():
        try:
            p = p.resolve().relative_to(ROOT)
        except ValueError:
            return str(path)
    return p.as_posix()


def _check_slice(run, conditions, methods):
    conds_ok, methods_ok = can_slice(run)
    if conditions and not conds_ok:
        raise ValueError('%s: its tool takes no slice of conditions; rerun it whole' % run.id)
    if methods and not methods_ok:
        raise ValueError('%s: its tool takes no method list; rerun every method' % run.id)
    if conditions and _arg(run.args, '--seed-index') == 'filtered':
        # the draws are numbered by a condition's place in the asked-for list: only a leading slice keeps them
        own = (_arg(run.args, '--conditions') or '').split(',')
        if list(conditions) != own[:len(conditions)]:
            raise ValueError('%s numbers its draws by place in its own list of conditions: only a leading slice '
                             'of that list reproduces it' % run.id)


def command(run, out, conditions=None, methods=None, jobs=None):
    """The command line that remakes ``run`` (or a slice of it) into ``out``. Paths are repository-relative
    (the command runs from the repository root); only the interpreter is absolute."""
    _check_slice(run, conditions, methods)
    args = list(run.args)
    if conditions:
        flag = '--blanks' if run.tool == R.BLANKS else '--conditions'
        args = _set(args, flag, ','.join(conditions))
    if methods:
        args = _set(args, '--methods', ','.join(methods))
    args += ['--out', _rel(out)]
    if jobs:
        args += ['--jobs', str(int(jobs))]
    return [python(), run.tool] + args


def _key_command(run, conditions=None, methods=None):
    """The command that identifies a rerun: --out and --jobs left out (they do not change the numbers)."""
    cmd = command(run, CACHE, conditions, methods)
    i = cmd.index('--out')
    return cmd[:i] + cmd[i + 2:]


TOOL_SOURCES = ('tests/tools/xrf_shootout.py', 'tests/tools/xrf_blanks.py', 'tests/tools/xrf_tune.py',
                'tests/synthetic/mca.py', 'tests/synthetic/mca_more.py', 'lss_core/fluorescence.py',
                'lss_core/peaks.py')


def _code_hash():
    """A hash of the code a rerun depends on, so a changed tool never reuses an old rerun."""
    h = hashlib.sha256()
    for p in TOOL_SOURCES:
        f = ROOT / p
        if f.exists():
            h.update(f.read_bytes().replace(b'\r\n', b'\n'))
    return h.hexdigest()


def cache_folder(run, conditions=None, methods=None):
    """The cache folder of a rerun: .fitbench_cache/<run>/<short hash of its command and of the tools' code>."""
    key = json.dumps([_key_command(run, conditions, methods), _code_hash()])
    h = hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]
    return ROOT / CACHE / run.id / h


def output_folder(run, out):
    """The folder the tool writes its score files into: ``out``, or for a stage of xrf_tune.py the sub-folder
    of ``out`` named like the committed folder."""
    out = Path(out)
    return out / Path(run.folder).name if '--stage' in run.args else out


def missing_private(run):
    """For a private run whose files are not here, what is missing (repository-relative); else ''."""
    if not run.private:
        return ''
    need = _arg(run.args, '--bundle') or PRIVATE_NEEDS.get(run.tool, '')
    if not need or not (ROOT / need).exists():
        return need or 'its private files'
    return ''


def _environment(run):
    env = dict(os.environ)
    for v in ('XRF_SHOOTOUT_SEED', 'XRF_BLANKS_SEED'):
        env.pop(v, None)
    if run.tool in (R.SHOOTOUT, R.BLANKS):          # xrf_tune.py sets its own seeds per stage
        env['XRF_SHOOTOUT_SEED'] = env['XRF_BLANKS_SEED'] = str(run.seed)
    return env


def rerun(run, out, conditions=None, methods=None, jobs=None):
    """Remake ``run`` (or a slice) into ``out``, from the repository root, and return the folder holding the new
    score files. A stage of xrf_tune.py that reads the picks gets copies of the committed ones."""
    out = Path(out)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    if '--stage' in run.args:
        for p in sorted((ROOT / run.folder).parent.glob('picks*.json')):
            shutil.copyfile(p, out / p.name)
    cmd = command(run, out, conditions, methods, jobs)
    subprocess.run(cmd, cwd=str(ROOT), env=_environment(run), check=True)
    return output_folder(run, out)


def cached_rerun(run, conditions=None, methods=None, jobs=None):
    """``rerun`` into the cache folder, or the folder of an identical earlier rerun. Returns (folder, reused)."""
    out = cache_folder(run, conditions, methods)
    if (out / DONE).exists():
        return output_folder(run, out), True
    if out.exists():                    # an unfinished rerun: start again
        shutil.rmtree(out)
    folder = rerun(run, out, conditions, methods, jobs)
    with open(out / DONE, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dict(run=run.id, command=_key_command(run, conditions, methods)[1:]), f, indent=1)
        f.write('\n')
    return folder, False


def _read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def _in_slice(row, key, conditions, methods):
    if methods is not None and row.get('method') not in methods:
        return False
    if conditions is not None:
        c = row.get(key, '')
        if c not in conditions and c.split('|')[0] not in conditions:
            return False
    return True


def _keyed(rows, keys):
    out = {}
    for r in rows:
        k = tuple(r.get(c, '') for c in keys)
        n = 0
        while k + (n,) in out:          # a repeated key keeps its rows apart by order
            n += 1
        out[k + (n,)] = r
    return out


def _unit(d):
    """One unit in the last printed digit of a %.6g number."""
    return Decimal(1).scaleb(d.adjusted() - 5)


def last_digit_apart(a, b):
    """True when the two printed numbers differ only by one unit in the last digit of %.6g."""
    try:
        x, y = Decimal(a), Decimal(b)
    except InvalidOperation:
        return False
    if not (x.is_finite() and y.is_finite()) or x == y:
        return False
    return abs(x - y) <= max(_unit(x) if x else Decimal(0), _unit(y) if y else Decimal(0))


def compare(run, new_folder, conditions=None, methods=None):
    """Compare the new score files with the committed ones, row by row on (condition or series, method), every
    field but the timing ones. ``equal``, ``last_digit`` and ``differ`` count fields; ``rows`` the rows found
    on both sides. A slice of conditions may name blank ids (the first part of a blanks condition)."""
    conditions = set(conditions) if conditions else None
    methods = set(methods) if methods else None
    new_folder = Path(new_folder)
    res = dict(rows=0, fields=0, equal=0, last_digit=[], differ=[], missing=[])
    for name in SCORE_FILES:
        old_path = ROOT / run.folder / name
        if not old_path.exists():
            continue
        keys = KEYS[name]
        old = _keyed([r for r in _read(old_path) if _in_slice(r, keys[0], conditions, methods)], keys)
        new_path = new_folder / name
        new = _keyed([r for r in _read(new_path) if _in_slice(r, keys[0], conditions, methods)]
                     if new_path.exists() else [], keys)
        for k in list(old) + [k for k in new if k not in old]:
            where = dict(file=name, condition=k[0], method=k[1])
            if k not in new or k not in old:
                res['missing'].append(dict(where, side='committed only' if k in old else 'new only'))
                continue
            res['rows'] += 1
            a, b = old[k], new[k]
            for field in list(a) + [f for f in b if f not in a]:
                if field in keys or field in TIMING:
                    continue
                res['fields'] += 1
                va, vb = a.get(field, ''), b.get(field, '')
                if va == vb:
                    res['equal'] += 1
                    continue
                entry = dict(condition=k[0], method=k[1], file=name, field=field, committed=va, new=vb)
                res['last_digit' if last_digit_apart(va, vb) else 'differ'].append(entry)
    return res


def _first_conditions(run, n=2):
    """The run's first ``n`` conditions: those of its own list, else the committed score files' in order (blank
    ids for the blanks tool)."""
    own = _arg(run.args, '--conditions')
    if own:
        return own.split(',')[:n]
    out = []
    for name in SCORE_FILES:
        p = ROOT / run.folder / name
        if not p.exists():
            continue
        key = KEYS[name][0]
        for r in _read(p):
            c = r[key].split('|')[0] if run.tool == R.BLANKS else r[key]
            if c not in out:
                out.append(c)
                if len(out) == n:
                    return out
    return out


def quick_slice(run):
    """The quick check's slice of a run: (conditions, methods). Its first two conditions and at most three of
    its methods, preferring the cheapest (window, p1, xeray), else its first one. None where the tool takes no
    slice of that kind (the whole of it is rerun)."""
    conds_ok, methods_ok = can_slice(run)
    conds = _first_conditions(run) if conds_ok else None
    methods = None
    if methods_ok:
        methods = [m for m in QUICK_METHODS if m in run.methods][:3] or list(run.methods[:1])
    return conds, methods


def describe_slice(run, conditions, methods):
    """The slice in words."""
    blanks = run.tool == R.BLANKS
    c = ('%s %s' % ('blanks' if blanks else 'conditions', ', '.join(conditions)) if conditions
         else 'every condition')
    m = 'methods %s' % ', '.join(methods) if methods else 'every method'
    return '%s; %s' % (c, m)


def explained(run, res):
    """The differences (and rows missing) of ``res`` split by whether ``run.changed_since`` explains them: a
    difference in a method of an engine whose code changed after the run is expected. Returns (explained,
    unexplained) lists of differ/missing entries."""
    from fitbench.registry import default_registry
    engines = set(run.changed_since[0]) if run.changed_since else set()
    reg = default_registry()

    def engine(m):
        try:
            return reg.by_id('methods', m).engine
        except KeyError:
            return None
    ex, un = [], []
    for d in res['differ'] + res['missing']:
        (ex if engine(d['method']) in engines else un).append(d)
    return ex, un


def summary(res):
    """A plain line of counts."""
    return ('%d rows, %d fields: %d equal, %d apart by one in the last digit, %d differ; %d rows missing'
            % (res['rows'], res['fields'], res['equal'], len(res['last_digit']), len(res['differ']),
               len(res['missing'])))


def details(res, limit=40):
    """The fields that are not equal and the rows missing, one line each (at most ``limit`` of each kind)."""
    lines = []
    for kind, label in (('last_digit', 'last digit'), ('differ', 'differs')):
        for d in res[kind][:limit]:
            lines.append('  %s: %s, %s, %s %s: committed %s, new %s' % (label, d['file'], d['condition'],
                                                                         d['method'], d['field'], d['committed'],
                                                                         d['new']))
        if len(res[kind]) > limit:
            lines.append('  ... and %d more' % (len(res[kind]) - limit))
    for d in res['missing'][:limit]:
        lines.append('  missing: %s, %s, %s (%s)' % (d['file'], d['condition'], d['method'], d['side']))
    return lines


def reproduction_page(results):
    """docs/studies/fitbench/reproduction.md from the quick check's results: one dict per run with run, slice,
    rows, fields, equal, last_digit, differ, missing (counts), or run and skipped (the reason)."""
    out = ['# Fitbench: the quick reproduction check', '',
           'Written by `python -m fitbench check-quick`. Each public run was remade on a small slice (its first '
           'two conditions and at most three of its cheapest methods, with every replicate of those conditions) '
           'through the tool and arguments recorded in its run entry, and the new score files were compared with '
           'the committed ones, row by row and field by field. Timing fields are left out. "Equal" counts fields '
           'that are the same text; "last digit" counts fields one unit apart in the last printed digit (the '
           'tools print six significant digits), which are reported but not counted as equal; "differ" counts '
           'every other field that is not the same. A run whose tool takes no slice of conditions is rerun whole '
           'and is left out of the quick check; a run whose tool takes no method list is rerun with every '
           'method, and all of them are compared.', '',
           'A run made before a change to one engine\'s code says so in its entry (`changed_since`): its '
           'differences in that engine\'s methods are expected and counted apart ("explained"), and only the '
           'others count against the check.', '',
           '| run | slice | rows | fields | equal | last digit | differ (explained) | differ (unexplained) | '
           'rows missing |',
           '|---|---|---|---|---|---|---|---|---|']
    skipped = []
    for r in results:
        if r.get('skipped'):
            skipped.append(r)
            continue
        out.append('| %s | %s | %d | %d | %d | %d | %d | %d | %d |'
                   % (r['run'], r['slice'], r['rows'], r['fields'], r['equal'], r['last_digit'],
                      r.get('explained', 0), r['differ'] - r.get('explained', 0), r['missing']))
    if skipped:
        out += ['', 'Not checked here:', '']
        out += ['- %s: %s.' % (r['run'], r['skipped']) for r in skipped]
    checked = [r for r in results if not r.get('skipped')]
    bad = [r['run'] for r in checked if r.get('unexplained', r['differ'] + r['missing'])]
    why = sorted({r['why'] for r in checked if r.get('explained') and r.get('why')})
    near = [r['run'] for r in checked if r['last_digit'] and not (r['differ'] or r['missing'])]
    out.append('')
    if bad:
        out.append('Not reproduced: %s. Every other run checked gave the committed numbers%s.'
                   % (', '.join(bad), ' (some one unit apart in the last digit)' if near else ''))
    elif checked:
        exact = [r['run'] for r in checked if not (r['differ'] or r['missing'] or r['last_digit'])]
        with_ex = [r['run'] for r in checked if r.get('explained')]
        out.append('No unexplained difference. Exactly the committed numbers: %s. Explained differences (and '
                   'fields one unit apart in the last digit) only: %s.'
                   % (', '.join(exact) or 'none', ', '.join(sorted(set(with_ex) | set(near))) or 'none'))
    else:
        out.append('No run was checked.')
    if why:
        out += ['', 'Explained differences: %s.' % '; '.join(why)]
    return '\n'.join(out) + '\n'
