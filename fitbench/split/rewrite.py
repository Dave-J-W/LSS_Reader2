"""The rewrite after the extraction: the imports and paths of the new layout, made in one commit.

    python fitbench/split/rewrite.py <extracted repository> --lss <LSS_Reader2 checkout> [--lss-rev REV] [--no-commit]
                            [--commit-map FILE]

Run it once, in the repository that ``git filter-repo --paths-from-file fitbench/split/paths.txt`` made. The history keeps
the old files; this one commit makes the move:

1. **Imports become package imports**, in fitbench/, engines/, synthetic/ and tests/ (never in reader_core/,
   the pinned copy): ``import xrf_shootout as xs`` -> ``from engines import xrf_shootout as xs``,
   ``from lss_core import ...`` -> ``from reader_core import ...``; ``import synth`` in synthetic/ -> a relative
   import. Every ``sys.path`` insertion that served the old imports is removed; the packages are found from the
   repository root (pytest's ``pythonpath``, ``pip install -e .``, ``python -m engines.<tool>``, or the
   runner's PYTHONPATH).
2. **Paths follow the layout**: tests/tools/ -> engines/, tests/synthetic/ -> synthetic/,
   tests/reference/mca_scatter -> data/mca_scatter, lss_core -> reader_core; and the file-relative roots of the
   tools, one folder shallower than before. The same path words are rewritten in the committed results and
   pages under docs/studies/ (the record names the tools by the paths they now have); the spec, plans and notes
   are left as written.
3. **A few sites by hand** (``EDITS``): each must match, or the rewrite stops and says which; a later
   LSS_Reader2 that moved such a line needs the edit updated, never skipped.
4. **New files**: engines/__init__.py, tests/conftest.py, pyproject.toml, README.md, .gitignore,
   scripts/sync_reader_core.py, tests/test_reader_core_pin.py, and reader_core/PINNED.md, written by the sync
   script from the LSS_Reader2 commit the extraction was made from (``--lss-rev``; by default the commit
   filter-repo's commit-map gives for HEAD).
   The LSS_Reader2 commit ids that the code and the record name (a run's ``changed_since``, a baseline's
   commit) become the new history's ids, by filter-repo's commit-map.
5. **A check**: no ``tests/tools``, ``lss_core`` or ``sys.path.insert`` is left in the code, and no file of the
   new repository holds a local path of this machine.

It prints what it changed, per rule, and commits (``--no-commit``: leaves the changes staged).
"""
import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE_DIRS = ('fitbench', 'engines', 'synthetic', 'tests')
RECORD_DIRS = ('docs/studies', 'docs/comparisons_data')
RECORD_SUFFIXES = ('.md', '.csv', '.json', '.txt', '.html')
TOOLS = ('xrf_[a-z0-9_]+', 'mca_scatter', 'mca_fit_gauntlet')
TOOL = '(?:%s)' % '|'.join(TOOLS)

# ---- 1. imports ----------------------------------------------------------------------------------------------
IMPORT_RULES = [
    # import xrf_shootout as xs  /  import xrf_trend   (one module per line, as the tools write them)
    ('import a tool', re.compile(r'^([ \t]*)import (%s)\b(?!\.)' % TOOL, re.M), r'\1from engines import \2'),
    # from xrf_template import resample
    ('from a tool', re.compile(r'^([ \t]*)from (%s) import ' % TOOL, re.M), r'\1from engines.\2 import '),
    ('from lss_core', re.compile(r'^([ \t]*)from lss_core(\.| )', re.M), r'\1from reader_core\2'),
    ('import lss_core', re.compile(r'^([ \t]*)import lss_core\b', re.M), r'\1import reader_core'),
]
SYNTHETIC_RULES = [
    ('import synth (synthetic/)', re.compile(r'^import synth$', re.M), 'from . import synth'),
]

# ---- sys.path insertions -------------------------------------------------------------------------------------
SYS_PATH_RULES = [
    # for _p in (...):\n    if _p not in sys.path:\n        sys.path.insert(0, _p)
    ('a loop over sys.path', re.compile(
        r'^([ \t]*)for (\w+) in [^\n]*:\n\1[ \t]+if \2 not in sys\.path:\n\1[ \t]+sys\.path\.insert\(0, \2\)\n',
        re.M), ''),
    # if x not in sys.path:\n    sys.path.insert(0, x)
    ('an if around sys.path', re.compile(
        r'^([ \t]*)if ([^\n]+?) not in sys\.path:\n\1[ \t]+sys\.path\.insert\(0, \2\)\n', re.M), ''),
    # only an insertion of the repository's own folders (a root, tests/, tests/tools/, the file's folder); one
    # that puts a private bundle's folder on the path for its own loader (``sys.path.insert(0, folder)``) stays
    ('a sys.path.insert line', re.compile(
        r'^[ \t]*sys\.path\.insert\(0, (?=[^\n]*(?:HERE|ROOT|REPO|__file__|getcwd|\'tests\'|\'tools\'))[^\n]*\)'
        r'[ \t]*(#[^\n]*)?\n', re.M), ''),
    ("a test's syspath_prepend", re.compile(r'^[ \t]*monkeypatch\.syspath_prepend\([^\n]*\)[ \t]*\n', re.M), ''),
]

