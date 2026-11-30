"""The hybrid recommender's page (fitbench phase 6, task 3): how it does on the held-out half of the bench, how
often it chose each method, and how often it recognised the conditions wrongly.

    side_methods(data=None) -> {bench: [method id]}   every engine's base and best variant (the side-by-side's rows)
    standing(bench, x, kind, heldout, data) -> {'entries', 'scores', 'conditions'} | None
    choices(log_rows) -> {type: Counter(area method)}, {type: Counter(method that gave the number)}
    confusion(log_rows, heldout) -> {axis: Counter((truth level, recognised level))}
    page(heldout, data=None) -> the Markdown of docs/studies/fitbench/recommender.md
    python -m fitbench recommender [--run heldout_synthetic=DIR] [--run heldout_blanks=DIR] [--out FILE]

**The held-out runs** (fitbench.runs.GRID_RUNS: ``heldout_synthetic``, ``heldout_blanks``; fitbench.grid.heldout_args)
fit the recommender beside every engine's base and best variant on the held-out half of the rule table's split
only (rules.json: the synthetic conditions and XFNTR curves held out, and the real blanks held out). The rule table
was built from the tuning half alone (fitbench.rules), so no row here was seen by it.

**The side-by-side** is the equal-terms page's (fitbench.paired.side_by_side), restricted to the held-out
conditions, with the recommender as one more row: each engine's base, its best variant for the type and bench
(chosen by the equal-terms page from all the grid's conditions, both halves: an advantage to the engines, not to
the recommender), and Sherpa's second base and W statistic. A row's numbers come from the held-out run where it
has the method, else from the latest grid run that has it (Sherpa's, which run in their own environment: the grid's
part 4); every run fits the same spectra on a condition. Each cell is the median over the held-out conditions where
every row gives the score of how far the score is from ideal (lower is better), and in brackets on how many of them
the row is the nearest to ideal.

**The choices and the recognition** come from the held-out run's recommend_log.csv (one row per call: the
condition, replicate, type, the levels recognised, the methods chosen and what gave each spectrum's number). The
recognition is the same for every type on a series, so the confusion counts each (condition, replicate) once: the
levels the condition's truth implies (fitbench.levels, from the run's conditions.csv; an XFNTR curve: 'changing'
series, the rest unknown) against those recognised. Standard library only."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from fitbench import ROOT, grid, levels as L, paired, rules
from fitbench.experiments import EXPERIMENTS

PAGE = 'docs/studies/fitbench/recommender.md'
LOG_FILE = 'recommend_log.csv'
# the recogniser on the tuning half (tests/tools/xrf_recommend.py --tuning-recognition; numpy, so not made here)
TUNING_RECOGNITION = 'docs/studies/fitbench/recognition_tuning.csv'
# the grid runs' sections the held-out runs give: (type, kind) per bench
SECTIONS = {'synthetic': (('time_series', 'scores'), ('single_spectrum', 'scores'), ('xfntr', 'series')),
            'blanks': (('time_series', 'scores'), ('single_spectrum', 'scores'), ('detection_limit', 'detection'))}
RECOMMENDER = 'recommender'
READER_OPTION = 'reader_option'
# the two recommenders' rows, in plain words: the bench's (every method the bench runs) and the reader's option
# (the reader's own code path, lss_core.fluorescence.fit_line_series_recommended: only the reader's fits)
WHO = {RECOMMENDER: "the bench's recommender", READER_OPTION: "the reader's option"}
_EXPERIMENT = {x.id: x for x in EXPERIMENTS}


def recommender_id(type):
    return 'recommender:type=%s' % type


def reader_option_id(type):
    return 'recommender:type=%s/reader=1' % type


def _is_reader(row):
    return str(row.get('reader', '')) == '1'


# ---- the side-by-side's rows -----------------------------------------------------------------------------------

def _grid_data(data=None):
    return paired.with_pulls(paired._by_run(paired.default_data() if data is None else data))


def _side(x, kind, bench, data):
    runs = [(r.id, part, data.get(r.id)) for r, part in paired.runs_for(kind, bench)]
    return paired.side_by_side(x, kind, runs, paired._judged(x, kind, runs)), runs


def side_methods(data=None):
    """{bench: [method id]}: every engine's base and best variant over the grid runs' sections of the held-out run
    (``SECTIONS``), in engine order (fitbench.grid.ENGINE_BASE), each once; from the committed grid runs."""
    data = _grid_data(data)
    by = {}
    for bench, secs in SECTIONS.items():
        per = {}
        for t, kind in secs:
            sb, _ = _side(_EXPERIMENT[t], kind, bench, data)
            for e, _, m, _ in (sb or {}).get('entries', ()):
                per.setdefault(e, [])
                if m not in per[e]:
                    per[e].append(m)
        by[bench] = [m for e in grid.ENGINE_BASE for m in per.get(e, [])]
    return by


# ---- the held-out half -------------------------------------------------------------------------------------------

def _split():
    return rules.read().data['split']


def is_heldout(bench, kind, condition, split=None):
    """True for a condition of the held-out half (the committed split, rules.json)."""
    split = split or _split()
    if bench == 'blanks':
        return str(condition).split('|', 1)[0] in split['blanks']['held_out']
    return condition in (split['synthetic'].get(kind) or {}).get('held_out', ())


def load(folder, run_id):
    """A held-out run's files (fitbench.paired.load), its curves joined to their pulls (series_robust.csv, written
    beside them with --robust), and its log (``LOG_FILE``) as ``'log'``; None where the folder is absent."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    d = paired.load(folder, run_id)
    pulls = paired._read(folder / 'series_robust.csv')
    if d.get('series_scores.csv') and pulls is not None:
        paired._join_series_robust(d['series_scores.csv'], pulls)
    d['log'] = paired._read(folder / LOG_FILE) or []
    return d


