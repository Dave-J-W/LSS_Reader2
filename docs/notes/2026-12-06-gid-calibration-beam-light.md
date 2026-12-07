# A narrow beam's light biases the single-frame distance calibration; the reader now divides it out

- **Date, who:** 2026-12-06, gidder (found while making #483's known-truth study).
- **Finding:** a single frame's peak spans a few detector columns, and with a narrow beam those columns see
  footprint points that receive different light. The fitted centre is pulled towards the brighter columns.
  Det_Th moves the columns along the beam axis, so the pull changes from frame to frame: the frames then agree
  best at a wrong S4-detector distance, and they agree well there (χ²/dof about 1), so the calibration's own
  checks pass. On synthetic sets with NX 11's beam profile (`tests/synthetic/gid_pinhole.py`, `NX_BEAM`) the
  frames as they are calibrate about 3 mm short of the true 271 mm whatever the header says, with stated errors
  of 0.2-0.4 mm. Dividing each column's counts by the light the true profile puts there gives 271; dividing by
  the light the level's own response 'beam' finds (`pinhole.level_light`) does too.
- **What changed:** `gid.calibrate_level` (the set's calibration since #483, and the worksheet's Fit) divides
  that light out of the single frames (`pinhole.calibrate_distance(light=)`). With uniform light it changes
  nothing measurable. NX 11 + 12: 265.8 ± 1.1 → 265.9 ± 1.2 mm, so NX's short distance is not this bias.
- **How it is known:** run `python tests/tools/gid_defaults_483.py` (`docs/studies/gid_defaults_483/`); test
  `tests/test_gid_defaults_483.py::test_the_beams_light_is_divided_out_of_the_calibration`.
- **Numbers that changed:** NX 11 + 12's join at #483's defaults, 1.1612 → 1.1623 (± 0.0146; 1.1619 before the light was refitted at the calibrated distance, the review's fix round): the
  `OUTPUT_DECISIONS` row of 2026-12-06 on #483. The single frames' "ground truth" of hand-off 06 carries the same
  pull where the light differs across a peak; the GID method survey now fits them both ways.
