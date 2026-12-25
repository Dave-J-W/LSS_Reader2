"""The old window's sequential scan list, shared by both windows (the owner, 2026-12-23, on the Experiment layout's
Data dock: "Scan selector should be the old GUI style, with the new gui as an option checkbox nearby - but it is
confusing which is why the old sequential one is preferred for now").

Moved out of ``mainwindow.MainWindow`` so that the Experiment layout shows the same list, not a rewrite of it:

- ``SERIES_TINT``: the faint tint of each scan row by the kind of its series.
- ``scan_where(series)``: scan -> (series, role, kind), the old ``updateSeries`` loop.
- ``row_tip(num, where)``: a row's tooltip, its series and role.
- ``widen_to_series(now, before, ctrl, series)``: the scans "Whole series" adds to a selection (#712's rules).
- ``ScanListPanel``: the list (one row per scan, file order, the SPEC scan line as its text, extended selection)
  with its "Whole series" tick (the preference ``select_whole_series``, which the old window keeps too). A selection
  the user makes is sent as ``chosen(scans)`` once it settles (a short wait, so a shift-click or a held arrow key
  sends one choice); ``show_selection(scans)`` selects scans without sending anything.
"""
from PyQt5.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor
from PyQt5.QtWidgets import QAbstractItemView, QCheckBox, QHBoxLayout, QListWidget, QVBoxLayout, QWidget

from views import addendumtip
from views.listitems import SCAN_ROLE        # a row's scan number, as in the old window's list
WHOLE_SERIES_PREF = 'select_whole_series'
SETTLE_MS = 250                              # a selection is sent this long after the user's last change

SERIES_TINT = {'reflectivity': (70, 130, 220), 'gid': (60, 170, 90), 'xfntr': (230, 140, 40),
               'energy': (150, 90, 200), 'burn': (220, 70, 70), 'gisaxs': (40, 170, 170),
               'direct_beam': (120, 120, 120), 'alignment': (150, 150, 150)}


def scan_where(series):
    """Every scan of ``series`` (``lss_core.series.Series``, those with data scans) -> (series, its role, its kind):
    a data scan "scan i of n" with the series' kind; an aux scan its role ("sh scan (alignment)" for an sh scan)
    with ``lss_core.series.aux_kind``. The first series to name a scan keeps it."""
    from lss_core import series as seriesmod
    where = {}
    for s in series:
        for i, n in sorted(s.scans.items()):
            where.setdefault(n, (s, 'scan %d of %s' % (i, '?' if s.n is None else s.n), s.kind))
        for n, r in s.aux:
            where.setdefault(n, (s, 'sh scan (alignment)' if r == 'sh' else r, seriesmod.aux_kind(r, s.kind)))
    return where


def row_tip(num, where):
    """The tooltip of scan ``num``'s row: its series, its role in it, and the series' status."""
    if num not in where:
        return 'Scan %d: not part of a series' % num
    s, pos, _kind = where[num]
    return '%s series %s: %s%s; %s' % (s.kind, s.id, pos, ' (guessed)' if s.inferred else '',
                                       s.status.replace('_', ' '))


def widen_to_series(now, before, ctrl, series):
    """The scans "Whole series" adds to the selection ``now`` (a set of scan numbers; ``before``: the selection
    before the user's action). With Ctrl only the scans just added bring their series; without it, a click or key
    chooses afresh, so every selected scan brings the data scans of its series (#712). Scans removed with Ctrl stay
    removed: only scans not selected are returned."""
    added = (now - before) if ctrl else now
    extra = set()
    for s in series:
        members = set(s.data_scans)
        if added & members:
            extra |= members
    return extra - now


def scan_number(line):
    """The scan number of a SPEC scan line ("#S 12  ascan ..."), or None."""
    try:
        return int(line.split()[1])
    except (IndexError, ValueError):
        return None


