"""The Experiment layout's error model: each experiment's own terms and the monitor's, shared (gap 4g, mockup e2).

The owner, 2026-12-23, on mockups e1-e3: "E2, with refinements to the per experiment error models on the to dos. The
one thing in common is the monitor's contribution". So:

- each experiment keeps its own terms in its settings, ``settings['errors']``: 'default' (or None) for
  ``lss_core.errors.DEFAULT``, 'legacy', 'budget' (counting scale 1, no X) or a dict
  ``{'mode': 'budget', 'counting_scale': s, 'excess_fraction': x}``;
- the monitor's model is one setting for every experiment, ``settings['monitor_model']``: None for
  ``MonitorModel()``, else a dict of its fields (``kind`` and the ones the kind uses). The window pushes it into every
  experiment's settings and keeps it in the preferences (``MONITOR_PREF``).

``model_of(settings)`` joins the two into the ``ErrorModel`` the core takes, or None while both are the defaults (the
core's own default, so a recipe stays what it was). The Errors pane (``ErrorsPanel``) edits the experiment on show and
the shared monitor, set apart in its own frame.
"""
from dataclasses import asdict

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QDoubleValidator
from PyQt5.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy,
                             QVBoxLayout, QWidget)

from lss_core import errors as errmod
from ngui import theme
from views import addendumtip

MONITOR_PREF = 'exp_monitor_model'
OWN = (('default', 'Default'), ('budget', 'Budget'), ('legacy', 'Legacy'))
KINDS = (('gaussian', 'Gaussian'), ('student_t', 'Student t'), ('counting', 'Counting'))
# name, label, × shown (percent), tooltip: the old GUI's Errors pane's fields (mainwindow.py), one sentence each
MONITOR_FIELDS = (
    ('sigma', 'Monitor σ (%)', 100.0, 'Relative standard deviation of one Monc reading, in percent.'),
    ('sigma_scan', 'Scan scatter (%)', 100.0, 'The scan\'s own relative Monc scatter, in percent (0.039 when unknown).'),
    ('width', 't width', 1.0, 'Scale of the Student t as a multiple of the scan scatter (about 0.94).'),
    ('nu', 't ν', 1.0, 'Degrees of freedom of the Student t, above 2 (about 4).'),
    ('f', 'Floor f', 1.0, 'Fractional monitor uncertainty that does not fall with counts.'),
    ('sigma_dark', 'Dark σ', 1.0, 'Scatter of the monitor\'s dark counts in one frame, in counts.'),
    ('g', 'Quanta per count', 1.0, 'True quanta per recorded monitor count (1: Poisson on the counts).'),
)
USED = {'gaussian': ('sigma',), 'student_t': ('sigma_scan', 'width', 'nu'), 'counting': ('f', 'sigma_dark', 'g')}
NO_ERRORS = 'Alignment\'s curves take no error model; the monitor\'s, below, is every experiment\'s.'
NO_EXPERIMENT = 'Show an experiment\'s tab to set its model; the monitor\'s, below, is every experiment\'s.'
TIPS = {
    'own': ('This experiment\'s model: Default (budget, counting × %g + X %g %%), Budget, or Legacy.'
            % (errmod.DEFAULT.counting_scale, 100 * errmod.DEFAULT.excess_fraction), 'exp.errors.model'),
    'scale': ('Budget only: multiplies the counting part of each point\'s error.', 'exp.errors.counting-scale'),
    'excess': ('Budget only: adds this percentage of each point to its error, in quadrature.', 'exp.errors.excess'),
    'copy': ('Gives every experiment this one\'s model; the monitor is shared already.', 'exp.errors.copy'),
    'monitor': ('The monitor\'s model, one setting for every experiment (the owner, 2026-12-23).',
                'exp.errors.monitor'),
}


# ---------------------------------------------------------------- the model

