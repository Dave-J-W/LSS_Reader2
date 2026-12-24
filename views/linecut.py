"""The line-cut range on a 2-D image (the owner, 2026-12-23, #679): "2d images all should have a line cut drag select
and range text entry that updates along with the drag select; wire up the feature and we will decide what line cut
panel it connects to piece by piece, case by case."

One range, three faces, kept in step both ways:

- ``CutRange``: the range itself, (lo, hi) in the image's axis units (Qxy, Qz, 2θ, β, pixels: whatever the axis
  shows), along one axis ('x': a vertical band, its range in x; 'y': a horizontal band, in y), clamped to the
  image's span on that axis. ``rangeChanged(lo, hi)`` is sent after every change, by a drag or by typing: what a cut
  panel connects to, case by case.
- ``RangeEntry``: the axis choice and a text entry "lo – hi" (also "lo-hi", "lo:hi", "lo, hi", "lo to hi").
- the band on the image: ``MplBand`` on a matplotlib axes (a SpanSelector; ``attach(ax)`` after every redraw) or
  ``PanelBand`` on a views.image.ImagePanel (its band; ``refresh()`` after new frames).

``LineCut`` bundles them for a page: ``LineCut.for_axes(canvas, ...)`` or ``LineCut.for_panel(panel, ...)``, then
``.widget`` goes beside the image. The image's canvas or panel keeps it as ``.lineCut`` (tests find it there).
"""
import math
import re

import numpy as np
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QWidget

from lss_core import display

_NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'
# a dash or a space between the numbers; "-0.5 -0.25" is two negative numbers (a space before a sign is a space)
_RANGE = re.compile(r'\s*(%s)(?:\s*(?:–|—|:|,|to)\s*|\s+|\s*-\s*)(%s)\s*' % (_NUM, _NUM))


def parse_range(text):
    """(lo, hi), lo < hi, from "a – b" (also "a-b", "a:b", "a, b", "a to b", "a b"); None when it is not two finite,
    different numbers."""
    m = _RANGE.fullmatch(str(text or ''))
    if not m:
        return None
    a, b = float(m.group(1)), float(m.group(2))
    if not (math.isfinite(a) and math.isfinite(b)) or a == b:
        return None
    return (min(a, b), max(a, b))


def format_range(lo, hi):
    return '%.5g – %.5g' % (lo, hi)


def image_bounds(ax, axis):
    """(lo, hi) that the images on matplotlib axes ``ax`` span along ``axis`` ('x' or 'y'): AxesImage extents and
    QuadMesh coordinates; the axis's limits when it holds neither."""
    k = 0 if axis == 'x' else 1
    spans = []
    for im in ax.images:
        x0, x1, y0, y1 = im.get_extent()
        spans.append((x0, x1) if axis == 'x' else (y0, y1))
    for c in ax.collections:
        coords = getattr(c, 'get_coordinates', None)
        if coords is None:
            continue
        v = np.asarray(coords())[..., k]
        v = v[np.isfinite(v)]
        if v.size:
            spans.append((float(v.min()), float(v.max())))
    if not spans:
        spans = [ax.get_xlim() if axis == 'x' else ax.get_ylim()]
    return (min(min(a, b) for a, b in spans), max(max(a, b) for a, b in spans))


