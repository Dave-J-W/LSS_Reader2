"""Help > Error contributions (#213): every contribution to the error bars, with example figures, one tab per
experiment type. Reflectivity first; GID, XFNTR/MCA and burns come later.

The owner, 2026-11-28: "a menu selectable window in reader that illustrates all the error contributions with 1-2
example data figures per experiment type ... start with reflectivity ... Much of the content should already be
built." The numbers come from ``lss_core.error_budget`` (main man, #214), which splits each point's error by the
reduction's own arithmetic; the parts add to the reported errors exactly (``tests/test_error_budget_breakdown.py``).

Between scans tab (#375): three figures with plain titles and captions, from committed pooled files: the misses of
real joins where the sample moved or stayed, how the extra step error X (the 5.6 %) is read off, and the scale
factors' covariance of a synthetic run with its two parts (stitch and between_scan) as coloured numbers.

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
from views import plot as V
from views.image import ImagePanel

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


def _legend(ax):
    """The toolkit's legend (no frame) in the pages' small type."""
    leg = V.legend(ax)
    for t in leg.get_texts():
        t.set_fontsize('small')
    return leg

# (name, in the error bar?, formula, where it is set, evidence (repository paths))
ROWS = (
    ('counting_signal', 'Counting, signal box', 'yes', 'σ² = N_S / M² (Poisson on the box\'s counts)',
     'Reflectivity tab: Slit(H,V) (the box), Errors pane', ('docs/reports/error_propagation.md',)),
    ('counting_background', 'Counting, background boxes', 'yes', 'σ² = (N_L + N_R) / 4M² (their mean is subtracted)',
     'Reflectivity tab: BG Offset, direction', ('docs/reports/error_propagation.md',)),
    ('excess', 'Within-scan excess (counting × 1.08, + 0.135 % of R)', 'yes (default since 2026-12-08, #457)',
     '√((s² − 1) σ_counting² + (X · net)²), s = 1.08, X = 0.135 %', 'Errors pane: Budget, counting scale, excess fraction',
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
    ('between_scans', 'Between scans (step error, 17c)', 'on by default since 2026-12-08 (#520)',
     'X per join into the factors\' covariance, by whether the sample moved and the slope changed (#375; the '
     'Between scans tab): moved with a changed slope, 3.3 % at Qz 0.05–0.25 (joins ≥ 1 min apart) and 12 % above '
     '0.25; moved otherwise, 0.80 % and 5.6 %; stayed, 0 below 0.25 and 5.6 % above; 0 below 0.05. In the sidecar as the optional term between_scan', 'Preferences, Reduction options, '
     '"Between-scan error"; Experiment.reflectivity(between_scans=True)',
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
                                        'file (scans 6–9 with the default patch and errors: budget, counting × 1.08, + 0.135 %), '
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
        self.frameWidget = ImagePanel(figs, colorbar=False)
        self.frameWidget.setObjectName('errFramePlotWidget')
        self.frameWidget.setToolTip(
            'Where the counting error comes from: one frame (log colour scale, per Monc) with the signal box (white) '
            'and the two background boxes (cyan) that Ref Patch sums, and the raw counts in each. The net signal '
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
            self.partsWidget.canvas.figure.clf()
            self.partsWidget.canvas.draw()
            self.clear_frame('')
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
            self.clear_frame('No frame: %s' % e)
        self.fill_sizes(b, res)

    def clear_frame(self, message):
        """No frame on the panel, its boxes and counts gone, and ``message`` over it."""
        self.frameWidget.set_overlays(0)
        self.frameWidget.set_texts(0, [])
        self.frameWidget.clear(message)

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
                line = V.fit_line(ax, b.qz, y, colour_=st['colour'], ls=st['ls'], marker=st['marker'], ms=V.MARKER_MS,
                                  mew=V.MARKER_MEW, markevery=every, label=eb.LABELS[n])      # a part: a model line
                patch = Patch(facecolor=st['colour'], edgecolor='white', hatch=st['hatch'], alpha=0.85)
                handles.append(((line, patch), eb.LABELS[n]))
            tot = b.sigma_total / np.abs(b.r)
            fil = b.sigma_file / np.abs(b.r)
            lt, = ax.plot(b.qz, tot, '-', color=TOTAL_COLOUR, lw=V.EMPHASIS_LW, label='total error bar')
            lf = V.fit_line(ax, b.qz, fil, colour_=FILE_COLOUR, ls='--', label='the _ref.txt error column')
            ax.set_yscale('log')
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
                    V.ref_line(a, x=q0, colour_='0.35', zorder=1)
            ax.text((q0 + q1) / 2.0, 0.98, 'S%d' % scan, transform=ax.get_xaxis_transform(), ha='center',
                    va='top', fontsize='small', color='0.3')
        if len(spans) > 1:
            handles.append((Line2D([], [], color='0.35', ls=':', lw=V.REF_LW), 'a join: the next scan\'s factor begins'))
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
        img, boxes, (ns, nl, nr), mon, scan, point = example_frame(exp, scans)
        h, w = img.shape[:2]
        pos = img[img > 0]
        panel = self.frameWidget
        panel.set_scale(True, *display.safe_limits(max(float(np.percentile(pos, 5)), 1e-12) if pos.size else 1e-6,
                                                   float(img.max()) if img.max() > 0 else 1.0, True), 'viridis')
        net = ns - (nl + nr) / 2.0
        var = ns + (nl + nr) / 4.0
        extent = (-0.5, w - 0.5, -0.5, h - 0.5)
        panel.set_frame(0, img, extent, 'S# %d pt %d: net %.0f ± %.0f counts (%.2g %%)'
                        % (scan, point, net, np.sqrt(var), 100 * np.sqrt(var) / net if net else np.nan))
        names = ('S', 'L', 'R')
        shown = [b for _, b in boxes[:3]]
        panel.set_overlays(0, boxes=[dict(rect=display.box_rect(b, extent, img.shape), role='signal' if k == 0 else 'bg')
                                     for k, b in enumerate(shown)])
        panel.set_texts(0, [dict(x=(b[2] + b[3]) / 2.0, y=b[1] - 0.5, text='%s = %.0f' % (names[k], n),
                                 anchor=(0.5, 1.0), colour='w')
                            for k, (b, n) in enumerate(zip(shown, (ns, nl, nr)))])
        panel.set_labels('column', 'row')
        region = display.roi_region(boxes, img.shape, 'H')
        if region is not None:
            r0, r1, c0, c1 = region
            panel.set_view_range(((c0 - 0.5, c1 - 0.5), (r0 - 0.5, r1 + 3.5)))     # room for the counts above the boxes
        else:
            panel.fit_all()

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
    ('counting', 'Counting, per (2θ, β) bin', 'yes', 'σ = √ΣN / ΣW × the mean monitor (N raw counts, W = M·A·P·R); '
     '√(ΣN + 1) / ΣW where ΣN is under 3.5, and in an integral or cut one count once where its sum is (#448)',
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
    ('background', 'Background frame', 'yes (since 2026-12-05, #466)', 'the raw counts minus the scaled background, '
     'N − kB, binned with the variance N + k²σ_B² (k: the frame\'s raw counts per unit of B, the factor included)',
     'GID worksheet: background frames', ('docs/COMPARISONS.md',)),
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
            V.points(ax0, x, I, None, colour_='#1a1a1a', joined=True, markers=False, label='integral over β')
            ax0.fill_between(x, I - h['total'], I + h['total'], color='#1a1a1a', alpha=0.15, lw=0,
                             label='± its error bar')
            ax0.set_ylabel('integrated I')
            ax0.set_title('GID map integrated over β: %s' % label, fontsize='medium')
            _legend(ax0)
            rel = {k: h[k] / np.abs(I) for k in ('counting', 'level_joins', 'level_joins_quadrature', 'total')}
            for k in ('counting', 'level_joins'):
                st = GID_STYLE[k]
                V.fit_line(ax, x, np.where(rel[k] > 0, rel[k], np.nan), colour_=st['colour'], ls=st['ls'],
                           marker=st['marker'], ms=V.MARKER_MS, mew=V.MARKER_MEW, markevery=max(len(x) // 12, 1),
                           label=eb.GID_LABELS[k] + (' (added linearly)' if k == 'level_joins' else ''))
            V.fit_line(ax, x, np.where(rel['level_joins_quadrature'] > 0, rel['level_joins_quadrature'], np.nan),
                       colour_='#808080', ls=':', label='Qz-level joins in quadrature (σ before #245)')
            ax.plot(x, rel['total'], '-', color='#1a1a1a', lw=V.EMPHASIS_LW, label='total error bar')
            ax.set_yscale('log')
            from matplotlib.ticker import FuncFormatter, PercentFormatter
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: ('%g %%' % (100 * v)) if v > 0 else ''))
            ax.set_ylabel('error, % of I (log)')
            ax.set_title('What each contribution adds', fontsize='medium')
            _legend(ax)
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


# ---- the Between scans tab (#375): why the step error between scans exists, how big it is, where it goes -------

JOINS_DIR = os.path.join(ROOT, 'docs', 'studies', 'excess_remedy_real', 'joins')
SLOPES_DIR = os.path.join(ROOT, 'docs', 'studies', 'excess_remedy_real', 'slopes')
MOVED_COLOUR, STILL_COLOUR, ALL_COLOUR = STYLE['counting_background']['colour'], STYLE['counting_signal']['colour'], \
    TOTAL_COLOUR
SLOPE_COLOUR = '#8f1d5c'     # moved and the slope changed: validated against MOVED and STILL (CVD ΔE ≥ 24)
STITCH_INK, STEP_INK = '#1f5fa8', '#00701a'     # the matrix's numbers: dark enough to read on its light cells

# the step table's classes (patching.BETWEEN_SCANS_SPLIT) as the figures draw them: colour, hatch, words
KLASS_STYLE = {'moved, slope changed': (SLOPE_COLOUR, 'xx', 'moved, slope changed'),
               'moved, other': (MOVED_COLOUR, '//', 'moved, slope unchanged'),
               'not moved': (STILL_COLOUR, '', 'stayed'),
               'all': (STILL_COLOUR, '', 'stayed')}          # nothing moved in these classes
KLASS_ORDER = ('moved, slope changed', 'moved, other', 'not moved')


def _pct(x):
    """A percentage as the tab's tables give it: 12, 3.3, 0.80."""
    return '%.0f' % x if x >= 9.95 else '%.1f' % x if x >= 0.995 else '%.2f' % x


