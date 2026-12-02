# The sessions on the owner's PC push to main; the privacy review becomes a periodic audit

- **Date, who:** 2026-12-02, main man (the owner, in chat, answering the hand-off's question of how a main man
  on the PC commits).
- **Answer:** the owner: "I'd prefer that the pc agents push to main provided merge conflicts won't increase. I
  want to reduce the overhead of the PR diffs looking for private data, instead doing that less frequently."
  - **Who:** main man, GID guy, reffer and gidder push to `main` directly. The `claude/local-data-*` pull
    requests end; the open ones get one last review and merge.
  - **Conflicts:**
    - `git pull --rebase origin main` before work and before every push;
    - small commits pushed often;
    - numbered rows take their number after the pull;
    - never a force-push to `main`.
  - **Privacy:**
    - `.githooks/privacy_guard.py` runs before every commit once a clone sets
      `git config core.hooksPath .githooks`. It refuses private folders, raw detector data and SPEC files
      outside the public sample folders;
    - main man audits `main` weekly, before every tag and when asked, and logs each audit in
      `docs/privacy_audit.md`.
  - **The trade-off, said to the owner:** the repository is public. A direct push publishes at once, so the
    audit finds a slip only after it is out; the guard catches the plain ones before. Taking something out of
    history afterwards is the owner's call.
- **How it is known:** the owner's words above.
  - Test `tests/test_privacy_guard.py`: the guard passes every tracked file, refuses the private kinds, and
    its hook refuses a staged HDF5 file in a fresh repository.
  - Rules: AGENTS.md "Where to commit".
- **Numbers that changed:** none.
