# The within-scan excess error: where it stands (from XModJointFit)

Written and kept by the XModJointFit side, 2026-12-07, beside
`docs/DATA_NEEDS_ADDENDUM_XMODJOINTFIT.md`. It edits no other file. It draws together C63, C107, C112
(#457), C113 (#456), #462 and the first findings of #504, with the XModJointFit audit of the NX school
runs (doc 29 there). Every number here is derived; no curve, file name, scan number or day.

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
each other more than counting allows. The reader's default handles it by scaling the counting σ by
1.12 (`lss_core/errors.py`, since 2026-11-28). That is a patch without a mechanism. The work below
tries to replace "1.12 because the data say so" with a description whose source is known. Until the
source is known, the XModJointFit side recommends no fitted term.

## 2. How it is measured, and the method's limits

C63's estimator takes six consecutive points and a set of weights that cancels any polynomial up to
fourth degree, so the curve drops out. The weighted sum, divided by the counting error expected for it,
shows whether the points jitter more than Poisson allows. Two consequences:

- **The blind spot.** Anything all six points share is cancelled with the curve: a slow drift, or an
  offset common to neighbours. C107 made this explicit. So 1.12 is a lower bound on the within-scan
  scatter, and no within-scan statistic can measure the shared part. Only repeat scans can (§7.2).
- **The trap: curve-shape leakage.** Where the curve bends faster than a quartic follows, near a sharp
  minimum, some of the curve leaks into the statistic. The leak is fixed while the counting error
  shrinks, so it looks like an excess that grows with counts. It was checked on the NX layouts (doc 29
  §4.5) and on the private runs (C112 step 3). The bright windows sit on smooth stretches, where the
  leak is negligible (noise-free z² ≈ 0.007). The brightness-dependent excess is real.

## 3. What it looks like: two parts

C112's central result is that the data need both simple pictures at once.

**A modest scale on the counting error.** Even faint points scatter a little more than Poisson allows.
Pooled, s = 1.116. The same estimator on counting-only replays of the same scans reads 1.03–1.05, so the
calibrated counting scale is about 1.07–1.08. The 1.12 default matches the uncalibrated reading (raised
on #457). #462 may explain part of it: the reader's σ is 11–18 % above Poisson for bright PILATUS frames
whose pixels are Poisson. Some of the apparent scale may be the error bar computed slightly wrong, a
bookkeeping matter rather than physics. In the faint points the excess is scale-like: s² above replay is
0.040–0.048, about five times what the bright X predicts there.

**A fraction X of the intensity.** On top of the scale, each point carries a relative fluctuation of
about 0.1 % of R: pooled 0.10 %, 0–0.31 % by run (median 0.13 %), 0.31 % on the NX runs. A relative error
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

## 5. Where it lives: scans and beamtimes, not recorded conditions

High counts reveal the excess; they do not predict which points carry it. Within a scan, the suspects
move together: counts, Qz, position in the scan, count rate and background share (|ρ| 0.71–0.98). Read
within cells that hold each fixed, the bright X is the same everywhere, 0.11–0.14 %. No recorded
condition switches it on.

What changes X is which scan and which beamtime. In about half the runs X varies from scan to scan by
0.1–0.3 %, more than one X per run allows, and the bright windows are heavier-tailed than one Gaussian X
predicts in 10 of 17 runs. Across beamtimes X runs from 0 to 0.31 %. The best reading: the excess is a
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

## 7. The newest piece: run cycles (#504)

- **Every private beamtime is after the December 2025 upgrade.** The 18 beamtimes fall in cycles
  2025-3 (1), 2026-1 (3), 2026-2 (5), 2026-3a (8) and 2026-3b (1). The NX runs (2025-12, 2026-09) are
  after it too. So the 1.12 default, C112 and C113 all describe the upgraded beam, and the upgrade itself
  cannot be tested with any data on hand.
- **B079d differs in setup from every other beamtime:** another energy, another detector arm, the
  monitor at 50–200 nA/V against 5 µA/V. B079d is C113's quiet reference, about 10× quieter than NX S13
  at 10 s. Its quiet cannot be separated from its setup, so the closure test rests on a noise model fitted
  to an unusual case. The unexplained remainder may say less about motion, and more about setup, than
  §6 suggests.

The run cycle, a period of continuous operation in one set of settings, is therefore the natural unit.
#457 showed the excess is carried by beamtime; #504 can test whether beamtimes of one cycle agree. If
they do, the excess is a property of the instrument's configuration, and a term could be set per cycle
with a mechanism attached.

## 8. What this means for an error model

The picture points to

  σ² = (s σ_count)² + (X R)²,

with s the calibrated counting scale (about 1.07–1.08, perhaps nearer 1 once #462 is settled) and X a
per-point relative term set per beamtime or per cycle, not one constant. On the XModJointFit side, a
tentative `point_scatter` term (its spec 31) is the fallback form of the second part, set by hand for
sensitivity tests and never fitted. If the reader keeps exporting σ × 1.12 and X is added on top, part
of the excess is counted twice. So the documented counting scale should be the calibrated one before any
X is layered on. Whether any default changes is the owner's decision.

## 9. What would settle it

Three pieces would close most of the gap. The first needs no beamtime; the other two need about 250–320
frames and one or two repeated scans.

### 9.1 The per-cycle analysis (#504, under way)

Whether beamtimes of one cycle agree in X and s, i.e. whether the instrument's configuration carries the
spread. See #504 for what is asked, including the sample-position and setup filter added there.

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
- u_H ≫ u_S: the sample height matters. The liquid level, the meniscus or the footprint is a candidate,
  and the scans' X should track height in #504.
- u_M ≈ u_S ≈ 0.1 %: motion adds nothing. The remainder is the session's setup or state, and the
  per-cycle analysis has to explain it.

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
- Recurrence at the same Qz: a geometric or extraneous-scatter effect, which the per-setup correlations
  of #504 may then locate.

**Cost.** One scan's time per repeat.

## 10. Pointers

- C63: `docs/studies/excess_scatter/`; C112: `.../per_run/summary.md`; C113:
  `docs/studies/time_stability/summary.md`; C107 under #380.
- The rows: `docs/DATA_NEEDS_ADDENDUM_XMODJOINTFIT.md` (A1–A9), `docs/DATA_NEEDS.md` 15, 33, 34.
- Issues: #375, #380, #456, #457, #462, #504.
- XModJointFit side: doc 29 (the NX audit), doc 23 (the reader audit), doc 30 (data needs), spec 31 (the
  tentative point-scatter term). Available on request.
