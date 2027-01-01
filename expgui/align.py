"""The Alignment & beam experiment of the experiment layout, made functional (#399; the owner, 2026-12-10: every
experiment of the layout functional, Alignment first; "numbers only (FWHM, flatness, beam size), with no pass or
fail verdict").

Four pages over one model, as Reflectivity's (``expgui/refl.py``); the life cycle, the thread and the Input group are
every experiment's (``expgui/base.py``). Every number here comes from an ``lss_core`` call, the one the main window's
SpecPlot, its Calculations dialogs and scripts make:

- ``AlignModel``: each scan on show is ``Experiment.curve(scan, x, y, monitor, monitor_gain, per_photon, fit=True)``
  (the SpecPlot's curve and its scan-shape fit, ``peaks.fit_scan``); a sample-height scan's super-Gaussian is
  ``peaks.fit_super_gaussian``, as ``MainWindow.drawHeightScanFit`` fits it; the beam's height and width are
  ``Experiment.beam_height`` and ``beam_width``; g_l2, g_l3 and the absorber ratio are ``lss_core.alignment``'s fits
  (the Calculations menu's dialogs). Saved as the SpecPlot's 'scan' items (``lss_core.live.item_for``).
- ``RawPage``: every scan on show overlaid, y ± its error.
- ``ReducePage``: the fits table, the half-cut beam size of a height scan, the beam's size, the data with each fit
  and the residuals, g_l2 / g_l3 / absorber ratio, Save; File › Export… writes the curves (``export_to``).
- ``DynamicsPage``: the sample height over the session with every "set sh 0", and Monc per second
  (``lss_core.timeline``), made in a thread on request.
- ``ComparePage``: every experiment's Compare (``base.ComparePage``) over the 'scan' curves saved in the workbook:
  overlaid, with a linear ratio to the first ticked (``compare.linear_ratio``) over curves of its columns only, and
  each one's fitted centre against its scan.

No verdict and no threshold is shown: the owner gives none for alignment.
"""
import functools
import math
from dataclasses import dataclass, field

import numpy as np
from PyQt5.QtCore import QTimer, Qt, pyqtSlot
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QGridLayout,
                             QGroupBox, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QPushButton, QSplitter,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import base
from . import divide as _divide
from .base import MUTED, ExperimentModel, Worker, figure_card, left_column, message_on, scans_text, series_label

from lss_core import alignment
from views import addendumtip
from views.plot import SCAN_COLOURS

KINDS = ('alignment', 'direct_beam')
# monitor, monitor_gain, per_photon and absorbers_out: the global normalisation's (PreReduction.curve_kw, pushed
# by the window; the owner, 2026-12-27: "This is the global normalization, let's make it global. No exceptions")
DEFAULTS = dict(x=None, y=None, monitor='Monc', monitor_gain=True, per_photon=False, absorbers_out=True, log=False,
                fit=True)
DISPLAY_ONLY = ('log',)            # settings that change the drawing, not the result: not in the settings key
DEBOUNCE_MS = 450                  # a change re-reduces after this, as Reflectivity's settings do
SET_ZERO_COLOUR = '#d00000'        # the timeline tab's colour for a "set sh 0" (timelineview.EVENT_COLOURS)


# ---------------------------------------------------------------- columns and recipes

def default_x(scan):
    """The default x column of ``scan`` (an ``lss_core`` Scan), as the main window's SpecPlot chooses it
    (``scanaxes.default_x``): the scan's first column, or the index an hklscan moves."""
    from lss_core import scanaxes
    labels = list(scan.columns or {})
    if not labels:
        return None
    return labels[scanaxes.default_x(labels, scan.columns, scan.command)]


def default_y(scan):
    """The default y column, as the main window's SpecPlot chooses it (``scanListChanged``: the last #L column)."""
    labels = list(scan.columns or {})
    return labels[-1] if labels else None


def columns_for(scan, st):
    """(x, y, monitor) of ``scan`` with the settings ``st``: None for x or y is the scan's default; '' or None for the
    monitor is none."""
    return (st.get('x') or default_x(scan), st.get('y') or default_y(scan), st.get('monitor') or None)


def curve_kwargs(st):
    """``Experiment.curve``'s keywords for the settings ``st``: the old keywords (the monitor column, its gain, per
    photon, the absorbers: ``PreReduction.curve_kw``, pushed by the window) where they say all of the global
    normalisation ``st['divide']``; else the object itself, ``pre=``, with the monitor column it divides by (#961: per
    photon without Monc's dark rate, the Monitors tab's tick, which the keywords cannot say and the curve took as on)."""
    from . import divide as D
    p = D.pre(st.get('divide'))
    if not p.keywords_say_all():
        return dict(monitor=p.curve_kw()['monitor'], fit=bool(st.get('fit', True)), pre=p)
    return dict(monitor=st.get('monitor') or None, monitor_gain=bool(st.get('monitor_gain')),
                per_photon=bool(st.get('per_photon')), fit=bool(st.get('fit', True)),
                absorbers_out=bool(st.get('absorbers_out')))


def script_line(scan, x, y, st):
    """The ``lss_core`` call that remakes one curve (its recipe): ``Experiment.curve`` with every option named. Where
    the curve is made with ``pre=`` (``curve_kwargs``), the old keywords are written at their defaults and the object
    follows, ``pre=PreReduction(...)`` (``lss_core.prereduce.recipe``, as every other page's recipe names it), so that
    a remake divides as the curve was divided."""
    from lss_core import prereduce
    kw = curve_kwargs(st)
    extra = ''
    if 'pre' in kw:
        nkw, extra = prereduce.recipe(kw.pop('pre'), monitor_gain=True, per_photon=False, absorbers_out=False)
        kw.update(nkw)
    return ('curve = exp.curve(%d, %r, %r, monitor=%r, monitor_gain=%r, per_photon=%r, fit=%r, absorbers_out=%r%s)'
            % (int(scan), x, y, kw['monitor'], kw['monitor_gain'], kw['per_photon'], kw['fit'], kw['absorbers_out'],
               ', ' + extra if extra else ''))


def dark_words(st):
    """', no dark rate' where the curves are per photon without Monc's dark rate subtracted (the Monitors tab's tick,
    #961), else ''."""
    from . import divide as D
    return '' if not st.get('per_photon') or D.pre(st.get('divide')).photons_dark else ', no dark rate'


def gain_words(st, gain_known=True):
    """' × gain' where the curve's divisor takes a gain under the settings ``st``: Monc's with its tick, Monp's with
    its tick only where the open file records Monp's gain (``gain_known``, ``divide.monp_gain_known``; #961: it was said
    of Monp in every file read so far, none of which records it); '' otherwise."""
    mon = st.get('monitor')
    if not st.get('monitor_gain') or mon not in ('Monc', 'Monp') or (mon == 'Monp' and not gain_known):
        return ''
    return ' × gain'


