"""Help > Error contributions (#213): every contribution to the error bars, with example figures, one tab per
experiment type. Reflectivity first; GID, XFNTR/MCA and burns come later.

The owner, 2026-11-28: "a menu selectable window in reader that illustrates all the error contributions with 1-2
example data figures per experiment type ... start with reflectivity ... Much of the content should already be
built." The numbers come from ``lss_core.error_budget`` (main man, #214), which splits each point's error by the
reduction's own arithmetic; the parts add to the reported errors exactly (``tests/test_error_budget_breakdown.py``).

Reflectivity tab:
- **Figure 1:** each part of σ_R/R against Qz (counting in the signal box, counting in the background boxes, the
  within-scan excess, the monitor, the patch's scale factors), and their shares of each point's variance.
- **Figure 2:** where the counting error comes from: one frame with its signal box and two background boxes, and the
  counts in each.
- **The table:** every contribution: what it is, its formula, its size on the example, where it is set, and the
  study behind it, those not in any error bar included.

The example is the public NX school file (scans 6–9, the default patch) unless the loaded file has a Ref Patch on
show: the window then rebuilds it from its recipe (``lss_core.live.remake``) and shows that.
"""
import os

import numpy as np
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QComboBox, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QSplitter, QTableWidget,
                             QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from mplwidget import MplWidget

ROOT = os.path.dirname(os.path.abspath(__file__))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
NX_SCANS = (6, 7, 8, 9)
# One style per part, used by both panels and the legend: a colour from a colourblind-checked categorical palette
# (the dataviz skill's first six slots, validated 2026-11-29: CVD ΔE ≥ 11.8 between neighbours), plus a line style,
# a marker and a texture, so no part is told apart by colour alone (the owner, 2026-11-29: the lines were hard to
# tell apart and the colours of the filled panel unexplained).
STYLE = {
    'counting_signal': dict(colour='#257de0', ls='-', marker='o', hatch=''),
    'counting_background': dict(colour='#f47230', ls='-.', marker='s', hatch='//'),
    'excess': dict(colour='#00b894', ls='--', marker='^', hatch='\\\\'),
    'monitor': dict(colour='#f2a600', ls=':', marker='v', hatch='..'),
    'patch': dict(colour='#ee7fac', ls='-', marker='D', hatch='xx'),
    'between_scans': dict(colour='#008a17', ls=(0, (6, 2, 1, 2, 1, 2)), marker='P', hatch='++'),   # #218 (main man)
}
COLOURS = {k: v['colour'] for k, v in STYLE.items()}
TOTAL_COLOUR, FILE_COLOUR = '#1a1a1a', '#808080'
EVIDENCE_ROLE = Qt.UserRole + 40

# (name, in the error bar?, formula, where it is set, evidence (repository paths))
ROWS = (
    ('counting_signal', 'Counting, signal box', 'yes', 'σ² = N_S / M² (Poisson on the box\'s counts)',
     'Reflectivity tab: Slit(H,V) (the box), Errors pane', ('docs/reports/error_propagation.md',)),
    ('counting_background', 'Counting, background boxes', 'yes', 'σ² = (N_L + N_R) / 4M² (their mean is subtracted)',
     'Reflectivity tab: BG Offset, direction', ('docs/reports/error_propagation.md',)),
    ('excess', 'Within-scan excess (counting × 1.12)', 'yes (default since 2026-11-28)',
     'σ_counting × √(s² − 1), s = 1.12', 'Errors pane: Budget, counting scale',
     ('docs/studies/excess_scatter', 'docs/studies/excess_remedy_real')),
    ('monitor', 'Monitor', 'yes', 'budget: 0.04 % (Gaussian) of each frame\'s whole net sum; legacy: I²/M³ per pixel',
     'Errors pane: monitor model', ('docs/reports/monitor_noise.md',)),
    ('patch', 'Patch: the chained scale factors', 'in the covariance, not in each σ',
     'y · √(W Σ Wᵀ)ᵢᵢ (Σ: the factors\' covariance)', 'Ref Patch (joint fit); Export "+ covariance"',
     ('docs/reports/downstream_covariance.md', 'docs/reports/ref_patch_joint_fit.md')),
    ('absorbers', 'Absorbers', 'yes, through the patch', 'the scale between scans is measured by the joint fit; '
     'calibrated foils are a prior, a step known to ±0.6 % (68 %) below Qz 0.25 and ±3 % above',
     'Absorber factor, "cal" (calibrated foils)', ('docs/reports/ref_patch_joint_fit.md', 'docs/studies/excess_remedy_real')),
    ('bad_pixels', 'Bad pixels in the ROI', 'an option', 'a pixel above factor × its neighbours\' median is replaced',
     'Reflectivity tab: Bad Pixel Correction fac (10 suggested)', ('docs/studies/roi_bad_pixels',)),
    ('between_scans', 'Between scans (step error, 17c)', 'an option, off by default',
     'X per join into the factors\' covariance: 0 below Qz 0.05; 0.8 % at 0.05–0.25 (joins ≥ 1 min apart); 5.6 % '
     'above 0.25. Real misses: steady joins miss 38 % above 0.25, with slope changes (dynamics), dose (damage) and S1 '
     'openings (−18 %)', 'Experiment.reflectivity(between_scans=True), scripting only',
     ('docs/studies/excess_remedy_real',)),
    ('join_checks', 'Join checks (report only)', 'no: they flag a doubtful join, no σ changes',
     'the slope change across each join; the P29 run flag', 'Experiment.join_checks, p29_check (C75)',
     ('docs/notes/2026-11-28-join-checks.md',)),
    ('qoff', 'Qz offset (Qoff)', 'no: a shift of Qz', 'Qz − Qoff', 'Reflectivity tab: Qoff, Propose',
     ('docs/studies/qoff', 'docs/studies/qoff_resolution_real')),
    ('resolution', 'Qz resolution σ_Q', 'no: a blur of Qz (sQz of the .ort, #168)',
     'beam focused at S1: core 11 µrad, tail 71 µrad', 'the .ort export',
     ('docs/studies/qz_resolution', 'docs/studies/focus_and_resolution')),
)


