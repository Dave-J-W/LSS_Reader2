"""The burn test's views in the window (#302, the owner, 2026-11-30): "make it a full-fledged tab ... show how the
raw data is processed into the burn test results (the GID fitting is completely hidden to the user and that is
not acceptable) ... show the graph and draw the points as the fits come in."

- ``LiveTrends``: the trend panels drawn before the fits are done, each frame's values added as its fit comes in
  (``lss_core.burn``'s progress callback), the curves when the trends are done; the final figure is then
  ``lss_core.burn.plot``'s, as before.
- ``draw_frame_fit``: one frame's line cut with the fit the burn test made of it (the peak, the shoulder and
  the straight background of the 'separated' reading, or the stretched shape), the window fitted shaded.
- ``FrameFitsPage``: the burn tab's "Frame fits" page: any frame of the burn, with a slider, and its values.
- ``draw_scatter``: the Trends tab's lower panel (#716): one quantity's residuals from sliding 6-frame lines, with
  their counting errors, and the pooled χ²/dof against counting.
"""
import numpy as np
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider

from lss_core import burn as burnmod
from views import plot as V

QUANTITIES = {'gid': ('intensity', 'centre', 'fwhm'), 'reflectivity': ('intensity',)}
LIVE_HPAD = 0.02          # inches between the stacked panels (constrained layout): little white space (#302)


def tight_stack(fig):
    """The constrained layout with little room between stacked panels (the owner: 'Don't waste so much white
    space vertically in-between the burn test GID result subaxes')."""
    try:
        fig.set_layout_engine('constrained', h_pad=LIVE_HPAD, hspace=0.0, w_pad=0.04)
    except Exception:
        fig.subplots_adjust(left=0.1, right=0.97, top=0.92, bottom=0.09, hspace=0.05)


def free_text(fig, column=0.21):
    """Text in a panel without axes (the burn plot's summary to the right) left out of the layout, and made small
    enough to fit the figure's height and its column (``column``: the fraction of the width it may take): a long
    summary made the constrained layout give up ("axes sizes collapsed"), which cut off the time axis's label,
    and then ran off the figure."""
    H = fig.get_figheight() * 72.0
    W = fig.get_figwidth() * 72.0 * column
    for ax in fig.axes:
        if not ax.axison:
            for t in ax.texts:
                t.set_in_layout(False)
                if t.get_gid() == burnmod.SUMMARY_GID:        # #432: the burn summary sizes its own lines
                    continue
                lines = t.get_text().split('\n')
                n, longest = len(lines), max((len(x) for x in lines), default=1)
                fs = min(t.get_fontsize(), 0.8 * H / (1.25 * max(n, 1)), W / (0.62 * max(longest, 1)))   # room for the title
                t.set_fontsize(max(fs, 5.0))


def wrap_labels(fig, width=14):
    """Y labels (and the right axes' labels) longer than ``width`` characters on two lines, broken at the space
    nearest the middle: stacked panels close together leave little height for a rotated label (#302: their
    labels overlapped once the white space between the panels went)."""
    def wrap(text):
        if len(text) <= width or '\n' in text or ' ' not in text:
            return text
        mid = len(text) // 2
        cut = min((i for i, c in enumerate(text) if c == ' '), key=lambda i: abs(i - mid))
        return text[:cut] + '\n' + text[cut + 1:]
    for ax in fig.axes:
        lab = ax.yaxis.label
        t = lab.get_text()
        if t:
            lab.set_text(wrap(t))
        for child in getattr(ax, 'child_axes', []):          # secondary_yaxis: % of t = 0, shift % of FWHM
            cl = child.yaxis.label
            if cl.get_text():
                cl.set_text(wrap(cl.get_text()))


