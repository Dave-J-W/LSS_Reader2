"""#585 (owner, 2026-12-11): "make sure that all the panes are resizable (within reason). I find many large screen
divisors unmovable ... Also make the look of the tabs per se more easy to see, like the experimental view".

Every large division of the main window (its tabs, and the sidebar beside them) is a splitter made the same way
(MainWindow.keepSplitter): children that can't be dragged away, a 7 px handle drawn so that it is seen and saying what
it shares, sizes kept between sessions; the tab bars take the Experiment layout's tab rules (ngui.theme.tab_sheet), on
the bars only."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QSpinBox, QSplitter, QTabWidget, QToolButton, QWidget

import prefsdialog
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
SIDEBAR = [('sidebarSplitter', Qt.Horizontal, 2), ('sidebarListsSplitter', Qt.Vertical, 3)]


def _tab(w, text):
    tabs = w.ui.PlotWidget
    for k in range(tabs.count()):
        if tabs.tabText(k) == text:
            return tabs.widget(k)
    raise AssertionError(text)


def _least(widget, orientation):
    m, h = widget.minimumSize(), widget.minimumSizeHint()
    return max(m.width(), h.width()) if orientation == Qt.Horizontal else max(m.height(), h.height())


def _near(c, hexcolour, tol=40):
    want = QColor(hexcolour)
    return max(abs(c.red() - want.red()), abs(c.green() - want.green()), abs(c.blue() - want.blue())) <= tol


def _check(w, split, name, orientation, n):
    assert split is not None, name
    assert split.orientation() == orientation and split.count() == n, name
    assert not split.childrenCollapsible() and split.handleWidth() == 7, name
    assert split.styleSheet() == '', name                     # on the handles only (a sheet here cascades)
    for k in range(1, n):
        tip = split.handle(k).toolTip()
        assert tip.startswith('Drag to share the') and tip.endswith('kept between sessions'), (name, tip)
        assert split.handle(k).styleSheet() == theme.handle_sheet(), name
    for k in range(n):
        assert _least(split.widget(k), orientation) >= w.SPLITTER_LEAST, (name, k)


def test_every_tab_has_its_splitters_made_the_same_way(window, qapp, recorder):
    w = window
    w.buildBurnDialog()                        # the burn test's page, built by Burn Test, in the Burn test tab
    w.showBurnTab(w.uipdburn)
    qapp.processEvents()
    for tab, splits in SPLITTERS.items():
        page = _tab(w, tab)
        for name, orientation, n in splits:
            _check(w, page.findChild(QSplitter, name), name, orientation, n)
    for name, orientation, n in SIDEBAR:                      # the review's M5: the sidebar beside the tabs too
        _check(w, w.findChild(QSplitter, name), name, orientation, n)
    assert w.ui.splitter_3.objectName() == 'sidebarSplitter' and w.ui.splitter.objectName() == 'sidebarListsSplitter'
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


def test_the_handles_are_drawn_and_the_panes_controls_keep_their_size(window, qapp, recorder):
    """The review's I1: under the native Windows style a handle was the window's own colour, so a division that can
    be dragged looked fixed. Each handle is drawn BORDER grey; nothing reaches the panes' controls."""
    w = window
    w.resize(1600, 1000)
    w.ui.PlotWidget.setCurrentWidget(w.ui.tab_3)
    qapp.processEvents()
    handle = w.ui.plotSplitter.handle(1)
    img = handle.grab().toImage()
    pixel = img.pixelColor(img.width() // 2, img.height() // 2)
    assert pixel != w.palette().color(w.backgroundRole()), pixel.name()
    assert _near(pixel, theme.BORDER, tol=8), pixel.name()
    # a spin box in a pane: its size hint is the same in a splitter made by keepSplitter as in one left alone
    hints = []
    for keep in (False, True):
        split = QSplitter(Qt.Horizontal)
        split.setObjectName('probeSplitter')
        box = QSpinBox()
        box.setRange(0, 100000)
        pane = QWidget()
        split.addWidget(box)
        split.addWidget(pane)
        if keep:
            w.keepSplitter(split, [100, 100], 'Drag to share the width between the two; kept between sessions')
        split.resize(400, 100)
        split.show()
        qapp.processEvents()
        hints.append(box.sizeHint())
        split.close()
        split.deleteLater()
    assert hints[0] == hints[1]
    # a handle made after keepSplitter (a child added later) is drawn too
    split = QSplitter(Qt.Vertical)
    split.setObjectName('laterSplitter')
    split.addWidget(QWidget())
    split.addWidget(QWidget())
    w.keepSplitter(split, [50, 50], 'Drag to share the height; kept between sessions')
    split.addWidget(QWidget())
    split.show()
    qapp.processEvents()
    assert split.handle(2).styleSheet() == theme.handle_sheet()
    split.close()
    split.deleteLater()
    assert recorder.exceptions == []


def test_a_dragged_split_is_kept_once_the_drag_pauses_and_a_new_window_starts_with_it(qapp, recorder, monkeypatch):
    from mainwindow import MainWindow
    writes = []
    save = prefsdialog.prefs_store.save
    monkeypatch.setattr(prefsdialog.prefs_store, 'save', lambda p: (writes.append(dict(p)), save(p))[1])
    w = MainWindow()
    w.resize(1, 1)                                     # its least size
    w.show()
    w.ui.PlotWidget.setCurrentWidget(w.ui.tab_3)
    qapp.processEvents()
    split = w.ui.plotSplitter
    total = sum(split.sizes())
    for k in range(10):                                # the steps of one drag (the review's M1): no write yet
        split.moveSplitter(total // 2 + 20 - 2 * k, 1)
    split.moveSplitter(total * 6 // 10, 1)             # where the drag ends: 60 % for the plot (87 % before)
    qapp.processEvents()
    assert writes == [] and 'plotSplitter' not in (preferences.load().get('splitter_sizes') or {})
    QTest.qWait(w.SPLITTER_SAVE_MS + 200)              # the drag has paused: one write
    assert len(writes) == 1
    kept = preferences.load()['splitter_sizes']
    assert kept['plotSplitter'] == [int(v) for v in split.sizes()] and abs(split.sizes()[0] - total * 6 // 10) < 10
    assert 'mca_split' not in kept                     # the MCA spectra's split keeps its own key
    w.mcaPlotSplitter.setSizes([700, 300])
    w.mcaPlotSplitter.splitterMoved.emit(700, 1)
    assert len(writes) == 1
    w.close()                                          # a drag not written yet is written at the close
    assert len(writes) == 2 and preferences.load()['mca_split'] == [int(v) for v in w.mcaPlotSplitter.sizes()]
    # the review's M4: a new window of another size starts with the same shares (QSplitter keeps the proportions of
    # sizes set before the window is shown, for a splitter without stretch factors, as plotSplitter)
    w2 = MainWindow()
    assert w2.keptSplitterSizes(w2.ui.plotSplitter) == kept['plotSplitter']
    w2.resize(w.width() + 900, 1300)
    w2.show()
    w2.ui.PlotWidget.setCurrentWidget(w2.ui.tab_3)
    qapp.processEvents()
    a, b = w2.ui.plotSplitter.sizes()
    assert sum(w2.ui.plotSplitter.sizes()) > total + 500 and min(a, b) > 0             # wider, no pane at 0
    assert abs(a / (a + b) - kept['plotSplitter'][0] / sum(kept['plotSplitter'])) <= 0.05   # the same share
    assert recorder.exceptions == []


def test_a_bad_kept_value_falls_back_to_the_default(qapp, recorder):
    from mainwindow import MainWindow
    p = preferences.load()
    p['splitter_sizes'] = {'plotSplitter': [500],                  # a size missing
                           'twodSplitter': [0, 300],               # a pane dragged to nothing
                           'compareSplitter': 'wide',              # not a list
                           'refTopSplitter': [100, -1, 50],        # below 0
                           'dynamicsSplitter': [True, 3],          # not a size
                           'mcaSplitter': [2 ** 31, 300],          # too big for Qt (it raised in setSizes)
                           'mcaListSplitter': [200.5, 300],        # not a whole number of px
                           'refRoiSplitter': [100001, 300],        # above SPLITTER_MAX
                           'gidBurnSplitter': [2 ** 64, 300],      # an int too big for np.isfinite (it raised)
                           'pilRoiViewSplitter': [float('nan'), 300]}
    p['mca_split'] = [0, 10]
    preferences.save(p)
    w = MainWindow()
    for split in (w.ui.plotSplitter, w.ui.twodSplitter, w.compareTab.splitter, w.ui.refTopSplitter,
                  w.dynamicsTab.splitter, w.ui.mcaSplitter, w.ui.mcaListSplitter,
                  w.findChild(QSplitter, 'refRoiSplitter'), w.findChild(QSplitter, 'gidBurnSplitter'),
                  w.findChild(QSplitter, 'pilRoiViewSplitter')):
        assert w.keptSplitterSizes(split) is None, split.objectName()
    assert w.keptSplitterSizes(w.mcaPlotSplitter, 'mca_split') is None
    w.resize(2900, 1000)            # the width this test always ran at: until #587 the tool rows held the window at
    w.show()                        # 2872 px offscreen whatever it asked for (1600); the defaults need the room
    for page, split, big in ((w.ui.tab_3, w.ui.plotSplitter, 0), (w.ui.tab_4, w.ui.twodSplitter, 0),
                             (w.compareTab, w.compareTab.splitter, 1), (w.ui.mcaTab, w.ui.mcaSplitter, 0)):
        w.ui.PlotWidget.setCurrentWidget(page)
        qapp.processEvents()
        sizes = split.sizes()
        assert sizes[big] > 2 * sizes[1 - big] and min(sizes) > 0, (split.objectName(), sizes)   # the defaults
    a, b = w.mcaPlotSplitter.sizes()
    assert min(a, b) > 0 and abs(a - b) <= 0.1 * (a + b)            # the default: half and half
    assert recorder.exceptions == []


def test_the_sidebar_comes_back_as_wide_as_kept(qapp, recorder):
    """#585 re-review: the sidebar's kept width is restored at first show, as a width (not a share of the window): a
    wider window gives the tabs the room. The lists' heights (#434's sizing, ``sizeLeftPanel``) are a matter of their
    own splitter, not of this one."""
    from mainwindow import MainWindow
    p = preferences.load()
    p['splitter_sizes'] = {'sidebarSplitter': [760, 1000]}             # above the sidebar's least width
    preferences.save(p)
    w = MainWindow()
    w.resize(w.minimumSizeHint().width() + 1000, 1000)     # wider than its least width: room for the kept sidebar
    w.show()
    qapp.processEvents()
    assert abs(w.ui.splitter_3.sizes()[0] - 760) <= 2, w.ui.splitter_3.sizes()
    w.resize(w.width() + 400, 1000)
    qapp.processEvents()
    assert abs(w.ui.splitter_3.sizes()[0] - 760) <= 2, w.ui.splitter_3.sizes()     # the tabs took the 400 px
    assert w.ui.splitter_3.objectName() == 'sidebarSplitter' and w.ui.splitter.objectName() == 'sidebarListsSplitter'
    w.close()
    assert recorder.exceptions == []


def test_the_tab_bars_take_the_experiment_layouts_look_and_nothing_else(window, qapp, recorder):
    w = window
    w.buildBurnDialog()
    for name in w.TAB_WIDGETS:
        tabs = w.findChild(QTabWidget, name) or getattr(w.uipdburn, name, None)
        assert tabs is not None and tabs.objectName() == name
        sheet = tabs.tabBar().styleSheet()
        assert 'QTabWidget#%s > QTabBar::tab:selected' % name in sheet and theme.ACCENT in sheet, name
        assert tabs.styleSheet() == ''               # on the bar only: the pages' controls keep their sizes
    assert QApplication.instance().styleSheet() == '' and w.styleSheet() == ''
    bar = w.ui.PlotWidget.tabBar()
    assert bar.font().pointSizeF() == pytest.approx(QApplication.font('QTabBar').pointSizeF(), abs=0.05)
    assert bar.usesScrollButtons()
    # the review's M3: the look, in pixels (the rules apply to the bar, not only its sheet's text)
    w.resize(1600, 1000)
    w.ui.PlotWidget.setCurrentWidget(w.ui.mcaTab)
    qapp.processEvents()
    img = bar.grab().toImage()
    cur = bar.tabRect(bar.currentIndex())
    top = img.pixelColor(cur.center().x(), cur.top() + 1)
    assert _near(top, theme.ACCENT), top.name()                     # the 3 px blue top edge of the tab on show
    face = img.pixelColor(cur.left() + 4, cur.center().y())
    assert _near(face, theme.CARD, tol=12), face.name()            # white
    other = bar.tabRect(0 if bar.currentIndex() else 1)
    face = img.pixelColor(other.left() + 4, other.center().y())
    assert _near(face, theme.TAB, tol=12), face.name()             # a tab not on show: grey
    assert recorder.exceptions == []


def _darkest(img, rect):
    return min(img.pixelColor(x, y).lightness() for x in range(rect.left() + 3, rect.right() - 3)
               for y in range(rect.top() + 4, rect.bottom() - 2))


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
    tabs.setTabEnabled(2, False)
    tabs.resize(1200, 200)
    tabs.show()
    qapp.processEvents()
    img = tabs.tabBar().grab().toImage()               # a disabled tab's title is lighter than an enabled one's
    on = _darkest(img, tabs.tabBar().tabRect(1))
    if on < 200:                                       # only where glyphs are drawn: an offscreen worker under
        assert _darkest(img, tabs.tabBar().tabRect(2)) > on + 30    # pytest-xdist drew none (both tabs 230)
    tabs.resize(400, 200)                              # the bar far wider than its window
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