# ---- 2. paths ------------------------------------------------------------------------------------------------
PATH_RULES = [
    ('tests/tools/ -> engines/', re.compile(r'tests/tools/'), 'engines/'),
    ("'tests', 'tools' -> 'engines'", re.compile(r"'tests',\s*'tools'"), "'engines'"),
    ("/ 'tests' / 'tools' -> / 'engines'", re.compile(r"/ 'tests' / 'tools'"), "/ 'engines'"),
    ('tests/tools -> engines', re.compile(r'tests/tools\b'), 'engines'),
    ('tests/synth.py -> synthetic/synth.py', re.compile(r'tests/synth\.py'), 'synthetic/synth.py'),
    ('tests/synthetic -> synthetic', re.compile(r'tests/synthetic\b'), 'synthetic'),
    ('tests/reference/mca_scatter -> data/mca_scatter', re.compile(r'tests/reference/mca_scatter'),
     'data/mca_scatter'),
    ("'tests', 'reference', 'mca_scatter' -> 'data', 'mca_scatter'",
     re.compile(r"'tests',\s*'reference',\s*'mca_scatter'"), "'data', 'mca_scatter'"),
    ('lss_core -> reader_core', re.compile(r'\blss_core\b'), 'reader_core'),
]
# the tools' roots, computed from their own file: one folder shallower (tests/tools/x.py -> engines/x.py)
ENGINE_ROOT_RULES = [
    ('a root three folders up', re.compile(
        r'os\.path\.dirname\(os\.path\.dirname\(os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)\)'),
     'os.path.dirname(os.path.dirname(os.path.abspath(__file__)))'),
    ('a root two folders above HERE', re.compile(r'\b(_?ROOT) = os\.path\.dirname\(os\.path\.dirname\((_?HERE)\)\)'),
     r'\1 = os.path.dirname(\2)'),
]

