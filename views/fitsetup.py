"""The MCA tab's Fit setup sub-tab (#738, B1b of its plan; the owner's spec of 2026-12-17,
docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md), built from the presets' table
(``lss_core.fitcore.presets.OPTIONS``).

Left, the controls: the preset bar (the built-ins, the user's presets, Custom; Save as, Rename, Delete), the line
saying what changed, the model line, then one folding part per ``presets.TABS`` entry but the Data strip's, each with
its main rows and an Advanced fold for the rest, a "show all Advanced" tick, the last fit's result, Save to workbook
and Fit lines. Right, ``previewHost`` and in it ``previews`` (views/fitpreviews.py, #738 Task 7a), which follow the
tab's settings; on a portrait screen below the controls (``portrait_screen``). Target has its row (``target.family``,
from file or pinned) and the family the fit guesses today beside it; Inputs is not built from rows (the file's beam,
edge, dead-time factors, live time and count rates, shown; the overrides greyed until A2). Corrections shows, beside
the pile-up rows, whether the next Fit lines corrects the files in hand and the scan's own tau (#421's per-scan
check). Since #738 Task 5b this tab is the one home of the MCA fit options: the older Fit options panel
(views/mcapresetpanel.py) is gone, and its live notes are here: what Fit lines leaves out of these settings
(``mcapresets.support``), a row greyed until the tick it sits under is ticked, and the rate law named.

The tab holds the preset it was set to (``set_preset``) and builds the preset now from its controls (``preset()``):
an edit compares the two (``mcapresets.changed_rows``) and shows Custom or the preset's name again. It never imports
mainwindow; the window wires it (#738 Task 5). Signals: ``presetChanged`` (a preset chosen in the combo, saved,
renamed or deleted), ``settingsChanged`` (any row edited or a preset chosen; ``lastEdited()`` names the row, None
for a preset chosen), ``editingFinished(path)`` (a typed field's editing finished), ``userPresetsChanged(dict)``
(the store after Save as, Rename or Delete; the window takes the tab's preset with it: Save and Rename keep the
settings on show, Delete sets the start preset), ``defaultElementsChosen(list)`` (Checks and output's "Default for new
files" ticked, m01 a2: the preference mca_channels, which ``set_default_elements`` shows; no row of the preset).
``set_locked(text)`` greys the controls while Fit lines runs (the
owner's answer on #743: locked until it ends) and pauses the previews. Its words to the user go
to ``set_notify``'s callable (the window's Messages pane), else to a message box.
"""
import copy
import os

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from lss_core import mcapresets
from lss_core.fitcore import pinned as pinning
from lss_core.fitcore import presets as P
from views import addendumtip
from views import mcapresettips
from views.collapsible import Collapsible
from views.fitpreviews import FitPreviews
from views.fitsetupcontrols import (FIT_LINES, RUNG0_REASON, RUNG0_UNREAD, RUNG0_UNREAD_BY_NATURE, TWO_MODELS,
                                    acts_words, control_for)
from views.mcadatastrip import N_ELEMENTS, elements_choice

KEY = 'mca.fit-setup'                     # the tab's own entry; each part has 'mca.fit-setup.<part>' (rule 9)
CUSTOM = 'Custom'
LOCKED = 'fitting… (Stop to change)'
INPUTS_WAITS = 'engine (A2)'
NO_RESULT = 'not fitted yet'
# a row greyed while the tick it sits under is off (the Fit options panel's rule, #636): row -> its ticks
PARENTS = {'line.tail.held': ('line.tail.on',), 'line.step.held': ('line.step.on',),
           'background.scatter.elastic': ('background.scatter.on',),
           'background.scatter.compton': ('background.scatter.on',),
           'background.scatter.rate_blur': ('background.scatter.on',),
           'background.scatter.detector': ('background.scatter.on', 'background.scatter.rate_blur'),
           'background.scatter.law_file': ('background.scatter.on', 'background.scatter.rate_blur'),
           'corrections.sigma_tau_us': ('corrections.tau_us',)}
