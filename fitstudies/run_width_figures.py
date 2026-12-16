"""The figures of ``docs/studies/run_width/`` (``python -m fitstudies.run_width figures --runs ...``): fig1, the
measurement (Part A, from ``measure_blanks.csv``, ``measure_synthetic.csv`` and ``measure_compton.csv``); fig2, the
sum-fit options again with the width from the run (Part B, from the four runs, whose table is written as
``options.csv``, and the paired bootstrap of its comparisons as ``bootstrap.csv``). ``numbers.csv`` holds every value
drawn.

The bootstrap (the study's second review, S4): for a row of the table (a case and a level), its series are resampled
with replacement ``BOOT`` times, the same series for every code (paired: the codes ran on the same spectra). Each
resample gives each code's median error (the median of its series' mean readings over the truth, less 1) and its
coverage (the share of the resampled series' spectra within their error); a comparison's interval is the 2.5 to 97.5
% of the difference over the resamples. A claim that one code reads closer to the truth than another is made only
where the interval of the difference of the two |median errors| leaves out 0. The real blanks' series come from ten
blanks: ``bootstrap.csv`` also gives each real-blank comparison resampled by blank (``blank_lo``, ``blank_hi``)."""
import math
import os
import zlib

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from fitstudies import run_width as rw  # noqa: E402
from lss_core.fitcore import fluorescence as fluo  # noqa: E402

UNDER, OVER, RIGHT, BAND = '#f6dce9', '#fbf0bd', '#e3f2ea', '#eeeeee'
LEVELS = ((2e4, '#7aa6d6', '2e4'), (2e5, '#2b6cb0', '2e5'), (2e6, '#12355f', '2e6'))
NUMBERS = []
BOOT = 2000                 # resamples
CI = (2.5, 97.5)            # % of the resampled differences: the interval quoted


def _num(name, value, unit=''):
    NUMBERS.append(dict(name=name, value=repr(float(value)) if isinstance(value, (int, float, np.floating)) else
                        str(value), unit=unit))
    return value


# ---- fig1: the measurement --------------------------------------------------------------------------------------

def _pull(m, err, ref, ref_err):
    return (m - ref) / math.hypot(err, ref_err)


