"""The equal-terms grid: from each in-repo engine's base, one choice changed at a time (spec section 6b).

    methods(bench, part=1) -> [method id]    the base ids and every runnable one-factor id, without duplicates
    environment(part=1) -> 'fitting' | 'xrf-sherpa'   the environment the part runs in
    variants(bench, part=1) -> [Variant]     the runnable one-factor changes, each with its base
    not_runnable(bench, part=1) -> [(engine, choice, option, reason)]
    args(bench, part=1), command(bench, out, part=1)   the xrf_tune.py stage 'grid' that runs them
    folder(bench, part=1) -> 'grid_<bench>' or 'grid_<bench>_<part>'
    types_args(bench, part=1), types_command(bench, out, part=1)   the stage 'types' (phase 5) for the same methods
    types_folder(bench, part=1) -> 'types_<bench>' or 'types_<bench>_<part>'
    types_tools(bench) -> the experiment-type tools the stage runs on the bench
    input_missing(bench, method, condition, row=None) -> None | str   why the method's input cannot be made there
    heldout_methods(bench), heldout_args(bench), heldout_command(bench, out), heldout_folder(bench)
        the recommender's held-out run (phase 6): it beside every engine's base and best variant, held-out half only

**Four grid runs per bench.** Part 1 (the first grid, committed as it ran) changes one choice from each engine's
base (``GRID_BASE``). Part 2 holds what changed or was added since: the changes from a base that fits each
spectrum alone (``EACH_BASE``: the reader and Larch; Larch on the synthetic bench only), and the first grid's
changes whose tool code changed (``RERUN``: PyXRF's Si escape, which now keeps the first fit when the escape
ratio clamps to 0), each with its base. fitbench.paired pairs rows within one run only, and where a change is in
both parts, part 2's pairs replace part 1's.

**Parts 3 and 4: phase 4's engines** (``PART_BASES``). Part 3 holds the template fit's and the Bayesian fit's bases
and their one-factor changes, run in the fitting environment. Part 4 holds Sherpa's, run in Sherpa's own
environment (docs/notes/2026-11-30-sherpa-environment.md): installing Sherpa into the fitting environment could
move its numpy or scipy. Sherpa has two bases there: Cash's statistic on a quadratic, and Cash's statistic on the
measured blank, since the W statistic needs the blank as its background, so it is one factor only from the second
(from which only W is run; its other changes repeat the first base's). The same per-bench arguments and seed as
the first grid, so every part fits the same spectra.

**Settings that are not choices** (``SETTING_VARIANTS``): the template fit's longer blank (``exp=10``), its
smoothed blank (``smooth=5``) and the blank's noise in the error (``terr=1``), and the Bayesian fit's Jeffreys
prior, each one setting changed from its base. They are ``Variant`` entries whose ``choice`` is None and whose
``option`` is the setting (``exp=10``). On the real blanks the longer blank is the other blank thinned ten times
less than the default, so it gives a number only where that blank holds the counts (a thinning of at most 1);
elsewhere the fit gives none, and ``input_missing`` says why beforehand, so fitbench.paired lists those pairs as
"not run here" rather than as failures. ``SETTING_LEFT_OUT`` would leave a setting out of a bench; none is.

**The base is each engine's tuned id with the reference's choices** (fitbench.adapters.REFERENCE gives the plain
reference ids). The tuned function has a knob for every setting, so starting from it every change keeps all the
other knob settings the same (``adapters.one_factor(..., near=base)``). The plain ids relate to the bases thus:
plain ``pymca`` is the same computation as ``pymca:tails=0/bg=s30``; plain ``xeray`` and ``larch`` differ from
their bases only in the error they report, and appear in the grid as that change; plain ``pyxrf`` is a different
computation from the tuned PyXRF, so its one choice (no error reported) cannot be made as one factor.

A change the tools cannot make, or cannot make as one factor, stays in ``not_runnable`` with its reason: it is
never dropped silently. On the blanks bench Larch fitting each spectrum alone (``each=1``) is left out: it takes
hours there.

Both benches run through tests/tools/xrf_tune.py (the shootout alone cannot run tuned ids), stage 'grid': the
synthetic spectra with the committed seed (20 series of 10 per condition, 10 per XFNTR curve), and the held-out
real blanks with a synthetic line (20 series of 10 per condition), with ``--robust``. Each bench is given only
the arguments that act on it (``BENCH_ARGS``).

**The experiment types' runs** (phase 5, xrf_tune.py stage 'types'): the same methods of each part
(``methods(bench, part)``: the bases and their one-factor changes) on the series each type needs, by its own tool
(``TYPES_TOOLS``): a line that decays over a series (tests/tools/xrf_trend.py: 20 series of 10 points per
condition), the detection limit (tests/tools/xrf_detect.py: 20 replicates of 10 spectra per condition and level)
and, on the synthetic bench only, an EXAFS scan across a K edge (tests/tools/xrf_exafs.py: 20 scans of 80 points
per condition) and the XFNTR curves again (tests/tools/xrf_shootout.py, the series design alone, 10 repeats,
``--robust``: the pulls per point, series_robust.csv, which the grid's committed curves lack; the shootout's own
seed, so the same draws as the grid's curves). On the real blanks the trend and the detection limit run on the
held-out blanks, as the grid does. Each tool writes into its own sub-folder (``trend``, ``detect``, ``exafs``,
``xfntr``) of ``types_folder(bench, part)``; the trend, the detection limit and EXAFS draw from their own seed
streams, so they fit spectra of their own, not the grid's. Part 4 runs in Sherpa's environment, as the grid's
part 4 does."""
import contextlib
import os
import sys
from collections import namedtuple
from dataclasses import replace

