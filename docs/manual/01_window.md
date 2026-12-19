# 1. The window

[Contents](README.md) · next: [Normalisation, absorbers and errors](02_normalisation.md)

![The window with the NX school file open, its areas named](../gui/screens/00_overview_annotated.png)

## Starting the reader

- **Windows, packaged build:** unzip the release's `LSS_Reader-2.0.0-Windows.zip` anywhere and run `LSS_Reader.exe` in the
  folder. Nothing else needs installing.
- **macOS, packaged build:** unzip and open `LSS_Reader.app`. It is not signed yet, so the first time,
  right-click it and choose Open.
- **From the source:** `pip install -r requirements.txt`, then `python LSS_Reader.py` from the repository
  folder (the program finds its window layouts and icons relative to that folder).

The window is wide. On a laptop screen, maximise it; the panes at the bottom can be hidden from the View
menu to give the plots room.

## Opening a SPEC file

**File → Open Spec File** and choose the file. The reader then:

- reads every scan (`#S` line) and its parameters;
- finds the detector data in the fixed folders beside the SPEC file: Pilatus frames in `pilatus/`
  (`<spec>_SCAN-<n>_<frame>.tif`), the frames of a Pilatus 1M scan (one whose header has a `#B5` line) in
  `pilatus1m/`, and MCA spectra in `vortex/` (`<spec>_<n>_mca`). Both Pilatus kinds can be in one file. If
  a folder the file needs is not there, a folder chooser asks where it is, once;
- recognises the **series**: the scans one experiment macro took together;
- takes the workbook's write access if no other reader has it (see [below](#two-readers-on-one-file)),
  and opens its per-file log;
