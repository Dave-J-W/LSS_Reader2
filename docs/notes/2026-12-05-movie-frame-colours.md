# A movie frame drawn from colours made once gives the same pixels, and its image draws in two thirds of the time

- **Date, who:** 2026-12-05, GUI manager (owner's request "Precompute the movie scale steps", after #415)
- **Answer:** each frame of the movie is colour-mapped once, at its own size, to uint8 RGBA
  (`mplwidget.frame_colours`: the image's norm, then its colour map, as `AxesImage.to_rgba` does). The frame is
  then drawn from those colours (`mplwidget.FrameImage`), and the pixels are those matplotlib draws from the
  values.
  - **Why the same:** with 'nearest' each screen pixel takes one frame pixel. Normalising and colour-mapping
    before or after that pick gives the same colour. matplotlib 3.11 resamples float values without rescaling
    them, so no rounding differs either.
  - **Why faster:** from values, matplotlib resamples at every draw the values and their mask (two resamples)
    and normalises and colour-maps at the screen's size. From uint8 colours it resamples once.
  - **Measured** on NX school scan 7 (27 frames, a 3015 × 688 canvas, offscreen, alternating in one process):

    | | from values | from colours |
    |---|---|---|
    | the frame's image | 0.057 s | 0.037 s |
    | a blitted step, log scale | 0.118 s | 0.097 s |
    | a blitted step, linear scale | 0.115 s | 0.097 s |

    Colour-mapping one frame takes 2 ms (log) or 0.5 ms (linear); the 27 frames' colours take 10 MB.
- **Before:** `interpolation_stage='rgba'` (`2026-12-05-movie-blitting.md`) colour-maps at every draw, to float
  RGBA. It was 30 % faster on a log scale and 60 % slower on a linear one, so it was left. Colours made once as
  uint8 are faster on both.
- **When they are made:** in idle time between steps, from the frame on show onwards, 20 ms at a time
  (`MainWindow.pilPrecolour`). A frame not yet coloured is coloured at its step. They are kept up to 256 MB
  (`PIL_COLOUR_BUDGET`: about 670 frames of a 100K, 64 of a 1M); beyond that a frame is coloured at its step and
  not kept. They are dropped when the frames' values, the norm (kind or limits) or the colour map change.
- **A trap:** the frame image is made by `imshow` and then given the class `FrameImage`. The norm's callbacks
  were connected when imshow made it, to AxesImage's own `changed`, so an override of `changed` is never
  called: a live slider's `set_clim` left the old colours on screen. The image therefore compares, at each
  draw, the norm (the same object, kind and limits) and the colour map with those its colours were made with.
- **How it is known:** tests in `tests/test_gui_movie.py`:
  - `::test_a_movie_frame_is_drawn_from_colours_worked_out_beforehand`: pixels from colours equal pixels from
    values on a log and a linear scale, and white colours give a different picture, so the draw does use them;
  - `::test_a_new_colour_scale_recolours_the_frames`;
  - `::test_frame_colours_kept_within_their_budget`.

  The timings come from a probe on NX school scan 7.
- **Not acted on:**
  - **Most of the remaining 0.037 s** is matplotlib's resampling of the colours to the screen. It converts
    them to float32 and back to uint8 at the screen's size. A 'nearest' resample in numpy could be faster, but
    it would have to match Agg's pixel mapping exactly.
  - **Tiles and sums** are still drawn from their values.
- **Numbers that changed:** none (display only).
