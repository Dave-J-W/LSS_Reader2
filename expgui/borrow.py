"""Borrowing a live widget from the old window into the Experiment layout, and giving it back (#884).

The owner, 2026-12-23: the layout hosts the old window's functions "moved in rather than rewritten". GID › Map & cuts
(classic) shows the old window's own Pilatus and Line/Area Cuts pages: the old methods keep driving those widgets,
which only change places while the layout is on show (``expgui/gidclassic.py``).

- ``Borrow(widget).take(into)``: a placeholder goes into the widget's place (``QLayout.replaceWidget``: box, grid and
  form layouts; the old window's flow rows, ``flowrow.FlowLayout``, by their item list), and the widget is added to
  the layout ``into``; ``give_back()`` puts it back in the same layout, at the same place, as visible as it was. A
  second take, or a second give back, does nothing.
- ``wrap_page(page, name)``: a page's contents as one container, so that a tab page is borrowed whole.
- ``hidden_state`` / ``restore_hidden``: a widget's own hidden state, as Qt keeps it (hidden or not, and whether by a
  call or only because it was never shown), so that a widget given back looks exactly as before.
"""
from PyQt5 import sip
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QVBoxLayout, QWidget, QWidgetItem


def hidden_state(w):
    """(hidden, explicit): whether ``w`` is hidden, and whether a show or hide call set that (False: only never shown,
    or hidden by a change of parent, so it shows with its parent)."""
    return bool(w.isHidden()), bool(w.testAttribute(Qt.WA_WState_ExplicitShowHide))


def restore_hidden(w, state):
    """Put ``w``'s own hidden state (``hidden_state``) back."""
    hidden, explicit = state
    if bool(w.isHidden()) != hidden:
        w.setVisible(not hidden)
    w.setAttribute(Qt.WA_WState_ExplicitShowHide, explicit)


def holding_layout(widget):
    """The layout that holds ``widget`` (its parent's, or one nested in it), or None."""
    parent = widget.parentWidget()

    def walk(lay):
        if lay is None:
            return None
        if lay.indexOf(widget) >= 0:
            return lay
        for k in range(lay.count()):
            found = walk(lay.itemAt(k).layout())
            if found is not None:
                return found
        return None
    return walk(parent.layout()) if parent is not None else None


def replace_in(lay, old, new):
    """``old`` replaced by ``new`` in the layout ``lay``, at its place; False when ``lay`` does not hold ``old``.
    Qt's replaceWidget does box, grid and form layouts; a Python layout keeping its items in ``_items`` (the old
    window's flow rows) is done here."""
    if lay.replaceWidget(old, new, Qt.FindDirectChildrenOnly) is not None:
        return True
    items = getattr(lay, '_items', None)
    k = lay.indexOf(old)
    if items is None or k < 0:
        return False
    lay.addChildWidget(new)                 # reparented to the layout's widget, as addWidget does
    items[k] = QWidgetItem(new)
    lay.invalidate()
    return True


def wrap_page(page, name):
    """The page's contents in one container (objectName ``name``), made once: the page's layout moves to the
    container (QWidget.setLayout takes a layout from its widget, its widgets with it) and the page gets a margin-less
    box holding the container alone, so the page looks as before (the margins and spacing are the layout's own). The
    widgets keep their hidden state. Returns the container."""
    body = getattr(page, 'borrowBody', None)
    if body is not None:
        return body
    lay = page.layout()
    widgets = []

    def collect(layout):
        for k in range(layout.count()):
            it = layout.itemAt(k)
            if it.widget() is not None:
                widgets.append(it.widget())
            elif it.layout() is not None:
                collect(it.layout())
    if lay is not None:
        collect(lay)
    states = [(w, hidden_state(w)) for w in widgets]
    body = QWidget(page)
    body.setObjectName(name)
    if lay is not None:
        body.setLayout(lay)
    box = QVBoxLayout(page)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(0)
    box.addWidget(body)
    body.setVisible(True)
    body.setAttribute(Qt.WA_WState_ExplicitShowHide, False)    # shown with its page, as the widgets were
    for w, st in states:
        restore_hidden(w, st)
    page.borrowBody = body
    return body


class Borrow:
    """One widget borrowed out of its layout: ``take(into, *args)`` adds it to the layout ``into`` (``args``: what
    ``into.addWidget`` takes besides it) with a hidden placeholder in its place; ``give_back()`` returns it there.

    Given back, the widget has its own hidden state again, and so does every widget inside it that was never shown
    before the take and only got shown with the layout (the hidden state a call set is the old code's, and stays)."""

    def __init__(self, widget):
        self.widget = widget
        self.placeholder = None
        self.state = None
        self.inner = {}

    @property
    def taken(self):
        return self.placeholder is not None

    def take(self, into, *args):
        """Borrow the widget into the layout ``into``; False (and nothing done) when it is borrowed already."""
        if self.taken:
            return False
        w = self.widget
        lay = holding_layout(w)
        if lay is None:
            raise ValueError('%s is in no layout' % (w.objectName() or w))
        self.state = hidden_state(w)
        self.inner = {c: hidden_state(c) for c in w.findChildren(QWidget)}
        ph = QWidget()
        ph.setObjectName((w.objectName() or 'borrowed') + 'Placeholder')
        ph.setProperty('borrowedFrom', True)
        if not replace_in(lay, w, ph):
            ph.deleteLater()
            raise ValueError('%s could not be taken from its layout' % (w.objectName() or w))
        ph.setVisible(False)
        self.placeholder = ph
        into.addWidget(w, *args)
        if not self.state[0]:
            w.setVisible(True)
        return True

    def give_back(self):
        """The widget back in its place, as visible as before the take; False when it is not borrowed. One that
        fails (ValueError) stays borrowed, so that a later call may give it back."""
        if not self.taken:
            return False
        w, ph = self.widget, self.placeholder
        lay = holding_layout(ph)
        if lay is None or not replace_in(lay, ph, w):     # not expected: the place is the old window's own
            raise ValueError('the place of %s is gone' % (w.objectName() or w))
        self.placeholder = None
        ph.setParent(None)
        ph.deleteLater()
        restore_hidden(w, self.state)
        for c, (hidden, explicit) in self.inner.items():
            if sip.isdeleted(c) or not hidden or explicit:
                continue
            if not c.isHidden() and not c.testAttribute(Qt.WA_WState_ExplicitShowHide):   # shown with the layout
                c.setVisible(False)
                c.setAttribute(Qt.WA_WState_ExplicitShowHide, False)
        self.inner = {}
        return True
