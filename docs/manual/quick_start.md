# LSS-Reader 2.0: quick start

Two pages: open a SPEC file, reduce a reflectivity, export it for XModFit. The screenshots use the public
NX school data in `sample_data/NX_school/` (scans 6–9 are a reflectivity of DPPC on water at 10 keV), so you
can follow along. Every control explains itself in its **tooltip**: hover over it.

## 1. Start the reader

- **Windows (packaged build):** unzip the release's `LSS_Reader-2.0.0-Windows.zip` anywhere and run `LSS_Reader.exe` in the
  folder. Nothing else needs installing.
- **macOS (packaged build):** unzip and open `LSS_Reader.app`. The app is not signed yet, so the first time
  you must right-click it and choose Open.
- **From the source:** `pip install -r requirements.txt`, then `python LSS_Reader.py` from the repository
  folder.
- **The window it opens:** the reader opens in the **Experiment layout**. This guide shows the old GUI: reach it
  with **View → Switch to the old GUI** (kept for the next start), **Preferences → Layout → Starts in**, or
  `--old-gui` on the command line for one start.

## 2. Open a SPEC file

**File → Open Spec File**, and choose the SPEC file. The Pilatus images and MCA spectra are found beside it
by themselves.

![The window with the NX school file open](../gui/screens/00_overview_annotated.png)

- **The left panel** lists the scans (`#S` lines). Below them are the Pilatus frames of the selected scans,
  all of them selected (**Select All** is ticked with every new scan selection; click one frame to look at
  it alone).
- **The series chooser** ("Series: choose to select its scans") selects all the scans that one macro took
  together, for example the four scans of a reflectivity. With **Whole series** ticked (the default),
  clicking one scan of a series selects the whole series.
- **The next-step button** under the scan list names the reduction that fits the selected scans, for example
  "▸ Ref Patch   S# 6-9". A click does what that reduction's own button does; nothing runs by itself.
- **The tabs** across the top hold one kind of analysis each: SpecPlot (any column of a scan), Pilatus
  (the frames), GID, Burn test, Reflectivity, Line/Area Cuts, MCA (fluorescence), Plot, 2D_Plot, Dynamics,
  Compare, Timeline.
- **Messages:** the latest warning stands in the status bar at the bottom, and **Messages ▴** beside it
  opens the pane with every message of the session (also the View menu). The reader never stops you with a
  pop-up, and it does not close on an error. Long tasks show their progress there too, with a Cancel button.
- **Live** is ticked when a file opens: new scans, frames and spectra appear as they are written, and saved
  results are remade as their scans grow. Untick it if you do not want that; the next file then opens
  without it.

## 3. Reduce a reflectivity

1. **Choose the scans:** in the series chooser, choose the reflectivity series (NX: scans 6–9).
2. **Their frames** are selected with them (**Select All** above the frame list is ticked).
3. **Check the box (optional):** on the **Pilatus** tab, click **Reflectivity**. The Reflectivity tab then
   lists every frame's Qz; select one to see, on its close-up, the counted box around the reflected beam
   (white) and the two background boxes beside it (cyan). **Slit(H,V)** sets the box in pixels (21,11 by
   default), and **BG Offset** sets where the background boxes sit.
4. **Patch:** on the **Pilatus** tab, click **Ref Patch** (or the next-step button "▸ Ref Patch"). The
   scans were taken through different absorbers, so each joins the next with a scale factor fitted where the
   two overlap. The patch window opens over the top right of the plots.

![The patch window at the first join](../gui/screens/31_refpatch_dialog_first_join.png)

- **The patch window shows one join at a time:** the two scans on the overlap, and below them the fitted
  factor, its error and how it was fitted.
- **Next>>** accepts the join and goes on. **<< Back** returns to the previous join, and **Cancel**
  stops.
- **To leave bad points out,** type their numbers as the plot labels them, for example `-1, 0`, and click
  **Drop**. **Restore all** brings dropped points back.