def divide_text(st, gain_known=True):
    """What y is divided by, from the global normalisation's settings ``st``: 'Monc × gain · absorbers out'.
    ``gain_known``: as for ``gain_words``."""
    mon = st.get('monitor')
    if not mon:
        words = 'nothing (counts)'
    elif st.get('per_photon'):
        words = '%s per photon%s' % (mon, dark_words(st))
    else:
        words = mon + gain_words(st, gain_known)
    return '%s · absorbers %s' % (words, 'out' if st.get('absorbers_out') else 'in')


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def fit_numbers(f):
    """A scan-shape fit's numbers (``peaks.fit_scan``), for the saved settings."""
    if f is None:
        return None
    out = dict(kind=getattr(f, 'kind', ''), chi2_dof=_num(getattr(f, 'chi2_dof', None)), message=f.message or '')
    if f.peaks:
        p = f.peaks[0]
        out.update(centre=_num(p.centre), centre_err=_num(p.centre_err), fwhm=_num(p.fwhm),
                   fwhm_err=_num(p.fwhm_err), height=_num(p.height), height_err=_num(p.height_err))
    if getattr(f, 'kind', '') == 'box' and getattr(f, 'edges', None):
        out['edges'] = [[_num(c), _num(w)] for c, w in f.edges]
    return out


def height_numbers(sg):
    """A sample-height scan's super-Gaussian (``peaks.fit_super_gaussian``), for the saved settings."""
    if sg is None:
        return None
    if not sg.ok:
        return dict(ok=False, message=sg.message)
    return dict(ok=True, centre=_num(sg.centre), fwhm=_num(sg.fwhm), fwhm_err=_num(sg.fwhm_err), p=_num(sg.p),
                p_err=_num(sg.p_err), chi2_dof=_num(sg.chi2_dof), gaussian_chi2_dof=_num(sg.gaussian_chi2_dof))


# ---------------------------------------------------------------- the dialogs' text (Calculations menu)

# One copy for both windows, in lss_core (M4 of the final review): the Alignment page prints the scan number
# in the Scan column and field, the main window's dialogs the number plus one.
absorber_lines = alignment.absorber_lines


# ---------------------------------------------------------------- the model

@dataclass
class AlignResult:
    """What ``AlignModel.job`` makes of the scans on show: per scan its curve (``CurveResult``), scan-shape fit
    (``FitResult``, None when not asked) and, for a sample-height scan against its motor, its super-Gaussian (else
    None); the beam's height and width (``dose.BeamHeight`` / ``BeamWidth``, or the ValueError that stopped them);
    the scans that gave no curve (``failed``: the exception) and the columns each curve used."""
    curves: dict
    fits: dict
    height: dict
    beam_height: object
    beam_width: object
    failed: dict = field(default_factory=dict)
    columns: dict = field(default_factory=dict)


def align_job(exp, scans, st):
    """The result of ``scans`` of ``exp`` with the settings ``st``: the core calls only (``AlignModel.job``)."""
    from lss_core import dose
    from lss_core.fitcore import peaks
    curves, fits, height, failed, cols = {}, {}, {}, {}, {}
    for n in scans:
        try:                                       # each scan on its own: one that fails never loses the others
            s = exp.scans[int(n)]
            x, y, mon = columns_for(s, st)
            if x is None or y is None:
                raise ValueError('S# %d has no columns' % n)
            c = exp.curve(int(n), x, y, **curve_kwargs(st))
            sg = None
            first = next(iter(s.columns), None)
            if peaks.is_height_scan(s.command) and x == first:     # drawHeightScanFit: the curve as drawn, its errors
                err = np.asarray(c.err, float)
                sg = peaks.fit_super_gaussian(c.x, c.y, sigma=err if np.all(err > 0) else None)
        except Exception as e:                     # noqa: BLE001 (kept per scan, said in its row)
            failed[n] = e
            continue
        curves[n], fits[n], cols[n], height[n] = c, c.fit, (x, y, mon), sg
    try:
        # the sample-height scans among them, over the global divisor (#921: the monitor is upstream of the sample);
        # the width's slit scans keep the counts as recorded (a monitor downstream of S1 divides the profile out)
        bh = exp.beam_height(list(scans), **({} if st.get('monitor', 'Monc') == 'Monc' else
                                             {'monitor': st.get('monitor') or None}))
    except Exception as e:                         # noqa: BLE001 (said on the page)
        bh = e
    try:                                           # the S1 horizontal slit scans among them (dose.is_slit_scan)
        bw = exp.beam_width([n for n in scans if n in exp.scans and dose.is_slit_scan(exp.scans[n].command)])
    except Exception as e:                         # noqa: BLE001 (said on the page)
        bw = e
    return AlignResult(curves, fits, height, bh, bw, failed, cols)


def scan_series(exp, routed=()):
    """One series per alignment scan of ``exp``, in scan order, for the Series combo: each sample-height scan
    (``peaks.is_height_scan``, labelled "S# n · sh") and each ``ascan`` or ``a2scan`` of 3 or more points that is not
    a burn (``series.is_burn``; labelled by its motor). Left out: a scan already a series of ``routed`` ((label,
    scans, kind) as the window routes them) on its own, and a data scan of a routed series of another kind (a GID
    detector scan, say), as the SpecPlot fits no data scan (#410)."""
    from lss_core import series as sermod
    from lss_core.fitcore import peaks
    alone = {tuple(s) for _l, s, k in routed if k in KINDS}
    data = {int(n) for _l, s, k in routed if k not in KINDS for n in s}
    out = []
    for n in sorted(exp.scans):
        s = exp.scans[n]
        command = str(s.command or '')
        w = command.split()
        points = max((np.shape(v)[0] for v in (s.columns or {}).values() if np.ndim(v)), default=0)
        if peaks.is_height_scan(command):
            tag = 'sh'
        elif w and w[0] in ('ascan', 'a2scan') and len(w) > 1 and points >= 3 and not sermod.is_burn(command):
            tag = w[1]
        else:
            continue
        if (int(n),) in alone or int(n) in data:
            continue
        out.append(dict(label='S# %d · %s' % (n, tag), scans=[int(n)], kind='alignment'))
    return out


