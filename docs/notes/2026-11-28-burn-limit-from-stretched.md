# GID burns: the verdicts read separated, the limit stays with stretched

- **Date, who:** 2026-11-28, main man (asked of the owner while switching the default, #143).
- **Answer:**
  - Switching GID burns to 'separated' made NX burn 15's limit (the 95 % confident time to a 5 % change) fall from
    56 s to 0.8 s, and the timeline's dose scale from 1.9 × 10¹² to 2.8 × 10¹⁰ photons/mm².
  - The cause: the separated width's first frame is 1.054 × the mean while the next frames are about 0.91, and a
    double exponential wins the AICc comparison by giving that one frame a fast component. The separated widths
    are also noisier, 2 % per frame against 1.4 %.
  - The owner chose "Separated, limit from stretched": verdicts and changes use separated, with stretched beside
    them, and the limit and the dose scale come from the stretched reading until the limit's model choice is
    robust (#219).
- **How it is known:** run (`Experiment.burn(15, estimator=...)`); test
  `tests/test_burn_default.py::test_the_limit_comes_from_the_stretched_reading`.
- **Numbers that changed:** the GID burn default (OUTPUT_DECISIONS, 2026-11-28); the limit did not change.
