"""The MCA tab's Data strip (#738 Task 3, B1a; the owner's spec of 2026-12-17: "Normalisation, calibration, element ticks
and the MCA monitor rule live in a Data strip above all MCA sub-tabs"). One row above the sub-tabs, so the data
choices are in view on Spectra, Fit setup and the rest: the detector elements summed, the monitor the spectra are
divided by, the energy calibration, the MCA's own monitor rule, and (shown, not set here) the absorber model.

``McaDataStrip`` reads and writes the presets' ``strip.*`` rows (``lss_core.fitcore.presets``) in their stored form:
the elements and the calibration as #771's "from file" or pinned (``{'mode': 'file'}``, ``{'mode': 'pinned', 'value':
v}``), the normalisation as its name, the monitor rule as its level 0 to 3.

- ``values() -> dict`` (keys ``elements``, ``normalise``, ``calibration``, ``monitor_rule``) and ``set_values(d)``;
- ``changed()``: a value changed (by the user, or by ``set_values``);
- ``elementsChosen(list)``: the user picked the elements summed ([]: all, from the file);
- ``set_file_facts(facts)`` (a ``pinned.FileFacts``): which elements the file has, and whether a pinned value fits;
- ``absorbers_text(str)``: the absorber model shown, with a link to Preferences (``absorbersClicked()``);
- ``elements_choice(ticked, available)``: ticks as a choice is stored, all or none ticked being all ([]).

The window hands it its own normalisation and calibration widgets (``adopt``), so everything that read them before
reads them still; built alone (a test, a later window) it makes its own, with the same object names. No import of
the main window.
"""
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                             QWidget)

from views import addendumtip

KEY = 'mca.data-strip'                 # the Addendum's one entry for the strip (rule 9)
NORMALISE = ('Monc', 'Monc Photons', 'Monb', 'Mond', 'None')
FROM_FILE, PINNED = 'from file', 'pinned'
N_ELEMENTS = 7


def elements_choice(ticked, available):
    """The elements ``ticked`` of the ``available`` ones as a choice is stored (the preference ``mca_channels``, a
    file's own choice): every one ticked, or none, is all ([]); a tick of an element not available is left out. The one
    rule of the Data strip's ticks and Fit setup's "Default for new files" (m01 a2)."""
    avail = set(int(k) for k in available)
    chosen = [int(k) for k in ticked if int(k) in avail]
    return [] if not chosen or set(chosen) == avail else chosen


def _level_names():
    """The monitor rule's levels, 0 to 3, by their names (``lss_core.exafs.MONC_LEVELS``: none, steps, drifts,
    strict)."""
    try:
        from lss_core import exafs
        return [(k, '%d %s' % (k, v['name'])) for k, v in sorted(exafs.MONC_LEVELS.items())]
    except Exception:                  # noqa: BLE001 (the names only label the combo)
        return [(k, str(k)) for k in range(4)]


def _text(v):
    """A number as typed back into a field: its shortest exact form."""
    return repr(float(v)) if float(v) != int(float(v)) else str(int(float(v)))


