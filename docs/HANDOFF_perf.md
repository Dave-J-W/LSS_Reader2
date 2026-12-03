# Hand-off: perf session, 2026-12-03 (kept current every turn: the owner clears this session's context often)

A cloud session. It works on two branches:
- `claude/perf-progress-threads` in this repository: this page; level with `main` when idle;
- `claude/fitbench-speed` in `Dave-J-W/xrf-fitbench`.

**A floater** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`):
- it has no lane and no assignments;
- it takes only tasks that are not `claimed`, and claims each first ("claimed by perf session");
- it keeps the task's lane label and comes in by pull request.

Read `AGENTS.md` first. To add progress, Cancel or threads to anything here, load the project skill
**`progress-and-threads`**.

## Now: fitbench (the owner, 2026-12-03: "Do all you can in fitbench")

- **Where:** `Dave-J-W/xrf-fitbench`, cloned at `/home/user/xrf-fitbench`.
  - In a new container, attach it with `add_repo` (push access) and clone it.
  - Its `main` is still the split (`ede0b76`).
  - Five pull requests from other sessions (#1–#5) wait unmerged.
  - There is no CI on `main` yet (#1 adds it), so every check is a local run.
- **Pull request open:** xrf-fitbench **#9** (`claude/fitbench-speed`, head `44a1800`, 8 commits, no number
  changes). It waits for a merge; who merges in fitbench was asked on #55, with no answer yet. In it:
  - PyXRF's series-sum fit is kept per process for the methods that share it (`xrf_shootout.sk_sum_fit`). It
    closes fitbench #7.
  - The synthetic response (`synthetic/mca.py`): the Gaussian bins only within 10 σ of their line
    (`_gauss_rows`), and one branch of the tail per channel (fitbench #6).
  - Larch: xraydb's `material_mu` is kept per process (`xrf_shootout.larch_keep_mu`; fitbench #8).
  - `scripts/same_numbers.py`, the check below, and a README section on it.
  - **Measured with the tool** on this machine: 24,012 arrays, none different; the generators 1.92×, 13 methods
    1.83×.
  - **Quick suite:** 662 passed; the 3 expected failures below.
  - **Merging:** each of the five open PRs merges cleanly on top of it.
  - The PR asks the owner to rerun the check on Windows: the band and the tail assume per-element math gives the
    same bits wherever an element sits in an array.
- **What is left in fitbench, and why it waits:**
  - The EXAFS scatter is still built once per worker: ~20 s a target, 1–3 % of an EXAFS run. Not worth a disk
    cache yet.
  - Submitting the slow family first would reorder the rows the scores are averaged over, so last digits could
    move: not done.
  - A calibration cache would save about 1–2 % of a run.
  - The methods not changed are cheap: template 2–3 ms a spectrum, Bayes 38, recommender 11–39, XeRay 14,
    PyMca 26–32 (already configured once per condition). PyXRF's and Larch's remaining time is their fits
    themselves.
  - If the owner wants more: run fitbench's quick suite on each of the five open PRs (there is no CI) and report
    what fails, or keep looking for repeated work in the runner and the pages.
  - After #9 merges: level `claude/fitbench-speed` with fitbench's `main`.
- **How fitbench work is checked:**
  - **Same numbers:** `scripts/same_numbers.py` (on the branch; in `main` once #9 merges):
    - `dump` a worktree of `main` (`git -C /home/user/xrf-fitbench worktree add /home/user/fb-main origin/main`;
      that worktree exists here) with `--root`, and the branch without it, both with `--methods …`;
    - then `compare`, which exits 1 on any difference.
    - Then run the new tests and fitbench's quick suite (`pytest tests -q -n 4`) in the fitting environment.
  - **Expected failures:** three `test_xrf_tune_knobs.py::test_the_default_ids_give_the_estimates_of_before`
    cases fail on `main` too here. The libraries are the owner's versions (the baselines' fingerprint), but the
    owner runs Windows 11; their values are matched to 1e-9.
  - **Before pushing to a PR:** dry-run merges of the five open branches onto the branch, rechecked after every
    commit. A README edit first conflicted with #1, and was moved.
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
