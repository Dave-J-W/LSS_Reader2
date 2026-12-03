# The owner's answers to the speed survey's four questions (#406)

**Date:** 2026-12-03. **Who:** the owner, asked by main man for the perf session. **How known:** the owner's
answers in a menu; the reading of `lss_core/peaks.py` (`fit_scan`) and `lss_core/series.py` (scan roles).

1. **The first batch of no-change fixes:** #412 (no sympy or lmfit at start), #411 (the σ_Q bootstrap made
   once), #416 (the import tracer memoised), #410 (the scan-shape fit cached and on a worker), #414 (the
   faster SPEC parse) and #413's part 1 (`program_version()` once per process). The owner chose this over the
   perf session's four.
2. **The scan-shape fit (#410):** "The scan shape fit is for sh scans and possibly other alignment scans
   (slits), is that correct? We should only use it where it's applicable." It is: `peaks.fit_scan` is
   documented as "the shape of an alignment or half-cut scan", but the window fits every scan it plots. So
   only alignment scans are fitted: role `align` or `sh` (`series.ALIGN_ROLES`), and scans of other single
   motors outside a data series (slits). Data scans (reflectivity, GID, XFNTR, energy, burns) are not
   fitted, so their titles lose the Peak/Cen line. That gets an `OUTPUT_DECISIONS` row when it is made.
3. **The frozen copy of xrf-fitbench's tests (#417):** nightly only (main man's recommendation, taken). Done
   in e042882: marked `fitbench` in `tests/conftest.py`.
4. **The workbook's file layout (#413):** "Yes, change the layout" (sheets kept apart and written only when
   changed), against main man's recommendation to keep the file and only save on a worker. Conditions set
   by main man on #413: today's workbooks still open, a round-trip test, an `OUTPUT_DECISIONS` row and a
   `MANUAL_NOTES` line.
