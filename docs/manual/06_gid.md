# 6. Grazing-incidence diffraction (GID)

[Contents](README.md) · previous: [Reflectivity](05_reflectivity.md) · next: [Cuts](07_cuts.md)

A GID set is a series of detector-angle scans (`ascan dth`) at a fixed incidence angle below the critical
angle, one Pilatus frame per point. Each scan covers one **Qz level**: the arm at its lowest height, then
raised for higher β. The reader puts every frame's pixels at their angles, joins the scans of a level and
then the levels into one **map** of intensity against (2θ, β) or (Qxy, Qz), with its integrals.

This chapter is how to make a map. How the patch works, every option with its advantages and costs, and
eight diagrams are in the technical addendum, [GID patching](gid_patching.md).

## Making a map

1. Choose the GID series (NX school: scans 11 and 12). **Select All** is ticked by itself, and the Pilatus
   tab comes to the front.
2. On the Pilatus tab, set **Axes** to Angles or Q.
3. Press **GID Patch**. The map is shown on the Pilatus tab, with the intensity integrated over each axis,
   and is saved in the workbook by itself.
4. Open the **Worksheet...** to see what each join did, and to change settings.
5. **GID → Export GID** writes the text files.

![The map after GID Patch](../gui/screens/41_gid_patch_pinhole.png)

