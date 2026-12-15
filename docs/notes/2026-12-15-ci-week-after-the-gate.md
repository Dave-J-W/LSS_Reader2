# CI in the week after the gate on `main`: red runs and the quick suite's parts

- **Date, who:** 2026-12-15, perf session.
- **Context:** the two items #516 left to the perf session. #516 is the follow-up of the status report of
  8 December. The items are `main`'s red runs in the week after the gate, which #514 put on `main` on 8 December at
  17:17 UTC, and CI's time over a week (#511, the quick suite in parts), with "a fourth part if the slowest stays
  near 11 min".
- **How it is known:** measured from the GitHub Actions API, for the workflow `tests.yml`, from the gate to
  2026-12-15 03:40 UTC (6.4 of the week's 7 days). Script: the perf session's scratch `ci/runs.py`, not committed.
  - **Red runs** are push runs on `main` that finished `failure`, out of those that finished `success` or
    `failure`, as the status report counted them.
  - **A run's slowest part** is its slowest `quick i/3` job, from start to end.

## Red runs on `main`

| window | finished push runs | red |
|---|---|---|
| 3 December to the gate (PC sessions pushing to `main`) | 151 | 31 (21 %) |
| the gate to 15 December 03:40 | 53 | 3 (6 %) |

My recount of the window before the gate gives 31 of 151, where the status report gave 30 of 145, so the
definition matches.

**All three red runs after the gate were merge commits** whose pull requests had passed on their own heads:
- #535, main man's, on 8 December;
- #553, gui man's, on 9 December;
- #584, gui man's, on 11 December.

The merged result differed from what was tested, because another pull request had merged in between. GitHub's "require
branches to be up to date before merging" setting, or a merge queue, would close that gap at the cost of more CI
runs. That is a branch-rule setting, so it is the owner's or main man's call (#514).

## The quick suite's slowest part, by day

| day | runs | median (min) | max (min) |
|---|---|---|---|
| 8 Dec | 21 | 8.4 | 11.4 |
| 9 Dec | 30 | 8.4 | 9.1 |
| 10 Dec | 19 | 8.5 | 10.4 |
| 11 Dec | 13 | 9.1 | 11.1 |
| 12 Dec | 18 | 10.6 | 12.4 |
| 13 Dec | 12 | 10.9 | 13.8 |
| 14 Dec | 26 | 11.0 | 16.4 |

Over all 141 finished runs since the gate, the slowest part had a median of 9.1 min, a 90th percentile of 12.2 min and
a maximum of 16.4 min. In 49 runs it reached 10.5 min or more. Nearly all of a part's time is the suite itself
(median 7.0 min, 90th percentile 10.2 min); the install and Qt's libraries take under half a minute.

## Decision

The slowest part has stayed near 11 min since 12 December, so the quick suite runs in **four parts** from now on, as
#516 set out (`tests.yml`, `LSS_SHARD=i/4`). The check of record is still the job `quick`, which is green only when
every part is, so the branch rule and the merges are unchanged. A fourth part buys back about a quarter of the wall
time. It doesn't touch the suite's own growth, which is #439's budget (the task on keeping the quick suite light).

- **Numbers that changed:** none (CI only).
