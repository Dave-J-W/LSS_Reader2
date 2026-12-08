# Fit lines on every real EXAFS energy scan: all fit with the line named; the background matters at the top

- **Date, who:** 2026-12-08, gidder (asked by the owner: "confirm that we can fit all the exafs scans (and show
  me all of the reduced plots) ... don't lose the capability").
- **What was run:** every `escan` with MCA spectra in four SPEC files of one group, three run cycles of 2026:
  180 energy scans, 23 750 spectra of the 7-element detector (all elements summed), L3 edges at 6.2-9.3 keV,
  each scan's main line La1 ± 0.275 keV. Per scan: the window sum (`exafs.exafs`) and the window's Fit lines as
  one series, three ways: as the window does by default (the range only, a quadratic background), with the line
  named (La1; this turns on the check of the sum's line and the fallback, #407), and with the line named and a
  linear background. A fifth SPEC file's energy scans (undulator gap tests through the absorbers) hold no MCA
  spectra, so there is nothing to fit there. The curves stay private; the pages were shown to the owner.
  Then the owner's rule ("if monc is below 2000 cps then don't bother with that data") went into `exafs.exafs`
  and `exafs.fitted`, and the batch tool was run again on the four files with it.
- **Answer:**
  - **With the line named, every scan fits** and every spectrum gets a number: 13 scans on the fallback (the
    detector's width, flagged), none refused. With the 2000 counts/s rule, 12 points of 6 scans are left out
    (23 738 spectra). The fallback's 13 and the background's numbers below come out the same with and without
    it; the run without a line named was not repeated with it.
  - **As the window does by default (no line named), 5 short scans get no number** (31 spectra): they stop below
    the edge, the sum shows no credible line, and with no line energy there is no fallback. Naming the line in the
    Fit options gives them the fallback's number.
  - **6 scans raised in every mode** ("SVD did not converge"). Each holds points whose spectrum has no count in the
    box: the last points of an aborted scan, or its first ones. fitcore's Poisson step divides by such a point's
    zero weights, and the one point makes the whole series' fit raise, so the window says "no fit in the range".
    `exafs.fitted` gives those points 0 with one count's error, as the window sum does, and fits the rest; a scan
    of empty points only (one, of 3 points) gets those rows. The fix belongs in xrf-fitbench's
    `fitcore/peaks.py` (`_poisson_step`). Reproduced on synthetic data:
    `tests/test_exafs.py::test_an_empty_aborted_point_is_left_out_and_said`. **With the 2000 counts/s rule**,
    five of the six lose those points before the fit, because their monitor was slow too: the 12 points the rule
    leaves out are their 9 empty points and 3 that had counts. The sixth, the scan of 3 points, sits behind the heaviest absorber with a normal
    monitor, so it still takes this path; its page says there is nothing to draw, since one count's error
    through that absorber is about 1e19 on the scale.
  - **The background under the line moves with the incident energy.** Above the edge, the Si escape and the low
    tail of the elastic and Compton peaks rise into the box from below: on one scan the side bands' estimate of
    the background in the box grew from 28 to 121 normalised counts between the edge and the scan's end. The
    default quadratic background over the narrow box then takes counts from the line. Over the last 20 points of
    each full scan (151 scans with no fallback and no caution), the quadratic fit over the linear one has a median
    of 0.972 (range 0.854 to 1.067; 8 scans below 0.9). On one of the worst scans, at its last point, a constant
    background, a linear one and a quadratic over a box 1.6 × as wide agree with each other to 1.5 % (274-278),
    and the default is 15 % below them (236). Which is right is not known from real data: a known-truth study
    (synthetic energy scans with the measured backgrounds, in xrf-fitbench) has to decide it. For EXAFS, Athena's
    post-edge normalisation takes out most of a smooth tilt; the edge step and the normalised curve's slope still
    change.
  - **Scans at the 7.51 keV edge in one run hold a second line in the box.** The batch tool flags five of them
    (a sixth of that run and edge is on the fallback, and not flagged). On their sum the line sits 65-81 eV above
    the one asked for and is 0.25-0.28 keV wide. Where the scan starts below the edge, their fit there is 23-34 %
    of the level above. Their fit also comes out 1.07-1.29 × the window sum (a fitted shape wider than the box).
    Fe Kα (6.40 keV, 0.13 keV above the line, excited at every point of these scans since the Fe K edge is at
    7.11 keV) would do it; not proven. Their curves are a blend, and a fit with that line as a second peak at a
    fixed centre is needed before they are used. The same edge's scans in another run do not show it. The pages
    flag such scans: the sum's line over 30 eV off the line asked for or over 0.22 keV wide, the fit below the
    edge over 10 % of the level above, or the fit above the window sum. One more scan is flagged, at the 6.21 keV
    edge: it stops at the edge, and the weak line on its sum is 34-41 eV below the one asked for.
  - **Two checks meet energy scans:** #459's measurement of the detector's noise from the elastic peak declines on
    most energy scans (the elastic moves across the scan, so on the sum it sits away from the first point's
    energy), and Fit lines uses the 0.12 keV default; its words then blame the energy calibration, which is
    misleading here. On the narrow scans (± 50 eV) it is accepted. The channel-width test (#458) is not made: the
    7-element detector's counts are dead-time corrected by the detector, not whole numbers.
- **What is kept:** `lss_core.exafs.fitted` (the line fitted, on `exafs`' scale, ready for Athena) and
  `lss_core.exafs.edge_line`; `tests/tools/exafs_batch.py`, which fits every energy scan of a SPEC file and draws
  the pages (the Tools item "EXAFS: fit every energy scan"). Each page holds four scans. Each panel shows the
  window sum and both fits with ±1σ bands, and below them each fit over the sum. Both axes carry a legend, which
  gives the median relative σ above the edge (on most full scans the bands are thinner than the line) and the
  scan's notes in red. C133 in `COMPARISONS.md`.
- **How it is known:** a run on the owner's PC (private data; the batch tool's first form, whose numbers the tool
  reproduces to 5e-6 on two of the scans), then the batch tool itself on the four files with the 2000 counts/s
  rule; tests in `tests/test_exafs.py` (synthetic energy scans with a Gaussian line on a flat background: the
  fit gives mu back without the background, the empty points, the slow monitor, the errors' coverage of Poisson
  noise, the batch tool's outputs).
- **Numbers that changed:** `exafs.exafs` leaves out a point whose monitor counted below 2000 counts/s: 12 of
  the 23 750 points of these scans, in 6 of the 180 (`OUTPUT_DECISIONS.md`, 2026-12-08). Fit lines is
  unchanged; `exafs.fitted` is new.
