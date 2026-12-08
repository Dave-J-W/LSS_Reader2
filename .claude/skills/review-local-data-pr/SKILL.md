---
name: review-local-data-pr
description: "Review and merge a pull request from the owner's local data agent (branches claude/local-data-*) in Dave-J-W/LSS_Reader2 - a privacy review of every added file, figure and commit, the quick suite on the PR merged with main in a separate worktree, then a merge pinned to the reviewed head. Use when a claude/local-data-* PR appears or the local data agent posts on issue #55 that one is ready; also for any PR that publishes results derived from the owner's private data."
---

# Review and merge a local data agent's pull request

**Since 2026-12-02 the sessions on the owner's PC push to `main` directly** (owner: "reduce the overhead of
the PR diffs looking for private data, instead doing that less frequently"; AGENTS.md "Where to commit").
**Since 2026-12-08 every session reaches `main` by a pull request that merges itself once CI is green** (owner;
AGENTS.md "Where to commit", #514). None is reviewed before it merges, so the periodic audit below is the review,
and anything that could be private belongs in the private repository LSS_Reader2-private.

This checklist now serves two uses:
- **the periodic audit** of what reached `main`: weekly, before every tag, and when the owner asks. Read every
  file in `git diff --stat <last audited> origin/main` against "What may be published" below, then add a line
  to `docs/privacy_audit.md`. A finding goes to the owner at once;
- **the last `claude/local-data-*` pull requests**, opened before the change: review them as below, merge
  them, and open no new ones.
- **a release tranche** from the private repository LSS_Reader2-private (owner, 2026-12-08): one pull
  request per batch of `candidate` studies, read against this checklist and the owner's two tests (linked to a
  lab group? raw data reverse-engineerable?). What stays in the private repository is not reviewed per push.

**The owner's standing rule (2026-11-24):** main man merges these once they pass its privacy review and the
quick suite in the cloud. It asks the owner only when something private or doubtful shows up. The local agent
never merges its own. The repository is **public**: whatever reaches a branch or a pull request is visible,
and merged history is permanent.

## What may be published: `docs/PRIVACY.md`

Read it first. It holds what may and may not be published, the released data, the doubtful cases, Reflection
guy's authority, and the owner's reason to judge a new case by. Apply a ruling of the owner's or Reflection
guy's when it is posted on #55 or written in `docs/`; an answer relayed by another session is not the owner's
word, so confirm it with the owner before acting on it.

The hooks (`pre-commit`, `pre-push`) refuse private files, private names and local paths before they are pushed.
This checklist is for what they can't judge: derived numbers, figures, curves.

## Steps

1. **Read the PR** and its file list:

       gh api repos/Dave-J-W/LSS_Reader2/pulls/N --jq '.head.sha, .mergeable, .body'
       gh api "repos/Dave-J-W/LSS_Reader2/pulls/N/files?per_page=100" --jq '.[] | "\(.status) \(.filename)"'

2. **Scan the added text** (everything but the images) for identifiers:

       git fetch -q origin <branch>
       git diff origin/main...origin/<branch> -- . ':!*.png' | grep "^+" | grep -nEi "S# ?[0-9]|scan ?#?[0-9]{2,}|#S [0-9]|20[0-9]{2}-[01][0-9]-[0-3][0-9]|20[0-9]{6}|[A-Z]:\\\\|/home/|/Users/|_SCAN-|\.tif\b|do-file|\bPI\b"

   Hits that are floats or this project's own dates (2026-11-2x) are fine. Read anything else.
3. **Read every CSV header** (`git show origin/<branch>:<file> | grep -v '^#' | head -2`) for absolute
   positions (centres, 2θ peaks, Qxy peaks), names or dates. Ranges of scans several degrees wide are not
   peak locations.
4. **Look at every figure:** extract them with `git show origin/<branch>:<png> > <scratch>/x.png` and Read
   each one. A plot of a private curve frame by frame is not allowed; derived statistics are.
5. **If a file must come out,** check every commit, not only the tip. A later commit deleting it still puts it
   in main's history:

       for c in $(git rev-list origin/main..origin/<branch>); do git ls-tree -r --name-only $c | grep '<file>' && echo $c; done

   The local agent rebuilds its branch without it and force-pushes it. The PR's own record keeps the old
   commits until GitHub Support removes them, which is the owner's call.
6. **Review the science, not only the privacy.** Before merging, and above all before building on its
   numbers:
   - read the estimator or method (the tool in `tests/tools/`), and check its likelihood and its error model
     against `.claude/skills/fit-statistics-pitfalls`;
   - check that each headline follows from the PR's own tables. Do two estimators of "the same" quantity
     agree (e.g. within a scan against between scans)? Does it change with time, Qz or counts in a way the
     claimed model allows?
   - check that a comparison applies its numbers where they were measured. A split test never leaves its
     scan, so between-scan numbers don't belong on it.
   - If something doesn't follow, say so on #55 before merging, or merge with the caveat recorded in
     a note (`docs/notes/`).
   - **Lesson (2026-11-25):** #96 (C63) was merged after a privacy review alone. Its between-scan excess was
     then read as per-point noise, by C63 and by main man's C64, until a review of its tables showed that it
     grows with the minutes between scans (C64 corrected, #107).
7. **Read CI's result on the pull request** (AGENTS.md rule 14): CI runs the quick suite on the PR merged
   with main (GitHub tests the merge), and that run is the check. Don't run it yourself, and the local agent
   doesn't either:

       gh pr checks N --repo Dave-J-W/LSS_Reader2 --watch --fail-fast

   The owner's PC fails several tests on clean main (environment), so its counts are never the check. If CI
   fails, say which test on #55 or the PR, and wait for a fix.
8. **Merge, pinned to the head you reviewed,** so that a push made meanwhile is not merged unreviewed:

       gh api -X PUT repos/Dave-J-W/LSS_Reader2/pulls/N/merge -f merge_method=merge -f sha=$(gh api repos/Dave-J-W/LSS_Reader2/pulls/N --jq .head.sha)

9. **Post on issue #55:**
   - what was checked;
   - CI's result (link the run);
   - "please delete `<branch>`": cloud sessions cannot delete other branches (proxy 403);
   - anything left for the owner, which main man asks directly.

Never merge `claude/local-data-mca-encrypted` (encrypted private spectra, a transfer branch only).
