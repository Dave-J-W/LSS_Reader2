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

from views import plot as V

COLOURS = ['tab:blue', 'tab:orange', 'tab:green', 'tab:red', 'tab:purple', 'tab:brown', 'tab:pink', 'tab:olive']


@dataclass
class Layout:
    name: str                       # the sub-tab's label
    build: Callable                 # build(fig) -> dict of axes
    draw: Callable                  # draw(axes, state, part=None): part names one panel to redraw alone
    tip: str = ''                   # the sub-tab's tooltip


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
    _legend(ax, 'lower left')


def _panel_fit(axes, st, k):
    ax, rax = axes['b'], axes['pulls']
    i = int(st.get('picked', 0))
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
    ax.set_title('(b) spectrum %d of %d, %s' % (i + 1, len(fits), 'fitting...' if st.get('live') else 'as fitted'),
                 fontsize='small')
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
        _empty(ax, 'run Fit lines')
        return
    x = np.asarray(r['x'], float)
    groups = _groups(st)
    for g, (scan, idx) in enumerate(groups):
        idx = np.asarray(idx)
        tag = '' if len(groups) == 1 else ' pass %s' % scan
        V.points(ax, x[idx], r['y'][idx], r['dy'][idx], k=g, label='reader\'s fit' + tag)
        if r.get('xeray') is not None:                       # XeRay's and the side bands' own shapes, in the pass's colour
            V.points(ax, x[idx], r['xeray'][idx], None, k=g, fmt='x', ls='none', label='XeRay' if g == 0 else '_nolegend_')
        if r.get('net') is not None:
            V.points(ax, x[idx], r['net'][idx], None, k=g, fmt='+', ls='none', label='window − side bands' if g == 0 else '_nolegend_')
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
                    V.points(rax, x[i], (ratio[i] - ratio[j]) / sd, None, k=g, fmt='s', mfc='none', ls='none')
        V.ref_line(rax, y=0.0, colour_='0.7', ls='-')
        rax.set_ylabel('repeat − first (σ)')
    _legend(ax, 'best')


FIT_CHECK = Layout(
    'Fit check', build_fit_check, draw_fit_check,
    'The fit, checked four ways (#354): (a) the sum of the selected spectra as fitted, log y, the fit windows shaded '
    'and the line, its partner, the elastic and their Si escapes marked; (b) one fit with its pulls, (data − model)/σ '
    '(pick it with the spin box or by clicking a point in (c); after Fit lines it steps through every fit as they '
    'come in); (c) the result, the line\'s intensity, with XeRay (×) and a window sum minus side bands (+) as '
    'independent checks, repeats in their own colours and Qc dotted; (d) the partner line\'s ratio (Kβ/Kα, Lβ1/Lα) '
    'with the tabulated ratio. Drawn only while shown.')

LAYOUTS = [FIT_CHECK]