from fitbench import adapters

BENCHES = ('synthetic', 'blanks')
TOOL = 'tests/tools/xrf_tune.py'

# each engine's base: the tuned id with the plain reference id's choices but the error from the fit (and, for
# PyXRF, the tuned computation)
GRID_BASE = {
    'reader': 'p1p3',
    'xeray': 'xeray:win=2/wt=0',
    'pymca': 'pymca:tails=0/bg=s30',
    'pyxrf': 'pyxrf:bgw=0.5/wt=data',
    'larch': 'larch:scatter=full/each=0',
}

# part 2: each engine's base that fits each spectrum alone, for the engines whose GRID_BASE takes the series step
# (PyMca, XeRay and PyXRF have no such base: XeRay and PyMca already fit each spectrum alone, PyXRF has no knob)
EACH_BASE = {
    'reader': 'readereach:m=p1p3',
    'larch': 'larch:scatter=full/each=1',
}
# part 2 also re-runs these first-grid changes (engine, choice, option), from their GRID_BASE, because the tool's
# code for them changed after the first grid (backlog, phase 3 first review, item 14)
RERUN = {
    ('pyxrf', 'escape', 'model'): "PyXRF's Si escape now keeps the first fit when the escape ratio clamps to 0",
}
# parts 3 and 4: phase 4's engines, each base with the choices changed from it ((engine, base, only): ``only``
# the choices changed from it, None for every one)
PART_BASES = {
    3: (('template', 'template:win=2/series=1', None), ('bayes', 'bayes:win=2/series=1', None)),
    4: (('sherpa', 'sherpa:stat=cash/bkg=poly', None), ('sherpa', 'sherpa:stat=cash/bkg=template', ('statistics',))),
}
# the environment each part runs in (the fitting environment unless named)
PART_ENV = {4: 'xrf-sherpa'}
# settings that are not choices, measured as named changes from the part's base: (engine, knob, value)
SETTING_VARIANTS = {
    3: (('template', 'exp', '10'), ('template', 'smooth', '5'), ('template', 'terr', '1'),
        ('bayes', 'prior', 'jeffreys')),
}
# a setting left out of a bench, with why
SETTING_LEFT_OUT = {}
# one-factor changes from a base that are made as one factor from another base of the engine instead
ELSEWHERE = {
    ('sherpa', 'statistics', 'wstat', 'sherpa:stat=cash/bkg=poly'):
        "the W statistic needs the measured blank as its background, so from the quadratic it would change two "
        "choices; it is run as one factor from Sherpa's second base (Cash's statistic on the measured blank)",
}
PARTS = (1, 2, 3, 4)
# every engine's base for the side-by-side comparison, in the page's order (Sherpa's first base)
ENGINE_BASE = dict(GRID_BASE, template='template:win=2/series=1', bayes='bayes:win=2/series=1',
                   sherpa='sherpa:stat=cash/bkg=poly')
