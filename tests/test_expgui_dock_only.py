"""The Data dock is the one selector of the Experiment layout (the owner, 2026-12-23, on the whole window m882s: "Dock
only, wider"): the pages have no Input box (Series, Scans, the every-scan list and its View menu item went), the dock
opens as wide as its longest scan line, and a preferences file written before still loads."""
import json
import os
import re
import shutil

import pytest

from lss_core import preferences

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
INPUT = re.compile(r'(SeriesComboBox|ScansLineEdit|ScanSelector|UseSelectedButton)')


def _window(qapp, tmp_path, spec=None):
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, spec, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.resize(1920, 1100)
    w.show()
    qapp.processEvents()
    return w


def test_no_page_has_an_input_box_and_the_view_menu_shows_the_dock(qapp, recorder, tmp_path):
    from PyQt5.QtWidgets import QAction, QMenu, QWidget
    w = _window(qapp, tmp_path)
    try:
        for key, page in w.pages.items():
            names = [c.objectName() for c in page.findChildren(QWidget) if INPUT.search(c.objectName())]
            assert names == [], (key, names)
        assert w.findChild(QAction, 'expScanSelectorAction') is None
        act = w.findChild(QAction, 'expDataDockAction')
        assert act in w.findChild(QMenu, 'expViewMenu').actions() and act.isCheckable() and act.isChecked()
        assert act.property('addendum') == 'exp.session.data-dock-action'
        act.trigger()                                              # hidden, then shown again
        qapp.processEvents()
        assert not w.dataDock.isVisible()
        act.trigger()
        qapp.processEvents()
        assert w.dataDock.isVisible()
    finally:
        w.close()
    assert recorder.exceptions == []


def test_a_preferences_file_naming_the_gone_list_still_loads(recorder):
    """'expgui_scan_selector' (View > Every scan in Input, #595) went with the Input boxes: a file that holds it
    loads, the key passed over, every other choice kept."""
    path = preferences.path()
    before = open(path).read() if os.path.exists(path) else None
    try:
        with open(path, 'w') as f:
            json.dump({'expgui_scan_selector': True, 'export_legacy': True, 'expgui_series_selector': True}, f)
        got = preferences.load()
        assert 'expgui_scan_selector' not in got and 'expgui_scan_selector' not in preferences.DEFAULTS
        assert got['export_legacy'] is True and got['expgui_series_selector'] is True
    finally:
        if before is None:
            os.remove(path)
        else:
            with open(path, 'w') as f:
                f.write(before)
    assert recorder.exceptions == []


@needs_nx
def test_the_dock_opens_as_wide_as_its_longest_scan_line(qapp, recorder, tmp_path):
    from expgui import window as W
    spec = str(tmp_path / '20260923')
    shutil.copy(NX, spec)                                          # never read sample_data in place from a window
    w = _window(qapp, tmp_path, spec)
    try:
        qapp.processEvents()
        lst = w.scanList.list
        assert lst.count() > 10
        fm = lst.fontMetrics()
        longest = max(fm.horizontalAdvance(lst.item(k).text()) for k in range(lst.count()))
        cap = int(W.DOCK_MAX_SHARE * w.width())
        assert lst.viewport().width() >= min(longest, cap - 40), (lst.viewport().width(), longest, cap)
        assert w.dataDock.width() <= cap + 20                       # never more than its share of the window
        import flowrow                                             # the rows that held the pages wide now wrap
        for name in ('expTopBar', 'reflAtlasControlsRow', 'fluoCompareControlsRow', 'reflCompareControlsRow'):
            rows = [r for r in w.findChildren(flowrow.FlowRow) if r.objectName() == name]
            assert rows and isinstance(rows[0].layout(), flowrow.FlowLayout), name
    finally:
        w.close()
    assert recorder.exceptions == []
