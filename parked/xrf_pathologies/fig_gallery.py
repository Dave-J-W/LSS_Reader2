"""A gallery of pathological fits from the synthetic shootout, one spectrum each (scratch figures)."""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C                               # noqa: E402
import matplotlib                                # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                  # noqa: E402
import xrf_walkthrough as W                      # noqa: E402

F = C.F
xs = C.xs
OUT = os.path.join(HERE, 'out')
F.style()
xs._quiet()


def run_bias(name, m):
    r = C.SCORES.get((name, m), {})
    b = r.get('bias', '')
    f = float(r.get('failed', 0) or 0) / max(float(r.get('n', 1) or 1), 1)
    return (float(b) if b not in ('', 'nan') else math.nan), f


def truth_parts(c, spec, lo, hi):
    e = spec.energy
    sel = (e >= lo) & (e <= hi)
    line = spec.part([c.target])
    return sel, line, spec.expected - line


def panel_frame(fig, cell):
    g = cell.subgridspec(2, 1, height_ratios=(2.4, 1), hspace=0.05)
    ax = fig.add_subplot(g[0])
    rx = fig.add_subplot(g[1], sharex=ax)
    plt.setp(ax.get_xticklabels(), visible=False)
    return ax, rx


def residuals(rx, x, y, mu, col):
    rx.axhline(0, color=F.INK2, lw=0.6)
    rx.bar(x, np.clip((y - mu) / np.sqrt(np.maximum(mu, 1)), -8, 8), width=float(np.median(np.diff(x))) * 0.9,
           color=col, alpha=0.8, lw=0)
    rx.set_ylim(-8, 8)
    rx.set_ylabel('miss /\nits noise', fontsize=7)
    rx.set_xlabel('energy (keV)')


def truth_lines(ax, x, scat, line):
    ax.plot(x, scat, color=F.MUTED, lw=1.0, ls=':', label='true scatter')
    ax.plot(x, scat + line, color=F.MUTED, lw=1.3, label='true scatter + true line')


