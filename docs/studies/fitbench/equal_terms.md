# Equal terms: does each choice help or hinder?

Written by the fitbench program from the equal-terms grid's results; not edited by hand (the command, the method ids and the code behind each step are in the appendix at the end). Each engine starts from a base and changes one choice at a time. Every change is scored against its base on the same spectra, condition by condition, by the experiment type's own win condition. How a verdict is made is at the end, with a worked pair.

## The bases

Each engine's base makes the same choices as its reference method, except the error, which comes from the fit (for XeRay, Larch and PyXRF). It is run through the tuned version of the engine's fit, which has a setting for every choice, so each change keeps every other setting the same. For PyMca the untuned fit is the same computation as the base. For XeRay and Larch the untuned fit differs from the base only in the error it reports, so it appears below as that change. For PyXRF the untuned fit is a different computation, so its one different choice (no error reported) cannot be made as one factor and is listed as not runnable.

The second grid run adds a second base for the reader and Larch, fitting each spectrum alone with the other choices of the first base, and changes one choice at a time from it too.

The third grid run adds two new engines, in the fitting environment: the template fit (a blank measured apart from the data as the shape of the excitation scatter, under a Gaussian line, by Poisson likelihood) and the Bayesian fit (the posterior of the line's photons under the reader's model, sampled by a Metropolis chain). The fourth adds Sherpa, X-ray astronomy's fitting library, run in its own environment so that installing it cannot change the fitting environment. Sherpa has two bases: Cash's statistic (the Poisson likelihood) on a quadratic, and on the measured blank. The W statistic needs the measured blank as its background, so it is one choice changed from the second base, not from the first. Every run fits the same spectra: the same seed and the same arguments per bench.

The measured blank of the template fit and of Sherpa has the data's exposure on both benches. On the synthetic spectra it is an independent draw of the excitation scatter alone, one per replicate series, so a bias over the replicates averages over the blank's own noise. On the real blanks it is the other blank measured at the same beam energy, thinned to the data's exposure, a fresh thinning per replicate; but there is only that one other blank, so part of its noise is shared by every replicate, and a bias there rests partly on that one measurement. No error on the page adds the blank's noise by default (the defaults reproduce recorded values). The same exposure is not the same excitation scatter: the two blanks at 10 keV differ by about 1.9 times in the line's box at the same live time (the other pairs by under 20 %). The template fit and Sherpa's Cash fit on the blank fit its scale; Sherpa's W statistic takes the exposure ratio as stated, so it is biased there.

Settings that are not choices are measured too, each one setting changed from the base, and listed with the changes as "a setting that is not a choice": for the template fit a ten times longer blank, the blank smoothed over 5 channels, and the blank's counting noise added to the error; for the Bayesian fit Jeffreys' prior on the area instead of a flat one. The ten times longer blank is ten blanks of the data's exposure summed on the synthetic spectra; on the real blanks it is the other blank thinned ten times less, which gives a number only where that blank holds enough counts (a thinning of at most 1). The blank's counting noise is added to the error to first order, which falls short where the line's box holds few counts: about 0.73 times the spread over redrawn blanks on a sparse box at one exposure (about 1 times at ten exposures, or on a fuller box).

| Engine | Base | Runnable changes from it (synthetic / blanks) | Grid run |
|---|---|---|---|
| reader | its reference method's choices | 4 / 4 | first grid run |
| XeRay | its reference method's choices | 3 / 3 | first grid run |
| PyMca | its reference method's choices | 4 / 4 | first grid run |
| PyXRF | its reference method's choices | 3 / 3 | first grid run |
| Larch | its reference method's choices | 4 / 3 | first grid run |
| reader | from each spectrum fitted alone | 4 / 4 | second grid run |
| Larch | from each spectrum fitted alone | 3 / 0 | second grid run |
| Template fit | its reference method's choices | 4 / 4 | third grid run |
| Bayesian fit | its reference method's choices | 4 / 4 | third grid run |
| Sherpa | its reference method's choices | 2 / 2 | fourth grid run |
| Sherpa | from Cash's statistic on the measured blank | 1 / 1 | fourth grid run |

## The runs

- Synthetic spectra, first grid run: scored below.
- Real blanks with a synthetic line, first grid run: scored below.
- Synthetic spectra, second grid run: scored below.
- Real blanks with a synthetic line, second grid run: scored below.
- Synthetic spectra, third grid run (the template fit and the Bayesian fit): scored below.
- Real blanks with a synthetic line, third grid run (the template fit and the Bayesian fit): scored below.
- Synthetic spectra, fourth grid run (Sherpa, in its own environment): scored below.
- Real blanks with a synthetic line, fourth grid run (Sherpa, in its own environment): scored below.
- Synthetic spectra, the experiment types' series, with the methods of the first grid run: scored below.
- Real blanks with a synthetic line, the experiment types' series, with the methods of the first grid run: scored below.
- Synthetic spectra, the experiment types' series, with the methods of the second grid run: scored below.
- Real blanks with a synthetic line, the experiment types' series, with the methods of the second grid run: scored below.
- Synthetic spectra, the experiment types' series, with the methods of the third grid run: scored below.
- Real blanks with a synthetic line, the experiment types' series, with the methods of the third grid run: scored below.
- Synthetic spectra, the experiment types' series, with the methods of the fourth grid run: scored below.
- Real blanks with a synthetic line, the experiment types' series, with the methods of the fourth grid run: scored below.

Where a change is in both runs of a bench (PyXRF, escape peaks: ignored → modelled in the fit), the second run's pairs replace the first's, since its code changed after the first run (PyXRF's Si escape now keeps the first fit when the escape ratio clamps to 0); every pair compares two methods of one run.

The synthetic bench runs every condition, 20 series per condition (10 spectra each, except the series-length conditions), and every XFNTR curve with 10 repeats; the blanks bench the five held-out blanks, 20 series of 10 spectra per condition. On the blanks bench Larch fitting each spectrum alone is left out: it takes hours there.

The experiment types' runs fit the same methods as each grid run on series of their own, each type by its own tool and seed stream: the time series, a line that decays over 20 series of 10 spectra per condition; the detection limit, 20 replicates of 10 spectra per condition, bare and at 10, 30, 100 and 300 photons of the line; EXAFS, 20 scans of 80 spectra across a K edge per condition, on the synthetic spectra only. On the synthetic spectra they also fit the XFNTR curves again, with the same draws as the grid run, for the pulls of each point the grid's curves lack. On the real blanks they use the five held-out blanks. Their pairs are made within one types run, as the grid's are within one grid run. The time series and the detection limit are judged twice, in sections of their own: from the types runs (the rate; false alarms, power and calibrated p-values), and from the grid runs as before (each spectrum's estimate; the false signal).

## Words used here

- **Base**: an engine's starting method; every change is scored against it.
- **Variant**: the base with one choice changed.
- **One factor**: a change that alters one choice and leaves every other setting as the base has it.
- **Setting**: a value the tuned fit lets one set (a window width, a background, the weights); a choice is made by its settings.
- **The series step**: fit the sum of a series' spectra first and take the line's width and centre (and, for some engines, more of the shape) from it, then fit each spectrum with those held. Its opposite is each spectrum fitted alone.
- **Pull**: (estimate − truth) / the error the fit reports. If the errors are honest the pulls have an SD of 1 (the pull SD).
- **XFNTR and Qz**: X-ray fluorescence near total reflection, a curve of the line's intensity against Qz, the momentum transfer normal to the surface (set by the incidence angle); one spectrum per point.
- **SNIP strip**: a background estimate that clips the peaks away step by step over a given number of channels, subtracted before the fit.
- **se₁, se₂**: the standard errors of a score on the base (1) and on the variant (2).

## XFNTR curve (fluorescence against Qz)

Win condition: Worst point and chi-squared of the shape after one free scale; honest errors per point.

Scores: worst point, chi-squared of the shape, pull SD, failure rate.
Judged here: the worst point of the curve, the chi-squared of its shape, the pull SD, the failure rate.

The pull SD is of every strong point (at least 100 photons) of every repeat, after the curve's one free scale: the same curves fitted again by the experiment types' run of the same grid part, with the same draws (xfntr/series_robust.csv), since the grid's committed curves have no pulls. Where that run has no such file, the pull SD is not judged, and the line under each bench's table says so.

A verdict that rests on the worst point alone is marked indicative.

### Synthetic spectra

