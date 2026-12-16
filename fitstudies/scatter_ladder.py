"""The scatter peak held under the line: rungs 4 and 5 of the ladder of line models (#632, the task that
puts the per-element line models into the reader for its next release), measured against a known truth on synthetic
edge scans (``tests/synthetic/mca.py``). The page is ``docs/studies/scatter_ladder/summary.md``.

    python -m fitstudies.scatter_ladder run [--out DIR] [--seeds 6] [--jobs 9]
    python -m fitstudies.scatter_ladder figures [--out DIR]

Run from the repository root, in the fitting environment, with ``PYTHONPATH=.``. ``run`` takes about 5 minutes on 9
processes and writes the tables; ``figures`` remakes the figures, ``numbers.csv`` and the page from those tables
alone, in a few seconds.

**The spectra.** The generator's documented hard case: a K line about 1 keV below the beam, its Kbeta under the
scatter peak (``EL``, ``mca.ELEMENTS``). Beams below the line's edge carry the scatter alone; above it the line
appears (3e5 photons in its family, 1e6 in the elastic peak, the Compton peak from the generator's shell model at
95 degrees, a flat background of 1 count per channel, 1200 channels of 0.01 keV). The detector has a low tail of 1 %
(slope 0.15 keV) and a shelf of 0.2 %, as in ``tests/test_scatter.py``. Every draw is Poisson, seeded by
``[SEED, part, seed]`` (``edge_scan`` says how the ladder's two scans share their draws).

**The three parts** (each run on every seed):

- ``held`` (one detector): the scatter's shape fitted on the sum of the 12 points below the edge
  (``scatter.below_edge_sum``, ``scatter.fit_scatter_shape``), then held under the line at each of the 9 points above
  it (``scatter.held_scatter``). The truth is the scatter the generator drew (``Spectrum.part``, Rayleigh and Compton)
  in the line's window (the line ± 0.15 keV, and the fit's window, ± 0.4 keV). One point's arrays are kept
  (``example.csv``) for the first figure.
- ``rate`` (one detector): the scatter blurred by a rate kernel (``scatter.RateLaw``, a made-up law, the tests'),
  at 0.05 to 0.4 Mcps added, at two points above the edge; held with no kernel (rung 4) and with the true kernel
  (rung 5). The shape is the generator's own (``TRUE``), so that only the kernel differs.
- ``ladder``: three detector elements of different noise (``NOISES``), 4 points below the edge and 6 above, fitted
  by ``lss_core.fitcore.elements.fit_elements`` as the reader will run it (the Si escapes stripped first, its default): rungs
  1 to 3 (``shape`` 'gauss', 'gstep', 'tail') with no scatter held and with the scatter held (``scatter='model'``,
  the shapes fitted from the below-edge sums; the gstep and tail runs are given the shapes the gauss run fitted,
  which is the same fit of the same data). Then a second scan whose points above the edge have their scatter
  blurred, at 0.1 to 0.4 Mcps added (``RATE_ABOVE``), each rate at another point on each seed (a Latin square: over
  the 6 seeds every point above the edge meets every rate once, so that the rate is not tied to the distance from
  the edge): no scatter held, rung 4, and rung 5 given the true law and rates. Only the scatter is blurred in these
  draws, not the line.

The truth of an area is the line's Kalpha photopeak (``Spectrum.photopeak``) in the spectra's units (counts x 0.01
keV / the monitor, ``MON``), and beside it the photopeak with the detector's low tail (``kinds=('peak', 'tail')``):
the tail rung's area counts the line's own tail (``lss_core/fitcore/elements.py``, "The line's shape").

**What is kept** (in ``--out``): ``held.csv``, ``shapes.csv``, ``example.csv``, ``rate.csv``, ``ladder.csv``, and
from ``figures``: ``SL1_held.png``, ``SL2_ladder.png``, ``numbers.csv`` (every number the page quotes, by name) and
``summary.md``.
"""
import os
import sys

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse                                  # noqa: E402
import csv                                       # noqa: E402
import time                                      # noqa: E402
from concurrent.futures import ProcessPoolExecutor   # noqa: E402

import numpy as np                               # noqa: E402

from lss_core.fitcore import scatter as S                 # noqa: E402
from synthetic import mca                        # noqa: E402

OUT = os.path.join('docs', 'studies', 'scatter_ladder')
SEED = 632
EL = 'Zn'                                        # tests/synthetic/mca.py's documented hard case
EDGE = mca.ELEMENTS[EL][0]
LINE = mca.line_energy(EL)
CAL = (0.0, 0.01, 0.0)
DET = dict(noise=0.12, tail=0.01, tail_slope=0.15, shelf=2e-3)
# the generator's own parameters, as the scatter model names them (tests/test_scatter.py's TRUE)
TRUE = dict(logA=0.0, logR=0.0, angle=95.0, core=1.0, doppler=1.0, noise=0.12, escape=1.0, tail=0.01, tail_slope=0.15,
            shelf=2e-3, bg0=0.0, bg1=0.0, offset=0.0, rtail=0.0, rtail_slope=0.1)
LAW = S.RateLaw(dr=(0.05, 0.4), shift=(0.003, 0.012), sigma=(0.01, 0.04), fhigh=(0.02, 0.08), lhigh=(0.1, 0.12),
                flow=(0.02, 0.06), llow=(0.08, 0.1))     # made up (the tests'), not a measured law
HELD_BELOW = np.round(np.arange(-0.15, -0.035, 0.01), 3)
HELD_ABOVE = np.round(np.arange(0.05, 0.451, 0.05), 3)
EXAMPLE_DE = 0.15
RATE_DR = (0.05, 0.1, 0.2, 0.3, 0.4)
RATE_DE = (0.1, 0.3)
MON = 1e5
NOISES = (0.115, 0.12, 0.13)
SHARES = (0.4, 0.3, 0.3)
LADDER_BELOW = (-0.15, -0.11, -0.07, -0.04)
LADDER_ABOVE = (0.05, 0.1, 0.15, 0.2, 0.3, 0.4)
RATE_SRC = 0.1                                   # Mcps below the edge
RATE_ABOVE = (0.1, 0.15, 0.2, 0.25, 0.3, 0.4)    # Mcps added above it, one per point, rotated by the seed
WINDOW = 0.15                                    # the line's window, ± keV
FIT_HALF = 0.4                                   # the fit's window, ± keV