def default_heldout():
    """{bench: load(folder) or None} of the committed held-out runs."""
    from fitbench.runs import GRID_RUNS
    out = {}
    for r in GRID_RUNS:
        if paired.is_heldout(r):
            out[paired._bench_of(r)] = load(ROOT / r.folder, r.id)
    return out


def _median(vals):
    vals = sorted(vals)
    if not vals:
        return None
    h = len(vals) // 2
    return vals[h] if len(vals) % 2 else 0.5 * (vals[h - 1] + vals[h])


def standing(bench, x, kind, heldout, data=None):
    """The side-by-side on the held-out conditions with the recommender as a row: ``{'entries': [(engine, what,
    method, from run)], 'scores': [(score, n, [(median distance | None, wins)])], 'conditions': n}`` or None."""
    x = _experiment(x)
    data = _grid_data(data)
    sb, runs = _side(x, kind, bench, data)
    split = _split()
    rows_of = {}
    for run_id, _, d in runs:                     # later runs replace earlier ones, method by method
        if not d:
            continue
        rows, robust = paired._rows_for(kind, d)
        per = {}
        for r in paired.merged(rows, robust):
            if is_heldout(bench, kind, r['condition'], split):
                per.setdefault(r['method'], {})[r['condition']] = (r, run_id)
        rows_of.update(per)
    if heldout:
        rows, robust = paired._rows_for(kind, heldout)
        per = {}
        for r in paired.merged(rows, robust):
            if is_heldout(bench, kind, r['condition'], split):
                per.setdefault(r['method'], {})[r['condition']] = (r, grid.heldout_folder(bench))
        rows_of.update(per)
    entries = [(who, WHO[who], mid) for who, mid in ((RECOMMENDER, recommender_id(x.id)),
                                                     (READER_OPTION, reader_option_id(x.id))) if mid in rows_of]
    entries += [(e, what, m) for e, what, m, _ in (sb or {}).get('entries', ()) if m in rows_of]
    if not entries:
        return None
    conds = [c for c in rows_of[entries[0][2]] if all(c in rows_of[m] for _, _, m in entries)]
    scores = []
    for name in paired.scored(x, kind):
        dist = {}
        for c in conds:
            got = [paired.score(name, rows_of[m][c][0]) for _, _, m in entries]
            if all(g is not None for g in got):
                dist[c] = [g[1] for g in got]
        cells = [(_median([d[i] for d in dist.values()]), sum(d[i] <= min(d) for d in dist.values()))
                 for i in range(len(entries))]
        scores.append((name, len(dist), cells))
    froms = [sorted({rows_of[m][c][1] for c in conds}) for _, _, m in entries]
    return dict(entries=[e + (', '.join(f),) for e, f in zip(entries, froms)], scores=scores, conditions=len(conds))


