# Does a merge into `main` cancel CI that another session is running?

- **Date, who:** 2026-12-03, perf session. Asked by the owner before #445 was merged: "Are you going to squash
  something main man is doing? A ci? You may merge if it won't make conflict".
- **Answer:** a merge cancels only a `main` run still in progress.
  - A merge into `main` is a push to `main`. It starts a run in the group `tests-refs/heads/main`, and
    `cancel-in-progress` cancels an older run of that group still going (`.github/workflows/tests.yml`).
  - A pull request's runs (`tests-<number>`) and runs started by hand on a branch (`workflow_dispatch`:
    `tests-refs/heads/<branch>`) are in groups of their own, so a merge leaves them alone.
  - So before merging: check that no `main` run is in progress, and that the pull request touches none of the files
    a session at work is changing. Pull requests, and earlier pushes to their branches, are covered in
    `2026-12-03-pr-ci-does-not-cancel-main.md`.
- **This time:** `main` had no run in progress. The only run going was a probe of the Haswell pin on AMD EPYC
  runners, started by hand on its own branch, and it went on. #445 touched neither `tests.yml` nor
  `mca_checks.py`, and `main` had not moved since #444. Merged as `262eb0b`.
- **How it is known:** reading the workflow's `concurrency`, and the run list before and after the merge
  (`gh api repos/Dave-J-W/LSS_Reader2/actions/runs`): the probe's run stayed `in_progress`.
- **Numbers that changed:** none.
