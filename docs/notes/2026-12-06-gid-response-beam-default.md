# The GID response default: 'beam' with per-set distance calibration (MQ-12, #79)

- **Date, who:** 2026-12-06, gidder (the owner's answer, relayed on #55 at 18:09Z, item 6)
- **Answer:** "yes, make response 'beam' with per-set distance calibration the default". It changes output
  numbers, so the change needs an `OUTPUT_DECISIONS` row with before and after values (rule 11), and the
  owner's answer stands in for the paused rule 12's study.
- **The work:** #483 (lane:local-data, claimed by gidder), after #448's GID σ fix.
- **How it is known:** the owner's answer; nothing measured or changed yet.
- **Numbers that changed:** none yet (they come with #483's commit).
