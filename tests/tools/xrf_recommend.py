"""The hybrid recommender as a contestant of the fit bench (fitbench phase 6, task 3; spec section 7).

    recommend_t(cond, spectra, counts, type='time_series') -> [(estimate, error) | None], one per spectrum

It does what a user's program could do with a spectrum or series and what the user states about it:

1. **Recognise the conditions** (lss_core.fitcore.xrf_conditions.recognise) from the counts and the stated metadata only,
   the same an engine is told: the energy axis (the stated calibration), the line asked for and the stated FWHM
   there, the beam energy and the scattering angle, the stated detector's Fano factor and Si escape multiple, the
   target family's lines and the other elements' lines from the tables (``stated``). Nothing of the truth.
2. **Look up the rule table** (fitbench.rules, the committed ``docs/studies/fitbench/rules.json``, built from the
   bench's tuning half only) for the experiment type ``type`` (``TYPES``). A recognised level that is 'unknown'
   is taken as any level (``choose``): of the cells that agree with every level that was recognised, the one with
   the most tuning conditions (a cell of at least 3 conditions first) is the choice, that cell itself, so that the
   levels it fills in never pick a narrower cell; where no cell agrees, the type's overall best.
3. **Run the area method** through ``xrf_tune.run_method``. Its estimates are returned with their errors times the
   cell's ``error_scale`` (the rule's: 1 where its pulls are honest or no method's error bar does better, else its
   own pull SD, so that its scaled pulls have SD 1). The error method is run only where it is needed: for a
   spectrum the area method gives an estimate but no error, which then takes the error method's error.
4. **Fall back** where a method gives no number for a spectrum (it refused, failed, or its package does not import
   here): the cell's fallback methods in order, then the reader's ``p1p3``, each filling only the spectra still
   without a number (their own errors, unscaled). A method that is not available here (Sherpa outside its own
   environment) is skipped, and the log says so.

**Calibration.** The bench divides every method's estimates by the method's own calibration k (its response to the
condition's clean twin, xrf_shootout.calibrate). The recommender runs several methods, so the bench hands it the
same calibration of each method it runs (``context(k_of=...)``, set by xrf_tune's wrappers of the bench's workers,
which compute k exactly as the bench does for every engine); the recommender divides each method's estimates by
that method's k, so what it returns is in photons, and its own k on the twin is 1. Called without that context (a
test, the reader) every k is 1: the methods' own units.

**The log.** Each call appends one row (``LOG_COLUMNS``) to ``LOG``: the condition and replicate the bench's
worker was on (``context``), the type, the levels recognised and why, the cell and how it was matched, the area,
error and fallback methods, the error scale, how many spectra each method filled, and what failed. Where the
environment variable ``XRF_RECOMMEND_LOG`` names a folder (xrf_tune's stage 'grid' sets it to the run's folder),
each worker process also appends its rows to a part file there; ``merge_logs`` joins them into
``recommend_log.csv`` beside the scores, sorted, so the file does not depend on the order the workers ran.

**The reader's option** (``recommender:type=<type>/reader=1``, ``reader_option``) is the reader's own code path,
lss_core.fitcore.fluorescence.fit_line_series_recommended, on the same spectra: only the reader's fits, through the reader's
copy of the table, with no neighbours stated, the noise as set (the bench states the detector) and the reader's
default (p1p3 with the line check) as the last resort. It is scored beside the bench's recommender, which runs
methods the reader does not have (the Bayesian and template fits, the other packages). Its log rows say
``reader`` 1.

The ids are ``recommender:type=<type>`` and ``recommender:type=<type>/reader=1`` (xrf_tune.TUNED['recommender'];
fitbench.methods registers them).
"""
import contextlib
import csv
import glob
import math
import os
import sys

