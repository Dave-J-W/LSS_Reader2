# An uncertainty account of every reduction flow, to decide which studies pay

- **Date, who:** 2026-12-08, the perf session (cloud), from the owner's remark on the status report: "A fair
  accounting of all the uncertainty calculations in all of the experiment reduction flows is useful, and good to
  keep updated. It could allow us to forgo some studies until later, and focus on the most important issues." Task:
  #513.
- **Answer:** `docs/UNCERTAINTY.md` holds one table per flow (shared inputs, reflectivity, GID, GIOXS and cuts,
  MCA and Fit lines, EXAFS, burns): each error term, whether it is in the error bar, its size with its source, what
  checks it, and its status. Its last section ranks what is not in the error bars:
  - **largest:** GID stray light (up to 10–14 % of a frame, a bound) and GID repeat drift (4.7 %); then the
    reflectivity between-scan steps (0.80–12 % per join, off by default), the nominal absorber factors outside a
    patch (13–24 % per step, P28), and Fit lines' energy calibration (#487);
  - **small enough to wait:** the monitor (0.04 % per frame), its dark offset (P21), the ROI box (P12), #422.
- **Found on the way:** Help > Error contributions, GID tab, said a subtracted background frame's error is not
  propagated. It has been since #466 (2026-12-05, C117); the row is corrected (`errorwindow.GID_ROWS`).
- **How it is known:** reading only (the code, `errorwindow.py`'s tables, `PHYSICS_ISSUES.md`, the invariants, the
  studies and issues cited row by row). `tests/test_uncertainty_account.py` checks that what it cites exists.
- **Numbers that changed:** none.
