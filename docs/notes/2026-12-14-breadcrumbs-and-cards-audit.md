# Are the sessions leaving their breadcrumbs (rule 11) and step cards (rule 17)?

- **Date, who:** 2026-12-14, perf session, asked by the owner: "are the agents leaving breadcrumbs/cards as they
  should?"
- **Answer, in short:**
  - **Breadcrumbs:** yes, in all three lanes, with two small exceptions, both fixed.
  - **Cards:** yes wherever a study ran. The exception is the newest piece of fit work. The ladder of
    per-element line models (#632, the task to put the best line model and its simpler versions in the reader)
    became the default overnight (#640, the pull request that made rung 3 + 4 the default). It left no card after
    s58, the trail's card of 12 December on the scatter held under the line.
- **How it is known:**
  - reading, through the GitHub API, the file lists and descriptions of the 38 pull requests merged from 9 to 14
    December;
  - the logs of LSS_Reader2-private and xrf-fitbench;
  - `python -m lss_toolbox.trail`, run on copies of the four private trails.

## Breadcrumbs (rule 11): 38 pull requests merged 9–14 December

28 of them changed code or controls; the rest were notes, rules and addenda.
- **Changed output numbers:** 12 pull requests changed them, and each carried an `OUTPUT_DECISIONS` row with before
  and after values.
- **Controls:** every pull request that added or changed a control carried its `MANUAL_NOTES` line and tooltip. Two
  had no control: the EXAFS monitor levels in the core, and the per-element data layer.
- **Real data:** every change to a fit or a default stated its run on real data (rule 16), as `private: N passed on
  <sha>`.
- **Tools:** the new scripts in `tests/tools/` came with their Tools items.
- **Error terms:** changed error terms came with their `UNCERTAINTY` rows.

**Exceptions, both fixed in the merge commit dd237eb6** (the merge of main into the perf session's branch):
1. **A stale manual line.** #638, main man's pull request that scrapped #486's rule of syncing fitcore only at a
   release, changed a preference's tooltip. Its `MANUAL_NOTES` line still called the rule table frozen.
2. **A numbering clash.** Two pull requests took comparison row C140:
   - #640, the default line model, which merged first;
   - #547, the perf session's open pull request with the monitor rule.

   As the numbering rule says, the later one moved: the monitor rule's row became C141, then C144 on 15 December, when the pile-up correction, the presets' comparison on one scan and the MCA tab's comparison of line models took C141 to C143 on main first.

**Rule 18** (no bare numbers, in force since 13 December): the descriptions written since name each number with
a sentence. Those of #638, #640 and #643 were read in full; #643 is the fit presets' pull request.

## Step cards (rule 17)

- **Four trails exist, and all are current:**
  - the EXAFS line fits: gidder, 58 cards, 71 figures;
  - the monitor rule: perf, 3 cards;
  - the fitbench review: perf, 1 card;
  - the C131 archive: main man, 4 cards.

  The checker passes them all. Its only failures are on s01 and s02, the backfilled cards of fitbench's history,
  where they record on purpose that fitbench went synthetic first. Each trail's flowchart was redrawn with its last
  card, and its figures carry their labels.
- **The gap.** gidder's work of 13–14 December on #632 and #640 is recorded in #632's comments, #640's description,
  xrf-fitbench's `docs/studies/scatter_ladder` page and `fitcore/scatter.py`'s docstring. None of it is a card. It
  held:
  - **New real-data measurements:**
    - the unblurred scatter model held under the line on 38 055 spectra, a rerun of s58's test;
    - the port checked against the real scans, to 0.013 %;
    - the default's line areas on two real scans: below the edge, a median of −14.8 and −2.9 errors under rung 1
      become −0.33 and +0.64; above the edge, +3.9 % and +1.3 %.
  - **A synthetic known-truth study**, with six seeds. Rule 17 lists that as machinery that needs a fork card and the
    owner's answer first.
  - **The owner's menu decisions of 13 December:** rung 3 + 4 as the default, and the rate law shipped as a table
    of derived numbers with a choice of detector.

  So Tools > Studies… and the final version of the #531 report (#610, its task) cannot yet show how the new default
  came about. Rule 17's backfilling allows the missing cards to be written from exactly these records.
- **No card was needed elsewhere.** gui man and main man built features and fixes, which need none. No public
  exploration needed a `docs/trails/` folder.
- **Seven older private studies have no trail.** They predate the trial and have been idle since 8–9 December.
  Rule 17 asks for a backfill only when the work is live or its decision questioned. `sh_beam_size` becomes live if
  #637, the task on sample-height drift, is taken up.

## Routed

- **To gidder, on #632:** cards s59 and after, backfilled from the records above, with the fork recorded as the
  owner's request of 13 December.
- **To main man, on #55:**
  - this audit;
  - #547, ready to merge once CI is green on its new head.

This audit may also serve the review of the step-card trial that rule 17 sets for after #531.
