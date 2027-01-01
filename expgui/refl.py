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
- ``PatchingPage`` (#882, the owner, 2026-12-23: "patching first", then "Replace" the join dialog): the patch method
  and the between-scan step error; the patched curve and the join on show's close-up side by side; one wide list of
  the joins with each join's overlap points under it; the scale on scan b; the joins worked through one at a time
  (Back, Discard, Restore, Apply, Next). A click on a join in Reduce & fit's atlas opens it here.
- ``ReducePage``: the ROI and the corrections in a slim strip above the atlas (the owner, 2026-12-25, m882rf), with
  Reduce (by itself after a change) and Save (the workbook); the reflectivity atlas the width under it (#449,
  ``expgui.atlas``: R or R/RF with everything that goes into it, the ROI close-up of the point on show, a join's
  dialog) and the provenance line; File › Export… writes the result on show (``export_to``: ``_ref.txt``,
  ``_rrf.txt``, the covariance sidecars), the page's Export… having moved there (#795).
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
from PyQt5.QtGui import QBrush, QColor, QFont
from PyQt5.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox,
                             QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QRadioButton, QSlider, QSplitter, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                             QWidget)

from . import base
from . import divide as _divide
# the shared machinery (expgui/base.py), importable from here as before: the tests and atlas.py use these names
from .base import (MUTED, _LIVE, ExperimentModel, Worker, default_out_dir, figure_card, left_column,  # noqa: F401
                   message_on, parse_scans, scans_text, series_label, wait_workers)

from lss_core import errors as _errmod, patching as _patching
from .errors import errors_kw, model_of as errors_model, own_terms, short_text as errors_text
from views import addendumtip

# between_scans: the joint patch's default, as Experiment.reflectivity resolves None (on since 2026-12-08, #520)
DEFAULTS = dict(slit='21,11', bg_offset=0.5, direction='H', method='joint', qc=0.0217, qoff=0.0, norm=None,
                errors='default', low_qz_slit=False, roi_bad_pixel=False,
                between_scans=bool(_patching.DEFAULT_BETWEEN_SCANS), drops=None, factors=None)
ROI_BAD_PIXEL_FACTOR = 10           # the owner, 2026-12-02 (#395): when the pass is used, the factor is 10
# Raw data's ROI and background chart: its tooltip names the rows' units, as its axis does (#961: it said per Monc)
COUNTS_TIP = 'ROI (●) and background (○) against Qz, by scan, in %s.'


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
    errors = errors_model(st)                # its own terms and the shared monitor (expgui.errors; None: the default)
    if errors is not None:
        kw['errors'] = errors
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
    # Preferences' Foil prior and keep saturated points (ReflModel.follow_preferences): only away from their defaults
    if st['method'] != 'legacy' and not st.get('foil_prior', True):
        kw['foil_prior'] = False
    if st.get('keep_saturated'):
        kw['saturated'] = 'keep'
    if st.get('rf_smear'):                 # #864: 'R_F with resolution', with the sigma_Q fitted at the edge
        kw['rf_smear'] = dict(st['rf_smear'])
    kw.update(_divide.pre(st.get('divide')).call_kw('reflectivity'))   # #921, #933: the divisor (when not Monc),
    return kw                                   # each scan's rows over its transmission; the object where needed


def made_with(st, again):
    """The settings ``st`` with what ``auto_qoff`` set by itself (``again``); a smeared R_F that went (None)
    leaves the settings."""
    out = dict(st, **again)
    if out.get('rf_smear') is None:
        out.pop('rf_smear', None)
    return out


def auto_qoff(r, st, qoff_auto=None, force=False):
    """#864 (``lss_core.qoff_auto``; the owner, 2026-12-21: "get q offset as best as we can, along with the resolution
    of q, don't scale by any bogus factors, and do these things without user input"): Qoff and sigma_Q at the edge of
    the reflectivity ``r`` made with the settings ``st``, as the old GUI's Reflectivity tab sets them.
    ``qoff_auto``: the last Qoff set by itself (a Qoff in the box away from it was typed, and stays); ``force``: the
    way was just chosen. Returns (the ``AutoQoff``, {setting: value} of what differs from ``st``: 'qoff', and
    'rf_smear' under 'R_F with resolution', None where no sigma_Q can be had)."""
    from lss_core import qoff_auto as QA
    ref = np.asarray(r.ref, float)
    qoff, qc = float(st['qoff']), float(st['qc'])
    ok = np.isfinite(ref[:, 1]) & np.isfinite(ref[:, 2]) & (ref[:, 1] > 0) & (ref[:, 2] > 0)
    energy = float(r.energy_kev) if getattr(r, 'energy_kev', None) else 10.0
    # ``r.ref`` keeps the raw Qz whatever the Qoff (it enters R/R_F only: reflectivity.finish), so the fit takes it as
    # it is, and reads the same Qoff whichever Qoff the curve was reduced with
    a = QA.decide(ref[ok, 0], ref[ok, 1], ref[ok, 2], qc, st.get('qoff_mode', QA.DEFAULT_MODE), qoff, qoff_auto,
                  force, energy, QA.beta_of(qc, energy))
    again = {}
    if a.qoff is not None and abs(a.qoff - qoff) > QA.TYPED_TOL:
        again['qoff'] = a.qoff
    sm = QA.smear(a.fit) if st.get('rrf_resolution') else None
    if sm != st.get('rf_smear'):
        again['rf_smear'] = sm
    return a, again


def run_reduce(st):
    """What the run's edges are reduced with for its median sigma_Q (#864, ``Experiment.qres_run``): the settings
    that hold for any scan (the ROI, the background's offset and side, the low-Qz slit, the ROI bad-pixel pass, the
    error model), as the old GUI's refRunReduceArgs; a series' own (drops, factors, the patch) are not theirs."""
    kw = dict(slit=parse_slit(st['slit']), bg_offset=float(st['bg_offset']), direction=st['direction'])
    if st.get('low_qz_slit'):
        kw['low_qz_slit'] = True
    if st.get('roi_bad_pixel'):
        kw['roi_bad_pixel_factor'] = ROI_BAD_PIXEL_FACTOR
    errors = errors_model(st)
    if errors is not None:
        kw['errors'] = errors
    kw.update(_divide.pre(st.get('divide')).call_kw('reflectivity'))   # #921, #933
    return kw


def factors_for_absorbers(model, out):
    """#921: Reflectivity's typed join factors (``settings['factors']``, the scale between the rows joined) in the units
    of the rows with the absorbers out (``out`` True) or in, as the absorbers switch flips: each join's factor (and its
    error) times or over a(n_j)/a(n_j+1), a = 1/T(n) of the two scans' #A, in the order of the result on show.
    (None, a sentence) where it cannot be done (no result to take the order from, an absorber not known): the typed
    factors are then dropped, and the sentence says so; ({...}, None) otherwise."""
    factors = model.settings.get('factors')
    if not factors:
        return factors, None
    r = getattr(model, 'result', None)
    order = list(getattr(r, 'order', None) or [])
    try:
        if len(order) < 2:
            raise ValueError('no result on show to take the scans\' order from')
        a = model.exp._absorber_factors(order, {})       # not known: kept in, as the reduction keeps them
        new = {}
        for j, f in factors.items():
            k = a[order[int(j)]] / a[order[int(j) + 1]]
            k = k if out else 1.0 / k
            new[j] = tuple(float(v) * k for v in f) if isinstance(f, (tuple, list)) else float(f) * k
        return new, None
    except (ValueError, KeyError, IndexError, AttributeError) as e:
        return None, ('Reflectivity\'s typed join factors were dropped: they are in the rows\' units, which the '
                      'absorbers switch changes, and they could not be converted (%s).' % e)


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
        kw['foil_prior'] = kw.pop('foil_prior', True)                     # in its place, off or on
    used = output_used(None, st['method'], kw.get('factors'))
    if used != 'averaged':
        kw['output'] = used
        kw['step_error'] = patching.step_error_mode()                     # None: the default, or the session's (#374)
    kw['saturated'] = kw.pop('saturated', 'exclude')
    parts = ['%s=%r' % (k, v) for k, v in kw.items()] + [errmod.script_kw(errmod.as_model(errors))]
    return 'ref = exp.reflectivity(%r, %s)' % (list(scans), ', '.join(parts))


