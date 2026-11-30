"""The runner: remake a run (or a slice of it: some conditions, some methods) through its tool into a scratch
folder, and compare the new score files with the committed ones, field by field.

The fitting environment is the interpreter named by the environment variable FITBENCH_PYTHON (unset: the current
one). A run that names its own environment (``Run.env``, e.g. 'xrf-sherpa' for the grid's part 4) runs with the
interpreter named by FITBENCH_PYTHON_<ENV> (the name upper-cased, hyphens as underscores:
FITBENCH_PYTHON_XRF_SHERPA); where that variable is unset the run is refused (``EnvironmentMissing``, a
ValueError, with the reason), never run in the fitting environment instead. Its path is never written into a committed file nor into a cache key. Reruns are kept under
.fitbench_cache/<run>/<hash> (git-ignored), and a second identical check reuses the folder. The hash covers what
a rerun depends on: its command (without --out, --jobs and the interpreter), its seed, the tool's source and the
repository modules it imports, the data files beside them (tests/synthetic/data/ and every .json or .csv a hashed
module names), its input data, for a private run whose files are here the list of its private files with their
sizes and modification times (hashed: no name leaves), and the fitting environment's build: Python's full version,
the platform, hashes of numpy's and scipy's build configurations, and the versions of numpy, scipy, lmfit, xraylib,
PyMca5, skbeam, larch and sherpa (an absent Sherpa is left out of a fitting-environment run's, so the committed
runs' keys are as they were). A baseline records, and a check compares, the run's own environment. When any
part of that cannot be read, nothing is cached: every rerun goes to a temporary folder and is made again.

How each tool takes a slice:
- xrf_shootout.py: --conditions (conditions and XFNTR curves by name) and --methods replace the run's own lists;
- xrf_blanks.py: a slice of conditions is a list of blank ids (--blanks), since its conditions are named
  blank|line|background|ratio; --methods replaces the run's list;
- xrf_tune.py, synthetic bench: --conditions is passed on to the shootout; its stages take no method list, so
  every method of the stage is rerun. Its stage 'types' passes the slice on to each of its tools, each getting the
  names it knows (xrf_tune.types_slice: smooth or smooth|tau1x for the trend, cu_300 for EXAFS, xfntr_smooth
  for the curves), and does not run a tool that knows none;
- xrf_tune.py, blanks bench: --blanks (blank ids) is passed on to xrf_blanks.py; no method list. Its stage
  'tune' tunes on the blanks of TUNE_BLANKS among those asked for;
- xrf_real_series.py: --methods; no slice of series.

**What is not checked here.** ``check`` and ``check-quick`` (python -m fitbench) take the runs of
fitbench.runs.RUNS only. The equal-terms grid's runs and the experiment types' runs (fitbench.runs.GRID_RUNS) are
not among them: the grid runs are made by ``fitbench.grid.command`` and the types runs by
``fitbench.grid.types_command`` (xrf_tune.py's stage 'types'), each run by hand, and neither ``check`` nor
``check-quick`` remakes or compares them. ``command`` and ``can_slice`` still take such a run, and the types
runs' score files (one sub-folder per tool) are in ``SCORE_FILES`` with their keys, so a rerun of one could be
compared by ``compare`` if asked; nothing asks today.
"""
import csv
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fitbench import ROOT
from fitbench import runs as R

# the score files, relative to a run's folder: the grid's and the other runs' at its top, the experiment types'
# runs' (xrf_tune.py stage 'types', fitbench.grid.TYPES_TOOLS) in one sub-folder per tool
SCORE_FILES = ('scores.csv', 'series_scores.csv', 'zero.csv', 'trend/trend_scores.csv', 'detect/detect_scores.csv',
               'exafs/exafs_scores.csv', 'xfntr/series_robust.csv')
KEYS = {'scores.csv': ('condition', 'method'), 'series_scores.csv': ('series', 'method'),
        'zero.csv': ('condition', 'method'), 'trend/trend_scores.csv': ('condition', 'method'),
        'detect/detect_scores.csv': ('condition', 'method'), 'exafs/exafs_scores.csv': ('condition', 'method'),
        'xfntr/series_robust.csv': ('series', 'method')}
FILE_LABELS = {'scores.csv': 'scores', 'series_scores.csv': 'XFNTR curves', 'zero.csv': 'false signal',
               'trend/trend_scores.csv': 'time series (the rate)', 'detect/detect_scores.csv': 'detection limit',
               'exafs/exafs_scores.csv': 'EXAFS', 'xfntr/series_robust.csv': 'XFNTR pulls per point'}
TIMING = ('sec_per_spectrum', 'seconds')        # wall-clock fields: never compared
CACHE = '.fitbench_cache'
BASELINES = 'docs/studies/fitbench/baselines'   # post-change baselines, one folder per run (make_baseline)
BASELINES_SHOWN = 'docs/studies/fitbench/baselines'   # how the page names it (BASELINES may be a test's folder)
DONE = 'fitbench_done.json'                     # written into a cache folder once its rerun has finished
QUICK_METHODS = ('window', 'p1', 'xeray')       # the cheapest methods, preferred by the quick check
QUICK_ENGINES = ('xeray', 'pymca', 'pyxrf', 'larch')    # unchanged engines, cheapest first
# the reader's line fit, in the order the quick check prefers it as a changed run's one changed method (its large
# known moves are there, not in window)
READER_LINE_FIT = ('p1p3', 'p1', 'p1p2p3', 'fit_data', 'p1p2')
LARGE = 0.5                                     # an explained change above 50 % is listed as large
REASONS = 20                                    # at most this many failing fields per run listed on the page
# what a private run needs (repository-relative), so the runner can say it is not here
PRIVATE_NEEDS = {R.REAL: os.path.join('sample_data', 'private', 'mca_scatter_cloud', 'mca_spectra')}
# the data the blanks tool reads besides its code: the blanks, their fits and quantities, the line-shape table
BLANK_DATA = ('tests/reference/mca_scatter', 'docs/studies/mca_scatter/scatter_fits.csv',
              'docs/studies/mca_scatter/quantities.csv', 'docs/studies/xrf_models/lines/line_shapes.csv')
# where the tools find the modules they import (each puts these on sys.path)
IMPORT_ROOTS = ('', 'tests', 'tests/tools')
# data files beside the imported modules, hashed for every run
MODULE_DATA = ('tests/synthetic/data',)
# a .json or .csv file a module names by a literal string
_DATA_NAME = re.compile(r'''['"]([\w./-]+\.(?:json|csv))['"]''')


class EnvironmentMissing(ValueError):
    """A run names an environment whose interpreter variable is not set."""


def env_variable(env):
    """The variable naming an environment's interpreter: FITBENCH_PYTHON for the fitting environment (None),
    FITBENCH_PYTHON_XRF_SHERPA for 'xrf-sherpa'."""
    return 'FITBENCH_PYTHON' if env is None else 'FITBENCH_PYTHON_' + env.upper().replace('-', '_')


def refusal(run):
    """Why the run cannot be made here ('' when it can): it names an environment whose variable is unset."""
    env = getattr(run, 'env', None)
    if env is None or os.environ.get(env_variable(env)):
        return ''
    return ('%s runs in its own environment, %s, and %s is not set to its interpreter: not run (it is never run '
            'in the fitting environment instead)' % (run.id, env, env_variable(env)))


def python(run=None):
    """The interpreter of the run's environment (``Run.env``): FITBENCH_PYTHON_<ENV> for a run that names one
    (``EnvironmentMissing`` when it is unset), else the fitting environment's, FITBENCH_PYTHON (unset: this
    one)."""
    env = getattr(run, 'env', None)
    if env is not None:
        why = refusal(run)
        if why:
            raise EnvironmentMissing(why)
        return os.environ[env_variable(env)]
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


