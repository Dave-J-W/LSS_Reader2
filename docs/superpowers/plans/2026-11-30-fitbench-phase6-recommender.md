# Fitbench phase 6: the hybrid recommender. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1 and 2 run in
> parallel; task 3 runs after both; task 4 (the reader's opt-in hook) runs after task 3; the controller does
> task 5.

**Goal:** a recommender that, for a spectrum or series, does three things:
- recognises its conditions from the data and its metadata alone;
- looks up the best method for the area and for the uncertainty, in a rule table derived from the bench's
  results by a fixed, published rule;
- runs the method, and returns the area, its error, the conditions it recognised and why.

It is scored as a contestant on held-out data, and the reader can call it.

**Spec:** `docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md`, section 7 (the hybrid recommender) and
section 9 (phase 6).

## Global constraints

- plain language; "excitation scatter";
- no local, account or interpreter paths in any committed file;
- standard library only in `fitbench/`, except the recognizer and runner, which live in `tests/tools/` or
  `lss_core/` as the code they call does;
- committed result files and the committed tools' default outputs never change;
- **the recogniser never reads the truth.** It may read the stated metadata every engine is told: the line,
  the stated resolution, the calibration, the beam energy and the detector. The AST truth test is extended to
  it;
- **held-out:** the rule table is built only from the tuning half of the bench, and the recommender is scored
  only on the other half:
  - synthetic bench: the shootout conditions split by a fixed, documented rule (e.g. alternate conditions per
    factor);
  - real blanks: the tuning blanks (`xrf_tune.TUNE_BLANKS`) against the held-out blanks (`HELD_OUT`);
- **the reader's default fit does not change** in this phase (spec section 10). The reader calls the
  recommender only behind a preference, off by default, with its own fit as the fallback;
- agents touch only their own files and do not commit;
- the scan gate runs on every commit;
- one review round of fixes, the second review to the backlog, then the backlog fixed.

---

### Task 1: The condition recogniser

**Files:** create `lss_core/xrf_conditions.py` and `tests/test_xrf_conditions.py`. The reader can use it, so
it goes in `lss_core`, using numpy and scipy only.

1. **`recognise(energy, counts_or_series, line_kev, fwhm_kev, beam_kev, detector=None, family=None,
   neighbours=None) -> Conditions`.** `Conditions` is a dataclass whose fields are the levels of
   `fitbench/levels.py`'s axes, with the same level ids.
   - **signal:** the line's estimated counts from a window sum minus a straight background under the box.
   - **scatter_proximity:** the line's distance from the Compton peak (computed from the beam energy and a
     90° angle, or a stated angle) in FWHM, using levels.py's thresholds.
   - **family_lines** and **neighbours:** from the stated family and neighbour list, with their measured
     strength in their own boxes.
   - **detector:** how far the sum's line departs from a Gaussian, from the low-side residual of a Gaussian
     fit.
   - **calibration:** whether the fitted centre is off the stated line by more than a third of a FWHM.
   - **series:** whether the scatter is the same along it, from the misfit of a shape fixed from the sum.
2. **Validation against the bench.** On the committed grid runs' `conditions.csv`, the levels the truth
   implies (`fitbench.levels.levels`) against what `recognise` finds from the spectra. Build the spectra with
   the tools' own makers. Report the confusion per axis (how often it recognises a level wrongly), as spec
   section 7 asks.
3. **Tests:** each axis on cases built to sit clearly in one level; never reading the truth; determinism.

### Task 2: The rule table

**Files:** create `fitbench/rules.py`, `tests/test_fitbench_rules.py` and `docs/studies/fitbench/rules.md`
(generated).

1. **`build(results, split) -> RuleTable`.** From the grid and types runs' score files of the tuning half only,
   for each experiment type and each combination of condition levels present:
   - **the best method for the area:** by the type's win condition. That is the type's scores in their order,
     median distance from ideal across the matching conditions, the first score deciding and later ones
     breaking ties within its standard error;
   - **the best method for the uncertainty:** by the coverage, or |pull SD − 1|, of the error bar;
   - **a fallback order:** the next two methods;
   - **when the two differ:** report the area method's area, and its error scaled by the error method's
     pull-SD ratio, or the area method's alone if that one's pulls are honest. The rule is fixed and stated.
   - Only methods recommended for the type count.
   - A combination with too few conditions (fewer than 3) falls back to the type's overall best.
2. **`lookup(table, type, conditions) -> Choice`** returns the methods and the reason in plain words, e.g.
   "low counts, far from the excitation scatter, one line: Bayesian fit with the width fixed, which had the
   smallest |bias| on 9 matching tuning conditions".
3. **The page `rules.md`:** the table, by type, with the rule in plain words first and how many conditions back
   each cell.
4. **Tests:**
   - the rule on a small fixture;
   - the held-out half is never read (a test that a held-out row's change cannot change the table);
   - only recommended methods are chosen;
   - the fallback.

### Task 3: The recommender as a contestant (after 1 and 2)

**Files:** create `tests/tools/xrf_recommend.py` and `tests/test_xrf_recommend.py`; edit `xrf_tune.TUNED`
(add `recommender`), `fitbench/engines.py` (`recommender` in_repo), `fitbench/methods.py`, `fitbench/grid.py`
and `fitbench/runs.py` (a held-out run).

1. **`recommend_t(cond, spectra, counts, type='time_series')`** does four things:
   - recognises the conditions with task 1, from the spectra and the stated metadata;
   - looks up task 2's table, which is committed as JSON under `docs/studies/fitbench/`;
   - runs the chosen method through `xrf_tune.run_method`;
   - returns its estimates.
   - Each call's choice and reason are logged to a side file, so the page can show how often each method was
     chosen.
2. **A held-out run per bench:** the recommender beside every engine's base and best variant, on the held-out
   half only, scored by each type's scores. The side-by-side table shows where it stands.
3. **How often the recognition is wrong** on the held-out half, per axis (task 1's confusion, on this half).
4. **Tests:**
   - the recommender is deterministic;
   - it falls back when a method gives no number;
   - it reads no truth (the AST test).

### Task 4: The reader's opt-in hook (after 3)

**Files:** `lss_core/fluorescence.py` (a new function, not a change to `fit_line_series`), the MCA fit's
caller in the window (find it), `lss_core/preferences.py`, `docs/MANUAL_NOTES.md`, the tests.

1. **`fit_line_series_recommended(...)`:**
   - same inputs as `fit_line_series`;
   - recognises the conditions, looks up the committed table, and runs the chosen method where it is available
     in the reader's environment: the reader's own fits, the Bayesian fit and the template fit need only
     numpy and scipy;
   - otherwise the reader's own fit, which is also the fallback on any failure;
   - returns the same result plus `method`, `conditions` and `reason`.
2. **A preference "Choose the fit method from the conditions (experimental)",** off by default. With it on, the
   MCA fit uses the new function, and the method and conditions appear in the result's tooltip (rule 9).
3. **Output with the preference off is byte-identical.** The quick suite's fluorescence tests pass unchanged.
   Tests cover the preference on.
4. **Rule 11 trail:**
   - a line in `docs/MANUAL_NOTES.md`;
   - a row in `docs/COMPARISONS.md` (old vs new on the held-out bench);
   - no OUTPUT_DECISIONS row, since the default doesn't change; say so.

### Task 5: Run, check, record (controller)

- [ ] Build the table, run the held-out runs, write the pages and the note.
- [ ] Check-quick.
- [ ] The reviews, the backlog, the PR.
