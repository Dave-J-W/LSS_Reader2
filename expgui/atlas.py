"""The reflectivity atlas in the experiment layout (#449; design:
docs/superpowers/specs/2026-12-04-reflectivity-atlas-design.md): Reflectivity › Reduce & fit.

- ``AtlasWidget``: the atlas (``atlasplot.draw`` of the model's ``lss_core.atlas.Atlas``) with its controls (preset,
  R or R/R_F, the error display, the layers), and the ROI close-up beside it (``roipanel.RoiPanel``, the Pilatus
  tab's panel): a click on a point shows its frame there, as Ref Patch sums it, with the point's numbers and error
  parts. A click on a join's band opens the join dialog.
- ``JoinPanel``: one join: the overlap's points with an in/out tick each, the joint fit's points either side (shown,
  not edited: the owner, 2026-12-04), the fitted factor, the foils' ratio and the factor used, a choice among them,
  and a close-up of the two scans with the fit and the residuals.
- ``JoinDialog``: a ``JoinPanel`` in a dialog. Apply reduces again with the drops and the factor (the model's
  ``drops`` and ``factors``, as the reader's Ref Patch keeps them); Cancel changes nothing. Reflectivity › Patching
  works the same panel through join by join instead (``expgui.refl.JoinProcess``, the #882 prototype).
"""
import math

import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QAction, QButtonGroup, QCheckBox, QComboBox, QDialog,
                             QDialogButtonBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QMenu, QPushButton,
                             QRadioButton, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QToolButton,
                             QVBoxLayout, QWidget)

import atlasplot as P
from views import addendumtip
from views import plot as V


# What leaving a point of the join dialog out does (the owner, 2026-12-23: show it). The patch keeps the curve so far's
# Qz rows through the overlap and the new scan enters there only interpolated into them (lss_core.reflectivity
# drop_points), so a new-scan point at or below the curve so far's last Qz removes no row, and a row of the curve so
# far removes its Qz (main man, 2026-12-23: by design of the join)
OWN_ROW = 'Untick to leave this point out of the patch at this join (Apply)'
AVERAGED_IN = ('Averaged into the curve so far here: leaving it out moves R of the rows about this Qz and removes no '
               'point (Apply)')
DROPS_QZ_SHARED = ('Leaving it out drops this Qz from the curve; the new scan\'s point here only feeds the '
                   'neighbouring rows (Apply)')
QZ_SAME = 1e-9


def row_effect(j, side, k):
    """What leaving row ``k`` of side 'a' (the curve so far) or 'b' (the new scan) of join ``j`` (an AtlasJoin) out
    does, in words: ``AVERAGED_IN``, ``DROPS_QZ_SHARED`` or ``OWN_ROW``."""
    a_last = float(j.a[-1, 0])
    if side == 'b':
        return AVERAGED_IN if float(j.b[k, 0]) <= a_last + QZ_SAME else OWN_ROW
    q = float(j.a[k, 0])
    if q < a_last - QZ_SAME and np.any(np.abs(np.asarray(j.b, float)[:, 0] - q) < QZ_SAME):
        return DROPS_QZ_SHARED
    return OWN_ROW


def _pct(x):
    return ('%+.2f %%' % x).replace('-', '\u2212')


def drop_effect(before, after, j, drops):
    """What the drops ``drops`` (the dialog's action: indices >= 0 into the new scan, negative into the curve so far)
    at join ``j`` changed, from the atlas ``before`` and ``after`` the reduction: the points left out, whether their
    Qz left the curve or R there moved, and the join's factor. '' when nothing was dropped."""
    if not drops:
        return ''
    J = before.joins[j]
    left, qs = [], []
    for d in drops:
        side = (J.b, 'S# %s' % J.scan_b) if d >= 0 else (J.a, 'S# %s (so far)' % J.scan_a)
        q = float(side[0][d, 0])
        left.append('%s at Qz %.4f' % (side[1], q))
        qs.append(q)
    said = ['Join %d: left out %s.' % (j + 1, ', '.join(left))]
    qb, rb = np.asarray(before.qz, float), np.asarray(before.r, float)
    qa, ra = np.asarray(after.qz, float), np.asarray(after.r, float)
    gone, moved = [], []
    for q in qs:
        ia, ib = np.nonzero(np.abs(qa - q) < QZ_SAME)[0], np.nonzero(np.abs(qb - q) < QZ_SAME)[0]
        if not ia.size:
            gone.append(q)
        elif ib.size and rb[ib[0]]:
            moved.append('R at Qz %.4f moved %s' % (q, _pct(100 * (ra[ia[0]] / rb[ib[0]] - 1))))
    if gone:
        said.append('The point%s at Qz %s left the curve (%d \u2192 %d points).' % (
            's' if len(gone) > 1 else '', ', '.join('%.4f' % q for q in gone), len(qb), len(qa)))
    if moved:
        said.append(('No point left the curve; ' if not gone else '') + '; '.join(moved) + '.')
    fb = (J.factor or J.fitted) if J is not None else None
    Ja = after.joins[j] if j < len(after.joins) else None
    fa = (Ja.factor or Ja.fitted) if Ja is not None else None
    if fb and fa and fb[0] and abs(fa[0] / fb[0] - 1) > 1e-9:
        said.append("The join's factor moved %s, and every point after the join with it." % _pct(
            100 * (fa[0] / fb[0] - 1)))
    return ' '.join(said)

