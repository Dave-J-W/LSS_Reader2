"""The experiment layout's Fluorescence experiment, XFNTR and EXAFS, functional (#399, part 2; the owner,
2026-12-10: every experiment of the layout functional, Fluorescence second). Four pages share one model
(``FluoModel``) whose every number is an lss_core call made in its worker thread (expgui/base.py's Worker):

- an XFNTR series: ``Experiment.fluorescence``, then, once the line's range is typed, Fit lines as the main window
  runs it (lss_core.fitlines: the same decisions, the fit in a process of its own that Stop ends at once, the same
  rows, command and notices) and the per-element fits after the sum (#570);
- energy scans: ``Experiment.exafs`` (the edge's line ± 0.275 keV unless a box is typed);
- Dynamics: ``Experiment.burn_fluorescence`` (the line against time, analysed as every burn test is);
- Compare: the workbook's saved 'fluorescence' and 'exafs' items.

Results are saved once per series and settings into the workbook in the output folder (never beside the data), each
with a recipe lss_core.live remakes. Nothing is fitted or reduced here."""
import dataclasses
import glob
import os

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox, QStackedWidget,
                             QTabWidget, QVBoxLayout, QWidget)

from expgui import base
from expgui.base import ExperimentModel, Worker, figure_card, left_column, message_on, series_label

KINDS = ('xfntr', 'energy', 'burn-fluo')
MCA = 'mca'                       # a run of MCA scans no series took (mca_series): most XFNTR runs
DEFAULTS = dict(window=None, monitor='Monc', monitor_gain=True, per_photon=False, calibration=None, channels=None,
                errors=None, absfac=None, range_ev='', fit_options=None, line_options=None, poisson=True,
                recommended=False, elements=True, exafs_window=None, exafs_fit=False, absorbers='point',
                x='qz', log=True, qc=None)
DISPLAY_ONLY = ('x', 'log', 'qc')
X_KEYS = ('frame', 'qz', 'energy')
WAIT_RANGE = "Type the line's range (eV) to fit it"
STOPPING = 'Stopping…'            # "Stop fitting" pressed, the run not landed yet (M4 of part 2's final review)
RAW_SHOWN = 20                    # spectra drawn on Raw data (the window draws the fits of the first 20)


def parse_range(text):
    """(lo, hi) from 'lo:hi' as typed; ValueError with a sentence otherwise."""
    try:
        lo, hi = (float(t) for t in str(text).split(':'))
    except ValueError:
        raise ValueError('type the range as lo:hi, as 5600:7200, not %r' % str(text)) from None
    if not lo < hi:
        raise ValueError('the range\'s low end must be below its high end: %r' % str(text))
    return lo, hi


def mode_of(exp, scans):
    """'exafs' when every scan of ``scans`` is an energy scan (escan), else 'xfntr'."""
    words = [str(exp.scans[int(n)].command).split()[:1] for n in scans if int(n) in exp.scans]
    return 'exafs' if words and all(w == ['escan'] for w in words) else 'xfntr'


def fluo_kwargs(st):
    """Experiment.fluorescence's keywords from the settings (None: the core's default), as the recipe writes them."""
    from lss_core import fitlines
    kw = {k: st.get(k) for k in fitlines.RECIPE_KEYS if st.get(k) is not None}
    kw['errors'] = st.get('errors')
    kw['absfac'] = st.get('absfac')
    return kw


def _qz(p):
    try:
        return float(p['Q'][2])
    except (KeyError, IndexError, TypeError, ValueError):
        return float('nan')


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float('nan')


class FitFailed(RuntimeError):
    """Fit lines raised; the message is Fit lines' own words (fitlines.failure_text)."""


@dataclasses.dataclass
class FluoResult:
    """One series reduced (``fluo_job``)."""
    mode: str                     # 'xfntr' or 'exafs'
    scans: list
    flu: object = None            # lss_core.experiment.FluorescenceResult (rows with Fit lines' columns once fitted)
    pars: list = None             # each spectrum's header parameters
    ids: list = None              # (scan, spectrum number, 1-based) of each spectrum
    monc: list = None             # each spectrum's own #Monc (its MCA block's, Data['Monc']; NaN where none)
    beam: tuple = (None, '')      # (keV, whence): fitlines.beam_energy
    plan: object = None           # fitlines.Plan
    outcome: object = None        # fitlines.Outcome
    check: dict = None            # the Fit check's state (fitlines.check_base / check_fits)
    check_rows: dict = None       # {x key: the Fit check's rows against that x column} (fitlines.check_x)
    check_strip: bool = False
    elements: object = None       # mcaelements_store.ElementsData
    element_spectra: dict = None  # {element: [spectrum per point]} the per-element fits were made of
    element_points: list = None   # per spectrum, what the Elements page shows (fitlines.elements_point)
    meta: object = None           # the Element checks' numbers (lss_core.mcameta.element_checks)
    exafs: object = None          # lss_core.exafs.ExafsResult
    exafs_window: tuple = None    # the box it was summed over (keV)
    notices: list = dataclasses.field(default_factory=list)     # (text, level)
    waiting: str = ''             # why no fit was made ('' when it was)
    recipe: str = ''
    stopped: bool = False         # the per-element fits were stopped (ELEMENTS_STOPPED): the sum shown, not auto-saved


