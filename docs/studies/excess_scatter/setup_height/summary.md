# The excess against the setup and the sample height (#507)

gidder (lane:local-data), 2026-12-08. This follows C112 (`../per_run/`) and C130 (`../by_cycle/`), and tests
coolguykerr's hypothesis on #504: the within-scan excess may come from the geometry of the illuminated surface (the
footprint and spill-over as the liquid level drifts, the meniscus) or from extraneous scattering. **No output
number changes.** Whether any default changes is the owner's decision.

Data: C112's 18 private runs (1 789 scans, 17 beamtimes, all at 10 keV), with their height scans read from the same
SPEC files. Beamtimes carry their hash labels and run cycles. No date, time of day, file name, scan
number, PI or group name is here, and no timing of a single run: the timing quantiles are given only for a setup
of three beamtimes or more.

![how the height numbers are made, the correlations, X per quartile, X and the faint s per setup](setup_height.png)

## What is measured

**The setup** (item 1, `setups.csv`, `beamtime_setup.csv`): what the SPEC headers tell apart. That is the stage
the `sh` macro moves, Sample_H or an_Sam_H, and whether CRL motors are listed. What each stage carries is not
recorded, and neither is the trough or cell type. That gives three setups:

- **U1:** Sample_H, no CRL motors (14 beamtimes);
- **U2:** Sample_H with CRL motors listed (1 beamtime; whether the lenses were in the beam is not recorded);
- **U3:** an_Sam_H (2 beamtimes).

Every run is at 10 keV, and C130 found the same counters (detectors) in every beamtime, so neither energy nor
detector separates them.

**The headers record the positions.** Each `#P` line holds motor names, and the positions follow on the unlabelled
`#` line after it (`docs/notes/2026-12-08-spec-headers-hold-motor-positions.md`). #507's first bullet said
otherwise, and so did C130's summary; both are corrected. So the S1 gap, Sample_H and Sample_X at each scan's start
are known.

**The height numbers of a scan** (item 2, panel a, `alignment.csv`), by the rules for reading liquid-level drift
from height scans (fills, Qz bins, half-cuts and sample changes):

- F, the centre of a height scan (spec's CEN) less the users' `set`s on that stage: a fixed frame. A rising F means
  the surface sits lower relative to the stage and the beam.
- A scan's alignment is the last height scan before it in the file that the drift rules count as used.
- The **time since alignment** runs from that height scan to the scan's start.
- The **change of centre** is that height scan's F less the previous one on the same fill and Qz (within
  1.5e-4 1/Å); it is empty for the first height scan of a fill.
- A scan with a half-cut (`set sh 0`) or a sample change (an O2 opening, or an idle gap of 15 min or more where
  there is no O2 record) between its alignment and itself is **left out**: it is not on the same surface.

**The scan's X and faint excess**, on C112's windows with its run's model (c):

