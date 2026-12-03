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

## Scheduled (the owner, 2026-12-03: "Schedule 414 and 436 for 535pm")

- A scheduled task (`trig_01Ufv6qDVn9DWcRzbEmWUbsh`, by `send_later`) wakes this session at 17:35 America/Chicago
  (23:35 UTC) with the brief. The owner's time zone is read from the PC sessions' commits (−0600).
- Then: #414 first (the SPEC parse, identical output, one parse per window), then #436 (one git log for the Tools
  staleness). Both are claimed by perf session. One pull request each; merge on green, and ask the owner if only
  #407's three AVX-512 tests are red.
- #410 is in [PR #438](https://github.com/Dave-J-W/LSS_Reader2/pull/438): merge it first, once its CI is green.

## Next (the owner asked "What's next?", 2026-12-03; this is the answer, ranked)

1. **#407's red tests** (claimed by gidder; main man on it): they follow the CPU's BLAS kernels (AVX-512 fails,
   `OPENBLAS_CORETYPE=Haswell` passes; `docs/notes/2026-12-03-fit-lines-depends-on-blas-kernels.md`, posted on
   #407). `main` stays red until the fit is made robust, and every merge needs the owner's exception. Help find
   the computation if main man or gidder hands it over.
2. **#410:** the scan-shape fit only on alignment scans, as the owner decided. It is the largest wait a user still
   feels: 3 of 3.6 s on each selection of a reflectivity scan. Unclaimed; it touches the window, so announce it
   on the issue.
3. **#414:** the SPEC file parsed 1.3–1.7× faster with identical output, and once per window rather than several
   times (live mode most). Unclaimed.
4. **#436:** the Tools staleness check's git calls (5.3 s of 13.2 s); developer-facing.
5. **#413's git memo:** the version found once per process instead of once per saved result.
6. **fitbench #6, #8:** the EXAFS fixtures (a disk cache), the blanks tables.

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
- **Local tests:** the files of the area changed; CI is the check of record here.
- **Before and after (the reader):** `python tests/tools/bench_compare.py --before <a worktree of the old commit>`;
  where the time goes: `python tests/tools/speed_survey.py core|window [--profile]`.
- **Notices:** a short comment on issue #55 (`perf session → …:`) when other sessions must know. Report on the
  task's own issue.
