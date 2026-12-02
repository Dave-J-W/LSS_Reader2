# Fitbench backlog

Findings of each phase's second review. Owner, 2026-11-29: one round of fixes per review, and the second
review's findings go here; they are not fixed in the phase they were found in. Each entry: where, what is wrong,
what to change. Take them up at the start of the phase they belong to.

## From phase 1 (the catalog), second review, 2026-11-29

### Important

1. **Coverage is still credited per study, not per run.**
   - Where: `studies.py` (`Study.methods`), `matrix.covered()`.
   - Each study's methods are crossed with every one of its cells. Examples:
     - `tuning_synthetic` credits all 43 methods with XFNTR curves, but only 12 + 3 were scored on curves;
     - `tuning_real` credits 43 methods on real line shapes, but only 13 ran there.
   - Change: a `Run` entry per results folder (tool, args, seed, folder, methods, cells), with a test per
     folder. This is also item 8. Belongs to phase 2.
2. **Stable series of 10 are catalogued as single spectra.**
   - Where: `experiments.py` (`single_spectrum`, `appropriate series=each`), and the shootout, tuning, blanks
     and series-step studies.
   - Those runs fit series of 10 with mostly `from_sum` methods. So synthetic × burn/time series reads "not
     run", while the single-spectrum coverage comes from methods that type marks as not recommended.
   - Change: map stable series to `time_series` (or a "stable series" type), or make `covered()` respect
     `appropriate`.
3. **`series=from_sum` mixes two things.**
   - Where: `choices.py`, `experiments.py` (xfntr, exafs).
   - The reader and XeRay take only the width and centre from the sum. PyMca's series with the continuum fixed,
     PyXRF and Larch take every shape and the continuum from it.
   - So for XFNTR and EXAFS, PyMca's continuum-fixed series passes as appropriate while `free_continuum` is
     excluded: the reverse of the stated rule.
   - Change: split the option (shapes only / shapes and background from the sum) and redo `appropriate`.
4. **The `p1` label is stale.**
   - Where: `methods.py`.
   - It says "the default since 2026-11-24", but the default has been `p1p3` since 2026-11-26.
   - Change: `p1` "the default from 2026-11-24 to 26"; `p1p3` "the default since 2026-11-26".
5. **Options no in-repo engine can make are missing from the gaps.**
   - Where: `matrix.gaps()`.
   - family, measured, joint, bootstrap, profile, posterior, wstat and template never appear: only in-repo
     engines' supports are checked, and the planned recommenders' all-options hides the rest.
   - The existing option gaps are also circular: supports = options used + hand-declared extras.
   - Change: option gaps with reason "no engine" (spec 6b: "a choice that no engine can make is recorded as
     such").
6. **The PyXRF escape option is probably spurious.**
   - Where: `engines.py`, pyxrf `supports['escape']` includes `model`.
   - scikit-beam 0.0.27's parameters have no escape key; `compute_escape_peak` is a helper the fit doesn't use.
   - Change: check PyXRF itself, or drop `model`. The "never tested" gap pyxrf/escape/model then goes too.
7. **Conditions are axis names only.** (Design.)
   - Where: `Study.conditions`, `matrix`.
   - Nothing maps a study's conditions rows (the shootout's 43, the blanks' levels) onto the axis levels (low,
     mid, high; near, under …), and the matrix leaves conditions out.
   - Phases 2 and 6 need a condition-to-level mapping and a conditions dimension in the gaps.
8. **A study cannot be rerun from its entry.** (Design, phase 2.)
   - Missing: the command line, flags and seeds (committed 20261125, tuning 20261129; `--bench blanks`,
     `--stage`, `--line-shape`).
   - Four studies share `xrf_shootout.py` with different flags.
   - Change: the `Run` entry of item 1.
9. **Engines can't declare impossible combinations.** (Design, phase 3.)
   - Where: `Engine.supports`.
   - Choices are independent there, so impossible combinations go unflagged:
     - the reader's background `none` exists only for the window sum;
     - PyMca's `free_continuum` and `model_weights` only with `from_sum`;
     - XeRay's `model_weights` only with each spectrum alone.
   - Offering every supported option would generate methods that can't run.
   - Change: an engine-level check of allowed combinations.

### Minor

10. **Frozen entries hold dicts.**
    - Where: `registry.py`.
    - `hash(Method)` raises, and `choices` can be changed in place.
    - Change: read-only mappings (or tuples of pairs) before phase 2 keys results by method.
