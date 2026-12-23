"""The Reflectivity experiment of the experiment layout, made functional (#399; the owner, 2026-12-02: "turn the new
experiment layout into something functional that I can do immersive testing on ... one experiment, polished").

Five pages over one model, as the plan's Design A asks (``docs/gui/experiment_layout.md`` §2): the experiment's
settings are set once and every stage uses them.

- ``ReflModel``: the open SPEC file (``lss_core.Experiment``), the series on show, the settings, the last result
  and its join checks, the workbook in the output folder. Every reduction is ``Experiment.reflectivity``: the code
  the reader's Ref Patch and scripts use, so no number here can differ from theirs. Reductions run in a background
  thread; the window stays usable. Its life cycle, the thread and the Input group are every experiment's
  (``expgui/base.py``); what is Reflectivity's own is here.
- ``RawPage``: the series' frames as a movie with the boxes Ref Patch sums (``reflectivity.frame_row``), the ROI and
  background counts against Qz, Monc and the absorber per point.
- ``PatchingPage`` (#882, the owner, 2026-12-23: "patching first"): the patch method and the between-scan step error,
  the curve with its joins shaded, the joins table with the selected join's close-up (a double-click opens its
  dialog), the join factors against the calibrated foils (``Experiment.join_checks``). Its prototype tick puts
  ``JoinProcess`` in place of the close-up and the factors: the joins worked through in the page, one at a time.
- ``ReducePage``: the ROI and the corrections, Reduce (by itself after a change), the reflectivity atlas (#449,
  ``expgui.atlas``: R or R/RF with everything that goes into it, the ROI close-up of a clicked point, a join's
  dialog), the provenance line, Save (the workbook) and Export (``_ref.txt``, ``_rrf.txt``, the covariance
  sidecars).
- ``ResultBox``: on both of those pages (m882c, kept in step): Reduce as settings change, Reduce, Save, the status
  line and what the last drop changed.
- ``DynamicsPage``: a burn scan's test (``Experiment.burn``), drawn by ``lss_core.burn.plot``, with its verdict.
- ``ComparePage``: the reflectivities saved in the workbook (``comparetab.CompareTab``), new ones ticked as they come.

Reduce on arrival (the plan's §5) is another session's work: ``ReflModel.reduce_series`` is the hook its pipeline
calls; here the first reflectivity series is reduced when a file opens.
"""
import logging
import math
import os

import numpy as np
from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                             QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
                             QSlider, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import base
# the shared machinery (expgui/base.py), importable from here as before: the tests and atlas.py use these names
from .base import (MUTED, _LIVE, ExperimentModel, Worker, default_out_dir, figure_card, left_column,  # noqa: F401
                   message_on, parse_scans, scans_text, series_label, wait_workers)

from lss_core import errors as _errmod, patching as _patching
from views import addendumtip

# between_scans: the joint patch's default, as Experiment.reflectivity resolves None (on since 2026-12-08, #520)
DEFAULTS = dict(slit='21,11', bg_offset=0.5, direction='H', method='joint', qc=0.0217, qoff=0.0, norm=None,
                errors='default', low_qz_slit=False, roi_bad_pixel=False,
                between_scans=bool(_patching.DEFAULT_BETWEEN_SCANS), drops=None, factors=None)
ROI_BAD_PIXEL_FACTOR = 10           # the owner, 2026-12-02 (#395): when the pass is used, the factor is 10


def default_errors_text():
    """The default error model in a few words, from ``lss_core.errors.DEFAULT`` itself (so it cannot go stale)."""
    m = _errmod.DEFAULT
    text = 'budget, counting × %g' % m.counting_scale
    if m.excess_fraction:
        text += ' + X %g %%' % (100 * m.excess_fraction)
    return text


ERRORS = (('default', default_errors_text() + ' (default)'), ('budget', 'budget'), ('legacy', 'legacy'))
from views.plot import SCAN_COLOURS


# ---------------------------------------------------------------- the model

def parse_slit(text):
    """'21,11' -> (21, 11); ValueError with a sentence otherwise."""
    try:
        h, v = [int(round(float(t))) for t in str(text).replace(' ', '').split(',')]
    except ValueError:
        raise ValueError('Slit: two whole numbers of pixels, "H,V" (e.g. 21,11)')
    if h < 3 or v < 3:
        raise ValueError('Slit: at least 3 pixels each way')
    return h, v


def reflectivity_kwargs(st):
    """``Experiment.reflectivity``'s keywords for the settings dict ``st`` (``DEFAULTS``' keys)."""
    kw = dict(slit=parse_slit(st['slit']), bg_offset=float(st['bg_offset']), direction=st['direction'],
              method=st['method'], qc=float(st['qc']), qoff=float(st['qoff']), low_qz_slit=bool(st['low_qz_slit']))
    if st.get('norm'):
        kw['norm_factor'] = float(st['norm'])
    if st['errors'] != 'default':
        kw['errors'] = st['errors']
    if st.get('roi_bad_pixel'):
        kw['roi_bad_pixel_factor'] = ROI_BAD_PIXEL_FACTOR
    if st['method'] != 'legacy':           # always said, ticked or not (the legacy patch never takes the term)
        kw['between_scans'] = bool(st.get('between_scans'))
    if st.get('drops'):                    # the atlas's join dialog (#449), as Ref Patch's Drop
        kw['drops'] = {int(j): [list(a) for a in acts] for j, acts in st['drops'].items()}
    if st.get('factors'):                  # a join's factor chosen in the dialog (fit alone, or the foils' ratio)
        kw['factors'] = {int(j): tuple(f) for j, f in st['factors'].items()}
    if st['method'] != 'legacy' and st.get('monitor_doubt') is not None:   # #621 (the legacy patch never takes it)
        kw['monitor_doubt'] = dict(st['monitor_doubt'])
    return kw


def script_line(scans, st):
    """The ``lss_core`` call that remakes the result (the recipe; the Script pane's line in the reader).

    It names every keyword that changes the result, at the value ``Experiment.reflectivity`` resolves its default
    to today, as the reader's Ref Patch recipe does (#399, task 4b): ``lss_core.live`` reads a recipe without one
    as written before that default (no ``step_error=``: 'sandwich'; no ``between_scans=``: off; no ``errors=``:
    legacy), so a recipe that left them out remade another result. The reduction itself is unchanged
    (``reflectivity_kwargs``); only the recipe says more."""
    from lss_core import errors as errmod, patching
    from lss_core.experiment import output_used
    kw = reflectivity_kwargs(st)
    errors = kw.pop('errors', None)
    if st['method'] != 'legacy':                                         # between_scans is already said
        kw['foil_prior'] = True
    used = output_used(None, st['method'], kw.get('factors'))
    if used != 'averaged':
        kw['output'] = used
        kw['step_error'] = patching.step_error_mode()                     # None: the default, or the session's (#374)
    kw['saturated'] = 'exclude'
    parts = ['%s=%r' % (k, v) for k, v in kw.items()] + [errmod.script_kw(errmod.as_model(errors))]
    return 'ref = exp.reflectivity(%r, %s)' % (list(scans), ', '.join(parts))