REAL_A = os.path.join(ROOT, 'docs', 'studies', 'error_contributions_real', 'breakdown_A.csv')


def real_breakdown(path):
    """The Breakdown of a released real run from its published CSV (Reflection guy, #241: qz, R, the errors and
    each part as error_budget writes them)."""
    from lss_core import error_budget as eb
    if not os.path.exists(path):
        raise ValueError('the released run\'s table is not here (%s)' % path)
    d = np.genfromtxt(path, delimiter=',', names=True)
    parts = {n: np.asarray(d[n], float) if n in d.dtype.names else np.zeros(len(d)) for n in eb.PARTS}
    return eb.Breakdown(np.asarray(d['qz'], float), np.asarray(d['R'], float), np.asarray(d['sigma_file'], float),
                        np.asarray(d['sigma_meas'], float), np.asarray(d['sigma_total'], float), parts,
                        ['a real run released for figures (before 2019, anonymous), defaults'])


def example_frame(exp, scans):
    """(image per Monc, boxes, raw counts (S, L, R), monitor, scan, point) of the frame in the middle of the second
    scan (the first when there is one), its ROI found as Ref Patch finds it (``reflectivity.frame_row``)."""
    from lss_core import display, reflectivity
    from lss_core.images import read_pilatus
    from TwoDDetector import TwoDDetector
    scan = scans[1] if len(scans) > 1 else scans[0]
    frames = exp.frames([scan])
    f = frames[len(frames) // 2]
    img = np.asarray(read_pilatus(f.path), float)
    det = TwoDDetector('Pilatus')
    row, info = reflectivity.frame_row(det, img, np.sqrt(np.maximum(img, 0.0)), f.monitor, f.beam_xy, f.qz,
                                       [21, 11], 0.5, 'H', f.distance, low_qz_slit=False)
    boxes = display.roi_boxes(info['slit'], info['centre'], info['bg'], 'H')
    counts = tuple(float(np.sum(img[b[0]:b[1], b[2]:b[3]])) for _, b in boxes[:3])
    return img / f.monitor, boxes, counts, f.monitor, scan, f.index


class ReflectivityPage(QWidget):
    """The Reflectivity tab of the window (module docstring)."""

    def __init__(self, parent=None, loaded=None):
        super().__init__(parent)
        self.setObjectName('errReflectivityPage')
        self.loaded = loaded              # callable: (exp, result, label) of the loaded file's Ref Patch, or None
        self.breakdown = None
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel('Example', self))
        self.exampleComboBox = QComboBox(self)
        self.exampleComboBox.setObjectName('errExampleComboBox')
        self.exampleComboBox.addItem('NX school, scans 6–9 (default patch)', 'nx')
        self.exampleComboBox.addItem('This file: the Ref Patch on show', 'loaded')
        self.exampleComboBox.addItem('A real run, released (before 2019, series A)', 'real_a')
        self.exampleComboBox.setToolTip('The data the figures and the table\'s sizes come from: the public NX school '
                                        'file (scans 6–9 with the default patch and errors: budget, counting × 1.12), '
                                        'or the loaded file\'s Ref Patch, rebuilt from its recipe '
                                        '(lss_core.live.remake) with the settings it was made with, or a real run '
                                        'released for figures (before 2019, anonymous: Reflection guy\'s series A, '
                                        'docs/studies/error_contributions_real/breakdown_A.csv; no frame is shown).')
        top.addWidget(self.exampleComboBox)
        self.summaryLabel = QLabel('', self)
        self.summaryLabel.setObjectName('errSummaryLabel')
        self.summaryLabel.setWordWrap(True)
        top.addWidget(self.summaryLabel, 1)
        v.addLayout(top)
        split = QSplitter(Qt.Vertical, self)
        figs = QSplitter(Qt.Horizontal, split)
        self.partsWidget = MplWidget(figs)
        self.partsWidget.setObjectName('errPartsPlotWidget')
        self.partsWidget.canvas.setToolTip(
            'Above: each part of the error bar as a % of R against Qz (lss_core.error_budget), each with its own colour, '
            'line style and marker (the legend on the right). The thick black line is the total (√diag C); the dashed '
            'grey line is the _ref.txt error column (the patch\'s folded column). Below: each part\'s share of the '
            'point\'s total variance, in the same colours with a texture each; the bands add up to 100 %. The '
            'shaded bands and S6, S7, ... mark which scan each point comes from; a dotted line marks a join, where '
            'the next scan\'s scale factor (and so the patch\'s error) begins. Hover over either panel for every '
            'part\'s value at that Qz. The measurement parts add in quadrature to the measurement error exactly; '
            'with the patch they add to the total.')
        self.frameWidget = MplWidget(figs)
        self.frameWidget.setObjectName('errFramePlotWidget')
        self.frameWidget.canvas.setToolTip(
            'Where the counting error comes from: one frame (log colour scale, per Monc) with the signal box (white) '
            'and the two background boxes (orange) that Ref Patch sums, and the raw counts in each. The net signal '
            'is S − (L + R)/2, and its variance N_S + (N_L + N_R)/4, before the monitor and the counting scale.')
        figs.addWidget(self.partsWidget)
        figs.addWidget(self.frameWidget)
        figs.setStretchFactor(0, 3)
        figs.setStretchFactor(1, 2)
        self.table = QTableWidget(len(ROWS), 6, split)
        self.table.setObjectName('errContributionsTable')
        self.table.setHorizontalHeaderLabels(['Contribution', 'In the error bar?', 'Formula', 'On the example',
                                              'Set in the reader', 'Study (double-click)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setToolTip('Every contribution to a reflectivity point\'s uncertainty: those in the error bar and '
                              'those that are not (misses between scans, the Qz offset and resolution). Double-click a '
                              'study to open it.')
        for i, (key, name, inbar, formula, where, evidence) in enumerate(ROWS):
            for j, text in enumerate((name, inbar, formula, '', where, ', '.join(evidence))):
                it = QTableWidgetItem(text)
                if j == 5:
                    it.setData(EVIDENCE_ROLE, evidence[0])
                    it.setToolTip('Opens %s' % evidence[0])
                self.table.setItem(i, j, it)
        self.table.cellDoubleClicked.connect(self.open_evidence)
        split.addWidget(figs)
        split.addWidget(self.table)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        v.addWidget(split, 1)
        self.exampleComboBox.currentIndexChanged.connect(lambda _i: self.refresh())

    # ---- data
    def example(self):
        """(exp, result, label) for the choice in the combo box; ValueError with the reason when unavailable.
        The released real run has no experiment: (None, its Breakdown, label)."""
        from lss_core.experiment import Experiment
        if self.exampleComboBox.currentData() == 'real_a':
            return None, real_breakdown(REAL_A), 'a real run, series A (released, before 2019)'
        if self.exampleComboBox.currentData() == 'loaded':
            got = self.loaded() if callable(self.loaded) else None
            if got is None:
                raise ValueError('no Ref Patch on show in the loaded file (patch a reflectivity first)')
            return got
        if not os.path.exists(NX):
            raise ValueError('the NX school file is not here (%s)' % NX)
        exp = Experiment(NX)
        return exp, exp.reflectivity(list(NX_SCANS)), 'NX school, scans 6–9'

    def refresh(self):
        from lss_core import error_budget as eb
        try:
            exp, res, label = self.example()
            b = res if isinstance(res, eb.Breakdown) else eb.reflectivity(res)
        except (ValueError, KeyError, IndexError, OSError) as e:
            self.breakdown = None
            self.summaryLabel.setText('Not shown: %s' % e)
            self.summaryLabel.setToolTip('')
            for w in (self.partsWidget, self.frameWidget):
                w.canvas.figure.clf()
                w.canvas.draw()
            for i in range(len(ROWS)):
                self.table.item(i, 3).setText('')
            return
        self.breakdown = b
        self.draw_parts(b, label, self.scan_spans(res))
        scans = [int(s) for s in (getattr(res, 'order', None) or sorted(getattr(res, 'per_scan', {}) or {}))] \
            or list(NX_SCANS)
        try:
            if exp is None:
                raise ValueError('a released run: only its breakdown is published, never a frame')
            self.draw_frame(exp, scans)
        except (ValueError, KeyError, IndexError, OSError) as e:
            self.frameWidget.canvas.figure.clf()
            self.frameWidget.canvas.figure.text(0.5, 0.5, 'No frame: %s' % e, ha='center', va='center', wrap=True)
            self.frameWidget.canvas.draw()
        self.fill_sizes(b, res)

    def numbers(self, b):
        """The headline numbers: the patch's share of the variance above the first join (min, max), the excess's
        share of the counting variance, and the monitor as a fraction of R (medians)."""
        with np.errstate(all='ignore'):
            ps = b.shares('patch')
            above = ps[b.parts['patch'] > 0]
            c2 = b.parts['counting_signal'] ** 2 + b.parts['counting_background'] ** 2 + b.parts['excess'] ** 2
            ex = np.nanmedian(np.where(c2 > 0, b.parts['excess'] ** 2 / c2, np.nan))
            mon = np.nanmedian(b.relative('monitor'))
        return ((float(np.nanmin(above)), float(np.nanmax(above))) if above.size else (np.nan, np.nan),
                float(ex), float(mon))

    def fill_sizes(self, b, res):
        from lss_core import error_budget as eb
        (plo, phi), ex, mon = self.numbers(b)
        self.summaryLabel.setText('Patch factors: %.0f–%.0f %% of the variance above the first join · excess: %.0f %% '
                                  'of the counting variance · monitor: %.2g %% of R'
                                  % (100 * plo, 100 * phi, 100 * ex, 100 * mon))
        self.summaryLabel.setToolTip('Medians over the curve\'s points (lss_core.error_budget). ' + ' '.join(b.notes))
        with np.errstate(all='ignore'):
            for i, row in enumerate(ROWS):
                key = row[0]
                if key in eb.PARTS and not np.any(np.nan_to_num(b.parts[key]) > 0):
                    text = 'off in the example (0)'
                elif key in eb.PARTS:
                    rel = b.relative(key)
                    sh = b.shares(key)
                    text = 'σ/R median %.2g %% (max %.2g %%); %.0f %% of the variance (median)' % (
                        100 * np.nanmedian(rel), 100 * np.nanmax(rel), 100 * np.nanmedian(sh))
                elif key == 'absorbers' and not hasattr(res, 'per_scan'):
                    text = 'measured by the patch'
                elif key == 'absorbers':
                    n = max(len(getattr(res, 'per_scan', {}) or {}) - 1, 0)
                    text = '%d join%s between scans, measured by the patch' % (n, '' if n == 1 else 's')
                elif key == 'bad_pixels':
                    text = 'off in the example'
                elif key == 'join_checks':
                    text = 'report only'
                else:
                    text = 'not in σ'
                self.table.item(i, 3).setText(text)

    # ---- figures
    @staticmethod
    def scan_spans(res):
        """[(scan, first Qz, last Qz)] of the patched scans in their order: the figure marks which points come
        from which scan, and where the joins (and so the patch's scale factors) begin."""
        out = []
        for n in (getattr(res, 'order', None) or sorted(getattr(res, 'per_scan', {}) or {})):
            rows = np.asarray((getattr(res, 'per_scan', {}) or {}).get(n, []), float)
            if rows.ndim == 2 and len(rows):
                out.append((int(n), float(np.nanmin(rows[:, 0])), float(np.nanmax(rows[:, 0]))))
        return out

    def draw_parts(self, b, label, spans=()):
        """Figure 1 (module docstring). Above: each part of σ_R/R on a log scale, each with its own colour, line
        style and marker, the total in black, the file's column dashed grey, the biggest parts labelled at their
        right end. Below: each part's share of the point's variance, stacked in the same colours with a texture
        each, labelled inside where a band is wide enough. Both: the scans as shaded bands with their numbers, a
        dotted line where each join (and so a patch factor) begins. One legend at the right explains both
        panels. Hovering over the figure gives every part's value at that Qz."""
        from lss_core import error_budget as eb
        from matplotlib.lines import Line2D
        from matplotlib.patches import Patch
        from matplotlib.legend_handler import HandlerTuple
        canvas = self.partsWidget.canvas
        fig = canvas.figure
        fig.clf()
        fig.set_layout_engine('constrained')
        ax, ax2 = fig.subplots(2, 1, sharex=True, gridspec_kw=dict(height_ratios=[3, 2]))
        canvas.ax = ax
        self._hover = (b, ax, ax2)
        every = max(len(b.qz) // 12, 1)
        handles = []
        with np.errstate(all='ignore'):
            rel = {n: b.relative(n) for n in eb.PARTS}
            for n in eb.PARTS:
                if not np.any(np.nan_to_num(b.parts[n]) > 0):
                    continue                         # a part that is zero everywhere (between scans, when off) is left out
                st = STYLE[n]
                y = np.where(rel[n] > 0, rel[n], np.nan)
                line, = ax.semilogy(b.qz, y, ls=st['ls'], color=st['colour'], lw=2.0, marker=st['marker'], ms=5,
                                    markevery=every, label=eb.LABELS[n])
                patch = Patch(facecolor=st['colour'], edgecolor='white', hatch=st['hatch'], alpha=0.85)
                handles.append(((line, patch), eb.LABELS[n]))
            tot = b.sigma_total / np.abs(b.r)
            fil = b.sigma_file / np.abs(b.r)
            lt, = ax.semilogy(b.qz, tot, '-', color=TOTAL_COLOUR, lw=2.6, label='total error bar')
            lf, = ax.semilogy(b.qz, fil, '--', color=FILE_COLOUR, lw=1.4, label='the _ref.txt error column')
            shares = np.array([np.nan_to_num(b.shares(n)) for n in eb.PARTS])
        handles += [(lt, 'total error bar (√diag C)'), (lf, 'the _ref.txt error column')]
        # direct labels at the right end: the total and the two biggest parts there
        end = len(b.qz) - 1
        ends = sorted(((rel[n][end], n) for n in eb.PARTS if np.isfinite(rel[n][end]) and rel[n][end] > 0),
                      reverse=True)[:2]
        texts = [(tot[end], 'total', TOTAL_COLOUR)] + [(v, eb.LABELS[n].split(' (')[0], STYLE[n]['colour'])
                                                      for v, n in ends]
        placed = []                                  # at least 0.13 decade apart, top down, so the names never overlap
        for v, name, colour in sorted(texts, key=lambda t: -t[0]):
            y = np.log10(v)
            if placed and y > placed[-1] - 0.13:
                y = placed[-1] - 0.13
            placed.append(y)
            ax.annotate(name, (b.qz[end], 10 ** y), xytext=(4, 0), textcoords='offset points', va='center',
                        fontsize='small', color='0.15', annotation_clip=False)
        from matplotlib.ticker import FuncFormatter
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: ('%g %%' % (100 * v)) if v > 0 else ''))
        ax.set_ylabel('error, % of R (log scale)')
        ax.set_title('What each contribution adds to the error bar: %s' % label, fontsize='medium')
        ax.grid(True, which='major', axis='y', color='0.9', lw=0.6)
        # the stacked shares, a white gap between bands, a texture each
        polys = ax2.stackplot(b.qz, shares, colors=[STYLE[n]['colour'] for n in eb.PARTS], edgecolor='white',
                              linewidth=0.8, alpha=0.85)
        for poly, n in zip(polys, eb.PARTS):
            poly.set_hatch(STYLE[n]['hatch'])
        cum = np.cumsum(shares, axis=0)
        for k, n in enumerate(eb.PARTS):
            width = shares[k]
            j = int(np.argmax(width))
            if width[j] >= 0.15:                     # inside the band where it is wide enough to hold the name
                mid = cum[k][j] - width[j] / 2.0
                ax2.text(b.qz[j], mid, eb.LABELS[n].split(' (')[0], ha='center', va='center', fontsize='small',
                         color='black', bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.75))
        ax2.set_ylim(0, 1)
        from matplotlib.ticker import PercentFormatter
        ax2.yaxis.set_major_formatter(PercentFormatter(1.0))
        ax2.set_ylabel('share of the variance')
        ax2.set_title('Which contribution dominates each point (the bands add up to 100 %)', fontsize='medium')
        ax2.set_xlabel('Qz (Å⁻¹)')
        # the scans and the joins
        for k, (scan, q0, q1) in enumerate(spans):
            for a in (ax, ax2):
                if k % 2:
                    a.axvspan(q0, q1, color='0.5', alpha=0.07, lw=0, zorder=0)
                if k:
                    a.axvline(q0, color='0.35', ls=':', lw=1.0, zorder=1)
            ax.text((q0 + q1) / 2.0, 0.98, 'S%d' % scan, transform=ax.get_xaxis_transform(), ha='center',
                    va='top', fontsize='small', color='0.3')
        if len(spans) > 1:
            handles.append((Line2D([], [], color='0.35', ls=':', lw=1.0), 'a join: the next scan\'s factor begins'))
        fig.legend([h for h, _ in handles], [t for _, t in handles], loc='outside right center', fontsize='small',
                   frameon=False, handler_map={tuple: HandlerTuple(ndivide=None, pad=0.6)})
        if not getattr(self, '_hover_cid', None):
            self._hover_cid = canvas.mpl_connect('motion_notify_event', self.hover)
        canvas.draw()

    def hover(self, event):
        """The values at the Qz under the mouse, as a tooltip: the total, and each part with its share."""
        from lss_core import error_budget as eb
        from PyQt5.QtWidgets import QToolTip
        from PyQt5.QtGui import QCursor
        hv = getattr(self, '_hover', None)
        if hv is None or event.inaxes not in hv[1:] or event.xdata is None:
            return
        b = hv[0]
        i = int(np.argmin(np.abs(b.qz - event.xdata)))
        with np.errstate(all='ignore'):
            lines = ['Qz %.4f Å⁻¹: total %.3g %% of R' % (b.qz[i], 100 * b.sigma_total[i] / abs(b.r[i]))]
            for n in eb.PARTS:
                lines.append('%s: %.3g %% of R, %.0f %% of the variance'
                             % (eb.LABELS[n], 100 * b.relative(n)[i], 100 * b.shares(n)[i]))
        QToolTip.showText(QCursor.pos(), '\n'.join(lines), self.partsWidget.canvas)

    def draw_frame(self, exp, scans):
        from lss_core import display
        import roipanel
        img, boxes, (ns, nl, nr), mon, scan, point = example_frame(exp, scans)
        fig = self.frameWidget.canvas.figure
        fig.clf()
        ax = fig.add_subplot(111)
        self.frameWidget.canvas.ax = ax
        region = display.roi_region(boxes, img.shape, 'H')
        from matplotlib.colors import LogNorm
        from matplotlib.patches import Rectangle
        import matplotlib
        pos = img[img > 0]
        cm = matplotlib.colormaps['viridis']
        cm = cm.with_extremes(bad=cm(0.0), under=cm(0.0))       # empty pixels dark, so the white box shows
        ax.imshow(img, origin='lower', interpolation='nearest', cmap=cm, aspect='auto',
                  norm=LogNorm(vmin=max(float(np.percentile(pos, 5)), 1e-12) if pos.size else 1e-6,
                               vmax=float(img.max()) if img.max() > 0 else 1.0))
        names = ('S', 'L', 'R')
        for k, ((_, b), n) in enumerate(zip(boxes[:3], (ns, nl, nr))):
            ax.add_patch(Rectangle((b[2] - 0.5, b[0] - 0.5), b[3] - b[2], b[1] - b[0], fill=False,
                                   ec=roipanel.SIGNAL_COLOUR if k == 0 else roipanel.BG_COLOUR, lw=1.4,
                                   path_effects=roipanel.STROKE))
            ax.annotate('%s = %.0f' % (names[k], n), ((b[2] + b[3]) / 2.0, b[1] - 0.5), xytext=(0, 3),
                        textcoords='offset points', ha='center', va='bottom', color='w', fontsize='small',
                        path_effects=roipanel.STROKE)
        if region is not None:
            r0, r1, c0, c1 = region
            ax.set_xlim(c0 - 0.5, c1 - 0.5)
            ax.set_ylim(r0 - 0.5, r1 + 3.5)                  # room for the counts above the boxes
        net = ns - (nl + nr) / 2.0
        var = ns + (nl + nr) / 4.0
        ax.set_title('S# %d pt %d: net %.0f ± %.0f counts (%.2g %%)' % (scan, point, net, np.sqrt(var),
                                                                        100 * np.sqrt(var) / net if net else np.nan),
                     fontsize='small')
        ax.set_xlabel('column')
        ax.set_ylabel('row')
        self.frameWidget.canvas.draw()

    def open_evidence(self, row, col):
        path = self.table.item(row, 5).data(EVIDENCE_ROLE) if col == 5 else None
        if path:
            full = os.path.join(ROOT, path)
            if os.path.isdir(full) and os.path.exists(os.path.join(full, 'summary.md')):
                full = os.path.join(full, 'summary.md')
            QDesktopServices.openUrl(QUrl.fromLocalFile(full) if os.path.exists(full) else
                                     QUrl('https://github.com/Dave-J-W/LSS_Reader2/blob/main/' + path))


