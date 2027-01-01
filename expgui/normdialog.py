"""The norm badge's dialog, "Monitors and detectors" (#918; the owner, 2026-12-25 and 26, on the mockups).

The owner: "The monitor and detector dialog is just that, a section for each detector. To make it less intimidating,
make it tabbed with monitors, Pilatus, and SDD/Vortex tabs"; "everything follows monitors tab. But allow users to not
use monc at all"; "Add a monp option, simplify the 'everything divides by it' sentence"; "[Monp's gain:] leave a note
in dialog as greyed out". 2026-12-27: "This is the global normalization, let's make it global. No exceptions"; "break
out the absorbers into their own badge and dialog" (``expgui.absorbersdialog``).

Three tabs, one section per kind of data (the owner, 2026-12-27: "there's really only three kinds of data: monitors,
pilatus, vortex"), each the options that apply across its data type (the owner, 2026-12-31: "If it applies across a
data type, like fluorescence, then put it in the tabs we've already made for each data type"):

- **Monitors:** what every experiment divides by (``expgui.divide``), the gain corrections and the monitor's error
  model (with a button to the Errors pane); the absorbers have their own badge and dialog, a line here points to it;
  the monitor rule (#961 batch C, ``expgui.monitorrule``), the preference ``monitor_doubt`` shared with the old GUI:
  its level here, its tests and thresholds in ``RuleDialog`` (``monitorRuleChanged``, apart from ``valueChanged``).
- **Pilatus:** how every experiment reads its frames, the flat field (exact, #390, the default; or as camserver
  stored them, the legacy reading) and the whole-frame bad-pixel pass (off by default); camserver's own rate
  correction, which is in the files, is named.
- **SDD/Vortex:** the spectra's dead-time model, real/live, the one the core has (``lss_core.prereduce``).

A change applies at once (``valueChanged``); the window keeps the value in the preferences, redoes the reductions of
the experiments whose data it touches and names it on the norm badge.
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                             QGridLayout, QHBoxLayout, QLabel, QPushButton, QRadioButton, QSpinBox, QTabWidget,
                             QVBoxLayout, QWidget)

from lss_core import images
from lss_core import monitordoubt as md
from views import addendumtip

from . import divide as D
from . import monitorrule as MR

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
# the Pilatus tab's flat field: True for exact, False for as camserver stored (``divide.flat_field_for``)
FLAT_NAMES = {True: 'normFlatFieldExactRadioButton', False: 'normFlatFieldStoredRadioButton'}
FLAT_LABELS = {True: 'Exact', False: 'As camserver stored'}
FLAT_TIPS = {
    True: 'Camserver\'s flat field applied exactly, each pixel\'s error from its arithmetic (the default).',
    False: 'The values as camserver stored them, with √N errors (the legacy reading).',
}
# #961 batch C: the line that says which reading the flat field's default gives now and why (``flat_default_text``)
FLAT_PREF = 'the old GUI\'s preference "PILATUS3: as camserver stored"'
DEAD_NAMES = {'real/live': 'normDeadTimeRealLiveRadioButton'}
DEAD_TIPS = {'real/live': 'Each spectrum times its real time over its live time, both from the file.'}


def flat_default_text(value):
    """The Pilatus tab's line on the flat field's default (#961 batch C; the owner, 2027-01-01: "We must make the
    reduction less black-boxed in all cases"): which reading the default gives now, and why, where the tab is at its
    default (``flat_field`` None: it follows the old GUI's preference "PILATUS3: as camserver stored",
    ``images.FLAT_FIELD_EXACT``); with a choice made here, what the default would read. '' where the default reads
    frames as stored, which the legacy note (``normFlatFieldLegacyLabel``) says. What the default follows is the
    owner's decision (#961, decision 4): this only says it."""
    v = D.value_of(value)
    pref_exact = bool(images.FLAT_FIELD_EXACT)
    state = 'unticked' if pref_exact else 'ticked'
    if v['flat_field'] is None:
        if not pref_exact:
            return ''
        return 'The default reads %s now: it follows %s, which is %s.' % (FLAT_LABELS[True], FLAT_PREF, state)
    same = D.flat_field_exact(v) == pref_exact
    return ('Chosen here; the default would read %s%s, as %s is %s.'
            % (FLAT_LABELS[pref_exact], ' too' if same else '', FLAT_PREF, state))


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


class RuleDialog(QDialog):
    """The Monitors tab's "Tests and thresholds…" (#961 batch C): the monitor rule's tests (check boxes) and thresholds
    (per cent), the old Preferences row's (``prefsdialog``'s small dialog, which is modal and writes through the old
    window, so made anew here with its tests, thresholds and tooltips). OK says the rule (``acceptedRule``: the rule
    shown, with the tests ticked and the thresholds on show); Cancel changes nothing."""

    acceptedRule = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('normMonitorRuleDialog')
        self.setWindowTitle('Monitor rule: tests and thresholds')
        self._rule = dict(MR.DEFAULT)
        lay = QGridLayout(self)
        self.boxes = {}
        for k, t in enumerate(md.TESTS):
            b = QCheckBox(t, self)
            b.setObjectName('normMonitorRule_%s_CheckBox' % t.replace(' ', '_'))
            addendumtip.tip(b, MR.tip_of(t), MR.ENTRY)
            lay.addWidget(b, k // 5, k % 5)
            self.boxes[t] = b
        self.spins = {}
        for k, (field, label, tip, key) in enumerate(MR.thresholds()):
            lab = QLabel(label, self)
            sp = QDoubleSpinBox(self)
            sp.setObjectName('normMonitorRule_%s_SpinBox' % field)
            sp.setRange(0.1, 100.0)                     # as the old row's boxes
            sp.setDecimals(1)
            sp.setSingleStep(0.5)
            sp.setSuffix(' %')
            for w in (sp, lab):
                addendumtip.tip(w, tip, key or MR.ENTRY)
            row, col = 2 + k // 2, 2 * (k % 2)
            lay.addWidget(lab, row, col)
            lay.addWidget(sp, row, col + 1)
            self.spins[field] = sp
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.buttons.setObjectName('normMonitorRuleButtonBox')
        lay.addWidget(self.buttons, 3 + len(self.spins) // 2, 0, 1, 5)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.set_rule(None)

    def set_rule(self, rule):
        """Show ``rule``'s tests and thresholds (its level is the tab's)."""
        self._rule = MR.value_of(rule)
        for t, b in self.boxes.items():
            b.setChecked(t in self._rule['tests'])
        for field, sp in self.spins.items():
            sp.setValue(round(100.0 * float(self._rule[field]), 1))

    def rule(self):
        """The rule shown, with the tests ticked and the thresholds on show; a threshold left as shown keeps its value
        (not rounded through its box)."""
        out = dict(self._rule, tests=[t for t in md.TESTS if self.boxes[t].isChecked()])
        for field, sp in self.spins.items():
            if round(sp.value(), 1) != round(100.0 * float(self._rule[field]), 1):
                out[field] = round(sp.value(), 1) / 100.0
        return MR.value_of(out)

    def accept(self):
        super().accept()
        self.acceptedRule.emit(self.rule())


class NormDialog(QDialog):
    """Monitors and detectors: a tab per kind of data; the whole value is ``value()`` (``expgui.divide``)."""

    valueChanged = pyqtSignal(object)          # the whole value (expgui.divide.value_of), at each change
    errorsRequested = pyqtSignal()             # the Errors pane, for the monitor's error model
    absorbersRequested = pyqtSignal()          # the Absorbers dialog
    monitorRuleChanged = pyqtSignal(object)    # the whole monitor rule (expgui.monitorrule.value_of), at each change

    def __init__(self, parent=None, value=None, rule=None):
        super().__init__(parent)
        self.setObjectName('normDialog')
        self.setWindowTitle('Monitors and detectors')
        self.setModal(False)
        self._value = D.value_of(value)
        self._rule = MR.value_of(rule)
        v = QVBoxLayout(self)
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName('normTabWidget')
        self.tabs.addTab(self._monitors_tab(), 'Monitors')
        page = self._pilatus_tab()
        self.tabs.addTab(page, 'Pilatus')
        addendumtip.tab_tip(self.tabs, page, 'How every experiment reads Pilatus frames: the flat field and the '
                                             'bad-pixel pass.', 'exp.norm.pilatus')
        page = self._vortex_tab()
        self.tabs.addTab(page, 'SDD/Vortex')
        addendumtip.tab_tip(self.tabs, page, 'How every experiment corrects Vortex spectra for dead time.',
                            'exp.norm.vortex')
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
        self.set_monitor_rule(self._rule)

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

        g.addWidget(_key('Per photon', w), 4, 0)           # #936: an option, as every decision is (the owner, 12-31)
        self.photonsDark = QCheckBox("Subtract Monc's dark rate (50 counts/s)", w)
        self.photonsDark.setObjectName('normPhotonsDarkCheckBox')
        addendumtip.tip(self.photonsDark, "Per incident photon, Monc's dark rate taken off each reading's rate first.",
                        'exp.norm.divide-by')
        self.photonsDark.toggled.connect(lambda on: self._changed(photons_dark=on))
        g.addWidget(self.photonsDark, 4, 1, 1, 2)

        g.addWidget(_key('Error model', w), 5, 0)
        self.errorLabel = QLabel('Gaussian, σ 0.04 % per reading, Monc or Monp', w)
        self.errorLabel.setObjectName('normErrorModelLabel')
        self.errorLabel.setWordWrap(True)
        g.addWidget(self.errorLabel, 5, 1)
        eb = QPushButton('Errors pane…', w)
        eb.setObjectName('normErrorsPushButton')
        addendumtip.tip(eb, 'The Errors pane, where the monitor\'s error model is set.', 'exp.norm.errors')
        eb.clicked.connect(self.errorsRequested.emit)
        g.addWidget(eb, 5, 2, Qt.AlignRight)

        g.addWidget(_key('Absorbers', w), 6, 0)
        self.absorbersLabel = QLabel(w)
        self.absorbersLabel.setObjectName('normAbsorbersLabel')
        self.absorbersLabel.setWordWrap(True)
        g.addWidget(self.absorbersLabel, 6, 1)
        abb = QPushButton('Absorbers…', w)
        abb.setObjectName('normAbsorbersPushButton')
        addendumtip.tip(abb, 'The Absorbers dialog: the switch, what it divides and the foils.', 'exp.norm.absorbers')
        abb.clicked.connect(self.absorbersRequested.emit)
        g.addWidget(abb, 6, 2, Qt.AlignRight)

        g.addWidget(_key('Monitor rule', w), 7, 0)        # #961 batch C: the preference monitor_doubt, made visible
        rw = QWidget(w)
        rw.setObjectName('normMonitorRuleGroup')
        rv = QVBoxLayout(rw)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(2)
        rr = QHBoxLayout()
        rr.setSpacing(8)
        rr.addWidget(QLabel('Level', rw))
        self.ruleLevelCombo = QComboBox(rw)
        self.ruleLevelCombo.setObjectName('normMonitorRuleLevelComboBox')
        for level, text in MR.LEVEL_TEXT.items():
            self.ruleLevelCombo.addItem(text, level)
        addendumtip.tip(self.ruleLevelCombo, 'Which faults leave a point out: 0 none, 1 steps (the default), 2 also '
                                             'drifts, 3 strict.', MR.ENTRY)
        self.ruleLevelCombo.currentIndexChanged.connect(
            lambda i: self._rule_changed(dict(self._rule, level=int(self.ruleLevelCombo.itemData(i)))))
        rr.addWidget(self.ruleLevelCombo)
        rr.addStretch(1)
        self.ruleTestsButton = QPushButton('Tests and thresholds…', rw)
        self.ruleTestsButton.setObjectName('normMonitorRuleTestsPushButton')
        addendumtip.tip(self.ruleTestsButton, 'Which tests the rule uses, and their thresholds in per cent.', MR.ENTRY)
        self.ruleTestsButton.clicked.connect(self.open_rule_dialog)
        rr.addWidget(self.ruleTestsButton)
        rv.addLayout(rr)
        self.ruleNote = _note('Points where the monitor or the detector misbehaved are left out, and Messages says '
                              'which. %s take it; GIXOS, GISAXS and the tracks do not.' % MR.TAKEN_BY, rw)
        self.ruleNote.setObjectName('normMonitorRuleLabel')
        rv.addWidget(self.ruleNote)
        self.ruleTestsLabel = _note('', rw)
        self.ruleTestsLabel.setObjectName('normMonitorRuleTestsLabel')
        rv.addWidget(self.ruleTestsLabel)
        g.addWidget(rw, 7, 1, 1, 2)
        self.ruleDialog = RuleDialog(self)
        self.ruleDialog.acceptedRule.connect(lambda rule: self._rule_changed(dict(rule, level=self._rule['level'])))
        g.setRowStretch(8, 1)
        g.setColumnStretch(1, 1)                       # the labels' column as narrow as its words
        return w

    # ---- the Pilatus tab ----

    def _pilatus_tab(self):
        w = QWidget()
        w.setObjectName('normPilatusTab')
        g = QGridLayout(w)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(16)
        g.setVerticalSpacing(10)
        g.addWidget(_note('Every experiment reads its Pilatus frames this way.', w), 0, 0, 1, 2)

        g.addWidget(_key('Flat field', w), 1, 0)
        fw = QWidget(w)
        fv = QVBoxLayout(fw)
        fv.setContentsMargins(0, 0, 0, 0)
        fv.setSpacing(4)
        fr = QHBoxLayout()
        fr.setSpacing(16)
        self.flatGroup = QButtonGroup(self)
        self.flatButtons = {}
        for exact in (True, False):
            b = QRadioButton(FLAT_LABELS[exact], fw)
            b.setObjectName(FLAT_NAMES[exact])
            addendumtip.tip(b, FLAT_TIPS[exact], 'exp.norm.flat-field')
            self.flatGroup.addButton(b)
            self.flatButtons[exact] = b
            fr.addWidget(b)
            b.toggled.connect(lambda on, e=exact: on and self._changed(flat_field=D.flat_field_for(e)))
        fr.addStretch(1)
        fv.addLayout(fr)
        fv.addWidget(_note('Exact: camserver\'s flat field applied exactly (#390), with each pixel\'s error from '
                           'camserver\'s arithmetic, its mask and its full counters. As camserver stored: the '
                           'values as written, with √N errors.', fw))
        self.flatLegacyNote = _note('The old GUI\'s preference "PILATUS3: as camserver stored" is ticked, so that '
                                    'is the reading here too until Exact is chosen.', fw)
        self.flatLegacyNote.setObjectName('normFlatFieldLegacyLabel')
        fv.addWidget(self.flatLegacyNote)
        self.flatDefaultNote = _note('', fw)              # #961 batch C: the default's reading and why, otherwise
        self.flatDefaultNote.setObjectName('normFlatFieldDefaultLabel')
        fv.addWidget(self.flatDefaultNote)
        g.addWidget(fw, 1, 1)

        g.addWidget(_key('Bad-pixel pass', w), 2, 0)
        bw = QWidget(w)
        bv = QVBoxLayout(bw)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(4)
        br = QHBoxLayout()
        br.setSpacing(8)
        br.addWidget(QLabel('Iterations', bw))
        self.badIterationsSpin = QSpinBox(bw)
        self.badIterationsSpin.setObjectName('normBadPixelIterationsSpinBox')
        self.badIterationsSpin.setRange(*D.BAD_PIXEL_ITERATIONS)
        self.badIterationsSpin.setKeyboardTracking(False)        # one reduction per value, not per keystroke
        addendumtip.tip(self.badIterationsSpin, 'Iterations of the whole-frame bad-pixel pass; 0 is off (the '
                                                'default).', 'exp.norm.bad-pixels')
        self.badIterationsSpin.valueChanged.connect(lambda n: self._changed(bad_pixel_iterations=n))
        br.addWidget(self.badIterationsSpin)
        br.addSpacing(16)
        br.addWidget(QLabel('Factor', bw))
        self.badFactorSpin = QSpinBox(bw)
        self.badFactorSpin.setObjectName('normBadPixelFactorSpinBox')
        self.badFactorSpin.setRange(*D.BAD_PIXEL_FACTORS)
        self.badFactorSpin.setKeyboardTracking(False)
        addendumtip.tip(self.badFactorSpin, 'The bad-pixel threshold\'s multiplier: a larger factor replaces fewer '
                                            'pixels.', 'exp.norm.bad-pixels')
        self.badFactorSpin.valueChanged.connect(lambda f: self._changed(bad_pixel_factor=f))
        br.addWidget(self.badFactorSpin)
        br.addStretch(1)
        bv.addLayout(br)
        bv.addWidget(_note('Each iteration replaces a pixel far above its four neighbours by their mean. Below factor '
                           '10 it can take real signal on sparse frames; for reflectivity, its own ROI pass is the '
                           'better choice.', bw))
        g.addWidget(bw, 2, 1)

        g.addWidget(_key('Rate correction', w), 3, 0)
        rate = _note('Camserver\'s, made as it writes each frame: nothing to set.', w)
        rate.setObjectName('normRateCorrectionLabel')
        g.addWidget(rate, 3, 1)
        g.setRowStretch(4, 1)
        g.setColumnStretch(1, 1)
        return w

    # ---- the SDD/Vortex tab ----

    def _vortex_tab(self):
        w = QWidget()
        w.setObjectName('normVortexTab')
        g = QGridLayout(w)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(16)
        g.setVerticalSpacing(10)
        g.addWidget(_note('Every experiment corrects its Vortex spectra this way.', w), 0, 0, 1, 2)

        g.addWidget(_key('Dead time', w), 1, 0)
        dw = QWidget(w)
        dv = QVBoxLayout(dw)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(4)
        dr = QHBoxLayout()
        dr.setSpacing(16)
        self.deadGroup = QButtonGroup(self)
        self.deadButtons = {}
        for key in D.DEAD_TIMES:
            b = QRadioButton(D.DEAD_TIME_LABELS[key], dw)
            b.setObjectName(DEAD_NAMES[key])
            addendumtip.tip(b, DEAD_TIPS[key], 'exp.norm.vortex')
            self.deadGroup.addButton(b)
            self.deadButtons[key] = b
            dr.addWidget(b)
            b.toggled.connect(lambda on, k=key: on and self._changed(dead_time=k))
        dr.addStretch(1)
        dv.addLayout(dr)
        dv.addWidget(_note('Each spectrum times its real time over its live time (#@CTIME). The seven-element '
                           'Xspress3 corrects its own dead time, so its two times are equal and the factor is 1. '
                           'The one model so far.', dw))
        g.addWidget(dw, 1, 1)

        g.addWidget(_key('Slow points', w), 2, 0)          # #936: EXAFS's treatment, each an option (the owner)
        self.slowPoints = QCheckBox('Leave out the points whose Monc counted below 2000 counts/s', w)
        self.slowPoints.setObjectName('normSlowPointsCheckBox')
        addendumtip.tip(self.slowPoints, 'A point with the beam off or slow is left out and said, as EXAFS does.',
                        'exp.norm.vortex')
        self.slowPoints.toggled.connect(lambda on: self._changed(slow_points_out=on))
        g.addWidget(self.slowPoints, 2, 1)
        g.addWidget(_key('Empty window', w), 3, 0)
        self.emptyWindow = QCheckBox("Give a window with no count one count's error", w)
        self.emptyWindow.setObjectName('normEmptyWindowCheckBox')
        addendumtip.tip(self.emptyWindow, "An empty window's error is one count's, as EXAFS gives it, not 0.",
                        'exp.norm.vortex')
        self.emptyWindow.toggled.connect(lambda on: self._changed(empty_window_one_count=on))
        g.addWidget(self.emptyWindow, 3, 1)
        g.setRowStretch(4, 1)
        g.setColumnStretch(1, 1)
        return w

    # ---- the value ----

    def value(self):
        """The value on show (``expgui.divide.value_of``)."""
        return dict(self._value)

    def set_value(self, value, emit=False):
        """Show ``value`` (None: the default); ``emit``: say it. The flat field shows the reading the value gives now
        (``divide.flat_field_exact``: at the default, the old GUI's preference, which a note then names where it
        reads frames as stored)."""
        self._value = D.value_of(value)
        widgets = (list(self.byButtons.values()) + [self.gainMonc, self.gainMonp] + list(self.flatButtons.values())
                   + [self.badIterationsSpin, self.badFactorSpin] + list(self.deadButtons.values())
                   + [self.photonsDark, self.slowPoints, self.emptyWindow])
        for wdg in widgets:
            wdg.blockSignals(True)
        self.byButtons[self._value['by']].setChecked(True)
        self.gainMonc.setChecked(self._value['gain'])
        self.gainMonp.setChecked(self._value['gain_monp'] and self.gainMonp.isEnabled())
        self.flatButtons[D.flat_field_exact(self._value)].setChecked(True)
        self.badIterationsSpin.setValue(self._value['bad_pixel_iterations'])
        self.badFactorSpin.setValue(self._value['bad_pixel_factor'])
        self.deadButtons[self._value['dead_time']].setChecked(True)
        self.photonsDark.setChecked(self._value['photons_dark'])
        self.slowPoints.setChecked(self._value['slow_points_out'])
        self.emptyWindow.setChecked(self._value['empty_window_one_count'])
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
        """Restore defaults: what every experiment divides by and the gains, the monitor rule (#961 batch C), the
        Pilatus tab's flat field (the default reading) and bad-pixel pass (off), the SDD/Vortex tab's dead time; the
        absorbers' switch, the absorbers badge's, and the Absorbers dialog's calibrated foils as they are."""
        self.set_value(dict(D.DEFAULT, absorbers=self._value['absorbers'],
                            calibrated_foils=self._value['calibrated_foils']), emit=True)
        self._rule_changed(MR.DEFAULT)

    # ---- the monitor rule (#961 batch C): the preference monitor_doubt, apart from the value ----

    def monitor_rule(self):
        """The monitor rule on show, whole (``expgui.monitorrule.value_of``)."""
        return dict(self._rule)

    def set_monitor_rule(self, rule):
        """Show the monitor rule ``rule`` (the preference's dict; None or {}: the defaults) without saying it."""
        self._rule = MR.value_of(rule)
        self.ruleLevelCombo.blockSignals(True)
        self.ruleLevelCombo.setCurrentIndex(max(0, self.ruleLevelCombo.findData(self._rule['level'])))
        self.ruleLevelCombo.blockSignals(False)
        self.ruleTestsLabel.setText(MR.tests_text(self._rule))
        if not self.ruleDialog.isVisible():
            self.ruleDialog.set_rule(self._rule)

    def open_rule_dialog(self):
        """Tests and thresholds…: the rule's tests and thresholds as they are now; OK applies them."""
        self.ruleDialog.set_rule(self._rule)
        self.ruleDialog.show()
        self.ruleDialog.raise_()
        self.ruleDialog.activateWindow()

    def _rule_changed(self, rule):
        new = MR.value_of(rule)
        if new == self._rule:
            return
        self.set_monitor_rule(new)
        self.monitorRuleChanged.emit(self.monitor_rule())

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
        """What follows the value: the Monc gain tick live for Monc only; the bad-pixel factor greyed while the pass
        is off, where the value holds it at its default (``divide.value_of``); the note on the old GUI's preference
        where the default flat field follows it and that reads frames as stored, else the line that says what the
        default reads and why (``flat_default_text``, #961 batch C)."""
        by = self._value['by']
        self.gainMonc.setEnabled(by == 'Monc')
        self.photonsDark.setEnabled(by == 'photons')       # #936: it matters per incident photon only
        self.badFactorSpin.blockSignals(True)
        self.badFactorSpin.setValue(self._value['bad_pixel_factor'])
        self.badFactorSpin.blockSignals(False)
        self.badFactorSpin.setEnabled(self._value['bad_pixel_iterations'] > 0)
        self.flatLegacyNote.setVisible(self._value['flat_field'] is None and not images.FLAT_FIELD_EXACT)
        text = flat_default_text(self._value)          # one of the two notes always says what the default reads
        self.flatDefaultNote.setText(text)
        self.flatDefaultNote.setVisible(bool(text))

    def _changed(self, **kw):
        new = D.value_of(dict(self._value, **kw))
        if new == self._value:
            return
        self._value = new
        self._enable()
        self.valueChanged.emit(self.value())
