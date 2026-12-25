"""The reflectivity atlas, drawn (#449; design: docs/superpowers/specs/2026-12-04-reflectivity-atlas-design.md).

``draw(fig, atlas, style)`` draws an ``lss_core.atlas.Atlas`` (or a list of them, the comparison view) into a
matplotlib Figure and returns the ``Picks`` that map a clicked artist to its point or join. Matplotlib only: the
expgui widget (``expgui/atlas.py``) and scripts draw the same figure.

Layers, each set by the ``Style`` (two presets, ``DETAIL`` and ``COMPARE``; any layer can be ticked on in either):

- the points, coloured by the scan they came from (a point two scans share is drawn half in each colour), on R or
  R/R_F, with the patched curve as a thin grey line;
- the error display (``ERRORS``): 1σ bars (total or measurement), 2σ bars, a ±1σ or ±2σ band, violins, or the
  error budget's parts stacked (two modes: variance shares, which add to σ; each part's own σ, side by side);
- the joins: a band over each overlap coloured by its worst flag, the damage suspicion first;
- the joins' fits (``fits``): the joint fit's curve over the points it used; with the inset, the Qoff fits;
- the tracks under the curve (``TRACKS``): the errors (σ/R in %, stacked by the parts' shares of the variance: where
  the error comes from along the curve, which bars on a log axis cannot show when σ is 0.1 % of R), absorber, slits,
  spot, background, monitor, ROI offset, dose; each lane's name is inside it at its top left, its own tag chained
  after it ("· tag", m882rf), so that ``hold_left`` can give the figure a narrow fixed left margin;
- the edge inset: the points near Qc, the edge fit's curve, Qc and the Qoff proposals with σ_Q;
- the ratio panel (comparison): each dataset over the first, with the propagated 1σ band.
"""
from dataclasses import dataclass, field, replace

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon

from views import plot as V
# data, fit and curve lines take the toolkit's weights (views.plot); reference lines, thresholds and ranges keep theirs
from views.plot import DATASET_COLOURS, GREY, SCAN_COLOURS
# the error budget's parts, in the order and colours of Help › Error contributions (errorwindow.COLOURS)
PART_ORDER = ('counting_signal', 'counting_background', 'excess', 'monitor', 'patch', 'between_scans')
PART_COLOURS = {'counting_signal': '#257de0', 'counting_background': '#f47230', 'excess': '#00b894',
                'monitor': '#f2a600', 'patch': '#ee7fac', 'between_scans': '#008a17'}
PART_LABELS = {'counting_signal': 'counting, signal', 'counting_background': 'counting, background',
               'excess': 'excess', 'monitor': 'monitor', 'patch': 'patch factors', 'between_scans': 'between scans'}
ERRORS = (('1sigma', '1σ bars (total)'), ('1sigma_meas', '1σ bars (measurement only)'), ('2sigma', '2σ bars'),
          ('band1', '±1σ band'), ('band2', '±2σ band'), ('violin', 'violins'),
          ('stack_share', 'parts stacked: variance shares'), ('stack_own', 'parts side by side: each part\'s σ'),
          ('none', 'none'))
TRACKS = (('errors', 'Errors'), ('absorber', 'Absorber'), ('slits', 'Slits'), ('spot', 'Spot'), ('background', 'Background'),
          ('monitor', 'Monitor'), ('roi_offset', 'ROI offset'), ('dose', 'Dose'))
# a join's band, by its worst flag (first match)
JOIN_COLOURS = (('damage', '#d62728', 'inspect: possible damage'), ('step', '#f28e2b', 'step from the foils / P29'),
                ('moved', '#9467bd', 'sample moved'), ('slit', '#4e9bd6', 'slit moved'), ('ok', '#b0b0b0', 'no flag'))

MARKERS = ('o', 's', '^', 'D', 'v', 'P', 'X', '*')
MUTED = '#6b7280'


