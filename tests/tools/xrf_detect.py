"""The detection limit (fitbench phase 5, task 2): how often each method finds a weak line, and whether the
p-values its errors imply are honest, on spectra with no line and with a few photons of one.

    python tests/tools/xrf_detect.py --out OUT --bench synthetic|blanks [--methods a,b] [--replicates 20]
        [--jobs J] [--conditions a,b] [--blanks E10-k,...] [--backgrounds 1000,3000]

Run from the repository root, in the shootout's environment for the libraries (the reader's own methods need
only numpy and scipy). Every method is run through ``xrf_tune.run_method``, so every grid id works
(``p1p3``, ``p1p3+credible``, ``template:win=2/series=1``, ``bayes:win=2/series=1/width=detector``, ...). The
fits are told what they are told on the other benches; only the spectra change.

**The spectra.** A *condition* here is one scatter and one line: on the synthetic bench a condition of
``xrf_shootout`` (``CONDITIONS``) with its line scaled to the photons asked for, the excitation scatter
unchanged; on the blanks bench a clean real blank of ``xrf_blanks`` thinned to ``--backgrounds`` counts in the
line's box (``xrf_blanks.BlankCond``), its own measured detector, the line injected as there. Each condition is
drawn at no line and at ``PHOTONS`` (10, 30, 100 and 300 photons of the line's family), each a series of 10
spectra per replicate. The levels of one replicate share the scatter's draw (the bare spectra), and only the
line's photons are added on top (a Poisson draw of the line alone): the sum is a Poisson draw of scatter plus
line, and power compares the levels on the same scatter.

**From each method's estimates and errors**, per spectrum, z = estimate / error:

- **under no line**, the stated p-value is 1 - Phi(z), one-sided. ``false_alarm_05`` and ``false_alarm_01``:
  the fraction of bare spectra with p < 0.05 and p < 0.01 (honest p-values give 0.05 and 0.01).
  ``ks_distance``: the Kolmogorov-Smirnov distance of the p-values from uniform, and ``ks_distance_se`` its
  standard error by the bootstrap over the replicates (``ks_bootstrap_se``: ``BOOTSTRAP`` (200) resamples of the
  whole series, drawn with replacement, from the tool's own seed ``BOOT_SEED``; a series' spectra share their
  fit, so the series is the unit drawn). ``z_mean`` and ``z_sd``: of
  the finite z (0 and 1 for an unbiased estimate with honest Gaussian errors). These read each estimate as
  unbounded with Gaussian errors: a method whose estimate is bounded at 0 (the Bayesian fit's posterior) has few
  false alarms and p-values far from uniform by construction, so they do not judge it fairly; the power at the
  empirical threshold (below) does;
- **detection power** at each level, two ways: ``power_stated_N``, z > 1.645 (the stated 5 % threshold);
  ``power_empirical_N``, z above the threshold at which that condition's bare spectra give at most 5 % false
  alarms (``z_threshold``: the ceil(0.95 n)-th smallest bare z). The second is the fair comparison when a
  method's p-values are not calibrated;
- **refusals and failures are non-detections** (spec section 5), never dropped: a spectrum with no finite
  estimate, or no finite positive error, has p = 1 and z = -inf. They count in every fraction and in the KS
  distance, and are counted (``failed``, ``failed_N``). A method that gives no number on more than 95 % of the
  bare spectra has ``z_threshold`` -inf: at the empirical threshold any number it gives is a detection (its
  refusal is its test, and it gives at most 5 % false alarms by it).

z is the same before and after the calibration on the clean twin (estimate and error are both divided by k), so
no twin is fitted here. Each fraction has its standard error (``_se``) over the replicates' own fractions:
the spectra of one series share their fit, so they are not independent draws. The empirical power's error is
conditional on the empirical threshold (the threshold's own noise, from the same bare spectra, is not in it).
``replicates``: the replicates behind the bare spectra (the independent draws the KS distance's bootstrap
resamples).

**Seeds.** The committed seed rules: each condition is seeded by its place ci in the full design (so a slice
draws what the full run draws): on the synthetic bench the shootout's (``xrf_shootout.condition_index``), on the
blanks this tool's (every clean blank, its lines, the backgrounds 1000 and 3000, in ``xrf_blanks``' order; other
blanks and backgrounds after). Its own stream ``STREAM`` is in the second place of the seed:

- the scatter (the bare series): ``default_rng([SEED, STREAM[bench], ci, rep])``;
- the line at level i (1-4, ``PHOTONS``' order): ``default_rng([SEED, STREAM[bench], ci, rep, i])``;

``SEED`` is ``xrf_shootout.SEED`` on the synthetic bench and ``xrf_blanks.SEED`` on the blanks (both 20261125
as committed; ``xrf_tune`` sets them). ``STREAM`` (5200 synthetic, 5201 blanks) is never a condition index of
the shootout (``[SEED, ci, rep]``) or of the blanks (``[SEED, 13, ci, rep]``), nor the template's offset
(1 000 000), so no draw here is one of theirs. The template fit's measured blank is the one those benches give
the same condition and replicate (``xrf_template_source``: each replicate is fitted inside ``replicate(rep)``).

Outputs: ``detect_scores.csv`` (one row per condition and method), ``conditions.csv``, ``log.txt`` (with the
seconds per spectrum of each method). All synthetic lines; the blanks are the committed public ones.
"""
import os

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')

