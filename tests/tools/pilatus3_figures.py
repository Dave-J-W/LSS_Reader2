"""The PILATUS3 200K study's figures and numbers (docs/studies/pilatus3_detector, #393), from public files only.

    python tests/tools/pilatus3_figures.py [--out docs/studies/pilatus3_detector]

Everything is drawn from DECTRIS's calibration files in ``lss_core/data/pilatus`` (public, owner 2026-12-02)
through ``lss_core.pilatus3``; nothing from 2026 frames.

``A_linearity.png``: at our settings (10 keV, threshold 4.5 keV, autogain Vrf -0.121):
  A. observed against incoming rate per pixel, log-log, with the identity: a 17 % loss is 0.08 decade;
  B. the loss 1 - observed / incoming, with the bands of the reader's saturation cue;
  C. what is left after camserver's correction, modelled as 15 % of the loss (``pilatus3.K_RATE``), against
     the 0.5 % goal: the soft maximum.
``B_autogain.png``: the dead time (low-rate slope of the table) against threshold under autogain (Vrf -0.069,
  -0.085, -0.093, -0.121 at 3.62, 3.90, 4.02, 4.50 keV, T/E 0.50, 0.50, 0.50, 0.45: beams of 7.246, 7.796, 8.048
  and 10 keV), and the loss at 1e5 cps.
``C_low_count_flat_field.png``: for pixels with FF 0.985-1.013 at a mean count with Poisson counts, the error
  of the expected value as camserver stores it, round(q c), and after the reader's inversion FF round(stored / q)
  (#390): A. RMS over the pixels, B. the mean (bias).
``D_mask_tiers.png``: the tiers of #391 on the 200K's module (presented orientation).
``numbers.json``: the numbers the summary quotes.

Reads only. Run from the repository root.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, 'tests')) if p not in sys.path]

from lss_core import pilatus3                                # noqa: E402

OUT = os.path.join('docs', 'studies', 'pilatus3_detector')
VRF, TE = -0.121, 0.45                                       # 4.5 keV of 10 keV, autogain
# threshold (keV), T/E (threshold over the flat field's energy: 7.246, 7.796, 8.048, 10 keV), Vrf solved from the
# headers' Count_cutoff (MEASURED, Detectors workspace FINDINGS_camserver_pipeline_2026-12-02.md)
AUTOGAIN = ((3.623, 0.50, -0.069), (3.898, 0.50, -0.085), (4.024, 0.50, -0.093), (4.50, 0.45, -0.121))
ENERGY_KEV = 10.0
RATES = (1e4, 1e5, 4e5, 1e6)
GOAL = 0.005                                                 # 0.5 % left after correction


def loss(rate, vrf=VRF, te=TE):
    r = np.asarray(rate, float)
    return 1.0 - pilatus3.observed(r, vrf, te) / r


def dead_time_ns(vrf, te, rate=1e4):
    """The low-rate dead time, loss / rate at a low ``rate`` (the FINDINGS' definition)."""
    out = float(pilatus3.observed(rate, vrf, te))
    return (1 - out / rate) / rate * 1e9


def soft_maximum(k=pilatus3.K_RATE, goal=GOAL):
    """The incoming rate at which k x loss reaches ``goal``."""
    from scipy.optimize import brentq
    return brentq(lambda r: k * float(loss(r)) - goal, 1e3, 1e6)


def low_count_errors(header, means, n_pixels=5000, seed=0):
    """For pixels with FF 0.985-1.013 (``n_pixels`` drawn at random), the relative error of the expected value
    against the true FF mu, at a mean count mu with Poisson counts (a real intensity, not one fixed count):
    RMS over the pixels and signed mean (bias), as stored, round(q c), and after the inversion
    FF round(stored / q) (#390); and the fraction of counts the inversion puts one count off (where q < 1, two
    raw values merged: camserver's own loss, unbiased)."""
    from scipy.stats import poisson
    ff = pilatus3.flat_field(header)
    f_all = ff[(ff > 0.985) & (ff < 1.013)]
    f = np.random.default_rng(seed).choice(f_all, size=min(n_pixels, f_all.size), replace=False)
    q = pilatus3.quantise(f)[:, None]
    out = dict(n_pixels=int(f_all.size), n_used=int(f.size), stored_rms=[], stored_bias=[], exact_rms=[],
               exact_bias=[], slipped=[])
    for mu in means:
        k = np.arange(max(0, int(mu - 8 * np.sqrt(mu) - 5)), int(mu + 8 * np.sqrt(mu) + 6))
        w = poisson.pmf(k, mu)
        w = w / w.sum()
        stored = np.floor(q * k + 0.5)
        back = np.floor(stored / q + 0.5)
        es = (stored @ w) / (f * mu) - 1                     # E[stored] against FF mu, per pixel
        ee = (back @ w) / mu - 1                             # E[FF round(stored / q)] against FF mu
        out['stored_rms'].append(float(np.sqrt(np.mean(es ** 2))))
        out['stored_bias'].append(float(np.mean(es)))
        out['exact_rms'].append(float(np.sqrt(np.mean(ee ** 2))))
        out['exact_bias'].append(float(np.mean(ee)))
        out['slipped'].append(float(np.mean((back != k) @ w)))
    return out


def header():
    from synthetic import camserver as cs
    return pilatus3.parse_header(cs.header_text(2.0))


def numbers():
    h = header()
    tiers = pilatus3.mask_tiers(h)
    counts = np.logspace(0, 3.3, 40)                             # mean counts per pixel
    lc = low_count_errors(h, counts)
    return dict(
        settings=dict(energy_kev=ENERGY_KEV, threshold_kev=TE * ENERGY_KEV, vrf=VRF, table='ContinuousStandard_v1.1'),
        loss_percent={('%.0e' % r): round(100 * float(loss(r)), 2) for r in RATES},
        left_after_correction_percent={('%.0e' % r): round(100 * pilatus3.K_RATE * float(loss(r)), 3) for r in RATES},
        soft_maximum_cps=round(soft_maximum(), -3),
        k_rate=pilatus3.K_RATE,
        dead_time_ns={'%.2f keV' % e: round(dead_time_ns(v, te), 0) for e, te, v in AUTOGAIN},
        loss_at_1e5_percent={'%.2f keV' % e: round(100 * float(loss(1e5, v, te)), 2) for e, te, v in AUTOGAIN},
        low_count=dict(pixels=lc['n_pixels'], pixels_used=lc['n_used'],
                       stored_rms_percent_at_10_counts=round(100 * float(np.interp(10, counts, lc['stored_rms'])), 3),
                       stored_rms_percent_at_1000_counts=round(100 * float(np.interp(1000, counts, lc['stored_rms'])), 3),
                       exact_rms_percent_largest=round(100 * max(lc['exact_rms']), 4),
                       exact_bias_percent_largest=round(100 * max(abs(b) for b in lc['exact_bias']), 5),
                       slipped_fraction_largest=round(max(lc['slipped']), 4)),
        tiers={str(t): int(np.sum(tiers == t)) for t in (0, 1, 2, 3, 4)},
    ), counts, lc, tiers


def figures(out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    nums, counts, lc, tiers = numbers()
    os.makedirs(out, exist_ok=True)

    r = np.logspace(3, 6.3, 300)
    L = loss(r)
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
    ax[0].loglog(r, pilatus3.observed(r, VRF, TE), label='observed (counter)')
    ax[0].loglog(r, r, 'k:', label='identity')
    ax[0].set(xlabel='incoming rate per pixel (counts/s)', ylabel='observed rate (counts/s)',
              title='A. Log-log hides the loss: 17 % at 1e6 is 0.08 decade')
    ax[0].legend()
    ax[1].semilogx(r, 100 * L, color='C1')
    for top, name, _ in pilatus3.BANDS[:3]:
        ax[1].axvline(top, color='0.6', ls='--', lw=0.8)
        ax[1].text(top, 1, ' ' + name, rotation=90, va='bottom', fontsize=8, color='0.4')
    for x in RATES:
        ax[1].plot(x, 100 * float(loss(x)), 'o', color='C1')
        ax[1].annotate('%.2f %%' % (100 * float(loss(x))), (x, 100 * float(loss(x))), textcoords='offset points',
                       xytext=(-40, 6), fontsize=8)
    ax[1].set(xlabel='incoming rate per pixel (counts/s)', ylabel='loss 1 - observed / incoming (%)',
              title='B. Counts lost before correction (Vrf -0.121, 4.5 keV)')
    ax[2].semilogx(r, 100 * pilatus3.K_RATE * L, color='C2', label='left after correction (15 % of the loss)')
    ax[2].axhline(100 * GOAL, color='k', ls=':', label='0.5 % goal')
    ax[2].axvline(nums['soft_maximum_cps'], color='C3', ls='--',
                  label='soft maximum %.2g counts/s' % nums['soft_maximum_cps'])
    ax[2].set(xlabel='incoming rate per pixel (counts/s)', ylabel='error left (%)  [model]',
              title='C. What the correction leaves (modelled)')
    ax[2].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'A_linearity.png'), dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2))
    e = [x for x, _, _ in AUTOGAIN]
    ax[0].plot(e, [dead_time_ns(v, te) for _, te, v in AUTOGAIN], 'o-')
    ax[0].set(xlabel='threshold (keV), autogain', ylabel='dead time (ns)  [low-rate slope of the tables]',
              title='A. Dead time falls as the threshold rises')
    for x, te, v in AUTOGAIN:
        ax[0].annotate('Vrf %.3f, T/E %.2f' % (v, te), (x, dead_time_ns(v, te)), textcoords='offset points',
                       xytext=(4, 4), fontsize=8)
    ax[1].plot(e, [100 * float(loss(1e5, v, te)) for _, te, v in AUTOGAIN], 's-', color='C1')
    ax[1].set(xlabel='threshold (keV)', ylabel='loss at 1e5 counts/s (%)', title='B. The loss at 1e5 counts/s')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'B_autogain.png'), dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
    ax[0].loglog(counts, 100 * np.array(lc['stored_rms']), color='C3', label='as stored, round(q c)')
    ax[0].loglog(counts, 100 * np.maximum(lc['exact_rms'], 1e-8), color='C0', label='flat field exact (#390)')
    ax[0].set(xlabel='mean counts in the pixel (Poisson)', ylabel='RMS of value / (FF c) - 1 over the pixels (%)',
              ylim=(1e-5, 3), title='A. Error per pixel (%d of %d pixels, FF 0.985-1.013)'
              % (lc['n_used'], lc['n_pixels']))
    ax[0].legend(fontsize=8)
    ax[0].text(0.03, 0.04, 'flat field exact: what is left is one-count slips where q < 1 (at most %.1f %% of\n'
               'counts): two raw values merged by camserver, unbiased, not recoverable; 0 below 20 counts'
               % (100 * max(lc['slipped'])),
               transform=ax[0].transAxes, fontsize=7.5)
    ax[1].semilogx(counts, 100 * np.array(lc['stored_bias']), color='C3', label='as stored')
    ax[1].semilogx(counts, 100 * np.array(lc['exact_bias']), color='C0', label='flat field exact')
    ax[1].axhline(0, color='k', lw=0.6)
    ax[1].set(xlabel='mean counts in the pixel (Poisson)', ylabel='mean of value / (FF c) - 1 (%)',
              title='B. Bias: the flat field missing below 34-171 counts')
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'C_low_count_flat_field.png'), dpi=110)
    plt.close(fig)

    from matplotlib.colors import ListedColormap
    t = np.where(tiers == pilatus3.TIER_NONE, 5, tiers)
    fig, ax = plt.subplots(figsize=(4.2, 8))
    cmap = ListedColormap(['black', 'C3', 'C1', 'C0', 'C2', 'white'])
    ax.imshow(t, cmap=cmap, vmin=-0.5, vmax=5.5, interpolation='nearest', aspect='auto')
    ax.set(xlabel='column (presented)', ylabel='row (presented)',
           title='Mask tiers (#391)\nblack T0, red T1, orange T2,\nblue T3 (warn), green T4 (info)')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'D_mask_tiers.png'), dpi=110)
    plt.close(fig)

    with open(os.path.join(out, 'numbers.json'), 'w', encoding='utf-8') as fh:
        json.dump(nums, fh, indent=1, sort_keys=True)
        fh.write('\n')
    return nums


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args(argv)
    print(json.dumps(figures(a.out), indent=1, sort_keys=True))


if __name__ == '__main__':
    main()