**The patch starts before you press GID Patch.** Selecting a GID series with two Qz levels or more, in the
pinhole geometry, starts its patch, map and regridding to Q in the background. GID Patch then shows the map
at once (NX 11 + 12: 0.5 s instead of about 5 s). Pressed sooner, it shows how far the patching is ("Qz level
1 of 2 mapped", "regridding to Q") and draws the map when it is done; the status bar shows the same, with a
**Cancel** button. The map is the same, number for number. The legacy patch and GID Patch Relax are made
when pressed, as before. The preference `gid_background_patch` turns this off.

**The map's page.** The map takes the canvas's width, with its colour bar beside it. The profile integrated
over Qxy sits on the map's Qz axis at the right, the one integrated over Qz on its Qxy axis below, and the
Qz-binned cuts at the bottom right, on the map's Qxy range. The title is the file's name.

**Drawing the map.** File → Preferences → Plotting has two menus for the GID map (and the hit map and the
GISAXS view): **Maps on screen**, Fast (the default: each map pixel drawn as it is) or Smooth (bicubic, the
look before 2026-12-03); and **Maps in saved figures**, Smooth (the default), pixels as they are, or as on
screen. Smoothing changes the picture only: exported data, cuts and fits read the map's numbers.

By default the patch uses the **pinhole geometry**: every pixel gets its own 2θ and β through the S4
pinhole, and every column that sees the lit strip of sample through S4 and the S5 slits is used. Untick
**Pinhole: angle per column** in the worksheet for the legacy patch, which sums a few columns around the
direct beam (**HSlits(Pixels)**, 3 by default) and places them at the frame's detector angle.

By default GID frames are divided by the monitor but not multiplied by the absorber factor: a GID set is
usually taken at one absorber setting, and any difference between scans is taken up by the joins. The map
then has the right shape, but its scale is low by that setting's absorber factor. A map that mixes absorber
settings gets a warning in Messages. **Normalise** in the worksheet changes this
([below](#normalise)).

## The GID menu

The drop-down labelled GID, beside GID Patch:

| Item | What it does |
|---|---|
| GID Patch Relax | GID Patch with the Q map on the largest rectangle the data reach. Empty regions are filled with 10⁻¹⁰, which integrated cuts sum as data |
| Export GID | Writes the map and its integrals as text files ([below](#export-gid)) |
| Form Factor | Overlays the minima of a sphere's or an ellipsoid's form factor on the map |
| Save to workbook | Saves the map with a note (it is saved automatically anyway) |

## The worksheet

![The GID worksheet](../gui/screens/42_gid_worksheet_window.png)

**Worksheet...** opens, docked on the right, every setting of the patch, with what each join did. With
**Update the map on every change** ticked (the default), each change patches again after a short pause,
so you see each option's effect at once; otherwise press **Patch**. **Defaults** puts every setting back.

The settings most often touched:

| Setting | Default | What it does |
|---|---|---|
| Rows | 15 to the frames' last | The β range used. The last row follows the frames (486 on the Pilatus 100K) until you type another |
| Qz grouping, decimals; Angle rounding, decimals | 3, 3 | How frames are grouped into levels, and ordered |
| Area correction | on | Divide by the share of the footprint seen through the slits |
| Polarisation | on | Divide by 1 − (sin 2θ cos β)² |
| Normalise | per monitor | How each frame is normalised before the patch ([below](#normalise)); the label beside it says whether the absorber factor is applied |
| S4-detector (mm) | 0: as the choice beside it says | The pinhole's distance; a distance typed here is used for every frame. **Fit** calibrates it from single frames and fills it in ([below](#calibrating-the-s4detector-distance)) |
| S4-detector choice (the box beside the distance) | calibrated per set (header where it cannot be) | The distance used when none is typed: "calibrated per set (header where it cannot be)" or "the header value" ([below](#calibrating-the-s4detector-distance)) |
| Column response | beam | How each column's sensitivity is found ([below](#the-column-response)) |
| Footprint window | exact | Which columns see the footprint through S4: traced ray by ray, or "IDL", centred on the direct-beam column as the IDL code did |
| 2θ range across levels | common | The range every level covers, or "all" (each level's range, empty where it has no data) |
| Frames per bin, at least | 2 | 2θ bins seen by fewer frames are left out (the map's edges) |
| Arm correction | on | Treats the arm's distance as a path when the arm is raised (pinhole only) |
| Apply join factors | on | Off: the factors are fitted and shown but not applied, so the data stay as collected |
| Join levels without overlap (unscaled) | off | A stopgap for levels that share no β ([below](#levels-that-do-not-overlap)) |

Below the settings: the Qz levels of the last patch (scans, frames, detector-angle range), each with
"frames agree: χ²/dof", and the **join table**. The frames-agree χ²/dof says how well the frames of a level
agree with each other once patched: the yardstick for comparing methods. A join factor with χ²/dof well
above 1 means the scans or levels disagree where they overlap (the illumination changed, stray light, or
the geometry is wrong).

### Normalise

- **per monitor** (the default, as always): counts per Monc count, with no absorber factor. Use it to compare
  with maps made before.
- **absorbers out:** each frame times its absorber factor, from the main panel's Absorber factor ("from E":
  the calibrated foils). Use it to compare maps taken at different absorber settings.
- **per incident photon:** photons out per photon onto the sample, from the absorber factor, the Monc gain
  and the energy (a common scale uncertainty of ±3.6 %). Use it to compare across gains and energies, or
  with a model in absolute units.

Scripts: `GIDParams(normalise='absorbers')`.

### The column response

The same 2θ is seen by many columns, in different frames, and the columns do not see the sample equally.
The column response corrects for that:

- **beam** (the default since 2026-12-06): one profile along the beam axis, shared by all frames, and one
  for the whole set: every Qz level sees the same beam on the same footprint, and each level keeps its own
  intensity. The worksheet's Levels line says "one light for the set". It suits a narrow beam, which lights
  a column differently from frame to frame, and a level of few frames (a scan that stopped early), which
  could not tell its light from its scattering on its own. It also gives the beam's centre and FWHM on the
  sample, a check of the beam. On NX 11 + 12 the join between the two levels reads 1.1569 ± 0.0146.
- **fit** (the default before 2026-12-06): one factor per column, estimated from the data. It suits a
  detector whose columns differ in sensitivity in a way the beam's profile cannot explain; under a narrow
  beam it reads a join 3 to 4 % low on synthetic sets.
- **physical:** computed from the geometry and a Gaussian beam, not fitted per column. Its fields: the
  beam's vertical FWHM in µm (0: fitted; take it from a half-cut), its centre (fitted unless you untick
  **fit**) and its horizontal FWHM (about 1 mm). It keeps each level's absolute scale.
- **physical+fit:** the physical response times one factor per column for what physics misses.
- **none:** flat.

Every kind fits each scan's scale with it. A recipe or workbook saved before 2026-12-06 remakes with
'fit' and the header distance, as it was made. To give each level its own light, as before 2026-12-07, a
script sets `GIDParams(beam_levels='each')`; the window has no control for it.

### Calibrating the S4–detector distance

The box beside the S4-detector field chooses the distance used when none is typed (0 in the field). Its
tooltip begins "The S4-detector distance when none is typed". Its two choices:

- **calibrated per set (header where it cannot be)** (the default since 2026-12-06): before each patch the
  reader calibrates the distance from the single frames of the first Qz level that calibrates reliably, as
  **Fit** does, with the beam's light divided out first. Where no level calibrates, the header value is used.
  The worksheet's Levels line names the distance used, the level it was calibrated on and its error; its
  tooltip says why a level was not used. The first patch of a new selection takes about 10 s longer on NX
  11 + 12 (the calibration is kept after). On NX 11 + 12 it gives 265.9 ± 1.2 mm against the header's 271.
- **the header value:** the distance in the scan header (the fourth number of `#B1`; 271 mm on NX), as before
  2026-12-06.

A distance typed in the field wins over both choices. The calibration needs a narrow peak seen by at least 5
single frames; where it fails, the header value is used.

**Fit** fits the strongest peak of the first level in every single frame that holds it, without patching.
A wrong distance makes the peak drift with the column that sees it; the distance where the frames agree is
the calibrated one. It is filled in when reliable (enough frames, they agree, no drift left); otherwise it
is only shown, and the label's tooltip says why.

With a calibrated distance, a peak fitted on an H cut of the map (along 2θ or Qxy) shows its centre as
"centre ± total (fit, S4 distance)": the fit's error and the distance's, in quadrature, because the whole
map moves when the distance is off ([chapter 7](07_cuts.md#fitting-peaks-in-cuts)). A typed or header
distance carries no error.

Each cell of the pinhole map holds the intensity at its bin's centre, so a rod's centre is not read low by
a fraction of a bin. A faint cell's error is never 0.

### Levels that do not overlap

A level whose rows share no β with the level below has nothing to fit its join factor on, so the patch
stops with a message. Ticking **Join levels without overlap (unscaled)** adds such a level as collected
(normalised as Normalise says, no factor), so you get a map. Any offset between the levels then shows as a
step at the seam, the errors are counting only, the join table says "UNSCALED" with the intensity ratio
across the seam, and Export GID writes a `#` line at the top of each file saying so.

## Export GID

Export GID needs a map and Axes set to Angles or Q. It writes three files:

| Axes Q | Axes Angles | Columns |
|---|---|---|
| `<name>_qxy_gid.txt` | `<name>_dth_gid.txt` | Qxy (or 2θ), I, σ: integrated over Qz (or β) |
| `<name>_qz_gid.txt` | `<name>_beta_gid.txt` | Qz (or β), I, σ: integrated over Qxy (or 2θ) |
| `<name>_q2d_gid.txt` | `<name>_agnle2d_gid.txt` | Qxy, Qz, I, σ (or 2θ, β, I, σ): the map, one cell per row |

(`agnle2d` is spelled as the original program spelled it, since scripts may expect it.)

In the pinhole patch, σ holds the counting error and the errors of the join factors, of the scans along 2θ and of the Qz levels.
A join factor's error is common to every cell it scales, so the integrals and cuts add that part linearly
over the cells and the counting part in quadrature. Other contributions (the monitor, the absorbers, the
S4 distance, stray light, the background) are not in σ.

The map is also kept in the workbook's Maps sheet, as a grid: select the value block in Excel and add a
colour scale to see it.

Cuts of the map, for example a Bragg rod or a profile over a Qz band, are made on the Line/Area Cuts tab
([chapter 7](07_cuts.md#cuts-of-a-gid-map)).

## Where the error bars come from

The **GID** tab of **Help → Error contributions...** shows the map's error budget on the default pinhole
patch of NX school scans 11 + 12, or on the loaded file's GID map; it is reduced when the tab is first
shown. Left: the map integrated over β against 2θ, and each part of its error as a percentage of it
(counting, the level joins). Right: the same per bin, with the levels' overlap outlined. The table lists
every contribution, and says which are in σ and why the others are not.

## The GID tab: static-angle GID scans

A GID scan at one angle (a GID burn test, NX school scans 14 and 15) is not patched into a map. Selecting
its frames brings the **GID** tab (after Pilatus) to the front, with the first and last frames in Q, the
band of Qz summed into each frame's line cut, and both line cuts with the burn test's fits. The burn test
then starts by itself on the Burn test tab. [Chapter 9](09_burn_tests.md#a-gid-burn-the-gid-tab) describes
both tabs.

## When the patch says no

- **Frames that are not a GID set** (one frame per Qz, as in a reflectivity) stop the patch with a message:
  that the frames lie at more Qz levels than a GID patch takes (19 at most), or, with fewer, naming the level
  that has nothing to patch.
- **Pixels axes:** Export GID needs Angles or Q, and says so.
