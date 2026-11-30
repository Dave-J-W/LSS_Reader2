# The recommender's ×17 error scale came from degenerate fits: the reader's fallback now has a pull bound

- **Date, who:** 2026-11-30, local data session (fitbench backlog, phase 6's held-out runs, item 3)
- **Answer:** the single-spectrum cell with tails (9 tuning conditions) ended with the reader's
  `readereach:m=p1p3` at an error scale of 17.25, its median pull SD. On 6 of the 9 conditions (hard, hard_low,
  tail_3pc, escape_x3, hard_shells, measured) that fit fails on 45-50 % of spectra and the rest are degenerate
  (issue 259: median pulls -3 to -11, pull SDs 13 to 33); on the other 3 (hard_11keV, hard_14keV, measured_12keV)
  its pull SD is 1.5 to 1.9. So the scale is real for the median but brittle: it would make the healthy spectra's
  errors about 10 times too large. The rule's step 8 now leaves out of the reader's last fallback any fit whose median
  pull SD is above 3 or below 1/3 (`fitbench.rules.MAX_PULL_SD`), before the failure gate.
- **How it is known:** the committed grid runs' scores (`grid_synthetic_2`, robust.csv); tests
  `test_fitbench_rules.py::test_the_x17_scale_is_gone_from_the_committed_table` and
  `::test_the_readers_fallback_skips_a_fit_beyond_the_pull_bound`.
- **Numbers that changed:** that cell's reader fallback `readereach:m=p1p3` × 17.25 → `readereach:m=p1p2p3` × 1.069
  (with the detector's noise set; without it none, and the reader ends with its default). The `OUTPUT_DECISIONS` row
  of 2026-11-30 on the recommender's rule table.
