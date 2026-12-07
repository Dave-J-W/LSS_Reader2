"""Refuse a commit that stages private data (owner, 2026-12-02: the sessions on the owner's PC push to main
directly, and the privacy review becomes a periodic audit; this guard catches the plain mistakes before they
are published). Run by ``.githooks/pre-commit`` once a clone has ``git config core.hooksPath .githooks``;
``python .githooks/privacy_guard.py [paths]`` checks given paths (the tests use that).

It refuses:
- anything under the private folders (``PRIVATE``), even when forced past .gitignore;
- raw detector data (``RAW`` extensions) and SPEC files (first bytes ``#F ``) outside the public sample folders
  (``PUBLIC``).

It cannot judge a derived number, a figure or a file name. Names and local paths are the push guard's
(``push_guard.py``, run by ``pre-push``); derived numbers and figures are the periodic audit's
(``docs/privacy_audit.md``). ``git commit --no-verify`` skips it: only with the owner's say-so.
"""
import os
import subprocess
import sys

PRIVATE = ('sample_data/bu/', 'sample_data/private/', 'sample_data/encrypted/')
PUBLIC = ('sample_data/NX_school/', 'sample_data/pilatus1m_released/')
RAW = ('.tif', '.tiff', '.cbf', '.edf', '.h5', '.hdf5', '.nxs', '.mca', '.raw', '.img')


def staged(root):
    out = subprocess.run(['git', 'diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z'], cwd=root,
                         capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    return [p for p in out.split('\0') if p]


def is_spec(path):
    try:
        with open(path, 'rb') as f:
            return f.read(3) == b'#F '
    except OSError:
        return False


def problems(paths, root='.'):
    """(path, why) for each path the guard refuses."""
    bad = []
    for p in paths:
        q = p.replace('\\', '/')
        if q.startswith(PRIVATE):
            bad.append((p, 'a private folder'))
        elif q.startswith(PUBLIC):
            continue
        elif q.lower().endswith(RAW):
            bad.append((p, 'raw detector data outside the public sample folders'))
        elif is_spec(os.path.join(root, p)):
            bad.append((p, 'a SPEC file outside the public sample folders'))
    return bad


def main(argv):
    root = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip() \
        or '.'
    paths = argv or staged(root)
    bad = problems(paths, root)
    for p, why in bad:
        print('privacy guard: %s (%s)' % (p, why), file=sys.stderr)
    if bad:
        print('privacy guard: commit refused. Unstage these (git restore --staged <path>); the rules are in '
              'docs/PRIVACY.md.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
