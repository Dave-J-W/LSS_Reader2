# The within-scan excess, per run and per point (#457, addendum A7)

gidder (lane:local-data), 2026-12-04. This follows C63 (the folder above) and answers #457: its five steps and
the five per-point additions of the XModJointFit comment. **No output number changes.** Whether a per-point
term goes into the error budget is the owner's decision.

Data: C63's 18 private runs, 26 182 windows in 1 789 scans, 17 beamtimes (two runs share one). Runs carry
C63's anonymous labels (`S…`); beamtimes are labelled `B…` by a salted hash in the same way. Only derived
numbers are here: no curve, file name, scan number, date or slab-model parameter.

## The answer in plain words

- **Form: both.** The excess has a part that grows with the counts (a fraction X of R) and a part that
  scales the counting error (s). Pooled, X is 0.10 % with s free (0.14 % with s held at 1), and the counting
  scale is 1.116 where counting alone gives 1.03–1.05. Each part improves the fit beyond the other:
  Δln L 96 for adding X, 166 for adding s. About 1.6 % of windows are wild (beyond 5 σ, some beyond 100 σ)
  at every count level; C63's outlier part takes them, and they are not part of X.
- **C63's flat s does not hold run by run.** Read against counting-only replays of the same scans, s
  rises with the counts in 11 of 17 runs and in the pooled set: data over replay 1.04, 1.09, 1.24 and
  1.60 in the four counts bins below (the mean of the two truths). Three runs are flat and three mixed.
- **Size: not one value.** X ranges from 0 to 0.31 % across the 17 runs with at least 200
  windows (median 0.13 %). The two runs of the one
  beamtime with two runs agree (X = 0, s ≈ 1.17), and the beamtimes differ from one another. With one shared
  beamtime, per beamtime and per run cannot be told apart.
- **Picture: neither (a) nor (b) in pure form; closer to (b).** In about half the runs X varies from scan
  to scan, by 0.1–0.3 %, more than one X per run allows. The bright windows' z are heavier-tailed than
  one X predicts in 10 of 17 runs under both truths. But no recorded condition carries it: points since the scan start,
  rate, Qz, counting time and background share each give the same bright X, 0.11–0.14 %. What carries it
  is the scan and the beamtime.
- **Faint points carry about five times the excess that (a) predicts from the bright X:** s² − 1 above
  replay 0.040–0.048, against 0.008. This only weakly excludes (a): the replays' band reaches 0.00 under
  the model truth and 0.020 under the spline. It is consistent with the counting-scale part above.
- **For the budget** (no change made here):
  - σ × 1.12 is near the measured counting scale (1.116 against replay 1.03–1.05: about 1.07–1.08 above
    pure counting, pooled).
  - A per-point X of 0.1–0.3 % sits on top of that, and it varies by beamtime and by scan.
  - If a term is adopted, a per-run or per-beamtime X with its interval describes the data better than
    one constant.
  - #457's own suggestion still applies: export X as its own `optional_terms` entry, separate from the
    counting scale.

## How each number is made

1. **Windows** are C63's (`tests/tools/excess_scatter.py`, `curvature_terms`), checked equal here
   window for window. Each is six consecutive points of one scan (Qz ≥ 0.04 Å⁻¹, signal-to-noise ≥ 5)
   and gives one number d = Σ w ln(y/R_F), where w are fifth-difference weights normalised to Σ w² = 1.
   A smooth curve gives d ≈ 0. Each window also has a = Σ w² v, from the counting variance v of each ln y.
   Then var d = s²·a + X² under a counting scale s and an independent per-point fraction X of R. The
   window's z is d/√a, so z ≈ ±1 when counting alone is at work.
2. **Fits** use C63's `estimate_scale` likelihood with its outlier part: a share π of windows has an extra
   broad spread τ ≥ 0.1. There are three models: (a) s alone (X = 0), (b) X alone (s = 1), and (c) both.
   Δln L compares them. Here N is the counts per point at the window's centre.