class ReflModel(ExperimentModel):
    """The Reflectivity experiment's state, shared by its four pages (the life cycle is ``ExperimentModel``'s)."""
    burnDone = pyqtSignal()
    autoReduceChanged = pyqtSignal(bool)   # the "Reduce as settings change" tick, on both result boxes (#882)

    KINDS = ('reflectivity', 'burn-ref')
    NAME = 'reflectivity'
    DEFAULTS = DEFAULTS
    MONITOR_DOUBT = True                 # #621: the reflectivity and the burn test take the monitor rule

    def __init__(self, parent=None):
        super().__init__(parent)
        self.checks = []
        self.atlas = None                # lss_core.atlas.Atlas of the result (#449), made with it
        self.burn = None
        self.burn_error = None
        self.burn_scan = None
        self.auto_reduce = True          # "Reduce as settings change", one tick on both result boxes (#882)
        self.drop_before = None          # (the atlas before, the join, the drops) until the drop's reduction lands
        self.drop_said = ''              # what the last drop changed (expgui.atlas.drop_effect), on both boxes

    def set_auto_reduce(self, on):
        """The "Reduce as settings change" tick of either result box: both follow (``autoReduceChanged``)."""
        if bool(on) != self.auto_reduce:
            self.auto_reduce = bool(on)
            self.autoReduceChanged.emit(self.auto_reduce)

    # ---- the file
    def reset_file(self):
        self.burn, self.burn_error, self.burn_scan = None, None, None

    def reset(self):
        """The base's reset (the result, error and what it was made with), then Reflectivity's own: the join
        checks, the atlas, and a join's choices, which belong to its series."""
        super().reset()
        self.settings['drops'] = self.settings['factors'] = None
        self.checks, self.atlas = [], None

    def reflectivity_series(self):
        return [s for s in self.series if s['kind'] == 'reflectivity']

    def burn_series(self):
        return [s for s in self.series if s['kind'] == 'burn-ref']

    # ---- reducing
    def check(self, settings, scans=None):
        reflectivity_kwargs(settings)

    def busy_text(self, scans, settings):
        return 'Reducing %s (%s, %d scans)…' % (series_label(scans), settings['method'], len(scans))

    def job(self, exp, scans, settings):
        """``Experiment.reflectivity``, its join checks and its atlas (#449), in the Worker thread."""
        r = exp.reflectivity(scans, **reflectivity_kwargs(settings))
        try:
            checks = exp.join_checks(scans, result=r)
        except Exception:                          # noqa: BLE001 (the checks are a report; the result stands)
            checks = []
        try:                                       # the atlas (#449): what it draws, gathered once per result
            from lss_core import atlas
            at = atlas.atlas(exp, r, checks=checks, label=series_label(scans))
        except Exception as e:                     # noqa: BLE001 (the page says so; the result stands)
            at = e
        return r, checks, at

    def accept(self, out, scans=None, settings=None):
        self.result, self.checks, self.atlas = out

    def reject(self, err):
        self.error, self.result, self.checks, self.atlas = err, None, [], None

    # ---- saving and exporting
    def save(self, auto=False, note='', settings=None):
        """The result into the workbook in the output folder (R, and R/RF when made), with its recipe; a result
        already saved with the same settings is not saved again when ``auto``. Returns the id, or None."""
        from lss_core import workbook
        r = self.result
        if r is None:
            return None
        st = self.save_settings(settings)          # the settings the result was made with, never newer ones
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        if not np.any(np.isfinite(np.asarray(r.ref, float)[:, 1])):
            return None                            # nothing to keep: every R is NaN (no monitor, no counts)
        wb = workbook.Workbook(self.workbook_path())
        sett = dict(command='Reflectivity (experiment layout): %s' % provenance(self, st), qc=float(st['qc']),
                    qoff=float(st['qoff']), method=r.method,
                    joins=[dict(join=c.join, scans='%s→%s' % (c.scan_a, c.scan_b), factor=math.exp(c.delta),
                                error=c.err, flags='; '.join(c.flags)) for c in self.checks])
        recipe = script_line(self.scans, st)
        ref = np.asarray(r.ref, float)
        rid = wb.add_result('reflectivity', self.scans, data=ref, columns=['Qz', 'R', 'dR', 'dQz'][:ref.shape[1]],
                            label='R', note=note, settings=sett, recipe=recipe, origin='auto' if auto else 'user')
        if r.rrf is not None and len(r.rrf):
            d = np.asarray(r.rrf, float)
            wb.add_result('reflectivity', self.scans, data=d, columns=['Qz', 'R/RF', 'd(R/RF)', 'dQz'][:d.shape[1]],
                          label='R/RF', settings=sett, recipe=recipe, origin='auto' if auto else 'user')
        wb.save()
        self.saved_keys[key] = rid
        self.last_saved = rid
        self.saved.emit(str(rid))
        return rid

    def export(self, base, covariance=True):
        """``<base>_ref.txt``, ``_rrf.txt`` and, with ``covariance``, their ``.cov.json`` sidecars (on by
        default since 2026-12-01, #340). Returns the paths written."""
        if self.result is None:
            raise ValueError('Reduce first: there is nothing to export.')
        return self.result.save(base, covariance='sidecar' if covariance else None)

    # ---- burn tests
    def run_burn(self, scan):
        if self.exp is None:
            return False
        try:
            slit = parse_slit(self.settings['slit'])
        except ValueError as e:
            self.burn, self.burn_error = None, e
            self.burnDone.emit()
            return False
        exp, st = self.exp, dict(self.settings)
        self.burn_scan = int(scan)
        self.busy.emit('Burn test of S# %d…' % scan)
        self.follow_monitor_doubt()                 # #621: the rule as the preference holds it now
        md = self.settings.get('monitor_doubt')
        w = Worker(lambda: exp.burn(int(scan), slit=slit, bg_offset=float(st['bg_offset']),
                                    direction=st['direction'], monitor_doubt=md))
        w.done.connect(self._burned)
        self._burn_worker = w
        w.start()
        return True

    def _burned(self, out):
        if isinstance(out, Exception):
            self.burn, self.burn_error = None, out
        else:
            self.burn, self.burn_error = out, None
        self.burnDone.emit()


def provenance(model, st=None):
    """The one line under the result (ngui principle 5): scans, method, errors, normalisation, saved."""
    st = st or model.settings
    r = model.result
    bits = [model.label or series_label(model.scans)]
    if r is not None:
        bits.append('%s fit' % r.method if r.method == 'joint' else 'legacy patch')
    bits.append({'default': default_errors_text() + ' errors', 'budget': 'budget errors',
                 'legacy': 'legacy errors'}[st['errors']])
    bits.append('/ Monc')
    bits.append('slit %s, bg %g° %s' % (st['slit'], float(st['bg_offset']), st['direction']))
    if st.get('roi_bad_pixel'):
        bits.append('ROI bad pixels ×%d' % ROI_BAD_PIXEL_FACTOR)
    if st.get('norm'):
        bits.append('÷ %g' % float(st['norm']))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- the Input group

class SeriesBox(base.SeriesBox):
    """Reflectivity's Input group (``base.SeriesBox`` with the prefix 'refl'): the reflectivity series, the one on
    show chosen here or by a double-click in the Data dock. Only a box of ('reflectivity',) puts a series on show
    and reduces it, as before the base."""

    def __init__(self, model, kinds=('reflectivity',), title='Input', prefix='refl'):
        super().__init__(model, kinds, prefix, title=title, reduce_on_choose=tuple(kinds) == ('reflectivity',))

    def shows(self):
        return self.kinds == ('reflectivity',)


# ---------------------------------------------------------------- Patching and Reduce & fit, and what they share

def apply_join(model, j, drops, factor, restore):
    """The join dialog's Apply (#449): the drops and the factor into the settings, reduced again. The dialog opens
    from the atlas (Reduce & fit) and from the joins table (Patching), so this belongs to neither page."""
    st = model.settings
    d = {int(k): [list(a) for a in v] for k, v in (st.get('drops') or {}).items()}
    f = {int(k): tuple(v) for k, v in (st.get('factors') or {}).items()}
    if restore:
        d.pop(j, None)
    if drops:
        d.setdefault(j, []).append(list(drops))
    if factor is not None:
        f[j] = tuple(factor)
    elif not restore:
        f.pop(j, None)
    st['drops'], st['factors'] = d or None, f or None
    atlas = model.atlas
    model.drop_before = (atlas, j, list(drops)) if drops and atlas is not None and \
        not isinstance(atlas, Exception) else None
    model.drop_said = ''
    model.settingsChanged.emit()
    model.reduce()


def update_drop_effect(model):
    """After the join dialog's Apply with drops has been reduced: what they changed (expgui.atlas.drop_effect), kept
    as ``model.drop_said`` for both result boxes. Settings changed since: it goes."""
    from . import atlas as A
    m = model
    if m.drop_before is not None and not m.running and m.error is None and m.atlas is not None and \
            not isinstance(m.atlas, Exception) and m.atlas is not m.drop_before[0]:
        before, j, drops = m.drop_before
        m.drop_before = None
        try:
            m.drop_said = A.drop_effect(before, m.atlas, j, drops)
        except (IndexError, AttributeError) as e:          # the joins changed shape: say nothing rather than guess
            logging.getLogger(__name__).info('the drop\'s effect not said: %s', e)
            m.drop_said = ''
    elif m.result is not None and not m.current():
        m.drop_said = ''
    return m.drop_said


