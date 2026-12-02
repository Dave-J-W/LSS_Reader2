# Fitbench is split into its own private repository, Dave-J-W/xrf-fitbench

- **Date:** 2026-12-01
- **Topic:** fitbench phase 7 (PR #324). The owner, 2026-12-01: "Yes, create it".
- **How it is known:** done and checked.
  - The split was made from LSS_Reader2 commit `b285207` (branch `claude/local-data-fitbench-split`) with the
    procedure in `fitbench/split/README.md`: `git filter-repo` with `fitbench/split/paths.txt`, then
    `fitbench/split/rewrite.py`. The folder was `split/` at the root when the split was made; it moved to
    `fitbench/split/` afterwards (#324).
  - The new repository's `main` starts at `ede0b76`, with 231 commits: 230 extracted, with their history, plus
    one rewrite commit.

## What it holds

- **The layout:**
  - `fitbench/`;
  - `engines/` (the `tests/tools/xrf_*` tools);
  - `synthetic/`;
  - `reader_core/` (a pinned copy of the reader modules the bench uses, `PINNED.md`; LSS_Reader2 stays their
    master, and `scripts/sync_reader_core.py` refreshes the copy);
  - `data/` (the public clean blanks);
  - `docs/` (the studies, spec, plans, notes);
  - `tests/`.
- **Checks before the push:**
  - in the reader venv, 611 tests pass and 27 skip (the engine tests and the reader-parity tests);
  - a grid smoke ran in the fitting environment;
  - `scan_tree.py` was clean on HEAD and on all 1 296 blobs of the history;
  - only noreply identities appear (the account's, `noreply@anthropic.com`, `noreply@github.com`).
- **Private data:** none. The private real-series run keeps its entry, marked private; its data stay on the owner's
  PC.

## What follows

- **`xrf-fitbench` is the master of fitbench from now on** (#324): fitbench changes only there, and LSS_Reader2's
  `fitbench/` and `tests/tools/xrf_*` stay frozen until they are thinned to wrappers.
- **LSS_Reader2 still holds fitbench unchanged.** Thinning it to wrappers is a later step, once the split is
  settled.
- **Changes to the reader's fits** come to the bench by syncing `reader_core`, so the pin test fails until they
  are synced. The rule table goes the other way: from fitbench to `lss_core/data/fit_rules.json` here.
- **Still to come in the new repository:** CI on pull requests, the contribution checks in CI, and a self-hosted
  runner. The runner needs the owner's go to register on a machine.
