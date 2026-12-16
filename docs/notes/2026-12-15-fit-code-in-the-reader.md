# The fit code and its studies move into the reader: the owner's six answers (#648)

- **Date, who:** 2026-12-15, gidder. #648 is the move of the fit code (`lss_core/fitcore`) and its studies from
  xrf-fitbench back into the reader. Main man asked the owner six questions about it as menus; the answers are on
  #648 and below.
- **Answers:**
  1. **The bench's pin:** "Fixed commit". xrf-fitbench follows a reader commit named in its `READER_REF`, bumped by a
     pull request.
  2. **How the bench gets the reader:** "Make reader pip-installable", not a checkout on its path.
     `pyproject.toml` has a `[project]` table: the distribution `lss-reader2` holds `lss_core` with its fit code,
     `fitstudies` and `synthetic` (the folder `tests/synthetic`). xrf-fitbench pip-installs it at `READER_REF`.
  3. **The fitcore tests that needed the bench:** "Rewrite in the reader", without the bench, so that every fit test
     lives in the reader. The tests that compare the reader with the bench's own lookup (its rule table and
     recommender) stay with the bench, which now has both.
  4. **The seven measurement studies:** "All with their engines": each study is remade by one command in the reader,
     `python -m fitstudies.<module>` (each module's docstring gives it).
  5. **The two new-energy blanks with trace lines:** "Release them in the reader", scrubbed under the ruling of
     2026-12-15 (`docs/PRIVACY.md`): nothing names their run (file, scan, date, group), and no text puts an element
     name beside the run's energy or anything else that identifies it.
  6. **The pull requests:** "Three PRs": the reader's code first (PR A), then xrf-fitbench's (PR B: it installs the
     reader and drops what moved), then the reader's documents and studies (PR C).
- **What PR A does:**
  - adds `fitstudies/`, the bench's `engines/` that the studies run, and its tests;
  - makes the reader pip-installable;
  - retires the vendoring: the frozen copy `fitbench/`, its `fitbench` marker and nightly job, the pin
    (`lss_core/fitcore/PINNED.md`, `tests/test_fitcore_pin.py`) and `tests/tools/sync_fitcore.py`;
  - replaces the reader's old copies of the bench's engines in `tests/tools/` with the newer ones. The one
    reader-only change, `xrf_models compare --runs`, was carried over.
  - teaches the Tools window to run a package's module with `python -m`. The bench's contenders, which stay there,
    show their committed pages as items made elsewhere.
- **What stays in xrf-fitbench:** the tuned drivers of the other fitting codes (`xrf_tune` and the contenders built
  on it), the grids and the large benchmarks, and `finish_line`.
- **How it is known:** reading, and tests: `tests/test_reader_package.py` (the package list and its libraries),
  `tests/test_fitcore.py` (fitcore stays closed), the moved tests, and `tests/test_toolbox.py`.
  - `lss_core/fitcore` is byte-identical to xrf-fitbench's `fitcore/` at 131d980, the bench's `main` when the freeze
    was announced on #55.
  - The recommended path (`fit_line_series_recommended`) was dumped on two private seven-element scans, before (on
    `main`) and after the move, and compared bit for bit.
- **Numbers that changed:** none.
