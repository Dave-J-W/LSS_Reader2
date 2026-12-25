"""The flip (the owner, 2026-12-23; 2026-12-24): the Experiment layout is the window the reader opens, the old main
window "the old GUI", reachable by the preference start_window (Preferences › Layout › Starts in), the View menus'
switches and --old-gui for one start. The old window stays built and hidden behind the layout (its parent); what the
excepthook and start-up say reaches the window on show; a switch carries the SPEC file; closing the window on show
runs both windows' closeEvent once; a start never comes up blank (the fallbacks).

The tests that start the whole program (LSS_Reader.start: create_app installs the process-wide error handler and
freezes the collector) run it in a process of its own, as tests/test_reader_log.py does."""
import json
import os
import subprocess
import sys

import pytest

import LSS_Reader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---- start_window: which window a start shows ----

def test_start_window_reads_the_preference_and_the_flag():
    assert LSS_Reader.start_window(['LSS_Reader.py'], {}) == 'layout'                  # no preference: the layout
    assert LSS_Reader.start_window(['LSS_Reader.py'], {'start_window': 'layout'}) == 'layout'
    assert LSS_Reader.start_window(['LSS_Reader.py'], {'start_window': 'old'}) == 'old'
    assert LSS_Reader.start_window(['LSS_Reader.py'], {'start_window': 'odd'}) == 'layout'   # anything else
    assert LSS_Reader.start_window(['LSS_Reader.py'], {'start_window': 3}) == 'layout'
    assert LSS_Reader.start_window(['LSS_Reader.py', '--old-gui'], {}) == 'old'          # the flag: this start
    assert LSS_Reader.start_window(['LSS_Reader.py', '--old-gui'], {'start_window': 'layout'}) == 'old'
    assert LSS_Reader.start_window(None, None) == 'layout'


def test_the_preference_is_kept_with_its_default():
    from lss_core import preferences
    assert preferences.DEFAULTS['start_window'] == 'layout'
    assert preferences.load()['start_window'] == 'layout'


# ---- show_start, in this process (a window built as create_app builds it, hidden) ----

@pytest.fixture
def old(qapp, recorder, tmp_path):
    from mainwindow import MainWindow
    w = MainWindow()
    w.directory = str(tmp_path)
    w.startupNotices = []
    return w


def _layout_of(w, qapp):
    lay = w.experimentLayoutsWindow
    lay.timer.stop()
    qapp.processEvents()
    return lay


def test_a_layout_start_shows_the_layout_maximized_and_hides_the_old_window(old, qapp, recorder, monkeypatch):
    keys = []
    real = old.setPreference
    monkeypatch.setattr(old, 'setPreference', lambda k, v: keys.append(k) or real(k, v))
    shown = LSS_Reader.show_start(old, 'layout')
    lay = _layout_of(old, qapp)
    assert shown is lay and lay.oldWindow is old and lay.parent() is None     # no Qt parent (the fix round)
    assert lay.isVisible() and lay.isMaximized() and not old.isVisible() and old.hiddenForLayout
    assert not lay.windowIcon().isNull()
    assert lay.windowTitle().startswith('LSS Reader')                 # the layout's own title (the report's ruling)
    assert 'start_window' not in keys                                  # the start stores nothing
    assert recorder.exceptions == []


def test_a_fresh_layout_start_shows_no_file_and_no_mock_session(old, qapp, recorder):
    """The reader's window opens with no file (main man, 2026-12-24, on the flip's shots: a fresh start showed the
    mock session); Mock session stays a click away, and the prototype on its own still opens it."""
    from expgui.window import ExperimentWindow
    lay = LSS_Reader.show_start(old, 'layout')
    qapp.processEvents()
    assert lay.session == [] and lay.windowTitle().endswith('no file open')
    assert lay.mockButton.isEnabled()
    proto = ExperimentWindow(None, None)
    try:
        assert proto.session                                            # the prototype alone: the mock session
    finally:
        proto.timer.stop()
        proto.close()
        proto.deleteLater()
    assert recorder.exceptions == []


