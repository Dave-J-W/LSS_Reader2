"""The paired "helps or hinders" table of the equal-terms grid (fitbench.grid), and its page.

    pairs(scores_rows, robust_rows=(), variants=None) -> [pair]
    judge(experiment, pair) -> {'verdict', 'scores', 'recommended', 'indicative'}
    verdict(experiment, pair) -> 'helps' | 'hinders' | 'mixed' | 'no clear change' | 'not scored'
    page(data) -> the Markdown of docs/studies/fitbench/equal_terms.md
    python -m fitbench equal-terms [--synthetic DIR] [--blanks DIR] [--out FILE]

**A pair** is one one-factor change (engine, choice, option: base id -> variant id) on one condition (or XFNTR
curve), the variant's scores beside the base's. Both rows must come from the same run and the same condition, so
both methods fitted the same spectra (the tools draw a condition's spectra from the seed and the condition alone).
A row's run is its ``run`` key (``load`` sets it to the run's id).

**A verdict** compares each score of the experiment type (fitbench.experiments: ``scores``), and the failure rate
for every type, each in its own direction, as how far from ideal it is (lower for the better method):

- bias: |bias|;
- precision: the SD of the estimates (``sd``);
- pull SD: |pull SD - 1|. Plain or robust is decided once per pair: the robust pull SD (robust.csv) for both
  rows if either has failed / n >= 0.5, else the plain one for both. If the robust pull SD is then missing on
  either side, the pull SD is "not scored";
- coverage: |coverage_68 - 0.68| (robust.csv);
- worst point: the worst point; chi-squared of the shape: |chi2/dof - 1|;
- false signal (detection limit): the detection threshold |mean| + 3 SD of the estimates on the bare blanks,
  with refusals and failures folded in as zero estimates (zero.csv's n, failed, false_per100 and false_sd):
  with k = n - failed fitted, mean m and SD s of the fitted, the mean over all n is M = m k / n and the SD
  S = sqrt(((k - 1) s^2 + k m^2 - n M^2) / (n - 1)); its standard error sqrt(SE(M)^2 + 9 SE(S)^2) with
  SE(M) = S / sqrt(n) and SE(S) = S / sqrt(2 (n - 1));
- failure rate: failed / n, refusals counted as failures, for every type whose rows carry n and failed (time
  series, single spectrum; the detection limit on the weakest line; XFNTR curves with n = repeats x points from
  series.csv). A clear rise in failures is "hinders";
- detection power: no score file gives it yet, so it is "not scored".

**A change counts only if it is clear.** For bias: the change in |bias| is more than 2 x sqrt(se1^2 + se2^2),
from ``bias_se``. For the others: the change is more than 10 % of the larger of the two values, and more than the
score's own spread between the two halves of the series, taken as 2 x sqrt(se1^2 + se2^2) with each standard
error from the row's counts (the score files give no halves; for two halves of n fits the expected difference of
a score is twice its standard error):

- an SD (precision, pull SD): SD / sqrt(2 (n_fit - 1)); a robust pull SD (1.4826 x MAD) SD / sqrt(2 x 0.37
  (n_fit - 1)), 0.37 being the median absolute deviation's efficiency;
- a fraction p of n (coverage, failure rate): sqrt(max(p (1 - p), 1/n) / n);
- the detection threshold: as above;
- chi2/dof: chi2_dof x sqrt(2 / dof), dof = the curve's strong points (truth >= 100 photons, series.csv) - 1 for
  the one free scale; without series.csv, no standard error and a relative rule of 50 % instead of 10 %;
- the worst point: no standard error in the file, so the 10 % rule alone; an XFNTR verdict resting on the worst
  point alone is marked indicative.

**A score one side gives and the other cannot:** if the base gives it and the variant cannot, the variant is
worse in it; the other way round, better. Both missing: "not scored". (The pull SD in robust mode is the
exception above.)

A score that improves clearly while none worsens clearly "helps"; one that worsens clearly while none improves
"hinders"; both: "mixed"; none clear: "no clear change". A pair none of whose scores can be given is "not scored".

**Which data scores which type:** the synthetic bench's scores.csv scores the time series and the single
spectrum, its series_scores.csv the XFNTR curves; the blanks bench's scores.csv scores the time series and the
single spectrum, and its zero.csv with the weakest line of each blank, target and background (the smallest
nonzero ratio in scores.csv) the detection limit. EXAFS has no data yet. A pair whose variant or base makes a
choice outside the type's ``appropriate`` is marked "not recommended for this type", and still shown."""
import argparse
import csv
import math
from collections import Counter
from pathlib import Path

from fitbench import ROOT, adapters, grid, levels as L
from fitbench.choices import CHOICES
from fitbench.engines import ENGINES
from fitbench.experiments import EXPERIMENTS

PAGE = 'docs/studies/fitbench/equal_terms.md'

