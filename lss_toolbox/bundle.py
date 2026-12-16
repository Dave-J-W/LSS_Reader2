"""What the packaged build carries for the Tools collection (owner,
2026-12-02: the demonstrators work in the built reader, with the sample
data shipped beside it). ``packaging/lss_reader.spec`` calls these; the
quick suite checks them (``tests/test_toolbox_package.py``).

- ``items()``: the catalogue items the packaged build offers
  (``sources.offered``).
- ``source_files()``: the Python files they run that live under ``tests/``
  (the scripts, the synthetic generators, the demonstrator), bundled as
  source at their repository paths; the program imports them from there.
- ``modules()``: the dotted names of the repository modules outside
  ``tests/`` they import (``lss_core``, ``fitstudies``, the window's
  modules), and of the installed libraries they import: PyInstaller's
  hidden imports, because the program itself does not import them all.
- ``data_files()``: the sample data (``SAMPLE_DIRS``) and every other
  repository file the items declare they read (``Tool.inputs``), public
  ones only.

Every path is repository-relative with '/' separators.
"""
import ast
import os
import sys
import warnings

from . import ROOT, catalog, introspect, sources

SAMPLE_DIRS = ('sample_data/NX_school', 'sample_data/pilatus1m_released')
PRIVATE = ('sample_data/bu', 'sample_data/private')
# the repository's own top-level packages; the rest of what an import names is an installed library or the stdlib
OWN = ('lss_core', 'lss_toolbox', 'ngui', 'expgui', 'plotoptions', 'fitstudies')


def items():
    return [t for t in catalog.TOOLS if sources.offered(t, packaged=True)]


def _python_files(root=ROOT):
    out = set()
    for t in items():
        out.update(introspect.repo_imports(t.script, root=root))
        out.update(p for p in t.imports if p.endswith('.py'))
    return sorted(out)


def source_files(root=ROOT):
    """Python files under tests/ that the offered items run or import,
    with each package's ``__init__.py``; and the items that are a package's
    module (``fitstudies/...``, #648), whose source the Tools window reads
    for their options (they also run frozen, as hidden imports)."""
    from . import module_of
    out = set(p for p in _python_files(root) if p.startswith('tests/'))
    for t in items():
        if module_of(t.script, root):
            out.update((t.script, t.script.split('/')[0] + '/__init__.py'))
    for p in list(out):
        d = os.path.dirname(p)
        while d not in ('tests', ''):
            init = d + '/__init__.py'
            if os.path.isfile(os.path.join(root, init)):
                out.add(init)
            d = os.path.dirname(d)
    return sorted(out)


def _stdlib():
    return set(getattr(sys, 'stdlib_module_names', ())) | set(sys.builtin_module_names)


def modules(root=ROOT):
    """Hidden imports: repository modules outside tests/ and installed
    libraries (full dotted names, as the files import them)."""
    files = _python_files(root)
    names = set()
    for p in files:
        if not p.startswith('tests/'):
            mod = p[:-3].replace('/', '.')
            names.add(mod[:-len('.__init__')] if mod.endswith('.__init__') else mod)
    here = {os.path.splitext(os.path.basename(p))[0] for p in files if p.startswith('tests/')}
    here |= {p.split('/')[1] for p in files if p.startswith('tests/') and p.count('/') > 1}
    std = _stdlib()
    for p in files:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', SyntaxWarning)        # a stray escape in a tool's docstring
                tree = ast.parse(open(os.path.join(root, p), encoding='utf-8').read())
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                found = [node.module]
            else:
                continue
            for n in found:
                top = n.split('.')[0]
                if top in std or top in here or top in OWN or os.path.isfile(os.path.join(root, top + '.py')):
                    continue
                names.add(n)
    return sorted(n for n in names if _installed(n.split('.')[0]))


def _installed(top):
    """Whether the library ``top`` is installed here (optional engines such as Sherpa or Larch, which run in
    an environment of their own, are not bundled; their items say so when run)."""
    import importlib.util
    try:
        return importlib.util.find_spec(top) is not None
    except (ImportError, ValueError):
        return False


def data_files(root=ROOT):
    """Sample data and the other public files the offered items read."""
    out = set()
    for d in SAMPLE_DIRS:
        for base, dirs, names in os.walk(os.path.join(root, d)):
            dirs[:] = sorted(x for x in dirs if not x.startswith('.'))
            out.update(os.path.relpath(os.path.join(base, n), root).replace(os.sep, '/')
                       for n in names if not n.startswith('.'))
    for t in items():
        for p in t.inputs:
            if p.startswith(PRIVATE) or p.endswith('.py'):
                continue
            full = os.path.join(root, p)
            if os.path.isfile(full):
                out.add(p)
            elif os.path.isdir(full):
                for base, dirs, names in os.walk(full):
                    dirs[:] = sorted(x for x in dirs if not x.startswith('.') and x != '__pycache__')
                    out.update(os.path.relpath(os.path.join(base, n), root).replace(os.sep, '/') for n in names
                               if not n.endswith(('.py', '.pyc')))
    return sorted(p for p in out if not p.startswith(PRIVATE))


def pyinstaller_datas(root=ROOT):
    """(source path, destination folder) pairs for the spec's ``datas``."""
    return [(os.path.join(root, p), os.path.dirname(p) or '.') for p in source_files(root) + data_files(root)]
