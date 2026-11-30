# Fitbench phase 3: equal terms. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1, 2 and 3 run in
> parallel; task 4 runs after task 1; the controller does task 5. Steps use checkbox (`- [ ]`) syntax.

**Goal:** offer every choice to every engine that supports it, and measure whether each choice helps or hinders.
The result is a paired "helps or hinders" table for each experiment type, on both benches (synthetic spectra, and
real blanks with a synthetic line).

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, section 6b (choices and equal terms), section 5
(experiment types and their win conditions), section 9 (phase 3).

**Architecture:**
- An adapter per engine turns a choices dict into a method id the tools can run, or says why it can't.
- A one-factor-at-a-time grid starts from each engine's default and changes one choice at a time.
- The grid runs through the existing tools (`xrf_shootout.py`, and `xrf_tune.py --bench blanks`) as new run
  entries.
- `fitbench/paired.py` turns the grid's scores into paired differences, judged by each experiment type's win
  condition.
- Robust scores (medians, coverage) from the per-spectrum estimates go in a separate file, so committed score
  files keep their columns.

The branch builds on `claude/local-data-fitbench-2d` (PR #271). The owner (2026-11-29): "Going forward fix issues
and then advance".

## Global constraints

- plain language; "excitation scatter", never "scatter" alone where the meaning could slip;
- no local, account or interpreter paths in any committed file;
- standard library only in `fitbench/` (the tools may use numpy and the engines);
- committed result files under `docs/studies/xrf_*` never change, and no committed score file gains a column (the
  reproduction check compares every field: a new column there is a failure);
- agents touch only their own files and do not commit;
- the scan gate runs on every commit;
- one review round of fixes, then the second review goes to the backlog, then the backlog is fixed.

---

### Task 1: Adapters, and the equal-terms test

**Files:** create `fitbench/adapters.py` and `tests/test_fitbench_adapters.py`. Read, don't change:
`fitbench/engines.py`, `fitbench/methods.py`, `fitbench/choices.py`, `tests/tools/xrf_tune.py`, and
`tests/tools/xrf_shootout.py` (READER, SINGLE_OPTIONS, OTHERS).

**Interfaces it produces** (used by task 4):
- `DEFAULTS: dict[engine_id, dict[choice_id, option]]`: each in-repo engine's default choices. These are the
  choices of its reference method in `fitbench/methods.py`:
  - reader: `p1p3`;
  - xeray: `xeray`;
  - pymca: `pymca`;
  - pyxrf: `pyxrf`;
  - larch: `larch`.
- `realise(engine_id, choices) -> (method_id | None, reason)`: the tool's method id for these choices, or None
  with a plain reason, such as "the tool has no knob for it yet: <knob it would need>" or "not supported by the
  engine".
  - The method ids are the tuned grammar `library:key=value/...` that `xrf_tune.parse` reads, and the reader's
    ids (`p1`, `p1p2`, `p1p3`, `p1p2p3`, `fit_data`, `+credible`, `readereach:m=...`, `window`).
  - Where `fitbench/methods.py` already registers a method with exactly these choices, return its id. The test
    checks this both ways for every registered method of an in-repo engine whose choices `realise` can express.
- `one_factor(engine_id) -> list[(choice_id, option, method_id | None, reason)]`: every supported option that is
  not the default, one choice changed at a time.
- `NOT_RUNNABLE`: the list of `(engine, choice, option, reason)` that an engine declares in `engines.py` but no
  tool can run yet. The catalog page shows it (spec: "a choice that no engine can make is recorded as such,
  never skipped silently").

**The knobs the tools have today** (`xrf_tune.py`):
- `xeray_t(win, wt, series)`;
- `pymca_t(tails, bg, width, range, series, cont)`;
- `pyxrf_t(bgw, wt, range)`;
- `larch_t(scatter, each, bg)`;
- `reader_each(m)`.

Task 2 adds `pyxrf_t(esc)` and `larch_t(width)`. Write their adapters now, with the knob names given in task 2.

**Equal-terms test:**
1. Every option in each in-repo engine's `supports` is either realised by `realise` or listed in `NOT_RUNNABLE`
   with a reason.
2. What the methods are told is the same for every engine. Every realised id runs on the same condition rows; no
   adapter adds a setting that comes from the truth. The test checks that no realised id's settings name a truth
   field: line photons, ratio or area.
3. `realise(e, DEFAULTS[e])` returns the reference id.
4. `one_factor` changes exactly one choice from the default in each entry.

### Task 2: The two missing knobs in the tools

**Files:** `tests/tools/xrf_tune.py` (only `pyxrf_t`, `larch_t` and their helpers), and a new
`tests/test_xrf_tune_knobs.py`.

1. **`pyxrf_t(..., esc='0')`:** `esc=1` sets scikit-beam's `si_escape` parameter on, so the Si escape peaks are
   modelled (engine option `escape: model`). The default `0` keeps today's numbers exactly.
2. **`larch_t(..., width='fixed')`:** `width=free` refines the detector's width (Larch's `vary_noise`, engine
   option `width: free`). The default `fixed` keeps today's numbers exactly.
3. **Test:**
   - on one synthetic condition (`clean`, 2 series of 10, the reader's environment is not enough, so skip unless
     the engine imports), the default id gives the same estimates as before the change;
   - the new knob gives a result with a finite estimate for most spectra.
4. **Don't change any default.** The committed tuning runs must still reproduce: `--libraries pyxrf,larch` ids
   without the new keys must be unchanged.

### Task 3: Robust scores from the per-spectrum estimates (the backlog's medians item)

**Files:** `tests/tools/xrf_shootout.py` (`score` and `main` only), `tests/tools/xrf_blanks.py` (its scoring
only), and a new `tests/test_xrf_robust.py`.

1. **Turn it on with a flag.** With `--robust`, each tool also writes `robust.csv` beside `scores.csv`. It has
   one row per condition and method: `condition, method, n, failed, median_rel, median_pull, robust_pull_sd,
   coverage_68`.
   - `median_rel`: the median of (estimate − truth)/truth over the fitted spectra;
   - `median_pull`: the median of (estimate − truth)/error;
   - `robust_pull_sd`: 1.4826 × the median absolute deviation of the pulls;
   - `coverage_68`: the fraction of fitted spectra with |pull| ≤ 1.
   - Refusals and failures are counted in `failed`, not in the medians. For the detection-limit type they are
     scored as non-detections by task 4.
2. **No other output changes.** `scores.csv`, `series_scores.csv` and `zero.csv` keep their columns and values
   with or without `--robust`; the test checks this on a small synthetic run.
3. **Pass the flag through.** `xrf_tune.py` passes `--robust` on to the tools; add the argument there only.
   This is the one line of `xrf_tune.py` this task touches: in `main`, the `xs.main([...])` calls. Coordinate by
   adding a module constant `ROBUST_ARGS = []` that `main` appends, set from the argument.
   - **This conflicts with task 2's file.** So task 3 does not edit `xrf_tune.py`. It reports the three-line
     change for the controller to apply.

### Task 4: The grid, the paired table and its page (after task 1)

**Files:** create `fitbench/grid.py`, `fitbench/paired.py` and `tests/test_fitbench_paired.py`; add
`equal-terms` to `fitbench/__main__.py`; add the grid's run entries to `fitbench/runs.py` (marked
`kind='grid'`, or the field the registry already has for it; read `fitbench/registry.py`).