def _experiment(x):
    return _EXPERIMENT[x] if isinstance(x, str) else x


# ---- the log -----------------------------------------------------------------------------------------------------

def _data_rows(log_rows):
    return [r for r in log_rows or () if r.get('purpose') == 'data']


def choices(log_rows):
    """({type: Counter(area method chosen)}, {type: Counter(method that gave a spectrum its number)}) over the
    log's data calls (not the calibration's); the reader's option's under "<type> (the reader's option)"."""
    chosen, gave = {}, {}
    for r in _data_rows(log_rows):
        key = r['type'] + (" (the reader's option)" if _is_reader(r) else '')
        chosen.setdefault(key, Counter())[r.get('area_method', '')] += 1
        g = gave.setdefault(key, Counter())
        for part in filter(None, (r.get('filled') or '').split('; ')):
            m, _, n = part.rpartition(' (')
            g[m] += int(n.rstrip(')') or 0)
        missing = int(r.get('spectra') or 0) - int(r.get('given') or 0)
        if missing:
            g['no number'] += missing
    return chosen, gave


def _truth_levels(heldout_data):
    """{condition: {axis: level}} the truth implies, from the run's conditions.csv; the XFNTR curves too."""
    out = {}
    for row in (heldout_data or {}).get('conditions.csv') or ():
        out[row['condition']] = L.levels(None, row)
    for row in (heldout_data or {}).get('series_scores.csv') or ():
        out.setdefault(row['condition'], L.curve(None, row['condition'], 'xfntr'))
    return out


def confusion(log_rows, heldout_data):
    """{axis: Counter((truth level, recognised level))}, each (condition, replicate) of the log's data calls once:
    the bench's recommender's (the reader's option states less: no neighbours)."""
    truth = _truth_levels(heldout_data)
    seen, out = set(), {a: Counter() for a in L.AXES}
    for r in [r for r in _data_rows(log_rows) if not _is_reader(r)]:
        k = (r['condition'], r.get('replicate', ''))
        if k in seen:
            continue
        seen.add(k)
        t = truth.get(r['condition'], {})
        for a in L.AXES:
            out[a][(t.get(a, L.UNKNOWN), r.get('recognised_' + a, L.UNKNOWN))] += 1
    return out


def rates(counter):
    """(n, truth known, recognised wrongly, recognised unknown, wrong among those both known) of one axis."""
    n = sum(counter.values())
    known = sum(v for (t, _), v in counter.items() if t != L.UNKNOWN)
    wrong = sum(v for (t, g), v in counter.items() if t != L.UNKNOWN and g != L.UNKNOWN and g != t)
    unknown = sum(v for (t, g), v in counter.items() if t != L.UNKNOWN and g == L.UNKNOWN)
    return n, known, wrong, unknown


# ---- the page ----------------------------------------------------------------------------------------------------

def _g(v):
    return paired._g(v)


def _pct(a, b):
    return '%d %%' % round(100.0 * a / b) if b else '–'


def _commands():
    out = []
    for bench in grid.BENCHES:
        out.append('- `%s` (%s), seed %d, the fitting environment: `python %s`' % (
            grid.heldout_folder(bench), paired.BENCH_LABEL[bench], 20261125,
            ' '.join(grid.heldout_command(bench, 'docs/studies/fitbench/equal_terms'))))
    return out


