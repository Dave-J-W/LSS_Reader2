---
name: cardfile
description: Keeps a cardfile for exploratory work, one short step card per step (the question, the smallest real check, the data, a figure, what was found, the decision), checked and drawn as a flowchart with a figure at each step. Use when iterating on research, data analysis, a study, a model or fit being worked out, or debugging by experiment, while figures, small studies and code changes pile up; when someone needs to follow the work or veto a costly turn before effort goes into it; when about to build a grid, a benchmark, a simulation or synthetic-data study, or a framework; when asked how a result or a default came about, to backfill its history from notes and commits; or when the user mentions step cards, a cardfile, a decision log, a lab notebook, a flowchart of the development, or what was tried.
---

# Cardfile

## Overview

Fast exploration scatters its record: figures without the question they answered, small studies, code changes,
musings in a conversation that will be compacted or closed. A cardfile keeps one short card per step, written
when you decide. The work then survives the conversation, its owner can follow it at a glance, and a script draws
it as a flowchart with a figure at each step.

**Core principle: the smallest real check comes first. Build machinery only after a real case has shown the
simple way failing, and only after the owner has said yes.**

Why: a fitting bench once ranked methods for one kind of measurement on synthetic data for two weeks, its notes
saying that no real scans existed. 180 did. The owner's first real scan showed the fits wrong within the hour.
Every step of that bench fails this skill's checks.

## When not to use

- A one-step task with nothing to decide.
- A plan written before the work: that is a plan document. A cardfile records what was asked, done, seen and
  decided, as it happens.

## The card

One file per step, `sNN-<topic>.md`, in one folder per piece of work (for example `trail/` beside the study),
with its figures beside it (`figs/`). A header between `---` lines, free text below it:

```
---
after: s03
date: 2026-12-08
who: analyst
question: Does a fixed line centre hold across the energy scan?
baby step: Fit three real scans with the centre free; plot the centre against beam energy.
data: real
figures: figs/s04a-centre-vs-energy.png
found: The free centre drifts across the scan by more than its error bars; a fixed centre is not supported.
decision: next — free the centre along the scan; if wrong, it costs one parameter per point
---
Numbers, links, musing.
```

- `data`: `real` (the actual thing the work is for: measurements, production data, the real system),
  `synthetic` (simulated or made-up inputs, mocks; add `why synthetic:`), or `none` (reading, deciding).
- `decision`: `next`, `adopt <commit>`, `drop`, `ask owner` or `open`, then why. For an adoption, say what it
  costs if wrong.
- Every field, the fork fields, and an example of each kind of card: [references/card-format.md](references/card-format.md).

## Each step

1. Before acting, write the question and the smallest real check that could answer it. If you reach for
   synthetic data, write why real data cannot answer, then check that claim against what exists.
2. Do the check. Save its figure in the folder, labelled with the card's id and a letter (`s04a`) at its top
   left and at the start of its file name, and name it on the card.
3. Write what was found, from the output you just saw (cite the command or file), and the decision.
4. Check and draw the cardfile (below). Fix what fails before you share or push.

Write the card in the same action as the work, and commit it with the work. A conversation is compacted or
ends; the cardfile is what remains.

## Forks: the decisions that wait for the owner

```dot
digraph fork {
  q1 [shape=diamond, label="About to build machinery,\nor to change what users get?"];
  q2 [shape=diamond, label="Does a real card show\nthe simple way failing?"];
  rule [shape=box, label="Your call: decide, write it\non the card, keep going"];
  real [shape=box, label="Do that real check first:\nit is the next card"];
  fork [shape=box, label="Fork card to the owner;\nwork on it waits for the answer"];
  q1 -> rule [label="no"];
  q1 -> q2 [label="yes"];
  q2 -> real [label="no"];
  q2 -> fork [label="yes"];
}
```

- **Machinery:** a grid over options, a benchmark, a synthetic or simulation study, a framework, a new pipeline.
  **What users get:** a default, a scope, an output's format.
- **A fork card** has `fork: yes`, `because: sNN` (the real card), and later `owner:` with the answer, quoted.
  Post its link, or the drawn README, where the owner reads, and work on something else meanwhile.
- **Everything else is your call.** Write the ruling on the card and continue. Stalling on your own decisions
  wastes the owner's time as surely as building the wrong machinery.

## Check and draw

The script ships with this skill, in `scripts/cardfile.py` under the base directory shown when the skill loads.
It needs Python 3.8 or later; matplotlib is optional.

    python <skill folder>/scripts/cardfile.py <cardfile folder>          # --check: check only, write nothing

- **It fails on:**
  - a synthetic card with no real card before it, or with no reason;
  - anything adopted with no real card on its path;
  - a fork without a real `because`, or a fork that other cards followed before the owner answered;
  - a figure on no card, or a figure a card names that is missing;
  - an `after` that names no card.
- **It lists:** open cards, cards with data but no figure, and forks waiting for the owner.
- **It writes:**
  - `flowchart.png`, each card as a box with its first figure;
  - `README.md`, the chart and then every card with its figures, which GitHub shows when the folder is opened.

  Without matplotlib, the README carries a Mermaid chart instead.
- **Exit status:** 0 passed, 1 a check failed, 2 no cards.

Link the drawn README in your report.

## Backfilling past work

- Rebuild cards only from written records: notes, a study's summary, commits, issue comments, committed figures,
  and the owner's quoted words.
- Each card names its record in `source:` and is drawn marked "backfilled".
- Leave empty what the record does not say. Write "none recorded" where the absence is the finding, such as a
  baby step never taken.
- Backfill for live work, or for a decision someone questions, not for its own sake.
- The checks still apply. Where history fails them, that failure is the finding: report it, and don't edit
  history to pass.

How to do it, with a worked example: [references/backfill.md](references/backfill.md).

## Red flags: stop, write the card, do the real check

| Thought | Reality |
|---|---|
| "There is no real data for this." | Look before you write it. The bench above said so, and 180 real scans existed. |
| "A synthetic known-truth study will settle it." | Only after a real case has posed a question that real data cannot answer. Before that, it is a fork. |
| "I'll write the cards up at the end." | The end gives you a summary; the decisions and the dead ends are gone. One card per step, now. |
| "The owner already chose this." | The choice sets the direction. The checks, numbers and small calls made in carrying it out are the steps: card them, with the owner's answer in `owner:`. |
| "It's only a fix." | A fix found or checked on data is a step. Its card holds the real case that showed the fault and the check that shows it gone. |
| "The pull request says it all." | The pull request says what changed. The card says what was asked, seen and decided, and the trail shows the way there. Name the card in the pull request. |
| "It's a quick check, no card needed." | Quick checks are exactly what the cards are for. It takes two lines. |
| "The owner won't want to be bothered with this." | A fork costs the owner a glance. Building the wrong machinery costs days. |
| "These figures speak for themselves." | A figure on no card answers no stated question. Put it on a card or delete it. |
| "One more variant first." | Three open cards with no decision is musing, not converging. Decide, or drop it. |
