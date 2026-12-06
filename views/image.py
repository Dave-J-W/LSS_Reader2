"""The shared image panel (#465): detector frames drawn with pyqtgraph.

The window decides what is shown (the frames, the scale, the boxes, the titles); the panel draws it and tells the
window where the cursor is and when the user moved the view. It never reads the window. The rules of the project
skill ``.claude/skills/pyqtgraph`` hold throughout: row-major images; ``setRect`` after every ``setImage`` that
changes the shape; the levels given at every ``setImage``; no ``setLimits`` with the aspect lock; no ``mkQApp``.
What the frames' drawings share with the saved files and the window (the ROI outlines' colours, widths and
halo, the saturation note's box, the arm line's width, the drawings' stacking, the tiles' grid, the colour map's
name) comes from ``lss_core.display``.

Interaction (owner, 2026-12-05): wheel zoom, left-drag pan, right-drag box zoom; the window's Home and Fit all
buttons. A zoom on one tile is shown on every tile, as before.
"""
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets      # PyQt5 first: pyqtgraph takes the binding already imported (skill)
import pyqtgraph as pg
import matplotlib

from lss_core import display

WHEEL_SETTLE_MS = 250                             # a wheel zoom is reported once the wheel has stopped


def lut(name):
    """The 256 colours (uint8 RGB) of the matplotlib colour map ``name``, or of DEFAULT_CMAP when there is no
    such map (display.map_name): imshow's own colours (skill pyqtgraph, MEASURED: 0 of 255 apart)."""
    cm = matplotlib.colormaps[display.map_name(name)]
    return (cm(np.linspace(0, 1, 256))[:, :3] * 255).astype(np.uint8)


class _TileBox(pg.ViewBox):
    """One tile's view: wheel zoom, left-drag pan, right-drag box zoom; the panel hears of every move the user
    makes ('wheel', 'drag' or 'box', and 'panning' at every step of a left- or middle-button pan in progress)."""

    def __init__(self, panel, k):
        super().__init__(enableMenu=False)
        self._panel, self._k = panel, k

    def wheelEvent(self, ev, axis=None):
        super().wheelEvent(ev, axis)
        self._panel._user_moved(self._k, 'wheel')

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() & QtCore.Qt.MouseButton.RightButton and axis is None:
            ev.accept()
            if ev.isFinish():
                self.rbScaleBox.hide()
                r = QtCore.QRectF(pg.Point(ev.buttonDownPos(ev.button())), pg.Point(ev.pos())).normalized()
                r = self.childGroup.mapRectFromParent(r)
                if r.width() > 0 and r.height() > 0:
                    self.showAxRect(r, padding=0)
                    self._panel._user_moved(self._k, 'box')
            else:
                self.updateScaleBox(ev.buttonDownPos(), ev.pos())
            return
        super().mouseDragEvent(ev, axis)
        if ev.isFinish():
            self._panel._user_moved(self._k, 'drag')
        elif ev.button() in (QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.MouseButton.MiddleButton):
            # a pan in progress (pyqtgraph moves the view by each step's increment): followed live, and reported
            # by a flush, so that a movie step re-applies it rather than putting the view back (#465 final review)
            self._panel._user_moved(self._k, 'panning')