From the curve scores (with the curves' points and their pulls); each count is a number of curves.

The level columns are empty: a curve carries only the series level (its conditions change along the curve), not the condition levels the other types are broken down by.

The pull SD per point, by grid run: first grid run, judged from the pulls of the experiment types' run of the same part; second grid run, judged from the pulls of the experiment types' run of the same part; third grid run, judged from the pulls of the experiment types' run of the same part; fourth grid run, judged from the pulls of the experiment types' run of the same part.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 0 | 5 | 0 | 3 | 0 |  |  | indicative: resting on the worst point alone (2) |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 1 | 3 | 0 | 4 | 0 |  |  | indicative: resting on the worst point alone (1) |
| reader, series: the series step → each spectrum fitted alone | 0 | 8 | 0 | 0 | 0 |  |  | indicative: resting on the worst point alone (1) |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 0 | 8 | 0 |  |  |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 1 | 6 | 1 | 0 | 0 |  |  | indicative: resting on the worst point alone (2) |
| XeRay, series: each spectrum fitted alone → the series step | 5 | 1 | 2 | 0 | 0 |  |  |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 0 | 5 | 0 | 3 | 0 |  |  |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 7 | 1 | 0 | 0 | 0 |  |  |  |
| PyMca, background: a SNIP strip → a polynomial | 2 | 5 | 1 | 0 | 0 |  |  |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 2 | 0 | 6 | 0 | 0 |  |  |  |
| PyMca, line width: fixed at the stated resolution → free | 5 | 2 | 1 | 0 | 0 |  |  |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 8 | 0 | 0 | 0 | 0 |  |  |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 1 | 4 | 1 | 2 | 0 |  |  |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 0 | 6 | 2 | 0 | 0 |  |  | not recommended for this type |
| Larch, line width: fixed at the stated resolution → free | 1 | 4 | 1 | 2 | 0 |  |  |  |
| Larch, series: the series step → each spectrum fitted alone | 0 | 4 | 4 | 0 | 0 |  |  | the variant gives no pull SD (4) |
| Larch, error on the line area: from the fit → no error stated | 0 | 8 | 0 | 0 | 0 |  |  | the variant gives no pull SD (8) |
| PyXRF, escape peaks: ignored → modelled in the fit | 0 | 0 | 0 | 8 | 0 |  |  |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 4 | 1 | 3 | 0 | 0 |  |  | indicative: resting on the worst point alone (1) |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 0 | 3 | 0 | 5 | 0 |  |  |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 8 | 0 | 0 | 0 | 0 |  |  | indicative: resting on the worst point alone (1) |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 0 | 8 | 0 |  |  |  |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | 2 | 3 | 3 | 0 | 0 |  |  | not recommended for this type; the variant gives no pull SD (2) |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | 3 | 1 | 4 | 0 | 0 |  |  | the base gives no pull SD (3) |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 4 | 0 | 4 | 0 | 0 |  |  | the base gives no pull SD (4) |
| Template fit, series: the series step → each spectrum fitted alone | 0 | 7 | 0 | 1 | 0 |  |  | indicative: resting on the worst point alone (6) |
| Bayesian fit, line width: free → fixed at the stated resolution | 0 | 4 | 0 | 4 | 0 |  |  | indicative: resting on the worst point alone (3) |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 1 | 3 | 0 | 4 | 0 |  |  | indicative: resting on the worst point alone (1) |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 7 | 1 | 0 | 0 |  |  |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 5 | 1 | 0 | 2 | 0 |  |  | indicative: resting on the worst point alone (5) |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 4 | 0 | 0 | 4 | 0 |  |  | indicative: resting on the worst point alone (3) |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 0 | 0 | 0 | 8 | 0 |  |  |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 1 | 0 | 0 | 7 | 0 |  |  | indicative: resting on the worst point alone (1) |
| Sherpa, background: a polynomial → a measured blank as template | 4 | 3 | 0 | 1 | 0 |  |  | indicative: resting on the worst point alone (3) |
| Sherpa, series: the series step → each spectrum fitted alone | 1 | 4 | 2 | 1 | 0 |  |  | indicative: resting on the worst point alone (5) |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 6 | 1 | 0 | 1 | 0 |  |  | indicative: resting on the worst point alone (6) |

### Real blanks with a synthetic line

This bench has no data of this type.

## Burn test / time series

Win condition: Bias and precision of the trend (the rate of the line's change over the series); honest pulls of the rate. Scored on a line that decays over a series (tests/tools/xrf_trend.py).

This type is judged in 2 sections, each from its own data: the rate over the series (the experiment types' runs); each spectrum's estimate (the grid runs).

### The rate over the series (the experiment types' runs)

Judged from the experiment types' runs (trend/trend_scores.csv): one rate per series of a line that decays, the series' own spectra.

Scores: rate bias, rate precision (SD), rate pull SD, failure rate.
Judged here: the rate's relative bias (fitted rate / true rate − 1), the rate's SD over series, the rate's pull SD, the failure rate.

Each method fits each spectrum of a series in which the line decays as N0 exp(−t/τ); the rate is r of estimate = A exp(−r t), fitted by nonlinear least squares weighted by 1 / the stated error², its error from that fit (not the slope of ln(estimate), whose weights use the noisy estimate and bias the rate low). The weights do not depend on the estimate where the stated error does not; where the error is drawn from the data they do: with the error √(observed counts) the rate comes out +4.4 % high at N0 = 30 (measured on 2000 series). A series whose points do not all state an error (PyXRF's and Larch's plain ids state none) is fitted by the same fit with equal weights: it gives a rate bias and a rate precision, its error from the residuals, but no rate pull SD (trend_scores.csv's unweighted_series counts such series). The failure rate is the points with no number out of all the series' points; an estimate ≤ 0 is kept.

#### Synthetic spectra

From the rate of a line that decays over a series (xrf_trend.py); each count is a number of series conditions.

The level columns are empty: this type's conditions are not broken down by the condition levels.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 1 | 0 | 1 | 4 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 1 | 0 | 1 | 4 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| reader, series: the series step → each spectrum fitted alone | 0 | 4 | 1 | 1 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 1, tailed 1; calibration exact 4 |  |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 1 | 1 | 4 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 2 | 0 | 1 | 3 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector gaussian 1, tailed 1; calibration exact 2 |  |  |
| XeRay, series: each spectrum fitted alone → the series step | 1 | 0 | 2 | 3 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 0 | 1 | 0 | 5 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 0 | 3 | 0 | 3 | 0 |  | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector tailed 2; calibration exact 3 |  |
| PyMca, background: a SNIP strip → a polynomial | 0 | 1 | 4 | 1 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 0 | 4 | 0 | 2 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 2, tailed 2; calibration exact 4 |  |
| PyMca, line width: fixed at the stated resolution → free | 0 | 1 | 0 | 5 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 1 | 1 | 1 | 3 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 2 | 1 | 0 | 3 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector gaussian 2; calibration exact 2 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 0 | 4 | 0 | 2 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 2, tailed 2; calibration exact 4 |  |
| Larch, line width: fixed at the stated resolution → free | 0 | 2 | 0 | 4 | 0 |  | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 |  |
| Larch, series: the series step → each spectrum fitted alone | 0 | 6 | 0 | 0 | 0 |  | signal mid 6; closeness to the excitation scatter far 6; neighbours none 6; detector gaussian 2, tailed 2; calibration exact 6 |  |
| Larch, error on the line area: from the fit → no error stated | 0 | 6 | 0 | 0 | 0 |  | signal mid 6; closeness to the excitation scatter far 6; neighbours none 6; detector gaussian 2, tailed 2; calibration exact 6 | the variant gives no rate pull SD (6) |
| PyXRF, escape peaks: ignored → modelled in the fit | 0 | 0 | 0 | 6 | 0 |  |  |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 3 | 0 | 2 | 1 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1; calibration exact 3 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 1 | 0 | 1 | 4 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 4 | 0 | 1 | 1 | 0 | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 1, tailed 1; calibration exact 4 |  |  |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 2 | 4 | 0 |  |  |  |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | 1 | 4 | 1 | 0 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector tailed 2; calibration exact 4 |  |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | 1 | 1 | 0 | 4 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 6 | 0 | 0 | 0 | 0 | signal mid 6; closeness to the excitation scatter far 6; neighbours none 6; detector gaussian 2, tailed 2; calibration exact 6 |  |  |
| Template fit, series: the series step → each spectrum fitted alone | 0 | 2 | 0 | 4 | 0 |  | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector gaussian 1; calibration exact 2 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 1 | 0 | 0 | 5 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 1 | 0 | 0 | 5 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 6 | 0 | 0 | 0 |  | signal mid 6; closeness to the excitation scatter far 6; neighbours none 6; detector gaussian 2, tailed 2; calibration exact 6 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 2 | 0 | 0 | 4 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector gaussian 1; calibration exact 2 |  |  |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 1 | 0 | 0 | 5 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 |  |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 0 | 0 | 0 | 6 | 0 |  |  |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 0 | 0 | 0 | 6 | 0 |  |  |  |
| Sherpa, background: a polynomial → a measured blank as template | 2 | 1 | 0 | 3 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 |  |
| Sherpa, series: the series step → each spectrum fitted alone | 0 | 3 | 0 | 3 | 0 |  | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1, tailed 2; calibration exact 3 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 2 | 0 | 0 | 4 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector gaussian 1; calibration exact 2 |  |  |

#### Real blanks with a synthetic line

From the rate of a line that decays over a series (xrf_trend.py); each count is a number of series conditions.

The level columns are empty: this type's conditions are not broken down by the condition levels.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 0 | 0 | 0 | 24 | 0 |  |  |  |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 0 | 4 | 0 | 20 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 |  |
| reader, series: the series step → each spectrum fitted alone | 0 | 12 | 0 | 12 | 0 |  | signal mid 12; closeness to the excitation scatter far 9, near 3; detector tailed 12 |  |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 0 | 24 | 0 |  |  |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 1 | 2 | 0 | 21 | 0 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 |  |
| XeRay, series: each spectrum fitted alone → the series step | 12 | 0 | 0 | 12 | 0 | signal mid 12; closeness to the excitation scatter far 9, near 3; detector tailed 12 |  |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 1 | 0 | 0 | 23 | 0 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 |  |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 10 | 7 | 0 | 7 | 0 | signal mid 10; closeness to the excitation scatter far 8, near 2; detector tailed 10 | signal mid 7; closeness to the excitation scatter far 7; detector tailed 7 |  |
| PyMca, background: a SNIP strip → a polynomial | 4 | 10 | 3 | 7 | 0 | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 | signal mid 10; closeness to the excitation scatter far 8, near 2; detector tailed 10 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 4 | 8 | 3 | 9 | 0 | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 | signal mid 8; closeness to the excitation scatter far 6, near 2; detector tailed 8 |  |
| PyMca, line width: fixed at the stated resolution → free | 7 | 5 | 0 | 12 | 0 | signal mid 7; closeness to the excitation scatter far 7; detector tailed 7 | signal mid 5; closeness to the excitation scatter far 3, near 2; detector tailed 5 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 11 | 1 | 0 | 12 | 0 | signal mid 11; closeness to the excitation scatter far 9, near 2; detector tailed 11 | signal mid 1; closeness to the excitation scatter far 1; detector tailed 1 |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 1 | 9 | 0 | 14 | 0 | signal mid 1; closeness to the excitation scatter far 1; detector tailed 1 | signal mid 9; closeness to the excitation scatter far 8, near 1; detector tailed 9 |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 1 | 18 | 4 | 1 | 0 | signal mid 1; closeness to the excitation scatter far 1; detector tailed 1 | signal mid 18; closeness to the excitation scatter far 16, near 2; detector tailed 18 |  |
| Larch, line width: fixed at the stated resolution → free | 1 | 9 | 1 | 13 | 0 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 | signal mid 9; closeness to the excitation scatter far 8, near 1; detector tailed 9 |  |
| Larch, error on the line area: from the fit → no error stated | 0 | 24 | 0 | 0 | 0 |  | signal mid 24; closeness to the excitation scatter far 20, near 4; detector tailed 24 | the variant gives no rate pull SD (24) |
| PyXRF, escape peaks: ignored → modelled in the fit | 4 | 3 | 0 | 17 | 0 | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 | signal mid 3; closeness to the excitation scatter far 3; detector tailed 3 |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 13 | 0 | 0 | 11 | 0 | signal mid 13; closeness to the excitation scatter far 10, near 3; detector tailed 13 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 0 | 4 | 0 | 20 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 12 | 0 | 0 | 12 | 0 | signal mid 12; closeness to the excitation scatter far 9, near 3; detector tailed 12 |  |  |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Template fit, series: the series step → each spectrum fitted alone | 0 | 2 | 0 | 22 | 0 |  | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 0 | 4 | 0 | 20 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 13 | 0 | 11 | 0 |  | signal mid 13; closeness to the excitation scatter far 10, near 3; detector tailed 13 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Sherpa, background: a polynomial → a measured blank as template | 5 | 0 | 0 | 19 | 0 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 |  |  |
| Sherpa, series: the series step → each spectrum fitted alone | 0 | 15 | 0 | 9 | 0 |  | signal mid 15; closeness to the excitation scatter far 12, near 3; detector tailed 15 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 0 | 4 | 0 | 20 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 |  |

### Each spectrum's estimate (the grid runs)

Judged from the grid runs (scores.csv, with robust.csv): each spectrum's estimate on its own, its bias, precision and pull SD over the series of each condition, with the series step allowed. This is not the trend: the section above judges that.

Scores: bias, precision (SD), pull SD, failure rate.
Judged here: the relative bias (the mean of estimate/truth − 1), the SD of estimate/truth − 1, the pull SD, the failure rate of each spectrum's estimate.

The failure rate is the spectra with no number out of all of them.

#### Synthetic spectra

From the condition scores (with the robust scores); each count is a number of conditions.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 14 | 4 | 12 | 13 | 0 | signal low 2, mid 12; closeness to the excitation scatter far 13, near 1; neighbours nearby strong 1, none 11, overlapping 2; detector gaussian 1, tailed 6; calibration exact 12, gain error 1, offset error 1 | signal high 1, mid 2; closeness to the excitation scatter far 4; family lines family in window 1; neighbours none 3; detector tailed 2; calibration exact 4 | the base gives no bias (1); the base gives no precision (1); the base gives no robust pull SD (1); the variant gives no bias (1); the variant gives no precision (1); the variant gives no robust pull SD (1) |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 4 | 9 | 11 | 19 | 0 | signal mid 4; closeness to the excitation scatter far 4; neighbours nearby strong 1, none 3; detector tailed 2; calibration exact 4 | signal high 2, mid 7; closeness to the excitation scatter far 9; family lines family in window 1; neighbours none 9; detector tailed 7; calibration exact 8, offset error 1 | the variant gives no bias (2); the variant gives no precision (2); the variant gives no robust pull SD (2) |
| reader, series: the series step → each spectrum fitted alone | 1 | 28 | 10 | 4 | 0 | signal mid 1; closeness to the excitation scatter near 1; neighbours none 1; detector tailed 1; calibration exact 1 | signal high 2, low 2, mid 23; closeness to the excitation scatter far 28; family lines family in window 2; neighbours nearby strong 1, none 24, overlapping 2; detector gaussian 1, tailed 13; calibration exact 25, gain error 1, offset error 2 | the base gives no bias (1); the base gives no precision (1); the base gives no robust pull SD (1) |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 1 | 2 | 14 | 26 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration gain error 1 | signal mid 2; closeness to the excitation scatter far 2; neighbours nearby strong 1, none 1; detector tailed 1; calibration exact 2 | the variant gives no bias (1); the variant gives no precision (1); the variant gives no robust pull SD (1) |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 25 | 0 | 3 | 15 | 0 | signal high 2, low 2, mid 18; closeness to the excitation scatter far 24, near 1; family lines family in window 1; neighbours none 21, overlapping 1; detector tailed 13; calibration exact 21, gain error 2, offset error 2 |  |  |
| XeRay, series: each spectrum fitted alone → the series step | 27 | 13 | 2 | 1 | 0 | signal high 2, low 2, mid 20; closeness to the excitation scatter far 26, near 1; family lines family in window 1; neighbours nearby strong 2, none 22; detector gaussian 1, tailed 14; calibration exact 23, gain error 2, offset error 2 | signal high 2, mid 11; closeness to the excitation scatter far 13; family lines family in window 1; neighbours none 11, overlapping 2; detector tailed 3; calibration exact 13 |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 8 | 15 | 0 | 20 | 0 | signal high 2, low 1, mid 5; closeness to the excitation scatter far 8; family lines family in window 1; neighbours none 7, overlapping 1; detector tailed 5; calibration exact 7, offset error 1 | signal low 1, mid 12; closeness to the excitation scatter far 14, near 1; neighbours nearby strong 2, none 11; detector tailed 7; calibration exact 13, gain error 1, offset error 1 | the base gives no pull SD (1) |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 10 | 27 | 4 | 2 | 0 | signal high 2, mid 8; closeness to the excitation scatter far 10; family lines family in window 1; neighbours none 9, overlapping 1; detector gaussian 1, tailed 6; calibration exact 10 | signal high 2, low 1, mid 21; closeness to the excitation scatter far 26, near 1; neighbours nearby strong 1, none 23; detector tailed 14; calibration exact 23, gain error 2, offset error 2 |  |
| PyMca, background: a SNIP strip → a polynomial | 2 | 17 | 24 | 0 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 | signal high 3, low 1, mid 13; closeness to the excitation scatter far 17; family lines family in window 1; neighbours nearby strong 2, none 14, overlapping 1; detector tailed 4; calibration exact 17 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 0 | 36 | 7 | 0 | 0 |  | signal high 4, mid 29; closeness to the excitation scatter far 35, near 1; family lines family in window 2; neighbours nearby strong 1, none 30, overlapping 2; detector gaussian 1, tailed 20; calibration exact 32, gain error 2, offset error 2 |  |
| PyMca, line width: fixed at the stated resolution → free | 7 | 10 | 5 | 21 | 0 | signal mid 7; closeness to the excitation scatter far 7; family lines family in window 2; neighbours none 6, overlapping 1; detector tailed 4; calibration exact 7 | signal high 1, low 2, mid 7; closeness to the excitation scatter far 9, near 1; neighbours nearby strong 1, none 9; detector gaussian 1, tailed 4; calibration exact 8, gain error 2 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 11 | 8 | 7 | 17 | 0 | signal high 2, mid 9; closeness to the excitation scatter far 11; family lines family in window 2; neighbours none 10, overlapping 1; detector tailed 5; calibration exact 11 | signal high 1, low 1, mid 6; closeness to the excitation scatter far 8; neighbours none 7, overlapping 1; calibration exact 8 |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 12 | 21 | 3 | 7 | 0 | signal high 1, mid 11; closeness to the excitation scatter far 12; family lines family in window 2; neighbours none 11, overlapping 1; detector gaussian 1, tailed 4; calibration exact 12 | signal high 1, low 2, mid 15; closeness to the excitation scatter far 20, near 1; neighbours nearby strong 2, none 15, overlapping 1; detector tailed 10; calibration exact 19, gain error 1, offset error 1 |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 3 | 20 | 19 | 1 | 0 | signal high 1, mid 2; closeness to the excitation scatter far 3; neighbours none 2, overlapping 1; detector gaussian 1; calibration exact 3 | signal mid 18; closeness to the excitation scatter far 19, near 1; neighbours nearby strong 2, none 16; detector tailed 11; calibration exact 18, gain error 1, offset error 1 |  |
| Larch, line width: fixed at the stated resolution → free | 6 | 23 | 10 | 4 | 0 | signal low 1, mid 5; closeness to the excitation scatter far 6; family lines family in window 1; neighbours none 6; detector tailed 2; calibration exact 6 | signal high 3, low 1, mid 16; closeness to the excitation scatter far 22, near 1; family lines family in window 1; neighbours nearby strong 2, none 17, overlapping 1; detector tailed 10; calibration exact 22, gain error 1 |  |
| Larch, series: the series step → each spectrum fitted alone | 1 | 3 | 39 | 0 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 | signal mid 3; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 2; calibration exact 3 | the variant gives no pull SD (8) |
| Larch, error on the line area: from the fit → no error stated | 0 | 43 | 0 | 0 | 0 |  | signal high 4, low 2, mid 34; closeness to the excitation scatter far 42, near 1; family lines family in window 2; neighbours nearby strong 2, none 36, overlapping 2; detector gaussian 1, tailed 20; calibration exact 39, gain error 2, offset error 2 | the variant gives no pull SD (43) |
| PyXRF, escape peaks: ignored → modelled in the fit | 1 | 4 | 0 | 38 | 0 | signal low 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 | signal low 1, mid 3; closeness to the excitation scatter far 4; neighbours none 4; calibration exact 4 |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 21 | 0 | 19 | 3 | 0 | signal high 1, low 2, mid 18; closeness to the excitation scatter far 20, near 1; family lines family in window 2; neighbours nearby strong 1, none 18, overlapping 2; detector gaussian 1, tailed 7; calibration exact 19, gain error 1, offset error 1 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 7 | 5 | 11 | 20 | 0 | signal mid 6; closeness to the excitation scatter far 6, near 1; neighbours nearby strong 1, none 5; detector tailed 4; calibration exact 7 | signal high 2, mid 3; closeness to the excitation scatter far 5; neighbours nearby strong 1, none 4; detector tailed 3; calibration exact 5 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 28 | 1 | 10 | 4 | 0 | signal high 2, low 2, mid 23; closeness to the excitation scatter far 28; family lines family in window 2; neighbours nearby strong 1, none 24, overlapping 2; detector gaussian 1, tailed 13; calibration exact 25, gain error 1, offset error 2 | signal mid 1; closeness to the excitation scatter near 1; neighbours none 1; detector tailed 1; calibration exact 1 | the variant gives no bias (1); the variant gives no precision (1); the variant gives no robust pull SD (1) |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 1 | 22 | 20 | 0 |  | signal mid 1; closeness to the excitation scatter near 1; neighbours none 1; detector tailed 1; calibration exact 1 | the variant gives no bias (1); the variant gives no precision (1); the variant gives no robust pull SD (1) |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | 3 | 4 | 33 | 3 | 0 | signal low 1, mid 2; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 2; calibration exact 3 | signal mid 2; closeness to the excitation scatter far 4; neighbours none 2; detector tailed 1; calibration exact 4 | the base gives no pull SD (4); the variant gives no pull SD (27) |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | 5 | 13 | 20 | 5 | 0 | signal mid 4; closeness to the excitation scatter far 5; family lines family in window 1; neighbours nearby strong 1, none 2, overlapping 1; detector tailed 1; calibration exact 5 | signal high 1, low 2, mid 9; closeness to the excitation scatter far 12, near 1; neighbours none 12; detector gaussian 1, tailed 5; calibration exact 11, gain error 1, offset error 1 | the base gives no pull SD (5); the variant gives no pull SD (3) |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 3 | 1 | 39 | 0 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 2; calibration exact 3 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 | the base gives no pull SD (8) |
| Template fit, series: the series step → each spectrum fitted alone | 3 | 10 | 8 | 22 | 0 | signal mid 2; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 1; detector tailed 1; calibration exact 2, offset error 1 | signal mid 8; closeness to the excitation scatter far 10; family lines family in window 1; neighbours nearby strong 1, none 7; detector tailed 5; calibration exact 9, gain error 1 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 24 | 1 | 2 | 16 | 0 | signal high 1, low 1, mid 19; closeness to the excitation scatter far 23, near 1; neighbours nearby strong 2, none 17, overlapping 2; detector gaussian 1, tailed 12; calibration exact 22, offset error 2 | signal high 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 6 | 9 | 9 | 19 | 0 | signal mid 6; closeness to the excitation scatter far 5, near 1; neighbours none 6; detector tailed 5; calibration exact 4, gain error 1, offset error 1 | signal high 2, mid 7; closeness to the excitation scatter far 9; family lines family in window 1; neighbours none 9; detector tailed 7; calibration exact 7, gain error 1, offset error 1 |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 38 | 2 | 3 | 0 |  | signal high 4, low 2, mid 29; closeness to the excitation scatter far 38; family lines family in window 2; neighbours nearby strong 1, none 32, overlapping 2; detector gaussian 1, tailed 18; calibration exact 34, gain error 2, offset error 2 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 38 | 0 | 3 | 2 | 0 | signal high 3, low 1, mid 33; closeness to the excitation scatter far 37, near 1; family lines family in window 2; neighbours nearby strong 2, none 33, overlapping 2; detector gaussian 1, tailed 19; calibration exact 34, gain error 2, offset error 2 |  |  |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 34 | 1 | 5 | 3 | 0 | signal high 2, mid 32; closeness to the excitation scatter far 33, near 1; family lines family in window 2; neighbours nearby strong 2, none 30, overlapping 2; detector gaussian 1, tailed 18; calibration exact 30, gain error 2, offset error 2 | closeness to the excitation scatter far 1; calibration exact 1 |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 24 | 2 | 0 | 17 | 0 | signal high 2, mid 19; closeness to the excitation scatter far 23, near 1; family lines family in window 2; neighbours nearby strong 1, none 20; detector tailed 15; calibration exact 20, gain error 2, offset error 2 | signal mid 2; closeness to the excitation scatter far 2; neighbours nearby strong 1, overlapping 1; calibration exact 2 |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 0 | 1 | 1 | 41 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours nearby strong 1; calibration exact 1 |  |
| Sherpa, background: a polynomial → a measured blank as template | 9 | 5 | 28 | 1 | 0 | signal high 1, mid 8; closeness to the excitation scatter far 8, near 1; neighbours none 8, overlapping 1; detector tailed 5; calibration exact 7, gain error 1, offset error 1 | signal high 1, mid 4; closeness to the excitation scatter far 5; neighbours nearby strong 1, none 4; calibration exact 5 |  |
| Sherpa, series: the series step → each spectrum fitted alone | 0 | 31 | 8 | 4 | 0 |  | signal high 2, low 1, mid 25; closeness to the excitation scatter far 31; family lines family in window 2; neighbours nearby strong 2, none 24, overlapping 2; detector gaussian 1, tailed 14; calibration exact 29, gain error 1, offset error 1 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 39 | 0 | 2 | 2 | 0 | signal high 3, mid 33; closeness to the excitation scatter far 38, near 1; family lines family in window 2; neighbours nearby strong 2, none 32, overlapping 2; detector gaussian 1, tailed 19; calibration exact 35, gain error 2, offset error 2 |  |  |

#### Real blanks with a synthetic line

From the condition scores (with the robust scores); each count is a number of conditions.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 60 | 11 | 11 | 14 | 0 | signal high 6, mid 54; closeness to the excitation scatter far 49, near 11; detector tailed 60 | signal high 2, mid 9; closeness to the excitation scatter far 11; detector tailed 11 | the base gives no bias (3); the base gives no precision (3); the base gives no robust pull SD (3) |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 14 | 40 | 12 | 30 | 0 | signal high 4, mid 10; closeness to the excitation scatter far 13, near 1; detector tailed 14 | signal high 4, mid 36; closeness to the excitation scatter far 39, near 1; detector tailed 40 | the base gives no bias (1); the base gives no precision (1); the base gives no robust pull SD (1) |
| reader, series: the series step → each spectrum fitted alone | 3 | 82 | 11 | 0 | 0 | signal mid 3; closeness to the excitation scatter near 3; detector tailed 3 | signal high 12, mid 70; closeness to the excitation scatter far 71, near 11; detector tailed 82 | the base gives no bias (3); the base gives no precision (3); the base gives no robust pull SD (3) |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 3 | 12 | 81 | 0 |  | signal mid 3; closeness to the excitation scatter far 1, near 2; detector tailed 3 | the variant gives no bias (1); the variant gives no precision (1); the variant gives no robust pull SD (1) |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 38 | 17 | 10 | 31 | 0 | signal high 6, mid 32; closeness to the excitation scatter far 26, near 12; detector tailed 38 | signal high 2, mid 15; closeness to the excitation scatter far 17; detector tailed 17 |  |
| XeRay, series: each spectrum fitted alone → the series step | 54 | 16 | 15 | 11 | 0 | signal high 8, mid 46; closeness to the excitation scatter far 46, near 8; detector tailed 54 | signal high 2, mid 14; closeness to the excitation scatter far 16; detector tailed 16 | the base gives no pull SD (3) |
| XeRay, error on the line area: from the fit → the square root of the counts | 29 | 33 | 0 | 34 | 0 | signal high 7, mid 22; closeness to the excitation scatter far 21, near 8; detector tailed 29 | signal mid 33; closeness to the excitation scatter far 27, near 6; detector tailed 33 | the base gives no pull SD (7) |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 32 | 37 | 24 | 3 | 0 | signal high 4, mid 28; closeness to the excitation scatter far 29, near 3; detector tailed 32 | signal high 6, mid 31; closeness to the excitation scatter far 35, near 2; detector tailed 37 |  |
| PyMca, background: a SNIP strip → a polynomial | 29 | 40 | 21 | 6 | 0 | signal high 1, mid 28; closeness to the excitation scatter far 29; detector tailed 29 | signal high 4, mid 36; closeness to the excitation scatter far 24, near 16; detector tailed 40 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 18 | 35 | 40 | 3 | 0 | signal mid 18; closeness to the excitation scatter far 17, near 1; detector tailed 18 | signal high 8, mid 27; closeness to the excitation scatter far 35; detector tailed 35 |  |
| PyMca, line width: fixed at the stated resolution → free | 23 | 56 | 15 | 2 | 0 | signal high 4, mid 19; closeness to the excitation scatter far 23; detector tailed 23 | signal high 7, mid 49; closeness to the excitation scatter far 41, near 15; detector tailed 56 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 48 | 36 | 5 | 7 | 0 | signal high 6, mid 42; closeness to the excitation scatter far 40, near 8; detector tailed 48 | signal high 5, mid 31; closeness to the excitation scatter far 33, near 3; detector tailed 36 |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 8 | 76 | 2 | 10 | 0 | signal high 1, mid 7; closeness to the excitation scatter far 8; detector tailed 8 | signal high 10, mid 66; closeness to the excitation scatter far 61, near 15; detector tailed 76 |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 12 | 37 | 47 | 0 | 0 | signal high 1, mid 11; closeness to the excitation scatter near 12; detector tailed 12 | signal high 6, mid 31; closeness to the excitation scatter far 37; detector tailed 37 | the base gives no bias (8); the base gives no precision (8); the base gives no pull SD (8) |
| Larch, line width: fixed at the stated resolution → free | 21 | 23 | 50 | 2 | 0 | signal high 1, mid 20; closeness to the excitation scatter far 8, near 13; detector tailed 21 | signal high 6, mid 17; closeness to the excitation scatter far 23; detector tailed 23 | the base gives no bias (8); the base gives no precision (8); the base gives no pull SD (8) |
| Larch, error on the line area: from the fit → no error stated | 0 | 88 | 0 | 8 | 0 |  | signal high 11, mid 77; closeness to the excitation scatter far 80, near 8; detector tailed 88 | the variant gives no pull SD (88) |
| PyXRF, escape peaks: ignored → modelled in the fit | 47 | 13 | 2 | 34 | 0 | signal high 4, mid 43; closeness to the excitation scatter far 47; detector tailed 47 | signal high 4, mid 9; closeness to the excitation scatter far 7, near 6; detector tailed 13 |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 83 | 0 | 13 | 0 | 0 | signal high 10, mid 73; closeness to the excitation scatter far 67, near 16; detector tailed 83 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 16 | 38 | 12 | 30 | 0 | signal high 3, mid 13; closeness to the excitation scatter far 16; detector tailed 16 | signal high 5, mid 33; closeness to the excitation scatter far 37, near 1; detector tailed 38 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 82 | 3 | 11 | 0 | 0 | signal high 12, mid 70; closeness to the excitation scatter far 71, near 11; detector tailed 82 | signal mid 3; closeness to the excitation scatter near 3; detector tailed 3 | the variant gives no bias (3); the variant gives no precision (3); the variant gives no robust pull SD (3) |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 4 | 1 | 34 | 57 | 0 | signal mid 4; closeness to the excitation scatter far 3, near 1; detector tailed 4 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 | the variant gives no bias (1); the variant gives no precision (1); the variant gives no robust pull SD (1) |
| Template fit, series: the series step → each spectrum fitted alone | 20 | 13 | 17 | 46 | 0 | signal mid 20; closeness to the excitation scatter far 17, near 3; detector tailed 20 | signal mid 13; closeness to the excitation scatter far 11, near 2; detector tailed 13 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 68 | 8 | 4 | 16 | 0 | signal high 8, mid 60; closeness to the excitation scatter far 53, near 15; detector tailed 68 | signal high 3, mid 5; closeness to the excitation scatter far 8; detector tailed 8 |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 16 | 37 | 10 | 33 | 0 | signal high 3, mid 13; closeness to the excitation scatter far 16; detector tailed 16 | signal high 5, mid 32; closeness to the excitation scatter far 37; detector tailed 37 |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 82 | 13 | 1 | 0 |  | signal high 12, mid 70; closeness to the excitation scatter far 68, near 14; detector tailed 82 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 51 | 2 | 20 | 3 | 0 | signal high 3, mid 48; closeness to the excitation scatter far 43, near 8; detector tailed 51 | signal high 1, mid 1; closeness to the excitation scatter far 1, near 1; detector tailed 2 | not run here on 20: its input cannot be made there (listed below the table, not counted) |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 59 | 17 | 8 | 12 | 0 | signal high 5, mid 54; closeness to the excitation scatter far 53, near 6; detector tailed 59 | signal mid 17; closeness to the excitation scatter far 11, near 6; detector tailed 17 |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 65 | 4 | 0 | 27 | 0 | signal high 6, mid 59; closeness to the excitation scatter far 53, near 12; detector tailed 65 | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 5 | 3 | 1 | 87 | 0 | signal mid 5; closeness to the excitation scatter far 4, near 1; detector tailed 5 | signal mid 3; closeness to the excitation scatter far 3; detector tailed 3 |  |
| Sherpa, background: a polynomial → a measured blank as template | 24 | 25 | 47 | 0 | 0 | signal high 6, mid 18; closeness to the excitation scatter far 22, near 2; detector tailed 24 | signal high 2, mid 23; closeness to the excitation scatter far 20, near 5; detector tailed 25 |  |
| Sherpa, series: the series step → each spectrum fitted alone | 4 | 78 | 14 | 0 | 0 | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 | signal high 12, mid 66; closeness to the excitation scatter far 66, near 12; detector tailed 78 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 49 | 10 | 34 | 3 | 0 | signal high 1, mid 48; closeness to the excitation scatter far 41, near 8; detector tailed 49 | signal high 1, mid 9; closeness to the excitation scatter far 9, near 1; detector tailed 10 | the variant gives no pull SD (18) |

Not run here: the changes whose input cannot be made on some of these, so the method gave no number there. They are listed apart, and counted neither as failures nor as helps.

| Choice change | where (the condition; on the real blanks: blank, line, background) | how many | why |
|---|---|---|---|
| Template fit, a setting that is not a choice: a ten times longer blank | E10-f\|Cu K\|3000 | 4 | no template: blank E10-k holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.425, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Cu K\|3000 | 4 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.310, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Ni K\|3000 | 4 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.069, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Cu K\|3000 | 4 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.391, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Ni K\|3000 | 4 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.375, more than 1) |

## Single spectrum / quantification

Win condition: Bias after calibration on a standard; coverage of the stated interval.

Scores: bias, coverage (68 %), pull SD, failure rate.
Judged here: the relative bias (the mean of estimate/truth − 1), the 68 % coverage, the pull SD, the failure rate of each spectrum's estimate.

The bases of the reader, PyXRF, Larch, the template fit, the Bayesian fit and Sherpa are fitted with the series step, so their single-spectrum changes are judged against a base this type does not recommend; the bases of XeRay and PyMca fit each spectrum alone. The second grid run adds one-factor changes from a base that fits each spectrum alone, for the reader and Larch, listed as "reader, from each spectrum fitted alone, …"; for the template fit, the Bayesian fit and Sherpa, fitting each spectrum alone is one of the changes from the base (there is no second base that fits each spectrum alone); PyXRF has no setting that fits each spectrum alone.

### Synthetic spectra

From the condition scores (with the robust scores); each count is a number of conditions.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 13 | 5 | 11 | 14 | 0 | signal low 1, mid 12; closeness to the excitation scatter far 12, near 1; neighbours nearby strong 1, none 10, overlapping 2; detector gaussian 1, tailed 6; calibration exact 11, gain error 1, offset error 1 | signal high 1, mid 2; closeness to the excitation scatter far 5; family lines family in window 1; neighbours none 3; detector tailed 2; calibration exact 5 | not recommended for this type; the base gives no bias (1); the base gives no coverage (1); the base gives no robust pull SD (1); the variant gives no bias (1); the variant gives no coverage (1); the variant gives no robust pull SD (1) |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 3 | 10 | 10 | 20 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 2; detector tailed 1; calibration exact 3 | signal high 2, mid 8; closeness to the excitation scatter far 10; family lines family in window 1; neighbours none 10; detector tailed 8; calibration exact 8, gain error 1, offset error 1 | not recommended for this type; the variant gives no bias (2); the variant gives no coverage (2); the variant gives no robust pull SD (2) |
| reader, series: the series step → each spectrum fitted alone | 1 | 24 | 12 | 6 | 0 | signal mid 1; closeness to the excitation scatter near 1; neighbours none 1; detector tailed 1; calibration exact 1 | signal high 2, low 2, mid 19; closeness to the excitation scatter far 24; family lines family in window 2; neighbours nearby strong 1, none 22; detector gaussian 1, tailed 11; calibration exact 23, offset error 1 | the base gives no bias (1); the base gives no coverage (1); the base gives no robust pull SD (1) |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 1 | 4 | 12 | 26 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration gain error 1 | signal mid 3; closeness to the excitation scatter far 4; neighbours nearby strong 1, none 2; detector tailed 2; calibration exact 4 | not recommended for this type; the variant gives no bias (1); the variant gives no coverage (1); the variant gives no robust pull SD (1) |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 8 | 0 | 19 | 16 | 0 | signal high 1, low 2, mid 5; closeness to the excitation scatter far 8; family lines family in window 1; neighbours none 7, overlapping 1; detector tailed 2; calibration exact 8 |  |  |
| XeRay, series: each spectrum fitted alone → the series step | 4 | 14 | 21 | 4 | 0 | signal low 2, mid 2; closeness to the excitation scatter far 4; family lines family in window 1; neighbours none 4; detector gaussian 1; calibration exact 4 | signal high 2, mid 12; closeness to the excitation scatter far 14; family lines family in window 1; neighbours none 12, overlapping 2; detector tailed 4; calibration exact 14 | not recommended for this type |
| XeRay, error on the line area: from the fit → the square root of the counts | 7 | 22 | 1 | 13 | 0 | signal high 2, low 1, mid 4; closeness to the excitation scatter far 7; family lines family in window 1; neighbours none 6, overlapping 1; detector tailed 4; calibration exact 7 | signal low 1, mid 18; closeness to the excitation scatter far 21, near 1; neighbours nearby strong 2, none 17; detector tailed 13; calibration exact 19, gain error 2, offset error 1 | the base gives no coverage (1); the base gives no pull SD (1) |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 12 | 27 | 2 | 2 | 0 | signal high 2, mid 10; closeness to the excitation scatter far 12; family lines family in window 1; neighbours none 10, overlapping 2; detector gaussian 1, tailed 6; calibration exact 12 | signal high 2, low 1, mid 21; closeness to the excitation scatter far 26, near 1; neighbours nearby strong 1, none 23; detector tailed 14; calibration exact 23, gain error 2, offset error 2 |  |
| PyMca, background: a SNIP strip → a polynomial | 3 | 17 | 23 | 0 | 0 | signal mid 3; closeness to the excitation scatter far 3; family lines family in window 1; neighbours none 3; detector tailed 2; calibration exact 3 | signal high 3, low 1, mid 13; closeness to the excitation scatter far 17; family lines family in window 1; neighbours nearby strong 2, none 14, overlapping 1; detector tailed 4; calibration exact 17 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 4 | 35 | 4 | 0 | 0 | signal low 2, mid 2; closeness to the excitation scatter far 4; neighbours none 4; calibration exact 4 | signal high 3, mid 29; closeness to the excitation scatter far 34, near 1; family lines family in window 2; neighbours nearby strong 1, none 29, overlapping 2; detector gaussian 1, tailed 19; calibration exact 31, gain error 2, offset error 2 |  |
| PyMca, line width: fixed at the stated resolution → free | 9 | 10 | 3 | 21 | 0 | signal mid 9; closeness to the excitation scatter far 9; family lines family in window 2; neighbours none 7, overlapping 2; detector tailed 5; calibration exact 9 | signal high 1, low 2, mid 7; closeness to the excitation scatter far 9, near 1; neighbours nearby strong 1, none 9; detector gaussian 1, tailed 4; calibration exact 8, gain error 2 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 15 | 8 | 3 | 17 | 0 | signal high 2, mid 13; closeness to the excitation scatter far 15; family lines family in window 2; neighbours nearby strong 2, none 12, overlapping 1; detector tailed 6; calibration exact 15 | signal high 1, low 1, mid 6; closeness to the excitation scatter far 8; neighbours none 7, overlapping 1; calibration exact 8 | not recommended for this type |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 12 | 22 | 2 | 7 | 0 | signal high 1, mid 11; closeness to the excitation scatter far 12; family lines family in window 2; neighbours none 11, overlapping 1; detector gaussian 1, tailed 4; calibration exact 12 | signal high 2, low 2, mid 15; closeness to the excitation scatter far 21, near 1; neighbours nearby strong 2, none 16, overlapping 1; detector tailed 11; calibration exact 20, gain error 1, offset error 1 | not recommended for this type |
| Larch, background: no background → a continuum whose amplitude is fitted | 3 | 21 | 18 | 1 | 0 | signal high 1, mid 2; closeness to the excitation scatter far 3; neighbours none 2, overlapping 1; detector gaussian 1; calibration exact 3 | signal mid 19; closeness to the excitation scatter far 20, near 1; neighbours nearby strong 2, none 17; detector tailed 11; calibration exact 19, gain error 1, offset error 1 | not recommended for this type |
| Larch, line width: fixed at the stated resolution → free | 9 | 23 | 8 | 3 | 0 | signal low 1, mid 8; closeness to the excitation scatter far 9; family lines family in window 1; neighbours none 9; detector tailed 3; calibration exact 9 | signal high 3, low 1, mid 16; closeness to the excitation scatter far 22, near 1; family lines family in window 1; neighbours nearby strong 2, none 17, overlapping 1; detector tailed 10; calibration exact 22, gain error 1 | not recommended for this type |
| Larch, series: the series step → each spectrum fitted alone | 12 | 3 | 28 | 0 | 0 | signal high 1, mid 11; closeness to the excitation scatter far 11, near 1; neighbours none 12; detector gaussian 1, tailed 8; calibration exact 11, gain error 1 | signal mid 3; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 2; calibration exact 3 | the variant gives no coverage (8); the variant gives no pull SD (8) |
| Larch, error on the line area: from the fit → no error stated | 0 | 43 | 0 | 0 | 0 |  | signal high 4, low 2, mid 34; closeness to the excitation scatter far 42, near 1; family lines family in window 2; neighbours nearby strong 2, none 36, overlapping 2; detector gaussian 1, tailed 20; calibration exact 39, gain error 2, offset error 2 | not recommended for this type; the variant gives no coverage (43); the variant gives no pull SD (43) |
| PyXRF, escape peaks: ignored → modelled in the fit | 1 | 4 | 0 | 38 | 0 | signal low 1; closeness to the excitation scatter far 1; neighbours none 1; calibration exact 1 | signal low 1, mid 3; closeness to the excitation scatter far 4; neighbours none 4; calibration exact 4 | not recommended for this type |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 21 | 0 | 19 | 3 | 0 | signal high 1, low 2, mid 18; closeness to the excitation scatter far 20, near 1; family lines family in window 2; neighbours nearby strong 1, none 18, overlapping 2; detector gaussian 1, tailed 7; calibration exact 19, gain error 1, offset error 1 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 6 | 7 | 8 | 22 | 0 | signal mid 5; closeness to the excitation scatter far 5, near 1; neighbours none 5; detector tailed 4; calibration exact 5, gain error 1 | signal high 2, mid 5; closeness to the excitation scatter far 7; neighbours nearby strong 1, none 6; detector tailed 4; calibration exact 6, offset error 1 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 24 | 1 | 12 | 6 | 0 | signal high 2, low 2, mid 19; closeness to the excitation scatter far 24; family lines family in window 2; neighbours nearby strong 1, none 22; detector gaussian 1, tailed 11; calibration exact 23, offset error 1 | signal mid 1; closeness to the excitation scatter near 1; neighbours none 1; detector tailed 1; calibration exact 1 | not recommended for this type; the variant gives no bias (1); the variant gives no coverage (1); the variant gives no robust pull SD (1) |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 1 | 22 | 20 | 0 |  | signal mid 1; closeness to the excitation scatter near 1; neighbours none 1; detector tailed 1; calibration exact 1 | the variant gives no bias (1); the variant gives no coverage (1); the variant gives no robust pull SD (1) |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | 2 | 22 | 14 | 5 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 1, overlapping 1; calibration exact 2 | signal high 1, mid 19; closeness to the excitation scatter far 21, near 1; family lines family in window 1; neighbours nearby strong 1, none 19; detector tailed 16; calibration exact 18, gain error 2, offset error 2 | the base gives no coverage (4); the base gives no pull SD (4); the variant gives no coverage (27); the variant gives no pull SD (27) |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | 6 | 26 | 3 | 8 | 0 | signal high 2, mid 2; closeness to the excitation scatter far 6; family lines family in window 1; neighbours nearby strong 1, none 3; detector tailed 2; calibration exact 6 | signal high 1, low 1, mid 23; closeness to the excitation scatter far 25, near 1; family lines family in window 1; neighbours nearby strong 1, none 23, overlapping 1; detector gaussian 1, tailed 13; calibration exact 23, gain error 1, offset error 2 | the base gives no coverage (5); the base gives no pull SD (5); the variant gives no coverage (3); the variant gives no pull SD (3) |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 3 | 12 | 28 | 0 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours nearby strong 1, none 2; calibration exact 3 | signal high 1, mid 11; closeness to the excitation scatter far 11, near 1; neighbours none 12; detector gaussian 1, tailed 8; calibration exact 11, gain error 1 | not recommended for this type; the base gives no coverage (8); the base gives no pull SD (8) |
| Template fit, series: the series step → each spectrum fitted alone | 11 | 0 | 0 | 32 | 0 | signal mid 10; closeness to the excitation scatter far 10, near 1; neighbours nearby strong 1, none 9; detector tailed 7; calibration exact 8, gain error 1, offset error 2 |  |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 24 | 1 | 2 | 16 | 0 | signal high 1, low 1, mid 19; closeness to the excitation scatter far 23, near 1; neighbours nearby strong 2, none 17, overlapping 2; detector gaussian 1, tailed 12; calibration exact 22, offset error 2 | signal high 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 | not recommended for this type |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 5 | 9 | 10 | 19 | 0 | signal mid 5; closeness to the excitation scatter far 4, near 1; neighbours none 5; detector tailed 4; calibration exact 3, gain error 1, offset error 1 | signal high 2, mid 7; closeness to the excitation scatter far 9; family lines family in window 1; neighbours none 9; detector tailed 7; calibration exact 7, gain error 1, offset error 1 | not recommended for this type |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 33 | 6 | 4 | 0 |  | signal high 4, low 2, mid 24; closeness to the excitation scatter far 33; family lines family in window 2; neighbours nearby strong 1, none 29; detector gaussian 1, tailed 15; calibration exact 31, gain error 1, offset error 1 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 38 | 0 | 3 | 2 | 0 | signal high 3, low 2, mid 32; closeness to the excitation scatter far 37, near 1; family lines family in window 2; neighbours nearby strong 1, none 34, overlapping 2; detector gaussian 1, tailed 19; calibration exact 34, gain error 2, offset error 2 |  | not recommended for this type |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 33 | 2 | 4 | 4 | 0 | signal high 2, mid 31; closeness to the excitation scatter far 33; family lines family in window 2; neighbours nearby strong 1, none 30, overlapping 2; detector gaussian 1, tailed 17; calibration exact 29, gain error 2, offset error 2 | closeness to the excitation scatter far 2; calibration exact 2 | not recommended for this type |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 25 | 2 | 0 | 16 | 0 | signal high 2, mid 20; closeness to the excitation scatter far 24, near 1; family lines family in window 2; neighbours nearby strong 1, none 21; detector tailed 16; calibration exact 21, gain error 2, offset error 2 | signal mid 2; closeness to the excitation scatter far 2; neighbours nearby strong 1, overlapping 1; calibration exact 2 | not recommended for this type |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 0 | 1 | 1 | 41 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours nearby strong 1; calibration exact 1 | not recommended for this type |
| Sherpa, background: a polynomial → a measured blank as template | 7 | 18 | 15 | 3 | 0 | signal mid 7; closeness to the excitation scatter far 6, near 1; neighbours none 7; detector tailed 5; calibration exact 5, gain error 1, offset error 1 | signal high 1, low 2, mid 15; closeness to the excitation scatter far 18; family lines family in window 2; neighbours nearby strong 1, none 16, overlapping 1; detector tailed 4; calibration exact 18 | not recommended for this type |
| Sherpa, series: the series step → each spectrum fitted alone | 8 | 5 | 16 | 14 | 0 | signal high 2, mid 6; closeness to the excitation scatter far 8; neighbours nearby strong 1, none 6, overlapping 1; detector gaussian 1, tailed 4; calibration exact 8 | signal low 1, mid 4; closeness to the excitation scatter far 5; neighbours nearby strong 1, none 4; detector tailed 1; calibration exact 4, gain error 1 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 41 | 0 | 0 | 2 | 0 | signal high 3, low 2, mid 33; closeness to the excitation scatter far 40, near 1; family lines family in window 2; neighbours nearby strong 2, none 34, overlapping 2; detector gaussian 1, tailed 19; calibration exact 37, gain error 2, offset error 2 |  | not recommended for this type |

### Real blanks with a synthetic line

From the condition scores (with the robust scores); each count is a number of conditions.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 66 | 11 | 5 | 14 | 0 | signal high 6, mid 60; closeness to the excitation scatter far 55, near 11; detector tailed 66 | signal high 2, mid 9; closeness to the excitation scatter far 11; detector tailed 11 | not recommended for this type; the base gives no bias (3); the base gives no coverage (3); the base gives no robust pull SD (3) |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 13 | 42 | 11 | 30 | 0 | signal high 4, mid 9; closeness to the excitation scatter far 12, near 1; detector tailed 13 | signal high 4, mid 38; closeness to the excitation scatter far 41, near 1; detector tailed 42 | not recommended for this type; the base gives no bias (1); the base gives no coverage (1); the base gives no robust pull SD (1) |
| reader, series: the series step → each spectrum fitted alone | 6 | 69 | 21 | 0 | 0 | signal mid 6; closeness to the excitation scatter far 1, near 5; detector tailed 6 | signal high 11, mid 58; closeness to the excitation scatter far 59, near 10; detector tailed 69 | the base gives no bias (3); the base gives no coverage (3); the base gives no robust pull SD (3) |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 3 | 12 | 81 | 0 |  | signal mid 3; closeness to the excitation scatter far 1, near 2; detector tailed 3 | not recommended for this type; the variant gives no bias (1); the variant gives no coverage (1); the variant gives no robust pull SD (1) |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 29 | 20 | 16 | 31 | 0 | signal high 3, mid 26; closeness to the excitation scatter far 20, near 9; detector tailed 29 | signal high 2, mid 18; closeness to the excitation scatter far 17, near 3; detector tailed 20 |  |
| XeRay, series: each spectrum fitted alone → the series step | 22 | 27 | 28 | 19 | 0 | signal high 5, mid 17; closeness to the excitation scatter far 19, near 3; detector tailed 22 | signal high 2, mid 25; closeness to the excitation scatter far 23, near 4; detector tailed 27 | not recommended for this type; the base gives no coverage (3); the base gives no pull SD (3) |
| XeRay, error on the line area: from the fit → the square root of the counts | 24 | 42 | 5 | 25 | 0 | signal high 5, mid 19; closeness to the excitation scatter far 18, near 6; detector tailed 24 | signal high 1, mid 41; closeness to the excitation scatter far 34, near 8; detector tailed 42 | the base gives no coverage (7); the base gives no pull SD (7) |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 40 | 30 | 23 | 3 | 0 | signal high 4, mid 36; closeness to the excitation scatter far 36, near 4; detector tailed 40 | signal high 6, mid 24; closeness to the excitation scatter far 28, near 2; detector tailed 30 |  |
| PyMca, background: a SNIP strip → a polynomial | 30 | 42 | 18 | 6 | 0 | signal high 1, mid 29; closeness to the excitation scatter far 30; detector tailed 30 | signal high 4, mid 38; closeness to the excitation scatter far 26, near 16; detector tailed 42 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 28 | 36 | 30 | 2 | 0 | signal mid 28; closeness to the excitation scatter far 19, near 9; detector tailed 28 | signal high 8, mid 28; closeness to the excitation scatter far 36; detector tailed 36 |  |
| PyMca, line width: fixed at the stated resolution → free | 26 | 55 | 12 | 3 | 0 | signal high 4, mid 22; closeness to the excitation scatter far 26; detector tailed 26 | signal high 7, mid 48; closeness to the excitation scatter far 40, near 15; detector tailed 55 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 51 | 35 | 2 | 8 | 0 | signal high 6, mid 45; closeness to the excitation scatter far 43, near 8; detector tailed 51 | signal high 5, mid 30; closeness to the excitation scatter far 32, near 3; detector tailed 35 | not recommended for this type |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 9 | 77 | 1 | 9 | 0 | signal high 1, mid 8; closeness to the excitation scatter far 9; detector tailed 9 | signal high 10, mid 67; closeness to the excitation scatter far 62, near 15; detector tailed 77 | not recommended for this type |
| Larch, background: no background → a continuum whose amplitude is fitted | 13 | 44 | 39 | 0 | 0 | signal high 1, mid 12; closeness to the excitation scatter far 2, near 11; detector tailed 13 | signal high 8, mid 36; closeness to the excitation scatter far 42, near 2; detector tailed 44 | not recommended for this type; the base gives no bias (8); the base gives no coverage (8); the base gives no pull SD (8) |
| Larch, line width: fixed at the stated resolution → free | 32 | 30 | 33 | 1 | 0 | signal high 1, mid 31; closeness to the excitation scatter far 19, near 13; detector tailed 32 | signal high 7, mid 23; closeness to the excitation scatter far 28, near 2; detector tailed 30 | not recommended for this type; the base gives no bias (8); the base gives no coverage (8); the base gives no pull SD (8) |
| Larch, error on the line area: from the fit → no error stated | 0 | 88 | 0 | 8 | 0 |  | signal high 11, mid 77; closeness to the excitation scatter far 80, near 8; detector tailed 88 | not recommended for this type; the variant gives no coverage (88); the variant gives no pull SD (88) |
| PyXRF, escape peaks: ignored → modelled in the fit | 47 | 13 | 2 | 34 | 0 | signal high 4, mid 43; closeness to the excitation scatter far 47; detector tailed 47 | signal high 4, mid 9; closeness to the excitation scatter far 7, near 6; detector tailed 13 | not recommended for this type |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 84 | 0 | 12 | 0 | 0 | signal high 10, mid 74; closeness to the excitation scatter far 68, near 16; detector tailed 84 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 12 | 39 | 12 | 33 | 0 | signal high 3, mid 9; closeness to the excitation scatter far 12; detector tailed 12 | signal high 4, mid 35; closeness to the excitation scatter far 39; detector tailed 39 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 69 | 6 | 21 | 0 | 0 | signal high 11, mid 58; closeness to the excitation scatter far 59, near 10; detector tailed 69 | signal mid 6; closeness to the excitation scatter far 1, near 5; detector tailed 6 | not recommended for this type; the variant gives no bias (3); the variant gives no coverage (3); the variant gives no robust pull SD (3) |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 3 | 3 | 32 | 58 | 0 | signal mid 3; closeness to the excitation scatter far 2, near 1; detector tailed 3 | signal mid 3; closeness to the excitation scatter far 2, near 1; detector tailed 3 | the variant gives no bias (1); the variant gives no coverage (1); the variant gives no robust pull SD (1) |
| Template fit, series: the series step → each spectrum fitted alone | 37 | 1 | 1 | 57 | 0 | signal mid 37; closeness to the excitation scatter far 31, near 6; detector tailed 37 | signal mid 1; closeness to the excitation scatter far 1; detector tailed 1 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 73 | 8 | 0 | 15 | 0 | signal high 8, mid 65; closeness to the excitation scatter far 58, near 15; detector tailed 73 | signal high 3, mid 5; closeness to the excitation scatter far 8; detector tailed 8 | not recommended for this type |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 16 | 40 | 7 | 33 | 0 | signal high 3, mid 13; closeness to the excitation scatter far 16; detector tailed 16 | signal high 5, mid 35; closeness to the excitation scatter far 40; detector tailed 40 | not recommended for this type |
| Bayesian fit, series: the series step → each spectrum fitted alone | 2 | 74 | 19 | 1 | 0 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 | signal high 12, mid 62; closeness to the excitation scatter far 62, near 12; detector tailed 74 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 45 | 4 | 21 | 6 | 0 | signal high 1, mid 44; closeness to the excitation scatter far 39, near 6; detector tailed 45 | signal high 2, mid 2; closeness to the excitation scatter far 3, near 1; detector tailed 4 | not recommended for this type; not run here on 20: its input cannot be made there (listed below the table, not counted) |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 60 | 18 | 7 | 11 | 0 | signal high 5, mid 55; closeness to the excitation scatter far 54, near 6; detector tailed 60 | signal mid 18; closeness to the excitation scatter far 12, near 6; detector tailed 18 | not recommended for this type |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 71 | 2 | 3 | 20 | 0 | signal high 6, mid 65; closeness to the excitation scatter far 58, near 13; detector tailed 71 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 | not recommended for this type |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 8 | 4 | 0 | 84 | 0 | signal mid 8; closeness to the excitation scatter far 7, near 1; detector tailed 8 | signal mid 4; closeness to the excitation scatter far 4; detector tailed 4 | not recommended for this type |
| Sherpa, background: a polynomial → a measured blank as template | 22 | 33 | 40 | 1 | 0 | signal high 6, mid 16; closeness to the excitation scatter far 20, near 2; detector tailed 22 | signal high 4, mid 29; closeness to the excitation scatter far 25, near 8; detector tailed 33 | not recommended for this type |
| Sherpa, series: the series step → each spectrum fitted alone | 31 | 19 | 28 | 18 | 0 | signal high 7, mid 24; closeness to the excitation scatter far 28, near 3; detector tailed 31 | signal mid 19; closeness to the excitation scatter far 19; detector tailed 19 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 47 | 16 | 29 | 4 | 0 | signal high 1, mid 46; closeness to the excitation scatter far 40, near 7; detector tailed 47 | signal high 4, mid 12; closeness to the excitation scatter far 15, near 1; detector tailed 16 | not recommended for this type; the variant gives no coverage (18); the variant gives no pull SD (18) |

Not run here: the changes whose input cannot be made on some of these, so the method gave no number there. They are listed apart, and counted neither as failures nor as helps.

| Choice change | where (the condition; on the real blanks: blank, line, background) | how many | why |
|---|---|---|---|
| Template fit, a setting that is not a choice: a ten times longer blank | E10-f\|Cu K\|3000 | 4 | no template: blank E10-k holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.425, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Cu K\|3000 | 4 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.310, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Ni K\|3000 | 4 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.069, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Cu K\|3000 | 4 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.391, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Ni K\|3000 | 4 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.375, more than 1) |

## Detection limit

Win condition: False alarms on blanks at the stated 5 %; detection power at low counts (100 photons, at the threshold that gives 5 % false alarms on the blanks); calibrated p-values. Refusals are scored as non-detections, not as dropped spectra (tests/tools/xrf_detect.py).

This type is judged in 2 sections, each from its own data: false alarms, detection power and calibrated p-values (the experiment types' runs); the false signal (the grid runs).

### False alarms, detection power and calibrated p-values (the experiment types' runs)

Judged from the experiment types' runs (detect/detect_scores.csv): every condition bare and with 10, 30, 100 and 300 photons of the line, on both benches.

Scores: false alarms at the stated 5 %, detection power at 100 photons (empirical 5 % threshold), calibration of the p-values (KS distance), failure rate.
Judged here: the false alarms on the bare spectra at the stated 5 %, the detection power at 100 photons at the threshold that gives 5 % false alarms on the bare spectra, the Kolmogorov–Smirnov distance of the stated p-values from uniform, the failure rate.

A refusal or a failure is a non-detection (p = 1), never dropped. The failure rate is out of the spectra with a line (10 to 300 photons): a refusal on a bare spectrum is the right answer, not a failure. The false alarms and the Kolmogorov–Smirnov distance read each estimate as unbounded with Gaussian errors (z = estimate / error, p = 1 − Φ(z)), so a method whose estimate is bounded at 0 (the Bayesian fit's posterior) has few false alarms and far-from-uniform p-values by construction; the detection power at the empirical threshold is fair to it. Where a method refuses at least 95 % of the bare spectra, it has no threshold: it refuses ≥ 95 % of blanks, so any number it gives counts as a detection. The standard error of the power is conditional on the empirical threshold (the threshold's own noise is not in it).

#### Synthetic spectra

From the detection-limit scores (xrf_detect.py); each count is a number of conditions.

The level columns are empty: this type's conditions are not broken down by the condition levels.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 0 | 0 | 4 | 0 | 0 |  |  |  |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 1 | 0 | 2 | 1 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| reader, series: the series step → each spectrum fitted alone | 2 | 0 | 2 | 0 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 |  |  |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 3 | 1 | 0 | 0 |  | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1, tailed 2; calibration exact 3 |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 0 | 4 | 0 | 0 | 0 |  | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 1, tailed 3; calibration exact 4 |  |
| XeRay, series: each spectrum fitted alone → the series step | 0 | 0 | 4 | 0 | 0 |  |  |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 0 | 0 | 4 | 0 | 0 |  |  |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 1 | 0 | 1 | 2 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| PyMca, background: a SNIP strip → a polynomial | 3 | 1 | 0 | 0 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector tailed 3; calibration exact 3 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 2 | 1 | 1 | 0 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |
| PyMca, line width: fixed at the stated resolution → free | 0 | 0 | 1 | 3 | 0 |  |  |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 0 | 0 | 0 | 4 | 0 |  |  |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 0 | 0 | 0 | 4 | 0 |  |  |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 0 | 0 | 4 | 0 | 0 |  |  |  |
| Larch, line width: fixed at the stated resolution → free | 0 | 1 | 0 | 3 | 0 |  | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |
| Larch, series: the series step → each spectrum fitted alone | 0 | 0 | 4 | 0 | 0 |  |  |  |
| Larch, error on the line area: from the fit → no error stated | 0 | 0 | 4 | 0 | 0 |  |  |  |
| PyXRF, escape peaks: ignored → modelled in the fit | 0 | 0 | 0 | 4 | 0 |  |  |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 0 | 0 | 4 | 0 | 0 |  |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 2 | 0 | 1 | 1 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 |  |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 0 | 2 | 2 | 0 | 0 |  | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 |  |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 4 | 0 | 0 |  |  |  |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | 0 | 2 | 2 | 0 | 0 |  | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector gaussian 1, tailed 1; calibration exact 2 |  |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | 0 | 0 | 0 | 4 | 0 |  |  |  |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 0 | 0 | 4 | 0 | 0 |  |  |  |
| Template fit, series: the series step → each spectrum fitted alone | 1 | 0 | 2 | 1 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector tailed 1; calibration exact 1 |  |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 3 | 0 | 0 | 1 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1, tailed 2; calibration exact 3 |  |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 3 | 0 | 0 | 1 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector tailed 3; calibration exact 3 |  |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 0 | 0 | 4 | 0 |  |  |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 4 | 0 | 0 | 0 | 0 | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 1, tailed 3; calibration exact 4 |  |  |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 3 | 0 | 0 | 1 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1, tailed 2; calibration exact 3 |  |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 3 | 0 | 1 | 0 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1, tailed 2; calibration exact 3 |  |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 3 | 0 | 0 | 1 | 0 | signal mid 3; closeness to the excitation scatter far 3; neighbours none 3; detector gaussian 1, tailed 2; calibration exact 3 |  |  |
| Sherpa, background: a polynomial → a measured blank as template | 2 | 0 | 2 | 0 | 0 | signal mid 2; closeness to the excitation scatter far 2; neighbours none 2; detector tailed 2; calibration exact 2 |  |  |
| Sherpa, series: the series step → each spectrum fitted alone | 1 | 0 | 3 | 0 | 0 | signal mid 1; closeness to the excitation scatter far 1; neighbours none 1; detector gaussian 1; calibration exact 1 |  |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 4 | 0 | 0 | 0 | 0 | signal mid 4; closeness to the excitation scatter far 4; neighbours none 4; detector gaussian 1, tailed 3; calibration exact 4 |  |  |

#### Real blanks with a synthetic line

From the detection-limit scores (xrf_detect.py); each count is a number of conditions.

The level columns are empty: this type's conditions are not broken down by the condition levels.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 5 | 5 | 13 | 1 | 0 | signal mid 5; closeness to the excitation scatter far 4, near 1; detector tailed 5 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 |  |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 2 | 3 | 11 | 8 | 0 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 | signal mid 3; closeness to the excitation scatter far 3; detector tailed 3 |  |
| reader, series: the series step → each spectrum fitted alone | 4 | 6 | 11 | 3 | 0 | signal mid 4; closeness to the excitation scatter far 2, near 2; detector tailed 4 | signal mid 6; closeness to the excitation scatter far 6; detector tailed 6 |  |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 12 | 10 | 2 | 0 |  | signal mid 12; closeness to the excitation scatter far 10, near 2; detector tailed 12 |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 5 | 8 | 0 | 11 | 0 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 | signal mid 8; closeness to the excitation scatter far 5, near 3; detector tailed 8 |  |
| XeRay, series: each spectrum fitted alone → the series step | 2 | 5 | 10 | 7 | 0 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 | signal mid 5; closeness to the excitation scatter far 3, near 2; detector tailed 5 |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 8 | 2 | 14 | 0 | 0 | signal mid 8; closeness to the excitation scatter far 8; detector tailed 8 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 11 | 5 | 2 | 6 | 0 | signal mid 11; closeness to the excitation scatter far 11; detector tailed 11 | signal mid 5; closeness to the excitation scatter far 1, near 4; detector tailed 5 |  |
| PyMca, background: a SNIP strip → a polynomial | 17 | 1 | 4 | 2 | 0 | signal mid 17; closeness to the excitation scatter far 15, near 2; detector tailed 17 | signal mid 1; closeness to the excitation scatter far 1; detector tailed 1 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 12 | 3 | 8 | 1 | 0 | signal mid 12; closeness to the excitation scatter far 11, near 1; detector tailed 12 | signal mid 3; closeness to the excitation scatter far 2, near 1; detector tailed 3 |  |
| PyMca, line width: fixed at the stated resolution → free | 11 | 3 | 0 | 10 | 0 | signal mid 11; closeness to the excitation scatter far 11; detector tailed 11 | signal mid 3; closeness to the excitation scatter near 3; detector tailed 3 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 10 | 8 | 1 | 5 | 0 | signal mid 10; closeness to the excitation scatter far 8, near 2; detector tailed 10 | signal mid 8; closeness to the excitation scatter far 7, near 1; detector tailed 8 |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 0 | 14 | 0 | 10 | 0 |  | signal mid 14; closeness to the excitation scatter far 13, near 1; detector tailed 14 |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 5 | 6 | 10 | 3 | 0 | signal mid 5; closeness to the excitation scatter far 3, near 2; detector tailed 5 | signal mid 6; closeness to the excitation scatter far 4, near 2; detector tailed 6 |  |
| Larch, line width: fixed at the stated resolution → free | 5 | 5 | 2 | 12 | 0 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 |  |
| Larch, error on the line area: from the fit → no error stated | 0 | 7 | 17 | 0 | 0 |  | signal mid 7; closeness to the excitation scatter far 5, near 2; detector tailed 7 |  |
| PyXRF, escape peaks: ignored → modelled in the fit | 5 | 1 | 5 | 13 | 0 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 13 | 1 | 10 | 0 | 0 | signal mid 13; closeness to the excitation scatter far 11, near 2; detector tailed 13 | signal mid 1; closeness to the excitation scatter far 1; detector tailed 1 |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 0 | 7 | 7 | 10 | 0 |  | signal mid 7; closeness to the excitation scatter far 7; detector tailed 7 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 6 | 4 | 11 | 3 | 0 | signal mid 6; closeness to the excitation scatter far 6; detector tailed 6 | signal mid 4; closeness to the excitation scatter far 2, near 2; detector tailed 4 |  |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 2 | 22 | 0 | 0 |  | signal mid 2; closeness to the excitation scatter near 2; detector tailed 2 |  |
| Template fit, series: the series step → each spectrum fitted alone | 10 | 2 | 2 | 10 | 0 | signal mid 10; closeness to the excitation scatter far 8, near 2; detector tailed 10 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 7 | 3 | 0 | 14 | 0 | signal mid 7; closeness to the excitation scatter far 6, near 1; detector tailed 7 | signal mid 3; closeness to the excitation scatter far 3; detector tailed 3 |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 2 | 13 | 1 | 8 | 0 | signal mid 2; closeness to the excitation scatter far 2; detector tailed 2 | signal mid 13; closeness to the excitation scatter far 13; detector tailed 13 |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 15 | 3 | 6 | 0 |  | signal mid 15; closeness to the excitation scatter far 13, near 2; detector tailed 15 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 13 | 1 | 3 | 2 | 0 | signal mid 13; closeness to the excitation scatter far 11, near 2; detector tailed 13 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 | not run here on 5: its input cannot be made there (listed below the table, not counted) |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 15 | 1 | 2 | 6 | 0 | signal mid 15; closeness to the excitation scatter far 14, near 1; detector tailed 15 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 20 | 0 | 1 | 3 | 0 | signal mid 20; closeness to the excitation scatter far 16, near 4; detector tailed 20 |  |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 19 | 0 | 3 | 2 | 0 | signal mid 19; closeness to the excitation scatter far 17, near 2; detector tailed 19 |  |  |
| Sherpa, background: a polynomial → a measured blank as template | 14 | 5 | 5 | 0 | 0 | signal mid 14; closeness to the excitation scatter far 12, near 2; detector tailed 14 | signal mid 5; closeness to the excitation scatter far 3, near 2; detector tailed 5 |  |
| Sherpa, series: the series step → each spectrum fitted alone | 7 | 5 | 9 | 3 | 0 | signal mid 7; closeness to the excitation scatter far 6, near 1; detector tailed 7 | signal mid 5; closeness to the excitation scatter far 5; detector tailed 5 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 14 | 1 | 8 | 1 | 0 | signal mid 14; closeness to the excitation scatter far 13, near 1; detector tailed 14 | signal mid 1; closeness to the excitation scatter near 1; detector tailed 1 |  |

Not run here: the changes whose input cannot be made on some of these, so the method gave no number there. They are listed apart, and counted neither as failures nor as helps.

| Choice change | where (the condition; on the real blanks: blank, line, background) | how many | why |
|---|---|---|---|
| Template fit, a setting that is not a choice: a ten times longer blank | E10-f\|Cu K\|3000 | 1 | no template: blank E10-k holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.425, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Cu K\|3000 | 1 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.310, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Ni K\|3000 | 1 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.069, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Cu K\|3000 | 1 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.391, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Ni K\|3000 | 1 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.375, more than 1) |

### The false signal (the grid runs)

Judged from the grid runs on the real blanks (zero.csv, the bare blanks; the failures from scores.csv's weakest line): the false signal, the detection threshold |M| + 3 S of the estimates on the bare blanks (below).

Scores: false signal (detection threshold |mean| + 3 SD), failure rate.
Judged here: the false signal on the bare blanks, the failure rate (on the weakest line).

The false signal is the detection threshold |M| + 3 S on the bare blanks, refusals and failures counted as estimates of 0 (how, below under "How a verdict is made"). Refusing every blank therefore scores well on false signal: only the failure rate on the weakest line pushes back here, and the detection power of the section above.

#### Synthetic spectra

This bench has no data of this type in this section.

#### Real blanks with a synthetic line

From the bare-blank scores with the weakest line of each blank; each count is a number of bare-blank conditions.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 9 | 6 | 9 | 0 | 0 | signal low 9; closeness to the excitation scatter far 9; detector tailed 9 | signal low 6; closeness to the excitation scatter far 4, near 2; detector tailed 6 |  |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 3 | 11 | 3 | 7 | 0 | signal low 3; closeness to the excitation scatter far 3; detector tailed 3 | signal low 11; closeness to the excitation scatter far 11; detector tailed 11 |  |
| reader, series: the series step → each spectrum fitted alone | 2 | 15 | 6 | 1 | 0 | signal low 2; closeness to the excitation scatter far 2; detector tailed 2 | signal low 15; closeness to the excitation scatter far 12, near 3; detector tailed 15 |  |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 9 | 2 | 12 | 1 | 0 | signal low 9; closeness to the excitation scatter far 8, near 1; detector tailed 9 | signal low 2; closeness to the excitation scatter far 2; detector tailed 2 |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 1 | 0 | 0 | 23 | 0 | signal low 1; closeness to the excitation scatter far 1; detector tailed 1 |  |  |
| XeRay, series: each spectrum fitted alone → the series step | 12 | 1 | 0 | 11 | 0 | signal low 12; closeness to the excitation scatter far 10, near 2; detector tailed 12 | signal low 1; closeness to the excitation scatter far 1; detector tailed 1 |  |
| XeRay, error on the line area: from the fit → the square root of the counts | 0 | 0 | 0 | 24 | 0 |  |  |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 11 | 9 | 0 | 4 | 0 | signal low 11; closeness to the excitation scatter far 7, near 4; detector tailed 11 | signal low 9; closeness to the excitation scatter far 9; detector tailed 9 |  |
| PyMca, background: a SNIP strip → a polynomial | 10 | 11 | 0 | 3 | 0 | signal low 10; closeness to the excitation scatter far 10; detector tailed 10 | signal low 11; closeness to the excitation scatter far 8, near 3; detector tailed 11 |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 21 | 3 | 0 | 0 | 0 | signal low 21; closeness to the excitation scatter far 17, near 4; detector tailed 21 | signal low 3; closeness to the excitation scatter far 3; detector tailed 3 |  |
| PyMca, line width: fixed at the stated resolution → free | 5 | 6 | 0 | 13 | 0 | signal low 5; closeness to the excitation scatter far 5; detector tailed 5 | signal low 6; closeness to the excitation scatter far 2, near 4; detector tailed 6 |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 10 | 9 | 0 | 5 | 0 | signal low 10; closeness to the excitation scatter far 8, near 2; detector tailed 10 | signal low 9; closeness to the excitation scatter far 8, near 1; detector tailed 9 |  |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 0 | 18 | 0 | 6 | 0 |  | signal low 18; closeness to the excitation scatter far 15, near 3; detector tailed 18 |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 4 | 20 | 0 | 0 | 0 | signal low 4; closeness to the excitation scatter near 4; detector tailed 4 | signal low 20; closeness to the excitation scatter far 20; detector tailed 20 | the base gives no false signal (2) |
| Larch, line width: fixed at the stated resolution → free | 9 | 13 | 0 | 2 | 0 | signal low 9; closeness to the excitation scatter far 5, near 4; detector tailed 9 | signal low 13; closeness to the excitation scatter far 13; detector tailed 13 | the base gives no false signal (2) |
| Larch, error on the line area: from the fit → no error stated | 0 | 0 | 0 | 24 | 0 |  |  |  |
| PyXRF, escape peaks: ignored → modelled in the fit | 12 | 1 | 0 | 11 | 0 | signal low 12; closeness to the excitation scatter far 12; detector tailed 12 | signal low 1; closeness to the excitation scatter far 1; detector tailed 1 |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 17 | 0 | 4 | 3 | 0 | signal low 17; closeness to the excitation scatter far 14, near 3; detector tailed 17 |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 8 | 9 | 3 | 4 | 0 | signal low 8; closeness to the excitation scatter far 7, near 1; detector tailed 8 | signal low 9; closeness to the excitation scatter far 9; detector tailed 9 |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 15 | 2 | 6 | 1 | 0 | signal low 15; closeness to the excitation scatter far 12, near 3; detector tailed 15 | signal low 2; closeness to the excitation scatter far 2; detector tailed 2 |  |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 1 | 0 | 23 | 0 | 0 | signal low 1; closeness to the excitation scatter near 1; detector tailed 1 |  |  |
| Template fit, series: the series step → each spectrum fitted alone | 0 | 8 | 0 | 16 | 0 |  | signal low 8; closeness to the excitation scatter far 8; detector tailed 8 |  |
| Bayesian fit, line width: free → fixed at the stated resolution | 20 | 4 | 0 | 0 | 0 | signal low 20; closeness to the excitation scatter far 16, near 4; detector tailed 20 | signal low 4; closeness to the excitation scatter far 4; detector tailed 4 |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 3 | 12 | 0 | 9 | 0 | signal low 3; closeness to the excitation scatter far 3; detector tailed 3 | signal low 12; closeness to the excitation scatter far 12; detector tailed 12 |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 11 | 0 | 13 | 0 |  | signal low 11; closeness to the excitation scatter far 11; detector tailed 11 |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 15 | 4 | 0 | 0 | 0 | signal low 15; closeness to the excitation scatter far 13, near 2; detector tailed 15 | signal low 4; closeness to the excitation scatter far 2, near 2; detector tailed 4 | not run here on 5: its input cannot be made there (listed below the table, not counted) |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 16 | 5 | 0 | 3 | 0 | signal low 16; closeness to the excitation scatter far 14, near 2; detector tailed 16 | signal low 5; closeness to the excitation scatter far 3, near 2; detector tailed 5 |  |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 0 | 0 | 0 | 24 | 0 |  |  |  |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 14 | 0 | 0 | 10 | 0 | signal low 14; closeness to the excitation scatter far 12, near 2; detector tailed 14 |  |  |
| Sherpa, background: a polynomial → a measured blank as template | 17 | 4 | 0 | 3 | 0 | signal low 17; closeness to the excitation scatter far 14, near 3; detector tailed 17 | signal low 4; closeness to the excitation scatter far 4; detector tailed 4 |  |
| Sherpa, series: the series step → each spectrum fitted alone | 2 | 16 | 0 | 6 | 0 | signal low 2; closeness to the excitation scatter far 1, near 1; detector tailed 2 | signal low 16; closeness to the excitation scatter far 13, near 3; detector tailed 16 |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 18 | 5 | 0 | 1 | 0 | signal low 18; closeness to the excitation scatter far 15, near 3; detector tailed 18 | signal low 5; closeness to the excitation scatter far 5; detector tailed 5 |  |

Not run here: the changes whose input cannot be made on some of these, so the method gave no number there. They are listed apart, and counted neither as failures nor as helps.

| Choice change | where (the condition; on the real blanks: blank, line, background) | how many | why |
|---|---|---|---|
| Template fit, a setting that is not a choice: a ten times longer blank | E10-f\|Cu K\|3000 | 1 | no template: blank E10-k holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.425, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Cu K\|3000 | 1 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.310, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-c\|Ni K\|3000 | 1 | no template: blank E9.2-d holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.069, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Cu K\|3000 | 1 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 1.391, more than 1) |
| Template fit, a setting that is not a choice: a ten times longer blank | E9.2-d\|Ni K\|3000 | 1 | no template: blank E9.2-c holds too few counts for a blank of 10 x the data's exposure (it would need thinning by 2.375, more than 1) |

## EXAFS in fluorescence (the line against incident energy across an absorption edge)

Win condition: Fidelity of the edge step and of chi(k); the noise in chi(k). Scored on a synthetic scan across a K edge (tests/tools/xrf_exafs.py).

Scores: edge-step bias, χ(k) RMS, χ noise, failure rate.
Judged here: the edge step's relative bias, the RMS of k² χ(k) against the truth, the noise in k² χ(k), the failure rate.

The truth is plainly synthetic. The target's fluorescence below its edge is 0, so the pre-edge level of N(E) is 0 (only the edge's arctangent tail is left). Where a method gives fewer than 3 numbers below the edge (the narrow ranges, which give none below the tables' first beam), its pre-edge level is taken as 0 so that χ can be made, and its step is not scored (exafs_scores.csv's pre_edge says which); χ is scored only where the row's points cover all of k 3–10 (chi_range says why not). Either is "not scored here" in a pair, never worse for the side that lacks it. PyMca, PyXRF and Larch fit each point of the scan alone, with its own beam energy; the other engines fit the scan as one series (exafs_scores.csv's per_point). PyMca's, PyXRF's and Larch's models hold the excitation scatter at the beam energy, which moves along the scan, and one condition cannot hold 80 beam energies; the others read only the line, which does not move. So their changes in the series step change nothing here. Each of the three is calibrated at each point's beam energy: k(E) on the noise-free twin at every point's own beam, so a scale that moves with the beam distorts neither the step nor χ; the others have one k. Larch's estimates still jump from point to point above the edge, where the Compton peak crosses Cu Kβ, which no calibration undoes. The template fit and Sherpa on the measured blank are not run here: no blank is made for each point of a scan. The failure rate is the points with no number out of all the scans' points.