class CutRange(QObject):
    """The range (lo, hi) along ``axis``, clamped to ``bounds``; None until one is chosen."""

    rangeChanged = pyqtSignal(float, float)      # after every change (a drag, typing, set_range)
    axisChanged = pyqtSignal(str)                 # 'x' or 'y': the range is forgotten

    def __init__(self, axis='y', parent=None):
        super().__init__(parent)
        if axis not in ('x', 'y'):
            raise ValueError('axis is x or y, not %r' % (axis,))
        self.axis = axis
        self.bounds = None
        self.range = None
        self.bounds_of = None       # a callable giving the image's span now (an ImagePanel's frames), or None

    def clamp(self, lo, hi):
        """(lo, hi) ordered and inside the bounds; None when nothing of it is left."""
        lo, hi = float(min(lo, hi)), float(max(lo, hi))
        if self.bounds is not None:
            lo, hi = max(lo, self.bounds[0]), min(hi, self.bounds[1])
        if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
            return None
        return (lo, hi)

    def set_bounds(self, bounds):
        """The image's span on the axis (None: unknown); a range already chosen is clamped to it."""
        self.bounds = None if bounds is None else (float(min(bounds)), float(max(bounds)))
        if self.range is not None:
            r = self.clamp(*self.range)
            if r is None:
                self.range = None
            elif r != self.range:
                self.range = r
                self.rangeChanged.emit(*r)

    def set_range(self, lo, hi):
        """Choose (lo, hi), clamped; False (and nothing changed) when nothing of it is inside the bounds."""
        if self.bounds_of is not None:
            b = self.bounds_of()
            self.bounds = None if b is None else (float(min(b)), float(max(b)))
        r = self.clamp(lo, hi)
        if r is None:
            return False
        if r != self.range:
            self.range = r
            self.rangeChanged.emit(*r)
        return True

    def set_axis(self, axis):
        if axis not in ('x', 'y'):
            raise ValueError('axis is x or y, not %r' % (axis,))
        if axis != self.axis:
            self.axis, self.range, self.bounds = axis, None, None
            self.axisChanged.emit(axis)


class RangeEntry(QWidget):
    """"Line cut across [axis ▾] [lo – hi]": the axis choice and the range typed, shown as the band is dragged."""

    def __init__(self, cut, names=('x', 'y'), units=('', ''), name='lineCut', parent=None):
        super().__init__(parent)
        self.cut = cut
        self.names = tuple(names)
        self.units = tuple(units)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel('Line cut in')
        h.addWidget(self.label)
        self.axisCombo = QComboBox()
        self.axisCombo.setObjectName(name + 'AxisComboBox')
        for axis, nm, unit in zip(('x', 'y'), self.names, self.units):
            self.axisCombo.addItem('%s%s' % (nm, ' (%s)' % unit if unit else ''), axis)
        self.axisCombo.setCurrentIndex(0 if cut.axis == 'x' else 1)
        self.axisCombo.setToolTip('The axis the line cut\'s band spans: drag across the image, or type the range')
        h.addWidget(self.axisCombo)
        self.edit = QLineEdit()
        self.edit.setObjectName(name + 'RangeLineEdit')
        self.edit.setPlaceholderText('from – to')
        self.edit.setToolTip('The band\'s range in the axis\'s units ("from – to"), kept in step with the band '
                             'dragged on the image and clamped to the image')
        h.addWidget(self.edit, 1)
        self.edit.editingFinished.connect(self.typed)
        self.axisCombo.currentIndexChanged.connect(lambda _i: self.cut.set_axis(self.axisCombo.currentData()))
        cut.rangeChanged.connect(self.show_range)
        cut.axisChanged.connect(self._axis)
        self.show_range()

    def typed(self):
        r = parse_range(self.edit.text())
        if r is None or not self.cut.set_range(*r):
            self.edit.setStyleSheet('color: #c62828;')      # not a range inside the image: said in red, kept
            return
        self.edit.setStyleSheet('')
        self.show_range()                                  # clamped: the text shows what the band holds

    def show_range(self, *_a):
        r = self.cut.range
        self.edit.setStyleSheet('')
        self.edit.setText('' if r is None else format_range(*r))

    def _axis(self, axis):
        self.axisCombo.blockSignals(True)
        self.axisCombo.setCurrentIndex(0 if axis == 'x' else 1)
        self.axisCombo.blockSignals(False)
        self.show_range()


