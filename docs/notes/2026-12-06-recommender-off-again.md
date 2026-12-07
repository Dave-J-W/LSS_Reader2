# The recommender is off by default again, until it is tuned at 10 keV

- **Date, who:** 2026-12-06, main man (the owner, after #484's comparison)
- **Answer:** the owner: "Looks like recommender just needs tuning on the 10 keV water blanks private data. File that
  away as an issue and use plain fit as default so we can get on with it." The preference `mca_fit_recommended`
  ("Choose the fit method from the conditions") is off by default again. It was on for a few hours
  (`2026-12-06-recommender-on-by-default.md`, 1d6455ae). Fit lines runs the reader's fit as set, and ticking
  the preference gives the recommender. Its table stays frozen (#486). The tuning at 10 keV is #488, parked.
- **How it is known:** #484's comparison (xrf-fitbench#42, `docs/studies/finish_line/`). On the private 10 keV
  water blanks, a series reads 0.0205 of the truth by the reader's fit against 0.0266 by the recommender (median
  absolute bias, summary only). Every other set favoured the recommender. Tests:
  `tests/test_fluorescence_recommended.py::test_the_preference_is_off_by_default`,
  `tests/test_gui_mca_fit_recommended.py`, `tests/test_gui_preferences.py`.
- **Numbers that changed** (rule 1): a new user's Fit lines numbers return to those of before 1d6455ae; the row
  in `docs/OUTPUT_DECISIONS.md` above the on-by-default one.
