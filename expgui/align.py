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
  and the residuals, g_l2 / g_l3 / absorber ratio, Save and Export.
- ``DynamicsPage``: the sample height over the session with every "set sh 0", and Monc per second
  (``lss_core.timeline``), made in a thread on request.
- ``ComparePage``: the 'scan' curves saved in the workbook, overlaid, with a linear ratio to the first ticked
  (``compare.linear_ratio``) and each one's fitted centre against its scan.

No verdict and no threshold is shown: the owner gives none for alignment.
"""
import functools
import math
import os
from dataclasses import dataclass, field

import numpy as np
from PyQt5.QtCore import QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout,
                             QGroupBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
                             QPlainTextEdit, QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from . import base
from .base import MUTED, ExperimentModel, Worker, figure_card, left_column, message_on, scans_text, series_label

from views.plot import SCAN_COLOURS

KINDS = ('alignment', 'direct_beam')
DEFAULTS = dict(x=None, y=None, monitor='Monc', monitor_gain=True, per_photon=False, log=False, fit=True)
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
    return dict(monitor=st.get('monitor') or None, monitor_gain=bool(st.get('monitor_gain')),
                per_photon=bool(st.get('per_photon')), fit=bool(st.get('fit', True)))


def script_line(scan, x, y, st):
    """The ``lss_core`` call that remakes one curve (its recipe): ``Experiment.curve`` with every option named."""
    kw = curve_kwargs(st)
    return ('curve = exp.curve(%d, %r, %r, monitor=%r, monitor_gain=%r, per_photon=%r, fit=%r)'
            % (int(scan), x, y, kw['monitor'], kw['monitor_gain'], kw['per_photon'], kw['fit']))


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

def geometry_lines(kind, fit, scans, g_l2, g_l3=None):
    """The lines the main window's g_l2 or g_l3 dialog writes (``g_l2plot``, ``g_l3plot``) for ``fit`` (a
    ``lss_core.alignment.GeometryFit``) of ``scans``, with the old values ``g_l2`` (and ``g_l3``) per scan. The scan
    column holds the scan number (the dialogs print it plus one, a leftover of row indices)."""
    nom, cen = ('Sh Nom', 'Sh Cen') if kind == 'g_l2' else ('Oh Nom', 'Oh Cen')
    out = []
    for title, nominal in ((':Old Values:', fit.old_nominal), (':New Values:', fit.new_nominal)):
        out += [title, '-----------------------------------------', 'Scan \t Alpha \t %s \t %s \t N-C' % (nom, cen)]
        for j, n in enumerate(scans):
            out.append('%d \t %.5f \t %.4f\t %.4f \t %.4f ' % (n, fit.alpha[j], nominal[j], fit.centre[j],
                                                               nominal[j] - fit.centre[j]))
        out.append('')
    if kind == 'g_l2':
        out += ['old g_l2\t= %.3f' % g_l2[0], 'new g_l2\t= %.3f' % fit.length, 'offset\t= %.3f' % fit.offset]
    else:
        out += ['old (g_l2-g_l3)\t= %.3f' % (g_l2[0] - g_l3[0]), 'new (g_l2-g_l3)\t= %.3f' % fit.length,
                'offset\t\t= %.3f' % fit.offset]
    return out


def absorber_lines(scan, fit):
    """The fields of the main window's absorber-ratio dialog (``calabsrat``), one per line."""
    return ['Scan:\t%d' % scan, 'Absorber Ratio:\t%s%s' % (fit.ratio, '' if fit.converged else ' (not converged)'),
            'I_source (ph/s):\t%.3e' % fit.source, 'Dead time (S):\t%.3e' % fit.dead]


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
        bh = exp.beam_height(list(scans))          # the sample-height scans among them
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
    settingsChanged = pyqtSignal()        # a page changed the settings: the other pages' controls follow

    KINDS = KINDS
    NAME = 'alignment'
    DEFAULTS = DEFAULTS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.last_tool = None             # (kind, fit or exception, lines) of the last g_l2 / g_l3 / absorber ratio
        self.last_tool_scan = None        # the absorber scan of the last absorber ratio

    def open(self, spec, out_dir=None, series=None):
        """Open the SPEC file as every experiment does, then list the file's own alignment scans after the routed
        series (``scan_series``): most belong to no series, so the Series combo would otherwise say none."""
        super().open(spec, out_dir, series)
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

    def settings_key(self, st=None):
        st = st or self.settings
        return tuple(sorted((k, str(v)) for k, v in st.items() if k not in DISPLAY_ONLY))

    def ensure(self):
        """Reduce the scans on show when they have no result yet (a page put on show)."""
        if self.exp is not None and self.scans and self.result is None and self.error is None and not self.running:
            self.reduce()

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
        lines = geometry_lines(kind, fit, scans, g_l2, g_l3)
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
                                  per_photon=bool(st.get('per_photon')), fit=fit_numbers(r.fits.get(n)),
                                  height_scan=height_numbers(r.height.get(n)))
            it['recipe'] = recipe
            out.append(it)
        return out

    def save(self, auto=False, note='', settings=None):
        """Each curve on show into the workbook in the output folder, a 'scan' item with its recipe; ``auto``: once
        per scans and settings, and a curve already stored with the same content is not stored again. Returns the
        first id, or None (nothing to save)."""
        from lss_core import workbook
        if self.result is None:
            return None
        st = self.save_settings(settings)          # the settings the result was made with, never newer ones
        key = self.save_key(settings)
        if auto and key in self.saved_keys:
            return self.saved_keys[key]
        items = self.items(st)
        if not items:
            return None
        wb = workbook.Workbook(self.workbook_path())
        first, added = None, False
        for it in items:
            recipe = it.pop('recipe')
            if auto:
                same = wb.find_content(workbook.content_key('scan', **it))
                if same is not None:
                    first = first or same
                    continue
            rid = wb.add_result('scan', note=note, recipe=recipe, origin='auto' if auto else 'user', **it)
            first, added = first or rid, True
        if added:
            wb.save()
        self.saved_keys[key] = first
        self.last_saved = first
        self.saved.emit(str(first))
        return first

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
    """The one line under the result: scans, columns, monitor and options, saved."""
    st = model.settings
    bits = [model.label or series_label(model.scans)]
    bits.append('x %s, y %s' % (st.get('x') or 'default', st.get('y') or 'default'))
    if st.get('monitor'):
        bits.append('/ %s%s' % (st['monitor'], ' per photon' if st.get('per_photon') else
                                ' × gain' if st.get('monitor_gain') else ''))
    bits.append('Experiment.curve, peaks.fit_scan')
    if model.last_saved and model.current():
        bits.append('saved %s' % model.last_saved)
    return ' · '.join(bits)