@dataclass
class Style:
    """What is drawn (module docstring). ``tracks``: the keys of ``TRACKS`` shown."""
    name: str = 'detail'
    colour: str = 'scan'                # 'scan' or 'dataset'
    errors: str = '1sigma'
    tracks: tuple = tuple(k for k, _ in TRACKS)
    joins: bool = True
    fits: bool = True
    inset: bool = True
    background_curve: bool = False
    ratio: bool = False
    rrf: bool = False
    curve: bool = True                  # the patched curve, a thin line

    def but(self, **kw):
        return replace(self, **kw)


DETAIL = Style()
COMPARE = Style(name='comparison', colour='dataset', errors='band1', tracks=(), joins=False, fits=False, inset=False,
                ratio=True)
PRESETS = {'detail': DETAIL, 'comparison': COMPARE}


@dataclass
class Picks:
    """``points``: {artist: (dataset index, output point indices in the artist's order)}; ``joins``: {artist:
    (dataset index, join index)}. ``at(event)`` turns a matplotlib pick event into ('point', d, i) or ('join', d,
    j), or None."""
    points: dict = field(default_factory=dict)
    joins: dict = field(default_factory=dict)

    def at(self, event):
        a = event.artist
        if a in self.points:
            d, idx = self.points[a]
            ind = getattr(event, 'ind', None)
            if ind is None or not len(ind):
                return None
            return ('point', d, int(idx[int(ind[0])]))
        if a in self.joins:
            d, j = self.joins[a]
            return ('join', d, j)
        return None


def join_kind(j):
    """The key of ``JOIN_COLOURS`` for an ``AtlasJoin``: its worst flag."""
    if j.damage:
        return 'damage'
    c = j.check
    if c is not None and (getattr(c, 'p29', None) or (c.z is not None and np.isfinite(c.z) and abs(c.z) > 3)):
        return 'step'
    if c is not None and c.moved:
        return 'moved'
    if c is not None and c.slits:
        return 'slit'
    return 'ok'


def draw(fig, atlases, style=DETAIL):
    """Draw ``atlases`` (one ``Atlas``, or a list: the comparison view) into ``fig`` (cleared) with ``style``;
    returns the ``Picks``."""
    if not isinstance(atlases, (list, tuple)):
        atlases = [atlases]
    fig.clf()
    picks = Picks()
    if not atlases:
        ax = fig.add_subplot(111)
        ax.set_axis_off()
        ax.text(0.5, 0.5, 'Nothing to draw', ha='center', va='center', color=MUTED, transform=ax.transAxes)
        return picks
    first = atlases[0]
    tracks = [t for t in style.tracks if dict(TRACKS).get(t)] if len(atlases) == 1 else []
    ratio = style.ratio and len(atlases) > 1
    heights = [4.0] + [1.0] * ratio + [0.6] * len(tracks)
    gs = fig.add_gridspec(len(heights), 1, height_ratios=heights, hspace=0.06, left=0.07, right=0.95, top=0.98,
                          bottom=0.06)
    ax = fig.add_subplot(gs[0])
    axes = [ax]
    for k in range(1, len(heights)):
        axes.append(fig.add_subplot(gs[k], sharex=ax))
    for a in axes[:-1]:
        a.tick_params(labelbottom=False)
    ax.set_yscale('log')
    ax.set_ylabel('R/R_F' if style.rrf else 'R')
    for d, at in enumerate(atlases):
        _draw_points(ax, at, style, d, picks, len(atlases) > 1)
    if style.joins and len(atlases) == 1:
        _draw_joins(ax, first, style, picks)
    if style.background_curve and len(atlases) == 1:
        _draw_background(ax, first, style)
    _legend(ax, atlases, style)
    if style.inset and len(atlases) == 1 and first.edge is not None:
        _draw_inset(ax, first, style)
    k = 1
    if ratio:
        _draw_ratio(axes[k], atlases, style)
        k += 1
    for t in tracks:
        _TRACK_DRAW[t](axes[k], first)
        _name_lane(axes[k], dict(TRACKS)[t])
        axes[k].tick_params(labelsize=6)
        if style.joins:
            for j in first.joins:              # the joins' Qz are raw; the points' are with the Qoff in use
                axes[k].axvspan(j.q_lo + at_qoff(first), j.q_hi + at_qoff(first),
                                color=dict((c, v) for c, v, _ in JOIN_COLOURS)[join_kind(j)], alpha=0.12, lw=0)
        k += 1
    axes[-1].set_xlabel('Qz (1/Å)')
    return picks