class LiveTrends:
    """Panels for a burn being measured: ``start`` with the frames' x (time or dose) and kind, ``points`` with
    the values so far, ``trend`` with a quantity's comparison (its best model drawn)."""

    def __init__(self, fig, fontsize=None):
        self.fig = fig
        self.fontsize = fontsize
        self.axes = {}
        self.x = None
        self.kind = None

    def start(self, res, title=''):
        fig = self.fig
        fig.clf()
        self.kind, self.x = res.kind, np.asarray(res.x, float)
        qs = QUANTITIES.get(res.kind, ('intensity',))
        self.axes = {}
        first = None
        for k, q in enumerate(qs):
            ax = fig.add_subplot(len(qs), 1, k + 1, sharex=first)
            first = first or ax
            col = burnmod.COLOURS[q]
            ax.set_ylabel(burnmod.UNITS[res.kind].get(q, q), color=col, fontsize=self.fontsize)
            ax.tick_params(axis='y', colors=col)
            if k < len(qs) - 1:
                ax.tick_params(axis='x', labelbottom=False)
            self.axes[q] = ax
        span = float(np.nanmax(self.x)) if self.x.size and np.any(np.isfinite(self.x)) else 1.0
        first.set_xlim(-0.02 * span, 1.02 * span)
        last = self.axes[qs[-1]]
        if res.axis == 'dose':
            last.set_xlabel('Dose since the first frame (%s)' % res.dose_unit, fontsize=self.fontsize)
        else:
            last.set_xlabel('Time %s (s)' % ('under the beam' if res.time == 'exposure' else 'by the clock'),
                            fontsize=self.fontsize)
        first.set_title(title + ('  ·  measuring %d frames…' % len(self.x)), fontsize=self.fontsize, loc='left')
        try:                       # a fixed layout while measuring: the constrained one costs ~0.1 s a draw
            fig.set_layout_engine('none')
        except Exception:
            pass
        fig.subplots_adjust(left=0.1, right=0.97, top=0.93, bottom=0.1, hspace=0.06)
        wrap_labels(fig)
        self.done = 0

    def points(self, values):
        """The values so far: {quantity: (y list, sigma list)}, frame by frame in order."""
        for q, ax in self.axes.items():
            if q not in values:
                continue
            y, s = (np.asarray(v, float) for v in values[q])
            n = len(y)
            for art in list(ax.lines) + list(ax.collections):
                if getattr(art, '_lss_live', False):
                    art.remove()
            eb = V.points(ax, self.x[:n], y, s, colour_=burnmod.COLOURS[q])           # the quantity's colour
            for art in (eb.lines[0],) + tuple(eb.lines[1]) + tuple(eb.lines[2]):
                art._lss_live = True
            good = y[np.isfinite(y)]
            if good.size:
                lo, hi = float(good.min()), float(good.max())
                pad = 0.08 * (hi - lo) if hi > lo else (abs(hi) * 0.05 or 1.0)
                ax.set_ylim(lo - pad, hi + pad)
            self.done = n
        ax0 = next(iter(self.axes.values()), None)
        if ax0 is not None and self.x is not None:
            t = ax0.get_title(loc='left').split('  ·  ')[0]
            ax0.set_title('%s  ·  %d of %d frames fitted' % (t, self.done, len(self.x)), fontsize=self.fontsize,
                          loc='left')

    def trend(self, quantity, comparison):
        """A quantity's trends are done: its best (or chosen) model drawn over its points."""
        ax = self.axes.get(quantity)
        if ax is None or comparison is None:
            return
        best = getattr(comparison, 'chosen', '') or comparison.best
        f = comparison.fits.get(best)
        if f is None or not f.ok:
            return
        tt = np.linspace(0, float(np.nanmax(self.x)), 200)
        V.fit_line(ax, tt, f(tt), colour_=burnmod.COLOURS[quantity], ls='-')


SCATTER_COLOURS = ('#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b')   # neighbouring windows differ
SCATTER_SPREAD = 0.5      # the entries of one frame side by side over this fraction of the frame spacing


def scatter_quantities(res):
    """The quantities of a burn whose scatter can be drawn, in the trend panels' order, then the rest."""
    first = [q for q in ('intensity', 'centre', 'fwhm', 'shoulder') if q in res.values]
    return first + [q for q in res.values if q not in first]


def draw_scatter(fig, res, quantity, fontsize=None):
    """#716 (the owner, 2026-12-16: "the residuals of every 6-point linear fit plotted, with the counting uncertainty
    as an error bar on each point"): ``res.block_residuals(quantity)`` drawn on ``fig``, one panel. Every
    (window, frame) entry at its frame's time, the entries of one frame side by side in the order of their windows
    and coloured by window; each with its counting σ as the error bar; a zero line; the pooled χ²/dof against what
    counting alone gives, in the legend. Returns (axes, BlockResiduals), or (None, None) when the burn has no
    values of ``quantity``."""
    from matplotlib.colors import to_rgba
    from matplotlib.lines import Line2D
    from lss_core import plotstyle as S
    fig.clf()
    if quantity not in res.values:
        return None, None
    br = res.block_residuals(quantity)
    fs = burnmod._sizes(fontsize)
    ax = fig.add_subplot(111)
    ax.axhline(0.0, color='0.4', lw=S.REF_LW)
    if br.t.size:
        start = {w: br.index[br.window == w].min() for w in np.unique(br.window)}
        pos = br.index - np.array([start[w] for w in br.window])          # the frame's place in its window
        dt = np.diff(np.unique(br.t))
        step = float(np.median(dt)) if dt.size else 1.0
        x = br.t + (pos - (br.n - 1) / 2.0) * SCATTER_SPREAD * step / max(br.n, 1)
        for w in np.unique(br.window):
            k = br.window == w
            col = SCATTER_COLOURS[int(w) % len(SCATTER_COLOURS)]
            ax.errorbar(x[k], br.residual[k], br.sigma[k], fmt='o', color=col, mfc=col, mec=col, ms=0.8 * S.MARKER_MS,
                        mew=S.MARKER_MEW, elinewidth=S.ERROR_LW, ecolor=to_rgba(col, 0.5 * S.ERROR_ALPHA), capsize=0)
    label = burnmod.LABELS.get(quantity, quantity)
    ax.set_ylabel('%s − its line' % burnmod.UNITS.get(res.kind, {}).get(quantity, label), fontsize=fs['axis'])
    ax.set_xlabel('Time %s (s)' % ('under the beam' if res.time == 'exposure' else 'by the clock'), fontsize=fs['axis'])
    ax.tick_params(labelsize=fs['tick'])
    text = '%s: %s' % (label, br.summary())
    if br.notes:
        text += '\n' + '; '.join(br.notes)
    handle = Line2D([], [], color='0.3', marker='o', ls='', ms=0.8 * S.MARKER_MS)
    ax.legend(handles=[handle], labels=[text], fontsize=fs['legend'], frameon=False, loc='lower left',
              bbox_to_anchor=(0.0, 1.0), handletextpad=0.3)
    return ax, br


