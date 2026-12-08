# The excess by facility run cycle (#504, addendum A9)

gidder (lane:local-data), 2026-12-07. This follows C112 (`../per_run/`) and C113 (`../../time_stability/`), and
answers #504 and addendum row A9. **No output number changes.** Whether any default changes is the owner's
decision.

Data: C112's 18 private runs (26 182 windows, 1 789 scans, 17 beamtimes) and C113's 52 fixed-position series
(12 beamtimes), 18 beamtimes in all. Each carries its hash label, its facility run cycle (YYYY-N, with a
sub-label where its settings changed within the cycle), its rank in time and its X-ray energy (owner,
2026-12-07: `docs/PRIVACY.md`). No date, month, file name, scan number, PI or group name is here.

![X per beamtime, the counting scale by counts, C113's series by cycle](by_cycle.png)

## Results

**There is no "before" group.** All 18 private beamtimes are on or after 2025-12-01. The first, Bc17f, falls in
the part of 2025-3 after that line; the others are in 2026-1, 2026-2 and 2026-3 (`beamtimes.csv`,
`upgrade_side`). So the split at the upgrade that #504 asks for can't be made from these data: it needs a
beamtime from before 2025-12-01 (addendum A9). Everything below compares cycles after the line.

### 1. X by beamtime and by cycle (`per_beamtime.csv`, `per_cycle.csv`, panel a)

Model (c), on each cycle's windows together:

| cycle | beamtimes | windows | X (c) | X, bootstrap over scans 16–84 % | counting scale (a) over replay (M / S) | the calibrated counting scale, (c)'s (M / S) |
|---|---|---|---|---|---|---|
| 2025-3 | 1 | 221 | 0.312 % | 0.203–0.394 % | 1.22 / 1.191 | 0.946 / 0.909 |
| 2026-1 | 3 | 5 285 | 0.184 % | 0.167–0.206 % | 1.226 / 1.195 | 1.095 / 1.070 |
| 2026-2 | 5 | 7 366 | 0.082 % | 0.067–0.104 % | 1.126 / 1.11 | 1.097 / 1.085 |
| 2026-3a | 8 | 13 310 | 0.070 % | 0.056–0.079 % | 1.098 / 1.089 | 1.071 / 1.061 |
| all | 17 | 26 182 | 0.102 % | 0.090–0.114 % | 1.134 / 1.117 | 1.082 / 1.067 |

The two counting scales are in `counting_scale.csv` (§3 says how they differ).

- **Per beamtime,** X runs from 0 (B1698, B00c7: the fit at its bound; bootstrap 97.5 % at 0.077 and 0.159 %)
  to 0.465 % (Bc36b, 49 windows in 4 scans; 16–84 % 0.220–0.591 %). X is above both truths' counting-only
  replays' 84 % point in 13 of the 17. The bootstrap's 16 % point is above it in 10.
- **2025-3 is Bc17f alone.** Its two bootstrap ranges are separate draws on the same scans: 0.203–0.394 % in
  `per_cycle.csv`, 0.193–0.366 % in `per_beamtime.csv`.
- **A cycle's bootstrap pools its scans,** so it leaves out the spread between the cycle's beamtimes. 2026-3a's
  pooled X, 0.070 % (0.056–0.079 %), is below 5 of its 8 beamtimes' X, whose median is 0.133 %.
- **The order in time** (X in % per beamtime, orders 1 to 17):
  - 2025-3 and 2026-1, orders 1–4: 0.312, 0.135, 0.235, 0.229;
  - 2026-2 and the first three of 2026-3a, orders 5–12: 0, 0.102, 0.144, 0.055, 0.106, 0.060, 0.040, 0;
  - the rest of 2026-3a, orders 13–17: 0.139, 0.128, 0.465, 0.145, 0.175.

  The seven lowest X are all in orders 5–12, but the ranges overlap: B9618 (order 7) reads 0.144 %, above
  Ba193 and B6668 (orders 13 and 14, 0.139 and 0.128 %). That pattern was read after looking, and is not tested.

### 2. Does the cycle carry the spread? (`group_tests.csv`, `group_permutation.csv`, `trend.csv`)

- **One X against X per cycle:** Δln L 116.6 for 3 more parameters. The simulated null's 95 % point is 11.05,
  and none of 100 null sets reached it. On the bright windows: 107.4 (null 95 % 7.39). With the cycles'
  shared s, their X are 0.247, 0.202, 0.082 and 0.062 % (`group_fits.csv`).
- **X per cycle against X per beamtime:** Δln L 51.0 for 13 more (null 95 % 13.85; none of 100). On the bright
  windows: 54.6 (12.72). The beamtimes of one cycle don't share one X.
- **The cycle against random groupings.** The beamtimes differ, so any grouping of them gains over one X. The
  null "all beamtimes alike" is therefore the wrong yardstick for the cycle. The fairer test shuffles the
  cycle labels among whole beamtimes, keeping the groups' sizes (1, 3, 5 and 8), 200 times:

  | windows | free | Δln L, the cycles | shuffled: median | 95 % | max | share of shuffles reaching it |
  |---|---|---|---|---|---|---|
  | all | X | 116.6 | 37.58 | 106 | 124.3 | 0.03 |
  | all | s and X | 129.7 | 54.26 | 126.9 | 137.5 | 0.025 |
  | bright | X | 107.4 | 35.26 | 99.25 | 124.2 | 0.025 |
  | bright | s and X | 115.5 | 47.81 | 107 | 127.2 | 0.02 |

  The cycles carry somewhat more than a random grouping of the same sizes, at p 0.02–0.03. These are four
  readings of one data set, not four tests.
- **No steady drift in time:** Spearman's ρ of X per beamtime against its order in time is −0.038 (permutation
  p 0.88; `trend.csv`, X at its bound counted as 0). For the 16 beamtimes with ≥ 200 windows it is −0.219
  (p 0.41). Spearman's ρ tests only a trend in one direction: it can't exclude the dip and rise that §1's order
  shows.