class MplBand:
    """The band on a matplotlib axes, a SpanSelector: a left-drag across the image chooses the range; a plain click
    leaves it as it was. ``attach(ax)`` after every redraw of the axes (the old selector goes with the old axes)."""

    def __init__(self, cut, canvas):
        self.cut, self.canvas = cut, canvas
        self.ax = self.selector = None
        self._syncing = False
        cut.rangeChanged.connect(self.show)
        cut.axisChanged.connect(lambda _a: self.attach(self.ax))

    def attach(self, ax, bounds=None):
        from matplotlib.widgets import SpanSelector
        if self.selector is not None:
            self.selector.set_active(False)
            self.selector.disconnect_events()
            self.selector = None
        self.ax = ax
        if ax is None:
            return
        self.cut.set_bounds(bounds if bounds is not None else image_bounds(ax, self.cut.axis))
        self.selector = SpanSelector(
            ax, self._selected, 'horizontal' if self.cut.axis == 'x' else 'vertical', interactive=True,
            useblit=False, button=1, drag_from_anywhere=True,
            props=dict(facecolor='white', alpha=display.BAND_ALPHA, edgecolor='white', linestyle='--'),
            handle_props=dict(color='white', linestyle='--', linewidth=display.LINE_WIDTH))
        self.show()

    def _selected(self, vmin, vmax):
        if self._syncing:
            return
        if vmax > vmin:
            self.cut.set_range(vmin, vmax)
        self.show()                                        # clamped, or the old range back after a click

    def show(self, *_a):
        if self.selector is None:
            return
        r = self.cut.range
        self._syncing = True
        try:
            if r is None:
                self.selector.set_visible(False)
            else:
                self.selector.extents = r
                self.selector.set_visible(True)
        finally:
            self._syncing = False
        self.canvas.draw_idle()


class PanelBand:
    """The band on a views.image.ImagePanel (its set_band, along the cut's axis), clamped to the frames shown when it
    is set; ``refresh()`` after new frames clamps a band already shown."""

    def __init__(self, cut, panel):
        self.cut, self.panel = cut, panel
        cut.bounds_of = lambda: panel.band_bounds(cut.axis)        # the frames shown when the range is set
        panel.band_changed.connect(self._dragged)
        cut.rangeChanged.connect(self.show)
        cut.axisChanged.connect(lambda _a: self.refresh())

    def refresh(self):
        self.cut.set_bounds(self.panel.band_bounds(self.cut.axis))
        self.show()

    def _dragged(self, lo, hi):
        if self.panel.band_axis() != self.cut.axis:
            return
        self.cut.set_range(lo, hi)
        self.show()                                        # clamped

    def show(self, *_a):
        self.panel.set_band(self.cut.range, axis=self.cut.axis)


class LineCut(QObject):
    """A page's line cut on one image: ``cut`` (the range and its ``rangeChanged``), ``widget`` (the entry, to place
    beside the image) and ``band`` (on the image)."""

    def __init__(self, band_cls, target, names, units, axis, name, parent=None):
        super().__init__(parent)
        self.cut = CutRange(axis, self)
        self.rangeChanged = self.cut.rangeChanged
        self.widget = RangeEntry(self.cut, names, units, name)
        self.band = band_cls(self.cut, target)
        target.lineCut = self

    @classmethod
    def for_axes(cls, canvas, names=('x', 'y'), units=('', ''), axis='y', name='lineCut', parent=None):
        """On a matplotlib canvas: call ``attach(ax)`` after each drawing of the image's axes."""
        return cls(MplBand, canvas, names, units, axis, name, parent)

    @classmethod
    def for_panel(cls, panel, names=('x', 'y'), units=('', ''), axis='y', name='lineCut', parent=None):
        """On an ImagePanel: ``refresh()`` after new frames clamps a band already shown (optional)."""
        return cls(PanelBand, panel, names, units, axis, name, parent)

    def attach(self, ax, bounds=None):
        self.band.attach(ax, bounds)

    def refresh(self):
        self.band.refresh()
