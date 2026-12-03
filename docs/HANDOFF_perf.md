# Hand-off: perf session (speed, percent complete, threads; #398), 2026-12-03

A cloud session, branch `claude/perf-progress-threads`, label `lane:perf`. Read `AGENTS.md` first. To add
progress, Cancel or threads to anything, load the project skill **`progress-and-threads`**. Tasks are issues
(rule 15); this page points at them.

## Done

- **#398, merged** in PR #402 as `87fd16d`:
  - percent complete and Cancel in the status bar (`lss_core/progress.py`, `statusprogress.py`);
  - frames read ahead on threads (`images.prefetch`, the window's `prefetchFrames`);
  - the GID patch 1.6–2.7× faster;
  - the burn and MCA fits 1.3–1.5× faster;
  - a synthetic beamtime of every common kind (`synthetic.beamtime.cached('medium')`).

  No output number changed (I47).
- **The measurements and every finding:** `docs/notes/2026-12-03-speed-progress-threads.md` (C95–C97).
- **The owner's answers:**
  - the #295 loading windows stay (`docs/notes/2026-12-03-loading-windows-kept.md`);
  - compiled code was not tried; the measured options are in `docs/notes/2026-12-03-compiled-code-and-processes.md`.

## Open

1. **PR #405** (docs of #398, these notes, this page): it waits for CI's `quick` on its head.
   - When it is green, post on #55 → main man to merge it (this session has no standing merge permission). In
     the same notice:
     - → Manual writing: three `MANUAL_NOTES` entries (status bar progress, threads, Export Spectrum after a
       refused selection); the loading windows kept;
     - → GUI manager: the skill and `AGENTS.md`'s new pitfalls.
   - After the merge, level the branch:
     `git fetch origin && git merge --ff-only origin/main && git push origin claude/perf-progress-threads`.
2. **#403** (`lane:local-data`): 39 slow-suite failures on the private data that predate #398. The data sessions
   on the owner's PC take it.
3. **Offered to the owner, not started:** a pool of worker processes started at launch, for long fit series.
   It is measured at 3.8× with identical results (`tests/tools/bench_pool_vs_threads.py`). On Windows it must
   start in the background, and PyInstaller needs `freeze_support`. Open a task only if the owner wants it.

## How this session works

- **Commits:** small, staged by name. Merge `origin/main` before every push.
- **Pull requests:** by REST (`gh api …/pulls`; GraphQL is refused). Main man merges with a merge commit once
  CI's `quick` is green on the head.
- **Local tests:** the files of the area changed; CI is the check of record.
  - Real-data reduction changed: `-m slow`. The 39 private-data failures are #403's, not new.
  - The window changed: `-m sweep`.
- **Before and after:** `python tests/tools/bench_compare.py --before <a worktree of the old commit> <cases>`.
- **A failure only on GitHub's runner:** rerun the test here with every CPU busy (`docs/TESTING.md`, "Threads
  and timing").
