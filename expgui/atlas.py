"""The reflectivity atlas in the experiment layout (#449; design:
docs/superpowers/specs/2026-12-04-reflectivity-atlas-design.md): Reflectivity › Reduce & fit.

- ``AtlasWidget``: the atlas (``atlasplot.draw`` of the model's ``lss_core.atlas.Atlas``) with its controls (preset,
  R or R/R_F, the error display, the layers), and the ROI close-up beside it (``roipanel.RoiPanel``, the Pilatus
  tab's panel), always on show: a series arrives with its first point's frame there (the owner, 2026-12-25, m882rf:
  "always show point details (show first point by default)"), a click on a point shows that one's, as Ref Patch
  sums it, with the point's numbers and error parts. A click on a join's band opens Reflectivity › Patching at that
  join (``joinRequested``).
- The helpers of Reflectivity › Patching's join on show (#882; the owner, 2026-12-23: "Replace" the join dialog):
  ``join_rows`` (the overlap's points of both scans with their residuals and whether the joint fit used them, the
  joint fit's points either side shown, not edited: the owner, 2026-12-04), ``scale_options`` (the scale on scan b
  as reduced, the joint fit alone, the foils' ratio), ``drops_of`` and ``draw_join`` (the close-up of the two scans
  with the fit and the residuals). Patching's Apply reduces again with the drops and the scale (the model's
  ``drops`` and ``factors``, as the reader's Ref Patch keeps them).
"""
import math

import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAction, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QMenu, QScrollArea,
                             QSizePolicy, QSplitter, QToolButton, QVBoxLayout, QWidget)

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
    # the joins' Qz are raw; the atlas's are with the Qoff in use (lss_core.atlas), which may differ before and after
    qb, rb = np.asarray(before.qz, float) - float(getattr(before, 'qoff', 0.0) or 0.0), np.asarray(before.r, float)
    qa, ra = np.asarray(after.qz, float) - float(getattr(after, 'qoff', 0.0) or 0.0), np.asarray(after.r, float)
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
SIDE_MIN = 430                           # the point's frame side's least width, px: its image some 400 px wide
LEFT_PX = 72                             # the atlas's left margin, px: the main plot's R or R/R_F and its ticks
DEFAULT_VIEW = 'comparison'              # the View box's preset on opening (a key of atlasplot.PRESETS)
# the point's frame with no point on show: reducing or before any result; after a failed reduction; no points
NO_POINT = 'The first point\'s frame shows here once the series is reduced.'
NO_FRAME_FAILED = 'No frame: the series was not reduced.'
NO_FRAME_EMPTY = 'No frame: the series has no points.'
ATLAS_TIP = ('The reflectivity atlas: everything that goes into the curve; click a point for its frame; in Detail, a '
             'join opens it on Patching.')
LAYERS = (('joins', 'Joins', 'The overlaps as bands coloured by their worst flag; click one for its dialog'),
          ('fits', 'Fits on ROI counts', 'The joint fit\'s curve at each join, and the edge\'s fits in the inset'),
          ('inset', 'Edge inset', 'The points near Qc with the edge fit, Qc, the Qoff proposals and σ_Q'),
          ('background_curve', 'Background curve', 'The background level (B̄ = (B1 + B2)/2) on the curve\'s scale'))


