# The within-scan excess error: where it stands (from XModJointFit)

Written and kept by the XModJointFit side, beside `docs/DATA_NEEDS_ADDENDUM_XMODJOINTFIT.md`. It edits
no other file. Started 2026-12-07; **revised 2026-12-08** for the owner's new default (#457, 9df4d333),
#462's closure, C130 (#504) and C131 (#507). It draws together C63, C107, C112 (#457), C113 (#456),
C130, C131 and #462, with the XModJointFit audit of the NX school runs (doc 29 there). Every number here is
derived; no curve, file name, scan number or day.

## 1. The frame

In XModJointFit a reflectivity data set enters the likelihood through a full covariance matrix, not a
column of error bars. That matrix is assembled from parts with known sources:

- **counting:** Poisson noise on each box sum, independent from point to point;
- **stitching:** the uncertainty of the scale factors that join absorber settings, shared by every
  point after a join;
- **footprint:** the beam-footprint uncertainty, shared across the low-Qz points;
- **between scans:** the optional term for joins where the sample moved (#375).

Each part has a mechanism, which is the point: with the covariance right, χ² means something and the
parameter intervals can be trusted.

The excess error is what is left. C63 found that within one scan, neighbouring points scatter about
each other more than counting allows. From 2026-11-28 the reader's default scaled the counting σ by 1.12.
**Since 2026-12-08** (the owner's ruling on #457, `lss_core/errors.py` 9df4d333) the default is the
counting part × 1.08 plus X = 0.135 % of each point's net, independent between points (§8). That
describes the excess's form and size as measured. It is still not a mechanism: the owner's words are
"it's not resolved". The work below tries to find the source. Until it is known, the XModJointFit side
recommends no fitted term of its own.

## 2. How it is measured, and the method's limits

C63's estimator takes six consecutive points and a set of weights that cancels any polynomial up to
fourth degree, so the curve drops out. The weighted sum, divided by the counting error expected for it,
shows whether the points jitter more than Poisson allows. Two consequences:

- **The blind spot.** Anything all six points share is cancelled with the curve: a slow drift, or an
  offset common to neighbours. C107 made this explicit. So 1.12 is a lower bound on the within-scan
  scatter, and no within-scan statistic can measure the shared part. Only repeat scans can (§9.3).
- **The trap: curve-shape leakage.** Where the curve bends faster than a quartic follows, near a sharp
  minimum, some of the curve leaks into the statistic. The leak is fixed while the counting error
  shrinks, so it looks like an excess that grows with counts. It was checked on the NX layouts (doc 29
  §4.5) and on the private runs (C112 step 3). The bright windows sit on smooth stretches, where the
  leak is negligible (noise-free z² ≈ 0.007). The brightness-dependent excess is real.

## 3. What it looks like: two parts

C112's central result is that the data need both simple pictures at once.

**A modest scale on the counting error.** Even faint points scatter a little more than Poisson allows.
Pooled, s = 1.116. The same estimator on counting-only replays of the same scans reads 1.031 (slab truth
M) or 1.046 (spline truth S). So the calibrated counting scale is 1.082 (M) or 1.067 (S) as a ratio,
with intervals of about ±0.01–0.015 (C130 `counting_scale.csv`). C63's 1.12 was never read against
replays: it is the uncalibrated reading, as raised on #457. By cycle the calibrated scale is 0.95–1.10.

The scale is not bookkeeping. #462 found that the reader's box σ is exactly Poisson. The apparent 11–18 %
excess of σ on bright PILATUS frames was the budget's monitor term (0.04 % per frame), and the brightest
series held unflagged full counters, now flagged and left out. So the stated σ carries no hidden scale,
and X added on top counts nothing twice.

In the faint points the excess is scale-like: s² above replay is 0.040–0.048, about five times what the
bright X predicts there. C131 has one lead on it (§4).

**A fraction X of the intensity.** On top of the scale, each point carries a relative fluctuation of
about 0.1 % of R: pooled 0.10 %, 0–0.47 % by beamtime (median of 17 beamtimes 0.135 %), 0.31 % on the NX
runs. A relative error
hides under the percent-level counting error of faint points and dominates the sub-0.1 % counting error of
bright ones. So data over replay climbs with counts: 1.04, 1.09, 1.24, 1.60 in the bins < 10⁴, 10⁴–10⁵,
10⁵–10⁶ and ≥ 10⁶ counts per point. A scale on σ cannot do that; a fixed fraction of R does. The bright
points are the low-Qz stretch that pins densities and roughnesses, so too-small error bars there make
them dominate a fit with false confidence.

**Wild windows.** About 1.6 % of windows lie beyond 5σ, some beyond 100σ, at every count level. They are
a separate population (C63's outlier part), not part of X.

## 4. What it is not

On the NX data: not the detector's pixel statistics or flat field (also #380); not the box size or the
background boxes; not wild points; not spot motion or angle jitter (the centroid moves about 0.004 px
between points, and regressing on it removes nothing); not the curve's shape. The monitor normalisation
adds about 0.13 % per point, a minor part. C113 adds that the fast fixed-position fluctuation is not in
the detector: pixel halves within the box (checkerboard, columns) show none of it. Whatever fluctuates is
in the beam or the sample.

**Not the sample height or the footprint (C131, #507).** The SPEC headers record Sample_H, Sample_X,
tilt and the S1 and S4 gaps at each scan's start, and the users' height scans give each alignment. Within
the one setup with enough beamtimes, X per scan tracks none of these, once the counts and the Qz range are
held: not the time since alignment (raw ρ 0.219, held 0.027), not the S1 gap (raw 0.202, held −0.018),
not the change of centre at the last alignment, not Sample_X (the meniscus proxy). None of 20 held tests
reaches p 0.05. The footprint plateau below Qc does not track X either (ρ 0.028). The route through the
liquid level, the footprint and the meniscus is set aside for X.

**One lead for the faint scale: the setup.** The headers separate three setups by stage: U1 (Sample_H,
14 beamtimes), U2 (Sample_H with compound-lens motors listed, 1 beamtime, 2025-3) and U3 (an_Sam_H,
2 beamtimes). The trough or cell type is not recorded. The faint s over replay is lower in U2 and U3
(0.81–0.91) than in 13 of U1's 14 beamtimes (median 1.04): p 0.021 pooled, but 0.100 within cycles, where
0.050 is the best possible with these numbers. The test was chosen after looking. X shows nothing by
setup (p 0.300). This fits extraneous background that depends on the configuration, but it is a lead,
not a finding.

**U3 is the Anorad setup (2026-12-09, #457).** Read from the position grid of the motor the height scans
drive, the Anorad stage was in use in 2 of the 18 beamtimes, exactly U3's two (B095e, Bbe45;
`docs/notes/2026-12-09-anorad-flag.md`, `docs/notes/2026-12-09-anorad-by-position-grid.md`). The user tells us
that with the Anorad on, the beam is steered by one of the two mirrors of the harmonic-rejection pair. Which
mirror is not recorded. So U3 differs from U1 in two ways at once:
- **the stage:** its mechanics and vibration;
- **the optics:** a beam with extra harmonic rejection, and perhaps less stray light.

Two beamtimes can't separate these. The direction fits a cleaner beam: C131 reads U1 as carrying extra
faint scatter, rather than U3 carrying less. But U2 is as low as U3 without the Anorad or the mirror, so
the mirror can't account for the whole lead.

## 5. Where it lives: scans and beamtimes, not recorded conditions

High counts reveal the excess; they do not predict which points carry it. Within a scan, the suspects
move together: counts, Qz, position in the scan, count rate and background share (|ρ| 0.71–0.98). Read
within cells that hold each fixed, the bright X is the same everywhere, 0.11–0.14 %. No recorded
condition switches it on.

What changes X is which scan and which beamtime. In about half the runs X varies from scan to scan by
0.1–0.3 %, more than one X per run allows, and the bright windows are heavier-tailed than one Gaussian X
predicts in 10 of 17 runs. Across beamtimes X runs from 0 to 0.47 % (C130). The best reading: the excess is a
property of the measurement session, the instrument's state on that day or in that scan, not a
deterministic function of where in the scan a point sits.

## 6. Time scales: fast, and a longer count does not clearly cure it

- **NX 2025-12 S13**, a still series at Qz 0.5 with 10 s frames, caps a frame-level term at about 0.1 %
  (s₆ = 0.78). It drifts by about 0.5 % with τ ≳ 80 s, which the six-point windows cancel. Frame sums to
  80 s show no part falling as 1/√T.
- **At matched counts** (≥ 10⁵), the NX X is 0.35 % at 2 s and 0.30 % [0, 0.38] at 5–7 s. Averaging
  would predict 0.21 %.
- **C113** filled the 2–10 s gap: a part there adds at most 0.029 % at 2 s (95 %). At a fixed position
  the excess is mostly sub-second: 0.106 % at 2 s with the monitor, slope of ln u² on ln T −0.55.
- **C113's closure.** Its fixed-position noise, carried into C63's real scans, reproduces 10–17 %,
  36 % and 52–66 % of the excess at 10⁴–10⁵, 10⁵–10⁶ and ≥ 10⁶ counts. The rest was left to motion
  between points, or to beamtimes noisier than the reference.

## 7. Run cycles and the upgrade (C130, #504)

- **Every private beamtime is after the December 2025 upgrade.** The 18 beamtimes fall in cycles
  2025-3 (1), 2026-1 (3), 2026-2 (5), 2026-3a (8) and 2026-3b (1). The NX runs (2025-12, 2026-09) are
  after it too. So both defaults, C112 and C113 all describe the upgraded beam, and the upgrade itself
  cannot be tested with any data on hand.
- **B079d differs in setup from every other beamtime:** another energy (30 keV), another detector arm, the
  monitor at 50–200 nA/V against 5 µA/V. B079d is C113's quiet reference, about 10× quieter than NX S13
  at 10 s. Its quiet cannot be separated from its setup, so the closure test rests on a noise model fitted
  to an unusual case. The unexplained remainder may say less about motion, and more about setup, than
  §6 suggests.
- **X by cycle (C130):** 0.312 / 0.184 / 0.082 / 0.070 % in 2025-3 / 2026-1 / 2026-2 / 2026-3a.
- **But a cycle's beamtimes do not share one X:** Δln L 51.0 for 13 more parameters, against a null 95 %
  of 13.85. Against cycle labels shuffled among whole beamtimes, the cycles gain only at p 0.02–0.03, and
  what they pick up is three of the first four beamtimes being high (seen after looking). There is no
  steady drift in time (Spearman ρ −0.038).
- **C113's closure explains less of the early cycles' excess:** 0.10 and 0.09 of it at 10⁵–10⁶ counts,
  against 0.43 and 0.29 in the later cycles.

**So the unit these data support is the beamtime, not the cycle.** Something set per beamtime (or per
scan, §5) carries X. It is not the run cycle as such, not the upgrade (no data before it), not the height
or the footprint (§4), and not any recorded condition within a scan (§5). The setup is a lead for the
faint scale only (§4). Its U3 is the Anorad setup, which also brings in the harmonic-rejection mirror.

## 8. The error model, and the new default

The picture is

  σ² = (s σ_count)² + (X R)²,

with s the calibrated counting scale and X a per-point relative term that differs between beamtimes.

**The reader's default since 2026-12-08** (the owner's ruling on #457; 9df4d333): s = 1.08 (truth M,
rounded, the higher of the two calibrations) and X = 0.135 % of each point's net, independent between
points, reflectivity only. 0.135 % is the median of the 17 beamtimes' X, chosen over the pooled 0.10 %,
which is weighted toward the beamtimes with the most windows. Held out by beamtime, the robust pull SDs
by counts per point are:

| counts per point | < 10⁴ | 10⁴–10⁵ | 10⁵–10⁶ | ≥ 10⁶ |
|---|---|---|---|---|
| × 1.08 + 0.135 % (the default) | 0.98 | 0.99 | 0.93 | 0.80 |
| × 1.08 + 0.10 % | 0.98 | 1.01 | 1.00 | 0.95 |
| × 1.12 alone (until 12-08) | 0.95 | 0.99 | 1.08 | 1.32 |

The default is honest to 10⁵ counts and errs high above (by about 7 % and 18 %), the side the owner
prefers. The old default was too small at high counts by up to a third. Its stated caveats: X differs
between beamtimes (0 to 0.47 %); it was measured from Qz 0.04 Å⁻¹ at SNR ≥ 5; offsets shared across a
scan are not in it (§2, §9.3); gross and net were not separated.

**On the XModJointFit side.** Files reduced with the new default already carry X in their error column
and covariance diagonal. XModJointFit's tentative `point_scatter` term (its spec 31) must not be added
on top of them, or X is counted twice. It stays a tool for sensitivity tests on files reduced before
2026-12-08, or with the old error model, and for testing a per-beamtime X in place of the median.

## 9. What would settle it

The default describes the excess; the source is still open. Four pieces remain. The first two need no
new data; the other two need about 250–320 frames and one or two repeated scans.

### 9.1 What sets X per beamtime (done so far: C130, C131)

C130 tested the run cycle and C131 the sample height, the footprint, the slits and the setup by stage;
neither carries X (§4, §7). What is left to look at without beamtime:
- **The setup lead for the faint scale.** More Anorad beamtimes beside non-Anorad ones in the same cycles,
  or another with the lens motors listed, would decide it. To tell the stage from the optics, some should
  have the mirror in with the Anorad off, or the reverse, with the mirror recorded. The trough or cell
  type, if the owner or the users' logs can give it per beamtime, would sharpen it. (#457 is parked.)
- **Harmonic content in the beam (#536, parked 2026-12-09).** A fixed harmonic share only bends the curve
  smoothly, and the six-point estimator cancels that. A share that fluctuates could add to X:
  - the foils pass the harmonic far more easily, so its share grows at the heavily attenuated, bright
    points;
  - the detector and the monitor weigh it differently, so the monitor doesn't cancel it;
  - pitch jitter moves the higher order's narrow rocking curve.

  The tests on data held are X against absorber units at matched counts, the scatter of the overlap steps
  at joins against the absorber difference, X by energy and by `anorad`, and bending of foil attenuation.
  For it: the join step rises +0.24 % ± 0.09 % per absorber unit (`docs/handoff_out/02-answer-report.md`).
  Against it: C113's fixed-position excess is from B079d at 30 keV, whose third order (90 keV) carries
  little flux. At a beamtime, counting with the PILATUS threshold set above the fundamental would read the
  harmonic share directly.
- **Per scan, the heavier tails.** In about half the runs X varies from scan to scan (§5). Whether the
  high-X scans share anything (the sample, the time in the beamtime, the absorber sequence) is not yet
  asked.
- **Before the upgrade.** Every beamtime here is after December 2025. A reflectivity set from before it
  would test whether the upgrade changed X.

### 9.1a Gross against net

The default puts X on each point's net. Whether X belongs to the gross (signal plus background) or the
net was not separated. On low-background points they agree; on high-background points they differ.

### 9.2 Still against moved frames (addendum A1)

**Question.** Does moving the spectrometer between points add error that a still series never sees?
C113's closure leaves a third to nine tenths of the bright excess unexplained by fixed-position noise.
Positioning is the leading candidate, and this is the direct test.

**Choice of point.** The test only works where X is visible above counting: u²N ≫ 1. For u = 0.1 %,
N = 10⁶ counts gives u²N = 1; at 10⁵ counts the counting error (0.32 %) swamps it. So aim for
≥ 10⁶ counts per frame, 10⁵ at the very least. Use 2 s frames, a scan point's counting time, at the same
absorber throughout.

**Two Qz.** One near 0.05 Å⁻¹, where the footprint and the sample height matter most, and one near
0.15 Å⁻¹, past the footprint. If the moved excess differs between them, the motion acts through the
illuminated area or the height, not the angles alone.

**Series.** At each Qz, interleaved in blocks of ten frames, so a slow drift hits all series alike:

| series | before each frame |
|---|---|
| S, still | nothing (repeated `ct`, as S13) |
| M1, one step | drive to the neighbouring scan point and back, with the same motors and the same move sequence as the reflectivity scan, so backlash and settling act as in a scan |
| M2, far | drive several scan points away (about 0.05 Å⁻¹) and back |
| H, height (if the stage allows) | drive the sample height away by about the scan's height tolerance and back, angles untouched |

Order S, M1, S, M2, S, H, … for 30–40 frames per series. Record per frame: the time stamp, the monitor,
every moved motor's readback where SPEC allows, the spot centroid, the box and background sums.

**Analysis.**
- Per series, the frame-level excess u: from the frame-to-frame variance against counting, after a
  slow trend is removed (or Allan/Hadamard at lag 1), and from s₆ under C63's weights, which links it to
  the scans' statistic (s₆² − 1 = u²N).
- The positioning part: u_M² − u_S², with a bootstrap over frames or blocks.
- Regress the moved frames' ln I on each motor's readback error, and on the centroid. A dependence names
  the motor.

**Reading.**
- u_M ≫ u_S and u_M near the scans' X (0.1–0.3 %): the excess is positioning. The readbacks say which
  motor, and the two Qz say whether through the footprint.
- u_H ≫ u_S: the sample height matters on short time scales, even though the scans' X does not track
  the height between alignments (C131). The liquid level's fast motion, not its drift, would be the
  candidate.
- u_M ≈ u_S ≈ 0.1 %: motion adds nothing. The remainder is the beamtime's state, which no recorded
  condition has yet explained (§7, §9.1).

**Cost.** Four series of 30–40 frames at two Qz, about 250–320 frames of 2 s plus the moves: 20–40 minutes.

### 9.3 Back-to-back repeat scans (addendum A2, `DATA_NEEDS` 34)

**Question.** How much of the error do neighbouring points share? Every within-scan estimate, the 1.12
included, is blind to it (C107). And do the large bright windows recur at the same Qz (an effect tied to
the angle or geometry) or not (noise)?

**Protocol.**
- Measure a series as usual, then repeat one or more of its scans at once, on the same Qz grid, absorber
  and counting time, with no realignment between. Better: three in a row (A, B, A′), so a drift can be
  told from a difference between scans.
- At least one pair at high counts on the bright low-Qz stretch, and one through a Kiessig minimum at
  high counts, where curve-shape leakage would show.
- If time allows, one more pair with a height realignment between the two, to measure what a
  realignment changes.

**Analysis.** For each pair, Δᵢ = ln y₁ᵢ − ln y₂ᵢ with variance σ₁ᵢ² + σ₂ᵢ² (relative). The curve cancels
exactly, with no polynomial and no leakage.
- **Total excess per point:** Var Δ over counting, by counts bin. Unlike the six-point estimate, this
  includes the shared part.
- **The shared part:** the autocorrelation of Δ against lag, and a smooth fit to Δ (a level and a slow
  trend). A level is a normalisation or stitching difference between the scans; a trend is a within-scan
  drift.
- **The shared fraction:** the total excess against the six-point estimate on each scan alone. The gap is
  what C63's windows cancel.
- **Recurrence:** the correlation between the two scans' six-point statistics d at the same Qz. If the
  bright outliers recur, the excess is tied to the angle or geometry (parasitic scatter at given angles, a
  shape effect); if not, it is noise.
- With A, B, A′: a drift moves A′ away from A in proportion to time; a difference between scans does not.

**Reading.**
- A large shared part: the six-point windows understate the excess, and the error model needs a
  correlated term (a level or a drift per scan), not only a diagonal X.
- No shared part, and no recurrence: X is white per point, as §8 assumes.
- Recurrence at the same Qz: a geometric or extraneous-scatter effect tied to the angle, which C131's
  between-scan correlations could not see.

**Cost.** One scan's time per repeat.

## 10. Pointers

- C63: `docs/studies/excess_scatter/`; C112: `.../per_run/summary.md`; C113:
  `docs/studies/time_stability/summary.md`; C130: `docs/studies/excess_scatter/by_cycle/summary.md`;
  C131: `docs/studies/excess_scatter/setup_height/summary.md`; C107 under #380.
- The default: `lss_core/errors.py` (`DEFAULT_COUNTING_SCALE`, `DEFAULT_EXCESS_FRACTION`), 9df4d333.
- The rows: `docs/DATA_NEEDS_ADDENDUM_XMODJOINTFIT.md` (A1–A9), `docs/DATA_NEEDS.md` 15, 33, 34.
- Issues: #375, #380, #456, #457 (open), #462, #504, #507.
- XModJointFit side: doc 29 (the NX audit), doc 23 (the reader audit), doc 30 (data needs), spec 31 (the
  tentative point-scatter term). Available on request.
