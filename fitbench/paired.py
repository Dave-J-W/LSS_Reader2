"""The paired "helps or hinders" table of the equal-terms grid (fitbench.grid), and its page.

    pairs(scores_rows, robust_rows=(), variants=None) -> [pair]
    judge(experiment, pair) -> {'verdict', 'scores', 'recommended', 'indicative'}
    verdict(experiment, pair) -> 'helps' | 'hinders' | 'mixed' | 'no clear change' | 'not scored'
    page(data) -> the Markdown of docs/studies/fitbench/equal_terms.md
    side_by_side(experiment, kind, runs, judged) -> {'entries', 'scores', 'conditions'} | None
    python -m fitbench equal-terms [--synthetic DIR] [--blanks DIR] [--synthetic-2 DIR] [--blanks-2 DIR]
                                   [--synthetic-3 DIR] [--blanks-3 DIR] [--synthetic-4 DIR] [--blanks-4 DIR]
                                   [--run RUN_ID=DIR ...] [--out FILE]

**A pair** is one one-factor change (engine, choice, option: base id -> variant id) on one condition (or XFNTR
curve), the variant's scores beside the base's. Both rows must come from the same run and the same condition, so
both methods fitted the same spectra (the tools draw a condition's spectra from the seed and the condition alone).
A row's run is its ``run`` key (``load`` sets it to the run's id).

**Every grid run of a bench is read** (fitbench.runs.GRID_RUNS: the first grid, part 1; the second, part 2; phase
4's template fit and Bayesian fit, part 3; and Sherpa, in its own environment, part 4).
A run's pairs are made from its own part's changes only (``grid.variants(bench, part)``), so a pair never mixes
runs. Where a change (engine, choice, option, base) is paired on a condition in more than one run, the latest
part's pair replaces the earlier ones (``supersede``): part 2 re-runs the changes whose tool code changed
(``grid.RERUN``: today only PyXRF's Si escape). The changes from a base that fits each spectrum alone
(``grid.EACH_BASE``) are labelled so ("reader, from each spectrum fitted alone, line width: ...") and judged by
every type, as the others are.

**The experiment types' runs** (phase 5; GRID_RUNS' ``types_<bench>[_<part>]``, xrf_tune.py stage 'types') fit
each part's methods on the series each type needs, by its own tool, into one sub-folder per tool: the time series
(``trend/trend_scores.csv``), the detection limit (``detect/detect_scores.csv``) and, on the synthetic bench, EXAFS
(``exafs/exafs_scores.csv``). They are read and paired as the grid runs are (``types_runs``), each pair within one
types run and condition; their parts supersede as the grid's do. ``load`` gives their rows the ``n`` and
``failed`` the failure rate reads (``_type_counts``). On the synthetic bench they also fit the XFNTR curves again
(``xfntr/series_robust.csv``, ``PULLS``: the same draws as the grid's, with --robust): ``with_pulls`` joins those
pulls per point onto the curves of the grid run of the same part, whose committed files have none.

**Two types keep the grid runs' judging as a section of its own** (``GRID_SECTIONS``, ``KIND_SCORES``), beside
the types runs' section: the time series, each spectrum's estimate from the grid runs' scores.csv (bias,
precision, pull SD); the detection limit, the false signal from the real blanks grid runs' zero.csv. The page
says in each section what it is judged from.

**A verdict** compares each score of the experiment type (fitbench.experiments: ``scores``), and the failure rate
for every type, each in its own direction, as how far from ideal it is (lower for the better method):

- bias: |bias|, the bias being the mean of estimate/truth - 1;
- precision: the SD of estimate/truth - 1 (``sd``);
- pull SD: |pull SD - 1|. Plain or robust is decided once per pair: the robust pull SD (robust.csv) for both
  rows if either has failed / n >= 0.5, else the plain one for both. If the robust pull SD is then missing on
  one side, the one-sided rule below applies; on both sides, or where the run has no robust.csv at all (no row
  of the run carries ``robust_file``, set by ``merged``), the pull SD is "not scored". An XFNTR curve's pull SD
  and robust pull SD are those of its strong points after the free scale (the types run's
  xfntr/series_robust.csv, joined by ``with_pulls``, which sets ``robust_file`` where that run wrote it), their
  standard errors from its ``n_pull`` pulls. Where the types run of the part has no such file, the page says
  the pull SD per point is "not judged yet: the experiment types' run of this part has no pulls yet";
- coverage: |coverage_68 - 0.68| (robust.csv);
- worst point: the worst point;
- chi-squared of the shape: |chi2/dof - nu / (nu - 2)|. Each term of the shootout's chi-squared is a t^2 with
  nu = repeats - 1 degrees of freedom (the curve's ``reps``: its error is the SD of the repeats), whose mean is
  nu / (nu - 2) and variance 2 nu^2 (nu - 1) / ((nu - 2)^2 (nu - 4)). With nu <= 2 the mean is infinite and the
  score is not given; without ``reps`` the errors are taken as known (ideal 1, variance 2);
- false signal (the detection limit's grid runs' section, zero.csv): the detection threshold |mean| + 3 SD of the
  estimates on the bare blanks,
  with refusals and failures folded in as zero estimates (zero.csv's n, failed, false_per100 and false_sd):
  with k = n - failed fitted, mean m and SD s of the fitted, the mean over all n is M = m k / n and the SD
  S = sqrt(((k - 1) s^2 + k m^2 - n M^2) / (n - 1)); its standard error sqrt(SE(M)^2 + 9 SE(S)^2) with
  SE(M) = S / sqrt(n) and SE(S) = S / sqrt(2 (n - 1)). The blanks tool writes m and s only when at least 3 are
  fitted, so k < 3 is treated as k = 0 throughout (every estimate 0, a threshold of 0): the threshold then never
  rises as refusals rise;
- failure rate: failed / n, refusals counted as failures, for every type whose rows carry n and failed (single
  spectrum; XFNTR curves with n = repeats x points from series.csv; the time series, every point of every series;
  the detection limit, every spectrum with a line (10 to 300 photons; a refusal on a bare blank is the right
  answer, not a failure), and in the grid runs' section the weakest line; EXAFS, every point of every scan). A
  clear rise in failures is "hinders";
- the time series (trend_scores.csv): rate bias |rate_bias| (fitted rate / true rate - 1, the mean over series),
  its SE ``rate_bias_se``; rate precision ``rate_sd`` (the SD of that over series), SE from the series fitted
  (n_series - failed_series); rate pull SD |rate_pull_sd - 1|, SE from its ``n_pull`` series (the weighted ones:
  a series whose points do not all state an error is fitted with equal weights, giving a rate but no pull);
- the detection limit (detect_scores.csv): false alarms |false_alarm_05 - 0.05| (the stated 5 %), SE
  ``false_alarm_05_se``; detection power 1 - ``power_empirical_100`` (100 photons, at the threshold that gives at
  most 5 % false alarms on the condition's bare spectra), SE its ``_se``, conditional on that threshold (its
  own noise is not in it); calibration, the KS distance ``ks_distance`` of the stated p-values from uniform, SE
  ``ks_distance_se``, the tool's bootstrap over the replicates (whole series of 10 bare spectra resampled, since
  a series' spectra share their fit); a row without it has no SE, and the 10 % rule stands alone. The
  false alarms and the KS distance read each estimate as unbounded with Gaussian errors, so a posterior bounded
  at >= 0 (the Bayesian fit) loses them by construction; the power at the empirical threshold is fair to it.
  A method that refuses at least 95 % of the bare spectra has no threshold (the file's -inf; ``REFUSES_BLANKS``:
  any number it gives counts as a detection);
- EXAFS (exafs_scores.csv): edge-step bias |step_bias|, SE ``step_bias_se``; the chi(k) RMS ``chi_rms`` (of k^2
  chi against the truth over k 3-10, the mean over scans; the noise-free run's in the note), SE ``chi_rms_se``;
  the chi noise ``chi_noise`` (k^2 chi's SD over scans, RMS over k), SE as an SD's over the scans normalised
  (scans - failed_scans). A row whose ``status`` is not 'ok' is not run here (below).

**A change counts only if it is clear.** For a bias (bias, rate bias, edge-step bias, ``BIAS_SCORES``): the
change in |bias| is more than 2 x sqrt(se1^2 + se2^2), from the file's SEs. For the others (the false alarms,
the detection power, the KS distance and the chi(k) RMS with the file's SEs; the rest with SEs from counts, below): the change is
more than 10 % of the larger of the two values, and more than the score's own spread between the two halves of
the series, taken as 2 x sqrt(se1^2 + se2^2) with each standard error from the row's counts (the score files give
no halves; for two halves of n fits the expected difference of a score is twice its standard error):

- an SD (precision, pull SD, rate precision, rate pull SD, chi noise): SD / sqrt(2 (n_fit - 1)); a robust pull SD
  (1.4826 x MAD) SD / sqrt(2 x 0.37 (n_fit - 1)), 0.37 being the median absolute deviation's efficiency;
- a fraction p of n (coverage, failure rate): sqrt(max(p (1 - p), 1/n) / n);
- the detection threshold: as above;
- chi2/dof: sqrt(2 nu^2 (nu - 1) / ((nu - 2)^2 (nu - 4)) / dof) for nu > 4, dof = the curve's strong points
  (truth >= 100 photons, series.csv) with a finite ratio and se, less 1 for the one free scale; ``load`` rescales
  the file's chi2_dof to that dof (the tool divided by all the strong points less 1), and leaves it missing
  where at most one strong point is finite. With nu <= 4, or without series.csv, no standard error and a
  relative rule of 50 % instead of 10 %;
- the worst point: no standard error in the file, so the 10 % rule alone; an XFNTR verdict resting on the worst
  point alone is marked indicative.

**A score one side gives and the other cannot:** if the base gives it and the variant cannot, the variant is
worse in it; the other way round, better. Both missing: "not scored". Two exceptions: the pull SD in robust mode
on a run without robust.csv (above), and **a score not scored here**: the side that lacks it names it in its
row's ``not_scored`` column ("column, column: reason; ..."; ``not_scored_here``, the file's column of each score
in ``SCORE_COLUMNS``), because its input is missing on that row's points, not because the method failed. That is
a missing input, as "not run here" is for a whole pair, so the score is "not scored" for the pair, with the
reason in its note, and the other scores are judged as usual. Today that is EXAFS (exafs_scores.csv): the step
of a scan whose pre-edge had no numbers (its level taken as 0, so the step would be the post-edge line against a
truth fitted on both sides), and χ where the row's points do not cover all of k 3-10 (the narrow ranges, which
give no numbers below the tables' first beam). Why this way: the tool knows, row by row, which input is
missing, and says so in the file it writes; paired reads that rather than guessing from other columns, and a
missing number without such a reason keeps the one-sided rule.

A score that improves clearly while none worsens clearly "helps"; one that worsens clearly while none improves
"hinders"; both: "mixed"; none clear: "no clear change". A pair none of whose scores can be given is "not scored".

**Which data scores which type** (``DATA``, then ``GRID_SECTIONS``): the grid runs' scores.csv the single spectrum
on both benches, the synthetic grid runs' series_scores.csv (with series.csv, and the types runs'
xfntr/series_robust.csv) the XFNTR curves; the types runs' trend_scores.csv the time series and detect_scores.csv
the detection limit on both benches, and exafs_scores.csv EXAFS on the synthetic bench; and, in sections of their
own, the grid runs' scores.csv the time series (each spectrum's estimate) on both benches and the real blanks'
zero.csv with the weakest line of each blank, target and background the detection limit (the false signal).
A pair whose variant makes a choice outside the type's ``appropriate`` is marked "not recommended for this
type", and still shown (decided by the variant's choices alone: a change from an inappropriate base to an
appropriate choice is not marked).

**Settings that are not choices** (fitbench.grid.SETTING_VARIANTS: the template fit's longer blank, smoothed blank
and the blank's noise in the error, the Bayesian fit's Jeffreys prior) are paired and judged as the one-factor
changes are, labelled in plain words ("template fit, a setting that is not a choice: a ten times longer blank").

**Not run here** (``not_run_here``): a pair whose variant's input (or its base's) cannot be made on its condition,
so the method gave no number on any spectrum there, is listed apart with the reason, never judged: its refusals
are not the method's failures (which would read "hinders"), nor its estimates of 0 on a bare blank a lower false
signal (which would read "helps"). Today that is the template fit's ten times longer blank on the real blanks
where the other blank holds too few counts (12 of the 48 blank x line x background cells, all at background
3000). How it is told from a method that ran and failed: the grid knows it beforehand
(``grid.input_missing``), asking the blank's own source (``xrf_template_source.template_reason``, the function
the fit itself asks) for the condition as the run made it, its thinning from the run's conditions.csv; the
tool's output records nothing more. The pair is not run here only where that function refuses and the row
indeed holds no number (failed = n).

**All engines side by side** (``side_by_side``): for each type and bench, each engine's base
(fitbench.grid.ENGINE_BASE) and its best variant for the type: among the variants changed from that very base
and recommended for the type, the one with the most "helps" less "hinders" verdicts against it (then more
"helps", then the grid's order); none is shown where no variant helps more often than it hinders. Each score
is the median, across the conditions where every row gives it, of how far the score is from ideal (as the
verdicts measure it), with the number of those conditions on which the row is the nearest to ideal (its wins;
rows level on a condition all win it). A row "not scored here" on a score on every condition (``not_scored_here``:
a missing input, as plain PyXRF's edge step with no numbers below the edge) is left out of that score's column,
not allowed to empty it, and named under the table; a missing number not so marked drops the condition as before.
A method's rows come from the latest grid run that has it; every run fits
the same spectra (the same seed and per-bench arguments). Further rows of their own (``grid.SIDE_EXTRA``): Sherpa's
second base (Cash's statistic on the measured blank) and the W statistic changed from it, since W is what Sherpa is
on the bench for and it is one factor only from that base. A condition where a row is not run here is left out of
the medians, and counted under the table."""
import argparse
import csv
import math
from collections import Counter
from pathlib import Path

