# The burn limit follows the separated reading; main's history is left as it is

- **Date, who:** 2026-11-29, main man (asked of the owner).
- **Answers:**
  - **"Follow separated now":** with the trend fits' timescale bound in place (#224), the limit of a GID burn (its
    safe time, and the timeline's dose scale) comes from the separated reading, like the verdicts. The interim rule
    of 2026-11-28 (the limit from the stretched reading beside it,
    `docs/notes/2026-11-28-burn-limit-from-stretched.md`) is withdrawn.
    - NX burn 15: 39.1 s (stretched, beside it: 56.0 s). NX 14: 153.3 s.
  - **"Leave history as is":** the other PC's host and account names that #221 removed from the XRF hand-off stay
    in three old commits on `main` (728b73f, d60d1a2, c1d7b4a). `main` is not rewritten.
- **How it is known:** the owner's answers; run and test (`tests/test_burn_default.py::test_the_limit_follows_the_separated_reading`).
- **Numbers that changed:** the GID burn limit under the default reading (OUTPUT_DECISIONS, 2026-11-29).
