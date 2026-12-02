# Hand-off: main man (the orchestrator), 2026-12-02 evening, for a main man on the owner's PC

Up to now main man ran in the cloud. **The next one runs locally, on the owner's Windows PC.** This page covers
what changes with that move, and what is open, in order. Read `AGENTS.md` first (the rules, the sessions, "Where
to commit"). The task list is the GitHub issues labelled `task` (rule 15); this page only points at them. The
cloud versions of this page are in git history (`git log -p docs/HANDOFF_main_man.md`).

`main` was at e9c5bc5 when this was written.

## How you commit: straight to `main` (the owner's ruling, 2026-12-02)

The owner, answering this page's first draft: "I'd prefer that the pc agents push to main provided merge
conflicts won't increase. I want to reduce the overhead of the PR diffs looking for private data, instead doing
that less frequently." AGENTS.md "Where to commit" has the rule; note
`docs/notes/2026-12-02-pc-sessions-push-to-main.md`. In short:
- **Push to `main`**, small and often:
  - `git pull --rebase origin main` before work and before every push;
  - never force-push;
  - numbered rows (C-numbers, DATA_NEEDS rows, invariants) take their number after the pull;
  - if your push turns CI red, fix or revert at once.
- **Enable the privacy guard once in this clone:** `git config core.hooksPath .githooks`. It refuses private
  folders, raw detector data and SPEC files outside `sample_data/NX_school/` and
  `sample_data/pilatus1m_released/`. It can't judge a number or a figure: that's the audit.
- **The periodic privacy audit is yours:** weekly, before every tag, and when the owner asks.
  - Read every file in `git diff --stat <last audited> origin/main`, with the `review-local-data-pr` checklist.
  - Add a line to `docs/privacy_audit.md`; the baseline is e9c5bc5.
  - A finding goes to the owner at once: the repository is public, and taking something out of history is the
    owner's call.
- **Tell the other PC sessions** (GID guy, reffer, gidder), on their issues or #55: push to `main` now, enable
  the guard, no new `claude/local-data-*` PRs.
- **Cloud sessions** (GUI manager, questor, Manual writing) keep their pull-request flow; they can't push to
  `main`.

## The first fifteen minutes

1. **Identity and credentials.** The owner's skill `github-access-dave-j-w` (an Anthropic skill on this
   account) says how this account reaches GitHub from each of the owner's two Windows desktops. They have
   different credential paths and clone locations, and there is a commit-identity rule that must never be
   broken. Read it before the first push.
2. **Catch up:**
   - `git fetch origin`, then `git log -1 --oneline origin/main`;
   - `git status`: anything there that isn't yours belongs to a data session sharing the clone. Leave it alone.
3. **The watches are paused** (owner, 2026-12-02: "pause your watches until further notice"). Don't arm
   `issue-watch` until the owner says so. On the PC, GID guy (or reffer) runs the lane watch for
   `lane:local-data`. Read the open issues and PRs by hand when a turn starts:
   `gh api "repos/Dave-J-W/LSS_Reader2/pulls?state=open"`.
4. **Skills to read:**
   - `review-local-data-pr`: your main job, see the queue below;
   - `merge-to-main`;
   - `cloud-task-flow`: written for the cloud, but its claim, close and CI parts hold here;
   - `fit-statistics-pitfalls`: before trusting any fit, interval or verdict;
   - `private-data-handoff`, `tools-freshness` (at a release), `issue-watch` (when un-paused).
5. **The private addendum** (the owner's private XFNTR check, two studies' scripts and results) lived in the
   cloud session's scratchpad, which dies with it. The owner got a copy in chat on 2026-12-02. If it is
   wanted, the owner puts it somewhere private on the PC, **never in the repository**, not even reduced
   (owner, 2026-12-01). Nothing on this page depends on it.

## What changes on the PC (cloud → local)