# more rows of the side-by-side, each its own after the engine's base and best variant: (engine, base id, the
# (choice, option) changed from it, or None for the base itself). Sherpa's second base and its W statistic, since W
# is what Sherpa is on the bench for and it is one factor only from that base.
SIDE_EXTRA = (('sherpa', 'sherpa:stat=cash/bkg=template', None),
              ('sherpa', 'sherpa:stat=cash/bkg=template', ('statistics', 'wstat')))

# changes the adapters realise, but not as one factor from the base: the only id with the choice is a plain id of
# another function
CONFOUNDED = {
    ('pyxrf', 'error', 'none'):
        'only the untuned PyXRF reports no error, and it is a different computation from the base, so the change '
        'would not be one factor',
}
# changes left out of a bench, with why
LEFT_OUT = {
    'blanks': {('larch', 'series', 'each'): 'left out on the blanks bench: Larch fitting each spectrum alone takes '
                                            'hours there'},
}
# part 2's each-spectrum bases left out of a bench, with why (every change from them is then left out too)
EACH_LEFT_OUT = {
    'blanks': {'larch': 'left out on the blanks bench: Larch fitting each spectrum alone takes hours there'},
}

# each bench's own arguments: only those that act on it
BENCH_ARGS = {
    'synthetic': ('--replicates', '20', '--series-replicates', '10', '--robust'),
    'blanks': ('--blank-replicates', '20', '--robust'),
}

# the experiment types' runs (phase 5): tool id -> (script, the sub-folder of the types folder it writes, its
# file of scores, the benches it runs on)
TYPES_TOOLS = {
    'trend': ('tests/tools/xrf_trend.py', 'trend', 'trend_scores.csv', BENCHES),
    'detect': ('tests/tools/xrf_detect.py', 'detect', 'detect_scores.csv', BENCHES),
    'exafs': ('tests/tools/xrf_exafs.py', 'exafs', 'exafs_scores.csv', ('synthetic',)),
    # the XFNTR curves again, the series design alone with --robust: their pulls per point (series_robust.csv)
    'xfntr': ('tests/tools/xrf_shootout.py', 'xfntr', 'series_robust.csv', ('synthetic',)),
}
# their replicates: trend series of 10 points, detection-limit replicates of 10 spectra, EXAFS scans of 80 points
TYPES_ARGS = ('--trend-replicates', '20', '--trend-points', '10', '--detect-replicates', '20')
TYPES_EXAFS_ARGS = ('--exafs-replicates', '20')
# the grid's curves' repeats, taken from the synthetic grid's own arguments, so the rerun draws what the grid drew
TYPES_XFNTR_ARGS = ('--series-replicates',
                    BENCH_ARGS['synthetic'][BENCH_ARGS['synthetic'].index('--series-replicates') + 1])

Variant = namedtuple('Variant', 'engine choice option base method')


def _check(bench, part=1):
    if bench not in BENCHES:
        raise ValueError('no bench %r (one of %s)' % (bench, ', '.join(BENCHES)))
    if part not in PARTS:
        raise ValueError('no grid part %r (one of %s)' % (part, ', '.join(map(str, PARTS))))


def base_list(part=1):
    """[(engine, base id)] of a part's new bases: GRID_BASE for part 1, EACH_BASE for part 2 (whose re-run
    changes keep their GRID_BASE), PART_BASES for parts 3 and 4 (Sherpa has two)."""
    if part == 1:
        return list(GRID_BASE.items())
    if part == 2:
        return list(EACH_BASE.items())
    return [(e, b) for e, b, _ in PART_BASES[part]]


def bases(part=1):
    """{engine: base id} of a part's new bases (base_list; an engine with two bases gives its first)."""
    out = {}
    for e, b in base_list(part):
        out.setdefault(e, b)
    return out


def setting_label(engine, option):
    """A setting that is not a choice, in plain words: 'a ten times longer blank' for ('template', 'exp=10')."""
    knob, _, value = option.partition('=')
    return adapters.SETTINGS[(engine, knob)][value]


