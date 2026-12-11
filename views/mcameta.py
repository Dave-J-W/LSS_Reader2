"""The MCA tab's "Element checks" sub-tab (#570, the owner's meta tabs, 2026-12-10: "Most of s41 and s42 should be
available in the meta tabs of MCA"): two pages, picked in the sub-tab's page picker, drawn along the scan from the
per-element result the window keeps (``lss_core.mcameta.element_checks``). No fit is made here: every number is
one Fit lines' fits already gave.

Each page is a ``mcacheck.Layout`` (``build(fig)`` -> axes, ``draw(axes, state, part=None)``); the state is the
window's ``mcaMetaState``:

- ``meta``: the ``element_checks`` dict of the kept result when it pairs with the rows on show, else None;
- ``xkey``: 'frame', 'q' or 'energy' (the MCA tab's x axis), ``xlabel`` its label;
- ``method``: the method that made the numbers (fitbench's, as it names itself);
- ``why``: why the kept result is not drawn (it is of other spectra), '' when it is drawn or none is kept.

1. ``VS_SUM``, "Elements against the sum": three panels sharing x, one trace per element (``ELEMENT_COLOURS``):
   its centre less the sum's free centre (eV), its FWHM (eV) with the sum's free FWHM black, its reduced chi2 (log
   y) with the sum's black and a line at 1. A point whose fitbench words say 'at its bound' or 'pulled' is drawn
   open.
2. ``SUM_LOSS``, "Does the sum lose anything?": (the 7 added - the sum's free fit) in the free fit's error, and (the
   sum's free fit - Fit lines' sum) in Fit lines' error, with +-1 and +-2 bands; the summing cost (the reduced chi2
   excess of the sum minus that of the elements) on a right axis.

The "Alternative fits" sub-tab (``ALTERNATIVES``, five pages) draws fitbench's candidate shapes
(``lss_core.fitcore.shapes.fit_candidates_series``), fitted by the sub-tab's button "Fit alternatives" in a worker
job; the window keeps the result (``lss_core.mcameta.AlternativesData``). Its state is the window's
``mcaAlternativesState``:

- ``alt``: the AlternativesData when it is of the spectra on show, else None; ``why``: why a kept one is not drawn;
- ``waits``: True while fitbench's function is not there (the pages say ``ALT_WAITS``, no numbers; the tooltips
  say ``lss_core.mcameta.WAITS``);
- ``inputs``: dict(x=keV, ys=[raw summed counts per point], window=(lo, hi)) the fits were made of, or None;
- ``picked``: the point of the spin box (One point), ``spectra`` the points it counts; ``xkey``, ``xlabel`` as above;
  ``why_tip``: the canvas's tooltip when a kept result is not drawn.

3. ``ONE_POINT``: the picked point's spectrum over the window, log y, with every shape's model; under it one panel
   per shape of its residuals (data - fit) / sigma with a +-1 band, titled with its five numbers and their bands.
4. ``ALONG_SCAN``: per shape, its area against Fit lines' (%), the same over its own median (%), its chi2/dof.
5. ``VS_RATE``: the four rate parameters (``lss_core.mcameta.RATE_PARAMS``) against the summed rate (Mcps), open
   where the parameter sits at its bound, with fitbench's curve against rate (``AlternativesData.curve``) as a line
   where it gives one.
6. ``VS_COUNTS``: chi2/dof and r1 against the line's top (counts), log x, with their noise bands.
7. ``HEALTH``: per shape, the median stated error (%), the points without one, the share with a parameter at its
   bound; the per-element gain test says it waits for fitbench's ``fit_element_gains``.

One colour per shape (``plotstyle.SHAPE_COLOURS``), the same on every page; no fit is made here.
"""
import numpy as np

import mcacheck
from lss_core import mcameta as M
from lss_core import plotstyle as S
from views import plot as V

XLABELS = dict(frame='Frame', q=r'$Q_z$ $[\AA^{-1}]$', energy='Energy (keV)')   # as the Fit check's (c)
NONE_YET = 'Fit lines with the per-element fits on makes these'
MISSING = 'this saved result has no centres or widths: ' + mcacheck.AGAIN
LOSS_ELEMENTS = '7 added − the sum\'s free fit, in its error'
LOSS_SUM = 'the sum\'s free fit − Fit lines\' sum, in Fit lines\' error'
COST = 'summing cost (reduced chi2 excess, sum − elements)'
LOSS_COLOURS = (S.DATASET_COLOURS[0], S.DATASET_COLOURS[1])     # the two loss traces; the cost grey


def message(st):
    """The words a page shows, centred, instead of its traces; '' when it draws them."""
    if not st or st.get('meta') is None:
        return mcacheck.AGAIN if st and st.get('why') else NONE_YET
    if st['meta'].get('missing'):
        return MISSING
    return ''


def _x(st):
    return np.asarray(st['meta']['x'][st.get('xkey') or 'frame'], float)


def _title(fig, st, name, drawn):
    """The page's name and, wrapped under it, the method (fitbench's names are long)."""
    text = ''
    if drawn and st.get('method'):
        text = name + '\n' + 'method: ' + st['method']
    fig.suptitle(text, fontsize='small', wrap=True)     # wrapped to the figure's width as drawn (a portrait screen)


def _small(ax):
    ax.tick_params(labelsize='x-small')


def _trace(ax, x, y, marked, colour, label):
    """One element's trace: thin lines and filled markers, open (``mfc='none'``) where its point is ``marked``."""
    y = np.asarray(y, float)
    m = np.asarray(marked, bool) if marked is not None and len(marked) == len(y) else np.zeros(len(y), bool)
    ax.plot(x, y, '-o', color=colour, lw=S.LINE_LW, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc=colour, mec=colour,
            markevery=list(~m), label=label)
    if m.any():
        ax.plot(x[m], y[m], 'o', ls='none', color=colour, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none', mec=colour,
                label='_nolegend_')


def _sum(ax, x, y):
    ax.plot(x, np.asarray(y, float), '-s', color='k', lw=S.FIT_LW, ms=S.MARKER_MS, mew=S.MARKER_MEW,
            label='the sum (fitbench\'s free fit)')


# ---- 1. Elements against the sum ---------------------------------------------------------------------------------