- **In plain words:** X differs from beamtime to beamtime, well beyond counting. Three of the first four
  beamtimes are high (orders 1, 3 and 4: 0.312, 0.235 and 0.229 %); the fourth, B2792 (order 2), reads
  0.135 %, the median of the 17. Those three are what the cycle grouping picks up. X doesn't fall steadily with
  time: the last five of 2026-3a read 0.128–0.465 %. This reading was made after looking.

### 3. Matched counts and the counting scale (`per_cycle_counts.csv`, panel b)

(a)'s s over its counting-only replays, per counts bin (M / S):

| cycle | < 10⁴ | 10⁴–10⁵ | 10⁵–10⁶ | ≥ 10⁶ |
|---|---|---|---|---|
| 2025-3 | 0.8315 / 0.8127 (92 windows) | 1.169 / 1.181 | 1.848 / 1.818 | none |
| 2026-1 | 1.023 / 1.083 | 1.156 / 1.086 | 1.53 / 1.478 | 3.073 / 2.575 (84 windows) |
| 2026-2 | 1.082 / 1.09 | 1.091 / 1.075 | 1.202 / 1.18 | 1.27 / 1.155 (13 windows) |
| 2026-3a | 1.014 / 1.029 | 1.087 / 1.064 | 1.177 / 1.158 | 1.222 / 1.204 (136 windows) |

- **Below 10⁴ counts per point** X can't show. There counting holds to within 9 % in 2026-1, 2026-2 and
  2026-3a. 2025-3's 92 windows scatter less than counting predicts: s 0.8295, below the M replays' 16–84 %
  (0.918–1.148). That is one beamtime, 17 scans.
- **From 10⁵ counts up,** the early cycles' excess is the larger at matched counts: 1.85 and 1.53 at
  10⁵–10⁶, against 1.20 and 1.18.
- **(a)'s counting scale takes up X where X shows.** Per cycle it runs from 1.226 (2026-1) and 1.22 (2025-3)
  down to 1.098 (2026-3a): the same order as X, except that 2025-3 and 2026-1 swap. Per beamtime it runs from
  0.9681 (B095e, 361 windows) to 1.296 (B4b47) under truth M. Its Spearman ρ with X per beamtime is 0.563
  (permutation p 0.020, `trend.csv`), a loose link: B6668 has X 0.128 % and a scale of 1.035, while B1698 and
  B00c7 have X 0 and a scale of 1.083 and 1.078.