def _blank_sliced(run):
    """True when the run's slice of conditions is a list of blank ids (--blanks)."""
    return run.tool == R.BLANKS or (run.tool == R.TUNE_TOOL and _arg(run.args, '--bench') == 'blanks')


def _filtered(run):
    return _arg(run.args, '--seed-index') == 'filtered'


def can_slice(run):
    """(conditions, methods): whether the run's tool takes a slice of each."""
    if run.tool == R.SHOOTOUT or run.tool == R.BLANKS:
        return True, True
    if run.tool == R.TUNE_TOOL:
        return True, False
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


def _read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def curves(run):
    """The XFNTR curves of the run's committed series_scores.csv, in its order (empty: none)."""
    p = ROOT / run.folder / 'series_scores.csv'
    out = []
    if p.exists():
        for r in _read(p):
            if r['series'] not in out:
                out.append(r['series'])
    return out


def _own_list(run):
    """The list a run with --seed-index filtered numbers its draws by: its own --conditions or --blanks, or for
    the stage 'tune' of the blanks bench, TUNE_BLANKS. None when the run names none."""
    own = _arg(run.args, '--conditions') or _arg(run.args, '--blanks')
    if own:
        return own.split(',')
    if run.tool == R.TUNE_TOOL and _blank_sliced(run) and 'tune' in (_arg(run.args, '--stage') or '').split(','):
        return list(R.TUNE_BLANKS)
    return None


def _check_slice(run, conditions, methods):
    conds_ok, methods_ok = can_slice(run)
    if conditions and not conds_ok:
        raise ValueError('%s: its tool takes no slice of conditions; rerun it whole' % run.id)
    if methods and not methods_ok:
        raise ValueError('%s: its tool takes no method list; rerun every method' % run.id)
    if conditions and _filtered(run):
        # the draws are numbered by a condition's place among the asked-for conditions (and a curve's among the
        # asked-for curves): only a leading slice of each keeps them
        own = _own_list(run)
        if own is None:
            raise ValueError('%s numbers its draws by place in its own list, which its arguments do not name: '
                             'rerun it whole' % run.id)
        cv = set(curves(run))
        for part in (lambda x: x not in cv, lambda x: x in cv):
            mine, asked = [x for x in own if part(x)], [x for x in conditions if part(x)]
            if asked != mine[:len(asked)]:
                raise ValueError('%s numbers its draws by place in its own list of conditions: only a leading '
                                 'slice of that list reproduces it' % run.id)


def command(run, out, conditions=None, methods=None, jobs=None):
    """The command line that remakes ``run`` (or a slice of it) into ``out``. Paths are repository-relative
    (the command runs from the repository root); only the interpreter is absolute."""
    _check_slice(run, conditions, methods)
    args = list(run.args)
    if conditions:
        flag = '--blanks' if _blank_sliced(run) else '--conditions'
        args = _set(args, flag, ','.join(conditions))
    if methods:
        args = _set(args, '--methods', ','.join(methods))
    args += ['--out', _rel(out)]
    if jobs:
        args += ['--jobs', str(int(jobs))]
    return [python(run), run.tool] + args


def _key_command(run, conditions=None, methods=None):
    """The command that identifies a rerun: the interpreter, --out and --jobs left out (they do not change the
    numbers; the environment's versions are in the key apart)."""
    cmd = command(run, CACHE, conditions, methods)
    i = cmd.index('--out')
    return cmd[1:i] + cmd[i + 2:]


# ---- what a rerun depends on --------------------------------------------------------------------------------

_IMPORT = re.compile(r'^\s*(?:from\s+(\.*)([\w.]*)\s+import\s+(.+)|import\s+(.+))$')


def _module_files(base, dotted):
    """The files of module ``dotted`` under ``base`` (with its packages' __init__.py), or []."""
    parts = [p for p in dotted.split('.') if p]
    out = [base.joinpath(*parts[:i]) / '__init__.py' for i in range(1, len(parts))]
    out = [f for f in out if f.is_file()]
    if parts and (base.joinpath(*parts[:-1]) / (parts[-1] + '.py')).is_file():
        return out + [base.joinpath(*parts[:-1]) / (parts[-1] + '.py')]
    if (base.joinpath(*parts) / '__init__.py').is_file():
        return out + [base.joinpath(*parts) / '__init__.py']
    return []


def _names(text):
    """The imported names of an import list: 'a as b, (c, d)' -> ['a', 'c', 'd']."""
    text = text.split('#')[0].replace('(', ' ').replace(')', ' ').replace('\\', ' ')
    return [n.split()[0] for n in text.split(',') if n.split()]


def _imports_of(path):
    """The repository files that ``path`` imports, by its import lines (also those inside functions)."""
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    roots = [ROOT / r for r in IMPORT_ROOTS]
    found = []
    i = 0
    while i < len(lines):
        m = _IMPORT.match(lines[i])
        i += 1
        if not m:
            continue
        dots, mod, names, plain = m.groups()
        if names is not None and '(' in names and ')' not in names:     # a list over several lines
            while i < len(lines) and ')' not in names:
                names += ' ' + lines[i]
                i += 1
        if plain is not None:
            for n in _names(plain):
                for b in roots:
                    got = _module_files(b, n)
                    if got:
                        found += got
                        break
            continue
        if dots:
            base = path.parent
            for _ in range(len(dots) - 1):
                base = base.parent
            bases = [base]
        else:
            bases = roots
        for b in bases:
            got = _module_files(b, mod) if mod else []
            subs = [f for n in _names(names) for f in _module_files(b, (mod + '.' if mod else '') + n)]
            if got or subs:
                found += got + subs
                break
    return found


def _source_files(tool):
    """The tool and every repository module it imports, transitively."""
    todo, seen = [ROOT / tool], set()
    while todo:
        f = todo.pop()
        try:
            key = f.resolve().relative_to(ROOT.resolve())
        except ValueError:
            continue
        if key in seen or not f.is_file():
            continue
        seen.add(key)
        todo += _imports_of(f)
    return {k.as_posix() for k in seen}


def _files_under(rel):
    p = ROOT / rel
    if p.is_file():
        return [Path(rel).as_posix()]
    if p.is_dir():
        return sorted(f.relative_to(ROOT).as_posix() for f in p.rglob('*') if f.is_file())
    return []


def _named_data(module):
    """The repository's .json and .csv files that ``module`` (repository-relative) names by a literal string,
    looked for beside it, in its data/ folder and from the repository root (those that exist)."""
    path = ROOT / module
    text = path.read_text(encoding='utf-8', errors='replace')
    out = set()
    for name in set(_DATA_NAME.findall(text)):
        for base in (path.parent, path.parent / 'data', ROOT):
            f = base / name
            if not f.is_file():
                continue
            try:
                out.add(f.resolve().relative_to(ROOT.resolve()).as_posix())
            except ValueError:
                pass
    return out


def hash_inputs(run):
    """The repository files a rerun depends on (repository-relative, sorted): the tool's source and the modules
    it imports, the data files beside them (MODULE_DATA, and every .json or .csv a hashed module names), and its
    input data (the blanks, the run's --blank-dir, the line-shape table, the picks files of a stage of
    xrf_tune.py)."""
    out = _source_files(run.tool)
    for m in sorted(out):
        out |= _named_data(m)
    data = list(MODULE_DATA)
    if _blank_sliced(run):
        data += BLANK_DATA
    if _arg(run.args, '--blank-dir'):
        data.append(_arg(run.args, '--blank-dir'))
    if '--stage' in run.args:
        parent = (ROOT / run.folder).parent
        data += sorted(p.relative_to(ROOT).as_posix() for p in parent.glob('picks*.json'))
    for d in data:
        out.update(_files_under(d))
    return sorted(out)


