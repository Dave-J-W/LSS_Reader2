"""The absorbers badge's dialog, "Absorbers" (#921; the owner, 2026-12-27).

The owner: "Let's break out the absorbers into their own badge and dialog, and clicking on the badge (or a checkbox in
the badge) turns on dividing all data by the absorbers estimated transmission, thereby turning the signal levels into
relative efficiencies. The absorbers dialog needs a tab with information on the absorber thicknesses themselves."

The switch (``absorbers`` of the global normalisation, ``expgui.divide``) is the badge's checkbox and the one at the top
here. Two tabs: Correction (what the switch divides, for each kind of data, and what it never touches) and Foils (the
six foils' calibrated thicknesses with their errors and where they come from, whether the factors take them
(``calibrated_foils`` of the global value, #961 batch C: on by default, what the layout always did; off, 50 µm Al per
unit), and T(n) at an energy, ``lss_core.absorbers.transmission``). A change applies at once (``valueChanged``: the
whole global value).
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel,
                             QPushButton, QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from lss_core import absorbers as ab
from views import addendumtip

from . import divide as D

FAINT = '#6b7280'
# what the switch divides, for each kind of data (the owner: "there's really only three kinds of data: monitors,
# pilatus, vortex"), and the detector columns of a SPEC scan
CORRECTION = (
    ('Pilatus frames', 'each frame &times; 1/T(n), n from the scan\'s #A: Reflectivity\'s rows, GID, GIXOS, GISAXS, '
                       'their cuts and tracks, the burn tests and the Raw data views'),
    ('Vortex spectra', 'each spectrum &times; 1/T(n): Fluorescence, EXAFS (n per point or per scan) and the burn '
                       'tests'),
    ('Detector columns', 'each point &times; 1/T(n), from the scan\'s Absorber column where it has one, else its #A: '
                         'Alignment\'s curves'),
    ('Monitors, clocks', 'never: Monc and Monp sit upstream of the absorbers; Seconds and Epoch are times'),
)
FOIL_HEADERS = ('Foil (units)', 'Nominal µm', 'Calibrated µm', 'Fit error µm', 'Run to run µm')


def _note(text, parent):
    lab = QLabel(text, parent)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setStyleSheet('color: %s;' % FAINT)
    return lab


def transmission_text(energy_kev, n):
    """The calculator's line for setting ``n`` at ``energy_kev``: the foils in, their thickness, T ± and 1/T."""
    try:
        t = ab.transmission(energy_kev, n)
    except ValueError as e:
        return str(e)
    foils = ' + '.join(str(k) for k in t['foils']) or 'none'
    err = (' ± %.1f %%' % (100 * t['rel_error'])) if t['rel_error'] else ''
    text = ('Foils in: %s (%.1f µm Al) · T = %.4g%s · 1/T = %.4g · nominal 50 µm per unit: T = %.4g'
            % (foils, t['thickness_um'], t['transmission'], err, t['factor'], t['nominal_transmission']))
    if t['aluminium_assumed']:
        text += ' · aluminium assumed above %g keV' % ab.AL_MAX_KEV
    return text


