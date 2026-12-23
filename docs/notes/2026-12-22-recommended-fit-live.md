# The recommended fit drawn live: each method tried, then the chosen one

- **Date, who:** 2026-12-22, gui man (#743 (d), the owner's m743d of 2026-12-20; the recommender's hooks from #875).
- **Answer:** with "Choose the fit method from the conditions" on, Fit lines draws each method the recommender tries
  as it fills in. The Fit check's header says "Trying <method>; the method is chosen at the end.", and the result
  pane's title and panel (c) say the same after the count. When the run lands, the chosen method's result is drawn
  once.
- **Why every method tried:** m743d (d1) said "you see the reader's own fit fill in". The recommender runs the
  reader's fit as set only where no table method gives a number, so on most runs that fit is never made. Drawing it
  alone would leave those runs blank until the end, which is m743d's d2, the option the owner turned down. Main man
  agreed to this reading on 2026-12-22; the owner may overrule it after seeing it.
- **No blank frames:** a new method's announcement does not clear the display. The last method's drawing and its
  words stay until the new method sends its first fit (`views.mcalive.LiveState.take`). So methods that follow each
  other fast, such as one that gives no number at once, are passed over unseen.
- **Screenshot:** the Fit check mid-run, 5 of 9 spectra fitted, on the tests' synthetic XFNTR spectra
  (`synth.make_xfntr_dataset`, public). It was shown to the owner on 2026-12-22 (PR #878, the pull request that built
  this) and is not kept in the repository: the Tools menu cannot remake it, and a GUI look gets a note, not a Tools
  item (the owner, 2026-12-09). To see it again, run the GUI test
  `tests/test_gui_mca_fit_recommended.py::test_the_recommended_fit_is_drawn_live_then_redrawn_once_with_the_chosen_method`,
  which drives the same run, with `w.grab().save(...)` added in its watch at the fifth point.
