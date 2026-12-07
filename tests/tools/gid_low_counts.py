"""#448: is a faint GID map cell's error bar honest, and what a sum of faint cells (an integral, a cut) should carry.

A pinhole GID map (lss_core.pinhole, the reader's default patch) holds in each (2θ, β) cell I = ΣN/ΣW with
σ = √ΣN/ΣW (N the raw counts of every pixel of every frame that falls in the cell, W what the reader divides
by: monitor × area × polarisation × response × join factors), and the joins' part. A cell that counted nothing
had σ 0: 16 % of the cells of the public NX school map (scans 11 + 12). How often does I ± σ hold the truth
(aim 68.27 %)?

One cell:
  A  before #448: √ΣN/ΣW
  R  the reader since #448: one count's variance added where the cell's counting variance is below 3.5 counts²
     (pinhole.LOW_COUNTS, the threshold of reflectivity's C111), √(ΣN + 1)/ΣW for 0-3 counts, A from 4
  D  one count added to every cell
A sum of cells along β (blocks of 1-64 rows; an integral over β, a cut; gid.summed_error):
  A  before #448: √(Σ counting² + (Σ join)²)
  P  each cell's σ of R in quadrature (what the map's σ alone would give a sum)
  B  the reader since #448: A, plus one count once where the block's counting variance is below 3.5 counts²
     (gid.block_floor), at the block's largest one-count σ (so that while a sum stays under 3.5 counts, adding
     a cell never shrinks its error)
A sum's σ is compared with its true σ, √Σ (each cell's true counting σ)², from the noiseless patch. Past 3.5
counts a sum can read a smaller σ than one of its cells (an empty cell, barely exposed): those sums, as blocks
of rows and as whole rows along 2θ (the integrals over 2θ), are tallied on their own.
Also (M, J): max(√ΣN, 1) and Jeffreys' √(ΣN + ½), tried on the exact curves and dropped.

The evidence: the exact Poisson coverage of one cell (no files), and synthetic pinhole maps through the reader's
whole patch (tests/synthetic/gid_pinhole.py: two Qz levels of 41 frames, as NX 11 + 12; Poisson frames drawn
``--repeats`` times from the expected counts at two count levels). The truth is the noiseless patch of the
expected counts, so the cells are the reader's own. And on NX 11 + 12: the cells that had σ 0, and what changed.

Writes to ``--out``: cells.csv, blocks.csv, nx.csv, exact.csv (one cell's exact coverage over ranges of the
truth, every rule, on a fine grid), below_a_cell.csv and two slides:
  slide1_a_faint_cell.png     how a cell's σ is made, how often it holds the truth, the counts on NX 11 + 12
  slide2_sums_of_cells.png    integrals and cuts: one count per block, not one per cell

    python tests/tools/gid_low_counts.py [--out DIR] [--repeats N]
"""
import argparse
import csv
import os
import shutil
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [p for p in (ROOT, os.path.join(ROOT, 'tests')) if p not in sys.path]
OUT_DEFAULT = os.path.join(ROOT, 'docs', 'studies', 'gid_low_counts')
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')

CL = 0.6827
LEVELS = (1.0, 4.0)                     # the synthetic set's expected counts times these
CELL_EDGES = (0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 10.0, 30.0, 100.0)
BLOCK_ROWS = (1, 4, 16, 64)
BLOCK_EDGES = (0.0, 0.5, 1.0, 2.0, 3.5, 6.0, 10.0, 30.0, 100.0, 1000.0)
CELL_NAMES = {'A': 'A  before: √ΣN / ΣW', 'R': 'R  the reader now: +1 count below 3.5', 'D': 'D  +1 count always'}
BLOCK_NAMES = {'A': 'A  before: counting parts only', 'P': 'P  each cell\'s σ in quadrature',
               'B': 'B  the reader now: +1 count per faint block'}
COLOURS = {'A': '#4a4a4a', 'R': '#1f4e79', 'D': '#7b3fa0', 'P': '#d9822b', 'B': '#1f4e79'}


