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

MCA_ESCAPE_TEXT = (('strip', 'strip (Reed\'s fraction)'), ('auto', 'auto (fitted where it matters)'), ('fit', 'fitted'),
                   ('none', 'none'))
MCA_WIDTH_TEXT = (('auto', 'auto (detector for one spectrum, the sum for a series)'), ('detector', 'from the detector'),
                  ('sum', 'from the sum'))
HELD_TEXT = ((True, 'held: fitted on the sums, then held at each point'), (False, 'free at each point'))
HELD_TIP = ('Held: its size is fitted once on the sums and then held in proportion to the line at each point, so '
            'it adds no free number per point; free: fitted at each point.')
CUSTOM_TERMS = 'custom terms'
FALLBACK = "Fitted as today's fit until fitbench's presets are synced"
NO_DETECTOR = 'no rate law ships yet'
TITLE = 'Fit options'

COMBO_TIP = ('A preset holds every choice of the MCA fit: the sum fit\'s shape, background, width and escapes, the '
             'line model of the per-element fits (tail, step, pulls) and their background. The line itself (its '
             'centres) and the energy range come from the scan and the Range field, below in "This fit", and are not '
             'part of a preset. The built-ins come first; your own, saved with "Save preset…", after the line. '
             '"(modified)": the options differ from the preset chosen.')
KEPT = (' Typed in the MCA tab\'s units, eV as its axis and Range field (channels with the calibration off); the fit '
        'gets keV.')
WIDTH_TIP = ('The reader\'s fit (not XeRay\'s): where the line width comes from. "From the detector" fixes it at the '
             'detector\'s resolution at the first centre (the element\'s line), or at the line XeRay found when no '
             'centre is given: FWHM = sqrt(noise^2 + 8 ln2 x 3.65 eV x 0.115 x E); the Fixed FWHM above is then '
             'ignored. "From the sum" fits it on the sum of the selected spectra and holds it for each. "Auto", the '
             'default (the owner, #308 item 2; #334): the detector for one spectrum, the sum for a series (on a public '
             'blank with a known line, one spectrum\'s bias went from -8 % to -2 % with honest errors; OUTPUT_DECISIONS '
             '2026-12-01). The detector\'s width needs the detector\'s own noise (measured 0.065 and 0.105 keV on the '
             'owner\'s two readouts) and reads about 6 % low with real line shapes (C69), 32 % low where the line is '
             '1.65 x the model\'s width. The Script pane writes detector_width=None, True or False to match.')
NOISE_TIP = ('The detector\'s electronic noise as a FWHM (keV): calibrate it on a strong peak, noise^2 = FWHM^2 - 8 ln2 '
             'x 3.65 eV x 0.115 x E (0.12 keV is typical of a Vortex; an assumption). Once you change it, the reader '
             'remembers that you set it: only then does the fit chosen from the conditions (Preferences) use a fit '
             'with the width from the detector. Until you set it, Fit lines measures the noise from the elastic '
             'peak\'s width on the series\' sum wherever the beam energy is known (#Energy, else the scan\'s '
             'wavelength; #459), and uses that in place of 0.12 keV; the Messages pane says what it measured, or why '
             'it could not (the elastic outside the spectra, a line on it, a poor fit).')
ESCAPE_TIP = ('The reader\'s fit (not XeRay\'s): the Si K escape peaks. "Strip", the default until the owner chooses '
              '(#261): before fitting, subtract each spectrum\'s escape spectrum, what was measured 1.740 keV higher '
              'times Reed\'s escape fraction (about 0.1 % at 10 keV; constants from memory). Under 10 keV the '
              'elastic\'s escape peak at 8.26 keV sits under Zn Ka (C42). "Auto": the escape\'s size and offset fitted '
              'on the series\' sum, and then kept as a free term of each spectrum, only where it is large under the '
              'line\'s box and apart from the line (the gate, set on the ten public blanks); elsewhere the strip. On '
              'the 6.1 keV blanks it took the Ti K bias from -8 % to +1 % and the limits\' coverage from 0.60 to 0.96; '
              'at 9.2 and 10 keV it never fits the escape (C92). "Fitted": always fitted (worse where the line sits on '
              'the escape, Ni K at 9.2 keV). "None": no escape treatment. What was done is said in the Messages pane.')


def _legacy(terms):
    """The old background name of a set of terms, or None."""
    return next((n for n, ts in mcapresets.LEGACY_TERMS.items() if tuple(terms) == tuple(ts)), None)


