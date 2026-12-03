# MCA checks: #@CHANN against the spectrum, and a periodic pattern in the channel widths (#408)

- **Date, who:** 2026-12-03, local-data session (found by gidder on a private real run; #408)
- **Answer:** `lss_core/mca_checks.py` has two GUI-free checks that return a plain message, '' when all is well.
  - `chann_mismatch(par, n_channels)`: SPEC's `#@CHANN n first last reduction` (now kept whole by
    `mca_routines.mcaread` as `Par['Chann']`) against the number of channels the spectrum holds. It reports a
    wrong count, or a `last - first + 1` (divided by the reduction) that disagrees, says that the reader numbers
    the channels from `first` (#353), and that the energy axis may be shifted. A reduction other than 1 is
    mentioned too. No header: nothing.
  - `channel_width_pattern(counts)`: on a series' sum, a periodic pattern in the channel widths with period
    2, 3, 4 or 8. The counts are high-passed by a centred 2x24 moving average (24 is a multiple of every
    period, so the smooth keeps none of the pattern and keeps straight lines exactly). Each class mod p gives
    its fractional excess; their exact Poisson covariance follows because the filter is linear. A chi2 against
    a common value (p - 1 dof) is used rather than against 1, because a line's curvature shifts every class by
    nearly the same amount. Bonferroni over the periods (alpha 1e-3), an amplitude floor of 0.3 %, and the
    fundamental is reported (a period-2 pattern is also a period-4 one). Channels near narrow lines (sigma
    below about 6 channels) are masked, because such a line has counts at the pattern's frequency.
- **How it is known:** synthetic spectra only (`tests/test_mca_checks.py`: 4096 channels, six Gaussian lines of
  sigma 2 to 15 channels on a low-energy tail and a Compton hump behind a threshold, Poisson noise). Measured
  with the test's generator:
  - no pattern, 1e5 to 1e7 counts: 0 false alarms in 400 seeds (the test asserts at most 2 in 200); the
    per-period p-values are close to uniform (5 % level: 3 to 8 % per period over 300 seeds at 1e5, 1e7, 1e8);
  - without the narrow-line mask, one seed at 1e8 counts gave p = 7e-4 for period 8: the mask is needed;
  - widths +2, -1, -2, +1 % (period 4): found in 26 of 50 seeds at 1e5 counts, 50 of 50 at 1e6 and 1e7, with
    class amplitudes within 0.1 % of the truth on average at 1e6;
  - widths +2, -2 % (period 2): found as period 2 in 48 of 50 at 1e5, 50 of 50 at 1e6 and 1e7.
  The real case (a few % with period 4 on a Dante-like readout) was seen on private data; no numbers from it
  are given here.
- **Numbers that changed:** none (a new check; Fit lines will report the messages in a later commit).