# ---- the points and their errors

def _colour(at, style, d, s):
    if style.colour == 'dataset':
        return DATASET_COLOURS[d % len(DATASET_COLOURS)]
    if s < 0 or s not in at.order:
        return GREY
    return SCAN_COLOURS[at.order.index(s) % len(SCAN_COLOURS)]


def _draw_points(ax, at, style, d, picks, many):
    y, sig, parts = at.scaled(style.rrf)
    q = at.qz
    ok = np.isfinite(y) & (y > 0)
    if style.curve:
        ax.plot(q[ok], y[ok], '-', lw=V.CURVE_LW, color=GREY if not many else _colour(at, style, d, -1), alpha=0.8,
                zorder=1)
    groups = {}
    for i in np.nonzero(ok)[0]:
        sc = at.scans[i]
        key = (sc[0], sc[1]) if len(sc) > 1 else ((sc[0] if sc else -1),)
        groups.setdefault(key, []).append(i)
    if style.colour == 'dataset':
        groups = {(-1,): list(np.nonzero(ok)[0])}
    for key, idx in groups.items():
        idx = np.array(idx, int)
        c0 = _colour(at, style, d, key[0])
        _draw_errors(ax, q[idx], y[idx], sig[idx], None if parts is None else {n: v[idx] for n, v in parts.items()},
                     at.sigma_meas[idx] * (y[idx] / at.r[idx]) if style.rrf else at.sigma_meas[idx], style, c0, q)
        kw = dict(ls='none', marker='o', ms=3.4, mfc=c0, mec=c0, mew=V.MARKER_MEW, zorder=4, picker=5)
        if many:                               # the comparison: a shape per dataset, the later ones open
            kw.update(marker=MARKERS[d % len(MARKERS)], mfc=c0 if d == 0 else 'none', mew=0.9 * V.WEIGHT, ms=4.0)
        if len(key) > 1:
            c1 = _colour(at, style, d, key[1])
            kw.update(fillstyle='left', mfcalt=c1, mec='#333333')
        line, = ax.plot(q[idx], y[idx], **kw)
        picks.points[line] = (d, idx)


def _clip(y, lo):
    return np.where(lo > 0, lo, y * V.LOG_CLIP)


