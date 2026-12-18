"""The MCA tab's Fit setup sub-tab (#738, B1b of its plan; the owner's spec of 2026-12-17,
docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md), built from the presets' table
(``lss_core.fitcore.presets.OPTIONS``).

Left, the controls: the preset bar (the built-ins, the user's presets, Custom; Save as, Rename, Delete), the line
saying what changed, the model line, then one folding part per ``presets.TABS`` entry but the Data strip's, each with
its main rows and an Advanced fold for the rest, a "show all Advanced" tick, and Fit lines. Right, ``previewHost``,
where the previews go (#738 Task 7). Two parts are not built from rows: Target (the family the fit guesses, its
selector greyed until A2) and Inputs (the file's beam, edge, dead-time factors, live time and count rates, shown; the
overrides greyed until A2).

The tab holds the preset it was set to (``set_preset``) and builds the preset now from its controls (``preset()``):
an edit compares the two (``mcapresets.changed_rows``) and shows Custom or the preset's name again. It never imports
mainwindow; the window wires it (#738 Task 5). Signals: ``presetChanged`` (a preset chosen in the combo, saved,
renamed or deleted), ``settingsChanged`` (any row edited or a preset chosen), ``userPresetsChanged(dict)`` (the store
after Save as, Rename or Delete). ``set_locked(text)`` greys the controls while Fit lines runs (the owner's answer on
#743: locked until it ends).
"""
import copy

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from lss_core import mcapresets
from lss_core.fitcore import pinned as pinning
from lss_core.fitcore import presets as P
from views import addendumtip
from views.collapsible import Collapsible
from views.fitsetupcontrols import ACTS, control_for

KEY = 'mca.fit-setup'                     # the tab's own entry; each part has 'mca.fit-setup.<part>' (rule 9)
CUSTOM = 'Custom'
LOCKED = 'fitting… (Stop to change)'
TARGET_WAITS = 'engine: Target (A2)'
INPUTS_WAITS = 'engine (A2)'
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


def part_key(tab):
    return '%s.%s' % (KEY, tab)


class FitSetupTab(QWidget):
    presetChanged = pyqtSignal()
    settingsChanged = pyqtSignal()
    userPresetsChanged = pyqtSignal(dict)

    def __init__(self, parent=None, store=None):
        """``store``: the user's presets, name -> preset (``mcapresets.save_user``'s)."""
        super().__init__(parent)
        self.setObjectName('mcaFitSetup')
        self._store = dict(store or {})
        self._base = P.built_in(mcapresets.start_id())
        self._rest = copy.deepcopy(self._base)
        self._base_label = P.LABELS[self._base['meta']['id']]
        self._controls = {}
        self._parts = {}
        self._folds = []
        self._facts = None
        self._locked = None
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
        self.modelLabel = QLabel(self.controlsBox)
        self.modelLabel.setObjectName('fitSetupModelLabel')
        self.modelLabel.setWordWrap(True)
        self.modelLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.modelLabel, 'What the last fit or refit used, with what it could not do as asked.', KEY)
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
        # outside the controls, so that it stays usable while they are locked: it reads "Stop fitting" then
        self.fitLinesButton = QPushButton('Fit lines', left)
        self.fitLinesButton.setObjectName('fitSetupFitLinesPushButton')
        addendumtip.tip(self.fitLinesButton, 'Fits the selected scans with these settings.', KEY)
        lv.addWidget(self.fitLinesButton)
        self.previewHost = QWidget(self.splitter)
        self.previewHost.setObjectName('fitSetupPreviewHost')
        QVBoxLayout(self.previewHost).setContentsMargins(0, 0, 0, 0)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 2)
        self.set_resolved(None, None)
        self.set_preset(self._base)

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

    def _label(self, o):
        acts = ACTS.get(o.acts_on)
        return o.label + (' · ' + acts if acts else '')

    def _add_row(self, form, o, parent):
        c = control_for(o, parent, part_key(o.tab))
        c.edited.connect(self._edited)
        self._controls[o.path] = c
        lab = QLabel(self._label(o), parent)
        lab.setWordWrap(True)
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
        addendumtip.tip(self.targetGuess, 'The family the fit guesses today.', key)
        g.form.addRow(QLabel('Family', g.content), self.targetGuess)
        self.targetCombo = QComboBox(g.content)
        self.targetCombo.setObjectName('fitSetupTargetComboBox')
        self.targetCombo.addItem('from file / suggested')
        self.targetCombo.setEnabled(False)
        addendumtip.tip(self.targetCombo, TARGET_WAITS, key)
        g.form.addRow(QLabel('Element and family', g.content), self.targetCombo)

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

    def set_locked(self, text=LOCKED):
        """Grey every control while Fit lines runs, saying ``text`` (None: light them again). The owner's answer on
        #743, 2026-12-17: the Fit setup sub-tab is locked until the run ends or is stopped."""
        self._locked = text or None
        self.controlsBox.setEnabled(self._locked is None)
        self.lockLabel.setText(self._locked or '')
        self.lockLabel.setVisible(self._locked is not None)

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

    def _edited(self):
        self._misfits()
        self._refresh()
        self.settingsChanged.emit()

    def _refresh(self):
        rows = self.changed()
        name = CUSTOM if rows else self._base_label
        self.changedLabel.setText(mcapresets.changed_line(self._base_label, rows, self.preset()) if rows else '')
        c = self.presetCombo
        c.blockSignals(True)
        c.clear()
        for b in mcapresets.BUILT_IN:
            pid = b['meta']['id']
            c.addItem(P.LABELS[pid], ('built-in', pid))
        for n in mcapresets.user_names(self._store):
            c.addItem(n, ('user', n))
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
        self.presetChanged.emit()
        self.settingsChanged.emit()

    def _ask(self, title, label, text=''):
        name, ok = QInputDialog.getText(self, title, label, QLineEdit.Normal, text)
        return name.strip() if ok and name else None

    def _save(self):
        name = self._ask('Save preset', 'Name of the preset:')
        if not name:
            return None
        old = mcapresets.user_match(self._store, name)
        if old is not None and QMessageBox.question(self, 'Save preset', "Replace '%s'?" % old) != QMessageBox.Yes:
            return None
        store, why = mcapresets.save_user(self._store, name, self.preset())
        if why:
            QMessageBox.information(self, 'Save preset', why)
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
            QMessageBox.information(self, 'Rename preset', why)
            return why
        self._store = store
        self.set_preset(store[new])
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
        self.userPresetsChanged.emit(dict(self._store))
        self.presetChanged.emit()
        self.settingsChanged.emit()
