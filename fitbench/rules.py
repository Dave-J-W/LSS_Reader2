"""The rule table of the hybrid recommender (spec section 7, phase 6 task 2): for each experiment type and each
combination of condition levels, the best method for the area, the best for its error, and a fallback order,
derived from the tuning half of the bench's results by a fixed, published rule.

    make_split(results) -> Split                 the fixed held-out split of the bench's conditions
    build(results, split) -> RuleTable            the table, from the tuning half only
    lookup(table, type, conditions) -> Choice     the methods for a type and a set of condition levels, and why
    read(path=None) -> RuleTable                  the committed table (rules.json)
    page(table) -> the Markdown of docs/studies/fitbench/rules.md
    python -m fitbench rules [--run RUN_ID=DIR ...] [--out FILE] [--json FILE]

``results`` is {run id: fitbench.paired.load(folder, run id) or None}, as ``paired.default_data()`` gives it for
every run of fitbench.runs.GRID_RUNS whose folder exists: the grid runs now, the experiment types' runs
(``types_<bench>[_<part>]``) as soon as their folders appear, with no change here.

**The split** (``make_split``), fixed before any score is read, from the conditions' names and factors alone:

- synthetic bench: within each factor (conditions.csv's ``factor``), in the design's order (the order of the
  run's conditions.csv), the first, third, fifth ... condition is tuning and the second, fourth ... is held out. A
  condition without a factor (the XFNTR curves, and the conditions of the experiment types' own tools: the
  trend's series, the detection limit's conditions, the EXAFS scans) belongs to one factor per tool, in its
  tool's order. The design's order is the first run's (fitbench.runs.GRID_RUNS order) that has the condition;
- real blanks: the grid's and the types runs' real blanks are all ``xrf_tune.HELD_OUT`` (the blanks the library
  tuning never saw), so those five are split among themselves (``blank_halves``): within each beam energy (the
  blank id's ``E<keV>`` field), in name order, the first is tuning, the second held out, and so on. That gives
  E10-f (alone at 10 keV), E9.2-c and E6.1-c tuning, E9.2-d and E6.1-d held out: the held-out half has the
  9.2 and 6.1 keV beams only. A row on a blank of ``xrf_tune.TUNE_BLANKS``, should a run ever have one, is
  tuning. The blank is the condition's first field. The two lists are read from tests/tools/xrf_tune.py's
  source (``ast``), so they cannot drift from it.

A held-out condition's rows are dropped before anything else is done with them, so no held-out number can move
the table.

**The rule** (``build``), for each experiment type:

1. **Which rows.** The type's first section (fitbench.paired.sections: the experiment types' runs first, then the
   grid runs' section kept beside them) that has tuning rows on some bench; its kind of rows on every bench that
   has them (``paired._rows_for``). Each method's rows come from the latest run that has it, as the side-by-side
   takes them (every run fits the same spectra). A row not run here (``paired.row_not_run``) is left out.
2. **Which methods.** Only those recommended for the type (``paired.recommended``); none that needs an input a
   user may not have (``NOT_ELIGIBLE``: the template fit's ten times longer blank, ``exp`` other than 1; Sherpa,
   an optional GPL engine in its own environment, which a caller such as the reader will not have; the smoothed
   blank, the blank's noise in the error and Jeffreys' prior need nothing more and stay); none that needs an input
   the caller does not state (``NEEDS``: the template fit needs a measured blank, which the bench's recommender
   states through the template source and the reader does not: ``eligible(m, states)``; this table is the bench's,
   and step 8 gives the reader its own last fallback); and in a cell only those with a row on every one of its
   conditions.
3. **Cells.** One per combination of the seven condition levels (fitbench.levels.AXES; ``paired._levels``) among
   the tuning conditions, and one for the type overall (every tuning condition). A combination with fewer than 3
   tuning conditions (``MIN_CONDITIONS``) takes the type's overall cell's methods, and says so.
4. **The failure gate** (the spec scores refusals as wrong answers). In a cell, a method whose median failure
   rate (``paired.score('failure_rate')``: failed / n, refusals counted; for the detection limit on the spectra
   with a line, as paired reads it) is above 10 % (``MAX_FAILURE``) is not eligible, for the area, the fallback
   or the error. Where no method passes, the methods tied with the lowest median failure rate (within the
   standard error, as below) pass, and the cell says so. Where no row gives a failure rate, there is no gate.
5. **The area.** For each of the type's scores in their order (``paired.scored``: the type's scores, then the
   failure rate), each method's median, across the cell's conditions, of how far the score is from ideal
   (``paired.score``, as the verdicts and the side-by-side measure it). A condition where the method gives no
   number for the score counts as the farthest from ideal (infinite), as paired's one-sided rule has it, unless
   the row names the score as not scored for a missing input (``paired.not_scored_here``), which leaves that
   condition out of that method's median. The median's standard error is that of the condition at the median
   (``paired.score``'s, from the row's counts or the file's SE; for an even number, half the root sum of squares
   of the two middle ones'). The first score decides; methods tied with the best within the standard error
   (the root sum of squares of the two medians' errors; where either has none, within 10 % of the larger,
   ``paired.CLEAR_RELATIVE``) go on to the next score, and so on; methods still tied on every score are
   separated by the smaller distances in the scores' order, then the method id, and the reason says so. The
   winner is the area method; the rule run again on the rest gives the next two, the fallback order.
6. **The error.** The same rule on the scores of the error bar alone (``ERROR_SCORES``: the 68 % coverage then
   the pull SD for a spectrum's estimate; the pull SD for an XFNTR curve; the rate's pull SD for a time series;
   the calibration of the p-values for the detection limit). A type with none (EXAFS, the detection limit's
   false signal), or where no method gives one, takes the area method's own error.
7. **The error scale.** Report the area method's area. Each type's pull score is the one it has
   (``PULL_SCORE``, by kind of rows): for an XFNTR curve the per-point pull SD; for a single spectrum the pull SD
   of its area (its error is ranked by the coverage first, then the pull SD, step 6, but scaled by the pull SD);
   for a time series the pull SD of the rate (``rate_pull_sd``, from the trend runs); the detection limit and
   EXAFS have none. If the area method's pulls are honest (its median pull score pa within its standard error of
   1, or, where it has no standard error, |pa − 1| at most 10 %, ``paired.CLEAR_RELATIVE``), its own error,
   scale 1. Otherwise, whatever the error method, its error times pa (``error_scale``, to 4 significant figures),
   so that its scaled pulls have SD 1 on the tuning conditions. For a time series the scale multiplies the area
   method's per-spectrum errors: the rate is a weighted fit of the areas, so stretching every area's error by pa
   leaves the rate unchanged and stretches the rate's error by pa, which makes the rate's pull SD 1. The error
   method's error is used only where the area method gives an estimate without one. A type with no pull score
   (the detection limit, EXAFS) keeps the area method's own error, scale 1.
8. **The reader's last fallback** (``_reader_fallback``). The reader runs only its own fits (``READER_FITS``,
   '+credible', 'readereach' on one spectrum) and states no measured blank, so no template fit (``NEEDS``). Each
   cell also holds the best of the reader's own fits by the same rule (steps 2 to 5, among them alone, on the same
   tuning rows) with its error scale by step 7, and, where that one takes the width from the detector, which the
   reader runs only once the detector's noise is set, the best of those without. **The pull bound**
   (``_pull_bound``, ``MAX_PULL_SD``): before the failure gate, a fit whose median pull score is above 3 or below 1/3
   is left out, since a scale that large rests on fits whose errors are wrong, not uniformly too small. The one
   cell that had one, single spectra with tails (``readereach:m=p1p3``, scale 17.25), had it from degenerate fits
   (issue 259: 45-50 % failed, median pulls -3 to -11, pull SDs 13 to 33) on 6 of its 9 conditions, beside pull
   SDs 1.5 to 1.9 on the other 3: scaling by 17 would have made the healthy spectra's errors 10 times too large.
   Where every reader's fit is beyond the bound the cell has no such fallback, and the reader ends with its
   default (p1p3 with the line check). The reader's copy of the table (``reader_table``) tries them after the
   table's own fallbacks.

**Lookup** (``lookup``): the cells whose every known level (not 'unknown') is the condition's; among them the one
with at least 3 conditions, then the most known levels, then the most conditions; none: the type's overall cell.
``choice_of`` gives one cell's choice (the recommender's lookup with unknown axes returns the cell that fills them).
"""
import argparse
import ast
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from fitbench import ROOT, adapters, levels as L, methods as M, paired
from fitbench.experiments import EXPERIMENTS

