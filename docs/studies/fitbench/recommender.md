# The hybrid recommender, on the held-out half

Written by `python -m fitbench recommender` (fitbench/recommend_report.py) from the held-out runs; not edited by hand. The recommender (tests/tools/xrf_recommend.py) recognises a series' conditions from its counts and what is stated about it (the line, the resolution, the calibration, the beam and the detector's Fano factor and Si escape, the elements' lines from the tables: what every engine is told), looks up the method for the experiment type in the rule table ([rules.md](rules.md)), and runs it, falling back in the table's order and then to the reader's own fit where a method gives no number.

**The rule table was built only on the tuning half of the bench** (fitbench.rules: every held-out condition's rows are dropped before anything is computed), and everything on this page is scored on the other half only: the synthetic conditions smooth, hard_strong, hard_12keV, fe_easy, counts_60, counts_200, counts_1000, counts_10000, zn_cu_1, ga_by_zn, fe_by_mn, br_14keV, er_L_10keV, offset_+0.02, gain_+0.003, shelf_0.5pc, fwhm_250, hard_wing0.5, measured_strong; the XFNTR curves xfntr_smooth_weak, xfntr_hard_12keV, xfntr_br_14keV, xfntr_measured; the real blanks E9.2-d, E6.1-d (the 9.2 and 6.1 keV beams only). No number here was seen by the table.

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

Per condition axis, on the held-out half: the level the condition's truth implies (fitbench.levels) against the level recognised from the spectra, each series once. "Wrong" counts a known truth recognised as another known level; "unknown" a known truth the recogniser could not tell (it says unknown rather than guess, mostly on the detector axis). A truth level that is unknown (the levels cannot tell it from the condition) is counted apart and never as an error.

Not run yet.

## The runs

From the repository root, in the fitting environment (each writes recommend_log.csv beside its scores). Sherpa's methods run only in its own environment, so the held-out runs leave them out: their rows above are the grid's part 4 on the same conditions (the same draws), and where the table names a Sherpa method the recommender falls back, which its log says.

- `heldout_synthetic` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --grid-name heldout_synthetic --conditions smooth,hard_strong,hard_12keV,fe_easy,counts_60,counts_200,counts_1000,counts_10000,zn_cu_1,ga_by_zn,fe_by_mn,br_14keV,er_L_10keV,offset_+0.02,gain_+0.003,shelf_0.5pc,fwhm_250,hard_wing0.5,measured_strong,xfntr_smooth_weak,xfntr_hard_12keV,xfntr_br_14keV,xfntr_measured --methods recommender:type=time_series,recommender:type=single_spectrum,recommender:type=xfntr,p1p3,p1p2p3,xeray:win=2/wt=0,xeray:series=1,xeray:win=2/wt=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,larch:scatter=full/each=0,larch:scatter=full/each=1,template:win=2/series=1,template:win=2/series=1/exp=10,template:win=2/series=0,bayes:win=2/series=1,bayes:win=2/series=1/prior=jeffreys,bayes:win=2/series=1/width=detector`
- `heldout_blanks` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --grid-name heldout_blanks --blanks E9.2-d,E6.1-d --methods recommender:type=time_series,recommender:type=single_spectrum,recommender:type=detection_limit,p1p3,p1p2p3,p1p3+credible,xeray:win=2/wt=0,xeray:series=1,xeray:win=2/wt=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=1/bg=s30,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1,larch:scatter=full/each=0,template:win=2/series=1,template:win=2/series=1/terr=1,template:win=2/series=0,template:win=2/series=1/smooth=5,bayes:win=2/series=1,bayes:win=2/series=1/width=detector`

The page: `python -m fitbench recommender`.
