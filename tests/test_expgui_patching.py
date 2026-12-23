"""Reflectivity › Patching, split off Reduce & fit (the owner, 2026-12-23, #882: "Proposed, patching first"; m882a-c):
the joins on Patching, the ROI and the corrections on Reduce & fit, Input and the result box on both, kept in step."""
import os
import time

import pytest

from expgui import base
from expgui import layout as L
from expgui import refl as R

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
TABS = ['Raw data', 'Patching', 'Reduce & fit', 'Dynamics & burn', 'Compare']


@pytest.fixture(autouse=True)
def light_edge(monkeypatch):
    """5 bootstrap replicates for the atlas's edge fits instead of 50, as test_expgui_atlas.py: the wiring is
    checked here, the numbers in test_atlas.py."""
    from lss_core import atlas
    monkeypatch.setattr(atlas, 'EDGE_BOOTSTRAP', 5)


def _settle(qapp, model, t=90):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not model.running and not base._LIVE:
            break
    qapp.processEvents()


def test_patching_is_reflectivitys_second_tab_in_both_hierarchies(qapp, recorder, tmp_path):
    from expgui import window as W
    w = W.ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    try:
        from PyQt5.QtWidgets import QTabWidget
        sub = w.findChild(QTabWidget, 'expSubTabs_reflectivity')
        assert [sub.tabText(i).replace('&&', '&') for i in range(sub.count())] == TABS
        assert isinstance(w.pages[('reflectivity', 'patching')], R.PatchingPage)
        gid = w.findChild(QTabWidget, 'expSubTabs_gid')                   # the others keep their four
        assert gid.count() == len(L.STAGE_IDS) and ('gid', 'patching') not in w.pages
        w.goto('reflectivity', 'patching')
        assert w.cell_shown() == ('reflectivity', 'patching') and sub.currentIndex() == 1
        w.byStage.setChecked(True)                                         # the By stage hierarchy has it too
        qapp.processEvents()
        assert w.cell_shown() == ('reflectivity', 'patching')
        assert w.main.tabText(w.main.currentIndex()) == 'Patching' and w.main.currentWidget().count() == 1
        w.goto('gid', 'reduce')
        assert w.cell_shown() == ('gid', 'reduce')
        w.byExp.setChecked(True)
        qapp.processEvents()
        assert w.cell_shown() == ('gid', 'reduce')
    finally:
        w.close()
    assert recorder.exceptions == []


@pytest.fixture
def pages(qapp, tmp_path):
    m = R.ReflModel()
    m.open(NX, str(tmp_path / 'out'), [('S# 6–9', [6, 7, 8, 9], 'reflectivity')])
    patching, reduce = R.PatchingPage(m), R.ReducePage(m)
    for p in (patching, reduce):
        p.resize(1400, 1000)
        p.show()
    m.reduce_series([6, 7, 8, 9])
    _settle(qapp, m)
    yield m, patching, reduce
    R.wait_workers()
    for p in (patching, reduce):
        p.close()
        p.deleteLater()
    qapp.processEvents()


@needs_nx
def test_each_part_sits_where_m882a_puts_it(pages, recorder):
    m, patching, reduce = pages
    from PyQt5.QtWidgets import QWidget
    for name in ('reflJoinTableWidget', 'reflMethodComboBox', 'reflBetweenScansCheckBox'):
        assert patching.findChild(QWidget, name) is not None and reduce.findChild(QWidget, name) is None, name
    for name in ('reflSlitLineEdit', 'reflQcSpinBox', 'reflQoffSpinBox', 'reflErrorsComboBox', 'reflAtlasWidget',
                 'reflExportPushButton'):
        assert reduce.findChild(QWidget, name) is not None and patching.findChild(QWidget, name) is None, name
    assert patching.joinTable.rowCount() == 3 == len(m.atlas.joins)       # NX scans 6-9: three joins
    assert patching.figP.axes and patching.figJ.axes and patching.figC.axes
    assert recorder.exceptions == []


