# PILATUS3 frames: each pixel's error now follows camserver's arithmetic (#388)

- **Date, who:** 2026-12-03, Detectors session (#388, part of the PILATUS3 package #394)
- **Answer:**
  - sqrt(value) treats a pixel as a photon count. A PILATUS3 value is not one: it has been rate-corrected and
    multiplied by a flat field.
  - The reader now takes the counts the counter saw, n = T · obs(c / T), and gives σ = FF · g · √n, with g the
    rate correction's slope. It adds each of camserver's two roundings only where that rounding moves the
    value: min(1/12, correction²).
  - An empty pixel keeps σ 0. At NX school rates σ is about √FF × sqrt(value). Near the critical angle,
    where the rate correction is largest, it is up to 1.7 % larger.
  - A saturated pixel has no σ (its value is a lower bound). It keeps sqrt(value) until the point flags of
    #388 land. Camserver's −2 pixels and pixels the bad-pixel pass replaced also keep sqrt(value).
  - Every path gets it, because `TwoDDetector.openFile` sets it: the window, `lss_core`, GID and Tools.
  - Off together with the exact flat field: the preference "PILATUS3: as camserver stored, sqrt errors
    (legacy)", or `lss_core.images.FLAT_FIELD_EXACT = False`.
  - Results are cached per file (`pilatus3.frame_errors`): 5 ms to compute a frame, then 0.6 ms for each
    later read.
- **How it is known:**
  - Test `tests/test_pilatus3.py`: a Monte Carlo of Poisson counts on the counter, stored by the measured
    arithmetic. The new σ matches the scatter within 5 % at 10³–4 × 10⁵ cps.
  - Run: NX school scans 6–9 with the switch off and on.
  - The conservative form against the dead-time form is settled by the dispersion test (#393).
- **Numbers that changed** (rule 1):
  - NX 6–9, default reduction: specular σ median −0.03 %, from −0.13 % (Qz 0.45) to +1.7 % (Qz 0.02); R within
    6 × 10⁻⁶.
  - The `OUTPUT_DECISIONS` row of 2026-12-03 (#388) and COMPARISONS C104.
  - The legacy export fixtures are made with the switch on (legacy) and are unchanged.