def fluo_job(exp, scans, st, progress=None):
    """The result of ``scans`` of ``exp`` with settings ``st``, in the model's worker thread (base.Worker: only the
    arguments are read, no Qt object touched). XFNTR: Experiment.fluorescence, then, with a range, Fit lines as the
    window runs it and the per-element fits after the sum; EXAFS: Experiment.exafs too. ``progress``: the run's
    lss_core.progress.Progress (Stop)."""
    from lss_core import exafs as exafsmod
    from lss_core import fitlines, mcameta, procjob
    from lss_core import progress as progressmod
    scans = sorted(int(n) for n in scans)
    mode = mode_of(exp, scans)
    kw = fluo_kwargs(st)
    elements = bool(st.get('elements')) and mode == 'xfntr'
    flu = exp.fluorescence(scans, elements=elements, **kw)
    sp = exp.spectra(scans, st.get('channels'))
    pars = [p for _s, _n, _d, p in sp]
    if progress is not None:
        progress.check()                         # a Stop while the spectra were read: nothing fitted
    out = FluoResult(mode=mode, scans=scans, flu=flu, pars=pars, ids=[(int(s), int(n)) for s, n, _d, _p in sp],
                     monc=[_num(d.get('Monc')) for _s, _n, d, _p in sp])
    out.beam = fitlines.beam_energy([p.get('Energy') if isinstance(p, dict) else None for p in pars],
                                    [(s, exp.scans[s].parameters.get('Wavelength')) for s, _n, _d, _p in sp])
    frames = list(range(len(flu.spectra)))
    qz = [_qz(p) for p in pars]
    if mode == 'exafs':
        ekw = dict(channels=st.get('channels'), monitor=st.get('monitor'), monitor_gain=st.get('monitor_gain'),
                   absorbers=st.get('absorbers'), errors=st.get('errors'))
        win = st.get('exafs_window')
        if win is None:
            try:
                win = exafsmod.default_box(exp, scans)
            except ValueError as e:
                out.waiting = str(e)
                return out
        out.exafs_window = tuple(float(v) for v in win)
        out.exafs = exp.exafs(scans, window=out.exafs_window, fitted=bool(st.get('exafs_fit')), **ekw)
        out.recipe = exafsmod.script_line(scans, out.exafs_window, fitted=bool(st.get('exafs_fit')), **ekw)
        out.notices += [(str(n), 'info') for n in (out.exafs.notes or [])]
        return out
    out.recipe = fitlines.fluorescence_recipe(scans, kw)
    options = st.get('fit_options') or fitlines.DEFAULT_OPTIONS
    lopt = st.get('line_options') or fitlines.line_options({})
    if not str(st.get('range_ev') or '').strip() and options.x_range is None:
        out.waiting = WAIT_RANGE
        out.check = fitlines.check_base(flu.spectra, frames, qz, [i[0] for i in out.ids], beam_kev=out.beam[0])
        return out
    # the channel-width test on the raw counts, skipped without them, as the window's mcaWidthCheck (M14)
    width = fitlines.raw_width_check([d for _s, _n, d, _p in sp], pars[0]) if pars else ('', None)
    plan = fitlines.plan([np.asarray(s, float) for s in flu.spectra], pars, options,
                         typed_range=st.get('range_ev') or '', line_opts=lopt, poisson=st.get('poisson', True),
                         beam=out.beam, recommended=bool(st.get('recommended')), width=width)
    out.plan = plan
    out.notices += plan.notices
    try:
        both = fitlines.run(plan, progress)
    except (procjob.JobFailed,) + fitlines.FAILURES as e:
        raise FitFailed(fitlines.failure_text(plan, e)) from e
    oc = fitlines.outcome(plan, both, frames, pars, scans)
    out.outcome = oc
    out.notices += oc.notices
    out.check_strip = fitlines.check_strip(oc.lines_fit, lopt.get('strip_escape', True))
    st0 = fitlines.check_base(flu.spectra, frames, qz, [i[0] for i in out.ids], beam_kev=plan.beam_kev,
                              strip=out.check_strip)
    if oc.empty:
        out.notices.append((oc.empty, 'warning'))
        out.check = st0
        return out
    flu.take_lines(both)
    flu.command = oc.command
    out.recipe = fitlines.fluorescence_recipe(scans, kw, oc.lines_fit)

    def partner(pl, half, fwhm, centre):
        try:
            return fitlines.partner_areas(plan.data, pl, half, fwhm, centre, oc.lines_fit, plan.options)
        except fitlines.FAILURES:
            return None
    out.check = fitlines.check_fits(st0, oc.each, oc.j, flu.rows, X_KEYS.index('qz'), 0.3, partner)
    if out.check.get('rows') is not None:       # each x column the page may draw against, made here (display only)
        out.check_rows = {x: fitlines.check_x(dict(rows=dict(out.check['rows'])), flu.rows, i)['rows']
                          for i, x in enumerate(X_KEYS)}
    inputs = fitlines.elements_inputs(flu) if elements else None
    if inputs is None:
        return out
    out.notices.append((fitlines.ELEMENTS_START % len(inputs[0]), 'info'))
    try:
        efit = fitlines.run_elements(inputs[0], plan.data, fitlines.elements_options(plan, inputs[1]), both, progress)
    except progressmod.Cancelled:
        out.notices.append((fitlines.ELEMENTS_STOPPED, 'info'))
        out.stopped = True
        return out
    except (procjob.JobFailed,) + fitlines.FAILURES as e:
        out.notices.append((fitlines.elements_failed_text(e), 'warning'))
        return out
    _total, d, notice = fitlines.elements_rows(efit, frames, pars)
    if notice:
        out.notices.append((notice, 'warning'))
    if d is not None:
        d.key = fitlines.elements_key(exp.specfile, scans, flu)
        out.elements, out.element_spectra = d, inputs[0]
        out.element_points = [fitlines.elements_point(d, i, {e: sp[i] for e, sp in inputs[0].items()
                                                             if sp[i] is not None}, out.check_strip)
                              for i in range(len(frames))]
        out.meta = mcameta.element_checks(d, np.asarray(flu.rows, float))
        if plan.recommended:
            out.notices.append((fitlines.ELEMENTS_RECOMMENDED, 'info'))
    return out


def mca_series(exp, routed=()):
    """The file's runs of consecutive MCA scans (a #V line or an MCA file beside the SPEC file, as
    lss_core.dynamics.classify tells them) that no routed series of Fluorescence's kinds ((label, scans, kind) of
    ``KINDS``) holds, as series of kind ``MCA``: most XFNTR runs are one getandsave_mca scan per Qz, which
    lss_core.series does not route as 'xfntr' (it may route them as another kind, which Fluorescence does not list)."""
    from lss_core import dynamics
    taken = {int(n) for _l, s, k in routed if k in KINDS for n in s}
    _gid, mca, _skipped = dynamics.classify(exp, [n for n in sorted(exp.scans) if int(n) not in taken])
    runs, cur = [], []
    for n in mca:
        if cur and n != cur[-1] + 1:
            runs.append(cur)
            cur = []
        cur.append(int(n))
    if cur:
        runs.append(cur)
    return [dict(label=series_label(r), scans=r, kind=MCA) for r in runs]


