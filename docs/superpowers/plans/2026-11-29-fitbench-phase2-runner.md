# Fitbench phase 2: the runner and the results table. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task by task. The owner asked for
> superpowers:dispatching-parallel-agents: tasks 2 and 3 run in parallel after task 1; tasks 4 and 5 run in
> parallel after them. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** every committed study result can be rerun from the registry and checked against what is committed, and
all results sit in one table keyed by run, condition (with its levels), method and score.

**Architecture:**
- A `Run` entry per committed results folder records what produced it: tool, arguments, seed, folder, methods,
  and the (source, experiment) pairs.
- `fitbench.results` reads every run's committed score files into one long table, with each condition mapped to
  the condition axes' levels.
- `fitbench.runner` reruns a run, or a slice of it (some conditions, some methods), into a scratch folder through
  the existing tools, and compares with the committed numbers.
- The tools need one change for slices to reproduce exactly: a condition's seed must come from its place in the
  full list, not in the filtered one.

**Tech stack:** Python 3 standard library, pytest. The runner calls the tools with the fitting environment's
interpreter, named by the environment variable `FITBENCH_PYTHON`. It is never written into a committed file.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, section 9, phase 2: "the runner over the
matrix and the results table. Check: today's study results reproduced from it, number for number".
**Backlog:** `docs/superpowers/backlog/fitbench.md`. This phase takes up items 1, 4, 7, 8, 10, 13, 15, 16, 18 and
20; the others stay for phases 3–6.

## Global constraints

- **Plain language** in every label, note and generated page: no codes like S4/C66/F110; "excitation scatter",
  never bare "scatter".
- **Run-file ids stay as they are.**
- **Never write a local path or account name into a committed file.**
  - The fitting environment is `FITBENCH_PYTHON` (unset: the current interpreter).
  - Paths are relative to the repository root, found from `fitbench/__file__`.
- **No private data** in any committed file. The real-series study's run stays summary-only, and its rerun reads
  private files only where they are present (the runner skips it otherwise and says so).
- **Standard library only in `fitbench/`.** The tools keep their own dependencies.
- **Committed numbers never change.** The change to the tools must leave a full run's output byte-identical:
  same seeds, same rows.
- **Tests:** `tests/test_fitbench*.py`, run with `python -m pytest tests/test_fitbench*.py -q -n0` in the
  reader's development environment. A test that needs the fitting libraries is skipped when they don't import.
- **House rules:**
  - one feature per commit, with its test;
  - `git status` before each commit;
  - never push to `main`; push to `claude/local-data-fitbench-runner`;
  - **run the scan gate on every commit before any push.**
- **Review process** (owner): one review and one round of fixes per task. The second review of the phase goes to
  the backlog, unfixed.

---

### Task 1: Registry hardening (backlog items 4, 10, 13, 16, 18, 20)

**Files:** modify `fitbench/registry.py`, `fitbench/methods.py`, `fitbench/choices.py`, `fitbench/engines.py`,
`fitbench/studies.py`, `tests/test_fitbench_entries_b.py`, `tests/test_fitbench_entries_c.py`; regenerate
`docs/studies/fitbench/catalog.md` and `gaps.csv`.

**Changes:**
1. **Read-only entries** (item 10). Make every dict field read-only after construction: in each dataclass's
   `__post_init__`, wrap dicts in `types.MappingProxyType(dict(value))` (`object.__setattr__`, since the classes
   are frozen). Also give each dataclass with dict fields an explicit `__hash__` that hashes only its `id`, and
   give `Method` a `key() -> tuple` returning `(self.id,)` for use as a cache key. Test: `METHODS[0].choices['width'] = 'x'`
   raises `TypeError`.
2. **Labels** (item 4): `p1` becomes "Poisson fit (the default from 2026-11-24 to 2026-11-26)"; `p1p3` gains
   "(the default since 2026-11-26)".
3. **The full window** (item 13): label "the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV
   above the beam".
4. **Self-consistency bias** (item 18): add score `self_bias` to `SCORES`, "bias against the series' own sum (no
   absolute truth)". `real_series` uses it instead of `bias`.
