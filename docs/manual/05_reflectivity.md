# 5. Reflectivity

[Contents](README.md) · previous: [Pilatus frames](04_frames.md) · next: [GID](06_gid.md)

A reflectivity is measured by a macro as several scans in Qz, each through a different absorber so that
the detector never saturates, usually with alignment scans before and between them. The reader counts the
reflected beam in a box on every frame, subtracts the background beside it, joins the scans into one curve
with a fitted scale factor at each overlap, and normalises the curve so that its plateau below the critical
edge reads 1. The [quick start](quick_start.md#3-reduce-a-reflectivity) walks through this on the NX school
data in two pages; this chapter gives every option.

## In short

1. Choose the reflectivity series in the series chooser. **Select All** above the frame list is ticked by
   itself. The tab on show stays in front (a reflectivity no longer switches to the Pilatus tab), so open
   the Pilatus tab yourself.
2. Optional: on the Pilatus tab press **Reflectivity**, and check the counted box on a few frames.
3. On the Pilatus tab press **Ref Patch**, and step through the joins with **Next>>**.
4. On the Reflectivity tab, check **Qc** (set it from **Subphase**). R/R_F is on show by default, and Qoff is
   set by itself when the patch appears, with the Qz resolution σQ beside it; a new Qc sets them again.
5. **Export** writes `<name>_ref.txt` and `<name>_rrf.txt` for XModFit, with their covariance sidecars. The
   result is already saved in the workbook.

## The counted box

These settings, at the top of the Reflectivity tab, are used by Ref Patch, by Analyze and by the burn test:

| Control | Default | What it sets |
|---|---|---|
| **Slit(H,V)** | 21,11 | The signal box, in pixels, horizontal by vertical |
| **BG Dir** | H | Whether the two background boxes sit left and right (H) or above and below (V) the signal box |
| **BG Offset (degree)** | 0.5 | How far the background boxes sit from the signal box, in degrees |
| **Bad Pixel Correction fac** | 10, used only with **on** ticked (off) | A bad-pixel pass over the three boxes ([below](#bad-pixels-in-the-box)) |

The signal box is centred where the geometry puts the reflected beam (from the direct-beam pixel and the
frame's angle); a peak search may move it onto the beam. The net signal is the signal box less the mean of
the two background boxes, scaled to the signal box's size, with the errors of all three.

On PILATUS3 frames whose flat field the reader has (the NX school detector), the boxes leave out the
detector's masked pixels and the module edge, 2 pixels deep; the background boxes also leave out the next
5 pixels in. Each box is then scaled as if it were whole. There is no control for this. A message says when
a signal box sits on a chip boundary, where pixels are larger and share charge; the point is kept.

On a **Pilatus 1M** scan the reflection moves along the beam's row from frame to frame. Ref Patch and the
box close-up find it on each frame from the specular geometry, fitted to the spots found in the scan's
earlier frames, and turn the background boxes with it (H still means beside the spot). A frame counts as
having a spot only when its brightest box has more counts than the surrounding noise would give; on a dark
frame the box stays where the geometry puts it. Check the close-up on the first frames: anything brighter
than the reflection between the beam pixel and the spot would be taken for it, until a few spots fix the
geometry.

The 1M stores its module gaps and bad pixels as negative values. Ref Patch leaves them out of the signal and
background boxes and scales each box up to its full size, as it does for PILATUS3 frames. A message lists
the points whose signal box lost a quarter or more of its pixels: the value then assumes the spot is as
bright under the gap as beside it, so check those points or move the box. The legacy reading (Preferences,
"PILATUS3 frames: as camserver stored") still sums every pixel.

On some scans a flat band runs along the beam's row, and the background boxes, which lie across the row,
leave it in the net. A frame whose box is half or more band (read 16–32 pixels either side of the box along
the row) is named in the Ref Patch message, marked with an open green circle on the Reflectivity plot, and
counted in the tooltip of the line under the plot. Its net is kept as measured; look at these points before
fitting, because where the band is most of the box, R is mostly band, and the curve can level off at a floor.
The `.ort` export lists the flagged rows in its header.

On the Pilatus tab:

- **Merge Same Qzs** (on): frames at the same Qz are grouped into one entry of the Qz list.
- **Low Qz Corr.:** a narrower signal box (5 pixels high) for frames at 0.02 < Qz < 0.03 Å⁻¹.

## Looking at single frames: Reflectivity and Analyze

**Reflectivity** (Pilatus tab) lists every selected frame on the Reflectivity tab by Qz, scan:frame and
absorber. Select one to see its counted box on the close-up: the signal box white, the background boxes
cyan, with the checks beside it ([chapter 4](04_frames.md#the-box-close-up)). This is the way to check the
box before patching.

**Analyze** finds the peak in the selected Qz's frame (within **Search Win**, a multiple of the slit),
sums the box less the background, and shows the result in **Q**, **R**, **R_Err** and **%R_Err**. R here is
the net intensity per monitor, times the absorber factor; it is not yet normalised. **Accept** adds the
point to the curve, with the text in **Comments**; **Analyze All** analyses and accepts every Qz in turn.
Tick **Cen(H,V)** to type the box's centre instead of the expected beam position. On a Pilatus 1M frame
the box starts where Ref Patch finds the spot, turned as Ref Patch turns it, so the R shown is the one Ref
Patch sums; a typed centre still wins.

Analyze is the old point-by-point path. Ref Patch is the usual one.

## Ref Patch

Press **Ref Patch** on the Pilatus tab. Before joining, the reader checks every frame: is the reflected
beam more than 2 pixels from where the geometry puts it, and were bad pixels corrected inside the signal
box? One message names the frames (details in the log), and those points are marked on the finished plot.

**Saturated points are left out.** On PILATUS3 frames, a point whose signal or background box holds a
saturated pixel is left out before the patch, and a message lists such points (for example "S6 pt 3"). Its
value is only a lower bound, and would pull the scale factors. **Restore all** in the patch window brings
them back. This is worked out again at each Ref Patch, not saved as a mask. To keep such points, tick
**Ref Patch: keep points with saturated pixels** in File → Preferences → Reduction options.

### Identical scans

If two or more scans cover the same Qz range with the same number of points (repeats of one macro step),
a window shows each group overlaid first:

- **Merge** adds the group's counts and monitors point by point, then divides once. A repeat with more
  monitor counts weighs more.
- **Drop** leaves out the scan numbers typed beside it.
- **Next>>** goes to the next group; **Finish!** on the last starts the patch.

Closing this window stops the Ref Patch.

### The patch window

![The patch window at the first join](../gui/screens/31_refpatch_dialog_first_join.png)

The window opens over the top right of the tab area, at least 960 × 760 pixels, so that the scan list and
the left part of the tabs stay in view; the identical-scans window opens in the same place.

The window shows one join at a time: the curve patched so far and the next scan, scaled, on their
overlap, with each point's number. Below the plot: the fitted factor, its error, and how it was fitted.

- **Next>>** accepts the join and goes on; on the last join it reads **Finish!** and puts the curve on the
  Reflectivity tab at once, with each fit's own step errors. The status bar then shows **Ref Patch: error
  bars** while the step errors are worked out ([below](#how-a-join-is-fitted)): about 1.4 s on NX school 6–9,
  and up to about 6 s on long series. When that is done, the error bars on the plot are updated, and a
  message says by how much they grew.
- **<< Back** undoes the last step: the last Drop, or the last join accepted. A join comes back as you left
  it. Going back and repeating the same steps gives the same curve.
- **Cancel** (or Esc, or closing the window) stops the patch. The Reflectivity tab keeps the curve it had,
  and the Messages pane says at which join the patch stopped.
- **Drop:** type point numbers as the plot labels them, for example `-1, 0`, and press Drop. Negative
  numbers are points of the curve patched so far, 0 and up are points of the next scan. Each drop refits
  the join.
- **Restore all** brings back every dropped point of these scans, including those dropped in earlier
  patches, and starts again from the first join.
- **Known ratio** uses the calibrated foils' attenuation ratio instead of the fitted factor at this join
  ([below](#the-known-ratio)). The label beside it compares the two errors, for example "fit +/-0.4%, foils
  +/-1.5%".
- **The join table** lists the joins accepted so far and the one on show (in italics): the scans, the
  factor and its error in per cent, where the factor came from (joint fit, "joint + foils", legacy fit or
  known ratio), the points dropped, and the fit's note with the join's checks ([below](#join-checks)). It
  stays with the result.

With **View → Residuals above fits** on, the window also draws the joint fit's curve over the join and the
residuals of both scans' points.

Starting another Ref Patch while one is open replaces it, and says so.

### Join checks

Each join is checked as it is shown. Nothing is changed: the checks only report. The Note column of the join
table gets a short tag, and its tooltip says why:

- **"P29: the monitor's step"**: a slit moved between the two scans, and the fitted step differs from the
  foils' by about what Monc missed of the added beam. The fitted factor takes it up, so the curve is right,
  but the foils are not to be trusted across that join.
- **"step … off the foils"**: the step is more than 3 errors from what the foils predict, and is not the
  monitor's.
- **"slope changes (z …)"**: the two scans need different slopes in ln R over the overlap, which no factor
  can absorb. These overlap points are marked on the Reflectivity plot with open purple diamonds.
- **"sample moved"**: Sample_X or Tilt changed between the two scans, so the beam is on another spot. The
  factor then measures the level change between the spots.

The foils' prediction needs the calibrated foils (Preferences), unless both scans have the same absorber.
When the patch finishes, one message lists the flagged joins; it is a warning unless every flag is P29,
which does not harm the curve. Scripts: `exp.join_checks(scans)`.

### How a join is fitted

By default (**joint fit**) the reader draws one smooth curve through both scans, over the overlap and up
to 2 points either side, and fits the factor together with it. It tries a ladder of curves: the widest
window with a polynomial of order 4, then higher orders up to 7, then a narrower window, then the overlap
alone, and takes the first that describes the data (χ² with p ≥ 0.7). The factor's error is scaled up by
√(χ²/dof) whenever the scatter exceeds the error bars. This fit is unbiased on a thick film's fringes and its errors are honest; the old fit was biased
there by several per cent, and its errors were 1.1–4.8 times too small.

The join's note tells you how it went:

- "the best fit of the ladder": no curve reached p 0.7, but the fit is fine;
- "no adequate fit": even the best curve fails at p 0.01, so look at this join;
- an inflation factor, when no curve passed and the error was inflated.

If every curve of the ladder fails (too few points of a scan, for example), the legacy fit is used for that
join, and Messages says so. The legacy fit of a join with only one coinciding point (after a drop, say) uses
that point's ratio, with its counting error. **File → Preferences → Reduction options** switches every join to the legacy fit; **Ctrl+click** on
Ref Patch uses the other fit once.

Two settings in File → Preferences → Ref Patch change the joint fit:

- **Foil prior** (on by default): at each join the fitted factor is combined with the calibrated foils'
  ratio, each weighted by its error. The join table says "joint + foils" where it was used. It is not used
  across a slit change (Monc/Monp moved by more than 3 %, or no Monp), nor where the fit and the foils
  disagree by more than 3 σ; there the fit is used alone. Untick it for the fit alone.
- **Between-scan error** (on by default since 2026-12-08): adds to each join's factor error the step that
  real joins show between two scans and that the overlap fit cannot see. Its size depends on whether the
  sample moved between the scans (the join table's "sample moved") and whether the slope changed across the
  join (the join checks above): 0.8–12 %, none below Qz 0.05, and none for a sample that did not move below
  Qz 0.25; the tooltip gives the values. The values do not change; only the error bars grow, after a join
  where the step applies. On real beamtimes where the sample moved, a fifth to two fifths of a curve's
  points get error bars more than 10 % larger. On NX school 6–9 nothing changes, since no join qualifies.
  Untick it for the factor errors without the step. A recipe saved before 2026-12-08 has no setting for it
  and remakes with it off, as it was made. The legacy fit never uses it. A dropped point and the same point
  masked now give the same curve, since the step reads only the points a drop keeps. Help → Error
  contributions, tabs **Joins and misses** and **Between scans**, explains it with figures.

**The step errors of the stitched curve** are the spread of the whole guard, redrawn and refitted
(a bootstrap), not the chosen fit's own error, which read about 10 % low. On NX school 6–9 the patched
scans' errors are about 11 % larger (median). The curve is drawn first with the fits' own errors, and the
bootstrap runs in the background; then its error bars replace them. Values move only through the patch
weights, by 0.027 % at most.

- **Export** and saving to the workbook wait for the bootstrap, so files and workbook get its error bars.
  The automatic save is made once, after the bootstrap.
- **Cancel** in the status bar stops the bootstrap and keeps the fits' own errors; so does starting a new Ref
  Patch. A message says so, and the script line then says `step_error='sandwich'`.

### The known ratio

Near 10 keV the foils' thicknesses are calibrated, so the attenuation between two absorber settings is
known independently of the data. At a join, the reader uses this **known ratio** instead of the fitted
factor by itself when all of these hold (File → Preferences → Ref Patch):

- the fitted factor's error is above 3 %;
- the ratio is at least twice as precise as the fit (its error is 3.2 times larger when the overlap is at
  Qz ≥ 0.25 Å⁻¹);
- Monc/Monp shows no slit change across the join;
- the ratio and the fit agree within 3 σ.

The patch window shows the choice, and its Known ratio box can undo it.

### The curve the patch gives

**Reflectivity output** (File → Preferences → Reduction options) sets the curve that goes to the plot, the
workbook and Export:

- **Stitched** (the default): every join's factor is fitted first, then each measured point is scaled by its
  scan's factor, and points at the same Qz are averaged. Its error bars and their correlations both come out
  right.
- **Every point**: the same, but both scans' points are kept in the overlaps, so there are two values near
  one Qz.
- **Averaged chain (legacy)**: each scan merged into the curve so far, as before 2026-12-03.

The patch window always steps through the averaged chain; the output is made at **Finish!**. The legacy fit,
a known ratio, or a join too short for the joint fit gives the averaged chain, and the Messages pane says so.
The line under the plot says "stitched" or "every point".

### Dropped points are kept

When a patch finishes, its dropped points are kept as the **mask** of those scans, in the workbook. The
next Ref Patch of the same scans leaves them out from the start; a message says which, and the line under
the plot says "N masked". Masked points are drawn as grey crosses in the patch window and on the
Reflectivity tab, and are not exported. **Restore all** clears the mask.

## The Reflectivity tab after a patch

![The reflectivity after the patch](../gui/screens/32_reflectivity_after_patch.png)

- **Ref** lists Qz, R and its error as patched.
- **Norm Ref** lists the same divided by the highest R below Qc, so that the plateau reads 1 (when the
  curve starts below Qc; otherwise R is left as patched), and also by
  **Norm Factor** when that box is ticked. **This is what Export writes.**
- **Delete** removes the selected points of the Ref list.
- **The line under the plot** says how the curve was made: the patch method, the error model, the absorber
  model, the scans, the points dropped and masked, and "saved vN" once it is in the workbook. Its tooltip
  lists every join. It describes the curve as it was made: changing a preference afterwards changes the
  next Ref Patch, not this line.
- **Marks on the plot:** an open square for a point whose beam was off centre, a cross for a point with bad
  pixels corrected in its box. The **Bad Pixels** list at the top right gives those pixels by Qz.
- **LogY**, **Qz^2** (plot against Qz²) and **Legend** change the plot only.
- **Add Files** overlays reflectivity files from disk (`_ref.txt`, `_rrf.txt`) for comparison.
  To compare curves saved in the workbook, use the [Compare tab](10_timeline_compare.md#compare).

## R/R_F, Qc and Qoff

**R/RF** (ticked by default) plots R divided by the Fresnel reflectivity of the subphase, R_F(Qz + Qoff).
It needs Qc, and a small offset Qoff.

1. **Set Qc first, from the subphase.** **Subphase** (right of Qc) offers water (Qc 0.02173 Å⁻¹), D₂O and
   several salt solutions, each from its density and electron density (hover an entry for its source), and
   **From an electron density...** for any other.
2. **Qoff is set by itself** when a Ref Patch result appears, and again when Qc changes. The box right of
   Qoff sets how, and picking a way sets Qoff again at once:
   - **Qres and Qoff joint fit** (the default): Qoff and the Qz resolution σ_Q fitted together at the
     edge. Where no width can be told from the offset (as on the NX school file), the sharp edge fit is
     used and Messages says why.
   - **Edge fit, sharp**: a model fit of the plateau and the drop with a sharp R_F (the default until #864).
   - **Roughness**: the smoothness of R/R_F through the edge, the by-eye criterion.
   - **Edge fit + SPEC file (not yet)**: not built yet; the sharp edge fit is used, and the message says so.
   - **Manual**: Qoff is not set by itself.

   A Qoff you type is kept until you pick a way again. The value, its error and the fit's χ²/dof go to the
   Messages pane; no error is widened by the misfit.
3. **σQ**, right of that box, is the Qz resolution fitted with Qoff (a dash when none was fitted). It is
   saved with the result, in the sidecar, the .ort file and the workbook. After the dot comes the **run's
   median**: the same fit on the first scan of every reflectivity series of the SPEC file that crosses the
   edge, worked out by itself on a thread ('…' meanwhile; Cancel in the status bar keeps what was fitted).
   Messages gives its quartiles and how many edges read a width (a width below 1e-4, where it cannot be told
   from zero, is left out and counted as below the floor); the workbook keeps it in its Settings
   (section qres_run). The spread between a run's edges, about ±15 %, is its honest uncertainty.
4. **R_F with resolution**, right of R/RF and off by default, divides R/R_F by R_F smeared by that
   resolution; the sharp R_F leaves a dip and a peak at a smeared edge.

Press Enter in Qc or Qoff and the curve is redrawn at once. The automatic save to the workbook follows
1.5 s after the last value typed, so typing several values saves once.

Qc and Qoff move the edge together, so a wrong Qc moves Qoff by the same amount; that is why Qc comes from
the subphase and not from a fit. The beamline's Qz resolution rounds the edge; a sharp R_F reads that as a
slightly negative Qoff, so the default fits the resolution with it, and **R_F with resolution** makes R/R_F
continuous with the true offset.

R/RF is a display choice: Export writes both files either way. Qoff changes R/R_F and the `_rrf.txt` and
`.ort` files, not R. Save puts R/R_F in the workbook while R/RF is ticked.

## Bad pixels in the box

**Bad Pixel Correction fac** sets a bad-pixel pass over the three boxes only, on the frame's counts before
the sums: a pixel above 4 × the factor × the mean of its four neighbours, and above the frame's noise floor,
takes that mean. The pixels corrected are listed with the result. The pass is off by default: tick **on**
beside the field to use it. The field is greyed out until then, and holds 10, the recommended factor.
A factor of 10 removed 90 % of hot pixels on sparse synthetic frames without touching clean ones, while 3
can take half of a real sparse point. It is used by Ref Patch and Analyze.

## Export

**Export** writes the files XModFit reads:

| File | Columns |
|---|---|
| `<name>_ref.txt` | Qz (Å⁻¹), R, σ_R: the normalised curve (Norm Ref) |
| `<name>_rrf.txt` | Qz + Qoff, R/R_F, σ, at the Qc and Qoff in the fields, whether or not R/RF is ticked |
| `<name>_ref.cov.json`, `<name>_rrf.cov.json` | With **+ covariance** (on by default): the errors' correlations |
| `<name>_ref_legacy.txt`, `<name>_rrf_legacy.txt` | With **+ legacy** (off by default): the same scans patched by the legacy method, for comparison (below) |
| `<name>.ort` | With **+ ORSO** (on by default): the ORSO reflectivity format, Qz, R, σ_R and the Qz resolution σ_Q fitted at the curve's own edge, with a header that records the sample, the beamline, the scans and the reduction |

- The name is proposed from the SPEC file, the sample (when the macro recorded it) and the scans, for
  example `20260923_S6-9`. The dialog's title says what endings are added; a name typed with the ending is
  not given it twice.
- The folder is the one the last Export went to, kept between sessions, so exports go straight to your
  fitting folder.
- Messages and the status bar then say which files were written, and which existing files they replaced.
- Export first saves the result on show to the workbook (if it is not there yet), writes the files from
  that saved result, and records the export in the workbook. **File → Export all...** writes saved results
  again later, several at once, without redoing the reduction ([chapter 11](11_saving.md)).

**+ covariance** (on by default; untick it for the text files alone). The patch's scale factors are fitted,
and a factor's error is shared by every point of its scan and of every later scan. The points' errors are
therefore correlated, and a fit that treats them as independent is overconfident (on synthetic films,
parameter errors up to 4 times too small). The sidecar holds, point for point, the counting-only error,
which scans each point came from, and the covariance of the scale factors, for a fitter that can use them.
It also offers optional terms a fitter may switch on: the between-scan step (`between_scan`, in the patch
when the Between-scan error preference is on) and, on PILATUS3 frames, the rate correction's own error
(`rate_correction`). The text files do not change. The workbook keeps the patch's covariance with the
result, so the sidecars can be written later without the SPEC file. Nothing is written if the patch on show
cannot be replayed; a message says why. `docs/reports/downstream_covariance.md` explains how to use it.

**+ legacy** (off by default; it sits after + ORSO). Export then also writes the Ref Patch on show patched
again by the legacy method, each scan scaled in turn and the error of its factor folded into its points,
in the legacy files' own format. They are for regression checks and comparisons with older reductions, not
for fitting: their error column leaves out how the factors' errors carry from scan to scan. `_ref.txt` and
`_rrf.txt` do not change. With the legacy error model and flat field they are byte for byte what the reader
wrote before the joint patch. They need a Ref Patch; a message says why when there is none.

**Save** stores the curve, with the settings that made it, in the workbook. A Ref Patch is saved
automatically anyway; Save adds a version with a note ([chapter 11](11_saving.md)).

## Where the error bars come from

**Help → Error contributions...** shows every contribution to the error bars, with figures. Its
**Reflectivity** tab splits σ_R/R into its parts against Qz (counting in the signal and background boxes,
the within-scan excess, the monitor, the scale factors), with a table of where each is set. It uses the Ref
Patch on show, rebuilt from its recipe, or the NX school scans 6–9 when there is none. **Joins and misses**
and **Between scans** explain the between-scan step error. A patch made with Analyze cannot be rebuilt, and
the window says so. The window cannot yet split a between-scan step on a stitched output.