def _draw_errors(ax, q, y, sig, parts, meas, style, colour, allq):
    mode = style.errors
    if mode == 'none':
        return
    if mode in ('1sigma', '1sigma_meas', '2sigma'):
        s = (meas if mode == '1sigma_meas' else sig) * (2 if mode == '2sigma' else 1)
        s = np.where(np.isfinite(s), s, 0.0)
        lo = _clip(y, y - s)
        ax.vlines(q, lo, y + s, colors=colour, lw=V.ERROR_LW, alpha=V.ERROR_ALPHA, zorder=3)
        return
    if mode in ('band1', 'band2'):
        k = 2 if mode == 'band2' else 1
        o = np.argsort(q)
        ax.fill_between(q[o], _clip(y[o], y[o] - k * sig[o]), y[o] + k * sig[o], color=colour, alpha=0.22, lw=0,
                        zorder=2)
        return
    if mode == 'violin':
        _violins(ax, q, y, sig, colour, allq)
        return
    if parts is None:                          # no parts: plain bars, and the legend says so
        ax.vlines(q, _clip(y, y - sig), y + sig, colors=colour, lw=V.ERROR_LW, alpha=V.ERROR_ALPHA, zorder=3)
        return
    names = [n for n in PART_ORDER if n in parts]
    if mode == 'stack_share':
        segs, cols = [], []
        tot2 = sig ** 2
        for i in range(len(q)):
            if not (np.isfinite(sig[i]) and sig[i] > 0):
                continue
            up = lo = y[i]
            for n in names:
                share = parts[n][i] ** 2 / tot2[i] if tot2[i] > 0 else 0.0
                L = sig[i] * share                 # the part's share of the variance, of σ's length
                if not np.isfinite(L) or L <= 0:
                    continue
                segs += [((q[i], up), (q[i], up + L)), ((q[i], max(lo - L, y[i] * V.LOG_CLIP)), (q[i], lo))]
                cols += [PART_COLOURS[n]] * 2
                up, lo = up + L, lo - L
        ax.add_collection(LineCollection(segs, colors=cols, lw=V.EMPHASIS_LW, zorder=3, capstyle='butt'))
    elif mode == 'stack_own':
        dx = _spacing(allq) * 0.12
        segs, cols = [], []
        for k, n in enumerate(names):
            off = (k - (len(names) - 1) / 2.0) * dx
            for i in range(len(q)):
                s = parts[n][i]
                if np.isfinite(s) and s > 0:
                    segs.append(((q[i] + off, max(y[i] - s, y[i] * V.LOG_CLIP)), (q[i] + off, y[i] + s)))
                    cols.append(PART_COLOURS[n])
        ax.add_collection(LineCollection(segs, colors=cols, lw=0.9 * V.WEIGHT, zorder=3))


def _spacing(q):
    q = np.unique(np.round(np.asarray(q, float), 9))
    return float(np.median(np.diff(q))) if len(q) > 1 else 0.01


def _violins(ax, q, y, sig, colour, allq, n=40):
    """A Gaussian of σ around each point, drawn in the plotted axis (on log R the spread of log R shows), its width
    ∝ the density, at most 0.45 of the spacing of the points; every k-th point when they crowd."""
    w = 0.45 * _spacing(allq)
    step = max(1, int(np.ceil(len(allq) / 60.0)))
    for i in range(0, len(q), step):
        s = sig[i]
        if not (np.isfinite(s) and s > 0 and y[i] > 0):
            continue
        v = np.linspace(max(y[i] - 3 * s, y[i] * V.LOG_CLIP), y[i] + 3 * s, n)
        dens = np.exp(-0.5 * ((v - y[i]) / s) ** 2)
        xs = np.concatenate([q[i] + w * dens, (q[i] - w * dens)[::-1]])
        ys = np.concatenate([v, v[::-1]])
        ax.add_patch(Polygon(np.column_stack([xs, ys]), closed=True, fc=colour, ec=colour, alpha=0.35, lw=0.4,
                             zorder=3))


# ---- the joins, the background, the inset, the ratio

def _draw_joins(ax, at, style, picks):
    colours = {k: c for k, c, _ in JOIN_COLOURS}
    y, _, _ = at.scaled(style.rrf)
    off = at_qoff(at)                          # the joins' Qz are raw; the points' are with the Qoff in use
    for j in at.joins:
        kind = join_kind(j)
        span = ax.axvspan(j.q_lo + off, j.q_hi + off, color=colours[kind], alpha=0.22 if kind != 'ok' else 0.15,
                          lw=0, zorder=0, picker=True)
        picks.joins[span] = (0, j.join)
        ax.text((j.q_lo + j.q_hi) / 2.0 + off, 0.99, 'J%d%s' % (j.join + 1, ' !' if j.damage else ''),
                transform=ax.get_xaxis_transform(), ha='center', va='top', fontsize=7,
                color=colours[kind] if kind != 'ok' else MUTED, fontweight='bold' if j.damage else 'normal')
        if style.fits and j.fit_q is not None and j.scale:
            fy = j.fit_r * j.scale
            if style.rrf:
                with np.errstate(invalid='ignore', divide='ignore'):
                    k = np.interp(j.fit_q + at_qoff(at), at.qz, np.where(at.r > 0, y / at.r, np.nan))
                fy = fy * k
            ax.plot(j.fit_q + at_qoff(at), fy, '-', color='#111111', lw=0.9 * V.WEIGHT, alpha=0.8, zorder=5)