class FluoModel(ExperimentModel):
    """The Fluorescence experiment's state, shared by its four pages."""
    settingsChanged = pyqtSignal()        # a page changed the settings: the other pages' controls follow

    KINDS = KINDS
    NAME = 'fluorescence'
    DEFAULTS = DEFAULTS
    PROGRESS = True                       # Fit lines' Stop

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does, then list its runs of MCA scans no series took
        (``mca_series``) after the routed series."""
        super().open(spec, out_dir, series, exp=exp)
        self.series += mca_series(self.exp, series or [])
        self.seriesChanged.emit()

    def reset_file(self):
        """Another file: Fit lines' options as the preferences hold them now (the main window's: Fit options, line
        options, data weights, the recommender, the per-element fits), no range typed, the default EXAFS box."""
        from lss_core import fitlines, preferences
        p = preferences.load()
        self.settings.update(
            fit_options=fitlines.options_from_saved(p.get('mca_fit'), fitlines.DEFAULT_OPTIONS)[0],
            line_options=fitlines.line_options(p), poisson=fitlines.poisson(p),
            recommended=bool(p.get('mca_fit_recommended', False)), elements=bool(p.get('mca_elements', True)),
            range_ev='', exafs_window=None)

    def settings_key(self, st=None):
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items() if k not in DISPLAY_ONLY))

    def check(self, settings, scans=None):
        from expgui.base import scans_text
        missing = [n for n in (scans or []) if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (scans_text(missing), 'is' if len(missing) == 1 else 'are'))
        if str(settings.get('range_ev') or '').strip():
            parse_range(settings['range_ev'])

    def busy_text(self, scans, settings):
        what = 'Fitting the line of' if str(settings.get('range_ev') or '').strip() else 'Reducing'
        return '%s %s (%d scan%s)…' % (what, series_label(scans), len(scans), '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings, progress=None):
        return fluo_job(exp, scans, settings, progress)

    def reduce(self):
        """As the base's, and a run queued behind the one in flight is said (``busy``): after a Stop taken by another
        series being put on show, the pages read "Stopping…" until a queued run makes the run stoppable again (CI of
        PR 584: the button stayed at "Stopping…" with a run queued)."""
        queued = self.running and not self.pending
        started = super().reduce()
        if queued and self.pending:
            self.busy.emit(self.busy_text(list(self.scans), dict(self.settings)))
        return started

    def reject(self, err):
        """A failed run's exception is kept and its result goes, except after a Stop (a Cancelled): then the result
        that was on show stays, with the settings it was made with, so that "the fits and plots are as they were"
        (fitlines.STOPPED) is true (M2 of Task 5's review). Base's auto-save saves nothing after an error."""
        from lss_core import progress as progressmod
        if isinstance(err, progressmod.Cancelled):
            self.error = err
            return
        super().reject(err)

    def _reduced(self, out, *context):
        """A run that lands after a Stop is taken as stopped (a Cancelled), even one whose job had just finished: the
        page said "stopped", and the result on show stays. The one result kept after a Stop is the sum whose
        per-element fits were stopped (``FluoResult.stopped``), shown but not auto-saved (``save``)."""
        p = self.job_progress
        if p is not None and p.cancelled and not isinstance(out, Exception) and not getattr(out, 'stopped', False):
            from lss_core import progress as progressmod
            out = progressmod.Cancelled('cancelled')
        exp, spec, scans = context[:3]
        dropped = exp is not self.exp or spec != self.spec or scans != list(self.scans)
        super()._reduced(out, *context)
        if dropped and not self.running:
            self.reduced.emit()            # dropped, nothing queued: the pages say so (the button: Fit lines again)

    def stop_clicked(self):
        """"Stop fitting" pressed: the run in flight ends (``stop``) and nothing queued after it runs. Where that run
        is of another series or file than the one on show (which was queued behind it), the series on show is left
        with a Cancelled, so that its pages say "stopped" instead of nothing once the run is dropped (M1 of part 2's
        final review). The pages say "Stopping…" until the run lands (``busy``). Returns whether a run was
        stopped."""
        from lss_core import progress as progressmod
        self.pending = False
        rf = self.running_for
        stopped = self.stop()
        if self.running and rf is not None and (rf[0] is not self.exp or rf[2] != tuple(self.scans)):
            self.error = progressmod.Cancelled('cancelled')
        if stopped:
            self.busy.emit(STOPPING)
        return stopped

    def stopping(self):
        """Whether a Stop was taken and its run has not landed yet (nothing queued after it)."""
        p = self.job_progress
        return bool(self.running and p is not None and p.cancelled and not self.pending)

    def change(self, **kw):
        """Settings changed on a page: the other pages' controls follow (settingsChanged); a change of what the
        result is made with reduces again (once more after the run in flight)."""
        again = any(k not in DISPLAY_ONLY and self.settings.get(k) != v for k, v in kw.items())
        self.settings.update(kw)
        self.settingsChanged.emit()
        if again and self.scans:
            self.reduce()

    # ---- saving
    def items(self, st=None):
        """(workbook kind, item with its 'recipe') of the result on show: 'fluorescence' (as the window's Save makes
        it, live.item_for) and 'fluorescence elements' (fitlines.elements_item), or 'exafs'."""
        from lss_core import fitlines, live
        r = self.result
        if r is None or not r.recipe:
            return []
        if r.mode == 'exafs':
            if r.exafs is None:
                return []
            kind, its = live.item_for(live.parse(r.recipe), r.exafs, r.scans)
            return [(kind, dict(its[0], recipe=r.recipe))]
        kind, its = live.item_for(live.parse(r.recipe), r.flu, r.scans, label=r.flu.command)
        out = [(kind, dict(its[0], recipe=r.recipe))]
        if r.elements is not None:
            out.append(('fluorescence elements', fitlines.elements_item(r.elements, r.scans, r.flu.command)))
        return out

    def save(self, auto=False, note='', settings=None):
        """The result on show into the workbook in the output folder; ``auto``: once per scans and settings, only a
        fitted XFNTR result or an EXAFS curve (sums waiting for a range are saved by Save alone), and an item already
        stored with the same content is not stored again. Returns the first id, or None.

        A sum whose per-element fits were stopped (``stopped``) is saved by Save alone, and its key is not recorded,
        so that the next full reduce with the same settings saves the elements by itself (M3 of Task 5's review)."""
        from lss_core import workbook
        r = self.result
        if r is None or (auto and r.stopped):
            return None
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        if auto and r.mode == 'xfntr' and (r.outcome is None or r.outcome.empty):
            return None
        items = self.items(self.save_settings(settings))
        if not items:
            return None
        wb = workbook.Workbook(self.workbook_path())
        first, added = None, False
        for kind, it in items:
            it = dict(it)
            recipe = it.pop('recipe')
            if auto:
                same = wb.find_content(workbook.content_key(kind, **it))
                if same is not None:
                    first = first or same
                    continue
            rid = wb.add_result(kind, note=note, recipe=recipe, origin='auto' if auto else 'user', **it)
            first, added = first or rid, True
        if added:
            wb.save()
        if not r.stopped:
            self.saved_keys[key] = first
        self.last_saved = first
        self.saved.emit(str(first))
        return first

    def export(self, stem):
        """The result on show as files, as the window's Export writes them: XFNTR ``<stem>_flu.txt`` and its
        companions (FluorescenceResult.save; x the axis on show), with the per-element files beside
        (``_flu_combined.txt``, ``_flu_elements.txt``); EXAFS ``<stem>_exafs.txt`` for Athena and Larch, the scans
        merged when there are several (ExafsResult.merge). Returns the paths written."""
        from lss_core import mcaelements_store
        r = self.result
        if r is None:
            raise ValueError('reduce first: there is nothing to export')
        if r.mode == 'exafs':
            if r.exafs is None:
                raise ValueError(r.waiting or 'no EXAFS curve to export')
            e = r.exafs
            res = e if e.merged or len(set(np.atleast_1d(e.scans))) <= 1 else e.merge()
            res.save(stem + '_exafs.txt')
            return [stem + '_exafs.txt']
        before = set(glob.glob(glob.escape(stem) + '_flu*.txt'))
        r.flu.save(stem, x=self.settings.get('x', 'qz'))
        paths = sorted(set(glob.glob(glob.escape(stem) + '_flu*.txt')) - before) or [stem + '_flu.txt']
        if r.elements is not None:
            for end, make in (('_flu_combined.txt', mcaelements_store.combined_text),
                              ('_flu_elements.txt', mcaelements_store.elements_text)):
                with open(stem + end, 'w') as f:
                    f.write(make(r.elements, self.settings.get('x', 'qz'), r.flu.command))
                paths.append(stem + end)
        return paths


def status_text(m):
    """What a page says under its controls: what to do, what runs, a failure, why no fit was made; '' when a result
    is on show."""
    from lss_core import fitlines
    from lss_core import progress as progressmod
    if m.exp is None or not m.scans:
        return 'Choose scans: a series above, or scans picked in the list'
    if m.running:
        return STOPPING if m.stopping() else 'Running… "Stop fitting" ends it'
    if isinstance(m.error, progressmod.Cancelled):
        return fitlines.STOPPED
    if m.error is not None:
        return str(m.error)
    if m.result is not None and m.result.waiting:
        return m.result.waiting
    return ''


def provenance(model):
    """The one line under the result: the series, how it was made (with the settings it was made with), saved."""
    r = model.result
    st = model.made_settings if r is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans)]
    if r is not None and r.mode == 'exafs':
        bits.append('Experiment.exafs, box %s keV%s' % ('%.4g:%.4g' % r.exafs_window if r.exafs_window else 'none',
                                                        ', each point fitted' if st.get('exafs_fit') else ''))
    else:
        bits.append('Experiment.fluorescence / %s%s' % (st.get('monitor') or 'no monitor',
                                                        ', Fit lines %s eV' % st['range_ev']
                                                        if str(st.get('range_ev') or '').strip() else ''))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- the Input group
class SeriesBox(base.SeriesBox):
    """Fluorescence's Input group: its routed series, the file's runs of MCA scans, typed scans, or any scan picked."""

    def __init__(self, model):
        super().__init__(model, KINDS + (MCA,), 'fluo', title='Input', selector=True)
        self.combo.setToolTip('The XFNTR, energy-scan and fluorescence burn series lss_core.series found in the open '
                              'SPEC file, then the runs of consecutive MCA scans no series took (most XFNTR runs: '
                              'one getandsave_mca scan per Qz). Choosing one puts it on show on every Fluorescence '
                              'page; a series of energy scans only is reduced as EXAFS')


# ---------------------------------------------------------------- Raw data
def facts_text(r):
    """One line per spectrum drawn: scan and spectrum number (1-based), Qz, #Energy, the MCA time, Monc, the
    calibration, the elements (each spectrum's own header values, read in the job: its MCA block's #Monc, so a
    getandsave_mca scan with no columns has one too; read, not computed)."""
    lines = []
    for (s, n), p, monc in list(zip(r.ids, r.pars, r.monc or [float('nan')] * len(r.ids)))[:RAW_SHOWN]:
        lines.append('S# %d pt %d: Qz %.4g, E %s keV, time %s, Monc %s, calib %s, elements %s' % (
            s, n, _qz(p), p.get('Energy', '?'), p.get('Time', '?'), '?' if monc != monc else '%g' % monc,
            p.get('Calib', '?'), p.get('Channels') or '?'))
    return '\n'.join(lines)


