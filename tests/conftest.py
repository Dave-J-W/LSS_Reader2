"""Shared fixtures.

The application loads its .ui files relative to the working directory and
needs a QApplication, so tests run from the repository root on the offscreen
Qt platform. Modal dialogs are replaced by recorders so nothing blocks, and
exceptions raised inside Qt slots are collected instead of aborting the
interpreter.
"""
import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('MPLBACKEND', 'Agg')
# keep every log the program writes out of the repository and sample data;
# the three temporary folders made here are removed when the process ends
import atexit  # noqa: E402
import contextlib  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402


def _temp_folder(prefix):
    path = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, path, ignore_errors=True)
    return path


os.environ['LSS_READER_LOG_DIR'] = _temp_folder('lss_reader_test_logs_')
# draw image-list selections at once (the 150 ms merge of rapid clicks is
# tested on its own in test_lss_core.py)
os.environ['LSS_READER_SELECTION_DELAY_MS'] = '0'
# D1 (owner's revised Q5): the program takes the workbook's lock when a SPEC file is opened, which would
# write a .lock file into sample_data/ before a test moves window.directory; the tests take it when the
# workbook is first needed (test_gui_reader_lock.py turns the opening lock on, in tmp_path)
os.environ['LSS_READER_LOCK_AT_OPEN'] = '0'
# preferences go to a temporary file, never to ~/.lss_reader
os.environ['LSS_READER_PREFS'] = os.path.join(_temp_folder('lss_reader_test_prefs_'), 'preferences.json')
# never write to the user's disk cache from the tests
os.environ['LSS_READER_DISK_CACHE'] = _temp_folder('lss_reader_test_cache_')
# the experiment layout's default output folder, per test process (#454: the sweep's parallel workers saved one
# ~/.lss_reader workbook, and one worker's os.replace took another's .tmp)
os.environ['LSS_READER_LAYOUT_OUT'] = _temp_folder('lss_reader_test_layout_')
# no pool of worker processes (#424) unless a test starts one with its own count (test_procpool.py): every
# test process of the suite would otherwise start its own
os.environ['LSS_READER_PROCESSES'] = '0'
# behaviour that starts by itself is off in the suite (#439, point 4): Live at opening (#434; else every test that
# opens a file starts a 5 s timer) and the GID burn's automatic burn test (#431; else every test that shows a burn
# measures every frame). The tests of those features turn them on with monkeypatch.setenv(..., '1').
os.environ['LSS_READER_LIVE_AT_OPEN'] = '0'
os.environ['LSS_READER_GID_AUTO_BURN'] = '0'
# #713: start-up's check for missing required packages is off too, so a test's count of messages doesn't depend on
# what this machine lacks (PyMca5, say); tests/test_requirements_check.py turns it on
os.environ['LSS_READER_PACKAGE_CHECK'] = '0'
# #374: the stitched output's bootstrap step error (the default, 150-1000 refits a join) would add about a second to
# every Ref Patch of the suite: the fit's own error here; tests/test_step_bootstrap.py turns it on
os.environ['LSS_READER_STEP_ERROR'] = 'sandwich'
# the image cache's default budget is a quarter of the machine's memory (4 GB
# here) in every test process; each test's data are new files, never hit again
os.environ.setdefault('LSS_READER_RAM_CACHE_MB', '512')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

import numpy as np  # noqa: E402
import pytest  # noqa: E402

# ---- parallel by default (2026-11-23) ---------------------------------------
# With pytest-xdist installed (requirements-dev.txt), a plain `pytest` runs on
# one worker per CPU, as many as memory allows; give -n yourself to choose
# (-n0: in this process, e.g. to use a debugger). Without pytest-xdist
# everything runs here as before. These stay in one process: the timing
# benchmarks (-m bench), and regenerating stored results (LSS_UPDATE_CRASHES,
# LSS_UPDATE_GOLDEN, and the tabs' fingerprints LSS_UPDATE_BURN_TABS,
# LSS_UPDATE_MCA_TAB and LSS_UPDATE_REF_TAB, #525), whose tests rewrite shared
# files.
SERIAL_ENV = ('LSS_UPDATE_CRASHES', 'LSS_UPDATE_GOLDEN', 'LSS_UPDATE_BURN_TABS', 'LSS_UPDATE_MCA_TAB',
              'LSS_UPDATE_REF_TAB')