from fitbench import ROOT, adapters, grid, levels as L
from fitbench.choices import CHOICES
from fitbench.engines import ENGINES
from fitbench.experiments import EXPERIMENTS

PAGE = 'docs/studies/fitbench/equal_terms.md'

HELPS, HINDERS, MIXED, NO_CHANGE, NOT_SCORED = 'helps', 'hinders', 'mixed', 'no clear change', 'not scored'
VERDICTS = (HELPS, HINDERS, MIXED, NO_CHANGE, NOT_SCORED)
NOT_RECOMMENDED = 'not recommended for this type'
INDICATIVE = 'indicative'
NO_RESULTS = 'no results in the run'
NOT_RUN_YET = 'its run is not made yet'
NOT_RUN_HERE = 'not run here'
EACH_WORDS = 'from each spectrum fitted alone'
PART_WORDS = {1: 'first grid run', 2: 'second grid run', 3: 'third grid run (the template fit and the Bayesian fit)',
              4: "fourth grid run (Sherpa, in its own environment)"}
SETTING_WORDS = 'a setting that is not a choice'
# a base that is neither the engine's first nor its each-spectrum base, in words
BASE_WORDS = {'sherpa:stat=cash/bkg=template': "from Cash's statistic on the measured blank"}

CLEAR_SIGMAS = 2.0           # a clear change: more than 2 x the combined standard error
CLEAR_RELATIVE = 0.10        # ... and (except bias) more than 10 % of the larger value
CLEAR_RELATIVE_NO_DOF = 0.50  # chi2/dof without its number of points: 50 % alone
COVERAGE_TARGET = 0.68
MAD_EFFICIENCY = 0.37        # the variance of 1.4826 x MAD is that of the SD / 0.37 for normal data
ROBUST_WHEN_FAILED = 0.5     # the robust pull SD for both rows where either has at least half its fits failed
THRESHOLD_SDS = 3.0          # the detection threshold: |mean| + 3 SD on the bare blanks
MIN_FITTED = 3               # the blanks tool writes the fitted mean and SD only from 3 fitted on
STRONG_PHOTONS = 100         # a curve's strong points, as the shootout's series_score takes them

ROBUST_FIELDS = ('median_rel', 'median_pull', 'robust_pull_sd', 'coverage_68')
SERIES_ROBUST_FIELDS = ('n_pull', 'pull_sd', 'robust_pull_sd')     # series_robust.csv, joined to its curve's row
FILES = ('scores.csv', 'robust.csv', 'series_scores.csv', 'series.csv', 'zero.csv', 'conditions.csv')
# phase 5: the experiment types' score files, each in its tool's sub-folder of a types run (grid.TYPES_TOOLS);
# kind -> file. The XFNTR curves rerun there (sub-folder xfntr) give only the grid curves' pulls per point.
TYPE_FILES = {t: f for t, (_, _, f, _) in grid.TYPES_TOOLS.items() if t != 'xfntr'}
TYPE_KINDS = tuple(TYPE_FILES)
PULLS = '%s/%s' % (grid.TYPES_TOOLS['xfntr'][1], grid.TYPES_TOOLS['xfntr'][2])   # a types run's xfntr/series_robust.csv
POWER_PHOTONS = 100          # detection power is scored at this line (photons), at the empirical 5 % threshold
STATED_ALARM = 0.05          # the stated false-alarm rate the false alarms are judged against
BIAS_SCORES = ('bias', 'rate_bias', 'edge_step_bias')    # judged by the 2-sigma rule alone
# a types file's column of each score that a row may leave blank for a missing input, naming it in ``not_scored``
SCORE_COLUMNS = {'edge_step_bias': 'step_bias', 'chi_rms': 'chi_rms', 'chi_noise': 'chi_noise'}
NO_PULLS = "not judged yet: the experiment types' run of this part has no pulls yet"
REFUSES_BLANKS = 'no threshold: it refuses ≥ 95 % of blanks, so any number it gives counts as a detection'

# experiment type -> bench -> the rows that score it
DATA = {
    'time_series': {'synthetic': 'trend', 'blanks': 'trend'},
    'single_spectrum': {'synthetic': 'scores', 'blanks': 'scores'},
    'xfntr': {'synthetic': 'series'},
    'detection_limit': {'synthetic': 'detect', 'blanks': 'detect'},
    'exafs': {'synthetic': 'exafs'},
}
# the grid runs' judging of two types, kept as sections of their own beside the types runs' (type -> bench -> kind),
# with the scores they judge (the failure rate added, as for every type)
GRID_SECTIONS = {'time_series': {'synthetic': 'scores', 'blanks': 'scores'}, 'detection_limit': {'blanks': 'detection'}}
KIND_SCORES = {('time_series', 'scores'): ('bias', 'precision', 'pull_sd'), ('detection_limit', 'detection'): (
    'false_signal',)}
# the sections' titles, and what each is judged from, in words
SECTION_TITLES = {
    ('time_series', 'trend'): "The rate over the series (the experiment types' runs)",
    ('time_series', 'scores'): "Each spectrum's estimate (the grid runs)",
    ('detection_limit', 'detect'): "False alarms, detection power and calibrated p-values (the experiment types' "
                                   "runs)",
    ('detection_limit', 'detection'): 'The false signal (the grid runs)'}
SECTION_FROM = {
    ('time_series', 'trend'): "Judged from the experiment types' runs (trend/trend_scores.csv): one rate per series "
                              "of a line that decays, the series' own spectra.",
    ('time_series', 'scores'): "Judged from the grid runs (scores.csv, with robust.csv): each spectrum's estimate on "
                               "its own, its bias, precision and pull SD over the series of each condition, with "
                               "the series step allowed. This is not the trend: the section above judges that.",
    ('detection_limit', 'detect'): "Judged from the experiment types' runs (detect/detect_scores.csv): every "
                                   "condition bare and with 10, 30, 100 and 300 photons of the line, on both benches.",
    ('detection_limit', 'detection'): "Judged from the grid runs on the real blanks (zero.csv, the bare blanks; the "
                                      "failures from scores.csv's weakest line): the false signal, the detection "
                                      "threshold |M| + 3 S of the estimates on the bare blanks (below)."}
DATA_WORDS = {'scores': 'the condition scores (with the robust scores)',
              'series': 'the curve scores (with the curves\' points and their pulls)',
              'detection': 'the bare-blank scores with the weakest line of each blank',
              'trend': 'the rate of a line that decays over a series (xrf_trend.py)',
              'detect': 'the detection-limit scores (xrf_detect.py)',
              'exafs': 'the EXAFS scan scores (xrf_exafs.py)'}
UNIT_WORDS = {'scores': 'conditions', 'series': 'curves', 'detection': 'bare-blank conditions',
              'trend': 'series conditions', 'detect': 'conditions', 'exafs': 'scan conditions'}
BENCH_LABEL = {'synthetic': 'synthetic spectra', 'blanks': 'real blanks with a synthetic line'}
AXIS_WORDS = {'signal': 'signal', 'scatter_proximity': 'closeness to the excitation scatter',
              'family_lines': 'family lines', 'neighbours': 'neighbours', 'detector': 'detector',
              'calibration': 'calibration'}
SCORE_WORDS = {'bias': 'bias', 'precision': 'precision (SD)', 'pull_sd': 'pull SD', 'coverage': 'coverage (68 %)',
               'worst_point': 'worst point', 'shape_chi2': 'chi-squared of the shape',
               'false_signal': 'false signal (detection threshold |mean| + 3 SD)',
               'detection_power': 'detection power at %d photons (empirical 5 %% threshold)' % POWER_PHOTONS,
               'failure_rate': 'failure rate',
               'rate_bias': 'rate bias', 'rate_precision': 'rate precision (SD)', 'rate_pull_sd': 'rate pull SD',
               'false_alarm': 'false alarms at the stated 5 %',
               'calibration': 'calibration of the p-values (KS distance)', 'edge_step_bias': 'edge-step bias',
               'chi_rms': 'χ(k) RMS', 'chi_noise': 'χ noise'}
SCORE_UNITS = {'bias': 'fraction of the truth', 'precision': 'fraction of the truth', 'pull_sd': 'no unit',
               'coverage': 'fraction of spectra', 'worst_point': 'fraction of the truth',
               'shape_chi2': 'per degree of freedom', 'false_signal': 'photons per 100 background counts in the box',
               'detection_power': 'fraction of spectra', 'failure_rate': 'fraction of spectra',
               'rate_bias': 'fraction of the true rate', 'rate_precision': 'fraction of the true rate',
               'rate_pull_sd': 'no unit', 'false_alarm': 'fraction of bare spectra', 'calibration': 'no unit',
               'edge_step_bias': 'fraction of the true step', 'chi_rms': 'k² χ, Å⁻²', 'chi_noise': 'k² χ, Å⁻²'}
# what each score judges, in the type sections' "judged here" line
JUDGED_WORDS = {'bias': 'the relative bias (the mean of estimate/truth − 1)',
                'precision': 'the SD of estimate/truth − 1', 'pull_sd': 'the pull SD',
                'coverage': 'the 68 % coverage', 'worst_point': 'the worst point of the curve',
                'shape_chi2': 'the chi-squared of its shape', 'false_signal': 'the false signal on the bare blanks',
                'failure_rate': 'the failure rate',
                'rate_bias': 'the rate\'s relative bias (fitted rate / true rate − 1)',
                'rate_precision': 'the rate\'s SD over series', 'rate_pull_sd': 'the rate\'s pull SD',
                'false_alarm': 'the false alarms on the bare spectra at the stated 5 %',
                'detection_power': 'the detection power at %d photons at the threshold that gives 5 %% false '
                                   'alarms on the bare spectra' % POWER_PHOTONS,
                'calibration': 'the Kolmogorov–Smirnov distance of the stated p-values from uniform',
                'edge_step_bias': 'the edge step\'s relative bias', 'chi_rms': 'the RMS of k² χ(k) against the truth',
                'chi_noise': 'the noise in k² χ(k)'}
# what a type's win condition asks for that is not judged yet
NOT_JUDGED = {}
# a type's own note under its "judged here" line
TYPE_NOTES = {
    'time_series': 'Each method fits each spectrum of a series in which the line decays as N0 exp(−t/τ); the rate '
                   'is r of estimate = A exp(−r t), fitted by nonlinear least squares weighted by 1 / the stated '
                   'error², its error from that fit (not the slope of ln(estimate), whose weights use the noisy '
                   'estimate and bias the rate low). The weights do not depend on the estimate where the stated '
                   'error does not; where the error is drawn from the data they do: with the error √(observed '
                   'counts) the rate comes out +4.4 % high at N0 = 30 (measured on 2000 series). A series whose '
                   'points do not all state an error (PyXRF\'s and Larch\'s plain ids state none) is fitted by the '
                   'same fit with equal weights: it gives a rate bias and a rate precision, its error from the '
                   'residuals, but no rate pull SD (trend_scores.csv\'s unweighted_series counts such series). The '
                   'failure rate is the points with no number out of all the series\' points; an estimate ≤ 0 is '
                   'kept.',
    'xfntr': 'The pull SD is of every strong point (at least 100 photons) of every repeat, after the curve\'s one '
             'free scale: the same curves fitted again by the experiment types\' run of the same grid part, with '
             'the same draws (xfntr/series_robust.csv), since the grid\'s committed curves have no pulls. Where that '
             'run has no such file, the pull SD is not judged, and the line under each bench\'s table says so.',
    'detection_limit': 'A refusal or a failure is a non-detection (p = 1), never dropped. The failure rate is out '
                       'of the spectra with a line (10 to 300 photons): a refusal on a bare spectrum is the right '
                       'answer, not a failure. The false alarms and the Kolmogorov–Smirnov distance read each '
                       'estimate as unbounded with Gaussian errors (z = estimate / error, p = 1 − Φ(z)), so a '
                       'method whose estimate is bounded at 0 (the Bayesian fit\'s posterior) has few false alarms '
                       'and far-from-uniform p-values by construction; the detection power at the empirical '
                       'threshold is fair to it. Where a method refuses at least 95 %% of the bare spectra, it has '
                       '%s. The standard error of the power is conditional on the empirical '
                       'threshold (the threshold\'s own noise is not in it).' % REFUSES_BLANKS,
    'exafs': 'The truth is plainly synthetic. The target\'s fluorescence below its edge is 0, so the pre-edge level '
             'of N(E) is 0 (only the edge\'s arctangent tail is left). Where a method gives fewer than 3 numbers '
             'below the edge (the narrow ranges, which give none below the tables\' first beam), its pre-edge level '
             'is taken as 0 so that χ can be made, and its step is not scored (exafs_scores.csv\'s pre_edge says '
             'which); χ is scored only where the row\'s points cover all of k 3–10 (chi_range says why not). '
             'Either is "not scored here" in a pair, never worse for the side that lacks it. '
             'PyMca, PyXRF and Larch fit each point of the scan alone, with its own beam energy; the other engines '
             'fit the scan as one series (exafs_scores.csv\'s per_point). PyMca\'s, PyXRF\'s and Larch\'s models hold '
             'the excitation scatter at the beam energy, which moves along the scan, and one condition cannot hold '
             '80 beam energies; the others read only the line, which does not move. So their changes in the series '
             'step change nothing here. Each of the three is calibrated at each point\'s beam energy: k(E) on the '
             'noise-free twin at every point\'s own beam, so a scale that moves with the beam distorts neither '
             'the step nor χ; the others have one k. Larch\'s estimates still jump from point '
             'to point above the edge, where the Compton peak crosses Cu Kβ, which no calibration undoes. The '
             'template fit and Sherpa on the measured blank are not run here: no blank is made for each point of a '
             'scan. The failure rate is the points with no number out of all the scans\' points.',
}
ENGINE_WORDS = {'reader': 'reader', 'xeray': 'XeRay', 'pymca': 'PyMca', 'pyxrf': 'PyXRF', 'larch': 'Larch',
                'template': 'template fit', 'sherpa': 'Sherpa', 'bayes': 'Bayesian fit'}