PILEUP_WANTED = {True: 'the next Fit lines corrects these files', False: 'these files are not corrected'}
PART_TIPS = {
    'preset': 'The preset, the fitting code and what runs beside it.',
    'target': 'The element and line family fitted.',
    'family': "The line family's other lines.",
    'window': 'The energy range fitted.',
    'inputs': "The file's beam, edge, dead-time factors, live time and count rates.",
    'peaks': "The peaks looked for and their centres.",
    'line': "The line's shape: core, tail and step.",
    'width': "Where the line's width comes from.",
    'escape': 'The Si escape peaks.',
    'scatter': 'The elastic and Compton scatter held under the line.',
    'background': 'The background under the line.',
    'corrections': 'Dead time and pile-up.',
    'statistics': 'Weights, the recommender and the tests on each point.',
    'checks': 'The main result, the per-element fits and the Fit check.',
}
# m01 a2 (the owner, 2026-12-20): Checks and output's row "Default for new files", under Per-element fits. It shows and
# sets the preference mca_channels through the window (``defaultElementsChosen``); it is no row of the presets' table,
# so no preset, "changed from" mark or preset text sees it
DEFAULT_ELEMENTS = 'Default for new files'
DEFAULT_ELEMENTS_KEY = 'mca.fit-setup.default-elements'
DEFAULT_ELEMENTS_TIP = ("The detector elements a newly opened file starts with when its workbook holds no choice of its "
                        "own; this file's own ticks are in the Data strip.")


def part_key(tab):
    return '%s.%s' % (KEY, tab)


def portrait_screen(widget=None):
    """True on a screen taller than wide (``LSS_TEST_SCREEN=portrait`` says so in tests): the previews then go below
    the controls (the spec's portrait layout)."""
    want = os.environ.get('LSS_TEST_SCREEN', '').strip().lower()
    if want == 'portrait':
        return True
    if want:
        return False
    from PyQt5.QtWidgets import QApplication
    scr = (widget.screen() if widget is not None and hasattr(widget, 'screen') else None) or \
        QApplication.primaryScreen()
    if scr is None:
        return False
    g = scr.availableGeometry()
    return g.height() > g.width()


def _law_words(p):
    """The rate blur's law in words: the law file the preset names (fitcore uses it where a detector is named too),
    else the detector's shipped one, else that no law ships (fitcore.presets.DETECTORS empty)."""
    sc = p['background']['scatter']
    if sc.get('law_file'):
        return mcapresettips.LAW_FILE % sc['law_file']
    if sc.get('detector') in (mcapresets.DETECTORS or ()):
        return mcapresettips.LAW_DETECTOR % sc['detector']
    return '' if mcapresets.DETECTORS else mcapresettips.NO_LAW