def own_terms(errors):
    """(kind, counting scale, excess fraction) of an experiment's own setting ``errors``."""
    if errors in (None, 'default'):
        return 'default', errmod.DEFAULT.counting_scale, errmod.DEFAULT.excess_fraction
    if errors == 'legacy' or (isinstance(errors, dict) and errors.get('mode') == 'legacy'):
        return 'legacy', 1.0, 0.0
    if isinstance(errors, dict):
        return 'budget', float(errors.get('counting_scale', 1.0)), float(errors.get('excess_fraction', 0.0))
    return 'budget', 1.0, 0.0


def own_value(kind, counting_scale=1.0, excess_fraction=0.0):
    """The setting for ``kind`` ('default', 'budget', 'legacy'): 'budget' with scale 1 and no X, else a dict."""
    if kind != 'budget':
        return kind
    if float(counting_scale) == 1.0 and float(excess_fraction) == 0.0:
        return 'budget'
    return {'mode': 'budget', 'counting_scale': float(counting_scale), 'excess_fraction': float(excess_fraction)}


def monitor_of(settings):
    """The shared monitor's ``MonitorModel`` in ``settings`` (the default with none)."""
    d = (settings or {}).get('monitor_model')
    return errmod.MonitorModel(**d) if d else errmod.MonitorModel()


def monitor_value(model):
    """The setting for a ``MonitorModel``: None for the default, else its kind and the fields that kind uses."""
    if model == errmod.MonitorModel():
        return None
    d = asdict(model)
    return {k: d[k] for k in ('kind',) + USED[model.kind]}


def model_of(settings):
    """The ``ErrorModel`` an experiment's reductions take, from its own terms, the shared monitor and Reflectivity's
    low-background count (``settings['low_background']``, set only away from Preferences' default); None while they
    are the defaults (the core's default: recipes as before). Legacy takes no monitor model."""
    settings = settings or {}
    kind, scale, x = own_terms(settings.get('errors'))
    monitor = settings.get('monitor_model')
    low = settings.get('low_background')         # Preferences' (Reflectivity's, away from its default only)
    if kind == 'default' and not monitor and low is None:
        return None
    if kind == 'legacy':
        return errmod.LEGACY
    low = errmod.LOW_BACKGROUND if low is None else float(low)
    return errmod.ErrorModel('budget', monitor_of(settings), scale, low, x)


def errors_kw(settings):
    """``{'errors': model}`` for a core call, or {} at the defaults (the core's default, the recipe unchanged)."""
    m = model_of(settings)
    return {} if m is None else {'errors': m}


MODEL_KEYS = ('errors', 'monitor_model', 'low_background')     # the settings model_of reads


def model_settings(settings):
    """The settings ``model_of`` reads (``MODEL_KEYS``), those that are set: what a Dynamics run's keywords carry, so
    that the page's model reaches the run (``errors_kw`` of them) and a change of it drops a run drawn with another
    (#961); {} at the defaults, the keywords as before."""
    settings = settings or {}
    return {k: settings[k] for k in MODEL_KEYS if settings.get(k) is not None}


def describe(settings):
    """The model in words (``ErrorModel.describe``)."""
    return (model_of(settings) or errmod.DEFAULT).describe()


def short_text(settings):
    """A few words for a provenance line: 'budget, counting × 1.08 + X 0.135 %', 'legacy', and the monitor when it
    is not the default."""
    kind, scale, x = own_terms((settings or {}).get('errors'))
    if kind == 'legacy':
        return 'legacy errors'
    text = 'budget' + (', counting × %g' % scale if scale != 1.0 else '') + (' + X %g %%' % (100 * x) if x else '')
    if (settings or {}).get('monitor_model'):
        m = monitor_of(settings)
        text += ', monitor %s' % dict(KINDS)[m.kind]
    return text + ' errors'


# ---------------------------------------------------------------- the pane