def fig1():
    bl = rw._read(os.path.join(rw.STUDY, 'measure_blanks.csv'))
    sy = rw._read(os.path.join(rw.STUDY, 'measure_synthetic.csv'))
    cp_path = os.path.join(rw.STUDY, 'measure_compton.csv')
    cp = rw._read(cp_path) if os.path.exists(cp_path) else []
    f = rw._f
    fig = plt.figure(figsize=(15, 11.8))
    fig.text(0.01, 0.99, 'The detector\'s width from the run: the elastic peak\'s width on the series\' sum '
             '(fitcore measure_noise, #459)', fontsize=13, weight='bold', va='top')
    fig.text(0.01, 0.966, 'Fit lines needs the detector\'s width wherever it does not fit the line\'s own (the '
             'fallback, a single spectrum, the line check, the limits). Today it takes it from a noise of 0.12 keV '
             'unless the user sets one.\nThe elastic (Rayleigh) peak is in every spectrum and is the detector\'s '
             'width at the beam energy; the noise follows from it, and the width at the line from the noise '
             '(Fano 0.115).', fontsize=9.5, va='top', linespacing=1.35)
    from matplotlib.patches import Patch
    band = Patch(color=BAND, label='grey band: +-2 %, the model\'s own spread (its SD on B), in every error')
    # A: the public blanks
    ax = fig.add_axes([0.06, 0.43, 0.40, 0.44])
    order = sorted(bl, key=lambda r: (-f(r['beam_kev']), r['id']))
    xs = np.arange(len(order))
    ref = np.array([f(r['scatter_fwhm']) for r in order])
    mea = np.array([f(r['fwhm']) for r in order])
    err = np.array([f(r['fwhm_err']) for r in order])
    dfl = np.array([f(r['default_fwhm']) for r in order])
    ax.axhspan(0.98, 1.02, color=BAND, lw=0)
    ax.axhline(1.0, color='#888888', lw=0.8)
    h1, = ax.plot(xs, dfl / ref, 'x', color='#b03030', ms=8, mew=1.6, label='the default model (noise 0.12 keV)')
    h2 = ax.errorbar(xs, mea / ref, yerr=err / ref, fmt='o', color='#2b6cb0', ms=6, capsize=3,
                     label='measured on the elastic (error: statistical and the model\'s 2 %)')
    ax.set_xticks(xs)
    ax.set_xticklabels([r['id'] for r in order], rotation=60, fontsize=8)
    ax.set_ylabel('FWHM at the beam / the full model\'s (mca_scatter)', fontsize=9)
    r_mea, r_dfl = mea / ref, dfl / ref
    lo = min(r_dfl.min(), (r_mea - err / ref).min(), 0.98)
    hi = max(r_dfl.max(), (r_mea + err / ref).max(), 1.02)
    ax.set_ylim(lo - 0.04, hi + 0.15)                        # from the data, room above for the legend
    ax.set_title('A. The %d public real blanks: each one\'s elastic width against mca_scatter\'s full model of it'
                 % len(bl), fontsize=9.5, loc='left')
    ax.legend(handles=[h1, h2, band], loc='upper right', fontsize=8, frameon=False)
    low61 = np.array([v for v, r in zip(r_mea, order) if f(r['beam_kev']) == 6.1])
    fano = np.array([f(r['fano']) for r in bl if r.get('fano', '') != ''])
    cov_over = np.array([f(r['fwhm_cov_err']) / f(r['fwhm_stat_err']) for r in bl])
    _num('blanks_used', sum(int(r['used']) for r in bl), 'of %d' % len(bl))
    _num('blanks_measured_over_full_min', r_mea.min())
    _num('blanks_measured_over_full_max', r_mea.max())
    _num('blanks_measured_over_full_median', float(np.median(r_mea)))
    _num('blanks_default_over_full_min', r_dfl.min())
    _num('blanks_default_over_full_max', r_dfl.max())
    _num('blanks_full_over_default_min', 1.0 / r_dfl.max())
    _num('blanks_full_over_default_max', 1.0 / r_dfl.min())
    _num('blanks_6.1_keV_measured_over_full_min', low61.min())
    _num('blanks_6.1_keV_measured_over_full_max', low61.max())
    _num('blanks_own_fano_n', len(fano), 'blanks with one (quantities.csv)')
    _num('blanks_own_fano_min', fano.min())
    _num('blanks_own_fano_max', fano.max())
    _num('blanks_cov_over_profile_min', cov_over.min(), 'curve_fit covariance error / profile error')
    _num('blanks_cov_over_profile_max', cov_over.max(), 'curve_fit covariance error / profile error')
    pulls = {}
    for r in bl:
        m, e, rf, re = f(r['fwhm']), f(r['fwhm_err']), f(r['scatter_fwhm']), f(r['scatter_fwhm_err'])
        st, cv = f(r['fwhm_stat_err']), f(r['fwhm_cov_err'])
        pulls[r['id']] = _num('blank_%s_pull' % r['id'], _pull(m, e, rf, re),
                              '(measured - full model) / both errors in quadrature')
        _num('blank_%s_pull_larger_error' % r['id'], _pull(m, math.hypot(max(st, cv), fluo.WIDTH_MODEL_SPREAD * m),
                                                           rf, re), 'the same with the larger of the two errors')
        _num('blank_%s_cov_over_profile' % r['id'], cv / st)
        _num('blank_%s_centre_minus_beam' % r['id'], f(r['centre']) - f(r['beam_kev']), 'keV')
        for step in ('p10', 'p20'):
            if r.get('fwhm_stat_err_%s' % step, '') != '':
                _num('blank_%s_profile_err_%s' % (r['id'], step), f(r['fwhm_stat_err_%s' % step]) / m,
                     'the profile error with the width held %s %% off, of the width' % step[1:])
        _num('blank_%s_chi2_dof' % r['id'], f(r['chi2_dof']))
    off = sorted(((k, v) for k, v in pulls.items() if abs(v) > 2), key=lambda kv: kv[1])
    _num('blanks_within_2_sigma', len(pulls) - len(off), 'of %d' % len(pulls))
    worst_cov = max(bl, key=lambda r: f(r['fwhm_cov_err']) / f(r['fwhm_stat_err']))
    # B: synthetic
    ax2 = fig.add_axes([0.55, 0.43, 0.43, 0.44])
    beams = (6.1, 7.2, 9.2, 10.0)
    ax2.axhspan(0.98, 1.02, color=BAND, lw=0)
    ax2.axhline(1.0, color='#888888', lw=0.8)
    summary, by_beam, drawn = [], {}, []
    for k, (n, col, lab) in enumerate(LEVELS):
        rows = [r for r in sy if f(r['elastic']) == n]
        used = [r for r in rows if int(r['used'])]
        ratio = np.array([f(r['fwhm']) / f(r['true_fwhm']) for r in used])
        pull = np.array([(f(r['fwhm']) - f(r['true_fwhm'])) / f(r['fwhm_err']) for r in used])
        big = np.array([math.hypot(max(f(r['fwhm_stat_err']), f(r.get('fwhm_cov_err'))),
                                   fluo.WIDTH_MODEL_SPREAD * f(r['fwhm'])) for r in used])
        cover_big = float(np.mean(np.abs([f(r['fwhm']) - f(r['true_fwhm']) for r in used]) < big)) \
            if np.all(np.isfinite(big)) else float('nan')
        summary.append((lab, len(used), len(rows), float(np.median(ratio)), float(np.std(ratio)),
                        float(np.mean(np.abs(pull) < 1)), float(np.percentile(ratio, 5)),
                        float(np.percentile(ratio, 95)), cover_big))
        for i, e0 in enumerate(beams):
            v = np.array([f(r['fwhm']) / f(r['true_fwhm']) for r in used if f(r['beam_kev']) == e0])
            drawn.append(v)
            jit = (np.random.default_rng([k, i]).random(len(v)) - 0.5) * 0.18
            ax2.plot(i + (k - 1) * 0.25 + jit, v, '.', color=col, ms=3, alpha=0.55)
            ax2.plot([i + (k - 1) * 0.25 - 0.1, i + (k - 1) * 0.25 + 0.1], [np.median(v)] * 2, color='k', lw=1.6)
            by_beam[(e0, lab)] = _num('synthetic_median_ratio_%g_keV_%s' % (e0, lab), float(np.median(v)))
            _num('synthetic_sd_ratio_%g_keV_%s' % (e0, lab), float(np.std(v)))
            _num('synthetic_p5_ratio_%g_keV_%s' % (e0, lab), float(np.percentile(v, 5)))
            _num('synthetic_p95_ratio_%g_keV_%s' % (e0, lab), float(np.percentile(v, 95)))
            _num('synthetic_min_ratio_%g_keV_%s' % (e0, lab), float(v.min()))
            _num('synthetic_max_ratio_%g_keV_%s' % (e0, lab), float(v.max()))
    for lab, nu, nt, med, sd, cov, p5, p95, cov_big in summary:
        _num('synthetic_used_%s' % lab, nu, 'of %d' % nt)
        _num('synthetic_median_ratio_%s' % lab, med)
        _num('synthetic_sd_ratio_%s' % lab, sd)
        _num('synthetic_p5_ratio_%s' % lab, p5)
        _num('synthetic_p95_ratio_%s' % lab, p95)
        _num('synthetic_coverage_%s' % lab, cov)
        _num('synthetic_coverage_larger_error_%s' % lab, cov_big, 'with curve_fit\'s covariance error where larger')
    # by beam, angle and Compton/Rayleigh ratio (all levels): where the bias sits
    for e0 in beams:
        for ang in (75.0, 90.0, 120.0):
            for cr in (0.8, 2.0):
                v = [f(r['fwhm']) / f(r['true_fwhm']) for r in sy if int(r['used']) and f(r['beam_kev']) == e0
                     and f(r['angle_deg']) == ang and f(r['compton_ratio']) == cr]
                _num('synthetic_median_ratio_%g_keV_%g_deg_compton_%g' % (e0, ang, cr), float(np.median(v)),
                     'the Compton peak %.3f keV under the beam' % (e0 - fluo.compton_kev(e0, ang)))
    allv = np.concatenate([r for r in drawn if len(r)])
    allu = np.array([f(r['fwhm']) / f(r['true_fwhm']) for r in sy if int(r['used'])])
    _num('synthetic_used_all', len(allu), 'of %d' % len(sy))
    _num('synthetic_median_ratio_all', float(np.median(allu)))
    _num('synthetic_sd_ratio_all', float(np.std(allu)))
    _num('synthetic_p5_ratio_all', float(np.percentile(allu, 5)))
    _num('synthetic_p95_ratio_all', float(np.percentile(allu, 95)))
    comp = {}
    for r in cp:
        key = (r['profile'], f(r['beam_kev']), f(r['angle_deg']))
        comp.setdefault(key, []).append(f(r['fwhm']) / f(r['true_fwhm']))
    for (prof, e0, ang), v in sorted(comp.items()):
        comp[(prof, e0, ang)] = _num('compton_%s_%g_keV_%g_deg_median_ratio' % (prof, e0, ang), float(np.median(v)),
                                     'of %d spectra (measure_compton.csv)' % len(v))
    ax2.set_xticks(range(len(beams)))
    ax2.set_xticklabels(['%g keV beam' % b for b in beams], fontsize=9)
    ax2.set_ylabel('measured FWHM / the true FWHM at the beam', fontsize=9)
    ax2.set_ylim(min(allv.min(), 0.98) - 0.02, max(allv.max(), 1.02) + 0.06)     # from the data, legend room
    ax2.set_title('B. The %d used of %d synthetic spectra of known width (bench generator)' % (len(allu), len(sy)),
                  fontsize=9.5, loc='left')
    from matplotlib.lines import Line2D
    ax2.legend(handles=[Line2D([], [], marker='.', ls='', color=c, ms=8, label='%s elastic photons' % lab)
                        for _, c, lab in LEVELS] + [Line2D([], [], color='k', lw=1.6, label='median'), band],
               loc='upper right', fontsize=8, frameon=False, ncol=2)
    syn61 = [by_beam[(6.1, lab)] for _, _, lab in LEVELS]
    wid = worst_cov
    wm = f(wid['fwhm'])
    lines = ['READ IT LIKE THIS',
             '- A: the default model is %.2f to %.2f x the full model\'s width on these blanks; the measurement is '
             '%.2f to %.2f x (median %.2f). %d of %d blanks measured.' % (
                 r_dfl.min(), r_dfl.max(), r_mea.min(), r_mea.max(), float(np.median(r_mea)),
                 sum(int(r['used']) for r in bl), len(bl)),
             '   The full model is a fit too (3 keV, its own Compton profile), not the truth. Against both errors in '
             'quadrature the two agree within 2 sigma on %d of %d;' % (len(pulls) - len(off), len(pulls)),
             '   off by more: %s. The 6.1 keV blanks read %.0f-%.0f %% below it, while B\'s 6.1 keV spectra read '
             '%.1f-%.1f %% above the truth: opposite signs, not explained here.'
             % (', '.join('%s %+.1f sigma' % kv for kv in off) or 'none', 100 * (1 - low61.max()),
                100 * (1 - low61.min()), 100 * (min(syn61) - 1), 100 * (max(syn61) - 1)),
             '   At 6.1 keV and 90 deg the reading follows the Compton profile\'s shape: %s '
             '(median, measure_compton.csv).' % (
                 ', '.join('the generator\'s %s profile reads %.3f' % (p, comp[(p, 6.1, 90.0)])
                           for p in ('shells', 'hydrogenic') if (p, 6.1, 90.0) in comp) or 'not measured'),
             '   %s: curve_fit\'s covariance error is %.1fx the profile\'s, and with it the pull is %+.1f sigma. The '
             'profile is kept: its chi2, held 3, 10 and 20 %% off, gives %.1f, %.1f and %.1f %%.'
             % (wid['id'], f(wid['fwhm_cov_err']) / f(wid['fwhm_stat_err']),
                _pull(wm, math.hypot(max(f(wid['fwhm_stat_err']), f(wid['fwhm_cov_err'])),
                                     fluo.WIDTH_MODEL_SPREAD * wm), f(wid['scatter_fwhm']), f(wid['scatter_fwhm_err'])),
                100 * f(wid['fwhm_stat_err']) / wm, 100 * f(wid.get('fwhm_stat_err_p10')) / wm,
                100 * f(wid.get('fwhm_stat_err_p20')) / wm),
             '- B: median measured / true %s at %s elastic photons; spread (SD) %s.'
             % ('/'.join('%.3f' % s[3] for s in summary), '/'.join(s[0] for s in summary),
                '/'.join('%.1f %%' % (100 * s[4]) for s in summary)),
             '   Its error holds the truth in %s (0.68 is honest); with curve_fit\'s covariance error where that is '
             'larger, in %s.' % ('/'.join('%.2f' % s[5] for s in summary), '/'.join('%.2f' % s[8] for s in summary)),
             '   By beam (2e4/2e5/2e6 elastic photons): at 6.1 keV, where the Compton peak sits under the elastic, %s; '
             'at 9.2 keV %s; at 10 keV %s.'
             % ('/'.join('%.3f' % by_beam[(6.1, lab)] for _, _, lab in LEVELS),
                '/'.join('%.3f' % by_beam[(9.2, lab)] for _, _, lab in LEVELS),
                '/'.join('%.3f' % by_beam[(10.0, lab)] for _, _, lab in LEVELS)),
             '   Used in %s of %s spectra a level (the rest: the width not measured to %g %%, or a misfit).'
             % ('/'.join(str(s[1]) for s in summary), '/'.join(str(s[2]) for s in summary),
                100 * fluo.WIDTH_PRECISION)]
    fig.text(0.01, 0.335, '\n'.join(lines), fontsize=9, va='top', linespacing=1.45)
    fig.text(0.01, 0.155, 'HOW EACH NUMBER IS MADE: measure_noise fits, over the beam %+g to %+g keV, a Gaussian '
             'elastic with a low-energy tail, a pseudo-Voigt Compton peak (its width the elastic\'s and a Doppler '
             'width in quadrature, its centre moving\nwith the elastic\'s) with the same tail, and a straight line, by '
             'weighted least squares from three starting widths; the width\'s error from the chi2 profile at +-%g %% '
             '(times sqrt(chi2/dof) where\nabove 1) and %g %% of the width in quadrature (the model\'s spread on B). '
             'A: the blanks\' whole spectra, sigma = sqrt(counts); the full model is '
             'docs/studies/mca_scatter/scatter_fits.csv\'s elastic_fwhm, with its error.\nB: synthetic.mca, water\'s '
             'Compton shells, 2theta 75/90/120 deg, noise 0.08/0.12/0.20 keV, tail 0/0.03/0.1 (decay 0.4 keV), '
             'shelf 0.01, Compton/Rayleigh 0.8/2, one Poisson draw each\n(fitstudies/run_width.py measure). The Compton '
             'profiles: measure_compton.csv, the generator\'s shells and its hydrogenic profile (FWHM 0.19 keV x E/10 '
             'keV), noise 0.12 keV, 2e5 elastic photons.'
             % (fluo.ELASTIC_WINDOW[0], fluo.ELASTIC_WINDOW[1], 100 * fluo.WIDTH_PROFILE_STEP,
                100 * fluo.WIDTH_MODEL_SPREAD), fontsize=7.8, va='top', linespacing=1.3)
    fig.text(0.01, 0.022, 'NOT SHOWN: the width at the line, which follows from this one through the Fano factor '
             '(its spread, %.3f to %.3f on the %d public blanks with their own, quantities.csv, is in the error away '
             'from the beam); known lines beside the\nelastic (measure_lines.csv, numbers.csv); private data.'
             % (fano.min(), fano.max(), len(fano)), fontsize=7.8, va='bottom', color='#7a0000')
    rw.check_layout(fig, 'fig1_measurement.png')
    fig.savefig(os.path.join(rw.STUDY, 'fig1_measurement.png'), dpi=130)
    plt.close(fig)