PAGE = 'docs/studies/fitbench/rules.md'
TABLE = 'docs/studies/fitbench/rules.json'
TUNE_TOOL = 'tests/tools/xrf_tune.py'
MIN_CONDITIONS = 3            # a cell with fewer tuning conditions takes the type's overall best
MAX_FAILURE = 0.10            # the failure gate: a method failing on more (median over the cell) is not eligible
MAX_PULL_SD = 3.0             # the reader's last fallback: none whose median pull SD is above 3 or below 1/3
# methods that need an input a user may not have: (engine, knob, the knob's value that is allowed, why)
NOT_ELIGIBLE = (
    ('template', 'exp', '1', "the template fit's longer blank (exp other than 1) needs a measured blank ten times "
                             "longer than the spectrum's own, which a user may not have"),
    # a knob of None: the engine as a whole
    ('sherpa', None, None, 'Sherpa is an optional GPL engine that runs in its own environment, which a caller such '
                           'as the reader will not have'),
)
# methods eligible only for a caller that states an input: (engine, the input, why). The bench's recommender
# states a measured blank (the template source, tests/tools/xrf_template_source.py, hands every template fit the
# condition's own blank), so its table (``build``) keeps them; the reader states none, so its copy
# (``reader_table``) ends every cell with the reader's own fits (``READER_FITS``), which need no blank
NEEDS = (
    ('template', 'blank', "the template fit needs a measured blank (a spectrum of the sample without the "
                          "element's line, at the same beam): it is eligible only for a caller that states one. The "
                          "bench's recommender does, through the template source; the reader does not"),
)
BLANK = 'blank'
BENCH_STATES = (BLANK,)       # what the bench's recommender states: a measured blank
# the reader's own fits (lss_core.fluorescence.READER_FITS; a test holds them equal), with '+credible' (the check of
# the sum's line), and 'readereach:m=X' (X on each spectrum alone) for a single spectrum. Those with the width from
# the detector need the detector's noise set (fluorescence.fit_line_series_recommended's noise gate)
READER_FITS = ('fit_data', 'p1', 'p1p2', 'p1p3', 'p1p2p3')
READER_DETECTOR_WIDTH = ('p1p2', 'p1p2p3')
READER_EACH_TYPES = ('single_spectrum',)      # the types the reader fits one spectrum at a time
FALLBACKS = 2                 # the fallback order: the next two methods
TUNING, HELD_OUT = 'tuning', 'held out'
OVERALL = 'overall'
# the scores of the error bar, by kind of rows, in their order
ERROR_SCORES = {'scores': ('coverage', 'pull_sd'), 'series': ('pull_sd',), 'trend': ('rate_pull_sd',),
                'detect': ('calibration',), 'detection': (), 'exafs': ()}
# the pull score that scales the area method's error, by kind of rows: the area's pull SD for a single spectrum,
# the per-point pull SD for an XFNTR curve, the rate's pull SD for a time series (scaling the per-spectrum errors
# by it makes the rate's pull SD 1); none for the detection limit and EXAFS
PULL_SCORE = {'scores': 'pull_sd', 'series': 'pull_sd', 'trend': 'rate_pull_sd'}
# what the scale makes 1, in words, by kind of rows
PULL_WORDS = {'scores': 'its scaled pulls have SD 1', 'series': 'its scaled per-point pulls have SD 1',
              'trend': "the rate's scaled pulls have SD 1 (the per-spectrum errors times the rate's pull SD: the rate "
                       "is unchanged and its error stretched by the same factor)"}
# the factor of a condition that has none in conditions.csv: one per tool
TOOL_FACTOR = {'scores': 'the spectra', 'series': 'the XFNTR curves', 'detection': 'the bare blanks',
               'trend': 'the trend series', 'detect': 'the detection-limit conditions', 'exafs': 'the EXAFS scans'}
KINDS = ('scores', 'series', 'detection') + paired.TYPE_KINDS

LEVEL_WORDS = {
    ('signal', 'low'): 'low counts', ('signal', 'mid'): 'middling counts', ('signal', 'high'): 'high counts',
    ('scatter_proximity', 'far'): 'far from the excitation scatter',
    ('scatter_proximity', 'near'): 'near the excitation scatter',
    ('scatter_proximity', 'under'): 'under the excitation scatter',
    ('family_lines', 'family_in_window'): "the family's other lines in the window",
    ('family_lines', 'single'): 'one line',
    ('family_lines', 'family_beside_window'): "the family's other lines just beside the window",
    ('neighbours', 'none'): "no other element's lines", ('neighbours', 'overlapping'): "another element's line "
                                                                                       "overlapping",
    ('neighbours', 'nearby_strong'): "a stronger line of another element nearby",
    ('neighbours', 'nearby_weak'): "a weaker line of another element nearby",
    ('detector', 'gaussian'): 'a Gaussian detector', ('detector', 'tailed'): 'a detector with tails',
    ('detector', 'wider_than_resolution'): 'lines wider than the stated resolution',
    ('calibration', 'exact'): 'an exact energy scale', ('calibration', 'offset_error'): 'an energy offset',
    ('calibration', 'gain_error'): 'an energy gain error',
    ('series', 'single'): 'a single spectrum', ('series', 'stable'): 'a series whose scatter stays the same',
    ('series', 'changing'): 'a series whose scatter changes',
}