# how far from ideal each score is, as the side-by-side table gives it
DISTANCE_WORDS = {'bias': '|bias|', 'precision': 'SD', 'pull_sd': '|pull SD − 1|', 'coverage': '|coverage − 0.68|',
                  'worst_point': '|worst point|', 'shape_chi2': '|χ²/dof − ν/(ν − 2)|',
                  'false_signal': 'detection threshold', 'detection_power': '1 − detection power',
                  'failure_rate': 'failure rate', 'rate_bias': '|rate bias|', 'rate_precision': 'rate SD',
                  'rate_pull_sd': '|rate pull SD − 1|', 'false_alarm': '|false alarms − 0.05|',
                  'calibration': 'KS distance', 'edge_step_bias': '|edge-step bias|', 'chi_rms': 'χ(k) RMS',
                  'chi_noise': 'χ noise'}

_EXPERIMENT = {x.id: x for x in EXPERIMENTS}
_OPTION = {(c.id, o.id): o.label for c in CHOICES for o in c.options}
_CHOICE = {c.id: c.label for c in CHOICES}


# ---- reading --------------------------------------------------------------------------------------------------

def _read(path):
    path = Path(path)
    if not path.exists():
        return None
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def _curve_counts(series_points):
    """{(series, method): (points, strong points, strong points with a finite ratio and se)} from series.csv."""
    out = {}
    for p in series_points or ():
        k = (p.get('series', ''), p.get('method', ''))
        pts, strong, finite = out.get(k, (0, 0, 0))
        t = _f(p, 'truth')
        s = t is not None and t >= STRONG_PHOTONS
        fin = s and _f(p, 'ratio') is not None and _f(p, 'se') is not None
        out[k] = (pts + 1, strong + s, finite + fin)
    return out


def load(folder, run_id):
    """A run folder's files as row lists (None where a file is absent), each row with its ``run``. The curves'
    rows (series_scores.csv) get their series as ``condition`` and, where series.csv gives the curve's points,
    ``n`` (repeats x points, the spectra behind ``failed``), ``points``, ``strong`` and ``strong_finite`` (the
    strong points, and those with a finite ratio and se), ``dof`` (strong_finite - 1), and ``chi2_dof`` rescaled
    to that dof: the tool summed the finite strong points' terms but divided by all the strong points less 1, so
    its value (kept as ``chi2_dof_file``) is multiplied by (strong - 1) / (strong_finite - 1); with at most one
    finite strong point chi2_dof and dof are left empty (missing)."""
    out = {}
    for name in FILES:
        rows = _read(Path(folder) / name)
        if rows is not None:
            for r in rows:
                r['run'] = run_id
                if name == 'series_scores.csv':
                    r.setdefault('condition', r.get('series', ''))
        out[name] = rows
    counts = _curve_counts(out.get('series.csv'))
    for r in out.get('series_scores.csv') or ():
        c = counts.get((r.get('series', ''), r.get('method', '')))
        if not c:
            continue
        pts, strong, finite = c
        reps = _f(r, 'reps')
        if reps:
            r.setdefault('n', str(int(reps) * pts))
        r.setdefault('points', str(pts))
        r['strong'], r['strong_finite'] = str(strong), str(finite)
        chi = _f(r, 'chi2_dof')
        r['chi2_dof_file'] = r.get('chi2_dof', '')
        if finite <= 1:
            r['chi2_dof'] = r['dof'] = ''
        else:
            r['dof'] = str(finite - 1)
            if chi is not None:
                r['chi2_dof'] = repr(chi * max(strong - 1, 1) / (finite - 1))
    conds = list(out.get('conditions.csv') or [])
    for kind, name in TYPE_FILES.items():
        sub = Path(folder) / grid.TYPES_TOOLS[kind][1]
        rows = _read(Path(folder) / name)
        if rows is None:
            rows = _read(sub / name)
            if out.get('conditions.csv') is None:
                conds += _read(sub / 'conditions.csv') or []
        for r in rows or ():
            r['run'] = run_id
            _type_counts(kind, r)
        out[name] = rows
    out[PULLS] = _read(Path(folder) / PULLS)
    if conds and out.get('conditions.csv') is None:
        out['conditions.csv'] = conds
    return out


def with_pulls(data):
    """``data`` (run id -> loaded data) with each grid run's XFNTR curves given their pulls per point from the
    experiment types' run of the same bench and part (its xfntr/series_robust.csv, ``PULLS``: the same curves and
    draws fitted again with --robust), and ``pulls_from`` set to that run's id on the grid run's data; a grid run
    whose types run has no such file is left as it is (its curves give no pull SD). The rows are copied."""
    out = dict(data)
    for run_id, d in data.items():
        if not d or not d.get('series_scores.csv'):
            continue
        try:
            bench, part = _place(run_id)
        except StopIteration:
            continue
        if run_id != grid.folder(bench, part):
            continue
        t = data.get(grid.types_folder(bench, part)) or {}
        if t.get(PULLS) is None:
            continue
        d = dict(d)
        d['series_scores.csv'] = [dict(r) for r in d['series_scores.csv']]
        _join_series_robust(d['series_scores.csv'], t[PULLS])
        d['pulls_from'] = grid.types_folder(bench, part)
        out[run_id] = d
    return out


def _join_series_robust(series_rows, robust_rows):
    """series_robust.csv's pulls (``SERIES_ROBUST_FIELDS``) onto their curve's row (same series and method), and
    ``robust_file`` '1' on every curve row where the pulls' run wrote series_robust.csv."""
    if robust_rows is None:
        return
    by = {(r.get('series', ''), r.get('method', '')): r for r in robust_rows}
    for r in series_rows or ():
        r['robust_file'] = '1'
        extra = by.get((r.get('series', ''), r.get('method', '')))
        if extra:
            for k in SERIES_ROBUST_FIELDS:
                r.setdefault(k, extra.get(k, ''))


def _sum(row, keys):
    vals = [_f(row, k) for k in keys]
    return None if any(v is None for v in vals) else sum(vals)


def _type_counts(kind, r):
    """The ``n`` and ``failed`` the failure rate reads, from a types file's own counts: the trend, every point of
    every series (n_series x points, failed_points); the detection limit, every spectrum with a line (the levels
    10 to 300 photons: a refusal on a bare blank is the right answer, not a failure; the file's bare n and failed
    are kept as ``n_bare`` and ``failed_bare``); EXAFS, every point of every scan (scans x points, failed_points).
    Left out where the file does not give them (an EXAFS row not run here)."""
    if kind == 'trend':
        n, p, f = _f(r, 'n_series'), _f(r, 'points'), _f(r, 'failed_points')
        if None not in (n, p, f):
            r['n'], r['failed'] = repr(n * p), repr(f)
    elif kind == 'detect':
        from_levels = ['%d' % k for k in _detect_levels(r)]
        n = _sum(r, ['n_' + k for k in from_levels]) if from_levels else None
        f = _sum(r, ['failed_' + k for k in from_levels]) if from_levels else None
        r['n_bare'], r['failed_bare'] = r.get('n', ''), r.get('failed', '')
        r['n'], r['failed'] = ('', '') if n is None or f is None else (repr(n), repr(f))
    elif kind == 'exafs':
        n, p, f = _f(r, 'scans'), _f(r, 'points'), _f(r, 'failed_points')
        if None not in (n, p, f):
            r['n'], r['failed'] = repr(n * p), repr(f)


def _detect_levels(r):
    """The line levels (photons) a detect_scores.csv row has columns for (``n_<photons>``)."""
    out = []
    for k in r:
        if k.startswith('n_') and k[2:].isdigit():
            out.append(int(k[2:]))
    return sorted(out)


