"""The MCA spectra panel (#475): the selected spectra drawn with pyqtgraph, with their fits, range lines, residuals
and line markers.

The window decides what is shown (``show_plot``: the spectra with their labels and Offset factors, the fits, the range
lines, the residuals, the log scales, the grid and the legend; ``set_markers``: the line markers); the panel draws it,
navigates, and tells the window where the cursor is (``cursor``) and when the user moved the view (``view_changed``).
It never reads the window. It draws what the matplotlib canvas drew before #475 (mplwidget.errorbars,
mplwidget.MARKER_STYLE, lss_core.residuals), checked against matplotlib where it matters:

- each spectrum is one data path and one bar path (``connect='pairs'``) in matplotlib's colour cycle: spectrum k in
  C(k % 10) (MEASURED, matplotlib 3.11.2). Later spectra lie on top, and every bar under every data line (the bars'
  zorder 1.9, the lines' 2);
- up to DETAIL_MAX spectra, markers and a legend entry each; above, no markers and the legend collapsed. Lines and
  bars 2 px (SPECTRUM_PT) up to WIDE_MAX spectra, 1 px (THIN_PT) above (the comments of DETAIL_MAX, SPECTRUM_PT
  and WIDE_MAX have the numbers);
- drawn to look like the matplotlib canvas (#552; the owner chose "E plus styling" after a race,
  docs/notes/2026-12-09-mca-plot-style.md): lines and markers antialiased, matplotlib's own font (DejaVu Sans, from
  its mpl-data), its automatic ticks (AutoLocator) and 10ⁿ labels on a log axis, the axes boxed, the end ticks
  labelled, and a margin round the text as tight_layout's. A pen wider than 1 px is antialiased only up to
  WIDE_MAX spectra, drawn as separate segments, and not where its curve runs to a log floor: those segments are
  drawn apart, unsmoothed (AA_WIDE_PX);
- on a log axis, values <= 0 are drawn FLOOR_DECADES below the smallest positive value, out of every view the user
  can reach (``ViewBox.setLimits``). matplotlib clipped them to 1e-1000, so an isolated channel between zeros was a
  spike from the bottom of the plot, and it is again (pyqtgraph's own log mode makes them NaN and drops the spike,
  MEASURED);
- a new drawing shows what matplotlib's ``autoscale(tight=True)`` showed (``data_view``): every point and error bar,
  the fits and the range lines, without the non-positive values on a log axis; or Plot options' fixed ranges.

Interaction as the image panel's (views.image, whose view box it shares): wheel zoom, left-drag pan, right-drag box
zoom; and the panel's own bar: Home, Back, Show all, Save image… and the cursor readout. The rules of the project
skill ``.claude/skills/pyqtgraph`` hold: PyQt5 imported first, no ``mkQApp``, no OpenGL. Items go straight into the
ViewBox with ``ignoreBounds`` and auto-range off (PlotItem.addItem with auto-range on was quadratic, #475), and are
reused from one drawing to the next.
"""
import os

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets      # PyQt5 first: pyqtgraph takes the binding already imported (skill)
import pyqtgraph as pg
import matplotlib
from matplotlib import colors as mcolors

import mplwidget
from views import addendumtip
from views.image import WHEEL_SETTLE_MS, _TileBox

PT_PX = 100.0 / 72.0      # the canvas drew at figure.dpi 100 (MEASURED): one point was 1.39 pixels
LINE_PT = 1.5             # matplotlib's lines.linewidth (MEASURED)
MARKER_PT = 6.0           # matplotlib's lines.markersize (MEASURED)
EDGE_PT = 1.0             # matplotlib's lines.markeredgewidth
THIN_PT = 0.72            # one pixel: the spectra's lines and bars above WIDE_MAX
SPECTRUM_PT = 1.44        # two pixels: the spectra's lines and bars up to WIDE_MAX (#552, the owner: "the lines are
#                           too visually thin anyway, please increase them by ~2x"; 1.5 pt before #552). MEASURED
#                           (race of #552, Windows Qt, 3022 x 600, 2048 channels, antialiased; one run each), a repaint:
#                           20 spectra 0.555 s as one path, 0.043 s as separate segments, 0.010 s at 1 px; 100 spectra
#                           2.77, 0.147 and 0.012 s; 1000 spectra 24.3, 1.32 and 0.11 s. So 2 px, as segments, up to
#                           WIDE_MAX spectra
WIDE_MAX = 100            # 2 px lines up to here, 1 px above: the owner chose 100 over 20 (#552, "Go to 100") for a
#                           repaint of 0.15 s at 100 spectra (SPECTRUM_PT's numbers; docs/notes/2026-12-09-mca-plot-style.md)
DETAIL_MAX = 20           # up to 20 spectra: markers and a legend entry each; above, no markers, the legend
#                           collapsed (the lines' width: WIDE_MAX). MEASURED (#475 plan, offscreen, 3022 x 399, 2048 channels):
#                           20 spectra with markers and 2 px lines build in 0.17 s, repaint in 0.06 s and zoom in
#                           0.04 s; 50 take 0.40, 0.16 and 0.10 s. A 2 px line repaints about 10 times slower than a
#                           1 px one (100 spectra: 0.26 against 0.025 s); 300 spectra of 1 px lines build in 0.48 s
POOL_RESERVE = 2 * DETAIL_MAX   # spectra whose items are kept for reuse whatever the drawing; above it, twice the
#                           spectra drawn. The others are hidden at once and released when the window is idle,
#                           RELEASE_STEP spectra at a time. MEASURED (#475's final review, offscreen): with the 3000
#                           items of 1000 spectra kept, a zoom step on 3 took 10.5 ms against 3.7 ms on a fresh
#                           panel; releasing an item costs about 0.18 ms (pyqtgraph's parent change), so 2880 at
#                           once held the drawing of the 3 for 0.5 s. Released when idle: the 3 drawn in 0.23 s, then
#                           20 steps of at most 42 ms, and a zoom step 7.1 ms against 7.0 ms fresh (a single run)
RELEASE_STEP = 50         # spectra (150 items) released per idle step
FLOOR_DECADES = 100.0     # log axes: values <= 0 drawn this far below the smallest positive value (matplotlib
#                           clips them to 1e-1000). Measured (#475 dry run): at 20 decades a spike's sides slanted
#                           enough that 0.79 of its column showed; at 100 the whole column shows at views of 1e-1,
#                           1e-2 and 1e-3 decades. Left: zoomed to about 2 channels a side leans by (view decades /
#                           100) of a channel, about 0.7 px at 28 px a channel.
MIN_LOG_SPAN = 1e-3       # decades: the narrowest view of a log axis (setLimits), so that the floor always draws
NO_LIMIT = 1e307          # pyqtgraph's own default limits (ViewBox state['limits']), put back on a linear axis
PICK_PT = 5.0             # a line marker's hover reach: matplotlib's pickradius (points)
NEAR_PX = 10.0            # the readout names the spectrum drawn within this many pixels of the mouse
LABEL_SCALE = mplwidget.INDEX_SCALE      # the line markers' labels: 0.85 of the plot's font, as before
MARKER_LINE_PT = 0.9      # the line markers' width and opacity (mplwidget.line_markers)
MARKER_ALPHA = 0.85
TICK_PX = 5               # matplotlib's ticks: 3.5 pt, 4.9 px
TICK_PAD_PX = 5           # matplotlib's xtick.major.pad: 3.5 pt between a tick and its label
PAD_FONTS = 1.08          # the margin round the outermost text, in font sizes: tight_layout's pad
END_LABEL_FONTS = 1.6     # how far (font sizes) an x tick label may run past the axis's end: half of '10000' in
#                           DejaVu Sans, so the end ticks are labelled as matplotlib labels them
AA_WIDE_PX = 1.0          # pens up to 1 px antialiased everywhere; wider ones up to WIDE_MAX spectra, as separate
#                           segments (SPECTRUM_PT's numbers), and not across a log floor: a wider antialiased pen down
#                           to one (a zero channel drawn FLOOR_DECADES down) took Qt 9 s for one spectrum at log y on,
#                           against 0.010 s at 1 px (MEASURED, docs/notes/2026-12-09-mca-plot-style.md)
GRID_RED = dict(colour='r', style='--', width=0.8)       # the Grid box: ax.grid(color='r', linestyle='--')
GRID_GREY = dict(colour='#b0b0b0', style='-', width=0.8)  # Plot options' grid alone: matplotlib's grid.color
DEFER_HIDDEN = os.environ.get('LSS_READER_DRAW_HIDDEN', '').strip().lower() not in ('1', 'true', 'yes', 'on')
LEGEND_PLACES = mplwidget.PLOT_OPTION_CHOICES['legend_loc']   # by matplotlib's code: 'best' 0, 'upper right' 1, ...
# where each place puts the legend: (the legend's point, the view's point, the offset in pixels)
_ANCHORS = {
    'upper right': ((1, 0), (1, 0), (-10, 10)), 'upper left': ((0, 0), (0, 0), (10, 10)),
    'lower left': ((0, 1), (0, 1), (10, -10)), 'lower right': ((1, 1), (1, 1), (-10, -10)),
    'right': ((1, 0.5), (1, 0.5), (-10, 0)), 'center left': ((0, 0.5), (0, 0.5), (10, 0)),
    'center right': ((1, 0.5), (1, 0.5), (-10, 0)), 'lower center': ((0.5, 1), (0.5, 1), (0, -10)),
    'upper center': ((0.5, 0), (0.5, 0), (0, 10)), 'center': ((0.5, 0.5), (0.5, 0.5), (0, 0)),
}
_STYLES = {'-': QtCore.Qt.PenStyle.SolidLine, '--': QtCore.Qt.PenStyle.DashLine, ':': QtCore.Qt.PenStyle.DotLine,
           '-.': QtCore.Qt.PenStyle.DashDotLine, 'None': QtCore.Qt.PenStyle.NoPen, '': QtCore.Qt.PenStyle.NoPen}
