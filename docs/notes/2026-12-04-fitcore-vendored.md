# lss_core/fitcore: the fit code vendored from xrf-fitbench

**Date:** 2026-12-04. **Asked by:** the owner (`docs/notes/2026-12-04-fit-code-moves-to-fitbench.md`; "Continue
with the fitbench transition work"). **How it is known:** done and tested: xrf-fitbench PR #16 (its quick suite:
1044 passed, 2 xfailed) and #447 here (`tests/test_fitcore_pin.py` and the fit modules' tests). The reasons below
were read from the code.

## What is now true

- **`lss_core/fitcore/` is xrf-fitbench's `fitcore/` at a pinned commit** (`lss_core/fitcore/PINNED.md`; the
  first sync is xrf-fitbench 8c64d7f, the head of its PR #16). It holds `peaks`, `fluorescence`, `xrf_conditions`,
  `xrf_lines`, `mca_checks`, `xrf_pymca`, `confidence` and `data/fit_rules.json`.
  - `tests/tools/sync_fitcore.py <xrf-fitbench checkout> --rev <commit>` copies them and rewrites the page.
  - `tests/test_fitcore_pin.py` fails when a file there is edited here.
- **The first sync is a pure move.** The files are the reader's own of 6a92346c, with two changes:
  - their imports, which now go through `_deps.py`;
  - `experiment.ref_centre`, which moved into `fluorescence` (`experiment` re-exports it).

  No output number changes, so there is no `OUTPUT_DECISIONS` row.
- **Three modules stay mastered in the reader:** `errors.py` (the reduction's error model, behind the legacy
  export fixtures, rule 3), `absorbers.py` (the foils, for reflectivity and GID) and `progress.py` (progress and
  Cancel everywhere).
  - The owner chose this on 2026-12-04, over the first plan that had fitbench own them: "Keep them in the reader".
  - fitcore reaches them only through `lss_core/fitcore/_deps.py`, the reader's own file, which is never synced.
  - xrf-fitbench's `_deps.py` imports a pinned copy of the three (its `reader_core/`).
- **The old names stay as aliases:** `lss_core/peaks.py` and the six others. Each one replaces itself in
  `sys.modules` with the vendored module, so it is the same module, not a copy.
  - The reason: saved workbook recipes contain `from lss_core import peaks`, and the live remake runs them. So
    do users' scripts (`docs/SCRIPTING.md`).
  - The reader's own code imports `lss_core.fitcore.<module>` (a test holds it to that).
  - New recipes are written with the new name.
  - The built app bundles the aliases as hidden imports.

## Not done yet

- The reader's frozen copy of fitbench is still here. That means `fitbench/`, the copied engines in
  `tests/tools/xrf_*.py`, `mca_scatter.py` and `mca_fit_gauntlet.py`, and `tests/test_fitbench_*`, `test_xrf_*`
  and `test_mca_scatter.py`.
  - The reader's own fit tests (`test_fluorescence_*`, `test_mca_fit_gauntlet`) import some of those engines
    (`xrf_blanks`, `xrf_shootout`, `mca_fit_gauntlet`, `xrf_recommend`).
  - So removing the copy means moving those tests to xrf-fitbench first. That is the next piece of #447.
- xrf-fitbench#15: the bench's own versions of the reader's fit, and its committed pages, still follow the reader
  of 2026-12-02.
