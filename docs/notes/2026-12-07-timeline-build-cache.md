# A live tick's timeline build makes again only what changed

- **Date, who:** 2026-12-07, GUI manager (#502, the worker's half of #492)
- **Answer:** `lss_core.timeline.build` takes a `cache` that the window keeps for each file
  (`MainWindow.timelineBuildCache`).
  - **What a build reuses:** each scan's span, sx position, step and height scan, while the scan's header and
    columns are the objects they were made from. The highest-numbered scan is never reused, nor a scan whose
    series' clock starts from it.
  - **Gaps:** reused while the spans on either side are.
  - **Dated comments:** read on from the last whole line read last time. That needs a digest of the bytes read
    then to match; a file changed above its end is read again in full. Their events are reused.
  - **Sorting:** events sort without a key tuple each.
  - **Series:** `Experiment.series_info(cache=)` passes `scan_info`'s cache (#493) through.
  - A build with the cache gives the same timeline as a build without it.
- **How it is known:** run, offscreen, the GUI manager's PC, NX school repeated to 3,000 scans.
  - **Probe (12 ticks):** young and full garbage collections per tick, by function.
    - The build's own young collections fell from 337 to 24.
    - Its time fell from 0.25 to 0.05 s a tick: `comments` 0.10 s, `point_times` 0.06 s and `scan_info`
      0.02 s are gone.
    - Full collections fell from 6 to 2. They were 13 before #492's drawing half.
  - **Timeline bench, 'live' and 'tick' (7 reps):** full collections in the run fell from 10 to 6, in every
    run.
    - The live update's freeze, median: 0.076-0.084 s before, 0.059-0.069 s after, in the quieter runs.
    - A whole tick's freeze, median: about the same, 0.072-0.082 s.
    - The longest tick is the one a remaining full pass lands in, so it doesn't fall reliably.
    - The PC was loaded during part of it: some runs of both versions came out about twice as slow and are left
      out.
  - **What is left:** `Experiment.refreshed` (its `_take` makes every `Scan` again), `all_series` and
    `reduced_items`.
  - **Tests:** `tests/test_timeline_build_cache.py`. A cached build equals a plain one in every case it tries:
    a growing live run, a line still being written, a file changed above its end, shrunk or replaced, options
    changed, CRLF and lone-CR files, and byte cuts inside a CR/LF pair or a character. Unchanged scans keep their
    objects, and a scan whose kind or abort changed is made again.
  - **Review:** an independent review found no case where the cached build differs from a plain one, in about
    280 builds compared.
- **Numbers that changed:** none.
