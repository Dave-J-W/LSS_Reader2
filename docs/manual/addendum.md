# Addendum

[Contents](README.md) · [Glossary](glossary.md)

The explanations behind the reader's tooltips: one entry per control, in the section of the work it serves. In the
reader: Help › Addendum…, or F1 over a control.

## 1. Opening files and the session
<!-- section: 1; manual: 01_window.md, 11_saving.md -->

<a id="prefs.save-note"></a>
### Ask for a note on every Save
<!-- key: prefs.save-note; controls: prefSaveNoteCheckBox -->
*Preferences › Saving*

On (default): every Save asks for a short note, kept with that version in the workbook (Saved sheet); Shift-click a Save button to save without asking. Off: never asks; Shift-click asks.

<a id="main.live"></a>
### Live
<!-- key: main.live; controls: liveCheckBox -->
*Main window › left panel, beside Update Specfile*

Watch the data while they are being written: every 5 s the reader checks the SPEC file, the Pilatus folder and the latest fluorescence scan's MCA file, and on any new SPEC line, image or spectrum reads what is new without resetting the window. (The tooltip's short text shows the interval in use; the preference `live_interval_s` changes it.) Results saved in the workbook whose series gained scans or points are remade from their recipe (the lss_core call stored with them) and saved as a new version marked "live"; the old one is marked superseded. A selection that was a whole series grows with it. Live mode stops by itself when the followed series writes that it is complete (series lines from the macro); otherwise untick it. A result that cannot be remade (one reduced from background-subtracted frames, for example) is only marked out of date.