@needs_nx
def test_input_and_the_result_box_are_kept_in_step(pages, qapp, recorder):
    m, patching, reduce = pages
    assert patching.series.combo.currentText() == reduce.series.combo.currentText()
    assert patching.status.text() == reduce.status.text() and '3 joins' in reduce.status.text()
    patching.autoCheck.setChecked(False)                                   # one tick on both boxes
    assert not reduce.autoCheck.isChecked() and not m.auto_reduce
    k = patching.methodCombo.findData('legacy')
    patching.methodCombo.setCurrentIndex(k)                                # a Patching setting, not reduced yet
    assert m.settings['method'] == 'legacy' and not m.current()
    assert 'settings changed since' in reduce.provenanceLabel.text()       # Reduce & fit says so too
    assert not reduce.saveButton.isEnabled() and not patching.saveButton.isEnabled()
    patching.reduceButton.click()
    _settle(qapp, m)
    assert m.current() and m.made_settings['method'] == 'legacy'
    before = m.last_saved
    patching.saveButton.click()                                            # Save on either saves the one result
    assert m.last_saved and m.last_saved != before
    assert ('saved %s' % m.last_saved) in reduce.status.text()
    reduce.autoCheck.setChecked(True)
    assert patching.autoCheck.isChecked() and m.auto_reduce
    assert recorder.exceptions == []


@needs_nx
def test_a_double_click_on_a_join_opens_its_dialog_and_both_pages_say_the_drop(pages, qapp, recorder):
    from expgui import atlas as A
    m, patching, reduce = pages
    patching.joinTable.cellDoubleClicked.emit(0, 0)
    dlg = patching._dialog
    assert isinstance(dlg, A.JoinDialog) and dlg.j is m.atlas.joins[0]
    rows = dlg.rows
    first_b = next(r for r, (side, k) in enumerate(rows) if side == 'b' and k == 0)
    dlg.checks[first_b].setChecked(False)
    dlg.applyButton.click()
    _settle(qapp, m)
    assert m.settings['drops'] == {0: [[0]]} and m.current()
    said = patching.dropEffect.text()
    assert said.startswith('Join 1: left out S# 7') and reduce.dropEffect.text() == said
    patching.open_join(0).restoreButton.click()
    _settle(qapp, m)
    assert not m.settings['drops'] and patching.dropEffect.text() == '' == reduce.dropEffect.text()
    assert recorder.exceptions == []


@needs_nx
def test_the_prototype_works_the_joins_through_in_the_page(pages, qapp, recorder):
    """The #882 prototype (the owner, 2026-12-23: "prototype integrating the patching dialog into the tab as a
    process"): off by default; on, the joins are worked through in the page, Back and Next, a change applied before
    moving on, Restore as the dialog's. NX scans 6-9: three joins."""
    m, patching, reduce = pages
    proc = patching.process
    assert not patching.processCheck.isChecked() and not proc.isVisible() and patching.closeupCard.isVisible()
    patching.processCheck.setChecked(True)
    qapp.processEvents()
    assert proc.isVisible() and not patching.closeupCard.isVisible() and not patching.factorsCard.isVisible()
    assert proc.title.text() == 'Join 1 of 3: S# 6 → S# 7'
    assert not proc.backButton.isEnabled() and proc.nextButton.isEnabled() and not proc.applyButton.isEnabled()
    proc.nextButton.click()                                    # nothing changed: on at once
    assert proc.index == 1 and patching.joinTable.currentRow() == 1 and m.settings['drops'] is None
    proc.backButton.click()
    assert proc.index == 0
    panel = proc.panel
    first_b = next(r for r, (side, k) in enumerate(panel.rows) if side == 'b' and k == 0)
    panel.checks[first_b].setChecked(False)
    assert proc.applyButton.isEnabled() and panel.changed()
    proc.nextButton.click()                                    # a change: applied first, join 2 once reduced
    _settle(qapp, m)
    assert m.settings['drops'] == {0: [[0]]} and m.current()
    assert proc.index == 1 and '1 ✓' in proc.steps.text() and proc.title.text().startswith('Join 2 of 3')
    assert patching.dropEffect.text().startswith('Join 1: left out S# 7')
    proc.backButton.click()
    assert proc.index == 0 and proc.restoreButton.isEnabled()
    proc.restoreButton.click()
    _settle(qapp, m)
    assert not m.settings['drops'] and proc.index == 0 and not proc.restoreButton.isEnabled()
    patching.joinTable.cellDoubleClicked.emit(2, 0)            # a double-click goes to the join, no dialog
    assert proc.index == 2 and patching._dialog is None and not proc.nextButton.isEnabled()
    patching.processCheck.setChecked(False)
    assert not proc.isVisible() and patching.closeupCard.isVisible()
    assert recorder.exceptions == []
