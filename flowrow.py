"""Rows of controls that wrap onto more lines when the window is narrow (#587).

The main window's widest rows of controls (the Pilatus tab's tool row, the Reflectivity tab's export and display
row, the Plot tab's buttons) made the window at least 3180 px wide at 175 % scaling: wider than the owner's
portrait monitor (2160 px), so part of the window was always off screen. ``wrap_row`` moves a row's controls into a
``FlowLayout``: on a wide window the row is one line as before; on a narrow one it continues on the next line. A
label stays with the field it names (a label or a check box and the inputs after it move as one group), and
controls named together stay on one line.
"""
from PyQt5.QtCore import QPoint, QRect, QSize, Qt
from PyQt5.QtWidgets import (QAbstractSlider, QAbstractSpinBox, QBoxLayout, QCheckBox, QComboBox, QGridLayout,
                             QHBoxLayout, QLabel, QLayout, QLineEdit, QSizePolicy, QToolButton, QWidget)

INPUTS = (QLineEdit, QComboBox, QAbstractSpinBox, QAbstractSlider, QToolButton)


class FlowLayout(QLayout):
    """Items left to right, a new line when the next one does not fit (Qt's flow layout example)."""

    SPACER_GAP = 18             # px more where the row had a spacer (it set the row's groups apart)

    def __init__(self, parent=None, hspacing=6, vspacing=4):
        super().__init__(parent)
        self._items = []
        self.spaced = set()     # indices of the items after one of the row's spacers: a wider gap, none at a line's start
        self.hspacing, self.vspacing = hspacing, vspacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, move=True)

    def _gap(self, k):
        return self.hspacing + (self.SPACER_GAP if k in self.spaced else 0)

    def sizeHint(self):
        """One line: the width of every item side by side (what the row asked for before)."""
        m = self.contentsMargins()
        shown = [(k, it) for k, it in enumerate(self._items) if not it.isEmpty()]
        w = sum(it.sizeHint().width() for _, it in shown) + sum(self._gap(k) for k, _ in shown[1:])
        h = max((it.sizeHint().height() for _, it in shown), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self):
        """The widest single item at its size hint (items are placed at it): the row can wrap down to it."""
        m = self.contentsMargins()
        size = QSize()
        for it in self._items:
            if not it.isEmpty():
                size = size.expandedTo(it.sizeHint())
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _place(self, rect, move):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line = r.x(), r.y(), 0
        for k, it in enumerate(self._items):
            if it.isEmpty():
                continue
            hint = it.sizeHint()
            if x > r.x():
                x += self._gap(k) - self.hspacing
            if x > r.x() and x + hint.width() > r.right() + 1:
                x, y, line = r.x(), y + line + self.vspacing, 0
            if move:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.hspacing
            line = max(line, hint.height())
        return y + line - rect.y() + m.bottom()


class FlowRow(QWidget):
    """The host of a wrapping row. Its height is fixed at what its lines need at its present width: a grid layout
    does not give a cell its height-for-width (it gave the Pilatus row 650 px of spare height, or clipped it to one
    line under a fixed policy), so the row says its height in its size hint and asks again when its width changes.
    A row not on show (its tab hidden) says one line: its width is stale until its tab is shown (640 px at first),
    and a tab widget's least height is its tallest page's, hidden ones included."""

    def __init__(self, name):
        super().__init__()
        self.setObjectName(name)
        self._height = None
        pol = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        pol.setHeightForWidth(True)
        self.setSizePolicy(pol)

    def _lines_height(self, width):
        lay = self.layout()
        if lay is None:
            return 0
        if width <= 0 or not self.isVisible():
            return lay.sizeHint().height()
        return lay.heightForWidth(width)

    def sizeHint(self):
        lay = self.layout()
        if lay is None:
            return super().sizeHint()
        self._height = self._lines_height(self.width())
        return QSize(lay.sizeHint().width(), self._height)

    def minimumSizeHint(self):
        lay = self.layout()
        if lay is None:
            return super().minimumSizeHint()
        return QSize(lay.minimumSize().width(), self._lines_height(self.width()))

    def _ask_again(self):
        if self._lines_height(self.width()) != self._height:
            self.updateGeometry()            # one more line, or one fewer: the parent lays out again

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._ask_again()

    def showEvent(self, event):
        super().showEvent(event)
        self._ask_again()                    # its tab shown at an unchanged size: it said one line while hidden


def _groups(widgets, together=()):
    """The row's widgets in groups that move together: a label or a check box with the inputs right after it (a
    drop-down after another input is an action of its own: the GID drop-down after HSlits' field, not the label's),
    and neighbours named together in one of ``together`` (tuples of object names: GID Patch beside its worksheet)."""
    out = []
    for w in widgets:
        tied = bool(out) and any(w.objectName() in t and out[-1][-1].objectName() in t for t in together)
        labelled = (bool(out) and isinstance(w, INPUTS) and isinstance(out[-1][0], (QLabel, QCheckBox))
                    and not (isinstance(w, QComboBox) and len(out[-1]) > 1))
        if tied or labelled:
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _find(parent, row):
    for k in range(parent.count()):
        if parent.itemAt(k).layout() is row:
            return k
    return -1


def wrap_row(row, name, together=()):
    """Move the controls of the QHBoxLayout ``row`` into a wrapping row (a FlowRow named ``name``), put where ``row``
    was in its parent layout. A spacer becomes a wider gap (FlowLayout.SPACER_GAP) before the next group, none at a
    line's start. ``together``: tuples of object names kept on one line (_groups). Returns the new widget."""
    parent = row.parent()
    if not isinstance(parent, (QGridLayout, QBoxLayout)):
        raise TypeError('%s: its parent is not a grid or box layout' % name)
    at = _find(parent, row)
    if at < 0:
        raise ValueError('%s: not found in its parent layout' % name)
    widgets, gap_after = [], set()
    while row.count():
        it = row.takeAt(0)
        if it.widget() is not None:
            widgets.append(it.widget())
        elif it.layout() is not None:          # a nested row: its widgets, in order
            inner = it.layout()
            while inner.count():
                sub = inner.takeAt(0)
                if sub.widget() is not None:
                    widgets.append(sub.widget())
        elif it.spacerItem() is not None and widgets:
            gap_after.add(id(widgets[-1]))
    host = FlowRow(name)
    flow = FlowLayout(host)
    previous = None
    for group in _groups(widgets, together):
        if previous is not None and id(previous) in gap_after:
            flow.spaced.add(flow.count())
        previous = group[-1]
        if len(group) == 1:
            flow.addWidget(group[0])
            continue
        box = QWidget(host)
        box.setObjectName(name + '_' + (group[0].objectName() or 'row') + 'Group')
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        for w in group:
            lay.addWidget(w)
        flow.addWidget(box)
    if isinstance(parent, QGridLayout):
        r, c, rs, cs = parent.getItemPosition(at)
        parent.takeAt(at)
        parent.addWidget(host, r, c, rs, cs)
    else:
        parent.takeAt(at)
        parent.insertWidget(at, host)
    row.setParent(None)
    lay = parent                                # the layouts above keep their old least size until told; a tab not
    while isinstance(lay, QLayout):             # on show does not ask again by itself, so every widget up to the
        lay.invalidate()                        # window is told
        lay = lay.parent()
    w = host.parentWidget()
    while w is not None:
        if w.layout() is not None:
            w.layout().invalidate()
        w.updateGeometry()
        w = w.parentWidget()
    return host
