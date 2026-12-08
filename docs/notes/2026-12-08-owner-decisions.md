# The owner's decisions of 2026-12-08 on the status report's open questions

- **Date, who:** 2026-12-08, the owner, asked as a menu by the perf session (cloud) while working through the
  status report's suggestions (`2026-12-08-status-report.md`).
- **Answers:**
  - **Workbook layout (#413):** "One file per result": `<spec>_reader.xlsx` with its five sheets, plus a folder
    `<spec>_reader_data` holding one file per saved result, written once. gidder measured a save at 0.1 s (a map
    0.6 s, once), against 15.2 s today at 200 results.
  - **Fit speed (#460):** "Close it". The fix was not plainly better in gidder's known-truth study, so today's fit
    stays.
  - **Housekeeping:** close #486, #309, #308 and #279 (finished). "Park reflectorch" (#285). "284 could be
    useful": McXtrace stays open. "143 need more attention from me": #143 waits on the owner.
  - **The gate on `main` (#514):** "Yes, PRs that merge themselves. The private repo should act as a sink for
    privacy problematic portions." Every change reaches `main` by a pull request that merges itself once CI's
    `quick` is green, with no review. What could be private goes to LSS_Reader2-private (AGENTS.md "Where to
    commit", `docs/PRIVACY.md`).
- **How it is known:** the owner's answers, in this session.
- **Numbers that changed:** none.
