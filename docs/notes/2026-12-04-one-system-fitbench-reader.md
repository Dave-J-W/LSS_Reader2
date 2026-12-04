# Fitbench and the reader as one system: the reader's table copy synced, one error scale per method in a cell

- **Date, who:** 2026-12-04, perf session, asked by the owner: "Keep things consistent between fitbench and reader,
  it's really one system in two repos."
- **Answer:**
  - **The reader's copy of the rule table was the table of 2026-11-30**, in both repositories: xrf-fitbench#18
    rebuilt the bench's table but kept the copy until a sync. xrf-fitbench now rebuilds the copy from its
    `rules.json`, and a test there holds the two equal to the byte. This sync brings it here, pinned with the rest
    of `lss_core/fitcore/` (`tests/test_fitcore_pin.py`).
  - **A table fallback's errors went out unscaled,** while the same method had its scale as the area method or as
    the reader's last fallback. Now each fallback carries its own scale, by the same rule (`fallback_scales`).
    A method's scale in a cell is one, whatever its place: invariant I50.
  - **The chain from the bench's rows to the table the reader ships is held at every link**, and so is the
    reader's `errors`, `absorbers` and `progress` going the other way. Each link and its test are listed in
    xrf-fitbench's `docs/notes/2026-12-04-one-system-fallback-scales.md`.
  - **`test_the_lookup_is_the_benchs` now compares the two lookups on the shipped copy.** The frozen copy of the
    bench here still holds the table of 2026-11-30, and #447's step 2 removes it. The master holds the test on its
    committed table, with the fallbacks and their scales.
- **How it is known:**
  - Tests: `test_fluorescence_recommended.py` (`test_a_table_fallback_carries_its_own_error_scale`,
    `test_a_methods_scale_in_a_cell_is_the_same_whatever_its_place`, `test_the_lookup_is_the_benchs`).
  - Measured: the fits the reader tries and their scales, on both copies, for every cell and both noise settings.
  - The held-out half run again in xrf-fitbench (`docs/studies/fitbench/recommender.md` there; C110). The bench's
    single-spectrum |pull SD − 1| went from 0.135 to 0.097. The reader's option, on the reader's code since
    #407, now gives every held-out spectrum a number.
- **Numbers that changed:** one cell, single spectrum "high counts, far, tailed, stable":
  `readereach:m=p1p3`'s errors × 1 → × 1.5. The `OUTPUT_DECISIONS` row of 2026-12-04 has the details.