TERMS = (   # the words the tab's captions use, defined once (also in docs/MANUAL_NOTES.md)
    ('join', 'where two scans are glued: the later scan is scaled by a factor fitted where they overlap'),
    ('scale factor (level)', 'the number a scan is multiplied by so that it lines up with the scan before'),
    ('true factor', 'known for these real joins: exactly 1 when both scans used the same absorber, else the step '
                    'the calibrated foils predict'),
    ('overlap', 'the Qz range both scans measured: where the factor is fitted'),
    ('error bar σ (of a factor)', 'how sure the overlap fit is of the factor; 3 σ is the miss threshold'),
    ('hit', 'a join whose fitted factor is within 3 error bars of the true factor'),
    ('miss', 'a join whose fitted factor is more than 3 error bars from the true factor'),
    ('step d', 'ln(fitted / true factor): how far off a join is, in % (the Joins and misses tab)'),
    ('steady', 'no slit blade moved, Monc/Monp within 3 % and the same monitor gain across the join: the beam '
               'and its monitor behaved. An absorber change is allowed (scored against the foils)'),
    ('moved', 'Sample_X or Tilt changed by more than 0.001 between the two scans (the beam is on another spot)'),
    ('slope changed', 'the slope check: the curve\'s slope differs across the join by 3 or more of its errors '
                      '(|z_slope| ≥ 3; the join table\'s "slope changes"); not judged with fewer than 3 overlap '
                      'points a side'),
    ('X', 'the extra step error between scans, added in quadrature to the factor\'s own error: '
          'σ_new = √(σ² + X²)'),
    ('Σ (covariance)', 'the table of how unsure each scan\'s level is (diagonal) and how much of that doubt two '
                       'scans share (off the diagonal); in (%)² of the level'),
    ('stitch / between_scan', 'the sidecar\'s two terms: the overlap fits\' own Σ, and the step error\'s Σ, kept '
                              'apart so a fit can switch the second on or off'),
)