class AtlasWidget(QWidget):
    """The atlas and the close-up beside it (module docstring). ``set_atlas`` draws a new atlas; ``joinRequested``
    carries the join clicked, which Reflectivity › Patching opens."""
    joinRequested = pyqtSignal(int)

    def __init__(self, parent=None, model=None):
        super().__init__(parent)
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT
        from matplotlib.figure import Figure
        self.model = model
        self.atlas = None
        self.picks = P.Picks()
        # the View box opens on Comparison (the owner, 2026-12-25, m882rf: "make the 'compare' (simple plot) the
        # default"); Detail is one choice away
        self.style = P.PRESETS[DEFAULT_VIEW]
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
        row = self._controls()
        lv.addLayout(row)
        import flowrow                    # the row wraps on a narrow page, so the Data dock can be wide (owner, 12-23)
        flowrow.wrap_row(row, 'reflAtlasControlsRow')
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
        # the point's frame readable beside the atlas (main man, #911): a third of the width, never under SIDE_MIN
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        split.setSizes([2000, 1000])
        self.canvas.mpl_connect('pick_event', self.picked)
        self.canvas.mpl_connect('resize_event', lambda _e: self.hold_left())
        self.draw()

    # ---- the controls
    def _controls(self):
        row = QHBoxLayout()
        self.presetCombo = QComboBox()
        self.presetCombo.setObjectName('reflAtlasPresetComboBox')
        self.presetCombo.addItem('Detail (atlas)', 'detail')
        self.presetCombo.addItem('Comparison (clutter off)', 'comparison')
        self.presetCombo.setCurrentIndex(self.presetCombo.findData(DEFAULT_VIEW))
        addendumtip.tip(self.presetCombo, 'Two sets of defaults: Detail shows every layer, Comparison (the default) '
                                          'turns the clutter off.', 'exp.ref.atlas-view')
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
        side.setObjectName('reflAtlasRoiSide')
        side.setFrameShape(QFrame.StyledPanel)
        side.setMinimumWidth(SIDE_MIN)
        v = QVBoxLayout(side)
        v.setContentsMargins(4, 4, 4, 4)
        t = QLabel('<b>The point\'s frame</b>')
        addendumtip.tip(t, 'The ROI close-up of the point on show: its frame, the boxes Ref Patch sums, the profiles '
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
        self.roiImage.fit_bar_axis()                # the colour bar's tick labels whole at the side's right edge
        # the frame's title over the image as a label of its own: on the plot it set the panel's least width wider
        # than the side, and the colour bar's labels were cut at the right edge
        self.roiTitle = QLabel('')
        self.roiTitle.setObjectName('reflAtlasRoiTitleLabel')
        self.roiTitle.setWordWrap(True)
        self.roiTitle.setAlignment(Qt.AlignHCenter)
        self.roiTitle.setStyleSheet('color: %s;' % MUTED)
        self.roiTitle.setToolTip('The frame on show: its scan, point and Qz')
        v.addWidget(self.roiTitle)
        v.addWidget(self.roiImage, 3)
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
        # the sums, the checks and the point's numbers in one scroll area: word-wrapped, none cut (main man, #911)
        self.roiNumbers, self.roiCues, self.roiCursor = QLabel(''), QLabel(''), QLabel('')
        self.pointLabel = QLabel(NO_POINT)
        self.pointLabel.setObjectName('reflAtlasPointLabel')
        self.pointLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.pointLabel.setToolTip('The point on show (the first, or the one clicked): its scan and frame, Qz, R and '
                                   'its error, its boxes\' sums and the error\'s parts')
        texts = QWidget()
        tv = QVBoxLayout(texts)
        tv.setContentsMargins(0, 0, 0, 0)
        for w in (self.roiNumbers, self.roiCues, self.pointLabel):
            w.setWordWrap(True)
            w.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            tv.addWidget(w)
        tv.addStretch(1)
        self.roiTexts = QScrollArea()
        self.roiTexts.setObjectName('reflAtlasRoiTextsScrollArea')
        self.roiTexts.setWidgetResizable(True)
        self.roiTexts.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.roiTexts.setFrameShape(QFrame.NoFrame)
        self.roiTexts.setWidget(texts)
        self.roiTexts.setMinimumHeight(90)
        v.addWidget(self.roiTexts, 2)
        # one title line on the image and no bar label (the units are said in the point's numbers): the second line
        # ran over the image
        self.roi = RoiPanel(self.roiImage, self.roiCanvas, self.roiNumbers, self.roiCues, self.roiCursor, self.roiLog,
                            wide=False, units_on_panel=False, title_label=self.roiTitle)
        self.roi.numbers_key, self.roi.cues_key = 'exp.ref.roi-sums', 'exp.ref.roi-checks'
        self.roi.clear(NO_POINT)
        self.roiLog.stateChanged.connect(lambda *_: self.roi.view is not None and self.roi.show(self.roi.view))
        self.selected = None             # the point on show (an index of the atlas on show)
        self.keptPoint = None            # that point itself (``point_of``), kept through a message
        self.shownSeries = None          # what that point is of (``series_key``)
        return side

    # ---- drawing and picking
    def series_key(self):
        """Which series the atlas on show is of: the model's SPEC file and scans (None without a model). A new
        reduction of the same key (a setting changed, Patching's Apply) is the same series."""
        m = self.model
        if m is None:
            return None
        return (getattr(m, 'spec', None), tuple(getattr(m, 'scans', ()) or ()))

    def point_of(self, i):
        """Point ``i`` of the atlas on show as itself, not its index: (its first (scan, frame), its scan, its raw Qz,
        before the Qoff in use, which a new reduction may change)."""
        a = self.atlas
        return (tuple(a.frames[i][0]) if a.frames[i] else None, int(a.scan[i]),
                float(a.qz[i] - (getattr(a, 'qoff', 0.0) or 0.0)))

    @staticmethod
    def find_point(atlas, kept):
        """The index of the point ``kept`` (``point_of``) in ``atlas``: the point of the same (scan, frame), or
        failing that the nearest Qz of the same scan; None when that scan is gone."""
        frame, scan, qz = kept
        if frame is not None:
            for want in (lambda fr: tuple(fr[0]) == frame, lambda fr: frame in [tuple(f) for f in fr]):
                k = next((k for k, fr in enumerate(atlas.frames) if fr and want(fr)), None)
                if k is not None:
                    return k
        same = np.nonzero(np.asarray(atlas.scan) == scan)[0]
        if not len(same):
            return None
        raw = np.asarray(atlas.qz, float) - float(getattr(atlas, 'qoff', 0.0) or 0.0)
        return int(same[np.argmin(np.abs(raw[same] - qz))])

    def set_atlas(self, atlas):
        """Draw ``atlas`` and show a point's frame beside it: the first point of a series new here (the owner,
        2026-12-25, m882rf); when the same series was reduced again, the point on show before, found by its scan and
        frame (or the nearest Qz of its scan, ``find_point``) and shown from the new atlas, else the first. A display
        only: nothing is reduced, saved or marked changed."""
        key = self.series_key()
        same = key is not None and key == self.shownSeries
        kept = self.keptPoint if same else None
        self.atlas = atlas
        self.shownSeries = key
        self.draw()
        if atlas is None:
            return
        self.selected = None
        if not len(atlas.qz):                          # nothing to show: the side clears, as on a message
            self.keptPoint = None
            self._clear_side(NO_FRAME_EMPTY)
            return
        k = self.find_point(atlas, kept) if kept is not None else None
        self.show_point(k if k is not None else 0)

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
            self.hold_left()
        self.canvas.draw_idle()

    def hold_left(self):
        """The atlas's left margin at ``LEFT_PX`` whatever the width (m882rf); the picks are artists, so a click
        finds its point after the move."""
        if self.atlas is not None:
            P.hold_left(self.fig, LEFT_PX)

    def show_message(self, text, side=NO_POINT):
        """No atlas, ``text`` in its place; the point's frame clears and says ``side`` (the point on show is
        remembered, so that the same series reduced again shows it again)."""
        self.message = text
        self.atlas = None
        self.draw()
        self._clear_side(side)

    def _clear_side(self, text):
        self.pointLabel.setText(text)
        self.roi.clear(text)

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
        self.keptPoint = self.point_of(i)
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
            if view.get('units'):                      # off the image's title (one line there): said here
                self.pointLabel.setText('%s<br>the frame in %s' % (self.pointLabel.text(), view['units']))

    def open_join(self, j):
        """A click on join ``j``'s band: Reflectivity › Patching opens at that join (``joinRequested``)."""
        a = self.atlas
        if a is not None and 0 <= j < len(a.joins):
            self.joinRequested.emit(j)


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
    """The close-up's view (``RoiPanel.show``) of frame ``point`` of ``scan`` with the boxes where Ref Patch sums them
    with the model's settings (``reflectivity.frame_row``; on the Pilatus 1M the spot the result found), or a sentence
    why not. The frame and its sums are in counts per Monc with the absorbers in, whatever the two badges say
    (``divide.PER_MONC``; #961: its units read "as Ref Patch sums", which the rows are not under the default)."""
    from lss_core import display, reflectivity as refl
    from TwoDDetector import TwoDDetector
    from expgui.refl import parse_slit
    f = next((g for g in model.frames() if g.scan == scan and g.index == point), None)
    if f is None:
        return 'S# %d point %d has no frame on disk' % (scan, point)
    st = model.settings
    from expgui import divide as _divide
    p = _divide.pre(st.get('divide'))            # #933: the frame read as the reduction reads it (the Pilatus tab)
    det = TwoDDetector('Pilatus')
    det.exact_flat_field = p.exact_flat_field
    det.openFile(f.path, bad_pix=p.bad_pixel_iterations, bad_fac=p.bad_pixel_factor)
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
            'title': 'S# %d point %d · Qz %.4f' % (f.scan, f.index, f.qz), 'units': _divide.PER_MONC,
            'tip': 'This frame: %s; slit %s, BG offset %g°.' % (where, use, float(st['bg_offset'])),
            'cmap': None}


