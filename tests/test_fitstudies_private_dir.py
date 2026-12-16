"""fitstudies.private_dir: whose ``private/`` a private blank set's runs must stay in (#648). It is the private folder
of the checkout the tool runs in: the reader's own when run here, xrf-fitbench's when the bench (which installs the
reader with pip, editable or not) runs it, so that the bench's private runs stay in the bench's git-ignored
``private/``."""
import os

from fitstudies import private_dir as P

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_in_the_readers_checkout_it_is_the_readers_private_folder():
    assert os.path.normcase(P.ROOT) == os.path.normcase(ROOT)
    assert P.PRIVATE == os.path.join(P.ROOT, 'private')
    with open(os.path.join(ROOT, '.gitignore'), encoding='utf-8') as f:
        assert '/private/' in f.read().split()
    assert P.is_private(os.path.join(P.PRIVATE, 'set', 'run')) and P.is_private(P.PRIVATE)
    assert not P.is_private(os.path.join(ROOT, 'docs')) and not P.is_private(os.path.join(ROOT, 'privateer'))


def test_it_is_the_checkout_the_tool_runs_in(tmp_path):
    site = tmp_path / 'site-packages' / 'fitstudies' / 'private_dir.py'     # an installed copy: no .git above it
    bench = tmp_path / 'bench'
    (bench / 'engines').mkdir(parents=True)
    (bench / '.git').mkdir()
    assert P.repository_root(str(site), cwd=str(bench / 'engines')) == str(bench)
    worktree = tmp_path / 'worktree'
    worktree.mkdir()
    (worktree / '.git').write_text('gitdir: elsewhere\n', encoding='utf-8')      # a worktree's .git is a file
    assert P.repository_root(str(site), cwd=str(worktree)) == str(worktree)
    # an editable install lies in the reader's checkout, and still takes the checkout it runs in
    reader = tmp_path / 'reader'
    (reader / '.git').mkdir(parents=True)
    editable = reader / 'fitstudies' / 'private_dir.py'
    assert P.repository_root(str(editable), cwd=str(bench)) == str(bench)


def test_outside_any_checkout_it_falls_back_to_the_package_then_the_folder(tmp_path):
    loose = tmp_path / 'loose'
    loose.mkdir()
    above = [d for d in loose.parents if (d / '.git').exists()]
    reader = tmp_path / 'reader'
    (reader / '.git').mkdir(parents=True)
    editable = reader / 'fitstudies' / 'private_dir.py'
    site = tmp_path / 'site-packages' / 'fitstudies' / 'private_dir.py'
    if above:           # the temporary folder lies in a checkout: that one is the working folder's
        assert P.repository_root(str(editable), cwd=str(loose)) == str(above[0])
        return
    assert P.repository_root(str(editable), cwd=str(loose)) == str(reader)
    assert P.repository_root(str(site), cwd=str(loose)) == str(loose)
