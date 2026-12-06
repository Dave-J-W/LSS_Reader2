# Fit lines chooses its method from the conditions by default

- **Date, who:** 2026-12-06, main man (the owner's decision on #485, "Turn the recommender on by default in reader")
- **Answer:** the preference `mca_fit_recommended` ("Choose the fit method from the conditions", Preferences,
  Reduction options) is on by default. Fit lines looks up fitbench's rule table for the experiment type (one
  spectrum, a series in time, an XFNTR curve), runs its method or a fallback, and only then the reader's fit as set.
  Unticking it gives the reader's fit as before, number for number. The table is frozen at the copy the reader
  ships (`lss_core/fitcore/data/fit_rules.json`, synced at xrf-fitbench `a9aebc3`); it changes only at a release
  sync or for a defect a user sees (#486).
- **How it is known:** tests `tests/test_fluorescence_recommended.py::test_the_preference_is_on_by_default`,
  `tests/test_gui_mca_fit_recommended.py` (off and on both run), `tests/test_gui_preferences.py`; the scores are
  fitbench's held-out half (reading only, xrf-fitbench `docs/studies/fitbench/recommender.md` at `6a72900`).
- **Numbers that changed** (rule 1): a new user's Fit lines numbers. On the held-out half it is better than the
  reader's fit for one spectrum and for each spectrum of a series, and equal on XFNTR curves; the row in
  `docs/OUTPUT_DECISIONS.md` has the figures. The page's worse burn rate (0.322 against 0.0195) is the bench's, not
  the recommender's: one synthetic series has no Si escape, which the reader strips whichever method runs, and the
  bench's mirror of the reader's fit doesn't (gidder, 2026-12-06). #484's like-for-like table replaces these numbers.