import argparse
import contextlib
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'tests'))
sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))

import xrf_shootout as xs                   # noqa: E402
import xrf_tune as xt                       # noqa: E402  (its run_method knows every grid id)
import xrf_blanks as xb                     # noqa: E402
import xrf_template_source as ts            # noqa: E402

PHOTONS = (10, 30, 100, 300)                # the line's family photons at the injected levels
CONDITIONS = ('smooth', 'hard', 'hard_low', 'measured')     # the synthetic bench: one line, its scatter
STREAM = {'synthetic': 5200, 'blanks': 5201}
STATED_Z = 1.6448536269514722               # 1 - Phi(z) = 0.05
DEFAULT_METHODS = ('p1', 'p1p3', 'p1p2p3', 'p1p3+credible')
SERIES = 10                                 # spectra per replicate (the benches' series)
BOOTSTRAP = 200                             # resamples of the replicates for the KS distance's standard error
BOOT_SEED = 5202                            # their seed: default_rng([BOOT_SEED]), the same for every row


class Group:
    """One condition: the scatter and the line, at no line and at each of ``PHOTONS``. ``levels[N]`` is
    (the condition the methods are told, the expected spectrum they are given, the line's expected counts
    alone); ``bare(rng)`` draws one spectrum of the scatter alone."""

    def __init__(self, name, bench, levels, info, mean=None, counts=None, p=None):
        self.name, self.bench, self.levels, self.info = name, bench, levels, info
        self.mean, self.counts, self.p = mean, counts, p      # synthetic: the scatter's mean; blanks: thinning

    def bare(self, rng):
        if self.bench == 'synthetic':
            return rng.poisson(self.mean).astype(float)
        return rng.binomial(self.counts, self.p).astype(float)


def synthetic_group(name):
    """The shootout's condition ``name`` with its line at each level. The methods are told the condition
    itself, so its template (``xrf_template_source``) is the shootout's for that condition."""
    c = xs.conditions()[name]
    s0 = c.spectrum(scale_line=0.0)
    mu0 = s0.expected.copy()
    levels = {0: (c, s0, None)}
    for n in PHOTONS:
        s = c.spectrum(scale_line=n / c.lines[c.target])
        levels[n] = (c, s, np.clip(s.expected - mu0, 0.0, None))
    info = dict(condition=name, bench='synthetic', base=name, target=c.target, beam_kev=c.beam.energy,
                line_kev=c.line, fwhm_kev=c.fwhm, elastic=c.elastic, box_bare_counts=float(
                    mu0[(s0.energy >= c.box_range()[0]) & (s0.energy <= c.box_range()[1])].sum()))
    return Group(name, 'synthetic', levels, info, mean=mu0)


def blank_group(blank, target, background):
    """``xrf_blanks``' blank thinned to ``background`` box counts, the line injected at each level."""
    b0 = xb.BlankCond(blank, target, background, 0.0)
    levels = {0: (b0.cond, b0.spectra(), None)}
    for n in PHOTONS:
        bc = xb.BlankCond(blank, target, background, n / background)
        s = bc.spectra()
        levels[n] = (bc.cond, s, s.expected)
    counts, p = blank['counts'].astype(np.int64), b0.p
    name = '%s|%s|%d' % (blank['id'], target, background)
    info = dict(condition=name, bench='blanks', base=blank['id'], target=target, beam_kev=blank['beam'],
                line_kev=b0.cond.line, fwhm_kev=b0.cond.fwhm, readout=blank['readout'], background=background,
                p=p, box_counts_full=b0.box_counts)
    return Group(name, 'blanks', levels, info, counts=counts, p=p)