_SYMBOLS = {'o': 'o', 's': 's', '^': 't1', 'D': 'd', '+': '+', 'x': 'x', '.': 'o'}
_KIND_ORDER = {k: i for i, k in enumerate(mplwidget.MARKER_STYLE)}
_NO = (None, '', 'None', 'none')


def cycle_colours():
    """matplotlib's colour cycle as hex: the spectra's colours as the canvas drew them (C0, C1, ...)."""
    cols = matplotlib.rcParams['axes.prop_cycle'].by_key().get('color') or ['C0']
    return [mcolors.to_hex(c) for c in cols]


def _qcolor(c, alpha=None):
    r, g, b, a = mcolors.to_rgba(c, alpha)
    return QtGui.QColor.fromRgbF(r, g, b, a)


def _px(pt):
    return round(float(pt) * PT_PX, 6)       # 0.72 pt is 1.0 px exactly: the fast path for 1 px pens (READ)


_FAMILY = []


def font_family():
    """matplotlib's own font (DejaVu Sans, shipped in its mpl-data), loaded into Qt once; '' (Qt's default) if it
    cannot be (#552: the canvas's text, the same glyphs)."""
    if not _FAMILY:
        fam = ''
        try:
            from matplotlib import font_manager
            path = font_manager.findfont(matplotlib.rcParams['font.sans-serif'][0], fallback_to_default=True)
            got = QtGui.QFontDatabase.addApplicationFont(path)
            names = QtGui.QFontDatabase.applicationFontFamilies(got) if got >= 0 else []
            fam = names[0] if names else ''
        except Exception:                     # a font must never stop a plot: Qt's own is drawn
            import logging
            logging.getLogger('lss_reader').exception('matplotlib font not loaded')
        _FAMILY.append(fam)
    return _FAMILY[0]


def _font(pt):
    """A QFont of ``pt`` matplotlib points, in pixels at the canvas's 100 dpi (as the pens): a QFont in points is drawn
    at the screen's logical DPI, 168 at 175 % display scaling without Qt's high-DPI scaling, so the base size
    mplwidget.match_plot_fonts sets for the 100 dpi canvases came out 1.68 times as tall here (owner, 2026-12-08:
    "Why is the text so big in the MCA plot axes labels?"). In matplotlib's font (font_family)."""
    f = QtGui.QFont(font_family()) if font_family() else QtGui.QFont()
    f.setPixelSize(max(1, int(round(_px(pt)))))
    return f


def _css_px(pt):
    """``pt`` matplotlib points as a CSS size in pixels, for pyqtgraph's labels (see _font)."""
    return '%dpx' % max(1, int(round(_px(pt))))


def _css(pt):
    """A pyqtgraph label's style: black, ``pt`` points, matplotlib's font."""
    st = {'color': 'k', 'font-size': _css_px(pt)}
    if font_family():
        st['font-family'] = "'%s'" % font_family()
    return st


_SUPERSCRIPT = str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹')


def decade_label(e):
    """10 to the whole power ``e`` as matplotlib's LogFormatterSciNotation writes it: 10⁰, 10³, 10⁻²."""
    return '10' + str(int(e)).translate(_SUPERSCRIPT)


def _floored(v, log):
    """Where ``v`` is drawn on a log axis's floor (its values <= 0); none on a linear axis."""
    v = np.asarray(v, float)
    return (v <= 0) if log else np.zeros(v.shape, bool)


def _pen(colour, width_pt, style='-', alpha=None):
    return pg.mkPen(color=_qcolor(colour, alpha), width=_px(width_pt),
                    style=_STYLES.get(style, QtCore.Qt.PenStyle.SolidLine))


def to_log(v, floor):
    """``v`` as drawn on a log axis: log10 of its positive values, ``floor`` (decades) for the others; NaN stays."""
    v = np.asarray(v, float)
    out = np.full(v.shape, float(floor))
    pos = v > 0
    out[pos] = np.log10(v[pos])
    out[np.isnan(v)] = np.nan
    return out


def log_floor(arrays):
    """The floor of a log axis that draws ``arrays``: FLOOR_DECADES below the log10 of their smallest positive value
    (``-FLOOR_DECADES`` when nothing is positive)."""
    low = [float(np.min(a[a > 0])) for a in (np.asarray(x, float) for x in arrays) if np.any(a > 0)]
    return (float(np.log10(min(low))) if low else 0.0) - FLOOR_DECADES


def _span(arrays, log):
    lo, hi = np.inf, -np.inf
    for a in arrays:
        a = np.asarray(a, float)
        a = a[np.isfinite(a)]
        if log:
            a = a[a > 0]
        if a.size:
            lo, hi = min(lo, float(a.min())), max(hi, float(a.max()))
    return (lo, hi) if lo <= hi else None


def nonsingular(lim, log):
    """A view of no width widened as matplotlib's tight autoscale widened it (MEASURED, matplotlib 3.11.2): 5 gives
    4.75 to 5.25, 0 gives -0.05 to 0.05; on a log axis 5 gives 1 to 10 (whole decades)."""
    lo, hi = float(lim[0]), float(lim[1])
    if hi - lo > 1e-12 * max(abs(lo), abs(hi)):
        return lo, hi
    if log:
        d = float(np.log10(lo))
        a, b = (np.floor(d), np.ceil(d)) if d != np.floor(d) else (d - 1.0, d + 1.0)
        return float(10.0 ** a), float(10.0 ** b)
    if lo == 0.0 and hi == 0.0:
        return -0.05, 0.05
    return lo - 0.05 * abs(lo), hi + 0.05 * abs(hi)


def data_view(plot):
    """What matplotlib's ``autoscale(tight=True)`` showed of ``plot`` (a show_plot dict, normalised), as
    ((x0, x1), (y0, y1)): every point, its error bar's ends, the fits, the range lines (x, and 0 to their top on a
    linear y: ``vlines`` entered the autoscale); non-positive values left out on a log axis (MEASURED, #475 plan)."""
    sp, fits, ranges = plot['spectra'], plot['fits'], plot['ranges']
    xs = [s['x'] for s in sp] + [f['x'] for f in fits]
    ys = [a for s in sp for a in (s['y'], s['y'] - s['e'], s['y'] + s['e'])] + [f['y'] for f in fits]
    if ranges is not None:
        xs.append(np.array(ranges[:2], float))
        ys.append(np.array([0.0, ranges[2]], float))
    x = _span(xs, plot['logx']) or ((1.0, 10.0) if plot['logx'] else (0.0, 1.0))
    y = _span(ys, plot['logy']) or ((1.0, 10.0) if plot['logy'] else (0.0, 1.0))
    return nonsingular(x, plot['logx']), nonsingular(y, plot['logy'])