def test_the_old_windows_view_menu_comes_before_help(old, qapp, recorder):
    """View, Tools, Help at the end, as in the layout (main man on the flip's shots: View sat after Help)."""
    titles = [a.text().replace('&', '') for a in old.menuBar().actions()]
    assert titles[-3:] == ['View', 'Tools', 'Help']
    assert recorder.exceptions == []


def test_an_old_start_shows_the_old_window_maximized_as_before(old, qapp, recorder):
    shown = LSS_Reader.show_start(old, 'old')
    qapp.processEvents()
    assert shown is old and old.isVisible() and old.isMaximized()
    assert getattr(old, 'experimentLayoutsWindow', None) is None      # no layout built
    assert recorder.exceptions == []


def test_a_layout_start_with_ngui_on_opens_no_ngui_window(qapp, recorder, tmp_path):
    from lss_core import preferences
    from mainwindow import MainWindow
    p = preferences.load()
    p['ngui'] = True
    assert preferences.save(p) is None
    w = MainWindow(ngui=False)                                          # create_app(ngui=False): a layout start
    w.directory = str(tmp_path)
    LSS_Reader.show_start(w, 'layout')
    _layout_of(w, qapp)
    assert w.nguiWindow is None
    w2 = MainWindow()                                                   # an old start: as before
    w2.directory = str(tmp_path)
    assert w2.nguiWindow is not None and w2.nguiWindow.isVisible()
    w2.show()
    lay = w2.switchToLayout()                                           # it does not stay over the layout
    lay.timer.stop()
    qapp.processEvents()
    assert lay.isVisible() and not w2.nguiWindow.isVisible()
    lay.oldGuiAction.trigger()                                          # back in the old GUI: as at its start
    qapp.processEvents()
    assert w2.isVisible() and w2.nguiWindow.isVisible()
    assert recorder.exceptions == []


def _messages(lay):
    return lay.panes.views['messages'].toPlainText()


def test_start_up_notices_and_an_exception_report_reach_the_layout_on_show(old, qapp, recorder):
    old.startupNotices = ['Missing Python package: example (a start-up notice).']
    lay = LSS_Reader.show_start(old, 'layout')
    qapp.processEvents()
    assert 'Missing Python package: example (a start-up notice).' in _messages(lay)
    old.reportFailure('Operation failed: ValueError (a test)')         # what the excepthook calls
    assert 'Operation failed: ValueError (a test)' in _messages(lay)
    assert lay.panes.shown('messages')                                   # a warning opens the pane
    assert recorder.failures == ['Operation failed: ValueError (a test)']   # the old window keeps it too
    assert recorder.exceptions == []


def test_with_the_old_window_on_show_a_report_stays_there(old, qapp, recorder):
    LSS_Reader.show_start(old, 'layout')
    lay = _layout_of(old, qapp)
    lay.oldGuiAction.trigger()                                           # the old GUI on show again
    qapp.processEvents()
    old.reportFailure('Operation failed: KeyError (a test)')
    assert 'KeyError (a test)' not in _messages(lay)
    assert recorder.failures == ['Operation failed: KeyError (a test)']
    assert recorder.exceptions == []


# ---- the switch, both ways ----

def test_the_switch_to_the_old_gui_and_back_keeps_the_choice_and_carries_the_file(old, qapp, recorder, dataset):
    from lss_core import preferences
    from mainwindow import same_file
    LSS_Reader.show_start(old, 'layout')
    lay = _layout_of(old, qapp)
    act = lay.findChild(type(lay.oldGuiAction), 'expOldGuiAction')
    assert act is lay.oldGuiAction and act.text() == 'Switch to the old GUI' and act in lay.viewMenu.actions()
    assert act.property('addendum') == 'exp.old-gui'
    assert lay.open_spec(str(dataset))                                   # a file in the layout, none in the old window
    qapp.processEvents()
    act.trigger()
    qapp.processEvents()
    assert old.isVisible() and old.isMaximized() and not lay.isVisible() and not old.hiddenForLayout
    assert preferences.load()['start_window'] == 'old' and old.prefs['start_window'] == 'old'
    assert same_file(old.specFileName, dataset)                         # carried over
    back = old.experimentLayoutsAction
    assert back.objectName() == 'actionExperimentLayouts' and back.text() == 'Switch to the Experiment layout'
    assert back.property('addendum') == 'main.experiment-layouts'
    back.trigger()
    qapp.processEvents()
    assert old.experimentLayoutsWindow is lay                            # the same layout, shown again
    assert lay.isVisible() and lay.isMaximized() and not old.isVisible() and old.hiddenForLayout
    assert preferences.load()['start_window'] == 'layout'
    assert same_file(lay.spec_path, dataset)
    assert recorder.exceptions == []


