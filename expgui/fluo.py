"""The experiment layout's Fluorescence experiment, XFNTR and EXAFS, functional (#399, part 2; the owner,
2026-12-10: every experiment of the layout functional, Fluorescence second). Four pages share one model
(``FluoModel``) whose every number is an lss_core call made in its worker thread (expgui/base.py's Worker):

- an XFNTR series: ``Experiment.fluorescence``, then, once the line's range is typed, Fit lines as the main window
  runs it (lss_core.fitlines: the same decisions, the fit in a process of its own that Stop ends at once, the same
  rows, command and notices) and the per-element fits after the sum (#570); its Compare presets tab (#636 §4, the
  MCA fit options as presets) compares presets on the spectra Fit lines fitted, by lss_core.mcacompare;
- energy scans: ``Experiment.exafs`` (the edge's line ± 0.275 keV unless a box is typed);
- Dynamics: ``Experiment.burn_fluorescence`` (the line against time, analysed as every burn test is);
- Compare: the workbook's saved 'fluorescence' and 'exafs' items.

Results are saved once per series and settings into the workbook in the output folder (never beside the data), each
with a recipe lss_core.live remakes. Nothing is fitted or reduced here."""
import dataclasses
import functools
import glob
import logging
import os
import time

import numpy as np
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QGroupBox,
                             QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox,
                             QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from expgui import base
from expgui import divide as _divide
from expgui.base import ExperimentModel, figure_card, left_column, message_on, series_label
from expgui.errors import model_of as errors_model
from views import addendumtip
from views import mcapresettips
from views.mcapresettips import SCAN_TAU_TIP, show_scan_tau

# the short tooltips of the Compare presets button's states (#647); the explanation is in its entry
COMPARE_KEY = 'exp.fluo.presets-compare'
COMPARE_ON = 'Compare the presets ticked on the spectra Fit lines fitted; while it runs it reads "Stop comparing".'
COMPARE_NEEDS = 'Off: Fit lines first, on a file of several elements with "Per element" on; now: %s.'

KINDS = ('xfntr', 'energy', 'burn-fluo')
MCA = 'mca'                       # a run of MCA scans no series took (mca_series): most XFNTR runs
DEFAULTS = dict(window=None, monitor='Monc', monitor_gain=True, per_photon=False, calibration=None, channels=None,
                errors=None, absfac=None, range_ev='', fit_options=None, line_options=None, poisson=True,
                recommended=False, elements=True, exafs_window=None, exafs_fit=False, absorbers='point',
                x='qz', log=True, qc=None, monc_level=None, drift_cut=None)   # #558: EXAFS' level (None: the
# preference's) and the bar's drift cut (ln units; None: the level's own)
DISPLAY_ONLY = ('x', 'log', 'qc')
X_KEYS = ('frame', 'qz', 'energy')
WAIT_RANGE = "Type the line's range (eV) to fit it"
STOPPING = base.STOPPING          # "Stop fitting" pressed, the run not landed yet (M4 of part 2's final review)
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
    kw['errors'] = errors_model(st)          # its own terms and the shared monitor (None: the default)
    kw['absfac'] = st.get('absfac')
    if st.get('monitor_doubt') is not None:      # #621: the monitor rule, run and written into the recipe
        kw['monitor_doubt'] = dict(st['monitor_doubt'])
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
    beams: list = None            # each spectrum's beam energy for the per-element fits (fitlines.pars_beams, #658)
    plan: object = None           # fitlines.Plan
    outcome: object = None        # fitlines.Outcome
    check: dict = None            # the Fit check's state (fitlines.check_base / check_fits)
    check_rows: dict = None       # {x key: the Fit check's rows against that x column} (fitlines.check_x)
    check_strip: bool = False
    elements: object = None       # mcaelements_store.ElementsData
    element_spectra: dict = None  # {element: [spectrum per point]} the per-element fits were made of
    element_dt: dict = None       # {element: [dead-time factor per point]} the per-element fits had
    element_points: list = None   # per spectrum, what the Elements page shows (fitlines.elements_point)
    meta: object = None           # the Element checks' numbers (lss_core.mcameta.element_checks)
    exafs: object = None          # lss_core.exafs.ExafsResult
    exafs_window: tuple = None    # the box it was summed over (keV)
    notices: list = dataclasses.field(default_factory=list)     # (text, level)
    pileup_note: object = None    # lss_core.pileup.RateNote of a busy series (#656), its text among the notices
    scan_tau: object = None       # lss_core.pileup.ScanTau: the scan's own tau (#421), where the correction applied
    waiting: str = ''             # why no fit was made ('' when it was)
    recipe: str = ''
    no_remake: str = ''           # why the rows get no recipe (fitlines.remake_refusal: another model's), or ''
    stopped: bool = False         # the per-element fits were stopped (ELEMENTS_STOPPED): the sum shown, not auto-saved


def compare_wait(task, flu, dt):
    """Compare presets' Worker job (#636 §4): (compare's result, D6's summed rates). The rates are read from the MCA
    files while compare runs in its process (lss_core.mcacompare.result_rates and summed_rates, the window's
    convention: the dead-time factor taken out; None where they cannot be read); then compare's result is waited for
    (procjob's ``task.get``, which raises Cancelled or StopTimedOut as the window's does)."""
    from lss_core import mcacompare
    try:        # D6's axis only: a fault reading the rates never loses the comparison, D6 then says "no summed rate"
        rates, factors = mcacompare.result_rates(flu, dt)
        summed = None if rates is None else mcacompare.summed_rates(rates, factors)
    except Exception:
        summed = None
    return task.get(), summed


def pileup_note(exp, scans, channels=None):
    """The high-rate note of ``scans`` (#656): lss_core.pileup.note_for_spectra of their MCA files' per-element data,
    every point, the elements ``channels`` (None: all), as the main window's (MainWindow.updateMcaPileupNote); None
    below the note's rate, or where a file cannot be read per element (that file's spectra are read as a sum)."""
    from lss_core import mcaelements, pileup
    name = os.path.basename(exp.specfile)
    try:
        many = [mcaelements.read(os.path.join(exp.mca_folder, '%s_%d_mca' % (name, n))) for n in scans]
        return pileup.note_for_spectra(many, elements=list(channels) if channels else None)
    except (OSError, ValueError, IndexError, KeyError):
        return None


def scan_tau_of(efit, pu):
    """The scan's own pile-up tau (lss_core.pileup.scan_tau_for_fit, #421's per-scan check) from the per-element fit
    ``efit`` as the fit code made it and the correction ``pu`` (its rates, the detector elements of their columns,
    its tau and error), as the main window's Fit lines reads it (MainWindow.mcaScanTauRead); None where it cannot
    be read. The same words in both windows: ``ScanTau.text``."""
    from lss_core import pileup as pileup_mod
    try:
        return pileup_mod.scan_tau_for_fit(efit, pu.rates, list(pu.elements), tau_s=pu.tau_s,
                                           sigma_tau_s=pu.sigma_tau_s, rate_noise=pu.rate_noise,   # #727
                                           times_s=getattr(pu, 'times_s', None))                   # #728
    except (ValueError, IndexError, KeyError, TypeError):
        logging.getLogger(__name__).info("Fluorescence: the scan's own pile-up tau was not read", exc_info=True)
        return None


def exafs_kwargs(st):
    """Experiment.exafs' keywords from the settings ``st``, as the job calls it and the recipe writes them (and as
    ``FluoModel.recut`` writes the recipe of a result cut again): the monitor rule of the preference (#621) and,
    only when set, the level and the bar's drift cut (#558), so that a recipe at the defaults keeps its text."""
    ekw = dict(channels=st.get('channels'), monitor=st.get('monitor'), monitor_gain=st.get('monitor_gain'),
               absorbers=st.get('absorbers'), errors=errors_model(st))
    if st.get('monitor_doubt') is not None:  # #621: the preference's rule (EXAFS took the defaults before)
        ekw['monitor_doubt'] = dict(st['monitor_doubt'])
    for k in ('monc_level', 'drift_cut'):
        if st.get(k) is not None:
            ekw[k] = st[k]
    # #921, #933, #936: I0 is what every experiment divides by, and the absorbers (absfac 1: kept in); the object
    # itself where the SDD/Vortex tab or per photon's dark rate is away from its default
    return _divide.apply(ekw, st.get('divide'))


