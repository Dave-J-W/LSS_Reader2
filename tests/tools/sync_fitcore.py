"""Vendor xrf-fitbench's fitcore/ into lss_core/fitcore/ at a fitbench commit, and pin it (#447).

    python tests/tools/sync_fitcore.py <xrf-fitbench checkout> [--rev REV] [--check]

The fit code is mastered in xrf-fitbench (the owner, 2026-12-04, xrf-fitbench#14). Every file under its
``fitcore/`` is copied as it is committed at REV (default: the checkout's HEAD), read with ``git show REV:path``,
so that a change not yet committed there is never copied. The one exception is ``_deps.py``, which differs
between the two repositories: the reader's own imports ``lss_core.errors``, ``absorbers`` and ``progress``. Files
here that are no longer in fitbench's ``fitcore/`` are removed. ``lss_core/fitcore/PINNED.md`` is then rewritten
with REV's full commit id, the date, and each file's git blob id, and ``tests/test_fitcore_pin.py`` checks them.
``--check`` changes nothing: it lists the files that differ from REV.

After a sync, run the reader's tests of the fits. If output numbers change, add the ``docs/OUTPUT_DECISIONS.md``
row (rule 1) in the same commit, which names the fitbench commit.

The checkout's location is used only to run git there; it is never written into a file.
"""
import argparse
import datetime
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent      # the reader's repository (this file is in tests/tools/)
SRC = 'fitcore/'                                            # in xrf-fitbench
DEST = 'lss_core/fitcore'                                   # here
PAGE = DEST + '/PINNED.md'
OWN = ('_deps.py', 'PINNED.md')                             # the reader's own files there, never copied or pinned
ROW = re.compile(r'^\|\s*`([^`|]+)`\s*\|\s*`([^`|]+)`\s*\|\s*`([0-9a-f]{40})`\s*\|\s*$')
COMMIT = re.compile(r'^xrf-fitbench commit:\s*`([0-9a-f]{40})`', re.M)

HEAD = """# lss_core/fitcore: xrf-fitbench's fitcore, vendored

**Do not edit these files here.** The fit code is mastered in xrf-fitbench's `fitcore/` (the owner, 2026-12-04;
xrf-fitbench#14, #447, `docs/notes/2026-12-04-fit-code-moves-to-fitbench.md`). A fit change is made and tested
there, merged, then brought here with `python tests/tools/sync_fitcore.py <xrf-fitbench checkout> --rev <commit>`,
which copies the files as they are at that commit and rewrites this page. `tests/test_fitcore_pin.py` fails when a
file here differs from its blob below, or is here without being listed.

The reader's own files here, never synced: `_deps.py` (what fitcore takes from `lss_core.errors`, `absorbers` and
`progress`) and this page.

"""


def blob_id(data):
    """The git blob id of ``data`` as git stores a text file (CRLF read as LF, as core.autocrlf checks it out)."""
    data = data.replace(b'\r\n', b'\n')
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def read_pin(root=ROOT):
    """(commit, [(file here, file in xrf-fitbench, blob)]) from lss_core/fitcore/PINNED.md."""
    text = (Path(root) / PAGE).read_text(encoding='utf-8')
    m = COMMIT.search(text)
    rows = [ROW.match(ln).groups() for ln in text.splitlines() if ROW.match(ln)]
    return (m.group(1) if m else None), rows


def render(commit, rows, date=None):
    body = '\n'.join('| `%s` | `%s` | `%s` |' % r for r in sorted(rows))
    return HEAD + 'xrf-fitbench commit: `%s`\n\nSynced: %s\n\n| file here | file in xrf-fitbench | git blob |\n' \
                  '|---|---|---|\n%s\n' % (commit, date or datetime.date.today().isoformat(), body)


def _git(checkout, *args):
    done = subprocess.run(['git', '-C', str(checkout)] + list(args), capture_output=True)
    if done.returncode:
        raise SystemExit('git %s failed: %s' % (' '.join(args), done.stderr.decode('utf-8', 'replace').strip()))
    return done.stdout


def wanted(checkout, commit):
    """[(file here, file in xrf-fitbench)] for every file of fitcore/ at ``commit`` but the reader's own."""
    names = _git(checkout, 'ls-tree', '-r', '--name-only', commit, SRC).decode().split()
    out = []
    for n in names:
        rel = n[len(SRC):]
        if rel in OWN or '__pycache__' in rel:
            continue
        out.append((DEST + '/' + rel, n))
    if not out:
        raise SystemExit('%s has no %s at %s' % (checkout, SRC, commit[:12]))
    return out


def present(root=ROOT):
    """The files now in lss_core/fitcore/ but the reader's own, as repository paths."""
    base = Path(root) / DEST
    return {p.relative_to(root).as_posix() for p in base.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and p.relative_to(base).as_posix() not in OWN}


def sync(checkout, rev='HEAD', check=False, root=ROOT):
    commit = _git(checkout, 'rev-parse', '--verify', rev + '^{commit}').decode().strip()
    rows, changed = [], []
    want = wanted(checkout, commit)
    for here, there in want:
        data = _git(checkout, 'show', '%s:%s' % (commit, there)).replace(b'\r\n', b'\n')
        target = Path(root) / here
        old = target.read_bytes().replace(b'\r\n', b'\n') if target.is_file() else None
        if old != data:
            changed.append(here)
            if not check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        rows.append((here, there, blob_id(data)))
    gone = sorted(present(root) - {h for h, _ in want})
    changed += gone
    if not check:
        for g in gone:
            (Path(root) / g).unlink()
        (Path(root) / PAGE).write_text(render(commit, rows), encoding='utf-8', newline='\n')
    return commit, changed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('checkout', help='an xrf-fitbench checkout (only git is run there)')
    ap.add_argument('--rev', default='HEAD', help='the xrf-fitbench commit to copy from (default: HEAD)')
    ap.add_argument('--check', action='store_true', help='change nothing; list the files that differ')
    a = ap.parse_args(argv)
    commit, changed = sync(a.checkout, a.rev, a.check)
    print('xrf-fitbench %s: %d file(s) %s%s' % (commit[:12], len(changed), 'differ' if a.check else 'changed',
                                               (': ' + ', '.join(changed)) if changed else ''))
    return 1 if a.check and changed else 0


if __name__ == '__main__':
    sys.exit(main())
