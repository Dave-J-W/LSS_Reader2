# Fit lines always gives a number, flagged; the escape default waits for the bench

- **Date, who:** 2026-12-02, the owner in chat to main man, on gidder's #357 measurements.
- **Answer:**
  1. **Fit lines always gives a number.** Every spectrum gets a signed area and its Poisson error. The old
     refusal reasons (#259's credible check, the sum's fit at a bound) and the 95 % Feldman–Cousins interval
     (`fluorescence.line_limits`, #261) are given beside it as flags, never in its place. This confirms what
     gidder relayed ("Refusal is not an option for fitting!", 2026-12-01).
  2. **Who builds it:** gidder benches its never-refuse design first (fitbench engine `reader_ladder`, refusals
     scored as failures; the 10 keV grid, held-out cells, real water Qz sweeps). It then sends it to
     `lss_core` as a `claude/local-data-*` pull request, which main man reviews and merges.
  3. **The escape default (`strip_escapes='auto'`):** decided after the bench. The owner asked how it does at
     10 keV:
     - 'auto' never fits there (the gate stays closed, the escape at most 0.62 × the box's median), so it is
       the strip exactly;
     - a forced 'fit' is worse there (Cu K mean |pull mean| 0.82 → 1.25; Zn K limits' coverage 0.918 → 0.793;
       `docs/studies/xrf_escape_limits/summary.txt`).
- **How it is known:** the owner's answers in chat; the 10 keV numbers from the run of
  `docs/notes/2026-12-02-escape-fit-and-limits.md`.
- **Numbers that changed:** none yet. The never-refuse fit will change `_flu.txt` where it now holds NaN. Its
  OUTPUT_DECISIONS row goes with its pull request.