def draw_frame_fit(ax, profile, reference, detail, title='', fontsize=None, legend=True):
    """One frame's line cut (Qxy, I, σ) with the burn test's fit of it, the window fitted shaded. Returns the
    χ²/dof of the fit (nan when none)."""
    p = np.asarray(profile, float)
    V.points(ax, p[:, 0], p[:, 1], p[:, 2], colour_='0.25', label='line cut', zorder=2)
    chi = float('nan')
    if reference is not None:
        lo, hi = reference.get('window', (None, None))
        if lo is not None:
            ax.axvspan(lo, hi, color='#257de0', alpha=0.08, lw=0, label='window fitted', zorder=0)
        if detail is not None:
            chi = float(detail.get('chi2_dof', float('nan')))
            xx = np.linspace(float(reference['x'][0]), float(reference['x'][-1]), 400)
            m = burnmod.frame_model(reference, detail, xx)
            if isinstance(m, tuple):
                total, (peak, sh, back) = m
                parts = [V.fit_line(ax, xx, back, colour_='0.45', ls=':', label='background', zorder=3)]
                if np.any(sh != 0):
                    parts.append(V.fit_line(ax, xx, sh + back, colour_='#f47230', ls='--', label='shoulder', zorder=3))
                parts.append(V.fit_line(ax, xx, peak + back, colour_='#00b894', ls='-', label='peak', zorder=3))
                for part in parts:                          # the components thinner than the total
                    part.set_linewidth(0.6 * V.FIT_LW)
                V.fit_line(ax, xx, total, colour_='#d62728', ls='-', label='fit', zorder=4)
            elif m is not None:
                V.fit_line(ax, xx, m, colour_='#d62728', ls='-', label='fit', zorder=4)
            elif detail.get('result') is not None:            # the 'fit' estimator: lss_core.fitcore.peaks' result
                r = detail['result']
                try:
                    V.fit_line(ax, r.x, r.fit, colour_='#d62728', ls='-', label='fit', zorder=4)
                except AttributeError:
                    pass
            if not detail.get('ok', False):
                ax.text(0.5, 0.5, 'fit failed: %s' % detail.get('message', ''), transform=ax.transAxes,
                        ha='center', color='#a40000', fontsize=fontsize)
    ax.set_xlabel('$Q_{xy}$ (Å$^{-1}$)', fontsize=fontsize)
    ax.set_ylabel('I / Monc', fontsize=fontsize)
    head = title + ('   χ²/dof %.2f' % chi if chi == chi else '')
    ax.set_title(head, fontsize=fontsize, loc='left')
    if legend:
        leg = V.legend(ax, loc='upper right')
        for t in leg.get_texts():
            t.set_fontsize(0.8 * fontsize if fontsize else 'small')
    return chi


# #431: the first and the last frame on one axis, each in its colour (the fit a darker line of the same hue)
FIRST_LAST_COLOURS = (('#2f6db5', '#163d6b'), ('#d0632a', '#8a3510'))