HELPS, HINDERS, MIXED, NO_CHANGE, NOT_SCORED = 'helps', 'hinders', 'mixed', 'no clear change', 'not scored'
VERDICTS = (HELPS, HINDERS, MIXED, NO_CHANGE, NOT_SCORED)
NOT_RECOMMENDED = 'not recommended for this type'
INDICATIVE = 'indicative'

CLEAR_SIGMAS = 2.0           # a clear change: more than 2 x the combined standard error
CLEAR_RELATIVE = 0.10        # ... and (except bias) more than 10 % of the larger value
CLEAR_RELATIVE_NO_DOF = 0.50  # chi2/dof without its number of points: 50 % alone
COVERAGE_TARGET = 0.68
MAD_EFFICIENCY = 0.37        # the variance of 1.4826 x MAD is that of the SD / 0.37 for normal data
ROBUST_WHEN_FAILED = 0.5     # the robust pull SD for both rows where either has at least half its fits failed
THRESHOLD_SDS = 3.0          # the detection threshold: |mean| + 3 SD on the bare blanks
STRONG_PHOTONS = 100         # a curve's strong points, as the shootout's series_score takes them

ROBUST_FIELDS = ('median_rel', 'median_pull', 'robust_pull_sd', 'coverage_68')
FILES = ('scores.csv', 'robust.csv', 'series_scores.csv', 'series.csv', 'zero.csv', 'conditions.csv')

# experiment type -> bench -> the rows that score it
DATA = {
    'time_series': {'synthetic': 'scores', 'blanks': 'scores'},
    'single_spectrum': {'synthetic': 'scores', 'blanks': 'scores'},
    'xfntr': {'synthetic': 'series'},
    'detection_limit': {'blanks': 'detection'},
    'exafs': {},
}
DATA_WORDS = {'scores': 'the condition scores (with the robust scores)',
              'series': 'the curve scores (with the curves\' points)',
              'detection': 'the bare-blank scores with the weakest line of each blank'}
UNIT_WORDS = {'scores': 'conditions', 'series': 'curves', 'detection': 'bare-blank conditions'}
BENCH_LABEL = {'synthetic': 'synthetic spectra', 'blanks': 'real blanks with a synthetic line'}
AXIS_WORDS = {'signal': 'signal', 'scatter_proximity': 'closeness to the excitation scatter',
              'family_lines': 'family lines', 'neighbours': 'neighbours', 'detector': 'detector',
              'calibration': 'calibration'}
SCORE_WORDS = {'bias': 'bias', 'precision': 'precision (SD)', 'pull_sd': 'pull SD', 'coverage': 'coverage (68 %)',
               'worst_point': 'worst point', 'shape_chi2': 'chi-squared of the shape',
               'false_signal': 'false signal (detection threshold |mean| + 3 SD)',
               'detection_power': 'detection power', 'failure_rate': 'failure rate'}
ENGINE_WORDS = {'reader': 'reader', 'xeray': 'XeRay', 'pymca': 'PyMca', 'pyxrf': 'PyXRF', 'larch': 'Larch'}

_EXPERIMENT = {x.id: x for x in EXPERIMENTS}
_OPTION = {(c.id, o.id): o.label for c in CHOICES for o in c.options}
_CHOICE = {c.id: c.label for c in CHOICES}


# ---- reading --------------------------------------------------------------------------------------------------

def _read(path):
    path = Path(path)
    if not path.exists():
        return None
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def _curve_counts(series_points):
    """{(series, method): (points, strong points)} from series.csv's rows."""
    out = {}
    for p in series_points or ():
        k = (p.get('series', ''), p.get('method', ''))
        pts, strong = out.get(k, (0, 0))
        try:
            s = float(p.get('truth', '')) >= STRONG_PHOTONS
        except ValueError:
            s = False
        out[k] = (pts + 1, strong + s)
    return out


def load(folder, run_id):
    """A run folder's files as row lists (None where a file is absent), each row with its ``run``. The curves'
    rows (series_scores.csv) get their series as ``condition`` and, where series.csv gives the curve's points,
    ``n`` (repeats x points, the spectra behind ``failed``), ``points`` and ``dof`` (strong points - 1)."""
    out = {}
    for name in FILES:
        rows = _read(Path(folder) / name)
        if rows is not None:
            for r in rows:
                r['run'] = run_id
                if name == 'series_scores.csv':
                    r.setdefault('condition', r.get('series', ''))
        out[name] = rows
    counts = _curve_counts(out.get('series.csv'))
    for r in out.get('series_scores.csv') or ():
        c = counts.get((r.get('series', ''), r.get('method', '')))
        reps = _f(r, 'reps')
        if c and reps:
            r.setdefault('n', str(int(reps) * c[0]))
            r.setdefault('points', str(c[0]))
            r.setdefault('dof', str(max(c[1] - 1, 1)))
    return out