PANELS = ('offset', 'fwhm', 'chi2')                      #: page 1's panels, top to bottom
PANEL_KEYS = dict(offset='offset_ev', fwhm='fwhm_ev', chi2='chi2')     #: the element_checks series of each
XNAMES = dict(frame='frame', q='Qz', energy='energy')


def build_vs_sum(fig):
    """Three panels along the scan, sharing x: 'offset', 'fwhm', 'chi2'; under them a strip without axes, 'key',
    that holds the legend (a legend in an axes of its own: laid out by any matplotlib, never over the data)."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 1, height_ratios=[1, 1, 1, 0.28])
    off = fig.add_subplot(gs[0])
    fwhm = fig.add_subplot(gs[1], sharex=off)
    chi2 = fig.add_subplot(gs[2], sharex=off)
    key = fig.add_subplot(gs[3])
    key.axis('off')
    key._lss_inset = True                   # Plot options leave it as drawn
    return dict(offset=off, fwhm=fwhm, chi2=chi2, key=key)


def point_words(axes, st, ev, tol_px=6.0):
    """The hover text of page 1 at mouse event ``ev``: 'element e, <x> <value>: <fitbench's words>' for the element
    point drawn nearest ``ev`` in its panel, within ``tol_px`` pixels on screen (as a click finds a point in the Fit
    check's (c)); '' far from every point, off page 1's panels, or with nothing drawn."""
    if not st or st.get('meta') is None or st['meta'].get('missing') or ev is None or ev.inaxes is None:
        return ''
    name = next((n for n in PANELS if axes.get(n) is ev.inaxes), None)
    if name is None:
        return ''
    meta, ax = st['meta'], axes[name]
    x = _x(st)
    best = None
    for e in sorted(meta[PANEL_KEYS[name]]):
        y = np.asarray(meta[PANEL_KEYS[name]][e], float)
        ok = np.isfinite(x) & np.isfinite(y)
        if not ok.any():
            continue
        with np.errstate(all='ignore'):
            pts = ax.transData.transform(np.column_stack([x, np.where(ok, y, 0.0)]))
        dist = np.where(ok & np.isfinite(pts).all(axis=1), np.hypot(pts[:, 0] - ev.x, pts[:, 1] - ev.y), np.inf)
        i = int(np.argmin(dist))
        if dist[i] <= tol_px and (best is None or dist[i] < best[0]):
            best = (dist[i], e, i)
    if best is None:
        return ''
    _, e, i = best
    per_point = meta['words'].get(e) or []
    words = [str(w) for w in (per_point[i] if i < len(per_point) else None) or ()]
    return 'element %d, %s %.6g: %s' % (e, XNAMES.get(st.get('xkey'), 'x'), x[i],
                                        '; '.join(words) if words else 'no words from fitbench (none kept after a '
                                                                       'reopen)')


def draw_vs_sum(axes, st, part=None):
    for ax in axes.values():
        ax.clear()
    axes['key'].axis('off')
    fig = axes['offset'].figure
    text = message(st)
    _title(fig, st or {}, 'Elements against the sum', not text)
    if text:
        mcacheck._empty(axes['fwhm'], text)
        return
    meta = st['meta']
    x = _x(st)
    V.ref_line(axes['offset'], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    for e in sorted(meta['offset_ev']):
        c = S.ELEMENT_COLOURS[(int(e) - 1) % len(S.ELEMENT_COLOURS)]
        marked = meta['marked'].get(e)
        for key, name in (('offset_ev', 'offset'), ('fwhm_ev', 'fwhm'), ('chi2', 'chi2')):
            _trace(axes[name], x, meta[key][e], marked, c, 'element %d' % e)
    _sum(axes['fwhm'], x, meta['sum_fwhm_ev'])
    _sum(axes['chi2'], x, meta['sum_chi2'])
    vals = np.concatenate([np.asarray(v, float) for v in meta['chi2'].values()] + [np.asarray(meta['sum_chi2'], float)])
    if (np.isfinite(vals) & (vals > 0)).any():
        axes['chi2'].set_yscale('log', nonpositive='mask')
    axes['offset'].set_ylabel('centre − sum\'s (eV)', fontsize='x-small')
    axes['fwhm'].set_ylabel('FWHM (eV)', fontsize='x-small')
    axes['chi2'].set_ylabel('χ²/dof', fontsize='x-small')
    axes['chi2'].set_xlabel(st['xlabel'], fontsize='x-small')
    for name in ('offset', 'fwhm'):
        axes[name].tick_params(labelbottom=False)
    for name in PANELS:
        _small(axes[name])
    handles, labels = axes['fwhm'].get_legend_handles_labels()   # the seven and the sum, once, under the panels
    axes['key'].legend(handles, labels, loc='center', ncol=4, frameon=False, fontsize='x-small')


# ---- 2. Does the sum lose anything? -------------------------------------------------------------------------------

def build_sum_loss(fig):
    """One panel along the scan, 'loss', with the summing cost on a right axis, 'cost'."""
    fig.set_layout_engine('constrained')
    ax = fig.add_subplot(1, 1, 1)
    return dict(loss=ax, cost=ax.twinx())


def draw_sum_loss(axes, st, part=None):
    ax, rax = axes['loss'], axes['cost']
    ax.clear()
    rax.clear()
    rax.yaxis.tick_right()                  # a clear() puts a twin's ticks and label back on the left
    rax.yaxis.set_label_position('right')
    fig = ax.figure
    text = message(st)
    _title(fig, st or {}, 'Does the sum lose anything?', not text)
    if text:
        rax.set_yticks([])                  # no right axis over the words (a clear() gives its ticks back)
        mcacheck._empty(ax, text)
        return
    meta = st['meta']
    x = _x(st)
    ax.axhspan(-2.0, 2.0, color='0.93', lw=0, zorder=0)
    ax.axhspan(-1.0, 1.0, color='0.84', lw=0, zorder=0)
    V.ref_line(ax, y=0.0, colour_='0.4', ls='-')
    for key, label, c, mk in (('loss_elements', LOSS_ELEMENTS, LOSS_COLOURS[0], 'o'),
                              ('loss_sum', LOSS_SUM, LOSS_COLOURS[1], 's')):
        ax.plot(x, np.asarray(meta[key], float), '-' + mk, color=c, lw=S.LINE_LW, ms=S.MARKER_MS, mew=S.MARKER_MEW,
                mfc=c, mec=c, label=label)
    rax.plot(x, np.asarray(meta['summing_cost'], float), '--^', color='0.35', lw=S.LINE_LW, ms=S.MARKER_MS,
             mew=S.MARKER_MEW, mfc='none', mec='0.35', label=COST)
    ax.set_ylabel('difference (σ)', fontsize='x-small')
    rax.set_ylabel(COST, fontsize='x-small', color='0.35')
    ax.set_xlabel(st['xlabel'], fontsize='x-small')
    _small(ax)
    _small(rax)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = rax.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc='best', frameon=False, fontsize='x-small')


# ---- the pages -----------------------------------------------------------------------------------------------------

VS_SUM = mcacheck.Layout(
    'Elements against the sum', build_vs_sum, draw_vs_sum,
    'Each detector element against fitbench\'s free fit of the sum, along the scan: (top) its fitted centre less '
    'the sum\'s, in eV; (middle) its fitted FWHM, the sum\'s black; (bottom) its reduced χ², the sum\'s '
    'black, log y, with a dotted line at 1. An open marker: fitbench\'s words for that point say a parameter sat at '
    'its bound or was pulled; hover over a point for its words.', controls=False)

SUM_LOSS = mcacheck.Layout(
    'Does the sum lose anything?', build_sum_loss, draw_sum_loss,
    'Along the scan, with ±1 and ±2 bands: (the 7 elements\' intensities added − fitbench\'s free fit '
    'of the sum) in the free fit\'s error, and (the free fit − Fit lines\' sum) in Fit lines\' error; on the '
    'right axis the summing cost, the reduced χ² excess of the sum minus that of the elements.',
    controls=False)

ELEMENT_CHECKS = [VS_SUM, SUM_LOSS]

NAME = 'Element checks'
TIP = ('Two pages that check the per-element fits against the sum, along the scan, picked in the page box; drawn '
       'from what Fit lines kept (no fit is run here), with the method named in the title. '
       '"Elements against the sum": each element\'s centre less the sum\'s, its FWHM and its reduced χ² '
       '(the sum\'s black). An element whose centre wanders along the scan has its own gain or offset; widths that '
       'rise with the count rate are pile-up; an open marker is a point where fitbench\'s words say a parameter sat '
       'at its bound or was pulled (hover over a point for its words). '
       '"Does the sum lose anything?": the 7 elements added against fitbench\'s free fit of the sum, and that free '
       'fit against Fit lines\' sum, each in its error. Points beyond the ±2 band: the sum loses or gains area '
       'against the elements (first trace), or the free fit against Fit lines (second). The summing cost, on the '
       'right axis, is what summing costs in fit quality. '
       'Drawn only for the spectra the per-element fits were made of; after Centre, All, other scans or another '
       'monitor the pages say \'' + mcacheck.AGAIN + '\' and their tooltip says why. Shown only with the '
       'Preferences\' per-element fits on and a file of several elements. The x axis is the MCA tab\'s; where the '
       'energy or Qz chosen does not vary (a series at one energy or one Qz), the pages are drawn against the frame '
       'instead, and their axis label says so.')
PICK_TIP = ('The page drawn: ' + '; '.join('"%s"' % p.name for p in ELEMENT_CHECKS) + '. Both are along the scan; '
            'each item\'s tooltip says what its page shows.')


def x_axis(meta, xkey):
    """The x the pages draw and its label: the MCA tab's ``xkey`` ('frame', 'q', 'energy'), or the frame where the
    energy or Qz has fewer than two finite values or does not vary (every point would sit at one x)."""
    if xkey != 'frame':
        x = np.asarray(meta['x'][xkey], float)
        x = x[np.isfinite(x)]
        if len(x) < 2 or np.ptp(x) <= 1e-9 * max(1.0, float(np.max(np.abs(x)))):
            return 'frame', 'Frame (%s does not vary)' % ('the energy' if xkey == 'energy' else 'Qz')
    return xkey, XLABELS[xkey]


# ==== the Alternative fits (fitbench's candidate shapes) ============================================================

ALT_METHOD = "fitbench's candidate shapes (lss_core.fitcore.shapes.fit_candidates_series)"
ALT_NONE_YET = 'the button "Fit alternatives" makes these, after Fit lines'
ALT_WAITS = "waits for fitbench's shapes"     #: on the canvas (rule 9); the why (M.WAITS) is in the tooltips
MAX_SHAPES = len(S.SHAPE_COLOURS)             #: the One point page's residual panels
RATE_LABELS = dict(tail_share="tail share of the line's area", tail_length='tail length (keV)',
                   step_over_peak='step over peak', broad_share="broad Gaussian's share of the core")
NO_PARAM = 'no shape here has this parameter'
NO_RATE = 'no summed rate is known for these spectra'


def shape_colour(i):
    """Shape ``i`` of a result's ``kinds``: ``SHAPE_COLOURS[i]`` (cycled past five)."""
    return S.SHAPE_COLOURS[int(i) % len(S.SHAPE_COLOURS)]


def alt_message(st):
    """The words an Alternative fits page shows instead of its traces; '' when it draws them."""
    if not st or st.get('waits'):
        return ALT_WAITS
    if st.get('alt') is None:
        return mcacheck.AGAIN if st.get('why') else ALT_NONE_YET
    return ''


def fitted_points(alt):
    """How many points have a fit of at least one shape."""
    return sum(1 for i in range(alt.P) if any(alt.fit(i, k) is not None for k in alt.kinds))


def last_fitted(alt):
    """The index of the last point with a fit of at least one shape, -1 if none: fitbench fits the points in order,
    so after a Stop the points past it were not reached, and a gap before it is one fitbench gave no fit to."""
    return max((i for i in range(alt.P) if any(alt.fit(i, k) is not None for k in alt.kinds)), default=-1)


def alt_gaps(alt):
    """What is missing from a result, in a few words: 'stopped after k of P points' for a stopped job with points
    missing (``partial``); 'no fit at k of P points' where fitbench gave none without a stop (``unfitted``); then
    'no converged fit at k of P points' where some shape's fit did not converge (``unconverged``); '' for none."""
    out = []
    if alt.partial:
        out.append('stopped after %d of %d points' % (fitted_points(alt), alt.P))
    elif alt.unfitted:
        out.append('no fit at %d of %d points' % (alt.unfitted, alt.P))
    if getattr(alt, 'unconverged', 0):
        out.append('no converged fit at %d of %d points' % (alt.unconverged, alt.P))
    return '; '.join(out)


def _alt_title(fig, st, name, drawn):
    """The page's name and, wrapped under it, fitbench's method and what is missing (alt_gaps)."""
    text = ''
    if drawn:
        alt = st['alt']
        text = name + '\n' + 'method: ' + (st.get('method') or ALT_METHOD)
        gaps = alt_gaps(alt)
        if gaps:
            text += '; ' + gaps
    fig.suptitle(text, fontsize='small', wrap=True)


def _alt_x(st):
    return np.asarray(st['alt'].x.get(st.get('xkey') or 'frame', st['alt'].frame), float)


def _reset(axes):
    """Every axes cleared, with no hover points (``_register``) left from the last drawing."""
    for ax in axes.values():
        ax.clear()
        ax._lss_alt_points = []


def _register(ax, kind_i, x, y):
    """Shape ``kind_i``'s points as drawn on ``ax`` (point i at x[i], y[i]), for the hover words (alt_point_words)."""
    ax._lss_alt_points = getattr(ax, '_lss_alt_points', []) + [(int(kind_i), np.asarray(x, float),
                                                                np.asarray(y, float))]


def _key(axes, src):
    """One legend of the shapes, in the strip under the panels."""
    handles, labels = src.get_legend_handles_labels()
    if handles:
        axes['key'].legend(handles, labels, loc='center', ncol=min(len(labels), 6), frameon=False, fontsize='x-small')


PALE_ALPHA = 0.35     #: a fit that did not converge (fitbench's best try) is drawn this pale, as a cross


NO_CONV = 'no converged fit'


def reason(why):
    """fitbench's reason a fit did not converge without its leading 'no converged fit' (its words[0] begin so):
    the pages say 'no converged fit' once, then the reason; '' when there is no more to say."""
    w = str(why or '').strip()
    if w.lower().startswith(NO_CONV):
        w = w[len(NO_CONV):].lstrip(' :;,-')
    return w


def _mask(m, n):
    return np.asarray(m, bool) if m is not None and len(m) == n else np.zeros(n, bool)


def _shape_trace(ax, x, y, open_, colour, label, joined=True, pale=None):
    """A shape's trace along x: a thin line (``joined``) and filled markers, open (``mfc='none'``) where ``open_`` is
    True. Where ``pale`` is True (a fit that did not converge) the point is a pale cross, kept off the line."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    p = _mask(pale, len(y))
    if p.any():
        ax.plot(x[p], y[p], 'x', ls='none', color=colour, alpha=PALE_ALPHA, ms=S.MARKER_MS, mew=S.MARKER_MEW,
                label='_nolegend_', gid='no converged fit')
        y = np.where(p, np.nan, y)
    m = _mask(open_, len(y)) & ~p
    ax.plot(x, y, '-o' if joined else 'o', color=colour, lw=S.LINE_LW, ms=S.MARKER_MS, mew=S.MARKER_MEW,
            mfc=colour, mec=colour, markevery=list(~m), label=label)
    if m.any():
        ax.plot(x[m], y[m], 'o', ls='none', color=colour, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none', mec=colour,
                label='_nolegend_')


def alt_point_words(axes, st, ev, tol_px=6.0):
    """The hover text of the pages Along the scan, Shape against rate and Misfit against counts at mouse event ``ev``:
    '<shape>, point k (frame f): <fitbench's words>; at its bound: <names>' for the point drawn nearest ``ev``
    within ``tol_px`` pixels; '' far from every point or with nothing drawn."""
    if not st or st.get('alt') is None or ev is None or ev.inaxes is None:
        return ''
    ax = ev.inaxes
    if not any(a is ax for a in axes.values()):
        return ''
    alt = st['alt']
    best = None
    for kind_i, x, y in getattr(ax, '_lss_alt_points', []):
        ok = np.isfinite(x) & np.isfinite(y)
        if not ok.any():
            continue
        with np.errstate(all='ignore'):
            pts = ax.transData.transform(np.column_stack([np.where(ok, x, 0.0), np.where(ok, y, 0.0)]))
        dist = np.where(ok & np.isfinite(pts).all(axis=1), np.hypot(pts[:, 0] - ev.x, pts[:, 1] - ev.y), np.inf)
        i = int(np.argmin(dist))
        if dist[i] <= tol_px and (best is None or dist[i] < best[0]):
            best = (dist[i], kind_i, i)
    if best is None:
        return ''
    _, kind_i, i = best
    kind = alt.kinds[kind_i]
    f = alt.fit(i, kind)
    words = [str(w) for w in list(getattr(f, 'words', None) if getattr(f, 'words', None) is not None else ())]
    bound = [str(b) for b in list(f.at_bound)] if _at_bound(f) else []
    said = '; '.join(words) if words else 'no words from fitbench'
    if bound:
        said += '; at its bound: ' + ', '.join(bound)
    return '%s, point %d (frame %g): %s' % (alt.names[kind_i], i + 1, alt.frame[i], said)


def _at_bound(f):
    """True when fit ``f`` has a parameter at its bound (a non-empty ``at_bound``, a list or an array)."""
    b = getattr(f, 'at_bound', None) if f is not None else None
    return b is not None and len(b) > 0


def _fmt(v, f='%.3g'):
    return f % v if v is not None and np.isfinite(v) else 'n/a'


def _num(f, name):
    v = getattr(f, name, None) if f is not None else None
    try:
        return float(v) if v is not None else float('nan')
    except (TypeError, ValueError):
        return float('nan')


def _on_axis(x, inw, a):
    """The energies of array ``a`` fitbench gives on the full axis ``x`` or on its window ``x[inw]``; None for another
    length."""
    if a is None:
        return None
    n = len(np.asarray(a).reshape(-1))
    if n == len(x):
        return x
    if n == int(inw.sum()):
        return x[inw]
    return None


def one_point_numbers(alt, i, kind, n_window):
    """The five numbers of point ``i``'s fit of ``kind``, each with its noise band, as the residual panel's title (two
    lines, the even and odd numbers starting the second):
    chi2/dof (1 +- sqrt(2/dof)); r1 (0 +- 1/sqrt(n), n the residuals, else the window's channels ``n_window``); the
    runs test's z (0 +- 1); the even and the odd excess chi2 of the residuals mirrored about the line's centre
    (fitbench's, within 300 eV of the line), each 0 +- sqrt(pairs/2) (approximate: the pairs are interpolated); the
    area against Fit lines' (%, ``area_pct``) and its stated error (%, ``err_pct``)."""
    f = alt.fit(i, kind)
    chi2, dof = _num(f, 'chi2'), _num(f, 'dof')
    with np.errstate(all='ignore'):
        c = chi2 / dof if dof > 0 else float('nan')
        res = getattr(f, 'pearson', None)
        n = int(np.isfinite(np.asarray(res, float)).sum()) if res is not None else int(n_window)
        pairs = _num(f, 'pairs')
        b = _fmt(np.sqrt(pairs / 2.0) if pairs > 0 else np.nan, '%.2g')
        return ('χ²/dof %s (1 ± %s) · r1 %s (0 ± %s) · runs z %s (0 ± 1)\neven %s (0 ± %s) · odd %s (0 ± %s) · '
                'area %s %% of Fit lines\', stated error %s %%'      # two lines: whole on a portrait screen
                % (_fmt(c), _fmt(np.sqrt(2.0 / dof) if dof > 0 else np.nan, '%.2g'), _fmt(_num(f, 'r1'), '%.2g'),
                   _fmt(1.0 / np.sqrt(n) if n > 0 else np.nan, '%.2g'), _fmt(_num(f, 'runs_z'), '%.2g'),
                   _fmt(_num(f, 'even')), b, _fmt(_num(f, 'odd')), b,
                   _fmt(alt.area_pct(kind)[i], '%+.2f'), _fmt(alt.err_pct(kind)[i], '%.2g')))


# ---- 3. One point ----------------------------------------------------------------------------------------------------

def build_one_point(fig):
    """The spectrum, 'spec'; under it one residual panel per shape, 'r0' to 'r4', sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(MAX_SHAPES + 2, 1, height_ratios=[2.4] + [1] * MAX_SHAPES + [0.3])
    spec = fig.add_subplot(gs[0])
    out = dict(spec=spec)
    for k in range(MAX_SHAPES):
        out['r%d' % k] = fig.add_subplot(gs[1 + k], sharex=spec)
    key = fig.add_subplot(gs[-1])
    key.axis('off')
    key._lss_inset = True
    out['key'] = key
    return out


def draw_one_point(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['spec'].figure
    text = alt_message(st)
    spectra = (st or {}).get('inputs')
    if not text and not spectra:
        text = 'the spectra fitted are not kept: press "Fit alternatives" again'
    for k in range(MAX_SHAPES):
        axes['r%d' % k].set_visible(not text)
    if text:
        _alt_title(fig, st or {}, 'One point', False)
        mcacheck._empty(axes['spec'], text)
        return
    alt = st['alt']
    i = min(max(int(st.get('picked') or 0), 0), alt.P - 1)
    _alt_title(fig, st, 'One point: spectrum %d of %d (frame %g)' % (i + 1, alt.P, alt.frame[i]), True)
    x = np.asarray(spectra['x'], float)
    lo, hi = sorted(float(v) for v in spectra['window'])
    inw = (x >= lo) & (x <= hi)
    y = np.asarray(spectra['ys'][i], float) if i < len(spectra['ys']) else np.full(len(x), np.nan)
    ax = axes['spec']
    ax.plot(x[inw], y[inw], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none',
            label='the data (raw summed counts)')
    fitted = False
    for k, kind in enumerate(alt.kinds):
        f = alt.fit(i, kind)
        m = getattr(f, 'model', None) if f is not None else None
        xm = _on_axis(x, inw, m)
        if xm is None:
            continue
        m = np.asarray(m, float).reshape(-1)
        keep = (xm >= lo) & (xm <= hi)
        if not np.isfinite(m[keep]).any():
            continue
        if alt.converged(i, kind) is False:        # fitbench's best try: drawn pale and dashed, named so
            ax.plot(xm[keep], m[keep], '--', color=shape_colour(k), lw=S.FIT_LW, alpha=PALE_ALPHA,
                    label=alt.names[k] + ' (no converged fit)')
        else:
            ax.plot(xm[keep], m[keep], '-', color=shape_colour(k), lw=S.FIT_LW, label=alt.names[k])
        fitted = True
    why = [alt.why_unconverged(i, kind) for kind in alt.kinds if alt.converged(i, kind) is False]
    if not fitted and why:
        r0 = reason(why[0])
        mcacheck._empty(ax, 'no converged fit at point %d%s' % (i + 1, ': ' + r0 if r0 else ''))
    elif not fitted:
        stopped_before = alt.partial and i > last_fitted(alt)      # points are fitted in order; earlier gaps are fitbench's
        mcacheck._empty(ax, ('point %d was not fitted (the job stopped before it)' if stopped_before else
                             'fitbench gave no fit at point %d') % (i + 1))
    if (np.isfinite(y[inw]) & (y[inw] > 0)).any():
        ax.set_yscale('log', nonpositive='mask')
    ax.set_xlim(lo, hi)
    ax.set_ylabel('counts', fontsize='x-small')
    ax.tick_params(labelbottom=False)
    _small(ax)
    for k in range(MAX_SHAPES):
        r = axes['r%d' % k]
        r.set_visible(k < len(alt.kinds))
        if k >= len(alt.kinds):
            continue
        kind = alt.kinds[k]
        f = alt.fit(i, kind)
        if f is not None:
            r.axhspan(-1.0, 1.0, color='0.88', lw=0, zorder=0)
            V.ref_line(r, y=0.0, colour_='0.4', ls='-')
        res = getattr(f, 'pearson', None) if f is not None else None
        xr = _on_axis(x, inw, res)
        if xr is not None:
            res = np.asarray(res, float).reshape(-1)
            keep = (xr >= lo) & (xr <= hi)
            r.plot(xr[keep], res[keep], '-', color=shape_colour(k), lw=S.LINE_LW, drawstyle='steps-mid',
                   alpha=PALE_ALPHA if alt.converged(i, kind) is False else 1.0)
        elif f is not None:
            mcacheck._empty(r, 'no residuals from fitbench for this shape')
        if f is None:
            said = 'not fitted'
        elif alt.converged(i, kind) is False:
            r0 = reason(alt.why_unconverged(i, kind))
            said = NO_CONV + (': ' + r0 if r0 else '')
        else:
            said = one_point_numbers(alt, i, kind, int(inw.sum()))
        r.set_title('%s: %s' % (alt.names[k], said), fontsize='xx-small', loc='left')
        r.set_ylabel('(d−f)/σ', fontsize='xx-small')
        _small(r)
        last = k == min(len(alt.kinds), MAX_SHAPES) - 1
        r.tick_params(labelbottom=last)
        if last:
            r.set_xlabel('Energy (keV)', fontsize='x-small')
    _key(axes, ax)


# ---- 4. Along the scan -------------------------------------------------------------------------------------------

ALONG = ('area', 'median', 'chi2')


def build_along_scan(fig):
    """Three panels along the scan sharing x, 'area', 'median', 'chi2'; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 1, height_ratios=[1, 1, 1, 0.28])
    area = fig.add_subplot(gs[0])
    med = fig.add_subplot(gs[1], sharex=area)
    chi2 = fig.add_subplot(gs[2], sharex=area)
    key = fig.add_subplot(gs[3])
    key.axis('off')
    key._lss_inset = True
    return dict(area=area, median=med, chi2=chi2, key=key)


def draw_along_scan(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['area'].figure
    text = alt_message(st)
    _alt_title(fig, st or {}, 'Along the scan', not text)
    if text:
        mcacheck._empty(axes['median'], text)
        return
    alt = st['alt']
    x = _alt_x(st)
    V.ref_line(axes['area'], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['median'], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    chi2_all = []
    for k, kind in enumerate(alt.kinds):
        c = shape_colour(k)
        bound = np.array([_at_bound(alt.fit(i, kind)) for i in range(alt.P)], bool)
        for name, y in (('area', alt.area_pct(kind)), ('median', alt.area_median_pct(kind)),
                        ('chi2', alt.chi2_dof(kind))):
            _shape_trace(axes[name], x, y, bound, c, alt.names[k], pale=alt.unconverged_mask(kind))
            _register(axes[name], k, x, y)
        chi2_all.append(alt.chi2_dof(kind))
    vals = np.concatenate(chi2_all) if chi2_all else np.array([])
    if (np.isfinite(vals) & (vals > 0)).any():
        axes['chi2'].set_yscale('log', nonpositive='mask')
    axes['area'].set_ylabel('area − Fit lines\' (%)', fontsize='x-small')
    axes['median'].set_ylabel('area − its median (%)', fontsize='x-small')
    axes['chi2'].set_ylabel('χ²/dof', fontsize='x-small')
    axes['chi2'].set_xlabel(st['xlabel'], fontsize='x-small')
    for name in ('area', 'median'):
        axes[name].tick_params(labelbottom=False)
    for name in ALONG:
        _small(axes[name])
    _key(axes, axes['area'])


# ---- 5. Shape against rate -----------------------------------------------------------------------------------------

def build_vs_rate(fig):
    """The four rate parameters (lss_core.mcameta.RATE_PARAMS), two by two, sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(3, 2, height_ratios=[1, 1, 0.28])
    out = {}
    first = None
    for j, key in enumerate(M.RATE_PARAMS):
        ax = fig.add_subplot(gs[j // 2, j % 2], sharex=first)
        first = first or ax
        out[key] = ax
    k = fig.add_subplot(gs[2, :])
    k.axis('off')
    k._lss_inset = True
    out['key'] = k
    return out


def draw_vs_rate(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes[M.RATE_PARAMS[0]].figure
    text = alt_message(st)
    _alt_title(fig, st or {}, 'Shape against rate', not text)
    if text:
        mcacheck._empty(axes[M.RATE_PARAMS[0]], text)
        return
    alt = st['alt']
    rate = np.asarray(alt.rates, float) if alt.rates is not None else np.full(alt.P, np.nan)
    if not np.isfinite(rate).any():
        mcacheck._empty(axes[M.RATE_PARAMS[0]], NO_RATE)
        return
    src = None
    for key in M.RATE_PARAMS:                    # voigt_gamma is held, not fitted: never plotted against rate
        ax = axes[key]
        drawn = False
        for k, kind in enumerate(alt.kinds):
            y = alt.param(kind, key)
            if not (np.isfinite(y) & np.isfinite(rate)).any():
                continue
            bound = alt.param_at_bound(kind, key)
            ok = np.isfinite(rate)
            order = np.argsort(np.where(ok, rate, np.inf))
            curve = alt.curve(kind, key)        # fitbench's curve against rate, when its series fit made one
            _shape_trace(ax, rate[order], y[order], bound[order], shape_colour(k), alt.names[k],
                         joined=curve is None, pale=alt.unconverged_mask(kind)[order])
            if curve is not None:
                ax.plot(curve[0], curve[1], '-', color=shape_colour(k), lw=S.FIT_LW, gid='rate curve',
                        label='_rate curve: ' + alt.names[k])
            _register(ax, k, rate, y)
            drawn = True
        if not drawn:
            mcacheck._empty(ax, NO_PARAM)
        elif src is None:
            src = ax
        ax.set_ylabel(RATE_LABELS[key], fontsize='x-small')
        ax.set_xlabel('summed rate (Mcps)', fontsize='x-small')
        _small(ax)
    if src is not None:
        handles, labels = [], []
        for key in M.RATE_PARAMS:                # every shape drawn on any panel, once
            for h, l in zip(*axes[key].get_legend_handles_labels()):
                if l not in labels:
                    handles.append(h)
                    labels.append(l)
        axes['key'].legend(handles, labels, loc='center', ncol=min(len(labels), 5), frameon=False,
                           fontsize='x-small')


# ---- 6. Misfit against counts --------------------------------------------------------------------------------------

def _median_dof_and_n(alt, st):
    """The median dof of every fit, and the median number of residuals (else the window's channels)."""
    dofs, ns = [], []
    for i in range(alt.P):
        for kind in alt.kinds:
            f = alt.fit(i, kind)
            if f is None:
                continue
            dofs.append(_num(f, 'dof'))
            res = getattr(f, 'pearson', None)
            if res is not None:
                ns.append(float(np.isfinite(np.asarray(res, float)).sum()))
    dofs = np.asarray(dofs, float)
    dof = float(np.median(dofs[np.isfinite(dofs)])) if np.isfinite(dofs).any() else float('nan')
    if ns:
        n = float(np.median(ns))
    else:
        sp = st.get('inputs') or {}
        try:
            x = np.asarray(sp['x'], float)
            lo, hi = sorted(float(v) for v in sp['window'])
            n = float(((x >= lo) & (x <= hi)).sum())
        except (KeyError, TypeError, ValueError):
            n = float('nan')
    return dof, n


def build_vs_counts(fig):
    """chi2/dof, 'chi2', and r1, 'r1', against the line's top (counts), log x, sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(3, 1, height_ratios=[1, 1, 0.28])
    chi2 = fig.add_subplot(gs[0])
    r1 = fig.add_subplot(gs[1], sharex=chi2)
    key = fig.add_subplot(gs[2])
    key.axis('off')
    key._lss_inset = True
    return dict(chi2=chi2, r1=r1, key=key)


def draw_vs_counts(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['chi2'].figure
    text = alt_message(st)
    _alt_title(fig, st or {}, 'Misfit against counts', not text)
    if text:
        mcacheck._empty(axes['chi2'], text)
        return
    alt = st['alt']
    dof, n = _median_dof_and_n(alt, st)
    if np.isfinite(dof) and dof > 0:
        b = np.sqrt(2.0 / dof)
        axes['chi2'].axhspan(1.0 - b, 1.0 + b, color='0.88', lw=0, zorder=0)
    if np.isfinite(n) and n > 0:
        b = 1.0 / np.sqrt(n)
        axes['r1'].axhspan(-b, b, color='0.88', lw=0, zorder=0)
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    V.ref_line(axes['r1'], y=0.0, colour_='0.5', ls='-')
    tops_all = []
    for k, kind in enumerate(alt.kinds):
        top = alt.tops(kind)
        tops_all.append(top)
        for name, y in (('chi2', alt.chi2_dof(kind)), ('r1', alt.r1(kind))):
            _shape_trace(axes[name], top, y, None, shape_colour(k), alt.names[k], joined=False,
                         pale=alt.unconverged_mask(kind))
            _register(axes[name], k, top, y)
    tops = np.concatenate(tops_all) if tops_all else np.array([])
    if (np.isfinite(tops) & (tops > 0)).any():
        axes['chi2'].set_xscale('log', nonpositive='mask')
    axes['chi2'].set_ylabel('χ²/dof (band 1 ± √(2/dof))', fontsize='x-small')
    axes['r1'].set_ylabel('r1 (band 0 ± 1/√n)', fontsize='x-small')
    axes['r1'].set_xlabel("the line's top (counts)", fontsize='x-small')
    axes['chi2'].tick_params(labelbottom=False)
    for name in ('chi2', 'r1'):
        _small(axes[name])
    _key(axes, axes['chi2'])


# ---- 7. Fit health -------------------------------------------------------------------------------------------------

HEALTH_PANELS = ('err', 'missing', 'bound')


GAINS_WAIT = "gain test: waits for fitbench"     #: on the canvas (rule 9); the why is in HEALTH's tooltip


def build_health(fig):
    """Per shape, three bar panels: 'err', 'missing', 'bound'; under them a strip without axes, 'gains', that says
    the per-element gain test waits for fitbench."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 1, height_ratios=[1, 1, 1, 0.2])
    err = fig.add_subplot(gs[0])
    gains = fig.add_subplot(gs[3])
    gains.axis('off')
    gains._lss_inset = True
    return dict(err=err, missing=fig.add_subplot(gs[1], sharex=err), bound=fig.add_subplot(gs[2], sharex=err),
                gains=gains)


def health_numbers(alt):
    """Per shape (in ``kinds`` order): the median stated error (% of the area, NaN without one), the points with an
    area but no stated error, the share of the points with a parameter at its bound."""
    out = []
    for kind in alt.kinds:
        e = alt.err_pct(kind)
        out.append((float(np.median(e[np.isfinite(e)])) if np.isfinite(e).any() else float('nan'),
                    alt.missing_err(kind), alt.at_bound_share(kind)))
    return out


def draw_health(axes, st, part=None):
    _reset(axes)
    axes['gains'].axis('off')
    fig = axes['err'].figure
    text = alt_message(st)
    _alt_title(fig, st or {}, 'Fit health', not text)
    if text:
        mcacheck._empty(axes['missing'], text)
        return
    alt = st['alt']
    nums = health_numbers(alt)
    pos = np.arange(len(alt.kinds))
    colours = [shape_colour(k) for k in range(len(alt.kinds))]
    for j, (name, label) in enumerate((('err', 'median stated error (% of the area)'),
                                       ('missing', 'points with no stated error'),
                                       ('bound', 'share with a parameter at its bound'))):
        ax = axes[name]
        vals = np.array([v[j] for v in nums], float)
        ax.bar(pos, np.where(np.isfinite(vals), vals, 0.0), color=colours, width=0.6)
        for p, v in zip(pos, vals):
            ax.annotate(_fmt(v, '%d' if name == 'missing' else '%.3g'), (p, np.nan_to_num(v)), ha='center',
                        va='bottom', fontsize='xx-small', xytext=(0, 1), textcoords='offset points')
        ax.set_ylabel(label, fontsize='x-small')
        _small(ax)
        if name == 'bound':
            ax.set_ylim(0.0, 1.05)
        elif name == 'missing':
            ax.set_ylim(0.0, max(1.0, float(np.nanmax(np.append(vals, 0.0)))) * 1.15)    # whole points, from 0
        else:
            ax.set_ylim(bottom=0.0)
    axes['bound'].set_xticks(pos)
    axes['bound'].set_xticklabels(alt.names, fontsize='x-small')
    for name in ('err', 'missing'):
        axes[name].tick_params(labelbottom=False)
    axes['gains'].text(0.0, 0.5, GAINS_WAIT, transform=axes['gains'].transAxes, ha='left', va='center',
                       fontsize='x-small', color='0.4', wrap=True)


# ---- the pages -----------------------------------------------------------------------------------------------------

ONE_POINT = mcacheck.Layout(
    'One point', build_one_point, draw_one_point,
    'The point picked in the spin box: its raw summed counts over Fit lines\' window (log y, black) with every '
    'shape\'s model; under it, per shape, its residuals (data − fit)/σ with a ±1 band. Each title gives five '
    'numbers with their noise band: χ²/dof (1 ± √(2/dof)), r1, the lag-1 correlation of the residuals (0 ± 1/√n), '
    'the runs test\'s z (0 ± 1), the even and the odd excess χ², and the area against Fit lines\' (%) with its '
    'stated error (%). The even and odd numbers are fitbench\'s, from the residuals within 300 eV of the line '
    'mirrored about its centre: even = Σ((r_hi + r_lo)/2)² − pairs/2, a symmetric misfit (the width or the core\'s '
    'shape); odd = Σ((r_hi − r_lo)/2)² − pairs/2, a lopsided one (a tail or the centre); each 0 ± √(pairs/2), '
    'approximately, as the mirrored pairs are interpolated. A shape outside its bands misfits this spectrum. A '
    'shape whose fit did not converge is drawn pale and dashed, its title giving fitbench\'s reason instead of '
    'the numbers.',
    pick_tip='The point shown on the One point page, counted in the order of the selection (the spectra Fit lines '
             'fitted). The pick is shared with the Fit check\'s spectrum box: picking here also moves the Fit check '
             'to this spectrum, and its panel (b) back to the sum', controls=False)

ALONG_SCAN = mcacheck.Layout(
    'Along the scan', build_along_scan, draw_along_scan,
    'Per shape, along the scan: (top) its area against Fit lines\' (%); (middle) its area over its own median along '
    'the scan (%), which takes out a shape\'s constant offset and shows what it does along the scan; (bottom) its '
    'χ²/dof, log y, dotted at 1. An open marker: a parameter of that fit sat at its bound; hover over a point for '
    'fitbench\'s words. A pale cross is fitbench\'s best try where a shape\'s fit did not converge; hover over it for fitbench\'s reason.', controls=False)

VS_RATE = mcacheck.Layout(
    'Shape against rate', build_vs_rate, draw_vs_rate,
    'The shapes\' rate parameters against the summed rate of the elements fitted (Mcps, the counts per second of '
    'preset time, dead time taken out): the tail\'s share of the line\'s area, the tail\'s length (keV), the step '
    'over the peak, and the broad Gaussian\'s share of the core, each for the shapes that have it; a line in the '
    'shape\'s colour is fitbench\'s curve against rate, the one its series fit uses (none, points only, where fewer '
    'than 5 points are free to make it). A parameter that '
    'grows with the rate is pile-up or the detector\'s response, not the sample. An open marker: the parameter sat '
    'at its bound, which, with no such feature in the spectrum, it often does: it is then not measured. The Voigt '
    'width is held, not fitted, so it is not drawn. Hover over a point for fitbench\'s words. A pale cross is fitbench\'s best try where a shape\'s fit did not converge; hover over it for fitbench\'s reason.',
    controls=False)

VS_COUNTS = mcacheck.Layout(
    'Misfit against counts', build_vs_counts, draw_vs_counts,
    'For every point and shape, χ²/dof and r1 (the lag-1 correlation of the residuals) against the line\'s top in '
    'counts, log x. The grey bands are the noise of a fit that is right: 1 ± √(2/dof) and 0 ± 1/√n, with the median '
    'dof and number of residuals. A shape that misfits only at high counts has the wrong shape, hidden by the noise '
    'at low counts. Hover over a point for fitbench\'s words. A pale cross is fitbench\'s best try where a shape\'s fit did not converge; hover over it for fitbench\'s reason.', controls=False)

HEALTH = mcacheck.Layout(
    'Fit health', build_health, draw_health,
    'Per shape, over the points fitted: the median stated error of the area (% of the area); how many points have '
    'an area but no stated error (fitbench could not state it: a singular or ill-conditioned fit); the share of '
    'points where a parameter sat at its bound. A shape with many missing errors or bounds is fitting more than the '
    'data hold. The per-element gain test is not drawn yet: it waits for fitbench\'s fit_element_gains, a separate '
    'call made on demand.', controls=False)

ALTERNATIVES = [ONE_POINT, ALONG_SCAN, VS_RATE, VS_COUNTS, HEALTH]
ALT_HOVER = (ALONG_SCAN, VS_RATE, VS_COUNTS)       #: the pages whose points give fitbench's words on hover

ALT_NAME = 'Alternative fits'
ALT_TIP = ('Five pages that compare fitbench\'s candidate line shapes (the Gaussian, Gaussian + low tail + step, and '
           'three richer shapes) on the spectra Fit lines fitted, picked in the page box. The button "Fit '
           'alternatives" fits them, in a worker process, on the raw summed counts of the elements in use, over Fit '
           'lines\' window, with the summed rates; Stop keeps the points fitted. Diagnostics: kept in memory only, '
           'not saved or exported, and Fit lines\' numbers are unchanged. One colour per shape on every page. Drawn '
           'only for the spectra fitted; after other scans, elements or values the pages say \'' + mcacheck.AGAIN +
           '\' and their tooltip says why. Shown only with the Preferences\' per-element fits on and a file of '
           'several elements. Until fitbench\'s function is there, the pages say only "' + ALT_WAITS + '" and the '
           'button is off: this tab ' + M.WAITS + '.')
ALT_PICK_TIP = ('The page drawn: ' + '; '.join('"%s"' % p.name for p in ALTERNATIVES) + '. Each item\'s tooltip says '
                'what its page shows.')
ALT_BUTTON_TIP = ('Fit fitbench\'s candidate shapes (lss_core.fitcore.shapes.fit_candidates_series) on each spectrum '
                  'Fit lines fitted: the raw summed counts of the elements in use, over Fit lines\' window, with the '
                  'summed rates. It runs in a worker process with its progress in the status bar; while it runs '
                  'this button reads "Stop", which keeps the points fitted so far. Fit lines\' results are not '
                  'changed. Nothing is saved: these are diagnostics.')
ALT_BUTTON_NEEDS = ('Fit lines first, with the per-element fits on: the alternative shapes are fitted on the spectra '
                    'Fit lines fitted, over its window.')
ALT_BUTTON_STOP = 'Stop the alternative fits; the points fitted so far are kept and drawn.'
