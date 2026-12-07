"""The GID tab (#302, the owner, 2026-11-30): "We need a GID tab ... that can then have a burn test button that
opens that tab. When there is a static angle 'burn test' of GID type, the GID tab should open (not SpecPlot tab)
and show the first and last frame detector images, and the fit of the first frame and last frame line cuts that
the burn testing will use, allow user to change the qz range easily."

The page: the first and last frames in Q (Qxy across, Qz up) on the image panel (views/image.py, #465 plan 2)
with the band of Qz summed into the line cut shaded and dragged there;
under them, both line cuts on one axis with the fits the burn test makes of them (``burnview.draw_first_last``;
#431, the owner, 2026-12-03: "compare the first and last frames on the same axis"), following the frames' Qxy axis (the frames' zoom moves the cut's limits). The band is typed (Qz from, to) or dragged on either frame; "From the mean
frame" goes back to the burn test's own choice (the rows where the mean frame's signal is, Q-BURN-6). The window
does the measuring (``MainWindow.showGidBurn``); this page draws (``show_burn``) and reports what the user changes.
"""
import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QCheckBox, QPushButton,
                             QSplitter)

import burnview
from lss_core import display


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
                         'detector rows). Type it, or drag the band on either frame; the fits are redone at once. '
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
        from views.image import ImagePanel
        self.splitter = QSplitter(Qt.Vertical, self)
        self.splitter.setObjectName('gidBurnSplitter')
        self.splitter.setChildrenCollapsible(False)
        self.frames = ImagePanel(self, colorbar=False)
        self.frames.setObjectName('gidFramesPanel')
        self.plot = MplWidget(self)
        self.plot.setObjectName('gidPlotWidget')
        self.splitter.addWidget(self.frames)
        self.splitter.addWidget(self.plot)
        self.splitter.setStretchFactor(0, 5)               # the frames over the cut as 1.25 : 1.0, as the gridspec was
        self.splitter.setStretchFactor(1, 4)
        self.splitter.setSizes([500, 400])
        lay.addWidget(self.splitter, 1)
        self.frames.band_changed.connect(self._dragged)
        self.frames.view_changed.connect(self._zoomed)
        self.statusLabel = QLabel('', self)
        self.statusLabel.setObjectName('gidStatusLabel')
        self.statusLabel.setWordWrap(True)
        lay.addWidget(self.statusLabel)
        self.cut = None                   # the line cut's matplotlib axes (None while empty)
        self._quiet = False
        self.band = None
        self._extents, self._view = None, None   # the frames shown and the user's zoom of them
        self.empty()

    # ---- drawing ----

    def empty(self, text=None):
        self.frames.clear(text or 'Select the frames of a static-angle GID scan (a GID burn test): its first and '
                          'last frames and the fits of their line cuts appear here.')
        self.frames.set_band(None)
        for k in range(self.frames.tiles()):
            self.frames.set_shades(k, [])
        self.plot.canvas.fig.clf()
        self.cut = None
        self.band = None
        self._extents, self._view = None, None   # the frames shown and the user's zoom of them
        self.burnButton.setEnabled(False)
        self.plot.canvas.draw()

    def show_burn(self, frames, profiles, reference, details, band, rows, info, fontsize=None, log=True, cmap='viridis'):
        """``frames``: [(image, extent, title)] of the first and last frame (extent: Qxy0, Qxy1, Qz0, Qz1);
        ``profiles``, ``details``: their line cuts and the burn test's fits; ``reference``: the window and
        shape of the burn's reading; ``band``: (Qz low, high) summed; ``rows``: the detector rows."""
        imgs = [np.asarray(f[0], float) for f in frames]
        pos = np.concatenate([a[np.isfinite(a) & (a > 0)] for a in imgs]) if imgs else np.zeros(0)
        if log and pos.size:
            lo, hi = float(np.percentile(pos, 1.0)), float(np.percentile(pos, 99.999))
        else:
            log = False
            allv = np.concatenate([a[np.isfinite(a)] for a in imgs]) if imgs else np.zeros(1)
            lo, hi = float(np.percentile(allv, 1.0)), float(np.percentile(allv, 99.999))
        lo, hi = display.safe_limits(lo, hi, log)
        fr = self.frames
        fr.set_tiles(len(frames))
        fr.set_scale(log, lo, hi, cmap)
        fr.set_labels('', 'Qz (Å⁻¹)')
        for k, (img, ext, title) in enumerate(frames):
            fr.set_frame(k, img, ext, title)
            window = reference['window'] if reference is not None and 'window' in reference else None
            fr.set_shades(k, [] if window is None else
                          [dict(lo=window[0], hi=window[1], orientation='vertical', colour='#257de0', alpha=0.10)])
        fr.set_band(band)
        extents = [tuple(float(v) for v in f[1]) for f in frames]
        if extents != self._extents:          # other frames: each shown whole, the user's zoom forgotten
            self._extents, self._view = extents, None
        if self._view is None:
            fr.fit_all()
        else:                                 # the same frames drawn again (a band moved): the zoom kept
            fr.set_view_range(self._view)
        fig = self.plot.canvas.fig
        fig.clf()
        self.cut = cut = fig.add_subplot(111)
        burnview.tight_stack(fig)
        tags = [f[2].split(' ', 2)[-1] if f[2].startswith('S# ') else f[2] for f in frames]   # 'pt 1 (first frame)'
        burnview.draw_first_last(cut, profiles, reference, details, tags,
                                 'line cuts, rows %d–%d' % tuple(rows), fontsize=fontsize)
        if self._view is not None:
            cut.set_xlim(*self._view[0])                        # the frames' zoom, as sharex gave
        elif frames:
            cut.set_xlim(frames[0][1][0], frames[0][1][1])      # the frames' Qxy, as sharex gave
        self.band = tuple(band)
        self._quiet = True
        self.loSpin.setValue(float(band[0]))
        self.hiSpin.setValue(float(band[1]))
        self._quiet = False
        self.infoLabel.setText(info)
        self.burnButton.setEnabled(True)
        self.plot.canvas.draw()

    def _zoomed(self, r, how):
        """The user zoomed the frames: the line cut shows the same Qxy (what sharex gave), and the zoom is kept
        while the same frames are drawn again (a band moved)."""
        self._view = (tuple(r[0]), tuple(r[1]))
        if self.cut is not None:
            self.cut.set_xlim(*r[0])
            self.plot.canvas.draw_idle()

    def status(self, text, tip=''):
        self.statusLabel.setText(text)
        self.statusLabel.setToolTip(tip)

    # ---- what the user changes ----

    def _dragged(self, lo, hi):
        """The band was dragged on a frame (ImagePanel.band_changed)."""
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