class AlignModel(ExperimentModel):
    """The Alignment & beam experiment's state, shared by its four pages."""

    KINDS = KINDS
    NAME = 'alignment'
    ERRORS = False                       # the curves take no error model (expgui.errors)
    DEFAULTS = DEFAULTS
    DISPLAY_ONLY = DISPLAY_ONLY

    def __init__(self, parent=None):
        super().__init__(parent)
        self.last_tool = None             # (kind, fit or exception, lines) of the last g_l2 / g_l3 / absorber ratio
        self.last_tool_scan = None        # the absorber scan of the last absorber ratio

    def open(self, spec, out_dir=None, series=None, exp=None):
        """Open the SPEC file as every experiment does (``exp``: its Experiment already read, shared), then list the
        file's own alignment scans after the routed series (``scan_series``): most belong to no series, so the
        Series combo would otherwise say none."""
        super().open(spec, out_dir, series, exp=exp)
        self.series += scan_series(self.exp, series or [])
        self.seriesChanged.emit()

    def reset_file(self):
        self.settings['x'] = self.settings['y'] = None      # another file: each scan's default columns

    def reset(self):
        super().reset()
        self.last_tool = None

    def select(self, scans, label=None):
        """Put scans on show; their x and y go back to the defaults, as the SpecPlot's do on a new selection."""
        self.settings['x'] = self.settings['y'] = None
        super().select(scans, label)

    # ---- reducing
    def check(self, settings, scans=None):
        missing = [n for n in (scans or []) if self.exp is not None and int(n) not in self.exp.scans]
        if missing:
            raise ValueError('S# %s %s not in this file' % (scans_text(missing), 'is' if len(missing) == 1 else 'are'))

    def busy_text(self, scans, settings):
        return 'Fitting %s (%d scan%s)…' % (series_label(scans), len(scans), '' if len(scans) == 1 else 's')

    def job(self, exp, scans, settings):
        return align_job(exp, scans, settings)

    # ---- the Calculations menu's fits
    def geometry_inputs(self):
        """(scans, alpha, centres, g_l2, g_l3, left out) for g_l2 and g_l3, as the main window's dialogs take them:
        the incidence of each scan (``alignment.incidence_deg``) and its fitted centre to 3 decimals (the SpecPlot's
        ``scanCenter``); the scans on show without a fitted centre are left out (their reason)."""
        from lss_core import alignment
        r = self.result
        if r is None or self.exp is None:
            raise ValueError('fit the scans first: the centres come from their fits')
        used, left = [], {}
        for n in self.scans:
            f = r.fits.get(n)
            if n in r.failed:
                left[n] = str(r.failed[n])
            elif f is None or not f.peaks:
                left[n] = 'no fitted centre (%s)' % (getattr(f, 'kind', '') or 'not fitted')
            else:
                used.append(n)
        alpha, g_l2, g_l3 = [], [], []
        for n in used:
            p = self.exp.scans[n].parameters
            try:
                alpha.append(alignment.incidence_deg(p))
            except (KeyError, TypeError, IndexError):
                raise ValueError('S# %d has no Q or wavelength in its header' % n)
            g_l2.append(p.get('g_l2'))
            g_l3.append(p.get('g_l3'))
        centres = [float(format(r.fits[n].peaks[0].centre, '.3f')) for n in used]
        return used, alpha, centres, g_l2, g_l3, left

    def geometry(self, kind):
        """``alignment.fit_g_l2`` (kind 'g_l2') or ``fit_g_l3`` of the scans on show with a fitted centre; a ValueError
        says why not. Kept in ``last_tool`` with the dialog's lines."""
        from lss_core import alignment
        try:
            scans, alpha, centres, g_l2, g_l3, left = self.geometry_inputs()
            olds = g_l2 + (g_l3 if kind == 'g_l3' else [])
            if any(v is None for v in olds):
                raise ValueError('a scan has no %s in its header' % ('g_l2' if kind == 'g_l2' else 'g_l2 or g_l3'))
            try:
                fit = (alignment.fit_g_l2(alpha, centres, g_l2) if kind == 'g_l2' else
                       alignment.fit_g_l3(alpha, centres, g_l2, g_l3))
            except ValueError as e:
                raise ValueError('%s%s' % (e, '' if not left else '; left out: ' + '; '.join(
                    'S# %d %s' % kv for kv in left.items())))
        except ValueError as e:
            self.last_tool = (kind, e, [])
            raise
        lines = alignment.geometry_lines(fit, scans, g_l2, g_l3)
        if left:
            lines += ['', 'left out: ' + '; '.join('S# %d %s' % kv for kv in left.items())]
        self.last_tool = (kind, fit, lines)
        return fit

    def absorber_scan(self):
        """The first scan on show whose first column is Absorber (``calabsrat``'s test), or None."""
        for n in self.scans:
            s = self.exp.scans.get(n) if self.exp is not None else None
            if s is not None and next(iter(s.columns or {}), None) == 'Absorber':
                return n
        return None

    def absorber_ratio(self, scan=None):
        """``alignment.fit_absorber_ratio`` of an absorber scan (default: the first on show), as ``calabsrat``: the y
        column on show as the counts, with Monc and Seconds. A ValueError says why not."""
        from lss_core import alignment
        try:
            n = self.absorber_scan() if scan is None else int(scan)
            if n is None or self.exp is None:
                raise ValueError('no absorber scan on show (its first column is Absorber)')
            s = self.exp.scans[n]
            if next(iter(s.columns or {}), None) != 'Absorber':
                raise ValueError('S# %d is not an absorber scan (its first column is not Absorber)' % n)
            _x, y, _m = columns_for(s, self.settings)
            missing = [c for c in (y, 'Monc', 'Seconds') if c not in s.columns]
            if missing:
                raise ValueError('S# %d has no column %s' % (n, ', '.join(missing)))
            fit = alignment.fit_absorber_ratio(s.columns['Absorber'], s.columns[y], s.columns['Monc'],
                                               s.columns['Seconds'])
        except ValueError as e:
            self.last_tool = ('absorber', e, [])
            raise
        self.last_tool = ('absorber', fit, absorber_lines(n, fit))
        self.last_tool_scan = n
        return fit

    # ---- saving and exporting
    def result_provenance(self):
        """The curves' provenance joined (#961 row 6, as ``ReducePage.export_provenance``): a row per point of each
        scan on show."""
        from lss_core.prereduce import Provenance
        r = self.result
        curves = (r.curves or {}) if r is not None else {}
        return Provenance.combined([getattr(curves.get(n), 'provenance', None) for n in self.scans],
                                   'Experiment.curve')

    def items(self, st=None):
        """The 'scan' items of the result on show, as the SpecPlot's Save shapes them (``live.item_for``), each with
        its recipe and the fit's numbers in its settings; with the settings the result was made with
        (``save_settings``)."""
        from lss_core import live
        r = self.result
        st = self.save_settings(st)
        out = []
        if r is None:
            return out
        for n in self.scans:
            c = r.curves.get(n)
            if c is None:
                continue
            x, y, mon = r.columns[n]
            recipe = script_line(n, x, y, st)
            _kind, its = live.item_for(live.parse(recipe), c, [n])
            it = its[0]
            it['settings'] = dict(x=x, y=y, monitor=mon, monitor_gain=bool(st.get('monitor_gain')),
                                  per_photon=bool(st.get('per_photon')), absorbers_out=bool(st.get('absorbers_out')),
                                  fit=fit_numbers(r.fits.get(n)), height_scan=height_numbers(r.height.get(n)))
            it['recipe'] = recipe
            out.append(it)
        return out

    def save_items(self, st):
        """Each curve on show as a 'scan' item with its recipe (``items``), which base.ExperimentModel.save writes
        into the workbook in the output folder (once per scans and settings with ``auto``, a curve already stored
        with the same content not stored again)."""
        return [('scan', it) for it in self.items(st)]

    def export(self, stem):
        """Each curve on show as text, ``<stem>_<scan>_<x>_<y>[_<monitor>].txt`` as the SpecPlot's Export names it:
        the curve's columns (``CurveResult.columns``) in its format. Returns the paths written."""
        r = self.result
        if r is None or not r.curves:
            raise ValueError('fit first: there is nothing to export')
        paths = []
        for n in self.scans:
            c = r.curves.get(n)
            if c is None:
                continue
            x, y, mon = r.columns[n]
            path = '%s_%d_%s_%s%s.txt' % (stem, n, x, y, '_' + mon if mon else '')
            np.savetxt(path, np.column_stack([c.x, c.y, c.err]), fmt='%.4f\t%.4e\t%.4e', header='\t'.join(c.columns))
            paths.append(path)
        return paths


