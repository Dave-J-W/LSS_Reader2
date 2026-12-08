# #462: the reader's PILATUS counting sigma is right at moderate rates; bright frames without a detector record hid full counters

- **Date, who:** 2026-12-08, main man (#462, found by gidder in #456)
- **Answer, moderate rates (1.5-2.5 x 10^6 counts in the signal box):** the reader's counting sigma is Poisson on
  the box's pixel sum, exactly. The 1.23-1.40 in variance that #462 saw is the budget's monitor term,
  u_M = 0.04 % of Monc per frame (`errors.MonitorModel`, the owner's value since 2026-11-17): the relative
  variance is 1/N + u_M^2, so 1 + 1.6 x 10^-7 N over pure counting, 1.24-1.40 at these N. The checkerboard
  cancels it by design (it moves every pixel of a frame together). Not a defect; nothing changed.
- **Answer, 2 x 10^7 counts:** those two series' signal boxes hold a few pixels pinned at Count_cutoff in every
  frame: full counters, so the points are lower bounds, and their pixels "noisier than Poisson" are not
  counting noise. The detector of that beamtime has no record in `lss_core/data/pilatus` (its file names do not
  give a serial the registry knows), so the reader built no pixel model for its frames and never flagged them.
  Fixed: `pilatus3.saturated_by_cutoff` finds full counters from the header alone, and the points are flagged
  and left out as a known detector's are (`OUTPUT_DECISIONS` row of 2026-12-08).
- **How it is known:** run on the private series (aggregates only): with the monitor term off
  (`MonitorModel(sigma=0)`) the variance ratio falls by 1.395-1.401 on the moderate series and 4.39-4.58 on the
  bright ones, R unchanged; the bright frames' top pixels sit at Count_cutoff x k / 1024, the same in every frame
  sampled. Tests: `tests/test_saturation_no_record.py`.
- **Numbers that changed:** the points of frames with full counters on detectors without a record are left out
  by default (2 of 19 private series, all their points); public data unchanged.