### Synthetic spectra

From the EXAFS scan scores (xrf_exafs.py); each count is a number of scan conditions.

The level columns are empty: this type's conditions are not broken down by the condition levels.

| Choice change | helps | hinders | mixed | no clear change | not scored | where it helps (count by level) | where it hinders | notes |
|---|---|---|---|---|---|---|---|---|
| reader, line width: free → fixed at the stated resolution | 0 | 3 | 0 | 3 | 0 |  |  |  |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | 0 | 0 | 0 | 6 | 0 |  |  |  |
| reader, series: the series step → each spectrum fitted alone | 0 | 6 | 0 | 0 | 0 |  |  |  |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 0 | 0 | 6 | 0 |  |  |  |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | 2 | 0 | 0 | 4 | 0 |  |  | the base gives no edge-step bias (2); the base gives no χ(k) RMS (2) |
| XeRay, series: each spectrum fitted alone → the series step | 6 | 0 | 0 | 0 | 0 |  |  | the base gives no edge-step bias (2); the base gives no χ noise (2); the base gives no χ(k) RMS (2) |
| XeRay, error on the line area: from the fit → the square root of the counts | 0 | 0 | 0 | 6 | 0 |  |  |  |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 0 | 4 | 2 | 0 | 0 |  |  | not scored here: the variant's edge-step bias (every scan's pre-edge taken as 0 (no numbers below the edge), so no step to score) (6); not scored here: the variant's χ noise (χ does not cover all of k 3-10 (k 6.11-9.91 only)) (3); not scored here: the variant's χ(k) RMS (χ does not cover all of k 3-10 (k 6.11-9.91 only)) (3) |
| PyMca, background: a SNIP strip → a polynomial | 2 | 1 | 0 | 3 | 0 |  |  |  |
| PyMca, line shape: Gaussian → Gaussian with tails | 2 | 3 | 0 | 1 | 0 |  |  |  |
| PyMca, line width: fixed at the stated resolution → free | 0 | 6 | 0 | 0 | 0 |  |  |  |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | 0 | 5 | 1 | 0 | 0 |  |  | not scored here: the variant's χ noise (χ does not cover all of k 3-10 (k 6.11-9.91 only)) (3); not scored here: the variant's χ(k) RMS (χ does not cover all of k 3-10 (k 6.11-9.91 only)) (3) |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | 2 | 0 | 0 | 4 | 0 |  |  |  |
| Larch, background: no background → a continuum whose amplitude is fitted | 5 | 0 | 1 | 0 | 0 |  |  | not recommended for this type |
| Larch, line width: fixed at the stated resolution → free | 2 | 3 | 1 | 0 | 0 |  |  |  |
| Larch, series: the series step → each spectrum fitted alone | 0 | 6 | 0 | 0 | 0 |  |  | the variant gives no edge-step bias (6); the variant gives no χ noise (6); the variant gives no χ(k) RMS (6) |
| Larch, error on the line area: from the fit → no error stated | 0 | 0 | 0 | 6 | 0 |  |  |  |
| PyXRF, escape peaks: ignored → modelled in the fit | 0 | 0 | 0 | 6 | 0 |  |  |  |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | 3 | 0 | 3 | 0 | 0 |  |  |  |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | 0 | 0 | 0 | 6 | 0 |  |  |  |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 6 | 0 | 0 | 0 | 0 |  |  |  |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | 0 | 4 | 2 | 0 | 0 |  |  | not scored here: the variant's edge-step bias (every scan's pre-edge taken as 0 (no numbers below the edge), so no step to score) (4) |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | 0 | 0 | 0 | 6 | 0 |  |  | not recommended for this type |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | 0 | 0 | 0 | 6 | 0 |  |  |  |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | 6 | 0 | 0 | 0 | 0 |  |  | the base gives no edge-step bias (6); the base gives no χ noise (6); the base gives no χ(k) RMS (6) |
| Template fit, series: the series step → each spectrum fitted alone | 0 | 0 | 0 | 0 | 0 |  |  | not run here on 6: its input cannot be made there (listed below the table, not counted) |
| Bayesian fit, line width: free → fixed at the stated resolution | 0 | 0 | 0 | 6 | 0 |  |  |  |
| Bayesian fit, escape peaks: modelled in the fit → ignored | 0 | 0 | 0 | 6 | 0 |  |  |  |
| Bayesian fit, series: the series step → each spectrum fitted alone | 0 | 6 | 0 | 0 | 0 |  |  |  |
| Template fit, a setting that is not a choice: a ten times longer blank | 0 | 0 | 0 | 0 | 0 |  |  | not run here on 6: its input cannot be made there (listed below the table, not counted) |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | 0 | 0 | 0 | 0 | 0 |  |  | not run here on 6: its input cannot be made there (listed below the table, not counted) |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | 0 | 0 | 0 | 0 | 0 |  |  | not run here on 6: its input cannot be made there (listed below the table, not counted) |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | 0 | 4 | 0 | 2 | 0 |  |  |  |
| Sherpa, background: a polynomial → a measured blank as template | 0 | 0 | 0 | 0 | 0 |  |  | not run here on 6: its input cannot be made there (listed below the table, not counted) |
| Sherpa, series: the series step → each spectrum fitted alone | 0 | 6 | 0 | 0 | 0 |  |  |  |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | 0 | 0 | 0 | 0 | 0 |  |  | not run here on 6: its input cannot be made there (listed below the table, not counted) |

