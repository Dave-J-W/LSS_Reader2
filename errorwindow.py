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
     'calibrated foils are a prior', 'Absorber factor, "cal" (calibrated foils)', ('docs/reports/ref_patch_joint_fit.md',)),
    ('bad_pixels', 'Bad pixels in the ROI', 'an option', 'a pixel above factor × its neighbours\' median is replaced',
     'Reflectivity tab: Bad Pixel Correction fac (10 suggested)', ('docs/studies/roi_bad_pixels',)),
    ('misses', 'Misses between scans', 'no (open, DATA_NEEDS 17c)', '17 % of real foil joins beyond 3σ at Qz 0.05–0.25',
     '—', ('docs/studies/excess_remedy_real',)),
    ('qoff', 'Qz offset (Qoff)', 'no: a shift of Qz', 'Qz − Qoff', 'Reflectivity tab: Qoff, Propose',
     ('docs/studies/qoff', 'docs/studies/qoff_resolution_real')),
    ('resolution', 'Qz resolution σ_Q', 'no: a blur of Qz (sQz of the .ort, #168)',
     'beam focused at S1: core 11 µrad, tail 71 µrad', 'the .ort export',
     ('docs/studies/qz_resolution', 'docs/studies/focus_and_resolution')),
)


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
        self.exampleComboBox.setToolTip('The data the figures and the table\'s sizes come from: the public NX school '
                                        'file (scans 6–9 with the default patch and errors: budget, counting × 1.12), '
                                        'or the loaded file\'s Ref Patch, rebuilt from its recipe '
                                        '(lss_core.live.remake) with the settings it was made with.')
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
        """(exp, result, label) for the choice in the combo box; ValueError with the reason when unavailable."""
        from lss_core.experiment import Experiment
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
            b = eb.reflectivity(res)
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
                if key in eb.PARTS:
                    rel = b.relative(key)
                    sh = b.shares(key)
                    text = 'σ/R median %.2g %% (max %.2g %%); %.0f %% of the variance (median)' % (
                        100 * np.nanmedian(rel), 100 * np.nanmax(rel), 100 * np.nanmedian(sh))
                elif key == 'absorbers':
                    n = max(len(getattr(res, 'per_scan', {}) or {}) - 1, 0)
                    text = '%d join%s between scans, measured by the patch' % (n, '' if n == 1 else 's')
                elif key == 'bad_pixels':
                    text = 'off in the example'
                elif key == 'misses':
                    text = 'not in σ; the real joins\' study'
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


class ErrorContributionsWindow(QMainWindow):
    """The window (module docstring): one tab per experiment type, Reflectivity first."""

    def __init__(self, parent=None, loaded=None):
        super().__init__(parent)
        self.setObjectName('errorContributionsWindow')
        self.setWindowTitle('Error contributions')
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName('errTabWidget')
        self.reflectivity = ReflectivityPage(self.tabs, loaded)
        self.tabs.addTab(self.reflectivity, 'Reflectivity')
        self.tabs.setTabToolTip(0, 'Reflectivity: every contribution to a point\'s error, on NX or the loaded file')
        for name in ('GID', 'XFNTR / MCA', 'Burns'):
            k = self.tabs.addTab(QLabel('To come (#213: reflectivity first).', self.tabs), name)
            self.tabs.setTabEnabled(k, False)
            self.tabs.setTabToolTip(k, '%s: to come after reflectivity (#213)' % name)
        self.setCentralWidget(self.tabs)
        self.resize(1300, 900)
