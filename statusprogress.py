"""The status bar's progress display (#398, the owner, 2026-12-03: "functional status bar (percent complete
displays)"): a short label, a percent bar (a busy bar while the total is not known) and a Cancel button, shown
while a tracked task runs (lss_core.progress.tracked(): every BackgroundTask, and the Progress the window makes
for its own loops with MainWindow.startProgress) and hidden when none does.

The widget stays in the status bar at a fixed size; only its parts are shown and hidden. Showing or hiding a
widget in the status bar makes the whole window lay itself out again and apply its minimum size, which nothing
else does after a file is opened (test_gui_timeline's shrink of the window failed so, 2026-12-03); a widget of
fixed size passes no such change on to the status bar.

The widget only polls, from the window's thread (``refresh``, called by the window's timer about every 100 ms):
no Qt object is touched by a worker thread. Cancel calls ``Progress.cancel`` on the task shown; the task stops
at its next step. ``MirroredDialog`` lets a loop that already drives a QProgressDialog (the SPEC read) mirror
its count into the status bar without changing the loop.
"""
from PyQt5.QtCore import Qt, QEvent
from PyQt5.QtWidgets import QWidget, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy

from lss_core import progress as progressmod


LABEL_CHARS = 40    # the label's fixed width, in the font's average characters (a longer text is elided; the
                    # tooltip has it whole). In characters, not pixels: 320 px and the bar's 14 px and Cancel's 18 px
                    # clipped the text at 175 % display scaling (owner, 2026-12-08: "Why is the text and button
                    # clipped for the progress?")


#: Cancel's words for a task that keeps what it finished (``Progress.keeps_partial``: a soft stop, the MCA tab's
#: Compare presets, which stops per preset): the parts finished stay and are drawn
KEEPS_TIP = ('Cancel stops the task after the part under way and keeps the parts it finished (Compare presets: the '
             'presets finished, which are shown; the rest are listed as stopped).')
KEEPS_BUTTON_TIP = ('Stop this task after the part under way; the parts it finished are kept and shown (Compare '
                    'presets: the presets finished; it cannot be resumed)')


def _clock(seconds):
    s = int(round(seconds))
    return '%d:%02d' % divmod(s, 60) if s >= 60 else '%d s' % s


