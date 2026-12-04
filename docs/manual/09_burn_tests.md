# 9. Burn tests

[Contents](README.md) · previous: [Fluorescence](08_fluorescence.md) · next: [Timeline and Compare](10_timeline_compare.md)

A **burn test** asks whether the beam changes the sample. The sample is held at one condition and exposed
again and again: the beamline's standard is `ascan ih a a n t`, a motor scan that does not move, with one
Pilatus frame per point. If the signal drifts, the exposure planned for the measurement may damage the
sample; the burn test says how long, or how much dose, it takes to change it by 5 %.

The reader recognises these scans as burns (red in the scan list). A burn with Det_Th above 2° is analysed
as a **GID burn** (the Bragg peak's intensity, position and width), otherwise as a **reflectivity burn**
(the counted box's intensity).

## Running one

Select the burn scan (**Select All** is ticked by itself) and press **Burn Test** on the Pilatus tab, or
**Burn test** on the GID tab. The burn test has a tab of its own, **Burn test**, after GID. It opens on
its **Trends** page and measures every frame while you watch: the panels appear at once, each frame's
points as its fit comes in, then each quantity's trends, then the full plot with the summary. Changing a
setting while it measures starts it again. The status bar shows how far it is, with **Cancel**.

A **GID burn** needs no button: selecting its frames brings the GID tab to the front
([below](#a-gid-burn-the-gid-tab)) and starts the burn test by itself. The Burn test tab fills in while
the GID tab stays in front. It does not start while another burn test is measuring; press Burn test then.

![A GID burn on the Trends tab](../gui/screens/50_burn_gid_trends_view.png)

A reflectivity burn uses the Reflectivity tab's box settings (Slit, BG Dir, BG Offset).

The frames are fitted on worker processes that start with the program, several at once: long burns of a
few hundred frames run about 3 times faster on 4 CPUs, with the same numbers. **Fits on worker processes**
in File → Preferences → Reduction options turns this off (each process holds about 60–100 MB).

## A GID burn: the GID tab

The **GID** tab (after Pilatus) shows how the burn test reads a static-angle GID scan:

- the first and last frames in Q (Qxy across, Qz up), with the band of Qz summed into each frame's line cut
  shaded;
- under them, both line cuts on one axis (first blue, last orange), each with the burn test's fit (the peak,
  the shoulder and the straight background of the "shoulder separated" reading) and its χ²/dof, the window
  fitted shaded. The images and the cuts share the Qxy axis.

**Changing the band:** type **Qz summed** from and to, or drag across either image; the fits are redone at
once. **From the mean frame** goes back to the burn test's own choice (the rows where the mean frame's
signal is). A band set here is used by the burn test of that scan.

The GID tab measures with the burn test's options (estimator, bad pixels, direct beam), without the second
reading. A reflectivity burn has no line cut to show; each of its frames' values is the counted box's net
intensity.

## What the Trends page shows

- **One panel per quantity:** for a reflectivity burn the intensity; for a GID burn the intensity, the
  position and the FWHM. Each has a right-hand axis in per cent: intensity and FWHM as a percentage of the
  best model's value at the start, the position as its shift in per cent of the FWHM. Grey dashed lines
  mark ± the threshold.
- **Four models**, each a check box: **constant** (no change), **linear** (a steady drift), **exponential**
  (a decay or growth with time constant τ) and **double exp.** (a fast and a slow change). They are compared
  by AICc, Akaike's criterion for small samples: the lowest wins, and a difference below 2 means the data
  cannot tell two models apart. The best model is drawn thick, the others faint.
- **No time constant shorter than three frame spacings.** An exponential or double exponential whose time
  constant is pressed against that bound is still fitted and drawn, but is not taken as the best model, nor
  used for the 5 % time; the summary says so. A faster change rests on one or two frames and fits the noise.
- **"Stable"** when a constant fits as well as a line.
- **The 5 % time:** how long until the intensity or the width changes by the threshold (5 % by default; the
  position by 5 % of the FWHM), given as a 95 % confident lower bound, from the best model that can change.
  It is drawn as a dotted vertical line.
- **The summary** beside the panels: each quantity (Intensity, Position, FWHM) is a bold header in its
  panel's colour, with its verdict, changing or stable, in bold italic under it. Below, in small grey text:
  constant against linear, the best model, each model's ΔAICc and the 5 % time. Then the limit and the
  settings. A quantity with too few usable frames says "no model fitted".
- **A first frame far from the next ones:** when the first frame's intensity or FWHM is more than 5 σ and
  more than 20 % from the median of the next three, it is ringed in black, and the result's notes give the
  linear change with that frame and without it. The frame is kept, though one such frame can flatten the
  line; check it before trusting a "stable".

## Settings

| Setting | Default | What it does |
|---|---|---|
| Estimator (GID) | shoulder separated | How each frame's peak is measured. **shoulder separated** (`separated`): a broad shoulder under the peak is fitted apart and the peak measured alone; with no shoulder found it is the stretched reading. **shoulder stretched with the peak** (`stretched`): the mean frame is the peak's shape, and each frame is fitted as that shape scaled, shifted and stretched; a broadening peak can hide a fade. **moments**: the old sum, centroid and r.m.s. width; a steady shoulder under the peak dilutes its shift. **fit**: one peak of the cut fit options' shape |
| Errors | auto | **scatter**: the errors scaled to the frames' own scatter (for GID); **counting**: the errors as computed (for reflectivity); auto picks by kind |
| Time | clock | Wall time from the first exposure (the shutter closes between exposures), or **exposure**, the counting time accumulated |
| Change | 5.0 % | The change that matters |
| Position in limit | off | Let the position's change set the limit too. Off, it is shown but not counted: whether a shift matters is your judgment |
| Auto peak (GID) | on | The strongest peak of the mean frame, 3 FWHM either side; off, the Qxy range typed beside it |
| Rows from frame (GID) | on | Sum only the detector rows where the mean frame has its signal (the strongest peak's columns, the rows above 10 % of its maximum, 2 rows either side). The rows found are shown beside it; off, type first:last (empty: all rows) |

**Analyse** measures every frame and fits again.

**Two readings of a GID burn.** The two shoulder readings are both measured: the one chosen and the other
beside it. The summary lists the other's verdicts, and the result line says where they differ (NX burn 15:
the peak fades by 13 % separated, and reads "stable" stretched). The verdicts, the limit and the
timeline's dose scale follow the reading chosen, separated by default. Choose stretched to compare with
results made before 2026-11-28.

## Compare models

The **Compare models** page shows every trend model side by side, so you need not worry about which to
trust.

- **One line per quantity** says how far apart the plausible models' change times are (support of 5 % or
  more, time constant not at its bound). Close together means any model will do.
- **The plot:** left, the data with every model (one colour and line style per model, the same in every
  row, its support in the legend); right, each model's residuals in units of the errors, with a legend for
  the lines and the ±1 σ band. Scatter about 0 is a good fit; a wave is a model that misses.
- **The table:** support, χ²/dof, the change time each model gives (confident and best), its parameters,
  and notes (best supported, used for the limit, time constant at its bound).

**Support** (the Akaike weight) is each model's share of the evidence, adding to 100 % per quantity. It says
how strongly the data prefer one model over the others, not whether a model fits well: with small error
bars a model can look right and still get 0 %, and its residuals then show a wave of a few σ (NX 15's
position).

Choosing is optional: the best-supported model is used. Double-click a row to use that model for its
quantity's limit; the Trends page then draws it thick, and the recipe remembers it. Double-click it again to
go back.

## Frame fits

The **Frame fits** page shows how the trends' numbers are made: any frame's line cut (the detector rows
summed, against Qxy) with the fit the burn test made of it, the window fitted shaded, and its intensity,
position and FWHM beside. A slider chooses the frame.

## Dose

The trends can be fitted against the dose instead of time (**Axis**: time or dose). The dose is worked out
either way:

- **Dose in:** photons at the Monc chamber's exit (with the absorbers taken out), which needs the chamber's
  gain; or Monc counts. Without a known gain, counts are used, and the result says so.
- **Beam (mm):** the beam's width and height at the sample, for a dose per mm² of footprint. Greyed values
  are found by the reader: the width from the file's S1 horizontal slit scans when one is accepted, else
  1 mm; the height from the sample-height scans nearest the burn with the same S1 gap (at 10 keV with S1 at
  0.04 mm or less, a measured default when no scan is accepted). Type to override. Without a height the burn is still analysed, with the dose in photons rather than per mm², and the result
  line says so.
- **Fast mode:** tick it if the shutter stayed open between frames, so that the dose counts the wall time.
  The SPEC file does not say which.
- **"Dose: …"** gives the peak dose, at the beam's centre (the trends use it), and the average over the area
  that receives most of it. Its tooltip compares the most exposed 10 % with the rest.

## Beam damage, or a sample changing by itself?

A drift can be the beam's doing (it follows the dose) or the sample's own (it follows time: evaporation,
an exchange with the subphase). Two or more burns of one kind of sample at different absorbers can tell them
apart:

1. Select the frames of all the burn scans, and press Burn Test. Each is analysed; **S# …** chooses whose
   trends are drawn.
2. The **Dose or time** page draws each burn against time and against the dose, with the verdict below.
   If the burns fall on one curve against the dose, it is beam damage; on one curve against time, the
   sample is changing by itself. The verdict gives the drift rate as rate ∝ flux^β with β's interval
   (β ≈ 1: the dose; β ≈ 0: time), or says that the data cannot tell.

- **Compare** chooses the quantity (for GID burns, the position often decides).
- **Strip scatter ρ** is how much the rate differs between two spots of one sample at the same flux, beyond
  counting, as a fraction of the rate. 0 (the default) means counting errors only. On real reflectivity
  burns ρ is about 1: spots differ by about their own rate. So a verdict made with ρ = 0 on real data is
  overconfident; set ρ near 1 to see how sure it really is.
- The test assumes reciprocity: the same dose gives the same change at any rate.

## Export and Save

- **Export** writes `<name>_burn.txt` (the values over time, and the dose when Axis is dose, with errors) and
  `<name>_burn_trends.txt` (every model: χ²/dof, AICc, weight, parameters, the change time).
- **Save** stores the same in the workbook (the Data and Trends sheets). Burn tests are saved automatically
  anyway.

## The legacy page

The original burn plots are on a **Legacy** page of the Burn test tab, shown when **Burn test: show the
Legacy tab** is ticked in Preferences → Reduction options. Its **REF** button and GID list also open it.

## The dose on the timeline

The Timeline tab can colour every spot of the sample by the dose it has received so far, as a fraction of
the dose at which its burn test changed by 5 % ([chapter 10](10_timeline_compare.md#dose)).
