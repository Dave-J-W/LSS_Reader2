# The detector's width measured from the run (LSS_Reader2 #459)

> Moved from xrf-fitbench at 131d980 by LSS_Reader2 #648 (the fit code and its studies back in the reader). The commands and code paths are the reader's (`fitstudies`, `lss_core.fitcore`, `tests/synthetic`). Issue and pull request numbers without a repository are LSS_Reader2's; the bench's are written "xrf-fitbench #N". Revisions named as the code a run used are xrf-fitbench's unless the page says otherwise.

The owner, 2026-12-04, asked what Fit lines' sum fit is for. The answer: it is not a primary result. It hands each
spectrum the line's shape, and works best as a guard and an error term. The width itself should be measured from
the run. The owner said yes to porting that, then judging again whether the held sum-fit rule (#441, #446; the
sum's own line only where it beats a line at the detector's width by a χ² of 25) is still needed.

Synthetic and public data only. Everything here is remade by (the revisions are the reader's where it holds the
same fit code; see below):

    python -m fitstudies.run_width measure --jobs 8
    python -m fitstudies.run_width run --out RUNS/main --fitcore 60389e1e --width default --jobs 8
    python -m fitstudies.run_width run --out RUNS/main_run --fitcore 60389e1e --width run --jobs 8
    python -m fitstudies.run_width run --out RUNS/rule --fitcore b93c778 --width default --jobs 8
    python -m fitstudies.run_width run --out RUNS/rule_run --fitcore b93c778 --width run --jobs 8
    python -m fitstudies.run_width run --out RUNS/rule_n1174 --fitcore b93c778 --width default --noise 0.1174 --cases model --jobs 8
    python -m fitstudies.run_width figures --runs main=RUNS/main,main_run=RUNS/main_run,rule=RUNS/rule,rule_run=RUNS/rule_run,rule_n1174=RUNS/rule_n1174   # fig1-3

The revisions:

- **main: a429e10**, this branch's fitcore. Later commits change the refusals' words, the recommended path (it
  measures the width once and passes it on) and the tests. Checked: main with the run's width, run again at
  2a0d2de, gives the same readings, errors and fallbacks on all 2760 series. In the reader, `lss_core/fitcore` at
  60389e1e (Fit lines measuring the width from the run, LSS_Reader2 #459) is 2a0d2de's fit code file for file, so
  the commands above take it.
- **the held rule: b93c778**, which is cd87a6d cherry-picked onto a429e10. The rule's code is cd87a6d's. Where
  the two met (a docstring paragraph, the place of `line_delta_chi2`, and the result's dict) both sides were kept.
  It is a local study commit in a detached worktree and is not pushed while the rule is held. No reader commit holds
  its fit code, so the three rule runs (rule, rule_run, rule_n1174) are xrf-fitbench's, made at b93c778, and are not
  remade in the reader: their `--fitcore b93c778` names a revision only that local clone has.
- **rule_n1174**: the held rule with the noise set at 0.1174 keV, the run's median, on the detector-as-model rows
  only. It tests the cause of the rule's cost (Part B).

Each run takes 2 to 9 minutes on 8 processes (rule_n1174 under 2).

## What changed in fitcore

`fluorescence.measure_noise` measures the detector's noise from the elastic (Rayleigh) peak's width on the series'
sum. `fit_line_series` uses it where the beam energy is given and the user has not set the noise
(`width_from_run`, on by default). It then replaces the 0.12 keV default for every detector width Fit lines takes:

- the single spectrum's fixed width;
- the line check;
- the family's lines at the box's edge;
- the escape's fit;
- the fallback;
- the limits.

A test checks that the measured noise reaches each of these. A width fitted on the sum is not changed. Where a
line is read at the measured width, `width_err` carries that width's own error. The result's `noise` says which
noise was used and where it came from: 'run', 'set', 'given' (a `noise_kev` passed in and not replaced) or
'default'. Without a beam energy, with the noise set, or with `width_from_run=False`, nothing changes: a test
compares each such call with origin/main's code, number for number.

The lines asked for and their family's (the family given, or guessed from the first line asked for) are fitted
beside the elastic where they reach its window. A line nearer the beam than 0.75 detector widths stops the
measurement. The fallback's words name the line and its family, say whether the family was guessed, and say what
to do: give the family, or set the noise.

`fit_line_series_recommended` passes the beam energy on. It measures the width once per series and hands it to each
`fit_line_series` call (`measured_noise`); the numbers are the same as each call measuring for itself. Two of its
steps still take the noise as given, not measured: the recogniser's resolution and the detector-width refusal of
p1p2 and p1p2p3. The refusal's words now say so: it takes the detector's width only from a noise the user has set,
and setting it makes every fit take that noise instead of the run's. Both are left for a later change.

The measurement is not used, and says why and what to do, when:

- the elastic's centre ends at the edge of its search (within 0.01 keV of the beam ± 0.15 keV): the energy
  calibration or the beam energy is off;
- its width ends at a bound;
- its width's error cannot be found (the χ² does not rise with the width held 3 % either side);
- its width is measured worse than 5 %, the model does not describe the window (χ²/dof above 30), or the noise
  comes out outside 0.03 to 0.6 keV. The 0.6 keV ceiling acts only above a beam of about 12.4 keV; below it the
  width's bound is reached first;
- too few channels lie about the elastic. Where the energy axis reaches over 100 × the beam, the words say it looks
  like eV.

## Part A: the measurement (fig1)

![fig1](fig1_measurement.png)

The model, over the beam −0.6 to +0.4 keV, by weighted least squares from three starting widths:

- a Gaussian elastic with a low-energy tail;
- a pseudo-Voigt Compton peak, its width the elastic's and a Doppler width in quadrature, with the same tail. Its
  centre is the elastic's times a bounded ratio, so an energy axis that is off moves both peaks together;
- a straight line;
- each line asked for and each line of its family within reach of the window, as a peak of free height at the
  detector's width there.

The width's error comes from the χ² profile at ± 3 % (times √(χ²/dof) where that is above 1), with the 2 % model
spread in quadrature. In fig1 the grey band is that ± 2 %. curve_fit's covariance error is not used:

- On the public blank E10-j the covariance gives 0.067 of the width, 7.3 × the profile's 0.0093. On the other 12
  blanks the two are within 0.7 to 1.6 × of each other (measure_blanks.csv).
- E10-j's profile is steady: held 3, 10 and 20 % off, it gives 0.9, 0.8 and 0.7 % of the width.
- On the synthetic spectra the larger of the two errors would cover the truth in 87 % at every level, against 70
  to 80 % with the profile. That is further from the honest 68 %. So the profile is kept, and E10-j is reported
  with both.

**Public real blanks (13):**

- The default model (noise 0.12 keV) is 0.69 to 1.14 × the elastic width of mca_scatter's full model. The
  measurement is 0.91 to 1.02 × (median 0.98), and all 13 are used.
- The full model is a fit too (3 keV wide, its own Compton profile), not the truth. Against both errors in
  quadrature the two agree within 2σ on 10 of 13. Off by more: E6.1-c −4.5σ, E6.1-b −2.6σ, E10-j −2.3σ (−0.7σ with
  the covariance error).
- The four 6.1 keV blanks read 3 to 9 % below the full model. Their elastic sits 0.04 to 0.05 keV above the stated
  beam (numbers.csv). The synthetic 6.1 keV spectra read 1.1 to 2.3 % wide. The signs are opposite, and this study
  does not explain it. The Compton profile (below) is one candidate; it is not tested on the blanks.

**Synthetic spectra of known width (648):** at 2e4, 2e5 and 2e6 elastic photons the median reads 1.002, 1.001
and 0.998 of the truth.

- Spread (SD): 3.6, 2.3 and 1.9 %.
- The stated error holds the truth in 70, 75 and 80 % of spectra. 68 % is honest; above it, the error errs toward
  too large.
- By beam: 1.1 to 2.3 % wide at 6.1 keV, where the Compton peak sits under the elastic. At 9.2 and 10 keV it reads
  0.5 to 0.7 % narrow. That narrow bias at 10 keV is what costs the held rule about 1 point in Part B where the
  detector is as the model (tested there).
- Used in 190, 213 and 212 of 216 spectra a level. The rest were measured worse than 5 %, or misfit.

**The Compton profile at 6.1 keV** (measure_compton.csv: 16 spectra each, noise 0.12 keV, 2e5 elastic photons):

- At 90° the Compton peak sits 0.07 keV under the elastic. There the reading follows the profile's shape: the
  generator's water shells read 1.042, its hydrogenic profile (FWHM 0.116 keV, 0.19 keV × E/10 keV) 1.111. The
  hydrogenic profile at FWHM 0.19 keV reads 3 to 7 % narrow (the test's notes).
- At 120° (the peak 0.11 keV under) the shells read 1.007 and the hydrogenic 0.937. At 10 keV all four read 0.990
  to 1.014.
- It is not the tail. With no tail drawn the reading is the same (1.05 to 1.07 on five seeds); the tail's decay held
  at 0.6 or 1 keV leaves 1.03 to 1.06. The decay often ends at its 2 keV bound here, and that is not refused: at
  9.2 keV it can sit there and read 0.989.
- The model's Compton peak is a symmetric pseudo-Voigt. 0.07 keV under the elastic, it trades width with the
  elastic one way or the other, by a shape the spectrum does not give. So at 6.1 keV and 90° the measurement can be
  off by several % either way, beyond its stated 2 %. The test pins one such spectrum's reading (1.046) as a
  regression value, not as the truth. No code change: a better profile needs the real one, which these data don't
  give.

**Known lines beside the elastic** (measure_lines.csv; numbers.csv's lines_*):

- Zn Kβ (9.57 keV) under the Compton peak of a 10 keV beam, Zn's K lines from 0 to twice the elastic, 24 spectra a
  level. Fitted as a known line it reads 0.988 to 0.996 in the median (SD at most 0.9 %). Left out of the model it
  reads 0.950 at twice the elastic. With its channels cut out instead, the scatter is two to four times larger.
- Fe Kβ (7.06 keV) under a 7.2 keV beam, 0.8 detector widths from it. Fitted, it reads 0.995 to 1.005 at 90° and
  0.998 to 1.009 at 120°. Left out, it reads 0.950 to 0.956 at 120°.
- La L under a 6.1 keV beam at 90° (#365's case on the public blanks). The family, guessed from La Lα, puts Lβ2
  (5.38 keV) and Lγ1 (5.79 keV) beside the elastic. Every La line is drawn through the generator's response, the
  elastic's tail included; 16 spectra a level.
  - No La drawn: fitted, 1.018; left out, 1.041.
  - La Lα1 at half and twice the elastic: fitted, 0.960 and 0.964 (pulls down to −2.6σ, all within 3σ). Left out,
    1.121 at half (pulls +4.5 to +5.0σ, every check passed) and not used at twice (χ²/dof 30.2).
  - The 4 % narrow reading with La present is Lγ1's, under the Compton peak's low side: Lγ1 alone reads 0.967.
    With the hydrogenic profile, Lγ1 moves the reading the other way. So it comes with the Compton shape above, not
    with the code's handling of the family. The test pins these readings.
- A line at 9.9 keV under a 10 keV beam, nearer than 0.75 detector widths. Asked for, it stops the measurement (0 of
  16 used a level). Left out, the width reads up to 1.13 × and passes every check. That is why such a line stops
  it. Fitted anyway, it reads 0.981 to 1.008 in the median (SD up to 1.9 %), so the 0.75 may be stricter than it
  needs to be.

## Part B: the sum-fit options again (fig2)

![fig2](fig2_options.png)

Fit lines was run on the same series under four codes:

- main and the held rule;
- each with the noise at 0.12 keV, as the reader does today unless the user sets it, or measured from the run.

A fifth column is worked out from the rule's run with the run's width. It is the held study's option 3: where the
rule falls back by its χ² test alone and the sum's fitted line is wider than the detector's width there, each
spectrum's error gets, in quadrature, the distance between the series' two mean readings. The two readings are at
the detector's width and with the sum's own line, both read in the rule's own run and code. No reading moves.

The series:

- synthetic Cu Kα at 8.05 keV on a 10 keV beam's scatter: 200 series of 10 spectra a row. The wide detector is
  1.4 × the model's width at the line; its elastic is 1.36 × the model's;
- the held study's real blanks, the same spectra: 144 series a row. The truth is the line's photons times the
  same kind of fit on a noiseless twin. Where a series falls back, the twin is read at the drawn line's own width:
  the blank's noise and its own Fano factor. So a reading at the true width reads 0.

Median error of the series' mean reading, coverage in brackets, at the two weak levels (600 and 1500 counts; real
blanks 0.1 and 0.3 × their counts):

| case | main, 0.12 keV | main, run | rule, 0.12 keV | rule, run | rule, run, option 3 |
|---|---|---|---|---|---|
| detector as the model | −0.9 / +0.8 % (0.70 / 0.69) | −0.9 / +0.8 % (0.70 / 0.69) | −1.0 / +0.1 % (0.68 / 0.68) | −2.3 / −1.6 % (0.68 / 0.70) | same (0.73 / 0.74) |
| detector 1.4 × the model (elastic 1.36 ×) | −17.4 / +2.6 % (0.64 / 0.72) | −6.6 / +2.6 % (0.71 / 0.72) | **−48.3 / −46.1 %** (0.21 / 0.08) | −1.1 / +0.1 % (0.67 / 0.70) | same (0.75 / 0.79) |
| line alone 1.4 × the detector | −10.6 / −0.5 % (0.69 / 0.71) | −11.2 / −0.5 % (0.68 / 0.71) | **−47.5 / −46.7 %** (0.20 / 0.05) | **−48.4 / −47.6 %** (0.19 / 0.07) | same (0.55 / 0.48) |
| real blanks | +25.9 / +11.4 % (0.41 / 0.35) | +16.3 / +11.8 % (0.41 / 0.33) | +28.0 / +14.5 % (0.41 / 0.34) | +15.6 / +4.7 % (0.43 / 0.40) | same (0.50 / 0.48) |

At 6000 counts, every code is within 1.3 % on the synthetic series. At real-blank lines of 1 and 3 × their counts,
every code is within 5.7 %. fig2's cells give every number with its 95 % interval.

### What the intervals support

Each comparison is a paired bootstrap over the row's series: 2000 resamples, the same series for both codes, 2.5
to 97.5 %. "d" is the difference of |median error| in points (negative: the first code nearer the truth), or of
coverage. A d whose interval holds 0 is within the noise. For the real blanks the resampling was also done by blank
(10 blanks); where that changes a verdict it is said. Every comparison is in bootstrap.csv.

- **The rule without the run's width, against main:**
  - wide detector, 600 and 1500 counts: d +30.9 (+25.8 to +42.3) and +43.5 (+37.0 to +46.1), farther; coverage
    0.21 and 0.08 against 0.64 and 0.72;
  - real blanks at 0.1 × (+28.0 against +25.9 %): d +2.1 (−8.9 to +13.2), within the noise. At 0.3 ×, +3.0 (−0.1
    to +8.2), within. At 1 × (+5.7 against +2.6 %), d +3.1 (+1.4 to +5.0), farther, and coverage 0.33 against 0.40
    (d −0.072, −0.104 to −0.042).
- **The rule with the run's width, against main with it:**
  - wide detector, 600, 1500 and 6000 counts: d −5.4 (−15.1 to +0.6), −2.5 (−8.5 to +1.5) and +0.8 (−0.5 to
    +2.2), all within the noise. At 6000 it reads +1.3 % and the other three codes +0.5 %;
  - real blanks: nearer at 0.3 ×, d −7.1 (−11.1 to −4.0; by blank −11.2 to −1.1). Within the noise at 0.1 ×
    (−0.8, −21.3 to +6.6), 1 × (−2.1, −3.3 to 0.0) and 3 × (−0.5, −0.7 to +0.4);
  - real-blank coverage: higher at 0.3, 1 and 3 ×, d +0.069 (+0.035 to +0.107), +0.052 (+0.022 to +0.086) and
    +0.047 (+0.026 to +0.071), by blank too. The same with no line (−0.002, −0.015 to +0.010) and at 0.1 ×
    (+0.021, −0.008 to +0.051). Every code's real-blank coverage stays at 0.33 to 0.49, far under 0.68;
  - detector as the model: within the noise at 600 and 1500 counts (+1.4, −1.8 to +2.6; +0.8, −0.8 to +2.0), and
    farther at 6000 (+1.0, +0.4 to +1.4);
  - a line 1.4 × the detector, 600 and 1500 counts: d +37.2 (+28.8 to +46.2) and +47.1 (+43.1 to +47.6), farther.
- **The rule with the run's width, against the rule at 0.12 keV:** nearer on the wide detector (d −47.1 and −46.0
  at 600 and 1500) and on the real blanks at 0.1, 0.3 and 1 × (−12.5, −9.7, −5.2; each interval below 0; by
  blank, 0.1 × is within the noise, −23.2 to +4.8). Where
  the detector is as the model it reads −2.3, −1.6 and −1.2 % against −1.0, +0.1 and +0.1 %. The reading moves
  down at every level (signed, −1.3, −2.0 to −0.8; −1.8, −2.2 to −1.5; −1.3, −1.6 to −1.1). Its |error| grows by
  +1.3 (−0.4 to +2.0), +1.5 (+0.6 to +2.2) and +1.1 (+0.7 to +1.4): farther at 1500 and 6000 counts. At 600 the
  rule's reading at 0.12 keV (−1.0 %, −1.9 to +1.1) crosses 0, and the |error| difference is within the noise.
- **Main with the run's width, against main at 0.12 keV:** nearer on the wide detector at 600 counts, d −10.8
  (−16.0 to −2.5), coverage 0.64 to 0.71. Within the noise on the other 12 line rows. That includes the real
  blanks at 0.1 × (+25.9 to +16.3 %: d −9.6, −16.3 to +7.5), and the two cells read before as "a little worse":
  the wide line at 600 counts (+0.6, 0.0 to +3.2) and the real blanks at 0.3 × (+0.4, 0.0 to +4.5). Its
  real-blank coverage at 0.3 × falls by 0.015 (−0.033 to −0.001).

### The rule's cost where the detector is as the model, tested

The run measures the noise at 0.1174 keV (median) where the detector is as the model, against the true 0.12. The
elastic then reads 0.8 % narrow, a little more than Part A's 10 keV medians (0.5 to 0.6 %), and the width at the
line 0.9 % narrow.

With the noise set at 0.1174 keV (rule_n1174), the rule reads −2.3, −1.2 and −1.1 % at 600, 1500 and 6000 counts.
With the run's width it reads −2.3, −1.6 and −1.2 %. At 0.12 keV it reads −1.0, +0.1 and +0.1 %. Here d is the
signed difference of the median errors, as in fig2:

- the noise set at 0.1174 keV, less the run's width: 0.0 (−0.6 to +0.6), +0.4 (+0.1 to +0.9) and 0.0 (−0.2 to
  +0.3) points;
- the noise set at 0.1174 keV, less 0.12 keV: −1.3 (−1.4 to −1.3), −1.4 (−1.4 to −1.3) and −1.2 (−1.3 to −1.2).

So the narrow measured width is the cause.

### The errors on strong lines, and option 3

- **The rule with the run's width already overstates the error on strong lines, before option 3.** At 6000 counts
  it covers 0.816 (detector as the model) and 0.780 (wide detector), against main's 0.682 and 0.680: d +0.134
  (+0.110 to +0.157) and +0.100 (+0.055 to +0.146). Option 3 adds about 0.04 more (+0.039 and +0.042).
- The cause is the measured width's own error, `width_err`, in each fallback reading. With the noise set at 0.1174
  keV there is no measurement and no width error. The readings stay the same, and the coverage at 6000 counts is
  0.649 (d −0.167, −0.184 to −0.150).
- **Option 3's test fires about half the time by chance.** Under the rule at the true width (0.12 keV, detector as
  the model), the sum's line reads wider than the detector's in 91, 102 and 106 of 200 χ² fallbacks at 600, 1500
  and 6000 counts. With the run's width it is 101, 121 and 155. Only the excess comes from the measurement reading
  0.9 % narrow.
- **Option 3's cost** is the median ratio of a widened series' σ to its σ without option 3 (options.csv's
  sigma_ratio_widened):
  - detector as the model: 1.15, 1.10 and 1.08 at 600, 1500 and 6000 counts;
  - wide detector: 1.66, 1.39 and 1.12;
  - a line 1.4 × the detector: 2.33 and 4.13 at 600 and 1500 counts (none widened at 6000);
  - real blanks: 1.98, 1.31, 1.22 and 1.09 at 0.1, 0.3, 1 and 3 ×.
- Over all of a row's series (sigma_ratio_all), that median is at most 1.06, except the wide line's 1.76 and 3.92.

### The real blanks' truth

The truth is the noiseless twin read the way each code reads the series: with the sum's free width, or at the
drawn line's own width where the series falls back. Where the rule with the run's width falls back and main does
not (53, 96, 87 and 46 of 144 series at 0.1, 0.3, 1 and 3 ×), the rule's truth is 0.994 to 0.996 of main's in the
median (0.969 to 0.998). Scored against main's truth, the rule with the run's width reads +15.3, +4.4, −0.5 and
+0.1 %, against +15.6, +4.7, +0.4 and +0.1 % with its own. So the truth moves its readings by under 1 point, and
its gain at 0.3 × holds.

On the real blanks the run's width was measured in 143 or 144 of 144 series a row. Their coverage is too small
under every code (0.33 to 0.50 with a line). That is a matter apart, already in the held study: their errors are
about 2 × too small whatever decides the width.

### Time

One process, the machine shared with another job, so take these as rough (numbers.csv):

- over every row, the width from the run takes main from 0.42 to 0.86 s a series (+0.44 s);
- on the synthetic series, from 0.54 to 0.83 s (+0.29 s, 1.5 ×);
- on the real blanks, from 0.08 to 0.95 s (+0.88 s, 13 ×). Their fits are quick, so the measurement is most of
  the time there.

## What it means for the held rule

![fig3](fig3_choice.png)

fig3 is the choice below in plain form: fig2's weak-line cells for today and the three choices, in four
situations, as bars with their 95 % intervals, and what each choice changes in a weak line's number.

**Without the run's width the rule does harm. With it, what the rule is worth depends on how often real weak lines
are wider than the detector. This study does not measure that, so it cannot say whether the rule is worth having.**

- **If such lines are rare:** with the run's width the rule reads the real blanks' weak lines at 0.3 × 7 points
  nearer than main with it, and its real-blank coverage is 0.05 to 0.07 higher at 0.3 to 3 ×. It costs about 1
  point where the detector is as the model (beyond the noise at 6000 counts against main with the run's width).
  Everywhere else the two are within the noise, the wide detector included.
- **If they are common:** on a line 1.4 × the detector's width the rule reads 48 % low, with coverage 0.19 and
  0.07, where main reads −11 % and −0.5 %. That is 37 to 47 points lost. The run's width cannot help: the elastic
  shows the detector, not the line. Once the detector's width is measured from the run, such a line means real
  broadening, such as an unresolved blend.
- Arithmetic on these rows only: 7 points gained at 0.3 × against about 40 lost on a wide line break even when
  about one weak line in seven is that wide. That is not a measured rate, and at the real blanks' other levels the
  rule gains less than 7 points.

What would measure it:

- On real series with strong lines, fit each line's width on the sum, where it is measured to a few %, and compare
  it with the detector's width at the line from the run's elastic (`measure_run_noise` and the Fano factor). Count
  the lines wider beyond both errors, by element and line family.
- For each line the reader is used on, list the lines of other elements, and of its own family not in the model,
  within one detector width (as #365 did for La L). Those are the blends a sum can show as one wide line.

Other points:

- **Without the run's width the rule does harm.** On the wide detector it reads weak lines 48 % and 46 % low,
  with coverage 0.21 and 0.08. On the real blanks it reads 1 × lines farther from the truth than main (+5.7
  against +2.6 %, coverage 0.33 against 0.40); at 0.1 and 0.3 × the two are within the noise. The held study did
  not show this, because its blanks were given each one's own measured noise.
- **Its cost where the detector is as the model is tested:** the run's noise, 0.1174 keV against 0.12, makes the
  width at the line 0.9 % narrow, and the rule with the noise set there reads as it does with the run's width.
- **With the run's width the rule overstates the error on strong lines** (coverage 0.82 and 0.78 at 6000 counts),
  from the measured width's own error. Option 3 adds about 0.04 to that.
- **Option 3 makes a wide line's error more honest without moving a number:** coverage 0.19 / 0.07 to 0.55 /
  0.48, still under 0.68. Its test fires by chance in about half the χ² fallbacks. Where it fires it widens σ by
  1.1 to 1.7 × on the synthetic detectors and 2.3 to 4.1 × on the wide line.
- **The run's width under main** helps the wide detector at 600 counts (−17.4 % to −6.6 %). Every other line row
  is within the noise. It adds 0.3 s to a synthetic series' fit and 0.9 s to a real blank's.
- **The grid of starts (#441) is needed either way.** The held study found it makes Fit lines give the same number
  on every computer; this study does not test that. That study is on the held commit cd87a6d (branch
  claude/gidder-sumfit, not pushed): `git show cd87a6d:docs/studies/sum_fit_choice/summary.md`, and its engine
  `fitstudies/sum_fit_choice.py` there.

The choice is the owner's. Three ways it could go:

1. the rule, the run's width and option 3;
2. the rule and the run's width;
3. main and the run's width, with the grid but without the χ² test.

Until then the rule stays held. The width from the run can land on its own. Under main it helps the wide detector
at 600 counts, reads within the noise of main elsewhere, and adds 0.3 to 0.9 s to a fit.
