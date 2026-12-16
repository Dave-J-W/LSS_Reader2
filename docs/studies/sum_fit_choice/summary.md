# Which fit of a series' sum Fit lines uses: the grid and the line test (the owner's decision of 2026-12-05)

> Moved from xrf-fitbench at 131d980 by LSS_Reader2 #648 (the fit code and its studies back in the reader). The commands and code paths are the reader's (`fitstudies`, `lss_core.fitcore`, `tests/synthetic`). Issue and pull request numbers without a repository are LSS_Reader2's; the bench's are written "xrf-fitbench #N". Revisions named as the code a run used are xrf-fitbench's unless the page says otherwise.

The owner's rule of 2026-12-04 (LSS_Reader2 issues 441 and 446) for the reader's line fit, "Fit lines"
(`lss_core.fitcore.fluorescence.fit_line_series`), measured before and after on synthetic data and on the committed public
real blanks only, beside the grid alone (the rule's first part without its line test). The owner chose this code
on 2026-12-05, after the three codes had also been run on the owner's private real data (described in words
only, below). Everything on this page is remade by the commands at the end.

## In short

- **The problem.** Fit lines fits the sum of a series of spectra to find the line's shape (its width and centre),
  then reads every spectrum with that shape. The fit of the sum started from one guess and kept wherever the
  optimiser stopped. The optimiser's step-by-step path depends on the last digits of the numerical library, so two
  computers could stop in different places. The same series could then be read from the line on one computer and
  fall back to the detector's width on another: in the study's 2160 series, 6 or 7 series changed their decision
  between three numerical builds, and a flipped series' mean reading moved by up to 15 times its error (51 on a
  real blank with no line).
- **The rule (now in the code).** (1) The sum is fitted from a fixed list of 13 starting guesses, and the fit with
  the lowest chi-square among the fits that are acceptable is kept, which no longer depends on where one start's
  path stopped. (2) The sum's
  own line shape is then used only where it describes the sum better than a line at the detector's width does, by
  a chi-square margin of more than 25 (about 5 standard deviations). Otherwise the series is read with the line
  at the detector's width (the fallback). A fit never refuses: every series gets a number with an error.
