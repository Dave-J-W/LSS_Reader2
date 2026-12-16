"""The sum-fit-choice study's figures (``python -m fitstudies.sum_fit_choice figures``, from the repository root, in
the fitting environment). Every figure is made from the study's ``series.csv`` (``sum_fit_choice report``) and,
for the first, from one synthetic series remade from its seed; ``numbers.csv`` holds every value drawn. None is
made by hand.

- ``fig1_one_sum.png``: one sum (#446's case: Cu Kα 1.4 × the detector's width, 1500 counts per spectrum, seed
  ``[420, 4, 0]``) and the fits that compete for it: the minimum before the rule on this computer (a peak at the
  box's edge), a sub-channel spike (the minimum #446 reported from another computer), the line the grid finds, and
  the fit at the detector's width (the fallback), each with its residuals and its χ² over the box.
- ``fig2_line_test.png``: how much the sum's line lowers the sum's χ², on every series of the study: against the
  fit at the detector's width (the rule) and against the background alone (the alternative the study weighs),
  with the threshold of 25.
- ``fig3_readings.png``: what the series read against their truth, before the rule, with the grid alone, after
  the rule, and with the alternative: the synthetic cases (each series' mean reading, the pulls), the real blanks
  by line level, and the real blanks with no line.
"""
import csv
import math
import os
import textwrap

import numpy as np

from fitstudies import sum_fit_choice as sfc

GATE = 25.0
F1_SEED, F1_AREA, F1_WIDE = [420, 4, 0], 1500, 1.4
# The old rule's sum fit of F1's series in the bench's Python (xrf-shootout env, conda OpenBLAS 0.3.34, Haswell
# kernels), as the code before the rule (ad0c255) returned it: its first start (height 0, 8.05 keV, 0.05 keV) went,
# unweighted, to 7.698 keV and 0.0436 keV, then weighted to the window's edge; "peak at 7.69 is at the edge of its
# window", not ok, kept because the first start's kind was kept; the series fell back. In the reader's Python (pip's
# OpenBLAS 0.3.34) the same start reached the line. Height (counts per channel), centre and FWHM (keV), the
# quadratic background's coefficients in (E − 8.05 keV) / 0.36 keV.
OLD_EDGE = dict(height=200.32511446442962, centre=7.690000000000001, fwhm=0.1047942238222773,
                background=(2396.024862805447, 63.54634485424142, 962.8944560139166))
SPIKE_START = (7.918, 0.005)     # keV: the sub-channel spike of #446's report (another computer)


def _plt():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    return plt


class Numbers:
    """Every value a figure draws: (figure, panel, item, quantity, value, unit)."""

    def __init__(self):
        self.rows = []

    def add(self, fig, panel, item, quantity, value, unit=''):
        v = value if isinstance(value, str) else ('%.7g' % value if value is not None and np.isfinite(value) else '')
        self.rows.append(dict(figure=fig, panel=panel, item=item, quantity=quantity, value=v, unit=unit))

    def write(self, path):
        with open(path, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['figure', 'panel', 'item', 'quantity', 'value', 'unit'])
            w.writeheader()
            w.writerows(self.rows)


def _f(v):
    return float(v) if v not in ('', None) else float('nan')


def _text(fig, y, lines, width=200, size=7.2):
    """Wrapped lines of text from ``y`` (figure fraction) down; returns the y below them."""
    out = []
    for ln in lines:
        out += textwrap.wrap(ln, width) or ['']
    fig.text(0.01, y, '\n'.join(out), fontsize=size, va='top', ha='left', family='DejaVu Sans')
    return y - len(out) * size * 1.45 / 72 / fig.get_figheight()


# ---- figure 1: one sum ----------------------------------------------------------------------------------------

