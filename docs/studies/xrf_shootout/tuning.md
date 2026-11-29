# The shootout, tuned: each library's best setting (#144)

The owner (2026-11-26): "I don't believe each library/method was optimized enough." This page gives
each library a small grid of the settings its own documentation offers, picks one fixed setting per
library on spectra the scores never see, and scores the pick on the committed run's spectra beside the
untuned setting. Synthetic spectra only.

    python tests/tools/xrf_tune.py --out docs/studies/xrf_shootout/tune --jobs 28

It takes about 16 minutes for the tuning stage and 61 minutes for the test, on 28 workers, in the
shootout's environment (`README.md`).

## How the pick was made (fixed before the test ran, commit 553eb7f)

- **The grids** (38 settings, the docstring of `tests/tools/xrf_tune.py`):
  - XeRay: window ± 1.5, 2 (its own) or 3 FWHM, unweighted or Poisson-weighted, with the fit's own error.
  - PyMca: Gaussian or Hypermet peaks; SNIP of 15, 30 (its setting here), 60 or 100 channels, or no strip
    and a linear or polynomial continuum.
  - PyXRF: SNIP width 0.5 (its default), 1, 2 or 4; weights from the data or from the first fit's curve;
    errors from the linear step.
  - Larch: the shootout's model, with the GUI's second Compton peak, or the narrow fit (target lines
    ± 1 keV, Larch's background, no scatter peaks); the series path or each spectrum alone.
  - The reader: its six options.
- **The tuning draw:** all 43 conditions, 100 spectra each, seed 20261129 (the committed run's is
  20261125).
- **The criterion:** per library, the setting accurate (|bias| < 2 %) in the most conditions, ties
  broken by the median |bias| (a failed condition counts as 1000 %). Bias alone; the pull SD was not part
  of it.
- **The test:** the picks and the untuned settings on the committed seeds, 1000 spectra per condition and
  the 8 XFNTR curves × 40. The untuned XeRay, PyMca and PyXRF reproduce `run/scores.csv` exactly, and
  Larch reproduces `run_larch_kev/` exactly. The reader's numbers come from today's code, which has
  changed since the committed run.

## What tuning bought (measured, test stage)

Over the 43 conditions:

| library | setting | accurate (of 43) | median \|bias\| | pull SD, accurate conditions | hard XFNTR curve, worst point |
|---|---|---|---|---|---|
| **reader** | untuned: *Poisson fit* (the default when the shootout ran) | 11 | 9 % | 1.02–1.12 | 5.1 % |
| | **picked: *Poisson fit + escapes removed*** (the default since F110) | **16** | 11 % | 1.02–1.21, one 10.6 | **1.4 %** |
| XeRay | untuned: ± 2 FWHM, unweighted, √(counts) error | 11 | 88 % | 1.11–1.21 | 27 % |
| | picked: ± 1.5 FWHM, unweighted, fit error | 12 | 215 % | 0.81–1.83 | 10 % |
| PyMca | untuned: Gaussian, SNIP 30 | 7 | 16 % | 1.02–1.55 | 12 % |
| | picked: the same | 7 | 16 % | 1.02–1.55 | 12 % |
| PyXRF | untuned: SNIP 0.5, no errors | 4 | 67 % | none | 41 % |
| | picked: SNIP 4, data weights, errors from the linear step | 6 | 62 % | 1.01–1.36 | 23 % |
| Larch | untuned: series path (each spectrum alone: 3, 41 %) | 3 | 25 % | none | 21 % |
| | picked: narrow fit, each spectrum alone | 6 | 86 % | 0.43–0.67 | 81 % |

- **Tuning moves each library by 0 to 3 conditions; the reader still leads.** The best tuned
  library is accurate in 12 conditions, against the reader's 16.
- **The reader's pick is its present default** (*Poisson fit + escapes removed*, F110), chosen blind on
  the tuning draw. Against the shootout's *Poisson fit*, it gains five conditions (the hard case strong, at
  11 keV, Ga beside Zn, Lu L, the measured detector strong) and loses none.
- **One overconfident condition:** Ga beside Zn, where the default is accurate (+0.06 %) but its pull SD
  is 10.6. It also refuses 130 of the 1000 spectra there. Its error bar there is not to be trusted.
- **XeRay:**
  - The narrower window gains one condition (the measured detector at 12 keV) and does worse where it
    fails.
  - Its fit error has the right size on the accurate conditions (pull SD 0.81–1.83, against
    1.11–1.21 for √counts). But where XeRay is wrong the error still does not show it.
  - On the measured-detector XFNTR curve it is off by 514 % at its worst point (754 % untuned).
- **PyMca:** its own setting is its best. No other background or peak shape beat it on the tuning draw.
- **PyXRF:** a wider SNIP gains the 100, 200 and 1000 photon conditions and loses the 60.
- **Larch:**
  - The narrow fit, spectrum by spectrum, gains Fe far from the scatter, Fe with Mn, and 1000 and 3000
    photons.
  - It is worse on the XFNTR curves (worst point 6–92 %, against 1–50 % for the series path), where the
    scatter under the line changes from point to point.
  - Its standard errors are about twice the real spread (pull SD 0.43–0.67).

## What this changes

- **For F110 (which MCA fit is the default):** nothing. The present default is the pick of a blind
  tuning, and the best tuned library is accurate in four conditions fewer.
- **Next lever, not tried here:** the libraries are limited by their scatter models, not their settings.
  That is the conclusion of C68 and of the Larch narrow fit's failure under hard scatter.
- **What the tuning stage chose:** `tune/picks.json`. Every setting's tuning score: `tune/tune/variants.csv`.
  The test scores: `tune/test/scores.csv` and `series_scores.csv`.