- **The calibrated counting scale** is (c)'s s over its replays: s beside X, the scale a separate X term would
  sit on (`counting_scale.csv`). By cycle it is 0.946, 1.095, 1.097 and 1.071 under truth M (0.909, 1.070,
  1.085 and 1.061 under S), and 1.082 pooled (1.067 under S). The one below 1 is 2025-3, one beamtime whose faint
  points scatter less than counting predicts (above).

### 4. C113 by cycle (`time_stability_by_cycle.csv`, panel c)

- **What exists:** C113's fixed-position series are in 2026-1 (2 faint), 2026-2 (10 faint), 2026-3a (18
  faint) and 2026-3b (B079d's 22: 15 still, 1 bright 10 s, 4 changing, 2 other). There are none in 2025-3.
- **The faint series** see only above about 0.3 % (C113). Of those with less than half background:
  - 2026-1 has none;
  - 2026-2 has 3, u at 10 s median −0.218 % (−0.579 to 0.071);
  - 2026-3a has 11, median 0.484 % (−0.41 to 24.1).

  Over all the faint series, whatever their background, the 10 s interval is above 0 in 2 of 10 (2026-2)
  and 8 of 18 (2026-3a).
- **B079d's still series** (2026-3b, where C113 measured the time noise): u 0.065 % at 10 s (0.03–0.094 %),
  0.106 % at 2 s (0.066–0.232 %), above 0 in all 15.
- **So C113 can't tell the cycles apart** at the size C112 separates them (model (c)'s X per cycle, 0.070–0.312 %). Its only precise
  series are B079d's. They sit in a cycle part of their own, at 30 keV with another detector arm and monitor
  gain, and have no C112 run.

### 5. The closure by cycle (`closure_by_cycle.csv`)

Where a beamtime's excess is seen, here is the share of it that B079d's median time noise, added to counting,
reproduces (median over beamtimes, with the range):

| cycle | 10⁴–10⁵ | 10⁵–10⁶ | ≥ 10⁶ |
|---|---|---|---|
| 2025-3 | 0.09 (1 beamtime) | 0.10 (1) | none |
| 2026-1 | 0.19 (3; 0.07–0.24) | 0.09 (3; 0.06–0.20) | 0.29 (2; 0.02–0.55) |
| 2026-2 | 0.05 (3; −0.10 to 0.19) | 0.43 (4; 0.23–1.23) | not seen |
| 2026-3a | 0.14 (5; 0.02–0.29) | 0.29 (7; 0.26–2.05) | 0.71 (1) |

- **At 10⁵–10⁶ counts the early cycles' excess is the less explained:** shares of 0.10 and 0.09 (2025-3,
  2026-1) against 0.43 and 0.29 (2026-2, 2026-3a). One fixed time noise is set against an excess that varies.
  It doesn't hold at 10⁴–10⁵, where 2026-1's 0.19 is the largest of the four. At ≥ 10⁶, 2026-1's 0.29 rests on
  two beamtimes and 2026-3a's 0.71 on one.
- **Per beamtime the shares are noisy** (a ratio of two small differences). A share above 1 means the noise
  model gives more than that beamtime's excess.

## How each number is made

1. **Run cycles.** The facility's long-range operations schedules (public: the FY2026 sheet, and the 2026-3
   sheet for the rest of 2026) mark every 8-hour shift as user operation, studies, maintenance and so on. Each
   cycle's user operation runs from its first to its last user shift. Counted from the sheets, the user shifts
   are 205, 192 and 167 for 2025-3 (part 2), 2026-1 and 2026-2: exactly the sheet's own shift table, and 256 for
   2026-3's two parts (50 + 206). A beamtime's cycle is the one holding its SPEC files' header dates (`#D`).
   Every beamtime here lies wholly inside one cycle.
