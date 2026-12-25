"""GID › Map & cuts (classic) (#884; the owner, 2026-12-23: "a tab in gid just for the old style gid map and line
cuts", Map and Cuts sub-tabs, m884a2): the old window's own Pilatus and Line/Area Cuts pages, borrowed by the layout
while it is on show and given back before the old window shows (expgui/gidclassic.py, expgui/borrow.py).

Real data: the public NX school file, its GID series scans 11 (41 frames) and 12 (4 frames). The map is made with the
legacy patch and no background patch (2.5 s, where the pinhole patch of 45 frames takes 20 to 50 s), but in the
tests of a patch running in the background, which take 10 frames."""
import os
import threading
import time

import numpy as np
import pytest

import sweep
from expgui import base

pytestmark = pytest.mark.usefixtures('qapp')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school sample data not present')


def _settle(qapp, t=120):
    end = time.time() + t
    while time.time() < end:
        qapp.processEvents()
        base.wait_workers(200)
        qapp.processEvents()
        if not base._LIVE:
            break
    for _ in range(5):
        qapp.processEvents()


@pytest.fixture
def old(qapp, recorder, tmp_path):
    """The old window as a start builds it (no ngui), its output in tmp_path, no background GID patch."""
    from mainwindow import MainWindow
    w = MainWindow(ngui=False)
    w.directory = str(tmp_path)
    w.startupNotices = []
    w.prefs['gid_background_patch'] = False
    return w


def _on_nx(old, qapp, tmp_path, scans=None):
    """The old GUI on show on the NX file (``scans`` selected with every frame), then switched to the layout as the
    View menu switches: the old window hidden, the layout on the same file."""
    old.openSpecFileNamed(NX)
    old.directory = str(tmp_path)                 # never beside the sample data
    old.show()
    qapp.processEvents()
    if scans:
        sweep._select_scans(old, qapp, [old.scanRow(n) for n in scans])
    lay = old.switchToLayout(keep=False)
    lay.timer.stop()
    _settle(qapp)
    return lay


def _classic(lay, qapp):
    lay.goto('gid', 'classic')
    for _ in range(5):
        qapp.processEvents()
    return lay.pages[('gid', 'classic')]


def _taken(page, lay, old):
    """The old pages are in the layout's sub-tabs and the old tab pages hold placeholders."""
    pil, cuts = page.bodies
    assert page.borrowed
    assert page.mapTab.isAncestorOf(pil) and page.cutsTab.isAncestorOf(cuts)
    for tab, body in ((old.ui.pilatusTab, pil), (old.ui.cutAreaTab, cuts)):
        held = tab.layout().itemAt(0).widget()
        assert held is not body and held.property('borrowedFrom')
    assert lay.isAncestorOf(old.gidPatchPushButton) and lay.isAncestorOf(old.ui.cutPlotMplWidget)


def _given_back(page, old):
    pil, cuts = page.bodies
    assert not page.borrowed
    for tab, body in ((old.ui.pilatusTab, pil), (old.ui.cutAreaTab, cuts)):
        assert tab.layout().itemAt(0).widget() is body and tab.layout().count() == 1
        assert body.isVisibleTo(tab)
    assert old.isAncestorOf(old.gidPatchPushButton)


def _looks(page):
    """Every named widget under an old page, in the page's window (a drop-down's list is a window of its own, made
    when first needed): (its path of names, class, visible to the page, enabled)."""
    from PyQt5.QtWidgets import QWidget

    def path(w):
        out = []
        while w is not None and w is not page:
            out.append(w.objectName() or type(w).__name__)
            w = w.parentWidget()
        return '/'.join(reversed(out))
    return sorted((path(w), type(w).__name__, w.isVisibleTo(page), w.isEnabled())
                  for w in page.findChildren(QWidget)
                  if w.objectName() and not w.property('borrowedFrom') and w.window() is page.window())


def _seen(old, qapp):
    """Both old pages shown in the old window in turn, as its user would look at them (a page not shown since is
    laid out when it is: its toolbar's overflow button, say)."""
    for tab in (old.ui.cutAreaTab, old.ui.pilatusTab):
        old.ui.PlotWidget.setCurrentWidget(tab)
        for _ in range(3):
            qapp.processEvents()


