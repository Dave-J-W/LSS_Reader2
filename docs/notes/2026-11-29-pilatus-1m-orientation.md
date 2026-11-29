# Pilatus 1M: the beam pixel is right, and the reflection moves along columns

- **Date, who:** 2026-11-29. Measured by GID guy on the owner's PC (#236), at main man's request (F17, #147).
  Recorded here by main man.
- **Answer:**
  - **`#B5 x y D 0` lands on the direct beam** the way the reader reads it, in `#B1`'s slot, with the column
    flipped as `detector_qoff.expected_pixel` does. On two beamtimes (6 direct-beam scans, 3 header settings)
    the row and column differences are 0 px, and the spot's centroid is within 0.8 px. The other readings miss:
    the unflipped raw column by 2 and 24 columns, the swapped pair by 102 rows.
  - **On the 1M the reflection moves along columns, not rows.** In 16 low-angle reflectivity frames the
    specular spot stays on the beam's row (within 2 rows). It sits at smaller column index by the predicted
    2α·D/p: within 1 px up to 55 px out, then 3–13 px short further out (not investigated). So the 1M sits
    rotated 90° from the 100K in the reader's frame.
  - The spot moves with Qz in these scans, so the arm does not follow the reflection there.
    `detector_qoff`'s premise and its row fit, the F42 relative route's direction, and the reflectivity
    boxes' default direction do not suit 1M frames (reasoned, not tested; F18).
- **How it is known:** run on real frames (the data session's snippet in #236, plus a centroid). Published:
  frame shape (981, 1043) and pixel differences only.
- **Numbers that changed:** none. The open assumption of 2026-11-29 in `OUTPUT_DECISIONS` is confirmed and
  removed.
