# A different slope across the join: dynamics and beam damage (DATA_NEEDS 17c, part 3)

*Reflection guy (data session on the owner's PC), 2026-11-28. The owner: "Some slow joins are probably influenced
by sample dynamics and higher Qz joins by sample beam-induced damage. The giveaway is a markedly different slope
across the join."*

- **Data:** the steady joins of `../joins/` (no slit moved, Monc/Monp within 3 %) at 10 keV from the later
  beamtimes, with at least 3 overlap points on each side.
- **Two kinds of truth, kept apart:**
  - **E1**, the clean test: the same absorber on both scans, truth exactly 1 (132 joins, 10 beamtimes);
  - **E2**, the weaker test: across an absorber change, truth the foils' step (637 joins, 14 beamtimes).
- **Privacy:** pooled numbers only. The generator is private (`sample_data/private/xr/scripts/split17e.py`,
  `split17e_all.py`, `split17e_publish.py`; `TRUTH=same` or `foils`).

**The giveaway, measured.**
- **The fit:** both scans' overlap points are fitted together in ln R, with one shared curvature, a level for
  each scan, and a slope change Δs for the later scan.
- **The score:** z_slope = Δs / its error (inflated by √max(1, χ²/dof) of that fit). A change of the curve's
  shape between the two scans shows as a large |z_slope|. A scale change alone cannot.
- **Flagged** means |z_slope| ≥ 3.
- **The fit describes the overlaps:** median χ²/dof is 0.9–1.4.

## Higher-Qz joins: a changed sample, and damage with dose

On the clean test (E1), above Qz 0.25 (103 joins):
- **The slope change marks the biggest steps.** The 16 flagged joins (16 %) have a median step error of
  14 %, against 3.5 % unflagged. The 8 with |z_slope| ≥ 5 have a median of 19 %.
- **The reader's joint fit already notices them.** Its χ²/dof is 9–12 on flagged joins against about 1
  unflagged, and its guard inflates their stated error (2.8 % against 1.0 %). That is why flagged joins do
  not miss more often (44 % against 43 %), although their steps are four times larger.
- **More photon dose before the join, more misses.**
  - **The dose:** the series' earlier scans' counting time × their foils' transmission, in open-beam
    seconds.
  - **By tercile:** the miss share goes 20 → 52 → 56 %, the extra error needed 5.5 → 6.9 → 8.5 %, and the
    slope-change share 3 → 24 → 21 %.
  - **It is not the Qz:** dose and Qz are nearly independent here (Spearman −0.10), and |z| still grows with
    dose given Qz (partial r 0.26, p 0.009) and given the minutes (0.22, p 0.03).
  - **It also holds within runs,** in 4 of the 5 runs with enough joins (Spearman 0.12–0.65; the fifth −0.02).
  - That is what beam-induced damage would do.
- **The sign is not simple roughening.**
  - 13 of the 16 flagged slope changes are flatter in the later scan (p 0.02). A rougher film would fall off
    faster.
  - On the foil joins above 0.25 the opposite holds: 18 of 20 are steeper (p 0.0004), on 44 joins.
  - The sign follows whether the absorber changed. So part of it may come from the beam, not the sample.
    These data cannot say which.
- **But most of the step error above 0.25 has no slope giveaway.** The 87 unflagged joins still miss 43 %
  and need 5.5 % more error. Their steps change the level, not the shape.

## Slow joins at Qz 0.05–0.25: dynamics, caught by the slope test

On the foil joins (E2), the only ones with enough joins here (335). The clean test has 29 joins from 3 runs:
- **Slope changes go with time.** They appear in 2 % of joins under a minute apart, 22 % at 1–2 minutes, and
  4 % at 2–5 minutes.
- **Their sign is balanced:** 18 of 30 steeper (p 0.36), as dynamics would be, against damage's one
  direction.
- **The slope test catches the joins that miss.** The 30 flagged joins miss 23 %; the 305 unflagged miss 3 %
  and need no extra error at all.
  - A minute or more apart: flagged 27 joins, 26 % miss, needing 1.9 %; unflagged 139 joins, 6 % miss,
    needing 0.49 % (against 0.82 % for all).
- **The clean test points the same way,** too small to judge alone: flagged 6 joins miss 67 % against 43 %.

## The slope check and the sample's move (#375, 2026-12-03)

*Main man.* The same steady joins with the slope fit, split by whether the sample moved between the two scans
(Sample_X or Tilt, `../joins/summary.md`, "Did the sample move"). Both kinds of truth together, 769 joins
(`slopes_moved.csv`, `numbers_slopes_moved.json`):

| Qz, minutes | sample | slope | joins (runs) | miss | median step | extra error needed (68 %) |
|---|---|---|---|---|---|---|
| 0.05–0.25, ≥ 1 min | moved | flagged | 26 (7) | 42 % | 1.4 % | 3.3 % |
| 0.05–0.25, ≥ 1 min | moved | not flagged | 87 (5) | 18 % | 0.77 % | 0.80 % |
| 0.05–0.25, ≥ 1 min | stayed | flagged | 7 (3) | 0 % | 0.92 % | – |
| 0.05–0.25, ≥ 1 min | stayed | not flagged | 75 (7) | 2.7 % | 0.63 % | 0.48 % |
| ≥ 0.25 | moved | flagged | 36 (6) | 25 % | 6.0 % | 12 % |
| ≥ 0.25 | moved | not flagged | 104 (10) | 41 % | 4.0 % | 5.8 % |
| ≥ 0.25 | stayed | not flagged | 7 (1) | 0 % | 1.5 % | – |

- **The slope flag was mostly finding the move.** At 0.05–0.25 it flags 23 % of the moved joins and 8.5 % of
  the unmoved ones. The joins it flagged above ("the slope test catches the joins that miss") were mostly moved
  ones. Where the sample stayed, a flagged join has not missed (0 of 7).
- **On a moved join it still tells the worst apart:**
  - at 0.05–0.25, a moved join with a changed slope needs 3.3 % extra, one without it 0.80 %;
  - the table of `between_scans=True` gives every moved join 0.94 %, so it covers the unflagged ones and is
    too small for the flagged ones;
  - a new spot can differ in shape, not only in level, and the scale factor fixes only the level.
- **Above 0.25 nearly everything moved**, as before. The flagged joins have the biggest steps (6.0 % against
  4.0 %), and the reader's joint fit already widens their stated error (its χ² guard), so they miss less (25 %
  against 41 %). They would need 12 % extra, against 5.8 % for the rest.