def at_qoff(at):
    return float(getattr(at, 'qoff', 0.0) or 0.0)


def _draw_background(ax, at, style):
    """The background level (B̄ = (B1 + B2)/2) on the curve's scale: R × B̄/S."""
    y, _, _ = at.scaled(style.rrf)
    ok = np.isfinite(at.bg_share) & (at.bg_share > 0) & (y > 0)
    if np.any(ok):
        ax.plot(at.qz[ok], y[ok] * at.bg_share[ok], '--', color='#7f7f7f', lw=0.9 * V.WEIGHT, zorder=2,
                label='background (B̄, same scale)')


def _draw_inset(ax, at, style):
    e = at.edge
    qc = e.qc
    near = at.qz - e.qoff < 2.5 * qc
    if np.sum(near) < 3:
        return
    ins = ax.inset_axes([0.58, 0.55, 0.40, 0.42])
    q, y, s = at.qz[near], at.r[near], at.sigma[near]
    ins.errorbar(q, y, s, fmt='o', ms=2.5, lw=V.LINE_LW, elinewidth=V.ERROR_LW, color='#333333', zorder=3)
    qq = np.linspace(q.min(), q.max(), 200)
    raw = qq - e.qoff
    txt = []
    if e.edge is not None and e.edge.ok:
        c = e.edge.curve(raw)
        if c is not None and style.fits:
            ins.plot(qq, c, '-', color='#d62728', lw=V.FIT_LW, label='edge fit')
        ins.axvline(qc - e.edge.qoff + e.qoff, color='#d62728', ls=':', lw=0.8)
        txt.append('Qoff edge %+.2e ± %.1e' % (e.edge.qoff, e.edge.sigma))
    if e.smooth is not None and e.smooth.ok:
        txt.append('Qoff smooth %+.2e' % e.smooth.qoff)
    if e.resolution is not None and e.resolution.ok:
        if style.fits:
            try:
                ins.plot(qq, e.resolution.model(raw), '--', color='#1f77b4', lw=0.9 * V.WEIGHT, label='σ_Q fit')
            except Exception:                                      # noqa: BLE001 (the inset draws the rest)
                pass
        txt.append('σ_Q %.2e ± %.1e' % (e.resolution.sigma_q, e.resolution.sigma_q_err))
    txt.append('Qoff in use %+.2e' % e.qoff)
    ins.axvline(qc, color=MUTED, ls='--', lw=0.7)
    ins.set_yscale('log')
    good = y[y > 0]
    if len(good):
        ins.set_ylim(good.min() * 0.03, good.max() * 2.0)    # room under the curve for the numbers
    ins.tick_params(labelsize=6)
    ins.set_title('edge (Qc %.4f)' % qc, fontsize=7, pad=2)
    ins.text(0.03, 0.04, '\n'.join(txt), transform=ins.transAxes, fontsize=6, va='bottom', ha='left',
             bbox=dict(fc='white', ec='none', alpha=0.8, pad=1))
    if style.fits:
        ins.legend(fontsize=5.5, frameon=False, loc='upper right')
    return ins