def draw_first_last(ax, profiles, reference, details, tags, title='', fontsize=None, legend=True):
    """The line cuts of two frames (the first and the last of a burn) on one axis, so that they compare at a
    glance (#431, the owner, 2026-12-03: "compare the first and last frames on the same axis"): points with their
    errors, and the burn test's fit of each (its total curve), the window fitted shaded once. ``tags``: a name for
    each ('first frame, pt 1'). Returns the two χ²/dof (nan when none)."""
    chis = []
    if reference is not None and reference.get('window', (None, None))[0] is not None:
        lo, hi = reference['window']
        ax.axvspan(lo, hi, color='#257de0', alpha=0.08, lw=0, label='window fitted', zorder=0)
    for prof, det, tag, (c, cfit) in zip(profiles, details, tags, FIRST_LAST_COLOURS):
        p = np.asarray(prof, float)
        V.points(ax, p[:, 0], p[:, 1], p[:, 2], colour_=c, label=tag, zorder=2)          # first or last is the colour
        chi = float('nan')
        if reference is not None and det is not None:
            chi = float(det.get('chi2_dof', float('nan')))
            xx = np.linspace(float(reference['x'][0]), float(reference['x'][-1]), 400)
            m = burnmod.frame_model(reference, det, xx)
            curve = m[0] if isinstance(m, tuple) else m
            if curve is None and det.get('result') is not None:          # the 'fit' estimator
                r = det['result']
                xx, curve = getattr(r, 'x', None), getattr(r, 'fit', None)
            if curve is not None and xx is not None:
                V.fit_line(ax, xx, curve, colour_=cfit, ls='-', zorder=4,
                           label='fit' + (', χ²/dof %.2f' % chi if chi == chi else ''))
        chis.append(chi)
    ax.set_xlabel('$Q_{xy}$ (Å$^{-1}$)', fontsize=fontsize)
    ax.set_ylabel('I / Monc', fontsize=fontsize)
    head = title + ''.join('   %s χ²/dof %.2f' % (w, x) for w, x in zip(('first', 'last'), chis) if x == x)
    ax.set_title(head, fontsize=fontsize, loc='left')
    if legend:
        leg = V.legend(ax, loc='upper right')
        for t in leg.get_texts():
            t.set_fontsize(0.8 * fontsize if fontsize else 'small')
    return chis


class FrameFitsPage(QWidget):
    """The burn tab's "Frame fits" page: each frame's line cut and the fit the burn test made of it (GID), its
    values beside; a slider runs through the frames."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from mplwidget import MplWidget
        self.setObjectName('burnFrameFitsPage')
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setObjectName('burnFrameSlider')
        self.slider.setToolTip('Choose the frame whose line cut and fit are shown. Every frame of the burn is '
                               'fitted the same way; the trends are made of these values')
        self.label = QLabel('', self)
        self.label.setObjectName('burnFrameLabel')
        top.addWidget(QLabel('Frame', self))
        top.addWidget(self.slider, 1)
        top.addWidget(self.label)
        lay.addLayout(top)
        self.plot = MplWidget(self)
        self.plot.setObjectName('burnFramePlotWidget')
        lay.addWidget(self.plot, 1)
        self.values = QLabel('', self)
        self.values.setObjectName('burnFrameValuesLabel')
        self.values.setWordWrap(True)
        lay.addWidget(self.values)
        self.res = None
        self.slider.valueChanged.connect(self.show_frame)

    def set_result(self, res):
        self.res = res
        n = len(res.profiles) if res is not None and res.profiles else 0
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(n - 1, 0))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.slider.setEnabled(n > 1)
        self.show_frame(0)

    def show_frame(self, k):
        fig = self.plot.canvas.fig
        fig.clf()
        res = self.res
        if res is None or not res.profiles:
            ax = fig.add_subplot(111)
            ax.axis('off')
            ax.text(0.5, 0.5, 'A reflectivity burn: each frame\'s value is the reflected intensity of the Ref Patch '
                              'boxes (signal less the side boxes, per Monc); there is no line cut to fit.'
                    if res is not None else 'No burn test analysed yet.',
                    ha='center', va='center', wrap=True, transform=ax.transAxes)
            self.label.setText('')
            self.values.setText('')
            self.plot.canvas.draw()
            return
        k = int(min(max(k, 0), len(res.profiles) - 1))
        ax = fig.add_subplot(111)
        detail = res.frame_fits[k] if k < len(res.frame_fits) else None
        draw_frame_fit(ax, res.profiles[k], res.reference, detail,
                       'S# %d pt %d · t %.4g' % (res.scan, res.points[k], res.x[k]))
        tight_stack(fig)
        self.label.setText('%d / %d' % (k + 1, len(res.profiles)))
        parts = []
        for q in ('intensity', 'centre', 'fwhm', 'shoulder'):
            if q in res.values:
                y, s = res.values[q]
                parts.append('%s %.5g ± %.2g' % (burnmod.LABELS.get(q, q), y[k], s[k]))
        est = burnmod.ESTIMATOR_NAMES.get(burnmod.canonical(res.reference.get('estimator', '')), '')
        self.values.setText('  ·  '.join(parts) + ('   (reading: %s; rows %d–%d summed)' % (est, *res.rows)
                                                   if res.rows else ''))
        self.plot.canvas.draw()
