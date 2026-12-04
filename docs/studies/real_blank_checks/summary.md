# The recommender and the reader's fits on real blanks (2026-12-04, #450 checks B and C)

Two figures from xrf-fitbench grid runs on real blanks held on the owner's PC, and a third (F3) that explains how a
fit's bias and the size of its stated error together make its coverage. The runs read private blanks, but the
figures and `numbers.csv` hold only method ids, counts and medians: no spectrum, blank name, file or scan. The
owner released them for this repository on 2026-12-04 ("f1 f2 do not have any sensitive information, you can put
them in public repo"; `docs/notes/2026-12-04-real-blank-figures-public.md`; F3: "Yes, publish F3",
`docs/notes/2026-12-04-bias-coverage-figure-public.md`). The summaries were posted on #450 and xrf-fitbench#18 and
#15.

In the Tools menu: **Made elsewhere > XRF fits on real blanks** (`real_blank_checks`).

## The private data, and when the tests ran

| set | blanks | taken | used here | conditions |
|---|---|---|---|---|
| the private blank set | 6, at 7.24, 18.3, 20 and 20.25 keV | 5 beamtimes, 2019 to 2022 | F1: its 3 clean held-out blanks, one each from 2019, 2021 and 2022 (1 with a measured partner blank) | 72 with a line |
| water10 | 9 pure-water blanks at 10 keV, each the sum of a 16-point Qz sweep | 2 beamtimes in 2022 (7 tune, 2 held out) | F2: all 9 | 216 with a line, 54 bare |

Every condition is 20 replicates x 10 spectra: 200 fits. The tests ran on the owner's PC on **2026-12-04, between
about 07:07 and 08:04 US Central** (13:07 to 14:04 UTC): the runs below, in that order.

## How they are made

Each run is xrf-fitbench's `engines.xrf_tune --bench blanks --stage grid --blank-replicates 20 --robust` on a
private blank set. It injects a known line on each real blank and fits 20 replicates of 10 spectra per condition:

| run | xrf-fitbench commit | blank set | what it adds |
|---|---|---|---|
| check B/C, old | d49945b (before xfb#18) | the private blank set (7-20 keV) | the detection pick before the new rule table |
| check B/C, new | 38b71e3 (xfb#18) | the same | the new rule table |
| every engine alone | 38b71e3 | the same | each engine's base fit, for panel C |
| #19 recheck | ad0c255 (xfb#19) | the same | each table fallback with its own error scale |
| 10 keV water | ad0c255 | 9 real 10 keV pure-water blanks | F2 |

`make_figures.py` makes the three figures and `numbers.csv` from those runs' files in about 10 s. Nothing is
refitted, except F3's synthetic example, which the script makes and fits itself.
It reads the run folders on the owner's PC, so it runs only there (in the xrf-shootout fitting environment).
`numbers.csv` holds every value drawn.

**Per condition:**
- bias = the mean relative error of the area over the condition's 200 fits (`scores.csv`);
- coverage_68 = the fraction of fits with |error| < the stated sigma (`robust.csv`). Above 0.68 the stated error is
  too large (overstated, shaded yellow); below 0.68 too small (understated, shaded pink); within 0.05 of 0.68 the
  figures call it about right;
- the fit that gives the detection pick's number is `recommend_log.csv`'s "filled".

The template fit needs a measured partner blank at the same energy and readout. Without one, the table's fallbacks
give the number.

## F1. The detection pick without a partner blank

![F1](F1_no_partner.png)

- **A.** Only 1 of the private set's 3 held-out blanks has a partner blank (24 of 72 line conditions).
  - **Before xfb#18,** the pick was `xeray:win=2/wt=0` (and `larch`) everywhere.
  - **Since xfb#18,** it is the template where there is a partner. Where there is none, the table's fallbacks give
    the number: `pyxrf … range=narrow` on 37 conditions, `pymca:tails=0/bg=c2` on 11.
- **B.** With a partner, the stated error is overstated (coverage 0.83, from the ×2.06 scale). Without one, it was
  about right before xfb#18 (0.67) and badly understated with xfb#18 (0.005). xfb#19's per-fallback scales lift it
  only to 0.415, still understated.
- **C.** Scaling cannot fix it, because the fallbacks' areas are biased: median −15 % and −18 %. Each engine alone,
  on the same 48 no-partner conditions:
  - `xeray:win=2/wt=0`: +0.6 %, coverage 0.71;
  - `bayes … width=detector`: −5.7 %, 0.55;
  - `p1p2p3`: −5.9 %, 0.57;
  - `pyxrf narrow`: −13.7 %, 0.01;
  - `pymca c2`: −30 %, 0.00.

## F2. Nine real 10 keV water blanks

![F2](F2_water10.png)

- **A.** On bare water, the engines and every recommender give a number on every fit. The reader's gated fit options
  give none on 10-100 % of fits (`p1p3+credible`: 93-100 %). These are `p1p3`, `p1p2p3`, `p1p3+credible` and
  `readereach`, run on fitcore at ad0c255. The reader's never-refuse path, `reader=1`, gives a number on all.
- **B, C.** With a line:
  - `bayes … width=detector` has the smallest bias, 1.0-2.9 %, with coverage 0.67-0.71;
  - `reader=1` is close behind, with coverage 0.60-0.66;
  - `xeray:win=2/wt=0` and `pymca c2` are far off on Cu K and Zn K.

So `xeray:win=2/wt=0`, the most honest fit without a partner at 7-20 keV (F1 C), fails at 10 keV. No single fallback
in today's table is honest at every energy. `bayes … width=detector` comes nearest.

**Not shown:** detection power. A low bare-blank threshold is not power. On the committed public detect runs, the
template has more power than `bayes … width=detector`: 0.588 against 0.370 at 100 photons.

## F3. Fit bias and error coverage

![F3](F3_bias_coverage.png)

Coverage (the share of fits whose stated error reaches the truth) mixes two things: how far the fits sit from the
truth on average (the bias), and how large the stated error is beside the fits' own scatter (the spread). One
number cannot tell them apart, so F1 and F2 give the bias beside it.

- **A, B. A worked example,** synthetic and made by the script: one Cu Kα line, 1000 counts on a sloping
  background, and 400 replicates. Fit 1 leaves the width free; fit 2 holds it 15 % too narrow.
  - Fit 1 with its own error covers 0.70, which is honest. With its error made 1.5× larger it covers 0.85: the
    error is overstated, and that is the safe side.
  - Fit 2 scatters less than fit 1 (44 against 51 counts) but sits 79 counts low, 1.7 of its spreads, so its own
    error covers only 0.24.
  - Fit 2's error has to be made 2.15× larger to reach 0.68. Then 0.68 is the right number for the wrong reason:
    the fits are still biased.
- **C. The arithmetic,** for Gaussian scatter: coverage = Φ(r − b) − Φ(−r − b), with r = stated error / true spread
  and b = bias / true spread. To reach 0.68 the error must be 0.99× the spread with no bias, 1.12× with a bias of
  half a spread, 1.49× with a bias of 1 spread and 2.47× with a bias of 2. From a bias of about one spread up, that
  is the bias plus half a spread.
- **D. F2's 10 keV water runs on the same axes:** 3024 dots, one per fit and line condition, each from its 200
  fits. C's formula, from each dot's median pull and pull spread, gives its measured coverage to within 0.02 (the
  median; 0.05 for 90 % of the dots). Of the 760 dots with a bias of 0.75 spreads or more, 82 still reach coverage
  0.68: there, a large error covers a bias.

So a tighter spread raises the bar on bias: the same bias in counts is a larger bias in spreads. And an
overstated error is safe only when the bias is near zero. Coverage cannot see a bias's sign either; F1 C gives each
fit's bias with its sign, and F2 B its size.