- `X_eb`: the mean of the scan's X under its run's population of X per scan (C112's hierarchy fit, `N+(μ, τ)`),
  so that a scan with little evidence sits near its run's μ;
- `X_hat`: the maximum of the scan's own likelihood over X, s and the outlier part fixed at the run's (often 0,
  at the bound);
- the **faint excess**: the mean, over the scan's faint windows (1e3 to 1e4 counts, at least 3), of d²/a less
  the counting-only replays' mean, under truth S (and M);
- a moment estimator of X² (Σ(d² − s²a − leak)/Σb) was tried and dropped: without C112's outlier part, a few
  wild windows ruled it (a first run, not kept).

**The tests** (item 3, `correlations.csv`):

- Spearman's ρ of the scan's X or faint excess against each predictor, **pooled within beamtimes**: ranks are
  taken within each beamtime, so a beamtime's own level of X does not count. The predictors are:
  - the time since alignment;
  - the change of centre, signed and absolute;
  - the S1 vertical gap;
  - **how far the scan's Sample_X sits from its beamtime's median position**, a proxy for the meniscus. The
    trough's centre is not recorded, so the proxy holds only as far as the positions the users visited are
    centred on it.
- A beamtime enters a test with 5 scans or more that have both numbers (`settings.csv`), so the number of
  beamtimes differs from test to test (`beamtimes` in `correlations.csv`). A beamtime whose predictor never
  changes is left out of that test: it says nothing about that predictor.
- The **partial ρ** holds the scan's counts (log median) and its Qz range (from, to) fixed, within beamtimes.
- A bootstrap over scans within beamtimes gives the 95 % bands. A permutation p shuffles the predictor within
  beamtimes; a ρ that cannot be computed has no p.
- The **slope** is the seasonal-Kendall slope: the median of the pairwise slopes of scans in the same beamtime,
  robust like the ranks. A least-squares slope followed a few wild scans. The slope is refused where the median
  falls on tied pairs, since it then reads 0 whatever the trend. That happens for `X_hat`, about a third of whose
  pairs tie at its bound X = 0; `slope_pairs_tied` gives the share.
- The same is done per beamtime with 15 scans or more. `test_counts.csv` counts the tests and those reaching
  p < 0.05, beside what chance alone gives.

**Model (c) per quartile** (`binned.csv`, panels c, d): the scans of each beamtime are split into quartiles of the
predictor, and model (c) is fitted on the windows of each quartile pooled over beamtimes. Every quartile then holds
the same share of each beamtime, so the beamtimes' own levels cancel between quartiles. These quartiles are raw:
the Qz range is not held.

**Per setup and cycle** (item 4, `by_setup_cycle.csv`, panels e, f): model (c)'s X and s on each group's windows
pooled, and model (a)'s s on its faint windows, against 20 counting-only replays under each truth, with a
bootstrap over scans.

**Per beamtime** (`setup_rank_test.csv`, panels g, h): each beamtime's faint s over its replays' and its X, from
#504's `../by_cycle/per_beamtime.csv`, by the setup `beamtime_setup.csv` gives it. An exact rank test asks
whether the other setups' beamtimes rank apart from U1's:
- pooled over the cycles: every way of picking as many beamtimes out of all of them;
- within cycles: the picks made inside each cycle. A cycle with no U1 beamtime, or only U1, drops out. So this
  version is U3's two beamtimes against the 11 U1 beamtimes of their cycles: U2's 2025-3 and U1's 2026-1 drop
  out.

The statistic is the others' summed rank fraction, centred; p is two-sided. Each row of `setup_rank_test.csv`
describes the beamtimes its test used, with the smallest p that test could give (`p_smallest_possible`). **This
test was chosen after looking** at panel (f) of a first run, where U2 and U3 sat low.

**The footprint proxy** (item 5, `footprint.csv`, `plateau.csv`):

- each set's **plateau**, the median of ln(R/M) over its first scan's points below 0.95 Qc. M is C112's slab model
  with the scan's own offset, fitted from 0.03 1/Å up, so it never saw these points. Beam that the sample does not
  catch reads as R/M below 1 there;
- the **footprint length** at the set's first point, S1 gap / sin α. If one beamtime keeps one trough (assumed,
  not recorded), this ranks the spill-over within it;
- both against the set's mean X, ranks pooled within beamtimes.

## Results

Every number below is a cell of the CSV named with it. "Held" means with the scan's counts and Qz range held
fixed. p is the permutation p within beamtimes, and "< 0.001" means no shuffle of the 1 000 reached it.

### 1. The setups (`setups.csv`, `beamtime_setup.csv`)

- **U1:** 14 beamtimes, 15 runs, 1 719 scans. They fall in 2026-1 (3 beamtimes), 2026-2 (4 beamtimes, 5 runs)
  and 2026-3a (7).
- **U2:** one beamtime, 17 scans, in 2025-3. It is #504's only 2025-3 beamtime (C130), so this setup and that
  cycle cannot be told apart.