import numpy as np

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (_ROOT, os.path.join(_ROOT, 'tests')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from fitbench import rules                                  # noqa: E402
from lss_core.fitcore import xrf_conditions as xc                   # noqa: E402
from synthetic import mca_more as mm                        # noqa: E402

TYPES = ('time_series', 'single_spectrum', 'xfntr', 'detection_limit')
LAST_RESORT = 'p1p3'           # the reader's fit: the last method tried for a spectrum still without a number
LOG_ENV = 'XRF_RECOMMEND_LOG'
LOG_FILE = 'recommend_log.csv'
_PART = 'recommend_log.part%d.csv'
LOG_COLUMNS = (('condition', 'replicate', 'purpose', 'type', 'reader', 'spectra', 'given', 'area_method', 'error_method',
                'error_scale', 'fallback', 'filled', 'cell', 'cell_conditions', 'cell_levels')
               + tuple('recognised_' + a for a in xc.AXES) + ('choice_reason', 'recognition', 'notes'))

LOG = []                       # this process's rows, one per call
_CONTEXT = {}                  # set by the bench's workers: condition, replicate, purpose, k_of
_TABLE = []
_RUNNABLE = {}


@contextlib.contextmanager
def context(**kw):
    """The bench's context of the calls inside it: ``condition``, ``replicate``, ``purpose`` ('data' or
    'calibration'), for the log, and ``k_of`` (method id -> its calibration k, as the bench computes it)."""
    old = dict(_CONTEXT)
    _CONTEXT.update(kw)
    try:
        yield
    finally:
        _CONTEXT.clear()
        _CONTEXT.update(old)


def table():
    """The committed rule table (read once)."""
    if not _TABLE:
        _TABLE.append(rules.read())
    return _TABLE[0]


# ---- 1. what the call is told ------------------------------------------------------------------------------

def stated(cond, spectra):
    """The recogniser's inputs from what every engine is told: the stated calibration's energy axis, the line and
    the stated FWHM at it, the beam and its angle, the stated detector's Fano factor and Si escape multiple, the
    target's lines and the other elements' lines from the tables."""
    beam = cond.beam.energy
    others = [k for k in cond.elements if k != cond.target]
    return dict(energy=np.asarray(spectra[0].energy, float), line_kev=float(cond.line), fwhm_kev=float(cond.fwhm),
                beam_kev=float(beam), angle_deg=float(cond.beam.angle),
                detector={'fano': cond.detector.fano, 'escape': cond.detector.escape},
                family=mm.family_lines(cond.target, beam),
                neighbours={k: mm.family_lines(k, beam) for k in others}, box=float(cond.box))


def recognised(cond, spectra, counts):
    """(levels {axis: level}, reasons {axis: words}) of the call's spectra; every level 'unknown' where the
    recogniser fails."""
    told = stated(cond, spectra)
    energy = told.pop('energy')
    try:
        c = xc.recognise(energy, np.asarray(counts, float), **told)
    except Exception as exc:                  # never guessed: no level known
        return {a: xc.UNKNOWN for a in xc.AXES}, {'all': 'the recogniser failed (%s)' % exc.__class__.__name__}
    return c.levels(), dict(c.reasons)


# ---- 2. the rule table -------------------------------------------------------------------------------------

def _key(cell):
    """A cell's rank as the one that fills the unknown axes: one of at least 3 tuning conditions first, then the more
    conditions (an unknown axis is no evidence for a more specific cell), then the more levels it names."""
    known = sum(v != xc.UNKNOWN for v in cell['levels'].values())
    return (cell['n_conditions'] >= rules.MIN_CONDITIONS, cell['n_conditions'], known)


def choose(tab, type, levels):
    """(rules.Choice, how) for the recognised ``levels``. With no level 'unknown' it is ``rules.lookup``'s choice.
    Otherwise each unknown axis is taken as any level: of the cells that agree with every recognised level (a
    cell's 'unknown' agrees with anything), the one with the most tuning conditions (``_key``) is the choice,
    that cell itself (``rules.choice_of``): the levels it would fill in never select a narrower cell. ``how``:
    'matched', 'matched, the unknown axes taken as any level', or 'the type's overall best'.
    lss_core.fitcore.fluorescence.choose_rule is the same lookup (a test holds the two equal)."""
    data = tab.data if isinstance(tab, rules.RuleTable) else tab
    if type not in data['types']:
        raise ValueError('no rule for the type %r (one of %s)' % (type, ', '.join(data['types'])))
    q = {a: levels.get(a, xc.UNKNOWN) for a in xc.AXES}
    unknown = [a for a in xc.AXES if q[a] == xc.UNKNOWN]
    direct = rules.lookup(data, type, q)
    best, best_key = None, None
    if unknown:
        for cell in data['types'][type]['cells'][1:]:
            lv = cell['levels']
            if any(lv.get(a, xc.UNKNOWN) not in (xc.UNKNOWN, q[a]) for a in xc.AXES if a not in unknown):
                continue
            k = _key(cell)
            if best_key is None or k > best_key:
                best, best_key = cell, k
    if best is not None:
        return rules.choice_of(data, type, best), 'matched, the unknown axes taken as any level'
    if direct.levels:
        return direct, 'matched'
    return direct, "the type's overall best"


# ---- 3. running the methods ----------------------------------------------------------------------------------

def _tune():
    """The loaded xrf_tune (run as a script it is ``__main__``, in a worker ``__mp_main__``): the one whose TUNED
    holds the recommender, so that its dispatch is not loaded twice; else it is imported."""
    for name in ('xrf_tune', '__main__', '__mp_main__'):
        mod = sys.modules.get(name)
        if mod is not None and 'recommender' in vars(mod).get('TUNED', {}):
            return mod
    import xrf_tune
    return xrf_tune


def _runnable(method):
    """True where the method's packages import here (xrf_tune.available)."""
    if method not in _RUNNABLE:
        try:
            ok, _ = _tune().available([method])
        except ValueError:
            ok = []
        _RUNNABLE[method] = method in ok
    return _RUNNABLE[method]


def _finite(v):
    return v is not None and isinstance(v, (int, float, np.floating, np.integer)) and math.isfinite(float(v))


def run(method, cond, spectra, counts):
    """(per spectrum (estimate, error) | None, in photons where the bench gave the calibration; why not, or '')."""
    if method.startswith('recommender:'):
        return None, 'a recommender is not run by a recommender'
    if not _runnable(method):
        return None, 'its packages do not import here'
    try:
        got = _tune().run_method(method, cond, spectra, counts)
    except Exception as exc:
        return None, 'failed (%s)' % exc.__class__.__name__
    k_of = _CONTEXT.get('k_of')
    k = 1.0
    if k_of is not None:
        try:
            k = float(k_of(method))
        except Exception as exc:
            return None, 'no calibration (%s)' % exc.__class__.__name__
        if not (math.isfinite(k) and k > 0):
            return None, 'no calibration (k %r)' % k
    out = []
    for v in list(got)[:len(counts)]:
        if v is None or not _finite(v[0]):
            out.append(None)
        else:
            out.append((float(v[0]) / k, float(v[1]) / k if _finite(v[1]) else math.nan))
    out += [None] * (len(counts) - len(out))
    return out, ''


def _words(levels):
    return rules.levels_words(levels) if levels else 'any conditions'


def _log(row):
    LOG.append(row)
    folder = os.environ.get(LOG_ENV)
    if folder:
        path = os.path.join(folder, _PART % os.getpid())
        new = not os.path.exists(path)
        with open(path, 'a', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=LOG_COLUMNS, lineterminator='\n')
            if new:
                w.writeheader()
            w.writerow(row)


def recommend_t(cond, spectra, counts, type='time_series', reader='0'):
    """The recommender on one series (one spectrum a row of ``counts``): the module's docstring. ``reader='1'``:
    the reader's option instead (``reader_option``)."""
    if type not in TYPES:
        raise ValueError('no recommender type %r (one of %s)' % (type, ', '.join(TYPES)))
    if str(reader) == '1':
        return reader_option(cond, spectra, counts, type)
    if str(reader) != '0':
        raise ValueError('reader is 0 or 1, not %r' % (reader,))
    n = len(counts)
    levels, reasons = recognised(cond, spectra, counts)
    choice, how = choose(table(), type, levels)
    area, err_m, scale = choice.area_method, choice.error_method, float(choice.error_scale or 1.0)
    order = list(dict.fromkeys([m for m in [area] + list(choice.fallback) + [LAST_RESORT] if m]))
    out, filled, notes = [None] * n, {}, []
    err_run = []                    # the error method's estimates, run once, only where needed

    def err_of(i):
        """The error method's error of spectrum ``i``, or None: for an area estimate that has no error."""
        if not err_m or err_m == area:
            return None
        if not err_run:
            est, why = run(err_m, cond, spectra, counts)
            err_run.append(est)
            notes.append('error method %s: %s' % (err_m, why or 'run for the spectra the area method gave no '
                                                                'error'))
        est = err_run[0]
        return None if est is None or est[i] is None else est[i][1]

    for m in order:
        todo = [i for i in range(n) if out[i] is None]
        if not todo:
            break
        est, why = run(m, cond, spectra, counts)
        if est is None:
            notes.append('%s: %s' % (m, why))
            continue
        got = 0
        for i in todo:
            if est[i] is None:
                continue
            e, s = est[i]
            if m == area:
                s = s * scale
                if not math.isfinite(s):
                    alt = err_of(i)
                    if alt is not None:
                        s = alt
            out[i] = (e, s)
            got += 1
        if got:
            filled[m] = got
        if got < len(todo):
            notes.append('%s: no number for %d of %d spectra' % (m, len(todo) - got, len(todo)))
    row = dict(condition=_CONTEXT.get('condition', ''), replicate=_CONTEXT.get('replicate', ''),
               purpose=_CONTEXT.get('purpose', ''), type=type, reader='0', spectra=n,
               given=sum(v is not None for v in out), area_method=area or '', error_method=err_m or '',
               error_scale='%.6g' % scale, fallback='|'.join(choice.fallback),
               filled='; '.join('%s (%d)' % kv for kv in filled.items()), cell=how,
               cell_conditions=choice.n_conditions, cell_levels=_words(choice.levels),
               choice_reason=choice.reason,
               recognition=' | '.join('%s: %s' % kv for kv in reasons.items()), notes='; '.join(notes))
    row.update({'recognised_' + a: levels.get(a, xc.UNKNOWN) for a in xc.AXES})
    _log(row)
    return out


# ---- the reader's option ---------------------------------------------------------------------------------------

READER_TYPES = ('time_series', 'single_spectrum', 'xfntr')     # the types the reader's window gives


def _reader_bench_id(both, type):
    """The bench id of what the reader ran (for its calibration k): the method it names, or for the reader's fit as
    set the id of its options (p1p3+credible by default); on one spectrum at a time, 'readereach:m=...'."""
    from lss_core.fitcore import fluorescence as fluo
    m = both.get('method')
    if m == 'default':
        f = both['fit']
        base = next(b for b, o in fluo.READER_FITS.items()
                    if all(o[k] == f[k] for k in ('poisson', 'detector_width', 'strip_escapes')))
        m = base + ('+credible' if f.get('credible') else '')
    if type == 'single_spectrum' and not m.startswith('readereach:'):
        m = 'readereach:m=' + m
    return m


def reader_option(cond, spectra, counts, type='time_series'):
    """The reader's option (``recommender:type=<type>/reader=1``): lss_core.fitcore.fluorescence.fit_line_series_recommended
    itself, the code path of the reader's Fit lines with the preference 'Choose the fit method from the conditions'
    on, run on the spectra as the bench's reader fits are (normalised by xrf_shootout._normalise; the line's box
    and the line as the centre, a Gaussian on a quadratic) with what the reader's window passes: the beam energy,
    the detector's noise (``noise_kev``) with ``noise_set`` True (on the bench the detector is stated), the escape
    stripping on, the line check on (its fit as set is p1p3 with the line check, the reader's default, the last
    resort), the angle left at the reader's 90 degrees, and no neighbours or family stated (the reader states none).
    So it runs only the reader's own fits, through the reader's copy of the table (lss_core/data/fit_rules.json).
    One spectrum at a time for a single spectrum (the reader fits each one alone); the series for a time series
    and an XFNTR curve. Each estimate is in photons: times xrf_shootout.SCALE, as the bench's reader fits, and
    divided by the bench's calibration k of the method that ran (``context(k_of=...)``; 1 without it), as the bench's
    recommender does. The reader strips the escapes at Reed's fraction, the bench's p1p3 at the stated detector's
    multiple of it; the k is the bench's method's."""
    from lss_core.fitcore import fluorescence as fluo, peaks
    import xrf_shootout as xs
    if type not in READER_TYPES:
        raise ValueError("the reader's option has no type %r (one of %s)" % (type, ', '.join(READER_TYPES)))
    n = len(counts)
    cal = spectra[0].calib
    data = [xs._normalise(c, cal) for c in counts]
    lo, hi = cond.box_range()
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                         x_range=(lo, hi), window=50.0)
    groups = [[i] for i in range(n)] if type == 'single_spectrum' else [list(range(n))]
    out, filled, chosen, notes, levels, reasons = [None] * n, {}, {}, [], None, {}
    k_of = _CONTEXT.get('k_of')
    for g in groups:
        both = fluo.fit_line_series_recommended([data[i] for i in g], o, noise_kev=float(cond.detector.noise),
                                                beam_kev=float(cond.beam.energy), experiment_type=type,
                                                noise_set=True)
        chosen[both.get('chosen') or ''] = chosen.get(both.get('chosen') or '', 0) + 1
        if levels is None and both.get('conditions') is not None:
            levels, reasons = both['conditions'].levels(), dict(both['conditions'].reasons)
        mid = _reader_bench_id(both, type)
        k = 1.0
        if k_of is not None:
            try:
                k = float(k_of(mid))
            except Exception as exc:
                notes.append('%s: no calibration (%s)' % (mid, exc.__class__.__name__))
                continue
            if not (math.isfinite(k) and k > 0):
                notes.append('%s: no calibration (k %r)' % (mid, k))
                continue
        if not both['each'] or both['j'] is None:
            notes.append('%s: no number for %d spectra' % (mid, len(g)))
            continue
        got = 0
        for i, r in zip(g, both['each']):
            p = r.peaks[both['j']]
            e, s = p.area / both['step'] * xs.SCALE / k, p.area_err / both['step'] * xs.SCALE / k
            if _finite(e):
                out[i] = (float(e), float(s) if _finite(s) else math.nan)
                got += 1
        if got:
            filled[mid] = filled.get(mid, 0) + got
    levels = levels or {a: xc.UNKNOWN for a in xc.AXES}
    row = dict(condition=_CONTEXT.get('condition', ''), replicate=_CONTEXT.get('replicate', ''),
               purpose=_CONTEXT.get('purpose', ''), type=type, reader='1', spectra=n,
               given=sum(v is not None for v in out),
               area_method='|'.join(m for m in chosen if m), error_method='', error_scale='',
               fallback='', filled='; '.join('%s (%d)' % kv for kv in filled.items()),
               cell='', cell_conditions='', cell_levels='', choice_reason='',
               recognition=' | '.join('%s: %s' % kv for kv in reasons.items()), notes='; '.join(notes))
    row.update({'recognised_' + a: levels.get(a, xc.UNKNOWN) for a in xc.AXES})
    _log(row)
    return out