def _inputs_hash(run):
    h = hashlib.sha256()
    for p in hash_inputs(run):
        h.update(p.encode('utf-8') + b'\0')
        h.update((ROOT / p).read_bytes().replace(b'\r\n', b'\n') + b'\0')
    return h.hexdigest()


# Run by the fitting interpreter. Each part that cannot be read is 'unknown'; a package that is not installed is
# 'absent'. numpy's and scipy's build configurations are only hashed (they may hold paths): the hash is all that
# leaves.
FINGERPRINT_SCRIPT = r'''
import hashlib, io, json, platform, sys, contextlib
from importlib import metadata


def ask(f):
    try:
        v = f()
    except Exception:
        return 'unknown'
    v = ' '.join(str(v).split())
    return v or 'unknown'


PATH_KEYS = ('path', 'include directory', 'lib directory', 'pc file directory', 'pkg-config path')
PREFIXES = sorted({p for p in (sys.prefix, sys.base_prefix, sys.exec_prefix) if p}, key=len, reverse=True)


def no_paths(v):
    """The build configuration without where it was installed: path-valued entries dropped, the interpreter's
    prefix cut out of every other string, so the same build hashes the same in any folder or account."""
    if isinstance(v, dict):
        return {k: no_paths(x) for k, x in v.items() if str(k).lower() not in PATH_KEYS}
    if isinstance(v, (list, tuple)):
        return [no_paths(x) for x in v]
    if isinstance(v, str):
        for p in PREFIXES:
            for form in {p, p.replace(chr(92), '/'), p.replace('/', chr(92))}:
                v = v.replace(form, '<prefix>')
        return v
    return v


def build(dist):
    try:
        metadata.version(dist)
    except metadata.PackageNotFoundError:
        return 'absent'
    mod = __import__(dist)
    try:
        text = json.dumps(no_paths(mod.show_config(mode='dicts')), sort_keys=True, default=str)
    except TypeError:                       # numpy before 1.25, scipy before 1.11: no mode; hash the printed text
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.show_config()
        text = no_paths(buf.getvalue())
    if not text.strip():
        raise ValueError('empty')
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def version(dist, module=None):
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        pass
    if module:                              # installed without its metadata (xraylib from conda)
        try:
            return str(__import__(module).__version__)
        except ImportError:
            pass
    return 'absent'


out = ['python ' + ask(lambda: sys.version), 'platform ' + ask(platform.platform),
       'numpy-build ' + ask(lambda: build('numpy')), 'scipy-build ' + ask(lambda: build('scipy'))]
for name, dist, module in (('numpy', 'numpy', None), ('scipy', 'scipy', None), ('lmfit', 'lmfit', None),
                           ('xraylib', 'xraylib', 'xraylib'), ('PyMca5', 'PyMca5', None),
                           ('skbeam', 'scikit-beam', None), ('larch', 'xraylarch', None),
                           ('sherpa', 'sherpa', None)):
    out.append(name + ' ' + ask(lambda: version(dist, module)))
print('; '.join(out))
'''
_FINGERPRINT = {}       # per interpreter, for this process only (never written anywhere)
# the parts the script added after the committed runs' cache keys and baselines were made: dropped from the
# fingerprint of a run in the fitting environment (no ``Run.env``) when they read 'absent', so its text, its cache
# key and its baselines' environment are what they were; kept for a run in its own environment, and kept anywhere
# the package is installed (the environment then did change)
LATER_PARTS = ('sherpa',)


def _without_later_absent(fp):
    return '; '.join(p for p in fp.split('; ') if p.partition(' ')[0] not in LATER_PARTS
                     or p.partition(' ')[2] != 'absent')


def environment_fingerprint(run=None):
    """The build of the run's environment (``python(run)``; the fitting environment without a run), asked of its
    interpreter once per process: Python's full version,
    the platform, hashes of numpy's and scipy's build configurations, and the versions of numpy, scipy, lmfit, xraylib,
    PyMca5, skbeam, larch and sherpa ('absent' when not installed; 'sherpa absent' is left out for a run in the
    fitting environment, ``LATER_PARTS``). A part that cannot be read is 'unknown'; the whole
    is 'unknown' when the interpreter cannot be asked. Holds no path, and the build hashes are of the
    configurations with their paths taken out (no_paths), so they do not depend on where the build is installed."""
    exe = python(run)
    if exe not in _FINGERPRINT:
        try:
            done = subprocess.run([exe, '-c', FINGERPRINT_SCRIPT], capture_output=True, text=True, timeout=300)
            fp = done.stdout.strip() if done.returncode == 0 and done.stdout.strip() else 'unknown'
        except (OSError, subprocess.SubprocessError):
            fp = 'unknown'
        _FINGERPRINT[exe] = fp
    fp = _FINGERPRINT[exe]
    return fp if getattr(run, 'env', None) is not None else _without_later_absent(fp)


def caching():
    """True when the fitting environment's fingerprint could be read in full (no part 'unknown'): only then is a
    rerun kept in, or taken from, the cache."""
    return 'unknown' not in environment_fingerprint()


NOT_CACHED = ('the fitting environment could not be read in full, so reruns were not cached: each was made '
              'again and none was kept')


def private_hash(run):
    """For a private run whose files are here, a hash of its private files' list (paths relative to the
    bundle), sizes and modification times; '' for a public run or when the files are not here."""
    if not run.private or missing_private(run):
        return ''
    top = ROOT / (_arg(run.args, '--bundle') or PRIVATE_NEEDS.get(run.tool, ''))
    files = [top] if top.is_file() else sorted(f for f in top.rglob('*') if f.is_file())
    h = hashlib.sha256()
    for f in files:
        st = f.stat()
        rel = f.relative_to(top).as_posix() if f != top else f.name
        h.update(('%s\0%d\0%d\0' % (rel, st.st_size, st.st_mtime_ns)).encode('utf-8'))
    return h.hexdigest()


def cache_key(run, conditions=None, methods=None):
    """What identifies a rerun, as text: its command, its seed, the hash of its inputs (with, for a private run
    whose files are here, the hash of its private files) and the environment's build. None when the environment
    cannot be read in full (no caching)."""
    fp = environment_fingerprint(run)
    if 'unknown' in fp:
        return None
    key = [_key_command(run, conditions, methods), 'seed %d' % run.seed, _inputs_hash(run), fp]
    private = private_hash(run)
    if private:
        key.append('private ' + private)
    return json.dumps(key)


def cache_folder(run, conditions=None, methods=None):
    """The cache folder of a rerun: .fitbench_cache/<run>/<short hash of its cache key>; None when there is no
    cache key."""
    key = cache_key(run, conditions, methods)
    if key is None:
        return None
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
    """``rerun`` into the cache folder, or the folder of an identical earlier rerun. Returns (folder, reused).
    Without a cache key (``caching()`` false) the rerun goes to a new temporary folder outside the repository,
    and nothing is read from or written to the cache."""
    out = cache_folder(run, conditions, methods)
    if out is None:
        return rerun(run, Path(tempfile.mkdtemp(prefix='fitbench_%s_' % run.id)), conditions, methods, jobs), False
    if (out / DONE).exists():
        return output_folder(run, out), True
    if out.exists():                    # an unfinished rerun: start again
        shutil.rmtree(out)
    folder = rerun(run, out, conditions, methods, jobs)
    with open(out / DONE, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dict(run=run.id, command=_key_command(run, conditions, methods)), f, indent=1)
        f.write('\n')
    return folder, False