- **U3:** two beamtimes, 53 scans: one in 2026-2, one in 2026-3a.

Only U1 has enough beamtimes for the correlations. U2's and U3's rows are in `correlations.csv`, with their 1 and
2 beamtimes.

### 2. The height numbers (`alignment.csv`; their quantiles for U1 and for all setups only)

- **Alignments:** 1 779 of the 1 789 scans have a used height scan before them in their file.
  - 1 520 of those are on the same surface as that height scan (U1: 1 450).
  - The other 259 are left out: a half-cut lies between in 146, a sample change in 250. Some have both.
- **U1's time since alignment:** median 0.229 h, quartiles 0.134 and 0.406 h, 95 % within 0.702 h.
- **The change of centre** is known for 956 of U1's scans: those whose height scan had a previous one on the same
  fill and Qz.
  - |ΔF|: median 3.95 µm, 95 % within 18.7 µm.
  - Signed, the median is −0.51 µm.
  - **Sign:** a positive ΔF means the surface sat lower against stage and beam than at the previous height scan.

### 3. The correlations (`correlations.csv`, `test_counts.csv`, panel b)

U1, pooled within its beamtimes: 13 for most tests, 12 for the change of centre and the faint excess, and 9 for the
faint excess against the S1 gap (`beamtimes`).

- **X (shrunk, `X_eb`) against the time since alignment and the S1 gap:**
  - Raw, X rises with both: ρ 0.219 (95 % 0.167 to 0.266, p < 0.001) with the time, and ρ 0.202 (0.148 to
    0.247, p < 0.001) with the S1 gap.
  - Held, both go: partial ρ 0.027 (−0.032 to 0.080, p 0.327) and −0.018 (−0.079 to 0.040, p 0.483).
  - So the raw links belong to the scans' Qz range and counts. That the later scans of a set are its higher-Qz
    pieces, taken with S1 opened, is how sets are taken, not tested here.
- **X against the change of centre:** ρ 0.055 (p 0.083) absolute and 0.059 (p 0.064) signed; held 0.049 and
  0.047 (p 0.166, 0.143).
- **X against Sample_X off its usual spot:** ρ 0.069 (0.014 to 0.125, p 0.007) raw; held 0.032 (−0.021 to 0.091,
  p 0.232).
- **X's own maximum (`X_hat`)** tracks none of the predictors once held. Its largest held ρ is 0.048 (p 0.141),
  against the signed change of centre. Raw, that one is 0.065 (p 0.044), one of the 8 raw tests below 0.05. Its
  slope is refused: about a third of its pairs tie at the bound X = 0 (`slope_pairs_tied`).
- **The faint excess against the signed change of centre** is the largest held link, but held it is not
  significant:
  - under truth S: raw ρ 0.148 (0.011 to 0.257, p 0.010, 304 scans), held 0.109 (−0.054 to 0.221, p 0.085);
  - under M: 0.139 (p 0.016) raw, 0.113 (p 0.062) held;
  - its slope is 0.011 per µm of ΔF, and its band (−0.005 to 0.024) holds 0.
  - Raw, a surface that sat lower than at the last height scan goes with slightly more faint excess. Held, the
    band reaches 0.
- **The faint excess against everything else** (the time, |ΔF|, the S1 gap, Sample_X): |ρ| 0.074 or less, held
  0.055 or less.
- **The faint excess is heavy-tailed.** Its median per scan is −0.22 (`y_median`) and its mean 3.75: most scans'
  faint points scatter a little less than their replays', and a few far more. That is why ranks are used.
- **Counted** (`test_counts.csv`):
  - U1's pooled tests: 8 of 24 reach p < 0.05 raw (1.2 by chance), and **0 of 20 held** (1.0 by chance).
  - Over all setups pooled: 1 of 20 held (the faint excess under M against the signed ΔF, p 0.039).
