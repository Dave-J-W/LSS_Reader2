# The hybrid recommender, on the held-out half

Written by `python -m fitbench recommender` (fitbench/recommend_report.py) from the held-out runs; not edited by hand. Two recommenders are scored. **The bench's recommender** (tests/tools/xrf_recommend.py) recognises a series' conditions from its counts and what is stated about it (the line, the resolution, the calibration, the beam and the detector's Fano factor and Si escape, the elements' lines from the tables: what every engine is told), looks up the method for the experiment type in the rule table ([rules.md](rules.md)), and runs it with every method the bench has, falling back in the table's order and then to the reader's own fit where a method gives no number. **The reader's option** (`recommender:type=<type>/reader=1`) is the reader's own code path, lss_core.fluorescence.fit_line_series_recommended, as the reader's Fit lines runs it with the preference on: only the reader's own fits, through the reader's copy of the table, with no neighbours stated, the detector's noise as set, and the reader's default (p1p3 with the line check) as the last resort. The reader's preference points to its row.

**The rule table was built only on the tuning half of the bench** (fitbench.rules: every held-out condition's rows are dropped before anything is computed), and everything on this page is scored on the other half only: the synthetic conditions smooth, hard_strong, hard_12keV, fe_easy, counts_60, counts_200, counts_1000, counts_10000, zn_cu_1, ga_by_zn, fe_by_mn, br_14keV, er_L_10keV, offset_+0.02, gain_+0.003, shelf_0.5pc, fwhm_250, hard_wing0.5, measured_strong; the XFNTR curves xfntr_smooth_weak, xfntr_hard_12keV, xfntr_br_14keV, xfntr_measured; the trend series smooth|tau3x, hard|tau3x, counts_300|tau3x and the detection limit's conditions hard, measured of the experiment types' tools; the real blanks E9.2-d, E6.1-d (the 9.2 and 6.1 keV beams only). The recogniser's thresholds (lss_core/xrf_conditions.py) were set on the tuning half's spectra only, too; its recognition there is in the last section but one. No number here was seen by the table or by the recogniser's thresholds.

The time series and the detection limit are each scored twice, in sections of their own, as the equal-terms page scores them: by the experiment types' series (the rate over a series of a line that decays; the false alarms, the power at the empirical threshold and the calibrated p-values), which is how the rule table chose their methods on the tuning half, from the held-out types runs; and by the grid's spectra (each spectrum's estimate; the false signal on the bare blanks), from the held-out grid runs.

How each number is made: each method's calibrated estimates on each held-out condition are scored as on the equal-terms page (|bias|, SD, |pull SD − 1|, |coverage − 0.68|, ...: how far from ideal, lower is better). The recommender divides each method it runs by that method's own calibration, as the bench calibrates every engine, so its numbers are in photons too. A cell is the median of those distances over the held-out conditions where every row gives the score, and in brackets on how many of them the row is the nearest to ideal. The engines' best variants were chosen by the equal-terms page from both halves, which favours them, not the recommender.

## Where it stands on the held-out half

### Burn test, synthetic spectra: the rate over the series (the experiment types' runs)

| Row | Method | From | |rate bias| (fraction of the true rate; 2 series conditions) | rate SD (fraction of the true rate; 2 series conditions) | |rate pull SD − 1| (no unit; 2 series conditions) | failure rate (fraction of spectra; 3 series conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=time_series` | heldout_types_synthetic | 0.0153 (1) | 0.229 (0) | 0.167 (0) | 0 (3) |
| **the reader's option** | `recommender:type=time_series/reader=1` | heldout_types_synthetic | 0.322 (0) | 1.38 (0) | 2.55 (0) | 0 (2) |
| reader, base | `p1p3` | heldout_types_synthetic | 0.0195 (0) | 0.263 (0) | 0.141 (0) | 0 (2) |
| reader, best variant | `p1p2p3` | heldout_types_synthetic | 0.0202 (0) | 0.267 (0) | 0.147 (0) | 0 (2) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_types_synthetic | 0.169 (0) | 0.284 (0) | 0.305 (0) | 0 (3) |
| XeRay, best variant | `xeray:win=2/wt=1` | heldout_types_synthetic | 0.139 (0) | 0.27 (0) | 0.0929 (1) | 0 (3) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_types_synthetic | 0.0598 (0) | 0.267 (0) | 0.538 (0) | 0 (3) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_types_synthetic | 1.53 (0) | 0.514 (0) | 0.183 (0) | 0 (3) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=model` | heldout_types_synthetic | 1.05 (0) | 0.356 (0) | 0.252 (0) | 0 (3) |
| Larch, base | `larch:scatter=full/each=0` | heldout_types_synthetic | 0.0919 (0) | 0.249 (0) | 0.471 (0) | 0 (3) |
| Template fit, base | `template:win=2/series=1` | heldout_types_synthetic | 0.0611 (0) | 0.197 (2) | 0.116 (0) | 0 (3) |
| Template fit, best variant | `template:win=2/series=1/exp=10` | heldout_types_synthetic | 0.0271 (0) | 0.232 (0) | 0.16 (0) | 0 (3) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_types_synthetic | 0.0168 (0) | 0.26 (0) | 0.148 (0) | 0 (3) |
| Bayesian fit, best variant | `bayes:win=2/series=1/width=detector` | heldout_types_synthetic | 0.0198 (0) | 0.267 (0) | 0.142 (0) | 0 (3) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | types_synthetic_4 | 0.019 (0) | 0.265 (0) | 0.143 (0) | 0 (3) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | types_synthetic_4 | 0.0612 (0) | 0.197 (0) | 0.12 (0) | 0 (3) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | types_synthetic_4 | 0.0105 (1) | 0.198 (0) | 0.0375 (1) | 0 (3) |

On |rate bias| the bench's recommender is second of 17 rows (median 0.0153 over 2 held-out series conditions).

On |rate bias| the reader's option is 15th of 17 rows (median 0.322 over 2 held-out series conditions).

### Burn test, synthetic spectra: each spectrum's estimate (the grid runs)

| Row | Method | From | |bias| (fraction of the truth; 18 conditions) | SD (fraction of the truth; 18 conditions) | |pull SD − 1| (no unit; 18 conditions) | failure rate (fraction of spectra; 19 conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=time_series` | heldout_synthetic | 0.0103 (2) | 0.0852 (0) | 0.373 (0) | 0 (19) |
| **the reader's option** | `recommender:type=time_series/reader=1` | heldout_synthetic | 0.0314 (1) | 0.098 (0) | 0.172 (1) | 0 (13) |
| reader, base | `p1p3` | heldout_synthetic | 0.0536 (1) | 0.102 (0) | 0.136 (0) | 0 (12) |
| reader, best variant | `p1p2p3` | heldout_synthetic | 0.0253 (1) | 0.0852 (0) | 0.0696 (2) | 0 (13) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_synthetic | 0.213 (0) | 0.0804 (0) | 0.715 (0) | 0 (19) |
| XeRay, best variant | `xeray:win=2/wt=1` | heldout_synthetic | 0.148 (0) | 0.125 (1) | 0.234 (3) | 0 (19) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_synthetic | 0.136 (0) | 0.0709 (0) | 0.536 (0) | 0 (19) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_synthetic | 0.56 (0) | 0.031 (10) | 0.567 (0) | 0 (19) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=data/range=narrow` | heldout_synthetic | 0.246 (0) | 0.0407 (4) | 0.432 (1) | 0 (19) |
| Larch, base | `larch:scatter=full/each=0` | heldout_synthetic | 0.166 (0) | 0.148 (0) | 2.74 (0) | 0 (19) |
| Template fit, base | `template:win=2/series=1` | heldout_synthetic | 0.0661 (0) | 0.0832 (0) | 0.281 (1) | 0 (19) |
| Template fit, best variant | `template:win=2/series=1/exp=10` | heldout_synthetic | 0.00757 (6) | 0.0656 (6) | 0.0598 (3) | 0 (19) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_synthetic | 0.032 (2) | 0.101 (0) | 0.122 (0) | 0 (19) |
| Bayesian fit, best variant | `bayes:win=2/series=1/width=detector` | heldout_synthetic | 0.0197 (3) | 0.0911 (0) | 0.0326 (4) | 0 (19) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | grid_synthetic_4 | 0.0525 (1) | 0.102 (0) | 0.0813 (2) | 0 (19) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | grid_synthetic_4 | 0.0661 (0) | 0.0831 (0) | 0.284 (0) | 0 (19) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | grid_synthetic_4 | 0.0237 (2) | 0.0717 (1) | 0.0668 (1) | 0 (19) |

On |bias| the bench's recommender is second of 17 rows (median 0.0103 over 18 held-out conditions).

On |bias| the reader's option is 6th of 17 rows (median 0.0314 over 18 held-out conditions).

### Single spectrum, synthetic spectra

| Row | Method | From | |bias| (fraction of the truth; 18 conditions) | |coverage − 0.68| (fraction of spectra; 14 conditions) | |pull SD − 1| (no unit; 14 conditions) | failure rate (fraction of spectra; 19 conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=single_spectrum` | heldout_synthetic | 0.0162 (4) | 0.128 (2) | 0.135 (1) | 0 (19) |
| **the reader's option** | `recommender:type=single_spectrum/reader=1` | heldout_synthetic | 0.0356 (3) | 0.167 (3) | 0.0715 (3) | 0 (12) |
| reader, base | `p1p3` | heldout_synthetic | 0.0536 (1) | 0.231 (0) | 0.145 (0) | 0 (12) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_synthetic | 0.213 (0) | 0.32 (2) | 0.86 (0) | 0 (19) |
| XeRay, best variant | `xeray:win=2/wt=1` | heldout_synthetic | 0.148 (0) | 0.445 (1) | 0.586 (2) | 0 (19) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_synthetic | 0.136 (0) | 0.625 (0) | 0.541 (0) | 0 (19) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_synthetic | 0.56 (0) | 0.68 (0) | 0.663 (0) | 0 (19) |
| Larch, base | `larch:scatter=full/each=0` | heldout_synthetic | 0.166 (1) | 0.653 (0) | 3.15 (0) | 0 (19) |
| Larch, best variant | `larch:scatter=full/each=1` | heldout_synthetic | 0.382 (0) | 0.302 (1) | 0.522 (0) | 0 (19) |
| Template fit, base | `template:win=2/series=1` | heldout_synthetic | 0.0661 (0) | 0.353 (0) | 0.308 (0) | 0 (19) |
| Template fit, best variant | `template:win=2/series=0` | heldout_synthetic | 0.0736 (1) | 0.298 (0) | 0.259 (0) | 0 (19) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_synthetic | 0.032 (1) | 0.168 (0) | 0.128 (0) | 0 (19) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | grid_synthetic_4 | 0.0525 (1) | 0.413 (0) | 0.108 (3) | 0 (19) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=poly/series=0` | grid_synthetic_4 | 0.0798 (0) | 0.258 (1) | 0.118 (3) | 0 (19) |
| Sherpa, second base | `sherpa:stat=cash/bkg=template` | grid_synthetic_4 | 0.0661 (0) | 0.353 (0) | 0.311 (0) | 0 (19) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | grid_synthetic_4 | 0.0237 (7) | 0.0925 (7) | 0.0681 (2) | 0 (19) |

On |bias| the bench's recommender is first of 16 rows (median 0.0162 over 18 held-out conditions).

On |bias| the reader's option is 4th of 16 rows (median 0.0356 over 18 held-out conditions).

### XFNTR curve, synthetic spectra

| Row | Method | From | |worst point| (fraction of the truth; 4 curves) | |χ²/dof − ν/(ν − 2)| (per degree of freedom; 4 curves) | |pull SD − 1| (no unit; 4 curves) | failure rate (fraction of spectra; 4 curves) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=xfntr` | heldout_synthetic | 0.0205 (0) | 0.976 (0) | 0.0803 (0) | 0 (4) |
| **the reader's option** | `recommender:type=xfntr/reader=1` | heldout_synthetic | 0.0158 (0) | 0.272 (0) | 0.0423 (2) | 0 (4) |
| reader, base | `p1p3` | heldout_synthetic | 0.0158 (0) | 0.272 (0) | 0.0912 (0) | 0 (4) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_synthetic | 0.145 (1) | 62.1 (1) | 0.864 (0) | 0 (4) |
| XeRay, best variant | `xeray:series=1` | heldout_synthetic | 0.0881 (0) | 19.5 (0) | 0.922 (0) | 0 (4) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_synthetic | 0.126 (0) | 64.1 (0) | 3.02 (0) | 0 (4) |
| PyMca, best variant | `pymca:tails=0/bg=s30/range=narrow` | heldout_synthetic | 0.0713 (0) | 18.7 (0) | 1.02 (0) | 0 (4) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_synthetic | 0.35 (0) | 298 (0) | 4.42 (0) | 0 (4) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=data/range=narrow` | heldout_synthetic | 0.17 (0) | 30 (0) | 2.43 (0) | 0 (4) |
| Larch, base | `larch:scatter=full/each=0` | heldout_synthetic | 0.0611 (0) | 38.9 (0) | 5.94 (0) | 0 (4) |
| Template fit, base | `template:win=2/series=1` | heldout_synthetic | 0.0205 (0) | 0.976 (0) | 0.13 (0) | 0 (4) |
| Template fit, best variant | `template:win=2/series=1/exp=10` | heldout_synthetic | 0.0114 (3) | 0.33 (0) | 0.0812 (0) | 0 (4) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_synthetic | 0.0141 (0) | 0.395 (0) | 0.0981 (0) | 0 (4) |
| Bayesian fit, best variant | `bayes:win=2/series=1/prior=jeffreys` | heldout_synthetic | 0.0139 (0) | 0.385 (1) | 0.0922 (0) | 0 (4) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | grid_synthetic_4 | 0.0268 (0) | 0.522 (0) | 0.122 (0) | 0 (4) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | grid_synthetic_4 | 0.0205 (0) | 0.976 (0) | 0.13 (0) | 0 (4) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | grid_synthetic_4 | 0.0137 (0) | 0.242 (2) | 0.0708 (2) | 0 (4) |

On |worst point| the bench's recommender is 7th of 17 rows (median 0.0205 over 4 held-out curves).

On |worst point| the reader's option is 5th of 17 rows (median 0.0158 over 4 held-out curves).

### Detection limit, synthetic spectra: false alarms, detection power and calibrated p-values (the experiment types' runs)

| Row | Method | From | |false alarms − 0.05| (fraction of bare spectra; 2 conditions) | 1 − detection power (fraction of spectra; 2 conditions) | KS distance (no unit; 2 conditions) | failure rate (fraction of spectra; 2 conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=detection_limit` | heldout_types_synthetic | 0.05 (0) | 0.795 (0) | 0.925 (0) | 0 (2) |
| reader, base | `p1p3` | heldout_types_synthetic | 0.297 (0) | 0.978 (0) | 0.65 (0) | 0.719 (0) |
| reader, best variant | `readereach:m=p1p3` | heldout_types_synthetic | 0.255 (0) | 0.95 (0) | 0.665 (0) | 0.654 (0) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_types_synthetic | 0.05 (0) | 0.992 (0) | 0.711 (0) | 0 (2) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_types_synthetic | 0.95 (0) | 0.93 (0) | 1 (0) | 0 (2) |
| PyMca, best variant | `pymca:tails=0/bg=c2` | heldout_types_synthetic | 0.95 (0) | 0.562 (1) | 1 (0) | 0 (2) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_types_synthetic | 0.05 (0) | 1 (0) | 0.5 (0) | 0 (2) |
| Larch, base | `larch:scatter=full/each=0` | heldout_types_synthetic | 0.95 (0) | 0.568 (1) | 1 (0) | 0 (2) |
| Template fit, base | `template:win=2/series=1` | heldout_types_synthetic | 0.36 (0) | 0.812 (0) | 0.389 (0) | 0 (2) |
| Template fit, best variant | `template:win=2/series=1/exp=10` | heldout_types_synthetic | 0.04 (2) | 0.633 (0) | 0.0989 (1) | 0 (2) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_types_synthetic | 0.945 (0) | 0.93 (0) | 0.969 (0) | 0 (2) |
| Bayesian fit, best variant | `bayes:win=2/series=1/width=detector` | heldout_types_synthetic | 0.872 (0) | 0.94 (0) | 0.925 (0) | 0 (2) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | types_synthetic_4 | 0.757 (0) | 0.815 (0) | 0.807 (0) | 0 (2) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | types_synthetic_4 | 0.412 (0) | 0.82 (0) | 0.476 (0) | 0 (2) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | types_synthetic_4 | 0.0625 (1) | 0.78 (0) | 0.176 (1) | 0 (2) |

On |false alarms − 0.05| the bench's recommender is second of 15 rows (median 0.05 over 2 held-out conditions).

### Burn test, real blanks with a synthetic line: the rate over the series (the experiment types' runs)

| Row | Method | From | |rate bias| (fraction of the true rate; 10 series conditions) | rate SD (fraction of the true rate; 10 series conditions) | |rate pull SD − 1| (no unit; 10 series conditions) | failure rate (fraction of spectra; 10 series conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=time_series` | heldout_types_blanks | 0.022 (1) | 0.0672 (0) | 0.0768 (2) | 0 (10) |
| **the reader's option** | `recommender:type=time_series/reader=1` | heldout_types_blanks | 0.0244 (1) | 0.0913 (0) | 0.112 (1) | 0 (10) |
| reader, base | `p1p3` | heldout_types_blanks | 0.0222 (0) | 0.0907 (0) | 0.0927 (1) | 0 (10) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_types_blanks | 0.0971 (0) | 0.0952 (0) | 0.153 (1) | 0 (10) |
| XeRay, best variant | `xeray:series=1` | heldout_types_blanks | 0.058 (1) | 0.0736 (1) | 0.214 (0) | 0 (10) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_types_blanks | 0.123 (0) | 0.0738 (0) | 0.473 (0) | 0 (10) |
| PyMca, best variant | `pymca:tails=0/bg=s30/range=narrow` | heldout_types_blanks | 0.0642 (1) | 0.089 (0) | 0.258 (0) | 0 (10) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_types_blanks | 0.0884 (0) | 0.0617 (3) | 0.2 (0) | 0 (10) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=data/range=narrow` | heldout_types_blanks | 0.0249 (2) | 0.0711 (1) | 0.18 (1) | 0 (10) |
| Larch, base | `larch:scatter=full/each=0` | heldout_types_blanks | 0.12 (0) | 0.0978 (1) | 0.249 (1) | 0 (10) |
| Template fit, base | `template:win=2/series=1` | heldout_types_blanks | 0.0164 (1) | 0.0671 (0) | 0.051 (1) | 0 (10) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_types_blanks | 0.0237 (0) | 0.088 (0) | 0.0956 (0) | 0 (10) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | types_blanks_4 | 0.0346 (0) | 0.0915 (0) | 0.102 (0) | 0 (10) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | types_blanks_4 | 0.0164 (0) | 0.0671 (0) | 0.0518 (0) | 0 (10) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | types_blanks_4 | 0.0235 (3) | 0.064 (4) | 0.149 (2) | 0 (10) |

On |rate bias| the bench's recommender is third of 15 rows (median 0.022 over 10 held-out series conditions).

On |rate bias| the reader's option is 7th of 15 rows (median 0.0244 over 10 held-out series conditions).

### Burn test, real blanks with a synthetic line: each spectrum's estimate (the grid runs)

| Row | Method | From | |bias| (fraction of the truth; 32 conditions) | SD (fraction of the truth; 32 conditions) | |pull SD − 1| (no unit; 27 conditions) | failure rate (fraction of spectra; 40 conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=time_series` | heldout_blanks | 0.0888 (2) | 0.0929 (0) | 0.344 (0) | 0 (40) |
| **the reader's option** | `recommender:type=time_series/reader=1` | heldout_blanks | 0.0849 (1) | 0.0945 (0) | 0.0947 (2) | 0 (34) |
| reader, base | `p1p3` | heldout_blanks | 0.152 (1) | 0.0939 (1) | 0.164 (1) | 0 (31) |
| reader, best variant | `p1p2p3` | heldout_blanks | 0.0765 (6) | 0.0953 (0) | 0.0604 (5) | 0 (34) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_blanks | 0.385 (2) | 0.0741 (0) | 0.231 (1) | 0 (40) |
| XeRay, best variant | `xeray:series=1` | heldout_blanks | 0.567 (0) | 0.0655 (5) | 0.247 (2) | 0 (40) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_blanks | 0.171 (4) | 0.0763 (3) | 0.526 (0) | 0 (40) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_blanks | 0.208 (0) | 0.0747 (2) | 0.354 (0) | 0 (40) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=data/esc=1` | heldout_blanks | 0.0709 (5) | 0.0745 (4) | 0.402 (0) | 0 (40) |
| Larch, base | `larch:scatter=full/each=0` | heldout_blanks | 0.428 (1) | 0.217 (4) | 16.3 (0) | 0 (40) |
| Template fit, base | `template:win=2/series=1` | heldout_blanks | 0.153 (0) | 0.098 (0) | 0.413 (0) | 0 (40) |
| Template fit, best variant | `template:win=2/series=1/terr=1` | heldout_blanks | 0.153 (0) | 0.098 (0) | 0.113 (0) | 0 (40) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_blanks | 0.259 (1) | 0.0938 (1) | 0.11 (1) | 0 (40) |
| Bayesian fit, best variant | `bayes:win=2/series=1/width=detector` | heldout_blanks | 0.0686 (2) | 0.0931 (0) | 0.0419 (8) | 0 (40) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | grid_blanks_4 | 0.107 (3) | 0.113 (0) | 0.0834 (0) | 0 (40) |
| Sherpa, second base | `sherpa:stat=cash/bkg=template` | grid_blanks_4 | 0.134 (1) | 0.098 (0) | 0.5 (0) | 0 (40) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | grid_blanks_4 | 0.0694 (3) | 0.069 (12) | 0.0648 (7) | 0 (40) |

On |bias| the bench's recommender is 6th of 17 rows (median 0.0888 over 32 held-out conditions).

On |bias| the reader's option is 5th of 17 rows (median 0.0849 over 32 held-out conditions).

### Single spectrum, real blanks with a synthetic line

| Row | Method | From | |bias| (fraction of the truth; 32 conditions) | |coverage − 0.68| (fraction of spectra; 27 conditions) | |pull SD − 1| (no unit; 27 conditions) | failure rate (fraction of spectra; 40 conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=single_spectrum` | heldout_blanks | 0.0732 (6) | 0.085 (8) | 0.0684 (2) | 0 (40) |
| **the reader's option** | `recommender:type=single_spectrum/reader=1` | heldout_blanks | 0.0919 (1) | 0.135 (3) | 0.0474 (7) | 0 (28) |
| reader, base | `p1p3` | heldout_blanks | 0.152 (2) | 0.28 (2) | 0.164 (1) | 0 (31) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_blanks | 0.385 (1) | 0.6 (1) | 0.231 (0) | 0 (40) |
| XeRay, best variant | `xeray:win=2/wt=1` | heldout_blanks | 0.381 (1) | 0.645 (0) | 0.12 (4) | 0 (40) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_blanks | 0.171 (4) | 0.41 (2) | 0.526 (0) | 0 (40) |
| PyMca, best variant | `pymca:tails=0/bg=s30/range=narrow` | heldout_blanks | 0.183 (0) | 0.435 (0) | 0.381 (0) | 0 (40) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_blanks | 0.208 (2) | 0.68 (0) | 0.354 (0) | 0 (40) |
| Larch, base | `larch:scatter=full/each=0` | heldout_blanks | 0.428 (1) | 0.67 (0) | 16.3 (0) | 0 (40) |
| Template fit, base | `template:win=2/series=1` | heldout_blanks | 0.153 (0) | 0.305 (0) | 0.413 (0) | 0 (40) |
| Template fit, best variant | `template:win=2/series=0` | heldout_blanks | 0.135 (2) | 0.26 (3) | 0.235 (0) | 0 (40) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_blanks | 0.259 (1) | 0.29 (1) | 0.11 (2) | 0 (40) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | grid_blanks_4 | 0.107 (2) | 0.535 (1) | 0.0834 (1) | 0 (40) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=poly/series=0` | grid_blanks_4 | 0.234 (2) | 0.29 (5) | 0.15 (4) | 0 (40) |
| Sherpa, second base | `sherpa:stat=cash/bkg=template` | grid_blanks_4 | 0.134 (2) | 0.35 (0) | 0.5 (0) | 0 (40) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | grid_blanks_4 | 0.0694 (5) | 0.315 (4) | 0.0648 (6) | 0 (40) |

On |bias| the bench's recommender is second of 16 rows (median 0.0732 over 32 held-out conditions).

On |bias| the reader's option is third of 16 rows (median 0.0919 over 32 held-out conditions).

### Detection limit, real blanks with a synthetic line: false alarms, detection power and calibrated p-values (the experiment types' runs)

| Row | Method | From | |false alarms − 0.05| (fraction of bare spectra; 10 conditions) | 1 − detection power (fraction of spectra; 10 conditions) | KS distance (no unit; 10 conditions) | failure rate (fraction of spectra; 10 conditions) |
|---|---|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=detection_limit` | heldout_types_blanks | 0.05 (2) | 0.945 (1) | 0.799 (0) | 0 (8) |
| reader, base | `p1p3` | heldout_types_blanks | 0.133 (1) | 0.917 (0) | 0.525 (1) | 0.306 (0) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_types_blanks | 0.05 (1) | 0.98 (0) | 0.559 (0) | 0 (7) |
| XeRay, best variant | `xeray` | heldout_types_blanks | 0.95 (0) | 0.607 (1) | 1 (0) | 0 (10) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_types_blanks | 0.95 (0) | 0.7 (0) | 1 (0) | 0 (10) |
| PyMca, best variant | `pymca:tails=0/bg=c2` | heldout_types_blanks | 0.425 (0) | 0.585 (1) | 0.592 (0) | 0 (10) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_types_blanks | 0.925 (0) | 0.508 (2) | 0.957 (0) | 0 (10) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=data/esc=1` | heldout_types_blanks | 0.245 (0) | 0.532 (4) | 0.5 (0) | 0 (10) |
| Larch, base | `larch:scatter=full/each=0` | heldout_types_blanks | 0.782 (1) | 0.893 (0) | 0.865 (0) | 0 (10) |
| Template fit, base | `template:win=2/series=1` | heldout_types_blanks | 0.482 (1) | 0.535 (0) | 0.609 (0) | 0 (10) |
| Template fit, best variant | `template:win=2/series=1/terr=1` | heldout_types_blanks | 0.045 (2) | 0.468 (0) | 0.391 (4) | 0 (10) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_types_blanks | 0.35 (0) | 0.72 (0) | 0.827 (0) | 0 (10) |
| Bayesian fit, best variant | `bayes:win=2/series=1/prior=jeffreys` | heldout_types_blanks | 0.12 (0) | 0.788 (1) | 0.685 (0) | 0.000625 (5) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | types_blanks_4 | 0.9 (0) | 0.893 (0) | 0.932 (0) | 0 (10) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | types_blanks_4 | 0.52 (0) | 0.53 (0) | 0.572 (0) | 0 (10) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | types_blanks_4 | 0.05 (3) | 0.448 (2) | 0.322 (5) | 0 (9) |

On |false alarms − 0.05| the bench's recommender is second of 16 rows (median 0.05 over 10 held-out conditions).

### Detection limit, real blanks with a synthetic line: the false signal (the grid runs)

| Row | Method | From | detection threshold (photons per 100 background counts in the box; 8 bare-blank conditions) | failure rate (fraction of spectra; 10 bare-blank conditions) |
|---|---|---|---|---|
| **the bench's recommender** | `recommender:type=detection_limit` | heldout_blanks | 96.7 (0) | 0 (10) |
| reader, base | `p1p3` | heldout_blanks | 49 (0) | 0.1 (3) |
| reader, best variant | `p1p3+credible` | heldout_blanks | 0 (5) | 0.375 (1) |
| XeRay, base | `xeray:win=2/wt=0` | heldout_blanks | 44.8 (0) | 0 (10) |
| XeRay, best variant | `xeray:series=1` | heldout_blanks | 39.8 (0) | 0 (10) |
| PyMca, base | `pymca:tails=0/bg=s30` | heldout_blanks | 24.7 (0) | 0 (10) |
| PyMca, best variant | `pymca:tails=1/bg=s30` | heldout_blanks | 15.5 (0) | 0 (10) |
| PyXRF, base | `pyxrf:bgw=0.5/wt=data` | heldout_blanks | 26.3 (0) | 0 (10) |
| PyXRF, best variant | `pyxrf:bgw=0.5/wt=data/esc=1` | heldout_blanks | 5.96 (0) | 0 (10) |
| Larch, base | `larch:scatter=full/each=0` | heldout_blanks | 15.7 (2) | 0 (10) |
| Template fit, base | `template:win=2/series=1` | heldout_blanks | 32.5 (0) | 0 (10) |
| Template fit, best variant | `template:win=2/series=1/smooth=5` | heldout_blanks | 24.1 (0) | 0 (10) |
| Bayesian fit, base | `bayes:win=2/series=1` | heldout_blanks | 33.9 (0) | 0 (10) |
| Bayesian fit, best variant | `bayes:win=2/series=1/width=detector` | heldout_blanks | 9.14 (0) | 0 (10) |
| Sherpa, base | `sherpa:stat=cash/bkg=poly` | grid_blanks_4 | 47.2 (0) | 0 (10) |
| Sherpa, best variant | `sherpa:stat=cash/bkg=template` | grid_blanks_4 | 32.9 (0) | 0 (10) |
| Sherpa, one choice from the second base | `sherpa:stat=wstat/bkg=template` | grid_blanks_4 | 15.3 (1) | 0 (10) |

On detection threshold the bench's recommender is 17th of 17 rows (median 96.7 over 8 held-out bare-blank conditions).

## How often it chose each method

### Synthetic spectra

One call per series (one condition, one replicate); the method the table named for the area, and the methods that gave each spectrum its number (where the area method gave none, the fallback that did).

| Type | Count of | Method | Calls or spectra | Share |
|---|---|---|---|---|
| single spectrum | chosen for the area | `readereach:m=p1p2p3` | 354 | 84 % |
| single spectrum | chosen for the area | `template:win=2/series=0` | 46 | 11 % |
| single spectrum | chosen for the area | `pymca:tails=0/bg=s30/range=narrow` | 20 | 5 % |
| single spectrum | gave the number | `readereach:m=p1p2p3` | 3264 | 69 % |
| single spectrum | gave the number | `template:win=2/series=0` | 1256 | 27 % |
| single spectrum | gave the number | `pymca:tails=0/bg=s30/range=narrow` | 200 | 4 % |
| single spectrum (the reader's option) | chosen for the area | `readereach:m=p1p2p3` | 420 | 100 % |
| single spectrum (the reader's option) | gave the number | `readereach:m=p1p2p3` | 3903 | 83 % |
| single spectrum (the reader's option) | gave the number | no number | 602 | 13 % |
| single spectrum (the reader's option) | gave the number | `readereach:m=p1p3+credible` | 215 | 5 % |
| time series | chosen for the area | `template:win=2/series=1/smooth=5` | 420 | 100 % |
| time series | gave the number | `template:win=2/series=1/smooth=5` | 4720 | 100 % |
| time series (the reader's option) | chosen for the area | `template:win=2/series=1/smooth=5` | 420 | 100 % |
| time series (the reader's option) | gave the number | `p1p2p3` | 3820 | 81 % |
| time series (the reader's option) | gave the number | `p1p3` | 530 | 11 % |
| time series (the reader's option) | gave the number | no number | 370 | 8 % |
| xfntr | chosen for the area | `template:win=2/series=1/terr=1` | 420 | 100 % |
| xfntr | gave the number | `template:win=2/series=1/terr=1` | 4720 | 100 % |
| xfntr (the reader's option) | chosen for the area | `template:win=2/series=1/terr=1` | 420 | 100 % |
| xfntr (the reader's option) | gave the number | `p1p3` | 4080 | 86 % |
| xfntr (the reader's option) | gave the number | no number | 640 | 14 % |

### Real blanks with a synthetic line

One call per series (one condition, one replicate); the method the table named for the area, and the methods that gave each spectrum its number (where the area method gave none, the fallback that did).

| Type | Count of | Method | Calls or spectra | Share |
|---|---|---|---|---|
| detection limit | chosen for the area | `xeray:win=2/wt=0` | 511 | 51 % |
| detection limit | chosen for the area | `larch:scatter=full/each=0/bg=1` | 489 | 49 % |
| detection limit | gave the number | `xeray:win=2/wt=0` | 5110 | 51 % |
| detection limit | gave the number | `larch:scatter=full/each=0/bg=1` | 4890 | 49 % |
| single spectrum | chosen for the area | `readereach:m=p1p2p3` | 748 | 75 % |
| single spectrum | chosen for the area | `pymca:tails=0/bg=s30/range=narrow` | 139 | 14 % |
| single spectrum | chosen for the area | `template:win=2/series=0` | 113 | 11 % |
| single spectrum | gave the number | `readereach:m=p1p2p3` | 6762 | 68 % |
| single spectrum | gave the number | `template:win=2/series=0` | 1848 | 18 % |
| single spectrum | gave the number | `pymca:tails=0/bg=s30/range=narrow` | 1390 | 14 % |
| single spectrum (the reader's option) | chosen for the area | `readereach:m=p1p2p3` | 1000 | 100 % |
| single spectrum (the reader's option) | gave the number | `readereach:m=p1p2p3` | 9154 | 92 % |
| single spectrum (the reader's option) | gave the number | no number | 723 | 7 % |
| single spectrum (the reader's option) | gave the number | `readereach:m=p1p3+credible` | 123 | 1 % |
| time series | chosen for the area | `template:win=2/series=1/smooth=5` | 1000 | 100 % |
| time series | gave the number | `template:win=2/series=1/smooth=5` | 10000 | 100 % |
| time series (the reader's option) | chosen for the area | `template:win=2/series=1/smooth=5` | 1000 | 100 % |
| time series (the reader's option) | gave the number | `p1p2p3` | 9020 | 90 % |
| time series (the reader's option) | gave the number | `p1p3` | 510 | 5 % |
| time series (the reader's option) | gave the number | no number | 470 | 5 % |

### Synthetic spectra, the experiment types' series

The experiment types' series: one call per trend series and per XFNTR curve (one condition, one replicate), and per level of the detection limit's replicates (the bare series and each line, 0 to 300 photons, one call each).

| Type | Count of | Method | Calls or spectra | Share |
|---|---|---|---|---|
| detection limit | chosen for the area | `larch:scatter=full/each=0/bg=1` | 132 | 66 % |
| detection limit | chosen for the area | `xeray:win=2/wt=0` | 68 | 34 % |
| detection limit | gave the number | `larch:scatter=full/each=0/bg=1` | 1290 | 64 % |
| detection limit | gave the number | `xeray:win=2/wt=0` | 710 | 36 % |
| time series | chosen for the area | `template:win=2/series=1/smooth=5` | 60 | 100 % |
| time series | gave the number | `template:win=2/series=1/smooth=5` | 600 | 100 % |
| time series (the reader's option) | chosen for the area | `template:win=2/series=1/smooth=5` | 60 | 100 % |
| time series (the reader's option) | gave the number | `p1p2p3` | 450 | 75 % |
| time series (the reader's option) | gave the number | no number | 80 | 13 % |
| time series (the reader's option) | gave the number | `p1p3` | 70 | 12 % |

### Real blanks with a synthetic line, the experiment types' series

The experiment types' series: one call per trend series and per XFNTR curve (one condition, one replicate), and per level of the detection limit's replicates (the bare series and each line, 0 to 300 photons, one call each).

| Type | Count of | Method | Calls or spectra | Share |
|---|---|---|---|---|
| detection limit | chosen for the area | `larch:scatter=full/each=0/bg=1` | 699 | 70 % |
| detection limit | chosen for the area | `xeray:win=2/wt=0` | 301 | 30 % |
| detection limit | gave the number | `larch:scatter=full/each=0/bg=1` | 6990 | 70 % |
| detection limit | gave the number | `xeray:win=2/wt=0` | 3010 | 30 % |
| time series | chosen for the area | `template:win=2/series=1/smooth=5` | 200 | 100 % |
| time series | gave the number | `template:win=2/series=1/smooth=5` | 2000 | 100 % |
| time series (the reader's option) | chosen for the area | `template:win=2/series=1/smooth=5` | 200 | 100 % |
| time series (the reader's option) | gave the number | `p1p2p3` | 2000 | 100 % |

## Its recognition errors

Per condition axis, on the held-out half: the level the condition's truth implies (fitbench.levels) against the level recognised from the spectra, each series once. "Wrong" counts a known truth recognised as another known level; "unknown" a known truth the recogniser could not tell (it says unknown rather than guess, mostly on the detector axis). A truth level that is unknown (the levels cannot tell it from the condition) is counted apart and never as an error. This is the bench's recommender's recognition (the reader's option states no neighbours, so its neighbours axis is unknown).

### Synthetic spectra

| Axis | Series | Truth known | Wrong | Unknown |
|---|---|---|---|---|
| signal | 420 | 360 | 15 (4 %) | 0 (0 %) |
| scatter proximity | 420 | 380 | 0 (0 %) | 0 (0 %) |
| family lines | 420 | 20 | 20 (100 %) | 0 (0 %) |
| neighbours | 420 | 360 | 0 (0 %) | 0 (0 %) |
| detector | 420 | 180 | 1 (1 %) | 162 (90 %) |
| calibration | 420 | 380 | 20 (5 %) | 14 (4 %) |
| series | 420 | 420 | 0 (0 %) | 0 (0 %) |

The confusion (truth → recognised: series):

| Axis | Truth → recognised |
|---|---|
| signal | high → high: 60; low → low: 20; mid → low: 15; mid → mid: 265; unknown → high: 30; unknown → mid: 30 |
| scatter proximity | far → far: 360; near → near: 20; unknown → far: 40 |
| family lines | family_in_window → family_beside_window: 20; unknown → family_beside_window: 40; unknown → single: 360 |
| neighbours | nearby_strong → nearby_strong: 20; none → none: 320; overlapping → overlapping: 20; unknown → nearby_strong: 15; unknown → nearby_weak: 5; unknown → none: 40 |
| detector | gaussian → tailed: 1; gaussian → unknown: 19; tailed → tailed: 17; tailed → unknown: 143; unknown → gaussian: 40; unknown → tailed: 2; unknown → unknown: 197; unknown → wider_than_resolution: 1 |
| calibration | exact → exact: 326; exact → unknown: 14; gain_error → offset_error: 20; offset_error → offset_error: 20; unknown → exact: 40 |
| series | changing → changing: 40; stable → stable: 380 |

### Real blanks with a synthetic line

| Axis | Series | Truth known | Wrong | Unknown |
|---|---|---|---|---|
| signal | 1000 | 1000 | 142 (14 %) | 0 (0 %) |
| scatter proximity | 1000 | 1000 | 0 (0 %) | 0 (0 %) |
| family lines | 1000 | 0 | 0 (–) | 0 (–) |
| neighbours | 1000 | 0 | 0 (–) | 0 (–) |
| detector | 1000 | 1000 | 29 (3 %) | 890 (89 %) |
| calibration | 1000 | 0 | 0 (–) | 0 (–) |
| series | 1000 | 1000 | 0 (0 %) | 0 (0 %) |

The confusion (truth → recognised: series):

| Axis | Truth → recognised |
|---|---|
| signal | high → high: 100; low → low: 140; low → mid: 60; mid → high: 26; mid → low: 56; mid → mid: 618 |
| scatter proximity | far → far: 800; near → near: 200 |
| family lines | unknown → family_beside_window: 639; unknown → single: 361 |
| neighbours | unknown → none: 1000 |
| detector | tailed → tailed: 81; tailed → unknown: 890; tailed → wider_than_resolution: 29 |
| calibration | unknown → exact: 545; unknown → offset_error: 455 |
| series | stable → stable: 1000 |

### Synthetic spectra, the trend series (each condition's levels its base condition's, the signal its mean photons: fitbench.levels.type_levels)

| Axis | Series | Truth known | Wrong | Unknown |
|---|---|---|---|---|
| signal | 60 | 60 | 0 (0 %) | 0 (0 %) |
| scatter proximity | 60 | 60 | 0 (0 %) | 0 (0 %) |
| family lines | 60 | 0 | 0 (–) | 0 (–) |
| neighbours | 60 | 60 | 0 (0 %) | 0 (0 %) |
| detector | 60 | 40 | 4 (10 %) | 36 (90 %) |
| calibration | 60 | 60 | 0 (0 %) | 0 (0 %) |
| series | 60 | 60 | 0 (0 %) | 0 (0 %) |

The confusion (truth → recognised: series):

| Axis | Truth → recognised |
|---|---|
| signal | mid → mid: 60 |
| scatter proximity | far → far: 60 |
| family lines | unknown → single: 60 |
| neighbours | none → none: 60 |
| detector | gaussian → tailed: 4; gaussian → unknown: 16; tailed → unknown: 20; unknown → unknown: 20 |
| calibration | exact → exact: 60 |
| series | stable → stable: 60 |

### Real blanks with a synthetic line, the trend series (each condition's levels its base condition's, the signal its mean photons: fitbench.levels.type_levels)

| Axis | Series | Truth known | Wrong | Unknown |
|---|---|---|---|---|
| signal | 200 | 200 | 0 (0 %) | 0 (0 %) |
| scatter proximity | 200 | 200 | 0 (0 %) | 0 (0 %) |
| family lines | 200 | 0 | 0 (–) | 0 (–) |
| neighbours | 200 | 0 | 0 (–) | 0 (–) |
| detector | 200 | 200 | 0 (0 %) | 185 (92 %) |
| calibration | 200 | 0 | 0 (–) | 0 (–) |
| series | 200 | 200 | 0 (0 %) | 0 (0 %) |

The confusion (truth → recognised: series):

| Axis | Truth → recognised |
|---|---|
| signal | mid → mid: 200 |
| scatter proximity | far → far: 160; near → near: 40 |
| family lines | unknown → family_beside_window: 160; unknown → single: 40 |
| neighbours | unknown → none: 200 |
| detector | tailed → tailed: 15; tailed → unknown: 185 |
| calibration | unknown → exact: 108; unknown → offset_error: 92 |
| series | stable → stable: 200 |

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

From the repository root, in the fitting environment (each writes recommend_log.csv beside its scores; a types run, one in each tool's sub-folder). Sherpa's methods run only in its own environment, so the held-out runs leave them out: their rows above are the grid's part 4, or the types runs' part 4, on the same conditions (the same draws). A types run fits each recommender id only on its own type's series (xrf_tune.tool_methods); EXAFS has no recommender type, so its scans there hold the engines only.

- `heldout_synthetic` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --grid-name heldout_synthetic --conditions smooth,hard_strong,hard_12keV,fe_easy,counts_60,counts_200,counts_1000,counts_10000,zn_cu_1,ga_by_zn,fe_by_mn,br_14keV,er_L_10keV,offset_+0.02,gain_+0.003,shelf_0.5pc,fwhm_250,hard_wing0.5,measured_strong,xfntr_smooth_weak,xfntr_hard_12keV,xfntr_br_14keV,xfntr_measured --methods recommender:type=time_series,recommender:type=single_spectrum,recommender:type=xfntr,recommender:type=time_series/reader=1,recommender:type=single_spectrum/reader=1,recommender:type=xfntr/reader=1,p1p3,p1p2p3,xeray:win=2/wt=0,xeray:series=1,xeray:win=2/wt=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,larch:scatter=full/each=0,larch:scatter=full/each=1,template:win=2/series=1,template:win=2/series=1/exp=10,template:win=2/series=0,bayes:win=2/series=1,bayes:win=2/series=1/prior=jeffreys,bayes:win=2/series=1/width=detector`
- `heldout_blanks` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --grid-name heldout_blanks --blanks E9.2-d,E6.1-d --methods recommender:type=time_series,recommender:type=single_spectrum,recommender:type=detection_limit,recommender:type=time_series/reader=1,recommender:type=single_spectrum/reader=1,p1p3,p1p2p3,p1p3+credible,xeray:win=2/wt=0,xeray:series=1,xeray:win=2/wt=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=1/bg=s30,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1,larch:scatter=full/each=0,template:win=2/series=1,template:win=2/series=1/terr=1,template:win=2/series=0,template:win=2/series=1/smooth=5,bayes:win=2/series=1,bayes:win=2/series=1/width=detector`
- `heldout_types_synthetic` (synthetic spectra, the experiment types' series), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage types --types-name heldout_types_synthetic --trend-replicates 20 --trend-points 10 --detect-replicates 20 --exafs-replicates 20 --series-replicates 10 --conditions "smooth|tau3x,hard|tau3x,counts_300|tau3x,hard,measured,cu_1000,zn_300,zn_3000,xfntr_smooth_weak,xfntr_hard_12keV,xfntr_br_14keV,xfntr_measured" --methods recommender:type=time_series,recommender:type=time_series/reader=1,recommender:type=detection_limit,recommender:type=xfntr,recommender:type=xfntr/reader=1,p1p3,p1p2p3,readereach:m=p1p3,xeray:win=2/wt=0,xeray:win=2/wt=1,xeray:series=1,pymca:tails=0/bg=s30,pymca:tails=0/bg=c2,pymca:tails=0/bg=s30/range=narrow,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=model,pyxrf:bgw=0.5/wt=data/range=narrow,larch:scatter=full/each=0,template:win=2/series=1,template:win=2/series=1/exp=10,bayes:win=2/series=1,bayes:win=2/series=1/width=detector,bayes:win=2/series=1/prior=jeffreys`
- `heldout_types_blanks` (real blanks with a synthetic line, the experiment types' series), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage types --types-name heldout_types_blanks --trend-replicates 20 --trend-points 10 --detect-replicates 20 --blanks E9.2-d,E6.1-d --methods recommender:type=time_series,recommender:type=time_series/reader=1,recommender:type=detection_limit,p1p3,xeray:win=2/wt=0,xeray:series=1,xeray,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=0/bg=c2,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,pyxrf:bgw=0.5/wt=data/esc=1,larch:scatter=full/each=0,template:win=2/series=1,template:win=2/series=1/terr=1,bayes:win=2/series=1,bayes:win=2/series=1/prior=jeffreys`

The page: `python -m fitbench recommender`.
