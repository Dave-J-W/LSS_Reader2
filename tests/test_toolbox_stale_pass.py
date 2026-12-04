"""A staleness pass over many items (#436): ``product_statuses`` gives each item the Status ``product_status``
gives it alone, item by item, with the items side by side in threads; git is asked once per root whether it
answers; the two parsers wait for one lock on the warnings filters. And why each item keeps its own git log: one
log over every item's files, filtered per item, answers otherwise where git simplifies an item's history by the
item's own files."""
import os
import subprocess
import threading

import lss_toolbox
from lss_toolbox import catalog, fingerprint, introspect, staleness


def _git(root, *args, date=None):
    env = dict(os.environ)
    if date:
        env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'commit.gpgsign=false'] +
                          list(args), cwd=root, check=True, capture_output=True, text=True, env=env).stdout


def _write(root, rel, text):
    p = os.path.join(root, *rel.split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def _snap(st):
    """Everything a Status holds and says."""
    return (st.state, st.products_commit, st.changes, st.dirty, st.deps, st.direct, st.note, st.verified,
            st.changed, st.prose_only, st.line(), st.details())


def _items():
    tool = catalog.Tool
    return [tool('a', 'A', 'gid', 'figures', 'tests/tools/a.py', 'd', committed=('out/a',), inputs=('data.txt',)),
            tool('b', 'B', 'gid', 'figures', 'tests/tools/b.py', 'd', committed=('out/b',)),
            tool('c', 'C', 'gid', 'figures', 'tests/tools/c.py', 'd', committed=('out/c',)),
            tool('r', 'R', 'gid', 'figures', 'tests/tools/b.py', 'd', committed=('out/r',)),
            tool('n', 'N', 'gid', 'text', 'tests/tools/c.py', 'd'),
            tool('u', 'U', 'gid', 'figures', 'tests/tools/c.py', 'd', committed=('out/untracked',))]


def test_a_pass_gives_each_item_the_status_it_has_alone(tmp_path):
    """Every kind of answer: stale (its own import changed), indirect (only further down), prose only, modified
    and not committed, current (remade since), a verified record, no products, products not tracked."""
    root = str(tmp_path / 'repo')
    files = {'tests/tools/a.py': 'from pkg import near\n', 'tests/tools/b.py': 'from pkg import far\n',
             'tests/tools/c.py': 'import os\n', 'pkg/__init__.py': '', 'pkg/near.py': 'from pkg import far\nX = 1\n',
             'pkg/far.py': 'Y = 1\n', 'data.txt': 'd', 'out/a/fig.png': 'a', 'out/b/fig.png': 'b',
             'out/c/fig.png': 'c', 'out/r/fig.png': 'r'}
    for rel, text in files.items():
        _write(root, rel, text)
    _git(root, 'init', '-q')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-qm', 'first')
    items = _items()
    record = {'r': staleness.verification(items[3], {'modules': ['tests/tools/b.py', 'pkg/far.py'], 'reads': []},
                                          ['out/r/fig.png'], 'same', root=root)}
    _write(root, 'pkg/far.py', 'Y = 2\n')
    _git(root, 'commit', '-qam', 'far: code')
    _write(root, 'pkg/near.py', '"""Near, explained."""\nfrom pkg import far\nX = 1\n')
    _git(root, 'commit', '-qam', 'near: prose')
    _write(root, 'out/c/fig.png', 'c2')
    _git(root, 'commit', '-qam', 'c remade')
    _write(root, 'data.txt', 'd2')                                            # modified, not committed
    alone = [_snap(staleness.product_status(t, root=root, verified=record)) for t in items]
    assert [s[0] for s in alone] == ['stale', 'stale', 'current', 'stale', 'none', 'unknown']
    assert alone[0][9] == ['pkg/near.py'] and alone[3][7]                   # prose only; the record decided
    for threads in (1, 4):
        assert [_snap(s) for s in staleness.product_statuses(items, root=root, verified=record,
                                                             threads=threads)] == alone


def test_a_pass_over_catalogue_items_gives_what_each_gives_alone():
    """The real catalogue's first items with committed products (their imports, helpers and records), in this
    checkout as it is."""
    items = [t for t in catalog.TOOLS if t.committed][:12]
    alone = [_snap(staleness.product_status(t)) for t in items]
    assert [_snap(s) for s in staleness.product_statuses(items)] == alone


def test_git_is_asked_once_per_root_whether_it_answers(tmp_path, monkeypatch):
    repo, bare = str(tmp_path / 'repo'), str(tmp_path / 'bare')
    os.makedirs(repo)
    os.makedirs(bare)
    _git(repo, 'init', '-q')
    asked = []
    real = staleness._git

    def spy(*args, root):
        asked.append(root)
        return real(*args, root=root)
    monkeypatch.setattr(staleness, '_git', spy)
    monkeypatch.setattr(staleness, '_IN_GIT', set())
    assert staleness.git_available(repo) and staleness.git_available(repo)
    assert not staleness.git_available(bare) and not staleness.git_available(bare)
    assert asked == [repo, bare, bare]                                         # a yes is kept, a no asked again


def test_the_parsers_wait_for_one_lock_on_the_warnings_filters(tmp_path):
    """``warnings.catch_warnings`` is not thread-safe: the code fingerprint and the import tracer change the
    filters only while they hold ``lss_toolbox.WARNINGS``."""
    path = tmp_path / 'm.py'
    path.write_text('x = 1\n')
    done = []
    with lss_toolbox.WARNINGS:
        threads = [threading.Thread(target=lambda: done.append(fingerprint.code_bytes(b'x = 1\n'))),
                   threading.Thread(target=lambda: done.append(introspect._parse(str(path))))]
        for t in threads:
            t.start()
        for t in threads:
            t.join(0.3)
        assert done == []
    for t in threads:
        t.join(30)
    assert len(done) == 2


def test_each_item_keeps_its_own_log(tmp_path):
    """Why a pass does not read one log over every item's files (#436). The same figure was remade on main and
    on a side branch, and the side changed another file too. At the merge, git follows the parent whose figure
    is the merge's: main, the first. So the figure's last commit is main's. A log over the figure and the other
    file follows the side instead (only there are both the merge's), and meets the side's commit first."""
    root = str(tmp_path)
    _git(root, 'init', '-q', '-b', 'main')
    _write(root, 'out/a.png', 'old')
    _write(root, 'other.txt', '0')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-qm', 'c0', date='2026-01-01T00:00:00Z')
    _git(root, 'checkout', '-qb', 'side')
    _write(root, 'out/a.png', 'new')
    _git(root, 'commit', '-qam', 'c2: figure remade on the side', date='2026-01-01T00:00:02Z')
    _write(root, 'other.txt', '1')
    _git(root, 'commit', '-qam', 'c3: other file on the side', date='2026-01-01T00:00:03Z')
    _git(root, 'checkout', '-q', 'main')
    _write(root, 'out/a.png', 'new')
    _git(root, 'commit', '-qam', 'c1: the same figure remade on main', date='2026-01-01T00:00:01Z')
    _git(root, 'merge', '-q', '--no-ff', '-m', 'merge side', 'side', date='2026-01-01T00:00:04Z')
    assert staleness.last_commit(['out/a.png'], root=root)[2] == 'c1: the same figure remade on main'
    log = _git(root, 'log', '--format=@%s', '--name-only', '--', 'out/a.png', 'other.txt')
    blocks = [b.strip().split('\n') for b in log.split('@')[1:]]
    assert next(b[0] for b in blocks if 'out/a.png' in b[1:]) == 'c2: figure remade on the side'
