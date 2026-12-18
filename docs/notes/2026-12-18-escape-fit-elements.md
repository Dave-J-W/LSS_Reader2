# The Si escape in the per-element fit: 'auto' keeps the default on real energy scans; a forced fit misleads

- **Date, who:** 2026-12-18, gidder. Found while doing #739 step 5 (the one fit engine): the per-element fit now takes
  the Si escapes setting (strip, none, fit, auto) as Fit lines does.
- **Answer:** On the owner's real seven-element energy scans the escape does not decide the result. 'auto' keeps the
  default there. A forced 'fit' moves the strongest points by a few per cent without fitting them better.
  - **'auto' declines.** The escape found on the series' sum is 0.13 and 0.18 of the box's counts at its peak on the
    two scans, under the gate's 0.70. So 'auto' strips at the scan's own measured scale, as the default does, and gives
    the default's numbers to the bit.
  - **The sum misreads the escape.** Fit lines' `fit_escape` (one line, the escape's template and a cubic) gives a
    negative size on both sums: -8.4 and -6.4 x Reed's fraction, 60 and 40 eV from his place. In an energy scan the
    scatter peak's escape moves with the beam, so the sum smears it over the window.
  - **A forced 'fit', point by point.** Each point's size is free, bounded at 0.
    - Below the edge the template is nearly empty in the window, and Combined moves by a median 0.1 of its errors.
    - Across the edge the template holds only the scatter peak's high flank. The term takes a misfit at the window's
      low edge there, with sizes of 100 to 200 x Reed's fraction, and reads a median +0.5 % on one scan.
    - Where the scatter's escape lies inside the window, the line reads a median 0.2 to 2.5 % lower (to -2.9 %). The
      template sits 40 to 60 eV from Reed's place, too far to take the escape, so the size falls to 0 there.
  - **The default fits the strongest points poorly.** Where the scatter's escape is inside the window, the sum's
    chi2/dof is a median 14 and 81 on the two scans. The forced fit's is 4 and 36. That misfit is mostly the line's
    shape at high counts, not the escape.
  - **Synthetic known truth.** A line one detector width above the scatter peak's escape, drawn at 1.3 x Reed's
    fraction: the fitted escape reads the line without bias (pull means within 0.25). Stripping at Reed's fraction
    reads it about one error low, and leaving the escape about six errors high.
- **Two defects found on the real scans and fixed in step 5:**
  - An element whose template is empty in the window got an escape error of 0, with its size at its start. Such a
    point now gets no term, and the model holds the template scaled to a peak of 1.
  - The unbounded size went to -634 x Reed's fraction where the line's shape left a hole, which dug the model below
    zero. The floor rule (#705) drops those channels, so the error came out 0 again. The size is now bounded at 0.
- **How it is known:** runs on the owner's PC.
  - Card s100 (figures s100a and s100b) is in LSS_Reader2-private's `studies/exafs_fit_lines/trail`. Its script,
    `s100_card.py`, stays local with the private data.
  - The real-data test is `tests/test_private_escape_fit.py`, and the known-truth checks are `tests/test_escape_fit.py`.
- **Numbers that changed:** none. Every built-in strips, and the default paths are the same to the bit as step 4's.
  Two TO-CONSIDERs on #739, for the owner:
  - whether a forced 'fit' should guard itself, by falling back to stripping on a negative sum size or by taking
    Reed's place or the scan's measured scale (Fit lines too);
  - the default's misfit of the strongest real points.
