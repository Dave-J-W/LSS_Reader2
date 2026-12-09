"""The shared look of the 1D data plots (#465 plan 4; spec Part B): the reflectivity atlas's style, lines 60 % heavier.

The owner, 2026-12-09, on prototypes of the Scans tab, Ref Patch and the Reflectivity tab redrawn in the atlas's
style: "I like your prototypes. Just increase the line weight 60%" (docs/notes/2026-12-09-data-plot-style.md). Every
plot that moves here draws its points, error bars, fits and legend through these functions, so that one change of
look is one change here. They draw with ``ax.errorbar``: the ErrorbarContainers are what Plot options' curve rules
(mplwidget.apply_plot_options), the declutter passes and the tests read, so those keep working unchanged.

- points: filled circles; within one scan a thin line of the same colour joins them where the plot joined them
  before ('o-');
- error bars: thin, without caps, a little transparent; on a log axis the lower end of a bar that would reach zero
  or below stops at a thousandth of its point (atlasplot's clip), instead of running off the axis;
- colours by scan (SCAN_COLOURS, the atlas's eight), in the order the plot gives; a point two scans share (an
  overlap averaged by the patch) is drawn half in each colour.
"""
import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.container import ErrorbarContainer

WEIGHT = 1.6              # the owner's "increase the line weight 60%" of the prototypes (2026-12-09)
MARKER_MS = 3.4           # points (atlasplot's)
MARKER_MEW = 0.4 * WEIGHT
LINE_LW = 0.6 * WEIGHT    # the line joining a scan's points
ERROR_LW = 0.8 * WEIGHT
ERROR_ALPHA = 0.75
LOG_CLIP = 1e-3           # on a log axis a bar's lower end stops at y * LOG_CLIP
FIT_LW = 1.0 * WEIGHT     # fit and model lines
CURVE_LW = 0.5 * WEIGHT   # the atlas's thin grey curve under its points
LEGEND_PT = 6.5
SCAN_COLOURS = ('#2f6fdf', '#d95f02', '#1b9e77', '#7570b3', '#e7298a', '#66a61e', '#e6ab02', '#a6761d')
GREY = '#9aa0a6'          # a curve whose scan is not known
DATASET_COLOURS = ('#1f4e9c', '#c2410c', '#15803d', '#7e22ce', '#be185d', '#4d7c0f', '#a16207', '#0e7490')


def colour(k):
    """The k-th scan colour (0-based), cycling through the eight."""
    return SCAN_COLOURS[int(k) % len(SCAN_COLOURS)]


def lower_error(y, s, log):
    """The length of each bar below its point: ``s``, or on a log axis at most down to ``y * LOG_CLIP``."""
    y = np.asarray(y, float)
    s = np.where(np.isfinite(np.asarray(s, float)), np.asarray(s, float), 0.0)
    if not log:
        return s
    return np.where(y - s > 0, s, np.maximum(y, 0.0) * (1.0 - LOG_CLIP))


def points(ax, x, y, yerr=None, *, k=0, colour_=None, label=None, joined=False, log=False, **kw):
    """One curve: its points, its error bars (``yerr``, or none) and, if ``joined``, the line between them.
    ``k``: its scan colour; ``colour_``: a colour of its own. ``log``: the y axis will be logarithmic. ``kw`` goes to
    ``ax.errorbar`` (``gid``, ``zorder``, ``fillstyle``, ``markerfacecoloralt`` and the like). Returns the
    ErrorbarContainer."""
    c = colour_ if colour_ is not None else colour(k)
    y = np.asarray(y, float)
    err = None
    if yerr is not None:
        s = np.where(np.isfinite(np.asarray(yerr, float)), np.asarray(yerr, float), 0.0)
        lo = np.nan_to_num(lower_error(y, s, log), nan=0.0)
        err = np.vstack([np.maximum(lo, 0.0), s])
    style = dict(fmt='o-' if joined else 'o', ms=MARKER_MS, mew=MARKER_MEW, mfc=c, mec=c, color=c, lw=LINE_LW,
                 elinewidth=ERROR_LW, ecolor=to_rgba(c, ERROR_ALPHA), capsize=0)
    style.update(kw)
    return ax.errorbar(x, y, err, label=label, **style)


def scans_of(q, per_scan, tol=None):
    """For each value of ``q``, the scans (keys of ``per_scan``, a dict scan -> its q values) that have a point
    there, in key order: () for none, (s,) for one, (s, t) where two scans overlap. ``tol``: how close counts as the
    same point, by default a thousandth of the smallest spacing of any scan (or 1e-9)."""
    q = np.asarray(q, float)
    if tol is None:
        steps = [np.min(np.diff(np.unique(v))) for v in per_scan.values() if len(np.unique(v)) > 1]
        tol = 1e-3 * min(steps) if steps else 1e-9
    out = []
    for v in q:
        out.append(tuple(s for s, qs in per_scan.items() if len(qs) and np.min(np.abs(np.asarray(qs, float) - v)) <= tol))
    return out


def by_scan(ax, x, y, yerr, scans, order, *, label=None, log=False, **kw):
    """One result drawn by the scan each point came from (the atlas's colours): ``scans`` gives each point's scans
    (``scans_of``), ``order`` the scans' order, whose k-th colour is ``colour(k)``. A point of two scans is drawn half
    in each colour and has no legend entry of its own. Points of no known scan, among others, are drawn in GREY,
    labelled '<label> no scan'; with no scan known for any point, the result is one curve in colour 0, labelled
    ``label`` (a result that has no scans to tell apart). A point in the overlap of three scans is drawn as its
    first two. Returns the containers, in the order drawn."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    e = None if yerr is None else np.asarray(yerr, float)
    if not any(scans):
        return [points(ax, x, y, e, k=0, label=label, log=log, **kw)]
    groups = {}
    for i, s in enumerate(scans):
        groups.setdefault(tuple(s[:2]), []).append(i)
    out = []
    pos = {s: k for k, s in enumerate(order)}
    for key in sorted(groups, key=lambda t: ([pos.get(s, len(order)) for s in t] or [len(order) + 1], len(t))):
        idx = np.array(groups[key], int)
        name = 'S# ' + ', '.join(str(s) for s in key) if key else 'no scan'
        lab = name if label is None else '%s %s' % (label, name)
        extra = dict(kw)
        k0 = pos.get(key[0], len(order)) if key else len(order)
        if len(key) > 1:
            extra.update(fillstyle='left', markerfacecoloralt=colour(pos.get(key[1], len(order))), mec='#333333')
            lab = '_' + lab
        if not key:
            extra['colour_'] = GREY
        out.append(points(ax, x[idx], y[idx], None if e is None else e[idx], k=k0, label=lab, log=log, **extra))
    return out


def fit_line(ax, x, y, *, colour_='k', ls='--', label=None, **kw):
    """A fit or model line, ``FIT_LW`` wide."""
    line, = ax.plot(x, y, ls=ls, color=colour_, lw=FIT_LW, label=label, **kw)
    return line


def legend(ax, loc=None):
    """The plots' legend: no frame, one marker per entry, LEGEND_PT points. ``loc`` as matplotlib's (None: best)."""
    handles, labels = ax.get_legend_handles_labels()
    data = [i for i, h in enumerate(handles) if isinstance(h, ErrorbarContainer)]   # matplotlib lists these last
    order = data + [i for i in range(len(handles)) if i not in data]             # data first, then fits and models
    return ax.legend([handles[i] for i in order], [labels[i] for i in order], loc=loc if loc is not None else 'best',
                     frameon=False, scatterpoints=1, numpoints=1, fontsize=LEGEND_PT)