def error_line(e):
    """A failed rerun in one plain line, without the interpreter's or the repository's path."""
    if isinstance(e, subprocess.CalledProcessError):
        return 'the tool stopped with exit status %d' % e.returncode
    text = (str(e).strip().splitlines() or [type(e).__name__])[0]
    for path, word in ((python(), 'interpreter'), (str(ROOT), 'repository'),
                       (tempfile.gettempdir(), 'temporary folder')):
        text = text.replace(path, '<%s>' % word)
    return text


# ---- post-change baselines -------------------------------------------------------------------------------------
# A run made before a change to some engines' code differs from its committed numbers in those engines' methods.
# A baseline is those methods remade on the whole run with the changed code, kept under BASELINES/<run>/ with
# baseline.json (the commit that made it, whether the files the run depends on had uncommitted changes, the
# engines, the methods, the environment, and how far the baseline moved from the committed numbers) and moves.csv
# (every field that moved by more than 50 %). Where it exists, compare() checks those methods against it, so a
# later change there fails instead of passing as explained.

BASELINE_JSON = 'baseline.json'
MOVES = 'moves.csv'                     # beside baseline.json: every field moved by more than LARGE
PREVIOUS = 'previous_vs_new.csv'        # beside baseline.json, when an earlier baseline was replaced
# environment parts kept in baseline.json: the readable ones, Python's version and the platform short, and the
# hashes of numpy's and scipy's build configurations (hashes only)
READABLE_ENVIRONMENT = ('python', 'platform', 'numpy-build', 'scipy-build', 'numpy', 'scipy', 'lmfit', 'xraylib',
                        'PyMca5', 'skbeam', 'larch', 'sherpa')
MOVE_COLUMNS = ('file', 'condition', 'method', 'field', 'committed', 'new', 'change', 'failed_committed', 'failed_new')
PREVIOUS_COLUMNS = ('file', 'condition', 'method', 'field', 'previous', 'new', 'change')


class BaselineRefused(ValueError):
    """make_baseline will not replace a baseline, or make one from files with uncommitted changes, without force."""


def baseline_folder(run):
    """The folder of the run's post-change baseline (it may not exist)."""
    return ROOT / BASELINES / run.id


def read_baseline(run):
    """The run's baseline.json as a dict, or None when the run has no baseline."""
    p = baseline_folder(run) / BASELINE_JSON
    if not p.is_file():
        return None
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def baseline_methods(run):
    """The methods a baseline of ``run`` remakes: those of its own list whose engine its ``changed_since``
    names, in its order. A ValueError when it has no ``changed_since`` or its tool takes no method list."""
    if not run.changed_since:
        raise ValueError('%s has no changed_since entry: its committed numbers are its baseline' % run.id)
    if not can_slice(run)[1]:
        raise ValueError('%s: its tool takes no method list, so a baseline of only the changed engines cannot be '
                         'made' % run.id)
    changed = changed_engines(run)
    return [m for m in run.methods if _engine(m) in changed]


def head_commit():
    """The short hash of the repository's HEAD."""
    done = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=str(ROOT), capture_output=True, text=True,
                          check=True)
    return done.stdout.strip()


def uncommitted(paths):
    """Those of ``paths`` (repository-relative) with changes git has not committed."""
    done = subprocess.run(['git', 'status', '--porcelain', '--'] + list(paths), cwd=str(ROOT),
                          capture_output=True, text=True)
    return [line[3:] for line in done.stdout.splitlines() if line.strip()] if done.returncode == 0 else []


def _is_ancestor(a, b):
    """True when commit ``a`` is an ancestor of commit ``b`` (git merge-base --is-ancestor); False when git cannot
    tell (an unknown commit)."""
    done = subprocess.run(['git', 'merge-base', '--is-ancestor', a, b], cwd=str(ROOT), capture_output=True)
    return done.returncode == 0


def newer_changes(run, commit):
    """The commits of the run's ``changed_since`` that are newer than ``commit`` (it is their ancestor and not
    them), in the run's order."""
    out = []
    for _, c, _ in run.changed_since:
        if c not in out and not c.startswith(commit) and not commit.startswith(c) and _is_ancestor(commit, c):
            out.append(c)
    return out


def _looks_like_path(text):
    return any('\\' in w or '/' in w[:1] or (len(w) > 1 and w[1] == ':') for w in text.split())


def short_environment(env):
    """``env`` with Python's version cut to its number ('3.12.16') and the platform to its system and release
    ('Windows-11'); every other part as it is."""
    out = dict(env)
    if out.get('python'):
        out['python'] = out['python'].split()[0]
    if out.get('platform'):
        out['platform'] = '-'.join(out['platform'].split('-')[:2])
    return out


def readable_environment(fingerprint=None, run=None):
    """The fingerprint's readable parts as a dict: Python's version and the platform (short), the hashes of
    numpy's and scipy's build configurations, and the libraries' versions. Any other part, and any part that looks
    like a path, are left out. Without ``fingerprint``, that of the run's own environment
    (``environment_fingerprint(run)``; the fitting environment without a run)."""
    fp = environment_fingerprint(run) if fingerprint is None else fingerprint
    out = {}
    for part in fp.split('; '):
        name, _, value = part.partition(' ')
        if name in READABLE_ENVIRONMENT and value and not _looks_like_path(value):
            out[name] = value
    return short_environment(out)


BUILD_WORDS = {'numpy-build': "numpy's build", 'scipy-build': "scipy's build"}


def environment_differences(stored, fingerprint=None, run=None):
    """How the environment a baseline was made in (``stored``, its baseline.json's environment) differs from the
    run's environment here (``run``'s own, ``Run.env``; the fitting environment without a run), one plain phrase
    per part ('numpy 2.5.5 in the baseline, 2.6.0 here'; a build hash only as "numpy's build differs"). Only the
    parts the baseline names are compared; [] when it names none."""
    if not stored:
        return []
    here = readable_environment(fingerprint, run)
    out = []
    for name in READABLE_ENVIRONMENT:
        if name not in stored or here.get(name) == stored[name]:
            continue
        if name in BUILD_WORDS:
            out.append('%s differs' % BUILD_WORDS[name] if name in here else '%s unknown here' % BUILD_WORDS[name])
        else:
            out.append('%s %s in the baseline, %s here' % (name, stored[name], here.get(name, 'unknown')))
    return out


def _rows_of(path, methods):
    return [r for r in _read(path) if r.get('method') in methods] if path.exists() else []


def _field_moves(old_rows, new_rows, keys):
    """(rows on both sides, fields compared, rows on one side only, the fields not equal as (relative change,
    entry)) between two lists of rows keyed on ``keys``; timing fields left out."""
    old, new = _keyed(old_rows, keys), _keyed(new_rows, keys)
    rows = fields = missing = 0
    moved = []
    for k in list(old) + [k for k in new if k not in old]:
        if k not in old or k not in new:
            missing += 1
            continue
        rows += 1
        a, b = old[k], new[k]
        for field in list(a) + [f for f in b if f not in a]:
            if field in keys or field in TIMING:
                continue
            fields += 1
            va, vb = a.get(field, ''), b.get(field, '')
            if va != vb:
                d = dict(condition=k[0], method=k[1], field=field, committed=va, new=vb,
                         failed_committed=a.get('failed', ''), failed_new=b.get('failed', ''))
                moved.append((relative_change(d), d))
    return rows, fields, missing, moved


def _order(t):
    r, d = t
    return (-(r if r is not None else -1.0), d['file'], d['condition'], d['method'], d['field'])