def sigma_counts(rule, n):
    """A cell's σ in counts for ``n`` counts under ``rule``: A, R, D as above; M max(√ΣN, 1) and J Jeffreys'
    √(ΣN + ½), the forms tried and dropped."""
    from lss_core.pinhole import LOW_COUNTS
    n = np.asarray(n, float)
    if rule == 'A':
        return np.sqrt(n)
    if rule == 'D':
        return np.sqrt(n + 1.0)
    if rule == 'M':
        return np.maximum(np.sqrt(n), 1.0)
    if rule == 'J':
        return np.sqrt(n + 0.5)
    return np.where(n < LOW_COUNTS, np.sqrt(n + 1.0), np.sqrt(n))


EXACT_RANGES = ((0.005, 0.38), (0.38, 1.0), (0.005, 1.0), (0.5, 1.5), (1.0, 4.0), (1.5, 10.0), (0.5, 10.0),
                (6.0, 30.0))


def exact_ranges(rules=('A', 'R', 'D', 'M', 'J')):
    """Worst, best and mean exact coverage of one cell over ranges of the truth, on a fine grid (4000 points)."""
    lams = np.geomspace(0.005, 30, 4000)
    out = []
    for k in rules:
        cov = exact_coverage(k, lams)
        for lo, hi in EXACT_RANGES:
            m = (lams >= lo) & (lams <= hi)
            out.append((k, lo, hi, cov[m].min(), cov[m].max(), cov[m].mean()))
    return out


def exact_coverage(rule, lams):
    """P(|N − λ| ≤ σ(N)) for N ~ Poisson(λ): how often one cell's I ± σ holds the truth."""
    from scipy import stats
    n = np.arange(0, 400)
    s = sigma_counts(rule, n)
    return np.array([stats.poisson.pmf(n, lam)[np.abs(n - lam) <= s].sum() for lam in lams])


class Tally:
    """Counts and hits (and a ratio's sum) per (key, bin)."""
    def __init__(self, edges):
        self.edges = np.asarray(edges, float)
        self.n, self.hit, self.ratio, self.nratio = {}, {}, {}, {}

    def add(self, key, lam, hit, ratio=None):
        b = np.digitize(lam, self.edges) - 1
        ok = (b >= 0) & (b < len(self.edges) - 1)
        nb = len(self.edges) - 1
        self.n[key] = self.n.get(key, np.zeros(nb)) + np.bincount(b[ok], minlength=nb)
        self.hit[key] = self.hit.get(key, np.zeros(nb)) + np.bincount(b[ok], weights=hit[ok].astype(float), minlength=nb)
        if ratio is not None:
            good = ok & np.isfinite(ratio)
            self.ratio[key] = self.ratio.get(key, np.zeros(nb)) + np.bincount(b[good], weights=ratio[good], minlength=nb)
            self.nratio[key] = self.nratio.get(key, np.zeros(nb)) + np.bincount(b[good], minlength=nb)

    def rows(self):
        for key in sorted(self.n, key=str):
            for i in range(len(self.edges) - 1):
                if self.n[key][i] == 0:
                    continue
                r = self.ratio.get(key)
                mean_ratio = r[i] / self.nratio[key][i] if r is not None and self.nratio[key][i] > 0 else float('nan')
                yield key, self.edges[i], self.edges[i + 1], int(self.n[key][i]), self.hit[key][i] / self.n[key][i], mean_ratio


def _patch(frames, gpar):
    from lss_core import gid as gidmod
    patch, _, _, ji = gidmod.pinhole_patch(frames, gpar)
    X, Y, D, E = gidmod.map_arrays(patch)
    c, j, u = gidmod.error_parts(ji, D.shape)
    return np.asarray(D, float), np.asarray(E, float), c, j, u