def _rows(bench, part=1):
    """Every one-factor change of the part: (engine, choice, option, base, method id | None, reason)."""
    _check(bench, part)
    out = []
    if part == 1:
        todo = [(e, b, None) for e, b in GRID_BASE.items()]
    elif part == 2:
        todo = [(e, GRID_BASE[e], set(k for k in RERUN if k[0] == e)) for e in GRID_BASE
                if any(k[0] == e for k in RERUN)]
        todo += [(e, b, None) for e, b in EACH_BASE.items()]
    else:
        todo = [(e, b, None if only is None else {(e, ch) for ch in only}) for e, b, only in PART_BASES[part]]
    for e, base, only in todo:
        for ch, o, mid, why in adapters.one_factor(e, base):
            key = (e, ch, o)
            if only is not None and key not in only and (e, ch) not in only:
                continue
            if key + (base,) in ELSEWHERE:
                mid, why = None, ELSEWHERE[key + (base,)]
            elif mid is not None and key in CONFOUNDED:
                mid, why = None, CONFOUNDED[key]
            elif mid is not None and part == 1 and key in LEFT_OUT.get(bench, {}):
                mid, why = None, LEFT_OUT[bench][key]
            elif part == 2 and only is None and e in EACH_LEFT_OUT.get(bench, {}):
                mid, why = None, EACH_LEFT_OUT[bench][e]
            out.append((e, ch, o, base, mid, why))
    first = bases(part)
    for e, knob, value in SETTING_VARIANTS.get(part, ()):
        mid = adapters.format_id(e, dict(adapters.knobs(first[e]), **{knob: value}))
        why = SETTING_LEFT_OUT.get(bench, {}).get((e, knob, value))
        out.append((e, None, '%s=%s' % (knob, value), first[e], None if why else mid, why or 'realised'))
    return out


def variants(bench, part=1):
    """The runnable one-factor changes of a part on a bench, as ``Variant(engine, choice, option, base,
    method)``."""
    return [Variant(e, ch, o, b, mid) for e, ch, o, b, mid, _ in _rows(bench, part) if mid is not None]


def not_runnable(bench, part=1, with_base=False):
    """The one-factor changes of a part the grid cannot run on a bench: ``[(engine, choice, option, reason)]``
    (part 2's are the changes from EACH_BASE; a setting that is not a choice has choice None), or with
    ``with_base`` ``[(engine, choice, option, base, reason)]``."""
    if with_base:
        return [(e, ch, o, b, why) for e, ch, o, b, mid, why in _rows(bench, part) if mid is None]
    return [(e, ch, o, why) for e, ch, o, b, mid, why in _rows(bench, part) if mid is None]


def methods(bench, part=1):
    """Every base id and every runnable one-factor id of the part on the bench, each once, in engine order (a
    part-2 base whose every change is left out is not run)."""
    vs = variants(bench, part)
    out = []
    for e in ENGINE_BASE:
        if part == 1:
            heads = [GRID_BASE[e]] if e in GRID_BASE else []
        elif part == 2:
            heads = sorted({v.base for v in vs if v.engine == e}, key=lambda b: b != GRID_BASE.get(e))
        else:
            heads = [b for g, b in base_list(part) if g == e]
        for m in heads + [v.method for v in vs if v.engine == e]:
            if m not in out:
                out.append(m)
    return out


def folder(bench, part=1):
    """The run's sub-folder of --out: grid_<bench> for part 1, grid_<bench>_<part> after."""
    _check(bench, part)
    return 'grid_' + bench + ('' if part == 1 else '_%d' % part)


def args(bench, part=1):
    """xrf_tune.py's arguments for the bench's grid part, without --out and --jobs (part 2 names its
    sub-folder with --grid-name; part 1 keeps the first grid's arguments exactly)."""
    _check(bench, part)
    name = () if part == 1 else ('--grid-name', folder(bench, part))
    return (('--bench', bench, '--stage', 'grid') + BENCH_ARGS[bench] + name
            + ('--methods', ','.join(methods(bench, part))))


def environment(part=1):
    """The environment a part runs in: 'xrf-sherpa' (Sherpa's own, part 4) or 'fitting'."""
    _check('synthetic', part)
    return PART_ENV.get(part, 'fitting')


def blank_asked(method):
    """The measured blank a method reads, as the bench context it asks ``xrf_template_source`` with (``{}``: the
    blank of the data's exposure; ``{'exposure': n}``: n times longer), or None for a method that reads none: the
    template fit always, Sherpa with the blank as its background (``bkg=template``, Cash's or W)."""
    try:
        engine, k = adapters.engine_of(method), adapters.knobs(method)
    except (ValueError, KeyError):
        return None
    if engine == 'template':
        exp = float(k.get('exp', '1'))
        return {} if exp == 1.0 else {'exposure': exp}
    if engine == 'sherpa' and k.get('bkg') == 'template':
        return {}
    return None