# the layout writes the sum's rows under every main result (the review's S5 of #739 step 9: a fix; Combined as the
# layout's rows waits for the move to the layout, #795)
LAYOUT_WRITES_THE_SUM = "the Experiment layout writes the sum's rows; Combined is written by the main window's Fit lines"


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
    if mode == 'exafs':
        kw.pop('monitor_doubt', None)            # EXAFS takes the rule in Experiment.exafs below (its own witness)
    kw = _divide.apply(kw, st.get('divide'))     # #921, #936: the global normalisation, EXAFS no exception
    flu = exp.fluorescence(scans, elements=elements, **kw)
    sp = exp.spectra(scans, st.get('channels'))
    rep = getattr(flu, 'doubt', None)            # #621: the spectra the monitor rule left out, out of the list too
    if rep is not None and rep.left_out():
        gone = set(rep.left_out())
        sp = [e for e in sp if (int(e[0]), int(e[1]) - 1) not in gone]
    pars = [p for _s, _n, _d, p in sp]
    if progress is not None:
        progress.check()                         # a Stop while the spectra were read: nothing fitted
    out = FluoResult(mode=mode, scans=scans, flu=flu, pars=pars, ids=[(int(s), int(n)) for s, n, _d, _p in sp],
                     monc=[_num(d.get('Monc')) for _s, _n, d, _p in sp])
    out.notices += base.ExperimentModel.doubt_notices(rep)
    out.pileup_note = pileup_note(exp, scans, st.get('channels'))
    if out.pileup_note is not None:
        out.notices.append((out.pileup_note.text, 'warning'))
    wls = [(s, exp.scans[s].parameters.get('Wavelength')) for s, _n, _d, _p in sp]
    ofs = [s for s, _n, _d, _p in sp]
    datas = [d for _s, _n, d, _p in sp]
    moves = {s: fitlines.energy_moves([p.get('Energy') if isinstance(p, dict) else None
                                       for p, t in zip(pars, ofs) if t == s]) for s in set(ofs)}
    out.beam = fitlines.beam_energy([p.get('Energy') if isinstance(p, dict) else None for p in pars], wls,
                                    lambda k: [fitlines.spectrum_part(datas[k], pars[k])],
                                    [moves[s] for s in ofs])               # #658: a stale #Energy, as the window
    out.beams = fitlines.pars_beams(pars, [w for _s, w in wls], datas, ofs)   # #642, #658: the per-element fits'
    frames = list(range(len(flu.spectra)))
    qz = [_qz(p) for p in pars]
    if mode == 'exafs':
        ekw = exafs_kwargs(st)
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
    pu, pwords, parg = fitlines.pileup_for_result(flu, lopt)     # #421: the window's switch, its files corrected
    if pwords:
        out.notices.append((pwords, 'warning'))
    plan = fitlines.plan([np.asarray(s, float) for s in flu.spectra], pars, options,
                         typed_range=st.get('range_ev') or '', line_opts=lopt, poisson=st.get('poisson', True),
                         beam=out.beam, recommended=bool(st.get('recommended')), width=width,
                         elements_extra=st.get('elements_extra') or {}, preset=st.get('preset'), pileup=pu,
                         element_rates=fitlines.result_rates(flu))       # #739 width law C: the window's rates
    out.plan = plan
    out.notices += plan.notices
    # #739 step 9: the one entry's two halves (fitcore.model), as the window: the sum (fitlines.run), then the
    # elements and the main result (fitlines.run_elements, or fitlines.name_main where no element is fitted). The
    # elements' inputs are made first: under 'per-element' and 'fit-lines' the first half fits them too
    inputs = fitlines.elements_inputs(flu) if elements else None
    eopts = fitlines.elements_options(plan, inputs[1], out.beams) if inputs is not None else None   # #642, #658
    try:
        if inputs is not None and plan.fits_elements_first():
            both = fitlines.run(plan, progress, inputs[0], eopts)
        else:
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
    if parg is not None:
        flu.apply_pileup(parg)          # #421: the rows, limits and width error as the outcome's; _flu_pileup.txt on save
    flu.command = oc.command
    flu.preset = oc.lines_fit.get('preset')          # #636: _flu.txt's second header line, as the window's
    if both.get('main_asked') == 'combined':         # the review's S5: the layout writes the sum's rows, and says so
        flu.main = fitlines.main_line(both, 'sum', LAYOUT_WRITES_THE_SUM)
        out.notices.append(('Fit lines: Combined is asked as the main result, but %s.' % LAYOUT_WRITES_THE_SUM,
                            'warning'))
    out.recipe = fitlines.fluorescence_recipe(scans, kw, oc.lines_fit)
    out.no_remake = fitlines.remake_refusal(oc.lines_fit)     # the review's B2: saved without a recipe
    if out.no_remake:
        out.notices.append(('Fit lines: %s: these rows are saved without a recipe, so Live does not remake them.'
                            % out.no_remake, 'info'))

    def partner(pl, half, fwhm, centre):
        try:
            return fitlines.partner_areas(plan.data, pl, half, fwhm, centre, oc.lines_fit, plan.options)
        except fitlines.FAILURES:
            return None
    if inputs is None:
        fitlines.name_main(both, plan, plan.data)
    out.check = fitlines.check_fits(st0, oc.each, oc.j, flu.rows, X_KEYS.index('qz'), 0.3, partner,
                                    target=oc.lines_fit.get('target'),      # #738 A2: Target's partner
                                    sum_dips=oc.sum_dips)      # #762's follow-up: panel (a)'s note
    if out.check.get('rows') is not None:       # each x column the page may draw against, made here (display only)
        out.check_rows = {x: fitlines.check_x(dict(rows=dict(out.check['rows'])), flu.rows, i)['rows']
                          for i, x in enumerate(X_KEYS)}
    if inputs is None:
        return out
    out.notices.append((fitlines.ELEMENTS_START % len(inputs[0]), 'info'))
    try:
        efit = fitlines.run_elements(inputs[0], plan.data, eopts, both, progress)     # #739 step 9: names the main
    except progressmod.Cancelled:
        out.notices.append((fitlines.ELEMENTS_STOPPED, 'info'))
        out.stopped = True
        return out
    except (procjob.JobFailed,) + fitlines.FAILURES as e:
        out.notices.append((fitlines.elements_failed_text(e), 'warning'))
        return out
    _total, d, notice = fitlines.elements_rows(efit, frames, pars, pileup=plan.pileup)
    if notice:
        out.notices.append((notice, 'warning'))
    if d is not None and plan.pileup is not None:
        out.scan_tau = scan_tau_of(efit, plan.pileup)         # #421: before the correction's factors, as the fit made it
        if out.scan_tau is not None and out.scan_tau.flagged:
            out.notices.append(('Fit lines, pile-up: ' + out.scan_tau.text, 'warning'))
    if d is not None:
        d.key = fitlines.elements_key(exp.specfile, scans, flu)
        out.elements, out.element_spectra = d, inputs[0]
        out.element_dt = inputs[1]
        out.element_points = [fitlines.elements_point(d, i, {e: sp[i] for e, sp in inputs[0].items()
                                                             if sp[i] is not None}, out.check_strip)
                              for i in range(len(frames))]
        out.meta = mcameta.element_checks(d, np.asarray(flu.rows, float))
        said = fitlines.elements_recommended_notice(both) if plan.recommended else ''
        if said:                                     # the review's M2: not where the engine ran both
            out.notices.append((said, 'info'))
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


def current_fit_settings(p):
    """Fit lines' settings as the preferences ``p`` hold them (the main window's Fit setup sub-tab writes them, #738):
    the FitOptions, the line options, Poisson or data weights, the recommender, the per-element fits, and the preset
    with its per-element share. The Experiment layout takes them for each new file (``FluoModel.reset_file``)."""
    from lss_core import fitlines
    from lss_core import mcapresets
    kept = p.get('mca_preset')           # the window's fit preset (#636): the per-element fits' share of it
    pre = mcapresets.validate(kept)[0] if isinstance(kept, dict) else mcapresets.from_legacy(
        p.get('mca_fit'), p.get('mca_line_options'))       # as the window starts (mcaPresetInitial)
    extra = mcapresets.to_legacy(pre)[2] if pre else {}
    return dict(fit_options=fitlines.options_from_saved(p.get('mca_fit'), fitlines.DEFAULT_OPTIONS)[0],
                line_options=fitlines.line_options(p), poisson=fitlines.poisson(p),
                recommended=bool(p.get('mca_fit_recommended', False)), elements=bool(p.get('mca_elements', True)),
                elements_extra=extra, preset=pre)