- **Machine independence.** After the rule, no decision differs between either of two other builds and the
  bench's (0 of 2160 series), and every area agrees with the bench's within 9 parts per million. That is three
  builds on one machine (two OpenBLAS kernels, and the reader's Python), not every computer. Bit-for-bit equality
  is not possible (below).
- **The grid alone** (without the line test) is not quite machine-independent: 1 decision of 2160 differs between
  two builds (a real blank with no line, read as a line on one and at the detector's width on the other, its mean
  reading moving by about 2 errors of that mean), and the other areas agree within 1.6e-4 of themselves. So the
  grid's pick can still differ between builds: on one, the sum's line kept is 0.90 × the detector's width; on the
  other, a minimum the width check refuses. With the line test that series falls back on both (its line lowers
  the chi-square by 5.5, not 25). The grid alone keeps the wide weak line below (−4.8 % at 600 counts per
  spectrum). But it reads the weakest real-blank lines higher than before (median +48 % against +23 %), finds a
  line in more real blanks that have none (37 of 144 against 22), and in 13 of the 240 synthetic series with no
  line (before: 12).
- **Better.** A line as wide as the detector makes it is now read without bias at 600 counts per spectrum (+2.7 %
  before, −0.0 % now), and its errors are honest without the width's error (pull spread 0.97; before 0.98 only
  with the width's error added, 1.11 to 1.16 without). On the real blanks, weak lines read closer to the truth:
  the median error at a line of 0.3 times the background's counts in the box went from +12 % to +7 %, and the
  series more than 50 % off from 23 to 10 of 144.
- **Worse, and the owner's decision.** A line wider than the detector makes it (here 1.4 times) and weak enough
  that the margin of 25 is not reached (below about 6000 counts per spectrum in this set) is now read at the
  detector's width: about 47 % low, and its errors do not cover that (pulls of −1.8 and −3.9). At 1500 counts the
  few series that do pass the test (15 of 200) are those whose noise made the line look wider still (their sum's
  line a median 1.60 times the detector's width): they read high, a median +45.5 %, the other 185 −46.9 %. The
  −3.9 is a mix of the two. The grid alone and
  the other reading of the rule (the line kept where it beats the background alone by 25) both avoid that loss,
  but read the weakest real-blank lines high (median +48 % instead of +19 %). The owner chose the rule once it had
  also been measured on the owner's real data, where the wide weak line did not occur: see "The owner's
  decision".

## The words used here

- **Spectrum**: one measurement of counts per energy channel (0.01 keV wide here) from the detector.
- **Series**: 10 spectra of the same sample, read together; **the sum**: the channel-by-channel sum of a series.
- **Line**: the peak an element makes at its energy (here copper's K-alpha line at 8.05 keV, the strongest of its
  K lines); its **area** (in counts) is what Fit lines reads.
- **Box**: the energy range Fit lines fits, two detector widths either side of the line asked for.
- **Detector width**: the full width at half maximum of a line as the detector makes it at that energy, from
  its electronic noise (0.12 keV here) and the statistics of the silicon (`fluorescence.detector_fwhm`): 0.182 keV
  at 8.05 keV.
- **The sum's line** (the free-width fit): the sum fitted with the line's height, width and centre free and a
  quadratic background; every spectrum is then read with that width and centre, its height free.
- **The fallback**: every spectrum fitted with the line at the detector's width at the energy asked, only its
  height and the background free. It is what Fit lines gives where it does not use the sum's line.
- **Chi-square** (written χ² in the figures): the sum over the box's channels of ((data − fit) / the data's
  error)²; smaller is a better description. **The chi-square drop**: how much lower the free-width fit's
  chi-square is than that of a simpler fit of the same sum. With no real difference, the two extra free numbers
  of the free-width fit lower it by about 2 on average.
- **Acceptable (ok) fit**: every peak with a height above zero, its width inside the allowed range, its centre not
  at the box's edge. **The width and centre check** (`credible_line`): the sum's line between 0.5 and 2.5 times
  the detector width wide and within half a width of the energy asked.
- **Starting guess (start)**: where the optimiser begins; **the grid**: the fixed list of starts (below).
- **The grid alone**: this code with the line test switched off (`run --no-line-test`; the code `grid only` in
  `series.csv`), the code the owner chose first.
- **Truth**: what the data were made with. Synthetic: the line's counts. Real blanks: the photons of a line added
  to a real measured blank, times the fit's own factor on a noise-free copy (the clean twin: the same line, no
  blank, a flat count), so that a fit is judged against what it reads on perfect data.
- **Relative error**: a series' mean reading over the truth, less 1. **Pull**: one spectrum's (reading − truth)
  divided by its stated error; honest errors give pulls with mean 0 and spread (standard deviation) 1. Where the
  width was fitted on the sum, its own uncertainty (`width_err`) is added to the error in quadrature.
- **Real blanks**: the ten clean public real blanks committed in `data/mca_scatter` (measured water and scatter
  spectra with no element line of interest), thinned to 1000 or 3000 counts in the box; a synthetic line family is
  added at a **level** of 0, 0.1, 0.3, 1 or 3 times those counts.
- **Kernel, build**: the numerical library (OpenBLAS) picks machine code for the processor it runs on; the bench
  sets the choice with `OPENBLAS_CORETYPE` (Haswell or Sandybridge) to stand in for two computers. **The bench's
  environment**: the fitting Python of this repository; **the reader's environment**: the reader's Python, with
  pip's OpenBLAS build.

## What the code does now