class ScanListPanel(QWidget):
    """The old window's scan list with its "Whole series" tick, for the Experiment layout's Data dock."""

    chosen = pyqtSignal(list)                # the scans the user selected, sorted, once the selection settles

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('expScanListPanel')
        self.series = []
        self.before = set()
        self.userAction = False
        self.userCtrl = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.whole = QCheckBox('Whole series')
        self.whole.setObjectName('expWholeSeriesCheckBox')
        self.whole.setChecked(self._whole_pref())
        addendumtip.tip(self.whole, 'Clicking a scan of a series selects all the data scans of that series.',
                        'main.whole-series')
        self.whole.toggled.connect(self._keep_whole)
        row.addWidget(self.whole)
        row.addStretch(1)
        v.addLayout(row)
        self.list = QListWidget()
        self.list.setObjectName('expScanListWidget')
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        addendumtip.tip(self.list, 'The scans of the SPEC file in file order, as in the old GUI; select scans to put '
                                   'them on show on their experiment\'s page.', 'exp.session.scan-list')
        self.list.viewport().installEventFilter(self)
        self.list.installEventFilter(self)
        self.list.itemSelectionChanged.connect(self._selection_changed)
        v.addWidget(self.list, 1)
        self.settle = QTimer(self)
        self.settle.setSingleShot(True)
        self.settle.setInterval(SETTLE_MS)
        self.settle.timeout.connect(self._send)

    # ---- filling ----

    def fill(self, scan_lines, series):
        """The rows: ``scan_lines`` (scan number -> SPEC scan line, in file order) and the file's ``series`` (those
        with data scans) for each row's tooltip and tint and for "Whole series"."""
        self.series = [s for s in series if s.data_scans]
        where = scan_where(self.series)
        self.list.blockSignals(True)
        self.list.clear()
        for num, line in scan_lines:
            self.list.addItem(line)
            item = self.list.item(self.list.count() - 1)
            item.setData(SCAN_ROLE, int(num))
            item.setToolTip(row_tip(int(num), where))
            if int(num) in where:
                c = SERIES_TINT.get(where[int(num)][2])
                if c:
                    item.setBackground(QBrush(QColor(c[0], c[1], c[2], 40)))
        self.list.blockSignals(False)
        self.before = set()

    def selected_scans(self):
        return sorted(int(it.data(SCAN_ROLE)) for it in self.list.selectedItems())

    def show_selection(self, scans):
        """Select ``scans`` (what another selector put on show) without sending ``chosen``."""
        want = set(int(n) for n in scans)
        self.list.blockSignals(True)
        first = None
        for row in range(self.list.count()):
            item = self.list.item(row)
            on = int(item.data(SCAN_ROLE)) in want
            item.setSelected(on)
            if on and first is None:
                first = item
        self.list.blockSignals(False)
        if first is not None:
            self.list.scrollToItem(first)
        self.before = want

    # ---- the user's selection (the old window's eventFilter, endSeriesUserAction and expandToSeries) ----

    def eventFilter(self, obj, event):
        """A mouse press or release or a key press in the list is the user's own selection: only then is it widened
        to whole series. #712: the release counts too, since a plain click on a scan already selected changes the
        selection only when the button is released."""
        if obj in (self.list, self.list.viewport()) and event.type() in (
                QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.KeyPress):
            self.userAction = True
            self.userCtrl = bool(event.modifiers() & Qt.ControlModifier)
            QTimer.singleShot(0, self._end_user_action)
        return super().eventFilter(obj, event)

    def _end_user_action(self):
        self.userAction = False
        try:
            self.before = set(self.selected_scans())
        except RuntimeError:                  # the list is gone (the window closed)
            pass

    def _selection_changed(self):
        now = set(self.selected_scans())
        before, self.before = self.before, now
        if self.whole.isChecked() and self.userAction:
            extra = widen_to_series(now, before, self.userCtrl, self.series)
            if extra:
                self.list.blockSignals(True)
                for row in range(self.list.count()):
                    item = self.list.item(row)
                    if int(item.data(SCAN_ROLE)) in extra:
                        item.setSelected(True)
                self.list.blockSignals(False)
                self.before = now | extra
        self.settle.start()

    def _send(self):
        scans = self.selected_scans()
        if scans:
            self.chosen.emit(scans)

    # ---- the "Whole series" preference, shared with the old window ----

    @staticmethod
    def _whole_pref():
        from lss_core import preferences
        return bool(preferences.load().get(WHOLE_SERIES_PREF, True))

    def _keep_whole(self, on):
        from lss_core import preferences
        prefs = preferences.load()
        prefs[WHOLE_SERIES_PREF] = bool(on)
        preferences.save(prefs)
        # the window (and, for the Experiment layout opened from the old window, that window: its oldWindow) saves
        # its whole dict at its next change: its prefs take the tick too, or that save would drop it
        top = self.window()
        for w in (top, getattr(top, 'oldWindow', None) if top is not None else None):
            if isinstance(getattr(w, 'prefs', None), dict):
                w.prefs[WHOLE_SERIES_PREF] = bool(on)