def synthetic(repeats, seed=448, log=print):
    """Coverage of cells and of blocks of rows on synthetic pinhole maps through the reader's patch."""
    from synthetic import gid_pinhole as gp
    from lss_core import gid as gidmod
    from lss_core.experiment import Experiment
    from lss_core.gid import GIDParams
    tmp = tempfile.mkdtemp(prefix='gid_low_counts_')
    try:
        spec, truth = gp.make_set(tmp, levels=2, scans_per_level=1, points=41, seed=None)
        frames, _ = Experiment(spec).gid_frames(truth.scan_numbers())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    gpar = GIDParams.for_detector(np.shape(frames[0].data))
    mu = [np.asarray(f.data, float).copy() for f in frames]
    rng = np.random.default_rng(seed)
    cells, blocks = Tally(CELL_EDGES), Tally(BLOCK_EDGES)
    # sums whose σ (B) is below the largest σ of a cell in them (an empty, barely exposed cell beside better
    # exposed ones; the second review of 96022eaf): sums, hits, σ / true σ
    below = {}
    for level in LEVELS:
        for f, m in zip(frames, mu):
            f.data = m * level
        T, _, c0, _, u0 = _patch(frames, gpar)
        lam = (c0 / u0) ** 2                                     # the cell's expected counts
        use = np.isfinite(T) & (lam > 1e-9)
        log('level x%g: %d cells, median %.2f expected counts a cell (range %.3g to %.4g; 1-99 %%: %.3g to %.4g)' % (
            level, use.sum(), np.median(lam[use]), lam[use].min(), lam[use].max(), *np.percentile(lam[use], [1, 99])))
        for r in range(repeats):
            for f, m in zip(frames, mu):
                f.data = rng.poisson(m * level).astype(float)
            D, E, c, j, u = _patch(frames, gpar)
            if D.shape != T.shape:
                log('  repeat %d: map shape %s, not %s: skipped' % (r, D.shape, T.shape))
                continue
            dev = np.abs(D - T)
            sig = {'A': np.sqrt(c ** 2 + j ** 2), 'R': E, 'D': np.sqrt(c ** 2 + u ** 2 + j ** 2)}
            for k, s in sig.items():
                ok = use & np.isfinite(s)
                cells.add(k, lam[ok], dev[ok] <= s[ok])
            for rows in BLOCK_ROWS:
                nb = D.shape[0] // rows
                rs = (lambda a: a[:nb * rows].reshape(nb, rows, -1))
                S, TS, L = rs(D).sum(1), rs(T).sum(1), rs(np.where(use, lam, np.nan)).sum(1)
                cc, jj, uu = rs(c), rs(j), rs(u)
                sb = {'A': np.sqrt(np.sum(cc ** 2, 1) + np.sum(jj, 1) ** 2),
                      'P': np.sqrt(np.sum(cc ** 2 + gidmod.cell_floor(cc, uu) ** 2, 1) + np.sum(jj, 1) ** 2),
                      'B': gidmod.summed_error(None, (cc, jj, uu), 1)}
                # the sum's true σ: each cell's true counting σ (the noiseless patch's, √λ × its one count) in
                # quadrature, NaN where a cell is outside the data
                true_sigma = np.sqrt(np.sum(np.where(use, c0, np.nan)[:nb * rows].reshape(nb, rows, -1) ** 2, 1))
                for k, s in sb.items():
                    ok = np.isfinite(L) & np.isfinite(s) & np.isfinite(S)
                    with np.errstate(invalid='ignore', divide='ignore'):
                        ratio = np.where(L >= 0.5, s / true_sigma, np.nan)
                    blocks.add((rows, k), L[ok], np.abs(S - TS)[ok] <= s[ok], ratio[ok])
                _below(below, '%d rows' % rows, S, TS, sb['B'], true_sigma, rs(E), 1)      # E: each cell's σ
            # whole rows along 2θ (the map's integrals over 2θ)
            keep = np.where(use, 1.0, np.nan)
            sr = gidmod.summed_error(None, (c, j, u), 1)
            _below(below, 'a whole row along 2θ', np.sum(D * keep, 1), np.sum(T * keep, 1), sr,
                   np.sqrt(np.sum((c0 * keep) ** 2, 1)), E * keep, 1)
            if (r + 1) % 20 == 0:
                log('  %d repeats' % (r + 1))
    return cells, blocks, below


