"""The Experiment layout's Data dock: the old GUI's scan list by default, the series selector behind a tick, both
choosing the same scans (the owner, 2026-12-23: "Scan selector should be the old GUI style, with the new gui as an
option checkbox nearby - but it is confusing which is why the old sequential one is preferred for now")."""
import os
import time
from types import SimpleNamespace

import pytest

from expgui import base
from expgui import window as W
from lss_core import preferences
from views import scanlist as S

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')     # public: several series and kinds


def _series(id_, kind, scans, aux=()):
    return SimpleNamespace(id=id_, kind=kind, data_scans=list(scans), scans={i + 1: n for i, n in enumerate(scans)},
                           aux=list(aux), n=len(scans), inferred=False, status='complete')


# ---- the helpers moved out of the old window ----

def test_widen_to_series_follows_the_old_rules():
    a, b = _series('1', 'reflectivity', [3, 4, 5]), _series('2', 'gid', [7, 8])
    # a click (no Ctrl): every selected scan brings its series
    assert S.widen_to_series({4}, set(), False, [a, b]) == {3, 5}
    # #712: a click on a scan of the series already selected keeps the series
    assert S.widen_to_series({4}, {3, 4, 5}, False, [a, b]) == {3, 5}
    # Ctrl: only the scan just added brings its series; scans removed with Ctrl stay removed
    assert S.widen_to_series({3, 4, 7}, {3, 4}, True, [a, b]) == {8}
    assert S.widen_to_series({3, 4}, {3, 4, 5}, True, [a, b]) == set()
    # a scan outside every series brings nothing
    assert S.widen_to_series({10}, set(), False, [a, b]) == set()


def test_scan_where_and_row_tips():
    a = _series('1', 'reflectivity', [3, 4], aux=[(2, 'sh')])
    where = S.scan_where([a])
    assert set(where) == {2, 3, 4}
    assert where[3][1] == 'scan 1 of 2' and where[3][2] == 'reflectivity'
    assert where[2][1] == 'sh scan (alignment)'
    assert S.row_tip(4, where) == 'reflectivity series 1: scan 2 of 2; complete'
    assert S.row_tip(9, where) == 'Scan 9: not part of a series'
    assert S.scan_number('#S 12  ascan  th 0 1 10 1') == 12 and S.scan_number('junk') is None


def test_the_old_window_uses_the_shared_helpers():
    import mainwindow
    assert mainwindow.MainWindow.SERIES_TINT is S.SERIES_TINT


# ---- the Data dock ----

def _mock_window(qapp, tmp_path):
    w = W.ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    qapp.processEvents()
    return w


def test_the_scan_list_is_the_default_and_the_tick_is_kept(qapp, recorder, tmp_path):
    assert preferences.load()[W.SERIES_SELECTOR_PREF] is False
    w = _mock_window(qapp, tmp_path)
    try:
        box = w.seriesSelectorBox
        assert box.objectName() == 'expSeriesSelectorCheckBox' and not box.isChecked()
        assert w.dataStack.currentWidget() is w.scanList
        assert w.dataDock.windowTitle() == W.DOCK_TITLE[False]
        assert box.property('addendum') == 'exp.session.series-selector'
        assert w.scanList.list.property('addendum') == 'exp.session.scan-list'
        # the mock session's scans, one row each, in order
        rows = [w.scanList.list.item(r).data(S.SCAN_ROLE) for r in range(w.scanList.list.count())]
        assert rows == sorted(n for s in w.session for n in s['scans'])
        box.setChecked(True)
        assert w.dataStack.currentWidget() is w.tree and w.dataDock.windowTitle() == W.DOCK_TITLE[True]
        assert preferences.load()[W.SERIES_SELECTOR_PREF] is True
    finally:
        w.close()
    w = _mock_window(qapp, tmp_path)                 # a new window opens with the choice kept
    try:
        assert w.seriesSelectorBox.isChecked() and w.dataStack.currentWidget() is w.tree
        w.seriesSelectorBox.setChecked(False)
        assert w.dataStack.currentWidget() is w.scanList
        assert preferences.load()[W.SERIES_SELECTOR_PREF] is False
    finally:
        w.close()