On by default when a file opens (owner, 2026-12-03, #434); untick it and the next file opens without it, until you tick it again.

<a id="main.messages"></a>
### Messages
<!-- key: main.messages; controls: messagesToolButton -->
*Main window › status bar, left of the badges*

Open the Messages pane, larger, under the tabs: every message of this session with its time, the warnings and errors and the notices. Click again to close it. The pane no longer opens by itself (the owner, 2026-11-30).

<a id="prefs.ngui"></a>
### ngui (new layout, prototype)
<!-- key: prefs.ngui; controls: prefNguiCheckBox -->
*Preferences › Layout*

Opens a second window beside this one: a non-functional sketch of the proposed new layout (tabs by workflow, the selection panel at full height, panes under the tabs). Its controls are disabled placeholders whose tooltips say where each control is today; nothing in it reads or reduces data, and this window is unchanged. Unticking closes it. Off by default (F82; docs/gui/prototype.md).

<a id="prefs.restore-settings"></a>
### Restore a file's settings when it is opened
<!-- key: prefs.restore-settings; controls: prefRestoreSettingsCheckBox -->
*Preferences › Saving*

On (default; owner, 2026-11-27, #145): opening a SPEC file applies the settings its workbook recorded at the last save: the Reflectivity fields (background offset, ROI size, Qc, Qoff, norm factor), the absorber factor, Monc gain and per-photon mode, the error and monitor model, the GID parameters and the fit options. One message lists the ones that changed, old -> new. Several of them change output numbers. Off: a file opens with the current settings.

<a id="prefs.auto-save"></a>
### Save every reduction automatically
<!-- key: prefs.auto-save; controls: prefAutoSaveCheckBox -->
*Preferences › Saving*

On (default; owner, 2026-11-22): whenever a reduction is carried through (reflectivity patch, line cut or its fit, GID map or GID cut, MCA sum, line fit or merge, burn test) its result is saved into the workbook without a question, marked "auto" in the Saved sheet's origin column; an identical result is not stored twice. The Save buttons still save a version with a note. Off: only the Save buttons save.

<a id="prefs.saving"></a>
### Saving
<!-- key: prefs.saving; controls: -->
*Preferences › Saving (the group)*

The Save buttons store results in this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder: sheets Scans, Saved, Data, Fits, Trends, Maps, Settings). Export still writes the usual text files. The group's three boxes: [ask for a note](#prefs.save-note), [save every reduction automatically](#prefs.auto-save), and [restore a file's settings](#prefs.restore-settings).

<a id="main.series"></a>
### Series
<!-- key: main.series; controls: seriesComboBox -->
*Main window › left panel, above the scan list*

Scan series: the scans one experiment macro took together, from the file's "#U Series" lines or, in older files, guessed by the reader (reflectivity: L scans whose Qz ranges move up and overlap; gid: consecutive "ascan dth" with images; xfntr: "#V" L scans; energy: escans; burn: "ascan ih" without movement). Choosing one selects its data scans (alignment scans between them are not selected). The label says how many scans it has of how many were planned ("?" when the file does not say) and whether it was complete, partial (a scan stopped early), aborted or still being written; the item's tooltip says why. Scan rows are tinted by kind: blue reflectivity, green GID, orange XFNTR, purple energy, red burn, grey alignment.

<a id="prefs.state-badges"></a>
### State badges
<!-- key: prefs.state-badges; controls: prefBadgesComboBox -->
*Preferences › Layout*

The badges at the right of the status bar: error model, monitor normalisation and reflectivity patch method (F85). "When not default" shows only those changed from their defaults; a changed one is drawn amber either way. Clicking a badge opens its setting. The badges are explained in [Error model badge](#main.error-badge), [Monitor normalisation badge](#main.norm-badge) and [Patch method badge](#main.patch-badge).

<a id="main.whole-series"></a>
### Whole series
<!-- key: main.whole-series; controls: seriesWholeCheckBox -->
*Main window › left panel, beside the Series list*

On (default): clicking a scan that belongs to a series selects all the data scans of that series (Ctrl-click still removes one; alignment scans are selected alone). Off: scans are selected one by one, as before. Typed scan numbers are never expanded.

## 2. SPEC scan plots and alignment
<!-- section: 2; manual: 03_specplot.md -->

<a id="specplot.normalize"></a>
### Normalize by
<!-- key: specplot.normalize; controls: spNCheckBox, normSpecAction -->
*Main window › SpecPlot tab, top right row; also the monitor badge's menu*

Divide each Y column by the source on the right (on by default): counts per monitor count, so that changes of the beam drop out. A monitor counts over the same time as the detector, so it divides the counting time out too: "per s" is then greyed out and shown ticked. Its error is the counting error of both, √(N/M² + N²/M³). Export writes what is plotted. It starts unticked when the Y of the scan is the monitor itself (a scan whose detector is Monc): Monc / Monc is 1. Tick it again and it stays ticked for that selection. The source is chosen in [Normalize source](#specplot.normalize-source).

<a id="specplot.normalize-source"></a>
### Normalize source (SpecPlot)
<!-- key: specplot.normalize-source; controls: spNComboBox -->
*Main window › SpecPlot tab, the list right of Normalize by*

What Y is divided by when Normalize is ticked: a column of the scan, or Monc Photons (per incident photon; one setting for the whole window). Monc and Monc Photons use the gain correction of the status bar's monitor badge (click it to change; see [Monitor normalisation badge](#main.norm-badge)). Monc by default (the owner, 2026-11-23: "all data is default normalized by monc").

<a id="specplot.per-second"></a>
### per s
<!-- key: specplot.per-second; controls: spPerSecondCheckBox, normPerSecondAction -->
*Main window › SpecPlot tab, after the Normalize source; also the monitor badge's menu*

Plot the Y columns as counts per second: each point's counts N divided by its counting time (the Seconds column), with the error √N / t, the same relative error as the counts. That is what saturation and absorber choices are judged by. With Monc Photons chosen, Monc is shown as the incident flux in photons/s (F54, the same relative error) instead of counts/s. Greyed out and shown ticked while Normalize divides by a counter or a monitor: the counting time is divided out already (the owner, 2026-11-30, #292); your own setting comes back when Normalize is unticked. Ticking it never changes Normalize. Export writes what is plotted (F20, #192).

<a id="specplot.point-labels"></a>
### Point #
<!-- key: specplot.point-labels; controls: spPointLabelsCheckBox -->
*Main window › SpecPlot tab*

Label each point of the SPEC plot with its index in the scan (0, 1, 2, ...). Where the numbers would overlap, the later ones are hidden; zoom in and they come back once they fit (F113). Plot options can also hide them.

<a id="specplot.save"></a>
### Save (SpecPlot)
<!-- key: specplot.save; controls: specSaveWorkbookPushButton -->
*Main window › SpecPlot tab, beside Export*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files.

## 3. Pilatus image viewing
<!-- section: 3; manual: 04_frames.md, 02_normalisation.md -->

<a id="prefs.foil-range"></a>
### Absorber foils' energy range
<!-- key: prefs.foil-range; controls: prefFoilRangeLabel -->
*Preferences › Absorber foils (the range shown under the table)*

Energies where the calibration is used, with the mu/rho of Al at the energy: every energy of the Al foils (owner, 2026-12-02; was 9.70-10.30 keV). Measured at 10 keV; checked on the scatter of energy scans at 7.1-7.8 keV.

<a id="main.absorber-ratio"></a>
### Absorber Ratio
<!-- key: main.absorber-ratio; controls: AbsFacLineEdit; also: 4 -->
*Main window › left panel, beside "from E"*

Transmission factor per absorber unit. SPEC #A gives the absorber in these units (0: no absorbers). Default: 50 um of Al at 10 keV, exp(mu/rho rho t) = 1.4247 (lss_core/absorbers.py); it depends on the energy. "cal": the calibrated foils are in use ([Preferences › Calibrated foils](#prefs.calibrated-foils)). While "cal" is shown, the tooltip's short text says at which energy the foils were taken (for example "calibrated foils at 10.00 keV"). Ticking [from E](#main.absorber-from-e) sets the field from the scans' energy; unticked, you type the factor.

<a id="pilatus.auto-scale"></a>
### Auto scale
<!-- key: pilatus.auto-scale; controls: pilAutoScalePushButton -->
*Main window › Pilatus tab, beside the colour scale's Min and Max*

Forget the typed Min and Max of this kind of frame and go back to the automatic limits: the top at the 99.999th percentile of the selected frames with the direct beam left out (the brightest pixel or so of a frame left out, so that one hot pixel cannot set the scale; the 99.9th until 2026-11-30, which saturated the reflected spot), the bottom at the 1st percentile (of the positive pixels on a log scale), one scale for the whole selection (owner, Q8, Q-IMG-4, #300). Typed limits are kept per kind of frame (reflectivity, GID, direct beam ...).

<a id="pilatus.axes"></a>
### Axes
<!-- key: pilatus.axes; controls: pilAxesComboBox; also: 5, 6, 7 -->
*Main window › Pilatus tab, above the frames*

The frames' axes: Pixels (Pixel X, Pixel Y), Angles (2θ, β), Q (Qxy, Qz), or Real space: millimetres on the detector from the direct beam, the pixels times the pixel size (0.172 mm). The GID map and GISAXS use Angles or Q; line cuts take pixels when the frames are in millimetres. The real-space choice was added for #300 (owner, 2026-11-30).

<a id="pilatus.bad-pixel-iterations"></a>
### Bad Pix Corr. Iter.
<!-- key: pilatus.bad-pixel-iterations; controls: pilBPCiteSpinBox, label_20; also: 4, 5, 6, 7, 10 -->
*Main window › Pilatus tab, the bad-pixel boxes (the number of passes; the factor is [next to it](#pilatus.bad-pixel-factor))*

The whole-frame bad-pixel pass, run on every frame as it is read, in every workflow (reflectivity, GID, GISAXS, cuts, burns); changing it reads the frames again. A pixel takes the mean of its 4 neighbours when it exceeds both (2 + 2/iterations) × factor × that mean and the frame's floor, (√(the frame's mean) + 2)². Iterations: 0 (the default) is off; 1 or 2 passes. Below factor 10 it takes real signal on sparse frames: on sparse high-Qz reflectivity frames, factor 4 removed about half of a real point in 0.2–0.9 % of clean frames (main man's study C62, docs/studies/roi_bad_pixels). For reflectivity the Reflectivity tab's own ROI pass, on the three boxes at factor 10, is the better choice.

<a id="prefs.calibrated-foils"></a>
### Calibrated foils
<!-- key: prefs.calibrated-foils; controls: prefCalibratedCheckBox; also: 4 -->
*Preferences › Absorber foils*

Use the measured foil thicknesses below instead of 50 um Al per unit, at 2.00-15.00 keV, when "from E" is ticked. Measured on the owner's reflectivity data, 2025-12 to 2026-10: 389 joins at 10 keV across which Monc/Monp did not change (docs/physics_notes.md, 2026-11-18; docs/handoff_out/02, 03; PHYSICS_ISSUES P28). Elsewhere, or unticked: 50 um Al per unit (NIST SRD 126).

<a id="pilatus.colour-map"></a>
### CMap (colour map)
<!-- key: pilatus.colour-map; controls: pilCMapComboBox -->
*Main window › Pilatus tab, above the frames*

Colour map. viridis by default (perceptually uniform); jet and the others stay available (owner, 2026-11-23, Q-IMG-14). Kept between sessions until another SPEC file is opened.

<a id="pilatus.min-slider"></a>
### Colour scale slider, bottom
<!-- key: pilatus.min-slider; controls: pilMinHorizontalSlider -->
*Main window › Pilatus tab, beside the colour scale's Min*

Drag to set the bottom of the colour scale: the image follows as you drag, and the value is kept for this kind of frame when you let go. On a log scale the slider moves evenly in log10 between the smallest and largest values of the frames.

<a id="pilatus.max-slider"></a>
### Colour scale slider, top
<!-- key: pilatus.max-slider; controls: pilMaxHorizontalSlider -->
*Main window › Pilatus tab, beside the colour scale's Max*

Drag to set the top of the colour scale: the image follows as you drag, and the value is kept for this kind of frame when you let go. On a log scale the slider moves evenly in log10 between the smallest and largest values of the frames.

<a id="pilatus.cursor"></a>
### Cursor readout
<!-- key: pilatus.cursor; controls: pilCursorLabel; also: 5, 7 -->
*Main window › Pilatus tab, beside the Home, Fit all and Save image buttons*

The point under the cursor in the frames' axes, and the value of the frame under it (per Monc, absorber-corrected, as the colour bar); on the GID map and GISAXS, the point in the map's axes and the map's value there (as the colour bar, not its log). Wheel: zoom; drag: pan; drag with the right mouse button: zoom to a box (remembered: [Home](#pilatus.home); on the GID map and GISAXS, Home shows the whole map).

<a id="pilatus.bad-pixel-factor"></a>
### factor (Bad Pix Corr.)
<!-- key: pilatus.bad-pixel-factor; controls: pilBPCfacSpinBox, label_35; also: 4, 5, 6, 7, 10 -->
*Main window › Pilatus tab, the bad-pixel boxes (the factor; the number of passes is [beside it](#pilatus.bad-pixel-iterations))*

The whole-frame bad-pixel pass, run on every frame as it is read, in every workflow (reflectivity, GID, GISAXS, cuts, burns); changing it reads the frames again. A pixel takes the mean of its 4 neighbours when it exceeds both (2 + 2/iterations) × factor × that mean and the frame's floor, (√(the frame's mean) + 2)². Factor: the threshold's multiplier, used when iterations > 0; larger is gentler (1 to 40). Below factor 10 it takes real signal on sparse frames: on sparse high-Qz reflectivity frames, factor 4 removed about half of a real point in 0.2–0.9 % of clean frames (main man's study C62, docs/studies/roi_bad_pixels). For reflectivity the Reflectivity tab's own ROI pass, on the three boxes at factor 10, is the better choice.

<a id="pilatus.roi-fit"></a>
### Fit (ROI close-up)
<!-- key: pilatus.roi-fit; controls: pilRoiFitPushButton -->
*Main window › Pilatus tab, under the ROI panel*

Show the close-up's region again (the boxes and their margin), after a wheel zoom or a drag. A zoom is otherwise kept for the next frame while the region is the same. See [ROI close-up](#pilatus.roi-closeup).

<a id="pilatus.fit-all"></a>
### Fit all
<!-- key: pilatus.fit-all; controls: pilFitAllPushButton; also: 5, 7 -->
*Main window › Pilatus tab, under the frames*

Show the whole frame (on the GID map and GISAXS, the whole map; the GID profiles follow it). The remembered zoom of the frames stays: [Home](#pilatus.home) brings it back.

<a id="prefs.foil-table"></a>
### Foil table
<!-- key: prefs.foil-table; controls: prefFoilTable; also: 4 -->
*Preferences › Absorber foils (the table)*

The foils' units, nominal and calibrated thicknesses and run-to-run spread (read-only). Where the numbers come from: Measured on the owner's reflectivity data, 2025-12 to 2026-10: 389 joins at 10 keV across which Monc/Monp did not change (docs/physics_notes.md, 2026-11-18; docs/handoff_out/02, 03; PHYSICS_ISSUES P28). Hover a column heading or a calibrated value for its meaning and its fit error.

<a id="main.absorber-from-e"></a>
### from E
<!-- key: main.absorber-from-e; controls: absFacEnergyCheckBox; also: 4 -->
*Main window › left panel, beside Absorber Ratio*

Set the absorber factor from the energy of the selected scans (SPEC #W): the calibrated foils at every Al energy, <= 15 keV (field shows "cal"; [Preferences › Calibrated foils](#prefs.calibrated-foils)), or with them off 50 um Al per unit at <= 15 keV, exp(mu/rho rho t) with mu/rho from NIST SRD 126. Untick to type a value. Energy scans use the energy in their header.

<a id="pilatus.full-scale"></a>
### Full scale
<!-- key: pilatus.full-scale; controls: pilFullScalePushButton -->
*Main window › Pilatus tab, beside the colour scale's Min and Max*

The colour scale over the whole range of the selected frames: from their smallest value (the smallest positive one on a log scale) to their largest, the direct beam included, the ends of the sliders. Kept for this kind of frame, like a typed Min and Max, until [Auto scale](#pilatus.auto-scale).

<a id="pilatus.home"></a>
### Home
<!-- key: pilatus.home; controls: pilHomePushButton; also: 5, 7 -->
*Main window › Pilatus tab, under the frames*

Back to the remembered zoom: the last box drawn with the right mouse button (the whole frame if none). The zoom is kept between frames, scans and sessions, and forgotten when another SPEC file is opened (owner, 2026-11-23, Q9). On the GID map and GISAXS: the whole map.

<a id="pilatus.roi-log"></a>
### Log (ROI close-up)
<!-- key: pilatus.roi-log; controls: pilRoiLogCheckBox -->
*Main window › Pilatus tab, under the ROI panel*

Log colour scale of the close-up and log profiles (the default: the reflected beam and the diffuse scattering around it both show, owner F71). The close-up has its own scale, from its signal box; the frame's Log Int is not changed. One setting for both tabs, kept until another SPEC file is opened. See [ROI close-up](#pilatus.roi-closeup).

<a id="pilatus.log-int"></a>
### Log Int
<!-- key: pilatus.log-int; controls: pilLogIntCheckBox -->
*Main window › Pilatus tab, below the frames, beside the colour scale*

Log scale. The default depends on the kind of frame: log for reflectivity, GID and GISAXS frames, linear for the direct beam and dark frames (owner, 2026-11-23, Q8). Your choice is kept per kind, between sessions, until another SPEC file is opened.

<a id="pilatus.max"></a>
### Max (%)
<!-- key: pilatus.max; controls: pilMaxLineEdit -->
*Main window › Pilatus tab, colour scale (the top)*

The top of the colour scale, per Monc and absorber-corrected. Filled automatically ([Auto scale](#pilatus.auto-scale)); a value typed here (Enter) or set with the [slider](#pilatus.max-slider) is kept for this kind of frame until Auto scale or another SPEC file.

<a id="pilatus.min"></a>
### Min (%)
<!-- key: pilatus.min; controls: pilMinLineEdit -->
*Main window › Pilatus tab, colour scale (the bottom)*

The bottom of the colour scale, per Monc and absorber-corrected. Filled automatically ([Auto scale](#pilatus.auto-scale)); a value typed here (Enter) or set with the [slider](#pilatus.min-slider) is kept for this kind of frame until Auto scale or another SPEC file.

<a id="main.norm-badge"></a>
### Monitor normalisation badge
<!-- key: main.norm-badge; controls: normBadgeLabel; also: 2 -->
*Main window › status bar, right (the middle badge: "/ Monc", "/ Monc / gain" or "/ Monc Photons")*

Monitor normalisation, for every tab: the badge says which is in use (Monc counts, no gain correction; Monc counts with the gain correction, M x S / 5 uA/V; or per incident photon, Monc Photons, gain included). Default: Monc with its gain correction (the owner, 2026-11-30). Click: the monitor menu, here on any tab (Monc or Monc Photons, the gain correction, and the SpecPlot's Normalize and per s; see [Monitor, on every tab](#main.monitor-header)). If the open file records no Monc gain (no "#M Monc Gain" line), the tooltip says so: the gain correction then applies no factor to it. The badge is drawn amber when it is not the default.

<a id="main.monitor-header"></a>
### Monitor, on every tab
<!-- key: main.monitor-header; controls: -->
*Main window › the monitor badge's menu, its first heading*

What every reduction divides by when it uses the Monc monitor: spectra, SPEC plots, cuts, GID, frames at one Qz, background-subtracted frames (Ref Patch measures the scale between scans and does not use it). One setting for the whole window.

<a id="pilatus.movie-info"></a>
### Movie frame information
<!-- key: pilatus.movie-info; controls: pilMovieInfoLabel -->
*Main window › Pilatus tab, the movie bar under the frames*

The frame shown: scan, point number, Qz (reflectivity) or 2θ (GID), time since the first frame of the selection (lss_core.timing), absorber setting and monitor counts.

<a id="pilatus.view"></a>
### Movie or tiles
<!-- key: pilatus.view; controls: pilViewComboBox -->
*Main window › Pilatus tab, the movie bar under the frames (the first box)*

How the selected frames are shown. Movie (the default): up to 4 frames side by side as tiles, 5 or more as one large frame that plays (owner, 2026-12-06). Tiles: 4 or 6: that many tiles sampled first to last ("4 of 41 shown"), never more than 6. "Sum All" shows their sum. Kept until another SPEC file is opened.

<a id="pilatus.movie-speed"></a>
### Movie speed
<!-- key: pilatus.movie-speed; controls: pilMovieSpeedComboBox -->
*Main window › Pilatus tab, the movie bar under the frames (the fps box)*

Frames per second of the movie. A step draws only the frame, its boxes and its title (#465): about 0.07 s with the ROI close-up beside it, which is redrawn too, and 0.03 s without it (synthetic frames in a wide window, offscreen), so 10 fps is about the top. Kept between sessions.

<a id="pilatus.roi-per-second"></a>
### per s (ROI close-up)
<!-- key: pilatus.roi-per-second; controls: pilRoiPerSecondCheckBox; also: 4 -->
*Main window › Pilatus tab, under the ROI panel*

Show the numbers (signal S, backgrounds B, net) as raw counts per second: the counts in each box divided by the counting time (SPEC Seconds; summed over the frames when there are several). No monitor and no absorber factor, with the raw counts' own relative errors. That is what saturation and absorber choices are judged by (F20, #192). The close-up and its colour bar stay per Monc, and nothing exported changes. One setting for both tabs.

<a id="prefs.pilatus-ff-legacy"></a>
### PILATUS3: as camserver stored, sqrt errors (legacy)
<!-- key: prefs.pilatus-ff-legacy; controls: prefPilatusFfLegacyCheckBox -->
*Preferences › Reduction options*

Off (default since 2026-12-03, #390, #388): frames of a PILATUS3 whose camserver flat field the reader has (the 200K, S/N 2-0325, at 4.5 keV) get that flat field exactly: FF x round(stored / q). Camserver stores round(q x c) with q the flat field on a 1/1024 grid, so below 34-171 counts per pixel (every count at the module edge) its rounding leaves the flat field unapplied: low-count pixels read up to 1.5 % off (+59 % at the module edge), about +0.3 % for a specular box. Each pixel's error then follows camserver's arithmetic: the counts the counter saw (before the rate correction), times the correction's slope and the flat field, instead of sqrt(value): -1 % to +1.4 % per pixel on NX, +1.7 % at the critical angle where the rate correction is largest. A saturated pixel keeps sqrt(value) (its value is a lower bound). On: the values as stored and sqrt(value) errors, as before. Applies to frames read after the change.

<a id="pilatus.pinhole"></a>
### Pinhole
<!-- key: pilatus.pinhole; controls: pilPinholeCheckBox; also: 5, 6, 7 -->
*Main window › Pilatus tab, below the frames, beside the colour scale*

Pinhole geometry (the default; owner, 2026-11-18): frames at Det_Th > 1 deg get their horizontal angle from the S4-detector distance (#B1 4th number), each column through the pinhole; the vertical angle always uses the sample-detector distance. Untick for the sample-detector distance everywhere.

<a id="pilatus.movie-play"></a>
### Play or pause (movie)
<!-- key: pilatus.movie-play; controls: pilMoviePlayPushButton -->
*Main window › Pilatus tab, the movie bar under the frames (▶)*

Play or pause the movie (also the space bar when the image has the focus). Zoom, colour map and scale stay as they are while it plays; the colour scale is shared by every frame of the selection, per Monc and absorber-corrected (owner, Q-IMG-4).

<a id="main.reject-outliers"></a>
### Reject outliers
<!-- key: main.reject-outliers; controls: pilRejectCheckBox; also: 6, 7 -->
*Main window › left panel, after Sum All*

Leave out of the sum the pixels of a frame that Poisson counting cannot explain from the other frames: cosmic rays, zingers, a flash of a hot pixel (F40). The test is exact for Poisson counts: given a pixel's total over the frames, each frame's count is binomial with that frame's share of the stack's counts. Its false-alarm budget, once in 1000 stacks, is shared over every pixel tested (Bonferroni): with five frames a pixel must stand about 6 σ above the others. Only excesses are left out; a dead pixel is the bad-pixel correction's. A sample that changes during the frames (a burn) is read as outliers where it changes most. Needs [Sum All](#main.sum-all), two or more frames, the ΣN/ΣM sum (not the legacy mean) and no background subtraction. The Messages pane says how many pixels were left out, per frame. The image, GISAXS and the summed cut use it; in scripts exp.cut(..., summed=True, reject=True). Off by default.

<a id="main.background-remove"></a>
### Remove (Background list)
<!-- key: main.background-remove; controls: removePushButton; also: 5 -->
*Main window › left panel, under the Background list*

Take the selected frames out of the Background list. The frames on show are read again with the rows still selected, as counts when none is (#470).

<a id="pilatus.roi-closeup"></a>
### ROI close-up
<!-- key: pilatus.roi-closeup; controls: pilRoiImage; also: 4 -->
*Main window › Pilatus tab, right of the frames (the upper part of the panel)*

The ROI close-up (F71): the frame zoomed to the signal box (white), both background boxes (cyan) and a margin of diffuse scattering around them, on its own colour scale (the top at the 99.9th percentile of the signal box). The boxes are drawn from sumROI's own arithmetic (lss_core.display.roi_boxes): the pixels outlined are the pixels summed. Dashed: the boxes before the peak search (owner, Q-IMG-16). Tinted as on the frames: pixels above the count-rate limits; ×: the direct beam. The whole frame is there: the wheel zooms, a drag pans (kept for the next frame while its region is the same), [Fit](#pilatus.roi-fit) shows the region again. Its [profiles](#pilatus.roi-profiles) are below it.

<a id="pilatus.roi-profiles"></a>
### ROI profiles
<!-- key: pilatus.roi-profiles; controls: pilRoiCanvas; also: 4 -->
*Main window › Pilatus tab, right of the frames (the lower part of the panel, below the close-up)*

The profiles of the [ROI close-up](#pilatus.roi-closeup): each column summed over the signal box's rows and each row over its columns, the boxes shaded and the background level subtracted dotted.

<a id="pilatus.save-image"></a>
### Save image…
<!-- key: pilatus.save-image; controls: pilSaveImagePushButton; also: 5, 7, 12 -->
*Main window › Pilatus tab, under the frames*

Save the view shown as a picture (PNG, PDF or SVG), drawn by matplotlib at 150 dpi: the frames or GISAXS with the same colour scale, zoom, titles and boxes; the GID map with its three profiles in one figure, laid out as on screen, at the map's zoom. How a GID map or GISAXS is resampled in the saved file is a Preference ([Maps in saved figures](#prefs.map-export)).

<a id="main.select-all-frames"></a>
### Select All
<!-- key: main.select-all-frames; controls: imageSelectAllCheckBox; also: 8 -->
*Main window › left panel, above the frame list*

Select every frame (or spectrum) of the selected scans. Ticked by default: each new scan selection selects all its frames and reads them (the owner, 2026-11-30). A click on one frame in the list unticks it and keeps that frame; the next scan selection ticks it again.

<a id="main.sum-all"></a>
### Sum All
<!-- key: main.sum-all; controls: gixSumCheckBox; also: 6, 7 -->
*Main window › left panel, above the frame list*

Sum the selected frames (same Qz): counts and monitors summed, then normalised once, ΣN/ΣM (the pooled estimate; owner, 2026-11-23, F91). With unequal monitors it weights each frame by its monitor, over its absorber and gain factors. The legacy mean of the normalised frames is a Reduction option ([Sum All: average of normalised frames](#prefs.sum-all-legacy)). [Reject outliers](#main.reject-outliers) works with it.

<a id="prefs.sum-all-legacy"></a>
### Sum All: average of normalised frames (legacy)
<!-- key: prefs.sum-all-legacy; controls: prefSumAllLegacyCheckBox -->
*Preferences › Reduction options*

Off (default): Sum All adds the counts and the monitors, then normalises once, Sigma N / Sigma M (owner, 2026-11-23; F91). On: the mean of the frames each normalised alone, as before.

## 4. Reflectivity reduction
<!-- section: 4; manual: 05_reflectivity.md -->

<a id="prefs.monitor-beam"></a>
### Beam change (level 2)
<!-- key: prefs.monitor-beam; controls: monitorDoubt_beam_SpinBox -->
*Preferences › Monitor doubt › Tests and thresholds…*

The beam itself (Monp) changing this much during a point: a dump, a refill. Monc lags and the detector's gate is not the scaler's, so it does not divide out. Level 3 uses the strict value ("Beam change (level 3)" in the same dialog, which is also the glitch test's).

<a id="prefs.patch-between-scans"></a>
### Between-scan error
<!-- key: prefs.patch-between-scans; controls: prefPatchBetweenScansCheckBox -->
*Preferences › Ref Patch*

Joint fit: add to each join's factor error the step that real joins show between two scans and that the overlap fit cannot see (DATA_NEEDS 17c, docs/studies/excess_remedy_real/joins). It is a step from one spot to another, so it depends on whether the sample moved between the scans (Sample_X or Tilt, #375), and on whether the slope changed across the join (the join table's "slope changes"): moved with a changed slope, 3.3 % at Qz 0.05-0.25 1/A when the overlap points are a minute or more apart and 12 % above 0.25; moved otherwise, 0.80 % and 5.6 %; not moved, none below 0.25 and 5.6 % above; none below 0.05 either way. The errors grow; the values barely change (about 1e-4 of R after a second stepped join, whose overlap fit is weighted by the wider errors). The script line says between_scans=True; Help, Error contributions, "Between scans" explains it. On by default since 2026-12-08 (#520; off before). Either way the covariance sidecar gives this step as its optional term "between_scan" (in the patch when this is on, offered when off) so a fit can switch it on or off (#375); its tails are heavier than a Gaussian's.

<a id="main.counting-scale"></a>
### Counting scale
<!-- key: main.counting-scale; controls: countingScaleLineEdit -->
*Main window › Errors pane*

Budget only: the counting part of each reflectivity point's error is multiplied by this (1 leaves it as Poisson). Default 1.08, with the [excess fraction](#main.excess-fraction) below: together they are the within-scan scatter of real points (C112, 17 beamtimes; the owner on #457, 2026-12-08; 1.12 alone before). It does not touch the monitor term, any value, or the misses between scans.

<a id="prefs.monitor-drift"></a>
### Drift (level 2)
<!-- key: prefs.monitor-drift; controls: monitorDoubt_drift_SpinBox -->
*Preferences › Monitor doubt › Tests and thresholds…*

The witness this far off a line through its segment (an EXAFS scan's side of the edge): Monc and the sample parting slowly. Level 3 uses the strict value ("Drift (level 3)" in the same dialog).

<a id="main.error-model"></a>
### Error model
<!-- key: main.error-model; controls: errorModeComboBox; also: 5 -->
*Main window › Errors pane*

Budget (the default since 2026-11-28): the monitor term is applied once to each whole sum, and the counting part is scaled ([Counting scale](#main.counting-scale), [Excess fraction](#main.excess-fraction)).

Legacy: per-pixel monitor term summed in quadrature, the numbers the program always gave (the legacy export files).

<a id="main.error-badge"></a>
### Error model badge
<!-- key: main.error-badge; controls: errorsBadgeLabel -->
*Main window › status bar, right (the first badge: "budget errors" or "legacy errors")*

Error model: the badge says which is in use. Budget applies the monitor's scatter once to each sum and scales the counting part (by 1.08, with an excess of 0.135 % of the net per point, since 2026-12-08, #457; 1.12 alone before); legacy gives the numbers the program always gave. Applies to what is computed from now on. Default: budget (the owner, 2026-11-28). Click: the Errors pane, where the monitor model and the values in use are (the tooltip gives the main ones, for example "budget, Monc Gaussian sigma 0.04 %, counting x 1.08, + 0.135 %"; the full description names the electronics too). The badge is drawn amber when the model differs from the default. See [Error model](#main.error-model).

<a id="main.excess-fraction"></a>
### Excess fraction (%)
<!-- key: main.excess-fraction; controls: excessFractionLineEdit -->
*Main window › Errors pane*

Budget only: a scatter of this fraction of each reflectivity point (in %) is added in quadrature to its error, independent from point to point (0 adds nothing). Default 0.135 %, the median of 17 beamtimes, with the counting scale 1.08: the errors of real points from beamtimes it was not fitted to come out honest up to 1e5 counts per point and a little large above (7-18 %), where 1.12 alone gave too small errors there (#457, C112; the owner chose the median, 2026-12-08).

Caveat: it differs between beamtimes (0 to 0.47 %), so one value is a compromise; it was measured at Qz from 0.04 1/A with signal-to-noise 5 and more. Scan-wide offsets are not in it (the misses between scans).

<a id="prefs.patch-foil-prior"></a>
### Foil prior
<!-- key: prefs.patch-foil-prior; controls: prefPatchFoilPriorCheckBox; also: 3 -->
*Preferences › Ref Patch*

Joint fit: at each join, combine the fitted factor with the absorber ratio of the calibrated foils, each weighted by its error (on by default since 2026-12-02, owner, #395). Not across a slit change (Monc/Monp moved by more than 3 %, or no Monp), nor where the fit and the foils disagree by more than 3 sigma: there the fit alone is used. On real series it moves the factor by more than 1 sigma at 2.4 % of joins and lowers the last scan's level error from 1.96 % to 1.72 % (docs/studies/ref_patch_real). The join table says "joint + foils" where it was used; the covariance sidecar carries the foils' shared errors.

<a id="prefs.patch-auto"></a>
### Known ratio when fit error >
<!-- key: prefs.patch-auto; controls: prefPatchAutoCheckBox; also: 3 -->
*Preferences › Ref Patch (the threshold is the box beside it)*

At a join, use the absorber ratio of the calibrated foils instead of the fitted patch factor when the fit error is above the threshold beside this box, the ratio is at least twice as precise (its error is 3.2 times larger when the overlap is at Qz >= 0.25 1/A), Monc/Monp shows no slit change across the join, and the two agree within 3 sigma. The patch window shows the choice and can undo it.

<a id="prefs.monitor-doubt-level"></a>
### Level (Monitor doubt)
<!-- key: prefs.monitor-doubt-level; controls: prefMonitorDoubtLevelComboBox -->
*Preferences › Monitor doubt*

0 none: nothing left out. 1 steps: the empty and beam-off points, a Monc drop the detector did not follow, and Monc against Monp where the detector confirms it (the default, the owner's since 2026-12-15). 2 drifts: also drifts over 10 %, Monc against Monp unless the detector followed Monc, a beam change over 10 % during a point, glitches, detector spikes. 3 strict: also every Monc drop and every Monc/Monp flag, drifts over 5 %, beam changes over 2 %. The percentages are the dialog's thresholds at their defaults ([Monitor doubt](#prefs.monitor-doubt)).

<a id="prefs.monitor-monc-drop"></a>
### Monc drop
<!-- key: prefs.monitor-monc-drop; controls: monitorDoubt_monc_drop_SpinBox -->
*Preferences › Monitor doubt › Tests and thresholds…*

A Monc drop: its rate this far below the line through its 5 neighbours each side (#559). The step test judges the witness there.

<a id="prefs.monitor-ratio-step"></a>
### Monc/Monp step
<!-- key: prefs.monitor-ratio-step; controls: monitorDoubt_ratio_step_SpinBox -->
*Preferences › Monitor doubt › Tests and thresholds…*

Monc moving against Monp at one point by this much (and 4 times the ratio's own scatter): Monc misread, or the beam moved on S1, which the detector tells apart where it can.

<a id="prefs.monitor-doubt"></a>
### Monitor doubt
<!-- key: prefs.monitor-doubt; controls: prefMonitorDoubtGroup; also: 9, 10 -->
*Preferences › Monitor doubt (the group)*

Points where the monitor or the detector misbehaved, left out of every reduction that applies the rule (lss_core.monitordoubt): Monc against Monp (Monp is upstream of S1), and the detector's own witness (the elastic in the MCA spectra; a reflectivity scan's background boxes). A slit, gain or absorber change between scans flags nothing. The level ([Level](#prefs.monitor-doubt-level)) picks which tests leave a point out; the button "Tests and thresholds..." sets the tests used and their thresholds (per cent of the rate or ratio, ln units x 100): [Monc drop](#prefs.monitor-monc-drop), [Monc/Monp step](#prefs.monitor-ratio-step), [Drift (level 2)](#prefs.monitor-drift) and [Beam change (level 2)](#prefs.monitor-beam), with the level 3 values and the detector spike beside them.

The rule is kept as the preference monitor_doubt (#601). Every reduction of the window and the Experiment layout takes it (Ref Patch, Fit lines and Sum All, GID Patch, burn tests, EXAFS; not the legacy patch) and writes it into its recipe, so a remake leaves out the same points; which points were left out, and why, is said in Messages (#621). The tests, as the small dialog's boxes say: off (Monc below 2000 counts/s: the beam was off; the owner, 2026-12-08), empty (the detector recorded nothing where the monitor counted), step (a Monc drop the detector did not follow, #559), ratio (Monc moving against Monp at one point), beam (the beam itself, Monp, changing during a point), glitch (a beam change at the same energy in several scans of a set), spike (the detector alone jumping at one point), drop (every Monc drop, level 3), drift (the witness drifting off its line, #559) and ratio drift (Monc drifting against Monp).

<a id="main.monitor-model"></a>
### Monitor model
<!-- key: main.monitor-model; controls: monitorKindComboBox -->
*Main window › Errors pane*

Gaussian and Student t values describe the present Monc electronics (SR570 current amplifier + V2F converter); re-measure them if the electronics change. Counting is the third model (f² + (dark/M)² + 1/(g M)). Used by [Budget](#main.error-model).

<a id="prefs.low-background"></a>
### One count more per box below
<!-- key: prefs.low-background; controls: prefLowBackgroundSpinBox -->
*Preferences › Reflectivity errors*

Budget errors (#448, 2026-12-04): when a reflectivity point's two background boxes hold fewer than this many counts each on average, each of its three boxes gets one count more in its counting error, sqrt(S+1 + (L+1 + R+1)/4). Today's error bar alone covers the truth 30-60 % of the time below 1 count per box and 64 % at 3 (aim 68 %), and is 0 when all three boxes are empty; with the count added it covers 65-69 %. Default 3.5: a mean of 3 counts is in, 3.5 is out. 0 turns it off. Values never change, only errors; the legacy model ignores it. Tools, Reflectivity patching, "ref_low_counts" makes the figures (docs/studies/ref_low_counts).

<a id="prefs.orso-header"></a>
### ORSO header
<!-- key: prefs.orso-header; controls: -->
*Preferences › ORSO header (the group: Name and Affiliation)*

The owner the ORSO files (<name>.ort, Reflectivity Export with "+ ORSO") name in their header: typed once, kept between sessions; blank until then. The sample's name comes from the series macro. The Name and Affiliation boxes are written as the owner's name and affiliation in the ORSO header of every .ort file.

<a id="main.patch-badge"></a>
### Patch method badge
<!-- key: main.patch-badge; controls: patchBadgeLabel -->
*Main window › status bar, right (the last badge: "joint patch" or "legacy patch")*

Reflectivity patch factor: the badge says which fit is in use (default: joint). Click: Preferences. See [Reflectivity patch](#prefs.patch-method). The badge is drawn amber when it is not the default.

<a id="prefs.reduction-options"></a>
### Reduction options
<!-- key: prefs.reduction-options; controls: prefReductionGroup; also: 3, 9, 10 -->
*Preferences › Reduction options (the group)*

Which path an action takes where the program has a legacy one and a new one (owner, 2026-11-23, Q13: nothing is removed). Ctrl+click on Ref Patch or on Fit lines runs the other path once and says so in the Messages pane (F86).

<a id="prefs.repeats-legacy"></a>
### Ref Patch repeats: average (legacy)
<!-- key: prefs.repeats-legacy; controls: prefRepeatsLegacyCheckBox -->
*Preferences › Reduction options*

Off (default): repeated reflectivity scans merged in Ref Patch add their counts and monitors, then normalise once, Sigma N / Sigma M (owner, 2026-11-23; F81). On: the equal-weight mean, as before.

<a id="prefs.ref-keep-saturated"></a>
### Ref Patch: keep points with saturated pixels
<!-- key: prefs.ref-keep-saturated; controls: prefRefKeepSaturatedCheckBox -->
*Preferences › Reduction options*

Off (default since 2026-12-03, #388): a point whose signal or background box holds a saturated PILATUS3 pixel (a full counter, found from the camserver header and flat field of the frame: Count_cutoff, and below it where the flat field is under 1) is left out before the patch, with a message: its value is a lower bound, so it would pull the scale factors and fits. Restore all in the patch window brings such points back. On: they are kept, as before. Frames without a camserver flat field in the reader, and the legacy PILATUS3 reading, never flag a point.

<a id="pilatus.to-reflectivity"></a>
### Reflectivity (the Pilatus tab's button)
<!-- key: pilatus.to-reflectivity; controls: pilRefPushButton; also: 3 -->
*Main window › Pilatus tab, beside Ref Patch*

Go to the Reflectivity tab and start a new list there: its Qz list (the selected frames', which it already follows without this button) with the first Qz chosen, and a Ref Patch result on show cleared.

<a id="prefs.patch-output"></a>
### Reflectivity output
<!-- key: prefs.patch-output; controls: prefPatchOutputComboBox -->
*Preferences › Reduction options*

The curve Ref Patch gives, for the plot, the workbook and Export (the data files and the covariance sidecar alike). Stitched (default since 2026-12-03, owner, #379): every join's factor is fitted first, then every measured point is scaled by its scan's factor, and points at the same Qz are averaged by their inverse variance; the error column is the square root of the covariance diagonal. It is the only output whose errors and correlations both come out right (synthetic plans: the averaged chain's overlap points scatter 1.13-1.32 times more than their sidecar says). Every point: the same, with every point kept as measured, so the overlaps hold both scans' points (owner, #341). Averaged chain: each scan is merged into the curve so far, its overlap points averaged with the next scan interpolated, as before 2026-12-03. The patch window always steps through the averaged chain; the output is made when it finishes. The legacy fit and known ratios always give the averaged chain (a message says so). The script line says output=.

<a id="prefs.patch-method"></a>
### Reflectivity patch
<!-- key: prefs.patch-method; controls: prefPatchMethodComboBox -->
*Preferences › Reduction options*

How the scale factor at a join is fitted. Joint fit (default since 2026-11-22): one smooth curve in ln(R/R_F) through both scans, the factor fitted with it, from the overlap and up to 2 points either side; where its chi-squared is poor (p < 0.7) the window shrinks and the order rises until it fits, otherwise its error is inflated. Unbiased where the legacy fit is not (+5.5 % on a thick film's fringes, P1) and with honest errors (the legacy ones are 1.1-4.8 times too small), measured on synthetic scans (tests/tools/ref_patch_gauntlet.py). Legacy fit: scan b interpolated at the overlap points and one ratio fitted, as before; it reproduces older files exactly. Ctrl+click on Ref Patch uses the other fit once.

## 5. GID reduction
<!-- section: 5; manual: 06_gid.md, gid_patching.md -->

<a id="pilatus.gid-menu"></a>
### GID (the actions menu)
<!-- key: pilatus.gid-menu; controls: gidComboBox; also: 3 -->
*Main window › Pilatus tab, left of GID Patch*

More GID actions: GID Patch Relax, Export GID (text files), Form Factor, Save to workbook. [GID Patch](#pilatus.gid-patch) and the worksheet are the buttons beside it.

<a id="pilatus.gid-patch"></a>
### GID Patch
<!-- key: pilatus.gid-patch; controls: gidPatchPushButton; also: 3 -->
*Main window › Pilatus tab, beside the GID menu*

Patch the GID levels of the selected scans into a map (pinhole geometry by default, D40), with the settings of the worksheet beside it. The map is shown here and saved automatically. Greyed out when the selected scans are not a GID series; its tooltip then says what the selection is.

<a id="prefs.map-export"></a>
### Maps in saved figures
<!-- key: prefs.map-export; controls: prefMapExportComboBox; also: 7 -->
*Preferences › Plotting*

How the GID map and the GISAXS view are resampled in a figure saved with Save image… below the Pilatus view: Smooth (default, bicubic, the look before #415), pixels as they are, or as on screen. The saved file takes its time once; the screen keeps the fast draw. Exported data (text, workbook) never pass through this: they are the map's numbers.

<a id="prefs.map-display"></a>
### Maps on screen
<!-- key: prefs.map-display; controls: prefMapDisplayComboBox; also: 7 -->
*Preferences › Plotting*

How the GID map and the GISAXS view are resampled onto the screen. Fast (default since 2026-12-03, #415): each map pixel drawn as it is, the quickest draw (on the NX GID map 0.17 s instead of 0.24 s). Smooth: bicubic interpolation between map pixels, the look before; it smooths the picture and adds no information. Only the picture changes: exported data, cuts and fits read the map's numbers either way. The Pilatus frames are always drawn pixel by pixel (pixels are data, Q-IMG-8).

## 6. Line and area cuts
<!-- section: 6; manual: 07_cuts.md -->

<a id="pilatus.cut-direction"></a>
### Cut direction
<!-- key: pilatus.cut-direction; controls: pilCutDirComboBox; also: 3 -->
*Main window › Pilatus tab, Line/Area Cuts*

Choosing a direction puts its default range in the box: Q H 0:1 (Qz), Q V 1:2 (Qxy); Pix H the rows of the frames read last, Pix V their columns (0:485 and 0:194 on the Pilatus 100K, 487 rows by 195 columns; lss_core.cuts.default_range).

<a id="pilatus.cut-axis"></a>
### x: (the cut's x axis)
<!-- key: pilatus.cut-axis; controls: cutAxisComboBox; also: 3, 7 -->
*Main window › Pilatus tab, Line/Area Cuts, right of the cut direction*

The x axis of the cuts of frames (not of a GID patch): as the image, or the diffuse-scattering axes β, β − α (α from Qz), Qz (vertical cuts) and Qxy (horizontal cuts). The intensities are the same; only x is converted from the pixels (lss_core.cuts; owner, Q-IMG-12). Hover an entry for its formula.

## 7. GISAXS, GIXOS and diffuse scattering
<!-- section: 7; manual: 07_cuts.md, 04_frames.md -->

<a id="prefs.gisaxs-raw"></a>
### GISAXS: raw counts (legacy)
<!-- key: prefs.gisaxs-raw; controls: prefGisaxsRawCheckBox -->
*Preferences › Reduction options*

Off (default): GISAXS sums frames per Monc (Sigma N / Sigma M, F91). On: the raw counts, as before.

## 8. MCA spectra viewing
<!-- section: 8; manual: 08_fluorescence.md -->

<a id="prefs.fluorescence-detector"></a>
### Fluorescence detector
<!-- key: prefs.fluorescence-detector; controls: -->
*Preferences › Fluorescence detector (the group: the seven element boxes, All, Centre and Per-element fits)*

Multi-element detector (7-element Xspress3): the elements summed into one spectrum per point, for plotting and reduction. EXAFS sums all seven; XFNTR uses the central one. Single-element files are not affected. The 7-element detector corrects its own dead time; the 1-element one is corrected here by real/live time (#@CTIME). The "All" button sums all elements (EXAFS); "Centre" takes the central element only, element 1 (XFNTR; owner, 2026-11-19). The element boxes are the elements of the file (#@CHANNEL 1 to 7 in the MCA file). See also [Per-element fits](#prefs.per-element-fits).

## 9. Fluorescence line fits
<!-- section: 9; manual: 08_fluorescence.md -->

<a id="prefs.mca-fit-recommended"></a>
### Choose the fit method from the conditions
<!-- key: prefs.mca-fit-recommended; controls: prefMcaFitRecommendedCheckBox -->
*Preferences › Reduction options*

Off (default): Fit lines runs the reader's fit as set above. On: Fit lines first recognises the spectra's conditions (counts, distance from the excitation scatter, the detector, the energy scale, whether the series changes) from the data, the line, the noise setting, the beam energy and the escape setting, then looks up the fit bench's rule table (built from the bench's tuning half; docs/studies/fitbench/rules.md) for the experiment type (one spectrum: a single spectrum; spectra whose Qz varies: an XFNTR curve; else a series in time), and tries its choice, then its fallbacks in order, running the first that is one of the reader's own fits (width from the detector or the sum, escapes stripped or not, Poisson or data weights). A fit with the width from the detector is used only once you have set the detector noise in the Fit options (the default 0.12 keV is an assumption; until then the detector is not recognised either). The Bayesian and template fits, PyXRF and tuned PyMca are not in the reader (a template fit also needs a measured blank), so each cell of the table ends with the best of the reader's own fits by the same rule; only where that too fails does the reader's fit as set run. The type, the method, what was tried and why are in the fit list's tooltip; the Script recipe records the fit that ran, with the table's error scale where it is not 1. It is off by default (the owner, 2026-12-06, #485, after the comparison of #484: on the 10 keV water blanks its series read worse than the reader's fit, #488). The table is the one this version ships. Its score on the bench's held-out half is in docs/studies/fitbench/recommender.md, the row "the reader's option" (recommender:type=.../reader=1, which runs this same function); the row "the bench's recommender" runs methods the reader does not have.

<a id="prefs.mca-fit-data-weights"></a>
### Fit lines: data weights (legacy)
<!-- key: prefs.mca-fit-data-weights; controls: prefMcaFitDataWeightsCheckBox -->
*Preferences › Reduction options*

Off (default since 2026-11-24): Fit lines fits each spectrum's line heights by Poisson maximum likelihood, the model weighting the points (F90 P1; synthetic, study B: unbiased from about 60 counts, within 0.2 % of the old weighting at 10^4). On: least squares weighted by each spectrum's error bars, as before; that reads a weak line low by about 19 counts (-23 % at 100 counts, -5 % at 400; docs/reports/mca_fit_demo.md).

<a id="prefs.mca-pymca"></a>
### Fit lines: PyMca beside (SNIP 0.15 keV)
<!-- key: prefs.mca-pymca; controls: prefMcaPymcaCheckBox -->
*Preferences › Reduction options*

Off (default). On: Fit lines also fits each spectrum with PyMca (a SNIP background 0.15 keV wide, 15 channels of 10 eV and as many more as the detector's channels are finer; the whole line family at PyMca's ratios, scatter and escapes; the element named from the line fitted) and shows the main line's area beside the reader's fit, the same quantity: Kα1 + Kα2 (or Lα), not the family's (#352: Cu K's family is 1/0.88 of its Kα doublet; on a synthetic Cu K spectrum with 5 eV channels a fixed 15 channels read more than 10 % low, the strip in keV within 2.5 % of 10 eV channels). Triangles, "PyMca" in the list, _flu_pymca.txt. The reader's fit stays the value plotted, merged and exported. Why (the tuned shootout, C78): on real scatter PyMca SNIP 15 is as accurate as the reader's fit (25 of 96 conditions each), better with real line shapes and at 6.1 keV, worse at 10 keV (0 of 16), and its error bars are up to about 1.4x too small; on synthetic spectra the reader's fit leads. Needs PyMca5 installed. Owner, 2026-11-29: an option only. See [PyMca beside: each spectrum alone](#prefs.mca-pymca-each).

<a id="prefs.mca-fit-legacy"></a>
### Fluorescence fit: legacy Fit dialog
<!-- key: prefs.mca-fit-legacy; controls: prefMcaFitLegacyCheckBox -->
*Preferences › Reduction options*

Off (default): the MCA tab's Fit lines runs the line fit (lss_core.fitcore.peaks), and the legacy Fit, Fit All and Accept buttons are hidden. On: Fit runs the legacy fit dialog, and those buttons show (owner, 2026-11-23: one Fit action, the switch picks).

<a id="prefs.per-element-fits"></a>
### Per-element fits
<!-- key: prefs.per-element-fits; controls: prefMcaElementsCheckBox; also: 8 -->
*Preferences › Fluorescence detector*

On (default): the MCA tab gets a row to choose the detector elements for this SPEC file (saved in its workbook, with the Preferences elements above as the default) and four view switches, and Fit lines fits the sum first and draws it, then each chosen element. Single-element files are not affected. The numbers of the sum, the "fluorescence" workbook rows and _flu.txt are the same as with this off; the elements add the workbook kind "fluorescence elements" and the export files _flu_combined.txt and _flu_elements.txt. The method is fitbench's (lss_core.fitcore.elements, xrf-fitbench#50): at every point the sum's line is fitted with nothing held, then each element's line is started from it and fitted free too, weighted by the files' dead-time factors. An element's intensity is its line's area over its own channel width; the combined result is the elements' intensities added, errors in quadrature. The method is named in every view and file. Stop fitting while the elements are fitted stops only them: the sum stays. On by default since it passed the test on real seven-element runs (owner, 2026-12-10).

<a id="prefs.mca-pymca-each"></a>
### PyMca beside: each spectrum alone
<!-- key: prefs.mca-pymca-each; controls: prefMcaPymcaEachCheckBox -->
*Preferences › Reduction options*

Off (default): PyMca beside fits with the series step, as the reader does: its fit of the series' sum fixes the line shapes and the continuum, and each spectrum gets the amplitudes (the like-for-like shootout, C83: on real scatter 30 of 96 conditions accurate, honest error bars). On: each spectrum fitted alone (C78: 25 of 96). Use it for series where the line changes a lot, as an XFNTR curve, where the series step reads the worst point up to 27 % off against 9 % alone (owner, 2026-11-29: both offered, the series step the default).

## 10. Burn tests, dynamics and dose
<!-- section: 10; manual: 09_burn_tests.md -->

<a id="prefs.burn-legacy-tab"></a>
### Burn test: show the Legacy tab
<!-- key: prefs.burn-legacy-tab; controls: prefBurnLegacyCheckBox -->
*Preferences › Reduction options*

Off (default): the burn dialog shows its Trends tab only. On: also its Legacy tab, the original plots (owner, 2026-11-23, Q-BURN-4). The REF button and the GID list still open it.

<a id="prefs.worker-processes"></a>
### Fits on worker processes
<!-- key: prefs.worker-processes; controls: prefWorkerProcessesCheckBox; also: 4 -->
*Preferences › Reduction options*

On (default, #424): many small fits run on worker processes that start in the background when the program opens: the burn test's frames, and the 100 replicates of the σ_Q bootstrap that the reflectivity export's covariance and its error budget make (#411). Several at once (each fit runs in Python, so threads cannot share them out; on 4 warm processes such fits ran 3.8x faster). The numbers are the same, bit for bit, and come back in order, so the burn's plots fill in as before. Each process holds its own numpy and scipy, about 60-100 MB. How many: the CPUs less one, at most 4; the variable LSS_READER_PROCESSES sets another number (0: none). Off: these fits run one by one in the window's own process and the worker processes are stopped.

## 11. Timeline and comparing results
<!-- section: 11; manual: 10_timeline_compare.md -->

## 12. Plots and plot options
<!-- section: 12; manual: 12_plots.md -->

<a id="prefs.line-weight"></a>
### Line weight
<!-- key: prefs.line-weight; controls: prefPlotLineWeightComboBox -->
*Preferences › Plotting*

How heavy the lines of the 1D plots are (owner, 2026-12-09): the data lines, error bars, fit and reference lines, on screen and in the figures saved from them. The weight scales them all together; the default is 2.0 (the atlas style with lines 60 % heavier than its prototype), 1.6 the thinner look before. The MCA spectra panel and the images keep their own widths, and the widths set per curve in Plot options still win. Plots in the tabs are redrawn; the ROI close-up and the plots in other windows take it at their next draw. Only the drawing changes, no number.

<a id="main.plot-options"></a>
### Plot options
<!-- key: main.plot-options; controls: plotOptionsToolButton -->
*Main window › the tab bar's right corner*

The plots of the tab on show: font size, major and minor ticks, tick direction, ticks on all sides, grid (F112). Each tab keeps its own, between sessions; "as drawn" leaves a plot as the reader draws it. The button shows a star when some are set for the tab (the tooltip says so). A tab with no plots has nothing to set, and its tooltip says that.

## 13. Scripts, tools and studies
<!-- section: 13; manual: 13_scripts_tools.md -->

## 14. Glossary
<!-- section: 14; manual: glossary.md -->

The terms are in [the glossary](glossary.md); the reader's Addendum window shows them here.