def provenance(model):
    """The one line under the result: scans, columns, monitor and options, saved. With a result, the settings it was
    made with (``made_settings``, as a save writes them), never newer ones on show (M2 of the final review: after
    "/ photon" was ticked, the line said "per photon" above a curve normalised by the gain)."""
    st = model.made_settings if model.result is not None and model.made_settings is not None else model.settings
    bits = [model.label or series_label(model.scans)]
    bits.append('x %s, y %s' % (st.get('x') or 'default', st.get('y') or 'default'))
    if st.get('monitor'):
        known = _divide.monp_gain_known(getattr(model, 'exp', None))      # #961: Monp's gain only where recorded
        bits.append('/ %s%s' % (st['monitor'], ' per photon' + dark_words(st) if st.get('per_photon') else
                                gain_words(st, known)))
    if st.get('absorbers_out'):
        bits.append('absorbers out')
    bits.append('Experiment.curve, peaks.fit_scan')
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- the Input group
class ColumnsBox(QGroupBox):
    """X and Y of the curves and log y: the SpecPlot's display options, shared through the model's settings by Raw
    data and Reduce & fit. A change re-reduces after 0.45 s. What y is divided by, and its absorbers, is the global
    normalisation's (the status bar's norm and absorbers badges, #921), said in a line here."""

    def __init__(self, model):
        super().__init__('Columns')
        self.model = model
        f = QFormLayout(self)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('alignXComboBox')
        addendumtip.tip(self.xCombo, 'The x column of every curve; "default" is each scan\'s own, as the SpecPlot '
                                     'chooses it.', 'exp.align.columns-x')
        f.addRow('X', self.xCombo)
        self.yCombo = QComboBox()
        self.yCombo.setObjectName('alignYComboBox')
        self.yCombo.setToolTip('The y column. "default": each scan\'s last column, as the SpecPlot\'s Y starts. The '
                               'list holds the columns of the first scan on show')
        f.addRow('Y', self.yCombo)
        self.divideLabel = QLabel()
        self.divideLabel.setObjectName('alignDivideLabel')
        self.divideLabel.setEnabled(False)
        addendumtip.tip(self.divideLabel, 'What y is divided by and its absorbers, set for every experiment by the '
                                          'status bar\'s badges.', 'exp.align.divided-by')
        f.addRow('Divided by', self.divideLabel)
        row = QHBoxLayout()
        self.logCheck = QCheckBox('log y')
        self.logCheck.setObjectName('alignLogCheckBox')
        self.logCheck.setToolTip('A log y axis (kept linear when nothing is positive); the result is not remade')
        row.addWidget(self.logCheck)
        f.addRow(row)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DEBOUNCE_MS)
        self.timer.timeout.connect(model.reduce)
        for w in (self.xCombo, self.yCombo):
            w.currentIndexChanged.connect(self.changed)
        self.logCheck.toggled.connect(self.changed)
        model.seriesChanged.connect(self.refill)
        model.settingsChanged.connect(self.sync)
        self.refill()

    def first_scan(self):
        m = self.model
        if m.exp is None:
            return None
        return next((m.exp.scans[n] for n in m.scans if n in m.exp.scans), None)

    def refill(self):
        s = self.first_scan()
        cols = list(s.columns or {}) if s is not None else []
        for combo in (self.xCombo, self.yCombo):
            combo.blockSignals(True)
            combo.clear()
        if s is not None:
            self.xCombo.addItem('default (%s)' % (default_x(s) or 'none'), '')
            self.yCombo.addItem('default (%s)' % (default_y(s) or 'none'), '')
        else:
            self.xCombo.addItem('default', '')
            self.yCombo.addItem('default', '')
        for c in cols:
            for combo in (self.xCombo, self.yCombo):
                combo.addItem(c, c)
        for combo in (self.xCombo, self.yCombo):
            combo.blockSignals(False)
        self.sync()

    def sync(self):
        """The controls from the model's settings (another page changed them, or another series is on show)."""
        st = self.model.settings
        for combo, key in ((self.xCombo, 'x'), (self.yCombo, 'y')):
            combo.blockSignals(True)
            want = st.get(key) or ''
            k = combo.findData(want)
            if k < 0:                      # a column the first scan lacks: listed, so that the choice shows
                combo.addItem('%s (not in the first scan)' % want, want)
                k = combo.count() - 1
            combo.setCurrentIndex(k)
            combo.blockSignals(False)
        self.logCheck.blockSignals(True)
        self.logCheck.setChecked(bool(st.get('log')))
        self.logCheck.blockSignals(False)
        self.divideLabel.setText(divide_text(st, _divide.monp_gain_known(self.model.exp)))

    def changed(self, *_a):
        m = self.model
        before = m.settings_key()
        st = m.settings
        st['x'] = self.xCombo.currentData() or None
        st['y'] = self.yCombo.currentData() or None
        st['log'] = self.logCheck.isChecked()
        m.settingsChanged.emit()
        if m.settings_key() != before and m.scans:
            self.timer.start()


def _log_y(ax, want):
    """A log y axis when asked and something positive is drawn (the SpecPlot's rule), else linear."""
    if not want:
        return
    for l in ax.lines:
        v = np.asarray(l.get_ydata(), float)
        if np.any(np.isfinite(v) & (v > 0)):
            ax.set_yscale('log')
            return


def _status_text(m):
    r = m.result
    if m.error is not None:
        return '<span style="color:#a00000">Not made: %s</span>' % m.error
    if m.running:
        return 'Fitting…'
    if r is None:
        return ('Choose scans: select a series, or any scans, in the Data dock.' if m.exp is not None else
                'Open a SPEC file (File › Open).')
    bits = ['%s: %d curve%s' % (m.label, len(r.curves), '' if len(r.curves) == 1 else 's')]
    if r.failed:
        bits.append('not made: %s' % '; '.join('S# %d (%s)' % (n, e) for n, e in r.failed.items()))
    if m.last_saved and m.current():
        bits.append('saved %s' % m.last_saved)
    return ', '.join(bits) + '.'


