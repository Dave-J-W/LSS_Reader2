# The timeline tab at thousands of scans: where the time went, and what was done (#477)

- **Date, who:** 2026-12-06, GUI manager (asked by the owner, 2026-12-05: "the timeline (it's unfinished but looks busy), is it slow when loaded with data and scans?")
- **Answer:** it was slow, in the view and in the window. Every live tick read the file and built the timeline in the window's thread (#476 made the core's part linear), then cleared the scene and drew all of it again; every overlay and every resize drew it all again too. Now the reading runs on a worker (a "Timeline" task in the status bar, with Cancel), each lane is a group of items kept by key (a tick makes only the new scans' items; an overlay redraws its lane; a resize moves the lanes), the markers are rows of dots, the sx line is drawn in pieces, and the view draws without antialiasing but for its curves. Dose runs on a worker too, with each burn's scale kept, so a tick analyses only new burns.
- **How it is known:** `pytest -m bench -n0 tests/test_bench_timeline.py` (NX school's 15 scans repeated, the real window, offscreen; `docs/timings.md`); the quick suite's guard `tests/test_gui_timeline_live.py` (a live tick at 300 scans makes only the new scans' items; its time limits are wide on purpose, CI runners are slower and shared); the drawing of every incremental path is compared with a fresh build's (`tests/test_gui_timeline_lanes.py`).
- **Before and after at 3,000 scans** (seconds). Before: the plan's measurements at HEAD before #477. After: MEASURED by the bench, offscreen, on the GUI manager's PC (shared with other sessions), NX school repeated, fonts on (304 families); one run, "one scan more" the median of 3 (range).

  | Step | Before | After |
  |---|---|---|
  | one scan more: the timeline's update, longest freeze | 2.74 | 0.066 (0.063-0.104) |
  | one scan more: the whole live tick, longest freeze | 2.72 | 0.084 (0.082-0.087) |
  | one scan more: the whole live tick, duration | 2.85 | 0.468 (0.461-0.478) |
  | a zoom step from Fit all, painted | 0.11 | 0.025 |
  | a paint at Fit all | 0.10 | 0.019 |
  | a mouse move | 0.001 | 0.001 |
  | the Environment lane on (Monc), duration; longest freeze | 0.73 | 0.211; 0.144 |
  | the window 80 px taller | 0.53 | 0.108 |
  | the tab shown, longest freeze | 4.10 | 0.328 |

  "Freeze" is the longest time the window handled no event; the reading itself runs on the worker, so the 100 ms aim for a live tick is met as the window's freeze (0.084 s), while the whole tick takes 0.468 s and the new scan appears about half a second after it.
  The freeze varies by about 0.04 s with where Python's full (gen-2) garbage collection falls: 0.057-0.080 s with it disabled and 0.104-0.142 s with it, in an earlier run. #492 is the follow-up (garbage collection in the live tick).
  Trade-off 3 on #477's comment: the Environment toggle (0.211 s, freeze 0.144 s) and the resize (0.108 s) stay above the 50 ms aim (a level of detail for the Environment lane would be a follow-up if the owner counts a toggle as an interaction). Default: shipped as is.
- **Found on the way** (measured, offscreen):
  - one path of many points is a trap: the sx line as one path of 4,200 points took 70 ms to paint at Fit all, in pieces of 50 points 8 ms; the 399 gaps merged into one hatched path 392 ms, as 399 rectangles 23 ms;
  - offscreen Qt on this PC has no fonts unless pointed at the system's font folder, so no label is drawn and the times are a little less; the bench table says which;
  - the lane labels' fixed heights held the window at the grown lanes' height (923 px when 700 were asked); they are now placed by hand;
  - the synthetic beamtime's `mca` files (#477's lead): the window opens them, selects every scan, shows every tab and takes a live update without an exception; their scans have no `#D`, `#L` or data lines, so the timeline says "No scan of this file has a time."
- **Choices taken** (better but more work): `column_track` results are not cached by (scan, points) as the issue's checklist said, because a scan's times depend on its series' first `#D`, so a new scan can change an old one's; the column is read on the worker instead (0.065-0.071 s). Cancel of a newly opened file's reading clears the tab, and Cancel drops the requests queued meanwhile; the workbook's results and notes are kept by its modification time and size. Keys hold what an entry is drawn from, not only (scan, points); a lane resize moves items instead of making them again; the zoom is kept on a live tick; the Environment list is not refilled by a tick; a request made while the timeline is busy is done after it; Cancel restores the Environment choice; the declutter is global and scroll-independent.
- **Follow-ups:**
  - #492: garbage collection in the live tick.
  - #493: `updateSeries` reruns `scan_info` and `all_series` at every tick (0.045-0.049 s of the tick; `Experiment.series_info()` already has them once per reading).
  - #494: `beam_height()` and `beam_width()` run at each dose (the width unless one is typed in the Burn tab), about 8 s together at 3,000 scans with Dose on (the plan's measurement; 7.8-8.3 s); they want a per-reading cache.
  - #495: Cancel of a Dose waits for the whole burn analysis (no step inside `dose_track`).
  - #496: the window's frame count copies `Experiment.frames`' file pattern; a cached-listing `frames()` in `lss_core` would remove the copy.
  - #497: the status-progress tests leak a "Demo work" Progress between tests (seen in the plan's dry run).
  - Parked, pixel-level: the flat-cap corner pixel, the outline's faint edge, the square dot hover area; a NaN-time set-zero reaching `clock()` in `_make_event` (as before #477).
- **Rule 1 record (test assertions changed):**
  - `tests/test_gui_timeline.py`, `test_the_nx_timeline_is_drawn_when_the_tab_is_shown`: the events' tooltips are now read from `items['events']` plus `mark_tips()` (the re-references' markers are rows of dots now), with the same three counts (1 "new sample?", 3 "re-referenced by", 4 "aborted"); a new test checks a help event on a dot shows its tooltip.
  - Task 6's tick bound `>= 10` became `>= 3`: the test's claim, that the window keeps running during the reading, still holds (14-15 ticks were measured), and the bound is robust on a slow runner.
  - Task 6's Cancel test expected `''` for the Environment preference after Cancel; it now expects it absent as before (Cancel puts the preference back as it was; the behaviour was changed on purpose).
- **Numbers that changed** (rule 1): none. The timeline is display only; nothing saved or exported changes, so no `OUTPUT_DECISIONS` row, and no `COMPARISONS` row: that rule (11) asks for one for a new or changed method that computes a number, and no such method changed here.
