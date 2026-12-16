"""Is a path in the repository's private folder? One check for the tools (fitstudies/xrf_blanks.py) and the registry
(xrf-fitbench's fitbench.registry), with the standard library only.

``private/`` at the repository root is git-ignored (``.gitignore``: ``/private/``): what lies there (a private
blank set, its runs, their reruns) is never committed. A path is in it when its real path (``os.path.realpath``:
links followed, ``..`` resolved) is that folder or lies inside it, both case folded as the system does
(``os.path.normcase``): on Windows ``Private/x`` is in it, as git, which ignores case there, takes it."""
import os


def repository_root(package_file=__file__, cwd=None):
    """The repository whose ``private/`` this is: the git checkout of the working folder ``cwd`` (default the current
    one), since the tools run from a repository's root and read their data by paths relative to it (the reader's, or
    xrf-fitbench's, which installs the reader with pip, #648, editable or not); else the checkout this package lies
    in; else the working folder itself. A checkout is a folder holding ``.git`` (a folder, or a file in a
    worktree)."""
    start = os.path.abspath(os.getcwd() if cwd is None else cwd)
    d = start
    while not os.path.exists(os.path.join(d, '.git')):
        up = os.path.dirname(d)
        if up == d:
            here = os.path.dirname(os.path.dirname(os.path.abspath(package_file)))
            return here if os.path.exists(os.path.join(here, '.git')) else start
        d = up
    return d


ROOT = repository_root()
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
