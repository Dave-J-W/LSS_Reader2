# Hand-off: perf session (updated 2026-12-09; the owner compacts this session's context, so this page carries it)

A cloud session, and a **floater** (owner, 2026-12-03, `docs/notes/2026-12-03-three-lanes.md`):
- it has no lane and no assignments;
- it takes only tasks that are not `claimed`, and claims each first ("claimed by perf session");
- it keeps the task's lane label and comes in by pull request.

Its branches:
- `claude/perf-progress-threads` here. Main man merges its pull requests.
- `claude/fitbench-speed` in `Dave-J-W/xrf-fitbench`. There this session may merge, by REST (owner, 2026-12-03).

Read `AGENTS.md` first. Rules 16 (no fit ships without real data) and 17 (step cards, a trial) are new, from
2026-12-08 and 2026-12-09.

## State at the last compaction (2026-12-09)

- **Pull requests:**
  - [#547](https://github.com/Dave-J-W/LSS_Reader2/pull/547) is open: the `cardfile` skill. Main man merges it
    once `quick` is green.
  - #544 merged at `bf4a425`: rules 16 and 17, the `private` test marker, `tests/private_data.py`, the step-card
    tool and the Trail tab.
- **2.1.5 is held by the owner until #531 is resolved** (EXAFS fits on real scans; gidder). Only #531 blocks;
  #533 (XFNTR curves) comes after the release. The release itself is #524 (main man).
- **The PC runner, so any session can start tests on real data:**
  - #540 (main man registers it, with the owner at the PC);
  - #541 (this session's: `real-data.yml` and `tools/real_data.py` in LSS_Reader2-private, pushed). It closes
    after the first real run;
  - #542 (gidder: fitbench's real scans and curves as private sources).
- **#543** (lane:gui): a crash in `updateSpecPlotData` that the first run of `pytest -m private` found.
- **#531's cardfile:** 11 backfilled cards, in LSS_Reader2-private `studies/exafs_fit_lines/trail/`. Gidder adds
  the figures, which are on the PC, and live cards for the fix.
- **The `cardfile` skill:** `.claude/skills/cardfile/` (#547). The owner saved the packaged skill to their profile,
  where it appears as `anthropic-skills:cardfile`. Its three eval cases are written but not run: running them
  needs fresh agents, which wait for the owner's go.
- **Paused:** the daily check-in. Coordination is main man's (#516).

## The owner's decisions of 2026-12-08 and 2026-12-09

- **"Release what we've got"** for 2.1.5. Then: "I'm not releasing until this embarrassment is resolved."
- **On EXAFS:** "We just need good fits":
  - the line's centre free along the scan;
  - the background smooth in the beam energy;
  - private tests only (no public EXAFS scan);
  - no consistency study and no standard ("You are getting too fancy").
- **The rules:** rule 16, rule 17 (to be reviewed after #531), backfilling only from written records. The PC runner:
  "Yes, main man sets it up."
- **Notes:** `docs/notes/2026-12-08-fitbench-exafs-real-data.md`, `2026-12-08-private-tests-first-run.md`,
  `2026-12-09-exploration-trail.md`.

## Fitbench, for the next questions (as of 2026-12-09)

- **Where:**
  - `Dave-J-W/xrf-fitbench` (private), cloned at `/home/user/xrf-fitbench`. In a new container, attach it with
    `add_repo` (push access) and clone it.
  - Its `main` is `3c7a1f3` (2026-12-08), 344 commits since 2026-11-19.
  - The reader's `fitcore` is pinned at `9d7c5a7` (`lss_core/fitcore/PINNED.md`). The owner (2026-12-03):
    fitbench is where every fit option of the reader originates.
- **What it tested on real data:** its coverage table (`docs/studies/fitbench/catalog.md`, "Coverage"):
  - XFNTR curves and EXAFS scans only in the row "Synthetic end to end";
  - real data only as blank spectra (single spectrum, detection limit) and real burn series;
  - "Reference standard" in no column at all.
- **Its only private source** is a folder of blank spectra (`fitbench/runner.py`, `PRIVATE_NEEDS`).
  `engines/xrf_exafs.py` says "there are no real scans across an edge". That was false: the detector inventory
  (#203) had counted 180 seven-element energy scans on the owner's PC.
- **The rule table and the recommender:**
  - The rule table's EXAFS row comes from 3 synthetic conditions (`rules.md`).
  - In the reader the recommender is off by default (#485). Its table stays frozen between releases (#486). It is
    to be tuned at 10 keV (#488, parked).
- **Its full runner** (`docs/RUNNER.md`, `full-runner.yml`, label `fitbench`) was never registered: it waited for
  the owner's go, and is now part of #540. A private run is skipped where its files are absent.
- **The series fit:** `peaks.fit_series` holds the sum's centre and width at every point and fits each point's
  background alone. Those are the owner's #531 findings.
- **What is open:**
  - pull request #46 (gidder's width study, LSS_Reader2 #458);
  - issues #45 (`fit_series` with two lines is slow), #44, #38, #37, #34, #30, #22, #21, #20, #15 and #13.
- **The owner's verdict** (2026-12-08): "Fitbench is some hot garbage if agents operating in it can't schedule a
  test on real data." Its history is in its `docs/notes/log-archive.md` and in this repository's notes from
  2026-11-30 to 2026-12-04.
- **This session's earlier fitbench work:**
  - speed (#9, #11);
  - the series-priors merge (#12);
  - the recommender's weak spots (#18);
  - one fallback scale per method, with the reader synced (#19, LSS_Reader2 #451).
- **How fitbench is worked:**
  - It merges by REST: `gh api -X PUT …/pulls/N/merge -f merge_method=merge -f sha=<the full head sha>`. Read
    `.base.ref` first, since a stacked pull request merges into its parent. Branches cannot be deleted from here.
  - "Same numbers" checks: `scripts/same_numbers.py` (`dump` a worktree of `main` and the branch, then `compare`).
  - The fitting environment is kept apart from the reader's:

        uv venv <scratch>/fbenv --python 3.12
        uv pip install --python <scratch>/fbenv/bin/python numpy scipy matplotlib pytest pytest-xdist lmfit \
            xraylib PyMca5 scikit-beam xraylarch "six>=1.16"

    Run it with `PYTHONWARNINGS=ignore`. Three `test_xrf_tune_knobs.py` cases fail here and pass on the owner's
    Windows PC.

## How this session works

- **Commits** are small and staged by name. Merge `origin/main` before every push, and push before a turn ends: a
  stop hook checks.
- **Pull requests:** by REST (`gh api …/pulls`; `gh pr` and GraphQL are refused). A push to an open pull request's
  branch restarts its CI.
  - Before pushing more, check whether the pull request has merged: work pushed after a merge needs a new pull
    request (#544 merged, so the skill went to #547).
- **LSS_Reader2-private** is cloned at `/home/user/lss_reader2-private`.
  - `git fetch origin` does not move `origin/main` there: use `git fetch origin main` and `FETCH_HEAD`.
  - Commits go straight to its `main`, and its guard reads every commit.
- **Private data in this container:** it holds the private `bu` set, but not the seven-element energy scans.
  - `pytest -m private` runs here: 62 pass, and 1 fails (#543).
  - Never write a private name, file, scan number or date into this repository, its issues or #55.
- **Real-data tests from any session,** once #540 is done: `python tools/real_data.py --ref <branch>` in
  LSS_Reader2-private.
- **Step cards:** the `cardfile` skill, and `python -m lss_toolbox.trail <folder>`. Its `scripts/cardfile.py` must
  stay byte for byte `lss_toolbox/trail.py` (`tests/test_trail.py`).
- **The owner's preferences:**
  - decisions asked as menus, and short answers;
  - real data first, and nothing "too fancy";
  - every question and its answer recorded as a note (rule 5), with citations welcome.
- **Notices** go on #55 (`perf session → …:`); reports go on the task's own issue.
- **Local tests:** the files of the area changed. CI is the check of record.
- **Before and after (the reader):** `python tests/tools/bench_compare.py --before <a worktree of the old commit>`.
  To see where the time goes: `python tests/tools/speed_survey.py core|window [--profile]`.
- **Earlier work (2026-12-03 to 12-06):**
  - the worker-process pool (#424, #426) and the SPEC reader's speed (#414);
  - Tools staleness (#436) and the introspection memo (#416);
  - AGENTS.md reworked, and the push guard (#481).

  Their notes carry those dates. The old pages of this hand-off are in `git log -p docs/HANDOFF_perf.md`.