def _spectrum(beam_kev, line=True, scale=1.0, noise=None):
    beam = mca.Beam(energy=float(beam_kev), angle=95.0, compton_model='shells')
    det = mca.Detector(**dict(DET, noise=DET['noise'] if noise is None else noise))
    return mca.spectrum({EL: 3e5 * scale} if line and beam_kev > EDGE else {}, elastic=1e6 * scale, beam=beam,
                        detector=det, background=1.0, calib=CAL, channels=1200)


def _blurred_mu(s, kernel):
    """(the expected counts with the scatter blurred, the blurred scatter); unblurred where the kernel is None."""
    scatter = s.part(sources=('Rayleigh', 'Compton'))
    if kernel is None:
        return s.expected, scatter
    b = np.convolve(scatter, kernel, 'same')
    return s.expected - scatter + b, b


def _windows(x):
    return (np.abs(x - LINE) < WINDOW), (np.abs(x - LINE) < FIT_HALF)


# ---- part 1: the held scatter against the drawn one (one detector, the shape fitted)
def part_held(seed):
    rng = np.random.default_rng([SEED, 1, seed])
    beams = np.r_[EDGE + HELD_BELOW, EDGE + HELD_ABOVE]
    spec = [_spectrum(b) for b in beams]
    x = spec[0].energy
    ys = [rng.poisson(s.expected).astype(float) for s in spec]
    xs, ysum, e0, nb = S.below_edge_sum([(x, y) for y in ys], list(beams), EDGE)
    t = time.time()
    sh = S.fit_scatter_shape(xs, ysum, e0)
    shape = dict(seed=seed, n_below=nb, e0_minus_edge=e0 - EDGE, ok=sh.ok, dev_per_dof=sh.dev / max(sh.dof, 1),
                 fit_s=time.time() - t, words='; '.join(sh.words))
    shape.update({k: sh.params[k] for k in S.PNAMES})
    lw, fw = _windows(x)
    rows, example = [], None
    for k, b in enumerate(beams):
        if b < EDGE:
            continue
        h = S.held_scatter(x, ys[k], float(b), LINE, sh)
        drawn = spec[k].part(sources=('Rayleigh', 'Compton'))
        line = spec[k].part(sources=(EL,))
        de = round(float(b - EDGE), 3)
        rows.append(dict(seed=seed, de=de, held=h.scatter[lw].sum(), drawn=drawn[lw].sum(), line=line[lw].sum(),
                         held_fit=h.scatter[fw].sum(), drawn_fit=drawn[fw].sum(), line_fit=line[fw].sum(),
                         shift_ev=1e3 * h.shift, fitdev=h.fitdev, size_lo=h.window[0], size_hi=h.window[1],
                         words='; '.join(h.words)))
        if seed == 0 and abs(de - EXAMPLE_DE) < 1e-9:          # the figure's range only
            example = [dict(energy=x[i], counts=ys[k][i], drawn_scatter=drawn[i], drawn_line=line[i],
                            held_scatter=h.scatter[i], expected=spec[k].expected[i]) for i in range(len(x))
                       if LINE - 1.2 < x[i] < b + 0.8]
    return dict(held=rows, shapes=[shape], example=example or [])


# ---- part 2: rung 4 and rung 5 on a blurred scatter (one detector, the generator's shape)
def part_rate(seed):
    rng = np.random.default_rng([SEED, 2, seed])
    sh = S.ScatterShape(EDGE, dict(TRUE), {k: 0.0 for k in TRUE}, 0.0, 1)
    rows = []
    for dr in RATE_DR:
        kern = LAW.kernel(dr)
        for de in RATE_DE:
            s = _spectrum(EDGE + de)
            mu, drawn = _blurred_mu(s, kern)
            y = rng.poisson(mu).astype(float)
            line = s.part(sources=(EL,))
            lw, fw = _windows(s.energy)
            for rung, k in ((4, None), (5, kern)):
                h = S.held_scatter(s.energy, y, EDGE + de, LINE, sh, kernel=k)
                rows.append(dict(seed=seed, dr=dr, de=de, rung=rung, held=h.scatter[lw].sum(), drawn=drawn[lw].sum(),
                                 line=line[lw].sum(), held_fit=h.scatter[fw].sum(), drawn_fit=drawn[fw].sum(),
                                 line_fit=line[fw].sum(), shift_ev=1e3 * h.shift, fitdev=h.fitdev))
    return dict(rate=rows)


# ---- part 3: fit_elements, rungs 1 to 5 (three elements, the shapes fitted)
def edge_scan(seed, blurred=False):
    """(spectra [element][point], total [point], beams, rates [element][point] in counts/s, photopeak, photopeak +
    tail, the rate added per point), the spectra in counts / MON with Poisson errors. The line and the background
    are drawn apart from the scatter, from the same seed in the plain and the blurred scans (a Poisson count is the
    sum of its parts' Poisson counts), so that the two scans differ only by the scatter's draw. The rates added
    above the edge are ``RATE_ABOVE`` rotated by the seed (seed s: the j-th point above the edge gets rate j + s)."""
    beams = np.array([EDGE + d for d in LADDER_BELOW + LADDER_ABOVE])
    dr = (np.r_[np.zeros(len(LADDER_BELOW)), np.roll(RATE_ABOVE, -seed)] if blurred else np.zeros(len(beams)))
    spectra, total, peak, peak_tail = [[] for _ in NOISES], [], [], []
    rng_rest = np.random.default_rng([SEED, 3, seed])
    rng_sc = np.random.default_rng([SEED, 5 if blurred else 4, seed])
    for b, d in zip(beams, dr):
        ys = vs = pk = pt = 0.0
        for e, (nz, sh) in enumerate(zip(NOISES, SHARES)):
            s = _spectrum(b, scale=sh, noise=nz)
            _, sc = _blurred_mu(s, LAW.kernel(d) if blurred else None)
            rest = s.expected - s.part(sources=('Rayleigh', 'Compton'))
            c = (rng_rest.poisson(rest) + rng_sc.poisson(sc)).astype(float)
            y, sg = c / MON, np.sqrt(np.maximum(c, 1.0)) / MON
            spectra[e].append(np.column_stack([s.energy, y, sg]))
            ys, vs = ys + y, vs + sg ** 2
            pk += s.photopeak(EL, 'Ka').sum() * 0.01 / MON
            pt += s.part(sources=('%s Ka1' % EL, '%s Ka2' % EL), kinds=('peak', 'tail')).sum() * 0.01 / MON
        total.append(np.column_stack([s.energy, ys, np.sqrt(vs)]))
        peak.append(pk)
        peak_tail.append(pt)
    rates = np.tile(1e6 * (RATE_SRC + dr), (len(NOISES), 1))
    return spectra, total, beams, rates, np.array(peak), np.array(peak_tail), dr


