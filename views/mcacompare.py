"""The MCA tab's "Compare presets" sub-tab (#636 §4, the spec of the MCA fit options as presets; it replaced #577's
Alternative fits): nine pages, D1 to D9, picked in the sub-tab's page picker and drawn from the kept comparison
(lss_core.mcacompare.CompareData) that the fit code's ``fitcore.presets.compare`` made (gidder's). No fit and no statistic
is made here: every number is compare's, read through lss_core.mcacompare.

Each page is a ``mcacheck.Layout`` (``build(fig)`` -> axes, ``draw(axes, st, part=None)``); the state ``st`` is the
window's ``mcaCompareState`` (or the experiment layout's):

- ``cmp``: the CompareData when it is of the spectra on show, else None; ``why`` and ``why_tip``: why a kept one is
  not drawn ('' when it is, or when none is kept);
- ``waits``: True while ``lss_core.fitcore.presets`` has no ``compare`` (the pages say ``WAITS_TEXT``; the tooltips
  say ``lss_core.mcacompare.WAITS``);
- ``picked``: the point of the spin box (D1, D7), ``spectra`` the points it counts; ``xkey``, ``xlabel``: the MCA tab's
  x axis, as ``views.mcameta.x_axis`` gives it.

One colour per preset (``CompareData.colour``, ``lss_core.plotstyle.PRESET_COLOURS``), the same on every page; every
legend names the presets, and every axis that is a difference names its reference preset.
"""
import numpy as np

import mcacheck
from lss_core import mcacompare as MC
from lss_core import plotstyle as S
from views import plot as V

WAITS_TEXT = "waits for the fit code's compare"   #: on the canvas (rule 9); the why (MC.WAITS) is in the tooltips
NONE_YET = 'press "Compare" after Fit lines'
AGAIN = 'compare again for these spectra'     #: a comparison kept of other spectra; the why in the tooltip
NO_FIT = 'no preset gave a fit'
NO_PARAM = 'no preset compared has this parameter'
MAX_PANELS = MC.MAX_PRESETS                   #: D1's residual panels, one per preset
STALE = 'the comparison kept is not of the spectra on show'     #: both views' words, with the reason after a colon
OTHER_RESULT = 'another result is on show'    #: the experiment layout's reason (a comparison is kept per result)


def stale_why(reason=''):
    """Why Element checks draws nothing for a compared preset (both views): ``STALE``, then ': ``reason``' where one is
    known (the window's mcaCompareState why, the layout's ``OTHER_RESULT``)."""
    return STALE + (': ' + reason if reason else '')


def stale_tip(reason=''):
    """The Compare presets pages' tooltip while they say ``AGAIN`` (both views): ``stale_why`` and what to do."""
    why = stale_why(reason)
    return why[0].upper() + why[1:] + '. Press "Compare" again for these spectra.'


def message(st):
    """The words a page shows, centred, instead of its traces; '' when it draws them."""
    if not st or st.get('waits'):
        return WAITS_TEXT
    if st.get('cmp') is None:
        return AGAIN if st.get('why') else NONE_YET
    if not st['cmp'].drawn():
        return NO_FIT
    return ''


def gaps(cd):
    """What is missing from a comparison, in a few words: the presets a Stop left unfitted, those that failed."""
    stopped = [n for n in cd.names if str(getattr(cd.row(n), 'failed', '') or '') == 'stopped']
    failed = [n for n in cd.failed_names() if n not in stopped]
    out = []
    if stopped:
        out.append('stopped: %d of %d presets not fitted' % (len(stopped), len(cd.names)))
    if failed:
        out.append('failed: ' + ', '.join(failed))
    return '; '.join(out)


def _title(fig, st, name, drawn):
    """The page's name and its reference; on a second line, what is missing (``gaps``)."""
    text = ''
    if drawn:
        cd = st['cmp']
        text = '%s · reference: %s' % (name, cd.reference)
        g = gaps(cd)
        if g:
            text += '\n' + g
    fig.suptitle(text, fontsize='small', wrap=True)


def _small(ax):
    ax.tick_params(labelsize='x-small')


def _x(st):
    cd = st['cmp']
    return np.asarray(cd.x.get(st.get('xkey') or 'frame', cd.frame), float)


def _reset(axes):
    """Every axes cleared, with no hover points left from the last drawing."""
    for ax in axes.values():
        ax.clear()
        ax._lss_cmp_points = []


def _register(ax, name, x, y):
    """Preset ``name``'s points as drawn on ``ax`` (point i at x[i], y[i]), for ``point_words``."""
    ax._lss_cmp_points = getattr(ax, '_lss_cmp_points', []) + [(name, np.asarray(x, float), np.asarray(y, float))]


def _key(axes, sources):
    """One legend of everything labelled on ``sources``' axes, once each, in the strip 'key' under the panels."""
    handles, labels = [], []
    for ax in sources:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    if handles:
        axes['key'].legend(handles, labels, loc='center', ncol=min(len(labels), 3), frameon=False,
                           fontsize='x-small')