NX_GID_SCANS = (11, 12)
GID_STYLE = {
    'counting': dict(colour='#257de0', ls='-', marker='o', hatch=''),
    'level_joins': dict(colour='#ee7fac', ls='--', marker='D', hatch='xx'),
}
# Reflection guy's table (docs/notes/2026-11-29-error-contributions-gid-tab.md, #241): the default pinhole patch.
GID_ROWS = (
    ('counting', 'Counting, per (2θ, β) bin', 'yes', 'σ = √ΣN / ΣW × the mean monitor (N raw counts, W = M·A·P·R)',
     'GID worksheet: rows, bins', ('docs/COMPARISONS.md',)),
    ('level_joins', 'Qz-level join factors', 'yes; common to a level, so added linearly in integrals and cuts',
     'σ² = σ_c² + σ_level² + σ_scan²; σ_level/I = √(hᵀ C h), h the (level, scan) units\' shares of the bin, C from '
     'the chain of level fits (each against the levels below it; #245, 2026-11-29); level 0 the reference',
     'GID worksheet: join estimator (ml), apply joins', ('docs/PHYSICS_ISSUES.md', 'docs/studies/gid_method_survey')),
    ('scan_joins', 'Scan-join factors along 2θ', 'yes (since 2026-11-29, #245); common to a scan, so added linearly '
     'in integrals and cuts', 'f, δf by ratio_ml, chained within the level and carried into the level joins',
     'GID worksheet: join estimator', ('docs/studies/gid_method_survey',)),
    ('monitor', 'Monitor', 'no (pinhole path)', 'W carries no monitor error; 0.04 % per frame, negligible here', '—',
     ('docs/reports/monitor_noise.md',)),
    ('absorber', 'Absorber', 'not applied in the pinhole path', 'the level factor takes up a level\'s absorber',
     '—', ('docs/PHYSICS_ISSUES.md',)),
    ('corrections', 'Footprint, polarisation, column response', 'no: exact corrections',
     'W includes A(2θ), P = 1 − (sin 2θ cos β)², R (fit, beam, physical)',
     'GID worksheet: area, polarisation, response', ('docs/studies/gid_unscaled_seams',)),
    ('s4', 'S4 distance', 'no: a shift and blur of 2θ', 'header 271 mm against a calibrated median 267.2 mm',
     'GID worksheet: distance', ('docs/PHYSICS_ISSUES.md', 'docs/studies/gid_method_survey')),
    ('unscaled', 'Unscaled seam', 'no: factor 1, no error', 'unmatched = \'unscaled\'', 'GID worksheet: unmatched',
     ('docs/studies/gid_unscaled_seams',)),
    ('stray', 'Stray light, beam path', 'no: not subtracted', '10–14 % of an off-specular frame near the horizon '
     '(a bound)', '—', ('docs/studies/gid_stray_light',)),
    ('background', 'Background', 'no: subtracted frames\' error not propagated', '—', 'GID worksheet: background '
     'frames', ('docs/notes/2026-11-29-error-contributions-gid-tab.md',)),
    ('excess', 'Within-scan excess', 'no (no counting scale for GID)', 'not measured for GID; the burn pulls '
     '(SD 1.00–1.25) hint at one', '—', ('docs/notes/2026-11-29-error-contributions-gid-tab.md',)),
    ('repeat', 'Repeat drift (a level measured twice)', 'no', '4.7 % between repeats', '—',
     ('docs/studies/gid_method_survey',)),
)


