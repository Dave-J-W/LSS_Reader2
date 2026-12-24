"""The Experiment layout's Help menu (the Help gap, 2026-12-24): the old window's items in its order, Error
contributions…, Documentation, Addendum… and About, doing what the old ones do through views.helpmenu, which the old
window calls too (its own tests: test_gui_menus.py, test_packaging.py)."""
import os

import pytest

pytestmark = pytest.mark.usefixtures('qapp')


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


def _window(qapp, tmp_path):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def _help(w):
    from PyQt5.QtWidgets import QMenu
    return w.findChild(QMenu, 'expHelpMenu')


def test_help_holds_the_old_windows_items_in_its_order(qapp, recorder, tmp_path, prefs):
    w = _window(qapp, tmp_path)
    try:
        names = [a.objectName() for a in _help(w).actions()]
        assert names == ['expErrorContributionsAction', 'expDocumentationAction', 'expAddendumAction',
                         'expAboutAction']
        assert all(a.toolTip() for a in _help(w).actions())
    finally:
        w.close()
    assert recorder.exceptions == []


def test_documentation_opens_the_guide_or_its_page(qapp, recorder, tmp_path, prefs, monkeypatch):
    from PyQt5.QtGui import QDesktopServices
    from lss_core import resources
    from views import helpmenu
    opened = []
    monkeypatch.setattr(QDesktopServices, 'openUrl', staticmethod(lambda url: opened.append(url) or True))
    w = _window(qapp, tmp_path)
    try:
        w.findChild(type(w.preferencesAction), 'expDocumentationAction').trigger()
        assert len(opened) == 1 and opened[0].isLocalFile()
        assert os.path.normpath(opened[0].toLocalFile()).endswith(os.path.join('docs', 'manual', 'quick_start.md'))
        monkeypatch.setattr(resources, 'resource', lambda name: os.path.join(str(tmp_path / 'none'), name))
        assert w.show_documentation().toString() == helpmenu.DOCS_URL       # a packaged build: its page on GitHub
        monkeypatch.setattr(QDesktopServices, 'openUrl', staticmethod(lambda url: False))
        said = len(w.panes.messages)
        w.show_documentation()
        new = w.panes.messages[said:]
        assert len(new) == 1 and new[0][2] and helpmenu.DOCS_URL in new[0][1]   # said, as a warning, with where
    finally:
        w.close()
    assert recorder.exceptions == []


def test_about_shows_the_old_windows_text(qapp, recorder, tmp_path, prefs, monkeypatch):
    import datetime
    import lss_core
    from lss_core import buildinfo
    t = datetime.datetime(2026, 12, 9, 21, 9, tzinfo=datetime.timezone.utc)
    monkeypatch.setattr(buildinfo, 'commit', lambda: ('92f6a9cf', t.astimezone()))
    w = _window(qapp, tmp_path)
    try:
        box = w.show_about()
        text = box.text()
        assert box.isVisible() and box.windowTitle() == 'About'
        assert 'Version: %s\n' % lss_core.__version__ in text
        assert 'Commit: 92f6a9cf (%s)' % t.astimezone().strftime('%Y-%m-%d %H:%M') in text
        box.close()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_error_contributions_opens_one_window_refreshed_each_time(qapp, recorder, tmp_path, prefs, monkeypatch):
    """The old window's window, made once; each opening refreshes its pages (a stand-in here: the real one computes
    its NX examples, tested in its own file)."""
    import errorwindow
    from PyQt5.QtWidgets import QWidget
    made = []

    class Page:
        def __init__(self):
            self.refreshed = 0

        def refresh(self):
            self.refreshed += 1

    class Window(QWidget):
        def __init__(self, parent=None, loaded=None, loaded_gid=None):
            super().__init__()
            self.reflectivity, self.gid, self.gidShown = Page(), Page(), False
            made.append(self)

    monkeypatch.setattr(errorwindow, 'ErrorContributionsWindow', Window)
    w = _window(qapp, tmp_path)
    try:
        a = w.show_error_contributions()
        b = w.show_error_contributions()
        assert a is b and made == [a] and a.isVisible()
        assert a.reflectivity.refreshed == 2 and a.gid.refreshed == 0          # GID only once its tab was shown
        a.gidShown = True
        w.show_error_contributions()
        assert a.gid.refreshed == 1
    finally:
        w.close()
        for x in made:
            x.deleteLater()
    assert recorder.exceptions == []