def normalised(plot):
    """``show_plot``'s dict with every key, the arrays as float copies and the colours as hex."""
    p = dict(plot or {})
    sp = []
    for s in p.get('spectra') or []:
        y = np.array(s['y'], float)
        sp.append(dict(x=np.array(s['x'], float), y=y, e=np.array(s.get('e', 0.0), float) * np.ones_like(y),
                       label=str(s.get('label') or '')))
        if s.get('colour'):                  # optional: a spectrum drawn in a colour of its own (else the cycle's)
            sp[-1]['colour'] = mcolors.to_hex(s['colour'])
    fits = [dict(x=np.array(f['x'], float), y=np.array(f['y'], float), colour=mcolors.to_hex(f.get('colour', 'k')),
                 style=str(f.get('style', '-')), width=float(f.get('width', LINE_PT)), name=str(f.get('name') or ''),
                 legend=bool(f.get('legend', False)), z=float(f.get('z', 2.0)), key=f.get('key'))
            for f in p.get('fits') or []]
    r, res = p.get('ranges'), p.get('residuals')
    return dict(spectra=sp, fits=fits, ranges=None if r is None else tuple(float(v) for v in r),
                residuals=None if res is None else dict(x=np.array(res['x'], float), r=np.array(res['r'], float)),
                logx=bool(p.get('logx')), logy=bool(p.get('logy')), grid=bool(p.get('grid')),
                legend=bool(p.get('legend')), legend_loc=int(p.get('legend_loc') or 1),
                title=str(p.get('title') or ''), xlabel=str(p.get('xlabel') or ''), ylabel=str(p.get('ylabel') or ''))


def styled(st, rule, linewidth=0.0, markersize=0.0):
    """A curve's style after the tab's line width and marker size, then its curve rule, as mplwidget._style_curve
    styled a matplotlib line: {'colour', 'width' (points), 'style', 'marker', 'size' (points)}."""
    st, rule, AS = dict(st), rule or {}, mplwidget.AS_DRAWN
    if linewidth:
        st['width'] = float(linewidth)
    if markersize:
        st['size'] = float(markersize)
    if rule.get('linewidth') not in (None, 0, 0.0, AS):
        st['width'] = float(rule['linewidth'])
    if rule.get('markersize') not in (None, 0, 0.0, AS):
        st['size'] = float(rule['markersize'])
    if rule.get('color') not in (None, '', AS):
        st['colour'] = mcolors.to_hex(rule['color'])
    if rule.get('linestyle') not in (None, '', AS):
        st['style'] = str(rule['linestyle'])
    if rule.get('marker') not in (None, '', AS):
        st['marker'] = str(rule['marker'])
    return st


def _decimals(values, most=12):
    """The fewest decimals that write every one of ``values`` exactly (to 1e-9 of its size)."""
    for p in range(most + 1):
        if all(abs(round(v, p) - v) <= 1e-9 * max(1.0, abs(v)) for v in values):
            return p
    return most


def _copied(d):
    """``d`` with its arrays copied."""
    return {k: v.copy() if isinstance(v, np.ndarray) else v for k, v in d.items()}


class _Axis(pg.AxisItem):
    """An axis whose ticks follow Plot options (F112): about ``nbins`` labelled ticks on a linear axis (matplotlib's
    MaxNLocator; minor ticks as its AutoMinorLocator), and the numbers 'plain' or 'scientific' (None: pyqtgraph's)."""

    def __init__(self, orientation):
        super().__init__(orientation)
        self.enableAutoSIPrefix(False)
        self.nbins = None
        self.ticknum = None
        self.font_pt = None      # the tick labels' size, points: how many ticks fit (matplotlib's get_tick_space)

    def auto_bins(self, size):
        """matplotlib's AutoLocator's number of intervals on an axis ``size`` pixels long: its length in points over
        3 label sizes (x) or 2 (y), between 1 and 9 (MaxNLocator 'auto', Axis.get_tick_space)."""
        fs = float(self.font_pt or matplotlib.rcParams['font.size'])
        per = fs * (3.0 if self.orientation in ('bottom', 'top') else 2.0)
        return int(np.clip(np.floor(float(size) / PT_PX / per), 1, 9))

    def tickSpacing(self, minVal, maxVal, size):
        if not self.logMode and maxVal > minVal:
            from matplotlib.ticker import MaxNLocator
            if self.nbins:                    # Plot options' Major ticks: MaxNLocator(nbins), as the canvas set it
                t = MaxNLocator(nbins=int(self.nbins)).tick_values(minVal, maxVal)
            else:                             # matplotlib's own: AutoLocator
                t = MaxNLocator(nbins=self.auto_bins(size), steps=[1, 2, 2.5, 5, 10]).tick_values(minVal, maxVal)
            if len(t) > 1:
                major = float(t[1] - t[0])
                m = major / 10.0 ** np.floor(np.log10(major))
                minor = major / (5.0 if np.isclose(m, [1.0, 2.5, 5.0, 10.0]).any() else 4.0)
                return [(major, 0.0), (minor, 0.0)][:1 + int(self.style['maxTickLevel'])]   # pyqtgraph applies the
                #                                     level in its own tickSpacing only: minor ticks only when asked
        return super().tickSpacing(minVal, maxVal, size)

    def logTickStrings(self, values, scale, spacing):
        """matplotlib's log labels: 10ⁿ at whole decades; the ticks between unlabelled once the view spans a decade,
        else m×10ⁿ (LogFormatterSciNotation)."""
        lo, hi = (float(v) for v in self.range)
        whole = abs(hi - lo) >= 1.0
        out = []
        for v in values:
            e = float(v) + float(np.log10(scale))
            k = round(e)
            if abs(e - k) < 1e-6:
                out.append(decade_label(k))
            elif whole:
                out.append('')
            else:
                n = np.floor(e)
                out.append('%g×%s' % (round(10.0 ** (e - n), 3), decade_label(n)))
        return out

    def tickStrings(self, values, scale, spacing):
        if self.logMode or self.ticknum is None or not len(values):
            return super().tickStrings(values, scale, spacing)
        vals = [float(v) * scale for v in values]
        if self.ticknum == 'plain':
            p = _decimals(vals)
            return ['%.*f' % (p, v) for v in vals]
        big = max(abs(v) for v in vals) or 1.0
        e = int(np.floor(np.log10(big)))
        p = _decimals([v / 10.0 ** e for v in vals], most=6)
        return [('%.*fe%d' % (p, v / 10.0 ** e, e)) for v in vals]


