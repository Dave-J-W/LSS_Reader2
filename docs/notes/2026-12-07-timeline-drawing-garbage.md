# A live tick's timeline drawing no longer sets off garbage collections at 3,000 scans

- **Date, who:** 2026-12-07, GUI manager (#492, the half left after main man's `gc.freeze()` at start-up)
- **Answer:** at 3,000 scans a live tick made about 120 young garbage collections: about 57 in the timeline's
  drawing (`TimelineView._sync` and its lanes) and about 63 on the worker (`lss_core.timeline.build`). So many
  collections pushed the tick's short-lived objects into the old generation, which set off a full collection
  (about 0.035 s, collecting nothing) nearly every tick. A full pass on the worker freezes the window too: it
  holds the interpreter's lock.
  - The drawing now takes its (key, make) pairs one at a time from generators. A kept entry is only stamped,
    and keeps the key object it was made under. The sx line's corners come one piece at a time. An unchanged
    scan leaves nothing behind, and no list of every scan's pairs is alive while the drawing runs. Redrawing an
    unchanged 3,000-scan timeline sets off no young collection, where the old code set off 42.
  - Left: the worker's build makes the whole timeline again on every tick (3,000 spans, 7,200 events, the
    series, the dated comments read from the whole file). With collection off in both the drawing and the
    build, full passes fell to 2 in 12 ticks. Its own issue.
- **How it is known:** run, offscreen, the GUI manager's PC (no font families offscreen, so no labels drawn),
  NX school repeated to 3,000 scans (`tests/timelinebench.py`, 'live' and 'tick', 7 reps each, 3 runs per
  version, the same window and run for both):

  | | before | after |
  |---|---|---|
  | full collections in the 14 ticks | 18 | 10 |
  | the live update's freeze, median | 0.114-0.117 s | 0.071-0.080 s |
  | a whole live tick's freeze, median (longest) | 0.082-0.089 (0.091-0.099) s | 0.074-0.076 (0.077-0.083) s |

  The share of each part was found by turning collection off in one part at a time, 12 ticks each: 13 full
  passes as it was, 7 with the drawing quiet, 7 with the build quiet, 2 with both.
  Tests: `tests/test_gui_timeline_lanes.py::test_an_unchanged_long_run_drawn_again_sets_off_no_garbage_collection`
  and `::test_a_lane_takes_its_pairs_one_at_a_time_and_keeps_an_entrys_first_key`.
- **Numbers that changed:** none (what is drawn is the same; the lane tests compare a live drawing with a fresh
  one).