def page(heldout, data=None):
    """The page's Markdown. ``heldout``: {bench: ``load(...)`` or None}; ``data``: the grid runs (default the
    committed ones)."""
    data = _grid_data(data)
    t = rules.read().data
    sp = t['split']
    lines = ['# The hybrid recommender, on the held-out half', '',
             'Written by `python -m fitbench recommender` (fitbench/recommend_report.py) from the held-out runs; not '
             'edited by hand. Two recommenders are scored. **The bench\'s recommender** '
             '(tests/tools/xrf_recommend.py) recognises a series\' conditions from its counts and what is stated '
             'about it (the line, the resolution, the calibration, the beam and the detector\'s Fano factor and Si '
             'escape, the elements\' lines from the tables: what every engine is told), looks up the method for the '
             'experiment type in the rule table ([rules.md](rules.md)), and runs it with every method the bench has, '
             'falling back in the table\'s order and then to the reader\'s own fit where a method gives no number. '
             '**The reader\'s option** (`recommender:type=<type>/reader=1`) is the reader\'s own code path, '
             'lss_core.fluorescence.fit_line_series_recommended, as the reader\'s Fit lines runs it with the '
             'preference on: only the reader\'s own fits, through the reader\'s copy of the table, with no '
             'neighbours stated, the detector\'s noise as set, and the reader\'s default (p1p3 with the line check) '
             'as the last resort. The reader\'s preference points to its row.', '',
             '**The rule table was built only on the tuning half of the bench** (fitbench.rules: every held-out '
             'condition\'s rows are dropped before anything is computed), and everything on this page is scored on '
             'the other half only: the synthetic conditions %s; the XFNTR curves %s; the real blanks %s (the 9.2 and '
             '6.1 keV beams only). The recogniser\'s thresholds (lss_core/xrf_conditions.py) were set on the tuning '
             'half\'s spectra only, too; its recognition there is in the last section but one. No number here was '
             'seen by the table or by the recogniser\'s thresholds.' % (
                 ', '.join(sp['synthetic']['scores']['held_out']),
                 ', '.join(sp['synthetic'].get('series', {}).get('held_out', ())),
                 ', '.join(sp['blanks']['held_out'])), '',
             'How each number is made: each method\'s calibrated estimates on each held-out condition are scored as '
             'on the equal-terms page (|bias|, SD, |pull SD − 1|, |coverage − 0.68|, ...: how far from ideal, lower '
             'is better). The recommender divides each method it runs by that method\'s own calibration, as the '
             'bench calibrates every engine, so its numbers are in photons too. A cell is the median of those '
             'distances over the held-out conditions where every row gives the score, and in brackets on how many '
             'of them the row is the nearest to ideal. The engines\' best variants were chosen by the equal-terms '
             'page from both halves, which favours them, not the recommender.', '']
    lines += ['## Where it stands on the held-out half', '']
    for bench in grid.BENCHES:
        h = (heldout or {}).get(bench)
        for typ, kind in SECTIONS[bench]:
            x = _experiment(typ)
            lines += ['### %s, %s' % (paired._short(x), paired.BENCH_LABEL[bench]), '']
            if not h:
                lines += ['Not run yet: the held-out run `%s` has no results.' % grid.heldout_folder(bench), '']
                continue
            st = standing(bench, x, kind, h, data)
            if st is None or not any(e[0] in WHO for e in st['entries']):
                lines += ['No results of the recommender here.', '']
                continue
            header = ['Row', 'Method', 'From']
            for name, n, _ in st['scores']:
                header.append('%s (%s; %d %s)' % (paired.DISTANCE_WORDS[name], paired.SCORE_UNITS[name], n,
                                                  paired.UNIT_WORDS[kind]))
            rows = []
            for i, (e, what, m, frm) in enumerate(st['entries']):
                who = '**%s**' % WHO[e] if e in WHO else '%s, %s' % (paired._engine_name(e), what)
                rows.append([who, '`%s`' % m, frm] + ['%s (%d)' % (_g(c[i][0]), c[i][1]) if c[i][0] is not None
                                                      else 'not scored' for _, _, c in st['scores']])
            lines += paired._table(header, rows)
            first = st['scores'][0] if st['scores'] else None
            for i, (e, _, _, _) in enumerate(st['entries']):
                if e not in WHO or not first or first[2][i][0] is None:
                    continue
                me = first[2][i][0]
                rank = 1 + sum(c[0] is not None and c[0] < me for k, c in enumerate(first[2]) if k != i)
                lines += ['', 'On %s %s is %s of %d rows (median %s over %d held-out %s).' % (
                    paired.DISTANCE_WORDS[first[0]], WHO[e], _ordinal(rank), len(st['entries']), _g(me),
                    first[1], paired.UNIT_WORDS[kind])]
            lines += ['']
    lines += ['## How often it chose each method', '']
    logs = {b: (h or {}).get('log') for b, h in (heldout or {}).items()}
    if not any(logs.values()):
        lines += ['Not run yet: no held-out run has a recommend_log.csv.', '']
    for bench in grid.BENCHES:
        log = logs.get(bench)
        if not log:
            continue
        chosen, gave = choices(log)
        lines += ['### %s' % paired.BENCH_LABEL[bench][:1].upper() + paired.BENCH_LABEL[bench][1:], '',
                  'One call per series (one condition, one replicate); the method the table named for the area, and '
                  'the methods that gave each spectrum its number (where the area method gave none, the fallback '
                  'that did).', '']
        rows = []
        for typ in sorted(chosen):
            calls = sum(chosen[typ].values())
            spectra = sum(gave[typ].values())
            for m, n in chosen[typ].most_common():
                rows.append([typ.replace('_', ' '), 'chosen for the area', '`%s`' % m, n, _pct(n, calls)])
            for m, n in gave[typ].most_common():
                rows.append([typ.replace('_', ' '), 'gave the number', m if m == 'no number' else '`%s`' % m, n,
                             _pct(n, spectra)])
        lines += paired._table(('Type', 'Count of', 'Method', 'Calls or spectra', 'Share'), rows) + ['']
    lines += ['## Its recognition errors', '',
              'Per condition axis, on the held-out half: the level the condition\'s truth implies (fitbench.levels) '
              'against the level recognised from the spectra, each series once. "Wrong" counts a known truth '
              'recognised as another known level; "unknown" a known truth the recogniser could not tell (it says '
              'unknown rather than guess, mostly on the detector axis). A truth level that is unknown (the levels '
              'cannot tell it from the condition) is counted apart and never as an error. This is the bench\'s '
              'recommender\'s recognition (the reader\'s option states no neighbours, so its neighbours axis is '
              'unknown).', '']
    if not any(logs.values()):
        lines += ['Not run yet.', '']
    for bench in grid.BENCHES:
        log = logs.get(bench)
        if not log:
            continue
        conf = confusion(log, heldout.get(bench))
        lines += ['### %s' % paired.BENCH_LABEL[bench][:1].upper() + paired.BENCH_LABEL[bench][1:], '']
        rows = []
        for a in L.AXES:
            n, known, wrong, unknown = rates(conf[a])
            rows.append([a.replace('_', ' '), n, known, '%d (%s)' % (wrong, _pct(wrong, known)),
                         '%d (%s)' % (unknown, _pct(unknown, known))])
        lines += paired._table(('Axis', 'Series', 'Truth known', 'Wrong', 'Unknown'), rows) + ['']
        lines += ['The confusion (truth → recognised: series):', '']
        rows = [[a.replace('_', ' '), '; '.join('%s → %s: %d' % (tl, gl, v) for (tl, gl), v in sorted(conf[a].items()))]
                for a in L.AXES]
        lines += paired._table(('Axis', 'Truth → recognised'), rows) + ['']
    lines += _tuning_section(read_tuning_recognition())
    lines += ['## The runs', '',
              'From the repository root, in the fitting environment (each writes recommend_log.csv beside its '
              'scores). Sherpa\'s methods run only in its own environment, so the held-out runs leave them out: '
              'their rows above are the grid\'s part 4 on the same conditions (the same draws).', '']
    lines += _commands()
    lines += ['', 'The page: `python -m fitbench recommender`.', '']
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines) + '\n'


