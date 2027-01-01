---
name: merge-to-main
description: Bring a cloud session's claude/<name> branch into main of Dave-J-W/LSS_Reader2 the way AGENTS.md "Where to commit" (D60) requires - merge main in, run the right suites, open a pull request and merge it at once with a merge commit, then fast-forward the branch. Use whenever a finished piece of work (code, tests, docs) should reach main from a session that cannot push to main, including docs-only changes.
---

# Merge a session branch into main (D60)

A cloud session can push only its own `claude/<name>` branch: GitHub refuses pushes to `main` (HTTP 403).
So work reaches `main` through a pull request that is merged at once, as a record, never left open. A cloud
session merges its own, except the perf session, whose pull requests main man merges (AGENTS.md "Where to
commit").

## Steps

1. **Commit** each defect or feature separately, with its test in the same commit (AGENTS.md).
   - End every message with the two attribution lines from the session's system reminder: `Co-Authored-By: …`
     and `Claude-Session: …`.
   - No model names in commits or pull requests.
2. **Merge main in:**

       git fetch -q origin main && git merge --no-edit origin/main

   - On a clash of numbered rows (a `| C61 |` in COMPARISONS, an invariant's I-number or a DATA_NEEDS row taken
     on main meanwhile), take the next free number
     (`grep -o "^| C[0-9]*" docs/COMPARISONS.md | sort -t C -k2 -n | tail -1`) and re-point every reference.
     Say so in the merge commit.
3. **Test what you changed, locally** (AGENTS.md rule 14). The quick suite is CI's job, not yours:
   - the tests for the area you changed: `python -m pytest -q tests/test_<area>.py`;
   - after catalogue changes: `tests/test_toolbox.py` (the item must exist). Generated files are not
     re-rendered per commit (rule 11): before a release, or when asked, then `pytest -m release`;
   - **real-data tests** for the area, only when you need the answer before merging, that is when numbers
     can move **or a dialog or workflow changes what it accepts**: `python -m pytest -q -m slow -k "<area>"`
     (`burn`, `ref`, `gid`, `timeline`, ...). Otherwise the nightly run on `main` covers them. For example, the burn dialog's 1 mm width prefill made it refuse every burn without a height
     scan at its S1 gap, and only the slow NX tests showed it (2026-11-25);
   - **the crash sweep** runs nightly on `main` (`nightly.yml`). Run it yourself, in the background, only for
     a large change to the window that you want checked before merging:

         timeout 3000 python -m pytest -q -m sweep -p no:cacheprovider > <scratch>/sweep.txt 2>&1; echo "PYTEST_EXIT=$?" >> <scratch>/sweep.txt

     It takes about 9 min alone. Its limit must exceed its run time, and the exit code must be recorded: a
     trailing `tail` hides it.
4. **Push and open the pull request.** Its body says what changed, the issue it closes (`Closes #N`, rule
   15), and any slow or sweep run as `slow: N passed on <sha>`. CI (`.github/workflows/tests.yml`) runs the
   quick suite on the pull request by itself. End the body with the attribution the system reminder gives.

       git push -q origin claude/<name>
       n=$(gh api repos/Dave-J-W/LSS_Reader2/pulls -X POST -f title="…" -f head=claude/<name> -f base=main -F body=@<scratch>/pr.md --jq .number)

5. **Wait for CI, then merge with a merge commit** (never squash or rebase: they give main other commits),
   pinned to the head CI passed, then bring the branch level with main:

       gh pr checks $n --repo Dave-J-W/LSS_Reader2 --watch --fail-fast   # exits non-zero if CI fails: fix, push, repeat
       gh api -X PUT repos/Dave-J-W/LSS_Reader2/pulls/$n/merge -f merge_method=merge -f sha=$(git rev-parse HEAD) --jq .merged
       git fetch -q origin main && git merge --ff-only origin/main && git push -q origin claude/<name>

   **In a cloud session `gh pr checks` is refused** (only `gh api`, REST, works there). Read the head's
   check run instead, in the background, until it completes:

       sha=$(git rev-parse HEAD)
       until s=$(gh api repos/Dave-J-W/LSS_Reader2/commits/$sha/check-runs \
                   --jq '[.check_runs[] | select(.name=="quick")][0] | "\(.status) \(.conclusion)"') \
             && [[ "$s" == completed* ]]; do sleep 30; done; echo "$s"     # merge only on "completed success"

   `-f sha=` pins the merge to the head CI tested: a push after it makes the merge fail instead of merging
   untested commits. `Closes #N` in the body closes the task's issue (rule 15). The `cloud-task-flow` skill
   has the whole loop around this step.

   - **HTTP 405 "merge conflicts"** means main moved after step 2. Do step 2 again, push, and merge again.
     The new push gets its own CI run: wait for it as above.
6. **Tell the others on issue #55** when the change matters to them: an API, a changed default, a new time
   for a suite.

## When the push is refused, or CI fails where the local run passed (2027-01-01)

- **The push guard** (`.githooks/push_guard.py`) refuses names, local paths and network shares.
  - LaTeX written with doubled backslashes in an ordinary string (two macros in a row) reads as a network share.
    Write LaTeX as raw strings with single backslashes.
  - It checks every file version in the unpushed commits, so a fix in a later commit is not enough: amend, or
    `git reset --soft <the pushed base>` and commit again (unpushed history is yours to rewrite).
  - Try files first with `python3 .githooks/push_guard.py --check <files>`. Never quote a finding in public, and
    never use `--no-verify` without the owner's say-so.
- **Tests that scan the sources for rules** fail on CI when the local run left them out. Run them with any code
  change: `tests/test_detector_sizes.py` (0.172 only in `lss_core/images.py`), `tests/test_expgui_short_titles.py`,
  `tests/test_fluorescence_recommended.py`, `tests/test_packaging.py`, `tests/test_reader_package.py`.
- **Tolerances that held here and not on CI:** CI's BLAS rounds differently (5e-13 here, 5e-11 on CI through a
  cancelling least-squares expression). See the `fit-statistics-pitfalls` skill, item 14.
- **Timing tests:** a test that waits for a background result should use the window's own wait
  (`refRunResWait` for the run's Qz resolution), not a few `processEvents()` calls. A poll timer lands the result
  up to 200 ms after the thread ends.
- **Main red on an unrelated flake:** rerun the failed jobs,
  `gh api -X POST repos/Dave-J-W/LSS_Reader2/actions/runs/<run id>/rerun-failed-jobs`, then file the flake as a
  `task` issue. Known flakes: #926 (the Fit setup preview) and #965 (the Fit check's Play), both in the old GUI's
  MCA window. Revert only if the rerun fails too.

## Records that go with a change

AGENTS.md rules 5 and 11 list them; in short:
- an output number changes: a `docs/OUTPUT_DECISIONS.md` row;
- a method changes: a `docs/COMPARISONS.md` row;
- a user-visible control: a tooltip and a `docs/MANUAL_NOTES.md` line;
- a new script in `tests/tools/`: its `lss_toolbox/catalog.py` item;
- the owner asked or answered something, or a finding: a new note in `docs/notes/`;
- something must be conserved: an invariant in the table of `docs/physics_notes.md` (its log is frozen);
- a script call changes: `docs/SCRIPTING.md`.

Nothing else per commit: `docs/TODO.md` is frozen, tasks are issues, and generated files wait for a release.
