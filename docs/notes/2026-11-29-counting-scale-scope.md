# The error default's × 1.12 is for reflectivity only; MCA channels and GID bins stay unscaled (#264)

- **Date, who:** 2026-11-29, main man (asked in #264, which fitbench phase 2b found by reading the code).
- **Answer:** as coded, and now said so:
  - The default error model (`errors.DEFAULT`: budget, counting part × 1.12) scales the counting part of a
    **reflectivity** point's error only.
  - An MCA channel (`fluorescence.normalise_spectrum`) keeps √N/M·tc; the default adds only the monitor term.
  - A GID bin keeps √ΣN/ΣW, as the GID error tab already said
    (`docs/notes/2026-11-29-error-contributions-gid-tab.md`).

  The reason: s = 1.12 is the within-scan scatter measured on reflectivity ROI counts (C63, 384 series) and
  confirmed on real split tests (DATA_NEEDS 17a, #204). Nothing has measured it on MCA channels or GID bins,
  and the owner's "Yes, make it the default" answered the reflectivity check. Applying it elsewhere would be an
  unmeasured change of error bars.
- **How it is known:** reading `lss_core/errors.py` (whose docstring always said "a reflectivity point's
  error") and `normalise_spectrum`. The test is `tests/test_counting_scale_scope.py`.
- **To scale MCA channels too:** first measure their within-scan excess, for example the scatter of repeated
  blank spectra against √N (the committed public blanks hold one spectrum per condition). That is a data task;
  no issue is opened until someone asks.
- **Numbers that changed:** none. `normalise_spectrum`'s docstring was stale ("None or 'legacy': as the window
  always did"; None has meant the budget default since 2026-11-28) and is corrected. The defaults table in
  `OUTPUT_DECISIONS` says the scope.