1. **The grid** (`lss_core.fitcore.peaks._fit_group`, used for the sum of a series): the fit starts from the guess as
   found, then from 12 fixed starts: every free centre at the energy asked and an eighth of the box either side,
   every free width at 1/16, 1/8, 1/4 and 1/2 of the box's span (0.25, 0.5, 1 and 2 detector widths), each start
   with the best heights and background for its shape. Of the acceptable results the lowest chi-square is kept;
   results within 0.001 of it count as the same minimum and the first in the list is kept, so that the last
   digits of the optimiser's path do not choose among them (between minima further apart they still can: the
   grid alone's one flip below). The sum's fits stop at a tolerance of 1e-12 instead of 1e-8: with
   the looser one, a weak wide line's width stopped up to 7e-4 of itself short of the minimum, by an amount that
   differed between builds.
2. **The line test** (`lss_core.fitcore.fluorescence.fit_line_series`, `line_delta_chi2`, `LINE_DELTA_CHI2 = 25`): the
   sum's line is used only where it passes the width and centre check and its chi-square is more than 25 below
   that of the sum fitted with the line at the detector's width at the energy asked (the fallback's shape, its
   height and the background fitted). Otherwise the fallback. Fit lines reports the drop as `delta_chi2` and the
   reason in its fallback words.

## The figures