class _Tile:
    """The items of one tile: its plot, the frame, the saturation overlay, the arm line, the boxes (each a
    coloured outline over a black halo), the note."""

    def __init__(self, panel, k):
        self.vb = _TileBox(panel, k)
        self.vb.disableAutoRange()             # the window sets every view (pilApplyZoom): no auto-range of its own
        self.plot = pg.PlotItem(viewBox=self.vb)
        self.plot.hideButtons()                # no auto-range "A" button: Fit all is the window's
        self.plot.setMenuEnabled(False)        # no pyqtgraph menu: Home, Fit all and Save image are the window's
        self.image = pg.ImageItem(axisOrder='row-major')
        self.image.setZValue(display.Z['frame'])        # the stacking the saved files share (display.Z)
        self.sat = pg.ImageItem(axisOrder='row-major')
        self.sat.setZValue(display.Z['saturation'])
        self.line = pg.PlotCurveItem(pen=pg.mkPen('w', width=display.LINE_WIDTH,
                                                  style=QtCore.Qt.PenStyle.DashLine))
        self.line.setZValue(display.Z['line'])
        fill = pg.mkBrush(*[int(round(255 * c)) for c in display.NOTE_RGBA])     # (191, 0, 0, 204)
        self.note = pg.TextItem('', color='w', fill=fill, anchor=(0, 0))
        self.note.setZValue(display.Z['note'])
        for item in (self.image, self.sat, self.line):
            self.plot.addItem(item)
        self.vb.addItem(self.note, ignoreBounds=True)
        self.boxes = []          # the boxes' coloured outlines (PlotCurveItems, made as needed)
        self.halos = []          # their black halos, one under each outline, shown and hidden with it
        self.data = None         # the values given (the readout and state() read them)
        self.extent = None
        self.shape = None
        self.title = ''
        self.labels = ('', '')
        self.ticks = (True, True)    # tick values shown on the x and y axes
        # the pens of the shown tick values, as the axes were made: hidden values are drawn with a clear pen and
        # keep their room, so that every tile has the same axis space (rows and columns equal, #465 review)
        self.text_pens = {side: self.plot.getAxis(side).textPen() for side in ('bottom', 'left')}
        self.box_specs = []
        self.lines = []
        self.saturated = None
        self.note_text = ''
        self.sat.setVisible(False)
        self.line.setVisible(False)
        self.note.setVisible(False)
        self.vb.sigRangeChanged.connect(self.place_note)

    def place_note(self, *args):
        (x0, x1), (y0, y1) = self.vb.viewRange()
        self.note.setPos(x0, y1)

    def place_sat(self):
        """The saturation overlay over the frame's extent, once both are known."""
        if self.sat.image is not None and self.extent is not None:
            x0, x1, y0, y1 = self.extent
            self.sat.setRect(x0, y0, x1 - x0, y1 - y0)