def lines_numbers():
    """numbers.csv's rows of ``measure_lines.csv`` (known lines beside the elastic): per kind, angle, level and
    variant, the spectra measured and used, and the measured / true FWHM of those used (median, SD, min, max), and
    the pulls (measured - true over the stated error) of those used."""
    rows = rw._read(os.path.join(rw.STUDY, 'measure_lines.csv'))
    f = rw._f
    groups = {}
    for r in rows:
        groups.setdefault((r['kind'], f(r['angle_deg']), f(r['level']), r['variant']), []).append(r)
    for (kind, ang, lv, v), rs in sorted(groups.items()):
        tag = 'lines_%s_%g_deg_level_%g_%s' % (kind, ang, lv, v)
        used = [r for r in rs if int(r['used'])]
        _num(tag + '_used', len(used), 'of %d' % len(rs))
        if not used:
            _num(tag + '_why', rs[0]['why'])
            continue
        x = np.array([f(r['fwhm']) / f(r['true_fwhm']) for r in used])
        p = np.array([(f(r['fwhm']) - f(r['true_fwhm'])) / f(r['fwhm_err']) for r in used])
        _num(tag + '_median', float(np.median(x)))
        _num(tag + '_sd', float(np.std(x)))
        _num(tag + '_min', float(x.min()))
        _num(tag + '_max', float(x.max()))
        _num(tag + '_pull_min', float(p.min()))
        _num(tag + '_pull_max', float(p.max()))
    # over every level of a kind and angle: the range of the levels' medians, and the SD of the variant over that
    # of 'fitted' (the scatter a variant adds)
    for kind, ang in sorted({(k, a) for k, a, _, _ in groups}):
        variants = sorted({v for k, a, _, v in groups if (k, a) == (kind, ang)})
        for v in variants:
            meds = [float(np.median([f(r['fwhm']) / f(r['true_fwhm']) for r in rs if int(r['used'])]))
                    for (k, a, _, vv), rs in sorted(groups.items()) if (k, a, vv) == (kind, ang, v)
                    and any(int(r['used']) for r in rs)]
            if meds:
                _num('lines_%s_%g_deg_%s_median_lowest' % (kind, ang, v), min(meds))
                _num('lines_%s_%g_deg_%s_median_highest' % (kind, ang, v), max(meds))


# ---- Part B: the paired bootstrap over series (S4) --------------------------------------------------------------