Not run here: the changes whose input cannot be made on some of these, so the method gave no number there. They are listed apart, and counted neither as failures nor as helps.

| Choice change | where (the condition; on the real blanks: blank, line, background) | how many | why |
|---|---|---|---|
| Template fit, series: the series step → each spectrum fitted alone | cu_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, series: the series step → each spectrum fitted alone | cu_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, series: the series step → each spectrum fitted alone | cu_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, series: the series step → each spectrum fitted alone | zn_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, series: the series step → each spectrum fitted alone | zn_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, series: the series step → each spectrum fitted alone | zn_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: a ten times longer blank | cu_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: a ten times longer blank | cu_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: a ten times longer blank | cu_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: a ten times longer blank | zn_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: a ten times longer blank | zn_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: a ten times longer blank | zn_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | cu_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | cu_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | cu_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | zn_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | zn_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | zn_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | cu_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | cu_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | cu_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | zn_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | zn_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | zn_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, background: a polynomial → a measured blank as template | cu_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, background: a polynomial → a measured blank as template | cu_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, background: a polynomial → a measured blank as template | cu_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, background: a polynomial → a measured blank as template | zn_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, background: a polynomial → a measured blank as template | zn_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, background: a polynomial → a measured blank as template | zn_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | cu_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | cu_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | cu_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | zn_300 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | zn_1000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | zn_3000 | 1 | needs a no-line blank for each point of the scan, which xrf_template_source does not make for a condition outside the shootout's designs |