11. **Six method pairs are identical.**
    - Where: `methods.py`.
    - The pairs: `pymca` = `pymca:tails=0/bg=s30`; `pymca_tails` = `pymca:tails=1/bg=s30`; `pymca_snip60` and
      `pymca_snip100` = their `bg=s60` and `bg=s100` forms; `pymca_poly` = `bg=c4`; `larch_each` =
      `larch:scatter=full/each=1`.
    - Change: a `same_as` field, so paired differences and the recommender don't count them twice.
12. **The shootout's Larch numbers still count.**
    - Where: `studies.py` (`shootout`).
    - They are superseded (the beam was given in eV); the keV run replaces them.
    - Change: a `superseded_by` field.
13. **The full window's label is wrong.**
    - Where: `choices.py` (window `full`).
    - The fit range is 1.5 keV below the lowest main line to 0.6 keV above the beam, not the whole spectrum.
    - Change: relabel.
14. **No test ties a method's choices to the code.**
    - Where: tests.
    - Examples: p1p3 escape `strip`, PyMca series `model_weights`, `larch` error `none`.
    - Score claims from series_scores.csv, zero.csv and numbers.json are unchecked; methods are checked against
      scores.csv only.
    - Change: a table test of about 10 ids, and checks per score file.
15. **No test that the committed catalog page is current.**
    - Where: tests.
    - Change: compare the committed `catalog.md` and `gaps.csv` with a fresh render.
16. **A leftover skip, and paths from the current folder.**
    - Where: `test_fitbench_entries_b.py`.
    - The task-2 `skipif` is still there. The tests use paths relative to the current folder.
    - Change: remove the skip; build paths from the repository root.
17. **Two studies don't match their results.**
    - Where: `studies.py`.
    - `shootout_measured` lists curve scores but no `xfntr`.
    - `blanks` leaves out the detector axis, which `tuning_real` lists on the same blanks.
18. **Two kinds of bias share one score id.**
    - Where: `studies.py` (`real_series`).
    - Its "bias" is against its own sum, not a truth.
    - Change: a separate score id (self-consistency bias).
19. **The page leaves things out and hard-codes labels.**
    - Where: `render.py`.
    - Method notes (where the code differs from the plan) are not shown.
    - Engine, parameter and score short labels are hard-coded.
    - Change: an Engine short label; render the notes.
20. **Two drifts from the source of truth.**
    - Where: `engines.py`, `matrix.py`.
    - `ALL_OPTIONS` copies the choices by hand; build it from `CHOICES`.
    - Gaps sort by reason first, which differs from the plan's order; update the plan.
21. **Two wording issues on the page.**
    - Where: catalog page.
    - The synthetic source says "43 conditions": say "40, plus 3 on the measured detector".
    - The ids `scatter_models`, `scatter_energy` and `scatter_proximity` show bare "scatter".

## From phase 2 (the runner and the results table), second review, 2026-11-29

Phase 2 took up phase 1's items 1, 4, 8, 10, 13, 15, 16 and 18 (resolved). Two are only partly done:
- item 7: conditions now have levels, but the gaps still have no conditions dimension;
- item 20: `ALL_OPTIONS` is fixed; the phase-1 plan's gap order was not updated.

### Important

1. **"Explained" hides large changes in the reader's own fits.**
   - Where: `runner.explained()`, `reproduction.md`.
   - Examples:
     - blanks_run, the reader's Poisson fit on `E10-k|Zn K|1000|0.1`: bias −2.09 → 8.78, sd 11.9 → 51.2;
     - the generator excitation-scatter model, `E10-k|Zn K|3000|0.1`: pull SD 0.69 → 20.8;
     - blanks_options_run, fixed width: failed 250 → 260.
   - A change this large could be a real fault in the reader.
   - Change:
     - show the largest relative change per run;
     - flag explained differences above a threshold;
     - look at the reader's Poisson fit on these conditions.
2. **The quick slice tests the changed methods and nothing else.**
   - Where: `runner.QUICK_METHODS`.
   - It prefers window and the reader's Poisson fit, exactly the methods the reader change explains away. In the ten older runs only XeRay was really compared; in blanks_options_run, nothing.
   - The explanation itself was never tested.
   - Change:
     - in a changed run, take the quick methods from engines that did not change;
     - confirm the explanation once by rerunning a slice at the commit before 2026-11-26.
3. **Larch changed after two runs, and the entries don't say so.**
   - Where: `runs.READER_CHANGED`; the shootout and blanks runs.
   - Larch changed on 2026-11-28 (the beam in keV, the starting amplitudes), after those runs. Their entries name only the reader, so the page's "the other libraries are" is false for Larch.
   - Change:
     - `changed_since` as several (engine, reason, change commit) entries;
     - a test that each run's log date comes before the commit it cites.