_EXPERIMENT = {x.id: x for x in EXPERIMENTS}
_INF = math.inf


# ---- the split ------------------------------------------------------------------------------------------------

def _tune_list(name):
    """A tuple constant of tests/tools/xrf_tune.py, read from its source (the module imports numpy)."""
    tree = ast.parse((ROOT / TUNE_TOOL).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == name for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise KeyError('%s has no %s' % (TUNE_TOOL, name))


TUNE_BLANKS = _tune_list('TUNE_BLANKS')
HELD_OUT_BLANKS = _tune_list('HELD_OUT')


def _energy(blank):
    """'E9.2-c' -> '9.2': the blank's beam energy field."""
    return blank.split('-', 1)[0]


def blank_halves(held_out=HELD_OUT_BLANKS):
    """(tuning, held out) of the held-out blanks: within each beam energy, in name order, alternately."""
    tuning, held = [], []
    for e in dict.fromkeys(_energy(b) for b in held_out):
        for i, b in enumerate(sorted(b for b in held_out if _energy(b) == e)):
            (tuning if i % 2 == 0 else held).append(b)
    return tuple(tuning), tuple(held)


def eligible(method_id, states=BENCH_STATES):
    """False for a method that needs an input a user may not have (``NOT_ELIGIBLE``), or one (``NEEDS``) that the
    caller does not state (``states``: the inputs it states; default the bench's recommender's, a measured
    blank)."""
    try:
        engine, k = adapters.engine_of(method_id), adapters.knobs(method_id)
    except (ValueError, KeyError):
        return True
    if any(e == engine and need not in states for e, need, _ in NEEDS):
        return False
    return all(knob is not None and k.get(knob, allowed) == allowed
               for e, knob, allowed, _ in NOT_ELIGIBLE if e == engine)


def reader_own(method_id, type, detector_width=True):
    """True for one of the reader's own fits (``READER_FITS``, '+credible', '+fallback' on a fit whose width is the
    sum's, and 'readereach' for a type the reader fits one spectrum at a time), as lss_core.fluorescence.reader_method
    runs them; with ``detector_width`` False, none with the width from the detector. The '+fallback' clause is
    xrf-fitbench's (#31, synced with fit_rules.json on 2026-12-06): the rest of this frozen copy is as it was."""
    mid = str(method_id or '')
    if mid.startswith('readereach:m='):
        if type not in READER_EACH_TYPES:
            return False
        mid = mid[len('readereach:m='):]
    base, _, check = mid.partition('+')
    if check == 'fallback':                     # the app's fallback (xrf-fitbench #31): the free-width fits only
        return base in READER_FITS and base not in READER_DETECTOR_WIDTH
    return base in READER_FITS and check in ('', 'credible') and (detector_width or base not in READER_DETECTOR_WIDTH)


def _sig4(v):
    """``v`` to 4 significant figures (the committed tables' floats and the error scales)."""
    return float('%.4g' % v) if isinstance(v, float) and math.isfinite(v) else v


@dataclass(frozen=True)
class Split:
    """``synthetic``: {kind: [(condition, factor, half)]} in the design's order; the blanks' two lists."""
    synthetic: dict = field(default_factory=dict)
    tune_blanks: tuple = TUNE_BLANKS + blank_halves()[0]
    held_out_blanks: tuple = blank_halves()[1]

    def half(self, bench, kind, condition):
        """'tuning', 'held out', or None (a condition outside the design)."""
        if bench == 'blanks':
            blank = str(condition).split('|', 1)[0]
            return TUNING if blank in self.tune_blanks else HELD_OUT if blank in self.held_out_blanks else None
        for c, _, h in self.synthetic.get(kind, ()):
            if c == condition:
                return h
        return None


def _design(kind, d):
    """[(condition, factor)] of a run's rows of ``kind``, in the design's order (conditions.csv's, then the rows')."""
    rows, _ = paired._rows_for(kind, d)
    conds = paired._conditions(d)
    place = {c: i for i, c in enumerate(conds)}
    seen = []
    for r in rows:
        if r['condition'] not in seen:
            seen.append(r['condition'])
    first = {c: i for i, c in enumerate(seen)}
    seen.sort(key=lambda c: (place.get(c, len(place)), first[c]))
    return [(c, (conds.get(c) or {}).get('factor') or TOOL_FACTOR[kind]) for c in seen]


def make_split(results):
    """The fixed split (the module's docstring) of the conditions in ``results``, from names and factors alone."""
    results = paired._by_run(results)
    syn = {}
    for kind in KINDS:
        design = []
        for run, _ in paired.runs_for(kind, 'synthetic'):
            d = results.get(run.id)
            if d:
                design += [cf for cf in _design(kind, d) if cf[0] not in [c for c, _ in design]]
        at = {}
        out = []
        for c, f in design:
            i = at[f] = at.get(f, -1) + 1
            out.append((c, f, TUNING if i % 2 == 0 else HELD_OUT))
        if out:
            syn[kind] = out
    return Split(synthetic=syn)


# ---- the rows of the tuning half ------------------------------------------------------------------------------

def _units(kind, bench, results, split):
    """[{'bench', 'condition', 'rows': {method: row}, 'levels'}] of the bench's tuning conditions of ``kind``: each
    method's rows from the latest run that has it (held-out rows dropped first), rows not run here left out."""
    rows_of, data_of, cond_rows = {}, {}, {}
    for run, _ in paired.runs_for(kind, bench):
        d = results.get(run.id)
        if not d:
            continue
        rows, robust = paired._rows_for(kind, d)
        keep = lambda r: split.half(bench, kind, r['condition']) == TUNING
        per = {}
        for r in paired.merged([r for r in rows if keep(r)], [r for r in robust if keep(r)]):
            per.setdefault(r['method'], {})[r['condition']] = r
            data_of[r['condition']] = d
        rows_of.update(per)
        cond_rows.update({c: r for c, r in paired._conditions(d).items() if split.half(bench, kind, c) == TUNING})
    order = [c for c, _, h in split.synthetic.get(kind, ())] if bench == 'synthetic' else []
    names = sorted({c for by in rows_of.values() for c in by},
                   key=lambda c: (order.index(c) if c in order else len(order), c))
    out = []
    for c in names:
        rows = {m: by[c] for m, by in rows_of.items()
                if c in by and paired.row_not_run(bench, m, by[c], cond_rows) is None}
        if rows:
            lv = paired._levels(kind, {'conditions.csv': list(cond_rows.values())}, {'condition': c})
            out.append(dict(bench=bench, condition=c, rows=rows, levels={a: lv.get(a, L.UNKNOWN) for a in L.AXES}))
    return out


def _section(x, results, split):
    """(kind, units) of the type's first section with tuning rows, or (None, [])."""
    for by_bench in paired.sections(x):
        for bench, kind in by_bench.items():
            units = [u for b, k in by_bench.items() if k == kind for u in _units(k, b, results, split)]
            if units:
                return kind, units
    return None, []


# ---- the rule -------------------------------------------------------------------------------------------------

def _median(items):
    """(median, its standard error | None) of [(value, se | None)]: the middle one's, or for an even number the mean
    of the two middle ones with half the root sum of squares of their errors; (inf, None) for none."""
    items = sorted(items, key=lambda t: t[0])
    if not items:
        return _INF, None
    h = len(items) // 2
    if len(items) % 2:
        return items[h]
    (a, sa), (b, sb) = items[h - 1], items[h]
    if math.isinf(a) or math.isinf(b):
        return _INF, None
    se = 0.5 * math.sqrt(sa ** 2 + sb ** 2) if sa is not None and sb is not None else None
    return 0.5 * (a + b), se


def _stats(units, method, name):
    """{'distance': (median, se), 'value': (median, se), 'n': conditions in the median} of a score."""
    dist, val = [], []
    for u in units:
        row = u['rows'][method]
        g = paired.score(name, row)
        if g is None:
            if paired.not_scored_here(name, row) is None:
                dist.append((_INF, None))
            continue
        dist.append((g[1], g[2]))
        val.append((g[0], g[2]))
    return dict(distance=_median(dist), value=_median(val) if val else (None, None), n=len(dist))


def _level(a, b):
    """True where two (median, se) distances are level: within the standard error, or 10 % without one."""
    (da, sa), (db, sb) = a, b
    if math.isinf(da) or math.isinf(db):
        return math.isinf(da) and math.isinf(db)
    if sa is not None and sb is not None:
        return abs(da - db) <= math.sqrt(sa ** 2 + sb ** 2)
    return abs(da - db) <= paired.CLEAR_RELATIVE * max(abs(da), abs(db))


def rank(stats, scores, n=1 + FALLBACKS):
    """[(method, deciding score, methods tied with it before that score, methods still tied with it on every
    score)] the first ``n`` by the rule (step 5): ``stats`` {method: {score: _stats}}. Where some stay tied on
    every score (the last item above 0), the smaller distances in the scores' order, then the id, chose."""
    left = sorted(stats)
    out = []
    while left and len(out) < n:
        group, decided, level = left, scores[0] if scores else None, 0
        for s in scores:
            best = min(group, key=lambda m: (stats[m][s]['distance'][0], m))
            decided, level = s, len(group) - 1
            group = [m for m in group if _level(stats[m][s]['distance'], stats[best][s]['distance'])]
            if len(group) == 1:
                break
        win = min(group, key=lambda m: (tuple(stats[m][s]['distance'][0] for s in scores), m))
        out.append((win, decided, level, len(group) - 1))
        left = [m for m in left if m != win]
    return out


def label(method_id):
    """A method's label in plain words (fitbench.methods), or its id."""
    for m in M.METHODS:
        if m.id == method_id:
            return m.label
    try:
        return M._tuned(method_id).label
    except (KeyError, ValueError, TypeError):
        return method_id


def _g(v):
    if v is None:
        return '–'
    if math.isinf(v):
        return 'none given'
    return '%.3g' % v


def levels_words(lv):
    """'low counts, far from the excitation scatter, ...' for the known levels; 'any conditions' for none."""
    words = []
    for a in L.AXES:
        level = (lv or {}).get(a, L.UNKNOWN)
        if level != L.UNKNOWN:
            words.append(LEVEL_WORDS.get((a, level), '%s %s' % (a.replace('_', ' '), level.replace('_', ' '))))
    return ', '.join(words) if words else 'any conditions'


def honest(pa):
    """True where (median pull SD, its SE | None) is honest: within its standard error of 1, or, without one,
    within ``paired.CLEAR_RELATIVE`` (10 %) of 1."""
    v, se = pa
    if v is None or math.isinf(v):
        return False
    if se is None:
        return abs(v - 1) <= paired.CLEAR_RELATIVE
    return abs(v - 1) <= se


def _cell(x, kind, units, lv):
    """One cell of the type's table: its methods, the numbers behind them and the reason (steps 2 to 6)."""
    scores = list(paired.scored(x, kind))
    errs = [s for s in ERROR_SCORES.get(kind, ()) if s in paired.SCORE_WORDS]
    pull = PULL_SCORE.get(kind)
    cand = [m for m in sorted({m for u in units for m in u['rows']})
            if paired.recommended(x, m) and eligible(m) and all(m in u['rows'] for u in units)]
    base = dict(levels=dict(lv), n_conditions=len(units), own=True, scores=scores, error_scores=errs,
                conditions=[u['condition'] if u['bench'] == 'synthetic' else '%s: %s' % (u['bench'], u['condition'])
                            for u in units])
    names = list(dict.fromkeys(scores + errs + ([pull] if pull else []) + [FAILURE]))
    if not cand:
        return dict(base, area_method=None, error_method=None, fallback=[], error_scale=1.0, medians={},
                    reason='%s: no method recommended for the type has a row on all %d tuning conditions'
                           % (levels_words(lv), len(units)),
                    reader_fallback=_reader_fallback(x, kind, units, scores, names, pull))
    stats = {m: {s: _stats(units, m, s) for s in names} for m in cand}
    stats, gate = _gate(stats)
    cand = [m for m in cand if m in stats]
    order = rank(stats, scores)
    area, decided, level, tied = order[0]
    fallback = [m for m, _, _, _ in order[1:]]
    if tied and scores:
        d = stats[area][scores[0]]['distance']
        words = ('%s: %s (`%s`), tied with %d other method%s on every score; chosen by the smaller %s (median '
                 '%s%s), then the id, on %d matching tuning conditions' % (
                     levels_words(lv), label(area), area, tied, '' if tied == 1 else 's',
                     paired.DISTANCE_WORDS[scores[0]], _g(d[0]), '' if d[1] is None else ' ± %s' % _g(d[1]),
                     len(units)))
    else:
        d = stats[area][decided]['distance']
        words = '%s: %s (`%s`), which had the smallest %s (median %s%s) on %d matching tuning conditions' % (
            levels_words(lv), label(area), area, paired.DISTANCE_WORDS[decided], _g(d[0]),
            '' if d[1] is None else ' ± %s' % _g(d[1]), len(units))
        if decided != scores[0]:
            words += ', among the %d tied with the best within the standard error on %s' % (
                level + 1, ', then '.join(paired.DISTANCE_WORDS[s] for s in scores[:scores.index(decided)]))
    if gate:
        words += '; %s' % gate
    error, scale = area, 1.0
    has_err = errs and any(not math.isinf(stats[m][s]['distance'][0]) for m in cand for s in errs)
    if not has_err:
        ew = ('no score of the error bar for this type' if not errs else
              'no recommended method gives %s here' % ' or '.join(paired.DISTANCE_WORDS[s] for s in errs))
    else:
        error, edec, _, etied = rank(stats, errs, n=1)[0]
        if etied:
            ed = stats[error][errs[0]]['distance']
            ew = ('the most honest error bar: %s (`%s`), tied with %d other method%s on every score of the error '
                  'bar; chosen by the smaller %s (median %s), then the id' % (
                      'the same method' if error == area else label(error), error, etied, '' if etied == 1 else 's',
                      paired.DISTANCE_WORDS[errs[0]], _g(ed[0])))
        else:
            ed = stats[error][edec]['distance']
            ew = 'the most honest error bar: %s (`%s`), %s median %s' % (
                'the same method' if error == area else label(error), error, paired.DISTANCE_WORDS[edec],
                _g(ed[0]))
    if pull:
        scale, sw = _scale(stats[area][pull]['value'], "the area method's", kind)
        ew += '; ' + sw
    else:
        ew += "; a type with no pull score: report the area method's own error"
    medians = {m: {s: dict(distance=stats[m][s]['distance'][0], se=stats[m][s]['distance'][1],
                           value=stats[m][s]['value'][0], n=stats[m][s]['n']) for s in names}
               for m in [area] + fallback + ([error] if error not in [area] + fallback else [])}
    return dict(base, area_method=area, error_method=error, fallback=fallback, error_scale=scale,
                medians=medians, reason=words, error_reason=ew, gate=gate,
                reader_fallback=_reader_fallback(x, kind, units, scores, names, pull))


def _scale(pa, whose, kind='scores'):
    """(error scale, words) of a method's median pull score ``pa`` ((value, se) or None; step 7) for rows of
    ``kind`` (``PULL_SCORE``: the area's pull SD, an XFNTR curve's per-point pull SD, a time series' rate pull
    SD): 1 where it gives none or its pulls are honest, else that pull SD (to 4 figures), so that the scaled pulls
    have SD 1 on the tuning conditions, whatever the error method. For a time series the scale multiplies the
    per-spectrum errors, which makes the rate's pull SD 1."""
    name = 'rate pull SD' if PULL_SCORE.get(kind) == 'rate_pull_sd' else 'pull SD'
    if pa is None or pa[0] is None:
        return 1.0, '%s %s is not known here: report its own error' % (whose, name)
    if honest(pa):
        return 1.0, '%s pulls are honest (%s %s): report its own error' % (whose, name, _g(pa[0]))
    s = _sig4(float(pa[0]))
    return s, ('%s %s is %s, not honest: report its error × %.4g, so that %s on the tuning conditions'
               % (whose, name, _g(pa[0]), s, PULL_WORDS.get(kind, PULL_WORDS['scores'])))


def _reader_fallback(x, kind, units, scores, names, pull):
    """The reader's last fallbacks of a cell: the best of the reader's own fits (``reader_own``) by the same rule
    (recommended for the type, a row on every condition, the failure gate among them, then the scores in their
    order) on the same tuning rows, with its error scale by step 7; and, where that one takes the width from the
    detector (which the reader runs only with the detector's noise set), the best of those without. [{'method',
    'error_scale', 'reason'}], or [] where the cell has none of the reader's fits."""
    out = []
    for dw in (True, False):
        cand = [m for m in sorted({m for u in units for m in u['rows']})
                if reader_own(m, x.id, dw) and paired.recommended(x, m) and eligible(m, ())
                and all(m in u['rows'] for u in units)]
        if not cand:
            continue
        stats, bound = _pull_bound({m: {s: _stats(units, m, s) for s in names} for m in cand}, pull)
        if not stats:
            continue
        stats, gate = _gate(stats)
        gate = '; '.join(w for w in (bound, gate) if w)
        m, decided, _, tied = rank(stats, scores, n=1)[0]
        if any(o['method'] == m for o in out):
            continue
        d = stats[m][decided]['distance'] if decided else (None, None)
        scale, sw = (_scale(stats[m][pull]['value'], 'its', kind) if pull else
                     (1.0, 'a type with no pull score: its own error'))
        words = ('the best of the reader\'s own fits%s: %s (`%s`), the smallest %s (median %s) on the same %d '
                 'tuning conditions%s%s; %s' % (
                     '' if dw else ' without the width from the detector', label(m), m,
                     paired.DISTANCE_WORDS[decided] if decided else 'score', _g(d[0]), len(units),
                     ', tied on every score and chosen by the id' if tied else '', '; ' + gate if gate else '', sw))
        out.append(dict(method=m, error_scale=scale, reason=words))
        if m.partition('+')[0].replace('readereach:m=', '') not in READER_DETECTOR_WIDTH:
            break                         # it needs no noise: no second one
    return out


FAILURE = 'failure_rate'


def _pull_bound(stats, pull):
    """(the reader's fits' stats whose median pull score is within ``MAX_PULL_SD`` of 1 by a factor, the bound in
    words or ''): step 8's bound. A fit whose median pull SD on the cell's tuning conditions is above 3 or below
    1/3 is not a last fallback: its errors are off by more than a scale can be trusted to repair (the one cell that
    had one, readereach:m=p1p3 with a scale of 17.25, had it from its degenerate fits on 6 of its 9 conditions, pull
    SDs 13 to 33 beside 1.5 to 1.9 on the other 3). A type with no pull score, or a fit that gives none, is not
    bounded."""
    if not pull:
        return stats, ''
    out = {}
    for m, st in stats.items():
        v = st[pull]['value'][0] if st.get(pull) else None
        if v is not None and math.isfinite(v) and v > 0 and not (1 / MAX_PULL_SD <= v <= MAX_PULL_SD):
            continue
        out[m] = st
    left = len(stats) - len(out)
    if not left:
        return out, ''
    return out, ("%d of the reader's fits left out by the pull bound (median %s above %g or below 1/%g: its "
                 "errors are off by more than a scale can be trusted to repair)"
                 % (left, 'rate pull SD' if pull == 'rate_pull_sd' else 'pull SD', MAX_PULL_SD, MAX_PULL_SD))


def _gate(stats):
    """(the methods' stats that pass the failure gate, the gate in words or ''): a median failure rate of at most
    ``MAX_FAILURE``; where none passes, those tied with the lowest; where no row gives one, every method."""
    rate = {m: st[FAILURE]['distance'] for m, st in stats.items()}
    if all(math.isinf(r[0]) for r in rate.values()):
        return stats, ''
    ok = [m for m, r in rate.items() if r[0] <= MAX_FAILURE]
    if ok:
        out = len(stats) - len(ok)
        words = ('%d of the %d methods left out by the failure gate (median failure rate above %d %%)'
                 % (out, len(stats), round(100 * MAX_FAILURE))) if out else ''
    else:
        low = min(rate, key=lambda m: (rate[m][0], m))
        ok = [m for m in rate if _level(rate[m], rate[low])]
        words = ('no method passes the failure gate (median failure rate at most %d %%): the %d tied with the '
                 'lowest, %s, pass it' % (round(100 * MAX_FAILURE), len(ok), _g(rate[low][0])))
    return {m: stats[m] for m in ok}, words


def _type_table(x, kind, units):
    if not units:
        return dict(kind=None, n_conditions=0, cells=[],
                    note='no tuning conditions in the runs that are here: no rule for this type yet')
    overall = dict(_cell(x, kind, units, {}), cell=OVERALL)
    groups = {}
    for u in units:
        groups.setdefault(tuple(u['levels'][a] for a in L.AXES), []).append(u)
    cells = [overall]
    for key, us in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        lv = dict(zip(L.AXES, key))
        if len(us) >= MIN_CONDITIONS:
            cells.append(_cell(x, kind, us, lv))
            continue
        c = {k: v for k, v in overall.items() if k not in ('cell', 'medians')}
        c.update(levels=lv, n_conditions=len(us), own=False,
                 conditions=[u['condition'] if u['bench'] == 'synthetic' else '%s: %s' % (u['bench'], u['condition'])
                             for u in us],
                 reason='%s: only %d matching tuning condition%s (fewer than %d), so the type\'s overall best: %s'
                        % (levels_words(lv), len(us), '' if len(us) == 1 else 's', MIN_CONDITIONS,
                           overall['reason'].split(': ', 1)[1]))
        cells.append(c)
    benches = sorted({u['bench'] for u in units})
    return dict(kind=kind, benches=benches, n_conditions=len(units), scores=overall['scores'],
                error_scores=overall['error_scores'], cells=cells)


@dataclass
class RuleTable:
    """The table as rules.json holds it: {'rule', 'split', 'runs', 'types': {type: {..., 'cells': [...]}}}."""
    data: dict

    @property
    def types(self):
        return self.data['types']

    def to_json(self):
        return json.dumps(self.data, indent=1, ensure_ascii=False, allow_nan=False, default=_json_default) + '\n'


def _json_default(o):
    raise TypeError(repr(o))


def _finite(o):
    """``o`` with every infinite number as None (JSON has no infinity) and every other float to 4 significant
    figures."""
    if isinstance(o, float):
        return _sig4(o) if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _finite(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_finite(v) for v in o]
    return o


RULE_WORDS = (
    'Built from the tuning half of the bench only (the split below); a held-out condition\'s rows are dropped '
    'before anything is computed.',
    'For each experiment type: its first section (the experiment types\' runs, then the grid runs\' section kept '
    'beside them) that has tuning rows; each method\'s rows from the latest run that has it.',
    'Only methods recommended for the type count, none that needs an input a user may not have (the list '
    'below), and in a cell only those with a row on every one of its conditions.',
    'The failure gate (refusals are wrong answers): in a cell, a method whose median failure rate (refusals '
    'counted; for the detection limit, on the spectra with a line) is above 10 % is not eligible, for the area, '
    'the fallback or the error. Where no method passes, those tied with the lowest median failure rate pass, and '
    'the cell says so.',
    'A cell is one combination of the seven condition levels among the tuning conditions; a cell with fewer than '
    '3 conditions takes the type\'s overall best.',
    'The area, among the methods that pass: the type\'s scores in their order (then the failure rate); for each, each method\'s median across '
    'the cell\'s conditions of how far the score is from ideal (no number counts as infinitely far). The first '
    'score decides; methods tied with the best within the standard error of the medians (within 10 % where '
    'there is none) go on to the next score; methods tied on every score are separated by the smaller distances, '
    'then the method id, and the reason says so. The winner is the area method, the next two the fallback order.',
    'The error: the same rule on the scores of the error bar alone (the 68 % coverage then the pull SD for a '
    'spectrum\'s estimate, the pull SD for an XFNTR curve, the rate\'s pull SD for a time series, the calibration '
    'of the p-values for the detection limit).',
    'The error scale: report the area method\'s area. Each type\'s pull score is the one it has: an XFNTR '
    'curve\'s per-point pull SD; a single spectrum\'s pull SD of the area (its error method is ranked by the '
    'coverage, then the pull SD); a time series\' pull SD of the rate, from the trend runs; none for the detection '
    'limit and EXAFS. Its own error if its pulls are honest (its median pull score pa within its standard error '
    'of 1, or within 10 % of 1 where it has none). Otherwise, whatever the error method, its error times pa (to 4 '
    'significant figures), so that its scaled pulls have SD 1 on the tuning conditions. For a time series the '
    'scale multiplies the area method\'s per-spectrum errors: the rate is a weighted fit of the areas, so the '
    'rate is unchanged and its error is stretched by pa, which makes the rate\'s pull SD 1. The error method\'s '
    'error is used only where the area method gives an estimate without one. A type with no pull score (the '
    'detection limit, EXAFS) keeps the area method\'s own error.',
    'The reader\'s last fallback: the reader runs only its own fits and states no measured blank (so no template '
    'fit). Each cell also names the best of the reader\'s own fits by the same rule, among them alone, on the same '
    'tuning rows, with its error scale as above; where that one takes the width from the detector (run by the '
    'reader only once the detector\'s noise is set), also the best of those without. The pull bound: a reader\'s '
    'fit whose median pull SD (the rate\'s, for a time series) is above 3 or below 1/3 is left out before the '
    'failure gate, since a scale that large rests on fits whose errors are wrong, not uniformly too small. The one '
    'cell that had one (single spectra with tails, readereach:m=p1p3, scale 17.25) had it from degenerate fits on '
    '6 of its 9 conditions (45-50 % failed, pull SDs 13 to 33), beside pull SDs 1.5 to 1.9 on the other 3, so '
    'scaling by 17 would have made the healthy spectra\'s errors about 10 times too large. Where every reader\'s '
    'fit is beyond the bound, the cell names none and the reader ends with its default (p1p3 with the line check). '
    'The reader tries them after the table\'s own fallbacks.',
)


def build(results, split):
    """The rule table (the module's docstring) from the tuning half of ``results``."""
    results = paired.with_pulls(paired._by_run(results))
    types = {x.id: _type_table(x, *_section(x, results, split)) for x in EXPERIMENTS}
    syn = {k: dict(tuning=[c for c, _, h in v if h == TUNING], held_out=[c for c, _, h in v if h == HELD_OUT],
                   factors={c: f for c, f, _ in v}) for k, v in split.synthetic.items()}
    data = dict(rule=list(RULE_WORDS), min_conditions=MIN_CONDITIONS,
                split=dict(synthetic=syn, blanks=dict(tuning=list(split.tune_blanks),
                                                      held_out=list(split.held_out_blanks))),
                runs=[k for k, d in results.items() if d], types=types)
    return RuleTable(_finite(data))


def read(path=None):
    """The committed table (rules.json), or the one at ``path``."""
    with open(Path(path) if path else ROOT / TABLE, encoding='utf-8') as f:
        return RuleTable(json.load(f))


# ---- the reader's copy ----------------------------------------------------------------------------------------

READER_TABLE = 'lss_core/fitcore/data/fit_rules.json'
# what the reader's lookup needs of a cell (lss_core.fluorescence.choose_rule); the medians and the conditions' names
# stay in rules.json
READER_CELL_KEYS = ('cell', 'levels', 'n_conditions', 'own', 'area_method', 'error_method', 'fallback',
                    'error_scale', 'reason', 'error_reason', 'reader_fallback')


def reader_table(table):
    """The reader's copy of ``table`` (lss_core/data/fit_rules.json, the text): per type its cells with only what
    the lookup needs, so the reader ships a small file and never imports fitbench. Each cell keeps its
    ``reader_fallback`` (step 8: the best of the reader's own fits, tried after the table's fallbacks). Beside the
    types: ``labels``, each method id's label in plain words (``label``), and ``level_words``, each axis' levels in
    plain words (``LEVEL_WORDS``), for the reader's tooltip. A test holds the committed copy equal to this of the
    committed rules.json; ``python -m fitbench rules`` writes both.

    The area method and the table's fallbacks may be fits the reader cannot run (a template fit needs a stated
    blank, ``NEEDS``; the reader states none): the reader tries them, says why each is not run, and goes on. Its
    last fallbacks must be fits it can run, so each is checked again here: one of the reader's own fits for the
    type (``reader_own``) and eligible with the reader's states (``eligible(m, ())``: no template fit). A cell whose
    ``reader_fallback`` breaks that raises ValueError rather than ship."""
    d = table.data if isinstance(table, RuleTable) else table
    types, ids = {}, []
    for name, t in d['types'].items():
        out = {k: t[k] for k in ('note',) if k in t}
        out['cells'] = [{k: c[k] for k in READER_CELL_KEYS if k in c} for c in t.get('cells') or []]
        for c in out['cells']:
            bad = [r.get('method') for r in c.get('reader_fallback') or ()
                   if not (reader_own(r.get('method'), name) and eligible(r.get('method'), ()))]
            if bad:
                raise ValueError('%s, %s: the reader\'s last fallback %s is not a fit the reader can run'
                                 % (name, levels_words(c.get('levels')), ', '.join(map(str, bad))))
            ids += [c.get('area_method'), c.get('error_method')] + list(c.get('fallback') or [])
            ids += [r['method'] for r in c.get('reader_fallback') or []]
        types[name] = out
    words = {}
    for (a, level), w in LEVEL_WORDS.items():
        words.setdefault(a, {})[level] = w
    data = dict(source='%s, by fitbench.rules.reader_table: do not edit' % TABLE,
                min_conditions=d.get('min_conditions', MIN_CONDITIONS), unknown=L.UNKNOWN, axes=list(L.AXES),
                labels={m: label(m) for m in sorted({m for m in ids if m})}, level_words=words, types=types)
    return json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False, default=_json_default) + '\n'