def _f(row, key):
    try:
        v = float(row[key])
    except (KeyError, TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _key(row):
    return (row.get('run', ''), row['condition'], row['method'])


def merged(scores_rows, robust_rows=()):
    """The score rows, each with its robust.csv fields (same run, condition and method) added, and
    ``robust_file`` '1' where robust.csv has rows of the row's run (the run was scored robustly)."""
    robust = {_key(r): r for r in robust_rows or ()}
    runs = {r.get('run', '') for r in robust_rows or ()}
    out = []
    for r in scores_rows:
        m = dict(r)
        if m.get('run', '') in runs:
            m['robust_file'] = '1'
        extra = robust.get(_key(r))
        if extra:
            for k in ROBUST_FIELDS:
                m.setdefault(k, extra.get(k, ''))
        out.append(m)
    return out


def _ratio(row):
    r = _f(row, 'ratio')
    if r is None:
        r = _f({'x': row['condition'].rsplit('|', 1)[-1]}, 'x')
    return r


def detection_rows(scores_rows, zero_rows):
    """One row per bare-blank condition and method (zero.csv), with the weakest line's n and failed beside it as
    ``weak_n``, ``weak_failed`` and ``weak_condition``: the weakest line is the smallest nonzero ratio of the same
    blank, target and background (the condition without its last field), from the same run."""
    weakest = {}
    for r in scores_rows or ():
        ratio = _ratio(r)
        if ratio is None or ratio <= 0:
            continue
        k = (r.get('run', ''), r['condition'].rsplit('|', 1)[0], r['method'])
        if k not in weakest or ratio < weakest[k][0]:
            weakest[k] = (ratio, r)
    out = []
    for z in zero_rows or ():
        row = dict(z)
        w = weakest.get((z.get('run', ''), z['condition'].rsplit('|', 1)[0], z['method']))
        if w:
            row.update(weak_n=w[1].get('n', ''), weak_failed=w[1].get('failed', ''),
                       weak_condition=w[1]['condition'])
        out.append(row)
    return out


# ---- pairs ----------------------------------------------------------------------------------------------------

def _all_variants(bench=None):
    """Every part's variants (of one bench, or of both), each once."""
    out = []
    for b in (grid.BENCHES if bench is None else (bench,)):
        for part in grid.PARTS:
            for v in grid.variants(b, part):
                if v not in out:
                    out.append(v)
    return out


def _variant_key(v):
    return (v['engine'], v['choice'], v['option'], v['base']) if isinstance(v, dict) else (
        v.engine, v.choice, v.option, v.base)


def supersede(pair_list, order):
    """The pairs with, for each change (engine, choice, option, base) and condition paired in more than one run,
    only the pair of the run latest in ``order`` (run ids, earliest first). Each pair stays within its own run."""
    rank = {r: i for i, r in enumerate(order)}
    best = {}
    for p in pair_list:
        k = _variant_key(p) + (p['condition'],)
        if k not in best or rank.get(p['run'], -1) > rank.get(best[k]['run'], -1):
            best[k] = p
    keep = {id(p) for p in best.values()}
    return [p for p in pair_list if id(p) in keep]


def _bench_of(run):
    return 'blanks' if 'blanks' in run.args else 'synthetic'


def is_heldout(run):
    """True for a held-out run of the recommender (phase 6, ``grid.heldout_folder``, ``grid.heldout_types_folder``):
    it is not a grid part, and neither this page nor the rule table reads it (fitbench.recommend_report does)."""
    return run.id in tuple(f(b) for b in grid.BENCHES for f in (grid.heldout_folder, grid.heldout_types_folder))


def _is_types(run):
    """True for an experiment types' run (xrf_tune.py stage 'types', phase 5)."""
    a = list(run.args)
    return '--stage' in a and a[a.index('--stage') + 1:][:1] == ['types']


def _part_of(run):
    bench = _bench_of(run)
    name = grid.types_folder if _is_types(run) else grid.folder
    return next(p for p in grid.PARTS if name(bench, p) == run.id)


def _place(run_id):
    """(bench, part) of a run id: a grid run's (grid.folder) or a types run's (grid.types_folder)."""
    return next((b, p) for b in grid.BENCHES for p in grid.PARTS
                if run_id in (grid.folder(b, p), grid.types_folder(b, p)))


def grid_runs(bench):
    """The bench's grid runs as ``[(run, part)]``, in GRID_RUNS order (the first grid first)."""
    from fitbench.runs import GRID_RUNS
    return [(r, _part_of(r)) for r in GRID_RUNS if _bench_of(r) == bench and not _is_types(r) and not is_heldout(r)]


def types_runs(bench):
    """The bench's experiment types' runs as ``[(run, part)]``, in GRID_RUNS order (part 1 first)."""
    from fitbench.runs import GRID_RUNS
    return [(r, _part_of(r)) for r in GRID_RUNS if _bench_of(r) == bench and _is_types(r) and not is_heldout(r)]


def runs_for(kind, bench):
    """The runs whose rows of ``kind`` score a type on the bench: the types runs for the types' kinds, the grid
    runs for the others."""
    return types_runs(bench) if kind in TYPE_KINDS else grid_runs(bench)


def _by_run(data):
    """``data`` keyed by run id; a bench name stands for its first grid run (whose id is grid_<bench>)."""
    out = {}
    for k, d in (data or {}).items():
        out[grid.folder(k) if k in grid.BENCHES else k] = d
    return out


def pairs(scores_rows, robust_rows=(), variants=None):
    """For each one-factor variant and each condition: the variant's row beside its base's, both from the same
    run and condition (the same draws). ``variants``: ``grid.Variant`` entries (default: both benches')."""
    rows = merged(scores_rows, robust_rows)
    index = {_key(r): r for r in rows}
    places = []
    for r in rows:
        place = (r.get('run', ''), r['condition'])
        if place not in places:
            places.append(place)
    out = []
    for v in (_all_variants() if variants is None else variants):
        for run, cond in places:
            a, b = index.get((run, cond, v.base)), index.get((run, cond, v.method))
            if a is not None and b is not None:
                out.append(dict(engine=v.engine, choice=v.choice, option=v.option, base=v.base, method=v.method,
                                run=run, condition=cond, a=a, b=b))
    return out


# ---- scores and verdicts --------------------------------------------------------------------------------------

def _counts(row, prefix=''):
    n, failed = _f(row, prefix + 'n'), _f(row, prefix + 'failed')
    if n is None or failed is None or n <= 0:
        return None, None
    return n, failed


def _sd_se(sd, n_fit, efficiency=1.0):
    return sd / math.sqrt(2 * efficiency * (n_fit - 1)) if n_fit and n_fit > 1 else None


def _fraction_se(p, n):
    return math.sqrt(max(p * (1 - p), 1 / n) / n)


def _mostly_failed(row):
    n, failed = _counts(row)
    return n is not None and failed / n >= ROBUST_WHEN_FAILED


def threshold(row):
    """The detection threshold on the bare blanks with refusals and failures as zero estimates:
    ``(threshold, standard error, mean over all n, SD over all n, n, failed)`` or None (see the module's
    docstring for the formulas)."""
    n, failed = _counts(row)
    if n is None:
        return None
    k = n - failed
    if k < MIN_FITTED:              # the file gives no mean below 3 fitted: all taken as 0, the same for 0, 1, 2
        mean_all = sd_all = 0.0
    else:
        m, s = _f(row, 'false_per100'), _f(row, 'false_sd')
        if m is None or s is None:
            return None
        mean_all = m * k / n
        var = ((k - 1) * s * s + k * m * m - n * mean_all * mean_all) / (n - 1) if n > 1 else 0.0
        sd_all = math.sqrt(max(var, 0.0))
    se_mean = sd_all / math.sqrt(n)
    se_sd = sd_all / math.sqrt(2 * (n - 1)) if n > 1 else 0.0
    t = abs(mean_all) + THRESHOLD_SDS * sd_all
    return t, math.sqrt(se_mean ** 2 + (THRESHOLD_SDS * se_sd) ** 2), mean_all, sd_all, n, failed


def chi2_ideal(nu):
    """``(ideal chi2/dof, variance of one term | None)`` for t^2 terms with ``nu`` degrees of freedom (None: the
    errors known, ideal 1 and variance 2); None where nu <= 2 (the mean is infinite). The variance is finite only
    for nu > 4."""
    if nu is None:
        return 1.0, 2.0
    if nu <= 2:
        return None
    return nu / (nu - 2), (2 * nu * nu * (nu - 1) / ((nu - 2) ** 2 * (nu - 4)) if nu > 4 else None)


def _chi2(c, dof, reps):
    nu = reps - 1 if reps else None
    got = chi2_ideal(nu)
    if got is None:
        return None
    ideal, var = got
    se = math.sqrt(var / dof) if var is not None and dof else None
    note = ('t² terms with %d degrees of freedom (%d repeats), ideal %s' % (nu, reps, _g(ideal))
            if nu is not None else 'errors taken as known, ideal 1')
    if dof:
        note += ', %d degrees of freedom of the curve' % dof
    return c, abs(c - ideal), se, note


def score(name, row, robust=None):
    """``(value, how far from ideal, standard error | None, note)`` of a score from a row, or None where the row
    cannot give it; how far from ideal is lower for the better method. ``robust`` (the pull SD only): True for
    the robust pull SD, False for the plain one, None to decide from this row alone."""
    n, failed = _counts(row)
    n_fit = n - failed if n is not None else None
    if name == 'pull_sd' and _f(row, 'n_pull') is not None:
        n_fit = _f(row, 'n_pull')          # an XFNTR curve's pulls (series_robust.csv): its strong points' only
    got = _type_score(name, row)
    if got is not False:
        return got
    if name == 'bias':
        b = _f(row, 'bias')
        return None if b is None else (b, abs(b), _f(row, 'bias_se'), '')
    if name == 'precision':
        sd = _f(row, 'sd')
        return None if sd is None else (sd, sd, _sd_se(sd, n_fit), '')
    if name == 'pull_sd':
        if robust is None:
            robust = _mostly_failed(row)
        if robust:
            p = _f(row, 'robust_pull_sd')
            return None if p is None else (p, abs(p - 1), _sd_se(p, n_fit, MAD_EFFICIENCY), 'robust pull SD')
        p = _f(row, 'pull_sd')
        return None if p is None else (p, abs(p - 1), _sd_se(p, n_fit), '')
    if name == 'coverage':
        c = _f(row, 'coverage_68')
        if c is None:
            return None
        return c, abs(c - COVERAGE_TARGET), (_fraction_se(c, n_fit) if n_fit else None), ''
    if name == 'worst_point':
        w = _f(row, 'worst')
        return None if w is None else (w, abs(w), None, '')
    if name == 'shape_chi2':
        c = _f(row, 'chi2_dof')
        if c is None:
            return None
        return _chi2(c, _f(row, 'dof'), _f(row, 'reps'))
    if name == 'false_signal':
        t = threshold(row)
        if t is None:
            return None
        return t[0], t[0], t[1], 'mean %s, SD %s over all %d, %d failed taken as 0' % (_g(t[2]), _g(t[3]), t[4],
                                                                                         t[5])
    if name == 'failure_rate':
        wn, wf = _counts(row, 'weak_')
        if wn is not None:
            p = wf / wn
            return p, p, _fraction_se(p, wn), 'on the weakest line, %s' % row.get('weak_condition', '')
        if 'false_per100' in row:
            return None        # a bare-blank row without its weakest line
        if n is None:
            return None
        p = failed / n
        return p, p, _fraction_se(p, n), ''
    return None


def _type_score(name, row):
    """The phase 5 types' scores (as ``score``), or False for a score that is not one of them."""
    if name == 'rate_bias':
        b = _f(row, 'rate_bias')
        return None if b is None else (b, abs(b), _f(row, 'rate_bias_se'), '')
    if name == 'rate_precision':
        sd, n = _f(row, 'rate_sd'), _f(row, 'n_series')
        good = n - (_f(row, 'failed_series') or 0) if n is not None else None
        return None if sd is None else (sd, sd, _sd_se(sd, good), '')
    if name == 'rate_pull_sd':
        p = _f(row, 'rate_pull_sd')
        return None if p is None else (p, abs(p - 1), _sd_se(p, _f(row, 'n_pull')), '')
    if name == 'false_alarm':
        a = _f(row, 'false_alarm_05')
        return None if a is None else (a, abs(a - STATED_ALARM), _f(row, 'false_alarm_05_se'), '')
    if name == 'detection_power':
        d = _f(row, 'power_empirical_%d' % POWER_PHOTONS)
        if d is None:
            return None
        words = threshold_words(row)
        return d, 1 - d, _f(row, 'power_empirical_%d_se' % POWER_PHOTONS), (
            words if words == REFUSES_BLANKS else 'z threshold %s' % words)
    if name == 'calibration':
        d = _f(row, 'ks_distance')
        return None if d is None else (d, d, _f(row, 'ks_distance_se'), '')
    if name == 'edge_step_bias':
        b = _f(row, 'step_bias')
        return None if b is None else (b, abs(b), _f(row, 'step_bias_se'), '')
    if name == 'chi_rms':
        c = _f(row, 'chi_rms')
        nf = _f(row, 'chi_rms_nf')
        return None if c is None else (c, c, _f(row, 'chi_rms_se'),
                                       '' if nf is None else 'noise-free %s' % _g(nf))
    if name == 'chi_noise':
        c, n = _f(row, 'chi_noise'), _f(row, 'scans')
        good = n - (_f(row, 'failed_scans') or 0) if n is not None else None
        return None if c is None else (c, c, _sd_se(c, good), '')
    return False


def not_scored_here(name, row):
    """Why ``row`` leaves the score ``name`` blank for a missing input (its ``not_scored`` column names the score's
    file column, ``SCORE_COLUMNS``: "column, column: reason; ..."), or None."""
    col = SCORE_COLUMNS.get(name)
    if col is None:
        return None
    for part in (row.get('not_scored') or '').split('; '):
        cols, _, why = part.partition(': ')
        if col in [c.strip() for c in cols.split(',')]:
            return why.strip() or NOT_RUN_HERE
    return None


def threshold_words(row):
    """A detect_scores.csv row's empirical z threshold in words: the number, or for -inf (the method refuses at
    least 95 % of the bare spectra) ``REFUSES_BLANKS``."""
    try:
        z = float(row.get('z_threshold'))
    except (TypeError, ValueError):
        return ''
    if z == -math.inf:
        return REFUSES_BLANKS
    return _g(z) if math.isfinite(z) else ''


def _blank(name, **kw):
    out = dict(score=name, a=None, b=None, change=None, threshold=None, relative=None, verdict=NOT_SCORED,
               missing=None, note='')
    out.update(kw)
    return out


def compare(name, a, b):
    """One score of a pair: ``{'score', 'a', 'b', 'change', 'threshold', 'relative', 'verdict', 'missing',
    'note'}``; the change is the variant's distance from ideal minus the base's. ``missing``: 'base' or 'variant'
    where only one side gives the score."""
    robust = None
    if name == 'pull_sd':
        robust = _mostly_failed(a) or _mostly_failed(b)
    sa, sb = score(name, a, robust), score(name, b, robust)
    if robust:
        na, fa = _counts(a)
        nb, fb = _counts(b)
        note = 'robust pull SD for both: %d of %d fits failed on the base, %d of %d on the variant' % (
            fa or 0, na or 0, fb or 0, nb or 0)
        if sa is None and sb is None:
            return _blank(name, note=note + '; the robust pull SD is missing on both sides, so not scored')
        if (sa is None or sb is None) and not (a.get('robust_file') and b.get('robust_file')):
            return _blank(name, a=sa, b=sb, note=note + '; the robust pull SD is missing and the run has no '
                                                        'robust scores at all, so not scored')
    else:
        note = ''
    out = _blank(name, a=sa, b=sb, note=note)
    if sa is None and sb is None:
        return out
    if sa is None or sb is None:
        side = 'variant' if sb is None else 'base'
        why = not_scored_here(name, b if side == 'variant' else a)
        if why is not None:                 # a missing input on that side, not a failure: not scored here
            out.update(missing=side, note='not scored here: the %s\'s %s (%s)' % (
                side, SCORE_WORDS[name].split(' (')[0], why))
            return out
        out.update(missing=side, verdict=HINDERS if side == 'variant' else HELPS,
                   note='the %s gives no %s%s' % (side, 'robust ' if robust else '',
                                                  SCORE_WORDS[name].split(' (')[0]))
        return out
    d = sb[1] - sa[1]
    spread = (CLEAR_SIGMAS * math.sqrt(sa[2] ** 2 + sb[2] ** 2)
              if sa[2] is not None and sb[2] is not None else None)
    scale = max(abs(sa[0]), abs(sb[0]))
    frac = CLEAR_RELATIVE_NO_DOF if name == 'shape_chi2' and spread is None else CLEAR_RELATIVE
    relative = frac * scale
    if name in BIAS_SCORES and spread is not None:
        clear = abs(d) > spread
        relative = None
    else:
        clear = scale > 0 and abs(d) > relative and (spread is None or abs(d) > spread)
    out.update(change=d, threshold=spread, relative=relative, fraction=frac,
               verdict=(HELPS if d < 0 else HINDERS) if clear else NO_CHANGE)
    return out


def _experiment(x):
    return _EXPERIMENT[x] if isinstance(x, str) else x


def recommended(experiment, method_id):
    """False when the method makes a choice outside the type's ``appropriate``."""
    x = _experiment(experiment)
    try:
        c = adapters.choices_of(method_id)
    except (ValueError, KeyError):
        return True
    return all(c.get(ch) in opts for ch, opts in x.appropriate.items() if c.get(ch) is not None)


def scored(experiment, kind=None):
    """The scores a type is judged on: its own (or, for a grid runs' section of a type, ``kind`` 'scores' or
    'detection', that section's: ``KIND_SCORES``), and the failure rate for every type with data."""
    x = _experiment(experiment)
    s = tuple(KIND_SCORES.get((x.id, kind), x.scores))
    return s if 'failure_rate' in s or not DATA.get(x.id) else s + ('failure_rate',)


def sections(experiment):
    """[(kinds by bench, kind of the section's first bench)] of a type: the types runs' (``DATA``), then the grid
    runs' kept beside them (``GRID_SECTIONS``)."""
    x = _experiment(experiment)
    out = [DATA.get(x.id) or {}]
    if x.id in GRID_SECTIONS:
        out.append(GRID_SECTIONS[x.id])
    return out


def judge(experiment, pair, kind=None):
    """The pair's verdict for the type (on the section of ``kind``, ``scored``), with each score's comparison,
    whether it is recommended, and whether it is indicative (an XFNTR verdict resting on the worst point alone)."""
    x = _experiment(experiment)
    if not DATA.get(x.id):          # no bench has data of the type: rows of another type cannot score it
        scores = [_blank(s) for s in x.scores]
    else:
        scores = [compare(s, pair['a'], pair['b']) for s in scored(x, kind)]
    seen = {s['verdict'] for s in scores}
    if seen <= {NOT_SCORED}:
        v = NOT_SCORED
    elif HELPS in seen and HINDERS in seen:
        v = MIXED
    elif HELPS in seen:
        v = HELPS
    elif HINDERS in seen:
        v = HINDERS
    else:
        v = NO_CHANGE
    clear = {s['score'] for s in scores if s['verdict'] in (HELPS, HINDERS)}
    ok = recommended(x, pair['method'])          # the variant's choices alone (an inappropriate base is not marked)
    return dict(verdict=v, scores=scores, recommended=ok,
                indicative=x.id == 'xfntr' and clear == {'worst_point'})


def verdict(experiment, pair):
    """'helps', 'hinders', 'mixed', 'no clear change' or 'not scored' (see the module's docstring)."""
    return judge(experiment, pair)['verdict']


def row_not_run(bench, method, row, conditions=None):
    """Why ``method``'s ``row`` holds no run on its condition, or None: the method's input cannot be made there
    (``grid.input_missing``, asked with the condition's conditions.csv row from ``conditions``, {name: row}) and the
    method gave no number on any spectrum (failed = n, or the row carries no counts). A types row whose ``status``
    is not 'ok' (exafs_scores.csv: the measured blank, which no scan has) is not run here with the status's
    reason."""
    status = (row.get('status') or '').strip()
    if status and status != 'ok':
        why = status[len(NOT_RUN_HERE):].lstrip(' :') if status.startswith(NOT_RUN_HERE) else status
        return why or NOT_RUN_HERE
    cond = row['condition']
    why = grid.input_missing(bench, method, cond, (conditions or {}).get(cond))
    if why is None:
        return None
    n, failed = _counts(row)
    return why if n is None or failed >= n else None


def not_run_here(pair, bench, conditions=None):
    """Why the pair is not run on its condition (its variant's input, or its base's, cannot be made there:
    ``row_not_run``), or None. Such a pair is listed apart with the reason, never judged: its refusals are not
    the method's failures, nor its zero estimates a lower false signal."""
    for side, m in (('b', pair['method']), ('a', pair['base'])):
        why = row_not_run(bench, m, pair[side], conditions)
        if why is not None:
            return why if side == 'b' else 'the base: ' + why
    return None


# ---- the page -------------------------------------------------------------------------------------------------

def _cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def _table(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '|'.join('---' for _ in header) + '|']
    return out + ['| ' + ' | '.join(_cell(c) for c in r) + ' |' for r in rows]


def _g(v):
    return '' if v is None else '%.3g' % v


def _option(ch, o):
    return 'does not apply' if o is None else _OPTION.get((ch, o), o)


def _setting(ch, o):
    """A choice and its option in words: 'line shape: Gaussian with tails'."""
    return '%s: %s' % (_CHOICE[ch].lower(), _option(ch, o))


def _change_label(pair_or_variant, base_choices):
    """'PyMca, line shape: Gaussian → Gaussian with tails'; a change from a base that fits each spectrum alone
    (grid.EACH_BASE) reads 'reader, from each spectrum fitted alone, line width: ...'. The base's option comes from
    the change's own base id where it has one, else from ``base_choices``."""
    g = pair_or_variant
    if isinstance(g, dict):
        engine, ch, o, base = g['engine'], g['choice'], g['option'], g.get('base')
    else:
        engine, ch, o, base = g.engine, g.choice, g.option, g.base
    name = _engine_name(engine)
    if base is not None and base == grid.EACH_BASE.get(engine):
        name += ', ' + EACH_WORDS
    elif base in BASE_WORDS:
        name += ', ' + BASE_WORDS[base]
    if ch is None:                       # a setting that is not a choice (grid.SETTING_VARIANTS)
        return '%s, %s: %s' % (name, SETTING_WORDS, grid.setting_label(engine, o))
    was = adapters.choices_of(base)[ch] if base else base_choices[engine][ch]
    return '%s, %s: %s → %s' % (name, _CHOICE[ch].lower(), _option(ch, was), _option(ch, o))


def _engine_name(engine):
    """'PyMca', 'Template fit': the engine's word, capitalised where it begins a label (the reader's stays)."""
    w = ENGINE_WORDS.get(engine, engine)
    return w if engine == 'reader' else w[:1].upper() + w[1:]


def _why(bench, e, ch, o, base_choices, part=1, base=None):
    """A not-runnable change's reason in words, and the nearest id the tools run (for the appendix) or None.
    ``base_choices``: {engine: choices} of the part's bases."""
    if (e, ch, o) in grid.CONFOUNDED:
        return grid.CONFOUNDED[(e, ch, o)], None
    if ch is None:
        return grid.SETTING_LEFT_OUT.get(bench, {}).get((e, ) + tuple(o.split('=', 1)), 'not run'), None
    if base is not None and (e, ch, o, base) in grid.ELSEWHERE:
        return grid.ELSEWHERE[(e, ch, o, base)], None
    left = grid.LEFT_OUT.get(bench, {}) if part == 1 else {}
    if (e, ch, o) in left:
        return left[(e, ch, o)], None
    if part == 2 and e in grid.EACH_LEFT_OUT.get(bench, {}):
        return grid.EACH_LEFT_OUT[bench][e], None
    asked = dict(adapters.choices_of(base) if base else base_choices[e], **{ch: o})
    _, nearest, diff = adapters.gap(e, asked)
    if nearest is None:
        return 'the tool has no setting for it yet: nothing it runs has %s with the base\'s other choices' % (
            _setting(ch, o)), None
    return ('the tool has no setting for it yet: the nearest it can run with %s also has %s' % (
        _setting(ch, o), '; '.join('%s instead of %s' % (_setting(c, has), _option(c, want))
                                   for c, has, want in diff))), nearest


def _rows_for(kind, d):
    if kind == 'scores':
        return d.get('scores.csv') or [], d.get('robust.csv') or []
    if kind == 'series':
        return d.get('series_scores.csv') or [], []
    if kind in TYPE_FILES:
        return d.get(TYPE_FILES[kind]) or [], []
    return detection_rows(d.get('scores.csv'), d.get('zero.csv')), []


def _levels(kind, d, pair):
    d = d or {}
    if kind == 'series':
        return L.curve(None, pair['condition'], 'xfntr')
    conds = {r['condition']: r for r in d.get('conditions.csv') or []}
    if kind in TYPE_KINDS:           # a trend's and a detection limit's: their base's (fitbench.levels.type_levels)
        return L.type_levels(kind, pair['condition'], conds.get(pair['condition']))
    return L.levels(None, conds.get(pair['condition'], {}))


def _where(counter):
    parts = []
    for axis in AXIS_WORDS:
        lv = sorted((level, n) for (a, level), n in counter.items() if a == axis)
        if lv:
            parts.append('%s %s' % (AXIS_WORDS[axis], ', '.join('%s %d' % (level.replace('_', ' '), n)
                                                                 for level, n in lv)))
    return '; '.join(parts)


def _judged(x, kind, runs):
    """[(pair, judgement, levels)] of a type on a bench's runs: ``runs`` is ``[(run id, part, data | None)]``,
    the first grid first. Each run gives the pairs of its own part's changes; ``supersede`` then keeps a later
    run's pair over an earlier one's."""
    found, data, bench_of = [], {}, {}
    for run_id, part, d in runs:
        if not d:
            continue
        data[run_id] = d
        rows, robust = _rows_for(kind, d)
        bench = _place(run_id)[0]
        bench_of[run_id] = bench
        found += pairs(rows, robust, variants=grid.variants(bench, part))
    found = supersede(found, [r for r, _, _ in runs])
    out = []
    for p in found:
        why = not_run_here(p, bench_of[p['run']], _conditions(data.get(p['run'])))
        if why is not None:
            p['not_run'] = why
            j = dict(verdict=NOT_RUN_HERE, scores=[], recommended=recommended(x, p['method']), indicative=False,
                     reason=why)
        else:
            j = judge(x, p, kind)
        out.append((p, j, _levels(kind, data.get(p['run']), p)))
    return out


def _conditions(d):
    """{condition: its conditions.csv row} of a run's data."""
    return {r['condition']: r for r in (d or {}).get('conditions.csv') or []}


def _type_table(x, judged, base_choices, bench, made=None):
    """The type's table on a bench: one row per change with pairs, and one per grid change of the bench with
    none ("no results in the run": its library did not import, say, or the run stopped partway; "its run is not
    made yet" where no run of its part has data). ``made``: the parts whose run has data (default all)."""
    groups, apart = {}, {}
    for p, j, lv in judged:
        k = (p['engine'], p['choice'], p['option'], p['base'], p['method'])
        g = groups.setdefault(k, dict(pair=p, counts=Counter(), helps=Counter(), hinders=Counter(),
                                      notes=Counter(), ok=j['recommended']))
        g['counts'][j['verdict']] += 1
        if j['verdict'] == NOT_RUN_HERE:
            apart.setdefault((k, _cell_of(p['condition']), j['reason']), dict(pair=p, n=0))['n'] += 1
        if j['indicative']:
            g['notes']['indicative: resting on the worst point alone'] += 1
        for s in j['scores']:
            if s['missing']:
                g['notes'][s['note']] += 1
        for axis, level in lv.items():
            if axis in AXIS_WORDS and level != L.UNKNOWN and j['verdict'] in (HELPS, HINDERS):
                g[j['verdict']][(axis, level)] += 1
    rows = []
    for k, g in groups.items():
        c = g['counts']
        notes = ([] if g['ok'] else [NOT_RECOMMENDED]) + ['%s (%d)' % (t, n) for t, n in sorted(g['notes'].items())]
        if c[NOT_RUN_HERE]:
            notes.append('%s on %d: its input cannot be made there (listed below the table, not counted)'
                         % (NOT_RUN_HERE, c[NOT_RUN_HERE]))
        rows.append((_change_label(g['pair'], base_choices), c[HELPS], c[HINDERS], c[MIXED], c[NO_CHANGE],
                     c[NOT_SCORED], _where(g[HELPS]), _where(g[HINDERS]), '; '.join(notes)))
    for v in _all_variants(bench):
        if (v.engine, v.choice, v.option, v.base, v.method) in groups:
            continue
        ran = made is None or any(v in grid.variants(bench, part) for part in made)
        notes = ([] if recommended(x, v.method) else [NOT_RECOMMENDED]) + [NO_RESULTS if ran else NOT_RUN_YET]
        rows.append((_change_label(v, base_choices), '', '', '', '', '', '', '', '; '.join(notes)))
    out = _table(('Choice change', 'helps', 'hinders', 'mixed', 'no clear change', 'not scored',
                  'where it helps (count by level)', 'where it hinders', 'notes'), rows)
    if apart:
        out += ['', 'Not run here: the changes whose input cannot be made on some of these, so the method gave no '
                    'number there. They are listed apart, and counted neither as failures nor as helps.', '']
        out += _table(('Choice change', 'where (the condition; on the real blanks: blank, line, background)',
                       'how many', 'why'),
                      [(_change_label(a['pair'], base_choices), cell, a['n'], why)
                       for (k, cell, why), a in apart.items()])
    return out


def _cell_of(condition):
    """A real-blanks condition (blank|line|background|ratio) without its ratio; any other name as it is."""
    c = str(condition)
    return c.rsplit('|', 1)[0] if c.count('|') == 3 else c


def _best_variants(judged, bench):
    """{engine: (variant, helps, hinders)}: among the judged pairs of the variants whose base is the engine's
    side-by-side base (``grid.ENGINE_BASE``) and that are recommended for the type, the variant with the most
    "helps" less "hinders" verdicts, more "helps" then the grid's order breaking a tie; only one whose "helps"
    outnumber its "hinders"."""
    order = {v: i for i, v in enumerate(_all_variants(bench))}
    tally = {}
    for p, j, _ in judged:
        if p['base'] != grid.ENGINE_BASE.get(p['engine']) or not j['recommended']:
            continue
        v = grid.Variant(p['engine'], p['choice'], p['option'], p['base'], p['method'])
        t = tally.setdefault(v, [0, 0])
        t[0] += j['verdict'] == HELPS
        t[1] += j['verdict'] == HINDERS
    best = {}
    for v, (h, k) in sorted(tally.items(),
                            key=lambda vt: (vt[1][1] - vt[1][0], -vt[1][0], order.get(vt[0], len(order)))):
        if h - k > 0 and v.engine not in best:
            best[v.engine] = (v, h, k)
    return best


def side_by_side(experiment, kind, runs, judged):
    """All engines side by side on a type and bench: ``{'entries': [(engine, label, method id, variant | None)],
    'scores': [(score, n conditions, [(median distance from ideal | None, wins)] per entry)],
    'conditions': n, 'not_scored': {score: {entry index: why not scored here}}}``,
    or None where no base has rows. ``runs``: ``[(run id, part, data | None)]`` as ``_judged`` takes them;
    ``judged``: its result. Each entry's rows come from the latest run that has its method (every run fits the
    same spectra). The scores are the type's (``scored``); a score's median and wins are over the conditions where
    every entry gives it, leaving out of that score an entry "not scored here" (``not_scored_here``) on every
    condition."""
    x = _experiment(experiment)
    rows_of, cond_rows = {}, {}
    for run_id, _, d in runs:                     # later runs replace earlier ones, method by method
        if not d:
            continue
        rows, robust = _rows_for(kind, d)
        per = {}
        for r in merged(rows, robust):
            per.setdefault(r['method'], {})[r['condition']] = r
        rows_of.update(per)
        cond_rows.update(_conditions(d))
    bench = next((_place(run_id)[0] for run_id, _, _ in runs), grid.BENCHES[0])
    best = _best_variants(judged, bench)
    extra = _side_extra(bench)
    # a method not run on any of its conditions (EXAFS: the measured blank) is left out of the table, not allowed
    # to empty it
    never = {m for m, by in rows_of.items() if by and all(row_not_run(bench, m, r, cond_rows) for r in by.values())}
    rows_of = {m: by for m, by in rows_of.items() if m not in never}
    entries = []
    for e, base in grid.ENGINE_BASE.items():
        if base in rows_of:
            entries.append((e, 'base', base, None))
            if e in best:
                v, h, k = best[e]
                if v.method in rows_of:
                    entries.append((e, 'best variant', v.method, (v, h, k)))
        for what, m, v in extra.get(e, ()):
            if m in rows_of and all(m != have for _, _, have, _ in entries):
                entries.append((e, what, m, v))
    if not entries:
        return None
    conds = [c for c in rows_of[entries[0][2]] if all(c in rows_of[m] for _, _, m, _ in entries)]
    ran = [c for c in conds if not any(row_not_run(bench, m, rows_of[m][c], cond_rows) for _, _, m, _ in entries)]
    left_out, conds = len(conds) - len(ran), ran
    scores, apart = [], {}
    for name in scored(x, kind):
        # a row that gives no number for the score on any condition, each marked "not scored here" (a missing
        # input, not a failure: plain PyXRF's edge step, no numbers below the edge), is left out of this column,
        # not allowed to empty it; a missing number not so marked still drops the condition for every row
        out = {}
        for i, (_, _, m, _) in enumerate(entries):
            whys = [None if score(name, rows_of[m][c]) is not None else not_scored_here(name, rows_of[m][c])
                    for c in conds]
            if conds and all(w is not None for w in whys):
                out[i] = '; '.join(dict.fromkeys(whys))
        keep = [i for i in range(len(entries)) if i not in out]
        dist = {}
        for c in conds:
            got = {i: score(name, rows_of[entries[i][2]][c]) for i in keep}
            if keep and all(g is not None for g in got.values()):
                dist[c] = {i: g[1] for i, g in got.items()}
        cells = []
        for i in range(len(entries)):
            if i in out:
                cells.append((None, 0))
                continue
            vals = sorted(d[i] for d in dist.values())
            med = None
            if vals:
                h = len(vals) // 2
                med = vals[h] if len(vals) % 2 else 0.5 * (vals[h - 1] + vals[h])
            wins = sum(d[i] <= min(d.values()) for d in dist.values())
            cells.append((med, wins))
        scores.append((name, len(dist), cells))
        if out:
            apart[name] = out
    return dict(entries=entries, scores=scores, conditions=len(conds), not_run=left_out,
                never_run=sorted(never), not_scored=apart)


def _short_reason(why):
    """A "not scored here" reason cut short for a table cell: what it says in brackets, if anything, else all."""
    _, sep, rest = why.partition('(')
    return rest.split(')')[0].strip() if sep and ')' in rest else why


SECOND_BASE = 'second base'
FROM_SECOND_BASE = 'one choice from the second base'


def _side_extra(bench):
    """{engine: [(what, method id, variant | None)]}: the side-by-side's further rows (``grid.SIDE_EXTRA``), each
    its own: an engine's second base ('second base'), or one change from it ('one choice from the second base',
    with its ``grid.Variant``) where the bench runs that change."""
    out = {}
    for e, base, change in grid.SIDE_EXTRA:
        if change is None:
            out.setdefault(e, []).append((SECOND_BASE, base, None))
            continue
        for v in _all_variants(bench):
            if (v.engine, v.base, v.choice, v.option) == (e, base) + tuple(change):
                out.setdefault(e, []).append((FROM_SECOND_BASE, v.method, v))
    return out


def _sides(sides, base_choices):
    """The page's section "All engines side by side"."""
    out = ['## All engines side by side', '',
           'Each engine\'s base, and its best variant for the type: among the variants changed from that very '
           'base and recommended for the type, the one with the most "helps" less "hinders" verdicts against it on '
           'this type and bench (more "helps" breaking a tie); no variant is shown where none helps more often '
           'than it hinders. Every row fitted the same spectra. Each cell is the median, across '
           'the conditions where every row gives the score, of how far the score is from ideal (lower is better, '
           'as in the verdicts), and in brackets on how many of those conditions the row is the nearest to ideal '
           '(rows level on a condition all win it). A row that is not scored here on a score (a missing input, '
           'not a failure: its score file says why, e.g. no numbers below the edge for an edge step) is left out '
           'of that column, counted in its header and named under the table. The pull SD is plain or robust row '
           'by row here (robust where at least half the row\'s fits failed). Sherpa\'s second '
           'base (Cash\'s statistic on the measured blank) and the W statistic changed from it are rows of their '
           'own, since W is what Sherpa is here for and it is one choice only from that base. A condition where a '
           'row\'s input cannot be made (not run here) is left out; a method not run here on any condition is left '
           'out of the table, and named under it.', '']
    if not any(sb for *_, sb in sides):
        return out + ['Not run yet: no grid run has results.', '']
    for x, bench, kind, sb in sides:
        sec = SECTION_TITLES.get((x.id, kind))
        if sec and (x.id, kind) in KIND_SCORES:          # a grid runs' section: "Burn test, each spectrum's ..."
            title = '%s, %s, %s' % (_short(x), sec[:1].lower() + sec[1:], BENCH_LABEL[bench])
        elif sec:                                        # the types runs' section beside it: "..., synthetic spectra:
            what = sec.split(' (the experiment types')[0]    # the rate over the series"
            title = '%s, %s: %s' % (_short(x), BENCH_LABEL[bench], what[:1].lower() + what[1:])
        else:
            title = '%s, %s' % (_short(x), BENCH_LABEL[bench])
        out += ['### ' + title, '']
        if sb is None:
            out += ['No engine\'s base has results here yet.', '']
            continue
        header = ['Engine', 'Method']
        apart = sb.get('not_scored') or {}
        for name, n, _ in sb['scores']:
            k = len(apart.get(name, ()))
            header.append('%s (%s; %d %s%s)' % (DISTANCE_WORDS[name], SCORE_UNITS[name], n, UNIT_WORDS[kind],
                                                ', %d %s not scored here' % (k, 'row' if k == 1 else 'rows')
                                                if k else ''))
        rows, labels = [], []
        for i, (e, what, m, best) in enumerate(sb['entries']):
            if what == SECOND_BASE:
                words = BASE_WORDS.get(m, m)
                label = 'second base: %s' % (words[5:] if words.startswith('from ') else words)
            elif what == FROM_SECOND_BASE:
                label = 'from the second base, %s' % _change_label(best, base_choices).split(', ', 2)[2]
            elif best is None:
                label = 'base'
            else:
                v, h, k = best
                label = 'best variant: %s (helps on %d, hinders on %d)' % (
                    _change_label(v, base_choices).split(', ', 1)[1], h, k)
            labels.append('%s, %s' % (_engine_name(e), label))
            rows.append([_engine_name(e), label] + [
                'not scored here: %s' % _short_reason(apart[name][i]) if i in apart.get(name, {})
                else '%s (%d)' % (_g(cells[i][0]), cells[i][1]) if cells[i][0] is not None else 'not scored'
                for name, _, cells in sb['scores']])
        out += _table(header, rows)
        out += ['', 'Over %d %s where every row has results; the engines without results here are not run yet '
                    'on this bench, or gave none.%s' % (sb['conditions'], UNIT_WORDS[kind], (
                        ' %d more are left out, where a row\'s input cannot be made (not run here).'
                        % sb['not_run']) if sb.get('not_run') else ''), '']
        for name, _, _ in sb['scores']:
            if name in apart:
                out += ['Left out of the %s column, not scored here (a missing input, not a failure): %s.' % (
                    DISTANCE_WORDS[name], '; '.join('%s (%s)' % (labels[i], why) for i, why in sorted(apart[name].items()))), '']
        if sb.get('never_run'):
            out += ['Not run here on any condition, so not in the table: %s.'
                    % ', '.join('`%s`' % m for m in sb['never_run']), '']
    return out


def _rule(s):
    a, b = s['a'], s['b']
    big = _g(max(abs(a[0]), abs(b[0])))
    pct = '%d %%' % round(100 * s.get('fraction', CLEAR_RELATIVE))
    if s['threshold'] is not None and s['relative'] is not None:
        return 'more than %s (%s of %s) and more than 2 × √(%s² + %s²) = %s' % (
            _g(s['relative']), pct, big, _g(a[2]), _g(b[2]), _g(s['threshold']))
    if s['threshold'] is not None:
        return 'more than 2 × √(%s² + %s²) = %s' % (_g(a[2]), _g(b[2]), _g(s['threshold']))
    return 'more than %s (%s of %s; no standard error)' % (_g(s['relative']), pct, big)


def _worked(examples, base_choices):
    """A pair with a clear verdict, every score's numbers: preferably one whose clear score has both rules (10 %
    and the spread), so the whole chain shows; else any clear one; else the first pair."""
    def full(e):
        return any(s['verdict'] in (HELPS, HINDERS) and s['threshold'] is not None and s['relative'] is not None
                   for s in e[2]['scores'])
    pick = (next((e for e in examples if full(e)), None)
            or next((e for e in examples if e[2]['verdict'] in (HELPS, HINDERS, MIXED)), None)
            or (examples[0] if examples else None))
    if pick is None:
        return ['No pair has been scored yet, so there is no worked example: the grid has not been run.', '']
    x, p, j, bench = pick
    out = ['**A worked pair.** %s, %s, condition `%s`: %s, the same spectra for both.' % (
        _short(x), BENCH_LABEL[bench], p['condition'], _change_label(p, base_choices)), '']
    rows = []
    for s in j['scores']:
        a, b = s['a'], s['b']
        notes = '; '.join(t for t in ((a[3] if a else ''), (b[3] if b else ''), s['note']) if t)
        unit = SCORE_UNITS[s['score']]
        if a is None or b is None:
            rows.append((SCORE_WORDS[s['score']], unit, _g(a and a[0]), _g(b and b[0]), '', '', notes,
                         s['verdict']))
            continue
        rows.append((SCORE_WORDS[s['score']], unit, '%s (%s from ideal)' % (_g(a[0]), _g(a[1])),
                     '%s (%s from ideal)' % (_g(b[0]), _g(b[1])), '%+.3g' % s['change'], _rule(s), notes,
                     s['verdict']))
    out += ['Bias and precision are relative to the truth: the bias is the mean of estimate/truth − 1 and the '
            'precision the SD of estimate/truth − 1, so 0.01 is 1 % of the true photons.', '']
    out += _table(('Score', 'unit', 'base', 'variant', 'change in how far from ideal', 'clear if the change is',
                   'note', 'verdict'), rows)
    out += ['', 'So the pair %s for this type%s%s.' % (
        {HELPS: 'helps', HINDERS: 'hinders', MIXED: 'is mixed (one score better, another worse)',
         NO_CHANGE: 'makes no clear change', NOT_SCORED: 'is not scored'}[j['verdict']],
        ' (indicative: it rests on the worst point alone)' if j['indicative'] else '',
        '' if j['recommended'] else ', though it is not recommended for this type'), '']
    return out


def _short(x):
    return x.label.split(' (')[0].split(' / ')[0]


def _glossary():
    return ['## Words used here', '',
            '- **Base**: an engine\'s starting method; every change is scored against it.',
            '- **Variant**: the base with one choice changed.',
            '- **One factor**: a change that alters one choice and leaves every other setting as the base has it.',
            '- **Setting**: a value the tuned fit lets one set (a window width, a background, the weights); a '
            'choice is made by its settings.',
            '- **The series step**: fit the sum of a series\' spectra first and take the line\'s width and centre '
            '(and, for some engines, more of the shape) from it, then fit each spectrum with those held. Its '
            'opposite is each spectrum fitted alone.',
            '- **Pull**: (estimate − truth) / the error the fit reports. If the errors are honest the pulls have '
            'an SD of 1 (the pull SD).',
            '- **XFNTR and Qz**: X-ray fluorescence near total reflection, a curve of the line\'s intensity against '
            'Qz, the momentum transfer normal to the surface (set by the incidence angle); one spectrum per point.',
            '- **SNIP strip**: a background estimate that clips the peaks away step by step over a given number of '
            'channels, subtracted before the fit.',
            '- **se₁, se₂**: the standard errors of a score on the base (1) and on the variant (2).',
            '']


def _judged_here(x, kind=None, pulls=None):
    """The type's (or its section's, ``kind``) "judged here / not judged yet" lines under its win condition.
    ``pulls`` (XFNTR): the grid runs whose curves have their pulls per point (``with_pulls``); none: the pull SD is
    "not judged yet", never "judged"."""
    names = scored(x, kind)
    missing = x.id == 'xfntr' and not pulls
    parts = [JUDGED_WORDS[s] for s in names if s in JUDGED_WORDS and not (missing and s == 'pull_sd')]
    each = ' of each spectrum\'s estimate' if x.id == 'single_spectrum' or (x.id, kind) == (
        'time_series', 'scores') else ''
    if (x.id, kind) == ('detection_limit', 'detection'):
        parts = [p + (' (on the weakest line)' if p == JUDGED_WORDS['failure_rate'] else '') for p in parts]
    out = ['Judged here: %s%s.' % (', '.join(parts), each)] if DATA.get(x.id) else [
        'Judged here: nothing yet (no data of this type).']
    if missing:
        out.append('Not judged yet: the pull SD per point, honest errors per point (no series_robust.csv in any '
                   'run here).')
    if NOT_JUDGED.get(x.id):
        out.append('Not judged yet: %s' % NOT_JUDGED[x.id])
    note = TYPE_NOTES.get(x.id) if (x.id, kind) not in KIND_SCORES else GRID_NOTES.get((x.id, kind))
    return [' '.join(out)] + (['', note] if note else [])


# the grid runs' sections' own notes
GRID_NOTES = {
    ('time_series', 'scores'): 'The failure rate is the spectra with no number out of all of them.',
    ('detection_limit', 'detection'): 'The false signal is the detection threshold |M| + 3 S on the bare blanks, '
                                      'refusals and failures counted as estimates of 0 (how, below under "How a '
                                      'verdict is made"). Refusing every blank therefore scores well on false '
                                      'signal: only the failure rate on the weakest line pushes back here, and the '
                                      'detection power of the section above.',
}


def _single_spectrum_note(base_choices):
    def name(e):
        return ('the ' if e in ('reader', 'template', 'bayes') else '') + ENGINE_WORDS[e]

    def named(how):
        return [name(e) for e in grid.ENGINE_BASE if base_choices[e].get('series') == how]
    series, alone = named('from_sum'), named('each')
    # the engines with no each-spectrum base whose changes include fitting each spectrum alone (parts 3 and 4)
    as_change = [name(e) for e in grid.ENGINE_BASE if e not in grid.EACH_BASE and any(
        v.engine == e and v.choice == 'series' and v.option == 'each' for v in _all_variants())]

    def words(names):
        return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]
    out = ('The bases of %s are fitted with the series step, so their single-spectrum changes are judged against '
           'a base this type does not recommend' % words(series)) if series else ''
    if alone:
        out += '%s%s fit each spectrum alone' % ('; the bases of ' if out else 'The bases of ', words(alone))
    each = [('the ' if e == 'reader' else '') + ENGINE_WORDS[e] for e in grid.EACH_BASE]
    no_each = [n for n in series if n not in each and n not in as_change]
    out += ('. The second grid run adds one-factor changes from a base that fits each spectrum alone, for %s, '
            'listed as "%s, %s, …"' % (words(each), ENGINE_WORDS[next(iter(grid.EACH_BASE))], EACH_WORDS))
    if as_change:
        out += ('; for %s, fitting each spectrum alone is one of the changes from the base (there is no second '
                'base that fits each spectrum alone)' % words(as_change))
    if no_each:
        out += '; %s ha%s no setting that fits each spectrum alone' % (words(no_each),
                                                                         's' if len(no_each) == 1 else 've')
    return out + '.'