def blank_names(blanks, backgrounds):
    """[(blank id, target, background, name)] in the design's order."""
    out = []
    for bid in blanks:
        b = xb.load_blank(os.path.join(xb.BLANKS, bid + '.csv'))
        for t in xb.TARGETS[b['beam']]:
            for bg in backgrounds:
                out.append((bid, t, bg, '%s|%s|%d' % (bid, t, bg)))
    return out


def design(bench, names=None, blanks=xb.CLEAN, backgrounds=xb.BACKGROUND):
    """{name: Group} of the asked-for slice, and {name: ci}, each condition's place in the full design (its
    seed), so a slice draws the same spectra as the full run."""
    if bench == 'synthetic':
        want = names or CONDITIONS
        return {n: synthetic_group(n) for n in want}, {n: xs.condition_index(n) for n in want}
    extra = tuple(b for b in blanks if b not in xb.CLEAN)
    full = [x[3] for x in blank_names(xb.CLEAN + extra, xb.BACKGROUND)]
    full += [x[3] for x in blank_names(xb.CLEAN + extra, backgrounds) if x[3] not in full]
    loaded, groups = {}, {}
    for bid, t, bg, name in blank_names(blanks, backgrounds):
        if bid not in loaded:
            loaded[bid] = xb.load_blank(os.path.join(xb.BLANKS, bid + '.csv'))
        groups[name] = blank_group(loaded[bid], t, bg)
    return groups, {n: full.index(n) for n in groups}


def _seed(bench):
    return xs.SEED if bench == 'synthetic' else xb.SEED


def _by_replicate(methods):
    return any(str(m).startswith(xt._BY_REPLICATE) for m in methods)


def draw(g, ci, rep, seed=None):
    """{level: [counts per spectrum]} of replicate ``rep``: the bare series, and the line added to it."""
    seed = _seed(g.bench) if seed is None else seed
    rng = np.random.default_rng([seed, STREAM[g.bench], ci, rep])
    bare = [g.bare(rng) for _ in range(SERIES)]
    out = {0: bare}
    for i, n in enumerate(PHOTONS, 1):
        lr = np.random.default_rng([seed, STREAM[g.bench], ci, rep, i])
        mu = g.levels[n][2]
        out[n] = [b + lr.poisson(mu) for b in bare]
    return out


def run_group(args):
    """Every level and method of ``reps`` replicates of one condition. Rows (name, photons, rep, spectrum,
    method, estimate, error, seconds per spectrum)."""
    xs._quiet()
    name, g, methods, reps, ci, seed = args
    rows = []
    for rep in reps:
        counts = draw(g, ci, rep, seed)
        ctx = ts.replicate(rep) if _by_replicate(methods) else contextlib.nullcontext()
        # a recommender among the methods: its log's condition and replicate, and each method it runs calibrated on
        # the condition's clean twin (the same at every level)
        with ctx, xt.recommend_context(name, g.levels[0][0], rep, methods):
            for n in (0,) + PHOTONS:
                cond, spec = g.levels[n][:2]
                for m in methods:
                    t0 = time.time()
                    try:
                        r = list(xt.run_method(m, cond, [spec] * SERIES, counts[n]))
                    except Exception:
                        r = [None] * SERIES
                    if len(r) != SERIES:
                        r = [None] * SERIES
                    dt = (time.time() - t0) / SERIES
                    for k, v in enumerate(r):
                        rows.append((name, n, rep, k, m, None if v is None else v[0], None if v is None else v[1],
                                     dt))
    return rows


# ---- the scores -------------------------------------------------------------------------------------------------

def zscore(est, err):
    """estimate / error, or None (a non-detection) without a finite estimate and a finite, positive error."""
    try:
        e, s = float(est), float(err)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(e) and math.isfinite(s) and s > 0):
        return None
    return e / s


def p_value(z):
    """The stated one-sided p-value 1 - Phi(z); 1 for a non-detection (None)."""
    return 1.0 if z is None else 0.5 * math.erfc(z / math.sqrt(2.0))


