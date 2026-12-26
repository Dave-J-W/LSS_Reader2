# 2. Normalisation, absorbers and errors

[Contents](README.md) · previous: [The window](01_window.md) · next: [Alignment scans](03_specplot.md)

Everything the reader shows from a detector has been through the same three steps: divided by the beam
monitor, multiplied back by the absorbers' attenuation, and given an error that comes from counting
statistics. This chapter says what each step does and which settings change it. Those settings act on
every tab, which is why their current values are shown as badges in the status bar.

## The monitor

The SPEC file records, for every point, the counts of the ionisation chambers. **Monc** is the one the
reader divides by: it sits upstream of the absorbers, so it measures the beam before it is attenuated.
(Monp and Monb are other monitors; SpecPlot can divide by any column.)

What you see is therefore **counts per monitor count**: a number proportional to photons detected per
photon arriving, as long as the energy and the geometry stay the same (the gain correction below takes
care of changes of the monitor's gain). It is not per second: the counting time enters only through the
monitor, which counts over the same time. To judge saturation or an absorber choice in counts per second,
use **per s** on SpecPlot ([chapter 3](03_specplot.md#plotting)) or in the box close-up
([chapter 4](04_frames.md#the-box-close-up)).

Everything shown is per Monc, frames and their colour scales included, cuts, GISAXS and GID maps.

**The monitor menu.** Click the monitor badge at the bottom right of the window ("/ Monc / gain" by
default) for a menu, on any tab, with the choices below. They are one setting for the whole window: every
tab uses them (spectra, SPEC plots, frames, cuts, GID, background-subtracted frames). Ref Patch is the
exception: it measures the scale between scans itself.

- **Monc gain correction** (on by default since 2026-11-30) also divides by the Monc amplifier's gain (its
  sensitivity, from the `#M Monc Gain` line; the last one above the scan if the scan has none), relative
  to the usual 5 µA/V, where the factor is 1. It puts scans taken at different gains on one scale. A file
  that records no gain gets no factor, and nothing is said on screen (the badge's tooltip says so); a scan
  without a gain in a file that records gains gets a message.
- **Monc Photons** (per incident photon) divides by the incident photons instead: the photons through the
  Monc chamber, worked out from its counts, its gain and the gas's absorption at the scan's energy
  (5–30 keV). It includes the gain correction. The estimate carries about ±3.6 % below 13 keV, more
  above; that is a common scale on every point, so it is not in the error bars. Scans with an unknown gain
  or energy keep per-count values. Monc Photons is also offered in the SpecPlot tab's and the MCA tab's
  monitor lists: picking it in either, or in the menu, sets it everywhere, and picking Monc clears it.
- The menu also holds SpecPlot's **Normalize** and **per s** ([chapter 3](03_specplot.md#plotting)).

**The labels say what was divided by.** The SpecPlot Y axis ("Pilatus / Monc (gain-corrected)",
"… / incident photon"), the Pilatus colour bar ("counts / Monc, gain-corrected, absorber-corrected") and
the line cut's axis follow the choice, and a change redraws the frames and the cut on show at once.

A workbook saved before 2026-11-30 brings back its own gain setting (off) when its file is reopened
([chapter 11](11_saving.md)).

### Summing frames

When frames are added (**Sum All**, repeated scans merged in Ref Patch, GISAXS), the reader adds their
counts and their monitors first and divides once: ΣN/ΣM. A frame with more monitor counts weighs more,
which gives the most likely common rate. With equal monitors this is the same as the average of the
normalised frames. The old average stays as an option ([below](#old-and-new-methods)).

## Absorbers

The absorbers are binary foils. SPEC's `#A` line gives the setting in units: setting n means a foil
stack equivalent to n units, and n = 0 means no absorber. The reader multiplies each normalised frame by
**absfac**ⁿ, absfac being the transmission factor per unit, shown in the **Absorber Ratio** field of the
left panel.

- **from E** (ticked by default) sets absfac from the energy of the selected scans (`#W`):
  - up to 15 keV (the aluminium foils; 10.52 keV until 2026-12-11), from the **calibrated foils**: each of the six foils' own
    thickness (54.7, 112.2, 218.0, 432.1, 862.7 and 1725.1 µm of aluminium), measured from hundreds of joins
    of real reflectivity data at 10 keV, with aluminium's attenuation at the scan's energy. The field then
    reads "cal". The thicknesses were measured at 10 keV; energy scans with absorbers in confirm them at
    7.1–7.8 keV. Before 2026-12-02 they were used only at 9.70–10.30 keV.
  - with File → Preferences → Absorber foils turned off: 50 µm of aluminium per unit, with aluminium's
    attenuation at that energy;
  - elsewhere the foil is not known, so the field keeps its value and a message says so. Untick from E and
    type the factor.
- The default without an energy is 1.4247: 50 µm of aluminium at 10 keV.
- Energy scans use the energy in their header.

A frame whose absorber setting cannot be read shows "Abs=?" in the frame list.

GID frames are divided by the monitor but not multiplied by absfac: a GID set is taken at one absorber
setting, and the joins between scans absorb any difference. Cuts from GID sets taken at different settings
then differ by their absorbers' ratio: the GID patching worksheet's **Normalise** box (Settings) takes the
absorbers out ("absorbers out") or gives photons per incident photon, and a map that mixes settings per
monitor carries a warning.

For fluorescence, a spectrum's absorber is the last `#A` above its scan.

## Dead time of the fluorescence detector

The seven-element detector corrects its own dead time. The single-element detector's spectra are
multiplied by real time over live time (`#@CTIME` in the MCA file).

## The error model

Each count N is Poisson: σ = √N. The monitor M is a count too. The reader propagates both through every
sum, subtraction and division, so every point it shows carries its error.

The **Errors** pane (View → Errors, or click the errors badge) chooses how the errors are counted:

- **Budget** (the default since 2026-11-28): the monitor's own measured scatter is applied once to each
  whole sum. Its monitor model is a Gaussian of 0.04 % per reading (the default), a Student t scaled to
  the scan's own scatter, or Counting (a fixed fraction, the dark counts' scatter, and the quanta per
  count). The Gaussian and Student t values describe the present Monc electronics (an SR570 amplifier and
  a voltage-to-frequency converter). Re-measure them if the electronics change.
  - **Counting scale** (1.08 by default) multiplies the counting part of each reflectivity point's error.
  - **Excess fraction (%)** (0.135 by default) adds a scatter of that fraction of each point's net, in
    quadrature, independent from point to point. 0 adds nothing.
  - Together they are the scatter that real points show within a scan, beyond their counting errors: the
    counting part alone scales with the counts, and the excess fraction holds at the brightest points, where
    1.12 alone read too small. Held out on 17 real beamtimes, the pair reads close to honest at low counts and
    errs high at the brightest points. The 0.135 % is the beamtimes' median; it differs between them (0 to
    0.47 %), so one value is a compromise. On NX school 6–9 the error bars are about 0.4 % smaller than with
    1.12 alone (median), up to 40 % larger on the bright plateau; the values move by at most 4.4 × 10⁻⁴. Against the legacy model
    the error bars are about 8 % larger.
    1 and 0 leave the counting part as Poisson. Neither covers the misses between scans
    ([chapter 5](05_reflectivity.md)). They apply to reflectivity only; MCA spectra and GID bins keep the
    counting part as Poisson. A workbook saved before the excess fraction existed restores it as 0.
- **Legacy:** the monitor treated as Poisson on every pixel and added in quadrature, with no counting
  scale. These are the numbers the reader gave before 2026-11-28. Choose it to reproduce files made
  earlier, or the legacy export exactly.

The choice applies to what is computed from then on. The badge "budget errors" or "legacy errors" in the
status bar shows which is in use. A workbook saved earlier brings back its own error model when its file
is reopened.

**PILATUS3 frames.** For frames of the PILATUS3 200K whose camserver flat field the reader holds (those at
a 4.5 keV threshold, the NX school frames among them), a pixel's error is not √(value). It follows
camserver's own arithmetic: the counts the counter saw before the rate correction, times the correction's
slope and the flat field. On NX it differs from √(value) by about 1 %, and by up to 1.7 % near the critical
angle, where the rate correction is largest. A saturated pixel keeps √(value): its value is only a lower
bound. The values are read with the flat field applied exactly; this moves low-count points, at high Qz,
by about 0.3 %. Other frames are read as before. **Preferences → Reduction options → PILATUS3: as
camserver stored, sqrt errors (legacy)** gives back the old reading; it applies to frames read after the
change, so select the scans again.

![The Errors pane with the budget model](../gui/screens/98b_pane_errors_budget.png)

## Old and new methods

Where the reader has an old method and a better new one, both are kept. **File → Preferences → Reduction
options** chooses which each action uses:

| Option | Default | Old method |
|---|---|---|
| Reflectivity patch | Joint fit: one smooth curve through both scans at a join, the factor fitted with it | Legacy fit: the second scan interpolated onto the first and one ratio fitted; reproduces older files exactly |
| Reflectivity output | Stitched: every join's factor fitted first, then every point scaled by its scan's factor, points at one Qz averaged ("Every point" keeps both scans' points in the overlaps) | Averaged chain: each scan merged into the curve so far, as before 2026-12-03 ([chapter 5](05_reflectivity.md)) |
| Sum All | Counts and monitors added, then divided once | The average of the frames each normalised alone |
| Ref Patch repeats | Counts and monitors added, then divided once | The equal-weight average |
| GISAXS | Per Monc | Raw counts |
| PILATUS3 | The flat field applied exactly, camserver's errors ([above](#the-error-model)) | The values as stored, √(value) errors |
| Ref Patch: saturated points | A point whose box holds a saturated PILATUS3 pixel is left out, with a message | Kept ([chapter 5](05_reflectivity.md)) |
| Burn test | The Trends tab only | Also the Legacy tab with the original plots |

The same group holds **Fits on worker processes** ([chapter 1](01_window.md#preferences)). The fluorescence
fit's old methods (the old Fit dialog, data weights) and its other options (PyMca beside, the method chosen from
the conditions) are on the MCA tab's Fit setup sub-tab, not here
([chapter 8](08_fluorescence.md#older-choices-on-fit-setup)).

**Ctrl+click** on Ref Patch or Fit lines runs the other method once, and the Messages pane says so.

Why each new method is the default, with the measurements behind it, is written in
`docs/OUTPUT_DECISIONS.md`.