class GidPage(QWidget):
    """The GID tab (#213, #241): the default pinhole patch's error. The core is ``lss_core.error_budget.gid``
    (main man, #247): per bin σ² = counting² + level joins² exactly; in an integral the level part, common to a
    level, adds linearly. Example: NX school scans 11 + 12 (two Qz levels, one join), or the loaded file's GID
    patch on show."""

    def __init__(self, parent=None, loaded=None):
        super().__init__(parent)
        self.setObjectName('errGidPage')
        self.loaded = loaded
        self.breakdown = None
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel('Example', self))
        self.exampleComboBox = QComboBox(self)
        self.exampleComboBox.setObjectName('errGidExampleComboBox')
        self.exampleComboBox.addItem('NX school, scans 11 + 12 (pinhole patch)', 'nx')
        self.exampleComboBox.addItem('This file: the GID map on show', 'loaded')
        self.exampleComboBox.setToolTip('The public NX school GID scans 11 and 12: two Qz levels and one join, made '
                                        'with the default pinhole patch. Or the loaded file\'s GID map, rebuilt '
                                        'from its recipe. No private GID image is ever shown (owner).')
        top.addWidget(self.exampleComboBox)
        self.summaryLabel = QLabel('', self)
        self.summaryLabel.setObjectName('errGidSummaryLabel')
        self.summaryLabel.setWordWrap(True)
        top.addWidget(self.summaryLabel, 1)
        v.addLayout(top)
        split = QSplitter(Qt.Vertical, self)
        figs = QSplitter(Qt.Horizontal, split)
        self.partsWidget = MplWidget(figs)
        self.partsWidget.setObjectName('errGidPartsPlotWidget')
        self.partsWidget.canvas.setToolTip(
            'The map integrated over β at each 2θ (Qxy on the top axis). Top: the integral, with its error bar '
            'shaded. Middle: each part of the error as a % of the integral: counting (blue, solid), the Qz-level join '
            'factors added linearly as they should be (pink, dashed; common to a level), and the same added in '
            'quadrature (grey dotted, what the integral\'s σ held before #245). Bottom: each part\'s share of the '
            'integral\'s variance. The levels\' overlap (in β) is outlined on the maps beside.')
        self.mapWidget = MplWidget(figs)
        self.mapWidget.setObjectName('errGidMapPlotWidget')
        self.mapWidget.canvas.setToolTip(
            'Per bin of the (2θ, β) map: left, the counting error as a % of the bin\'s intensity (log colour); right, '
            'the Qz-level joins\' share of the bin\'s variance. The dashed box is the levels\' overlap in β, where the '
            'join factor was measured. Per bin the counting dominates; the join error matters once bins are summed, '
            'because it is common to a whole level.')
        figs.addWidget(self.partsWidget)
        figs.addWidget(self.mapWidget)
        figs.setStretchFactor(0, 3)
        figs.setStretchFactor(1, 2)
        self.table = contributions_table(split, GID_ROWS, 'errGidContributionsTable',
                                         'Every contribution to a GID map bin\'s uncertainty, those not in its σ '
                                         'too (Reflection guy, docs/notes/2026-11-29-error-contributions-gid-tab.md). '
                                         'The legacy patch (pinhole off) has its own: counting N/M², the monitor, the '
                                         'h/v join factors. Double-click a study to open it.')
        split.addWidget(figs)
        split.addWidget(self.table)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        v.addWidget(split, 1)
        self.exampleComboBox.currentIndexChanged.connect(lambda _i: self.refresh())

    def example(self):
        from lss_core.experiment import Experiment
        if self.exampleComboBox.currentData() == 'loaded':
            got = self.loaded() if callable(self.loaded) else None
            if got is None:
                raise ValueError('no GID map on show in the loaded file (patch a GID map first)')
            return got
        if not os.path.exists(NX):
            raise ValueError('the NX school file is not here (%s)' % NX)
        exp = Experiment(NX)
        return exp, exp.gid(list(NX_GID_SCANS)), 'NX school, scans 11 + 12'

    def refresh(self):
        from lss_core import error_budget as eb
        try:
            exp, res, label = self.example()
            b = eb.gid(res)
        except (ValueError, KeyError, IndexError, OSError) as e:
            self.breakdown = None
            self.summaryLabel.setText('Not shown: %s' % e)
            for w in (self.partsWidget, self.mapWidget):
                w.canvas.figure.clf()
                w.canvas.draw()
            for i in range(len(GID_ROWS)):
                self.table.item(i, 3).setText('')
            return
        self.breakdown = b
        self.result = res
        self.draw_parts(b, res, label)
        self.draw_maps(b, res)
        self.fill(b, res)

    def numbers(self, b):
        """(median σ/I per bin, the β-integrated counting / I, the level term / I added linearly, and in
        quadrature), medians where the intensity is positive."""
        with np.errstate(all='ignore'):
            ok = np.isfinite(b.data) & (b.data > 0) & np.isfinite(b.err)
            per_bin = float(np.nanmedian(b.err[ok] / b.data[ok])) if np.any(ok) else np.nan
            h = b.h
            good = np.abs(h['sum']) > 0
            f = lambda k: float(np.nanmedian(h[k][good] / np.abs(h['sum'][good])))
            return per_bin, f('counting'), f('level_joins'), f('level_joins_quadrature')

    def fill(self, b, res):
        per_bin, cnt, lin, quad = self.numbers(b)
        joins = [j for j in (getattr(res, 'joins', None) or []) if j.get('applied', True)]
        jtext = ', '.join('%s %.4f ± %.4f' % (j.get('label', 'join'), j['factor'], j['error']) for j in joins)
        self.summaryLabel.setText('Level join%s: %s · per bin σ/I median %.3g · integrated over β: counting %.2g %%, '
                                  'level joins %.2g %% added linearly (%.2g %% in quadrature)'
                                  % ('' if len(joins) == 1 else 's', jtext or 'none', per_bin, 100 * cnt, 100 * lin,
                                     100 * quad))
        self.summaryLabel.setToolTip('lss_core.error_budget.gid. Not in σ: ' + '; '.join(b.notes))
        with np.errstate(all='ignore'):
            for i, row in enumerate(GID_ROWS):
                key = row[0]
                if key == 'counting':
                    text = 'per bin σ/I median %.3g; integrated %.2g %% of I' % (per_bin, 100 * cnt)
                elif key == 'level_joins':
                    share = float(np.nanmedian(b.shares('level_joins')[np.isfinite(b.shares('level_joins'))]))
                    text = ('%s; integrated %.2g %% of I (linear), %.2g %% (quadrature); per bin share %.1e'
                            % (jtext or 'no join', 100 * lin, 100 * quad, share))
                elif key == 'scan_joins':
                    good = np.abs(b.h['sum']) > 0
                    sj = float(np.nanmedian(b.h['scan_joins'][good] / np.abs(b.h['sum'][good]))) if good.any() else 0.0
                    text = ('integrated %.2g %% of I (linear)' % (100 * sj) if sj > 0
                            else 'none: one scan per level')
                else:
                    text = 'not in σ'
                self.table.item(i, 3).setText(text)

    def draw_parts(self, b, res, label):
        from lss_core import error_budget as eb
        canvas = self.partsWidget.canvas
        fig = canvas.figure
        fig.clf()
        fig.set_layout_engine('constrained')
        ax0, ax, ax2 = fig.subplots(3, 1, sharex=True, gridspec_kw=dict(height_ratios=[2, 2, 1.4]))
        canvas.ax = ax0
        h = b.h
        x = np.asarray(h['x'], float)
        I = np.asarray(h['sum'], float)
        with np.errstate(all='ignore'):
            ax0.plot(x, I, '-', color='#1a1a1a', lw=1.6, label='integral over β')
            ax0.fill_between(x, I - h['total'], I + h['total'], color='#1a1a1a', alpha=0.15, lw=0,
                             label='± its error bar')
            ax0.set_ylabel('integrated I')
            ax0.set_title('GID map integrated over β: %s' % label, fontsize='medium')
            ax0.legend(fontsize='small', frameon=False)
            rel = {k: h[k] / np.abs(I) for k in ('counting', 'level_joins', 'level_joins_quadrature', 'total')}
            for k in ('counting', 'level_joins'):
                st = GID_STYLE[k]
                ax.semilogy(x, np.where(rel[k] > 0, rel[k], np.nan), ls=st['ls'], marker=st['marker'], ms=4,
                            markevery=max(len(x) // 12, 1), color=st['colour'], lw=2.0,
                            label=eb.GID_LABELS[k] + (' (added linearly)' if k == 'level_joins' else ''))
            ax.semilogy(x, np.where(rel['level_joins_quadrature'] > 0, rel['level_joins_quadrature'], np.nan), ':',
                        color='#808080', lw=1.4, label='Qz-level joins in quadrature (σ before #245)')
            ax.semilogy(x, rel['total'], '-', color='#1a1a1a', lw=2.4, label='total error bar')
            from matplotlib.ticker import FuncFormatter, PercentFormatter
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: ('%g %%' % (100 * v)) if v > 0 else ''))
            ax.set_ylabel('error, % of I (log)')
            ax.set_title('What each contribution adds', fontsize='medium')
            ax.legend(fontsize='small', frameon=False)
            sh = np.array([np.nan_to_num(h[k] ** 2 / h['total'] ** 2) for k in ('counting', 'level_joins')])
        polys = ax2.stackplot(x, sh, colors=[GID_STYLE[k]['colour'] for k in ('counting', 'level_joins')],
                              edgecolor='white', linewidth=0.8, alpha=0.85,
                              labels=[eb.GID_LABELS[k] for k in ('counting', 'level_joins')])
        for poly, k in zip(polys, ('counting', 'level_joins')):
            poly.set_hatch(GID_STYLE[k]['hatch'])
        ax2.set_ylim(0, 1)
        ax2.yaxis.set_major_formatter(PercentFormatter(1.0))
        ax2.set_ylabel('share of the variance')
        ax2.set_title('Which contribution dominates (the bands add up to 100 %)', fontsize='medium')
        ax2.legend(fontsize='small', frameon=False, loc='lower right')
        ax2.set_xlabel('2θ (degrees)')
        for j in (getattr(res, 'joins', None) or []):      # a join along 2θ (horizontal) shows here; one in β on the maps
            if 'beta' not in str(j.get('kind', '')) and j.get('x_from') is not None and j.get('x_to') is not None:
                for a in (ax0, ax, ax2):
                    a.axvspan(j['x_from'], j['x_to'], color='0.5', alpha=0.08, lw=0, zorder=0)
        wl = float(getattr(res, 'wavelength', 0) or 0)
        if wl > 0:
            q = lambda t: 4 * np.pi * np.sin(np.radians(np.asarray(t, float)) / 2) / wl
            t = lambda qq: 2 * np.degrees(np.arcsin(np.clip(np.asarray(qq, float) * wl / (4 * np.pi), -1, 1)))
            ax0.secondary_xaxis('top', functions=(q, t)).set_xlabel('Qxy (Å⁻¹)')
        canvas.draw()

    def draw_maps(self, b, res=None):
        from matplotlib.colors import LogNorm
        canvas = self.mapWidget.canvas
        fig = canvas.figure
        fig.clf()
        fig.set_layout_engine('constrained')
        a1, a2 = fig.subplots(1, 2, sharey=True)
        canvas.ax = a1
        with np.errstate(all='ignore'):
            ok = np.isfinite(b.data) & (b.data > 0)
            rel = np.where(ok, b.parts['counting'] / b.data, np.nan)
            share = np.where(ok, b.shares('level_joins'), np.nan)
        pos = rel[np.isfinite(rel) & (rel > 0)]
        m1 = a1.pcolormesh(b.x, b.y, np.ma.masked_invalid(rel), shading='auto', cmap='viridis',
                           norm=LogNorm(vmin=float(np.percentile(pos, 2)), vmax=float(np.percentile(pos, 98)))
                           if pos.size else None)
        fig.colorbar(m1, ax=a1, label='counting σ / I')
        m2 = a2.pcolormesh(b.x, b.y, np.ma.masked_invalid(share), shading='auto', cmap='magma', vmin=0,
                           vmax=max(float(np.nanmax(share)) if np.any(np.isfinite(share)) else 1e-6, 1e-6))
        fig.colorbar(m2, ax=a2, label='level joins\' share of the variance')
        for j in (getattr(res, 'joins', None) or []):      # the Qz levels' overlap in β, where the join was measured
            if 'beta' in str(j.get('kind', '')) and j.get('x_from') is not None and j.get('x_to') is not None:
                for a in (a1, a2):
                    a.axhspan(j['x_from'], j['x_to'], fill=False, ec='white', ls='--', lw=1.0)
                a2.annotate('levels joined (%.4f)' % j['factor'], (b.x.max(), j['x_to']), xytext=(-3, 3),
                            textcoords='offset points', ha='right', va='bottom', fontsize='x-small', color='white',
                            path_effects=__import__('roipanel').STROKE)
        a1.set_title('Per bin: counting error', fontsize='small')
        a2.set_title('Per bin: the joins\' share', fontsize='small')
        a1.set_xlabel('2θ (degrees)')
        a2.set_xlabel('2θ (degrees)')
        a1.set_ylabel('β (degrees)')
        canvas.draw()

    def open_evidence(self, row, col):
        open_evidence(self.table, row, col)