class McaDataStrip(QWidget):
    changed = pyqtSignal()
    elementsChosen = pyqtSignal(list)
    absorbersClicked = pyqtSignal()

    def __init__(self, parent=None, adopt=None):
        """``adopt``: the window's own widgets to take in, by role: 'norm' (the normalisation combo), 'norm_label',
        'calib_check' (ticked: the file's calibration), 'con', 'lin', 'qua' (the three fields) and 'calib_labels' (the
        '+' and 'x+' between them). Missing ones are made here."""
        super().__init__(parent)
        self.setObjectName('mcaDataStrip')
        a = dict(adopt or {})
        self._quiet = False
        self.facts = None
        self._calib_on = None        # the detector a pinned calibration was pinned on (#771: kept with it)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        # three short rows, so that the strip never widens the plots' pane: the elements; the normalisation and the
        # calibration; the monitor rule and the absorbers (wrapped)
        top, low, last = QHBoxLayout(), QHBoxLayout(), QHBoxLayout()
        for r in (top, low, last):
            r.setSpacing(4)
            v.addLayout(r)
        # the elements summed: seven ticks, All, Centre, and whether the file's choice or a pinned one
        self.elementsGroup = QWidget(self)
        self.elementsGroup.setObjectName('mcaDataElementsGroup')
        eh = QHBoxLayout(self.elementsGroup)
        eh.setContentsMargins(0, 0, 0, 0)
        eh.setSpacing(4)
        lab = QLabel('elements', self.elementsGroup)
        eh.addWidget(lab)
        self.elementBoxes = []
        for k in range(1, N_ELEMENTS + 1):
            b = QCheckBox(str(k), self.elementsGroup)
            b.setObjectName('mcaElement%dCheckBox' % k)
            b.setChecked(True)                                # from file: every element the file has
            addendumtip.tip(b, 'Puts detector element %d in the sums and fits.' % k, 'mca.element-%d' % k)
            b.toggled.connect(self._ticked)
            eh.addWidget(b)
            self.elementBoxes.append(b)
        self.allButton = QPushButton('All', self.elementsGroup)
        self.allButton.setObjectName('mcaElementsAllPushButton')
        addendumtip.tip(self.allButton, 'Sums every element the file has (EXAFS).', KEY)
        self.allButton.clicked.connect(lambda _c=False: self._pick([]))
        self.centreButton = QPushButton('Centre', self.elementsGroup)
        self.centreButton.setObjectName('mcaElementsCentrePushButton')
        addendumtip.tip(self.centreButton, 'The central element only, element 1 (XFNTR).', KEY)
        self.centreButton.clicked.connect(lambda _c=False: self._pick([1]))
        self.elementsMode = QComboBox(self.elementsGroup)
        self.elementsMode.setObjectName('mcaElementsModeComboBox')
        self.elementsMode.addItems([FROM_FILE, PINNED])
        addendumtip.tip(self.elementsMode, 'From file: every element the file has; pinned: the ticked ones.', KEY)
        self.elementsMode.currentIndexChanged.connect(self._mode_picked)
        for w in (self.allButton, self.centreButton, self.elementsMode):
            eh.addWidget(w)
        top.addWidget(self.elementsGroup)
        self._top = top
        top.addStretch(1)
        # the normalisation
        self.normLabel = a.get('norm_label') or QLabel('normalise', self)
        if a.get('norm_label') is not None:
            self.normLabel.setText('normalise')
        self.norm = a.get('norm')
        if self.norm is None:
            self.norm = QComboBox(self)
            self.norm.setObjectName('mcaNormComboBox')
            self.norm.addItems(NORMALISE)
            addendumtip.tip(self.norm, 'The monitor the spectra are divided by, or None for raw counts.',
                            'mca.normalize')
        self.norm.currentIndexChanged.connect(self._edited)
        low.addWidget(self.normLabel)
        low.addWidget(self.norm)
        # the calibration: the file's (#@CALIB), or three numbers typed (pinned)
        cal = QLabel('calibration', self)
        low.addWidget(cal)
        self.calibCheck = a.get('calib_check')
        if self.calibCheck is None:
            self.calibCheck = QCheckBox(self)
            self.calibCheck.setObjectName('mcaCalibCheckBox')
            self.calibCheck.setChecked(True)
        self.calibCheck.setText(FROM_FILE)
        addendumtip.tip(self.calibCheck, "Ticked: each spectrum's own calibration; unticked: the three numbers typed.",
                        KEY)
        self.calibCheck.toggled.connect(self._calib_mode)
        low.addWidget(self.calibCheck)
        self.calibFields = []
        labels = list(a.get('calib_labels') or [])
        for k, (role, name, default) in enumerate((('con', 'mcaCalibConLineEdit', '0'),
                                                   ('lin', 'mcaCalibLinLineEdit', '1'),
                                                   ('qua', 'mcaCalibQuaLineEdit', '0'))):
            f = a.get(role)
            if f is None:
                f = QLineEdit(default, self)
                f.setObjectName(name)
                f.setMaximumWidth(70)
            f.editingFinished.connect(self._typed)
            low.addWidget(f)
            self.calibFields.append(f)
            if k < 2:
                sep = labels[k] if k < len(labels) else QLabel(('+', 'x+')[k], self)
                low.addWidget(sep)
        tail = labels[2] if len(labels) > 2 else QLabel('x²', self)
        low.addWidget(tail)
        low.addStretch(1)
        # the MCA's own monitor rule: its level
        rl = QLabel('monitor rule (MCA)', self)
        last.addWidget(rl)
        self.monitorRule = QComboBox(self)
        self.monitorRule.setObjectName('mcaMonitorRuleComboBox')
        for k, name in _level_names():
            self.monitorRule.addItem(name, k)
        self.monitorRule.setCurrentIndex(1)
        addendumtip.tip(self.monitorRule, 'Which monitor-doubt tests leave MCA points out, for Sum All and Fit lines.',
                        KEY)
        self.monitorRule.currentIndexChanged.connect(self._edited)
        last.addWidget(self.monitorRule)
        # the absorber model, shown: it is a setting of the whole window (reflectivity's too), set in Preferences
        self.absorbers = QLabel(self)
        self.absorbers.setObjectName('mcaAbsorbersLabel')
        self.absorbers.setWordWrap(True)
        self.absorbers.linkActivated.connect(lambda _l: self.absorbersClicked.emit())
        addendumtip.tip(self.absorbers, 'The absorber model in use; Preferences sets it, for every tab.', KEY)
        last.addWidget(self.absorbers, 1)
        # a pinned value that does not fit this file: said here, the fit goes on with it
        self.misfit = QLabel(self)
        self.misfit.setObjectName('mcaDataStripMisfitLabel')
        self.misfit.setStyleSheet('color: #b35c00;')
        self.misfit.setWordWrap(True)
        self.misfit.hide()
        v.addWidget(self.misfit)
        # while Fit lines runs (the owner's answer on #743): the strip greyed, saying so (set_locked). The message
        # floats over the strip's top right, in no layout: shown or hidden it never changes the strip's size, so the
        # plots below are neither resized nor redrawn (in a row of the strip it resized the Fit check's canvas at
        # each Fit lines start and end, and that redraw fell between Play's steps; main's run after #784)
        self.lockLabel = QLabel(self)
        self.lockLabel.setObjectName('mcaDataStripLockLabel')
        self.lockLabel.setStyleSheet('color: #b35c00; font-weight: bold;')
        self.lockLabel.setAutoFillBackground(True)
        self.lockLabel.hide()
        self._unlocked = None
        self.absorbers_text('')
        self._calib_mode(self.calibCheck.isChecked(), emit=False)

    def add_control(self, widget):
        """A further data control at the end of the elements' row, before its stretch: the slot of #766's "align the
        elements before summing" (the owner, 2026-12-17), whose row comes with the fit code's alignment."""
        self._top.insertWidget(self._top.count() - 1, widget)

    def set_locked(self, text='fitting… (Stop to change)'):
        """Grey the strip's controls while Fit lines runs, saying ``text`` (None: give them back as they were). The
        owner's answer on #743, 2026-12-17: the Data strip is locked until the run ends or is stopped."""
        lab = self.lockLabel
        if text:
            if self._unlocked is None:            # the states to give back (a calibration field is off on the file's)
                self._unlocked = [(w, w.isEnabled()) for w in self.children()
                                  if isinstance(w, QWidget) and w not in (lab, self.misfit)]
            for w, _on in self._unlocked:
                w.setEnabled(False)
        elif self._unlocked is not None:
            for w, on in self._unlocked:
                w.setEnabled(on)
            self._unlocked = None
        lab.setText(text or '')
        lab.setVisible(bool(text))
        self._place_lock()

    def _place_lock(self):
        """The lock's message at the strip's top right, over it (in no layout)."""
        lab = self.lockLabel
        if lab.isHidden():
            return
        lab.adjustSize()
        lab.move(max(0, self.width() - lab.width() - 4), 0)
        lab.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_lock()

    def locked(self):
        lab = self.lockLabel
        return lab.text() if not lab.isHidden() and lab.text() else None

    # ---- values

    def values(self):
        """The strip's values as the presets' ``strip.*`` rows store them."""
        ticked = [k for k, b in enumerate(self.elementBoxes, 1) if b.isChecked()]
        if self.elementsMode.currentText() == PINNED and ticked:
            elements = {'mode': 'pinned', 'value': ','.join(str(k) for k in ticked)}
        else:
            elements = {'mode': 'file'}
        if self.calibCheck.isChecked():
            calibration = {'mode': 'file'}
        else:
            calibration = {'mode': 'pinned', 'value': ', '.join(f.text().strip() or '0' for f in self.calibFields)}
            if self._calib_on:
                calibration['detector_id'] = self._calib_on
        level = self.monitorRule.currentData()
        return dict(elements=elements, normalise=str(self.norm.currentText()), calibration=calibration,
                    monitor_rule=int(level) if level is not None else 1)

    def set_values(self, d):
        """Show the stored values ``d`` (any of the four keys). The window's own widgets taken in react as to a user's
        change (the spectra drawn again); ``elementsChosen`` and ``changed`` are emitted once."""
        before = self.values()
        self._quiet = True
        try:
            if 'elements' in d:
                self._show_elements(d['elements'])
            if 'normalise' in d:
                k = self.norm.findText(str(d['normalise']))
                if k < 0:
                    raise ValueError('normalise %r: use one of %s' % (d['normalise'], ', '.join(NORMALISE)))
                self.norm.setCurrentIndex(k)
            if 'calibration' in d:
                self._show_calibration(d['calibration'])
            if 'monitor_rule' in d:
                k = self.monitorRule.findData(int(d['monitor_rule']))
                if k < 0:
                    raise ValueError('monitor rule %r: a level from 0 to 3' % (d['monitor_rule'],))
                self.monitorRule.setCurrentIndex(k)
        finally:
            self._quiet = False
        after = self.values()
        if after['elements'] != before['elements']:
            self.elementsChosen.emit(self._chosen())
        if after != before:
            self._check_misfit()
            self.changed.emit()

    def _show_elements(self, stored):
        from lss_core.fitcore import pinned
        if pinned.mode(stored) == 'pinned':
            nums = {int(float(t)) for t in str(pinned.value_of(stored)).replace(';', ',').split(',') if t.strip()}
            for k, b in enumerate(self.elementBoxes, 1):
                b.setChecked(k in nums)
            self.elementsMode.setCurrentIndex(1)
        else:
            for b in self.elementBoxes:
                b.setChecked(b.isEnabled())
            self.elementsMode.setCurrentIndex(0)

    def _show_calibration(self, stored):
        from lss_core.fitcore import pinned
        if pinned.mode(stored) == 'pinned':
            nums = [t.strip() for t in str(pinned.value_of(stored)).split(',')]
            if len(nums) != 3:
                raise ValueError('calibration %r: three numbers (constant, linear, quadratic)' % (stored,))
            for f, t in zip(self.calibFields, nums):
                f.setText(_text(t))
            self.calibCheck.setChecked(False)
            self._calib_on = stored.get('detector_id') if isinstance(stored, dict) else None
        else:
            self.calibCheck.setChecked(True)
        self._calib_mode(self.calibCheck.isChecked(), emit=False)

    def show_elements(self, chosen, available):
        """The window's elements now: ``chosen`` ([]: all) of the ``available`` ones (the file's), shown without
        emitting anything."""
        self._quiet = True
        try:
            avail = set(int(e) for e in available)
            for k, b in enumerate(self.elementBoxes, 1):
                b.setEnabled(k in avail)
                b.setChecked(k in avail and (not chosen or k in chosen))
            self.elementsMode.setCurrentIndex(1 if chosen and set(chosen) != avail else 0)
        finally:
            self._quiet = False

    def set_file_facts(self, facts):
        """What the window knows of the file in hand (``pinned.FileFacts``): the elements it has (the others' ticks are
        off and disabled), and the facts a pinned value is checked against."""
        self.facts = facts
        if facts is not None and facts.elements_present:
            have = set(int(e) for e in facts.elements_present)
            self._quiet = True
            try:
                for k, b in enumerate(self.elementBoxes, 1):
                    b.setEnabled(k in have)
                    if k not in have:
                        b.setChecked(False)
            finally:
                self._quiet = False
        self._check_misfit()

    def absorbers_text(self, text):
        """The absorber model in use, shown with a link to Preferences (it is set there, for every tab)."""
        self.absorbers.setText('· absorbers: %s (<a href="prefs">Preferences</a>)' % (text or 'as Preferences hold'))

    def misfits(self):
        """Why each pinned value does not fit the file in hand ({key: reason}), from ``pinned.misfit``."""
        from lss_core.fitcore import pinned, presets
        rows = {o.path: o for o in presets.OPTIONS}
        out = {}
        vals = self.values()
        for key in ('elements', 'calibration'):
            why = pinned.misfit(rows['strip.' + key], vals[key], self.facts) if self.facts is not None else None
            if why:
                out[key] = why
        return out

    # ---- events

    def _chosen(self):
        ticked = [k for k, b in enumerate(self.elementBoxes, 1) if b.isChecked() and b.isEnabled()]
        return ticked if self.elementsMode.currentText() == PINNED else []

    def _ticked(self, _on=False):
        if self._quiet:
            return
        self._quiet = True
        self.elementsMode.setCurrentIndex(1)              # a tick is a choice of the user's: pinned
        self._quiet = False
        self.elementsChosen.emit(self._chosen())
        self._edited()

    def _pick(self, chosen):
        if chosen:
            self._show_elements({'mode': 'pinned', 'value': ','.join(str(k) for k in chosen)})
        else:
            self._quiet = True
            self._show_elements({'mode': 'file'})
            self._quiet = False
        self.elementsChosen.emit(self._chosen())
        self._edited()

    def _mode_picked(self, _i=0):
        if self._quiet:
            return
        if self.elementsMode.currentText() == FROM_FILE:
            self._pick([])

    def _calib_mode(self, from_file, emit=True):
        for f in self.calibFields:
            f.setEnabled(not from_file)
        if emit and not self._quiet:
            self._pinned_here()
            self._edited()

    def _pinned_here(self):
        """The user pinned the calibration (or typed into it): it is pinned on the detector in hand."""
        if not self.calibCheck.isChecked():
            self._calib_on = (getattr(self.facts, 'detector_id', '') or None) if self.facts is not None else None

    def _typed(self):
        if not self._quiet:
            self._pinned_here()
            self._edited()

    def _edited(self, *_):
        if self._quiet:
            return
        self._check_misfit()
        self.changed.emit()

    def _check_misfit(self):
        why = self.misfits()
        self.misfit.setText('; '.join('%s: %s' % (k, w) for k, w in why.items()))
        self.misfit.setVisible(bool(why))
