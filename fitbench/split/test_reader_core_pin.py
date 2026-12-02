"""reader_core/ is a pinned copy of the reader's modules (reader_core/PINNED.md): every file is as it is at the
LSS_Reader2 commit named there, and no file is here that the page does not list. A change belongs in LSS_Reader2,
then ``python scripts/sync_reader_core.py <checkout>`` brings it here and updates the pin."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _sync():
    spec = importlib.util.spec_from_file_location('sync_reader_core', ROOT / 'scripts' / 'sync_reader_core.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S = _sync()
COMMIT, ROWS = S.read_pin(ROOT)
HOW = ('change it in LSS_Reader2, then run python scripts/sync_reader_core.py <LSS_Reader2 checkout>, which copies '
       'it and updates reader_core/PINNED.md')


def test_the_pin_names_a_commit_and_files():
    assert COMMIT and len(COMMIT) == 40, 'reader_core/PINNED.md names no full LSS_Reader2 commit'
    assert ROWS, 'reader_core/PINNED.md lists no file'
    for here, lss, _ in ROWS:
        assert here.startswith('reader_core/') and lss.startswith('lss_core/'), (here, lss)
        assert here[len('reader_core/'):] == lss[len('lss_core/'):], (here, lss)


def test_every_pinned_file_is_as_at_the_commit():
    for here, _, blob in ROWS:
        p = ROOT / here
        assert p.is_file(), '%s is pinned but missing: %s' % (here, HOW)
        assert S.blob_id(p.read_bytes()) == blob, \
            '%s differs from LSS_Reader2 %s: %s' % (here, COMMIT[:12], HOW)


def test_no_file_is_here_unpinned():
    listed = {here for here, _, _ in ROWS} | {S.PAGE}
    found = {p.relative_to(ROOT).as_posix() for p in (ROOT / 'reader_core').rglob('*')
             if p.is_file() and '__pycache__' not in p.parts}
    assert found <= listed, ('in reader_core/ but not pinned: %s (pin it from LSS_Reader2 with '
                             'scripts/sync_reader_core.py --add lss_core/<file>)' % sorted(found - listed))


def test_the_pinned_modules_import_only_pinned_modules_at_their_top():
    top = [(f, m) for f, m, lazy in S.unpinned_imports(ROOT, ROWS) if not lazy]
    assert top == [], 'pinned modules import modules that are not pinned: %s' % top