4. **The reproduction is not "number for number" yet.**
   - Where: `reproduction.md`, and the phase 2 task 6 title.
   - Never compared:
     - the XFNTR curves (the slice "first two conditions" never includes a curve);
     - 8 runs (7 that take no slice, plus the private real series);
     - any whole run.
   - Change:
     - state these limits on the page;
     - add a curve to each quick slice;
     - run the 7 real-blank tuning runs whole once, or give xrf_tune's blanks bench a `--blanks` slice.
5. **No-line conditions are counted as low signal.**
   - Where: `levels._blank()`, results rows from zero.csv.
   - 576 rows in blanks_run pool false-signal rows with weak real lines.
   - Change: a signal level `none` (no line).
6. **The results table can't mark stale rows or carry uncertainty.** (Phase 6 design.)
   - Where: `results.KEYS`.
   - No column says a committed number is stale (the reader in 10 runs, Larch in 2), so the recommender would learn from it.
   - No n, standard error or unit.
   - Change: `stale`/`changed_since` and n/se columns, and each score's unit.
7. **The cache key misses inputs.**
   - Where: `runner.TOOL_SOURCES` and `cache_folder`.
   - Not hashed: `lss_core/absorbers.py` and `errors.py`, `tests/synthetic/xfntr.py`, `xrf_real_series.py`, the input data (blanks, twin folders, line-shape table, picks files) and the libraries' versions.
   - The key holds the interpreter's absolute path, so caches can't be shared.
   - Change:
     - hash each tool's imports and inputs, plus library versions;
     - key by an environment fingerprint;
     - test that a source change gives a new folder.
8. **A missing row is counted as explained.**
   - Where: `runner.explained()`.
   - Rows of a changed engine that vanish don't fail the check.
   - Change: a missing row is never explained by a code change.
9. **The runner only replays committed runs.** (Phases 3, 4 and 7 design.)
   - Nothing turns a registry Method (its choices) into a command line.
   - Tool details are hard-coded in the runner: slice flags, score files and keys, private needs, sources, quick methods.
   - levels.py reads levels out of describe text with regexes.
   - Change:
     - a per-tool adapter or manifest (slice flags, score files and keys, sources to hash, method-id grammar, choices → id);
     - the tools write levels into conditions.csv.

### Minor

10. **The seed-index change is barely exercised.**
    - Leading slices give the same seeds under both numberings. Only one test uses a non-leading slice, and `series_index` is untested.
    - A slice of the second extra blank of a multi-extra run shifts its index, with no guard.
11. **`_check_slice` misjudges filtered slices.**
    - Its filtered rule compares against the literal `--conditions` string (curves mixed in), so it refuses `['xfntr_measured']`, which would reproduce.
    - Change: work out the index as the tool does.
12. **The args of 8 runs were never executed.**
    - Their args are never parsed. shootout_pymca_run says `--chunk 5`, but its log shows 10 (harmless).
    - Change: a test that parses every run's args with its tool's argparse.
13. **`xrf_tune --seed-index` does nothing on the synthetic bench.**
    - It is accepted there but not passed on.
    - Change: pass it on, or say "blanks bench only".
14. **The exit codes ignore some differences.**
    - Last-digit and explained differences exit 0.
    - A last-digit difference in an unchanged engine would mean results are not deterministic, and is not flagged.
15. **Two gaps in `reproduction_page`.**
    - The failing branch's wording ("every other run …") is untested.
    - A tool error aborts check-quick with no page.
16. **Untested.**
    - `explained()`;
    - the CLI;
    - code-hash invalidation;
    - `missing_private`;
    - the filtered refusal;
    - the picks copy and `output_folder`;
    - `_environment`'s seeds.
17. **`scatter_proximity` misses more than the Compton width.**
    - It ignores the elastic peak and the family's other lines: Br Kβ sits about 1.7 FWHM from the 14 keV Compton peak, but br_14keV comes out "far".
    - Blank calibration is `unknown`, although `calib_residual_kev` is given.
18. **Phase 1's items 7 and 20 are only partly done** (see above).
19. **Bare "scatter" in a run note.**
    - Where: runs.py line 162.
    - The note shows `scatter` as a subcommand name; quote it as code.

## From phase 2b (closing the reproduction gaps), second review, 2026-11-29

What phase 2b resolved from the phase 2 list:
- **resolved:** 3 (Larch recorded), 8 (a missing row is never explained), 14 (exit codes), 15 (page gaps);
- **partly:** 1, 2, 4, 7, 10, 16 (what is left is below).

