# Why steady joins miss: the owner's two causes, checked (DATA_NEEDS 17c, part 2)

*Reflection guy (data session on the owner's PC), 2026-11-28. The owner: "With no slit move and steady monitor,
I can think of two reasons why error is higher in joins … 1 is signal to background and weak counting on the
tail end of the first scan in the join. 2 is some kind of systematic error on the second scan from moving the
sample back up and changing the angle of the incident beam."*

- **Data:** the steady joins of `../joins/` (no slit moved, Monc/Monp within 3 %), at 10 keV, from the later
  beamtimes.
- **The two kinds of truth are kept apart:**
  - **D1**, the clean test: the same absorber on both scans, truth exactly 1 (153 joins, 10 beamtimes);
  - **D2**, the weaker test: across an absorber change, truth the foils' step (672 joins, 14 beamtimes;
    `../joins/summary.md` says how certain the foils are).
- **Added for each join:**
  - signal, background and counts of both scans' overlap points;
  - the reflected spot's row (the reader's `detector_qoff.reflection_row`, F42 and C72) and its column, in the
    later scan against the earlier one at the same Qz.
- **Privacy:** pooled numbers only. The generator is private (`sample_data/private/xr/scripts/split17d.py`,
  `split17d_all.py`, `split17d_publish.py`; `TRUTH=same` or `TRUTH=foils`).

## 1. Weak signal and background on the earlier scan: yes above Qz 0.25, on both tests

- **Same absorber (D1, panel 1):** above Qz 0.25 the extra error needed falls as the earlier scan's S/B
  rises:

  | S/B | joins | extra error needed | median step error |
  |---|---|---|---|
  | < 1 | 54 | 8.6 % | 10.1 % |
  | 1–3 | 37 | 5.6 % | 3.2 % |
  | ≥ 3 | 33 | 4.8 % | 3.2 % |

  - The background's share follows the step error (Spearman 0.42, p 10⁻⁶).
  - So weak signal adds error beyond the counting error.
  - But a floor of about 5 % stays where the signal is strong. At S/B ≥ 3 the stated error is 0.7 %, and
    61 % of those joins still miss.
- **Across an absorber change (D2):** the same direction (11.8 % at S/B < 1 against 5.6 % at 1–3), on only
  44 joins above 0.25.
- **Below Qz 0.25 it cannot be the cause:** every join there has S/B ≥ 10 (median 248 for the same
  absorber, 1767 across a change).
- **No consistent sign:** the step error's sign does not follow S/B.

## 2. A shift of the later scan from moving the sample and setting the angle again: the angle is ruled out; the moving spot is a weak marker on the clean test

- **The angle change is far too small** (panel 2c, on both tests). The Qz change implied by the row shift
  moves R (R ∝ Qz⁻⁴) by a median of 0.14 % (same absorber, above 0.25) and 0.05 % (foils), against measured
  step errors of 4.7 % and 4.5 %. Its sign does not predict the step's sign. So an error in the incidence
  angle is not what makes the step.
- **The spot does move between scans:** a few hundredths of a pixel in row (measured to 0.002–0.009 px), and
  more in column.
- **On the clean test (D1) the moving spot is only a weak marker:**
  - Above 0.25 (124 joins), the miss share does not rise with the shift: row 13 % (8 joins), 45 %, 38 %;
    column 38 %, 40 %, 28 %.
  - The step error rises a little with the row shift where S/B ≥ 1 (Spearman 0.24, p 0.05, 70 joins).
  - At 0.05–0.25 the misses rise with the row shift (Spearman 0.56, p 0.002), but on only 29 joins from 3
    runs.
- **On the foil joins (D2) the link is clearer, at 0.05–0.25:**
  - misses at a minute or more apart: 4 % with the row within 0.005 px, 6 % at 0.005–0.02, 14 % beyond;
  - by column: Spearman 0.38, p 3 × 10⁻¹³, 335 joins;
  - the shifts grow with the minutes between the scans (Spearman 0.33 row, 0.56 column).
- **What this leaves:** something that changes between the scans alters the intensity by 0.5–5 %, far more
  than its Qz effect. At 0.05–0.25 it goes with the reflection moving on the detector and with time. Your
  "moving the sample back up" fits; so would a change of where the beam lands on a curved surface, or of the
  beam itself. These data cannot tell those apart. Above Qz 0.25, on the clean test, the spot shift does not
  pick out the joins that miss.

## What this means

- **The between-scan step error (`between_scans=True`) stays the tool.** Neither cause can be corrected from
  the data:
  - the angle part is too small to matter;
  - the weak-signal part is real above 0.25, but it rides on a floor of about 5 % that is not counting.
- **Possible later** (not built; the owner's call): a larger step error where S/B < 1 above Qz 0.25 (the clean
  test asks 8.6 % there, against 4.8–5.6 % elsewhere).

| file | what |
|---|---|
| `D1_two_causes.png` | the clean test (same absorber): 1: step error and needed extra by S/B; 2a, 2b: misses by row and column shift; 2c: measured step against the step the angle change predicts |
| `D2_two_causes_foil_joins.png` | the same for the joins across an absorber change |
| `causes.csv`, `shifts.csv`, `numbers.json` | D1's numbers; `*_foils.*` D2's |

**Definitions.**
- **S/B:** net signal over the mean of the two background boxes, median over the earlier scan's overlap points.
- **Row shift:** the later scan's reflected row minus the earlier scan's, at the same Qz (interpolated in the
  earlier scan), median over the overlap. The row fit's bias on a spot of σ 0.35 px is up to ±0.02 px
  (synthetic check).
- **Predicted step:** −4 δQz / Qz, with δQz = (4π/λ) cos α · Δrow · pixel / distance (the incident reading of
  `detector_qoff`).
