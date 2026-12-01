# The timeline items that need a threshold are set aside; joining several SPEC files is not to be worked on

- **Date, who:** 2026-12-01, GUI manager. The owner was answering the list of timeline improvements suggested
  after #306:
  > Do everything you suggest, forgoing automatic flags and good/bad color for height scans. In other words
  > put aside things that require a threshold and note.

  Later the same day:
  > Don't work on multiple-spec-file-timeline stuff
- **Answer:**
  - **Built in #322:**
    - dates on the time axis;
    - lanes that fill the tab, so the thumbnails grow;
    - a legend of the scan colours;
    - a drag along the axis that selects the scans in that time range;
    - a readout of the time and the scan under the cursor.
  - **Set aside in #323, which is parked.** Each item needs a threshold:
    - F108's automatic flags, such as "sh scan narrower than 65 µm" and "40 min since the last sh scan";
    - the sh-scan good/bad colour (Q-TL-6: by width, FWHM ≥ 65 µm, the thresholds a visual preference);
    - sample changes found from evidence, such as an O₂ rise or jumps in the barrier or tensiometer.

    The thumbnails keep showing FWHM and p as numbers, with no verdict colour. F106's proposal from the
    commands (`setup_sh_scan`, sh moves, `set sh 0`) uses no threshold, so it stays.
  - **Not to be worked on:** joining several SPEC files of a beamtime on one axis. The owner answered Q-TL-3
    yes on 2026-11-24. The first code for it was removed before any commit, so nothing of it is on a branch.
- **How it is known:** the owner's words above. The #322 items are checked by `tests/test_gui_timeline.py`.
- **Numbers that changed:** none.