MUTED = '#6b7280'
ATLAS_TIP = ('The reflectivity atlas: everything that goes into the curve; click a point for its frame, a join for '
             'its dialog.')
LAYERS = (('joins', 'Joins', 'The overlaps as bands coloured by their worst flag; click one for its dialog'),
          ('fits', 'Fits on ROI counts', 'The joint fit\'s curve at each join, and the edge\'s fits in the inset'),
          ('inset', 'Edge inset', 'The points near Qc with the edge fit, Qc, the Qoff proposals and σ_Q'),
          ('background_curve', 'Background curve', 'The background level (B̄ = (B1 + B2)/2) on the curve\'s scale'))


class AtlasWidget(QWidget):
    """The atlas and the close-up beside it (module docstring). ``set_atlas`` draws a new atlas; ``joinApplied``
    carries (join, drops list or None, factor or None, restore) from the join dialog."""
    joinApplied = pyqtSignal(int, object, object, bool)

    def __init__(self, parent=None, model=None):
        super().__init__(parent)
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT
        from matplotlib.figure import Figure
        self.model = model
        self.atlas = None
        self.picks = P.Picks()
        self.style = P.DETAIL
        self.setObjectName('reflAtlasWidget')
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        split.setObjectName('reflAtlasSplitter')
        h.addWidget(split)
        left = QFrame()
        left.setFrameShape(QFrame.StyledPanel)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(4, 4, 4, 4)
        lv.addLayout(self._controls())
        self.fig = Figure(figsize=(6, 7))
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setObjectName('reflAtlasCanvas')
        addendumtip.tip(self.canvas, ATLAS_TIP, 'exp.ref.atlas')
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.canvas.setMinimumHeight(560)
        lv.addWidget(self.canvas, 1)
        bar = NavigationToolbar2QT(self.canvas, left)
        bar.setIconSize(bar.iconSize() * 0.7)
        lv.addWidget(bar)
        self.noteLabel = QLabel('')
        self.noteLabel.setObjectName('reflAtlasNoteLabel')
        self.noteLabel.setWordWrap(True)
        self.noteLabel.setStyleSheet('color: %s;' % MUTED)
        lv.addWidget(self.noteLabel)
        split.addWidget(left)
        split.addWidget(self._roi_side())
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([3000, 1100])
        self.canvas.mpl_connect('pick_event', self.picked)
        self.draw()

    # ---- the controls
    def _controls(self):
        row = QHBoxLayout()
        self.presetCombo = QComboBox()
        self.presetCombo.setObjectName('reflAtlasPresetComboBox')
        self.presetCombo.addItem('Detail (atlas)', 'detail')
        self.presetCombo.addItem('Comparison (clutter off)', 'comparison')
        addendumtip.tip(self.presetCombo, 'Two sets of defaults: Detail shows every layer, Comparison turns the '
                                          'clutter off.', 'exp.ref.atlas-view')
        row.addWidget(QLabel('View'))
        row.addWidget(self.presetCombo)
        self.rrfCheck = QCheckBox('R/R_F')
        self.rrfCheck.setObjectName('reflAtlasRrfCheckBox')
        self.rrfCheck.setToolTip('Draw R/R_F (the Fresnel reflectivity at the Qc set, after Qoff) instead of R; the '
                                 'errors and the parts scale with each point')
        row.addWidget(self.rrfCheck)
        row.addWidget(QLabel('Errors'))
        self.errorsCombo = QComboBox()
        self.errorsCombo.setObjectName('reflAtlasErrorsComboBox')
        for key, text in P.ERRORS:
            self.errorsCombo.addItem(text, key)
        addendumtip.tip(self.errorsCombo, 'How each point\'s error is drawn: bars, a band, violins or the error '
                                          'budget\'s parts.', 'exp.ref.atlas-errors')
        row.addWidget(self.errorsCombo)
        self.layersButton = QToolButton()
        self.layersButton.setObjectName('reflAtlasLayersToolButton')
        self.layersButton.setText('Layers ▾')
        self.layersButton.setPopupMode(QToolButton.InstantPopup)
        self.layersButton.setToolTip('Which layers and tracks are drawn (each a tick); the preset sets them, a tick '
                                     'here changes them')
        menu = QMenu(self.layersButton)
        self.layerActions = {}
        for key, text, tip in LAYERS:
            a = QAction(text, menu, checkable=True)
            a.setToolTip(tip)
            a.toggled.connect(self.layers_changed)
            menu.addAction(a)
            self.layerActions[key] = a
        menu.addSeparator()
        menu.addSection('Tracks under the curve')
        for key, text in P.TRACKS:
            a = QAction(text, menu, checkable=True)
            a.setToolTip(TRACK_TIPS.get(key, ''))
            a.toggled.connect(self.layers_changed)
            menu.addAction(a)
            self.layerActions['track:' + key] = a
        menu.setToolTipsVisible(True)
        self.layersButton.setMenu(menu)
        row.addWidget(self.layersButton)
        row.addStretch(1)
        self.presetCombo.currentIndexChanged.connect(self.preset_changed)
        self.rrfCheck.toggled.connect(self.controls_changed)
        self.errorsCombo.currentIndexChanged.connect(self.controls_changed)
        self._set_controls(self.style)
        return row

    def _set_controls(self, st):
        self._quiet = True
        self.rrfCheck.setChecked(st.rrf)
        self.errorsCombo.setCurrentIndex(max(0, self.errorsCombo.findData(st.errors)))
        for key, _, _ in LAYERS:
            self.layerActions[key].setChecked(bool(getattr(st, key)))
        for key, _ in P.TRACKS:
            self.layerActions['track:' + key].setChecked(key in st.tracks)
        self._quiet = False

    def preset_changed(self, *_a):
        base = P.PRESETS[self.presetCombo.currentData()]
        self.style = base.but(rrf=self.rrfCheck.isChecked())
        self._set_controls(self.style)
        self.draw()

    def controls_changed(self, *_a):
        if getattr(self, '_quiet', False):
            return
        self.style = self.style.but(rrf=self.rrfCheck.isChecked(), errors=self.errorsCombo.currentData())
        self.draw()

    def layers_changed(self, *_a):
        if getattr(self, '_quiet', False):
            return
        kw = {key: self.layerActions[key].isChecked() for key, _, _ in LAYERS}
        kw['tracks'] = tuple(k for k, _ in P.TRACKS if self.layerActions['track:' + k].isChecked())
        self.style = self.style.but(**kw)
        self.draw()

    # ---- the close-up
    def _roi_side(self):
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
        from matplotlib.figure import Figure
        from roipanel import RoiPanel
        from views.image import ImagePanel
        side = QFrame()
        side.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(side)
        v.setContentsMargins(4, 4, 4, 4)
        t = QLabel('<b>The point\'s frame</b>')
        addendumtip.tip(t, 'The ROI close-up of the point clicked: its frame, the boxes Ref Patch sums, the profiles '
                           'and the sums.', 'exp.ref.roi-title')
        v.addWidget(t)
        self.roiLog = QCheckBox('log')
        self.roiLog.setObjectName('reflAtlasRoiLogCheckBox')
        self.roiLog.setChecked(True)
        self.roiLog.setToolTip('The close-up\'s colour scale: log (default) or linear')
        v.addWidget(self.roiLog)
        # the frame on an image panel (#465 plan 2: the wheel zooms, a drag pans), its profiles on a canvas below
        self.roiImage = ImagePanel(side)
        self.roiImage.setObjectName('reflAtlasRoiImage')
        addendumtip.tip(self.roiImage, 'The point\'s frame, zoomed to its boxes: white is the signal, cyan the '
                                       'background.', 'ref.roi-closeup')
        self.roiImage.setMinimumSize(240, 160)
        self.roiImage.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        v.addWidget(self.roiImage, 2)
        from views.linecut import LineCut           # the owner's 2026-12-23 rule (#679): every 2-D image has one
        self.lineCut = LineCut.for_panel(self.roiImage, ('column', 'row'), ('px', 'px'), 'y', 'reflAtlasRoiCut', self)
        v.addWidget(self.lineCut.widget)
        rfig = Figure(figsize=(3, 2.5))
        self.roiCanvas = FigureCanvasQTAgg(rfig)
        self.roiCanvas.setObjectName('reflAtlasRoiCanvas')
        self.roiCanvas.setMinimumWidth(240)
        self.roiCanvas.setMinimumHeight(180)
        self.roiCanvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        v.addWidget(self.roiCanvas, 3)
        self.roiNumbers, self.roiCues, self.roiCursor = QLabel(''), QLabel(''), QLabel('')
        for w in (self.roiNumbers, self.roiCues):
            w.setWordWrap(True)
            w.setMaximumHeight(80)
            v.addWidget(w)
        self.pointLabel = QLabel('Click a point of the atlas.')
        self.pointLabel.setObjectName('reflAtlasPointLabel')
        self.pointLabel.setWordWrap(True)
        self.pointLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.pointLabel.setMaximumHeight(140)
        self.pointLabel.setToolTip('The point clicked: its scan and frame, Qz, R and its error, the sums of its '
                                   'boxes and the error\'s parts (as Help › Error contributions)')
        v.addWidget(self.pointLabel)
        self.roi = RoiPanel(self.roiImage, self.roiCanvas, self.roiNumbers, self.roiCues, self.roiCursor, self.roiLog,
                            wide=False)
        self.roi.numbers_key, self.roi.cues_key = 'exp.ref.roi-sums', 'exp.ref.roi-checks'
        self.roi.clear('Click a point of the atlas: its frame shows here')
        self.roiLog.stateChanged.connect(lambda *_: self.roi.view is not None and self.roi.show(self.roi.view))
        self.selected = None
        return side

    # ---- drawing and picking
    def set_atlas(self, atlas):
        self.atlas = atlas
        self.draw()

    def draw(self):
        if self.atlas is None:
            self.fig.clf()
            ax = self.fig.add_subplot(111)
            ax.set_axis_off()
            ax.text(0.5, 0.5, getattr(self, 'message', 'Choose a series: it is reduced at once'), ha='center',
                    va='center', color=MUTED, transform=ax.transAxes, wrap=True)
            self.picks = P.Picks()
            self.noteLabel.setText('')
        else:
            self.picks = P.draw(self.fig, self.atlas, self.style)
            notes = list(self.atlas.notes)
            damage = [j for j in self.atlas.joins if j.damage]
            if damage:
                notes.insert(0, 'Inspect: possible damage at %s' % ', '.join(
                    'J%d (%s)' % (j.join + 1, '; '.join(j.damage_why)) for j in damage))
            self.noteLabel.setText(' · '.join(notes))
        self.canvas.draw_idle()

    def show_message(self, text):
        self.message = text
        self.atlas = None
        self.draw()

    def picked(self, event):
        hit = self.picks.at(event)
        if hit is None:
            return
        if hit[0] == 'point':
            self.show_point(hit[2])
        elif hit[0] == 'join':
            self.open_join(hit[2])

    def show_point(self, i):
        """The point ``i``'s frame in the close-up, and its numbers."""
        a = self.atlas
        if a is None or not (0 <= i < len(a.qz)):
            return
        self.selected = i
        frames = a.frames[i]
        lines = ['<b>Qz %.5f</b> · R %.4g ± %.2g (%.2f %%)' % (a.qz[i], a.r[i], a.sigma[i],
                                                             100 * a.sigma[i] / a.r[i] if a.r[i] else float('nan'))]
        if frames:
            lines.append('from %s' % ', '.join('S# %d point %d' % f for f in frames)
                         + ('' if len(frames) == 1 else ' (two scans at this Qz: the first shown)'))
        if a.parts is not None:
            tot2 = a.sigma[i] ** 2
            lines.append('; '.join('<span style="color:%s">■</span> %s %.1f %%' % (
                P.PART_COLOURS[n], P.PART_LABELS[n], 100 * a.parts[n][i] ** 2 / tot2 if tot2 else 0.0)
                for n in P.PART_ORDER if n in a.parts) + ' of the variance')
        self.pointLabel.setText('<br>'.join(lines))
        if not frames or self.model is None:
            self.roi.clear('No frame behind this point')
            return
        try:
            view = roi_view(self.model, *frames[0])
        except Exception as e:                                     # noqa: BLE001 (said in the panel)
            self.roi.clear('Frame not shown: %s' % e)
            return
        if isinstance(view, str):
            self.roi.clear(view)
        else:
            self.roi.show(view)

    def open_join(self, j):
        a = self.atlas
        if a is None or not (0 <= j < len(a.joins)):
            return None
        dlg = JoinDialog(self, a, j, self.model)
        self._dialog = dlg
        dlg.applied.connect(lambda *args: self.joinApplied.emit(*args))
        dlg.show()
        return dlg