def _f(row, key):
    try:
        v = float(row[key])
    except (KeyError, TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _key(row):
    return (row.get('run', ''), row['condition'], row['method'])


def merged(scores_rows, robust_rows=()):
    """The score rows, each with its robust.csv fields (same run, condition and method) added."""
    robust = {_key(r): r for r in robust_rows or ()}
    out = []
    for r in scores_rows:
        m = dict(r)
        extra = robust.get(_key(r))
        if extra:
            for k in ROBUST_FIELDS:
                m.setdefault(k, extra.get(k, ''))
        out.append(m)
    return out


def _ratio(row):
    r = _f(row, 'ratio')
    if r is None:
        r = _f({'x': row['condition'].rsplit('|', 1)[-1]}, 'x')
    return r


def detection_rows(scores_rows, zero_rows):
    """One row per bare-blank condition and method (zero.csv), with the weakest line's n and failed beside it as
    ``weak_n``, ``weak_failed`` and ``weak_condition``: the weakest line is the smallest nonzero ratio of the same
    blank, target and background (the condition without its last field), from the same run."""
    weakest = {}
    for r in scores_rows or ():
        ratio = _ratio(r)
        if ratio is None or ratio <= 0:
            continue
        k = (r.get('run', ''), r['condition'].rsplit('|', 1)[0], r['method'])
        if k not in weakest or ratio < weakest[k][0]:
            weakest[k] = (ratio, r)
    out = []
    for z in zero_rows or ():
        row = dict(z)
        w = weakest.get((z.get('run', ''), z['condition'].rsplit('|', 1)[0], z['method']))
        if w:
            row.update(weak_n=w[1].get('n', ''), weak_failed=w[1].get('failed', ''),
                       weak_condition=w[1]['condition'])
        out.append(row)
    return out


# ---- pairs ----------------------------------------------------------------------------------------------------

def _all_variants():
    out = []
    for b in grid.BENCHES:
        for v in grid.variants(b):
            if v not in out:
                out.append(v)
    return out


def pairs(scores_rows, robust_rows=(), variants=None):
    """For each one-factor variant and each condition: the variant's row beside its base's, both from the same
    run and condition (the same draws). ``variants``: ``grid.Variant`` entries (default: both benches')."""
    rows = merged(scores_rows, robust_rows)
    index = {_key(r): r for r in rows}
    places = []
    for r in rows:
        place = (r.get('run', ''), r['condition'])
        if place not in places:
            places.append(place)
    out = []
    for v in (_all_variants() if variants is None else variants):
        for run, cond in places:
            a, b = index.get((run, cond, v.base)), index.get((run, cond, v.method))
            if a is not None and b is not None:
                out.append(dict(engine=v.engine, choice=v.choice, option=v.option, base=v.base, method=v.method,
                                run=run, condition=cond, a=a, b=b))
    return out


# ---- scores and verdicts --------------------------------------------------------------------------------------

def _counts(row, prefix=''):
    n, failed = _f(row, prefix + 'n'), _f(row, prefix + 'failed')
    if n is None or failed is None or n <= 0:
        return None, None
    return n, failed


def _sd_se(sd, n_fit, efficiency=1.0):
    return sd / math.sqrt(2 * efficiency * (n_fit - 1)) if n_fit and n_fit > 1 else None


def _fraction_se(p, n):
    return math.sqrt(max(p * (1 - p), 1 / n) / n)


def _mostly_failed(row):
    n, failed = _counts(row)
    return n is not None and failed / n >= ROBUST_WHEN_FAILED


def threshold(row):
    """The detection threshold on the bare blanks with refusals and failures as zero estimates:
    ``(threshold, standard error, mean over all n, SD over all n, n, failed)`` or None (see the module's
    docstring for the formulas)."""
    n, failed = _counts(row)
    if n is None:
        return None
    k = n - failed
    if k <= 0:
        mean_all = sd_all = 0.0
    else:
        m, s = _f(row, 'false_per100'), _f(row, 'false_sd')
        if m is None or (s is None and k > 1):
            return None
        s = s or 0.0
        mean_all = m * k / n
        var = ((k - 1) * s * s + k * m * m - n * mean_all * mean_all) / (n - 1) if n > 1 else 0.0
        sd_all = math.sqrt(max(var, 0.0))
    se_mean = sd_all / math.sqrt(n)
    se_sd = sd_all / math.sqrt(2 * (n - 1)) if n > 1 else 0.0
    t = abs(mean_all) + THRESHOLD_SDS * sd_all
    return t, math.sqrt(se_mean ** 2 + (THRESHOLD_SDS * se_sd) ** 2), mean_all, sd_all, n, failed


def score(name, row, robust=None):
    """``(value, how far from ideal, standard error | None, note)`` of a score from a row, or None where the row
    cannot give it; how far from ideal is lower for the better method. ``robust`` (the pull SD only): True for
    the robust pull SD, False for the plain one, None to decide from this row alone."""
    n, failed = _counts(row)
    n_fit = n - failed if n is not None else None
    if name == 'bias':
        b = _f(row, 'bias')
        return None if b is None else (b, abs(b), _f(row, 'bias_se'), '')
    if name == 'precision':
        sd = _f(row, 'sd')
        return None if sd is None else (sd, sd, _sd_se(sd, n_fit), '')
    if name == 'pull_sd':
        if robust is None:
            robust = _mostly_failed(row)
        if robust:
            p = _f(row, 'robust_pull_sd')
            return None if p is None else (p, abs(p - 1), _sd_se(p, n_fit, MAD_EFFICIENCY), 'robust pull SD')
        p = _f(row, 'pull_sd')
        return None if p is None else (p, abs(p - 1), _sd_se(p, n_fit), '')
    if name == 'coverage':
        c = _f(row, 'coverage_68')
        if c is None:
            return None
        return c, abs(c - COVERAGE_TARGET), (_fraction_se(c, n_fit) if n_fit else None), ''
    if name == 'worst_point':
        w = _f(row, 'worst')
        return None if w is None else (w, abs(w), None, '')
    if name == 'shape_chi2':
        c = _f(row, 'chi2_dof')
        if c is None:
            return None
        dof = _f(row, 'dof')
        return c, abs(c - 1), (c * math.sqrt(2 / dof) if dof else None), ('%d degrees of freedom' % dof
                                                                         if dof else '')
    if name == 'false_signal':
        t = threshold(row)
        if t is None:
            return None
        return t[0], t[0], t[1], 'mean %s, SD %s over all %d, %d failed taken as 0' % (_g(t[2]), _g(t[3]), t[4],
                                                                                         t[5])
    if name == 'failure_rate':
        wn, wf = _counts(row, 'weak_')
        if wn is not None:
            p = wf / wn
            return p, p, _fraction_se(p, wn), 'on the weakest line, %s' % row.get('weak_condition', '')
        if 'false_per100' in row:
            return None        # a bare-blank row without its weakest line
        if n is None:
            return None
        p = failed / n
        return p, p, _fraction_se(p, n), ''
    if name == 'detection_power':
        d = _f(row, 'detection_power')
        return None if d is None else (d, 1 - d, None, '')
    return None


def _blank(name, **kw):
    out = dict(score=name, a=None, b=None, change=None, threshold=None, relative=None, verdict=NOT_SCORED,
               missing=None, note='')
    out.update(kw)
    return out


def compare(name, a, b):
    """One score of a pair: ``{'score', 'a', 'b', 'change', 'threshold', 'relative', 'verdict', 'missing',
    'note'}``; the change is the variant's distance from ideal minus the base's. ``missing``: 'base' or 'variant'
    where only one side gives the score."""
    robust = None
    if name == 'pull_sd':
        robust = _mostly_failed(a) or _mostly_failed(b)
    sa, sb = score(name, a, robust), score(name, b, robust)
    if robust:
        na, fa = _counts(a)
        nb, fb = _counts(b)
        note = 'robust pull SD for both: %d of %d fits failed on the base, %d of %d on the variant' % (
            fa or 0, na or 0, fb or 0, nb or 0)
        if sa is None or sb is None:
            return _blank(name, a=sa, b=sb, note=note + '; the robust pull SD is missing, so not scored')
    else:
        note = ''
    out = _blank(name, a=sa, b=sb, note=note)
    if sa is None and sb is None:
        return out
    if sa is None or sb is None:
        side = 'variant' if sb is None else 'base'
        out.update(missing=side, verdict=HINDERS if side == 'variant' else HELPS,
                   note='the %s gives no %s' % (side, SCORE_WORDS[name].split(' (')[0]))
        return out
    d = sb[1] - sa[1]
    spread = (CLEAR_SIGMAS * math.sqrt(sa[2] ** 2 + sb[2] ** 2)
              if sa[2] is not None and sb[2] is not None else None)
    scale = max(abs(sa[0]), abs(sb[0]))
    frac = CLEAR_RELATIVE_NO_DOF if name == 'shape_chi2' and spread is None else CLEAR_RELATIVE
    relative = frac * scale
    if name == 'bias' and spread is not None:
        clear = abs(d) > spread
        relative = None
    else:
        clear = scale > 0 and abs(d) > relative and (spread is None or abs(d) > spread)
    out.update(change=d, threshold=spread, relative=relative, fraction=frac,
               verdict=(HELPS if d < 0 else HINDERS) if clear else NO_CHANGE)
    return out


def _experiment(x):
    return _EXPERIMENT[x] if isinstance(x, str) else x


def recommended(experiment, method_id):
    """False when the method makes a choice outside the type's ``appropriate``."""
    x = _experiment(experiment)
    try:
        c = adapters.choices_of(method_id)
    except (ValueError, KeyError):
        return True
    return all(c.get(ch) in opts for ch, opts in x.appropriate.items() if c.get(ch) is not None)


def scored(experiment):
    """The scores a type is judged on: its own, and the failure rate for every type with data."""
    x = _experiment(experiment)
    s = tuple(x.scores)
    return s if 'failure_rate' in s or not DATA.get(x.id) else s + ('failure_rate',)


def judge(experiment, pair):
    """The pair's verdict for the type, with each score's comparison, whether it is recommended, and whether it
    is indicative (an XFNTR verdict resting on the worst point alone)."""
    x = _experiment(experiment)
    if not DATA.get(x.id):          # no bench has data of the type (EXAFS): rows of another type cannot score it
        scores = [_blank(s) for s in x.scores]
    else:
        scores = [compare(s, pair['a'], pair['b']) for s in scored(x)]
    seen = {s['verdict'] for s in scores}
    if seen <= {NOT_SCORED}:
        v = NOT_SCORED
    elif HELPS in seen and HINDERS in seen:
        v = MIXED
    elif HELPS in seen:
        v = HELPS
    elif HINDERS in seen:
        v = HINDERS
    else:
        v = NO_CHANGE
    clear = {s['score'] for s in scores if s['verdict'] in (HELPS, HINDERS)}
    ok = recommended(x, pair['method']) and recommended(x, pair['base'])
    return dict(verdict=v, scores=scores, recommended=ok,
                indicative=x.id == 'xfntr' and clear == {'worst_point'})


def verdict(experiment, pair):
    """'helps', 'hinders', 'mixed', 'no clear change' or 'not scored' (see the module's docstring)."""
    return judge(experiment, pair)['verdict']


# ---- the page -------------------------------------------------------------------------------------------------

def _cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def _table(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '|'.join('---' for _ in header) + '|']
    return out + ['| ' + ' | '.join(_cell(c) for c in r) + ' |' for r in rows]


def _g(v):
    return '' if v is None else '%.3g' % v


def _option(ch, o):
    return 'does not apply' if o is None else _OPTION.get((ch, o), o)


def _setting(ch, o):
    """A choice and its option in words: 'line shape: Gaussian with tails'."""
    return '%s: %s' % (_CHOICE[ch].lower(), _option(ch, o))


def _change_label(pair_or_variant, base_choices):
    g = pair_or_variant
    engine, ch, o = (g['engine'], g['choice'], g['option']) if isinstance(g, dict) else (g.engine, g.choice,
                                                                                       g.option)
    return '%s, %s: %s → %s' % (ENGINE_WORDS.get(engine, engine), _CHOICE[ch].lower(),
                                _option(ch, base_choices[engine][ch]), _option(ch, o))


def _why(bench, e, ch, o, base_choices):
    """A not-runnable change's reason in words, and the nearest id the tools run (for the appendix) or None."""
    if (e, ch, o) in grid.CONFOUNDED:
        return grid.CONFOUNDED[(e, ch, o)], None
    left = grid.LEFT_OUT.get(bench, {})
    if (e, ch, o) in left:
        return left[(e, ch, o)], None
    asked = dict(base_choices[e], **{ch: o})
    _, nearest, diff = adapters.gap(e, asked)
    if nearest is None:
        return 'the tool has no knob for it yet: nothing it runs has %s with the base\'s other choices' % (
            _setting(ch, o)), None
    return ('the tool has no knob for it yet: the nearest it can run with %s also has %s' % (
        _setting(ch, o), '; '.join('%s instead of %s' % (_setting(c, has), _option(c, want))
                                   for c, has, want in diff))), nearest


def _rows_for(kind, d):
    if kind == 'scores':
        return d.get('scores.csv') or [], d.get('robust.csv') or []
    if kind == 'series':
        return d.get('series_scores.csv') or [], []
    return detection_rows(d.get('scores.csv'), d.get('zero.csv')), []


def _levels(kind, d, pair):
    if kind == 'series':
        return L.curve(None, pair['condition'], 'xfntr')
    conds = {r['condition']: r for r in d.get('conditions.csv') or []}
    return L.levels(None, conds.get(pair['condition'], {}))


def _where(counter):
    parts = []
    for axis in AXIS_WORDS:
        lv = sorted((level, n) for (a, level), n in counter.items() if a == axis)
        if lv:
            parts.append('%s %s' % (AXIS_WORDS[axis], ', '.join('%s %d' % (level.replace('_', ' '), n)
                                                                 for level, n in lv)))
    return '; '.join(parts)


def _judged(x, kind, d):
    """[(pair, judgement, levels)] of a type on a bench's data."""
    rows, robust = _rows_for(kind, d)
    out = []
    for p in pairs(rows, robust):
        out.append((p, judge(x, p), _levels(kind, d, p)))
    return out


def _type_table(x, judged, base_choices):
    groups = {}
    for p, j, lv in judged:
        k = (p['engine'], p['choice'], p['option'], p['base'], p['method'])
        g = groups.setdefault(k, dict(pair=p, counts=Counter(), helps=Counter(), hinders=Counter(),
                                      notes=Counter(), ok=j['recommended']))
        g['counts'][j['verdict']] += 1
        if j['indicative']:
            g['notes']['indicative: resting on the worst point alone'] += 1
        for s in j['scores']:
            if s['missing']:
                g['notes'][s['note']] += 1
        for axis, level in lv.items():
            if axis in AXIS_WORDS and level != L.UNKNOWN and j['verdict'] in (HELPS, HINDERS):
                g[j['verdict']][(axis, level)] += 1
    rows = []
    for k, g in groups.items():
        c = g['counts']
        notes = ([] if g['ok'] else [NOT_RECOMMENDED]) + ['%s (%d)' % (t, n) for t, n in sorted(g['notes'].items())]
        rows.append((_change_label(g['pair'], base_choices), c[HELPS], c[HINDERS], c[MIXED], c[NO_CHANGE],
                     c[NOT_SCORED], _where(g[HELPS]), _where(g[HINDERS]), '; '.join(notes)))
    return _table(('Choice change', 'helps', 'hinders', 'mixed', 'no clear change', 'not scored',
                   'where it helps (count by level)', 'where it hinders', 'notes'), rows)


def _rule(s):
    a, b = s['a'], s['b']
    big = _g(max(abs(a[0]), abs(b[0])))
    pct = '%d %%' % round(100 * s.get('fraction', CLEAR_RELATIVE))
    if s['threshold'] is not None and s['relative'] is not None:
        return 'more than %s (%s of %s) and more than 2 × √(%s² + %s²) = %s' % (
            _g(s['relative']), pct, big, _g(a[2]), _g(b[2]), _g(s['threshold']))
    if s['threshold'] is not None:
        return 'more than 2 × √(%s² + %s²) = %s' % (_g(a[2]), _g(b[2]), _g(s['threshold']))
    return 'more than %s (%s of %s; no standard error)' % (_g(s['relative']), pct, big)


def _worked(examples, base_choices):
    """A pair with a clear verdict, every score's numbers: preferably one whose clear score has both rules (10 %
    and the spread), so the whole chain shows; else any clear one; else the first pair."""
    def full(e):
        return any(s['verdict'] in (HELPS, HINDERS) and s['threshold'] is not None and s['relative'] is not None
                   for s in e[2]['scores'])
    pick = (next((e for e in examples if full(e)), None)
            or next((e for e in examples if e[2]['verdict'] in (HELPS, HINDERS, MIXED)), None)
            or (examples[0] if examples else None))
    if pick is None:
        return ['No pair has been scored yet, so there is no worked example: the grid has not been run.', '']
    x, p, j, bench = pick
    out = ['**A worked pair.** %s, %s, condition `%s`: %s, the same spectra for both.' % (
        _short(x), BENCH_LABEL[bench], p['condition'], _change_label(p, base_choices)), '']
    rows = []
    for s in j['scores']:
        a, b = s['a'], s['b']
        notes = '; '.join(t for t in ((a[3] if a else ''), (b[3] if b else ''), s['note']) if t)
        if a is None or b is None:
            rows.append((SCORE_WORDS[s['score']], _g(a and a[0]), _g(b and b[0]), '', '', notes, s['verdict']))
            continue
        rows.append((SCORE_WORDS[s['score']], '%s (%s from ideal)' % (_g(a[0]), _g(a[1])),
                     '%s (%s from ideal)' % (_g(b[0]), _g(b[1])), '%+.3g' % s['change'], _rule(s), notes,
                     s['verdict']))
    out += _table(('Score', 'base', 'variant', 'change in how far from ideal', 'clear if the change is', 'note',
                   'verdict'), rows)
    out += ['', 'So the pair %s for this type%s%s.' % (
        {HELPS: 'helps', HINDERS: 'hinders', MIXED: 'is mixed (one score better, another worse)',
         NO_CHANGE: 'makes no clear change', NOT_SCORED: 'is not scored'}[j['verdict']],
        ' (indicative: it rests on the worst point alone)' if j['indicative'] else '',
        '' if j['recommended'] else ', though it is not recommended for this type'), '']
    return out


def _short(x):
    return x.label.split(' (')[0].split(' / ')[0]


def _bench_of(run):
    return 'blanks' if 'blanks' in run.args else 'synthetic'


def page(data):
    """The page's Markdown. ``data``: {bench: ``load(folder, run_id)`` or None (not run yet)}; the runs' folders
    and commands come from fitbench.runs.GRID_RUNS."""
    from fitbench.runs import GRID_RUNS
    base_choices = {e: adapters.choices_of(m) for e, m in grid.GRID_BASE.items()}
    lines = ['# Equal terms: does each choice help or hinder?', '',
             'Written by the fitbench program from the equal-terms grid\'s results; not edited by hand (the '
             'command, the method ids and the code behind each step are in the appendix at the end). Each engine '
             'starts from a base and changes one choice at a time. Every change is scored against its base on the '
             'same spectra, condition by condition, by the experiment type\'s own win condition. How a verdict is '
             'made is at the end, with a worked pair.', '',
             '## The bases', '',
             'Each engine\'s base makes the same choices as its reference method, run through the tuned version '
             'of its fit, which has a setting for every knob. Starting from it, each change keeps every other knob '
             'setting the same. For PyMca the untuned fit is the same computation as the base. For XeRay and '
             'Larch the untuned fit differs from the base only in the error it reports, so it appears below as '
             'that change. For PyXRF the untuned fit is a different computation, so its one different choice (no '
             'error reported) cannot be made as one factor and is listed as not runnable.', '']
    lines += _table(('Engine', 'Runnable one-factor changes (synthetic / blanks)'),
                    [(ENGINE_WORDS[e], '%d / %d' % (sum(v.engine == e for v in grid.variants('synthetic')),
                                                    sum(v.engine == e for v in grid.variants('blanks'))))
                     for e in grid.GRID_BASE])
    lines += ['', '## The runs', '']
    for r in GRID_RUNS:
        bench = _bench_of(r)
        state = 'scored below' if data.get(bench) and data[bench].get('scores.csv') is not None else 'not run yet'
        lines += ['- %s: %s.' % (BENCH_LABEL[bench][:1].upper() + BENCH_LABEL[bench][1:], state)]
    lines += ['', 'The synthetic bench runs every condition and XFNTR curve, 20 series of 10 spectra each (10 '
                  'repeats per curve); the blanks bench the five held-out blanks, 20 series of 10 per condition. On '
                  'the blanks bench Larch fitting each spectrum alone is left out: it takes hours there.', '']
    examples = []
    for x in EXPERIMENTS:
        words = [SCORE_WORDS[s] for s in scored(x)]
        lines += ['## %s' % x.label, '', 'Scores: %s. %s' % (', '.join(words), x.win_condition), '']
        if x.id == 'xfntr':
            lines += ['Honest errors per point are not judged yet: the curve file has no pull column, so the pull '
                      'SD is "not scored" for every curve. A verdict that rests on the worst point alone is marked '
                      'indicative.', '']
        kinds = DATA[x.id]
        if not kinds:
            lines += ['No data yet: neither bench has spectra of this type.', '']
            continue
        for bench in grid.BENCHES:
            lines += ['### %s' % BENCH_LABEL[bench][:1].upper() + BENCH_LABEL[bench][1:], '']
            kind = kinds.get(bench)
            if kind is None:
                lines += ['This bench has no data of this type.', '']
                continue
            d = data.get(bench)
            judged = _judged(x, kind, d) if d else []
            if not judged:
                lines += ['Not run yet: no pairs in %s.' % DATA_WORDS[kind], '']
                continue
            lines += ['From %s; each count is a number of %s.' % (DATA_WORDS[kind], UNIT_WORDS[kind]), '']
            if kind == 'series':
                lines += ['The level columns are empty: a curve carries only the series level (its conditions '
                          'change along the curve), not the condition levels the other types are broken down by.',
                          '']
            lines += _type_table(x, judged, base_choices) + ['']
            examples += [(x, p, j, bench) for p, j, _ in judged]
    lines += ['## Not runnable one-factor changes', '',
              'The changes from the bases that the tools cannot make, or cannot make as one factor, with why. Nothing '
              'is dropped silently.', '']
    nr, nearest = {}, {}
    for bench in grid.BENCHES:
        for e, ch, o, _ in grid.not_runnable(bench):
            why, near = _why(bench, e, ch, o, base_choices)
            nr.setdefault((e, ch, o, why), []).append(bench)
            if near:
                nearest[(e, ch, o)] = near
    lines += _table(('Change', 'Benches', 'Why'),
                    [(_change_label(dict(engine=e, choice=ch, option=o), base_choices), ', '.join(b), why)
                     for (e, ch, o, why), b in nr.items()])
    planned = {}
    for e, ch, o, why in adapters.NOT_RUNNABLE:
        planned.setdefault((e, why), []).append(_setting(ch, o))
    labels = {g.id: g.label for g in ENGINES}
    lines += ['', 'The planned engines have no tool yet, so none of their options runs:', '']
    lines += _table(('Engine', 'Options it declares', 'Why'),
                    [(labels.get(e, e), '; '.join(opts), why) for (e, why), opts in planned.items()])
    lines += ['', '## How a verdict is made', '',
              'For each condition (or XFNTR curve), the variant and its base fitted the same spectra. Each score of '
              'the type is turned into how far it is from ideal, lower for the better method: |bias|; the SD of '
              'the estimates; |pull SD − 1|; |coverage − 0.68|; the worst point; |chi-squared − 1|; for the '
              'detection limit the detection threshold; and, for every type whose rows carry the number of spectra '
              'and of failures, the failure rate, refusals counted as failures (on the weakest line for the '
              'detection limit; for an XFNTR curve out of repeats × points). A clear rise in failures hinders. '
              'Detection power is not in any score file yet, so it is not scored.', '',
              'The pull SD is plain or robust for both rows of a pair, decided once: the robust pull SD (1.4826 × '
              'the median absolute deviation of the pulls) for both if either row has at least half its fits '
              'failed, else the plain pull SD for both. If the robust pull SD is then missing on either side, the '
              'pull SD is not scored.', '',
              'The detection threshold is |M| + 3 S, where M and S are the mean and SD of the estimates on the '
              'bare blanks over all n spectra, refusals and failures counted as estimates of 0: with k = n − '
              'failed fitted spectra of mean m and SD s, M = m k / n and S = √(((k − 1) s² + k m² − n M²) / '
              '(n − 1)). Its standard error is √(SE(M)² + 9 SE(S)²), with SE(M) = S / √n and SE(S) = S / '
              '√(2 (n − 1)).', '',
              'A change in a score counts only if it is clear. For bias: more than 2 × √(se₁² + se₂²), from the two '
              'rows\' standard errors of the bias. For the other scores: more than 10 % of the larger of the two '
              'values, and more than the score\'s own spread between two halves of the series, taken as '
              '2 × √(se₁² + se₂²) with each standard error from the row\'s counts: an SD, SD / √(2 (n − 1)), a '
              'robust one with the median absolute deviation\'s efficiency 0.37; a fraction p of n, '
              '√(max(p (1 − p), 1/n) / n), so that a fraction of 0 or 1 still has an error; the detection '
              'threshold, as above; chi-squared per degree of freedom, χ²/dof × √(2 / dof), with dof the curve\'s '
              'strong points (at least 100 photons) less one for the free scale. Where the curve\'s points are not '
              'in the results, chi-squared has no standard error and a change must exceed 50 % instead of 10 %. '
              'The worst point has no standard error, so for it the 10 % rule stands alone. The score files give '
              'no halves, hence the counts.', '',
              'A score one side gives and the other cannot (all its fits failed, say) counts against the side that '
              'cannot: worse for the variant if only the base gives it, better if only the variant does. The page '
              'says so in the notes ("the variant gives no pull SD"). A score neither side gives is "not scored", '
              'never guessed.', '',
              'Then the pair helps if some score improved clearly and none worsened clearly, hinders if the other '
              'way round, is mixed if both, and makes no clear change if no score moved clearly. A change outside '
              'the type\'s appropriate choices is marked "not recommended for this type" and still counted.', '',
              '**Caveat on the standard errors.** They treat the spectra as independent. For the engines with the '
              'series step, the ten spectra of a series share the fit of their sum, so the standard errors may be '
              'too small and a change may look clear when it is not. Pairing the two methods on the same draws '
              'works the other way, cancelling noise the two share. The net effect is not measured.', '']
    lines += _worked(examples, base_choices)
    lines += _appendix(data, base_choices, nearest)
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines) + '\n'


