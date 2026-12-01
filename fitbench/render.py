"""Write the fitbench catalog page, the gaps list and the results table from the registry.

    python -m fitbench.render [--out DIR]

DIR defaults to docs/studies/fitbench in the repository. The output is deterministic: no dates or times, stable
orders, LF line endings, UTF-8."""
import argparse
import csv
import io
from collections import Counter
from pathlib import Path

from fitbench import ROOT, matrix, results
from fitbench.registry import SCORES, default_registry

DEFAULT_OUT = 'docs/studies/fitbench'
GAP_ROWS_SHOWN = 40

SCORE_LABELS = {
    'bias': 'bias',
    'self_bias': "bias against the series' own sum (no absolute truth)",
    'precision': 'precision',
    'pull_sd': 'pull SD (are the error bars honest?)',
    'coverage': 'coverage of the stated interval',
    'worst_point': 'worst point',
    'shape_chi2': 'chi-squared of the shape',
    'false_signal': 'false signal on blanks',
    'detection_power': 'detection power',
    'failure_rate': 'failure rate',
    'time': 'time',
    'rate_bias': "bias of the rate (the line's decay over the series)",
    'rate_precision': 'precision of the rate (its SD over series)',
    'rate_pull_sd': 'pull SD of the rate (is its error bar honest?)',
    'false_alarm': 'false alarms at the stated 5 %',
    'calibration': 'calibration of the stated p-values (Kolmogorov-Smirnov distance from uniform)',
    'edge_step_bias': 'bias of the edge step',
    'chi_rms': 'RMS of k² χ(k) against the truth',
    'chi_noise': 'noise in k² χ(k)',
}
SOURCE_STATUS = {'in_repo': 'in the repository', 'contributions': 'contributions wanted'}
ENGINE_STATUS = {'in_repo': 'in the repository', 'planned': 'planned'}
ENGINE_SHORT = {'reader': 'reader', 'xeray': 'XeRay', 'pymca': 'PyMca', 'pyxrf': 'PyXRF', 'larch': 'Larch',
                'sherpa': 'Sherpa', 'gamma': 'gamma tool', 'bayes': 'Bayesian fit', 'template': 'template fit',
                'recommender': 'hybrid recommender', 'ml_recommender': 'learned recommender'}
PARAM_LABELS = {
    'half_width_fwhm': 'box half width (FWHM)',
    'blank_exposure': "blank exposure (multiples of the data's)",
    'polynomial_order': 'polynomial order',
    'snip_channels': 'SNIP width (channels)',
    'continuum': "PyMca's continuum",
    'background_width': 'SNIP width (background_width)',
    'compton_peaks': 'Compton peaks',
}
REASON_MEANING = {
    'no data yet': 'the data source is still waiting for contributions',
    'engine planned': 'the engine is planned, not in the repository yet',
    'not run': 'the data and the engine are here, but no study has run the engine on this source and type',
    'never tested': 'the engine can do this option, but none of its scored methods uses it',
}


def _cell(text):
    """Text safe inside a Markdown table cell."""
    return str(text).replace('|', '\\|').replace('\n', ' ')


def _table(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '|'.join('---' for _ in header) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(_cell(c) for c in r) + ' |')
    return out


def _cap(text):
    return text[:1].upper() + text[1:]


def _num(v):
    return '%g' % v if isinstance(v, float) else str(v)


def _short_experiment(x):
    """The experiment type's label without its explanation in brackets."""
    return x.label.split(' (')[0].split(' / ')[0]


def _join(words, last='and'):
    words = list(words)
    if len(words) <= 1:
        return ''.join(words)
    return ', '.join(words[:-1]) + ' ' + last + ' ' + words[-1]


class _Names:
    def __init__(self, reg):
        self.reg = reg
        self.choice = {c.id: c for c in reg.choices}
        self.option = {(c.id, o.id): o for c in reg.choices for o in c.options}

    def option_label(self, cid, oid):
        if oid is None:
            return 'does not apply'
        return self.option[(cid, oid)].label

    def setting(self, cid, oid):
        return '%s: %s' % (self.choice[cid].label, self.option_label(cid, oid))

    def source(self, sid):
        return self.reg.by_id('sources', sid).label if sid else ''

    def experiment(self, xid):
        return _short_experiment(self.reg.by_id('experiments', xid)) if xid else ''

    def engine(self, gid):
        return ENGINE_SHORT.get(gid, gid) if gid else 'any engine'