_TOOLS = []
_CONDS = {}
_MISSING = {}


@contextlib.contextmanager
def _at_root():
    """The tools' modules importable and their relative paths found (they are run from the repository root)."""
    from fitbench import ROOT
    here = os.getcwd()
    for p in (str(ROOT / 'tests' / 'tools'), str(ROOT / 'tests'), str(ROOT)):
        if p not in sys.path:
            sys.path.insert(0, p)
    os.chdir(str(ROOT))
    try:
        yield
    finally:
        os.chdir(here)


def _tools():
    if not _TOOLS:
        with _at_root():
            import xrf_template_source as ts
            import xrf_blanks as xb
            import xrf_shootout as xs
        _TOOLS[:] = [ts, xb, xs]
    return _TOOLS


def _condition(bench, condition, row):
    """The tool's condition object of ``condition`` (a name of the bench's conditions.csv), or None where the name
    is not one of the bench's. On the real blanks it is rebuilt from the name (blank|line|background|ratio) with
    the thinning p of its conditions.csv row (``row``), where the row gives it; phase 5's names too: the detection
    limit's blank|line|background (its bare blank, ratio 0) and the trend's blank|line|background|N0 ratio|tau."""
    key = (bench, condition, None if row is None else row.get('p'))
    if key in _CONDS:
        return _CONDS[key]
    ts, xb, xs = _tools()
    cond = None
    with _at_root():
        if bench == 'blanks':
            parts = str(condition).split('|')
            if len(parts) == 3:
                parts.append('0')
            elif len(parts) == 5:
                parts = parts[:4]
            path = os.path.join(xb.BLANKS, parts[0] + '.csv')
            if len(parts) == 4 and os.path.isfile(path):
                try:
                    bc = xb.BlankCond(xb.load_blank(path), parts[1], float(parts[2]), float(parts[3]))
                except (KeyError, ValueError):
                    bc = None
                if bc is not None:
                    cond = bc.cond
                    if row is not None and row.get('p') not in (None, ''):
                        cond = replace(cond, thinning=float(row['p']))
        else:
            named = xs.conditions()
            if condition in named:
                cond = named[condition]
            else:
                series = xs.series_conditions()
                cond = series[condition].cond if condition in series else None
    _CONDS[key] = cond
    return cond


def input_missing(bench, method, condition, row=None):
    """Why ``method`` cannot be given its input on ``condition`` of ``bench`` (a sentence), or None where it can or
    the method reads no measured blank (``blank_asked``). Asked of the blank's own source,
    ``xrf_template_source.template_reason``, for the condition as the run made it (``row``: its conditions.csv
    row, for the real blanks' thinning). A condition the bench does not know (a test's fixture) gives None.

    This is how fitbench.paired tells a variant that was not run on a condition (its input cannot be made there:
    on the real blanks, the ten times longer blank where the other blank holds too few counts) from one that ran
    and failed: the grid knows it beforehand, from the same function the fit asks, so the tool's output need not
    record it."""
    ctx = blank_asked(method)
    if ctx is None:
        return None
    key = (bench, method, condition, None if row is None else row.get('p'))
    if key not in _MISSING:
        cond = _condition(bench, condition, row)
        why = None
        if cond is not None:
            ts = _tools()[0]
            with _at_root():
                why = ts.template_reason(cond, dict(ctx, bench=bench))
        _MISSING[key] = why
    return _MISSING[key]


def command(bench, out, part=1):
    """The tool command that runs the bench's grid part (from the repository root, with the interpreter of the
    part's environment, ``environment(part)``); it writes into ``out``/``folder(bench, part)``."""
    return [TOOL, '--out', str(out)] + list(args(bench, part))


def types_tools(bench):
    """The experiment-type tools (``TYPES_TOOLS`` ids) the stage 'types' runs on the bench: EXAFS on the synthetic
    bench only (there are no real scans across an edge)."""
    _check(bench)
    return [t for t, (_, _, _, benches) in TYPES_TOOLS.items() if bench in benches]


