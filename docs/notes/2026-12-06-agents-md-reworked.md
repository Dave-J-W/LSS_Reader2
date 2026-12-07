# AGENTS.md reworked, and a privacy check before every push

- **Date, who:** 2026-12-06, perf session. The owner: "Rework agents.md and add hook". This followed
  `2026-12-06-process-churn-and-fitbench.md`, which recommended both.
- **AGENTS.md** now holds only the rules in force: 4,511 words → 3,289.
  - **Order:** the rules come first, then where to commit, privacy and the sessions, then the commands, the map
    and the traps. The rule numbers are unchanged, because code and docs cite them.
  - **Moved:** the owner's private-data rulings, which were one table cell of 365 words, now live in
    `docs/PRIVACY.md`, with the hooks and the audit.
  - **Brought up to date:**
    - the release is now v2.1.1;
    - "GUI manager and main man merge their own" is gone: both are PC sessions now and push directly;
    - the clause on old `claude/local-data-*` pull requests is gone: none is open;
    - the retired sessions and their lane labels are named once.
  - **Contradictions resolved:**
    - Who merges the perf session's pull requests: main man, as the specific rule said. The general rule now
      reads "other cloud sessions merge their own".
    - Six skills asked for what rule 11 and the frozen files no longer want, or named retired sessions: a
      physics_notes entry, TODO and ACCOMPLISHMENTS lines, `lane:tools`, tools man, questor. They were
      `merge-to-main`, `cloud-task-flow`, `issue-watch`, `review-local-data-pr`, `private-data-handoff` and
      `tools-freshness`. They now point to AGENTS.md and `docs/PRIVACY.md` instead.
  - **Added:**
    - "When main man sets a push order on #55, follow it": main man's notice of 2026-12-06 had lived only on #55;
    - the OpenBLAS pin's segfault on AMD EPYC 9V74 runners, as a trap;
    - the pre-push hook.
  - **Not changed:** what any rule asks. Rule 11's "however small" stays as it was: that is the owner's call.
- **The hook:** `.githooks/pre-push` runs `push_guard.py`.
  - It is enabled by the same `core.hooksPath` as `pre-commit`, so every clone with the guard on gets it with its
    next pull.
  - It reads everything a push would publish. It refuses private names, local paths with an account name,
    network shares, folders on drives other than C, and what `pre-commit` refuses. Details are in
    `docs/PRIVACY.md`.
  - Its names come from `sample_data/private/privacy_terms.txt` and from the private folders themselves: the
    names of their files and folders, and each SPEC file's `#F` name and `#D` date.
- **How it is known:**
  - **Tests:** `tests/test_push_guard.py` (19 tests, with real pushes to a bare remote) and
    `tests/test_privacy_guard.py`: 23 passed here.
  - **Measured:** a replay of `main`'s last 1,744 commits (763 MB, 66 s) through the scan, with this container's
    private folders.
    - It found the three local-path leaks of that period, all already fixed forward: b721b59a, 14fc5123 and
      c1d7b4a.
    - With every file name in the private folders taken as a name, the replay raised dozens of false alarms. All
      came from sessions' own output files, such as `summary.md` and `joins.csv`. With the rules now (sessions'
      figures skipped, plain words and names `main` already holds left out), it raised none.
    - A push of a few commits takes about 2.4 s, most of it reading the private folders.
  - **Read:** the old AGENTS.md against the new one, rule by rule.
- **Numbers that changed:** none.