def test_the_switch_to_the_layout_opens_the_old_windows_file_when_the_layout_has_another(old, qapp, recorder,
                                                                                         dataset):
    from mainwindow import same_file
    old.showExperimentLayouts()                                           # built on no file: the mock session
    lay = _layout_of(old, qapp)
    assert lay.spec_path is None
    lay.hide()
    old.show()
    old.openSpecFileNamed(str(dataset))
    qapp.processEvents()
    calls = []
    real = lay.open_spec
    lay.open_spec = lambda path, out_dir=None: calls.append(path) or real(path, out_dir)
    old.experimentLayoutsAction.trigger()
    qapp.processEvents()
    assert calls == [str(dataset)] and same_file(lay.spec_path, dataset)
    old.experimentLayoutsAction.trigger()                                # the same file: not opened again
    qapp.processEvents()
    assert calls == [str(dataset)]
    assert recorder.exceptions == []


def test_the_layout_opened_alone_builds_the_old_gui(qapp, recorder, tmp_path, dataset, monkeypatch):
    import reader_log
    from expgui.window import ExperimentWindow
    from lss_core import preferences
    from mainwindow import MainWindow, same_file
    hooks = []
    monkeypatch.setattr(reader_log, 'install_excepthook', lambda **k: hooks.append(k))   # this process keeps its own
    lay = ExperimentWindow(None, str(dataset), 'experiment', str(tmp_path / 'out'))
    lay.timer.stop()
    lay.show()
    qapp.processEvents()
    w = lay.switch_to_old_gui()
    qapp.processEvents()
    assert isinstance(w, MainWindow) and lay.oldGui is w and w.windowTitle() == 'LSS-Reader'
    assert w.isVisible() and w.isMaximized() and not lay.isVisible()
    assert same_file(w.specFileName, dataset)
    assert preferences.load()['start_window'] == 'old' and w.prefs['start_window'] == 'old'
    assert [h['report'] for h in hooks] == [w.reportFailure]
    assert recorder.exceptions == []


def test_the_layout_alone_says_an_old_gui_that_cannot_be_built_and_stays(qapp, recorder, tmp_path, monkeypatch):
    import mainwindow
    from expgui.window import ExperimentWindow
    from lss_core import preferences

    def broken(*a, **k):
        raise RuntimeError('no old window (a test)')
    monkeypatch.setattr(mainwindow, 'MainWindow', broken)
    lay = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    lay.timer.stop()
    lay.show()
    qapp.processEvents()
    assert lay.switch_to_old_gui() is None
    assert lay.isVisible() and 'no old window (a test)' in _messages(lay)
    assert preferences.load()['start_window'] == 'layout'                # the choice put back
    assert recorder.exceptions == []


# ---- closing: one visible window ends both, each closeEvent once ----

@pytest.fixture
def spies(monkeypatch):
    from expgui.window import ExperimentWindow
    from mainwindow import MainWindow
    calls = []
    for cls, name in ((MainWindow, 'old'), (ExperimentWindow, 'layout')):
        real = cls.closeEvent

        def spy(self, ev, real=real, name=name):
            calls.append(name)
            return real(self, ev)
        monkeypatch.setattr(cls, 'closeEvent', spy)
    return calls


def test_closing_the_layout_on_show_closes_the_hidden_old_window_once(old, qapp, recorder, spies):
    LSS_Reader.show_start(old, 'layout')
    lay = _layout_of(old, qapp)
    lay.close()
    qapp.processEvents()
    assert sorted(spies) == ['layout', 'old'] and spies[0] == 'layout'
    assert not lay.isVisible() and not old.isVisible()
    assert recorder.exceptions == []


