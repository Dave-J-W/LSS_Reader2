# MCA checks: #@CHANN against the spectrum, and a periodic pattern in the channel widths (#408)

- **Date, who:** 2026-12-03, local-data session (found by gidder on a private real run; #408). Revised the same
  day after a review (fix round of #408).
- **Answer:** `lss_core/mca_checks.py` has two GUI-free checks that return a plain message, '' when all is well.
  - `chann_mismatch(par, n_channels)`: SPEC's `#@CHANN n first last reduction` (kept by `mca_routines.mcaread`
    as `Par['Chann']`, field by field, None for a field that is not a finite number) against the number of
    channels the spectrum holds. It reports a wrong count whenever the count is there (a one-field header too),
    and a `last - first + 1` (divided by the reduction) that disagrees when both are there. It says that the
    reader numbers the channels one by one from `first` (#353). A reduction other than 1 is mentioned with what
    it means: the spectrum's channels are the unreduced channels first, first + r, ..., while the reader numbers
    them first, first + 1, ...; a reduction of 0 or below is taken as 1, and the message says so.
  - `channel_width_pattern(counts, variance_scale=None)`: on a series' sum of **raw counts**, a periodic
    pattern in the channel widths with period 2, 3, 4 or 8. The counts are high-passed by a centred 2x24 moving
    average (24 is a multiple of every period, so the smooth keeps none of the pattern and keeps straight lines
    exactly). Each class mod p gives its fractional excess; their exact Poisson covariance follows because the
    filter is linear. A chi2 against a common value (p - 1 dof) is used rather than against 1, because a line's
    curvature shifts every class by nearly the same amount. Bonferroni over the periods (alpha 1e-3), an
    amplitude floor of 0.3 %.
    - **Ends:** channels within 24 of either end are dropped, so that no channel's smooth, nor its variance,
      reaches the 12 end channels where the smooth is not defined (an overflowing last channel or a spike in
      channel 0 used to give false alarms).
    - **Lines:** two masks, each widened by 16 channels: the relative second difference of a 9-channel average
      above 0.3 (steep places), and the second difference of the smooth at lag 12 over its Poisson standard
      deviation above 5 (any curvature the counts make significant). The second catches narrow lines low on the
      background (sigma 1 channel, 0.5 to 1 times the background high), whose relative curvature stays below
      0.3 but which leak into period 8 at 1e8 counts. The smooth is free of the pattern, so the pattern cannot
      mask itself. (The first version said that lines narrower than about 6 channels were masked; only steep
      ones were.)
    - **Which period:** from the least common multiple L of the significant periods, down to the smallest
      least common multiple of some of them whose pattern, fitted to the L classes, leaves no residual at the
      same level. So a pure period 2 (significant also as 4 and 8) is reported as 2, widths +3, -1, +1, -3 %
      (a period-2 part plus a period-4 one) as 4 (the first version picked the smallest p-value, 0 after
      underflow, and reported 2), and a period-3 pattern plus a period-4 one as 12. An underflowed p is printed
      as `p < 1e-300`.
    - **Raw counts:** counts that are not whole numbers are refused (`refused` True, a message). The dispersion
      (the median of the squared fourth difference at lag 24 over its Poisson variance, over the median of
      chi2(1): free of every tested pattern and of the curvature) must lie in 0.7 to 1.4, else refused too (a
      spectrum times 2 gave false alarms in 27 of 200 before); inside, the covariance is multiplied by
      max(1, dispersion). With `variance_scale` the caller gives Var(c) = variance_scale * c and both refusals
      are skipped.
- **How it is known:** synthetic spectra only (`tests/test_mca_checks.py`: 4096 channels, six Gaussian lines of
  sigma 2 to 15 channels on a low-energy tail and a Compton hump behind a threshold, Poisson noise; plus a
  flat-start spectrum for the ends, `exp(-ch/15) + 1e-3`, and four sigma-1 lines low on the background).
  Measured with the test's generators after the fix (before it, in brackets):
  - no pattern: 0 false alarms in 400 seeds at 1e5 to 1e7 counts, and 0 in 200 at each of 1e5, 1e6, 1e7, 1e8,
    1e9; each period's p below 0.05 in 4 to 14 of 200 (10 expected); dispersion median 1.00, range 0.77 to
    1.22;
  - last channel 5e6 at 1e7 counts: 1 alarm in 100, a chance one that the same seed gives without the overflow
    [100 of 100]; a spike of 0.1 or 1 times the total in channel 0 of a flat start, at 1e6 and 1e7 counts: 0 of 30 in
    each case [22 to 30 of 30];
    `exp(-ch/15) + 1e-3` at 1e6: 0 of 200 [7 of 200];
  - sigma-1 lines low on the background at 1e8: period 8 below the Bonferroni level in 0 of 30 [28 of 30],
    0 alarms in 30 at 1e9; a period-4 pattern among them at 1e7 still found as 4 in 30 of 30;
  - spectrum times 2: refused in 50 of 50 (dispersion 2.00); times 1.5: refused in 44 of 50, the other 6 tested
    with the dispersion found, 0 alarms; times 2 with `variance_scale=2`: 0 alarms in 50;
  - widths +2, -1, -2, +1 % (period 4): found in 21 of 50 at 1e5 (20 as 4, 1 as 8) [26 of 50], 50 of 50 as 4 at
    1e6 and 1e7; the same at a quarter of the size: 0, 9 and 50 of 50 at 1e5, 1e6, 1e7;
  - widths +2, -2 % (period 2): 39 of 50 at 1e5, 50 of 50 at 1e6 and 1e7, all as 2;
  - widths +3, -1, +1, -3 %: as 4 in 50 of 50 at 1e6 and 1e7 [as 2 in 20 of 20 at 1e7]; at 1e5 found in 47,
    of them 45 as 2 (the period-4 part not yet significant) and 2 as 4;
  - widths +2, -1, -1 % (period 3): 16 of 50 at 1e5, 50 of 50 at 1e6 and 1e7 (one as 6 at 1e6, through a chance
    period-2 p of 2e-5; no pattern leaked into the other periods' p-values in 200 seeds); periods 3 and 4
    together: as 12 in 20 of 20 at 1e7.
  The real case (a few % with period 4 on a Dante-like readout) was seen on private data; no numbers from it
  are given here.
- **On a real spectrum (gidder, the same day, by a run on the private data):** the width test does **not** yet
  work there. With the default masks it never finds the known period-4 pattern, because the curvature-significance
  mask marks nearly every channel of a real spectrum at 1e7 counts or more. With that mask off it finds the pattern
  clearly at period 4, but the dispersion check then refuses the raw counts as non-Poisson, and on the whole run's
  sum it reports period 8 and makes periods 2 and 3 significant. The synthetic spectra above are smoother than real
  ones at the 25 to 100 channel scale. So Fit lines calls only `chann_mismatch` (which fired correctly on that
  run's header); the width test waits for #419.
- **Numbers that changed:** none in the reduction (a new check). Fit lines reports `chann_series` (each message
  once per fit, with how many spectra it concerns) in the Messages pane, and `Experiment.fluorescence` keeps it in
  `checks` (`tests/test_gui_mca_fit_check.py`, `tests/test_mca_checks.py`). `mca_routines` keeps a partly unreadable `#@CHANN` field by field and no longer raises on `inf`.
