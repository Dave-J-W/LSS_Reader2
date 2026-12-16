# The shootout, tuned: each library's best setting, on synthetic spectra and on real scatter (#144)

The owner (2026-11-26): "I don't believe each library/method was optimized enough." And (2026-11-29): "Use
the real scatter examples we have and combine with synthetic fluorescence lines to test fitting … don't lose
track of previous testing techniques either."

So each library gets a small grid of the settings its own documentation offers. One fixed setting per
library is picked on spectra the scores never see, on two benches:
- **synthetic:** C65's 43 conditions and 8 XFNTR curves;
- **real scatter:** C66's ten clean public blanks (three beam energies, two detectors), with synthetic lines
  of known photons.

Every pick, and the untuned setting, is then scored on both benches with the committed runs' seeds. On real
scatter they are also scored with the real line shape (C69) and for the false signal on the bare blanks.
Synthetic lines only; the blanks are the committed public ones.

    python -m engines.xrf_tune --out docs/studies/xrf_shootout/tune --stage tune,test,cross --jobs 28    # in xrf-fitbench
    python -m engines.xrf_tune --bench blanks --out docs/studies/xrf_shootout/tune --stage tune,test,line --jobs 28    # in xrf-fitbench

Each run is about 1.5 and 3 hours on 28 workers, in the shootout's environment (`README.md`).

## How the picks were made (fixed before any test ran)