class FluoModel(ExperimentModel):
    """The Fluorescence experiment's state, shared by its four pages."""

    KINDS = KINDS
    NAME = 'fluorescence'
    DEFAULTS = DEFAULTS
    DISPLAY_ONLY = DISPLAY_ONLY
    PROGRESS = True                       # Fit lines' Stop
    MONITOR_DOUBT = True                  # #621: XFNTR's sums and fits and EXAFS take the monitor rule

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does, then list its runs of MCA scans no series took
        (``mca_series``) after the routed series."""
        super().open(spec, out_dir, series, exp=exp)
        self.series += mca_series(self.exp, series or [])
        self.seriesChanged.emit()

    def reset_file(self):
        """Another file: Fit lines' options as the preferences hold them now (the main window's: Fit options, line
        options, data weights, the recommender, the per-element fits), no range typed, the default EXAFS box."""
        from lss_core import preferences
        self.settings.update(range_ev='', exafs_window=None, **current_fit_settings(preferences.load()))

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

    def kept_after_stop(self, out):
        """The one result kept after a Stop (base's Stop layer): the sum whose per-element fits were stopped
        (``FluoResult.stopped``), shown but not auto-saved (``save``)."""
        return bool(getattr(out, 'stopped', False))

    def select(self, scans, label=None):
        """base's ``select``; a dragged cut belongs to the series it was dragged on, so another series starts at its
        level's own cut (``drift_cut`` None). The level chosen stays: it is a rule, not a reading of one scan."""
        if sorted(int(n) for n in scans) != self.scans and self.settings.get('drift_cut') is not None:
            self.settings['drift_cut'] = None
        super().select(scans, label)

    def recut(self, monc_level, drift_cut):
        """EXAFS' level and the bar's cut changed (#558): ``monc_level`` (0 to 3; None: the preference's) and
        ``drift_cut`` (ln units; None: the level's own). The curve on show is cut again without reading the scans
        (``ExafsResult.recut``, the core's: the rows a fresh ``Experiment.exafs`` at these settings gives), its
        recipe written again (``exafs.script_line`` with the new ``monc_level=`` and ``drift_cut=``, so that a save
        remakes exactly the rows shown), ``settings``, ``made_settings`` and ``made_with`` set so that ``current()``
        stays True, saved as a reduce is (the auto-save, once per scans and settings), and the pages redrawn.
        A result that cannot be cut again (merged, no doubt, not made with the settings on show, or a run in flight)
        goes through ``change`` and is reduced again. Returns whether it was cut in place."""
        from lss_core import exafs as exafsmod
        from lss_core import monitordoubt as md
        r = self.result
        self.follow_monitor_doubt()               # the preference as a reduce would read it now (it may have moved)
        e = getattr(r, 'exafs', None)
        if (r is None or r.mode != 'exafs' or e is None or e.merged or e.doubt is None or self.running
                or self.made_settings is None or not self.current()):
            was = self.running
            self.change(monc_level=monc_level, drift_cut=drift_cut)
            # change reduces only on a difference; the preference followed above may already be the change (a drag let
            # go where it started after the preference moved): then reduce here, once, or queue it behind a run
            # already in flight, but never a second run behind the one change started (#558 review)
            if not self.current() and (not self.running or (was and not self.pending)):
                self.reduce()
            return False
        st = dict(self.made_settings, monc_level=monc_level, drift_cut=drift_cut)
        level = monc_level if monc_level is not None else md.as_settings(st.get('monitor_doubt')).level
        old = {str(n) for n in (e.notes or [])}
        r.exafs = e.recut(level, drift_cut)
        r.notices = [n for n in r.notices if n[0] not in old] + [(str(n), 'info') for n in (r.exafs.notes or [])]
        r.recipe = exafsmod.script_line(r.scans, r.exafs_window, fitted=bool(st.get('exafs_fit')), **exafs_kwargs(st))
        self.settings.update(monc_level=monc_level, drift_cut=drift_cut)
        self.made_settings = st
        self.made_with = (tuple(self.scans), self.settings_key())
        self.error = None
        self.settingsChanged.emit()
        self.reduced.emit()
        done = (tuple(self.scans), self.made_with[1])
        if self.auto_save and not self.pending and done not in self.saved_keys:
            try:
                rid = self.save(auto=True, settings=st)
                if rid is not None:
                    self.saved_keys[done] = rid
            except Exception as ex:               # noqa: BLE001 (said on the page)
                self.error = ex
                self.reduced.emit()
        return True

    # ---- saving
    def how_made(self):
        """How the result on show was made (#961 rows 2 and 6): the model's, its monitor rule's report being the
        fluorescence's or the EXAFS's inside the result (``core``)."""
        from . import madewith
        made = madewith.of_model(self)
        r = self.result
        if made and r is not None:
            made['core'] = r.exafs if r.mode == 'exafs' else r.flu
        return made

    def result_provenance(self):
        """The EXAFS curve's provenance, else XFNTR's (#961 row 6, as ``ReducePage.export_provenance``)."""
        r = self.result
        if r is None:
            return None
        return getattr(r.exafs if r.mode == 'exafs' else r.flu, 'provenance', None)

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
        out = [(kind, dict(its[0], recipe='' if r.no_remake else r.recipe))]     # B2: another model's rows
        if r.elements is not None:
            out.append(('fluorescence elements', fitlines.elements_item(r.elements, r.scans, r.flu.command,
                                                                         getattr(r.plan, 'elements_extra', None),
                                                                         preset=getattr(r.plan, 'preset', None))))
        return out

    # base.ExperimentModel.save writes ``items`` into the workbook in the output folder (once per scans and settings
    # with ``auto``, an item already stored with the same content not stored again); what Fluorescence saves
    # differently are its three hooks below.
    def saves_nothing(self, auto):
        """A sum whose per-element fits were stopped (``stopped``) is saved by Save alone (base's save hook)."""
        return bool(auto and self.result.stopped)

    def auto_waits(self):
        """An auto-save saves only a fitted XFNTR result or an EXAFS curve: sums waiting for a range are saved by Save
        alone (base's save hook)."""
        r = self.result
        return r.mode == 'xfntr' and (r.outcome is None or r.outcome.empty)

    def records_key(self):
        """A stopped sum's save is not recorded under its key, so that the next full reduce with the same settings
        saves the elements by itself (M3 of Task 5's review; base's save hook)."""
        return not self.result.stopped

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
        if st.get('monc_level') is not None:
            bits[-1] += ', level %d' % st['monc_level']
        if st.get('drift_cut') is not None:
            bits[-1] += ', drift cut ±%.3g %%' % (100.0 * st['drift_cut'])
    else:
        # #961: the normalisation from both badges; it said "/ Monc" (the page's own monitor key) under Monp too
        known = _divide.monp_gain_known(getattr(model, 'exp', None))
        bits.append('Experiment.fluorescence, %s%s' % (_divide.frame_label(st.get('divide'), 'fluorescence',
                                                                           gain_known=known),
                                                       ', Fit lines %s eV' % st['range_ev']
                                                       if str(st.get('range_ev') or '').strip() else ''))
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- the Input group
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
        self.shown = 0
        self.markers = []
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Raw data', 'The MCA spectra of the series on show, per monitor '
                                 'count (Experiment.fluorescence), as Fit lines fits them')
        box = QGroupBox('Show')
        f = QFormLayout(box)
        from lss_core.fitcore import xrf_lines
        self.element = QComboBox()
        self.element.setObjectName('fluoRawElementComboBox')
        self.element.addItem('No lines', '')
        self.element.addItem('Scatter only', 'scatter')
        for name in xrf_lines.elements():
            self.element.addItem(name, name)
        addendumtip.tip(self.element, 'Marks where an element\'s lines and the scatter peaks fall on the spectra; '
                        'display only.', 'mca.lines')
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
        addendumtip.tip(self.facts, 'Each spectrum\'s header values, as the MCA file and the SPEC file give them.',
                        'exp.fluo.raw-facts')
        lv.addWidget(self.facts)
        self.status = QLabel('')
        self.status.setObjectName('fluoRawStatusLabel')
        self.status.setWordWrap(True)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        from views.spectra import SpectraPanel
        self.panel = SpectraPanel(self, name='fluoRawSpectra', plot_key='fluo_raw', save_image=False)   # #795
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
class ReducePage(base.ExportsOnShow, QWidget):
    """Fluorescence › Reduce & fit: an XFNTR series' line by Fit lines (the main window's, lss_core.fitlines) with
    its Fit check, Elements and Element checks and I(Qz); for energy scans, the EXAFS curve (Task 7's panel). Save;
    File › Export… writes the result on show (``export_to``, the model's ``export``; the page's Export… moved
    there, #795)."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('fluoReducePage')
        self.typed_error = ''          # a Range or Box typed that could not be read: said until one is read
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Reduce & fit', 'XFNTR: each spectrum\'s line by Fit lines (the '
                                 'main window\'s); energy scans: the EXAFS curve (Experiment.exafs)')
        lv.addWidget(self._fit_box())
        self.exafsBox = self._exafs_box()
        lv.addWidget(self.exafsBox)
        self.notices = QListWidget()
        self.notices.setObjectName('fluoNoticesList')
        self.notices.setMinimumHeight(120)
        self.notices.setWordWrap(True)
        addendumtip.tip(self.notices, 'What Fit lines said of this series, in the order said.', 'exp.fluo.notices')
        lv.addWidget(self.notices)
        row = QHBoxLayout()
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('fluoSavePushButton')
        self.saveButton.setToolTip('Save the result on show into the workbook in the output folder, with its recipe '
                                   '(a fitted result is saved by itself once per series and settings)')
        row.addWidget(self.saveButton)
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
        self.compare = self.compareFor = self.compareRun = None    # Compare presets (#636 §4): kept in memory only
        self.comparePicks = []
        h.addWidget(scroll)
        self.stack = QStackedWidget()
        self.stack.setObjectName('fluoReduceStack')
        self.stack.addWidget(self._xfntr_view())
        self.stack.addWidget(self._exafs_view())
        h.addWidget(self.stack, 1)
        self.saveButton.clicked.connect(self.save)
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
        addendumtip.tip(self.recommendedCheck, 'Fit lines with the method the rule table chooses from the '
                        'conditions; off: the reader\'s fit.', 'prefs.mca-fit-recommended')
        f.addRow(self.recommendedCheck)
        self.elementsCheck = QCheckBox('Per element')
        self.elementsCheck.setObjectName('fluoElementsCheckBox')
        addendumtip.tip(self.elementsCheck, 'After the sum, each detector element\'s line fitted on its own, on a '
                        'file of several elements.', 'prefs.per-element-fits')
        f.addRow(self.elementsCheck)
        self.scanTauLabel = QLabel('')          # #421: the scan's own pile-up tau, beside the correction (hidden until read)
        self.scanTauLabel.setObjectName('fluoPileupScanTauLabel')
        self.scanTauLabel.setWordWrap(True)
        addendumtip.tip(self.scanTauLabel, *SCAN_TAU_TIP)
        self.scanTauLabel.hide()
        f.addRow(self.scanTauLabel)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('fluoXComboBox')
        for text, key in (('Frame', 'frame'), ('Qz', 'qz'), ('Energy', 'energy')):
            self.xCombo.addItem(text, key)
        self.xCombo.setToolTip('What I is drawn against, and the x column Export writes (display: no number changes)')
        f.addRow('x', self.xCombo)
        self.fitButton = QPushButton('Fit lines')
        self.fitButton.setObjectName('fluoFitPushButton')
        addendumtip.tip(self.fitButton, 'Fit the series again with the settings on show; while it runs it reads '
                        '"Stop fitting".', 'mca.fit-lines')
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
        addendumtip.tip(self.boxEdit, 'The energies (keV, lo:hi) the line\'s counts are summed over; empty: the '
                        'nearest edge\'s line ± 0.275 keV.', 'exp.fluo.exafs-box')
        f.addRow('Box (keV)', self.boxEdit)
        self.fittedCheck = QCheckBox('Fit each point')
        self.fittedCheck.setObjectName('fluoExafsFittedCheckBox')
        self.fittedCheck.setToolTip('Each point\'s line fitted (Fit lines, lss_core.exafs.fitted) instead of summed '
                                    'over the box; slower')
        f.addRow(self.fittedCheck)
        self.levelCombo = QComboBox()
        self.levelCombo.setObjectName('fluoExafsLevelComboBox')
        addendumtip.tip(self.levelCombo, 'Which points the monitor rule leaves out: the preference\'s level, or one '
                        'of the four levels.', 'exp.fluo.exafs-level')
        f.addRow('Points left out', self.levelCombo)
        self.fill_levels()
        self.boxEdit.editingFinished.connect(self.box_typed)
        self.fittedCheck.toggled.connect(lambda on: self.model.change(exafs_fit=bool(on)))
        self.levelCombo.currentIndexChanged.connect(self.level_picked)
        return box

    def preference_level(self):
        """The level the preference ``monitor_doubt`` gives (lss_core.preferences), what the first item of the level
        box follows."""
        from lss_core import monitordoubt as md
        from lss_core import preferences
        try:
            return md.as_settings(preferences.monitor_doubt()).level
        except Exception:                           # noqa: BLE001 (a preference that cannot be read: the default)
            return md.LEVEL

    def fill_levels(self):
        """The level box's items: 'Preference (level N)' (data None: the preference's level, ``monc_level`` None),
        then the four levels of ``exafs.MONC_LEVELS`` (data their number); the choice kept."""
        from lss_core import exafs as exafsmod
        now = self.levelCombo.currentData() if self.levelCombo.count() else None
        self.levelCombo.blockSignals(True)
        self.levelCombo.clear()
        self.levelCombo.addItem('Preference (level %d)' % self.preference_level(), None)
        for k, v in sorted(exafsmod.MONC_LEVELS.items()):
            self.levelCombo.addItem('%d %s' % (k, v['name']), k)
        self.levelCombo.setCurrentIndex(max(self.levelCombo.findData(now), 0) if now is not None else 0)
        self.levelCombo.blockSignals(False)

    def level_picked(self, _i=None):
        """Another level chosen: the curve cut again at it, without reading the scans (``FluoModel.recut``); the
        bar goes back to the level's own cut."""
        self.model.recut(self.levelCombo.currentData(), None)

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
        self.pick.setToolTip('The spectrum the Fit check\'s (b), the Elements page and Compare presets\' D1 and D7 '
                             'show, counted from 0 in the order of the series')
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
        addendumtip.tip(c2, 'The fit checked four ways: the summed fit, one fit with its pulls, the result, and the '
                        'partner line\'s ratio.', 'exp.fluo.check-card')
        self.tabs.addTab(c2, 'Fit check')
        self.elementsTab, self.figE, self.canE = figure_card('Elements at this spectrum', height=420,
                                                                 tip='Each element at the spectrum picked.')
        self.elementsTab.setObjectName('fluoElementsCard')
        addendumtip.tip(self.elementsTab, 'The seven detector elements and the sum at the spectrum picked, each '
                        'with its fit and pulls.', 'exp.fluo.elements-card')
        self.tabs.addTab(self.elementsTab, 'Elements')
        self.metaTab = QWidget()
        mv = QVBoxLayout(self.metaTab)
        mv.setContentsMargins(0, 0, 0, 0)
        self.metaCombo = QComboBox()
        self.metaCombo.setObjectName('fluoMetaComboBox')
        for p in metaview.ELEMENT_CHECKS:
            self.metaCombo.addItem(p.name)
        addendumtip.tip(self.metaCombo, 'The Element checks page drawn: the elements against the sum, or whether '
                        'the sum loses anything.', 'exp.fluo.meta-page')
        mv.addWidget(self.metaCombo)
        from views import mcacompare as cview
        self.metaPreset = QComboBox()
        self.metaPreset.setObjectName('fluoMetaPresetComboBox')
        self.metaPreset.addItem(cview.SELECTOR_FIT_LINES, None)
        addendumtip.tip(self.metaPreset, 'Whose per-element fits the Element checks pages read: Fit lines\' own, or '
                        'a compared preset\'s.', 'exp.fluo.meta-preset')
        mv.addWidget(self.metaPreset)
        c3, self.figM, self.canM = figure_card(metaview.NAME, height=380)
        c3.setObjectName('fluoMetaCard')
        addendumtip.tip(c3, 'Two pages that check the per-element fits against the sum, along the scan.',
                        'exp.fluo.meta-card')
        mv.addWidget(c3, 1)
        self.tabs.addTab(self.metaTab, metaview.NAME)
        self.compareTab = QWidget()
        xv = QVBoxLayout(self.compareTab)
        xv.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.comparePages = QComboBox()
        self.comparePages.setObjectName('fluoComparePageComboBox')
        for k, p in enumerate(cview.COMPARE):
            self.comparePages.addItem(p.name)
            self.comparePages.setItemData(k, p.item_tip(), Qt.ToolTipRole)
        addendumtip.tip(self.comparePages, 'The Compare presets page drawn, D1 to D9; each item\'s tooltip says what '
                        'it shows.', 'exp.fluo.presets-page')
        self.compareList = QListWidget()
        self.compareList.setObjectName('fluoComparePresetsListWidget')
        self.compareList.setSelectionMode(QAbstractItemView.MultiSelection)
        self.compareList.setFixedHeight(4 * self.compareList.fontMetrics().height() + 10)   # four rows, a fixed size
        addendumtip.tip(self.compareList, 'The presets to compare: tick several, one colour each; each item\'s '
                        'tooltip says what it is.', 'exp.fluo.presets-list')
        self.compareRef = QComboBox()
        self.compareRef.setObjectName('fluoCompareReferenceComboBox')
        addendumtip.tip(self.compareRef, 'The preset the others are measured against; at first the one in use.',
                        'exp.fluo.presets-reference')
        self.compareButton = QPushButton('Compare')
        self.compareButton.setObjectName('fluoComparePushButton')
        for wdg in (self.comparePages, self.compareList, self.compareRef, self.compareButton):
            row.addWidget(wdg)
        row.addStretch(1)
        xv.addLayout(row)
        import flowrow                    # wraps on a narrow page, so the Data dock can be wide (the owner, 12-23)
        flowrow.wrap_row(row, 'fluoCompareControlsRow')
        c4, self.figX, self.canX = figure_card(cview.NAME, height=420)
        c4.setObjectName('fluoCompareCard')
        addendumtip.tip(c4, 'Nine pages that compare the presets picked, on the spectra Fit lines fitted, one '
                        'colour each.', 'exp.fluo.presets-card')       # no "To workbook" here
        xv.addWidget(c4, 1)
        self.tabs.addTab(self.compareTab, cview.NAME)
        v.addWidget(self.tabs, 1)
        # what draws each tab, in the tabs' order; ``stale``: tabs not drawn since the result or a choice changed
        self.tab_draws = (self.draw_curve, self.draw_check, self.draw_elements, self.draw_meta, self.draw_compare)
        self.stale = set(range(len(self.tab_draws)))
        self.pick.valueChanged.connect(self.draw_xfntr)
        self.metaCombo.currentIndexChanged.connect(self.draw_meta)
        self.tabs.currentChanged.connect(self.draw_tab)
        self.comparePages.currentIndexChanged.connect(lambda _k: self.redraw_tab(4))
        self.compareList.itemSelectionChanged.connect(self.compare_picked)
        self.compareRef.currentIndexChanged.connect(lambda _k: self.compare_state())
        self.compareButton.clicked.connect(self.compare_clicked)
        self.metaPreset.currentIndexChanged.connect(lambda _k: self.redraw_tab(3))
        self.canX.mpl_connect('motion_notify_event', self.compare_hover)
        self.fill_compare()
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
        c3, self.figDoubt, self.canDoubt = figure_card('Doubtful points', height=220,
                                                       tip='The drift of the elastic over the monitor.')
        c3.setObjectName('fluoExafsDoubtCard')
        addendumtip.tip(c3, 'Each point\'s drift (the elastic scatter over the monitor, against its line) with the '
                        'bar you drag to set the cut.', 'exp.fluo.exafs-doubt')
        row = QHBoxLayout()
        self.doubtCutLabel = QLabel('')
        self.doubtCutLabel.setObjectName('fluoExafsDoubtCutLabel')
        self.doubtCutLabel.setWordWrap(True)
        addendumtip.tip(self.doubtCutLabel, 'The drift cut now in force, in per cent, and whether the bar set it.',
                        'exp.fluo.exafs-doubt-cut')
        row.addWidget(self.doubtCutLabel, 1)
        self.doubtResetButton = QPushButton('Reset')
        self.doubtResetButton.setObjectName('fluoExafsDoubtResetButton')
        addendumtip.tip(self.doubtResetButton, 'Put the bar back to the level\'s own cut.', 'exp.fluo.exafs-doubt-reset')
        row.addWidget(self.doubtResetButton)
        c3.layout().insertLayout(1, row)
        v.addWidget(c3, 2)
        self.drag = None            # the bar being dragged: its axes and the cut (ln units) it stands at
        self.bar_lines = []         # the two lines of the bar, at +cut and -cut (per cent)
        self.axDoubt = None
        self.doubt_top = None       # the doubt card's y limit (per cent), kept while the bar is dragged
        self.canDoubt.mpl_connect('button_press_event', self.bar_pressed)
        self.canDoubt.mpl_connect('motion_notify_event', self.bar_moved)
        self.canDoubt.mpl_connect('button_release_event', self.bar_released)
        self.doubtResetButton.clicked.connect(self.bar_reset)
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
        lv = st.get('monc_level')
        self.levelCombo.blockSignals(True)
        self.levelCombo.setItemText(0, 'Preference (level %d)' % self.preference_level())
        self.levelCombo.setCurrentIndex(0 if lv is None else max(self.levelCombo.findData(lv), 0))
        self.levelCombo.blockSignals(False)
        self.fill_compare()                # the preset in force may have changed (another file): the list follows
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

    # ---- File › Export… (base.ExportsOnShow)
    def has_export(self):
        """A result on show with something to write: an EXAFS result waiting for its curve has none."""
        r = self.model.result
        return r is not None and (r.mode != 'exafs' or r.exafs is not None)

    def export_what(self):
        r = self.model.result
        return ('the EXAFS curve (_exafs.txt)' if r is not None and r.mode == 'exafs' else
                'XFNTR (_flu.txt and its companions)')

    def export_provenance(self):
        """The provenance of what is written (#938): the EXAFS curve's, else XFNTR's (its per-element files are of the
        same spectra)."""
        r = self.model.result
        if r is None:
            return None
        return getattr(r.exafs if r.mode == 'exafs' else r.flu, 'provenance', None)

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
        self.status.setText(self.typed_error or status_text(m))
        self.prov.setText(provenance(m))
        show_scan_tau(self.scanTauLabel, getattr(r, 'scan_tau', None))
        self.notices.clear()
        note = getattr(r, 'pileup_note', None)
        for text, _level in (r.notices if r is not None else []):
            it = QListWidgetItem(text)
            it.setToolTip(note.tooltip if note is not None and text == note.text else text)   # #656: its why
            self.notices.addItem(it)
        self.compare_state()               # a new result: Compare presets' button and Element checks' selector follow
        self.fill_meta_presets()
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

    def meta_state(self):
        """Element checks' state: of Fit lines' per-element fits (made in the job), or of the preset chosen in the
        selector (lss_core.mcacompare.elements_data_of) while its comparison is of the result on show."""
        from lss_core import mcacompare, mcameta
        from views import mcameta as metaview
        r = self.model.result
        xkey = {'frame': 'frame', 'qz': 'q', 'energy': 'energy'}[self.model.settings.get('x', 'qz')]
        xlabel = metaview.XLABELS[xkey]
        chosen = self.metaPreset.currentData()
        if chosen is not None:              # a compared preset's per-element fits (#636 §4), display only
            cd = self.compare if (self.compare is not None and self.compareFor is r) else None
            if cd is None or chosen not in cd.names:      # the window's words (views.mcacompare.stale_why)
                from views import mcacompare as cview
                other = self.compare is not None and self.compareFor is not r
                return dict(meta=None, xkey=xkey, xlabel=xlabel, method='',
                            why=cview.stale_why(cview.OTHER_RESULT if other else ''))
            d = mcacompare.elements_data_of(cd, chosen, cd.x.get('q'), cd.x.get('energy'),
                                            pileup=getattr(r.plan, 'pileup', None))     # #421: as r.flu.rows'
            if d is None:
                return dict(meta=None, xkey=xkey, xlabel=xlabel, method='',
                            why='preset "%s" has no per-element fit in the comparison' % chosen)
            meta = mcameta.element_checks(d, np.asarray(r.flu.rows, float))
            xkey, xlabel = metaview.x_axis(meta, xkey)
            return dict(meta=meta, xkey=xkey, xlabel=xlabel, why='',
                        method='preset "%s" (lss_core.fitcore.presets.compare)' % chosen)
        d = r.elements if r is not None else None
        meta = r.meta if d is not None else None          # lss_core.mcameta.element_checks, made in the job
        if meta is not None:
            xkey, xlabel = metaview.x_axis(meta, xkey)
        return dict(meta=meta, xkey=xkey, xlabel=xlabel, method=d.method if d is not None else '', why='')

    def draw_meta(self, *_a):
        from views import mcameta as metaview
        self.figM.clf()
        layout = metaview.ELEMENT_CHECKS[max(self.metaCombo.currentIndex(), 0)]
        st = self.meta_state()
        text = metaview.message(st)
        if text:
            message_on(self.figM.add_subplot(111), text)
        else:
            layout.draw(layout.build(self.figM), st)
        self.canM.draw_idle()

    def redraw_tab(self, k):
        """Tab ``k`` to be drawn again: now if on show, else when it is shown."""
        self.stale.add(k)
        self.draw_tab()

    # ---- Compare presets (#636 §4: the MCA tab's sub-tab, MainWindow.makeMcaComparePage, on this page)
    def compare_choices(self):
        """(the presets offered, the in-use one's name): lss_core.mcacompare.choices of the preset in force (the
        settings' 'preset', else the built-in the window starts with) and the user's presets (the preference
        'mca_presets')."""
        from lss_core import mcacompare, mcapresets, preferences
        p = self.model.settings.get('preset') or mcapresets.built_in(mcapresets.start_id())
        return mcacompare.choices(p, preferences.load().get('mca_presets') or {})

    def fill_compare(self):
        """The presets list (the picks kept where their names still exist, else the defaults: the one in use and
        built-ins 1, 3 and 5) and the reference. A list that already holds those presets (the same names and
        tooltips, the same one in use) is left as it is, its ticks untouched (as MainWindow.mcaCompareFill)."""
        from lss_core import mcacompare
        choices, used = self.compare_choices()
        names = [c.name for c in choices]
        lst = self.compareList
        tips = [mcapresettips.item_tip(c.tip) for c in choices]     # a built-in's: the short sentence and its pointer
        if getattr(self, 'compareUsed', None) == used and [(lst.item(k).text(), lst.item(k).toolTip())
                                                           for k in range(lst.count())] == [(c.name, t) for c, t
                                                                                            in zip(choices, tips)]:
            self.compare_state()
            return                          # the library as it was: nothing to make again
        picks = [n for n in self.comparePicks if n in names] or mcacompare.default_picks(choices, used)
        lst.blockSignals(True)
        lst.clear()
        for c, t in zip(choices, tips):
            it = QListWidgetItem(c.name)
            it.setToolTip(t)
            lst.addItem(it)
            it.setSelected(c.name in picks)
        lst.blockSignals(False)
        self.comparePicks = [n for n in names if n in picks]
        self.compareUsed = used
        self.fill_reference()
        self.compare_state()

    def fill_reference(self):
        """The reference combo: the presets picked; the one shown kept, else the one in use, else the first."""
        now = self.compareRef.currentText()
        self.compareRef.blockSignals(True)
        self.compareRef.clear()
        self.compareRef.addItems(self.comparePicks)
        want = now if now in self.comparePicks else getattr(self, 'compareUsed', None)
        self.compareRef.setCurrentIndex(self.comparePicks.index(want) if want in self.comparePicks else 0)
        self.compareRef.blockSignals(False)

    def compare_picked(self):
        """The ticks in the presets' list changed: the picks, the reference's choices and the button follow."""
        lst = self.compareList
        self.comparePicks = [lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()]
        self.fill_reference()
        self.compare_state()

    @staticmethod
    def compare_elements(r):
        """(the per-element series {element: [spectrum per point]}, their dead-time factors {element: [f per point]})
        compare is given for result ``r``: those the per-element fits had, or, where they were stopped or failed, the
        same read from the result (fitlines.elements_inputs); (None, None) without per-element spectra."""
        from lss_core import fitlines
        if r is None:
            return None, None
        if r.element_spectra:
            return r.element_spectra, r.element_dt
        got = fitlines.elements_inputs(r.flu) if r.flu is not None else None
        return got if got is not None else (None, None)

    @classmethod
    def compare_target_why(cls, r):
        """'' when result ``r`` can be compared, else why not: the window's rule (views.mcacompare.BUTTON_NEEDS,
        MainWindow.mcaCompareTarget), Fit lines made with per-element spectra; the per-element fits need not have
        finished (compare fits the elements itself)."""
        if r is None or r.mode != 'xfntr' or r.plan is None or r.outcome is None or r.outcome.empty:
            return 'no Fit lines of the spectra on show (a range typed)'
        if not cls.compare_elements(r)[0]:
            return 'no per-element spectra ("Per element" off, or a file of one element)'
        return ''

    def compare_state(self):
        """"Compare" as the window's (MainWindow.mcaCompareButtonState): off and saying WAITS before the sync; "Stop
        comparing" while it runs; on with a result to compare and 1 to MAX_PRESETS presets ticked. The list and the
        reference are off while it runs."""
        from lss_core import mcacompare
        from views import mcacompare as cview
        b = self.compareButton
        running = self.compareRun is not None
        self.compareList.setEnabled(not running)
        self.compareRef.setEnabled(not running)
        if running:
            b.setText('Stop comparing')
            b.setEnabled(True)
            addendumtip.tip(b, cview.BUTTON_STOP, COMPARE_KEY)
            return
        b.setText('Compare')
        if not mcacompare.available():
            b.setEnabled(False)
            addendumtip.tip(b, 'Off: this tab ' + mcacompare.WAITS + '.' + (
                ' The module did not import: %s.' % mcacompare.import_error if mcacompare.import_error else ''),
                COMPARE_KEY)
            return
        why = self.compare_target_why(self.model.result)
        if why:
            b.setEnabled(False)
            addendumtip.tip(b, COMPARE_NEEDS % why, COMPARE_KEY)
            return
        if not 1 <= len(self.comparePicks) <= mcacompare.MAX_PRESETS:
            b.setEnabled(False)
            addendumtip.tip(b, cview.BUTTON_PICKS % mcacompare.MAX_PRESETS, COMPARE_KEY)
            return
        b.setEnabled(True)
        addendumtip.tip(b, COMPARE_ON, COMPARE_KEY)

    def compare_clicked(self):
        """"Compare": the fit code's compare (lss_core.fitcore.compare) of the presets ticked on the result on show,
        in a worker (procjob.start with the soft stop, waited for in an expgui Worker thread); pressed again ("Stop
        comparing"), the presets finished are kept. Compare is given Fit lines' plan and the per-element series as the
        per-element fits had them, without the pile-up correction (#421), which scales every preset alike: its numbers
        are Fit lines' before it."""
        from lss_core import fitlines, mcacompare, procjob
        from lss_core import progress as progressmod
        if self.compareRun is not None:
            self.compareRun['task'].cancel()
            return
        r = self.model.result
        why = self.compare_target_why(r)
        if why or not mcacompare.available():
            self.status.setText('Compare: ' + (why or 'this tab ' + mcacompare.WAITS))
            return
        choices, _used = self.compare_choices()
        by = {c.name: c.preset for c in choices}
        picks = [n for n in self.comparePicks if n in by]
        if not 1 <= len(picks) <= mcacompare.MAX_PRESETS:
            self.status.setText('Compare: tick 1 to %d presets in the list' % mcacompare.MAX_PRESETS)
            return
        spectra, dt = self.compare_elements(r)
        try:
            inp = mcacompare.inputs([by[n] for n in picks], r.plan, spectra, dt,
                                    r.beams if r.beams is not None else fitlines.pars_beams(r.pars),
                                    self.compareRef.currentText())
        except (ValueError, IndexError) as e:
            self.status.setText('Compare: the spectra cannot be compared as one series (%s)' % e)
            return
        progress = progressmod.Progress('Compare presets', track=False)
        task = procjob.start(mcacompare.compare_job, (inp,), label='Compare presets',
                             soft_stop_s=procjob.SOFT_STOP_S, progress=progress)
        w = base.Worker(functools.partial(compare_wait, task, r.flu, dt))
        w.inp, w.of, w.t0 = inp, r, time.monotonic()
        w.done.connect(self.compare_landed)     # a slot, not a lambda: the page may go first
        self.compareRun = dict(worker=w, task=task)
        w.start()
        self.compare_state()
        self.status.setText('Comparing %d presets…' % len(picks))

    def stop_compare(self):
        """The window closes: a comparison in flight is ended at once (a process killed, a thread cancelled)."""
        run = self.compareRun
        if run is not None:
            task = run['task']
            (getattr(task, 'kill', None) or task.cancel)()

    @pyqtSlot(object)
    def compare_landed(self, out):
        """A comparison landed: kept with the result it is of, or said why not."""
        from lss_core import mcacompare, procjob
        from lss_core import progress as progressmod
        w = self.sender()
        run, self.compareRun = self.compareRun, None
        task = run['task'] if run else None
        if isinstance(out, procjob.StopTimedOut):
            self.status.setText('Compare: the fit code\'s compare did not come back within %g s of Stop; nothing is '
                                'kept' % procjob.SOFT_STOP_S)
        elif isinstance(out, progressmod.Cancelled):
            self.status.setText('Compare: stopped before any preset was kept')
        elif isinstance(out, Exception):
            self.status.setText("Compare: the fit code's compare failed (%s); Fit lines' results are as they were"
                                % out)
        elif w is None or getattr(w, 'of', None) is not self.model.result:
            self.status.setText('Compare: the result on show changed meanwhile; the comparison is dropped')
        else:
            out, rates = out                    # compare_wait's: compare's result, D6's summed rates
            rows = np.asarray(w.of.flu.rows, float)
            stopped = bool(getattr(task, 'stopped', False) or getattr(getattr(task, 'progress', None), 'cancelled',
                                                                      False))
            try:
                cd = mcacompare.build(out, w.inp, rows[:, 0], dict(frame=rows[:, 0], q=rows[:, 1], energy=rows[:, 2]),
                                      rates=rates, seconds=time.monotonic() - w.t0, stopped=stopped,
                                      line_p=getattr(mcacompare.compare_function(), 'LINE_P', None))
            except (ValueError, TypeError, AttributeError, KeyError, IndexError) as e:
                self.status.setText("Compare: the comparison is not of these spectra (%s); dropped" % e)
            else:
                self.compare, self.compareFor = cd, w.of
                self.status.setText(mcacompare.done_text(cd, workbook=False))
                self.fill_meta_presets()
        self.compare_state()
        self.stale.update({3, 4})
        self.draw_tab()

    def compare_st(self):
        """The pages' state (views.mcacompare's module docs) of the comparison kept, if it is of the result on show."""
        from lss_core import mcacompare
        from views import mcacompare as cview
        from views import mcameta as metaview
        r = self.model.result
        waits = not mcacompare.available()
        kept = self.compare is not None
        cd = self.compare if (kept and self.compareFor is r and not waits) else None
        why = cview.OTHER_RESULT if (kept and not waits and cd is None) else ''
        xkey = {'frame': 'frame', 'qz': 'q', 'energy': 'energy'}[self.model.settings.get('x', 'qz')]
        xlabel = metaview.XLABELS[xkey]
        if cd is not None:
            xkey, xlabel = metaview.x_axis(dict(x=cd.x), xkey)
        n = cd.P if cd is not None else 0
        return dict(cmp=cd, waits=waits, why=why, why_tip=cview.stale_tip(why) if why else '',
                    picked=min(self.pick.value(), max(n - 1, 0)), spectra=list(range(n)), xkey=xkey, xlabel=xlabel)

    def draw_compare(self):
        from views import mcacompare as cview
        self.figX.clf()
        layout = cview.COMPARE[max(self.comparePages.currentIndex(), 0)]
        self.compareAxes = layout.build(self.figX)
        self.compareState = self.compare_st()
        layout.draw(self.compareAxes, self.compareState)
        self.canX.setToolTip(self.compareState['why_tip'])
        self.canX.draw_idle()

    def compare_hover(self, ev):
        """The mouse over a page whose points speak (views.mcacompare.HOVER): compare's words for the point near it."""
        from PyQt5.QtGui import QCursor
        from PyQt5.QtWidgets import QToolTip
        from views import mcacompare as cview
        layout = cview.COMPARE[max(self.comparePages.currentIndex(), 0)]
        if not any(layout is p for p in cview.HOVER) or not hasattr(self, 'compareAxes'):
            return
        text = cview.point_words(self.compareAxes, self.compareState, ev)
        if text:
            QToolTip.showText(QCursor.pos(), text, self.canX)

    def fill_meta_presets(self):
        """Element checks' preset selector: "Fit lines' fits", then each preset compared on the result on show with a
        per-element fit; the one chosen kept where it is still offered."""
        from views import mcacompare as cview
        cd = self.compare if (self.compare is not None and self.compareFor is self.model.result) else None
        names = [n for n in (cd.drawn() if cd is not None else []) if getattr(cd.row(n), 'fit', None) is not None]
        now = self.metaPreset.currentData()
        self.metaPreset.blockSignals(True)
        self.metaPreset.clear()
        self.metaPreset.addItem(cview.SELECTOR_FIT_LINES, None)
        for n in names:
            self.metaPreset.addItem(n, n)
        self.metaPreset.setCurrentIndex(1 + names.index(now) if now in names else 0)
        self.metaPreset.blockSignals(False)

    def exafs_shown(self, cut=None):
        """(the curve to draw, its level, the cut in ln units drawn as the bar, whether the drift test is on, whether
        the bar was set by hand): the result's ``exafs``, or, while the bar is dragged to ``cut``, the same cut
        again there (``ExafsResult.recut``, no reduce). The bar stands at the cut dragged or set (``drift_cut``),
        else at the level's own (``Settings.drift`` at level 2, ``drift_strict`` at 3), else, at levels 0 and 1,
        where there is no drift test, at ``Settings.drift``, off."""
        from lss_core import monitordoubt as md
        r = self.model.result
        e = r.exafs if r is not None else None
        if e is None:
            return None, None, None, False, False
        s = e.settings or md.SETTINGS
        if cut is not None and e.doubt is not None and not e.merged:
            e = e.recut(e.level, cut)
        level = e.level if e.level is not None else 0           # a merged curve has no level: nothing to judge
        own = s.drift if level == 2 else s.drift_strict if level >= 3 else None
        hand = e.drift_cut is not None
        shown = e.drift_cut if hand else own if own is not None else s.drift
        return e, level, float(shown), bool(hand or own is not None), hand

    def draw_exafs(self, cut=None):
        """The EXAFS figures; ``cut`` (ln units) while the bar is dragged: the curve and the doubt card drawn as cut
        there, nothing reduced or saved."""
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
            self.draw_doubt(None, None, None, False, False)
            return
        e, level, shown, on, hand = self.exafs_shown(cut)
        rows = np.asarray(e.rows, float)
        sc = np.atleast_1d(np.asarray(e.scans))
        groups = [(s, rows[sc == s]) for s in sorted(set(sc.tolist()))] if len(sc) == len(rows) else [(None, rows)]
        order = sorted(e.doubt) if e.doubt else sorted(set(sc.tolist()))   # a scan's colour, here and on the doubt card
        ax1 = ax0.twinx()
        for k, (s, g) in enumerate(groups):
            col = SCAN_COLOURS[(order.index(s) if s in order else k) % len(SCAN_COLOURS)]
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
        self.draw_doubt(e, level, shown, on, hand, dragging=cut is not None)

    def draw_doubt(self, e, level, shown, on, hand, dragging=False):
        """The Doubtful points card: each judged point's drift (per cent, 100 x the ln value) against energy (eV),
        each scan in its colour, kept points filled and those left out at this cut as grey crosses (the reason in
        the legend), the edge region a light band (its points have no drift: the step test judges them), and the
        bar: two lines at +cut and -cut, solid where the drift test is on, dashed and grey where it is off (levels
        0 and 1 until dragged)."""
        from lss_core import monitordoubt as md
        from views.plot import SCAN_COLOURS
        self.figDoubt.clf()
        ax = self.axDoubt = self.figDoubt.add_subplot(111)
        self.bar_lines = []
        if e is None or e.doubt is None:
            message_on(ax, 'No points judged: the monitor rule keeps them only for a single result of '
                           'Experiment.exafs (not merged)' if e is not None else (status_text(self.model) or ''))
            self.doubtCutLabel.setText('')
            self.doubtResetButton.setEnabled(False)
            self.canDoubt.draw_idle()
            return
        s = e.settings or md.SETTINGS
        order = sorted(e.doubt)
        top = 0.0
        lo_x, hi_x = [], []
        reasons = {}
        for k, scan in enumerate(order):
            d = e.doubt[scan]
            col = SCAN_COLOURS[k % len(SCAN_COLOURS)]
            out, why = d.out(level, e.drift_cut, None, s)
            x, y = 1000.0 * np.asarray(d.energy_kev, float), 100.0 * np.asarray(d.drift, float)
            fin = np.isfinite(y)
            keep = fin & ~out
            ax.plot(x[keep], y[keep], 'o', ms=3.5, color=col, label='S# %d' % scan)
            for i in np.flatnonzero(out):         # one without a drift (the edge region, not judged) on the zero line,
                reasons.setdefault(str(why[i]), []).append((x[i], y[i] if fin[i] else 0.0))     # so the counts are all
            if fin.any():
                top = max(top, float(np.max(np.abs(y[fin]))))
            real = np.asarray(d.real, bool)
            if real.any():
                lo_x.append(float(np.min(x[real])))
                hi_x.append(float(np.max(x[real])))
        for why, pts in sorted(reasons.items()):
            a = np.asarray(pts, float)
            ax.plot(a[:, 0], a[:, 1], 'x', ms=5, mew=1.2, color='0.55', label='left out: %s (%d)' % (why, len(a)))
        if lo_x:
            ax.axvspan(min(lo_x), max(hi_x), color='0.9', zorder=0, label='edge: step test only')
        pc = 100.0 * shown
        if not dragging or not self.doubt_top:
            self.doubt_top = max(1.15 * top, 1.4 * pc, 12.0)
        for sign in (1.0, -1.0):
            self.bar_lines.append(ax.axhline(sign * pc, color='#c33' if on else '0.6', ls='-' if on else '--',
                                             lw=1.6, zorder=3))
        ax.axhline(0.0, color='0.8', lw=0.6, zorder=0)
        ax.set_ylim(-self.doubt_top, self.doubt_top)
        ax.set_xlabel('Energy (eV)')
        ax.set_ylabel('drift of elastic / monitor (%)')
        ax.legend(fontsize=7, frameon=False, ncol=2, loc='upper left')
        if on:
            self.doubtCutLabel.setText('drift cut ±%.3g %% (dragged)' % pc if hand else
                                       "level %d's cut ±%.3g %%" % (level, pc))
        else:
            self.doubtCutLabel.setText('drift test off: drag the bar to set a cut')
        self.doubtResetButton.setEnabled(bool(self.model.settings.get('drift_cut') is not None or dragging))
        self.canDoubt.draw_idle()

    # ---- the bar
    BAR_PICK_PX = 6              # how near (pixels) a press must be to a line of the bar to take it
    BAR_LIMITS = (0.005, 1.0)    # the cut's limits, ln units

    def bar_value(self, ev):
        """The drift (per cent) the mouse stands at on the doubt card's axes, read through the mapping at the press
        (the card is drawn again at every step of the drag, and its new axes have no final layout until drawn)."""
        return float(self.drag['inv'].transform((ev.x, ev.y))[1])

    def bar_pressed(self, ev):
        ax = self.axDoubt
        mode = getattr(getattr(self.canDoubt, 'toolbar', None), 'mode', '')
        if (ax is None or not self.bar_lines or ev.button != 1 or getattr(mode, 'value', mode)
                or not ax.bbox.contains(ev.x, ev.y)):
            return
        for ln in self.bar_lines:
            y_px = ax.transData.transform((0.0, float(ln.get_ydata()[0])))[1]
            if abs(y_px - ev.y) <= self.BAR_PICK_PX:
                self.drag = dict(cut=abs(float(ln.get_ydata()[0])) / 100.0, moved=False,
                                 inv=ax.transData.inverted().frozen())
                return

    def bar_moved(self, ev):
        """While dragging, only the plots redraw (the curve and the doubt card cut as the bar stands): no reduce, no
        save."""
        if self.drag is None or self.axDoubt is None or ev.x is None or ev.y is None:
            return
        lo, hi = self.BAR_LIMITS
        cut = min(max(round(abs(self.bar_value(ev)) / 100.0, 3), lo), hi)
        if cut == self.drag['cut']:
            return
        self.drag.update(cut=cut, moved=True)
        self.draw_exafs(cut=cut)

    def bar_released(self, ev):
        """The bar let go where it moved to: the curve cut there for good (``FluoModel.recut``: not read again, saved
        as a reduce is). A press that did not move the bar changes nothing."""
        d, self.drag = self.drag, None
        if d is None:
            return
        if d['moved']:
            self.model.recut(self.model.settings.get('monc_level'), d['cut'])
        else:
            self.show_result()

    def bar_reset(self, *_a):
        """The bar back at the level's own cut (``drift_cut`` None)."""
        if self.model.settings.get('drift_cut') is not None:
            self.model.recut(self.model.settings.get('monc_level'), None)
        else:
            self.show_result()