def load(runs):
    """{code: (series rows, spectrum rows)} of the runs, and 'rule_run_wide' (option 3, ``rw.widened``)."""
    out = {code: (rw._read(os.path.join(folder, 'series.csv')), rw._read(os.path.join(folder, 'spectra.csv')))
           for code, folder in runs.items()}
    if 'rule_run' in out:
        out['rule_run_wide'] = rw.widened(out['rule_run'])[:2]
    return out


def per_series(ser, spec):
    """{(case, level, rep): dict(rel, hits, n, truth, fell, seconds, blank)}: each series' mean reading over the
    truth less 1 (nan without a truth), its spectra within their error and its spectra (options_table's coverage)."""
    f = rw._f
    out = {}
    for r in ser:
        out[(r['case'], float(r['counts']), r['rep'])] = dict(
            rel=f(r['mean_rel']) if r['mean_rel'] != '' else float('nan'), hits=0, n=0, truth=f(r['truth']),
            fell=int(r['fallback']), seconds=f(r['seconds']), blank=(r.get('blank') or '').split('|')[0])
    for s in spec:
        d = out[(s['case'], float(s['counts']), s['rep'])]
        d['hits'] += int(abs(f(s['area']) - d['truth']) < math.hypot(f(s['area_err']), f(s['width_err'])))
        d['n'] += 1
    return out


class Boot:
    """The paired bootstrap of the runs' table (module docstring)."""

    def __init__(self, loaded):
        self.ps = {code: per_series(*v) for code, v in loaded.items()}
        self._rows = {}

    def ids(self, case, level):
        """The series of a row that every code that ran it has."""
        sets = [{k[2] for k in d if k[:2] == (case, level)} for d in self.ps.values()]
        sets = [s for s in sets if s]
        return sorted(set.intersection(*sets)) if sets else []

    def _idx(self, case, level, by_blank=False):
        key = (case, level, by_blank)
        if key not in self._rows:
            ids = self.ids(case, level)
            rng = np.random.default_rng([459, 5, zlib.crc32(repr(key).encode())])
            if by_blank:            # whole blanks resampled, each with all its series
                blank = [self.ps['main'][(case, level, i)]['blank'] for i in ids]
                names = sorted(set(blank))
                members = [[k for k, b in enumerate(blank) if b == nm] for nm in names]
                pick = rng.integers(0, len(names), (BOOT, len(names)))
                idx = [np.concatenate([members[j] for j in row]) for row in pick]
            else:
                idx = list(rng.integers(0, len(ids), (BOOT, len(ids))))
            self._rows[key] = (ids, idx)
        return self._rows[key]

    def _arrays(self, code, case, level, by_blank=False):
        ids, idx = self._idx(case, level, by_blank)
        d = self.ps[code]
        rel = np.array([d[(case, level, i)]['rel'] for i in ids])
        hits = np.array([d[(case, level, i)]['hits'] for i in ids], float)
        n = np.array([d[(case, level, i)]['n'] for i in ids], float)
        med = np.array([np.median(rel[k]) for k in idx]) if np.all(np.isfinite(rel)) and len(rel) else None
        cov = np.array([hits[k].sum() / n[k].sum() for k in idx])
        point = (float(np.median(rel)) if med is not None else float('nan'), float(hits.sum() / n.sum()))
        return point, med, cov

    def cell(self, code, case, level):
        """dict(med, med_lo, med_hi, cov, cov_lo, cov_hi) of one code's cell."""
        (m, c), med, cov = self._arrays(code, case, level)
        out = dict(med=m, cov=c, cov_lo=float(np.percentile(cov, CI[0])), cov_hi=float(np.percentile(cov, CI[1])))
        out.update(med_lo=float(np.percentile(med, CI[0])) if med is not None else float('nan'),
                   med_hi=float(np.percentile(med, CI[1])) if med is not None else float('nan'))
        return out

    def diff(self, a, b, case, level):
        """``a`` against ``b`` on one row: their points, the difference of their |median errors| (negative: ``a``
        nearer the truth), of their median errors, and of their coverage, each with its interval; for the real
        blanks also resampled by blank."""
        out = dict(code_a=a, code_b=b, case=case, level=level, series=len(self.ids(case, level)))
        for tag, bb in (('', False), ('blank_', True)):
            if bb and case != 'real_blank':
                continue
            (ma, ca), meda, cova = self._arrays(a, case, level, bb)
            (mb, cb), medb, covb = self._arrays(b, case, level, bb)
            if not bb:
                out.update(med_a=ma, med_b=mb, cov_a=ca, cov_b=cb,
                           d_abs=abs(ma) - abs(mb), d_med=ma - mb, d_cov=ca - cb)
            for name, x in (('d_abs', None if meda is None or medb is None else np.abs(meda) - np.abs(medb)),
                            ('d_med', None if meda is None or medb is None else meda - medb),
                            ('d_cov', cova - covb)):
                out['%s%s_lo' % (tag, name)] = float(np.percentile(x, CI[0])) if x is not None else float('nan')
                out['%s%s_hi' % (tag, name)] = float(np.percentile(x, CI[1])) if x is not None else float('nan')
        return out


LINE_ROWS = [(name, float(n)) for name, _, _ in rw.CASES for n in rw.COUNTS]
BLANK_LEVELS = (0.0, 0.1, 0.3, 1.0, 3.0)
PAIRS = (('main_run', 'main'), ('rule_run', 'main_run'), ('rule_run', 'rule'), ('rule', 'main'),
         ('rule_run', 'main'), ('rule_run_wide', 'rule_run'))


def bootstrap_table(boot):
    """[comparison rows] of ``PAIRS`` on every row with a line, the real blanks' coverage of 'rule_run' against each
    other code at every level, and (with the run 'rule_n1174') the held rule at the run's median noise set against
    its run with the width from the run and at 0.12 keV, where the detector is as the model."""
    codes = set(boot.ps)
    out = []
    for case, level in LINE_ROWS + [('real_blank', lv) for lv in BLANK_LEVELS if lv > 0]:
        for a, b in PAIRS:
            if a in codes and b in codes:
                out.append(boot.diff(a, b, case, level))
    for b in ('main', 'main_run', 'rule'):
        if b in codes:
            out.append(boot.diff('rule_run', b, 'real_blank', 0.0))
    if 'rule_n1174' in codes:
        for n in rw.COUNTS:
            for b in ('rule_run', 'rule'):
                out.append(boot.diff('rule_n1174', b, 'model', float(n)))
    return out


def find(table, a, b, case, level):
    for r in table:
        if (r['code_a'], r['code_b'], r['case'], r['level']) == (a, b, case, float(level)):
            return r
    return None


TIE = 1e-4      # a difference of median errors or coverage under 0.01 points is no difference (resamples that tie)


def sure(r, key='d_abs', prefix=''):
    """+1 where the interval of ``key`` lies above 0 (beyond ``TIE``), -1 below, 0 where it holds 0: the noise
    can't tell. ``prefix`` 'blank_': the real blanks resampled by blank."""
    lo, hi = r[prefix + key + '_lo'], r[prefix + key + '_hi']
    return 1 if lo > TIE else -1 if hi < -TIE else 0


# ---- S3, S7, S9: option 3's cost, the time, the real blanks' two truths ----------------------------------------