def join_notes(J):
    """What only Patching's heading said of join ``J`` before the owner removed it (2026-12-23: "remove redundant
    titling of which join it is, you can let the annotation on graph carry the purpose"), as lines for the close-up's
    box: the scale on scan b with where it came from, the joint fit's order, window and χ² p, a possible damage, the
    flags (slit blades moved, Monc/Monp jump, a slope change), the foils' step."""
    lines = []
    f = J.factor or J.fitted
    if f is not None:
        lines.append('scale on S# %s: %s' % (J.scan_b, fmt_scale(f, J.source)))
    if J.order is not None:
        lines.append('joint fit order %d, %d either side, χ² p %.2f' % (J.order, J.n_ext, J.p))
    if J.damage:
        lines.append('inspect: possible damage (%s)' % '; '.join(J.damage_why))
    if J.flags:
        lines.append('; '.join(J.flags))
    if J.check is not None and J.check.truth:
        lines.append('the %s: step %+.1f %% (z %+.1f)' % (J.check.truth, 100 * J.check.step, J.check.z))
    return lines


def join_scale(J):
    """The scale on scan b (all joins up to this one): the fitted one, else the one used."""
    f = J.fitted or J.factor
    return f[0] if f else 1.0


def join_rows(J):
    """The rows of join ``J``'s overlap list: (side, k, Qz, R, σ, residual text, in the fit) for the points of both
    scans in and near the overlap, sorted by Qz. Side 'a' is the curve so far, 'b' the new scan; R and σ of 'b' are
    as measured; the residual is (R − the joint fit) / σ on scan a's scale."""
    a, b = J.a, J.b
    pad = 3 * float(np.median(np.diff(np.unique(np.concatenate([a[:, 0], b[:, 0]]))))) if len(a) > 1 else 0.0
    rows = []
    for side, d in (('a', a), ('b', b)):
        for k in range(len(d)):
            if J.q_lo - pad <= d[k, 0] <= J.q_hi + pad:
                rows.append((side, k))
    rows.sort(key=lambda t: (a if t[0] == 'a' else b)[t[1], 0])
    f = join_scale(J)
    fit = (lambda q: np.interp(q, J.fit_q, J.fit_r)) if J.fit_q is not None else None
    used = {('a', int(i)) for i in (J.ia if J.ia is not None else [])} | \
           {('b', int(i)) for i in (J.ib if J.ib is not None else [])}
    out = []
    for side, k in rows:
        d = a if side == 'a' else b
        scale = 1.0 if side == 'a' else f
        q, y, s = d[k, 0], d[k, 1] * scale, d[k, 2] * scale
        res = ''
        if fit is not None and J.fit_q[0] - 1e-12 <= q <= J.fit_q[-1] + 1e-12 and s > 0:
            res = '%+.2f' % ((y - fit(q)) / s)
        out.append((side, k, q, d[k, 1], d[k, 2], res, (side, k) in used))
    return out


