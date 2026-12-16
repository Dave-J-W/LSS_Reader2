# Does a periodic pattern in the channel widths need to change Fit lines? (LSS_Reader2 #458)

> Moved from xrf-fitbench at 131d980 by LSS_Reader2 #648 (the fit code and its studies back in the reader). The commands and code paths are the reader's (`fitstudies`, `lss_core.fitcore`, `tests/synthetic`). Issue and pull request numbers without a repository are LSS_Reader2's; the bench's are written "xrf-fitbench #N". Revisions named as the code a run used are xrf-fitbench's unless the page says otherwise.

The reader's Fit lines tests the raw counts' sum for channel widths that repeat every 2, 3, 4 or 8 channels
(`lss_core.fitcore.mca_checks.channel_width_pattern`, LSS_Reader2 #419 and #458). It reports what it finds and leaves the fit
unchanged. This study asks whether a found pattern should change the fit. Synthetic data only. Every result below
is a cell of `table.csv`, `clean.csv` or `spectra.csv`, or is worked out from them (a bias over a series error, a
ratio of two cells). The setup's numbers come from the code. The commands at the end remake every file.

![The pattern's exact effect, the bias of Poisson series, and the pulls' SD](fig1_width_pattern.png)

## In short

- **No change to Fit lines: the warning stays a warning.**
- **The pattern moves a line's area by a fixed fraction, whatever the counts.** On these spectra, at the size of
  the real readout's pattern (±2 %), the largest move is 0.08 % on 3 eV channels, 0.15 % on 10 eV channels and
  0.29 % on 20 eV channels (`clean.csv`, as is). At twice that size it is 0.17, 0.30 and 0.57 %.
- **It matters only where a reading is that precise:**
  - **Averaged over the 30 spectra,** the bias exceeds a series mean's counting error only at about 10⁶ counts of
    the line per spectrum. That error is 0.05 % there. At ±2 % the bias is 0.6 series errors on 3 and 10 eV
    channels and 2.0 on 20 eV channels. At twice the size it is 1.6, 1.8 and 3.3. Up to 10⁵ counts it stays
    within 0.6 series errors at ±2 %, and up to 1.0 at twice the size.
  - **One spectrum's own bias** does not average away, and a user's series is a series of one spectrum. At ±2 %
    and 10⁵ counts it exceeds a series' counting error in 0, 1 and 3 of the 30 spectra (3, 10, 20 eV), by up to
    0.56, 1.03 and 2.04 of it (`spectra.csv`). At 10⁶ counts it does so in 6, 7 and 21 of 30, by up to 1.8, 3.3
    and 6.5.
- **A correction helps only where the test finds the pattern.** On 20 eV channels it never does: 0 of 30 seeds,
  even noise-free. The worst cases are exactly where a correction could not act.
- **Of the two corrections, dividing by the found widths is nearly as good as rebinning by the period, and it
  keeps the channels:**
  - At ±2 % and 10⁶ counts, dividing leaves −0.07 and +0.11 series errors (3, 10 eV) against rebinning's −0.09
    and +0.13.
  - At twice the size it leaves +0.30 and +0.67 against +0.20 and +0.56, so about 0.1 series errors behind. As
    is, the spectra read 1.63 and 1.76.
  - Rebinning adds 2 fallbacks over the study (11 against 9).
- **The errors stay honest wherever the bias is small:** up to 10⁵ counts at ±2 %, the pulls' SD is within 0.02 of
  the true widths' as is and divided, and within 0.026 rebinned. For example, at 10⁵: 1.034 against 1.025 at 3 eV,
  and 0.988 against 0.968 at 20 eV.

## What is run

- **Spectra.** `synthetic.mca_widths.make(seed)`, seeds 0–29. Each is a 10 keV spectrum built like a real one,
  with Cu K and other families, escapes, tails, Compton and continuum, and the detector's noise 0.09 keV FWHM.
  Every channel's width is 1 + pattern[i mod 4] × drift(i) + e_i:
  - the pattern is (+2, −1, −2, +1 %) times 0, 1 or 2 (×0, ×1, ×2);
  - its amplitude drifts from 0.7 to 1.3 times across the spectrum;
  - e_i is a random 0.3 % per channel, the same in the pattern-free twin;
  - the channels are 3, 10 or 20 eV wide (4096, 1229 or 614 channels, 12.3 keV in all). The Cu Kα line's σ is
    3.5 channels at 20 eV and 23 at 3 eV (`WidthSpectrum.sigma_channels`, seed 0).
- **Series.** Each series is 10 Poisson spectra, with 10³, 10⁴, 10⁵ or 10⁶ counts of Cu Kα per spectrum, as Fit
  lines reads the noise-free twin.
  - The codes of one case fit the same draws, so they are compared on the same noise.
  - The three pattern sizes are not paired: numpy's Poisson sampler falls out of step when the expected counts
    change. Their exact difference, with no noise, is `clean.csv`.
- **Fit lines** is `lss_core.fitcore.fluorescence.fit_line_series`, as the reader runs it with the line asked for:
  - a box of ±2 detector widths;
  - a quadratic background and Poisson weights;
  - the detector's noise given.
  - XeRay beside it is left out, since it does not change the reader's fit.
- **The codes:**
  - **as is:** today's reader;
  - **divided by the found widths:** when the width test finds period p on the series' raw sum, every count and σ
    is divided by (1 + the found amplitude of its class);
  - **rebinned by the period:** when it finds p, every p channels are summed into one;
  - **divided by the true widths:** the bound of what any correction could do.
  - The first two are the same as "as is" when the test finds nothing.
- **The truth** is each code's own reading of the noise-free twin, per count, fitted at 10⁸ counts and scaled to
  the series' total. The table's bias is the series' mean reading over that truth, less 1, averaged over 30
  series.
- **The series error.** `series_err` is the counting error of a series mean.
  - The width's error, shared by the series' spectra, does not average down. It is about as large again: 0.89 to
    0.99 of `series_err` (`width_err`).
  - So a series mean's whole error is about 1.4 times `series_err`. Every bias quoted here in series errors would
    be about 1.4 times smaller against the whole error, which leaves the verdict on the safe side.
- **The run** is `log.txt`: revision dc6e7fb, 1483 s on 16 cores. The review of 3ea44e2 found that the rebinned
  truth was fitted at each series' own total. At 10³ and 10⁴ counts, three noise-free copies fell back to the
  detector's width and moved that truth by up to 5 %. Fixed, only the rebinned cells changed: at 10³ and 10⁴ the
  bias by up to 0.003 and the pulls' SD by up to 0.12; at 10⁵ and 10⁶ by less than 1e-7 and 1e-5.

## Results

**The pattern's exact effect** (`clean.csv`; noise-free series, 30 seeds). This is the reading over its truth, less
1. "Largest" is the largest in size, with its sign:

| channels | pattern | as is: median / largest | divided by the found widths: largest | true widths: largest | test found |
|---|---|---|---|---|---|
| 3 eV | ×1 | +0.027 % / +0.083 % | −0.009 % | −0.006 % | 30 of 30 |
| 3 eV | ×2 | +0.055 % / +0.166 % | −0.016 % | −0.013 % | 30 of 30 |
| 10 eV | ×1 | +0.029 % / +0.148 % | +0.148 % (the 3 not found) | +0.007 % | 27 of 30 |
| 10 eV | ×2 | +0.060 % / +0.299 % | +0.299 % (the 3 not found) | +0.013 % | 27 of 30 |
| 20 eV | ×1 | −0.065 % / −0.287 % | the same as is | −0.081 % | 0 of 30 |
| 20 eV | ×2 | −0.129 % / −0.570 % | the same as is | −0.162 % | 0 of 30 |

**Poisson series at 10⁶ counts per spectrum** (`table.csv`). Each cell gives the bias averaged over the 30 series,
in series errors, then the pulls' SD (1 is honest):

| channels | pattern | as is | divided | rebinned | true widths |
|---|---|---|---|---|---|
| 3 eV | ×1 | +0.63, 1.056 | −0.07, 1.054 | −0.09, 1.057 | −0.07, 1.054 |
| 3 eV | ×2 | +1.63, 1.059 | +0.30, 1.053 | +0.20, 1.067 | +0.28, 1.053 |
| 10 eV | ×1 | +0.60, 1.077 | +0.11, 1.060 | +0.13, 1.039 | −0.14, 1.042 |
| 10 eV | ×2 | +1.76, 1.124 | +0.67, 1.120 | +0.56, 1.109 | +0.27, 1.038 |
| 20 eV | ×1 | −1.98, 1.160 | as is | as is | −0.49, 1.039 |
| 20 eV | ×2 | −3.32, 1.375 | as is | as is | −0.34, 1.018 |

Without a pattern (×0) at the same counts, the bias is −0.07, 0.00 and −0.27 series errors, and the pulls' SD
1.018, 1.014 and 1.009 (3, 10, 20 eV).

**At 10⁵ counts per spectrum,** the bias of the spectra as they are, averaged over the 30 series, is within 0.55
series errors at ×1: +0.40, +0.55 and −0.52 at 3, 10 and 20 eV. At ×2 it is up to 1.0: +0.15, +0.35 and −1.00.

**χ²/dof** is no guide to which correction is better here. With no pattern at all it is already 59, 217 and 552 at
10⁶ counts (3, 10, 20 eV), so it is set by how far the box's model misses the spectrum. Rebinning puts p times the
counts in each channel, so that miss weighs about p times as much. At 10⁶ counts rebinning's χ²/dof is 2.7 to 4.0
times dividing's.

**What the width test does on these spectra.**
- On 3 eV channels it finds the pattern in every series from 10⁴ counts up. On 10 eV channels it finds 21 to 30
  of 30 there. On 20 eV channels it never does (this study does not measure why).
- It refuses raw counts as scaled in some series: up to 7 of 30 on 10 eV channels (1229 channels), and 2 to 3 of
  30 on 3 eV channels at 10³ counts (4096 channels). That is xrf-fitbench #44.

## The decision

- **Fit lines stays as it is.**
  - Averaged over spectra, the pattern moves its reading by more than a series mean's counting error only at about
    10⁶ counts per spectrum.
  - One spectrum's own bias is at most 0.08 to 0.29 % at ±2 %. That matters only for a series mean of 10⁵ counts
    per spectrum or more.
  - The largest cases are on channels so wide that the width test cannot see the pattern, so no correction keyed
    to the test would act there.
  - The warning remains. It tells the user where per-channel structure comes from, and that a box sum is not
    affected.
- **If a correction is ever added,** it should be "divided by the found widths", off by default:
  - it removes most of the bias where the test finds the pattern, about as rebinning does;
  - it keeps the channels;
  - it adds no fallbacks.
  - A user's real series at very high counts would be the reason to add it. None has been filed (the finish line,
    xrf-fitbench #40).

## How to remake

    python -m fitstudies.width_pattern_fit run --out DIR --reps 30 --jobs 16     # about 25 min on 16 cores
    python -m fitstudies.width_pattern_fit report DIR                              # table.csv, clean.csv, spectra.csv, log.txt here
    python -m fitstudies.width_pattern_fit figures                                 # fig1_width_pattern.png, numbers.csv

Run from the repository root. The run behind these files is recorded in `log.txt`: its revision
and its wall time.