- **The calibrated absorber foils** help each join: by default the fitted factor is combined with the foils'
  ratio, each weighted by its error ("joint + foils" in the join table), except across a slit change or where
  the two disagree. **Known ratio** uses the foils alone instead of the fit; the reader does this by itself
  when the fit's error is above 3 % and the foils are at least twice as precise (File → Preferences).

After the last join, the patched curve is on the **Reflectivity** tab:

![The reflectivity after the patch](../gui/screens/32_reflectivity_after_patch.png)

- **Ref** lists Qz, R and its error as patched. **Norm Ref** lists the same divided by the highest R below
  Qc, so that the plateau reads 1, or by **Norm Factor** when that is ticked. That is what Export writes.
- **R/RF** (ticked by default) divides by the Fresnel curve of the subphase. Set **Qc** first:
  **Subphase** offers the usual ones (water 0.0217 Å⁻¹). **Qoff**, a small angle offset that makes R/R_F
  smooth through the edge, is proposed by itself from a fit of the edge when the patch appears; the Messages
  pane gives the value and its error. A Qoff you type is kept. **Propose** offers the values again, and the
  menu beside it chooses how Qoff is proposed (**Manual**: never by itself). A typed Qc or Qoff redraws the
  curve at once.
- **The line under the plot** says how it was made (patch method, errors, foils, dropped points), and the
  status bar says where it was saved.

## 4. Export and save

- **Export** (Reflectivity tab) writes `<name>_ref.txt` (Qz, R, dR) and `<name>_rrf.txt` (R/R_F, at the Qc
  and Qoff in the fields, whether or not R/RF is ticked): the files XModFit reads. The name is proposed
  from the SPEC file, the sample and the scans. Messages then says which files were written and which
  existing ones they replaced. Two boxes beside it, both on by default, add more files:
  - **+ covariance** writes the error correlations of the patch (`_ref.cov.json`, `_rrf.cov.json`), for a
    fitter that can use them;
  - **+ ORSO** writes `<name>.ort`, the ORSO reflectivity format, whose header records the reduction.

  Untick both for the text files alone.
- **Save** stores the result, with the settings that made it, in the SPEC file's **workbook**
  (`<SPEC file>_reader.xlsx`, beside the SPEC file). Results are also saved there automatically, and Export
  writes its files from the result saved there. **File → Export all...** writes saved results again later,
  several at once. The **Compare** tab lists every saved reflectivity of the file, to overlay them. When you
  open the file again, the reader restores the settings it was last reduced with, and says which.
- **The Script pane** (View menu) shows each action as a line of Python (`lss_core`), to repeat it in a
  script. See `docs/SCRIPTING.md`.
- **Two readers on one file:** the first to open it writes the workbook. A second shows a yellow
  "read-only" light at the bottom right and saves nothing until it gets write access (File → Ask for the
  workbook's write access; the holder can File → Give up the workbook's write access).

**Plot options...**, at the right of the tabs, sets the fonts, ticks, grid, legends, labels, ranges and curve
styles of each tab's plots, kept between sessions; its **One-off editor...** edits one plot as drawn now, until
the plot is redrawn.

## Where next

The [user manual](README.md) covers everything else, a chapter per kind of work:

- **GID:** [chapter 6](06_gid.md), the GID patch, the worksheet and maps; [the addendum](gid_patching.md)
  explains the geometry.
- **Cuts and diffuse scattering:** [chapter 7](07_cuts.md).
- **Fluorescence:** [chapter 8](08_fluorescence.md), the MCA tab: sums, **Fit lines** and its **Fit setup**
  sub-tab.
- **Burn tests:** [chapter 9](09_burn_tests.md), whether the beam changes the sample.
- **The session on one time axis, and saved curves overlaid:** [chapter 10](10_timeline_compare.md).
- **Every output file:** [chapter 11](11_saving.md#every-file-the-reader-writes).
- **Tools menu:** [chapter 13](13_scripts_tools.md#the-tools-menu); `docs/TOOLS.md` lists every item.
- **When something looks wrong:** [chapter 14](14_troubleshooting.md).
- **Every control and its tooltip:** [controls.md](controls.md).
- **Help → Documentation** opens this guide.
