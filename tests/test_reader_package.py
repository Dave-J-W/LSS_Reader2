"""The reader as a package (#648; the owner, 2026-12-15: "Make reader pip-installable"): xrf-fitbench installs the
reader at a pinned commit and imports the fit code (``lss_core.fitcore``), the fit studies' engines
(``fitstudies``) and the synthetic spectra (``synthetic``, the folder ``tests/synthetic``) from it.

These tests keep ``pyproject.toml`` in step with the tree: every package is listed, and what xrf-fitbench imports
needs no library beyond the declared ones. The other generators in ``synthetic`` (beamtime, Pilatus images and the
rest) import ``tests/synth.py`` and serve the reader's own suite; they are shipped but not meant to be imported from
an installed copy.
"""
import ast
import glob
import os
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the generators the fit studies and xrf-fitbench use (synthetic.<name>)
GENERATORS = ('mca', 'mca_more', 'mca_widths', 'xfntr', 'xrr')
# the import names of the optional extras: [project.optional-dependencies] pymca and figures
EXTRAS = {'pymca': 'PyMca5', 'figures': 'matplotlib'}


def _project():
    with open(os.path.join(ROOT, 'pyproject.toml'), 'rb') as f:
        return tomllib.load(f)


def _folder(package, cfg):
    """The folder of ``package`` in the tree, through ``package-dir``."""
    top, _, rest = package.partition('.')
    base = cfg['tool']['setuptools'].get('package-dir', {}).get(top, top)
    return os.path.join(ROOT, base, *rest.split('.')) if rest else os.path.join(ROOT, base)


def test_every_package_of_the_tree_is_listed():
    cfg = _project()
    listed = set(cfg['tool']['setuptools']['packages'])
    assert cfg['tool']['setuptools']['package-dir'] == {'synthetic': 'tests/synthetic'}
    found = set()
    for top, base in (('lss_core', 'lss_core'), ('fitstudies', 'fitstudies'), ('synthetic', 'tests/synthetic')):
        for init in glob.glob(os.path.join(ROOT, base, '**', '__init__.py'), recursive=True):
            rel = os.path.relpath(os.path.dirname(init), os.path.join(ROOT, base))
            found.add(top if rel == '.' else top + '.' + rel.replace(os.sep, '.'))
    assert listed == found
    for p in listed:
        assert os.path.isfile(os.path.join(_folder(p, cfg), '__init__.py')), p


def test_the_version_is_the_readers_and_the_data_files_exist():
    cfg = _project()
    assert cfg['project']['dynamic'] == ['version']
    assert cfg['tool']['setuptools']['dynamic']['version'] == {'attr': 'lss_core.__version__'}
    tree = ast.parse(open(os.path.join(ROOT, 'lss_core', '__init__.py'), encoding='utf-8').read())
    versions = [n.value.value for n in tree.body if isinstance(n, ast.Assign)
                and [t.id for t in n.targets if isinstance(t, ast.Name)] == ['__version__']]
    assert len(versions) == 1 and isinstance(versions[0], str)    # a literal: read without importing lss_core
    for package, patterns in cfg['tool']['setuptools']['package-data'].items():
        for pat in patterns:
            if '*' in pat:
                assert glob.glob(os.path.join(_folder(package, cfg), pat), recursive=True), (package, pat)
            else:
                assert os.path.isfile(os.path.join(_folder(package, cfg), pat)), (package, pat)
    assert os.path.isfile(os.path.join(ROOT, 'lss_core', 'fitcore', 'data', 'fit_rules.json'))
    assert os.path.isfile(os.path.join(ROOT, 'tests', 'synthetic', 'data', 'xrf_tables.json'))


def _module_file(name, cfg):
    """The file of the distribution's module ``name`` (dotted), or None when it is not the distribution's."""
    top = name.split('.')[0]
    if top not in ('lss_core', 'fitstudies', 'synthetic'):
        return None
    parts = name.split('.')
    base = _folder(parts[0], cfg)
    for cand in (os.path.join(base, *parts[1:]) + '.py', os.path.join(base, *parts[1:], '__init__.py')):
        if os.path.isfile(cand):
            return cand
    return None


def _module_level_imports(path):
    """Imports at module level (not inside functions or classes): (dotted names of the absolute ones, with each
    ``from X import y`` also giving ``X.y`` since y may be a module; files of the relative ones, which are the
    distribution's own)."""
    tree = ast.parse(open(path, encoding='utf-8').read())
    names, files = [], []
    for node in tree.body:
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.append(node.module)
            names += [node.module + '.' + a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            folder = os.path.dirname(path)
            for _ in range(node.level - 1):
                folder = os.path.dirname(folder)
            subs = [node.module] if node.module else [a.name for a in node.names]
            for sub in subs:
                base = os.path.join(folder, *sub.split('.'))
                cands = [c for c in (base + '.py', os.path.join(base, '__init__.py')) if os.path.isfile(c)]
                assert cands, (path, sub)
                files.append(cands[0])
    return names, files


def test_what_xrf_fitbench_imports_needs_only_the_declared_libraries():
    """From the fit studies, the fit code and the generators, following the distribution's own modules: every
    library imported at module level is the standard library's, numpy or scipy (``dependencies``), or an extra's
    (PyMca5, matplotlib). The engines of the other fitting codes (larch, skbeam, xraylib) are imported inside the
    functions that run them, so a study runs without them until it asks for one."""
    cfg = _project()
    declared = {d.split()[0].split('>')[0].split('=')[0].split('<')[0] for d in cfg['project']['dependencies']}
    assert declared == {'numpy', 'scipy'}
    assert {k: [d.split()[0] for d in v] for k, v in cfg['project']['optional-dependencies'].items()} == \
        {k: [v] for k, v in EXTRAS.items()}
    allowed = set(sys.stdlib_module_names) | declared | set(EXTRAS.values())
    start = (glob.glob(os.path.join(ROOT, 'fitstudies', '*.py'))
             + glob.glob(os.path.join(ROOT, 'lss_core', 'fitcore', '*.py'))
             + [os.path.join(ROOT, 'tests', 'synthetic', g + '.py') for g in GENERATORS]
             + [os.path.join(ROOT, 'lss_core', '__init__.py')])
    seen, todo, bad = set(), list(start), []
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        names, files = _module_level_imports(path)
        todo += files
        for name in names:
            own = _module_file(name, cfg)
            if own:
                todo.append(own)
            elif name.split('.')[0] not in allowed and not _module_file(name.rsplit('.', 1)[0], cfg):
                bad.append((os.path.relpath(path, ROOT), name))
    assert bad == []
    assert os.path.join(ROOT, 'lss_core', 'fitcore', 'fluorescence.py') in seen