def _trace(ax, x, y, open_, colour, label, joined=True):
    """A preset's trace: thin lines and filled markers, open (``mfc='none'``) where ``open_`` is True (a parameter at
    its bound)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.asarray(open_, bool) if open_ is not None and len(open_) == len(y) else np.zeros(len(y), bool)
    ax.plot(x, y, '-o' if joined else 'o', color=colour, lw=S.LINE_LW, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc=colour,
            mec=colour, markevery=list(~m), label=label)
    if m.any():
        ax.plot(x[m], y[m], 'o', ls='none', color=colour, ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none', mec=colour,
                label='_nolegend_')


def _strip(fig, gs):
    k = fig.add_subplot(gs)
    k.axis('off')
    k._lss_inset = True                  # Plot options leave it as drawn
    return k


def _fmt(v, f='%.3g'):
    return f % v if v is not None and np.isfinite(v) else 'n/a'


def point_words(axes, st, ev, tol_px=6.0):
    """The hover text at mouse event ``ev`` on a page of ``HOVER``: '<preset>, point k (frame f): <compare's words>;
    at its bound: <names>' for the point drawn nearest ``ev`` within ``tol_px`` pixels; '' far from every point or with
    nothing drawn."""
    if not st or st.get('cmp') is None or ev is None or ev.inaxes is None:
        return ''
    ax = ev.inaxes
    if not any(a is ax for a in axes.values()):
        return ''
    cd = st['cmp']
    best = None
    for name, x, y in getattr(ax, '_lss_cmp_points', []):
        ok = np.isfinite(x) & np.isfinite(y)
        if not ok.any():
            continue
        with np.errstate(all='ignore'):
            pts = ax.transData.transform(np.column_stack([np.where(ok, x, 0.0), np.where(ok, y, 0.0)]))
        dist = np.where(ok & np.isfinite(pts).all(axis=1), np.hypot(pts[:, 0] - ev.x, pts[:, 1] - ev.y), np.inf)
        i = int(np.argmin(dist))
        if dist[i] <= tol_px and (best is None or dist[i] < best[0]):
            best = (dist[i], name, i)
    if best is None:
        return ''
    _, name, i = best
    words = MC.point_lists(cd, name, 'words')[i]
    bound = MC.point_lists(cd, name, 'at_bound')[i]
    said = '; '.join(words) if words else "no words from compare"
    if bound:
        said += '; at its bound: ' + ', '.join(bound)
    return '%s, point %d (frame %g): %s' % (name, i + 1, cd.frame[i], said)


# ---- D1 One point ---------------------------------------------------------------------------------------------------

COMPONENTS = (('core', 'core', ':'), ('tail', 'tail', '--'), ('step', 'step', '-.'),
              ('background', 'background', (0, (1, 1))), ('held', 'held scatter (elastic + Compton)', (0, (3, 1, 1, 1))))


def one_point_numbers(cd, name, i):
    """The residual panel's title of preset ``name`` at point ``i``, two lines: χ²/dof with its noise band 1 ± √(2/dof),
    the lag-1 correlation (0 ± 1/√n), the runs z (0 ± 1); the area against the reference's (%) and its stated error (%
    of the area). All compare's."""
    def g(key):
        return MC.stat(cd, name, key)[i]
    c, dof, r1, n, z = g('chi2_dof'), g('dof'), g('r1'), g('n'), g('runs_z')
    al = MC.along(cd, name)
    with np.errstate(all='ignore'):
        err = 100.0 * al['err'][i] / abs(al['area'][i])
        band = np.sqrt(2.0 / dof) if dof > 0 else np.nan
        nb = 1.0 / np.sqrt(n) if n > 0 else np.nan
    return ('χ²/dof %s (1 ± %s) · lag-1 %s (0 ± %s) · runs z %s (0 ± 1)\narea %s %% against %s, stated error %s %%'
            % (_fmt(c), _fmt(band, '%.2g'), _fmt(r1, '%.2g'), _fmt(nb, '%.2g'), _fmt(z, '%.2g'),
               _fmt(al['vs_ref_pct'][i], '%+.2f'), cd.reference, _fmt(err, '%.2g')))