def _fit(spectra, total, beams, shape, scatter, shapes=None, rates=None):
    from lss_core.fitcore import peaks
    from lss_core.fitcore.elements import ElementsOptions, fit_elements
    opt = peaks.FitOptions(shape='gaussian', background='linear', n_peaks=1, max_peaks=1,
                           x_range=(LINE - FIT_HALF, LINE + FIT_HALF), centres=(LINE,))
    kw = dict(line_options=opt, shape=shape, scatter=scatter)          # the escapes stripped, as the reader does
    if scatter != 'none':
        kw.update(beam_kev=beams, edge_kev=EDGE, scatter_shapes=shapes)
    if scatter == 'model_rate':
        kw.update(rate_law=LAW, rates=rates)
    t = time.time()
    r = fit_elements(spectra, total, ElementsOptions(**kw))
    return r, time.time() - t


def part_ladder(seed):
    rows = []
    for scan, blurred in (('plain', False), ('blurred', True)):
        spectra, total, beams, rates, peak, peak_tail, dr = edge_scan(seed, blurred)
        runs = ((('gauss', 'none'), ('gstep', 'none'), ('tail', 'none'), ('gauss', 'model'), ('gstep', 'model'),
                 ('tail', 'model')) if not blurred else
                (('gauss', 'none'), ('gauss', 'model'), ('gauss', 'model_rate')))
        shapes = None
        for shape, scatter in runs:
            r, sec = _fit(spectra, total, beams, shape, scatter,
                          shapes=shapes if scatter != 'none' else None, rates=rates)
            if scatter == 'model' and shapes is None:
                shapes = list(r.scatter['shapes'])
            for k, b in enumerate(beams):
                if b < EDGE:
                    continue
                c = r.combined[k]
                sum_shape = ' '.join('%s=%.4g' % kv for kv in sorted((r.line_shape.get('total') or {}).items()))
                rows.append(dict(seed=seed, scan=scan, shape=shape, scatter=scatter, de=round(float(b - EDGE), 3),
                                 dr=dr[k], area=c['area'], err=c['area_err'], peak=peak[k], peak_tail=peak_tail[k],
                                 sec=sec, sum_shape=sum_shape, notes=r.notes[:200] if k == len(beams) - 1 else ''))
    return dict(ladder=rows)


PARTS = {'held': part_held, 'rate': part_rate, 'ladder': part_ladder}


def _task(args):
    part, seed = args
    return part, PARTS[part](seed)


def _write(path, rows):
    if not rows:
        return
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: repr(float(v)) if isinstance(v, (float, np.floating)) else
                        (bool(v) if isinstance(v, np.bool_) else v) for k, v in r.items()})


def _read(path):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def cmd_run(a):
    os.makedirs(a.out, exist_ok=True)
    tasks = [(p, s) for p in ('ladder', 'held', 'rate') for s in range(a.seeds)]
    got = {}
    t = time.time()
    with ProcessPoolExecutor(a.jobs) as ex:
        for part, res in ex.map(_task, tasks):
            for name, rows in res.items():
                got.setdefault(name, []).extend(rows)
            print('%s done (%.0f s)' % (part, time.time() - t), flush=True)
    for name, rows in got.items():
        key = (lambda r: (r['seed'], r.get('scan', ''), r.get('shape', ''), r.get('scatter', ''), r.get('rung', 0),
                          r.get('dr', 0), r.get('de', 0)))
        _write(os.path.join(a.out, name + '.csv'), sorted(rows, key=key) if name != 'example' else rows)
    with open(os.path.join(a.out, 'run.txt'), 'w', encoding='utf-8') as fh:
        fh.write('seeds %d, jobs %d, wall %.0f s\n' % (a.seeds, a.jobs, time.time() - t))
    print('wrote %s (%.0f s)' % (a.out, time.time() - t))


# ---- figures, numbers and the page, from the tables alone
def _f(rows, k):
    return np.array([float(r[k]) for r in rows])


def _pct(v):
    """A signed percentage, with a third decimal under 0.01 % so that no number reads as -0.00 %."""
    return ('%+.3f %%' if abs(v) < 0.01 else '%+.2f %%') % v