3. **Replays**, 20 per run and per truth:
   - **How they are made:** every scan is drawn again with counting noise only, on its own Qz, monitor,
     background and counts (Poisson with c = y/σ², so each point's error is kept). The same windows and
     fits are then run on each draw.
   - **The two truths** they are drawn around:
     - **M:** a two-box slab-model fit of each set (Parratt, Névot-Croce roughness, resolution, free
       per-scan offsets; χ²/dof with a 1 % floor 0.41 / 2.76 / 86 at the 10th / 50th / 90th percentile);
     - **S:** a smoothing spline of ln(y/R_F).
   - **How data are read against them:** a data value is compared with the replays' median and their
     16–84 % band. A net X is √(X²_data − X²_replay). The replays carry the estimator's own bias on
     each layout, which can be large.
   - **Why both truths:** M can miss real structure where the slab fits poorly, and S follows part of the
     noise, so between them they bracket the curve-shape leakage.
4. **The replays reproduce C63's generator** (`replay_check.csv`, synthetic, public). On C63's synthetic
   `SCANS` layout at three top counts, the replays and C63's `synth_series` give the same s in every bin,
   within their spread. On that layout the bias is large: the 10⁵–10⁶ bin reads 1.60–1.68 for pure
   counting when the top is 2 × 10⁵. The issue's 1.11 / 1.93 were not reproduced exactly. On the real runs'
   own layouts the bias is small: replays read 0.98–1.07 in every pooled bin.
5. **Shape (step 1):**
   - **What is measured:** the excess kurtosis of z in the bright windows (≥ 10⁵ counts).
   - **The two models compared**, with s held at 1:
     - **uniform** (a): one X for every window;
     - **mixture** (b): a share π of windows carries X, the rest none.
   - **The test:** each fitted model is replayed on the same windows, with the truth's noise-free d added.
     p is the share of replays at or above the data's value.
6. **Spread between scans (step 2):** X per scan is drawn from a normal (μ, τ) cut at 0. Its marginal
   likelihood is maximised over a grid, with the run's s, π and τ from model (c). τ is compared with τ
   from replays that have one X per run (model (c)).
7. **Faint points (step 3):** for windows at 10³–10⁴ counts, s² of the data less s² of the replays,
   against what (a) predicts from the bright net X: X² × ⟨b/a⟩ (about X²N).
8. **Cells (step 4):** steps 5 and 7, and model (b)'s X, repeated within predictor cells.
9. **Repeats (step 5):** C63's back-to-back pairs that share at least 80 % of their points. Each
   point's z is the ln R difference, after the pair's mean offset is removed, over its counting error.

## Results

### Three models, pooled (`runs.csv`, row `all`)

| model | data | replay, truth M | replay, truth S |
|---|---|---|---|
| (a) s alone | s = 1.169 | 1.031 | 1.046 |
| (b) X alone (s = 1) | X = 0.144 % | 0.000 % | 0.000 % |
| (c) both | s = 1.116, X = 0.102 %, π = 1.6 % | s 1.031, X 0.000 % | s 1.046, X 0.000 % |

The replays don't invent X: their median X is below 0.06 % in every run, and their 84 % point is above
0.1 % only in the three smallest runs (Sa87e, Sb794, Se105). Δln L, data: (c) over (a) 96, (c) over (b)
166, (a) over (b) 70.

**Per run:**
- **X:** model (c)'s X is above both truths' replay 84 % point in 13 of 18 runs.
- **What each run needs**, by Δln L > 2:
  - **both s and X:** 6 runs (S1f8a, S9138, S97b2, S9944, Sbe18, Sbee0);
  - **X alone suffices:** 5 (S25d3, S5994, Sa31c, Sd53d, Se105);
  - **s alone suffices:** 5 (S19ca, S5b3a, S7c27, Sd5d4, Secb8). In three of them X is 0 (S5b3a and
    Sd5d4, the one shared beamtime, and Secb8), with s 1.14–1.20 against replays 1.02–1.13;
  - **neither clearly:** 2 (Sa87e, Sb794), with s 0.90–1.00.

### s by counts (`s_by_counts.csv`): model (a)'s s per counts bin, data over replay

| counts per point | windows | s, data | data / replay M | data / replay S |
|---|---|---|---|---|
| < 10⁴ | 6 898 | 1.091 | 1.04 | 1.05 |
| 10⁴–10⁵ | 11 770 | 1.146 | 1.11 | 1.08 |
| 10⁵–10⁶ | 7 281 | 1.250 | 1.25 | 1.23 |
| ≥ 10⁶ | 233 (6 runs) | 1.612 | 1.65 | 1.55 |

A constant scale is flat in this ratio, and a fraction of R rises.

**Per run,** comparing the faint bin with the brightest bin that has at least 30 windows, under both
truths:
- **Rises by more than 0.1** in 11 runs: S1f8a, S25d3, S5994, S9138, S97b2, S9944, Sa31c, Sb794, Sbe18,
  Sbee0 and Sd53d.
- **Flat** in 3: S7c27, Sa87e and Secb8.
- **Mixed** in 3: S19ca, S5b3a and Sd5d4, where the two truths disagree at the faint end.
- Se105 has too few windows.

### Curve shape at the bright windows (step 3, `curve_shape.csv`)

- **Truth M:** the brightest windows don't sit near minima. Pooled over the 10⁵–10⁶ windows, the
  noise-free z² averages 0.007 and exceeds 1 in 0.07 % of them. With roughness halved (a truth sharper than
  the data allow), it averages 0.007 too. Per run, 0–9 % of the bright windows lie near a model minimum,
  and none of the runs' bright-window leakage under M is above z² 0.16 on average.
- **Truth S:** the spline gives z² > 1 in 1.9 % of the bright windows. This is the spline's own wiggle: it
  follows part of the noise. So S's replays overstate the tails (below).

### Shape of the bright windows' z (addition 1, `shape_bright.csv`)

| | kurtosis | replays of uniform X, median [84 %] | share π | Δln L, mixture over uniform (replays of uniform: 84 %) |
|---|---|---|---|---|
| pooled, truth M | 1014 | 1.9 [2.2] | 1.6 % | 22 040 (1.1) |
| pooled, truth S | 1014 | 147 [153] | 1.6 % | 22 040 (1 578) |

The pooled kurtosis comes from the wild windows. Per run, three kinds:
- **Wild windows dominate** (S19ca, S1f8a, S7c27, S9138, Sbee0 and Sd53d): kurtosis 8–150, and π of
  1–6 % of windows, carrying 0.7 % to over 100 % of R. This is C63's outlier share, not an X of 0.1 %.
- **No wild windows, but tails heavier than one X allows** (S25d3, S97b2, S9944, Sa31c, Sb794, Sbe18 and
  Secb8): kurtosis 0.8–39 against uniform replays at −0.1 to 2.6. The mixture puts X = 0.18–0.49 % on a share
  π of 12–58 % of the windows.
- **Consistent with one X or none** (S5994, S5b3a, Sa87e and Sd5d4).

Across all runs, the kurtosis is above uniform-X replays (p ≤ 0.05) in 13 of 17 runs under M, 11 under
S and 10 under both. The verdict depends on the truth for S25d3 (S only), and for S5b3a, S9138 and Secb8
(M only). The mixture beats uniform beyond its replays in 12 runs (M) and 11 (S).

### Spread between scans (addition 2, `hierarchy.csv`)

- **Above the null:** τ is above its one-X null (p < 0.05, 20 replays) in 8 runs: S5994, S7c27, S9138,
  S97b2, S9944, Sa31c, Sb794 and Sd53d, with S1f8a at p = 0.05. τ there is 0.10–0.30 % with μ ≈ 0, so X
  per scan scatters from 0 up to about 2.5 times its mean.
- **No power:** in five runs (S19ca, S1f8a, Sbe18, Sbee0 and Secb8), the null itself is 0.15–0.35 %,
  because it was replayed with the spline's leakage.
- **Consistent with one X:** S25d3, S5b3a, Sd5d4 and Sa87e. Se105 has 4 scans.
- **Per beamtime:** only B1698 has two runs. Both have X = 0, so τ = 0 there.

### Faint points (addition 3, `faint.csv`)

Pooled, 4 442 faint windows: s 1.088 against replays 1.069 (M) and 1.066 (S).

| | data less replay, s² | 68 % band | predicted by (a) from the bright X (0.13 %), X² ⟨b/a⟩ |
|---|---|---|---|
| truth M | 0.040 | [0.000, 0.092] | 0.008 |
| truth S | 0.048 | [0.020, 0.096] | 0.008 |

**Per run:**
- **Above (a)'s prediction:** S1f8a, S5b3a, S9138, Sbee0 (S only), Sd5d4 and Secb8.
- **Below it:** S5994, Sa31c and S97b2.
- **The three runs with X = 0** (S5b3a, Sd5d4, Secb8) have faint s² excesses of 0.19–0.43: a scale, not X.
- In the faint windows as in the bright ones, about 2 % are wild (z² > 25), against far fewer in replays.

### Within predictor cells (addition 4 and step 4, `conditional.csv`, `predictors.csv`, `predictors_corr.csv`)

The bright net X, from model (b) with truth S. Replays' 84 % point: ≤ 0.06 %.

| predictor | cell | X | cell | X |
|---|---|---|---|---|
| points since the scan start | first 5 | 0.116 % | later | 0.132 % |
| box count rate | below the bright median | 0.140 % | above | 0.123 % |
| Qz | < 0.15 Å⁻¹ | 0.129 % | ≥ 0.15 Å⁻¹ | 0.122 % |
| counting time | ≤ 3 s | 0.138 % | > 3 s | 0.108 % |

**No cell is free of the excess, and no cell holds all of it.**
- **Recorded conditions:** in finer bins of the bright stratum, X stays at:
  - 0.12–0.13 % by position;
  - 0.11–0.16 % by Qz;
  - 0.12–0.15 % by rate;
  - 0.11–0.13 % by background share.
- **Counting time** goes 0.18, 0.12, 0.16 and 0.09 % over 1.5–3, 3–6, 6–12 and ≥ 12 s: no clean 1/√T
  (addendum A3).
- **Beamtime** is the one predictor that moves it: the bright net X is 0–0.31 % across the 17 beamtimes.
- **Wild windows** are 1.6–4 times as common in the first 5 points, above the rate median, below Qz 0.15 and
  at ≤ 3 s. Those four cells are largely the same windows.
- **The faint excess** sits mostly in the first 5 points (s² 0.22–0.24 [0.11, 0.34], 347 windows) rather
  than later (0.025–0.033). 
- **The faint ≤ 3 s cell** reads 4.6–5.8, from its wild windows:
  - it has 116 windows, at Qz 0.06–0.19 Å⁻¹ with almost no background;
  - being faint at low Qz, they were inferred to sit behind a thick absorber;
  - 17 % of them are wild (z² > 25), in six runs, against 1.9 % of the faint windows at > 3 s.

  Wild windows concentrate there. The s² value itself is not an excess of the ordinary kind.

**What can be separated:**
- **Within a scan**, counts, Qz, position, rate and background share move together (Spearman
  |ρ| 0.71–0.98), so no within-scan test separates them.
- **Counting time and absorber** are constant within a scan, so they separate only across scans. Over all
  bright windows, Qz goes with absorber (ρ −0.89) and background share (0.93), and counting time with Qz
  (0.68).
- **Beamtime** separates cleanly (17 cells).
- **Peak pixel rate** is not in the cache; the box count rate stands in.

### Back-to-back repeats (addition 5, `repeats.csv`)

C63's runs hold only two pairs, both in one run, 5–6 points each at about 3 300 counts:
- one pair agrees with counting (mean z² 1.18);
- the other differs far beyond it (mean z² ≈ 8 000), so its two scans did not see the same state.

These two pairs cannot describe a distribution, so `DATA_NEEDS` row 34 and addendum A2 stay open.

## Wanted back, answered

- **Which picture:** neither in pure form. The data reject (a)'s one X per run in about half the runs (by
  scan spread) and its Gaussian shape in 10 of 17 under both truths (13 under M). They don't support (b) as a condition effect: the
  recorded conditions all give the same X.