# ---------------------------------------------------------------- the Input group

class SeriesBox(base.SeriesBox):
    """Alignment's Input group: its routed series, typed scans, or any scan picked in the selector."""

    def __init__(self, model):
        super().__init__(model, KINDS, 'align', title='Input', selector=True)
        self.combo.setToolTip('The alignment and direct-beam series the scan identification (lss_core.series) found '
                              'in the open SPEC file; most alignment scans belong to none, so pick them in the list '
                              'below. Choosing one puts it on show on every Alignment & beam page')


class ColumnsBox(QGroupBox):
    """X, Y and the monitor of the curves, the gain and photon options and log y: the SpecPlot's display options,
    shared through the model's settings by Raw data and Reduce & fit. A change re-reduces after 0.45 s."""

    def __init__(self, model):
        super().__init__('Columns')
        self.model = model
        f = QFormLayout(self)
        self.xCombo = QComboBox()
        self.xCombo.setObjectName('alignXComboBox')
        self.xCombo.setToolTip('The x column of every curve. "default": each scan\'s own, as the SpecPlot chooses it '
                               '(the first column; the index an hklscan moves). A sample-height scan is fitted with '
                               'the height-scan options only against its own motor')
        f.addRow('X', self.xCombo)
        self.yCombo = QComboBox()
        self.yCombo.setObjectName('alignYComboBox')
        self.yCombo.setToolTip('The y column. "default": each scan\'s last column, as the SpecPlot\'s Y starts. The '
                               'list holds the columns of the first scan on show')
        f.addRow('Y', self.yCombo)
        self.monCombo = QComboBox()
        self.monCombo.setObjectName('alignMonitorComboBox')
        self.monCombo.setToolTip('Divide y by this column (Monc by default, as the SpecPlot normalises); "none" plots '
                                 'the counts as recorded. Errors: √N, over a monitor √(y/m² + y²/m³)')
        f.addRow('Monitor', self.monCombo)
        row = QHBoxLayout()
        self.gainCheck = QCheckBox('/ gain')
        self.gainCheck.setObjectName('alignGainCheckBox')
        self.gainCheck.setToolTip('Times Monc\'s gain factor (its amplifier setting, from the header), as the '
                                  'SpecPlot\'s "/ gain"; only for Monc')
        self.photonCheck = QCheckBox('/ photon')
        self.photonCheck.setObjectName('alignPhotonCheckBox')
        self.photonCheck.setToolTip('Per incident photon: Monc turned into photons with its calibration (#292), as '
                                    'the SpecPlot\'s "per photon" monitor; only for Monc')
        self.logCheck = QCheckBox('log y')
        self.logCheck.setObjectName('alignLogCheckBox')
        self.logCheck.setToolTip('A log y axis (kept linear when nothing is positive); the result is not remade')
        for w in (self.gainCheck, self.photonCheck, self.logCheck):
            row.addWidget(w)
        f.addRow(row)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DEBOUNCE_MS)
        self.timer.timeout.connect(model.reduce)
        for w in (self.xCombo, self.yCombo, self.monCombo):
            w.currentIndexChanged.connect(self.changed)
        for w in (self.gainCheck, self.photonCheck, self.logCheck):
            w.toggled.connect(self.changed)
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
        for combo in (self.xCombo, self.yCombo, self.monCombo):
            combo.blockSignals(True)
            combo.clear()
        if s is not None:
            self.xCombo.addItem('default (%s)' % (default_x(s) or 'none'), '')
            self.yCombo.addItem('default (%s)' % (default_y(s) or 'none'), '')
        else:
            self.xCombo.addItem('default', '')
            self.yCombo.addItem('default', '')
        self.monCombo.addItem('none', '')
        for c in cols:
            for combo in (self.xCombo, self.yCombo, self.monCombo):
                combo.addItem(c, c)
        for combo in (self.xCombo, self.yCombo, self.monCombo):
            combo.blockSignals(False)
        self.sync()

    def sync(self):
        """The controls from the model's settings (another page changed them, or another series is on show)."""
        st = self.model.settings
        for combo, key in ((self.xCombo, 'x'), (self.yCombo, 'y'), (self.monCombo, 'monitor')):
            combo.blockSignals(True)
            want = st.get(key) or ''
            k = combo.findData(want)
            if k < 0:                      # a column the first scan lacks: listed, so that the choice shows
                combo.addItem('%s (not in the first scan)' % want, want)
                k = combo.count() - 1
            combo.setCurrentIndex(k)
            combo.blockSignals(False)
        for check, key in ((self.gainCheck, 'monitor_gain'), (self.photonCheck, 'per_photon'),
                           (self.logCheck, 'log')):
            check.blockSignals(True)
            check.setChecked(bool(st.get(key)))
            check.blockSignals(False)

    def changed(self, *_a):
        m = self.model
        before = m.settings_key()
        st = m.settings
        st['x'] = self.xCombo.currentData() or None
        st['y'] = self.yCombo.currentData() or None
        st['monitor'] = self.monCombo.currentData() or None
        st['monitor_gain'] = self.gainCheck.isChecked()
        st['per_photon'] = self.photonCheck.isChecked()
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
        return ('Choose scans: a series, typed scans, or the list (Use selected).' if m.exp is not None else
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
        self.history = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Alignment & beam · Raw data', 'Any scan, as measured: one column against another, '
                                 'over a monitor (Experiment.curve, the SpecPlot\'s curve)')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
        self.columns = ColumnsBox(model)
        lv.addWidget(self.columns)
        self.status = QLabel('')
        self.status.setObjectName('alignRawStatusLabel')
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lv.addWidget(self.status)
        lv.addStretch(1)
        h.addWidget(scroll)
        c, self.fig, self.can = figure_card('Every scan on show, y ± its error', height=320)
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


