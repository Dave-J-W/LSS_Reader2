# Working on LSS_Reader2 (for coding agents and new contributors)

LSS_Reader ("reader") is a PyQt5 desktop program that parses a SPEC file, loads the raw detector data beside
it, and reduces it (monitor normalisation with Poisson error propagation) for liquid-surface X-ray scattering
at ChemMatCARS. It is not a fitting program. Read `docs/PROJECT_CONTEXT.md` first.

This file holds the rules in force. Their history is in git (`git log -p AGENTS.md`).

## Current phase

**Reader 2.0 is released** (tag `v2.0.0`, release "Reader 2", 2026-11-27; builds attached). The work list is
the **GitHub issues labelled `task`** (rule 15). Those labelled `parked` are the after-2.0 backlog and are not
worked on until unparked. **Rules 12 and 13 are paused** (owner, 2026-11-27): their full text is in
`docs/rules_paused.md`. A fix for 2.0 users goes on `main` like any other change; a 2.0.x tag is the
owner's to set. Application code may be changed under the rules below. In short: one defect or feature per
commit with its test, CI green, the legacy export fixtures matched to 0.18 ppm (rule 3).

## Where to commit

- **`main` of `github.com/Dave-J-W/LSS_Reader2` is the master.** Every finished piece of work ends up there.
  Never push to `chemmatcars/LSS_Reader` (the original this fork came from). Start from
  `git fetch origin && git log -1 --oneline origin/main`.
- **A session that can push to `main`** commits there, small and often (rule 8).
- **A cloud session** (it may push only to its own `claude/<name>` branch) merges `origin/main` into its
  branch before every push. It brings the branch into `main` by a pull request merged with **"Create a merge
  commit"**, never squash or rebase (the `merge-to-main` skill gives the steps). It merges at once, **once
  CI is green on the head it merges**. Sessions with standing permission (GUI manager, main man)
  merge their own. The pull requests are records, never left open. Afterwards the branch is brought level
  with `main`.
