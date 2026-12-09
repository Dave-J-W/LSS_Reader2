"""The MCA spectra panel's picture as a file (#475): matplotlib draws it again from ``SpectraPanel.state()``.

The calls are the ones the matplotlib canvas made before #475 (mplwidget.errorbars, mplwidget.line_markers and
declutter_line_markers, lss_core.residuals, the legend, mplwidget.apply_plot_options), so a PNG, PDF or SVG looks as
the toolbar's Save made it, at the canvas's 100 dpi. It shows what the screen shows now: the view, the spectra's styles
(markers up to views.spectra.DETAIL_MAX spectra; 2 px lines up to WIDE_MAX, 1 px above; 1.5 pt lines up to
DETAIL_MAX before #552), the legend (collapsed above
DETAIL_MAX), the range lines across the whole height, and Plot options' fonts, ticks and renames. Two things differ
from before on purpose: the title stands above the residual strip (it overlapped the strip, MEASURED), and above
DETAIL_MAX spectra the file has no markers (a PDF of 100 spectra took 19.8 s with them, #475)."""
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

import mplwidget
from lss_core import residuals

DPI = 100                 # the canvas's figure.dpi; the toolbar's Save wrote at savefig.dpi 'figure' (MEASURED)
DEFAULT_IN = (6.4, 4.8)   # matplotlib's figure size, for a panel too small to measure (a window not laid out)
_NO = (None, '', 'None', 'none')


def figure_for(state):
    """A matplotlib Figure (Agg) of ``state`` (SpectraPanel.state()), the panel's size at DPI."""
    w, h = state.get('size_px') or (0, 0)
    size = (w / float(DPI), h / float(DPI)) if w >= 200 and h >= 150 else DEFAULT_IN
    fig = Figure(figsize=size, dpi=DPI)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    for s in state['spectra']:
        line, bars = mplwidget.errorbars(ax, s['x'], s['y'], s['e'], fmt='-', label=s['label'] or None)
        line.set_color(s['colour'])
        line.set_linewidth(s['width'])
        line.set_linestyle(s['style'])
        line.set_marker(s['marker'] if s['marker'] not in _NO else 'None')
        line.set_markersize(s['size'])
        bars.set_color(s['colour'])
        bars.set_linewidth(s['width'])
    for f in state['fits']:
        line, = ax.plot(f['x'], f['y'], color=f['colour'], linestyle=f['style'], linewidth=f['width'],
                        marker=f['marker'] if f['marker'] not in _NO else 'None', markersize=f['size'],
                        label=f['name'] if (f['legend'] and f['name']) else '_nolegend_', zorder=f['z'])
        line._lss_name = f['name']          # named for Plot options' curve rules, as the canvas's fits were
    if state['ranges'] is not None:
        for x in state['ranges'][:2]:
            ax.axvline(x, color='k')        # across the whole height, as on screen
    if state['logx']:
        ax.set_xscale('log')
    if state['logy']:
        ax.set_yscale('log')
    ax.set_title(state['title'])
    ax.set_xlabel(state['xlabel'])
    ax.set_ylabel(state['ylabel'])
    g = state['grid']
    if g['shown']:
        ax.grid(True, which='major', color=g['colour'], linestyle=g['style'], linewidth=0.8)
        if g['minor']:
            ax.minorticks_on()
            ax.grid(True, which='minor', color=g['colour'], linestyle=g['style'], alpha=0.35, linewidth=0.5)
    leg = state['legend']
    if leg['shown']:
        handles = [Line2D([], [], linestyle='None', marker='None') if e['colour'] is None else
                   Line2D([], [], color=e['colour'], linewidth=e['width'], linestyle=e['style'],
                          marker=e['marker'] if e['marker'] not in _NO else 'None', markersize=e['size'])
                   for e in leg['entries']]
        ax.legend(handles, [e['label'] for e in leg['entries']], loc=leg['loc'], frameon=leg['frame'], numpoints=1)
    rax = None
    if state['residuals'] is not None:
        r = np.asarray(state['residuals']['r'], float)
        rax = residuals.panel(ax, True)
        residuals.draw(rax, state['residuals']['x'], r, np.zeros(len(r)), np.ones(len(r)), color='r')
    opts = dict(state.get('options') or {}, legend=mplwidget.AS_DRAWN, grid=mplwidget.AS_DRAWN)
    mplwidget.apply_plot_options(fig, opts, state['plot_id'].rsplit(':', 1)[0])   # fonts, ticks, renames, rules
    if rax is not None and ax.title.get_visible() and ax.get_title():
        rax.set_title(ax.get_title(), fontsize=ax.title.get_fontsize())         # above the pair (drawFitResiduals)
        ax.set_title('')
    (x0, x1), (y0, y1) = state['view']
    ax.set_xlim(x0, x1)                     # the view on screen, after any fixed range the options set
    ax.set_ylim(y0, y1)
    markers = [dict(energy=m['energy'], label=m['label'], kind=m['kind'], tip=m.get('tip', ''))
               for m in state['markers']]
    if markers:
        mplwidget.line_markers(ax, markers)
        fig.draw_without_rendering()
        mplwidget.declutter_line_markers(fig)
    return fig


def save_spectra(state, path, dpi=DPI):
    """Write ``state`` to ``path`` (PNG, PDF or SVG by its extension) at ``dpi``."""
    figure_for(state).savefig(path, dpi=dpi)