class ResultBox(QGroupBox):
    """Reduce · Save with the status line, on Patching and on Reduce & fit, kept in step (the owner, 2026-12-23,
    m882c): one model, so both show the same series and result, and Save on either saves that one result. The
    "Reduce as settings change" tick is one setting (``ReflModel.auto_reduce``). ``prefix``: '' keeps Reduce & fit's
    objectNames, 'Patch' makes Patching's. ``export``: the page's Export (Reduce & fit's only: write-outs move to
    File › Export…, #795)."""

    def __init__(self, model, prefix='', export=None):
        super().__init__('Result')
        self.model = model
        name = lambda s: 'refl%s%s' % (prefix, s)          # noqa: E731
        v = QVBoxLayout(self)
        self.autoCheck = QCheckBox('Reduce as settings change')
        self.autoCheck.setObjectName(name('AutoReduceCheckBox'))
        self.autoCheck.setChecked(model.auto_reduce)
        self.autoCheck.setToolTip('Remake the result by itself 0.45 s after a setting changes (in the background)')
        self.autoCheck.toggled.connect(model.set_auto_reduce)
        model.autoReduceChanged.connect(self.follow_auto)
        v.addWidget(self.autoCheck)
        row = QHBoxLayout()
        self.reduceButton = QPushButton('Reduce')
        self.reduceButton.setObjectName(name('ReducePushButton'))
        self.reduceButton.setToolTip('Reduce the series on show now (Experiment.reflectivity: every frame summed as '
                                     'Ref Patch sums it, the scans patched)')
        self.reduceButton.clicked.connect(model.reduce)
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName(name('SavePushButton'))
        self.saveTip = 'Save the result in this SPEC file\'s workbook as a new version.'
        addendumtip.tip(self.saveButton, self.saveTip, 'ref.save')
        self.saveButton.clicked.connect(lambda: model.save(auto=False))
        row.addWidget(self.reduceButton)
        row.addWidget(self.saveButton)
        self.exportButton = None
        if export is not None:
            self.exportButton = QPushButton('Export…')
            self.exportButton.setObjectName('reflExportPushButton')
            self.exportButton.setToolTip('Write <name>_ref.txt and <name>_rrf.txt, and the covariance sidecars '
                                         '<name>_ref.cov.json / _rrf.cov.json (on by default, #340), for XModFit')
            self.exportButton.clicked.connect(export)
            row.addWidget(self.exportButton)
        v.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName(name('StatusLabel'))
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.status)
        self.dropEffect = QLabel('')        # what the join dialog's last drop changed (the owner, 2026-12-23)
        self.dropEffect.setObjectName(name('DropEffectLabel'))
        self.dropEffect.setWordWrap(True)
        self.dropEffect.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.dropEffect.setToolTip('What the last Apply of a join\'s dropped points changed in the curve')
        v.addWidget(self.dropEffect)
        model.busy.connect(lambda text: self.status.setText(text))

    def follow_auto(self, on):
        if self.autoCheck.isChecked() != on:
            self.autoCheck.blockSignals(True)
            self.autoCheck.setChecked(on)
            self.autoCheck.blockSignals(False)

    def refresh(self):
        """The status line, the buttons and the drop's line, from the model."""
        m = self.model
        r = m.result
        if m.error is not None:
            self.status.setText('<span style="color:#a00000">Not reduced: %s</span>' % m.error)
            self.status.setToolTip(getattr(m.error, 'trace', str(m.error)))
        elif r is not None:
            doubt = base.ExperimentModel.doubt_notices(getattr(r, 'doubt', None))    # #621: which points, and why
            gone = len(r.doubt.left_out()) if doubt else 0
            self.status.setText('%s: %d points from %d scans; %d join%s%s%s.' % (
                m.label, len(r.ref), len(r.order), max(len(r.order) - 1, 0), '' if len(r.order) == 2 else 's',
                '; %d left out by the monitor rule' % gone if gone else '',
                ', saved %s' % m.last_saved if m.last_saved and m.current() else ''))
            self.status.setToolTip(doubt[0][0] if doubt else '')
        elif not m.scans:
            self.status.setText('Choose a series (Input, or double-click one in the Data dock).')
        if self.exportButton is not None:
            self.exportButton.setEnabled(r is not None)
        stale = r is not None and not m.current()   # a change waits to be reduced: Save would write the old one
        self.saveButton.setEnabled(r is not None and not stale)
        addendumtip.tip(self.saveButton, base.SAVE_STALE_TIP if stale else self.saveTip, 'ref.save')
        self.reduceButton.setEnabled(bool(m.scans))
        self.dropEffect.setText(update_drop_effect(m))


class _ReflPage(QWidget):
    """What Patching and Reduce & fit share: the model, the debounce timer of "Reduce as settings change", the
    result box, the provenance line, and following the model."""

    def _follow(self, model):
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.model.reduce)
        model.reduced.connect(self.show_result)
        model.seriesChanged.connect(self.show_result)
        model.saved.connect(lambda rid: self.show_result())
        model.settingsChanged.connect(self.show_result)    # the other page changed a setting: its line and buttons

    def _provenance_label(self, name):
        lab = QLabel('')
        lab.setObjectName(name)
        lab.setWordWrap(True)
        addendumtip.tip(lab, 'Where the result on show came from: the series, the patch method, the error model, the '
                             'ROI and the saved version.', 'ref.provenance')
        return lab

    def settings_changed(self):
        """A setting of this page into the model: both pages follow, and the result is remade after a short wait
        when "Reduce as settings change" is ticked."""
        self.read_settings()
        self.model.settingsChanged.emit()
        if self.model.auto_reduce and self.model.scans:
            self.timer.start()

    def show_provenance(self):
        m, r = self.model, self.model.result
        self.provenanceLabel.setText('<span style="color:%s">provenance: %s%s</span>' % (
            MUTED, provenance(m), '' if r is None or m.current() else ' · <b>settings changed since</b>'))


PROCESS_TOP_HEIGHT = 280                   # px: the curve and the joins table above the join process (#882 prototype)


class JoinProcess(QFrame):
    """The joins worked through in Reflectivity › Patching, one at a time: the #882 prototype (the owner, 2026-12-23:
    "prototype integrating the patching dialog into the tab as a process"), shown to the owner before it replaces the
    join dialog. The join's panel (``expgui.atlas.JoinPanel``: its points with an in/out tick each, the factor choice,
    the close-up with the residuals) with Back and Next through the joins, as the old Ref Patch stepped through them,
    Apply and Restore as the dialog's, and Discard for the ticks not yet applied. Moving to another join with changes
    not applied applies them first; the panel then opens that join once the reduction has landed (its numbers are the
    new reduction's)."""

    def __init__(self, page):
        super().__init__()
        self.page, self.model = page, page.model
        self.setObjectName('reflJoinProcess')
        self.setFrameShape(QFrame.StyledPanel)
        self.index = 0                   # the join on show
        self.pending = None              # the join to open once the reduction in flight has landed
        self.shownAtlas = None           # the atlas the panel was made from
        self.applied = set()             # the joins whose choices were applied here (the steps line marks them)
        self.panel = None
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 4)
        top = QHBoxLayout()
        self.title = QLabel('')
        self.title.setObjectName('reflJoinProcessTitle')
        self.title.setStyleSheet('font-weight: 600;')
        top.addWidget(self.title)
        top.addStretch(1)
        self.steps = QLabel('')
        self.steps.setObjectName('reflJoinProcessSteps')
        self.steps.setToolTip('The joins in order: the one on show in bold, a tick where a choice was applied here')
        top.addWidget(self.steps)
        v.addLayout(top)
        self.holder = QVBoxLayout()
        v.addLayout(self.holder, 1)
        row = QHBoxLayout()
        self.backButton = QPushButton('◀ Back')
        self.backButton.setObjectName('reflJoinBackPushButton')
        self.backButton.setToolTip('The join before; changes not applied here are applied first')
        self.discardButton = QPushButton('Discard')
        self.discardButton.setObjectName('reflJoinCancelPushButton')
        self.discardButton.setToolTip('Put back the ticks and the factor choice not yet applied at this join')
        self.restoreButton = QPushButton('Restore this join\'s drops')
        self.restoreButton.setObjectName('reflJoinProcessRestorePushButton')
        self.restoreButton.setToolTip('Reduce again without the drops made at this join (the points come back)')
        self.applyButton = QPushButton('Apply')
        self.applyButton.setObjectName('reflJoinProcessApplyPushButton')
        self.applyButton.setToolTip('Reduce again with the points unticked left out and the factor chosen, and stay '
                                    'at this join')
        self.nextButton = QPushButton('Next ▶')
        self.nextButton.setObjectName('reflJoinNextPushButton')
        self.nextButton.setToolTip('The next join; changes not applied here are applied first')
        for b in (self.backButton, self.discardButton, self.restoreButton):
            row.addWidget(b)
        row.addStretch(1)
        for b in (self.applyButton, self.nextButton):
            row.addWidget(b)
        v.addLayout(row)
        self.backButton.clicked.connect(lambda: self.go(self.index - 1))
        self.nextButton.clicked.connect(lambda: self.go(self.index + 1))
        self.discardButton.clicked.connect(lambda: self.load(self.index))
        self.applyButton.clicked.connect(self.apply)
        self.restoreButton.clicked.connect(self.restore)

    def joins(self):
        a = self.model.atlas
        return [] if a is None or isinstance(a, Exception) else a.joins

    def refresh(self):
        """After the model changed: while a reduction runs, wait; a new atlas, open the join waited for (or the one on
        show) from it; the same atlas, keep the panel and its ticks."""
        if self.model.running:
            self.title.setText('Reducing…')
            self._enable(False)
            return
        a = self.model.atlas
        if not self.joins():
            self._clear('No joins: one scan, or no result yet' if self.model.result is not None or a is None else
                        'The atlas could not be made: %s' % a)
            return
        if a is self.shownAtlas and self.panel is not None:
            self._enable(True)
            return
        k, self.pending = (self.pending if self.pending is not None else self.index), None
        self.load(k)

    def load(self, k):
        """Open join ``k`` (clamped) from the model's atlas: its panel, the title, the steps line and the buttons."""
        from .atlas import JoinPanel
        joins = self.joins()
        if not joins:
            self._clear('No joins yet')
            return
        k = max(0, min(int(k), len(joins) - 1))
        self.index = k
        if self.panel is not None:
            self.panel.setParent(None)
            self.panel.deleteLater()
        self.panel = JoinPanel(self, self.model.atlas, k, self.model)
        self.panel.edited.connect(self._enable_apply)
        self.holder.addWidget(self.panel)
        self.shownAtlas = self.model.atlas
        J = joins[k]
        self.title.setText('Join %d of %d: S# %s → S# %s' % (k + 1, len(joins), J.scan_a, J.scan_b))
        self.steps.setText(' · '.join(('<b>%d</b>' if i == k else '%d') % (i + 1) +
                                      (' ✓' if i in self.applied else '') for i in range(len(joins))))
        self._enable(True)
        t = self.page.joinTable
        if t.currentRow() != k and k < t.rowCount():
            t.blockSignals(True)
            t.selectRow(k)
            t.blockSignals(False)
        self.page.draw_patched()                           # the join on show darker on the curve

    def go(self, k):
        """To join ``k``: with changes not applied at this join, apply them and open ``k`` once reduced. The join on
        show is no move (the table re-selects its row when it is filled again); while an Apply is being reduced, a
        move only changes the join to open when it lands."""
        n = len(self.joins())
        if not n or not (0 <= k < n):
            return
        if k == self.index and self.panel is not None:
            return
        if self.pending is not None:
            self.pending = k
            return
        if self.panel is not None and self.panel.changed():
            self.pending = k
            self._apply_panel()
        else:
            self.load(k)

    def apply(self):
        if self.panel is not None and self.panel.changed():
            self.pending = self.index
            self._apply_panel()

    def restore(self):
        self.pending = self.index
        self.applied.discard(self.index)
        j = self.joins()[self.index].join
        self._enable(False)
        apply_join(self.model, j, None, None, True)

    def _apply_panel(self):
        p = self.panel
        self.applied.add(self.index)
        self._enable(False)
        apply_join(self.model, p.j.join, p.dropped() or None, p.factor_choice(), False)

    def _enable(self, on):
        n = len(self.joins())
        self.backButton.setEnabled(on and self.index > 0)
        self.nextButton.setEnabled(on and self.index < n - 1)
        self.discardButton.setEnabled(on and self.panel is not None)
        self.restoreButton.setEnabled(on and self.panel is not None and bool(self.panel._current_drops()))
        self._enable_apply(on)

    def _enable_apply(self, on=True):
        self.applyButton.setEnabled(bool(on) and self.panel is not None and self.panel.changed()
                                    and not self.model.running)

    def _clear(self, text):
        if self.panel is not None:
            self.panel.setParent(None)
            self.panel.deleteLater()
            self.panel = None
        self.shownAtlas = None
        self.title.setText(text)
        self.steps.setText('')
        self._enable(False)


