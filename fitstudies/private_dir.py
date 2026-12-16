"""Is a path in the repository's private folder? One check for the tools (fitstudies/xrf_blanks.py) and the registry
(xrf-fitbench's fitbench.registry), with the standard library only.

``private/`` at the repository root is git-ignored (``.gitignore``: ``/private/``): what lies there (a private
blank set, its runs, their reruns) is never committed. A path is in it when its real path (``os.path.realpath``:
links followed, ``..`` resolved) is that folder or lies inside it, both case folded as the system does
(``os.path.normcase``): on Windows ``Private/x`` is in it, as git, which ignores case there, takes it."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = 'private'
PRIVATE = os.path.join(ROOT, NAME)


def _real(path):
    return os.path.normcase(os.path.realpath(path))


def is_private(path, base=ROOT, top=None):
    """True when ``path`` is the private folder ``top`` (default the repository's, PRIVATE) or lies inside it. A
    relative ``path`` is taken from ``base`` (default the repository root; a tool's command line passes its working
    folder). An empty path or None: False."""
    if not path:
        return False
    path = os.fspath(path)
    if not os.path.isabs(path):
        path = os.path.join(os.fspath(base), path)
    p, t = _real(path), _real(PRIVATE if top is None else top)
    return p == t or p.startswith(t.rstrip(os.sep) + os.sep)


def is_under(path, top, base=None):
    """True when ``path`` (relative ones from ``base``, default the working folder) is ``top`` or lies inside it,
    by real paths, case folded as the system does."""
    return is_private(path, base=os.getcwd() if base is None else base, top=top)
