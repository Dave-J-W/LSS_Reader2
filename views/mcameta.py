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

The Compare presets sub-tab, which replaced the Alternative fits (#636 §4), is views/mcacompare.py.
"""
import numpy as np

import mcacheck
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


# The experiment layout's Fluorescence page (expgui/fluo.py) still shows a tab of this name in its waiting state
# until task 6 of the compare-view plan gives it the Compare presets tab; these three go then.
ALT_NAME = 'Alternative fits'
ALT_WAITS = "waits for fitbench's shapes"
ALT_TIP = ('The Alternative fits were replaced by Compare presets on the main window\'s MCA tab (#636 §4, the MCA fit '
           'options as presets); this layout gets the same tab next. Nothing is drawn here.')
