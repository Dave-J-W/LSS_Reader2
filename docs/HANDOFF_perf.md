# Hand-off: perf session (speed, percent complete, threads; #398, the speed survey #406), 2026-12-03

A cloud session, branch `claude/perf-progress-threads`, label `lane:perf`. Read `AGENTS.md` first. To add
progress, Cancel or threads to anything, load the project skill **`progress-and-threads`**. Tasks are issues
(rule 15); this page points at them.

## Done

- **#398, merged** in PR #402 as `87fd16d`; its docs in PR #405 as `f0a8ebd`:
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

- **The speed survey's follow-ups**, measured and ranked in `docs/notes/2026-12-03-speed-survey.md` (#406):
  - the reader's issues are labelled `lane:perf`, plus #415 (drawing, `lane:gui`) and #417 (suite and CI,
    `lane:main-man`):

        gh api "repos/Dave-J-W/LSS_Reader2/issues?labels=lane:perf&state=open" --jq '.[] | "\(.number) \(.title)"'

  - fitbench's are in its own repository: xrf-fitbench #6 (the EXAFS generator), #7 (the PyXRF memo), #8 (the
    rest, and the profiler).
- **#403** (`lane:local-data`): 39 slow-suite failures on the private data that predate #398. The data sessions
  on the owner's PC take it.
- **Offered to the owner, not started:** a pool of worker processes started at launch, for long fit series. It is
  measured at 3.8× with identical results (`tests/tools/bench_pool_vs_threads.py`). On Windows it must start in
  the background, and PyInstaller needs `freeze_support`. The survey adds one more place it would pay: the σ_Q
  bootstrap's 100 fits (#411). Open a task only if the owner wants it.

## How this session works

- **Commits:** small, staged by name. Merge `origin/main` before every push.
- **Pull requests:** by REST (`gh api …/pulls`; GraphQL is refused). Main man merges with a merge commit once
  CI's `quick` is green on the head.
- **Local tests:** the files of the area changed; CI is the check of record.
  - Real-data reduction changed: `-m slow`. The 39 private-data failures are #403's, not new.
  - The window changed: `-m sweep`.
- **Before and after:** `python tests/tools/bench_compare.py --before <a worktree of the old commit> <cases>`.
- **Where the time goes:** `python tests/tools/speed_survey.py core|window [--profile]` (the reader). fitbench
  is profiled in its own fitting environment, kept apart from the reader's packages:

      uv venv <scratch>/fbenv --python 3.12
      uv pip install --python <scratch>/fbenv/bin/python numpy scipy matplotlib pytest pytest-xdist lmfit \
          xraylib PyMca5 scikit-beam xraylarch "six>=1.16"

  scikit-beam needs `six` 1.16 or later: an old `six` has no `six.moves` on Python 3.12. The profiler is in
  xrf-fitbench #8. The library versions are not pinned there, so engine timings differ from the owner's.
- **A failure only on GitHub's runner:** rerun the test here with every CPU busy (`docs/TESTING.md`, "Threads
  and timing").
