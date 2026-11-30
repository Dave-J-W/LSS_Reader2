# Fitbench phase 2b: close the reproduction gaps. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1, 2 and 3 run in
> parallel; the controller integrates them and does task 4. Steps use checkbox (`- [ ]`) syntax.

**Goal:** make phase 2's reproduction check honest and complete, so it meets the spec's "today's study results
reproduced from it, number for number". Find out whether the large change in the reader's own fit since the older
runs is an intended change or a fault.

**Why** (owner, 2026-11-29: "Close gaps first"): phase 2's second review found five problems:
- the quick check compared mostly the methods it then explained away;
- the explanation was never tested;
- Larch also changed after two runs, unrecorded;
- the XFNTR curves and 8 runs were never compared;
- one real-blank condition's reader bias moved from −2.09 to 8.78.

These are `docs/superpowers/backlog/fitbench.md`, phase 2 items 1, 2, 3, 4, 7, 8, 10, 14, 15 and 16.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, section 9, phase 2.

## Global constraints

- Plain language; "excitation scatter", never bare "scatter".
- Never write a local path, account name or interpreter path into a committed file.
- Standard library only in `fitbench/`.
- Committed result files never change.
- Each agent touches only its own files and does not commit; the controller commits, with the scan gate on
  every commit.
- Tests run with `python -m pytest tests/test_fitbench*.py -q -n0` in the reader's environment. The fitting
  environment is named by `FITBENCH_PYTHON`.
- One review and one round of fixes per task; the second review of the phase goes to the backlog.

---

### Task 1: The runner and its page tell the whole truth

**Files:** `fitbench/registry.py` (the `Run.changed_since` format), `fitbench/runs.py`, `fitbench/runner.py`,
`fitbench/__main__.py`, `tests/test_fitbench_runner.py`, `tests/test_fitbench_runs.py`.

1. **`Run.changed_since` holds several entries** (item 3).
   - Its form: `(('reader', '2eaef82', "the reader's fits ..."), ('larch', '78338b3', 'Larch: the beam in keV
     ...'), ...)`, as (engine id, the commit that changed it, plain reason).
   - Validation:
     - the engine exists;
     - the commit is a short hash (7–12 hex characters);
     - a test checks, with `git log`, that each cited commit is dated after the run's results folder was
       committed. Skip it when git is not available.
   - Larch: the shootout run and the blanks run hold `larch`/`larch_each`, scored before the keV fix (78338b3,
     c57e74b, 2026-11-28). Cite it.