def summarise(out):
    """The page's numbers, by name: dict name -> (value, unit, what it is)."""
    held, shapes, rate, lad = (_read(os.path.join(out, n + '.csv')) for n in ('held', 'shapes', 'rate', 'ladder'))
    N = {}

    def put(name, value, unit, what):
        N[name] = (float(value), unit, what)

    seeds = sorted({int(r['seed']) for r in lad})
    put('seeds', len(seeds), '', 'replicate scans per part')
    e = 100 * (_f(held, 'held') / _f(held, 'drawn') - 1)
    ef = 100 * (_f(held, 'held_fit') / _f(held, 'drawn_fit') - 1)
    lp = 100 * (_f(held, 'held') - _f(held, 'drawn')) / _f(held, 'line')
    put('held_n', len(e), 'points', 'points above the edge, all seeds (part held)')
    put('held_med', np.median(e), '%', 'held/drawn - 1 in the line window, median')
    put('held_lo', e.min(), '%', 'held/drawn - 1 in the line window, lowest')
    put('held_hi', e.max(), '%', 'held/drawn - 1 in the line window, highest')
    put('held_abs95', np.percentile(np.abs(e), 95), '%', '|held/drawn - 1| in the line window, 95th percentile')
    put('held_fit_med', np.median(ef), '%', 'held/drawn - 1 in the fit window, median')
    put('held_fit_abs95', np.percentile(np.abs(ef), 95), '%', '|held/drawn - 1| in the fit window, 95th percentile')
    put('held_line_abs95', np.percentile(np.abs(lp), 95), '% of the line',
        '|held - drawn| in the line window as a share of the line, 95th percentile')
    put('held_line_max', np.abs(lp).max(), '% of the line', '|held - drawn| as a share of the line, largest')
    put('held_shift_abs_max', np.abs(_f(held, 'shift_ev')).max(), 'eV', 'largest |shift| fitted (none drawn)')
    put('held_fitdev_med', np.median(_f(held, 'fitdev')), '', 'sizing fit deviance per degree of freedom, median')
    put('held_flagged', sum(1 for r in held if r['words']), 'points', 'points with words from held_scatter')
    put('held_shape_fits', len(shapes), 'fits', 'shape fits behind the held points (one per seed)')
    order = np.argsort(np.abs(e))
    w3 = order[-3:]
    put('held_worst3_lo', e[w3].min(), '%', 'the three worst points: held/drawn - 1, lowest')
    put('held_worst3_hi', e[w3].max(), '%', 'the three worst points: held/drawn - 1, highest')
    des = sorted({float(held[i]['de']) for i in w3})
    put('held_worst3_de', des[0] if len(des) == 1 else float('nan'), 'keV',
        'beam - edge of the three worst points, when they share one (else nan)')
    put('held_worst3_dev_max', max(float(held[i]['fitdev']) for i in w3), '',
        'the three worst points: the sizing fit deviance per degree of freedom, largest')
    put('held_rest_absmax', np.abs(e[order[:-3]]).max(), '%', 'the other points: largest |held/drawn - 1|')
    sd = _f(held, 'seed')
    seed_med = [np.median(e[sd == s]) for s in sorted(set(sd))]
    put('held_seed_med_lo', min(seed_med), '%', "held/drawn - 1, one seed's median, lowest")
    put('held_seed_med_hi', max(seed_med), '%', "held/drawn - 1, one seed's median, highest")
    put('shape_ok', sum(1 for r in shapes if r['ok'] == 'True'), 'seeds', 'shape fits ok')
    put('shape_angle_dev', np.abs(_f(shapes, 'angle') - TRUE['angle']).max(), 'deg', 'largest |angle - 95|')
    put('shape_noise_dev', 1e3 * np.abs(_f(shapes, 'noise') - TRUE['noise']).max(), 'eV', 'largest |noise - 0.12 keV|')
    put('shape_fit_s', np.median(_f(shapes, 'fit_s')), 's', 'shape fit time, median')
    for rung in (4, 5):
        rr = [r for r in rate if int(r['rung']) == rung]
        er = 100 * (_f(rr, 'held') / _f(rr, 'drawn') - 1)
        top = [r for r in rr if abs(float(r['dr']) - max(RATE_DR)) < 1e-9]
        et = 100 * (_f(top, 'held') / _f(top, 'drawn') - 1)
        lt = 100 * (_f(top, 'held') - _f(top, 'drawn')) / _f(top, 'line')
        put('rate%d_abs95' % rung, np.percentile(np.abs(er), 95), '%',
            'rung %d on a blurred scatter: |held/drawn - 1| in the line window, 95th percentile, every rate' % rung)
        put('rate%d_top_med' % rung, np.median(et), '%', 'rung %d at the highest rate: held/drawn - 1, median' % rung)
        put('rate%d_top_line' % rung, np.median(lt), '% of the line',
            'rung %d at the highest rate: (held - drawn) / line, median' % rung)
        put('rate%d_shift_med_top' % rung, np.median(_f(top, 'shift_ev')), 'eV',
            'rung %d at the highest rate: the shift fitted, median' % rung)
        for de_ in RATE_DE:
            tb = [r for r in top if abs(float(r['de']) - de_) < 1e-9]
            tag = 'rate%d_top_de%03d' % (rung, round(1000 * de_))
            put(tag + '_med', np.median(100 * (_f(tb, 'held') / _f(tb, 'drawn') - 1)), '%',
                'rung %d at the highest rate, beam = edge + %.2f keV: held/drawn - 1, median' % (rung, de_))
            put(tag + '_line', np.median(100 * (_f(tb, 'held') - _f(tb, 'drawn')) / _f(tb, 'line')), '% of the line',
                'rung %d at the highest rate, beam = edge + %.2f keV: (held - drawn) / line, median' % (rung, de_))
    for scan, keys in (('plain', [('gauss', 'none'), ('gstep', 'none'), ('tail', 'none'), ('gauss', 'model'),
                                  ('gstep', 'model'), ('tail', 'model')]),
                       ('blurred', [('gauss', 'none'), ('gauss', 'model'), ('gauss', 'model_rate')])):
        for shape, sc in keys:
            rr = [r for r in lad if r['scan'] == scan and r['shape'] == shape and r['scatter'] == sc]
            a, er, pk, pt = (_f(rr, k) for k in ('area', 'err', 'peak', 'peak_tail'))
            truth = pt if shape == 'tail' else pk
            rel = 100 * (a / truth - 1)
            pull = (a - truth) / er
            tag = '%s_%s_%s' % (scan, shape, sc)
            put(tag + '_med', np.median(rel), '%', '%s scan, %s, scatter %s: area/truth - 1, median' % (scan, shape, sc))
            put(tag + '_lo', rel.min(), '%', '... lowest')
            put(tag + '_hi', rel.max(), '%', '... highest')
            put(tag + '_pull', pull.mean(), '', '... mean pull (area - truth) / error')
            put(tag + '_pullsd', pull.std(ddof=1), '', '... pull SD')
            put(tag + '_sec', np.median(_f(rr, 'sec')), 's', '... fit time per scan, median')
    put('tail_share', 100 * np.median(_f(lad, 'peak_tail') / _f(lad, 'peak') - 1), '%',
        "the line's own low tail as a share of its photopeak")
    for sc in ('none', 'model'):
        st = [float(w.split('=')[1]) for r in lad if r['scan'] == 'plain' and r['shape'] == 'gstep'
              and r['scatter'] == sc for w in r['sum_shape'].split() if w.startswith('step=')]
        put('gstep_%s_step_max' % sc, max(st), '', "rung 2, scatter %s: the step fitted on the sums, largest" % sc)
        g = {(r['seed'], r['de']): float(r['area']) for r in lad if r['scan'] == 'plain' and r['shape'] == 'gauss'
             and r['scatter'] == sc}
        put('gstep_%s_vs_gauss' % sc, max(abs(100 * (float(r['area']) / g[(r['seed'], r['de'])] - 1)) for r in lad
                                          if r['scan'] == 'plain' and r['shape'] == 'gstep' and r['scatter'] == sc),
            '%', "rung 2, scatter %s: |area / rung 1's - 1|, largest" % sc)
    for name, d, what in (
            ('pair4', paired(lad, 'model'), "rung 4 on the blurred scan less rung 4 on the plain scan (the same line "
             "and background drawn), as a share of the truth"),
            ('pair5', paired(lad, 'model_rate'), "rung 5 on the blurred scan less rung 4 on the plain scan"),
            ('pair1', paired(lad, 'none', ('plain', 'none')), "rung 1 (no scatter held) on the blurred scan less "
             "rung 1 on the plain scan: the two scans' scatter draws apart, the pairing's own spread"),
            ('d54', paired(lad, 'model_rate', ('blurred', 'model')), "rung 5 less rung 4, both on the blurred scan "
             "(the same data)")):
        put(name + '_med', np.median(d[:, 2]), '%', what + ', median')
        put(name + '_lo', d[:, 2].min(), '%', '... lowest')
        put(name + '_hi', d[:, 2].max(), '%', '... highest')
        if name not in ('pair4', 'd54'):
            continue
        for dr_ in RATE_ABOVE:
            put('%s_dr%03d_med' % (name, round(1000 * dr_)), np.median(d[np.abs(d[:, 0] - dr_) < 1e-9, 2]), '%',
                '... at %.2f Mcps added (every point above the edge once), median' % dr_)
        meds = []
        for de_ in LADDER_ABOVE:
            m = np.median(d[np.abs(d[:, 1] - de_) < 1e-9, 2])
            meds.append(m)
            put('%s_de%03d_med' % (name, round(1000 * de_)), m, '%',
                '... at beam = edge + %.2f keV (every rate once), median' % de_)
        put(name + '_worst_de', LADDER_ABOVE[int(np.argmax(np.abs(meds)))], 'keV',
            '... the beam - edge whose median is farthest from 0')
    return N


