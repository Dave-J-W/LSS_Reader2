# Drawing Fit lines' points as they come: what each live draw costs

- **Date, who:** 2026-12-20, gui man (#743, the issue on drawing Fit lines' results as they come and not freezing;
  the owner's answers of 2026-12-20 asked every display to fill in point by point).
- **How it was measured:** `views/heartbeat.py` (off unless `LSS_GUI_HEARTBEAT` is set; a stall is a gap of over
  200 ms between its 20 ms ticks). The run was a synthetic seven-element file of 20 points (tests'
  `_elements_spec(npts=20)`), Fit lines once per display kept on show, worker processes on, the automatic save off,
  the window offscreen at 1400 x 1000, on the owner's PC. The script is not committed (a script outside the
  repository). Aggregates only: counts, totals and maxima, no timeline.
- **Per operation:** one row per heartbeat section of the live drawing, per display on show. "draw: MCA ..." rows count
  every full draw of that display in the run, the live ones and the landing's together; the heartbeat does not
  tell them apart.

  | Display on show | Operation (section) | Count | Total (s) | Longest (s) |
  |---|---|---|---|---|
  | Result pane | Fit lines: live start (Fit check redrawn) | 1 | 0.002 | 0.002 |
  | Result pane | Fit lines: live fits (each as it comes) | 1 | 0.005 | 0.005 |
  | Result pane | Fit lines: live, result pane | 2 | 0.011 | 0.006 |
  | Result pane | draw: MCA result pane | 7 | 1.310 | 0.804 |
  | Result pane | Fit check: refresh | 4 | 0.006 | 0.006 |
  | Fit check | Fit lines: live start (Fit check redrawn) | 1 | 0.002 | 0.002 |
  | Fit check | Fit check: a spectrum picked | 1 | 0.024 | 0.024 |
  | Fit check | Fit check: refresh | 11 | 0.304 | 0.226 |
  | Fit check | draw: MCA Fit check | 5 | 3.730 | 2.166 |
  | Fit check | draw: MCA result pane | 5 | 0.036 | 0.014 |
  | Elements | Fit lines: live start (Fit check redrawn) | 1 | 0.002 | 0.002 |
  | Elements | Fit lines: live fits (each as it comes) | 1 | 0.034 | 0.034 |
  | Elements | Fit check: a spectrum picked | 1 | 0.034 | 0.034 |
  | Elements | Fit check: refresh | 11 | 0.494 | 0.303 |
  | Elements | draw: MCA Elements | 5 | 4.990 | 2.380 |
  | Elements | draw: MCA result pane | 5 | 0.036 | 0.014 |
  | Element checks | Fit lines: live start (Fit check redrawn) | 1 | 0.002 | 0.002 |
  | Element checks | Fit lines: live fits (each as it comes) | 1 | 0.022 | 0.022 |
  | Element checks | Fit lines: live, Element checks drawn whole | 1 | 0.022 | 0.022 |
  | Element checks | Fit check: refresh | 11 | 0.072 | 0.022 |
  | Element checks | draw: MCA Element checks | 4 | 2.384 | 0.840 |
  | Element checks | draw: MCA result pane | 5 | 0.035 | 0.014 |

- **Stalls:**

  | Display on show | Stalls (count) | Longest (s) | Total (s) | Unlabelled (s) |
  |---|---|---|---|---|
  | Result pane | 3 | 0.835 | 1.633 | 0.122 |
  | Fit check | 6 | 2.202 | 4.362 | 0.363 |
  | Elements | 7 | 2.406 | 5.990 | 0.641 |
  | Element checks | 4 | 0.885 | 2.551 | 0.311 |

  In each display the longest stall is its own full draw ("draw: MCA Fit check" 2.17 s, "draw: MCA Elements"
  2.38 s, "draw: MCA Element checks" 0.84 s, "draw: MCA result pane" 0.80 s); the Fit check's and the Elements'
  runs also hold the 0.2 to 0.3 s refreshes of panel (b).
- **The cost of a point through the process pipe:** with worker processes on, each point's `LivePoint` is pickled in
  the job and sent to the window. One `LivePoint` of the seven-element run is 3.4 kB pickled (3403 bytes) where it
  carries the elements' fits (the first job under 'per-element', the second under 'two-models'): the sum's
  FitResult and one per element, 8 in all. A point of the sum alone ('two-models', first job) is 1.0 kB (1004
  bytes). A 20-point run therefore sends about 68 kB, which is small beside the pipe's other traffic; the pipe is not
  where the time goes.
- **What it means:**
  - The point's own live draw is cheap: the live handlers (rows "Fit lines: live ...") cost 2 to 34 ms each, never a
    stall. The result pane, as the display on show, drew its landing and live draws in 1.3 s in all, longest 0.80 s.
  - The throttle works in the sense that the Elements page was drawn whole 5 times and Element checks 4 times in
    the run, not 20 times. Over how long it ran was not recorded, so "at most once a second" is held by
    `tests/test_gui_mca_live_display.py`, not by this measurement.
  - Not every live draw is below a stall: a full draw of the Fit check (up to 2.2 s) or of the Elements page (up to
    2.4 s) is a stall of its own in this offscreen run, and each such draw costs the window that long however seldom
    it comes. This is the cost of drawing those pages whole, as it was before #743. Since the final review's fix
    round the live display repeats it on the Elements page and Element checks only for a batch with an element
    point, at most once a second, and never sooner after a draw's end than the draw took
    (`views.mcalive.full_wait`, counted from the canvas's `_lss_drawn_at` for as long as that render took, its
    `_lss_draw_took`, so that a render long after the live draw was asked holds nothing back for the time between):
    after a 2.4 s draw the window has 2.4 s to itself before the next, so it is free at least half the time. The
    sum's landing redraws the page whole too, and the first element batch after it waits as long as that took. The
    numbers above were measured before that fix. The cost of a single whole draw is to be raised with the owner, not
    changed here.
- **Compared with main before #743:** the same script, run on main as it was before this work and on this branch,
  with the Elements page and then the Fit check on show (the whole run's time from the press to the last draw):

  | Display on show | Build | Whole run (s) | Full draws | Longest draw (s) | Stalls: count, total (s) |
  |---|---|---|---|---|---|
  | Elements | main | 6.28 | 5 | 2.48 | 7, 6.08 |
  | Elements | this branch | 6.17 | 5 | 2.46 | 7, 6.07 |
  | Fit check | main | 4.83 | 5 | 2.23 | 6, 4.42 |
  | Fit check | this branch | 5.07 | 6 | 2.25 | 7, 4.65 |

  The long full draws are there on main too, at the same count and length: the live display adds one Fit check
  draw (0.2 s) and no long one. This synthetic run is short (its 20 points came in one batch, "live fits" counted
  once), so it shows that the landing costs no more, not how a long real run feels while its points come.
- **Measured, and only read:** the numbers above were measured; that the landing replaces the live drawing as today
  was read from the code, and is held by `tests/test_gui_mca_live_display.py`. The 3.4 kB and 1.0 kB were measured
  on the first three points of the same synthetic file (`tests/test_fit_lines_live_points.py`'s plan); the 68 kB is
  that times 20, an estimate.
