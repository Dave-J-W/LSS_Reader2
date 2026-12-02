# The Tools menu in the downloaded program: why its buttons did nothing, and what runs now (#383, #384)

- **Date, who:** 2026-12-02, main man (asked by the owner: "the tools menu demonstrators are clunky and
  confusing and seem to have buttons that don't work. Package them so that they work without selecting a
  directory if possible ... include sample data with the built LSS reader distribution and use that too").
- **Answer:**
  - **Why the buttons did nothing (reading only):**
    - In a packaged build, `lss_toolbox.available()` returned False, so every Run button was greyed out.
    - The Docs buttons opened documents the build does not carry.
    - Committed / Compare had nothing to show.
  - **Now (#383):**
    - The program runs a tool through itself: `LSS_Reader --run-tool <script>`, `lss_toolbox.runtool`.
    - It carries the tools, their generators, the NX school data and the released Pilatus 1M frames, and the
      public tables the tools read (`lss_toolbox.bundle`).
    - Each item has a data need read from its parser (`lss_toolbox.sources`): synthetic, the shipped sample,
      one SPEC file, or SPEC files / an archive folder.
    - The window's selector for that choice is #384 (the GUI manager's).
  - **Two items wrote into `docs/` from a window run** (their default `--out` was their committed folder):
    - `error_contributions_real`: its default is now the run folder.
    - `xrf_models_compare`: its compare read its input runs from `--out`; it has `--runs` now, and the window
      gives the run folder as `--out`.
- **How it is known:**
  - **Run, the smoke run:** every runnable item at its window defaults, headless, through
    `lss_toolbox.runner.run_item`. This container, 3 at a time on 4 CPUs, a 300 s limit. Not run: the two
    windows and the three studies the catalogue times at 900–5400 s.
    - Of 86, 77 ran cleanly.
    - 4 failed, all needing the owner's private data: `pilatus1m_reflection` (a required `--spec`),
      `xrf_real_series`, `xrf_lineshape`, `xrf_scatter_energy`. The build doesn't offer the last three.
    - 5 ran past 300 s: `qoff_study`, `patch_demo_figures`, `excess_remedy_study`, `roi_bad_pixel_study`,
      `xrf_models_scatter`.
    - 7 more took 2–5 min (listed on #384).
  - **Run:** `xrf_models.py compare --out <scratch> --runs docs/studies/xrf_models/scatter` gives the
    committed `compare.csv`, `compare_zero.csv` and `compare_summary.csv` byte for byte.
  - **Run:** `LSS_Reader.py --self-test` from source passes. It includes the two Tools runs: `monitor_witness`
    on the shipped sample, and `mca_fit_demo` with two worker processes.
  - **Tests:** `tests/test_toolbox_package.py`. One of them runs a tool whose worker processes start by spawn,
    as on Windows, through `runtool` and through `LSS_Reader.py --run-tool`.
  - **Not yet known:** whether a windowed Windows build hands the tool's output to the window. `runtool`
    reopens the pipes when `sys.stdout` is None; the build's self-test on GitHub's Windows runner checks it.
- **Numbers that changed:** none.
