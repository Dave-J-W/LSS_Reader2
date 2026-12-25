"""GID › Map & cuts (classic): the old GUI's own GID map and line/area cuts in the Experiment layout (#884).

The owner, 2026-12-23: "I also want a tab in gid just for the old style gid map and line cuts"; on mockups m884a-b,
Map and Cuts sub-tabs as the old window has them (the map the whole height, the cuts one click away), the tab after
Reduce & fit with a tooltip naming the page that overlaps it (GID › Reduce & fit, the same map from the layout's own
pinhole patch).

Moved in, not rewritten. Since the flip (#906) every reader start builds the old window hidden behind the layout (its
``oldWindow``). While the layout is on show this page borrows that window's live pages (``expgui.borrow``): the
Pilatus page whole on Map (the top row, the map with its colour bar and profiles, the movie row, GID Patch,
Worksheet…, the cut direction and range) and the Line/Area Cuts page whole on Cuts, so the old methods go on driving
them and the owner finds them as he knows them. They are given back, to the same places and as visible as they were,
before the old window shows (``MainWindow.switchToOldGui``, its showEvent) and when the layout closes.

While borrowed:

- the old window is brought to the layout's state as a user of the old GUI would set it: the layout's SPEC file, the
  GID series on show typed into its scan box and every frame selected (Select All). The map is made as in the old
  GUI, by pressing GID Patch; a series it shows already is left as it is (its map and zoom kept). The old GUI's
  selection is not put back when the pages go back: that would throw away the map just made, and the old GUI then
  shows the same series and map;
- the old controls that leave the GID map are hidden (Reflectivity, Ref Patch, the GISAXS menu, Burn Test, GIOXS),
  the write-outs are taken off the page (Save image…, the cuts' Export: File › Export… writes them, the owner's
  ruling of 2026-12-23) and the GID menu's Export GID is greyed;
- the map has the shared line-cut band and range (#679, views.linecut), along the old cut direction (Q H Cut: a
  band in Qz; Q V Cut: a band in Qxy; with the map in Q axes), kept in step both ways with the old range box;
- the old worksheet and cut-fit options docks show in the layout's right dock area, and Form Factor over the layout;
- the old code that puts the cuts page in front (``MainWindow.showCutsPage``) shows the Cuts sub-tab.

Opened with no old window, with the old GUI on show, with no file or with no GID series on show, the page says so in
one line and borrows nothing."""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QTabWidget, QVBoxLayout,
                             QWidget)

from expgui.base import left_column, series_label
from expgui.borrow import Borrow, hidden_state, restore_hidden, wrap_page
from views import addendumtip

TITLE = 'Map & cuts (classic)'
HIDDEN = ('pilRefPushButton', 'pilRefPatchPushButton', 'gisaxsComboBox', 'pilBurnPushButton', 'pilGioxsPushButton')
PARKED = ('pilSaveImagePushButton', 'cutExportPushButton')       # write-outs: File › Export… writes them
DOCKS = ('worksheet', 'cutfit')                                  # the old docks the classic pages open
EXPORT_GID = 'Export GID'
BAND_AXIS = {0: 'y', 1: 'x'}       # the old cut direction (pilCutDirComboBox) -> the band's axis: Q H Cut a Qz band
NO_OLD = 'The classic map needs the old GUI, which is not running.'
OLD_ON_SHOW = 'The old GUI is on show: its map and cuts are there.'
NO_FILE = 'Open a SPEC file first: the classic map is made of its GID series.'
NO_SERIES = 'No GID series on show: choose one in the Data dock.'


def old_pages(old):
    """The old window's (Pilatus page, Line/Area Cuts page), or None for a stand-in without them."""
    ui = getattr(old, 'ui', None)
    pil, cuts = getattr(ui, 'pilatusTab', None), getattr(ui, 'cutAreaTab', None)
    return (pil, cuts) if pil is not None and cuts is not None else None