def scale_options(atlas, J):
    """The choices of the scale on scan b at join ``J``: [(key, text, enabled)] for 'default' (as reduced), 'fit' (the
    joint fit alone) and 'known' (the foils' ratio × the previous join's scale), and the known scale (value, error)
    or None."""
    prev = atlas.joins[J.join - 1].factor[0] if J.join > 0 and atlas.joins[J.join - 1].factor else 1.0
    known = None
    if J.check is not None and J.check.known is not None:
        k = prev * math.exp(J.check.known)
        known = (k, k * (J.check.known_err or 0.0))
    return [('default', 'As reduced: %s' % fmt_scale(J.factor, J.source), True),
            ('fit', 'The joint fit alone: %s' % fmt_scale(J.fitted, 'fit'), J.fitted is not None),
            ('known', 'The foils\' ratio: %s' % (fmt_scale(known, J.check.truth) if known else
                                                 'not known (no calibrated foils at this energy, or no absorber '
                                                 'change)'), known is not None)], known


SCALE_TIPS = {'default': 'Keep the scale the reduction chose (the joint fit, with the foil prior where it applies)',
              'fit': 'Use the joint fit\'s scale alone, without the foil prior',
              'known': 'Use the calibrated foils\' ratio (× the previous join\'s scale), as Ref Patch\'s known ratio'}