### Real blanks with a synthetic line

This bench has no data of this type.

## All engines side by side

Each engine's base, and its best variant for the type: among the variants changed from that very base and recommended for the type, the one with the most "helps" less "hinders" verdicts against it on this type and bench (more "helps" breaking a tie); no variant is shown where none helps more often than it hinders. Every row fitted the same spectra. Each cell is the median, across the conditions where every row gives the score, of how far the score is from ideal (lower is better, as in the verdicts), and in brackets on how many of those conditions the row is the nearest to ideal (rows level on a condition all win it). A row that is not scored here on a score (a missing input, not a failure: its score file says why, e.g. no numbers below the edge for an edge step) is left out of that column, counted in its header and named under the table. The pull SD is plain or robust row by row here (robust where at least half the row's fits failed). Sherpa's second base (Cash's statistic on the measured blank) and the W statistic changed from it are rows of their own, since W is what Sherpa is here for and it is one choice only from that base. A condition where a row's input cannot be made (not run here) is left out; a method not run here on any condition is left out of the table, and named under it.

### XFNTR curve, synthetic spectra

| Engine | Method | |worst point| (fraction of the truth; 8 curves) | |χ²/dof − ν/(ν − 2)| (per degree of freedom; 8 curves) | |pull SD − 1| (no unit; 8 curves) | failure rate (fraction of spectra; 8 curves) |
|---|---|---|---|---|---|
| reader | base | 0.0185 (0) | 0.296 (0) | 0.0912 (1) | 0 (8) |
| XeRay | base | 0.145 (1) | 62.1 (1) | 0.864 (1) | 0 (8) |
| XeRay | best variant: series: each spectrum fitted alone → the series step (helps on 5, hinders on 1) | 0.0881 (0) | 19.5 (1) | 0.922 (0) | 0 (8) |
| PyMca | base | 0.123 (0) | 135 (0) | 4.32 (0) | 0 (8) |
| PyMca | best variant: fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV (helps on 7, hinders on 1) | 0.0713 (1) | 23.1 (0) | 1.12 (0) | 0 (8) |
| PyXRF | base | 0.237 (0) | 305 (0) | 4.49 (0) | 0 (8) |
| PyXRF | best variant: fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV (helps on 8, hinders on 0) | 0.147 (0) | 31.8 (0) | 3.17 (0) | 0 (8) |
| Larch | base | 0.0611 (0) | 38.9 (0) | 4.86 (0) | 0 (8) |
| Template fit | base | 0.0148 (0) | 0.63 (0) | 0.118 (1) | 0 (8) |
| Template fit | best variant: a setting that is not a choice: a ten times longer blank (helps on 5, hinders on 1) | 0.013 (4) | 0.304 (0) | 0.05 (0) | 0 (8) |
| Bayesian fit | base | 0.0141 (0) | 0.315 (1) | 0.029 (2) | 0 (8) |
| Bayesian fit | best variant: a setting that is not a choice: Jeffreys' prior on the area instead of a flat one (helps on 1, hinders on 0) | 0.0139 (1) | 0.301 (1) | 0.0348 (0) | 0 (8) |
| Sherpa | base | 0.0334 (0) | 0.551 (0) | 0.122 (0) | 0 (8) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 4, hinders on 3) | 0.0148 (0) | 0.63 (0) | 0.118 (0) | 0 (8) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.0103 (1) | 0.183 (4) | 0.0523 (3) | 0 (8) |