def build_one_point(fig):
    """The spectrum, 'spec'; under it one residual panel per preset, 'r0' to 'r7', sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(MAX_PANELS + 2, 1, height_ratios=[2.4] + [1] * MAX_PANELS + [0.4])
    spec = fig.add_subplot(gs[0])
    out = dict(spec=spec)
    for k in range(MAX_PANELS):
        out['r%d' % k] = fig.add_subplot(gs[1 + k], sharex=spec)
    out['key'] = _strip(fig, gs[-1])
    return out


def draw_one_point(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['spec'].figure
    text = message(st)
    for k in range(MAX_PANELS):
        axes['r%d' % k].set_visible(not text)
    if text:
        _title(fig, st or {}, 'D1 One point', False)
        mcacheck._empty(axes['spec'], text)
        return
    cd = st['cmp']
    i = min(max(int(st.get('picked') or 0), 0), cd.P - 1)
    _title(fig, st, 'D1 One point: spectrum %d of %d (frame %g)' % (i + 1, cd.P, cd.frame[i]), True)
    ax = axes['spec']
    got = {n: MC.curves(cd, n, i) for n in cd.names}
    base = got.get(cd.reference) or next((c for c in got.values() if c is not None), None)
    if base is None:
        mcacheck._empty(ax, 'no preset has a fit at point %d' % (i + 1))
    else:
        ax.plot(base['x'], base['data'], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW, mfc='none',
                label='the data (as fitted)')
    for n in cd.names:
        c = got[n]
        if c is not None:
            ax.plot(c['x'], c['model'], '-', color=cd.colour(n), lw=S.FIT_LW, label=n)
    ref = got.get(cd.reference)
    if ref is not None:
        for key, label, ls in COMPONENTS:
            y = np.asarray(ref.get(key) if ref.get(key) is not None else [], float)
            if y.size and np.isfinite(y).any() and np.nanmax(np.abs(y)) > 0:
                ax.plot(ref['x'], y, ls=ls, color=cd.colour(cd.reference), lw=S.LINE_LW,
                        label='%s: %s' % (cd.reference, label))
    if base is not None and (np.asarray(base['data'], float) > 0).any():
        ax.set_yscale('log', nonpositive='mask')
    ax.set_ylabel('counts', fontsize='x-small')
    ax.tick_params(labelbottom=False)
    _small(ax)
    shown = cd.names[:MAX_PANELS]
    for k in range(MAX_PANELS):
        r = axes['r%d' % k]
        r.set_visible(k < len(shown))
        if k >= len(shown):
            continue
        n = shown[k]
        c = got[n]
        if c is not None:
            r.axhspan(-1.0, 1.0, color='0.88', lw=0, zorder=0)
            V.ref_line(r, y=0.0, colour_='0.4', ls='-')
            r.plot(c['x'], c['pearson'], '-', color=cd.colour(n), lw=S.LINE_LW, drawstyle='steps-mid')
            said = one_point_numbers(cd, n, i)
        else:
            said = str(getattr(cd.row(n), 'failed', '') or '') or 'no fit at this point'
        r.set_title('%s: %s' % (n, said), fontsize='xx-small', loc='left')
        r.set_ylabel('(d−m)/σ', fontsize='xx-small')
        _small(r)
        last = k == len(shown) - 1
        r.tick_params(labelbottom=last)
        if last:
            r.set_xlabel('Energy (keV)', fontsize='x-small')
    _key(axes, [ax])


# ---- D2 Along the scan ------------------------------------------------------------------------------------------------

ALONG_PANELS = ('area', 'vs_ref_pct', 'vs_ref_sigma', 'median_pct', 'chi2')


def build_along(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(6, 1, height_ratios=[1] * 5 + [0.4])
    first = fig.add_subplot(gs[0])
    out = dict(area=first)
    for k, name in enumerate(ALONG_PANELS[1:], 1):
        out[name] = fig.add_subplot(gs[k], sharex=first)
    out['key'] = _strip(fig, gs[5])
    return out


def draw_along(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['area'].figure
    text = message(st)
    _title(fig, st or {}, 'D2 Along the scan', not text)
    if text:
        mcacheck._empty(axes['vs_ref_pct'], text)
        return
    cd = st['cmp']
    x = _x(st)
    ref = cd.reference
    axes['vs_ref_sigma'].axhspan(-2.0, 2.0, color='0.93', lw=0, zorder=0)
    axes['vs_ref_sigma'].axhspan(-1.0, 1.0, color='0.84', lw=0, zorder=0)
    for name in ('vs_ref_pct', 'vs_ref_sigma', 'median_pct'):
        V.ref_line(axes[name], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    chi = []
    for n in cd.drawn():
        al = MC.along(cd, n)
        c = cd.colour(n)
        b = MC.bound_mask(cd, n)
        axes['area'].errorbar(x, al['area'], yerr=al['err'], fmt='none', ecolor=c, elinewidth=S.LINE_LW,
                              label='_nolegend_')
        for key in ALONG_PANELS:
            y = al['chi2_dof'] if key == 'chi2' else al[key]
            _trace(axes[key], x, y, b, c, n)
            _register(axes[key], n, x, y)
        chi.append(al['chi2_dof'])
    vals = np.concatenate(chi) if chi else np.array([])
    if (np.isfinite(vals) & (vals > 0)).any():
        axes['chi2'].set_yscale('log', nonpositive='mask')
    labels = dict(area="area (compare's combined)", vs_ref_pct='area against %s (%%)' % ref,
                  vs_ref_sigma='(area − %s) / its error' % ref, median_pct='area / its median − 1 (%)',
                  chi2='χ²/dof')
    for key in ALONG_PANELS:
        axes[key].set_ylabel(labels[key], fontsize='xx-small')
        axes[key].tick_params(labelbottom=key == 'chi2')
        _small(axes[key])
    axes['chi2'].set_xlabel(st['xlabel'], fontsize='x-small')
    _key(axes, [axes['area']])


# ---- D3 Parameters along the scan ---------------------------------------------------------------------------------------

PARAM_LABELS = dict(centre='centre (keV)', fwhm='FWHM (keV)', tail="tail's share", tail_kev='tail length (keV)',
                    step='step', bg_at_centre="background at the line's centre", elastic='elastic size',
                    compton='Compton size', shift_kev='scatter shift (keV)')


def build_params(fig):
    """One panel per compare parameter (``PARAM_LABELS``), three by three, sharing x; a legend strip, 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 3, height_ratios=[1, 1, 1, 0.4])
    out, first = {}, None
    for j, key in enumerate(PARAM_LABELS):
        ax = fig.add_subplot(gs[j // 3, j % 3], sharex=first)
        first = first or ax
        out[key] = ax
    out['key'] = _strip(fig, gs[3, :])
    return out


def draw_params(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['centre'].figure
    text = message(st)
    _title(fig, st or {}, 'D3 Parameters along the scan', not text)
    if text:
        mcacheck._empty(axes['tail'], text)
        return
    cd = st['cmp']
    x = _x(st)
    for key, label in PARAM_LABELS.items():
        ax = axes[key]
        drawn = False
        for n in cd.drawn():
            y = MC.stat(cd, n, key)
            if not np.isfinite(y).any():
                continue
            _trace(ax, x, y, MC.bound_mask(cd, n), cd.colour(n), n)
            _register(ax, n, x, y)
            drawn = True
        if not drawn:
            mcacheck._empty(ax, NO_PARAM)
        ax.set_ylabel(label, fontsize='xx-small')
        ax.set_xlabel(st['xlabel'], fontsize='xx-small')
        _small(ax)
    _key(axes, [axes[k] for k in PARAM_LABELS])


# ---- D4 Is the extra component warranted? -----------------------------------------------------------------------------

def build_warranted(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(3, 1, height_ratios=[2, 1, 0.4])
    d = fig.add_subplot(gs[0])
    return dict(dchi2=d, dk=fig.add_subplot(gs[1], sharex=d), key=_strip(fig, gs[2]))


def draw_warranted(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['dchi2'].figure
    text = message(st)
    _title(fig, st or {}, 'D4 Is the extra component warranted?', not text)
    if text:
        mcacheck._empty(axes['dchi2'], text)
        return
    cd = st['cmp']
    x = _x(st)
    ref = cd.reference
    V.ref_line(axes['dchi2'], y=0.0, colour_='0.5', ls='-')
    V.ref_line(axes['dk'], y=0.0, colour_='0.5', ls='-')
    others = [n for n in cd.drawn() if n != ref]
    if not others:
        mcacheck._empty(axes['dchi2'], 'only the reference gave a fit')
    for n in others:
        c = cd.colour(n)
        d, k = MC.delta(cd, n)
        _trace(axes['dchi2'], x, d, None, c, n)
        axes['dk'].plot(x, k, '-', color=c, lw=S.LINE_LW, drawstyle='steps-mid', label=n)
        line = MC.lr_line(cd, n)
        if line is not None and np.isfinite(line[0]).any():
            y, pair = line
            axes['dchi2'].plot(x, y, ls='--', color=c, lw=S.FIT_LW, drawstyle='steps-mid', gid='lr line',
                               label="%s: F test %g %% (median p %s)"
                                     % (n, 100.0 * (1.0 - cd.line_p), _fmt(getattr(pair, 'median_p', np.nan), '%.2g')))
    axes['dchi2'].set_ylabel('Δ deviance against %s' % ref, fontsize='x-small')
    axes['dk'].set_ylabel('Δ fitted parameters against %s' % ref, fontsize='xx-small')
    axes['dk'].set_xlabel(st['xlabel'], fontsize='x-small')
    axes['dchi2'].tick_params(labelbottom=False)
    _small(axes['dchi2'])
    _small(axes['dk'])
    _key(axes, [axes['dchi2']])


# ---- D5 Misfit against counts -------------------------------------------------------------------------------------------

def build_vs_counts(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(3, 1, height_ratios=[1, 1, 0.4])
    chi2 = fig.add_subplot(gs[0])
    return dict(chi2=chi2, r1=fig.add_subplot(gs[1], sharex=chi2), key=_strip(fig, gs[2]))


def draw_vs_counts(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['chi2'].figure
    text = message(st)
    _title(fig, st or {}, 'D5 Misfit against counts', not text)
    if text:
        mcacheck._empty(axes['chi2'], text)
        return
    cd = st['cmp']
    dofs = np.concatenate([MC.stat(cd, n, 'dof') for n in cd.drawn()])
    ns = np.concatenate([MC.stat(cd, n, 'n') for n in cd.drawn()])
    dof = float(np.median(dofs[np.isfinite(dofs)])) if np.isfinite(dofs).any() else np.nan
    n_ = float(np.median(ns[np.isfinite(ns)])) if np.isfinite(ns).any() else np.nan
    if np.isfinite(dof) and dof > 0:
        b = np.sqrt(2.0 / dof)
        axes['chi2'].axhspan(1.0 - b, 1.0 + b, color='0.88', lw=0, zorder=0)
    if np.isfinite(n_) and n_ > 0:
        b = 1.0 / np.sqrt(n_)
        axes['r1'].axhspan(-b, b, color='0.88', lw=0, zorder=0)
    V.ref_line(axes['chi2'], y=1.0, colour_='0.5', ls=':')
    V.ref_line(axes['r1'], y=0.0, colour_='0.5', ls='-')
    tops_all = []
    for n in cd.drawn():
        top = MC.tops(cd, n)
        tops_all.append(top)
        for key, statkey in (('chi2', 'chi2_dof'), ('r1', 'r1')):
            y = MC.stat(cd, n, statkey)
            _trace(axes[key], top, y, None, cd.colour(n), n, joined=False)
            _register(axes[key], n, top, y)
    tops = np.concatenate(tops_all) if tops_all else np.array([])
    if (np.isfinite(tops) & (tops > 0)).any():
        axes['chi2'].set_xscale('log', nonpositive='mask')
    axes['chi2'].set_ylabel('χ²/dof (band 1 ± √(2/dof))', fontsize='x-small')
    axes['r1'].set_ylabel('lag-1 (band 0 ± 1/√n)', fontsize='x-small')
    axes['r1'].set_xlabel("the line's top (counts)", fontsize='x-small')
    axes['chi2'].tick_params(labelbottom=False)
    _small(axes['chi2'])
    _small(axes['r1'])
    _key(axes, [axes['chi2']])


# ---- the pages D1 to D5 ---------------------------------------------------------------------------------------------------

AREAS_NOT_CENTRES = ("The tail shape's stated errors run too large (the study of #565, the scatter peaks in real EXAFS "
                     "scans), and its centre and height are the core's: compare areas, not centres.")

ONE_POINT = mcacheck.Layout(
    'D1 One point', build_one_point, draw_one_point,
    'The point picked in the spin box: the data as compare fitted them (escape stripped where a preset stripped it), '
    'log y, with every preset\'s model in its colour, and the reference preset\'s parts: the core, tail, step, '
    'background and the held scatter. The held scatter is drawn as one curve (elastic and Compton together): compare '
    'does not split elastic and Compton yet, and gives their sizes on D3. Under it, one panel per preset of its '
    'Pearson residuals (data − model)/√model with a ±1 band, titled with χ²/dof and its noise band 1 ± √(2/dof), the '
    'lag-1 correlation of the residuals (0 ± 1/√n), the runs test\'s z (0 ± 1), the area against the reference\'s (%) '
    'and its stated error (%). A preset outside its bands misfits this spectrum. ' + AREAS_NOT_CENTRES,
    pick_tip='The point shown on D1 and D7, counted in the order of the selection (the spectra Fit lines fitted). The '
             'pick is shared with the Fit check\'s spectrum box', controls=False)

ALONG = mcacheck.Layout(
    'D2 Along the scan', build_along, draw_along,
    'Per preset, along the scan (energy, Qz or frame, as the MCA tab\'s x): its area (compare\'s combined area of the '
    'elements) with its error; its area against the reference preset\'s, in % and in the reference\'s errors (bands '
    'at ±1 and ±2); its area over its own median along the scan (%), what a normalised EXAFS scan sees (a constant '
    'offset taken out); its χ²/dof, log y, dotted at 1. An open marker: a parameter of that fit sat at its bound; hover '
    'over a point for compare\'s words. ' + AREAS_NOT_CENTRES + ' At high rate the line moves by more than its errors '
    'whatever the preset (#631, the issue on the line\'s rate blur and the live-time correction).', controls=False)

PARAMS = mcacheck.Layout(
    'D3 Parameters along the scan', build_params, draw_params,
    'Per preset, along the scan, the parameters compare gives: the centre and FWHM (keV), the tail\'s share and '
    'length, the step, the background at the line\'s centre, the scatter\'s elastic and Compton sizes and its shift. A '
    'preset without a part draws nothing there. An open marker: the parameter sat at a bound (where no such feature is '
    'in the spectrum it often does: it is then not measured); hover for compare\'s words. ' + AREAS_NOT_CENTRES,
    controls=False)

WARRANTED = mcacheck.Layout(
    'D4 Is the extra component warranted?', build_warranted, draw_warranted,
    'Per point, the deviance of each preset less the reference\'s (top) and the difference in fitted parameters '
    '(bottom), compare\'s, the elements added: the deviance is what compare\'s test between two presets uses. A dashed '
    'line in a preset\'s colour, drawn only where compare says the two are nested (one\'s model is the other\'s with '
    'parameters fixed), is where compare\'s own test of the pair crosses its 95 % point at each point: its '
    'quasi-likelihood F test, F⁻¹(95 %; k, dof) · k · χ²/dof of the larger model (k the extra fitted parameters, the '
    'elements added), which allows for the scatter beyond Poisson both models share (real scans\' χ²/dof runs 1.2 to '
    '4, and a plain χ² line would call nearly every term warranted). A point beyond the line is one where compare\'s p '
    'is below 5 %: the extra parameters are warranted there; the legend entry ("F test 95 %") gives compare\'s median '
    'p over the points. Caveats: a held component (the scatter, a held shape) adds no fitted parameter, so a preset '
    'that differs there is not nested and gets no line; where a component bounded at 0 is freed (the step, the tail\'s '
    'share) the F reference overstates p, so the test errs toward the simpler model (fitcore.compare\'s docs); at 5 % '
    'about one point in 20 crosses by chance. NaN where a preset was fitted to other channels than the reference '
    '(another window or escape strip).', controls=False)

VS_COUNTS = mcacheck.Layout(
    'D5 Misfit against counts', build_vs_counts, draw_vs_counts,
    'For every point and preset, χ²/dof and the lag-1 correlation of the residuals against the line\'s top in counts '
    '(the top of the preset\'s model), log x. The grey bands are the noise of a fit that is right: 1 ± √(2/dof) and '
    '0 ± 1/√n, with the median dof and channels. A preset that misfits only at high counts has the wrong shape, hidden '
    'by the noise at low counts. Hover over a point for compare\'s words.', controls=False)


# ---- D6 Shape against rate ----------------------------------------------------------------------------------------------

NO_RATE = 'no summed rate is known for these spectra'
NO_LAW = 'rate law: not used (no count rates reach the fit yet)'    #: on the canvas; the why in the tooltip
RATE_LABELS = dict(tail="tail's share", tail_kev='tail length (keV)')


def build_vs_rate(fig):
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 1, height_ratios=[1, 1, 0.2, 0.4])
    t = fig.add_subplot(gs[0])
    return dict(tail=t, tail_kev=fig.add_subplot(gs[1], sharex=t), law=_strip(fig, gs[2]), key=_strip(fig, gs[3]))


def draw_vs_rate(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    axes['law'].axis('off')
    fig = axes['tail'].figure
    text = message(st)
    _title(fig, st or {}, 'D6 Shape against rate', not text)
    if text:
        mcacheck._empty(axes['tail'], text)
        return
    cd = st['cmp']
    rate = np.asarray(cd.rates, float) if cd.rates is not None else np.full(cd.P, np.nan)
    if not np.isfinite(rate).any():
        mcacheck._empty(axes['tail'], NO_RATE)
        return
    order = np.argsort(np.where(np.isfinite(rate), rate, np.inf))
    for key, label in RATE_LABELS.items():
        ax = axes[key]
        drawn = False
        for n in cd.drawn():
            y = MC.stat(cd, n, key)
            if not (np.isfinite(y) & np.isfinite(rate)).any():
                continue
            _trace(ax, rate[order], y[order], MC.bound_mask(cd, n)[order], cd.colour(n), n)
            _register(ax, n, rate, y)
            drawn = True
        if not drawn:
            mcacheck._empty(ax, NO_PARAM)
        ax.set_ylabel(label, fontsize='x-small')
        ax.set_xlabel('summed rate (Mcps)', fontsize='x-small')
        _small(ax)
    axes['law'].text(0.0, 0.5, NO_LAW, transform=axes['law'].transAxes, ha='left', va='center', fontsize='x-small',
                     color='0.4')
    _key(axes, [axes['tail'], axes['tail_kev']])


# ---- D7 The scatter held --------------------------------------------------------------------------------------------------

NO_SCATTER = 'no preset compared holds the scatter'
NO_SOURCE = "the source sum is not in compare's result"
NO_HELD = 'no scatter held on this scan (see the messages)'     #: a scatter preset, but compare held none
NO_RESID = 'no source sum, so no residuals'


def source_words(name, s):
    """D7's words for preset ``name``'s source ``s`` (``MC.source``): where compare sized the scatter's shape, the shape
    fit's deviance per dof and the shape's own words."""
    out = '%s: %s' % (name, s['words'])
    if np.isfinite(s.get('dev_dof', np.nan)):
        out += '; shape fit deviance/dof %s' % _fmt(s['dev_dof'])
    if s.get('shape_words'):
        out += '; ' + '; '.join(s['shape_words'])
    return out


def build_scatter(fig):
    """The below-edge source sum with its shape fit, 'source', and its residuals, 'sresid'; at the point picked the
    fit window, 'window'; along the scan the sizing fit's deviance per dof, 'fitdev', and the shift, 'shift'; 'key'."""
    fig.set_layout_engine('constrained')
    gs = fig.add_gridspec(4, 2, height_ratios=[2, 1, 1.4, 0.4])
    src = fig.add_subplot(gs[0, 0])
    out = dict(source=src, sresid=fig.add_subplot(gs[1, 0], sharex=src), window=fig.add_subplot(gs[0:2, 1]))
    out['fitdev'] = fig.add_subplot(gs[2, 0])
    out['shift'] = fig.add_subplot(gs[2, 1], sharex=out['fitdev'])
    out['key'] = _strip(fig, gs[3, :])
    return out


def draw_scatter(axes, st, part=None):
    _reset(axes)
    axes['key'].axis('off')
    fig = axes['source'].figure
    text = message(st)
    _title(fig, st or {}, 'D7 The scatter held', not text)
    if text:
        mcacheck._empty(axes['source'], text)
        return
    cd = st['cmp']
    names = cd.scatter_names()
    if not names:
        mcacheck._empty(axes['source'], NO_SCATTER)
        return
    i = min(max(int(st.get('picked') or 0), 0), cd.P - 1)
    x = _x(st)
    data_drawn = window_drawn = False
    said = []
    for n in names:
        c = cd.colour(n)
        s = MC.source(cd, n)
        if s is not None and s['x'] is not None:
            if not data_drawn:
                axes['source'].plot(s['x'], s['data'], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW,
                                    mfc='none', label='the source sum (below the edge)')
                data_drawn = True
                V.ref_line(axes['sresid'], y=0.0, colour_='0.4', ls='-')     # before the residuals: they stay last
            axes['source'].plot(s['x'], s['model'], '-', color=c, lw=S.FIT_LW, label=n + ': shape fit')
            axes['sresid'].plot(s['x'], s['resid'], '-', color=c, lw=S.LINE_LW, drawstyle='steps-mid')
        if s is not None:
            said.append(source_words(n, s))
        cv = MC.curves(cd, n, i)
        if cv is not None:
            if not window_drawn:
                axes['window'].plot(cv['x'], cv['data'], 'o', ls='none', color='k', ms=S.MARKER_MS, mew=S.MARKER_MEW,
                                    mfc='none', label='the data at the point (as fitted)')
                window_drawn = True
            axes['window'].plot(cv['x'], cv['held'], '--', color=c, lw=S.FIT_LW, label=n + ': scatter held')
            axes['window'].plot(cv['x'], cv['model'], '-', color=c, lw=S.LINE_LW, label=n + ': model')
        for key in ('fitdev', 'shift'):
            y = MC.stat(cd, n, 'fitdev' if key == 'fitdev' else 'shift_kev')
            _trace(axes[key], x, y, None, c, n)
    if not data_drawn:
        mcacheck._empty(axes['source'], NO_SOURCE if said else NO_HELD)
        mcacheck._empty(axes['sresid'], NO_RESID)       # no labels on a panel with nothing in it
        axes['sresid'].set_yticks([])
    else:
        axes['sresid'].set_ylabel('(d−m)/√m', fontsize='xx-small')
        axes['sresid'].set_xlabel('Energy (keV)', fontsize='x-small')
    if said:
        axes['source'].set_title('\n'.join(said), fontsize='xx-small', loc='left', wrap=True)
    axes['source'].set_ylabel('counts', fontsize='x-small')
    axes['window'].set_title('spectrum %d of %d: the fit window' % (i + 1, cd.P), fontsize='x-small', loc='left')
    axes['window'].set_xlabel('Energy (keV)', fontsize='x-small')
    axes['fitdev'].set_ylabel('sizing deviance / dof', fontsize='x-small')
    axes['shift'].set_ylabel('scatter shift (keV)', fontsize='x-small')
    for key in ('fitdev', 'shift'):
        axes[key].set_xlabel(st['xlabel'], fontsize='x-small')
    for ax in axes.values():
        _small(ax)
    _key(axes, [axes['source'], axes['window']])


# ---- D8 Fit health and D9 Summary table ------------------------------------------------------------------------------------

def build_table(fig):
    fig.set_layout_engine('constrained')
    ax = fig.add_subplot(1, 1, 1)
    ax.axis('off')
    return dict(table=ax)


def _table(ax, cd, heads, rows):
    """One matplotlib table: a row per preset, its row label in the preset's colour."""
    t = ax.table(cellText=rows, colLabels=list(heads), rowLabels=list(cd.names), loc='upper center',
                 cellLoc='center')
    t.auto_set_font_size(False)
    t.set_fontsize(7)
    for r, n in enumerate(cd.names, 1):
        t.get_celld()[(r, -1)].get_text().set_color(cd.colour(n))
    return t


def draw_health(axes, st, part=None):
    ax = axes['table']
    ax.clear()
    ax.axis('off')
    fig = ax.figure
    text = message(st) if (not st or st.get('waits') or st.get('cmp') is None) else ''
    _title(fig, st or {}, 'D8 Fit health', not text)
    if text:
        mcacheck._empty(ax, text)
        return
    cd = st['cmp']
    rows = [[str(h['at_bound']), str(h['not_converged']), str(h['no_error']), str(h['pulled']),
             _fmt(h['seconds'], '%.2f'), h['failed']] for h in MC.health_rows(cd)]
    _table(ax, cd, MC.HEALTH_HEADS + ('failed',), rows)


def draw_summary(axes, st, part=None):
    ax = axes['table']
    ax.clear()
    ax.axis('off')
    fig = ax.figure
    text = message(st) if (not st or st.get('waits') or st.get('cmp') is None) else ''
    _title(fig, st or {}, 'D9 Summary table', not text)
    if text:
        mcacheck._empty(ax, text)
        return
    cd = st['cmp']
    rows = []
    for s in MC.summary_rows(cd):
        advice = ', '.join(w for w, on in (('reference', s['reference']), ('recommended', s['recommended'])) if on)
        if s['failed']:
            advice = s['failed']
        elif s['unranked'] and not advice:
            advice = 'not ranked: ' + s['unranked']
        rows.append([_fmt(s['area_vs_ref_pct'], '%+.3g'), _fmt(s['chi2_dof']), _fmt(s['abs_r1']),
                     _fmt(s['runs_z'], '%+.3g'), str(s['at_bound']), _fmt(s['seconds'], '%.2f'),
                     _fmt(s['qaic'], '%.1f'), advice])
    _table(ax, cd, MC.SUMMARY_HEADS + ('QAIC', 'advice'), rows)
    reason = str(getattr(cd.comparison, 'reason', '') or '')
    if reason:
        fig.suptitle(fig._suptitle.get_text() + "\ncompare's advice: " + reason, fontsize='small', wrap=True)


VS_RATE = mcacheck.Layout(
    'D6 Shape against rate', build_vs_rate, draw_vs_rate,
    'The tail\'s share and length of each preset that has a tail, against the summed rate of the elements fitted '
    '(Mcps: the counts per second of preset time of the elements in use, dead time taken out). A shape that grows '
    'with the rate is pile-up or the detector\'s response, not the sample. An open marker: the parameter sat at a '
    'bound. No rate law\'s curve is drawn. The seven-element detector\'s two count-rate laws ship with the code '
    '(xrf-fitbench #60, the change that ships them, synced with the compare; built-in "Tail, scatter held with the rate '
    'blur" names the one fitted below the edge), but no input count rates reach the per-element fit from the window '
    'or the layout yet, so no preset uses its law in the reader: the rate blur is left out, the scatter held without it, and the words say so. A law is '
    'the scatter peak\'s blur at a rate, not a curve of the tail drawn here (#632, the ladder of line models, has the '
    'caveats). Hover over a point for compare\'s words.', controls=False)

SCATTER = mcacheck.Layout(
    'D7 The scatter held', build_scatter, draw_scatter,
    'For the presets that hold the scatter peak under the line: (left, top) the source compare sized the scatter\'s '
    'shape on (the sum of the points below the edge, or the series\' own sum above the line), in compare\'s words, '
    'with the shape fit\'s deviance per degree of freedom and its own words; compare keeps the shape\'s parameters but '
    'not the source sum, so the sum, the shape fit over it and its residuals are not drawn, and the panel says so '
    '(where compare held no scatter on the scan at all, it says that, and the messages say why); '
    '(right) at the point picked, the fit window\'s data with each preset\'s held scatter (dashed, elastic and Compton '
    'together) and model. Compare does not give the scatter\'s sizing window itself, nor the other lines fitted beside '
    'it there, yet, so the fit window stands in for it. Along the scan: the sizing fit\'s deviance per degree of '
    'freedom and the fitted shift. The scatter held needs the points\' beam energies and points below the edge (or the '
    'series\' own sum above the line is used); the other lines in the sizing window are the fixed list of the line\'s '
    'family: name the family, or a missing line is read as scatter.',
    pick_tip='The point shown on D1 and D7, counted in the order of the selection (the spectra Fit lines fitted). The '
             'pick is shared with the Fit check\'s spectrum box', controls=False)

HEALTH = mcacheck.Layout(
    'D8 Fit health', build_table, draw_health,
    'One row per preset, over the points compared: the points with a parameter at a bound, the points whose fit did not '
    'converge, the points with an area but no area error (compare could not state it: a singular or ill-conditioned '
    'fit), the points pulled toward the sum\'s centre or width, the seconds the preset took, and why it failed (or '
    '"stopped" when Stop came first). A preset with many bounds or missing errors fits more than the data hold.',
    controls=False)

SUMMARY = mcacheck.Layout(
    'D9 Summary table', build_table, draw_summary,
    'One row per preset: the medians over the points of its area against the reference\'s (%), its χ²/dof, |lag-1| and '
    'runs z; the points at a bound; the seconds; compare\'s QAIC and its advice. compare ranks only presets fitted to '
    'the same counts as the reference, by QAIC on the deviance (dev/c + 2k, c the smallest χ²/dof and at least 1; held '
    'shapes counted once per element); a preset with fewer parameters within 2 of the lowest wins. The advice is not '
    'applied: Fit lines keeps the preset in use. In the main window "To workbook" saves this table; the experiment '
    'layout saves none of it.', controls=False)

COMPARE = [ONE_POINT, ALONG, PARAMS, WARRANTED, VS_COUNTS, VS_RATE, SCATTER, HEALTH, SUMMARY]
HOVER = (ALONG, PARAMS, VS_COUNTS, VS_RATE)        #: the pages whose points give compare's words on hover

NAME = 'Compare presets'


def _compare_tip(saves, shown):
    """The tab's tooltip, with what the view saves (``saves``) and when it is shown (``shown``): the main window's
    (TIP) and the experiment layout's (TIP_LAYOUT), which has no "To workbook"."""
    return ('Nine pages that compare the presets picked in the list on the spectra Fit lines fitted, each preset in '
            'one colour on every page, picked in the page box (D1 to D9; each item\'s tooltip says what its page '
            'shows). "Compare" fits each preset\'s per-element fit with the fit code\'s compare '
            '(lss_core.fitcore.presets.compare) in a worker process, on the spectra, elements, dead-time factors and '
            'beam energies Fit lines used, so a preset gives the numbers Fit lines would give with it, before the '
            'pile-up correction; Stop keeps the presets finished. Only the per-element fit is compared: two presets '
            'that differ only in the sum fit\'s width or noise compare equal. Diagnostics: kept in memory only, and '
            'Fit lines\' numbers are unchanged; ' + saves + '. Caveats: the tail shape\'s stated errors are too large '
            'and its centre is the core\'s, so compare areas, not centres; the scatter held needs the points\' beam '
            'energies, and points below the edge; the other lines in the scatter\'s sizing window are the line\'s '
            'family\'s fixed list; the seven-element detector\'s count-rate laws ship (rung 5), but no input count '
            'rates reach the fit from the window yet, so no preset uses one; at high rate the line moves by '
            'more than its errors whatever the preset (#631, the issue on the line\'s rate blur and live-time '
            'correction). Drawn only for the spectra compared; after other scans, elements or values the pages say \''
            + AGAIN + '\' and their tooltip says why. ' + shown + '. compare is synced since 2026-12-14; were it '
            'missing (a broken install), the pages would say only "' + WAITS_TEXT + '" and the button would be off: '
            'this tab ' + MC.WAITS + '.')


TIP = _compare_tip('"To workbook" saves D9\'s table',
                   'Shown only with the Preferences\' per-element fits on and a file of several elements')
TIP_LAYOUT = _compare_tip('nothing of the comparison is saved (Save saves the fit)',
                          'Compare needs "Per element" ticked and a file of several elements')
PICK_TIP = ('The page drawn: ' + '; '.join('"%s"' % p.name for p in COMPARE) + '. Each item\'s tooltip says what its '
            'page shows.')
LIST_TIP = ('The presets to compare (tick several; at most %d, one colour each): the built-ins, then your saved '
            'presets, and the preset in use as an item of its own when it is edited and not saved. At first: the one '
            'in use and built-ins 1, 3 and 5 (Gaussian; Tail; Tail, scatter held). Each item\'s tooltip says what it '
            'is.' % MC.MAX_PRESETS)
REF_TIP = ('The reference preset: the one the others are measured against (D1, D2, D4, D9; every such axis names it). '
           'At first the preset in use. compare replaces a reference that fails with the first preset that gave a '
           'fit, and says so.')
_BUTTON_TIP = ('Compare the presets ticked on the spectra Fit lines fitted, with the fit code\'s compare in a worker '
               'process, %s; while it runs this button reads "Stop comparing", which keeps the presets finished. Fit '
               'lines\' results are not changed, and nothing is saved.')
BUTTON_TIP = _BUTTON_TIP % 'the progress in the status bar'
BUTTON_TIP_LAYOUT = _BUTTON_TIP % 'the page\'s status line saying when it lands'     #: the layout has no progress bar
BUTTON_NEEDS = ('Fit lines first, on a file of several elements with the per-element fits on (the Preferences\' in '
                'the main window, "Per element" in the experiment layout): the presets are compared on the spectra '
                'Fit lines fitted, over its window. The per-element fits need not have finished: compare fits each '
                'preset\'s elements itself, so Compare may start after a Stop during them.')
BUTTON_STOP = 'Stop comparing: the presets finished are kept and drawn; the rest are listed as stopped.'
BUTTON_PICKS = 'Tick 1 to %d presets in the list to compare them (one colour each).'
EXPORT_TIP = ('Save D9\'s summary table into the workbook: one result of kind "preset compare", label "Compare", a '
              'row per preset (the medians, the bounds, the time), the presets in full, the reference and compare\'s '
              'advice in its settings. The workbook keeps its seven sheets: filter Saved or Data by the kind or the '
              'label to see it.')
SELECTOR_FIT_LINES = "Fit lines' fits"
SELECTOR_TIP = ('Whose per-element fits the Element checks pages read: Fit lines\' own (the preset Fit lines used), or '
                'one of the presets compared on the Compare presets sub-tab (its fit by compare, converted as Fit '
                'lines converts its own, with the pile-up correction Fit lines applied, #421, so that it is set '
                'against Fit lines\' rows like with like). A preset appears here once it was compared on the spectra '
                'on show.')
