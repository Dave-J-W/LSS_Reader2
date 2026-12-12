"""Rows of controls that wrap onto more lines when the window is narrow (#587).

The main window's widest rows of controls (the Pilatus tab's tool row, the Reflectivity tab's export and display
row, the Plot tab's buttons) made the window at least 3180 px wide at 175 % scaling: wider than the owner's
portrait monitor (2160 px), so part of the window was always off screen. ``wrap_row`` moves a row's controls into a
``FlowLayout``: on a wide window the row is one line as before; on a narrow one it continues on the next line. A
label stays with the field it names (a label or a check box and the inputs after it move as one group).
"""
from PyQt5.QtCore import QPoint, QRect, QSize, Qt
from PyQt5.QtWidgets import (QAbstractSlider, QAbstractSpinBox, QBoxLayout, QCheckBox, QComboBox, QGridLayout,
                             QHBoxLayout, QLabel, QLayout, QLineEdit, QSizePolicy, QToolButton, QWidget)

INPUTS = (QLineEdit, QComboBox, QAbstractSpinBox, QAbstractSlider, QToolButton)


class FlowLayout(QLayout):
    """Items left to right, a new line when the next one does not fit (Qt's flow layout example)."""

    def __init__(self, parent=None, hspacing=6, vspacing=4):
        super().__init__(parent)
        self._items = []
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

    def sizeHint(self):
        """One line: the width of every item side by side (what the row asked for before)."""
        m = self.contentsMargins()
        shown = [it for it in self._items if not it.isEmpty()]
        w = sum(it.sizeHint().width() for it in shown) + self.hspacing * max(len(shown) - 1, 0)
        h = max((it.sizeHint().height() for it in shown), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self):
        """The widest single item: the row can wrap down to it."""
        m = self.contentsMargins()
        size = QSize()
        for it in self._items:
            if not it.isEmpty():
                size = size.expandedTo(it.minimumSize())
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _place(self, rect, move):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line = r.x(), r.y(), 0
        for it in self._items:
            if it.isEmpty():
                continue
            hint = it.sizeHint()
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
    line under a fixed policy), so the row says its height in its size hint and asks again when its width
    changes."""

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
        return lay.heightForWidth(width) if width > 0 else lay.sizeHint().height()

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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._lines_height(self.width()) != self._height:
            self.updateGeometry()            # one more line, or one fewer: the parent lays out again


def _groups(widgets):
    """The row's widgets in groups that move together: a label or a check box with the inputs right after it. A
    drop-down after another input is an action of its own (the GID drop-down after HSlits' field), not the label's."""
    out = []
    for w in widgets:
        if (out and isinstance(w, INPUTS) and isinstance(out[-1][0], (QLabel, QCheckBox))
                and not (isinstance(w, QComboBox) and len(out[-1]) > 1)):
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _find(parent, row):
    for k in range(parent.count()):
        if parent.itemAt(k).layout() is row:
            return k
    return -1


def wrap_row(row, name):
    """Move the controls of the QHBoxLayout ``row`` into a wrapping row (a QWidget named ``name`` with a FlowLayout),
    put where ``row`` was in its parent layout. Spacers are dropped (the flow keeps its own spacing). Returns the
    new widget."""
    parent = row.parent()
    if not isinstance(parent, (QGridLayout, QBoxLayout)):
        raise TypeError('%s: its parent is not a grid or box layout' % name)
    at = _find(parent, row)
    if at < 0:
        raise ValueError('%s: not found in its parent layout' % name)
    widgets = []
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
    host = FlowRow(name)
    flow = FlowLayout(host)
    for group in _groups(widgets):
        if len(group) == 1:
            flow.addWidget(group[0])
            continue
        box = QWidget(host)
        box.setObjectName(name + '_' + (group[0].objectName() or 'group'))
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
