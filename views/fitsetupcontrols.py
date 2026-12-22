"""One control per row of the presets' table (``lss_core.fitcore.presets.OPTIONS``) for the MCA tab's Fit setup
sub-tab (#738, B1b of its plan): a factory per ``Option.kind``, with the greyed state and its reason.

``control_for(option, parent, key)`` gives a ``Control``: ``value()`` (the row's stored value), ``set_value(v,
quiet=False)``, ``set_greyed(reason)`` (None lights it again), ``set_suggested(v)`` (what the file suggests, shown
while a filed row is on 'from file'), ``set_misfit(text)`` and the signal ``edited``, sent when the user (or
``set_value`` without ``quiet``) changes the value, and ``finished``, sent when the user ends typing in a field (a
spin box's or a text field's editing finished; #738 Task 7a: the previews refit then at once). A filed row
(``Option.filed``) has a "from file / pinned" combo in front of its editor and stores ``{'mode': 'file'}`` or
``pinned.pinned(value)``. Never imports mainwindow.
"""
import math

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QWidget)

from lss_core.fitcore import pinned as pinning
from lss_core.fitcore import presets as P
from views import addendumtip

FROM_FILE, PINNED = 'from file', 'pinned'
BIG = 1e6                      # a spin box's bound where the row has none
DECIMALS = 4
ACTS = {'sum': 'sum fit only', 'elements': 'elements only', 'check': 'check/output', 'seed': 'series seed only'}
# the rows acting on one fit by nature, whatever the model: comparison fits and dialogs beside the sum, the per-element
# background's source relative to the sum's, and the switch of the per-element fits (#739 step 9's inventory, its
# "stay, by nature"). Every other row acting on one fit does so only under 'two-models': under 'per-element' and
# 'fit-lines' the engine applies it to both fits (main man, 2026-12-18), so its label goes there
BY_NATURE = ('code.legacy_dialog', 'beside.pymca', 'beside.pymca_snip_kev', 'beside.pymca_lines',
             'background.source', 'checks.elements')
TWO_MODELS = 'two-models'
PER_ELEMENT = 'per-element'
# #845: under 'per-element' the sum section's rows below set only the fit of the series' sum that seeds the points
# (presets.MODELS: "seeded by the sum section's fit of the series' sum"), not the points' fits, so they say so;
# without it 'sum.terms' and 'background.terms' both read "Background terms". gidder's table on #845, row by
# row: the other sum rows act on every fit (shape, width, fixed_fwhm_kev, noise_kev, escape, half_width_kev), and
# 'sum.n_peaks' is seed-only at 0 or 1 but acts on every fit at 2 or more, so it takes no fixed words
SEED_ONLY = ('sum.terms', 'sum.max_peaks', 'sum.min_prominence', 'sum.fix_centres')
# under 'fit-lines' the engine fits with rung 0's options (fitcore.model.rung0_options), which read only the preset's sum
# section and its extras (presets.to_options' PresetOptions.sum: the FitOptions of sum.* with the pinned range and
# centres, sum.width, sum.noise_kev, sum.escape; .extra: statistics.weights, width.from_run, statistics.fallback,
# statistics.limits, family.mode's family and, under 'window', its mode and family.ratios (#739 (c)), target.family).
# The rows below feed only PresetOptions.elements, so rung 0 never reads them: greyed there, with this reason (the
# window's own rows, the checks and BY_NATURE aside)
RUNG0_UNREAD = ('line.tail.on', 'line.tail.held', 'line.step.on', 'line.step.held', 'line.pull_centre_ev',
                'line.pull_fwhm_ev', 'line.fwhm_bounds_kev', 'line.free_share', 'line.free_length', 'line.free_step',
                'line.pull_share', 'line.pull_length_ev', 'line.pull_target', 'line.centre', 'background.terms',
                'background.scatter.on', 'background.scatter.elastic', 'background.scatter.compton',
                'background.scatter.rate_blur', 'background.scatter.detector', 'background.scatter.law_file',
                'background.scatter.other_lines', 'statistics.line_test', 'statistics.fallback_core')
