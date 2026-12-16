# Were the agents' last 24 hours worthwhile, or churn and waiting for tests?

- **Date, who:** 2026-12-16, perf session. The owner asked: "Okay once again I'm wondering if in the past 24 hours
  my agents have been doing anything worthwhile. Seems like a lot of churn and waiting for tests. I don't mind the
  tests to a certain extent because I run out of usage anyway". The first time was on 6 December
  (`2026-12-06-process-churn-and-fitbench.md`).
- **Window:** 2026-12-15 22:49 to 2026-12-16 22:49 UTC. It includes the owner's usage pause, roughly 17:00 to
  19:20 UTC, when the lanes stopped.
- **Answer, in short:** yes.
  - Most of the day changed what the reader does, and most of that was what the owner had asked for the same day.
  - The waiting is the lanes taking turns, not CI being slow. The churn costs time more than usage.
  - One finding was dropped: a crash that the nightly sweep found, now #724 (last section).

## What reached main

24 pull requests merged, and one more is open. 15 issues closed, all as completed, and 10 were opened.

- **Physics from the real data** (gidder). The owner answered #421, #548 and #641 by menu in the morning (relayed at
  15:29 UTC). The four pull requests below were on main by 22:31 UTC.
  - #708 and #714 finish #548, the task on the L lines near an element's edges and on the Si escape's size.
    - #708: the fit code's line table had no lines of an L family between its L3 and L1 edges, and five lanthanides
      had no L rows at all. Now it has both.
    - #714: the Si escape was stripped at Reed and Ware's fraction at every beam energy
      ([J. Phys. E 5, 582 (1972)](https://scilit.com/publications/58d1d4fa59dc26038ed0785f1d5512ab); the case of a
      tilted detector is in [J. Phys. E 9, 1023 (1976)](https://scilit.net/publications/7fda0776c48302833d3a4f2d65df3968)).
      On the real energy scans it reads about 1.3 times that, and it differs from scan to scan. Each scan now fits
      its own scale below the edge and holds it along the scan.
  - #707, from #421 (the pile-up correction's open questions):
    - τ's error is now 0.12 µs, the spread between scans and beamtimes.
    - Each busy scan measures its own τ as a check.
    - No corrected value moves. τ's share of the error grows by a fifth.
  - #722, from #641 (the scatter fit's derivatives in closed form): the per-element fit takes about a quarter less
    time. Its values move well inside their errors, as checked on the private data.
- **Fixes of what the owner hit, and the owner's requests** (main man, gui man):
  - #715, from #713 (the owner's "No module named 'openpyxl'"): at start-up the reader names a missing package
    and how to install it. It reached main 17 min after the issue was opened.
  - #709, from #674: a reflectivity join whose frames hold no reflection is refused, with its Qz range, instead of
    ending in a NaN error.
  - #717, from #716 (the owner's request for the burn test's Trends tab): the residuals of sliding six-point lines,
    with counting error bars, and the scatter against counting.
    - The core merged 26 min after the issue was written.
    - Its panel, #721, is open: its CI is red on one preference key that was not registered.
  - #698, from #684 and #676:
    - One geometry helper replaces four copies, and no number changes.
    - The GISAXS cut weights are built off the window's thread.
    - "Use SPEC values" for the direct beam's column always failed silently; it works now.
  - #695, from #681: "Reduce on arrival" in the Experiment layout now really reduces each series as it arrives.
  - #700, from #597: the Preferences dialog fits the portrait monitor. #639, three small defects on two Experiment
    layout pages, closed after a check on a real display.
  - #688, GISAXS in the Experiment layout (#399, part 5): built from 11 to 15 December, merged at the start of the
    window.
- **The two moves the owner ordered on 14 December:**
  - #648 makes the reader the fit code's one home.
    - Six pull requests here and three in xrf-fitbench made the reader pip-installable and brought the studies
      over with their engines.
    - Two of the six only renamed ("fitbench" became "the fit code") or re-pointed study pages.
    - #648 stays open.
  - #647, the manual's Addendum, took the 607 long tooltips to 0.
    - Each control now has a one-sentence tooltip that points to its entry, and F1 opens the entry.
    - It took two pull requests (#706, #720) and about 30 commits, with a reviewer and a fix round for each of
      about 12 tranches.
- **Upkeep:**
  - #704, from #703: GitHub moved its runners to Ubuntu 26.04, which broke CI's Qt install. The fix was on main
    16 min after the issue.
  - #711, from #691: after the move, a nightly test still expected `python <path>`. The issue waited 16 h for a
    claim, then was fixed within 40 min.
  - #689, from #677: the private Fluorescence test is capped at 25 files.
  - #697 and #699: a privacy audit with no finding, and the owner's ruling on the released blank sets.
- **Elsewhere:**
  - The private repository got two commits:
    - five step cards for gidder's real-data fit changes;
    - gui man's 16 side-by-side pictures of ngui beside the Experiment layout (#679).
  - xrf-fitbench got eight commits, all for the move.
  - The perf session did nothing in the window. Its last piece, #671 (CI in four parts), merged before the window
    began.

## Where the churn is

- **CI is not the wait.** A pull request merged a median 13 min after it opened, and 20 of the 24 merged on their
  first run.
  - The wait is the lanes taking turns. Each lane has one branch, so one pull request at a time, and gui man waits
    "for CI to be idle" (on #647).
  - 19 pull requests had all their work committed before they opened. That work sat a median 40 min before the
    pull request opened, and 5.6 h at most. Part of it is the usage pause.
  - #693 brought the four measurement studies over (part of #648). During its 4.6 h of red runs, no lane opened a
    pull request, and gui man's finished #695 sat 4.5 h.
- **Merges:** 52 of the 120 commits in the window are merges.
  - 24 are the pull requests' own merge commits.
  - 28 bring `main` into a work branch, as "merge `origin/main` before every push" requires.
- **Red runs:** 6 of the 30 pull-request runs that finished were red.
  - **Four were small slips** that the lane's own subset of tests could not see:
    - renaming "fitbench" to "the fit code" made a page's waiting text six words, where a test allows five;
    - a helper removed from `conftest` that a test still used;
    - a layout test not updated with its dialog;
    - a preference key that was not registered.
  - **Two came from one real test-isolation bug** (#694).
    - The width study's XeRay stand-in leaked into later GUI tests in the same worker.
    - It took 4.3 h. The first hours were spent suspecting the runner's CPU.
  - CI caught all six before `main`; each cost one fix round.
- **Paperwork:**
  - The issues got 46 comments, about 45,000 characters. Seven of them relay the owner's menu answers from main man
    to a lane.
  - The five step cards were written in one batch at the end of the day, three of them after their pull requests
    had merged. Those record rather than steer: rule 17 asks for a card when the decision is made. Why:
    `2026-12-16-why-gidder-wrote-cards-late.md`.
  - Two xrf-fitbench commits only write merge SHAs into its AGENTS.md.
- **Against 6 December:**
  - Docs-only commits fell from 30 % of non-merge commits to 9 % (6 of 68). 51 of the 68 touch code.
  - xrf-fitbench's only activity was leaving for the reader.
  - The privacy scan now runs before the push (`pre-push`).
  - AGENTS.md holds only the rules in force.

## If usage is the limit

This is a judgement: GitHub doesn't show the sessions' token use.
- The cost is less in the waits and merges than in large mechanical jobs done with full ceremony:
  - a reviewer and a fix round for each Addendum tranche;
  - a plan comment of 6,000 characters for the move;
  - cards written after the fact.
- A move that a coverage test guards could skip the reviewer for each tranche.
- Cards cost least when written at the time, as the work's own record. The ones written at the end of the day
  restated their pull requests. The owner wants a card for each real-data change, so skipping a card because the
  owner chose the change by menu is no saving (`2026-12-16-why-gidder-wrote-cards-late.md`).

## The finding that was dropped

The nightly sweep of 16 December (run 49711447371, on 986e7b6) found a crash that `tests/known_crash_sites.json`
doesn't list.
- **The crash:** a random walk (`[mca_frames-1]`) clicked "next" at step 126, and `updateRefPlotData` raised
  IndexError at `self.refInfoNew=[self.refInfo[i] for i in np.argsort(data[:,0])]`.
- **Why it happens:** `self.refData` is set in several places that leave `self.refInfo` as it was, so the two
  lists can differ in length.
- **What happened to it:** #691, the nightly's issue, closed with "didn't recur tonight".
  - The walk's seed is fixed, so it fails to recur because the code moved, not because the bug went away.
  - The perf session reproduced it at 986e7b6 in 43 s and filed it as #724, a task in the GUI lane.
  - #724 also names a quieter case, found by reading only. After Add, then the Pilatus patch, then back, the
    normalised list's scan labels can come from earlier points.

## How it is known

- Measured with the GitHub REST API and git on `main` at 33da834e:
  - pull requests: times, files and commits;
  - Actions runs and their job times, and the failing jobs' logs;
  - issues and comments;
  - the two private repositories' commits and runs.
- Read: the pull requests' and comments' text, and `mainwindow.py`.
- The judgements are this session's.

**Numbers that changed:** none.
