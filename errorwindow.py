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
COLOURS = {'counting_signal': 'C0', 'counting_background': 'C9', 'excess': 'C1', 'monitor': 'C2', 'patch': 'C3',
           'between_scans': 'C4'}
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
            'Above: each part of the error bar as a fraction of R against Qz (lss_core.error_budget). The black line is '
            'the total (√diag C); the dashed line is the _ref.txt error column (the patch\'s folded column). Below: '
            'each part\'s share of the point\'s total variance. The measurement parts add in quadrature to the '
            'measurement error exactly; with the patch they add to the total.')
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
        self.draw_parts(b, label)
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
    def draw_parts(self, b, label):
        from lss_core import error_budget as eb
        fig = self.partsWidget.canvas.figure
        fig.clf()
        ax, ax2 = fig.subplots(2, 1, sharex=True, gridspec_kw=dict(height_ratios=[3, 2]))
        self.partsWidget.canvas.ax = ax
        with np.errstate(all='ignore'):
            for name in eb.PARTS:
                rel = b.relative(name)
                if np.any(rel > 0):
                    ax.semilogy(b.qz, rel, '-', color=COLOURS[name], label=eb.LABELS[name])
            ax.semilogy(b.qz, b.sigma_total / np.abs(b.r), 'k-', lw=1.6, label='total (√diag C)')
            ax.semilogy(b.qz, b.sigma_file / np.abs(b.r), 'k--', lw=1.0, label='the file\'s column')
            shares = np.array([np.nan_to_num(b.shares(n)) for n in eb.PARTS])
        ax.set_ylabel('σ / R')
        ax.set_title('Error bar by contribution: %s' % label)
        ax.legend(fontsize='x-small', frameon=False, ncol=2)
        ax2.stackplot(b.qz, shares, colors=[COLOURS[n] for n in eb.PARTS], labels=[eb.LABELS[n] for n in eb.PARTS])
        ax2.set_ylim(0, 1)
        ax2.set_ylabel('share of the variance')
        ax2.set_xlabel('Qz (Å⁻¹)')
        self.partsWidget.canvas.draw()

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