def test_closing_the_old_gui_on_show_closes_its_hidden_layout_first_once(old, qapp, recorder, spies):
    LSS_Reader.show_start(old, 'layout')
    lay = _layout_of(old, qapp)
    lay.oldGuiAction.trigger()
    qapp.processEvents()
    old.close()
    qapp.processEvents()
    assert spies == ['old', 'layout']                                   # the old window's, which closes the layout
    assert recorder.exceptions == []


def test_a_layout_closed_from_the_old_gui_opens_again_and_works(old, qapp, recorder, spies):
    old.show()
    old.showExperimentLayouts()                                          # opened beside the old GUI, as before
    lay = _layout_of(old, qapp)
    lay.close()                                                          # the old window on show: it stays
    qapp.processEvents()
    assert spies == ['layout'] and old.isVisible()
    old.experimentLayoutsAction.trigger()
    qapp.processEvents()
    assert lay.isVisible() and not old.isVisible() and lay.session == []   # the reader's window: no file
    lay.mockButton.click()                                               # and it still works: a session loads
    qapp.processEvents()
    assert lay.session
    lay.close()
    qapp.processEvents()
    assert spies == ['layout', 'layout', 'old']
    assert recorder.exceptions == []


# ---- a start never comes up blank ----

def test_a_layout_that_cannot_be_built_starts_the_old_window_with_a_notice(old, qapp, recorder, monkeypatch):
    from expgui import window as W
    from lss_core import preferences

    def broken(self, *a, **k):
        raise RuntimeError('no layout (a test)')
    monkeypatch.setattr(W.ExperimentWindow, '__init__', broken)
    shown = LSS_Reader.show_start(old, 'layout')
    qapp.processEvents()
    assert shown is old and old.isVisible() and old.isMaximized() and not old.hiddenForLayout
    assert getattr(old, 'experimentLayoutsWindow', None) is None
    said = [m for m in recorder.messages if 'Experiment layout could not be opened' in m]
    assert said == ['The Experiment layout could not be opened (RuntimeError: no layout (a test)), so the old GUI '
                    'started instead.']
    assert preferences.load()['start_window'] == 'layout'               # unchanged
    assert recorder.exceptions == []


def test_a_layout_that_fails_when_shown_is_let_go(old, qapp, recorder, monkeypatch):
    from expgui import window as W

    def broken(self):
        raise RuntimeError('cannot show (a test)')
    monkeypatch.setattr(W.ExperimentWindow, 'showMaximized', broken)
    stopped = []
    real = W.ExperimentWindow.stop_work
    monkeypatch.setattr(W.ExperimentWindow, 'stop_work', lambda self, timers=False: stopped.append(
        (self, timers)) or real(self, timers))
    shown = LSS_Reader.show_start(old, 'layout')
    qapp.processEvents()
    assert shown is old and old.isVisible() and old.experimentLayoutsWindow is None
    assert any('cannot show (a test)' in m for m in recorder.messages)
    assert len(stopped) == 1 and stopped[0][1] is True                   # its work stopped before it went
    assert not stopped[0][0].timer.isActive() and not stopped[0][0].arrivalTimer.isActive()
    assert recorder.exceptions == []


def test_a_layout_that_fails_half_built_stops_what_was_made_and_the_old_window_starts(old, qapp, recorder,
                                                                                      monkeypatch):
    from expgui import window as W
    made, stopped = [], []

    def broken(self):
        made.append(self)
        raise RuntimeError('half built (a test)')
    monkeypatch.setattr(W.ExperimentWindow, 'build_tabs', broken)       # after the models and the menus
    real = W.ExperimentWindow.stop_work
    monkeypatch.setattr(W.ExperimentWindow, 'stop_work', lambda self, timers=False: stopped.append(
        (self, timers)) or real(self, timers))
    with pytest.raises(RuntimeError, match='half built'):
        old.showExperimentLayouts()
    assert old.experimentLayoutsWindow is None
    assert [(s is made[0], t) for s, t in stopped] == [(True, True)]
    shown = LSS_Reader.show_start(old, 'layout')                         # and at a start: the old GUI instead
    qapp.processEvents()
    assert shown is old and old.isVisible() and old.experimentLayoutsWindow is None
    assert any('half built (a test)' in m for m in recorder.messages)
    assert recorder.exceptions == []


# ---- the whole start, in a process of its own ----

