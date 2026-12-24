"""An image panel's frames saved to a file with matplotlib (#465): what the panel shows, drawn offscreen.

Screens are pyqtgraph; files stay matplotlib (the house style). ``figure_for(state)`` makes the figure from
``ImagePanel.state()``; ``save_image(state, path, dpi)`` writes it.
"""
import matplotlib
from matplotlib import patheffects
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LogNorm, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from lss_core import display


def colours_of(state):
    """(colour map, norm) of the panel's ``state``: its map with the bad colour the lowest, as on screen, and its
    log or linear scale."""
    s = state['scale']
    cm = matplotlib.colormaps[display.map_name(s['cmap'])]
    cm = cm.with_extremes(bad=cm(0.0))
    norm = LogNorm(vmin=s['vmin'], vmax=s['vmax']) if s['log'] else Normalize(vmin=s['vmin'], vmax=s['vmax'])
    return cm, norm


def draw_tile(ax, f, state, cm=None, norm=None):
    """One tile ``f`` of the panel's ``state`` (an entry of state['frames']) drawn onto ``ax`` as figure_for draws
    it: the frame, its overlays, the band, its view, title, axis names and note. Returns the frame's AxesImage, or
    None (the axes switched off) for a tile without a frame. Also for a host that lays other plots beside the
    panel's map (views.gid_result)."""
    if cm is None or norm is None:
        cm, norm = colours_of(state)
    halo = [patheffects.withStroke(linewidth=display.BOX_HALO, foreground='black')]
    band = state.get('band')
    if f['data'] is None:
        ax.set_axis_off()
        return None
    im = ax.imshow(f['data'], extent=f['extent'], origin='lower', interpolation=state['interpolation'],
                   cmap=cm, norm=norm, aspect=state['aspect'], zorder=display.Z['frame'])
    if f.get('saturated') is not None:
        ax.imshow(f['saturated'], extent=f['extent'], origin='lower', interpolation=state['interpolation'],
                  aspect=state['aspect'], zorder=display.Z['saturation'])
    for x0, y0, x1, y1 in f.get('lines', ()):
        ax.plot([x0, x1], [y0, y1], 'w--', linewidth=display.LINE_WIDTH, zorder=display.Z['line'])
    for b in f.get('boxes', ()):
        x, y, w, h = b['rect']
        ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=display.BOX_COLOURS.get(b['role'], 'white'),
                               lw=display.BOX_WIDTH, ls='--' if b['dashed'] else '-', zorder=display.Z['box'],
                               path_effects=halo))
    for m in f.get('marks', ()):
        ax.plot([m['x']], [m['y']], ls='', marker=m['symbol'], color=m['colour'], mfc='none',
                ms=m['size'], mew=display.MARK_WIDTH, zorder=display.Z['mark'],
                path_effects=[patheffects.withStroke(linewidth=display.MARK_HALO, foreground='black')])
    for c in f.get('curves', ()):
        ax.plot(c['x'], c['y'], color=c['colour'], ls='--' if c['dashed'] else '-', lw=display.LINE_WIDTH,
                zorder=display.Z['curve'])
    for s in f.get('shades', ()):
        span = ax.axvspan if s['orientation'] == 'vertical' else ax.axhspan
        span(s['lo'], s['hi'], color=s['colour'], alpha=s['alpha'], lw=0, zorder=display.Z['shade'])
    for s in f.get('texts', ()):
        ax_, ay = s['anchor']
        ax.text(s['x'], s['y'], s['text'], color=s['colour'], fontsize='small', zorder=display.Z['text'],
                ha='left' if ax_ < 0.25 else 'right' if ax_ > 0.75 else 'center',
                va='top' if ay < 0.25 else 'bottom' if ay > 0.75 else 'center',
                bbox=dict(boxstyle='square,pad=0.2', fc=(0, 0, 0, 0.6), ec='none'))
    if band is not None:
        across_x = state.get('band_axis') == 'x'              # 2026-12-23: a vertical band, in x units
        span, line = (ax.axvspan, ax.axvline) if across_x else (ax.axhspan, ax.axhline)
        span(band[0], band[1], color='w', alpha=display.BAND_ALPHA, lw=0, zorder=display.Z['band'])
        for v in band:
            line(v, color='w', ls='--', lw=display.LINE_WIDTH, zorder=display.Z['band'])
    (vx0, vx1), (vy0, vy1) = f['view']
    ax.set_xlim(vx0, vx1)
    ax.set_ylim(vy0, vy1)
    ax.set_title(f.get('title', ''), fontsize='small')
    ax.set_xlabel(f.get('xlabel', ''))
    ax.set_ylabel(f.get('ylabel', ''))
    if f.get('note'):
        ax.text(0.02, 0.97, f['note'], transform=ax.transAxes, ha='left', va='top', fontsize='small',
                color='white', zorder=display.Z['note'],
                bbox=dict(boxstyle='round,pad=0.2', fc=display.NOTE_RGBA, ec='none'))
    return im


def figure_for(state, size=(8.0, 4.5)):
    """A matplotlib Figure of the panel's ``state``: the same tiles, values, extents, scale, colour map (its bad
    colour the lowest, as on screen), titles, axis names, boxes, lines and saturation overlays, stacked as on
    screen (display.Z); also the marks, texts, curves, shades and the band, the interpolation the state names,
    no colour bar when the panel has none, and, for a cleared panel, its message in grey at the centre."""
    s = state['scale']
    cm, norm = colours_of(state)
    fig = Figure(figsize=size, layout='constrained')
    FigureCanvasAgg(fig)
    n = int(state['tiles'])
    rows, cols = display.tile_grid(n)
    axs = [fig.add_subplot(rows, cols, k + 1) for k in range(n)]
    im = None
    for ax, f in zip(axs, state['frames']):
        drawn = draw_tile(ax, f, state, cm, norm)
        im = drawn if drawn is not None else im
    if state.get('message'):
        fig.text(0.5, 0.5, state['message'], ha='center', va='center', color='0.5', wrap=True)
    if im is not None and state.get('colorbar', True):
        bar = fig.colorbar(im, ax=axs, format='%.1e')
        bar.set_label(s.get('unit', ''))
    if state.get('title'):
        fig.suptitle(state['title'], fontsize='medium')
    return fig


def save_image(state, path, dpi=150):
    """The panel's ``state`` written to ``path`` (its type from the extension) at ``dpi``."""
    figure_for(state).savefig(path, dpi=dpi)