class PatchingPage(_ReflPage):
    """Reflectivity › Patching (the owner, 2026-12-23, #882: "patching first"; m882a): how the scans are joined into
    one curve, and each join checked. The join dialog opens from a double-click on a join."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflPatchingPage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Patching',
                                 'Join the scans into one curve and check each join: the patch of '
                                 'Experiment.reflectivity, the code of the reader\'s Ref Patch and of scripts')
        self.series = SeriesBox(model, prefix='reflPatch')
        lv.addWidget(self.series)
        lv.addWidget(self._patch_box())
        self.resultBox = ResultBox(model, 'Patch')
        for k in ('autoCheck', 'reduceButton', 'saveButton', 'status', 'dropEffect'):
            setattr(self, k, getattr(self.resultBox, k))
        lv.addWidget(self.resultBox)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        g = QGridLayout(right)
        g.setContentsMargins(0, 0, 0, 0)
        c1, self.figP, self.canP = figure_card('The patched curve, its joins shaded (the overlaps)')
        c3, self.figJ, self.canJ = figure_card('Join factors ± error, against the calibrated foils (×)')
        jc = QWidget()
        jv = QVBoxLayout(jc)
        jv.setContentsMargins(0, 0, 0, 0)
        jl = QLabel('Joins: select one for its close-up, double-click to open it')
        jl.setStyleSheet('font-weight: 600;')
        jv.addWidget(jl)
        self.joinTable = QTableWidget(0, 6)
        self.joinTable.setObjectName('reflJoinTableWidget')
        self.joinTable.setHorizontalHeaderLabels(['join', 'scans', 'Qz overlap', 'factor', 'vs foils', 'flags'])
        self.joinTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.joinTable.horizontalHeader().setStretchLastSection(True)
        self.joinTable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.joinTable.setSelectionMode(QAbstractItemView.SingleSelection)
        self.joinTable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        addendumtip.tip(self.joinTable, 'Every join of the patch, checked: its factor, its step against the foils '
                                        'and its flags.', 'exp.ref.join-table')
        self.joinTable.verticalHeader().hide()             # the join column numbers the rows
        jv.addWidget(self.joinTable, 2)
        c4, self.figC, self.canC = figure_card('The selected join: scan a and scan b × its factor in the overlap',
                                               height=150)
        jv.addWidget(c4, 3)
        g.addWidget(c1, 0, 0)
        g.addWidget(jc, 0, 1)
        g.addWidget(c3, 1, 0, 1, 2)
        self.factorsCard, self.closeupCard, self.rightGrid = c3, c4, g
        self.topCards = (c1, jc)
        self.process = JoinProcess(self)                   # the #882 prototype, shown by its tick
        self.process.hide()
        g.addWidget(self.process, 1, 0, 1, 2)
        g.setRowStretch(0, 3)
        g.setRowStretch(1, 2)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        self.provenanceLabel = self._provenance_label('reflPatchProvenanceLabel')
        g.addWidget(self.provenanceLabel, 2, 0, 1, 2)
        h.addWidget(right, 1)
        self.joinTable.itemSelectionChanged.connect(self.join_selected)
        self.joinTable.cellDoubleClicked.connect(lambda row, _col: self.join_opened(row))
        self._dialog = None
        self._follow(model)
        self.show_result()

    def _patch_box(self):
        box = QGroupBox('Patch')
        f = QFormLayout(box)
        st = self.model.settings
        self.methodCombo = QComboBox()
        self.methodCombo.setObjectName('reflMethodComboBox')
        self.methodCombo.addItem('joint fit (default)', 'joint')
        self.methodCombo.addItem('legacy (as before 2026-11-22)', 'legacy')
        k = self.methodCombo.findData(st.get('method'))
        if k >= 0:
            self.methodCombo.setCurrentIndex(k)
        addendumtip.tip(self.methodCombo, 'How each join\'s factor is fitted: the joint fit of both scans, or the '
                                          'legacy interpolated ratio.', 'prefs.patch-method')
        f.addRow('Patch', self.methodCombo)
        self.betweenCheck = QCheckBox('between-scan step error (joint fit)')
        self.betweenCheck.setObjectName('reflBetweenScansCheckBox')
        self.betweenCheck.setChecked(bool(st['between_scans']))
        addendumtip.tip(self.betweenCheck, 'An extra step error at each join for what changes between the two scans.',
                        'prefs.patch-between-scans')
        f.addRow(self.betweenCheck)
        self.processCheck = QCheckBox('Work through the joins here (prototype)')
        self.processCheck.setObjectName('reflJoinProcessCheckBox')
        self.processCheck.setToolTip('Work the joins through one at a time in this page instead of in the join '
                                     'dialog: a prototype for the owner to try (#882).')
        f.addRow(self.processCheck)
        self.methodCombo.currentIndexChanged.connect(self.settings_changed)
        self.betweenCheck.toggled.connect(self.settings_changed)
        self.processCheck.toggled.connect(self.show_process)
        return box

    def show_process(self, on):
        """The prototype's tick: the joins worked through in the page (``JoinProcess``) in place of the close-up and
        the factors, from the join selected in the table."""
        self.process.setVisible(on)
        self.factorsCard.setVisible(not on)
        self.closeupCard.setVisible(not on)
        self.rightGrid.setRowStretch(0, 2 if on else 3)    # the process gets the room: its points table and plot
        self.rightGrid.setRowStretch(1, 5 if on else 2)
        for w in self.topCards:
            w.setMaximumHeight(PROCESS_TOP_HEIGHT if on else 16777215)
        if on:
            self.process.load(max(self.joinTable.currentRow(), 0))

    def join_selected(self):
        """A join chosen in the table: its close-up, or with the prototype on, that join in the process."""
        self.draw_closeup()
        if self.process.isVisible() and self.joinTable.currentRow() >= 0:
            self.process.go(self.joinTable.currentRow())

    def join_opened(self, row):
        """A double-click on a join: its dialog, or with the prototype on, that join in the process."""
        if self.process.isVisible():
            self.process.go(row)
        else:
            self.open_join(row)

    def read_settings(self):
        st = self.model.settings
        st['method'] = self.methodCombo.currentData()
        st['between_scans'] = self.betweenCheck.isChecked()

    def show_result(self, *_a):
        self.show_provenance()
        self.resultBox.refresh()
        self.fill_joins()
        self.draw_joins()
        self.draw_closeup()
        if self.process.isVisible():
            self.process.refresh()

    def open_join(self, row):
        """The join of row ``row`` in its dialog (expgui.atlas.JoinDialog), as a click on it in the atlas opens it;
        its Apply reduces again (apply_join). The prototype of #882 works the joins through in this page instead."""
        from .atlas import JoinDialog
        a = self.model.atlas
        if a is None or isinstance(a, Exception) or not (0 <= row < len(a.joins)):
            self.status.setText('No join to open: reduce the series first.')
            return None
        dlg = JoinDialog(self, a, row, self.model)
        self._dialog = dlg
        dlg.applied.connect(lambda *args: apply_join(self.model, *args))
        dlg.show()
        return dlg

    def fill_joins(self):
        t = self.joinTable
        keep = t.currentRow()
        t.blockSignals(True)
        t.setRowCount(0)
        for c in self.model.checks:
            r = t.rowCount()
            t.insertRow(r)
            vs = '' if c.step is None else '%+.1f %% (z %+.1f)' % (100 * c.step, c.z)
            cells = [str(c.join), '%s→%s' % (c.scan_a, c.scan_b), '%.3f–%.3f' % (c.q_lo, c.q_hi),
                     '%.4f ± %.2f %%' % (math.exp(c.delta), 100 * c.err), vs, '; '.join(c.flags) or 'ok']
            for k, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if k == 5 and c.flags:
                    it.setForeground(Qt.darkYellow)
                it.setToolTip(c.summary())
                t.setItem(r, k, it)
        t.blockSignals(False)
        if t.rowCount():
            t.selectRow(keep if 0 <= keep < t.rowCount() else 0)

    def draw_patched(self):
        """The patched curve R against Qz, each join's overlap shaded and named (the selected one darker)."""
        fig = self.figP
        fig.clf()
        ax = fig.add_subplot(111)
        r, cs = self.model.result, self.model.checks
        if r is None:
            message_on(ax, 'Reducing…' if self.model.running else 'Choose a series: it is reduced at once')
            self.canP.draw_idle()
            return
        d = np.asarray(r.ref, float)
        ax.errorbar(d[:, 0], d[:, 1], d[:, 2], fmt='o', ms=2.5, lw=0.7, color='#2f6fdf')
        sel = self.joinTable.currentRow()
        for k, c in enumerate(cs):
            ax.axvspan(c.q_lo, c.q_hi, color='#d95f02', alpha=0.35 if k == sel else 0.15, lw=0)
            ax.annotate(str(c.join), ((c.q_lo + c.q_hi) / 2, 1.0), xycoords=('data', 'axes fraction'),
                        ha='center', va='top', fontsize=7, color='#a04000')
        ax.set_yscale('log')
        ax.set_xlabel('Qz (1/Å)')
        ax.set_ylabel('R (patched)')
        self.canP.draw_idle()

    def draw_joins(self):
        fig = self.figJ
        fig.clf()
        ax = fig.add_subplot(111)
        cs = self.model.checks
        if not cs:
            message_on(ax, 'No joins yet' if self.model.result is None else 'One scan: no join')
            self.canJ.draw_idle()
            return
        j = [c.join for c in cs]
        ax.errorbar(j, [math.exp(c.delta) for c in cs], [math.exp(c.delta) * c.err for c in cs], fmt='o',
                    color='#2f6fdf', label='fitted')
        kn = [(c.join, math.exp(c.known), math.exp(c.known) * (c.known_err or 0)) for c in cs
              if c.known is not None and c.truth == 'foils']
        if kn:
            ax.errorbar([k[0] for k in kn], [k[1] for k in kn], [k[2] for k in kn], fmt='x', ms=8, color='#d95f02',
                        label='calibrated foils')
        same = [c.join for c in cs if c.truth == 'same absorber']
        if same:
            ax.plot(same, [1.0] * len(same), '+', ms=9, color='#1b9e77', label='same absorber: 1')
        ax.set_xticks(j)
        ax.set_xlabel('join')
        ax.set_ylabel('factor (scan b ×)')
        ax.set_yscale('log')
        ax.legend(fontsize=7, frameon=False)
        self.canJ.draw_idle()

    def draw_closeup(self):
        """The selected join's close-up, and the curve with that join's overlap darker."""
        self.draw_patched()
        fig = self.figC
        fig.clf()
        ax = fig.add_subplot(111)
        r, cs = self.model.result, self.model.checks
        rows = self.joinTable.selectionModel().selectedRows() if self.joinTable.selectionModel() else []
        if r is None or not cs:
            message_on(ax, 'Select a join')
            self.canC.draw_idle()
            return
        c = cs[rows[0].row() if rows else 0]
        a = np.asarray(r.per_scan[c.scan_a], float)
        b = np.asarray(r.per_scan[c.scan_b], float)
        lo, hi = c.q_lo, c.q_hi
        pad = 0.6 * (hi - lo) + 1e-4
        f = math.exp(c.delta)
        for d, scale, colour, name in ((a, 1.0, '#2f6fdf', 'S# %s' % c.scan_a),
                                       (b, f, '#d95f02', 'S# %s × %.4f' % (c.scan_b, f))):
            s = (d[:, 0] >= lo - pad) & (d[:, 0] <= hi + pad)
            ax.errorbar(d[s, 0], d[s, 1] * scale, d[s, 2] * scale, fmt='o', ms=3, lw=0.8, color=colour, label=name)
        ax.axvspan(lo, hi, color='#dddddd', alpha=0.5, lw=0)
        ax.set_yscale('log')
        ax.set_xlabel('Qz (1/Å)')
        ax.set_ylabel('R (each scan, unpatched)')
        ax.set_title('join %d%s' % (c.join, ': ' + '; '.join(c.flags) if c.flags else ''), fontsize=8)
        ax.legend(fontsize=7, frameon=False)
        self.canC.draw_idle()