# ---- the tab

def test_the_tab_comes_after_reduce_with_its_name_tooltip_and_sub_tabs(qapp, recorder, tmp_path):
    from expgui import layout as L
    from expgui.window import ExperimentWindow
    assert [s[0] for s in L.stages_of('gid')] == ['raw', 'reduce', 'classic', 'dynamics', 'compare']
    assert [s[0] for s in L.stages_of('reflectivity')] == ['raw', 'patching', 'reduce', 'dynamics', 'compare']
    tip = L.CLASSIC_TIP
    assert len(tip) <= 150 and tip.count('. ') == 0 and tip.endswith('.') and 'GID › Reduce & fit' in tip
    assert 'select' in tip                         # main man's ruling 3: opening it selects the series there too
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    try:
        sub = w.findChild(type(w.main), 'expSubTabs_gid')
        names = [sub.tabText(i).replace('&&', '&') for i in range(sub.count())]
        assert names == ['Raw data', 'Reduce & fit', 'Map & cuts (classic)', 'Dynamics & burn', 'Compare']
        assert sub.tabToolTip(2) == tip
        page = sub.widget(2)
        assert page is w.pages[('gid', 'classic')] and page.objectName() == 'gidClassicPage'
        tabs = page.tabs
        assert tabs.objectName() == 'gidClassicTabs'
        assert [tabs.tabText(i) for i in range(tabs.count())] == ['Map', 'Cuts']
        assert [tabs.widget(i).objectName() for i in range(tabs.count())] == ['gidClassicMapTab', 'gidClassicCutsTab']
        assert w.page_name(('gid', 'classic')) == 'GID › Map & cuts (classic)'
    finally:
        w.close()
    assert recorder.exceptions == []


def test_the_layout_alone_shows_one_line_and_borrows_nothing(qapp, recorder, tmp_path):
    from expgui import gidclassic
    from expgui.window import ExperimentWindow
    w = ExperimentWindow(None, None, 'experiment', str(tmp_path / 'out'))
    w.timer.stop()
    w.show()
    try:
        page = _classic(w, qapp)
        assert page.notice.isVisible() and page.notice.text() == gidclassic.NO_OLD
        assert not page.tabs.isVisible() and not page.borrowed and page.bodies is None
        assert '\n' not in page.notice.text()
    finally:
        w.close()
    assert recorder.exceptions == []


@needs_nx
def test_no_file_and_no_gid_series_on_show_say_so_and_borrow_nothing(old, qapp, recorder, tmp_path):
    """Ruling (main man's 4): no file, and a file with no GID series on show (the NX file with the GID model's series
    emptied: NX's every GID series is routed, so an empty series on show stands for "none")."""
    from expgui import gidclassic
    old.show()
    qapp.processEvents()
    lay = old.switchToLayout(keep=False)          # the old window has no file: neither has the layout
    lay.timer.stop()
    _settle(qapp)
    page = _classic(lay, qapp)
    assert page.notice.isVisible() and page.notice.text() == gidclassic.NO_FILE
    assert not page.borrowed and not page.tabs.isVisible()
    assert old.ui.pilatusTab.layout().itemAt(0).widget() is page.bodies[0]
    lay.goto('gid', 'raw')
    assert lay.open_spec(NX)
    _settle(qapp)
    lay.models['gid'].select([])
    page = _classic(lay, qapp)
    assert page.notice.text() == gidclassic.NO_SERIES and not page.borrowed and not page.tabs.isVisible()
    assert old.ui.pilatusTab.layout().itemAt(0).widget() is page.bodies[0]
    assert not old.selectedScanNums                # nothing was brought into the old window either
    lay.close()
    assert recorder.exceptions == []


# ---- taking and giving back