class ReflModel(ExperimentModel):
    """The Reflectivity experiment's state, shared by its four pages (the life cycle is ``ExperimentModel``'s)."""
    burnDone = pyqtSignal()
    autoReduceChanged = pyqtSignal(bool)   # the "Reduce as settings change" tick, on both result boxes (#882)
    joinRequested = pyqtSignal(int)        # a join clicked in the atlas: Patching opens it (#882)
    noted = pyqtSignal(str)                # #864: a line for Messages (the Qoff set by itself, or why it was kept)
    runResChanged = pyqtSignal()           # #864: the run's median sigma_Q is being worked out, or arrived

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
        self.seeded_for = False          # the SPEC file the patch method and step were last seeded for (reset_file)
        self.auto = None                 # #864: lss_core.qoff_auto.AutoQoff of the result on show, or its exception
        self.qoff_auto = None            # the last Qoff set by itself: a Qoff in the box away from it was typed
        self.qoff_force = False          # the way was just chosen: the next reduction sets Qoff over a typed one
        self.last_noted = None           # the last line said in Messages (said again only when it changes)
        self.run_res = None              # #864: (key, lss_core.qres_run.RunResolution) of the run, for its median
        self.run_task = None             # (key, its Worker) while the run's median is worked out

    def set_auto_reduce(self, on):
        """The "Reduce as settings change" tick of either result box: both follow (``autoReduceChanged``)."""
        if bool(on) != self.auto_reduce:
            self.auto_reduce = bool(on)
            self.autoReduceChanged.emit(self.auto_reduce)

    # ---- the file
    def reset_file(self):
        """Another file: no burn test, and the patch method and the between-scan step as Preferences hold them (the
        Preferences gap, 2026-12-24, as FluoModel.reset_file takes Fit lines'); at their defaults, DEFAULTS'. Only
        when the file's path changes: File › Reload and Output folder… open the same file again, and keep the
        choices made on the Patching strip."""
        from lss_core import preferences
        from .prefs import patch_method
        self.burn, self.burn_error, self.burn_scan = None, None, None
        path = os.path.normcase(os.path.abspath(self.spec)) if self.spec else None
        if path == self.seeded_for:
            return
        self.seeded_for = path
        p = preferences.load()
        self.settings.update(method=patch_method(p), between_scans=bool(p.get('patch_between_scans', True)))

    # ---- the preferences with no control in the layout (the Preferences gap, 2026-12-24)
    def reduce(self):
        self.follow_preferences()
        return super().reduce()

    def follow_preferences(self):
        """Preferences' Foil prior, low-background count and keep saturated points set in the settings as a reduction
        starts (as follow_monitor_doubt), each only while away from its default: at the defaults the settings, their
        key and the recipe are as before."""
        from lss_core import preferences, qoff_auto as QA
        from .prefs import low_background
        p = preferences.load()
        # #864: how Qoff is set and 'R_F with resolution' are the old GUI's preferences, so the two windows agree
        for key, value, default in (('foil_prior', bool(p.get('patch_foil_prior', True)), True),
                                    ('low_background', low_background(p), _errmod.LOW_BACKGROUND),
                                    ('keep_saturated', bool(p.get('ref_keep_saturated', False)), False),
                                    ('qoff_mode', QA.mode_of(p.get('ref_qoff_method')), QA.DEFAULT_MODE),
                                    ('rrf_resolution', bool(p.get('rrf_resolution', False)), False)):
            if value == default:
                self.settings.pop(key, None)
            else:
                self.settings[key] = value
        if not self.settings.get('rrf_resolution'):
            self.settings.pop('rf_smear', None)

    def reset(self):
        """The base's reset (the result, error and what it was made with), then Reflectivity's own: the join
        checks, the atlas, and a join's choices, which belong to its series."""
        super().reset()
        self.settings['drops'] = self.settings['factors'] = None
        self.checks, self.atlas, self.auto = [], None, None

    def reflectivity_series(self):
        return [s for s in self.series if s['kind'] == 'reflectivity']

    def burn_series(self):
        return [s for s in self.series if s['kind'] == 'burn-ref']

    # ---- reducing
    def check(self, settings, scans=None):
        reflectivity_kwargs(settings)

    def busy_text(self, scans, settings):
        return 'Reducing %s (%s, %d scans)…' % (series_label(scans), settings['method'], len(scans))

    def job_kwargs(self):
        """#864: the last Qoff set by itself, and whether the way was just chosen (taken once)."""
        force, self.qoff_force = self.qoff_force, False
        return dict(qoff_auto=self.qoff_auto, force=force)

    def job(self, exp, scans, settings, qoff_auto=None, force=False):
        """``Experiment.reflectivity``, Qoff and sigma_Q set by themselves at its edge (#864, ``auto_qoff``: reduced
        again where they change what it is made with), its join checks and its atlas (#449), in the Worker thread."""
        r = exp.reflectivity(scans, **reflectivity_kwargs(settings))
        try:
            auto, again = auto_qoff(r, settings, qoff_auto, force)
        except Exception as e:                     # noqa: BLE001 (Messages says so; the result stands)
            auto, again = e, {}
        if again:
            r = exp.reflectivity(scans, **reflectivity_kwargs(made_with(settings, again)))
        try:
            checks = exp.join_checks(scans, result=r)
        except Exception:                          # noqa: BLE001 (the checks are a report; the result stands)
            checks = []
        try:                                       # the atlas (#449): what it draws, gathered once per result
            from lss_core import atlas
            at = atlas.atlas(exp, r, checks=checks, label=series_label(scans))
        except Exception as e:                     # noqa: BLE001 (the page says so; the result stands)
            at = e
        return r, checks, at, auto, again

    def _reduced(self, out, exp, spec, scans, key, st):
        """The base's, with what the job set by itself folded into the settings the result was made with (#864),
        so that its recipe, its save and ``current`` name the Qoff and the R_F it was made with."""
        if isinstance(out, tuple) and len(out) == 5 and out[4]:
            st = made_with(st, out[4])
            key = self.settings_key(st)
        super()._reduced(out, exp, spec, scans, key, st)

    def accept(self, out, scans=None, settings=None):
        from lss_core import qoff_auto as QA
        self.result, self.checks, self.atlas, self.auto, again = out
        if again:                                  # #864: the settings on show take what was set by itself
            st = made_with(self.settings, again)
            self.settings.clear()
            self.settings.update(st)
        if isinstance(self.auto, QA.AutoQoff) and self.auto.qoff is not None:
            self.qoff_auto = self.auto.qoff
        if again:
            self.settingsChanged.emit()
        text = (self.auto.message() if isinstance(self.auto, QA.AutoQoff) else
                'Qoff and sigma_Q not fitted: %s' % self.auto if self.auto is not None else None)
        if text and text != self.last_noted:
            self.last_noted = text
            self.noted.emit('Reflectivity: ' + text)
        self.start_run_res(settings or self.settings)

    def reject(self, err):
        self.error, self.result, self.checks, self.atlas, self.auto = err, None, [], None, None

    # ---- #864: the run's median sigma_Q (the owner, 2026-12-22: "Add per-run median")
    def run_res_key(self, st):
        """What the run's median is made of: the SPEC file, Qc, the run's reduction settings (``run_reduce``) and the
        PILATUS3 reading a flat field of None stands for (#947: the old GUI's preference, which may change while the
        window is open; ``qres_run``'s own cache holds it since #937); None where there is no file or the settings do
        not read."""
        if self.exp is None or not self.spec:
            return None
        try:
            return (os.path.abspath(self.spec), round(float(st['qc']), 7), repr(sorted(run_reduce(st).items())),
                    _divide.flat_field_exact(st.get('divide')))
        except (KeyError, TypeError, ValueError):
            return None

    def run_res_now(self):
        """The run's median for the settings on show (lss_core.qres_run.RunResolution), or None."""
        k = self.run_res_key(self.settings)
        return self.run_res[1] if self.run_res is not None and k is not None and self.run_res[0] == k else None

    def start_run_res(self, st):
        """Work out the run's median for ``st`` on a thread (``Experiment.qres_run``): not again while one for the
        same key is under way, nor once made; the edges fitted before are not fitted again (qres_run's cache)."""
        key = self.run_res_key(st)
        if key is None or (self.run_res is not None and self.run_res[0] == key):
            return
        if self.run_task is not None and self.run_task[0] == key:
            return
        exp, qc, kw = self.exp, float(st['qc']), run_reduce(st)
        w = Worker(lambda: exp.qres_run(qc=qc, **kw))
        w.key = key
        w.done.connect(self._run_res_done)
        self.run_task = (key, w)
        w.start()
        self.runResChanged.emit()

    def _run_res_done(self, out):
        w = self.sender()
        key = getattr(w, 'key', None)
        if self.run_task is not None and self.run_task[0] == key:
            self.run_task = None
        if isinstance(out, Exception):
            self.noted.emit('Reflectivity: the run\'s median sigma_Q was not worked out: %s' % out)
        elif key is not None:
            self.run_res = (key, out)
            self.noted.emit('Reflectivity: ' + out.summary(self.run_energy()))
        self.runResChanged.emit()

    def run_energy(self):
        """The energy of the result on show (keV), at which the run's median is read; None without one."""
        r = self.result
        return float(r.energy_kev) if r is not None and getattr(r, 'energy_kev', None) else None

    def script_text(self):
        """The Script pane's recipe of the result on show (``script_line``, as ``save`` stores it)."""
        if self.result is None or not self.scans:
            return ''
        return script_line(self.scans, self.save_settings())

    # ---- saving and exporting
    def how_made(self):
        """How the result on show was made (#961 rows 2 and 6): the model's; the legacy patch takes no monitor
        rule."""
        from . import madewith
        made = madewith.of_model(self)
        if made and made['settings'].get('method') == 'legacy':
            made.update(takes_rule=False, rule_why='the legacy patch does not take the monitor rule')
        return made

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
        try:                                       # #961 row 7: the .ort's header, as the old window's save keeps it
            sett['orso'] = orso_header(self, st)
        except Exception:                          # noqa: BLE001 (a save must not fail on a header; its .ort says so)
            logging.getLogger(__name__).info('Reflectivity: the ORSO header was not made for the save', exc_info=True)
        recipe = script_line(self.scans, st)
        ref = np.asarray(r.ref, float)
        rid = wb.add_result('reflectivity', self.scans, data=ref, columns=['Qz', 'R', 'dR', 'dQz'][:ref.shape[1]],
                            label='R', note=note, settings=sett, recipe=recipe, origin='auto' if auto else 'user')
        from . import madewith                                        # #961 rows 2 and 6: what R was made with,
        kept = base.provenance_dict(madewith.complete_saved(self, getattr(r, 'provenance', None)))   # for its
        if kept is not None:                                          # export (the R/RF beside it is written with R)
            wb.add_provenance(rid, kept)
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
        nkw = _divide.pre(st.get('divide')).call_kw('burn')   # #921, #933: the frame keywords and the absorbers
        w = Worker(lambda: exp.burn(int(scan), slit=slit, bg_offset=float(st['bg_offset']),
                                    direction=st['direction'], monitor_doubt=md, **errors_kw(st), **nkw))   # #961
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


