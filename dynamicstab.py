"""The Dynamics tab (F115, #206): an interleaved run of GID and MCA scans over time.

The owner, 2026-11-28: the experiment alternates GID steps (several frames at
one detector angle) and MCA steps until the dynamics are complete; "a
comprehensive way to plot gid data over time (both line cuts and reduced via
fitting, all quantities of interest)" with "a fitted fluorescence line added
to the plot gives the whole story". The data come from ``lss_core.dynamics``
(the window runs it on the scans selected in the scan list).

Left: the GID line cuts. By default 5 frames spread across the run are
shown; "All cuts" shows every frame, or pick frames in the list below the
plot (owner: "default ... 5 line cuts spread across the full time range,
with a checkbox for plot all or plot selection"). Right, on one time axis:
the line cuts as a Qxy × time map; each peak's area and height; its centre
with the d-spacing on the right axis; its FWHM with the coherence length
on the right axis; and the fluorescence line. The axis is clock time
(minutes since the first exposure), or the dose received.
"""
import numpy as np
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QLabel, QListWidget,
                             QListWidgetItem, QPushButton, QSplitter, QVBoxLayout, QWidget)

from lss_core import dynamics

from lss_core.fitcore import peaks
from mplwidget import MplWidget, errorbars
from views import plot as V

INDEX_ROLE = Qt.UserRole + 30
SPREAD = 5                         # the line cuts shown by default (owner, 2026-11-28)
PANELS = ('map', 'area', 'centre', 'fwhm', 'line')
SHAPE_NAMES = {'gaussian': 'Gaussian', 'lorentzian': 'Lorentzian', 'pseudo-voigt': 'pseudo-Voigt'}


def _eb(ax, x, v, e, fmt, label, colour, hollow=False, ms=None):
    """``mplwidget.errorbars`` in one colour (the data line and its bars), in the toolkit's widths: the data line
    ``LINE_LW``, the bars ``ERROR_LW`` and a little transparent. ``ms``: a marker size of its own (a hollow square or
    an x keeps the size it had; a filled marker takes the toolkit's)."""
    line, bars = errorbars(ax, x, v, e, fmt=fmt, label=label, lw=V.LINE_LW, elw=V.ERROR_LW, ealpha=V.ERROR_ALPHA,
                           ms=V.MARKER_MS if ms is None else ms, mew=None if ms is not None else V.MARKER_MEW)
    line.set_color(colour)
    bars.set_color(colour)
    if hollow:
        line.set_markerfacecolor('none')
    return line


def _legend(ax):
    """The toolkit's legend (no frame) in the panels' small type."""
    leg = V.legend(ax)
    for t in leg.get_texts():
        t.set_fontsize('small')
    return leg


def gapped_edges(x):
    """Cell edges for one column per frame at ``x`` (sorted), with the gaps
    between steps left empty: each cell is at most half the run's typical
    frame spacing either side of its frame. Returns (edges, columns), where
    ``columns`` maps each frame to its column (the others are gaps)."""
    x = np.asarray(x, float)
    if x.size == 0:
        return np.array([0.0, 1.0]), []
    if x.size == 1:
        return np.array([x[0] - 0.5, x[0] + 0.5]), [0]
    d = np.diff(x)
    half = 0.5 * float(np.median(d[d > 0])) if np.any(d > 0) else 0.5
    edges, cols = [x[0] - half], []
    for k in range(x.size):
        left = x[k] - half if k == 0 else max(x[k] - half, edges[-1])
        if k > 0 and left > edges[-1] + 1e-12:
            edges.append(left)                 # a gap column before this frame
        cols.append(len(edges) - 1)
        right = x[k] + half if k == x.size - 1 else min(x[k] + half, 0.5 * (x[k] + x[k + 1]))
        edges.append(right)
    return np.array(edges), cols


class DynamicsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('dynamicsTab')
        self.res = None
        self.runRequested = None          # set by the window: run lss_core.dynamics on the selected scans
        self.exportRequested = None
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        self.usePushButton = QPushButton('Use selected scans', self)
        self.usePushButton.setObjectName('dynamicsUsePushButton')
        self.usePushButton.setToolTip(
            'Reduce the scans selected in the scan list as one run (lss_core.dynamics). GID steps are Pilatus scans at '
            'Det_Th above 2°, and MCA steps are scans with spectra. Scans that move Det_Th, H, K or L (Det_Th maps, '
            'XFNTR scans), alignment scans and the rest are left out and listed in the tooltip of the line on the right. '
            'Each GID frame\'s line cut is summed over the run\'s signal rows, per Monc. The peaks of the run\'s mean '
            'profile are followed frame by frame. Each spectrum\'s line is fitted as Fit lines does, with the MCA '
            'tab\'s Fit options when they name a line, else the strongest line ± 0.8 keV.')
        top.addWidget(self.usePushButton)
        top.addWidget(QLabel('x', self))
        self.axisComboBox = QComboBox(self)
        self.axisComboBox.setObjectName('dynamicsAxisComboBox')
        self.axisComboBox.addItem('clock (min)', 'clock')
        self.axisComboBox.addItem('dose', 'dose')
        self.axisComboBox.setToolTip(
            'The shared axis. Clock: minutes since the first exposure began, at the middle of each exposure (GID '
            'frames from their point times; MCA spectra from their block\'s #D, written after counting, owner '
            '2026-11-28). Dose: received since the run began, every GID frame and MCA spectrum counted in time order '
            '(lss_core.dose; photons when the Monc gain and energy are known, else Monc counts). An MCA scan, whose '
            'header has none, uses the wavelength, gain and motors of the GID scan before it.')
        top.addWidget(self.axisComboBox)
        top.addWidget(QLabel('Peak', self))
        self.shapeComboBox = QComboBox(self)
        self.shapeComboBox.setObjectName('dynamicsShapeComboBox')
        for s in peaks.SHAPES:
            self.shapeComboBox.addItem(SHAPE_NAMES.get(s, s), s)
        self.shapeComboBox.setToolTip(
            'The shape fitted to each GID peak, on a linear background (lss_core.fitcore.peaks). Up to 3 peaks are found in '
            'the run\'s mean profile and followed in every frame from those centres. Changing it reduces the run again.')
        top.addWidget(self.shapeComboBox)
        self.allCheckBox = QCheckBox('All cuts', self)
        self.allCheckBox.setObjectName('dynamicsAllCutsCheckBox')
        self.allCheckBox.setToolTip(
            'Show every frame\'s line cut. Unticked: the frames selected in the list below the cuts, which starts with '
            '5 spread across the run (owner, 2026-11-28).')
        top.addWidget(self.allCheckBox)
        self.exportPushButton = QPushButton('Export', self)
        self.exportPushButton.setObjectName('dynamicsExportPushButton')
        self.exportPushButton.setToolTip(
            'Write <name>_dynamics.txt: one row per exposure in time order. GID frames carry each peak\'s area, height, '
            'centre, d-spacing, FWHM and coherence length with their errors; MCA spectra carry the line\'s area '
            '(the reader\'s fit and XeRay\'s) with errors. Times, the dose and the notes go in the header.')
        top.addWidget(self.exportPushButton)
        self.infoLabel = QLabel('', self)
        self.infoLabel.setObjectName('dynamicsInfoLabel')
        top.addWidget(self.infoLabel, 1)
        v.addLayout(top)
        split = QSplitter(Qt.Horizontal, self)
        split.setObjectName('dynamicsSplitter')         # handles and kept sizes: the window's keepSplitter (#585)
        self.splitter = split
        left = QSplitter(Qt.Vertical, split)             # the cuts above the frame list, either taller (#585)
        left.setObjectName('dynamicsCutsSplitter')
        self.cutsSplitter = left
        self.cutsWidget = MplWidget(left)
        self.cutsWidget.setObjectName('dynamicsCutsPlotWidget')
        self.cutsWidget.canvas.setToolTip(
            'GID line cuts: each frame\'s horizontal profile against Qxy, summed over the run\'s signal rows, per '
            'Monc. The colour follows time (dark: early, light: late).')
        left.addWidget(self.cutsWidget)
        self.frameListWidget = QListWidget(left)
        self.frameListWidget.setObjectName('dynamicsFrameListWidget')
        self.frameListWidget.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.frameListWidget.setToolTip(
            'The GID frames in time order. The cuts above show the frames selected here (Ctrl- and Shift-click to pick '
            'several), unless All cuts is ticked. It starts with 5 spread across the run.')
        left.addWidget(self.frameListWidget)
        self.plotWidget = MplWidget(split)
        self.plotWidget.setObjectName('dynamicsPlotWidget')
        self.plotWidget.canvas.setToolTip(
            'On one axis: the line cuts as a map (Qxy against time); each peak\'s area (filled) and height (open, right '
            'axis); its centre with the d-spacing 2π/Qxy on the right; its FWHM with the coherence length '
            '0.9 × 2π/FWHM on the right (apparent: the resolution is not taken out); and the fluorescence line\'s area '
            '(squares: the reader\'s fit; crosses: XeRay\'s). Per Monc. Gaps between steps stay empty in the map.')
        split.addWidget(left)
        split.addWidget(self.plotWidget)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        v.addWidget(split, 1)
        self.usePushButton.clicked.connect(lambda: self.runRequested and self.runRequested())
        self.shapeComboBox.currentIndexChanged.connect(lambda _i: self.res is not None and self.runRequested
                                                       and self.runRequested())
        self.exportPushButton.clicked.connect(lambda: self.exportRequested and self.exportRequested())
        self.axisComboBox.currentIndexChanged.connect(lambda _i: self.redraw())
        self.allCheckBox.stateChanged.connect(lambda _s: self.draw_cuts())
        self.frameListWidget.itemSelectionChanged.connect(self.draw_cuts)
        self.clear('Select the scans of a run in the scan list (GID and MCA steps together), then Use selected scans.')

    # ---- state
    def shape(self):
        return self.shapeComboBox.currentData() or 'gaussian'

    def axis(self):
        return self.axisComboBox.currentData() or 'clock'

    def clear(self, message):
        self.res = None
        self.frameListWidget.blockSignals(True)
        self.frameListWidget.clear()
        self.frameListWidget.blockSignals(False)
        self.infoLabel.setText(message)
        self.infoLabel.setToolTip('')
        for w in (self.cutsWidget, self.plotWidget):
            fig = w.canvas.figure
            fig.clf()
            w.canvas.ax = fig.add_subplot(111)
            w.canvas.ax.set_axis_off()
            w.canvas.draw()

    def show_result(self, res):
        """Show ``res`` (a ``dynamics.DynamicsResult``)."""
        self.res = res
        lst = self.frameListWidget
        lst.blockSignals(True)
        lst.clear()
        for k, (scan, point) in enumerate(res.frames):
            it = QListWidgetItem('S# %d pt %d · %.2f min' % (scan, point, res.t_gid[k]))
            it.setData(INDEX_ROLE, k)
            lst.addItem(it)
        for k in res.spread(SPREAD):
            lst.item(k).setSelected(True)
        lst.blockSignals(False)
        line = res.line_options.centres[0] if (res.line_options is not None and res.line_options.centres) else None
        n_gid = len(res.gid_scans)
        self.infoLabel.setText('%d GID step%s (%d frames), %d MCA step%s (%d spectra); %d peak%s%s%s'
                               % (n_gid, '' if n_gid == 1 else 's', len(res.frames), len(res.mca_scans),
                                  '' if len(res.mca_scans) == 1 else 's', len(res.spectra), len(res.tracks),
                                  '' if len(res.tracks) == 1 else 's',
                                  '; line %.3f keV' % line if line is not None else '',
                                  '; %d scans left out' % len(res.skipped) if res.skipped else ''))
        self.infoLabel.setToolTip('\n'.join(res.notes) or 'No notes')
        self.axisComboBox.model().item(1).setEnabled(res.dose_gid is not None or res.dose_mca is not None)
        if self.axis() == 'dose' and res.dose_gid is None and res.dose_mca is None:
            self.axisComboBox.blockSignals(True)
            self.axisComboBox.setCurrentIndex(0)
            self.axisComboBox.blockSignals(False)
        self.redraw()

    def selected_frames(self):
        """The frames the cuts show: all, or the list's selection (5 spread at first)."""
        if self.res is None:
            return []
        if self.allCheckBox.isChecked():
            return list(range(len(self.res.frames)))
        return sorted(int(it.data(INDEX_ROLE)) for it in self.frameListWidget.selectedItems())

    def xs(self):
        """(x of the GID frames, x of the MCA spectra, axis label)."""
        r = self.res
        if self.axis() == 'dose' and (r.dose_gid is not None or r.dose_mca is not None):
            return r.dose_gid, r.dose_mca, 'dose (%s)' % (r.dose_unit or '?')
        return r.t_gid, r.t_mca, 'time (min)'

    # ---- drawing
    def redraw(self):
        if self.res is None:
            return
        self.draw_cuts()
        self.draw_panels()

    def draw_cuts(self):
        r = self.res
        if r is None:
            return
        canvas = self.cutsWidget.canvas
        fig = canvas.figure
        fig.clf()
        ax = fig.add_subplot(111)
        canvas.ax = ax
        ks = self.selected_frames()
        import matplotlib
        cmap = matplotlib.colormaps['viridis']
        t = np.asarray(r.t_gid, float)
        span = (t.max() - t.min()) if t.size and t.max() > t.min() else 1.0
        for k in ks:
            p = r.profiles[k]
            V.points(ax, p[:, 0], p[:, 1], None, colour_=cmap(0.9 * (t[k] - t.min()) / span), joined=True,
                     markers=False, label='%.2f min (S# %d)' % (t[k], r.frames[k][0]))      # time is the colour
        ax.set_xlabel('Qxy (Å⁻¹)')
        ax.set_ylabel('I / Monc')
        ax.set_title('Line cuts: %s' % ('all %d frames' % len(ks) if self.allCheckBox.isChecked() else
                                        '%d frame%s' % (len(ks), '' if len(ks) == 1 else 's')))
        if 0 < len(ks) <= 8:
            _legend(ax)
        canvas.draw()

    def draw_panels(self):
        r = self.res
        canvas = self.plotWidget.canvas
        fig = canvas.figure
        fig.clf()
        ax = fig.subplots(len(PANELS), 1, sharex=True, gridspec_kw=dict(height_ratios=[1.4, 1, 1, 1, 1]))
        canvas.ax = ax[0]
        xg, xm, xlabel = self.xs()
        # the map: Qxy against time, the gaps between steps left empty
        if r.profiles and xg is not None and len(xg):
            q = np.asarray(r.profiles[0][:, 0], float)
            Y = np.array([np.interp(q, p[:, 0], p[:, 1]) if not np.array_equal(p[:, 0], q) else p[:, 1]
                          for p in r.profiles])
            order = np.argsort(q)
            q, Y = q[order], Y[:, order]
            xe, cols = gapped_edges(xg)
            C = np.full((len(q), len(xe) - 1), np.nan)
            for k, c in enumerate(cols):
                C[:, c] = Y[k]
            qm = 0.5 * (q[1:] + q[:-1])
            qe = np.concatenate([[q[0] - (qm[0] - q[0])], qm, [q[-1] + (q[-1] - qm[-1])]])
            ax[0].pcolormesh(xe, qe, np.ma.masked_invalid(C), shading='flat', cmap='viridis')
        ax[0].set_ylabel('Qxy (Å⁻¹)')
        ax[0].set_title('GID line cuts over %s' % ('time' if self.axis() == 'clock' else 'dose'))
        colours = ['C0', 'C1', 'C2', 'C3']
        twin = ax[1].twinx()
        for k, tr in enumerate(r.tracks):
            c = colours[k % len(colours)]
            v, e = tr.value('area')
            _eb(ax[1], xg, v, e, 'o-', 'peak %d area' % (k + 1), c)
            v, e = tr.value('height')
            _eb(twin, xg, v, e, 's--', 'peak %d height' % (k + 1), c, hollow=True, ms=6)
            for name, a in (('centre', ax[2]), ('fwhm', ax[3])):
                v, e = tr.value(name)
                _eb(a, xg, v, e, 'o-', 'peak %d (%.4g Å⁻¹)' % (k + 1, tr.ref), c)
        ax[1].set_ylabel('area')
        twin.set_ylabel('height')
        ax[2].set_ylabel('centre (Å⁻¹)')
        ax[3].set_ylabel('FWHM (Å⁻¹)')
        if r.tracks:
            _legend(ax[2])

        if r.tracks:                     # no peak: no d or coherence to read off the panels
            from lss_core import gidpeaks
            # finite transforms where a panel reaches 0 or below (autoscaled or panned: #599)
            ax[2].secondary_yaxis('right', functions=(gidpeaks.secondary_d,
                                                      gidpeaks.secondary_d)).set_ylabel('d (Å)')
            ax[3].secondary_yaxis('right', functions=(gidpeaks.secondary_coherence,
                                                      gidpeaks.secondary_coherence)).set_ylabel('coherence (Å)')
        if r.line is not None and xm is not None and len(xm):
            _eb(ax[4], xm, r.line[0], r.line[1], 's-', 'line (reader)', 'C3')
            if r.line_xeray is not None and np.any(np.isfinite(r.line_xeray[0])):
                _eb(ax[4], xm, r.line_xeray[0], r.line_xeray[1], 'x--', 'line (XeRay)', 'C7', ms=6)
            _legend(ax[4])
        ax[4].set_ylabel('line area')
        ax[4].set_xlabel(xlabel)
        fig.align_ylabels(ax)
        canvas.draw()
