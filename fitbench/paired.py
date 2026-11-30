"""The paired "helps or hinders" table of the equal-terms grid (fitbench.grid), and its page.

    pairs(scores_rows, robust_rows=(), variants=None) -> [pair]
    judge(experiment, pair) -> {'verdict', 'scores', 'recommended', ...}
    verdict(experiment, pair) -> 'helps' | 'hinders' | 'mixed' | 'no clear change' | 'not scored'
    page(data) -> the Markdown of docs/studies/fitbench/equal_terms.md
    python -m fitbench equal-terms [--synthetic DIR] [--blanks DIR] [--out FILE]

**A pair** is one one-factor change (engine, choice, option: base id -> variant id) on one condition, the
variant's scores beside the base's. Both rows must come from the same run and the same condition, so both
methods fitted the same spectra (the tools draw a condition's spectra from the seed and the condition alone).
A row's run is its ``run`` key (``load`` sets it to the run's id).

**A verdict** compares each score of the experiment type (fitbench.experiments: ``scores``), each in its own
direction, as a "badness" that is lower for the better method:

- bias: |bias|;
- precision: the SD of the estimates (``sd``);
- pull SD: |pull SD - 1|, with the robust pull SD (robust.csv) where at least half the fits fail;
- coverage: |coverage_68 - 0.68| (robust.csv);
- worst point: the worst point; chi-squared of the shape: |chi2/dof - 1|;
- false signal: |false signal on the bare blanks| (zero.csv);
- failure rate: failed / n, refusals counted as failures (for the detection limit: on the weakest line);
- detection power: no score file gives it yet, so it is "not scored".

**A change counts only if it is clear.** For bias: the change in |bias| is more than 2 x sqrt(se1^2 + se2^2),
from ``bias_se``. For the others: the change in badness is more than 10 % of the larger of the two values, and
more than the score's own spread between the two halves of the series, taken as 2 x sqrt(se1^2 + se2^2) with each
standard error from the row's counts (the score files give no halves; for two halves of n fits the expected
difference of a score is twice its standard error):

- an SD (precision, pull SD): SD / sqrt(2 (n_fit - 1)); a robust pull SD (1.4826 x MAD) SD / sqrt(2 x 0.37
  (n_fit - 1)), 0.37 being the median absolute deviation's efficiency;
- a fraction p of n (coverage, failure rate): sqrt(max(p (1 - p), 1/n) / n);
- the false signal: its own ``false_se``;
- the worst point and the chi-squared of the shape: no standard error in the file, so the 10 % rule alone.

A score that improves clearly while none worsens clearly "helps"; one that worsens clearly while none improves
"hinders"; both: "mixed"; none clear: "no clear change". A score a row cannot give is "not scored", never
guessed; a pair none of whose scores can be given is "not scored".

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

CLEAR_SIGMAS = 2.0           # a clear change: more than 2 x the combined standard error
CLEAR_RELATIVE = 0.10        # ... and (except bias) more than 10 % of the larger value
COVERAGE_TARGET = 0.68
MAD_EFFICIENCY = 0.37        # the variance of 1.4826 x MAD is that of the SD / 0.37 for normal data
ROBUST_WHEN_FAILED = 0.5     # the robust pull SD where at least half the fits fail

ROBUST_FIELDS = ('median_rel', 'median_pull', 'robust_pull_sd', 'coverage_68')
FILES = ('scores.csv', 'robust.csv', 'series_scores.csv', 'zero.csv', 'conditions.csv')

# experiment type -> bench -> the rows that score it
DATA = {
    'time_series': {'synthetic': 'scores', 'blanks': 'scores'},
    'single_spectrum': {'synthetic': 'scores', 'blanks': 'scores'},
    'xfntr': {'synthetic': 'series'},
    'detection_limit': {'blanks': 'detection'},
    'exafs': {},
}
DATA_WORDS = {'scores': 'scores.csv (with robust.csv)', 'series': 'series_scores.csv',
              'detection': 'zero.csv with the weakest line of scores.csv'}
BENCH_LABEL = {'synthetic': 'synthetic spectra', 'blanks': 'real blanks with a synthetic line'}
AXIS_WORDS = {'signal': 'signal', 'scatter_proximity': 'closeness to the excitation scatter',
              'family_lines': 'family lines', 'neighbours': 'neighbours', 'detector': 'detector',
              'calibration': 'calibration'}
SCORE_WORDS = {'bias': 'bias', 'precision': 'precision (SD)', 'pull_sd': 'pull SD', 'coverage': 'coverage (68 %)',
               'worst_point': 'worst point', 'shape_chi2': 'chi-squared of the shape',
               'false_signal': 'false signal', 'detection_power': 'detection power',
               'failure_rate': 'failure rate'}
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


def load(folder, run_id):
    """A run folder's files as row lists (None where a file is absent), each row with its ``run``; the curves'
    rows (series_scores.csv) get their series as ``condition``."""
    out = {}
    for name in FILES:
        rows = _read(Path(folder) / name)
        if rows is not None:
            for r in rows:
                r['run'] = run_id
                if name == 'series_scores.csv':
                    r.setdefault('condition', r.get('series', ''))
        out[name] = rows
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


def score(name, row):
    """``(value, badness, standard error | None, note)`` of a score from a row, or None where the row cannot
    give it. Badness is lower for the better method."""
    n, failed = _counts(row)
    n_fit = n - failed if n is not None else None
    if name == 'bias':
        b = _f(row, 'bias')
        return None if b is None else (b, abs(b), _f(row, 'bias_se'), '')
    if name == 'precision':
        sd = _f(row, 'sd')
        return None if sd is None else (sd, sd, _sd_se(sd, n_fit), '')
    if name == 'pull_sd':
        if n is not None and failed / n >= ROBUST_WHEN_FAILED:
            p = _f(row, 'robust_pull_sd')
            return None if p is None else (p, abs(p - 1), _sd_se(p, n_fit, MAD_EFFICIENCY),
                                           'robust pull SD: %d of %d fits failed' % (failed, n))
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
        return None if c is None else (c, abs(c - 1), None, '')
    if name == 'false_signal':
        s = _f(row, 'false_per100')
        return None if s is None else (s, abs(s), _f(row, 'false_se'), '')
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


def compare(name, a, b):
    """One score of a pair: ``{'score', 'a', 'b', 'change', 'threshold', 'relative', 'verdict', ...}``; the
    change is the variant's badness minus the base's."""
    sa, sb = score(name, a), score(name, b)
    out = dict(score=name, a=sa, b=sb, change=None, threshold=None, relative=None, verdict=NOT_SCORED)
    if sa is None or sb is None:
        return out
    d = sb[1] - sa[1]
    spread = (CLEAR_SIGMAS * math.sqrt(sa[2] ** 2 + sb[2] ** 2)
              if sa[2] is not None and sb[2] is not None else None)
    scale = max(abs(sa[0]), abs(sb[0]))
    relative = CLEAR_RELATIVE * scale
    if name == 'bias' and spread is not None:
        clear = abs(d) > spread
        relative = None
    else:
        clear = scale > 0 and abs(d) > relative and (spread is None or abs(d) > spread)
    out.update(change=d, threshold=spread, relative=relative,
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


def judge(experiment, pair):
    """The pair's verdict for the type, with each score's comparison and whether it is recommended."""
    x = _experiment(experiment)
    if not DATA.get(x.id):          # no bench has data of the type (EXAFS): rows of another type cannot score it
        scores = [dict(score=s, a=None, b=None, change=None, threshold=None, relative=None, verdict=NOT_SCORED)
                  for s in x.scores]
    else:
        scores = [compare(s, pair['a'], pair['b']) for s in x.scores]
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
    ok = recommended(x, pair['method']) and recommended(x, pair['base'])
    return dict(verdict=v, scores=scores, recommended=ok)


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


def _change_label(pair_or_variant, base_choices):
    g = pair_or_variant
    engine, ch, o = (g['engine'], g['choice'], g['option']) if isinstance(g, dict) else (g.engine, g.choice,
                                                                                       g.option)
    return '%s, %s: %s → %s' % (ENGINE_WORDS.get(engine, engine), _CHOICE[ch].lower(),
                                _option(ch, base_choices[engine][ch]), _option(ch, o))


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
            parts.append('%s %s' % (AXIS_WORDS[axis], ', '.join('%s %d' % (level, n) for level, n in lv)))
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
                                      ok=j['recommended']))
        g['counts'][j['verdict']] += 1
        for axis, level in lv.items():
            if axis in AXIS_WORDS and level != L.UNKNOWN and j['verdict'] in (HELPS, HINDERS):
                g[j['verdict']][(axis, level)] += 1
    rows = []
    for k, g in groups.items():
        c = g['counts']
        rows.append((_change_label(g['pair'], base_choices), '`%s` → `%s`' % (k[3], k[4]), c[HELPS], c[HINDERS],
                     c[MIXED], c[NO_CHANGE], c[NOT_SCORED], _where(g[HELPS]), _where(g[HINDERS]),
                     '' if g['ok'] else NOT_RECOMMENDED))
    return _table(('Choice change', 'Ids', 'helps', 'hinders', 'mixed', 'no clear change', 'not scored',
                   'where it helps (conditions by level)', 'where it hinders', 'for this type'), rows)


def _worked(examples):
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
    out = ['**A worked pair.** %s, %s, condition `%s` (%s), run `%s`: the base `%s` against the variant `%s`, the '
           'same spectra for both.' % (_short(x), BENCH_LABEL[bench], p['condition'], bench, p['run'], p['base'],
                                       p['method']), '']
    rows = []
    for s in j['scores']:
        a, b = s['a'], s['b']
        if a is None or b is None:
            rows.append((SCORE_WORDS[s['score']], _g(a and a[0]), _g(b and b[0]), '', '', '', NOT_SCORED))
            continue
        if s['threshold'] is not None and s['relative'] is not None:
            rule = 'more than %s (10 %% of %s) and more than 2 × √(%s² + %s²) = %s' % (
                _g(s['relative']), _g(max(abs(a[0]), abs(b[0]))), _g(a[2]), _g(b[2]), _g(s['threshold']))
        elif s['threshold'] is not None:
            rule = 'more than 2 × √(%s² + %s²) = %s' % (_g(a[2]), _g(b[2]), _g(s['threshold']))
        else:
            rule = 'more than %s (10 %% of %s; no standard error in the file)' % (
                _g(s['relative']), _g(max(abs(a[0]), abs(b[0]))))
        rows.append((SCORE_WORDS[s['score']], '%s (badness %s)' % (_g(a[0]), _g(a[1])),
                     '%s (badness %s)' % (_g(b[0]), _g(b[1])), '%+.3g' % s['change'], rule,
                     '; '.join(t for t in (a[3], b[3]) if t), s['verdict']))
    out += _table(('Score', 'base', 'variant', 'change in badness', 'clear if the change is', 'note', 'verdict'),
                  rows)
    out += ['', 'So the pair %s for this type%s.' % (
        {HELPS: 'helps', HINDERS: 'hinders', MIXED: 'is mixed (one score better, another worse)',
         NO_CHANGE: 'makes no clear change', NOT_SCORED: 'is not scored'}[j['verdict']],
        '' if j['recommended'] else ', though it is not recommended for this type'), '']
    return out


def _short(x):
    return x.label.split(' (')[0].split(' / ')[0]


def page(data):
    """The page's Markdown. ``data``: {bench: ``load(folder, run_id)`` or None (not run yet)}; the runs' folders
    and commands come from fitbench.runs.GRID_RUNS."""
    from fitbench.runs import GRID_RUNS
    base_choices = {e: adapters.choices_of(m) for e, m in grid.GRID_BASE.items()}
    lines = ['# Equal terms: does each choice help or hinder?', '',
             'Written by `python -m fitbench equal-terms` from the equal-terms grid\'s results; not edited by hand. '
             'Each engine starts from a base and changes one choice at a time (fitbench.grid). Every change is '
             'scored against its base on the same spectra, condition by condition, by the experiment type\'s own '
             'win condition (fitbench.experiments). How a verdict is made is at the end, with a worked pair.', '',
             '## The bases', '',
             'The base is each engine\'s tuned twin, not its plain reference id: the plain ids are the shootout\'s '
             'own functions and differ from every tuned id in more than one choice (the error reported, and for '
             'PyXRF a different computation). Each change keeps the base\'s other settings.', '']
    lines += _table(('Engine', 'Base', 'Runnable one-factor changes (synthetic / blanks)'),
                    [(ENGINE_WORDS[e], '`%s`' % m, '%d / %d' % (
                        sum(v.engine == e for v in grid.variants('synthetic')),
                        sum(v.engine == e for v in grid.variants('blanks'))))
                     for e, m in grid.GRID_BASE.items()])
    lines += ['', '## The runs', '']
    for r in GRID_RUNS:
        bench = 'blanks' if 'blanks' in r.args else 'synthetic'
        state = 'scored below' if data.get(bench) and data[bench].get('scores.csv') is not None else 'not run yet'
        lines += ['- `%s` (%s, %s): `python %s --out %s %s`, seed %d.' % (
            r.id, BENCH_LABEL[bench], state, r.tool, r.folder.rsplit('/', 1)[0],
            ' '.join(a if ',' not in a else 'METHODS' for a in r.args), r.seed)]
    lines += ['', 'METHODS is the list of the base ids and the one-factor ids (fitbench.grid.methods). The '
                  'synthetic bench runs every condition and XFNTR curve, 20 series of 10 spectra each (10 per curve); '
                  'the blanks bench the five held-out blanks, 20 series of 10 per condition. On the blanks bench '
                  'Larch fitting each spectrum alone is left out: it takes hours there.', '']
    examples = []
    for x in EXPERIMENTS:
        lines += ['## %s' % x.label, '', 'Scores: %s. %s' % (', '.join(SCORE_WORDS[s] for s in x.scores),
                                                              x.win_condition), '']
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
            lines += ['From %s; each count is a number of conditions.' % DATA_WORDS[kind], '']
            lines += _type_table(x, judged, base_choices) + ['']
            examples += [(x, p, j, bench) for p, j, _ in judged]
    lines += ['## Not runnable one-factor changes', '',
              'The changes from the bases that the tools cannot make, or cannot make as one factor, with why. None '
              'is dropped silently.', '']
    nr = {}
    for bench in grid.BENCHES:
        for e, ch, o, why in grid.not_runnable(bench):
            nr.setdefault((e, ch, o, why), []).append(bench)
    lines += _table(('Change', 'Benches', 'Why'),
                    [(_change_label(dict(engine=e, choice=ch, option=o), base_choices), ', '.join(b), why)
                     for (e, ch, o, why), b in nr.items()])
    planned = {}
    for e, ch, o, why in adapters.NOT_RUNNABLE:
        planned.setdefault((e, why), []).append('%s %s' % (ch, o))
    labels = {g.id: g.label for g in ENGINES}
    lines += ['', 'The planned engines have no tool yet, so none of their options runs '
                  '(fitbench.adapters.NOT_RUNNABLE):', '']
    lines += _table(('Engine', 'Options it declares', 'Why'),
                    [(labels.get(e, e), ', '.join(opts), why) for (e, why), opts in planned.items()])
    lines += ['', '## How a verdict is made', '',
              'For each condition, the variant and its base fitted the same spectra. Each score of the type is '
              'turned into a badness, lower for the better method: |bias|; the SD of the estimates; |pull SD − 1| '
              '(the robust pull SD where at least half the fits failed); |coverage − 0.68|; the worst point; '
              '|chi-squared − 1|; |false signal|; the failure rate, refusals counted as failures (on the weakest '
              'line for the detection limit). Detection power is not in any score file yet, so it is not scored.',
              '',
              'A change in a score counts only if it is clear. For bias: more than 2 × √(se₁² + se₂²), from the two '
              'rows\' standard errors of the bias. For the other scores: more than 10 % of the larger of the two '
              'values, and more than the score\'s own spread between two halves of the series, taken as '
              '2 × √(se₁² + se₂²) with each standard error from the row\'s counts (an SD: SD / √(2 (n − 1)), a '
              'robust one with the median absolute deviation\'s efficiency 0.37; a fraction p of n: '
              '√(p (1 − p) / n); the false signal: its own standard error). The score files give no halves, and '
              'the worst point and the chi-squared of the shape no standard error, so for those two the 10 % '
              'rule stands alone.', '',
              'Then the pair helps if some score improved clearly and none worsened clearly, hinders if the other '
              'way round, is mixed if both, and makes no clear change if no score moved clearly. A score a row '
              'cannot give is "not scored", never guessed. A change outside the type\'s appropriate choices is '
              'marked "not recommended for this type" and still counted.', '']
    lines += _worked(examples)
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines) + '\n'


def default_data():
    """{bench: load(folder, run id) or None} for the grid runs' committed folders."""
    from fitbench.runs import GRID_RUNS
    out = {}
    for r in GRID_RUNS:
        bench = 'blanks' if 'blanks' in r.args else 'synthetic'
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