def edge_subphase(qc, wavelength):
    """(Qc, beta) for the .ort's edge fit (its sQz, #168), as the old window's ``refEdgeSubphase``: beta of the
    subphase whose Qc is ``qc`` (``fresnel.SUBPHASES``), else water's, at the energy of ``wavelength`` (Å); None
    outside the absorption table."""
    from lss_core import absorbers, fresnel
    sub = next((s for s in fresnel.SUBPHASES if abs(s.qc - qc) < 5e-6), fresnel.subphase('water'))
    try:
        return qc, fresnel.subphase_beta(sub, absorbers.energy_kev(wavelength))
    except ValueError:                             # an energy outside the absorption table: water's inside the fit
        return qc, None


OUTPUT_WORDS = {'stitched': 'stitched: factors fitted, then points merged', 'points': 'every point as measured',
                'averaged': 'the averaged chain'}


def corrections(model, st):
    """The reduction of the result on show in words, for the .ort's header (#961 row 7), as the old window's
    ``refCorrections`` says them, from the settings ``st`` it was made with: the frames' normalisation and absorbers,
    the ROI and background, the error model, the patch, the normalisation of R, and the frames left out (its
    provenance's, with why)."""
    from .errors import describe as errors_describe
    r = model.result
    out = ['frames normalised: %s' % rows_label(model, st),
           'ROI %s pixels, background from the side boxes at offset %g (%s)' % (st['slit'], float(st['bg_offset']),
                                                                              st['direction'])]
    if st.get('roi_bad_pixel'):
        out.append('ROI bad-pixel pass, factor %d' % ROI_BAD_PIXEL_FACTOR)
    out.append('error model: %s' % errors_describe(st))
    how = 'joint fit' if r.method == 'joint' else 'legacy patch'
    output = OUTPUT_WORDS.get((r.settings or {}).get('output'))
    out.append('scans joined by the %s%s%s' % (how, '; %s' % output if output else '',
                                               '; between-scan step error' if (r.settings or {}).get('between_scans')
                                               else ''))
    if st.get('factors'):                          # a join's factor chosen on Patching: (factor, error) or a factor
        typed = {int(j) + 1: f[0] if isinstance(f, (list, tuple)) else f for j, f in st['factors'].items()}
        out.append('join factors typed: %s' % ', '.join('join %d × %g' % (j, float(f))
                                                        for j, f in sorted(typed.items())))
    if st.get('norm'):
        out.append('divided by the normalisation factor %g' % float(st['norm']))
    else:
        out.append('normalised to the plateau below Qc %g' % float(st['qc']))
    gone = getattr(getattr(r, 'provenance', None), 'left_out', ())
    if gone:
        out.append('frames left out: %s' % '; '.join('S# %d point %d (%s)' % x for x in gone))
    return out


def orso_header(model, st):
    """The .ort's header a save keeps with the result on show (``settings['orso']``, which ``lss_core.export``
    writes from; #961 row 7: the layout kept none, so its saved results could not be written as ORSO), as the old
    window's ``refExportSettings`` builds it: the wavelength and the start of the first scan, the sample its series
    macro names, the corrections (``corrections``, from the settings ``st`` it was made with), and the Qc and beta
    of the edge fit."""
    from lss_core import naming, timing
    par = model.exp.scans[min(int(n) for n in model.scans)].parameters
    wl = par.get('Wavelength')
    o = dict(wavelength=float(wl) if isinstance(wl, (int, float)) and wl > 0 else None, start=None,
             sample=naming.sample_from_macro(par.get('SeriesMacro', '')), corrections=corrections(model, st))
    try:
        o['start'] = float(timing.parse_date(par['Date']))
    except (KeyError, TypeError, ValueError):
        pass
    if o['wavelength']:
        o['qc'], o['beta'] = edge_subphase(float(st['qc']), o['wavelength'])
    return o


def provenance(model, st=None):
    """The one line under the result (ngui principle 5): scans, method, errors, normalisation, saved. ``st``: the
    settings to say (a save's); by default those the result on show was made with (``made_settings``), else those on
    show. The normalisation is the frames', from both badges (#961: it read "/ Monc" whatever they said, in the
    workbook's ``command`` too): 'frames in counts / Monp, absorbers out'."""
    r = model.result
    if st is None:
        st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans)]
    if r is not None:
        bits.append('%s fit' % r.method if r.method == 'joint' else 'legacy patch')
    bits.append(errors_text(st))
    bits.append('frames in ' + rows_label(model, st))
    bits.append('slit %s, bg %g° %s' % (st['slit'], float(st['bg_offset']), st['direction']))
    if st.get('roi_bad_pixel'):
        bits.append('ROI bad pixels ×%d' % ROI_BAD_PIXEL_FACTOR)
    if st.get('norm'):
        bits.append('÷ %g' % float(st['norm']))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


def rows_label(model, st=None):
    """What Reflectivity's rows are in (the per-scan sums before the patch: each frame's ROI over the divisor, times
    1/T(n) with the absorbers out; no gain, which the patch takes out), from both badges as the settings ``st`` hold
    them (#961): 'counts / Monc, absorbers out'. ``st``: by default the settings the result on show was made with,
    else those on show."""
    if st is None:
        r = model.result
        st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    return _divide.frame_label(st.get('divide'), 'reflectivity',
                               gain_known=_divide.monp_gain_known(getattr(model, 'exp', None)))


# ---------------------------------------------------------------- the Input group
# ---------------------------------------------------------------- Patching and Reduce & fit, and what they share

