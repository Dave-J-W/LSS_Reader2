"""The MCA tab's sub-tab layouts (#354; the owner, 2026-12-01: "shaded fit windows, k_beta/K_alpha ratio plot, a
place to put a single fit for close inspection with residuals, and the requisite xfntr result ... prepare for more
sub-tab layouts which I will explain later").

A layout is a name, a function that builds its axes in a figure, and a function that draws them from one shared
state (``MainWindow.mcaCheckState``). ``LAYOUTS`` lists them, so a new layout is a new entry here and nothing else:
the window makes a sub-tab for each. Energies in the state are in keV (the core's); a layout draws them times
``state['k']`` (1000: the MCA tab's eV; 1 on the channel axis).

The first layout, "Fit check" (2 × 2):
  (a) the sum of the selected spectra as fitted (escapes stripped), log y, the fit windows shaded, markers for the
      line, its partner, the elastic and the Si escapes of the line and of the elastic;
  (b) one fit: the picked spectrum as the fit saw it, with error bars, over its window; the fitted line plus
      background, the background dashed, χ²/dof in the legend, and the pulls (data − model)/σ below;
  (c) the result: the line's intensity against the x axis (Fit lines), with XeRay (×) and a window sum minus a
      straight side-band background (+) beside it; repeated scans in their own colours; the critical Qz dotted;
  (d) the partner/main ratio per spectrum (Kβ/Kα, Lβ1/Lα) with its error, the tabulated ratio, and on a right axis
      repeat − first in σ when repeats are selected (a repeat: a second pass over the Qz range).
"""
from dataclasses import dataclass
from typing import Callable

import numpy as np

from lss_core import plotstyle as S
from views import plot as V

@dataclass
class Layout:
    name: str                       # the sub-tab's label
    build: Callable                 # build(fig) -> dict of axes
    draw: Callable                  # draw(axes, state, part=None): part names one panel to redraw alone
    tip: str = ''                   # the sub-tab's tooltip, and its item's in a page picker: one short sentence (rule 9)
    pick_tip: str = ''              # the tooltip of its spectrum spin box ('': the Fit check's)
    controls: bool = True           # with Play and the partner window (the Fit check's); False: the spin box only
    key: str = ''                   # the Addendum entry of the sub-tab's tooltip, and of its picker item's (rule 9)
    pick_key: str = ''              # and of its spin box's ('': none)
    part_axes: tuple = ()           # the axes draw(..., part='b') changes, alone (#743: a play step redraws only them)

    def item_tip(self):
        """The tooltip of this page's item in a page picker (a combo item has no property for a key): the short
        ``tip`` and the pointer to the entry ``key``, or the tip alone where there is no entry (#719)."""
        from views import addendumtip
        return addendumtip.text(self.tip, self.key) if self.key else self.tip


AGAIN = 'fit lines again for these spectra'     # per-element fits kept for other spectra (#570); why: the tooltip
# the element sub-tabs stay with the per-element fits off (#738, the owner's spec of 2026-12-17) and say so
ELEMENTS_OFF = 'per-element fits are off (Fit setup › Checks and output › Per-element fits)'
LIVE_NOT_YET = 'not fitted yet (%s)'     # #743: the Elements page while Fit lines runs, at a spectrum still to come


NOTE_COLOUR = '#b91c1c'     # panel (a)'s note where the sum's model goes below zero (#762's follow-up)
NOTE_RISE = 16.0            # points above the frame: over the title (its pad and its small type)


def _empty(ax, text):
    ax.text(0.5, 0.5, text, transform=ax.transAxes, ha='center', va='center', color='0.4', wrap=True)


# ---- Fit check ---------------------------------------------------------------------------------------------------