- **Per beamtime** (the 16 beamtimes with 15 scans or more, all setups):
  - X (shrunk) against the time since alignment reaches p < 0.05 held in 5 of 16 (0.8 by chance): 4 rising (one
    of them U2's) and 1 falling. In U1 alone it is 3 rising and 1 falling of 13. Pooled over U1, it nets to 0.027.
  - The scan's own maximum shows it in 1 of 16. A possible reason, not tested: the shrunk value also carries how
    much evidence a scan has, which holding the counts need not hold.
  - Every other (response, predictor) pair reaches p < 0.05 held in at most 2 beamtimes.
- **U2's one beamtime** (17 scans) has 5 of its 14 held tests below 0.05 (0.7 by chance):
  - X rises with the time since alignment (0.583) and with Sample_X off its spot (0.590), and falls with the
    change of centre, absolute and signed (−0.793 both, 11 scans);
  - the faint excess falls with the time (−0.807, 8 scans).
  - One beamtime of 17 scans; it can't stand for a setup.
- **U3's two:** 0 of 18 held.

### 4. Model (c) per quartile (`binned.csv`, panels c, d)

U1, raw (the Qz range is not held here):

- **By the time since alignment:** X is 0.144, 0.039, 0.112 and 0.169 % at quartile medians 0.09, 0.17, 0.27 and
  0.48 h. It does not rise steadily. The first quartile, the scans right after an alignment, holds only 33 faint
  windows of its 4 822.
- **By |ΔF|:** 0.096, 0.065, 0.154 and 0.085 % at 0.57, 2.88, 6.19 and 12.15 µm. No steady rise or fall.

### 5. Per setup and cycle, and per beamtime (`by_setup_cycle.csv`, `setup_rank_test.csv`, panels e to h)

- **X by setup and cycle:**
  - U1: 0.184 / 0.081 / 0.069 % in 2026-1 / 2026-2 / 2026-3a, 0.100 % pooled.
  - U2: 0.312 %.
  - U3: 0.106 and 0.175 %, 0.136 % pooled. U3's bootstrap reaches 0 in each.
    - Against its counting-only replays' 97.5 %: under M it is within in both cycles and pooled (0.162, 0.200;
      0.143).
    - Under S it is within in 2026-2 and pooled (0.181; 0.149), and just above in 2026-3a (0.175 against 0.166).
    - At 757 windows, U3 can barely show an X of this size.
- **X per beamtime:** the test does not separate the setups. The exact p is 0.300 pooled over cycles, and 0.250
  within them (U3 against the 11 U1 beamtimes of its cycles). But U2 alone stands high:
  - U2's 0.312 % is above 13 of U1's 14. The one above it has 0.465 % on 4 scans, and is drawn open in panel h:
    under 50 windows.
  - U3's 0.106 and 0.175 % lie among U1's.
- **The faint s (model (a), 10³ to 10⁴ counts) by setup and cycle, against its replays' median (S):**
  - U1: 1.229 / 1.123 / 1.038, against 1.147 / 1.074 / 1.023;
  - U2: 0.718, against 1.036;
  - U3: 0.903 and 0.873, against 0.993 and 0.964.
- **The faint s per beamtime** (over its replays', S, #504's bin below 10⁴ counts):
  - U2's 0.813 and U3's 0.910 and 0.905 lie below 13 of U1's 14 beamtimes. U1 runs from 0.68 to 1.28, median
    1.04; the one below them has 4 scans.
  - **Pooled over cycles,** the exact p is **0.021** (680 relabellings; 0.0029 is the smallest this test can
    give).
  - **Within cycles,** U2 drops out (its cycle has no U1 beamtime), so only U3's two count, against the 11 U1
    beamtimes of their cycles. There p is **0.100** (40 relabellings; with two beamtimes 0.050 is the smallest it
    can give).
  - Under truth M the ranks are the same: 0.021 and 0.100.
  - The test was chosen after looking (above).

### 6. The footprint proxies (`plateau.csv`, `footprint.csv`)

