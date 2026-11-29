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
