# Fitbench phase 2c: clear the important backlog. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:dispatching-parallel-agents. Tasks 1 and 2 run in
> parallel; task 3 runs after task 1; the controller does task 4. Steps use checkbox (`- [ ]`) syntax.

**Goal:** clear the four important items of the backlog's phase 2b section, and the cheap minor ones beside them,
so that phase 3 starts on a runner that can fail when it should.

The owner, 2026-11-29: "Clear backlog". The branch builds on `claude/local-data-fitbench-gaps` (PR #257).

**Backlog** (`docs/superpowers/backlog/fitbench.md`, phase 2b section):
- important items 1–4;
- minor items 5–8, and 11 and 12 where they touch the same code.

## Global constraints

As in phase 2b:
- plain language; "excitation scatter";
- no local, account or interpreter paths in any committed file;
- standard library only in `fitbench/`;
- committed result files under `docs/studies/xrf_*` never change;
- agents touch only their own files and do not commit;
- the scan gate runs on every commit;
- one review round of fixes, and the second review to the backlog.

---

### Task 1: The runner checks what moved, keys everything, and says why a run fails (items 2, 3, 5, 7, 11, 12)

**Files:** `fitbench/runner.py`, `fitbench/__main__.py`, `tests/test_fitbench_runner.py`.

1. **The slice includes the reader's line fit** (item 2).
   - In a run with `changed_since` naming the reader, the one changed method in the quick slice is the reader's
     line fit present in the run (the first of `p1p3`, `p1`, `p1p2p3`, `fit_data`, `p1p2`), not `window`.
     `window` is used only when the run has no line fit.
   - Its blanks slice must include the blank whose condition moved most (blank E10-k for the blanks and
     excitation-scatter-model runs), so a large move can show.
2. **The cache key covers what is still missing** (item 3):
   - data files next to the imported modules (every file under `tests/synthetic/data/` and any `*.json`/`*.csv`
     a hashed module opens by a literal name; at least `xrf_tables.json`);
   - `run.seed`;
   - a build identity of the fitting environment:
     - `sys.version`;
     - `platform.platform()`;
     - numpy's build configuration (`numpy.show_config(mode='dicts')` where available, else its text), as a hash;
     - the versions of lmfit and xraylib.
   - A fingerprint that cannot be read (any part 'unknown') means **no cache**: rerun, write nothing to the
     cache, and say so.
3. **The page says why a run fails** (item 5).
   - Under the table, every unexplained difference, missing row and non-deterministic field: run, file,
     condition, method, field, committed, new, at most 20 per run.
   - A "not deterministic" column: last-digit differences in an unchanged engine.
4. **Percent with significant digits** (item 7): `_percent` prints two significant digits (1e-5 → "0.001 %").
5. **Private runs are checked where their files are present** (item 11): check-quick decides with
   `missing_private(run)`, as `check` does.
6. **Tests** (item 12):
   - `missing_private`;
   - `rerun()`'s copy of `picks*.json` and `output_folder`;
   - `_environment`'s seeds;
   - `cache_key` with an unreadable fingerprint (no caching);
   - the reader's line fit chosen in a changed run's slice;
   - the failing-fields list on the page.

### Task 2: The reader's line fit as the app does it now (item 1; items 6 and 8)

**Files:** `tests/tools/xrf_shootout.py` (the reader function), `fitbench/methods.py`, `fitbench/runs.py` (the
wording of `READER_CHANGED` only), `docs/notes/2026-11-29-reader-fit-change-below-detection-limit.md`,
`tests/test_fitbench_entries_b.py`.

1. **New method ids,** one per reader line fit: `p1+credible`, `p1p2+credible`, `p1p3+credible`,
   `p1p2p3+credible`.
   - Each is the existing method with `fluorescence.credible_line` applied as `fit_line_series` applies it since
     #260: when the sum's line cannot be the element's, every spectrum of the series gets no number.
   - Implement in `xrf_shootout.reader`: a method id ending in `+credible` runs the base method, then applies the
     check to `ref` with the condition's line energy as `centre` and the detector's noise as `noise_kev`.
   - The plain ids stay as they are, so committed runs are untouched.
2. **Register them in `fitbench/methods.py`.**
   - Choice `refusal`: add an option `refuse_not_credible` ("refuse the whole series when the sum's line cannot be
     the element's: its width outside 0.5–2.5 × the detector's, or its centre off by more than half a FWHM") to
     `fitbench/choices.py`'s refusal choice and to the reader engine's supports. Add it to the test's
     CHOICE_OPTIONS, so that test file is yours too.
   - The labels say "as the reader's Fit lines does since 2026-11-29" for `p1p3+credible`, the app's default.
3. **Wording:**
   - `READER_CHANGED`'s reason and the note say issue 259 was fixed on 2026-11-29 (#260) for the app's fit;
     the plain ids in fitbench keep the old behaviour, and the `+credible` ids have the new one.
   - Replace "F110" in the note and in the runs.py comment with "the MCA fit changes of 2026-11-26" (item 8).
   - Recount the note's field counts with `fitbench.runner.compare` and state the rule (item 6): fields
     compared, timing fields left out.
4. **Test:** on the blanks condition `E10-k|Zn K|1000|0.1` (50 series, the reader's environment is enough for
   the reader's methods), `p1p3+credible` gives no number for every series whose sum's line is not credible,
   and the same as `p1p3` for the others.

### Task 3: Post-change baselines, so a changed engine is no longer a free pass (item 4), after task 1

**Files:** `fitbench/runner.py`, `fitbench/__main__.py`, `fitbench/registry.py`, `tests/test_fitbench_runner.py`;
generated `docs/studies/fitbench/baselines/<run>/` (score files).

1. **`python -m fitbench baseline RUN`** reruns the run whole, only for the methods of the engines in its
   `changed_since`.
   - It writes their score files (`scores.csv`, `series_scores.csv`, `zero.csv`, filtered to those methods)
     under `docs/studies/fitbench/baselines/<run>/`.
   - Beside them goes `baseline.json`: the commit of the code that made them, the engines, the methods, and the
     fingerprint's readable parts (versions only, no paths).
2. **`compare()`:**
   - A changed engine's rows are compared against the baseline when one exists. A difference there is
     unexplained, so it fails.
   - Without a baseline it stays "explained", as now.
   - The page says per run which engines were compared against a baseline, and from which commit.
3. **`Run`** needs no new field: a baseline is found by its folder.
4. **Tests:**
   - `baseline` writes only the changed engines' methods;
   - `compare()` uses a baseline when present and fails on a difference there;
   - `baseline.json` holds no path.

### Task 4: Make the baselines, check, record (controller)

- [ ] In the fitting environment, `python -m fitbench baseline` for the ten older runs. This is the reader's
  methods, and Larch's in three runs (Larch fitting each spectrum alone takes longest). Run it in the background.
- [ ] `python -m fitbench check-quick`: every run should now pass without "explained" differences, or the page
  says exactly why not.
- [ ] Commit the baselines and the page. The second review goes to the backlog. Gates; push; pull request.