def _f1_fits():
    """F1's series, the sum, its σ, the box, and the four fits {name: (curve on the box, χ² over the box, words)}."""
    from scipy.optimize import curve_fit
    from lss_core.fitcore import fluorescence as fluo, peaks
    sfc._init(True)
    data = sfc.curved(np.random.default_rng(F1_SEED), F1_AREA, wide=F1_WIDE)
    o = sfc.box_options()
    x = data[0][:, 0]
    tot = np.sum([d[:, 1] for d in data], axis=0)
    st = peaks.noise_sigma(tot, np.sqrt(np.sum([d[:, 2] ** 2 for d in data], axis=0)))
    lo, hi = o.x_range
    w = (x >= lo) & (x <= hi)
    xw, yw, sw = x[w], tot[w], st[w]
    rule = fluo.fit_line_series(data, o, strip_escapes=False, limits_when_refused=False)     # Fit lines as it is
    b = fluo.fit_line_series(data, o, strip_escapes=False, limits_when_refused=False, credible=False)  # D: no test
    gate = fluo.LINE_DELTA_CHI2
    fluo.LINE_DELTA_CHI2 = float('inf')            # the fallback on this series: the detector-width fit
    try:
        fb = fluo.fit_line_series(data, o, strip_escapes=False, limits_when_refused=False)
    finally:
        fluo.LINE_DELTA_CHI2 = gate
    assert not b['fallback'] and fb['fallback']
    ref = b['ref']
    dchi2 = fluo.line_delta_chi2(x, data, None, 0.0, ref, b['j'], at=(sfc.LINE, fluo.detector_fwhm(sfc.LINE)))
    x0, xs = ref.x0, ref.xs

    def model(xx, h, c, fw, a0, a1, a2):
        """peaks' model: a Gaussian of height h, centre c, FWHM fw, and the quadratic in (E − x0) / xs."""
        return h * peaks._profile(xx, c, fw, 0.0, 'gaussian') + np.polyval([a2, a1, a0], (xx - x0) / xs)

    def curve(h, c, fw, bg):
        return model(xw, h, c, fw, *bg)

    def chi2(m):
        return float(np.sum(((yw - m) / sw) ** 2))
    u = (xw - x0) / xs
    bgA = np.column_stack([np.ones_like(u), u, u ** 2])
    bg_coef = np.linalg.lstsq(bgA / sw[:, None], yw / sw, rcond=None)[0]
    c0, f0 = SPIKE_START                           # the spike: its start's heights linear, then fitted
    A = np.column_stack([peaks._profile(xw, c0, f0, 0.0, 'gaussian'), bgA])
    q = np.linalg.lstsq(A / sw[:, None], yw / sw, rcond=None)[0]
    popt, _ = curve_fit(model, xw, yw, p0=[max(q[0], 1.0), c0, f0] + list(q[1:]), sigma=sw, absolute_sigma=True,
                        bounds=([0, lo, 1e-4] + [-np.inf] * 3, [np.inf, hi, 4 * (hi - lo)] + [np.inf] * 3),
                        x_scale='jac', max_nfev=20000)
    p = ref.peaks[b['j']]
    fits = {}
    fits['edge'] = curve(OLD_EDGE['height'], OLD_EDGE['centre'], OLD_EDGE['fwhm'], OLD_EDGE['background'])
    fits['spike'] = curve(popt[0], popt[1], popt[2], popt[3:])
    fits['line'] = ref.model(xw)
    fits['detector'] = fb['ref'].model(xw)
    info = dict(edge=(OLD_EDGE['centre'], OLD_EDGE['fwhm']), spike=(popt[1], popt[2]), line=(p.centre, p.fwhm),
                detector=(fb['ref'].peaks[fb['j']].centre, fb['ref'].peaks[fb['j']].fwhm))
    chis = {k: chi2(v) for k, v in fits.items()}
    chis['background'] = chi2(bgA @ bg_coef)
    truth = 10 * (200.0 * (1 + ((xw - sfc.LINE) / 0.4) ** 2))
    sd = F1_WIDE * fluo.detector_fwhm(sfc.LINE) / (2 * np.sqrt(2 * np.log(2)))
    truth = truth + 10 * F1_AREA * sfc.STEP * np.exp(-0.5 * ((xw - sfc.LINE) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    reads = dict(line=[r.peaks[b['j']].area / sfc.STEP for r in b['each']],
                 detector=[r.peaks[fb['j']].area / sfc.STEP for r in fb['each']],
                 line_err=[r.peaks[b['j']].area_err / sfc.STEP for r in b['each']],
                 detector_err=[r.peaks[fb['j']].area_err / sfc.STEP for r in fb['each']],
                 width_err=[v / sfc.STEP for v in (b['width_err'] or [])])
    return dict(x=x, tot=tot, st=st, w=w, xw=xw, yw=yw, sw=sw, fits=fits, info=info, chi2=chis, truth=truth,
                reads=reads, n=int(w.sum()), delta_chi2=dchi2, rule_fell_back=bool(rule['fallback']),
                rule_delta_chi2=rule['delta_chi2'], box=(lo, hi),
                detector_fwhm=fluo.detector_fwhm(sfc.LINE), spike_height=float(popt[0]),
                spike_on_channels=float(np.max(popt[0] * peaks._profile(xw, popt[1], popt[2], 0.0, 'gaussian'))))


# fig1's series (w1.4_n1500, rep 0) as the before code (0e8e5f1) read it on the two other builds: mean_rel in the
# study's before runs with OPENBLAS_CORETYPE=Sandybridge and in the reader's Python (both -0.31855, from the sum's
# line, fallback 0; on the bench's Haswell build it fell back, the committed series.csv's before row). Those runs'
# series are not committed (kernels.csv holds their comparison), so the value is kept here and checked against D.
F1_BEFORE_OTHER_BUILDS = -0.31855

F1_STYLE = {
    'edge': ('C1', 'before the rule, here: a peak at the box\'s edge'),
    'spike': ('C3', 'a spike narrower than a channel (the report, another computer)'),
    'line': ('C0', 'the line the grid finds (then tested against E)'),
    'detector': ('C2', 'the line at the detector\'s width (the fallback)'),
}


def fig1(out, nums):
    plt = _plt()
    d = _f1_fits()
    F = 'fig1'
    fig = plt.figure(figsize=(13, 12.5))
    top, h_main, h_res, gap = 0.955, 0.30, 0.085, 0.022
    ax = fig.add_axes([0.07, top - h_main, 0.62, h_main])
    xw = d['xw']
    ax.errorbar(xw, d['yw'], yerr=d['sw'], fmt='o', ms=3, color='0.25', ecolor='0.6', lw=0.8,
                label='the sum of the 10 spectra (counts per 0.01 keV channel, ± its Poisson σ)')
    ax.plot(xw, d['truth'], 'k--', lw=1.2, label='the truth (the expected counts)')
    for k in ('edge', 'spike', 'line', 'detector'):
        col, lab = F1_STYLE[k]
        ax.plot(xw, d['fits'][k], color=col, lw=1.6 if k in ('line', 'detector') else 1.2, label=lab)
    ax.set_xlim(d['box'])
    ax.set_xlabel('energy (keV)')
    ax.set_ylabel('counts in the sum, per 0.01 keV channel')
    ax.legend(fontsize=7.5, loc='upper center', framealpha=0.9)
    ax.set_title('A: the sum of one series of 10 spectra over Fit lines\' box (%.2f to %.2f keV), and four fits of it'
                 % d['box'], fontsize=9.5, loc='left')
    for i, (xi, yi, si, ti) in enumerate(zip(xw, d['yw'], d['sw'], d['truth'])):
        nums.add(F, 'A', 'channel %.2f keV' % xi, 'sum counts', yi, 'counts')
        nums.add(F, 'A', 'channel %.2f keV' % xi, 'sigma', si, 'counts')
        nums.add(F, 'A', 'channel %.2f keV' % xi, 'truth', ti, 'counts')
        for k in ('edge', 'spike', 'line', 'detector'):
            nums.add(F, 'A', 'channel %.2f keV' % xi, 'fit ' + k, d['fits'][k][i], 'counts')
    lim = 6.0
    for i, k in enumerate(('edge', 'spike', 'line', 'detector')):
        y0 = top - h_main - 0.07 - (i + 1) * h_res - i * gap
        a = fig.add_axes([0.07, y0, 0.62, h_res], sharex=ax)
        r = (d['yw'] - d['fits'][k]) / d['sw']
        rc = np.clip(r, -lim, lim)
        out_n = int(np.sum(np.abs(r) > lim))
        col, lab = F1_STYLE[k]
        a.axhline(0, color='k', lw=0.6)
        a.plot(xw, rc, 'o', ms=2.5, color=col)
        a.plot(xw[np.abs(r) > lim], rc[np.abs(r) > lim], 'k^', ms=4)
        a.set_ylim(-lim - 0.5, lim + 0.5)
        a.set_ylabel('(sum − fit) / σ', fontsize=8)
        c, fw = d['info'][k]
        a.set_title('%s: %s, centre %.3f keV, FWHM %.3f keV (%.2f × the detector\'s); χ² over the box %.1f for %d '
                    'channels%s' % ('BCDE'[i], lab, c, fw, fw / d['detector_fwhm'], d['chi2'][k], d['n'],
                                    '; %d beyond ±%g drawn at the edge (▲)' % (out_n, lim) if out_n else ''),
                    fontsize=8, loc='left')
        if i < 3:
            plt.setp(a.get_xticklabels(), visible=False)
        else:
            a.set_xlabel('energy (keV)')
        for xi, ri in zip(xw, r):
            nums.add(F, 'BCDE'[i], 'channel %.2f keV' % xi, 'residual ' + k, ri, 'sigma')
        nums.add(F, 'BCDE'[i], k, 'chi2 over the box', d['chi2'][k], '')
        nums.add(F, 'BCDE'[i], k, 'centre', c, 'keV')
        nums.add(F, 'BCDE'[i], k, 'fwhm', fw, 'keV')
    plt.setp(ax.get_xticklabels(), visible=True)
    rd = d['reads']
    truth_area = F1_AREA
    ml, md = np.mean(rd['line']), np.mean(rd['detector'])
    el = np.sqrt(np.mean(np.square(rd['line_err'])))
    ew = np.sqrt(np.mean(np.square(rd['width_err']))) if rd['width_err'] else float('nan')
    ed = np.sqrt(np.mean(np.square(rd['detector_err'])))
    zl = (ml - truth_area) / np.sqrt(el ** 2 / len(rd['line']) + ew ** 2)    # the width's error: common, not / √10
    zd = (md - truth_area) / (ed / np.sqrt(len(rd['detector'])))
    chis = d['chi2']
    side = [
        'THE READINGS: each spectrum\'s line area, in counts; the truth is %d counts in every spectrum.' % truth_area,
        '',
        'D, the line the grid finds (its width fitted on the sum, %.3f keV, where the truth\'s is %.3f): the 10 '
        'spectra read %.0f counts on average (%+.1f %% of the truth). Each spectrum\'s error is %.0f counts, and the '
        'width\'s own uncertainty adds %.0f counts, common to the series: the average is %.1f of its errors from the '
        'truth (this series\' noise made its line look narrower than it is).'
        % (d['info']['line'][1], F1_WIDE * d['detector_fwhm'], ml, 100 * (ml / truth_area - 1), el, ew, zl),
        '',
        'E, the line at the detector\'s width (%.3f keV, the fallback): %.0f counts on average (%+.1f %%), each '
        'error %.0f counts: %.1f of its errors from the truth. A shape too narrow for the line reads it low.'
        % (d['detector_fwhm'], md, 100 * (md / truth_area - 1), ed, zd),
        '',
        'THE RULE: the sum is fitted from a fixed grid of 13 starts and the lowest χ² of the fits that are ok is '
        'kept: D, on each of the three builds measured. B (a peak at the box\'s edge) and C (a spike narrower than '
        'half a channel, between two channels: it lowers the χ² by %.1f only) are not ok. D is then used only where '
        'its χ² is lower than E\'s by more than %g: here by %.1f (%.1f against %.1f), so this series is read with '
        '%s, %+.1f %%, on each of them.' % (chis['background'] - chis['spike'], GATE, d['delta_chi2'], chis['line'],
                             chis['detector'], 'E' if d['rule_fell_back'] else 'D',
                             100 * ((md if d['rule_fell_back'] else ml) / truth_area - 1)),
        '',
        'BEFORE THE RULE, on this computer (the Haswell kernels), the fit kept B, which is not ok, and the series '
        'fell back to E; with the Sandybridge kernels, and in the reader\'s Python, the same code read it from the '
        'sum\'s line, %+.1f %% (the study\'s before runs on those builds, not committed: %s).'
        % (100 * F1_BEFORE_OTHER_BUILDS, 'D\'s reading here' if abs(100 * (ml / truth_area - 1) -
                                                                       100 * F1_BEFORE_OTHER_BUILDS) < 0.05
           else 'not D\'s %+.1f %%' % (100 * (ml / truth_area - 1))),
        '',
        'THE ALTERNATIVE (D used where it lowers the χ² by more than %g against the background alone, χ² %.1f): '
        'here by %.1f, so D would be used.' % (GATE, chis['background'], chis['background'] - chis['line']),
    ]
    for k, v, unit in (('line mean', ml, 'counts'), ('detector mean', md, 'counts'), ('line error', el, 'counts'),
                       ('width error', ew, 'counts'), ('detector error', ed, 'counts'),
                       ('line mean over its error from the truth', zl, ''),
                       ('detector mean over its error from the truth', zd, ''),
                       ('chi2 background alone', chis['background'], ''),
                       ('delta chi2 vs background', chis['background'] - chis['line'], ''),
                       ('delta chi2 vs detector width (the gate)', d['delta_chi2'], ''),
                       ('spike lowers chi2 by', chis['background'] - chis['spike'], ''),
                       ('before, Sandybridge and reader builds: reading over the truth - 1',
                        F1_BEFORE_OTHER_BUILDS, '')):
        nums.add(F, 'text', 'series', k, v, unit)
    y = 0.955
    for ln in side:
        wrapped = textwrap.wrap(ln, 54) or ['']
        fig.text(0.715, y, '\n'.join(wrapped), fontsize=8, va='top', ha='left')
        y -= len(wrapped) * 8 * 1.42 / 72 / fig.get_figheight()
    foot = [
        'HOW EACH NUMBER IS MADE. The series: 10 synthetic spectra, 0.01 keV channels, Cu Kα at 8.05 keV, a Gaussian '
        'line 1.4 × the detector\'s width (the detector\'s FWHM there %.3f keV at its noise of 0.12 keV) of %d counts '
        'per spectrum, on a background of 200 counts per channel at the line, curved (twice that 0.4 keV away), '
        'Poisson counts, seed [420, 4, 0] (fitstudies.sum_fit_choice.curved). The sum is the channel-by-channel sum of '
        'the 10 spectra; σ its Poisson error (lss_core.fitcore.peaks.noise_sigma). Every fit is a Gaussian plus a quadratic '
        'background over Fit lines\' box (±2 detector widths), weighted by σ; χ² is the sum over the box\'s %d '
        'channels of ((sum − fit) / σ)². B: the result of the code before the rule on this computer (the bench\'s '
        'Python, OpenBLAS Haswell kernels), its parameters as it returned them: its first start went to the edge; '
        'the kind of the first start (not ok) was kept, so the series fell back. C: fitted from a start at %.3f keV, '
        '%.3f keV wide, the spike of the report (LSS_Reader2 issue 446) from another computer. D: Fit lines after the '
        'rule (lss_core.fitcore.fluorescence.fit_line_series: the sum\'s fit, before its test). E: its fallback, the line at '
        'the detector\'s width at 8.05 keV, every height linear; the χ² difference D to E is Fit lines\' own '
        '(lss_core.fitcore.fluorescence.line_delta_chi2). A reading\'s distance from the truth in errors: (average − truth) / the average\'s '
        'error, √(error² / 10 + width error²) for D (the width\'s error is common to the 10 spectra), error / √10 '
        'for E.' % (d['detector_fwhm'], F1_AREA, d['n'], SPIKE_START[0], SPIKE_START[1]),
        'NOT SHOWN: the channels outside the box (the fits do not see them); the per-spectrum fits (each spectrum is '
        'read with the sum\'s shape, its height linear: the readings at the right). C\'s spike lies between the '
        'channels at 7.91 and 7.92 keV, so its curve, drawn at the channels, is almost its background alone (it '
        'adds %.0f counts to one channel; its peak, %.0f counts high, falls between them).'
        % (d['spike_on_channels'], d['spike_height']),
    ]
    _text(fig, 0.10, foot, width=215, size=7.2)
    fig.savefig(os.path.join(out, 'fig1_one_sum.png'), dpi=110)
    plt.close(fig)


# ---- the study's rows -----------------------------------------------------------------------------------------

def load(path=None):
    """The study's series.csv: {code: {(part, case, rep): row}}, and the alternative's rows made from the after
    code's (``sum_fit_choice.alternative``: the line kept where it lowers the sum's χ² by more than 25 against the
    background alone, with the free fit's reading, else the fallback's)."""
    path = path or os.path.join(sfc.STUDY, 'series.csv')
    with open(path, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    by = {'before': {}, 'after': {}}
    for r in rows:
        by.setdefault(r['code'], {})[(r['part'], r['case'], int(r['rep']))] = r
    by['alternative'] = {k: sfc.alternative(r) for k, r in by['after'].items()}
    return by


def ratio_of(case):
    return float(case.split('|')[3])


SYN_CASES = [('w1_n600', '1.0×, 600'), ('w1_n1500', '1.0×, 1500'), ('w1_n6000', '1.0×, 6000'),
             ('w1.4_n600', '1.4×, 600'), ('w1.4_n1500', '1.4×, 1500'), ('w1.4_n6000', '1.4×, 6000')]
RATIOS = (0.0, 0.1, 0.3, 1.0, 3.0)


def f2_rows(by):
    """F2's rows: (label, [after rows])."""
    a = by['after']
    out = [('no line, curved background', [r for k, r in a.items() if k[:2] == ('noline', 'curved')]),
           ('no line, flat background', [r for k, r in a.items() if k[:2] == ('noline', 'flat')])]
    out += [('Cu Kα %s counts' % lab, [r for k, r in a.items() if k[:2] == ('synthetic', c)]) for c, lab in SYN_CASES]
    for q in RATIOS:
        lab = 'real blanks, no line added' if q == 0 else 'real blanks, a line of %g × the box\'s counts' % q
        out.append((lab, [r for k, r in a.items() if k[0] == 'blanks' and ratio_of(k[1]) == q]))
    return out


def _count(by, keyf, code='after'):
    """How many of ``code``'s series match ``keyf`` (on their (part, case, rep) key)."""
    return sum(1 for k in by[code] if keyf(k))


def _one_count(by, keyfs):
    """The one series count shared by every key test in ``keyfs`` (a figure title states one number)."""
    got = sorted(set(_count(by, f) for f in keyfs))
    if len(got) != 1:
        raise ValueError('the groups differ in size: %s' % got)
    return got[0]


def fig2(out, by, nums):
    plt = _plt()
    F = 'fig2'
    rows = f2_rows(by)
    n = len(rows)
    n_syn = _one_count(by, [(lambda c: lambda k: k[:2] == ('synthetic', c))(c) for c, _ in SYN_CASES])
    n_nl = _count(by, lambda k: k[0] == 'noline')
    fig = plt.figure(figsize=(15, 9.6))
    lo_x, hi_x = 0.1, 3e4
    axes = []
    for i, (col, title) in enumerate((('dchi2_det', 'A: against the line at the detector\'s width (the rule)'),
                                      ('dchi2_bg', 'B: against the background alone (the alternative)'))):
        ax = fig.add_axes([0.2 + i * 0.4, 0.235, 0.27, 0.69])
        axes.append(ax)
        for j, (lab, rs) in enumerate(rows):
            yj = n - 1 - j
            v = np.array([_f(r[col]) for r in rs])
            ok = np.array([r['free_credible'] == 'ok' for r in rs])
            has = np.isfinite(v)
            jit = np.array([((int(r['rep']) * 7919) % 41 - 20) / 60 for r in rs])
            vc = np.clip(v, lo_x, hi_x)
            for sel, mk, colr in ((has & ok, 'o', 'C0'), (has & ~ok, 'x', '0.55')):
                ax.plot(vc[sel], yj + jit[sel], mk, ms=2.6, color=colr, alpha=0.6, mew=0.8)
            low, high = int(np.sum(has & (v < lo_x))), int(np.sum(has & (v > hi_x)))
            kept = int(np.sum(has & ok & (v > GATE)))
            txt = '%d of %d kept' % (kept, len(rs))
            extra = []
            if (~has).sum():
                extra.append('%d no line' % int((~has).sum()))
            if low:
                extra.append('%d below %g' % (low, lo_x))
            if high:
                extra.append('%d above %g' % (high, hi_x))
            ax.text(1.015, yj, txt + ('\n' + ', '.join(extra) if extra else ''), transform=ax.get_yaxis_transform(),
                    fontsize=7, va='center', ha='left')
            nums.add(F, 'AB'[i], lab, 'series', len(rs))
            nums.add(F, 'AB'[i], lab, 'line kept (ok and above %g)' % GATE, kept)
            nums.add(F, 'AB'[i], lab, 'refused by the width/centre check', int(np.sum(has & ~ok)))
            nums.add(F, 'AB'[i], lab, 'no line in the free fit', int((~has).sum()))
            nums.add(F, 'AB'[i], lab, 'drawn at the left edge', low)
            nums.add(F, 'AB'[i], lab, 'drawn at the right edge', high)
            for r, vi in zip(rs, v):
                nums.add(F, 'AB'[i], '%s|%s|%s' % (r['part'], r['case'], r['rep']), col, vi)
        ax.axvline(GATE, color='C3', lw=1.2)
        ax.text(GATE * 1.08, -0.55, '25', color='C3', fontsize=8, va='bottom')
        ax.set_xscale('log')
        ax.set_xlim(lo_x / 1.3, hi_x * 1.3)
        ax.set_ylim(-0.6, n - 0.4)
        ax.set_yticks(range(n))
        ax.set_yticklabels([lab for lab, _ in rows][::-1] if i == 0 else [''] * n, fontsize=8)
        ax.set_xlabel('how much the sum\'s line lowers the sum\'s χ² (log axis)')
        ax.set_title(title, fontsize=9.5, loc='left')
        ax.grid(axis='x', alpha=0.3)
        for yy in (n - 2.5, n - 8.5):
            ax.axhline(yy, color='0.7', lw=0.6)
    axes[0].plot([], [], 'o', color='C0', label='the line passes the width and centre check')
    axes[0].plot([], [], 'x', color='0.55', label='refused by that check (falls back either way)')
    axes[0].legend(fontsize=7.5, loc='lower left', bbox_to_anchor=(0.0, 1.06), ncol=2, frameon=False)
    foot = [
        'Each point is one series of 10 spectra; its sum fitted with the line\'s width and centre free (the grid\'s '
        'lowest χ² of the ok results, before any check). "Kept": the line passes the width and centre check (0.5 to '
        '2.5 × the detector\'s width, within half a width of the energy asked) and lowers the χ² by more than 25 (the '
        'red line); every other series is read at the detector\'s width (the fallback). The points of a row are '
        'spread up and down only to be seen.',
        'HOW EACH NUMBER IS MADE (lss_core.fitcore.fluorescence.line_delta_chi2, Fit lines\' own test for A). A: χ² of the sum '
        'fitted with a Gaussian at the detector\'s width at the energy asked and the quadratic background, every '
        'height linear (weighted linear least squares), less χ² of the sum fitted with the line, its width and centre '
        'free; B: the same with the background alone in place of the Gaussian. Both over Fit lines\' box with the '
        'sum\'s Poisson σ. Synthetic rows: %d series each (%d with no line), seeds as in fitstudies.sum_fit_choice. '
        % (n_syn, n_nl // 2) +
        'Real blanks: the ten clean public blanks, every line and count level, 3 series each; their line counts are '
        'the line family\'s photons in the box.',
        'NOT SHOWN: series whose free fit found no ok line at all (counted at the right, "no line": they fall back); '
        'values below %g (a line no better than the comparison, or worse) or above %g are drawn at the axis\'s edge '
        'and counted at the right.' % (lo_x, hi_x),
    ]
    _text(fig, 0.165, foot, width=230, size=7.4)
    fig.savefig(os.path.join(out, 'fig2_line_test.png'), dpi=110)
    plt.close(fig)


# ---- figure 3: readings ---------------------------------------------------------------------------------------

CODES = (('before', '0.35', 'before the rule'), ('grid only', 'C2', 'the grid alone (no line test)'),
         ('after', 'C0', 'after the rule (the grid and the line test)'),
         ('alternative', 'C1', 'the alternative (against the background alone)'))


def _codes():
    """CODES present in the study's rows (the grid alone is beside since the owner's decision of 2026-12-05)."""
    return [c for c in CODES if c[0] in _BY]


def _x(i, j):
    """The x of code ``j``'s strip in group ``i``."""
    return i + (j - (len(_codes()) - 1) / 2) * 0.22


def _col(code):
    return {c: col for c, col, _ in CODES}[code]


def pooled(rs, width=True):
    """(fallbacks, median mean_rel, pull mean, pull SD) over the series ``rs``, every spectrum's pull pooled; with
    the width's error where ``width``."""
    n = np.array([int(r['n']) for r in rs], float)
    m = np.array([_f(r['pullw_mean' if width else 'pull_mean']) for r in rs])
    s = np.array([_f(r['pullw_sd' if width else 'pull_sd']) for r in rs])
    ok = np.isfinite(m) & np.isfinite(s) & (n > 0)
    mu = float(np.sum(n[ok] * m[ok]) / np.sum(n[ok]))
    sd = math.sqrt(float(np.sum(n[ok] * (s[ok] ** 2 + (m[ok] - mu) ** 2)) / np.sum(n[ok])))
    rel = np.array([_f(r['mean_rel']) for r in rs])
    return sum(int(r['fallback']) for r in rs), float(np.nanmedian(rel)) if np.isfinite(rel).any() else \
        float('nan'), mu, sd


def changed(by):
    """The real blank series whose decision (read from the sum's line, or the fallback) differs before and after
    the rule: [(key, before row, after row)]."""
    return sorted(((k, by['before'][k], a) for k, a in by['after'].items()
                   if k[0] == 'blanks' and by['before'][k]['fallback'] != a['fallback']),
                  key=lambda t: (ratio_of(t[0][1]), t[0][1], t[0][2]))


def _strips(ax, groups, col_name, scale, lims, nums, F, panel, unit):
    """One strip per (group, code): each series a point (o read from the sum's line, × at the detector's width),
    the median a black bar, under it how many ×, and how many lie beyond the axis (drawn at its edge)."""
    lo_y, hi_y = lims
    for i, (gname, keyf) in enumerate(groups):
        for j, (code, _, _) in enumerate(_codes()):
            col = _col(code)
            rs = [r for k, r in by_code(code).items() if keyf(k)]
            v = scale * np.array([_f(r[col_name]) for r in rs])
            fb = np.array([r['fallback'] == '1' for r in rs])
            xc = _x(i, j)
            jit = np.array([((int(r['rep']) * 7919 + len(r['case']) * 31) % 41 - 20) / 300 for r in rs])
            vc = np.clip(v, lo_y, hi_y)
            ax.plot(xc + jit[~fb], vc[~fb], 'o', ms=2, color=col, alpha=0.45)
            ax.plot(xc + jit[fb], vc[fb], 'x', ms=3.5, color=col, alpha=0.9, mew=0.9)
            med = float(np.nanmedian(v))
            ax.plot([xc - 0.09, xc + 0.09], [med, med], color='k', lw=2.2)
            n_hi, n_lo = int(np.sum(v > hi_y)), int(np.sum(v < lo_y))
            beyond = ''.join('\n%d %s' % (nn, w) for nn, w in ((n_hi, 'above'), (n_lo, 'below')) if nn)
            ax.text(xc, lo_y - 0.03 * (hi_y - lo_y), '%d ×%s' % (fb.sum(), beyond), ha='center', va='top',
                    fontsize=7, color=col)
            nums.add(F, panel, '%s %s' % (gname, code), 'median ' + col_name, med, unit)
            nums.add(F, panel, '%s %s' % (gname, code), 'fell back', int(fb.sum()))
            nums.add(F, panel, '%s %s' % (gname, code), 'drawn at the top edge', n_hi)
            nums.add(F, panel, '%s %s' % (gname, code), 'drawn at the bottom edge', n_lo)
            for r, vi in zip(rs, v):
                nums.add(F, panel, '%s|%s|%s %s' % (r['part'], r['case'], r['rep'], code), col_name, vi, unit)
    ax.axhline(0, color='k', lw=0.7)
    ax.set_ylim(lo_y - 0.2 * (hi_y - lo_y), hi_y + 0.03 * (hi_y - lo_y))
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.set_xticks(range(len(groups)))
    ax.grid(axis='y', alpha=0.3)


_BY = {}


def by_code(code):
    return _BY[code]


def fig3(out, by, nums):
    plt = _plt()
    F = 'fig3'
    _BY.clear()
    _BY.update(by)
    fig = plt.figure(figsize=(15, 16))
    W = 0.86
    syn_f = [(lambda c: lambda k: k[:2] == ('synthetic', c))(c) for c, _ in SYN_CASES]
    n_syn = _one_count(by, syn_f)
    n_sp = sorted(set(sum(int(r['n']) for k, r in by['after'].items() if f(k)) for f in syn_f))
    lvl_f = [(lambda q: lambda k: k[0] == 'blanks' and ratio_of(k[1]) == q)(q) for q in RATIOS]
    n_lvl = _one_count(by, lvl_f)
    # A: each synthetic series' mean reading over the truth
    axA = fig.add_axes([0.08, 0.765, W, 0.18])
    syn = [(lab, (lambda c: lambda k: k[:2] == ('synthetic', c))(case)) for case, lab in SYN_CASES]
    _strips(axA, syn, 'mean_rel', 100.0, (-100.0, 200.0), nums, F, 'A', '%')
    axA.set_xticklabels(['Cu Kα %s the detector\'s width\n%s counts per spectrum' % tuple(lab.split(', '))
                         for _, lab in SYN_CASES], fontsize=8)
    axA.set_ylabel('the series\' mean reading\nover the truth − 1 (%)')
    axA.set_title('A: synthetic series, %d per case, each point one series (o read from the sum\'s line, × at the '
                  'detector\'s width); black bar the median;\nunder each strip: how many ×, and how many lie beyond the '
                  'axis (drawn at its edge)' % n_syn, fontsize=9.5, loc='left')
    handles = [axA.plot([], [], 's', color=_col(code), label=lab)[0] for code, _, lab in _codes()]
    fig.legend(handles=handles, fontsize=8.5, loc='upper center', bbox_to_anchor=(0.5, 0.995), ncol=len(handles),
               title='the %d strips of each case, left to right' % len(handles), title_fontsize=8)
    # B: the pulls
    axB = fig.add_axes([0.08, 0.58, W, 0.13])
    axB.axhspan(-1, 1, color='0.92')
    for i, (case, lab) in enumerate(SYN_CASES):
        for j, (code, _, _) in enumerate(_codes()):
            col = _col(code)
            rs = [r for k, r in by[code].items() if k[:2] == ('synthetic', case)]
            nf, med, mu, sd = pooled(rs, width=True)
            xc = _x(i, j)
            axB.errorbar(xc, mu, yerr=sd, fmt='o', color=col, capsize=3, ms=5)
            axB.text(xc, mu + sd + 0.2, '%+.2f\n± %.2f' % (mu, sd), fontsize=6, ha='center', va='bottom', color=col)
            nums.add(F, 'B', '%s %s' % (lab, code), 'pull mean', mu)
            nums.add(F, 'B', '%s %s' % (lab, code), 'pull SD', sd)
    axB.axhline(0, color='k', lw=0.7)
    axB.set_xlim(-0.6, len(SYN_CASES) - 0.4)
    axB.set_ylim(-7, 4.5)
    axB.set_xticks(range(len(SYN_CASES)))
    axB.set_xticklabels(['Cu Kα %s the detector\'s width\n%s counts per spectrum' % tuple(lab.split(', '))
                         for _, lab in SYN_CASES], fontsize=8)
    axB.set_ylabel('pull: (reading − truth)\n/ its error')
    axB.set_title('B: the same series\' pulls, all %s spectra of a case: dot their mean, bar ± their SD (written '
                  'above); honest errors give 0 ± 1 (the grey band)' % ' or '.join(str(v) for v in n_sp),
                  fontsize=9.5, loc='left')
    # C: the real blanks with a line, by level; D: with no line
    axC = fig.add_axes([0.08, 0.30, W * 0.74, 0.21])
    lv = [('%g × the box\'s counts' % q, (lambda q: lambda k: k[0] == 'blanks' and ratio_of(k[1]) == q)(q))
          for q in RATIOS[1:]]
    _strips(axC, lv, 'mean_rel', 100.0, (-100.0, 300.0), nums, F, 'C', '%')
    axC.set_xticklabels(['a line of %g × the\nbox\'s counts added' % q for q in RATIOS[1:]], fontsize=8)
    axC.set_ylabel('the series\' mean reading\nover the truth − 1 (%)')
    axC.set_title('C: real blanks with a line added, %d series per level (the truth known)' % n_lvl, fontsize=9.5,
                  loc='left')
    axD = fig.add_axes([0.08 + W * 0.8, 0.30, W * 0.2, 0.21])
    _strips(axD, [('no line', lambda k: k[0] == 'blanks' and ratio_of(k[1]) == 0)], 'mean_z', 1.0, (-4.0, 8.0),
            nums, F, 'D', '')
    axD.set_xticklabels(['no line added'], fontsize=8)
    axD.set_ylabel('the series\' mean reading over one\nspectrum\'s error (honest: ±0.32)')
    axD.set_title('D: no line, %d series\n(the truth is 0)' % n_lvl, fontsize=9.5, loc='left')
    ch = changed(by)
    kinds = {}
    for k, b, a in ch:
        kinds.setdefault((ratio_of(k[1]), a['fallback']), []).append(k)
    lines = ['DECISIONS THAT CHANGE before → after on the real blanks (%d of %d series): ' % (
        len(ch), sum(1 for k in by['after'] if k[0] == 'blanks')) + '; '.join(
        'level %g: %d to the fallback, %d to the sum\'s line' % (q, len(kinds.get((q, '1'), [])),
                                                                 len(kinds.get((q, '0'), [])))
        for q in RATIOS)]
    for q in RATIOS:
        nums.add(F, 'text', 'level %g' % q, 'line -> fallback', len(kinds.get((q, '1'), [])))
        nums.add(F, 'text', 'level %g' % q, 'fallback -> line', len(kinds.get((q, '0'), [])))
    # the synthetic series with no line: how many read a line (do not fall back), by code and background
    noline = {}
    for code, _, lab in _codes():
        rs = [(k[1], r) for k, r in by[code].items() if k[0] == 'noline']
        for case in sorted(set(c for c, _ in rs)):
            n = sum(1 for c, r in rs if c == case and r['fallback'] == '0')
            nums.add(F, 'text', 'no line, %s' % case, '%s: read a line' % code, n)
            noline.setdefault(code, []).append((case, n, sum(1 for c, _ in rs if c == case)))
    n_noline = sum(t for _, _, t in next(iter(noline.values()))) if noline else 0
    said = {'before': 'before the rule', 'grid only': 'with the grid alone', 'after': 'after the rule',
            'alternative': 'with the alternative'}
    reads = ['%s: %s' % (said[code], ', '.join('%d of the %s background\'s' % (n, case) for case, n, _ in v if n))
             for code, v in noline.items() if any(n for _, n, _ in v)]
    quiet = [said[code] for code, v in noline.items() if not any(n for _, n, _ in v)]
    foot = lines + [
        'HOW EACH NUMBER IS MADE. A series\' mean reading: the average of its 10 spectra\'s line areas, over the truth '
        '(synthetic: the line\'s counts; real blanks: the line family\'s photons in the box times the reading\'s own '
        'factor on a noise-free twin of the condition, the free-width fit\'s or the fallback\'s), less 1; with no '
        'line, the average over one spectrum\'s error (the RMS of the 10 errors), not over the average\'s own error: '
        'honest errors give a spread of about 0.32 (1/√10) there. Pull: one spectrum\'s (reading − truth) / its '
        'error, the width\'s error added in quadrature where the line\'s width was fitted on the sum. The alternative: '
        'the after code\'s free-width line used where it passes the width and centre check and lowers the sum\'s χ² '
        'by more than 25 against the background alone, with that fit\'s reading, else the fallback\'s; both readings '
        'made in the after run (fitstudies.sum_fit_choice run --extra; sum_fit_choice.alternative). The grid alone: the after '
        'code with the line test off (run --no-line-test), the code the owner first chose. Real blanks: the ten '
        'clean public blanks, every line and count level (1000 or 3000 counts in the box), 3 series each.',
        'NOT SHOWN: the series one by one (series.csv); the %d series with no line in the synthetic set (%s; '
        'summary.md).' % (n_noline, '; '.join((['all fall back ' + ' and '.join(quiet)] if quiet else []) +
                                              (['read a line: ' + '; '.join(reads)] if reads else []))),
    ]
    _text(fig, 0.235, foot, width=230, size=7.4)
    fig.savefig(os.path.join(out, 'fig3_readings.png'), dpi=110, bbox_inches='tight', pad_inches=0.2)
    plt.close(fig)


def main(out=None):
    out = out or sfc.STUDY
    os.makedirs(out, exist_ok=True)
    nums = Numbers()
    by = load()
    fig1(out, nums)
    fig2(out, by, nums)
    fig3(out, by, nums)
    nums.write(os.path.join(out, 'numbers.csv'))
    print('figures and numbers.csv -> %s (%d values)' % (out, len(nums.rows)))
