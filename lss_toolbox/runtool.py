"""Run a tool script (or ``-m module``) inside this program, as ``python
script.py args`` would: how the packaged build, which has no Python of its
own, runs the Tools collection (``LSS_Reader --run-tool script args``,
``lss_toolbox.python_command``; owner, 2026-12-02).

- The script runs as ``__main__`` from its own module name, with its folder
  first on ``sys.path`` as Python puts it, so that what it imports from
  beside itself (``xrf_blanks``, ``synth``) is found.
- It runs through ``runpy.run_module``, so ``__main__`` carries the
  module's name: a worker process of ``multiprocessing`` started by spawn
  (Windows, macOS) imports the script by that name and finds the functions
  it was sent (the frozen program cannot re-run a script by path). The
  program calls ``multiprocessing.freeze_support()`` before anything else.
- A program built without a console (Windows, macOS) may start with
  ``sys.stdout`` None; the pipes the Tools window gives it are opened
  instead, line-buffered, so that its output reaches the window as it runs.

Usable in a source checkout too (``python -m lss_toolbox.runtool script``),
which is how the tests check it.
"""
import io
import os
import runpy
import sys

from . import ROOT


def _stream(fd):
    try:
        return io.TextIOWrapper(io.FileIO(fd, 'w', closefd=False), encoding='utf-8', errors='replace',
                                line_buffering=True)
    except (OSError, ValueError):
        pass
    if sys.platform == 'win32':
        try:
            import ctypes
            import msvcrt
            h = ctypes.windll.kernel32.GetStdHandle(-11 if fd == 1 else -12)
            if h not in (0, -1, None):
                return io.TextIOWrapper(io.FileIO(msvcrt.open_osfhandle(h, os.O_WRONLY), 'w'), encoding='utf-8',
                                        errors='replace', line_buffering=True)
        except (OSError, ValueError, AttributeError):
            pass
    return open(os.devnull, 'w', encoding='utf-8')


def streams():
    """Give the run a stdout and a stderr, line-buffered (the window reads
    them as they come; a frozen program may ignore PYTHONUNBUFFERED) and in
    UTF-8, as the window and ``output.txt`` read them (a frozen program may
    ignore PYTHONIOENCODING: on Windows the windowed build wrote cp1252 into
    the pipe, measured 2026-12-02)."""
    for fd, name in ((1, 'stdout'), (2, 'stderr')):
        s = getattr(sys, name)
        if s is None:
            setattr(sys, name, _stream(fd))
        else:
            try:
                s.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
            except (AttributeError, ValueError):
                try:
                    s.reconfigure(line_buffering=True)
                except (AttributeError, ValueError):
                    pass


def main(argv):
    """``argv``: ``[script, args...]`` or ``['-m', module, args...]``.
    Returns the exit code (a script's ``sys.exit`` code passes through)."""
    if not argv:
        print('usage: --run-tool SCRIPT [ARGS...] | --run-tool -m MODULE [ARGS...]', file=sys.stderr)
        return 2
    streams()
    if argv[0] == '-m':
        name, rest, folder = argv[1], argv[2:], os.getcwd()
        sys.argv = [name] + rest
    else:
        script = os.path.abspath(argv[0])
        folder = os.path.dirname(script)
        name = os.path.splitext(os.path.basename(script))[0]
        sys.argv = [script] + argv[1:]
    for p in (ROOT, folder):
        if p in sys.path:
            sys.path.remove(p)
    sys.path[:0] = [folder, ROOT]
    try:
        runpy.run_module(name, run_name='__main__', alter_sys=True)
    except SystemExit as e:
        code = e.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
