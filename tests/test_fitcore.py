"""lss_core.fitcore is the reader's fit code, edited and reviewed here (#648; xrf-fitbench mastered it from #447 until
then). The package stays closed, because xrf-fitbench installs the reader and imports it: its modules import one
another and ``_deps`` only, and only ``_deps`` names the reader's general modules (``lss_core.absorbers``, ``errors``
and ``progress``)."""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / 'lss_core' / 'fitcore'
MODULES = {p.stem for p in PKG.glob('*.py')}


def _imports(path):
    """[(module, level)] for every import in ``path``, at the top or inside a function."""
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Import):
            out += [(a.name, 0) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            out += [(m, node.level) for m in ([node.module] if node.module else [a.name for a in node.names])]
    return out


def test_fitcore_imports_only_itself_and_deps():
    """Relative imports of fitcore's own modules only: an absolute import of the package (or of the reader's other
    packages) would tie it to more than ``_deps`` names."""
    bad = []
    for p in PKG.glob('*.py'):
        if p.name == '_deps.py':
            continue
        for mod, level in _imports(p):
            top = mod.split('.')[0]
            if (level and top not in MODULES) or (not level and top in (
                    'fitcore', 'lss_core', 'fitstudies', 'synthetic', 'tests')):
                bad.append((p.name, '.' * level + mod))
    assert bad == [], 'fitcore must import only itself and _deps (the reader vendors it): %s' % bad


def test_deps_names_only_the_three_reader_modules():
    """``_deps.py`` brings in the three modules of lss_core that fitcore uses (absorbers, errors, progress), by
    relative imports from the package above, and nothing else (in xrf-fitbench, before #648, it named them as
    ``reader_core.<module>``)."""
    assert set(_imports(PKG / '_deps.py')) == {('absorbers', 2), ('errors', 2), ('progress', 2)}


def test_the_rule_table_is_here_and_read_from_here():
    from lss_core.fitcore import fluorescence as fluo
    assert Path(fluo.RULES_FILE).resolve() == (PKG / 'data' / 'fit_rules.json').resolve()
    assert json.loads((PKG / 'data' / 'fit_rules.json').read_text(encoding='utf-8'))


def test_ref_centre_lives_in_fluorescence():
    from lss_core.fitcore import fluorescence as fluo
    assert fluo.ref_centre({'xeray': []}) is None