def test_whole_series_widens_a_users_click(qapp, recorder, tmp_path):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    w = _mock_window(qapp, tmp_path)
    try:
        panel = w.scanList
        assert panel.whole.objectName() == 'expWholeSeriesCheckBox'
        assert panel.whole.isChecked() == preferences.load()[S.WHOLE_SERIES_PREF]
        panel.whole.setChecked(True)
        series = max(w.session, key=lambda s: len(s['scans']))
        row = next(r for r in range(panel.list.count()) if panel.list.item(r).data(S.SCAN_ROLE) == series['scans'][1])
        rect = panel.list.visualItemRect(panel.list.item(row))
        QTest.mouseClick(panel.list.viewport(), Qt.LeftButton, Qt.NoModifier, rect.center())
        qapp.processEvents()
        assert panel.selected_scans() == sorted(series['scans'])
        panel.whole.setChecked(False)
        assert preferences.load()[S.WHOLE_SERIES_PREF] is False
        QTest.mouseClick(panel.list.viewport(), Qt.LeftButton, Qt.NoModifier, rect.center())
        qapp.processEvents()
        assert panel.selected_scans() == [series['scans'][1]]
    finally:
        w.close()


def _settle(qapp, w, t=60):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not any(m.running for m in w.models.values()) and not base._LIVE:
            break
    qapp.processEvents()


def _choose_in_list(qapp, w, scans):
    """Select ``scans`` in the scan list as the user would, and let the selection settle."""
    panel = w.scanList
    want = set(scans)
    panel.list.blockSignals(True)
    for r in range(panel.list.count()):
        panel.list.item(r).setSelected(panel.list.item(r).data(S.SCAN_ROLE) in want)
    panel.list.blockSignals(False)
    panel._selection_changed()
    end = time.time() + 5
    while panel.settle.isActive() and time.time() < end:
        qapp.processEvents()
        time.sleep(0.02)
    qapp.processEvents()


def _open(qapp, path, out, monkeypatch):
    monkeypatch.setattr(W, 'EXPERIMENT_MODULES', {'reflectivity': 'expgui.refl', 'gid': 'expgui.gid'})
    w = W.ExperimentWindow(None, path, 'experiment', out)
    w.timer.stop()
    w.show()
    _settle(qapp, w)
    for m in w.models.values():                     # shown, not reduced: the test is about where scans go
        m.REDUCE_ON_CHOOSE = False
    return w


@pytest.fixture
def real(qapp, dataset, tmp_path, monkeypatch, recorder):
    w = _open(qapp, dataset, str(tmp_path / 'out'), monkeypatch)
    yield w
    w.close()


@pytest.fixture
def nx(qapp, tmp_path, monkeypatch, recorder):
    if not os.path.exists(NX):
        pytest.skip('NX_school sample data not present')
    w = _open(qapp, NX, str(tmp_path / 'out'), monkeypatch)
    yield w
    w.close()


def test_the_list_holds_every_scan_of_the_file_in_order(real):
    from lss_core.experiment import Experiment
    exp = Experiment(real.spec_path)
    nums = list(dict.fromkeys(exp._data['ScanNums']))
    panel = real.scanList
    assert [panel.list.item(r).data(S.SCAN_ROLE) for r in range(panel.list.count())] == nums
    assert [panel.list.item(r).text() for r in range(panel.list.count())] == [exp._data[n]['ScanLine'] for n in nums]


def test_both_selectors_reach_the_same_pages_and_series(qapp, nx):
    w = nx
    shown = [s for s in w.session if s['exp'] in w.models and s['stage'] == 'reduce']
    assert {s['exp'] for s in shown} == {'reflectivity', 'gid'}, 'the NX file has both kinds'
    for s in shown:
        w.goto('session', '')
        item = next(w.tree.topLevelItem(i).child(j) for i in range(w.tree.topLevelItemCount())
                    for j in range(w.tree.topLevelItem(i).childCount())
                    if w.tree.topLevelItem(i).child(j).data(0, W.CELL_ROLE + 1) == s['scans'])
        w.tree_clicked(item)
        by_tree = (tuple(w.current), w.models[s['exp']].scans, w.models[s['exp']].label)
        assert w.scanList.selected_scans() == sorted(s['scans'])      # the list follows the tree
        other = next(x for x in shown if x['exp'] == s['exp'] and x is not s) if sum(
            x['exp'] == s['exp'] for x in shown) > 1 else None
        if other is not None:
            w.models[s['exp']].select(other['scans'])
        w.goto('session', '')
        _choose_in_list(qapp, w, s['scans'])
        assert (tuple(w.current), w.models[s['exp']].scans, w.models[s['exp']].label) == by_tree, s['label']


def test_the_list_follows_an_input_box(qapp, nx):
    w = nx
    w.goto('gid', 'reduce')
    model = w.models['gid']
    s = next(x for x in w.session if x['exp'] == 'gid')
    model.select(s['scans'], s['label'])
    qapp.processEvents()
    assert w.scanList.selected_scans() == sorted(s['scans'])