# ---- the log ---------------------------------------------------------------------------------------------------

def _sort_key(r):
    rep = str(r.get('replicate', ''))
    return (r.get('purpose', ''), r.get('condition', ''), int(rep) if rep.isdigit() else -1, rep, r.get('type', ''),
            r.get('reader', ''))


def write_log(path, rows=None):
    """Write ``rows`` (default ``LOG``) as the log file, sorted by purpose, condition, replicate and type."""
    rows = sorted(LOG if rows is None else rows, key=_sort_key)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLUMNS, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in LOG_COLUMNS})
    return path


def clear_parts(folder):
    for p in glob.glob(os.path.join(folder, 'recommend_log.part*.csv')):
        os.remove(p)


def merge_logs(folder):
    """Join the workers' part files in ``folder`` into ``recommend_log.csv`` (sorted) and remove them. Returns the
    log's path, or None where no part was written."""
    parts = sorted(glob.glob(os.path.join(folder, 'recommend_log.part*.csv')))
    if not parts:
        return None
    rows = []
    for p in parts:
        with open(p, encoding='utf-8', newline='') as f:
            rows += list(csv.DictReader(f))
    path = write_log(os.path.join(folder, LOG_FILE), rows)
    for p in parts:
        os.remove(p)
    return path


# ---- the recognition on the tuning half (where the recogniser's thresholds were set) -----------------------------

