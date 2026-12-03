# Does a cloud session's pull request cancel the CI of the sessions that push to main?

- **Date, who:** 2026-12-03, perf session. Asked by the owner: "Are you squashing GUI mans CI?" (while PR #426 was
  pushed several times in a few minutes).
- **Answer:** no.
  - `.github/workflows/tests.yml` groups its runs by `tests-${{ github.event.pull_request.number || github.ref }}`,
    with `cancel-in-progress`. A pull request's runs share a group of their own (`tests-426`), and pushes to `main`
    share another (`tests-refs/heads/main`). A new run cancels only an older run in its own group.
  - That afternoon, `main`'s runs were not touched: `9ff6024` passed and `17b393e` ran on its own runner.
  - The cancelled `main` runs of that day (11:33–14:03 UTC) were each cancelled by the next push to `main`, before
    any push of PR #426.
  - The build workflow started by hand (`build.yml`) has no concurrency group and runs on Windows and macOS
    runners.
- **The cost that was real:** four pushes to the PR's branch in about 12 minutes cancelled four of its own quick
  runs. So batch a branch's pushes: commit locally, push once, then wait for CI.
- **How it is known:** reading the workflow; the run list (`gh api repos/Dave-J-W/LSS_Reader2/actions/runs`), each
  run's group, status and branch.
- **Numbers that changed:** none.
