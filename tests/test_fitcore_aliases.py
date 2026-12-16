"""The old names of the fit code's modules (``lss_core.peaks`` and the like, #447) are kept for saved workbook
recipes and users' scripts, as aliases of ``lss_core.fitcore``'s modules; the reader's own code imports
``lss_core.fitcore.<module>``.

These two tests were in tests/test_fitcore_pin.py until the fit code came to the reader (#648) and the pin went;
they are unchanged but for the words "vendored module", now "fitcore's module"."""
import ast
import importlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIT = ('peaks', 'fluorescence', 'xrf_conditions', 'xrf_lines', 'mca_checks', 'xrf_pymca', 'confidence')


def test_the_old_names_are_the_fitcore_modules():
    """lss_core.peaks and the like are kept for saved workbook recipes and users' scripts: each is fitcore's
    module itself, not a copy, so there is still one module."""
    import lss_core
    from lss_core import fitcore
    for m in FIT:
        old = importlib.import_module('lss_core.' + m)
        assert old is getattr(fitcore, m) or old is importlib.import_module('lss_core.fitcore.' + m), m
        assert getattr(lss_core, m) is old


def test_the_reader_does_not_import_the_old_names():
    """The old names are for saved recipes and outside scripts only: the reader's own code imports
    lss_core.fitcore.<module>, so that where the fit code lives is plain to see."""
    bad = []
    skip = {'.git', '.claude', 'build', 'dist', '__pycache__', 'sample_data'}
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in skip]
        rel = Path(dirpath).relative_to(ROOT).as_posix()
        for f in files:
            if not f.endswith('.py'):
                continue
            p = Path(dirpath) / f
            name = (rel + '/' + f).lstrip('./')
            if name.startswith('lss_core/') and Path(f).stem in FIT and rel == 'lss_core':
                continue                                  # the aliases themselves
            try:
                tree = ast.parse(p.read_text(encoding='utf-8'))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    mod = node.module or ''
                    names = [a.name for a in node.names]
                    if node.level == 0 and mod == 'lss_core' and set(names) & set(FIT):
                        bad.append((name, node.lineno))
                    elif node.level == 0 and mod.split('.')[:2] in (['lss_core', m] for m in FIT):
                        bad.append((name, node.lineno))
                    elif node.level == 1 and rel == 'lss_core' and (
                            (mod in FIT) or (not mod and set(names) & set(FIT))):
                        bad.append((name, node.lineno))
                elif isinstance(node, ast.Import):
                    if any(a.name.split('.')[:2] in (['lss_core', m] for m in FIT) for a in node.names):
                        bad.append((name, node.lineno))
    assert bad == [], 'import lss_core.fitcore.<module>, not the old name: %s' % bad