def versus_committed(run, folder=None):
    """How far the baseline in ``folder`` (default: the run's baseline folder) moved from the run's committed
    numbers, in the baseline's methods (those its baseline.json names, else those a fresh baseline would remake).
    Returns (summary, moves): the summary for baseline.json (fields compared, rows compared, rows on one side only,
    how many fields moved by more than 50 %, how many of those from zero, how many changed between a number and
    no number, and the largest finite move), and as rows for moves.csv every move above 50 %, largest first, then
    every field where a number appeared or vanished."""
    folder = Path(folder) if folder is not None else baseline_folder(run)
    meta_path = folder / BASELINE_JSON
    if meta_path.is_file():
        with open(meta_path, encoding='utf-8') as f:
            methods = set(json.load(f).get('methods') or baseline_methods(run))
    else:
        methods = set(baseline_methods(run))
    rows = fields = missing = 0
    moved = []
    for name in SCORE_FILES:
        committed = ROOT / run.folder / name
        if not committed.exists():
            continue
        r, f, m, mv = _field_moves(_rows_of(committed, methods), _rows_of(folder / name, methods), KEYS[name])
        rows, fields, missing = rows + r, fields + f, missing + m
        moved += [(rel, dict(d, file=name)) for rel, d in mv]
    large = sorted(((r, d) for r, d in moved if r is not None and r > LARGE), key=_order)
    finite = [(r, d) for r, d in large if r != float('inf')]
    largest = None
    if finite:
        r, d = finite[0]
        largest = dict(file=d['file'], condition=d['condition'], method=d['method'], field=d['field'],
                       committed=d['committed'], new=d['new'], change=_percent(r))
    flips = sorted((d for r, d in moved if r is None and _number_flip(d)),
                   key=lambda d: (d['file'], d['condition'], d['method'], d['field']))
    summary = dict(fields_compared=fields, rows_compared=rows, rows_missing=missing,
                   moved_over_50_percent=len(large), from_zero=len(large) - len(finite),
                   number_appeared_or_vanished=len(flips), largest=largest)
    moves = [dict(file=d['file'], condition=d['condition'], method=d['method'], field=d['field'],
                  committed=d['committed'], new=d['new'], change=_percent(r),
                  failed_committed=d['failed_committed'], failed_new=d['failed_new']) for r, d in large]
    moves += [dict(file=d['file'], condition=d['condition'], method=d['method'], field=d['field'],
                   committed=d['committed'], new=d['new'], change=_number_flip(d),
                   failed_committed=d['failed_committed'], failed_new=d['failed_new']) for d in flips]
    return summary, moves


def _is_number(v):
    try:
        return Decimal(v).is_finite()
    except (InvalidOperation, TypeError):
        return False


def _number_flip(d):
    """'number appeared' or 'no number' when exactly one side of a field is a finite number, else ''."""
    a, b = _is_number(d['committed']), _is_number(d['new'])
    if a == b:
        return ''
    return 'number appeared' if b else 'no number'



def _write_csv(path, columns, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)      # a types run's files are in sub-folders
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(columns), lineterminator='\n', extrasaction='ignore', restval='')
        w.writeheader()
        w.writerows(rows)


def _write_json(path, meta):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(meta, f, indent=1)
        f.write('\n')


META_ORDER = ('run', 'commit', 'dirty', 'engines', 'methods', 'environment', 'versus_committed')


def summarise_baseline(run):
    """Write versus_committed into the run's baseline.json and moves.csv beside it, from the baseline score files
    already there (nothing is rerun); the environment's Python version and platform are cut short, and a baseline
    that did not record whether its tree was dirty says so (null). Returns the summary. A ValueError when the run
    has no baseline."""
    meta = read_baseline(run)
    if meta is None:
        raise ValueError('%s has no baseline' % run.id)
    folder = baseline_folder(run)
    summary, moves = versus_committed(run, folder)
    meta.setdefault('dirty', None)
    meta['environment'] = short_environment(meta.get('environment') or {})
    meta['versus_committed'] = summary
    meta = dict([(k, meta[k]) for k in META_ORDER if k in meta]
                + [(k, v) for k, v in meta.items() if k not in META_ORDER])
    _write_csv(folder / MOVES, MOVE_COLUMNS, moves)
    _write_json(folder / BASELINE_JSON, meta)
    return summary


def _previous_vs_new(run, previous, folder):
    """Every field that differs between the previous baseline's rows (``previous``: file name -> rows) and the new
    baseline in ``folder``, and every row on one side only, as rows for previous_vs_new.csv."""
    out = []
    for name in SCORE_FILES:
        if name not in previous and not (folder / name).exists():
            continue
        old_rows, new_rows = previous.get(name, []), _rows_of(folder / name, set(baseline_methods(run)))
        keys = KEYS[name]
        old, new = _keyed(old_rows, keys), _keyed(new_rows, keys)
        for k in list(old) + [k for k in new if k not in old]:
            if k not in old or k not in new:
                out.append(dict(file=name, condition=k[0], method=k[1], field='',
                                previous='row' if k in old else 'none', new='row' if k in new else 'none',
                                change='row on one side only'))
        _, _, _, moved = _field_moves(old_rows, new_rows, keys)
        out += [dict(d, file=name, previous=d['committed'], change='' if r is None else _percent(r))
                for r, d in sorted(((r, dict(d, file=name)) for r, d in moved), key=_order)]
    return out


def make_baseline(run, jobs=None, force=False):
    """Remake the run whole (every condition) for the methods of its changed engines (``baseline_methods``) and
    write their score files, filtered to those methods with the committed files' columns, baseline.json and
    moves.csv into ``baseline_folder(run)``. Returns the folder.

    Refused (BaselineRefused, before anything is rerun) unless ``force``:
    - when a baseline exists and the run's ``changed_since`` names no commit newer than the baseline's;
    - when the files the run depends on have uncommitted changes (baseline.json records "dirty").
    When an earlier baseline is replaced, every field that moved from it is written to previous_vs_new.csv."""
    methods = baseline_methods(run)
    engines = sorted(changed_engines(run))
    old = read_baseline(run)
    if old is not None and not force and not newer_changes(run, old.get('commit', '')):
        raise BaselineRefused('%s already has a baseline (commit %s) and its changed_since names no newer commit: '
                              'not remade (use --force to remake it anyway)' % (run.id, old.get('commit')))
    dirty = uncommitted(hash_inputs(run))
    if dirty and not force:
        raise BaselineRefused('%s: files the run depends on have uncommitted changes (%s): no baseline made (use '
                              '--force to make it anyway; baseline.json then records "dirty": true)'
                              % (run.id, ', '.join(dirty)))
    folder, _ = cached_rerun(run, None, methods, jobs)
    folder = Path(folder)
    out = baseline_folder(run)
    keep = set(methods)
    previous = {}
    if out.exists():
        previous = {n: _rows_of(out / n, keep) for n in SCORE_FILES if (out / n).exists()}
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in SCORE_FILES:
        committed = ROOT / run.folder / name
        if not committed.exists():
            continue
        with open(committed, encoding='utf-8', newline='') as f:
            columns = next(csv.reader(f))
        _write_csv(out / name, columns, _rows_of(folder / name, keep))
    if old is not None:
        _write_csv(out / PREVIOUS, PREVIOUS_COLUMNS, _previous_vs_new(run, previous, out))
    meta = dict(run=run.id, commit=head_commit(), dirty=bool(dirty), engines=engines, methods=methods,
                environment=readable_environment(run=run))
    _write_json(out / BASELINE_JSON, meta)
    summarise_baseline(run)
    return out


