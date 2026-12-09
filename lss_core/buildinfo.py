"""Which commit this copy of the reader is (Help > About; owner, 2026-12-09: "make About show the commit and time").

``commit()`` gives ``(short hash, commit time)`` or None:
- a packaged build reads ``lss_core/_commit.txt``, which the build workflow writes before PyInstaller runs
  (``.github/workflows/build.yml``; one line, ``<short hash> <ISO time>``);
- a clone asks git for HEAD (the owner's testing copy, a developer's checkout), within ``GIT_TIMEOUT_S``;
- otherwise None, and About falls back to the file dates it showed before.

The time is the commit's, shown in this PC's time zone. It is not when the copy was updated: an update rewrites
only the files that changed, so the file dates About used before could be hours older than the version running.
"""
import datetime
import os
import subprocess

GIT_TIMEOUT_S = 3.0
_HERE = os.path.dirname(os.path.abspath(__file__))
COMMIT_FILE = os.path.join(_HERE, '_commit.txt')


def _parse(line):
    parts = line.split()
    if len(parts) != 2:
        return None
    sha, when = parts
    try:
        t = datetime.datetime.fromisoformat(when.replace('Z', '+00:00'))
    except ValueError:
        return None
    return sha[:8], t.astimezone()


def _from_file(path=None):
    try:
        with open(COMMIT_FILE if path is None else path, encoding='utf-8') as f:
            return _parse(f.read().strip())
    except OSError:
        return None


def _from_git(root=os.path.dirname(_HERE)):
    if not os.path.exists(os.path.join(root, '.git')):
        return None
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)     # no console flash under pythonw on Windows
    try:
        r = subprocess.run(['git', '-C', root, 'log', '-1', '--format=%h %cI'], capture_output=True, text=True,
                           timeout=GIT_TIMEOUT_S, creationflags=flags)
    except (OSError, subprocess.SubprocessError):
        return None
    return _parse(r.stdout.strip()) if r.returncode == 0 else None


def commit():
    """``(short hash, aware datetime in local time)`` of this copy, or None when it can't be told."""
    return _from_file() or _from_git()


def describe():
    """'92f6a9cf (2026-12-09 15:09)', or None."""
    c = commit()
    return None if c is None else '%s (%s)' % (c[0], c[1].strftime('%Y-%m-%d %H:%M'))
