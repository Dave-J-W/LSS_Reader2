# The experiment layout: Fluorescence functional, Fit lines' orchestration in lss_core

- **Date, who:** 2026-12-10, GUI manager (#399; the owner, 2026-12-10: every experiment of the layout functional,
  Fluorescence after Alignment; no verdict or default not given)
- **Answer:** part 2 of the plan is built.
  - **Fit lines' orchestration moved** out of `MainWindow.mcaFitLines`, the elements after the sum and the Fit
    check into `lss_core/fitlines.py` (no Qt): the decisions before the fit (`plan`), the fit in a process
    (`run`), the rows, recipe settings, command and messages (`outcome`), the per-element rows and item, the Fit
    check's numbers. The window calls it; golden files written by the window before the move pin its numbers and
    words (`tests/test_fitlines_window.py`: fitted numbers to rtol 1e-6, arithmetic to 1e-8, strings exact).
  - **The pages** (`expgui/fluo.py`): Raw data, Reduce & fit (XFNTR with Fit lines, Stop, Fit check, Elements,
    Element checks; EXAFS), Dynamics (a fluorescence burn test), Compare. Nothing is fitted in `expgui/`.
  - **New core pieces:** `Experiment.exafs` (default box: the edge's line ± 0.275 keV) saved as the workbook kind
    'exafs' (`exafs.scan_start_kev`, the start-energy parse made public); `Experiment.burn_fluorescence`
    (`burn.from_line`); 'burn-fluo' routing (`series.burn_kind`); `compare.normalise_at`; `procjob.start(progress=)`;
    base's `PROGRESS` and `stop`. The window's per-element series (`fitlines.elements_series`) and its script's
    keywords (`fitlines.fluorescence_keywords`) moved too, pinned by the golden files.
- **Rulings:** in the plan, `docs/superpowers/plans/2026-12-10-expgui-part2-fluorescence.md` ("Rulings on questions
  the spec leaves open").
- **How it is known:** test (the public tests named above, synthetic data); the private test
  `tests/test_private_expgui_fluo.py` is the merge gate on real data (rule 16), its counts in the pull request. It
  splits the series as the page does (EXAFS when every scan is an escan), fits XFNTR over the strongest line
  ± 0.8 keV (the test's choice; the page guesses no range), compares fitted numbers to rtol 1e-6 and arithmetic to
  1e-10, and counts a series whose own job (`fluo.fluo_job`, `fluo.dynamics_job`), called in the test, raises as
  the page did as "the core fails too", not as a page failure; it fails when no series was compared.
  **private: to be run by the controller** (not run by its author).
- **Open:** the Alternative fits page waits for fitbench's `fit_candidates_series` (its own issue); a dose axis for
  the fluorescence burn; whether the page's per-element spectra (the core's, `Experiment.fluorescence(elements=True)`)
  and the window's (`fitlines.elements_series` on its widgets' choices) differ on real files (the private test
  compares the rows).