WORKER_MEMORY_MB = 2048          # a worker of the quick suite peaks near 1.6 GB (measured 2026-11-24)


SHARD_ENV = 'LSS_SHARD'      # 'i/N': only the i-th of N parts (CI runs the quick suite as N jobs, tests.yml)
# each test module's measured time (s), written by tests/tools/quick_durations.py from junit files (#673)
DURATIONS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'quick_durations.json')


def _module_times():
    """{module: seconds} from the durations file, or {} when it is missing or unreadable."""
    import json
    try:
        with open(DURATIONS_FILE, encoding='utf-8') as f:
            table = json.load(f)
        return {str(k): float(v) for k, v in table.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def shard_of(nodeids, shard):
    """The test ids of shard 'i/N': the i-th of N parts, filled module by module from each module's measured time
    (#673, the issue on balancing CI's quick parts).

    By module: a module's fixtures (its windows, its synthetic data sets) are built once per process that runs it,
    so a module kept whole in one part builds them once, where every 4th test in sorted order put each module in
    every part. By time: the modules take from 0.1 s to minutes, so equal counts of tests are not equal times. The
    parts are filled longest first, each module to the part with the least time so far (ties to the lower part);
    equal times are taken in name order, so every process gets the same split. A module's time comes from
    ``quick_durations.json`` beside this file (``DURATIONS_FILE``); a module missing from it gets the median module
    time, and every module the same time when the file is missing or unreadable."""
    try:
        i, n = (int(x) for x in shard.split('/'))
    except ValueError:
        i = n = 0
    if not 1 <= i <= n:
        raise pytest.UsageError('%s=%s: give i/N with 1 <= i <= N' % (SHARD_ENV, shard))
    modules = {}
    for nodeid in nodeids:
        modules.setdefault(nodeid.split('::')[0], []).append(nodeid)
    known = _module_times()
    fill = float(np.median(list(known.values()))) if known else 1.0
    times = {m: known.get(m, fill) for m in modules}
    loads = [0.0] * n
    mine = set()
    for module in sorted(modules, key=lambda m: (-times[m], m)):
        part = min(range(n), key=lambda k: (loads[k], k))
        loads[part] += times[module]
        if part == i - 1:
            mine.update(modules[module])
    return mine


@pytest.hookimpl(tryfirst=True)       # before -m deselects by marker
def pytest_collection_modifyitems(config, items):
    shard = os.environ.get(SHARD_ENV)
    if shard:
        mine = shard_of([it.nodeid for it in items], shard)
        dropped = [it for it in items if it.nodeid not in mine]
        if dropped:
            config.hook.pytest_deselected(items=dropped)
            items[:] = [it for it in items if it.nodeid in mine]


def _wants_serial(config):
    import re
    mark = config.getoption('markexpr', '') or ''
    return (any(os.environ.get(k) for k in SERIAL_ENV)
            or re.search(r'(?<!not )\bbench\b', mark) is not None)


@pytest.hookimpl(tryfirst=True)
def pytest_cmdline_main(config):
    if not hasattr(config.option, 'numprocesses'):        # pytest-xdist not installed
        return None
    if os.environ.get('PYTEST_XDIST_WORKER') or hasattr(config, 'workerinput'):
        return None    # a worker: xdist resets its -n to None, and a default here would start workers of workers
    if config.option.numprocesses is None:                 # no -n given
        if _wants_serial(config):
            config.option.numprocesses = 0
        else:
            config.option.numprocesses = 'auto'
            if config.option.dist == 'no':
                config.option.dist = 'worksteal'           # tests of very unequal length
    return None


def _available_memory_mb():
    try:
        with open('/proc/meminfo') as f:
            info = dict(line.split(':', 1) for line in f)
        return int(info['MemAvailable'].split()[0]) // 1024
    except (OSError, KeyError, ValueError):
        try:
            return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_AVPHYS_PAGES') // 2 ** 20
        except (AttributeError, ValueError, OSError):
            return None


@pytest.hookimpl(optionalhook=True)                   # a known hook only when pytest-xdist is installed
def pytest_xdist_auto_num_workers(config):
    """-n auto: the CPUs this process may use, at most one worker per
    WORKER_MEMORY_MB of available memory, at least one."""
    try:
        cpus = len(os.sched_getaffinity(0))
    except AttributeError:
        cpus = os.cpu_count() or 1
    mem = _available_memory_mb()
    by_memory = cpus if mem is None else max(1, mem // WORKER_MEMORY_MB)
    return max(1, min(cpus, by_memory))


def _escape_button(box):
    """The button Qt 5.15's QMessageBoxPrivate::detectEscapeButton picks: the one set, else the standard Cancel,
    else a single button, else the only RejectRole button, else the only NoRole button; None when none is."""
    from PyQt5.QtWidgets import QMessageBox
    if box.escapeButton() is not None:
        return box.escapeButton()
    if box.button(QMessageBox.Cancel) is not None:
        return box.button(QMessageBox.Cancel)
    buttons = box.buttons()
    if len(buttons) == 1:
        return buttons[0]
    for role in (QMessageBox.RejectRole, QMessageBox.NoRole):
        found = [b for b in buttons if box.buttonRole(b) == role]
        if len(found) == 1:
            return found[0]
    return None


def _offscreen_box_show(self, event):
    """QMessageBox.showEvent on Windows under the offscreen and minimal platforms (#845): Qt's own adds Ok to a box
    with no buttons, sizes the box, then greys the native system menu's Close, a call that dereferences the missing
    native interface there and kills the process. This does the first two, then QDialog's."""
    from PyQt5.QtWidgets import QDialog, QMessageBox
    if not self.buttons():
        self.addButton(QMessageBox.Ok)
    self.adjustSize()
    QDialog.showEvent(self, event)


def _offscreen_box_close(self, event):
    """QMessageBox.closeEvent beside ``_offscreen_box_show`` (#845): Qt's refuses a close when its escape button,
    found in the showEvent this stand-in skips, is none; so does this, with the same rule (``_escape_button``)."""
    from PyQt5.QtWidgets import QDialog
    if _escape_button(self) is None:
        event.ignore()
        return
    QDialog.closeEvent(self, event)


def _offscreen_platform_on_windows():
    """Whether Qt 5.15's QMessageBox.showEvent would crash here (#845): Windows, and the application's platform the
    offscreen or the minimal one, as Qt names it (``QT_QPA_PLATFORM`` may carry options after a colon)."""
    from PyQt5.QtGui import QGuiApplication
    return sys.platform == 'win32' and QGuiApplication.platformName() in ('offscreen', 'minimal')


def _message_boxes_show_offscreen():
    """#845: on Windows, a QMessageBox made in Python and shown (not exec'd) under the offscreen or minimal platform
    kills the process (Qt 5.15.2, the only Qt wheel for Windows; ``tests/test_gui_message_box_shows.py`` says why).
    There, and only there, QMessageBox gets the Python stand-ins above; Linux CI and the real Windows platform keep
    Qt's own. They reach boxes made in Python only: Qt's static boxes (``QMessageBox.question`` and the like) still
    crash there, and the ``recorder`` fixture replaces them in every test that reaches one. Where the stand-ins differ
    from Qt 5.15 (none of it met by the program's boxes): Esc does nothing (Qt's key handling finds no escape button);
    a close does not set ``clickedButton``, nor does a show reset it; the escape button is found at the close, not the
    show; no details button is added (``setDetailedText``); and a box left with no buttons on purpose gets Ok."""
    if not _offscreen_platform_on_windows():
        return
    from PyQt5.QtWidgets import QMessageBox
    QMessageBox.showEvent = _offscreen_box_show
    QMessageBox.closeEvent = _offscreen_box_close


@pytest.fixture(scope='session')
def qapp():
    import gc
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(['lss-reader-tests'])
    _message_boxes_show_offscreen()
    import mainwindow  # noqa: F401  (imported once, then frozen:)
    gc.collect()
    gc.freeze()        # import-time objects skip every later collection (115 -> 3-16 ms)
    yield app


def _owned_by_python(w):
    """A top-level widget that is not a window of the program: a menu (pyqtgraph keeps several, one per plot) or a
    bare hidden widget with nothing in it (pyqtgraph's too). The Python objects that made them still hold them,
    so deleting them from here aborts the process at the next garbage collection (#465)."""
    from PyQt5 import QtWidgets
    return isinstance(w, QtWidgets.QMenu) or (type(w) is QtWidgets.QWidget and not w.isVisible()
                                              and not w.children())


def windows_innermost_first(app):
    """The top-level widgets ``free_windows`` closes and frees, each child window before the window it is a child of.

    #759: left out are the popups (``Qt.Popup``: a combo box's list, a menu). A popup belongs to its widget and goes
    with it; a combo box whose popup was deleted on its own keeps a dangling pointer to it, and the next thing that
    touches the combo box (a style, a palette, its own deletion) is an access violation (MEASURED 2026-12-17: every
    time, a lone QComboBox under QT_QPA_PLATFORM=offscreen; the Experiment layout window, opened from the View menu,
    leaves about a dozen such popups listed). Child windows come first so that their own ``closeEvent`` (the
    Experiment layout window stops its runs and timers there) runs before anything of theirs is freed, as #589 has it
    for every window.
    """
    from PyQt5 import QtCore, sip

    def depth(w):
        n, p = 0, w.parentWidget()
        while p is not None:
            n, p = n + 1, p.parentWidget()
        return n

    ws = [w for w in app.topLevelWidgets() if not sip.isdeleted(w)
          and w.windowType() not in (QtCore.Qt.Desktop, QtCore.Qt.Popup, QtCore.Qt.ToolTip) and not _owned_by_python(w)]
    return sorted(ws, key=depth, reverse=True)       # stable: windows at one depth keep Qt's order


def free_windows(app):
    """Delete every top-level window and dialog still open, and free them.

    A window closed with close() + deleteLater() is not deleted when no
    event loop runs (processEvents does not handle deferred deletes), and
    the window's own signal connections keep its Python side alive: each
    test leaked a whole window (about 110 MB with data). Exceptions raised
    by slots meanwhile are collected and returned, not left to abort the
    process (PyQt5 aborts on an unhandled slot exception).
    """
    import gc
    from PyQt5 import QtCore, QtWidgets, sip
    raised = []
    hook = sys.excepthook
    sys.excepthook = lambda t, v, tb: raised.append((t, v, tb))
    try:
        for w in windows_innermost_first(app):
            if sip.isdeleted(w):
                # gone since the list was made: a bare QWidget, freed while a window before it in the list closed
                # (#439, MEASURED 2026-12-08 with QT_QPA_PLATFORM=windows)
                continue
            # #589: on a real display (QT_QPA_PLATFORM=windows) a window freed together with its tab widgets
            # crashed the process about one run in two (tests/test_gui_burn_dose.py, -n 4: 10 of 20). The window
            # closed and its events handled, then its tab widgets freed, innermost first, then the window: none
            # in 30 (MEASURED 2026-12-16; the tab widgets first without the close before: 1 in 44)
            w.close()
            app.processEvents()
            if sip.isdeleted(w):            # a window that deletes itself on close (WA_DeleteOnClose): gone
                continue
            for tabs in reversed(w.findChildren(QtWidgets.QTabWidget)):
                # #759: only its own; a child window's (the Experiment layout window's) were freed with it, after
                # its close, since child windows come first
                if not sip.isdeleted(tabs) and tabs.window() is w:
                    tabs.deleteLater()
                    app.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
            if not sip.isdeleted(w):        # its own close may have deleted it meanwhile
                w.deleteLater()
        app.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
        app.processEvents()
        app.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    finally:
        sys.excepthook = hook
    if 'matplotlib.pyplot' in sys.modules:
        sys.modules['matplotlib.pyplot'].close('all')
    gc.collect()
    return raised


# the program's own background threads that end with their work: BackgroundTask ('lss-task') and progress.map_items'
# pool ('lss-map', shut down when the map ends). Not the window's remake pool ('remake_N'): its idle worker lives as
# long as the window's pool, so waiting for it would only spend the whole wait (MEASURED 2026-12-21)
_BACKGROUND_PREFIXES = ('lss-task', 'lss-map')
BACKGROUND_WAIT_S = 20.0


def _background_threads():
    import threading
    return {t for t in threading.enumerate() if t.is_alive() and t.name.startswith(_BACKGROUND_PREFIXES)}


@pytest.fixture(autouse=True)
def _background_work_finished():
    """After each test, the background work it started has finished before the next test starts.

    #851's quick shard 3/4 flaked once: a test counted curve_fit calls and got 5 for 3, because a fit thread left
    over from an earlier test in the same worker was still calling it (fixed in the test by #862, which counts only
    its own thread). This waits, up to BACKGROUND_WAIT_S in all, for every program thread the test started
    (``_BACKGROUND_PREFIXES``) and for Qt's global thread pool, after the test's windows were closed and freed (this
    fixture is set up before ``_free_windows_after_qt_tests``, so it is torn down after it). A thread still running
    then is named in a warning and left alone; threads that were running before the test are not waited for.
    """
    import time
    import warnings
    before = _background_threads()
    yield
    deadline = time.monotonic() + BACKGROUND_WAIT_S
    for t in _background_threads() - before:
        t.join(max(0.0, deadline - time.monotonic()))
    if 'PyQt5.QtCore' in sys.modules:
        from PyQt5.QtCore import QThreadPool
        QThreadPool.globalInstance().waitForDone(int(max(0.0, deadline - time.monotonic()) * 1000))
    left = sorted(t.name for t in _background_threads() - before)
    if left:
        warnings.warn('background threads still running %.0f s after the test: %s'
                      % (BACKGROUND_WAIT_S, ', '.join(left)), RuntimeWarning)


@pytest.fixture(autouse=True)
def _free_windows_after_qt_tests(request):
    """After a test that used Qt, nothing of it stays in memory."""
    yield
    if 'qapp' in request.fixturenames:
        free_windows(request.getfixturevalue('qapp'))


@pytest.fixture(autouse=True)
def _fresh_preferences():
    """Every test starts from the default preferences (lss_core.preferences)."""
    p = os.environ['LSS_READER_PREFS']
    if os.path.exists(p):
        os.remove(p)
    yield


@pytest.fixture(autouse=True)
def _repo_cwd():
    """Restore the working directory after every test."""
    yield
    os.chdir(ROOT)


@pytest.fixture(autouse=True)
def _pilatus_reading_restored():
    """Every test starts with PILATUS3 frames read exactly (``images.FLAT_FIELD_EXACT``, #390). A window sets the
    global from its preferences and the self-test switches it off for the legacy files; without this a later test
    in the same worker read frames as stored (CI, 2026-12-03: the NX burn at its pre-#390 value)."""
    from lss_core import images
    images.FLAT_FIELD_EXACT = True
    yield
    images.FLAT_FIELD_EXACT = True


@pytest.fixture(autouse=True)
def _fit_code_restored():
    """Every test ends with fitcore's ``xeray_fit`` and ``LINE_DELTA_CHI2`` as it started. The studies' engines
    (``fitstudies``) set them in their pool's workers, which end with the pool; run in-process by a test
    (``width_pattern_fit.run_rep``, before its fix), the stub that runs no XeRay fit stayed for the rest of the worker,
    and the GUI tests that pytest-xdist's work stealing gave it later saw every XeRay fit 'not run' (CI, 2026-12-16,
    #694)."""
    from lss_core.fitcore import fluorescence as fluo
    kept = fluo.xeray_fit, fluo.LINE_DELTA_CHI2
    yield
    fluo.xeray_fit, fluo.LINE_DELTA_CHI2 = kept


_NUMPY_ERR = np.geterr()        # numpy's floating-point error mode as the test session started


@contextlib.contextmanager
def matplotlib_settings_kept():
    """matplotlib's rcParams as they were on entry, restored on exit, whatever the code inside changed."""
    import matplotlib
    with matplotlib.rc_context():
        yield


@pytest.fixture(autouse=True)
def _matplotlib_settings_restored():
    """Every test ends with matplotlib's rcParams as it started. Figure scripts in ``tests/tools`` set their style
    with ``plt.rcParams.update`` for the whole process; run in-process by a test (``test_ref_guard_study``, for
    one), they turned off the top and right spines of every later plot in the same worker, and the GID result's
    pixel check found no spines there (CI, 2026-12-08, twice on #465 plan 2). The Tools window runs the scripts in
    a subprocess, so users' windows never saw it."""
    with matplotlib_settings_kept():
        yield


@pytest.fixture(autouse=True)
def _numpy_error_mode_restored():
    """Every test starts with numpy's floating-point error mode as the session started. ``MainWindow()`` sets
    ``np.seterr(invalid='ignore', divide='ignore')`` for the whole process (the program wants it), so without
    this every test after a window test in the same worker ran with those warnings silenced (owner,
    2026-12-03: "fix the seterr leak too")."""
    np.seterr(**_NUMPY_ERR)
    yield
    np.seterr(**_NUMPY_ERR)


class Recorder:
    """What the application tried to show or raise during a test."""

    def __init__(self):
        self.messages = []      # text of every message shown to the user
        self.failures = []      # 'Operation failed' reports (real program only)
        self.dialogs = []       # QDialog instances whose exec_ was called
        self.menus = []         # QMenu instances (or action lists) whose exec_ was called
        self.exceptions = []    # (type, value, traceback) from Qt slots
        self.open_name = ''     # returned by QFileDialog.getOpenFileName
        self.open_names = []    # returned by QFileDialog.getOpenFileNames
        self.save_name = ''     # returned by QFileDialog.getSaveFileName
        self.directory = ''     # returned by QFileDialog.getExistingDirectory
        self.question = None    # returned by QMessageBox.question (None = No)


@pytest.fixture
def recorder(qapp, monkeypatch):
    from PyQt5 import QtCore, QtWidgets
    rec = Recorder()

    def box_exec(self, *a, **k):
        rec.messages.append(self.text())
        return QtWidgets.QMessageBox.Ok

    def dialog_exec(self, *a, **k):
        rec.dialogs.append(self)
        return 0

    def static_box(*a, **k):
        rec.messages.append(' | '.join(str(x) for x in a[1:3]))
        if rec.question is not None:
            return rec.question
        return QtWidgets.QMessageBox.No

    # Messages no longer open dialogs: MainWindow.notify appends them to the
    # Messages pane and the log. Record them here too, so tests can assert
    # what the user was told.
    import mainwindow
    real_notify = mainwindow.MainWindow.notify

    def notify(self, text, title='Warning', level='warning', show=None):
        if title != 'Error':            # 'Error' = an exception, see .failures
            rec.messages.append(str(text))
        else:
            rec.failures.append(str(text))
        return real_notify(self, text, title, level, show)       # show: reportFailure passes it (MainWindow.notify)

    monkeypatch.setattr(mainwindow.MainWindow, 'notify', notify)
    monkeypatch.setattr(QtWidgets.QMessageBox, 'exec_', box_exec)
    monkeypatch.setattr(QtWidgets.QMessageBox, 'exec', box_exec)
    for name in ('question', 'information', 'warning', 'critical', 'about'):
        monkeypatch.setattr(QtWidgets.QMessageBox, name, staticmethod(static_box))
    monkeypatch.setattr(QtWidgets.QDialog, 'exec_', dialog_exec)
    monkeypatch.setattr(QtWidgets.QDialog, 'exec', dialog_exec)
    # a menu shown with exec waits for a click that never comes offscreen: the
    # crash sweep's random walk hung on a QPushButton with setMenu (2026-11-23).
    # Like a dialog, it returns at once with no action chosen: exec called from
    # Python (also the static QMenu.exec(actions, pos)) is replaced, and a menu
    # that Qt opens itself (a button's menu: QMenu::exec in C++) is closed as
    # soon as it is shown.
    monkeypatch.setattr(QtWidgets.QMenu, 'exec_', lambda *a, **k: rec.menus.append(a[0] if a else None))
    monkeypatch.setattr(QtWidgets.QMenu, 'exec', lambda *a, **k: rec.menus.append(a[0] if a else None))
    real_show = QtWidgets.QMenu.showEvent

    def menu_shown(self, event):
        rec.menus.append(self)
        QtCore.QTimer.singleShot(0, self.close)
        return real_show(self, event)
    monkeypatch.setattr(QtWidgets.QMenu, 'showEvent', menu_shown)
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getOpenFileName',
                        staticmethod(lambda *a, **k: (rec.open_name, '')))
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getOpenFileNames',
                        staticmethod(lambda *a, **k: (list(rec.open_names), '')))
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getSaveFileName',
                        staticmethod(lambda *a, **k: (rec.save_name, '')))
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getExistingDirectory',
                        staticmethod(lambda *a, **k: rec.directory))
    monkeypatch.setattr(QtWidgets.QInputDialog, 'getMultiLineText',      # the Save note: OK, no note
                        staticmethod(lambda *a, **k: ('', True)))
    monkeypatch.setattr(QtWidgets.QInputDialog, 'getText',
                        staticmethod(lambda *a, **k: ('', False)))
    monkeypatch.setattr(sys, 'excepthook',
                        lambda t, v, tb: rec.exceptions.append((t, v, tb)))
    import time
    monkeypatch.setattr(time, 'sleep', lambda s: None)
    return rec


@pytest.fixture
def window(qapp, recorder, tmp_path):
    """A fresh MainWindow whose default output directory is tmp_path."""
    from mainwindow import MainWindow
    w = MainWindow()
    w.directory = str(tmp_path)
    w.resize(1, 1)      # its minimum size, not mainwindow.ui's 3367 x 1281: every plot is still drawn, on about a
    #                     third of the pixels (2026-11-22, the archived speed commit 69d8585: 23 % less CPU)
    w.show()
    qapp.processEvents()
    yield w
    free_windows(qapp)


@pytest.fixture
def dataset(tmp_path):
    """Path of a synthetic SPEC file with pilatus/ and vortex/ beside it."""
    import synth
    return synth.make_dataset(tmp_path / 'data')


@pytest.fixture
def loaded(window, dataset, qapp):
    """MainWindow with the synthetic SPEC file opened."""
    window.openSpecFile(fname=dataset)
    qapp.processEvents()
    return window
