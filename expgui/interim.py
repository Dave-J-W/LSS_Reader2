"""Settings › Experiment options (interim): one experiment's hidden settings, in a temporary home (#961 batch C).

The owner, 2027-01-01: "on all the hidden options you are finding: make accessible in the detector GUI panels
(pilatus, vortex, monitors) or if only applicable to a single experiment-type, find somewhere to put for now until
we decide whether to make it a preferences dialog, a new experiment subtab, or to integrate into existing experiment
subtabs."

Each setting here changes one experiment's numbers and had no control in the layout, only in the hosted old
Preferences or the old GUI's own dialogs (the settings that apply across a data type went to "Monitors and
detectors" and the Absorbers dialog). Each control reads and writes the preference the layout's code already reads,
so nothing changes for a user who touches nothing; a change is kept through ``expgui.prefs.LayoutPrefs`` (through
the old window when the layout was opened from it, as File › Preferences… keeps it) and taken when the code reads it:

- **Reflectivity**, at its next reduction (``ReflModel.follow_preferences``; its recipe names each away from its
  default): ``patch_foil_prior``, ``ref_low_background``, ``ref_keep_saturated``, the three rows File › Preferences…
  also has;
- **GID**, when a file opens (``GIDModel.reset_file``): ``peak_fit``, the line cuts' peak-fit options, a structure,
  shown here; its editor is the old GUI's Fit options…, which GID › Map & cuts (classic) › Cuts borrows;
- **Fluorescence**, its line fits (XFNTR), when a file opens (``fluo.current_fit_settings``): ``mca_fit_data_weights``,
  ``mca_fit_recommended`` and ``mca_elements`` as ticks; ``mca_preset``, ``mca_fit`` and ``mca_line_options``,
  structures, shown here: their editor is the old GUI's MCA › Fit setup, which the layout lacks (parity gap
  ``mca-fit-options``).

The dialog is built with the window, hidden, and reads the preferences afresh whenever it shows (the old GUI or
File › Preferences… may have changed them).
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QGroupBox, QHBoxLayout, QLabel, QPushButton,
                             QVBoxLayout)

from views import addendumtip

FAINT = '#6b7280'
TITLE = 'Experiment options (interim)'
INTRO = ('A temporary home for the settings that change one experiment\'s numbers and had no control in the layout, '
         'until the owner chooses between a preferences dialog, a new experiment subtab, or the existing subtabs. '
         'Each edits the preference the old GUI shares.')
ENTRY = {'dialog': 'exp.interim', 'reflectivity': 'exp.interim.reflectivity', 'gid': 'exp.interim.gid',
         'fluorescence': 'exp.interim.fluorescence'}
# the preferences each control edits, and their defaults as the code reads them (lss_core.preferences.DEFAULTS)
TICKS = {'foil_prior': 'patch_foil_prior', 'keep_saturated': 'ref_keep_saturated',
         'data_weights': 'mca_fit_data_weights', 'recommended': 'mca_fit_recommended', 'elements': 'mca_elements'}
LOW_BACKGROUND = 'ref_low_background'
ESCAPES = {True: 'escapes stripped', False: 'no escapes', 'auto': 'escapes where found', 'fit': 'escapes fitted'}


def _note(text, parent):
    lab = QLabel(text, parent)
    lab.setWordWrap(True)
    lab.setStyleSheet('color: %s;' % FAINT)
    return lab


def fit_options_text(o, unit=''):
    """A ``FitOptions`` in a few words: its shape, background, peaks, prominence, and its window, range, centres and
    FWHM where set (``unit``: of its x, '' for none)."""
    from lss_core.fitcore import peaks
    u = (' ' + unit) if unit else ''
    parts = [o.shape, '%s background' % peaks.background_name(o),
             ('as many peaks as found, up to %d' % o.max_peaks) if not o.n_peaks else
             ('%d peak%s' % (o.n_peaks, '' if o.n_peaks == 1 else 's')),
             'prominence %g σ' % o.min_prominence]
    if o.window:
        parts.append('window ±%g%s' % (o.window, u))
    if o.x_range is not None:
        parts.append('range %g to %g%s' % (o.x_range[0], o.x_range[1], u))
    if o.centres:
        parts.append('centres %s%s%s' % (', '.join('%g' % c for c in o.centres), u, ' (fixed)' if o.fix_centres else ''))
    if o.fwhm:
        parts.append('FWHM %g%s' % (o.fwhm, u))
    return ', '.join(parts)


def peak_fit_text(p):
    """GID's line cuts' peak-fit options as the preferences ``p`` hold them (``peak_fit``), what ``GIDModel.reset_file``
    takes: 'Peak fits: gaussian, linear background, …'."""
    from lss_core.fitcore import peaks
    return 'Peak fits: %s.' % fit_options_text(peaks.options_from_dict(p.get('peak_fit')))


def line_options_text(lo):
    """Fit lines' line options (``fitlines.line_options``) in a few words: the width, the noise, the escapes, the
    pile-up."""
    from lss_core import fitlines
    mode = fitlines.pileup_mode(lo)
    pile = {'auto': 'pile-up auto', True: 'pile-up on', False: 'pile-up off'}[mode]
    if mode is not False and lo.get('pileup_tau_us') is not None:
        pile += ' (τ %g µs)' % float(lo['pileup_tau_us'])
    return 'width %s, noise %g keV, %s, %s' % (lo.get('width'), float(lo.get('noise_kev')),
                                             ESCAPES.get(lo.get('strip_escape'), 'escapes %s' % lo.get('strip_escape')),
                                             pile)


def mca_fit_text(p):
    """Fluorescence's line fits as the preferences ``p`` hold them (``fluo.current_fit_settings``, what
    ``FluoModel.reset_file`` takes): the preset, the line fit and the line options."""
    from lss_core import mcapresets
    from .fluo import current_fit_settings
    cs = current_fit_settings(p)
    pre = cs['preset']
    if isinstance(pre, dict):
        preset = mcapresets.label(pre, not mcapresets.same(pre, mcapresets.base_of(pre)))
    else:
        preset = mcapresets.label(mcapresets.built_in(mcapresets.DEFAULT), False)
    return 'Preset: %s. Line fit: %s. Lines: %s.' % (preset, fit_options_text(cs['fit_options'], 'keV'),
                                                     line_options_text(cs['line_options']))


class InterimDialog(QDialog):
    """Experiment options (interim): a group per experiment, each control on the preference the code reads."""

    def __init__(self, window=None, parent=None):
        super().__init__(parent if parent is not None else window)
        self.window = window
        self.setObjectName('interimDialog')
        self.setWindowTitle(TITLE)
        self.setModal(False)
        v = QVBoxLayout(self)
        self.introLabel = QLabel(INTRO, self)
        self.introLabel.setObjectName('interimIntroLabel')
        self.introLabel.setWordWrap(True)
        v.addWidget(self.introLabel)
        v.addWidget(self._reflectivity())
        v.addWidget(self._gid())
        v.addWidget(self._fluorescence())
        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton('Close', self)
        close.setObjectName('interimClosePushButton')
        close.setDefault(True)
        close.clicked.connect(self.hide)
        row.addWidget(close)
        v.addLayout(row)
        addendumtip.tip(self, 'One experiment\'s settings that had no control in the layout, here for now.',
                        ENTRY['dialog'])
        self.refresh()

    # ---- the groups ----

    def _check(self, parent, text, name, key, tip, entry):
        b = QCheckBox(text, parent)
        b.setObjectName(name)
        addendumtip.tip(b, tip, entry)
        b.toggled.connect(lambda on, k=TICKS[key]: self._write(k, bool(on)))
        return b

    def _reflectivity(self):
        box = QGroupBox('Reflectivity', self)
        box.setObjectName('interimReflectivityGroupBox')
        lay = QVBoxLayout(box)
        e = ENTRY['reflectivity']
        self.foilPriorCheck = self._check(box, 'Foil prior at each join (joint fit)', 'interimFoilPriorCheckBox',
                                          'foil_prior', 'Each join\'s fitted factor combined with the calibrated '
                                          'foils\' ratio, weighted by their errors.', e)
        lay.addWidget(self.foilPriorCheck)
        row = QHBoxLayout()
        row.addWidget(QLabel('One count more per box below', box))
        self.lowBackgroundSpin = QDoubleSpinBox(box)
        self.lowBackgroundSpin.setObjectName('interimLowBackgroundSpinBox')
        self.lowBackgroundSpin.setRange(0.0, 100.0)             # as the Preferences row's box
        self.lowBackgroundSpin.setSingleStep(0.5)
        self.lowBackgroundSpin.setDecimals(1)
        self.lowBackgroundSpin.setSuffix(' background counts per box')
        self.lowBackgroundSpin.setKeyboardTracking(False)        # one write per value, not per keystroke
        addendumtip.tip(self.lowBackgroundSpin, 'Below this mean background count per box, a point\'s error gets one '
                                                'count more in each box.', e)
        self.lowBackgroundSpin.valueChanged.connect(lambda x: self._write(LOW_BACKGROUND, float(x)))
        row.addWidget(self.lowBackgroundSpin)
        row.addStretch(1)
        lay.addLayout(row)
        self.keepSaturatedCheck = self._check(box, 'Keep points with saturated pixels', 'interimKeepSaturatedCheckBox',
                                              'keep_saturated', 'Keep the points whose boxes hold a saturated pixel, '
                                              'as before, instead of leaving them out.', e)
        lay.addWidget(self.keepSaturatedCheck)
        note = _note('Taken at Reflectivity\'s next reduction; its recipe names each one away from its default.', box)
        note.setObjectName('interimReflectivityLabel')
        lay.addWidget(note)
        return box

    def _gid(self):
        box = QGroupBox('GID', self)
        box.setObjectName('interimGidGroupBox')
        lay = QVBoxLayout(box)
        e = ENTRY['gid']
        self.peakFitLabel = QLabel(box)
        self.peakFitLabel.setObjectName('interimPeakFitLabel')
        self.peakFitLabel.setWordWrap(True)
        self.peakFitLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.peakFitLabel, 'The line cuts\' peak-fit options, which GID takes when a file opens.', e)
        lay.addWidget(self.peakFitLabel)
        row = QHBoxLayout()
        note = _note('Taken when a file opens. Set with Fit options… on GID › Map & cuts (classic) › Cuts, the old '
                     'GUI\'s editor.', box)
        note.setObjectName('interimGidLabel')
        row.addWidget(note, 1)
        self.classicButton = QPushButton('Map && cuts (classic)', box)   # && shows one &
        self.classicButton.setObjectName('interimClassicPushButton')
        addendumtip.tip(self.classicButton, 'Shows GID › Map & cuts (classic), whose Cuts › Fit options… edit these.',
                        e)
        self.classicButton.clicked.connect(self.show_classic)
        row.addWidget(self.classicButton)
        lay.addLayout(row)
        return box

    def _fluorescence(self):
        box = QGroupBox('Fluorescence', self)
        box.setObjectName('interimFluorescenceGroupBox')
        lay = QVBoxLayout(box)
        e = ENTRY['fluorescence']
        self.dataWeightsCheck = self._check(box, 'Data weights (least squares), not Poisson',
                                            'interimDataWeightsCheckBox', 'data_weights',
                                            'Fit lines weighs each channel by its data, as before, instead of the '
                                            'model (Poisson).', e)
        self.recommendedCheck = self._check(box, 'Method from the conditions (the recommender)',
                                            'interimRecommendedCheckBox', 'recommended',
                                            'Each file opened starts with the recommender picking the fit method.', e)
        self.elementsCheck = self._check(box, 'Per-element fits after the sum', 'interimElementsCheckBox', 'elements',
                                         'Each file opened starts with each detector element fitted after the sum.', e)
        for b in (self.dataWeightsCheck, self.recommendedCheck, self.elementsCheck):
            lay.addWidget(b)
        self.mcaFitLabel = QLabel(box)
        self.mcaFitLabel.setObjectName('interimMcaFitLabel')
        self.mcaFitLabel.setWordWrap(True)
        self.mcaFitLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.mcaFitLabel, 'The line fits\' preset, options and line options, which Fluorescence takes '
                                          'when a file opens.', e)
        lay.addWidget(self.mcaFitLabel)
        note = _note('Taken when a file opens (File › Reload takes them now); the page\'s own ticks then follow that '
                     'file. The preset and the options are set in the old GUI\'s MCA › Fit setup.', box)
        note.setObjectName('interimFluorescenceLabel')
        lay.addWidget(note)
        return box

    # ---- the preferences ----

    def prefs(self):
        """The preferences as the layout reads them now: the old window's, where the layout was opened from one, else
        the file (``expgui.prefs.LayoutPrefs``)."""
        from lss_core import preferences
        if self.window is None:
            return preferences.load()
        from . import prefs as layout_prefs
        return layout_prefs.LayoutPrefs(self.window).prefs

    def refresh(self):
        """Every control and summary from the preferences as they are now, without writing any."""
        from lss_core import preferences
        from . import prefs as layout_prefs
        p = self.prefs()
        d = preferences.DEFAULTS
        boxes = {'foil_prior': self.foilPriorCheck, 'keep_saturated': self.keepSaturatedCheck,
                 'data_weights': self.dataWeightsCheck, 'recommended': self.recommendedCheck,
                 'elements': self.elementsCheck}
        for key, box in boxes.items():
            box.blockSignals(True)
            box.setChecked(bool(p.get(TICKS[key], d[TICKS[key]])))
            box.blockSignals(False)
        self.lowBackgroundSpin.blockSignals(True)
        self.lowBackgroundSpin.setValue(layout_prefs.low_background(p))
        self.lowBackgroundSpin.blockSignals(False)
        self.peakFitLabel.setText(peak_fit_text(p))
        self.mcaFitLabel.setText(mca_fit_text(p))
        self.classicButton.setEnabled(self.window is not None and ('gid', 'classic') in getattr(self.window, 'pages',
                                                                                               {}))

    def _write(self, key, value):
        """Keep ``value`` as the preference ``key``, as File › Preferences… keeps it (``LayoutPrefs.setPreference``:
        through the old window when the layout was opened from it; a failed save said once), then show what holds."""
        if self.window is not None:
            from . import prefs as layout_prefs
            layout_prefs.LayoutPrefs(self.window).setPreference(key, value)
        else:
            from lss_core import preferences
            p = preferences.load()
            p[key] = value
            preferences.save(p)
        self.refresh()

    def show_classic(self):
        """GID › Map & cuts (classic) on show: its Cuts › Fit options… edit the peak fits' options."""
        if self.window is not None:
            self.window.goto('gid', 'classic')

    def showEvent(self, event):
        self.refresh()
        super().showEvent(event)
