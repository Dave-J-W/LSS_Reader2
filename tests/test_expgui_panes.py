"""The Experiment layout's panes (#679 idea 1, gap 4g): the owner, 2026-12-23, on m679c: "One dock across the whole
bottom, but optimize height to use the horizontal room better and shrink vertical extents". Script, Messages and
Errors side by side in one short dock spanning the window; Messages opens itself only on a warning, Script and Errors
never; the status bar's Messages button, red dot and latest warning; the Script pane shows the recipe on show."""
import os

import pytest

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


def _window(qapp, tmp_path, spec=None):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.resize(1920, 1100)
    w.show()
    qapp.processEvents()
    return w


def test_one_short_dock_across_the_bottom_with_three_panes_side_by_side(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QDockWidget, QMenu
    from expgui import panes as P
    w = _window(qapp, tmp_path)
    try:
        d = w.panes
        assert w.dockWidgetArea(d) == Qt.BottomDockWidgetArea and d.isHidden()        # hidden until asked
        assert w.corner(Qt.BottomLeftCorner) == Qt.BottomDockWidgetArea                  # it spans the window:
        assert w.corner(Qt.BottomRightCorner) == Qt.BottomDockWidgetArea                 # the Data dock ends above
        assert not d.features() & QDockWidget.DockWidgetClosable                          # each pane has its own ✕
        assert d.titleBarWidget() is not None and d.titleBarWidget().sizeHint().height() <= 0   # no title row
        assert [d.split.widget(i).objectName() for i in range(d.split.count())] == \
            ['expPane_script', 'expPane_messages', 'expPane_errors']
        assert d.split.orientation() == Qt.Horizontal                                     # side by side, not tabs
        view = w.findChild(QMenu, 'expViewMenu')
        acts = [w.paneActions[n] for n in P.PANES]
        assert all(a in view.actions() and a.isCheckable() and not a.isChecked() for a in acts)
        acts[0].setChecked(True)                                                          # View > Script
        qapp.processEvents()
        assert d.isVisible() and d.shown('script') and not d.shown('messages')
        qapp.processEvents()
        assert d.height() <= P.DEFAULT_HEIGHT + 40, d.height()                           # short at first
        acts[2].setChecked(True)
        qapp.processEvents()
        assert d.shown('errors') and d.views['errors'].objectName() == 'expPaneView_errors'
        from PyQt5.QtWidgets import QToolButton
        d.findChild(QToolButton, 'expPaneClose_script').click()                          # a pane's ✕
        qapp.processEvents()
        assert not d.shown('script') and not acts[0].isChecked() and d.isVisible()
        acts[2].setChecked(False)                                                         # the last pane hidden:
        qapp.processEvents()
        assert d.isHidden()                                                               # so is the dock
    finally:
        w.close()
    assert recorder.exceptions == []


def test_messages_opens_itself_only_on_a_warning(qapp, recorder, tmp_path):
    w = _window(qapp, tmp_path)
    try:
        d, sm = w.panes, w.statusMessages
        w.say('an ordinary line')
        qapp.processEvents()
        assert d.isHidden() and not sm.dot.isVisibleTo(w)                                 # said, not opened
        assert d.views['messages'].toPlainText().endswith('an ordinary line')
        w.say('something went wrong', warning=True)
        qapp.processEvents()
        assert d.isVisible() and d.shown('messages') and not d.shown('script') and not d.shown('errors')
        assert w.paneActions['messages'].isChecked()
        assert sm.dot.isVisibleTo(w) and sm.last.text() == 'something went wrong'
        assert 'Warning: something went wrong' in d.views['messages'].toPlainText()
        assert w.statusBar().currentMessage() == 'something went wrong'
        d.show_pane('messages', False)
        qapp.processEvents()
        assert d.isHidden()
        sm.button.click()                                                                 # Messages ▴
        qapp.processEvents()
        assert d.shown('messages') and not sm.dot.isVisibleTo(w)                          # read
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_failed_reduction_is_a_warning_a_stop_is_not(qapp, recorder, tmp_path):
    from lss_core import progress as progressmod
    w = _window(qapp, tmp_path)
    try:
        m = w.models['reflectivity']
        m.error = progressmod.Cancelled()
        w.model_reduced('reflectivity')
        assert w.panes.isHidden()                                                         # a Stop taken
        m.error = ValueError('no monitor in this scan')
        w.model_reduced('reflectivity')
        w.model_reduced('reflectivity')                                                   # said once
        text = w.panes.views['messages'].toPlainText()
        assert text.count('Reflectivity: no monitor in this scan') == 1 and w.panes.shown('messages')
    finally:
        m.error = None
        w.close()
    assert recorder.exceptions == []


@needs_nx
def test_the_script_pane_shows_the_recipe_on_show(qapp, recorder, tmp_path):
    from expgui import base, panes as P
    w = _window(qapp, tmp_path, NX)
    try:
        for _ in range(3):
            base.wait_workers(5000)
            qapp.processEvents()
        w.goto('reflectivity', 'reduce')
        qapp.processEvents()
        text = w.panes.views['script'].toPlainText()
        assert text.startswith("from lss_core.experiment import Experiment\nexp = Experiment('20260923')\n"), text
        assert 'exp.reflectivity([' in text and w.models['reflectivity'].script_text() in text
        assert not w.panes.isVisible()                                                    # it never opens itself
        w.goto('gid', 'raw')                                                              # nothing reduced there
        qapp.processEvents()
        assert w.panes.views['script'].toPlainText() == P.SCRIPT_NONE
        # the window's opening line is in Messages
        assert '20260923: ' in w.panes.views['messages'].toPlainText()
    finally:
        base.wait_workers()
        w.close()
    assert recorder.exceptions == []
