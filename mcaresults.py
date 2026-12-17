"""The MCA tab's result rows with column headers (owner, 2026-12-08: "Add some column headers to the results pane so
we can make sense of the list of numbers there", and "Make it so clicking the results in the rightmost pane brings up
the fit like the click-wheel does").

``ResultsList`` takes the place of the .ui file's QListWidget ``mcaDataListWidget`` (``ResultsList.replace``) and keeps
the calls the window makes of it: ``addItem(text)`` with the row as tab-separated text, ``item(i).text()`` (the text
as added), ``count``, ``row``, ``takeItem``, ``clear``, ``selectedItems``, and an item's ``setForeground`` and
``setToolTip``. Each row's text is split into named columns: the x value, I and dI, then the cells the window labels
itself (``dI_width v``, ``XeRay I<tab>dI``, ``PyMca I<tab>dI``), shown under their own headers with the label taken
off. The headers are the union of the rows' columns, in a fixed order, so a row without one (a 95 % interval in
place of a number, #366) leaves that cell empty. ``rowClicked(row)`` is emitted when a row is clicked.
"""
from PyQt5.QtCore import pyqtSignal, QTimer
from PyQt5.QtWidgets import QTreeWidget, QTreeWidgetItem, QAbstractItemView, QLayout


ORDER = ['x', 'I', 'dI', 'dI width', 'XeRay I', 'XeRay dI', 'PyMca I', 'PyMca dI', 'note']
X_NAMES = {'Frame': 'Frame', 'Qz': 'Qz (Å⁻¹)', 'Energy': 'Energy (keV)'}
TIPS = {
    'x': 'What the integral is plotted against: the X-axis choice (Frame, Qz or the beam energy)',
    'I': "The line's integral: the reader's fit (Fit lines) or the window's sum (Sum All).",
    'dI': "I's error (one sigma): Poisson counting, through the normalisation",
    'dI width': "The error from the uncertainty of the sum's line width, per spectrum (#420), kept apart from dI "
                "and not in it",
    'XeRay I': "XeRay's integral, beside the reader's fit (F110)",
    'XeRay dI': "XeRay's error: sqrt(counts in the window), too small where the background is large",
    'PyMca I': "PyMca's integral, beside the reader's fit (Fit lines options)",
    'PyMca dI': "PyMca's error",
    'note': 'What the row says beside its numbers',
}
KEYS = {'I': 'mca.results-intensity'}     # the headings whose why is in the manual's Addendum (rule 9, #719)


def split_row(text):
    """The cells of one row's tab-separated ``text``, by column name (``ORDER``)."""
    cells = str(text).split('\t')
    out = {'x': cells[0]}
    plain = []
    i = 1
    while i < len(cells):
        c = cells[i]
        if c.startswith('dI_width '):
            out['dI width'] = c[len('dI_width '):]
        elif c.startswith('XeRay ') or c.startswith('PyMca '):
            name = c[:5]
            out[name + ' I'] = c[6:]
            if i + 1 < len(cells):
                out[name + ' dI'] = cells[i + 1]
                i += 1
        else:
            plain.append(c)
        i += 1
    for name, c in zip(('I', 'dI', 'note'), plain):
        out[name] = c
    if len(plain) > 3:
        out['note'] = '  '.join(plain[2:])
    return out


class ResultItem(QTreeWidgetItem):
    """One result row; ``text()`` with no column is the row's text as added (as a QListWidgetItem's)."""

    def __init__(self, text):
        super().__init__()
        self.rowText = str(text)
        self.cells = split_row(text)

    def text(self, column=None):
        return self.rowText if column is None else super().text(column)

    def setForeground(self, *args):
        if len(args) == 1:
            for c in range(max(self.columnCount(), len(ORDER))):
                super().setForeground(c, args[0])
        else:
            super().setForeground(*args)

    def setToolTip(self, *args):
        if len(args) == 1:
            self.tip = args[0]
            for c in range(max(self.columnCount(), len(ORDER))):
                super().setToolTip(c, args[0])
        else:
            super().setToolTip(*args)

    def toolTip(self, column=None):
        return super().toolTip(0 if column is None else column)


