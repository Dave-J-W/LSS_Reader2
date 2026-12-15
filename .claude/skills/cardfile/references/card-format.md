# The card format

Contents: [Files](#files) · [Fields](#fields) · [Kinds of card, with examples](#kinds-of-card-with-examples) ·
[What the checks mean](#what-the-checks-mean)

## Files

- **One folder per piece of work**: a study, an analysis, one issue's investigation. Name it anything; `trail/`
  beside the work is the convention. The chart's title is the folder's name, or the name of the folder above it
  when the folder is called `trail`, `cards` or `cardfile`.
- **One file per step**, `sNN-<topic>.md`: `s01-first-real-case.md`, `s07-fork-benchmark.md`. The id is the part
  before the first `-` (`s07`). Ids sort by their number, so `s2` comes before `s10`. Number in the order the
  steps were taken.
- **Figures** go in the folder, usually in `figs/`. Each has a label of its own, the card's id and a letter
  (`s07a`, `s07b`, ...), written large at the figure's top left and at the start of its file name
  (`figs/s07a-residuals.png`). Each panel takes the figure's label and a number in reading order (`s07a1`,
  `s07a2`, ...). Cards name figures and panels by these labels, so that a reader can point at any one. The
  checker treats every image in the folder as a figure that some card must name; its own `flowchart.png` is the
  exception.
- **A file counts as a card** when its header has a `question`. `README.md` is the drawn output: edit the cards,
  never the README.

## Fields

The header is a set of `key: value` lines between two `---` lines. Keys are lower case, a value is one line, and a
comment after two spaces and a `#` is dropped (`data: real   # real | synthetic`).

| Field | When | What to write |
|---|---|---|
| `after` | every card but the first | the id(s) it came from, separated by commas: `s03` or `s03, s05` |
| `date`, `who` | always | the day, and who took the step (a session, a person) |
| `question` | always | one line, ending in `?` |
| `baby step` | before acting | the smallest real check that could answer the question |
| `data` | always | `real`, `synthetic` or `none`; see below |
| `why synthetic` | with `data: synthetic` | why real data cannot answer this question. Check this claim before you write it |
| `figures` | with data | paths relative to the folder, separated by commas; the first one is drawn on the card |
| `found` | after the step | what the output showed, citing the command, file or run |
| `decision` | after the step | `next`, `adopt <commit>`, `drop`, `ask owner` or `open`, then `—` and why; for an adoption, what it costs if wrong |
| `fork` | a fork | `yes` |
| `because` | a fork | the id of the real card that showed the simple way failing |
| `owner` | a fork, once answered | the owner's answer, quoted, with its date |
| `source` | a backfilled card | the record it was rebuilt from |

**`data`.** `real` means the actual thing the work is for: measured data, production records, the real system,
real users' files. `synthetic` means simulated, generated or made-up inputs, mocks and toy examples. `none` means
reading, deciding or asking: no data were run. A synthetic step is fine once a real case has raised a question
that only a known truth can answer, such as an estimator's bias. It is not fine as the first step.

**`decision`.** Its first word sets how the card is drawn: `adopt` (green), `drop` (red), `ask` (orange),
`open` (white, also when the field is missing), and anything else counts as `next`.

## Kinds of card, with examples

**The first card: one real case, fitted and plotted with its residuals.**

```
---
date: 2026-12-08
who: analyst
question: Does the default fit describe one real scan?
baby step: Fit one real scan with the default options; plot the data, the fit and the residuals.
data: real
figures: figs/s01a-one-scan.png
found: Residuals are S-shaped at the line: the fitted centre is off on the points above the edge.
decision: next — test whether the centre moves along the scan
---
```

**A synthetic card, after a real one, with its reason.**

```
---
after: s04
date: 2026-12-09
who: analyst
question: Is the free-centre fit biased at the lowest count rates?
data: synthetic
why synthetic: the bias needs a known true area; no real scan has one, and s04 found the low-rate points disagree
figures: figs/s05a-bias.png
found: Bias below 0.5 % of the area down to 30 counts; the error bars cover the truth in 68 % of replicates.
decision: next
---
```

**A fork, waiting for the owner, then answered.**

```
---
after: s06
date: 2026-12-09
who: analyst
question: Should a benchmark of six background models on simulated scans decide the background?
data: none
fork: yes
because: s06
owner: "no — make the background smooth along the scan, on the real data" (2026-12-09)
decision: drop
---
```

The cards that follow a fork come after the owner's answer. Until the answer is in, the checker lists the fork as
waiting, and fails if a card already follows it.

**An adoption.**

```
---
after: s08
date: 2026-12-10
who: analyst
question: Free centre and smooth background on every real scan?
baby step: Run all scans; compare residuals and the curves with the window sum.
data: real
figures: figs/s09a-all-scans.png
found: Flat residuals on all but two scans (aborted ones); the curves match the window sum within errors.
decision: adopt 4f2a9c1 — the new default; if wrong, the old fit is one option away
---
```

**A backfilled card.** See [backfill.md](backfill.md).

```
---
date: 2026-11-30
who: bench (phase 5)
question: Which fit methods recover an edge step on simulated scans?
baby step: none recorded
data: synthetic
why synthetic: "there are no real scans across an edge" (the bench's notes; 180 existed)
found: The methods ranked; the rule table's row came from this ranking.
decision: adopt the rule table's row
source: the bench's notes and rule table, at commit f71777f
---
```

## What the checks mean

| Message | Meaning | Fix |
|---|---|---|
| synthetic before any real case on its path | the path to this card has no real step | add the real check first, as an earlier card |
| synthetic, and does not say why real data cannot answer | `why synthetic` is missing | say why, after checking what real data exist |
| adopted with no real card on its path | something was adopted on synthetic evidence alone | test it on real data before adopting it |
| a fork without a real card before it | `because` is missing, not real, or not upstream | name the real card, or do that real check first |
| a fork that sNN followed before the owner answered | work went ahead on a fork | record the owner's answer, or move the work out |
| names a figure that is not here / a loose figure | the cards and the figures disagree | name the figure on its card, or delete the file |
| comes after X, which is no card here / comes after itself | `after` is broken | correct the id |

The lists, which do not fail: **open** (the step has no decision yet), **no figure** (a card with data has
nothing to show), and **a fork waiting for the owner**.