def _sources(reg):
    out = ['## Data sources', '',
           'Where a test\'s spectra come from, and what the truth is for each.', '']
    out += _table(('Data source', 'Truth', 'Today', 'Status'),
                  [('%s (`%s`)' % (s.label, s.id), s.truth, s.today, SOURCE_STATUS.get(s.status, s.status))
                   for s in reg.sources])
    return out + ['']


def _conditions(reg):
    out = ['## Conditions', '', 'The axes crossed for each data source, each with its levels.', '']
    for a in reg.axes:
        out += ['### %s' % _cap(a.label), '']
        if a.note:
            out += [a.note, '']
        # a level's label may begin with its own id ('low: under ...'): don't say it twice
        out += ['- `%s`: %s' % (lv.id, lv.label[len(lv.id) + 2:] if lv.label.startswith(lv.id + ': ')
                                else lv.label) for lv in a.levels]
        out += ['']
    return out


def _experiments(reg, names):
    out = ['## Experiment types', '',
           'What each kind of measurement needs from a fit and what winning means for it. A method using an '
           'option outside the appropriate ones still runs, but is marked "not recommended for this type".', '']
    for x in reg.experiments:
        out += ['### %s (`%s`)' % (_cap(x.label), x.id), '']
        out += ['- **What matters:** %s' % x.matters,
                '- **Win condition:** %s' % x.win_condition,
                '- **Structure:** %s' % x.structure]
        if x.appropriate:
            parts = ['%s: %s' % (names.choice[c].label.lower(),
                                 _join((names.option_label(c, o) for o in opts), 'or'))
                     for c, opts in x.appropriate.items()]
            out.append('- **Appropriate choices:** ' + '; '.join(parts) + '.')
        else:
            out.append('- **Appropriate choices:** no restriction.')
        out.append('- **Scores:** %s.' % _join(SCORE_LABELS.get(s, s) for s in x.scores))
        if x.note:
            out.append('- **Note:** %s' % x.note)
        out += ['']
    return out


def _choices(reg):
    out = ['## Choices and options', '',
           'The assumptions and constraints a method makes. A method is an engine plus one option for every '
           'choice ("does not apply" where it has none).', '']
    for c in reg.choices:
        out += ['### %s (`%s`)' % (c.label, c.id), '']
        if c.note:
            out += [c.note, '']
        out += _table(('Option', 'Meaning', 'Note'), [('`%s`' % o.id, o.label, o.note) for o in c.options])
        out += ['']
    return out


def _engines(reg, names):
    out = ['## Engines', '', 'The fitting engines: those in the repository, and those planned.', '']
    out += _table(('Engine', 'Status', 'Package', 'Methods'),
                  [('%s (`%s`)' % (g.label, g.id), ENGINE_STATUS.get(g.status, g.status),
                    '`%s`' % g.package if g.package else 'not chosen',
                    sum(1 for m in reg.methods if m.engine == g.id)) for g in reg.engines])
    out += ['']
    every = {c.id: tuple(o.id for o in c.options) for c in reg.choices}
    for g in reg.engines:
        out += ['### %s (`%s`)' % (g.label, g.id), '']
        if g.note:
            out += [g.note, '']
        supports = {c: tuple(o) for c, o in g.supports.items()}
        if not supports:
            out += ['What it supports is not declared yet.', '']
        elif supports == every:
            out += ['It supports every option of every choice.', '']
        else:
            rows = [(names.choice[c.id].label, _join((names.option_label(c.id, o) for o in supports[c.id]), 'or'))
                    for c in reg.choices if c.id in supports]
            out += _table(('Choice', 'Options it supports'), rows)
            out += ['']
    return out


def _common(reg, methods):
    """For each choice, the option most of these methods use (ties: the choice's first listed option)."""
    common = {}
    for c in reg.choices:
        order = [None] + [o.id for o in c.options]
        n = Counter(m.choices.get(c.id) for m in methods)
        common[c.id] = max(order, key=lambda o: (n[o], -order.index(o)))
    return common