def read_tuning_recognition(path=None):
    """The rows of TUNING_RECOGNITION (one per series: bench, condition, replicate, truth_<axis>,
    recognised_<axis>), or None where the file is not there."""
    p = Path(path) if path else ROOT / TUNING_RECOGNITION
    if not p.exists():
        return None
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def tuning_confusion(rows):
    """{bench: {axis: Counter((truth level, recognised level))}} of TUNING_RECOGNITION's rows."""
    out = {}
    for r in rows:
        by = out.setdefault(r['bench'], {a: Counter() for a in L.AXES})
        for a in L.AXES:
            by[a][(r.get('truth_' + a) or L.UNKNOWN, r.get('recognised_' + a) or L.UNKNOWN)] += 1
    return out


def _tuning_section(rows):
    lines = ['## Its recognition on the tuning half', '',
             'Where the recogniser\'s own thresholds were set (lss_core/xrf_conditions.py\'s docstring says how and '
             'from which numbers): the bench\'s tuning half only, the synthetic spectra\'s tuning conditions, the tuning '
             'XFNTR curves and the tuning blanks\' conditions with a line, the bench\'s own draws (replicates 0-4 of '
             'each synthetic condition and curve, 0-1 of each blank\'s), recognised as the recommender does. Counted as on the held-out half '
             'above. From `%s`, written by `python tests/tools/xrf_recommend.py --tuning-recognition`.'
             % TUNING_RECOGNITION, '']
    if not rows:
        return lines + ['Not written yet.', '']
    conf = tuning_confusion(rows)
    blanks = [r for r in rows if r['bench'] == 'blanks']
    off = sum(r.get('recognised_calibration') == 'offset_error' for r in blanks)
    if blanks:
        lines += ['**The calibration axis on the real blanks.** It reads %d of the %d tuning real-blank series as '
                  'offset_error. Its threshold (CALIBRATION_OFF) was set on synthetic spectra, whose energy scale is '
                  'known; the real blanks\' truth is unknown (the levels cannot tell it from the condition), so these '
                  'calls are neither right nor wrong here, and the lookup on the real blanks leans on that axis: most '
                  'of them take the cells of an energy offset.' % (off, len(blanks)), '']
    for bench in grid.BENCHES:
        if bench not in conf:
            continue
        c = conf[bench]
        lines += ['### %s' % paired.BENCH_LABEL[bench][:1].upper() + paired.BENCH_LABEL[bench][1:], '']
        tab = []
        for a in L.AXES:
            n, known, wrong, unknown = rates(c[a])
            tab.append([a.replace('_', ' '), n, known, '%d (%s)' % (wrong, _pct(wrong, known)),
                        '%d (%s)' % (unknown, _pct(unknown, known))])
        lines += paired._table(('Axis', 'Series', 'Truth known', 'Wrong', 'Unknown'), tab) + ['']
        lines += ['The confusion (truth → recognised: series):', '']
        tab = [[a.replace('_', ' '), '; '.join('%s → %s: %d' % (tl, gl, v) for (tl, gl), v in sorted(c[a].items()))]
               for a in L.AXES]
        lines += paired._table(('Axis', 'Truth → recognised'), tab) + ['']
    return lines


def _ordinal(n):
    return {1: 'first', 2: 'second', 3: 'third'}.get(n, '%dth' % n)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m fitbench recommender',
                                 description="write the recommender's page from the held-out runs")
    ap.add_argument('--run', action='append', default=[], metavar='ID=DIR',
                    help='a held-out run\'s folder by its run id (%s)' % ', '.join(
                        grid.heldout_folder(b) for b in grid.BENCHES))
    ap.add_argument('--out', default=None, help='the page to write (default %s)' % PAGE)
    a = ap.parse_args(argv)
    heldout = default_heldout()
    ids = {grid.heldout_folder(b): b for b in grid.BENCHES}
    for spec in a.run:
        run_id, sep, folder = spec.partition('=')
        if not sep or run_id not in ids:
            ap.error('--run takes ID=DIR with ID one of %s' % ', '.join(ids))
        heldout[ids[run_id]] = load(folder, run_id)
    out = Path(a.out) if a.out else ROOT / PAGE
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page(heldout))
    print('wrote %s' % out)
    return 0