def build_fit_check(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(2, 2)
    a = fig.add_subplot(gs[0, 0])
    sub = gs[0, 1].subgridspec(2, 1, height_ratios=[3, 1], hspace=0.0)
    b = fig.add_subplot(sub[0])
    pulls = fig.add_subplot(sub[1], sharex=b)
    pulls._lss_inset = True                 # Plot options leave the pulls strip as drawn, as the residual strips
    c = fig.add_subplot(gs[1, 0])
    d = fig.add_subplot(gs[1, 1])
    return dict(a=a, b=b, pulls=pulls, c=c, d=d)


def _legend(ax, loc):
    """The toolkit's legend (no frame, one marker an entry) in the panels' small type."""
    leg = V.legend(ax, loc=loc)
    for t in leg.get_texts():
        t.set_fontsize('x-small')
    return leg


def draw_fit_check(axes, st, part=None):
    parts = ('a', 'b', 'c', 'd') if part is None else (part,)
    for p in parts:
        for name in ((p, 'pulls') if p == 'b' else (p,)):
            axes[name].clear()
            axes[name]._lss_inset = name == 'pulls'
    if not st or not st.get('spectra'):
        for p in parts:
            _empty(axes[p], 'Select MCA spectra and run Fit lines')
        return
    k = st['k']
    for p in parts:
        {'a': _panel_sum, 'b': _panel_fit, 'c': _panel_result, 'd': _panel_ratio}[p](axes, st, k)


def _panel_sum(axes, st, k):
    ax = axes['a']
    e, y = st['e'], st['sum']
    ok = y > 0
    V.points(ax, e[ok] * k, y[ok], None, colour_='0.2', joined=True, markers=False,
             label='sum of %d, as fitted' % len(st['spectra']))
    ax.set_yscale('log')
    for lo, hi, colour, label in st.get('windows', []):
        ax.axvspan(lo * k, hi * k, color=colour, alpha=0.18, label=label)
    for energy, label in st.get('markers', []):
        V.ref_line(ax, x=energy * k, colour_='#7b3294', ls=':')
        ax.annotate(label, (energy * k, 1.0), xycoords=('data', 'axes fraction'), xytext=(2, -3),
                    textcoords='offset points', rotation=90, ha='left', va='top', fontsize='x-small', color='#7b3294')
    span = st.get('view')
    if span:
        ax.set_xlim(span[0] * k, span[1] * k)
        inside = (e >= span[0]) & (e <= span[1]) & ok
        if inside.any():
            ax.set_ylim(0.7 * y[inside].min(), 1.6 * y[inside].max())
    ax.set_xlabel(st['xlabel'])
    ax.set_ylabel('Intensity (sum)')
    ax.set_title('(a) the sum, fit windows shaded', fontsize='small')
    if st.get('sum_note'):              # #762's follow-up: the sum's model below zero (fitlines.check_fits): outside
        #   the frame, a line above the title at its right end, where it covers no data, no marker's label and
        #   not the title, which spans nearly the panel's width at the window's size; the sentence is in Messages
        ax.annotate(st['sum_note'], (1.0, 1.0), xycoords='axes fraction', xytext=(0, NOTE_RISE),
                    textcoords='offset points', ha='right', va='bottom', fontsize='x-small', color=NOTE_COLOUR)
    _legend(ax, 'lower left')


def _panel_element(axes, st, k, e):
    """(b) showing one element's spectrum, opened from the Elements page: its data, its fit and pulls, and its I."""
    ax, rax = axes['b'], axes['pulls']
    i = int(st.get('picked', 0))
    point = st['elements_at'](i)
    series = point['series'].get(e) if point else None
    if series is None:
        _empty(ax, 'element %d is absent at this spectrum' % e)
        return
    _element_data(ax, rax, st, k, e, series, point['each'][e], S.ELEMENT_COLOURS[e - 1])
    ax.set_ylabel('Intensity')
    method = st.get('method')
    method = method() if callable(method) else method     # #743: Fit lines' live words, read as the panel is drawn
    why = st.get('b_why')
    why = ' (%s)' % why(i) if callable(why) else ''        # #743 ruling 2: why this element, while the elements come
    ax.set_title('(b) element %d of spectrum %d%s, %s\nmethod: %s' % (e, i + 1, why, _flag_text(point['each'][e]),
                                                                      method or 'none'), fontsize='small')
    ax.tick_params(labelbottom=False)
    rax.set_ylabel('pull')
    rax.set_xlabel(st['xlabel'])


def _panel_fit(axes, st, k):
    ax, rax = axes['b'], axes['pulls']
    i = int(st.get('picked', 0))
    be = st.get('b_element')
    be = be(i) if callable(be) else be      # #743 ruling 2: while the elements come, the element of spectrum i
    if be and st.get('elements_at') and st['elements_at'](i) is not None:
        _panel_element(axes, st, k, be)
        return
    if be and st.get('elements_stale') and st['elements_stale'](i):
        _empty(ax, AGAIN)           # the element's kept fit is of other spectra; the tooltip says why
        return
    fits = st.get('fits') or []
    if not fits or i >= len(fits) or fits[i] is None:
        _empty(ax, 'no reader\'s fit for this spectrum' if fits else 'run Fit lines')
        return
    f, d = fits[i], st['spectra'][i]
    xeray = not hasattr(f, 'background_at')        # Fit lines running: XeRay's fit until the reader's comes
    if xeray and not f.ok:
        _empty(ax, 'XeRay: %s; the reader\'s fit is to come' % (f.message or 'no fit'))
        return
    lo, hi = f.window
    w = (d[:, 0] >= lo) & (d[:, 0] <= hi)
    x, y, s = d[w, 0], d[w, 1], d[w, 2]
    xx = np.linspace(lo, hi, max(300, 8 * int(w.sum())))
    V.points(ax, x * k, y, s, k=0, label=st['labels'][i])
    V.fit_line(ax, xx * k, f.model(xx), colour_='0.45' if xeray else 'k', ls='-',
               label='XeRay\'s fit (the reader\'s to come)' if xeray else 'fit, χ²/dof %.3g' % f.chi2_dof)
    V.fit_line(ax, xx * k, f.slope * xx + f.const if xeray else f.background_at(xx), colour_='0.4', ls='--',
               label='background')
    ax.set_ylabel('Intensity')
    state = st.get('stopped') or ('fitting...' if st.get('live') else 'as fitted')     # #743 (e): the stopped mark
    ax.set_title('(b) spectrum %d of %d, %s' % (i + 1, len(fits), state), fontsize='small')
    _legend(ax, 'upper right')
    ax.tick_params(labelbottom=False)
    sg = np.where(s > 0, s, np.nan)
    pull = (y - f.model(x)) / sg
    V.ref_line(rax, y=0.0, colour_='0.5', ls='-')
    V.points(rax, x * k, pull, None, k=0)
    rax.set_ylabel('pull')
    rax.set_xlabel(st['xlabel'])
    m = np.nanmax(np.abs(pull)) if np.isfinite(pull).any() else 1.0
    lim = max(3.0, 1.1 * m)
    rax.set_ylim(-lim, lim)
    rax.set_yticks([-round(lim), 0, round(lim)])


def _groups(st):
    """The passes over the Qz range: (pass number from 1, its spectra's indices). A new pass starts where Qz steps
    back down (a repeat of the range), whatever the scans (XFNTR takes one scan per Qz); each pass its own colour."""
    q = np.asarray(st.get('qz') if st.get('qz') is not None else np.arange(len(st['spectra'])), float)
    out, cur = [], [0]
    for i in range(1, len(q)):
        if q[i] < q[i - 1] - 1e-4:
            out.append(cur)
            cur = []
        cur.append(i)
    out.append(cur)
    return list(enumerate(out, 1))


def _panel_result(axes, st, k):
    ax = axes['c']
    r = st.get('rows')
    if r is None or not len(r['x']):
        _empty(ax, st.get('rows_why') or 'run Fit lines')     # #743: "Fit lines: 0 of 9 fitted" while it runs
        return
    x = np.asarray(r['x'], float)
    groups = _groups(st)
    for g, (scan, idx) in enumerate(groups):
        idx = np.asarray(idx)
        tag = '' if len(groups) == 1 else ' pass %s' % scan
        V.points(ax, x[idx], r['y'][idx], r['dy'][idx], k=g, label='reader\'s fit' + tag)
        if r.get('xeray') is not None:   # XeRay's and the side bands' own shapes and sizes (thin glyphs), the pass's colour
            V.points(ax, x[idx], r['xeray'][idx], None, k=g, fmt='x', ms=6, ls='none', label='XeRay' if g == 0 else '_nolegend_')
        if r.get('net') is not None:
            V.points(ax, x[idx], r['net'][idx], None, k=g, fmt='+', ms=7, ls='none', label='window − side bands' if g == 0 else '_nolegend_')
    if st.get('qc') and r.get('xname') == 'qz':
        V.ref_line(ax, x=st['qc'], colour_='0.3', ls=':', label='Qc %.4g' % st['qc'])
    ax.set_xlabel(r.get('xlabel', 'x'))
    ax.set_ylabel('Line intensity')
    ax.set_title('(c) the result', fontsize='small')
    _legend(ax, 'best')


def _panel_ratio(axes, st, k):
    ax = axes['d']
    pr = st.get('partner')
    r = st.get('rows')
    if not pr or r is None:
        _empty(ax, st.get('partner_why') or 'no partner line known for this line')
        return
    x = np.asarray(r['x'], float)
    ratio, err = pr['ratio'], pr['ratio_err']
    groups = _groups(st)
    for g, (scan, idx) in enumerate(groups):
        idx = np.asarray(idx)
        V.points(ax, x[idx], ratio[idx], err[idx], k=g,
                 label='%s/%s' % (pr['partner'], pr['main']) + ('' if len(groups) == 1 else ' pass %s' % scan))
    if pr.get('table') is not None:
        V.ref_line(ax, y=pr['table'], colour_='k', ls='--', label='table %.3f (PyMca)' % pr['table'])
    ax.set_xlabel(r.get('xlabel', 'x'))
    ax.set_ylabel('%s / %s' % (pr['partner'], pr['main']))
    ax.set_title('(d) %s: %s / %s' % (pr['element'], pr['partner'], pr['main']), fontsize='small')
    if len(groups) > 1:                                       # repeat − first, in σ, on a right axis
        first = np.asarray(groups[0][1])
        rax = ax.twinx()
        rax._lss_inset = True
        for g, (scan, idx) in enumerate(groups[1:], 1):
            for i in idx:
                j = first[np.argmin(np.abs(x[first] - x[i]))]
                sd = np.hypot(err[i], err[j])
                if sd > 0 and np.isfinite(sd):
                    V.points(rax, x[i], (ratio[i] - ratio[j]) / sd, None, k=g, fmt='s', mfc='none', ms=5, ls='none')
        V.ref_line(rax, y=0.0, colour_='0.7', ls='-')
        rax.set_ylabel('repeat − first (σ)')
    _legend(ax, 'best')



# ---- Elements (#570) ---------------------------------------------------------------------------------------------

def build_elements(fig):
    """2 x 4 panels: elements 1 to 7 and, last, the sum, each with its pulls strip under it ('eN', 'eN_pulls', 's',
    's_pulls')."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(2, 4)
    axes = {}
    for k, name in enumerate(['e%d' % e for e in range(1, 8)] + ['s']):
        sub = gs[k // 4, k % 4].subgridspec(2, 1, height_ratios=[3, 1], hspace=0.0)
        axes[name] = fig.add_subplot(sub[0])
        axes[name + '_pulls'] = fig.add_subplot(sub[1], sharex=axes[name])
        axes[name + '_pulls']._lss_inset = True
    return axes


def _window(st, d):
    """The energy window (keV) the panels show: the fit's, else the view, else the whole spectrum."""
    if st.get('windows'):
        return st['windows'][0][0], st['windows'][0][1]
    if st.get('view'):
        return st['view']
    return d[0, 0], d[-1, 0]


def _flag_text(g):
    """An element's flags, for a title: the flag of the fit (0 a value, 1 none) and, where known, the centre offset
    (eV, against the sum's free centre), the fit code's words (short: 'pulled', 'at its bound: fwhm') and, on a line of
    its own, the summing cost (the reduced chi2 excess of the sum minus that of the elements)."""
    from lss_core.mcaelements_fit import short_word
    out = ['value' if g.get('flag', 1) == 0 else 'no value']
    co, sc = g.get('centre_offset', np.nan), g.get('summing_cost', np.nan)
    if np.isfinite(co):
        out.append('centre %+.0f eV' % (co * 1000.0))
    out += [short_word(w) for w in g.get('words') or [] if w != 'absent']
    text = ', '.join(out)
    if np.isfinite(sc):
        text += '\nsumming cost %.2g (reduced \u03c7\u00b2 excess, sum \u2212 elements)' % sc
    return text


def _data_fit_pulls(ax, rax, st, k, d, f, colour):
    """One spectrum ``d`` (keV, y, sigma) with error bars over the fit's window (else the page's), its fit ``f`` (a
    ``peaks.FitResult``, or None) and its pulls (data - model)/sigma in ``rax``: the one drawing of the sum's panel
    and the elements' (the Elements page and (b)). True when a fit was drawn."""
    fitted = f is not None and hasattr(f, 'model')
    lo, hi = f.window if fitted else _window(st, d)
    w = (d[:, 0] >= lo) & (d[:, 0] <= hi)
    V.points(ax, d[w, 0] * k, d[w, 1], d[w, 2], colour_=colour)
    if not fitted:
        return False
    xx = np.linspace(lo, hi, max(300, 8 * int(w.sum())))
    V.fit_line(ax, xx * k, f.model(xx), colour_='k', ls='-')
    sg = np.where(d[w, 2] > 0, d[w, 2], np.nan)
    pull = (d[w, 1] - f.model(d[w, 0])) / sg
    V.ref_line(rax, y=0.0, colour_='0.5', ls='-')
    V.points(rax, d[w, 0] * k, pull, None, k=0)
    m = np.nanmax(np.abs(pull)) if np.isfinite(pull).any() else 1.0
    lim = max(3.0, 1.1 * m)
    rax.set_ylim(-lim, lim)
    return True


def _element_data(ax, rax, st, k, e, series, g, colour):
    """One element's own spectrum, its fit and pulls (its ``result``, kept from the fit in memory), and its fitted
    intensity as text."""
    fitted = _data_fit_pulls(ax, rax, st, k, series, g.get('result'), colour)
    I, dI = g.get('I', np.nan), g.get('dI', np.nan)
    ax.text(0.97, 0.95, 'I = %.4g ± %.2g' % (I, dI) if np.isfinite(I) else 'I = none', transform=ax.transAxes,
            ha='right', va='top', fontsize='x-small')
    if not fitted:
        rax.text(0.5, 0.5, 'no fit curve (not kept)', transform=rax.transAxes, ha='center', va='center',
                 fontsize='x-small', color='0.4')


def draw_elements(axes, st, part=None):
    for ax in axes.values():
        ax.clear()
    for name, ax in axes.items():
        ax._lss_inset = name.endswith('_pulls')
    fig = axes['s'].figure
    point = st['elements_at'](int(st.get('picked', 0))) if st and st.get('elements_at') else None
    title = ''
    if point is not None and st.get('live_note'):              # #743: how far the live fits have got, or the mark
        title = 'per-element fits, %s' % st['live_note']
    elif point is not None and st.get('method'):
        title = 'per-element fits, method: %s' % st['method']
    fig.suptitle(title, fontsize='small')
    if not st or not st.get('spectra') or point is None:
        stale = st.get('elements_stale') if st else None
        # fits kept for other spectra (other elements, scans or values): not drawn here; the tooltip says why
        text = (ELEMENTS_OFF if st and st.get('elements_off') else
                LIVE_NOT_YET % st['live_note'] if st and st.get('live_note') and st.get('spectra') else
                AGAIN if stale and st.get('spectra') and stale(int(st.get('picked', 0)))
                else 'run Fit lines with the per-element option')
        for name in ('e%d' % e for e in range(1, 8)):
            _empty(axes[name], text)
        _empty(axes['s'], 'sum')
        return
    k = st['k']
    i = int(st.get('picked', 0))
    for e in range(1, 8):
        ax, rax = axes['e%d' % e], axes['e%d_pulls' % e]
        g = point['each'].get(e)
        series = point['series'].get(e)
        if g is None or series is None:
            _empty(ax, 'absent at this point')
            ax.set_title('element %d: absent' % e, fontsize='x-small')
            continue
        _element_data(ax, rax, st, k, e, series, g, S.ELEMENT_COLOURS[e - 1])
        ax.set_title('element %d: %s' % (e, _flag_text(g)), fontsize='x-small')
        ax.tick_params(labelbottom=False, labelsize='x-small')
        rax.tick_params(labelsize='x-small')
    ax, rax = axes['s'], axes['s_pulls']
    fits = st.get('fits') or []
    f = point.get('sum_result') or (fits[i] if i < len(fits) else None)
    fitted = _data_fit_pulls(ax, rax, st, k, st['spectra'][i], f, '0.2')
    comb = point['combined']
    ax.text(0.97, 0.95, 'combined I = %.4g ± %.2g' % (comb['I'], comb['dI']) if np.isfinite(comb['I'])
            else 'combined: no value', transform=ax.transAxes, ha='right', va='top', fontsize='x-small')
    free = point.get('sum_result') is not None
    ax.set_title('sum: %s' % (('the fit code\'s free fit' if free else 'the reader\'s fit') if fitted else 'no fit shown'),
                 fontsize='x-small')
    ax.tick_params(labelbottom=False, labelsize='x-small')
    rax.tick_params(labelsize='x-small')
    rax.set_xlabel(st['xlabel'], fontsize='x-small')
    for e in range(1, 8):
        axes['e%d_pulls' % e].set_ylabel('pull', fontsize='x-small')
    rax.set_ylabel('pull', fontsize='x-small')


ELEMENTS = Layout(
    'Elements', build_elements, draw_elements,
    'The seven detector elements and the sum at the spectrum picked, each with its fit and pulls.',
    pick_tip='The spectrum whose elements and sum the eight panels show, counted in the order of the selection; the '
             'Fit check\'s spin box picks the same one',
    controls=False, key='exp.fluo.elements-card')


FIT_CHECK = Layout(
    'Fit check', build_fit_check, draw_fit_check,
    'The fit checked four ways: the sum as fitted, one fit with its pulls, the result and the partner line\'s ratio.',
    key='exp.fluo.check-card', part_axes=('b', 'pulls'))


LAYOUTS = [FIT_CHECK]