# ---------------------------------------------------------------- Dynamics
def dynamics_job(exp, scans, kw):
    """``Experiment.burn_fluorescence(scans, **kw)``, in the page's worker thread (only the arguments are read)."""
    return exp.burn_fluorescence(scans, **kw)


class DynamicsPage(base.DynamicsExports, base.DynamicsBase):
    """Fluorescence › Dynamics: a fluorescence burn test, the line of a series' spectra against time and the burn
    test's verdict (``Experiment.burn_fluorescence``: lss_core.dynamics.run, then burn.analyse with the burn test's
    own defaults), saved once per series and settings as a 'burn test' item with its recipe. The run, its queue and
    the save once are base.DynamicsBase's. File › Export… writes the burn test on show as the old GUI's burn test
    Export wrote it (``export_to``: ``<stem>_burn.txt`` and ``_burn_trends.txt``) with its provenance (#961 row 8)."""

    EXPORT_WHAT = 'the burn test (_burn.txt, _burn_trends.txt)'
    WHAT = 'The burn test'
    CHOOSE = 'Choose a series: a burn scan, or a series on show'
    BUSY = 'Fitting the line of %s…'
    KW_ERROR = 'Line (keV): %s'

    def __init__(self, model):
        super().__init__()
        self.init_runs(model)
        self.setObjectName('fluoDynamicsPage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Fluorescence · Dynamics', 'A fluorescence line against time, and the burn test\'s '
                                 'verdict (Experiment.burn_fluorescence)')
        box = QGroupBox('Burn test')
        f = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setObjectName('fluoDynamicsComboBox')
        addendumtip.tip(self.combo, 'The fluorescence burn scans the open file has, then the series on show on the '
                        'other Fluorescence pages.', 'exp.fluo.burn-series')
        f.addRow('Series', self.combo)
        self.windowEdit = QLineEdit()
        self.windowEdit.setObjectName('fluoDynamicsWindowLineEdit')
        self.windowEdit.setPlaceholderText('lo:hi keV')
        addendumtip.tip(self.windowEdit, 'The line\'s range in keV for Fit lines; empty: Reduce & fit\'s Range, '
                        'else the strongest line.', 'exp.fluo.burn-line')
        f.addRow('Line (keV)', self.windowEdit)
        self.runButton = QPushButton('Run')
        self.runButton.setObjectName('fluoDynamicsRunPushButton')
        addendumtip.tip(self.runButton, 'Fit the line of every spectrum and test it for a change in time, as every '
                        'burn test is tested.', 'exp.fluo.burn-run')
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
        c, self.fig, self.can = figure_card('Line against time', height=360,
                                            tip='The line against time, with its trends.')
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

    def choose_series(self, scans):
        """Put ``scans`` on show here and run (the window's tree: a burn chosen in the Data dock)."""
        k = self.combo.findData(list(scans))
        if k < 0:
            self.combo.addItem(series_label(scans), list(scans))
            k = self.combo.count() - 1
        self.combo.setCurrentIndex(k)
        self.run()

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
                    channels=st.get('channels'), monitor=st.get('monitor'), errors=errors_model(st),
                    poisson=bool(st.get('poisson', True)), detector_width=lo_.get('detector_width'),
                    noise_kev=float(lo_.get('noise_kev', 0.12)), strip_escapes=lo_.get('strip_escape', True),
                    **_divide.pre(st.get('divide')).call_kw('frame'))   # #921, #936: as Reduce & fit takes it

    def job(self):
        return dynamics_job

    def save(self, result, scans, kw):
        """The burn test ``result`` of ``scans`` with keywords ``kw`` into the workbook in the output folder, once
        per series and settings, with its recipe; the window marks the Data dock's rows of ``scans`` (the model's
        ``savedOf``; its ``saved`` names the series on show: I3 of part 2's final review). Returns its id."""
        from lss_core import burn, live
        recipe = burn.fluorescence_script(scans, **kw)

        from . import madewith

        def items():
            kind, its = live.item_for(live.parse(recipe), result, scans)
            return base.with_provenance([(kind, its[0], recipe)], madewith.completed_run(     # #961 rows 6, 8
                'Fluorescence Dynamics', result, result.provenance, madewith.spec_of(self.model)))
        return self.save_once((tuple(scans), recipe), scans, items)

    # ---- File › Export… (base.DynamicsExports; #961 row 8)
    def export_made(self):
        """How the run on show was made (#961 rows 2 and 8, ``madewith.of_run``): its own recipe where it keeps one;
        not the Reduce page's recipe, error model or monitor rule."""
        from . import madewith
        return madewith.of_run('Fluorescence Dynamics', self.result)

    def export_provenance(self):
        """The burn test's provenance: its spectra's (Experiment.burn_fluorescence's run)."""
        return getattr(self.result, 'provenance', None)

    def export_files(self, stem):
        """The burn test as the old GUI's burn test Export wrote it (BurnResult.save: ``<stem>_burn.txt``, the line
        against time, and ``<stem>_burn_trends.txt``, the trend models)."""
        if self.result is None:
            raise ValueError('run first: there is nothing to export')
        return self.result.save(stem, self.source_name())

    def draw_result(self, r):
        from lss_core import burn
        burn.plot(r, self.fig, title='S# %d · fluorescence burn' % r.scan)
        self.summary.setText(r.summary())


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
        addendumtip.tip(self.qcCheck, 'Each XFNTR curve divided by its value at Qc, so that only the shapes are '
                        'compared; x must be Qz.', 'exp.fluo.compare-qc')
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