- `fig1_one_sum.png`: one series (the case reported in LSS_Reader2 issue 446: a line 1.4 times the detector
  width, 1500 counts per spectrum) and the four fits that compete for its sum, each with its residuals: the old
  code's stop on the bench's build (a peak at the box's edge, not acceptable, so the series fell back), the
  sub-channel spike reported from another computer, the line the grid finds (1.18 times the detector width,
  reading −31.9 %), and the line at the detector's width (reading −48.5 %). The grid's line lowers the chi-square by
  5.4 only, so the rule reads the series at the detector's width, on each of the three builds measured.
- `fig2_line_test.png`: for every series of the study, the chi-square drop of the sum's line against the line at
  the detector's width (the rule, panel A) and against the background alone (the alternative, panel B), with the
  threshold of 25. A line at the detector's width never passes A (at most 12.6); a line 1.4 times wider passes at
  6000 counts (all 200) and mostly not at 1500 (15 of 200).
- `fig3_readings.png`: what every series reads against its truth, before the rule, with the grid alone, after
  the rule, and with the alternative: the synthetic cases (each series' mean reading, panel A, and the pulls, B), the real blanks by line
  level (C) and with no line (D: the mean reading over one spectrum's error, as the truth is 0; honest errors
  give a spread of about 0.32 there, 1/√10).

Each figure states how each number is made and what it does not show; points beyond an axis are drawn at the edge
and counted. `numbers.csv` holds every value drawn; `series.csv` every series (before, after and the grid alone,
7 significant digits); `kernels.csv` the comparison of builds.

## Results

### Synthetic lines (200 series of 10 per case, copper K-alpha on a curved background)

Median relative error of the series' mean readings, and the pulls of all 2000 spectra of a case (mean ± spread,
the width's error included):

| line width, counts per spectrum | before: median error, pulls | grid alone: median error, pulls | after: median error, pulls, series read at the detector's width | alternative: median error, pulls |
|---|---|---|---|---|
| 1.0 × the detector's, 600 | +2.7 %, −0.04 ± 0.98 | +2.7 %, −0.04 ± 0.98 | −0.0 %, +0.00 ± 0.97, 200 of 200 | +2.7 %, −0.04 ± 0.98 |
| 1.0 ×, 1500 | +0.8 %, −0.02 ± 0.98 | +0.8 %, −0.02 ± 0.98 | +0.1 %, +0.01 ± 0.97, 200 | +0.8 %, −0.02 ± 0.98 |
| 1.0 ×, 6000 | +0.1 %, +0.00 ± 0.98 | +0.1 %, +0.00 ± 0.98 | +0.0 %, +0.01 ± 0.98, 200 | +0.1 %, +0.00 ± 0.98 |
| 1.4 ×, 600 | −5.7 %, −0.47 ± 1.11 (15 fell back) | −4.8 %, −0.45 ± 1.10 (12) | **−47.0 %, −1.80 ± 0.97**, 200 | −7.0 %, −0.50 ± 1.14 (19) |
| 1.4 ×, 1500 | +0.2 %, −0.19 ± 1.02 (1) | +0.2 %, −0.17 ± 0.98 (0) | **−46.7 %, −3.92 ± 1.66**, 185 | +0.2 %, −0.17 ± 0.98 (0) |
| 1.4 ×, 6000 | −1.1 %, −0.12 ± 1.00 | −1.1 %, −0.12 ± 1.00 | −1.1 %, −0.12 ± 1.00, 0 | −1.1 %, −0.12 ± 1.00 |

Without the width's error, the pulls of the lines read from the sum spread 1.11 to 1.48: that error is needed
where the width is fitted.

### No line (120 series of 10 on the curved background, 120 on a flat one)

Every series is read at the detector's width after the rule (before: 12 of the flat background's read a "line"
from the sum; the grid alone: 4 of the curved background's and 9 of the flat's); after the rule, the readings
over their errors: mean −0.03 to +0.01, spread 0.98 to 0.99.

### Real blanks (720 series: 10 blanks, 2 or 3 lines each, 2 count levels, 5 line levels, 3 series each)

| line level (× the box's counts) | code | read from the sum's line | median error | middle 68 % | series beyond ±50 % |
|---|---|---|---|---|---|
| 0.1 | before | 79 of 144 | +23.0 % | −33 to +116 % | 73 |
| 0.1 | grid alone | 105 | +48.3 % | −33 to +156 % | 88 |
| 0.1 | after | 32 | +19.4 % | −27 to +103 % | 62 |
| 0.1 | alternative | 102 | +48.3 % | −32 to +156 % | 88 |
| 0.3 | before | 138 | +12.2 % | −18 to +47 % | 23 |
| 0.3 | grid alone | 138 | +12.2 % | −18 to +47 % | 23 |
| 0.3 | after | 38 | +7.4 % | −18 to +38 % | 10 |
| 0.3 | alternative | 138 | +12.2 % | −18 to +47 % | 23 |
| 1 | before | 144 | +2.6 % | −7 to +12 % | 0 |
| 1 | after | 51 | +2.3 % | −6 to +10 % | 0 |
| 3 | before | 144 | +0.7 % | −2 to +4 % | 0 |
| 3 | after | 84 | +0.8 % | −2 to +3 % | 0 |

At levels 1 and 3 the grid alone and the alternative are the same as before. With no line added, 22 of 144
series are read from the sum's line before and after (the blanks' own small lines), 37 with the grid alone and
24 with the alternative; the spectra's readings over their errors are about the same in all four (mean +0.37
to +0.38, spread 1.78 to 1.80). Pooled over the 10 blanks, the spectra's pulls spread 1.7 to 2.3 at each line
level, before and after (before 1.80 to 2.33, after 1.71 to 2.12), but within a series only 0.81 to 0.93: the
excess is an offset that differs between blanks and lines, not errors too small. After the rule, for example,
Ti K on E6.1-b reads about −5 errors off on average at lines of 0.3 and 1 times the box's counts, La L on E6.1-d
+5.4 at 3 times, Cu K on E9.2-b within −0.6 to +0.4 at every level. Widening the errors would not mend that; it
is a bias of those blanks' fits, a matter apart from this rule. Of the 720 series, 310 went from the sum's line to
the fallback, 10 the other way, and 108 kept their decision with other words.

### The same numbers on three builds

Each run against the bench's environment with the Haswell kernels, same code, same data (`kernels.csv`; the
other two builds were each compared with that one, not with each other). The area columns are over the series
whose decision is the same on both builds:

| run | series whose decision differs | of the others, series whose areas differ by more than 1e-4 of themselves | largest difference of an area among them |
|---|---|---|---|
| before, bench, Sandybridge kernels | 7 of 2160 | 11 | 198 % |
| before, reader's environment, Haswell | 6 | 10 | 198 % |
| after, bench, Sandybridge kernels | **0** | **0** | 8.8e-6 |
| after, reader's environment, Haswell | **0** | **0** | 8.9e-6 |
| grid alone, bench, Sandybridge kernels | 1 | 2 | 1.6e-4 |