def fmt_scale(f, how):
    if not f:
        return '—'
    return '%.6g ± %.2f %% (%s)' % (f[0], 100 * f[1] / f[0] if f[0] else float('nan'), how)


def drops_of(J, rows, out):
    """The rows of ``rows`` (join_rows) whose (side, k) is in ``out``, as a drops action: indices ≥ 0 into scan b,
    negative into the curve so far (from its end), as Ref Patch's Drop."""
    return [k if side == 'b' else k - len(J.a) for side, k, *_r in rows if (side, k) in out]


GHOST_LABEL = 'left out (click to put back)'
GONE_LABEL = 'left out at Apply (Restore brings it back)'
GHOST_ALPHA = 0.45                         # a left-out point's ghost: hollow, larger, this faded


def scan_scale(atlas, n):
    """The scale scan ``n`` is multiplied by to sit on the curve so far: 1 for the first, else the scale on it at the
    join where it came in."""
    order = list(atlas.order or [])
    if n not in order or order.index(n) == 0 or order.index(n) > len(atlas.joins):
        return 1.0
    return join_scale(atlas.joins[order.index(n) - 1])


def applied_out(result, atlas, J):
    """The points the applied drops at join ``J`` took out, which are no longer in ``J.a`` / ``J.b``: [(side, scan,
    point, Qz, R, σ)] with R and σ on scan a's scale (scan b × its scale, as the close-up draws it), by Qz."""
    drops = {int(k): v for k, v in ((getattr(result, 'settings', None) or {}).get('drops') or {}).items()}
    if result is None or not drops.get(J.join) or not result.points:
        return []
    from lss_core import reflectivity as refl
    order = [int(n) for n in result.order]
    try:
        now = refl.drop_points(result.per_scan, order, result.points,
                               {k: v for k, v in drops.items() if k <= J.join})[0]
        before = set(refl.drop_points(result.per_scan, order, result.points,
                                      {k: v for k, v in drops.items() if k < J.join})[0])
    except Exception:                                              # noqa: BLE001 (then none are listed)
        return []
    out = []
    for n, p in now:
        if (n, p) in before:
            continue
        d = np.atleast_2d(np.asarray(result.per_scan[n], float))
        pts = list(result.points.get(n, range(len(d))))
        if p not in pts:
            continue
        i = pts.index(p)
        f = scan_scale(atlas, n)
        out.append(('b' if n == J.scan_b else 'a', n, p, float(d[i, 0]), float(d[i, 1]) * f, float(d[i, 2]) * f))
    return sorted(out, key=lambda g: g[3])


BAND_ON_SHOW = '#2f6fdf'                   # the join on show's band on the patched curve, its edges and its label
BAND_ACCEPTED = '#1b9e77'                  # an accepted join's band and chip
BAND_OTHER = '#8c8c8c'                     # a join not yet accepted


def band_of(atlas_joins, x):
    """The join whose band (its overlap, widened by a third of its width either side) holds Qz ``x``, the nearest
    band's middle winning; None outside every band."""
    best = None
    for k, J in enumerate(atlas_joins):
        w = max(J.q_hi - J.q_lo, 1e-4)
        if J.q_lo - w / 3 <= x <= J.q_hi + w / 3:
            d = abs(x - (J.q_lo + J.q_hi) / 2)
            if best is None or d < best[0]:
                best = (d, k)
    return None if best is None else best[1]


