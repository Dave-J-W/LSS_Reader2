# The program freezes start-up's objects out of garbage collection, as the suite already did

- **Date, who:** 2026-12-07, main man (found while doing #492)
- **Answer:** `LSS_Reader.create_app` now ends with `gc.collect(); gc.freeze()`, as the suite's `qapp` fixture
  (`tests/conftest.py`) has done for a long time. Start-up's objects (about 180,000: the modules, Qt's wrappers,
  the window) then skip every later full collection. Collection stays on.
  - Until now the program walked them in every full pass, and the suite didn't. That is the "about 0.013 s more
    in the program than in the bench" of #492.
  - A full pass that lands in a live tick is cheaper and steadier. The pass itself still happens; only what it
    walks is less.
  - Objects frozen at start-up are never collected. That matters only for a start-up object that later becomes
    cyclic garbage: a few at most, not a growing amount.
- **Rejected: collecting only between events** (automatic collection off, a 100 ms timer collecting by the same
  thresholds).
  - It saved only about 5-10 ms of a tick's freeze.
  - The timer fires only when the event loop is free, so it collected far less often than the automatic
    collector. Long work in the window's thread would let cyclic garbage build up. Not worth that risk.
- **How it is known:** run, offscreen, this PC (no font families offscreen, so no labels drawn), NX school
  repeated to 3,000 scans (`tests/timelinebench.py`, 'live' and 'tick', 5 each, two runs per variant), in the
  suite's window. Numbers are (s) of the longest freeze in a whole live tick, and of each full collection
  (generation 2) meanwhile:

  | | longest freeze, whole tick | full collection, mean (longest) |
  |---|---|---|
  | the suite's freeze only (import-time objects) | 0.073-0.115 | 0.029 and 0.069 (0.036 and 0.116) |
  | also the window's objects frozen (4 runs) | 0.069-0.085 | 0.024-0.025 (0.028-0.030) |
  | and collection only between events | 0.068-0.075 | none in the tick |

  Test: `tests/test_reader_log.py::test_start_up_freezes_its_objects_out_of_later_collections`.
- **Numbers that changed:** none (no output depends on when collection runs).