def types_folder(bench, part=1):
    """The types run's sub-folder of --out: types_<bench> for part 1, types_<bench>_<part> after."""
    _check(bench, part)
    return 'types_' + bench + ('' if part == 1 else '_%d' % part)


def types_args(bench, part=1):
    """xrf_tune.py's arguments for the stage 'types' of the bench's grid part (the same methods as the part's
    grid run), without --out and --jobs."""
    _check(bench, part)
    return (('--bench', bench, '--stage', 'types', '--types-name', types_folder(bench, part)) + TYPES_ARGS
            + (TYPES_EXAFS_ARGS if 'exafs' in types_tools(bench) else ())
            + (TYPES_XFNTR_ARGS if 'xfntr' in types_tools(bench) else ())
            + ('--methods', ','.join(methods(bench, part))))


def types_command(bench, out, part=1):
    """The tool command that runs the types of the bench's grid part (from the repository root, with the
    interpreter of the part's environment, ``environment(part)``); it writes into ``out``/``types_folder(bench,
    part)``/{trend,detect,exafs}."""
    return [TOOL, '--out', str(out)] + list(types_args(bench, part))


# ---- phase 6: the recommender's held-out runs ---------------------------------------------------------------------
# The hybrid recommender (tests/tools/xrf_recommend.py) is scored only on the half of the bench its rule table
# never saw (fitbench.rules: the table is built from the tuning half). One run per bench, the stage 'grid' of
# xrf_tune.py with the bench's own arguments and seed, so every row fits the same spectra as the grid's runs did on
# those conditions. Written here as literals; tests/test_xrf_recommend.py checks them against the committed split
# (rules.json, rules.make_split) and against fitbench.recommend_report.side_methods (the side-by-side's choice).

# the held-out half: the synthetic conditions and XFNTR curves held out (rules.json's split), and the real blanks
# held out (on the blanks bench, the run is sliced by blank)
HELDOUT_CONDITIONS = {
    'synthetic': ('smooth', 'hard_strong', 'hard_12keV', 'fe_easy', 'counts_60', 'counts_200', 'counts_1000',
                  'counts_10000', 'zn_cu_1', 'ga_by_zn', 'fe_by_mn', 'br_14keV', 'er_L_10keV', 'offset_+0.02',
                  'gain_+0.003', 'shelf_0.5pc', 'fwhm_250', 'hard_wing0.5', 'measured_strong',
                  'xfntr_smooth_weak', 'xfntr_hard_12keV', 'xfntr_br_14keV', 'xfntr_measured'),
    'blanks': ('E9.2-d', 'E6.1-d'),
}
# the recommender's ids each bench scores: the types the bench's grid files judge (the spectra's scores for the
# time series and the single spectrum; the XFNTR curves on the synthetic bench; the false signal on the blanks)
# the reader's option (``/reader=1``: the reader's own code path) beside the bench's recommender, for the types the
# reader's window gives
HELDOUT_RECOMMENDERS = {
    'synthetic': ('recommender:type=time_series', 'recommender:type=single_spectrum', 'recommender:type=xfntr',
                  'recommender:type=time_series/reader=1', 'recommender:type=single_spectrum/reader=1',
                  'recommender:type=xfntr/reader=1'),
    'blanks': ('recommender:type=time_series', 'recommender:type=single_spectrum',
               'recommender:type=detection_limit', 'recommender:type=time_series/reader=1',
               'recommender:type=single_spectrum/reader=1'),
}
# every engine's base and best variant beside it: the side-by-side's rows of the equal-terms page (fitbench.paired:
# each engine's base, its best variant per type and bench, Sherpa's second base and its W statistic), over the
# grid runs' sections, in engine order. Sherpa's are listed apart: they run only in Sherpa's own environment, so
# the held-out run (in the fitting environment) leaves them out, and the report takes their rows on the held-out
# conditions from the grid's part 4, which fitted the same spectra.
HELDOUT_SIDE = {
    'synthetic': ('p1p3', 'p1p2p3', 'xeray:win=2/wt=0', 'xeray:series=1', 'xeray:win=2/wt=1', 'pymca:tails=0/bg=s30',
                  'pymca:tails=0/bg=s30/range=narrow', 'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=data/range=narrow',
                  'larch:scatter=full/each=0', 'larch:scatter=full/each=1', 'template:win=2/series=1',
                  'template:win=2/series=1/exp=10', 'template:win=2/series=0', 'bayes:win=2/series=1',
                  'bayes:win=2/series=1/prior=jeffreys', 'bayes:win=2/series=1/width=detector'),
    'blanks': ('p1p3', 'p1p2p3', 'p1p3+credible', 'xeray:win=2/wt=0', 'xeray:series=1', 'xeray:win=2/wt=1',
               'pymca:tails=0/bg=s30', 'pymca:tails=0/bg=s30/range=narrow', 'pymca:tails=1/bg=s30',
               'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=data/esc=1', 'larch:scatter=full/each=0',
               'template:win=2/series=1', 'template:win=2/series=1/terr=1', 'template:win=2/series=0',
               'template:win=2/series=1/smooth=5', 'bayes:win=2/series=1', 'bayes:win=2/series=1/width=detector'),
}
HELDOUT_SHERPA = {
    'synthetic': ('sherpa:stat=cash/bkg=poly', 'sherpa:stat=cash/bkg=template', 'sherpa:stat=wstat/bkg=template',
                  'sherpa:stat=cash/bkg=poly/series=0'),
    'blanks': ('sherpa:stat=cash/bkg=poly', 'sherpa:stat=cash/bkg=template', 'sherpa:stat=wstat/bkg=template',
               'sherpa:stat=cash/bkg=poly/series=0'),
}