def draw_patched(fig, atlas, ref, index, accepted=(), labels=None):
    """The patched curve on ``fig`` with its joins worked into it (the owner, 2026-12-23: "I like the highlighting
    scheme for which join it is on the overall plot let's just amp it up, and make it more graphically integrated"):

    - every join's overlap banded: the join on show strong blue with its edges drawn and a label on the curve
      (``labels[index]``: its scans, the scale on scan b, its own factor); an accepted join green; the others grey;
    - a numbered chip over each band (✓ once accepted), which a click selects as the band does (``band_of``);
    - each scan's stretch in the colour the close-up gives it, named on the curve (the owner, 2026-12-23, m882t a2
      over a1, the curve in one colour); without an atlas that matches the curve, the curve in one colour.

    ``ref``: the curve's (N, ≥3) Qz, R, σ; ``atlas``: its atlas (joins, and each point's first scan). Returns the
    axes."""
    fig.clf()
    ax = fig.add_subplot(111)
    d = np.asarray(ref, float)
    q, r, s = d[:, 0], d[:, 1], d[:, 2]
    joins = list(atlas.joins) if atlas is not None else []
    order = list(atlas.order or []) if atlas is not None else []
    per_scan = atlas is not None and len(atlas.qz) == len(q) and order
    if per_scan:
        first = np.asarray(atlas.scan)
        for i, n in enumerate(order):
            m = first == n
            if not m.any():
                continue
            c = P.SCAN_COLOURS[i % 8]
            V.points(ax, q[m], r[m], s[m], colour_=c, log=True, label='S# %s' % n)
            k = np.nonzero(m)[0]
            mid = k[len(k) // 2]
            ax.annotate('S# %s' % n, (q[mid], r[mid]), xytext=(8, 6), textcoords='offset points', ha='left',
                        va='bottom', fontsize=9, color=c, fontweight='bold')
        other = ~np.isin(first, order)
        if other.any():
            V.points(ax, q[other], r[other], s[other], colour_=MUTED, log=True, label='no scan matched')
    else:
        V.points(ax, q, r, s, colour_=P.SCAN_COLOURS[0], log=True, label='R (patched)')
    ax.set_yscale('log')
    good = r > 0
    if good.any():
        ax.set_ylim(r[good].min() / 3, r[good].max() * 3)
    span = (q.max() - q.min()) if len(q) else 1.0
    for k, J in enumerate(joins):
        on, acc = k == index, k in accepted
        c = BAND_ON_SHOW if on else (BAND_ACCEPTED if acc else BAND_OTHER)
        ax.axvspan(J.q_lo, J.q_hi, color=c, alpha=0.32 if on else (0.2 if acc else 0.1), lw=0, zorder=0)
        mid = (J.q_lo + J.q_hi) / 2
        if on:
            for x in (J.q_lo, J.q_hi):
                ax.axvline(x, color=c, lw=1.3, zorder=1)
        ax.annotate(('✓ %d' if acc and not on else '%d') % (k + 1), (mid, 1.0), xycoords=('data', 'axes fraction'),
                    xytext=(0, 3), textcoords='offset points', ha='center', va='bottom', fontsize=9,
                    fontweight='bold', color='white' if (on or acc) else '#333333', annotation_clip=False,
                    bbox=dict(boxstyle='round,pad=0.25', fc=c if (on or acc) else 'white', ec=c, lw=1.2))
        if on and labels and k < len(labels) and len(q):
            y = float(np.exp(np.interp(mid, q, np.log(np.where(r > 0, r, np.nan))))) if good.any() else 1.0
            right = (mid - q.min()) > 0.6 * span
            ax.annotate(labels[k], (mid, y), xytext=(-70 if right else 70, 45), textcoords='offset points',
                        ha='right' if right else 'left', va='bottom', fontsize=9, color='#14306b',
                        bbox=dict(boxstyle='round,pad=0.4', fc='white', ec=c, lw=1.4),
                        arrowprops=dict(arrowstyle='->', color=c, lw=1.4), zorder=5)
    ax.set_xlabel('Qz (1/Å)')
    ax.set_ylabel('R (patched)')
    if per_scan:
        for t in V.legend(ax, loc='upper right').get_texts():
            t.set_fontsize(8)
    return ax


def draw_join(fig, atlas, J, out=(), gone=(), info=()):
    """Join ``J``'s close-up on ``fig``: scan a, scan b as measured (open) and × its scale (filled), the points left
    out (``out``: (side, k)) as ghosts in their place (faded, hollow: the owner, 2026-12-23, "ghost points for those
    excluded"), and the points an applied drop took out (``gone``: applied_out's rows) as ghosts too; the joint fit,
    the overlap shaded; ``info`` (lines: the overlap, the join's factor, the scale on scan b, the fit, what is left
    out) in a box at the upper right, the legend upper left; the residuals in σ below."""
    fig.clf()
    ax, axr = fig.subplots(2, 1, sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
    f = join_scale(J)
    out = set(out)
    ca, cb = P.SCAN_COLOURS[0], P.SCAN_COLOURS[1]
    if atlas.order:
        ca = P.SCAN_COLOURS[atlas.order.index(J.scan_a) % 8] if J.scan_a in atlas.order else ca
        cb = P.SCAN_COLOURS[atlas.order.index(J.scan_b) % 8] if J.scan_b in atlas.order else cb
    lo = J.q_lo - 4 * (J.q_hi - J.q_lo + 1e-3)
    hi = J.q_hi + 4 * (J.q_hi - J.q_lo + 1e-3)
    ghosted = False                       # the ghosts' legend entry, once
    for side, d, c, scale in (('a', J.a, ca, 1.0), ('b', J.b, cb, f)):
        m = (d[:, 0] >= lo) & (d[:, 0] <= hi)
        idx = np.nonzero(m)[0]
        keep = np.array([(side, int(k)) not in out for k in idx], bool)
        V.points(ax, d[idx[keep], 0], d[idx[keep], 1] * scale, d[idx[keep], 2] * scale, colour_=c, log=True,
                 label='S# %s%s' % (J.scan_a if side == 'a' else J.scan_b, '' if side == 'a' else ' × %.4g' % f))
        if np.any(~keep):
            ax.plot(d[idx[~keep], 0], d[idx[~keep], 1] * scale, 'o', mfc='none', mec=c, mew=1.6,
                    ms=V.MARKER_MS + 4, alpha=GHOST_ALPHA, ls='none', label=None if ghosted else GHOST_LABEL)
            ghosted = True
        if side == 'b':
            ax.plot(d[idx, 0], d[idx, 1], 'o', mfc='none', mec=c, ms=V.MARKER_MS, mew=V.MARKER_MEW, alpha=0.6,
                    label='S# %s as measured' % J.scan_b)
        if J.fit_q is not None:
            inside = idx[(d[idx, 0] >= J.fit_q[0] - 1e-12) & (d[idx, 0] <= J.fit_q[-1] + 1e-12)]
            fitv = np.interp(d[inside, 0], J.fit_q, J.fit_r)
            with np.errstate(invalid='ignore', divide='ignore'):
                V.points(axr, d[inside, 0], (d[inside, 1] * scale - fitv) / (d[inside, 2] * scale), colour_=c)
    for k, g in enumerate(gone):
        c = ca if g[0] == 'a' else cb
        ax.plot([g[3]], [g[4]], 'o', mfc='none', mec=c, mew=1.6, ms=V.MARKER_MS + 4, alpha=GHOST_ALPHA, ls='none',
                label=GONE_LABEL if k == 0 else None)
    if J.fit_q is not None:
        V.fit_line(ax, J.fit_q, J.fit_r, colour_='#111111', ls='-', label='joint fit (order %s, %s either side)' % (
            J.order, J.n_ext))
    ax.axvspan(J.q_lo, J.q_hi, color=BAND_ON_SHOW, alpha=0.14, lw=0)
    if info:
        ax.text(0.985, 0.97, '\n'.join(info), transform=ax.transAxes, ha='right', va='top', fontsize=8,
                multialignment='left', color='#222222', zorder=6,
                bbox=dict(boxstyle='round,pad=0.35', fc='white', ec='#999999', alpha=0.92))
    ax.set_yscale('log')
    ax.set_ylabel('R (scan a\'s scale)')
    for t in V.legend(ax, loc='upper left').get_texts():   # its old size (7 pt): legends keep their size (2026-12-09)
        t.set_fontsize(7)
    V.ref_line(axr, y=0, colour_=MUTED, ls='-')
    axr.set_ylabel('residual (σ)')
    axr.set_xlabel('Qz (1/Å)')
    ax.set_xlim(lo, hi)
