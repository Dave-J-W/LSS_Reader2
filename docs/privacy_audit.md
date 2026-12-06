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
| 2026-12-05 | 3667cb8..d5f5dc69 (before the tag v2.1.1; v2.1.0 was tagged without one) | main man (owner's PC; a subagent read the diff, every CSV and all 18 figures, main man checked its findings) | five findings, all fixed forward (owner, 2026-12-05: "Forward fixes only", no history rewrite): the Windows account name in a local path in the #465 plan (b721b59a, found by gidder's push gate; fixed in d5f5dc69); a private file's header date and time in a test (11537ca5); the private share's drive path as a study tool's default (14fc5123); a private file's name as a key in `tests/reference/private_hashes.json` (from before the range); slide 0 of #448 drew every point of 19 private runs, so a series could be traced (owner: "Bin panels 1 and 2"). The 2025-12 NX school run in `DATA_NEEDS_ADDENDUM_XMODJOINTFIT.md` is public (owner). A private-name scan of every blob and commit message in the range found only the first finding. Left for the owner: the same private file name in six older files |
