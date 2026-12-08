# Did fitbench ever test EXAFS on real data? No: every EXAFS score it has is synthetic

- **Date, who:** 2026-12-08, perf session (asked by the owner)
- **Answer:** No. Every EXAFS number xrf-fitbench has made comes from synthetic energy scans:
  - **its EXAFS type** (`engines/xrf_exafs.py`, phase 5, 2026-11-30): a made-up two-shell χ(k) across the Cu or Zn
    K edge, 80 points up to 600 eV above it, at three count levels. It is scored by the bias of the edge step and
    by the error and noise of χ(k). Its docstring says "The synthetic bench only: there are no real scans across an
    edge."
  - **the design study** of the usable k range and the Compton crossing
    (`docs/studies/fitbench/design/exafs_range.md`, "Synthetic only");
  - **the series-priors study** (`docs/studies/fitbench/series_priors/summary.md`: synthetic lines only);
  - **fitbench's own coverage table** (`docs/studies/fitbench/catalog.md`, "Coverage"): the EXAFS column is filled
    only on the row "Synthetic end to end". Every real data source is "none" there, and its gap list counts those
    cells as "not run".

  So the rule table's EXAFS row (`lss_core/fitcore/data/fit_rules.json`, `types/exafs`, three conditions) was
  learned on synthetic scans only.
- **What has met real energy scans is the reader's EXAFS output, and it fits nothing.** `lss_core.exafs` (#150,
  `2026-12-01-exafs-output.md`) was run on four private runs of one group. That run checked the header layout and
  the absorber factor at each point. Its line counts are a window sum (`fluo.window_sum`), so neither fitbench's
  methods nor its rule table enter them, and the recommender is off by default (#485).
- **The data exist.** The detector inventory counted 180 seven-element `escan` scans with spectra
  (`docs/studies/detector_inventory/summary.md`, §3).
- **Then the owner tested real EXAFS scans** (the same day): "the data did not seem to support a fixed line
  center position", and "the background terms should vary smoothly in an exafs scan, not change slope and shape
  wildly". Both come from `peaks.fit_series`:
  - it holds the centre and width it fits on the scan's sum at every point;
  - it fits each point's background independently of its neighbours.

  "We just need good fits": #531 (gidder) fixes the fits, with private tests only. #533 does the same for XFNTR
  curves, whose fitbench results are synthetic too.
- **The owner's decisions, the same evening:**
  - "I'm not releasing until this embarrassment is resolved": 2.1.5 waits for #531 only, and #533 follows the
    release.
  - Rule 16 (AGENTS.md): no fit ships without a test on real data of its experiment type.
  - A self-hosted runner on the owner's PC (#540), so that any session can start the tests on the private data
    (#541) and fitbench's runs on them (#542). "Fitbench is some hot garbage if agents operating in it can't
    schedule a test on real data": its runner had waited for the owner's go, and its design skipped private runs.
- **How it is known:** reading only (xrf-fitbench at f71777f, this repository at 83fdf93); the owner's own test.
- **Numbers that changed:** none.
