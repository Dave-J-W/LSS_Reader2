# Fit lines on every real EXAFS energy scan: all fit with the line named; the background matters at the top

- **Date, who:** 2026-12-08, gidder. The owner asked: "confirm that we can fit all the exafs scans (and show me
  all of the reduced plots) ... don't lose the capability".
- **The study itself is private.** It is in LSS_Reader2-private, `studies/exafs_fit_lines`. The owner moved it
  there at the 2.1.5 privacy audit because its edge energies name the elements studied. This file keeps only
  what may be public.
- **What was run:** every `escan` with MCA spectra in four SPEC files of one group, from three run cycles of 2026.
  That is 180 energy scans and 23 750 spectra, with the 7-element detector summed. Each scan was reduced four
  ways:
  - the window sum (`exafs.exafs`);
  - the window's Fit lines with its defaults (the range only, a quadratic background);
  - Fit lines with the line named;
  - Fit lines with the line named and a linear background.
  The owner's rule ("if monc is below 2000 cps then don't bother with that data") then went into `exafs.exafs`
  and `exafs.fitted`, and the batch tool was run again with it.
- **Answer:**
  - **With the line named, every scan fits and none is refused.** 13 scans are on the fallback (the detector's
    width, flagged). The 2000 counts/s rule leaves out 12 points of 6 scans.
  - **With the window's defaults (no line named), 5 short scans that stop below the edge get no number.** Naming
    the line in Fit options gives them the fallback's number.
  - **6 aborted scans raised in every mode.** Each holds points with no count in the box, and fitcore's Poisson
    step divides by their zero weights. `exafs.fitted` gives those points 0 with one count's error, as the window
    sum does, and fits the rest. The fix belongs in xrf-fitbench's `fitcore/peaks.py`. Reproduced on synthetic
    data: `tests/test_exafs.py::test_an_empty_aborted_point_is_left_out_and_said`.
  - **The background under the line moves with the incident energy.** Above the edge, the escape and scatter
    tails rise into the box from below. Over each full scan's last 20 points, the quadratic background's fit
    over the linear one has a median of 0.972 (range 0.854 to 1.067, 151 scans). Which is right is not known
    from real data: a known-truth study in xrf-fitbench has to decide it.
  - **Some scans hold a second line in the box,** and the batch tool flags them. A fit with that line as a
    second peak is needed before they are used.
  - **Two checks meet energy scans:**
    - #459's noise measure declines on most of them and uses the 0.12 keV default;
    - the channel-width test (#458) is not made, because this detector's counts are dead-time corrected.
- **What is kept:**
  - `lss_core.exafs.fitted` and `lss_core.exafs.edge_line`;
  - `tests/tools/exafs_batch.py`, the Tools item "EXAFS: fit every energy scan";
  - C133 in `COMPARISONS.md`.
- **How it is known:** a run on the owner's PC (private data), then the batch tool on the four files with the
  rule. The tests are in `tests/test_exafs.py`, on synthetic energy scans.
- **Numbers that changed:** `exafs.exafs` leaves out a point whose monitor counted below 2000 counts/s
  (`OUTPUT_DECISIONS.md`, 2026-12-08). Fit lines is unchanged; `exafs.fitted` is new.