def widen_ratios(loaded):
    """{(case, level): (median σ ratio over the widened series' spectra, median over the row's spectra, widened
    series)}: option 3's σ, √(area_err² + widened width_err²), over the rule's own, √(area_err² + width_err²)."""
    if 'rule_run' not in loaded:
        return {}
    f = rw._f
    rs, rp = loaded['rule_run']
    _, wide, _ = rw.widened(loaded['rule_run'])
    by = {}
    for a, w in zip(rp, wide):
        old = math.hypot(f(a['area_err']), f(a['width_err']))
        new = math.hypot(f(w['area_err']), f(w['width_err']))
        by.setdefault((a['case'], float(a['counts'])), []).append((new / old, new > old * (1 + 1e-12), a['rep']))
    out = {}
    for key, v in by.items():
        ratio = np.array([x for x, _, _ in v])
        grown = [x for x, g, _ in v if g]
        out[key] = (float(np.median(grown)) if grown else float('nan'), float(np.median(ratio)),
                    len({rep for _, g, rep in v if g}))
    return out


def time_numbers(boot):
    """numbers.csv's mean seconds per series by code, over the synthetic rows and over the real blanks (S7)."""
    out = {}
    for code, d in boot.ps.items():
        if code == 'rule_run_wide':
            continue
        for grp, test in (('synthetic', lambda k: k[0] != 'real_blank'), ('real_blank', lambda k: k[0] == 'real_blank'),
                          ('all', lambda k: True)):
            v = [x['seconds'] for k, x in d.items() if test(k)]
            if v:
                out[(code, grp)] = _num('seconds_%s_%s' % (code, grp), float(np.mean(v)),
                                        's, mean per series, one process')
    for grp in ('synthetic', 'real_blank', 'all'):
        if ('main', grp) in out and ('main_run', grp) in out:
            _num('seconds_main_run_minus_main_%s' % grp, out[('main_run', grp)] - out[('main', grp)], 's')
            _num('seconds_main_run_over_main_%s' % grp, out[('main_run', grp)] / out[('main', grp)])
    return out


def truth_numbers(boot):
    """numbers.csv's ratio of the real blanks' two truths (S9): where 'rule_run' fell back and 'main' read the
    sum's line, each series' truth in the rule's run (at the drawn line's own width) over main's (the sum's free
    width); and 'rule_run' scored against main's truth on every series of the level."""
    if 'rule_run' not in boot.ps or 'main' not in boot.ps:
        return {}
    out = {}
    for lv in BLANK_LEVELS[1:]:
        ids = boot.ids('real_blank', lv)
        rr, mm = boot.ps['rule_run'], boot.ps['main']
        both = [(rr[('real_blank', lv, i)], mm[('real_blank', lv, i)]) for i in ids]
        ratio = np.array([a['truth'] / b['truth'] for a, b in both if a['fell'] and not b['fell']])
        rescored = np.array([(1 + a['rel']) * a['truth'] / b['truth'] - 1 for a, b in both])
        n = _num('truth_ratio_n_%g' % lv, len(ratio), 'series of %d: the rule falls back, main does not' % len(ids))
        if n:
            _num('truth_ratio_median_%g' % lv, float(np.median(ratio)), 'rule_run truth / main truth')
            _num('truth_ratio_min_%g' % lv, float(ratio.min()))
            _num('truth_ratio_max_%g' % lv, float(ratio.max()))
        out[lv] = (len(ratio), float(np.median(ratio)) if len(ratio) else float('nan'),
                   float(ratio.min()) if len(ratio) else float('nan'), float(ratio.max()) if len(ratio) else
                   float('nan'), _num('rule_run_median_error_main_truth_%g' % lv, float(np.median(rescored)),
                                      'the rule with the run\'s width scored against main\'s truth'))
    return out


# ---- fig2: the options again ------------------------------------------------------------------------------------

def rows_of(table):
    keys = []
    for name, _, wide in rw.CASES:
        for n in rw.COUNTS:
            keys.append((name, n))
    for name, _, wide in rw.CASES:
        if wide == 1.0:
            keys.append((name, 0))
    keys += [('real_blank', r) for r in BLANK_LEVELS]
    return keys


def row_label(key):
    name, n = key
    if name == 'real_blank':
        return 'real blank, no line added' if n == 0 else 'real blank, a line of %g x its counts' % n
    if n == 0:
        return 'no line; %s' % ('detector as the model' if name == 'model' else 'detector 1.4x the model')
    return '%s, %d counts' % (rw.CASE_LABELS[name], n)


def _revision(runs, code):
    """The fitcore revision ``code``'s run used (its run.txt), shortened; '?' without it."""
    try:
        with open(os.path.join(runs[code], 'run.txt'), encoding='utf-8') as fh:
            for line in fh:
                if line.startswith('fitcore '):
                    rev = line.split(None, 1)[1].strip()
                    return rev[:7] if len(rev) >= 7 and all(c in '0123456789abcdef' for c in rev) else rev
    except (KeyError, OSError):
        pass
    return '?'


def _iv(lo, hi, scale=100.0, fmt='%+.1f'):
    return '%s to %s' % (_signed(scale * lo, fmt), _signed(scale * hi, fmt))


def _signed(v, fmt='%+.1f'):
    """``fmt % v``, with a value that rounds to zero written 0 (not -0.0 or +0.0)."""
    s = fmt % v
    return s.lstrip('+-') if float(s) == 0 else s