5. **One source of truth** (item 20): `engines.ALL_OPTIONS` is built from `choices.CHOICES`.
6. **Tests from the repository root** (item 16):
   - `ROOT = Path(fitbench.__file__).resolve().parent.parent`;
   - every test path is built from `ROOT`;
   - remove the leftover `skipif` in `test_fitbench_entries_b.py`.
7. **Regenerate** the page with `python -m fitbench.render`.

**Interfaces produced:** `Method.key()`; score `self_bias`; `fitbench.ROOT` (a `pathlib.Path`, defined in
`fitbench/__init__.py`).

- [ ] Write the failing tests: read-only choices; `p1` and `p1p3` labels contain their dates; `self_bias` in
  SCORES and used by `real_series`; `ALL_OPTIONS == {c.id: tuple(o.id for o in c.options) for c in CHOICES}`.
- [ ] Run them, see them fail. Make the changes. Run all `tests/test_fitbench*.py`: all pass.
  `default_registry().validate() == []`.
- [ ] Commit: `fitbench: read-only entries, corrected labels, self-consistency bias (phase 2, task 1)`.

---

### Task 2: Run entries (backlog items 1 and 8), parallel with task 3

**Files:** create `fitbench/runs.py` (`RUNS`); modify `fitbench/registry.py` (a `Run` dataclass;
`Registry(..., runs=())`; validation); modify `fitbench/matrix.py` (`covered` uses runs when a study has them);
modify `fitbench/render.py` (a "Runs" section); test `tests/test_fitbench_runs.py`.

**Interfaces produced:**

```python
@dataclass(frozen=True)
class Run:
    id: str                 # e.g. 'shootout_run', 'tuning_blanks_test'
    study: str              # a Study id
    folder: str             # the committed results folder, repository-relative
    tool: str               # repository-relative script, e.g. 'tests/tools/xrf_shootout.py'
    args: tuple             # the arguments that made it, without --out and --jobs
    seed: int               # the draws' seed (20261125 for the committed runs, 20261129 for tuning draws)
    sources: tuple          # source ids
    experiments: tuple      # experiment ids
    cells: tuple = ()       # (source, experiment) pairs; empty: every pair
    methods: tuple = ()     # exactly the distinct 'method' values of the folder's score files
    private: bool = False   # needs private files that are not in the repository
    note: str = ''
```

- `Registry.validate()` also checks:
  - `run.study` exists;
  - `run.folder` and `run.tool` exist;
  - sources, experiments, cells and methods are known;
  - `run.methods` is a subset of its study's methods;
  - run ids are unique.
- `default_registry()` passes `runs.RUNS`.
- `matrix.covered(reg)`: when a study has runs, its covered cells are the union over its runs of `run.cells` (or
  sources × experiments) × `run.methods`. Otherwise it keeps the study-level rule.

**One run per committed results folder** of the studies (read each folder's `log.txt` for the command line and
method list, and its score files for the methods). Folder → run id:
- `run` → shootout_run;
- `run_measured` → shootout_measured_run;
- `run_pymca` → shootout_pymca_run;
- `run_larch_kev` → larch_kev_run;
- `run_blanks` → blanks_run;
- `run_blanks_options` → blanks_options_run;
- `run_real` → real_series_run (private=True);
- the scatter-models and line-shape folders each get one run per sub-folder with a scores.csv;
- `tune/tune` → tuning_tune, `tune/test` → tuning_test, `tune/test_blank_picks` → tuning_cross;
- `tune/blanks_tune`, `blanks_test` and `blanks_line` → tuning_blanks_tune, tuning_blanks_test, tuning_blanks_line;
- `tune/probe_synthetic`, `probe_blanks`, `probe2_synthetic` and `probe2_blanks` → probes_synthetic,
  probes_blanks, probe2_synthetic, probe2_blanks;
- `tune/series_synthetic`, `series_blanks` and `series_blanks_line` → series_synthetic, series_blanks,
  series_blanks_line.

`args` must be what the tool needs to make that folder again. For example:
- tuning_test: `('tests/tools/xrf_tune.py', '--stage', 'test')`, made through `xrf_tune` (the tool is
  `xrf_tune.py`; it writes into `<out>/test`);
- blanks_run: `('--replicates', '50', '--methods', '<the folder's methods, comma-joined>')`.

