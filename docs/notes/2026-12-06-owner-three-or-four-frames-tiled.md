# Three or four selected frames are shown as tiles, five or more as a movie

- **Date, who:** 2026-12-06, GUI manager (asked by the owner, #465, issuecomment-7461627293)
- **Answer:** the owner, on the 7:39 build: "Displaying 3 or 4 frames at once does not work. Only 1 or 2 does."
  What showed was the movie (one frame at a time), the default for 3 or more frames since Q7 (2026-11-23). Asked
  for the new default, the owner chose "Tiles up to 4, movie above". The rule now: 1 or 2 frames are tiles, 3 or
  4 frames are tiles (3 in a row, 4 as 2 x 2), 5 or more play as a movie (`display.MOVIE_MIN_FRAMES = 5`,
  was 3). "Tiles: 4" / "Tiles: 6" still tile any number; the Movie button still forces the movie.
- **The owner's other two answers from the same menu:** Plot options stay off the frames ("No, leave as now.
  Prototype views later as spike"), and the tile gaps are fine ("Tile gaps are okay").
- **How it is known:** found by asking the owner and by an offscreen reproduction on NX school (public); the
  change is checked by `tests/test_display.py::test_mode_for_the_selection_q7` and
  `tests/test_gui_pilatus_view.py::test_three_or_four_frames_are_tiles_five_are_a_movie`.
- **Numbers that changed** (rule 1, if any): none, display only (no `OUTPUT_DECISIONS` row). The one test
  assertion changed is the threshold, 3 to 5, by the owner's decision.