class SpectraPanel(QtWidgets.QWidget):
    """The spectra, their fits and overlays on one plot, with a residual strip above it when asked for.

    The window's calls: show_plot, set_markers, clear; view_range, set_view_range, user_zoom, home, back, show_all,
    flush_report, repaint_now; and state() for saving and tests. For Plot options (plotoptions.py, F114) it says
    plot_id, drawn_texts, curve_names, scales, and reads the tab's options from ``plot_options`` (a callable the window
    sets, as on the matplotlib canvases) at every drawing.

    Used by the build's self-test (``LSS_Reader.py``, main man's packaging check): keep these names. It makes
    ``SpectraPanel()`` with no arguments, calls ``show_plot`` with the keys documented there, ``repaint_now`` and
    ``grab``, reads ``state()['spectra']`` and ``state()['size_px']``, and saves with
    ``views.spectra_save.save_spectra(state, path)``.

    Signals:

    - ``cursor(x, y, label)``: the mouse is over the plot at (x, y) (data units), nearest the spectrum ``label`` (''
      for none within NEAR_PX). Sent once as cursor(nan, nan, '') when the mouse leaves the plot.
    - ``view_changed(range, how)``: a move by the user has ended: ((x0, x1), (y0, y1)) in data units, and 'drag',
      'box', 'wheel' (once the wheel has stopped for WHEEL_SETTLE_MS), 'home', 'back' or 'all'. The program's own
      views (show_plot, set_view_range) are never reported.
    - ``save_requested()``: Save image… was pressed (the window asks for the file: views.spectra_save draws it)."""

    cursor = QtCore.pyqtSignal(float, float, str)
    view_changed = QtCore.pyqtSignal(object, str)
    save_requested = QtCore.pyqtSignal()

    def __init__(self, parent=None, name='spectra', plot_key='spectra', save_image=True):
        """``save_image``: the bar's Save image… button; the Experiment layout's Fluorescence Raw page has none (its
        write-outs are File › Export…'s, the owner, 2026-12-23)."""
        super().__init__(parent)
        self.plot_options = None              # the tab's options (F112), a callable set by the window
        self._plot_key = str(plot_key)
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.setBackground('w')
        self._title = self.glw.addLabel('', row=0, col=0)
        self.vb = _TileBox(self, 0)           # views.image's box: wheel zoom, left-drag pan, right-drag box zoom
        self.vb.disableAutoRange()            # every view is set here (data_view, Home): none of pyqtgraph's own
        self.plot = pg.PlotItem(viewBox=self.vb, axisItems={s: _Axis(s) for s in ('bottom', 'left', 'top', 'right')})
        self.plot.hideButtons()               # no auto-range "A" button: Show all is the panel's
        self.plot.setMenuEnabled(False)       # no pyqtgraph menu: the window's Plot options set the plot
        self.glw.addItem(self.plot, row=2, col=0)
        self.rvb = pg.ViewBox(enableMenu=False)
        self.rvb.setMouseEnabled(False, False)
        self.rvb.disableAutoRange()
        self.res = pg.PlotItem(viewBox=self.rvb, axisItems={s: _Axis(s) for s in ('bottom', 'left')})
        self.res.hideButtons()
        self.res.setMenuEnabled(False)
        self.res.setXLink(self.plot)
        self.res.getAxis('bottom').setStyle(showValues=False)
        for side in ('top', 'right'):                     # the strip boxed too, as matplotlib's axes
            self.res.showAxis(side, True)
            self.res.getAxis(side).setStyle(showValues=False, tickLength=0)
        self.res_points = pg.ScatterPlotItem()
        self.res_zero = pg.InfiniteLine(pos=0.0, angle=0, movable=False)
        self.rvb.addItem(self.res_zero, ignoreBounds=True)
        self.rvb.addItem(self.res_points, ignoreBounds=True)
        self._res_shown = False
        self.glw.ci.layout.setRowStretchFactor(2, 82)      # the strip, when shown, 18 (residuals.SIZE)
        self.ranges = [pg.InfiniteLine(angle=90, movable=False) for _ in range(2)]
        for line in self.ranges:
            line.setZValue(3.05)             # vlines (zorder 2, drawn after the spectra): over them, under the fits
            line.setVisible(False)
            self.vb.addItem(line, ignoreBounds=True)
        self._pool = []          # per spectrum (bars, line, symbols), reused from one drawing to the next
        self._fit_items = []
        self._floors = {}        # a wide line's segments down to a log floor (_curve): ('s', spectrum) or ('f', fit)
        self._marker_items = []  # (line, label, marker): the line markers on show
        self._legend = None
        self._legend_proxies = []
        self._markers = []
        self._plot = normalised({})
        self._view_req = 'all'
        self._applied = None
        self._dirty = False
        self._styles = []
        self._drawn = []         # per spectrum (x, y) as drawn (log10 on a log axis): the readout's nearest spectrum
        self._floor = (None, None)
        self._home = self._all = ((0.0, 1.0), (0.0, 1.0))
        self._history = []
        self._settled = None
        self._opts = dict(mplwidget.PLOT_OPTION_DEFAULTS)
        self._texts = dict(title='', x='', y='')
        self._legend_state = dict(shown=False, loc=1, frame=False, entries=[])
        self._grid_state = dict(shown=False, minor=False, colour='', style='')
        self._frame_state = dict(box=True, mirror=False)
        self._base_pt = float(matplotlib.rcParams['font.size'])
        self._wheel = QtCore.QTimer(self)
        self._wheel.setSingleShot(True)
        self._wheel.setInterval(WHEEL_SETTLE_MS)
        self._wheel.timeout.connect(self._report)
        self._release = QtCore.QTimer(self)   # the pool's extra items released when idle (POOL_RESERVE)
        self._release.setSingleShot(True)
        self._release.setInterval(0)
        self._release.timeout.connect(self._release_some)
        self._pending = None
        self._on_plot = False
        self.tip_shown = ''      # the line marker's tooltip shown now (as MplCanvas._lss_shown_tip)
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(4, 0, 4, 0)
        self.home_button = self._button(name + 'HomePushButton', 'Home', self.home,
                                        'The plot as drawn: every point, or the fixed ranges of Plot options.',
                                        'mca.spectra-home')
        self.back_button = self._button(name + 'BackPushButton', 'Back', self.back,
                                        'The view before your last zoom, pan, Home or Show all')
        self.all_button = self._button(name + 'ShowAllPushButton', 'Show all', self.show_all,
                                       'Every point drawn, whatever the fixed ranges of Plot options (the image '
                                       'panel\'s Fit all; named apart from the Fit All fit)')
        self.save_button = None
        if save_image:
            self.save_button = self._button(name + 'SaveImagePushButton', 'Save image…', self.save_requested.emit,
                                            'Saves the plot as drawn to PNG, PDF or SVG.', 'mca.spectra-save-image')
        for b in (self.home_button, self.back_button, self.all_button, self.save_button):
            if b is not None:
                bar.addWidget(b)
        self.readout = QtWidgets.QLabel('')
        self.readout.setObjectName(name + 'CursorLabel')
        self.readout.setToolTip('Where the mouse is, in the plot\'s units, and the spectrum drawn nearest it (within '
                                '%g pixels)' % NEAR_PX)
        bar.addWidget(self.readout, 1)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(self.glw, 1)
        lay.addLayout(bar)
        self.glw.scene().sigMouseMoved.connect(self._mouse)
        self.glw.viewport().installEventFilter(self)
        self.vb.sigRangeChanged.connect(self._place_markers)
        self._apply()

    def _button(self, name, text, slot, tip, key=None):
        """A bar button; ``key``: its Addendum entry, with ``tip`` the short tooltip (else ``tip`` as it is)."""
        b = QtWidgets.QPushButton(text)
        b.setObjectName(name)
        if key:
            addendumtip.tip(b, tip, key)
        else:
            b.setToolTip(tip)
        b.clicked.connect(lambda _c=False: slot())
        return b

    # ---- what is drawn
    def show_plot(self, plot, view='all'):
        """Draw ``plot`` and show ``view``: 'all' (every point drawn: matplotlib's tight autoscale of before), 'home'
        (that, or Plot options' fixed ranges: a new drawing), 'keep' (the view shown now, while the log scales stay;
        else 'all'), or ((x0, x1), (y0, y1)) in data units. On a tab behind another in a shown window the drawing waits
        until the panel is shown (#415, as the matplotlib canvases; LSS_READER_DRAW_HIDDEN=1 draws at once).

        ``plot``, a dict: spectra [{x, y, e, label, colour (optional: else the colour cycle's)}] (y and e times the Offset factor), fits [{x, y, colour, style,
        width (points), name, legend (its name in the legend), z (matplotlib's zorder), key}], ranges (left, right,
        top) or None, residuals {x, r} or None, logx, logy, grid, legend, legend_loc (matplotlib's code, 1 to 10),
        title, xlabel, ylabel. A missing key is none, off or ''."""
        self.flush_report()
        self._plot = normalised(plot)
        if view == 'keep' and self._dirty:    # a drawing waits (#415): 'keep' keeps what it was to show, not the
            view = self._view_req             # view of the drawing before it (#475's final review)
        self._view_req = view
        self._later_or_now()

    def set_markers(self, markers):
        """The line markers (#170): dicts with energy (on the plot's x axis), label, kind and tip, as
        lss_core.fitcore.xrf_lines.markers gives them; [] for none. They never change the view or the legend."""
        self._markers = [dict(m) for m in markers or []]
        if self._dirty or self._deferred():
            self._dirty = True
            return
        self._draw_markers()
        self._place_markers()

    def clear(self):
        """Nothing drawn."""
        self._markers = []
        self.show_plot({}, view='all')

    def _deferred(self):
        try:
            win = self.window()
            return DEFER_HIDDEN and win is not self and win.isVisible() and not self.isVisible()
        except RuntimeError:                  # the Qt object is already deleted
            return False

    def _later_or_now(self):
        if self._deferred():
            self._dirty = True                # #415: drawn when shown
            return
        self._apply()

    def showEvent(self, ev):
        super().showEvent(ev)
        if self._dirty:
            self._apply()

    def repaint_now(self):
        """Paint the plot now (the legacy Fit All steps through the spectra without returning to the event loop)."""
        if not self._dirty:
            self.glw.viewport().repaint()

    def _options(self):
        get = self.plot_options
        opts = None
        try:
            opts = get() if callable(get) else None
        except Exception:                     # a style must never stop a plot: logged, drawn as it is
            import logging
            logging.getLogger('lss_reader').exception('plot options not read')
        return dict(mplwidget.PLOT_OPTION_DEFAULTS, **(opts or {}))

    def _apply(self):
        self._dirty = False
        p = self._plot
        before = self.view_range() if self._applied is not None else None
        keep = (self._view_req == 'keep' and self._applied is not None
                and (self._applied['logx'], self._applied['logy']) == (p['logx'], p['logy']))
        self._opts = opts = self._options()
        self._style_curves(p, opts)
        sp = p['spectra']
        if p['logx']:
            self._floor = (log_floor([s['x'] for s in sp] + [f['x'] for f in p['fits']]
                                     + ([np.array(p['ranges'][:2])] if p['ranges'] else [])), self._floor[1])
        else:
            self._floor = (None, self._floor[1])
        if p['logy']:
            ys = [a for s in sp for a in (s['y'], s['y'] - s['e'], s['y'] + s['e'])] + [f['y'] for f in p['fits']]
            self._floor = (self._floor[0], log_floor(ys + ([np.array([p['ranges'][2]])] if p['ranges'] else [])))
        else:
            self._floor = (self._floor[0], None)
        self._draw_spectra(p)
        self._draw_fits(p)
        self._draw_ranges(p)
        self._draw_residuals(p)
        self._axes(p, opts)
        self._draw_legend(p, opts)
        self._all = data_view(p)
        self._home = self._fixed(self._all, p, opts)
        req = self._view_req
        if keep:
            target = before
        elif req == 'home':
            target = self._home
        elif isinstance(req, (tuple, list)):
            target = ((float(req[0][0]), float(req[0][1])), (float(req[1][0]), float(req[1][1])))
        else:
            target = self._all
        if not keep:
            self._history = []
        self._limits()
        self._set_view(target)
        self._settled = self.view_range()
        self._applied = dict(logx=p['logx'], logy=p['logy'])
        self._view_req = 'keep'               # drawn again without a new plot (markers set while hidden): the view stays
        self._draw_markers()
        self._place_markers()
        self._update_buttons()

    def _style_curves(self, p, opts):
        detail, wide = len(p['spectra']) <= DETAIL_MAX, len(p['spectra']) <= WIDE_MAX
        cyc = cycle_colours()
        entry = (opts.get('plots') or {}).get(self.plot_id()) or {}
        rules = [r for r in entry.get('curves') or [] if mplwidget.curve_rule_set(r)]
        lw, ms = float(opts.get('linewidth') or 0), float(opts.get('markersize') or 0)
        out = []
        for k, s in enumerate(p['spectra']):
            st = dict(colour=s.get('colour') or cyc[k % len(cyc)], width=SPECTRUM_PT if wide else THIN_PT, style='-',
                      marker='o' if detail else 'None', size=MARKER_PT)
            out.append(styled(st, mplwidget._rule_for(rules, k + 1, s['label']), lw, ms))
        n = len(out)
        for j, f in enumerate(p['fits']):
            st = dict(colour=f['colour'], width=f['width'], style=f['style'], marker='None', size=MARKER_PT)
            out.append(styled(st, mplwidget._rule_for(rules, n + j + 1, f['name']), lw, ms))
        self._styles = out

    def _x(self, v):
        return np.asarray(v, float) if self._floor[0] is None else to_log(v, self._floor[0])

    def _y(self, v):
        return np.asarray(v, float) if self._floor[1] is None else to_log(v, self._floor[1])

    def _draw_spectra(self, p):
        sp = p['spectra']
        while len(self._pool) < len(sp):
            items = (pg.PlotCurveItem(connect='pairs', antialias=True), pg.PlotCurveItem(antialias=True),
                     pg.ScatterPlotItem(antialias=True))
            for it, z in zip(items, (2.9, 3.0, 3.0)):     # matplotlib's zorders + 1: bars 1.9, lines 2
                it.setZValue(z)
                self.vb.addItem(it, ignoreBounds=True)   # straight in, no auto-range (skill; #475)
            self._pool.append(items)
        self._drawn = []
        smooth = len(sp) <= WIDE_MAX              # wide pens antialiased only up to here (AA_WIDE_PX)
        for k, (bars, line, sym) in enumerate(self._pool):
            if k >= len(sp):
                for it in (bars, line, sym, self._floors.get(('s', k))):
                    if it is not None and it.isVisible():
                        it.setVisible(False)
                        it.setData(x=np.zeros(0), y=np.zeros(0))
                continue
            s, st = sp[k], self._styles[k]
            dx, dy = self._x(s['x']), self._y(s['y'])
            bx = np.repeat(dx, 2)
            by = np.empty(2 * len(dy))
            by[0::2], by[1::2] = s['y'] - s['e'], s['y'] + s['e']
            by = self._y(by)
            ok = np.isfinite(bx) & np.isfinite(by)
            if not ok.all():
                ok = np.repeat(ok.reshape(-1, 2).all(axis=1), 2)
                bx, by = bx[ok], by[ok]
            bar_pen = _pen(st['colour'], st['width'])                   # the bars: solid, its colour and width
            low = _floored(np.repeat(s['y'] - s['e'], 2), p['logy'])[ok] if p['logy'] else None
            wide = bar_pen.widthF() > AA_WIDE_PX     # upright: unsmoothed when wide and down to a floor (AA_WIDE_PX)
            aa = bool(not wide or (smooth and (low is None or not low.any())))
            bars.setSegmentedLineMode('on' if wide and aa else 'auto')
            bars.setData(bx, by, pen=bar_pen, antialias=aa)
            flo = _floored(s['x'], p['logx']) | _floored(s['y'], p['logy'])
            self._curve(line, ('s', k), dx, dy, _pen(st['colour'], st['width'], st['style']), flo, 3.0, smooth)
            if st['marker'] not in _NO:
                size = _px(st['size']) * (0.5 if st['marker'] == '.' else 1.0)
                sym.setData(dx, dy, symbol=_SYMBOLS.get(st['marker'], 'o'), size=size,
                            pen=pg.mkPen(_qcolor(st['colour']), width=_px(EDGE_PT)),
                            brush=pg.mkBrush(_qcolor(st['colour'])))
                sym.setVisible(True)
            elif sym.isVisible():
                sym.clear()
                sym.setVisible(False)
            bars.setVisible(True)
            line.setVisible(True)
            self._drawn.append((dx, dy))
        if len(self._pool) > self._pool_kept():
            self._release.start()             # after a large selection: the extra items go when idle

    def _pool_kept(self):
        return max(2 * len(self._plot['spectra']), POOL_RESERVE)

    def _release_some(self):
        """RELEASE_STEP spectra's hidden items beyond what is kept removed from the view, then again when idle, so
        that a small plot after a large one zooms as fast as on a fresh panel; a selection of similar size (up to
        twice the one drawn) still reuses every item."""
        keep = self._pool_kept()
        if len(self._pool) <= keep:
            return
        cut = max(keep, len(self._pool) - RELEASE_STEP)
        for k, items in enumerate(self._pool[cut:], cut):
            for it in items + (self._floors.pop(('s', k), None),):
                if it is not None:
                    self.vb.removeItem(it)
        del self._pool[cut:]
        if len(self._pool) > keep:
            self._release.start()

    def _draw_fits(self, p):
        fits = p['fits']
        while len(self._fit_items) < len(fits):
            it = pg.PlotCurveItem(antialias=True)
            self.vb.addItem(it, ignoreBounds=True)
            self._fit_items.append(it)
        n = len(p['spectra'])
        for j, it in enumerate(self._fit_items):
            floor = self._floors.get(('f', j))
            if j >= len(fits):
                it.setVisible(False)
                if floor is not None:
                    floor.setVisible(False)
                continue
            f, st = fits[j], self._styles[n + j]
            it.setZValue(f['z'] + 1.0)                    # matplotlib's zorder + 1, as the spectra
            self._curve(it, ('f', j), self._x(f['x']), self._y(f['y']), _pen(st['colour'], st['width'], st['style']),
                        _floored(f['x'], p['logx']) | _floored(f['y'], p['logy']), f['z'] + 1.0)

    def _curve(self, main, key, x, y, pen, floored, z, smooth=True):
        """``main`` draws the curve (x, y) antialiased. A pen wider than AA_WIDE_PX is drawn as separate segments, and
        antialiased only if ``smooth`` and only between points off a log floor: the segments that reach one are drawn
        unsmoothed (they run upright, FLOOR_DECADES long) by a second item, made when first needed
        (``self._floors[key]``) and hidden otherwise."""
        fin = np.isfinite(x) & np.isfinite(y)
        floor = self._floors.get(key)
        wide = pen.widthF() > AA_WIDE_PX
        main.setSegmentedLineMode('on' if wide else 'auto')    # pyqtgraph's 'auto' never segments an antialiased pen
        if not wide or not floored.any() or not smooth:
            main.setData(x, y, pen=pen, antialias=bool(smooth or not wide), connect='all' if fin.all() else 'finite')
            if floor is not None and floor.isVisible():
                floor.setVisible(False)
                floor.setData(x=np.zeros(0), y=np.zeros(0))
        else:
            if floor is None:
                floor = self._floors[key] = pg.PlotCurveItem(antialias=False)
                self.vb.addItem(floor, ignoreBounds=True)
            floor.setZValue(z)
            good = fin & ~floored
            on = np.zeros(len(x), bool)               # pyqtgraph: on[i] joins point i to point i + 1
            on[:-1] = good[:-1] & good[1:]
            down = np.zeros(len(x), bool)
            down[:-1] = fin[:-1] & fin[1:] & ~on[:-1]
            main.setData(x, y, pen=pen, antialias=True, connect=on)
            floor.setData(x, y, pen=pen, antialias=False, connect=down)
            floor.setVisible(True)
        main.setVisible(True)

    def _draw_ranges(self, p):
        r = p['ranges']
        for k, line in enumerate(self.ranges):
            if r is None:
                line.setVisible(False)
                continue
            line.setPen(_pen('k', LINE_PT))
            line.setValue(float(self._x(np.array([r[k]]))[0]))
            line.setVisible(True)

    def _draw_residuals(self, p):
        res = p['residuals']
        if res is None:
            if self._res_shown:
                self.glw.ci.removeItem(self.res)
                self.glw.ci.layout.setRowStretchFactor(1, 0)       # measured: else the empty row keeps its share
                self.glw.ci.layout.setRowSpacing(1, 0)             # and its 6 px gap, once it has held an item
                self._res_shown = False
            self.res_points.clear()
            return
        if not self._res_shown:
            self.glw.addItem(self.res, row=1, col=0)
            self.glw.ci.layout.setRowStretchFactor(1, 18)
            self.glw.ci.layout.setRowSpacing(1, self.glw.ci.layout.verticalSpacing())
            self._res_shown = True
        x, r = self._x(res['x']), np.asarray(res['r'], float)
        self.res_points.setData(x, r, symbol='o', size=_px(3.0), pen=pg.mkPen(_qcolor('r')), antialias=True,
                                brush=pg.mkBrush(_qcolor('r')))      # residuals.draw: 'o', 3 pt, the fit's colour
        self.res_zero.setPen(_pen('0.5', 0.8))                       # its zero line: grey, 0.8 pt
        good = r[np.isfinite(r)]
        lo, hi = (min(0.0, float(good.min())), max(0.0, float(good.max()))) if good.size else (-1.0, 1.0)
        pad = 0.05 * (hi - lo) if hi > lo else 1.0                   # matplotlib's 5 % margins
        self.rvb.setYRange(lo - pad, hi + pad, padding=0)

    def _axes(self, p, opts):
        AS = mplwidget.AS_DRAWN
        entry = (opts.get('plots') or {}).get(self.plot_id()) or {}
        names = {k: v for k, v in (entry.get('labels') or {}).items() if v}
        base = float(opts.get('font') or 0) or float(matplotlib.rcParams['font.size'])
        self._base_pt = base
        hidden = opts.get('titles') == 'hidden'
        self._texts = dict(title='' if hidden else names.get(p['title'], p['title']),
                           x=names.get(p['xlabel'], p['xlabel']), y=names.get(p['ylabel'], p['ylabel']))
        self._title.item.setFont(_font(1.2 * base))                   # axes.titlesize 'large', matplotlib's font
        self._title.setText(self._texts['title'], color='k', size=_css_px(1.2 * base))
        self._title.setVisible(bool(self._texts['title']))
        self._title.setMaximumHeight(16777215 if self._texts['title'] else 0)
        font = _font(base)
        style = _css(base)
        self.plot.setLabel('bottom', self._texts['x'], **style)
        self.plot.setLabel('left', self._texts['y'], **style)
        pad = int(round(PAD_FONTS * _px(base)))                       # tight_layout's margin round the text
        over = int(round(END_LABEL_FONTS * _px(base)))                # room for the last x label past the axis
        self.glw.ci.setContentsMargins(pad, max(2, pad // 2), pad + over, pad)
        grid_opt = opts.get('grid', AS)
        grid = (p['grid'] and grid_opt != 'off') or grid_opt in ('major', 'major and minor')
        g = GRID_RED if p['grid'] else GRID_GREY
        minor_opt = opts.get('minor', AS)
        mirror = opts.get('mirror', AS) == 'on'
        direction = opts.get('direction', AS)
        length = -TICK_PX if direction == 'in' else TICK_PX           # 'in and out': out (one side only)
        nbins = None if opts.get('major', AS) == AS else int(opts['major'])
        ticknum = None if opts.get('ticknum', AS) == AS else opts['ticknum']
        self._grid_state = dict(shown=bool(grid), minor=grid_opt == 'major and minor', colour=g['colour'],
                                style=g['style'])
        for side in ('bottom', 'left', 'top', 'right'):
            ax = self.plot.getAxis(side)
            log = p['logx'] if side in ('bottom', 'top') else p['logy']
            ax.setLogMode(log)
            if minor_opt == 'on' or grid_opt == 'major and minor':
                level = 1
            elif minor_opt == 'off' or (grid and grid_opt != 'major and minor'):
                level = 0
            else:
                level = 1 if log else 0                                # matplotlib: minor ticks on log axes only
            ax.nbins, ax.ticknum, ax.font_pt = nbins, ticknum, base
            ax.setPen('k')
            ax.setTextPen('k')
            ax.setStyle(tickLength=length, maxTickLevel=level, tickFont=font, tickTextOffset=TICK_PAD_PX)
            if side in ('bottom', 'left'):
                ax.setGrid(255 if grid else False)
                ax.setTickPen(_pen(g['colour'], g['width'], g['style']) if grid else pg.mkPen('k'))
                ax.setStyle(hideOverlappingLabels=over if side == 'bottom' else False)   # the end ticks labelled
            else:                                                      # the box's other two sides: ticks on them
                ax.setStyle(showValues=False, tickLength=length if mirror else 0)    # only with Mirror ticks
                ax.setTickPen(pg.mkPen('k') if mirror else pg.mkPen(None))  # a 0-length tick still drew a dot
        self.plot.showAxis('top', True)                                # boxed, as matplotlib's axes
        self.plot.showAxis('right', True)
        self._frame_state = dict(box=True, mirror=bool(mirror))
        rb = self.res.getAxis('bottom')
        rb.setLogMode(p['logx'])
        rl = self.res.getAxis('left')
        small = _font(0.83 * base)                                    # residuals.draw: 'small'
        for ax in (rb, rl):
            ax.setPen('k')
            ax.setTextPen('k')
            ax.font_pt = 0.83 * base
            ax.setStyle(tickFont=small, tickLength=length, tickTextOffset=TICK_PAD_PX)
        for side in ('top', 'right'):
            self.res.getAxis(side).setPen('k')
        self.res.setLabel('left', '(y−fit)/σ', **_css(0.83 * base))

    def _draw_legend(self, p, opts):
        AS = mplwidget.AS_DRAWN
        want = opts.get('legend', AS)
        shown = (p['legend'] and want != 'hidden') or want == 'shown'
        loc = p['legend_loc']
        if want == 'shown':
            name = opts.get('legend_loc') or 'best'
            loc = LEGEND_PLACES.index(name) if name in LEGEND_PLACES else 0
        loc = loc if 1 <= loc < len(LEGEND_PLACES) else 1                # 'best': upper right (no 'best' here)
        frame = opts.get('legend_frame', AS) == 'on'
        entries = []
        sp = p['spectra']
        n = len(sp)
        named = [k for k in range(n) if sp[k]['label']]       # only labelled spectra have a row, and are counted
        if n <= DETAIL_MAX or len(named) <= 2:
            rows = named
        else:
            rows = [named[0], None, named[-1]]
        for k in rows:
            if k is None:
                entries.append(dict(label='… %d more' % (len(named) - 2), colour=None, style='None', width=0.0,
                                    marker='None', size=0.0))
            else:
                entries.append(dict(label=sp[k]['label'], **self._styles[k]))
        for j, f in enumerate(p['fits']):
            if f['legend'] and f['name']:
                entries.append(dict(label=f['name'], **self._styles[n + j]))
        shown = bool(shown and entries)
        self._legend_state = dict(shown=shown, loc=loc, frame=frame, entries=entries if shown else [],
                                  collapsed=shown and n > DETAIL_MAX)
        if self._legend is not None:
            self._legend.scene() and self._legend.scene().removeItem(self._legend)
            self._legend.setParentItem(None)
            self._legend = None
        self._legend_proxies = []
        if not shown:
            return
        leg = pg.LegendItem(offset=None, labelTextColor='k', labelTextSize=_css_px(self._base_pt), frame=frame,
                            pen=pg.mkPen('#cccccc') if frame else None,
                            brush=pg.mkBrush(255, 255, 255, 204) if frame else None)
        leg.setParentItem(self.vb)
        leg.setZValue(50)
        item, parent, offset = _ANCHORS[LEGEND_PLACES[loc]]
        leg.anchor(itemPos=item, parentPos=parent, offset=offset)
        for e in entries:
            if e['colour'] is None:
                proxy = pg.PlotDataItem([0.0], [0.0], pen=None)
            else:
                marker = e['marker'] not in _NO
                proxy = pg.PlotDataItem([0.0], [0.0], pen=_pen(e['colour'], e['width'], e['style']), antialias=True,
                                        symbol=_SYMBOLS.get(e['marker'], 'o') if marker else None,
                                        symbolSize=_px(e['size']), symbolPen=pg.mkPen(_qcolor(e['colour'])),
                                        symbolBrush=pg.mkBrush(_qcolor(e['colour'])))
            self._legend_proxies.append(proxy)
            leg.addItem(proxy, e['label'])
        font = _font(self._base_pt)
        for _sample, label in leg.items:                              # matplotlib's font (the size is the label's)
            label.item.setFont(font)
        self._legend = leg

    def _fixed(self, view, p, opts):
        """``view`` with Plot options' fixed ranges (This plot) in place of its own, where they are valid."""
        entry = (opts.get('plots') or {}).get(self.plot_id()) or {}
        out = list(view)
        for i, (key, log) in enumerate((('xlim', p['logx']), ('ylim', p['logy']))):
            lim = entry.get(key)
            try:
                a, b = sorted(float(v) for v in lim)
            except (TypeError, ValueError):
                continue
            if a != b and np.isfinite(a) and np.isfinite(b) and (a > 0 or not log):
                out[i] = (a, b)
        return tuple(out)

    def _limits(self):
        fx, fy = self._floor                                       # zooming out stops one decade above the floor
        self.vb.setLimits(xMin=-NO_LIMIT if fx is None else fx + 1.0, minXRange=None if fx is None else MIN_LOG_SPAN,
                          yMin=-NO_LIMIT if fy is None else fy + 1.0, minYRange=None if fy is None else MIN_LOG_SPAN)

    # ---- the line markers (#170)
    def _draw_markers(self):
        for line, label, _m in self._marker_items:
            self.vb.removeItem(line)
            self.vb.removeItem(label)
        self._marker_items = []
        font = _font(LABEL_SCALE * self._base_pt)
        for m in self._markers:
            st = mplwidget.MARKER_STYLE.get(m.get('kind'), mplwidget.MARKER_STYLE['line'])
            x = float(self._x(np.array([float(m['energy'])]))[0])
            line = pg.InfiniteLine(pos=x, angle=90, movable=False,
                                   pen=_pen(st['color'], MARKER_LINE_PT, st['linestyle'], alpha=MARKER_ALPHA))
            line.setZValue(2.5)                                       # zorder 1.5: under the spectra
            line._lss_tip = m.get('tip', '')
            label = pg.TextItem(str(m.get('label', '')), color=_qcolor(st['color']), anchor=(1, 0), angle=90,
                                fill=pg.mkBrush(255, 255, 255, 170))   # upright, its top at the view's top
            label.setFont(font)
            label.setZValue(4.0)
            label._lss_tip = m.get('tip', '')
            self.vb.addItem(line, ignoreBounds=True)
            self.vb.addItem(label, ignoreBounds=True)
            self._marker_items.append((line, label, dict(m, x=x)))

    def _place_markers(self, *_a):
        """The labels that fit at this zoom shown, at the top of their lines; the others hidden (element lines first,
        then the elastic and Compton lines, then the escapes, each kind in order: mplwidget.declutter_line_markers)."""
        if not self._marker_items:
            return
        (x0, x1), (y0, y1) = self.vb.viewRange()
        w, h = max(self.vb.width(), 1.0), max(self.vb.height(), 1.0)
        kx = w / (x1 - x0) if x1 > x0 else 0.0
        size = LABEL_SCALE * self._base_pt
        placed = []
        order = sorted(range(len(self._marker_items)),
                       key=lambda i: (_KIND_ORDER.get(self._marker_items[i][2].get('kind'), 0), i))
        for i in order:
            _line, label, m = self._marker_items[i]
            px = (m['x'] - x0) * kx
            wl = 1.1 * size * PT_PX                                   # an upright label's width: one line of text
            xl = px + 2.0 * PT_PX
            ok = (np.isfinite(px) and -0.5 <= px <= w + 0.5 and xl + wl <= w + 1
                  and all(xl + wl <= a or b <= xl for a, b in placed))
            label.setVisible(bool(ok))
            if ok:
                placed.append((xl, xl + wl))
                label.setPos(x0 + xl / kx, y1 - 3.0 * PT_PX * (y1 - y0) / h)

    def marker_tip_at(self, pos):
        """The tooltip of the line marker at the scene point ``pos``: a shown label there, else the line nearest in
        x within PICK_PT points; '' for none."""
        if not self.vb.sceneBoundingRect().contains(pos):
            return ''
        for _line, label, m in self._marker_items:
            if label.isVisible() and label.sceneBoundingRect().contains(pos):
                return m.get('tip', '')
        (x0, x1), _y = self.vb.viewRange()
        kx = self.vb.width() / (x1 - x0) if x1 > x0 else 0.0
        x = self.vb.mapSceneToView(pos).x()
        best = min(((abs(m['x'] - x) * kx, m.get('tip', '')) for _l, _t, m in self._marker_items), default=None)
        return best[1] if best is not None and best[0] <= PICK_PT * PT_PX else ''

    # ---- the view
    def plot_id(self):
        """This plot's key in the tab's options (mplwidget.plot_id): the window's, kept from before #475 so that the
        options set then still apply."""
        return mplwidget.plot_id(self._plot_key, 0)

    def drawn_texts(self):
        """{'title', 'x', 'y'}: the title and axis names as drawn, before Plot options' renames (plotoptions.py)."""
        p = self._plot
        return dict(title=p['title'], x=p['xlabel'], y=p['ylabel'])

    def curve_names(self):
        """The curves a Plot options rule can style, in order: the spectra, then the fits (mplwidget.data_curves)."""
        return [s['label'] for s in self._plot['spectra']] + [f['name'] for f in self._plot['fits']]

    def scales(self):
        """('linear' or 'log', 'linear' or 'log'): the x and y scales, as matplotlib's get_xscale and get_yscale."""
        p = self._plot
        return ('log' if p['logx'] else 'linear', 'log' if p['logy'] else 'linear')

    def _to_view(self, r):
        out = []
        for (a, b), floor in zip(r, self._floor):
            if floor is not None:
                a, b = (float(np.log10(v)) if v > 0 else None for v in (a, b))
                if a is None or b is None:
                    return None
            out.append((float(a), float(b)))
        return out

    def _set_view(self, r):
        v = self._to_view(r) or self._to_view(self._all)
        self.vb.setRange(xRange=v[0], yRange=v[1], padding=0)

    def view_range(self):
        """((x0, x1), (y0, y1)) shown, in data units (10 ** the view on a log axis), as matplotlib's limits. While a
        drawing waits behind another tab (#415), the view it will show, as matplotlib's limits were set at once even
        when the canvas's drawing waited (#475's final review)."""
        waiting = self._waiting_view()
        if waiting is not None:
            return waiting
        (x0, x1), (y0, y1) = self.vb.viewRange()
        out = []
        for (a, b), floor in zip(((x0, x1), (y0, y1)), self._floor):
            out.append((10.0 ** a, 10.0 ** b) if floor is not None else (float(a), float(b)))
        return tuple(out)

    def _waiting_view(self):
        """The view the drawing waiting to be shown will show (``_apply``'s choice, without drawing), or None when
        nothing waits or it keeps the view shown now."""
        if not self._dirty:
            return None
        req, p = self._view_req, self._plot
        if isinstance(req, (tuple, list)):
            return ((float(req[0][0]), float(req[0][1])), (float(req[1][0]), float(req[1][1])))
        if (req == 'keep' and self._applied is not None
                and (self._applied['logx'], self._applied['logy']) == (p['logx'], p['logy'])):
            return None
        view = data_view(p)
        return self._fixed(view, p, self._options()) if req == 'home' else view

    def set_view_range(self, r):
        """Show ((x0, x1), (y0, y1)) (data units). The program's own change: never reported, but a report still
        pending is sent first (flush_report)."""
        self.flush_report()
        if self._dirty:                       # a drawing waits until the panel is shown (#415): this view is the
            self._view_req = ((float(r[0][0]), float(r[0][1])), (float(r[1][0]), float(r[1][1])))   # one it shows
        self._set_view(r)
        self._settled = self.view_range()

    def user_zoom(self, r, how='box'):
        """What a zoom or pan by the user to ((x0, x1), (y0, y1)) does: shown and reported (view_changed). For tests
        and scripts; the mouse comes here through the view box."""
        self._set_view(r)
        self._user_moved(0, how)

    def home(self):
        self._go(self._home, 'home')

    def show_all(self):
        self._go(self._all, 'all')

    def back(self):
        self.flush_report()
        if not self._history:
            return
        r = self._history.pop()
        self._set_view(r)
        self._settled = self.view_range()
        self._update_buttons()
        self.view_changed.emit(self._settled, 'back')

    def _go(self, r, how):
        self.flush_report()
        self._set_view(r)
        self._moved_to(self.view_range(), how)

    def _moved_to(self, r, how):
        if self._settled is not None and r != self._settled:
            self._history.append(self._settled)
        self._settled = r
        self._update_buttons()
        self.view_changed.emit(r, how)

    def _update_buttons(self):
        self.back_button.setEnabled(bool(self._history))
        if self.save_button is not None:
            self.save_button.setEnabled(bool(self._plot['spectra']))

    def _user_moved(self, k, how):
        """The user moved the view (views.image._TileBox calls this): a 'drag' or 'box' is reported at once, a wheel's
        once it has stopped, a pan in progress ('panning') when it ends (as ImagePanel._user_moved)."""
        r = self.view_range()
        if how == 'wheel':
            self._pending = (r, 'wheel')
            self._wheel.start()
        elif how == 'panning':
            if self._pending is not None and self._pending[1] == 'wheel':
                self.flush_report()
            self._pending = (r, 'drag')
        else:
            if self._pending is not None and self._pending[1] == 'drag':
                self._pending = None
            self.flush_report()
            self._moved_to(r, how)

    def flush_report(self):
        """Send a report still pending (a wheel's, or a pan's in progress) at once."""
        self._wheel.stop()
        self._report()

    def _report(self):
        pending, self._pending = self._pending, None
        if pending is not None:
            self._moved_to(*pending)

    # ---- the mouse
    def nearest(self, x, y):
        """The label of the spectrum drawn nearest the data point (x, y) on screen, within NEAR_PX pixels; ''."""
        if not self._drawn:
            return ''
        (vx0, vx1), (vy0, vy1) = self.vb.viewRange()
        ky = self.vb.height() / (vy1 - vy0) if vy1 > vy0 else 0.0
        xd = float(self._x(np.array([x]))[0])
        yd = float(self._y(np.array([y]))[0])
        best, label = NEAR_PX, ''
        for (dx, dy), s in zip(self._drawn, self._plot['spectra']):
            if not len(dx):
                continue
            i = int(np.clip(np.searchsorted(dx, xd), 1, len(dx) - 1)) if len(dx) > 1 else 0
            for j in {max(i - 1, 0), i}:
                d = abs(dy[j] - yd) * ky
                if np.isfinite(d) and d <= best:
                    best, label = d, s['label']
        return label

    def _mouse(self, pos):
        if self.vb.sceneBoundingRect().contains(pos):
            p = self.vb.mapSceneToView(pos)
            x = 10.0 ** p.x() if self._floor[0] is not None else float(p.x())
            y = 10.0 ** p.y() if self._floor[1] is not None else float(p.y())
            label = self.nearest(x, y)
            self._on_plot = True
            self.readout.setText('x = %.6g, y = %.4g%s' % (x, y, ('   ' + label) if label else ''))
            self.cursor.emit(x, y, label)
            self._show_tip(self.marker_tip_at(pos))
        else:
            self._left()

    def _left(self):
        self._show_tip('')
        if self._on_plot:
            self._on_plot = False
            self.readout.setText('')
            self.cursor.emit(float('nan'), float('nan'), '')

    def _show_tip(self, tip):
        if tip == self.tip_shown:
            return
        self.tip_shown = tip
        if tip:
            QtWidgets.QToolTip.showText(QtGui.QCursor.pos(), tip, self.glw)
        else:
            QtWidgets.QToolTip.hideText()

    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Leave:
            self._left()
        return super().eventFilter(obj, ev)

    # ---- for saving and tests
    def state(self):
        """What is shown, as plain values (views.spectra_save draws a file from it): the spectra and fits with their
        drawn styles, the range lines, the residuals, the line markers (each with 'shown', its label shown), the
        scales, grid and legend as drawn, the texts drawn and shown, the view, Home's view and Show all's, the log
        floors (decades, None on a linear axis), the panel's size in pixels, the base font and the options used."""
        if self._dirty:
            self._apply()
        p = self._plot
        n = len(p['spectra'])
        spectra = [dict(_copied(s), **self._styles[k]) for k, s in enumerate(p['spectra'])]      # copies: the panel
        fits = [dict(_copied(f), **self._styles[n + j]) for j, f in enumerate(p['fits'])]        # is not changed by
        residuals = None if p['residuals'] is None else _copied(p['residuals'])                  # its state
        shown = {id(m): label.isVisible() for _l, label, m in self._marker_items}
        markers = [dict(m, shown=shown.get(id(m), False)) for _l, _t, m in self._marker_items]
        return dict(spectra=spectra, fits=fits, ranges=p['ranges'], residuals=residuals, markers=markers,
                    logx=p['logx'], logy=p['logy'], grid=dict(self._grid_state), legend=dict(self._legend_state),
                    frame=dict(self._frame_state),
                    title=p['title'], xlabel=p['xlabel'], ylabel=p['ylabel'], texts=dict(self._texts),
                    view=self.view_range(), home=self._home, all=self._all, floor=self._floor,
                    detail=n <= DETAIL_MAX, size_px=(self.glw.width(), self.glw.height()), font=self._base_pt,
                    options=dict(self._opts), plot_id=self.plot_id())