TUNING_RECOGNITION = os.path.join('docs', 'studies', 'fitbench', 'recognition_tuning.csv')
TUNING_REPLICATES = (5, 2)          # replicates 0.. of each synthetic condition and of each blank's with a line
RECOGNITION_COLUMNS = (('bench', 'condition', 'replicate') + tuple('truth_' + a for a in xc.AXES)
                       + tuple('recognised_' + a for a in xc.AXES))


def _conditions_csv(run):
    with open(os.path.join(_ROOT, 'docs', 'studies', 'fitbench', 'equal_terms', run, 'conditions.csv'),
              encoding='utf-8', newline='') as f:
        return {r['condition']: r for r in csv.DictReader(f)}


def tuning_recognition(replicates=TUNING_REPLICATES):
    """[row] of the recogniser on the bench's tuning half only (rules.make_split of the committed runs): every
    tuning synthetic spectrum condition of the grid (conditions.csv of grid_synthetic), every tuning XFNTR curve
    (xrf_shootout.series_conditions, its truth fitbench.levels.curve) and every tuning blank's
    condition with a line (grid_blanks), the bench's own draws (its seeds) for replicates 0 .. n-1, recognised as
    the recommender does (``recognised``), beside the levels its truth implies (fitbench.levels). The recogniser's
    thresholds were set on these spectra (lss_core/fitcore/xrf_conditions.py's docstring)."""
    from fitbench import levels as L, paired
    import xrf_blanks as xb
    import xrf_shootout as xs
    split = rules.make_split(paired.default_data())
    out = []

    def add(bench, name, rep, cond, spectra, counts, row, truth=None):
        lv, _ = recognised(cond, spectra, counts)
        truth = truth if truth is not None else L.levels(None, row)
        r = dict(bench=bench, condition=name, replicate=rep)
        r.update({'truth_' + a: truth.get(a, xc.UNKNOWN) for a in xc.AXES})
        r.update({'recognised_' + a: lv.get(a, xc.UNKNOWN) for a in xc.AXES})
        out.append(r)

    syn, conds = _conditions_csv('grid_synthetic'), xs.conditions()
    for name in syn:
        if split.half('synthetic', 'scores', name) != rules.TUNING or name not in conds:
            continue
        cond = conds[name]
        spec, ci = cond.spectrum(), xs.condition_index(name)
        for rep in range(replicates[0]):
            rng = np.random.default_rng([xs.SEED, ci, rep])
            counts = [spec.draw(rng) for _ in range(cond.series)]
            add('synthetic', name, rep, cond, [spec] * cond.series, counts, syn[name])
    curves = xs.series_conditions()
    for name, _, half in split.synthetic.get('series', ()):
        if half != rules.TUNING or name not in curves:
            continue
        sc = curves[name]
        spectra, _ = sc.spectra()
        ci = xs.series_index(name)
        for rep in range(replicates[0]):
            rng = np.random.default_rng([20261126, ci, rep])          # xrf_shootout.run_series' draws
            counts = [s.draw(rng) for s in spectra]
            add('synthetic', name, rep, sc.cond, spectra, counts, None, L.curve(None, name, 'xfntr'))
    bl = _conditions_csv('grid_blanks')
    names = [c for c in bl if split.half('blanks', 'scores', c) == rules.TUNING]
    design = xb.design(tuple(dict.fromkeys(c.split('|', 1)[0] for c in names)))
    for name in names:
        bc = design[name]
        if bc.photons <= 0:
            continue
        spec, ci, n = bc.spectra(), xb.condition_index(name), bc.cond.series
        for rep in range(replicates[1]):
            rng = np.random.default_rng([xb.SEED, 13, ci, rep])
            counts = [bc.draw(spec, rng) for _ in range(n)]
            add('blanks', name, rep, bc.cond, [spec] * n, counts, bl[name])
    return out


def write_recognition(path, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=RECOGNITION_COLUMNS, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return path


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='the recogniser on the tuning half (the recommender page\'s table)')
    ap.add_argument('--tuning-recognition', action='store_true', required=True,
                    help='recognise the tuning half\'s spectra and write %s' % TUNING_RECOGNITION)
    ap.add_argument('--out', default=None, help='the file to write (default %s)' % TUNING_RECOGNITION)
    a = ap.parse_args()
    print('wrote', write_recognition(a.out or os.path.join(_ROOT, TUNING_RECOGNITION), tuning_recognition()))
