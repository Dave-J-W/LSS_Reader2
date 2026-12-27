# 2026-12-27: pull requests of documentation only, and the tests they need

## The owner's words
> "Relax also the requirement to do tests when documentation is filed in repo, unless that is required to keep
> naughty agents from making mistakes..."

Before this, every pull request waited for the whole quick suite, about 25 minutes, even one that added a single
note. [#925](https://github.com/Dave-J-W/LSS_Reader2/pull/925), a note and no code, failed that suite once on a flaky
test that has nothing to do with notes ([#926](https://github.com/Dave-J-W/LSS_Reader2/issues/926)) and passed on
rerun.

## What can a documentation change break? (measured with `ast` over the tests and the program)
- **Notes:** no test reads a dated note's text. Notes appear in tests only as citations in docstrings or as fixture
  strings. Code names 13 notes, for example the old GUI's error window links `2026-11-28-join-checks.md`.
- **Other documentation is read by tests:**
  - 37 test files name a path under `docs/` or a Markdown file in their code: the Addendum, the ledgers, the Tools
    catalogue, the manual's quick start, the parity inventory and others.
  - Some library modules read documentation when they run: the error window, the Help menu, the Tools catalogue's
    readers (`lss_toolbox.catalog`, `render`, `studies`, `trail`), and the Addendum (`lss_core.addendum`, through
    every tooltip; in tests a tooltip whose key the Addendum lacks raises).
- **Timed here with four workers:** the tests that read documentation, without the Addendum's GUI readers, are 47
  files and 400 tests in 2 min 25 s. With every reader of the Addendum, for a change to the manual, they are 79 files.
  That run had reached only 30 % after about 10 minutes, so run alone it would be slower than the quick suite's four
  parts side by side. A change to the manual therefore runs the whole suite.

## What CI does now (`.github/scripts/change_tier.py`, the job "changes" of `tests.yml`)
- **The tier comes from the files git says changed,** never from the pull request's own words. A rename lists both
  names, so a file moved out of the code counts as code.
- **`notes`:** dated notes that no code names. No test runs; the card line is still checked.
- **`docs`:** anything under `docs/` except the manual, or a Markdown file at the top or under `.claude/`. The job
  "docs" runs the tests that read documentation (48 files with this one's own test).
- **`code`:** anything else, the manual included. The four parts of the quick suite run, as before.
- **Any doubt runs everything:** git failing, the job failing, a push to `main`, a dispatched run.
- **`quick` stays the one check** a merge waits on, so the merge skill and the rules are unchanged except rule 14's
  sentence.

## Why the agents stay in check
- A pull request cannot claim to be documentation: the tier is computed from its files.
- Documentation that tests read still gets those tests.
- The notes that code names are taken out of the notes tier by name.
- The privacy guard is a local pre-push hook either way. CI never ran a privacy check, so nothing is lost there.