def ks_uniform(p):
    """The Kolmogorov-Smirnov distance of the values ``p`` from the uniform distribution on [0, 1]."""
    p = np.sort(np.asarray(p, float))
    n = len(p)
    if not n:
        return math.nan
    i = np.arange(1, n + 1)
    return float(max(np.max(i / n - p), np.max(p - (i - 1) / n)))


def ks_bootstrap_se(p, reps, resamples=BOOTSTRAP, seed=BOOT_SEED):
    """The KS distance's standard error over the replicates: ``resamples`` draws, with replacement, of as many
    whole replicates (each its series' p-values) as there are, the SD (ddof 1) of their KS distances; NaN with
    fewer than 2 replicates. Its own generator, ``default_rng([seed])``, so every row and run draws the same
    resamples of the replicates' order (sorted ids)."""
    if reps is None:
        return math.nan
    per = {}
    for r, v in zip(reps, p):
        per.setdefault(r, []).append(v)
    if len(per) < 2:
        return math.nan
    groups = [np.asarray(per[r], float) for r in sorted(per)]
    rng = np.random.default_rng([seed])
    ks = [ks_uniform(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]))
          for _ in range(resamples)]
    return float(np.std(ks, ddof=1))


def threshold(z0, alarm=0.05):
    """The empirical threshold: the ceil((1 - alarm) n)-th smallest bare z (failures at -inf), so that z above
    it is at most ``alarm`` of the bare spectra."""
    z = np.sort([-math.inf if v is None else v for v in z0])
    if not len(z):
        return math.nan
    k = max(1, int(math.ceil((1.0 - alarm) * len(z) - 1e-9)))
    return float(z[k - 1])


def _frac(hits, reps=None):
    """The fraction of ``hits`` (booleans) and its standard error. With ``reps`` (each hit's replicate) the error
    is over the replicates' own fractions: the spectra of one series share their fit (a refusal takes the whole
    series), so they are not independent. Without, or with fewer than 2 replicates, the binomial error."""
    h = np.asarray(hits, float)
    n = len(h)
    if not n:
        return math.nan, math.nan
    f = float(h.mean())
    if reps is not None and len(set(reps)) >= 2:
        per = {}
        for r, v in zip(reps, h):
            per.setdefault(r, []).append(v)
        fr = np.array([np.mean(v) for v in per.values()])
        return f, float(fr.std(ddof=1) / math.sqrt(len(fr)))
    return f, math.sqrt(f * (1 - f) / n)


def score_one(z0, zs, reps0=None, reps=None):
    """One condition and method: ``z0`` the bare spectra's z (None: a non-detection), ``zs`` {photons: z list};
    ``reps0`` and ``reps`` ({photons: list}) the replicate of each, for the standard errors (``_frac``)."""
    reps = reps or {}
    n0 = len(z0)
    p = [p_value(z) for z in z0]
    fin = np.array([z for z in z0 if z is not None], float)
    r = dict(n=n0, failed=n0 - len(fin), replicates=len(set(reps0)) if reps0 is not None else None)
    for a, key in ((0.05, 'false_alarm_05'), (0.01, 'false_alarm_01')):
        f, se = _frac([v < a for v in p], reps0)
        r[key], r[key + '_se'] = f, se
    r['ks_distance'] = ks_uniform(p)
    r['ks_distance_se'] = ks_bootstrap_se(p, reps0)
    r['z_mean'] = float(fin.mean()) if len(fin) else math.nan
    r['z_sd'] = float(fin.std(ddof=1)) if len(fin) > 1 else math.nan
    thr = threshold(z0)
    r['z_threshold'] = thr
    for n in PHOTONS:
        z = zs.get(n, [])
        r['n_%d' % n] = len(z)
        r['failed_%d' % n] = sum(v is None for v in z)
        f, se = _frac([v is not None and v > STATED_Z for v in z], reps.get(n))
        r['power_stated_%d' % n], r['power_stated_%d_se' % n] = f, se
        f, se = _frac([v is not None and v > thr for v in z], reps.get(n))
        r['power_empirical_%d' % n], r['power_empirical_%d_se' % n] = f, se
    return r


def score(rows, groups, methods):
    """detect_scores.csv's rows: one per condition and method (the design's order)."""
    by = {}
    for name, n, rep, k, m, est, err, _ in rows:
        by.setdefault((name, m), {}).setdefault(n, []).append(((rep, k), zscore(est, err)))
    out = []
    for name, g in groups.items():
        for m in methods:
            lv = by.get((name, m))
            if not lv or 0 not in lv:
                continue
            zs = {n: [z for _, z in sorted(v)] for n, v in lv.items()}
            rs = {n: [key[0] for key, _ in sorted(v)] for n, v in lv.items()}
            r = dict(condition=name, bench=g.bench, base=g.info['base'], target=g.info['target'], method=m)
            if g.bench == 'blanks':
                r['background'] = g.info['background']
            r.update(score_one(zs[0], zs, rs[0], rs))
            out.append(r)
    return out