def baseline_report(run):
    """A baseline's summary in plain lines: its commit, whether its tree was dirty, its environment, and how far it
    moved from the committed numbers (moves.csv lists every move above 50 %). A ValueError without a baseline."""
    meta = read_baseline(run)
    if meta is None:
        raise ValueError('%s has no baseline' % run.id)
    vs = meta.get('versus_committed')
    dirty = {True: 'with uncommitted changes', False: 'clean', None: 'not recorded'}.get(meta.get('dirty'))
    lines = ['%s: baseline made at commit %s (tree %s), engines %s, methods %s.'
             % (run.id, meta.get('commit'), dirty, ', '.join(meta.get('engines', ())),
                ', '.join(meta.get('methods', ())))]
    env = meta.get('environment') or {}
    lines.append('  environment: %s' % (', '.join('%s %s' % (k, v[:12] if k in BUILD_WORDS else v)
                                                  for k, v in env.items()) or 'not recorded'))
    if not vs:
        lines.append('  versus the committed numbers: not written (python -m fitbench baseline %s '
                     '--summarise-only)' % run.id)
        return lines
    lines.append('  versus the committed numbers: %d fields compared on %d rows (%d rows on one side only); %d '
                 'fields moved by more than 50 %% (%d of them from zero).'
                 % (vs['fields_compared'], vs['rows_compared'], vs['rows_missing'], vs['moved_over_50_percent'],
                    vs['from_zero']))
    big = vs.get('largest')
    if big:
        lines.append('  the largest move: %s of %s, %s (%s): committed %s, baseline %s, a change of %s.'
                     % (big['field'], big['condition'], big['method'], FILE_LABELS.get(big['file'], big['file']),
                        big['committed'], big['new'], big['change']))
    if vs['moved_over_50_percent']:
        lines.append('  every move above 50 %%: %s/%s/%s' % (BASELINES_SHOWN, run.id, MOVES))
    return lines


# ---- the comparison --------------------------------------------------------------------------------------------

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
    on both sides; ``files`` the committed score files with rows in the slice, ``left_out`` those without. A
    slice of conditions may name blank ids (the first part of a blanks condition).

    When the run has a post-change baseline (``baseline_folder``), the rows of its methods are compared with the
    baseline's rows instead of the committed ones: their entries carry against='baseline', and ``baseline`` holds
    its commit, engines and ``environment``: how the environment the baseline was made in differs from the one here
    (``environment_differences``, [] when the same; None without a baseline)."""
    conditions = set(conditions) if conditions else None
    methods = set(methods) if methods else None
    new_folder = Path(new_folder)
    res = dict(rows=0, fields=0, equal=0, last_digit=[], differ=[], missing=[], files=[], left_out=[],
               baseline=None)
    base = read_baseline(run)
    based = set(base['methods']) if base else set()
    if base:
        res['baseline'] = dict(commit=base['commit'], engines=list(base['engines']),
                               environment=environment_differences(base.get('environment'), run=run))
    for name in SCORE_FILES:
        old_path = ROOT / run.folder / name
        if not old_path.exists():
            continue
        keys = KEYS[name]
        rows = [r for r in _read(old_path) if r.get('method') not in based]
        base_path = baseline_folder(run) / name
        if based and base_path.exists():
            rows += [r for r in _read(base_path) if r.get('method') in based]
        old = _keyed([r for r in rows if _in_slice(r, keys[0], conditions, methods)], keys)
        res['files' if old else 'left_out'].append(name)
        new_path = new_folder / name
        new = _keyed([r for r in _read(new_path) if _in_slice(r, keys[0], conditions, methods)]
                     if new_path.exists() else [], keys)
        for k in list(old) + [k for k in new if k not in old]:
            where = dict(file=name, condition=k[0], method=k[1])
            if k[1] in based:
                where['against'] = 'baseline'
            if k not in new or k not in old:
                side = ('baseline only' if k[1] in based else 'committed only') if k in old else 'new only'
                res['missing'].append(dict(where, side=side))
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
                if k[1] in based:
                    entry['against'] = 'baseline'
                res['last_digit' if last_digit_apart(va, vb) else 'differ'].append(entry)
    return res


# ---- the quick slice -------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def _engines_of_methods():
    from fitbench.methods import METHODS
    return {m.id: m.engine for m in METHODS}


def _engine(method):
    """The engine id of a method id, or None."""
    return _engines_of_methods().get(method)


def changed_engines(run):
    """The engines the run's ``changed_since`` lists."""
    return {e[0] for e in run.changed_since}


def _first_conditions(run, n=2):
    """The run's first ``n`` conditions, XFNTR curves left out: those of its own list, else the committed score
    files' in order (blank ids for a run sliced by blank)."""
    cv = set(curves(run))
    own = _arg(run.args, '--conditions') or _arg(run.args, '--blanks')
    if own:
        return [c for c in own.split(',') if c not in cv][:n]
    if _filtered(run) and _own_list(run):
        return _own_list(run)[:n]
    out = []
    for name in ('scores.csv', 'zero.csv'):
        p = ROOT / run.folder / name
        if not p.exists():
            continue
        for r in _read(p):
            c = r['condition'].split('|')[0] if _blank_sliced(run) else r['condition']
            if c not in out:
                out.append(c)
                if len(out) == n:
                    return out
    return out


def _quick_methods(run):
    changed = changed_engines(run)
    if not changed:
        return [m for m in QUICK_METHODS if m in run.methods][:3] or list(run.methods[:1])
    out = []
    for eng in QUICK_ENGINES + tuple(sorted({_engine(m) for m in run.methods} - set(QUICK_ENGINES) - {None})):
        if eng in changed:
            continue
        m = next((m for m in run.methods if _engine(m) == eng), None)
        if m:
            out.append(m)
    out = out[:2]
    # the one changed method: the reader's line fit where the reader changed (its known large moves are there),
    # else the cheapest changed method
    one = ([m for m in READER_LINE_FIT if m in run.methods and _engine(m) in changed]
           or [m for m in QUICK_METHODS if m in run.methods and _engine(m) in changed]
           or [m for m in run.methods if _engine(m) in changed])
    return out + one[:1]


def quick_slice(run):
    """The quick check's slice of a run: (conditions, methods), None where the tool takes no slice of that kind.

    Conditions: the run's first and third (a condition not at the head of the list, so that seeding by place in
    the full design is exercised), and its first XFNTR curve where it has curves. A run with --seed-index filtered
    numbers its draws by place in the asked-for list, so it keeps a leading slice (its first two). A blanks-bench
    stage of xrf_tune.py reruns every method, so it takes one blank: the third (tuning_blanks_tune, filtered: the
    first of TUNE_BLANKS).

    Methods: in a run with ``changed_since``, up to two from engines that did not change (XeRay, PyMca, ...), then
    at most one changed method: where the reader changed, its line fit (the first of READER_LINE_FIT in the run;
    window only when it has none), since the reader's large known moves are there; otherwise up to three of the
    cheapest (window, p1, xeray), else the first. For the blanks runs the first and third blanks are E10-k and
    E9.2-a, so the slice holds E10-k, the blank whose condition moved most."""
    conds_ok, methods_ok = can_slice(run)
    conds = None
    if conds_ok:
        filtered = _filtered(run)
        first = _first_conditions(run, 3)
        if run.tool == R.TUNE_TOOL and _blank_sliced(run):
            conds = first[:1] if filtered else first[2:3]
        else:
            conds = first[:2] if filtered else first[:1] + first[2:3]
        cv = curves(run)
        if cv:
            if filtered:
                cv = [c for c in (_own_list(run) or cv) if c in cv] or cv
            conds.append(cv[0])
    methods = _quick_methods(run) if methods_ok else None
    return conds, methods


def describe_slice(run, conditions, methods):
    """The slice in words."""
    blanks = _blank_sliced(run)
    c = ('%s %s' % ('blanks' if blanks else 'conditions', ', '.join(conditions)) if conditions
         else 'every condition')
    m = 'methods %s' % ', '.join(methods) if methods else 'every method'
    return '%s; %s' % (c, m)


