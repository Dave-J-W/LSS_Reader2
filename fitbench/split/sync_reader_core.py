"""Refresh the pinned copy of the reader's modules (reader_core/) from an LSS_Reader2 checkout, and its pin.

    python scripts/sync_reader_core.py <LSS_Reader2 checkout> [--rev REV] [--add lss_core/x.py ...] [--check]

Each file listed in reader_core/PINNED.md is copied as it is committed at REV (default: the checkout's HEAD),
read with ``git show REV:path``, so a change not yet committed in the checkout is never copied. ``--add`` pins
more of the reader's files (an lss_core path; it lands under reader_core/ at the same relative place). The page
is then rewritten with REV's full commit id, the date, and each file's git blob id, which
tests/test_reader_core_pin.py checks. ``--check`` changes nothing: it says which files differ from REV.

After the copy, the relative imports of the pinned modules are read, and any module they import at their top
level that is not pinned is named (a lazy import inside a function is named as a note): the copy must stay
closed under the imports the bench runs.

The checkout's location is used only to run git there; it is never written into a file.
"""
import argparse
import datetime
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent       # the bench's repository (this file is in scripts/)
PIN_DIR = 'reader_core'
PAGE = PIN_DIR + '/PINNED.md'
TEMPLATE = Path(__file__).resolve().parent / 'PINNED.md'     # beside this script when it is run from fitbench/split/
ROW = re.compile(r'^\|\s*`?([^|`]+?)`?\s*\|\s*`?([^|`]+?)`?\s*\|\s*`?([0-9a-f]{40})`?\s*\|\s*$')
COMMIT = re.compile(r'^LSS_Reader2 commit:\s*`([0-9a-f]{7,40})`', re.M)


def blob_id(data):
    """The git blob id of ``data`` as git stores a text file (CRLF read as LF, as core.autocrlf checks it out)."""
    data = data.replace(b'\r\n', b'\n')
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def read_pin(root=ROOT):
    """(commit, [(file here, file in LSS_Reader2, blob)]) from reader_core/PINNED.md."""
    text = (Path(root) / PAGE).read_text(encoding='utf-8')
    m = COMMIT.search(text)
    rows = [ROW.match(ln).groups() for ln in text.splitlines() if ROW.match(ln)]
    rows = [r for r in rows if r[0] != 'file here']
    return (m.group(1) if m else None), rows


def render(commit, rows, text, date=None):
    """The page: ``text`` (the template, or the page already rendered) with the commit, the date and one table
    row per file."""
    if '{rows}' not in text:                       # an already rendered page: keep its prose, redo the fields
        head = text.split('LSS_Reader2 commit:')[0]
        text = head + 'LSS_Reader2 commit: `{commit}`\n\nSynced: {date}\n\n| file here | file in LSS_Reader2 | ' \
                      'git blob |\n|---|---|---|\n{rows}\n'
    body = '\n'.join('| `%s` | `%s` | `%s` |' % r for r in sorted(rows))
    return text.replace('{commit}', commit).replace('{date}', date or datetime.date.today().isoformat()) \
        .replace('{rows}', body)


_DEFAULT = '# reader_core: a pinned copy\n\nLSS_Reader2 commit: `{commit}`\n\nSynced: {date}\n\n' \
           '| file here | file in LSS_Reader2 | git blob |\n|---|---|---|\n{rows}\n'


def _git(checkout, *args):
    done = subprocess.run(['git', '-C', str(checkout)] + list(args), capture_output=True)
    if done.returncode:
        raise SystemExit('git %s failed: %s' % (' '.join(args), done.stderr.decode('utf-8', 'replace').strip()))
    return done.stdout


def here_of(lss_path):
    """lss_core/x.py -> reader_core/x.py."""
    if not lss_path.startswith('lss_core/'):
        raise SystemExit('%s: only files of lss_core/ are pinned' % lss_path)
    return PIN_DIR + '/' + lss_path[len('lss_core/'):]


_REL = re.compile(r'^(\s*)from\s+\.(\w*)\s+import\s+([\w, ()]+)', re.M)


def unpinned_imports(root, rows):
    """[(file, module, lazy)] of the pinned modules' relative imports that name a module not pinned."""
    pinned = {Path(h).stem for h, _, _ in rows if h.endswith('.py')}
    out = []
    for here, _, _ in rows:
        if not here.endswith('.py'):
            continue
        text = (Path(root) / here).read_text(encoding='utf-8', errors='replace')
        for indent, mod, names in _REL.findall(text):
            mods = [mod] if mod else [n.split(' as ')[0].strip(' ()') for n in names.split(',')]
            for m in mods:
                if m and m not in pinned:
                    out.append((here, m, bool(indent)))
    return sorted(set(out))


def sync(checkout, rev='HEAD', add=(), check=False, root=ROOT, template=None):
    commit = _git(checkout, 'rev-parse', '--verify', rev + '^{commit}').decode().strip()
    _, rows = read_pin(root) if (Path(root) / PAGE).is_file() else (None, [])
    wanted = {lss: here for here, lss, _ in rows}
    for lss in add:
        wanted[lss] = here_of(lss)
    new_rows, changed = [], []
    for lss, here in sorted(wanted.items()):
        data = _git(checkout, 'show', '%s:%s' % (commit, lss)).replace(b'\r\n', b'\n')
        target = Path(root) / here
        old = target.read_bytes().replace(b'\r\n', b'\n') if target.is_file() else None
        if old != data:
            changed.append(here)
            if not check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        new_rows.append((here, lss, blob_id(data)))
    if check:
        return commit, changed, []
    page = Path(root) / PAGE
    for t in (template, page, TEMPLATE):
        if t is not None and Path(t).is_file():
            text = Path(t).read_text(encoding='utf-8')
            break
    else:
        text = _DEFAULT
    page.write_text(render(commit, new_rows, text), encoding='utf-8', newline='\n')
    return commit, changed, unpinned_imports(root, new_rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('checkout', help='an LSS_Reader2 checkout (only git is run there)')
    ap.add_argument('--rev', default='HEAD', help='the LSS_Reader2 commit to copy from (default: HEAD)')
    ap.add_argument('--add', nargs='*', default=[], help='more lss_core files to pin (lss_core/x.py)')
    ap.add_argument('--check', action='store_true', help='change nothing; list the files that differ')
    a = ap.parse_args(argv)
    commit, changed, missing = sync(a.checkout, a.rev, a.add, a.check)
    print('LSS_Reader2 %s: %d file(s) %s%s' % (commit[:12], len(changed), 'differ' if a.check else 'changed',
                                              (': ' + ', '.join(changed)) if changed else ''))
    for here, mod, lazy in missing:
        print('%s imports .%s, which is not pinned%s' % (here, mod, ' (inside a function)' if lazy else ''))
    return 1 if (a.check and changed) or any(not lazy for _, _, lazy in missing) else 0


if __name__ == '__main__':
    sys.exit(main())
