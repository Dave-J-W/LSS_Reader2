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
- **Pull request open:** xrf-fitbench **#9** (`claude/fitbench-speed`, no number changes). It waits for a merge;
  who merges in fitbench was asked on #55.
  - The PyXRF series-sum fit is kept per process for the methods that share it (`xrf_shootout.sk_sum_fit`):
    2.03× on six PyXRF methods, every estimate identical. It closes fitbench #7.
  - The synthetic Gaussian bins are made only within 10 σ of their line (`synthetic/mca.py:_gauss_rows`): the
    generators 1.95×, all 23,908 arrays identical. This is part of fitbench #6.
- **Next, in this order** (fitbench issues #6 and #8; each must keep every committed number):
  1. Larch `each=1` builds the same model again for every spectrum. That is ~18 % of its 0.7 s a spectrum, and it
     is the largest method cost of the synthetic grid. Build it once per condition, check the estimates bit for
     bit.
  2. The rest of #6: the EXAFS scatter is still rebuilt in every worker (now ~23 s). The options are a disk cache
     or one pool per run. `_response`'s tail term computes both branches of an `np.where` everywhere.
  3. #8's other items: the calibration made again per run, and the slow family submitted last.
  4. A durable tool for these checks, committed in fitbench: dump the generators' arrays and the methods'
     estimates from a checkout, and compare two dumps bit for bit. The scratch versions used so far are
     `synth_dump.py` and `pyxrf_compare.py` in the scratchpad; they are lost with the container.
- **How fitbench work is checked:**
  - **Same numbers:** run the same generators or methods on the same draws in a worktree of `main`
    (`git -C /home/user/xrf-fitbench worktree add /home/user/fb-main origin/main`) and in the branch, and
    compare every array or estimate's `repr`. Then run the new tests and fitbench's quick suite in the fitting
    environment.
  - **Expected failures:** three `test_xrf_tune_knobs.py::test_the_default_ids_give_the_estimates_of_before`
    cases fail on `main` too in this environment (its library versions are not the owner's).
  - **Before opening a PR:** dry-run merges of the five open branches onto the branch; each merged cleanly for #9.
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
