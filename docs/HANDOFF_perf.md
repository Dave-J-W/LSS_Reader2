# Hand-off: perf session, 2026-12-03 (kept current every turn: the owner clears this session's context often)

A cloud session. It works on two branches:
- `claude/perf-progress-threads` in this repository: this page and #424 (PR #426); level with `main` when idle;
- `claude/fitbench-speed` in `Dave-J-W/xrf-fitbench` (level with its `main` on GitHub; paused).

**A floater** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`):
- it has no lane and no assignments;
- it takes only tasks that are not `claimed`, and claims each first ("claimed by perf session");
- it keeps the task's lane label and comes in by pull request.

Read `AGENTS.md` first. To add progress, Cancel or threads to anything here, load the project skill
**`progress-and-threads`**.

## Now: the reader's worker-process pool, #424, and its second user, #411 (the owner, 2026-12-03: "prioritize reader's pool improvement? I'd like to test that out with a build soon")

- **Pull request [#426](https://github.com/Dave-J-W/LSS_Reader2/pull/426)** (`claude/perf-progress-threads`), two
  issues, one commit each, no number changed (I48):
  - **#424:** `lss_core/procpool.py`, the burn's frames on it (`burn._measure_frame`), the start at launch
    (`LSS_Reader.start_workers`), the Preferences checkbox "Fits on worker processes", the self-test line; note
    `docs/notes/2026-12-03-worker-process-pool.md`.
  - **#411:** `fresnel.fit_edge_resolution` kept per curve (32), its 100 replicates on the pool; note
    `docs/notes/2026-12-03-edge-fit-memo-and-pool.md` (the survey's "save calls it twice" corrected: two curves).
  - Main man (paused) merges, or the owner, or this session if the owner says so.
- **Builds for the owner (`build.yml`, workflow_dispatch on the branch):**
  - [run 47175804075](https://github.com/Dave-J-W/LSS_Reader2/actions/runs/47175804075) (`e1c022e`, #424 only):
    Windows passed, its self-test "Worker processes: 2 ready (started in 0.7 s); burn S# 14 fitted on them,
    identical to the loop"; artifact `LSS_Reader-Windows`.
  - A second run on the head with #411 was started after it (see the PR).
- **Next, if the owner wants more of it:** other loops of many small fits onto the pool (`dynamics.follow_peaks`,
  the per-spectrum fits); `parallel_map(kind='process')` could use the warm pool. The other speed issues of the
  survey are unclaimed (#410, #413, #414, #416).

## Paused: fitbench (the owner, 2026-12-03: "pause fitbench work and prioritize reader's pool")

Nothing of this was pushed (the owner paused it; a push of the fitbench branches was refused): two local commits
in this container only. If the container is gone, redo them from what is written here.
- **Item 1, repeated work in the runner and the pages:** measured.
  - The runner's own work (input hashes, the environment's fingerprint) is ~2 s over 27 runs; a check's time is
    the fitting tools' (8–79 s a run). Nothing to take there.
  - The pages: local commit `751ee24` on `claude/fitbench-speed` (in `/home/user/xrf-fitbench`): `grid._rows` kept
    per (bench, part), handed out as new lists; `results._run_rows` keeps each condition's levels; test
    `tests/test_pages_made_once.py`. Every page byte for byte as `main`'s; render 1.48 → 1.11 s, equal-terms
    2.98 → 2.00 s, recommender 2.64 → 2.33 s; fitbench's quick suite 905 passed, the 3 known failures.
    `fitbench/grid.py` is a definition module of the remake plan (`scripts/remake_plan.py`): its change makes the
    grid's runs "maybe", not remade by default.
  - Not done: `engines/xrf_blanks.measured` reads its two tables at every `BlankCond` (336 reads a page, ~0.5 s);
    a memo there touches an engine (46 runs' inputs). The quick suite's slowest item is the EXAFS fixtures
    (`tests/test_xrf_exafs.py`, 146–161 s set-up with the engines installed; CI skips them): fitbench #6.
- **Item 2, #5 (series priors):** what blocked it: only the conflicts with `main`. Review 1 is fixed
  (`docs/superpowers/plans/2026-12-02-series-priors-review1.md`); by the owner's process a second review goes to a
  backlog, not before the merge. Local commit `b92eddb` on `claude/fitbench-merge-5` (worktree
  `/home/user/fb-merge5`): `main` + `series-priors` merged, each conflict a union of both sides' entries
  (`engines/xrf_tune.py`, `fitbench/adapters.py`, `engines.py` with the recommender on `RECOMMENDER_OPTIONS`,
  `methods.py`, `studies.py` with `new_energy_blanks` then `series_priors`, three tests), `catalog.md` and `gaps.csv`
  made again, `GAP_ROWS, NEVER_TESTED = 392, 46`. **Not yet run:** fitbench's quick suite on it. Then push, a PR
  (merge commit), CI, merge pinned to the head, a backlog issue for review 2, and a word on #5.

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
