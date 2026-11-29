# Fitbench phase 1: the catalog. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task by task. The owner asked for
> superpowers:dispatching-parallel-agents: tasks 2, 3 and 4 run in parallel after task 1. Steps use checkbox
> (`- [ ]`) syntax for tracking.

**Goal:** write the existing XRF tests, data sources, conditions, experiment types, fitting engines, assumption
choices and methods as declarative registry entries in a new `fitbench/` package; generate a catalog page and
the list of gaps in the full test matrix.

**Architecture:**
- A small core module defines frozen dataclasses and a `Registry` that validates every cross-reference.
- Separate data-only modules hold the entries.
- `fitbench.matrix` crosses sources × experiment types × engines (and each engine's options) against the studies
  that cover them.
- `fitbench.render` writes a generated Markdown catalog and a gaps CSV.
- Nothing here runs a fit: phase 2 builds the runner.

**Tech stack:** Python 3 standard library (dataclasses), pytest. No new dependency.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md` (read sections 2, 4, 5, 6 and 9 before
starting).

## Global constraints

- **Plain language in every label and note:** no codes like S4, C66 or F110; say "real blank with a synthetic
  line", "the blanks study", "the default since 2026-11-26". "Excitation scatter" means the incident beam
  scattered by the sample (elastic and Compton); never write bare "scatter" in a label.
- **Run-file ids stay as they are.** A method's `id` is the exact string the run files use (`p1p3`, `xeray`,
  `pymca:tails=0/bg=s15/series=1`). Its `label` is plain words.
- **No private data:** no element, peak position, file name, scan number or date from private sets in any entry.
  Studies of private data are described by their public summary only.
- **No new dependencies;** standard library only in `fitbench/`.
- **Line endings:** LF. Encoding: UTF-8.
- **Tests:** `tests/test_fitbench.py`. Run from the repository root with
  `python -m pytest tests/test_fitbench.py -q -n0`. Here `python` is the reader's development environment
  (`requirements-dev.txt`). Never write a local path or account name into a committed file.
- **House rules** (AGENTS.md):
  - one feature per commit, with its test;
  - run `git status` before each commit; nothing from `sample_data/` is staged;
  - never push to `main`; commits go on the branch named in task 0.
- **Review process** (owner): after each task, one review and one round of fixes. A second review's findings go
  to `docs/superpowers/backlog/fitbench.md` and are not fixed in this phase.

---

### Task 0: Branch (done by the controller, not a subagent)

- [ ] Create worktree `../wt-fitbench-catalog` on branch `claude/local-data-fitbench-catalog` from
  `claude/local-data-fitbench-scope` (which holds the spec and this plan).
- [ ] Set the git identity: `Dave-J-W`, `248028152+Dave-J-W@users.noreply.github.com`.

---

### Task 1: The registry core

**Files:**
- Create: `fitbench/__init__.py`
- Create: `fitbench/registry.py`
- Test: `tests/test_fitbench.py`

**Interfaces:**
- Produces (every later task uses these names exactly):
  - `fitbench.registry.Option(id: str, label: str, note: str = '')`
  - `fitbench.registry.Choice(id: str, label: str, options: tuple[Option, ...], note: str = '')`
  - `fitbench.registry.DataSource(id: str, label: str, truth: str, today: str, status: str)`, with
    `status in ('in_repo', 'contributions')`
  - `fitbench.registry.Level(id: str, label: str)`
  - `fitbench.registry.ConditionAxis(id: str, label: str, levels: tuple[Level, ...], note: str = '')`
  - `fitbench.registry.ExperimentType(id: str, label: str, matters: str, win_condition: str, structure: str,
    appropriate: dict[str, tuple[str, ...]], scores: tuple[str, ...])`. `appropriate` maps a choice id to the
    option ids appropriate for this type; a choice not in the dict is unrestricted.
  - `fitbench.registry.Engine(id: str, label: str, status: str, package: str, supports: dict[str,
    tuple[str, ...]], note: str = '')`, with `status in ('in_repo', 'planned')`. `supports` maps a choice id to
    the option ids this engine can do.
  - `fitbench.registry.Method(id: str, engine: str, label: str, choices: dict[str, str | None],
    params: dict = {}, note: str = '')`. `choices` has every choice id; `None` means "does not apply".
  - `fitbench.registry.Study(id: str, label: str, tools: tuple[str, ...], results: tuple[str, ...],
    docs: tuple[str, ...], sources: tuple[str, ...], experiments: tuple[str, ...], conditions: tuple[str, ...],
    methods: tuple[str, ...], scores: tuple[str, ...], note: str = '')`
  - `fitbench.registry.SCORES`: the tuple of score ids `('bias', 'precision', 'pull_sd', 'coverage',
    'worst_point', 'shape_chi2', 'false_signal', 'detection_power', 'failure_rate', 'time')`
  - `fitbench.registry.Registry(sources, axes, experiments, choices, engines, methods, studies)`: each a tuple of
    the dataclasses above, plus:
    - `.validate() -> list[str]`, one plain message per problem; empty means valid;
    - `.by_id(kind: str, id: str)`, where kind is one of 'sources', 'axes', 'experiments', 'choices',
      'engines', 'methods', 'studies'.
  - `fitbench.registry.default_registry() -> Registry`, which imports `fitbench.sources.SOURCES`,
    `fitbench.conditions.AXES`, `fitbench.experiments.EXPERIMENTS`, `fitbench.choices.CHOICES`,
    `fitbench.engines.ENGINES`, `fitbench.methods.METHODS` and `fitbench.studies.STUDIES`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitbench.py
"""The fitbench catalog (docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md, phase 1)."""
import pytest

from fitbench import registry as R


def _tiny(**over):
    ch = (R.Choice('width', 'width', (R.Option('free', 'free'), R.Option('fixed_resolution', 'fixed'))),)
    parts = dict(
        sources=(R.DataSource('synthetic', 'synthetic end to end', 'exact', 'the shootout', 'in_repo'),),
        axes=(R.ConditionAxis('signal', 'signal', (R.Level('low', 'low'),)),),
        experiments=(R.ExperimentType('xfntr', 'XFNTR curve', 'shape', 'worst point', 'a Qz curve',
                                      {'width': ('free',)}, ('worst_point',)),),
        choices=ch,
        engines=(R.Engine('reader', 'the reader', 'in_repo', 'lss_core', {'width': ('free', 'fixed_resolution')}),),
        methods=(R.Method('p1', 'reader', 'Poisson fit', {'width': 'free'}),),
        studies=(R.Study('shootout', 'the shootout', ('tests/tools/xrf_shootout.py',), (), (), ('synthetic',),
                         ('xfntr',), ('signal',), ('p1',), ('bias',)),),
    )
    parts.update(over)
    return R.Registry(**parts)


def test_a_consistent_registry_validates():
    assert _tiny().validate() == []


def test_duplicate_ids_are_reported():
    reg = _tiny(methods=(R.Method('p1', 'reader', 'a', {'width': 'free'}),
                         R.Method('p1', 'reader', 'b', {'width': 'free'})))
    assert any('duplicate' in p and 'p1' in p for p in reg.validate())


def test_unknown_references_are_reported():
    reg = _tiny(methods=(R.Method('p1', 'nosuch', 'a', {'width': 'free'}),))
    assert any('nosuch' in p for p in reg.validate())
    reg = _tiny(studies=(R.Study('s', 's', (), (), (), ('nosource',), ('xfntr',), (), ('p1',), ('bias',)),))
    assert any('nosource' in p for p in reg.validate())


def test_a_method_must_set_every_choice_and_stay_inside_its_engine():
    reg = _tiny(methods=(R.Method('p1', 'reader', 'a', {}),))
    assert any('width' in p for p in reg.validate())
    eng = (R.Engine('reader', 'r', 'in_repo', 'lss_core', {'width': ('free',)}),)
    reg = _tiny(engines=eng, methods=(R.Method('p1', 'reader', 'a', {'width': 'fixed_resolution'}),))
    assert any('fixed_resolution' in p for p in reg.validate())


def test_none_means_the_choice_does_not_apply():
    reg = _tiny(methods=(R.Method('p1', 'reader', 'a', {'width': None}),))
    assert reg.validate() == []


def test_unknown_scores_and_statuses_are_reported():
    reg = _tiny(sources=(R.DataSource('synthetic', 's', 'exact', 'x', 'someday'),))
    assert any('someday' in p for p in reg.validate())
    reg = _tiny(studies=(R.Study('s', 's', (), (), (), ('synthetic',), ('xfntr',), (), ('p1',), ('speed',)),))
    assert any('speed' in p for p in reg.validate())


def test_by_id_finds_an_entry():
    assert _tiny().by_id('methods', 'p1').engine == 'reader'
    with pytest.raises(KeyError):
        _tiny().by_id('methods', 'nope')
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `python -m pytest tests/test_fitbench.py -q -n0`
Expected: errors, "No module named 'fitbench'".

- [ ] **Step 3: Write the core**

```python
# fitbench/__init__.py
"""Fitbench: a catalog and (later) a runner for fluorescence-line fitting methods across data sources, conditions
and experiment types. Scope: docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md."""
```

```python
# fitbench/registry.py
"""The registry's entry types and its cross-reference check. Entries are plain data: the modules sources,
conditions, experiments, choices, engines, methods and studies each hold one tuple of them."""
from dataclasses import dataclass, field

SCORES = ('bias', 'precision', 'pull_sd', 'coverage', 'worst_point', 'shape_chi2', 'false_signal',
          'detection_power', 'failure_rate', 'time')
SOURCE_STATUS = ('in_repo', 'contributions')
ENGINE_STATUS = ('in_repo', 'planned')
KINDS = ('sources', 'axes', 'experiments', 'choices', 'engines', 'methods', 'studies')


@dataclass(frozen=True)
class Option:
    id: str
    label: str
    note: str = ''


@dataclass(frozen=True)
class Choice:
    id: str
    label: str
    options: tuple
    note: str = ''


@dataclass(frozen=True)
class DataSource:
    id: str
    label: str
    truth: str
    today: str
    status: str


@dataclass(frozen=True)
class Level:
    id: str
    label: str


@dataclass(frozen=True)
class ConditionAxis:
    id: str
    label: str
    levels: tuple
    note: str = ''


@dataclass(frozen=True)
class ExperimentType:
    id: str
    label: str
    matters: str
    win_condition: str
    structure: str
    appropriate: dict
    scores: tuple


@dataclass(frozen=True)
class Engine:
    id: str
    label: str
    status: str
    package: str
    supports: dict
    note: str = ''


@dataclass(frozen=True)
class Method:
    id: str
    engine: str
    label: str
    choices: dict
    params: dict = field(default_factory=dict)
    note: str = ''


@dataclass(frozen=True)
class Study:
    id: str
    label: str
    tools: tuple
    results: tuple
    docs: tuple
    sources: tuple
    experiments: tuple
    conditions: tuple
    methods: tuple
    scores: tuple
    note: str = ''


class Registry:
    def __init__(self, sources, axes, experiments, choices, engines, methods, studies):
        self.sources, self.axes, self.experiments = tuple(sources), tuple(axes), tuple(experiments)
        self.choices, self.engines, self.methods, self.studies = (tuple(choices), tuple(engines), tuple(methods),
                                                                  tuple(studies))

    def by_id(self, kind, id_):
        for e in getattr(self, kind):
            if e.id == id_:
                return e
        raise KeyError('%s: no %r' % (kind, id_))

    def validate(self):
        p = []
        ids = {}
        for kind in KINDS:
            seen = set()
            for e in getattr(self, kind):
                if e.id in seen:
                    p.append('%s: duplicate id %r' % (kind, e.id))
                seen.add(e.id)
            ids[kind] = seen
        options = {c.id: {o.id for o in c.options} for c in self.choices}

        def check_options(where, mapping, allow_none=False):
            for cid, opts in mapping.items():
                if cid not in options:
                    p.append('%s: unknown choice %r' % (where, cid))
                    continue
                for o in (opts if isinstance(opts, tuple) else (opts,)):
                    if o is None and allow_none:
                        continue
                    if o not in options[cid]:
                        p.append('%s: choice %r has no option %r' % (where, cid, o))

        for s in self.sources:
            if s.status not in SOURCE_STATUS:
                p.append('source %r: status %r is not one of %s' % (s.id, s.status, SOURCE_STATUS))
        for x in self.experiments:
            check_options('experiment %r' % x.id, x.appropriate)
            for sc in x.scores:
                if sc not in SCORES:
                    p.append('experiment %r: unknown score %r' % (x.id, sc))
        for g in self.engines:
            if g.status not in ENGINE_STATUS:
                p.append('engine %r: status %r is not one of %s' % (g.id, g.status, ENGINE_STATUS))
            check_options('engine %r' % g.id, g.supports)
        for m in self.methods:
            if m.engine not in ids['engines']:
                p.append('method %r: unknown engine %r' % (m.id, m.engine))
                continue
            missing = set(options) - set(m.choices)
            for cid in sorted(missing):
                p.append('method %r: choice %r is not set (use None if it does not apply)' % (m.id, cid))
            check_options('method %r' % m.id, m.choices, allow_none=True)
            eng = self.by_id('engines', m.engine)
            for cid, o in m.choices.items():
                if o is not None and cid in options and o in options[cid] and o not in eng.supports.get(cid, ()):
                    p.append('method %r: engine %r does not support %s=%s' % (m.id, m.engine, cid, o))
        for st in self.studies:
            for kind, refs in (('sources', st.sources), ('experiments', st.experiments), ('axes', st.conditions),
                               ('methods', st.methods)):
                for r in refs:
                    if r not in ids[kind]:
                        p.append('study %r: unknown %s entry %r' % (st.id, kind, r))
            for sc in st.scores:
                if sc not in SCORES:
                    p.append('study %r: unknown score %r' % (st.id, sc))
        return p


def default_registry():
    from fitbench import sources, conditions, experiments, choices, engines, methods, studies
    return Registry(sources.SOURCES, conditions.AXES, experiments.EXPERIMENTS, choices.CHOICES, engines.ENGINES,
                    methods.METHODS, studies.STUDIES)
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `python -m pytest tests/test_fitbench.py -q -n0`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add fitbench/__init__.py fitbench/registry.py tests/test_fitbench.py
git commit -m "fitbench: the registry core and its cross-reference check (phase 1)"
```

---

### Task 2: Data sources, conditions, experiment types and choices (parallel with tasks 3 and 4)

**Files:**
- Create: `fitbench/sources.py` (`SOURCES`), `fitbench/conditions.py` (`AXES`), `fitbench/experiments.py`
  (`EXPERIMENTS`), `fitbench/choices.py` (`CHOICES`)
- Test: `tests/test_fitbench_entries_a.py`

**Interfaces:**
- Consumes: the dataclasses of task 1.
- Produces these ids exactly (tasks 3 and 4 use them):
  - **Sources:** `synthetic`, `blank_synthetic_line`, `blank_real_line_shape`, `real_series_self`,
    `reference_standard`, `modelled_scatter`. Take the label, truth and today wording from the spec's table in
    section 4a. `reference_standard` has status `contributions`; the others `in_repo`.
  - **Condition axes** (spec 4b), with their level ids:
    - `signal`: `low` (under about 100 line counts), `mid`, `high` (over about 3000);
    - `scatter_proximity`: `far`, `near` (within a few FWHM of the elastic or Compton peak, or on a steep rise
      of the excitation scatter), `under` (the line sits on the excitation scatter's peak or edge);
    - `family_lines`: `single`, `family_in_window`, `family_beside_window`;
    - `neighbours`: `none`, `nearby_weak`, `nearby_strong`, `overlapping`;
    - `detector`: `gaussian`, `tailed`, `wider_than_resolution`;
    - `calibration`: `exact`, `offset_error`, `gain_error`;
    - `series`: `single`, `stable`, `changing`.
  - **Experiment types** (spec section 5): `xfntr`, `time_series`, `single_spectrum`, `detection_limit`,
    `exafs`. Each has label, matters, win_condition and structure from the spec table, and scores from SCORES:
    - `xfntr`: worst_point, shape_chi2, pull_sd;
    - `time_series`: bias, precision, pull_sd;
    - `single_spectrum`: bias, coverage, pull_sd;
    - `detection_limit`: false_signal, detection_power, failure_rate;
    - `exafs`: worst_point, shape_chi2, precision.

    `appropriate`:
    - `xfntr` and `exafs`: `{'series': ('each', 'from_sum'), 'background': ('polynomial', 'snip', 'template', 'none')}`.
      No background fixed from the sum: `from_sum` here fixes the line's width and centre only, as the note says.
    - `time_series`: `{}` (unrestricted).
    - `single_spectrum`: `{'series': ('each',)}`.
    - `detection_limit`: `{'refusal': ('never', 'refuse')}`, with a note that refusals are scored as
      non-detections.
  - **Choices** (spec 6b), with their option ids:
    - `window`: `box`, `lines_1kev`, `full`;
    - `background`: `polynomial`, `snip`, `template`, `none`, `free_continuum`;
    - `lines`: `main`, `family`, `all_elements`;
    - `shape`: `gaussian`, `tails`, `measured`;
    - `width`: `free`, `fixed_resolution`;
    - `calibration`: `free_centre`, `fixed`, `refined`;
    - `escape`: `ignore`, `strip`, `model`;
    - `statistics`: `unweighted`, `data_weights`, `poisson`, `model_weights`, `wstat` (`model_weights` added
      in the first review: least squares weighted by a first fit's model is not a Poisson likelihood);
    - `series`: `each`, `from_sum`, `joint`;
    - `error`: `fit`, `sqrt_counts`, `profile`, `posterior`, `bootstrap`, `none`;
    - `refusal`: `never`, `refuse`.

    Every option has a plain one-line `label` and, where useful, a `note` (for example `snip`: "a SNIP strip of a
    stated width, subtracted, not fitted").

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitbench_entries_a.py
from fitbench import sources, conditions, experiments, choices
from fitbench import registry as R

SOURCE_IDS = ('synthetic', 'blank_synthetic_line', 'blank_real_line_shape', 'real_series_self',
              'reference_standard', 'modelled_scatter')
AXIS_IDS = ('signal', 'scatter_proximity', 'family_lines', 'neighbours', 'detector', 'calibration', 'series')
TYPE_IDS = ('xfntr', 'time_series', 'single_spectrum', 'detection_limit', 'exafs')
CHOICE_OPTIONS = {
    'window': ('box', 'lines_1kev', 'full'),
    'background': ('polynomial', 'snip', 'template', 'none', 'free_continuum'),
    'lines': ('main', 'family', 'all_elements'),
    'shape': ('gaussian', 'tails', 'measured'),
    'width': ('free', 'fixed_resolution'),
    'calibration': ('free_centre', 'fixed', 'refined'),
    'escape': ('ignore', 'strip', 'model'),
    'statistics': ('unweighted', 'data_weights', 'poisson', 'wstat'),
    'series': ('each', 'from_sum', 'joint'),
    'error': ('fit', 'sqrt_counts', 'profile', 'posterior', 'bootstrap', 'none'),
    'refusal': ('never', 'refuse'),
}


def test_the_ids_are_the_agreed_ones():
    assert tuple(s.id for s in sources.SOURCES) == SOURCE_IDS
    assert tuple(a.id for a in conditions.AXES) == AXIS_IDS
    assert tuple(x.id for x in experiments.EXPERIMENTS) == TYPE_IDS
    assert {c.id: tuple(o.id for o in c.options) for c in choices.CHOICES} == CHOICE_OPTIONS


def test_entries_have_plain_labels():
    import re
    for entry in sources.SOURCES + conditions.AXES + experiments.EXPERIMENTS + choices.CHOICES:
        assert entry.label and not re.search(r'\b[SCF]\d{1,3}\b', entry.label), entry.id
        low = entry.label.lower()
        assert 'scatter' not in low or 'excitation scatter' in low, entry.id


def test_experiment_types_use_known_scores_and_choices():
    reg = R.Registry(sources.SOURCES, conditions.AXES, experiments.EXPERIMENTS, choices.CHOICES, (), (), ())
    assert reg.validate() == []
    for x in experiments.EXPERIMENTS:
        assert x.win_condition and x.structure and x.scores
```

- [ ] **Step 2: Run them, see them fail** (`ModuleNotFoundError: fitbench.sources`).
- [ ] **Step 3: Write the four modules** with the ids above and the spec's wording, in plain language.
- [ ] **Step 4: Run** `pytest tests/test_fitbench_entries_a.py tests/test_fitbench.py -q -n0`. Expected: all pass.
- [ ] **Step 5: Commit** `fitbench: data sources, conditions, experiment types and choices (phase 1)`.

---

### Task 3: Engines and methods (parallel with tasks 2 and 4)

**Files:**
- Create: `fitbench/engines.py` (`ENGINES`), `fitbench/methods.py` (`METHODS`)
- Test: `tests/test_fitbench_entries_b.py`

**Interfaces:**
- Consumes: the dataclasses of task 1, and the choice and option ids listed in task 2 (use them verbatim; task 2
  may not be merged yet).
- Produces:
  - **Engine ids:** `reader`, `xeray`, `pymca`, `pyxrf`, `larch` (status `in_repo`); `sherpa`, `gamma`, `bayes`,
    `template`, `recommender`, `ml_recommender` (status `planned`).
  - **Method ids:** every method id used by the existing runs:
    - in `tests/tools/xrf_shootout.py`: `READER + SINGLE_OPTIONS + OTHERS`;
    - in `tests/tools/xrf_tune.py`: every string in `VARIANTS` (all libraries), `PROBES`, `PROBES2` and
      `SERIES`.

**How each method maps to choices** (read `xrf_shootout.py` and `xrf_tune.py` to confirm; when the code and
this table disagree, follow the code and say so in the method's `note`):

| method family | window | background | lines | shape | width | calibration | escape | statistics | series | error | refusal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `window` (a sum, not a fit) | box | none | main | None | None | None | ignore | None | each | sqrt_counts | never |
| `fit_data` | box | polynomial | main | gaussian | free | free_centre | ignore | data_weights | from_sum | fit | refuse |
| `p1` | box | polynomial | main | gaussian | free | free_centre | ignore | poisson | from_sum | fit | refuse |
| `p1p2` | as p1, width fixed_resolution | | | | | | | | | | |
| `p1p3` | as p1, escape strip | | | | | | | | | | |
| `p1p2p3` | as p1, width fixed_resolution, escape strip | | | | | | | | | | |
| `readereach:m=X` | as X, series each | | | | | | | | | | |
| `xeray` | box | polynomial | main | gaussian | free | free_centre | ignore | unweighted | each | sqrt_counts | never |
| `xeray:win=W/wt=T` | box (params half_width_fwhm=W) | polynomial | main | gaussian | free | free_centre | ignore | unweighted if T=0, poisson if T=1 | each | fit | never |
| `xeray:...series=1` | as above | | | | | | | unweighted | from_sum | fit | never |
| `pymca` | full | snip (params snip_channels=30) | all_elements | gaussian | fixed_resolution | refined | model | data_weights | each | fit | never |
| `pymca_tails` | as pymca, shape tails | | | | | | | | | | |
| `pymca_snip60`, `pymca_snip100` | as pymca, snip_channels 60 / 100 | | | | | | | | | | |
| `pymca_poly` | as pymca, background polynomial (params continuum=4) | | | | | | | | | | |
| `pymca:tails=T/bg=B/...` | `range=narrow` gives lines_1kev, else full | snip (sN) or polynomial (cN); `cont=free` gives free_continuum | all_elements | tails if T=1 | free if `width=free`, else fixed_resolution | refined | model | data_weights; poisson if `series=1` (model weights) | from_sum if `series=1`, else each | fit | never |
| `pyxrf` | full | snip (params background_width=0.5) | all_elements | tails | fixed_resolution | fixed | ignore | data_weights | from_sum | none | never |
| `pyxrf:bgw=W/wt=T/...` | lines_1kev if `range=narrow`, else full | snip (W) | all_elements | tails | fixed_resolution | fixed | ignore | data_weights; poisson if T=model | from_sum | fit | never |
| `larch` | full | none | all_elements | tails | fixed_resolution | fixed | model | data_weights | from_sum | none | never |
| `larch_each` | as larch, series each, error fit | | | | | | | | | | |
| `larch:scatter=S/each=E/...` | lines_1kev if S=narrow, else full | free_continuum if S=narrow or `bg=1`, else none | all_elements | tails | fixed_resolution | fixed | model | data_weights | each if E=1, else from_sum | fit | never |

- **params:** record each variant's numeric settings in `params` (half_width_fwhm, snip_channels,
  background_width, continuum, compton_peaks=2 for `scatter=c2`).
- **label:** plain words, for example "PyMca, SNIP 15 channels, shapes from the series' sum, continuum fixed".
- **Engine `supports`:** the union of the options its in-repo methods use, plus options its library offers that
  no run has used yet:
  - pyxrf: escape `model` (its si_escape parameter);
  - larch: width `free` (vary_noise).
  
  Planned engines declare what they are expected to support, from the spec section 6a:
  - sherpa: statistics `poisson` and `wstat`, background `template`, error `profile`;
  - bayes: error `posterior`;
  - template: background `template`;
  - recommender and ml_recommender: every option, since they delegate.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitbench_entries_b.py
import os
import sys

import pytest

from fitbench import engines, methods

sys.path.insert(0, os.path.join(os.getcwd(), 'tests', 'tools'))


def _run_ids():
    import ast
    ids = set()
    src = open('tests/tools/xrf_shootout.py', encoding='utf-8').read()
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('READER', 'SINGLE_OPTIONS', 'OTHERS'):
            ids |= set(ast.literal_eval(node.value))
    # xrf_tune's lists, evaluated without importing the fitting libraries
    ns = {}
    tune = open('tests/tools/xrf_tune.py', encoding='utf-8').read()
    for name in ('VARIANTS', 'PROBES', 'PROBES2', 'SERIES'):
        start = tune.index('\n%s = ' % name) + 1
        end = tune.index('\n\n', start)
        exec(tune[start:end], ns)
    for v in ns['VARIANTS'].values():
        ids |= set(v)
    for name in ('PROBES', 'PROBES2', 'SERIES'):
        ids |= set(ns[name])
    return ids


def test_engine_ids():
    assert {e.id for e in engines.ENGINES} == {'reader', 'xeray', 'pymca', 'pyxrf', 'larch', 'sherpa', 'gamma',
                                                'bayes', 'template', 'recommender', 'ml_recommender'}


def test_every_run_method_is_registered():
    registered = {m.id for m in methods.METHODS}
    missing = _run_ids() - registered
    assert not missing, sorted(missing)


def test_methods_have_plain_labels_and_known_engines():
    eng = {e.id for e in engines.ENGINES}
    for m in methods.METHODS:
        assert m.engine in eng and m.label and ':' not in m.label, m.id


def test_engines_and_methods_validate_with_the_choices():
    from fitbench import choices, registry as R
    reg = R.Registry((), (), (), choices.CHOICES, engines.ENGINES, methods.METHODS, ())
    assert reg.validate() == []
```

  The last test needs task 2's `fitbench/choices.py`. If it is not on the branch yet, mark this one test
  `@pytest.mark.skipif(not os.path.exists('fitbench/choices.py'), reason='task 2')`. Task 5 removes the skip.

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Write `engines.py` and `methods.py`.** Generate the variant families with small loops (as
  `xrf_tune.VARIANTS` does) and plain helper functions, so the entries stay declarative and readable.
- [ ] **Step 4: Run** `pytest tests/test_fitbench_entries_b.py tests/test_fitbench.py -q -n0`. Expected: all pass
  (or one skip, as above).
- [ ] **Step 5: Commit** `fitbench: engines and methods, every run-file method mapped to its choices (phase 1)`.

---

### Task 4: Studies (parallel with tasks 2 and 3)

**Files:**
- Create: `fitbench/studies.py` (`STUDIES`)
- Test: `tests/test_fitbench_entries_c.py`

**Interfaces:**
- Consumes:
  - the `Study` dataclass;
  - the source, experiment, condition axis and score ids of tasks 1 and 2;
  - the method ids of task 3 (the run-file ids: list in each study exactly the methods its runs scored, read from
    each run's `scores.csv` `method` column where the run is committed).
- Produces: study ids and entries. Each gives the tool(s), committed results folders, docs, and what it covers.

| id | label | tools | results | sources | experiments |
|---|---|---|---|---|---|
| `shootout` | the shootout: synthetic spectra | tests/tools/xrf_shootout.py | docs/studies/xrf_shootout/run | synthetic | single_spectrum, xfntr |
| `shootout_measured` | the shootout on the measured detector | tests/tools/xrf_shootout.py | docs/studies/xrf_shootout/run_measured | synthetic | single_spectrum |
| `shootout_pymca_settings` | PyMca's background settings | tests/tools/xrf_shootout.py | docs/studies/xrf_shootout/run_pymca | synthetic | single_spectrum |
| `larch_kev` | Larch with the beam in keV | tests/tools/xrf_shootout.py | docs/studies/xrf_shootout/run_larch_kev | synthetic | single_spectrum, xfntr |
| `blanks` | real blanks with synthetic lines | tests/tools/xrf_blanks.py | docs/studies/xrf_shootout/run_blanks, run_blanks_options | blank_synthetic_line | single_spectrum, detection_limit |
| `real_series` | real burn series checked against themselves | tests/tools/xrf_real_series.py | docs/studies/xrf_shootout/run_real | real_series_self | time_series |
| `scatter_models` | modelled excitation scatter against the real blanks | tests/tools/xrf_models.py, tests/tools/xrf_blanks.py | docs/studies/xrf_models/scatter | modelled_scatter, blank_synthetic_line | single_spectrum |
| `line_shapes` | real line shapes on both detectors | tests/tools/xrf_lineshape.py, tests/tools/xrf_blanks.py | docs/studies/xrf_models/shape, docs/studies/xrf_models/lines | blank_real_line_shape | single_spectrum |
| `scatter_energy` | excitation scatter at other beam energies | tests/tools/xrf_scatter_energy.py | docs/studies/xrf_models (scatter_energy.md) | modelled_scatter | single_spectrum |
| `tuning_synthetic` | each library tuned on synthetic spectra | tests/tools/xrf_tune.py | docs/studies/xrf_shootout/tune/tune, tune/test, tune/test_blank_picks | synthetic | single_spectrum, xfntr |
| `tuning_real` | each library tuned on real blanks | tests/tools/xrf_tune.py | docs/studies/xrf_shootout/tune/blanks_tune, blanks_test, blanks_line | blank_synthetic_line, blank_real_line_shape | single_spectrum, detection_limit |
| `fairness_probes` | fairness probes | tests/tools/xrf_tune.py | docs/studies/xrf_shootout/tune/probe_synthetic, probe_blanks, probe2_synthetic, probe2_blanks | synthetic, blank_synthetic_line | single_spectrum, xfntr, detection_limit |
| `series_step` | every library with the series step | tests/tools/xrf_tune.py | docs/studies/xrf_shootout/tune/series_synthetic, series_blanks, series_blanks_line | synthetic, blank_synthetic_line, blank_real_line_shape | single_spectrum, xfntr, detection_limit |
| `pathologies` | bad fits and the misfit test | tests/tools/xrf_pathologies.py | docs/studies/xrf_shootout/pathologies | synthetic | single_spectrum |
| `replicates` | replicates with every fit | tests/tools/xrf_replicates.py | docs/studies/xrf_shootout/replicates | synthetic, blank_synthetic_line | single_spectrum |
| `walkthrough` | an XRF test from raw spectrum to verdict | tests/tools/xrf_walkthrough.py | docs/studies/xrf_shootout/walkthrough | blank_synthetic_line | single_spectrum |
| `mca_fit_gauntlet` | the reader's line-fit gauntlet | tests/tools/mca_fit_gauntlet.py | docs/comparisons_data/mca_fit_gauntlet | synthetic | single_spectrum, xfntr |

- **Each row's results:** check every path exists in the repository; drop a path that doesn't and say so in the
  study's `note`.
- **`conditions`:** the axes each study varies. Read its `conditions.csv` or its page:
  - the shootout varies signal, scatter_proximity, family_lines, neighbours, detector, calibration and series;
  - the blanks vary signal and scatter_proximity.
- **`scores`:**
  - bias, precision, pull_sd and failure_rate where `scores.csv` has those columns;
  - worst_point and shape_chi2 where `series_scores.csv` exists;
  - false_signal where `zero.csv` exists;
  - time where `sec_per_spectrum` exists.
- **`methods`:** the distinct `method` values of the study's committed `scores.csv` files. For a study without
  scores (pathologies, replicates, walkthrough), the methods its page shows.
- **`docs`:** its page(s): summary.md, tuning.md, fairness.md, series.md, pathologies.md, walkthrough.md,
  docs/studies/xrf_models/README.md, docs/studies/mca_fit/...

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fitbench_entries_c.py
import csv
import glob
import os

from fitbench import studies

STUDY_IDS = ('shootout', 'shootout_measured', 'shootout_pymca_settings', 'larch_kev', 'blanks', 'real_series',
             'scatter_models', 'line_shapes', 'scatter_energy', 'tuning_synthetic', 'tuning_real',
             'fairness_probes', 'series_step', 'pathologies', 'replicates', 'walkthrough', 'mca_fit_gauntlet')


def test_study_ids():
    assert tuple(s.id for s in studies.STUDIES) == STUDY_IDS


def test_tools_results_and_docs_exist():
    for s in studies.STUDIES:
        for p in s.tools + s.results + s.docs:
            assert os.path.exists(p), (s.id, p)


def test_methods_match_the_committed_scores():
    for s in studies.STUDIES:
        found = set()
        for folder in s.results:
            for f in glob.glob(os.path.join(folder, '**', 'scores.csv'), recursive=True):
                with open(f, encoding='utf-8') as fh:
                    found |= {r['method'] for r in csv.DictReader(fh) if r.get('method')}
        if found:
            assert set(s.methods) == found, (s.id, sorted(found ^ set(s.methods)))
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Write `studies.py`.** Read the method lists from the committed CSVs while writing, but write them
  into the module as literal tuples: the module must not read files at import.
- [ ] **Step 4: Run** `pytest tests/test_fitbench_entries_c.py -q -n0`. Expected: all pass.
- [ ] **Step 5: Commit** `fitbench: the existing studies as catalog entries (phase 1)`.

---

### Task 5: The matrix, the gaps and the generated catalog page (after tasks 2-4)

**Files:**
- Create: `fitbench/matrix.py`, `fitbench/render.py`
- Create (generated): `docs/studies/fitbench/catalog.md`, `docs/studies/fitbench/gaps.csv`
- Modify: `tests/test_fitbench_entries_b.py` (remove the skip of task 3, if any)
- Test: `tests/test_fitbench.py` (append)

**Interfaces:**
- Consumes: `default_registry()` and every entry module.
- Produces:
  - `fitbench.matrix.covered(reg) -> set[tuple[str, str, str]]`: the (source, experiment, method) cells some study
    covers.
  - `fitbench.matrix.gaps(reg) -> list[dict]`: one row per gap, with keys `kind` (`cell` or `option`), `source`,
    `experiment`, `engine`, `choice`, `option`, `reason`.
    - **Cell gaps:** every source × experiment × engine with no covered method of that engine. Reason:
      `no data yet` if the source's status is `contributions`, `engine planned` if the engine is `planned`,
      else `not run`.
    - **Option gaps:** every option an `in_repo` engine supports that no method of that engine scored in any
      study uses. Reason `never tested`.
    - Sorted by kind, source, experiment, engine, choice, option.
  - `fitbench.render.main(argv=None)`: `--out` (default `docs/studies/fitbench`). It writes `catalog.md` and
    `gaps.csv`; it is deterministic, with no dates or times in the output.

**`catalog.md` sections, in this order:**
- a title;
- one paragraph: what this is, generated, from where;
- data sources;
- conditions;
- experiment types (with win condition and appropriate choices);
- choices and options;
- engines (status and what each supports);
- methods, grouped by engine (id, label, the non-default choices);
- studies (label, sources, experiments, methods count, results);
- the coverage grid: rows = sources, columns = experiment types, cells = covered engines;
- a summary of the gaps (counts by reason, then the first 40 rows, then a pointer to `gaps.csv`).

- [ ] **Step 1: Append the failing tests**

```python
# appended to tests/test_fitbench.py
def test_the_default_registry_validates():
    from fitbench.registry import default_registry
    assert default_registry().validate() == []


def test_gaps_name_the_untested_cells():
    from fitbench import matrix
    from fitbench.registry import default_registry
    reg = default_registry()
    g = matrix.gaps(reg)
    cells = {(r['source'], r['experiment'], r['engine']) for r in g if r['kind'] == 'cell'}
    assert ('synthetic', 'exafs', 'reader') in cells               # no EXAFS study yet
    assert ('synthetic', 'xfntr', 'reader') not in cells           # the shootout's XFNTR curves
    assert all(r['reason'] == 'no data yet' for r in g if r['source'] == 'reference_standard')
    assert all(r['reason'] == 'engine planned' for r in g if r['engine'] == 'sherpa')


def test_render_is_deterministic(tmp_path):
    from fitbench import render
    render.main(['--out', str(tmp_path / 'a')])
    render.main(['--out', str(tmp_path / 'b')])
    for f in ('catalog.md', 'gaps.csv'):
        assert (tmp_path / 'a' / f).read_bytes() == (tmp_path / 'b' / f).read_bytes()
    text = (tmp_path / 'a' / 'catalog.md').read_text(encoding='utf-8')
    for heading in ('## Data sources', '## Conditions', '## Experiment types', '## Choices', '## Engines',
                    '## Methods', '## Studies', '## Coverage', '## Gaps'):
        assert heading in text
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Write `matrix.py` and `render.py`.** Then run
  `python -m fitbench.render`.
- [ ] **Step 4: Run** `pytest tests/test_fitbench*.py -q -n0`. Expected: all pass. Read `catalog.md` once,
  rendered, for plain language and readable tables.
- [ ] **Step 5: Commit** `fitbench: the coverage matrix, the gaps and the generated catalog page (phase 1)`.

---

### Task 6: Wrap-up (controller)

- [ ] Run the second review over the whole phase. Write its findings to `docs/superpowers/backlog/fitbench.md`
  (create it): one line each, with the file and what to change. Do not fix them.
- [ ] Merge `origin/main`. Run the scan gate and the name check on the head, and check for CRs.
- [ ] Push. Open the pull request with a summary:
  - the catalog page's counts: sources, engines, methods, studies, gaps by reason;
  - the backlog;
  - test results.