1. **`grid.py`:**
   - `methods(bench) -> list[method_id]`: every realised one-factor id of every in-repo engine, plus each
     default, without duplicates.
   - On the blanks bench, Larch fitting each spectrum alone (`each=1`) is left out. It is too slow, and the
     omission is said on the page.
   - `command(bench, out)`: the tool command that runs them. Synthetic:
     `xrf_shootout.py --out OUT --replicates 20 --series-replicates 10 --methods ... --robust`, with the
     committed seed. Blanks: `xrf_tune.py --bench blanks --stage grid ...`, where the stage runs the given
     methods on the held-out blanks with 20 series of 10. If that stage doesn't exist, report the change to
     `xrf_tune.py` for the controller; don't edit it.
2. **`paired.py`:**
   - **`pairs(scores_rows, robust_rows) -> rows`:** for each engine, each one-factor variant and each
     condition, the variant's scores minus the default's, on the same draws.
   - **`verdict(type, pair) -> 'helps' | 'hinders' | 'no clear change' | 'not scored'`.** It uses the
     experiment type's `scores` (`fitbench/experiments.py`), each judged in its own direction:
     - |bias| lower is better;
     - precision (`sd`) lower is better;
     - |pull SD − 1| lower is better, using `robust_pull_sd` where at least half the fits fail;
     - coverage_68 closer to 0.68 is better;
     - worst point and |χ² − 1| lower are better;
     - false signal lower is better;
     - the failure rate lower is better, with refusals counted as failures.
   - **A change counts only if it is clear:**
     - for bias, more than 2 × √(se₁² + se₂²);
     - for the others, more than 10 % relative and more than the score's own spread between the two halves of
       the series.
     - Otherwise it is "no clear change". A score the data cannot give is "not scored", never guessed.
   - **Which data scores which type:**
     - synthetic `scores.csv` for time series (series step allowed) and single spectrum (only methods with
       `series = each`; others "not recommended for this type");
     - `series_scores.csv` for XFNTR;
     - blanks `zero.csv` together with the weakest-line rows for detection limit;
     - EXAFS: "no data yet".
   - **Mark inappropriate choices.** A variant whose choice is outside the type's `appropriate` is marked
     "not recommended for this type" and still shown.
3. **The page `docs/studies/fitbench/equal_terms.md`** (rendered by `python -m fitbench equal-terms`):
   - per experiment type, a table with one row per choice change (engine: from → to) and these columns: helps,
     hinders, no clear change (counts of conditions), and where it helps or hinders, by condition level
     (`fitbench/levels.py`: signal, closeness to the excitation scatter, family lines, neighbours, detector,
     calibration);
   - then `NOT_RUNNABLE`;
   - then how a verdict is made, in plain words, with one worked pair showing the numbers (the owner: "explain
     the chain").
4. **Tests:**
   - `verdict` in each direction;
   - the clear-change threshold;
   - "not scored" when a column is missing;
   - "not recommended" marking;
   - pairs only on equal draws (same condition and run);
   - the page renders from a small fixture without the engines.

### Task 5: Run, check, record (controller)

- [ ] Apply task 3's change to `xrf_tune.py`, and task 4's blanks stage if it reported one.
- [ ] Run `pytest tests/test_fitbench*.py tests/test_xrf_*.py`.
- [ ] Run the grid on both benches in the fitting environment, in the background. Then run
  `python -m fitbench equal-terms`.
- [ ] Run `python -m fitbench check-quick`: the committed runs must still reproduce.
- [ ] Commit the plan, the code, the grid's results (small CSVs only; nothing private, no per-spectrum file) and
  the page. Then the review, one fix round, the second review to the backlog, the backlog fixed, and the PR.