@needs_nx
def test_showing_takes_the_pages_and_the_switch_gives_them_back_both_ways_twice(old, qapp, recorder, tmp_path):
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)
    hidden = [getattr(old.ui, n) for n in ('pilRefPushButton', 'pilRefPatchPushButton', 'gisaxsComboBox',
                                           'pilBurnPushButton', 'pilGioxsPushButton')]
    combo = old.ui.gidComboBox
    export_gid = combo.model().item(combo.findText('Export GID'))
    for _cycle in range(2):
        _taken(page, lay, old)
        assert page.tabs.isVisible() and not page.notice.isVisible()
        assert page.mapState.text() == 'Taken from the old GUI'
        assert all(not w.isVisibleTo(page) for w in hidden)
        assert not export_gid.isEnabled()
        for parked in (old.ui.pilSaveImagePushButton, old.ui.cutExportPushButton):     # write-outs: File › Export…
            assert not lay.isAncestorOf(parked) and old.isAncestorOf(parked) and not parked.isVisible()
        save = old.saveButtons['cut']
        assert page.cutsTab.isAncestorOf(save) and save.text() == 'Save result'
        assert sorted(old.selectedScanNums) == [11, 12]                                 # brought to the series
        assert len(old.selectedPilFramesNums) == old.ui.imageListWidget.count() == 45     # every frame
        lay.oldGuiAction.trigger()                                                      # to the old GUI
        qapp.processEvents()
        assert old.isVisible() and not lay.isVisible()
        _given_back(page, old)
        assert all(w.isVisibleTo(old.ui.pilatusTab) for w in hidden) and export_gid.isEnabled()
        for parked, tab in ((old.ui.pilSaveImagePushButton, old.ui.pilatusTab),
                            (old.ui.cutExportPushButton, old.ui.cutAreaTab)):
            assert tab.isAncestorOf(parked) and parked.isVisibleTo(tab)
        assert save.text() == 'Save' and old.ui.cutAreaTab.isAncestorOf(save)
        assert sorted(old.selectedScanNums) == [11, 12]        # ruling 3: the old GUI keeps the series' selection
        old.experimentLayoutsAction.trigger()                  # back to the layout: the classic page is on show
        lay.timer.stop()
        for _ in range(5):
            qapp.processEvents()
        assert lay.isVisible() and not old.isVisible()
    page.take()                                                # taking twice changes nothing
    assert page.take() is False
    assert page.give_back() is True and page.give_back() is False
    _given_back(page, old)
    lay.close()
    assert recorder.exceptions == []


@needs_nx
def test_given_back_the_old_pages_look_exactly_as_before(old, qapp, recorder, tmp_path):
    """Main man's ask 2: every widget under the old Pilatus and Line/Area Cuts pages as visible and as enabled after
    the give back as before the take, through two take/give cycles (the old GUI showed the series already, so the
    take changes nothing of its own). The layout is built first, as every start builds it (its classic page puts
    each old page's contents in one container then, expgui.borrow.wrap_page), and hidden again."""
    old.openSpecFileNamed(NX)
    old.directory = str(tmp_path)
    old.show()
    qapp.processEvents()
    sweep._select_scans(old, qapp, [old.scanRow(11), old.scanRow(12)])
    built = old.showExperimentLayouts()
    built.timer.stop()
    _settle(qapp)
    built.hide()
    _seen(old, qapp)
    pages = (old.ui.pilatusTab, old.ui.cutAreaTab)
    before = [_looks(p) for p in pages]
    assert len(before[0]) > 40 and len(before[1]) > 10
    lay = old.switchToLayout(keep=False)
    lay.timer.stop()
    _settle(qapp)
    for _cycle in range(2):
        page = _classic(lay, qapp)
        page.tabs.setCurrentIndex(1)                           # both sub-tabs shown while borrowed
        qapp.processEvents()
        page.tabs.setCurrentIndex(0)
        qapp.processEvents()
        _taken(page, lay, old)
        lay.oldGuiAction.trigger()
        qapp.processEvents()
        _given_back(page, old)
        _seen(old, qapp)
        after = [_looks(p) for p in pages]
        assert [sorted(set(b) ^ set(a)) for b, a in zip(before, after)] == [[], []]
        assert after == before
        old.experimentLayoutsAction.trigger()
        lay.timer.stop()
        qapp.processEvents()
    lay.close()
    assert recorder.exceptions == []