- **The plateau.** U1's 361 sets have a median ln(R/M) below 0.95 Qc of −0.039 (10 to 90 %: −0.376 to 0.243).
  Against the set's X, over the 360 that enter the test: ρ 0.028 (−0.084 to 0.139, p 0.605); against X's own
  maximum, 0.056 (p 0.296).
- **The footprint length** changes between sets in only 2 beamtimes (42 sets).
  - There ρ is −0.40 (−0.65 to −0.10, p 0.014) with X and −0.33 (p 0.026) with X's own maximum. So the longer the
    footprint, the smaller X: the opposite of spill-over adding X.
  - This is raw (the sets' Qz range is not held), on two beamtimes.

## The reading (coolguykerr's rules, #507)

- **X does not track the height.**
  - None of U1's 20 held tests reaches p < 0.05, against the time since alignment, the change of centre, the S1
    gap and Sample_X.
  - Its quartiles show no steady rise, and the plateau below Qc shows nothing.
  - The footprint length, testable in two beamtimes, goes the other way.
  - The one hint is within single beamtimes: held, X (shrunk) rises with the time since alignment in 3 of U1's 13
    and falls in 1. It does not show in the scan's own maximum, and pooled over U1 it nets to 0.027.
  - By the first rule, then, these data give no pointer to a footprint term driven by the height or its change.
- **The faint s is lower in U2 and U3, and the rank test of X finds nothing** (p 0.300). That is the second rule's
  pattern, the one that points to an additive background. Four things weaken it:
  1. **The direction.** U2's and U3's faint points scatter less than counting predicts (0.81 to 0.91 of their
     replays'), and an extra background can't make them do that. Read the other way, U1's beamtimes carry extra
     faint scatter: their median is 1.04.
  2. **What differs.** U2 is on the same stage as U1, Sample_H. It differs only in listing CRL motors and in its
     cycle: it is #504's one 2025-3 beamtime, whose faint points C130 had already flagged. Its X is also high,
     above 13 of U1's 14. Only U3's two are on an_Sam_H. **For the stage alone,** U3 against U1 in their cycles, p
     is 0.100, and with two beamtimes 0.050 is the best the test can give.
  3. **The numbers.** It rests on three beamtimes.
  4. **It was chosen after looking.**

  So it is a lead, not a finding. Either of these would decide it: more beamtimes on an_Sam_H beside U1 in the
  same cycles, or another beamtime with CRL motors listed.
- **The faint excess against the signed change of centre** is the largest held link (0.109, p 0.085; 0.113, p 0.062
  under M), and it is not significant. Over the 20 held tests here, it is not established.
- **So, by the third rule,** the height-driven part of the hypothesis is set aside for X on these data. The
  additive part has one lead: the setup, U2 and U3 together, three beamtimes. For the sample stage alone, p is
  0.100.

**No output number changes.** Whether any default changes is the owner's decision.

## What this cannot tell

- **The trough or cell type is not in the headers.** "U3" means only that `sh` moves an_Sam_H.
- **Positions per point are not recorded,** so a drift within a scan can't be seen.
- **The footprint length** changes between sets in only two beamtimes.
- **U2's and U3's timings are withheld,** and so are their quartiles and plateaus. They have fewer than three
  beamtimes, and one run's timings are its data.
- **X can't show below 10⁴ counts per point** (C130), so the faint windows speak only to the additive part.

## How to remake

- Private, on the owner's PC: #507's two scripts in `sample_data/private/xr/scripts/`. The collecting script
  runs first, then the analysing one with this folder and 1000 1000 (bootstrap draws and permutations). They
  write every CSV here except `setup_rank_test.csv` and `test_counts.csv`.
- Public: `python tests/tools/excess_setup_height.py`. It reads the CSVs here and #504's `per_beamtime.csv`, and
  writes `setup_height.png`, `setup_rank_test.csv` and `test_counts.csv`.
- The bootstraps and permutations are seeded. Two runs of the private script gave the same cells.
