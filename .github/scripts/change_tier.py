"""Which tests a pull request needs, read from the files it changes (AGENTS.md rule 14; the owner, 2026-12-27:
"Relax also the requirement to do tests when documentation is filed in repo, unless that is required to keep naughty
agents from making mistakes"). Three tiers:

- ``notes``: only dated notes (``docs/notes/YYYY-MM-DD-<topic>.md``) that no code or test names. No test reads a note
  (checked 2026-12-27, ``docs/notes/2026-12-27-docs-only-pull-requests.md``), so no test is run.
- ``docs``: only documentation (anything under ``docs/``, a Markdown file at the top of the repository or under
  ``.claude/``), but not the manual. The tests that read documentation are run (``doc_tests``), not the whole quick
  suite.
- ``code``: anything else; the manual (``docs/manual/``: every tooltip reads its Addendum, and a key it lacks raises
  in tests, so nearly every GUI test reads it: run alone, those took longer than the quick suite's four parts side
  by side); a note that code names (the old GUI's error window links some); a rename that moves a file out of the
  code; or no changed file at all: the whole quick suite, as before.

The tier comes from the files git says the pull request changes, never from what it says about itself, and any
doubt (git failing, an unreadable path) gives ``code``. Used by the jobs "changes" and "docs" of
``.github/workflows/tests.yml``:

    python3 .github/scripts/change_tier.py tier <base sha> <head sha>     # "tier=notes|docs|code" and "tests=..."
    python3 .github/scripts/change_tier.py doc-tests                      # the test files a docs change runs

Standard library only. Tested by ``tests/test_change_tier.py``.
"""
import ast
import glob
import os
import re
import subprocess
import sys
import warnings

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOTE = re.compile(r'^docs/notes/\d{4}-\d{2}-\d{2}-[\w.-]+\.md$')
TOP_MD = re.compile(r'^[^/]+\.md$')
DOC_NAME = re.compile(r'^[\w./-]+\.md$')
# the program's and the tests' Python (where a string naming a document is looked for)
CODE_GLOBS = ('*.py', 'lss_core/**/*.py', 'lss_toolbox/**/*.py', 'expgui/**/*.py', 'views/**/*.py', 'ngui/**/*.py',
              'fitstudies/**/*.py', 'tests/**/*.py', '.github/scripts/*.py')


def _parse(path):
    """The syntax tree of ``path``, None when it cannot be read or parsed (its warnings, such as an old escape
    sequence, kept out of CI's log)."""
    try:
        with open(path, encoding='utf-8') as f, warnings.catch_warnings():
            warnings.simplefilter('ignore')
            return ast.parse(f.read())
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return None


def _strings(path):
    """Every string constant in the code of ``path`` that is not a docstring; [] when it cannot be parsed."""
    tree = _parse(path)
    if tree is None:
        return []
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, 'value', None), ast.Constant):
                docs.add(id(first.value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def _names_docs(value):
    """Whether a string names documentation: ``docs`` itself, a path under it, or a Markdown file's name."""
    return value == 'docs' or value.startswith('docs/') or bool(DOC_NAME.match(value))


def _code_files(root=ROOT):
    out = []
    for pattern in CODE_GLOBS:
        out += glob.glob(os.path.join(root, pattern), recursive=True)
    return sorted(set(out))


def named_in_code(root=ROOT):
    """The ``docs/...`` paths that the program's or the tests' code names (an edit to such a note is not "notes
    only": the old GUI's error window links two notes, for example)."""
    names = set()
    for path in _code_files(root):
        for value in _strings(path):
            if value.startswith('docs/'):
                names.add(value.split('#')[0].split(' ')[0])
    return names


def is_doc(path):
    """Documentation whose tests are ``doc_tests``: under ``docs/`` but not the manual, or a Markdown file at the top
    or under ``.claude/``."""
    if path.startswith('docs/manual/'):
        return False
    return path.startswith('docs/') or bool(TOP_MD.match(path)) or (path.startswith('.claude/')
                                                                     and path.endswith('.md'))


def tier(paths, named=()):
    """'notes', 'docs' or 'code' for the changed ``paths`` (repository-relative, as git prints them)."""
    paths = [p.strip() for p in paths if p.strip()]
    if not paths:
        return 'code'
    named = set(named)
    if all(NOTE.match(p) and p not in named for p in paths):
        return 'notes'
    if all(is_doc(p) for p in paths):
        return 'docs'
    return 'code'


def changed(base, head, root=ROOT):
    """The files the pull request changes: ``git diff --name-only --no-renames base...head`` (a rename lists both
    names, so a file moved out of the code counts as code). Raises on any git failure."""
    out = subprocess.run(['git', 'diff', '--name-only', '--no-renames', '%s...%s' % (base, head)], cwd=root,
                         check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line.strip()]


# modules whose code reads documentation when it runs; a test that imports one of them reads it too (the manual's
# Addendum, read through every tooltip, is left to the whole suite: is_doc)
DOC_READERS = ('errorwindow', 'views.helpmenu', 'lss_toolbox.catalog', 'lss_toolbox.render', 'lss_toolbox.studies',
               'lss_toolbox.trail')


def _imports(path, modules):
    tree = _parse(path)
    if tree is None:
        return False
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + ['%s.%s' % (node.module, a.name) for a in node.names]
        if any(n == r or n.startswith(r + '.') for n in names for r in modules):
            return True
    return False


def doc_tests(root=ROOT):
    """The test files a documentation change can fail: every ``tests/test_*.py`` whose code (not its docstrings)
    names a path under ``docs/`` or a Markdown file, and every one that imports a module that reads documentation
    when it runs (``DOC_READERS``)."""
    out = []
    for path in sorted(glob.glob(os.path.join(root, 'tests', 'test_*.py'))):
        if any(_names_docs(v) for v in _strings(path)) or _imports(path, DOC_READERS):
            out.append(os.path.relpath(path, root).replace(os.sep, '/'))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['doc-tests']:
        print(' '.join(doc_tests()))
        return 0
    if argv[:1] == ['tier'] and len(argv) == 3:
        paths = []
        try:
            paths = changed(argv[1], argv[2])
            t = tier(paths, named_in_code())
        except (OSError, subprocess.CalledProcessError) as e:     # any doubt: the whole suite
            print('change_tier: %s; the whole quick suite runs' % e, file=sys.stderr)
            t = 'code'
        print('tier=%s' % t)
        print('tests=%s' % (' '.join(doc_tests()) if t == 'docs' else ''))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
