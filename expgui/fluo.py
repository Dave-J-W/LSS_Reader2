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


def fluo_job(exp, scans, st, progress=None):
    """The result of ``scans`` of ``exp`` with settings ``st``, in the model's worker thread (base.Worker: only the
    arguments are read, no Qt object touched). XFNTR: Experiment.fluorescence, then, with a range, Fit lines as the
    window runs it and the per-element fits after the sum; EXAFS: Experiment.exafs too. ``progress``: the run's
    lss_core.progress.Progress (Stop)."""
    from lss_core import exafs as exafsmod
    from lss_core import experiment as E
    from lss_core import fitlines, mcameta, procjob
    from lss_core import progress as progressmod
    scans = sorted(int(n) for n in scans)
    mode = mode_of(exp, scans)
    kw = fluo_kwargs(st)
    elements = bool(st.get('elements')) and mode == 'xfntr'
    flu = exp.fluorescence(scans, elements=elements, **kw)
    sp = exp.spectra(scans, st.get('channels'))
    pars = [p for _s, _n, _d, p in sp]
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
    width = E.width_check([d['Vortex'] for _s, _n, d, _p in sp], pars[0]) if pars else ('', None)   # raw counts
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
        stored with the same content is not stored again. Returns the first id, or None."""
        from lss_core import workbook
        r = self.result
        if r is None:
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
        return 'Running… "Stop fitting" ends it'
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
            p.get('Calib', '?'), p.get('Channels') or 'one'))
    return '\n'.join(lines)


class RawPage(QWidget):
    """Fluorescence › Raw data: the spectra of the series on show, per monitor count as Experiment.fluorescence gives
    them (what Fit lines fits), on the eV axis, with the lines of the element chosen and the elastic marked, and each
    spectrum's header values."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoRawPage')
        self.history = None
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


PAGES = {'raw': RawPage}
Model = FluoModel                     # the registry of expgui/window.py asks every experiment module for Model and PAGES