2. **A missing row is never explained** (item 8). `explained()` puts every missing row in "unexplained".
3. **The quick slice tests what did not change** (items 2, 4, 10).
   - For a run with `changed_since`, the quick methods come first from engines not listed (xeray, pymca, …), and
     then at most one changed method.
   - The slice always includes:
     - one XFNTR curve, where the run has curves (the first series in its `series_scores.csv`);
     - one non-leading condition (the run's third), so the seed change is exercised.
   - A `--seed-index filtered` run keeps a leading slice: its seeds depend on order.
4. **The page shows what was and was not compared** (items 1, 4, 14, 15):
   - per run, the largest relative change among its explained differences, with the field and condition. Any
     explained change above 50 % is listed by name as "large: to look at";
   - the files compared per run (scores, curves, false signal);
   - a "Not compared" section listing:
     - runs not checked, with the reason;
     - score files a slice left out;
     - "no whole run has been checked";
   - the exit rule, stated: exit 1 on any unexplained difference, any missing row, or any last-digit difference
     in an engine not listed in `changed_since` (a non-deterministic result);
   - a tool that fails to run is a row with the error's first line; the check goes on to the next run.
5. **The cache key covers what a rerun depends on** (item 7).
   - Hash:
     - the tool's own source and the repository modules it imports (find them by scanning `import` lines of the
       tool and of `lss_core/`, `tests/synthetic/`, transitively, inside the repository);
     - its input data (the run's `--blank-dir`, the blanks folder, the line-shape table, `picks*.json`);
     - an environment fingerprint: `python --version` and the versions of numpy, scipy, PyMca5, skbeam and larch,
       asked of the fitting interpreter once per check.
   - Never the interpreter's path.
6. **Tests** (item 16):
   - `explained()`, including that missing rows stay unexplained;
   - the quick slice's choices for a changed run and for a run with curves;
   - that a source change gives a new cache folder (monkeypatch a file's bytes in a temporary copy of the hash
     inputs);
   - the page's "Not compared" and "large" sections;
   - the CLI's exit codes, with `cached_rerun` mocked.

### Task 2: The real-blank tuning runs can be checked in slices

**Files:** `tests/tools/xrf_tune.py`, `tests/test_fitbench_seeds.py` (append).

- Give the blanks bench of `xrf_tune.py` a `--blanks a,b` option: a comma list of blank ids, passed to every
  `xb.main(...)` call of the stages `test`, `line`, `probe`, `probe2`, `series` and `series_line`.
- For the stage `tune` (which already passes `TUNE_BLANKS`), pass the intersection, keeping the order of
  `TUNE_BLANKS`.
- Keep `--seed-index` passed through (task 3 of phase 2 added it).
- Without `--blanks`, a run is byte-identical to before.
- Test: the arguments `xrf_tune.blanks()` hands to `xb.main` include `--blanks E10-k` when asked. Monkeypatch
  `xb.main` to record its argv; no fitting is needed.
- Interface for task 1: the runner may slice the seven blanks-bench runs (`tuning_blanks_tune`,
  `tuning_blanks_test`, `tuning_blanks_line`, `probes_blanks`, `probe2_blanks`, `series_blanks`,
  `series_blanks_line`) with `--blanks` taking blank ids, as it already does for `xrf_blanks.py` runs.
  - The blanks stages' draws are seeded by the full ten-blank design, so a slice reproduces them.
  - The exception is `tuning_blanks_tune`, which needs `--seed-index filtered` and a leading slice of
    `TUNE_BLANKS`.

### Task 3: What changed the reader's fit, and does the old code remake the committed numbers?

**Files:** none committed by the agent. It writes a report to the controller's scratchpad.

1. **Old-code confirmation** (item 2).
   - In a temporary worktree at commit `45d82d4` (the last change to `lss_core/fluorescence.py` or `peaks.py`
     before the older runs' F110 changes), rerun two slices with the reader's methods, and compare them with the
     committed files.
     - the shootout run: conditions clean and hard, methods window and p1;
     - the blanks run: blank E10-k, methods window and p1.
   - Use the tools as they were at that commit; seeds were per condition index in the full list, and these slices
     are leading.
   - Expected: equal, or one unit in the last digit. That would confirm the explanation.
2. **Find the change** (item 1). For blanks_run's `E10-k|Zn K|1000|0.1`, method p1 (committed bias −2.09, now
   8.78):
   - bisect over the commits that touched `lss_core/fluorescence.py`, `lss_core/peaks.py` or
     `tests/tools/xrf_blanks.py` and `xrf_shootout.py`'s reader function between 45d82d4 and origin/main;
   - rerun that one condition (50 series) at each, and report the commit where the bias jumps;
   - read that commit's diff and say whether the change is intended (for example the width now taken from the
     series' sum, or the window's error), and whether the new number is better or worse against the truth.
     Compare bias, sd and pull SD; the truth is known.
   - Do the same for the scatter-model generator run's `E10-k|Zn K|3000|0.1` (pull SD 0.69 → 20.8).
3. **Report:**
   - the commits found;
   - the before and after numbers;
   - whether each change is a fault or intended, with the evidence;
   - the exact commands, with no local paths: say "the fitting environment".

### Task 4: Integrate, check, record (controller)

- [ ] Commit tasks 1 and 2 after review.
- [ ] Rerun `python -m fitbench check-quick` in the fitting environment.
- [ ] Check the seven blanks-bench runs on slices.
- [ ] Record task 3's findings:
  - in the run entries' `changed_since` reasons (with the commit);
  - in `reproduction.md`;
  - as a note in `docs/notes/` (house rule 5).
- [ ] If task 3 finds a fault in the reader, open an issue for it. It is application code, so fixing it is a task
  of its own.
- [ ] The second review goes to the backlog.
- [ ] Gates; push; pull request.