def _start(tmp_path, prefs, code, argv=('LSS_Reader.py',), returncode=0, timeout=240):
    """Run LSS_Reader.start(argv) in a new process on the preferences ``prefs`` (worker processes off), then
    ``code`` (START stands for the start); returns its stdout and the preferences stored at the end."""
    path = tmp_path / 'prefs.json'
    path.write_text(json.dumps(dict(prefs, worker_processes=False)), encoding='utf-8')
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', LSS_READER_PREFS=str(path),
               LSS_READER_LOG_DIR=str(tmp_path / 'logs'), LSS_READER_PACKAGE_CHECK='1')
    script = ("import LSS_Reader\n"
              "from lss_core import requirements_check as rc\n"
              "rc.missing = lambda path=None: ['example_package']\n" + code)
    script = script.replace('START', 'app, w, shown = LSS_Reader.start(%r)\napp.processEvents()' % (list(argv),))
    out = subprocess.run([sys.executable, '-W', 'ignore', '-c', script], cwd=ROOT, env=env, capture_output=True,
                         text=True, timeout=timeout)
    assert out.returncode == returncode, out.stdout[-2000:] + out.stderr[-3000:]
    return out.stdout, json.loads(path.read_text(encoding='utf-8'))


def test_the_program_starts_in_the_layout_with_ngui_on_and_says_its_notices_there(tmp_path):
    out, stored = _start(tmp_path, {'ngui': True}, (
        "START\n"
        "lay = w.experimentLayoutsWindow\n"
        "print('layout', shown is lay, lay.isVisible(), lay.isMaximized(), w.isVisible(), w.nguiWindow)\n"
        "print('notice', 'Missing Python package: example_package' in lay.panes.views['messages'].toPlainText())\n"
        "lay.close()\n"))
    assert 'layout True True True False None' in out
    assert 'notice True' in out
    assert stored.get('start_window', 'layout') == 'layout'


def test_old_gui_flag_starts_the_old_window_and_stores_nothing(tmp_path):
    out, stored = _start(tmp_path, {'start_window': 'layout'}, (
        "START\n"
        "print('old', shown is w, w.isVisible(), w.isMaximized(), getattr(w, 'experimentLayoutsWindow', None))\n"
        "w.close()\n"), argv=('LSS_Reader.py', '--old-gui'))
    assert 'old True True True None' in out
    assert stored['start_window'] == 'layout'


def test_the_preference_old_starts_the_old_window(tmp_path):
    out, stored = _start(tmp_path, {'start_window': 'old'}, (
        "START\n"
        "print('old', shown is w, w.isVisible(), w.isMaximized())\n"
        "w.close()\n"))
    assert 'old True True True' in out
    assert stored['start_window'] == 'old'


def test_an_old_window_that_cannot_be_built_starts_the_layout_alone_with_a_notice(tmp_path):
    out, stored = _start(tmp_path, {'start_window': 'old'}, (
        "import mainwindow\n"
        "def broken(*a, **k):\n"
        "    raise RuntimeError('no old window (a test)')\n"
        "mainwindow.MainWindow = broken\n"
        "START\n"
        "text = shown.panes.views['messages'].toPlainText()\n"
        "print('alone', w, shown.parent(), shown.oldWindow, shown.isVisible(), shown.isMaximized())\n"
        "print('said', 'The old window could not be built (RuntimeError: no old window (a test)), so the Experiment "
        "layout started alone.' in text)\n"
        "print('packages', 'Missing Python package: example_package' in text)\n"
        "shown.close()\n"))
    assert 'alone None None None True True' in out
    assert 'said True' in out
    assert 'packages True' in out                                       # what create_app would have said
    assert stored['start_window'] == 'old'
    logs = [f for f in os.listdir(tmp_path / 'logs') if f.endswith('.log')]
    assert any('the old window could not be built' in open(os.path.join(tmp_path, 'logs', f)).read() for f in logs)