Over 8 curves where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Burn test, synthetic spectra: the rate over the series

| Engine | Method | |rate bias| (fraction of the true rate; 4 series conditions) | rate SD (fraction of the true rate; 4 series conditions) | |rate pull SD − 1| (no unit; 4 series conditions) | failure rate (fraction of spectra; 6 series conditions) |
|---|---|---|---|---|---|
| reader | base | 0.0244 (0) | 0.155 (0) | 0.147 (0) | 0 (4) |
| reader | best variant: line width: free → fixed at the stated resolution (helps on 1, hinders on 0) | 0.0254 (0) | 0.157 (0) | 0.156 (0) | 0 (4) |
| XeRay | base | 0.169 (0) | 0.19 (0) | 0.423 (0) | 0 (6) |
| XeRay | best variant: statistics: unweighted least squares → least squares with weights from a first fit's model (helps on 2, hinders on 0) | 0.139 (0) | 0.174 (0) | 0.159 (1) | 0 (6) |
| PyMca | base | 0.0583 (0) | 0.189 (0) | 0.446 (0) | 0 (6) |
| PyXRF | base | 1.53 (0) | 0.451 (0) | 0.382 (0) | 0 (6) |
| PyXRF | best variant: statistics: least squares with weights from the data → least squares with weights from a first fit's model (helps on 2, hinders on 1) | 1.06 (0) | 0.353 (0) | 0.478 (0) | 0 (6) |
| Larch | base | 0.123 (0) | 0.164 (0) | 0.581 (0) | 0 (6) |
| Template fit | base | 0.0704 (0) | 0.122 (2) | 0.116 (0) | 0 (6) |
| Template fit | best variant: a setting that is not a choice: a ten times longer blank (helps on 2, hinders on 0) | 0.00549 (2) | 0.132 (1) | 0.131 (0) | 0 (6) |
| Bayesian fit | base | 0.0253 (0) | 0.153 (0) | 0.156 (0) | 0 (6) |
| Bayesian fit | best variant: line width: free → fixed at the stated resolution (helps on 1, hinders on 0) | 0.0298 (0) | 0.156 (0) | 0.154 (0) | 0 (6) |
| Sherpa | base | 0.0228 (0) | 0.156 (0) | 0.146 (0) | 0 (6) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 2, hinders on 1) | 0.0705 (0) | 0.122 (1) | 0.12 (1) | 0 (6) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.0105 (2) | 0.132 (0) | 0.0489 (2) | 0 (6) |

Over 6 series conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Burn test, real blanks with a synthetic line: the rate over the series

| Engine | Method | |rate bias| (fraction of the true rate; 24 series conditions) | rate SD (fraction of the true rate; 24 series conditions) | |rate pull SD − 1| (no unit; 24 series conditions) | failure rate (fraction of spectra; 24 series conditions) |
|---|---|---|---|---|---|
| reader | base | 0.0251 (3) | 0.081 (0) | 0.0878 (1) | 0 (24) |
| XeRay | base | 0.0819 (0) | 0.0831 (0) | 0.202 (1) | 0 (24) |
| XeRay | best variant: series: each spectrum fitted alone → the series step (helps on 12, hinders on 0) | 0.0549 (1) | 0.0736 (1) | 0.192 (1) | 0 (24) |
| PyMca | base | 0.0571 (4) | 0.0721 (0) | 0.262 (0) | 0 (24) |
| PyMca | best variant: fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV (helps on 10, hinders on 7) | 0.0521 (2) | 0.0801 (2) | 0.197 (3) | 0 (24) |
| PyXRF | base | 0.0965 (1) | 0.0607 (7) | 0.158 (1) | 0 (24) |
| PyXRF | best variant: fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV (helps on 11, hinders on 1) | 0.0328 (3) | 0.069 (4) | 0.167 (5) | 0 (24) |
| Larch | base | 0.112 (0) | 0.0988 (2) | 0.388 (1) | 0 (24) |
| Template fit | base | 0.0164 (3) | 0.0656 (0) | 0.104 (3) | 0 (24) |
| Bayesian fit | base | 0.0251 (0) | 0.0791 (0) | 0.0969 (0) | 0 (24) |
| Sherpa | base | 0.0386 (0) | 0.0817 (0) | 0.125 (1) | 0 (24) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 5, hinders on 0) | 0.0164 (4) | 0.0656 (1) | 0.104 (1) | 0 (24) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.0311 (4) | 0.064 (7) | 0.14 (6) | 0 (24) |

Over 24 series conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Burn test, each spectrum's estimate (the grid runs), synthetic spectra

| Engine | Method | |bias| (fraction of the truth; 41 conditions) | SD (fraction of the truth; 41 conditions) | |pull SD − 1| (no unit; 40 conditions) | failure rate (fraction of spectra; 43 conditions) |
|---|---|---|---|---|---|
| reader | base | 0.087 (2) | 0.133 (0) | 0.16 (0) | 0 (23) |
| reader | best variant: line width: free → fixed at the stated resolution (helps on 14, hinders on 4) | 0.0478 (2) | 0.1 (0) | 0.0681 (2) | 0 (24) |
| XeRay | base | 0.751 (1) | 0.191 (0) | 0.949 (1) | 0 (43) |
| XeRay | best variant: statistics: unweighted least squares → least squares with weights from a first fit's model (helps on 25, hinders on 0) | 0.716 (1) | 0.168 (1) | 0.561 (5) | 0 (43) |
| PyMca | base | 0.157 (1) | 0.0879 (2) | 0.545 (1) | 0 (43) |
| PyXRF | base | 0.622 (1) | 0.0184 (23) | 0.623 (1) | 0 (43) |
| PyXRF | best variant: fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV (helps on 11, hinders on 8) | 0.356 (0) | 0.0379 (14) | 0.47 (1) | 0 (43) |
| Larch | base | 0.229 (2) | 0.163 (1) | 3.33 (0) | 0 (43) |
| Template fit | base | 0.0734 (2) | 0.093 (0) | 0.283 (2) | 0 (43) |
| Template fit | best variant: a setting that is not a choice: a ten times longer blank (helps on 38, hinders on 0) | 0.0104 (11) | 0.0686 (9) | 0.0664 (6) | 0 (43) |
| Bayesian fit | base | 0.0652 (6) | 0.131 (0) | 0.137 (1) | 0 (43) |
| Bayesian fit | best variant: line width: free → fixed at the stated resolution (helps on 24, hinders on 1) | 0.0177 (6) | 0.101 (0) | 0.0353 (12) | 0 (43) |
| Sherpa | base | 0.111 (2) | 0.145 (0) | 0.0822 (6) | 0 (43) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 9, hinders on 5) | 0.0734 (0) | 0.093 (0) | 0.285 (0) | 0 (43) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.0231 (4) | 0.0856 (5) | 0.0702 (2) | 0 (43) |

Over 43 conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Burn test, each spectrum's estimate (the grid runs), real blanks with a synthetic line

| Engine | Method | |bias| (fraction of the truth; 88 conditions) | SD (fraction of the truth; 88 conditions) | |pull SD − 1| (no unit; 69 conditions) | failure rate (fraction of spectra; 96 conditions) |
|---|---|---|---|---|---|
| reader | base | 0.0986 (3) | 0.0922 (1) | 0.12 (1) | 0 (79) |
| reader | best variant: line width: free → fixed at the stated resolution (helps on 60, hinders on 11) | 0.0555 (20) | 0.0869 (0) | 0.0473 (17) | 0 (83) |
| XeRay | base | 0.385 (4) | 0.0741 (1) | 0.241 (1) | 0 (96) |
| XeRay | best variant: series: each spectrum fitted alone → the series step (helps on 54, hinders on 16) | 0.565 (0) | 0.0655 (13) | 0.283 (3) | 0 (96) |
| PyMca | base | 0.174 (6) | 0.0726 (11) | 0.409 (0) | 0 (96) |
| PyXRF | base | 0.266 (0) | 0.0576 (22) | 0.324 (1) | 0 (96) |
| PyXRF | best variant: escape peaks: ignored → modelled in the fit (helps on 47, hinders on 13) | 0.153 (10) | 0.057 (11) | 0.343 (3) | 0 (96) |
| Larch | base | 0.532 (1) | 0.237 (9) | 13.8 (0) | 0 (96) |
| Template fit | base | 0.101 (3) | 0.0838 (0) | 0.347 (0) | 0 (96) |
| Template fit | best variant: a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) (helps on 65, hinders on 4) | 0.101 (3) | 0.0838 (0) | 0.0945 (2) | 0 (96) |
| Bayesian fit | base | 0.107 (1) | 0.0905 (3) | 0.0858 (4) | 0 (96) |
| Bayesian fit | best variant: line width: free → fixed at the stated resolution (helps on 68, hinders on 8) | 0.0594 (23) | 0.0872 (0) | 0.0377 (19) | 0 (96) |
| Sherpa | base | 0.144 (7) | 0.12 (0) | 0.0733 (5) | 0 (96) |
| Sherpa | second base: Cash's statistic on the measured blank | 0.101 (2) | 0.0838 (0) | 0.37 (0) | 0 (96) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.116 (8) | 0.0673 (19) | 0.054 (13) | 0 (96) |

Over 96 conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Single spectrum, synthetic spectra

| Engine | Method | |bias| (fraction of the truth; 42 conditions) | |coverage − 0.68| (fraction of spectra; 33 conditions) | |pull SD − 1| (no unit; 33 conditions) | failure rate (fraction of spectra; 43 conditions) |
|---|---|---|---|---|---|
| reader | base | 0.09 (3) | 0.265 (0) | 0.279 (1) | 0 (23) |
| XeRay | base | 0.815 (1) | 0.32 (2) | 0.968 (0) | 0 (43) |
| XeRay | best variant: statistics: unweighted least squares → least squares with weights from a first fit's model (helps on 8, hinders on 0) | 0.797 (3) | 0.68 (1) | 0.839 (4) | 0 (43) |
| PyMca | base | 0.161 (2) | 0.63 (1) | 0.556 (0) | 0 (43) |
| PyXRF | base | 0.649 (2) | 0.68 (0) | 0.74 (0) | 0 (43) |
| Larch | base | 0.243 (3) | 0.655 (0) | 10.4 (1) | 0 (43) |
| Larch | best variant: series: the series step → each spectrum fitted alone (helps on 12, hinders on 3) | 0.433 (1) | 0.305 (1) | 0.547 (1) | 0 (43) |
| Template fit | base | 0.0728 (2) | 0.31 (0) | 0.419 (0) | 0 (43) |
| Template fit | best variant: series: the series step → each spectrum fitted alone (helps on 11, hinders on 0) | 0.0783 (2) | 0.255 (2) | 0.271 (0) | 0 (43) |
| Bayesian fit | base | 0.0619 (6) | 0.195 (2) | 0.178 (2) | 0 (43) |
| Sherpa | base | 0.142 (3) | 0.59 (1) | 0.129 (9) | 0 (43) |
| Sherpa | best variant: series: the series step → each spectrum fitted alone (helps on 8, hinders on 5) | 0.339 (0) | 0.18 (11) | 0.19 (7) | 0 (43) |
| Sherpa | second base: Cash's statistic on the measured blank | 0.0728 (0) | 0.31 (0) | 0.42 (0) | 0 (43) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.023 (15) | 0.09 (15) | 0.0774 (8) | 0 (43) |

Over 43 conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Single spectrum, real blanks with a synthetic line

| Engine | Method | |bias| (fraction of the truth; 88 conditions) | |coverage − 0.68| (fraction of spectra; 69 conditions) | |pull SD − 1| (no unit; 69 conditions) | failure rate (fraction of spectra; 96 conditions) |
|---|---|---|---|---|---|
| reader | base | 0.0986 (16) | 0.215 (12) | 0.12 (3) | 0 (79) |
| XeRay | base | 0.385 (3) | 0.58 (4) | 0.241 (1) | 0 (96) |
| XeRay | best variant: statistics: unweighted least squares → least squares with weights from a first fit's model (helps on 29, hinders on 20) | 0.38 (1) | 0.65 (2) | 0.162 (9) | 0 (96) |
| PyMca | base | 0.174 (10) | 0.6 (4) | 0.409 (0) | 0 (96) |
| PyMca | best variant: fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV (helps on 40, hinders on 30) | 0.169 (9) | 0.46 (5) | 0.381 (0) | 0 (95) |
| PyXRF | base | 0.266 (6) | 0.68 (2) | 0.324 (4) | 0 (96) |
| Larch | base | 0.532 (2) | 0.66 (0) | 13.8 (0) | 0 (96) |
| Template fit | base | 0.101 (9) | 0.44 (0) | 0.347 (0) | 0 (96) |
| Template fit | best variant: series: the series step → each spectrum fitted alone (helps on 37, hinders on 1) | 0.119 (6) | 0.38 (7) | 0.222 (3) | 0 (96) |
| Bayesian fit | base | 0.107 (5) | 0.225 (7) | 0.0858 (7) | 0 (96) |
| Sherpa | base | 0.144 (6) | 0.475 (2) | 0.0733 (15) | 0 (96) |
| Sherpa | best variant: series: the series step → each spectrum fitted alone (helps on 31, hinders on 19) | 0.231 (3) | 0.13 (19) | 0.15 (7) | 0 (96) |
| Sherpa | second base: Cash's statistic on the measured blank | 0.101 (7) | 0.44 (0) | 0.37 (0) | 0 (96) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.116 (9) | 0.385 (9) | 0.054 (20) | 0 (96) |

Over 96 conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Detection limit, synthetic spectra: false alarms, detection power and calibrated p-values

