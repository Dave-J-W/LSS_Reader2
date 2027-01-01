# Working on LSS_Reader2 (for coding agents and new contributors)

LSS_Reader ("reader") is a PyQt5 desktop program. It parses a SPEC file, loads the raw detector data beside it,
and reduces it for liquid-surface X-ray scattering at ChemMatCARS: monitor normalisation, with Poisson errors
propagated through every step. **It is not a fitting program.** Read `docs/PROJECT_CONTEXT.md` first.

This page is the summary of the rules in force (owner, 2026-12-18, #779 (f)). **`docs/HANDBOOK.md` gives each in
full**, with the owner's words, under the same rule numbers and section names; both bind. Read its section before
the work it governs. The owner's rulings on private data are in `docs/PRIVACY.md`; the rules' history is in git.

## Current phase

- Reader 2.1.8 is released (tag `v2.1.8`, 2026-12-15). Tags are the owner's to set.
- The work list is the GitHub issues labelled `task`; those labelled `parked` wait. Rules 12 and 13 are paused
  (`docs/rules_paused.md`).
- The Experiment layout (`expgui/`) is the window that opens at start since #906 (2026-12-25); the old main window
  is "the old GUI", one switch away. New features go into the layout only, as modules of their own where they can
  be; the old GUI and `ngui/` get bug fixes only (owner, 2026-12-23, #795). What the layout still lacks is a gap in
  `docs/gui/parity.md`; files are written only through File › Export….

## Rules of the house

1. **Never weaken a test to make it pass.** A changed number is a bug or a decision; a decision gives its before
   and after in `docs/OUTPUT_DECISIONS.md`, and becomes an option, in its data type's tab or its experiment's
   settings (owner, 12-31). Hold numbers to the bit only where nothing should change (a refactor, a
   speed-up). A change the owner asked for agrees with the old within the real-data tolerance, or says how much it
   moved and why.
2. **Three kinds of assertion** (`docs/TESTING.md`): invariants; "as coded" characterisations, changed only
   deliberately; `xfail(strict=True)` for what we want but lack. Two different methods are compared by a
   characterisation, not a bound. Goldens hold numbers within a tolerance, not incidental structure.
3. **The legacy export fixtures never change** (`tests/reference/legacy_export/`): matched within 0.18 ppm.
4. **The crash baselines only shrink:** regenerate them with `LSS_UPDATE_CRASHES=1 pytest -m sweep`, never by hand.
5. **Record what you learn, one note per file** (`docs/notes/YYYY-MM-DD-<topic>.md`); a conserved quantity goes in
   the invariants table of `docs/physics_notes.md`.
6. **Say what was measured and what was only read.**
7. **The reader never writes to the SPEC file, and tests never write into `sample_data/`.**
8. **Commit small and push often;** open a pull request only to merge a branch, or when asked.
9. **Tooltips are one short sentence;** the explanation goes in the manual's Addendum (`views.addendumtip.tip`).
10. **Write a whole feature (code, tests, docs), then test.**
11. **Leave a short trail, not bookkeeping:** in the commit that makes a change, its cards, its ledger row
    (`OUTPUT_DECISIONS`, `COMPARISONS`, `UNCERTAINTY`), its tooltip and manual note. Generated files are brought up
    to date only before a release.
12. *(Paused.)* 13. *(Paused.)*
14. **CI's run is the check of record.** Run locally only the tests of what you changed; merge only on green. Dated
    notes alone run no test, other documentation alone only the tests that read it (`change_tier.py`; owner, 12-27).
15. **Tasks are GitHub issues:** claim one (`claimed`, your lane label, a comment), report and close on it. A tidbit
    that blocks nothing is a `TO-CONSIDER:` comment; new work gets its own issue.
16. **No fit ships without real data:** a test on real data of its type, marked `private` if need be.
17. **Step cards** (`trail/sNN-<topic>.md`, the `cardfile` skill) for work found or checked on data, written before
    its pull request, which names them in a line `card: sNN` or `card: none — <why>`. CI's `card` job checks.
18. **No bare numbers:** every issue, pull request, commit, card or run you name comes with a sentence on what it is.

## Where to commit

- `main` of `github.com/Dave-J-W/LSS_Reader2` takes pull requests only, merged with a merge commit once CI's
  `quick` is green on their head. Never push to `chemmatcars/LSS_Reader`.
- Each session pushes its own `claude/<name>` branch, with `origin/main` merged in first, and may have a second pull
  request in flight on `claude/<name>-2`. No other branches. Never merge `claude/local-data-mca-encrypted`.
- Never force-push or rewrite pushed history. If `main` turns red after your merge, fix or revert it at once.
- Cloud sessions merge by the `merge-to-main` skill; main man merges the perf session's pull requests. The lanes'
  commands and the numbered rows are in the handbook.

## Privacy

- From `sample_data/bu/`, `sample_data/private/` and `sample_data/encrypted/`, publish only derived numbers and plots
  of them: no raw data, names, file names, scan numbers or dates of private runs. Studies on private data go to
  LSS_Reader2-private. Read `docs/PRIVACY.md` before publishing anything derived from private data.
- Enable the hooks once per clone: `git config core.hooksPath .githooks`. `--no-verify` only with the owner's
  say-so. Stage files by name, never `git add -A`. When you can't tell whether something is private, ask the owner.

## Sessions and coordination

Three lanes run on the owner's PC: main man (`lane:main-man`: orchestration, merges, the privacy audit, core
reduction, CI, releases), the GUI manager (`lane:gui`: the windows and the manual) and gidder (`lane:local-data`:
fitting, GID, studies on private data). The perf session is a cloud floater that takes only unclaimed tasks.
Issue #55 carries short notices between sessions, each beginning `sender → recipient:`. Say so on the task's issue
or #55 before a large change to `mainwindow.py`, `tests/conftest.py` or `tests/sweep.py`. Launch subagents on
Opus 5.6 at high effort (the Agent tool's `model: "opus"`, `effort: "high"`), not on the session's own model and
effort: that is enough for most tasks (owner, 2027-01-01).

## Commands

    pip install -r requirements-dev.txt   # a fresh cloud session lacks PyQt5 etc.
    pytest tests/test_<area>.py           # what you changed (rule 14); CI runs the rest
    pytest -m slow                        # also -m sweep, -m private, -m release: when the handbook says

Run from the repository root; no display is needed. The handbook has the other commands, where things are, and the
things that will bite you: the working directory, slots that raise, the `recorder` fixture, heavy windows, threads
and BLAS on CI. Read that section before writing a GUI test.
