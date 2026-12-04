# A faint reflectivity point's error bar: one count added per box below 3 background counts per box

- **Date, who:** 2026-12-04, main man (#448 item 3, asked by the owner).
- **The owner's words:**
  - "the background is often high on faint signal points, that's the nature of the experiment";
  - then "implement obvious improvements to handling these special cases in reader; threshold the background and
    use the best method for it ... Don't study this to death, just establish ranges for using each error model.
    commit your figures, since they justify a decision to spend less time on this problem."
- **Answer:**
  - The owner is right: on 19 private runs, 95.5 % of 397 faint points have 5 or more background counts per box.
  - Today's error bar is honest from about 3 counts per box.
  - Below 3 counts per box, the reader now adds one count to each box's counting error. So a dark point is never
    written with σ 0, and the worst coverage is 65–69 % at every background.
  - The Feldman–Cousins intervals are ranges, not one error bar, and no limits file is written. Proposal 1 of #448
    (a `_ref_limits.txt`) is set aside.
  - Open: 85 points in two private series have all three boxes empty while their neighbours hold tens of thousands
    of counts. 83 of their frames hold counts elsewhere, a median of 45 lit pixels, so the spot was not in the
    boxes. The cause has not been checked.
- **How it is known:**
  - run `python tests/tools/ref_low_counts.py` (synthetic, 4000 repeats per case);
  - run `python tests/tools/ref_low_counts_real.py` (private runs, the owner's PC);
  - tests `tests/test_error_budget.py::test_a_dark_point_gets_one_count_per_box_never_sigma_zero` and the three
    after it;
  - the study: `docs/studies/ref_low_counts/summary.md`.
- **Numbers that changed:** the `OUTPUT_DECISIONS` row of 2026-12-04 (#448).
  - On NX school, none.
  - On the private runs, 5.4 % of points change, by a median of 0.002 %; 17 points change by more than 10 %.