class ClassicPage(QWidget):
    """GID › Map & cuts (classic): Map and Cuts sub-tabs (``gidClassicTabs``), each with a left column (the input,
    the state, Map's line cut, the Result box) beside the old window's page it borrows."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.window = model.parent()
        self.setObjectName('gidClassicPage')
        self.borrowed = False
        self.borrows = []                 # expgui.borrow.Borrow, in the order taken
        self.hidden = []                  # (widget, hidden_state) of HIDDEN
        self.exportItem = None            # (the GID menu's Export GID item, its enabled state, its tooltip)
        self.saveText = None              # the cuts' Save button's own text
        self.docks = {}                   # key -> (dock, area, floating, tabbed with, hidden_state)
        self.links = []                   # (signal, slot) connected while borrowed
        self.lineCut = None
        self.parking = None               # the old window's hidden holder of the PARKED write-outs
        self._from_old = self._from_band = False
        self._pending = False
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        self.notice = QLabel('')
        self.notice.setObjectName('gidClassicNoticeLabel')
        self.notice.setWordWrap(True)
        v.addWidget(self.notice)
        self.tabs = QTabWidget()
        self.tabs.setObjectName('gidClassicTabs')
        self.tabs.setDocumentMode(True)
        self.mapTab, self.mapHost, mlv = self._tab('gidClassicMapTab', 'GID · Map (classic)',
                                                   'The old GUI\'s Pilatus page with its GID map, moved in whole')
        self.mapSeries, self.mapState = self._input(mlv, 'gidClassicMap')
        box = QGroupBox('Line cut')
        box.setObjectName('gidClassicLineCutBox')
        addendumtip.tip(box, 'Drag a band on the map or type its range: the old range box follows, and Line/Area '
                             'Cuts cuts it.', 'exp.gid.classic-line-cut')
        self.lineCutBox = QVBoxLayout(box)
        mlv.addWidget(box)
        box = QGroupBox('Result')
        f = QVBoxLayout(box)
        self.saveMapButton = QPushButton('Save result')
        self.saveMapButton.setObjectName('gidClassicSaveMapPushButton')
        addendumtip.tip(self.saveMapButton, 'Save the classic GID map into the old GUI\'s workbook, as its Save to '
                                            'workbook does.', 'exp.gid.classic-save')
        self.saveMapButton.clicked.connect(self.save_map)
        f.addWidget(self.saveMapButton)
        mlv.addWidget(box)
        mlv.addStretch(1)
        self.cutsTab, self.cutsHost, clv = self._tab('gidClassicCutsTab', 'GID · Cuts (classic)',
                                                     'The old GUI\'s Line/Area Cuts page, moved in whole')
        self.cutsSeries, self.cutsState = self._input(clv, 'gidClassicCuts')
        box = QGroupBox('Result')
        box.setObjectName('gidClassicCutsResultBox')
        self.cutsResult = QVBoxLayout(box)
        clv.addWidget(box)
        clv.addStretch(1)
        self.tabs.addTab(self.mapTab, 'Map')
        self.tabs.setTabToolTip(0, 'The classic GID map, the whole height')
        self.tabs.addTab(self.cutsTab, 'Cuts')
        self.tabs.setTabToolTip(1, 'The classic line/area cuts of the map')
        v.addWidget(self.tabs, 1)
        self.tabs.currentChanged.connect(self.subtab_changed)
        model.seriesChanged.connect(self.series_changed)
        old = self.old()
        self.bodies = None
        if old is not None:               # each page's contents in one container, once (expgui.borrow.wrap_page)
            pil, cuts = old_pages(old)
            self.bodies = (wrap_page(pil, 'pilatusTabBody'), wrap_page(cuts, 'cutAreaTabBody'))
        self.show_state()

    def _tab(self, name, title, tip):
        """A sub-tab: its left column and the host the borrowed page goes into."""
        tab = QWidget()
        tab.setObjectName(name)
        h = QHBoxLayout(tab)
        h.setContentsMargins(0, 4, 0, 0)
        scroll, lv = left_column(title, tip)
        h.addWidget(scroll)
        return tab, h, lv

    def _input(self, lv, prefix):
        box = QGroupBox('Input')
        f = QFormLayout(box)
        series = QLabel('')
        series.setObjectName(prefix + 'SeriesLabel')
        series.setToolTip('The GID series on show (the Data dock): the old GUI shows its scans with every frame')
        f.addRow('Series', series)
        lv.addWidget(box)
        state = QLabel('')
        state.setObjectName(prefix + 'StateLabel')
        state.setWordWrap(True)
        state.setToolTip('Whether the old GUI\'s page is here (taken) or in the old GUI (not taken)')
        lv.addWidget(state)
        return series, state

    # ---- what there is

    def old(self):
        """The old window the layout keeps (``oldWindow``) when it has the pages to borrow, else None."""
        from . import prefs as layout_prefs
        old = layout_prefs.old_window(self.window)
        return old if old is not None and old_pages(old) is not None else None

    def named(self, name):
        """The old window's widget ``name``: its ui's, its own attribute, or its child of that objectName."""
        old = self.old()
        w = getattr(old.ui, name, None) or getattr(old, name, None)
        if w is None:
            w = old.findChild(QWidget, name)
        if w is None and name == 'cutSaveWorkbookPushButton':
            w = (getattr(old, 'saveButtons', None) or {}).get('cut')
        return w

    def why_not(self):
        """Why nothing is borrowed now, in one line ('' when the pages can be taken)."""
        old = self.old()
        if old is None:
            return NO_OLD
        if old.isVisible():
            return OLD_ON_SHOW
        if not getattr(self.window, 'spec_path', None) or not getattr(self.window, 'real', False):
            return NO_FILE
        if not self.model.scans:
            return NO_SERIES
        return ''

    def show_state(self, why=None):
        """The notice alone (nothing borrowed), or the sub-tabs with their state lines."""
        if why is None:
            why = '' if self.borrowed else self.why_not()
        self.notice.setText(why)
        self.notice.setVisible(not self.borrowed)
        self.tabs.setVisible(self.borrowed)
        text = series_label(self.model.scans) if self.model.scans else ''
        for series, state in ((self.mapSeries, self.mapState), (self.cutsSeries, self.cutsState)):
            series.setText(text)
            state.setText('Taken from the old GUI' if self.borrowed else 'Not taken: %s' % why if why else '')
        self.follow_map()

    # ---- taking and giving back

    def showEvent(self, ev):
        super().showEvent(ev)
        self.take_later()

    def series_changed(self):
        if self.isVisible():
            self.take_later()

    def take_later(self):
        """``try_take`` once, after the events in hand (a switch hides the old window after showing the layout; a
        new file puts its series on show after emptying it)."""
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self.try_take)

    def try_take(self):
        """Shown: the old window brought to the series on show and its pages taken, or the reason why not (and what
        was borrowed given back)."""
        self._pending = False
        if not self.isVisible():
            return
        why = self.why_not()
        if why:
            self.give_back()
            self.show_state(why)
            return
        self.bring_in()
        self.take()
        self.show_state()

    def bring_in(self):
        """The old window on the layout's SPEC file and the GID series on show, every frame selected, as a user of
        the old GUI selects them (the scan box and Enter, Select All); False when it shows those scans already, then
        nothing changes (its map and zoom stay)."""
        from mainwindow import same_file
        old = self.old()
        spec = self.window.spec_path
        if not same_file(getattr(old, 'specFileName', None), spec):
            old.openSpecFileNamed(str(spec))
        scans = sorted(int(n) for n in self.model.scans)
        if sorted(int(n) for n in (getattr(old, 'selectedScanNums', None) or [])) == scans:
            return False
        old.ui.scansLineEdit.setText(','.join(str(n) for n in scans))
        old.ui.scansLineEdit.returnPressed.emit()
        frames = getattr(old, 'selectedPilFramesNums', None)
        listed = old.ui.imageListWidget.count()
        if listed and (frames is None or len(frames) != listed):     # Select All, as a new scan selection ticks it
            old.ui.imageSelectAllCheckBox.setCheckState(Qt.Checked)
            old.selectAllFramesOfNewScans()
        self.subtab_changed()
        return True

    def take(self):
        """The old pages into the sub-tabs, the old controls that leave the map hidden, the write-outs parked, the
        line cut on the map and the links made; False when they are borrowed already."""
        if self.borrowed or self.bodies is None:
            return False
        old = self.old()
        pil, cuts = self.bodies
        parked = [w for w in map(self.named, PARKED) if w is not None]       # found before the pages leave the
        save = self.named('cutSaveWorkbookPushButton')                       # old window (findChild there then
        hide = [w for w in map(self.named, HIDDEN) if w is not None]         # finds nothing)
        self.borrows = []
        for body, host in ((pil, self.mapHost), (cuts, self.cutsHost)):
            b = Borrow(body)
            b.take(host, 1)
            self.borrows.append(b)
        if self.parking is None:
            self.parking = QWidget(old)
            self.parking.setObjectName('gidClassicParking')
            self.parking.setVisible(False)
            QVBoxLayout(self.parking)
        for w in parked:
            b = Borrow(w)
            b.take(self.parking.layout())
            self.borrows.append(b)
        if save is not None:
            b = Borrow(save)
            b.take(self.cutsResult)
            self.borrows.append(b)
            self.saveText = save.text()
            save.setText('Save result')
        self.hidden = [(w, hidden_state(w)) for w in hide]
        for w in hide:
            w.setVisible(False)
        combo = old.ui.gidComboBox
        k = combo.findText(EXPORT_GID)
        item = combo.model().item(k) if k >= 0 and hasattr(combo.model(), 'item') else None
        if item is not None:
            self.exportItem = (item, item.isEnabled(), item.toolTip())
            item.setEnabled(False)
            item.setToolTip('File › Export… writes the classic GID map while the layout shows it')
        self.make_line_cut()
        ui = old.ui
        self.links = [(old.cutsPageShown, self.show_cuts), (old.dockShown, self.dock_shown),
                      (old.gidMapDrawn, self.map_drawn), (ui.PlotWidget.currentChanged, self.old_tab_changed),
                      (ui.gidComboBox.activated, self.gid_menu_used),
                      (ui.pilCutDirComboBox.currentIndexChanged, self.follow_direction),
                      (ui.pilAxesComboBox.currentIndexChanged, self.follow_direction),
                      (ui.pilIntRangeLineEdit.textChanged, self.old_range_changed)]
        for sig, slot in self.links:
            sig.connect(slot)
        self.borrowed = True
        for key in DOCKS:                  # a dock open in the old GUI comes along
            dock = (getattr(old, 'docks', None) or {}).get(key)
            if dock is not None and not dock.isHidden():
                self.dock_shown(key)
        self.subtab_changed()
        return True

    def give_back(self):
        """Everything borrowed back where it was, as visible as it was, the band off the map; False when nothing is
        borrowed."""
        if not self.borrowed:
            return False
        self.borrowed = False
        for sig, slot in self.links:
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.links = []
        self.docks_back()
        self.drop_line_cut()
        if self.exportItem is not None:
            item, on, tip = self.exportItem
            item.setEnabled(on)
            item.setToolTip(tip)
            self.exportItem = None
        for w, st in reversed(self.hidden):
            restore_hidden(w, st)
        self.hidden = []
        for b in reversed(self.borrows):
            if b.widget.objectName() == 'cutSaveWorkbookPushButton' and self.saveText is not None:
                b.widget.setText(self.saveText)
            b.give_back()
        self.borrows = []
        self.show_state()
        return True

    # ---- the docks and dialogs of the old pages

    def dock_shown(self, key):
        """An old dock the classic pages open (the worksheet, the cut-fit options) shown in the layout's right dock
        area, tabbed with the other one; given back to the old window's tab area with the pages."""
        old = self.old()
        dock = (getattr(old, 'docks', None) or {}).get(key)
        if not self.borrowed or key not in DOCKS or dock is None or key in self.docks:
            return
        host = getattr(old, 'paneHost', None) or old
        state = hidden_state(dock)
        self.docks[key] = (dock, host.dockWidgetArea(dock), dock.isFloating(), host.tabifiedDockWidgets(dock), state)
        others = [d for d, *_r in self.docks.values() if d is not dock]
        self.window.addDockWidget(Qt.RightDockWidgetArea, dock)
        if others:
            self.window.tabifyDockWidget(others[0], dock)
        dock.show()
        dock.raise_()

    def docks_back(self):
        old = self.old()
        host = getattr(old, 'paneHost', None) or old
        for key, (dock, area, floating, tabbed, state) in list(self.docks.items()):
            try:
                host.addDockWidget(area, dock)
                dock.setFloating(floating)
                near = [d for d in tabbed if host.dockWidgetArea(d) == area and d is not dock]
                if near:
                    host.tabifyDockWidget(near[0], dock)
                restore_hidden(dock, state if not floating else (dock.isHidden(), state[1]))
            except RuntimeError:          # a dock already gone with its window
                pass
        self.docks = {}

    def gid_menu_used(self, index):
        """The GID menu's Form Factor opens its dialog over the hidden old window: put it over the layout."""
        old = self.old()
        if old.ui.gidComboBox.itemText(index) != 'Form Factor':
            return
        d = getattr(old, 'uipdformfac', None)
        if d is None or not d.isVisible():
            return
        g = d.frameGeometry()
        g.moveCenter(self.window.frameGeometry().center())
        d.move(g.topLeft())
        d.raise_()
        d.activateWindow()

    # ---- the sub-tabs follow the old code, and it them

    def subtab_changed(self, *_a):
        """The old window's tab follows the sub-tab on show, as if the old GUI showed that page (the movie plays only
        on the Pilatus page, MainWindow.pilTabShown)."""
        old = self.old()
        if not self.borrowed or old is None:
            return
        page = old.ui.pilatusTab if self.tabs.currentWidget() is self.mapTab else old.ui.cutAreaTab
        if old.ui.PlotWidget.currentWidget() is not page:
            old.ui.PlotWidget.setCurrentWidget(page)

    def old_tab_changed(self, index):
        old = self.old()
        w = old.ui.PlotWidget.widget(index)
        if w is old.ui.pilatusTab:
            self.tabs.setCurrentWidget(self.mapTab)
        elif w is old.ui.cutAreaTab:
            self.tabs.setCurrentWidget(self.cutsTab)

    def show_cuts(self):
        """The old code put its cuts page in front (MainWindow.showCutsPage): the Cuts sub-tab."""
        self.tabs.setCurrentWidget(self.cutsTab)

    # ---- the line cut on the map (#679)

    def make_line_cut(self):
        from views.linecut import LineCut
        old = self.old()
        lc = LineCut.for_panel(old.pilGid.panel, ('Qxy', 'Qz'), ('1/Å', '1/Å'), 'y', 'gidClassicLineCut', self)
        lc.widget.axisCombo.setEnabled(False)
        lc.widget.axisCombo.setToolTip('Follows the old cut direction: Q H Cut a band in Qz, Q V Cut a band in Qxy')
        self.lineCutBox.addWidget(lc.widget)
        lc.rangeChanged.connect(self.band_changed)
        self.lineCut = lc
        self.follow_direction()

    def drop_line_cut(self):
        """The band off the map and the entry gone (the old GUI gets fixes only, no new feature)."""
        lc, self.lineCut = self.lineCut, None
        if lc is None:
            return
        panel = lc.band.panel
        try:
            panel.band_changed.disconnect(lc.band._dragged)
        except (TypeError, RuntimeError):
            pass
        panel.set_band(None)
        if getattr(panel, 'lineCut', None) is lc:
            del panel.lineCut
        lc.widget.setParent(None)
        lc.widget.deleteLater()
        lc.deleteLater()

    def band_axis(self):
        """The band's axis for the old cut direction, or None (a pixel cut, or the map not in Q axes)."""
        ui = self.old().ui
        if ui.pilAxesComboBox.currentText() != 'Q':
            return None
        return BAND_AXIS.get(ui.pilCutDirComboBox.currentIndex())

    def follow_direction(self, *_a):
        """The band along the old cut direction, its range the old box's; none for the other directions."""
        lc = self.lineCut
        if lc is None:
            return
        axis = self.band_axis()
        lc.widget.setEnabled(axis is not None)
        if axis is None:
            lc.band.panel.set_band(None)
            return
        self._from_old = True
        try:
            lc.cut.set_axis(axis)
            lc.band.refresh()
        finally:
            self._from_old = False
        self.old_range_changed(self.old().ui.pilIntRangeLineEdit.text())
        lc.band.show()

    def old_range_changed(self, text):
        """The old range box changed (typed, or set by the old code): the band follows."""
        from views.linecut import parse_range
        lc = self.lineCut
        if lc is None or self._from_band or self.band_axis() is None:
            return
        r = parse_range(text)
        if r is None:
            return
        self._from_old = True
        try:
            lc.cut.set_range(*r)
        finally:
            self._from_old = False

    def band_changed(self, lo, hi):
        """The band dragged or its range typed: the old range box follows, "lo:hi" as the old box writes it."""
        if self._from_old or self.band_axis() is None:
            return
        self._from_band = True
        try:
            self.old().ui.pilIntRangeLineEdit.setText('%.5g:%.5g' % (lo, hi))
        finally:
            self._from_band = False

    def map_drawn(self):
        """The old map drawn again: the band clamped to it, the Result box follows."""
        if self.lineCut is not None:
            self._from_old = True
            try:
                self.lineCut.refresh()
            finally:
                self._from_old = False
        self.follow_map()

    def follow_map(self):
        old = self.old()
        has = old is not None and self.borrowed and getattr(old, 'pilGIDData', None) is not None
        self.saveMapButton.setEnabled(bool(has))

    def save_map(self):
        """The old Save to workbook of the GID map."""
        self.old().saveGIDToWorkbook()

    # ---- File › Export… (the owner, 2026-12-23: write-outs go there)

    EXPORT_WHAT = 'the classic GID map and cuts'

    def export_parts(self):
        """[(part, what)] of the classic write-outs the old window has now, for its SPEC file and the layout's: the
        map's files (Export GID), the map as on screen (Save image…), the cuts (the cuts' Export)."""
        from mainwindow import same_file
        old = self.old()
        if old is None or not same_file(getattr(old, 'specFileName', None), getattr(self.window, 'spec_path', None)):
            return []
        out = []
        if not old.gidExportProblem():
            out.append(('map', 'the classic GID map'))
            if old.pilGidShown():
                out.append(('image', 'the classic GID map as an image'))
        if not old.cutExportProblem():
            out.append(('cuts', 'the classic cuts'))
        return out

    def has_export(self):
        return bool(self.export_parts())

    def export_what(self):
        return self.EXPORT_WHAT

    def export_series(self):
        old = self.old()
        scans = sorted(int(n) for n in (getattr(old, 'selectedScanNums', None) or []))
        return series_label(scans) if scans else ''

    def export_state(self):
        return ''

    def export_to(self, stem, part='map'):
        """The ``part`` written from ``stem`` (``<folder>/<SPEC file>_<series>``) + '_classic', as the old window's
        own write-out writes it (its file name given: MainWindow.saveGIDDataTo, saveCutDataTo). Returns the paths."""
        import os
        old = self.old()
        os.makedirs(os.path.dirname(stem) or '.', exist_ok=True)
        if part == 'map':
            return old.saveGIDDataTo(stem + '_classic')
        if part == 'cuts':
            return old.saveCutDataTo(stem + '_classic_cut.txt')
        if part == 'image':
            from views import gid_result
            path = stem + '_classic_map.png'
            gid_result.save_image(old.pilGid.state(), path, dpi=old.PIL_SAVE_DPI)
            return [path]
        raise ValueError('no classic write-out %r' % (part,))
