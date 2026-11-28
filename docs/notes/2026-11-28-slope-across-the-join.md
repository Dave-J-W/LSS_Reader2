# A slope change across a join flags dynamics at Qz 0.05–0.25 and the biggest high-Qz steps; misses above 0.25 grow with photon dose

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "Some slow joins
  are probably influenced by sample dynamics and higher Qz joins by sample beam-induced damage. The giveaway is
  a markedly different slope across the join."
- **Answer** (steady joins of the later beamtimes):
  - **The test:** both scans' overlap fitted together in ln R, with a shared curvature and a slope change for
    the later scan; flagged when |z_slope| ≥ 3.
  - **Dynamics, Qz 0.05–0.25** (foil joins, 335; the clean test has only 29):
    - slope changes appear with time: 2 % under a minute apart, 22 % at 1–2 minutes;
    - their sign is balanced;
    - the 30 flagged joins miss 23 %, the 305 unflagged 3 %, and those need no extra error.
  - **Damage, above Qz 0.25** (same absorber, truth exactly 1, 103 joins):
    - **the flagged 16 % carry the biggest steps:** median 14 % against 3.5 %. The joint fit already inflates
      their error, so they miss no more often.
    - **misses grow with the photon dose given before the join** (counting time × foil transmission): 20 →
      52 → 56 % by tercile. That holds given Qz (partial r 0.26, p 0.009) and within runs.
    - **the flagged slopes are mostly flatter (13 of 16)**, while on foil joins they are steeper (18 of 20).
      So this is not simple roughening, and part may come from the beam.
    - **most of the high-Qz step error has no slope giveaway:** the unflagged joins still need 5.5 %.
- **How it is known:** a run on 29 private files (`sample_data/private/xr/scripts/split17e*.py`). Study:
  `docs/studies/excess_remedy_real/slopes/summary.md` (E1, E2).
- **Numbers that changed:** none.