class RawPage(QWidget):
    """Fluorescence › Raw data: the spectra of the series on show, per monitor count as Experiment.fluorescence gives
    them (what Fit lines fits), on the eV axis, with the lines of the element chosen and the elastic marked, and each
    spectrum's header values."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoRawPage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.shown = 0
        self.markers = []
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Raw data', 'The MCA spectra of the series on show, per monitor '
                                 'count (Experiment.fluorescence), as Fit lines fits them')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        box = QGroupBox('Show')
        f = QFormLayout(box)
        from lss_core.fitcore import xrf_lines
        self.element = QComboBox()
        self.element.setObjectName('fluoRawElementComboBox')
        self.element.addItem('No lines', '')
        self.element.addItem('Scatter only', 'scatter')
        for name in xrf_lines.elements():
            self.element.addItem(name, name)
        self.element.setToolTip('Mark where an element\'s lines fall (Kα, Kβ or the L lines, with their Si escapes '
                                '1.740 keV lower, dotted), and, once the beam energy is known (#Energy, else the '
                                'scan\'s wavelength), the elastic and Compton peaks with their escapes. Display only '
                                '(lss_core.fitcore.xrf_lines.markers, as the MCA tab\'s Lines box)')
        f.addRow('Lines of', self.element)
        self.log = QCheckBox('Log y')
        self.log.setObjectName('fluoRawLogCheckBox')
        self.log.setToolTip('The spectra on a log scale (display only)')
        f.addRow(self.log)
        lv.addWidget(box)
        self.facts = QLabel('')
        self.facts.setObjectName('fluoRawFactsLabel')
        self.facts.setWordWrap(True)
        self.facts.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.facts.setToolTip('Each spectrum\'s header values as the MCA file and the SPEC file give them: Qz, the '
                              'beam energy (#Energy), the MCA time, the monitor count, the calibration (#@CALIB) '
                              'and the detector elements; the first %d spectra' % RAW_SHOWN)
        lv.addWidget(self.facts)
        self.status = QLabel('')
        self.status.setObjectName('fluoRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        from views.spectra import SpectraPanel
        self.panel = SpectraPanel(self, name='fluoRawSpectra', plot_key='fluo_raw')
        self.panel.setObjectName('fluoRawSpectraPanel')
        self.panel.setToolTip('The first %d spectra of the series, counts per monitor count against energy (eV), '
                              'each in its colour' % RAW_SHOWN)
        h.addWidget(self.panel, 1)
        self.element.currentIndexChanged.connect(self.draw_markers)
        self.log.toggled.connect(self.log_changed)
        model.reduced.connect(self.draw)
        model.busy.connect(self.draw)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.draw()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.draw()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)     # after a chooser's own reduce: once, not twice

    def sync(self):
        self.log.blockSignals(True)
        self.log.setChecked(bool(self.model.settings.get('log', True)))
        self.log.blockSignals(False)

    def log_changed(self, on):
        self.model.change(log=bool(on))
        self.draw()

    def draw(self, *_a):
        from views.plot import SCAN_COLOURS
        m = self.model
        r = m.result
        self.status.setText(status_text(m))
        if r is None or r.flu is None or not r.flu.spectra:
            self.shown = 0
            self.panel.show_plot(dict(spectra=[], title='', xlabel='Energy (eV)', ylabel='Counts per monitor count'))
            self.facts.setText('')
            self.draw_markers()
            return
        spectra = []
        for k, (s, (sc, n)) in enumerate(list(zip(r.flu.spectra, r.ids))[:RAW_SHOWN]):
            a = np.asarray(s, float)
            spectra.append(dict(x=a[:, 0] * 1000.0, y=a[:, 1], e=a[:, 2], label='S# %d pt %d' % (sc, n),
                                colour=SCAN_COLOURS[k % len(SCAN_COLOURS)]))
        self.shown = len(spectra)
        self.panel.show_plot(dict(spectra=spectra, logy=bool(m.settings.get('log', True)), legend=len(spectra) <= 8,
                                  title=m.label, xlabel='Energy (eV)', ylabel='Counts per monitor count'))
        self.facts.setText(facts_text(r))
        self.draw_markers()

    def draw_markers(self, *_a):
        from lss_core.fitcore import xrf_lines
        r = self.model.result
        choice = self.element.currentData()
        marks = []
        if choice and r is not None:
            beam, src = r.beam
            marks = [dict(mk, energy=mk['energy'] * 1000.0)             # keV lines on the eV axis
                     for mk in xrf_lines.markers(None if choice == 'scatter' else choice, beam, beam_from=src)]
        self.markers = marks
        self.panel.set_markers(marks)


# ---------------------------------------------------------------- Reduce & fit
class ReducePage(QWidget):
    """Fluorescence › Reduce & fit: an XFNTR series' line by Fit lines (the main window's, lss_core.fitlines) with
    its Fit check, Elements and Element checks and I(Qz); for energy scans, the EXAFS curve (Task 7's panel). Save
    and Export."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoReducePage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.typed_error = ''          # a Range or Box typed that could not be read: said until one is read
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Reduce & fit', 'XFNTR: each spectrum\'s line by Fit lines (the '
                                 'main window\'s); energy scans: the EXAFS curve (Experiment.exafs)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        lv.addWidget(self._fit_box())
        self.exafsBox = self._exafs_box()
        lv.addWidget(self.exafsBox)
        self.notices = QListWidget()
        self.notices.setObjectName('fluoNoticesList')
        self.notices.setMinimumHeight(120)
        self.notices.setWordWrap(True)
        self.notices.setToolTip('What Fit lines said of this series, in the order said, the words of the main '
                                'window\'s Messages pane (lss_core.fitlines): checks of the headers, the detector '
                                'noise, the Si escape, a fallback, the summary')
        lv.addWidget(self.notices)
        row = QHBoxLayout()
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('fluoSavePushButton')
        self.saveButton.setToolTip('Save the result on show into the workbook in the output folder, with its recipe '
                                   '(a fitted result is saved by itself once per series and settings)')
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('fluoExportPushButton')
        self.exportButton.setToolTip('Write the result as the main window\'s Export writes it: _flu.txt and its '
                                     'companions (and the per-element files), or the EXAFS curve for Athena and Larch')
        row.addWidget(self.saveButton)
        row.addWidget(self.exportButton)
        lv.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName('fluoReduceStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        self.prov = QLabel('')
        self.prov.setObjectName('fluoProvenanceLabel')
        self.prov.setWordWrap(True)
        self.prov.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lv.addWidget(self.prov)
        lv.addStretch(1)
        h.addWidget(scroll)
        self.stack = QStackedWidget()
        self.stack.setObjectName('fluoReduceStack')
        self.stack.addWidget(self._xfntr_view())
        self.stack.addWidget(self._exafs_view())
        h.addWidget(self.stack, 1)
        self.saveButton.clicked.connect(self.save)
        self.exportButton.clicked.connect(self.export)
        model.reduced.connect(self.show_result)
        model.busy.connect(self.show_result)
        model.saved.connect(self.show_result)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.sync)
        self.sync()
        self.show_result()

    # ---- the left column
    def _fit_box(self):
        box = QGroupBox('Fit lines')
        box.setObjectName('fluoFitGroupBox')
        f = QFormLayout(box)
        self.rangeEdit = QLineEdit()
        self.rangeEdit.setObjectName('fluoRangeLineEdit')
        self.rangeEdit.setPlaceholderText('lo:hi, as 5600:7200')
        self.rangeEdit.setToolTip('The line\'s range in eV, as the MCA tab\'s Range: Fit lines fits each spectrum '
                                  'there. Empty: the sums only, no fit (no range is guessed)')
        f.addRow('Range (eV)', self.rangeEdit)
        self.recommendedCheck = QCheckBox('From the conditions')
        self.recommendedCheck.setObjectName('fluoRecommendedCheckBox')
        self.recommendedCheck.setToolTip('Fit lines with the method the rule table chooses from the conditions (the '
                                         'preference "mca_fit_recommended", off by default, #485); off: the reader\'s '
                                         'fit. Read from the preferences when a file opens')
        f.addRow(self.recommendedCheck)
        self.elementsCheck = QCheckBox('Per element')
        self.elementsCheck.setObjectName('fluoElementsCheckBox')
        self.elementsCheck.setToolTip('After the sum, each detector element\'s line fitted on its own (fitbench\'s '
                                      'method, #570), on a file of several elements. Read from the preferences when a '
                                      'file opens')
        f.addRow(self.elementsCheck)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('fluoXComboBox')
        for text, key in (('Frame', 'frame'), ('Qz', 'qz'), ('Energy', 'energy')):
            self.xCombo.addItem(text, key)
        self.xCombo.setToolTip('What I is drawn against, and the x column Export writes (display: no number changes)')
        f.addRow('x', self.xCombo)
        self.fitButton = QPushButton('Fit lines')
        self.fitButton.setObjectName('fluoFitPushButton')
        self.fitButton.setToolTip('Fit the series again with the settings on show; while it runs, "Stop fitting" '
                                  'ends it at once (the fit runs in a process of its own) and what was on show '
                                  'stays on show')
        f.addRow(self.fitButton)
        self.rangeEdit.editingFinished.connect(self.range_typed)
        self.recommendedCheck.toggled.connect(lambda on: self.model.change(recommended=bool(on)))
        self.elementsCheck.toggled.connect(lambda on: self.model.change(elements=bool(on)))
        self.xCombo.currentIndexChanged.connect(lambda _i: self.model.change(x=self.xCombo.currentData()))
        self.fitButton.clicked.connect(self.fit_clicked)
        return box

    def _exafs_box(self):
        box = QGroupBox('EXAFS')
        box.setObjectName('fluoExafsGroupBox')
        f = QFormLayout(box)
        self.boxEdit = QLineEdit()
        self.boxEdit.setObjectName('fluoExafsBoxLineEdit')
        self.boxEdit.setPlaceholderText('the edge\'s line ± 0.275')
        self.boxEdit.setToolTip('The energies (keV, lo:hi) the line\'s counts are summed over at each point. Empty: '
                                'the line of the edge nearest the scan\'s start energy ± 0.275 keV '
                                '(lss_core.exafs.default_box, the batch tool\'s box); a scan with no edge of the '
                                'table near its start needs one typed')
        f.addRow('Box (keV)', self.boxEdit)
        self.fittedCheck = QCheckBox('Fit each point')
        self.fittedCheck.setObjectName('fluoExafsFittedCheckBox')
        self.fittedCheck.setToolTip('Each point\'s line fitted (Fit lines, lss_core.exafs.fitted) instead of summed '
                                    'over the box; slower')
        f.addRow(self.fittedCheck)
        self.boxEdit.editingFinished.connect(self.box_typed)
        self.fittedCheck.toggled.connect(lambda on: self.model.change(exafs_fit=bool(on)))
        return box

    def box_typed(self):
        text = self.boxEdit.text().strip()
        if not text:
            self.typed_error = ''
            self.model.change(exafs_window=None)
            return
        try:
            box = parse_range(text)
        except ValueError as e:
            self.typed_error = 'Box (keV): %s' % e       # kept over the redraw, as the Range's
            self.status.setText(self.typed_error)
            return
        self.typed_error = ''
        self.model.change(exafs_window=box)

    # ---- the right side
    def _xfntr_view(self):
        import mcacheck
        from views import mcameta as metaview
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.addWidget(QLabel('Spectrum'))
        self.pick = QSpinBox()
        self.pick.setObjectName('fluoCheckSpinBox')
        self.pick.setToolTip('The spectrum the Fit check\'s (b) and the Elements page show, counted from 0 in the '
                             'order of the series')
        top.addWidget(self.pick)
        top.addStretch(1)
        v.addLayout(top)
        self.tabs = QTabWidget()
        self.tabs.setObjectName('fluoReduceTabs')
        c, self.figI, self.canI = figure_card('Each spectrum\'s line against x', height=320)
        c.setObjectName('fluoCurveCard')
        c.setToolTip('The reader\'s fit (●, the value saved and exported) and XeRay\'s beside it (×), each ± its '
                     'error; before a fit, the window sums. Qc dotted where typed')
        self.tabs.addTab(c, 'I(Qz)')
        c2, self.figC, self.canC = figure_card('The fit, checked four ways', height=420)
        c2.setObjectName('fluoCheckCard')
        c2.setToolTip(mcacheck.FIT_CHECK.tip)
        self.tabs.addTab(c2, 'Fit check')
        self.elementsTab, self.figE, self.canE = figure_card('Each element at the spectrum picked', height=420)
        self.elementsTab.setObjectName('fluoElementsCard')
        self.elementsTab.setToolTip(mcacheck.ELEMENTS.tip)
        self.tabs.addTab(self.elementsTab, 'Elements')
        self.metaTab = QWidget()
        mv = QVBoxLayout(self.metaTab)
        mv.setContentsMargins(0, 0, 0, 0)
        self.metaCombo = QComboBox()
        self.metaCombo.setObjectName('fluoMetaComboBox')
        for p in metaview.ELEMENT_CHECKS:
            self.metaCombo.addItem(p.name)
        self.metaCombo.setToolTip(metaview.PICK_TIP)
        mv.addWidget(self.metaCombo)
        c3, self.figM, self.canM = figure_card(metaview.NAME, height=380)
        c3.setObjectName('fluoMetaCard')
        c3.setToolTip(metaview.TIP)
        mv.addWidget(c3, 1)
        self.tabs.addTab(self.metaTab, metaview.NAME)
        self.altTab = QWidget()
        av = QVBoxLayout(self.altTab)
        self.altLabel = QLabel(metaview.ALT_WAITS)
        self.altLabel.setObjectName('fluoAltLabel')
        self.altLabel.setWordWrap(True)
        self.altLabel.setToolTip(metaview.ALT_TIP)
        av.addWidget(self.altLabel)
        av.addStretch(1)
        self.tabs.addTab(self.altTab, metaview.ALT_NAME)
        v.addWidget(self.tabs, 1)
        # what draws each tab, in the tabs' order (Alternative fits draws nothing); ``stale``: tabs not drawn since
        # the result or a choice changed
        self.tab_draws = (self.draw_curve, self.draw_check, self.draw_elements, self.draw_meta)
        self.stale = set(range(len(self.tab_draws)))
        self.pick.valueChanged.connect(self.draw_xfntr)
        self.metaCombo.currentIndexChanged.connect(self.draw_meta)
        self.tabs.currentChanged.connect(self.draw_tab)
        return w

    def _exafs_view(self):
        w = QWidget()
        w.setObjectName('fluoExafsView')
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        c1, self.figMu, self.canMu = figure_card('mu(E) of each scan', height=300)
        c1.setObjectName('fluoExafsMuCard')
        c1.setToolTip('mu = IF / I0 at each point ± its error (lss_core.exafs; the absorbers and the monitor as the '
                      'notes say), each scan in its colour')
        v.addWidget(c1, 3)
        c2, self.figIF, self.canIF = figure_card('I0 and IF against energy', height=200)
        c2.setObjectName('fluoExafsCountsCard')
        c2.setToolTip('I0, the monitor (left axis), and IF, the line\'s counts in the box (right axis), at each '
                      'point')
        v.addWidget(c2, 2)
        return w

    # ---- events
    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.show_result()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)

    def box_text(self, win):
        """The Box field's text for the settings' ``exafs_window``: the text in the field when it reads as that box
        (as typed, never shortened), else the two numbers in their shortest exact form (M6: '%g' cut a typed
        5.1234567 to 5.12346, another box)."""
        if not win:
            return ''
        win = tuple(float(v) for v in win)
        try:
            if parse_range(self.boxEdit.text()) == win:
                return self.boxEdit.text().strip()
        except ValueError:
            pass
        return '%r:%r' % win

    def sync(self):
        st = self.model.settings
        rng, box = str(st.get('range_ev') or ''), self.box_text(st.get('exafs_window'))
        # a text that could not be read goes when its field is written from the settings, and its error with it (M3)
        if (self.typed_error.startswith('Range') and self.rangeEdit.text() != rng or
                self.typed_error.startswith('Box') and self.boxEdit.text() != box):
            self.typed_error = ''
        for wdg, setter, value in ((self.rangeEdit, self.rangeEdit.setText, rng),
                                   (self.recommendedCheck, self.recommendedCheck.setChecked,
                                    bool(st.get('recommended'))),
                                   (self.elementsCheck, self.elementsCheck.setChecked, bool(st.get('elements'))),
                                   (self.xCombo, self.xCombo.setCurrentIndex,
                                    max(self.xCombo.findData(st.get('x', 'qz')), 0)),
                                   (self.boxEdit, self.boxEdit.setText, box),
                                   (self.fittedCheck, self.fittedCheck.setChecked, bool(st.get('exafs_fit')))):
            wdg.blockSignals(True)
            setter(value)
            wdg.blockSignals(False)
        self.show_result()

    def range_typed(self):
        text = self.rangeEdit.text().strip()
        if text:
            try:
                parse_range(text)
            except ValueError as e:
                self.typed_error = 'Range (eV): %s' % e     # kept: show_result says it over the status
                self.status.setText(self.typed_error)
                return
        self.typed_error = ''
        self.model.change(range_ev=text)

    def fit_clicked(self):
        """Fit lines: the series on show reduced again with the settings on show (the result on show stays until the
        new one lands); while one runs, "Stop fitting": it ends, nothing queued after it runs, and what was on show
        stays (FluoModel.reject)."""
        m = self.model
        if m.running:
            m.stop_clicked()
            self.show_result()
            return
        m.reduce()

    def save(self):
        try:
            rid = self.model.save()
        except Exception as e:                     # noqa: BLE001 (said on the page)
            self.status.setText('Not saved: %s' % e)
            return
        self.status.setText('Saved %s' % rid if rid else 'Nothing to save')

    def export(self):
        m = self.model
        start = os.path.join(m.out_dir or '', os.path.splitext(os.path.basename(m.spec or 'fluorescence'))[0])
        stem, _f = QFileDialog.getSaveFileName(self, 'Export the result', start, 'Text files (*.txt)')
        if stem:
            self.export_to(os.path.splitext(stem)[0])

    def export_to(self, stem):
        os.makedirs(os.path.dirname(stem) or '.', exist_ok=True)
        try:
            paths = self.model.export(stem)
        except Exception as e:                     # noqa: BLE001 (said on the page)
            self.status.setText('Not exported: %s' % e)
            return []
        self.status.setText('Written: %s' % ', '.join(os.path.basename(p) for p in paths))
        return paths

    # ---- drawing
    def show_result(self, *_a):
        m = self.model
        r = m.result
        exafs = (r.mode == 'exafs') if r is not None else bool(m.exp is not None and m.scans and
                                                                mode_of(m.exp, m.scans) == 'exafs')
        self.stack.setCurrentIndex(1 if exafs else 0)
        self.exafsBox.setVisible(exafs)
        stopping = m.stopping()
        self.fitButton.setText(STOPPING if stopping else 'Stop fitting' if m.running else 'Fit lines')
        self.fitButton.setEnabled(not stopping)        # the Stop is taken: nothing more to press until it lands
        self.saveButton.setEnabled(r is not None and m.current())
        self.exportButton.setEnabled(r is not None)
        self.status.setText(self.typed_error or status_text(m))
        self.prov.setText(provenance(m))
        self.notices.clear()
        for text, _level in (r.notices if r is not None else []):
            it = QListWidgetItem(text)
            it.setToolTip(text)
            self.notices.addItem(it)
        if exafs:
            self.draw_exafs()
        else:
            n = len(r.flu.spectra) if r is not None and r.flu is not None else 0
            self.pick.blockSignals(True)
            self.pick.setRange(0, max(n - 1, 0))
            self.pick.blockSignals(False)
            self.draw_xfntr()

    def check_state(self):
        """The Fit check's state of the result on show, everything in it made in the job (fitlines.check_base,
        check_fits, check_x for each x column, elements_point for each spectrum); here only picked among: the spectrum
        on show, the x column, Qc."""
        r = self.model.result
        if r is None or r.mode != 'xfntr' or r.check is None:
            return None
        st = dict(r.check)
        n = len(st['spectra'])
        st.update(qc=self.model.settings.get('qc'), picked=min(self.pick.value(), max(n - 1, 0)),
                  nums=list(range(n)), b_element=None, elements_at=None, elements_stale=None, method='')
        if r.check_rows is not None:
            st['rows'] = r.check_rows[self.model.settings.get('x', 'qz')]
        pts = r.element_points
        if r.elements is not None and pts is not None:
            st['elements_at'] = lambda i: pts[i] if 0 <= i < len(pts) else None
            st['elements_stale'] = lambda i: ''
            st['method'] = r.elements.method
        return st

    def draw_xfntr(self, *_a):
        """The XFNTR figures, made again: the tab on show drawn now, the others when they are put on show
        (``draw_tab``; M2 of part 2's final review: the 16-axis Elements figure was drawn hidden at every redraw)."""
        self.stale = set(range(len(self.tab_draws)))
        self.draw_tab()

    def draw_tab(self, *_a):
        k = self.tabs.currentIndex()
        if k in self.stale:
            self.stale.discard(k)
            self.tab_draws[k]()

    def draw_curve(self):
        from lss_core import fitlines
        m, r = self.model, self.model.result
        self.figI.clf()
        ax = self.figI.add_subplot(111)
        if r is None or r.flu is None or not r.flu.rows:
            message_on(ax, status_text(m) or 'No result')
            self.canI.draw_idle()
            return
        rows = np.asarray(r.flu.rows, float)
        i = X_KEYS.index(m.settings.get('x', 'qz'))
        fitted = rows.shape[1] >= 7
        ax.errorbar(rows[:, i], rows[:, 3], rows[:, 4], fmt='o-', ms=3, lw=0.8, color='k',
                    label="reader's fit" if fitted else 'window sum')
        if fitted:
            ax.errorbar(rows[:, i], rows[:, 5], rows[:, 6], fmt='x:', ms=4, lw=0.8, color='#d23', label='XeRay')
        qc = m.settings.get('qc')
        if qc and X_KEYS[i] == 'qz':
            ax.axvline(float(qc), ls=':', color='0.5', lw=0.8)
        if m.settings.get('log', True) and np.any(rows[:, 3] > 0):
            ax.set_yscale('log')
        ax.set_xlabel(fitlines.X_LABELS[i])
        ax.set_ylabel('I')
        ax.legend(fontsize=7, frameon=False)
        self.canI.draw_idle()

    def draw_check(self):
        import mcacheck
        self.figC.clf()
        st = self.check_state()
        if st is None:
            message_on(self.figC.add_subplot(111), status_text(self.model) or 'Reduce a series to check its fit')
        else:
            mcacheck.FIT_CHECK.draw(mcacheck.FIT_CHECK.build(self.figC), st)
        self.canC.draw_idle()

    def draw_elements(self):
        import mcacheck
        self.figE.clf()
        st = self.check_state()
        r = self.model.result
        if st is None or r is None or r.elements is None:
            message_on(self.figE.add_subplot(111), 'Per-element fits: a file of several elements, "Per element" '
                                                   'ticked, and Fit lines run')
        else:
            mcacheck.ELEMENTS.draw(mcacheck.ELEMENTS.build(self.figE), st)
        self.canE.draw_idle()

    def draw_meta(self, *_a):
        from views import mcameta as metaview
        r = self.model.result
        self.figM.clf()
        layout = metaview.ELEMENT_CHECKS[max(self.metaCombo.currentIndex(), 0)]
        xkey = {'frame': 'frame', 'qz': 'q', 'energy': 'energy'}[self.model.settings.get('x', 'qz')]
        d = r.elements if r is not None else None
        meta = r.meta if d is not None else None          # lss_core.mcameta.element_checks, made in the job
        xlabel = metaview.XLABELS[xkey]
        if meta is not None:
            xkey, xlabel = metaview.x_axis(meta, xkey)
        st = dict(meta=meta, xkey=xkey, xlabel=xlabel, method=d.method if d is not None else '', why='')
        text = metaview.message(st)
        if text:
            message_on(self.figM.add_subplot(111), text)
        else:
            layout.draw(layout.build(self.figM), st)
        self.canM.draw_idle()

    def draw_exafs(self):
        from views.plot import SCAN_COLOURS
        r = self.model.result
        self.figMu.clf()
        self.figIF.clf()
        ax, ax0 = self.figMu.add_subplot(111), self.figIF.add_subplot(111)
        if r is None or r.exafs is None:
            text = status_text(self.model) or 'No EXAFS curve'
            message_on(ax, text)
            message_on(ax0, '')
            self.canMu.draw_idle()
            self.canIF.draw_idle()
            return
        rows = np.asarray(r.exafs.rows, float)
        sc = np.atleast_1d(np.asarray(r.exafs.scans))
        groups = [(s, rows[sc == s]) for s in sorted(set(sc.tolist()))] if len(sc) == len(rows) else [(None, rows)]
        ax1 = ax0.twinx()
        for k, (s, g) in enumerate(groups):
            col = SCAN_COLOURS[k % len(SCAN_COLOURS)]
            label = 'S# %d' % s if s is not None else 'all'
            ax.errorbar(g[:, 0], g[:, 3], g[:, 4], fmt='o-', ms=2, lw=0.8, color=col, label=label)
            ax0.plot(g[:, 0], g[:, 1], '-', lw=0.8, color=col)
            ax1.plot(g[:, 0], g[:, 2], ':', lw=0.8, color=col)
        ax.set_xlabel('Energy (eV)')
        ax.set_ylabel('mu')
        ax.legend(fontsize=7, frameon=False)
        ax0.set_xlabel('Energy (eV)')
        ax0.set_ylabel('I0 (—)')
        ax1.set_ylabel('IF (···)')
        self.canMu.draw_idle()
        self.canIF.draw_idle()


