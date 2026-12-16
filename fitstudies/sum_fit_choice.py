"""The sum fit's choice of minimum (#441 and #446): the grid and the line test, measured on public data.

The owner's rule of 2026-12-04, chosen on 2026-12-05 over the grid alone, measured before and after (and the grid
alone beside) on public and synthetic data only, and the study's figures (``docs/studies/sum_fit_choice/``).

    python -m fitstudies.sum_fit_choice run --out DIR [--fitcore REV] [--extra] [--no-line-test] [--blank-dir DIR]
        [--parts synthetic,noline,blanks] [--jobs 12]
    python -m fitstudies.sum_fit_choice compare DIR_A DIR_B
    python -m fitstudies.sum_fit_choice report --before DIR --after DIR [--grid-only DIR] [--kernels A=DIR,B=DIR,...]
    python -m fitstudies.sum_fit_choice figures

Run from the repository root, in the fitting environment. ``run`` takes 2 to 3 minutes on 12 processes alone, about
10 with ``--extra``.

**What is run.** Fit lines (``lss_core.fitcore.fluorescence.fit_line_series``) on every series as the reader runs it: the box
of ±2 detector widths around the line asked for, a quadratic background, Poisson weights, the defaults otherwise
(XeRay's fits beside are left out, ``--xeray`` keeps them: with a line energy given they do not change the reader's
fit; the limits beside a fallback are left out: they do not change its number). ``--fitcore REV`` runs the fitcore of
a git revision instead of the working tree's (``git archive`` into a temporary folder, first on the workers' path):
``BEFORE_REV`` is the page's before: 60389e1e, the reader's commit whose ``lss_core/fitcore`` is xrf-fitbench
0e8e5f1's fit code file for file (its main before the rule, where the committed before runs were made, #648). ``--no-line-test`` runs the grid alone (``LINE_DELTA_CHI2`` set to −inf in the workers; refused for a fitcore without the line test).

**The three sets.**

- ``synthetic``: #446's (C102's) set: Cu Kα at 8.05 keV, a Gaussian line 1.4 × and 1.0 × the detector's
  width (``fluorescence.detector_fwhm``, noise 0.12 keV), 600, 1500 and 6000 counts per spectrum, on #407's curved
  background (200 counts per 0.01 keV channel at the line, twice that 0.4 keV away), series of 10 spectra, 200
  series per row, seeds ``[420, 4, rep]``.
- ``noline``: no line, 120 series of 10 on that curved background (seeds ``[4072, 0, rep]``, those of #407's tests)
  and 120 on a flat one (200 counts per channel, seeds ``[4072, 1, rep]``).
- ``blanks``: the ten clean public real blanks (``fitstudies.xrf_blanks``: thinned to 1000 or 3000 counts in the box, a
  synthetic line family of 0, 0.1, 0.3, 1 or 3 times those counts added), every condition (240), 3 series of 10 each
  (720 series), drawn as the shootout draws them (seeds ``[xrf_blanks.SEED, 13, condition index, rep]``), the
  detector's noise the blank's. The truth is the photons times the estimator's own factor on the clean twin (the
  same line, noise-free, on a flat count: the free-width fit's where the sum's line is used, the fixed-shape fit's
  where the series falls back), as in LSS_Reader2's ``tests/tools/xrf_escape_limits.py``.

**What is kept** (``series.csv`` and ``spectra.csv`` in ``--out``): per series, whether it fell back and why, the
sum's line (centre, FWHM, χ²/dof), ``delta_chi2`` (how much the sum's line lowers the sum's χ² against the line at
the detector's width at the asked energy, the rule's test; None before the rule), the mean reading over its truth
less 1, and the pulls (reading − truth) / error, the error with and without the width's error (#420, ``width_err``)
added in quadrature; per spectrum, every number written exactly (``repr``), so that two runs compare bit for bit
(``compare``). ``run`` also records the OpenBLAS core the run used (``OPENBLAS_CORETYPE`` chooses it; ``blas.txt``).
``--extra`` adds the study's columns (the code after the rule only): the sum's free-width line as found before any
test (``free_*``), its χ² drop against the background alone (``dchi2_bg``, the alternative's test) and against the
detector-width line (``dchi2_det``, the rule's), and the readings of the free fit and of the fallback forced
(``free_*``, ``fb_*``), from which ``alternative`` makes the alternative rule's reading without running it.

``report`` merges a before and an after run (and with ``--grid-only`` a run of the grid alone) into
``docs/studies/sum_fit_choice/series.csv`` and prints the tables of the study's page; ``--kernels`` adds
``kernels.csv`` (each run against the first of its name, bit for bit). It refuses a run under ``private/`` (a
private blank set's, ``run --blank-dir``: its blanks' names and readings stay private), a grid-alone run not made
with ``--no-line-test``, and runs whose series differ. ``figures`` remakes
every figure of the page from those files and one synthetic series, and writes ``numbers.csv`` (every value drawn).
"""
import os
import sys

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):    # one BLAS thread per worker
    os.environ.setdefault(_v, '1')
if os.environ.get('SUM_FIT_CHOICE_FITCORE'):        # a revision's fitcore, first on the path (``--fitcore``)
    sys.path.insert(0, os.environ['SUM_FIT_CHOICE_FITCORE'])

