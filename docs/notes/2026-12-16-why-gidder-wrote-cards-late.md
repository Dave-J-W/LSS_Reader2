# Why wasn't gidder making step cards as it worked on 16 December?

- **Date, who:** 2026-12-16, perf session, asked by the owner: "Why wasn't gidder making cards?" This follows
  `2026-12-16-a-day-of-agent-work.md`, which found the day's five cards written in one batch at its end.
- **Answer, in short:** gidder treated the changes as carrying out decisions the owner had already made, not as
  exploration. It recorded them where the merge path looks, the pull request. Nothing in that path asks for a card.
  The cards came only when main man passed on the owner's request.

## What happened

- **The changes, all on 16 December:**
  - #707, from #421: the pile-up correction's τ error, and each busy scan's own τ as a check.
  - #708 and #714, from #548: the L lines between the edges, and the Si escape scaled per scan.
  - #722, from #641: the scatter fit's closed-form derivatives.
  - #705's fix: per-element fits that reach the model's floor.

  Each began from an owner's menu answer, and each was worked out on the two real energy scans.
- **The cards, s70 to s74,** were committed together at 21:53 UTC to LSS_Reader2-private.
  - s70 (#707) and s71 (#708) are backfilled from the pull requests' records, after their merges. Each says "no
    figure was made at the time, and none is remade here".
  - s70 says why it exists: "Backfilled by gidder on 2026-12-16 … at main man's request (the owner wants a card for
    each of gidder's real-data changes)."
  - s72 (#714) has a real figure, but it names the merge commit, so it was written after the merge.
  - s73 (#641) and s74 (#705) were written before their pull requests, with figures. That came after the request.
- **The same gap was found on 14 December** (`2026-12-14-breadcrumbs-and-cards-audit.md`). #632 and #640 put the
  line-model ladder in as the default, after the owner's menu of 13 December, with no card until they were
  backfilled.

## Why

1. **The menu answer read as the decision.**
   - Rule 17 covers "exploration (a study, a fit being worked out, a method)". The cardfile skill leaves out "a
     one-step task with nothing to decide".
   - Once the owner had chosen by menu ("0.12 + per-scan check", "Build both", "Study now, ship if tiny"), the work
     looked like building a decision, not exploring.
   - The 14 December audit drew the same line: "gui man and main man built features and fixes, which need none".
     #548 and #705 are, on their face, fixes.
   - Yet each change held new real measurements and small decisions: fit windows, fallbacks, how an error is
     estimated. Those are what the cards are for.
2. **The merge path checks the pull request, and the card lives elsewhere.**
   - Each pull request carried what its gate checks: the OUTPUT_DECISIONS and COMPARISONS rows, the private
     real-data test (`private: N passed on <sha>`) and the report on its issue.
   - The card goes to another repository, and no check asks for it before the pull request merges itself.
   - The trail's checker accepts a backfilled card, with its `source:`, as valid.
3. **It took a request.** gidder followed the request at once: the next two cards came before their pull requests.

## What it cost

- Two changes were never shown on a real case.
  - #707's check was built on synthetic data first, 300 seeds, and then passed a private test on two scans. No
    figure was made: a pass is all the record holds.
  - Rule 17's "real first" asks for one real case, fitted and plotted with its residuals. That was what #531 lacked.
- The decisions and dead ends made along the way are gone. The cardfile skill warns of exactly this: "The end
  gives you a summary".

## What changes

The owner answered the proposal: "Yes, do it. I want more breadcrumbs and the cards are the main one".
- **Rule 17:** in every lane, a change to a fit, a default, an error term or a method that is worked out or checked
  on data gets its cards before its pull request opens. That holds when the owner chose it by menu too: the answer
  goes in `owner:`.
- **Rule 11** lists the cards first among the breadcrumbs.
- **The pull request names its cards** in a line `card: s72`, beside `private: N passed on <sha>`. A change with
  nothing worked out on data writes `card: none — <why>`.
- **CI's `quick` fails a pull request without that line** if it changes the fit code or the fit studies, or adds a
  row to OUTPUT_DECISIONS, COMPARISONS or UNCERTAINTY. The job is `card`, in `.github/scripts/card_line.py`.
  - Run on the 24 pull requests of the day, it asks 13 of them for the line.
  - Four of those are the fit changes above, which have cards now. The six pull requests of the fit code's move
    would have written `card: none`.
- **The cardfile skill's table of excuses** gains "The owner already chose this", "It's only a fix" and "The pull
  request says it all".
- This corrects the previous note's suggestion that a change decided by menu could skip its card.

## How it is known

- Read through the GitHub API:
  - cards s70 to s74 and the trail's commit log, in LSS_Reader2-private;
  - gidder's comments of 21:55 UTC on #421, #548, #641 and #705;
  - the pull requests' times.
- main man's request itself isn't on GitHub. Card s70 quotes it.
- The reasons in "Why" are this session's reading of that record, not gidder's own account.

**Numbers that changed:** none.
