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
every part is, so the branch rule and the merges are unchanged. A fourth part was expected to cut a part's time by
about a quarter. Its first run cut the mean part by 18 % but the slowest part by only 4 % (next section). It doesn't
touch the suite's own growth, which is #439's budget (the task on keeping the quick suite light).

## The first run in four parts

This is #671's own run, the pull request that brings the four parts, against the last run in three parts, on #547's
head f8cf3628. It is measured from each run's log: pytest's `--durations=40` and each job's `lscpu`. It is one run
each, so it is a first look, not the week's figure.

| run | the parts' suite time (min) | summed | mean | slowest |
|---|---|---|---|---|
| three parts, f8cf3628 | 8.0, 10.3, 8.4 (AMD EPYC 9V45, 9V74, 9V74) | 26.7 | 8.9 | 10.3 |
| four parts, c9d68d24 | 7.2, 5.7, 9.9, 6.6 (AMD EPYC 9V74, Intel Xeon 6975P-C, AMD, Intel) | 29.3 | 7.3 | 9.9 |

- **The slowest part is set by its runner and by where the slow tests fall.** In this run, part 3 had both an AMD
  runner and the largest share of the GID and GUI tests that take 30–90 s each. The test calls among its 40 slowest
  durations took 642 s, against 365–513 s in the other parts. `shard_of` places tests by position, not by time.
- **The summed time rose by 10 %, or 2.6 min.** Every part that holds one of a file's tests builds that file's
  module fixture. The GID error budget's took 26–47 s in each of three parts in both runs. The GID centres' took
  15–22 s in two of the three parts, and 21–34 s in three of the four.
- **Balancing the parts by measured test time is #673,** the task that would fix both.

- **Numbers that changed:** none (CI only).