import argparse                                  # noqa: E402
import csv                                       # noqa: E402
import hashlib                                   # noqa: E402
import math                                      # noqa: E402
import shutil                                    # noqa: E402
import subprocess                                # noqa: E402
import tarfile                                   # noqa: E402
import tempfile                                  # noqa: E402
import time                                      # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402

import numpy as np                               # noqa: E402

STUDY = os.path.join('docs', 'studies', 'sum_fit_choice')
LINE = 8.05                                      # keV: Cu Kα
E_AXIS = np.round(np.arange(7.0, 9.1, 0.01), 10)  # keV: 0.01 keV channels
STEP = 0.01
WIDTHS = (1.4, 1.0)                              # × the detector's width
COUNTS = (600, 1500, 6000)                       # the line's counts per spectrum
SYNTH_REPS = 200
NOLINE_REPS = 120
BLANK_REPS = 3
BEFORE_REV = '60389e1e'                         # the page's before: xrf-fitbench 0e8e5f1's fit code in the reader


# ---- the data -------------------------------------------------------------------------------------------------------

def curved(rng, area, n=10, bg=200.0, curve=1.0, wide=1.0):
    """``n`` spectra (energy, counts, σ) of a Gaussian line of ``area`` counts at LINE, ``wide`` × the detector's
    width there, on a background of ``bg`` counts per channel at LINE curved by ``curve`` over ±0.4 keV (#407's;
    ``curve`` 0: flat). The same as LSS_Reader2's ``tests/test_fluorescence_width_err.py::_curved``."""
    from lss_core.fitcore import fluorescence as fluo
    sd = wide * fluo.detector_fwhm(LINE) / (2 * np.sqrt(2 * np.log(2)))
    lam = bg * (1 + curve * ((E_AXIS - LINE) / 0.4) ** 2) + \
        area * STEP * np.exp(-0.5 * ((E_AXIS - LINE) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    return [np.column_stack([E_AXIS, y, np.sqrt(np.maximum(y, 1))]) for y in (rng.poisson(lam).astype(float)
                                                                            for _ in range(n))]


def box_options():
    """Fit lines' box: ±2 detector widths around LINE, a quadratic background, one line there."""
    from lss_core.fitcore import fluorescence as fluo, peaks
    fw = fluo.detector_fwhm(LINE)
    return peaks.FitOptions(background='quadratic', n_peaks=1, centres=(LINE,), x_range=(LINE - 2 * fw, LINE + 2 * fw))


def synthetic_cases():
    """[(part, case, rep, args)] of the synthetic sets."""
    out = []
    for wide in WIDTHS:
        for area in COUNTS:
            out += [('synthetic', 'w%g_n%d' % (wide, area), rep, dict(area=area, wide=wide, curve=1.0,
                                                                     seed=[420, 4, rep])) for rep in range(SYNTH_REPS)]
    for name, curve, k in (('curved', 1.0, 0), ('flat', 0.0, 1)):
        out += [('noline', name, rep, dict(area=0, wide=1.0, curve=curve, seed=[4072, k, rep]))
                for rep in range(NOLINE_REPS)]
    return out


def blank_cases():
    from fitstudies import xrf_blanks as xb
    return [('blanks', name, rep, dict(name=name)) for name in xb.design() for rep in range(BLANK_REPS)]


# ---- one series ---------------------------------------------------------------------------------------------------

_BLANKS = {}


def _no_xeray(*a, **k):
    from lss_core.fitcore import fluorescence as fluo
    nan = float('nan')
    return fluo.XeRayFit(nan, nan, nan, nan, nan, nan, (nan, nan), False, 'not run (sum_fit_choice)', nan)


def _blank(name):
    """(BlankCond, its spectrum, its options, its factors {fit, fallback}) of a blank condition, cached."""
    if name not in _BLANKS:
        import dataclasses
        from fitstudies import xrf_blanks as xb, xrf_shootout as xs
        from lss_core.fitcore import fluorescence as fluo, peaks
        bc = xb.design((name.split('|')[0],))[name]
        spec = bc.spectra()
        o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(bc.cond.line,),
                             x_range=bc.cond.box_range())
        noise = bc.cond.detector.noise
        tw = bc.cond.twin().spectrum()
        twin = [xs._normalise(tw.expected.copy(), tw.calib) for _ in range(3)]
        fw = fluo.detector_fwhm(bc.cond.line, noise)
        k = {}
        for kind, oo in (('fit', o), ('fallback', dataclasses.replace(o, fwhm=fw, fix_centres=True))):
            b = fluo.fit_line_series(twin, oo, noise_kev=noise, credible=False, limits_when_refused=False,
                                     noise_set=True)
            k[kind] = b['each'][0].peaks[b['j']].area / xs.TWIN_PHOTONS if b['each'] else float('nan')
        _BLANKS[name] = (bc, spec, o, k)
    return _BLANKS[name]


def run_series(case):
    """One series through Fit lines: (series row, [spectrum rows])."""
    part, name, rep, a = case
    from lss_core.fitcore import fluorescence as fluo
    if part == 'blanks':
        from fitstudies import xrf_blanks as xb, xrf_shootout as xs
        bc, spec, o, k = _blank(name)
        rng = np.random.default_rng([xb.SEED, 13, xb.condition_index(name), rep])
        data = [xs._normalise(bc.draw(spec, rng), spec.calib) for _ in range(bc.cond.series)]
        photons = xb.mm.family_photons(spec, bc.cond.target) if bc.photons > 0 else 0.0
        kw = dict(noise_kev=bc.cond.detector.noise)
    else:
        data = curved(np.random.default_rng(a['seed']), a['area'], wide=a['wide'], curve=a['curve'])
        o, k, photons, kw = box_options(), {'fit': STEP, 'fallback': STEP}, float(a['area']), {}
    t0 = time.time()
    b = fluo.fit_line_series(data, o, limits_when_refused=False, strip_escapes=part == 'blanks', **kw)
    dt = time.time() - t0
    j, ref = b['j'], b['ref']
    fell = bool(b['fallback'])
    kk = k['fallback' if fell else 'fit']
    truth = kk * photons
    we = b.get('width_err') or [0.0] * len(b['each'])
    sp_rows, pulls, pulls_w, areas = [], [], [], []
    for i, (r, w) in enumerate(zip(b['each'], we)):
        p = r.peaks[j]
        tot = math.sqrt(p.area_err ** 2 + w ** 2)
        pulls.append((p.area - truth) / p.area_err)
        pulls_w.append((p.area - truth) / tot)
        areas.append(p.area)
        sp_rows.append(dict(part=part, case=name, rep=rep, spectrum=i, area=repr(float(p.area)),
                            area_err=repr(float(p.area_err)), width_err=repr(float(w))))
    p = ref.peaks[j] if (j is not None and ref.peaks) else None
    words = b['fallback'] or b['refused'] or ''
    row = dict(part=part, case=name, rep=rep, fallback=int(fell), kind=b.get('fallback_kind', ''),
               why=_why(words), delta_chi2=repr(b.get('delta_chi2')) if b.get('delta_chi2') is not None else '',
               centre=repr(float(p.centre)) if p else '', fwhm=repr(float(p.fwhm)) if p else '',
               detector_fwhm=repr(fluo.detector_fwhm(o.centres[0], kw.get('noise_kev', 0.12))),
               chi2_dof=repr(float(ref.chi2_dof)), photons=repr(float(photons)), factor=repr(float(kk)),
               **_reading(areas, [float(r['area_err']) for r in sp_rows], truth, pulls, pulls_w), n=len(areas),
               words=hashlib.sha1(words.encode('utf-8')).hexdigest()[:12], seconds='%.3f' % dt)
    if _EXTRA:
        row.update(_extra(part, data, o, kw, k, photons))
    return row, sp_rows


def _reading(areas, errs, truth, pulls, pulls_w, pre=''):
    """The series' columns of one reading: mean over truth less 1, mean over its RMS error, the pulls' mean and SD
    (without and with the width's error)."""
    def m(v):
        return repr(float(np.mean(v))) if len(v) else ''

    def s(v):
        return repr(float(np.std(v))) if len(v) else ''
    return {pre + 'mean_rel': repr(float(np.mean(areas) / truth - 1)) if truth and len(areas) else '',
            pre + 'mean_z': repr(float(np.mean(areas) / np.sqrt(np.mean(np.square(errs))))) if len(areas) else '',
            pre + 'pull_mean': m(pulls), pre + 'pull_sd': s(pulls), pre + 'pullw_mean': m(pulls_w),
            pre + 'pullw_sd': s(pulls_w)}


_EXTRA = False


def _extra(part, data, o, kw, k, photons):
    """The study's columns beside (``run --extra``, the code after the rule only): the sum's free-width fit with no
    check (``credible=False``: its centre, FWHM, ``credible_line``'s label, its reading ``free_``), the fallback's
    fit on every series (the gate set at infinity: its kind and its reading ``fb_``), and how much the sum's line
    lowers the sum's χ² against the detector-width fit (``dchi2_det``, the rule's, as Fit lines computes it) and
    against the background alone (``dchi2_bg``, the alternative the study weighs), both over the box with the sum's
    σ (``fluorescence.line_delta_chi2``)."""
    from lss_core.fitcore import fluorescence as fluo, peaks
    common = dict(limits_when_refused=False, strip_escapes=part == 'blanks', **kw)
    free = fluo.fit_line_series(data, o, credible=False, **common)
    gate = fluo.LINE_DELTA_CHI2
    fluo.LINE_DELTA_CHI2 = float('inf')
    try:
        fb = fluo.fit_line_series(data, o, **common)
    finally:
        fluo.LINE_DELTA_CHI2 = gate
    x = data[0][:, 0]
    fdata = [fluo.strip_escape(d) for d in data] if part == 'blanks' else data
    noise = kw.get('noise_kev', 0.12)
    out = dict(free_centre='', free_fwhm='', free_credible='', dchi2_bg='', dchi2_det='')
    if free['each'] and free['j'] is not None and not free['fallback']:     # (no ok line: Fit lines' fallback)
        rf, jf, c = free['ref'], free['j'], o.centres[0]
        out.update(free_centre=repr(float(rf.peaks[jf].centre)), free_fwhm=repr(float(rf.peaks[jf].fwhm)),
                   free_credible=_why(fluo.credible_line(rf, jf, c, noise)) or 'ok',
                   dchi2_bg=repr(fluo.line_delta_chi2(x, fdata, None, 0.0, rf, jf)),
                   dchi2_det=repr(fluo.line_delta_chi2(x, fdata, None, 0.0, rf, jf,
                                                       at=(c, fluo.detector_fwhm(c, noise)))))
        truth = k['fit'] * photons
        we = free['width_err'] or [0.0] * len(free['each'])
        a = [r.peaks[jf].area for r in free['each']]
        e = [r.peaks[jf].area_err for r in free['each']]
        out.update(_reading(a, e, truth, [(v - truth) / s for v, s in zip(a, e)],
                            [(v - truth) / math.hypot(s, u) for v, s, u in zip(a, e, we)], pre='free_'))
    truth = k['fallback'] * photons
    a = [r.peaks[fb['j']].area for r in fb['each']] if fb['each'] else []
    e = [r.peaks[fb['j']].area_err for r in fb['each']] if fb['each'] else []
    pulls = [(v - truth) / s for v, s in zip(a, e)]
    out.update(fb_kind=fb.get('fallback_kind', ''), **_reading(a, e, truth, pulls, pulls, pre='fb_'))
    return out


def _why(words):
    """A short label of why a series fell back (the first words of the fallback's reason)."""
    if not words:
        return ''
    if 'lowers its chi2' in words:
        return 'delta_chi2'
    if 'keV wide' in words:
        return 'width'
    if 'keV from the' in words:
        return 'centre'
    if 'no line in the sum' in words:
        return 'no_line'
    return 'other'


def _init(no_xeray, extra=False):
    import warnings
    global _EXTRA
    warnings.filterwarnings('ignore')
    _EXTRA = extra
    if no_xeray:
        from lss_core.fitcore import fluorescence as fluo
        fluo.xeray_fit = _no_xeray


def _block(args):
    cases, no_xeray, extra, blank_dir, no_line_test = args
    if blank_dir:                                  # a blank set's folder (``--blank-dir``): this worker's blanks
        from fitstudies import xrf_blanks as xb
        xb.use_blank_dir(blank_dir)
    if no_line_test:                               # ``--no-line-test``: the grid alone, the sum's line never tested
        from lss_core.fitcore import fluorescence as fluo  # against the detector's width (every finite drop passes)
        if not hasattr(fluo, 'LINE_DELTA_CHI2'):   # a --fitcore revision from before the rule: nothing to switch off
            raise RuntimeError('sum_fit_choice --no-line-test: this fitcore has no line test (LINE_DELTA_CHI2)')
        fluo.LINE_DELTA_CHI2 = float('-inf')
    _init(no_xeray, extra)
    return [run_series(c) for c in cases]


# ---- run, compare -----------------------------------------------------------------------------------------------

def blas_core():
    """'<library> <version> <core>' of the BLAS this process loaded (threadpoolctl, else the OpenBLAS DLLs)."""
    try:
        from threadpoolctl import threadpool_info
        return '; '.join('%s %s %s' % (d.get('internal_api'), d.get('version'), d.get('architecture'))
                         for d in threadpool_info() if d.get('user_api') == 'blas')
    except ImportError:
        import ctypes
        import glob
        out = []
        for p in glob.glob(os.path.join(os.path.dirname(np.__file__) + '.libs', '*openblas*.dll')):
            lib = ctypes.CDLL(p)
            for fn in ('scipy_openblas_get_corename64_', 'openblas_get_corename'):
                f = getattr(lib, fn, None)
                if f is not None:
                    f.restype = ctypes.c_char_p
                    out.append('%s %s' % (os.path.basename(p), f().decode()))
                    break
        return '; '.join(out) or 'unknown'


def _extract(rev):
    """A temporary folder holding lss_core, its fitcore with it, at the reader's git revision ``rev``."""
    d = tempfile.mkdtemp(prefix='sum_fit_choice_')
    tar = os.path.join(d, 'src.tar')
    with open(tar, 'wb') as f:
        subprocess.run(['git', 'archive', rev, 'lss_core'], stdout=f, check=True)
    with tarfile.open(tar) as t:
        t.extractall(d, filter='data')
    os.remove(tar)
    return d


def cmd_run(a):
    blank_dir = os.path.abspath(a.blank_dir) if a.blank_dir else ''
    if blank_dir:                                  # another blank set: its runs write into private/ only
        from fitstudies import xrf_blanks as xb
        why = xb.out_refusal(blank_dir, a.out)
        if why:
            raise SystemExit('sum_fit_choice: ' + why)
        if xb.use_blank_dir(blank_dir) is None:
            raise SystemExit('sum_fit_choice: %s is not a blank set' % a.blank_dir)
    os.makedirs(a.out, exist_ok=True)
    tmp = None
    if a.fitcore:
        tmp = _extract(a.fitcore)
        os.environ['SUM_FIT_CHOICE_FITCORE'] = tmp
    parts = a.parts.split(',')
    cases = [c for c in synthetic_cases() if c[0] in parts]
    if 'blanks' in parts:
        cases += blank_cases()
    if a.limit:
        cases = cases[::max(len(cases) // a.limit, 1)]
    by = {}
    for c in cases:                                # blocks of one condition: the blanks' factors are made once
        by.setdefault((c[0], c[1]), []).append(c)
    blocks = [(v, not a.xeray, a.extra, blank_dir, a.no_line_test) for v in by.values()]
    t0 = time.time()
    rows, sp = [], []
    try:
        with ProcessPoolExecutor(a.jobs) as ex:
            for got in ex.map(_block, blocks):
                for r, s in got:
                    rows.append(r)
                    sp += s
    finally:                                       # a worker's error (e.g. --no-line-test on an old fitcore) too
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    order = {c[:3]: i for i, c in enumerate(cases)}
    rows.sort(key=lambda r: order[(r['part'], r['case'], r['rep'])])
    sp.sort(key=lambda r: (order[(r['part'], r['case'], r['rep'])], r['spectrum']))
    _write(os.path.join(a.out, 'series.csv'), rows)
    _write(os.path.join(a.out, 'spectra.csv'), sp)
    probe = subprocess.run([sys.executable, '-c', 'from fitstudies.sum_fit_choice import blas_core; print(blas_core())'],
                           capture_output=True, text=True, env=dict(os.environ))
    if not blank_dir or 'blanks' not in parts:
        blanks = 'public (the default set)'
    else:                                          # ``report`` refuses a private set's run (its names stay private)
        from fitstudies import xrf_blanks as xb
        blanks = 'public set (--blank-dir)' if xb.is_public_set(blank_dir) else 'private set (--blank-dir)'
    with open(os.path.join(a.out, 'blas.txt'), 'w', encoding='utf-8') as f:
        f.write('python %s\nblas %s\nOPENBLAS_CORETYPE %s\nfitcore %s%s\nblanks %s\nseries %d, %.0f s on %d processes\n'
                % (sys.executable, probe.stdout.strip(), os.environ.get('OPENBLAS_CORETYPE', '(unset)'),
                   a.fitcore or 'working tree', ', no line test' if a.no_line_test else '', blanks, len(rows),
                   time.time() - t0, a.jobs))
    print('%d series in %.0f s -> %s' % (len(rows), time.time() - t0, a.out))


def _write(path, rows):
    fields = list(rows[0])
    for r in rows:
        fields += [k for k in r if k not in fields]
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, restval='')
        w.writeheader()
        w.writerows(rows)


def _read(path):
    with open(path, encoding='utf-8') as f:
        return list(csv.DictReader(f))


SAME_FIELDS = ('fallback', 'kind', 'why', 'words')                       # a decision
NUMBER_FIELDS = ('delta_chi2', 'centre', 'fwhm', 'chi2_dof')


def compare(da, db):
    """Run ``db`` against ``da``, series by series and spectrum by spectrum: {series, decisions_differ (any of
    SAME_FIELDS), differ_<field> (each), numbers_differ (not bit for bit), max_rel (the largest relative difference
    of an area, an error or a width error where the fallback flag is the same), max_rel_<field> (each),
    max_rel_by_part, the series whose spectra's areas differ by more than 1e-6 and 1e-4 relative (the flag the
    same), differ (the keys of the decisions that differ)}."""
    sa, sb = _read(os.path.join(da, 'series.csv')), _read(os.path.join(db, 'series.csv'))
    ka = {(r['part'], r['case'], r['rep']): r for r in sa}
    kb = {(r['part'], r['case'], r['rep']): r for r in sb}
    keys = [k for k in ka if k in kb]
    dec = [k for k in keys if any(ka[k][f] != kb[k][f] for f in SAME_FIELDS)]
    same_flag = {k for k in keys if ka[k]['fallback'] == kb[k]['fallback']}
    pa, pb = _read(os.path.join(da, 'spectra.csv')), _read(os.path.join(db, 'spectra.csv'))
    qa = {(r['part'], r['case'], r['rep'], r['spectrum']): r for r in pa}
    qb = {(r['part'], r['case'], r['rep'], r['spectrum']): r for r in pb}
    num, max_rel, by_part, by_field, area_rel = set(), 0.0, {}, {}, {}
    for k, r in qa.items():
        s = qb.get(k)
        if s is None:
            continue
        for f in ('area', 'area_err', 'width_err'):
            if r[f] != s[f]:
                num.add(k[:3])
                x, y = float(r[f]), float(s[f])
                rel = abs(x - y) / max(abs(x), abs(y), 1e-300)
                if k[:3] in same_flag:
                    max_rel = max(max_rel, rel)
                    by_part[k[0]] = max(by_part.get(k[0], 0.0), rel)
                    by_field[f] = max(by_field.get(f, 0.0), rel)
                    if f == 'area':
                        area_rel[k[:3]] = max(area_rel.get(k[:3], 0.0), rel)
    for k in keys:
        if any(ka[k][f] != kb[k][f] for f in NUMBER_FIELDS):
            num.add(k)
    out = dict(series=len(keys), decisions_differ=len(dec), numbers_differ=len(num), max_rel=max_rel,
               max_rel_by_part=by_part, differ=dec,
               areas_over_1e6=sum(1 for v in area_rel.values() if v > 1e-6),
               areas_over_1e4=sum(1 for v in area_rel.values() if v > 1e-4))
    for f in SAME_FIELDS:
        out['differ_' + f] = sum(1 for k in keys if ka[k][f] != kb[k][f])
    for f in ('area', 'area_err', 'width_err'):
        out['max_rel_' + f] = by_field.get(f, 0.0)
    return out


def cmd_compare(a):
    c = compare(a.a, a.b)
    print('%d series; decisions differ in %d; numbers not bit for bit in %d; largest relative difference of an area '
          'or error where the decision is the same %.3g %s' % (c['series'], c['decisions_differ'], c['numbers_differ'],
                                                               c['max_rel'], c['max_rel_by_part']))
    for k in c['differ'][:40]:
        print('  decision differs:', '|'.join(map(str, k)))


# ---- report -------------------------------------------------------------------------------------------------------

def _f(v):
    return float(v) if v not in ('', None) else float('nan')


STUDY_FIELDS = ('code', 'part', 'case', 'rep', 'fallback', 'kind', 'why', 'delta_chi2', 'centre', 'fwhm',
                'detector_fwhm', 'chi2_dof', 'photons', 'mean_rel', 'mean_z', 'pull_mean', 'pull_sd', 'pullw_mean',
                'pullw_sd', 'n', 'free_centre', 'free_fwhm', 'free_credible', 'dchi2_bg', 'dchi2_det', 'fb_kind',
                'fb_mean_rel', 'fb_mean_z', 'fb_pull_mean', 'fb_pull_sd', 'free_mean_rel', 'free_mean_z',
                'free_pull_mean', 'free_pull_sd', 'free_pullw_mean', 'free_pullw_sd')


def _short(v):
    """A number of a run's csv to 7 significant digits for the study's page (the runs keep every digit)."""
    try:
        f = float(v)
    except ValueError:
        return v
    return v if v.lstrip('-').isdigit() else '%.7g' % f


def _env_name(path):
    """The Python environment's folder name (the folder holding ``python.exe``, or above its ``Scripts``/``bin``),
    not the whole path: the page names the environment, never the computer's user folders."""
    parts = [p for p in path.replace('\\', '/').split('/') if p]
    if len(parts) < 2:
        return path
    d = parts[:-1]
    if d[-1].lower() in ('scripts', 'bin') and len(d) > 1:
        d = d[:-1]
    return d[-1]


def _run_info(d):
    """A run folder's ``blas.txt`` as {its first word: the rest of the line} ({} where there is none)."""
    p = os.path.join(d, 'blas.txt')
    if not os.path.exists(p):
        return {}
    with open(p, encoding='utf-8') as f:
        return {ln.split(' ', 1)[0]: ln.split(' ', 1)[1] for ln in f.read().splitlines() if ' ' in ln}


def report_refusal(a):
    """Why ``report`` may not write these runs into the committed study (a sentence), or None. Refused, so that it
    fails closed: a run under private/; a run with no ``blas.txt`` (one that did not finish: ``series.csv`` is
    written first); a run on a private blank set (its ``blanks`` line; or, for runs made before that line, a blank
    in its series not one of the public set's, ``xrf_blanks.PUBLIC['clean']``); a before not at ``BEFORE_REV``; an
    after or a kernels run with the line test off; a grid-alone run with it on."""
    from fitstudies import private_dir, xrf_blanks as xb
    dirs = [('--before', a.before), ('--after', a.after)] + ([('--grid-only', a.grid_only)] if a.grid_only else [])
    kernels = [('--kernels ' + kv.split('=', 1)[0], kv.split('=', 1)[1])
               for kv in (a.kernels.split(',') if a.kernels else []) if '=' in kv]
    public = set(xb.PUBLIC['clean'])
    for flag, d in dirs + kernels:
        if private_dir.is_under(d, private_dir.PRIVATE):
            return '%s %s is in private/: its series stay there, never in %s' % (flag, d, STUDY)
        info = _run_info(d)
        if not info:
            return '%s %s has no blas.txt: the run did not finish, or is not a run of this engine' % (flag, d)
        blanks = info.get('blanks', '')
        if blanks and not blanks.startswith('public'):
            return '%s %s ran on a %s: its series stay private, never in %s' % (flag, d, blanks, STUDY)
        p = os.path.join(d, 'series.csv')
        names = {r['case'].split('|')[0] for r in _read(p) if r['part'] == 'blanks'} if os.path.exists(p) else set()
        if names - public:
            return ('%s %s holds blanks that are not the public set\'s (%d of them): its series stay private, never '
                    'in %s' % (flag, d, len(names - public), STUDY))
    # each run's code, by its flag or (kernels) by its name's prefix: before, after or grid
    code_of = {'--before': 'before', '--after': 'after', '--grid-only': 'grid'}
    for flag, d in dirs + kernels:
        code = code_of.get(flag) or flag.split(' ', 1)[1].split(':')[0]
        fitcore = _run_info(d).get('fitcore', '')
        if code == 'before' and fitcore.split(',')[0] != BEFORE_REV:
            return '%s %s is not at %s (its blas.txt: fitcore %s)' % (flag, d, BEFORE_REV, fitcore)
        if code == 'after' and 'no line test' in fitcore:
            return '%s %s was run with --no-line-test: the grid alone is --grid-only (or a grid: kernels run)' % (
                flag, d)
        if code == 'grid' and 'no line test' not in fitcore:
            return '%s %s was not run with --no-line-test (its blas.txt does not say "no line test")' % (flag, d)
    return None


def cmd_report(a):
    why = report_refusal(a)
    if why:
        raise SystemExit('sum_fit_choice report: ' + why)
    before, after = _read(os.path.join(a.before, 'series.csv')), _read(os.path.join(a.after, 'series.csv'))
    codes = [('before', before), ('after', after)]
    if a.grid_only:                                # the grid alone (``run --no-line-test``), beside
        codes.append(('grid only', _read(os.path.join(a.grid_only, 'series.csv'))))
    keys = {code: sorted((r['part'], r['case'], r['rep']) for r in rs) for code, rs in codes}
    if any(k != keys['before'] for k in keys.values()):   # a --limit or --parts run would shrink one code's strips
        raise SystemExit('sum_fit_choice report: the runs hold different series (%s)' % ', '.join(
            '%s %d' % (code, len(k)) for code, k in keys.items()))
    os.makedirs(STUDY, exist_ok=True)
    rows = [dict(r, code=code) for code, rs in codes for r in rs]
    _write(os.path.join(STUDY, 'series.csv'), [{k: _short(r.get(k, '')) for k in STUDY_FIELDS} for r in rows])
    if a.kernels:
        runs = [kv.split('=', 1) for kv in a.kernels.split(',')]
        out = []
        for name, d in runs:
            info = _run_info(d)
            row = dict(run=name, python=_env_name(info.get('python', '')), blas=info.get('blas', ''),
                       fitcore=info.get('fitcore', ''))
            base = [d2 for n2, d2 in runs if n2.split(':')[0] == name.split(':')[0]][0]
            c = compare(base, d)
            row.update(against=[n2 for n2, d2 in runs if d2 == base][0], series=c['series'],
                       fallback_differs=c['differ_fallback'], kind_differs=c['differ_kind'],
                       reason_label_differs=c['differ_why'], reason_words_differ=c['differ_words'],
                       numbers_not_bit_for_bit=c['numbers_differ'],
                       areas_over_1e6_rel=c['areas_over_1e6'], areas_over_1e4_rel=c['areas_over_1e4'],
                       max_rel_area='%.3g' % c['max_rel_area'], max_rel_area_err='%.3g' % c['max_rel_area_err'],
                       max_rel_width_err='%.3g' % c['max_rel_width_err'])
            out.append(row)
        _write(os.path.join(STUDY, 'kernels.csv'), out)
        for r in out:
            print(r)
    print_tables(rows)


def _summary(rs):
    """(series, fallbacks, median mean_rel, pull mean, pull SD, pullw mean, pullw SD) over the series ``rs``: the
    pulls of all their spectra, from each series' mean and SD."""
    n = np.array([int(r['n']) for r in rs], float)
    pm, ps = np.array([_f(r['pull_mean']) for r in rs]), np.array([_f(r['pull_sd']) for r in rs])
    wm, ws = np.array([_f(r['pullw_mean']) for r in rs]), np.array([_f(r['pullw_sd']) for r in rs])

    def pooled(m, s):
        ok = np.isfinite(m) & np.isfinite(s) & (n > 0)
        if not ok.any():
            return float('nan'), float('nan')
        mu = float(np.sum(n[ok] * m[ok]) / np.sum(n[ok]))
        var = float(np.sum(n[ok] * (s[ok] ** 2 + (m[ok] - mu) ** 2)) / np.sum(n[ok]))
        return mu, math.sqrt(var)
    rel = np.array([_f(r['mean_rel']) for r in rs])
    return (len(rs), sum(int(r['fallback']) for r in rs), float(np.nanmedian(rel)) if np.isfinite(rel).any()
            else float('nan')) + pooled(pm, ps) + pooled(wm, ws)


ALT_GATE = 25.0
READING = ('mean_rel', 'mean_z', 'pull_mean', 'pull_sd', 'pullw_mean', 'pullw_sd')


def alternative(r):
    """The after code's series row ``r`` (with ``run --extra``'s columns) as the alternative reading of the rule
    would read it: the sum's line kept where it passes ``credible_line`` and lowers the sum's χ² by more than
    ALT_GATE against the background alone (``dchi2_bg``), with the free fit's reading (``free_``), else the
    fallback's (``fb_``). Exact, not a model: both readings were made in the same run, and where Fit lines itself
    falls back, or keeps the line, its reading is the one the alternative takes there (checked, to 1e-12: the width
    term is added in quadrature by ``math.hypot`` in the extra columns, by a square root in the run's)."""
    key = '%s|%s|%s' % (r['part'], r['case'], r['rep'])
    same = [('fb_', r['fallback'] == '1'), ('free_', r['fallback'] == '0')]
    for pre, here in same:
        for f in READING[:4] if pre == 'fb_' else READING:
            if here and r[f] != r[pre + f] and not math.isclose(_f(r[f]), _f(r[pre + f]), rel_tol=1e-12,
                                                                 abs_tol=1e-15):
                raise ValueError('%s: the reading\'s %s differs between the run (%s) and its extra (%s%s, %s)'
                                 % (key, f, r[f], pre, f, r[pre + f]))
    if r['free_credible'] == 'ok' and _f(r['dchi2_bg']) > ALT_GATE:
        return dict(r, code='alternative', fallback='0', kind='', why='',
                    **{f: r['free_' + f] for f in READING})
    return dict(r, code='alternative', fallback='1', kind=r['fb_kind'], why='alternative',
                **{f: r['fb_' + f] for f in READING[:4]}, pullw_mean=r['fb_pull_mean'], pullw_sd=r['fb_pull_sd'])


def print_tables(rows):
    by = {}
    rows = rows + [alternative(r) for r in rows if r['code'] == 'after' and r.get('fb_kind', '') != '']
    for r in rows:
        by.setdefault((r['part'], r['case'], r['code']), []).append(r)
    print('\n| set | case | code | series | fallbacks | median rel. error | pull mean | pull SD | pull mean, '
          'width err. | pull SD, width err. |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for part in ('synthetic', 'noline'):
        for (p, case, code), rs in by.items():
            if p == part:
                s = _summary(rs)
                print('| %s | %s | %s | %d | %d | %+.3f | %+.2f | %.2f | %+.2f | %.2f |' % ((p, case, code) + s))
    # the blanks by line level
    print('\n| line level | code | series | read from the sum\'s line | fallbacks | median rel. error | 16-84 % | '
          'pull mean, width err. | pull SD, width err. | series beyond ±50 % |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for q in (0.0, 0.1, 0.3, 1.0, 3.0):
        for code in ('before', 'after', 'grid only', 'alternative'):
            rs = [r for r in rows if r['part'] == 'blanks' and r['code'] == code and float(r['case'].split('|')[3]) == q]
            if not rs:
                continue
            s = _summary(rs)
            rel = np.array([_f(r['mean_rel']) for r in rs])
            lo, hi = (np.nanquantile(rel, [0.16, 0.84]) if np.isfinite(rel).any() else (float('nan'),) * 2)
            print('| %g | %s | %d | %d | %d | %+.1f %% | %+.0f to %+.0f %% | %+.2f | %.2f | %d |' % (
                q, code, s[0], s[0] - s[1], s[1], 100 * s[2], 100 * lo, 100 * hi, s[5], s[6],
                int(np.sum(np.abs(rel) > 0.5))))
    # the blanks: what changes
    bb = {(r['case'], r['rep']): r for r in rows if r['part'] == 'blanks' and r['code'] == 'before'}
    ba = {(r['case'], r['rep']): r for r in rows if r['part'] == 'blanks' and r['code'] == 'after'}
    ch = changed_blanks(bb, ba)
    kinds = {}
    for k, what in ch.items():
        kinds.setdefault(what, []).append(k)
    print('\nblanks: %d series; %s' % (len(ba), ', '.join('%s %d' % (w, len(v)) for w, v in sorted(kinds.items()))))
    for what in ('line -> fallback', 'fallback -> line', 'reading moved'):
        for k in kinds.get(what, []):
            b, a_ = bb[k], ba[k]
            print('  %-17s %s rep %s: before %s rel %s z %s pull %s | after %s rel %s z %s pullw %s dchi2 %s '
                  'fwhm/det %s' % (what, k[0], k[1], b['why'] or 'line', _r(b['mean_rel']), _r(b['mean_z']),
                                   _r(b['pull_mean']), a_['why'] or 'line', _r(a_['mean_rel']), _r(a_['mean_z']),
                                   _r(a_['pullw_mean']), _r(a_['delta_chi2']),
                                   _r(_f(a_['fwhm']) / _f(a_['detector_fwhm']) if a_['fwhm'] else '')))


def _r(v):
    v = _f(v) if not isinstance(v, float) else v
    return '%.3g' % v if np.isfinite(v) else '-'


def changed_blanks(bb, ba, tol=0.1):
    """{key: what changed} of the blank series that change: 'line -> fallback' or 'fallback -> line' (the
    decision), 'reading moved' (the same decision, the mean reading moved by more than ``tol`` of one spectrum's
    error: another minimum of the sum's fit, or the fallback at another energy), 'reason only' (the same decision
    and reading, other words)."""
    out = {}
    for k in ba:
        b, a = bb.get(k), ba[k]
        if b is None:
            continue
        if b['fallback'] != a['fallback']:
            out[k] = 'line -> fallback' if a['fallback'] == '1' else 'fallback -> line'
            continue
        zb, za = _f(b['mean_z']), _f(a['mean_z'])
        if np.isfinite(zb) and np.isfinite(za) and abs(zb - za) > tol:
            out[k] = 'reading moved'
        elif b['why'] != a['why']:
            out[k] = 'reason only'
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--out', required=True)
    r.add_argument('--fitcore', default='', help='a git revision whose fitcore is run (default: the working tree)')
    r.add_argument('--parts', default='synthetic,noline,blanks')
    r.add_argument('--jobs', type=int, default=12)
    r.add_argument('--blank-dir', default='', help='the folder of a blank set for the blanks part (fitstudies.xrf_blanks; '
                   'a private set writes into private/ only)')
    r.add_argument('--no-line-test', action='store_true', help='the grid alone: the sum\'s line is not tested '
                                                               'against the detector\'s width (LINE_DELTA_CHI2 '
                                                               'set to -inf in the workers)')
    r.add_argument('--limit', type=int, default=0, help='about this many series, evenly spread (a quick check)')
    r.add_argument('--xeray', action='store_true', help='run XeRay beside, as the reader does')
    r.add_argument('--extra', action='store_true', help='the study\'s columns beside (the code after the rule only): '
                                                        'the free fit unchecked, the fallback on every series, '
                                                        'both chi2 differences, for the alternative reading')
    c = sub.add_parser('compare')
    c.add_argument('a')
    c.add_argument('b')
    p = sub.add_parser('report')
    p.add_argument('--before', required=True)
    p.add_argument('--after', required=True)
    p.add_argument('--grid-only', default='', help='a run of the grid alone (run --no-line-test), beside in '
                                                    'series.csv and the tables')
    p.add_argument('--kernels', default='', help='name=DIR,...: runs compared bit for bit with the first of the '
                                                  'same name before the colon (e.g. after:Haswell=..., '
                                                  'after:Sandybridge=...)')
    sub.add_parser('figures')
    a = ap.parse_args(argv)
    if a.cmd == 'run':
        cmd_run(a)
    elif a.cmd == 'compare':
        cmd_compare(a)
    elif a.cmd == 'report':
        cmd_report(a)
    else:
        from fitstudies import sum_fit_choice_figures
        sum_fit_choice_figures.main()


if __name__ == '__main__':
    main()