def _curve_axes_labels(ax, r, scans):
    c = next((r.curves[n] for n in scans if n in r.curves), None)
    if c is not None:
        ax.set_xlabel(c.columns[0])
        ax.set_ylabel(c.columns[1])


# ---------------------------------------------------------------- Raw data

class RawPage(QWidget):
    """Alignment & beam › Raw data: every scan on show, overlaid, as the SpecPlot draws it."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('alignRawPage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Alignment & beam · Raw data', 'Any scan, as measured: one column against another, '
                                 'over a monitor (Experiment.curve, the SpecPlot\'s curve)')
        self.columns = ColumnsBox(model)
        lv.addWidget(self.columns)
        self.status = QLabel('')
        self.status.setObjectName('alignRawStatusLabel')
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('Scans on show', height=320, tip='Every scan on show, y ± its error.')
        c.setObjectName('alignRawCard')
        c.setToolTip('Each scan in its colour (the atlas\'s eight), joined in the order measured; the fits are on '
                     'Reduce & fit')
        h.addWidget(c, 1)
        model.reduced.connect(self.draw)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.draw)
        model.busy.connect(self.draw)
        self.draw()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.draw()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)     # after a chooser's own reduce: once, not twice

    def draw(self, *_a):
        m, r = self.model, self.model.result
        self.status.setText(_status_text(m))
        self.fig.clf()
        ax = self.fig.add_subplot(111)
        if r is None or not r.curves:
            message_on(ax, 'Fitting…' if m.running else ('Not made: %s' % m.error if m.error else
                                                         'Choose scans: they are drawn here'))
            self.can.draw_idle()
            return
        for k, n in enumerate(m.scans):
            c = r.curves.get(n)
            if c is None:
                continue
            ax.errorbar(c.x, c.y, c.err, fmt='o-', ms=3, lw=0.8, elinewidth=0.6, color=SCAN_COLOURS[k % len(
                SCAN_COLOURS)], label='S# %d' % n)
        _curve_axes_labels(ax, r, m.scans)
        _log_y(ax, m.settings.get('log'))
        ax.legend(fontsize=7, frameon=False, ncol=2)
        self.can.draw_idle()


# ---------------------------------------------------------------- Reduce & fit

FIT_COLUMNS = ['scan', 'kind', 'centre', 'FWHM', 'height / step', 'χ²/dof']


def _pm(v, e):
    if v is None or not np.isfinite(v):
        return '—'
    return '%.5g ± %.2g' % (v, e) if e is not None and np.isfinite(e) else '%.5g' % v


def fit_row(n, f, failed=None):
    """The fits table's cells for scan ``n``'s fit ``f`` (``peaks.fit_scan``), and the row's tooltip."""
    if failed is not None:
        return ['S# %d' % n, 'not made', '—', '—', '—', '—'], str(failed)
    if f is None:
        return ['S# %d' % n, 'not fitted', '—', '—', '—', '—'], 'The fit is off'
    kind = getattr(f, 'kind', '') or 'no fit'
    chi = '%.3g' % f.chi2_dof if f.chi2_dof is not None and np.isfinite(f.chi2_dof) else '—'
    if not f.peaks:
        return ['S# %d' % n, kind, '—', '—', '—', chi], f.message or kind
    p = f.peaks[0]
    tip = f.summary()
    if kind == 'box' and getattr(f, 'edges', None):
        tip += '; edge widths %.4g, %.4g' % (abs(f.edges[0][1]), abs(f.edges[1][1]))
    return ['S# %d' % n, kind, _pm(p.centre, p.centre_err), _pm(p.fwhm, p.fwhm_err), _pm(p.height, p.height_err),
            chi], tip


def height_text(r, scans):
    """The half-cut beam size of each sample-height scan on show: its super-Gaussian's summary (lss_core's)."""
    lines = ['S# %d half-cut: %s' % (n, r.height[n].summary('µm', 1000.0)) for n in scans
             if r.height.get(n) is not None]
    return '<br>'.join(lines)


def beam_text(bh, bw):
    """(text, tooltip) of the beam's height and width (``Experiment.beam_height`` / ``beam_width``)."""
    def one(name, v, attr):
        if isinstance(v, Exception):
            return '%s: not made (%s)' % (name, v), str(v)
        val = getattr(v, attr)
        notes = [v.note] if v.note else []
        refused = getattr(v, 'refused', None) or []
        if refused:
            notes.append('not used: ' + '; '.join('S# %d (%s)' % (e.scan, e.why) for e in refused))
        tip = '%s: %s' % (name, ' · '.join(notes) or v.source)
        if val is None:
            return '%s: none (%s)' % (name, v.source or 'no source'), tip
        return '%s %.4g mm (%s)' % (name, val, v.source), tip
    th, tiph = one('beam height', bh, 'height_mm')
    tw, tipw = one('width', bw, 'width_mm')
    return '%s · %s' % (th, tw), tiph + '\n' + tipw