An area's difference is |a − b| / max(|a|, |b|) for one spectrum's area on the two builds, so at most 200 %: the
198 % is one spectrum of a real blank with no line (E6.1-b, Ti K) whose near-zero area changed sign, a move of
6.8 of its errors. A series whose decision differs moves more (from the runs' spectra, not committed): before the
rule, a flipped series' mean area moved by up to 15 errors of that mean on the synthetic series (3.06 to 10.41,
+240 %, a line 1.4 × the detector's width at 600 counts), and by 51 on a real blank with no line in the reader's
environment. The grid alone's one flipped series is a real blank with no line: its mean reading is 0.81 of one
spectrum's error on one build and 0.12 on the other, about 2 errors of the series' mean apart. The grid alone was
not run in the reader's environment.
After the rule, the words of the fallback's reason still differ in 65 to 67 series (numbers in them printed to
three digits), and its first label in 3 to 4 noise series (no line, or a line at 0.1 of the background): those
fall back either way, with the same number. Bit-for-bit equality between builds is not possible: even the
fallback, whose heights come from a linear fit, differs in the last digits (about 1e-11) between builds.

### Time

Measured alone on 12 processes when the rule was first written (the same numbers on this set as this code):
the 2160 series took 102 to 106 s before the rule, 149 to 187 s after (1.4 to 1.8 times), from the 13 starts and
the tighter tolerance. The runs on this page were made three at a time on 8 processes each, beside another
session's work, so their times measure the shared machine more than the code: before 260 to 266 s, after 343 to
356 s (926 s with `--extra`, which also fits the alternative), and the grid alone, two at a time, 244 to 247 s.

## The owner's decision (2026-12-05)

The owner's words of 2026-12-04 were that the free-width line is kept only where its chi-square is lower than
"the detector-width fit's" by more than 25. That is what the code does. Its measured cost is the wide weak line: a
line 1.4 times the detector width at 600 or 1500 counts per spectrum reads 47 % low with errors that do not say
so. The study also measured the other reading (the line against the background alone, kept where it lowers the
chi-square by more than 25): it reads those lines within 7 %, but on real blanks it uses the sum's line in many
weak series where the line test does not, and reads them high.

On 2026-12-05 the owner answered three times, each on more measurements:

1. **The grid alone, without the line test**, chosen from a figure of LSS_Reader2 #459's study that had left the
   grid out (the error was the bench's, not the owner's).
2. **Hold, and measure more**, once the grid alone was measured here (in the tables and in fig3,
   `run --no-line-test`). It is nearly machine-independent too, but it reads the weakest real-blank lines higher
   than before (the tables above), and more blanks with no line read one.
3. **The grid and the line test (this code)**, once the three codes had been run on the owner's own real data: one
   run, and real water blanks. Those data are private: neither their numbers nor their
   results are published here.

The wide weak line's cost stays where a real line is wider than the detector makes it and weak: two lines closer
than the detector resolves, or a detector whose width is wrong (since #459 Fit lines measures it from the run
where it can). Possible later steps, none decided:

1. the fallback's error widened where the sum's line is wider than the detector's, so that the 47 % is at least
   inside the error;
2. a lower margin than 25 against the detector's width. A synthetic line at the detector's width reached at most
   12.6 here, and the 13 synthetic series with no line whose sum's line passes the width and centre check at most
   9.5 (two that the check refuses reach 16.8 and 25.6). But on the real blanks, series whose sum's line
   passes the width and centre check lie between 12.6 and 25 too: 3 of the 144 with no line (a margin just above
   12.6 would have 25 of them read a line, not 22), and 15 at a line of 0.1 times the box's counts. What a lower
   margin would do to their readings is not measured here.

