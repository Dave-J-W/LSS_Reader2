# The between-scan step error is built as an option, off by default (DATA_NEEDS 17c)

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "yes, build
  it, off by default".
- **What:** `Experiment.reflectivity(..., between_scans=True)` adds an extra relative step error X to each
  join's factor error.
  - **X depends on the later scan's lowest Qz** and on the minutes between the two scans' overlap points.
    The table is `patching.BETWEEN_SCANS_17C`:
    - none below 0.05;
    - 0.8 % at 0.05–0.25 once the overlap points are a minute or more apart;
    - 5.6 % above 0.25.
  - **Where it goes:** `reflectivity.patch` folds X into the factor's error before the points, so the error
    column carries it. `patching.chain` adds X² to the step variance, so `covariance('stitched')` and the
    joint replay carry it too.
  - **Values:** they never change.
  - **Minutes:** from the point times. Where they can't be matched (masked or merged rows), the term applies,
    which errs on the cautious side.
  - **Refused:** the legacy patch refuses it, because its files never change.
  - **Recorded:** `settings['step_terms']` and `settings['join_minutes']` keep what was used.
- **Check on the real joins** (825 steady joins, 14 later beamtimes; table refitted without each run):
  - inside ±1: 72 → 83 %; inside ±2: 84 → 94 %; beyond 3: 10.2 → 3.3 %;
  - above Qz 0.25: 31 → 69 %, 54 → 88 %, 31 → 4.8 %;
  - 0.05–0.25: beyond 3, 8.5 → 4.9 %; below 0.05 unchanged.
  - The tails stay heavier than a Gaussian: 4.8 % beyond 3, against 0.27 %.
- **How it is known:** `tests/test_between_scans.py` (off is bit for bit; values unchanged; X² exact; legacy
  refused). The real check is in the private `split17c_publish.py`, giving `option_check` in
  `docs/studies/excess_remedy_real/joins/numbers.json`. COMPARISONS C73.
- **Not done:**
  - no window control, so it is scripting only;
  - not a default (the owner's word);
  - not tested against data before the later beamtimes;
  - a heavier-tailed model (a Student t for the step) is not built.
- **Numbers that changed:** none (off by default).