def contributions_table(parent, rows, name, tip):
    """The table of contributions (rows: key, name, in the error bar?, formula, where set, evidence paths)."""
    table = QTableWidget(len(rows), 6, parent)
    table.setObjectName(name)
    table.setHorizontalHeaderLabels(['Contribution', 'In the error bar?', 'Formula', 'On the example',
                                     'Set in the reader', 'Study (double-click)'])
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setToolTip(tip)
    for i, (key, cname, inbar, formula, where, evidence) in enumerate(rows):
        for j, text in enumerate((cname, inbar, formula, '', where, ', '.join(evidence))):
            it = QTableWidgetItem(text)
            if j == 5:
                it.setData(EVIDENCE_ROLE, evidence[0])
                it.setToolTip('Opens %s' % evidence[0])
            table.setItem(i, j, it)
    table.cellDoubleClicked.connect(lambda r, c: open_evidence(table, r, c))
    return table


def open_evidence(table, row, col):
    path = table.item(row, 5).data(EVIDENCE_ROLE) if col == 5 else None
    if path:
        full = os.path.join(ROOT, path)
        if os.path.isdir(full) and os.path.exists(os.path.join(full, 'summary.md')):
            full = os.path.join(full, 'summary.md')
        QDesktopServices.openUrl(QUrl.fromLocalFile(full) if os.path.exists(full) else
                                 QUrl('https://github.com/Dave-J-W/LSS_Reader2/blob/main/' + path))


