"""The GID tab (#302, the owner, 2026-11-30): "We need a GID tab ... that can then have a burn test button that
opens that tab. When there is a static angle 'burn test' of GID type, the GID tab should open (not SpecPlot tab)
and show the first and last frame detector images, and the fit of the first frame and last frame line cuts that
the burn testing will use, allow user to change the qz range easily."

The page: the first and last frames in Q (Qxy across, Qz up) with the band of Qz summed into the line cut shaded;
under them, both line cuts on one axis with the fits the burn test makes of them (``burnview.draw_first_last``;
#431, the owner, 2026-12-03: "compare the first and last frames on the same axis"), sharing the images' Qxy axis. The band is typed (Qz from, to) or dragged on either image; "From the mean
frame" goes back to the burn test's own choice (the rows where the mean frame's signal is, Q-BURN-6). The window
does the measuring (``MainWindow.showGidBurn``); this page draws (``show_burn``) and reports what the user changes.
"""
import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QCheckBox, QPushButton)

import burnview


class GidTab(QWidget):
    """``bandChanged(lo, hi)``: the user set the Qz band (Å⁻¹); ``autoBand()``: back to the mean frame's rows;
    ``burnRequested()``: the Burn test button."""
    bandChanged = pyqtSignal(float, float)
    autoBand = pyqtSignal()
    burnRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        from mplwidget import MplWidget
        self.setObjectName('gidTab')
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.infoLabel = QLabel('Select the frames of a static-angle GID scan (a GID burn test) to see them here.', self)
        self.infoLabel.setObjectName('gidInfoLabel')
        row.addWidget(self.infoLabel, 1)
        row.addWidget(QLabel('Qz summed', self))
        self.loSpin, self.hiSpin = QDoubleSpinBox(self), QDoubleSpinBox(self)
        for s, name, end in ((self.loSpin, 'gidQzLowSpinBox', 'bottom'), (self.hiSpin, 'gidQzHighSpinBox', 'top')):
            s.setObjectName(name)
            s.setDecimals(4)
            s.setSingleStep(0.002)
            s.setRange(-1.0, 5.0)
            s.setSuffix(' Å⁻¹')
            s.setKeyboardTracking(False)
            s.setToolTip('The %s of the band of Qz summed into each frame\'s line cut (the burn test sums these '
                         'detector rows). Type it, or drag across either image; the fits are redone at once. '
                         '"From the mean frame" goes back to the burn test\'s own choice' % end)
            s.valueChanged.connect(self._typed)
        row.addWidget(self.loSpin)
        row.addWidget(QLabel('to', self))
        row.addWidget(self.hiSpin)
        self.autoBox = QCheckBox('From the mean frame', self)
        self.autoBox.setObjectName('gidQzAutoCheckBox')
        self.autoBox.setChecked(True)
        self.autoBox.setToolTip('The band where the mean frame\'s signal is: the rows where the peak\'s row profile '
                                'is above 10 % of its maximum, two rows added on each side (Q-BURN-6, the burn '
                                'test\'s default). Untick, or set the band, to choose it yourself')
        self.autoBox.toggled.connect(self._auto)
        row.addWidget(self.autoBox)
        self.burnButton = QPushButton('Burn test', self)
        self.burnButton.setObjectName('gidBurnPushButton')
        self.burnButton.setToolTip('Open the Burn test tab and measure every frame with this band: the points '
                                   'appear as each frame is fitted, the trends when they are done')
        self.burnButton.clicked.connect(self.burnRequested.emit)
        self.burnButton.setEnabled(False)
        row.addWidget(self.burnButton)
        lay.addLayout(row)
        self.plot = MplWidget(self)
        self.plot.setObjectName('gidPlotWidget')
        lay.addWidget(self.plot, 1)
        self.statusLabel = QLabel('', self)
        self.statusLabel.setObjectName('gidStatusLabel')
        self.statusLabel.setWordWrap(True)
        lay.addWidget(self.statusLabel)
        self.axes = {}
        self.spans = []
        self._quiet = False
        self.band = None
        self.empty()

    # ---- drawing ----

    def empty(self, text=None):
        fig = self.plot.canvas.fig
        fig.clf()
        ax = fig.add_subplot(111)
        ax.axis('off')
        ax.text(0.5, 0.5, text or 'Select the frames of a static-angle GID scan (a GID burn test): its first and '
                'last frames and the fits of their line cuts appear here.', ha='center', va='center', wrap=True,
                transform=ax.transAxes)
        self.axes = {}
        self.spans = []
        self.burnButton.setEnabled(False)
        self.plot.canvas.draw()

    def show_burn(self, frames, profiles, reference, details, band, rows, info, fontsize=None, log=True, cmap='viridis'):
        """``frames``: [(image, extent, title)] of the first and last frame (extent: Qxy0, Qxy1, Qz0, Qz1);
        ``profiles``, ``details``: their line cuts and the burn test's fits; ``reference``: the window and
        shape of the burn's reading; ``band``: (Qz low, high) summed; ``rows``: the detector rows."""
        from matplotlib.colors import LogNorm, Normalize
        from matplotlib.widgets import SpanSelector
        fig = self.plot.canvas.fig
        fig.clf()
        gs = fig.add_gridspec(2, 2, height_ratios=[1.25, 1.0])
        burnview.tight_stack(fig)
        imgs = [np.asarray(f[0], float) for f in frames]
        pos = np.concatenate([a[np.isfinite(a) & (a > 0)] for a in imgs]) if imgs else np.zeros(0)
        if log and pos.size:
            norm = LogNorm(vmin=float(np.percentile(pos, 1.0)), vmax=float(np.percentile(pos, 99.999)))
        else:
            allv = np.concatenate([a[np.isfinite(a)] for a in imgs]) if imgs else np.zeros(1)
            norm = Normalize(vmin=float(np.percentile(allv, 1.0)), vmax=float(np.percentile(allv, 99.999)))
        self.axes = {}
        self.spans = []
        first_img = None
        cut = None
        for k, ((img, ext, title), prof, det) in enumerate(zip(frames, profiles, details)):
            ax = fig.add_subplot(gs[0, k], sharey=first_img, sharex=first_img)
            first_img = first_img or ax
            ax.imshow(img, origin='lower', extent=ext, aspect='auto', norm=norm, cmap=cmap, interpolation='nearest')
            ax.axhspan(band[0], band[1], color='w', alpha=0.18, lw=0)
            for b in band:
                ax.axhline(b, color='w', lw=1.0, ls='--')
            ax.set_title(title, fontsize=fontsize, loc='left')
            ax.set_ylabel('$Q_z$ (Å$^{-1}$)', fontsize=fontsize)
            ax.tick_params(axis='x', labelbottom=False)
            if cut is None:                       # #431: one axis for both line cuts, across the two columns
                cut = fig.add_subplot(gs[1, :], sharex=ax)
            if reference is not None and 'window' in reference:
                ax.axvspan(*reference['window'], color='#257de0', alpha=0.10, lw=0)
            self.axes[k] = (ax, cut)
            self.spans.append(SpanSelector(ax, self._dragged, 'vertical', useblit=False, interactive=False,
                                           props=dict(alpha=0.25, facecolor='w')))
        if cut is not None:
            tags = [f[2].split(' ', 2)[-1] if f[2].startswith('S# ') else f[2] for f in frames]   # 'pt 1 (first frame)'
            burnview.draw_first_last(cut, profiles, reference, details, tags,
                                     'line cuts, rows %d–%d' % tuple(rows), fontsize=fontsize)
        self.band = tuple(band)
        self._quiet = True
        self.loSpin.setValue(float(band[0]))
        self.hiSpin.setValue(float(band[1]))
        self._quiet = False
        self.infoLabel.setText(info)
        self.burnButton.setEnabled(True)
        self.plot.canvas.draw()

    def status(self, text, tip=''):
        self.statusLabel.setText(text)
        self.statusLabel.setToolTip(tip)

    # ---- what the user changes ----

    def _dragged(self, lo, hi):
        if hi - lo <= 0:
            return
        self._set(lo, hi)

    def _typed(self, *_):
        if self._quiet:
            return
        lo, hi = float(self.loSpin.value()), float(self.hiSpin.value())
        if hi > lo:
            self._set(lo, hi)

    def _set(self, lo, hi):
        self._quiet = True
        self.loSpin.setValue(lo)
        self.hiSpin.setValue(hi)
        self.autoBox.setChecked(False)
        self._quiet = False
        self.bandChanged.emit(float(lo), float(hi))

    def _auto(self, on):
        if on and not self._quiet:
            self.autoBand.emit()