# ---------------------------------------------------------------- Dynamics
def dynamics_job(exp, scans, kw):
    """``Experiment.burn_fluorescence(scans, **kw)``, in the page's worker thread (only the arguments are read)."""
    return exp.burn_fluorescence(scans, **kw)


class DynamicsPage(QWidget):
    """Fluorescence › Dynamics: a fluorescence burn test, the line of a series' spectra against time and the burn
    test's verdict (``Experiment.burn_fluorescence``: lss_core.dynamics.run, then burn.analyse with the burn test's
    own defaults), saved once per series and settings as a 'burn test' item with its recipe."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoDynamicsPage')
        self.history = None               # no session history list here (the window's load_session reads it)
        self.result = None
        self.error = None
        self.running = False
        self.pending = False              # Run asked for while one runs: run again, with what is on show, after it
        self.notice = ''                  # a result landed that is not of what is on show: saved, not drawn
        self.saved_keys = {}
        self.last_saved = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Dynamics', 'A fluorescence line against time, and the burn test\'s '
                                 'verdict (Experiment.burn_fluorescence)')
        box = QGroupBox('Burn test')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('fluoDynamicsComboBox')
        self.combo.setToolTip('The fluorescence burn scans the open file has (an ascan ih of the Vortex alone, routed '
                              '"burn-fluo"), then the series on show on the other Fluorescence pages')
        f.addRow('Series', self.combo)
        self.windowEdit = QLineEdit()
        self.windowEdit.setObjectName('fluoDynamicsWindowLineEdit')
        self.windowEdit.setPlaceholderText('lo:hi keV')
        self.windowEdit.setToolTip('The line\'s range in keV for Fit lines on each spectrum. Empty: Reduce & fit\'s '
                                   'Range when one is typed, else the strongest line (lss_core.dynamics, said in the '
                                   'notes)')
        f.addRow('Line (keV)', self.windowEdit)
        self.runButton = QPushButton('Run')
        self.runButton.setObjectName('fluoDynamicsRunPushButton')
        self.runButton.setToolTip('Fit the line of every spectrum of the series and test it for a change in time, as '
                                  'every burn test is tested (lss_core.burn.analyse: the threshold 5 %, 95 % '
                                  'confidence)')
        f.addRow(self.runButton)
        lv.addWidget(box)
        self.summary = QLabel('')
        self.summary.setObjectName('fluoDynamicsSummaryLabel')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setToolTip('The burn test\'s summary (BurnResult.summary, the main window\'s words)')
        lv.addWidget(self.summary)
        self.status = QLabel('')
        self.status.setObjectName('fluoDynamicsStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('The line against time, with its trends', height=360)
        c.setObjectName('fluoDynamicsCard')
        c.setToolTip('The reader\'s fit of the line in each spectrum ± its error against the middle of its exposure, '
                     'with the trend models fitted (lss_core.burn.plot)')
        h.addWidget(c, 1)
        self.runButton.clicked.connect(self.run)
        self.combo.currentIndexChanged.connect(self.series_picked)
        model.seriesChanged.connect(self.refill)
        self.refill()

    def refill(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        for s in self.model.series:
            if s['kind'] == 'burn-fluo':
                self.combo.addItem(s['label'], list(s['scans']))
        self.combo.addItem('The series on show', None)
        self.combo.blockSignals(False)
        self.series_picked()

    def series_picked(self, *_a):
        """Another series here (or another on show): the result drawn goes; a run in flight lands saved, not drawn
        (``_done``)."""
        self.result, self.error, self.notice = None, None, ''
        self.draw()

    def choose_series(self, scans):
        """Put ``scans`` on show here and run (the window's tree: a burn chosen in the Data dock)."""
        k = self.combo.findData(list(scans))
        if k < 0:
            self.combo.addItem(series_label(scans), list(scans))
            k = self.combo.count() - 1
        self.combo.setCurrentIndex(k)
        self.run()

    def scans(self):
        d = self.combo.currentData()
        return list(d) if d else list(self.model.scans)

    def kwargs(self):
        """Experiment.burn_fluorescence's keywords: the line's range and Fit lines' options as Reduce & fit has
        them."""
        st = self.model.settings
        text = self.windowEdit.text().strip()
        if text:
            window = parse_range(text)
        elif str(st.get('range_ev') or '').strip():
            lo, hi = parse_range(st['range_ev'])
            window = (lo / 1000.0, hi / 1000.0)
        else:
            window = None
        lo_ = st.get('line_options') or {}
        return dict(window=window, options=st.get('fit_options') if window is not None else None,
                    channels=st.get('channels'), monitor=st.get('monitor'), errors=st.get('errors'),
                    poisson=bool(st.get('poisson', True)), detector_width=lo_.get('detector_width'),
                    noise_kev=float(lo_.get('noise_kev', 0.12)), strip_escapes=lo_.get('strip_escape', True))

    def run(self):
        """Run the burn test of the series here with the settings on show; while one runs, run again once it lands
        (``pending``: the tree clicked twice runs both, the second drawn; I2 of part 2's final review)."""
        m = self.model
        scans = self.scans()
        if m.exp is None or not scans:
            self.status.setText('Choose a series: a burn scan, or a series on show')
            return
        try:
            kw = self.kwargs()
        except ValueError as e:
            self.status.setText('Line (keV): %s' % e)
            return
        if self.running:
            self.pending = True
            self.status.setText('%s waits for the run in flight' % series_label(scans))
            return
        self.running, self.pending, self.notice = True, False, ''
        self.status.setText('Fitting the line of %s…' % series_label(scans))
        exp = m.exp
        w = Worker(lambda: dynamics_job(exp, scans, kw))
        w.exp, w.scans, w.kw = exp, scans, kw
        w.done.connect(self._done)          # a slot, not a lambda: the page may go first
        w.start()

    def on_show(self, scans, kw):
        """Whether a run of ``scans`` with keywords ``kw`` is of the series and settings on show here."""
        try:
            return list(scans) == self.scans() and kw == self.kwargs()
        except ValueError:                  # a Line typed that cannot be read: nothing is of it
            return False

    @pyqtSlot(object)
    def _done(self, out):
        """A run landed. Of another file: dropped. Of another series or settings than those on show (another picked,
        the series on show changed, the tree clicked meanwhile): saved, since the item is right with its own recipe,
        but not drawn, and the page says so. Then a Run asked for meanwhile runs."""
        w = self.sender()
        self.running = False
        if w is None or w.exp is not self.model.exp:           # another file meanwhile: dropped
            self.pending = False
            self.draw()
            return
        shown = self.on_show(w.scans, w.kw)
        failed = isinstance(out, Exception)
        err, rid = (out if failed else None), None
        if not failed:
            try:
                rid = self.save(out, w.scans, w.kw)
            except Exception as e:                 # noqa: BLE001 (said on the page)
                err = e
        if shown:
            self.result, self.error, self.last_saved = (None if failed else out), err, rid
        elif not failed and err is None:
            self.notice = ('The burn test of %s landed after another series or settings were put on show: saved %s, '
                           'not drawn' % (series_label(w.scans), rid))
        else:                                       # not on show and failed: said, not dropped silently
            self.notice = 'The burn test of %s failed: %s' % (series_label(w.scans), err)
        if self.pending:
            self.pending = False
            self.run()
        self.draw()

    def save(self, result, scans, kw):
        """The burn test ``result`` of ``scans`` with keywords ``kw`` into the workbook in the output folder, once
        per series and settings, with its recipe; the window marks the Data dock's rows of ``scans`` (the model's
        ``savedOf``; its ``saved`` names the series on show: I3 of part 2's final review). Returns its id."""
        from lss_core import burn, live, workbook
        recipe = burn.fluorescence_script(scans, **kw)
        key = (tuple(scans), recipe)
        if key in self.saved_keys:
            return self.saved_keys[key]
        kind, its = live.item_for(live.parse(recipe), result, scans)
        wb = workbook.Workbook(self.model.workbook_path())
        same = wb.find_content(workbook.content_key(kind, **its[0]))
        rid = same if same is not None else wb.add_result(kind, recipe=recipe, origin='auto', **its[0])
        if same is None:
            wb.save()
        self.saved_keys[key] = rid
        self.model.savedOf.emit(str(rid), list(scans))
        return rid

    def draw(self):
        from lss_core import burn
        self.fig.clf()
        r = self.result
        if r is None:
            self.summary.setText('')
            text = (str(self.error) if self.error is not None else 'Running…' if self.running else
                    self.notice or 'Choose a series and Run')
            self.status.setText(text)
            message_on(self.fig.add_subplot(111), text)
        else:
            burn.plot(r, self.fig, title='S# %d · fluorescence burn' % r.scan)
            self.summary.setText(r.summary())
            self.status.setText('Running…' if self.running else 'Not saved: %s' % self.error if self.error is not None
                                else 'saved %s' % self.last_saved if self.last_saved else '')
        self.can.draw_idle()


# ---------------------------------------------------------------- Compare
class ComparePage(base.ComparePage):
    """Fluorescence › Compare: the workbook's saved XFNTR ('fluorescence') or EXAFS ('exafs') curves, ticked to
    overlay, with a linear ratio to the first ticked (base.ComparePage); an XFNTR curve against frame, Qz or energy,
    the reader's I or XeRay's, and optionally normalised at Qc (compare.normalise_at)."""

    def __init__(self, model):
        # Set before the base's __init__, whose first refresh calls item_axes and curve.
        self.xkey, self.ykey, self.qc = 'Qz', 'I', None
        self.names = {}                   # rid -> the item's column names
        super().__init__(model, 'fluorescence', label=None, x_label='Qz', ratio='linear', prefix='fluo',
                         title='Fluorescence · Compare')

    def build_more(self):
        box = QGroupBox('Curves')
        box.setObjectName('fluoCompareGroupBox')
        f = QFormLayout(box)
        self.kindCombo = QComboBox()
        self.kindCombo.setObjectName('fluoCompareKindComboBox')
        self.kindCombo.addItem('XFNTR', 'fluorescence')
        self.kindCombo.addItem('EXAFS', 'exafs')
        self.kindCombo.setToolTip('Which saved results are listed: XFNTR curves (the workbook\'s "fluorescence" '
                                  'items, made here or by the MCA tab\'s Save) or EXAFS curves ("exafs")')
        f.addRow('Kind', self.kindCombo)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('fluoCompareXComboBox')
        for text, key in (('Frame', 'frame'), ('Qz', 'Qz'), ('Energy', 'energy')):
            self.xCombo.addItem(text, key)
        self.xCombo.setCurrentIndex(1)
        self.xCombo.setToolTip('What an XFNTR curve is drawn and divided against')
        f.addRow('x', self.xCombo)
        self.yCombo = QComboBox()
        self.yCombo.setObjectName('fluoCompareYComboBox')
        self.yCombo.addItem("Reader's fit", 'I')
        self.yCombo.addItem('XeRay', 'I_xeray')
        self.yCombo.setToolTip('Which intensity: the reader\'s fit (the value exported) or XeRay\'s beside it')
        f.addRow('y', self.yCombo)
        self.qcCheck = QCheckBox('Normalise at Qc')
        self.qcCheck.setObjectName('fluoCompareQcCheckBox')
        self.qcCheck.setToolTip('Each XFNTR curve divided by its value at Qc (linear between the points around it; '
                                'compare.normalise_at), so that only the shapes are compared; x must be Qz. The y '
                                'axis then reads I / I(Qc), without a unit. The error of the value at Qc is '
                                'included (interpolated like it, and counted at Qc itself too, where it is '
                                'correlated: the errors err toward too large there)')
        self.qcEdit = QLineEdit()
        self.qcEdit.setObjectName('fluoCompareQcLineEdit')
        self.qcEdit.setPlaceholderText('Qc (1/Å)')
        self.qcEdit.setToolTip('The critical Qz the curves are normalised at')
        f.addRow(self.qcCheck, self.qcEdit)
        self.cards.insertWidget(0, box)
        for wdg in (self.kindCombo, self.xCombo, self.yCombo):
            wdg.currentIndexChanged.connect(self.options_changed)
        self.qcCheck.toggled.connect(self.options_changed)
        self.qcEdit.editingFinished.connect(self.options_changed)

    def options_changed(self, *_a):
        kind = self.kindCombo.currentData()
        changed = kind != self.kind
        self.kind = kind
        self.xkey, self.ykey = self.xCombo.currentData(), self.yCombo.currentData()
        try:
            qc = float(self.qcEdit.text()) if self.qcCheck.isChecked() else None
        except ValueError:
            qc = None
        self.qc = qc if qc is not None and np.isfinite(qc) else None
        xfntr = self.kind == 'fluorescence'
        for wdg in (self.xCombo, self.yCombo, self.qcCheck, self.qcEdit):
            wdg.setEnabled(xfntr and (wdg not in (self.qcCheck, self.qcEdit) or self.xkey == 'Qz'))
        if changed:
            self.refresh()                # the kind lists other workbook items
        else:
            self.reaxis()                 # only the columns, the normalisation: no new read

    def _want(self):
        if self.kind == 'exafs':
            return ('energy_eV', 'mu', 'mu_err')
        return (self.xkey, self.ykey, 'd' + self.ykey)

    @staticmethod
    def _names(row):
        return [c.strip() for c in str(row.get('columns') or '').split(',') if c.strip()]

    def item_axes(self, row):
        names = self._names(row)
        x, y, _dy = self._want()
        if y not in names:
            return (x if x in names else '', '')
        return (x if x in names else '', '%s / %s(Qc)' % (y, y) if self._normalising() else y)   # I / I(Qc): no unit

    def _normalising(self):
        return self.kind == 'fluorescence' and self.qc is not None and self.xkey == 'Qz'

    def draw(self, *_a):
        super().draw()
        notes = [self.note.text()] if self.note.text() else []
        x, y, _dy = self._want()
        lacking = [e.title() for e in self.shown() if x not in self.names.get(e.rid, []) or
                   y not in self.names.get(e.rid, [])]
        if lacking:
            notes.append('Not drawn, no %s or no %s column: %s' % (x, y, '; '.join(lacking)))
        outside, bare = [], []
        for e in self.shown():
            why = self.normalised_why(e)
            (outside if why == 'outside' else bare if why == 'no error' else []).append(e.title())
        if outside:
            notes.append('Not drawn, Qc outside the curve\'s Qz (or its I there 0): %s' % '; '.join(outside))
        if bare:
            notes.append('No error at Qc (no point with an error on both sides of it), so no error bars: %s'
                         % '; '.join(bare))
        if self.kind == 'fluorescence' and self.qcCheck.isChecked() and self.qc is None:
            notes.append('Qc is not a number (1/Å): not normalised' if self.qcEdit.text().strip() else
                         'Type Qc to normalise')
        self.note.setText('\n'.join(notes))

    def read_more(self, wb):
        self.names = {str(r['id']): self._names(r) for r in wb.results(self.kind)}

    def columns_of(self, e):
        """The (N, 3) x, y, dy of entry ``e`` as saved, in the columns chosen (dy NaN where it has none); empty
        when it lacks x or y."""
        names = self.names.get(e.rid, [])
        d = np.asarray(e.data, float)
        x, y, dy = self._want()
        if x not in names or y not in names:
            return np.empty((0, 3))
        return np.column_stack([d[:, names.index(x)], d[:, names.index(y)],
                                d[:, names.index(dy)] if dy in names else np.full(len(d), np.nan)])

    def curve(self, e):
        c = self.columns_of(e)
        if self._normalising() and len(c):
            from lss_core import compare
            c = compare.normalise_at(c, self.qc)
        return c

    def normalised_why(self, e):
        """What normalising at Qc took from entry ``e``: 'outside' (no I at Qc: Qc outside the points, or I 0
        there; nothing drawn), 'no error' (its errors gone: no point with a finite error on each side of Qc, so the
        error at Qc is not known, compare.normalise_at; M7 of part 2's final review), or ''."""
        raw = self.columns_of(e)
        if not self._normalising() or not len(raw) or not np.any(np.isfinite(raw[:, 1])):
            return ''
        c = self.curve(e)
        if not np.any(np.isfinite(c[:, 1])):
            return 'outside'
        if np.any(np.isfinite(raw[:, 2])) and not np.any(np.isfinite(c[:, 2])):
            return 'no error'
        return ''


PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}
Model = FluoModel       # the registry of expgui/window.py asks every experiment module for Model and PAGES
