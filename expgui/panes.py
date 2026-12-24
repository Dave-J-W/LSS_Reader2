"""The Experiment layout's panes: Script, Messages and Errors in one dock across the window's bottom (#679 idea 1, gap
4g of the move to the layout).

The owner, 2026-12-23, on mockup m679c: "One dock across the whole bottom, but optimize height to use the horizontal
room better and shrink vertical extents". So the three panes sit side by side in one short dock spanning the window
(the Data dock ends above it), each with a one-line header, split by draggable handles. The dock starts hidden and
short (``DEFAULT_HEIGHT``). Messages opens it only on a warning; Script and Errors never open it themselves (as the old
GUI's panes, D59 and Q11).

- **Messages**: what the layout says (``PanesDock.add_message``), timed, newest last; a warning also lights the status
  bar's dot and its latest-warning line (``StatusMessages``).
- **Script**: the ``lss_core`` Python that remakes the result on show (its recipe), ready to copy.
- **Errors**: a placeholder until it is decided where the layout's error model is set (asked on 2026-12-23); for now it
  says so and points to Reflectivity › Reduce & fit's Errors setting.
"""
import time

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QDockWidget, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QSplitter, QToolButton,
                             QVBoxLayout, QWidget)

from ngui import theme
from views import addendumtip

PANES = ('script', 'messages', 'errors')
TITLE = {'script': 'Script', 'messages': 'Messages', 'errors': 'Errors'}
DEFAULT_HEIGHT = 140          # px: short, the window's height is for the pages (the owner: "shrink vertical extents")
SCRIPT_NONE = '# No result on show: reduce one, and the lss_core Python that remakes it shows here.'
ERRORS_WAITING = ('Not set here yet: this column will set the error model of the experiment on show, with the '
                  'monitor\'s share one setting for every experiment. Until then each page keeps its own; '
                  'Reflectivity\'s is under Reduce & fit › Errors.')
TIPS = {
    'script': ('The lss_core Python that remakes the result on show, ready to copy.', 'exp.panes.script'),
    'messages': ('What the layout said, timed, newest last; a warning opens the panes.', 'exp.panes.messages'),
    'errors': ('The error model: not set here yet, each page keeps its own.', 'exp.panes.errors'),
}


class PanesDock(QDockWidget):
    """The bottom dock: Script · Messages · Errors side by side. ``shownChanged(name, on)`` when a pane is shown or
    hidden (the View menu's items follow it)."""

    shownChanged = pyqtSignal(str, bool)

    def __init__(self, parent=None):
        super().__init__('Panes', parent)
        self.setObjectName('expPanesDock')
        self.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.TopDockWidgetArea)
        # each pane has its own ✕ (the View menu's items follow the panes, not the dock)
        self.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable)
        self.setTitleBarWidget(QWidget())       # no title row: the panes' own headers say what they are (short)
        self.messages = []                     # (time string, text, warning) of everything said
        self.split = QSplitter(Qt.Horizontal)
        self.split.setObjectName('expPanesSplitter')
        self.split.setChildrenCollapsible(False)
        self.frames, self.views = {}, {}
        for name in PANES:
            frame = QFrame()
            frame.setObjectName('expPane_%s' % name)
            v = QVBoxLayout(frame)
            v.setContentsMargins(2, 0, 2, 2)
            v.setSpacing(1)
            head = QHBoxLayout()
            title = QLabel('<b>%s</b>' % TITLE[name])
            title.setObjectName('expPaneTitle_%s' % name)
            addendumtip.tip(title, *TIPS[name])
            head.addWidget(title)
            head.addStretch(1)
            close = QToolButton()
            close.setObjectName('expPaneClose_%s' % name)
            close.setText('✕')
            close.setAutoRaise(True)
            close.setToolTip('Hide the %s pane.' % TITLE[name])
            close.clicked.connect(lambda _c=False, n=name: self.show_pane(n, False))
            head.addWidget(close)
            v.addLayout(head)
            if name == 'errors':
                view = QLabel(ERRORS_WAITING)
                view.setWordWrap(True)
                view.setAlignment(Qt.AlignTop | Qt.AlignLeft)
                view.setStyleSheet('color: %s;' % theme.MUTED)
            else:
                view = QPlainTextEdit()
                view.setReadOnly(True)
                view.setMaximumBlockCount(2000)
                view.setLineWrapMode(QPlainTextEdit.NoWrap if name == 'script' else QPlainTextEdit.WidgetWidth)
            view.setObjectName('expPaneView_%s' % name)
            addendumtip.tip(view, *TIPS[name])
            v.addWidget(view, 1)
            self.frames[name], self.views[name] = frame, view
            self.split.addWidget(frame)
            frame.hide()
        self.views['script'].setPlainText(SCRIPT_NONE)
        self.split.setSizes([500, 500, 300])
        holder = QWidget()
        h = QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.split)
        self.setWidget(holder)
        self.hide()

    # ---- showing ----

    def shown(self, name):
        return not self.frames[name].isHidden()

    def show_pane(self, name, on=True):
        """Show or hide pane ``name``; the dock is shown while any pane is, hidden when none is."""
        on = bool(on)
        changed = self.shown(name) != on
        self.frames[name].setVisible(on)
        any_on = any(self.shown(n) for n in PANES)
        if self.isHidden() == any_on:
            self.setVisible(any_on)
        if on:
            self.raise_()
        if changed:
            self.shownChanged.emit(name, on)

    # ---- contents ----

    def add_message(self, text, warning=False):
        """Say ``text`` in Messages, timed; a warning opens the Messages pane (and the dock). Returns the line."""
        line = '%s  %s%s' % (time.strftime('%H:%M:%S'), 'Warning: ' if warning else '', text)
        self.messages.append((line[:8], text, bool(warning)))
        self.views['messages'].appendPlainText(line)
        if warning:
            self.show_pane('messages', True)
        return line

    def set_script(self, text):
        """The recipe of the result on show (``SCRIPT_NONE`` with none)."""
        text = text or SCRIPT_NONE
        if self.views['script'].toPlainText() != text:
            self.views['script'].setPlainText(text)


class StatusMessages(QWidget):
    """The status bar's end of Messages, as in the old GUI: a red dot while a warning is unread, the latest warning,
    and a "Messages ▴" button that shows the Messages pane (and marks the warnings read)."""

    def __init__(self, dock, parent=None):
        super().__init__(parent)
        self.dock = dock
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.dot = QLabel('●')
        self.dot.setObjectName('expMessageDotLabel')
        self.dot.setStyleSheet('color: #d62728;')
        self.dot.setToolTip('A warning not read yet: see Messages.')
        self.dot.hide()
        self.last = QLabel('')
        self.last.setObjectName('expLastMessageLabel')
        self.last.setStyleSheet('color: %s;' % theme.MUTED)
        self.button = QToolButton()
        self.button.setObjectName('expMessagesToolButton')
        self.button.setText('Messages ▴')
        self.button.setAutoRaise(True)
        addendumtip.tip(self.button, 'Shows the Messages pane, at the bottom of the window.',
                        'exp.panes.messages-button')
        self.button.clicked.connect(self.open)
        for w in (self.dot, self.last, self.button):
            h.addWidget(w)

    def warned(self, text):
        self.dot.show()
        self.last.setText(text if len(text) <= 80 else text[:79] + '…')
        self.last.setToolTip(text)

    def open(self):
        self.dock.show_pane('messages', True)
        self.dot.hide()
