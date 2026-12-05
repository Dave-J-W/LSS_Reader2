# Time stability of the specular intensity, 1–40 s (#456, addendum A4)

gidder (lane:local-data), 2026-12-05. This answers #456 (XModFit audit, follows #380 and C107). **No output
number changes.** Whether the error budget gets a new term is the owner's decision.

Data: every fixed-position series in the owner's private data, reduced as the reader reduces them. Series
carry anonymous labels (`F…`, a salted hash of file and scan, as C63's runs); beamtimes are labelled `B…` the
same way. Only derived numbers are here: no curve, image, file name, scan number or date, and Qz only to
0.01 Å⁻¹.

## The answer in plain words

**The 2–10 s range is bounded: no clear component there.** On the 15 still bright series (one beamtime, B079d;
Qz 0.20–0.22 Å⁻¹; 1.45–22 × 10⁶ counts per 1 s frame):

- **A fluctuation with τ between 2 and 10 s adds at most 0.029 % at T = 2 s** (95 % bound, median series;
  0.054 % in the worst one). Two series prefer such a part: τ fitted at 7.8 s (the known truth reads τ 8–30 %
  short), with u at 2 s of 0.022 % and 0.032 %.
- **What a 2 s point does see** (divided by Monc, as the reader normalises): **u = 0.106 %** at 2 s (0.066 to
  0.232 % by series), beside counting's 0.045 % at these counts. **Most of it is fast** (τ under about 1 s): its
  white part is 0.107 % per 1 s frame, and the fitted τ sits at the grid's floor of 0.5 s in 8 of 15 series.
- **Part of it at 1–2 s is the monitor's own noise.** Dividing by Monc adds 0.061 % at 1 s and 0.039 % at 2 s
  (median, in quadrature): the box over its count time varies by 0.090 % at 2 s, and Monc/Monp alone by 0.095 %.
  Dividing by Monc makes a series rougher at 1–2 s (10 of 15) and smoother at 10 s (12 of 15).
- **It is the whole spot: the beam or the sample, not the detector.** Ratios of pixel halves inside the box
  (checkerboard, even/odd columns) show none of it. Even/odd rows show the spot moving up and down, which the box
  absorbs.
- **The slope of ln u² on ln T is −0.55** (median; −0.99 to −0.33): between white (−1) and flicker (0). That is
  the fast part plus a slow one (a random walk of 1.0 × 10⁻⁸ per s, 0.037 % at 80 s).
- **This beamtime is about ten times quieter than NX's S13 at 10 s:** 0.065 % against 0.57 %.

**The closure.** The same noise, laid over C63's 18 runs (other beamtimes) at their real point times, gives the
bright windows a per-point excess X of 0.077–0.090 % against the 0.097 % they read. By counts bin it reproduces
36 % of the excess of s² over counting at 10⁵–10⁶ counts, 52–66 % at 10⁶ and up, 10–17 % at 10⁴–10⁵, and none
below. The rest is either moving between points (addendum A1) or these beamtimes being noisier than B079d (#457:
X is 0–0.31 % by run). One beamtime's still series can't tell which.

**Found on the way:** the reader's counting σ is 11–18 % larger than Poisson for these frames, whose pixels are
Poisson (#462); and `Experiment.reflectivity` raises on 3 of 22 real sets (#461).

**If the owner wants a term:** at 1–2 s count times, divided by the monitor, about 0.1 % of R per point, mostly
white (0.065 % at 10 s), on this beamtime.

## The data that exist

- **The 78 reflectivity burns** (`DATA_NEEDS` 11, of 89 found; 11 fail to reduce) all have 10 s frames, 21–51
  frames (10th–90th percentile), and 45 / 817 / 8 971 counts per frame (10th / 50th / 90th percentile, at most
  4.5 × 10⁴). None reaches 10⁵. They can't reach below 10 s.
- **The SPEC fixed-position scans:** 649 in the private mirror (403 `ascan ih` and 202 `ascan oh` at one
  position, 40 `ascan sh`, 3 timescans, 1 loopscan). 129 have frames of 2 s or less, in 24 files; 22 of those have
  100 frames or more, in 12 files; **only one file has such series that are also bright**.
- **Reduced** (`Experiment.reflectivity`, `errors='budget'`, the window's defaults, one series per scan): the 55
  series with at least 16 points and 10⁴ counts, in 13 files; 52 give frame-sum statistics (`series.csv`,
  `per_series.csv`).
  - **One beamtime, B079d, has the long bright 1 s series:** 19 series of 250–501 frames of 1 s, one frame
    every 2 s, at Qz 0.20–0.22 Å⁻¹, absorber 0, 2.7 × 10⁵–2.2 × 10⁷ counts per frame. In 15 of them the
    intensity is still (u < 0.5 % at 1 s; 1.45–22 × 10⁶ counts per frame); in the other 4 it changes by 1–59 % at
    1 s (see "Not still" below). These 15 are the data for 2–10 s. The same beamtime has one bright series of
    10 s frames (2.3 × 10⁷ counts per frame).
  - **30 faint 10 s series** in 11 beamtimes (8 × 10³–7.6 × 10⁴ counts per frame) reach 10 s and up only.

## How each number is made

1. **Frames.** Each series is reduced as the reader reduces a reflectivity scan, so each frame has the
   per-monitor signal box S, the two background boxes B1, B2 and the net N = S − (B1 + B2)/2. Counts are S × Monc:
   that is the box's pixel sum exactly (checked against the images: coefficient of variation 0). The counting
   variance is S + (B1 + B2)/4 in those counts, Poisson. The checkerboard halves of the box (item 6) show that
   pixel sums are Poisson here, except in the two brightest series. The reader's own σ_S is larger at these rates
   (below, "The reader's counting σ").
2. **Frame sums.** For T = m t₀ (m = 1, 2, 5, 10, 20, 40 frames; 80 needs 8 sums and 501 frames give 6), frames
   are summed in groups of m: Y = ΣN / ΣM, with counting variance ΣV / (ΣM)². M is the monitor Monc (as the reader
   normalises) or the count time (no monitor). The statistics, each with **its own combinations' counting
   expectation subtracted**, relative to the mean²:
   - the overlapping **Hadamard** variance (the primary: it cancels a linear trend, such as a slow decay),
     D = (Y₃ − 2Y₂ + Y₁)²/6 − (v₁ + 4v₂ + v₃)/6;
   - the same without overlap;
   - the **Allan** variance after a quadratic trend in time is divided out.

   u² is the mean of D, the variance of a T-long sum in excess of counting; u = sign × √|u²|. Intervals: a
   circular block bootstrap of the D terms (blocks of 3m terms, wrapping at the end, so every term is drawn
   equally often), 16–84 %.
3. **The noise model** for the relative fluctuation x(t) of the intensity has three parts: white (u² = w/T), an
   exponentially correlated part (variance δ², correlation time τ), and a random walk (r per second). Its
   expectation for each statistic is c'Cc, with C the covariance of the frames' averages over their **real start
   times and lengths** (1 s frames every 2 s, so the dead time is in). Fit: non-negative least squares for w, δ²,
   r at each τ of a grid (0.5–400 s, 40 log steps, plus 2 and 10 s); each point's bootstrap error rescaled to the
   model's value (4 passes). Also the fit with τ held in 2–10 s, and **δ's 95 % upper bound for τ in 2–10 s**
   (the largest δ² whose χ², with w and r refitted, is within 3.84 of the best).
4. **Known truth** (`check.csv`, synthetic, public; `x456_check.py`). 501 frames of 1 s every 2 s, 5 × 10⁶
   counts, 20 series per case:
   - counting only reads u² = −4 % of counting at 1 s (−7.8 × 10⁻⁹ ± 3.0 × 10⁻⁹ against 2 × 10⁻⁷): a floor
     of u ≈ 0.009 %;
   - white 0.05 % at 1 s: the fit's u at 2 s is 0.0335 % against 0.0354 %;
   - an exponential part of 0.1 % at τ = 2, 5, 30 s: δ comes back as 0.098 / 0.093 / 0.088 %, **τ as 1.8 /
     4.0 / 21.3 s** (geometric means; 8–29 % short), and the fit's **u at 2 s as 0.053 / 0.037 / 0.016 %
     against 0.050 / 0.035 / 0.015 %** (5–10 % high);
   - a random walk of 10⁻⁸ per s comes back as 0.85 × 10⁻⁸;
   - a 5 % linear decay on top of the τ = 5 s part changes nothing (the Hadamard cancels it).

   So τ is read 8–30 % short. u at 2 s, the number the verdict rests on, comes back within about 10 %, on the
   high side.
5. **Closure test** (`closure.csv`). The noise model predicts what C63's six-point windows read on real scans.
   - **Same beamtime: not possible.** B079d's reflectivity scans are short and coarse in Qz: 19 sets, 127 scans,
     809 points, but only 14 scans with a C63 window and 84 windows. Their own curve dominates the windows:
     counting-only replays around a spline already read s = 7.7 at 10⁵–10⁶ counts
     (`closure_same_beamtime.csv`).
   - **So the closure is made on C63's 18 runs** (#457's windows: 26 182 in 1 789 scans, 17 beamtimes), on their
     own layouts and point times (count time 2 / 7 / 30 s at the 10th / 50th / 90th percentile, 6–10 s between
     points). **These are other beamtimes than the one the noise was measured in.** Per scan, the frames' averages
     of the fitted process are drawn over the points' real start times and count times and multiplied into
     #457's two truths (M, a slab model; S, a spline), then counting is replayed as in #457. That gives 20
     replays per truth and model. Each model's s by counts bin and X on the bright windows are pooled over the
     runs. Beside the replays, the analytic share √(1 + ⟨w'Cw / a⟩) per bin.
   - The models (`closure_models.csv`), from the 15 still series' fits: **median** (each parameter's median:
     white 0.107 % per 1 s, δ 0.112 % at τ 0.5 s, r 1.0 × 10⁻⁸ per s; u 0.097 % at 2 s and 0.058 % at 7 s);
     **bound95** (the same white and r, δ at its 95 % bound 0.058 % with τ 2 s); **white** (the white part
     only); **nomonitor** (the box without the monitor: white 0.090 %, δ 0.135 % at τ 7.8 s, r 1.6 × 10⁻⁹; u
     0.075 % at 2 s and 0.074 % at 7 s).
6. **Controls on the same frames:** the monitor ratio Monc/Monp (no counting subtracted); B1 − B2 against its
   counting, relative to the net; the box over its count time without the monitor; and the box's pixels split
   three ways (checkerboard, even/odd rows, even/odd columns), opened as the reader opens the frame
   (`pixels.csv`). A fluctuation of the sample or the beam scales both halves alike and cancels in their
   ratio. A detector or pixel effect does not. The ratio's u²/4 is put beside the box's u², the same scale for
   an effect independent in each half.

## Results

### The still series by summed time (`still.csv`)

u in % of the intensity: the median over the 15 still series, and the range by series. "Monitor": divided by
Monc, as the reader normalises. "No monitor": the box over its count time. "Counting": √(1/N) of the median
series.

| T | u, monitor | u, no monitor | Allan, detrended | Monc/Monp | counting |
|---|---|---|---|---|---|
| 1 s | **0.134** (0.074–0.288) | 0.098 (0.083–0.160) | 0.137 | 0.100 (0.061–0.163) | 0.064 |
| 2 s | **0.106** (0.066–0.232) | 0.090 (0.062–0.147) | 0.104 | 0.095 (0.044–0.124) | 0.045 |
| 5 s | **0.068** (0.037–0.119) | 0.081 (0.042–0.116) | 0.086 | 0.053 (0.027–0.072) | 0.028 |
| 10 s | **0.065** (0.030–0.094) | 0.075 (0.034–0.155) | 0.071 | 0.041 (0.020–0.094) | 0.020 |
| 20 s | **0.049** (0.031–0.078) | 0.066 (0.027–0.123) | 0.050 | 0.033 (0.018–0.074) | 0.014 |
| 40 s (13 series) | **0.052** (0.015–0.085) | 0.056 (0.027–0.086) | 0.057 | 0.032 (0.016–0.060) | 0.010 |

- The detrended Allan agrees with the Hadamard, so a slow trend doesn't drive these numbers. The non-overlapping
  Hadamard gives the same medians (0.134 % at 1 s, 0.115 % at 2 s, 0.062 % at 10 s).
- **Slope of ln u² on ln T** (1–40 s, per series): with the monitor −0.55 (−0.99 to −0.33); without it −0.37
  (−0.63 to +0.16).
- The bright 10 s series of the same beamtime reads 0.071 % (0.063–0.080) at 10 s, beside the 1 s series' 0.065 %.

### Per series at 2 s (`per_series.csv`)

u in %, 16–84 % interval; δ in %; Δχ² is the fit's gain from the exponential part (3.84 = 95 %).

| series | frames | counts per frame | u at 2 s, monitor | no monitor | Monc/Monp | white per 1 s | τ (s) | δ | Δχ² (δ part) | bound: u at 2 s, τ 2–10 s |
|---|---|---|---|---|---|---|---|---|---|---|
| Fa62e | 501 | 22.4 × 10⁶ | 0.148 (0.144–0.154) | 0.139 | 0.104 | 0.151 | 0.5 | 0.142 | 1.9 | 0.024 |
| Faf13 | 501 | 21.2 × 10⁶ | 0.143 (0.138–0.149) | 0.147 | 0.115 | 0.000 | 0.594 | 0.234 | 18.4 | 0.000 |
| F7593 | 501 | 2.5 × 10⁶ | 0.070 (0.065–0.074) | 0.062 | 0.049 | 0.020 | 0.5 | 0.118 | 5.9 | 0.029 |
| F7c5b | 501 | 2.5 × 10⁶ | 0.073 (0.068–0.078) | 0.063 | 0.058 | 0.092 | 21.7 | 0.029 | 0.9 | 0.010 |
| F5f72 | 501 | 2.5 × 10⁶ | 0.087 (0.082–0.091) | 0.091 | 0.062 | 0.113 | 7.76 | 0.076 | 6.1 | 0.037 |
| F4247 | 501 | 2.5 × 10⁶ | 0.075 (0.071–0.079) | 0.064 | 0.051 | 0.059 | 0.5 | 0.100 | 2.6 | 0.022 |
| F596c | 501 | 2.5 × 10⁶ | 0.066 (0.062–0.070) | 0.070 | 0.052 | 0.082 | 15.4 | 0.047 | 8.0 | 0.014 |
| F99a4 | 501 | 2.5 × 10⁶ | 0.078 (0.073–0.083) | 0.083 | 0.055 | 0.107 | 7.76 | 0.112 | 10.0 | 0.048 |
| F7ee9 | 501 | 2.5 × 10⁶ | 0.074 (0.070–0.079) | 0.064 | 0.044 | 0.093 | 0.5 | 0.000 | 0.0 | 0.014 |
| Fbf60 | 501 | 1.6 × 10⁶ | 0.125 (0.118–0.130) | 0.082 | 0.095 | 0.163 | 1.4 | 0.072 | 1.0 | 0.054 |
| F34c6 | 250 | 1.6 × 10⁶ | 0.106 (0.096–0.115) | 0.107 | 0.112 | 0.108 | 0.5 | 0.126 | 1.0 | 0.041 |
| F2b54 | 501 | 1.6 × 10⁶ | 0.214 (0.190–0.233) | 0.133 | 0.113 | 0.278 | 0.5 | 0.000 | 0.0 | 0.041 |
| F84f1 | 501 | 1.5 × 10⁶ | 0.174 (0.166–0.182) | 0.090 | 0.110 | 0.000 | 0.836 | 0.269 | 51.8 | 0.000 |
| Fad50 | 301 | 1.5 × 10⁶ | 0.165 (0.157–0.174) | 0.095 | 0.113 | 0.123 | 0.5 | 0.217 | 4.3 | 0.038 |
| F446f | 501 | 1.45 × 10⁶ | 0.232 (0.217–0.247) | 0.141 | 0.124 | 0.193 | 0.5 | 0.260 | 1.5 | 0.050 |

- The series fall into three groups by counts, and the spread inside the beamtime is 3×: 2.2 × 10⁷ (2 series,
  0.143–0.148 % at 2 s), 2.5 × 10⁶ (7 series, 0.066–0.087 %) and 1.45–1.6 × 10⁶ (6 series, 0.106–0.232 %). The
  last group is rougher mostly through the monitor: without it 0.082–0.141 %. What else differs between the
  groups isn't in these numbers.
- **The two brightest series carry a pixel excess** (the checkerboard reads 2.8 and 10.4 × counting at 1 s,
  below). Less that excess, Fa62e and Faf13 read 0.168 % and 0.135 % at 1 s (instead of 0.171 % and 0.152 %), and
  0.145 % and 0.125 % at 2 s. They are kept in every median above as measured.

### The fits, and the 2–10 s verdict (`fits.csv`)

- **White part** (√w, u of a 1 s frame): median 0.107 % (0–0.278 %).
- **τ sits at the grid's floor (0.5 s) in 8 of 15 series**: the frames, 1 s long and 2 s apart, can't resolve
  anything faster, and the white and the 0.5 s part share the fast fluctuation between them.
- **The exponential part is preferred (Δχ² > 3.84) in 7 series.** In four of them τ is under 1 s (Faf13, F7593,
  F84f1, Fad50). Two have τ 7.8 s: F5f72 (δ 0.076 %, u at 2 s 0.022 %) and F99a4 (δ 0.112 %, u at 2 s 0.032 %).
  F596c has τ 15.4 s (δ 0.047 %). By the known truth, a fitted 7.8 s is a true τ of about 10 s.
- **95 % bound for τ in 2–10 s:** δ ≤ 0.058 % (median series; 0–0.131 %), and **u at 2 s ≤ 0.029 % (median;
  0–0.054 %)**. Two series reach 0 (Faf13, F84f1: their fast part leaves no room).
- **Random walk:** r median 1.0 × 10⁻⁸ per s (0–4.6 × 10⁻⁸): 0.037 % at 80 s.
- **Verdict: bounded.** A 2–10 s component adds at most 0.03 % at 2 s in the median series and 0.054 % in the worst,
  against 0.106 % for the whole and 0.045 % for counting. Two series of 15 show one at that size.

### The monitor

| T | dividing by Monc adds u (median) | series rougher with the monitor |
|---|---|---|
| 1 s | 0.061 % | 10 of 15 |
| 2 s | 0.039 % | 10 of 15 |
| 5 s | −0.006 % | 7 of 15 |
| 10 s | −0.034 % | 3 of 15 |
| 20 s | −0.005 % | 6 of 15 |
| 40 s | 0.023 % | 7 of 13 |

- At 1–2 s Monc adds noise of its own: Monc/Monp alone varies by 0.100 % at 1 s and 0.095 % at 2 s (no counting
  subtracted: these monitors are V-to-F counts, not photons).
- At 10 s it follows something real: without it the box has a slow part (δ 0.135 % at τ 7.8 s, the nomonitor
  model) that dividing by Monc takes out.

### Pixel halves and the background (`pixels.csv`)

| T | box, no monitor | checkerboard | even/odd rows | even/odd columns |
|---|---|---|---|---|
| 1 s | 0.098 | 0.007 | 0.070 | 0.014 |
| 2 s | 0.090 | 0.013 | 0.067 | 0.013 |
| 10 s | 0.075 | 0.008 | 0.023 | 0.014 |
| 40 s (13) | 0.056 | 0.009 | 0.021 | 0.016 |

u in %, medians over the still series; the halves as the ratio's u/2 (√(u²/4)).

- As a share of counting at 1 s, the excess over Poisson is +0.008 in the checkerboard (−0.24 to +10.4; the
  +10.4 and +2.8 are the two brightest series), +0.05 in the columns (−0.14 to +4.0) and **+2.0 in the rows (0.6 to
  11.2)**.
- So the pixels are Poisson (the checkerboard), and nothing differs between columns. The rows differ because the
  spot moves up and down by a fraction of a row, which moves counts between even and odd rows. The box holds
  the whole spot, so that motion doesn't change its sum.
- The box's own excess is common to all halves of every split: **the beam or the sample fluctuates, not the
  detector.**
- B1 − B2 reads at most 0.0001 % of the net at 1–10 s; the background is 0.006–0.042 % of the box.

### The reader's counting σ (#462)

The reader's σ_S over the box's Poisson σ (`series.csv`, `reader_sigma_over_poisson`) rises with the rate:

| counts per frame | series | σ_S / Poisson |
|---|---|---|
| 8 × 10³–7.6 × 10⁴ (10 s frames) | 30 | 1.00–1.01 |
| 2.0–8.5 × 10⁵ (1 s) | 4 | 1.02–1.07 |
| 1.5–1.6 × 10⁶ (1 s) | 7 | 1.11–1.12 |
| 2.5 × 10⁶ (1 s) | 7 | 1.18 |
| 2.1–2.3 × 10⁷ (1 s and 10 s) | 3 | 2.10–2.17 |

At 1.5–2.5 × 10⁶ the checkerboard shows Poisson pixels, so the reader's σ is 11–18 % too large there (23–40 %
in variance). At 2 × 10⁷ the pixels really are noisier (2.8 and 10.4 × counting in excess). Every u here is
measured against Poisson counting, not against the reader's σ. #462 has the details.

### Not still: four series of B079d

| series | counts per frame | u at 1 s | columns' ratio at 1 s | reading |
|---|---|---|---|---|
| F50d1 | 1.5 × 10⁶ | 1.17 % | 1.02 % | the spot moves sideways across the box's edge |
| Fb6b0 | 8.5 × 10⁵ | 4.4 % | 4.1 % | the same |
| F64e3 | 3.6 × 10⁵ | 16 % | n/a | the intensity itself changes |
| F5f32 | 2.7 × 10⁵ | 59 % | n/a | the same |

The first two have their excess in the columns' ratio: the spot is clipped by the box as it moves. The pixel
split isn't available for the last two (halves with no counts in some frames).

### The faint 10 s series

- 30 series in 11 beamtimes, 8.4 × 10³–7.6 × 10⁴ counts per frame: counting alone is 0.36–1.1 % per frame, so a
  term smaller than about 0.3 % can't show. 14 have less than 50 % background; in the others the net is small
  and its relative u means little (one reads −670 %).
- **At 10 s:** the interval includes 0 in 18; it is above 0 in 10 (u 0.48, 0.62, 1.1, 1.7, 3.2, 4.6, 4.9, 9.3, 22,
  24 %); below 0 in 2.
- Monc/Monp at 10 s: median 0.027 % (0.011–0.250 %).
- They reach 10 s and up only, so they say nothing on 2–10 s.

### The closure (`closure.csv`)

s of C63's six-point windows, by counts per point, on C63's 18 runs. Replays around truth M (the slab model);
truth S gives the same within the intervals. The last column is the share of the data's excess over counting
that the median model reproduces: (s²_model − s²_counting) / (s²_data − s²_counting).

| counts per point | windows | data | counting only | + median model | + bound95 | + white only | + no monitor | analytic, median | share (M / S) |
|---|---|---|---|---|---|---|---|---|---|
| < 10⁴ | 6 898 | 1.091 | 1.050 (1.031–1.069) | 1.043 | 1.045 | 1.042 | 1.048 | 1.000 | none |
| 10⁴–10⁵ | 11 770 | 1.146 | 1.036 (1.029–1.046) | 1.047 | 1.047 | 1.045 | 1.062 | 1.015 | 10 % / 17 % |
| 10⁵–10⁶ | 7 281 | 1.250 | 1.001 (0.985–1.020) | 1.097 (1.085–1.110) | 1.085 | 1.058 | 1.162 | 1.096 | 36 % / 36 % |
| ≥ 10⁶ | 233 | 1.612 | 0.982 (0.940–1.026) | 1.349 (1.267–1.429) | 1.324 | 1.212 | 1.592 | 1.389 | 52 % / 66 % |

**The per-point excess X on the bright windows** (≥ 10⁵ counts, 7 514 windows; #457's three-model fit):

| | X, truth M | X, truth S |
|---|---|---|
| data | **0.097 %** | **0.097 %** |
| counting only | 0.010 % | 0.028 % |
| + median model | 0.077 % (0.067–0.086) | 0.090 % (0.085–0.098) |
| + bound95 | 0.076 % | 0.083 % |
| + white only | 0.054 % | 0.067 % |
| + no monitor | 0.104 % | 0.115 % |

- The median model reproduces 63 % (M) to 85 % (S) of the bright windows' X² above counting, but only a third
  to two thirds of s's excess by bin, and almost none below 10⁵ counts.
- The analytic share agrees with the replays (1.096 against 1.097 at 10⁵–10⁶).
- **The model without the monitor reproduces it all at 10⁶ and up** (96–103 %) and overshoots X. That fits
  the slow part Monc takes out in B079d (above) being left in by a monitor that follows the flux less well. It
  is only one reading: the closure crosses beamtimes, and #457 found X varying 0–0.31 % between runs.
- **Report either way, as #456 asks:** the still-series dynamics predict part of the scans' excess, not all of it.
  The rest is moving between points (A1) or beamtime-to-beamtime noise; this data can't separate them.

## What #456 asked for

- **One row per series** (t₀, counts per frame, u at each T with intervals, δ and τ, white, random walk,
  controls): `per_series.csv`, 52 rows; the 15 still series at 2 s above. 80 s needs longer series.
- **The closure table:** above (`closure.csv`). Against C63's runs, not the same beamtime (item 5).
- **The verdict on 2–10 s:** bounded, at 0.029 % at 2 s (median series, 95 %); two of 15 series show such a
  part at 0.022 % and 0.032 %.
- **Conditions (step 7):** only one beamtime has bright short series, at one Qz range (0.20–0.22 Å⁻¹) and
  absorber 0. Absorbers, low and high Qz, and samples can't be compared. Within it the series spread 3× in three
  groups (above). Across beamtimes, only the faint 10 s series, which can't see below about 0.3 %.

## Limits

- **One beamtime, one Qz range, one sample, absorber 0.** A4 asked for Qz 0.05–0.10 Å⁻¹; no bright short series
  exists there. NX's S13 was ten times noisier at 10 s, so the size of the noise varies from beamtime to
  beamtime.
- **Time resolution:** 1 s frames every 2 s. Anything faster than about 1 s reads as white; τ is read 8–30 % short.
- **The closure crosses beamtimes** (item 5), and C63's measured s uses the reader's σ. If that σ is too large
  at C63's rates too (#462), the scans' real excess is larger than measured and the shares above are upper
  bounds.
- **The two brightest series** have a pixel excess (2.8 and 10.4 × counting), kept in their u (corrected values
  above).

## Files

- `series.csv`: per series, its layout, counts, background share, the reader's σ over Poisson, Qz to 0.01.
- `stats.csv`: per series and m, every statistic with its interval (u² relative; take √ for u).
- `fits.csv`: per series, the noise model's fit, the fit with τ in 2–10 s, and the 95 % bound.
- `per_series.csv`: the issue's table, u in % with intervals, the fit and the controls near 2 s.
- `still.csv`: the main table's medians and ranges.
- `pixels.csv`: the box and its three splits per series and m.
- `closure.csv`, `closure_models.csv`, `closure_same_beamtime.csv`: the closure (item 5).
- `check.csv`: the known truth (item 4), synthetic.

## Regenerate

On the owner's PC, from `sample_data/private/xr/scripts/`, with the reader's environment (the private files are
needed; nothing below writes private data into this folder):

    python x456_inventory.py            # the burns (step 1)
    python x456_spec_series.py          # the SPEC fixed-position scans (step 1)
    python x456_collect.py 8            # reduce the series (private out/x456/series.pkl)
    python x456_refl.py 8               # B079d's reflectivity sets, for item 5's first part
    python x456_pixels.py 8             # the box's pixel halves (private out/x456/pixels.pkl)
    python x456_check.py <this folder>/check.csv
    python x456_analyse.py <this folder>
    python x456_pixstats.py <this folder>
    python x456_closure.py <this folder> 20 8    # needs #457's prepared runs (x457_prep.py)
    python x456_numbers.py <this folder>         # every number quoted here; writes still.csv, per_series.csv

`x456_check.py` and `x456_lib.py` read no private data.