class ErrorContributionsWindow(QMainWindow):
    """The window (module docstring): one tab per experiment type, Reflectivity first."""

    def __init__(self, parent=None, loaded=None, loaded_gid=None):
        super().__init__(parent)
        self.setObjectName('errorContributionsWindow')
        self.setWindowTitle('Error contributions')
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName('errTabWidget')
        self.reflectivity = ReflectivityPage(self.tabs, loaded)
        self.tabs.addTab(self.reflectivity, 'Reflectivity')
        self.tabs.setTabToolTip(0, 'Reflectivity: every contribution to a point\'s error, on NX or the loaded file')
        self.gid = GidPage(self.tabs, loaded_gid)
        self.tabs.addTab(self.gid, 'GID')
        self.tabs.setTabToolTip(1, 'GID: the pinhole patch\'s error, per bin and integrated, on NX or the loaded file '
                                   '(#241, #247)')
        self.gidShown = False
        self.tabs.currentChanged.connect(self.tabShown)
        for name, why in (('XFNTR / MCA', 'waits on the fit comparison (#144)'),
                          ('Burns', 'burns report empirical (rescaled) errors: no budget to split')):
            k = self.tabs.addTab(QLabel('To come: %s.' % why, self.tabs), name)
            self.tabs.setTabEnabled(k, False)
            self.tabs.setTabToolTip(k, '%s: %s (Reflection guy, #241)' % (name, why))
        self.setCentralWidget(self.tabs)
        self.resize(1300, 900)

    def tabShown(self, k):
        """The GID tab is reduced when first shown (a patched map takes a few seconds)."""
        if self.tabs.widget(k) is self.gid and not self.gidShown:
            self.gidShown = True
            self.gid.refresh()
