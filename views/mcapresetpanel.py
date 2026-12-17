"""The MCA tab's Fit options as a preset panel (#636: the spec of the MCA fit options as presets).

A drop-down of presets (``lss_core.mcapresets``: six built-ins, then the user's own), Save / Rename / Delete, and four
collapsible groups: the sum fit (the old dialog's widgets, objectNames kept), the line and the background of the
per-element fits, and "This fit" (range, centres, the result, Fit now), which is not part of a preset.

The panel holds no state of its own: ``state()`` gives the window's preset, its base ``(kind, id or name)``, the user
presets and the FitOptions in force; every edit builds a preset from the controls and hands it to ``apply`` (the
window's ``mcaPresetApply``), which writes the preferences and calls ``refreshFields``. It never imports mainwindow.
Energies show in the tab's units (``scale()``: 1000 for eV) and are kept in keV.
"""
import copy
import dataclasses

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
                             QMessageBox, QPushButton, QToolButton, QVBoxLayout, QWidget)

from lss_core import mcapresets
from views import fitfields
from views import addendumtip
from views import mcapresettips
from views.mcapresettips import (BACKGROUND_GROUP_TIP, BACKGROUND_TERMS_TIP, COMBO_TIP, CUSTOM_TERMS, DELETE_TIP,
                                 ESCAPE_TIP, FALLBACK, FALLBACK_KEY, FALLBACK_TIP, HELD_TEXT, LAW_DETECTOR, LAW_FILE,
                                 LINE_GROUP_TIP, MCA_ESCAPE_TEXT, MCA_WIDTH_TEXT, NO_DETECTOR, NO_LAW, NOISE_TIP,
                                 PRESET_TIPS, SAVE_TIP, SUM_GROUP_TIP, SUM_TERMS_TIP, THIS_GROUP_TIP, TITLE, WIDTH_TIP)
from views.mcapresettips import (PILEUP_AUTO, PILEUP_AUTO_TIP, PILEUP_SIGMA_TIP, PILEUP_TAU_TIP, PILEUP_TEXT,
                                 PILEUP_TIP, SCAN_TAU_TIP, show_scan_tau)

def _legacy(terms):
    """The old background name of a set of terms, or None."""
    return next((n for n, ts in mcapresets.LEGACY_TERMS.items() if tuple(terms) == tuple(ts)), None)


def _missing(path):
    """Why the input a control needs is missing, or None. Nothing to check here: the rate blur's inputs (the input
    count rates, which the window does not pass yet, and a law) are mcapresets.support's (the one part that waits), and
    the points' beam energies for the held scatter are checked
    at the fit (mcaelements_fit.line_model, which says so in its notes); #636 section 1."""
    return None


def _law_words(p):
    """The rate blur's law in words: the law file the preset names (fitcore uses it where a detector is named too),
    else the detector's shipped one, else that no law ships (fitcore.presets.DETECTORS empty)."""
    sc = p['background']['scatter']
    if sc.get('law_file'):
        return LAW_FILE % sc['law_file']
    if sc.get('detector') in (mcapresets.DETECTORS or ()):
        return LAW_DETECTOR % sc['detector']
    return '' if mcapresets.DETECTORS else NO_LAW


# a control whose parent tick is not its component's own 'on' tick
PARENTS = {'background.scatter.detector': ('background.scatter.on', 'background.scatter.rate_blur')}


def _name(path):
    return 'mcaPreset_' + path.replace('.', '_')


def _component(path):
    """The COMPONENTS entry a control's path belongs to: the one listing it, else the longest name it starts with."""
    best = None
    for c in mcapresets.COMPONENTS:
        if path in c.get('params', ()):
            return c
        if (path == c['name'] or path.startswith(c['name'] + '.')) and (best is None or len(c['name']) > len(best['name'])):
            best = c
    return best or {'name': path, 'tooltip': '', 'needs': []}


def _combo(parent, items, name, tip=None):
    """A combo of ``items`` (data, text); ``tip`` a (short, key) pair, or None where ``_add`` tips it."""
    c = QComboBox(parent)
    c.setObjectName(name)
    for key, text in items:
        c.addItem(text, key)
    if tip:
        addendumtip.tip(c, *tip)
    return c


def _row(parent, *widgets, indent=0):
    w = QWidget(parent)
    h = QHBoxLayout(w)
    h.setContentsMargins(indent, 0, 0, 0)
    for x in widgets:
        h.addWidget(x)
    h.addStretch(1)
    return w