## How to remake this page

From the repository root, in the fitting environment (`OPENBLAS_CORETYPE` chooses the kernels; the reader's
environment is the reader's Python):

    python -m fitstudies.sum_fit_choice run --out RUNS/before_haswell --fitcore 60389e1e
    python -m fitstudies.sum_fit_choice run --out RUNS/after_haswell --fitcore 19145d85 --extra
    python -m fitstudies.sum_fit_choice run --out RUNS/grid_haswell --fitcore 19145d85 --no-line-test
    (each again with OPENBLAS_CORETYPE=Sandybridge, and before and after in the reader's Python, without --extra)
    python -m fitstudies.sum_fit_choice report --before RUNS/before_haswell --after RUNS/after_haswell \
        --grid-only RUNS/grid_haswell \
        --kernels after:bench-Haswell=RUNS/after_haswell,after:bench-Sandybridge=RUNS/after_sb,...,grid:bench-Sandybridge=RUNS/grid_sb
    python -m fitstudies.sum_fit_choice figures

0e8e5f1 is xrf-fitbench's main before the change (with LSS_Reader2 #459's measured width and #365's edge
lines); on this set it gives the same numbers as the code the rule was first measured against. The committed runs
were made in xrf-fitbench: the before at 0e8e5f1, the after and the grid alone in the working tree of xrf-fitbench
921ac2e, the merge that brought the rule. In the reader the same fit code is `lss_core/fitcore` at 60389e1e (before,
`BEFORE_REV`) and at 19145d85 (the rule's sync), file for file, which the commands above name. A run takes 2 to
3 minutes on 12 processes alone (10 with `--extra`). In `kernels.csv`, "working tree" is the code of the commit
that brought this page to this version, and "no line test" marks the grid alone.

## The bench's pages this moves, not rerun here

The rule changes the reader's own fits (the bench's methods `p1`, `p1p3` and their `+credible` forms, and every
engine that calls `fit_line_series` or `peaks.fit_series`) wherever a series' sum was fitted with its width free.
The pages built on them were not rerun with this change: each is a long run of its own, and this page measures
the change on the same synthetic and public sets they use. They are:

- the shootout's reader rows (xrf-fitbench's `docs/studies/xrf_shootout`: its tables, blank tables and the X figures);
- the bench's catalogue, rule table and recommender (xrf-fitbench's `docs/studies/fitbench`: `catalog.md`, `rules.json`,
  `recommender.md`, the reader ladder, the series priors, the new-energy blanks), and from the rule table the
  reader's copy `lss_core/fitcore/data/fit_rules.json`;
- the shootout's walkthrough, pathologies, replicates and tuning pages, and the MCA fit gauntlet
  (xrf-fitbench's `docs/studies/mca_fit`), where they read the reader's fits.

One consequence beyond the numbers: `fit_line_series_recommended` (experimental, off by default) passes over a
method whose result fell back. The reader's fits the shipped rule table reaches are mostly plain `p1p3` or `p1`,
which run without the check and so without the line test: they fall back only where the sum cannot be fitted at
all (no acceptable result from any start). On a series whose line is as wide as the detector makes it, Fit lines' default now reads
the detector's width, but the recommender reads the sum's own shape wherever it reaches one of those: a probe of
three synthetic series of this page's kind (a line at the detector's width, 600 counts per spectrum) gave exactly
the free shape's number for time series, XFNTR and detection limit with the noise not set. With the noise set, the
time-series and detection-limit cells reach `p1p2p3` first, the detector's width. Whether the recommender's plain
fits should carry the line test is not decided here (xrf-fitbench #31).

Their tests in xrf-fitbench's `tests/` pass with the change (the pinned counts of `tests/test_fitbench_credible.py` were
measured again in the reader's environment). When the code is brought into LSS_Reader2, its decisions file
(`docs/OUTPUT_DECISIONS.md`) needs a row with this page's before and after numbers, and the reader's own tests
that pin a sum-fit number may move.
