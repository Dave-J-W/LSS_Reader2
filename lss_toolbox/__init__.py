"""The reader's Tools collection: every demonstration and figure generator
of the repository, run from the repository's own code (owner, 2026-11-23:
"Make sure they are generated without staleness, meaning they are built
from what's in the repo and so don't drift").

- ``catalog``: what exists (one entry per menu item: the script, what it
  demonstrates, where its committed products live, the documented
  variations "change this parameter and regenerate to show that");
- ``introspect``: what a script accepts, read from the script itself (its
  argparse parser, captured in a subprocess; its docstring; the repository
  files it imports);
- ``staleness``: whether committed products predate a change to the code
  that makes them: the verified record the audit writes
  (``verified.json``), else git history of the generator and what it
  imports; ``fingerprint`` (code without docstrings and comments) and
  ``trace`` (what a run imported and read) serve it;
- ``runner``: the command line of a run, its output folder, its record;
- ``render``: ``docs/TOOLS.md``, written from the catalogue (a test keeps
  it in step);
- ``window`` / ``menu`` (Qt): the Tools window with one page per item, and
  the Tools menu the reader installs (``menu.install(main_window)``);
- ``studies`` / ``studyview`` (Qt): the Studies window, Tools > Studies…:
  the summaries and figures of docs/studies and, once downloaded, of the
  private repository LSS_Reader2-private (owner, 2026-12-08).

Runs as its own program too: ``python -m lss_toolbox`` (the window),
``python -m lss_toolbox --render`` (rewrites docs/TOOLS.md),
``python -m lss_toolbox --stale`` (staleness of every committed product),
``python -m lss_toolbox --audit --record`` (rerun, compare, keep what
matched).
Nothing here is imported by ``lss_core``; the GUI-free parts need no Qt.
"""
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Held while a parse changes the warnings filters (``warnings.catch_warnings`` is not thread-safe). A staleness
# pass runs its items side by side in threads (#436): a filter one thread sets or restores must not reach another
# thread's parse (under ``-W error`` a warning would become a SyntaxError, and a module would count as data).
WARNINGS = threading.Lock()


def packaged():
    """Whether this is the packaged build (PyInstaller): the tools are
    bundled beside the program and run through the program itself
    (``LSS_Reader --run-tool``, ``lss_toolbox.runtool``), the committed
    products and git are not there."""
    return bool(getattr(sys, 'frozen', False))


RUN_TOOL = '--run-tool'


def module_of(script, root=ROOT):
    """The dotted name of ``script`` when it is a module of one of the
    repository's top-level packages (``fitstudies/mca_scatter.py`` ->
    'fitstudies.mca_scatter', #648), else None (a plain script such as
    ``tests/tools/burn_figures.py``). Such a module imports its package's
    other modules by their full names, so it runs as ``python -m`` from the
    root, never by its path. ``script``: repository-relative or absolute."""
    rel = os.path.relpath(script, root) if os.path.isabs(script) else script
    parts = rel.replace(os.sep, '/').split('/')
    if len(parts) == 2 and parts[1].endswith('.py') and parts[1] != '__init__.py' \
            and os.path.isfile(os.path.join(root, parts[0], '__init__.py')):
        return parts[0] + '.' + parts[1][:-3]
    return None


def script_args(script, root=ROOT):
    """The interpreter's arguments that run ``script`` (repository-relative)
    as its command does: ``['-m', module]`` for a package's module
    (``module_of``), else the script's path under ``root``."""
    mod = module_of(script, root)
    return ['-m', mod] if mod else [os.path.join(root, script)]


def python_command(args):
    """(program, arguments) that run Python with ``args`` (``[script, ...]``
    or ``['-m', module, ...]``): this Python in a source checkout; in the
    packaged build, which has no Python of its own, the program itself with
    ``--run-tool`` (``lss_toolbox.runtool``)."""
    if packaged():
        return sys.executable, [RUN_TOOL] + list(args)
    return sys.executable, list(args)


def available():
    """(True, '') when tools can be run: a source checkout with tests/tools
    and a Python interpreter, or the packaged build with the tools bundled
    (2026-12-02); else (False, why)."""
    if not os.path.isdir(os.path.join(ROOT, 'tests', 'tools')):
        if packaged():
            return False, 'This build was made without the tools (tests/tools is not beside the program).'
        return False, 'tests/tools is not beside the program (not a source checkout).'
    return True, ''
