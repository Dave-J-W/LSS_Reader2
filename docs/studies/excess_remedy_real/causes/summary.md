# Why steady joins miss: the owner's two causes, checked (DATA_NEEDS 17c, part 2)

*Reflection guy (data session on the owner's PC), 2026-11-28. The owner: "With no slit move and steady monitor,
I can think of two reasons why error is higher in joins … 1 is signal to background and weak counting on the
tail end of the first scan in the join. 2 is some kind of systematic error on the second scan from moving the
sample back up and changing the angle of the incident beam."*

- **Data:** the 825 steady joins of `../joins/` (no slit moved, Monc/Monp within 3 %), at 10 keV, from 14 later
  beamtimes. Truth is the calibrated foils, or exactly 1 for the same absorber.
- **Added for each join:**
  - signal, background and counts of both scans' overlap points;
  - the reflected spot's row (the reader's `detector_qoff.reflection_row`, F42 and C72) and its column, in the
    later scan against the earlier one at the same Qz.
- **Privacy:** pooled numbers only. The generator is private (`sample_data/private/xr/scripts/split17d.py`,
  `split17d_all.py`, `split17d_publish.py`).

**1. Weak signal and background on the earlier scan: yes above Qz 0.25, but only part of it.**
- **Below Qz 0.25 it cannot be the cause.** Every join there has S/B ≥ 10 (median 719), yet 8 % of them miss.
- **Above 0.25 the step error grows as the signal weakens.**
  - With S/B < 1 on the earlier scan's overlap points, the median step error is 9.9 %, against 3.2–3.7 % at
    S/B ≥ 1.
  - The extra error needed to make them honest falls from 9.1 % (S/B < 1) to 5.6 % (1–3) and 4.8 % (≥ 3).
  - So weak signal adds error beyond the counting error, consistent with a background estimate that wanders
    (the background share tracks the step error, Spearman 0.34).
- **But a floor of about 5 % stays where the signal is strong.**
  - At S/B ≥ 3 the stated error is 0.7 %, yet the step still misses by 3.2 % (median), and 61 % of those
    joins miss.
  - That part is not counting.
- **No consistent sign.** The signed step error does not follow S/B (Spearman −0.09), so the background is
  not simply over- or under-subtracted in one direction.
- **The later scan is just as weak.** Above 0.25 the median S/B is 1.7 on both sides, so "the tail of the
  first scan" is no weaker than the start of the second.

**2. A shift of the later scan from moving the sample and setting the angle again: the spot moves, and those
joins miss, but not through the angle's effect on Qz.**
- **The spot moves between scans.** At the same Qz, the reflected row in the later scan sits a median of
  0.010 px (0.05–0.25) and 0.041 px (≥ 0.25) from the earlier scan's, measured to 0.002 and 0.009 px. The
  column moves more (0.05–0.3 px).
- **Joins whose spot moved more miss more:**
  - 0.05–0.25, a minute or more apart: 6 % miss with the row within 0.005 px, 11 % at 0.005–0.02, 23 % beyond
    0.02. By column: 10 %, 22 %, 29 %.
  - Under a minute apart, almost nothing misses whatever the shift (0–2 %).
  - Above 0.25 the step error grows with the row shift (Spearman 0.35, p 6 × 10⁻⁶). This holds at S/B ≥ 1
    too (0.21, p 0.03), so it is not just noisy rows on weak spots.
- **The angle change is far too small to cause the step.** The Qz change implied by the row shift moves R
  (R ∝ Qz⁻⁴) by a median of 0.13 % (0.05–0.25) and 0.12 % (≥ 0.25), against measured step errors of 0.66 % and
  4.7 %. Its sign does not predict the step's sign (Spearman 0.03 and 0.13).
- **So the moving spot is a marker, not the mechanism.** Something changes between the scans, and it moves
  the reflection on the detector by a few hundredths of a pixel. It also changes the reflected intensity by
  0.5–5 %, far more than the Qz offset can. The owner's "moving the sample back up" fits; so would a change of
  where the beam lands on a curved surface, or of the beam itself. These data cannot tell those apart.
- **The shifts grow with time between the scans** (Spearman 0.31 for the row, 0.53 for the column, at
  0.05–0.25), so the spot shift and the minutes are two views of the same change.

**What this means.**
- **The between-scan step error (`between_scans=True`) stays the right tool.** Neither cause can be corrected
  from the data:
  - the angle part is too small to matter;
  - the weak-signal part is real above 0.25, but it rides on a floor of about 5 % that is not counting.
- **What could be added later** (not built; for the owner):
  - a per-join step error from the measured spot shift, larger where the spot moved;
  - a larger step error where S/B < 1 above Qz 0.25.

| file | what |
|---|---|
| `D1_two_causes.png` | 1: step error, stated error and needed extra by S/B (Qz ≥ 0.25); 2a, 2b: miss share by row and column shift; 2c: measured step against the step the angle change predicts |
| `causes.csv` | miss share and step errors by S/B, counts, row shift and column shift, per Qz class |
| `shifts.csv` | the miss share by shift, Qz class and minutes (panels 2a, 2b) |
| `numbers.json` | all of it, the Spearman correlations, and the magnitudes |

**Definitions.**
- **S/B:** net signal over the mean of the two background boxes, median over the earlier scan's overlap points.
- **Row shift:** the later scan's reflected row minus the earlier scan's, at the same Qz (interpolated in the
  earlier scan), median over the overlap. The row fit's bias on a spot of σ 0.35 px is up to ±0.02 px
  (synthetic check).
- **Predicted step:** −4 δQz / Qz, with δQz = (4π/λ) cos α · Δrow · pixel / distance (the incident reading of
  `detector_qoff`).