def _draw_ratio(ax, atlases, style):
    """Each dataset over the first on the first's Qz (log-interpolated inside the overlap), with the 1σ band of the
    ratio from both errors."""
    a0 = atlases[0]
    y0, s0, _ = a0.scaled(style.rrf)
    ax.axhline(1.0, color=MUTED, lw=0.7)
    for d, at in enumerate(atlases[1:], start=1):
        y, s, _ = at.scaled(style.rrf)
        ok = np.isfinite(y) & (y > 0)
        o = np.argsort(at.qz[ok])
        qx, ly, rs = at.qz[ok][o], np.log(y[ok][o]), (s[ok] / y[ok])[o]
        inside = (a0.qz >= qx.min()) & (a0.qz <= qx.max()) & (y0 > 0)
        q = a0.qz[inside]
        yi = np.exp(np.interp(q, qx, ly))
        ri = np.interp(q, qx, rs)
        ratio = yi / y0[inside]
        err = ratio * np.sqrt(ri ** 2 + (s0[inside] / y0[inside]) ** 2)
        c = DATASET_COLOURS[d % len(DATASET_COLOURS)]
        ax.fill_between(q, ratio - err, ratio + err, color=c, alpha=0.2, lw=0)
        ax.plot(q, ratio, '-', color=c, lw=V.FIT_LW)
    ax.set_ylabel('÷ %s' % (a0.label or 'first'), fontsize=7)
    ax.tick_params(labelsize=6)


def _legend(ax, atlases, style):
    handles = []
    if len(atlases) > 1 or style.colour == 'dataset':
        for d, at in enumerate(atlases):
            c = DATASET_COLOURS[d % len(DATASET_COLOURS)]
            handles.append(Line2D([], [], marker=MARKERS[d % len(MARKERS)], ls='-', color=c, mfc=c if d == 0 else
                                  'none', ms=4, label=at.label or 'dataset %d' % (d + 1)))
    else:
        at = atlases[0]
        for s in at.order[:8]:
            handles.append(Line2D([], [], marker='o', ls='none', color=_colour(at, style, 0, s), ms=4,
                                  label='S# %s' % s))
        if style.joins and at.joins:
            used = {join_kind(j) for j in at.joins}
            handles += [Patch(color=c, alpha=0.35, label=lab) for k, c, lab in JOIN_COLOURS if k in used]
    if style.errors in ('stack_share', 'stack_own') and atlases[0].parts is not None:
        handles += [Patch(color=PART_COLOURS[n], label=PART_LABELS[n]) for n in PART_ORDER]
        handles.append(Line2D([], [], ls='none', label='segment ∝ share of the variance' if style.errors ==
                              'stack_share' else 'each part\'s own σ (they do not add)'))
    elif style.errors in ('stack_share', 'stack_own'):
        handles.append(Line2D([], [], ls='none', label='no error parts: total σ shown'))
    ax.legend(handles=handles, fontsize=6.5, frameon=False, loc='lower left', ncol=2)


# ---- the tracks

def _flat_note(ax, values, fmt='%g'):
    v = np.asarray([x for x in values if x is not None and np.isfinite(x)], float)
    if len(v) and np.allclose(v, v[0], rtol=1e-6, atol=0):
        ax.text(0.99, 0.5, 'constant: ' + fmt % v[0], transform=ax.transAxes, ha='right', va='center', fontsize=6,
                color=MUTED)


LANE_LABEL = 'lane-label'   # a lane label's gid; short: "No long sentence titles anywhere on a figure"


LANE_FONT, LANE_INK = 6.5, '#374151'    # a lane's name with its tag, inside the lane at its top left (m882rf)


def _lane_label(ax, text):
    return ax.text(0.01, 0.85, text, transform=ax.transAxes, fontsize=5.5, color=MUTED, va='top', gid=LANE_LABEL)


TAG_GAP_PT = 3                          # between a lane's name and its tag, in points