def _recommender_only():
    """[(choice, option)] declared only by the recommenders (no other engine has it)."""
    other = {(c, o) for e in ENGINES if e.id not in ('recommender', 'ml_recommender')
             for c, opts in e.supports.items() for o in opts}
    return [(c.id, o.id) for c in CHOICES for o in c.options if (c.id, o.id) not in other]


def page(data):
    """The page's Markdown. ``data``: {bench: ``load(folder, run_id)`` or None (not run yet)}; the runs' folders
    and commands come from fitbench.runs.GRID_RUNS."""
    from fitbench.runs import GRID_RUNS
    data = with_pulls(_by_run(data))
    base_choices = {e: adapters.choices_of(m) for e, m in grid.ENGINE_BASE.items()}
    lines = ['# Equal terms: does each choice help or hinder?', '',
             'Written by the fitbench program from the equal-terms grid\'s results; not edited by hand (the '
             'command, the method ids and the code behind each step are in the appendix at the end). Each engine '
             'starts from a base and changes one choice at a time. Every change is scored against its base on the '
             'same spectra, condition by condition, by the experiment type\'s own win condition. How a verdict is '
             'made is at the end, with a worked pair.', '',
             '## The bases', '',
             'Each engine\'s base makes the same choices as its reference method, except the error, which comes '
             'from the fit (for XeRay, Larch and PyXRF). It is run through the tuned version of the engine\'s fit, '
             'which has a setting for every choice, so each change keeps every other setting the same. For PyMca '
             'the untuned fit is the same computation as the base. For XeRay and '
             'Larch the untuned fit differs from the base only in the error it reports, so it appears below as '
             'that change. For PyXRF the untuned fit is a different computation, so its one different choice (no '
              'error reported) cannot be made as one factor and is listed as not runnable.', '',
             'The second grid run adds a second base for %s, fitting each spectrum alone with the other choices '
             'of the first base, and changes one choice at a time from it too.' % ' and '.join(
                 ('the ' if e == 'reader' else '') + ENGINE_WORDS[e] for e in grid.EACH_BASE), '',
             'The third grid run adds two new engines, in the fitting environment: the template fit (a blank '
             'measured apart from the data as the shape of the excitation scatter, under a Gaussian line, by '
             'Poisson likelihood) and the Bayesian fit (the posterior of the line\'s photons under the reader\'s '
             'model, sampled by a Metropolis chain). The fourth adds Sherpa, X-ray astronomy\'s fitting library, '
             'run in its own environment so that installing it cannot change the fitting environment. Sherpa has '
             'two bases: Cash\'s statistic (the Poisson likelihood) on a quadratic, and on the measured blank. '
             'The W statistic needs the measured blank as its background, so it is one choice changed from the '
             'second base, not from the first. Every run fits the same spectra: the same seed and the same '
             'arguments per bench.', '',
             'The measured blank of the template fit and of Sherpa has the data\'s exposure on both benches. On '
             'the synthetic spectra it is an independent draw of the excitation scatter alone, one per replicate '
             'series, so a bias over the replicates averages over the blank\'s own noise. On the real blanks it '
             'is the other blank measured at the same beam energy, thinned to the data\'s exposure, a fresh '
             'thinning per replicate; but there is only that one other blank, so part of its noise is shared by '
             'every replicate, and a bias there rests partly on that one measurement. No error on the page adds '
             'the blank\'s noise by default (the defaults reproduce recorded values). The same exposure is not '
             'the same excitation scatter: the two blanks at 10 keV differ by about 1.9 times in the line\'s box at the same '
             'live time (the other pairs by under 20 %). The template fit and Sherpa\'s Cash fit on the blank fit '
             'its scale; Sherpa\'s W statistic takes the exposure ratio as stated, so it is biased there.', '',
             'Settings that are not choices are measured too, each one setting changed from the base, and listed '
             'with the changes as "%s": for the template fit a ten times longer blank, the blank smoothed over 5 '
             'channels, and the blank\'s counting noise added to the error; for the Bayesian fit Jeffreys\' prior '
             'on the area instead of a flat one. The ten times longer blank is ten blanks of the data\'s exposure '
             'summed on the synthetic spectra; on the real blanks it is the other blank thinned ten times less, '
             'which gives a number only where that blank holds enough counts (a thinning of at most 1). The '
             'blank\'s counting noise is added to the error to first order, which falls short where the line\'s '
             'box holds few counts: about 0.73 times the spread over redrawn blanks on a sparse box at one '
             'exposure (about 1 times at ten exposures, or on a fuller box).' % SETTING_WORDS, '']

    def count(e, base, bench):
        return sum(v.engine == e and v.base == base for v in _all_variants(bench))
    base_rows = []
    for part in grid.PARTS:
        for e, b in grid.base_list(part):
            words = ('its reference method\'s choices' if b == grid.ENGINE_BASE[e] else
                     EACH_WORDS if b == grid.EACH_BASE.get(e) else BASE_WORDS.get(b, b))
            base_rows.append((_engine_name(e), words, '%d / %d' % (count(e, b, 'synthetic'), count(e, b, 'blanks')),
                              PART_WORDS[part].split(' (')[0]))
    lines += _table(('Engine', 'Base', 'Runnable changes from it (synthetic / blanks)', 'Grid run'), base_rows)
    lines += ['', '## The runs', '']
    for r in [r for r in GRID_RUNS if not is_heldout(r)]:
        bench, part = _bench_of(r), _part_of(r)
        d = data.get(r.id)
        files = ([TYPE_FILES[t] for t in grid.types_tools(bench) if t in TYPE_FILES] + [PULLS]
                 if _is_types(r) else ['scores.csv'])
        state = 'scored below' if d and any(d.get(f) is not None for f in files) else 'not run yet'
        what = ('the experiment types\' series, with the methods of the %s' % PART_WORDS[part].split(' (')[0]
                if _is_types(r) else PART_WORDS[part])
        lines += ['- %s, %s: %s.' % (BENCH_LABEL[bench][:1].upper() + BENCH_LABEL[bench][1:], what, state)]
    rerun = [_change_label(v, base_choices) for v in _all_variants() if (v.engine, v.choice, v.option) in grid.RERUN]
    lines += ['', 'Where a change is in both runs of a bench (%s), the second run\'s pairs replace the first\'s, '
                  'since its code changed after the first run (%s); every pair compares two methods of one run.'
              % ('; '.join(dict.fromkeys(rerun)), '; '.join(grid.RERUN.values()))]
    lines += ['', 'The synthetic bench runs every condition, 20 series per condition (10 spectra each, except the '
                  'series-length conditions), and every XFNTR curve with 10 repeats; the blanks bench the five '
                  'held-out blanks, 20 series of 10 spectra per condition. On the blanks bench Larch fitting each '
                  'spectrum alone is left out: it takes hours there.', '']
    lines += ['The experiment types\' runs fit the same methods as each grid run on series of their own, each '
              'type by its own tool and seed stream: the time series, a line that decays over 20 series of 10 '
              'spectra per condition; the detection limit, 20 replicates of 10 spectra per condition, bare and at '
              '10, 30, 100 and 300 photons of the line; EXAFS, 20 scans of 80 spectra across a K edge per '
              'condition, on the synthetic spectra only. On the synthetic spectra they also fit the XFNTR curves '
              'again, with the same draws as the grid run, for the pulls of each point the grid\'s curves lack. '
              'On the real blanks they use the five held-out blanks. Their pairs are made within one types run, as '
              'the grid\'s are within one grid run. The time series and the detection limit are judged twice, in '
              'sections of their own: from the types runs (the rate; false alarms, power and calibrated p-values), '
              'and from the grid runs as before (each spectrum\'s estimate; the false signal).', '']
    lines += _glossary()
    examples, sides = [], []
    pulls = {r: d['pulls_from'] for r, d in data.items() if d and d.get('pulls_from')}
    for x in EXPERIMENTS:
        secs = sections(x)
        lines += ['## %s' % x.label, '', 'Win condition: %s' % x.win_condition, '']
        if len(secs) > 1:
            lines += ['This type is judged in %d sections, each from its own data: %s.' % (len(secs), '; '.join(
                SECTION_TITLES[(x.id, next(iter(k.values())))].lower() for k in secs)), '']
        for kinds in secs:
            first = next(iter(kinds.values()), None)
            head = '###'
            if len(secs) > 1:
                lines += ['### %s' % SECTION_TITLES[(x.id, first)], '', SECTION_FROM[(x.id, first)], '']
                head = '####'
            words = [SCORE_WORDS[n] for n in scored(x, first)]
            lines += ['Scores: %s.' % ', '.join(words)]
            lines += _judged_here(x, first, pulls) + ['']
            if x.id == 'xfntr':
                lines += ['A verdict that rests on the worst point alone is marked indicative.', '']
            if x.id == 'single_spectrum':
                lines += [_single_spectrum_note(base_choices), '']
            if not kinds:
                lines += ['No data yet: neither bench has spectra of this type.', '']
                continue
            for bench in grid.BENCHES:
                lines += ['%s %s' % (head, BENCH_LABEL[bench][:1].upper() + BENCH_LABEL[bench][1:]), '']
                kind = kinds.get(bench)
                if kind is None:
                    lines += ['This bench has no data of this type%s.' % (
                        ' in this section' if len(secs) > 1 else ''), '']
                    continue
                runs = [(r.id, part, data.get(r.id)) for r, part in runs_for(kind, bench)]
                judged = _judged(x, kind, runs)
                if not judged:
                    lines += ['Not run yet: no pairs in %s.' % DATA_WORDS[kind], '']
                    continue
                lines += ['From %s; each count is a number of %s.' % (DATA_WORDS[kind], UNIT_WORDS[kind]), '']
                if kind == 'series':
                    lines += ['The level columns are empty: a curve carries only the series level (its conditions '
                              'change along the curve), not the condition levels the other types are broken down '
                              'by.', '']
                    lines += ['The pull SD per point, by grid run: %s.' % '; '.join(
                        '%s, %s' % (PART_WORDS[part].split(' (')[0], 'judged from the pulls of the experiment '
                                    'types\' run of the same part' if run_id in pulls else NO_PULLS)
                        for run_id, part, d in runs if d), '']
                if kind in TYPE_KINDS:
                    lines += ['The level columns are empty: this type\'s conditions are not broken down by the '
                              'condition levels.', '']
                made = [part for _, part, d in runs if d]
                lines += _type_table(x, judged, base_choices, bench, made) + ['']
                examples += [(x, p, j, bench) for p, j, _ in judged if j['verdict'] != NOT_RUN_HERE]
                sides.append((x, bench, kind, side_by_side(x, kind, runs, judged)))
    lines += _sides(sides, base_choices)
    lines += ['## Not runnable one-factor changes', '',
              'The changes from the bases that the tools cannot make, or cannot make as one factor, with why. Nothing '
              'is dropped silently.', '']
    nr, nearest = {}, {}
    for part in grid.PARTS:
        part_choices = {e: adapters.choices_of(m) for e, m in grid.bases(part).items()}
        for bench in grid.BENCHES:
            for e, ch, o, b, _ in grid.not_runnable(bench, part, with_base=True):
                why, near = _why(bench, e, ch, o, part_choices, part, base=b)
                nr.setdefault((e, ch, o, b, why), []).append(bench)
                if near:
                    nearest[(e, ch, o, b)] = near
    lines += _table(('Change', 'Benches', 'Why'),
                    [(_change_label(dict(engine=e, choice=ch, option=o, base=b), base_choices), ', '.join(bs), why)
                     for (e, ch, o, b, why), bs in nr.items()])
    planned = {(g.id, adapters._PLANNED): [] for g in ENGINES
               if g.status == 'planned' and g.id not in ('recommender', 'ml_recommender')}
    for e, ch, o, why in adapters.NOT_RUNNABLE:
        planned.setdefault((e, why), []).append(_setting(ch, o))
    planned = {k: v or ['none declared yet'] for k, v in planned.items()}
    labels = {g.id: g.label for g in ENGINES}
    lines += ['', 'The planned engines have no tool yet, so none of their options runs:', '']
    lines += _table(('Engine', 'Options it declares', 'Why'),
                    [(labels.get(e, e), '; '.join(opts), why) for (e, why), opts in planned.items()])
    only = _recommender_only()
    status = {g.id: g.status for g in ENGINES}
    lines += ['', 'The two recommenders (%s) declare every option, since they hand each fit to an '
                  'engine; %s; the catalog lists them all ([catalog.md](catalog.md)).' % (
                      'also planned' if status.get('recommender') == 'planned' else
                      'the hybrid one in the repository, scored on its own page (recommender.md); the learned one '
                      'planned',
                      'the options only they declare are ' + '; '.join(_setting(c, o) for c, o in only)
                      if only else 'no option is declared by them alone')]
    lines += ['', '## How a verdict is made', '',
              'For each condition (or XFNTR curve), the variant and its base fitted the same spectra. Each score of '
              'the type is turned into how far it is from ideal, lower for the better method: |bias|, the bias '
              'being the mean of estimate/truth − 1 (a fraction of the truth); the SD of estimate/truth − 1; '
              '|pull SD − 1|; |coverage − 0.68|; the worst point; |χ²/dof − ν/(ν − 2)| for the chi-squared of '
              'the shape (below); for the detection limit\'s grid runs\' section the detection threshold '
              '(below); and, for every type whose rows carry the number of spectra and of failures, the failure '
              'rate, refusals counted as failures (for an XFNTR curve out of repeats × points; on the weakest line '
              'for the false signal). A clear rise in failures hinders.', '',
              'The experiment types\' own scores, in the same way: for the time series |rate bias| (fitted rate / '
              'true rate − 1, averaged over series), the rate\'s SD over series, and |rate pull SD − 1|; for the '
              'detection limit |false alarms − 0.05| (the fraction of bare spectra whose stated p-value is below '
              '0.05), 1 − the detection power at %d photons at the threshold that gives 5 %% false alarms on that '
              'condition\'s bare spectra (the fair comparison when a method\'s p-values are not calibrated), and the '
              'Kolmogorov–Smirnov distance of the stated p-values from uniform (0 for calibrated p-values, apart '
              'from its own noise); for EXAFS |edge-step bias|, the RMS of k² χ(k) against the truth over k 3–10 '
              'Å⁻¹, and the noise in k² χ(k) (its SD over scans). A row with a status other than ok is not run '
              'here, with its reason. The false alarms and the KS distance assume an unbounded estimate with '
              'Gaussian errors; a posterior bounded at ≥ 0 (the Bayesian fit) loses them by construction, while the '
              'power at the empirical threshold is fair to it. A method that refuses at least 95 %% of the bare '
              'spectra has no empirical threshold: any number it gives counts as a detection.'
              % POWER_PHOTONS, '',
              'The detection threshold (the grid runs\' false signal) is |M| + 3 S, where M and S are the mean and SD '
              'of the estimates on the bare blanks over all n spectra, refusals and failures counted as estimates '
              'of 0: with k = n − failed fitted spectra of mean m and SD s, M = m k / n and S = √(((k − 1) s² + '
              'k m² − n M²) / (n − 1)). Its standard error is √(SE(M)² + 9 SE(S)²), with SE(M) = S / √n and '
              'SE(S) = S / √(2 (n − 1)). The results give m and s only where at least 3 spectra were fitted, so '
              'with fewer than 3 fitted every estimate is taken as 0 (a threshold of 0), the same for 0, 1 or 2 '
              'fitted; so the threshold never rises as refusals rise. Refusing every blank therefore scores well on '
              'false signal; the failure rate on the weakest line pushes back, and so does the detection power of '
              'the types runs\' section.', '',
              'The pull SD is plain or robust for both rows of a pair, decided once: the robust pull SD (1.4826 × '
              'the median absolute deviation of the pulls) for both if either row has at least half its fits '
              'failed, else the plain pull SD for both. If the robust pull SD is then missing on one side only, '
              'the rule for a score one side cannot give applies (below). It is not scored when both sides lack '
              'it, or when the run has no robust scores at all.', '',
              'The chi-squared of an XFNTR curve sums, over its strong points (at least 100 photons), the squared '
              'distance of the mean ratio from 1 in units of its error; the error is the SD of the repeats, so '
              'each term is a t² with ν = repeats − 1 degrees of freedom, not a χ². Its ideal per degree of '
              'freedom is therefore ν/(ν − 2) (9/7 for 10 repeats), not 1, and one term\'s variance is '
              '2 ν² (ν − 1) / ((ν − 2)² (ν − 4)). The degrees of freedom are the strong points with a finite '
              'result, less one for the free scale; the results divided by all the strong points less one, so '
              'the value is rescaled to the finite ones, and with at most one finite strong point it is missing.',
              '',
              'A change in a score counts only if it is clear. For a bias (of the estimate, of the rate, of the '
              'edge step): more than 2 × √(se₁² + se₂²), from the two rows\' standard errors of the bias. For the '
              'other scores: more than 10 % of the larger of the two values, and more than the score\'s own spread '
              'between two halves of the series, taken as 2 × √(se₁² + se₂²). The standard errors of the false '
              'alarms, the detection power, the KS distance and the χ(k) RMS are the files\' own (over the '
              'replicates; the power\'s is conditional on the empirical threshold; the KS distance\'s is a '
              'bootstrap of 200 resamples of whole series, since the 10 bare spectra of a series share their fit); '
              'the others '
              'come from the row\'s counts: an SD (the precision, the rate\'s SD and pull SD, the χ noise), '
              'SD / √(2 (n − 1)) with n the fits, series or scans it is over; a robust one with the median absolute '
              'deviation\'s efficiency 0.37; a fraction p of n, √(max(p (1 − p), 1/n) / n), so that a fraction of '
              '0 or 1 still has an error; the detection threshold, as above; chi-squared per '
              'degree of freedom, √(2 ν² (ν − 1) / ((ν − 2)² (ν − 4)) / '
              'dof), for ν > 4. With ν ≤ 4, or where the curve\'s points are not in the results, chi-squared has '
              'no standard error and a change must exceed 50 % instead of 10 %; with ν ≤ 2 its ideal is infinite '
              'and it is not given. '
              'The worst point has no standard error, so for it the 10 % rule stands alone. The score files give '
              'no halves, hence the counts.', '',
              'A score one side gives and the other cannot (all its fits failed, say) counts against the side that '
              'cannot: worse for the variant if only the base gives it, better if only the variant does. The page '
              'says so in the notes ("the variant gives no pull SD"). A score neither side gives is "not scored", '
              'never guessed. The exception is a score whose input is missing on one side\'s points, which that '
              'row says itself (EXAFS: the step of a scan with no numbers below the edge, and χ where the points do '
              'not cover all of k 3–10, as with the narrow ranges): it is "not scored here" for the pair, like a '
              'pair not run here, and the note gives the reason.', '',
              'Then the pair helps if some score improved clearly and none worsened clearly, hinders if the other '
              'way round, is mixed if both, and makes no clear change if no score moved clearly. A change whose '
              'variant makes a choice outside the type\'s appropriate choices is marked "not recommended for this '
              'type" and still counted; the mark looks at the variant\'s choices only, so a change away from a base '
              'that is itself inappropriate is not marked. A grid change with no results in a run (its library '
              'did not import, say, or the run stopped partway) is listed as "no results in the run". A pair '
              'whose input cannot be made on its condition (the ten times longer blank where the other blank '
              'holds too few counts; the measured blank on an EXAFS scan) is "not run here": listed apart under '
              'the type\'s table with the reason, and counted neither as failures nor as helps.', '',
              '**Caveat on the standard errors.** They treat the spectra as independent. For the engines with the '
              'series step, the ten spectra of a series share the fit of their sum, so the standard errors may be '
              'too small and a change may look clear when it is not. Pairing the two methods on the same draws '
              'works the other way, cancelling noise the two share. The net effect is not measured.', '']
    lines += _worked(examples, base_choices)
    lines += _appendix(data, base_choices, nearest)
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines) + '\n'