def fig2(runs, narrative):
    loaded = load(runs)
    boot = Boot(loaded)
    t = rw.options_table(runs)
    wr = widen_ratios(loaded)
    for r in t:
        if r['code'] == 'rule_run_wide':
            g = wr.get((r['case'], float(r['counts'])))
            r['sigma_ratio_widened'] = g[0] if g else float('nan')
            r['sigma_ratio_all'] = g[1] if g else float('nan')
    rw._write(os.path.join(rw.STUDY, 'options.csv'), t)
    table = bootstrap_table(boot)
    rw._write(os.path.join(rw.STUDY, 'bootstrap.csv'), table)
    cell = {(r['case'], r['counts'], r['code']): r for r in t}
    keys = rows_of(t)
    codes = [c for c, _ in rw.CODES]
    fig = plt.figure(figsize=(17, 17.6))
    fig.text(0.01, 0.99, 'The sum-fit options again, with the detector\'s width from the run (#459; '
             'the held rule of #441, #446)', fontsize=13, weight='bold', va='top')
    fig.text(0.01, 0.968, 'Fit lines fits the sum of a series for the line\'s width and reads each spectrum with it; '
             'where the sum\'s line is not trusted it reads them at the detector\'s width (the fallback).\nThe held '
             'rule trusts the sum\'s line only where it beats a line at the detector\'s width by a chi2 of 25. '
             'Every spectrum here holds its beam\'s elastic and Compton peaks,\nso the width can be measured '
             'from the run. The codes: main and the held rule, each with the noise at 0.12 keV (as the reader does '
             'today unless the user sets it) or measured from the run;\nand the held rule with the run\'s width and '
             'its error widened (the held study\'s option 3): where the rule falls back by its chi2 test alone and the '
             'sum\'s line is wider than the detector\'s, each\nspectrum\'s error gets the distance between the two '
             'readings (at the detector\'s width, and with the sum\'s line, both in the rule\'s run) in quadrature.',
             fontsize=9.5, va='top', linespacing=1.35)
    axes = [fig.add_axes([0.25, 0.335, 0.42, 0.52]), fig.add_axes([0.695, 0.335, 0.295, 0.52])]
    fig.text(0.25 + 0.21, 0.895, 'A. Median error of a series\' mean reading (0 % is right), its 95 % interval',
             fontsize=10, ha='center')
    fig.text(0.695 + 0.1475, 0.895, 'B. Coverage (0.68 is honest), its 95 % interval', fontsize=10, ha='center')
    for ax, col in ((axes[0], 'median_error'), (axes[1], 'coverage')):
        for i, key in enumerate(keys):
            for j, code in enumerate(codes):
                v = cell.get((key[0], key[1], code))
                if v is None:
                    continue
                val = v[col]
                c = boot.cell(code, key[0], float(key[1]))
                if col == 'median_error':
                    if np.isfinite(val):
                        bad = min(1.0, abs(val) / 0.3)
                        face = (1, 1 - 0.55 * bad, 1 - 0.55 * bad)
                        txt = '%+.1f %%\n%s' % (100 * val, _iv(c['med_lo'], c['med_hi']))
                        _num('median_error_lo_%s_%g_%s' % (key[0], key[1], code), c['med_lo'])
                        _num('median_error_hi_%s_%g_%s' % (key[0], key[1], code), c['med_hi'])
                    else:
                        face, txt = '#f2f2f2', 'no truth'
                    if code == 'rule_run_wide':
                        txt += '\n%d/%d widened' % (v['by_chi2_wider'], v['series'])
                        _num('widened_%s_%g' % key, v['by_chi2_wider'], 'of %d series' % v['series'])
                    else:
                        txt += '\n%d/%d from the line' % (v['from_line'], v['series'])
                    fs = 7.3
                else:
                    face = UNDER if val < 0.63 else (OVER if val > 0.73 else RIGHT)
                    txt, fs = '%.2f\n%.2f-%.2f' % (val, c['cov_lo'], c['cov_hi']), 8
                    _num('coverage_lo_%s_%g_%s' % (key[0], key[1], code), c['cov_lo'])
                    _num('coverage_hi_%s_%g_%s' % (key[0], key[1], code), c['cov_hi'])
                ax.add_patch(plt.Rectangle((j - 0.47, i - 0.45), 0.94, 0.9, color=face, lw=0))
                ax.text(j, i, txt, ha='center', va='center', fontsize=fs, linespacing=1.2)
                _num('%s_%s_%g_%s' % (col, key[0], key[1], code), val)
        ax.set_xlim(-0.5, len(codes) - 0.5)
        ax.set_ylim(len(keys) - 0.5, -0.5)
        ax.set_xticks(range(len(codes)))
        ax.set_xticklabels([lab for _, lab in rw.CODES], fontsize=8.5 if ax is axes[0] else 7)
        ax.xaxis.tick_top()
        ax.set_yticks(range(len(keys)))
        ax.set_yticklabels([row_label(k) for k in keys] if ax is axes[0] else [''] * len(keys), fontsize=8.1)
        for y in (2.5, 5.5, 8.5, 10.5):
            ax.axhline(y, color='#999999', lw=0.8)
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=RIGHT, label='B, green: within 0.05 of 0.68, about right'),
                        Patch(color=UNDER, label='B, pink: the error is too small (understated)'),
                        Patch(color=OVER, label='B, yellow: the error is too large (overstated)')],
               loc='upper left', bbox_to_anchor=(0.695, 0.328), ncol=1, fontsize=8, frameon=False)
    fig.text(0.01, 0.305, 'READ IT LIKE THIS', fontsize=10, weight='bold', va='top')
    fig.text(0.01, 0.289, narrative(cell, table, boot), fontsize=8.6, va='top', linespacing=1.35)
    fig.text(0.01, 0.128, 'HOW EACH NUMBER IS MADE: fitstudies/run_width.py run, once per code (main: fitcore %s; the '
             'held rule: %s, cd87a6d on it), Fit lines on series of 10 spectra (synthetic.mca: a 10 keV beam '
             % (_revision(runs, 'main'), _revision(runs, 'rule')) +
             'at 90 deg, 2e4 elastic photons a\nspectrum, Compton/Rayleigh 2, tail 0.03, shelf 0.005; the old study\'s '
             'curved background, 200 counts a 0.01 keV channel at the line; a Gaussian line at 8.05 keV). The box is '
             '+-2 default widths, quadratic background,\nPoisson weights, escape stripped, XeRay left out. Median '
             'error: of each series\' mean reading over the truth (the line\'s counts), less 1. Coverage: share of '
             'the row\'s spectra with |reading - truth| <\nsqrt(error^2 + width_err^2). "n/N from the line": series '
             'read with the sum\'s own line. Rows: 200 series (no line: 120). Real blanks: the held rule\'s study\'s '
             'design and spectra (the ten clean public blanks,\ntheir beams at 10, 9.2 and 6.1 keV, box backgrounds '
             'of 1000 and 3000 counts, 3 series each: 144 a row; Fit lines as there, a Gaussian, escape stripped, the '
             'noise not set); truth: the line\'s photons\nx the same kind of fit on a noiseless twin (the sum\'s '
             'free width, or for a series that falls back fixed at the drawn line\'s own width: the blank\'s noise '
             'and Fano), so a reading at the true width reads 0.\nIntervals: 2.5 to 97.5 %% of %d resamples of the '
             'row\'s series, the same series for every code (bootstrap.csv holds every comparison drawn).'
             % BOOT, fontsize=7.8, va='top', linespacing=1.3)
    tn = time_numbers(boot)
    fig.text(0.01, 0.022, 'NOT SHOWN: time (one process, this machine shared with another job: the width from the run '
             'takes main from %.2f to %.2f s a series over every row, from %.2f to %.2f s on the real blanks; '
             'numbers.csv); other line\nenergies in the synthetic rows; lines wider than 1.4x or between 1.0x and '
             '1.4x; the held rule at the run\'s median noise set (bootstrap.csv, rule_n1174).'
             % (tn[('main', 'all')], tn[('main_run', 'all')], tn[('main', 'real_blank')],
                tn[('main_run', 'real_blank')]), fontsize=7.8, va='bottom', color='#7a0000')
    rw.check_layout(fig, 'fig2_options.png')
    fig.savefig(os.path.join(rw.STUDY, 'fig2_options.png'), dpi=130)
    plt.close(fig)
    truth_numbers(boot)
    return cell, table, boot


def _pct(cell, case, level, code):
    v = cell.get((case, level, code))
    return '%+.1f %%' % (100 * v['median_error']) if v and np.isfinite(v['median_error']) else 'n/a'


def _cov(cell, case, level, code):
    v = cell.get((case, level, code))
    return '%.2f' % v['coverage'] if v else 'n/a'


SHORT = {'model': 'the detector as the model', 'detector_wide': 'the wide detector', 'line_wide': 'the wide line',
         'real_blank': 'real blanks'}


def _at(case, lv):
    return '%s at %s' % (SHORT[case], '%g counts' % lv if case != 'real_blank' else '%g x' % lv)


def _d(r, key='d_abs', pts=True):
    """'Δ +1.2 points (95 %: +0.4 to +2.0)' of a comparison row."""
    s = 100.0 if pts else 1.0
    f = '%+.1f' if pts else '%+.3f'
    return '%s (%s)' % (_signed(s * r[key], f), _iv(r[key + '_lo'], r[key + '_hi'], s, f))


def cells_by_noise(table, a, b):
    """([rows where ``a`` reads nearer the truth than ``b``, beyond the noise], [farther], [within it])."""
    out = ([], [], [])
    for r in table:
        if (r['code_a'], r['code_b']) == (a, b) and np.isfinite(r['d_abs_lo']):
            out[{-1: 0, 1: 1, 0: 2}[sure(r)]].append(r)
    return out