2. **Settings within a cycle.** What the headers record is compared beamtime by beamtime: the wavelength
   (`#W`), the monitor's gain (`#M`), the counters (`#L`), the geometry line (`#G0`) and the motor list
   (`#O`). The motor positions were not compared: this reading took the `#P` lines for names only, but the
   positions are on the unlabelled `#` line after each (corrected in
   `docs/notes/2026-12-08-spec-headers-hold-motor-positions.md`). Only one beamtime differs within its cycle: B079d, the last of 2026-3, at
   30 keV (all others at 10 keV) with another detector arm in its motor list and the monitor at 50–200 nA/V
   (5 µA/V elsewhere). It is 2026-3b; the other eight of 2026-3 are 2026-3a. Two differences between cycles
   are configuration only: Bc17f (2025-3) has compound-lens (CRL) motors configured, no other beamtime does,
   and 2026-1's three beamtimes have no energy motor in their lists. The counters (the detectors) are the same
   in all 18.
3. **Per beamtime and per cycle** (`per_beamtime.csv`, `per_cycle.csv`): C112's windows and estimators as
   C112 made them (C63's six-point differences d, their counting term a, `estimate_scale` with its outlier
   part), on the beamtime's or the cycle's windows together:
   - **(a)** s alone, **(b)** X alone (s = 1), **(c)** both, each with its counting-only replays (20 per truth;
     the slab-model truth M and the spline truth S), as C112's `runs.csv`. For a beamtime of one run the
     data's numbers are C112's run row (checked equal). The replays are drawn afresh: 4 replay cells differ from
     C112's, three by under 3 % and one a lower bound at about 0 in both;
   - **the counting scales:** (a)'s s over its replays' median, per truth; and (c)'s, the calibrated one, made
     by `tests/tools/excess_by_cycle.py` from the tables' s (`counting_scale.csv`, good to about 0.001);
   - **s over replay by counts:** (a)'s s in C112's four counts bins, data over the replays' median;
   - **X with a bootstrap over scans:** (c) refitted on the beamtime's scans drawn with replacement, 200
     times; the 16–84 % and 2.5–97.5 % of X and of s;
   - **τ** (X's spread from scan to scan) is C112's `hierarchy.csv` row of the beamtime's run (B1698 has its
     own beamtime row there).