- **The excess is heterogeneous by scan and by beamtime.** On top of it sit a counting-scale part (faint
  points, the X-free runs) and about 2 % wild windows.
- **Under (b), which conditions:** beamtime is the only recorded one, with X 0–0.31 % (`conditional.csv`,
  rows `beamtime`). Within a run, the scan carries it, for reasons the data don't record.
- **Under (a), whether one X describes faint and bright alike:** no. The faint points carry about five times
  (a)'s inflation, weakly significant, and three runs have no X but a clear scale.
- **#457 step 5, a recipe for one new run:**
  1. Use C63's windows.
  2. Fit model (c) with the outlier part.
  3. Make 20 counting-only replays around a slab fit, with a spline as the check, and read the data against
     them.
  4. Take the interval from a bootstrap over scans, not from the replays alone, because X varies between
     scans.

  In the runs with fewer than about 200 bright windows (≥ 10⁵ counts per point), the replays' 84 % point
  of X is 0.05–0.16 % (0.3 % in Se105, 49 windows in all). That is as large as a typical X, so a run
  needs a few hundred bright windows for its own X.

## Limits

- **The truths bracket the leakage but don't pin it.** M is poor where the slab model fits poorly: median
  χ²/dof above 5 in S25d3, S5b3a, Sbee0, Sd5d4, Se105 and Secb8. Sbee0's faint replay reads 1.51 under M
  and 1.21 under S. S follows part of the noise. Where the two disagree, a run's faint-end reading is not
  decided.
