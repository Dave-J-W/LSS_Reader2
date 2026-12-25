"""The reflectivity ROI close-up panel (F71; docs/gui/image_display.md §2.4,
R1-R6). One panel, the same on the Pilatus tab (beside the frame, following
the movie) and on the Reflectivity tab (the Qz list): owner, Q-IMG-7.

What is drawn (display only; no sum is made here):
- the whole frame on a one-tile image panel (views.image.ImagePanel, #465
  plan 2), its view on the signal box, both background boxes and a margin of
  diffuse scattering (``display.roi_region``), with square pixels, on its own
  colour scale from the signal box (``display.roi_limits``), log by default.
  The user may zoom it with the wheel and pan it by dragging: the next frame
  keeps that view while its region is the same;
- the boxes as outlines from ``display.roi_boxes``, which is
  ``TwoDDetector.sumROI``'s arithmetic: the pixels outlined are the pixels
  summed (invariant I38). The boxes before the peak search are dashed
  (owner, Q-IMG-16). The pixels above the count-rate limits are tinted as on
  the frames (``display.saturation_rgba``), the direct beam a white ×;
- on a matplotlib canvas of their own, the column profile (rows of the signal
  box summed) and the row profile (its columns summed), with the boxes shaded
  and the background level netROI subtracts dotted;
- the sums (``display.roi_numbers_text``) and the cues
  (``display.roi_cues``), short on screen, the reasons in tooltips (rule 9).

The window computes what is shown (``MainWindow.pilRoiOf``, ``refRoiShow``)
and calls ``show`` or ``clear``. The profiles' artists are made once and
updated in place, so a movie frame costs one frame on the panel and one
redraw of the small canvas.
"""
import numpy as np
from matplotlib import patheffects
from matplotlib.patches import Rectangle
from matplotlib.ticker import FormatStrFormatter, LogLocator, NullLocator

from lss_core import display
from lss_core import plotstyle as S
from views import addendumtip
from views import plot as V

SIGNAL_COLOUR = 'white'
BG_COLOUR = 'cyan'
# the outlines' black halo, as the error window draws its boxes (the image panel's display.BOX_HALO is its width)
STROKE = [patheffects.withStroke(linewidth=2.8, foreground='black')]
CUE_COLOURS = {'stop': '#b00000', 'warn': '#a05a00', None: '#555555'}

CHECKS_TIP = ('Checks of the boxes on this frame, display only (owner, Q-IMG-7, 2026-11-23): the peak off '
              'centre by more than %d %% of the half-width; more than %g %% of the net intensity on or beyond '
              'the box edge (clipped); a background box %d px or less from the signal box; pixels above the '
              'count-rate limits (F97); the direct beam inside a box; a box that runs off the frame. Position '
              'and clipping are judged only when the net signal is above %g σ.'
              % (round(100 * display.OFF_CENTRE_FRACTION), 100 * display.CLIPPED_FRACTION, display.BG_GAP_PX,
                 display.PEAK_SIGMAS))
# the short words of the two labels, for a host that gives them Addendum entries (``numbers_key``, ``cues_key``)
NUMBERS_SHORT = 'The sums of the boxes outlined, as the reduction makes them.'
CHECKS_SHORT = 'Checks of the boxes on this frame, display only.'

# the profiles' margins, in inches (their tick labels and axis names), whatever the canvas's size
_LEFT, _RIGHT, _BOTTOM, _TOP, _GAP = 0.62, 0.12, 0.40, 0.12, 0.52


def region_view(region):
    """The view ((x0, x1), (y0, y1)) that shows ``region`` (r0, r1, c0, c1) whole on the extent (-0.5,
    columns - 0.5, -0.5, rows - 0.5); the panel's aspect lock pads one axis so that pixels are square."""
    r0, r1, c0, c1 = region
    return (c0 - 0.5, c1 - 0.5), (r0 - 0.5, r1 - 0.5)