| Engine | Method | |false alarms − 0.05| (fraction of bare spectra; 4 conditions) | 1 − detection power (fraction of spectra; 4 conditions) | KS distance (no unit; 4 conditions) | failure rate (fraction of spectra; 4 conditions) |
|---|---|---|---|---|---|
| reader | base | 0.147 (2) | 0.945 (0) | 0.727 (0) | 0.719 (0) |
| reader | best variant: series: the series step → each spectrum fitted alone (helps on 2, hinders on 0) | 0.275 (0) | 0.95 (0) | 0.613 (0) | 0.598 (0) |
| XeRay | base | 0.05 (0) | 0.998 (0) | 0.659 (0) | 0 (4) |
| PyMca | base | 0.95 (0) | 0.792 (0) | 0.999 (0) | 0 (4) |
| PyMca | best variant: background: a SNIP strip → a polynomial (helps on 3, hinders on 1) | 0.95 (0) | 0.562 (2) | 1 (0) | 0 (4) |
| PyXRF | base | 0.05 (0) | 1 (0) | 0.5 (0) | 0 (4) |
| Larch | base | 0.95 (0) | 0.358 (1) | 1 (0) | 0 (4) |
| Template fit | base | 0.595 (0) | 0.518 (0) | 0.612 (0) | 0 (4) |
| Template fit | best variant: a setting that is not a choice: a ten times longer blank (helps on 4, hinders on 0) | 0.0525 (2) | 0.34 (1) | 0.141 (2) | 0 (4) |
| Bayesian fit | base | 0.882 (0) | 0.927 (0) | 0.915 (0) | 0 (4) |
| Bayesian fit | best variant: line width: free → fixed at the stated resolution (helps on 3, hinders on 0) | 0.73 (0) | 0.94 (0) | 0.872 (0) | 0 (4) |
| Sherpa | base | 0.577 (0) | 0.815 (0) | 0.696 (0) | 0 (4) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 2, hinders on 0) | 0.622 (0) | 0.512 (0) | 0.662 (0) | 0 (4) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.065 (1) | 0.495 (0) | 0.176 (2) | 0 (4) |

Over 4 conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Detection limit, real blanks with a synthetic line: false alarms, detection power and calibrated p-values

| Engine | Method | |false alarms − 0.05| (fraction of bare spectra; 24 conditions) | 1 − detection power (fraction of spectra; 24 conditions) | KS distance (no unit; 24 conditions) | failure rate (fraction of spectra; 24 conditions) |
|---|---|---|---|---|---|
| reader | base | 0.0575 (5) | 0.867 (0) | 0.5 (6) | 0.319 (0) |
| XeRay | base | 0.05 (3) | 0.98 (0) | 0.576 (0) | 0 (19) |
| XeRay | best variant: error on the line area: from the fit → the square root of the counts (helps on 8, hinders on 2) | 0.95 (0) | 0.573 (1) | 1 (0) | 0 (24) |
| PyMca | base | 0.95 (0) | 0.667 (0) | 1 (0) | 0 (24) |
| PyMca | best variant: background: a SNIP strip → a polynomial (helps on 17, hinders on 1) | 0.725 (0) | 0.49 (3) | 0.765 (0) | 0 (24) |
| PyXRF | base | 0.95 (2) | 0.487 (5) | 0.999 (1) | 0 (24) |
| PyXRF | best variant: escape peaks: ignored → modelled in the fit (helps on 5, hinders on 1) | 0.245 (2) | 0.502 (6) | 0.5 (2) | 0 (24) |
| Larch | base | 0.617 (1) | 0.87 (0) | 0.784 (1) | 0 (24) |
| Template fit | base | 0.677 (1) | 0.535 (1) | 0.743 (0) | 0 (24) |
| Template fit | best variant: a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) (helps on 20, hinders on 0) | 0.07 (5) | 0.477 (3) | 0.526 (4) | 0 (24) |
| Bayesian fit | base | 0.355 (3) | 0.62 (0) | 0.822 (0) | 0 (24) |
| Bayesian fit | best variant: a setting that is not a choice: Jeffreys' prior on the area instead of a flat one (helps on 19, hinders on 0) | 0.105 (2) | 0.625 (1) | 0.685 (0) | 0.000625 (12) |
| Sherpa | base | 0.847 (0) | 0.75 (0) | 0.881 (3) | 0 (24) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 14, hinders on 5) | 0.68 (0) | 0.52 (0) | 0.753 (0) | 0 (24) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 0.05 (6) | 0.445 (7) | 0.655 (8) | 0 (19) |

Over 24 conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### Detection limit, the false signal (the grid runs), real blanks with a synthetic line

| Engine | Method | detection threshold (photons per 100 background counts in the box; 22 bare-blank conditions) | failure rate (fraction of spectra; 24 bare-blank conditions) |
|---|---|---|---|
| reader | base | 40 (0) | 0.075 (9) |
| reader | best variant: refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's (helps on 9, hinders on 2) | 0 (14) | 0.4 (4) |
| XeRay | base | 77.2 (0) | 0 (24) |
| XeRay | best variant: series: each spectrum fitted alone → the series step (helps on 12, hinders on 1) | 72.4 (0) | 0 (24) |
| PyMca | base | 20.6 (0) | 0 (24) |
| PyMca | best variant: line shape: Gaussian → Gaussian with tails (helps on 21, hinders on 3) | 9.18 (0) | 0 (24) |
| PyXRF | base | 26.5 (2) | 0 (24) |
| PyXRF | best variant: escape peaks: ignored → modelled in the fit (helps on 12, hinders on 1) | 5.81 (3) | 0 (24) |
| Larch | base | 13.2 (5) | 0 (24) |
| Template fit | base | 31.6 (0) | 0 (24) |
| Template fit | best variant: a setting that is not a choice: the blank smoothed over 5 channels (helps on 16, hinders on 5) | 22.1 (0) | 0 (24) |
| Bayesian fit | base | 33 (0) | 0 (24) |
| Bayesian fit | best variant: line width: free → fixed at the stated resolution (helps on 20, hinders on 4) | 9.93 (0) | 0 (24) |
| Sherpa | base | 47.8 (0) | 0 (24) |
| Sherpa | best variant: background: a polynomial → a measured blank as template (helps on 17, hinders on 4) | 25.9 (0) | 0 (24) |
| Sherpa | from the second base, statistics: Poisson likelihood → W statistic against a measured background | 18.8 (1) | 0 (24) |

Over 24 bare-blank conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

### EXAFS in fluorescence, synthetic spectra

| Engine | Method | |edge-step bias| (fraction of the true step; 4 scan conditions, 2 rows not scored here) | χ(k) RMS (k² χ, Å⁻²; 4 scan conditions) | χ noise (k² χ, Å⁻²; 4 scan conditions) | failure rate (fraction of spectra; 6 scan conditions) |
|---|---|---|---|---|---|
| reader | base | 0.0065 (2) | 1.81 (0) | 1.81 (0) | 0 (6) |
| XeRay | base | 0.332 (0) | 3.02 (0) | 3.02 (0) | 0 (6) |
| XeRay | best variant: series: each spectrum fitted alone → the series step (helps on 6, hinders on 0) | 0.039 (0) | 1.71 (0) | 1.72 (0) | 0 (6) |
| PyMca | base | 0.0686 (0) | 1.98 (0) | 1.97 (0) | 0 (6) |
| PyMca | best variant: background: a SNIP strip → a polynomial (helps on 2, hinders on 1) | 0.0543 (0) | 1.82 (0) | 1.81 (1) | 0 (6) |
| PyXRF | base | not scored here: no numbers below the edge | 1.64 (0) | 1.67 (0) | 0.2 (0) |
| PyXRF | best variant: statistics: least squares with weights from the data → least squares with weights from a first fit's model (helps on 2, hinders on 0) | not scored here: no numbers below the edge | 1.57 (4) | 1.59 (3) | 0.2 (0) |
| Larch | base | 0.735 (0) | 127 (0) | 153 (0) | 0 (6) |
| Bayesian fit | base | 0.0143 (0) | 1.84 (0) | 1.84 (0) | 0 (6) |
| Sherpa | base | 0.00388 (2) | 1.81 (0) | 1.81 (0) | 0 (6) |

Over 6 scan conditions where every row has results; the engines without results here are not run yet on this bench, or gave none.

Left out of the |edge-step bias| column, not scored here (a missing input, not a failure): PyXRF, base (every scan's pre-edge taken as 0 (no numbers below the edge), so no step to score); PyXRF, best variant: statistics: least squares with weights from the data → least squares with weights from a first fit's model (helps on 2, hinders on 0) (every scan's pre-edge taken as 0 (no numbers below the edge), so no step to score).

Not run here on any condition, so not in the table: `sherpa:stat=cash/bkg=template`, `sherpa:stat=wstat/bkg=template`, `template:win=2/series=0`, `template:win=2/series=1`, `template:win=2/series=1/exp=10`, `template:win=2/series=1/smooth=5`, `template:win=2/series=1/terr=1`.

## Not runnable one-factor changes

The changes from the bases that the tools cannot make, or cannot make as one factor, with why. Nothing is dropped silently.

| Change | Benches | Why |
|---|---|---|
| reader, background: a polynomial → no background | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with background: no background also has line shape: does not apply instead of Gaussian; line width: does not apply instead of free; centre and energy scale: does not apply instead of the line centre free; escape peaks: ignored instead of stripped from the spectrum before the fit; statistics: does not apply instead of Poisson likelihood; series: each spectrum fitted alone instead of the series step; error on the line area: the square root of the counts instead of from the fit; refusal: never refuse instead of refuse a fit that cannot be made |
| reader, statistics: Poisson likelihood → least squares with weights from the data | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with statistics: least squares with weights from the data also has escape peaks: ignored instead of stripped from the spectrum before the fit |
| reader, error on the line area: from the fit → the square root of the counts | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with error on the line area: the square root of the counts also has background: no background instead of a polynomial; line shape: does not apply instead of Gaussian; line width: does not apply instead of free; centre and energy scale: does not apply instead of the line centre free; escape peaks: ignored instead of stripped from the spectrum before the fit; statistics: does not apply instead of Poisson likelihood; series: each spectrum fitted alone instead of the series step; refusal: never refuse instead of refuse a fit that cannot be made |
| reader, refusal: refuse a fit that cannot be made → never refuse | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with refusal: never refuse also has background: no background instead of a polynomial; line shape: does not apply instead of Gaussian; line width: does not apply instead of free; centre and energy scale: does not apply instead of the line centre free; escape peaks: ignored instead of stripped from the spectrum before the fit; statistics: does not apply instead of Poisson likelihood; series: each spectrum fitted alone instead of the series step; error on the line area: the square root of the counts instead of from the fit |
| PyMca, background: a SNIP strip → a continuum whose amplitude is fitted | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with background: a continuum whose amplitude is fitted also has statistics: least squares with weights from a first fit's model instead of least squares with weights from the data; series: the series step instead of each spectrum fitted alone |
| PyMca, statistics: least squares with weights from the data → least squares with weights from a first fit's model | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with statistics: least squares with weights from a first fit's model also has series: the series step instead of each spectrum fitted alone |
| PyMca, series: each spectrum fitted alone → the series step | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with series: the series step also has statistics: least squares with weights from a first fit's model instead of least squares with weights from the data |
| PyXRF, error on the line area: from the fit → no error stated | synthetic, blanks | only the untuned PyXRF reports no error, and it is a different computation from the base, so the change would not be one factor |
| Larch, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with fit window: the target's lines plus or minus 1 keV also has background: a continuum whose amplitude is fitted instead of no background |
| Larch, series: the series step → each spectrum fitted alone | blanks | left out on the blanks bench: Larch fitting each spectrum alone takes hours there |
| reader, from each spectrum fitted alone, background: a polynomial → no background | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with background: no background also has line shape: does not apply instead of Gaussian; line width: does not apply instead of free; centre and energy scale: does not apply instead of the line centre free; escape peaks: ignored instead of stripped from the spectrum before the fit; statistics: does not apply instead of Poisson likelihood; error on the line area: the square root of the counts instead of from the fit; refusal: never refuse instead of refuse a fit that cannot be made |
| reader, from each spectrum fitted alone, statistics: Poisson likelihood → least squares with weights from the data | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with statistics: least squares with weights from the data also has escape peaks: ignored instead of stripped from the spectrum before the fit |
| reader, from each spectrum fitted alone, error on the line area: from the fit → the square root of the counts | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with error on the line area: the square root of the counts also has background: no background instead of a polynomial; line shape: does not apply instead of Gaussian; line width: does not apply instead of free; centre and energy scale: does not apply instead of the line centre free; escape peaks: ignored instead of stripped from the spectrum before the fit; statistics: does not apply instead of Poisson likelihood; refusal: never refuse instead of refuse a fit that cannot be made |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → never refuse | synthetic, blanks | the tool has no setting for it yet: the nearest it can run with refusal: never refuse also has background: no background instead of a polynomial; line shape: does not apply instead of Gaussian; line width: does not apply instead of free; centre and energy scale: does not apply instead of the line centre free; escape peaks: ignored instead of stripped from the spectrum before the fit; statistics: does not apply instead of Poisson likelihood; error on the line area: the square root of the counts instead of from the fit |
| Larch, from each spectrum fitted alone, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | synthetic | the tool has no setting for it yet: the nearest it can run with fit window: the target's lines plus or minus 1 keV also has background: a continuum whose amplitude is fitted instead of no background |
| Larch, from each spectrum fitted alone, error on the line area: from the fit → no error stated | synthetic | the tool has no setting for it yet: the nearest it can run with error on the line area: no error stated also has error on the line area: from the fit instead of no error stated |
| Larch, from each spectrum fitted alone, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | blanks | left out on the blanks bench: Larch fitting each spectrum alone takes hours there |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | blanks | left out on the blanks bench: Larch fitting each spectrum alone takes hours there |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | blanks | left out on the blanks bench: Larch fitting each spectrum alone takes hours there |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | blanks | left out on the blanks bench: Larch fitting each spectrum alone takes hours there |
| Larch, from each spectrum fitted alone, error on the line area: from the fit → no error stated | blanks | left out on the blanks bench: Larch fitting each spectrum alone takes hours there |
| Sherpa, statistics: Poisson likelihood → W statistic against a measured background | synthetic, blanks | the W statistic needs the measured blank as its background, so from the quadratic it would change two choices; it is run as one factor from Sherpa's second base (Cash's statistic on the measured blank) |

The planned engines have no tool yet, so none of their options runs:

| Engine | Options it declares | Why |
|---|---|---|
| A gamma-spectroscopy peak-fitting tool | none declared yet | the engine is planned: no tool runs it yet |

The two recommenders (the hybrid one in the repository, scored on its own page (recommender.md); the learned one planned) declare every option, since they hand each fit to an engine; the options only they declare are lines modelled: the whole family at tabulated ratios; line shape: the detector's measured line shape; series: a joint fit of the whole series; error on the line area: bootstrap; the catalog lists them all ([catalog.md](catalog.md)).

## How a verdict is made

For each condition (or XFNTR curve), the variant and its base fitted the same spectra. Each score of the type is turned into how far it is from ideal, lower for the better method: |bias|, the bias being the mean of estimate/truth − 1 (a fraction of the truth); the SD of estimate/truth − 1; |pull SD − 1|; |coverage − 0.68|; the worst point; |χ²/dof − ν/(ν − 2)| for the chi-squared of the shape (below); for the detection limit's grid runs' section the detection threshold (below); and, for every type whose rows carry the number of spectra and of failures, the failure rate, refusals counted as failures (for an XFNTR curve out of repeats × points; on the weakest line for the false signal). A clear rise in failures hinders.

The experiment types' own scores, in the same way: for the time series |rate bias| (fitted rate / true rate − 1, averaged over series), the rate's SD over series, and |rate pull SD − 1|; for the detection limit |false alarms − 0.05| (the fraction of bare spectra whose stated p-value is below 0.05), 1 − the detection power at 100 photons at the threshold that gives 5 % false alarms on that condition's bare spectra (the fair comparison when a method's p-values are not calibrated), and the Kolmogorov–Smirnov distance of the stated p-values from uniform (0 for calibrated p-values, apart from its own noise); for EXAFS |edge-step bias|, the RMS of k² χ(k) against the truth over k 3–10 Å⁻¹, and the noise in k² χ(k) (its SD over scans). A row with a status other than ok is not run here, with its reason. The false alarms and the KS distance assume an unbounded estimate with Gaussian errors; a posterior bounded at ≥ 0 (the Bayesian fit) loses them by construction, while the power at the empirical threshold is fair to it. A method that refuses at least 95 % of the bare spectra has no empirical threshold: any number it gives counts as a detection.