class ReducePage(_ReflPage):
    """Reflectivity › Reduce & fit: the ROI, the corrections and the atlas (the joins are Patching's, #882)."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflReducePage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Reduce & fit',
                                 'Configure the reduction and see it made at once; Experiment.reflectivity, the code '
                                 'of the reader\'s Ref Patch and of scripts')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        lv.addWidget(self._settings_box())
        self.resultBox = ResultBox(model, '', export=self.export)
        for k in ('autoCheck', 'reduceButton', 'saveButton', 'exportButton', 'status', 'dropEffect'):
            setattr(self, k, getattr(self.resultBox, k))
        lv.addWidget(self.resultBox)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        g = QVBoxLayout(right)
        g.setContentsMargins(0, 0, 0, 0)
        from expgui.atlas import AtlasWidget
        self.atlasWidget = AtlasWidget(self, model)            # #449: in place of the R and R/RF cards
        self.figR, self.canR = self.atlasWidget.fig, self.atlasWidget.canvas
        self.atlasWidget.joinApplied.connect(lambda *args: apply_join(self.model, *args))
        g.addWidget(self.atlasWidget, 1)
        self.provenanceLabel = self._provenance_label('reflProvenanceLabel')
        g.addWidget(self.provenanceLabel)
        h.addWidget(right, 1)
        self._follow(model)
        self.show_result()

    # ---- the left column
    def _settings_box(self):
        box = QGroupBox('ROI and corrections')
        f = QFormLayout(box)
        st = self.model.settings
        self.slitEdit = QLineEdit(st['slit'])
        self.slitEdit.setObjectName('reflSlitLineEdit')
        addendumtip.tip(self.slitEdit, 'The ROI box in pixels ("H,V"), as the Reflectivity tab\'s Slit(H,V).',
                        'exp.ref.slit')
        f.addRow('Slit (H,V) px', self.slitEdit)
        self.bgSpin = QDoubleSpinBox()
        self.bgSpin.setObjectName('reflBgOffsetSpinBox')
        self.bgSpin.setRange(0.0, 5.0)
        self.bgSpin.setDecimals(3)
        self.bgSpin.setSingleStep(0.05)
        self.bgSpin.setValue(float(st['bg_offset']))
        self.bgSpin.setSuffix(' °')
        self.bgSpin.setToolTip('How far the background boxes sit from the signal box, in degrees (the Reflectivity '
                               'tab\'s BG offset)')
        f.addRow('Background offset', self.bgSpin)
        self.dirCombo = QComboBox()
        self.dirCombo.setObjectName('reflDirectionComboBox')
        self.dirCombo.addItems(['H', 'V'])
        self.dirCombo.setCurrentText(st['direction'])
        self.dirCombo.setToolTip('Where the background boxes are: H beside the signal box (left and right), V above '
                                 'and below')
        f.addRow('Background direction', self.dirCombo)
        self.qcSpin = QDoubleSpinBox()
        self.qcSpin.setObjectName('reflQcSpinBox')
        self.qcSpin.setRange(0.0, 0.2)
        self.qcSpin.setDecimals(4)
        self.qcSpin.setSingleStep(0.0005)
        self.qcSpin.setValue(float(st['qc']))
        self.qcSpin.setSuffix(' 1/Å')
        self.qcSpin.setToolTip('The critical edge used for R/RF (water: 0.0217 1/Å)')
        f.addRow('Qc', self.qcSpin)
        self.qoffSpin = QDoubleSpinBox()
        self.qoffSpin.setObjectName('reflQoffSpinBox')
        self.qoffSpin.setRange(-0.01, 0.01)
        self.qoffSpin.setDecimals(5)
        self.qoffSpin.setSingleStep(0.0001)
        self.qoffSpin.setValue(float(st['qoff']))
        self.qoffSpin.setSuffix(' 1/Å')
        self.qoffSpin.setToolTip('A Qz offset added before R/RF (the Reflectivity tab\'s Qoff)')
        f.addRow('Qoff', self.qoffSpin)
        self.normCheck = QCheckBox('divide by')
        self.normCheck.setObjectName('reflNormCheckBox')
        self.normCheck.setToolTip('Divide R by a normalisation factor (the Reflectivity tab\'s "Divide by")')
        self.normSpin = QDoubleSpinBox()
        self.normSpin.setObjectName('reflNormSpinBox')
        self.normSpin.setRange(1e-6, 1e9)
        self.normSpin.setDecimals(6)
        self.normSpin.setValue(1.0)
        self.normSpin.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.normCheck)
        row.addWidget(self.normSpin, 1)
        f.addRow('Normalise', row)
        self.errCombo = QComboBox()
        self.errCombo.setObjectName('reflErrorsComboBox')
        for key, text in ERRORS:
            self.errCombo.addItem(text, key)
        addendumtip.tip(self.errCombo, 'The error model: the default budget, the plain budget or the legacy files\' '
                                       'errors.', 'main.error-model')
        f.addRow('Errors', self.errCombo)
        self.lowCheck = QCheckBox('low-Qz slit (height 5 at 0.02 < Qz < 0.03)')
        self.lowCheck.setObjectName('reflLowQzCheckBox')
        self.lowCheck.setToolTip('As the Pilatus tab\'s low-Qz correction; always on for each scan\'s first frame, '
                                 'as coded (PHYSICS_ISSUES P18)')
        f.addRow(self.lowCheck)
        self.badCheck = QCheckBox('ROI bad-pixel pass (factor %d)' % ROI_BAD_PIXEL_FACTOR)
        self.badCheck.setObjectName('reflRoiBadPixelCheckBox')
        self.badCheck.setToolTip('A bad-pixel pass over the three ROI boxes before the sums; off by default, factor '
                                 '10 when used (the owner, 2026-12-02, #395; C62)')
        f.addRow(self.badCheck)
        for w in (self.slitEdit,):
            w.editingFinished.connect(self.settings_changed)
        for w in (self.bgSpin, self.qcSpin, self.qoffSpin, self.normSpin):
            w.valueChanged.connect(self.settings_changed)
        for w in (self.dirCombo, self.errCombo):
            w.currentIndexChanged.connect(self.settings_changed)
        for w in (self.normCheck, self.lowCheck, self.badCheck):
            w.toggled.connect(self.settings_changed)
        self.normCheck.toggled.connect(self.normSpin.setEnabled)
        return box

    def read_settings(self):
        st = self.model.settings
        st['slit'] = self.slitEdit.text().strip()
        st['bg_offset'] = self.bgSpin.value()
        st['direction'] = self.dirCombo.currentText()
        st['qc'] = self.qcSpin.value()
        st['qoff'] = self.qoffSpin.value()
        st['norm'] = self.normSpin.value() if self.normCheck.isChecked() else None
        st['errors'] = self.errCombo.currentData()
        st['low_qz_slit'] = self.lowCheck.isChecked()
        st['roi_bad_pixel'] = self.badCheck.isChecked()

    def changed(self, *_a):                                # the name the page's callers used before #882
        self.settings_changed()

    def export(self):
        if self.model.result is None:
            self.status.setText('Reduce first: there is nothing to export.')
            return
        start = os.path.join(self.model.out_dir or '', '%s_S%s' % (os.path.basename(self.model.spec or 'run'),
                                                                   scans_text(self.model.scans).replace(', ', '_')))
        name, _ = QFileDialog.getSaveFileName(self, 'Export reflectivity (the name gets _ref.txt, _rrf.txt)', start)
        if not name:
            return
        for end in ('_ref.txt', '_rrf.txt'):
            if name.endswith(end):
                name = name[:-len(end)]
        try:
            paths = self.model.export(name)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not exported: %s' % e)
            return
        self.status.setText('Exported: %s' % ', '.join(os.path.basename(p) for p in paths))

    # ---- the figures
    def show_result(self, *_a):
        self.show_provenance()
        self.resultBox.refresh()
        self.draw_curves()

    def draw_curves(self):
        """The atlas (#449) of the result on show, or why there is none."""
        m, r = self.model, self.model.result
        w = self.atlasWidget
        if r is None:
            w.show_message('Reducing…' if m.running else ('No result: %s' % m.error if m.error else
                                                          'Choose a series: it is reduced at once'))
            return
        if isinstance(m.atlas, Exception) or m.atlas is None:
            w.show_message('The atlas could not be made: %s' % m.atlas)
            return
        if w.atlas is not m.atlas:
            w.set_atlas(m.atlas)


# ---------------------------------------------------------------- Raw data

class RawPage(QWidget):
    """Reflectivity › Raw data: the frames as Ref Patch sums them."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflRawPage')
        self.det = None
        self._drawn_key = None           # _key() of the last frame drawn: the view is set when it changes
        self._frames = {}                # path -> (image, error, pixel tiers), read once per series, oldest first
        self._frames_for = None          # (the model's experiment, its scans, the PILATUS3 reading) the frames belong to
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Raw data', 'What was measured, before any patch: each frame with the '
                                 'boxes Ref Patch sums, and the counts in them')
        lv.addWidget(SeriesBox(model))
        box = QGroupBox('Frames')
        f = QFormLayout(box)
        self.logCheck = QCheckBox('log scale')
        self.logCheck.setObjectName('reflRawLogCheckBox')
        self.logCheck.setChecked(True)
        self.logCheck.setToolTip('Counts on a log scale (negative and masked pixels shown as the lowest colour)')
        f.addRow(self.logCheck)
        self.zoomCheck = QCheckBox('zoom on the ROI')
        self.zoomCheck.setObjectName('reflRawZoomCheckBox')
        self.zoomCheck.setChecked(True)
        self.zoomCheck.setToolTip('Show the region around the boxes; untick for the whole frame. A zoom made with the '
                                  'toolbar is kept while the frames play')
        f.addRow(self.zoomCheck)
        self.fpsCombo = QComboBox()
        self.fpsCombo.setObjectName('reflRawFpsComboBox')
        self.fpsCombo.addItems(['2 fps', '5 fps', '10 fps'])
        self.fpsCombo.setToolTip('Frames per second of Play')
        f.addRow('Play', self.fpsCombo)
        self.info = QLabel('')
        self.info.setObjectName('reflRawInfoLabel')
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        f.addRow(self.info)
        lv.addWidget(box)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QSplitter(Qt.Vertical)
        top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        # the frame on an image panel (#465 plan 2: the wheel zooms, a drag pans); the card is built by hand
        from views.image import ImagePanel
        c1 = QFrame()
        c1.setFrameShape(QFrame.StyledPanel)
        cv = QVBoxLayout(c1)
        cv.setContentsMargins(4, 4, 4, 4)
        cap = QLabel('The frame: the ROI (white) and its two background boxes (cyan), where Ref Patch sums them')
        cap.setWordWrap(True)
        cap.setStyleSheet('font-weight: 600;')
        cv.addWidget(cap)
        self.panel = ImagePanel(c1)
        self.panel.setObjectName('reflRawFramePanel')
        self.panel.setMinimumHeight(260)
        addendumtip.tip(self.panel, 'The frame in counts per Monc, with the boxes Ref Patch sums; the wheel zooms and '
                                    'a drag pans.', 'exp.ref.raw-frame')
        cv.addWidget(self.panel, 1)
        self.lineCut = base.line_cut(c1, self.panel, ('column', 'row'), ('px', 'px'), 'y', 'reflRawCut', self)
        tv.addWidget(c1, 1)
        bar = QHBoxLayout()
        self.prevButton = QPushButton('◀')
        self.prevButton.setObjectName('reflRawPrevPushButton')
        self.playButton = QPushButton('Play')
        self.playButton.setObjectName('reflRawPlayPushButton')
        self.playButton.setCheckable(True)
        self.nextButton = QPushButton('▶')
        self.nextButton.setObjectName('reflRawNextPushButton')
        for b, tip in ((self.prevButton, 'The frame before (left arrow)'),
                       (self.playButton, 'Play the frames as a movie, the zoom and scale kept'),
                       (self.nextButton, 'The next frame (right arrow)')):
            b.setToolTip(tip)
            bar.addWidget(b)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setObjectName('reflRawFrameSlider')
        self.slider.setToolTip('The frame on show, in the order of the scans and their points')
        bar.addWidget(self.slider, 1)
        self.frameLabel = QLabel('')
        bar.addWidget(self.frameLabel)
        tv.addLayout(bar)
        right.addWidget(top)
        bottom = QWidget()
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        c2, self.figN, self.canN = figure_card('ROI (●) and background (○) counts per Monc against Qz, by scan')
        c3, self.figM, self.canM = figure_card('Monc and absorber per point')
        bl.addWidget(c2)
        bl.addWidget(c3)
        right.addWidget(bottom)
        right.setSizes([560, 300])
        h.addWidget(right, 1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.prevButton.clicked.connect(lambda: self.slider.setValue(self.slider.value() - 1))
        self.nextButton.clicked.connect(lambda: self.slider.setValue(self.slider.value() + 1))
        self.playButton.toggled.connect(self.play)
        self.slider.valueChanged.connect(self.draw_frame)
        self.logCheck.toggled.connect(lambda *_: self.draw_frame())
        self.zoomCheck.toggled.connect(lambda *_: self.draw_frame())      # a new key: the zoom view, or the whole frame
        model.seriesChanged.connect(self.refresh)
        model.reduced.connect(self.draw_counts)
        self.shown_once = False
        self.refresh()

    def showEvent(self, ev):
        super().showEvent(ev)
        if not self.shown_once:
            self.shown_once = True
            self.refresh()

    def reading_changed(self):
        """The PILATUS3 reading preference changed (``images.FLAT_FIELD_EXACT``): the frame on the screen is read
        again and drawn at once, at the same zoom (the main window's setPreference calls this). Nothing before the
        page is first shown."""
        if self.shown_once:
            self.draw_frame()

    def refresh(self, *_a):
        self._drawn_key = None           # the next frame is shown with the zoom box's view, or whole
        if not self.isVisible() and not self.shown_once:
            return
        frames = self.model.frames()
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(len(frames) - 1, 0))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.draw_frame()
        self.draw_counts()
        self.draw_monitors()

    def play(self, on):
        self.playButton.setText('Pause' if on else 'Play')
        if on:
            self.timer.setInterval(int(1000 / int(self.fpsCombo.currentText().split()[0])))
            self.timer.start()
        else:
            self.timer.stop()

    def step(self):
        n = self.slider.maximum()
        self.slider.setValue(0 if self.slider.value() >= n else self.slider.value() + 1)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Left:
            self.slider.setValue(self.slider.value() - 1)
        elif e.key() == Qt.Key_Right:
            self.slider.setValue(self.slider.value() + 1)
        elif e.key() == Qt.Key_Space:
            self.playButton.toggle()
        else:
            super().keyPressEvent(e)

    def boxes(self, k, f, image, error):
        """The boxes Ref Patch sums on frame ``k`` of the series (``reflectivity.frame_row``; on the 1M the spot the
        result found there, the box turned with the frame)."""
        from lss_core import display, reflectivity as refl
        st = self.model.settings
        slit = parse_slit(st['slit'])
        frames = self.model.frames()
        first = next(i for i, g in enumerate(frames) if g.scan == f.scan) == k
        r = self.model.result
        sp = self.model.exp.scans[f.scan].parameters
        direction = st['direction']
        if sp.get('DetectorModel') == 'Pilatus 1M':
            spot = r.spots.get((f.scan, f.index)) if r is not None else None
            if spot is None:
                return None, 'Pilatus 1M: reduce first to see where its spot was found'
            slit = (slit[1], slit[0])
            direction = 'V' if direction == 'H' else 'H'
            s = slit[0] if direction == 'H' else slit[1]
            bg = float(st['bg_offset']) * f.distance * math.pi / 180 / refl.PIXEL_MM / s
            use = ([5, slit[1]] if (first or st['low_qz_slit']) and 0.02 < f.qz < 0.03 else list(slit))
            return display.roi_boxes(use, spot[:2], bg, direction), ('spot found' if spot[2] else 'spot not found: '
                                                                     'at the prediction')
        _, info = refl.frame_row(self.det, image, error, f.monitor, f.beam_xy, f.qz, slit, float(st['bg_offset']),
                                 direction, f.distance, low_qz_slit=first or bool(st['low_qz_slit']))
        moved = info['offset']
        return (display.roi_boxes(info['slit'], info['centre'], info['bg'], direction),
                'centre %d, %d (%+d, %+d px from the beam pixel)' % (info['centre'][0], info['centre'][1],
                                                                     moved[0], moved[1]))

    FRAMES_KEPT = 256                  # frames held in memory at most (oldest dropped first)
    FRAMES_BYTES = 400e6               # and at most this many bytes (a 1M frame and its error take 16 MB; the
                                       # window beside it holds ~110 MB)

    def _frame_data(self, f):
        """(image, error) of frame ``f`` as floats, read from disk once per series and kept (``self._frames``).
        Read again after the PILATUS3 reading preference changes ("as camserver stored", which is
        ``images.FLAT_FIELD_EXACT``): the values, their errors and the pixels' tiers depend on it."""
        from lss_core import images
        key = (self.model.exp, tuple(self.model.scans), bool(images.FLAT_FIELD_EXACT))
        if self._frames_for is None or self._frames_for[0] is not key[0] or self._frames_for[1:] != key[1:]:
            self._frames, self._frames_for = {}, key           # another series, SPEC file or reading: nothing kept
        if self.det is None:
            from TwoDDetector import TwoDDetector
            self.det = TwoDDetector('Pilatus')
        hit = self._frames.get(f.path)
        if hit is None:
            if self.det.openFile(f.path) == -1:              # not read: nothing kept, said by draw_frame
                raise IOError('%s could not be opened' % os.path.basename(f.path))
            hit = (np.array(self.det.imageData, float), np.array(self.det.errorData, float),
                   getattr(self.det, 'pixelTiers', None))
            self._frames[f.path] = hit
            while len(self._frames) > self.FRAMES_KEPT or (
                    len(self._frames) > 1 and sum(v[0].nbytes + v[1].nbytes for v in self._frames.values())
                    > self.FRAMES_BYTES):
                self._frames.pop(next(iter(self._frames)))
        else:
            self.det.pixelTiers = hit[2]         # the boxes (frame_row) read the detector's tiers of this frame
        return hit[0], hit[1]

    def draw_frame(self, *_a):
        from lss_core import display
        panel = self.panel
        frames = self.model.frames()
        if not frames:
            panel.clear('Choose a series: its frames play here' if self.model.exp is not None else
                        'Open a SPEC file (File › Open)')
            self._drawn_key = None
            self.frameLabel.setText('')
            return
        k = min(self.slider.value(), len(frames) - 1)
        f = frames[k]
        try:
            image, error = self._frame_data(f)
        except Exception as e:                     # noqa: BLE001 (a frame that cannot be read is said)
            panel.clear('Frame not read: %s' % e)
            self._drawn_key = None
            return
        per = f.monitor is not None and f.monitor > 0
        shown = image / f.monitor if per else image
        log = self.logCheck.isChecked()
        try:
            vmin, vmax = display.robust_limits([shown], log)
            ok = bool(np.isfinite(shown).any() and np.isfinite(vmin) and np.isfinite(vmax))
        except Exception:                          # noqa: BLE001 (nothing to scale)
            ok = False
        if not ok:
            panel.clear('No counts on this frame')
            self._drawn_key = None
            return
        vmin, vmax = display.safe_limits(vmin, vmax, log)
        panel.set_scale(log, vmin, vmax, unit='counts / Monc' if per else 'counts', redraw=False)   # set_frame draws
        rows, cols = shown.shape
        panel.set_frame(0, shown, (-0.5, cols - 0.5, -0.5, rows - 0.5), '%d / %d' % (k + 1, len(frames)))
        panel.set_labels('column (px)', 'row (px)')
        try:
            boxes, note = self.boxes(k, f, image, error)    # from the raw frame, never the per-Monc copy
        except Exception as e:                     # noqa: BLE001
            boxes, note = None, 'boxes not drawn: %s' % e
        specs, centre = [], None
        for i, (name, (r0, r1, c0, c1)) in enumerate(boxes or []):
            specs.append(dict(rect=(c0 - 0.5, r0 - 0.5, c1 - c0, r1 - r0), role='signal' if i == 0 else 'bg',
                              dashed=False))
            if i == 0:
                centre = ((c0 + c1) / 2.0, (r0 + r1) / 2.0)
        panel.set_overlays(0, boxes=specs)
        key = self._key()
        if key != self._drawn_key:                 # a new series or the zoom box changed: the view; else the user's
            if self.zoomCheck.isChecked() and centre is not None:
                span = max(60, int(3 * max(parse_slit(self.model.settings['slit']))))
                panel.set_view_range(((centre[0] - span, centre[0] + span),
                                      (centre[1] - 0.6 * span, centre[1] + 0.6 * span)))
            else:
                panel.fit_all()
        self._drawn_key = key
        self.frameLabel.setText('%d / %d' % (k + 1, len(frames)))
        self.info.setText('S# %d point %d · Qz %.4f 1/Å · Monc %.4g · absorber %s<br>%s' % (
            f.scan, f.index, f.qz, f.monitor, f.absorber, note))

    def _key(self):
        return (tuple(self.model.scans), self.zoomCheck.isChecked())

    def draw_counts(self, *_a):
        fig = self.figN
        fig.clf()
        ax = fig.add_subplot(111)
        r = self.model.result
        if r is None:
            message_on(ax, 'Reducing…' if self.model.running else 'The counts appear when the series is reduced')
            self.canN.draw_idle()
            return
        for k, n in enumerate(r.order):
            d = np.asarray(r.per_scan[n], float)
            c = SCAN_COLOURS[k % 8]
            ax.plot(d[:, 0], d[:, 3], 'o', ms=3, color=c, label='S# %s' % n)
            ax.plot(d[:, 0], 0.5 * (d[:, 5] + d[:, 6]), 'o', ms=3, mfc='none', color=c)
        ax.set_yscale('log')
        ax.set_xlabel('Qz (1/Å)')
        ax.set_ylabel('counts / Monc')
        ax.legend(fontsize=7, frameon=False, ncol=2)
        self.canN.draw_idle()

    def draw_monitors(self):
        fig = self.figM
        fig.clf()
        frames = self.model.frames()
        if not frames:
            message_on(fig.add_subplot(111), 'No frames')
            self.canM.draw_idle()
            return
        ax = fig.add_subplot(111)
        x = np.arange(len(frames))
        ax.plot(x, [f.monitor for f in frames], '.-', color='#333333', lw=0.8, label='Monc')
        ax.set_yscale('log')
        ax.set_xlabel('point (in order)')
        ax.set_ylabel('Monc')
        ax2 = ax.twinx()
        ax2.step(x, [f.absorber if f.absorber is not None else np.nan for f in frames], where='mid',
                 color='#d95f02', lw=1, label='absorber')
        ax2.set_ylabel('absorber', color='#d95f02')
        self.canM.draw_idle()


# ---------------------------------------------------------------- Dynamics & burn

class DynamicsPage(QWidget):
    """Reflectivity › Dynamics & burn: a burn scan's test, with the ROI of the experiment's settings."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflDynamicsPage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Reflectivity · Dynamics & burn', 'How the reflected intensity changes with time '
                                 'on a burn scan (Experiment.burn, the Burn test tab\'s code)')
        box = QGroupBox('Input')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('reflBurnComboBox')
        self.combo.setToolTip('The burn scans of the open file routed to Reflectivity (Det_Th below 2°); the ROI is '
                              'the experiment\'s (Reduce & fit\'s slit and background)')
        f.addRow('Burn scan', self.combo)
        self.runButton = QPushButton('Burn test')
        self.runButton.setObjectName('reflBurnPushButton')
        self.runButton.setToolTip('Each frame\'s reflected intensity per Monc against time, the trend models '
                                  'compared by AICc, the time to a 5 % change')
        self.runButton.clicked.connect(self.run)
        f.addRow(self.runButton)
        lv.addWidget(box)
        self.verdict = QLabel('')
        self.verdict.setObjectName('reflBurnVerdictLabel')
        self.verdict.setWordWrap(True)
        self.verdict.setStyleSheet('background:#fff4e5; border:1px solid #f0b46a; padding:6px;')
        self.verdict.setToolTip('The verdict card (ngui\'s burn page): stable or changing, and the confident time to '
                                'a 5 % change')
        self.verdict.hide()
        lv.addWidget(self.verdict)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('Reflected intensity against time, every model fitted (the best thick), '
                                            'the 5 % time dotted', height=320)
        h.addWidget(c, 1)
        model.seriesChanged.connect(self.refill)
        model.burnDone.connect(self.show_burn)
        self.refill()
        self.show_burn()

    def refill(self):
        self.combo.clear()
        for s in self.model.burn_series():
            for n in s['scans']:
                self.combo.addItem('S# %d' % n, n)
        self.runButton.setEnabled(self.combo.count() > 0)
        if not self.combo.count():
            self.combo.addItem('no reflectivity burn scan in this file')

    def run(self):
        n = self.combo.currentData()
        if n is not None:
            self.model.run_burn(n)
            self.show_burn(running=True)

    def show_burn(self, running=False):
        from lss_core import burn as burnmod
        m = self.model
        self.fig.clf()
        if running:
            message_on(self.fig.add_subplot(111), 'Burn test of S# %s…' % m.burn_scan)
        elif m.burn_error is not None:
            message_on(self.fig.add_subplot(111), 'No burn test: %s' % m.burn_error)
        elif m.burn is None:
            message_on(self.fig.add_subplot(111), 'Choose a burn scan and press Burn test')
        else:
            try:
                burnmod.plot(m.burn, self.fig, title='S# %d' % m.burn_scan, fontsize=8)
            except Exception as e:                 # noqa: BLE001
                self.fig.clf()
                message_on(self.fig.add_subplot(111), 'Not drawn: %s' % e)
            t, q = m.burn.safe_time()
            v = {k: w for k, w in burnmod.verdicts(m.burn.trends).items() if w != 'best '}
            head = ', '.join('%s %s' % (burnmod.LABELS.get(k, k), w) for k, w in v.items())
            limit = ('no limit: no trend fitted' if math.isinf(t) and not m.burn.limit_judged()
                     else 'no 5 %% change within the scan (%.3g %s)' % (m.burn.span(), m.burn.x_unit())
                     if math.isinf(t) else '5 %% change of the %s in ≥ %.3g %s' % (q, t, m.burn.x_unit()))
            self.verdict.setText('<b>S# %d: %s</b><br>%s' % (m.burn_scan, head, limit))
            try:
                self.verdict.setToolTip(burnmod.summary_text(m.burn))
            except Exception:                  # noqa: BLE001 (#400: no model fitted)
                self.verdict.setToolTip('')
            self.verdict.show()
        self.can.draw_idle()


# ---------------------------------------------------------------- Compare

class ComparePage(QWidget):
    """Reflectivity › Compare: the reflectivities saved in the workbook, new ones ticked as they come."""

    def __init__(self, model):
        super().__init__()
        import comparetab
        self.model = model
        self.setObjectName('reflComparePage')
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        t = QLabel('<b>Reflectivity · Compare</b> — every reflectivity saved in this SPEC file\'s workbook (made here '
                   'or in the reader), newest ticked as it arrives')
        t.setWordWrap(True)
        v.addWidget(t)
        self.tab = comparetab.CompareTab(self)
        self.tab.rrfChanged = self.refresh
        self.atlasCheck = QCheckBox('Atlas view')
        self.atlasCheck.setObjectName('reflCompareAtlasCheckBox')
        self.atlasCheck.setChecked(True)
        addendumtip.tip(self.atlasCheck, 'Draw the ticked curves as the atlas\'s comparison view; untick for the '
                                         'plain overlay.', 'exp.ref.compare-atlas')
        self.tab.layout().itemAt(0).layout().insertWidget(3, self.atlasCheck)
        self._plain_draw = self.tab.draw
        self.tab.draw = self.draw                     # the tab's own signals call it (relist, ticks, ratio)
        self.atlasCheck.toggled.connect(lambda *_: self.draw())
        v.addWidget(self.tab, 1)
        model.saved.connect(lambda *_: self.refresh())
        model.seriesChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        from lss_core import compare, workbook
        m = self.model
        if m.spec is None:
            self.tab.show_entries([], 'Open a SPEC file: its saved reflectivities are compared here.')
            return
        path = m.workbook_path()
        if not os.path.exists(path):
            self.tab.show_entries([], 'Nothing saved yet: each reduction is saved by itself as it is made.')
            return
        try:
            items = compare.entries(workbook.Workbook(path), label=self.tab.label())
        except Exception as e:                     # noqa: BLE001
            self.tab.show_entries([], 'The workbook could not be read: %s' % e)
            return
        self.tab.show_entries(items, '%d saved %s curve%s in %s' % (len(items), self.tab.label(),
                                                                    '' if len(items) == 1 else 's',
                                                                    os.path.basename(path)))

    def draw(self):
        """The ticked curves: the atlas's comparison view (#449) when "Atlas view" is ticked, else the plain
        overlay of the reader's Compare tab."""
        if not self.atlasCheck.isChecked():
            return self._plain_draw()
        import atlasplot
        from lss_core import atlas
        tab = self.tab
        shown = [e for e in tab.shown() if e.data is not None and e.data.ndim == 2 and len(e.data)
                 and e.data.shape[1] >= 2]
        fig = tab.plotWidget.canvas.fig
        if not shown:
            return self._plain_draw()                 # its sentence: tick curves, or nothing saved yet
        curves = []
        for e in shown:
            d = np.asarray(e.data, float)
            sig = d[:, 2] if d.shape[1] > 2 else np.zeros(len(d))
            curves.append(atlas.from_curve(d[:, 0], d[:, 1], sig, label=e.title()))
        style = atlasplot.COMPARE.but(ratio=tab.ratioCheckBox.isChecked())
        atlasplot.draw(fig, curves, style)
        fig.axes[0].set_ylabel(tab.label())
        tab.axes = list(fig.axes)
        tab.plotWidget.canvas.ax = fig.axes[0]
        tab.plotWidget.canvas.draw()


PAGES = {'raw': RawPage, 'patching': PatchingPage, 'reduce': ReducePage,
         'dynamics': DynamicsPage, 'compare': ComparePage}
Model = ReflModel                     # the registry of expgui/window.py asks every experiment module for Model and PAGES
