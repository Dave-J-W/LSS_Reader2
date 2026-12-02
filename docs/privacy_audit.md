# Privacy audits of `main`

Since 2026-12-02 the sessions on the owner's PC push to `main` directly, and main man audits what reached `main`
instead of reviewing each pull request (AGENTS.md, "Where to commit"). Audits run weekly, before every tag, and
when the owner asks. Each audit reads every file added or changed in its range, using the checklist of the
`review-local-data-pr` skill, and adds one line here.

Find the next range: `git log --oneline <last audited>..origin/main`. List the files to read:
`git diff --stat <last audited> origin/main`.

| Date | Range (`main`) | Who | Result |
|---|---|---|---|
| 2026-12-02 | up to e9c5bc5 | (baseline) | every `claude/local-data-*` pull request merged until then had main man's privacy review before merging (the rule of 2026-11-27); not re-audited |