def apply_join(model, j, drops, factor, restore):
    """A join's Apply on Patching (#449, #882): the drops and the scale into the settings, reduced again (``restore``:
    this join's drops cleared first)."""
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
    objectNames, 'Patch' makes Patching's. No Export…: the write-outs are File › Export…'s (#795; the owner,
    2026-12-23: "leaving only save results buttons")."""

    def __init__(self, model, prefix='', strip=False):
        super().__init__('' if strip else 'Result')
        self.model = model
        self.strip_form = strip
        name = lambda s: 'refl%s%s' % (prefix, s)          # noqa: E731
        if strip:                        # Patching's strip (m882v a1): one row, no frame; status and dropEffect are
            self.setFlat(True)           # the page's to place
            self.setStyleSheet('QGroupBox { border: 0; margin: 0; padding: 0; }')
        v = QHBoxLayout(self) if strip else QVBoxLayout(self)
        if strip:
            v.setContentsMargins(0, 0, 0, 0)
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
        v.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName(name('StatusLabel'))
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if not strip:
            v.addWidget(self.status)
        self.dropEffect = QLabel('')        # what the join dialog's last drop changed (the owner, 2026-12-23)
        self.dropEffect.setObjectName(name('DropEffectLabel'))
        self.dropEffect.setWordWrap(True)
        self.dropEffect.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.dropEffect.setToolTip('What the last Apply of a join\'s dropped points changed in the curve')
        if not strip:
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
        stale = r is not None and not m.current()   # a change waits to be reduced: Save would write the old one
        self.saveButton.setEnabled(r is not None and not stale)
        addendumtip.tip(self.saveButton, base.SAVE_STALE_TIP if stale else self.saveTip, 'ref.save')
        self.reduceButton.setEnabled(bool(m.scans))
        self.dropEffect.setText(update_drop_effect(m))
        if self.strip_form:                                # the strip keeps no empty line
            self.dropEffect.setVisible(bool(self.dropEffect.text()))


CELL_JOIN = Qt.UserRole + 50              # a row of Patching's list: its join; column 1 of a point: (side, k)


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


JOIN_ON_SHOW = '#dbe8fb'                   # the join being worked on: its row and its points (light blue)
JOIN_ACCEPTED = '#d8efdc'                  # a join accepted (Apply, or Next past it): light green (the owner, #882)
PENDING_OUT = 'left out (on Apply)'                 # "in the fit" of a point unticked, not yet applied (main man)
APPLIED_OUT = '✗'                                   # "in the fit" of a point an applied drop took out
def scale_text(f):
    """A scale (value, error) as '0.00148 ± 0.63 %'."""
    return '%.4g ± %.2f %%' % (f[0], 100 * f[1] / f[0] if f[0] else float('nan'))


PICK_PX = 7                                # a click on the join's close-up takes the nearest point this close (px)
TIE_PX = 3                                 # points this much farther than the nearest count as tied (px)


class PatchingPage(_ReflPage):
    """Reflectivity › Patching (#882): the joins of the scans into one curve, worked through in the page, one at a
    time (the owner, 2026-12-23: "Replace [the join dialog], fix labels, but figure out how to have only one selector
    list. Here's how: Each join gets highlighted in the list, and then after it is accepted its color changes. Put the
    two figures side by side on top and one wide list below").

    Then (the owner, on the first whole screen: "numeric details on every single point are in a subtab in a nice
    table. I like the highlighting scheme for which join it is on the overall plot let's just amp it up, and make it
    more graphically integrated. The idea is to have larger figures with more annotations and put the text table on
    the other tab"):

    - A slim strip of the settings (the owner, m882v a1): the patch method, the between-scan tick, Reduce as
      settings change, Reduce, Save, the summary; no heading names the join (the owner: "let the annotation on
      graph carry the purpose"); the step marker beside the sub-tabs.
    - Sub-tab Figures, the figures given the room, side by side: the patched curve with the joins worked into it
      (``expgui.atlas.draw_patched``: the join on show banded and labelled, accepted ones green with a ✓ chip; a click
      on a band or chip goes to that join), and the join on show's close-up (``expgui.atlas.draw_join``: the two
      scans, the joint fit, the points left out as ghosts, a box of its numbers, the residuals). A click on a point of
      the close-up leaves it out or puts it back.
    - Sub-tab Numbers: one table (``joinTree``) of every point of every join, a row per join (its scans, overlap, its
      own factor, the step against the foils, the flags) with its points under it. The join on show is highlighted
      and its points have in/out ticks; a join accepted (Apply, or Next past it) turns green. A click on another join
      goes to it.
    - Under both: the scale on scan b (all joins up to this one: as reduced, the joint fit alone, the foils' ratio)
      and Back,
      Discard, Restore, Apply, Next. Moving to another join with changes not applied applies them first; the join
      then opens from the new reduction. A click on a join's band in Reduce & fit's atlas opens this page at it."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflPatchingPage')
        self.index = 0                   # the join on show
        self.pending = None              # the join to open once the reduction in flight has landed
        self.shownAtlas = None           # the atlas the list was made from
        self.accepted = set()            # the joins accepted (Apply, or Next past them)
        self.rows = []                   # the join on show's rows (expgui.atlas.join_rows)
        self.known = None                # the join on show's scale from the foils, or None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        # the settings in a slim strip above the figures (the owner, 2026-12-23, m882v a1), the figures the width
        self.strip = QFrame()
        self.strip.setObjectName('reflPatchStrip')
        self.strip.setFrameShape(QFrame.StyledPanel)
        sv = QVBoxLayout(self.strip)
        sv.setContentsMargins(6, 3, 6, 3)
        row = QHBoxLayout()
        sv.addLayout(row)
        head = QLabel('<b>Patch</b>')
        head.setToolTip('Join the scans into one curve and check each join: the patch of Experiment.reflectivity, '
                        'the code of the reader\'s Ref Patch and of scripts')
        row.addWidget(head)
        self._patch_widgets()
        row.addWidget(self.methodCombo)
        row.addWidget(self.betweenCheck)
        self.resultBox = ResultBox(model, 'Patch', strip=True)
        for k in ('autoCheck', 'reduceButton', 'saveButton', 'status', 'dropEffect'):
            setattr(self, k, getattr(self.resultBox, k))
        row.addSpacing(12)
        row.addWidget(self.resultBox)
        sv.addWidget(self.status)
        sv.addWidget(self.dropEffect)
        rv.addWidget(self.strip)
        import flowrow                   # the strip wraps on a narrow window, so the Data dock can stay wide
        flowrow.wrap_row(row, 'reflPatchStripRow')
        self.steps = QLabel('')
        self.steps.setObjectName('reflJoinProcessSteps')
        self.steps.setToolTip('The joins in order: the one on show in bold, a tick where it was accepted')
        self.steps.setContentsMargins(0, 0, 8, 0)
        self.tabs = QTabWidget()
        self.tabs.setObjectName('reflPatchTabs')
        self.tabs.setCornerWidget(self.steps, Qt.TopRightCorner)   # the one progress cue, beside the sub-tabs
        figs = QSplitter(Qt.Horizontal)
        figs.setObjectName('reflPatchFigures')
        # Short labels only: the owner's rule, "No long sentence titles anywhere on a figure"; how to use each
        # figure is its tooltip, what it shows its annotations.
        c1, self.figP, self.canP = figure_card('Patched curve', height=380)
        c2, self.figC, self.canC = figure_card('Join close-up', height=380)
        self.canP.setToolTip('Click a join\'s band, or its number, to go to that join.')
        self.canC.setToolTip('Click a point to leave it out of the joint fit, or to put it back.')
        figs.addWidget(c1)
        figs.addWidget(c2)
        figs.setChildrenCollapsible(False)
        self.tabs.addTab(figs, 'Figures')
        self.joinTree = QTreeWidget()
        self.joinTree.setObjectName('reflJoinTree')
        self.joinTree.setHeaderLabels(['in', 'scan', 'Qz', 'R (b × scale)', 'σ (b × scale)', 'residual (σ)',
                                       'in the fit'])
        hd = self.joinTree.headerItem()
        for c in (3, 4):
            hd.setToolTip(c, 'On scan a\'s scale: scan b × the scale on it, as the close-up draws it; the value as '
                             'measured is in the cell\'s tooltip')
        hd.setToolTip(6, '✓ the joint fit used it; "%s" unticked, not yet applied; %s taken out by an applied drop'
                      % (PENDING_OUT, APPLIED_OUT))
        self.joinTree.setRootIsDecorated(True)
        self.joinTree.setUniformRowHeights(True)
        addendumtip.tip(self.joinTree, 'Every join with its overlap\'s points: the join on show highlighted, a join '
                                       'turns green once accepted; untick a point to leave it out.',
                        'exp.ref.join-table')
        self.tabs.addTab(self.joinTree, 'Numbers')
        self.tabs.setTabToolTip(0, 'The patched curve and the join on show, large; click a band or a point')
        self.tabs.setTabToolTip(1, 'Every point of every join in one table, with the join on show\'s in/out ticks')
        rv.addWidget(self.tabs, 1)
        self.scaleBox = QGroupBox('')
        self.scaleBox.setObjectName('reflJoinScaleBox')
        sv = QVBoxLayout(self.scaleBox)
        sv.setContentsMargins(6, 2, 6, 2)
        self.scaleGroup = QButtonGroup(self)
        self.choices = {}
        from .atlas import SCALE_TIPS
        for key in ('default', 'fit', 'known'):
            rb = QRadioButton('')
            rb.setObjectName('reflJoinFactor_%s' % key)
            rb.setToolTip(SCALE_TIPS[key])
            self.scaleGroup.addButton(rb)
            self.choices[key] = rb
            sv.addWidget(rb)
        rv.addWidget(self.scaleBox)
        row = QHBoxLayout()
        self.backButton = QPushButton('◀ Back')
        self.backButton.setObjectName('reflJoinBackPushButton')
        self.backButton.setToolTip('The join before; changes not applied here are applied first')
        self.discardButton = QPushButton('Discard')
        self.discardButton.setObjectName('reflJoinCancelPushButton')
        self.discardButton.setToolTip('Put back the ticks and the scale choice not yet applied at this join')
        self.restoreButton = QPushButton('Restore this join\'s drops')
        self.restoreButton.setObjectName('reflJoinRestorePushButton')
        self.restoreButton.setToolTip('Reduce again without the drops made at this join (the points come back)')
        self.applyButton = QPushButton('Apply')
        self.applyButton.setObjectName('reflJoinApplyPushButton')
        self.applyButton.setToolTip('Reduce again with the points unticked left out and the scale chosen, and accept '
                                    'this join')
        self.nextButton = QPushButton('Next ▶')
        self.nextButton.setObjectName('reflJoinNextPushButton')
        self.nextButton.setToolTip('Accept this join and go to the next; changes not applied here are applied first')
        for b in (self.backButton, self.discardButton, self.restoreButton):
            row.addWidget(b)
        row.addStretch(1)
        for b in (self.applyButton, self.nextButton):
            row.addWidget(b)
        rv.addLayout(row)
        self.provenanceLabel = self._provenance_label('reflPatchProvenanceLabel')
        rv.addWidget(self.provenanceLabel)
        h.addWidget(right, 1)
        self.backButton.clicked.connect(lambda: self.go(self.index - 1))
        self.nextButton.clicked.connect(self.next_join)
        self.discardButton.clicked.connect(lambda: self.load(self.index))
        self.applyButton.clicked.connect(self.apply)
        self.restoreButton.clicked.connect(self.restore)
        self.canC.mpl_connect('button_press_event', self.closeup_clicked)
        self.canP.mpl_connect('button_press_event', self.curve_clicked)
        self.canP.setToolTip('Click a join\'s band, or its number over the plot, to go to that join')
        self.canC.setToolTip('Click a point of the overlap to leave it out (it stays as a ghost) or to put it back')
        self.joinTree.itemChanged.connect(self.tick_changed)
        self.joinTree.itemClicked.connect(self.item_clicked)
        self.scaleGroup.buttonClicked.connect(lambda *_a: self._enable(True))
        model.seriesChanged.connect(self.new_series)
        model.joinRequested.connect(self.open_join)
        self._follow(model)
        self.show_result()

    def _patch_widgets(self):
        """The patch method and the between-scan tick, for the strip."""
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
        self.betweenCheck = QCheckBox('between-scan step error (joint fit)')
        self.betweenCheck.setObjectName('reflBetweenScansCheckBox')
        self.betweenCheck.setChecked(bool(st['between_scans']))
        addendumtip.tip(self.betweenCheck, 'An extra step error at each join for what changes between the two scans.',
                        'prefs.patch-between-scans')
        self.methodCombo.currentIndexChanged.connect(self.settings_changed)
        self.betweenCheck.toggled.connect(self.settings_changed)

    def read_settings(self):
        st = self.model.settings
        st['method'] = self.methodCombo.currentData()
        st['between_scans'] = self.betweenCheck.isChecked()

    # ---- the joins, one at a time
    def joins(self):
        a = self.model.atlas
        return [] if a is None or isinstance(a, Exception) else a.joins

    def new_series(self):
        self.accepted.clear()
        self.index, self.pending = 0, None
        for w in (self.methodCombo, self.betweenCheck):   # a file opened takes them from Preferences (reset_file)
            w.blockSignals(True)
        self.methodCombo.setCurrentIndex(max(0, self.methodCombo.findData(self.model.settings.get('method'))))
        self.betweenCheck.setChecked(bool(self.model.settings.get('between_scans')))
        for w in (self.methodCombo, self.betweenCheck):
            w.blockSignals(False)

    def show_result(self, *_a):
        self.show_provenance()
        self.resultBox.refresh()
        self.refresh_joins()

    def refresh_joins(self):
        """After the model changed: while a reduction runs, wait; a new atlas, the list made again and the join waited
        for (or the one on show) opened from it; the same atlas, the list and its ticks stay."""
        if self.model.running:
            self.steps.setText('Reducing…')
            self._enable(False)
            return
        a = self.model.atlas
        if not self.joins():
            self._clear('No result yet: choose a series' if self.model.result is None else
                        'One scan: no join' if a is not None and not isinstance(a, Exception) else
                        'The atlas could not be made: %s' % a)
            return
        if a is self.shownAtlas:
            self._enable(True)
            return
        k, self.pending = (self.pending if self.pending is not None else self.index), None
        self.load(k)

    def load(self, k):
        """Open join ``k`` (clamped): the list made again with it highlighted and its points ticked in, its scale
        choices, the two figures, the steps line and the buttons."""
        joins = self.joins()
        if not joins:
            self._clear('No joins yet')
            return
        from . import atlas as A
        k = max(0, min(int(k), len(joins) - 1))
        self.index = k
        self.shownAtlas = self.model.atlas
        J = joins[k]
        self.rows = A.join_rows(J)
        self.fill_tree()
        options, self.known = A.scale_options(self.model.atlas, J)
        self.scaleBox.setTitle('Scale on S# %s' % J.scan_b)
        self.scaleBox.setToolTip('The scale on scan b, all joins up to this one; it multiplies scan b.')
        for key, text, enabled in options:
            self.choices[key].setText(text)
            self.choices[key].setEnabled(enabled)
        self.choices['default'].setChecked(True)
        self.steps.setText(' · '.join(('<b>%d</b>' if i == k else '%d') % (i + 1) +
                                      (' ✓' if i in self.accepted else '') for i in range(len(joins))))
        self.draw_patched()
        self.draw_closeup()
        self._enable(True)

    def _join_text(self, i, J):
        """A join row's words: its scans, its overlap, its own factor (this join alone, from the join checks), the
        step against the foils, the flags, and whether it was accepted."""
        cs = self.model.checks
        bits = ['Join %d · S# %s → S# %s · Qz %.3f–%.3f' % (i + 1, J.scan_a, J.scan_b, J.q_lo, J.q_hi)]
        if i < len(cs):
            c = cs[i]
            bits.append('factor (this join) %.4f ± %.2f %%' % (math.exp(c.delta), 100 * c.err))
            if c.step is not None:
                bits.append('vs foils %+.1f %% (z %+.1f)' % (100 * c.step, c.z))
            bits.append('; '.join(c.flags) or 'ok')
        if i in self.accepted:
            bits.append('✓ accepted')
        return ' · '.join(bits)

    def fill_tree(self):
        from . import atlas as A
        t = self.joinTree
        t.blockSignals(True)
        t.clear()
        bold = QFont()
        bold.setBold(True)
        for i, J in enumerate(self.joins()):
            top = QTreeWidgetItem([self._join_text(i, J)])
            top.setToolTip(0, top.text(0))
            top.setData(0, CELL_JOIN, i)
            t.addTopLevelItem(top)
            top.setFirstColumnSpanned(True)
            on = i == self.index
            colour = JOIN_ON_SHOW if on else (JOIN_ACCEPTED if i in self.accepted else None)
            if on:
                top.setFont(0, bold)
            if colour:
                top.setBackground(0, QBrush(QColor(colour)))
            rows = self.rows if on else A.join_rows(J)
            f = A.join_scale(J)
            gone = A.applied_out(self.model.result, self.model.atlas, J) if self.model.atlas is not None else []
            entries = sorted([(r[2], 0, r) for r in rows] + [(g[3], 1, g) for g in gone], key=lambda e: e[:2])
            for _q, is_gone, row in entries:
                if is_gone:
                    side, n, p, q, r, s = row
                    cells = ['', 'S# %s' % n + (' (so far)' if side == 'a' else ''), '%.5f' % q, '%.4g' % r,
                             '%.2g' % s, '', APPLIED_OUT]
                    it = QTreeWidgetItem(cells)
                    it.setData(0, CELL_JOIN, i)
                    it.setData(1, CELL_JOIN, ('gone', n, p))
                    it.setToolTip(0, 'Taken out by an applied drop at this join; Restore this join\'s drops brings it '
                                     'back')
                    it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                    it.setCheckState(0, Qt.Unchecked)
                else:
                    side, k, q, r, s, res, used = row
                    scale = f if side == 'b' else 1.0
                    cells = ['', 'S# %s' % (J.scan_a if side == 'a' else J.scan_b) + (' (so far)' if side == 'a'
                                                                                       else ''),
                             '%.5f' % q, '%.4g' % (r * scale), '%.2g' % (s * scale), res, '✓' if used else '']
                    it = QTreeWidgetItem(cells)
                    it.setData(0, CELL_JOIN, i)
                    it.setData(1, CELL_JOIN, (side, k))
                    it.setData(6, CELL_JOIN, cells[6])
                    if side == 'b':
                        it.setToolTip(3, 'S# %s as measured: %.4g ± %.2g (× %.4g here)' % (J.scan_b, r, s, f))
                    flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable
                    if on:
                        flags |= Qt.ItemIsUserCheckable
                        it.setToolTip(0, A.row_effect(J, side, k))
                    it.setFlags(flags)
                    it.setCheckState(0, Qt.Checked)
                if colour:
                    for c in range(len(cells)):
                        it.setBackground(c, QBrush(QColor(colour)))
                top.addChild(it)
            top.setExpanded(True)                          # every point of every join (the owner: "every single point")
        for c in range(1, t.columnCount()):
            t.resizeColumnToContents(c)
        t.blockSignals(False)
        current = t.topLevelItem(self.index)
        if current is not None:                            # the joins before stay in view while they fit
            t.scrollToTop()
            t.scrollToItem(current, QAbstractItemView.EnsureVisible)

    def out(self):
        """The join on show's points unticked: (side, k)."""
        top = self.joinTree.topLevelItem(self.index)
        if top is None:
            return set()
        return {top.child(r).data(1, CELL_JOIN) for r in range(top.childCount())
                if top.child(r).checkState(0) != Qt.Checked and top.child(r).data(1, CELL_JOIN)[0] != 'gone'}

    def gone(self):
        """The points an applied drop at the join on show took out (expgui.atlas.applied_out)."""
        from . import atlas as A
        joins = self.joins()
        if not joins or self.model.atlas is None:
            return []
        return A.applied_out(self.model.result, self.model.atlas, joins[self.index])

    def dropped(self):
        from . import atlas as A
        joins = self.joins()
        return A.drops_of(joins[self.index], self.rows, self.out()) if joins else []

    def factor_choice(self):
        J = self.joins()[self.index] if self.joins() else None
        if J is None:
            return None
        if self.choices['fit'].isChecked() and J.fitted:
            return tuple(float(x) for x in J.fitted)
        if self.choices['known'].isChecked() and self.known:
            return tuple(float(x) for x in self.known)
        return None

    def changed(self):
        """Whether a point of the join on show is unticked or another scale is chosen."""
        return bool(self.dropped()) or self.factor_choice() is not None

    def current_drops(self):
        joins = self.joins()
        st = self.model.settings or {}
        return bool(joins) and bool((st.get('drops') or {}).get(joins[self.index].join))

    def tick_changed(self, item, column):
        if column == 0 and item.parent() is not None and item.data(0, CELL_JOIN) == self.index:
            if item.data(1, CELL_JOIN)[0] != 'gone':       # "in the fit" says a tick off waits for Apply
                self.joinTree.blockSignals(True)
                item.setText(6, item.data(6, CELL_JOIN) if item.checkState(0) == Qt.Checked else PENDING_OUT)
                self.joinTree.blockSignals(False)
            self.draw_closeup()
            self._enable(True)

    def point_item(self, key):
        """The list's row of the join on show's point ``key`` (side, k), or None."""
        top = self.joinTree.topLevelItem(self.index)
        if top is None:
            return None
        return next((top.child(r) for r in range(top.childCount()) if top.child(r).data(1, CELL_JOIN) == key), None)

    def closeup_clicked(self, event):
        """A click on the join's close-up (the owner, 2026-12-23: "Make the point keep/drop a mouse driven interface
        on the join plot, with ghost points for those excluded"): the point of the overlap nearest the click, within
        ``PICK_PX``, of either scan, is left out or put back; its tick in the list follows, and the list redraws the
        plot (``tick_changed``)."""
        from . import atlas as A
        joins, axes = self.joins(), self.figC.axes
        if not joins or not axes or event.inaxes is not axes[0] or event.x is None or not self.rows:
            return
        J = joins[self.index]
        f = A.join_scale(J)
        ax = axes[0]
        reach = PICK_PX * max(1.0, self.canC.devicePixelRatioF())
        hits = []
        for side, k, q, r, *_rest in self.rows:
            y = r * (f if side == 'b' else 1.0)
            if not (y > 0):
                continue
            px, py = ax.transData.transform((q, y))
            dist = math.hypot(px - event.x, py - event.y)
            if dist <= reach:
                hits.append((dist, side, k))
        if not hits:
            return
        # the overlap's points of the two scans often sit on each other (the same Qz, the scale matched): within
        # TIE_PX of the nearest, the new scan's point (b) is the one taken, as it is the one usually left out
        d0 = min(h[0] for h in hits)
        tied = [h for h in hits if h[0] <= d0 + TIE_PX]
        _d, side, k = min(tied, key=lambda h: (h[1] != 'b', h[0]))
        item = self.point_item((side, k))
        if item is not None:
            item.setCheckState(0, Qt.Unchecked if item.checkState(0) == Qt.Checked else Qt.Checked)
            self.joinTree.scrollToItem(item)               # the list shows the row the plot changed

    def item_clicked(self, item, _column):
        j = item.data(0, CELL_JOIN)
        if j is not None and j != self.index:
            self.go(j)

    def open_join(self, j):
        """A click on join ``j`` in Reduce & fit's atlas (``joinRequested``): that join on show here."""
        self.go(j)

    def go(self, k):
        """To join ``k``: with changes not applied at this join, apply them and open ``k`` once reduced. The join on
        show is no move; while an Apply is being reduced, a move only changes the join to open when it lands."""
        n = len(self.joins())
        if not n or not (0 <= k < n) or (k == self.index and self.shownAtlas is not None):
            return
        if self.pending is not None:
            self.pending = k
            return
        if self.changed():
            self.pending = k
            self._apply()
        else:
            self.load(k)

    def next_join(self):
        """Accept the join on show (applying its changes first, if any) and go to the next."""
        self.accepted.add(self.index)
        if self.index + 1 < len(self.joins()):
            self.go(self.index + 1)
        elif self.changed():
            self.pending = self.index
            self._apply()
        else:
            self.load(self.index)

    def apply(self):
        self.accepted.add(self.index)
        self.pending = self.index
        if self.changed():
            self._apply()
        else:
            self.pending = None
            self.load(self.index)

    def restore(self):
        joins = self.joins()
        if not joins:
            return
        self.pending = self.index
        self.accepted.discard(self.index)
        self._enable(False)
        apply_join(self.model, joins[self.index].join, None, None, True)

    def _apply(self):
        J = self.joins()[self.index]
        drops, factor = self.dropped(), self.factor_choice()
        self._enable(False)
        apply_join(self.model, J.join, drops or None, factor, False)

    def _enable(self, on):
        n = len(self.joins())
        busy = self.model.running
        on = bool(on) and not busy and n > 0
        self.backButton.setEnabled(on and self.index > 0)
        self.nextButton.setEnabled(on)
        self.discardButton.setEnabled(on)
        self.restoreButton.setEnabled(on and self.current_drops())
        self.applyButton.setEnabled(on)

    def _clear(self, text):
        self.joinTree.clear()
        self.shownAtlas = None
        self.rows = []
        self.steps.setText(text)
        self.scaleBox.setTitle('')
        for rb in self.choices.values():
            rb.setText('')
            rb.setEnabled(False)
        self.draw_patched()
        self.draw_closeup()
        self._enable(False)

    # ---- the figures
    def band_label(self, k, J):
        """The words on the patched curve at the join on show: its scans, the scale on scan b, its own factor."""
        from . import atlas as A
        f = J.fitted or J.factor
        lines = ['join %d: S# %s → S# %s' % (k + 1, J.scan_a, J.scan_b)]
        if f:
            lines.append('scale on S# %s: %s' % (J.scan_b, scale_text(f)))
        cs = self.model.checks
        if k < len(cs):
            lines.append('factor (this join) %.4f ± %.2f %%' % (math.exp(cs[k].delta), 100 * cs[k].err))
        if k in self.accepted:
            lines.append('✓ accepted')
        return '\n'.join(lines)

    def closeup_info(self, J):
        """The close-up's box: the join and its overlap, its own factor, then what the heading said before it went
        (``expgui.atlas.join_notes``: the scale on scan b, the joint fit, damage, flags, the foils' step), and what is
        left out."""
        from . import atlas as A
        lines = ['join %d of %d: S# %s → S# %s, overlap Qz %.4f–%.4f' % (
            self.index + 1, len(self.joins()), J.scan_a, J.scan_b, J.q_lo, J.q_hi)]
        cs, k = self.model.checks, self.index
        if k < len(cs):
            lines.append('factor (this join) %.4f ± %.2f %%' % (math.exp(cs[k].delta), 100 * cs[k].err))
        lines += A.join_notes(J)
        n_out, n_gone = len(self.out()), len(self.gone())
        if n_out or n_gone:
            lines.append('left out: %d waiting for Apply, %d applied' % (n_out, n_gone))
        return lines

    def draw_patched(self):
        """The patched curve with the joins worked into it (``expgui.atlas.draw_patched``)."""
        from . import atlas as A
        fig = self.figP
        r, joins = self.model.result, self.joins()
        if r is None:
            fig.clf()
            message_on(fig.add_subplot(111), 'Reducing…' if self.model.running else
                       'Choose a series: it is reduced at once')
            self.canP.draw_idle()
            return
        labels = [self.band_label(k, J) for k, J in enumerate(joins)]
        A.draw_patched(fig, self.shownAtlas if self.shownAtlas is not None else self.model.atlas,
                       np.asarray(r.ref, float), self.index, self.accepted, labels)
        self.canP.draw_idle()

    def curve_clicked(self, event):
        """A click on the patched curve: on a join's band, or its number over the plot, that join on show."""
        from . import atlas as A
        axes = self.figP.axes
        if not axes or event.x is None or not self.joins():
            return
        x, _y = axes[0].transData.inverted().transform((event.x, event.y))
        k = A.band_of(self.joins(), x)
        if k is not None:
            self.go(k)

    def draw_closeup(self):
        from . import atlas as A
        joins = self.joins()
        if not joins or self.shownAtlas is None:
            self.figC.clf()
            message_on(self.figC.add_subplot(111), 'No join on show')
        else:
            J = joins[self.index]
            A.draw_join(self.figC, self.model.atlas, J, self.out(), self.gone(), self.closeup_info(J))
        self.canC.draw_idle()


class ReducePage(base.ExportsOnShow, _ReflPage):
    """Reflectivity › Reduce & fit: the ROI, the corrections and the atlas (the joins are Patching's, #882). The
    settings sit in a slim strip above the atlas, as Patching's do (the owner, 2026-12-25, m882rf: "Strip above"):
    no left column, so the atlas takes the width. File › Export… writes its result on show (``export_to``: the
    model's ``export``, ``<stem>_ref.txt``, ``_rrf.txt`` and the covariance sidecars, as the page's Export… wrote them
    before it moved there, #795)."""

    EXPORT_WHAT = 'R, R/RF and the covariance'

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('reflReducePage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        right = QWidget()
        g = QVBoxLayout(right)
        g.setContentsMargins(0, 0, 0, 0)
        # the settings in a slim strip above the atlas (the owner, 2026-12-25, m882rf: "Strip above"), as Patching's
        # (m882v a1); no page title, as Patching has none: the tab names the page
        self.strip = QFrame()
        self.strip.setObjectName('reflReduceStrip')
        self.strip.setFrameShape(QFrame.StyledPanel)
        sv = QVBoxLayout(self.strip)
        sv.setContentsMargins(6, 3, 6, 3)
        row = QHBoxLayout()
        sv.addLayout(row)
        head = QLabel('<b>ROI</b>')
        head.setToolTip('Configure the reduction and see it made at once; Experiment.reflectivity, the code of the '
                        'reader\'s Ref Patch and of scripts')
        row.addWidget(head)
        self._settings_box(row)
        model.settingsChanged.connect(self.follow_errors)    # the Errors pane sets the same setting
        self.resultBox = ResultBox(model, '', strip=True)
        for k in ('autoCheck', 'reduceButton', 'saveButton', 'status', 'dropEffect'):
            setattr(self, k, getattr(self.resultBox, k))
        row.addSpacing(12)               # a wider gap between the strip's groups, none at a line's start (flowrow)
        row.addWidget(self.resultBox)
        sv.addWidget(self.status)
        sv.addWidget(self.dropEffect)
        g.addWidget(self.strip)
        import flowrow                   # the strip wraps on a narrow window, so the Data dock can stay wide
        flowrow.wrap_row(row, 'reflReduceStripRow')
        from expgui.atlas import AtlasWidget
        self.atlasWidget = AtlasWidget(self, model)            # #449: in place of the R and R/RF cards
        self.figR, self.canR = self.atlasWidget.fig, self.atlasWidget.canvas
        self.atlasWidget.joinRequested.connect(self.model.joinRequested.emit)   # Patching opens it (#882)
        g.addWidget(self.atlasWidget, 1)
        self.provenanceLabel = self._provenance_label('reflProvenanceLabel')
        g.addWidget(self.provenanceLabel)
        h.addWidget(right, 1)
        self._follow(model)
        self.show_result()

    # ---- the strip
    def _settings_box(self, row):
        """The ROI and the corrections into the strip's ``row``, each after its short label (m882rf); each tooltip
        starts with the name the old form gave it."""
        st = self.model.settings

        def add(text, w):
            if text:
                row.addWidget(QLabel(text))
            row.addWidget(w)
        self.slitEdit = QLineEdit(st['slit'])
        self.slitEdit.setObjectName('reflSlitLineEdit')
        addendumtip.tip(self.slitEdit, 'Slit (H,V) px: the ROI box in pixels ("H,V"), as the Reflectivity tab\'s '
                                       'Slit(H,V).', 'exp.ref.slit')
        add('Slit px', self.slitEdit)
        self.bgSpin = QDoubleSpinBox()
        self.bgSpin.setObjectName('reflBgOffsetSpinBox')
        self.bgSpin.setRange(0.0, 5.0)
        self.bgSpin.setDecimals(3)
        self.bgSpin.setSingleStep(0.05)
        self.bgSpin.setValue(float(st['bg_offset']))
        self.bgSpin.setSuffix(' °')
        self.bgSpin.setToolTip('Background offset: how far the background boxes sit from the signal box, in degrees '
                               '(the Reflectivity tab\'s BG offset)')
        add('BG offset', self.bgSpin)
        self.dirCombo = QComboBox()
        self.dirCombo.setObjectName('reflDirectionComboBox')
        self.dirCombo.addItems(['H', 'V'])
        self.dirCombo.setCurrentText(st['direction'])
        self.dirCombo.setToolTip('Background direction: where the background boxes are, H beside the signal box (left '
                                 'and right), V above and below')
        add('BG dir', self.dirCombo)
        self.qcSpin = QDoubleSpinBox()
        self.qcSpin.setObjectName('reflQcSpinBox')
        self.qcSpin.setRange(0.0, 0.2)
        self.qcSpin.setDecimals(4)
        self.qcSpin.setSingleStep(0.0005)
        self.qcSpin.setValue(float(st['qc']))
        self.qcSpin.setSuffix(' 1/Å')
        self.qcSpin.setToolTip('The critical edge used for R/RF (water: 0.0217 1/Å)')
        add('Qc', self.qcSpin)
        self.qoffSpin = QDoubleSpinBox()
        self.qoffSpin.setObjectName('reflQoffSpinBox')
        self.qoffSpin.setRange(-0.01, 0.01)
        self.qoffSpin.setDecimals(5)
        self.qoffSpin.setSingleStep(0.0001)
        self.qoffSpin.setValue(float(st['qoff']))
        self.qoffSpin.setSuffix(' 1/Å')
        self.qoffSpin.setToolTip('A Qz offset added before R/RF (the Reflectivity tab\'s Qoff)')
        add('Qoff', self.qoffSpin)
        self._qoff_box(row)
        row.addSpacing(12)
        self.normCheck = QCheckBox('÷ by')
        self.normCheck.setObjectName('reflNormCheckBox')
        self.normCheck.setToolTip('Normalise: divide R by a normalisation factor (the Reflectivity tab\'s "Divide '
                                  'by")')
        self.normSpin = QDoubleSpinBox()
        self.normSpin.setObjectName('reflNormSpinBox')
        self.normSpin.setRange(1e-6, 1e9)
        self.normSpin.setDecimals(6)
        self.normSpin.setValue(1.0)
        self.normSpin.setEnabled(False)
        self.normSpin.setToolTip('Normalise: the factor R is divided by when "÷ by" is ticked')
        add('', self.normCheck)
        add('', self.normSpin)
        self.errCombo = QComboBox()
        self.errCombo.setObjectName('reflErrorsComboBox')
        for key, text in ERRORS:
            self.errCombo.addItem(text, key)
        addendumtip.tip(self.errCombo, 'The error model: the default budget, the plain budget or the legacy files\' '
                                       'errors.', 'main.error-model')
        add('Errors', self.errCombo)
        self.lowCheck = QCheckBox('low-Qz slit')
        self.lowCheck.setObjectName('reflLowQzCheckBox')
        self.lowCheck.setToolTip('low-Qz slit (height 5 at 0.02 < Qz < 0.03), as the Pilatus tab\'s correction; '
                                 'always on for each scan\'s first frame, as coded (PHYSICS_ISSUES P18)')
        add('', self.lowCheck)
        self.badCheck = QCheckBox('ROI bad pixels ×%d' % ROI_BAD_PIXEL_FACTOR)
        self.badCheck.setObjectName('reflRoiBadPixelCheckBox')
        self.badCheck.setToolTip('ROI bad-pixel pass (factor %d) over the three ROI boxes before the sums; off by '
                                 'default (the owner, 2026-12-02, #395; C62)' % ROI_BAD_PIXEL_FACTOR)
        add('', self.badCheck)
        for w in (self.slitEdit,):
            w.editingFinished.connect(self.settings_changed)
        for w in (self.bgSpin, self.qcSpin, self.qoffSpin, self.normSpin):
            w.valueChanged.connect(self.settings_changed)
        for w in (self.dirCombo, self.errCombo):
            w.currentIndexChanged.connect(self.settings_changed)
        for w in (self.normCheck, self.lowCheck, self.badCheck):
            w.toggled.connect(self.settings_changed)
        self.normCheck.toggled.connect(self.normSpin.setEnabled)

    def _qoff_box(self, row):
        """#864, carried over from the old GUI's Reflectivity tab: how Qoff is set by itself (the way, the old GUI's
        preference, so the two windows agree), the Qz resolution sigma_Q fitted with it at the edge and its median
        over the run, and 'R_F with resolution' (off by default)."""
        from lss_core import preferences, qoff_auto as QA
        p = preferences.load()
        self.qoffModeCombo = QComboBox()
        self.qoffModeCombo.setObjectName('reflQoffModeComboBox')
        for key, text in QA.MODES:
            self.qoffModeCombo.addItem(text, key)
        self.qoffModeCombo.setCurrentIndex(max(self.qoffModeCombo.findData(QA.mode_of(p.get('ref_qoff_method'))), 0))
        addendumtip.tip(self.qoffModeCombo, 'How Qoff is set by itself after each reduction, or Manual.',
                        'ref.qoff-mode')
        row.addWidget(self.qoffModeCombo)
        self.sigmaQLabel = QLabel('σQ –')
        self.sigmaQLabel.setObjectName('reflSigmaQLabel')
        addendumtip.tip(self.sigmaQLabel, 'The Qz resolution (Gaussian sigma, 1/Å) fitted with Qoff at this edge, '
                                          'then its median over the run\'s edges.', 'ref.sigma-q')
        row.addWidget(self.sigmaQLabel)
        self.rrfResCheck = QCheckBox('R_F with resolution')
        self.rrfResCheck.setObjectName('reflRrfResolutionCheckBox')
        self.rrfResCheck.setChecked(bool(p.get('rrf_resolution', False)))
        addendumtip.tip(self.rrfResCheck, 'Divide R/R_F by R_F smeared by the fitted Qz resolution.',
                        'ref.rrf-resolution')
        row.addWidget(self.rrfResCheck)
        self.qoffModeCombo.currentIndexChanged.connect(self.qoff_mode_chosen)
        self.rrfResCheck.toggled.connect(self.rrf_resolution_toggled)
        self.model.settingsChanged.connect(self.follow_qoff)
        self.model.reduced.connect(self.follow_qoff)
        self.model.runResChanged.connect(self.show_sigma_q)

    def qoff_mode_chosen(self, _i=None):
        """A way picked: kept as the preference (the old GUI's too), and Qoff set at once by it over a typed one
        (Manual: nothing is set)."""
        from .prefs import keep
        mode = self.qoffModeCombo.currentData()
        keep(self.window(), 'ref_qoff_method', mode)
        self.model.qoff_force = mode != 'manual'
        if self.model.scans:
            self.model.reduce()

    def rrf_resolution_toggled(self, on):
        """'R_F with resolution' ticked or not: kept as the preference (the old GUI's too), and R/R_F made again."""
        from .prefs import keep
        keep(self.window(), 'rrf_resolution', bool(on))
        if self.model.scans:
            self.model.reduce()

    def follow_qoff(self):
        """The Qoff box, the way and the tick follow the settings (a Qoff set by itself; the old GUI's preferences),
        quietly; then the sigma_Q label."""
        from lss_core import qoff_auto as QA
        st = self.model.settings
        for w, set_ in ((self.qoffSpin, lambda: self.qoffSpin.setValue(float(st['qoff']))),
                        (self.qoffModeCombo, lambda: self.qoffModeCombo.setCurrentIndex(max(
                            self.qoffModeCombo.findData(QA.mode_of(st.get('qoff_mode'))), 0))),
                        (self.rrfResCheck, lambda: self.rrfResCheck.setChecked(bool(st.get('rrf_resolution'))))):
            w.blockSignals(True)
            set_()
            w.blockSignals(False)
        self.show_sigma_q()

    def show_sigma_q(self):
        """'σQ x · run y 1/Å': the curve's own sigma_Q (a dash where none was read: Messages says why), then the
        run's median at the curve's energy ('…' while it is worked out, a dash where no edge read a width there)."""
        from lss_core import qoff_auto as QA
        m = self.model
        fit = getattr(m.auto, 'fit', None)
        parts = ['σQ %.2e' % fit.sigma_q if QA.usable(fit) else 'σQ –']
        run = m.run_res_now()
        if run is not None:
            med = run.at(m.run_energy())
            parts.append('run %.2e' % med.sigma_q if med is not None else 'run –')
        elif m.run_task is not None:
            parts.append('run …')
        shown = [i for i, t in enumerate(parts) if t[-1].isdigit()]
        if shown:                                     # the unit once, after the last number shown
            parts[shown[-1]] += ' 1/Å'
        self.sigmaQLabel.setText(' · '.join(parts))

    def follow_errors(self):
        """The Errors combo follows the setting when the Errors pane changed it."""
        i = self.errCombo.findData(own_terms(self.model.settings.get('errors'))[0])
        if i >= 0 and i != self.errCombo.currentIndex():
            self.errCombo.blockSignals(True)
            self.errCombo.setCurrentIndex(i)
            self.errCombo.blockSignals(False)

    def read_settings(self):
        st = self.model.settings
        st['slit'] = self.slitEdit.text().strip()
        st['bg_offset'] = self.bgSpin.value()
        st['direction'] = self.dirCombo.currentText()
        st['qc'] = self.qcSpin.value()
        st['qoff'] = self.qoffSpin.value()
        st['norm'] = self.normSpin.value() if self.normCheck.isChecked() else None
        if self.errCombo.currentData() != own_terms(st.get('errors'))[0]:   # a custom budget stays one (Errors pane)
            st['errors'] = self.errCombo.currentData()
        st['low_qz_slit'] = self.lowCheck.isChecked()
        st['roi_bad_pixel'] = self.badCheck.isChecked()

    def changed(self, *_a):                                # the name the page's callers used before #882
        self.settings_changed()

    # ---- the figures
    def show_result(self, *_a):
        self.show_provenance()
        self.resultBox.refresh()
        self.draw_curves()

    def draw_curves(self):
        """The atlas (#449) of the result on show, or why there is none."""
        m, r = self.model, self.model.result
        w = self.atlasWidget
        from expgui.atlas import NO_FRAME_FAILED, NO_POINT
        if r is None:
            failed = m.error is not None and not m.running
            w.show_message('Reducing…' if m.running else ('No result: %s' % m.error if m.error else
                                                          'Choose a series: it is reduced at once'),
                           NO_FRAME_FAILED if failed else NO_POINT)
            return
        if isinstance(m.atlas, Exception) or m.atlas is None:
            w.show_message('The atlas could not be made: %s' % m.atlas, NO_FRAME_FAILED)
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
        addendumtip.tip(self.panel, 'The frame in counts per Monc, the absorbers in, with the boxes Ref Patch sums; '
                                    'the wheel zooms and a drag pans.', 'exp.ref.raw-frame')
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
        c2, self.figN, self.canN = figure_card('ROI and background', tip=COUNTS_TIP % 'the rows\' units')
        self.countsCard = c2                 # its tooltip names the rows' units once a result is drawn (#961)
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
        Read again after the PILATUS3 reading changes (the Pilatus tab's flat field, or the old GUI's preference
        "as camserver stored", ``images.FLAT_FIELD_EXACT``, which its default follows) or its bad-pixel pass (#933):
        the values, their errors and the pixels' tiers depend on them, read as the reduction reads them."""
        from lss_core import images
        p = _divide.pre(self.model.settings.get('divide'))
        exact = bool(images.FLAT_FIELD_EXACT) if p.exact_flat_field is None else p.exact_flat_field
        key = (self.model.exp, tuple(self.model.scans), exact, p.bad_pixel_iterations, p.bad_pixel_factor)
        if self._frames_for is None or self._frames_for[0] is not key[0] or self._frames_for[1:] != key[1:]:
            self._frames, self._frames_for = {}, key           # another series, SPEC file or reading: nothing kept
        if self.det is None:
            from TwoDDetector import TwoDDetector
            self.det = TwoDDetector('Pilatus')
        self.det.exact_flat_field = p.exact_flat_field
        hit = self._frames.get(f.path)
        if hit is None:
            if self.det.openFile(f.path, bad_pix=p.bad_pixel_iterations, bad_fac=p.bad_pixel_factor) == -1:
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
        # #961: what it is, whatever the badges say (the rows follow them; this frame is not divided by them)
        panel.set_scale(log, vmin, vmax, unit=_divide.PER_MONC if per else 'counts, absorbers in', redraw=False)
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
            self.countsCard.caption.setToolTip(COUNTS_TIP % 'the rows\' units')
            self.canN.draw_idle()
            return
        for k, n in enumerate(r.order):
            d = np.asarray(r.per_scan[n], float)
            c = SCAN_COLOURS[k % 8]
            ax.plot(d[:, 0], d[:, 3], 'o', ms=3, color=c, label='S# %s' % n)
            ax.plot(d[:, 0], 0.5 * (d[:, 5] + d[:, 6]), 'o', ms=3, mfc='none', color=c)
        ax.set_yscale('log')
        ax.set_xlabel('Qz (1/Å)')
        unit = rows_label(self.model)          # #947, #961: what the rows are in, as the result was made, both badges
        ax.set_ylabel(unit)
        self.countsCard.caption.setToolTip(COUNTS_TIP % unit)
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

class DynamicsPage(base.ExportsOnShow, QWidget):
    """Reflectivity › Dynamics & burn: a burn scan's test, with the ROI of the experiment's settings. File › Export…
    writes the burn test on show as the old GUI's burn test Export wrote it (``export_to``: ``<stem>_burn.txt`` and
    ``_burn_trends.txt``) with its provenance (#961 row 8)."""

    EXPORT_WHAT = 'the burn test (_burn.txt, _burn_trends.txt)'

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
        self.runButton.setToolTip('Each frame\'s reflected intensity, divided as the badges say, against time; the '
                                  'trend models compared by AICc, the time to a 5 % change')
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
        self.status = QLabel('')                   # what File › Export… wrote (base.ExportsOnShow; #961 row 8)
        self.status.setObjectName('reflBurnStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('Intensity against time', height=320,
                                            tip='Reflected intensity against time, every model fitted (the best '
                                                'thick), the 5 % time dotted.')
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

    # ---- File › Export… (base.ExportsOnShow; #961 row 8)
    def has_export(self):
        return self.model.burn is not None

    def export_series(self):
        return series_label([self.model.burn.scan]) if self.model.burn is not None else ''

    def export_state(self):
        """'reducing' while a burn test runs; the burn test on show is the one drawn."""
        w = getattr(self.model, '_burn_worker', None)
        return 'reducing' if w is not None and w.isRunning() else ''

    def export_made(self):
        """How the run on show was made (#961 rows 2 and 8, ``madewith.of_run``): its own recipe where it keeps one;
        not the Reduce page's recipe, error model or monitor rule."""
        from . import madewith
        return madewith.of_run('Reflectivity Dynamics', self.model.burn)

    def export_provenance(self):
        """The burn test's provenance: its frames' (Experiment.burn's reflectivity)."""
        return getattr(self.model.burn, 'provenance', None)

    def export_files(self, stem):
        """The burn test as the old GUI's burn test Export wrote it (BurnResult.save: ``<stem>_burn.txt``, the
        intensity against time, and ``<stem>_burn_trends.txt``, the trend models)."""
        b = self.model.burn
        if b is None:
            raise ValueError('press Burn test first: there is nothing to export')
        return b.save(stem, os.path.basename(str(self.model.spec or '')))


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
        import flowrow                   # the row wraps on a narrow page, so the Data dock can be wide (owner, 12-23)
        self.tab.infoLabel.setWordWrap(True)
        flowrow.wrap_row(self.tab.layout().itemAt(0).layout(), 'reflCompareControlsRow')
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
