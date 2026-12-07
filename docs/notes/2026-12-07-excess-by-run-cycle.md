# No private beamtime is from before the December 2025 upgrade; X differs by beamtime, with no steady drift

- **Date, who:** 2026-12-07, gidder (#504, addendum A9)
- **Answer:**
  - All 18 private beamtimes are on or after 2025-12-01, so "before against after the upgrade" can't be
    split from these data. It needs a beamtime from before that date.
  - By run cycle, model (c)'s X is 0.312 % in 2025-3 (1 beamtime), 0.184 % in 2026-1 (3), 0.082 % in 2026-2
    (5) and 0.070 % in 2026-3a (8). The beamtimes within a cycle differ beyond counting.
  - The cycle grouping does a little better than random groupings of whole beamtimes (p 0.02–0.03). Three of
    the first four beamtimes are high, which is what the grouping picks up (read after looking). X shows no
    steady drift with time (Spearman ρ −0.038).
  - The calibrated counting scale, model (c)'s s over its replays, is 1.082 pooled (truth M; 1.067 under S),
    0.946 to 1.097 by cycle. Model (a)'s scale (1.134 pooled) takes up X.
  - B079d, C113's quiet reference, is 2026-3b: 30 keV, another detector arm and monitor gain, with no C112
    run.
  - No output number changes. Whether the setup or the sample's height carries the spread is #507.
- **How it is known:** run. `docs/studies/excess_scatter/by_cycle/summary.md` and C130, made by the private
  `x504_*.py` scripts and `tests/tools/excess_by_cycle.py`.