class ImagePanel(QtWidgets.QWidget):
    """1 to display.MAX_TILES detector frames side by side on one colour scale, with one colour bar.

    The window's calls: set_tiles, set_scale, set_frame, set_labels, set_aspect, set_title, set_overlays,
    view_range / set_view_range / fit_all / flush_report; and state() for saving and tests. Before anything is
    drawn it holds one empty tile (its state's data is None). Nothing is rendered until the panel is painted:
    pyqtgraph colours an image at paint (READ ImageItem.paint), so a panel on a hidden tab costs nothing.

    Signals:

    - ``cursor(k, x, y, value)``: the mouse is over tile ``k`` at (x, y), and ``value`` is the pixel there (None
      off its frame). When the mouse leaves every tile (to the panel's margins, or out of the panel) it is sent
      once as ``cursor(-1, nan, nan, None)``, so that the readout shows nothing.
    - ``view_changed(range, how)``: a move by the user has ended. ``range`` is ((x0, x1), (y0, y1)), shown on
      every tile; ``how`` is 'drag' or 'box' (reported at once) or 'wheel' (reported once the wheel has stopped
      for WHEEL_SETTLE_MS, with the range its last notch left). A pan (left or middle button) is followed by
      every tile while it lasts and reported when it ends. A report still pending (a wheel's, or a pan's in
      progress as a 'drag' with the range its last step left) is sent at once by ``flush_report``, before the
      program changes the tiles or the view (set_tiles, set_view_range, fit_all): it always carries the user's
      range, never one the program set, and never names a tile that is gone. The program's own set_view_range
      and fit_all are never reported."""

    cursor = QtCore.pyqtSignal(int, float, float, object)
    view_changed = QtCore.pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground('w')
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.glw)
        self._tiles = []
        self._scale = dict(log=False, vmin=0.0, vmax=1.0, cmap=display.DEFAULT_CMAP, unit='', levels=(0.0, 1.0))
        self._lut = lut(display.DEFAULT_CMAP)
        self._aspect = 'auto'
        self._title_text = ''
        self._labels = ('', '')
        self._wheel = QtCore.QTimer(self)
        self._wheel.setSingleShot(True)
        self._wheel.setInterval(WHEEL_SETTLE_MS)
        self._wheel.timeout.connect(self._report)
        self._pending = None            # (range, 'wheel'): a wheel turn's report, not yet sent
        self._on_tile = False           # the cursor was last over a tile (cursor(-1, ...) is sent once on leaving)
        self.glw.scene().sigMouseMoved.connect(self._mouse)
        self.glw.viewport().installEventFilter(self)
        self.set_tiles(1)

    # ---- layout
    def tiles(self):
        return len(self._tiles)

    def set_tiles(self, n):
        """``n`` tiles (1 to MAX_TILES): one row up to 3, else two, as the frames were laid out (#415,
        display.tile_grid). A wheel report still pending is sent first (flush_report)."""
        self.flush_report()
        n = int(min(max(n, 1), display.MAX_TILES))
        if n == len(self._tiles):
            return
        self.glw.clear()
        rows, cols = display.tile_grid(n)
        self._title = self.glw.addLabel(self._title_text, row=0, col=0, colspan=cols)
        self._tiles = [_Tile(self, k) for k in range(n)]
        for k, t in enumerate(self._tiles):
            self.glw.addItem(t.plot, row=1 + k // cols, col=k % cols)
        self._bar = pg.ColorBarItem(values=self._scale['levels'], interactive=False,
                                    colorMap=pg.ColorMap(np.linspace(0, 1, 256), self._lut))
        self.glw.addItem(self._bar, row=1, col=cols, rowspan=rows)
        self._cols = cols
        self._apply_scale_items()
        self.set_aspect(self._aspect)
        self.set_labels(*self._labels)

    # ---- scale
    def set_scale(self, log, vmin, vmax, cmap=display.DEFAULT_CMAP, unit=''):
        """One colour scale for every tile: log or linear between vmin and vmax, the matplotlib map ``cmap``
        (DEFAULT_CMAP if matplotlib has no such map, display.map_name); ``unit`` labels the colour bar. The
        frames shown are coloured again (their bad pixels depend on it). ValueError, and nothing changed, unless
        vmin < vmax and, on a log scale, vmin > 0 (display.safe_limits makes typed limits so)."""
        vmin, vmax = float(vmin), float(vmax)
        if not (np.isfinite(vmin) and np.isfinite(vmax) and vmin < vmax and (vmin > 0 or not log)):
            raise ValueError('no colour scale from %r to %r%s' % (vmin, vmax, ' (log)' if log else ''))
        name = display.map_name(cmap)
        self._lut = lut(name)
        self._scale = dict(log=bool(log), vmin=vmin, vmax=vmax, cmap=name, unit=str(unit),
                           levels=display.colour_levels(log, vmin, vmax))
        self._apply_scale_items()
        for t in self._tiles:
            if t.data is not None:
                self._draw(t)

    def scale(self):
        """The colour scale: {'log', 'vmin', 'vmax', 'cmap', 'unit', 'levels'} (levels as drawn: log10 on a log
        scale)."""
        return dict(self._scale)

    def _apply_scale_items(self):
        s = self._scale
        self._bar.setColorMap(pg.ColorMap(np.linspace(0, 1, 256), self._lut))
        self._bar.setLevels(s['levels'])
        self._bar.axis.setLogMode(s['log'])
        self._bar.axis.setLabel(s['unit'])
        for t in self._tiles:
            t.image.setLookupTable(self._lut)

    # ---- frames
    def set_frame(self, k, data, extent, title=None):
        """Tile ``k`` shows ``data`` (rows x columns, row 0 at the bottom) over ``extent`` (x0, x1, y0, y1), on
        the panel's scale; ``title`` above it (None: kept). A movie step is one call."""
        t = self._tiles[k]
        t.data = np.asarray(data)
        t.extent = tuple(float(v) for v in extent)
        if title is not None:
            t.title = str(title)
            t.plot.setTitle(t.title)
        self._draw(t)

    def _draw(self, t):
        drawn, levels = display.colour_frame(t.data, self._scale['log'], self._scale['vmin'], self._scale['vmax'])
        t.image.setImage(drawn, autoLevels=False, levels=levels, autoDownsample=False)
        x0, x1, y0, y1 = t.extent
        t.image.setRect(x0, y0, x1 - x0, y1 - y0)       # after every setImage: cheap, and never stale (skill)
        t.shape = t.data.shape[:2]
        t.place_sat()                                   # a saturation overlay held covers the new extent too

    def colours(self, k):
        """Tile ``k``'s pixels as drawn, uint8 RGB per data pixel (rows x columns, row 0 at the bottom): the
        image pyqtgraph paints, from its colour table and levels. ValueError on a tile that has no frame."""
        if self._tiles[k].data is None:
            raise ValueError('tile %d has no frame: set_frame first' % k)
        img = self._tiles[k].image
        img.render()
        q = img.qimage.convertToFormat(QtGui.QImage.Format.Format_RGB888)
        p = q.constBits()
        p.setsize(q.sizeInBytes())
        a = np.frombuffer(p, np.uint8).reshape(q.height(), q.bytesPerLine())
        return a[:, :3 * q.width()].reshape(q.height(), q.width(), 3).copy()

    def value_at(self, k, x, y):
        """The value under the point (x, y) of tile ``k``, or None off its frame."""
        t = self._tiles[k]
        if t.data is None:
            return None
        rc = display.pixel_at(t.extent, t.data.shape, x, y)
        return None if rc is None else t.data[rc]

    # ---- text and shape
    def set_title(self, text):
        self._title_text = str(text)
        self._title.setText(self._title_text)

    def set_labels(self, xlabel, ylabel):
        """The axis names, on the outer tiles only (the bottom row, the first column), as before (#415). Every
        tile keeps its axis labels shown, the inner ones blank, so that each has the same axis space: Qt's grid
        shares the room unequally between rows (or columns) of different sizes (#465 review, MEASURED: 356 against
        180 px tall)."""
        self._labels = (str(xlabel), str(ylabel))
        n = len(self._tiles)
        for k, t in enumerate(self._tiles):
            bottom, left = k + self._cols >= n, k % self._cols == 0
            t.labels = (self._labels[0] if bottom else '', self._labels[1] if left else '')
            t.plot.setLabel('bottom', display.screen_label(t.labels[0]))
            t.plot.setLabel('left', display.screen_label(t.labels[1]))
            t.plot.getAxis('bottom').showLabel(True)
            t.plot.getAxis('left').showLabel(True)

    def set_aspect(self, aspect):
        """'equal' (one unit as long on both axes) or 'auto'."""
        self._aspect = 'equal' if str(aspect) == 'equal' else 'auto'
        for t in self._tiles:
            t.vb.setAspectLocked(self._aspect == 'equal', ratio=1.0)

    # ---- overlays
    def set_overlays(self, k, boxes=(), lines=(), saturated=None, note=''):
        """On tile ``k``: ``boxes`` as outlines, each {'rect': (x, y, w, h) in extent units, 'role': 'signal' or
        'bg', 'dashed': bool}, a line of display.BOX_COLOURS[role] and BOX_WIDTH over a black halo of BOX_HALO
        (today's look, roipanel.STROKE; a dashed box dashes the line, not the halo); ``lines`` (x0, y0, x1, y1),
        dashed white; ``saturated``, an RGBA image over the frame (display.saturation_rgba) or None, kept over
        the frame's extent as set_frame changes it; ``note``, a short text at the view's top left ('' hides
        it)."""
        t = self._tiles[k]
        t.box_specs = [dict(rect=tuple(float(v) for v in b['rect']), role=b.get('role', 'signal'),
                            dashed=bool(b.get('dashed', False))) for b in boxes]
        while len(t.boxes) < len(t.box_specs):
            halo, item = pg.PlotCurveItem(), pg.PlotCurveItem()
            halo.setZValue(display.Z['halo'])
            item.setZValue(display.Z['box'])
            t.plot.addItem(halo)
            t.plot.addItem(item)
            t.halos.append(halo)
            t.boxes.append(item)
        for j, (halo, item) in enumerate(zip(t.halos, t.boxes)):
            if j >= len(t.box_specs):
                halo.setVisible(False)
                item.setVisible(False)
                continue
            b = t.box_specs[j]
            x, y, w, h = b['rect']
            xs, ys = [x, x + w, x + w, x, x], [y, y, y + h, y + h, y]
            style = QtCore.Qt.PenStyle.DashLine if b['dashed'] else QtCore.Qt.PenStyle.SolidLine
            halo.setPen(pg.mkPen('k', width=display.BOX_HALO))
            item.setPen(pg.mkPen(display.BOX_COLOURS.get(b['role'], 'white'), width=display.BOX_WIDTH, style=style))
            halo.setData(xs, ys)
            item.setData(xs, ys)
            halo.setVisible(True)
            item.setVisible(True)
        t.lines = [tuple(float(v) for v in ln) for ln in lines]
        if t.lines:
            xs, ys = [], []
            for x0, y0, x1, y1 in t.lines:
                xs += [x0, x1, np.nan]
                ys += [y0, y1, np.nan]
            t.line.setData(np.array(xs), np.array(ys), connect='finite')
        t.line.setVisible(bool(t.lines))
        t.saturated = None if saturated is None else np.asarray(saturated)
        if t.saturated is not None:
            rgba = np.clip(np.round(np.asarray(t.saturated, float) * 255), 0, 255).astype(np.uint8)
            t.sat.setImage(rgba, autoLevels=False, levels=(0, 255), autoDownsample=False)
            t.place_sat()                               # setRect after setImage (skill); again in set_frame
        t.sat.setVisible(t.saturated is not None)
        t.note_text = str(note or '')
        t.note.setText(t.note_text)
        t.note.setVisible(bool(t.note_text))
        t.place_note()

    # ---- the view
    def viewbox(self, k):
        """Tile ``k``'s pyqtgraph ViewBox. It is kept while the number of tiles stays, so a redraw is in place."""
        return self._tiles[k].vb

    def user_zoom(self, r, how='box', k=0):
        """What a zoom or pan of tile ``k`` by the user to ((x0, x1), (y0, y1)) does: shown on every tile and
        reported by view_changed (``how``: 'box', 'drag' or 'wheel'; a wheel's report comes once the wheel has
        stopped). For tests and scripts; the mouse comes here through the tile's view."""
        self._tiles[k].vb.setRange(xRange=tuple(r[0]), yRange=tuple(r[1]), padding=0)
        self._user_moved(k, how)

    def view_range(self, k=0):
        """((x0, x1), (y0, y1)) that tile ``k`` shows."""
        (x0, x1), (y0, y1) = self._tiles[k].vb.viewRange()
        return (float(x0), float(x1)), (float(y0), float(y1))

    def set_view_range(self, r, k=None):
        """Show ((x0, x1), (y0, y1)) on tile ``k``, or on every tile; None: each tile its whole frame. The
        program's own change: never reported, but a wheel report still pending is sent first (flush_report)."""
        self.flush_report()
        if r is None:
            self.fit_all()
            return
        for j, t in enumerate(self._tiles):
            if k is None or j == k:
                t.vb.setRange(xRange=tuple(r[0]), yRange=tuple(r[1]), padding=0)
        self._tick_labels()

    def fit_all(self):
        """Every tile shows its whole frame. The program's own change: never reported, but a wheel report still
        pending is sent first (flush_report)."""
        self.flush_report()
        for t in self._tiles:
            if t.extent is not None:
                x0, x1, y0, y1 = t.extent
                t.vb.setRange(xRange=(min(x0, x1), max(x0, x1)), yRange=(min(y0, y1), max(y0, y1)), padding=0)
        self._tick_labels()

    def _tick_labels(self):
        """Tick labels on the outer tiles only when every tile shows the same ranges, as before (#415). A hidden
        tick label is drawn with a clear pen rather than left out, so that it keeps its room (set_labels)."""
        n = len(self._tiles)
        same = len({tuple(np.round(np.ravel(self.view_range(k)), 9)) for k in range(n)}) == 1
        clear = pg.mkPen(0, 0, 0, 0)
        for k, t in enumerate(self._tiles):
            ticks = ((not same) or k + self._cols >= n, (not same) or k % self._cols == 0)
            for side, was, shown in zip(('bottom', 'left'), t.ticks, ticks):
                if shown != was:            # only a change: a pen set again would redraw the axis at every step
                    t.plot.getAxis(side).setTextPen(t.text_pens[side] if shown else clear)
            t.ticks = ticks

    def _user_moved(self, k, how):
        """The user moved tile ``k``: every tile shows the same region. A 'drag' or 'box' is reported at once
        (after a wheel report still pending); a wheel notch keeps its range as the pending report and restarts
        the settle timer, so a wheel gesture is reported once, with its last notch's range. A step of a pan in
        progress ('panning') keeps its range as a pending 'drag', sent only by a flush (a movie step in the middle
        of the pan); its end, a 'drag', replaces it, so a pan no flush met is reported once."""
        r = self.view_range(k)
        for j, t in enumerate(self._tiles):
            if j != k:
                t.vb.setRange(xRange=r[0], yRange=r[1], padding=0)
        self._tick_labels()
        if how == 'wheel':
            self._pending = (r, 'wheel')
            self._wheel.start()
        elif how == 'panning':
            if self._pending is not None and self._pending[1] == 'wheel':
                self.flush_report()                     # a wheel turned before or during the pan: its own report
            self._pending = (r, 'drag')
        else:
            if self._pending is not None and self._pending[1] == 'drag':
                self._pending = None                    # the pan's range so far: its end supersedes it
            self.flush_report()
            self.view_changed.emit(r, how)

    def flush_report(self):
        """Send a report still pending at once and clear it: a wheel's, with the range its last notch left, or a
        pan's in progress, with the range its last step left; else nothing. set_tiles, set_view_range and fit_all
        call it first, so the report never carries a range the program set nor names a tile that is gone. The
        window calls it too, before it reads or sets the view: a movie step in the middle of a pan then
        re-applies the pan, and pyqtgraph's increments go on from there (#465 final review)."""
        self._wheel.stop()
        self._report()

    def _report(self):
        """The settle timer's slot (and flush_report's): the pending report, if any, sent once. It sends the range
        captured at the last notch or pan step, never the view read now."""
        pending, self._pending = self._pending, None
        if pending is not None:
            self.view_changed.emit(*pending)

    def _mouse(self, pos):
        """The scene's mouse move: ``cursor`` for the tile under ``pos``, or once cursor(-1, nan, nan, None) as
        the mouse leaves every tile."""
        for k, t in enumerate(self._tiles):
            if t.vb.sceneBoundingRect().contains(pos):
                p = t.vb.mapSceneToView(pos)
                self._on_tile = True
                self.cursor.emit(k, float(p.x()), float(p.y()), self.value_at(k, p.x(), p.y()))
                return
        self._left_tiles()

    def _left_tiles(self):
        if self._on_tile:
            self._on_tile = False
            self.cursor.emit(-1, float('nan'), float('nan'), None)

    def eventFilter(self, obj, ev):
        """On the viewport only (installed in __init__): the mouse leaving it clears the readout as leaving the
        tiles does (the scene sends no move then)."""
        if ev.type() == QtCore.QEvent.Type.Leave:
            self._left_tiles()
        return super().eventFilter(obj, ev)

    # ---- for saving and tests
    def state(self):
        """What is shown, as plain values: the scale, the title, and per tile its data, extent, title, labels,
        view, boxes, lines, saturation overlay and note (views.image_save draws a file from it)."""
        frames = []
        for k, t in enumerate(self._tiles):
            frames.append(dict(data=t.data, extent=t.extent, title=t.title, xlabel=t.labels[0], ylabel=t.labels[1],
                               view=self.view_range(k), ticklabels=t.ticks,
                               boxes=[dict(b) for b in t.box_specs], lines=list(t.lines),
                               saturated=t.saturated, note=t.note_text))
        return dict(tiles=len(self._tiles), title=self._title_text, aspect=self._aspect,
                    interpolation=display.INTERPOLATION, scale=self.scale(), frames=frames)
