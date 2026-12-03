# What blocks xrf-fitbench#5 (series priors) from merging?

- **Date, who:** 2026-12-03, perf session. Asked by the owner: "can you do 2? if needed put it aside, but i don't know
  what blocks it" (item 2 of the perf session's plan: merge xrf-fitbench#5).
- **Answer:**
  - Only its conflicts with fitbench's `main`. After #4 and the integration PR #10, the two branches had added
    entries at the same places of the shared registries.
  - Review 1 is fixed (`docs/superpowers/plans/2026-12-02-series-priors-review1.md` on the branch). By the
    owner's process recorded there, "this round is fixed once; a second review then goes to a backlog". So review 2
    does not block the merge. Its author put it "on hold while Cu at 10 keV comes first".
  - The conflicts were resolved in a local merge in this session's container (`claude/fitbench-merge-5`, commit
    `b92eddb`; not pushed, since the owner then paused fitbench):
    - each conflict keeps both branches' entries (`engines/xrf_tune.py`, `fitbench/adapters.py`, `engines.py`,
      `methods.py`, `studies.py`, three tests);
    - the recommender takes the series priors' `RECOMMENDER_OPTIONS`;
    - `catalog.md` and `gaps.csv` were made again with `python -m fitbench render`;
    - `GAP_ROWS, NEVER_TESTED = 392, 46`.
  - Left: fitbench's quick suite on the merge, then a pull request (merge commit), CI, the merge, and a backlog
    issue for review 2. The perf hand-off, "Paused: fitbench", has the details.
- **How it is known:**
  - Reading: the PR's comments and its review-1 record.
  - Run: a dry-run merge (`git merge-tree`) and the local merge; the registry's own check (`Registry.validate`)
    found no problem.
- **Numbers that changed:** none (nothing merged).
