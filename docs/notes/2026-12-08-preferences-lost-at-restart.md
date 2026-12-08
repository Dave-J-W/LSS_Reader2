# Five preferences were lost at every restart

- **Date, who:** 2026-12-08, GUI manager (found while doing #465 plan 3, spec C2)
- **Answer:** `lss_core.preferences.save()` writes, and `load()` reads, only the keys of `DEFAULTS`. The window set
  `timeline_dose`, `timeline_env`, `burn_estimator_2026_11_28` and `export_legacy`, and read `gid_background_patch`,
  without those keys being there, so each held for one session. The spec (2026-12-05) named four; `export_legacy`
  came with #372 on 2026-12-07. Four are in `DEFAULTS` now; `timeline_env` is in the new `OPTIONAL` table, because
  its absence ("nothing chosen") differs from `''` ("Environment: none", chosen; #477).
- **How it is known:** reading, then the test `tests/test_preferences_kept.py`, which finds every key the program
  writes or reads in its source and fails on one that is not kept (red before the fix with these five, green after).
- **Numbers that changed** (rule 1): the GID burn readings after a restart, for a user who chose 'stretched'; the
  `OUTPUT_DECISIONS` row of 2026-12-08.