@needs_nx
def test_closing_the_layout_gives_everything_back_before_the_old_window_closes(old, qapp, recorder, tmp_path,
                                                                               monkeypatch):
    from PyQt5 import sip
    from mainwindow import MainWindow
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)
    _taken(page, lay, old)
    seen = []
    real = MainWindow.closeEvent

    def spy(self, ev):
        seen.append(self.ui.pilatusTab.layout().itemAt(0).widget() is page.bodies[0])
        return real(self, ev)
    monkeypatch.setattr(MainWindow, 'closeEvent', spy)
    lay.close()
    qapp.processEvents()
    assert seen == [True] and not old.isVisible()
    _given_back(page, old)
    bodies = page.bodies
    lay.deleteLater()                                          # the layout goes: the old pages stay whole
    qapp.processEvents()
    from PyQt5.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert not any(sip.isdeleted(b) for b in bodies) and not sip.isdeleted(old.gidPatchPushButton)
    assert old.ui.pilatusTab.isAncestorOf(old.gidPatchPushButton)
    assert recorder.exceptions == []


# ---- on the NX GID series: the map, the cuts, the band, the export

@needs_nx
def test_on_nx_the_borrowed_gid_patch_draws_the_map_and_make_cut_the_cuts(old, qapp, recorder, tmp_path,
                                                                          monkeypatch):
    from lss_core.gid import GIDParams
    old.gidParams = GIDParams(pinhole=False)
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)
    _taken(page, lay, old)
    assert sorted(old.selectedScanNums) == [11, 12] and len(old.selectedPilFramesNums) == 45
    assert page.mapSeries.text() == 'S# 11–12'
    assert not page.saveMapButton.isEnabled()                  # no map yet
    old.gidPatchPushButton.click()                             # the borrowed GID Patch
    qapp.processEvents()
    assert old.pilGid.panel.state()['frames'][0]['data'] is not None
    assert old.ui.pilGidPage.isVisible() and lay.isAncestorOf(old.ui.pilGidPage)     # drawn in the layout
    assert page.saveMapButton.isEnabled()
    saved = []
    monkeypatch.setattr(old, 'saveGIDToWorkbook', lambda: saved.append(1))
    page.saveMapButton.click()
    assert saved == [1]
    assert page.tabs.currentWidget() is page.mapTab
    old.ui.pilCutDirComboBox.setCurrentIndex(0)                # Q H Cut, a Qz band
    old.ui.pilIntRangeLineEdit.setText('0.1:0.4')
    old.ui.pilLineAreaPushButton.click()                       # Line/Area Cuts
    qapp.processEvents()
    assert len(old.cutData) and old.ui.cutPlotMplWidget.canvas.ax.lines
    assert page.tabs.currentWidget() is page.cutsTab           # the old switch to its cuts page: the Cuts sub-tab
    assert old.ui.PlotWidget.currentWidget() is old.ui.cutAreaTab
    assert old.ui.cutPlotMplWidget.isVisible()
    page.tabs.setCurrentWidget(page.mapTab)                    # and the old window follows the sub-tab
    assert old.ui.PlotWidget.currentWidget() is old.ui.pilatusTab
    assert recorder.exceptions == []
    lay.close()


