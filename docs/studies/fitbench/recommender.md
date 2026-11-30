# The hybrid recommender, on the held-out half

Written by `python -m fitbench recommender` (fitbench/recommend_report.py) from the held-out runs; not edited by hand. Two recommenders are scored. **The bench's recommender** (tests/tools/xrf_recommend.py) recognises a series' conditions from its counts and what is stated about it (the line, the resolution, the calibration, the beam and the detector's Fano factor and Si escape, the elements' lines from the tables: what every engine is told), looks up the method for the experiment type in the rule table ([rules.md](rules.md)), and runs it with every method the bench has, falling back in the table's order and then to the reader's own fit where a method gives no number. **The reader's option** (`recommender:type=<type>/reader=1`) is the reader's own code path, lss_core.fluorescence.fit_line_series_recommended, as the reader's Fit lines runs it with the preference on: only the reader's own fits, through the reader's copy of the table, with no neighbours stated, the detector's noise as set, and the reader's default (p1p3 with the line check) as the last resort. The reader's preference points to its row.

**The rule table was built only on the tuning half of the bench** (fitbench.rules: every held-out condition's rows are dropped before anything is computed), and everything on this page is scored on the other half only: the synthetic conditions smooth, hard_strong, hard_12keV, fe_easy, counts_60, counts_200, counts_1000, counts_10000, zn_cu_1, ga_by_zn, fe_by_mn, br_14keV, er_L_10keV, offset_+0.02, gain_+0.003, shelf_0.5pc, fwhm_250, hard_wing0.5, measured_strong; the XFNTR curves xfntr_smooth_weak, xfntr_hard_12keV, xfntr_br_14keV, xfntr_measured; the real blanks E9.2-d, E6.1-d (the 9.2 and 6.1 keV beams only). The recogniser's thresholds (lss_core/xrf_conditions.py) were set on the tuning half's spectra only, too; its recognition there is in the last section but one. No number here was seen by the table or by the recogniser's thresholds.

How each number is made: each method's calibrated estimates on each held-out condition are scored as on the equal-terms page (|bias|, SD, |pull SD − 1|, |coverage − 0.68|, ...: how far from ideal, lower is better). The recommender divides each method it runs by that method's own calibration, as the bench calibrates every engine, so its numbers are in photons too. A cell is the median of those distances over the held-out conditions where every row gives the score, and in brackets on how many of them the row is the nearest to ideal. The engines' best variants were chosen by the equal-terms page from both halves, which favours them, not the recommender.

## Where it stands on the held-out half

### Burn test, synthetic spectra

Not run yet: the held-out run `heldout_synthetic` has no results.

### Single spectrum, synthetic spectra

Not run yet: the held-out run `heldout_synthetic` has no results.

### XFNTR curve, synthetic spectra

Not run yet: the held-out run `heldout_synthetic` has no results.

### Burn test, real blanks with a synthetic line

Not run yet: the held-out run `heldout_blanks` has no results.

### Single spectrum, real blanks with a synthetic line

Not run yet: the held-out run `heldout_blanks` has no results.

### Detection limit, real blanks with a synthetic line

Not run yet: the held-out run `heldout_blanks` has no results.

## How often it chose each method

Not run yet: no held-out run has a recommend_log.csv.

## Its recognition errors

Per condition axis, on the held-out half: the level the condition's truth implies (fitbench.levels) against the level recognised from the spectra, each series once. "Wrong" counts a known truth recognised as another known level; "unknown" a known truth the recogniser could not tell (it says unknown rather than guess, mostly on the detector axis). A truth level that is unknown (the levels cannot tell it from the condition) is counted apart and never as an error. This is the bench's recommender's recognition (the reader's option states no neighbours, so its neighbours axis is unknown).

Not run yet.

## Its recognition on the tuning half