- ticks **Live**, so that what SPEC writes next is read by itself ([below](#live-mode)).

While the file, frames or spectra are read, a small loading window with **Abort** opens over the selected
scans in the scan list (not over the plots), and the status bar shows the same progress.

A file that is not a SPEC file (it does not start with `#F`) is refused with a message, and nothing
changes. Repeated scan numbers, a scan whose `#L` line names more or fewer columns than its rows hold, and
a last data line that SPEC is still writing are all read as far as they can be, with one message each.

**Update Specfile** reads the file again after SPEC has written more, without resetting the window. With
**Live** ticked (the default) this happens by itself ([below](#live-mode)).

**Double-click a scan** to open its details: the scan's lines from the SPEC file and a digest of the
detector, energy, absorber, sample position, Q, slits and direct-beam pixel.

## The left panel

![The left panel with the reflectivity series chosen](../gui/screens/10_leftpanel_series_chosen.png)

From top to bottom:

- **Series** (the drop-down above the scans). Each series of the file, as "kind done/planned (status):
  S# scans", for example "reflectivity 4/?: S# 6-9". Choosing one selects its data scans in one action;
  alignment scans taken between them are not selected. The series come from the file's `#U Series` lines
  where the macros write them, and are otherwise guessed:

  | Kind | Guessed from |
  |---|---|
  | reflectivity | L scans whose Qz ranges move up and overlap |
  | gid | consecutive `ascan dth` scans with images |
  | xfntr | L scans marked `#V` |
  | energy | `escan` scans |
  | burn | `ascan ih` scans that do not move |

  "?" means the file does not say how many scans were planned. The status is complete, partial (a scan
  stopped early), aborted, or still being written. The item's tooltip says how the series was found and
  what is missing.

  An **sh scan** (an `a2scan` of `sh` and `oh` over a range) is an alignment scan of its own kind. Where
  the file has no `#U Series` lines it belongs to the series after it, since it is usually taken just
  before the experiment; one taken between two scans of a series stays in that series. The series'
  tooltip lists it as "N (sh)". An sh scan with no series after it joins the one before it, or else is
  listed as an "alignment" series of its own. In the NX school file, sh scans 4 and 5 belong to the
  reflectivity 6–9.

- **Whole series** (ticked by default). Clicking any scan of a series selects all its data scans.
  Ctrl-click still removes one; alignment scans are selected alone; scan numbers you type are never
  widened. Untick it to select scans one at a time.

- **The scan list.** One row per scan. Scans that belong to a series are faintly tinted by kind: blue
  reflectivity, green GID, orange XFNTR, purple energy scan, red burn, grey for the alignment scans taken
  within a series. Hover a row for its series, its place in it ("scan 2 of
  4") and its status; an sh scan's row says "sh scan (alignment)".

- **The next step** (a button under the scan list). It names the reduction that fits the selected scans,
  for example "▸ Ref Patch   S# 6-9" for the NX reflectivity; "▸ GID Patch" for a GID series,
  "▸ Burn test" for a burn scan, "▸ Fit lines" for XFNTR. A click does what that reduction's own button
  does, on the selected scans; its tooltip says why it is offered. It is hidden when the selection is of
  no known kind or mixed, and it never runs anything by itself.

- **Absorber Ratio** with **from E**. The transmission factor per absorber unit, used to undo the
  absorbers ([chapter 2](02_normalisation.md#absorbers)). With **from E** ticked (the default) it follows
  the energy of the selected scans and reads "cal" when the calibrated foils are in use.

- **The frame list** (labelled "Pilatus:" or "Vortex:" after the detector). The frames or spectra of the
  selected scans, each with its scan (S#), frame (F#), Qz, Qx and absorber ("Abs=n", or "Abs=?" when the
  setting cannot be read); a Pilatus 1M frame says "Pilatus 1M" at the end of its row. **Select All** is
  ticked at every new scan selection, so all the frames or spectra of the scans are selected and read at
  once. Click one frame to look at it alone: Select All unticks, and the next scan selection ticks it
  again. **Sum All** adds the selected frames into one, and **Reject outliers** beside it leaves cosmic
  rays and the like out of that sum ([chapter 4](04_frames.md#summing-frames)).

- **Background**, **Fac**, **Ignore -ve** and the background list: frames to subtract from the others
  ([chapter 4](04_frames.md#background-frames)). **Remove** takes the selected frames out of that list.

The panel opens with the scan list and the frame list equally high and the background list four rows
high. Both lists grow with the window until you drag one of the dividers between them.

## The tabs

Each tab holds one kind of work:

| Tab | For | Chapter |
|---|---|---|
| SpecPlot | Any column of a scan against any other; alignment, sample height | [3](03_specplot.md) |
| Pilatus | The frames of the selected scans, and the buttons that start every image reduction | [4](04_frames.md) |
| GID | A GID burn's first and last frames and the fits of their line cuts | [6](06_gid.md#the-gid-tab-static-angle-gid-scans), [9](09_burn_tests.md#a-gid-burn-the-gid-tab) |
| Burn test | The burn test: every frame measured, the trends, the models compared | [9](09_burn_tests.md) |
| Reflectivity | The counted box per frame, the patched curve, R/R_F, Export | [5](05_reflectivity.md) |
| Line/Area Cuts | Cuts of frames and of GID maps, and their peak fits | [7](07_cuts.md) |
| MCA | Fluorescence spectra, their sums and line fits | [8](08_fluorescence.md) |
| Plot | Any text files from disk, overlaid | [12](12_plots.md) |
| 2D_Plot | x y z map files from disk | [12](12_plots.md) |
| Dynamics | A run of alternating GID and MCA steps on one time axis: line cuts, fitted peaks and the fluorescence line; select the run's scans and press Use selected scans | its tooltips |
| Compare | Every reflectivity saved for this file, overlaid | [10](10_timeline_compare.md) |
| Timeline | The whole session on one time axis | [10](10_timeline_compare.md) |

The tab labels use the menu bar's font size, and the plots' text follows the tabs.

**Which tab comes to the front.** Selecting scans brings SpecPlot to the front. When their frames have
been read, the window stays on SpecPlot for a reflectivity or an sh scan, opens the GID tab for a GID
burn, and opens the Pilatus tab for other frames (GID scans, GISAXS). With the GID tab on show, a new frame
selection leaves it there. Changing the monitor normalisation never changes the tab.

**Hidden tabs are drawn when shown.** A plot on a tab that is not in front is not drawn until you show
its tab, so selecting scans and frames is faster (on the NX file, one frame in about 0.04 s instead of
0.24 s). The price is a short wait, about 0.2 s for the Pilatus frames, the first time you look at the tab
after a change. Pictures saved with a toolbar's Save are drawn in full either way. The frame movie also
waits for its tab: it starts when the Pilatus tab is shown and pauses when you leave it.

**Greyed-out buttons.** On the Pilatus tab, Reflectivity and Ref Patch need a reflectivity series, GID
Patch and the GID menu a GID series, and Burn Test a burn scan. When the selected scans are all reflectivity,
all GID, all burn or all GISAXS, the tools for other kinds are greyed out, and their tooltip says what they
need. With a mixed selection, or any other kind, everything stays enabled.

**Plot options...**, at the right end of the tab bar, sets the look of the plots on the tab on show:
fonts, ticks, grid, legends, line widths, labels and ranges ([chapter 12](12_plots.md#plot-options)).

**Docked windows.** The GID worksheet and the fit options of the cuts open on the right of the tab area. (The
MCA tab's fit options are its own Fit setup sub-tab, [chapter 8](08_fluorescence.md#fit-setup).) Close hides one; drag its title bar to another edge, or double-click it to float it as a
separate window. (The burn test, docked under the tabs until 2026-11-30, is now the Burn test tab.)

## The panes at the bottom

**Messages**, **Script** and **Errors** sit under the tabs, so the lists on the left keep the window's
full height. All three are hidden at first; show them from the **View** menu, which remembers your choice.

- **Messages** says what each action did, what it could not do, and why, with the time of each message.
  It never opens by itself: the latest warning or error stands in the status bar's message row
  ([below](#the-status-bar)), and **Messages ▴** there opens the pane. Notices ("Saved to the workbook")
  go to the pane too, and show for a few seconds in the status bar.
- **Script** shows each reduction as a line of Python, so you can repeat it in a script
  ([chapter 13](13_scripts_tools.md)).
- **Errors** chooses the error model ([chapter 2](02_normalisation.md#the-error-model)).

**View → Residuals above fits** adds a small panel above every plot that shows a fit: the residuals
(data − fit)/σ of the fitted points, and χ²/dof in the legend. For a good fit with the right error bars
the points scatter about zero, mostly within ±2. A wave, a slope or a run on one side means the model
misses something; a spread much wider than ±2 means the model or the errors are wrong. Off by default;
kept between sessions.

## The status bar

From left to right:

- **Notices for a few seconds:** what was saved, where an export went.
- **Progress and Cancel**, while something long runs: a short label ("Reading Pilatus images", "Fit
  lines", "GID patch", "Burn test S# 14", "Remaking 2 results"), a bar with the percent done (a moving bar
  when the total is not known) and **Cancel**. With several tasks the oldest is shown, with "(+N more)";
  the tooltip gives the time taken and the time left. Cancel stops the task after the step under way (a
  frame, a spectrum, a level) and leaves the window as it was: use it when a fit or a patch was started by
  mistake. Fit lines runs in the background, so the window stays usable meanwhile; pressing it again
  while it runs is refused with a notice. The progress has a fixed place, so nothing in the window moves
  when it appears.
- **The message row:** the latest warning or error, in dark red. A red dot beside it flashes twice when a
  new one arrives. Hover for its whole text and time. **Messages ▴** opens the Messages pane, larger, with
  every message of the session; click it again to close the pane.
- **State badges:** three short labels for the settings that change numbers everywhere: the error model
  ("budget errors"), the monitor normalisation ("/ Monc / gain") and the reflectivity patch method
  ("joint patch"). A badge drawn amber is set away from its default. Hover for the detail. Click the error
  badge for the Errors pane and the patch badge for Preferences; the monitor badge opens a menu right
  there, on any tab, with the monitor choices ([chapter 2](02_normalisation.md#the-monitor)).
  **File → Preferences → Layout** shows the badges always, only when not at the default, or never.
- **The yellow "read-only" light**, when another reader has the workbook ([below](#two-readers-on-one-file)).

## Live mode

**Live** (beside Update Specfile) is ticked when a SPEC file opens. Every 5 seconds the reader checks the
SPEC file, the Pilatus folder and the latest fluorescence scan's MCA file, and reads anything new without
resetting the window. Untick it to stop; the next file then opens without it, until you tick it again.

When something new arrives:

- New scans and points appear. A selection that was a whole series grows with the series; any other
  selection stays as it was. The tab, the SpecPlot axes and the frame selection are kept (if all frames
  were selected, the new ones join). A frame whose image has not reached the disk yet waits for it.
- **Saved results are remade.** A result in the workbook whose series has gained scans, or whose scans
  have gained points, is made again from the recipe stored with it and saved as a new version marked
  "live"; the old version is marked superseded. If it is the result on screen (the reflectivity, the MCA
  integrals, an open burn test, the GID map), the new one replaces it there. Remakes run in the
  background; the window stays usable. Frames you left out of a result stay out of its remakes.
- A result that cannot be remade (one reduced from background-subtracted frames, for example) is only
  marked out of date.
- A live update or a remake never runs in the middle of a frame read: it waits for the read to end.
- Live mode stops by itself when the series it follows writes that it is complete (if the macro writes
  series lines); otherwise untick it. Stopping by itself does not change whether the next file opens with
  Live ticked.

## Two readers on one file

Only one reader at a time writes a SPEC file's workbook: the first to open the file. A small `.lock` file
sits beside the workbook while it is open. A second reader of the same file works normally but saves
nothing (results, notes, masks) and says so; it shows a yellow **read-only** light at the right of the
status bar, whose tooltip names who has the file open.

- **File → Give up the workbook's write access:** this reader stops saving, and the next reader takes the
  access. It then shows the light itself and does not take the access back on its own.
- **File → Ask for the workbook's write access** (or right-click the light): takes the access if it is
  free; otherwise the reader holding it is shown your request, with Release and Keep.
- A reader that crashed or went to sleep loses the lock after 3 minutes. The read-only reader tries every
  30 seconds.
- Results made while read-only are not saved afterwards: redo them once you have the access.

## Preferences

**File → Preferences** holds the settings kept between sessions, in one window: a table of groups in three
columns, with the explanations in the tooltips. Reduction options and Monitor doubt are the first column;
Absorber foils and Ref Patch the second; Reflectivity errors, Saving, ORSO header, Layout and Plotting the
third. The MCA fit's settings and the detector elements summed are not here: they are on the MCA tab's Fit
setup sub-tab and its Data strip ([chapter 8](08_fluorescence.md#fit-setup)).

| Group | What it sets |
|---|---|
| Reduction options | For each action with an old and a new method, which one it uses; the reflectivity output; the PILATUS3 reading; fits on worker processes ([chapter 2](02_normalisation.md#old-and-new-methods)) |
| Absorber foils | Whether the calibrated foil thicknesses are used, at every energy of the aluminium foils ([chapter 2](02_normalisation.md#absorbers)) |
| Ref Patch | When a join uses the foils' known ratio instead of its fitted factor; the foil prior; the between-scan error, on by default ([chapter 5](05_reflectivity.md#the-known-ratio)) |
| Reflectivity errors | "One count more per box below" N background counts per box (3.5 by default; 0 turns it off): a point whose background boxes hold fewer counts than that gets one count more in each box's counting error, so its error bar is not 0 or too small. Values never change; the legacy error model ignores it |
| Monitor doubt | The monitor rule: which points are left out where the monitor or the detector misbehaved (level 0 to 3), and its tests and thresholds. The MCA tab can keep a level of its own ([chapter 8](08_fluorescence.md#the-data-strip)) |
| Saving | Whether Save asks for a note, whether reductions save themselves, and whether a file's own settings come back when it is opened ([chapter 11](11_saving.md)) |
| ORSO header | The name and affiliation written in the header of the `.ort` files ([chapter 5](05_reflectivity.md)) |
| Layout | The state badges; the new-layout prototype |
| Plotting | How maps are drawn on screen and in saved figures ([chapter 12](12_plots.md#maps-on-screen-and-in-saved-figures)) |

The **ngui (new layout, prototype)** box in the Layout group opens a second window with a sketch of a
proposed layout. Nothing in it works; its tooltips say where each control lives today.

Preferences are kept in `~/.lss_reader/preferences.json`. The display settings of the Pilatus tab (zoom,
colour map, scale) are kept too, but are reset when another SPEC file is opened. Five settings that used to
be forgotten at a restart are kept now: the Timeline tab's Dose box and its Environment column, the Reflectivity
Export's "+ legacy" box, the burn options' estimator once you have chosen it, and whether a GID patch starts
in the background (set in the preferences file only). (A 'stretched' estimator
chosen before 2.1.5 reads as 'separated' until you pick it again.)

**Fits on worker processes** (Reduction options, on by default) starts a few worker processes in the
background when the program opens. Many small fits then run on them at once: a burn test's frames, and
the σ_Q bootstrap behind a reflectivity export's covariance. The numbers are the same, bit for bit; long
burns run about 3 times faster on 4 CPUs. Each process takes about 60–100 MB of memory. Untick it to stop
them; the fits then run one by one.

### Switches outside Preferences

A few settings are environment variables, set before the program starts. Most users never need them.

| Variable | Default | What it does |
|---|---|---|
| `LSS_READER_PROCESSES` | the CPUs less one, at most 4 | How many worker processes; 0 starts none |
| `LSS_READER_WORKERS` | the CPUs, at most 8 | How many threads read frames from a network drive and map the GID levels; 1 turns threads off |
| `LSS_READER_LIVE_AT_OPEN` | 1 | 0: Live is never ticked by itself when a file opens |
| `LSS_READER_GID_AUTO_BURN` | 1 | 0: selecting a GID burn does not start its burn test by itself |
| `LSS_READER_DRAW_HIDDEN` | 0 | 1: every plot is drawn at once, also on hidden tabs, as before 2026-12-03 |
| `LSS_READER_PREFS` | `~/.lss_reader/preferences.json` | Another preferences file |

## Logs

- **Per file:** `<SPEC file>.reader.log` beside the SPEC file (or under the log folder below, if the SPEC
  file's folder cannot be written; a message says so).
- **Per session:** `~/.lss_reader/logs/session-<date>-<time>-<pid>.log`, with a `.fault.log` beside it
  after a hard crash.

The logs hold every message and the details messages leave out. Send them with a bug report.

## Menus

| Menu | Items |
|---|---|
| File | Open Spec File; Export all... ([chapter 11](11_saving.md)); Preferences...; Give up / Ask for the workbook's write access; Quit (Ctrl+Q) |
| Calculations | g_l2, g_l3, abs ratio ([chapter 3](03_specplot.md#the-calculations-menu)) |
| View | Messages, Script, Errors; Residuals above fits; Experiment layouts (prototype)... |
| Tools | Demonstrations and figures, by area; All tools… ([chapter 13](13_scripts_tools.md#the-tools-menu)) |
| Help | Error contributions... (every part of the error bars, with example figures); Documentation (opens the quick start); About |

**View → Experiment layouts (prototype)...** opens, beside the main window, a prototype of a layout by
experiment type on the open SPEC file. Only its Reflectivity pages reduce data; the rest are mock figures
and labels that say where each function lives today. This window is unchanged by it.

Quitting loses nothing: results are already in the workbook.