# ---- 3. sites by hand: (file, old, new, why) -----------------------------------------------------------------
EDITS = [
    ('fitbench/runner.py', "IMPORT_ROOTS = ('', 'tests', 'engines')", "IMPORT_ROOTS = ('',)",
     'every module is imported as a package from the root'),
    ('fitbench/runner.py', "# where the tools find the modules they import (each puts these on sys.path)",
     "# where the tools' imports are found: the repository root (package imports)",
     'the comment of the line above'),
    ('fitbench/runner.py', "def _environment(run):\n    env = dict(os.environ)\n",
     "def _environment(run):\n    env = dict(os.environ)\n"
     "    # the packages (fitbench, engines, synthetic, reader_core) are imported from the repository root\n"
     "    env['PYTHONPATH'] = os.pathsep.join([str(ROOT)] + [p for p in env.get('PYTHONPATH', '').split(os.pathsep)\n"
     "                                                       if p])\n",
     'a tool run as a script finds the packages'),
    ('fitbench/grid.py', '    """The tools\' modules importable and their relative paths found (they are run from the '
     'repository root)."""\n    from fitbench import ROOT\n    here = os.getcwd()\n',
     '    """The tools\' relative paths found (they are run from the repository root)."""\n'
     '    from fitbench import ROOT\n    here = os.getcwd()\n', 'the import roots are gone'),
    ('engines/xrf_recommend.py', "for name in ('xrf_tune', '__main__', '__mp_main__'):",
     "for name in ('engines.xrf_tune', '__main__', '__mp_main__'):", 'the module is engines.xrf_tune'),
    ('tests/test_xrf_blank_need.py', "__module__ == 'xrf_template_source'",
     "__module__ == 'engines.xrf_template_source'", 'the module is engines.xrf_template_source'),
    ('tests/test_xrf_tune_knobs.py', "importlib.import_module('xrf_tune')",
     "importlib.import_module('engines.xrf_tune')", 'the module is engines.xrf_tune'),
    ('tests/test_xrf_sherpa.py', "pytest.importorskip('xrf_template_source')",
     "pytest.importorskip('engines.xrf_template_source')", 'the module is engines.xrf_template_source'),
    ('tests/test_fitbench_adapters.py', "TOOLS = Path(__file__).resolve().parent / 'tools'",
     "TOOLS = Path(__file__).resolve().parent.parent / 'engines'", 'the tools are in engines/'),
    ('tests/test_xrf_recommend.py', "TOOLS = Path(__file__).resolve().parent / 'tools'",
     "TOOLS = Path(__file__).resolve().parent.parent / 'engines'", 'the tools are in engines/'),
    # the scan of the tools' imports reads 'from engines import x as y' as the plain import of x it was
    ('tests/test_fitbench_adapters.py',
     "            elif isinstance(n, ast.ImportFrom):\n                for a in n.names:\n"
     "                    local[a.asname or a.name] = (n.module, a.name)\n",
     "            elif isinstance(n, ast.ImportFrom) and n.module == 'engines':\n                for a in n.names:\n"
     "                    local[a.asname or a.name] = (a.name, None)\n"
     "            elif isinstance(n, ast.ImportFrom):\n                for a in n.names:\n"
     "                    module = n.module[len('engines.'):] if (n.module or '').startswith('engines.') else n.module\n"
     "                    local[a.asname or a.name] = (module, a.name)\n",
     'the package import names the same module'),
    ('tests/test_fitbench_adapters.py',
     "    top = {a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names}\n",
     "    top = {a.name for n in tree.body if isinstance(n, ast.Import)\n"
     "           or (isinstance(n, ast.ImportFrom) and n.module == 'engines') for a in n.names}\n",
     'a top-level import of a tool is from engines'),
    ('tests/test_mca_scatter.py', "BLANKS = os.path.join(HERE, 'reference', 'mca_scatter')",
     "BLANKS = os.path.join(os.path.dirname(os.path.abspath(HERE)), 'data', 'mca_scatter')",
     'the blanks are in data/'),
    # Pillow is needed only by the older writers' image functions, never by the generators the bench imports
    ('synthetic/synth.py', '\nfrom PIL import Image\n',
     '\ntry:\n    from PIL import Image          # only the Pilatus image writers need it\nexcept ImportError:'
     '      # pragma: no cover\n    Image = None\n', 'Pillow is not a dependency of the bench'),
]

NEW_FILES = {
    'engines/__init__.py': '"""The tools that run each method over the data (run one as python -m engines.<tool>)."""\n',
    '.gitignore': '__pycache__/\n*.pyc\n.pytest_cache/\n.fitbench_cache/\n*.egg-info/\nbuild/\ndist/\n'
                  '# private data are never committed\nsample_data/\n',
}
COPIED = {'conftest.py': 'tests/conftest.py', 'pyproject.toml': 'pyproject.toml', 'README_repo.md': 'README.md',
          'sync_reader_core.py': 'scripts/sync_reader_core.py',
          'test_reader_core_pin.py': 'tests/test_reader_core_pin.py'}

# ---- 5. what must not be left --------------------------------------------------------------------------------
LEFT = [('tests/tools', re.compile(r'tests/tools|\'tests\',\s*\'tools\'')),
        ('lss_core', re.compile(r'\blss_core\b')),
        ('sys.path.insert', re.compile(r'sys\.path\.insert\(0, (?!folder\))|syspath_prepend'))]

# ---- 2b. commit ids: LSS_Reader2's, named in the code and the record, become the new history's ------------------
COMMIT_DIRS = ('fitbench', 'engines', 'synthetic', 'tests', 'docs/studies', 'docs/comparisons_data')
COMMIT_SUFFIXES = ('.py', '.md', '.csv', '.json', '.txt')
HEX = re.compile(r'(?<![0-9A-Za-z_])([0-9a-f]{7,40})(?![0-9A-Za-z_])')


def commit_map(path):
    """{old full id: new full id, or None for a commit the extraction dropped} of filter-repo's commit-map."""
    out = {}
    for line in Path(path).read_text().splitlines()[1:]:
        old, _, new = line.strip().partition(' ')
        new = new.strip()
        out[old] = new if new and set(new) != {'0'} else None
    return out


