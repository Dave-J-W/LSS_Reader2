# The recommender and the reader's fits on real blanks (2026-12-04, #450 checks B and C)

Two figures from xrf-fitbench grid runs on real blanks held on the owner's PC. The runs read private blanks, but
the figures and `numbers.csv` hold only method ids, counts and medians: no spectrum, blank name, file or scan. The
owner released them for this repository on 2026-12-04 ("f1 f2 do not have any sensitive information, you can put
them in public repo"; `docs/notes/2026-12-04-real-blank-figures-public.md`). The summaries were posted on #450 and
xrf-fitbench#18 and #15.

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

`make_figures.py` makes both figures and `numbers.csv` from those runs' files in about 10 s; nothing is refitted.
It reads the run folders on the owner's PC, so it runs only there (in the xrf-shootout fitting environment).
`numbers.csv` holds every value drawn.

**Per condition:**
- bias = the mean relative error of the area over the condition's 200 fits (`scores.csv`);
- coverage_68 = the fraction of fits with |error| < the stated sigma (`robust.csv`);
- the fit that gives the detection pick's number is `recommend_log.csv`'s "filled".

The template fit needs a measured partner blank at the same energy and readout. Without one, the table's fallbacks
give the number.

## F1. The detection pick without a partner blank

![F1](F1_no_partner.png)

- **A.** Only 1 of the private set's 3 held-out blanks has a partner blank (24 of 72 line conditions).
  - **Before xfb#18,** the pick was `xeray:win=2/wt=0` (and `larch`) everywhere.
  - **Since xfb#18,** it is the template where there is a partner. Where there is none, the table's fallbacks give
    the number: `pyxrf … range=narrow` on 37 conditions, `pymca:tails=0/bg=c2` on 11.
- **B.** With a partner, the stated error over-covers (coverage 0.83, from the ×2.06 scale). Without one, coverage
  was honest before xfb#18 (0.67) and collapsed with xfb#18 (0.005). xfb#19's per-fallback scales lift it only to
  0.415.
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
