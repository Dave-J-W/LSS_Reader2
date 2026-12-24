"""The Experiment layout's Tools menu (the Tools gap, 2026-12-24): the old window's menu moved in
(lss_toolbox.menu.install, as MainWindow.initToolsMenu calls it), the catalogue and Studies, then Compress frames.
The Tools and Studies windows are tested on their own in test_toolbox_gui.py and test_studies.py."""
import os
import sys

import pytest

pytestmark = pytest.mark.usefixtures('qapp')

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setenv('LSS_READER_PREFS', str(tmp_path / 'prefs.json'))
    return tmp_path / 'prefs.json'


def _window(qapp, tmp_path, parent=None):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(parent, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def test_the_tools_menu_holds_the_catalogue_studies_and_compress(qapp, recorder, tmp_path, prefs):
    from lss_toolbox import catalog, packaged, sources
    w = _window(qapp, tmp_path)
    try:
        titles = [a.text().replace('&', '') for a in w.menuBar().actions()]
        assert titles.index('Tools') == titles.index('Help') - 1
        t = w.toolsMenu
        assert t.objectName() == 'expToolsMenu' and t.toolTipsVisible()
        offered = {x.id for x in catalog.TOOLS if sources.offered(x, packaged())}
        assert set(t.toolActions) == {'all', 'studies'} | offered
        assert t.actions()[-1] is w.compressAction                    # Compress frames stays, last
        assert t.actions()[0].objectName() == 'actionToolsWindow'
        assert w.toolsWindow is None and w.studiesWindow is None      # built when first asked for
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_tool_sees_the_layouts_spec_file_and_says_in_messages(qapp, recorder, tmp_path, prefs):
    sys.path.insert(0, os.path.join(HERE, 'tools'))
    w = _window(qapp, tmp_path)
    try:
        w.toolsMenu.toolActions['all'].trigger()
        tools = w.toolsWindow
        assert tools is not None and tools.isVisible()
        assert tools.host.spec_file() is None
        w.spec_path = str(tmp_path / 'made_up')
        assert tools.host.spec_file() == w.spec_path
        assert tools.host.open_spec.__self__ is w                     # opens in the layout
        said = len(w.panes.messages)
        tools.host.notify('Tools: a note')
        assert [x for _t, x, _w in w.panes.messages[said:]] == ['Tools: a note']
        tools.close()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_studies_clone_is_kept_where_the_old_window_keeps_it(qapp, recorder, tmp_path, prefs, monkeypatch):
    """Studies' chosen clone goes into the preferences through expgui.prefs.keep: opened from the old window, its
    prefs take it too, so its next save (its whole dict) keeps it."""
    from PyQt5.QtWidgets import QWidget
    from lss_core import preferences
    from lss_toolbox import studies, studyview

    made = []

    class Studies(QWidget):                       # a stand-in: the real window reads the chosen clone's folders
        def __init__(self, parent, host):
            super().__init__()
            self.host = host
            made.append(self)

    monkeypatch.setattr(studyview, 'StudiesWindow', Studies)

    class Old(QWidget):
        def __init__(self):
            super().__init__()
            self.prefs = preferences.load()

        def setPreference(self, key, value):
            self.prefs[key] = value
            preferences.save(self.prefs)

    old = Old()
    w = _window(qapp, tmp_path, old)
    try:
        w.toolsMenu.toolActions['studies'].trigger()
        host = made[0].host
        assert host.chosen() is None
        clone = str(tmp_path / 'a clone')
        assert host.choose(clone) is None
        old.setPreference('state_badges', 'off')                       # the old window saves its whole dict
        assert preferences.load()[studies.PREF] == clone and old.prefs[studies.PREF] == clone
        assert host.chosen() == clone
    finally:
        w.close()
        for s in made:
            s.deleteLater()
        old.deleteLater()
    assert recorder.exceptions == []
