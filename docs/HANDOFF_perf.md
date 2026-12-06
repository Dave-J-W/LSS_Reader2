# Hand-off: perf session, 2026-12-03 (kept current every turn: the owner clears this session's context often)

A cloud session. It works on two branches:
- `claude/perf-progress-threads` in this repository: this page; level with `main` when idle (after #426's merge);
- `claude/fitbench-speed` in `Dave-J-W/xrf-fitbench` (level with its `main`).

**A floater** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`):
- it has no lane and no assignments;
- it takes only tasks that are not `claimed`, and claims each first ("claimed by perf session");
- it keeps the task's lane label and comes in by pull request.

Read `AGENTS.md` first. To add progress, Cancel or threads to anything here, load the project skill
**`progress-and-threads`**.

## Done: AGENTS.md reworked, and the pre-push privacy hook (the owner, 2026-12-06: "Rework agents.md and add hook")

- In PR #481, with the two notes of the same day, for main man to merge. What changed and why:
  `docs/notes/2026-12-06-agents-md-reworked.md`. The private-data rulings and the hooks: `docs/PRIVACY.md`.
- The hook is `.githooks/push_guard.py`, tested by `tests/test_push_guard.py`. The PC sessions get it with their
  next pull, through the `core.hooksPath` they already set.

## Done: the reader's worker-process pool, #424, and its second user, #411 (PR #426, merged `cfcb62f`, 2026-12-03)

- Merged on the owner's word with CI red only on #407's three `test_fluorescence_credible` tests (machine-
  dependent, red on `main` too; main man's). Notice on #55.
- What it is: `lss_core/procpool.py` (started by `LSS_Reader.start_workers`, stopped at exit), the burn's frames
  (`burn._measure_frame`), the σ_Q bootstrap (`fresnel._edge_boot_one`, memo of 32 fits), Preferences "Fits on
  worker processes", `$LSS_READER_PROCESSES` (the suite: 0), invariant I48, the self-test line; notes
  `docs/notes/2026-12-03-worker-process-pool.md`, `2026-12-03-edge-fit-memo-and-pool.md`.
- Builds made for the owner from the branch (`build.yml` by hand): runs 47175804075 and 47177825014, Windows
  passed with "Worker processes: 2 ready …; burn S# 14 fitted on them, identical to the loop".
- **Next, if the owner wants more of it:** other loops of many small fits onto the pool (`dynamics.follow_peaks`,
  per-spectrum fits); `parallel_map(kind='process')` on the warm pool. Unclaimed speed issues: #410, #413, #414,
  #416 (#416 is a memo of the Tools import tracer, identical output: the next one, if asked).
- **How this session pushes:** batch commits and push once, then wait for CI. Every push to the PR's branch
  cancels its previous run (`docs/notes/2026-12-03-pr-ci-does-not-cancel-main.md`).

## Tonight: fitbench's scope, the recommender's weak spots (the owner, 2026-12-03, evening)

- **The owner's direction** (recorded in fitbench, `docs/notes/2026-12-03-owner-fitbench-origin-of-reader-options.md`):
  "This repo should be where all options used in reader originate. If reader's method is unique enough to stand on
  its own in its current form then it can be brought into fitbench and fully tested ... reader's fitting algorithms
  should be examined again for fitbench. Close the recommender's weak spots ... gidder can run the grid on [more
  real data] this weekend."
- **[xrf-fitbench#18](https://github.com/Dave-J-W/xrf-fitbench/pull/18), merged `f7c5b91`** (CI green; branch
  `claude/fitbench-weak-spots`). Held out: XFNTR worst point 7th → 2nd of 17; detection on real blanks power
  0.055 → 0.58, bare-blank threshold 96.7 → 24.1 photons (17th → 7th):
  - the rule table: the detection limit ranked by its power at the empirical 5 % threshold (Neyman-Pearson), with
    an error scale from the empirical threshold; ties on every score by the worst condition (minimax). Detection
    and XFNTR now choose the template fit with the blank smoothed; `docs/notes/2026-12-03-recommender-weak-spots.md`;
  - the bench's recommender re-run on the held-out half (its rows only, merged into the committed folders);
  - the reader examined again: `docs/notes/2026-12-03-reader-re-examined.md`; the sync and the reader brought in as
    it is (it no longer refuses since #407): **xrf-fitbench#17**, the next piece of work, with the weekend's grid.
    Measured on #17: the reader's current code ends the reader's option's refusals and fixes the hard trend's rate
    (0.78 → 0.032); the smooth trend (0.61) and the weak XFNTR curve (0.91) stay wrong in the option alone (likely
    the credibility check's fallback at the detector's width; read, not measured).
- **Notices:** #55 (gidder, main man) before starting.
- **#450** (2026-12-04, the owner: testing gidder can do with local data, 2 h, ~20 cores): four checks with scripts
  in its comments, tested here on public data:
  - A: the SPEC reader on every real SPEC file;
  - B: #18's table on the private blank set;
  - C: the reader before and after #407 on it;
  - D: the burn pool on real burns.

  Read gidder's summaries there and act on any difference.

## Done on the owner's schedule (2026-12-03, from 5:35 pm Central: "Schedule 414 and 436 for 535pm")

- **#414 part 1** ([PR #442](https://github.com/Dave-J-W/LSS_Reader2/pull/442), merged `63d9f4c`, CI green): the
  SPEC reader 1.5–1.6× faster, `Data` and `Par` identical bit for bit; `docs/notes/2026-12-03-spec-parse-faster.md`.
- **#436** ([PR #444](https://github.com/Dave-J-W/LSS_Reader2/pull/444), merged `b004599`, CI green): a staleness pass runs its items side by
  side (`staleness.product_statuses`), git asked once per root, one lock for the warnings filters; all 111 items
  identical, 12.9 → 10.3 s. One log over every item's files would answer otherwise (git simplifies an item's
  history by its own files): `docs/notes/2026-12-03-tools-stale-pass.md`. The Python side is #443 (unclaimed, low).
- **#414 part 2** ([PR #445](https://github.com/Dave-J-W/LSS_Reader2/pull/445), merged `262eb0b`; #414 closed):
  `Experiment.refreshed()` (only what the file gained is read; a new object) and the window's one
  `specExperiment()` for the timeline, the burn path and remakes; 5,000 scans 1.53 → 0.18 s per refresh; identical
  at every cut of 15 files; invariant I49; `docs/notes/2026-12-03-one-reading-per-window.md`.
  - Merged on the owner's word ("You may merge if it won't make conflict") with CI red twice, only from a segfault
    in a BLAS product in `test_mca_checks.py` (`lss_core/mca_checks.py:214`) on AMD EPYC 9V74 / 9V45 runners
    under CI's `OPENBLAS_CORETYPE=Haswell` pin. Told main man on #55; a PC session is probing the pin on its own
    branch (`claude/local-data-pin-zen4-probe`). `main`'s CI may go red on such runners until the pin is guarded.

## Done: one system in two repositories (the owner, 2026-12-04; #451 merged `3949c3d`)

- **The owner:** "Keep things consistent between fitbench and reader, it's really one system in two repos."
- **In fitbench, [xrf-fitbench#19](https://github.com/Dave-J-W/xrf-fitbench/pull/19), merged `ad0c255`** (CI
  green):
  - each table fallback carries its own error scale (`fallback_scales`);
  - the reader's copy of the table is rebuilt from `rules.json`, and tests hold the two equal;
  - the held-out recommender rows were run again, the bench's and the reader's option;
  - note: `docs/notes/2026-12-04-one-system-fallback-scales.md`.
- **Here, [#451](https://github.com/Dave-J-W/LSS_Reader2/pull/451), merged `3949c3d`** (CI green; merged once
  `main`'s own run had finished): `python tests/tools/sync_fitcore.py <xrf-fitbench> --rev ad0c255`, with:
  - the `OUTPUT_DECISIONS` row: one single-spectrum cell, ×1 → ×1.5;
  - invariant I50;
  - `test_the_lookup_is_the_benchs` run on the shipped copy (the frozen bench holds the table of 2026-11-30);
  - note: `docs/notes/2026-12-04-one-system-fitbench-reader.md`.
  - Announced on #447, whose step 2 (main man) removes the frozen copy.

## Next (ranked)

0. **Handed to the other sessions on 2026-12-04, as of 2026-12-06** (the owner asked whether #455 was finished;
   `docs/notes/2026-12-06-455-finished.md`). None is this session's unless the owner asks:
   - **reader side, all done:**
     - #452 and #453 (main man);
     - #454's two nightly failures, fixed by main man (450c2c5, 4310422) and confirmed by the nightly of 2026-12-06.
       The sweep's failure came from the suite's workers sharing one workbook, not from #414 part 2;
     - #441, closed by the owner's decision (xrf-fitbench#29);
   - **fitbench, open:**
     - **xrf-fitbench#20 and #21 not started** (power on the private blanks; what to use with no partner blank);
     - #15 mostly done by xrf-fitbench#32;
     - #22 split by the owner into #37 (backlog) and #38 (an explainer).

   **xrf-fitbench#15** (the supervisor's call; what it takes for "one system" is on #15, 2026-12-04: the mirrors'
   rows on fitcore, the table rebuilt, both recommenders' held-out rows, one sync): since **#16 (fitcore, merged `38b71e3` on the owner's "Merge 16
   without squash", checked first on `main` with #18: 1,064 passed)** the reader's fit code is mastered in fitbench
   (`fitcore/`; the owner, 2026-12-04: "vendor peak fitting algorithms from fitbench"; the reader's side is
   LSS_Reader2#447). #15 brings the bench's mirrors of the reader's fit up to date and reruns the pages. #17 was
   closed into it, with its measurements. (The reader's copy of the table is brought up to #18's by the work
   above.)
1. **#443:** the Python side of the Tools staleness pass (fingerprints 4.5 s, tracer 2.3 s); low. It is the
   only item here still unclaimed (2026-12-06).
2. **Taken or closed since:**
   - #413 (the git memo; the workbook rewritten whole on every auto-save) is `claimed` (`lane:local-data`,
     `waiting-on-owner`);
   - fitbench #6 and #8 were closed by main man on 2026-12-05 (the owner: close the finished ones);
   - #407 is closed (main man: CI's kernels pinned, `c80b85e`; the fit made robust, `fefdc7c`).

## Done after the pool (2026-12-03, the owner: "Continue"; fitbench resumed by the owner's word)

- **The reader, #416** ([PR #437](https://github.com/Dave-J-W/LSS_Reader2/pull/437), merged `009599a`, with CI red
  only on #407's three by the owner's word): `lss_toolbox.introspect` parses each file once per version; the
  lists are identical; the slowest test went from 72.8 s to 10.4 s. The git half is **#436** (unclaimed).
- **fitbench, item 1** ([xrf-fitbench#11](https://github.com/Dave-J-W/xrf-fitbench/pull/11), merged `dd78ce5`):
  - the runner's own work is ~2 s over 27 runs (nothing to take);
  - the pages make the grid's rows and each condition's levels once: the same pages, 12–33 % faster.
- **fitbench, item 2, #5 (series priors)**
  ([xrf-fitbench#12](https://github.com/Dave-J-W/xrf-fitbench/pull/12), merged `d49945b`; #5 shows as merged):
  - what blocked it was only the conflicts (`docs/notes/2026-12-03-what-blocks-fitbench-5.md`);
  - each conflict was resolved as a union of both sides' entries;
  - one test's setup changed: the private-set check drops `series_priors` too, which covers the template
    background;
  - review 2 is in the backlog as [xrf-fitbench#13](https://github.com/Dave-J-W/xrf-fitbench/issues/13).
- fitbench's branches: `claude/fitbench-speed` is level with its `main` (`d49945b`). `claude/fitbench-merge-5` is
  merged and cannot be deleted from here.
- **Left in fitbench (#6, #8):**
  - the EXAFS fixtures, 146–161 s of the quick suite with the engines installed;
  - the blanks tables read at every `BlankCond` (~0.5 s a page; an engine change).

## Earlier: fitbench (the owner, 2026-12-03: "Do all you can in fitbench"; "you can merge fitbench and please do")

- **Where:** `Dave-J-W/xrf-fitbench`, cloned at `/home/user/xrf-fitbench`. In a new container, attach it with
  `add_repo` (push access) and clone it.
- **This session may merge in fitbench** (the owner, 2026-12-03). It merges by REST:
  `gh api -X PUT …/pulls/N/merge -f merge_method=merge -f sha=<the full 40-character head sha>`.
  - Before merging, read the PR's base (`.base.ref`): a stacked PR is based on its parent's branch, not on `main`.
    #3 was based on `private-blanks`, so its button merged into that branch (its content was already in `main`).
  - Branches cannot be deleted through this session's proxy, by git or by the API: leave merged branches.
- **State (2026-12-03):** fitbench's `main` is `b6abcc5`, CI `quick` (#1, on GitHub's hosted runner) is green.
  - Merged: **#9** (this session's speed work, `ff290ee`), **#1** (CI and the full runner), and **#2, #3, #4** through
    the integration PR **#10** (`b6abcc5`). It carried the fixes the merges needed:
    - `.gitignore` keeps both PRs' lines;
    - `catalog.md` and `gaps.csv` were made again by `python -m fitbench render`;
    - two `test_xrf_blank_set` path tests take `private\blanks` as private only where a backslash separates (they
      failed on Linux CI);
    - `GAP_ROWS, NEVER_TESTED = 373, 46` in `tests/test_fitbench.py`.
  - The quick suite on it here: 902 passed, the 3 expected failures below.
  - **Open: #5** (series priors, head `f230c48`): see "Paused" above.
  - Branches: `claude/fitbench-speed` is level with `main` on GitHub (locally one paused commit ahead, above).
    `claude/fitbench-merge-2-4` is merged and could not be deleted.
- **This session's speed work (#9; fitbench #7 closed, #6 and #8 open with what is left):**
  - PyXRF's shared series-sum fit (`xrf_shootout.sk_sum_fit`);
  - the synthetic response's banded Gaussians and one-branch tail (`synthetic/mca.py`);
  - Larch's `material_mu` memo (`xrf_shootout.larch_keep_mu`);
  - `scripts/same_numbers.py`. Measured with it: 24,012 arrays, none different; the generators 1.92×, 13
    methods 1.83×.
- **What is left in fitbench, and why it waits:**
  - The EXAFS scatter is still built once per worker: ~20 s a target, 1–3 % of an EXAFS run.
  - Submitting the slow family first would reorder the rows the scores are averaged over, so last digits could
    move.
  - A calibration cache would save about 1–2 % of a run.
  - The other methods are cheap: template 2–3 ms a spectrum, Bayes 38, recommender 11–39, XeRay 14, PyMca 26–32.
    PyXRF's and Larch's remaining time is their fits themselves.
  - Next, if the owner wants more:
    - merge #5 once its author has merged `main` and its review is done;
    - look for repeated work in the runner (`fitbench/runner.py`, `paired.py`) and the pages (`render`).
- **How fitbench work is checked:**
  - **Same numbers:** `scripts/same_numbers.py` (in fitbench's `main`):
    - `dump` a worktree of `main` (`git -C /home/user/xrf-fitbench worktree add /home/user/fb-main origin/main`;
      that worktree exists here; move it first with `git -C /home/user/fb-main checkout --detach origin/main`) with
      `--root`, and the branch without it, both with `--methods …`;
    - then `compare`, which exits 1 on any difference.
    - Then run the new tests and fitbench's quick suite (`pytest tests -q -n 4`) in the fitting environment.
  - **Expected failures:** three `test_xrf_tune_knobs.py::test_the_default_ids_give_the_estimates_of_before`
    cases fail on `main` too here. The libraries are the owner's versions (the baselines' fingerprint), but the
    owner runs Windows 11; their values are matched to 1e-9.
  - **Before pushing to a PR:** dry-run merges of the open branches onto the branch, rechecked after every commit.
  - **CI:** fitbench runs `quick` on every PR and push since #1; wait for it as here (check-runs by REST).
- **The fitting environment:**
  - It is `/tmp/claude-0/-home-user-lss-reader2/c598d78f-b74e-43da-9fc6-9196c096829b/scratchpad/fbenv`, in the
    first scratchpad of this container, kept apart from the reader's packages.
  - To make it again:

        uv venv <scratch>/fbenv --python 3.12
        uv pip install --python <scratch>/fbenv/bin/python numpy scipy matplotlib pytest pytest-xdist lmfit \
            xraylib PyMca5 scikit-beam xraylarch "six>=1.16"

  - scikit-beam needs `six` 1.16 or later: an old `six` has no `six.moves` on Python 3.12.
  - Run with `PYTHONWARNINGS=ignore`.
  - Engine timings here are slower than the owner's (other library versions): compare before and after on the
    same machine only.

## Done

- **#398** (PR #402, `87fd16d`; docs in PR #405, `f0a8ebd`): percent complete and Cancel in the status bar, frames
  read ahead on threads, the GID patch 1.6–2.7× faster, the burn and MCA fits 1.3–1.5× faster, a synthetic
  beamtime. No output number changed (I47). Notes: `docs/notes/2026-12-03-speed-progress-threads.md`,
  `2026-12-03-compiled-code-and-processes.md`, `2026-12-03-loading-windows-kept.md`.
- **The speed survey, #406** (PR #418, `4a30d43`): `docs/notes/2026-12-03-speed-survey.md`;
  `tests/tools/speed_survey.py`.
  - Its issues in this repository are not this session's:
    - #410, #411, #413, #414 and #416 belong to gidder (`lane:local-data`); gidder did #412;
    - #415 belongs to the GUI manager;
    - #417 belongs to main man, who moved the frozen fitbench tests to the nightly run.
  - The owner's decisions are on #410 (the shape fit only for alignment and slit scans) and #413 (a new workbook
    layout, with conditions).
- **Offered to the owner, not started:** a pool of worker processes started at launch (measured 3.8×, identical
  numbers; `tests/tools/bench_pool_vs_threads.py`).

## How this session works

- **Commits:** small, staged by name. Merge `origin/main` before every push.
- **This page:** brought up to date and pushed to `claude/perf-progress-threads` at the end of every turn. It
  reaches `main` with the next pull request.
- **Pull requests here:** by REST (`gh api …/pulls`; GraphQL is refused). Main man merges with a merge commit once
  CI's `quick` is green on the head. In fitbench, by REST as well.
- **Before merging into `main`:** no `main` run in progress (a merge's own run would cancel it), and nothing a
  session is changing touched (`docs/notes/2026-12-03-merging-while-ci-runs-elsewhere.md`).
- **Local tests:** the files of the area changed; CI is the check of record here.
- **Before and after (the reader):** `python tests/tools/bench_compare.py --before <a worktree of the old commit>`;
  where the time goes: `python tests/tools/speed_survey.py core|window [--profile]`.
- **Notices:** a short comment on issue #55 (`perf session → …:`) when other sessions must know. Report on the
  task's own issue.