class _Collapsible(QWidget):
    """A group that folds: an arrow button for its title over its content (a form)."""

    def __init__(self, title, name, tip, parent=None):
        """``tip``: the title's (short, key) pair (mcapresettips); a click on the title folds the group."""
        super().__init__(parent)
        self.setObjectName(name)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.button = b = QToolButton(self)
        b.setText(title)
        b.setCheckable(True)
        b.setChecked(True)
        b.setAutoRaise(True)
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        b.setArrowType(Qt.DownArrow)
        addendumtip.tip(b, *tip)
        self.content = QWidget(self)
        self.form = QFormLayout(self.content)
        self.form.setContentsMargins(14, 0, 0, 0)
        lay.addWidget(b)
        lay.addWidget(self.content)
        b.toggled.connect(self._toggled)

    def _toggled(self, on):
        self.button.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.content.setVisible(bool(on))

    def setExpanded(self, on):
        self.button.setChecked(bool(on))
        self._toggled(bool(on))

    def isExpanded(self):
        return self.button.isChecked()


class McaPresetPanel(QWidget):
    """The MCA Fit options panel. Callbacks: ``state()`` -> dict(preset, base, store, options); ``apply(preset,
    base=None, store=None, this_fit=None, noise_set=None, own_edit=False)``; ``notify(text)``; ``scale()``,
    ``unit()``; ``fitNow()``, ``saveToWorkbook()``; ``multiElement()`` (the per-element groups unfold when True);
    ``summary()`` (the result); ``pileup()`` -> dict(mode, wanted, tau, sigma) and ``setPileup(**changes)`` (#421:
    the pile-up correction, the detector's setting, not a preset's; both None: no such row); ``scanTau()`` -> the
    ``lss_core.pileup.ScanTau`` of the last per-element Fit lines, or None (#421's per-scan check, shown under the
    row; None: no such label)."""

    finished = pyqtSignal(int)          # as a dialog's: the window's dock hides on it

    def __init__(self, parent, state, apply, notify, scale, unit, fitNow, saveToWorkbook, multiElement, summary,
                 pileup=None, setPileup=None, scanTau=None):
        super().__init__(parent)
        self._pileup, self._setPileup, self._scanTau = pileup, setPileup, scanTau
        self._state, self._apply, self._notify = state, apply, notify
        self._scale, self._unit, self._multiElement, self._summary = scale, unit, multiElement, summary
        self.setObjectName('mcaFitDialog')
        self.setWindowTitle('Fluorescence line fit options')
        self._keys, self._index, self._modified, self._multi = [], 0, False, None
        self._shown, self._kept, self._noise_touched = {}, {}, False
        self._controls = []                     # (path, widget, is a term tick)
        self._byPath = {}                       # path -> its (first) control
        st = state()
        lay = QVBoxLayout(self)

        self.combo = QComboBox(self)
        self.combo.setObjectName('mcaPresetComboBox')
        addendumtip.tip(self.combo, *COMBO_TIP)
        lay.addWidget(self.combo)
        self.saveButton = QPushButton('Save preset…', self)
        self.saveButton.setObjectName('mcaPresetSavePushButton')
        addendumtip.tip(self.saveButton, *SAVE_TIP)
        self.renameButton = QPushButton('Rename…', self)
        self.renameButton.setObjectName('mcaPresetRenamePushButton')
        self.renameButton.setToolTip('Rename the preset of your own that is chosen (built-ins keep their names).')
        self.deleteButton = QPushButton('Delete preset', self)
        self.deleteButton.setObjectName('mcaPresetDeletePushButton')
        addendumtip.tip(self.deleteButton, *DELETE_TIP)
        buttons = QHBoxLayout()
        for b in (self.saveButton, self.renameButton, self.deleteButton):
            buttons.addWidget(b)
        lay.addLayout(buttons)
        self.fallback = QLabel(FALLBACK, self)
        self.fallback.setObjectName('mcaPresetFallbackLabel')
        self.fallback.setWordWrap(True)
        lay.addWidget(self.fallback)

        # the sum fit: the old dialog's widgets
        g = self.sumGroup = _Collapsible('Sum fit (Fit lines)', 'mcaPresetSumGroup', SUM_GROUP_TIP, self)
        fo = st['options']
        self.f = f = fitfields.fields(g.content, fo)
        f['bg'].addItem(CUSTOM_TERMS)
        f['bg'].model().item(f['bg'].count() - 1).setEnabled(False)      # shown, never chosen
        for n, (short, key) in fitfields.MCA_ENTRIES.items():           # the cut dialog sets its own (CUT_ENTRIES)
            addendumtip.tip(f[n], short, key)
        self.sumTerms = self._ticks(g.content, 'sum.terms', SUM_TERMS_TIP)
        self.width = _combo(g.content, MCA_WIDTH_TEXT, 'mcaFitWidthComboBox', WIDTH_TIP)
        self.noise = QDoubleSpinBox(g.content)
        self.noise.setObjectName('mcaFitNoiseSpinBox')
        self.noise.setRange(0.0, 1.0)
        self.noise.setDecimals(3)
        self.noise.setSingleStep(0.005)
        self.noise.setSuffix(' keV')
        addendumtip.tip(self.noise, *NOISE_TIP)
        self.escape = _combo(g.content, MCA_ESCAPE_TEXT, 'mcaFitEscapeComboBox', ESCAPE_TIP)
        for lab, w in (('Shape', f['shape']), ('Background', f['bg']),
                       ('Terms', _row(g.content, *self.sumTerms.values())),
                       ('Peaks (0 = automatic)', f['npk']), ('At most', f['mpk']), ('Sensitivity (sigma)', f['prom']),
                       ('Window half width', f['win']), ('Fixed FWHM', f['fw'])):
            g.form.addRow(lab, w)
        g.form.addRow(f['fix'])
        for lab, w in (('Line width', self.width), ('Detector noise (FWHM)', self.noise), ('Si escapes', self.escape)):
            g.form.addRow(lab, w)
        if pileup is not None:
            self._pileupRow(g)
        lay.addWidget(g)

        # the line of the per-element fits
        g = self.lineGroup = _Collapsible('Line (per-element fits)', 'mcaPresetLineGroup', LINE_GROUP_TIP, self)
        self.lineOn, self.lineHeld = {}, {}
        for part, text in (('tail', 'Tail'), ('step', 'Step')):
            on = QCheckBox(text, g.content)
            on.setObjectName(_name('line.%s.on' % part))
            held = _combo(g.content, HELD_TEXT, _name('line.%s.held' % part))
            self.lineOn[part], self.lineHeld[part] = on, held
            self._add('line.%s.on' % part, on)
            self._add('line.%s.held' % part, held)
            g.form.addRow(_row(g.content, on, held))
        self.pullCentre = self._spin(g.content, 'line.pull_centre_ev', 0.0, 1000.0, 1, ' eV')
        self.pullFwhm = self._spin(g.content, 'line.pull_fwhm_ev', 0.0, 1000.0, 1, ' eV')
        self.boundLo = self._spin(g.content, 'line.fwhm_bounds_kev', 0.0, 1e6, 4, '', name='_lo', tip='lo')
        self.boundHi = self._spin(g.content, 'line.fwhm_bounds_kev', 0.0, 1e6, 4, '', name='_hi', tip='hi')
        self.bounds = _row(g.content, self.boundLo, QLabel('to', g.content), self.boundHi)
        g.form.addRow('Pull on centre', self.pullCentre)
        g.form.addRow('Pull on FWHM', self.pullFwhm)
        g.form.addRow('FWHM bounds', self.bounds)
        lay.addWidget(g)

        # the background of the per-element fits
        g = self.backgroundGroup = _Collapsible('Background (per-element fits)', 'mcaPresetBackgroundGroup',
                                                BACKGROUND_GROUP_TIP, self)
        self.source = _combo(g.content, [(s, s) for s in mcapresets.SOURCES], _name('background.source'))
        self._add('background.source', self.source)
        self.bgTerms = self._ticks(g.content, 'background.terms', BACKGROUND_TERMS_TIP)
        self.scatter = {}
        for key, text in (('on', 'Scatter held'), ('elastic', 'elastic'), ('compton', 'Compton'),
                          ('rate_blur', 'rate blur')):
            box = QCheckBox(text, g.content)
            box.setObjectName(_name('background.scatter.' + key))
            self.scatter[key] = box
            self._add('background.scatter.' + key, box)
        self.detector = QComboBox(g.content)
        self.detector.setObjectName('mcaPresetDetectorComboBox')
        # 'none' first and always: a preset naming no detector (every built-in but tail-scatter-rate) reads back as
        # it was; the shipped laws after it (xrf-fitbench #60: the seven-element detector's two)
        self.detector.addItem(NO_DETECTOR, None)
        for d in mcapresets.DETECTORS or ():
            self.detector.addItem(str(d), d)
        self._add('background.scatter.detector', self.detector)
        self.other = _combo(g.content, [(s, s) for s in mcapresets.OTHER_LINES],
                            _name('background.scatter.other_lines'))
        self._add('background.scatter.other_lines', self.other)
        g.form.addRow('Source', self.source)
        g.form.addRow('Terms', _row(g.content, *self.bgTerms.values()))
        g.form.addRow(self.scatter['on'])
        g.form.addRow(_row(g.content, self.scatter['elastic'], self.scatter['compton'], self.scatter['rate_blur'],
                           indent=18))
        g.form.addRow('Detector', _row(g.content, self.detector, indent=18))
        g.form.addRow('Other lines', self.other)
        lay.addWidget(g)

        # this fit: not part of a preset
        g = self.thisGroup = _Collapsible('This fit', 'mcaPresetThisFitGroup', THIS_GROUP_TIP, self)
        g.form.addRow('Energy range', f['rng'])
        g.form.addRow('Centres', f['cen'])
        self.result = QLabel(summary(), g.content)
        self.result.setObjectName('mcaFitResultLabel')
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.result.setToolTip('The last fit of the sum and of each spectrum; also in the Messages pane.')
        g.form.addRow(self.result)
        go = QPushButton('Fit now', g.content)
        go.setObjectName('cutFitNowPushButton')
        go.setToolTip('Fit the selected spectra with these options (as Fit lines).')
        save = QPushButton('Save to workbook', g.content)
        save.setObjectName('cutFitSavePushButton')
        save.setToolTip('Save the fluorescence intensities and the line fits into the workbook (as the Save button).')
        close = QPushButton('Close', g.content)
        close.setToolTip('Hide the panel; Fit options… shows it again.')
        g.form.addRow(_row(g.content, go, save, close))
        lay.addWidget(g)
        lay.addStretch(1)

        self.cutFitShapeComboBox, self.cutFitBackgroundComboBox, self.cutFitNumberSpinBox = f['shape'], f['bg'], f['npk']
        self.cutFitRangeLineEdit, self.cutFitCentresLineEdit, self.cutFitNowPushButton = f['rng'], f['cen'], go

        self.combo.currentIndexChanged.connect(self._chosen)
        self.combo.activated.connect(self._rechosen)        # the same item again: back to the saved preset
        self.saveButton.clicked.connect(self._save)
        self.renameButton.clicked.connect(self._rename)
        self.deleteButton.clicked.connect(self._delete)
        f['bg'].currentIndexChanged.connect(self._legacyChosen)
        for t in self.sumTerms.values():
            t.toggled.connect(self._termsTicked)
        for w in (f['shape'], self.width, self.escape, self.source, self.detector, self.other,
                  *self.lineHeld.values()):
            w.currentIndexChanged.connect(self._edited)
        for w in (f['npk'], f['mpk'], f['prom'], f['win'], f['fw'], self.pullCentre, self.pullFwhm, self.boundLo,
                  self.boundHi):
            w.valueChanged.connect(self._edited)
        for w in (f['fix'], *self.lineOn.values(), *self.bgTerms.values(), *self.scatter.values()):
            w.toggled.connect(self._edited)
        for w in (f['rng'], f['cen']):
            w.editingFinished.connect(self._edited)
        self.noise.valueChanged.connect(self._noiseChanged)
        go.clicked.connect(lambda: (self._edited(), fitNow()))
        save.clicked.connect(saveToWorkbook)
        close.clicked.connect(lambda: self.finished.emit(0))
        self.refreshFields()

    # ---- building ----------------------------------------------------------------------------------------------
    def _add(self, path, w, tip=None):
        """A control of the preset's ``path``. Its short tooltip and entry are ``tip`` (a pair), else PRESET_TIPS'
        for the path; ``_grey`` adds the live note after the short sentence (the entry stays the same)."""
        short, key = tip or PRESET_TIPS[path]
        w.setProperty('shortTip', short)
        addendumtip.tip(w, short, key)
        self._controls.append((path, w, path.endswith('.terms')))
        self._byPath.setdefault(path, w)

    def _ticks(self, parent, path, tips):
        out = {}
        for t in mcapresets.TERMS:
            box = QCheckBox(t, parent)
            box.setObjectName(_name('%s.%s' % (path, t)))
            out[t] = box
            self._add(path, box, tips[t])
        return out

    def _spin(self, parent, path, lo, hi, decimals, suffix, name='', tip=''):
        s = QDoubleSpinBox(parent)
        s.setObjectName(_name(path) + name)
        s.setRange(lo, hi)
        s.setDecimals(decimals)
        s.setSuffix(suffix)
        self._add(path, s, PRESET_TIPS[path + '.' + tip] if tip else None)
        return s

    def _everything(self):
        return [self.combo] + [self.f[n] for n in fitfields.NAMES] + [w for _, w, _ in self._controls] + [
            self.width, self.noise, self.escape]

    # ---- showing -----------------------------------------------------------------------------------------------
    def _pileupRow(self, g):
        """#421: the pile-up correction's row: the box (ticked as the window says the next Fit lines corrects), tau
        and its error (0 reads "measured"), and "Automatic" back to the default."""
        self.pileupBox = QCheckBox(PILEUP_TEXT, g.content)
        self.pileupBox.setObjectName('mcaPileupCheckBox')
        addendumtip.tip(self.pileupBox, *PILEUP_TIP)
        self.pileupTau, self.pileupSigma = [QDoubleSpinBox(g.content) for _ in range(2)]
        for w, name, tip in ((self.pileupTau, 'mcaPileupTauSpinBox', PILEUP_TAU_TIP),
                             (self.pileupSigma, 'mcaPileupSigmaSpinBox', PILEUP_SIGMA_TIP)):
            w.setObjectName(name)
            w.setRange(0.0, 10.0)
            w.setDecimals(3)
            w.setSingleStep(0.05)
            w.setSuffix(' us')
            w.setSpecialValueText('measured')
            addendumtip.tip(w, *tip)
        self.pileupAuto = QPushButton(PILEUP_AUTO, g.content)
        self.pileupAuto.setObjectName('mcaPileupAutoPushButton')
        addendumtip.tip(self.pileupAuto, *PILEUP_AUTO_TIP)
        row = _row(g.content, self.pileupBox, QLabel('tau', g.content), self.pileupTau,
                   QLabel('+-', g.content), self.pileupSigma, self.pileupAuto)
        self.pileupScanTau = QLabel('', g.content)       # the scan's own tau, one line under the row (hidden until read)
        self.pileupScanTau.setObjectName('mcaPileupScanTauLabel')
        self.pileupScanTau.setWordWrap(True)
        addendumtip.tip(self.pileupScanTau, *SCAN_TAU_TIP)
        both = QWidget(g.content)
        v = QVBoxLayout(both)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(row)
        v.addWidget(self.pileupScanTau)
        g.form.addRow('Pile-up correction', both)
        self.refreshPileup()
        self.pileupBox.clicked.connect(lambda on: self._pileupSet(mode=bool(on)))     # the user's click only
        self.pileupTau.valueChanged.connect(lambda v: self._pileupSet(tau=v))
        self.pileupSigma.valueChanged.connect(lambda v: self._pileupSet(sigma=v))
        self.pileupAuto.clicked.connect(lambda _c=False: self._pileupSet(mode='auto'))

    def _pileupSet(self, **changes):
        if self._setPileup is not None:
            self._setPileup(**changes)
        self.refreshPileup()

    def refreshPileup(self):
        """The pile-up row as the window's settings and the files on show say now (#421)."""
        if self._pileup is None or not hasattr(self, 'pileupBox'):
            return
        st = self._pileup()
        ws = (self.pileupBox, self.pileupTau, self.pileupSigma)
        for w in ws:
            w.blockSignals(True)
        try:
            self.pileupBox.setChecked(bool(st['wanted']))
            self.pileupTau.setValue(float(st['tau'] or 0.0))
            self.pileupSigma.setValue(float(st['sigma'] or 0.0))
        finally:
            for w in ws:
                w.blockSignals(False)
        self.pileupSigma.setEnabled(st['tau'] is not None)
        self.pileupAuto.setEnabled(st['mode'] != 'auto')
        # the per-scan check: shown only while the correction is on (its box ticked) and a result is on show
        show_scan_tau(self.pileupScanTau, self._scanTau() if self._scanTau is not None and st['wanted'] else None)

    def refreshFields(self, own_edit=False):
        """Show the window's preset and options, in the tab's units now, and what can be fitted. After the panel's
        own edit (``own_edit``) only the drop-down, the greying, the fallback label and the background combo and
        terms are brought up to date: a field is never set while it is typed in (setValue would rewrite "1." as 1)."""
        self.refreshPileup()
        st = self._state()
        p, store, base = st['preset'], st['store'], tuple(st['base'])
        fields, lo, _, words = mcapresets.to_legacy(p)
        k = self._scale()
        if own_edit and k == self._shown.get('k'):
            ws = [self.combo, self.f['bg']] + list(self.sumTerms.values())
            for w in ws:
                w.blockSignals(True)
            try:
                self._showTerms(p)
                self._fillCombo(p, store, base)
            finally:
                for w in ws:
                    w.blockSignals(False)
            self._shown = fitfields.shown(self.f, k)
            self._keep(p, k)
        else:
            self._showAll(st, p, store, base, fields, k)
        self._grey(p)
        self.fallback.setVisible(not mcapresets.fittable(p))
        if words:
            addendumtip.tip(self.fallback, FALLBACK_TIP % '; '.join(words), FALLBACK_KEY)
        else:
            self.fallback.setToolTip('')
        multi = bool(self._multiElement())
        if multi != self._multi:            # one element only: the per-element groups fold
            self.lineGroup.setExpanded(multi)
            self.backgroundGroup.setExpanded(multi)
            self._multi = multi
        self.result.setText(self._summary())

    def _showTerms(self, p):
        name = _legacy(p['sum']['terms'])
        self.f['bg'].setCurrentText(name or CUSTOM_TERMS)
        self.f['bg'].setEnabled(name is not None)
        for t, box in self.sumTerms.items():
            box.setChecked(t in p['sum']['terms'])

    def _keep(self, p, k):
        li = p['line']
        self._kept = {'noise': (self.noise.value(), p['sum']['noise_kev']),
                      'lo': (self.boundLo.value(), li['fwhm_bounds_kev'][0]),
                      'hi': (self.boundHi.value(), li['fwhm_bounds_kev'][1])}

    def _showAll(self, st, p, store, base, fields, k):
        fo = dataclasses.replace(st['options'], **fields)
        u = self._unit()
        ws = self._everything()
        for w in ws:
            w.blockSignals(True)
        try:
            self._shown = fitfields.show(self.f, fo, k)
            self._showTerms(p)
            self.width.setCurrentIndex(max(0, self.width.findData(p['sum']['width'])))
            self.noise.setValue(p['sum']['noise_kev'])
            self.escape.setCurrentIndex(max(0, self.escape.findData(p['sum']['escape'])))
            li, b = p['line'], p['background']
            for part in ('tail', 'step'):
                self.lineOn[part].setChecked(li[part]['on'])
                self.lineHeld[part].setCurrentIndex(0 if li[part]['held'] else 1)
            self.pullCentre.setValue(li['pull_centre_ev'])
            self.pullFwhm.setValue(li['pull_fwhm_ev'])
            self.boundLo.setValue(li['fwhm_bounds_kev'][0] * k)
            self.boundHi.setValue(li['fwhm_bounds_kev'][1] * k)
            self.source.setCurrentIndex(max(0, self.source.findData(b['source'])))
            for t, box in self.bgTerms.items():
                box.setChecked(t in b['terms'])
            for key, box in self.scatter.items():
                box.setChecked(bool(b['scatter'][key]))
            self.detector.setCurrentIndex(max(0, self.detector.findData(b['scatter']['detector'])))
            self.other.setCurrentIndex(max(0, self.other.findData(b['scatter']['other_lines'])))
            self._keep(p, k)
            self._fillCombo(p, store, base)
        finally:
            for w in ws:
                w.blockSignals(False)
        self._noise_touched = False
        form = self.sumGroup.form
        for w, text in ((self.f['win'], 'Window half width (%s, 0 = automatic)'),
                        (self.f['fw'], 'Fixed FWHM (%s, 0 = fitted)')):
            form.labelForField(w).setText(text % u)
        self.thisGroup.form.labelForField(self.f['rng']).setText('Energy range (min:max, %s)' % u)
        self.thisGroup.form.labelForField(self.f['cen']).setText('Centres (%s)' % u)
        self.lineGroup.form.labelForField(self.bounds).setText('FWHM bounds (%s)' % u)

    def _fillCombo(self, p, store, base):
        c = self.combo
        c.clear()
        self._keys = []
        for q in mcapresets.BUILT_IN:
            pid = q['meta'].get('id', q['meta']['name'])
            c.addItem(mcapresets.label(q, False))
            c.setItemData(c.count() - 1, mcapresettips.built_in_tip(pid) if pid in mcapresettips.BUILT_IN_SHORT else '',
                          Qt.ToolTipRole)
            self._keys.append(('built-in', pid))
        if store:
            c.insertSeparator(c.count())
            self._keys.append(None)
        for n in mcapresets.user_names(store):
            c.addItem(n)
            c.setItemData(c.count() - 1, (store[n].get('meta') or {}).get('note', ''), Qt.ToolTipRole)
            self._keys.append(('user', n))
        if base not in self._keys:
            base = ('built-in', mcapresets.start_id())
        i = self._keys.index(base)
        ref = store[base[1]] if base[0] == 'user' else mcapresets.built_in(base[1])
        self._modified = not mcapresets.same(p, ref)
        self._baseLabel = c.itemText(i)
        if self._modified:
            c.setItemText(i, self._baseLabel + ' (modified)')
        c.setCurrentIndex(i)
        self._index = i
        user = base[0] == 'user'
        self.renameButton.setEnabled(user)
        self.deleteButton.setEnabled(user)

    def _grey(self, p):
        """The reasons from support() in the tooltips, and what is greyed. A tick that turns a component on (tail,
        step, scatter held, rate blur) and a term tick stay enabled: ticking is how a choice is made and put right. A
        control under such a tick (held/free, elastic, Compton, rate blur, other lines; the detector under the rate
        blur) is greyed while the tick is off; the detector also while support() names the rate blur. Any control is
        greyed while its input is missing (``_missing``). Each tooltip is the control's short sentence, then the note,
        then the pointer to its Addendum entry (what a component needs is said there)."""
        sup = mcapresets.support(p)
        source = p['background']['source']
        for path, w, term in self._controls:
            c = _component(path)
            comp = c['name']
            why = sup.get(path) or sup.get(comp)
            missing = _missing(path)
            short, key = w.property('shortTip') or '', w.property('addendum')

            def say(note):
                """The control's short sentence, the live note after it, and the pointer to its entry. A one-line
                "Greyed: ..." joins the sentence after a semicolon, so that the tooltip stays one sentence."""
                if note.startswith('Greyed: ') and note.count('. ') == 0:
                    text = short.rstrip('.') + '; greyed: ' + note[len('Greyed: '):]
                else:
                    text = short + ('\n\n' + note if note else '')
                addendumtip.tip(w, text, key)
            if term:
                if path == 'background.terms' and source in ('scale', 'held'):
                    note = ('Unused: with the source \'%s\' the per-element fit takes the sum fit\'s background.'
                            % source)
                else:       # support() names no term since fitcore.presets (C1b): kept for a term it names again
                    note = 'Not fitted as it is: %s.' % why if why else ''
                w.setEnabled(not missing)
                say(note)
                continue
            parents = PARENTS.get(path) or ((comp + '.on',) if self._byPath.get(comp + '.on') not in (None, w) else ())
            off = [q for q in parents if not self._byPath[q].isChecked()]
            # a parent's reason greys what sits under it only where this control cannot put it right (the detector
            # under the rate blur); the held/free combos and the scatter's parts are how a reason is put right
            blocked = [sup[q] for q in PARENTS.get(path, ()) if q != comp + '.on' and sup.get(q)]
            w.setEnabled(not (missing or off or blocked))
            if missing:
                note = 'Greyed: %s.' % missing
            elif off:
                note = 'Greyed: tick "%s" first.' % self._byPath[off[-1]].text()
            elif blocked:
                note = 'Greyed: %s.' % blocked[0]
            elif why:
                note = 'Not fitted: %s; fitted without it.' % why
            else:       # what a component needs (the scatter: the beam energies) is in its Addendum entry
                note = ''
            if path == 'background.scatter.rate_blur':
                note = ' '.join(x for x in (note, _law_words(p)) if x)
            say(note)

    # ---- editing -----------------------------------------------------------------------------------------------
    def _fromControls(self):
        """The preset the controls show, and (x_range, centres) in keV."""
        st = self._state()
        p = copy.deepcopy(st['preset'])
        fields = mcapresets.to_legacy(p)[0]
        o = dataclasses.replace(st['options'], **fields)
        xr, cs, wv, fv = fitfields.read(self.f, o, self._shown)
        k = self._shown.get('k', 1.0)
        f, s, li, b = self.f, p['sum'], p['line'], p['background']
        s.update(shape=f['shape'].currentText(), terms=[t for t in mcapresets.TERMS if self.sumTerms[t].isChecked()],
                 half_width_kev=wv, fixed_fwhm_kev=fv, n_peaks=f['npk'].value(), max_peaks=f['mpk'].value(),
                 min_prominence=f['prom'].value(), fix_centres=f['fix'].isChecked(), width=self.width.currentData(),
                 noise_kev=self._read(self.noise, 'noise', 1.0), escape=self.escape.currentData())
        for part in ('tail', 'step'):
            li[part] = {'on': self.lineOn[part].isChecked(), 'held': bool(self.lineHeld[part].currentData())}
        li.update(pull_centre_ev=self.pullCentre.value(), pull_fwhm_ev=self.pullFwhm.value(),
                  fwhm_bounds_kev=[self._read(self.boundLo, 'lo', k), self._read(self.boundHi, 'hi', k)])
        b['source'] = self.source.currentData()
        b['terms'] = [t for t in mcapresets.TERMS if self.bgTerms[t].isChecked()]
        b['scatter'].update({key: box.isChecked() for key, box in self.scatter.items()})
        b['scatter'].update(detector=self.detector.currentData(), other_lines=self.other.currentData())
        return p, (xr, cs)

    def _read(self, spin, key, k):
        shown, kept = self._kept.get(key, (None, None))
        return kept if spin.value() == shown else spin.value() / k      # left as shown: the stored value exactly

    def _edited(self, *_):
        p, this_fit = self._fromControls()
        self._apply(p, this_fit=this_fit, noise_set=True if self._noise_touched else None, own_edit=True)

    def _noiseChanged(self, *_):
        self._noise_touched = True              # the user set the noise (fitlines.noise_set)
        self._edited()

    def _legacyChosen(self, *_):
        terms = mcapresets.LEGACY_TERMS.get(self.f['bg'].currentText())
        if terms is None:
            return
        for t, box in self.sumTerms.items():
            box.blockSignals(True)
            box.setChecked(t in terms)
            box.blockSignals(False)
        self._edited()

    def _termsTicked(self, *_):
        self._edited()                          # refreshFields sets the legacy combo from the ticks

    # ---- presets -----------------------------------------------------------------------------------------------
    def _ask(self, text):
        return QMessageBox.question(self, TITLE, text, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def _chosen(self, i):
        key = self._keys[i] if 0 <= i < len(self._keys) else None
        st = self._state()
        if key is None or key == tuple(st['base']):
            self.refreshFields()
            return
        if self._modified and not self._ask("Discard the changes to '%s'?" % self._baseLabel):
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(self._index)
            self.combo.blockSignals(False)
            return
        p = mcapresets.built_in(key[1]) if key[0] == 'built-in' else copy.deepcopy(st['store'][key[1]])
        self._apply(p, base=key)

    def _rechosen(self, i):
        """The item on show chosen again: with changes, back to the saved preset (asked first)."""
        if i != self._index or not self._modified:
            return
        st = self._state()
        if not self._ask("Discard the changes to '%s'?" % self._baseLabel):
            return
        kind, key = tuple(st['base'])
        p = copy.deepcopy(st['store'][key]) if kind == 'user' and key in st['store'] else (
            mcapresets.built_in(key) or mcapresets.built_in(mcapresets.start_id()))
        self._apply(p, base=(kind, key))

    def _save(self):
        st = self._state()
        kind, key = tuple(st['base'])
        name, ok = QInputDialog.getText(self, 'Save preset', 'Name of the preset:',
                                        text=key if kind == 'user' else '')
        if not ok:
            return
        old = mcapresets.user_match(st['store'], name)
        if old is not None and not self._ask("Replace the preset '%s'?" % old):
            return
        store, words = mcapresets.save_user(st['store'], name, st['preset'])
        if words:
            self._notify(words)
            return
        name = name.strip()
        self._apply(copy.deepcopy(store[name]), base=('user', name), store=store)

    def _rename(self):
        st = self._state()
        kind, old = tuple(st['base'])
        if kind != 'user':
            return
        name, ok = QInputDialog.getText(self, 'Rename preset', 'New name:', text=old)
        if not ok:
            return
        store, words = mcapresets.rename_user(st['store'], old, name)
        if words:
            self._notify(words)
            return
        p = copy.deepcopy(st['preset'])
        p['meta']['name'] = name.strip()
        self._apply(p, base=('user', name.strip()), store=store)

    def _delete(self):
        st = self._state()
        kind, old = tuple(st['base'])
        if kind != 'user' or not self._ask("Delete the preset '%s'?" % old):
            return
        self._apply(mcapresets.built_in(mcapresets.start_id()), base=('built-in', mcapresets.start_id()),
                    store=mcapresets.delete_user(st['store'], old))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.finished.emit(0)
            return
        super().keyPressEvent(event)
