# The "+ covariance" box is on by default; the joint sidecar's 10 % shortfall is accepted

- **Date, who:** 2026-12-01, questor. Asked of the owner for #308 item 4 (#142 B2, main man's MQ-1).
- **Answer:** **Turn it on by default**, and **accept the sidecar being about 10 % small** at guard p 0.7 (√Σ 0.85–0.89 against the true spread, 0.88–0.95 at p 0.3; the former patching session's review, `docs/reports/downstream_covariance.md`). Nothing is inflated. A downstream fit that uses the covariance stays honest (pull SD about 1). Every reflectivity Export then writes the sidecar beside the legacy files. Note: the guard stays at p 0.3 (see the guard note), so the p 0.7 figure is the worse of the two quoted.
- **How it is known:** the owner's answer; the 10 % and the pull SD are the cited report's numbers, not rerun here.
- **Numbers that changed:** no number of an existing file changes; a new file is written by default, so the default of the `+ covariance` option changes (OUTPUT_DECISIONS row when built).