# ---- what explains a difference, and the exit rule -------------------------------------------------------------

def _explaining_engines(run, res):
    """The engines whose differences are explained: those ``changed_since`` lists, less those compared against a
    baseline (a difference from the baseline is not explained by the change it was made after)."""
    based = set((res.get('baseline') or {}).get('engines') or ())
    return changed_engines(run) - based


def explained(run, res):
    """The differences and rows missing of ``res`` split by whether ``run.changed_since`` explains them: a
    difference in a method of an engine whose code changed after the run is expected, unless that engine was
    compared against a post-change baseline. A missing row is never explained. Returns (explained, unexplained)
    lists of differ/missing entries."""
    changed = _explaining_engines(run, res)
    ex, un = [], []
    for d in res['differ']:
        (ex if _engine(d['method']) in changed and d.get('against') != 'baseline' else un).append(d)
    return ex, un + list(res['missing'])


def verdict(run, res):
    """The exit rule: the check fails on any unexplained difference, any missing row, and any field one unit
    apart in the last digit in an engine ``changed_since`` does not list or that was compared against a baseline
    (the same code and draws should print the same text; the page calls such a field "last digit, unchanged
    engine"). Returns a dict of explained, unexplained and nondeterministic entries (the last of those fields), and
    failures (their count)."""
    ex, un = explained(run, res)
    changed = _explaining_engines(run, res)
    nondet = [d for d in res['last_digit']
              if _engine(d['method']) not in changed or d.get('against') == 'baseline']
    return dict(explained=ex, unexplained=un, nondeterministic=nondet, failures=len(un) + len(nondet))


def relative_change(d):
    """|new - committed| / |committed| of a field, inf from zero; None when either is not a finite number."""
    try:
        a, b = Decimal(d['committed']), Decimal(d['new'])
    except (InvalidOperation, KeyError):
        return None
    if not (a.is_finite() and b.is_finite()):
        return None
    if a == 0:
        return None if b == 0 else float('inf')
    return float(abs(b - a) / abs(a))


LAST_DIGIT_UNCHANGED = 'last digit, unchanged engine'


def result_row(run, res, words):
    """One run's row of the quick check (for the page and the exit code), from its comparison."""
    v = verdict(run, res)
    changes = [(relative_change(d), d) for d in v['explained']]
    changes = sorted(((r, d) for r, d in changes if r is not None),
                     key=lambda t: (-t[0], t[1]['file'], t[1]['condition'], t[1]['method'], t[1]['field']))
    hit = {_engine(d['method']) for d in v['explained']}
    def kind(d, word):
        return word + (' from the baseline' if d.get('against') == 'baseline' else '')
    reasons = ([dict(d, kind='row missing' if 'side' in d else kind(d, 'differs')) for d in v['unexplained']]
               + [dict(d, kind=kind(d, LAST_DIGIT_UNCHANGED)) for d in v['nondeterministic']])
    base = res.get('baseline') or None
    based = set(base['engines']) if base else set()
    return dict(run=run.id, reasons=reasons[:REASONS], more_reasons=max(0, len(reasons) - REASONS), slice=words, files=[FILE_LABELS[n] for n in res.get('files', ())],
                left_out=[FILE_LABELS[n] for n in res.get('left_out', ())], rows=res['rows'], fields=res['fields'],
                equal=res['equal'], last_digit=len(res['last_digit']), differ=len(res['differ']),
                missing=len(res['missing']), explained=len(v['explained']), unexplained=len(v['unexplained']),
                nondeterministic=len(v['nondeterministic']), failures=v['failures'],
                largest=dict(changes[0][1], rel=changes[0][0]) if changes else None,
                large=[dict(d, rel=r) for r, d in changes if r > LARGE],
                why=['%s (%s): %s' % e for e in run.changed_since if e[0] in hit],
                baseline=dict(commit=base['commit'], engines=sorted(based),
                              environment=list(base.get('environment') or ())) if base else None,
                no_baseline=sorted(changed_engines(run) - based))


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


# ---- the page --------------------------------------------------------------------------------------------------

def _percent(rel):
    """A relative change in percent with two significant digits (1e-5 -> '0.001 %', 12.34 -> '1,200 %');
    trailing zeros after the point are dropped."""
    if rel == float('inf'):
        return 'from zero'
    pct = 100 * rel
    if pct == 0:
        return '0 %'
    d = Decimal(repr(pct))
    places = 1 - d.adjusted()                    # decimal places that keep two significant digits
    v = round(d, places)
    if v.adjusted() > d.adjusted():              # rounding up added a digit (9.96 -> 10)
        places -= 1
        v = round(d, places)
    if places <= 0:
        return '{:,.0f} %'.format(v)
    return '{:f}'.format(v).rstrip('0').rstrip('.') + ' %'


def _change_words(d):
    return ('%s of %s, %s (%s): committed %s, new %s, a change of %s'
            % (d['field'], d['condition'], d['method'], FILE_LABELS.get(d['file'], d['file']), d['committed'],
               d['new'], _percent(d['rel'])))


def _cell(text):
    return str(text).replace('|', '\\|')


def _reasons_section(checked):
    """The section listing why each run fails: its unexplained differences, missing rows and fields one unit
    apart in the last digit in an unchanged engine, at most REASONS per run."""
    rows = [r for r in checked if r.get('reasons')]
    if not rows:
        return []
    out = ['', '## Why a run fails', '',
           'Every unexplained difference, missing row and field one unit apart in the last digit in an unchanged '
           'engine, at most %d per run. "differs": a difference no `changed_since` entry explains; "differs from '
           'the baseline": a difference from the run\'s post-change baseline, whose value stands in the committed '
           'column; "last digit, unchanged engine": one unit apart in the last digit in an engine that did not '
           'change (or that was compared against a baseline); "row missing": a row on one side only.' % REASONS,
           '', '| run | file | condition | method | field | committed | new | why |', '|---|---|---|---|---|---|---|---|']
    for r in rows:
        for d in r['reasons']:
            if d['kind'] == 'row missing':
                old, new = ('none', 'row') if d['side'] == 'new only' else ('row', 'none')
                why, field = 'row missing (%s)' % d['side'], ''
            else:
                old, new, why, field = d['committed'], d['new'], d['kind'], d['field']
            out.append('| %s |' % ' | '.join(_cell(x) for x in (
                r['run'], FILE_LABELS.get(d['file'], d['file']), d['condition'], d['method'], field, old, new, why)))
    more = [r for r in rows if r.get('more_reasons')]
    if more:
        out.append('')
        out += ['- %s: and %d more.' % (r['run'], r['more_reasons']) for r in more]
    return out


def _baselines_section(checked):
    """Per run made before a change to some engines' code: which engines were compared against a post-change
    baseline and from which commit, and which had none (their differences are explained)."""
    rows = [r for r in checked if r.get('baseline') or r.get('no_baseline')]
    if not rows:
        return []
    out = ['', '## Baselines', '',
           'A run made before a change to some engines\' code is compared, in those engines\' methods, with a '
           'post-change baseline where one exists (`python -m fitbench baseline RUN` remakes those methods on the '
           'whole run and keeps them under `%s/<run>/`). A difference from the baseline is not explained. An '
           'engine without a baseline is compared with the committed numbers, and its differences are explained.'
           % BASELINES_SHOWN, '']
    for r in rows:
        parts = []
        if r.get('baseline'):
            parts.append('%s compared against the baseline made at commit %s'
                         % (', '.join(r['baseline']['engines']), r['baseline']['commit']))
            if r['baseline'].get('environment'):
                parts.append('compared in a different environment: %s' % ', '.join(r['baseline']['environment']))
        if r.get('no_baseline'):
            parts.append('%s: no baseline (differences explained)' % ', '.join(r['no_baseline']))
        out.append('- %s: %s.' % (r['run'], '; '.join(parts)))
    return out