def narrative(cell, table, boot):
    """fig2's READ IT block: every number from the table, every comparison from the bootstrap (bootstrap.csv)."""
    weak, blank_weak = (600.0, 1500.0), (0.1, 0.3)
    nz = _num('narrative_model_noise_rule_run', cell[('model', weak[0], 'rule_run')]['noise'],
              'keV, median noise the rule\'s run used, detector as the model, 600 counts (true 0.12)')
    narrow = _num('narrative_model_width_at_line_rel', fluo.detector_fwhm(rw.LINE, nz) /
                  fluo.detector_fwhm(rw.LINE, 0.12) - 1, 'the detector width at the line from that noise over the true')
    better, worse, same = cells_by_noise(table, 'main_run', 'main')
    _num('narrative_main_run_better_cells', len(better), 'line rows where main reads nearer the truth with the run\'s '
         'width, beyond the noise')
    _num('narrative_main_run_worse_cells', len(worse), 'line rows where main reads farther from the truth with the '
         'run\'s width, beyond the noise')
    wide_n = sum(cell[('line_wide', n, 'rule_run_wide')]['by_chi2_wider'] for n in weak)
    wide_s = sum(cell[('line_wide', n, 'rule_run_wide')]['series'] for n in weak)

    def rr_mr(case, lv):
        return find(table, 'rule_run', 'main_run', case, lv)

    three = (600.0, 1500.0, 6000.0)
    dw = [rr_mr('detector_wide', n) for n in three]
    rb = [rr_mr('real_blank', lv) for lv in (0.1, 0.3, 1.0, 3.0)]
    md = [find(table, 'rule_run', 'rule', 'model', n) for n in three]
    s8 = [find(table, 'rule_n1174', 'rule', 'model', n) for n in three]
    s8r = [find(table, 'rule_n1174', 'rule_run', 'model', n) for n in three]
    word = {-1: 'nearer', 1: 'farther', 0: 'within the noise'}
    cword = {-1: 'lower', 1: 'higher', 0: 'within the noise'}

    def dv(r, key='d_abs', pts=True, words=None):
        return '%s %s' % (_d(r, key, pts), (words or word)[sure(r, key)])

    lines = [
        '- Numbers: "d", a difference in points between two codes on the same series, with its 95 % interval; for '
        'readings the difference of |median error| (negative: the first code nearer the truth).',
        '- A detector wider than the model: the held rule at 0.12 keV reads %s / %s (coverage %s / %s); with the '
        'run\'s width, against main with it, d at 600 / 1500 / 6000 counts:'
        % (_pct(cell, 'detector_wide', 600, 'rule'), _pct(cell, 'detector_wide', 1500, 'rule'),
           _cov(cell, 'detector_wide', 600, 'rule'), _cov(cell, 'detector_wide', 1500, 'rule')),
        '   %s.' % '; '.join(dv(r) for r in dw),
        '- Real blanks, the held rule with the run\'s width against main with it, d at 0.1 / 0.3 / 1 / 3 x: %s.'
        % '; '.join(dv(r) for r in rb),
        '   Their coverage, the same two, d at 0 / 0.1 / 0.3 / 1 / 3 x: %s.'
        % '; '.join(dv(find(table, 'rule_run', 'main_run', 'real_blank', lv), 'd_cov', False, cword)
                    for lv in BLANK_LEVELS),
        '- The detector as the model: the rule with the run\'s width less the rule at 0.12 keV, median error d at '
        '600 / 1500 / 6000 counts: %s.' % '; '.join(_d(r, 'd_med') for r in md),
        '   The run measures the noise at %.4f keV (median; true 0.12), so its width at the line is %.1f %% %s.%s'
        % (nz, 100 * abs(narrow), 'narrow' if narrow < 0 else 'wide',
           (' The rule with the noise set at 0.1174 keV, less at 0.12 keV: %s;' % '; '.join(_d(r, 'd_med') for r in s8))
           if all(s8) else ''),
        ('   less the rule with the run\'s width: %s. The narrow width is the cause.'
         % '; '.join(_d(r, 'd_med') for r in s8r)) if all(s8r) else '   (the rule at the run\'s median noise not run)',
        '- A line alone 1.4x wider than the detector: the held rule from the run %s, main from the run %s (d %s; %s).'
        % (' / '.join(_pct(cell, 'line_wide', n, 'rule_run') for n in weak),
           ' / '.join(_pct(cell, 'line_wide', n, 'main_run') for n in weak),
           _d(rr_mr('line_wide', 600.0)), _d(rr_mr('line_wide', 1500.0))),
        '- Main with the run\'s width against main at 0.12 keV: nearer the truth in %s; farther in %s; the other %d '
        'line rows within the noise.' % (
            '; '.join('%s (d %s)' % (_at(r['case'], r['level']), _d(r)) for r in better) or 'no row',
            '; '.join('%s (d %s)' % (_at(r['case'], r['level']), _d(r)) for r in worse) or 'no row', len(same)),
        '- Option 3 moves no reading; it widened %d of %d wide-line series. Coverage it adds to the rule with the '
        'run\'s width: the wide line %s; the model %s; the wide detector %s.'
        % (wide_n, wide_s, ' / '.join('%+.2f' % find(table, 'rule_run_wide', 'rule_run', 'line_wide', n)['d_cov']
                                      for n in weak),
           ' / '.join('%+.2f' % find(table, 'rule_run_wide', 'rule_run', 'model', n)['d_cov'] for n in three),
           ' / '.join('%+.2f' % find(table, 'rule_run_wide', 'rule_run', 'detector_wide', n)['d_cov'] for n in three)),
        '   Its test fires by chance: under the rule at the true width (0.12 keV) the sum\'s line is wider than the '
        'detector\'s in %s of the chi2 fallbacks where the detector is as the model; with the run\'s width in %s.'
        % (' / '.join('%d/%d' % (cell[('model', n, 'rule')]['by_chi2_wider'], cell[('model', n, 'rule')]['by_chi2'])
                      for n in three),
           ' / '.join('%d/%d' % (cell[('model', n, 'rule_run')]['by_chi2_wider'],
                                 cell[('model', n, 'rule_run')]['by_chi2']) for n in three)),
    ]
    return '\n'.join(lines)


CHOICES = (('main', 'today', 'no rule, width assumed (0.12 keV)', '#9e9e9e'),
           ('main_run', 'choice 3', 'no rule, width from the run', '#3b7dd8'),
           ('rule_run', 'choice 2', 'the rule, width from the run', '#e08a1e'),
           ('rule_run_wide', 'choice 1', 'as 2, and the error widened', '#b5462f'))
SITUATIONS = (('model', (600.0, 1500.0), '600 / 1500 photons',
               'The detector is as the reader assumes'),
              ('detector_wide', (600.0, 1500.0), '600 / 1500 photons',
               'The detector is 1.4x wider than assumed'),
              ('line_wide', (600.0, 1500.0), '600 / 1500 photons',
               'The line is 1.4x wider than the detector\n(a blend: two lines seen as one)'),
              ('real_blank', (0.1, 0.3), '0.1 / 0.3 x the blank\'s counts',
               'Real public blanks with a weak line added'))