def _name_lane(ax, name):
    """The track's ``name`` inside its lane at the top left, in place of a y label outside the lane (the owner,
    2026-12-25, m882rf), and the lane's own tag, where it has one, chained right after it as "· tag". Two
    ``LANE_LABEL`` texts, each a short label under the short-title rule (``expgui.base.TITLE_MAX``): the tag is
    anchored to the name text (``xycoords=name``), so it is placed at render time and follows the name through
    ``hold_left`` and every resize. Returns (name, tag), tag None where the lane has none."""
    own = [t for t in ax.texts if t.get_gid() == LANE_LABEL]
    words = [t.get_text() for t in own]
    for t in own:
        t.remove()
    lab = _lane_label(ax, name)
    lab.set_fontsize(LANE_FONT)
    lab.set_color(LANE_INK)
    tag = None
    anchor = lab
    for w in words:
        tag = ax.annotate('· ' + w, xy=(1, 0.5), xycoords=anchor, xytext=(TAG_GAP_PT, 0), textcoords='offset points',
                          ha='left', va='center', fontsize=LANE_FONT, color=LANE_INK, gid=LANE_LABEL)
        anchor = tag
    return lab, tag


def hold_left(fig, px):
    """Every gridspec axes of ``fig`` with its left edge ``px`` (logical) pixels from the figure's, whatever the
    width (the owner's m882rf: the atlas's lanes carry their names inside, so a fixed margin for the main plot's R or
    R/R_F label and ticks will do). ``GridSpec.update`` does nothing in a figure made without pyplot, so each axes is
    moved itself; an inset (no subplotspec) moves with its parent. Clamped to half the figure on a tiny canvas."""
    w = fig.bbox.width
    if w <= 0:
        return
    ratio = getattr(fig.canvas, 'device_pixel_ratio', 1) or 1
    x0 = min(px * ratio / w, 0.5)
    for ax in fig.axes:
        if ax.get_subplotspec() is None:
            continue
        pos = ax.get_position(original=True)
        ax.set_position([x0, pos.y0, max(pos.x1 - x0, 0.05), pos.height])


def _no_data(ax, what):
    ax.text(0.5, 0.5, 'no %s in this file' % what, transform=ax.transAxes, ha='center', va='center', fontsize=6,
            color=MUTED)
    ax.set_yticks([])


def _per_scan(ax, at, value, fmt='%g', log=False):
    vals = []
    for s in at.order:
        info = at.scan_info.get(s)
        v = value(info) if info is not None else None
        if v is None:
            continue
        ax.hlines(v, info.qz[0] + at_qoff(at), info.qz[1] + at_qoff(at), colors=_colour(at, DETAIL, 0, s), lw=2.2)
        vals.append(v)
    if not vals:
        return False
    if log and min(vals) > 0:
        ax.set_yscale('log')
    _flat_note(ax, vals, fmt)
    return True


def _track_absorber(ax, at):
    if not _per_scan(ax, at, lambda i: i.absorber if isinstance(i.absorber, (int, float)) else None, '%d'):
        _no_data(ax, 'absorber setting')


def _gap(slits, t, b):
    try:
        return slits[t] + slits[b]
    except KeyError:
        return None


def _track_slits(ax, at):
    drew = False
    for name, (t, b), ls in (('S1', ('S1T', 'S1B'), '-'), ('S2', ('S2T', 'S2B'), '--')):
        vals = []
        for s in at.order:
            i = at.scan_info.get(s)
            g = _gap(i.slits, t, b) if i is not None else None
            if g is None:
                continue
            off = at_qoff(at)                  # each scan's Qz are raw; the points' are with the Qoff in use
            ax.hlines(g, i.qz[0] + off, i.qz[1] + off, colors=_colour(at, DETAIL, 0, s),
                      lw=2.0 if name == 'S1' else 1.0, linestyles=ls)
            vals.append((i.qz[0] + off, g))
        for (q0, g0), (q1, g1) in zip(vals, vals[1:]):
            if abs(g1 - g0) > 1e-4:
                ax.plot([q1], [g1], marker='v', color='#333333', ms=4)
        drew = drew or bool(vals)
    if not drew:
        _no_data(ax, 'slit positions')
        return
    ax.set_yscale('log')
    _lane_label(ax, 'gap (mm) S1 —  S2 --  ▼ moved')


