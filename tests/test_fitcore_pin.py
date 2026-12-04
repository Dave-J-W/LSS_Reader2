"""lss_core/fitcore/ is xrf-fitbench's fitcore, vendored (#447; the owner, 2026-12-04): every file is as it is at the
fitbench commit named in lss_core/fitcore/PINNED.md, and nothing is there unlisted but the reader's own two files.
A fit change belongs in xrf-fitbench, then ``python tests/tools/sync_fitcore.py <checkout> --rev <commit>``."""
import ast
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIT = ('peaks', 'fluorescence', 'xrf_conditions', 'xrf_lines', 'mca_checks', 'xrf_pymca', 'confidence')
HOW = ('make the change in xrf-fitbench\'s fitcore/, then run python tests/tools/sync_fitcore.py '
       '<xrf-fitbench checkout> --rev <commit>, which copies it and rewrites lss_core/fitcore/PINNED.md')


def _sync():
    spec = importlib.util.spec_from_file_location('sync_fitcore', ROOT / 'tests' / 'tools' / 'sync_fitcore.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S = _sync()
COMMIT, ROWS = S.read_pin(ROOT)


def test_the_pin_names_a_commit_and_files():
    assert COMMIT and len(COMMIT) == 40, 'lss_core/fitcore/PINNED.md names no full xrf-fitbench commit'
    here = {h for h, _, _ in ROWS}
    for m in FIT:
        assert 'lss_core/fitcore/%s.py' % m in here, m
    for h, there, _ in ROWS:
        assert h.startswith('lss_core/fitcore/') and there.startswith('fitcore/'), (h, there)
        assert h[len('lss_core/fitcore/'):] == there[len('fitcore/'):], (h, there)


def test_every_vendored_file_is_as_at_the_commit():
    for h, _, blob in ROWS:
        p = ROOT / h
        assert p.is_file(), '%s is pinned but missing: %s' % (h, HOW)
        assert S.blob_id(p.read_bytes()) == blob, '%s differs from xrf-fitbench %s: %s' % (h, COMMIT[:12], HOW)


def test_nothing_is_there_unlisted():
    extra = S.present(ROOT) - {h for h, _, _ in ROWS}
    assert not extra, 'in lss_core/fitcore/ but not vendored: %s (%s)' % (sorted(extra), HOW)


def test_the_old_names_are_the_vendored_modules():
    """lss_core.peaks and the like are kept for saved workbook recipes and users' scripts: each is the vendored
    module itself, not a copy, so there is still one module."""
    import lss_core
    from lss_core import fitcore
    for m in FIT:
        old = importlib.import_module('lss_core.' + m)
        assert old is getattr(fitcore, m) or old is importlib.import_module('lss_core.fitcore.' + m), m
        assert getattr(lss_core, m) is old


def test_the_reader_does_not_import_the_old_names():
    """The old names are for saved recipes and outside scripts only: the reader's own code imports
    lss_core.fitcore.<module>, so that what is vendored is plain to see."""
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