# the one row acting on one fit by nature that rung 0 ignores too: the per-element background's source (the per-element
# fit is rung 0's under 'fit-lines'). It keeps its "elements only" words but is greyed there, never live and inert
RUNG0_UNREAD_BY_NATURE = ('background.source',)
FIT_LINES = 'fit-lines'
RUNG0_REASON = "fit-lines (rung 0) fits with the sum's settings."


def _name(path):
    return 'fitSetup_' + path.replace('.', '_')


def choice_note(path, value):
    """The fit code's short note on one value of a choice row (``presets.CHOICE_NOTES``, (path, value) -> note: what
    today's code does with it, 'elements only until the engine fits the sum'), or None. Shown after the value in the
    combo's item and as the item's tooltip; read when the control is built."""
    return (getattr(P, 'CHOICE_NOTES', None) or {}).get((path, value))


def acts_words(option, model=TWO_MODELS):
    """The words saying which fit the row acts on, under the preset's ``fit.model``: 'check/output' for a check or
    output row; 'sum fit only' or 'elements only' for a row acting on one fit, under 'two-models', or under any model
    for a row of ``BY_NATURE``; 'series seed only' for a row of ``SEED_ONLY`` under 'per-element' (#845); else None
    (the row acts on both fits)."""
    if option.acts_on == 'check' or model == TWO_MODELS or option.path in BY_NATURE:
        return ACTS.get(option.acts_on)
    if model == PER_ELEMENT and option.path in SEED_ONLY:
        return ACTS['seed']
    return None


# a row whose label alone does not say what it does: its tooltip's sentence instead of the label (no full stop; the
# acts words follow it). 'line.centre': main man's wording, #739 comment 7915103280 (posted after the owner's answer
# on mockup m05a, comment 7890039285, which chose the two values; the sentence is not the owner's)
ROW_SENTENCES = {
    'line.centre': "Whether each point's line centre is fitted (pulled toward the series' fit) or held at the series' fit",
}


def short_tip(option, model=TWO_MODELS):
    """The row's one-sentence tooltip: its label (or its ``ROW_SENTENCES`` sentence) and, where it acts on one fit under
    ``model`` (``acts_words``), which (#738's spec: those words go when the one engine of #739 takes the option in)."""
    acts = acts_words(option, model)
    return '%s%s.' % (ROW_SENTENCES.get(option.path, option.label), ', ' + acts if acts else '')