class ReducePage(QWidget):
    """Alignment & beam › Reduce & fit: each scan's shape fit, the half-cut beam size, the beam's size, the
    calibrations of the Calculations menu, Save and Export. Numbers only."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('alignReducePage')
        self.history = None
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Alignment & beam · Reduce & fit',
                                 'Each scan\'s shape fitted (peaks.fit_scan: a peak, an edge, a box, or none), the '
                                 'beam\'s size, and the g_l2, g_l3 and absorber-ratio calibrations: the SpecPlot\'s '
                                 'fit and the Calculations menu\'s dialogs, through lss_core')
        self.series = SeriesBox(model)
        lv.addWidget(self.series)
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
        self.fitTable.setToolTip('Each scan\'s shape (peaks.fit_scan, the SpecPlot\'s fit): a peak (Gaussian), an '
                                 'edge (its width is the beam\'s, for a half-cut) or a box, whichever the data '
                                 'support by AIC; "flat", "weak" or "no range" when there is no shape to fit. '
                                 'centre and FWHM in x units, ± 1σ. A row\'s tooltip has the whole fit')
        tv.addWidget(self.fitTable)
        self.heightLabel = QLabel('')
        self.heightLabel.setObjectName('alignHeightLabel')
        self.heightLabel.setWordWrap(True)
        self.heightLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.heightLabel.setToolTip('A sample-height scan against sh: the super-Gaussian A exp(−|(h−h0)/w|^p) + b '
                                    '(peaks.fit_super_gaussian, as the SpecPlot\'s F78 line): its FWHM, the '
                                    'flatness p (2 is a Gaussian), its χ²/dof and the Gaussian\'s')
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
        c1, self.figF, self.canF = figure_card('The data and each fit (the super-Gaussian dashed)', height=170)
        c1.setObjectName('alignFitCard')
        c1.setToolTip('Each curve on show (Experiment.curve) ± its error, with its shape fit\'s model '
                      '(peaks.fit_scan\'s FitResult.model on 400 points, χ²/dof in the legend), and a sample-height '
                      'scan\'s super-Gaussian (peaks.fit_super_gaussian) dashed')
        c2, self.figR, self.canR = figure_card('Residuals (y − fit)/σ', height=170)
        c2.setObjectName('alignResidualCard')
        c2.setToolTip('Each curve\'s residuals from its shape fit at the measured points, (y − fit)/σ '
                      '(lss_core.residuals.draw; y − fit where an error is not positive). For a good fit with right '
                      'errors they scatter about 0 with a spread of about 1')
        c3, self.figT, self.canT = figure_card('g_l2, g_l3 or the absorber ratio', height=170)
        c3.setObjectName('alignToolCard')
        c3.setToolTip('The last calibration, drawn as the Calculations menu\'s dialog draws it: g_l2 or g_l3, the '
                      'fitted centres against the incidence and the line offset − length·sin α '
                      '(lss_core.alignment.fit_g_l2 / fit_g_l3); the absorber ratio, the intensity per absorber and '
                      'the fitted model (fit_absorber_ratio)')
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
        self.g_l2Button.setToolTip('Fit the scans\' centres against their incidence: centre = offset − g_l2 sin α '
                                   '(lss_core.alignment.fit_g_l2, the Calculations menu\'s g_l2 dialog). Needs two '
                                   'or more scans at different angles, each with a fitted centre')
        self.g_l3Button = QPushButton('g_l3…')
        self.g_l3Button.setObjectName('alignG_l3Button')
        self.g_l3Button.setToolTip('As g_l2, for g_l2 − g_l3 from detector-height (oh) scans '
                                   '(lss_core.alignment.fit_g_l3)')
        self.absButton = QPushButton('Absorber ratio…')
        self.absButton.setObjectName('alignAbsorberButton')
        self.absButton.setToolTip('Fit the absorber ratio, the source rate and the dead time of an absorber scan '
                                  '(its first column Absorber; the y column on show as the counts, with Monc and '
                                  'Seconds; lss_core.alignment.fit_absorber_ratio, the Calculations menu\'s dialog)')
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
        self.saveTip = ('Save each curve on show in this SPEC file\'s workbook in the output folder, as the '
                        'SpecPlot\'s Save does (a "scan" item with its fit and recipe), as a new version; each result '
                        'is also saved by itself when made')
        self.saveButton.setToolTip(self.saveTip)
        self.saveButton.clicked.connect(self.save)
        self.exportButton = QPushButton('Export…')
        self.exportButton.setObjectName('alignExportButton')
        self.exportButton.setToolTip('Write each curve as text, <name>_<scan>_<x>_<y>[_<monitor>].txt, as the '
                                     'SpecPlot\'s Export: x, y and its error')
        self.exportButton.clicked.connect(self.export)
        row.addWidget(self.saveButton)
        row.addWidget(self.exportButton)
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

    def export(self):
        m = self.model
        if m.result is None or not m.result.curves:
            self.status.setText('Fit first: there is nothing to export.')
            return
        start = os.path.join(m.out_dir or '', os.path.basename(m.spec or 'run'))
        name, _ = QFileDialog.getSaveFileName(self, 'Export the curves (the name gets _<scan>_<x>_<y>.txt)', start)
        if not name:
            return
        if name.endswith('.txt'):
            name = name[:-4]
        try:
            paths = m.export(name)
        except Exception as e:                     # noqa: BLE001 (said)
            self.status.setText('Not exported: %s' % e)
            return
        self.status.setText('Exported: %s' % ', '.join(os.path.basename(p) for p in paths))

    # ---- the result
    def show_result(self, *_a):
        m, r = self.model, self.model.result
        self.status.setText(_status_text(m))
        self.provenanceLabel.setText('<span style="color:%s">provenance: %s%s</span>' % (
            MUTED, provenance(m), '' if r is None or m.current() else ' · <b>settings changed since</b>'))
        for b in (self.exportButton, self.g_l2Button, self.g_l3Button, self.absButton):
            b.setEnabled(r is not None)
        stale = r is not None and not m.current()  # a change waits to be reduced: Save would write the old result
        self.saveButton.setEnabled(r is not None and not stale)
        self.saveButton.setToolTip(base.SAVE_STALE_TIP if stale else self.saveTip)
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

def timeline_job(exp):
    """The session's timeline (``timeline.build``) and Monc per second (``timeline.column_rate``), in a Worker."""
    from lss_core import timeline
    return timeline.build(exp), timeline.column_rate(exp, 'Monc', 'Seconds')


