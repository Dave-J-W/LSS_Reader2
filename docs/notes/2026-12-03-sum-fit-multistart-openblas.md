# #407's three tests failed on AVX-512 runners: the series' sum fit followed the optimiser's path

- **Date, who:** 2026-12-03, main man (covering gidder, by the owner's word), while doing #407.
- **Finding:** `test_fluorescence_credible`'s three tests (the box window on a strong line, the fallback with no
  line, no number with a zero error) failed on every CI runner with AVX-512 (AMD EPYC 9V74, Intel Xeon 6975P-C
  and Platinum 8573C: 7 of 7 runs) and passed on every AVX2 runner (EPYC 7763: 4 of 4, and the owner's PC),
  with the identical value each time. It is not test order: gw3's exact sequence passed on a 7763 and failed
  on an 8573C. It is not NumPy's SIMD either: `NPY_DISABLE_CPU_FEATURES=X86_V4` changed nothing. What's left is
  OpenBLAS, whose kernels the CPU selects (scipy's `least_squares` uses LAPACK).
- **What differed:** the sum's nonlinear fit (`peaks._fit_group`, one start) reached a different local minimum.
  - On the box test's series 5 it collapsed: height 5e-323, width 0.05, centre 8.16, χ²/dof 42 (0.84 on AVX2).
    It was still ok, because only a height ≤ 0 was flagged, and each spectrum inherited that shape, so the pulls
    were −62.
  - With no line (series 3, also the zero-error test's data) it took a noise bump at 7.982 keV, FWHM 0.128,
    0.70 × the detector's width. The credibility check accepts that, so the series didn't fall back. Its χ²
    (1.2871) is higher than the narrow spike's (1.2570) that the AVX2 path finds and the check refuses.
- **Change:** `fit_series` fits the sum with `multistart=True`: a second start at a 2-channel width; the lowest χ²
  of the starts whose result is of the first start's kind (ok or not); a collapse (no height, χ²/dof above
  `MISFIT_CHI2`) replaced by any start. Every fit: `HEIGHT_FLOOR` (1e-9 × the largest count) is "no height".
- **Rejected variants**, measured on the public blanks (see below):
  - χ² alone: 6 of 350 series change, 4 toward reading a line where there is none or below the limit;
  - the ok result preferred: 11 change;
  - a quarter-window start always: with no line it finds the broad noise bump of lowest χ², which the check
    accepts.

  The narrow minima are the ones the check refuses, and the fallback then reads the series honestly.
- **What the change did not fix, and the pin** (after the first push): on an AVX-512 runner (EPYC 9V45, probe run
  47221542628) the box test passes with it, but the no-line series 3 still takes the noise bump. With no line
  the sum's χ² surface is a field of sub-channel noise spikes, each a fit that is "ok" (width ≥ 0.51 channel):
  on this PC, from ten starts (0.6–12 channels, 0.1 and 0.25 of the window), χ² 1.2160 (a spike at 8.284 keV),
  1.2570 (8.035), 1.2892, 1.2871 (the bump), 1.3438, 1.3497. Which one a start reaches is the optimiser's path,
  so no rule over two or three starts makes the outcome the same on every CPU. A rule that let an ok result
  give way to a not-ok one of lower χ² was tried and did nothing here: every candidate is ok. **CI pins
  OpenBLAS's kernel** (`OPENBLAS_CORETYPE: Haswell` in `tests.yml`, `nightly.yml`, `figures-on-runner.yml`; the
  perf session found it, probe run 47223231232 on an EPYC 9V45 confirmed it: 49 of 49), so every runner computes as the owner's PC (AVX2) does.
  For users the reader's number on a series with no line still depends on the machine, between two honest
  answers (the fallback at the detector's width, or a noise bump the check accepts, both with their errors):
  #441.
- **How it is known:**
  - test `tests/test_peaks.py::test_a_collapsed_line_is_not_ok`, `::test_multistart_recovers_from_a_collapsed_start`,
    `::test_multistart_keeps_the_single_starts_fit_where_it_is_the_minimum` (the collapse made by a stand-in
    for curve_fit, so they run on any CPU);
  - CI probe runs on the throwaway branch `claude/local-data-407-linux-probe` (47204258047 … 47217403105): CPU
    model per run, per-series state with and without the fix.
- **Numbers that changed** (rule 1): AVX-512 runners now read as AVX2 runners on the #407 tests. Public blanks
  (E10-k, E9.2-a, E6.1-d; every condition of `xrf_blanks.design` × 5 series of the shootout's draws, seeds
  `[SEED, 13, condition_index, rep]`; `fit_line_series` defaults with `peaks.fit`'s `multistart` forced off, then
  on): 4 of 350 series change, 3 in fallback kind, all where a line is at 10 % of the background, in both
  directions; pull mean, SD and 68 % coverage the same. OUTPUT_DECISIONS row of 2026-12-03, C108.