class StatusProgress(QWidget):
    """Label, bar and Cancel button for the oldest running tracked task, '(+N more)' when others run too."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('statusProgressWidget')
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 0, 4, 0)
        lay.setSpacing(6)
        self.label = QLabel(self)
        self.label.setObjectName('statusProgressLabel')
        self.bar = QProgressBar(self)
        self.bar.setObjectName('statusProgressBar')
        self.bar.setTextVisible(True)
        self.bar.setRange(0, 100)
        self.cancelButton = QPushButton('Cancel', self)
        self.cancelButton.setObjectName('statusProgressCancelButton')
        self.cancelButton.setFlat(False)
        self.cancelButton.clicked.connect(self.cancelShown)
        for w in (self.label, self.bar, self.cancelButton):
            lay.addWidget(w)
        # Its own width, never the status bar's spare room: a QProgressBar is Expanding by default, which made
        # the whole widget share that room with the status bar's stretch (a Cancel button 422 px wide)
        self.bar.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.cancelButton.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.fitToFont()
        self.shown = None              # the Progress drawn now
        self.more = 0
        self._showParts(False)

    def fitToFont(self):
        """The parts' sizes from their font, and the widget's fixed size from theirs (fixed: showing the parts never
        lays the window out again). Again when the font changes: the window sets the application's fonts after this
        widget is made (the tabs take the menu bar's font), and a size made from the first font clipped the text
        (25 px for a 36 px font at 175 % display scaling, the owner's PC, 2026-12-08)."""
        fm = self.label.fontMetrics()
        self.labelWidth = LABEL_CHARS * fm.averageCharWidth()
        self.label.setFixedSize(self.labelWidth, fm.height() + 2)
        self.bar.setFixedSize(12 * fm.averageCharWidth(), fm.height() + 2)
        self.cancelButton.setFixedSize(self.cancelButton.sizeHint())      # its text's size in its font
        self.setFixedSize(self.layout().sizeHint())

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.FontChange:
            self.fitToFont()

    def _showParts(self, on):
        for w in (self.label, self.bar, self.cancelButton):
            w.setVisible(on)

    def isShowing(self):
        """True while a task is shown (its label, bar and Cancel button)."""
        return not self.label.isHidden()

    def refresh(self):
        """Draw the oldest unfinished tracked task (or hide). Cheap: call it as often as every 100 ms."""
        active = [p for p in progressmod.tracked() if not p.finished]
        if not active:
            if self.shown is not None or self.isShowing():
                self.shown, self.more = None, 0
                self._showParts(False)
            return
        p = active[0]
        self.shown, self.more = p, len(active) - 1
        s = p.snapshot()
        text = (s.label or 'Working') + (' (+%d more)' % self.more if self.more else '')
        if s.text and not self.more:
            text += ': ' + s.text
        if s.cancelled:
            text += ' (cancelling)'
        self.label.setText(self.label.fontMetrics().elidedText(text, Qt.ElideRight, self.labelWidth))
        if s.fraction is None:
            if self.bar.maximum() != 0:
                self.bar.setRange(0, 0)           # busy
        else:
            if self.bar.maximum() != 100:
                self.bar.setRange(0, 100)
            self.bar.setValue(int(round(100 * s.fraction)))
        self.cancelButton.setEnabled(not s.cancelled)
        keeps = bool(getattr(p, 'keeps_partial', False))      # a soft stop (procjob): Stop keeps what is done
        tip = ['%s%s' % (s.label or 'Working', ': ' + s.text if s.text else ''),
               'Elapsed %s%s.' % (_clock(s.elapsed), '' if s.remaining is None else ', about %s left'
                                  % _clock(s.remaining)),
               KEEPS_TIP if keeps else 'Cancel stops the task after the step under way; nothing it had not finished '
                                       'is kept.']
        if self.more:
            tip.append('%d more task%s running; the oldest is shown.' % (self.more, 's' if self.more > 1 else ''))
        tip = '\n'.join(tip)
        for w in (self, self.label, self.bar):
            w.setToolTip(tip)
        self.cancelButton.setToolTip(KEEPS_BUTTON_TIP if keeps else
                                     'Stop this task after the step under way (it cannot be resumed)')
        if not self.isShowing():
            self._showParts(True)

    def cancelShown(self):
        if self.shown is not None:
            self.shown.cancel()
            self.refresh()


class MirroredDialog:
    """A QProgressDialog (or anything with its methods) whose count and label are mirrored into ``progress``
    (a tracked Progress), for readers that take the dialog as an argument (spec_routines.specread). Cancel in the
    status bar counts as Abort in the dialog. ``finish()`` closes the mirror (also after an error)."""

    def __init__(self, dialog, progress, refresh=None):
        self._dialog, self.progress, self._refresh = dialog, progress, refresh

    def __getattr__(self, name):
        return getattr(self._dialog, name)

    def _mirror(self, **kw):
        try:
            self.progress.update(**kw)
        except progressmod.Cancelled:
            pass                      # reported by wasCanceled, so that the loop stops as it does for Abort
        if self._refresh is not None:
            self._refresh()

    def setMaximum(self, n):
        self._dialog.setMaximum(n)
        self._mirror(total=n)

    def setValue(self, v):
        self._dialog.setValue(v)
        self._mirror(done=v)

    def setLabelText(self, text):
        self._dialog.setLabelText(text)
        try:
            self.progress.update(text=text)
        except progressmod.Cancelled:
            pass

    def wasCanceled(self):
        return bool(self._dialog.wasCanceled()) or self.progress.cancelled

    def hide(self):
        self._dialog.hide()

    def finish(self):
        self.progress.finish()


BUSY = object()     # what MainWindow.runInBackground returns when the same action is already running