The detection threshold (the grid runs' false signal) is |M| + 3 S, where M and S are the mean and SD of the estimates on the bare blanks over all n spectra, refusals and failures counted as estimates of 0: with k = n − failed fitted spectra of mean m and SD s, M = m k / n and S = √(((k − 1) s² + k m² − n M²) / (n − 1)). Its standard error is √(SE(M)² + 9 SE(S)²), with SE(M) = S / √n and SE(S) = S / √(2 (n − 1)). The results give m and s only where at least 3 spectra were fitted, so with fewer than 3 fitted every estimate is taken as 0 (a threshold of 0), the same for 0, 1 or 2 fitted; so the threshold never rises as refusals rise. Refusing every blank therefore scores well on false signal; the failure rate on the weakest line pushes back, and so does the detection power of the types runs' section.

The pull SD is plain or robust for both rows of a pair, decided once: the robust pull SD (1.4826 × the median absolute deviation of the pulls) for both if either row has at least half its fits failed, else the plain pull SD for both. If the robust pull SD is then missing on one side only, the rule for a score one side cannot give applies (below). It is not scored when both sides lack it, or when the run has no robust scores at all.

The chi-squared of an XFNTR curve sums, over its strong points (at least 100 photons), the squared distance of the mean ratio from 1 in units of its error; the error is the SD of the repeats, so each term is a t² with ν = repeats − 1 degrees of freedom, not a χ². Its ideal per degree of freedom is therefore ν/(ν − 2) (9/7 for 10 repeats), not 1, and one term's variance is 2 ν² (ν − 1) / ((ν − 2)² (ν − 4)). The degrees of freedom are the strong points with a finite result, less one for the free scale; the results divided by all the strong points less one, so the value is rescaled to the finite ones, and with at most one finite strong point it is missing.

A change in a score counts only if it is clear. For a bias (of the estimate, of the rate, of the edge step): more than 2 × √(se₁² + se₂²), from the two rows' standard errors of the bias. For the other scores: more than 10 % of the larger of the two values, and more than the score's own spread between two halves of the series, taken as 2 × √(se₁² + se₂²). The standard errors of the false alarms, the detection power, the KS distance and the χ(k) RMS are the files' own (over the replicates; the power's is conditional on the empirical threshold; the KS distance's is a bootstrap of 200 resamples of whole series, since the 10 bare spectra of a series share their fit); the others come from the row's counts: an SD (the precision, the rate's SD and pull SD, the χ noise), SD / √(2 (n − 1)) with n the fits, series or scans it is over; a robust one with the median absolute deviation's efficiency 0.37; a fraction p of n, √(max(p (1 − p), 1/n) / n), so that a fraction of 0 or 1 still has an error; the detection threshold, as above; chi-squared per degree of freedom, √(2 ν² (ν − 1) / ((ν − 2)² (ν − 4)) / dof), for ν > 4. With ν ≤ 4, or where the curve's points are not in the results, chi-squared has no standard error and a change must exceed 50 % instead of 10 %; with ν ≤ 2 its ideal is infinite and it is not given. The worst point has no standard error, so for it the 10 % rule stands alone. The score files give no halves, hence the counts.

A score one side gives and the other cannot (all its fits failed, say) counts against the side that cannot: worse for the variant if only the base gives it, better if only the variant does. The page says so in the notes ("the variant gives no pull SD"). A score neither side gives is "not scored", never guessed. The exception is a score whose input is missing on one side's points, which that row says itself (EXAFS: the step of a scan with no numbers below the edge, and χ where the points do not cover all of k 3–10, as with the narrow ranges): it is "not scored here" for the pair, like a pair not run here, and the note gives the reason.

Then the pair helps if some score improved clearly and none worsened clearly, hinders if the other way round, is mixed if both, and makes no clear change if no score moved clearly. A change whose variant makes a choice outside the type's appropriate choices is marked "not recommended for this type" and still counted; the mark looks at the variant's choices only, so a change away from a base that is itself inappropriate is not marked. A grid change with no results in a run (its library did not import, say, or the run stopped partway) is listed as "no results in the run". A pair whose input cannot be made on its condition (the ten times longer blank where the other blank holds too few counts; the measured blank on an EXAFS scan) is "not run here": listed apart under the type's table with the reason, and counted neither as failures nor as helps.

**Caveat on the standard errors.** They treat the spectra as independent. For the engines with the series step, the ten spectra of a series share the fit of their sum, so the standard errors may be too small and a change may look clear when it is not. Pairing the two methods on the same draws works the other way, cancelling noise the two share. The net effect is not measured.

**A worked pair.** XFNTR curve, synthetic spectra, condition `xfntr_hard`: reader, line width: free → fixed at the stated resolution, the same spectra for both.

Bias and precision are relative to the truth: the bias is the mean of estimate/truth − 1 and the precision the SD of estimate/truth − 1, so 0.01 is 1 % of the true photons.

| Score | unit | base | variant | change in how far from ideal | clear if the change is | note | verdict |
|---|---|---|---|---|---|---|---|
| worst point | fraction of the truth | 0.0186 (0.0186 from ideal) | 0.0222 (0.0222 from ideal) | +0.00358 | more than 0.00222 (10 % of 0.0222; no standard error) |  | hinders |
| chi-squared of the shape | per degree of freedom | 2.63 (1.34 from ideal) | 4.22 (2.93 from ideal) | +1.59 | more than 0.422 (10 % of 4.22) and more than 2 × √(0.49² + 0.49²) = 1.39 | t² terms with 9 degrees of freedom (10 repeats), ideal 1.29, 22 degrees of freedom of the curve; t² terms with 9 degrees of freedom (10 repeats), ideal 1.29, 22 degrees of freedom of the curve | hinders |
| pull SD | no unit | 1.14 (0.138 from ideal) | 1.16 (0.163 from ideal) | +0.0248 | more than 0.116 (10 % of 1.16) and more than 2 × √(0.0532² + 0.0543²) = 0.152 |  | no clear change |
| failure rate | fraction of spectra | 0 (0 from ideal) | 0 (0 from ideal) | +0 | more than 0 (10 % of 0) and more than 2 × √(0.00435² + 0.00435²) = 0.0123 |  | no clear change |

So the pair hinders for this type.

## Appendix: ids, code and commands

The method ids are those the tools run (tests/tools/xrf_tune.py reads the tuned ones). The bases and the changes are made by fitbench.grid from fitbench.adapters; the experiment types, their scores and appropriate choices are in fitbench.experiments; the levels in fitbench.levels; the verdicts in fitbench.paired. The plain reference ids are in fitbench.adapters.REFERENCE.

| Engine | Base id | Other base ids (each spectrum alone, second run; Sherpa's second base) | Plain reference id |
|---|---|---|---|
| reader | `p1p3` | `readereach:m=p1p3` | `p1p3` |
| XeRay | `xeray:win=2/wt=0` |  | `xeray` |
| PyMca | `pymca:tails=0/bg=s30` |  | `pymca` |
| PyXRF | `pyxrf:bgw=0.5/wt=data` |  | `pyxrf` |
| Larch | `larch:scatter=full/each=0` | `larch:scatter=full/each=1` | `larch` |
| Template fit | `template:win=2/series=1` |  | `template:win=2/series=1` |
| Bayesian fit | `bayes:win=2/series=1` |  | `bayes:win=2/series=1` |
| Sherpa | `sherpa:stat=cash/bkg=poly` | `sherpa:stat=cash/bkg=template` | `sherpa:stat=cash/bkg=poly` |

Each change, with its ids:

| Choice change | Base id | Variant id |
|---|---|---|
| reader, line width: free → fixed at the stated resolution | `p1p3` | `p1p2p3` |
| reader, escape peaks: stripped from the spectrum before the fit → ignored | `p1p3` | `p1` |
| reader, series: the series step → each spectrum fitted alone | `p1p3` | `readereach:m=p1p3` |
| reader, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | `p1p3` | `p1p3+credible` |
| XeRay, statistics: unweighted least squares → least squares with weights from a first fit's model | `xeray:win=2/wt=0` | `xeray:win=2/wt=1` |
| XeRay, series: each spectrum fitted alone → the series step | `xeray:win=2/wt=0` | `xeray:series=1` |
| XeRay, error on the line area: from the fit → the square root of the counts | `xeray:win=2/wt=0` | `xeray` |
| PyMca, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | `pymca:tails=0/bg=s30` | `pymca:tails=0/bg=s30/range=narrow` |
| PyMca, background: a SNIP strip → a polynomial | `pymca:tails=0/bg=s30` | `pymca:tails=0/bg=c2` |
| PyMca, line shape: Gaussian → Gaussian with tails | `pymca:tails=0/bg=s30` | `pymca:tails=1/bg=s30` |
| PyMca, line width: fixed at the stated resolution → free | `pymca:tails=0/bg=s30` | `pymca:tails=0/bg=s30/width=free` |
| PyXRF, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | `pyxrf:bgw=0.5/wt=data` | `pyxrf:bgw=0.5/wt=data/range=narrow` |
| PyXRF, escape peaks: ignored → modelled in the fit | `pyxrf:bgw=0.5/wt=data` | `pyxrf:bgw=0.5/wt=data/esc=1` |
| PyXRF, statistics: least squares with weights from the data → least squares with weights from a first fit's model | `pyxrf:bgw=0.5/wt=data` | `pyxrf:bgw=0.5/wt=model` |
| Larch, background: no background → a continuum whose amplitude is fitted | `larch:scatter=full/each=0` | `larch:scatter=full/each=0/bg=1` |
| Larch, line width: fixed at the stated resolution → free | `larch:scatter=full/each=0` | `larch:scatter=full/each=0/width=free` |
| Larch, series: the series step → each spectrum fitted alone | `larch:scatter=full/each=0` | `larch:scatter=full/each=1` |
| Larch, error on the line area: from the fit → no error stated | `larch:scatter=full/each=0` | `larch` |
| reader, from each spectrum fitted alone, line width: free → fixed at the stated resolution | `readereach:m=p1p3` | `readereach:m=p1p2p3` |
| reader, from each spectrum fitted alone, escape peaks: stripped from the spectrum before the fit → ignored | `readereach:m=p1p3` | `readereach:m=p1` |
| reader, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | `readereach:m=p1p3` | `p1p3` |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → refuse the whole series when the sum's line cannot be the element's | `readereach:m=p1p3` | `readereach:m=p1p3+credible` |
| Larch, from each spectrum fitted alone, background: no background → a continuum whose amplitude is fitted | `larch:scatter=full/each=1` | `larch:scatter=full/each=1/bg=1` |
| Larch, from each spectrum fitted alone, line width: fixed at the stated resolution → free | `larch:scatter=full/each=1` | `larch:scatter=full/each=1/width=free` |
| Larch, from each spectrum fitted alone, series: each spectrum fitted alone → the series step | `larch:scatter=full/each=1` | `larch:scatter=full/each=0` |
| Template fit, series: the series step → each spectrum fitted alone | `template:win=2/series=1` | `template:win=2/series=0` |
| Bayesian fit, line width: free → fixed at the stated resolution | `bayes:win=2/series=1` | `bayes:win=2/series=1/width=detector` |
| Bayesian fit, escape peaks: modelled in the fit → ignored | `bayes:win=2/series=1` | `bayes:win=2/series=1/esc=0` |
| Bayesian fit, series: the series step → each spectrum fitted alone | `bayes:win=2/series=1` | `bayes:win=2/series=0` |
| Template fit, a setting that is not a choice: a ten times longer blank | `template:win=2/series=1` | `template:win=2/series=1/exp=10` |
| Template fit, a setting that is not a choice: the blank smoothed over 5 channels | `template:win=2/series=1` | `template:win=2/series=1/smooth=5` |
| Template fit, a setting that is not a choice: the blank's counting noise added to the error (to first order: about 0.73 x its real size on a sparse box at one exposure) | `template:win=2/series=1` | `template:win=2/series=1/terr=1` |
| Bayesian fit, a setting that is not a choice: Jeffreys' prior on the area instead of a flat one | `bayes:win=2/series=1` | `bayes:win=2/series=1/prior=jeffreys` |
| Sherpa, background: a polynomial → a measured blank as template | `sherpa:stat=cash/bkg=poly` | `sherpa:stat=cash/bkg=template` |
| Sherpa, series: the series step → each spectrum fitted alone | `sherpa:stat=cash/bkg=poly` | `sherpa:stat=cash/bkg=poly/series=0` |
| Sherpa, from Cash's statistic on the measured blank, statistics: Poisson likelihood → W statistic against a measured background | `sherpa:stat=cash/bkg=template` | `sherpa:stat=wstat/bkg=template` |

The nearest ids of the not runnable changes:

| Change | Nearest id the tools run |
|---|---|
| reader, background: a polynomial → no background | `window` |
| reader, statistics: Poisson likelihood → least squares with weights from the data | `fit_data` |
| reader, error on the line area: from the fit → the square root of the counts | `window` |
| reader, refusal: refuse a fit that cannot be made → never refuse | `window` |
| PyMca, background: a SNIP strip → a continuum whose amplitude is fitted | `pymca:tails=0/bg=s30/series=1/cont=free` |
| PyMca, statistics: least squares with weights from the data → least squares with weights from a first fit's model | `pymca:tails=0/bg=s30/series=1` |
| PyMca, series: each spectrum fitted alone → the series step | `pymca:tails=0/bg=s30/series=1` |
| Larch, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | `larch:scatter=narrow/each=0` |
| reader, from each spectrum fitted alone, background: a polynomial → no background | `window` |
| reader, from each spectrum fitted alone, statistics: Poisson likelihood → least squares with weights from the data | `readereach:m=fit_data` |
| reader, from each spectrum fitted alone, error on the line area: from the fit → the square root of the counts | `window` |
| reader, from each spectrum fitted alone, refusal: refuse a fit that cannot be made → never refuse | `window` |
| Larch, from each spectrum fitted alone, fit window: the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam → the target's lines plus or minus 1 keV | `larch:scatter=narrow/each=1` |
| Larch, from each spectrum fitted alone, error on the line area: from the fit → no error stated | `larch_each` |

The runs (from the repository root, with the interpreter of the environment named: the fitting environment, or Sherpa's own, xrf-sherpa, made as docs/notes/2026-11-30-sherpa-environment.md says):

- `grid_synthetic` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --methods p1p3,p1p2p3,p1,readereach:m=p1p3,p1p3+credible,xeray:win=2/wt=0,xeray:win=2/wt=1,xeray:series=1,xeray,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=0/bg=c2,pymca:tails=1/bg=s30,pymca:tails=0/bg=s30/width=free,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,pyxrf:bgw=0.5/wt=data/esc=1,pyxrf:bgw=0.5/wt=model,larch:scatter=full/each=0,larch:scatter=full/each=0/bg=1,larch:scatter=full/each=0/width=free,larch:scatter=full/each=1,larch`
- `grid_blanks` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --methods p1p3,p1p2p3,p1,readereach:m=p1p3,p1p3+credible,xeray:win=2/wt=0,xeray:win=2/wt=1,xeray:series=1,xeray,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=0/bg=c2,pymca:tails=1/bg=s30,pymca:tails=0/bg=s30/width=free,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,pyxrf:bgw=0.5/wt=data/esc=1,pyxrf:bgw=0.5/wt=model,larch:scatter=full/each=0,larch:scatter=full/each=0/bg=1,larch:scatter=full/each=0/width=free,larch`
- `grid_synthetic_2` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --grid-name grid_synthetic_2 --methods readereach:m=p1p3,readereach:m=p1p2p3,readereach:m=p1,p1p3,readereach:m=p1p3+credible,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1,larch:scatter=full/each=1,larch:scatter=full/each=1/bg=1,larch:scatter=full/each=1/width=free,larch:scatter=full/each=0`
- `grid_blanks_2` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --grid-name grid_blanks_2 --methods readereach:m=p1p3,readereach:m=p1p2p3,readereach:m=p1,p1p3,readereach:m=p1p3+credible,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1`
- `grid_synthetic_3` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --grid-name grid_synthetic_3 --methods template:win=2/series=1,template:win=2/series=0,template:win=2/series=1/exp=10,template:win=2/series=1/smooth=5,template:win=2/series=1/terr=1,bayes:win=2/series=1,bayes:win=2/series=1/width=detector,bayes:win=2/series=1/esc=0,bayes:win=2/series=0,bayes:win=2/series=1/prior=jeffreys`
- `grid_blanks_3` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --grid-name grid_blanks_3 --methods template:win=2/series=1,template:win=2/series=0,template:win=2/series=1/exp=10,template:win=2/series=1/smooth=5,template:win=2/series=1/terr=1,bayes:win=2/series=1,bayes:win=2/series=1/width=detector,bayes:win=2/series=1/esc=0,bayes:win=2/series=0,bayes:win=2/series=1/prior=jeffreys`
- `grid_synthetic_4` (synthetic spectra), seed 20261125, Sherpa's environment (xrf-sherpa): `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage grid --replicates 20 --series-replicates 10 --robust --grid-name grid_synthetic_4 --methods sherpa:stat=cash/bkg=poly,sherpa:stat=cash/bkg=template,sherpa:stat=cash/bkg=poly/series=0,sherpa:stat=wstat/bkg=template`
- `grid_blanks_4` (real blanks with a synthetic line), seed 20261125, Sherpa's environment (xrf-sherpa): `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage grid --blank-replicates 20 --robust --grid-name grid_blanks_4 --methods sherpa:stat=cash/bkg=poly,sherpa:stat=cash/bkg=template,sherpa:stat=cash/bkg=poly/series=0,sherpa:stat=wstat/bkg=template`
- `types_synthetic` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage types --types-name types_synthetic --trend-replicates 20 --trend-points 10 --detect-replicates 20 --exafs-replicates 20 --series-replicates 10 --methods p1p3,p1p2p3,p1,readereach:m=p1p3,p1p3+credible,xeray:win=2/wt=0,xeray:win=2/wt=1,xeray:series=1,xeray,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=0/bg=c2,pymca:tails=1/bg=s30,pymca:tails=0/bg=s30/width=free,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,pyxrf:bgw=0.5/wt=data/esc=1,pyxrf:bgw=0.5/wt=model,larch:scatter=full/each=0,larch:scatter=full/each=0/bg=1,larch:scatter=full/each=0/width=free,larch:scatter=full/each=1,larch`
- `types_blanks` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage types --types-name types_blanks --trend-replicates 20 --trend-points 10 --detect-replicates 20 --methods p1p3,p1p2p3,p1,readereach:m=p1p3,p1p3+credible,xeray:win=2/wt=0,xeray:win=2/wt=1,xeray:series=1,xeray,pymca:tails=0/bg=s30,pymca:tails=0/bg=s30/range=narrow,pymca:tails=0/bg=c2,pymca:tails=1/bg=s30,pymca:tails=0/bg=s30/width=free,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/range=narrow,pyxrf:bgw=0.5/wt=data/esc=1,pyxrf:bgw=0.5/wt=model,larch:scatter=full/each=0,larch:scatter=full/each=0/bg=1,larch:scatter=full/each=0/width=free,larch`
- `types_synthetic_2` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage types --types-name types_synthetic_2 --trend-replicates 20 --trend-points 10 --detect-replicates 20 --exafs-replicates 20 --series-replicates 10 --methods readereach:m=p1p3,readereach:m=p1p2p3,readereach:m=p1,p1p3,readereach:m=p1p3+credible,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1,larch:scatter=full/each=1,larch:scatter=full/each=1/bg=1,larch:scatter=full/each=1/width=free,larch:scatter=full/each=0`
- `types_blanks_2` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage types --types-name types_blanks_2 --trend-replicates 20 --trend-points 10 --detect-replicates 20 --methods readereach:m=p1p3,readereach:m=p1p2p3,readereach:m=p1,p1p3,readereach:m=p1p3+credible,pyxrf:bgw=0.5/wt=data,pyxrf:bgw=0.5/wt=data/esc=1`
- `types_synthetic_3` (synthetic spectra), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage types --types-name types_synthetic_3 --trend-replicates 20 --trend-points 10 --detect-replicates 20 --exafs-replicates 20 --series-replicates 10 --methods template:win=2/series=1,template:win=2/series=0,template:win=2/series=1/exp=10,template:win=2/series=1/smooth=5,template:win=2/series=1/terr=1,bayes:win=2/series=1,bayes:win=2/series=1/width=detector,bayes:win=2/series=1/esc=0,bayes:win=2/series=0,bayes:win=2/series=1/prior=jeffreys`
- `types_blanks_3` (real blanks with a synthetic line), seed 20261125, the fitting environment: `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage types --types-name types_blanks_3 --trend-replicates 20 --trend-points 10 --detect-replicates 20 --methods template:win=2/series=1,template:win=2/series=0,template:win=2/series=1/exp=10,template:win=2/series=1/smooth=5,template:win=2/series=1/terr=1,bayes:win=2/series=1,bayes:win=2/series=1/width=detector,bayes:win=2/series=1/esc=0,bayes:win=2/series=0,bayes:win=2/series=1/prior=jeffreys`
- `types_synthetic_4` (synthetic spectra), seed 20261125, Sherpa's environment (xrf-sherpa): `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench synthetic --stage types --types-name types_synthetic_4 --trend-replicates 20 --trend-points 10 --detect-replicates 20 --exafs-replicates 20 --series-replicates 10 --methods sherpa:stat=cash/bkg=poly,sherpa:stat=cash/bkg=template,sherpa:stat=cash/bkg=poly/series=0,sherpa:stat=wstat/bkg=template`
- `types_blanks_4` (real blanks with a synthetic line), seed 20261125, Sherpa's environment (xrf-sherpa): `python tests/tools/xrf_tune.py --out docs/studies/fitbench/equal_terms --bench blanks --stage types --types-name types_blanks_4 --trend-replicates 20 --trend-points 10 --detect-replicates 20 --methods sherpa:stat=cash/bkg=poly,sherpa:stat=cash/bkg=template,sherpa:stat=cash/bkg=poly/series=0,sherpa:stat=wstat/bkg=template`

The page: `python -m fitbench equal-terms`.
