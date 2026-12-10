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
"""
import textwrap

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
        text = name + '\n' + textwrap.fill('method: ' + st['method'], 150)
    fig.suptitle(text, fontsize='small')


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

def build_vs_sum(fig):
    """Three panels along the scan, sharing x: 'offset', 'fwhm', 'chi2'."""
    fig.set_layout_engine('constrained')
    off = fig.add_subplot(3, 1, 1)
    fwhm = fig.add_subplot(3, 1, 2, sharex=off)
    chi2 = fig.add_subplot(3, 1, 3, sharex=off)
    return dict(offset=off, fwhm=fwhm, chi2=chi2)


def draw_vs_sum(axes, st, part=None):
    for ax in axes.values():
        ax.clear()
    fig = axes['offset'].figure
    for leg in list(fig.legends):           # the figure's legend, under the panels: drawn anew
        leg.remove()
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
    for ax in axes.values():
        _small(ax)
    handles, labels = axes['fwhm'].get_legend_handles_labels()   # the seven and the sum, once, under the panels
    fig.legend(handles, labels, loc='outside lower center', ncol=len(labels), frameon=False, fontsize='x-small')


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
    'its bound or was pulled toward the sum.', controls=False)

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
       'rise with the count rate are pile-up; an open marker is a point where fitbench held a parameter at its bound '
       'or pulled it. '
       '"Does the sum lose anything?": the 7 elements added against fitbench\'s free fit of the sum, and that free '
       'fit against Fit lines\' sum, each in its error. Points beyond the ±2 band: the sum loses or gains area '
       'against the elements (first trace), or the free fit against Fit lines (second). The summing cost, on the '
       'right axis, is what summing costs in fit quality. '
       'Drawn only for the spectra the per-element fits were made of; after Centre, All, other scans or another '
       'monitor the pages say \'' + mcacheck.AGAIN + '\' and their tooltip says why. Shown only with the '
       'Preferences\' per-element fits on and a file of several elements.')
PICK_TIP = 'The page drawn: ' + '; '.join('"%s"' % p.name for p in ELEMENT_CHECKS) + '. Both are along the scan.'