def fig3(cell, table, boot):
    """The owner's choice, plainly: for weak lines, each choice's error of the number and its coverage, in four
    situations. The same cells as fig2 (options.csv, bootstrap.csv), fewer of them."""
    fig = plt.figure(figsize=(16, 11.4))
    fig.text(0.01, 0.985, 'Which sum-fit rule should Fit lines use? What each choice does to a weak line\'s number '
             '(#459)', fontsize=14, weight='bold', va='top')
    fig.text(0.01, 0.952, 'Top row: how far the number is from the truth (0 is right; bars are the median over 200 '
             'series, 144 for the real blanks, whiskers the 95 % interval). Bottom row: how often the error bar '
             'covers the truth\n(0.68 is honest; below, the error bar is too small; above, too large). Each choice has '
             'two bars: the weaker line on the left, the stronger on the right.',
             fontsize=10, va='top', linespacing=1.4)
    x0 = 0.01
    for _, lab, what, colour in CHOICES:
        t = fig.text(x0, 0.885, '%s: %s' % (lab, what), fontsize=10.5, weight='bold', color=colour, va='top')
        fig.canvas.draw()
        x0 += t.get_window_extent(fig.canvas.get_renderer()).width / fig.bbox.width + 0.025
    gs = fig.add_gridspec(2, 4, left=0.055, right=0.99, top=0.82, bottom=0.315, hspace=0.42, wspace=0.18,
                          height_ratios=(1.25, 1))
    for k, (case, levels, lv_words, title) in enumerate(SITUATIONS):
        ax, bx = fig.add_subplot(gs[0, k]), fig.add_subplot(gs[1, k])
        for j, (code, _, _, colour) in enumerate(CHOICES):
            for q, lv in enumerate(levels):
                v = cell.get((case, lv, code))
                if v is None:
                    continue
                c = boot.cell(code, case, lv)
                xpos = j + (q - 0.5) * 0.36
                face = colour if q else matplotlib.colors.to_hex(
                    0.55 * np.array(matplotlib.colors.to_rgb(colour)) + 0.45)
                m = 100 * v['median_error']
                ax.bar(xpos, m, 0.34, color=face, lw=0)
                ax.errorbar(xpos, m, yerr=[[m - 100 * c['med_lo']], [100 * c['med_hi'] - m]], color='#333333',
                            lw=0.9, capsize=2)
                bx.bar(xpos, v['coverage'], 0.34, color=face, lw=0)
                bx.errorbar(xpos, v['coverage'], yerr=[[v['coverage'] - c['cov_lo']], [c['cov_hi'] - v['coverage']]],
                            color='#333333', lw=0.9, capsize=2)
                _num('fig3_median_error_%s_%g_%s' % (case, lv, code), v['median_error'])
                _num('fig3_coverage_%s_%g_%s' % (case, lv, code), v['coverage'])
        ax.axhline(0, color='black', lw=0.8)
        ax.set_ylim(-55, 45)
        ax.set_title(title, fontsize=10.5, loc='left')
        ax.text(0.01, 0.02, lv_words, transform=ax.transAxes, fontsize=8.5, color='#555555')
        bx.axhline(0.68, color='#2e7d32', lw=1.2, ls='--')
        bx.set_ylim(0, 1)
        for a in (ax, bx):
            a.set_xticks(range(len(CHOICES)))
            a.set_xticklabels([lab for _, lab, _, _ in CHOICES], fontsize=8.5)
            a.set_xlim(-0.6, len(CHOICES) - 0.4)
            for sp in ('top', 'right'):
                a.spines[sp].set_visible(False)
        if k == 0:
            ax.set_ylabel('error of the number (%)', fontsize=9.5)
            bx.set_ylabel('coverage (0.68 is honest)', fontsize=9.5)
            bx.text(-0.45, 0.70, '0.68', color='#2e7d32', fontsize=8.5, va='bottom')
    ce = lambda case, lv, code: 100 * cell[(case, lv, code)]['median_error']
    gain = -100 * find(table, 'rule_run', 'main_run', 'real_blank', 0.3)['d_abs']
    loss = 100 * np.mean([find(table, 'rule_run', 'main_run', 'line_wide', lv)['d_abs'] for lv in (600.0, 1500.0)])
    _num('fig3_gain_real_blank_0.3', gain, 'points')
    _num('fig3_loss_line_wide', loss, 'points (mean of 600 and 1500)')
    cv = lambda case, lv, code: cell[(case, lv, code)]['coverage']
    words = [
        'WHAT CHANGES IN YOUR NUMBERS (weak lines; strong lines read the same under every choice, within 1.3 %)',
        '- Choice 3 (no rule, width from the run; this can land now): on a detector wider than assumed, the weakest '
        'line goes from %+.0f %% to %+.0f %%. Elsewhere within the noise of today. Each fit takes 0.3-0.9 s longer.'
        % (ce('detector_wide', 600.0, 'main'), ce('detector_wide', 600.0, 'main_run')),
        '- Choice 2 (add the rule): real blanks\' weak lines at 0.3x read %+.0f %% instead of %+.0f %%, and their '
        'error bars cover more often (%.2f against %.2f). But a blend reads %+.0f %% instead of %+.0f %%, with error '
        'bars that almost never cover it (%.2f). Strong lines\' error bars become too large (%.2f at 6000 photons, '
        'against %.2f today).' % (ce('real_blank', 0.3, 'rule_run'), ce('real_blank', 0.3, 'main_run'),
                                  cv('real_blank', 0.3, 'rule_run'), cv('real_blank', 0.3, 'main_run'),
                                  ce('line_wide', 600.0, 'rule_run'), ce('line_wide', 600.0, 'main_run'),
                                  cv('line_wide', 600.0, 'rule_run'), cv('model', 6000.0, 'rule_run'),
                                  cv('model', 6000.0, 'main')),
        '- Choice 1 (add the wider error too): the same numbers as choice 2. Only the error bars grow, where the sum\'s '
        'line looks wider than the detector: a blend\'s coverage rises to %.2f, still too small, and strong lines\' '
        'error bars grow further (%.2f at 6000 photons).' % (cv('line_wide', 600.0, 'rule_run_wide'),
                                                            cv('model', 6000.0, 'rule_run_wide')),
        '- Which is better depends on how often a weak line is a blend. Arithmetic, not a measurement: choice 2 gains '
        '%.0f points on the real blanks at 0.3x and loses %.0f on a blend, so choice 3 is better if more than about one '
        'weak line in %.0f is a blend.' % (gain, loss, (gain + loss) / gain),
        '- Under every choice the real blanks\' weak lines have error bars that are too small (coverage %.2f to %.2f): '
        'that is a separate problem, which none of the three fixes.' % (
            min(cv('real_blank', lv, c) for lv in (0.1, 0.3) for c, _, _, _ in CHOICES),
            max(cv('real_blank', lv, c) for lv in (0.1, 0.3) for c, _, _, _ in CHOICES)),
        'HOW: synthetic Cu Ka at 8.05 keV on a 10 keV beam\'s scatter (200 series of 10 spectra a bar), and the ten '
        'clean public blanks with a line added (144 series). The same runs as fig2 (options.csv, bootstrap.csv).',
        'NOT SHOWN: the grid of starts (#441) that choice 3 would keep (it makes the number the same on every '
        'computer, not nearer the truth); strong lines; time.']
    import textwrap
    text = '\n'.join(textwrap.fill(w, 175, subsequent_indent='   ') for w in words)
    fig.text(0.01, 0.235, text, fontsize=9.6, va='top', linespacing=1.5)
    rw.check_layout(fig, 'fig3_choice.png')
    fig.savefig(os.path.join(rw.STUDY, 'fig3_choice.png'), dpi=120)
    plt.close(fig)


def make(runs, narrative_of=None):
    del NUMBERS[:]
    fig1()
    lines_numbers()
    cell, table, boot = fig2(runs, narrative_of or narrative)
    fig3(cell, table, boot)
    rw._write(os.path.join(rw.STUDY, 'numbers.csv'), NUMBERS)
    print('wrote fig1_measurement.png, fig2_options.png, fig3_choice.png, options.csv, bootstrap.csv, numbers.csv '
          'in %s' % rw.STUDY)
