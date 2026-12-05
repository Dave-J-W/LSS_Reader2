# Blitting the frame movie gives a full draw's pixels, under three conditions

- **Date, who:** 2026-12-05, GUI manager (found while doing #415)
- **Answer:** a movie step can redraw only the frame's artists over the picture kept at the last full draw
  (`MplCanvas.blit_artists` / `blit_update`, matplotlib's blitting guide) and still give the very pixels of a full
  draw, if:
  - **the spines are blitted too.** They sit over the image's edge (zorder 2.5 over 0); with the image alone
    blitted, 17 000 pixels of a 3015 × 688 canvas differed;
  - **nothing static is drawn over the frame:** ticks pointing out and no grid (plot options can set both), and
    every other visible artist of those axes blitted. Otherwise the step is drawn whole;
  - **nothing static changed since:** an animated artist's change does not mark the figure stale, so a stale
    figure means a static change (a zoom, a label) and the step is drawn whole. Three setters marked it stale
    with no change: `ax.get_position()` applies the aspect, `set_title` moves the empty left and right titles,
    and `im.set_extent` sets the limits while autoscale is on (it was turned off by the explicit `set_xlim` that
    a guard now skips). Each is avoided or blitted.
- **Also measured:** constrained layout moves the tick and colour-bar labels by a fraction of a pixel at its second
  draw after a change (3800 pixels differ between the first and the second full draw; from the second on they are
  identical). A blitted picture keeps the first draw's layout, so a test compares after two draws.
- **Not acted on:** drawing the frame image is most of a blitted step (0.05–0.13 s at this size). Colour-mapping
  before resampling (`interpolation_stage='rgba'`) gives the same pixels with 'nearest'; it was 30 % faster on a
  log scale and 60 % slower on a linear one.
- **How it is known:** tests `tests/test_gui_movie.py::test_a_step_redraws_only_the_frame_with_a_full_draws_pixels`,
  `::test_a_step_after_anything_else_changed_is_drawn_whole`, `::test_a_saved_figure_of_the_movie_is_unchanged`;
  probes on NX school scan 7 (offscreen, the PC loaded by other sessions: a step 0.21 s blitted against 0.33 s
  whole, interleaved in one process).
- **Numbers that changed:** none (display only).
