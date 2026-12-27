"""The norm badge's dialog, "Monitors and detectors" (#918; the owner, 2026-12-25 and 26, on the mockups).

The owner: "The monitor and detector dialog is just that, a section for each detector. To make it less intimidating,
make it tabbed with monitors, Pilatus, and SDD/Vortex tabs"; "everything follows monitors tab. But allow users to not
use monc at all"; "Add a monp option, simplify the 'everything divides by it' sentence"; "[Monp's gain:] leave a note
in dialog as greyed out". 2026-12-27: "This is the global normalization, let's make it global. No exceptions"; "break
out the absorbers into their own badge and dialog" (``expgui.absorbersdialog``).

This part builds the Monitors tab: what every experiment divides by (``expgui.divide``), the gain corrections and the
monitor's error model (with a button to the Errors pane); the absorbers have their own badge and dialog, a line here
points to it. The Pilatus and SDD/Vortex tabs follow (#921's plan). A change applies at once (``valueChanged``); the
window keeps the value in the preferences, redoes the reductions and names it on the norm badge.
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                             QRadioButton, QTabWidget, QVBoxLayout, QWidget)

from views import addendumtip

from . import divide as D

FAINT = '#6b7280'
NAMES = {'Monc': 'normByMoncRadioButton', 'photons': 'normByPhotonsRadioButton', 'Monp': 'normByMonpRadioButton',
         'time': 'normByTimeRadioButton', 'none': 'normByNoneRadioButton'}
TIPS = {
    'Monc': 'Divide by the Monc monitor (the default).',
    'photons': 'Divide by the photons through the Monc chamber, from its calibration.',
    'Monp': 'Divide by the Monp monitor, upstream of the slits.',
    'time': 'Divide by the counting time: counts per second.',
    'none': 'Divide by nothing: counts per frame or spectrum.',
}


def _note(text, parent):
    lab = QLabel(text, parent)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setStyleSheet('color: %s;' % FAINT)
    return lab


def _key(text, parent):
    lab = QLabel(text, parent)
    lab.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    lab.setMinimumWidth(110)
    return lab


class NormDialog(QDialog):
    """Monitors and detectors: a tab per device; the Monitors tab's value is ``value()`` (``expgui.divide``)."""

    valueChanged = pyqtSignal(object)          # the whole value (expgui.divide.value_of), at each change
    errorsRequested = pyqtSignal()             # the Errors pane, for the monitor's error model
    absorbersRequested = pyqtSignal()          # the Absorbers dialog

    def __init__(self, parent=None, value=None):
        super().__init__(parent)
        self.setObjectName('normDialog')
        self.setWindowTitle('Monitors and detectors')
        self.setModal(False)
        self._value = D.value_of(value)
        v = QVBoxLayout(self)
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName('normTabWidget')
        self.tabs.addTab(self._monitors_tab(), 'Monitors')
        v.addWidget(self.tabs)
        row = QHBoxLayout()
        self.restoreButton = QPushButton('Restore defaults', self)
        self.restoreButton.setObjectName('normRestorePushButton')
        addendumtip.tip(self.restoreButton, 'Every setting on these tabs back to its default.', 'exp.norm.restore')
        self.restoreButton.clicked.connect(self.restore)
        close = QPushButton('Close', self)
        close.setObjectName('normClosePushButton')
        close.setDefault(True)
        close.clicked.connect(self.hide)
        row.addWidget(self.restoreButton)
        row.addStretch(1)
        row.addWidget(close)
        v.addLayout(row)
        addendumtip.tip(self, 'What every experiment divides by, and each detector\'s corrections.', 'exp.norm.dialog')
        self.set_value(self._value)

    # ---- the Monitors tab ----

    def _monitors_tab(self):
        w = QWidget()
        w.setObjectName('normMonitorsTab')
        g = QGridLayout(w)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(16)
        g.setVerticalSpacing(10)
        g.addWidget(_note('Every experiment divides by this.', w), 0, 0, 1, 3)

        g.addWidget(_key('Divide by', w), 1, 0)
        col = QWidget(w)
        cv = QVBoxLayout(col)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(4)
        self.byGroup = QButtonGroup(self)
        self.byButtons = {}
        for line in (('Monc', 'photons', 'Monp'), ('time', 'none')):
            r = QHBoxLayout()
            r.setSpacing(16)
            for key in line:
                b = QRadioButton(D.LABELS[key], col)
                b.setObjectName(NAMES[key])
                addendumtip.tip(b, TIPS[key], 'exp.norm.divide-by')
                self.byGroup.addButton(b)
                self.byButtons[key] = b
                r.addWidget(b)
                b.toggled.connect(lambda on, k=key: on and self._changed(by=k))
            r.addStretch(1)
            cv.addLayout(r)
        g.addWidget(col, 1, 1, 1, 2)
        g.addWidget(_note('Every page and tool follows it: the reductions, Dynamics, EXAFS and the Raw data views. '
                          'Without a monitor nothing follows the beam\'s own changes, and the monitor\'s error model is '
                          'left out (the legacy error model cannot divide by the count time or nothing). The dose '
                          'stays a count of photons from Monc\'s calibration.', w), 2, 1, 1, 2)

        g.addWidget(_key('Gain correction', w), 3, 0)
        gw = QWidget(w)
        gv = QVBoxLayout(gw)
        gv.setContentsMargins(0, 0, 0, 0)
        gv.setSpacing(2)
        gr = QHBoxLayout()
        gr.setSpacing(16)
        self.gainMonc = QCheckBox('Monc (M × S / 5 µA/V)', gw)
        self.gainMonc.setObjectName('normGainMoncCheckBox')
        addendumtip.tip(self.gainMonc, 'Monc\'s amplifier gain from the scan header, S_ref/S.', 'exp.norm.gain')
        self.gainMonc.toggled.connect(lambda on: self._changed(gain=on))
        self.gainMonp = QCheckBox('Monp', gw)
        self.gainMonp.setObjectName('normGainMonpCheckBox')
        addendumtip.tip(self.gainMonp, 'Monp\'s amplifier gain, where the scan header records it.', 'exp.norm.gain')
        self.gainMonp.toggled.connect(lambda on: self._changed(gain_monp=on))
        gr.addWidget(self.gainMonc)
        gr.addWidget(self.gainMonp)
        gr.addStretch(1)
        gv.addLayout(gr)
        self.monpNote = _note('Monp: the file records no gain for it, only Monc\'s (#M Monc Gain).', gw)
        self.monpNote.setObjectName('normMonpGainLabel')
        gv.addWidget(self.monpNote)
        g.addWidget(gw, 3, 1, 1, 2)
        self.set_monp_gain_known(False)

        g.addWidget(_key('Error model', w), 4, 0)
        self.errorLabel = QLabel('Gaussian, σ 0.04 % per reading, Monc or Monp', w)
        self.errorLabel.setObjectName('normErrorModelLabel')
        self.errorLabel.setWordWrap(True)
        g.addWidget(self.errorLabel, 4, 1)
        eb = QPushButton('Errors pane…', w)
        eb.setObjectName('normErrorsPushButton')
        addendumtip.tip(eb, 'The Errors pane, where the monitor\'s error model is set.', 'exp.norm.errors')
        eb.clicked.connect(self.errorsRequested.emit)
        g.addWidget(eb, 4, 2, Qt.AlignRight)

        g.addWidget(_key('Absorbers', w), 5, 0)
        self.absorbersLabel = QLabel(w)
        self.absorbersLabel.setObjectName('normAbsorbersLabel')
        self.absorbersLabel.setWordWrap(True)
        g.addWidget(self.absorbersLabel, 5, 1)
        abb = QPushButton('Absorbers…', w)
        abb.setObjectName('normAbsorbersPushButton')
        addendumtip.tip(abb, 'The Absorbers dialog: the switch, what it divides and the foils.', 'exp.norm.absorbers')
        abb.clicked.connect(self.absorbersRequested.emit)
        g.addWidget(abb, 5, 2, Qt.AlignRight)
        g.setRowStretch(6, 1)
        g.setColumnStretch(1, 1)                       # the labels' column as narrow as its words
        return w

    # ---- the value ----

    def value(self):
        """The value on show (``expgui.divide.value_of``)."""
        return dict(self._value)

    def set_value(self, value, emit=False):
        """Show ``value`` (None: the default); ``emit``: say it."""
        self._value = D.value_of(value)
        widgets = list(self.byButtons.values()) + [self.gainMonc, self.gainMonp]
        for wdg in widgets:
            wdg.blockSignals(True)
        self.byButtons[self._value['by']].setChecked(True)
        self.gainMonc.setChecked(self._value['gain'])
        self.gainMonp.setChecked(self._value['gain_monp'] and self.gainMonp.isEnabled())
        for wdg in widgets:
            wdg.blockSignals(False)
        self.absorbersLabel.setText(
            'Monc and Monp sit upstream of the absorbers, so no monitor is corrected for them. Every detector\'s data '
            'is %s (the absorbers badge).' % ('divided by their transmission' if self._value['absorbers'] else
                                              'kept per monitor, the absorbers in'))
        self._enable()
        if emit:
            self.valueChanged.emit(self.value())

    def restore(self):
        """Restore defaults: what every experiment divides by and the gains; the absorbers' switch, the absorbers
        badge's, as it is."""
        self.set_value(dict(D.DEFAULT, absorbers=self._value['absorbers']), emit=True)

    def set_monp_gain_known(self, known):
        """The Monp gain tick live only where the open file records Monp's gain (#M Monp Gain); greyed with its note
        otherwise (the owner: "leave a note in dialog as greyed out for monp gain")."""
        self._monp_known = bool(known)
        self.gainMonp.setEnabled(self._monp_known)
        self.monpNote.setVisible(not self._monp_known)
        self.gainMonp.blockSignals(True)
        self.gainMonp.setChecked(self._monp_known and self._value['gain_monp'] if hasattr(self, '_value') else False)
        self.gainMonp.blockSignals(False)

    def set_error_text(self, text):
        """The monitor's error model in words (the Errors pane's)."""
        self.errorLabel.setText(text)

    def _enable(self):
        by = self._value['by']
        self.gainMonc.setEnabled(by == 'Monc')

    def _changed(self, **kw):
        new = D.value_of(dict(self._value, **kw))
        if new == self._value:
            return
        self._value = new
        self._enable()
        self.valueChanged.emit(self.value())