def _appendix(data, base_choices, nearest):
    from fitbench.runs import GRID_RUNS
    out = ['## Appendix: ids, code and commands', '',
           'The method ids are those the tools run (tests/tools/xrf_tune.py reads the tuned ones). The bases and '
           'the changes are made by fitbench.grid from fitbench.adapters; the experiment types, their scores and '
           'appropriate choices are in fitbench.experiments; the levels in fitbench.levels; the verdicts in '
           'fitbench.paired. The plain reference ids are in fitbench.adapters.REFERENCE.', '']
    out += _table(('Engine', 'Base id', 'Plain reference id'),
                  [(ENGINE_WORDS[e], '`%s`' % m, '`%s`' % adapters.REFERENCE[e]) for e, m in grid.GRID_BASE.items()])
    out += ['', 'Each change, with its ids:', '']
    rows = [(_change_label(v, base_choices), '`%s`' % v.base, '`%s`' % v.method) for v in _all_variants()]
    out += _table(('Choice change', 'Base id', 'Variant id'), rows)
    if nearest:
        out += ['', 'The nearest ids of the not runnable changes:', '']
        out += _table(('Change', 'Nearest id the tools run'),
                      [(_change_label(dict(engine=e, choice=ch, option=o), base_choices), '`%s`' % m)
                       for (e, ch, o), m in nearest.items()])
    out += ['', 'The runs (from the repository root, with the fitting environment\'s interpreter):', '']
    for r in GRID_RUNS:
        out += ['- `%s` (%s), seed %d: `python %s --out %s %s`' % (
            r.id, BENCH_LABEL[_bench_of(r)], r.seed, r.tool, r.folder.rsplit('/', 1)[0], ' '.join(r.args))]
    out += ['', 'The page: `python -m fitbench equal-terms`.', '']
    return out


def default_data():
    """{bench: load(folder, run id) or None} for the grid runs' committed folders."""
    from fitbench.runs import GRID_RUNS
    out = {}
    for r in GRID_RUNS:
        bench = _bench_of(r)
        out[bench] = load(ROOT / r.folder, r.id) if (ROOT / r.folder).is_dir() else None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m fitbench equal-terms',
                                 description='write the equal-terms page from the grid\'s results')
    ap.add_argument('--synthetic', default=None, help='the synthetic grid folder (default: the run\'s folder)')
    ap.add_argument('--blanks', default=None, help='the blanks grid folder (default: the run\'s folder)')
    ap.add_argument('--out', default=None, help='the page to write (default %s)' % PAGE)
    a = ap.parse_args(argv)
    data = default_data()
    for bench, folder in (('synthetic', a.synthetic), ('blanks', a.blanks)):
        if folder:
            data[bench] = load(folder, 'grid_' + bench)
    out = Path(a.out) if a.out else ROOT / PAGE
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page(data))
    print('wrote %s' % out)
    return 0