class ErrorsPanel(QWidget):
    """The Errors pane's contents: the experiment on show's own terms on top, with "Copy to every experiment", and
    the monitor's model in a frame of its own, headed "Monitor (every experiment)".

    ``ownChanged(value)``: the experiment's own setting (``own_value``); ``monitorChanged(value)``: the shared
    monitor's (``monitor_value``); ``copyRequested()``. ``show_for(name, settings, takes)`` fills it from an
    experiment's settings (``takes`` False: the experiment takes no error model, its terms hidden)."""

    ownChanged = pyqtSignal(object)
    monitorChanged = pyqtSignal(object)
    copyRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('expErrorsPanel')
        self._filling = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        self.ownBox = QWidget()
        g = QGridLayout(self.ownBox)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(1)
        self.ownCombo = QComboBox()
        self.ownCombo.setObjectName('expErrorsModelComboBox')
        for key, text in OWN:
            self.ownCombo.addItem(text, key)
        addendumtip.tip(self.ownCombo, *TIPS['own'])
        self.scaleEdit = self._edit('expErrorsCountingScale', 0.01, 100.0, TIPS['scale'])
        self.excessEdit = self._edit('expErrorsExcessFraction', 0.0, 50.0, TIPS['excess'])
        self.copyButton = QPushButton('Copy to every experiment')
        self.copyButton.setObjectName('expErrorsCopyButton')
        addendumtip.tip(self.copyButton, *TIPS['copy'])
        self.scaleLabel, self.excessLabel = QLabel('Counting scale'), QLabel('Excess X (%)')
        for col, (lab, w) in enumerate(((QLabel('Model'), self.ownCombo), (self.scaleLabel, self.scaleEdit),
                                        (self.excessLabel, self.excessEdit))):
            g.addWidget(lab, 0, 2 * col)
            g.addWidget(w, 0, 2 * col + 1)
        g.addWidget(self.copyButton, 0, 6)
        g.setColumnStretch(7, 1)
        v.addWidget(self.ownBox)
        self.noErrors = QLabel(NO_ERRORS)
        self.noErrors.setObjectName('expErrorsNone')
        self.noErrors.setStyleSheet('color: %s;' % theme.MUTED)
        self.noErrors.hide()
        v.addWidget(self.noErrors)
        # the monitor: one setting for every experiment, framed and headed so it reads apart from the terms above
        self.monitorFrame = QFrame()
        self.monitorFrame.setObjectName('expErrorsMonitorFrame')
        self.monitorFrame.setFrameShape(QFrame.StyledPanel)
        addendumtip.tip(self.monitorFrame, *TIPS['monitor'])
        self.monitorFrame.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)   # one row, never squashed
        row = QHBoxLayout(self.monitorFrame)    # one row: the heading, then the model and its kind's fields (short)
        row.setContentsMargins(4, 1, 4, 1)
        row.setSpacing(6)
        head = QLabel('<b>Monitor</b> (every experiment)')
        head.setObjectName('expErrorsMonitorTitle')
        row.addWidget(head)
        self.kindCombo = QComboBox()
        self.kindCombo.setObjectName('expErrorsMonitorKind')
        for key, text in KINDS:
            self.kindCombo.addItem(text, key)
        addendumtip.tip(self.kindCombo, *TIPS['monitor'])
        row.addWidget(QLabel('Model'))
        row.addWidget(self.kindCombo)
        self.fields, self.fieldLabels = {}, {}
        for name, label, _times, tip in MONITOR_FIELDS:
            lab = QLabel(label)
            e = self._edit('expErrorsMonitor_' + name, 0.0, 1e12, None)
            e.setToolTip(tip)
            self.fields[name], self.fieldLabels[name] = e, lab
            row.addWidget(lab)
            row.addWidget(e)
        row.addStretch(1)
        v.addWidget(self.monitorFrame)
        self.describeLabel = QLabel('')
        self.describeLabel.setObjectName('expErrorsDescribe')
        self.describeLabel.setWordWrap(True)
        self.describeLabel.setStyleSheet('color: %s;' % theme.MUTED)
        v.addWidget(self.describeLabel)
        v.addStretch(1)
        self.ownCombo.currentIndexChanged.connect(self._own_chosen)
        self.scaleEdit.editingFinished.connect(self._own_edited)
        self.excessEdit.editingFinished.connect(self._own_edited)
        self.kindCombo.currentIndexChanged.connect(self._monitor_edited)
        for e in self.fields.values():
            e.editingFinished.connect(self._monitor_edited)
        self.copyButton.clicked.connect(self.copyRequested)

    def _edit(self, name, lo, hi, tip):
        e = QLineEdit()
        e.setObjectName(name)
        e.setValidator(QDoubleValidator(lo, hi, 12, e))
        e.setMaximumWidth(64)
        e.setAlignment(Qt.AlignRight)
        if tip:
            addendumtip.tip(e, *tip)
        return e

    # ---- filling from the settings ----

    def show_for(self, settings, takes=True, note=None):
        """Fill the pane from an experiment's ``settings``; ``takes`` False hides its own terms (Alignment's
        curves take none; ``note`` given: no experiment on show, the Session page)."""
        self._filling = True
        try:
            self.ownBox.setVisible(bool(takes))
            self.noErrors.setVisible(not takes)
            self.noErrors.setText(NO_EXPERIMENT if note else NO_ERRORS)
            kind, scale, x = own_terms(settings.get('errors'))
            self.ownCombo.setCurrentIndex([k for k, _t in OWN].index(kind))
            self.scaleEdit.setText('%g' % scale)
            self.excessEdit.setText('%g' % (100 * x))
            for w in (self.scaleEdit, self.excessEdit, self.scaleLabel, self.excessLabel):
                w.setEnabled(kind == 'budget')
            m = monitor_of(settings)
            self.kindCombo.setCurrentIndex([k for k, _t in KINDS].index(m.kind))
            for name, _label, times, _tip in MONITOR_FIELDS:
                self.fields[name].setText('%g' % (times * getattr(m, name)))
            self._show_fields(m.kind)
            self.describeLabel.setText(describe(settings) if takes else '')
        finally:
            self._filling = False

    def describe_text(self):
        """The model of the experiment on show, in words (as the pane's last line says it)."""
        return self.describeLabel.text()

    def _show_fields(self, kind):
        for name in self.fields:
            on = name in USED[kind]
            self.fields[name].setVisible(on)
            self.fieldLabels[name].setVisible(on)

    # ---- edits ----

    def _number(self, edit, default):
        try:
            return float(edit.text())
        except ValueError:
            return default

    def _own_chosen(self, *_a):
        """Another model chosen: its own terms in the fields (Budget starts plain, counting × 1 and no X, as
        ``lss_core.errors.as_model('budget')``), then taken."""
        if self._filling:
            return
        _kind, scale, x = own_terms(self.ownCombo.currentData())
        self.scaleEdit.setText('%g' % scale)
        self.excessEdit.setText('%g' % (100 * x))
        self._own_edited()

    def _own_edited(self, *_a):
        if self._filling:
            return
        kind = self.ownCombo.currentData()
        for w in (self.scaleEdit, self.excessEdit, self.scaleLabel, self.excessLabel):
            w.setEnabled(kind == 'budget')
        scale = self._number(self.scaleEdit, 1.0)
        x = self._number(self.excessEdit, 0.0) / 100.0
        if not scale > 0:
            scale = 1.0
        if not 0.0 <= x < 0.5:
            x = 0.0
        self.ownChanged.emit(own_value(kind, scale, x))

    def monitor_model(self):
        """The ``MonitorModel`` the fields say (a field that can't be read: the default's)."""
        kind = self.kindCombo.currentData()
        base = errmod.MonitorModel()
        vals = {'kind': kind}
        for name, _label, times, _tip in MONITOR_FIELDS:
            vals[name] = self._number(self.fields[name], times * getattr(base, name)) / times
        if not vals['g'] > 0:
            vals['g'] = base.g
        if kind == 'student_t' and not vals['nu'] > 2:
            vals['nu'] = base.nu
        try:
            return errmod.MonitorModel(**vals)
        except ValueError:
            return errmod.MonitorModel(kind=kind)

    def _monitor_edited(self, *_a):
        if self._filling:
            return
        self._show_fields(self.kindCombo.currentData())
        self.monitorChanged.emit(monitor_value(self.monitor_model()))
