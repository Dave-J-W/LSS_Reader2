"""F1 over a control opens its Addendum entry (the spec of 2026-12-14): the widget under the mouse first, else the one
that has the key press; the nearest parent with an entry; with none, the Addendum at its top."""
from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import QApplication


def key_for(w):
    while w is not None:
        k = w.property('addendum') if hasattr(w, 'property') else None
        if k:
            return str(k)
        w = w.parentWidget() if hasattr(w, 'parentWidget') else None
    return None


class _F1(QObject):
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_F1 and ev.modifiers() == Qt.NoModifier:
            from views import addendumwindow
            hovered = QApplication.widgetAt(QCursor.pos())
            addendumwindow.open_addendum(key_for(hovered) or key_for(obj if hasattr(obj, 'parentWidget') else None))
            return True
        return False


def install(app):
    f = getattr(app, '_addendumF1', None)
    if f is None:
        f = _F1(app)
        app.installEventFilter(f)
        app._addendumF1 = f
    return f


def uninstall(app):
    """Take the filter off again (tests; a second install makes a new one)."""
    f = getattr(app, '_addendumF1', None)
    if f is not None:
        app.removeEventFilter(f)
        app._addendumF1 = None
    return f