Where the recogniser's own thresholds were set (lss_core/xrf_conditions.py's docstring says how and from which numbers): the bench's tuning half only, the synthetic spectra's tuning conditions, the tuning XFNTR curves and the tuning blanks' conditions with a line, the bench's own draws (replicates 0-4 of each synthetic condition and curve, 0-1 of each blank's), recognised as the recommender does. Counted as on the held-out half above. From `docs/studies/fitbench/recognition_tuning.csv`, written by `python tests/tools/xrf_recommend.py --tuning-recognition`.

**The calibration axis on the real blanks.** It reads 80 of the 112 tuning real-blank series as offset_error. Its threshold (CALIBRATION_OFF) was set on synthetic spectra, whose energy scale is known; the real blanks' truth is unknown (the levels cannot tell it from the condition), so these calls are neither right nor wrong here, and the lookup on the real blanks leans on that axis: most of them take the cells of an energy offset.

### Synthetic spectra

| Axis | Series | Truth known | Wrong | Unknown |
|---|---|---|---|---|
| signal | 140 | 110 | 8 (7 %) | 0 (0 %) |
| scatter proximity | 140 | 120 | 0 (0 %) | 0 (0 %) |
| family lines | 140 | 5 | 5 (100 %) | 0 (0 %) |
| neighbours | 140 | 110 | 0 (0 %) | 0 (0 %) |
| detector | 140 | 60 | 0 (0 %) | 56 (93 %) |
| calibration | 140 | 120 | 5 (4 %) | 5 (4 %) |
| series | 140 | 140 | 0 (0 %) | 0 (0 %) |

The confusion (truth → recognised: series):

| Axis | Truth → recognised |
|---|---|
| signal | high → high: 5; low → low: 5; mid → high: 4; mid → low: 4; mid → mid: 92; unknown → high: 20; unknown → mid: 10 |
| scatter proximity | far → far: 120; unknown → far: 20 |
| family lines | family_in_window → single: 5; unknown → family_beside_window: 5; unknown → single: 130 |
| neighbours | nearby_strong → nearby_strong: 5; none → none: 100; overlapping → overlapping: 5; unknown → nearby_strong: 5; unknown → nearby_weak: 10; unknown → none: 15 |
| detector | tailed → tailed: 4; tailed → unknown: 56; unknown → gaussian: 20; unknown → tailed: 5; unknown → unknown: 55 |
| calibration | exact → exact: 105; exact → unknown: 5; gain_error → offset_error: 5; offset_error → offset_error: 5; unknown → exact: 20 |
| series | changing → changing: 20; single → single: 5; stable → stable: 115 |

### Real blanks with a synthetic line

| Axis | Series | Truth known | Wrong | Unknown |
|---|---|---|---|---|
| signal | 112 | 112 | 11 (10 %) | 0 (0 %) |
| scatter proximity | 112 | 112 | 0 (0 %) | 0 (0 %) |
| family lines | 112 | 0 | 0 (–) | 0 (–) |
| neighbours | 112 | 0 | 0 (–) | 0 (–) |
| detector | 112 | 112 | 0 (0 %) | 106 (95 %) |
| calibration | 112 | 0 | 0 (–) | 0 (–) |
| series | 112 | 112 | 0 (0 %) | 0 (0 %) |

The confusion (truth → recognised: series):

| Axis | Truth → recognised |
|---|---|
| signal | high → high: 14; mid → high: 4; mid → low: 7; mid → mid: 87 |
| scatter proximity | far → far: 96; near → near: 16 |
| family lines | unknown → family_beside_window: 60; unknown → single: 52 |
| neighbours | unknown → none: 112 |
| detector | tailed → tailed: 6; tailed → unknown: 106 |
| calibration | unknown → exact: 32; unknown → offset_error: 80 |
| series | stable → stable: 112 |

## The runs

From the repository root, in the fitting environment (each writes recommend_log.csv beside its scores). Sherpa's methods run only in its own environment, so the held-out runs leave them out: their rows above are the grid's part 4 on the same conditions (the same draws).

- `heldout_synthetic` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --grid-name heldout_synthetic --conditions smooth,hard_strong,hard_12keV,fe_easy,counts_60,counts_200,counts_1000,counts_10000,zn_cu_1,ga_by_zn,fe_by_mn,br_14keV,er_L_10keV,offset_+0.02,gain_+0.003,shelf_0.5pc,fwhm_250,hard_wing0.5,measured_strong,xfntr_smooth_weak,xfntr_hard_12keV,xfntr_br_14keV,xfntr_measured --methods recommender:type=time_series,recommender:type=single_spectrum,recommender:type=xfntr,recommender:type=time_series/reader=1,recommender:type=single_spectrum/reader=1,recommender:type=xfntr/reader=1,p1p3,p1p2p3,xeray:win=2/wt=0,xeray:series=1,xeray:win=2/wt=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,larch:scatter=full/each=0,larch:scatter=full/each=1,template:win=2/series=1,template:win=2/series=1/exp=10,template:win=2/series=0,bayes:win=2/series=1,bayes:win=2/series=1/prior=jeffreys,bayes:win=2/series=1/width=detector`
- `heldout_blanks` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --grid-name heldout_blanks --blanks E9.2-d,E6.1-d --methods recommender:type=time_series,recommender:type=single_spectrum,recommender:type=detection_limit,recommender:type=time_series/reader=1,recommender:type=single_spectrum/reader=1,p1p3,p1p2p3,p1p3+credible,xeray:win=2/wt=0,xeray:series=1,xeray:win=2/wt=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=1/bg=s30,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1,larch:scatter=full/each=0,template:win=2/series=1,template:win=2/series=1/terr=1,template:win=2/series=0,template:win=2/series=1/smooth=5,bayes:win=2/series=1,bayes:win=2/series=1/width=detector`

The page: `python -m fitbench recommender`.