def remap_commits(root, cmap, counts):
    """Replace each abbreviated LSS_Reader2 commit id with the same-length prefix of its new id. A token is taken
    as a commit only when it is the prefix of exactly one old commit and has a digit and a letter; a commit that
    the extraction dropped (it touched none of the kept paths) is left as it is and counted."""
    olds = sorted(cmap)
    import bisect

    def lookup(tok):
        i = bisect.bisect_left(olds, tok)
        hits = []
        while i < len(olds) and olds[i].startswith(tok) and len(hits) < 2:
            hits.append(olds[i])
            i += 1
        return hits[0] if len(hits) == 1 else None

    touched = set()
    for p in _files(root, COMMIT_DIRS, COMMIT_SUFFIXES):
        old = _read(p)

        def sub(m):
            tok = m.group(1)
            if not (re.search('[0-9]', tok) and re.search('[a-f]', tok)):
                return tok
            full = lookup(tok)
            if full is None:
                return tok
            if cmap[full] is None:
                counts['an LSS_Reader2 commit id of a dropped commit, left'] = \
                    counts.get('an LSS_Reader2 commit id of a dropped commit, left', 0) + 1
                return tok
            counts['an LSS_Reader2 commit id, renamed'] = counts.get('an LSS_Reader2 commit id, renamed', 0) + 1
            return cmap[full][:len(tok)]
        text = HEX.sub(sub, old)
        if text != old:
            _write(p, text)
            touched.add(p.relative_to(root).as_posix())
    return touched
def local_paths(root):
    """This machine's own paths, as they could be written in a file: the home folder and the repository, with
    either slash, and as Git Bash writes them (/c/...). Lower case; the check is case-blind."""
    out = set()
    for p in (os.path.expanduser('~'), str(Path(root).resolve()), sys.prefix, sys.base_prefix):
        p = p.lower().rstrip('\\/')
        if len(p) < 6:
            continue
        fwd = p.replace('\\', '/')
        out |= {p, fwd, p.replace('\\', '\\\\')}
        if re.match(r'^[a-z]:/', fwd):
            out.add('/' + fwd[0] + fwd[2:])
    return sorted(out)


def _apply(text, rules, counts):
    for name, pat, repl in rules:
        text, n = pat.subn(repl, text)
        if n:
            counts[name] = counts.get(name, 0) + n
    return text


def _files(root, dirs, suffixes):
    for d in dirs:
        for p in sorted((root / d).rglob('*')):
            if p.is_file() and p.suffix in suffixes and '__pycache__' not in p.parts:
                yield p


_CRLF = set()


def _read(p):
    """The text with LF line ends (a checkout with core.autocrlf has CRLF; _write puts them back)."""
    data = p.read_bytes()
    if b'\r\n' in data:
        _CRLF.add(p)
    return data.decode('utf-8').replace('\r\n', '\n')


def _write(p, text):
    if p in _CRLF:
        text = text.replace('\n', '\r\n')
    p.write_bytes(text.encode('utf-8'))


def _git(root, *args, check=True):
    return subprocess.run(['git', '-C', str(root)] + list(args), capture_output=True, text=True, check=check)


def lss_commit_of_head(root, cmap):
    """The LSS_Reader2 commit HEAD was made from, by filter-repo's commit-map, or None."""
    head = _git(root, 'rev-parse', 'HEAD').stdout.strip()
    if not cmap.is_file():
        return None
    for line in cmap.read_text().splitlines():
        old, _, new = line.partition(' ')
        if new.strip() == head:
            return old
    return None