Where a folder was made by a stage of `xrf_tune.py`, `args` holds the stage and `--bench` as used, and the note
says which sub-folder of `--out` it writes.

**Tests:**
- every run validates;
- every committed results folder of every study has exactly one run;
- each run's methods equal its folder's score files' methods;
- `covered` no longer credits `tuning_synthetic` with all 43 methods on XFNTR curves (backlog item 1's example):
  only the methods of the runs that have `series_scores.csv`.

- [ ] Write the failing tests. Run them, see them fail. Implement. Run all `tests/test_fitbench*.py`: all pass.
  Regenerate the page.
- [ ] Commit: `fitbench: a run entry per committed results folder (phase 2, task 2)`.

---

### Task 3: A condition's seed from its place in the full list (parallel with task 2)

**Files:** modify `tests/tools/xrf_shootout.py` (around lines 820–826, `ci` for conditions and series);
modify `tests/tools/xrf_blanks.py` (around line 290, `ci`); test `tests/test_fitbench_seeds.py`.

**The defect:** both tools number conditions by their place in the *filtered* list (`enumerate(conds.items())`
after `--conditions`). So a run of one condition draws different spectra from the full run, and a slice can never
reproduce committed numbers.

**The change:** `ci` is the condition's index in the full design (`list(conditions()).index(name)`; for the
blanks, `list(design(CLEAN or the --blanks list, ...)).index(name)`, with the full ten-blank design as the
reference when `--blanks` is a subset). For the shootout's series, use the index in `series_conditions()`. A full
run's `ci` is unchanged, so the committed numbers stay byte-identical.

**Interfaces produced:**
- `xrf_shootout.condition_index(name) -> int`;
- `xrf_shootout.series_index(name) -> int`;
- `xrf_blanks.condition_index(name) -> int`.

Each is the index in the full design.

**Tests:**
- `condition_index` gives `list(conditions()).index(name)` for every name;
- a filtered run's task arguments use those indices (check by calling the functions; no fitting needed);
- **a slice reproduces the committed numbers** (skipped unless PyMca5 imports):
  - run `xrf_shootout.main(['--out', tmp, '--conditions', 'counts_100', '--methods', 'window,p1', '--replicates',
    '100', '--design', 'conditions', '--jobs', '2'])`;
  - its `scores.csv` rows for counts_100 equal `docs/studies/xrf_shootout/run/scores.csv`'s rows for those
    methods and that condition, field by field;
  - window and p1 need no fitting library, so this check runs in the reader's environment.

- [ ] Write the failing tests. Run them: the slice test fails (different draws). Make the change. Run them: all
  pass.
- [ ] Commit: `xrf_shootout, xrf_blanks: a condition's seed from its place in the full design, so slices
  reproduce (phase 2, task 3)`.

---

### Task 4: The results table, with conditions mapped to levels (backlog items 7 and 15), after tasks 1–3

**Files:** create `fitbench/results.py`, `fitbench/levels.py`; modify `fitbench/render.py`; generated
`docs/studies/fitbench/results.csv`; test `tests/test_fitbench_results.py`.

**Interfaces produced:**
- `fitbench.levels.levels(run, condition_row: dict) -> dict[str, str]`: axis id → level id, from a row of the
  run's `conditions.csv`. Rules, written as small functions per tool:
  - **signal:** line photons (synthetic: the target's photons from the condition, `counts_N` = N; blanks:
    `photons`). low < 100 ≤ mid ≤ 3000 < high.
  - **scatter_proximity:** the line's distance from the Compton peak in FWHM, from `line_kev`, `beam_kev` and
    `fwhm_kev`. The Compton energy is E/(1 + E/511·(1 − cos θ)), with θ = 90° unless the row gives `angle`.
    far > 5 FWHM ≥ near > 2 FWHM ≥ under.
  - **family_lines, neighbours, detector, calibration:** from the condition's `factor` and `describe` (synthetic)
    or the blank's readout and line shape (blanks). A level that cannot be told from the row is `unknown`, never
    guessed.
  - **series:** `stable` for a series of identical conditions, `changing` for an XFNTR curve, `single` when
    `series` = 1.