def heldout_folder(bench):
    """The held-out run's sub-folder of --out: heldout_<bench>."""
    _check(bench)
    return 'heldout_' + bench


def heldout_methods(bench):
    """The held-out run's methods: the recommender's ids, then every engine's base and best variant (not Sherpa's,
    which run in their own environment: ``HELDOUT_SHERPA``)."""
    _check(bench)
    return list(HELDOUT_RECOMMENDERS[bench]) + list(HELDOUT_SIDE[bench])


def heldout_args(bench):
    """xrf_tune.py's arguments for the bench's held-out run, without --out and --jobs: the stage 'grid' with the
    bench's arguments, its sub-folder, the held-out half (``--conditions`` on the synthetic bench, ``--blanks`` on
    the real blanks) and the methods."""
    _check(bench)
    where = ('--conditions' if bench == 'synthetic' else '--blanks', ','.join(HELDOUT_CONDITIONS[bench]))
    return (('--bench', bench, '--stage', 'grid') + BENCH_ARGS[bench] + ('--grid-name', heldout_folder(bench))
            + where + ('--methods', ','.join(heldout_methods(bench))))


def heldout_command(bench, out):
    """The tool command of the bench's held-out run (from the repository root, in the fitting environment); it
    writes into ``out``/``heldout_folder(bench)``, with the recommender's choices in recommend_log.csv there."""
    return [TOOL, '--out', str(out)] + list(heldout_args(bench))