def _below(acc, key, S, TS, s, true, cellsig, axis):
    """Tally the sums whose σ ``s`` is below the largest σ of a cell in them: how often they hold the truth, and
    their σ over their true σ."""
    with np.errstate(invalid='ignore'):
        top = np.nanmax(np.where(np.isfinite(cellsig), cellsig, -np.inf), axis)
        fin = np.isfinite(S) & np.isfinite(TS) & np.isfinite(s) & np.isfinite(true) & (true > 0)
        sel = fin & (s < top * (1 - 1e-9))
    n, h, all_n, ratios = acc.get(key, (0, 0, 0, []))
    acc[key] = (n + int(sel.sum()), h + int((np.abs(S - TS)[sel] <= s[sel]).sum()), all_n + int(fin.sum()),
                ratios + list(s[sel] / true[sel]))


def nx_numbers():
    """NX 11 + 12 (public): the cells with σ 0 before and after, the counts per cell, the integrals."""
    from lss_core import gid as gidmod
    from lss_core.experiment import Experiment
    r = Experiment(NX).gid([11, 12])
    D, E = np.asarray(r.data, float), np.asarray(r.err, float)
    c, j, u = gidmod.error_parts(r.info['join'], D.shape)
    fin = np.isfinite(D) & np.isfinite(E)
    before = np.sqrt(c ** 2 + j ** 2)
    counts = np.round((c / u) ** 2)
    p = r.products('Angles')
    h_before = np.sqrt(np.sum(c ** 2, 0) + np.sum(j, 0) ** 2)
    v_before = np.sqrt(np.sum(c ** 2, 1) + np.sum(j, 1) ** 2)
    floored = fin & (E > before * (1 + 1e-12))
    with np.errstate(invalid='ignore', divide='ignore'):
        rise = E / before
    out = [('cells', int(fin.sum())), ('sigma 0 before', int((fin & (before == 0)).sum())),
           ('sigma 0 now', int((fin & (E == 0)).sum())),
           ('cells with one count added', int(floored.sum())),
           ('median sigma now / before on cells of 1-3 counts',
            float(np.median(rise[floored & (counts >= 1)]))),
           ('h integrals (over beta) changed', int(np.sum(~np.isclose(p['h'][:, 2], h_before, rtol=1e-12)))),
           ('h integrals', len(h_before)),
           ('v integrals (over 2theta) changed', int(np.sum(~np.isclose(p['v'][:, 2], v_before, rtol=1e-12)))),
           ('v integrals', len(v_before)),
           ('fewest counts in an h integral', float(np.min(np.sum((c / u) ** 2, 0)))),
           ('fewest counts in a v integral', float(np.min(np.sum((c / u) ** 2, 1)))),
           # integrals whose σ is below the σ of a cell in them (an empty, barely exposed cell; summary.md)
           ('h integrals with sigma below a cell', int(np.sum(p['h'][:, 2] < np.nanmax(E, 0) * (1 - 1e-9)))),
           ('v integrals with sigma below a cell', int(np.sum(p['v'][:, 2] < np.nanmax(E, 1) * (1 - 1e-9)))),
           ('lowest v integral sigma / its largest cell sigma', float(np.nanmin(p['v'][:, 2] / np.nanmax(E, 1))))]
    hist = [(int(k), int(np.sum(fin & (counts == k)))) for k in range(11)] + [(11, int(np.sum(fin & (counts > 10))))]
    return out, hist