def _sync_module():
    spec = importlib.util.spec_from_file_location('sync_reader_core', HERE / 'sync_reader_core.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rewrite(root, lss, lss_rev=None, commit=True, cmap_path=None):
    root = Path(root).resolve()
    for d in CODE_DIRS + ('reader_core',):
        if not (root / d).is_dir():
            raise SystemExit('%s/ is missing: run the extraction (fitbench/split/paths.txt) first' % d)
    if (root / 'engines' / '__init__.py').exists():
        raise SystemExit('engines/__init__.py exists: the rewrite has already run here')
    cmap_path = Path(cmap_path) if cmap_path else root / '.git' / 'filter-repo' / 'commit-map'
    lss_rev = lss_rev or lss_commit_of_head(root, cmap_path)
    if not lss_rev:
        raise SystemExit('which LSS_Reader2 commit was this made from? give --lss-rev (no commit-map entry)')
    counts, touched = {}, set()

    # 1, 2: code
    for p in _files(root, CODE_DIRS, ('.py',)):
        rel = p.relative_to(root).as_posix()
        old = text = _read(p)
        text = _apply(text, IMPORT_RULES, counts)
        if rel.startswith('synthetic/'):
            text = _apply(text, SYNTHETIC_RULES, counts)
        text = _apply(text, SYS_PATH_RULES, counts)
        text = _apply(text, PATH_RULES, counts)
        if rel.startswith('engines/'):
            text = _apply(text, ENGINE_ROOT_RULES, counts)
        if text != old:
            _write(p, text)
            touched.add(rel)
    # 2: the record's path words
    for p in _files(root, RECORD_DIRS, RECORD_SUFFIXES):
        old = _read(p)
        text = _apply(old, PATH_RULES, counts)
        if text != old:
            _write(p, text)
            touched.add(p.relative_to(root).as_posix())

    # 3: sites by hand
    for rel, old, new, why in EDITS:
        p = root / rel
        text = _read(p)
        if old not in text:
            raise SystemExit('EDITS: %s no longer holds the line to change (%s): update fitbench/split/rewrite.py' % (rel, why))
        _write(p, text.replace(old, new))
        counts['by hand: ' + why] = counts.get('by hand: ' + why, 0) + text.count(old)
        touched.add(rel)

    # 2b: commit ids
    if not cmap_path.is_file():
        raise SystemExit('no commit-map (%s): give --commit-map, filter-repo writes it' % cmap_path.name)
    touched |= remap_commits(root, commit_map(cmap_path), counts)

    # 4: new files
    for rel, text in NEW_FILES.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        _write(root / rel, text)
    for src, rel in COPIED.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / src, root / rel)
    sync = _sync_module()
    pinned = sorted('lss_core/' + p.relative_to(root / 'reader_core').as_posix()
                    for p in (root / 'reader_core').rglob('*') if p.is_file() and '__pycache__' not in p.parts
                    and p.name != 'PINNED.md')
    full, changed, missing = sync.sync(lss, lss_rev, add=pinned, root=root, template=HERE / 'PINNED.md')
    if changed:
        raise SystemExit('reader_core/ differs from LSS_Reader2 %s (%s): extract from that commit' % (full, changed))

    # 5: checks
    left = []
    for p in _files(root, CODE_DIRS, ('.py',)):
        rel = p.relative_to(root).as_posix()
        if rel in ('tests/test_reader_core_pin.py',):
            continue
        for what, pat in LEFT:
            for i, line in enumerate(_read(p).splitlines(), 1):
                if pat.search(line):
                    left.append('%s:%d %s' % (rel, i, what))
    tracked = _git(root, 'ls-files', '-co', '--exclude-standard').stdout.split('\n')
    mine = [s.encode('utf-8') for s in local_paths(root)]
    local = [f for f in tracked if f and (root / f).is_file()
             and any(s in (root / f).read_bytes().lower() for s in mine)]

    for k in sorted(counts):
        print('%5d  %s' % (counts[k], k))
    print('%5d  files changed; reader_core pinned at LSS_Reader2 %s (%d files)' % (len(touched), full[:12],
                                                                                   len(pinned)))
    for here, mod, lazy in missing:
        print('note: %s imports .%s, not pinned%s' % (here, mod, ' (inside a function)' if lazy else ''))
    if left:
        print('left in the code (%d):\n  %s' % (len(left), '\n  '.join(left)))
    if local:
        raise SystemExit('a local path is written in: %s' % ', '.join(local))
    _git(root, 'add', '-A')
    if commit:
        msg = ('The split: package imports and the new layout\n\n'
               'Made by fitbench/split/rewrite.py after git filter-repo --paths-from-file fitbench/split/paths.txt, from '
               'LSS_Reader2 %s.\nThe history above keeps the old paths; this commit makes the move.\n' % full)
        # the commit carries the identity of the extracted history's last commit (the account's noreply
        # address), never this machine's git identity
        name, email = _git(root, 'log', '-1', '--format=%cn%n%ce').stdout.strip().split('\n')
        if not email.endswith('@users.noreply.github.com'):
            raise SystemExit('the last extracted commit is not by a noreply identity: commit by hand '
                             '(--no-commit) with the account\'s noreply address')
        env = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
                   GIT_COMMITTER_EMAIL=email)
        subprocess.run(['git', '-C', str(root), 'commit', '-q', '-m', msg], check=True, env=env)
        print('committed', _git(root, 'rev-parse', '--short', 'HEAD').stdout.strip())
    return left


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('repo', help='the repository the extraction made')
    ap.add_argument('--lss', required=True, help='an LSS_Reader2 checkout holding the commit (only git is run)')
    ap.add_argument('--lss-rev', help='the LSS_Reader2 commit extracted (default: from the commit-map)')
    ap.add_argument('--no-commit', action='store_true', help='stage the changes, do not commit')
    ap.add_argument('--commit-map', help="filter-repo's commit-map (default: the repository's own)")
    a = ap.parse_args(argv)
    left = rewrite(a.repo, a.lss, a.lss_rev, not a.no_commit, a.commit_map)
    return 1 if left else 0


if __name__ == '__main__':
    sys.exit(main())