# What to expect at a join (the owner, 2026-12-03: "explain under what situations what errors are expected, perhaps
# with a table"). Steady joins of the later beamtimes at 10 keV unless said; "miss": more than 3 error bars off the
# true factor. (situation, what happens, joins (miss), extra error needed 68 % / 95 %, what the reader does, study)
EXPECTED = (
    ('Qz < 0.05 (near the edge)', 'the scans line up', '293 (0.3 %)', 'none', 'nothing to add', 'docs/studies/excess_remedy_real/joins'),
    ('Qz 0.05–0.25, under 1 min apart', 'the scans line up; the sample never moved this fast', '169 (1.2 %)', 'none',
     'nothing to add', 'docs/studies/excess_remedy_real/joins'),
    ('Qz 0.05–0.25, ≥ 1 min, sample stayed', 'a small level change at most', '82 (2.4 %)', '0.48 % (0–1.2) / 0.68 %',
     'Between-scan error: none', 'docs/studies/excess_remedy_real/joins'),
    ('Qz 0.05–0.25, ≥ 1 min, sample moved', 'the beam is on another spot, at another level', '113 (24 %)',
     '0.94 % / 7.8 % (all moved)', 'split by the slope check (the next two rows); join table: "sample moved"',
     'docs/studies/excess_remedy_real/joins'),
    ('  … and the slope changed (|z| ≥ 3)', 'the shape changes too, which no scale factor can absorb', '26 (42 %)',
     '3.3 % / 13 %', 'Between-scan error: 3.3 %; join table: "slope changes"', 'docs/studies/excess_remedy_real/slopes'),
    ('  … moved, slope unchanged', 'a level change only', '87 (18 %)', '0.80 % / 4.8 %', 'Between-scan error: 0.80 %',
     'docs/studies/excess_remedy_real/slopes'),
    ('  … stayed, slope changed', 'harmless so far', '7 (0 %)', 'none seen', 'join table: "slope changes"', 'docs/studies/excess_remedy_real/slopes'),
    ('Qz ≥ 0.25, sample moved', 'a spot-to-spot level change, larger with more dose', '160 (32 %)',
     '6.9 % / 12 % (all moved)', 'split by the slope check (the next two rows)', 'docs/studies/excess_remedy_real/joins'),
    ('  … and the slope changed', 'the biggest steps (median 6 %); the joint fit\'s χ² guard already widens them',
     '36 (25 %)', '12 % / 23 %', 'Between-scan error: 12 %; join table: "slope changes"', 'docs/studies/excess_remedy_real/slopes'),
    ('  … moved, slope unchanged or not judged', 'a level change only', '124 (35 %)', '5.6 % / 9.2 %',
     'Between-scan error: 5.6 %', 'docs/studies/excess_remedy_real/slopes'),
    ('Qz ≥ 0.25, sample stayed', 'too few to tell (one run)', '8 (0 %)', 'not measured',
     'Between-scan error: 5.6 % (all joins\' value)', 'docs/studies/excess_remedy_real/joins'),
    ('Qz ≥ 0.25, by photon dose before the join', 'beam damage: misses 20 → 52 → 56 % by dose tercile',
     '103 same absorber', '5.5 → 6.9 → 8.5 %', 'not built: a term that grows with dose (the owner\'s call)', 'docs/studies/excess_remedy_real/slopes'),
    ('A slit blade moved (S0–S4)', 'the beam itself changed: the join measures a real step', '125 (66 % off 1)',
     'none: the fitted factor is right, "truth 1" is not', 'join table: "slit moved"; not steady', 'docs/studies/excess_remedy_real/joins'),
    ('Monc/Monp moved > 3 %, no slit seen', 'the monitor missed a change of the beam (P29)', '–',
     'none for the factor; the foils\' ratio does not apply', 'foil prior off at that join; join table: "P29"',
     'docs/notes/2026-11-28-join-checks.md'),
    ('An absorber changed (foils), steady', 'the same step error as with the same absorber, like for like',
     '1154 (3.9 %)', '0.82 % and 5.6 % (as 0.84 and 5.8 %)', 'foil prior: the fit and the foils weighted', 'docs/studies/excess_remedy_real/joins'),
)
STEADY = ('Steady: no slit blade (S0–S4) moved between the two scans\' headers, Monc/Monp across the join within 3 %, '
          'and the same monitor gain. An absorber change is allowed: such a join is scored against the calibrated '
          'foils instead of exactly 1. Steady says the beam and its monitor behaved; it says nothing about the '
          'sample, which is what "moved" and the slope check look at.')


