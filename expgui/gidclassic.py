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
- the old code that puts the cuts page in front (``MainWindow.showCutsPage``) shows the Cuts sub-tab;
- the old window's messages (``MainWindow.notify``) are said in the layout's Messages too, warnings as warnings;
- File › Export… offers the classic write-outs once the page has borrowed in this layout's life, ticked when this
  page is on show and unticked otherwise: the map (and its image) only while it is the map of the old window's
  selection (its own scans, ``gidLevels``), the cuts only while they were drawn here of the scans selected (and of
  that map, for a map's cut). Save result writes into the old GUI's workbook beside the SPEC file, as the old GUI
  does (GID › Compare does not list those saves).

Given back, the old window's tab is the one it showed before the take, and a Form Factor dialog opened meanwhile is
the old window's again.

Opened with no old window, with the old GUI on show, with no file or with no GID series on show, the page says so in
one line and borrows nothing."""
import logging

from PyQt5 import sip
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QTabWidget, QVBoxLayout,
                             QWidget)

from expgui.base import left_column, series_label
from expgui.borrow import Borrow, hidden_state, restore_hidden, wrap_page
from views import addendumtip

log = logging.getLogger(__name__)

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
SAVE_MAP_TIP = 'Saves this map into the old GUI\'s workbook beside the SPEC file, as the old GUI does.'
SAVE_CUTS_TIP = 'Saves these cuts into the old GUI\'s workbook beside the SPEC file, as the old GUI does.'
WARNINGS = ('warning', 'error', 'critical')     # MainWindow.notify's levels that are warnings in the layout too
BUSY_MS = 250                                   # a take put off while the old window waits for a job: tried again
INFO_MS = 8000                                  # an old info notice in the layout's status bar, as long as the old
                                                # window shows it in its own (MainWindow.notify)
STUCK = 'Not all of the old GUI\'s pages could be given back (%s): switch to the old GUI or close the layout to retry.'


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
        self.borrowedOnce = False         # taken in this layout's life: File › Export… offers the classic write-outs
        self.oldTab = None                # the old window's tab before the take, put back at give back
        self.saveTip = None               # the cuts' Save button's own tooltip
        self.dialogs = []                 # (Form Factor dialog, its own parent, its window flags) while the layout's
        self.stuck = []                   # the names of what a give back could not put back (tried again later)
        self.cutsMade = None              # (the old cutData drawn while borrowed, the scans selected then or None)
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
        addendumtip.tip(self.saveMapButton, SAVE_MAP_TIP, 'exp.gid.classic-save')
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
        """The notice alone (nothing borrowed, or a give back that left something borrowed: STUCK), or the sub-tabs
        with their state lines; never half-taken sub-tabs."""
        if why is None:
            why = (STUCK % ', '.join(self.stuck) if self.stuck else
                   '' if self.borrowed else self.why_not())
        shown = self.borrowed and not self.stuck
        self.notice.setText(why)
        self.notice.setVisible(not shown)
        self.tabs.setVisible(shown)
        text = series_label(self.model.scans) if self.model.scans else ''
        for series, state in ((self.mapSeries, self.mapState), (self.cutsSeries, self.cutsState)):
            series.setText(text)
            state.setText('Taken from the old GUI' if shown else 'Not taken: %s' % why if why else '')
        self.follow_map()

    # ---- taking and giving back

    def showEvent(self, ev):
        super().showEvent(ev)
        self.take_later()

    def series_changed(self):
        if self.isVisible():
            self.take_later()

    def hideEvent(self, ev):
        """Left (another tab, or the layout hidden): a movie playing on the borrowed Map pauses, as the old GUI
        pauses it when its Pilatus tab is left (MainWindow.pilTabShown); nothing else changes."""
        super().hideEvent(ev)
        try:
            old = self.old() if self.borrowed else None
            timer = getattr(old, 'pilMovieTimer', None)
            if timer is not None and timer.isActive():
                old.pilMoviePlay(False)
        except RuntimeError:              # the old window already gone
            pass

    def take_later(self, ms=0):
        """``try_take`` once, after the events in hand (a switch hides the old window after showing the layout; a
        new file puts its series on show after emptying it), or after ``ms``."""
        if not self._pending:
            self._pending = True
            QTimer.singleShot(ms, self.try_take)

    def old_busy(self):
        """True while the old window waits for a task or for its background GID patch (MainWindow.waitForTask,
        gidWaitForJob): its scans are not selected again under the job."""
        old = self.old()
        return bool(old is not None and (getattr(old, 'waitingForTask', 0) or getattr(old, 'gidWaiting', False)))

    def try_take(self):
        """Shown: the old window brought to the series on show and its pages taken, or the reason why not (and what
        was borrowed given back)."""
        self._pending = False
        if not self.isVisible():
            return
        if self.stuck:                    # a give back left something: tried again first
            self.give_back()
            if self.stuck:
                return
        why = self.why_not()
        if why:
            self.give_back()
            self.show_state(why)
            return
        if self.old_busy():               # once the wait ends (or at the next show)
            self.take_later(BUSY_MS)
            return
        if not self.borrowed:             # before bring_in, which may change it
            self.oldTab = self.old().ui.PlotWidget.currentWidget()
        self.bring_in()
        if self.take() is None:
            return                        # said by take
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
        line cut on the map and the links made; False when they are borrowed already, None when they could not be
        taken (said, and what was taken given back)."""
        if self.borrowed or self.bodies is None:
            return False
        old = self.old()
        parked = [w for w in map(self.named, PARKED) if w is not None]       # found before the pages leave the
        save = self.named('cutSaveWorkbookPushButton')                       # old window (findChild there then
        hide = [w for w in map(self.named, HIDDEN) if w is not None]         # finds nothing)
        self.borrows, self.links, self.hidden = [], [], []
        self.borrowed = True              # from here on give_back() puts back whatever is taken
        try:
            self._take(old, parked, save, hide)
        except Exception as e:            # noqa: BLE001 (said; the pages go back)
            log.exception('the classic GID pages could not be taken')
            self.give_back()
            self.show_state('The old GUI\'s pages could not be taken: %s' % e)
            return None
        self.borrowedOnce = True
        cut = getattr(old, 'cutData', None)
        if self.cutsMade is None or self.cutsMade[0] is not cut:
            self.cutsMade = (cut, None)   # the cuts there now: of scans unknown here, not offered
        for key in DOCKS:                  # a dock open in the old GUI comes along
            dock = (getattr(old, 'docks', None) or {}).get(key)
            if dock is not None and not dock.isHidden():
                self.dock_shown(key)
        self.subtab_changed()
        return True

    def _take(self, old, parked, save, hide):
        for body, host in zip(self.bodies, (self.mapHost, self.cutsHost)):
            b = Borrow(body)
            self.borrows.append(b)        # kept before the take: a failed one has nothing to give back
            b.take(host, 1)
        if self.parking is None:
            self.parking = QWidget(old)
            self.parking.setObjectName('gidClassicParking')
            self.parking.setVisible(False)
            QVBoxLayout(self.parking)
        for w in parked:
            b = Borrow(w)
            self.borrows.append(b)
            b.take(self.parking.layout())
        if save is not None:
            b = Borrow(save)
            self.borrows.append(b)
            b.take(self.cutsResult)
            self.saveText, self.saveTip = save.text(), save.toolTip()
            save.setText('Save result')
            save.setToolTip(SAVE_CUTS_TIP)
        for w in hide:
            self.hidden.append((w, hidden_state(w)))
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
        for sig, slot in ((old.cutsPageShown, self.show_cuts), (old.dockShown, self.dock_shown),
                          (old.gidMapDrawn, self.map_drawn), (old.notified, self.old_notified),
                          (ui.PlotWidget.currentChanged, self.old_tab_changed),
                          (ui.gidComboBox.activated, self.gid_menu_used),
                          (ui.pilCutDirComboBox.currentIndexChanged, self.follow_direction),
                          (ui.pilAxesComboBox.currentIndexChanged, self.follow_direction),
                          (ui.pilIntRangeLineEdit.textChanged, self.old_range_changed)):
            sig.connect(slot)
            self.links.append((sig, slot))

    def give_back(self):
        """Everything borrowed back where it was, as visible as it was, the band off the map, the old window's tab
        and the Form Factor dialog its own again; False when nothing is borrowed. Each step goes on when one before
        it fails (logged); a page that could not go back stays borrowed, for the next call."""
        if not self.borrowed:
            return False
        self.borrowed = False
        for step in (self._unlink, self.docks_back, self.drop_line_cut, self._export_item_back, self._hidden_back,
                     self.dialogs_back):
            try:
                step()
            except Exception:             # noqa: BLE001 (the pages go back all the same)
                log.exception('giving back the classic GID pages: %s failed', step.__name__)
        left = []
        for b in reversed(self.borrows):
            try:
                if b.widget.objectName() == 'cutSaveWorkbookPushButton' and self.saveText is not None:
                    b.widget.setText(self.saveText)
                    b.widget.setToolTip(self.saveTip or '')
                b.give_back()
            except Exception:             # noqa: BLE001 (the others go back all the same)
                log.exception('%s could not be given back', b.widget.objectName())
                left.append(b)
        self.borrows = left[::-1]
        self.borrowed = bool(left)
        self.stuck = [b.widget.objectName() or 'a widget' for b in self.borrows]
        if not left:
            self._tab_back()
        self.show_state()
        return True

    def _unlink(self):
        for sig, slot in self.links:
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.links = []

    def _export_item_back(self):
        if self.exportItem is not None:
            item, on, tip = self.exportItem
            self.exportItem = None
            item.setEnabled(on)
            item.setToolTip(tip)

    def _hidden_back(self):
        hidden, self.hidden = self.hidden, []
        for w, st in reversed(hidden):
            restore_hidden(w, st)

    def _tab_back(self):
        """The old window's tab as it was before the take (the classic page put Pilatus or Line/Area Cuts in front)."""
        tab, self.oldTab = self.oldTab, None
        old = self.old()
        if tab is not None and old is not None and not sip.isdeleted(tab) and old.ui.PlotWidget.indexOf(tab) >= 0:
            old.ui.PlotWidget.setCurrentWidget(tab)

    def old_notified(self, text, level):
        """A message of the old window (MainWindow.notify), hidden with it: said in the layout's Messages, a warning
        as a warning. Not one the layout itself sent there (ExperimentWindow.say_compress)."""
        if not getattr(self.window, 'toOld', False):
            warn = level in WARNINGS      # a warning as the layout says its own; an info line for INFO_MS
            self.window.say(text, warning=warn, timeout=0 if warn else INFO_MS)

    # ---- the docks and dialogs of the old pages

    def dock_shown(self, key):
        """An old dock the classic pages open (the worksheet, the cut-fit options) shown in the layout's right dock
        area, tabbed with the other one; given back to the old window's tab area with the pages."""
        old = self.old()
        dock = (getattr(old, 'docks', None) or {}).get(key)
        if not self.borrowed or key not in DOCKS or dock is None or key in self.docks:
            return
        host = getattr(old, 'paneHost', None) or old
        self.docks[key] = (dock, host.dockWidgetArea(dock), dock.isFloating(), host.tabifiedDockWidgets(dock))
        others = [d for d, *_r in self.docks.values() if d is not dock]
        self.window.addDockWidget(Qt.RightDockWidgetArea, dock)
        if others:
            self.window.tabifyDockWidget(others[0], dock)
        dock.show()
        dock.raise_()

    def docks_back(self):
        """The docks back in the old window's area they came from, as visible as they are now (one closed in the
        layout stays closed)."""
        old = self.old()
        host = getattr(old, 'paneHost', None) or old
        docks, self.docks = self.docks, {}
        for key, (dock, area, floating, tabbed) in list(docks.items()):
            try:
                state = hidden_state(dock)
                host.addDockWidget(area, dock)
                dock.setFloating(floating)
                near = [d for d in tabbed if host.dockWidgetArea(d) == area and d is not dock]
                if near:
                    host.tabifyDockWidget(near[0], dock)
                restore_hidden(dock, state)
            except RuntimeError:          # a dock already gone with its window
                pass

    def gid_menu_used(self, index):
        """The GID menu's Form Factor opens its dialog as a window of the hidden old window: made the layout's (so
        that it stays over the layout) and put over its centre; the old window's again at give back."""
        old = self.old()
        if old.ui.gidComboBox.itemText(index) != 'Form Factor':
            return
        d = getattr(old, 'uipdformfac', None)
        if d is None or not d.isVisible():
            return
        if d.parentWidget() is not self.window:
            self.dialogs.append((d, d.parentWidget(), d.windowFlags()))
            d.setParent(self.window, d.windowFlags())
            d.show()
        g = d.frameGeometry()
        g.moveCenter(self.window.frameGeometry().center())
        d.move(g.topLeft())
        d.raise_()
        d.activateWindow()

    def dialogs_back(self):
        """Each Form Factor dialog made the layout's the old window's again, as visible as it is."""
        dialogs, self.dialogs = self.dialogs, []
        for d, parent, flags in dialogs:
            if sip.isdeleted(d) or parent is None or sip.isdeleted(parent):
                continue
            shown = d.isVisible()
            d.setParent(parent, flags)
            d.setVisible(shown)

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
        """The old code put its cuts page in front (MainWindow.showCutsPage, after every cut it draws): the Cuts
        sub-tab, and cuts new since remembered with the scans selected (a redraw of the same cuts keeps theirs)."""
        old = self.old()
        cut = getattr(old, 'cutData', None)
        if self.cutsMade is None or self.cutsMade[0] is not cut:
            self.cutsMade = (cut, sorted(int(n) for n in (getattr(old, 'selectedScanNums', None) or [])))
        self.tabs.setCurrentWidget(self.cutsTab)

    def cuts_current(self):
        """True when the old window's cuts were drawn while borrowed and are of the scans it has selected (cuts made
        before the take are of scans unknown here)."""
        old = self.old()
        made = self.cutsMade
        return bool(old is not None and made is not None and made[0] is getattr(old, 'cutData', None)
                    and made[1] and made[1] == sorted(int(n) for n in (getattr(old, 'selectedScanNums', None) or [])))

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
        """The old range box changed (typed, or set by the old code): the band follows. A range wider than the map
        shows on the band as the part on the map, and the box keeps it as typed (the old cut takes the box's text).
        Not while the direction changes (the old code writes the new direction's range before the band's axis
        follows it)."""
        from views.linecut import parse_range
        lc = self.lineCut
        if lc is None or self._from_band or self.band_axis() is None or lc.cut.axis != self.band_axis():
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
        """The old map drawn again: the band clamped to it, or none for a pixel cut or a map not in Q; the Result
        box follows."""
        self.follow_direction()
        self.follow_map()

    def follow_map(self):
        """Save result on while the old map is the map of the old window's selection."""
        self.saveMapButton.setEnabled(bool(self.borrowed and self.map_current()))

    def map_scans(self):
        """The scans of the old window's GID map, as its Save to workbook names them (its ``gidLevels``)."""
        old = self.old()
        return sorted({int(n) for lv in (getattr(old, 'gidLevels', None) or []) for n in lv[1]})

    def map_current(self):
        """True when the old window holds a GID map made of the scans it has selected (a map is kept when the
        selection changes; it is then another series' map)."""
        old = self.old()
        if old is None or getattr(old, 'pilGIDData', None) is None:
            return False
        scans = self.map_scans()
        return bool(scans) and scans == sorted(int(n) for n in (getattr(old, 'selectedScanNums', None) or []))

    def save_map(self):
        """The old Save to workbook of the GID map."""
        self.old().saveGIDToWorkbook()

    # ---- File › Export… (the owner, 2026-12-23: write-outs go there)

    EXPORT_WHAT = 'the classic GID map and cuts'
    # #961 row 13: File › Export… says so once in Messages, where every other page's run has its provenance beside it
    NO_PROVENANCE = "no provenance is written beside its files, because this page's map is the old window's."

    def export_ticked(self):
        """File › Export… lists the classic write-outs ticked while this page is the page on show, else unticked (an
        export from another GID page writes none unasked; gui man's ruling)."""
        return tuple(self.window.cell_shown()) == ('gid', 'classic')

    def export_parts(self):
        """[(part, what)] of the classic write-outs the old window has now, for its SPEC file and the layout's, once
        this page has borrowed in the layout's life: the map's files (Export GID) and the map as on screen (Save
        image…) while it is the map of the selection, the cuts (the cuts' Export) while they were drawn here of the
        scans selected (cuts_current; the old code checks a frame's cuts against the frames), a map's cut while the
        map is current too."""
        from mainwindow import same_file
        old = self.old()
        if old is None or not self.borrowedOnce or not same_file(getattr(old, 'specFileName', None),
                                                                 getattr(self.window, 'spec_path', None)):
            return []
        out = []
        current = self.map_current()
        if current and not old.gidExportProblem():
            out.append(('map', 'the classic GID map'))
            if old.pilGidShown():
                out.append(('image', 'the classic GID map as an image'))
        if not old.cutExportProblem() and self.cuts_current() and (isinstance(old.cutData, dict) or current):
            out.append(('cuts', 'the classic cuts'))
        return out

    def has_export(self):
        return bool(self.export_parts())

    def export_what(self):
        return self.EXPORT_WHAT

    def export_series(self):
        """The map's own scans while it is offered (the map of the selection), else the scans selected."""
        old = self.old()
        scans = (self.map_scans() if self.map_current() else
                 sorted(int(n) for n in (getattr(old, 'selectedScanNums', None) or [])))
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
        if part == 'cuts':                # the frames' cuts (no map shown): the stem, each frame's labels, '_cut.txt'
            frames = getattr(old, 'pilGIDshow', 0) == 0 and getattr(old, 'pilGISAXSshow', 0) == 0
            return old.saveCutDataTo(stem + ('_classic_' if frames else '_classic_cut.txt'))
        if part == 'image':
            from views import gid_result
            path = stem + '_classic_map.png'
            gid_result.save_image(old.pilGid.state(), path, dpi=old.PIL_SAVE_DPI)
            return [path]
        raise ValueError('no classic write-out %r' % (part,))