class AbsorbersDialog(QDialog):
    """Absorbers: the switch, a Correction tab and a Foils tab; ``value()`` is the whole global value."""

    valueChanged = pyqtSignal(object)          # the whole value (expgui.divide.value_of), at each change

    def __init__(self, parent=None, value=None):
        super().__init__(parent)
        self.setObjectName('absorbersDialog')
        self.setWindowTitle('Absorbers')
        self.setModal(False)
        self._value = D.value_of(value)
        v = QVBoxLayout(self)
        self.outCheck = QCheckBox('Divide every detector\'s data by the absorbers\' transmission', self)
        self.outCheck.setObjectName('absorbersOutCheckBox')
        addendumtip.tip(self.outCheck, 'Every detector\'s data times 1/T(n), so levels read as relative efficiencies.',
                        'exp.absorbers.out')
        self.outCheck.toggled.connect(self._toggled)
        v.addWidget(self.outCheck)
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName('absorbersTabWidget')
        self.tabs.addTab(self._correction_tab(), 'Correction')
        self.tabs.addTab(self._foils_tab(), 'Foils')
        v.addWidget(self.tabs)
        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton('Close', self)
        close.setObjectName('absorbersClosePushButton')
        close.setDefault(True)
        close.clicked.connect(self.hide)
        row.addWidget(close)
        v.addLayout(row)
        addendumtip.tip(self, 'The absorbers: whether every detector\'s data is divided by their transmission, and the '
                              'foils.', 'exp.absorbers.dialog')
        self.set_value(self._value)

    # ---- the tabs ----

    def _correction_tab(self):
        w = QWidget()
        w.setObjectName('absorbersCorrectionTab')
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        lay.addWidget(QLabel('With the switch on, every detector\'s data is divided by the transmission T(n) of the '
                             'foils at its setting n, so that a level reads as a relative efficiency and scans at '
                             'different settings compare directly:', w))
        lay.itemAt(0).widget().setWordWrap(True)
        rows = ''.join('<tr><td width="130" valign="top"><b>%s</b></td><td valign="top">%s</td></tr>' % r
                       for r in CORRECTION)
        table = QLabel('<table cellspacing="0" cellpadding="3">%s</table>' % rows, w)
        table.setObjectName('absorbersCorrectionLabel')
        table.setWordWrap(True)
        table.setTextFormat(Qt.RichText)
        lay.addWidget(table)
        lay.addWidget(_note('Reflectivity: the patch normalises R to 1 below Qc and measures each join from the '
                            'overlap, with the foils\' ratio as its prior, so R and its errors come out the same '
                            'either way; only the scans\' own rows change.', w))
        lay.addWidget(_note('1/T(n) carries no error of its own, except in the patch\'s prior. Off, every detector\'s '
                            'data is per monitor as collected, the absorbers in.', w))
        lay.addStretch(1)
        return w

    def _foils_tab(self):
        w = QWidget()
        w.setObjectName('absorbersFoilsTab')
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        lay.addWidget(QLabel('SPEC\'s #A gives the setting n, a sum of six binary-weighted foils (n = 52 is foils 4, '
                             '16 and 32). Their aluminium-equivalent thicknesses:', w))
        lay.itemAt(0).widget().setWordWrap(True)
        t = QTableWidget(len(ab.CAL_FOILS_UM), len(FOIL_HEADERS), w)
        t.setObjectName('absorbersFoilsTable')
        t.setHorizontalHeaderLabels(list(FOIL_HEADERS))
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionMode(QAbstractItemView.NoSelection)
        for k, (cal, fit, run) in enumerate(zip(ab.CAL_FOILS_UM, ab.CAL_FOILS_FIT_ERR_UM, ab.CAL_FOILS_RUN_UM)):
            for c, text in enumerate((str(2 ** k), '%.0f' % (ab.UNIT_THICKNESS_UM * 2 ** k), '%.1f' % cal,
                                      '%.1f' % fit, '%.1f' % run)):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                t.setItem(k, c, item)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.setFixedHeight(t.horizontalHeader().height() + sum(t.rowHeight(k) for k in range(t.rowCount())) + 4)
        addendumtip.tip(t, 'The six foils\' calibrated aluminium-equivalent thicknesses and their errors.',
                        'exp.absorbers.foils')
        lay.addWidget(t)
        prov = _note('Measured at %g keV on 389 joins of the owner\'s reflectivity data across which Monc/Monp did not '
                     'change (fit error: the fit\'s; run to run: leave one run out, 17 runs); checked against energy '
                     'scans at 7.1–7.8 keV. Used with aluminium\'s μ at the scan\'s energy (NIST SRD 126) up to %g keV; '
                     'above, aluminium is assumed. A ratio\'s error: the run-to-run spreads of the foils that differ, '
                     'in quadrature, with %.1f %% per step.'
                     % (ab.CAL_ENERGY_KEV, ab.AL_MAX_KEV, 100 * ab.CAL_STEP_SCATTER), w)
        prov.setObjectName('absorbersProvenanceLabel')
        lay.addWidget(prov)
        # #961 batch C: whether the factors take them, the one absorber setting that had no control in the layout
        self.calibratedCheck = QCheckBox('Calibrated foils where known', w)
        self.calibratedCheck.setObjectName('absorbersCalibratedFoilsCheckBox')
        addendumtip.tip(self.calibratedCheck, 'Every absorber factor from these calibrated thicknesses where known; '
                                              'off, 50 µm Al per unit.', 'exp.absorbers.calibrated-foils')
        self.calibratedCheck.toggled.connect(self._calibrated_toggled)
        lay.addWidget(self.calibratedCheck)
        lo, hi = ab.CAL_RANGE_KEV
        known = _note('Known at every energy of the aluminium table, %g to %g keV, the default; off, every experiment '
                      'takes 50 µm of aluminium per unit at the scan\'s energy, and its recipe says so.' % (lo, hi), w)
        known.setObjectName('absorbersCalibratedFoilsLabel')
        lay.addWidget(known)
        calc = QHBoxLayout()
        calc.addWidget(QLabel('Setting n', w))
        self.settingSpin = QSpinBox(w)
        self.settingSpin.setObjectName('absorbersSettingSpinBox')
        self.settingSpin.setRange(0, 2 ** len(ab.CAL_FOILS_UM) - 1)
        self.settingSpin.setValue(24)
        addendumtip.tip(self.settingSpin, 'A setting n, as SPEC\'s #A gives it.', 'exp.absorbers.calculator')
        calc.addWidget(self.settingSpin)
        calc.addWidget(QLabel('at', w))
        self.energySpin = QDoubleSpinBox(w)
        self.energySpin.setObjectName('absorbersEnergySpinBox')
        self.energySpin.setRange(ab.AL_MU_RHO[0][0], ab.AL_MU_RHO[-1][0])
        self.energySpin.setDecimals(2)
        self.energySpin.setSingleStep(0.1)
        self.energySpin.setSuffix(' keV')
        self.energySpin.setValue(ab.CAL_ENERGY_KEV)
        addendumtip.tip(self.energySpin, 'The energy, the open file\'s when it has one.', 'exp.absorbers.calculator')
        calc.addWidget(self.energySpin)
        calc.addStretch(1)
        lay.addLayout(calc)
        self.transmissionLabel = QLabel(w)
        self.transmissionLabel.setObjectName('absorbersTransmissionLabel')
        self.transmissionLabel.setWordWrap(True)
        self.transmissionLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.transmissionLabel)
        self.settingSpin.valueChanged.connect(self._calculate)
        self.energySpin.valueChanged.connect(self._calculate)
        self._calculate()
        lay.addStretch(1)
        return w

    def _calculate(self, *_a):
        self.transmissionLabel.setText(transmission_text(self.energySpin.value(), self.settingSpin.value()))

    # ---- the value ----

    def value(self):
        return dict(self._value)

    def set_value(self, value):
        """Show ``value`` (None: the default) without saying it."""
        self._value = D.value_of(value)
        for box, key in ((self.outCheck, 'absorbers'), (self.calibratedCheck, 'calibrated_foils')):
            box.blockSignals(True)
            box.setChecked(self._value[key])
            box.blockSignals(False)

    def set_energy(self, energy_kev):
        """The calculator at the open file's energy (keV; None: left as it is)."""
        if energy_kev is not None and energy_kev > 0:
            self.energySpin.setValue(float(energy_kev))

    def _toggled(self, on):
        self._changed(absorbers=bool(on))

    def _calibrated_toggled(self, on):
        self._changed(calibrated_foils=bool(on))

    def _changed(self, **kw):
        new = D.value_of(dict(self._value, **kw))
        if new == self._value:
            return
        self._value = new
        self.valueChanged.emit(self.value())
