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
| 2026-12-02 | e9c5bc5..3667cb8 | main man (owner's PC) | clean. The eight data PRs merged in the range (#358, #359, #360, #362, #363, #367, #371, #324) each had a full privacy review before merging (identifier scan, CSV headers, every figure read, commit history); the owner confirmed #371's release, its injection targets and #363's energy ranges directly. Read for this audit: #386 (hand-off, AGENTS.md, guard) and the direct notes fde1de2, 7e44729, 21bf456: no identifiers. The identifier scan over every added line of the range: only synthetic fixtures, seeds and the guard's own patterns. The private-name scan of the whole tree at 3667cb8 (every blob, containers unpacked): no hit |