class ReducePage(base.ExportsOnShow, QWidget):
    """Alignment & beam › Reduce & fit: each scan's shape fit, the half-cut beam size, the beam's size, the
    calibrations of the Calculations menu, and Save. Numbers only. File › Export… writes the curves on show
    (``export_to``, the model's ``export``; the page's Export… went there, #795)."""

    EXPORT_WHAT = 'each curve as text'

    def export_provenance(self):
        """The curves' provenance joined (#938): a row per point of each scan on show."""
        from lss_core.prereduce import Provenance
        r = self.model.result
        curves = (r.curves or {}) if r is not None else {}
        return Provenance.combined([getattr(curves.get(n), 'provenance', None) for n in self.model.scans],
                                   'Experiment.curve')

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('alignReducePage')
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Alignment & beam · Reduce & fit',
                                 'Each scan\'s shape fitted, the beam\'s size, and the g_l2, g_l3 and absorber-ratio '
                                 'calibrations.', 'exp.align.reduce-page')
        self.columns = ColumnsBox(model)
        lv.addWidget(self.columns)
        lv.addWidget(self._tools_box())
        lv.addWidget(self._result_box())
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QSplitter(Qt.Vertical)
        top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        self.fitTable = QTableWidget(0, len(FIT_COLUMNS))
        self.fitTable.setObjectName('alignFitTable')
        self.fitTable.setHorizontalHeaderLabels(FIT_COLUMNS)
        self.fitTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.fitTable.horizontalHeader().setStretchLastSection(True)
        self.fitTable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.fitTable.setSelectionBehavior(QAbstractItemView.SelectRows)
        addendumtip.tip(self.fitTable, 'Each scan\'s shape, a peak, an edge or a box, with its centre and FWHM ± 1σ.',
                        'exp.align.fit-table')
        tv.addWidget(self.fitTable)
        self.heightLabel = QLabel('')
        self.heightLabel.setObjectName('alignHeightLabel')
        self.heightLabel.setWordWrap(True)
        self.heightLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        addendumtip.tip(self.heightLabel, 'A sample-height scan\'s super-Gaussian fit: its FWHM, flatness p and χ²/dof.',
                        'exp.align.height-label')
        tv.addWidget(self.heightLabel)
        self.beamLabel = QLabel('')
        self.beamLabel.setObjectName('alignBeamLabel')
        self.beamLabel.setWordWrap(True)
        self.beamLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        tv.addWidget(self.beamLabel)
        self.provenanceLabel = QLabel('')
        self.provenanceLabel.setObjectName('alignProvenanceLabel')
        self.provenanceLabel.setWordWrap(True)
        self.provenanceLabel.setToolTip('Where the curves on show came from: the scans, the columns, the monitor; '
                                        'each saved curve\'s recipe (exp.curve) is in the workbook')
        tv.addWidget(self.provenanceLabel)
        right.addWidget(top)
        mid = QWidget()
        g = QGridLayout(mid)
        g.setContentsMargins(0, 0, 0, 0)
        c1, self.figF, self.canF = figure_card('Data and fits', height=170,
                                               tip='The data and each fit; the super-Gaussian is dashed.')
        c1.setObjectName('alignFitCard')
        addendumtip.tip(c1, 'Each curve on show ± its error, with its shape fit and a sample-height scan\'s '
                            'super-Gaussian dashed.', 'exp.align.fit-card')
        c2, self.figR, self.canR = figure_card('Residuals (y − fit)/σ', height=170)
        c2.setObjectName('alignResidualCard')
        addendumtip.tip(c2, 'Each curve\'s residuals from its shape fit, (y − fit)/σ, at the measured points.',
                        'exp.align.residual-card')
        c3, self.figT, self.canT = figure_card('g_l2, g_l3 or absorber ratio', height=170)
        c3.setObjectName('alignToolCard')
        addendumtip.tip(c3, 'The last calibration, drawn as the Calculations menu\'s dialog draws it.',
                        'exp.align.tool-card')
        self.toolText = QPlainTextEdit()
        self.toolText.setObjectName('alignToolText')
        self.toolText.setReadOnly(True)
        self.toolText.setToolTip('The numbers of the last calibration, the lines the main window\'s dialog writes '
                                 '(Calculations menu)')
        g.addWidget(c1, 0, 0)
        g.addWidget(c2, 0, 1)
        g.addWidget(c3, 1, 0)
        g.addWidget(self.toolText, 1, 1)
        right.addWidget(mid)
        right.setSizes([220, 600])
        h.addWidget(right, 1)
        model.reduced.connect(self.show_result)
        model.seriesChanged.connect(self.series_changed)
        model.settingsChanged.connect(self.show_result)
        model.saved.connect(self.show_result)
        model.busy.connect(self.show_result)
        self.show_result()

    def _tools_box(self):
        box = QGroupBox('Calibrations')
        v = QVBoxLayout(box)
        self.g_l2Button = QPushButton('g_l2…')
        self.g_l2Button.setObjectName('alignG_l2Button')
        addendumtip.tip(self.g_l2Button, 'Fit the scans\' centres against their incidence for g_l2.',
                        'exp.align.g-l2')
        self.g_l3Button = QPushButton('g_l3…')
        self.g_l3Button.setObjectName('alignG_l3Button')
        self.g_l3Button.setToolTip('As g_l2, for g_l2 − g_l3 from detector-height (oh) scans '
                                   '(lss_core.alignment.fit_g_l3)')
        self.absButton = QPushButton('Absorber ratio…')
        self.absButton.setObjectName('alignAbsorberButton')
        addendumtip.tip(self.absButton, 'Fit the absorber ratio, the source rate and the dead time of an absorber '
                                        'scan.', 'exp.align.absorber')
        self.g_l2Button.clicked.connect(self.run_g_l2)
        self.g_l3Button.clicked.connect(self.run_g_l3)
        self.absButton.clicked.connect(self.run_absorber)
        row = QHBoxLayout()
        row.addWidget(self.g_l2Button)
        row.addWidget(self.g_l3Button)
        v.addLayout(row)
        v.addWidget(self.absButton)
        return box

    def _result_box(self):
        box = QGroupBox('Result')
        v = QVBoxLayout(box)
        row = QHBoxLayout()
        self.saveButton = QPushButton('Save')
        self.saveButton.setObjectName('alignSaveButton')
        self.saveTip = 'Save each curve on show in this SPEC file\'s workbook as a new version, as the SpecPlot does.'
        addendumtip.tip(self.saveButton, self.saveTip, 'specplot.save')
        self.saveButton.clicked.connect(self.save)
        row.addWidget(self.saveButton)
        v.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName('alignStatusLabel')
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.status)
        return box

    def showEvent(self, ev):
        super().showEvent(ev)
        self.model.ensure()

    def series_changed(self):
        self.show_result()
        if self.isVisible():
            QTimer.singleShot(0, self.model.ensure)

    def save(self):
        try:
            rid = self.model.save(auto=False)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not saved: %s' % e)
            return
        if rid is None:
            self.status.setText('Nothing to save: fit first.')

    def has_export(self):
        """File › Export…: a fit with a curve on show (the model's ``export`` writes each as
        ``<stem>_<scan>_<x>_<y>[_<monitor>].txt``, as the SpecPlot's Export names it)."""
        r = self.model.result
        return r is not None and bool(r.curves)

    # ---- the result
    def show_result(self, *_a):
        m, r = self.model, self.model.result
        self.status.setText(_status_text(m))
        self.provenanceLabel.setText('<span style="color:%s">provenance: %s%s</span>' % (
            MUTED, provenance(m), '' if r is None or m.current() else ' · <b>settings changed since</b>'))
        for b in (self.g_l2Button, self.g_l3Button, self.absButton):
            b.setEnabled(r is not None)
        stale = r is not None and not m.current()  # a change waits to be reduced: Save would write the old result
        self.saveButton.setEnabled(r is not None and not stale)
        addendumtip.tip(self.saveButton, base.SAVE_STALE_TIP if stale else self.saveTip, 'specplot.save')
        self.fill_table()
        if r is None:
            self.heightLabel.setText('')
            self.beamLabel.setText('')
            self.beamLabel.setToolTip('')
        else:
            text = height_text(r, m.scans)
            self.heightLabel.setText(text or '<span style="color:%s">no sample-height scan on show</span>' % MUTED)
            bt, tip = beam_text(r.beam_height, r.beam_width)
            self.beamLabel.setText(bt)
            self.beamLabel.setToolTip('The beam\'s size at the sample for the dose, from the scans on show: the height '
                                      'from their sample-height scans (Experiment.beam_height: 1.0645 × the median '
                                      'rising-edge FWHM), the width from their S1 horizontal slit scans '
                                      '(Experiment.beam_width); the defaults when there are none.\n' + tip)
        self.draw_fits()
        self.draw_tool()

    def fill_table(self):
        m, r = self.model, self.model.result
        t = self.fitTable
        t.setRowCount(0)
        if r is None:
            return
        for n in m.scans:
            cells, tip = fit_row(n, r.fits.get(n), r.failed.get(n))
            row = t.rowCount()
            t.insertRow(row)
            for k, text in enumerate(cells):
                it = QTableWidgetItem(text)
                it.setToolTip(tip)
                t.setItem(row, k, it)

    def draw_fits(self):
        from lss_core import residuals
        m, r = self.model, self.model.result
        self.figF.clf()
        self.figR.clf()
        ax = self.figF.add_subplot(111)
        rax = self.figR.add_subplot(111)
        if r is None or not r.curves:
            text = 'Fitting…' if m.running else ('Not made: %s' % m.error if m.error else 'Choose scans')
            message_on(ax, text)
            message_on(rax, text)
            self.canF.draw_idle()
            self.canR.draw_idle()
            return
        drawn = False
        for k, n in enumerate(m.scans):
            c = r.curves.get(n)
            if c is None:
                continue
            colour = SCAN_COLOURS[k % len(SCAN_COLOURS)]
            ax.errorbar(c.x, c.y, c.err, fmt='o', ms=3, elinewidth=0.6, color=colour, label='S# %d' % n)
            f = r.fits.get(n)
            if f is not None and f.peaks and len(c.x):
                xf = np.linspace(np.nanmin(c.x), np.nanmax(c.x), 400)
                ax.plot(xf, f.model(xf), '-', lw=1.2, color=colour,
                        label=residuals.chi2_label('fit (%s)' % getattr(f, 'kind', 'peak'), f.chi2_dof))
                residuals.draw(rax, c.x, c.y, f.model(c.x), sigma=c.err, color=colour, label='S# %d' % n)
                drawn = True
            sg = r.height.get(n)
            if sg is not None and sg.ok and len(c.x):
                xf = np.linspace(np.nanmin(c.x), np.nanmax(c.x), 400)
                ax.plot(xf, sg.model(xf), '--', lw=1.0, color=colour, label='super-Gaussian (p %.2f)' % sg.p)
        _curve_axes_labels(ax, r, m.scans)
        _log_y(ax, m.settings.get('log'))
        ax.legend(fontsize=6, frameon=False, ncol=2)
        if drawn:
            rax.set_xlabel(ax.get_xlabel())
        else:
            message_on(rax, 'No fit with a shape: no residuals')
        self.canF.draw_idle()
        self.canR.draw_idle()

    # ---- the calibrations
    def run_g_l2(self):
        self.run_geometry('g_l2')

    def run_g_l3(self):
        self.run_geometry('g_l3')

    def run_geometry(self, kind):
        try:
            self.model.geometry(kind)
        except ValueError:
            pass                                   # kept in last_tool, said by draw_tool
        self.draw_tool()

    def run_absorber(self):
        try:
            self.model.absorber_ratio()
        except ValueError:
            pass
        self.draw_tool()

    def draw_tool(self):
        tool = self.model.last_tool
        self.figT.clf()
        ax = self.figT.add_subplot(111)
        if tool is None:
            message_on(ax, 'g_l2…, g_l3… or Absorber ratio…: drawn here')
            self.toolText.setPlainText('')
            self.canT.draw_idle()
            return
        kind, fit, lines = tool
        name = {'g_l2': 'g_l2', 'g_l3': 'g_l3', 'absorber': 'Absorber ratio'}[kind]
        if isinstance(fit, Exception):
            message_on(ax, '%s not fitted: %s' % (name, fit))
            self.toolText.setPlainText('%s not fitted: %s' % (name, fit))
            self.canT.draw_idle()
            return
        if kind == 'absorber':
            x = np.asarray(fit.absorber, float)
            ax.plot(x, np.exp(fit.y), 'o', ms=4, color='r', label='S# %d' % self.model.last_tool_scan)
            xf = np.linspace(np.nanmin(x), np.nanmax(x), 200) if len(x) else x
            ax.plot(xf, fit.model(xf), '-', color='b', lw=1.2, label='fit')
            ax.set_xlabel('Absorber Number')
            ax.set_ylabel('Intensity')
            _log_y(ax, True)
        else:
            a = np.asarray(fit.alpha, float)
            ax.plot(a, fit.centre, 'o', ms=4, color='r', label='centres')
            af = np.linspace(np.nanmin(a), np.nanmax(a), 200)
            ax.plot(af, fit.model(af), '-', color='b', lw=1.2,
                    label=('g_l2= %.3f' if kind == 'g_l2' else 'g_l2-g_l3= %.3f') % fit.length)
            ax.set_xlabel('Alpha [Degrees]')
            ax.set_ylabel('Sh_Center [mm]' if kind == 'g_l2' else 'Oh_Center [mm]')
        ax.legend(fontsize=7, frameon=False)
        self.toolText.setPlainText('\n'.join(lines))
        self.canT.draw_idle()