def _missing(path):
    """Why the input a control needs is missing, or None. Nothing to check yet: after fitbench's presets are synced the
    inputs they name plug in here (the points' beam energies for the held scatter, a rate law file for the rate
    blur; #636 section 1)."""
    return None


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


def _combo(parent, items, name, tip):
    c = QComboBox(parent)
    c.setObjectName(name)
    for key, text in items:
        c.addItem(text, key)
    c.setToolTip(tip)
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
        b.setToolTip(tip + ' Click the title to fold or unfold the group.')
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
    ``summary()`` (the result)."""

    finished = pyqtSignal(int)          # as a dialog's: the window's dock hides on it

    def __init__(self, parent, state, apply, notify, scale, unit, fitNow, saveToWorkbook, multiElement, summary):
        super().__init__(parent)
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
        self.combo.setToolTip(COMBO_TIP)
        lay.addWidget(self.combo)
        self.saveButton = QPushButton('Save preset…', self)
        self.saveButton.setObjectName('mcaPresetSavePushButton')
        self.saveButton.setToolTip('Keep the options as they are now as a preset of your own, under a name you give '
                                   '(kept in the preferences). A built-in\'s name is refused.')
        self.renameButton = QPushButton('Rename…', self)
        self.renameButton.setObjectName('mcaPresetRenamePushButton')
        self.renameButton.setToolTip('Rename the preset of your own that is chosen (built-ins keep their names).')
        self.deleteButton = QPushButton('Delete preset', self)
        self.deleteButton.setObjectName('mcaPresetDeletePushButton')
        self.deleteButton.setToolTip('Delete the preset of your own that is chosen (asked first); the options go '
                                     'back to today\'s fit.')
        buttons = QHBoxLayout()
        for b in (self.saveButton, self.renameButton, self.deleteButton):
            buttons.addWidget(b)
        lay.addLayout(buttons)
        self.fallback = QLabel(FALLBACK, self)
        self.fallback.setObjectName('mcaPresetFallbackLabel')
        self.fallback.setWordWrap(True)
        lay.addWidget(self.fallback)

        # the sum fit: the old dialog's widgets
        g = self.sumGroup = _Collapsible('Sum fit (Fit lines)', 'mcaPresetSumGroup',
                                         'How Fit lines fits the sum of the selected spectra and each spectrum.', self)
        fo = st['options']
        self.f = f = fitfields.fields(g.content, fo)
        f['bg'].addItem(CUSTOM_TERMS)
        f['bg'].model().item(f['bg'].count() - 1).setEnabled(False)      # shown, never chosen
        f['bg'].setToolTip(f['bg'].toolTip() + ' The terms\' ticks below set it too; a set that is none of these '
                           'names shows "' + CUSTOM_TERMS + '".')
        f['win'].setToolTip('Half width of each line\'s fit window; 0: three times the line\'s estimated FWHM (at '
                            'least 6 points). Lines whose windows overlap are fitted together.' + KEPT)
        f['fw'].setToolTip('A fixed FWHM for every line (e.g. the detector\'s resolution, about 150 eV at 6 keV); 0: '
                           'fitted, or as "Line width" below says.' + KEPT)
        f['rng'].setToolTip('The energy range to fit, "min:max"; empty: the Range field\'s.' + KEPT)
        f['cen'].setToolTip('Line energies to start from, comma-separated, e.g. 8047.8 for Cu Ka1; empty: found '
                            'automatically. Fit lines then fits the first one (the element\'s line) and needs it '
                            'inside the range.' + KEPT + ' Options saved before 2026-12-08 held the number as typed: '
                            'an energy no line can have in keV (a centre of 100 or more) is read as eV.')
        self.sumTerms = self._ticks(g.content, 'sum.terms')
        self.width = _combo(g.content, MCA_WIDTH_TEXT, 'mcaFitWidthComboBox', WIDTH_TIP)
        self.noise = QDoubleSpinBox(g.content)
        self.noise.setObjectName('mcaFitNoiseSpinBox')
        self.noise.setRange(0.0, 1.0)
        self.noise.setDecimals(3)
        self.noise.setSingleStep(0.005)
        self.noise.setSuffix(' keV')
        self.noise.setToolTip(NOISE_TIP)
        self.escape = _combo(g.content, MCA_ESCAPE_TEXT, 'mcaFitEscapeComboBox', ESCAPE_TIP)
        for lab, w in (('Shape', f['shape']), ('Background', f['bg']),
                       ('Terms', _row(g.content, *self.sumTerms.values())),
                       ('Peaks (0 = automatic)', f['npk']), ('At most', f['mpk']), ('Sensitivity (sigma)', f['prom']),
                       ('Window half width', f['win']), ('Fixed FWHM', f['fw'])):
            g.form.addRow(lab, w)
        g.form.addRow(f['fix'])
        for lab, w in (('Line width', self.width), ('Detector noise (FWHM)', self.noise), ('Si escapes', self.escape)):
            g.form.addRow(lab, w)
        lay.addWidget(g)

        # the line of the per-element fits
        g = self.lineGroup = _Collapsible('Line (per-element fits)', 'mcaPresetLineGroup',
                                          "The line model of each element's fits.", self)
        self.lineOn, self.lineHeld = {}, {}
        for part, text in (('tail', 'Tail'), ('step', 'Step')):
            on = QCheckBox(text, g.content)
            on.setObjectName(_name('line.%s.on' % part))
            held = _combo(g.content, HELD_TEXT, _name('line.%s.held' % part), HELD_TIP)
            self.lineOn[part], self.lineHeld[part] = on, held
            self._add('line.%s.on' % part, on)
            self._add('line.%s.held' % part, held)
            g.form.addRow(_row(g.content, on, held))
        self.pullCentre = self._spin(g.content, 'line.pull_centre_ev', 0.0, 1000.0, 1, ' eV')
        self.pullFwhm = self._spin(g.content, 'line.pull_fwhm_ev', 0.0, 1000.0, 1, ' eV')
        self.boundLo = self._spin(g.content, 'line.fwhm_bounds_kev', 0.0, 1e6, 4, '', name='_lo')
        self.boundHi = self._spin(g.content, 'line.fwhm_bounds_kev', 0.0, 1e6, 4, '', name='_hi')
        self.bounds = _row(g.content, self.boundLo, QLabel('to', g.content), self.boundHi)
        g.form.addRow('Pull on centre', self.pullCentre)
        g.form.addRow('Pull on FWHM', self.pullFwhm)
        g.form.addRow('FWHM bounds', self.bounds)
        lay.addWidget(g)

        # the background of the per-element fits
        g = self.backgroundGroup = _Collapsible('Background (per-element fits)', 'mcaPresetBackgroundGroup',
                                                "Where each element's fit gets its background.", self)
        self.source = _combo(g.content, [(s, s) for s in mcapresets.SOURCES], _name('background.source'), '')
        self._add('background.source', self.source, 'own: a polynomial of its own; scale: the sum fit\'s, scaled; '
                  'held: the sum fit\'s, held.')
        self.bgTerms = self._ticks(g.content, 'background.terms')
        self.scatter = {}
        for key, text in (('on', 'Scatter held'), ('elastic', 'elastic'), ('compton', 'Compton'),
                          ('rate_blur', 'rate blur')):
            box = QCheckBox(text, g.content)
            box.setObjectName(_name('background.scatter.' + key))
            self.scatter[key] = box
            self._add('background.scatter.' + key, box)
        self.detector = QComboBox(g.content)
        self.detector.setObjectName('mcaPresetDetectorComboBox')
        for d in mcapresets.DETECTORS or ():
            self.detector.addItem(str(d), d)
        if not mcapresets.DETECTORS:
            self.detector.addItem(NO_DETECTOR, None)
        self._add('background.scatter.detector', self.detector, 'The detector whose count-rate law blurs the scatter.')
        self.other = _combo(g.content, [(s, s) for s in mcapresets.OTHER_LINES],
                            _name('background.scatter.other_lines'), '')
        self._add('background.scatter.other_lines', self.other, 'family: the other lines of the element\'s family '
                  'held with the scatter; none: left to the fit.')
        g.form.addRow('Source', self.source)
        g.form.addRow('Terms', _row(g.content, *self.bgTerms.values()))
        g.form.addRow(self.scatter['on'])
        g.form.addRow(_row(g.content, self.scatter['elastic'], self.scatter['compton'], self.scatter['rate_blur'],
                           indent=18))
        g.form.addRow('Detector', _row(g.content, self.detector, indent=18))
        g.form.addRow('Other lines', self.other)
        lay.addWidget(g)

        # this fit: not part of a preset
        g = self.thisGroup = _Collapsible('This fit', 'mcaPresetThisFitGroup',
                                          'What this fit is of: the range and the line, which come from the scan, not '
                                          'from a preset; the last result.', self)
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
    def _add(self, path, w, own=''):
        c = _component(path)
        w.setProperty('baseTip', ((own + ' ') if own else '') + c.get('tooltip', ''))
        w.setToolTip(w.property('baseTip'))
        self._controls.append((path, w, path.endswith('.terms')))
        self._byPath.setdefault(path, w)

    def _ticks(self, parent, path):
        out = {}
        for t in mcapresets.TERMS:
            box = QCheckBox(t, parent)
            box.setObjectName(_name('%s.%s' % (path, t)))
            out[t] = box
            self._add(path, box, 'The polynomial\'s %s term.' % t)
        return out

    def _spin(self, parent, path, lo, hi, decimals, suffix, name=''):
        s = QDoubleSpinBox(parent)
        s.setObjectName(_name(path) + name)
        s.setRange(lo, hi)
        s.setDecimals(decimals)
        s.setSuffix(suffix)
        self._add(path, s)
        return s

    def _everything(self):
        return [self.combo] + [self.f[n] for n in fitfields.NAMES] + [w for _, w, _ in self._controls] + [
            self.width, self.noise, self.escape]

    # ---- showing -----------------------------------------------------------------------------------------------
    def refreshFields(self, own_edit=False):
        """Show the window's preset and options, in the tab's units now, and what can be fitted. After the panel's
        own edit (``own_edit``) only the drop-down, the greying, the fallback label and the background combo and
        terms are brought up to date: a field is never set while it is typed in (setValue would rewrite "1." as 1)."""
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
        self.fallback.setToolTip('This preset holds parts the reader cannot fit until fitbench\'s presets are synced '
                                 '(gidder\'s sync), so Fit lines fits today\'s parts in their place: '
                                 + '; '.join(words) + '.' if words else '')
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
            c.setItemData(c.count() - 1, mcapresets.BUILT_IN_TIPS.get(pid, ''), Qt.ToolTipRole)
            self._keys.append(('built-in', pid))
        if store:
            c.insertSeparator(c.count())
            self._keys.append(None)
        for n in mcapresets.user_names(store):
            c.addItem(n)
            c.setItemData(c.count() - 1, (store[n].get('meta') or {}).get('note', ''), Qt.ToolTipRole)
            self._keys.append(('user', n))
        if base not in self._keys:
            base = ('built-in', mcapresets.TODAY)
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
        step, scatter held) and a term tick stay enabled: ticking is how a choice is made and put right. A control
        under such a tick (held/free, elastic, Compton, rate blur, the detector, other lines) is greyed while the
        tick is off or support() names the component; any control is greyed while its input is missing
        (``_missing``). COMPONENTS' ``needs`` only add words to the tooltip."""
        sup = mcapresets.support(p)
        source = p['background']['source']
        for path, w, term in self._controls:
            c = _component(path)
            comp = c['name']
            why = sup.get(path) or sup.get(comp)
            missing = _missing(path)
            tip = w.property('baseTip') or ''
            if term:
                if path == 'background.terms' and source in ('scale', 'held'):
                    note = ('Unused: with the source \'%s\' the per-element fit takes the sum fit\'s background.'
                            % source)
                else:
                    note = 'Not fitted as it is: %s.' % why if why else ''
                w.setEnabled(not missing)
                w.setToolTip(tip + ('\n\n' + note if note else ''))
                continue
            tick = self._byPath.get(comp + '.on')
            under = tick is not None and tick is not w
            off = under and not tick.isChecked()
            w.setEnabled(not (missing or (under and (off or why))))
            if missing:
                note = 'Greyed: %s.' % missing
            elif why:
                note = ('Greyed: %s.' if under else 'Not fitted yet: %s; fitted as today\'s fit.') % why
            elif off:
                note = 'Greyed: tick "%s" first.' % tick.text()
            elif c.get('needs') and tick is w:
                note = 'Ticked, it %s.' % '; '.join(c['needs'])
            else:
                note = ''
            w.setToolTip(tip + ('\n\n' + note if note else ''))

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
            mcapresets.built_in(key) or mcapresets.built_in(mcapresets.TODAY))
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
        self._apply(mcapresets.built_in(mcapresets.TODAY), base=('built-in', mcapresets.TODAY),
                    store=mcapresets.delete_user(st['store'], old))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.finished.emit(0)
            return
        super().keyPressEvent(event)