TRACK_TIPS = {'errors': 'σ/R in % along the curve, stacked by the parts\' shares of the variance (Help › Error '
                        'contributions\' colours): where the error comes from',
              'absorber': 'The absorber setting of each scan (foils in)',
              'slits': 'The S1 and S2 vertical gaps (top + bottom blades, mm) of each scan; ▼ where one changes',
              'spot': 'Sample_X and Tilt of each scan (#P): a change means the beam meets another spot',
              'background': 'B̄/S per point: the background boxes\' mean over the signal box',
              'monitor': 'Monc per point',
              'roi_offset': 'How far the spot was found from the expected pixel, per point (px)',
              'dose': 'Photons on the sample by the end of each scan (lss_core.dose), summed over the series'}


def roi_view(model, scan, point):
    """The close-up's view (``RoiPanel.show``) of frame ``point`` of ``scan`` as Ref Patch sums it with the model's
    settings (``reflectivity.frame_row``; on the Pilatus 1M the spot the result found), or a sentence why not."""
    from lss_core import display, reflectivity as refl
    from TwoDDetector import TwoDDetector
    from expgui.refl import parse_slit
    f = next((g for g in model.frames() if g.scan == scan and g.index == point), None)
    if f is None:
        return 'S# %d point %d has no frame on disk' % (scan, point)
    st = model.settings
    det = TwoDDetector('Pilatus')
    det.openFile(f.path)
    image, error = np.array(det.imageData, float), np.array(det.errorData, float)
    slit = parse_slit(st['slit'])
    direction = st['direction']
    first = next(g for g in model.frames() if g.scan == f.scan) is f
    sp = model.exp.scans[f.scan].parameters
    r = model.result
    if sp.get('DetectorModel') == 'Pilatus 1M':
        spot = r.spots.get((f.scan, f.index)) if r is not None else None
        if spot is None:
            return 'Pilatus 1M: reduce first to see where its spot was found'
        slit = (slit[1], slit[0])
        direction = 'V' if direction == 'H' else 'H'
        s = slit[0] if direction == 'H' else slit[1]
        bg = float(st['bg_offset']) * f.distance * math.pi / 180 / refl.PIXEL_MM / s
        use = [5, slit[1]] if (first or st['low_qz_slit']) and 0.02 < f.qz < 0.03 else list(slit)
        cen = list(spot[:2])
        det.peakLocate(image, error, cen=cen, mon=f.monitor)
        where = 'Pilatus 1M: the spot %s' % ('found here' if spot[2] else 'not found: at the prediction')
    else:
        _, info = refl.frame_row(det, image, error, f.monitor, f.beam_xy, f.qz, slit, float(st['bg_offset']),
                                 direction, f.distance, low_qz_slit=first or bool(st['low_qz_slit']))
        use, cen, bg = list(info['slit']), list(info['centre']), info['bg']
        where = 'centre %d, %d (%+d, %+d px from the beam pixel)' % (cen[0], cen[1], info['offset'][0],
                                                                    info['offset'][1])
    vals = det.sumROI(slit=use, cen=cen, dir=direction, bg=bg)
    net, neterr = det.netROI()
    sums = tuple(float(x) for x in tuple(vals) + (net, neterr))
    boxes = display.roi_boxes(use, cen, bg, direction)
    img, err = np.asarray(det.imageData, float), np.asarray(det.errorData, float)
    region = display.roi_region(boxes, img.shape, direction)
    if region is None:
        return 'No ROI: the boxes are off the frame'
    cues = display.roi_cues(img, err, boxes, sums, direction, None, None, 'ref')
    return {'image': img, 'error': err, 'region': region, 'boxes': boxes, 'old': None, 'direction': direction,
            'sums': sums, 'rates': None, 'cues': cues, 'saturated': None, 'beam': None, 'kind': 'ref',
            'title': 'S# %d point %d · Qz %.4f' % (f.scan, f.index, f.qz), 'units': 'counts / Monc (as Ref Patch sums)',
            'tip': 'This frame: %s; slit %s, BG offset %g°.' % (where, use, float(st['bg_offset'])),
            'cmap': None}