def test_both_windows_failing_say_so_in_a_box_naming_the_log_and_exit_non_zero(tmp_path):
    out, stored = _start(tmp_path, {}, (
        "import mainwindow\n"
        "from expgui import window as W\n"
        "from PyQt5.QtWidgets import QMessageBox\n"
        "def broken(*a, **k):\n"
        "    raise RuntimeError('broken (a test)')\n"
        "mainwindow.MainWindow = broken\n"
        "W.ExperimentWindow.__init__ = broken\n"
        "QMessageBox.critical = staticmethod(lambda parent, title, text, *a: print('BOX', title, '|', text))\n"
        "import sys\n"
        "sys.exit(LSS_Reader.main(['LSS_Reader.py']))\n"), returncode=1)
    box = [line for line in out.splitlines() if line.startswith('BOX ')]
    assert len(box) == 1 and box[0].startswith('BOX LSS-Reader | The reader could not start: ')
    assert 'old window could not be built (RuntimeError: broken (a test))' in box[0]
    assert 'nor the Experiment layout (RuntimeError: broken (a test))' in box[0]
    assert 'The session log has the details: ' + str(tmp_path / 'logs') in box[0]


# ---- the real event loop: a window without a visible parent closing does not end a layout start ----

LOOP = """
import os, sys
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QDialog
import mainwindow
import expgui.window as EW
calls = []
real_work, real_close = mainwindow.MainWindow.closeWork, EW.ExperimentWindow.closeEvent
mainwindow.MainWindow.closeWork = lambda s, ev: (calls.append('old'), real_work(s, ev))[1]
EW.ExperimentWindow.closeEvent = lambda s, ev: (calls.append('layout'), real_close(s, ev))[1]
real_show = LSS_Reader.show_start

def show_start(w, which):
    shown = real_show(w, which)
    lay = w.experimentLayoutsWindow
    QApplication.instance().aboutToQuit.connect(lambda: print('QUIT', calls, lay.isVisible(), flush=True))

    def addendum():
        from views import addendumwindow
        d = addendumwindow.open_addendum()
        QTimer.singleShot(300, d.close)
        QTimer.singleShot(800, dialog)

    def dialog():
        d = QDialog(None)
        QTimer.singleShot(300, d.accept)
        d.exec_()
        d2 = QDialog(w)                          # a box of the hidden old window
        QTimer.singleShot(300, d2.accept)
        d2.exec_()
        QTimer.singleShot(500, still)

    def still():
        print('STILL RUNNING', lay.isVisible(), calls, flush=True)
        lay.close()
    QTimer.singleShot(1000, addendum)
    QTimer.singleShot(60000, lambda: (print('TIMEOUT', flush=True), os._exit(3)))
    return shown
LSS_Reader.show_start = show_start
print('RC', LSS_Reader.main(['LSS_Reader.py']), flush=True)
"""


def test_a_layout_start_survives_closing_the_addendum_and_parentless_dialogs_and_ends_with_the_layout(tmp_path):
    out, stored = _start(tmp_path, {}, LOOP, timeout=180)
    assert 'STILL RUNNING True []' in out                                 # the Addendum and two dialogs closed
    assert "QUIT ['layout', 'old'] False" in out                          # closing the layout ended it, once each
    assert 'RC 0' in out
    assert 'TIMEOUT' not in out


def test_the_self_test_fails_when_the_layout_falls_back_to_the_old_gui(tmp_path):
    """--self-test builds the layout as a start does (show_start); a layout that cannot be built fails it. The slow
    checks that do not touch the windows are stood in for."""
    nx = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
    ref = os.path.join(ROOT, 'tests', 'reference', 'legacy_export', 'nx_scans_6-9')
    out, stored = _start(tmp_path, {}, (
        "from expgui import window as W\n"
        "def broken(*a, **k):\n"
        "    raise RuntimeError('no layout (a test)')\n"
        "W.ExperimentWindow.__init__ = broken\n"
        "for name in ('_self_test_image_panel', '_self_test_spectra_panel'):\n"
        "    setattr(LSS_Reader, name, lambda say, app: True)\n"
        "LSS_Reader._self_test_tools = lambda say: True\n"
        "LSS_Reader._self_test_workers = lambda say, exp: True\n"
        "import sys\n"
        "sys.exit(LSS_Reader.main(['LSS_Reader.py', '--self-test', %r, %r]))\n" % (nx, ref)),
        returncode=1, timeout=400)
    assert 'Experiment layout: FAILED (the old GUI started instead; the session log has why)' in out
    assert '_ref.txt: identical' in out and 'self-test FAILED' in out