class RoiPanel:
    """The close-up: its frame on ``panel`` (a views.image.ImagePanel, one tile) and its two profiles drawn into
    ``canvas`` (a matplotlib FigureCanvas), with the Qt labels ``numbers``, ``cues`` and ``cursor`` and the
    ``logbox`` check box. ``wide``: the profiles side by side when the canvas is wide enough, else stacked (the
    Reflectivity tab's short, wide host); otherwise stacked (the Pilatus tab's side panel, the atlas)."""

    def __init__(self, panel, canvas, numbers, cues, cursor, logbox, wide=False, units_on_panel=True,
                 title_label=None):
        self.panel = panel
        # a QLabel above the panel for the frame's title (the atlas: a title on the plot set the panel's least width,
        # wider than the side, so the colour bar's labels were cut at its right edge); None: the title on the plot
        self.title_label = title_label
        # the frame's units on the panel, a second title line and the colour bar's label (the Pilatus and Reflectivity
        # tabs); False: a one-line title, no bar label, the units the host's to say (the Experiment layout's atlas,
        # where the second line ran over the image and the long bar label over the bar's ticks)
        self.units_on_panel = units_on_panel
        self.canvas = canvas
        self.fig = canvas.figure
        self.numbers, self.cues, self.cursor, self.logbox = numbers, cues, cursor, logbox
        self.wide = wide
        self.art = None
        self.view = None
        self.per_s = False         # #192: the numbers in raw counts per second (the view's 'rates')
        self.numbers_key = None    # the Addendum entries of the sums and the checks labels, when the host has them:
        self.cues_key = None       # then their tooltips are short, with the pointer (the entry holds CHECKS_TIP etc.)
        self._region = None        # the region of the view on show
        self._zoom = None          # (region, view range): the user's last zoom or pan, made on that region
        self._scale = None         # the scale given to the panel (log, vmin, vmax, cmap, units)
        panel.set_tiles(1)
        panel.set_aspect('equal')
        panel.view_changed.connect(self._zoomed)
        panel.cursor.connect(self._image_cursor)
        canvas.mpl_connect('motion_notify_event', self._moved)
        canvas.mpl_connect('resize_event', self._resized)

    def _resized(self, event=None):
        if self.art is not None and self.art['axc'] in self.fig.axes:
            self._place()
            self.canvas.draw_idle()

    # ---- the profiles' artists, made once
    def _build(self):
        fig = self.fig
        fig.clf()
        axc, axr = [fig.add_axes([0.1, 0.1, 0.5, 0.5]) for _ in range(2)]
        lines, levels, spans = {}, {}, {}
        for key, a in (('col', axc), ('row', axr)):
            lines[key] = V.points(a, [], [], None, colour_='k', joined=True, markers=False, drawstyle='steps-mid').lines[0]
            levels[key], = a.plot([], [], ':', color='0.35', lw=S.REF_LW)
            spans[key] = [a.add_patch(Rectangle((0, 0), 1, 1, transform=a.get_xaxis_transform(), ec='none',
                                                fc='0.55' if k == 0 else BG_COLOUR, alpha=0.3, zorder=0))
                          for k in range(3)]
            a.tick_params(labelsize='x-small')
        axc.set_xlabel('column', fontsize='x-small', labelpad=1)
        axr.set_xlabel('row', fontsize='x-small', labelpad=1)
        axc.set_ylabel('Σ rows', fontsize='x-small')
        axr.set_ylabel('Σ columns', fontsize='x-small')
        self.art = {'axc': axc, 'axr': axr, 'lines': lines, 'levels': levels, 'spans': spans, 'yscale': 'linear',
                    'placed': None}
        self._place()

    def _place(self):
        """Positions of the two profiles (figure fractions), filling the canvas with margins of fixed inches.
        Wide: side by side when each is then at least as wide as it is tall, else stacked; tall: stacked (the
        column profile above the row profile)."""
        a = self.art
        w, h = (max(float(v), 1e-3) for v in self.fig.get_size_inches())
        side = self.wide and (w - 2 * (_LEFT + _RIGHT)) / 2.0 >= h - _BOTTOM - _TOP
        if side:
            pw = max((w - 2 * (_LEFT + _RIGHT)) / 2.0, 0.1)
            ph = max(h - _BOTTOM - _TOP, 0.1)
            pos = {'axc': [_LEFT / w, _BOTTOM / h, pw / w, ph / h],
                   'axr': [(2 * _LEFT + _RIGHT + pw) / w, _BOTTOM / h, pw / w, ph / h]}
        else:
            pw = max(w - _LEFT - _RIGHT, 0.1)
            ph = max((h - _BOTTOM - _GAP - _TOP) / 2.0, 0.1)
            pos = {'axc': [_LEFT / w, (_BOTTOM + ph + _GAP) / h, pw / w, ph / h],
                   'axr': [_LEFT / w, _BOTTOM / h, pw / w, ph / h]}
        key = tuple(round(v, 4) for p in (pos['axc'], pos['axr']) for v in p)
        if a['placed'] != key:
            for name, p in pos.items():
                a[name].set_position(p)
            a['placed'] = key

    def _ready(self):
        if self.art is None or self.art['axc'] not in self.fig.axes:
            self._build()
        return self.art

    def _axes_visible(self, on):
        for ax in (self.art['axc'], self.art['axr']):
            ax.set_visible(on)

    # ---- what is shown
    def clear(self, message, tip=''):
        """No close-up: ``message`` on the panel, the profiles hidden, the labels emptied."""
        self._ready()
        self.view = None
        self._zoom = None                  # a pan on the empty panel is not the next region's zoom
        self.panel.clear(message)
        if self.title_label is not None:
            self.title_label.setText('')
        self.panel.set_overlays(0)
        self.panel.set_marks(0, [])
        self._axes_visible(False)
        self.numbers.setText('')
        self.numbers.setToolTip(tip or self.numbers_tip(None))
        self._numbers_keyed(None, tip)
        self.cues.setText('')
        self.cues.setToolTip(CHECKS_TIP)
        self._cues_keyed([])
        self.cursor.setText('')
        self.canvas.draw_idle()

    def show(self, view):
        """Draw ``view`` (a dict made by the window):

        image, error: the frame summed, its errors (2D, same units); region;
        boxes, old (dashed, or None): roi_boxes; direction; sums (8 values,
        or None); cues; title; units; saturated ((soft, hard) or None);
        beam ((row, col) or None); tip: what the numbers are (their
        tooltip); cmap: the colour map (a matplotlib Colormap or its name;
        None: the default)."""
        self._ready()
        self.panel.flush_report()              # a wheel zoom still pending is the user's, on the region shown
        self.view = view
        self._axes_visible(True)
        img = np.asarray(view['image'], dtype=float)
        shape = img.shape
        region = tuple(view['region'])
        log = self.logbox.isChecked()
        vmin, vmax = display.safe_limits(*display.roi_limits(img, view['boxes'], region, log), log)
        cmap = view.get('cmap')
        name = display.map_name(getattr(cmap, 'name', cmap))
        units = view.get('units', '') if self.units_on_panel else ''
        scale = (log, vmin, vmax, name, units)
        if scale != self._scale:               # colours the frame shown again: only when it changes
            self.panel.set_scale(log, vmin, vmax, name, units)
            self._scale = scale
        title = view.get('title', '')
        title = '%s<br>%s' % (title, units) if units else title
        if self.title_label is not None:
            self.title_label.setText(title)
            title = ''
        self.panel.set_frame(0, img, (-0.5, shape[1] - 0.5, -0.5, shape[0] - 0.5), title)
        boxes = self._outlines(view.get('old') or [], shape, True) + self._outlines(view['boxes'], shape, False)
        self.panel.set_overlays(0, boxes=boxes, saturated=self._saturated(view, shape))
        beam = view.get('beam')
        on = beam is not None and -0.5 <= beam[0] <= shape[0] - 0.5 and -0.5 <= beam[1] <= shape[1] - 0.5
        self.panel.set_marks(0, [dict(x=beam[1], y=beam[0], symbol='x', colour='w', size=9)] if on else [])
        if self._zoom is None or self._zoom[0] != region:
            self._zoom = None
            self.panel.set_view_range(region_view(region))
        self._region = region
        self._profiles(view, img, region, log)
        sums = view.get('sums')
        rates = view.get('rates')
        if self.per_s and rates is not None:
            self.numbers.setText(display.roi_numbers_text(rates, ' /s'))
        else:
            self.numbers.setText(display.roi_numbers_text(sums) if sums is not None else '')
        self.numbers.setToolTip(self.numbers_tip(view))
        self._numbers_keyed(view, view.get('tip') or '')
        cues = view.get('cues') or []
        level = 'stop' if any(c['level'] == 'stop' for c in cues) else 'warn' if cues else None
        self.cues.setText(display.roi_cues_text(cues) if cues else 'no cue')
        self.cues.setStyleSheet('color: %s' % CUE_COLOURS[level])
        self.cues.setToolTip('\n\n'.join(c['reason'] for c in cues) + ('\n\n' if cues else '') + CHECKS_TIP)
        self._cues_keyed(cues)
        self.canvas.draw_idle()

    def _numbers_keyed(self, view, tip):
        """With an Addendum entry for the sums label: its short tooltip and the pointer, in place of the long one. The
        short text is the view's own ``tip`` (the live values of this frame: centre, slit, BG offset), else
        NUMBERS_SHORT; the entry holds the constant words."""
        if self.numbers_key:
            addendumtip.tip(self.numbers, tip or NUMBERS_SHORT, self.numbers_key)

    def _cues_keyed(self, cues):
        """With an Addendum entry for the checks label: the reasons of the cues on this frame, then the short words
        and the pointer, in place of CHECKS_TIP."""
        if self.cues_key:
            addendumtip.tip(self.cues, '\n\n'.join([c['reason'] for c in cues] + [CHECKS_SHORT]), self.cues_key)

    def fit(self):
        """Show the region of the close-up on show again (the Fit button), forgetting the user's zoom."""
        self.panel.flush_report()
        self._zoom = None
        if self.view is not None and self._region is not None:
            self.panel.set_view_range(region_view(self._region))

    def _zoomed(self, r, how):
        """The user zoomed or panned the close-up (the panel's view_changed): kept for the region it was made on."""
        if self._region is not None:
            self._zoom = (self._region, r)

    @staticmethod
    def _outlines(boxes, shape, dashed):
        """The panel's boxes for roi_boxes ``boxes`` on a frame of ``shape``: the pixels numpy sums, outlined on the
        extent (-0.5, columns - 0.5, -0.5, rows - 0.5); the first the signal box, the others backgrounds."""
        out = []
        for k, (_, b) in enumerate(boxes):
            on = display.box_on_frame(b, shape)
            if on is None:
                continue
            out.append(dict(rect=(on[2] - 0.5, on[0] - 0.5, on[3] - on[2], on[1] - on[0]),
                            role='signal' if k == 0 else 'bg', dashed=dashed))
        return out

    @staticmethod
    def _saturated(view, shape):
        """The panel's saturation overlay from the view's (soft, hard) masks, or None (none, another shape, or no
        pixel above either limit: no full-frame overlay to build and paint at every movie step, as on the frames)."""
        sat = view.get('saturated')
        if sat is None or sat[0] is None or sat[1] is None or np.shape(sat[0]) != tuple(shape) \
                or np.shape(sat[1]) != tuple(shape):
            return None
        soft, hard = np.asarray(sat[0], bool), np.asarray(sat[1], bool)
        if not (soft.any() or hard.any()):
            return None
        return display.saturation_rgba(soft & ~hard, hard)

    def _profiles(self, view, img, region, log):
        a = self.art
        prof = display.roi_profiles(img, view['boxes'], region)
        sig = display.box_on_frame(view['boxes'][0][1], img.shape)
        sums = view.get('sums')
        level = None
        if sig is not None and sums is not None and len(view['boxes']) > 1:
            level = (float(sums[2]) + float(sums[4])) / 2.0 / ((sig[1] - sig[0]) * (sig[3] - sig[2]))
        scale = 'log' if log else 'linear'
        for key, axis in (('col', a['axc']), ('row', a['axr'])):
            line, lev = a['lines'][key], a['levels'][key]
            if prof is None:
                line.set_data([], [])
                lev.set_data([], [])
                continue
            x, y = (prof[0], prof[1]) if key == 'col' else (prof[2], prof[3])
            line.set_data(x, y)
            n = (sig[1] - sig[0]) if key == 'col' else (sig[3] - sig[2])
            if level is not None:
                lev.set_data([x[0] - 0.5, x[-1] + 0.5], [level * n] * 2)
            else:
                lev.set_data([], [])
            along = 'H' if key == 'col' else 'V'          # the boxes that lie along this profile
            for k, p in enumerate(a['spans'][key]):
                show = k < len(view['boxes']) and (k == 0 or (view.get('direction') == 'H') == (along == 'H'))
                on = display.box_on_frame(view['boxes'][k][1], img.shape) if show else None
                if on is None:
                    p.set_visible(False)
                    continue
                lo, hi = (on[2], on[3]) if key == 'col' else (on[0], on[1])
                p.set_bounds(lo - 0.5, 0, hi - lo, 1)
                p.set_visible(True)
            if a['yscale'] != scale:
                axis.set_yscale(scale)
                if log:                         # few ticks, plain labels: each is a line and a text to lay out
                    axis.yaxis.set_major_locator(LogLocator(numticks=4))
                    axis.yaxis.set_major_formatter(FormatStrFormatter('%.0e'))
                axis.yaxis.set_minor_locator(NullLocator())
            axis.set_xlim(x[0] - 0.5, x[-1] + 0.5)
            yy = np.asarray(y, dtype=float)
            yy = yy[np.isfinite(yy)]
            if log:
                yy = yy[yy > 0]
                if yy.size:
                    axis.set_ylim(yy.min() / 1.5, yy.max() * 1.5)
            elif yy.size:
                lo, hi = min(float(yy.min()), 0.0), float(yy.max())
                pad = 0.05 * (hi - lo) if hi > lo else 1.0
                axis.set_ylim(lo - pad, hi + pad)
        a['yscale'] = scale

    def numbers_tip(self, view):
        tip = ('The sums of the boxes outlined, as the reduction makes them (TwoDDetector.sumROI, netROI): S, the '
               'signal box ± its error; B, the two background boxes; net = S − (B1 + B2)/2 ± its error, and the '
               'error in per cent.')
        if view is not None and view.get('tip'):
            tip += ' ' + view['tip']
        if self.per_s:
            tip += (' Per s (#192): the raw counts in each box divided by the counting time (SPEC Seconds; '
                    'summed over the frames when several), with no monitor and no absorber factor, and the raw '
                    'counts\' own relative errors. That is what saturation and absorber choices are judged by. '
                    'The close-up and its colour bar stay per Monc.')
            if view is not None and view.get('rates') is None:
                tip += ' No counting time is known for this frame, so the numbers stay per Monc.'
        return tip

    # ---- the cursor readout (R6)
    def _image_cursor(self, k, x, y, value):
        """The panel's cursor: 'col, row: value' of the pixel under it, nothing off the frame or off the panel."""
        v = self.view
        if v is None or k != 0 or not (np.isfinite(x) and np.isfinite(y)):
            self.cursor.setText('')
            return
        img = v['image']
        col, row = int(np.floor(x + 0.5)), int(np.floor(y + 0.5))
        if 0 <= row < img.shape[0] and 0 <= col < img.shape[1]:
            self.cursor.setText('col %d, row %d: %.4g' % (col, row, img[row, col]))
        else:
            self.cursor.setText('')

    def _moved(self, event):
        """The profiles' canvas: 'col N: value' or 'row N: value' of the profile under the cursor."""
        v, a = self.view, self.art
        if v is None or a is None or event.inaxes is None or event.xdata is None:
            self.cursor.setText('')
            return
        for key, axis in (('col', a['axc']), ('row', a['axr'])):
            if event.inaxes is axis:
                x, y = a['lines'][key].get_data()
                if len(x):
                    k = int(np.clip(np.floor(event.xdata + 0.5) - x[0], 0, len(x) - 1))
                    self.cursor.setText('%s %d: %.4g' % ('col' if key == 'col' else 'row', x[k], y[k]))
                    return
        self.cursor.setText('')