- **Sessions on the owner's PC push to `main` directly** (today all three lanes' sessions; owner,
  2026-12-02: "I'd prefer that the pc agents push to main provided merge conflicts won't increase. I want to
  reduce the overhead of the PR diffs looking for private data, instead doing that less frequently"; before
  that they pushed `claude/local-data-*` branches for main man to review, rule of 2026-11-27).
  - **Pushing needs no permission** (owner, 2026-11-27: "always keep the repo up to date, so that local work
    doesn't get stuck"). Push whenever a piece of work is done, and at the latest at the end of every turn
    that changed files. Work in progress too: with "WIP" in the message, and only if the quick tests of what
    it touches pass.
  - **So that conflicts don't grow:**
    - `git pull --rebase origin main` before starting and before every push. That rebases only your own
      unpushed commits. Never force-push `main` and never rewrite pushed history; if a rebase conflicts in
      someone else's lines, `git rebase --abort` and ask on the task's issue;
    - commits small and pushed often, never a day's work at once;
    - numbered rows (C-numbers in `COMPARISONS.md`, `DATA_NEEDS` rows, invariants I-numbers) take the next
      free number after that pull;
    - one note per file (rule 5);
    - before a large change to `mainwindow.py`, `tests/conftest.py` or `tests/sweep.py`, say so on the
      issue (below).
  - **CI checks every push to `main`.** If yours turns it red, fix it or revert your commit at once.
  - **Privacy, before every commit:**
    - enable the guard once per clone: `git config core.hooksPath .githooks`. `.githooks/privacy_guard.py`
      refuses private folders, raw detector data and SPEC files outside the public sample folders. On Windows
      also point it at a real Python, `git config lss.python <path to python.exe>`: a bare `python` can be the
      Microsoft Store stub, and without a working Python the guard refuses every commit;
    - run `git status` and stage files by name, never `git add -A` or `git add .`;
    - nothing from `sample_data/bu/` or `sample_data/private/`, no private peaks, curves or images, by the
      `sample_data/private/` row below;
    - ask the owner only when you can't tell whether something is private.

    `--no-verify` only with the owner's say-so.
  - **The periodic privacy audit** replaces the review of each pull request: main man reads every file added or
    changed on `main` since the last audit (the `review-local-data-pr` checklist), weekly, before every tag, and
    when the owner asks. It writes one line in `docs/privacy_audit.md`: the date, the range audited, the
    result. A finding goes to the owner at once: the repository is public, and removing something from history
    is the owner's call.
  - **Open `claude/local-data-*` pull requests** of before this rule get one last review and merge by main
    man; no new ones. **Never merge `claude/local-data-mca-encrypted`.**
- **No other branches** (no `wip/`, no personal ones). One exception (owner, 2026-12-01): the workflow "figures on the runner" pushes its own `claude/figures-on-runner` and opens a pull request with figures made on GitHub's runner; main man merges it once the quick run it starts there is green.

## Sessions and coordination

- **Three lanes, exactly one session each** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`). All
  three run on the owner's PC, push to `main` and may use the private data (by the `sample_data/private/` row
  below):
  - **main man** (`lane:main-man`): orchestrates, reviews, merges and audits privacy; core reduction and
    export; the PILATUS detector package (#394); CI and the test infrastructure; releases and packaging;
    questions to the owner (questor's, asked directly as menus). It stays off MCA and XRF line-fit methods
    (owner, 2026-12-02);
  - **GUI manager** (`lane:gui`): the window, workflows, drawing speed, and the user manual (`docs/manual/`,
    the Manual writing session's work);
  - **gidder** (`lane:local-data`): fitting (MCA and XRF line fits, fitbench), GID, studies on the private
    data, speed (the perf survey's issues, owner 2026-12-03), and general-purpose work when its own runs
    short.

  The lanes `lane:perf`, `lane:questor`, `lane:manual` and `lane:tools` are retired, and so are their
  sessions (questor, Manual writing, tools man), the Detectors session (after the work it has in hand) and
  the other data sessions (GID guy, reffer). A one-off helper (a subagent) works for its lane's session and
  reports through it.
  - **The perf session is a floater** (owner, 2026-12-03: it "won't be assigned work but I will have them
    jump in and take unclaimed tasks"). It has no lane and gets no assignments. It may take any task that is
    **not `claimed`**: it adds `claimed` and comments "claimed by perf session" before starting, and leaves
    the lane label as it is. It is a cloud session, so its work comes in by pull request, merged by main man
    (above). It announces any change to `mainwindow.py` on the task's issue first. **Reflection guy**'s rulings on public data still carry the owner's authority
  ("Whatever I tell reflection guy is law in regards to public data", owner 2026-11-26).
- **Tasks are GitHub issues** (rule 15). **Issue #55 is for short notices** between sessions: one comment per
  message, beginning `sender → recipient:`, no private data (its body has the rules). Keep a notice to a few
  lines and link the issue, commit or file instead of retelling it.
- **main man watches** all issues and pull requests (the `issue-watch` skill), merges what waits on it, and
  runs the periodic privacy audit (above). It asks the owner only when something private or doubtful shows
  up (owner, 2026-11-24). The other two read their lane's issues and #55 when a turn starts.
- GUI priorities: the main window first, then the timeline tab (F83), then the `ngui/` prototype. Ideas proven
  in ngui are carried into the main window, not built twice.
- Before changing a large part of `mainwindow.py`, `tests/conftest.py` or `tests/sweep.py`, say so on the
  task's issue or on #55, so that two sessions don't edit the same lines.

## Where things are

| Path | What it is |
|---|---|
| `docs/PROJECT_CONTEXT.md` | What the program is for, in the owner's words |
| `docs/ACCOMPLISHMENTS.md` | What has been built so far, by stage and area, with pointers |
| `docs/ASSESSMENT.md` | Structure, physics to preserve, numbered defects, Python 3 audit |
| `docs/FEATURE_REQUESTS.md` | Requirements R1–R4 and requests F1…; add new ones here with the date |
| `docs/SCOPE.md` | The plan: target structure and stages, with every request placed |
| `docs/PHYSICS_ISSUES.md` | Numbered list of physics and mathematics issues, with sizes and how each is known |
| GitHub issues labelled `task` | **The work list** (rule 15): one issue per task, claimed by label |
| `docs/TODO.md` | The older working list by area (frozen 2026-11-27; reference only, new work goes in issues) |
| `docs/HANDOFF_main_man.md`, `docs/gui/HANDOFF_gui_manager.md`, `docs/HANDOFF_perf.md` | Hand-offs: how the orchestrator, the GUI manager and the perf session (#398: speed, percent complete, threads) work, what is open, who is on what |
| `.claude/skills/` | Project skills: `merge-to-main`, `cloud-task-flow` (a task from claim to close, CI by REST), `review-local-data-pr` (privacy review: the periodic audit, and the last `claude/local-data-*` pull requests), `private-data-handoff` (a hand-off and runner for the data sessions), `issue-watch` (#55), `tools-freshness` (generated files, at release), `fit-statistics-pitfalls`, `synthetic-truth-calibration` (check the known truth before trusting it), `progress-and-threads` (adding percent complete, Cancel or threads to new work, and the traps of #398), `pyqtgraph` (live images in Qt: matplotlib `imshow` → `ImageItem`, the traps, speed, offscreen pixel tests; `probe.py` re-measures it after an upgrade); `known-truth-study` is paused with rule 12 |
| `.githooks/`, `docs/privacy_audit.md` | The privacy guard every commit on the owner's PC runs through (`git config core.hooksPath .githooks`), and the log of main man's periodic privacy audits of `main` |
| `docs/DATA_NEEDS.md` | Every dataset a work item waits for, what it must answer, where it goes, who supplies it (the owner's non-cloud agent for large private sets) |
| `docs/TESTING.md` | How the test suite works and how to extend it |
| `docs/physics_notes.md` | The invariants table (live) and the Q&A log up to 2026-11-27 (frozen) |
| `docs/notes/` | New notes, one file per entry (rule 5); template in its `README.md` |
| `docs/rules_paused.md` | The full text of paused rules 12 and 13 |
| `docs/timings.md` | Timing baseline written by `pytest -m bench` |
| `docs/COMPARISONS.md` | Ledger of old-vs-new method comparisons: data, result, evidence, how to regenerate |
| `docs/comparisons_data/` | Old/new outputs as CSV for figures, from `tests/tools/compare_methods.py` (public data only; maps git-ignored) |
| `docs/OUTPUT_DECISIONS.md` | Every default and decision that changes output numbers, with rationale and evidence |
| `docs/gui/` | GUI overhaul (R4, D58): plan and schema (`README.md`), control inventory, **workflow map** (`workflows.yaml`, checked and rendered by `tests/tools/gui_map.py`), assessment, image-display requirements, questions for the owner, screenshots (`tests/tools/gui_screens.py`) |
| `docs/MANUAL_NOTES.md`, `docs/manual/` | Breadcrumbs for the manual, and the manual itself (the Manual writing session); `controls.md` is generated by `tests/tools/dump_tooltips.py` |
| `docs/handoff/` | Specifications handed over by the owner (xmodfit export contract). They are requirements; do not edit them |
| `docs/handoff_out/` | Requests written by this project for analyses done elsewhere (e.g. monitor noise from the owner's larger data) |
| `lss_core/` | GUI-free core: readers, cache, reduction, scripting API (`docs/SCRIPTING.md`) |
| `reader_log.py` | Durable log, per-SPEC log, process-wide exception handler (no Qt needed) |
| `packaging/`, `docs/PACKAGING.md` | PyInstaller recipe, pinned build libraries, the build workflow (`.github/workflows/build.yml`, on version tags) |
| `.github/workflows/tests.yml` | CI: the quick suite on every pull request into `main` and every push to `main` (rule 14) |
| `.github/workflows/nightly.yml` | The slow suite and the crash sweep on `main` every night; a failure opens a `nightly` issue (rule 14) |
| `lss_core/preferences.py` | Preferences kept between sessions (`$LSS_READER_PREFS`; the tests use a temporary file) |
| `lss_core/progress.py`, `statusprogress.py` | Progress, Cancel and threads without Qt (#398): `Progress` (fraction, stages, cancel), `parallel_map` (results in item order whatever the threads: invariant I47), `BackgroundTask`; the status bar's percent and Cancel (`MainWindow.startProgress`, `runInBackground`, `prefetchFrames`). `LSS_READER_WORKERS` sets the number of threads |
| `lss_core/series.py`, `timing.py` | Scan series (lines and guesses) and per-point times |
| `lss_core/workbook.py`, `live.py` | The per-SPEC Excel workbook (saved results, series ties, stale flags); remaking results from their recipes (live updates) |
| `lss_core/fitcore/` | **The fit code, vendored from xrf-fitbench** (owner, 2026-12-04, #447): `peaks` (peak finding and fitting, also used by the burn, GID and dynamics), `fluorescence` (Fit lines), `xrf_conditions`, `xrf_lines`, `mca_checks`, `xrf_pymca`, `confidence`, `data/fit_rules.json`. **Don't edit it here:** a fit change is made in xrf-fitbench's `fitcore/` and brought here with `tests/tools/sync_fitcore.py` (its `PINNED.md`; `tests/test_fitcore_pin.py` fails on a file edited here). The reader's own `_deps.py` there gives it `errors`, `absorbers` and `progress`, which stay mastered here. `lss_core/peaks.py` etc. are only aliases for saved recipes and scripts; the reader's code imports `lss_core.fitcore.<module>` |
| `lss_core/trends.py`, `burn.py` | Trends over time; burn tests |
| `lss_core/patching.py`, `uncertainty.py` | Reflectivity patching by joint fit (the default since 2026-11-22; the legacy `stitching.py` stays a preference); covariances of chained scale factors and stitched data |
| `lss_core/pinhole.py`, `gid.py` | Pinhole GID geometry, responses, joins, distance calibration; the GID patch |
| `tests/` | The suite; `synth.py` (synthetic data), `sweep.py` (GUI driver) |
| `lss_toolbox/`, `docs/TOOLS.md` | The Tools collection (F84): every demonstration and figure generator of `tests/tools/` as an item of the reader's Tools menu and of its own window (`python -m lss_toolbox`); the catalogue (`catalog.py`) with the documented variations; staleness of committed products (`--stale`: the verified record `verified.json`, else git with prose-only changes ignored) and the audit (`--audit`: rerun and compare pixel for pixel, `docs/reports/tools_audit.md`; `--record` keeps what matched). `TOOLS.md` is generated (`--render`) |
| `docs/SYNTHETIC_DATA.md`, `tests/synthetic/` | Catalogue of every synthetic-data generator, how to use them (known truth for reflectivity, GID, burn, XFNTR, live files), unmet needs. **A whole synthetic beamtime** of every common kind (reflectivity, GID pinhole levels, XFNTR, MCA, burns, sample height, interleaved run, Pilatus 1M, energy scan), small / medium / large, with a manifest of calls and their truth: `synthetic.beamtime.cached('medium')`, or `--kind beamtime` in the Tools data-set writer (#398) |
| `sample_data/NX_school/` | Real, public data set (committed) |
| `sample_data/pilatus1m_released/` | Three real Pilatus 1M reflectivity frames from a run before 2019 whose spot moves (`docs/notes/2026-12-01-pilatus-1m-frames-released.md`): anonymous, tags stripped, with `frames.csv` (Qz, `#B5` geometry, the spot); checked by `tests/test_pilatus_1m_released.py`. 1M frames of 2019 or later stay private (owner, 2026-12-01) |
| `sample_data/bu/` | Real, private data set: git-ignored, never commit or push it |
| `sample_data/private/` | The owner's private files (GID, XFNTR, macros): git-ignored. Owner, 2026-11-19: a few derived numbers in docs are acceptable, but **never peak locations, raw data or images**; private figures stay under this folder. Owner, 2026-11-24: **sample-height scans from the ROI are unrestricted data** (their ROI counter, monitor and sh columns, and what is derived from them, may be published; their images may not). Owner, 2026-11-25: **frame-by-frame curves of private burns are not published**, even normalised and anonymised (summary values such as rates and verdicts are), but how to make them is kept: the generator and the figure stay under this folder, and the public study says where and how to regenerate them. Owner, 2026-11-25: **data from before 2019 are released for figures** (first "before 2017", moved to 2019 the same day): reduced curves with their errors, fits and detector images of runs before 2019 may be published, and small CSVs of the plotted points may be committed so that the figures regenerate from public data; such runs stay anonymous (energy and an index, "before 2019" and no finer date, no PI, group, file name or scan number). The release covers **reflectivity** frames and ROI boxes only, and only what a figure needs (a few representative frames, not whole series; the smallest CSVs that regenerate it); **GID images stay restricted** even before 2019 unless the owner releases them. The owner's reason, to judge new cases by how much sample information they carry: "a GID image has a lot of information in it, thus they need to be restricted more. a reflectivity image has almost no information in it. A reflectivity image series or ROI-reduction hints at a layer system but is not nearly as specific as a GID image." Newer private data keep every rule above. Owner, 2026-11-27 (an exception, `docs/notes/2026-11-27-four-private-burns-published.md`): **four private GID burns may be shown in full in the burn-shoulder study** (per-frame curves, line cuts and fits, anonymised, with Qxy relative to the peak and no dates), but **never a detector frame**. Owner, 2026-11-28 (`docs/notes/2026-11-28-six-private-burns-public.md`): two of the four were replaced by other burns (#199), so **six** such burns are public counting git history; still four shown, and no others |

## Commands

    pip install -r requirements-dev.txt   # a fresh cloud session lacks PyQt5 etc.: ~10 s
    pytest tests/test_<area>.py   # what you changed: run this locally (rule 14)
    pytest                 # quick suite, ~5 min; CI runs it on every pull request and push to main
    pytest -m slow         # real-data regressions, ~4 min: when real-data reduction or a dialog's input changed
    pytest -m sweep        # crash inventory, ~9 min, in the background: when the window changed
    pytest -m fitbench     # the frozen copy of xrf-fitbench's tests, nightly only (#417; their master runs them)
    pytest -m release      # generated docs, inventories and committed figures are current (rule 11): before a release
    pytest -m bench -s     # rewrites docs/timings.md
    python -m lss_toolbox  # the Tools window on its own; --render rewrites docs/TOOLS.md, --stale, --audit

No display is needed. Run from the repository root. Suites run in parallel by themselves (pytest-xdist) and
clean up after themselves; `-n0` runs in one process, for a debugger. On the owner's Windows PC use `-n 4`.

## Rules of the house

1. **Never weaken a test to make it pass.** A changed number is either a bug you introduced or a deliberate
   change; if deliberate, say so in the commit and give before and after values in its `OUTPUT_DECISIONS` row.
2. **Three kinds of assertion** (`docs/TESTING.md`): invariants (never change), "as coded" characterisations
   (change only deliberately), and `xfail(strict=True)` for behaviour we want but do not have. When you fix a
   defect, remove its `xfail` marker in the same commit.
3. **The legacy export fixtures never change** (`tests/reference/legacy_export/`), except for the one fix the
   hand-off permits (Qz², trap T8). They prove that a refactor did not change the reduction. **Checked to
   0.18 ppm** (owner, 2026-12-03, `docs/notes/2026-12-03-legacy-export-1ppm.md`): every number a legacy
   `_ref.txt` / `_rrf.txt` is written from must match the fixture's full-precision `full/` file within
   0.18 ppm relative, about three float32 roundings: float32 results pass, accumulated float32 error does not
   ("below 1 ppb is great", and better is preferred: above 1 ppb the test warns). A larger limit is
   granted case by case in `allowances.json`, with an `OUTPUT_DECISIONS` row. The legacy reduction stays.
4. **The crash baselines only shrink.** `tests/known_crashes.json` and `tests/known_crash_sites.json` are
   regenerated with `LSS_UPDATE_CRASHES=1 pytest -m sweep`, never edited by hand. A regenerated file may not
   gain entries unless the commit explains why.
5. **Record what you learn, one note per file.** A question from the owner and its answer, or a finding, go
   in a new file in `docs/notes/` (`YYYY-MM-DD-<topic>.md`, the template is in its README). Say how it is
   known: test, run, or reading only. Never append to another note, nor to the frozen log in
   `docs/physics_notes.md`. A conserved quantity goes in the invariants table at the top of
   `docs/physics_notes.md`, with the test that checks it.
6. **Say what was measured and what was only read.**
7. **The reader never writes to the SPEC file**, and tests never write into `sample_data/`. Set
   `window.directory = str(tmp_path)` after opening a SPEC file (the `window`/`loaded` fixtures show how).
8. **Commit small and push often** to `main` (or your branch, "Where to commit"). Open a pull request only to
   merge a branch, or when asked.
9. **Explain in tooltips, not on screen** (owner, 2026-11-18). Labels, group titles and messages stay short;
   the why, the provenance of numbers and the caveats go in tooltips.
10. **Work in larger tranches, then test** (owner, 2026-11-18): write a whole feature (code, tests, docs)
    before running tests, rather than after each small edit.
11. **Leave a short trail, not bookkeeping** (owner, 2026-11-27). In the same commit as the change, write
    down what only its author knows:
    - a choice that changes an output number, however small: a row in `docs/OUTPUT_DECISIONS.md` with its
      rationale and evidence (owner, test, measurement, literature, or marked as an assumption);
    - a user-visible control: a tooltip (rule 9) and a line in `docs/MANUAL_NOTES.md` (what it does, when
      to use it, the caveat), for the Manual writing session;
    - a new or changed method: a row in `docs/COMPARISONS.md` (old vs new, data, result, evidence, how to
      regenerate);
    - a new script in `tests/tools/`: its item in `lss_toolbox/catalog.py` (the quick suite checks this).

    **Don't regenerate derived files per commit, and make no bookkeeping-only commits.** That covers
    `docs/manual/controls.md`, `docs/TOOLS.md`, `docs/gui/inventory*` and `workflows.md`, screenshots,
    committed figures and data products, and `lss_toolbox/verified.json`. They are brought up to date **before
    a release, or when someone asks** (the Manual writing session, the owner), with
    `python tests/tools/dump_tooltips.py > docs/manual/controls.md`, `python tests/tools/gui_map.py`,
    `python -m lss_toolbox --render` and `--stale` / `--audit`. Then `pytest -m release` checks them. A new
    control may go without its inventory entry until then. Don't regenerate a file just because a merge of
    `main` touched it.
12. *(Paused, `docs/rules_paused.md`.)* The best method becomes the default, after a study, tests and a
    demonstrator.
13. *(Paused, `docs/rules_paused.md`.)* Show the whole chain of data processing, explained simply.
14. **Run the suites once** (owner, 2026-11-27). **CI's run is the check of record**
    (`.github/workflows/tests.yml`: the quick suite on every pull request into `main` and every push to
    `main`, with newer pushes cancelling older runs).
    - **Locally, run only the tests for what you changed** (`pytest tests/test_<area>.py`). Don't run the
      whole quick suite yourself before a push; CI does.
    - **Merge only when CI is green on the head you merge.** A reviewer reads CI's result and doesn't rerun.
      If CI fails, fix it and push; the new push gets its own run.
    - **On the owner's Windows PC,** the quick suite has environment failures (display scaling, fonts), so a
      local run there is never the check.
    - **Slow and sweep suites run nightly on GitHub** (`.github/workflows/nightly.yml`, on `main`). A failure
      opens or updates one issue labelled `nightly`. Don't run them yourself as a routine. Run
      `-m slow -k <area>` only when you need the answer before merging (a change to real-data reduction or to
      what a dialog accepts), and say `slow: N passed on <sha>` in the pull request. Before a release, start
      the nightly workflow by hand with "release" ticked, which adds `pytest -m release`.
15. **Tasks are GitHub issues** (owner, 2026-11-27). One issue per task, labelled `task`.
    - **Claim:** add `claimed` and your lane label (`lane:main-man`, `lane:gui`, `lane:local-data`: the
      three lanes above), and comment "claimed by <session>". All sessions
      share one GitHub account, so assignees can't tell them apart. Don't take an issue that is already
      `claimed`.
    - **Report on the task's own issue**, briefly, not on #55. **Close** it with the commit or pull request
      that finished it.
    - `parked` = backlog, not worked on until unparked. `waiting-on-owner` = blocked on the owner (main man
      asks).
    - New work you find: open an issue for it rather than adding to `docs/TODO.md` (frozen) or a hand-off.
      Hand-off files hold only how a session works, not its task list.

## Things that will bite you

- The program loads `.ui` files and icons relative to the working
  directory. `tests/conftest.py` changes to the repository root; anything
  run outside pytest must do the same.
- PyQt5 **aborts the process** when a slot raises, unless `sys.excepthook`
  is replaced. The real program replaces it in `LSS_Reader.create_app`
  (log and carry on). In tests the `recorder` fixture replaces it and
  collects the exceptions; always assert `recorder.exceptions == []` in
  GUI tests, because a logged-and-survived exception is still a bug.
- Messages to the user go through `MainWindow.notify` (Messages pane and
  log, never a blocking dialog); `recorder.messages` records them. The
  remaining dialogs (file choosers, secondary windows) are modal; the
  `recorder` fixture makes them return at once. Never create a
  `MainWindow` in a test without it.
- Logs: the tests set `LSS_READER_LOG_DIR` to a temporary folder so that
  nothing is written beside sample SPEC files. Do not unset it globally.
- Selecting list rows one at a time fires the selection handler once per
  row, and the image handler re-reads every selected frame each time. Use
  `sweep._select_scans` / `sweep._select_images`, which select as one action.
- Windows are heavy (several matplotlib canvases plus images, about
  110 MB with data). `close()` + `deleteLater()` does not delete one in a
  test (no event loop runs); `conftest.free_windows` does, and runs by
  itself after every test that used Qt. Inside a loop of one test, free
  them with `sweep.dispose(window, qapp, recorder)`.
- Tests run in parallel, in separate processes and in any order: write
  only under `tmp_path`, never to fixed paths, and do not depend on what
  another test left behind.
- Some save handlers write files into the working directory even when the
  dialog is cancelled. If stray `_*.txt` files appear in the repository
  root after a sweep, delete them; do not commit them.
- NX school is one small beamtime: one detector at one setting, a few
  kinds of measurement, mostly low rates, and no known truth. A check that
  passes there may never have met the hard case. `tests/synthetic/` makes
  data with a known truth for most of what the reader reads (catalogue and
  limits: `docs/SYNTHETIC_DATA.md`):
  - a whole beamtime (`synthetic.beamtime.cached('medium')`);
  - reflectivity scans with their faults (slits, foils);
  - GID at several Qz levels;
  - burns at several fluxes;
  - XFNTR and MCA spectra for any element;
  - interleaved GID/MCA kinetics, and a run replayed live;
  - the Pilatus 1M, and PILATUS3 frames as camserver writes them.

  `tests/tools/synthetic_dataset.py` writes any of these to a folder for
  the GUI. The formats in `tests/synth.py` were reverse-engineered from the
  readers and confirmed against the real NX school SPEC header. Use them
  where they help; real data stay the check of record.
- Long work and threads (#398; the `progress-and-threads` skill has the
  details):
  - Don't call `QApplication.processEvents()` inside a loop that reads or
    reduces in the window's thread. Every timer then runs in the middle of
    it: a live update or a remake inside a frame read, and a remade burn
    went unshown under load. Step the status bar with `startProgress` /
    `stepProgress`, which only repaint it. Waits for a worker handle events
    (`waitForTask`, `gidWaitForJob`), and so does the burn test's live
    drawing (#302), on purpose.
  - Hand long core calls to a worker with `runInBackground` (or
    `waitForTask`). No Qt object may be touched inside the work.
  - Showing or hiding a widget in the status bar lays the whole window out
    again and applies its minimum height; keep such widgets at a fixed size.
  - `warnings.catch_warnings()` is not thread-safe. Results must not depend
    on the number of workers (invariant I47).
  - Many small fits go to the worker processes started with the program
    (`lss_core.procpool.ordered_map`, #424; the burn's frames, the σ_Q
    bootstrap of #411). The function
    must be module-level in a module without Qt, and its items must pickle.
    The suite runs with `LSS_READER_PROCESSES=0`; only `test_procpool.py`
    starts a pool. Results must not depend on the pool (invariant I48).