def paired(lad, scatter, ref=('plain', 'model')):
    """[rate added, beam - edge, (the blurred scan's area with ``scatter`` - the ``ref`` (scan, scatter) area) / truth
    in %] per seed and point, the Gaussian rung."""
    base = {(r['seed'], r['de']): r for r in lad if r['scan'] == ref[0] and r['shape'] == 'gauss'
            and r['scatter'] == ref[1]}
    out = []
    for r in lad:
        if r['scan'] == 'blurred' and r['shape'] == 'gauss' and r['scatter'] == scatter:
            p = base[(r['seed'], r['de'])]
            out.append((float(r['dr']), float(r['de']), 100 * (float(r['area']) - float(p['area'])) / float(r['peak'])))
    return np.array(out)


def write_numbers(out, N):
    with open(os.path.join(out, 'numbers.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['name', 'value', 'unit', 'what'])
        for k, (v, u, what) in N.items():
            w.writerow([k, repr(v), u, what])


def figures(out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    held, ex, rate, lad = (_read(os.path.join(out, n + '.csv')) for n in ('held', 'example', 'rate', 'ladder'))

    # SL1: how the held scatter's number is made, and how close it comes
    fig = plt.figure(figsize=(13, 9))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.15, 1], hspace=0.38, wspace=0.3)
    ax = fig.add_subplot(gs[0, :])
    x, y, ds, dl, hs = (_f(ex, k) for k in ('energy', 'counts', 'drawn_scatter', 'drawn_line', 'held_scatter'))
    e0 = EDGE + EXAMPLE_DE
    m = (x > LINE - 1.2) & (x < e0 + 0.8)
    ax.semilogy(x[m], np.maximum(y[m], 0.5), '.', ms=3, color='0.55', label='counts drawn (Poisson)')
    ax.semilogy(x[m], ds[m], '-', lw=2.2, color='C0', label='the scatter drawn (the truth)')
    ax.semilogy(x[m], hs[m], '--', lw=1.6, color='C3', label='the scatter held (fitted on its own sizing window)')
    ax.semilogy(x[m], np.maximum(dl[m], 1e-1), '-', lw=1.2, color='C2', label='the line drawn')
    lo, hi = max(e0 - 0.5, LINE + 0.45), e0 + 0.6
    ax.axvspan(lo, hi, color='C3', alpha=0.08, label='sizing window: max(E0 - 0.5, line + 0.45) to E0 + 0.6 keV')
    ax.axvspan(LINE - WINDOW, LINE + WINDOW, color='C2', alpha=0.12, label='line window: line ± 0.15 keV (scored)')
    ax.set_ylim(0.5, 3 * y[m].max())
    ax.set_xlabel('energy on the spectrum\'s scale (keV)')
    ax.set_ylabel('counts per 0.01 keV channel')
    lw = np.abs(x - LINE) < WINDOW
    ax.set_title('SL1a  one point above the edge (seed 0, beam = edge + %.2f keV): in the line window the scatter held '
                 'is %.0f counts, the scatter drawn %.0f (%+.2f %%), the line %.0f'
                 % (EXAMPLE_DE, hs[lw].sum(), ds[lw].sum(), 100 * (hs[lw].sum() / ds[lw].sum() - 1), dl[lw].sum()),
                 fontsize=10, loc='left')
    ax.legend(fontsize=8, loc='upper left', ncol=2)
    ax.text(LINE, 0.7, 'line', ha='center', fontsize=8, color='C2')
    ax.text(e0, 0.7, 'E0', ha='center', fontsize=8, color='C3')

    de = _f(held, 'de')
    sd = _f(held, 'seed')
    e = 100 * (_f(held, 'held') / _f(held, 'drawn') - 1)
    lp = 100 * (_f(held, 'held') - _f(held, 'drawn')) / _f(held, 'line')
    for col, vals, ylab, title in (
            (0, e, 'held / drawn - 1 in the line window (%)',
             'SL1b  the held scatter against the drawn one\n%d points, %d shape fits (one per seed: each colour)'
             % (len(e), len(set(sd)))),
            (1, lp, '(held - drawn) / the line, line window (%)',
             "SL1c  the same error as a share of the line\n(about what it moves the line's area by)")):
        ax = fig.add_subplot(gs[1, col])
        ax.axhline(0, color='k', lw=0.8)
        for s in sorted(set(sd)):
            m = sd == s
            ax.plot(de[m] + 0.004 * (s - 2.5), vals[m], 'o', ms=4, alpha=0.75, color='C%d' % int(s),
                    label='seed %d' % s)
        ax.set_xlabel('beam - edge (keV)')
        ax.set_ylabel(ylab)
        ax.set_title(title, fontsize=9, loc='left')
        if col == 0:
            lo_, hi_ = ax.get_ylim()
            ax.set_ylim(lo_, hi_ + 0.45 * (hi_ - lo_))          # room for the legend above the points
            ax.legend(fontsize=7, ncol=3, loc='upper left')

    ax = fig.add_subplot(gs[1, 2])
    ax.axhline(0, color='k', lw=0.8)
    for rung, c in ((4, 'C1'), (5, 'C4')):
        rr = [r for r in rate if int(r['rung']) == rung]
        for de_, mk in zip(RATE_DE, ('o', '^')):
            q = [r for r in rr if abs(float(r['de']) - de_) < 1e-9]
            er = 100 * (_f(q, 'held') / _f(q, 'drawn') - 1)
            ax.plot(_f(q, 'dr') + (0.004 if rung == 5 else -0.004), er, mk, ms=4.5, alpha=0.65, color=c,
                    label='rung %d, beam edge + %.1f' % (rung, de_))
    ax.set_xlabel('rate added above the source\'s (Mcps)')
    ax.set_ylabel('held / drawn - 1 in the line window (%)')
    ax.set_title('SL1d  a scatter blurred by a made-up rate law (the\ngenerator\'s shape given; rung 4: no blur held, '
                 'rung 5: the true kernel)', fontsize=9, loc='left')
    ax.legend(fontsize=7, loc='lower left')
    fig.text(0.01, 0.995, 'SL1', fontsize=20, weight='bold', va='top')
    fig.savefig(os.path.join(out, 'SL1_held.png'), dpi=110, bbox_inches='tight')
    plt.close(fig)

    # SL2: the line's area by rung
    fig, axs = plt.subplots(1, 3, figsize=(17, 5.4), gridspec_kw=dict(width_ratios=[2, 1.1, 1.1], wspace=0.3))
    keys = [('gauss', 'none'), ('gstep', 'none'), ('tail', 'none'), ('gauss', 'model'), ('gstep', 'model'),
            ('tail', 'model')]
    ax = axs[0]
    ax.axhline(0, color='k', lw=0.8)
    labels = []
    for j, (shape, sc) in enumerate(keys):
        rr = [r for r in lad if r['scan'] == 'plain' and r['shape'] == shape and r['scatter'] == sc]
        a, pk, pt = _f(rr, 'area'), _f(rr, 'peak'), _f(rr, 'peak_tail')
        rel = 100 * (a / (pt if shape == 'tail' else pk) - 1)
        jit = (np.random.default_rng(j).random(len(rel)) - 0.5) * 0.35
        ax.plot(j + jit, rel, 'o', ms=3.5, alpha=0.55, color='C0' if sc == 'none' else 'C3')
        ax.plot([j - 0.3, j + 0.3], [np.median(rel)] * 2, '-', color='k', lw=2)
        rung = {'gauss': 1, 'gstep': 2, 'tail': 3}[shape]
        labels.append('%s\n(rung %d)\n%s' % (shape, rung, 'no scatter' if sc == 'none' else '+ rung 4'))
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel('area / truth - 1 (%)')
    ax.set_title("SL2a  the line's area above the edge, by rung (%d points per rung, black: median)\ntruth: the "
                 "photopeak; for the tail rung the photopeak with the line's own low tail"
                 % len([r for r in lad if r['scan'] == 'plain' and r['shape'] == 'gauss' and r['scatter'] == 'none']),
                 fontsize=9, loc='left')
    d4, d5 = paired(lad, 'model'), paired(lad, 'model_rate')
    for ax, col, xs_, xl, title in (
            (axs[1], 0, RATE_ABOVE, 'rate added above the edge (Mcps)',
             'SL2b  against the rate added (black: rung 4\'s median;\nevery point above the edge meets every rate '
             'once)'),
            (axs[2], 1, LADDER_ABOVE, 'beam - edge (keV)',
             'SL2c  against the beam\'s distance from the edge\n(black: rung 4\'s median; every rate once at each)')):
        ax.axhline(0, color='k', lw=0.8)
        for d, c, mk, dx, lab in ((d4, 'C1', 'o', -0.006, 'rung 4 on the blurred scan (no blur held)'),
                                  (d5, 'C4', 's', 0.006, 'rung 5 on the blurred scan (the true law)')):
            ax.plot(d[:, col] + dx, d[:, 2], mk, ms=4, alpha=0.6, color=c, label=lab)
        for v_ in xs_:
            m = np.abs(d4[:, col] - v_) < 1e-9
            ax.plot([v_ - 0.018, v_ + 0.018], [np.median(d4[m, 2])] * 2, '-', color='k', lw=2)
        ax.set_xlabel(xl)
        ax.set_ylabel("blurred scan less the plain scan's rung 4,\nas a share of the truth (%)")
        ax.set_title(title, fontsize=9, loc='left')
        if col == 0:
            ax.legend(fontsize=7, loc='upper left', bbox_to_anchor=(0.0, -0.12), ncol=2)
    fig.text(0.42, -0.10, 'SL2b, SL2c: the scatter above the edge blurred by a made-up law (the line not blurred), the '
             'line and background drawn as on the plain scan; the Gaussian rung, %d seeds' % len({r['seed'] for r in
                                                                                                  lad}),
             fontsize=8)
    fig.text(0.01, 0.995, 'SL2', fontsize=20, weight='bold', va='top')
    fig.savefig(os.path.join(out, 'SL2_ladder.png'), dpi=110, bbox_inches='tight')
    plt.close(fig)


def write_page(out, N):
    v = {k: x[0] for k, x in N.items()}
    run = open(os.path.join(out, 'run.txt'), encoding='utf-8').read().strip()

    def row(scan, shape, sc, name):
        t = '%s_%s_%s' % (scan, shape, sc)
        return '| %s | %s | %s to %s | %+.1f | %.2f |' % (name, _pct(v[t + '_med']), _pct(v[t + '_lo']),
                                                         _pct(v[t + '_hi']), v[t + '_pull'], v[t + '_pullsd'])

    lines = [
        '# The scatter peak held under the line: rungs 4 and 5 on synthetic edge scans (#632)',
        '',
        '#632 is the task that puts the ladder of per-element line models into the reader for its next '
        'release (the owner\'s request of 2026-12-13). This page measures rungs 4 and 5, the scatter peak held under '
        'the line (`lss_core/fitcore/scatter.py`, wired into `lss_core.fitcore.elements.fit_elements` as `scatter=\'model\'` and '
        '`\'model_rate\'`), against a known truth on synthetic edge scans. Every number on the page is in '
        '`numbers.csv`, written by `fitstudies/scatter_ladder.py` from the tables beside it.',
        '',
        '**The best case.** The generator (`tests/synthetic/mca.py`) and the scatter model share their physics: the model '
        'is a port of the bench\'s scatter model, which was written to match the generator. So these numbers are what '
        'the method gives when its model is right. The check on real spectra was made on the owner\'s private data '
        'and is described in words in `lss_core/fitcore/scatter.py` ("The port, checked on the real scans"); it is not remade '
        'here.',
        '',
        '## In short',
        '',
        '- **The held scatter.** Fitted below the edge and held above it, the scatter in the line\'s window came '
        'within %.2f %% of the drawn scatter at 95 %% of %d points (median %s, from %s to %s). The points come from '
        'only %d shape fits, one per seed, and share each seed\'s offset (one seed\'s median runs from %s to %s). The '
        'three worst (%s to %s) all lie at beam = edge + %.2f keV, with ordinary sizing fits (deviance per degree of '
        'freedom at most %.2f) and no words; every other point came within %.2f %%. As a share of the line, the '
        'error is within %.2f %% at 95 %% (largest %.2f %%).' % (
            v['held_abs95'], v['held_n'], _pct(v['held_med']), _pct(v['held_lo']), _pct(v['held_hi']),
            v['held_shape_fits'], _pct(v['held_seed_med_lo']), _pct(v['held_seed_med_hi']),
            _pct(v['held_worst3_lo']), _pct(v['held_worst3_hi']), v['held_worst3_de'], v['held_worst3_dev_max'],
            v['held_rest_absmax'], v['held_line_abs95'], v['held_line_max']),
        '- **No scatter held** (rungs 1 to 3 alone) reads the line low on this case: the Gaussian rung by %s '
        '(median, mean pull %+.1f), the tail rung by %s against its own truth (mean pull %+.1f). Without the scatter '
        'held, the fit\'s straight background is its only term for the scatter\'s curved low side under the line.' % (
            _pct(v['plain_gauss_none_med']), v['plain_gauss_none_pull'], _pct(v['plain_tail_none_med']),
            v['plain_tail_none_pull']),
        '- **Rung 4** (the scatter held) on the Gaussian rung reads %s (median, from %s to %s, mean pull %+.1f, pull '
        'SD %.2f); on the tail rung %s (mean pull %+.1f, pull SD %.2f).' % (
            _pct(v['plain_gauss_model_med']), _pct(v['plain_gauss_model_lo']), _pct(v['plain_gauss_model_hi']),
            v['plain_gauss_model_pull'], v['plain_gauss_model_pullsd'], _pct(v['plain_tail_model_med']),
            v['plain_tail_model_pull'], v['plain_tail_model_pullsd']),
        '- **Rung 5** matters only where the rate blurs the scatter. A made-up law blurs the scatter above the edge '
        'by 0.1 to 0.4 Mcps added, each rate meeting every point once over the seeds; the line and background are '
        'drawn as on the plain scan. On the same blurred data, rung 5 less rung 4 is %s of the truth (median, from %s '
        'to %s; farthest from 0 at beam = edge + %.2f keV, median %s). Against rung 4 on the plain scan, rung 4 on the '
        'blurred scan differs by %s (median, from %s to %s; %s at 0.4 Mcps added, %s at the point nearest the edge), '
        'rung 5 by %s (from %s to %s). That pairing has a spread of its own: rung 1 on the two scans differs by %s '
        'to %s, since their scatter is drawn apart. The law here is invented; no measured law ships with the code '
        '(#632\'s caveats).' % (
            _pct(v['d54_med']), _pct(v['d54_lo']), _pct(v['d54_hi']), v['d54_worst_de'],
            _pct(v['d54_de%03d_med' % round(1000 * v['d54_worst_de'])]), _pct(v['pair4_med']), _pct(v['pair4_lo']),
            _pct(v['pair4_hi']), _pct(v['pair4_dr400_med']), _pct(v['pair4_de050_med']), _pct(v['pair5_med']),
            _pct(v['pair5_lo']), _pct(v['pair5_hi']), _pct(v['pair1_lo']), _pct(v['pair1_hi'])),
        '',
        '## SL1: how the held scatter is made, and how close it comes',
        '',
        '![SL1](SL1_held.png)',
        '',
        '**SL1a** is one point above the edge. The scatter\'s shape is fitted once on the sum of the 12 points below '
        'the edge (where there is no line), then at each point above the edge only its sizes (elastic and Compton) '
        'and a shift are fitted, on the sizing window away from the line, with the other lines there fitted beside '
        'it. The shape so sized is held under the line. Here the spectra are sized as drawn; SL2 strips the escapes '
        'first, as `fit_elements` does. **SL1b** scores it: the held scatter over the drawn one in the line\'s window, '
        'every point and seed (a colour per seed, so per shape fit). **SL1c** gives the same error as a share of the '
        'line: about what it moves the line\'s area by, less what the fit\'s free straight background takes up of a '
        'smooth error. **SL1d** blurs the scatter with a rate kernel at 0.05 to 0.4 Mcps added, at two beams (the '
        'generator\'s shape given, so only the kernel differs). At the highest rate rung 4 (no blur held) is %s off '
        'at beam = edge + 0.1 keV (median; %s of the line) and %s at edge + 0.3 keV (%s of the line), where the '
        'scatter under the line is smaller; rung 5 (the true kernel held) is %s and %s (%s and %s of the line).' % (
            _pct(v['rate4_top_de100_med']), _pct(v['rate4_top_de100_line']), _pct(v['rate4_top_de300_med']),
            _pct(v['rate4_top_de300_line']), _pct(v['rate5_top_de100_med']), _pct(v['rate5_top_de300_med']),
            _pct(v['rate5_top_de100_line']), _pct(v['rate5_top_de300_line'])),
        '',
        'The shape fits: %d of %d ok, the angle within %.2f degrees of the drawn 95, the noise within %.1f eV of '
        'the drawn 120 eV, %.0f s each (median). The sizing fit\'s deviance per degree of freedom: median %.2f. '
        'Words from `held_scatter`: %d points of %d. Largest shift fitted (none drawn): %.1f eV.' % (
            v['shape_ok'], v['seeds'], v['shape_angle_dev'], v['shape_noise_dev'], v['shape_fit_s'],
            v['held_fitdev_med'], v['held_flagged'], v['held_n'], v['held_shift_abs_max']),
        '',
        '## SL2: the line\'s area by rung',
        '',
        '![SL2](SL2_ladder.png)',
        '',
        'Three detector elements of different noise, 4 points below the edge and 6 above, fitted by `fit_elements` as '
        'the reader will run it (the Si escapes stripped at Reed\'s fraction first, its default; the scatter\'s shapes '
        'fitted from each element\'s below-edge sum). The truth is the '
        'line\'s Kalpha photopeak; for the tail rung, the photopeak with the line\'s own low tail (%.2f %% of the '
        'photopeak here), which that rung counts in its area.' % v['tail_share'],
        '',
        '| rung | area / truth - 1, median | lowest to highest | mean pull | pull SD |',
        '|---|---|---|---|---|',
        row('plain', 'gauss', 'none', '1: Gaussian, no scatter held'),
        row('plain', 'gstep', 'none', '2: Gaussian + step, no scatter held'),
        row('plain', 'tail', 'none', '3: tail, no scatter held'),
        row('plain', 'gauss', 'model', '1 + 4: Gaussian, the scatter held'),
        row('plain', 'gstep', 'model', '2 + 4: Gaussian + step, the scatter held'),
        row('plain', 'tail', 'model', '3 + 4: tail, the scatter held'),
        '',
        'With the scatter held, the Gaussian rung reads %s above the photopeak (median), between the photopeak and '
        'the photopeak with the line\'s own low tail (%.2f %% above it): it seems to take part of that tail into its '
        'area, where the tail rung counts all of it (a reading of these numbers; no scan here was drawn without the '
        'tail). Rung 2\'s step (its height below the line per keV, as a share of the line\'s area), fitted on the '
        'sums, came out at most %.2g per keV with no scatter held, so there rung 2 reads as rung 1 (areas within '
        '%.2g %%); with the scatter held it came out up to %.2g per keV, and rung 2 + 4 reads within %.2f %% of rung '
        '1 + 4. The generator\'s shelf, %.1f %% of the line spread flat from zero to the line, is %.1g per keV, so '
        'that step takes up something else, not separated here.' % (
            _pct(v['plain_gauss_model_med']), v['tail_share'], v['gstep_none_step_max'], v['gstep_none_vs_gauss'],
            v['gstep_model_step_max'], v['gstep_model_vs_gauss'], 100 * DET['shelf'], DET['shelf'] / LINE),
        '',
        'The blurred scan (the scatter above the edge blurred by 0.1 to 0.4 Mcps added, each rate at every point '
        'once over the seeds, the line not blurred; **SL2b** and **SL2c** show each point against the plain scan\'s '
        'rung 4, the same line and background drawn, by rate and by the beam\'s distance from the edge):',
        '',
        '| rung | area / truth - 1, median | lowest to highest | mean pull | pull SD |',
        '|---|---|---|---|---|',
        row('blurred', 'gauss', 'none', '1: no scatter held'),
        row('blurred', 'gauss', 'model', '1 + 4: the scatter held, no blur'),
        row('blurred', 'gauss', 'model_rate', '1 + 5: the scatter held, the true law'),
        '',
        'Rung 4 on the blurred scan less rung 4 on the plain scan, median by rate added: %s.' % ', '.join(
            '%s at %.2f Mcps' % (_pct(v['pair4_dr%03d_med' % round(1000 * d)]), d) for d in RATE_ABOVE) +
        ' By the beam\'s distance from the edge: %s.' % ', '.join(
            '%s at edge + %.2f keV' % (_pct(v['pair4_de%03d_med' % round(1000 * d)]), d) for d in LADDER_ABOVE),
        '',
        'Fit time per scan of 10 points and 3 elements (median): rung 1 %.0f s, rung 1 + 4 %.0f s (with the shape '
        'fits), the gstep and tail rungs + 4 %.0f and %.0f s (shapes given).' % (
            v['plain_gauss_none_sec'], v['plain_gauss_model_sec'], v['plain_gstep_model_sec'],
            v['plain_tail_model_sec']),
        '',
        '## What this does not test',
        '',
        '- **A wrong model.** The generator and the model share their physics (above). On real spectra the fixed '
        'list of other lines in the sizing window, the Si escape and the peak\'s own rate shift each move the held '
        'scatter (`lss_core/fitcore/scatter.py`\'s caveats).',
        '- **A real rate law.** SL1d, SL2b and SL2c use an invented law; only the scatter is blurred, not the line.',
        '- **The held scatter\'s own error.** It is held as a fixed term, so the line\'s stated error leaves it out. '
        'Here, where the model is right, the pull SD with the scatter held is %.2f (Gaussian) and %.2f (tail); on '
        'real spectra a wrong model\'s error has no error bar at all.' % (v['plain_gauss_model_pullsd'],
                                                                         v['plain_tail_model_pullsd']),
        '- **A series at one beam energy.** Every scan here steps the beam across the edge.',
        '- **Other lines in the sizing window.** None are drawn besides the line\'s own Kbeta; '
        '`ElementsOptions.scatter_lines` names them on real data.',
        '',
        '## Remake',
        '',
        '    python -m fitstudies.scatter_ladder run --out docs/studies/scatter_ladder    # %s' % run,
        '    python -m fitstudies.scatter_ladder figures --out docs/studies/scatter_ladder',
        '',
    ]
    with open(os.path.join(out, 'summary.md'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(lines))


def cmd_figures(a):
    N = summarise(a.out)
    write_numbers(a.out, N)
    figures(a.out)
    write_page(a.out, N)
    print('wrote the figures, numbers.csv and summary.md in %s' % a.out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--out', default=OUT)
    r.add_argument('--seeds', type=int, default=6)
    r.add_argument('--jobs', type=int, default=9)
    f = sub.add_parser('figures')
    f.add_argument('--out', default=OUT)
    a = p.parse_args(argv)
    {'run': cmd_run, 'figures': cmd_figures}[a.cmd](a)


if __name__ == '__main__':
    main(sys.argv[1:])