# ---------------------------------------------------------------- Dynamics & burn

def timeline_job(exp, divide=None):
    """The session's timeline (``timeline.build``, its height fits over the global divisor ``divide``, #921) and
    Monc per second (``timeline.column_rate``, the monitor's own rate: what the beam did), in a Worker."""
    from lss_core import timeline
    from . import divide as D
    dv = D.divide_by(divide)
    return (timeline.build(exp, **({} if dv is None else {'divide_by': dv})),
            timeline.column_rate(exp, 'Monc', 'Seconds'))


class DynamicsPage(QWidget):
    """Alignment & beam › Dynamics & burn: the sample height over the session, each "set sh 0" marked, and Monc per
    second, from the timeline's model (``lss_core.timeline``, the Timeline tab's)."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('alignDynamicsPage')
        self.timeline = None              # (Timeline, Monc per second) of ``drawn_for``
        self.drawn_for = None             # the Experiment the timeline is of
        self.running = False
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Alignment & beam · Dynamics & burn', 'How the sample height and the beam\'s '
                                 'monitor change over the session: the Timeline tab\'s model (lss_core.timeline)')
        box = QGroupBox('Session')
        v = QVBoxLayout(box)
        self.runButton = QPushButton('Make the session timeline')
        self.runButton.setObjectName('alignTimelineButton')
        addendumtip.tip(self.runButton, 'Read the whole file\'s timeline: every sample-height scan, every "set sh 0" '
                                        'and Monc per second.', 'exp.align.timeline-button')
        self.runButton.clicked.connect(self.run)
        v.addWidget(self.runButton)
        self.status = QLabel('')
        self.status.setObjectName('alignTimelineStatusLabel')
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        lv.addWidget(box)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figH, self.canH = figure_card('Sample height', height=200,
                                               tip='Sample height over the session, each sh scan\'s super-Gaussian '
                                                   'centre, with "set sh 0" marked.')
        c1.setObjectName('alignHeightCard')
        addendumtip.tip(c1, 'Each sample-height scan\'s centre ± 1σ at its time, with a red line at each "set sh 0".',
                        'exp.align.height-card')
        c2, self.figM, self.canM = figure_card('Monc per second', height=200, tip='Monc per second over the session.')
        c2.setObjectName('alignMoncCard')
        c2.setToolTip('Monc divided by Seconds at each point (timeline.column_rate), at the middle of its count, one '
                      'line per scan')
        rv.addWidget(c1, 1)
        rv.addWidget(c2, 1)
        h.addWidget(right, 1)
        model.seriesChanged.connect(self.file_changed)
        self.draw()

    def file_changed(self):
        if self.model.exp is not self.drawn_for:
            self.timeline, self.drawn_for = None, None
            self.draw()

    def run(self):
        exp = self.model.exp
        if exp is None:
            self.status.setText('Open a SPEC file first.')
            return
        self.running = True
        self.runButton.setEnabled(False)
        w = Worker(functools.partial(timeline_job, exp, self.model.settings.get('divide')))    # #921
        w.exp = exp                       # what the result is of: checked when it arrives
        w.done.connect(self._timeline_done)
        self._worker = w
        self.draw()
        w.start()

    @pyqtSlot(object)
    def _timeline_done(self, out):
        w = self.sender()
        self.running = False
        self.runButton.setEnabled(True)
        if w is None or getattr(w, 'exp', None) is not self.model.exp:
            self.draw()                   # another file opened meanwhile: dropped
            return
        self.drawn_for = w.exp
        self.timeline = out
        self.draw()

    def draw(self):
        self.figH.clf()
        self.figM.clf()
        ah, am = self.figH.add_subplot(111), self.figM.add_subplot(111)
        out = self.timeline
        if self.running:
            text = 'Making the session timeline…'
        elif isinstance(out, Exception):
            text = 'No timeline: %s' % out
        elif out is None:
            text = ('Press Make the session timeline' if self.model.exp is not None else 'Open a SPEC file')
        else:
            text = None
        if text is not None:
            self.status.setText(text)
            message_on(ah, text)
            message_on(am, text)
            self.canH.draw_idle()
            self.canM.draw_idle()
            return
        tl, rate = out
        t0, _t1 = tl.range()
        if t0 is None:
            message_on(ah, 'No dated scans in this file')
            message_on(am, 'No dated scans in this file')
            self.status.setText('No dated scans in this file.')
            self.canH.draw_idle()
            self.canM.draw_idle()
            return
        ok = [hs for hs in tl.heights if hs.fit is not None and hs.fit.ok]
        if ok:
            ah.errorbar([(hs.t - t0) / 3600.0 for hs in ok], [hs.fit.centre for hs in ok],
                        [hs.fit.centre_err for hs in ok], fmt='o', ms=4, color='#2f6fdf', label='sh scan centre')
        zeros = tl.of_kind('set-zero')
        for k, e in enumerate(zeros):
            ah.axvline((e.t - t0) / 3600.0, color=SET_ZERO_COLOUR, lw=1, ls='--',
                       label='set sh 0' if k == 0 else None)
        if not ok and not zeros:
            message_on(ah, 'No sample-height scan fitted, and no "set sh 0", in this file')
        else:
            ah.set_xlabel('hours since the first scan')
            ah.set_ylabel('sh centre (mm)')
            ah.legend(fontsize=7, frameon=False)
        good = np.isfinite(rate.t) & np.isfinite(rate.y) if len(rate.t) else np.zeros(0, bool)
        if good.any():
            for n in np.unique(rate.scans[good]):
                sel = good & (rate.scans == n)
                am.plot((rate.t[sel] - t0) / 3600.0, rate.y[sel], '.-', ms=2, lw=0.8, color='#00838f')
            am.set_xlabel('hours since the first scan')
            am.set_ylabel('Monc / s')
        else:
            message_on(am, 'No Monc with Seconds in this file')
        self.status.setText('%d sample-height scan%s fitted of %d, %d "set sh 0"; Monc per second over %d scans.' % (
            len(ok), '' if len(ok) == 1 else 's', len(tl.heights), len(zeros),
            len(np.unique(rate.scans[good])) if good.any() else 0))
        self.canH.draw_idle()
        self.canM.draw_idle()


# ---------------------------------------------------------------- Compare

class ComparePage(base.ComparePage):
    """Alignment & beam › Compare: the 'scan' curves saved in the workbook (made here or in the SpecPlot), ticked to
    overlay, with a linear ratio to the first ticked (``base.ComparePage``: only curves of the first's columns are
    compared) and each one's fitted centre against its scan."""

    def __init__(self, model):
        # Set before the base's __init__, which calls read_more and draw_more (at its first refresh): they use it.
        self.centres = {}                 # rid -> (centre, its error) of the item's first fitted peak
        super().__init__(model, 'scan', label=None, x_label='x', ratio='linear', prefix='align',
                         title='Alignment & beam · Compare')

    def build_more(self):
        c2, self.figC, self.canC = figure_card('Fitted centres', height=160,
                                               tip='Each ticked curve\'s fitted centre against its scan.')
        c2.setObjectName('alignCompareCentreCard')
        c2.setToolTip('The first fitted peak, edge or box of each ticked curve, ± 1σ, as saved with it (the '
                      'workbook\'s Fits sheet); curves saved without a fit are not drawn')
        self.cards.addWidget(c2, 1)

    def read_more(self, wb):
        self.centres = {}
        for r in wb.fits():
            if r.get('kind') == 'scan' and int(r.get('peak') or 0) == 1 and r['id'] not in self.centres:
                self.centres[r['id']] = (r.get('centre'), r.get('centre_err'))

    def draw_more(self, shown):
        self.figC.clf()
        ac = self.figC.add_subplot(111)
        pts = [(e.scans[0], self.centres[e.rid]) for e in shown if e.scans and e.rid in self.centres
               and self.centres[e.rid][0] is not None]
        if not shown:
            message_on(ac, 'No curve ticked')
        elif pts:
            for k, (n, (c, ce)) in enumerate(pts):
                ac.errorbar([n], [c], [ce] if ce is not None else None, fmt='o', ms=4,
                            color=SCAN_COLOURS[k % len(SCAN_COLOURS)])
            ac.set_xlabel('scan')
            ac.set_ylabel('fitted centre')
        else:
            message_on(ac, 'No ticked curve was saved with a fit')
        self.canC.draw_idle()

PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}
Model = AlignModel                    # the registry of expgui/window.py asks every experiment module for Model and PAGES
