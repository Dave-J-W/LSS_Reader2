# The window froze during Fit lines because the Fit check's play outran its drawing

- **Date, who:** 2026-12-17, GUI manager. Found while doing #743, the issue on drawing Fit lines' results as they
  come and on finding what freezes the window. It is part of #736, the owner's review of the MCA fitting GUI.
- **Answer:**
  - After Fit lines, the Fit check plays every fit in panel (b), one step each 250 ms.
  - Each step redrew the whole five-panel canvas, which took about 0.35 s here: longer than a step. The repeating
    timer fired again as soon as each drawing ended, and the window's thread drew back to back.
  - Most of a drawing is tick labels, which the constrained layout measures and then draws again. The data take
    about 4 %.
  - Now each step is drawn before the next is armed, and the next comes at least 100 ms later
    (`MCA_CHECK_GAP_MS`). A step redraws only (b) and its pulls over the last full picture
    (`MplCanvas.draw_part`), in about 90 ms.
- **How it is known:** a run, not committed, on a synthetic seven-element scan of 40 points
  (`tests/synthetic/mca_elements.py`). The window was offscreen and in portrait, worker processes and the automatic
  save were on, and a 10 ms heartbeat timer and per-draw timings were recorded.

  | case | play, s per step | window busy during the play | free time between steps |
  |---|---|---|---|
  | per-element fits off, before | 0.35 | ~100 % for 13 s after the fit | ~8 ms |
  | per-element fits off, after | 0.26 | 50 % | ~134 ms |
  | per-element fits on, before | 0.42 | 93 % | ~24 ms |
  | per-element fits on, after | 0.28 | 54 % | ~128 ms |

  The tests are `test_play_leaves_the_window_time_between_steps_however_slow_a_drawing` and
  `test_a_play_step_redraws_only_the_single_fit_panel_and_draws_it_as_a_full_drawing_would`, in
  `tests/test_gui_mca_fit_check.py`. The first fails on the old code: 10 ms free between steps.
- **Left as they were** (each under a second at 40 points; #743 says more):
  - building and drawing the Fit check after the sum fit, 0.7 s;
  - the automatic save, 0.6–0.8 s on a fresh workbook (#413, the issue on the workbook's save cost).
- **Numbers that changed:** none in any output; only the play's pace on a slow screen.
