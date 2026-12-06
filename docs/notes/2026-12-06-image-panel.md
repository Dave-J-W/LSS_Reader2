# The Pilatus frames on a pyqtgraph panel: colours equal matplotlib's, a step is faster, tiles needed a fix

- **Date, who:** 2026-12-06, GUI manager session (found while doing #465, plan 1)
- **Answer:** the frames' panel (`views/image.py`) colours every pixel as matplotlib did, and redraws a movie step
  faster. Three results:
  1. **Colour parity.** For viridis, jet, gray and magma, each on a log and a linear scale (8 cases), the panel's
     colours of a 90 x 40 synthetic frame equal `cm(norm(x), bytes=True)` pixel for pixel (the test demands
     equality, no tolerance). The frame holds 0, -3, NaN, +inf and -inf, which all take the lowest colour, as before.
     Result per case: 0 pixels apart in all 8. The prototype's first measurement: 0 of 95,000 pixels apart.
  2. **Step times** (offscreen, synthetic frames, 60 steps each):

     | what | median | slowest | before |
     |---|---|---|---|
     | window's movie step (`pilMovieShowFrame` + repaint), one tile, ROI close-up on | 72 ms | 124 ms | 221 ms median, 370 ms slowest, at the commit before, same script |
     | same, ROI close-up hidden | 26 ms | not kept | not measured |
     | panel alone (`set_frame` + viewport repaint), 3015 x 688 panel | 6.7 ms | 10.6 ms | 97 ms, the reader's blitted matplotlib step (#415) |

     The window's step uses 487 x 195 frames; the 72 ms includes a forced second paint (59 ms with events only).
     Most of it is the matplotlib ROI close-up, which plan 2 moves. The 6.7 ms and the 97 ms are not the window's
     step: they time the panel (and the old canvas) alone.
  3. **Tile sizes.** With 4 tiles on a 1600 x 700 panel the views were 356, 356, 180 and 180 px tall. The hidden tick
     labels and axis names of the inner tiles changed the tiles' preferred sizes, so the rows shared the height
     unequally. The panel now gives every tile the same room whatever its axes show: 247 px each. The gaps between
     tiles are a little wider than before, since room is kept for the hidden labels.
- **How it is known:** colours: test `tests/test_views_image.py::test_the_colours_are_matplotlibs` (8 cases) and the
  prototype run. Step times: runs on 2026-12-05, offscreen, synthetic 487 x 195 frames (487 wide, 195 tall, the
  Pilatus 100K's shape), not re-run for this note; the panel-alone run was the prototype (3015 x 688 panel), the window run was Task 6 of the
  plan. Tile sizes: test `tests/test_views_image.py::test_every_tile_gets_the_same_room_whatever_its_axes_show`
  (4 and 6 tiles; its docstring records the 356/356/180/180 px before the fix); the 247 px is from the fix's run.
- **Numbers that changed** (rule 1, if any): none. Output files and reduced numbers are untouched; only the screen
  drawing changed.