# ---- phase 6: the recommender's held-out types runs -----------------------------------------------------------------
# The experiment types' runs (the stage 'types', above) on the held-out half only, with the recommender: the detection
# limit and the time series' rate scored on the held-out half as the rule table scored them on the tuning half (the
# false alarms, the power at the empirical threshold and the calibration; the rate's bias and pulls), not by the grid's
# false signal and per-spectrum scores alone. The held-out half of each tool's conditions is rules.make_split's: on
# the synthetic bench each tool's conditions are one factor, alternately tuning and held out in its design's order
# (the trend's tau3x series, the detection limit's hard and measured, the EXAFS scans cu_1000, zn_300 and zn_3000),
# and the XFNTR curves held out; on the real blanks the held-out blanks (the blank is the first field of the trend's
# and the detection limit's names). The tools seed every condition by its place in the full design, so these are the
# same draws as the committed types runs' on those conditions, and Sherpa's rows (its own environment) are taken from
# the types runs' part 4. Written as literals; tests/test_xrf_recommend.py checks them against make_split and
# against recommend_report.side_methods over the types sections.
HELDOUT_TYPES_CONDITIONS = {
    'synthetic': ('smooth|tau3x', 'hard|tau3x', 'counts_300|tau3x', 'hard', 'measured', 'cu_1000', 'zn_300',
                  'zn_3000', 'xfntr_smooth_weak', 'xfntr_hard_12keV', 'xfntr_br_14keV', 'xfntr_measured'),
    'blanks': HELDOUT_CONDITIONS['blanks'],
}
# the recommender's ids of the types runs: each runs only on its own type's series (xrf_tune.tool_methods): the time
# series on the trend's, the detection limit on its own conditions, XFNTR on the curves (EXAFS has no recommender
# type, so its scans hold the engines only). The reader's option where the reader's window gives the type.
HELDOUT_TYPES_RECOMMENDERS = {
    'synthetic': ('recommender:type=time_series', 'recommender:type=time_series/reader=1',
                  'recommender:type=detection_limit', 'recommender:type=xfntr', 'recommender:type=xfntr/reader=1'),
    'blanks': ('recommender:type=time_series', 'recommender:type=time_series/reader=1',
               'recommender:type=detection_limit'),
}
# every engine's base and best variant of the types sections' side-by-sides (fitbench.paired: the trend's, the
# detection limit's, EXAFS's and the XFNTR curves'), in engine order; Sherpa's apart, as for the grid's held-out runs
HELDOUT_TYPES_SIDE = {
    'synthetic': ('p1p3', 'p1p2p3', 'readereach:m=p1p3', 'xeray:win=2/wt=0', 'xeray:win=2/wt=1', 'xeray:series=1',
                  'pymca:tails=0/bg=s30', 'pymca:tails=0/bg=c2', 'pymca:tails=0/bg=s30/range=narrow',
                  'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=model', 'pyxrf:bgw=0.5/wt=data/range=narrow',
                  'larch:scatter=full/each=0', 'template:win=2/series=1', 'template:win=2/series=1/exp=10',
                  'bayes:win=2/series=1', 'bayes:win=2/series=1/width=detector',
                  'bayes:win=2/series=1/prior=jeffreys'),
    'blanks': ('p1p3', 'xeray:win=2/wt=0', 'xeray:series=1', 'xeray', 'pymca:tails=0/bg=s30',
               'pymca:tails=0/bg=s30/range=narrow', 'pymca:tails=0/bg=c2', 'pyxrf:bgw=0.5/wt=data',
               'pyxrf:bgw=0.5/wt=data/range=narrow', 'pyxrf:bgw=0.5/wt=data/esc=1', 'larch:scatter=full/each=0',
               'template:win=2/series=1', 'template:win=2/series=1/terr=1', 'bayes:win=2/series=1',
               'bayes:win=2/series=1/prior=jeffreys'),
}
HELDOUT_TYPES_SHERPA = {
    'synthetic': ('sherpa:stat=cash/bkg=poly', 'sherpa:stat=cash/bkg=template', 'sherpa:stat=wstat/bkg=template'),
    'blanks': ('sherpa:stat=cash/bkg=poly', 'sherpa:stat=cash/bkg=template', 'sherpa:stat=wstat/bkg=template'),
}


def heldout_types_folder(bench):
    """The held-out types run's sub-folder of --out: heldout_types_<bench>."""
    _check(bench)
    return 'heldout_types_' + bench


def heldout_types_methods(bench):
    """The held-out types run's methods: the recommender's ids, then every engine's base and best variant of the
    types sections (not Sherpa's: ``HELDOUT_TYPES_SHERPA``)."""
    _check(bench)
    return list(HELDOUT_TYPES_RECOMMENDERS[bench]) + list(HELDOUT_TYPES_SIDE[bench])


def heldout_types_args(bench):
    """xrf_tune.py's arguments for the bench's held-out types run, without --out and --jobs: the stage 'types' with
    the types runs' arguments, its sub-folder, the held-out half (``--conditions`` on the synthetic bench, each tool
    taking the names it knows; ``--blanks`` on the real blanks) and the methods."""
    _check(bench)
    where = ('--conditions' if bench == 'synthetic' else '--blanks', ','.join(HELDOUT_TYPES_CONDITIONS[bench]))
    a = list(types_args(bench))
    a[a.index('--types-name') + 1] = heldout_types_folder(bench)
    a = a[:a.index('--methods')]
    return tuple(a) + where + ('--methods', ','.join(heldout_types_methods(bench)))


def heldout_types_command(bench, out):
    """The tool command of the bench's held-out types run (from the repository root, in the fitting environment);
    it writes into ``out``/``heldout_types_folder(bench)``/{trend,detect,exafs,xfntr}, each with the recommender's
    choices in its recommend_log.csv."""
    return [TOOL, '--out', str(out)] + list(heldout_types_args(bench))