# ---- lookup ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Choice:
    type: str
    area_method: object
    error_method: object
    fallback: tuple
    error_scale: float
    reason: str
    n_conditions: int
    levels: dict
    own: bool


def _as_levels(conditions):
    if conditions is None:
        return {}
    if isinstance(conditions, dict):
        return dict(conditions)
    return {a: getattr(conditions, a, L.UNKNOWN) for a in L.AXES}


def lookup(table, type, conditions):
    """The type's methods for the condition levels ({axis: level}, or an object with the axes as attributes)."""
    data = table.data if isinstance(table, RuleTable) else table
    t = data['types'].get(type) or {}
    cells = t.get('cells') or []
    if not cells:
        return Choice(type, None, None, (), 1.0, t.get('note', 'no rule for this type'), 0, {}, False)
    q = _as_levels(conditions)
    best, key = cells[0], None
    for c in cells[1:]:
        known = {a: v for a, v in c['levels'].items() if v != L.UNKNOWN}
        if all(q.get(a) == v for a, v in known.items()):
            k = (c['n_conditions'] >= MIN_CONDITIONS, len(known), c['n_conditions'])
            if key is None or k > key:
                best, key = c, k
    got = choice_of(data, type, best)
    if key is None:
        got = Choice(type, got.area_method, got.error_method, got.fallback, got.error_scale,
                     'no cell matches %s, so the type\'s overall best: %s' % (levels_words(q),
                                                                           got.reason.split(': ', 1)[1]),
                     got.n_conditions, got.levels, got.own)
    return got