@needs_nx
def test_the_band_and_the_old_range_box_stay_in_step_both_ways(old, qapp, recorder, tmp_path):
    from lss_core.gid import GIDParams
    old.gidParams = GIDParams(pinhole=False)
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)
    old.gidPatchPushButton.click()
    qapp.processEvents()
    panel = old.pilGid.panel
    lc = panel.lineCut
    assert lc is page.lineCut and page.mapTab.isAncestorOf(lc.widget)
    box, entry = old.ui.pilIntRangeLineEdit, lc.widget.edit
    old.ui.pilCutDirComboBox.setCurrentIndex(0)                # Q H Cut: a band in Qz ('y')
    assert lc.cut.axis == 'y' and panel.band_axis() == 'y'
    box.setText('0.1:0.4')                                     # typed in the old box: the band follows
    assert lc.cut.range == pytest.approx((0.1, 0.4)) and panel.band() == pytest.approx((0.1, 0.4))
    panel.band_changed.emit(0.2, 0.5)                          # dragged on the map: the old box follows
    assert box.text() == '0.2:0.5' and entry.text() == '0.2 – 0.5'
    entry.setText('0.15 – 0.45')                               # typed in the layout's entry
    entry.editingFinished.emit()
    assert box.text() == '0.15:0.45' and panel.band() == pytest.approx((0.15, 0.45))
    old.ui.pilCutDirComboBox.setCurrentIndex(1)                # Q V Cut: a band in Qxy ('x')
    assert lc.cut.axis == 'x' and panel.band_axis() == 'x'
    box.setText('1.3:1.5')
    assert panel.band() == pytest.approx((1.3, 1.5))
    old.ui.pilCutDirComboBox.setCurrentIndex(2)                # a pixel cut: no band
    assert panel.band() is None and not lc.widget.isEnabled()
    old.ui.pilCutDirComboBox.setCurrentIndex(0)
    box.setText('0.1:0.4')
    old.gidPatchPushButton.click()                             # the map drawn again: the band stays on it
    qapp.processEvents()
    assert panel.band() == pytest.approx((0.1, 0.4))
    lay.oldGuiAction.trigger()                                 # given back: the band leaves the map
    qapp.processEvents()
    assert panel.band() is None and getattr(panel, 'lineCut', None) is None and page.lineCut is None
    box.setText('0.2:0.3')
    assert panel.band() is None
    assert recorder.exceptions == []
    old.experimentLayoutsAction.trigger()
    lay.timer.stop()
    lay.close()


@needs_nx
def test_the_worksheet_and_fit_options_dock_in_the_layout_and_form_factor_opens_over_it(old, qapp, recorder,
                                                                                         tmp_path):
    from PyQt5.QtCore import Qt
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)
    _taken(page, lay, old)
    old.gidWorksheetPushButton.click()
    qapp.processEvents()
    dock = old.docks['worksheet']
    assert dock.parent() is lay and lay.dockWidgetArea(dock) == Qt.RightDockWidgetArea
    assert dock.isVisible() and old.gidWorksheet.isVisible()
    old.cutFitOptionsPushButton.click()                        # the cuts' Fit options…: its dock too
    qapp.processEvents()
    fit = old.docks['cutfit']
    assert fit.parent() is lay and lay.dockWidgetArea(fit) == Qt.RightDockWidgetArea
    combo = old.ui.gidComboBox
    k = combo.findText('Form Factor')
    combo.setCurrentIndex(k)
    combo.activated.emit(k)
    qapp.processEvents()
    d = old.uipdformfac
    assert d.isVisible() and lay.frameGeometry().contains(d.frameGeometry().center())
    d.close()
    lay.oldGuiAction.trigger()                                 # the docks go back with the pages
    qapp.processEvents()
    for dk in (dock, fit):
        assert dk.parent() is old.paneHost and old.paneHost.dockWidgetArea(dk) == Qt.RightDockWidgetArea
    assert dock.isVisible()
    assert recorder.exceptions == []
    old.experimentLayoutsAction.trigger()
    lay.timer.stop()
    lay.close()


@needs_nx
def test_file_export_offers_the_classic_map_and_cuts_once_made_and_writes_them(old, qapp, recorder, tmp_path):
    from lss_core.gid import GIDParams
    old.gidParams = GIDParams(pinhole=False)
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)

    def offered():
        return {tuple(o['key']): o['text'] for o in lay.export_offers() if o['key'][:2] == ('gid', 'classic')}
    assert offered() == {}                                     # nothing made yet
    old.gidPatchPushButton.click()
    qapp.processEvents()
    got = offered()
    assert set(got) == {('gid', 'classic', 'map'), ('gid', 'classic', 'image')}
    assert got[('gid', 'classic', 'map')] == 'on show: the classic GID map (S# 11–12)'
    old.ui.pilCutDirComboBox.setCurrentIndex(0)
    old.ui.pilIntRangeLineEdit.setText('0.1:0.4')
    old.ui.pilLineAreaPushButton.click()
    qapp.processEvents()
    assert set(offered()) == {('gid', 'classic', p) for p in ('map', 'image', 'cuts')}
    folder = tmp_path / 'exported'
    paths = lay.export_run(dict(folder=str(folder), on_show=list(offered())))
    names = sorted(os.path.basename(p) for p in paths)
    stem = '20260923_S_11_12_classic'
    assert '%s_qxy_gid.txt' % stem in names and '%s_q2d_gid.txt' % stem in names     # what Export GID writes
    assert '%s_map.png' % stem in names and '%s_cut.txt' % stem in names
    assert all(os.path.getsize(p) > 0 for p in paths)
    cut = np.loadtxt(str(folder / ('%s_cut.txt' % stem)))
    assert cut.shape[1] == 3 and np.allclose(cut[:, 0], np.round(old.cutData[:, 0], 4))
    said = lay.panes.views['messages'].toPlainText()
    assert 'GID › Map & cuts (classic), the run on show' in said
    assert recorder.exceptions == []
    lay.close()


