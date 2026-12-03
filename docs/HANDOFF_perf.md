# Hand-off: perf session, 2026-12-03 (kept current every turn: the owner clears this session's context often)

A cloud session. It works on two branches:
- `claude/perf-progress-threads` in this repository: this page; level with `main` when idle;
- `claude/fitbench-speed` in `Dave-J-W/xrf-fitbench` (level with its `main`).

**A floater** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`):
- it has no lane and no assignments;
- it takes only tasks that are not `claimed`, and claims each first ("claimed by perf session");
- it keeps the task's lane label and comes in by pull request.

Read `AGENTS.md` first. To add progress, Cancel or threads to anything here, load the project skill
**`progress-and-threads`**.

## Now: fitbench (the owner, 2026-12-03: "Do all you can in fitbench"; "you can merge fitbench and please do")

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
  - **Open: #5** (series priors, head `f230c48`, last touched 09:41 UTC). Against `b6abcc5` it conflicts in 10
    files (`git merge-tree --write-tree --name-only b6abcc5 f230c48`): the 8 shared registries, plus the generated
    `catalog.md` and `gaps.csv`, made again by `python -m fitbench render`. It still waits for a review round. Its
    author must merge `main` into it; this was asked on #55 (no answer by 15:18 UTC).
  - Branches: `claude/fitbench-speed` is level with `main`. `claude/fitbench-merge-2-4` is merged and could not be
    deleted.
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
