# A faint reflectivity point's error bar: which error model at which background (#448)

**Question** (#448, item 3): is the error bar the reader writes for a faint reflectivity point honest, and if
not, what should be written? The owner (2026-12-04): "the background is often high on faint signal points,
that's the nature of the experiment", then "threshold the background and use the best method for it ... Don't
study this to death, just establish ranges for using each error model."

**Answer.** Today's error bar, √(S + (L+R)/4) counts, is honest from about 3.5 background counts per box. Below
that it is too small, and a point whose three boxes are all empty got σ 0. On real runs that is rare: 95.5 % of
397 faint points sit on 5 or more background counts per box. **The reader now adds one count to each box when the
background boxes average under 3.5 counts, so 3 is in** (`lss_core.errors.LOW_BACKGROUND`, the preference
`ref_low_background` in Preferences, Reflectivity errors; `TwoDDetector.countingParts`; budget errors, the
default; legacy unchanged). Its worst coverage is 65–69 % at every background (aim 68.27 %). No more time is
needed on this question.

## The slides

| Slide | What it shows | Made by |
|---|---|---|
| ![](slide0_real_backgrounds.png) 0 | 19 private runs (138 series): the background under faint points, pooled and run by run. 95.5 % have 5 or more counts per box, 2.0 % have 1–5 and 2.5 % under 1, all in two runs | `tests/tools/ref_low_counts_real.py` (private runs; aggregates only) |
| ![](slide1_is_the_error_bar_honest.png) 1 | How a point's error bar is made, the coverage test on fake points, where today's error bar fails (as low as 39 % at 0.2 counts per box) and why | `tests/tools/ref_low_counts.py` |
| ![](slide2_what_could_be_written.png) 2 | Five error models on seven example points, and their coverage at 0.2, 1 and 25 counts per box | `tests/tools/ref_low_counts.py` |
| ![](slide3_ranges_and_the_rule.png) 3 | The worst and mean coverage of each against the background, the reader's threshold, and the range for each model | `tests/tools/ref_low_counts.py` |

## Ranges for each error model

Worst coverage over true signals 0–30 counts, 4000 synthetic points per case (`ranges.csv`):

| Background per box | A today | D one count added | R the reader now | B FC Gaussian | C FC Poisson |
|---|---|---|---|---|---|
| 0 | 30 % | 65 % | 65 % | 30 % | 67 % |
| 0.2 | 39 % | 68 % | 68 % | 39 % | 69 % |
| 1 | 60 % | 68 % | 68 % | 59 % | 70 % |
| 3 | 64 % | 68 % | 67 % | 64 % | 67 % |
| 5 | 67 % | 70 % | 67 % | 66 % | 66 % |
| 25 | 67 % | 68 % | 67 % | 67 % | 61 % |

- **A, today's error bar:** use from about 3.5 counts per box.
- **D, one count added to each box** (each box's rate as its flat-prior mean n + 1): use up to 3 counts per box.
  It is never 0, and safe (72 % on average at 5 counts, so not used above).
- **B, Feldman–Cousins for a Gaussian bounded at 0:** as good as A from about 5 counts, half as wide near 0. It
  is a range, not one error bar: it belongs in a limits file, not in the reflectivity column. Not written.
- **C, Feldman–Cousins for Poisson counts on a known background:** good below about 5 counts per box, but 61 %
  at 25, because the side boxes only measure the background. Also a range; not written.

A lower threshold: at 1 count per box the rule would keep today's 60–65 % between 1 and 3 counts per box, so the
threshold stays above 3: 3.5, so that a mean of 3 (two boxes of whole counts average in half counts) is in
(`--threshold`).

## What changes in the output

`OUTPUT_DECISIONS.md` (2026-12-04, #448) has the numbers:
- NX school scans 6–9: no point changes (every background is 3.5 or more counts per box).
- 19 private runs: 6.5 % of points fall under the threshold. Most are bright points on a dark background, whose
  σ moves by a median 0.002 %. 17 points move by more than 10 %.

## How to regenerate

    python tests/tools/ref_low_counts.py                 # slides 1-3, coverage.csv, ranges.csv (about 4 minutes; --procs 6 for less)
    python tests/tools/ref_low_counts_real.py --share <the private share>   # slide 0, real_summary.csv (the owner's PC, private runs)

1000 repeats per case is a quick look (`--repeats 1000`, under a minute). Both are in the Tools menu under
Reflectivity patching.

Measured: the synthetic coverage (run), the real backgrounds (run on the owner's PC, 2026-12-04), the NX check
(run). Read only: nothing.