def choice_of(table, type, cell):
    """The Choice of one cell of the type's table: its methods, and its reason with the error's (the overall
    cell's error reason for a cell that takes the overall best)."""
    data = table.data if isinstance(table, RuleTable) else table
    cells = data['types'][type]['cells']
    reason = cell['reason']
    if cell.get('error_reason'):
        reason += '; ' + cell['error_reason']
    elif cell is not cells[0] and cells[0].get('error_reason'):
        reason += '; ' + cells[0]['error_reason']
    return Choice(type, cell['area_method'], cell['error_method'], tuple(cell['fallback']), cell['error_scale'],
                  reason, cell['n_conditions'], dict(cell['levels']), cell is not cells[0] and cell['own'])


# ---- the page -------------------------------------------------------------------------------------------------

def page(table):
    d = table.data
    out = ['# The rule table of the hybrid recommender', '',
           'Made by `python -m fitbench rules` (fitbench/rules.py) from the runs that are here: %s. The recommender '
           'reads the same table from rules.json beside this page.' % ', '.join('`%s`' % r for r in d['runs']), '',
           '## The rule', '']
    out += ['%d. %s' % (i, w) for i, w in enumerate(d['rule'], 1)]
    out += ['', 'How each number is made: a score\'s distance from ideal on one condition is the one the '
            'equal-terms page judges (|bias|, SD, |pull SD − 1|, |coverage − 0.68|, ...), with its standard error '
            'from the row\'s counts or the file\'s SE. A cell\'s number is the median of those across its '
            'conditions; its standard error is the median condition\'s (for an even number, half the root sum of '
            'squares of the two middle ones\').', '',
            '## The split', '',
            'Fixed before any score is read, from the conditions\' names and factors alone.', '',
            '- **Synthetic bench:** within each factor, in the design\'s order, the first, third, fifth ... '
            'condition is tuning, the second, fourth ... held out. A condition without a factor (the XFNTR curves, '
            'the experiment types\' own conditions) belongs to one factor per tool.',
            '- **Real blanks:** the grid\'s and the experiment types\' runs fit only the blanks the library '
            'tuning never saw (xrf_tune\'s HELD_OUT: %s), so those are split among themselves: within each beam '
            'energy, in name order, the first is tuning, the second held out. E10-f is alone at 10 keV, so it is '
            'tuning, and **the held-out half has the 9.2 and 6.1 keV beams only**. A row on one of xrf_tune\'s '
            'tuning blanks (%s), should a run have one, is tuning too. Tuning: %s. Held out: %s. The blank is the '
            'condition\'s first field.' % (', '.join(HELD_OUT_BLANKS), ', '.join(TUNE_BLANKS),
                                            ', '.join(d['split']['blanks']['tuning']),
                                            ', '.join(d['split']['blanks']['held_out'])), '',
            '## Methods that are not eligible', '',
            'A method that needs an input a user may not have, or an engine a caller will not have, is never '
            'chosen:', '']
    out += ['- %s.' % (why[:1].upper() + why[1:]) for _, _, _, why in NOT_ELIGIBLE]
    out += ['', 'The template fit\'s smoothed blank, the blank\'s noise in the error and the Bayesian fit\'s '
            'Jeffreys prior need nothing more than their bases, so they stay eligible.', '',
            'Eligible only for a caller that states an input:', '']
    out += ['- %s.' % (why[:1].upper() + why[1:]) for _, _, why in NEEDS]
    out += ['', 'So the table below is the bench\'s recommender\'s, which states a measured blank. The reader runs '
            'only its own fits and states none: each cell\'s last column, the reader\'s last fallback, is the best '
            'of the reader\'s own fits by the same rule on the same tuning rows (with the error scale of step 7), '
            'and where that one takes the width from the detector, the best without it too (the reader runs a fit '
            'with the width from the detector only once the detector\'s noise is set). The reader\'s copy of the '
            'table (lss_core/data/fit_rules.json) tries them after the table\'s own fallbacks.', '']
    for kind, s in d['split']['synthetic'].items():
        out += ['**%s** (%s):' % (paired.DATA_WORDS.get(kind, kind)[:1].upper()
                                   + paired.DATA_WORDS.get(kind, kind)[1:], kind), '']
        factors = list(dict.fromkeys(s['factors'].values()))
        rows = [(f, ', '.join(c for c in s['tuning'] if s['factors'][c] == f) or '–',
                 ', '.join(c for c in s['held_out'] if s['factors'][c] == f) or '–') for f in factors]
        out += paired._table(('factor', 'tuning', 'held out'), rows) + ['']
    blanks_used = any('blanks' in (t.get('benches') or ()) for t in d['types'].values())
    if not blanks_used:
        out += ['The real blanks give no tuning conditions in the runs that are here, so every cell below comes '
                'from the synthetic bench.', '']
    for x in EXPERIMENTS:
        t = d['types'][x.id]
        out += ['## %s' % x.label, '']
        if not t['cells']:
            out += ['%s.' % t['note'][:1].upper() + t['note'][1:], '']
            continue
        out += ['From %s (`%s`), %d tuning conditions (%s). Area scores, in order: %s. Error scores: %s.' % (
            paired.DATA_WORDS.get(t['kind'], t['kind']), t['kind'], t['n_conditions'],
            ', '.join(paired.BENCH_LABEL[b] for b in t['benches']),
            ', '.join(paired.DISTANCE_WORDS[s] for s in t['scores']),
            ', '.join(paired.DISTANCE_WORDS[s] for s in t['error_scores']) or 'none'), '']
        rows = []
        for c in t['cells']:
            area = c['area_method']
            med = (c.get('medians') or {}).get(area, {}).get(t['scores'][0], {}) if area else {}
            first = '–' if not med else '%s%s' % (_g(med.get('distance')), '' if med.get('se') is None
                                                   else ' ± %s' % _g(med['se']))
            rows.append(('the type overall' if c.get('cell') == OVERALL else levels_words(c['levels']),
                         c['n_conditions'], 'own' if c['own'] else 'overall best',
                         '`%s`' % area if area else '–', first,
                         ', '.join('`%s`' % m for m in c['fallback']) or '–',
                         '`%s`' % c['error_method'] if c['error_method'] else '–', '%.4g' % c['error_scale'],
                         c['reason'] + ('; ' + c['error_reason'] if c.get('error_reason') else ''),
                         '; '.join('`%s` (error × %.4g)' % (r['method'], r['error_scale'])
                                   for r in c.get('reader_fallback') or ()) or '–'))
        out += paired._table(('levels', 'conditions', 'cell', 'area method', '%s (median ± SE)'
                              % paired._cell(paired.DISTANCE_WORDS[t['scores'][0]]), 'fallback', 'error method', 'error scale',
                              'why', "the reader's last fallback"), rows) + ['']
        own = [r['reason'] for c in t['cells'] if c.get('cell') == OVERALL for r in c.get('reader_fallback') or ()]
        if own:
            out += ['The reader\'s last fallback, the type overall: %s.' % '; '.join(own), '']
        out += ['The conditions of each cell: %s.' % '; '.join(
            '%s: %s' % ('overall' if c.get('cell') == OVERALL else levels_words(c['levels']),
                        ', '.join(c['conditions'])) for c in t['cells'] if c.get('cell') != OVERALL), '']
    return '\n'.join(out).rstrip('\n') + '\n'


# ---- the command ----------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m fitbench rules',
                                 description='write the rule table of the recommender from the tuning half')
    ap.add_argument('--run', action='append', default=[], metavar='ID=DIR',
                    help='any grid or types run\'s folder by its run id (repeatable)')
    ap.add_argument('--out', default=None, help='the page to write (default %s)' % PAGE)
    ap.add_argument('--json', default=None, help='the table to write (default %s)' % TABLE)
    a = ap.parse_args(argv)
    from fitbench.runs import GRID_RUNS
    ids = [r.id for r in GRID_RUNS if not paired.is_heldout(r)]
    data = paired.default_data()
    for spec in a.run:
        run_id, sep, folder = spec.partition('=')
        if not sep or run_id not in ids:
            ap.error('--run takes ID=DIR with ID one of %s' % ', '.join(ids))
        data[run_id] = paired.load(folder, run_id)
    table = build(data, make_split(data))
    for name, default, text in ((a.out, PAGE, page(table)), (a.json, TABLE, table.to_json()),
                                (None if a.json is None else Path(a.json).with_name('fit_rules.json'), READER_TABLE,
                                 reader_table(table))):
        out = Path(name) if name else ROOT / default
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        print('wrote %s' % (name or default))
    return 0