Issues opened: 259 (the reader's degenerate fits below the detection limit; since fixed on main by #260) and 264
(the ×1.12 counting scale on the MCA path).

### Important

1. **The fitbench "reader" no longer matches the app's line fit.**
   - #260 added `fluorescence.credible_line` to `fit_line_series` (on by default). Fitbench's `p1` calls
     `peaks.fit_series` directly, without it.
   - The note and `READER_CHANGED` still describe issue 259 as open.
   - Change: a new method id with the check (or a `changed_since`), and reword the note and the reason.
2. **The slice still avoids the reader methods that moved.**
   - The one changed method in a slice is `window` (sixth-digit moves), so "no explained change above 50 %"
     says little.
   - The known large moves are in the reader's line fit on sliced blanks: −2.09 → 8.78, pull SD 0.69 → 20.8.
   - Change: prefer the reader's line fit as the changed method, or say on the page that large changes outside
     the slice are known (the note).
3. **The cache key still misses inputs.**
   - Missing:
     - `tests/synthetic/data/xrf_tables.json`;
     - `run.seed` (it goes in through the environment);
     - the build identity (a different build of the same numpy/scipy changes results below the detection limit);
     - lmfit, xraylib and the private bundle.
   - A failed probe becomes 'unknown', so different environments can share a key.
   - Change: hash data files and the seed, add build information, and never cache under 'unknown'.
4. **A listed engine is a permanent free pass.**
   - Where: `explained()`.
   - Any difference of any size in a `changed_since` engine is explained, so a future regression in the reader
     (ten runs) or in Larch (three runs) can never fail.
   - Change: re-baseline the changed engines' rows (rerun and commit them), or store a post-change baseline and
     compare against it.

### Minor

5. **Why line_shapes_line fails isn't on the page.**
   - Missing there: the field (PyMca pull_mean on one condition), its size (2e-6 relative) and the suspected
     cause (the order the tool averages parallel results in, not verified).
   - There is no "not deterministic" column.
   - Change: list the failing fields; make the tools' averaging order-independent (sort rows before scoring).
6. **The note's field counts don't match the runner's.**
   - The runner gives 72 for the shootout slice, not 84.
   - For the blanks it gives 608 including the false-signal fields.
   - Change: recount with `runner.compare` and state the rule.
7. **"A change of 0 %" is printed for a change of 1e-5.**
   - Where: `runner._percent`.
   - Change: use significant digits.
8. **A code in published text.**
   - "The F110 commits" appears in the note and in a `runs.py` comment: describe them instead.
   - From earlier phases: bare "scatter" in run ids on the page; "C69" in an `xrf_tune.py` comment.
9. **Slices can still be thin.**
   - blanks_options_run holds only reader methods, so its slice compares no unchanged engine; say so per run.
   - A run with fewer than 3 own conditions loses the non-leading condition silently.
   - The extra-blank index guard is still missing.
10. **The commit-date test is weak.**
    - It compares against the folder's first commit.
    - Change: use the last commit of the score files.
11. **Private runs are always skipped.**
    - Where: check-quick.
    - It skips them even where their files exist.
    - Change: decide with `missing_private(run)`.
12. **Untested.**
    - `missing_private`;
    - `rerun()` (the picks copy, `output_folder`);
    - `_environment`'s seeds;
    - `cache_key` with an 'unknown' fingerprint;
    - a slice on extra blanks;
    - whether the real quick slice includes a method that moved.
13. **Tool details are still hard-coded in the runner.**
    - QUICK_ENGINES, BLANK_DATA, PRIVATE_NEEDS and IMPORT_ROOTS; TUNE_BLANKS is copied in runs.py.
    - This is phase 2's item 9: a per-tool adapter.

## From phase 2c (clearing the important backlog), second review, 2026-11-29

What phase 2c resolved from the phase 2b list:
- **resolved:** 1, 2, 6, 7 and 12 (for the listed items);
- **partly:** 3, 4, 5, 8, 11 (what is left is below).

The second reruns of the PyMca slice (commit 63d20e9) went into two separate output folders, straight through
the tool, without the cache, so they were really fresh.

### Important

1. **The baselines took in every post-change number without a look.**
   - 2 558 fields moved by more than 50 % between the committed runs and their baselines: shootout_run 388,
     blanks_run 857, the excitation-scatter-model runs about 200 each, line_shapes_line 172.
   - Some are not below the detection limit. Examples from the synthetic shootout:
     - Ga beside Zn, the reader's Poisson fit: err_ratio 0.0155 → 0.693;
     - offset +0.02, fixed width + escapes removed: pull SD 1.28 → 5.93.
   - On a bare blank (6.1 keV blank b, Ti K) the false-signal SD went 15.2 → 2591.
   - The attribution to 15dd29c was bisected only on two blank conditions, so it may be incomplete.
   - **Before phase 3 trusts the baselines:**
     - write the committed-vs-baseline comparison (counts, the largest change, every move above 50 %) into
       baseline.json or a page;
     - bisect the synthetic shootout moves.
2. **A baseline can be remade over a regression.**
   - `make_baseline` overwrites the old baseline without comparing.
   - A dirty tree only warns, and baseline.json still names HEAD.
   - Change:
     - refuse to remake unless `changed_since` gained a newer commit (or `--force`, with the diff written);
     - refuse a dirty tree, or record "dirty".
3. **Baselines are bound to this machine without saying so.**
   - `compare()` never checks the environment in baseline.json against the current one, and no numpy build hash,
     CPU or BLAS information is stored.
   - Elsewhere (cloud, CI) the reader rows below the detection limit will "differ from the baseline" with no
     reason given.
   - Change: store the build hash, flag an environment difference on the page, and consider threadpoolctl
     information.

### Minor

4. **The "not deterministic" column is misnamed.**
   - It measures one unit apart in the last digit in an unchanged engine.
   - The PyMca case is not run-to-run randomness: two fresh reruns agree.
   - Rename it ("last digit, unchanged engine").
   - Leads for the PyMca drift since 2026-11-25: 99fe038 and 7e9e61e (PyMca code), 932fd34 (seeding).
5. **The page's summary sentence is wrong.**
   - `near` includes failing runs.
   - The sentence never says "matches its baseline".
6. **The commit miscounts.**
   - Commit 63d20e9 says 24 runs checked; the page lists 25.
7. **The '+credible' test checks the code against itself.**
   - It never compares with `fluorescence.fit_line_series`.
   - It does not pin the 26/11/13 counts quoted (they hold in the reader's environment).
   - Change:
     - compare `p1+credible` with `fit_line_series(..., strip_escapes=False)`;
     - pin the counts, or say they depend on the build.
8. **'+credible' matches the app only at the same noise setting.**
   - Fitbench passes the detector's noise (0.061 keV on blank E10-k); the app passes its noise preference
     (default 0.12).
   - Say so in the labels and the note.
   - Older difference: escapes stripped with the default scale in the app, with the detector's in fitbench.
9. **The cache key still has gaps.**
   - Not hashed: the private bundle (file list, sizes, modification times) and scipy's build.
   - Only literal .json/.csv names are caught.
10. **The private-runs change has no effect yet.**
    - check-quick still skips the real series even with its files present (its tool takes no slice).
    - Say so, or run it whole.
11. **No test covers the committed baselines.**
    - Change: test over RUNS that each baseline holds exactly `baseline_methods(run)` and covers the committed
      rows.
12. **The note's "What follows" is out of date.**
    - It still describes the "explained above 50 %" list; the check now uses baselines made at acc0890.
13. **Privacy and plain language.**
    - baseline.json keeps the full `sys.version` and the OS build; keep "3.12.16" and "Windows-11".
    - C66/C69 remain in `xrf_tune.py` comments.
    - Bare "scatter" remains in the run ids.
14. **Left for phases 3–7.**
    - No run uses a '+credible' id, so the app's real behaviour is unscored.
    - The tools' averaging-order fix was not done.
    - Phase 2b items 9, 10 and 13 are untouched (13 is the per-tool adapter).

## From phase 2d (baseline safety, the large moves bisected), second review, 2026-11-30

All five fixed on the same branch (the owner: "fix issues and then advance").

1. **A number appearing or vanishing was not counted as a move.** `relative_change` gives None when one side is
   blank, so 110 such fields were in no moves list. Fixed: counted apart (`number_appeared_or_vanished`) and
   listed in `moves.csv` as "number appeared" or "no number".
2. **"14 % to over 90 % failed" was wrong.** 13 of the 442 moved reader rows had fewer; one series of ten
   flipping (0 → 10 of 500) moved a pull mean by 360 %. Fixed in `READER_CHANGED` and the note.
3. **The numpy and scipy build hashes depended on the install folder** (conda writes the environment's paths
   into `show_config`). Fixed: path entries are dropped and the interpreter's prefix cut out before hashing
   (`no_paths`), so the same build hashes the same anywhere.
4. **The committed baselines' build hashes were filled in later**, not recorded at acc0890. Fixed: removed; a
   real remake records them.
5. **`versus_committed` took the methods from today's `changed_since`, not from the baseline.** Fixed: it uses
   the methods baseline.json names, as `compare()` does.

## From phase 3 (equal terms), first review, 2026-11-30: left for the next grid run

Items 1–13 of the first review were fixed in its one fix round.

14. **PyXRF `esc=1` refits the sum even when the fitted escape ratio clamps to 0**, so the nonlinear parameters
    can move a little for a reason other than the escape. Fix: keep the first fit when the ratio is 0. Not done
    in the fix round because the grid was running on that code; do it before the next grid run. Done: with the
    ratio at 0, `pyxrf_t` keeps the first fit's parameters, lines and matrix (no second `model_fit`), so its
    estimates equal `esc=0`'s; it runs in the second grid run (see the second review below).

## From phase 3 (equal terms), second review, 2026-11-30

Fixed in fitbench's own code (the tools stay as the grid ran them):
1. The false-signal threshold jumped as refusals rose (k = 0 fitted gave the best score, k = 1–2 the worst).
   Fixed in paired.py: fewer than 3 fitted are treated as none fitted, and the page says that refusing every
   blank scores well on false signal while detection power is not scored yet.
2. A grid variant with no results vanished from the page. Fixed: listed as "no results in the run"; the
   recommender-only options point to the catalog.
3. "Not recommended" marked a change when only its base was inappropriate. Fixed: marked by the variant.
4. XFNTR χ² ignored failed points. Fixed in paired.py: rescaled by the strong points with a finite result
   (series.csv); missing when none.
5. χ²'s SE assumed known errors. Fixed: the t² form with ν = repeats − 1, ideal ν/(ν − 2).
6. Robust pull SD missing on one side was "not scored". Fixed: the one-sided rule applies.
7–9, 11. Page wording: the bases' error, what each type actually judges, the series-length conditions, a
   glossary, relative units.
10. Tests that could not fail: the not-recommended mark, a variant turning no knob, an AST scan of the tuned
    tool functions for truth fields, the false-signal test.

Left for the next grid run (they change the grid's methods or the tools):
- 3b. Single spectrum is judged only against bases fitted with the series step: add one-factor changes from an
  each-spectrum base (`readereach:m=p1p3`, Larch `each=1`). **Done in the second grid run**
  (`grid_synthetic_2`, `grid_blanks_2`; fitbench.grid part 2, `EACH_BASE`): the reader's and Larch's changes
  from a base fitting each spectrum alone, Larch on the synthetic bench only (hours on the blanks). They are
  judged by every type, and the page labels them "…, from each spectrum fitted alone, …".
- 1b. `xrf_blanks.zero_score` should write the mean for k ≥ 1 and the SD for k ≥ 2. **Not done in the tool:**
  it would change the committed runs' `zero.csv` and break their reproduction. paired.py handles it (fewer
  than 3 fitted are treated as none fitted, item 1).
- 4b. `xrf_shootout.series_score` should divide χ² by the finite strong points. **Not done in the tool:** it
  would change the committed runs' `series_scores.csv` and break their reproduction. paired.py handles it
  (rescaled by the finite strong points from series.csv, item 4).
- First review item 14 (PyXRF esc=1 refit). **Done in the second grid run:** the tool keeps the first fit when
  the ratio clamps to 0, and the second run re-runs PyXRF's base and `esc=1` (fitbench.grid `RERUN`). paired.py
  pairs within one run only; where a change is paired on a condition in both runs, the second run's pair
  replaces the first's, and the page says so.

## From phase 4 (new contenders), second review, 2026-11-30

All to be fixed before phase 4's grid runs.

1. **Important.** On the real blanks, the ten times longer blank cannot be made in 12 of 48 cells (10·q > 1),
   and the refusal counted as a failure, so it read as "hinders". Fix: a variant that cannot be made from its
   input is "not run" there, with the reason, not a failure.
2. The per-replicate wrapper rebuilds the expected spectra per replicate in every stage (about an extra
   CPU-hour per synthetic run). Fix: split into replicates only when a template or Sherpa method is asked.
3. Sherpa W's nearest-channel background is off by the partner's channel-width ratio (up to 1.9 %). Fix: the
   stated ratio carries the width ratio; the docstring says the true box size.
4. An exposure below 1 on the real blanks crashed. Fix: refused with a reason.
5. The Sherpa environment's fingerprint left Sherpa out, and baselines record the fitting environment's.
   Fix: Sherpa in the fingerprint; the run's own environment recorded; the CLI docstring corrected.
6. Tests: the run_series and run_blank wrappers; W on a real partner; a Bayes check that could not fail.
7. "exposure x data" on the catalog: plain words.
8. Sherpa's W can never appear in "All engines side by side". Fix: show Sherpa's second base and its W beside
   the first.

## From phase 5 (experiment types), second review, 2026-11-30

All to be fixed before the types grid runs.

1. **Important.** A method that states no error failed every trend point. Fix: a failure is only a missing
   number; such series are fitted with equal weights for bias and precision, and only the pull is blank.
2. **Important.** The EXAFS pre-edge-zero fallback gave a narrow-range variant the truth's pre-edge on one side of
   a pair, and its χ over a shorter k range. Fix: the step is not scored for such a scan; χ only where the row
   covers k 3–10.
3. **Important.** The KS standard error (0.5/√replicates) was 2–6× too large, so calibration was never judged.
   Fix: bootstrap over replicates in xrf_detect (`ks_distance_se`).
4. **Important.** The Larch strict xfail passed for any cause. Fix: it checks the reason (within 5 % with no
   excitation scatter, not with it); the ratio range corrected.
5. k(E) interpolated between 9 beams leaves ±1.6 % for Larch, amplified by k². Fix: calibrate at every point's
   own beam.
6. `fit_exponential` returned an unconverged fit as valid. Fix: None unless converged; warnings silenced.
7. "The weights do not depend on the estimate" holds only where the stated error does not. Fix: the wording.
8. The XFNTR rerun's repeats were a copy of the grid's. Fix: taken from the grid's arguments, with a test that
   the rerun equals the committed grid rows.
9. The types runs are not reachable from `check`. Fix: say so plainly (they are made by `grid.types_command`).
10. The synthetic types runs feed XFNTR's pulls: say so in their experiments.
11. A per-point EXAFS assertion could not fail: replaced.
12. Plain words: the missing pulls message, the −inf threshold, the rate sections' side-by-side titles.

## From phase 6 (the hybrid recommender), second review, 2026-11-30

All to be fixed before the held-out runs.

1. **Important.** The reader could run almost nothing in the table (every time-series and XFNTR cell fell back
   with the noise unset); every XFNTR choice was a template fit, which needs a measured blank the reader does
   not have. Fix: a template fit is eligible only where a blank is stated; each reader cell ends with the best
   of the reader's own fits by the same rule.
2. **Important.** The error scale (the area method's own pull SD) was withheld unless another method was nearer
   honest. Fix: scale whenever the area method's pull SD is not honest.
3. **Important.** The pages and C87 scored the bench's recommender as if it were the reader's option. Fix: a
   reader-equivalent contestant (only the reader's fits, neighbours not stated, the noise gate) in the held-out
   runs; "lies between" dropped.
4. The Qz test called repeat scans an XFNTR curve: real repeat scans differ in Qz by more than its 3e-5. Fix:
   count distinct Qz levels above a step set by real XFNTR steps; the no-Q branch guarded.
5. A noise set before `noise_set` existed was read as unset. Fix: absent key means set when it differs from
   the default; the message says "not set", not "the default".
6. A fallback that raised ended the loop. Fix: each fit tried on its own; the failure recorded.
7. The detector axis was recognised with the assumed noise. Fix: unknown when the noise is not set.
8. Plain words: the command and notify name what ran; "unknown" not "not told"; plain labels for ids and
   levels; the tooltip says when the line check is off.
9. A stale Sherpa sentence on the recommender page.
10. Error scales rounded.
11. The tuning-half provenance of WIDER_ABOVE, OVERLAP_FWHM and BESIDE_FWHM; the calibration axis reads most
    real blanks as offset (stated on the page).
12. Tests: a window test running a chosen method through the committed table; the tuning-recognition file
    current; `mcaExperimentType`'s failure branch; `noise_set` unchanged by other options.

## Requested by the owner, 2026-11-30: recommendations for experiments, from the limits of every fit

Turn the bench's results into advice for planning measurements: what to record, and how much, so that the
fit's limits do not set the result. Each item is answered by a study on the bench, with its own page.

1. **When is a Qz-sweep blank on clean water needed for XFNTR?** For a 10 keV beam and a target sensitivity
   (say 1 % of the curve), for which elements' lines, or up to what energy below the excitation, does fitting
   without a measured blank miss the sensitivity?
   - Sweep the line energy under the excitation scatter (elastic and Compton at 10 keV) and the line's share of
     the box, on XFNTR curves.
   - Score the worst point and χ² of the curve shape, with and without a measured blank (the template fit and
     Sherpa's W), against the best fit without one.
   - Answer: a map of line energy (or distance from the Compton peak) × signal per point, with the region where
     the blank is needed for 1 % (and 0.5 %, 2 %) marked.
2. **How does the moving excitation line affect EXAFS in fluorescence?** As the incident energy rises across the
   scan, the elastic and Compton peaks move toward and past the line, and the signal-to-background falls at
   higher energies.
   - Extend the EXAFS bench across the targets and edge energies, and across beam offsets above the edge.
   - Score χ(k)'s noise and bias as a function of k for each method. The fits that hold the scatter at each
     point's beam are compared with those that do not.
   - Answer: the k range each method keeps usable, and which methods carry it furthest (Larch's failure as the
     Compton peak crosses Cu Kβ is one known case).
3. **The XFNTR calibration data set.** XFNTR needs a calibration where there is no surface enhancement and all
   the signal is from the element solvated in the bulk.
   - Add a bulk-only calibration curve to the synthetic XFNTR bench (synthetic.xfntr: bulk ions only).
   - Score how the calibration's own fit error propagates into the surface excess: the calibration and the
     sample fitted by the same and by different methods.
   - Answer: how long to count the calibration, for a given sensitivity of the surface excess.
4. **Extending the benchmark for XFNTR sensitivity and accuracy.**
   - XFNTR curves with known surface excess (the surface + bulk model of synthetic.xfntr), scored by the surface
     excess recovered and its honest error, not only the curve's shape.
   - Measured blanks along Qz (the template fit with a blank per Qz point, on the synthetic bench and, when
     contributed, on real water sweeps).
   - Per-point pulls (series_robust.csv) used to judge each method's error bars along the curve.
   - The detection limit of the surface excess: the smallest excess each method finds at 5 % false alarm.
   - Real data: a contributed clean-water Qz sweep at 10 keV would make items 1 and 4 real; record it in
     docs/DATA_NEEDS.md.

## From phase 6's held-out runs, 2026-11-30

1. The detection limit is scored differently on the two halves: the table by the types runs' detection scores,
   the held-out run by the grid's false signal. The recommender came last there. Fix: a types run on the
   held-out half, and score both halves the same way.
2. The trend runs' conditions carry no condition levels, so the time series has one table cell with every axis
   unknown. Fix: levels for the trend (and detect) condition names in `fitbench/levels.py`.
3. One single-spectrum cell's last reader fallback (`readereach:m=p1p3`) carries an error scale of 17: check
   whether that pull SD is real or a few degenerate series.

Status, 2026-11-30:

1. Code in place: `heldout_types_synthetic` and `heldout_types_blanks` (fitbench.grid.heldout_types_args, GRID_RUNS),
   each recommender id on its own type's series only (xrf_tune.tool_methods), its choices in each tool's
   recommend_log.csv; the page reads them in sections of their own beside the grid's. **The two runs are still to be
   made** (the commands are on recommender.md), and the grid's held-out runs again, since the table changed (items 2
   and 3).
2. Done: fitbench.levels.type_levels; the time series has a cell of its own (the real blanks' middling, far, tailed:
   12 conditions) beside the overall one, the detection limit too.
3. Done: degenerate fits on 6 of the 9 conditions (pull SDs 13 to 33) beside 1.5 to 1.9 on the other 3. The reader's
   fallback now skips a fit whose median pull SD is beyond 3 (or below 1/3): rules step 8, the pull bound.

## From the design studies (#276), second review, 2026-11-30

All to be fixed before the full runs.

1. **Important.** blank_need judged the blank fits from a noise-free blank, which removes exactly the error a
   real blank brings (Zn K 1000: 0.02 % noise-free against 7.9 % in the repeats). Fix: blank methods are decided
   by their repeats, sized with the blank's variance; a test that no blank method is decided by an exact blank.
2. **Important.** The Bayesian fit's capped repeats left it undecided, which made the whole no-blank group
   undecided where the reader's fits miss. Fix: a group verdict from the methods that can be decided, an
   undecided capped method left out and named; the design target stated per target.
3. **Important.** A refusal (no number) counted as a miss without saying so. Fix: such cells counted and named,
   and the answer says the target is on the systematic error (bias after one free scale), noise not included.
4. One definition of "worst after one free scale" for the noise-free fit and the repeats (the design weights).
5. surface_excess: the error-form check compares the slope with 1/k; the background variance per point from a
   model, not the point's own error; docstrings corrected.
6. The probit crossing pushed high by clipped levels: one weighted probit line through the unclipped levels.
7. The calibration length: Γ = 0 an anchor in fixed mode; the SD ratio's bootstrap SE, its upper bound ≤ 1.10.
8. Tests that could not fail: q per point, `repeats_for`, the exact blank inside the noise-free context.
9. EXAFS page: the Compton shift range from the Kβ crossings, the Kα ones apart.