def _methods(reg, names):
    out = ['## Methods', '',
           'Every method the XRF runs used, grouped by engine. A method\'s id is the exact string the run files '
           'use. For each engine the most common setting is listed first; each method then shows only the '
           'choices where it differs from that setting, and its parameters.', '']
    for g in reg.engines:
        ms = [m for m in reg.methods if m.engine == g.id]
        if not ms:
            continue
        common = _common(reg, ms)
        out += ['### %s (%d methods)' % (_cap(ENGINE_SHORT.get(g.id, g.id)), len(ms)), '',
                'Most common setting: ' + '; '.join(names.setting(c.id, common[c.id])
                                                     for c in reg.choices) + '.', '']
        rows = []
        for m in ms:
            diff = [names.setting(c.id, m.choices.get(c.id)) for c in reg.choices
                    if m.choices.get(c.id) != common[c.id]]
            params = ', '.join('%s %s' % (PARAM_LABELS.get(k, k.replace('_', ' ')), _num(v))
                               for k, v in sorted(m.params.items()))
            rows.append(('`%s`' % m.id, m.label, '; '.join(diff) or 'as the common setting', params or 'none'))
        out += _table(('Id', 'Method', 'Differs from the common setting', 'Parameters'), rows)
        out += ['']
    return out


def _studies(reg, names):
    out = ['## Studies', '', 'The studies already run. Paths are relative to the repository root.', '']
    rows = []
    for st in reg.studies:
        rows.append((_cap(st.label), _join(names.source(s) for s in st.sources),
                     _join(names.experiment(x) for x in st.experiments), len(st.methods),
                     ', '.join('`%s`' % r for r in st.results) or 'none committed'))
    out += _table(('Study', 'Data sources', 'Experiment types', 'Methods', 'Results'), rows)
    out += ['']
    for st in reg.studies:
        out += ['### %s (`%s`)' % (_cap(st.label), st.id), '']
        if st.note:
            out += [st.note, '']
        out += ['- **Tools:** %s' % (', '.join('`%s`' % t for t in st.tools) or 'none'),
                '- **Pages:** %s' % (', '.join('`%s`' % d for d in st.docs) or 'none'),
                '- **Conditions varied:** %s' % (_join(_cap(reg.by_id('axes', a).label) for a in st.conditions)
                                                 or 'none'),
                '- **Scores:** %s' % (_join(SCORE_LABELS.get(s, s) for s in st.scores) or 'none (figures only)'),
                '']
    return out


def _runs(reg, names):
    out = ['## Runs', '',
           'One run per committed results folder: the tool and arguments that made it, the seed of its draws, '
           'and the data sources, experiment types and methods it covers. The command leaves out the number of '
           'workers; a run made by a stage of `xrf_tune.py` writes into a sub-folder of its `--out`, named in its '
           'note. Studies with no committed score files (figures or verdict tables only) have no runs, and the '
           'coverage counts their whole entry.', '']
    rows = []
    for r in reg.runs:
        by_source = {}
        for s, x in r.pairs():
            by_source.setdefault(s, []).append(names.experiment(x))
        pairs = '; '.join('%s: %s' % (names.source(s), ', '.join(xs)) for s, xs in by_source.items())
        rows.append(('`%s`' % r.id, '`%s`' % r.study, '`%s`' % r.folder, pairs, len(r.methods), r.seed,
                     'yes' if r.private else 'no'))
    out += _table(('Run', 'Study', 'Folder', 'Covers', 'Methods', 'Seed', 'Needs private files'), rows)
    out += ['']
    for r in reg.runs:
        out += ['### `%s`' % r.id, '']
        if r.note:
            out += [r.note, '']
        out += ['    python %s %s' % (r.tool, ' '.join(r.args)), '']
    return out


def _coverage(reg, names):
    engine_of = {m.id: m.engine for m in reg.methods}
    done = {}
    for s, x, m in matrix.covered(reg):
        if m in engine_of:
            done.setdefault((s, x), set()).add(engine_of[m])
    order = [g.id for g in reg.engines]
    out = ['## Coverage', '',
           'Rows are data sources, columns experiment types; each cell lists the engines some run has scored '
           'on that source and type (or, for a study without runs, that the study has shown there). An empty '
           'cell (none) has no study yet.', '']
    rows = []
    for s in reg.sources:
        row = [s.label]
        for x in reg.experiments:
            gs = [names.engine(g) for g in order if g in done.get((s.id, x.id), ())]
            row.append(', '.join(gs) or 'none')
        rows.append(row)
    out += _table(['Data source'] + [_short_experiment(x) for x in reg.experiments], rows)
    return out + ['']