def write_extra(out, ranges, below):
    """exact.csv: one cell's exact coverage over ranges of the truth, per rule (fine grid); below_a_cell.csv: the
    sums whose σ is below one of their cells'."""
    with open(os.path.join(out, 'exact.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['model', 'expected_counts_from', 'expected_counts_to', 'worst', 'best', 'mean'])
        for k, lo, hi, a, b, m in ranges:
            w.writerow([k, lo, hi, '%.4f' % a, '%.4f' % b, '%.4f' % m])
    with open(os.path.join(out, 'below_a_cell.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['sum', 'sums', 'of_all_sums', 'coverage', 'median_sigma_over_true', 'sigma_over_true_5_95'])
        for key in sorted(below):
            n, h, all_n, r = below[key]
            if n:
                p5, p50, p95 = np.percentile(r, [5, 50, 95])
                w.writerow([key, n, all_n, '%.4f' % (h / n), '%.3f' % p50, '%.3f-%.3f' % (p5, p95)])


def write_csvs(out, cells, blocks, nx, hist, lams, exact):
    with open(os.path.join(out, 'cells.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['source', 'model', 'expected_counts_from', 'expected_counts_to', 'cells', 'coverage'])
        for k, lo, hi, n, cov, _ in cells.rows():
            w.writerow(['synthetic map', k, lo, hi, n, '%.4f' % cov])
        for k in exact:
            for lam, cov in zip(lams, exact[k]):
                w.writerow(['exact Poisson', k, '%.4g' % lam, '%.4g' % lam, '', '%.4f' % cov])
    with open(os.path.join(out, 'blocks.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['rows', 'model', 'expected_counts_from', 'expected_counts_to', 'blocks', 'coverage',
                    'mean_sigma_over_true'])
        for (rows, k), lo, hi, n, cov, ratio in blocks.rows():
            w.writerow([rows, k, lo, hi, n, '%.4f' % cov, '' if not np.isfinite(ratio) else '%.3f' % ratio])
    with open(os.path.join(out, 'nx.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['quantity', 'value'])
        for k, v in nx:
            w.writerow([k, '%.4g' % v if isinstance(v, float) else v])
        for k, v in hist:
            w.writerow(['cells with %s counts' % (k if k <= 10 else 'more than 10'), v])


def _bin_mid(lo, hi):
    return np.sqrt(max(lo, 0.05) * hi) if lo < hi else lo


def slide1(path, cells, lams, exact, nx, hist):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    nxd = dict(nx)
    fig = plt.figure(figsize=(15, 8.6))
    fig.text(0.02, 0.965, 'A faint GID map cell: is its error bar honest? (#448)', fontsize=17, weight='bold')
    fig.text(0.02, 0.93, 'Each cell of the map is I = ΣN / ΣW (N: raw counts of every pixel of every frame in the '
             'cell; W: monitor × area × polarisation × response × joins), σ = √ΣN / ΣW. A cell that counted nothing '
             'had σ = 0.', fontsize=10.5)
    ax = fig.add_axes([0.06, 0.12, 0.44, 0.72])
    for k in ('A', 'R', 'D'):
        ax.plot(lams, 100 * exact[k], '-', color=COLOURS[k], lw=1.6 if k != 'D' else 1.0,
                alpha=0.9 if k != 'D' else 0.6, label=CELL_NAMES[k] + ' (exact Poisson)')
    for k, mk in (('A', 'o'), ('R', 's')):
        pts = [(_bin_mid(lo, hi), 100 * cov, n) for key, lo, hi, n, cov, _ in cells.rows() if key == k]
        if pts:
            x, y, _ = zip(*pts)
            ax.plot(x, y, mk, color=COLOURS[k], mfc='white', mew=1.6, ms=7,
                    label='%s on synthetic maps (the reader\'s patch)' % k)
    ax.axhline(100 * CL, color='#2b8a3e', ls='--', lw=1)
    ax.text(0.022, 100 * CL + 1.5, 'aim 68.27 % (one σ)', color='#2b8a3e', fontsize=9)
    ax.set_xscale('log')
    ax.set_xlim(0.02, 100)
    ax.set_ylim(0, 102)
    ax.set_xlabel('expected counts in the cell (the truth, raw counts)')
    ax.set_ylabel('how often I ± σ holds the truth (%)')
    ax.set_title('How often a cell\'s error bar holds the truth', fontsize=12, loc='left')
    ax.legend(loc='lower right', fontsize=8.5, framealpha=0.95)
    ax.grid(alpha=0.25, which='both')
    # what a cell of 0-5 counts gets
    tx = fig.add_axes([0.55, 0.50, 0.42, 0.34])
    n = np.arange(6)
    wdt = 0.38
    tx.bar(n - wdt / 2, sigma_counts('A', n), wdt, color=COLOURS['A'], label='A before')
    tx.bar(n + wdt / 2, sigma_counts('R', n), wdt, color=COLOURS['R'], label='R the reader now')
    for x, a, b in zip(n, sigma_counts('A', n), sigma_counts('R', n)):
        tx.text(x - wdt / 2, a + 0.05, '%.2f' % a, ha='center', fontsize=8)
        tx.text(x + wdt / 2, b + 0.05, '%.2f' % b, ha='center', fontsize=8, color=COLOURS['R'])
    tx.set_xticks(n)
    tx.set_xlabel('counts in the cell, ΣN')
    tx.set_ylabel('σ in counts (σ × ΣW / mean monitor)')
    tx.set_ylim(0, 2.8)
    tx.set_title('What a cell writes: √ΣN, or √(ΣN + 1) below 3.5 counts', fontsize=12, loc='left')
    tx.legend(fontsize=8.5, loc='upper left')
    # NX 11 + 12
    hx = fig.add_axes([0.55, 0.12, 0.42, 0.26])
    k, v = zip(*hist)
    tot = float(sum(v))
    cols = [COLOURS['R'] if kk <= 3 else '#9aa5b1' for kk in k]
    hx.bar(k, 100 * np.array(v) / tot, color=cols)
    hx.bar([0], [100 * v[0] / tot], color='#b00020')
    hx.set_ylim(0, 1.75 * 100 * max(v) / tot)                 # room for the numbers above the bars
    hx.set_xticks(list(k))
    hx.set_xticklabels([str(kk) if kk <= 10 else '>10' for kk in k])
    hx.set_xlabel('counts in the cell (red 0, blue 1-3 counts: both get one count)')
    hx.set_ylabel('share of the cells (%)')
    hx.set_title('The public NX school map (scans 11 + 12, %d cells)' % nxd['cells'], fontsize=12, loc='left')
    changed = nxd['h integrals (over beta) changed'] + nxd['v integrals (over 2theta) changed']
    least = min(nxd['fewest counts in an h integral'], nxd['fewest counts in a v integral'])
    hx.text(0.99, 0.95, 'σ = 0 before: %d cells (%.1f %%, red)\nσ = 0 now: %d\none count added: %.1f %% of the cells '
            '(0-3 counts)\nits %d integrals over β and 2θ: %d changed (the fewest counts in one: %.2f)'
            % (nxd['sigma 0 before'], 100 * nxd['sigma 0 before'] / nxd['cells'], nxd['sigma 0 now'],
               100 * nxd['cells with one count added'] / nxd['cells'], nxd['h integrals'] + nxd['v integrals'],
               changed, least),
            transform=hx.transAxes, ha='right', va='top', fontsize=9,
            bbox=dict(fc='white', ec='#cccccc'))
    fig.text(0.02, 0.025, 'Exact curves: one cell of Poisson counts. Points: two Qz levels of 41 synthetic frames '
             '(tests/synthetic/gid_pinhole.py) patched by the reader, at two count levels, against the noiseless '
             'patch. Made by tests/tools/gid_low_counts.py.', fontsize=8.5, color='#555555')
    fig.savefig(path, dpi=110)
    plt.close(fig)


def slide2(path, blocks):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(15, 7.8))
    fig.text(0.02, 0.955, 'Sums of faint cells: an integral or a cut adds one count once, not once per cell (#448)',
             fontsize=16, weight='bold')
    fig.text(0.02, 0.915, 'A block of n rows summed along β, its truth known. A sum of many faint cells has a few '
             'counts in all: one count per faint cell would add up to n counts to its variance.', fontsize=10.5)
    ax = fig.add_axes([0.06, 0.12, 0.42, 0.67])
    bx = fig.add_axes([0.56, 0.12, 0.41, 0.67])
    styles = {1: ':', 4: '-.', 16: '--', 64: '-'}
    data = {}
    for (rows, k), lo, hi, n, cov, ratio in blocks.rows():
        data.setdefault((rows, k), []).append((_bin_mid(lo, hi), 100 * cov, ratio))
    for (rows, k), pts in sorted(data.items()):
        x, y, r = zip(*pts)
        if k in ('A', 'B') and rows in (1, 16) or k == 'P' and rows in (16, 64):
            ax.plot(x, y, styles[rows], marker='o', ms=4, color=COLOURS[k], label='%s, %d row%s' % (
                BLOCK_NAMES[k], rows, '' if rows == 1 else 's'))
        if k in ('P', 'B') and rows in (4, 16, 64):
            bx.plot(x, r, styles[rows], marker='o', ms=4, color=COLOURS[k], label='%s, %d rows' % (BLOCK_NAMES[k], rows))
    ax.axhline(100 * CL, color='#2b8a3e', ls='--', lw=1)
    ax.set_xscale('log')
    ax.set_ylim(0, 102)
    ax.set_xlabel('expected counts in the block (the truth, raw counts)')
    ax.set_ylabel('how often sum ± σ holds the truth (%)')
    ax.set_title('How often a sum\'s error bar holds the truth', fontsize=12, loc='left')
    ax.legend(fontsize=8.5, loc='lower right', framealpha=0.95)
    ax.grid(alpha=0.25, which='both')
    for k, y0 in (('P', 0.882), ('B', 0.858)):
        pts = [(lo, hi, cov, ratio) for (rows, kk), lo, hi, n, cov, ratio in blocks.rows()
               if rows == 16 and kk == k and lo == 6.0]
        if pts:
            lo, hi, cov, ratio = pts[0]
            fig.text(0.02, y0, '%s: 16 rows of %g-%g counts in all read σ %.2f × the right size and hold the truth '
                     '%.0f %% of the time' % (BLOCK_NAMES[k], lo, hi, ratio, 100 * cov), fontsize=10, color=COLOURS[k])
    bx.axhline(1, color='#2b8a3e', ls='--', lw=1)
    bx.set_xscale('log')
    bx.set_yscale('log')
    from matplotlib.ticker import FixedLocator, NullFormatter, ScalarFormatter
    bx.yaxis.set_major_locator(FixedLocator([0.8, 1, 1.5, 2, 3, 4, 6, 8]))
    bx.yaxis.set_major_formatter(ScalarFormatter())
    bx.yaxis.set_minor_formatter(NullFormatter())
    bx.set_xlabel('expected counts in the block (0.5 and more)')
    bx.set_ylabel('σ written / the sum\'s true σ   (1 = the right size)')
    bx.set_title('How large a sum\'s σ is', fontsize=12, loc='left')
    bx.legend(fontsize=8.5, loc='upper right', framealpha=0.95)
    bx.grid(alpha=0.25, which='both')
    fig.text(0.02, 0.025, 'Synthetic maps as on slide 1; blocks of 1, 4, 16 and 64 β rows at every 2θ. '
             'Made by tests/tools/gid_low_counts.py.', fontsize=8.5, color='#555555')
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=OUT_DEFAULT, help='folder for the CSVs and slides')
    ap.add_argument('--repeats', type=int, default=100, help='synthetic maps drawn per count level')
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    os.chdir(ROOT)
    lams = np.geomspace(0.02, 100, 300)
    exact = {k: exact_coverage(k, lams) for k in ('A', 'R', 'D')}
    nx, hist = nx_numbers()
    cells, blocks, below = synthetic(args.repeats)
    write_csvs(args.out, cells, blocks, nx, hist, lams, exact)
    write_extra(args.out, exact_ranges(), below)
    slide1(os.path.join(args.out, 'slide1_a_faint_cell.png'), cells, lams, exact, nx, hist)
    slide2(os.path.join(args.out, 'slide2_sums_of_cells.png'), blocks)
    print('wrote', args.out)


if __name__ == '__main__':
    main()