@needs_nx
def test_the_old_buttons_still_ask_for_a_name_and_write_as_before(old, qapp, recorder, tmp_path):
    """The split of Export GID and the cuts' Export (saveGIDDataTo, saveCutDataTo): the old GUI's buttons ask for the
    name and write the same files."""
    from lss_core.gid import GIDParams
    old.gidParams = GIDParams(pinhole=False)
    old.openSpecFileNamed(NX)
    old.directory = str(tmp_path)
    old.show()
    sweep._select_scans(old, qapp, [old.scanRow(11), old.scanRow(12)])
    sweep._select_images(old, qapp)
    old.gidPatchPushButton.click()
    qapp.processEvents()
    recorder.save_name = str(tmp_path / 'by_hand.txt')
    k = old.ui.gidComboBox.findText('Export GID')
    old.ui.gidComboBox.setCurrentIndex(k)
    old.ui.gidComboBox.activated.emit(k)
    assert (tmp_path / 'by_hand_qxy_gid.txt').exists() and (tmp_path / 'by_hand_q2d_gid.txt').exists()
    old.ui.pilCutDirComboBox.setCurrentIndex(0)
    old.ui.pilIntRangeLineEdit.setText('0.1:0.4')
    old.ui.pilLineAreaPushButton.click()
    recorder.save_name = str(tmp_path / 'cut_by_hand.txt')
    old.ui.cutExportPushButton.click()
    assert (tmp_path / 'cut_by_hand.txt').exists()
    with pytest.raises(ValueError):
        old.cutData = {}
        old.saveCutDataTo(str(tmp_path / 'none.txt'))
    assert recorder.exceptions == []


# ---- a GID Patch running in the background when the pages go back (main man's ask 1)

def _gated_job(old, qapp, monkeypatch):
    """A background GID patch (gidbackground.GidPatchJob) of 10 frames (6 of scan 11, the 4 of scan 12) held at its
    start until the gate opens: GID Patch waits for it (MainWindow.gidWaitForJob)."""
    from lss_core import gid as gidmod
    gate = threading.Event()
    real = gidmod.pinhole_patch

    def held(*a, **k):
        gate.wait(60)
        return real(*a, **k)
    monkeypatch.setattr(gidmod, 'pinhole_patch', held)
    old.prefs['gid_background_patch'] = True
    sweep._select_images(old, qapp, list(range(6)) + list(range(41, 45)))
    job = old.gidJob
    assert job is not None and not job.done
    return gate, job


@needs_nx
@pytest.mark.parametrize('how', ['switch', 'close'])
def test_a_patch_running_in_the_background_lands_in_the_old_window_after_the_pages_go_back(old, qapp, recorder,
                                                                                           tmp_path, monkeypatch,
                                                                                           how):
    from PyQt5.QtCore import QTimer
    lay = _on_nx(old, qapp, tmp_path)
    page = _classic(lay, qapp)
    _taken(page, lay, old)
    gate, job = _gated_job(old, qapp, monkeypatch)
    done = []

    def act():
        if how == 'switch':
            lay.oldGuiAction.trigger()
        else:
            lay.close()
        done.append((page.borrowed, job.done))
        gate.set()
    QTimer.singleShot(300, act)
    old.gidPatchPushButton.click()                             # waits for the job, the events handled meanwhile
    qapp.processEvents()
    assert done == [(False, False)]                            # the pages went back while the job ran
    assert job.done and job.result is not None
    _given_back(page, old)
    assert old.pilGid.panel.state()['frames'][0]['data'] is not None                 # the map landed in the old GUI
    assert old.ui.pilStack.currentWidget() is old.ui.pilGidPage
    assert old.isVisible() == (how == 'switch')
    assert recorder.exceptions == []
    if how == 'switch':
        old.experimentLayoutsAction.trigger()
        lay.timer.stop()
        lay.close()