class ResultsList(QTreeWidget):
    """The result rows under column headers; see the module's docstring."""

    rowClicked = pyqtSignal(int)

    def __init__(self, parent=None, x_name=None):
        super().__init__(parent)
        self.x_name = x_name or (lambda: 'Frame')
        self.columns = []
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAllColumnsShowFocus(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.header().setStretchLastSection(False)
        self._sizer = QTimer(self)                 # the columns sized to their contents once the rows are in
        self._sizer.setSingleShot(True)
        self._sizer.setInterval(0)
        self._sizer.timeout.connect(self.sizeColumns)
        self.itemClicked.connect(lambda item, _c: self.rowClicked.emit(self.indexOfTopLevelItem(item)))
        self._headers()

    @classmethod
    def replace(cls, old, x_name=None):
        """A ResultsList in ``old``'s place in its layout, with its name, tooltip, size policy and selection mode."""
        new = cls(old.parentWidget(), x_name=x_name)
        new.setObjectName(old.objectName())
        new.setToolTip(old.toolTip())
        new.setSizePolicy(old.sizePolicy())
        new.setMinimumSize(old.minimumSize())
        new.setSelectionMode(old.selectionMode() if old.selectionMode() != QAbstractItemView.SingleSelection
                             else QAbstractItemView.ExtendedSelection)

        def find(lay):
            for i in range(lay.count()):
                it = lay.itemAt(i)
                if it.widget() is old:
                    return lay
                if isinstance(it.layout(), QLayout):
                    hit = find(it.layout())
                    if hit is not None:
                        return hit
            return None
        lay = old.parentWidget().layout()
        lay = find(lay) if lay is not None else None
        if lay is not None:
            lay.replaceWidget(old, new)
        old.hide()
        old.setParent(None)
        old.deleteLater()
        return new

    # ---- QListWidget's calls, as the window makes them
    def addItem(self, text):
        item = ResultItem(text)
        self.addTopLevelItem(item)
        if any(k not in self.columns for k in item.cells):
            self._headers()
        else:
            self._fill(item)
        self._sizer.start()

    def item(self, i):
        return self.topLevelItem(i)

    def count(self):
        return self.topLevelItemCount()

    def row(self, item):
        return self.indexOfTopLevelItem(item)

    def takeItem(self, i):
        return self.takeTopLevelItem(i)

    def clear(self):
        super().clear()
        self._headers()

    # ---- the columns
    def _headers(self):
        """The columns of every row on show, in ORDER (x, I and dI always), and the rows refilled under them."""
        have = set(['x', 'I', 'dI'])
        for i in range(self.topLevelItemCount()):
            have.update(self.topLevelItem(i).cells)
        self.columns = [k for k in ORDER if k in have]
        self.setColumnCount(len(self.columns))
        x = str(self.x_name() or 'Frame')
        self.setHeaderLabels([X_NAMES.get(x, x) if k == 'x' else k for k in self.columns])
        h = self.headerItem()
        from views import addendumtip
        for c, k in enumerate(self.columns):
            h.setToolTip(c, addendumtip.text(TIPS[k], KEYS[k]) if k in KEYS else TIPS.get(k, ''))
        for i in range(self.topLevelItemCount()):
            self._fill(self.topLevelItem(i))
        self._sizer.start()

    def sizeColumns(self):
        for c in range(len(self.columns)):
            self.resizeColumnToContents(c)

    def _fill(self, item):
        for c, k in enumerate(self.columns):
            QTreeWidgetItem.setText(item, c, item.cells.get(k, ''))
        tip = getattr(item, 'tip', None)
        if tip is not None:
            item.setToolTip(tip)
