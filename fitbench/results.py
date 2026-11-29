"""Every run's committed scores in one long table: one row per (run, condition, method, score), with the
condition's level on every condition axis.

    table(reg) -> list of dict rows, keys KEYS

Where each score comes from:
- scores.csv (one row per condition and method): bias; precision (its `sd`); pull_sd; failure_rate (failed / n);
  time (sec_per_spectrum). Experiment: the run's single-spectrum type.
- series_scores.csv of a synthetic run (one row per XFNTR curve and method): worst_point (`worst`), shape_chi2
  (`chi2_dof`). Experiment: XFNTR curves.
- series_scores.csv of the real-series run (one row per series and method): self_bias, pull_sd
  (`diff_pull_sd`), failure_rate (failed / n), time (sec_per_spectrum). Experiment: time series.
- zero.csv (conditions with no line): false_signal (`false_per100`). Experiment: detection limit, or the
  single-spectrum type where the run does not cover detection limits.

A value is the committed text as it stands, except failure_rate, which is computed ('%.6g'). An empty value
(a score the run did not give) makes no row. A run whose files are absent (a private run) is skipped."""
import csv

from fitbench import ROOT, levels as L
from fitbench.registry import SCORES

AXIS_IDS = L.AXES
KEYS = ['run', 'study', 'source', 'experiment', 'condition'] + list(AXIS_IDS) + ['method', 'score', 'value']

SCORES_COLUMNS = (('bias', 'bias'), ('precision', 'sd'), ('pull_sd', 'pull_sd'), ('failure_rate', None),
                  ('time', 'sec_per_spectrum'))
CURVE_COLUMNS = (('worst_point', 'worst'), ('shape_chi2', 'chi2_dof'))
REAL_COLUMNS = (('self_bias', 'self_bias'), ('pull_sd', 'diff_pull_sd'), ('failure_rate', None),
                ('time', 'sec_per_spectrum'))
ZERO_COLUMNS = (('false_signal', 'false_per100'),)


def _read(path):
    if not path.exists():
        return None
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def _failure_rate(row):
    try:
        n, failed = float(row['n']), float(row['failed'])
    except (KeyError, TypeError, ValueError):
        return ''
    return '%.6g' % (failed / n) if n else ''


def _source(run, experiment):
    """The run's data source for an experiment type, from its (source, experiment) pairs."""
    sources = sorted({s for s, x in run.pairs() if x == experiment})
    if len(sources) != 1:
        raise ValueError('run %r: %d data sources for experiment %r' % (run.id, len(sources), experiment))
    return sources[0]


def _experiment(run, wanted, fallback):
    have = {x for _, x in run.pairs()}
    if wanted in have:
        return wanted
    if fallback in have:
        return fallback
    raise ValueError('run %r covers neither %r nor %r' % (run.id, wanted, fallback))


def _rows(run, experiment, lv, records, columns, name_key):
    source = _source(run, experiment)
    out = []
    for rec in records:
        for score, col in columns:
            value = _failure_rate(rec) if col is None else (rec.get(col) or '')
            if value == '':
                continue
            row = {'run': run.id, 'study': run.study, 'source': source, 'experiment': experiment,
                   'condition': rec[name_key]}
            row.update(lv(rec))
            row.update(method=rec['method'], score=score, value=value)
            out.append(row)
    return out


def _run_rows(run):
    folder = ROOT / run.folder
    conds = {r['condition']: r for r in (_read(folder / 'conditions.csv') or [])}

    def by_condition(rec):
        return L.levels(run, conds.get(rec['condition'], {}))

    out = []
    scores = _read(folder / 'scores.csv')
    if scores is not None:
        x = _experiment(run, 'single_spectrum', 'time_series')
        out += _rows(run, x, by_condition, scores, SCORES_COLUMNS, 'condition')
    series = _read(folder / 'series_scores.csv')
    if series is not None:
        x = _experiment(run, 'xfntr', 'time_series')
        cols = CURVE_COLUMNS if x == 'xfntr' else REAL_COLUMNS
        out += _rows(run, x, lambda rec: L.curve(run, rec['series'], x), series, cols, 'series')
    zero = _read(folder / 'zero.csv')
    if zero is not None:
        x = _experiment(run, 'detection_limit', 'single_spectrum')
        out += _rows(run, x, by_condition, zero, ZERO_COLUMNS, 'condition')
    return out


def table(reg):
    """The long table of every run's committed scores, sorted by run (registry order), condition, method and
    score (in the order of SCORES)."""
    order = {r.id: i for i, r in enumerate(reg.runs)}
    score_order = {s: i for i, s in enumerate(SCORES)}
    out = []
    for run in reg.runs:
        if not (ROOT / run.folder).is_dir():
            continue        # a private run whose files are not here
        out += _run_rows(run)
    out.sort(key=lambda r: (order[r['run']], r['experiment'], r['condition'], r['method'],
                            score_order[r['score']]))
    return out
