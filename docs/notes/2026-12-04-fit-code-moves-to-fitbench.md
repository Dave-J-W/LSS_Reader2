# The fit code moves to xrf-fitbench; the reader vendors it

**Date:** 2026-12-04. **Asked by:** the owner, to main man. **How it is known:** the owner's decision (menus
answered in main man's session); the module list and their imports were read from `main` at d970209e.

## The question

The owner: "I'm finding it difficult to keep track of what is going on with fitting algorithms here. We need
to vendor peak fitting algorithms from fitbench (put our best stuff in there first, then maintain it in that
repo)."

Until now the copies ran in opposite directions:
- LSS_Reader2 was the master of the fit code, and xrf-fitbench carried a pinned copy in `reader_core/`. That
  copy was last synced on 2026-12-01 (reader b2852070), 13 fit commits ago.
- The reader also carried a frozen copy of the whole fitbench package (`fitbench/`, `tests/test_fitbench_*`,
  `pytest -m fitbench`).

## The decision

- **xrf-fitbench becomes the master of the fit code**, in a package of its own (`fitcore/`). First it takes
  the reader's current best code (`main`), then all later fit work is done and maintained there, with the
  bench's evidence.
- **What moves** (the owner chose all the MCA/XRF fitting files, not only the five already pinned):
  `peaks.py`, `fluorescence.py`, `xrf_conditions.py`, `absorbers.py`, `errors.py`, `xrf_lines.py`,
  `mca_checks.py`, `xrf_pymca.py`. They import only `progress.py` and `confidence.py` from the reader, which
  have no dependencies of their own and go with them. One lazy import must be cut:
  `fluorescence.py` reaches into `experiment.ref_centre`.
  - `peaks.py` is also used outside XRF (the burn, pinhole GID, dynamics), so those fits are maintained in
    fitbench too.
- **The reader vendors it as a subpackage, `lss_core/fitcore/`** (the owner's choice over keeping the old
  paths). Every importer changes to `lss_core.fitcore.<module>`. A sync script copies the files as they are
  at a fitbench commit and writes a pin page. A test fails when a vendored file is edited in the reader, so a
  fit change is made in fitbench and arrives by a sync. A sync that changes output numbers gets its
  `OUTPUT_DECISIONS` row in the reader (rule 1). `fit_rules.json` comes over the same way.
- **The reader's frozen copy of fitbench is removed**: `fitbench/`, the `test_fitbench_*` tests and the
  `fitbench` marker. Fitbench's own CI tests it. #417 measured it at about 10 % of the quick suite's CPU time.
- **Who:** gidder and the supervisor do it, and the supervisor manages it. Main man isn't restricted from
  helping. The work is xrf-fitbench#14 (fitbench's side) and #447 (the reader's side).

## What it changes now

- Open fit work in the reader moves to fitbench once `fitcore/` exists (#446's candidate, #421, #419, #441).
  #446's uncommitted candidate is posted on its issue.
- Until the first sync lands, fixes to the reader's fit code go on `main` as before and must also reach
  `fitcore/` before the flip, or they are lost.
