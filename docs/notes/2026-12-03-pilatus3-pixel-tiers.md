# PILATUS3 frames: the reflectivity boxes leave out the module edge and camserver's −2 pixels (#391)

- **Date, who:** 2026-12-03, Detectors session (#391, part of the PILATUS3 package #394)
- **Answer:** this applies to frames whose detector has a record in `lss_core/data/pilatus` (the 200K, S/N
  2-0325), with the camserver model on (the #390 switch).
  - `TwoDDetector.sumROI` sums each box over the pixels its tiers allow, times n / m, so the box still stands
    for its whole area:
    - tier 0 (camserver's −2 pixels, and any negative pixel) and tier 1 (the module edge, 2 pixels deep) are
      left out of every box;
    - tier 2 (the edge ramp, 2–7 pixels in) is left out of the background boxes.
  - The error and the budget's monitor terms are scaled the same way. A −2 pixel therefore never makes a NaN
    error (D11).
  - A signal box on a chip boundary (tier 3) is reported, not masked. Presented frame: rows 59–61, 120–122, …,
    425–427 and columns 96–98.
  - The window records each frame's tiers when it reads the frame and passes them to `frame_row`, because its
    detector object has opened other frames since.
  - GID sums whole rows and columns, not these boxes, so it is not covered yet.
- **How it is known:**
  - Test `tests/test_synthetic_camserver.py -k "tiers or chip"`: camserver frames with known values in each
    tier.
  - Run: NX school scans 6–9 with and without the tiers give identical curves, because no box reaches them.
  - The tiers themselves were measured on 887 frames and the 4.5 keV flat field (#391, Detectors workspace).
- **Numbers that changed** (rule 1): none on NX. See the `OUTPUT_DECISIONS` row of 2026-12-03 (#391) and
  COMPARISONS C105.
