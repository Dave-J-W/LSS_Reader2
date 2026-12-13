# Fitbench's single-spectrum work and the EXAFS trail: what was there, and why it was not used

- **Date, who:** 2026-12-13, perf session, asked by the owner while reading the report on the trail of #531 (the EXAFS
  task "good line fits on real data"; the report is in LSS_Reader2-private, `studies/exafs_fit_lines/report/`):
  > It looks like lots of work was done on 'single spectra' in fitbench and then even though this is the elemental
  > unit of all fluorescence fitting (time series ('burns' or dynamics), angle-scan (XFNTR), energy-scan (EXAFS) are
  > the built-up cases of single spectrum) those results were ignored. I appreciate that the fully-real-data case has
  > even more challenges to solve than a real blank and a synthetic line (and similar), but wasn't there something
  > useful there?
- **Answer:** yes. Fitbench's single-spectrum studies (xrf-fitbench `docs/studies/`, 24 November to 6 December) had
  measured, on the owner's seven-element detector, most of what the trail found again from 8 to 12 December. Its
  scatter study fitted the pre-edge points of the owner's energy scans, summed element by element: the trail's own kind
  of data.

  | Quantity | Fitbench (study, date) | The trail (card, date) |
  |---|---|---|
  | The line's shape on one element of the 7-element detector | 23–81 % of a line (median 46 %) in a short low-energy skew: a Gaussian is not enough (`xrf_models` Q16, 25 Nov) | not a Gaussian (s14, 8 Dec); Gaussian, tail and step (s42, 10 Dec) |
  | The detector's tails under a line | low tail 0.028–0.116 over 0.30–0.69 keV, shelf up to 0.034, high tail 0.7–11 %: "most of what sits under a line comes from its own tails" (`mca_scatter`, 24 Nov) | the scatter's tails and their rate blur (s23, s30, s36, s54–s58; 9–12 Dec) |
  | The Si escape | 1.0–1.6 times Reed's fraction, rising with the beam energy (`mca_scatter`, 24 Nov) | 1.6–1.7 times, then about 1.3 once a neighbour and a cache cut were found (s21, s25, s29, s35; 9 Dec) |
  | The scatter peak | the Compton angle and Doppler width as fitted shape parameters (`mca_scatter`); a model stands in for real scatter only partly (`xrf_models` Q15, 25 Nov) | the angle as a shape parameter; fitbench's scatter model used from s54, at the owner's prompt (11–12 Dec) |
  | Dead time | not recorded: live time equals real time (`mca_scatter`, 24 Nov) | the same (s16, s22, s39; 8–9 Dec) |
  | The energy scale | a 20 eV offset reads a single spectrum's line at 0.51–0.82 of the truth (`finish_line`, 6 Dec); the fit's error leaves it out (#487, the calibration-error task) | each element 9–19 eV high, moving with its own rate (s53, 11 Dec) |
  | A line wider than the detector's width | read at the detector's width, about 47 % low, with errors that do not cover it (`sum_fit_choice`, 5 Dec) | the seven elements summed at different calibrations blur the line (s36, s53, s58) |
  | Neighbouring lines | a whole-spectrum fit wins; the fix (the known neighbours in the window) was recommended and not built (shootout Q6, Q11, 25 Nov) | the family's lines, the escape in the window, a second line (s19, s26, s29, s35, s08) |
  | PyMca | on unseen real blanks, PyMca (SNIP 15, width free, the series step) led: 30 of 96 conditions against the reader's 25 (shootout `series.md`, 25 Nov) | tried at s54, fairly only at s57 (11–12 Dec) |

- **What did carry over:** fitbench's *methods*, as Fit lines' defaults. They are the Poisson fit, the escape strip,
  the width from the detector or the run, and the sum's fit with its line test, and the trail used them all from its
  third card.
- **What did not:** its *measurements* of the detector and the scatter, and the biases they cause. They stayed in
  fitbench's study pages as rankings and as inputs to its synthetic generator, not as a model the reader's fits could
  load.
- **Why, in the perf session's reading:**
  - fitbench asked which method wins, not what the detector is;
  - its pages sat in another repository, which the trail reached only on 11 December;
  - after card s09 showed that fitbench had never tested a real EXAFS scan, "real first" was read as "start again".
- **What follows, the owner's framing as the architecture:** the single spectrum is the unit, and burns, XFNTR curves
  and EXAFS scans are series built on it. Three tasks:
  - #633, the fitting architecture in layers;
  - #634, a detector-response model per element, from fitbench's measurements and the trail's reconciled;
  - #635, the known neighbours' lines inside the fit window.
- **How it is known:** reading fitbench's study pages at xrf-fitbench `main` (94833cf), and the trail's cards. The
  table is also a section of the report's "Across the trail" chapter, with the beam energies the private data allow
  there.
