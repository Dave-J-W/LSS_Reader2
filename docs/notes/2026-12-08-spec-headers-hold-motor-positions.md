# The SPEC headers do record the motor positions at each scan's start

- **Date, who:** 2026-12-08, gidder (found while doing #507)
- **Answer:** at 15-ID each `#P<n>` line holds motor names (as `#O<n>` does). The positions follow on the unlabelled
  `#` line after it. So a scan's header records Sample_H, Sample_X, Tilt, the S1 and S4 gaps and the rest at its
  start. These are user positions; the users' `set` lines (`#C ... reset from x to y`) put them in a fixed frame.
  The reader's parser reads them: NX 11's `parameters` give Sample_H −1.9535, Sample_X 14, S1T = S1B = 0.04997.
  Positions per point are still not recorded in reflectivity scans.
- **What was wrong:** four readings said the headers hold no positions:
  - #507's first bullet, which I corrected on the issue;
  - C130's summary (`docs/studies/excess_scatter/by_cycle/summary.md`, its "Settings within a cycle"), now
    corrected there;
  - `docs/handoff_out/02-absorber-patch-check.md` ("its `#P` lines repeat the names, so the slit settings could
    not be read");
  - the frozen log in `docs/physics_notes.md` (the same NX file).

  Each read the name line as the whole record. The last two are left as written: a hand-off already sent, and a
  frozen log.
- **What the NX file says:** the 02 hand-off inferred slit changes at two of NX's joins from Monc/Monp, which
  jumped ×4.5 across S7→S8 and ×1.4 across S8→S9. The headers confirm them. S1T = S1B is 0.0100 mm in scans 6
  and 7, 0.0500 in scan 8 and 0.1000 in scan 9 (S1L = S1R = 1 throughout): S1's vertical gap opened ×5, then ×2.
- **How it is known:** reading C112's private files (the headers of their scans) and NX's
  (`sample_data/NX_school/2026sep/20260923`, scans 6 to 9 and 11); run `Experiment(...).scans[n].parameters`. The
  liquid-level-drift skill had it right already.
- **Numbers that changed:** none. #507 uses the S1 gap per scan (`docs/studies/excess_scatter/setup_height/`).