- **The grids** (38 settings, the docstring of xrf-fitbench's `engines/xrf_tune.py`):
  - XeRay: window ± 1.5, 2 (its own) or 3 FWHM, unweighted or Poisson-weighted, with the fit's own error.
  - PyMca: Gaussian or Hypermet peaks; SNIP of 15, 30 (its setting in the shootout), 60 or 100 channels, or
    no strip and a linear or polynomial continuum.
  - PyXRF: SNIP width 0.5 (its default), 1, 2 or 4; weights from the data or from the first fit's curve;
    errors from the linear step.
  - Larch: the shootout's model, with the GUI's second Compton peak, or the narrow fit (target lines
    ± 1 keV, Larch's background, no scatter peaks); the series path or each spectrum alone.
  - The reader: its six options.
- **The rule:** per library, the setting accurate (|bias| < 2 %) in the most conditions, ties broken by the
  median |bias| (a failed condition counts as 1000 %). Bias alone; the pull SD was not part of it.
  Commit 553eb7f (synthetic) and 56c1992 (real scatter).
- **Tuning draws:** seed 20261129 for both; the committed runs used 20261125.
  - Synthetic: all 43 conditions, 100 spectra each.
  - Real scatter: half the blanks only, one or two per energy (10 keV k, 9.2 keV a and b, 6.1 keV a and b),
    96 conditions with a line, 200 spectra each.
- **Tests,** with the committed seeds:
  - Synthetic: 1000 spectra per condition and the XFNTR curves × 40, as `run/`.
  - Real scatter: all ten blanks, 500 spectra per condition, as `run_blanks/`. Scored on the five blanks
    the tuning never saw (10 keV f, 9.2 keV c and d, 6.1 keV c and d: 96 conditions) and on all ten (192).
- **Fidelity:**
  - The untuned XeRay, PyMca and PyXRF reproduce `run/` and `run_blanks/`, and Larch reproduces
    `run_larch_kev/`.
  - The reader's *Poisson fit + fixed width + escapes removed* reproduces `run_blanks/`. Its *Poisson fit*
    doesn't, because the reader's code changed after those runs.

## The picks

| library | untuned | picked on synthetic spectra | picked on real scatter |
|---|---|---|---|
| reader | *Poisson fit* (the default when the shootout ran) | *Poisson fit + escapes removed* (the default since F110) | *Poisson fit + fixed width + escapes removed* |
| XeRay | ± 2 FWHM, √counts error | ± 1.5 FWHM, fit error | the same |
| PyMca | Gaussian, SNIP 30 | the same | **Gaussian, SNIP 15** |
| PyXRF | SNIP 0.5, no errors | SNIP 4, data weights | SNIP 2, weights from the fit |
| Larch | series path | narrow fit, each spectrum | second Compton peak, series path |

## Results (measured)

Each cell is the number of conditions where the method is accurate (|bias| < 2 %). The real-scatter columns
count the five blanks the tuning never saw only: 96 conditions with a line.

| method | synthetic (43) | real scatter, blank's elastic shape (96) | real scatter, real line shape (96) | false signal on bare blanks (median \|photons\| per 100 box counts) |
|---|---|---|---|---|
| reader, *Poisson fit* (untuned) | 11 | 17 | 8 | 33 |
| reader, *+ escapes removed* (synthetic pick, the default) | **16** | **25** | 19 | 9.3 |
| reader, *+ fixed width + escapes removed* (real-scatter pick) | 13 | 23 | 12 | **3.7** |
| XeRay (untuned) | 11 | 4 | 0 | 54 |
| XeRay ± 1.5 FWHM (both picks) | 12 | 8 | 0 | 43 |
| PyMca SNIP 30 (untuned, synthetic pick) | 7 | 13 | 13 | 13 |
| **PyMca SNIP 15** (real-scatter pick) | 7 | **25** | **22** | 8.6 |
| PyXRF (untuned) | 4 | 13 | 13 | 18 |
| PyXRF SNIP 4 (synthetic pick) | 6 | 12 | 12 | 19 |
| PyXRF SNIP 2, fit weights (real-scatter pick) | 3 | 10 | 8 | 26 |
| Larch series (untuned) | 3 | 0 | 2 | 3.8 |
| Larch narrow, each (synthetic pick) | 6 | 1 | not run | 0.3 |
| Larch second Compton, series (real-scatter pick) | 1 | 6 | 3 | 2.1 |

The real-line-shape bench leaves out Larch fitting each spectrum alone (hours). On all ten blanks (192
conditions, `blanks_test/scores.csv`), the top three are PyMca SNIP 15 51, the reader's default 49 and fixed
width + escapes removed 48.

- **On real scatter, a tuned PyMca matches the reader.**
  - PyMca with a SNIP of 15 channels (1 FWHM) instead of 30 is accurate in 25 of the 96 unseen conditions,
    as many as the reader's default.
  - With the real line shape it leads: 22 against the reader's 19.
  - Its median |bias| is the smallest of all: 4.9 %, against the reader's 6.1 % (fixed width) and 11 %
    (default).
  - On synthetic spectra the narrower strip neither helps nor hurts (7 and 7).
  - This was not visible in the synthetic tuning, which is why both benches are needed.
- **Where each wins** (the five unseen blanks, the blank's elastic shape):

  | | 10 keV, single-element detector (Cu, Zn: 16) | 9.2 keV (Cu, Ni: 32) | 6.1 keV (Cr, Ti, La L: 48) |
  |---|---|---|---|
  | reader, default | 5 | 15 | 5 (La L: 0) |
  | reader, fixed width + escapes removed | 6 | 15 | 2 |
  | PyMca SNIP 15 | 0 | 12 | 13 (La L: 5) |

  - **At 10 keV:** PyMca fails on the one unseen blank. That blank's lines are 1.19–1.24 × its detector's
    resolution (C69), and PyMca holds the width at the resolution.
  - **At 6.1 keV:** the reader fails La L, whose Lβ lines sit beside Lα, and PyMca's full-spectrum model
    handles them. The best method depends on the energy and detector.
- **Error bars on the accurate conditions** (pull SD, unseen blanks; 1 is honest):
  - reader default 0.97–1.18;
  - fixed width + escapes removed 0.89–1.06;
  - PyMca SNIP 15 1.05–1.42 (up to 1.47 with the real line shape);
  - Larch's second-Compton series 7.9–46: its accurate answers carry error bars far too small.
- **False signal** (what each reports on the bare blank, the line it would invent):
  - the reader's fixed-width fit is the most honest (3.7 photons per 100 box counts);
  - PyMca SNIP 15 and the reader's default are about 9;
  - XeRay is 43–54.
- **XeRay** cannot be tuned onto real scatter: 0–8 of 96 in every setting.
- **The real line shape** costs the reader's fixed width the most (23 → 12), as C69 found. It costs PyMca
  SNIP 15 little (25 → 22).
- **On synthetic spectra** (unchanged from the first stage):
  - the reader's default leads (16 of 43); the best tuned other library has 12 (XeRay ± 1.5 FWHM);
  - on the hard XFNTR curve the reader's worst point is 1.4 %, PyMca SNIP 15's 8.9 %.

## What this changes

- **For F110 (which MCA fit is the default):**
  - The reader's default stays the best single method across both benches: 16 of 43 synthetic and 25 of 96
    real.
  - But PyMca with SNIP 15 is as good on real scatter, better at 6.1 keV and with real line shapes, and
    worse at 10 keV.
  - Its error bars are up to 1.4–1.5 × too small where the reader's are honest.
  - Worth reporting beside the default at low beam energies. The owner's call.
- **Kept, not replaced:** C65's synthetic run, C66's blanks, C69's line shapes and the false signal are all
  rerun here with the same seeds. The XFNTR curves, the pulls and the misfit test (`pathologies.md`) are
  unchanged.
- **Files:**
  - `tune/picks.json`, `picks_blanks.json`: the picks;
  - `tune/tune/` and `tune/blanks_tune/`: every setting's tuning scores (`variants.csv`);
  - `tune/test/` and `test_blank_picks/`: the synthetic test;
  - `tune/blanks_test/` and `blanks_line/`: the real-scatter tests (`scores.csv`, `zero.csv`).