- `fitbench.results.table(reg) -> list[dict]`: one row per (run, condition, method, score), with keys `run`,
  `study`, `source`, `experiment`, `condition`, every axis id (its level), `method`, `score`, `value`. Read from
  the run's `scores.csv` (bias, precision as `sd`, pull_sd, failure_rate as failed/n, time), `series_scores.csv`
  (worst_point, shape_chi2) and `zero.csv` (false_signal). A private run without its files is skipped.
- `python -m fitbench.render` also writes `docs/studies/fitbench/results.csv` (sorted, deterministic).

**Tests:**
- the table has rows for every public run;
- a known value is right: shootout_run, condition `hard`, method `xeray`, score `bias` equals the committed
  `scores.csv` value;
- the levels of `counts_30` are signal `low`, of `clean` `high`;
- the committed `catalog.md`, `gaps.csv` and `results.csv` equal a fresh render (item 15).

- [ ] Write the failing tests. Run, see them fail. Implement. Run all: pass.
- [ ] Commit: `fitbench: the results table, conditions mapped to levels (phase 2, task 4)`.

---

### Task 5: The runner and its reproduction check, after tasks 1–3

**Files:** create `fitbench/runner.py`, `fitbench/__main__.py`; add `.fitbench_cache/` to `.gitignore`; test
`tests/test_fitbench_runner.py`.

**Interfaces produced:**
- `fitbench.runner.command(run, out, conditions=None, methods=None, jobs=None) -> list[str]`: the command line
  that remakes `run` (or a slice) into `out`, starting with the fitting interpreter (`FITBENCH_PYTHON`, else
  `sys.executable`).
- `fitbench.runner.rerun(run, out, conditions=None, methods=None, jobs=None) -> pathlib.Path`: runs it (cwd = the
  repository root) and returns the folder holding the new score files.
- `fitbench.runner.compare(run, new_folder, conditions=None, methods=None) -> dict`: compares the new score files
  with the committed ones, row by row on (condition, method), field by field. Result:
  `{'rows': n, 'equal': n, 'differ': [ {condition, method, field, committed, new} ... ], 'missing': [...]}`.
  "Equal" is string equality of the CSV fields; the tools write `%.6g`.
- `python -m fitbench check RUN [--conditions a,b] [--methods m,n] [--jobs N]`: reruns and compares, prints a
  plain summary, and exits 1 on any difference.
- `python -m fitbench check-quick [--jobs N]`: every public run with a small slice (its first two conditions and
  at most three of its methods, preferring the cheapest: `window`, `p1`, `xeray`), all replicates of those
  conditions. Writes `docs/studies/fitbench/reproduction.md` (deterministic: run, slice, rows, equal, differ),
  and exits 1 on any difference.
- **Cache:** a rerun's folder is kept under `.fitbench_cache/<run>/<hash of command>`, and a second identical
  check reuses it. Git-ignored.

**Tests (no fitting library needed):**
- `command` for shootout_run with `conditions=['counts_100']` contains `--conditions counts_100`, the tool path,
  and no absolute path apart from the interpreter;
- `compare` on a copy of a committed folder returns all equal;
- `compare` on a copy with one value changed reports exactly that field;
- `check-quick`'s slice choice is deterministic.

- [ ] Write the failing tests. Run, see them fail. Implement. Run all: pass.
- [ ] Commit: `fitbench: the runner and its reproduction check (phase 2, task 5)`.

---

### Task 6: Reproduce today's results on this PC (controller)

- [ ] With `FITBENCH_PYTHON` pointing at the fitting environment, run `python -m fitbench check-quick --jobs 28`.
- [ ] Every public run's slice must reproduce exactly.
  - A difference is either a defect in tasks 2–5 (fix it in the review round) or a real change since the run
    (the reader's code has changed since some runs; the shootout's Larch was superseded).
  - A real change is recorded in `reproduction.md` with its reason, not hidden.
- [ ] Commit `reproduction.md`: `fitbench: today's results reproduced from the runner (phase 2, task 6)`.

### Task 7: Wrap-up (controller)

- [ ] The second review over the whole phase; its findings are appended to the backlog, unfixed.
- [ ] Merge `origin/main`; scan gate and name check; CR check; push; open the pull request with the reproduction
  summary.