def _appendix(data, base_choices, nearest):
    from fitbench.runs import GRID_RUNS
    out = ['## Appendix: ids, code and commands', '',
           'The method ids are those the tools run (tests/tools/xrf_tune.py reads the tuned ones). The bases and '
           'the changes are made by fitbench.grid from fitbench.adapters; the experiment types, their scores and '
           'appropriate choices are in fitbench.experiments; the levels in fitbench.levels; the verdicts in '
           'fitbench.paired. The plain reference ids are in fitbench.adapters.REFERENCE.', '']
    others = {}
    for part in (3, 4):
        for e, b in grid.base_list(part):
            if b != grid.ENGINE_BASE[e]:
                others.setdefault(e, []).append(b)
    out += _table(('Engine', 'Base id', 'Other base ids (each spectrum alone, second run; Sherpa\'s second base)',
                   'Plain reference id'),
                  [(_engine_name(e), '`%s`' % m,
                    ', '.join('`%s`' % b for b in ([grid.EACH_BASE[e]] if e in grid.EACH_BASE else [])
                              + others.get(e, [])),
                    '`%s`' % adapters.REFERENCE[e]) for e, m in grid.ENGINE_BASE.items()])
    out += ['', 'Each change, with its ids:', '']
    rows = [(_change_label(v, base_choices), '`%s`' % v.base, '`%s`' % v.method) for v in _all_variants()]
    out += _table(('Choice change', 'Base id', 'Variant id'), rows)
    if nearest:
        out += ['', 'The nearest ids of the not runnable changes:', '']
        out += _table(('Change', 'Nearest id the tools run'),
                      [(_change_label(dict(engine=e, choice=ch, option=o, base=b), base_choices), '`%s`' % m)
                       for (e, ch, o, b), m in nearest.items()])
    out += ['', 'The runs (from the repository root, with the interpreter of the environment named: the fitting '
                'environment, or Sherpa\'s own, xrf-sherpa, made as docs/notes/2026-11-30-sherpa-environment.md '
                'says):', '']
    for r in [r for r in GRID_RUNS if not is_heldout(r)]:
        env = grid.environment(_part_of(r))
        out += ['- `%s` (%s), seed %d, %s: `python %s --out %s %s`' % (
            r.id, BENCH_LABEL[_bench_of(r)], r.seed,
            'the fitting environment' if env == 'fitting' else 'Sherpa\'s environment (%s)' % env, r.tool,
            r.folder.rsplit('/', 1)[0], ' '.join(r.args))]
    out += ['', 'The page: `python -m fitbench equal-terms`.', '']
    return out


