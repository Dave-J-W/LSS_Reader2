# Joins across a slit change: harmless with Monc following, off by tens of per cent in the P29 runs

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "What about slit
  changes? Partition along slit change for all these".
- **Answer** (1433 real joins, 14 later beamtimes; `docs/studies/excess_remedy_real/slits/`):
  - **The slit moves:** S1 opened by 0.02–0.05 mm per blade in 311 joins, and S1 with S4 (+1.5 mm) in 280.
    S1 closed in only 3.
  - **Qz 0.05–0.25:**
    - S1 alone is nearly harmless (12 % miss, needing 0.65 % extra error);
    - S1 with S4 biases the step by −1.3 % (31 % miss, 3.1 % extra error), following the monitor ratio.
  - **Above Qz 0.25:** an S1 opening leaves a one-sided step. The later scan reads 18 % too bright (median,
    same absorber), with 69 % of joins missing.
  - **By run:** in 4 of the 14 beamtimes the slit-change steps are −33 to −45 % and equal the logarithm of
    the Monc/Monp change (Monc/Monp rose about 1.4×). In the others they stay within a few per cent (1.8–1.9×).
    The 4 runs are P29's configuration, where Monc misses part of the added beam.
  - **The slope test hardly flags these joins:** the fault is a level step, not a shape change.
- **Consequences:**
  - The free join factor is right across slit changes, and the reader's foil-prior guard already refuses
    them.
  - `between_scans=True` (fitted on steady joins) does not cover P29 and should not be widened to.
  - A per-run check of slit-moved joins against the Monc/Monp change would catch the fault (not built).
- **How it is known:** a run on 29 private files (`sample_data/private/xr/scripts/split17f_slits.py`); named runs
  only in private figures.
- **Numbers that changed:** none.
