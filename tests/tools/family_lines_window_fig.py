"""Figure s99b (#739 step 4, the family's lines in the per-element fit; docs/notes/2026-12-18-family-lines-window.md):
one spectrum of a real XFNTR curve fitted two ways by the reader's per-element fit, today's default (the listed window,
the family's lines off) and the window widened past the line's beta group with the family's lines fitted (each group's
height free).

It reads the committed tables a private script wrote (no private file): docs/figures/family_lines/s99b_curves.csv
(energies relative to the line, counts scaled to the spectrum's peak, each fit's model, background, line and family's
lines, and its residuals) and s99b_numbers.csv (the windows' edges relative to the line, the point's chi2/dof, and the
curve's strong points: the default's line area against the wide fit's and the median chi2/dof of each).

    python tests/tools/family_lines_window_fig.py [--out docs/figures/family_lines]
"""
import argparse
import csv
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, 'docs', 'figures', 'family_lines')
NAME = 's99b-window-family-lines.png'


def read(folder=HERE):
    rows = {}
    with open(os.path.join(folder, 's99b_curves.csv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            rows.setdefault(r['fit'], []).append(r)
    curves = {}
    for fit, rs in rows.items():
        cols = [k for k in rs[0] if k != 'fit']
        curves[fit] = {k: np.array([float(r[k]) if r[k] != '' else np.nan for r in rs]) for k in cols}
    with open(os.path.join(folder, 's99b_numbers.csv'), encoding='utf-8') as fh:
        numbers = {r['quantity']: float(r['value']) for r in csv.DictReader(fh)}
    return curves, numbers


def draw(curves, numbers, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.gridspec import GridSpec
    f = plt.figure(figsize=(13, 7.2))
    gs = GridSpec(2, 2, height_ratios=[3, 1.2], hspace=0.07, wspace=0.16, top=0.77, bottom=0.09, left=0.07,
                  right=0.985)
    f.text(0.01, 0.975, 's99b', fontsize=22, fontweight='bold', va='top')
    f.text(0.075, 0.975, "One spectrum of a real XFNTR curve (a private run), fitted two ways by the reader's "
           "per-element fit.\nA second line of the same element (its beta group) sits just above the default window. "
           "Left: today's default.\nRight: the window widened past that group, with the family's lines fitted (each "
           "group's height free). Energies relative to the line;\ncounts scaled to the spectrum's peak.",
           fontsize=10.5, va='top')
    data = curves['data']
    for c, (fit, title) in enumerate((('default', "s99b1  today's default: window %+.2f to %+.3f keV about the line,\n"
                                                  "the family's lines off"),
                                      ('wide', "s99b2  window %+.2f to %+.2f keV, the family's lines fitted\n"
                                               "beside the line"))):
        z = curves[fit]
        lo, hi = numbers['%s_window_low_kev' % fit], numbers['%s_window_high_kev' % fit]
        ax = f.add_subplot(gs[0, c])
        rx = f.add_subplot(gs[1, c], sharex=ax)
        x = z['energy_minus_line_kev']
        ax.axvspan(lo, hi, color='tab:blue', alpha=0.06, label='the fit window')
        ax.plot(data['energy_minus_line_kev'], data['data_scaled'], '.', color='0.65', ms=3.5, label='data')
        ax.plot(x, z['data_scaled'], '.', color='k', ms=3.5, label='data in the fit window')
        ax.plot(x, z['model_scaled'], '-', color='tab:red', lw=1.6, label='the fit')
        ax.plot(x, z['background_scaled'], '--', color='tab:gray', lw=1.1, label='its background')
        if np.any(z['family_scaled'] != 0):
            ax.plot(x, z['background_scaled'] + z['line_scaled'], '-', color='tab:blue', lw=1.0,
                    label='background + the line')
            ax.plot(x, z['background_scaled'] + z['family_scaled'], '-', color='tab:green', lw=1.0,
                    label="background + the family's lines")
        ax.set_title(title % (lo, hi) + '   (chi2/dof %.1f)' % numbers['%s_chi2_dof' % fit], fontsize=10, loc='left')
        ax.set_ylabel('counts, scaled (peak = 1)' if c == 0 else '')
        ax.tick_params(labelbottom=False)
        ax.set_ylim(-0.03, 1.12)
        ax.legend(fontsize=8, loc='upper right')
        rx.axhline(0, color='tab:red', lw=0.8)
        rx.plot(x, z['residual'], '.', color='k', ms=3.5)
        rx.set_ylim(-25, 25)
        rx.set_ylabel('(data - fit) / error' if c == 0 else '')
        rx.set_xlabel('energy - the line, keV')
        rx.set_xlim(float(data['energy_minus_line_kev'][0]), float(data['energy_minus_line_kev'][-1]))
    f.text(0.075, 0.865, "Over the curve's strong points the default's line area is %.1f %% below the right-hand fit's "
           "(chi2/dof median %.0f against %.2f)." % (numbers['default_below_wide_percent'],
                                                    numbers['default_chi2_dof_median'], numbers['wide_chi2_dof_median']),
           fontsize=10.5, va='top', color='tab:red')
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, NAME)
    f.savefig(path, dpi=100)
    plt.close(f)
    print('wrote', path)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--out', default=HERE, help='folder for the figure (default: docs/figures/family_lines)')
    a = ap.parse_args(argv)
    curves, numbers = read()
    draw(curves, numbers, a.out)


if __name__ == '__main__':
    main()