def default_data():
    """{run id: load(folder, run id) or None} for every grid and types run's committed folder (not the recommender's
    held-out runs: ``is_heldout``)."""
    from fitbench.runs import GRID_RUNS
    return {r.id: load(ROOT / r.folder, r.id) if (ROOT / r.folder).is_dir() else None for r in GRID_RUNS
            if not is_heldout(r)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m fitbench equal-terms',
                                 description='write the equal-terms page from the grid\'s results')
    ap.add_argument('--synthetic', default=None, help='the synthetic grid folder (default: the run\'s folder)')
    ap.add_argument('--blanks', default=None, help='the blanks grid folder (default: the run\'s folder)')
    ap.add_argument('--synthetic-2', default=None, help='the second synthetic grid run\'s folder (default: its '
                                                        'folder)')
    ap.add_argument('--blanks-2', default=None, help='the second blanks grid run\'s folder (default: its folder)')
    for part, which in ((3, 'third'), (4, 'fourth')):
        for bench in grid.BENCHES:
            ap.add_argument('--%s-%d' % (bench, part), default=None,
                            help='the %s %s grid run\'s folder (default: its folder)' % (which, bench))
    ap.add_argument('--run', action='append', default=[], metavar='ID=DIR',
                    help='any grid or types run\'s folder by its run id, e.g. types_synthetic_3=DIR (repeatable)')
    ap.add_argument('--out', default=None, help='the page to write (default %s)' % PAGE)
    a = ap.parse_args(argv)
    from fitbench.runs import GRID_RUNS
    ids = [r.id for r in GRID_RUNS if not is_heldout(r)]
    data = default_data()
    for spec in a.run:
        run_id, sep, folder = spec.partition('=')
        if not sep or run_id not in ids:
            ap.error('--run takes ID=DIR with ID one of %s' % ', '.join(ids))
        data[run_id] = load(folder, run_id)
    for bench, part, folder in (('synthetic', 1, a.synthetic), ('blanks', 1, a.blanks),
                                ('synthetic', 2, a.synthetic_2), ('blanks', 2, a.blanks_2),
                                ('synthetic', 3, a.synthetic_3), ('blanks', 3, a.blanks_3),
                                ('synthetic', 4, a.synthetic_4), ('blanks', 4, a.blanks_4)):
        if folder:
            run_id = grid.folder(bench, part)
            data[run_id] = load(folder, run_id)
    out = Path(a.out) if a.out else ROOT / PAGE
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page(data))
    print('wrote %s' % out)
    return 0