def _track_spot(ax, at):
    if not _per_scan(ax, at, lambda i: i.spot.get('Sample_X'), 'Sample_X %g'):
        _no_data(ax, 'sample position')
        return
    tilt = [(at.scan_info[s].qz, at.scan_info[s].spot.get('Tilt')) for s in at.order if s in at.scan_info]
    if any(t is not None for _, t in tilt):
        tw = ax.twinx()
        for (q0, q1), t in tilt:
            if t is not None:
                tw.hlines(t, q0, q1, colors='#555555', lw=0.8, linestyles=':')
        tw.tick_params(labelsize=5.5)
    _lane_label(ax, 'Sample_X —  Tilt ⋯ (right)')


def _per_point(ax, at, values, log=False, fmt='%.3g'):
    ok = np.isfinite(values)
    if not np.any(ok):
        return False
    cols = [_colour(at, DETAIL, 0, s) for s in at.scan[ok]]
    ax.scatter(at.qz[ok], values[ok], s=5, c=cols, lw=0)
    if log and np.all(values[ok] > 0):
        ax.set_yscale('log')
    _flat_note(ax, values[ok], fmt)
    return True


def _track_background(ax, at):
    if not _per_point(ax, at, at.bg_share, log=True):
        _no_data(ax, 'background')
    else:
        _lane_label(ax, 'B̄/S')


def _track_monitor(ax, at):
    from matplotlib.ticker import NullFormatter
    if not _per_point(ax, at, at.monitor, log=True):
        _no_data(ax, 'monitor')
    else:
        ax.yaxis.set_minor_formatter(NullFormatter())         # the log axis's minor labels crowd a short track
        _lane_label(ax, 'Monc')


def _track_roi_offset(ax, at):
    if not _per_point(ax, at, at.roi_offset, fmt='%.2g px'):
        _no_data(ax, 'ROI offsets (reduce again)')
    else:
        _lane_label(ax, 'spot offset, px')


def _track_dose(ax, at):
    total, drew = 0.0, False
    for s in at.order:
        i = at.scan_info.get(s)
        if i is None or i.dose is None:
            continue
        ax.hlines(total + i.dose, i.qz[0] + at_qoff(at), i.qz[1] + at_qoff(at), colors=_colour(at, DETAIL, 0, s),
                  lw=2.2)
        total += i.dose
        drew = True
    if not drew:
        _no_data(ax, 'dose')
        return
    ax.set_yscale('log')
    _lane_label(ax, 'dose, photons (running sum)')


def _track_errors(ax, at):
    """σ/R in % along the curve: with the parts, stacked by their shares of the variance (the stack's top is the
    total); without, the total alone."""
    with np.errstate(invalid='ignore', divide='ignore'):
        rel = 100.0 * at.sigma / np.abs(at.r)
    ok = np.isfinite(rel) & (rel > 0)
    if not np.any(ok):
        _no_data(ax, 'errors')
        return
    o = np.argsort(at.qz[ok])
    q = at.qz[ok][o]
    if at.parts is None:
        ax.plot(q, rel[ok][o], '-', color='#333333', lw=V.FIT_LW)
    else:
        base = np.zeros(len(q))
        tot2 = (at.sigma ** 2)[ok][o]
        for n in PART_ORDER:
            if n not in at.parts:
                continue
            share = np.nan_to_num((at.parts[n] ** 2)[ok][o] / tot2)
            top = base + rel[ok][o] * share
            ax.fill_between(q, base, top, color=PART_COLOURS[n], lw=0, step='mid')
            base = top
    ax.set_ylim(bottom=0)
    _lane_label(ax, 'σ/R %, parts stacked' if at.parts is not None else 'σ/R %, total')


_TRACK_DRAW = {'errors': _track_errors, 'absorber': _track_absorber, 'slits': _track_slits, 'spot': _track_spot,
               'background': _track_background, 'monitor': _track_monitor, 'roi_offset': _track_roi_offset,
               'dose': _track_dose}