def p_window(fig, cell):
    """(a) the window sum on the hard case: it counts the scatter as line."""
    name = 'hard'
    c, spec, truth, series = C.draws(name, [0])
    y = series[0][0].astype(float)
    lo, hi = c.box_range()
    sel, line, scat = truth_parts(c, spec, lo - 0.5, hi + 0.5)
    e = spec.energy
    ax = fig.add_subplot(cell)
    w = (e >= lo) & (e <= hi)
    ax.step(e[sel], y[sel], where='mid', color=F.INK, lw=0.7, label='one spectrum (counts)')
    ax.fill_between(e[w], 0, scat[w], step='mid', color=F.MUTED, alpha=0.35, lw=0, label='scatter inside the window')
    ax.fill_between(e[w], scat[w], scat[w] + line[w], step='mid', color=F.COLOR['p1'], alpha=0.6, lw=0,
                    label='line inside the window')
    est = y[w].sum() / C.K[(name, 'window')]
    b, _ = run_bias(name, 'window')
    ax.set_title('(a) Window sum, %s\none spectrum: %.0f "photons" for a true 1000; over the run %+.0f %%.\n'
                 'It adds up everything in the window: %.0f %% of it is scatter'
                 % (F.cond_name(name), est, 100 * b, 100 * scat[w].sum() / (scat[w].sum() + line[w].sum())),
                 loc='left', fontsize=8.5)
    ax.set_xlabel('energy (keV)')
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_refused(fig, cell):
    """(b) the reader's Poisson fit refuses most series of the hard case: an honest failure."""
    name = 'hard'
    c, spec, truth, series = C.draws(name, [0])
    counts = series[0]
    x, data, ref, each = W._reader_fit('p1', c, spec, counts)
    lo, hi = c.box_range()
    tot = np.sum(counts, axis=0).astype(float)
    e = spec.energy
    sel, line, scat = truth_parts(c, spec, lo, hi)
    ax = fig.add_subplot(cell)
    ax.errorbar(e[sel], tot[sel], yerr=np.sqrt(np.maximum(tot[sel], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='the series\' sum (10 spectra): what the reader fits first')
    truth_lines(ax, e[sel], 10 * scat[sel], 10 * line[sel])
    ax.axvline(c.line, color=F.COLOR['p1'], lw=0.8, ls=':', label='where the Zn Kα line is (%.2f keV)' % c.line)
    import re
    mm_ = re.search(r'peak at ([0-9.]+)', ref.message)
    if mm_:
        ax.axvline(float(mm_.group(1)), color=F.COLOR['p1'], lw=1.6,
                   label="where the reader's fit put the peak (%s keV): the window's edge" % mm_.group(1))
    b, f = run_bias(name, 'p1')
    msg = ref.message.split(': try')[0]
    ax.set_title('(b) Reader, Poisson fit (the default), %s\nrefused in %.0f %% of the series. Its reason here:\n"%s"'
                 % (F.cond_name(name), 100 * f, msg.replace('; ', ';\n ')), loc='left', fontsize=8.5)
    ax.text(0.98, 0.04, 'An honest failure: no number\nrather than a wrong one.\n'
            'Where it does fit (20 %% of series), %+.0f %%' % (100 * b), transform=ax.transAxes, ha='right',
            fontsize=7.5, color=F.INK2)
    ax.set_xlabel('energy (keV)')
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_pymca(fig, cell):
    """(c) PyMca on the hard case: its SNIP background takes part of the line."""
    name = 'hard'
    c, spec, truth, series = C.draws(name, [0])
    y = series[0][0].astype(float)
    m, xmin, xmax = xs._pymca_theory(c, False)
    xch = np.arange(1, len(y) + 1, dtype=float)
    a, b0, _ = c.calib
    m.setData(xch, y, xmin=xmin, xmax=xmax, calibration=[a, b0, 0.0])
    m.estimate()
    m.startfit(digest=0)
    r = m.digestresult()
    en = np.asarray(r['energy'])
    lo, hi = c.box_range()
    zoom = (en >= lo - 0.15) & (en <= hi + 0.15)
    ax, rx = panel_frame(fig, cell)
    yd, yf, cont = np.asarray(r['ydata']), np.asarray(r['yfit']), np.asarray(r['continuum'])
    ax.errorbar(en[zoom], yd[zoom], yerr=np.sqrt(np.maximum(yd[zoom], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum')
    e = spec.energy
    sel = (e >= en[zoom].min()) & (e <= en[zoom].max())
    line = spec.part([c.target])
    truth_lines(ax, e[sel], (spec.expected - line)[sel], line[sel])
    col = F.COLOR['pymca']
    ax.plot(en[zoom], yf[zoom], color=col, lw=1.5, label='PyMca: whole-spectrum fit')
    ax.plot(en[zoom], cont[zoom], color=col, lw=1.0, ls='--', label='its SNIP background')
    ax.plot(en[zoom], cont[zoom] + np.asarray(r['yZn K'])[zoom], color=col, lw=1.0, ls=':',
            label='its background + its Zn K')
    residuals(rx, en[zoom], yd[zoom], yf[zoom], col)
    est = float(r['Zn K']['fitarea']) / C.K[(name, 'pymca')]
    bb, _ = run_bias(name, 'pymca')
    ax.set_title('(c) PyMca (default SNIP), %s\none spectrum: %.0f for a true 1000; over the run %+.0f %%.\n'
                 'Its scatter model runs low up the rising side (the misses climb to +5 σ):\n'
                 'its curve bends under the data there, and the line it reports is 20 %% short'
                 % (F.cond_name(name), est, 100 * bb),
                 loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_pyxrf(fig, cell):
    """(d) PyXRF on the hard case: the line goes to zero."""
    from skbeam.core.fitting import xrf_model as xm
    from skbeam.core.fitting.background import snip_method
    name = 'hard'
    c, spec, truth, series = C.draws(name, [0])
    counts = series[0]
    e = spec.energy
    lo, hi = c.fit_range()
    sel = (e >= lo) & (e <= hi)
    ch = np.arange(1, len(e) + 1, dtype=float)[sel]
    names = [k.replace(' ', '_') for k in c.elements]
    p = xs._sk_params(c)
    xm.set_parameter_bound(p, 'fit_with_tail')
    for k in ('e_offset', 'e_linear', 'e_quadratic', 'fwhm_offset', 'fwhm_fanoprime', 'coherent_sct_energy'):
        p[k]['bound_type'] = 'fixed'
    tot = np.sum(counts, axis=0)[sel]
    ms = xm.ModelSpectrum(p, names)
    ms.assemble_models()
    bg = snip_method(tot, p['e_offset']['value'], p['e_linear']['value'], 0.0,
                     width=p['non_fitting_values']['background_width'])
    rr = ms.model_fit(ch, tot - bg, weights=1 / np.sqrt(np.maximum(tot, 1)))
    xm.update_parameter_dict(p, rr)
    y = counts[0][sel].astype(float)
    _, comp, area = xm.linear_spectrum_fitting(ch, y, p, elemental_lines=names, weights=1 / np.maximum(y, 1))
    en = e[sel]
    blo, bhi = c.box_range()
    zoom = (en >= blo - 0.15) & (en <= bhi + 0.15)
    ax, rx = panel_frame(fig, cell)
    ax.errorbar(en[zoom], y[zoom], yerr=np.sqrt(np.maximum(y[zoom], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum')
    line = spec.part([c.target])
    truth_lines(ax, en[zoom], (spec.expected - line)[sel][zoom], line[sel][zoom])
    col = F.COLOR['pyxrf']
    total = np.sum([np.asarray(v) for v in comp.values()], axis=0)
    ax.plot(en[zoom], total[zoom], color=col, lw=1.5, label='PyXRF: its model, all components')
    zn = np.asarray(comp.get(c.target.replace(' ', '_'), np.zeros_like(total)))
    ax.plot(en[zoom], zn[zoom], color=col, lw=1.0, ls=':', label='its Zn K component')
    residuals(rx, en[zoom], y[zoom], total[zoom], col)
    est = float(area.get(c.target.replace(' ', '_'), 0.0)) / C.K[(name, 'pyxrf')]
    bb, _ = run_bias(name, 'pyxrf')
    ax.set_title('(d) PyXRF, %s\none spectrum: %.0f for a true 1000; over the run %+.0f %%.\n'
                 'Its scatter shape, fitted to the whole series, sits above the data under the line;\n'
                 'its fit may not make Zn negative, so the best it can do is Zn = 0'
                 % (F.cond_name(name), est, 100 * bb), loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')


def p_larch(fig, cell):
    """(e) Larch, each spectrum alone, on Lu L lines: a runaway amplitude."""
    name = 'lu_L_10keV'
    c, spec, truth, series = C.draws(name, [0])
    y = series[0][0].astype(float)
    m, res = xs._larch_fit(c, spec.energy, y)
    en = np.asarray(m.best_en) if hasattr(m, 'best_en') and m.best_en is not None else spec.energy
    bf = np.asarray(m.best_fit)
    lo, hi = c.box_range()
    zoom = (en >= lo - 1.0) & (en <= hi + 1.0)
    e = spec.energy
    sel = (e >= en[zoom].min()) & (e <= en[zoom].max())
    ax, rx = panel_frame(fig, cell)
    ax.errorbar(e[sel], y[sel], yerr=np.sqrt(np.maximum(y[sel], 1)), fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum')
    line = spec.part([c.target])
    truth_lines(ax, e[sel], (spec.expected - line)[sel], line[sel])
    col = F.COLOR['larch']
    ax.plot(en[zoom], bf[zoom], color=col, lw=1.5, label='Larch: its best fit')
    lu = m.comps.get('Lu') if hasattr(m, 'comps') else None
    if lu is not None:
        lu = np.asarray(lu)
        ax.plot(en[zoom], lu[zoom], color=col, lw=1.0, ls=':', label='its Lu component')
    yy = np.interp(en[zoom], e, y)
    residuals(rx, en[zoom], yy, bf[zoom], col)
    est = float(m.result.params['amp_lu'].value) / C.K[(name, 'larch_each')]
    bb, _ = run_bias(name, 'larch_each')
    ax.set_title('(e) Larch, each spectrum alone, %s\none spectrum: %.0f for a true 1000; over the run %+.0f %%.\n'
                 'Its Lu curve is about the true line\'s size, yet the amplitude it reports\n'
                 'for that curve, calibrated, is %.0f x the truth'
                 % (F.cond_name(name), est, 100 * bb, est / truth), loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper left')
    return lu is not None


def p_dataweights(fig, cell):
    """(f) the old data weights at low counts: the fit is pulled down onto the low channels."""
    name = 'counts_60'
    c, spec, truth, series = C.draws(name, [0])
    counts = series[0]
    lo, hi = c.box_range()
    ax, rx = panel_frame(fig, cell)
    j = 0
    cal = spec.calib
    data = [xs._normalise(cc, cal) for cc in counts]
    xx = data[0][:, 0]
    o = W.peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(c.line,), x_range=(lo, hi),
                           window=50.0)
    res = {}
    for wgt in ('data', 'poisson'):
        ref, each = W.peaks.fit_series(xx, [d[:, 1] for d in data], [d[:, 2] for d in data], o, weights=wgt)
        res[wgt] = each[j] if each else None
    s2 = (xx >= lo) & (xx <= hi)
    y = data[j][:, 1] * xs.SCALE
    ax.errorbar(xx[s2], y[s2], yerr=data[j][s2, 2] * xs.SCALE, fmt='.', ms=3, color=F.INK, ecolor=F.MUTED,
                elinewidth=0.6, label='one spectrum, with the error bars the data give (√counts; 1 for 0)')
    e = spec.energy
    sel = (e >= lo) & (e <= hi)
    line = spec.part([c.target])
    truth_lines(ax, e[sel], (spec.expected - line)[sel], line[sel])
    step = float(np.median(np.abs(np.diff(xx))))
    txt = []
    for wgt, col, lab in (('data', F.COLOR['fit_data'], 'fit weighted by the data\'s error bars (old)'),
                          ('poisson', F.COLOR['p1'], 'Poisson fit (the default)')):
        r = res[wgt]
        if r is None:
            continue
        mu = r.model(xx) * xs.SCALE
        ax.plot(xx[s2], mu[s2], color=col, lw=1.5, label=lab)
        k = C.K[(name, 'fit_data' if wgt == 'data' else 'p1')]
        txt.append('%s %.0f' % ('old weights' if wgt == 'data' else 'Poisson', r.peaks[0].area / step * xs.SCALE / k))
    mu = res['data'].model(xx) * xs.SCALE
    residuals(rx, xx[s2], y[s2], mu[s2], F.COLOR['fit_data'])
    bb, _ = run_bias(name, 'fit_data')
    bp, _ = run_bias(name, 'p1')
    ax.set_title('(f) Reader, fit with the old data weights, %s\none spectrum: %s, for a true %.0f; over the run '
                 '%+.0f %% (Poisson %+.0f %%).\nA channel with 1 count claims ±1: the low channels pull the curve down'
                 % (F.cond_name(name), ', '.join(txt), truth, 100 * bb, 100 * bp), loc='left', fontsize=8.5)
    ax.set_ylabel('counts per channel')
    ax.legend(fontsize=6.5, loc='upper right')


def main():
    fig = plt.figure(figsize=(19, 12.5))
    gs = fig.add_gridspec(2, 3, hspace=0.42, wspace=0.22)
    for cell, f in zip((gs[0, 0], gs[0, 1], gs[0, 2], gs[1, 0], gs[1, 1], gs[1, 2]),
                       (p_window, p_refused, p_pymca, p_pyxrf, p_larch, p_dataweights)):
        try:
            f(fig, cell)
        except Exception as exc:                   # keep the other panels
            import traceback
            traceback.print_exc()
            print('panel', f.__name__, 'failed:', exc)
    fig.suptitle('Pathological fits in the synthetic shootout: one spectrum each, the truth drawn in grey '
                 '(the run\'s own spectra and seeds; "over the run" is the committed bias)', x=0.01, ha='left',
                 fontsize=11, fontweight='bold')
    fig.subplots_adjust(left=0.05, right=0.99, top=0.9, bottom=0.05)
    fig.savefig(os.path.join(OUT, 'PX3_gallery.png'), dpi=140)
    plt.close(fig)


if __name__ == '__main__':
    main()