def seconds(rows, methods):
    t = {}
    for *_, m, est, err, dt in rows:
        t.setdefault(m, []).append(dt)
    return {m: float(np.mean(t[m])) for m in methods if m in t}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True)
    ap.add_argument('--bench', default='synthetic', choices=('synthetic', 'blanks'))
    ap.add_argument('--methods', default=','.join(DEFAULT_METHODS), help='comma-separated method ids (any grid id)')
    ap.add_argument('--replicates', type=int, default=20, help='series of 10 spectra per condition and level')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) - 2), help='1: in this process')
    ap.add_argument('--chunk', type=int, default=5, help='replicates per task')
    ap.add_argument('--conditions', default=None,
                    help='synthetic bench: comma-separated shootout conditions (default: %s)' % ','.join(CONDITIONS))
    ap.add_argument('--blanks', default=None, help='blanks bench: comma-separated blank ids (default: the ten clean)')
    ap.add_argument('--backgrounds', default=None,
                    help='blanks bench: box counts of the thinned blank, comma separated (default: %s)'
                    % ','.join(str(b) for b in xb.BACKGROUND))
    a = ap.parse_args(argv)
    if a.bench == 'synthetic' and (a.blanks or a.backgrounds):
        ap.error('--blanks and --backgrounds are for --bench blanks')
    if a.bench == 'blanks' and a.conditions:
        ap.error('--conditions is for --bench synthetic')
    os.makedirs(a.out, exist_ok=True)
    methods, notes = xt.available(a.methods.split(','))
    if a.bench == 'synthetic':
        groups, cis = design('synthetic', a.conditions.split(',') if a.conditions else None)
    else:
        groups, cis = design('blanks', blanks=tuple(a.blanks.split(',')) if a.blanks else xb.CLEAN,
                             backgrounds=tuple(int(b) for b in a.backgrounds.split(',')) if a.backgrounds
                             else xb.BACKGROUND)
    seed = _seed(a.bench)
    log = open(os.path.join(a.out, 'log.txt'), 'w', encoding='utf-8', newline='\n')

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')
        log.flush()
    say('xrf_detect %s: bench %s, %d conditions, levels 0,%s photons, methods %s, %d replicates of %d, seed %d '
        'stream %d, %d jobs' % (time.strftime('%Y-%m-%d %H:%M:%S'), a.bench, len(groups),
                                ','.join(str(n) for n in PHOTONS), ','.join(methods), a.replicates, SERIES, seed,
                                STREAM[a.bench], a.jobs))
    for n in notes:
        say(n)
    t0 = time.time()
    tasks = [(name, g, methods, range(s, min(s + a.chunk, a.replicates)), cis[name], seed)
             for name, g in groups.items() for s in range(0, a.replicates, a.chunk)]
    rows = []
    if a.jobs <= 1:
        for i, t in enumerate(tasks, 1):
            rows += run_group(t)
            say('%d/%d tasks, %.0f s' % (i, len(tasks), time.time() - t0))
    else:
        with ProcessPoolExecutor(a.jobs) as ex:
            futs = [ex.submit(run_group, t) for t in tasks]
            for i, f in enumerate(as_completed(futs), 1):
                rows += f.result()
                if i % max(1, len(futs) // 20) == 0:
                    say('%d/%d tasks, %.0f s' % (i, len(futs), time.time() - t0))
    crow = []
    for name, g in groups.items():
        r = dict(g.info)
        r.update(seed_index=cis[name], photons='0/' + '/'.join(str(n) for n in PHOTONS), series=SERIES)
        crow.append(r)
    xs.write_csv(os.path.join(a.out, 'conditions.csv'), crow)
    xs.write_csv(os.path.join(a.out, 'detect_scores.csv'), score(rows, groups, methods))
    for m, s in seconds(rows, methods).items():
        say('%s: %.4f s per spectrum' % (m, s))
    say('done in %.0f s' % (time.time() - t0))
    log.close()


if __name__ == '__main__':
    main()
