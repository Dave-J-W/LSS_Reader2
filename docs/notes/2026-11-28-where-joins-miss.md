# Real joins miss across slit changes and above Qz 0.25, not at foils or first points (DATA_NEEDS 17c)

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "Keep digging
  in your lane of 17 a b c".
- **Answer:**
  - **Slit changes.** On 1433 real joins from the later beamtimes, those across a slit change miss their
    truth (beyond 3 errors) 36 % of the time, against 10 % otherwise. Here the foil truth is wrong, not the
    join: with the same absorber and a slit moved, the median step is 14 %.
  - **The reader's foil prior already refuses these.** `patching.prior_mask` requires the monitor ratio
    within 3 %, and every one of the 594 slit moves broke that test.
  - **The foil values are right.** Leave-one-run-out corrections do not reduce the misses (3.9 → 4.9 %). One
    run's steady foil joins sit +14 % off (5 joins).
  - **Steady joins** (no slit move, monitor ratio within 3 %):
    - honest below Qz 0.05, and at 0.05–0.25 when the overlap points are under a minute apart;
    - at 0.05–0.25 with the overlap points a minute or more apart: 15 % miss, extra step error 0.8 % (68 %
      level) / 5.5 % (95 % level);
    - above 0.25: 31 % miss. Same-absorber joins there (truth exactly 1) differ by a median of 4.8 %; the
      extra step error is 5.6 % [3.6, 8.5] at the 68 % level and 12 % at 95 %, against a stated 1.8 %.
  - **The first point after the scan boundary is not off.**
  - **Height scans between joined scans** are too rare (9 joins) to judge.
  - **The vibration months' steady joins** are like the later ones (12 % against 10 %).
- **For error bars:**
  - within a scan, σ × 1.12 (17a);
  - between scans, a join-level step term of about 1 % at 0.05–0.25 (a minute or more apart) and about 6 %
    above 0.25, not Gaussian;
  - none at low Qz.
- **How it is known:** a run on 29 private files (`sample_data/private/xr/scripts/split17c*.py`). Study:
  `docs/studies/excess_remedy_real/joins/summary.md`.
- **Numbers that changed:** none.