# ---- the borrow helper

def _flow():
    import flowrow
    return flowrow.FlowLayout()


@pytest.mark.parametrize('kind', ['box', 'grid', 'form', 'flow'])
def test_the_borrow_helper_takes_and_gives_back_in_place(qapp, kind):
    from PyQt5.QtWidgets import QFormLayout, QGridLayout, QLabel, QVBoxLayout, QWidget
    from expgui.borrow import Borrow
    home, away = QWidget(), QWidget()
    dest = QVBoxLayout(away)
    a, w, b = QLabel('a'), QLabel('the one'), QLabel('b')
    w.setObjectName('lent')
    if kind == 'box':
        lay = QVBoxLayout(home)
        for x in (a, w, b):
            lay.addWidget(x)
    elif kind == 'grid':
        lay = QGridLayout(home)
        lay.addWidget(a, 0, 0)
        lay.addWidget(w, 1, 2, 1, 2)
        lay.addWidget(b, 2, 0)
    elif kind == 'form':
        lay = QFormLayout(home)
        lay.addRow('first', a)
        lay.addRow('lent', w)
        lay.addRow('last', b)
    else:
        lay = _flow()
        home.setLayout(lay)
        for x in (a, w, b):
            lay.addWidget(x)

    def place():
        k = lay.indexOf(w)
        if kind == 'grid':
            return k, lay.getItemPosition(k)
        if kind == 'form':
            return k, lay.getWidgetPosition(w)
        return k, None
    home.show()
    away.show()
    qapp.processEvents()
    before = place()
    held = [lay.itemAt(k).widget() for k in range(lay.count())]
    hid = QLabel('hidden inside')
    hid.setParent(w)
    hid.hide()                                                  # hidden by a call: stays hidden throughout
    lent = Borrow(w)
    assert lent.take(dest) is True and lent.taken
    qapp.processEvents()
    assert w.parentWidget() is away and w.isVisible() and lay.indexOf(w) < 0
    ph = lay.itemAt(before[0]).widget()
    assert ph is lent.placeholder and ph.property('borrowedFrom') and not ph.isVisible()
    assert lent.take(dest) is False                             # twice: nothing more
    assert lent.give_back() is True and not lent.taken
    qapp.processEvents()
    assert w.parentWidget() is home and place() == before and w.isVisible() and hid.isHidden()
    assert [lay.itemAt(k).widget() for k in range(lay.count())] == held
    assert lent.give_back() is False
    home.hide()                                                 # a widget hidden by a call before: hidden after
    w.hide()
    lent.take(dest)
    qapp.processEvents()
    assert w.isHidden()
    lent.give_back()
    assert w.isHidden() and place() == before
    home.deleteLater()
    away.deleteLater()


def test_a_page_is_wrapped_into_one_container_and_looks_the_same(qapp):
    from PyQt5.QtWidgets import QGridLayout, QLabel, QPushButton, QWidget
    from expgui.borrow import wrap_page
    page = QWidget()
    g = QGridLayout(page)
    g.setContentsMargins(3, 4, 5, 6)
    x, y = QLabel('x'), QPushButton('y')
    g.addWidget(x, 0, 0)
    g.addWidget(y, 1, 1)
    y.hide()
    page.show()
    qapp.processEvents()
    body = wrap_page(page, 'pageBody')
    qapp.processEvents()
    assert body.objectName() == 'pageBody' and body.layout() is g and wrap_page(page, 'pageBody') is body
    assert page.layout().count() == 1 and page.layout().itemAt(0).widget() is body
    assert page.layout().contentsMargins().left() == 0 and g.contentsMargins().left() == 3
    assert x.parentWidget() is body and x.isVisible() and y.isHidden()
    page.deleteLater()