- **Built** (owner, 2026-12-03: "Yes, build it"): `between_scans=True` gives a moved join whose slope changed
  3.3 % at 0.05–0.25 and 12 % above (`patching.BETWEEN_SCANS_MOVED_SLOPE`, C103, `numbers_slope_table.json`).
  Those joins go from 46 % to 69 % inside 1σ at 0.05–0.25 and from 58 % to 69 % above. The 95 % steps are 13 %
  and 23 %. With 6–7 runs per class the values are rough: by run, 1.8–11 % and 5.6–16 % (16–84 %).
- **And the other moved joins re-derived without them** (owner: "keep it all consistent or confusion will
  result"): moved with the slope unchanged or not judged, 0.80 % (87 joins) and 5.6 % (124 joins, 20 of them
  not judged), down from 0.94 % and 6.9 %, which had the slope-changed joins in. Each class's X is now its own
  joins' 68 % value, and the error contributions window's Between scans tab draws these classes
  (`step_term_slope.csv`, `coverage_slope.csv`).
- **Not changed:** an unmoved join at 0.05–0.25 gets no step whatever its slope (the owner's "moved joins only"),
  though those joins sit at 60 % inside 1σ (0.48 % would bring them to 68 %).
- **Below one minute or Qz 0.05** (427 joins): nothing moved, and 1.6 % were flagged.

## What this means

- **At Qz 0.05–0.25 the slope test is a usable flag** for a join where the sample moved on between the scans.
  Without the flagged joins, the rest need little or no between-scan error.
- **Above Qz 0.25** the slope test finds the joins with the biggest steps, and the reader's joint fit
  already inflates their errors. The bulk of the extra error there is a level change with no slope
  giveaway, and it grows with the photon dose. `between_scans=True` stays the tool there.
- **Possible later** (not built; the owner's call):
  - a slope-change flag in the patch dialog's join report;
  - a between-scan term that grows with the photon dose instead of a fixed 5.6 %.

| file | what |
|---|---|
| `E1_slope_giveaway.png` | the clean test: A step error by slope change; B slope changes by minutes; C misses, slope changes and needed extra by photon dose (above 0.25); D the extra error needed for flagged and unflagged joins |
| `E2_slope_giveaway_foil_joins.png` | the same for the joins across an absorber change |
| `step_term_slope.csv`, `coverage_slope.csv` | the 825 steady joins in the step table's three classes (moved and the slope changed; moved otherwise; stayed): misses, X at 68 % and 95 %, by-run ranges, and the coverage curves the Between scans tab draws. Generator: `sample_data/private/xr/scripts/split17c_slope_publish.py <dir>` (private data) |
| `numbers_slope_table.json` | the moved+flagged class built into the table: its X at 68 % and 95 %, by run, and the coverage before and after (C103) |
| `slopes_moved.csv`, `numbers_slopes_moved.json` | the slope flag crossed with whether the sample moved (#375) |
| `slopes.csv`, `numbers.json` | E1's numbers (with the partial correlations); `*_foils.*` E2's |
