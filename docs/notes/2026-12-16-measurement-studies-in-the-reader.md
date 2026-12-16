# The four measurement studies that came with the fit code (#648, PR C1)

- **Date, who:** 2026-12-16, gidder. This is #648's PR C1: the move of the fit code and its studies from xrf-fitbench
  back into the reader. Fork 4 of #648 set the rule: every study comes with its engine and is remade by one command
  here.
- **What came:** four studies' pages and products, copied from xrf-fitbench at 131d980. Only the files at that
  commit came, never their history.
  - `docs/studies/run_width/` (#459): the detector's width measured from the run.
  - `docs/studies/scatter_ladder/` (#632, rungs 4 and 5): the scatter peak held under the line.
  - `docs/studies/sum_fit_choice/` (#441, #446): the sum fit's grid and line test.
  - `docs/studies/width_pattern/` (#458): a periodic pattern in the channel widths.

  Their engines came in PR A (#690). Each page now gives the reader's commands (`python -m fitstudies.<module>`)
  and the reader's code paths (`lss_core.fitcore`, `tests/synthetic`). Each has an item in
  `lss_toolbox/catalog.py`. The width-pattern study's three tests of its committed tables joined
  `tests/test_width_pattern_fit.py`.
- **The old revisions some runs used:** some runs ran the fit code of an older xrf-fitbench revision
  (`--fitcore REV`). The tools now take a reader revision. Each bench revision was matched to a reader commit by
  comparing `fitcore/*.py` with `lss_core/fitcore/*.py` file by file (git blobs). The reader's own `_deps.py` and
  `PINNED.md` were left out of the comparison.
  - **sum_fit_choice:**
    - The "before" was bench 0e8e5f1. Its code is reader 60389e1e's, file for file, so `BEFORE_REV` is now
      60389e1e.
    - The "after" was bench 921ac2e. Its code is reader 19145d85's, file for file (the sync of the rule).
    - The committed runs keep their record: `kernels.csv` names 0e8e5f1.
  - **run_width:**
    - The two "main" runs were made at bench a429e10. The page says those runs give the same readings as at
      bench 2a0d2de. Bench 2a0d2de's code is reader 60389e1e's, file for file, so the commands now name 60389e1e.
    - The three "rule" runs used b93c778. That is a local study commit, never pushed, and no reader commit holds
      its code. Those runs stay xrf-fitbench's, and the page says so.
- **How it is known (runs):**
  - `python -m fitstudies.scatter_ladder figures` remade its figures and `numbers.csv` byte for byte from the
    committed tables. It also writes the page, which differs only in the reader's paths.
  - `python -m fitstudies.width_pattern_fit figures` remade the figure byte for byte, and `numbers.csv` up to
    line ends.
  - `python -m fitstudies.sum_fit_choice figures`:
    - In the environment that made the page (the shootout's, per `kernels.csv`), it remade `numbers.csv` byte
      for byte.
    - In the reader's venv, 58 of its values differ in the last printed digit.
    - The PNGs differ only as files (the plotting library's build), so the committed ones were kept.
  - The tests: `tests/test_width_pattern_fit.py`, `test_sum_fit_choice_report.py`, `test_fitcore_run_width.py`
    and `test_fitcore_sum_fit.py` give 68 passed. The catalogue tests pass.
- **Not remade here:**
  - the five run_width runs and the sum_fit_choice runs (minutes to an hour each);
  - the width-pattern run (about 25 minutes on 16 cores);
  - the scatter ladder's tables (about 5 minutes on 9 processes).

  Each page lists the commands for them.
- **Privacy:** every page was read for run identifiers before it came. One sentence of `sum_fit_choice` named the
  element of the owner's private run beside its beam energy, which `docs/PRIVACY.md` (2026-12-15) forbids. It now
  says "one run".
- **Numbers that changed:** none. No code that makes a number changed; `BEFORE_REV` names the same code.