4. **Does the cycle carry the spread?** (`group_tests.csv`, `group_fits.csv`). One outlier part (π, τ) for
   all windows, and:
   - **one:** one s and one X for all;
   - **X per cycle:** one s, an X for each of the 4 cycles;
   - **X per beamtime:** one s, an X for each of the 17 beamtimes;
   - and the same with s free per group too.

   Δln L compares one with X per cycle (does the cycle matter?) and X per cycle with X per beamtime (do the
   beamtimes of one cycle agree?). Each Δln L is read against its own null: 100 sets drawn from the simpler
   model's fit, around the spline truth's noise-free d (so each group keeps its own curve-shape leakage, as
   C112's hierarchy test does), refitted with both models. On real data the leakage differs by group, so the
   χ² reading (`p_chi2`) is given but is not the test. The same on the bright windows alone (N ≥ 10⁵ counts
   per point, where X shows).
5. **Matched counts** (`per_cycle_counts.csv`): per cycle and counts bin, (a)'s s and (b)'s X, data against
   the replays, and X less the replays' median in quadrature.
6. **C113 by cycle** (`time_stability_by_cycle.csv`, made by `tests/tools/excess_by_cycle.py` from C113's
   `per_series.csv`): per cycle and C113's own groups, u at 2 s and 10 s (its excess over counting) with how
   many series show one (the interval's lower end above 0).
7. **The closure per beamtime** (`closure_by_beamtime.csv`, `closure_by_cycle.csv`): C113's replays of C63's
   runs (counting only, and counting plus B079d's median time noise; the same seeds) estimated per beamtime.
   A beamtime's share of its own excess, (s²_noise − s²_counting) / (s²_data − s²_counting) per counts bin and
   truth, is averaged over the two truths. It is summed up by cycle over the beamtimes with at least 10 windows
   in the bin, and only where the data's s is above its counting replays' 84th percentile under both truths:
   elsewhere the share is a ratio of two small differences.
8. **The trend** (`trend.csv`, made by `tests/tools/excess_by_cycle.py`): Spearman's ρ per beamtime, X against
   the order in time and the counting scale (a) against X, each with a two-sided permutation p over 20 000
   shuffles, (b + 1) / (m + 1). An X at its bound counts as 0, so the two such tie.

## Limits

- **No beamtime from before 2025-12-01.** The upgrade split is not answered, only cycles after it.
- **Few beamtimes, unevenly spread.** 2025-3 is one beamtime (221 windows, 17 scans) and 2026-1 three, so the
  "early and high" reading rests on three of the first four beamtimes.
- **The nulls.** The simulated nulls take C112's model shapes as true. The one-to-cycle null assumes all
  beamtimes alike, which the cycle-to-beamtime test rejects, so the permutation test is the reading to use
  for the cycle. Its 200 shuffles resolve p to 0.005, and at p ≈ 0.025 its Monte Carlo error is about ±0.011.
  The shuffles treat beamtimes of 49 to 3 619 windows as interchangeable.
- **Readings made after looking:** "the seven lowest X are in orders 5–12" and "three of the first four are
  high" were seen in the data, not tested. Spearman's ρ tests only a steady trend, with 17 points.
- **A cycle's bootstrap** resamples its pooled scans, so its interval leaves out the spread between the
  cycle's beamtimes (§1).
- **The cycle stands in for whatever changed between beamtimes:** samples, alignment, slits, counts per point.
  The bright-only test removes part of the counts' share. The headers don't record mirror or harmonic-mirror
  positions or the optics' state, so a change the headers don't name can't be seen or sub-labelled.
- **C113's faint series** can't see below about 0.3 %. Its precise series are all B079d's, in another
  configuration.
- **An X at its bound** (B1698, B00c7) is read by its bootstrap's 97.5 % point, not as "no excess".

**Next:** whether the experimental setup or the sample's height carries the spread between beamtimes and scans
(coolguykerr's hypothesis on #504) is #507. The headers record no positions per scan, but they do hold the
height alignments.

## Files

| file | what |
|---|---|
| `beamtimes.csv` | each beamtime: rank in time, hash label, run cycle, side of 2025-12-01, energy, C112 runs, C113 series, the settings that differ |
| `per_beamtime.csv` | per beamtime in time order: (a), (b), (c) with their replays, the counting scale, s over replay by counts bin, X and s with the bootstrap over scans |
| `per_cycle.csv` | the same per cycle and pooled (`all`) |
| `per_cycle_counts.csv` | per cycle and counts bin: (a)'s s and (b)'s X against the replays |
| `group_tests.csv`, `group_fits.csv` | Δln L of the nested fits with their simulated nulls; each group's s and X in them |
| `group_permutation.csv` | the cycle's Δln L against the cycle labels shuffled among whole beamtimes |
| `trend.csv` | Spearman's ρ per beamtime, with a permutation p: X against its order in time, the counting scale (a) against X |
| `counting_scale.csv` | the counting scale per cycle and per beamtime: (a)'s, and (c)'s (the calibrated one), under both truths |
| `closure_by_beamtime.csv`, `closure_by_cycle.csv` | the closure per beamtime and by cycle |
| `time_stability_by_cycle.csv` | C113's series by cycle: how many show an excess, and u's median and range over those with less than half background |
| `by_cycle.png` | (a) X per beamtime, (b) the counting scale by counts per cycle, (c) C113's u at 10 s per series |

The `run_cycle` column is also in C112's `runs.csv` and `hierarchy.csv` and C113's `series.csv` and
`per_series.csv` (#504 item 1).

## Regenerate

On the owner's PC, from `sample_data/private/xr/scripts/`, with the reader's environment (the private runs and
C112's and C113's private outputs are needed; nothing below writes private data into this folder):

    python x504_beamtimes.py <xr folder> <the data share>   # private: each beamtime's dates, cycle and settings
    python x504_publish.py <this folder> docs/studies/time_stability   # beamtimes.csv, without dates or names
    python x504_by_cycle.py <this folder> 14 200 100        # per_beamtime, per_cycle, per_cycle_counts, group_*
    python x504_closure.py <this folder> 20 8               # closure_by_beamtime.csv
    python x504_perm.py <this folder> 14 200                # group_permutation.csv

Then, from the repository root (public tables only):

    python tests/tools/excess_by_cycle.py --columns         # by_cycle.png, trend.csv, the two summary tables, the columns

The APS schedules were read on 2026-12-07 from the facility's long-range operations schedule pages (FY2026
sheet, 2026-3 sheet), checked against their own shift tables.