def _read_csv(name, folder=None):
    import csv
    with open(os.path.join(folder or JOINS_DIR, name), encoding='utf-8') as f:
        return list(csv.DictReader(r for r in f if not r.startswith('#') and not r.startswith('"#')))


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class BetweenScansPage(QWidget):
    """The Between scans tab: three figures with plain titles and captions (the owner, 2026-12-03: "2-3 figures
    with eli5 titles and captions ... a covariance matrix example with colored numbers and a legend").

    - **Figure 1:** misses of the steady real joins in the step table's three classes: moved and the slope
      changed, moved otherwise, stayed (``slopes/step_term_slope.csv``, pooled).
    - **Figure 2:** how the extra error X is read off: the share of joins inside 1 error bar as X grows, 68 %
      the target, one curve per class (``slopes/coverage_slope.csv``, pooled): the table's values.
    - **Figure 3:** the scale factors' covariance of a synthetic four-scan run, its two parts as coloured
      numbers (``covariance_example.csv``, ``tests/tools/between_scans_example.py``).
    Drawn when first shown, from committed files only (no private data)."""

    FIGURES = (
        ('errBsMissesPlotWidget', 'When the sample moves, the scans stop lining up',
         'Each bar: real joins (two scans glued together) whose true glue factor is known. A miss: the fitted '
         'factor is more than 3 error bars off. Orange: the sample was slid sideways between the two scans. '
         'Purple: slid, and the curve\'s slope changed across the join too. Blue: it stayed put. Nearly every '
         'miss is orange or purple.'),
        ('errBsCoveragePlotWidget', 'How much extra error makes the error bars honest?',
         'Add an extra error X to every join and count how many land within one error bar of the truth. Honest '
         'bars catch 68 of 100. Each kind of join gets the X where its curve reaches 68: above Qz 0.25, 12 % '
         'when the slope changed and 5.6 % otherwise; below, 3.3 % and 0.80 %, and none where the sample stayed.'),
        ('errBsMatrixPlotWidget', 'Who shares whose doubt: the covariance of the scan levels',
         'Each cell: how unsure two scans\' levels are together, in %². Blue numbers come from fitting the '
         'overlaps, green from the step between scans. S2: the sample stayed, no step. S3: it moved and the slope '
         'changed, 3.3 %. S4: it moved again, same slope, above Qz 0.25: 5.6 %.'),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('errBetweenScansPage')
        self.drawn = False
        v = QVBoxLayout(self)
        head = QLabel('Between scans: the step error that the overlap fit cannot see (DATA_NEEDS 17c, #375)', self)
        head.setObjectName('errBsHeadLabel')
        head.setToolTip('What this tab explains, in words used throughout:\n' +
                        '\n'.join('• %s: %s' % t for t in TERMS) +
                        '\n\nWhere it is set: Preferences, Reduction options, "Between-scan error" (on by '
                        'default since 2026-12-08, #520), or Experiment.reflectivity(between_scans=True). The study: '
                        'docs/studies/excess_remedy_real/joins/summary.md.')
        v.addWidget(head)
        split = QSplitter(Qt.Vertical, self)
        top = QWidget(split)
        row = QHBoxLayout(top)
        row.setContentsMargins(0, 0, 0, 0)
        self.figures = {}
        self.captions = {}
        for name, title, caption in self.FIGURES:
            col = QVBoxLayout()
            t = QLabel('<b>%s</b>' % title, self)
            t.setWordWrap(True)
            w = MplWidget(self)
            w.setObjectName(name)
            w.toolbar.hide()                     # explanation figures: the room goes to the figure
            c = QLabel(caption, self)
            c.setObjectName(name.replace('PlotWidget', 'CaptionLabel'))
            c.setWordWrap(True)
            col.addWidget(t)
            col.addWidget(w, 1)
            col.addWidget(c)
            row.addLayout(col, 1)
            self.figures[name], self.captions[name] = w, c
        bottom = QWidget(split)
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        lab = QLabel('<b>What to expect at a join</b> (steady joins unless said; hover for what "steady" means)', bottom)
        lab.setObjectName('errBsExpectLabel')
        lab.setToolTip(STEADY)
        bl.addWidget(lab)
        self.expectTable = QTableWidget(len(EXPECTED), 6, bottom)
        self.expectTable.setObjectName('errBsExpectTable')
        self.expectTable.setHorizontalHeaderLabels(['Situation at the join', 'What happens', 'Joins (miss)',
                                                    'Extra error needed (68 % / 95 %)', 'What the reader does',
                                                    'Study (double-click)'])
        self.expectTable.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.expectTable.horizontalHeader().setStretchLastSection(True)
        self.expectTable.verticalHeader().setVisible(False)
        self.expectTable.setEditTriggers(QTableWidget.NoEditTriggers)
        self.expectTable.setToolTip(
            'Which joins need which extra error, from the real joins of the later beamtimes at 10 keV (pooled, '
            'private data): docs/studies/excess_remedy_real/joins (the move) and .../slopes (the slope check). '
            'Miss: the fitted factor more than 3 error bars from the true one. Extra error needed: the X for which '
            '68 % of the joins fall inside 1 error bar (95 % inside 2), σ_new = √(σ² + X²). "…" rows split the row '
            'above by the slope check (|z_slope| ≥ 3: the curve\'s slope differs across the join), on the joins '
            'with 3 or more overlap points a side. ' + STEADY)
        for i, cells in enumerate(EXPECTED):
            for j, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if j == 5:
                    it.setData(EVIDENCE_ROLE, text)
                    it.setToolTip('Opens %s' % text)
                self.expectTable.setItem(i, j, it)
        self.expectTable.cellDoubleClicked.connect(lambda r, c: open_evidence(self.expectTable, r, c))
        bl.addWidget(self.expectTable)
        split.addWidget(top)
        split.addWidget(bottom)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([600, 220])            # the matrix needs the height; the table scrolls
        v.addWidget(split, 1)
        self.figures['errBsMissesPlotWidget'].canvas.setToolTip(
            'The 825 steady real joins at 10 keV of 14 later beamtimes (private data, pooled numbers only: '
            'docs/studies/excess_remedy_real/slopes/step_term_slope.csv), in the classes the step table uses. '
            'Miss: |fitted − true| > 3 √(σ² + σ_true²). Whiskers: 95 % from resampling whole runs. "Moved": '
            'Sample_X (or Tilt) changed by more than 0.001 between the two scans\' headers; Sample_H is not '
            'counted, it follows the angle at every join. "Slope changed": the slope check flagged the join '
            '(|z_slope| ≥ 3); a moved join it cannot judge (fewer than 3 overlap points a side: 20 above 0.25) '
            'counts with "slope unchanged", as the reader does. Below Qz 0.05, and between 0.05 and 0.25 less '
            'than a minute apart, the sample never moved. Above 0.25, 160 of 168 joins moved; the 8 that did not '
            '(one run) all hit.')
        self.figures['errBsCoveragePlotWidget'].canvas.setToolTip(
            'X is the extra error at which 68.3 % of the joins fall inside 1 error bar, |fitted − true| < '
            '√(σ² + σ_true² + X²) (the dot on each curve), read off per class; these are the step table\'s values '
            '(patching.BETWEEN_SCANS_SPLIT). The 95 % companions, inside 2 error bars, are larger (13 % and 23 % '
            'where the slope changed, 4.8 % and 9.2 % otherwise): the tails are heavier than a Gaussian\'s. Above '
            'Qz 0.25 the 8 unmoved joins (one run) are too few for a curve; they get 5.6 %, the X of all 168 '
            'steady joins there. Between 0.05 and 0.25 the unmoved joins reach 68 % at 0.48 % (0–1.2 % by run) '
            'but get none (the owner: moved joins only). History: 5.6 % for every join above 0.25 until '
            '2026-12-03; then 6.9 % for all moved joins; since the slope class, 12 % and 5.6 %. Pooled curves: '
            'docs/studies/excess_remedy_real/slopes/coverage_slope.csv.')
        self.figures['errBsMatrixPlotWidget'].canvas.setToolTip(
            'A synthetic reflectivity of four scans (known truth; tests/tools/between_scans_example.py), patched '
            'with between_scans=True. The sample stayed for S2; it moved 2 mm before S3, onto a spot whose curve '
            'has another slope (the slope check flags that join), and 2 mm more before S4, on a spot like S3\'s. '
            'Σ is in (ln units)², shown × 10⁴ so a cell '
            'reads in %²: √ of a diagonal cell is that scan\'s level error in %. S1 is the anchor (0). A scan '
            'glued onto another inherits its doubt, so the numbers grow down the diagonal and a row shares its '
            'cells with the scans after it. The cell shade is the total; the legend tells the two parts apart. '
            'The covariance sidecar (.cov.json) keeps them apart too: "stitch" (blue) and the optional term '
            '"between_scan" (green), which a fit may switch on (lss_core.gls.load(optional=...)).')

    def showEvent(self, event):
        super().showEvent(event)
        if not self.drawn:
            self.drawn = True
            self.refresh()

    def refresh(self):
        for name, draw in (('errBsMissesPlotWidget', self.draw_misses), ('errBsCoveragePlotWidget', self.draw_coverage),
                           ('errBsMatrixPlotWidget', self.draw_matrix)):
            w = self.figures[name]
            try:
                draw(w.canvas.figure)
            except (OSError, ValueError, KeyError) as e:
                fig = w.canvas.figure
                fig.clf()
                fig.text(0.5, 0.5, 'Not available: %s' % e, ha='center', va='center', wrap=True)
            w.canvas.draw()

    @staticmethod
    def draw_misses(fig):
        """Figure 1: miss % by Qz class, moved and not moved (pooled), with run-resampled 95 % whiskers."""
        from matplotlib.patches import Patch
        rows = [r for r in _read_csv('step_term_slope.csv', SLOPES_DIR) if _num(r['wild_pct']) is not None]
        fig.clf()
        fig.set_layout_engine('constrained')
        ax = fig.add_subplot(111)
        y = np.arange(len(rows))
        for i, r in enumerate(rows):
            colour, hatch, _label = KLASS_STYLE.get(r['sample'], KLASS_STYLE['not moved'])
            v, lo, hi = _num(r['wild_pct']), _num(r['wild_95_lo']), _num(r['wild_95_hi'])
            ax.barh(i, v, 0.7, color=colour, hatch=hatch, edgecolor='white', linewidth=2)
            if lo is not None and hi is not None:
                ax.errorbar(v, i, xerr=[[v - lo], [hi - v]], color=TOTAL_COLOUR, lw=1, capsize=3)
            ax.text(max(v, hi or v) + 1.5, i, '%.0f %%' % v, va='center', fontsize=8, color=TOTAL_COLOUR)
        ax.set_yticks(y)
        ax.set_yticklabels(['Qz %s%s\n%s joins, %s runs' % (r['cls'].replace('Qz ', ''),
                                                            '' if r['sample'] == 'all' else
                                                            ': ' + KLASS_STYLE[r['sample']][2], r['n'], r['runs'])
                            for r in rows], fontsize=7)
        ax.invert_yaxis()
        ax.set_xlabel('joins that miss, % (95 % whiskers)', fontsize=8)
        ax.set_xlim(0, 70)
        ax.grid(axis='x', color='#e6e6e6', lw=0.6)
        ax.set_axisbelow(True)
        for s in ('top', 'right'):
            ax.spines[s].set_visible(False)
        fig.legend(handles=[Patch(facecolor=c, hatch=h, edgecolor='white', label=lab)
                            for c, h, lab in (KLASS_STYLE[k] for k in KLASS_ORDER)], loc='outside lower center',
                   ncol=3, fontsize=7, frameon=False, handlelength=1.5, columnspacing=1.0)

    @staticmethod
    def draw_coverage(fig):
        """Figure 2: the share inside 1 error bar against X (pooled), 68 % the target, X marked where it is met."""
        rows = _read_csv('coverage_slope.csv', SLOPES_DIR)
        fig.clf()
        fig.set_layout_engine('constrained')
        axes = fig.subplots(2, 1, sharex=True)
        lines = {'moved, slope changed': '-.', 'moved, other': '--', 'not moved': '-'}
        sets = ((axes[0], 'Qz ≥ 0.25', ('moved, slope changed', 'moved, other')),
                (axes[1], '0.05–0.25, ≥ 1 min', ('moved, slope changed', 'moved, other', 'not moved')))
        # where each X label sits (points from its dot) and where the legend goes, per panel: clear of the curves
        offsets = ({'moved, slope changed': (6, -14, 'left'), 'moved, other': (-6, 6, 'right')},
                   {'moved, slope changed': (6, -14, 'left'), 'moved, other': (20, -30, 'left'),
                    'not moved': (40, -46, 'left')})
        legend_at = ((0.33, 0.02), 'lower right')
        from matplotlib.lines import Line2D
        honest = Line2D([], [], color='#808080', lw=V.REF_LW, ls=':', label='68 %: honest')
        for panel, (ax, cls, curves) in enumerate(sets):
            V.ref_line(ax, y=68.3, colour_='#808080')
            for key in curves:
                colour, ls, label = KLASS_STYLE[key][0], lines[key], KLASS_STYLE[key][2]
                rr = [r for r in rows if r['cls'] == cls and r['sample'] == key]
                if not rr:
                    continue
                X = np.array([float(r['X_pct']) for r in rr])
                c = 100 * np.array([float(r['inside_1sigma']) for r in rr])
                x68 = float(rr[0]['X68_pct'])
                V.fit_line(ax, X, c, colour_=colour, ls=ls, label='%s (%s)' % (label, rr[0]['n']))
                ax.plot([x68], [68.3], 'o', ms=8, color=colour, markeredgecolor='white', markeredgewidth=2)
                # the stayed curve climbs steeply right of its point: its label sits below, with a pointer
                off = offsets[panel][key]
                ax.annotate('X = %s %%' % _pct(x68), (x68, 68.3), xytext=off[:2], ha=off[2],
                            textcoords='offset points', fontsize=8, color=TOTAL_COLOUR,
                            arrowprops=(dict(arrowstyle='-', color='#808080', lw=0.6)
                                        if off[1] < -20 else None))
            ax.set_ylim(0, 100)
            ax.set_title('Qz %s' % cls.replace('Qz ', ''), fontsize=9, loc='left')
            ax.grid(color='#e6e6e6', lw=0.6)
            for s in ('top', 'right'):
                ax.spines[s].set_visible(False)
            ax.legend(handles=ax.get_legend_handles_labels()[0] + ([honest] if panel else []), loc=legend_at[panel],
                      fontsize=7)
        fig.supylabel('joins inside 1 error bar, %', fontsize=9)
        axes[1].set_xlabel('extra step error X added to every join, %')
        axes[1].set_xlim(0, 15)

    @staticmethod
    def draw_matrix(fig):
        """Figure 3: Σ of the synthetic example as a grid, each cell its two parts as coloured numbers (×10⁴, %²),
        shaded by the total, with a legend for the two inks and a colour bar for the shade."""
        from matplotlib.lines import Line2D
        rows = _read_csv('covariance_example.csv')
        joins = [r for r in rows if r['kind'] == 'join']
        K = len(joins) + 1
        parts = {}
        for name in ('stitch', 'between_scan'):
            M = np.zeros((K, K))
            for r in rows:
                if r['kind'] == name:
                    M[int(r['i']), int(r['j'])] = float(r['value']) * 1e4
            parts[name] = M
        total = parts['stitch'] + parts['between_scan']
        labels = ['S1'] + [r['label'] for r in joins]
        fig.clf()
        fig.set_layout_engine('constrained')
        ax = fig.add_subplot(111)
        shade = np.sqrt(np.maximum(total, 0))           # by the level error (%) so small cells still show
        im = ax.imshow(shade, cmap='Blues', vmin=0, vmax=shade.max() * 1.6)   # light enough for the numbers
        for i in range(K):
            for j in range(K):
                s, b = parts['stitch'][i, j], parts['between_scan'][i, j]
                ax.text(j, i - 0.17, '%.2g' % s if s else '0', ha='center', va='center', fontsize=8, color=STITCH_INK)
                ax.text(j, i + 0.2, '+%.2g' % b if b else '+0', ha='center', va='center', fontsize=8,
                        color=STEP_INK, fontweight='bold' if b else 'normal')
        side = ['the anchor']
        for k in range(1, K):
            r = joins[k - 1]
            mv = ('moved, slope\nchanged' if r.get('slope') == 'True' else 'moved') if r['moved'] == 'True' \
                else 'stayed'
            side.append('Qz %.2f, %s,\nX %s %%' % (float(r['q_lo']), mv, _pct(100 * float(r['step']))))
        ax.set_xticks(range(K))
        ax.set_xticklabels(labels)
        ax.xaxis.tick_top()
        ax.set_yticks(range(K))
        ax.set_yticklabels(['%s  σ %.2f %%\n%s' % (labels[k], np.sqrt(max(total[k, k], 0)), side[k])
                            for k in range(K)], fontsize=7)
        ax.tick_params(length=0)
        ax.set_title('Σ × 10⁴, in %² (√ of a diagonal cell: the level\'s error in %)', fontsize=8)
        cb = fig.colorbar(im, ax=ax, shrink=0.7)
        cb.set_label('cell shade: √(total), %', fontsize=7)
        ax.legend(handles=[Line2D([], [], ls='none', marker='$1.2$', ms=14, color=STITCH_INK,
                                  label='stitch: the overlap fits'),
                           Line2D([], [], ls='none', marker='$+3$', ms=14, color=STEP_INK,
                                  label='between_scan: the step')],
                  loc='upper center', bbox_to_anchor=(0.5, -0.02), ncol=2, fontsize=8, frameon=False)


# ---- the Joins and misses tab (owner, 2026-12-03): what a join, a hit and a miss are, from three replicates -------

# Three made-up replicates of one join above Qz 0.25 (no data: drawn from a fixed seed): the same earlier scan, and
# a later scan that (A) sits where the true curve says, (B) comes back 7 % brighter (the beam on another spot of the
# sample), (C) comes back brighter and tilted (another spot whose curve has another slope). The true factor is 1:
# both scans used the same absorber. (title, level of the later scan, its slope change in d ln R / dQz, moved)
REPLICATES = (('A. A join that hits', 1.00, 0.0, False),
              ('B. A miss: the sample moved', 1.07, 0.0, True),
              ('C. A miss: the slope changed', 1.08, -5.0, True))
REPLICATE_NOTES = ('same spot: f is the true factor',
                   'f lines the scans up, but f is not the true factor',
                   'the shapes cross: no single f lines them up')
JOIN_Q_EARLIER = np.round(np.arange(0.22, 0.2801, 0.005), 4)
JOIN_Q_LATER = np.round(np.arange(0.255, 0.3201, 0.005), 4)
JOIN_ERR = (0.02, 0.015)          # relative error of a point, earlier and later scan


def join_replicate(level, slope, seed):
    """One replicate: the earlier and the later scan (Qz, R, σ) on a smooth true curve, and the join's fit as the
    reader makes it (the weighted mean of ln(earlier / later) over the shared points, its error inflated by
    √max(1, χ²/dof)), with the slope check (``joinchecks.slope_change``). R is given relative to the true curve
    times exp(−30 Qz), so 1 is where the true curve is."""
    from lss_core import joinchecks as jc, patching
    rng = np.random.default_rng(seed)
    true = lambda q: np.exp(-30.0 * q)
    qa, qb = JOIN_Q_EARLIER, JOIN_Q_LATER
    ya = true(qa) * (1 + JOIN_ERR[0] * rng.standard_normal(qa.size))
    yb = true(qb) * level * np.exp(slope * (qb - 0.27)) * (1 + JOIN_ERR[1] * rng.standard_normal(qb.size))
    sa, sb = JOIN_ERR[0] * true(qa), JOIN_ERR[1] * true(qb) * level * np.exp(slope * (qb - 0.27))
    ka, kb = np.isin(qa, qb), np.isin(qb, qa)
    r = np.log(ya[ka]) - np.log(yb[kb])
    w = 1.0 / (JOIN_ERR[0] ** 2 + JOIN_ERR[1] ** 2) * np.ones(r.size)
    ln_f = float(np.sum(w * r) / np.sum(w))
    chi2 = float(np.sum(w * (r - ln_f) ** 2) / (r.size - 1))
    err = float(np.sqrt(1.0 / np.sum(w)) * np.sqrt(max(1.0, chi2)))
    sl = jc.slope_change(patching.Scan(qa, ya, sa), patching.Scan(qb, yb, sb))
    return dict(qa=qa, ya=ya / true(qa), ea=sa / true(qa), qb=qb, yb=yb / true(qb), eb=sb / true(qb),
                f=float(np.exp(ln_f)), err=err, chi2=chi2, z_slope=None if sl is None else float(sl.z),
                slope_flagged=bool(sl is not None and sl.flagged), q_lo=float(qb.min()))


class JoinMissPage(QWidget):
    """The Joins and misses tab: one figure of three replicates of a join, each the two scans (top) and the fitted
    factor against the true one (bottom), with the words the Between scans tab uses written on it (the owner,
    2026-12-03: "a 'join that misses' definition figure with 3 different replicates ... Use that figure to define
    other terms that are salient"). Made-up data from a fixed seed; the extra error X is the reader's own
    (``patching.between_scan_term``)."""

    TITLE = 'What a join is, and when it misses'
    CAPTION = (
        '<b>Join</b>: two scans glued where they <b>overlap</b> (grey). The <b>later scan</b> (triangles; hollow: '
        'as measured) is multiplied by the <b>scale factor f</b> fitted on the shared points, so it lines up with the '
        '<b>earlier scan</b> (circles). <b>Error bar σ</b>: how sure that fit is. <b>True factor</b>: what f should '
        'be, known here (both scans used the same absorber: 1). <b>Hit</b>: f within 3 σ of the truth (A). '
        '<b>Miss</b>: more than 3 σ off (B, C). <b>Step d</b> = ln(f / true): how far off, in %. <b>Sample moved</b>: '
        'the later scan saw another spot, at another level (B): the fit lines the scans up, but f is no longer the '
        'true factor. <b>Slope changed</b>: the other spot\'s curve also has another slope (C), which no single '
        'factor can undo (the slope check: |z_slope| ≥ 3). <b>Extra error X</b>: what the reader adds for such '
        'joins, σ_new = √(σ² + X²) (green): with it, B and C are no longer misses.')

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('errJoinMissPage')
        self.drawn = False
        self.replicates = []
        v = QVBoxLayout(self)
        t = QLabel('<b>%s</b>' % self.TITLE, self)
        t.setObjectName('errJoinMissTitleLabel')
        v.addWidget(t)
        self.figure = MplWidget(self)
        self.figure.setObjectName('errJoinMissPlotWidget')
        self.figure.toolbar.hide()
        v.addWidget(self.figure, 1)
        self.caption = QLabel(self.CAPTION, self)
        self.caption.setObjectName('errJoinMissCaptionLabel')
        self.caption.setWordWrap(True)
        v.addWidget(self.caption)
        self.figure.canvas.setToolTip(
            'Made-up data (a fixed seed), not a measurement: one earlier scan and three versions of the later one. '
            'The join\'s fit is the reader\'s: the weighted mean of ln(earlier / later) over the shared points, '
            'its error inflated by √max(1, χ²/dof) when the points scatter more than their errors say (C). '
            '"Miss" is the study\'s word (docs/studies/excess_remedy_real/joins): |fitted − true| > 3 σ. '
            'X is the reader\'s value for each case (patching.BETWEEN_SCANS_SPLIT, above Qz 0.25): 5.6 % for a '
            'moved join whose slope did not change (B), 12 % for one whose slope changed (C); a hit (A) is drawn '
            'without it. The real joins: the Between scans tab.')

    def showEvent(self, event):
        super().showEvent(event)
        if not self.drawn:
            self.drawn = True
            self.refresh()

    def refresh(self):
        fig = self.figure.canvas.figure
        try:
            self.replicates = self.draw(fig)
        except (ValueError, KeyError) as e:
            fig.clf()
            fig.text(0.5, 0.5, 'Not available: %s' % e, ha='center', va='center', wrap=True)
        self.figure.canvas.draw()

    @staticmethod
    def draw(fig):
        """The figure; returns each replicate's numbers (its dict, with 'verdict', 'off', 'X', 'off_with_x')."""
        from lss_core import patching
        fig.clf()
        fig.set_layout_engine('constrained')
        gs = fig.add_gridspec(2, len(REPLICATES), height_ratios=(2.2, 1))
        out = []
        for c, (title, level, slope, moved) in enumerate(REPLICATES):
            r = join_replicate(level, slope, seed=11)
            ax, bx = fig.add_subplot(gs[0, c]), fig.add_subplot(gs[1, c])
            lo, hi = float(r['qb'].min()), float(r['qa'].max())
            ax.axvspan(lo - 0.0025, hi + 0.0025, color='#e6e6e6', zorder=0)
            V.ref_line(ax, y=1.0, colour_='#b0b0b0', ls='-', zorder=1)
            V.points(ax, r['qa'], r['ya'], r['ea'], colour_=STILL_COLOUR, mec='white', mew=1, label='earlier scan',
                     zorder=3, ms=5)
            ax.plot(r['qb'], r['yb'], '^', ms=5, mfc='none', mec=MOVED_COLOUR, mew=1, label='later, as measured',
                    zorder=2)
            V.points(ax, r['qb'], r['yb'] * r['f'], r['eb'] * r['f'], colour_=MOVED_COLOUR, fmt='^', label='later × f',
                     zorder=3, ms=6)                                            # a triangle: the moved scan
            ax.set_ylim(0.72, 1.22)
            ax.set_xlim(0.215, 0.325)
            ax.set_title(title, fontsize=9, loc='left')
            ax.set_xlabel('Qz (1/Å)', fontsize=8)
            ax.tick_params(labelsize=7)
            if c == 0:
                ax.set_ylabel('R ÷ the true curve', fontsize=8)
                ax.text((lo + hi) / 2, 1.205, 'overlap', ha='center', va='top', fontsize=7, color='#555555')
                ax.legend(loc='lower left', fontsize=7, frameon=False)
            right = c < 2                                      # C's later scan runs down the right
            ax.text(0.98 if right else 0.02, 0.04, REPLICATE_NOTES[c], transform=ax.transAxes,
                    ha='right' if right else 'left', fontsize=7, color=TOTAL_COLOUR)
            if r['z_slope'] is not None:
                ax.text(0.98, 0.96, 'slope check z = %+.1f%s' % (r['z_slope'], ': changed' if r['slope_flagged']
                                                                 else ': unchanged'),
                        transform=ax.transAxes, ha='right', va='top', fontsize=7,
                        color=SLOPE_COLOUR if r['slope_flagged'] else '#555555')
            if moved and not r['slope_flagged']:              # the fit's pull on the later scan, once
                q = float(r['qb'][-3])
                ax.annotate('', (q, float(r['yb'][-3] * r['f'])), (q, float(r['yb'][-3])),
                            arrowprops=dict(arrowstyle='->', color=TOTAL_COLOUR, lw=0.8))
                ax.text(q + 0.003, float(r['yb'][-3]), '× f', fontsize=7, va='center')
            for s in ('top', 'right'):
                ax.spines[s].set_visible(False)
            # the factor against the truth
            f, e = r['f'], r['err'] * r['f']
            off = abs(f - 1.0) / e
            verdict = 'miss' if off > 3 else 'hit'
            X = patching.between_scan_term(r['q_lo'], None, moved=moved, slope=r['slope_flagged']) if moved else 0.0
            e_x = float(np.hypot(r['err'], X)) * f
            bx.axvline(1.0, color=TOTAL_COLOUR, lw=1.5)
            bx.text(1.0, 1.02, 'true factor', transform=bx.get_xaxis_transform(), ha='center', va='bottom',
                    fontsize=7)
            bx.errorbar([f], [0.62], xerr=[[3 * e], [3 * e]], fmt='none', ecolor=MOVED_COLOUR, lw=0.8, capsize=4)
            bx.errorbar([f], [0.62], xerr=[[e], [e]], fmt='o', ms=6, color=MOVED_COLOUR, mec='white', lw=3)
            bx.text(f, 0.80, 'f ± σ, ± 3 σ', ha='center', fontsize=7, color=MOVED_COLOUR)
            if X:
                bx.errorbar([f], [0.25], xerr=[[3 * e_x], [3 * e_x]], fmt='none', ecolor=STEP_INK, lw=0.8, capsize=4)
                bx.errorbar([f], [0.25], xerr=[[e_x], [e_x]], fmt='o', ms=5, color=STEP_INK, mec='white', lw=3)
                bx.text(0.02, 0.06, 'with X = %s %%: %.1f σ off' % (_pct(100 * X), abs(f - 1.0) / e_x),
                        transform=bx.transAxes, fontsize=7, color=STEP_INK)
            bx.text(0.02, 0.86, '%s: %.1f σ off, step d = %+.1f %%' % (verdict, off, 100 * np.log(f)),
                    transform=bx.transAxes, fontsize=8, fontweight='bold',
                    color=SLOPE_COLOUR if verdict == 'miss' else STILL_COLOUR)
            bx.set_xlim(0.70, 1.20)
            bx.set_ylim(0, 1.1)
            bx.set_yticks([])
            bx.set_xlabel('scale factor f', fontsize=8)
            bx.tick_params(labelsize=7)
            for s in ('top', 'right', 'left'):
                bx.spines[s].set_visible(False)
            out.append(dict(r, title=title, moved=moved, verdict=verdict, off=off, X=X,
                            off_with_x=abs(f - 1.0) / e_x if X else None))
        return out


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
        self.joinMiss = JoinMissPage(self.tabs)
        k = self.tabs.addTab(self.joinMiss, 'Joins and misses')
        self.tabs.setTabToolTip(k, 'Reflectivity, joins: what a join, a hit and a miss are, from three made-up '
                                   'replicates of one join, with the words the Between scans tab uses')
        self.betweenScans = BetweenScansPage(self.tabs)
        k = self.tabs.addTab(self.betweenScans, 'Between scans')
        self.tabs.setTabToolTip(k, 'Reflectivity, between scans: why the step error between two joined scans '
                                   'exists, how big it is (the 5.6 %), and where it goes in the covariance (#375)')
        self.gid = GidPage(self.tabs, loaded_gid)
        k = self.tabs.addTab(self.gid, 'GID')
        self.tabs.setTabToolTip(k, 'GID: the pinhole patch\'s error, per bin and integrated, on NX or the loaded file '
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