def _gaps(reg, names, rows):
    by_reason = Counter(r['reason'] for r in rows)
    out = ['## Gaps', '',
           'A cell gap is a data source and experiment type on which no method of an engine has been run. An '
           'option gap is an option an engine in the repository supports that none of its scored methods uses. '
           'A data source still waiting for contributions gives one row per experiment type, for any engine.', '']
    out += _table(('Reason', 'Rows', 'Meaning'),
                  [(r, by_reason[r], REASON_MEANING.get(r, '')) for r in matrix.REASONS if by_reason[r]]
                  + [('**all**', len(rows), '')])
    shown = rows[:GAP_ROWS_SHOWN]
    out += ['', 'The first %d rows, in the order of `gaps.csv`:' % len(shown), '']
    out += _table(('Kind', 'Data source', 'Experiment type', 'Engine', 'Choice', 'Option', 'Reason'),
                  [(r['kind'], names.source(r['source']), names.experiment(r['experiment']),
                    names.engine(r['engine']) if r['kind'] == 'cell' or r['engine'] else '',
                    names.choice[r['choice']].label if r['choice'] else '',
                    names.option_label(r['choice'], r['option']) if r['option'] else '',
                    r['reason']) for r in shown])
    out += ['', 'All %d rows, with the registry\'s ids, are in `gaps.csv` beside this page.' % len(rows), '']
    return out


def _results(reg, rows):
    by = Counter((r['study'], r['score']) for r in rows)
    scores = [s for s in SCORES if any(k[1] == s for k in by)]
    studies = [st.id for st in reg.studies if any(k[0] == st.id for k in by)]
    unknown = Counter(a for r in rows for a in results.AXIS_IDS if r[a] == 'unknown')
    out = ['## Results table', '',
           '`results.csv` (made beside this page by `python -m fitbench.render`, about 24 MB, so not committed: '
           'git ignores it) holds every committed score of every run: one row per run, condition, '
           'method and score, with the data source, the experiment type and the condition\'s level on each '
           'condition axis. A level the condition\'s row cannot tell is `unknown`, never guessed. A run whose '
           'files are not in the repository is left out. Rows by study and score (%d in all):' % len(rows), '']
    out += _table(['Study'] + [SCORE_LABELS.get(s, s) for s in scores],
                  [['`%s`' % st] + [by[(st, s)] or '' for s in scores] for st in studies])
    out += ['', 'Rows with an unknown level, by axis: ' +
            '; '.join('%s %d' % (reg.by_id('axes', a).label.lower(), unknown[a]) for a in results.AXIS_IDS) + '.',
            '']
    return out


def catalog(reg, gap_rows, result_rows=None):
    names = _Names(reg)
    lines = ['# The fitbench catalog', '',
             'This page is generated by `python -m fitbench.render` from the registry in `fitbench/`, and is not '
             'edited by hand: change the registry and run it again. It lists the data sources, conditions, '
             'experiment types, choices, engines, methods, studies and runs of the XRF fitting bench, shows which data '
             'sources and experiment types each engine has been tested on, and counts the gaps in the full test '
             'matrix (%d data sources, %d experiment types, %d engines, %d methods, %d studies, %d runs, %d gaps).'
             % (len(reg.sources), len(reg.experiments), len(reg.engines), len(reg.methods), len(reg.studies),
                len(reg.runs), len(gap_rows)), '']
    for part in (_sources(reg), _conditions(reg), _experiments(reg, names), _choices(reg),
                 _engines(reg, names), _methods(reg, names), _studies(reg, names), _runs(reg, names), _coverage(reg, names),
                 _gaps(reg, names, gap_rows)):
        lines += part
    if result_rows is not None:
        lines += _results(reg, result_rows)
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines) + '\n'


def gaps_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=matrix.GAP_KEYS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def results_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=results.KEYS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m fitbench.render', description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=None,
                    help='the folder to write catalog.md, gaps.csv and results.csv into (default %s)' % DEFAULT_OUT)
    args = ap.parse_args(argv)
    out = Path(args.out) if args.out else ROOT / DEFAULT_OUT
    reg = default_registry()
    problems = reg.validate()
    if problems:
        raise SystemExit('the registry has problems:\n' + '\n'.join(problems))
    rows = matrix.gaps(reg)
    table = results.table(reg)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in (('catalog.md', catalog(reg, rows, table)), ('gaps.csv', gaps_csv(rows)),
                       ('results.csv', results_csv(table))):
        with open(out / name, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