EXIT_RULE = ('`python -m fitbench check-quick` (and `check`) exits with 1 when it finds any of these, and with 0 '
             'otherwise: a difference that no `changed_since` entry explains; a difference from a post-change '
             'baseline (never explained); a row missing on either side (a missing row is never explained); a '
             'field one unit apart in the last digit in an engine that `changed_since` does not list or that was '
             'compared against a baseline (the same code and the same draws should print the same text); a tool '
             'that fails to run.')


def reproduction_page(results, large_limit=20, cached=True):
    """docs/studies/fitbench/reproduction.md from the quick check's results: one dict per run, from
    ``result_row``, or run and skipped (the reason), or run and error (the error's first line). ``cached``
    false: the fitting environment could not be read in full, so nothing was cached (said once)."""
    out = ['# Fitbench: the quick reproduction check', '',
           'Written by `python -m fitbench check-quick`. Each public run was remade on a small slice through the '
           'tool and arguments recorded in its run entry, and the new score files were compared with the '
           'committed ones, row by row and field by field. The slice: the run\'s first and third conditions '
           '(the third, not at the head of the list, checks that a condition\'s draws are seeded by its place '
           'in the full design), and its first XFNTR curve where it has curves; with every replicate of those. '
           'A run that numbers its draws by place in the asked-for list (`--seed-index filtered`) keeps a '
           'leading slice. A stage of xrf_tune.py takes no method list, so all its methods are rerun; on the '
           'real blanks it is remade on one blank. Methods: in a run made before a change to some engines\' '
           'code, up to two methods of engines that did not change, then at most one changed method (where the '
           'reader changed, its line fit, which holds its large known moves; window only when the run has no '
           'line fit); otherwise up to three of the cheapest. A private run whose files are here and whose tool '
           'takes no slice of conditions is remade whole; elsewhere it is not checked.', '',
           'Timing fields are left out. "Equal" counts fields that are the same text; "last digit" counts '
           'fields one unit apart in the last printed digit (the tools print six significant digits); "differ" '
           'counts every other field that is not the same; "last digit, unchanged engine" counts the fields one '
           'unit apart in the last digit in an engine whose code did not change (or that was compared against a '
           'baseline); it is not run-to-run randomness, since two fresh reruns agree. A run made before a change '
           'to an engine\'s code '
           'says so in its entry (`changed_since`: the engine, the commit and why): its differences in that '
           'engine\'s methods are expected and counted apart ("explained"), unless the run has a post-change '
           'baseline of that engine, which those methods are then compared with instead (see Baselines).', '',
           'The exit rule: ' + EXIT_RULE, '',
           '| run | slice | files compared | rows | fields | equal | last digit | last digit, unchanged engine | '
           'differ (explained) | differ (unexplained) | rows missing |',
           '|---|---|---|---|---|---|---|---|---|---|---|']
    if not cached:
        out[-2:-2] = [NOT_CACHED[0].upper() + NOT_CACHED[1:] + '.', '']
    skipped = [r for r in results if r.get('skipped')]
    errors = [r for r in results if r.get('error')]
    checked = [r for r in results if not r.get('skipped') and not r.get('error')]
    for r in results:
        if r.get('skipped'):
            continue
        if r.get('error'):
            out.append('| %s | not compared: %s | | | | | | | | | |' % (r['run'], r['error']))
            continue
        out.append('| %s | %s | %s | %d | %d | %d | %d | %d | %d | %d | %d |'
                   % (r['run'], r['slice'], ', '.join(r.get('files') or ()) or 'none', r['rows'], r['fields'],
                      r['equal'], r['last_digit'], r.get('nondeterministic', 0), r.get('explained', 0),
                      r['differ'] - r.get('explained', 0), r['missing']))

    def fails(r):
        return r.get('failures', r.get('unexplained', r['differ'] + r['missing']))
    bad = [r['run'] for r in checked if fails(r)]
    good = [r for r in checked if not fails(r)]
    near = [r['run'] for r in good if r['last_digit']]
    matched = [r['run'] for r in good if r.get('baseline')]
    matched_words = (' %s %s its baseline in the methods of its changed engines.'
                     % (', '.join(matched), 'matches' if len(matched) == 1 else 'each match') if matched else '')
    out.append('')
    if bad:
        out.append('Not reproduced: %s. Every other run checked gave the committed numbers (where it has a '
                   'post-change baseline, it matches its baseline in those methods), or differs only where its '
                   '`changed_since` explains it%s.%s'
                   % (', '.join(bad), ' (some fields one unit apart in the last digit: %s)' % ', '.join(near)
                      if near else '', matched_words))
    elif checked:
        exact = [r['run'] for r in checked if not (r['differ'] or r['missing'] or r['last_digit'])]
        with_ex = [r['run'] for r in checked if r.get('explained')]
        out.append('No unexplained difference. Exactly the committed numbers (or its baseline where it has one): '
                   '%s. Explained differences (and fields one unit apart in the last digit) only: %s.%s'
                   % (', '.join(exact) or 'none', ', '.join(sorted(set(with_ex) | set(near))) or 'none',
                      matched_words))
    else:
        out.append('No run was checked.')
    if errors:
        out += ['', 'A tool failed to run: %s.' % ', '.join(r['run'] for r in errors)]
    out += _reasons_section(checked)

    with_largest = [r for r in checked if r.get('largest')]
    if with_largest:
        out += ['', '## The largest explained changes', '',
                'Per run, the largest relative change among its explained differences, |new - committed| / '
                '|committed|. An explained change above %d %% may still be a fault, not only the code change '
                'named; each one is listed by name below the largest, marked large, to look at.'
                % round(100 * LARGE), '']
        out += ['- %s: %s.' % (r['run'], _change_words(r['largest'])) for r in with_largest]
        large = [(r['run'], d) for r in with_largest for d in r.get('large', ())]
        out.append('')
        if large:
            for r in with_largest:
                ds = r.get('large', ())
                out += ['- large: to look at: %s, %s.' % (r['run'], _change_words(d)) for d in ds[:large_limit]]
                if len(ds) > large_limit:
                    out.append('- large: to look at: %s, and %d more.' % (r['run'], len(ds) - large_limit))
        else:
            out.append('No explained change is above %d %%.' % round(100 * LARGE))
    why = list(dict.fromkeys(w for r in checked if r.get('explained') for w in (r.get('why') or ())))
    if why:
        out += ['', '## What explains them', '']
        out += ['- %s' % w for w in why]
    out += _baselines_section(checked)

    out += ['', '## Not compared', '']
    if skipped or errors:
        out.append('Runs not checked:')
        out.append('')
        out += ['- %s: %s.' % (r['run'], r['skipped'].rstrip('.')) for r in skipped]
        out += ['- %s: the tool failed (%s).' % (r['run'], r['error'].rstrip('.')) for r in errors]
        out.append('')
    left = [r for r in checked if r.get('left_out')]
    if left:
        out.append('Score files the slice left out:')
        out.append('')
        out += ['- %s: %s.' % (r['run'], ', '.join(r['left_out'])) for r in left]
        out.append('')
    whole = [r['run'] for r in checked if r.get('whole')]
    if whole:
        out.append('Every other run: only its slice was compared, its other conditions, curves and methods were '
                   'not. Checked whole: %s.' % ', '.join(whole))
    else:
        out.append('Only each run\'s slice was compared: its other conditions, curves and methods were not. No '
                   'whole run has been checked.')
    return '\n'.join(out) + '\n'