class FitSetupTab(QWidget):
    presetChanged = pyqtSignal()
    settingsChanged = pyqtSignal()
    editingFinished = pyqtSignal(str)
    userPresetsChanged = pyqtSignal(dict)
    defaultElementsChosen = pyqtSignal(list)

    def __init__(self, parent=None, store=None):
        """``store``: the user's presets, name -> preset (``mcapresets.save_user``'s)."""
        super().__init__(parent)
        self.setObjectName('mcaFitSetup')
        self._store = dict(store or {})
        self._base = P.built_in(mcapresets.start_id())
        self._rest = copy.deepcopy(self._base)
        self._base_label = P.LABELS[self._base['meta']['id']]
        self._controls = {}
        self._labels = {}                     # row -> its label, whose words follow the preset's fit.model
        self._model = TWO_MODELS              # the model the labels say (``_follow_model``)
        self._parts = {}
        self._folds = []
        self._facts = None
        self._locked = None
        self._notify = None
        self._last = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setObjectName('fitSetupSplitter')
        outer.addWidget(self.splitter)
        left = QWidget(self.splitter)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.lockLabel = QLabel(LOCKED, left)
        self.lockLabel.setObjectName('fitSetupLockLabel')
        self.lockLabel.setStyleSheet('color: #b35c00; font-weight: bold;')
        self.lockLabel.hide()
        lv.addWidget(self.lockLabel)
        self.controlsBox = QWidget(left)
        cv = QVBoxLayout(self.controlsBox)
        cv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(self.controlsBox, 1)
        self._preset_bar(cv)
        self.fallbackLabel = QLabel(self.controlsBox)
        self.fallbackLabel.setObjectName('fitSetupFallbackLabel')
        self.fallbackLabel.setWordWrap(True)
        self.fallbackLabel.setStyleSheet('color: #b35c00;')
        addendumtip.tip(self.fallbackLabel, 'What Fit lines leaves out of these settings, and why.', KEY)
        self.fallbackLabel.hide()
        cv.addWidget(self.fallbackLabel)
        self.modelLabel = QLabel(self.controlsBox)
        self.modelLabel.setObjectName('fitSetupModelLabel')
        self.modelLabel.setWordWrap(True)
        self.modelLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.modelLabel, 'What the last Fit lines run used, with what it could not do as asked.', KEY)
        cv.addWidget(self.modelLabel)
        self.showAllAdvanced = QCheckBox('show all Advanced', self.controlsBox)
        self.showAllAdvanced.setObjectName('fitSetupShowAllAdvancedCheckBox')
        addendumtip.tip(self.showAllAdvanced, "Opens every part's Advanced fold.", KEY)
        self.showAllAdvanced.toggled.connect(self.show_all_advanced)
        cv.addWidget(self.showAllAdvanced)
        scroll = QScrollArea(self.controlsBox)
        scroll.setObjectName('fitSetupScrollArea')
        scroll.setWidgetResizable(True)
        body = QWidget(scroll)
        bv = QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 4, 0)
        for tab in P.TABS:
            if tab != 'strip':
                bv.addWidget(self._part(tab, body))
        bv.addStretch(1)
        scroll.setWidget(body)
        cv.addWidget(scroll, 1)
        self.resultLabel = QLabel(NO_RESULT, left)
        self.resultLabel.setObjectName('fitSetupResultLabel')
        self.resultLabel.setWordWrap(True)
        self.resultLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.resultLabel, 'The last fit of the sum and of each spectrum; also in the Messages pane.', KEY)
        lv.addWidget(self.resultLabel)
        buttons = QHBoxLayout()
        # outside the controls, so that it stays usable while they are locked: it reads "Stop fitting" then
        self.fitLinesButton = QPushButton('Fit lines', left)
        self.fitLinesButton.setObjectName('fitSetupFitLinesPushButton')
        addendumtip.tip(self.fitLinesButton, 'Fits the selected scans with these settings.', KEY)
        buttons.addWidget(self.fitLinesButton, 1)
        self.saveWorkbookButton = QPushButton('Save to workbook', left)
        self.saveWorkbookButton.setObjectName('fitSetupSaveWorkbookPushButton')
        addendumtip.tip(self.saveWorkbookButton, "Saves the last fit into this SPEC file's workbook, as the MCA tab's "
                                                 "Save button does.", KEY)
        buttons.addWidget(self.saveWorkbookButton)
        lv.addLayout(buttons)
        self.previewHost = QWidget(self.splitter)
        self.previewHost.setObjectName('fitSetupPreviewHost')
        hv = QVBoxLayout(self.previewHost)
        hv.setContentsMargins(0, 0, 0, 0)
        self.previews = FitPreviews(self.previewHost)
        hv.addWidget(self.previews)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 2)
        self.set_resolved(None, None)
        self.set_preset(self._base)
        self.previews.attach(self)
        self.set_portrait(portrait_screen())

    # ---------------------------------------------------------------- building
    def _preset_bar(self, cv):
        row = QHBoxLayout()
        row.addWidget(QLabel('Preset', self.controlsBox))
        self.presetCombo = QComboBox(self.controlsBox)
        self.presetCombo.setObjectName('fitSetupPresetComboBox')
        addendumtip.tip(self.presetCombo, 'Sets every control on this tab and in the Data strip.', part_key('preset'))
        self.presetCombo.activated.connect(self._chosen)
        row.addWidget(self.presetCombo)
        self.changedLabel = QLabel(self.controlsBox)
        self.changedLabel.setObjectName('fitSetupChangedLabel')
        self.changedLabel.setWordWrap(True)
        row.addWidget(self.changedLabel, 1)
        for attr, text, name, tip, slot in (
                ('saveButton', 'Save as…', 'fitSetupSaveAsPushButton', 'Keeps these settings as a preset of yours.',
                 self._save),
                ('renameButton', 'Rename…', 'fitSetupRenamePushButton', 'Renames the preset of yours chosen.',
                 self._rename),
                ('deleteButton', 'Delete', 'fitSetupDeletePushButton', 'Deletes the preset of yours chosen.',
                 self._delete)):
            b = QPushButton(text, self.controlsBox)
            b.setObjectName(name)
            addendumtip.tip(b, tip, part_key('preset'))
            b.clicked.connect(lambda _c=False, f=slot: f())
            setattr(self, attr, b)
            row.addWidget(b)
        cv.addLayout(row)

    def _label(self, o, model=TWO_MODELS):
        acts = acts_words(o, model)
        return o.label + (' · ' + acts if acts else '')

    def _add_row(self, form, o, parent):
        c = control_for(o, parent, part_key(o.tab))
        c.edited.connect(lambda path=o.path: self._edited(path))
        c.finished.connect(lambda path=o.path: self.editingFinished.emit(path))
        self._controls[o.path] = c
        lab = QLabel(self._label(o, self._model), parent)
        lab.setWordWrap(True)
        self._labels[o.path] = lab
        form.addRow(lab, c)

    def _part(self, tab, parent):
        g = Collapsible(P.TABS[tab], 'fitSetupPart_' + tab, (PART_TIPS[tab], part_key(tab)), parent)
        self._parts[tab] = g
        if tab == 'target':
            self._target_rows(g)
        elif tab == 'inputs':
            self._inputs_rows(g)
        elif tab == 'corrections':
            dt = QLabel("the file's #@DCT factors, always applied", g.content)
            dt.setObjectName('fitSetupDeadTimeLabel')
            addendumtip.tip(dt, 'Dead time: shown only; the factors are always applied.', part_key(tab))
            g.form.addRow(QLabel('Dead time', g.content), dt)
        for o in P.rows(tab=tab, tier='main'):
            self._add_row(g.form, o, g.content)
            if o.path == 'checks.elements':
                self._default_elements_row(g)
        if tab == 'corrections':
            self._pileup_rows(g)
        adv = P.rows(tab=tab, tier='advanced')
        if adv:
            f = Collapsible('Advanced', 'fitSetupAdvanced_' + tab, ('More settings of this part.', part_key(tab)),
                            g.content, expanded=False)
            for o in adv:
                self._add_row(f.form, o, f.content)
            self._folds.append(f)
            g.form.addRow(f)
        return g

    def _target_rows(self, g):
        key = part_key('target')
        self.targetGuess = QLabel('guessed: by the fit, from the line asked for', g.content)
        self.targetGuess.setObjectName('fitSetupTargetGuessLabel')
        addendumtip.tip(self.targetGuess, 'The family the fit guesses where Target is from file.', key)
        g.form.addRow(QLabel('Guessed', g.content), self.targetGuess)

    def _default_elements_row(self, g):
        """m01 a2: seven ticks, one per detector element, all always tickable (a default for other files, whatever the
        open file has); the window shows mca_channels in them (``set_default_elements``) and writes the user's ticks."""
        row = QWidget(g.content)
        row.setObjectName('mcaDefaultElementsRow')
        addendumtip.tip(row, DEFAULT_ELEMENTS_TIP, DEFAULT_ELEMENTS_KEY)
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        self.defaultElementBoxes = []
        for k in range(1, N_ELEMENTS + 1):
            b = QCheckBox(str(k), row)
            b.setObjectName('mcaDefaultElement%dCheckBox' % k)
            b.setChecked(True)                                # [] is all
            addendumtip.tip(b, DEFAULT_ELEMENTS_TIP, DEFAULT_ELEMENTS_KEY)
            b.toggled.connect(lambda _on: self.defaultElementsChosen.emit(self.default_elements()))
            h.addWidget(b)
            self.defaultElementBoxes.append(b)
        h.addStretch(1)
        g.form.addRow(QLabel(DEFAULT_ELEMENTS, g.content), row)
        self.defaultElementsRow = row

    def _pileup_rows(self, g):
        """#421, under the pile-up rows: whether the next Fit lines corrects the files in hand ('auto' resolves by the
        detector), and the scan's own tau read from the last per-element fit (a check, not the correction)."""
        key = part_key('corrections')
        self.pileupWantedLabel = QLabel(g.content)
        self.pileupWantedLabel.setObjectName('fitSetupPileupWantedLabel')
        addendumtip.tip(self.pileupWantedLabel, 'Whether the next Fit lines corrects the files in hand for pile-up.',
                        key)
        g.form.addRow(QLabel('For these files', g.content), self.pileupWantedLabel)
        self.scanTauLabel = QLabel(g.content)
        self.scanTauLabel.setObjectName('fitSetupScanTauLabel')
        self.scanTauLabel.setWordWrap(True)
        addendumtip.tip(self.scanTauLabel, *mcapresettips.SCAN_TAU_TIP)
        g.form.addRow(self.scanTauLabel)
        self.set_pileup(None)

    def _inputs_rows(self, g):
        key = part_key('inputs')
        self.inputLabels = {}
        for name, text in (('beam', 'Beam'), ('edge', 'Edge'), ('dead_time', 'Dead-time factors'),
                           ('live_time', 'Live time'), ('rates', 'Count rates')):
            lab = QLabel(g.content)
            lab.setObjectName('fitSetupInput_' + name)
            lab.setWordWrap(True)
            addendumtip.tip(lab, '%s, as the file gives it.' % text, key)
            self.inputLabels[name] = lab
            g.form.addRow(QLabel(text, g.content), lab)
        row = QWidget(g.content)
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        self.beamOverride = QLineEdit(row)
        self.beamOverride.setObjectName('fitSetupBeamOverrideLineEdit')
        self.beamOverride.setPlaceholderText('beam override, keV')
        self.loadRatesButton = QPushButton('Load rates…', row)
        self.loadRatesButton.setObjectName('fitSetupLoadRatesPushButton')
        for w in (self.beamOverride, self.loadRatesButton):
            w.setEnabled(False)
            addendumtip.tip(w, INPUTS_WAITS, key)
            h.addWidget(w)
        h.addStretch(1)
        g.form.addRow(QLabel('Overrides', g.content), row)
        self.set_inputs()

    # ---------------------------------------------------------------- the interface
    def control(self, path):
        return self._controls[path]

    def part(self, tab):
        return self._parts.get(tab)

    def advancedFolds(self):
        return list(self._folds)

    def default_elements(self):
        """The "Default for new files" ticks as mca_channels stores them (all or none ticked: [], all)."""
        return elements_choice([k for k, b in enumerate(self.defaultElementBoxes, 1) if b.isChecked()],
                               range(1, N_ELEMENTS + 1))

    def set_default_elements(self, chosen):
        """Show mca_channels ``chosen`` ([]: all) in the "Default for new files" ticks, emitting nothing."""
        want = set(int(c) for c in chosen or ())
        for k, b in enumerate(self.defaultElementBoxes, 1):
            b.blockSignals(True)
            b.setChecked(not want or k in want)
            b.blockSignals(False)

    def show_all_advanced(self, on):
        for f in self._folds:
            f.setExpanded(bool(on))
        if self.showAllAdvanced.isChecked() != bool(on):
            self.showAllAdvanced.blockSignals(True)
            self.showAllAdvanced.setChecked(bool(on))
            self.showAllAdvanced.blockSignals(False)

    def preset(self):
        """The preset now: the one set or shown (``set_preset``, ``show``), with every control's value; its rows
        without a control here (the Data strip's) as it gave them."""
        p = copy.deepcopy(self._rest)
        for path, c in self._controls.items():
            P.set_path(p, path, c.value())
        return p

    def set_preset(self, preset):
        """Show ``preset`` (validated first) in every control, quietly; it becomes the one edits compare with."""
        p, _ = mcapresets.validate(preset)
        self._last = None                     # a preset set, not a row edited
        self._base = p
        self._rest = copy.deepcopy(p)
        m = p.get('meta', {})
        self._base_label = (P.LABELS.get(m.get('id')) if m.get('kind') == 'built-in' else None) or m.get('name') or ''
        for path, c in self._controls.items():
            c.set_value(P._leaf(p, path), quiet=True)
        self._refresh()

    def show(self, preset, base):
        """Show ``preset`` in the controls, compared with ``base`` (the built-in or user preset it came from), quietly:
        the window's state shown, Custom where the two differ."""
        b, _ = mcapresets.validate(base)
        p, _ = mcapresets.validate(preset)
        self._base = b
        self._rest = p
        m = b.get('meta', {})
        self._base_label = (P.LABELS.get(m.get('id')) if m.get('kind') == 'built-in' else None) or m.get('name') or ''
        for path, c in self._controls.items():
            c.set_value(P._leaf(p, path), quiet=True)
        self._misfits()
        self._refresh()
        self.previews.refresh()           # settings set elsewhere (a script, the window): the previews follow

    def base(self):
        return copy.deepcopy(self._base)

    def presetName(self):
        """The preset's name, or Custom where a row differs from it."""
        return CUSTOM if self.changed() else self._base_label

    def changed(self):
        return mcapresets.changed_rows(self._base, self.preset())

    def set_user_presets(self, store):
        self._store = dict(store or {})
        self._refresh()

    def set_resolved(self, preset_options, notes=None):
        """Fill the model line from what a fit used (``mcapresets.model_line``)."""
        self.modelLabel.setText(mcapresets.model_line(preset_options, notes))

    def set_file_facts(self, facts):
        """What the window knows of the file (``pinned.FileFacts``): each filed row shows what the file suggests, and
        a pinned value that does not fit is said beside it."""
        self._facts = facts
        sug = (facts.suggested if facts is not None else None) or {}
        for path, c in self._controls.items():
            if c.option.filed:
                c.set_suggested(sug.get(path))
        fam = sug.get('target.family')
        if fam:
            self.targetGuess.setText('guessed: %s' % fam)
        self._misfits()

    def set_target_guess(self, family):
        """The family the fit guesses today ('Nd L'; None: guessed by the fit)."""
        self.targetGuess.setText('guessed: %s' % family if family else 'guessed: by the fit, from the line asked for')

    def set_inputs(self, beam_kev=None, edge_kev=None, dead_time=None, live_time=None, rates=None):
        """Show the file's inputs (each a text or a number; None: not in the file)."""
        def say(v, unit=''):
            if v is None or v == '':
                return 'not in the file'
            return ('%g %s' % (v, unit)).strip() if isinstance(v, (int, float)) else str(v)
        self.inputLabels['beam'].setText(say(beam_kev, 'keV'))
        self.inputLabels['edge'].setText(say(edge_kev, 'keV') if edge_kev is not None else 'from Target (A2)')
        self.inputLabels['dead_time'].setText(say(dead_time) + ('; always applied' if dead_time else ''))
        self.inputLabels['live_time'].setText(say(live_time, 's'))
        self.inputLabels['rates'].setText(say(rates) if rates else 'none in file')

    def set_result(self, text):
        """The last fit's result in words (the window's ``mcaFitSummary``; None: not fitted yet)."""
        self.resultLabel.setText(text or NO_RESULT)

    def set_pileup(self, wanted, scan_tau=None):
        """#421: whether the next Fit lines corrects the files in hand (None: no file to say it of), and the scan's own
        tau (``lss_core.pileup.ScanTau``) shown under it while the correction is on; None: the label hidden."""
        self.pileupWantedLabel.setText(PILEUP_WANTED.get(wanted, 'no files read yet') if wanted is not None
                                       else 'no files read yet')
        self.pileupWantedLabel.setProperty('wanted', wanted)
        mcapresettips.show_scan_tau(self.scanTauLabel, scan_tau if wanted else None)

    def set_notify(self, notify):
        """Where the tab's words to the user go (``notify(text)``: the window's Messages pane); None: a message box."""
        self._notify = notify

    def lastEdited(self):
        """The row whose edit sent the last ``settingsChanged``; None where a preset was chosen (or nothing yet)."""
        return self._last

    def set_locked(self, text=LOCKED):
        """Grey every control while Fit lines runs, saying ``text`` (None: light them again). The owner's answer on
        #743, 2026-12-17: the Fit setup sub-tab is locked until the run ends or is stopped. Save to workbook waits too:
        the result it would save is being made."""
        self._locked = text or None
        self.controlsBox.setEnabled(self._locked is None)
        self.saveWorkbookButton.setEnabled(self._locked is None)
        self.lockLabel.setText(self._locked or '')
        self.lockLabel.setVisible(self._locked is not None)
        self.previews.pause(self._locked is not None)      # the last state stays on show until the run ends

    def locked(self):
        return self._locked

    def set_portrait(self, on):
        """The previews below the controls (``LSS_TEST_SCREEN=portrait``, the spec's portrait layout)."""
        self.splitter.setOrientation(Qt.Vertical if on else Qt.Horizontal)

    # ---------------------------------------------------------------- edits and the combo
    def _misfits(self):
        for path, c in self._controls.items():
            if c.option.filed:
                c.set_misfit(pinning.misfit(c.option, c.value(), self._facts))

    def _edited(self, path=None):
        self._last = path
        self._misfits()
        self._refresh()
        self.settingsChanged.emit()

    def _live(self, p):
        """The Fit options panel's live notes (#636), on the preset now ``p``: a row greyed while a tick it sits under
        is off (``PARENTS``; the sigma of pile-up's tau while tau is the detector's), the reason ``mcapresets.support``
        gives for a part not fitted as asked, the rate law named under the rate blur, the per-element terms unused
        with the sum's background, and the line saying what Fit lines leaves out."""
        sup = mcapresets.support(p)
        rung0 = P._leaf(p, 'fit.model') == FIT_LINES
        for path, c in self._controls.items():
            o = c.option
            if o.status:
                continue                                  # greyed with its own reason (control_for)
            if rung0 and (path in RUNG0_UNREAD or path in RUNG0_UNREAD_BY_NATURE):    # rung 0 reads the sum's only
                c.set_greyed(RUNG0_REASON)
                c.set_note(None)
                continue
            off = []
            for q in PARENTS.get(path, ()):
                v = P._leaf(p, q)
                if not v:
                    off.append(q)
            if off:
                lab = self._controls[off[0]].option.label.split(' (')[0].split(',')[0]
                c.set_greyed('%s; greyed: %s first.' % (o.label.split(' (')[0].rstrip('.'),
                                                       'type a tau' if off[0] == 'corrections.tau_us'
                                                       else 'tick "%s"' % lab))
            elif c.greyed():
                c.set_greyed(None)
            why = sup.get(path) or sup.get(path.rsplit('.', 1)[0])
            note = 'Not fitted: %s; fitted without it.' % why if why else None
            if path == 'background.terms' and P._leaf(p, 'background.source') in ('scale', 'held'):
                note = "Unused: with the source '%s' the per-element fit takes the sum fit's background." % \
                    P._leaf(p, 'background.source')
            if path == 'background.scatter.rate_blur':
                note = ' '.join(t for t in (note, _law_words(p)) if t) or None
            c.set_note(note)
        words = mcapresets.to_legacy(p)[3][len(mcapresets.validate(p)[1]):]      # support's, not validate's fixes
        self.fallbackLabel.setText('Fit lines leaves out: %s.' % '; '.join(words) if words else '')
        self.fallbackLabel.setVisible(bool(words))

    def _follow_model(self, p):
        """The labels and tooltips of the rows acting on one fit follow the preset's ``fit.model`` (main man,
        2026-12-18): "sum fit only" or "elements only" under 'two-models'; gone under 'per-element' and 'fit-lines',
        where the engine applies the row to both fits, but on the rows acting on one fit by nature, and on the rows
        that set only the series seed's fit under 'per-element' ("series seed only", #845;
        ``fitsetupcontrols.acts_words``)."""
        model = P._leaf(p, 'fit.model')
        if model == self._model:
            return
        self._model = model
        for path, c in self._controls.items():
            self._labels[path].setText(self._label(c.option, model))
            c.set_model(model)

    def model_words(self):
        """The model the rows' labels follow now."""
        return self._model

    def _refresh(self):
        rows = self.changed()
        now = self.preset()
        self._follow_model(now)
        name = CUSTOM if rows else self._base_label
        self.changedLabel.setText(mcapresets.changed_line(self._base_label, rows, now) if rows else '')
        self._live(now)
        c = self.presetCombo
        c.blockSignals(True)
        c.clear()
        for b in mcapresets.BUILT_IN:
            pid = b['meta']['id']
            c.addItem(P.LABELS[pid], ('built-in', pid))
            if pid in mcapresettips.BUILT_IN_SHORT:          # #719: the short sentence and the pointer to its entry
                c.setItemData(c.count() - 1, mcapresettips.built_in_tip(pid), Qt.ToolTipRole)
        if self._store:
            c.insertSeparator(c.count())
        for n in mcapresets.user_names(self._store):
            c.addItem(n, ('user', n))
            c.setItemData(c.count() - 1, (self._store[n].get('meta') or {}).get('note', ''), Qt.ToolTipRole)
        names = [c.itemText(i) for i in range(c.count())]
        if name not in names:
            c.addItem(name, ('custom', None) if rows else ('other', None))
            names.append(name)
        c.setCurrentIndex(names.index(name))
        c.blockSignals(False)
        user = self._base.get('meta', {}).get('kind') == 'user' and not rows
        self.renameButton.setEnabled(user)
        self.deleteButton.setEnabled(user)

    def _chosen(self, i):
        kind, what = self.presetCombo.itemData(i) or (None, None)
        if kind == 'built-in':
            self.set_preset(P.built_in(what))
        elif kind == 'user' and what in self._store:
            self.set_preset(self._store[what])
        else:
            return
        self._last = None
        self.presetChanged.emit()
        self.settingsChanged.emit()

    def _ask(self, title, label, text=''):
        name, ok = QInputDialog.getText(self, title, label, QLineEdit.Normal, text)
        return name.strip() if ok and name else None

    def _say(self, title, text):
        """Tell the user ``text``: through ``set_notify``'s callable (the Messages pane), else a message box."""
        if self._notify is not None:
            self._notify('%s: %s.' % (title, text))
        else:
            QMessageBox.information(self, title, text)

    def _save(self):
        m = self._base.get('meta', {})                 # a preset of yours chosen: its name offered, as the panel did
        name = self._ask('Save preset', 'Name of the preset:', m.get('name', '') if m.get('kind') == 'user' else '')
        if not name:
            return None
        old = mcapresets.user_match(self._store, name)
        if old is not None and QMessageBox.question(self, 'Save preset', "Replace '%s'?" % old) != QMessageBox.Yes:
            return None
        store, why = mcapresets.save_user(self._store, name, self.preset())
        if why:
            self._say('Save preset', why)
            return why
        self._store = store
        self.set_preset(store[name])
        self.userPresetsChanged.emit(dict(store))
        self.presetChanged.emit()
        return None

    def _rename(self):
        old = self._base.get('meta', {}).get('name')
        if old not in self._store:
            return None
        new = self._ask('Rename preset', 'New name:', old)
        if not new:
            return None
        store, why = mcapresets.rename_user(self._store, old, new)
        if why:
            self._say('Rename preset', why)
            return why
        self._store = store
        now = self.preset()                    # the settings on show stay, under the new name (the panel renamed the
        now['meta'] = copy.deepcopy(store[new]['meta'])     # window's preset): pinned values edited since Save too
        self.show(now, store[new])
        self._last = None
        self.userPresetsChanged.emit(dict(store))
        self.presetChanged.emit()
        return None

    def _delete(self):
        name = self._base.get('meta', {}).get('name')
        if name not in self._store:
            return
        if QMessageBox.question(self, 'Delete preset', "Delete '%s'?" % name) != QMessageBox.Yes:
            return
        self._store = mcapresets.delete_user(self._store, name)
        self.set_preset(P.built_in(mcapresets.start_id()))
        self.userPresetsChanged.emit(dict(self._store))     # the window takes the start preset with the store, once
        self.presetChanged.emit()
