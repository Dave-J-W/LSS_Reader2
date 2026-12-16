"""Which of the reader's required packages this Python lacks (#713).

The owner ran the reader with a Python that had no openpyxl: the only sign was "No module named 'openpyxl'" from
``workbook.read_settings`` when a SPEC file opened, while the whole per-SPEC workbook (saved results, auto-save,
restored settings) silently stopped working. ``LSS_Reader.create_app`` now checks the packages that
``requirements.txt`` names at start-up and says, in one Messages line, which are missing, what stops working
without them and the command that installs them.

``find_spec`` only locates a package; nothing is imported, so the check costs milliseconds."""
import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# pip's name -> the name it is imported by, where they differ
IMPORT_NAMES = {'pillow': 'PIL', 'pyqt5': 'PyQt5', 'pymca5': 'PyMca5'}

# what stops working without each package, in the user's words
CONSEQUENCES = {
    'openpyxl': 'no workbook: results and settings are neither saved nor restored',
    'orsopy': 'no ORSO (.ort) export',
    'PyMca5': "no PyMca line ratios or PyMca fit in Fit lines",
}
# (numpy, scipy, matplotlib, PyQt5, pyqtgraph, lmfit and sympy are imported when the window is built: without them
# the reader does not start, so they need no consequence here.)

INSTALL = 'python -m pip install -r requirements.txt'


def requirement_names(path=None):
    """The distribution names in ``requirements.txt`` (``path``; default: the repository's), without version
    specifiers, extras, markers or comments, in file order. [] when the file is absent (a frozen build has
    none, and needs no check)."""
    path = path or os.path.join(ROOT, 'requirements.txt')
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    names = []
    for line in lines:
        line = line.split('#', 1)[0].strip()
        if not line or line.startswith('-'):
            continue
        m = re.match(r'[A-Za-z0-9][A-Za-z0-9._-]*', line)
        if m:
            names.append(m.group(0))
    return names


def import_name(dist):
    """The module ``dist`` is imported as."""
    return IMPORT_NAMES.get(dist.lower(), dist)


def missing(path=None):
    """The import names of the required packages this Python cannot find, in ``requirements.txt``'s order."""
    out = []
    for dist in requirement_names(path):
        mod = import_name(dist)
        try:
            found = importlib.util.find_spec(mod) is not None
        except (ImportError, ValueError):
            found = False
        if not found:
            out.append(mod)
    return out


def message(names):
    """One short line for the Messages pane naming the missing packages and what each takes away, or None when
    none is missing. The interpreter and the install command follow on a second line."""
    if not names:
        return None
    parts = ['%s (%s)' % (n, CONSEQUENCES[n]) if n in CONSEQUENCES else n for n in names]
    return ('Missing Python package%s: %s.\nInstall with: %s   (this Python: %s)'
            % ('' if len(names) == 1 else 's', '; '.join(parts), INSTALL, sys.executable))


def startup_message(path=None):
    """``message(missing(path))``, or None when ``$LSS_READER_PACKAGE_CHECK`` is '0' (the suite turns it off, so a
    test's count of messages doesn't depend on what the machine lacks)."""
    if os.environ.get('LSS_READER_PACKAGE_CHECK', '1') == '0':
        return None
    return message(missing(path))