| | Cloud main man | You, on the owner's PC |
|---|---|---|
| Commits | a branch, a PR per piece of work | **straight to `main`** with `pull --rebase` (above) |
| Private data | none | `sample_data/bu/`, `sample_data/private/` and more are **right there**. The guard (above), `git status` before every commit, files staged by name, never `git add -A` or `git add .`. Tools' "All sample data" variations and some tests read private sets when present: fine to run, never commit their output |
| GitHub | REST only (`gh api`) | full `gh` should work: `gh pr checks N`, `gh pr merge N --merge --match-head-commit <sha>`. Still merge only when CI is green on the head you merge |
| Tests | Linux, fast | **The quick suite has environment failures on this PC** (display scaling, fonts; rule 14): your local run is never the check, CI's is. Use `pytest -n 4`. Run only the tests for what you changed |
| Shell | bash | PowerShell probably. `$env:QT_QPA_PLATFORM='offscreen'` before headless window tests; quote paths with spaces; mind OneDrive-backed folders (the GitHub skill covers their git quirks) |
| Packaged build | Linux only, from source | **you can build and click the real Windows program**: the open check of #383, task 1 below |
| Papers | arxiv was refused | the owner's headless-Edge web skill (`web-access-real-browser`) works here for journal pages |
| Privacy | a review of every data PR | **a periodic audit of `main`** (above); you can check a data session's derived numbers against the private originals. Still publish only what the owner's rules allow (AGENTS.md's `sample_data/private/` row) |

## Open work, in priority order

1. **Windows check of the Tools packaging** (#383 is closed by #385; its open point is Windows).
   - What #385 did:
     - the downloaded program runs the Tools demonstrators through itself (`LSS_Reader --run-tool`,
       `lss_toolbox.runtool`);
     - it ships `sample_data/NX_school` and `sample_data/pilatus1m_released`;
     - the build's `--self-test` now runs two tools.
   - Proven so far, on Linux only: the frozen build's self-test passed, and tools ran through it (note
     `docs/notes/2026-12-02-tools-in-the-packaged-build.md`).
   - **Unknown:** whether the windowed Windows build (no console) hands a tool's printed output to the Tools
     window. `runtool.streams()` reopens the pipes when `sys.stdout` is None. Spawned worker processes are the
     other Windows-only path.
   - Do:

         pip install -r packaging/requirements-build.txt
         pyinstaller --noconfirm packaging/lss_reader.spec
         $env:LSS_SELFTEST_REPORT="$PWD\selftest.txt"
         .\dist\LSS_Reader\LSS_Reader.exe --self-test sample_data\NX_school\2026sep\20260923 tests\reference\legacy_export\nx_scans_6-9
         Get-Content selftest.txt      # want "Tools: monitor_witness.py ran", "Tools: mca_fit_demo.py ran", "self-test passed"

     Then start the exe and open Tools → Fluorescence → "MCA fit demo". Press Run: the log should stream, and
     the figures should appear on the right.
   - Also try one SPEC-file item (Burn tests → burn figures) and `monitor_distribution` with a folder.
   - Record the result in `docs/PACKAGING.md` "Measured". If output doesn't stream, the fix is in
     `lss_toolbox/runtool.py`.
   - Size, measured on Linux: 676 MB against 544 MB for `main`; 106 MB of it is the sample data.
2. **The last review queue: nine data PRs** from before the push-to-main ruling. Eight have green CI, none
   reviewed yet; #293 fails CI.
   - Use `review-local-data-pr`: privacy first, then the science, then merge pinned to the head CI tested
     (`gh pr merge N --merge --match-head-commit <sha>`).
   - On the PC you can check their numbers. After these, no new ones.

   | PR | From | What | Watch for |
   |---|---|---|---|
   | #371 | data session | six real scatter blanks at 7.24–20.25 keV (`tests/reference/mca_scatter_new_energies/`) | **Confirm the release with the owner directly** before merging (#335's lesson: a data agent's word that the owner released something isn't the owner's word). If released, they are the first test of #364's escape gate outside 6.1–10 keV |
   | #367 | data session | F42's absolute Qz route on private height scans (#148), one note | derived numbers only; sh-scan ROI data are unrestricted, images not |
   | #363 | data session | `lss_core.exafs`: I0, IF, mu for Athena/Larch (#150), 21 files | a code PR: review it as code (tests, OUTPUT_DECISIONS, MANUAL_NOTES for any control) |
   | #362 | data session | reductus vs the reader on NX 6–9 (#278) | public data; agreement to rounding, overlaps 0.1–0.7 % |
   | #360 | data session | F53 Sources: a scan with both Pilatus and Vortex (#147) | `Scan.detector` unchanged, so no window change |
   | #359 | data session | Mantid's normalisation vs the reader (#282), reading only | a note |
   | #358 | data session | Qc and β vs the SLD calculators (#283) | a note |
   | #324 | gidder | fitbench phase 7: the split into `xrf-fitbench` | my review on the PR listed blockers: the DATA_NEEDS row clash (the water sweep should become row 27) and a failing toolbox test (`exafs_range*.png`). CI is green now, so recheck both, then merge. **It contains #293**, which fails CI and conflicts: close #293 when #324 merges |
   | #293 | gidder | experiment-design studies (#276) | superseded by #324 |
3. **MCA line fitting, the 2.1 candidate** (the owner, 2026-12-02: "a robust MCA fitting candidate for 2.1").
   - **Done (#364, C92):** `fit_line_series(strip_escapes='auto')` fits the Si escape on the series' sum where
     it matters, and gives 95 % Feldman–Cousins limits wherever no number is given (`line_limits`,
     `_flu_limits.txt`).
     - On the 6.1 keV public blanks Ti K goes from a mean |pull| of 3.22 to 0.41, and the limits' coverage from
       0.60 to 0.96.
     - At 9.2 and 10 keV nothing changes.
     - Note: `docs/notes/2026-12-02-escape-fit-and-limits.md`.
   - **The owner's decisions, 2026-12-02** (`docs/notes/2026-12-02-fit-lines-never-refuse.md`):
     - Fit lines **always gives a number, flagged**;
     - **gidder benches, then a PR**;
     - **the escape default ('auto' or the strip) is decided after benching**: "How does it work on 10 keV?".
   - **gidder's `reader_ladder` is ON HOLD** (#357, comments of 2026-12-02 16:40–18:41).
     - Two reviews of its own study found the case for "fixed width beats free" circular: the bench injects
       lines with the same detector model.
     - The small pulls of the revised default (`free=guard/prop=1/shift=scale`) partly come from inflated
       errors: weak lines on the measured scatter read several times the truth.
     - Don't adopt either default until gidder's corrected bench and PR arrive. Review that PR with
       `fit-statistics-pitfalls` open: coverage on many series, not pulls alone; truth independent of the model.
   - **#365 (mine):** La L reads +22 to +44 % high at strong lines on the broad 6.1 keV blank. The strip has it
     too, so it isn't the escape alone.
   - **#366 (GUI):** show the limits and the escape option in the Fit lines window.
   - **#352 (mine):** PyMca's series mode fails through the critical angle (XFNTR). Wanted: refuse or warn, a
     synthetic XFNTR-like test, and the constant factor of 'each' mode explained.
4. **The Tools window's GUI side, #384 (GUI manager).**
   - It covers a "Shipped sample / SPEC file… / Archive folder…" row built on `lss_toolbox.sources`, a simpler
     page in the packaged build, and run times shown before Run.
   - Main man's part: five items run past 5 minutes at their window defaults (`qoff_study`,
     `patch_demo_figures`, `excess_remedy_study`, `roi_bad_pixel_study`, `xrf_models_scatter`). Add a quick-look
     variation where the GUI manager asks for one on #384.
5. **Release 2.1:**
   - The tag is the owner's call (`docs/notes/2026-12-01-release-21-tag-on-hold.md`).
   - Release run 4 was green on 51d69c2, but `main` has moved since (#364, #385, the data PRs). Before a tag:
     - bring generated files current (rule 11: `dump_tooltips`, `gui_map.py`, `python -m lss_toolbox --render`
       / `--stale`);
     - start the nightly by hand with "release" ticked;
     - run the build workflow, whose self-test now covers the Tools.
   - Then turn `docs/release_notes/2.1-draft.md` into the release text with the owner.
6. **Umbrellas and parked, mine:**
   - #143 (paused with rule 12);
   - #147 (Stage 4; #360 is part);
   - #148 (Stage 5; #367 is part);
   - #150 (parked; #363 is part);
   - #281 (**HELD** by the owner);
   - #332 (parked).
   - #278, #282 and #283 close with #362, #359 and #358.
7. **Untriaged:** #381 (an sh scan before a series isn't listed as an alignment scan; a note merged as #382)
   has no lane. It is window and series code: the GUI manager's or yours, so ask.

## The owner's standing rulings (beyond AGENTS.md)

- **Privacy (2026-12-02):** the PC sessions push to `main`; main man audits `main` periodically
  (`docs/privacy_audit.md`) instead of reviewing each data PR. I ask the owner only when something private or
  doubtful shows up. **Never merge `claude/local-data-mca-encrypted`.** `MCA_KEY` must
  never be pasted into chat or written to a file in the repository.
- **A data agent's report that the owner released something is confirmed with the owner directly** before
  acting on it. reffer's rulings on *public* data stand as the owner's word (2026-11-26).
- **Pilatus 1M:** three pre-2019 frames are public (`sample_data/pilatus1m_released/`); **1M frames of 2019
  or later stay private** (owner, 2026-12-01).
- **The private XFNTR files the owner gave in chat (2026-12-01):** "don't put it in the repo in any form, not
  even reduced". No numbers, no element, no file names, no dates. Issues written from them (#351, #352) stay
  generic.
- **#281 (a worked refnx fit): HOLD** until the owner says.
- **Rules 12 and 13 are paused.** tools man is retired: give it no work. Main man runs the build workflow.
- **Figures that differ only on GitHub's runner** are remade there by the "figures on the runner" workflow,
  whose PR from `claude/figures-on-runner` I merge once its quick run is green. Never loosen a release test
  instead.
- **2026-12-01 decisions** (#308, `docs/notes/2026-12-01-*.md`):
  - dλ/λ is 1.4e-4 FWHM;
  - a single spectrum's width is the detector's;
  - the recommender stays off;
  - scripts' Monc gain follows the window;
  - the GID joint join stays an option;
  - the guard stays at p 0.3;
  - the covariance box is on by default;
  - there is an every-point export option.
- **2026-12-02:**
  - Fit lines never refuses: a number, flagged;
  - gidder benches, then a PR;
  - the escape default comes after benching;
  - the Tools work in the downloaded program on shipped sample data, and the user can pick a SPEC file or an
    archive folder (#383, #384);
  - watches paused;
  - the PC sessions push to `main`, and privacy is a periodic audit (above).

## The sessions (2026-12-02)

| Session | Where | Lane | State |
|---|---|---|---|
| main man | **owner's PC from now on** (the cloud one was `claude/exciting-wozniak-cinzva`) | `lane:main-man` | this page |
| GUI manager | cloud, `claude/funny-noether-09opxa` | `lane:gui` | merges its own PRs; has #384, #366, #347, #344, #340, #341, #149 |
| questor | cloud, `claude/youthful-wozniak-7mq81g` | `lane:questor` | records the owner's answers as notes (#382 was the last) |
| Manual writing | cloud | `lane:manual` | #310; the Tools chapter changes with #384 |
| gidder | owner's PC | `lane:local-data` | fitbench (#357, #324); on hold as above |
| reffer, GID guy | owner's PC, push to `main` (was `claude/local-data-*`) | `lane:local-data` | hand-off 12 (#330), #315; GID guy runs the lane watch |
| tools man | retired | | |

## Finished on 2026-12-02 (all on main)

- #356: the cloud hand-off.
- #364: the escape fit and the 95 % limits (#261 closed).
- #370: the owner's Fit lines decisions.
- #385: the Tools in the packaged build (#383 closed), with two items that wrote into `docs/` fixed.
- Reviewed but not merged: #293 and #324.

## Gotchas learned the hard way

- **Test a data PR in a worktree** merged with today's `main` (`git worktree add --detach <scratch>\wtN
  origin/<branch>`), never by switching the shared checkout. On the PC the shared checkout may hold a data
  session's work in progress. Remove the worktree after.
- **Review the science, not only the privacy** (#96/C63). And see #335 for releases.
- **CI before merge, pinned to the sha.** A 405 means `main` moved: merge `main`, push, wait again.
- **COMPARISONS and DATA_NEEDS numbers clash** when two sessions add rows at once. Take the next free number on
  `main` at merge time (C92 is the latest of mine).
- **Strict xfails:** remove the marker in the same commit as the fix (rule 2). Change "as coded" numbers only
  deliberately, with an OUTPUT_DECISIONS row.
- **A tool run from the window must write only into its run folder** (`{out}`); `test_toolbox_package.py`
  checks the defaults. In the packaged build the program's folder (`_internal`, the tools' `ROOT`) may be
  read-only.
- **Smoke-run the Tools** when changing them: every item at its window defaults through
  `lss_toolbox.runner.run_item`, with `LSS_READER_TOOLS_DIR` pointed at a scratch folder, a few at a time with
  a timeout. Then `git status`: anything modified under `docs/` is a bug.
- **Scripted multi-line edits can eat a function.** On 2026-12-02 a replace-between-markers edit cut
  `runner.environment()` out unseen. Read `git diff` before committing.
- **The release suite** (`pytest -m release`) checks `docs/TOOLS.md`, the GUI map and the runner-made burn
  figures. Regenerate the derived files only before a release (rule 11).
- **NumPy 2:** `np.trapezoid`, not `np.trapz`. **Seed Monte Carlo by value**, not by position.
- **Dante MCA files:** `#@CALIB` in eV, channels from 0, and a wrong `#@CHANN 1000` (blocks hold 4096). The
  core handles all three since #350.
- **Long jobs:** run them in the background with an exit marker in the log. The quick suite's slowest single
  tests should stay under ~15 s.
- **The owner's PC fails a few quick tests on clean `main`** (environment). Never "fix" those by loosening a
  test. If one starts failing on CI too, it's real.