class Control(QWidget):
    edited = pyqtSignal()
    finished = pyqtSignal()

    def __init__(self, option, parent=None, key=None):
        super().__init__(parent)
        self.option = option
        self.key = key
        self._quiet = False
        self._extra = None                    # a pinned value's detector_id, kept as it came
        self._exact = {}                      # a decimal box's index: the value it was given, finer than it shows
        self.setObjectName(_name(option.path))
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        self.mode = None
        if option.filed:
            self.mode = QComboBox(self)
            self.mode.setObjectName(_name(option.path) + '_mode')
            self.mode.addItems([FROM_FILE, PINNED])
            self.mode.currentIndexChanged.connect(self._mode_picked)
            h.addWidget(self.mode)
        self.editors = []
        self._build(option, h)
        self.misfit = QLabel(self)
        self.misfit.setObjectName(_name(option.path) + '_misfit')
        self.misfit.setStyleSheet('color: #b35c00;')
        self.misfit.setWordWrap(True)
        self.misfit.hide()
        h.addWidget(self.misfit, 1)
        h.addStretch(1)
        self._tip = short_tip(option)
        self._greyed = None
        self._note = None
        self.set_greyed(option.status)
        self.set_value(option.default, quiet=True)

    # ---------------------------------------------------------------- the editors, by kind
    def _spin(self, lo, hi, integer):
        s = QSpinBox(self) if integer else QDoubleSpinBox(self)
        if integer:
            s.setRange(int(lo if lo is not None else -BIG), int(hi if hi is not None else BIG))
        else:
            s.setDecimals(DECIMALS)
            s.setRange(float(lo if lo is not None else -BIG), float(hi if hi is not None else BIG))
            s.setSingleStep(step_of(self.option))
        s.setKeyboardTracking(False)          # valueChanged only on editing finished and arrow steps
        s.valueChanged.connect(self._changed)
        s.editingFinished.connect(self._finish)
        return s

    def _build(self, o, h):
        kind = o.kind
        if kind == 'choice':
            c = QComboBox(self)
            for v in o.allowed:
                note = choice_note(o.path, v)
                c.addItem('%s (%s)' % (v, note) if note else str(v), v)
                if note:
                    c.setItemData(c.count() - 1, note, Qt.ToolTipRole)
            c.currentIndexChanged.connect(self._changed)
            self.editors = [c]
        elif kind in ('number', 'integer'):
            lo, hi = o.allowed if o.allowed else (None, None)
            self.editors = [self._spin(lo, hi, kind == 'integer')]
        elif kind == 'flag':
            c = QCheckBox(self)
            c.toggled.connect(self._changed)
            self.editors = [c]
        elif kind == 'bounds':
            self.editors = [self._spin(0.0, None, False), self._spin(0.0, None, False)]
        elif kind == 'terms':
            self.editors = []
            for t in P.TERMS:
                c = QCheckBox(t, self)
                c.toggled.connect(self._changed)
                self.editors.append(c)
        elif kind == 'name':
            e = QLineEdit(self)
            e.setMinimumWidth(90)
            e.editingFinished.connect(self._changed)
            e.editingFinished.connect(self._finish)
            self.editors = [e]
        else:
            raise ValueError('option %s: unknown kind %r' % (o.path, kind))
        for k, e in enumerate(self.editors):
            e.setObjectName(_name(o.path) + ('' if len(self.editors) == 1 else '_%d' % k))
            h.addWidget(e)
            if kind == 'bounds' and k == 0:
                h.addWidget(QLabel('to', self))

    # ---------------------------------------------------------------- values
    def _num(self, k):
        """Decimal box ``k``'s number: the value it was given while it still shows that value as it rounds it
        (DECIMALS places), so that an edit of another row never writes this one rounded (a script's half-width of
        0.00015 keV, a tau of 0.851234 us); the box's own value once it shows another (typed or stepped). The panel
        kept its fields so too (``fitfields.read``)."""
        e = self.editors[k]
        shown = float(e.value())
        given = self._exact.get(k)
        if given is not None and abs(round(given, e.decimals()) - shown) < 0.5 * 10.0 ** -e.decimals():
            return given
        return shown

    def _keep(self, k, v):
        """Show ``v`` in decimal box ``k`` and keep it exactly (``_num``)."""
        self._exact[k] = float(v)
        self.editors[k].setValue(float(v))

    def _inner(self):
        kind, e = self.option.kind, self.editors
        if kind == 'choice':
            return e[0].currentData()
        if kind == 'integer':
            return int(e[0].value())
        if kind == 'number':
            return self._num(0)
        if kind == 'flag':
            return bool(e[0].isChecked())
        if kind == 'bounds':
            return [self._num(0), self._num(1)]
        if kind == 'terms':
            return [t for t, c in zip(P.TERMS, e) if c.isChecked()]
        text = e[0].text().strip()
        return text or None

    def _show(self, v):
        kind, e = self.option.kind, self.editors
        if kind == 'choice':
            i = e[0].findData(v)
            if i < 0 and v is not None:
                e[0].addItem(str(v), v)          # a value the table does not list: shown as it is
                i = e[0].count() - 1
            e[0].setCurrentIndex(max(i, 0))
        elif kind == 'integer':
            if v is not None:
                e[0].setValue(int(v))
        elif kind == 'number':
            if v is not None:
                self._keep(0, v)
        elif kind == 'flag':
            e[0].setChecked(bool(v))
        elif kind == 'bounds':
            if v is not None and len(v) == 2:
                self._keep(0, v[0])
                self._keep(1, v[1])
        elif kind == 'terms':
            for t, c in zip(P.TERMS, e):
                c.setChecked(t in (v or ()))
        else:
            e[0].setText('' if v is None else str(v))

    def value(self):
        """The row's stored value: the editor's, or for a filed row ``{'mode': 'file'}`` or the pinned value."""
        if self.mode is None:
            return self._inner()
        if self.mode.currentIndex() == 0:
            return dict(pinning.FILE)
        v = self._inner()
        if v is None:
            return dict(pinning.FILE)          # pinned and blank reads as from file (presets.validate)
        return pinning.pinned(v, self._extra)

    def set_value(self, v, quiet=False):
        """Show ``v`` (the row's stored value); ``edited`` is sent where the value changed, unless ``quiet``."""
        before = self.value() if not quiet else None
        self._quiet = True
        try:
            if self.mode is not None:
                m = pinning.mode(v)
                self._extra = v.get('detector_id') if isinstance(v, dict) else None
                self.mode.setCurrentIndex(1 if m == 'pinned' else 0)
                if m == 'pinned':
                    self._show(pinning.value_of(v))
                else:
                    self._show(getattr(self, '_suggested', None))
                self._editable()
            else:
                self._show(v)
        finally:
            self._quiet = False
        if not quiet and self.value() != before:
            self.edited.emit()

    def set_suggested(self, v):
        """What the file suggests for a filed row, shown greyed while the row is on 'from file'."""
        self._suggested = v
        if self.mode is not None and self.mode.currentIndex() == 0:
            self._quiet = True
            try:
                self._show(v)
            finally:
                self._quiet = False

    def _editable(self):
        on = self.mode is None or self.mode.currentIndex() == 1
        for e in self.editors:
            e.setEnabled(on)

    def _mode_picked(self, _i):
        self._editable()
        self._changed()

    def _changed(self, *_):
        if not self._quiet:
            self.edited.emit()

    def _finish(self):
        if not self._quiet:
            self.finished.emit()

    # ---------------------------------------------------------------- greyed, misfit
    def set_model(self, model):
        """The preset's ``fit.model`` now: the tooltip says which fit the row acts on under it (``short_tip``)."""
        tip = short_tip(self.option, model)
        if tip != self._tip:
            self._tip = tip
            self._show_tip()

    def set_greyed(self, reason):
        """Grey the control with ``reason`` as its tooltip (None: light it, its own tooltip again)."""
        self._greyed = reason
        self.setEnabled(reason is None)
        self._show_tip()

    def set_note(self, note):
        """A live note after the control's tooltip (why it is not fitted as asked, the rate law named); None: none.
        The note follows the sentence on a line of its own; the entry pointer stays last."""
        self._note = note or None
        self._show_tip()

    def note(self):
        return self._note

    def _show_tip(self):
        text = self._greyed if self._greyed else self._tip
        if self._note:
            text = text + '\n\n' + self._note
        if self.key:
            addendumtip.tip(self, text, self.key)
            for e in self.editors + ([self.mode] if self.mode is not None else []):
                addendumtip.tip(e, text, self.key)
        else:
            self.setToolTip(text)

    def greyed(self):
        return self._greyed

    def set_misfit(self, text):
        """Say beside the control why its pinned value does not fit the file (None: hide); the fit goes on with it."""
        self.misfit.setText(text or '')
        self.misfit.setVisible(bool(text))