- **Twenty replays:** p has a resolution of 0.05, and the bands are the replays' 16–84 %. That is the
  estimator's noise under counting alone, not a bootstrap over scans.
- **The shape test holds s at 1,** so a counting-scale part shows up there as X. The uniform fit reached
  its bound of 5 % in the rows dominated by wild windows (S1f8a, Sbee0, Sd53d and the pooled row), where
  its X means nothing.
- **Position** is counted from the scan start, taken as the last absorber change: the cache gives one
  absorber per scan. A change of anything else between scans is not seen.
- **One shared beamtime,** so per run and per beamtime cannot be separated.
- **Two repeat pairs** only.
- **Within-scan only, as C63:** a slow drift shared by neighbouring points is filtered out (C107), so X is
  a lower bound on the independent scatter.

## Files

| file | what |
|---|---|
| `runs.csv` | per run and pooled: the three models (s, X, π, Δln L), each with its replays' median and 16–84 % per truth; slab-fit χ²/dof |
| `s_by_counts.csv` | model (a)'s s by counts bin, per run and pooled, data and replays, ratio |
| `curve_shape.csv` | noise-free z² under M, M sharper and S, per run and bin; share of bright windows near a model minimum |
| `shape_bright.csv` | bright windows: kurtosis, uniform X, mixture X and π, Δln L, and their replays under both models |
| `hierarchy.csv` | X per scan as a population (μ, τ), per run and per beamtime, against τ under one X |
| `faint.csv` | faint s² − 1, data less replays, against the bright X² ⟨b/a⟩, pooled and per run |
| `conditional.csv` | steps 5 and 7 within cells: position, rate, Qz, counting time, beamtime |
| `predictors.csv`, `predictors_corr.csv` | model (b)'s X by predictor within counts strata; how the predictors move together, overall and within scans |
| `repeats.csv` | the two back-to-back pairs |
| `replay_check.csv` | synthetic: the replays against C63's `synth_series` on C63's layout (public, regenerable) |

**Regenerate.** These scripts are private, under `sample_data/private/xr/scripts/`, and need the private
runs:
1. `x457_prep.py` writes the slab fits and splines to `out/x457/prep.pkl`.
2. `x457_study.py` makes the windows, replays, shape, τ and per-window terms (`out/x457/study.pkl`).
3. `x457_tables.py docs/studies/excess_scatter/per_run` writes these tables.
4. `x457_check.py` writes `replay_check.csv`, which is synthetic only.

They import C63's estimators from `tests/tools/excess_scatter.py`, so the numbers come from the code C63
checked.
