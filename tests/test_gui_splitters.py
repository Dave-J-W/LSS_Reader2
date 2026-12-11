"""#585 (owner, 2026-12-11): "make sure that all the panes are resizable (within reason). I find many large screen
divisors unmovable ... Also make the look of the tabs per se more easy to see, like the experimental view".

Every large division of the main window's tabs is a splitter made the same way (MainWindow.keepSplitter): children
that can't be dragged away, a 7 px handle that says what it shares, sizes kept between sessions; the tab bars take the
Experiment layout's tab rules (ngui.theme.tab_sheet), on the bars only."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QLabel, QSplitter, QTabWidget, QToolButton

from lss_core import preferences
from ngui import theme

pytestmark = pytest.mark.gui

# tab: (splitter, its orientation, its number of children)
SPLITTERS = {
    'Pilatus': [('pilRoiSplitter', Qt.Horizontal, 2), ('pilRoiViewSplitter', Qt.Vertical, 2)],
    'GID': [('gidBurnSplitter', Qt.Vertical, 2)],
    'Reflectivity': [('refTopSplitter', Qt.Horizontal, 3), ('refSplitter', Qt.Vertical, 2),
                     ('refDataSplitter', Qt.Horizontal, 3), ('refRoiSplitter', Qt.Horizontal, 2)],
    'MCA': [('mcaSplitter', Qt.Horizontal, 2), ('mcaListSplitter', Qt.Vertical, 2),
            ('mcaPlotSplitter', Qt.Vertical, 2)],
    'Plot': [('plotSplitter', Qt.Horizontal, 2)],
    '2D_Plot': [('twodSplitter', Qt.Horizontal, 2)],
    'Dynamics': [('dynamicsSplitter', Qt.Horizontal, 2), ('dynamicsCutsSplitter', Qt.Vertical, 2)],
    'Compare': [('compareSplitter', Qt.Horizontal, 2)],
    'Burn test': [('burnCompareSplitter', Qt.Vertical, 2)],
}


def _tab(w, text):
    tabs = w.ui.PlotWidget
    for k in range(tabs.count()):
        if tabs.tabText(k) == text:
            return tabs.widget(k)
    raise AssertionError(text)


def _least(widget, orientation):
    m, h = widget.minimumSize(), widget.minimumSizeHint()
    return max(m.width(), h.width()) if orientation == Qt.Horizontal else max(m.height(), h.height())


def test_every_tab_has_its_splitters_made_the_same_way(window, qapp, recorder):
    w = window
    w.buildBurnDialog()                        # the burn test's page, built by Burn Test, in the Burn test tab
    w.showBurnTab(w.uipdburn)
    qapp.processEvents()
    for tab, splits in SPLITTERS.items():
        page = _tab(w, tab)
        for name, orientation, n in splits:
            split = page.findChild(QSplitter, name)
            assert split is not None, (tab, name)
            assert split.orientation() == orientation and split.count() == n, name
            assert not split.childrenCollapsible() and split.handleWidth() == 7, name
            for k in range(1, n):
                tip = split.handle(k).toolTip()
                assert tip.startswith('Drag to share the') and tip.endswith('kept between sessions'), (name, tip)
            for k in range(n):
                assert _least(split.widget(k), orientation) >= w.SPLITTER_LEAST, (name, k)
    # the widgets moved into the splitters keep their names (the code and the tests find them)
    u = w.ui
    for split, inside in ((u.refTopSplitter, [u.refQzListWidget, u.refADDataPlotWidget, u.refBadPixListWidget]),
                          (u.refSplitter, [u.refTopSplitter, u.splitter_2, w.refProvenanceLabel, u.refQLineEdit]),
                          (u.mcaSplitter, [w.mcaSubTabs, u.mcaDataListWidget, u.mcaFileListWidget, u.mcaRanLineEdit]),
                          (u.mcaListSplitter, [u.mcaDataListWidget, u.mcaFileListWidget]),
                          (u.plotSplitter, [u.PlotMplWidget, u.plotFileListWidget]),
                          (u.twodSplitter, [u.twodPlotMplWidget, u.twodPlotFileListWidget])):
        for child in inside:
            assert split.isAncestorOf(child), (split.objectName(), child.objectName())
    assert u.splitter_2 is u.refDataSplitter and not u.line_2.isVisible()      # the handle is the divide
    assert recorder.exceptions == []


def test_a_dragged_split_is_kept_and_a_new_window_starts_with_it(qapp, recorder):
    from mainwindow import MainWindow
    w = MainWindow()
    w.resize(1600, 1000)
    w.show()
    w.ui.PlotWidget.setCurrentWidget(w.ui.tab_3)
    qapp.processEvents()
    split = w.ui.plotSplitter
    total = sum(split.sizes())
    split.moveSplitter(total // 2, 1)                  # as a drag of the handle ends
    qapp.processEvents()
    kept = preferences.load()['splitter_sizes']
    assert kept['plotSplitter'] == [int(v) for v in split.sizes()] and abs(split.sizes()[0] - total // 2) < 10
    assert 'mca_split' not in kept                     # the MCA spectra's split keeps its own key
    w.mcaPlotSplitter.setSizes([700, 300])
    w.mcaPlotSplitter.splitterMoved.emit(700, 1)
    assert preferences.load()['mca_split'] == [int(v) for v in w.mcaPlotSplitter.sizes()]
    w2 = MainWindow()
    assert w2.keptSplitterSizes(w2.ui.plotSplitter) == kept['plotSplitter']
    w2.resize(1600, 1000)
    w2.show()
    w2.ui.PlotWidget.setCurrentWidget(w2.ui.tab_3)
    qapp.processEvents()
    a, b = w2.ui.plotSplitter.sizes()
    assert abs(a - b) <= 0.1 * (a + b)                 # half and half, as dragged (the default gives the plot 87 %)
    assert recorder.exceptions == []


def test_a_bad_kept_value_falls_back_to_the_default(qapp, recorder):
    from mainwindow import MainWindow
    p = preferences.load()
    p['splitter_sizes'] = {'plotSplitter': [500],                  # a size missing
                           'twodSplitter': [0, 300],               # a pane dragged to nothing
                           'compareSplitter': 'wide',              # not a list
                           'refTopSplitter': [100, -1, 50],        # below 0
                           'dynamicsSplitter': [True, 3]}          # not a size
    p['mca_split'] = [0, 10]
    preferences.save(p)
    w = MainWindow()
    for split in (w.ui.plotSplitter, w.ui.twodSplitter, w.compareTab.splitter, w.ui.refTopSplitter,
                  w.dynamicsTab.splitter):
        assert w.keptSplitterSizes(split) is None, split.objectName()
    assert w.keptSplitterSizes(w.mcaPlotSplitter, 'mca_split') is None
    w.resize(1600, 1000)
    w.show()
    for page, split, big in ((w.ui.tab_3, w.ui.plotSplitter, 0), (w.ui.tab_4, w.ui.twodSplitter, 0),
                             (w.compareTab, w.compareTab.splitter, 1)):
        w.ui.PlotWidget.setCurrentWidget(page)
        qapp.processEvents()
        sizes = split.sizes()
        assert sizes[big] > 2 * sizes[1 - big] and min(sizes) > 0, (split.objectName(), sizes)   # the defaults
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    qapp.processEvents()
    a, b = w.mcaPlotSplitter.sizes()
    assert min(a, b) > 0 and abs(a - b) <= 0.1 * (a + b)            # the default: half and half
    assert recorder.exceptions == []


def test_the_tab_bars_take_the_experiment_layouts_look_and_nothing_else(window, qapp, recorder):
    w = window
    w.buildBurnDialog()
    for name in w.TAB_WIDGETS:
        tabs = w.findChild(QTabWidget, name) or getattr(w.uipdburn, name, None)
        assert tabs is not None and tabs.objectName() == name
        sheet = tabs.tabBar().styleSheet()
        assert 'QTabWidget#%s > QTabBar::tab:selected' % name in sheet and theme.ACCENT in sheet, name
        assert 'border-top: 3px solid' in sheet and 'font-weight: 600' in sheet
        assert ':hover:!selected' in sheet and ':disabled { color: %s; }' % theme.MUTED in sheet
        assert tabs.styleSheet() == ''               # on the bar only: the pages' controls keep their sizes
    assert QApplication.instance().styleSheet() == '' and w.styleSheet() == ''
    bar = w.ui.PlotWidget.tabBar()
    assert bar.font().pointSizeF() == pytest.approx(QApplication.font('QTabBar').pointSizeF(), abs=0.05)
    assert bar.usesScrollButtons()
    assert recorder.exceptions == []


def test_the_tab_rules_are_scoped_and_the_scroll_arrows_still_scroll(qapp, recorder):
    sheet = theme.tab_sheet('PlotWidget', 'mcaSubTabWidget', font_pt=11)
    for line in sheet.splitlines():
        if '{' in line:
            assert line.startswith('QTabWidget#PlotWidget') or line.startswith('QTabWidget#mcaSubTabWidget'), line
    assert 'font-size: 11.0pt' in sheet and '::pane' in sheet
    assert '::pane' not in theme.tab_sheet('PlotWidget', pane=False)
    tabs = QTabWidget()
    tabs.setObjectName('PlotWidget')
    for k in range(12):
        tabs.addTab(QLabel(str(k)), 'A long tab title %d' % k)
    tabs.tabBar().setStyleSheet(theme.tab_sheet('PlotWidget', font_pt=11, pane=False))
    tabs.resize(400, 200)                              # the bar far wider than its window
    tabs.show()
    qapp.processEvents()
    arrows = [b for b in tabs.tabBar().findChildren(QToolButton) if b.isVisible()]
    assert len(arrows) == 2
    right = max(arrows, key=lambda b: b.x())
    x0 = tabs.tabBar().tabRect(0).x()
    right.click()
    qapp.processEvents()
    assert tabs.tabBar().tabRect(0).x() < x0           # scrolled to the right
    tabs.close()
    tabs.deleteLater()
    assert recorder.exceptions == []