def step_of(option):
    """A decimal box's arrow step (#738 Task 7a's review: the noise stepped by 1 keV from 0.12): a tenth of the order
    of magnitude of the row's default (0.12 keV: 0.01; 15 eV: 1; for bounds, of the larger end); with a default of 0
    or none, a hundredth of the order of its allowed range where it has an upper end, else 0.01 (10 eV for a keV
    row, 0.01 us). Never finer than the box's decimals."""
    d = option.default
    vals = [abs(float(v)) for v in (d if isinstance(d, (list, tuple)) else [d])
            if isinstance(v, (int, float)) and not isinstance(v, bool)]
    big = max(vals) if vals else 0.0
    if big > 0 and math.isfinite(big):
        step = 10.0 ** (math.floor(math.log10(big)) - 1)
    else:
        lo, hi = option.allowed if isinstance(option.allowed, tuple) and len(option.allowed) == 2 else (None, None)
        span = (float(hi) - float(lo or 0.0)) if isinstance(hi, (int, float)) else 0.0
        step = 10.0 ** (math.floor(math.log10(span)) - 2) if span > 0 else 0.01
    return max(step, 10.0 ** -DECIMALS)


def control_for(option, parent=None, key=None):
    """The ``Control`` for ``option`` (a ``presets.Option``); ``key``: its Addendum entry (rule 9)."""
    return Control(option, parent, key)