class DynamicsPage(QWidget):
    """Alignment & beam › Dynamics & burn: the sample height over the session, each "set sh 0" marked, and Monc per
    second, from the timeline's model (``lss_core.timeline``, the Timeline tab's)."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('alignDynamicsPage')
        self.history = None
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
        self.runButton.setToolTip('Read the whole file\'s timeline (timeline.build: every sample-height scan with its '
                                  'super-Gaussian, every "set sh 0"), and Monc per second over every scan, in the '
                                  'background; a few seconds on a long file')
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
        c1, self.figH, self.canH = figure_card('Sample height over the session (each sh scan\'s super-Gaussian '
                                               'centre); "set sh 0" marked', height=200)
        c1.setObjectName('alignHeightCard')
        c1.setToolTip('Each sample-height scan\'s centre ± 1σ (peaks.fit_super_gaussian, as the timeline fits it) at '
                      'the scan\'s time; a red line at each "set sh 0" (a new sample, or the same re-referenced). '
                      'Scans whose fit was refused are not drawn')
        c2, self.figM, self.canM = figure_card('Monc per second over the session', height=200)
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
        w = Worker(functools.partial(timeline_job, exp))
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

class ComparePage(QWidget):
    """Alignment & beam › Compare: the 'scan' curves saved in the workbook (made here or in the SpecPlot), ticked to
    overlay, with a linear ratio to the first ticked and each one's fitted centre against its scan."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.setObjectName('alignComparePage')
        self.history = None
        self.entries = []                 # lss_core.compare.Entry of the workbook's 'scan' items
        self.centres = {}                 # rid -> (centre, its error) of the item's first fitted peak
        self.seen = set()                 # rids listed before: a new one comes ticked
        self.listed_for = None            # the workbook listed: ticks and seen ids belong to it
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        scroll, lv = left_column('Alignment & beam · Compare', 'Every scan curve saved in this SPEC file\'s workbook '
                                 '(made here or with the SpecPlot\'s Save), overlaid')
        box = QGroupBox('Saved curves')
        v = QVBoxLayout(box)
        self.list = QListWidget()
        self.list.setObjectName('alignCompareList')
        self.list.setMinimumHeight(220)
        self.list.setToolTip('The workbook\'s "scan" items (lss_core.compare.entries), in the order saved; tick to '
                             'overlay. A new one comes ticked')
        v.addWidget(self.list)
        self.ratioCheck = QCheckBox('Ratio to the first ticked')
        self.ratioCheck.setObjectName('alignCompareRatioCheckBox')
        self.ratioCheck.setChecked(True)
        self.ratioCheck.setToolTip('Each ticked curve over the first, on the first\'s x points, interpolated linearly '
                                   '(compare.linear_ratio); none outside the x range both cover')
        v.addWidget(self.ratioCheck)
        self.status = QLabel('')
        self.status.setObjectName('alignCompareStatusLabel')
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        lv.addWidget(box)
        lv.addStretch(1)
        h.addWidget(scroll)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        c1, self.figO, self.canO = figure_card('The ticked curves overlaid, and their ratio to the first', height=260)
        c1.setObjectName('alignCompareCard')
        c1.setToolTip('Each ticked saved curve (the workbook\'s data, compare.entries) ± its error; below, each one '
                      'after the first over the first, on the first\'s x points (compare.linear_ratio: interpolated '
                      'linearly, none outside the x range both cover), ± the two errors in quadrature')
        c2, self.figC, self.canC = figure_card('Each ticked curve\'s fitted centre against its scan', height=160)
        c2.setObjectName('alignCompareCentreCard')
        c2.setToolTip('The first fitted peak, edge or box of each ticked curve, ± 1σ, as saved with it (the '
                      'workbook\'s Fits sheet); curves saved without a fit are not drawn')
        rv.addWidget(c1, 2)
        rv.addWidget(c2, 1)
        h.addWidget(right, 1)
        self.list.itemChanged.connect(self.draw)
        self.ratioCheck.toggled.connect(self.draw)
        model.saved.connect(self.refresh)
        model.seriesChanged.connect(self.refresh)
        self.refresh()

    def refresh(self, *_a):
        from lss_core import compare, workbook
        m = self.model
        ticked = set(self.ticked_ids())
        wb_path = m.workbook_path() if m.spec is not None else None
        if wb_path != self.listed_for:               # another file (or output folder): its ids are its own
            ticked, self.seen, self.listed_for = set(), set(), wb_path
        self.entries, self.centres = [], {}
        msg = ''
        if m.spec is None:
            msg = 'Open a SPEC file: its saved scan curves are compared here.'
        elif not os.path.exists(m.workbook_path()):
            msg = 'Nothing saved yet: each result is saved by itself as it is made.'
        else:
            try:
                wb = workbook.Workbook(m.workbook_path())
                self.entries = compare.entries(wb, kind='scan', label=None)
                for r in wb.fits():
                    if r.get('kind') == 'scan' and int(r.get('peak') or 0) == 1 and r['id'] not in self.centres:
                        self.centres[r['id']] = (r.get('centre'), r.get('centre_err'))
            except Exception as e:                 # noqa: BLE001 (said)
                msg = 'The workbook could not be read: %s' % e
        self.list.blockSignals(True)
        self.list.clear()
        for e in self.entries:
            it = QListWidgetItem('%s · %s' % (e.title(), e.label))
            it.setData(Qt.UserRole, e.rid)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if (e.rid in ticked or e.rid not in self.seen) else Qt.Unchecked)
            it.setToolTip('%s, saved %s%s' % (e.label, e.saved, ' · %s' % e.note if e.note else ''))
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.seen |= {e.rid for e in self.entries}
        if not msg:
            msg = '%d saved scan curve%s in %s' % (len(self.entries), '' if len(self.entries) == 1 else 's',
                                                    os.path.basename(m.workbook_path()))
        self.status.setText(msg)
        self.draw()

    def ticked_ids(self):
        return [self.list.item(k).data(Qt.UserRole) for k in range(self.list.count())
                if self.list.item(k).checkState() == Qt.Checked]

    def shown(self):
        ids = self.ticked_ids()
        return [e for rid in ids for e in self.entries if e.rid == rid and e.data is not None and np.ndim(e.data) == 2
                and len(e.data) and e.data.shape[1] >= 2]

    def ratios(self):
        """(entry, x, ratio, σ) of every ticked curve after the first, over the first (``compare.linear_ratio``)."""
        from lss_core import compare
        shown = self.shown()
        if len(shown) < 2:
            return []
        ref = np.asarray(shown[0].data, float)
        return [(e,) + tuple(compare.linear_ratio(ref, np.asarray(e.data, float))) for e in shown[1:]]

    def draw(self, *_a):
        shown = self.shown()
        self.figO.clf()
        self.figC.clf()
        if not shown:
            message_on(self.figO.add_subplot(111), 'Tick saved curves to overlay them' if self.entries else
                       self.status.text())
            message_on(self.figC.add_subplot(111), 'No curve ticked')
            self.canO.draw_idle()
            self.canC.draw_idle()
            return
        ratio = self.ratioCheck.isChecked() and len(shown) > 1
        if ratio:
            gs = self.figO.add_gridspec(2, 1, height_ratios=[3, 1])
            ax = self.figO.add_subplot(gs[0])
            rax = self.figO.add_subplot(gs[1], sharex=ax)
        else:
            ax, rax = self.figO.add_subplot(111), None
        for k, e in enumerate(shown):
            d = np.asarray(e.data, float)
            err = d[:, 2] if d.shape[1] > 2 else None
            ax.errorbar(d[:, 0], d[:, 1], err, fmt='o-', ms=3, lw=0.8, elinewidth=0.6,
                        color=SCAN_COLOURS[k % len(SCAN_COLOURS)], label=e.title())
        ax.set_ylabel(shown[0].label)
        ax.legend(fontsize=6, frameon=False)
        if rax is not None:
            for k, (e, x, r, s) in enumerate(self.ratios(), start=1):
                rax.errorbar(x, r, None if np.all(np.isnan(s)) else s, fmt='o-', ms=2, lw=0.8,
                             color=SCAN_COLOURS[k % len(SCAN_COLOURS)])
            rax.axhline(1.0, color='0.5', lw=0.8)
            rax.set_ylabel('ratio to %s' % shown[0].rid, fontsize=7)
        ac = self.figC.add_subplot(111)
        pts = [(e.scans[0], self.centres[e.rid]) for e in shown if e.scans and e.rid in self.centres
               and self.centres[e.rid][0] is not None]
        if pts:
            for k, (n, (c, ce)) in enumerate(pts):
                ac.errorbar([n], [c], [ce] if ce is not None else None, fmt='o', ms=4,
                            color=SCAN_COLOURS[k % len(SCAN_COLOURS)])
            ac.set_xlabel('scan')
            ac.set_ylabel('fitted centre')
        else:
            message_on(ac, 'No ticked curve was saved with a fit')
        self.canO.draw_idle()
        self.canC.draw_idle()


PAGES = {'raw': RawPage, 'reduce': ReducePage, 'dynamics': DynamicsPage, 'compare': ComparePage}
Model = AlignModel                    # the registry of expgui/window.py asks every experiment module for Model and PAGES