class JoinPanel(QWidget):
    """One join (module docstring): what ``JoinDialog`` shows, without its buttons, so that Reflectivity › Patching can
    show it in the page (#882). ``changed()``: whether a point is unticked or another factor is chosen."""

    edited = pyqtSignal()                 # a tick or the factor choice changed

    def __init__(self, parent, atlas, j, model=None):
        super().__init__(parent)
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
        from matplotlib.figure import Figure
        self.atlas, self.j, self.model = atlas, atlas.joins[j], model
        J = self.j
        self.setObjectName('reflJoinPanel')
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        head = QLabel(self._summary())
        head.setObjectName('reflJoinSummaryLabel')
        head.setWordWrap(True)
        head.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(head)
        split = QSplitter(Qt.Horizontal)
        v.addWidget(split, 1)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lab = QLabel('<b>The overlap\'s points</b> (untick to leave a point out of the patch)')
        lv.addWidget(lab)
        self.table = QTableWidget(0, 7)
        self.table.setObjectName('reflJoinPointsTable')
        self.table.setHorizontalHeaderLabels(['in', 'scan', 'Qz', 'R', 'σ', 'residual (σ)', 'in the fit'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setMinimumWidth(380)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setToolTip('The points of both scans in and near the overlap, as the join saw them (after '
                              'earlier drops). "in": untick to drop the point from the patch (Apply). "residual": '
                              '(R − the joint fit) / σ, scan b on scan a\'s scale. "in the fit": the points the joint '
                              'fit used, the overlap and the points either side the guard chose')
        lv.addWidget(self.table, 1)
        self.rows = self._fill()
        either = QLabel('Points either side: <b>%s</b> (the guard\'s choice; shown, not edited)' % (
            '—' if J.n_ext is None else J.n_ext))
        either.setObjectName('reflJoinEitherSideLabel')
        either.setToolTip('The joint fit uses the overlap and up to 2 points either side; the guard shrinks the '
                          'window (2, 1, 0) when no order fits. Display only for now (the owner, 2026-12-04)')
        lv.addWidget(either)
        lv.addWidget(self._factor_box())
        split.addWidget(left)
        self.fig = Figure(figsize=(5, 5), layout='constrained')
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setObjectName('reflJoinCloseupCanvas')
        self.canvas.setToolTip('The two scans at the overlap: scan a, scan b as measured (open) and × the factor '
                               '(filled), the joint fit\'s curve; the residuals in σ below')
        self.canvas.setMinimumWidth(420)
        split.addWidget(self.canvas)
        split.setChildrenCollapsible(False)
        split.setSizes([520, 460])
        self.draw()
        for box in self.checks:
            box.toggled.connect(lambda *_a: self.edited.emit())
        self.factorGroup.buttonClicked.connect(lambda *_a: self.edited.emit())

    def changed(self):
        """Whether a point is unticked or a factor other than the reduction's is chosen."""
        return bool(self.dropped()) or self.factor_choice() is not None


    def _summary(self):
        J = self.j
        bits = [J.summary()]
        if J.check is not None and J.check.truth:
            bits.append('the %s: step %+.1f %% (z %+.1f)' % (J.check.truth, 100 * J.check.step, J.check.z))
        return '<br>'.join(bits)

    def _factor(self):
        """b's factor onto a: the fitted one, else the one used."""
        f = self.j.fitted or self.j.factor
        return f[0] if f else 1.0

    def _fill(self):
        J = self.j
        a, b = J.a, J.b
        pad = 3 * float(np.median(np.diff(np.unique(np.concatenate([a[:, 0], b[:, 0]]))))) if len(a) > 1 else 0.0
        rows = []
        for side, d in (('a', a), ('b', b)):
            for k in range(len(d)):
                if J.q_lo - pad <= d[k, 0] <= J.q_hi + pad:
                    rows.append((side, k))
        rows.sort(key=lambda t: (a if t[0] == 'a' else b)[t[1], 0])
        f = self._factor()
        fit = (lambda q: np.interp(q, J.fit_q, J.fit_r)) if J.fit_q is not None else None
        used = {('a', int(i)) for i in (J.ia if J.ia is not None else [])} | \
               {('b', int(i)) for i in (J.ib if J.ib is not None else [])}
        self.table.setRowCount(len(rows))
        self.checks = []
        for r, (side, k) in enumerate(rows):
            d = a if side == 'a' else b
            scale = 1.0 if side == 'a' else f
            q, y, s = d[k, 0], d[k, 1] * scale, d[k, 2] * scale
            res = ''
            if fit is not None and J.fit_q[0] - 1e-12 <= q <= J.fit_q[-1] + 1e-12 and s > 0:
                res = '%+.2f' % ((y - fit(q)) / s)
            box = QCheckBox()
            box.setChecked(True)
            box.setToolTip(row_effect(J, side, k))       # what leaving it out does (the owner, 2026-12-23)
            self.table.setCellWidget(r, 0, box)
            self.checks.append(box)
            cells = ['S# %s' % (J.scan_a if side == 'a' else J.scan_b) + ('' if side == 'b' else ' (so far)'),
                     '%.5f' % q, '%.4g' % d[k, 1], '%.2g' % d[k, 2], res, '✓' if (side, k) in used else '']
            for c, text in enumerate(cells, start=1):
                it = QTableWidgetItem(text)
                it.setForeground(Qt.black)
                self.table.setItem(r, c, it)
            box.toggled.connect(self.draw)
        return rows

    def _factor_box(self):
        J = self.j
        box = QFrame()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 4, 0, 0)
        v.addWidget(QLabel('<b>The factor</b> (multiplies scan b)'))
        self.factorGroup = QButtonGroup(self)
        self.choices = {}
        prev = self.atlas.joins[J.join - 1].factor[0] if J.join > 0 and self.atlas.joins[J.join - 1].factor else 1.0
        known = None
        if J.check is not None and J.check.known is not None:
            k = prev * math.exp(J.check.known)
            known = (k, k * (J.check.known_err or 0.0))
        options = [('default', 'As reduced: %s' % self._fmt(J.factor, J.source), True),
                   ('fit', 'The joint fit alone: %s' % self._fmt(J.fitted, 'fit'), J.fitted is not None),
                   ('known', 'The foils\' ratio: %s' % (self._fmt(known, J.check.truth) if known else 'not known '
                                                        '(no calibrated foils at this energy, or no absorber change)'),
                    known is not None)]
        self.known = known
        for key, text, enabled in options:
            rb = QRadioButton(text)
            rb.setObjectName('reflJoinFactor_%s' % key)
            rb.setEnabled(enabled)
            rb.setToolTip({'default': 'Keep the factor the reduction chose (the joint fit, with the foil prior '
                                      'where it applies)',
                           'fit': 'Use the joint fit\'s factor alone, without the foil prior',
                           'known': 'Use the calibrated foils\' ratio (× the previous join\'s level), as Ref Patch\'s '
                                    'known ratio'}[key])
            self.factorGroup.addButton(rb)
            self.choices[key] = rb
            v.addWidget(rb)
        self.choices['default'].setChecked(True)
        return box

    @staticmethod
    def _fmt(f, how):
        if not f:
            return '—'
        return '%.6g ± %.2f %% (%s)' % (f[0], 100 * f[1] / f[0] if f[0] else float('nan'), how)

    def dropped(self):
        """The rows unticked, as a drops action: indices ≥ 0 into scan b, negative into the curve so far (from
        its end), as Ref Patch's Drop."""
        out = []
        for box, (side, k) in zip(self.checks, self.rows):
            if not box.isChecked():
                out.append(k if side == 'b' else k - len(self.j.a))
        return out

    def factor_choice(self):
        if self.choices['fit'].isChecked() and self.j.fitted:
            return tuple(float(x) for x in self.j.fitted)
        if self.choices['known'].isChecked() and self.known:
            return tuple(float(x) for x in self.known)
        return None

    def _current_drops(self):
        st = getattr(self.model, 'settings', None) or {}
        return ((st.get('drops') or {}).get(self.j.join))

    def draw(self, *_a):
        J = self.j
        fig = self.fig
        fig.clf()
        ax, axr = fig.subplots(2, 1, sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
        f = self._factor()
        out = {(side, k) for box, (side, k) in zip(self.checks, self.rows) if not box.isChecked()}
        ca, cb = P.SCAN_COLOURS[0], P.SCAN_COLOURS[1]
        if self.atlas.order:
            ca = P.SCAN_COLOURS[self.atlas.order.index(J.scan_a) % 8] if J.scan_a in self.atlas.order else ca
            cb = P.SCAN_COLOURS[self.atlas.order.index(J.scan_b) % 8] if J.scan_b in self.atlas.order else cb
        lo = J.q_lo - 4 * (J.q_hi - J.q_lo + 1e-3)
        hi = J.q_hi + 4 * (J.q_hi - J.q_lo + 1e-3)
        for side, d, c, scale in (('a', J.a, ca, 1.0), ('b', J.b, cb, f)):
            m = (d[:, 0] >= lo) & (d[:, 0] <= hi)
            idx = np.nonzero(m)[0]
            keep = np.array([(side, int(k)) not in out for k in idx], bool)
            V.points(ax, d[idx[keep], 0], d[idx[keep], 1] * scale, d[idx[keep], 2] * scale, colour_=c, log=True,
                     label='S# %s%s' % (J.scan_a if side == 'a' else J.scan_b, '' if side == 'a' else ' × %.4g' % f))
            if np.any(~keep):
                ax.plot(d[idx[~keep], 0], d[idx[~keep], 1] * scale, 'x', color='#d62728', ms=6, label='left out')
            if side == 'b':
                ax.plot(d[idx, 0], d[idx, 1], 'o', mfc='none', mec=c, ms=V.MARKER_MS, mew=V.MARKER_MEW, alpha=0.6,
                        label='S# %s as measured' % J.scan_b)
            if J.fit_q is not None:
                inside = idx[(d[idx, 0] >= J.fit_q[0] - 1e-12) & (d[idx, 0] <= J.fit_q[-1] + 1e-12)]
                fitv = np.interp(d[inside, 0], J.fit_q, J.fit_r)
                with np.errstate(invalid='ignore', divide='ignore'):
                    V.points(axr, d[inside, 0], (d[inside, 1] * scale - fitv) / (d[inside, 2] * scale), colour_=c)
        if J.fit_q is not None:
            V.fit_line(ax, J.fit_q, J.fit_r, colour_='#111111', ls='-', label='joint fit (order %s, %s either side)' % (
                J.order, J.n_ext))
        ax.axvspan(J.q_lo, J.q_hi, color='#b0b0b0', alpha=0.2, lw=0)
        ax.set_yscale('log')
        ax.set_ylabel('R (scan a\'s scale)')
        for t in V.legend(ax).get_texts():      # its old size (7 pt): legends keep the size they had (owner, 2026-12-09)
            t.set_fontsize(7)
        V.ref_line(axr, y=0, colour_=MUTED, ls='-')
        axr.set_ylabel('residual (σ)')
        axr.set_xlabel('Qz (1/Å)')
        ax.set_xlim(lo, hi)
        self.canvas.draw_idle()


class JoinDialog(QDialog):
    """One join in a dialog (module docstring): a ``JoinPanel`` with Restore, Apply and Cancel. ``applied`` carries
    (join, the points to drop as a drops action or None, the factor (value, error) to use or None for the default,
    restore: clear this join's drops first)."""
    applied = pyqtSignal(int, object, object, bool)

    def __init__(self, parent, atlas, j, model=None):
        super().__init__(parent)
        self.panel = JoinPanel(self, atlas, j, model)
        for k in ('atlas', 'j', 'model', 'table', 'rows', 'checks', 'choices', 'known', 'fig', 'canvas',
                  'factorGroup'):
            setattr(self, k, getattr(self.panel, k))
        J = self.j
        self.setObjectName('reflJoinDialog')
        self.setWindowTitle('Join %d: S# %s → %s' % (J.join + 1, J.scan_a, J.scan_b))
        self.resize(980, 640)
        v = QVBoxLayout(self)
        v.addWidget(self.panel, 1)
        bb = QDialogButtonBox()
        self.restoreButton = bb.addButton('Restore this join\'s drops', QDialogButtonBox.ResetRole)
        self.restoreButton.setObjectName('reflJoinRestorePushButton')
        self.restoreButton.setToolTip('Reduce again without the drops made at this join (the points come back)')
        self.restoreButton.setEnabled(bool(self.panel._current_drops()))
        self.applyButton = bb.addButton('Apply', QDialogButtonBox.AcceptRole)
        self.applyButton.setObjectName('reflJoinApplyPushButton')
        self.applyButton.setToolTip('Reduce again with the points unticked left out and the factor chosen; the atlas '
                                    'redraws. The choice is kept in the reduction\'s recipe (drops, factors)')
        cancel = bb.addButton(QDialogButtonBox.Cancel)
        cancel.setToolTip('Close without changing anything')
        self.applyButton.clicked.connect(self.apply)
        self.restoreButton.clicked.connect(self.restore)
        cancel.clicked.connect(self.reject)
        v.addWidget(bb)

    def dropped(self):
        return self.panel.dropped()

    def factor_choice(self):
        return self.panel.factor_choice()

    def draw(self, *_a):
        self.panel.draw()

    def apply(self):
        drops = self.dropped()
        self.applied.emit(self.j.join, drops or None, self.factor_choice(), False)
        self.accept()

    def restore(self):
        self.applied.emit(self.j.join, None, None, True)
        self.accept()
