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

<a id="main.ask-write-access"></a>
### Ask for the workbook's write access
<!-- key: main.ask-write-access; controls: actionAskWriteAccess -->
*Main window › File menu; also the right-click menu of the yellow read-only light*

Take the workbook's write access when it is free, else ask the reader that holds it to give it up: that reader is shown your request with Release and Keep. This reader takes the access once it is given up (tried every 30 s). See also [Give up the workbook's write access](#main.give-up-write-access).

<a id="main.export-all"></a>
### Export all...
<!-- key: main.export-all; controls: actionExportAll -->
*Main window › File menu*

Write saved results of this SPEC file's workbook to files, several at once, in the formats you tick, into the extracted_data folder beside the SPEC file (made if missing). The files are written from the saved results (#286), so nothing is reduced again; each export is recorded in the workbook. Added at the owner's request (#287, 2026-11-30).

<a id="main.give-up-write-access"></a>
### Give up the workbook's write access
<!-- key: main.give-up-write-access; controls: actionGiveUpWriteAccess -->
*Main window › File menu*

Stop saving to this SPEC file's workbook, so that another reader of the same file can take it over (D1; the owner: one click). This reader then shows the yellow light and saves nothing until File › [Ask for the workbook's write access](#main.ask-write-access).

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

<a id="main.quit"></a>
### Quit
<!-- key: main.quit; controls: actionQuit -->
*Main window › File menu*

Close the reader (Ctrl+Q). Results are already saved in the workbook.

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

<a id="prefs.start-window"></a>
### Starts in
<!-- key: prefs.start-window; controls: prefStartWindowComboBox -->
*Preferences › Layout*

The window the reader opens at start: the Experiment layout (the default since the flip, 2026-12-24) or the old GUI. The other window is one click away in the View menu (Switch to the old GUI, Switch to the Experiment layout), and that switch also changes this setting, so the reader starts where you left it. Started from a command line, `--old-gui` opens the old GUI for that start only and changes nothing here. When the Experiment layout opens, the old window is built and hidden behind it: they share the preferences and the open SPEC file follows a switch. Closing the window on show ends the program.

<a id="main.whole-series"></a>
### Whole series
<!-- key: main.whole-series; controls: seriesWholeCheckBox, expWholeSeriesCheckBox -->
*Main window › left panel, beside the Series list; Experiment layout › the Data dock's scan list*

On (default): clicking a scan that belongs to a series selects all the data scans of that series (Ctrl-click still removes one; alignment scans are selected alone). Off: scans are selected one by one, as before. Typed scan numbers are never expanded.

<a id="main.documentation"></a>
### Documentation
<!-- key: main.documentation; controls: actionDocumentation -->
*Main window › Help menu*

Open the quick-start guide (docs/manual/quick_start.md: open, reduce, export; it links the scripting guide and the list of every control); from a packaged build without the docs folder, its page on GitHub.

<a id="main.experiment-layouts"></a>
### Switch to the Experiment layout
<!-- key: main.experiment-layouts; controls: actionExperimentLayouts -->
*Main window › View menu*

Shows the Experiment layout, maximized, instead of this window (the old GUI), and keeps the choice: the next start opens the layout ([Starts in](#prefs.start-window)). The SPEC file open here is opened in the layout when it has none or another. This window stays built and hidden behind it, so both keep sharing the preferences; the layout's View › Switch to the old GUI brings it back. Closing the layout ends the program, this window's own closing work included. The layout reduces Reflectivity, GID, Fluorescence, GIXOS and diffuse, GISAXS and Alignment for real (docs/gui/experiment_layout.md); what it does not host yet is listed in docs/gui/parity.md.

<a id="main.view-errors"></a>
### Errors (View menu)
<!-- key: main.view-errors; controls: -->
*Main window › View menu*

Show or hide the Errors pane, under the tabs. Hidden by default; the choice is kept between sessions. Messages never opens by itself: the latest warning stands in the status bar's message row, and Messages ▴ there opens the pane.

<a id="main.view-messages"></a>
### Messages (View menu)
<!-- key: main.view-messages; controls: -->
*Main window › View menu*

Show or hide the Messages pane, under the tabs. Hidden by default; the choice is kept between sessions. Messages never opens by itself: the latest warning stands in the status bar's message row, and Messages ▴ there opens the pane.

<a id="main.view-script"></a>
### Script (View menu)
<!-- key: main.view-script; controls: -->
*Main window › View menu*

Show or hide the Script pane, under the tabs. Hidden by default; the choice is kept between sessions. Messages never opens by itself: the latest warning stands in the status bar's message row, and Messages ▴ there opens the pane.

<a id="exp.placeholder"></a>
### A placeholder control (Experiment layout)
<!-- key: exp.placeholder; controls: -->
*Experiment layout › a page whose experiment has no model, the bulleted labels of its left column*

A label standing for a control of the planned layout (docs/gui/experiment_layout.md): nothing is built behind it. Prototype: a placeholder for the control. The line under it, "today:", says where its function lives now in the main window.

<a id="exp.session.data-tree"></a>
### Data: series, routed by kind
<!-- key: exp.session.data-tree; controls: expDataTree -->
*Experiment layout › the Data dock, left of the pages*

The scans of the session as the scan identification sees them (lss_core.series), each under the experiment it goes to. Double-click: its page. Status: new, queued, reducing, reduced (result and version), failed (the reason in its tooltip), mock (its experiment has no model: a mock page, nothing is reduced). Shown when [Series selector (new)](#exp.session.series-selector) is ticked; else the Data dock shows [the scan list](#exp.session.scan-list).

<a id="exp.session.scan-list"></a>
### Scans, as in the old GUI
<!-- key: exp.session.scan-list; controls: expScanListWidget -->
*Experiment layout › the Data dock, left of the pages (its default)*

The scans of the SPEC file in file order, one row each with its SPEC scan line, as in the old GUI's scan list (the owner, 2026-12-23: the old sequential list is preferred for now). Each row's tooltip names its series and its role in it, and a faint tint gives the series' kind. Select scans (click, Shift, Ctrl) and, a moment later, they are put on show on the page of the series they belong to, as a double-click on that series in the series selector does: the page is shown when it is another experiment's or a Dynamics page. Scans outside every series go to the experiment on show. With Whole series ticked, clicking a scan selects all the data scans of its series (the same tick and preference as the old GUI's). The list follows the series on show of the page on show. It is the one place scans are chosen: the pages have no Input box (the owner, 2026-12-23: "Dock only, wider"), and the dock opens as wide as its longest scan line, so no line is cut. On GIXOS & diffuse, which has no routed series, the scans selected go to GIXOS whatever series they belong to.

<a id="exp.session.data-dock-action"></a>
### Data dock (View menu)
<!-- key: exp.session.data-dock-action; controls: expDataDockAction -->
*Experiment layout › View menu*

Show or hide the Data dock, the scan list where scans are chosen for every page. Hidden, the pages keep what is on show.

<a id="exp.old-gui"></a>
### Switch to the old GUI
<!-- key: exp.old-gui; controls: expOldGuiAction -->
*Experiment layout › View menu*

Shows the old GUI, maximized, instead of the layout, and keeps the choice: the next start opens the old GUI ([Starts in](#prefs.start-window)). The SPEC file open in the layout is opened in the old GUI when it has none or another. The layout hides and its View › Switch to the Experiment layout brings it back as it was. Opened on its own (python -m expgui), the layout builds the old GUI as the program does and closes itself. Closing the old GUI ends the program, the layout's closing work included.

<a id="exp.session.series-selector"></a>
### Series selector (new)
<!-- key: exp.session.series-selector; controls: expSeriesSelectorCheckBox -->
*Experiment layout › the Data dock, above the list*

Ticked: the Data dock shows [the series, routed by kind](#exp.session.data-tree) instead of the old GUI's scan list. Both choose the same scans. Off by default; kept between sessions.

<a id="exp.session.placeholder-saved-results"></a>
### Every saved result, by experiment
<!-- key: exp.session.placeholder-saved-results; controls: -->
*Experiment layout › Session page › Session*

A placeholder for a control of the planned Session page. Today: Workbook, Compare tab. Prototype: a placeholder for the control.

<a id="exp.session.placeholder-export-all"></a>
### File > Export… (Session page)
<!-- key: exp.session.placeholder-export-all; controls: -->
*Experiment layout › Session page › Session*

A placeholder for a control of the planned Session page. Today: this window's [File › Export…](#exp.export.dialog) (#795), every write-out of the layout in one dialog. Prototype: a placeholder for the control.

<a id="exp.session.placeholder-reduce-new"></a>
### Reduce new data automatically
<!-- key: exp.session.placeholder-reduce-new; controls: -->
*Experiment layout › Session page › Reduce on arrival*

A placeholder for a control of the planned Session page. Today: Live updates (#145), extended. Prototype: a placeholder for the control.

<a id="exp.panes.script"></a>
### Script (panes)
<!-- key: exp.panes.script; controls: expPaneTitle_script, expPaneView_script -->
*Experiment layout › the panes at the bottom, left*

The lss_core Python that remakes the result on show (its recipe, as the workbook stores it with the result), after two lines that open the SPEC file, ready to copy and run in the file's folder (docs/SCRIPTING.md). It follows the page on show and each new result. It never opens itself: View › Script.


<a id="exp.panes.messages"></a>
### Messages (panes)
<!-- key: exp.panes.messages; controls: expPaneTitle_messages, expPaneView_messages -->
*Experiment layout › the panes at the bottom, middle*

What the layout said, each line timed, newest last: a file opened, a reduction that failed, a choice not kept. A warning opens the panes with Messages shown and lights the red dot in the status bar; nothing else opens them (the owner, 2026-12-23, on m679c).


<a id="exp.panes.errors"></a>
### Errors (panes)
<!-- key: exp.panes.errors; controls: expPaneTitle_errors, expPaneView_errors -->
*Experiment layout › the panes at the bottom, right*

The error model of the experiment on show, which its header names ("Errors · Reflectivity"): each experiment keeps its own, and the monitor's model, in a frame of its own below, is one setting for every experiment (the owner, 2026-12-23, on mockup e2: "The one thing in common is the monitor's contribution"). A change reduces again what it touches. Alignment's curves take no error model. It never opens itself: View › Errors.


<a id="exp.errors.model"></a>
### Model (Errors)
<!-- key: exp.errors.model; controls: expErrorsModelComboBox -->
*Experiment layout › Errors pane*

The experiment on show's own error model: Default (the budget model with the counting part × 1.08 and X = 0.135 % of each point, `lss_core.errors.DEFAULT`), Budget (counting scale and X as typed, 1 and 0 to start), or Legacy (the old files' per-pixel errors; it takes no monitor model). Reflectivity › Reduce & fit's Errors box is the same setting.


<a id="exp.errors.counting-scale"></a>
### Counting scale (Errors)
<!-- key: exp.errors.counting-scale; controls: expErrorsCountingScale -->
*Experiment layout › Errors pane*

Budget only: the factor on the counting part of each point's error.


<a id="exp.errors.excess"></a>
### Excess X (Errors)
<!-- key: exp.errors.excess; controls: expErrorsExcessFraction -->
*Experiment layout › Errors pane*

Budget only: this percentage of each point is added to its error, in quadrature.


<a id="exp.errors.copy"></a>
### Copy to every experiment (Errors)
<!-- key: exp.errors.copy; controls: expErrorsCopyButton -->
*Experiment layout › Errors pane*

Gives every experiment that takes an error model the one on show's own model (Model, Counting scale, Excess X); the monitor's is shared already.


<a id="exp.errors.monitor"></a>
### Monitor (every experiment)
<!-- key: exp.errors.monitor; controls: expErrorsMonitorFrame, expErrorsMonitorKind -->
*Experiment layout › Errors pane*

The Monc monitor's model, one setting for every experiment (the owner, 2026-12-23): Gaussian (a relative σ), Student t (the scan's scatter, a width and ν) or Counting (a floor, a dark σ and the quanta per count), the fields of the model chosen shown beside it. It is kept in the preferences; a change reduces every experiment again. Legacy errors take none.


<a id="exp.panes.view-script"></a>
### View › Script
<!-- key: exp.panes.view-script; controls: expPaneAction_script -->
*Experiment layout › View menu*

Shows or hides the Script pane. The panes share one short dock across the whole bottom of the window (the Data dock ends above it), side by side; the dock shows while any pane is shown. Each pane's ✕ hides it.


<a id="exp.panes.view-messages"></a>
### View › Messages
<!-- key: exp.panes.view-messages; controls: expPaneAction_messages -->
*Experiment layout › View menu*

Shows or hides the Messages pane, in the dock across the bottom of the window. A warning shows it by itself.


<a id="exp.panes.view-errors"></a>
### View › Errors
<!-- key: exp.panes.view-errors; controls: expPaneAction_errors -->
*Experiment layout › View menu*

Shows or hides the Errors pane, in the dock across the bottom of the window. It holds no settings yet.


<a id="exp.panes.messages-button"></a>
### Messages ▴ (status bar)
<!-- key: exp.panes.messages-button; controls: expMessagesToolButton, expMessageDotLabel, expLastMessageLabel -->
*Experiment layout › the status bar, right*

Shows the Messages pane. While a warning is unread, a red dot and the latest warning stand beside it (its whole text in the tooltip); the button marks them read.

<a id="exp.export.dialog"></a>
### File › Export…
<!-- key: exp.export.dialog; controls: expExportAction, expExportDialog, expExportButtonBox -->
*Experiment layout › File menu (Ctrl+E)*

Every write-out of the layout in one dialog (the owner, 2026-12-23, #795: "Let's move all exporting to a top level menu function, leaving only save results buttons"; mockup mexb1). On the left, what to export: under each experiment its runs on show, then its saved results. On the right, what to write: the data files, the figures of the page on show, a copy of the workbook. Below, the folder. Export writes what is ticked and Messages names each file; a failure is said there as a warning. Greyed until a SPEC file is open. The pages keep only Save; the plots' own toolbar save icon stays (the owner: "Keep it for now, also export from menu").


<a id="exp.export.results"></a>
### What to export (Export)
<!-- key: exp.export.results; controls: expExportTree -->
*Experiment layout › File › Export…, left*

One item per experiment, then Other. Under each, first the runs on show that its pages write (Reduce & fit's result, and each Dynamics page's run: GID's run, a track or a burn test), as "on show: what (series)", with "(reducing)" while its page reduces and "(settings changed since)" when it is of older settings than those on show; only the experiment on show has its run ticked to start. A run on show is written from memory, as its page wrote it, and exporting does not save it: it is saved already (the owner: "Reduced data is auto saved, so what's on show is already saved"). A page with no result is not listed. Then the experiment's saved results from the workbook, the latest version of each, by id, scans, label and version, unticked; a kind several experiments save ("burn test", "other") or none does is under Other. An experiment with nothing to offer is greyed, "(nothing)".


<a id="exp.export.data"></a>
### Data (Export)
<!-- key: exp.export.data; controls: expExportDataGroup, expExportOnShowCheckBox, expExportFormatRefCheckBox, expExportFormatRrfCheckBox, expExportFormatOrtCheckBox, expExportFormatCovCheckBox, expExportFormatTxtCheckBox -->
*Experiment layout › File › Export…, right*

"The page's files for the ticked on-show runs": each run on show as its page's Export… wrote it, named <SPEC file>_<series> (Reflectivity: _ref.txt, _rrf.txt and the covariance sidecars; GID: the map files, the cuts and _peaks.txt; Fluorescence: _flu.txt and its companions, or _exafs.txt; GIXOS: the profiles and the cut; GISAXS: the map and the cuts; Alignment: one text file per curve; GID Dynamics: _dynamics.txt; GIXOS and GISAXS Dynamics: the track as _track.txt and _track_trends.txt; Reflectivity and Fluorescence Dynamics: the burn test as _burn.txt and _burn_trends.txt, as the old GUI's burn test Export wrote them). Beside them goes <SPEC file>_<series>.provenance.json (#938): the settings the run was made with and, for each frame, spectrum or point, what it was divided and multiplied by (its divisor, gain, per-photon factor, absorber setting and factor, a Vortex spectrum's real/live, and n, the counts per unit of the result), how it was made (#961): its recipe as made, its error model with every term, and the monitor rule as the reduction took it, with what it left out, and for a run with a background subtracted a part for the background's frames and the factor it was taken off at; the files themselves are as the page writes them. GID › Map & cuts (classic) writes none, its map being the old window's, and Messages says so once. The formats below are for the ticked saved results, as File › Export all writes them (lss_core.export.export_all, with the ORSO owner from the Preferences, each export recorded in the workbook; if the workbook cannot be saved, the files stay written and a warning says the exports were not recorded): a format greyed out applies to none of the ticked results' kinds. Beside each saved result's files goes its .provenance.json (#961), kept in the workbook when it was saved: <base>.provenance.json for a reflectivity, else named as its text file, the same as the one written on show but for the files it names; a result saved before 2027-01-01 has none, and its Messages line says so. The formats ticked are kept for next time, with Export all's, when saved results were ticked.


<a id="exp.export.figures"></a>
### Figures (Export)
<!-- key: exp.export.figures; controls: expExportFiguresGroup, expExportFiguresCheckBox, expExportFigPngCheckBox, expExportFigSvgCheckBox, expExportFigPdfCheckBox -->
*Experiment layout › File › Export…, right*

Every matplotlib figure drawn on the page on show (a figure on a sub-tab not on show, or with nothing drawn, is left out), one file per figure and format ticked: <SPEC file>_<series>_<n>_<the figure's title>.png (.svg, .pdf), n counting the page's figures from 1; the series is in every name, so one series' figure never replaces another's. A pyqtgraph image is not included (Reflectivity's Raw frame, Fluorescence's Raw spectra): its toolbar's or the page's own save covers it. Each file carries the figure's title, the sentence of the run's provenance where the page writes a run (what made it, of which frames, how it was normalised) and the reader with its version, in the format's own metadata (#961): a PNG's Title, Description and Software, a PDF's Title, Subject and Creator, an SVG's Dublin Core title, description and creator. A figure that cannot be written is said as a warning, and the others are still written. Unticked to start.


<a id="exp.export.workbook"></a>
### Workbook (Export)
<!-- key: exp.export.workbook; controls: expExportWorkbookGroup, expExportWorkbookCheckBox -->
*Experiment layout › File › Export…, right*

A copy of this SPEC file's workbook of saved results, <workbook name>_copy.xlsx, written after the saved results (so it holds their export records). Greyed while nothing is saved. Unticked to start.


<a id="exp.export.folder"></a>
### Into (Export)
<!-- key: exp.export.folder; controls: expExportFolderLabel, expExportFolderButton -->
*Experiment layout › File › Export…, bottom*

The folder the files go into: the extracted_data folder beside the SPEC file, as Export all (the owner, 2026-11-30), made just before the first file is written (Messages says so) and never for nothing. Change… picks another for this export. A file of the same name is replaced, and Messages names it. The workbook stays in the output folder (File › Output folder…).


<a id="exp.preferences"></a>
### File › Preferences…
<!-- key: exp.preferences; controls: expPreferencesAction -->
*Experiment layout › File menu*

The old GUI's Preferences dialog, moved into the layout as it is (the Preferences gap, 2026-12-24); one dialog at a time, raised if it is open. Both windows keep their preferences in one file; opened from the old GUI, the layout's dialog writes through that window, so a change in either holds for both. Each row is one of three kinds in the layout. Followed already: State badges (the badges change at once), GISAXS raw counts (at once), the ORSO header (File › Export…'s .ort files), the monitor rule (every reduction) and Fits on worker processes (ticking it starts or stops the program's worker processes). Wired: the patch method and the between-scan step error when another file opens (Reflectivity › Patching then shows them and can still change them; Reload keeps its choice), Foil prior, the low-background count and Ref Patch: keep points with saturated pixels at Reflectivity's next reduction, and Save every reduction automatically at once; at their defaults nothing changes, and away from them the recipe names the setting. Greyed, the tooltip saying why: what the layout does not follow yet (the known-ratio switch and its threshold, the patch output, the Save note, restoring a file's settings, the maps' resampling, the line weight, the legacy Sum All and repeats), what means something only in the old GUI (ngui, the burn dialog's Legacy tab), the PILATUS3 legacy reading, which the layout sets with a control of its own, the flat field of [Monitors and detectors › Pilatus](#exp.norm.flat-field), whose default follows this row, and the calibrated foils with their energy range, which the layout sets on [Absorbers › Foils](#exp.absorbers.calibrated-foils), on by default whatever the row says. A greyed row still applies in the old GUI. The monitor rule's row edits the same preference as [Monitors and detectors › Monitors](#exp.norm.monitor-rule).


<a id="exp.interim"></a>
### Settings › Experiment options (interim)
<!-- key: exp.interim; controls: expSettingsMenu, expInterimAction, interimDialog, interimIntroLabel, interimClosePushButton -->
*Experiment layout › Settings menu*

A temporary home for the settings that change one experiment's numbers and had no control in the layout, only in the hosted Preferences or the old GUI's own dialogs (#961 batch C; the owner, 2027-01-01: "on all the hidden options you are finding: make accessible in the detector GUI panels (pilatus, vortex, monitors) or if only applicable to a single experiment-type, find somewhere to put for now until we decide whether to make it a preferences dialog, a new experiment subtab, or to integrate into existing experiment subtabs"). The settings that apply across a data type went to [Monitors and detectors](#exp.norm.dialog) and the [Absorbers dialog](#exp.absorbers.calibrated-foils) instead. One group per experiment: [Reflectivity](#exp.interim.reflectivity), [GID](#exp.interim.gid) and [Fluorescence](#exp.interim.fluorescence). Each control edits the same preference the layout already read, shared with the old GUI (opened from it, the change goes through that window, as File › Preferences… does), so nothing changes until one is changed; the dialog reads them afresh each time it shows. Where a setting is a whole structure (the peak fits' options, the line fits' preset and options) the dialog shows its values and says where it is edited; it has no editor of its own.

<a id="exp.interim.reflectivity"></a>
### Reflectivity (Experiment options)
<!-- key: exp.interim.reflectivity; controls: interimReflectivityGroupBox, interimFoilPriorCheckBox, interimLowBackgroundSpinBox, interimKeepSaturatedCheckBox, interimReflectivityLabel -->
*Experiment layout › Settings › Experiment options (interim)*

The three Preferences rows Reflectivity follows (`ReflModel.follow_preferences`), each taken at its next reduction and named in its recipe away from its default. **Foil prior at each join** (`patch_foil_prior`, on): the joint fit combines each join's fitted factor with the calibrated foils' ratio, weighted by their errors ([Foil prior](#prefs.patch-foil-prior)); the legacy patch never takes it. **One count more per box below** (`ref_low_background`, 3.5 background counts per box): below it, a point's error gets one count more in each box ([Reflectivity errors](#prefs.low-background)). **Keep points with saturated pixels** (`ref_keep_saturated`, off): the points whose signal or background box holds a saturated PILATUS3 pixel are kept, as before 2026-12-03 (#388), instead of left out as lower bounds ([keep saturated](#prefs.ref-keep-saturated)).

<a id="exp.interim.gid"></a>
### GID (Experiment options)
<!-- key: exp.interim.gid; controls: interimGidGroupBox, interimPeakFitLabel, interimGidLabel, interimClassicPushButton -->
*Experiment layout › Settings › Experiment options (interim)*

The line cuts' peak-fit options (`peak_fit`, lss_core.fitcore.peaks.FitOptions), which GID's Reduce & fit takes for its cuts' peaks when a file opens (`GIDModel.reset_file`): the shape, the background, how many peaks, the prominence, and the window, range, centres and FWHM where set. Shown, not edited: their editor is the old GUI's Fit options… of the line cuts, which GID › Map & cuts (classic) › Cuts borrows while it shows the old pages; the button shows that page. A change there holds for the next file opened.

<a id="exp.interim.fluorescence"></a>
### Fluorescence (Experiment options)
<!-- key: exp.interim.fluorescence; controls: interimFluorescenceGroupBox, interimDataWeightsCheckBox, interimRecommendedCheckBox, interimElementsCheckBox, interimMcaFitLabel, interimFluorescenceLabel -->
*Experiment layout › Settings › Experiment options (interim)*

Fit lines' settings as the preferences hold them, which Fluorescence's line fits (Reduce & fit, XFNTR) take for each file opened (`fluo.current_fit_settings`; File › Reload takes them now); EXAFS's curve does not read them. **Data weights (least squares), not Poisson** (`mca_fit_data_weights`, off): each channel weighed by its data, the legacy fit, instead of Poisson maximum likelihood, the default since 2026-11-24; the poisson badge names it. **Method from the conditions** (`mca_fit_recommended`, off) and **Per-element fits after the sum** (`mca_elements`, on): the state each file opened starts with; Reduce & fit's own From the conditions and Per element ticks then change them for that file. Shown, not edited: the preset (`mca_preset`), the line fit (`mca_fit`: shape, background, peaks) and the line options (`mca_line_options`: width, noise, escapes, pile-up), whose editor is the old GUI's MCA › Fit setup sub-tab; the layout has none yet (the parity gap mca-fit-options).

<a id="exp.badges.norm"></a>
### Normalisation badge (status bar)
<!-- key: exp.badges.norm; controls: expBadgeBar, normBadgeMenu -->
*Experiment layout › the status bar, right*

What every experiment divides by, the global normalisation: "/ Monc / gain" (Monc with the gain correction, the default), "/ Monc", "/ Monc photons" (per incident photon), "/ Monp", "/ s" (the counting time) or "counts" (nothing), and "raw counts" on GISAXS with the raw-counts preference. It is one of the core badges every experiment's page shows (the owner, 2026-12-23, on #679 idea 2), Alignment's too since #921's second round (the owner, 2026-12-27: "This is the global normalization, let's make it global. No exceptions"). A click drops down the choices (its words end in ▾; the owner: "it would be nice if the monitors badge had a dropdown menu to select between the 'divide by' options, since doing that quickly is part of the workflow"): the five divisors, the gain correction of the monitor chosen, and Monitors and detectors…, which View › Monitors and detectors… also opens. Orange when not the default. On Reflectivity it names no gain, which the patch takes out with each scan's level. On Reflectivity, GID, GIXOS and GISAXS it also names the [Pilatus tab](#exp.norm.pilatus)'s settings away from their defaults ("· flat field as stored", "· bad-pixel pass ×1"), orange then too. On Reflectivity, GID and Fluorescence, whose reductions take the [monitor rule](#exp.norm.monitor-rule), its tooltip names the rule away from its defaults ("monitor rule at level 2 (drifts)"). The absorbers have their own badge beside it. It has no length limit (the owner, 2026-12-27: "The normalization badge is the most important and does not have an arbitrary 24 limit"); every other badge keeps to 24 characters.

<a id="exp.norm.dialog"></a>
### Monitors and detectors (the norm badge's dialog)
<!-- key: exp.norm.dialog; controls: normDialog, normTabWidget, normMonitorsTab, normClosePushButton, expNormAction -->
*Experiment layout › the norm badge's drop-down, or View › Monitors and detectors…*

One dialog for what every experiment divides by and for each detector's corrections, a tab per kind of data (the owner, 2026-12-26: "make it tabbed with monitors, Pilatus, and SDD/Vortex tabs"): Monitors (#921), [Pilatus](#exp.norm.pilatus) and [SDD/Vortex](#exp.norm.vortex). Each tab holds the options that apply across its data type (the owner, 2026-12-31: "If it applies across a data type, like fluorescence, then put it in the tabs we've already made for each data type"). A change applies at once: the experiments whose data it touches reduce again (a Pilatus setting, Reflectivity, GID, GIXOS and GISAXS; a Vortex setting, Fluorescence), the norm badge names the choice (orange when not the default), Messages says it in a sentence, and the preferences keep it for the next session. The absorbers have a badge and a dialog of their own (the owner, 2026-12-27: "break out the absorbers into their own badge and dialog").

<a id="exp.norm.divide-by"></a>
### Divide by
<!-- key: exp.norm.divide-by; controls: normByMoncRadioButton, normByPhotonsRadioButton, normByMonpRadioButton, normByTimeRadioButton, normByNoneRadioButton, normPhotonsDarkCheckBox -->
*Experiment layout › Monitors and detectors › Monitors, or the norm badge's drop-down*

What every experiment divides each frame, spectrum or detector column by (the owner: "everything follows monitors tab. But allow users to not use monc at all"):

- **Monc**, the default: the monitor downstream of S1, upstream of the absorbers.
- **Monc Photons**: the photons through the Monc chamber, from its calibration and the energy (the gain included). EXAFS takes each point's own energy, since Monc's photons per count change across the edge.
- **Monp**: the monitor upstream of S1. It does not follow what changes between it and Monc: on the public NX file, R divided by Monp falls below R divided by Monc as Qz grows, to 0.42 of it at the top of the run, the fall Monc sees along each scan and Monp does not.
- **Count time**: counts per second. A Pilatus frame takes its scan's Seconds column; an MCA spectrum its own real time, so that counts × real/live over real time are counts per live second.
- **Nothing**: counts per frame or spectrum.

There is no exception (the owner, 2026-12-27: "there's really only three kinds of data: monitors, pilatus, vortex. These distinctions of 'dynamics and EXAFS' are artificial when it comes to monitor normalization"): the reductions, Dynamics (burns, runs, tracks), EXAFS (I0 is the divisor), the Raw data views, Alignment's curves and the sample-height fits of its beam height and of the timeline all follow it. Two things are not normalisations and keep their own: the dose, a count of photons from Monc's calibration, and the beam's width, fitted on the S1 slit scans' counts as recorded, since a monitor downstream of S1 would divide the profile out. The count time and nothing carry no error of their own, so the monitor's error model is left out; the legacy error model, which takes the monitor as Poisson counts, refuses them. Whatever is divided by, an MCA's real/live correction stays, and the monitor rule still judges Monc against Monp and EXAFS's beam checks still read Monc. Reflectivity still joins the scans in the patch and sets R to 1 below Qc, so a gain or per-photon factor changes nothing there. Fluorescence and EXAFS take Monp from their scan's Monp column, one spectrum to a point, since the MCA files record only Monc.

**Per photon: subtract Monc's dark rate** (#936, on by default): per incident photon, Monc's dark rate (50 counts/s where the file records none) is taken off each reading's rate before the photon factor, so that a slow reading is not counted as photons it never saw: ×r/(r − 50) on the factor, 2.6 % at 2000 counts/s, 0.05 % at 10⁵. The cuts, GIXOS, GISAXS, the curves and Fluorescence always did; EXAFS does since #936. Untick it for the factor without the dark rate. It is live only with Monc Photons chosen. GID's per-photon frame scale takes it too, at its scan's Monc rate (×1.000158 on NX scans 11 and 12).

<a id="exp.norm.gain"></a>
### Gain correction (Monc, Monp)
<!-- key: exp.norm.gain; controls: normGainMoncCheckBox, normGainMonpCheckBox, normMonpGainLabel -->
*Experiment layout › Monitors and detectors › Monitors*

Each monitor's current amplifier (SR570) gain from the scan header, as S_ref/S with S_ref = 5 µA/V, so that scans taken at different gains share one scale. Monc's is read from `#M Monc Gain`. Monp's would be read from `#M Monp Gain`, but no file read so far records it, so its tick is greyed with a note until a file does (the owner: Monp's gain "almost never changes"). On GID maps the gain is applied from this tick too; before #921 they were per Monc count, without it.

<a id="exp.norm.errors"></a>
### Error model (Monitors tab)
<!-- key: exp.norm.errors; controls: normErrorModelLabel, normErrorsPushButton -->
*Experiment layout › Monitors and detectors › Monitors*

The monitor's error model, the Errors pane's lower frame, in words: a Gaussian of 0.04 % per reading by default, for Monc and for Monp alike (the owner: "Monp error can be the same 0.04 percent"). The button opens the Errors pane, where it is set.

<a id="exp.norm.absorbers"></a>
### Absorbers (Monitors tab)
<!-- key: exp.norm.absorbers; controls: normAbsorbersLabel, normAbsorbersPushButton -->
*Experiment layout › Monitors and detectors › Monitors*

Monc and Monp sit upstream of the absorbers, so no monitor is ever corrected for them. Whether every detector's data is divided by the absorbers' transmission is the absorbers badge's checkbox, which this line names; the button opens the Absorbers dialog. Until #921's second round GID maps had a tick here of their own ("Take them out of GID maps too"); the absorbers' switch now holds for every experiment.

<a id="exp.norm.monitor-rule"></a>
### Monitor rule (Monitors tab)
<!-- key: exp.norm.monitor-rule; controls: normMonitorRuleGroup, normMonitorRuleLevelComboBox, normMonitorRuleTestsPushButton, normMonitorRuleLabel, normMonitorRuleTestsLabel, normMonitorRuleDialog, normMonitorRuleButtonBox -->
*Experiment layout › Monitors and detectors › Monitors*

The rule that leaves out the points where the monitor or the detector misbehaved (lss_core.monitordoubt, #601; the full account is the old GUI's [Monitor doubt](#prefs.monitor-doubt)). It is one preference, `monitor_doubt`, shared with the old GUI, whose Preferences › Monitor doubt row (File › Preferences… in the layout) edits the same thing; until #961's batch C (2027-01-01: "on all the hidden options you are finding: make accessible in the detector GUI panels") it had no control where the data is. **Level**: 0 none, 1 steps (the default since 2026-12-15), 2 drifts, 3 strict ([Level](#prefs.monitor-doubt-level) says what each leaves out). **Tests and thresholds…**: the tests the rule uses and their thresholds in per cent, the old row's ([Monc drop](#prefs.monitor-monc-drop), [Monc/Monp step](#prefs.monitor-ratio-step), [Drift](#prefs.monitor-drift), [Beam change](#prefs.monitor-beam), with the level 3 values and the detector spike); OK applies them, Cancel leaves them. The line under it says whether they are at their defaults, or which are not. The preference keeps nothing at the defaults.

Who takes it, today: **Reflectivity** (the joint patch and the burn test; never the legacy patch), **the GID maps** (and GID's burn test), **XFNTR** (Fluorescence's sums and line fits) and **EXAFS** (whose own box, Points left out, can pick another level for the curve on show). **GIXOS, GISAXS, the Dynamics tracks, GID Dynamics and Fluorescence's burn do not take it.** Which experiments take it, and how its beam-off test (Monc below 2000 counts per second) meets the [SDD/Vortex tab's Slow points tick](#exp.norm.vortex), which leaves the same points out of Vortex data, are the owner's decisions (#961, decision 3); this control changes neither. A change applies at once: the series on show of the experiments that take it is reduced again, each recipe names the rule in full (`monitor_doubt=`), and Messages says which points were left out and why. Away from its defaults, the norm badge's tooltip on Reflectivity, GID and Fluorescence names it ("monitor rule at level 2 (drifts)"). [Restore defaults](#exp.norm.restore) puts it back too.

<a id="exp.norm.pilatus"></a>
### Pilatus (Monitors and detectors)
<!-- key: exp.norm.pilatus; controls: normPilatusTab, normRateCorrectionLabel -->
*Experiment layout › Monitors and detectors › Pilatus*

How every experiment reads its Pilatus frames, one setting for all of them (#918, #933; the owner, 2026-12-27: "there's really only three kinds of data: monitors, pilatus, vortex"): the [flat field](#exp.norm.flat-field) and the [bad-pixel pass](#exp.norm.bad-pixels). It reaches Reflectivity, GID, GIXOS and GISAXS, whatever the badges divide by, their cuts, tracks and burn tests, through the one settings object every reduction takes (`lss_core.prereduce.PreReduction`, `pre=`); Fluorescence and Alignment read no frames, so a change here leaves them as they are. The rate correction is camserver's own, made as it writes each frame (the counts the counter saw, through its rate-correction table), so there is nothing to set: the reader goes back through it only to give each pixel its error, in the exact reading ([PILATUS3: as camserver stored](#prefs.pilatus-ff-legacy)). Away from its defaults, the norm badge of those four pages names the setting ("· flat field as stored", "· bad-pixel pass ×1") and turns orange.

<a id="exp.norm.flat-field"></a>
### Flat field (Pilatus)
<!-- key: exp.norm.flat-field; controls: normFlatFieldExactRadioButton, normFlatFieldStoredRadioButton, normFlatFieldLegacyLabel, normFlatFieldDefaultLabel -->
*Experiment layout › Monitors and detectors › Pilatus*

**Exact**, the default since 2026-12-03 (#390): frames of a PILATUS3 whose camserver flat field the reader has get that flat field applied exactly, FF × round(stored / q), since camserver's own rounding leaves it unapplied below 34–171 counts per pixel; each pixel's error follows camserver's arithmetic (#388), its masked pixels stay out of the boxes (#391) and full counters are found exactly (#389). **As camserver stored**: the values as written, with √N errors, the legacy reading. The numbers and their sizes are in the entry of the old GUI's preference, [PILATUS3: as camserver stored](#prefs.pilatus-ff-legacy). A frame of a detector without a record (no flat field in `lss_core/data/pilatus`) reads the same either way. The setting is kept in the layout's own preference (`exp_normalisation`); at its default it follows the old GUI's preference, which only the old GUI sets: where that is ticked, this tab shows As camserver stored with a note, until Exact is chosen here. A line under the choice always says which reading the default gives now and why (#961 batch C, 2027-01-01; a recipe made at the default does not say it): "The default reads Exact now: it follows the old GUI's preference … which is unticked", or that note where it is ticked; with a choice made here, what the default would read ("Chosen here; the default would read As camserver stored, as … is ticked"). Whether the default should follow that preference at all is the owner's decision (#961, decision 4); the line only says what it does. A recipe made at the default reads as before; away from it, it names `pre=PreReduction(flat_field='stored')` (or `'exact'`). In a script: `pre=PreReduction(flat_field='stored')` on any reduction.

<a id="exp.norm.bad-pixels"></a>
### Bad-pixel pass (Pilatus)
<!-- key: exp.norm.bad-pixels; controls: normBadPixelIterationsSpinBox, normBadPixelFactorSpinBox -->
*Experiment layout › Monitors and detectors › Pilatus*

The whole-frame bad-pixel pass, run on every frame as it is read (`TwoDDetector.removeBadPix`), as the old GUI's [Bad Pix Corr. Iter.](#pilatus.bad-pixel-iterations) and [factor](#pilatus.bad-pixel-factor) boxes run it, over their ranges: iterations 0 (off, the default) to 2, factor 1 to 40 (greyed at 0 iterations, where it does nothing and goes back to 1, so that the setting stays the default). A pixel takes the mean of its 4 neighbours when it exceeds both (2 + 2/iterations) × factor × that mean and the frame's floor, (√(the frame's mean) + 2)². Below factor 10 it takes real signal on sparse frames: on sparse high-Qz reflectivity frames, factor 4 removed about half of a real point in 0.2–0.9 % of clean frames (study C62, docs/studies/roi_bad_pixels). For reflectivity, its own ROI pass on the three boxes at factor 10 (Reflectivity's ROI bad-pixel tick) is the better choice. A recipe names it (`pre=PreReduction(bad_pixel_iterations=1, bad_pixel_factor=10)`); in a script, the same `pre=`, or the keywords `bad_pixel_iterations=` and `bad_pixel_factor=`.

<a id="exp.norm.vortex"></a>
### SDD/Vortex (Monitors and detectors)
<!-- key: exp.norm.vortex; controls: normVortexTab, normDeadTimeRealLiveRadioButton, normSlowPointsCheckBox, normEmptyWindowCheckBox -->
*Experiment layout › Monitors and detectors › SDD/Vortex*

How every experiment corrects its Vortex spectra (#918, #933): Fluorescence, EXAFS and the burn tests. **Dead time: Real/live**, the one model the core has (`PreReduction.dead_time`): each spectrum is multiplied by its real time over its live time, both from the file's `#@CTIME` (`fluorescence.normalise_spectrum`). The seven-element Xspress3 corrects its own dead time (D48), so its two times are equal and the factor is 1. The pile-up beyond real/live is an option of the line fits (the old GUI's MCA Fit options, #421), not of this tab. More options for these spectra join this tab as the core gets them.

**Slow points** (#936, on by default): a point whose Monc counted below 2000 counts per second of its real time (the beam off, or slow) is left out, and Messages says how many, as EXAFS always did; Fluorescence (and so the burn tests' fluorescence and Dynamics' spectra) did only when the monitor rule ran. Untick it to keep them. **Empty window** (#936, on by default): a window with no count gets one count's error, real/live × A(n) × gain / M, as EXAFS gives it, rather than 0, so that a fit or a merge never takes such a point as exact. Untick it for error 0. Both are EXAFS's treatment, the template for every Vortex reduction (the owner, 2026-12-27: "Work on exafs surpassed the rest of the fluorescence production chain and so it needs to be the template for other vortex stuff"), made options as every decision is (the owner, 2026-12-31).

<a id="exp.norm.restore"></a>
### Restore defaults (Monitors and detectors)
<!-- key: exp.norm.restore; controls: normRestorePushButton -->
*Experiment layout › Monitors and detectors*

Every setting of the dialog back to its default: Monc with its gain correction and Monp's gain where recorded; the [monitor rule](#exp.norm.monitor-rule) at level 1 with its tests and thresholds (the preference it shares with the old GUI); the Pilatus flat field at its default reading (exact, unless the old GUI's preference says as stored) and no bad-pixel pass; Vortex spectra real/live. The absorbers' switch, the absorbers badge's, and the Absorbers dialog's [calibrated foils](#exp.absorbers.calibrated-foils) stay as they are.

<a id="exp.badges.absorbers"></a>
### Absorbers badge (status bar)
<!-- key: exp.badges.absorbers; controls: expBadge_absorbers, expBadgeButton_absorbers, expBadgeFrame_absorbers -->
*Experiment layout › the status bar, right, beside the norm badge*

The global absorbers switch (#921; the owner, 2026-12-27: "clicking on the badge (or a checkbox in the badge) turns on dividing all data by the absorbers estimated transmission, thereby turning the signal levels into relative efficiencies"). Ticked, "absorbers out", the default: every detector's data, Pilatus frames, Vortex spectra and a detector's SPEC column, is multiplied by 1/T(n) at its setting n, so that levels taken at different settings compare. Unticked, "absorbers in" (orange): every detector's data is per monitor as collected. "absorbers out, 50 µm Al": the factors are 50 µm of aluminium per unit, the [calibrated foils](#exp.absorbers.calibrated-foils) off. Monitors, the Seconds column and clocks are never corrected. The default keeps what GIXOS, GISAXS, Fluorescence, the cuts and (since #923) GID maps always did; Reflectivity's R is the same either way, since its patch sets R to 1 below Qc and measures each join, and only its per-scan rows change; Alignment's detector curves, the burn tests, the Raw data views and EXAFS take it too. The "…" button opens the Absorbers dialog, which View › Absorbers… also opens.

<a id="exp.absorbers.dialog"></a>
### Absorbers (the absorbers badge's dialog)
<!-- key: exp.absorbers.dialog; controls: absorbersDialog, absorbersTabWidget, absorbersCorrectionTab, absorbersCorrectionLabel, absorbersClosePushButton, expAbsorbersAction -->
*Experiment layout › the absorbers badge's "…", or View › Absorbers…*

The switch at the top and two tabs (the owner: "The absorbers dialog needs a tab with information on the absorber thicknesses themselves"). Correction says what the switch divides for each kind of data: each Pilatus frame (Reflectivity's rows, GID, GIXOS, GISAXS, their cuts and tracks, the burn tests, the Raw data views) and each Vortex spectrum (Fluorescence, EXAFS, the burn tests) times 1/T(n) from the scan's #A; each point of a detector's SPEC column from the scan's Absorber column where it has one, else its #A (Alignment's curves); never a monitor or a clock. 1/T(n) carries no error of its own, except in the patch's prior. Foils gives the foils themselves, and whether the factors take their [calibrated thicknesses](#exp.absorbers.calibrated-foils).

<a id="exp.absorbers.out"></a>
### Divide every detector's data by the absorbers' transmission
<!-- key: exp.absorbers.out; controls: absorbersOutCheckBox -->
*Experiment layout › Absorbers*

The absorbers badge's checkbox, the same switch: ticked, every detector's data times 1/T(n), on by default.

<a id="exp.absorbers.foils"></a>
### Foils (Absorbers)
<!-- key: exp.absorbers.foils; controls: absorbersFoilsTab, absorbersFoilsTable, absorbersProvenanceLabel -->
*Experiment layout › Absorbers › Foils*

SPEC's #A gives the setting n, a sum of six binary-weighted foils of 1, 2, 4, 8, 16 and 32 units (n = 52 is foils 4, 16 and 32). The table gives each foil's nominal thickness (50 µm of aluminium per unit) and its calibrated aluminium-equivalent thickness: 54.7, 112.2, 218.0, 432.1, 862.7 and 1725.1 µm, with the fit's error (0.1–0.5 µm) and the run-to-run spread, leaving one run out of 17 (0.5–1.3 µm). They were measured at 10 keV on 389 joins of the owner's reflectivity data across which Monc/Monp did not change, and checked against energy scans at 7.1–7.8 keV, where the slope is 1.00 ± 0.02 with these foils and 1.08 ± 0.01 with the nominal 50 µm per unit (docs/notes/2026-12-02-measured-foils-hold-at-7-kev.md). T(n) = exp(−μ Σ t_k) over the foils in, μ aluminium's attenuation at the scan's energy from NIST SRD 126 (Hubbell and Seltzer, [doi:10.18434/T4D01F](https://doi.org/10.18434/T4D01F)), up to 15 keV; above, aluminium is assumed (copper foils at 30 keV, thickness not known). A ratio of two settings has the run-to-run spreads of the foils that differ, in quadrature, with 0.5 % per step (× 3.2 above Qz 0.25 Å⁻¹): the patch's prior (lss_core.absorbers).

<a id="exp.absorbers.calibrated-foils"></a>
### Calibrated foils where known (Absorbers › Foils)
<!-- key: exp.absorbers.calibrated-foils; controls: absorbersCalibratedFoilsCheckBox, absorbersCalibratedFoilsLabel -->
*Experiment layout › Absorbers › Foils*

Whether every absorber factor takes the six foils' calibrated thicknesses of the table above, at every energy of the aluminium table, 2 to 15 keV (`lss_core.absorbers.model_for`), or 50 µm of aluminium per unit at the scan's energy (NIST SRD 126), the nominal thickness. On by default, which is what the layout always did; until #961's batch C (the owner, 2027-01-01: "on all the hidden options you are finding: make accessible …") it had no control in the layout, and the old GUI's preference of that name ([Calibrated foils](#prefs.calibrated-foils)), which the old GUI still follows, is greyed in the layout's Preferences. The absorbers act on every detector's data, so every experiment takes it, through the one settings object every reduction takes (`PreReduction.calibrated_foils`): Reflectivity's rows, GID, GIXOS, GISAXS, Fluorescence, EXAFS, Alignment's detector curves, the cuts, tracks, burn tests and Raw data views, wherever the [absorbers badge](#exp.badges.absorbers) takes the absorbers out (with them kept in no factor is taken, so it changes nothing). It is kept with the rest of the global setting (`exp_normalisation`; nothing at the default). Off, the absorbers badge reads "absorbers out, 50 µm Al", Messages says so, and each recipe names `pre=PreReduction(calibrated_foils=False)`, so that a remake takes the same factors; at the default every recipe reads as before. The calculator below shows both: T with the calibrated foils, and with the nominal 50 µm per unit.

<a id="exp.absorbers.calculator"></a>
### Setting n at an energy (Absorbers › Foils)
<!-- key: exp.absorbers.calculator; controls: absorbersSettingSpinBox, absorbersEnergySpinBox, absorbersTransmissionLabel -->
*Experiment layout › Absorbers › Foils*

T(n) of a setting at an energy, the open file's when it has one: the foils in, their thickness, T with its relative error, 1/T (what a count at that setting is multiplied by) and, for comparison, T with the nominal 50 µm per unit; lss_core.absorbers.transmission, which `python -m lss_core.absorbers` also prints. At 10 keV, n = 24 (foils 8 and 16, 1294.8 µm) lets through 1.045 × 10⁻⁴ ± 1.1 %, 1/T = 9571; nominally 2.04 × 10⁻⁴.

<a id="exp.badges.monitor"></a>
### Monitor badge (status bar)
<!-- key: exp.badges.monitor; controls: expBadge_monitor -->
*Experiment layout › the status bar, right*

The monitor's error model, "monitor σ 0.04 %" at the default: one setting for every experiment (the Errors pane's lower frame), so it is a core badge on every page, the Session's too. A click opens the Errors pane. Orange when not the default.

<a id="exp.badges.errors"></a>
### Error model badge (status bar)
<!-- key: exp.badges.errors; controls: expBadgeBar -->
*Experiment layout › the status bar, right*

The error model of the experiment on show: "default errors", "budget errors" or "legacy errors", each experiment its own (the Errors pane's upper part). A click opens the Errors pane. Orange when not the default.

<a id="exp.badges.page"></a>
### A page's own badges (status bar)
<!-- key: exp.badges.page; controls: expBadgeBar -->
*Experiment layout › the status bar, right*

After the core badges, the settings of the experiment on show that change its numbers, as mockup m679e2 drew them: Reflectivity's patch method, between-scan step, a divisor, typed join factors, dropped points, Qoff, the low-Qz slit and the ROI bad-pixel pass; GID's response, distance and relax; Fluorescence's weights, line-fit preset and per-element fits; GIXOS's background and averaging; GISAXS's background, pinhole box and typed geometry. Display-only settings (the log scale) get none. A setting away from its default is drawn orange; a badge whose setting is off by default shows only when it is on. A click shows the control on its page and flashes it; a setting the layout has no control for yet (Fluorescence's weights and preset come from the main window's Fit setup) is said in the status bar. Preferences' State badges (on, when not default, off) applies, as in the old GUI.

<a id="exp.badges.file"></a>
### SPEC file name (status bar)
<!-- key: exp.badges.file; controls: expSpecFileLabel -->
*Experiment layout › the status bar, right*

The name of the SPEC file open in the layout, as the old GUI's SpecFile label.

<a id="exp.session.dynamics-together"></a>
### Dynamics together (Session)
<!-- key: exp.session.dynamics-together; controls: expDynamicsTogetherNote -->
*Experiment layout › Session › Dynamics together*

Not built yet. The owner, 2026-12-23 (#795, Q2): design A "with a 'Dynamics together' page in Session". It will show every experiment's dynamics of an interleaved run (GID with MCA, say) on one time axis, as design B's Dynamics stage did; each experiment's own Dynamics & burn page stays where it is.

<a id="exp.session.auto-reduce"></a>
### Reduce on arrival
<!-- key: exp.session.auto-reduce; controls: expAutoReduceCheckBox -->
*Experiment layout › the bar above the pages, right*

Every new series is reduced by its experiment's pipeline as soon as its data are on disk, and its result fills the figures it belongs to. Mock session: simulated, no reduction runs. With a real file: the experiment's own reduction runs, one series at a time.

<a id="exp.session.placeholder-remake-stale"></a>
### Remake stale results
<!-- key: exp.session.placeholder-remake-stale; controls: -->
*Experiment layout › Session page › Reduce on arrival*

A placeholder for a control of the planned Session page. Today: Live remakes. Prototype: a placeholder for the control.

<a id="exp.session.placeholder-text-files"></a>
### Text files from disk: 1-D plots, 2-D maps
<!-- key: exp.session.placeholder-text-files; controls: -->
*Experiment layout › Session page › Files*

A placeholder for a control of the planned Session page. Today: Plot and 2D_Plot tabs. Prototype: a placeholder for the control.

<a id="exp.session.placeholder-timeline"></a>
### Timeline: scans, results, notes, resets
<!-- key: exp.session.placeholder-timeline; controls: -->
*Experiment layout › Session page › Session*

Opened from the main window (View › Experiment layouts (prototype)…), the Session page's first panel is that window's Timeline tab, drawn live: what the Timeline tab draws, it draws; a click on a scan, a "new sample?" answer, a note, a dragged range, Dose and Environment act in the main window as on the Timeline tab; zoom and scroll are the page's own. Opened alone, the panel is an illustration (owner, 2026-12-23).

<a id="exp.background"></a>
### Background (Experiment layout)
<!-- key: exp.background; controls: gisaxsBackgroundLineEdit, gixosBackgroundLineEdit; also: 7 -->
*Experiment layout › GISAXS and GIXOS & diffuse, the Background box*

The background scans (taken with the sample lowered, say), whose frames are averaged into one background image and subtracted. Filled by Use the dock's selection (the scans selected in the Data dock), or typed ("12, 13") and Return. Empty: no background, nothing subtracted (the saved recipe records background=None).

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
<!-- key: specplot.save; controls: specSaveWorkbookPushButton, alignSaveButton -->
*Main window › SpecPlot tab, beside Export; also Experiment layout › Alignment & beam › Reduce & fit › Result*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files.

In the Experiment layout (Alignment & beam › Reduce & fit › Result) Save writes each curve on show to the workbook as a "scan" item with its fit and recipe, as a new version, as the SpecPlot's Save does; each result is also saved by itself when made. While a change waits to be reduced the button is off and says: "The result on show was made with other settings; it saves once it is reduced again."

<a id="tools.fit-scan-survey"></a>
### Scan-shape fits of every column (survey)
<!-- key: tools.fit-scan-survey; controls: actionTool_fit_scan_survey -->
*Tools menu › Monitor, scans, SPEC files (its page: docs/TOOLS.md)*

The scan-shape fit the SpecPlot shows (peak, edge, box, flat, weak) on every scan and column of a SPEC file, as CSV: what the fit rules decide and how long they take.

<a id="tools.sh-beam-size"></a>
### sh-scan beam size (private data)
<!-- key: tools.sh-beam-size; controls: actionTool_sh_beam_size -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

The beam's vertical profile at the sample from the rising edge of every height scan and the direct beam in their Pilatus images (DATA_NEEDS row 9, OQ-2): sigma against the S1 gap, the core + tail profile, the factor to the dose height, a liquid half-cut; single height scans with their fits, the guards, rise against fall and what the meniscus does. Made by the non-cloud agent's private generator (sample_data/private/sh_beam/); not regenerable here; the numbers behind the figures are the CSVs beside them.

<a id="exp.align.absorber"></a>
### Absorber ratio…
<!-- key: exp.align.absorber; controls: alignAbsorberButton -->
*Experiment layout › Alignment & beam › Reduce & fit › Calibrations*

Fit the absorber ratio, the source rate and the dead time of an absorber scan (its first column Absorber; the y column on show as the counts, with Monc and Seconds; lss_core.alignment.fit_absorber_ratio, the Calculations menu's dialog).

<a id="exp.align.reduce-page"></a>
### Alignment & beam · Reduce & fit
<!-- key: exp.align.reduce-page; controls: -->
*Experiment layout › Alignment & beam › Reduce & fit, the title of the left column*

Each scan's shape fitted (peaks.fit_scan: a peak, an edge, a box, or none), the beam's size, and the g_l2, g_l3 and absorber-ratio calibrations: the SpecPlot's fit and the Calculations menu's dialogs, through lss_core.

<a id="exp.align.fit-table"></a>
### Each scan's shape (Alignment & beam fit table)
<!-- key: exp.align.fit-table; controls: alignFitTable -->
*Experiment layout › Alignment & beam › Reduce & fit, the table at the top right*

Each scan's shape (peaks.fit_scan, the SpecPlot's fit): a peak (Gaussian), an edge (its width is the beam's, for a half-cut) or a box, whichever the data support by AIC; "flat", "weak" or "no range" when there is no shape to fit. centre and FWHM in x units, ± 1σ. A row's tooltip has the whole fit.

<a id="exp.align.g-l2"></a>
### g_l2…
<!-- key: exp.align.g-l2; controls: alignG_l2Button -->
*Experiment layout › Alignment & beam › Reduce & fit › Calibrations*

Fit the scans' centres against their incidence: centre = offset − g_l2 sin α (lss_core.alignment.fit_g_l2, the Calculations menu's g_l2 dialog). Needs two or more scans at different angles, each with a fitted centre.

<a id="exp.align.tool-card"></a>
### g_l2, g_l3 or the absorber ratio
<!-- key: exp.align.tool-card; controls: alignToolCard -->
*Experiment layout › Alignment & beam › Reduce & fit, the lower left figure*

The last calibration, drawn as the Calculations menu's dialog draws it: g_l2 or g_l3, the fitted centres against the incidence and the line offset − length·sin α (lss_core.alignment.fit_g_l2 / fit_g_l3); the absorber ratio, the intensity per absorber and the fitted model (fit_absorber_ratio).

<a id="exp.align.residual-card"></a>
### Residuals (y − fit)/σ
<!-- key: exp.align.residual-card; controls: alignResidualCard -->
*Experiment layout › Alignment & beam › Reduce & fit, the lower middle figure*

Each curve's residuals from its shape fit at the measured points, (y − fit)/σ (lss_core.residuals.draw; y − fit where an error is not positive). For a good fit with right errors they scatter about 0 with a spread of about 1.

<a id="exp.align.height-label"></a>
### Sample-height line (Alignment & beam)
<!-- key: exp.align.height-label; controls: alignHeightLabel -->
*Experiment layout › Alignment & beam › Reduce & fit, under the fit table*

A sample-height scan against sh: the super-Gaussian A exp(−|(h−h0)/w|^p) + b (peaks.fit_super_gaussian, as the SpecPlot's F78 line): its FWHM, the flatness p (2 is a Gaussian), its χ²/dof and the Gaussian's.

<a id="exp.align.fit-card"></a>
### The data and each fit (the super-Gaussian dashed)
<!-- key: exp.align.fit-card; controls: alignFitCard -->
*Experiment layout › Alignment & beam › Reduce & fit, the upper left figure*

Each curve on show (Experiment.curve) ± its error, with its shape fit's model (peaks.fit_scan's FitResult.model on 400 points, χ²/dof in the legend), and a sample-height scan's super-Gaussian (peaks.fit_super_gaussian) dashed.

<a id="exp.align.columns-x"></a>
### X (Alignment & beam columns)
<!-- key: exp.align.columns-x; controls: alignXComboBox -->
*Experiment layout › Alignment & beam › Raw data and Reduce & fit, the Columns box*

The x column of every curve. "default": each scan's own, as the SpecPlot chooses it (the first column; the index an hklscan moves). A sample-height scan is fitted with the height-scan options only against its own motor.

## 3. Pilatus image viewing
<!-- section: 3; manual: 04_frames.md, 02_normalisation.md -->

<a id="exp.align.divided-by"></a>
### Divided by (Alignment & beam columns)
<!-- key: exp.align.divided-by; controls: alignDivideLabel -->
*Experiment layout › Alignment & beam › Raw data and Reduce & fit, the Columns box*

What y is divided by and its absorbers, the global normalisation's (the status bar's norm and absorbers badges): "Monc × gain · absorbers out" by default. Per photon with the Monitors tab's "subtract Monc's dark rate" unticked reads "Monc per photon, no dark rate": the curves take the object itself then (the old curve keywords cannot say it), and their recipe names `pre=PreReduction(by='photons', photons_dark=False)` (#961). Until #921's second round Alignment had its own Monitor box and "/ gain" and "/ photon" ticks; the owner, 2026-12-27: "This is the global normalization, let's make it global. No exceptions." A column is never divided by itself (Monc as y over Monc is Monc as recorded), and a monitor or clock column is never corrected for the absorbers. The sample-height scans' beam height follows the divisor too; the beam's width keeps the counts as recorded, since a monitor downstream of S1 would divide its profile out.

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

Use the measured foil thicknesses below instead of 50 um Al per unit, at 2.00-15.00 keV, when "from E" is ticked. Measured on the owner's reflectivity data, 2025-12 to 2026-10: 389 joins at 10 keV across which Monc/Monp did not change (docs/physics_notes.md, 2026-11-18; docs/handoff_out/02, 03; PHYSICS_ISSUES P28). Elsewhere, or unticked: 50 um Al per unit (NIST SRD 126). The Experiment layout has its own setting, [Absorbers › Foils](#exp.absorbers.calibrated-foils), and greys this row.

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

<a id="main.compress-frames"></a>
### Compress frames to a copy
<!-- key: main.compress-frames; controls: actionCompressFrames -->
*Main window › Tools menu (also in the Experiment layout's Tools menu)*

Copy a folder with every TIFF frame compressed losslessly (Deflate inside the .tif, the same file name), about 3 % of a Pilatus 100K frame's size and 8.5 % of a 1M frame's. You choose the folder, then where the copy goes (not inside it). The originals stay: delete them yourself to get the space back. MCA spectra and SPEC files are copied as they are, not compressed. Every frame is read back and compared; one that fails the exact check is copied uncompressed and listed in tiffpack_manifest.csv in the copy. Cancel in the status bar stops it after the files under way; run it again on the same folders to carry on where it stopped. The summary goes to Messages. (#581)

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

The +/- um column: run-to-run spread of the foil (leave one run out), used for the error of a ratio: these in quadrature for the foils that change, plus 0.5 % per step; x3.2 when the overlap is at Qz >= 0.25 1/A, where single steps scatter more (ABSORBER_RATIOS.md)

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

<a id="main.norm-gain"></a>
### Monc gain correction
<!-- key: main.norm-gain; controls: normGainAction -->
*Main window › the monitor badge's menu, under "Monitor, on every tab"*

Monc gain correction: divide by M x S / (5 uA/V, the usual gain) instead of the counts M, with S the SR570 sensitivity from "#M Monc Gain" (the last one above the scan if it has none). Puts scans taken at different gains on one scale; at 5 uA/V the factor is 1. Only for the Monc monitor; a scan with no known gain gets no factor (said in Messages). On by default (the owner, 2026-11-30, #292). Every tab uses it: spectra, SPEC plots, cuts, GID, frames at one Qz and background-subtracted frames, not Ref Patch (it measures the scale between scans). Part of Monc Photons: the item is checked and greyed out while that is chosen.

<a id="main.norm-photons"></a>
### Monc Photons (per incident photon)
<!-- key: main.norm-photons; controls: normPhotonsAction -->
*Main window › the monitor badge's menu, under "Monitor, on every tab"; also the source "Monc Photons" in the SpecPlot's and the MCA tab's monitor lists*

Monc Photons: divide by the incident photons instead of the Monc counts, N = (M - 50 Hz x t) x q(E) x S/(500 nA/V), the photons through the Monc chamber (xray_fluxor hand-off, route D; lss_core/flux.py). Includes the gain correction. q(E) from the scan energy (5-30 keV); dark 50 Hz, as SPEC does not record it (D41); gas at the table's 24.9 C and 98.99 kPa. Bounds +-3.6 % below 13 keV, wider above: a common scale, not in the error bars. Scans with an unknown gain or energy keep per-count values. One setting for the whole window: choosing it here, in the other tab's monitor list or in the status bar's badge sets it everywhere; choosing Monc clears it.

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
<!-- key: pilatus.pinhole; controls: pilPinholeCheckBox, gisaxsRawPinholeCheckBox, gisaxsReducePinholeCheckBox; also: 5, 6, 7 -->
*Main window › Pilatus tab, below the frames, beside the colour scale; also Experiment layout › GISAXS › Raw data and Reduce & fit, Geometry, "Pinhole distance"*

Pinhole geometry (the default; owner, 2026-11-18). In the main window's GID cuts and its GISAXS map, frames at Det_Th > 1 deg get their horizontal angle from the S4-detector distance (#B1 4th number), each column through the pinhole; below Det_Th 1 deg, and always for the vertical angle, the sample-detector distance. Untick for the sample-detector distance everywhere.

In the Experiment layout (GISAXS › Raw data and Reduce & fit, Geometry), ticked (the Experiment layout's default): the same rule, as the main window's GISAXS view takes it, so a GISAXS map, whose Det_Th is under 1°, takes the header's sample-detector distance. Unticked: that distance at every Det_Th. The owner chose this on 2026-12-20 (#682), provisionally: it may change when a direct-beam frame or a user's own calibration at a GISAXS setup is at hand. Before, a GISAXS map took the pinhole distance at every Det_Th: on GISAXS-1's header (S2D_Dist 1022.5 mm, pinhole distance 685 mm) a pixel now reads 0.77× the Qxy it read then. A Pilatus 1M header has no pinhole distance, so its maps did not change.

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

Select every frame (or spectrum) of the selected scans. Ticked by default: each new scan selection selects all its frames and reads them (the owner, 2026-11-30). A click on one frame in the list unticks it and keeps that frame; the next scan selection ticks it again, and so does a click on the scans already selected.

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

<a id="exp.ref.raw-frame"></a>
### The frame (Reflectivity Raw data)
<!-- key: exp.ref.raw-frame; controls: reflRawFramePanel; also: 4 -->
*Experiment layout › Reflectivity › Raw data, the frame*

The frame in counts per Monc with the absorbers in (counts when the monitor is not positive), row 0 at the bottom, with the boxes Ref Patch sums. It is read as the Pilatus tab says (the flat field, the bad-pixel pass), but it is not divided as the norm badge and the absorbers badge say: whatever they say, it is each frame over its own Monc with the absorbers in, and its colour bar says so (#961). The ROI and background chart below shows the rows as the reduction divides them, its axis naming how. The wheel zooms and a drag pans; the zoom is kept while the frames play.

## 4. Reflectivity reduction
<!-- section: 4; manual: 05_reflectivity.md -->

<a id="tools.roi-bad-pixel-study"></a>
### A bad-pixel pass on the reflectivity ROI: hot pixels, sparse frames, the factor (F95 B3, C62)
<!-- key: tools.roi-bad-pixel-study; controls: actionTool_roi_bad_pixel_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic frames with known truth (bright, sharp and sparse beams; 0-0.5 hot pixels per frame) reduced by the reader's frame_row after no pass, the whole-frame pass at factor 4, the ROI pass at factors 3, 10 and 40, or the background boxes only; the NX school frames. Figures R1-R5: one sparse frame, the extra scatter per point, the threshold, the join pulls, and how close clean frames come to a correction.

<a id="tools.ref-low-counts"></a>
### A faint point's error bar: which error model at which background (#448)
<!-- key: tools.ref-low-counts; controls: actionTool_ref_low_counts -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic points (a signal box and two side boxes, Poisson counts, known truth) at backgrounds of 0-100 counts per box: how often today's error bar, one count added per box, the reader's rule (that below 3.5 background counts per box, so 3 is in: Preferences, Reflectivity errors), and Feldman-Cousins' Gaussian and Poisson intervals hold the truth. Slides 1-3: today's error bar is honest from about 3.5 counts per box, one count added below; the ranges of each.

<a id="tools.absorber-transmission"></a>
### Absorber transmission at a setting and an energy
<!-- key: tools.absorber-transmission; controls: actionTool_absorber_transmission -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

What SPEC's abs n lets through at an energy: the calibrated foils in, their Al thickness, the transmission with its error, and the nominal 50 µm per unit beside it. Aluminium up to 15 keV.

<a id="prefs.monitor-beam"></a>
### Beam change (level 2)
<!-- key: prefs.monitor-beam; controls: monitorDoubt_beam_SpinBox -->
*Preferences › Monitor doubt › Tests and thresholds…*

The beam itself (Monp) changing this much during a point: a dump, a refill. Monc lags and the detector's gate is not the scaler's, so it does not divide out. Level 3 uses the strict value ("Beam change (level 3)" in the same dialog, which is also the glitch test's).

<a id="tools.beam-size-vs-resolution-synthetic"></a>
### Beam size and Qz resolution: one beam, two views (synthetic)
<!-- key: tools.beam-size-vs-resolution-synthetic; controls: actionTool_beam_size_vs_resolution_synthetic -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Calculated, no data: a focused beam in phase space (height, angle), what a sample-height scan and the critical edge each measure of it, five ways the beam could change between runs with the correlation each would give in 16 runs measured like the owner's, and a known-truth check of the fitted distance between the sample and the focus.

<a id="prefs.patch-between-scans"></a>
### Between-scan error
<!-- key: prefs.patch-between-scans; controls: prefPatchBetweenScansCheckBox, reflBetweenScansCheckBox -->
*Preferences › Ref Patch; also Experiment layout › Reflectivity › Reduce & fit › ROI and patch*

Joint fit: add to each join's factor error the step that real joins show between two scans and that the overlap fit cannot see (DATA_NEEDS 17c, docs/studies/excess_remedy_real/joins). It is a step from one spot to another, so it depends on whether the sample moved between the scans (Sample_X or Tilt, #375), and on whether the slope changed across the join (the join table's "slope changes"): moved with a changed slope, 3.3 % at Qz 0.05-0.25 1/A when the overlap points are a minute or more apart and 12 % above 0.25; moved otherwise, 0.80 % and 5.6 %; not moved, none below 0.25 and 5.6 % above; none below 0.05 either way. The errors grow; the values barely change (about 1e-4 of R after a second stepped join, whose overlap fit is weighted by the wider errors). The script line says between_scans=True; Help, Error contributions, "Between scans" explains it. On by default since 2026-12-08 (#520; off before). Either way the covariance sidecar gives this step as its optional term "between_scan" (in the patch when this is on, offered when off) so a fit can switch it on or off (#375); its tails are heavier than a Gaussian's.

In the Experiment layout (Reflectivity › Reduce & fit › ROI and patch, "between-scan step error (joint fit)") the box adds an extra step error at each join for what changes on the sample or beam between the two scans (the measured table, patching.BETWEEN_SCANS_SPLIT, #375; DATA_NEEDS 17c). It is on by default for the joint patch (patching.DEFAULT_BETWEEN_SCANS, #520). The errors grow; the values barely move (about 1e-4 of R after a second stepped join). The legacy patch never takes it.

<a id="tools.within-scan-correlation"></a>
### Correlated error within a scan: what 6-point differences can see (#380, C107)
<!-- key: tools.within-scan-correlation; controls: actionTool_within_scan_correlation -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic reflectivity series (water and DPPC, and a 100 Å film) with C63's total excess made independent or partly shared by neighbouring points (AR(1), ρ 0.5 and 0.8), a drift or outliers: the lag pattern of 6-point differences against its exact prediction for independent errors, the mean z² C63's scale reads, and the same over every k-th point (figure C1). The real numbers (figure C2) come from a private run that imports this tool.

<a id="main.counting-scale"></a>
### Counting scale
<!-- key: main.counting-scale; controls: countingScaleLineEdit -->
*Main window › Errors pane*

Budget only: the counting part of each reflectivity point's error is multiplied by this (1 leaves it as Poisson). Default 1.08, with the [excess fraction](#main.excess-fraction) below: together they are the within-scan scatter of real points (C112, 17 beamtimes; the owner on #457, 2026-12-08; 1.12 alone before). It does not touch the monitor term, any value, or the misses between scans.

<a id="tools.coincidence-synth"></a>
### Do joins need coincident Qz? (synthetic)
<!-- key: tools.coincidence-synth; controls: actionTool_coincidence_synth -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Two synthetic scans of known curves meeting at a join with no overlap, k coincident points, a staggered overlap or a coarser second grid, fitted by every patching method and scored against the truth: bias, pull SD, error size, share answered.

<a id="tools.covariance-pulls"></a>
### Downstream fits with and without the covariance
<!-- key: tools.covariance-pulls; controls: actionTool_covariance_pulls -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic NX-like scans of a 25 Å film reduced by each patch method and fitted for thickness, density and roughness under four error treatments: pull SD is 1 only with the full covariance.

<a id="prefs.monitor-drift"></a>
### Drift (level 2)
<!-- key: prefs.monitor-drift; controls: monitorDoubt_drift_SpinBox -->
*Preferences › Monitor doubt › Tests and thresholds…*

The witness this far off a line through its segment (an EXAFS scan's side of the edge): Monc and the sample parting slowly. Level 3 uses the strict value ("Drift (level 3)" in the same dialog).

<a id="main.error-model"></a>
### Error model
<!-- key: main.error-model; controls: errorModeComboBox, reflErrorsComboBox; also: 5 -->
*Main window › Errors pane; also Experiment layout › Reflectivity › Reduce & fit, the strip above the atlas, Errors*

Budget (the default since 2026-11-28): the monitor term is applied once to each whole sum, and the counting part is scaled ([Counting scale](#main.counting-scale), [Excess fraction](#main.excess-fraction)).

Legacy: per-pixel monitor term summed in quadrature, the numbers the program always gave (the legacy export files).

In the Experiment layout (Reflectivity › Reduce & fit, the strip above the atlas, Errors) the choices are: Default: the budget with its counting part × 1.08 and an excess X of 0.135 % of each point's net (lss_core.errors.DEFAULT: DEFAULT_COUNTING_SCALE and DEFAULT_EXCESS_FRACTION, #457, C112; budget errors the default since 2026-11-28). Budget: counting × 1, no X. Legacy: the legacy files' errors.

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

<a id="tools.patch-demo"></a>
### Fit demonstrator (window)
<!-- key: tools.patch-demo; controls: actionTool_patch_demo -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Reflectivity patching on synthetic scans with known truth: every method, the denoised data, pulls, factors, error bands; space bar for a new noise replicate.

<a id="tools.patch-demo-survey"></a>
### Fit demonstrator: survey over replicates
<!-- key: tools.patch-demo-survey; controls: actionTool_patch_demo_survey -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Every patching method over many noise replicates of the demonstrator's synthetic scans: bias, pull mean and pull SD per join, failures (the numbers behind the window's single replicate).

<a id="tools.focus-cases-resolution"></a>
### Focus at S1 or at the sample, and how much of σ_Q the beam explains
<!-- key: tools.focus-cases-resolution; controls: actionTool_focus_cases_resolution -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Calculated from the pooled beam widths at S1 and at the sample: what S1 cuts in each focus case, the beam's core + tail spread of angles with the focus at S1, and the edge width σ_Q a one-Gaussian fit reads from edges blurred by the beam alone, sampled and weighted like the real ones.

<a id="prefs.patch-foil-prior"></a>
### Foil prior
<!-- key: prefs.patch-foil-prior; controls: prefPatchFoilPriorCheckBox; also: 3 -->
*Preferences › Ref Patch*

Joint fit: at each join, combine the fitted factor with the absorber ratio of the calibrated foils, each weighted by its error (on by default since 2026-12-02, owner, #395). Not across a slit change (Monc/Monp moved by more than 3 %, or no Monp), nor where the fit and the foils disagree by more than 3 sigma: there the fit alone is used. On real series it moves the factor by more than 1 sigma at 2.4 % of joins and lowers the last scan's level error from 1.96 % to 1.72 % (docs/studies/ref_patch_real). The join table says "joint + foils" where it was used; the covariance sidecar carries the foils' shared errors.

<a id="tools.foil-fit-from-joins"></a>
### Foil thicknesses from the joins table
<!-- key: tools.foil-fit-from-joins; controls: actionTool_foil_fit_from_joins -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Six binary foil thicknesses fitted to the owner's 963 measured joins (hand-off 03), and every join's residual: a foil effect separated from a monitor that missed a slit change.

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

<a id="tools.compare-methods"></a>
### Old and new methods as CSV (C2, C10, C11, ...)
<!-- key: tools.compare-methods; controls: actionTool_compare_methods; also: 5 -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Old and new methods side by side on the same data, as CSV files with a manifest: error models, legacy vs pinhole GID, pinhole distance, exact vs per-axis pinhole angles, the footprint window, absorber factors, "Sum All" as the counts over the monitors vs the mean of the normalised frames, each frame's true incidence (header In_Rot vs α from L).

<a id="tools.ref-low-counts-real"></a>
### On real runs, do faint points sit on a high background? (#448, private data)
<!-- key: tools.ref-low-counts-real; controls: actionTool_ref_low_counts_real -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Every reflectivity series (up to 8 per run) of the private runs listed, reduced by the reader, with the raw counts in each box recovered from its own sums: the background under faint points, pooled and run by run (slide 0: 95.5 % of faint points have 5 or more counts per box). The public slide and table hold aggregates only; the per-point table stays under sample_data/private/.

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

<a id="tools.ref-patch-gauntlet"></a>
### Patching gauntlet (synthetic, judged)
<!-- key: tools.ref-patch-gauntlet; controls: actionTool_ref_patch_gauntlet -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Every patching method on many noise replicates of synthetic reflectivity under many conditions, judged by hand-off 08's rules (|mean pull| < 0.2, pull SD 0.9-1.15).

<a id="tools.ref-patch-survey"></a>
### Patching methods on real scans (survey)
<!-- key: tools.ref-patch-survey; controls: actionTool_ref_patch_survey -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Every patching method at every join of a SPEC file's reflectivity series; split scans give known truth on real curves; repeated scans give empirical pulls.

<a id="tools.pilatus1m-reflection"></a>
### Pilatus 1M: where the specular spot lands, frame by frame (hand-off 12)
<!-- key: tools.pilatus1m-reflection; controls: actionTool_pilatus1m_reflection -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Every frame of the 1M reflectivity scans you give it, reduced as Experiment.reflectivity reduces it (the spot found frame by frame, #238): its offset from the beam, how far it was from where the search expected it, its strength, whether it sat at the search's edge; per scan the kind (moving or followed), the offsets per 1/A and over a still detector's. Public tables carry anonymous labels and pixel offsets only; the key stays private. For the data sessions (hand-off 12).

<a id="tools.pilatus3-figures"></a>
### PILATUS3 200K: linearity, autogain, the low-count flat field, the mask tiers
<!-- key: tools.pilatus3-figures; controls: actionTool_pilatus3_figures; also: 3 -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The PILATUS3 study (#393) from DECTRIS's public calibration files: A, the loss at our settings (0.22 % at 1e4 cps to 17.3 % at 1e6; a log-log plot hides it) and the soft maximum, 1.5e5 cps for 0.5 % left after correction; B, the dead time under autogain against threshold (377 to 219 ns); C, a pixel's error as camserver stores it (its flat field missing at low counts) and after the reader's inversion (#390); D, the mask tiers of #391.

<a id="tools.qoff-study"></a>
### Qoff and Qc of R/R_F: the proposer's study (F79)
<!-- key: tools.qoff-study; controls: actionTool_qoff_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic reflectivity with a known angle offset: the edge fit and the roughness of ln R/R_F (robust and least squares) and the joint Qc + Qoff fit against the truth over offsets, samples, counts, outliers, resolution, a wrong Qc and the reader's patch; the NX school scans at the GUI's preset and at the proposals: figures Q1-Q5.

<a id="tools.qoff-resolution-study"></a>
### Qoff and the Qz resolution fitted together at the edge (hand-off 09)
<!-- key: tools.qoff-resolution-study; controls: actionTool_qoff_resolution_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic edges with a known angle offset and resolution, read by the joint fit (R_F with absorption smeared by a Gaussian, Qoff and σ_Q free), the same with water's roughness, and today's sharp proposer: the offset, the resolution, the sampling, a wrong β, counts, an outlier, fringes, DPPC; the NX school edge and its χ² at a fixed σ_Q: figures K1-K4.

<a id="tools.qoff-resolution-survey"></a>
### Qoff and the Qz resolution on real edge scans (survey)
<!-- key: tools.qoff-resolution-survey; controls: actionTool_qoff_resolution_survey -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Every reflectivity scan of a SPEC file that crosses the edge, reduced alone and fitted for Qoff and σ_Q together (with today's sharp proposal beside it): one CSV row per scan, for the local data agent's private edges (hand-off 09).

<a id="tools.excess-scatter-released"></a>
### Real examples: frames, series and windows from released runs (C63, before 2019)
<!-- key: tools.excess-scatter-released; controls: actionTool_excess_scatter_released -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The excess-scatter study on real data anyone can rerun: two reflectivity frames with the reader's boxes (R1), four cherry-picked series and their window pulls (R2), single windows, their weights, where the big ones sit and why six points (R3), and every window of 96 released series pooled against the 18 private runs (R4). From the committed extract in docs/studies/excess_scatter/released/ (runs before 2019, released by the owner for figures, anonymous).

<a id="prefs.reduction-options"></a>
### Reduction options
<!-- key: prefs.reduction-options; controls: prefReductionGroup; also: 3, 9, 10 -->
*Preferences › Reduction options (the group)*

Which path an action takes where the program has a legacy one and a new one (owner, 2026-11-23, Q13: nothing is removed). Ctrl+click on Ref Patch or on Fit lines runs the other path once and says so in the Messages pane (F86).

<a id="tools.reductus-compare"></a>
### reductus against the reader on NX scans 6-9 (#278)
<!-- key: tools.reductus-compare; controls: actionTool_reductus_compare -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

NIST's reductus (reflred 1.0.1) given the reader's counts, monitors and scales by hand (it has no SPEC or Pilatus loader): its normalisation, rescale and join (repeated Qz merged as ΣN/ΣM) against the reader's legacy and joint joins, point by point. Needs reductus, in its own environment.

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
<!-- key: prefs.patch-method; controls: prefPatchMethodComboBox, reflMethodComboBox -->
*Preferences › Reduction options; also Experiment layout › Reflectivity › Reduce & fit › ROI and patch, Patch*

How the scale factor at a join is fitted. Joint fit (default since 2026-11-22): one smooth curve in ln(R/R_F) through both scans, the factor fitted with it, from the overlap and up to 2 points either side; where its chi-squared is poor (p < 0.7) the window shrinks and the order rises until it fits, otherwise its error is inflated. Unbiased where the legacy fit is not (+5.5 % on a thick film's fringes, P1) and with honest errors (the legacy ones are 1.1-4.8 times too small), measured on synthetic scans (tests/tools/ref_patch_gauntlet.py). Legacy fit: scan b interpolated at the overlap points and one ratio fitted, as before; it reproduces older files exactly. Ctrl+click on Ref Patch uses the other fit once.

In the Experiment layout (Reflectivity › Reduce & fit › ROI and patch, Patch) the choice is made for that page: the joint fit of both scans in the overlap (lss_core.patching, the default since 2026-11-22, with the foil prior), or the legacy interpolated ratio, byte for byte the old files.

<a id="tools.excess-scatter"></a>
### Scatter beyond counting statistics: the estimators on known truth (DATA_NEEDS row 15)
<!-- key: tools.excess-scatter; controls: actionTool_excess_scatter -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Synthetic reflectivity series (water, DPPC, a 100 Å film) with a known per-point excess X, a slow drift or outliers (0.3 % and 3 % of points): the 6-point within-scan difference (core plus outliers, one Gaussian, median) against the truth (figure X1); a stated σ too small by a known s, and the scale model that finds it (figure X2); then the pull SD of today's joint fit on C61's joins with the within-scan excess measured on real data (pulls.csv).

<a id="tools.edge-sampling-study"></a>
### Should the critical edge be scanned in finer Qz steps?
<!-- key: tools.edge-sampling-study; controls: actionTool_edge_sampling_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Known truth: synthetic edges with the beam's core + tail and an extra Gaussian, sampled in steps of 0.001, 0.0005 or 0.00025 Å⁻¹ through the edge at the same time per point or the same total time, fitted by one Gaussian, the beam + a free Gaussian and the beam with a free tail fraction: precision, bias and whether χ² can tell the shapes apart, also for a softer edge.

<a id="tools.ref-guard-study"></a>
### Study A: how strict the joint fit's guard should be
<!-- key: tools.ref-guard-study; controls: actionTool_ref_guard_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The guard's p from 0.001 to 0.9, the guard off, an AICc average and the legacy factor on C45's six joins (C45 reproduced first), a downstream fit, the NX school joins beside the foil ratio, and a robustness map over fringe sampling and counts, on coinciding and staggered grids: figures A1-A8, R and RS.

<a id="tools.between-scans-example"></a>
### The covariance example of the error window's Between scans tab (#375)
<!-- key: tools.between-scans-example; controls: actionTool_between_scans_example -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

A synthetic four-scan reflectivity patched with between_scans=True, the sample moved 2 mm before the third scan: the scale factors' covariance Σ in its two parts, the overlap fits' own (stitch) and the between-scan step (the sidecar's optional term), with each join's Qz, minutes, move and step. Help, Error contributions, Between scans draws it as a grid of coloured numbers.

<a id="tools.error-contributions-real"></a>
### The error contributions of real reflectivity runs (released, before 2019)
<!-- key: tools.error-contributions-real; controls: actionTool_error_contributions_real -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The Reflectivity tab's split of each point's error (lss_core.error_budget) on four released real series: each part of σ/R against Qz for series A, under the defaults and with the 17c between-scan step error on, and the median share of the total variance of each part by series and Qz band.

<a id="tools.excess-setup-height"></a>
### The excess against the setup and the sample height (#507)
<!-- key: tools.excess-setup-height; controls: actionTool_excess_setup_height -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

C112's within-scan excess against what the SPEC headers say of the setup (the height stage, the CRL motors) and of the sample height: per scan, the time since its last height alignment and that alignment's change of centre in a fixed frame; rank correlations pooled within beamtimes, raw and with the counts and the Qz range held fixed; model (c)'s X per quartile; X and the faint s per setup and cycle against counting-only replays; each set's plateau below Qc and footprint length against its X; each beamtime's faint s and X (#504's table) by setup, with an exact rank test (figure setup_height.png, table setup_rank_test.csv). It reads the committed tables the private scripts wrote (no private file).

<a id="tools.excess-by-cycle"></a>
### The excess and the time noise by facility run cycle (#504, addendum A9)
<!-- key: tools.excess-by-cycle; controls: actionTool_excess_by_cycle -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

C112's within-scan excess and C113's fixed-position series, grouped by the facility run cycle of each beamtime (every private one is after the 2025-12-01 upgrade): X per beamtime in time order with its bootstrap over scans and its counting-only replays, the counting scale by counts per cycle, and C113's u at 10 s per series (figure by_cycle.png); C113's series and the per-beamtime closure summed by cycle; X's rank correlation with time and the counting scale's with X (trend.csv); the counting scales, model (a)'s and the calibrated one (counting_scale.csv). It reads the committed tables the private scripts wrote (no private file).

<a id="tools.guard-error-study"></a>
### The guard's error: why join error bars are too small on real data
<!-- key: tools.guard-error-study; controls: actionTool_guard_error_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

Study A's six joins with hidden per-point scatter (0-3 %): today's error rule against inflating by the unguarded fit's chi2, the larger inflation, the larger error, the guard off, and an oracle per-point budget; the NX school split. Figures G1-G3: only honest per-point errors fix both smooth and fringed joins.

<a id="tools.excess-remedy-study"></a>
### The join's error budget with the measured excess: scale, X, robust weights, clipping (C64)
<!-- key: tools.excess-remedy-study; controls: actionTool_excess_remedy_study -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

C61's six synthetic joins under truths built from C63 (its between-scan numbers on every point, the first and mistaken reading; the within-scan excess; the within-scan excess plus the between-scan part on the later scan's overlap points; none), fitted by today's joint fit with the stated sigma, sigma x 1.12, with or without 4-sigma clipping, the budget with X by Qz or by counts, Student-t or Cauchy re-weighting, or an oracle; the NX school split. Figures E1-E4: the pulls, the catastrophic misses, one join rescued and one ruined by clipping.

<a id="tools.qoff-edge-explainer"></a>
### The pieces of the puzzle: the edge, Qoff, the resolution, absorption
<!-- key: tools.qoff-edge-explainer; controls: actionTool_qoff_edge_explainer -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

One calculated figure (bare water, 10 keV, no data) that shows what the Qoff and resolution studies mean: a whole reflectivity curve, a close-up of the critical edge shifted by the angle offset and blurred by the resolution, what absorption does to the edge, how a wrong offset tilts R/R_F, and a glossary.

<a id="tools.guard-error-walkthrough"></a>
### Walkthrough: why join error bars are too small, from two scans to the verdict (C61, ELI5)
<!-- key: tools.guard-error-walkthrough; controls: actionTool_guard_error_walkthrough -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The whole chain of the guard's-error study, for the owner's standing order (2026-11-25): two scans and the factor read off their shared points, with and without 2 % hidden scatter; the joint fit drawn over its data with its residuals; the guard's ladder of p-values; the pulls and coverage over 400 replicates, today's rule against honest per-point errors; a fringed join, where inflating by the order-4 chi2 fails; and a real NX school scan split with a known factor: figures W1-W6.

<a id="tools.excess-scatter-walkthrough"></a>
### Walkthrough: scatter beyond counting, from one scan to the verdict (DATA_NEEDS row 15, ELI5)
<!-- key: tools.excess-scatter-walkthrough; controls: actionTool_excess_scatter_walkthrough -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The whole chain of the excess-scatter study (rule 13): one NX school scan with its counting errors; the 6-point difference within the scan; the likelihood and the core + outlier model on known truth; the real within-scan results by what they might follow, from the committed derived tables: figures W1-W4.

<a id="tools.qoff-walkthrough"></a>
### Walkthrough: the Qz offset from the raw frames to the judgment (F79, ELI5)
<!-- key: tools.qoff-walkthrough; controls: actionTool_qoff_walkthrough -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The whole chain on NX school scans 6-9, for the owner's standing order (2026-11-25): a raw frame and its counted box, R and R/R_F at the edge at Qoff 0 and at the proposal, the edge fit drawn over its data with its residuals (chi2/dof 75: the rounded edge), the bootstrap, and what the beamline's resolution reads as: figures QW1-QW5.

<a id="tools.join-miss-explainer"></a>
### What a join that misses is: same-absorber joins first, then the foils
<!-- key: tools.join-miss-explainer; controls: actionTool_join_miss_explainer -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

DATA_NEEDS 17c explained in two figures. C0, the clean test: a released same-absorber join from before 2019 (truth exactly 1), its fitted factor scored (a hit), the same join with the later scan 5 % brighter (a miss), and the pulls of the steady same-absorber real joins (pooled counts). C0b, the weaker test: a public NX school join scored against the calibrated foils, how certain the foils are, and like for like the extra error both tests need.

<a id="tools.ref-patch-biased-joins"></a>
### Why five gauntlet joins are biased (extension 4)
<!-- key: tools.ref-patch-biased-joins; controls: actionTool_ref_patch_biased_joins -->
*Tools menu › Reflectivity patching (its page: docs/TOOLS.md)*

The default joint fit's five biased designed joins and the covariance study's first join, redrawn with the gauntlet's seeds and fitted with the guard off, other orders and windows, noise-free.

<a id="main.error-contributions"></a>
### Error contributions...
<!-- key: main.error-contributions; controls: actionErrorContributions -->
*Main window › Help menu*

A window with every contribution to the error bars and example figures, one tab per experiment type (reflectivity first): counting in the signal and background boxes, the within-scan excess, the monitor, the patch's scale factors, and what no error bar holds (misses between scans, the Qz offset and resolution), each with its formula, its size on the example (NX school, or the loaded file's Ref Patch), where it is set and the study behind it. Added for #213 (owner, 2026-11-28).

<a id="ref.subphase-cacl2-10"></a>
### CaCl2 10 % (0.98 M) (Subphase menu)
<!-- key: ref.subphase-cacl2-10; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-cacl2-5"></a>
### CaCl2 5 % (0.47 M) (Subphase menu)
<!-- key: ref.subphase-cacl2-5; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-d2o"></a>
### D2O (Subphase menu)
<!-- key: ref.subphase-d2o; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook, density of heavy water at 25 °C (from memory; not opened). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-kcl-7"></a>
### KCl 7 % (0.98 M) (Subphase menu)
<!-- key: ref.subphase-kcl-7; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-nacl-1"></a>
### NaCl 1 % (0.17 M) (Subphase menu)
<!-- key: ref.subphase-nacl-1; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-nacl-10"></a>
### NaCl 10 % (1.81 M) (Subphase menu)
<!-- key: ref.subphase-nacl-10; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-nacl-3"></a>
### NaCl 3 % (0.52 M) (Subphase menu)
<!-- key: ref.subphase-nacl-3; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-nacl-6"></a>
### NaCl 6 % (1.07 M) (Subphase menu)
<!-- key: ref.subphase-nacl-6; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook of Chemistry and Physics, "Concentrative properties of aqueous solutions" (20 °C); from memory: the source could not be opened from this session (2026-11-24: the network does not reach it). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="ref.subphase-water"></a>
### water (Subphase menu)
<!-- key: ref.subphase-water; controls: -->
*Main window › Reflectivity tab, the Subphase menu beside Qc*

Sets Qc from this subphase's tabulated density: the tooltip gives the mass density at its temperature and the electron density that follows, and Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Source: CRC Handbook, density of water at 25 °C (from memory; not opened). Nothing is applied by itself: the Qc field changes only when this item is picked. See [Subphase](#ref.subphase).

<a id="tools.absorber-answer-figures"></a>
### Absorber steps and foils (hand-off 03 answer)
<!-- key: tools.absorber-answer-figures; controls: actionTool_absorber_answer_figures -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Figures of the owner's analysing repository (tools/absorber_steps.py, absorber_review.py, absorber_trust.py) from private data: measured steps, foil fits, the review of anomalous joins. Not regenerable here; the numbers behind them are in figdata/ and joins.csv.

<a id="tools.beam-size-vs-resolution"></a>
### Beam size against Qz resolution on real runs (private data)
<!-- key: tools.beam-size-vs-resolution; controls: actionTool_beam_size_vs_resolution -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

The owner's question: is the beam's height at the sample (sample-height scans) tied to the critical edge's resolution width? 349 real edges paired with the height scans nearest in time, run medians and within-run deviations, the correlation against five synthetic cases, and a bound on the distance between the sample and the focus. Made by the owner's PC's private generator (sample_data/private/xr/); not regenerable here; the numbers are the CSV and JSON beside the figures.

<a id="tools.excess-remedy-real"></a>
### σ × 1.12 on real split tests and foil joins (private data)
<!-- key: tools.excess-remedy-real; controls: actionTool_excess_remedy_real -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

DATA_NEEDS 17a and 17b: C56's real split tests (1109, two interleaved halves of one scan, the second × 0.8) and the real joins against the calibrated foils, through C64's arms (today, σ × 1.12, + 4σ clipping) and the reader's counting_scale 1.12 option: pull SD with intervals by run, coverage within ±1 and ±2, by period and Qz, and the calibration factor. 17c: where the real joins miss (slit changes, monitor ratio, minutes between scans, Qz, overlap position), the foil values tested run by run, and the extra step error between scans that would make steady joins honest. The owner's two causes of the steady joins' misses: weak signal on the earlier scan (S/B, counts) and a shift of the later scan (the reflected row and column, the reader's reflection_row). Made by the owner's PC's private generator (sample_data/private/xr/); not regenerable here; the numbers are the CSV and JSON beside the figure.

<a id="tools.focus-and-resolution"></a>
### Real edges refitted with the beam's own resolution (private data)
<!-- key: tools.focus-and-resolution; controls: actionTool_focus_and_resolution -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

285 real edges (the later beamtimes) refitted with the beam's core + tail resolution (focus at S1) against one Gaussian: χ² per model, the tail fraction and width the edges choose, the residual pattern under every model, and a known-truth check of both fits. Made by the owner's PC's private generator (sample_data/private/xr/); not regenerable here; the numbers are the CSV and JSON beside the figure. With it, the beam-vibration months against the later beamtimes, run by run: plateau scatter and wild points, edge width, tail fraction, beam width at the sample.

<a id="tools.qoff-resolution-real"></a>
### Angle offset and Qz resolution on real edges (private data)
<!-- key: tools.qoff-resolution-real; controls: actionTool_qoff_resolution_real -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Tools man's new edge fit (fresnel.fit_edge_resolution: angle offset and resolution width together) on 400 real edge scans and 96 released ones: simulated edges sampled like the real ones, the fit against the earlier Qz-resolution study, the residual pattern, the offset from series to series and what moves it. Made by the owner's PC's private generator (sample_data/private/xr/); not regenerable here; the numbers are the CSVs beside the figures.

<a id="tools.qz-resolution"></a>
### Qz resolution near the critical edge (private data)
<!-- key: tools.qz-resolution; controls: actionTool_qz_resolution -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

The width of the critical edge in 378 real reflectivity scans at 10 keV (DATA_NEEDS row 13, F79): the resolution per run and S1 gap, the fit's sensitivity, a known-truth check and the coverage of the fits' errors. Made by the non-cloud agent's private generator (sample_data/private/xr/); not regenerable here; the numbers are the CSVs beside them.

<a id="tools.ref-patch-real"></a>
### Reflectivity patching on real series (private data)
<!-- key: tools.ref-patch-real; controls: actionTool_ref_patch_real -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Hand-off 08's survey on 1832 real joins (DATA_NEEDS row 1): split-truth bias and pull SD per method and Qz class with bootstrap intervals, the guard at p 0.7, 0.3 and off. Made by the non-cloud agent from tests/tools/ref_patch_survey.py on private files; not regenerable here; the numbers are the CSVs beside the figure.

<a id="tools.within-scan-correlation-real"></a>
### Correlated error within a scan: the real data (private, #380, C107)
<!-- key: tools.within-scan-correlation-real; controls: actionTool_within_scan_correlation_real -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

C107 on C63's 384 private series (18 runs, pooled): the lag pattern of 6-point differences over its prediction for independent errors, beside the known truth's cases, and the mean z² of spaced windows relative to k = 1 (figure C2). Made by the owner's PC's private generator (sample_data/private/xr/scripts/scatter_correlation.py, which imports tests/tools/within_scan_correlation.py); not regenerable here; the numbers are the JSON beside the figure.

<a id="tools.xr-excess-scatter"></a>
### Real reflectivity: scatter beyond counting statistics (private data)
<!-- key: tools.xr-excess-scatter; controls: actionTool_xr_excess_scatter -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

The excess per-point scatter of 384 real reflectivity series (DATA_NEEDS row 15): the core excess, the scale on σ and the outlier share within a scan, overall and by Qz, counts, background and monitor (between-scan numbers set aside, owner 2026-11-25). Made by the non-cloud agent's private generator (sample_data/private/xr/); not regenerable here; the numbers are the real_*.csv beside the study, and the walkthrough draws them (W4).

<a id="ref.bad-pixel-list"></a>
### Bad Pixels (Reflectivity list)
<!-- key: ref.bad-pixel-list; controls: refBadPixListWidget; also: 3 -->
*Main window › Reflectivity tab, the Bad Pixels list, right of the frame's close-up*

Bad pixels corrected inside the signal box of each frame of the Ref Patch on show, by Qz: scan, frame and the pixels (x, y). The correction is the Pilatus tab's ([Bad pixel: iterations](#pilatus.bad-pixel-iterations), [factor](#pilatus.bad-pixel-factor)). Those points are marked with a cross on the plot below (F95).

<a id="ref.bad-pixel-roi-factor"></a>
### Bad Pixel Correction fac (the ROI's pass)
<!-- key: ref.bad-pixel-roi-factor; controls: refBPCFacLineEdit; also: 3 -->
*Main window › Reflectivity tab, the settings under the Qz list, the field after "Bad Pixel Correction fac:"*

A bad-pixel pass over the ROI's three boxes, signal and backgrounds (owner, Q-UI-B3: "a separate threshold for the ROI"), on the frame's counts before the sums: a pixel above 4 × this factor × the mean of its four neighbours, and above the frame's noise floor, takes the neighbours' mean; the pixels corrected are listed with the result. Used only when the [on](#ref.bad-pixel-roi-on) box beside it is ticked; off (the default, the owner, 2026-12-02): no pass, the numbers as before. Prefilled with 10, the factor to use (the owner: "off by default; when it is used, use the recommended factor"): main man's study (C62, 2026-11-25) found factor 10 removes 90 % of hot pixels on sparse synthetic frames and never touched a clean frame, while factor 3 can take half of a real sparse point. Used by Ref Patch and Analyze; scripted as exp.reflectivity(..., roi_bad_pixel_factor=).

<a id="ref.bad-pixel-roi-on"></a>
### on (the ROI's bad-pixel pass)
<!-- key: ref.bad-pixel-roi-on; controls: refBPCCheckBox; also: 3 -->
*Main window › Reflectivity tab, the box right of the Bad Pixel Correction field*

The ROI's own bad-pixel pass at the factor beside it (10, the recommended factor, C62). Off by default (the owner, 2026-12-02, #395): the ROI then stays as the frame's correction left it. The pass is recorded in the recipe as roi_bad_pixel_factor=. See [Bad Pixel Correction fac](#ref.bad-pixel-roi-factor).

<a id="ref.covariance"></a>
### + covariance
<!-- key: ref.covariance; controls: refCovarianceCheckBox -->
*Main window › Reflectivity tab, beside Save*

On by default (owner, 2026-12-01; the sidecar's step error reads about 10 % small, accepted). [Export](#ref.export) also writes <name>_ref.cov.json and <name>_rrf.cov.json beside the text files, for XModFit or any fitter that can use a covariance (format: docs/handoff/19, schema v1). The text files do not change. Each sidecar holds, point for point, the counting-only error, which scan(s) each point came from, and the covariance of the scans' scale factors: a factor's error is shared by every point of its scan and of every later scan, so the errors are correlated, and a fit that treats them as independent is overconfident (synthetic film fits: parameter pull SDs up to 4 instead of 1). The factors are those of the patch (joint or legacy, Preferences); their errors are recomputed from counting errors, inflated when the overlap scatters. Only for a Ref Patch reduction; nothing is written if the patch cannot be replayed exactly (a message says why).

<a id="ref.export"></a>
### Export (Reflectivity)
<!-- key: ref.export; controls: refExportPushButton -->
*Main window › Reflectivity tab, the row under the result*

Write the reflectivity as <name>_ref.txt (Qz, R, dR) and <name>_rrf.txt (R/R_F with the Qc and Qoff in the fields, whether or not R/RF is ticked), the files XModFit reads; with [+ covariance](#ref.covariance), the sidecar XModFit fits with. The name is proposed from the SPEC file, the sample (the macro that ran the series, when the file records it) and the scans; the folder is the one of the last Export (F105). Beside it: [+ ORSO](#ref.orso) and [+ legacy](#ref.legacy) add files, and [Save](#ref.save) keeps the result in the workbook.

<a id="ref.legacy"></a>
### + legacy
<!-- key: ref.legacy; controls: refLegacyCheckBox -->
*Main window › Reflectivity tab, beside Save, after + ORSO*

Off by default (owner, 2026-12-07). [Export](#ref.export) also writes <name>_ref_legacy.txt and <name>_rrf_legacy.txt: the same scans, drops and known ratios patched by the legacy method (the original oneDjoin: each scan scaled in turn, the error of its factor folded into its points), the files the reader wrote before the joint patch (byte for byte with the legacy error model and flat field, the settings they were written with). They are for regression checks and comparisons (covariance contract, docs/handoff/19 section 2.5), not for fitting: their error column leaves out how the errors of the factors carry from scan to scan. _ref.txt and _rrf.txt do not change. Only for a Ref Patch; a message says why when they cannot be made.

<a id="ref.orso"></a>
### + ORSO
<!-- key: ref.orso; controls: refOrsoCheckBox -->
*Main window › Reflectivity tab, beside Save, after + covariance*

On by default (owner, 2026-11-27). [Export](#ref.export) also writes <name>.ort, the ORSO reflectivity format (version 1.2, written by orsopy; reflectometry.org). Its header records the owner (Preferences > ORSO header), the sample (from the series macro), the beamline, the date of the first scan, the incident-angle range, the wavelength, the SPEC file and scans, and the reduction: the corrections in words and the lss_core script that reproduces the curve. Its columns are Qz, R, sR as in _ref.txt, and sQz: the Qz resolution fitted at the curve's own critical edge with the Qc above (owner, 2026-11-28, #168), one value for the curve; the wavelength spread's part, which grows with Qz, is not in it. Where that fit is flagged (resolution at its bound, too few points beside the edge) there is no sQz column and the header says why. The text files do not change.

<a id="ref.provenance"></a>
### The provenance line (Reflectivity)
<!-- key: ref.provenance; controls: refProvenanceLabel, reflProvenanceLabel -->
*Main window › Reflectivity tab, under the result plot; also Experiment layout › Reflectivity › Reduce & fit, under the atlas*

In the main window, how the reflectivity on show was made, in one line: the method (Analyze point by point, or the Ref Patch method with its known ratios), the error model (budget or legacy), the absorber model (calibrated foils or the absorber factor), the scans, the points dropped or masked, and the saved version (F96, owner, 2026-11-23, Q-UI-B5). Its tooltip says the same in full: for a Ref Patch the fit at each join and its factors, the errors and absorbers as in use when the patch was made, the scans with any dropped in the identical-scans window or merged as repeats, the checks (beam centre more than 2 px off: open squares; corrected bad pixels in the signal box: crosses; half or more of the box a band along the row: open circles, #506, kept as measured), the points masked from the start, and whether the result is in the workbook. Before there is a result the tooltip reads "How the reflectivity on show was made: nothing to show yet." The tooltip is long on purpose: it is this result's own record, not an explanation, so its text changes with the result and the pointer below it names this entry.

In the Experiment layout (Reflectivity › Reduce & fit, under the atlas) the line says where the result on show came from (ngui principle 5): the series, the patch method, the error model, the normalisation, the ROI and the saved version. The recipe that remakes it is in the workbook (Saved sheet).

<a id="ref.qoff-mode"></a>
### Qoff set by (way)
<!-- key: ref.qoff-mode; controls: refQoffModeComboBox, refQoffLineEdit, reflQoffModeComboBox -->
*Main window › Reflectivity tab, right of Qoff; also Experiment layout › Reflectivity › Reduce & fit, right of Qoff*

How Qoff is set by itself, for every Ref Patch result and again whenever Qc changes (owner, 2026-12-03, #429; 2026-12-21, #864: "get q offset as best as we can, along with the resolution of q, don't scale by any bogus factors, and do these things without user input"). Picking a way sets Qoff at once, over a typed value; the Propose button this box replaced went in #864, since the box holds the other ways.

Qres and Qoff joint fit (the default): Qoff and the Qz resolution fitted together at the critical edge (lss_core.fresnel.fit_edge_resolution: R_F with the subphase's absorption, smeared by a Gaussian of width σ_Q, times a smooth factor, from 0.6 Qc to 0.030 1/A, with Qc and the absorption held at the subphase's). It reads the angle offset itself: a sharp R_F reads part of the resolution as offset, about 1e-4 1/A too negative on the owner's 10 keV edges, and its value jumps with where the edge falls between the measured points (docs/studies/qoff_resolution_real). Where this fit cannot separate a width from the offset (the width at its bound, ill-conditioned, or too few points on either side of the edge, as on the NX school file), the sharp edge fit is used and Messages says why. The width it fits is shown [beside the box](#ref.sigma-q).

Edge fit, sharp: the model fit of the plateau and the drop with a sharp R_F (the default until #864). Roughness: the smoothness of ln R/R_F near the edge, the by-eye criterion. Edge fit + SPEC file: an edge fit helped by the file's other data (the sh scans, the sample height, the energy, the neighbouring series); not built yet, so the sharp edge fit is used. Manual: Qoff is not set by itself (the width is still fitted and shown).

A Qoff typed into the field is kept until a way is picked again. The value set, its error over the counting errors and the fit's chi2/dof are in the Messages pane: no error is widened by the misfit (owner, 2026-12-18: "I don't believe the sqrt(chi-squared/dof) is legit statistics"). Qoff moves by about 8e-5 1/A between the series of one run on the owner's data, more than its counting error; the covariance sidecar gives that spread as its error.

In the Experiment layout the same box sits right of Qoff on Reduce & fit's strip, and does the same after each reduction (lss_core.qoff_auto): the series is reduced, Qoff and σ_Q are fitted at its edge, and where the way's Qoff differs from the one in the box the series is reduced again with it, so that the result, its recipe and its save all name the Qoff it was made with. The way is the old GUI's preference, so the two windows agree.

<a id="ref.sigma-q"></a>
### σQ (the fitted Qz resolution)
<!-- key: ref.sigma-q; controls: refSigmaQLabel, reflSigmaQLabel -->
*Main window › Reflectivity tab, right of the box that sets Qoff; also Experiment layout › Reflectivity › Reduce & fit, right of the box that sets Qoff*

The Qz resolution of the reflectivity on show, fitted with Qoff at the critical edge for every Ref Patch result (#864, owner 2026-12-21): the standard deviation σ_Q, in 1/A, of a Gaussian smearing in Qz. Messages gives it with its FWHM (2.355 σ_Q), the angle spread it means, σ_Q/(4π/λ), its error over the counting errors and the fit's chi2/dof. A dash means no width was fitted: an Analyze curve before a way is picked, or a fit that could not separate a width from the offset (Messages says why).

On the owner's 10 keV edges the median is 3.8e-4 1/A (FWHM 8.9e-4); the runs' medians lie between 2.8e-4 and 5.4e-4. It is the beam's own spread of angles, set by the focusing, not by the slits (docs/studies/qz_resolution, docs/studies/focus_and_resolution). Read it as an effective width, good to about 30 %: real edges miss the one-Gaussian model (chi2/dof about 40), the beam's angles are a narrow core with a wide tail, and with steps of 0.001 1/A the width rests on the two points on either side of the edge (docs/studies/qoff_resolution_real). Between the scans of one run it scatters about 15 %, more than its counting error. It is saved with the result: in the result's saved settings (qres, with its FWHM, angle spread and chi2/dof), the covariance sidecar (sqz), the .ort file's sQz column and the workbook.

After the dot comes the run's median (#864, owner 2026-12-22: "Add per-run median"): the median σ_Q of the same joint fit over the edges of the open SPEC file, at the energy of the curve on show. The edges are the first scan of every reflectivity series that crosses the critical edge (from below 0.875 Qc to above 1.2 Qc, the studies' selection), each reduced alone with the tab's ROI, background, bad pixels and error model. The reader works it out by itself on a thread after each Ref Patch result, with a line in the status bar whose Cancel keeps the edges fitted so far; '…' means it is still being worked out, and a dash that no edge of the run read a width at that energy. Each edge is fitted once: a growing file is fitted only where it gained an edge, and the same file opened again is not fitted again. Messages gives the median with its quartiles, FWHM and angle spread, how many edges read a width, how many read none and how many could not be fitted (frames absent, too few points). An edge whose fit reads no width is left out, not counted as zero; so is one whose width reads below 1e-4 1/A, the studies' floor, where a width cannot be told from zero (Messages counts them as below the floor: the fit's own refusals miss about half of truly sharp edges, and one of the owner's runs read a median of 5e-5 before this). The spread between a run's edges, about ±15 % in the studies, is the median's honest uncertainty, not one fit's error. Each energy has its own median, since σ_Q grows with the energy at a fixed spread of angles. The workbook keeps it in its Settings sheet (section qres_run, with each edge it was made of), as the SPEC file's, not a result's; a script gets it from Experiment.qres_run().

<a id="ref.rrf-resolution"></a>
### R_F with resolution
<!-- key: ref.rrf-resolution; controls: refRrfResolutionCheckBox, reflRrfResolutionCheckBox -->
*Main window › Reflectivity tab, the result plot's options, right of R/RF; also Experiment layout › Reflectivity › Reduce & fit, right of σQ*

Divide R/R_F by R_F smeared by the fitted Qz resolution, with the subphase's absorption, instead of the sharp R_F (#864; owner, 2026-12-21: "Make fresnel normalization with resolution an option, off by default"). Off by default; the legacy files' R/R_F stays the sharp one unless this is ticked.

With the sharp R_F, an edge smeared by the resolution shows a dip and a peak in R/R_F; a Qoff fitted with a sharp R_F partly hides them. With the Qoff fitted with the resolution (the default way) and this ticked, R/R_F runs continuously through the edge (calculated on a model edge: docs/notes/2026-12-21-qoff-should-use-the-resolution.md). Away from the edge the two R_F hardly differ: for σ_Q 3.8e-4 1/A and water at 10 keV, by 0.4 % at Qz 0.03 1/A, 0.07 % at 0.05 and under 0.02 % above 0.1. Where no width was fitted for the curve on show, the sharp R_F is used and Messages says so. When ticked, Export, the covariance sidecar and Save use the same R_F, and the recipe and the saved settings name it (rf_smear), so a remake and a later export do too. Reference files are drawn with the sharp R_F.

<a id="ref.roi-closeup"></a>
### ROI close-up (Reflectivity)
<!-- key: ref.roi-closeup; controls: refRoiImage, reflAtlasRoiImage; also: 3 -->
*Main window › Reflectivity tab, the frame's close-up, between the Qz list and the bad pixels; also Experiment layout › Reflectivity › Reduce & fit, right of the atlas*

The same panel as the Pilatus tab's [ROI close-up](#pilatus.roi-closeup), drawn for the frames of the Reflectivity tab; what it shows and how to zoom it are there. Its [profiles](#ref.roi-profiles) are beside it, and its settings under it are [Log](#ref.roi-log), [per s](#ref.roi-per-second) and [Fit](#ref.roi-fit).

In the Experiment layout the atlas's close-up (Reflectivity › Reduce & fit, right of the atlas) shows the point on show (the first, or the one clicked): the point's frame, zoomed to its boxes (white: signal, cyan: background; the pixels outlined are the pixels summed). The whole frame is there: the wheel zooms, a drag pans. See [The point's frame](#exp.ref.roi-title).

<a id="ref.roi-fit"></a>
### Fit (ROI close-up, Reflectivity)
<!-- key: ref.roi-fit; controls: refRoiFitPushButton; also: 3 -->
*Main window › Reflectivity tab, under the ROI close-up*

Show the close-up's region again (the boxes and their margin), after a wheel zoom or a drag. A zoom is otherwise kept for the next frame while the region is the same. The twin of [Fit on the Pilatus tab](#pilatus.roi-fit); see [ROI close-up](#ref.roi-closeup).

<a id="ref.roi-log"></a>
### Log (ROI close-up, Reflectivity)
<!-- key: ref.roi-log; controls: refRoiLogCheckBox; also: 3 -->
*Main window › Reflectivity tab, under the ROI close-up*

Log colour scale of the close-up and log profiles (the default: the reflected beam and the diffuse scattering around it both show, owner F71). The close-up has its own scale, from its signal box; the frame's Log Int is not changed. One setting for both tabs, kept until another SPEC file is opened: it is the same setting as [Log on the Pilatus tab](#pilatus.roi-log). See [ROI close-up](#ref.roi-closeup).

<a id="ref.roi-per-second"></a>
### per s (ROI close-up, Reflectivity)
<!-- key: ref.roi-per-second; controls: refRoiPerSecondCheckBox; also: 3 -->
*Main window › Reflectivity tab, under the ROI close-up*

Show the numbers (signal S, backgrounds B, net) as raw counts per second: the counts in each box divided by the counting time (SPEC Seconds; summed over the frames when there are several). No monitor and no absorber factor, with the raw counts' own relative errors. That is what saturation and absorber choices are judged by (F20, #192). The close-up and its colour bar stay per Monc, and nothing exported changes. One setting for both tabs: it is the same setting as [per s on the Pilatus tab](#pilatus.roi-per-second).

<a id="ref.roi-profiles"></a>
### ROI profiles (Reflectivity)
<!-- key: ref.roi-profiles; controls: refRoiCanvas; also: 3 -->
*Main window › Reflectivity tab, right of the ROI close-up*

The profiles of the [ROI close-up](#ref.roi-closeup): each column summed over the signal box's rows and each row over its columns, the boxes shaded and the background level subtracted dotted. The twin of the Pilatus tab's [ROI profiles](#pilatus.roi-profiles).

<a id="ref.rrf"></a>
### R/RF
<!-- key: ref.rrf; controls: refRRFCheckBox -->
*Main window › Reflectivity tab, the result plot's options*

Plot R divided by the Fresnel reflectivity R_F(Qz + Qoff) of the Qc in the field (on by default, owner 2026-12-03, #429). A display choice: Export always writes both _ref.txt and _rrf.txt (owner, 2026-11-26); Save stores R/RF in the workbook while this is ticked.

<a id="ref.save"></a>
### Save (Reflectivity)
<!-- key: ref.save; controls: refSaveWorkbookPushButton, reflSavePushButton -->
*Main window › Reflectivity tab, beside Export; also Experiment layout › Reflectivity › Reduce & fit, the strip above the atlas, and Patching's strip*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files.

In the Experiment layout each result is also saved by itself when made; a Save adds a version you chose. While a change waits to be reduced the button is off and says: "The result on show was made with other settings; it saves once it is reduced again."

<a id="ref.subphase"></a>
### Subphase
<!-- key: ref.subphase; controls: refQcSubphaseToolButton, refQcLineEdit -->
*Main window › Reflectivity tab, right of Qc*

Set Qc from the subphase: its tabulated density gives the electron density and so Qc = 4 sqrt(pi r_e rho_e) (lss_core.fresnel). Set Qc first: a wrong Qc moves Qoff one for one. The densities are from memory (each entry says its source). The menu offers [water](#ref.subphase-water), [D2O](#ref.subphase-d2o), [NaCl 1 %](#ref.subphase-nacl-1), [3 %](#ref.subphase-nacl-3), [6 %](#ref.subphase-nacl-6) and [10 %](#ref.subphase-nacl-10), [KCl 7 %](#ref.subphase-kcl-7), [CaCl2 5 %](#ref.subphase-cacl2-5) and [10 %](#ref.subphase-cacl2-10), and "From an electron density..." for a value of your own. The Qc field changes only when one is picked; Qoff and the Qz resolution are then fitted again at the new Qc by themselves ([Qoff set by](#ref.qoff-mode)).

<a id="errors.bs-coverage"></a>
### How much extra error makes the error bars honest? (Error contributions, Between scans)
<!-- key: errors.bs-coverage -->
*Error contributions window › Between scans tab, the middle figure (the plot has no name of its own)*

X is the extra error at which 68.3 % of the joins fall inside 1 error bar, |fitted − true| < √(σ² + σ_true² + X²) (the dot on each curve), read off per class; these are the step table's values (patching.BETWEEN_SCANS_SPLIT). The 95 % companions, inside 2 error bars, are larger (13 % and 23 % where the slope changed, 4.8 % and 9.2 % otherwise): the tails are heavier than a Gaussian's. Above Qz 0.25 the 8 unmoved joins (one run) are too few for a curve; they get 5.6 %, the X of all 168 steady joins there. Between 0.05 and 0.25 the unmoved joins reach 68 % at 0.48 % (0–1.2 % by run) but get none (the owner: moved joins only). History: 5.6 % for every join above 0.25 until 2026-12-03; then 6.9 % for all moved joins; since the slope class, 12 % and 5.6 %. Pooled curves: docs/studies/excess_remedy_real/slopes/coverage_slope.csv.

<a id="errors.bs-matrix"></a>
### Who shares whose doubt: the covariance of the scan levels (Error contributions, Between scans)
<!-- key: errors.bs-matrix -->
*Error contributions window › Between scans tab, the right figure (the plot has no name of its own)*

A synthetic reflectivity of four scans (known truth; tests/tools/between_scans_example.py), patched with between_scans=True. The sample stayed for S2; it moved 2 mm before S3, onto a spot whose curve has another slope (the slope check flags that join), and 2 mm more before S4, on a spot like S3's. Σ is in (ln units)², shown × 10⁴ so a cell reads in %²: √ of a diagonal cell is that scan's level error in %. S1 is the anchor (0). A scan glued onto another inherits its doubt, so the numbers grow down the diagonal and a row shares its cells with the scans after it. The cell shade is the total; the legend tells the two parts apart. The covariance sidecar (.cov.json) keeps them apart too: "stitch" (blue) and the optional term "between_scan" (green), which a fit may switch on (lss_core.gls.load(optional=...)).

<a id="errors.bs-misses"></a>
### When the sample moves, the scans stop lining up (Error contributions, Between scans)
<!-- key: errors.bs-misses -->
*Error contributions window › Between scans tab, the left figure (the plot has no name of its own)*

The 825 steady real joins at 10 keV of 14 later beamtimes (private data, pooled numbers only: docs/studies/excess_remedy_real/slopes/step_term_slope.csv), in the classes the step table uses. Miss: |fitted − true| > 3 √(σ² + σ_true²). Whiskers: 95 % from resampling whole runs. "Moved": Sample_X (or Tilt) changed by more than 0.001 between the two scans' headers; Sample_H is not counted, it follows the angle at every join. "Slope changed": the slope check flagged the join (|z_slope| ≥ 3); a moved join it cannot judge (fewer than 3 overlap points a side: 20 above 0.25) counts with "slope unchanged", as the reader does. Below Qz 0.05, and between 0.05 and 0.25 less than a minute apart, the sample never moved. Above 0.25, 160 of 168 joins moved; the 8 that did not (one run) all hit.

<a id="errors.bs-steady"></a>
### What to expect at a join (Error contributions, Between scans)
<!-- key: errors.bs-steady; controls: errBsExpectLabel -->
*Error contributions window › Between scans tab, the title of the table at the bottom*

Steady: no slit blade (S0–S4) moved between the two scans' headers, Monc/Monp across the join within 3 %, and the same monitor gain. An absorber change is allowed: such a join is scored against the calibrated foils instead of exactly 1. Steady says the beam and its monitor behaved; it says nothing about the sample, which is what "moved" and the slope check look at.

<a id="errors.bs-table"></a>
### Situation at the join (Error contributions, Between scans table)
<!-- key: errors.bs-table; controls: errBsExpectTable -->
*Error contributions window › Between scans tab, the table at the bottom*

Which joins need which extra error, from the real joins of the later beamtimes at 10 keV (pooled, private data): docs/studies/excess_remedy_real/joins (the move) and .../slopes (the slope check). Miss: the fitted factor more than 3 error bars from the true one. Extra error needed: the X for which 68 % of the joins fall inside 1 error bar (95 % inside 2), σ_new = √(σ² + X²). "…" rows split the row above by the slope check (|z_slope| ≥ 3: the curve's slope differs across the join), on the joins with 3 or more overlap points a side. Steady: no slit blade (S0–S4) moved between the two scans' headers, Monc/Monp across the join within 3 %, and the same monitor gain. An absorber change is allowed: such a join is scored against the calibrated foils instead of exactly 1. Steady says the beam and its monitor behaved; it says nothing about the sample, which is what "moved" and the slope check look at.

<a id="errors.bs-terms"></a>
### Between scans: the step error that the overlap fit cannot see (Error contributions)
<!-- key: errors.bs-terms; controls: errBsHeadLabel -->
*Error contributions window › Between scans tab, the heading*

What this tab explains, in words used throughout:

- join: where two scans are glued: the later scan is scaled by a factor fitted where they overlap
- scale factor (level): the number a scan is multiplied by so that it lines up with the scan before
- true factor: known for these real joins: exactly 1 when both scans used the same absorber, else the step the calibrated foils predict
- overlap: the Qz range both scans measured: where the factor is fitted
- error bar σ (of a factor): how sure the overlap fit is of the factor; 3 σ is the miss threshold
- hit: a join whose fitted factor is within 3 error bars of the true factor
- miss: a join whose fitted factor is more than 3 error bars from the true factor
- step d: ln(fitted / true factor): how far off a join is, in % (the Joins and misses tab)
- steady: no slit blade moved, Monc/Monp within 3 % and the same monitor gain across the join: the beam and its monitor behaved. An absorber change is allowed (scored against the foils)
- moved: Sample_X or Tilt changed by more than 0.001 between the two scans (the beam is on another spot)
- slope changed: the slope check: the curve's slope differs across the join by 3 or more of its errors (|z_slope| ≥ 3; the join table's "slope changes"); not judged with fewer than 3 overlap points a side
- X: the extra step error between scans, added in quadrature to the factor's own error: σ_new = √(σ² + X²)
- Σ (covariance): the table of how unsure each scan's level is (diagonal) and how much of that doubt two scans share (off the diagonal); in (%)² of the level
- stitch / between_scan: the sidecar's two terms: the overlap fits' own Σ, and the step error's Σ, kept apart so a fit can switch the second on or off

Where it is set: Preferences, Reduction options, "Between-scan error" (on by default since 2026-12-08, #520), or Experiment.reflectivity(between_scans=True). The study: docs/studies/excess_remedy_real/joins/summary.md.

<a id="errors.joins"></a>
### Joins and misses (Error contributions)
<!-- key: errors.joins -->
*Error contributions window › Joins and misses tab, the figure (the plot has no name of its own)*

Made-up data (a fixed seed), not a measurement: one earlier scan and three versions of the later one. The join's fit is the reader's: the weighted mean of ln(earlier / later) over the shared points, its error inflated by √max(1, χ²/dof) when the points scatter more than their errors say (C). "Miss" is the study's word (docs/studies/excess_remedy_real/joins): |fitted − true| > 3 σ. X is the reader's value for each case (patching.BETWEEN_SCANS_SPLIT, above Qz 0.25): 5.6 % for a moved join whose slope did not change (B), 12 % for one whose slope changed (C); a hit (A) is drawn without it. The real joins: the Between scans tab.

<a id="errors.ref-example"></a>
### Example (Error contributions, Reflectivity)
<!-- key: errors.ref-example; controls: errExampleComboBox -->
*Error contributions window › Reflectivity tab, top row*

The data the figures and the table's sizes come from: the public NX school file (scans 6–9 with the default patch and errors: budget, counting × 1.08, + 0.135 %), or the loaded file's Ref Patch, rebuilt from its recipe (lss_core.live.remake) with the settings it was made with, or a real run released for figures (before 2019, anonymous: Reflection guy's series A, docs/studies/error_contributions_real/breakdown_A.csv; no frame is shown).

<a id="errors.ref-frame"></a>
### The frame the counting error comes from (Error contributions, Reflectivity)
<!-- key: errors.ref-frame; controls: errFramePlotWidget -->
*Error contributions window › Reflectivity tab, the frame at the right of the figure*

Where the counting error comes from: one frame (log colour scale, per Monc) with the signal box (white) and the two background boxes (cyan) that Ref Patch sums, and the raw counts in each. The net signal is S − (L + R)/2, and its variance N_S + (N_L + N_R)/4, before the monitor and the counting scale.

<a id="errors.ref-parts"></a>
### Each part of the error bar (Error contributions, Reflectivity)
<!-- key: errors.ref-parts -->
*Error contributions window › Reflectivity tab, the figure at the left (the plot has no name of its own)*

Above: each part of the error bar as a % of R against Qz (lss_core.error_budget), each with its own colour, line style and marker (the legend on the right). The thick black line is the total (√diag C); the dashed grey line is the _ref.txt error column (the patch's folded column). Below: each part's share of the point's total variance, in the same colours with a texture each; the bands add up to 100 %. The shaded bands and S6, S7, ... mark which scan each point comes from; a dotted line marks a join, where the next scan's scale factor (and so the patch's error) begins. Hover over either panel for every part's value at that Qz. The measurement parts add in quadrature to the measurement error exactly; with the patch they add to the total.

<a id="errors.ref-table"></a>
### Contributions table (Error contributions, Reflectivity)
<!-- key: errors.ref-table; controls: errContributionsTable -->
*Error contributions window › Reflectivity tab, the table under the figures*

Every contribution to a reflectivity point's uncertainty: those in the error bar and those that are not (misses between scans, the Qz offset and resolution). Double-click a study to open it.

<a id="exp.ref.roi-checks"></a>
### Checks of the boxes (atlas close-up)
<!-- key: exp.ref.roi-checks; controls: -->
*Experiment layout › Reflectivity › Reduce & fit, the atlas's close-up, the line under the sums*

Checks of the boxes on this frame, display only (owner, Q-IMG-7, 2026-11-23): the peak off centre by more than 25 % of the half-width; more than 1 % of the net intensity on or beyond the box edge (clipped); a background box 2 px or less from the signal box; pixels above the count-rate limits (F97); the direct beam inside a box; a box that runs off the frame. Position and clipping are judged only when the net signal is above 3 σ. When a check fires, its tooltip starts with the reason. It is the same line as under the close-up of the Pilatus and Reflectivity tabs; see [ROI close-up](#ref.roi-closeup).

<a id="exp.ref.atlas-errors"></a>
### Errors (atlas)
<!-- key: exp.ref.atlas-errors; controls: reflAtlasErrorsComboBox -->
*Experiment layout › Reflectivity › Reduce & fit, above the atlas*

How each point's error is drawn: 1σ bars of the total (Detail's default; Comparison, the View box's default, draws the ±1σ band) or of the measurement alone (counting, excess, monitor), 2σ bars, a ±1σ or ±2σ band, violins (a Gaussian of σ in the plotted axis), or the error budget's parts in Help › Error contributions' colours: stacked by their shares of the variance (the segments add to σ), or each part's own σ side by side (they do not add). The Errors track shows σ/R in % stacked the same way.

<a id="exp.ref.slit"></a>
### Slit (H,V) px
<!-- key: exp.ref.slit; controls: reflSlitLineEdit -->
*Experiment layout › Reflectivity › Reduce & fit, the strip above the atlas (its ROI group: Slit px, BG offset, BG dir, Qc, Qoff)*

The ROI box, horizontal and vertical pixels ("H,V"), as the Reflectivity tab's Slit(H,V); the reader sums slit − 2 (PHYSICS_ISSUES P12). On the Pilatus 1M the box turns with the frame (#238).

<a id="exp.ref.join-table"></a>
### The joins and their points (Patching)
<!-- key: exp.ref.join-table; controls: reflJoinTree -->
*Experiment layout › Reflectivity › Patching › Numbers*

One table of every point of every join of the patch, each join's overlap points under its row (the owner, 2026-12-23, #882: "only one selector list", then "numeric details on every single point are in a subtab in a nice table"). The sub-tab Figures beside it holds the two figures, large: the patched curve, where the join on show is banded blue and labelled with its scans, the scale on scan b and its own factor, an accepted join is banded green with a ✓ over it, each scan's stretch is drawn in its colour, and a click on a band or its number goes to that join; and the join on show's close-up with a box of its numbers: the join and its overlap, its own factor, the scale on scan b and where it came from, the joint fit (order, window, χ² p), a possible damage, the flags and the foils' step (the owner, 2026-12-23: "remove redundant titling of which join it is, you can let the annotation on graph carry the purpose": no heading line names the join). Above the sub-tabs a slim strip holds the patch method, the between-scan tick, Reduce as settings change, Reduce and Save, with the summary under them (m882v a1); the step marker (1 ✓ · 2 · 3) sits beside the sub-tabs. A join's row says its scans, its overlap, its factor (this join alone: how much scan b is scaled at this join, from the reader's join checks), its step against the calibrated foils where the absorbers differ (in % and its pull z), and its flags (slit blades moved, Monc/Monp jump, a slope change, P29). The join on show is highlighted and opened: untick a point to leave it out, choose the scale on scan b below (all joins up to this one: as reduced, the joint fit alone, the foils' ratio), and Apply or Next. A join turns green once accepted (Apply, or Next past it). Click another join to go to it; a change not applied is applied first. A point can also be left out or put back by a click on the close-up, where a left-out point stays as a hollow, faded ghost. The column "in the fit" says ✓ where the joint fit used the point, "left out (on Apply)" where it is unticked but not yet applied, and ✗ where an applied drop took it out (Restore this join's drops brings it back). R and σ of scan b are listed × the scale on it, on scan a's scale as the close-up draws them; the value as measured is in the cell's tooltip.

<a id="exp.ref.roi-title"></a>
### The point's frame
<!-- key: exp.ref.roi-title; controls: -->
*Experiment layout › Reflectivity › Reduce & fit, the atlas's close-up, its title*

The ROI close-up of the Pilatus tab (roipanel.RoiPanel), for the point on show: the series' first point as soon as it is reduced (the owner, 2026-12-25, m882rf: "always show point details (show first point by default)"), or the point clicked on the atlas, kept when the same series is reduced again. It shows the frame of the point, the signal box and both background boxes as Ref Patch sums them, the profiles and the sums. Its parts are [the frame](#ref.roi-closeup), [the sums of the boxes](#exp.ref.roi-sums) and [the checks](#exp.ref.roi-checks).

<a id="exp.ref.atlas"></a>
### The reflectivity atlas
<!-- key: exp.ref.atlas; controls: reflAtlasCanvas -->
*Experiment layout › Reflectivity › Reduce & fit, the large figure*

The reflectivity atlas (#449): everything that goes into the curve. It opens on Comparison (the owner, 2026-12-25, m882rf): the points in one colour with a ±1σ band, the clutter off. Detail, one choice away in the View box, adds the layers: points coloured by the scan they came from (half and half where two scans share a Qz); the joins as bands coloured by their worst flag (red: inspect, possible damage: a poor joint fit or a slope change across the join); the joint fits; the edge with the Qoff fits; the tracks under the curve, each named inside its lane. Click a point: its frame in the close-up on the right (the first point is shown on arrival). In Detail, click a join: Reflectivity › Patching opens at that join.

<a id="exp.ref.roi-sums"></a>
### The sums of the boxes (atlas close-up)
<!-- key: exp.ref.roi-sums; controls: -->
*Experiment layout › Reflectivity › Reduce & fit, the atlas's close-up, under the profiles*

The sums of the boxes outlined, as the reduction makes them (TwoDDetector.sumROI, netROI): S, the signal box ± its error; B, the two background boxes; net = S − (B1 + B2)/2 ± its error, and the error in per cent. The atlas's close-up shows them frame by frame, the boxes where Ref Patch sums them (lss_core.reflectivity.frame_row), in counts per Monc with the absorbers in, before the join factors, whatever the norm badge and the absorbers badge say: the reduction's rows are divided as they say, so under the default (absorbers out) a point with absorbers in the beam has rows larger than these sums by 1/T(n) (#961). The tooltip of the label itself gives the live values of the frame on show: its centre and offset in pixels from the beam pixel (on a Pilatus 1M, whether the spot was found there or not and the prediction used), the slit used and the background offset.

<a id="exp.ref.atlas-view"></a>
### View (atlas)
<!-- key: exp.ref.atlas-view; controls: reflAtlasPresetComboBox -->
*Experiment layout › Reflectivity › Reduce & fit, above the atlas*

Two sets of defaults (the owner, 2026-12-03): Detail shows every layer; Comparison turns the tracks, joins, inset and parts off and draws a 1σ band. Any layer can be ticked on in either. The box opens on Comparison (the owner, 2026-12-25, m882rf: "make the 'compare' (simple plot) the default"); in Detail each track lane's name is inside the lane, at its top left.

## 5. GID reduction
<!-- section: 5; manual: 06_gid.md, gid_patching.md -->

<a id="tools.gid-low-counts"></a>
### A faint GID map cell's error bar, and the sums of faint cells (#448)
<!-- key: tools.gid-low-counts; controls: actionTool_gid_low_counts -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

One cell's exact Poisson coverage, and synthetic pinhole maps (two Qz levels of 41 frames, as NX 11 + 12) patched by the reader at 0.01 to about 900 expected counts a cell (1-99 %: 0.04-88 at the lower count level, 0.15-350 at the higher): how often I ± σ holds the truth with σ = √ΣN/ΣW (before), with one count added below 3.5 counts (the reader now) and always; and for sums of 1-64 rows, the counting parts only, each cell's σ in quadrature, and one count added once per faint block (the reader now), with the sums whose σ is below one of their cells'. One cell's exact coverage over ranges of the truth for five rules. With the public NX 11 + 12 map's cells of σ 0 before and after.

<a id="pilatus.gid-menu"></a>
### GID (the actions menu)
<!-- key: pilatus.gid-menu; controls: gidComboBox; also: 3 -->
*Main window › Pilatus tab, left of GID Patch*

More GID actions: GID Patch Relax, Export GID (text files), Form Factor, Save to workbook. [GID Patch](#pilatus.gid-patch) and the worksheet are the buttons beside it.

<a id="tools.gid-defaults-483"></a>
### GID defaults: response 'beam' and the calibrated distance, against a truth (#483)
<!-- key: tools.gid-defaults-483; controls: actionTool_gid_defaults_483 -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

Five patches side by side: the response 'fit' or 'beam', the S4-detector distance from the header or calibrated from single frames (as they are, or with the beam's light divided out: the reader now), on synthetic pinhole sets with a known truth (two Qz levels of 41 Poisson frames as NX 11 + 12, drawn at 271 mm with the header at 271, 266 or 276 mm, under uniform light or NX 11's beam profile): the distance used, the join against 1.25, where the rods sit and the 2θ profile against the truth binned as the reader bins it. And the public NX 11 + 12: the join, the distance and the patched peak against the single frames.

<a id="tools.gid-calibration-490"></a>
### GID distance calibration: is its error honest under a narrow beam? (#490)
<!-- key: tools.gid-calibration-490; controls: actionTool_gid_calibration_490 -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

The calibrated S4-detector distance on the #483 study's synthetic sets under NX 11's beam (the header at 271, 266 or 276 mm, 30 sets each), six ways: as the reader does it, with the light fitted at the header only, refitted to convergence, fitted at the true distance, the generator's own light, and that light with the peak window at the truth's rod: whether the stated error covers the scatter, and whether the light's noise, the single refit or the window is missing from it.

<a id="tools.gid-column-groups"></a>
### GID level join from groups of columns
<!-- key: tools.gid-column-groups; controls: actionTool_gid_column_groups -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

The pinhole patch of each Qz level made from groups of detector columns, and the level join's factor per group with the cells of the β overlap: why the factor depends on which columns are used.

<a id="tools.gid-shared-light-500"></a>
### GID light: each Qz level its own, or one for the set (#500)
<!-- key: tools.gid-shared-light-500; controls: actionTool_gid_shared_light_500 -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

The #483 study's synthetic sets drawn in NX 11 + 12's layout (scan 12 stopped after 4 frames) and in the full one, patched with each level's own light R(x) and with one light fitted on all levels at once (the default since #500): the join against the truth, the profiles' pull SD, the strong rod. On the public NX 11 + 12: the stretch of the beam axis a column accepts through S4 and what its blur does, and the join with each setting.

<a id="tools.gid-movie"></a>
### GID movie on one 2θ axis
<!-- key: tools.gid-movie; controls: actionTool_gid_movie -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

GID frames played on a common 2θ axis with the zoom and the colour scale fixed: a real Bragg peak stands still while the detector window and anything fixed on it slide (M7, F69).

<a id="pilatus.gid-patch"></a>
### GID Patch
<!-- key: pilatus.gid-patch; controls: gidPatchPushButton; also: 3 -->
*Main window › Pilatus tab, beside the GID menu*

Patch the GID levels of the selected scans into a map (pinhole geometry by default, D40), with the settings of the worksheet beside it. The map is shown here and saved automatically. Greyed out when the selected scans are not a GID series; its tooltip then says what the selection is.

<a id="tools.gid-patching-diagrams"></a>
### GID patching diagrams (manual)
<!-- key: tools.gid-patching-diagrams; controls: actionTool_gid_patching_diagrams -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

The manual's eight diagrams of GID patching: frame anatomy, columns to 2θ, frames covering 2θ, pixels to cells, levels and overlaps, the join factor, 2θ within a scan, the scan join.

<a id="tools.gid-centres-498"></a>
### GID rod centres: within 2 sigma of the truth, before and after #501 and #498
<!-- key: tools.gid-centres-498; controls: actionTool_gid_centres_498 -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

Both rods of the #483 study's synthetic sets (uniform light or NX 11's beam, the header at 271, 266 or 276 mm, 30 sets each), fitted at the calibrated and at the exact distance on the map before #501 (each cell's value at its pixels' mean 2theta) and after (on its bin's centre), with and without the distance's error in the centre's sigma: how often the true centre lies within 2 sigma. On the public NX 11 + 12: how far the cells sat off their centres and how far their values moved.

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

<a id="tools.pinhole-figures"></a>
### Pinhole GID geometry: fifteen figures
<!-- key: tools.pinhole-figures; controls: actionTool_pinhole_figures -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

The pinhole geometry drawn from the reader's own code: lab frame, direct beam, top view, β per column, the raised arm, the second module, footprint and usable columns, the S4 opening; the S4-detector distance and its calibration from single frames, the light on the footprint, and how a narrow beam biases the calibration (#483); the response "beam" from start to finish: where the light comes from, the model W × S(2θ) × R(x), the fit with one light per set (#500), and its checks.

<a id="tools.single-frame-truth"></a>
### Single frames as ground truth
<!-- key: tools.single-frame-truth; controls: actionTool_single_frame_truth -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

Each unpatched frame already puts the Bragg peak at its 2θ: frames must agree, and the patched map must give back their centre and width; the S4-detector distance that makes them agree.

<a id="tools.gid-stray-light"></a>
### Stray light in pinhole GID frames
<!-- key: tools.gid-stray-light; controls: actionTool_gid_stray_light -->
*Tools menu › GID and pinhole geometry (its page: docs/TOOLS.md)*

β profiles of column bands inside and outside the usable window, per Qz level: light that cannot have come from the footprint through the pinhole (P40).

<a id="tools.gid-method-survey-private"></a>
### GID defaults judged on many sets (private data)
<!-- key: tools.gid-method-survey-private; controls: actionTool_gid_method_survey_private -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Hand-off 06 on every private GID set (DATA_NEEDS row 12): the S4-detector distance calibration per beamtime, the column responses ranked by frames agree, the joins as collected and fitted, the split test and the single frames as ground truth. Made by tests/tools/gid_method_survey.py on the private sets and the non-cloud agent's private aggregation (sample_data/private/gid/); not regenerable here; the numbers are the CSVs beside them.

<a id="tools.gid-stray-light-private"></a>
### GID stray light over many sets (private data)
<!-- key: tools.gid-stray-light-private; controls: actionTool_gid_stray_light_private -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

P40 on every private GID set (DATA_NEEDS row 10): light past S5 and beyond the footprint at both arm heights, per beamtime, and the beam-path background from frames with the sample lowered. Made by the non-cloud agent's private generator (sample_data/private/gid/); not regenerable here; the numbers behind the figures are the CSVs beside them.

<a id="gid.absorber-label"></a>
### Absorber factor (GID worksheet)
<!-- key: gid.absorber-label; controls: gidAbsorberLabel; also: 3 -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the line under Normalise*

Whether the absorber factor A(n) is applied to the frames: with "per monitor" it is not (GID scans are usually at one absorber setting; joins absorb a difference between scans); with "absorbers out" or "per incident photon" it is. It follows [Normalise](#gid.normalise).

<a id="gid.apply-joins"></a>
### Apply join factors
<!-- key: gid.apply-joins; controls: gidApplyJoinsCheckBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

On: the scans of a level and the Qz levels are scaled by the factors fitted in their overlaps. Off: the factors are fitted and shown in the table (marked "not applied") but the data stay as collected, normalised as "Normalise" says only, so any disagreement stays visible. Pinhole geometry only.

<a id="gid.arm"></a>
### Arm correction
<!-- key: gid.arm; controls: gidArmCheckBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Vertical distance = sample-detector + g_l3 (1/cos beta0 - 1): the horizontal arm distance as a path when the arm is raised (IDL). Pinhole mode only.

<a id="gid.beam-centre"></a>
### centre mm (Beam, physical)
<!-- key: gid.beam-centre; controls: gidBeamCentreSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the Beam (physical) row*

Response "physical": where the beam's centre meets the surface, mm along the beam from the sample centre, positive downstream. A height offset dz moves it by dz / sin(alpha). Typed only when [fit](#gid.beam-centre-fit) is unticked.

<a id="gid.beam-centre-fit"></a>
### fit (Beam centre)
<!-- key: gid.beam-centre-fit; controls: gidBeamCentreFitCheckBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the Beam (physical) row, beside the centre*

Response "physical": fit the beam centre to the data of each Qz level (the sample height drifts, so it can differ between levels). Untick to type it in [centre mm](#gid.beam-centre).

<a id="gid.beam-hfwhm"></a>
### horizontal mm (Beam, physical)
<!-- key: gid.beam-hfwhm; controls: gidBeamHFwhmSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the Beam (physical) row*

Response "physical": the beam's horizontal FWHM, mm (about 1 mm: owner's estimate). A column's line of sight crosses the beam's width at 2theta, which spreads the part of the footprint it sees and makes the footprint's ends ramps.

<a id="gid.columns"></a>
### Columns per frame
<!-- key: gid.columns; controls: gidColumnsSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Pixels summed across each frame, centred on the direct-beam column; the sum is one profile placed at the frame's detector angle (the H slit field of the GID tab). More columns: more counts, coarser 2theta resolution (the pinhole correction, F45, is to lift that limit). At most the frames' columns (195 on the Pilatus 100K).

<a id="gid.distance-label"></a>
### Distance for angles
<!-- key: gid.distance-label; controls: gidDistanceLabel -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the Distance for angles row (it shows the sample-detector distance in use)*

Distance used to turn columns and rows into angles in the 3-column patch (pinhole off). With the pinhole on, every pixel gets its own 2theta and beta through S4 ([Pinhole: angle per column](#gid.pinhole)).

<a id="gid.distance-mode"></a>
### S4-detector distance when none is typed
<!-- key: gid.distance-mode; controls: gidDistanceComboBox, gidReduceDistanceComboBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the S4-detector row, left of the distance; also Experiment layout › GID › Reduce & fit › Map, Distance*

The S4-detector distance when none is typed (0 beside it). "Calibrated per set" (the default since 2026-12-06, the owner, #483): before each patch the distance is calibrated from single frames as "Fit" does (the beam's light divided out), on the first Qz level that calibrates reliably (enough frames hold the peak, they agree, no drift with Det_Th is left, the best distance is inside the range tried and known to 5 mm); where no level does, the header value. Before #483, with the frames as they are (no light divided out), the GID method survey found it reliable on 30 % of 286 private levels; there the patched peak's centre agreed with the single frames within 2 sigma in 91 % of sets, against 65 % at the header value (docs/studies/gid_method_survey, C60). The distance used and why are shown under Levels after the patch. It takes about 10 s for a new selection the first time (kept after). "The header value": the distance in the scan header, as before 2026-12-06. lss_core.gid.set_distance. See [Fit](#gid.fit-distance) and [S4-detector (mm)](#gid.pinhole-distance).

In the Experiment layout (GID › Reduce & fit › Map, Distance) it is the distance the map is made at, as the worksheet's Distance: "calibrate" from single frames (the default since #483, with its error, which the peak centres carry) or the "header" value.

<a id="gid.dth-decimals"></a>
### Angle rounding, decimals
<!-- key: gid.dth-decimals; controls: gidDthDecimalsSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

The detector angle (degrees) is rounded to this many decimals before frames are ordered and joined. Default 3.

<a id="gid.fit-distance"></a>
### Fit (S4-detector distance)
<!-- key: gid.fit-distance; controls: gidFitDistancePushButton -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the S4-detector row*

Calibrate the S4-detector distance from single frames (owner, 2026-11-21): the strongest peak of the first Qz level is fitted in every frame that holds it, without patching; a wrong distance makes it drift with the column that sees it, so the distance where the frames agree best is the calibrated one. The light each column received (response "beam" fitted on the level) is divided out of the frames first (#483): with a narrow beam the frames as they are calibrate a few mm short (3 mm on a synthetic NX-like beam, docs/studies/gid_defaults_483). Filled in above when reliable (enough frames, they agree, no drift left); otherwise only shown, with the reason. lss_core.gid.calibrate_level.

<a id="gid.footprint"></a>
### Footprint window
<!-- key: gid.footprint; controls: gidFootprintComboBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Which columns of each frame see the lit strip of sample (the footprint) through the S4 pinhole. "exact": traced ray by ray, only columns that see it through the whole S4 opening (partly lit columns at the edges change with Det_Th, which a column response cannot follow); "IDL": the window of the IDL code (PD_PIN_RANGE), the right width but centred on the direct-beam column, which drops a few lit columns at the high-2theta edge (P39). The S5 slits limit the columns too.

<a id="gid.hard-slit"></a>
### Hard slit (mm, beside Area correction)
<!-- key: gid.hard-slit; controls: gidHardSlitSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, right of Area correction*

mm by which the sample-detector distance is shortened in the area correction when hard slits are used. Default 32.

<a id="gid.live"></a>
### Update the map on every change
<!-- key: gid.live; controls: gidLiveCheckBox -->
*GID patching worksheet (Worksheet... beside GID Patch), the row under the join table*

On: every change of a setting above patches the selected frames again (after a short pause), so the effect of each method shows at once in the map and in the join table. Off: press Patch.

<a id="gid.normalise"></a>
### Normalise
<!-- key: gid.normalise; controls: gidNormaliseComboBox; also: 3 -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

How each frame is normalised before patching (owner, 2026-11-29). "per monitor" (the default): counts per Monc count, the absorber factor not applied, as GID Patch has always done: the map's shape is right when every frame shares one absorber setting, its scale is low by that setting's factor A(n), and frames at different settings are combined without it (a warning says so). "absorbers out": each frame times A(n), from the Absorber factor (the calibrated foils at 10 keV with "from E"). "per incident photon": photons out per photon onto the sample, A(n) times the monitor's counts-to-photons factor (flux route D, from the Monc gain and the energy; its +/-3.6 % uncertainty is a common scale). lss_core.gid.frame_scale. [Absorber factor](#gid.absorber-label) shows which of these applies.

<a id="gid.pinhole"></a>
### Pinhole: angle per column
<!-- key: gid.pinhole; controls: gidPinholeCheckBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Give every pixel its own 2theta and beta through the pinhole (S4), exactly as Mati Meron's IMG_COO_CONV (beta depends on the column: each column sees another part of the footprint), and use all columns the S5 slits and the footprint allow, binned in (2theta, beta) as counts over normalisation (F45; lss_core/pinhole.py). Off: the patch above, columns summed at the frame angle. The settings above that apply: rows, Qz grouping, area correction, polarisation.

<a id="gid.pinhole-distance"></a>
### S4-detector (mm)
<!-- key: gid.pinhole-distance; controls: gidPinholeDistSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the S4-detector row*

S4 (pinhole) to detector distance, mm. 0: as the [choice beside it](#gid.distance-mode) says (by default calibrated for the frames selected, else the header value: #B1 4th number, 271 on NX). A value typed here, or filled in by [Fit](#gid.fit-distance), is used for every frame instead.

<a id="gid.qz-auto"></a>
### From the mean frame
<!-- key: gid.qz-auto; controls: gidQzAutoCheckBox; also: 10 -->
*Main window › GID tab, the top row, right of the Qz band*

The band where the mean frame's signal is: the rows where the peak's row profile is above 10 % of its maximum, two rows added on each side (Q-BURN-6, the burn test's default). Untick, or set the band, to choose it yourself. See [Qz summed](#gid.qz-low).

<a id="gid.qz-decimals"></a>
### Qz grouping, decimals
<!-- key: gid.qz-decimals; controls: gidQzDecimalsSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Frames are grouped into Qz levels by their Qz rounded to this many decimals (at most three levels: low, middle, high; more go into high). Default 3.

<a id="gid.qz-high"></a>
### to (top of the Qz band)
<!-- key: gid.qz-high; controls: gidQzHighSpinBox; also: 10 -->
*Main window › GID tab, the top row, after Qz summed*

The top of the band of Qz summed into each frame's line cut (the burn test sums these detector rows). Type it, or drag the band on either frame; the fits are redone at once. "From the mean frame" goes back to the burn test's own choice. See [Qz summed](#gid.qz-low).

<a id="gid.qz-low"></a>
### Qz summed (bottom of the band)
<!-- key: gid.qz-low; controls: gidQzLowSpinBox; also: 10 -->
*Main window › GID tab, the top row*

The bottom of the band of Qz summed into each frame's line cut (the burn test sums these detector rows). Type it, or drag the band on either frame; the fits are redone at once. [From the mean frame](#gid.qz-auto) goes back to the burn test's own choice. The top is [to](#gid.qz-high).

<a id="gid.response"></a>
### Column response
<!-- key: gid.response; controls: gidResponseComboBox, gidReduceResponseComboBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings; also Experiment layout › GID › Reduce & fit › Map, Response*

Column response ("beam" is the default since 2026-12-06, the owner, #483; "fit" before: on 194 private sets "beam" was within 1.40 x the best frames-agree chi2/dof on 90 % of levels, worst 2.85 x, and "fit" worst 14 x, docs/studies/gid_method_survey, C59): "fit" estimates each column's relative sensitivity from the data (the same 2theta is seen by many columns in different frames); "beam" estimates one profile along the beam axis instead, shared by all frames: through S4 each column sees one point of the lit strip, and that point moves with Det_Th, so a narrow (Gaussian) beam lights a column differently from frame to frame, which one factor per column cannot follow; it also gives the beam's position and width on the sample; "physical" computes it from the geometry and the beam instead of fitting a factor per column: rays through each column's pixel and the S4 opening to the footprint, lit by a Gaussian beam (its centre and vertical FWHM fitted unless typed in the Beam (physical) row, e.g. from a half-cut), clipped by S1; it includes the area correction and keeps each level's absolute scale; "physical+fit" adds to it one factor per column (mean 1) for what physics misses, keeping the physical scale; "none" takes it as flat. Every kind fits each scan's scale with it, so a scale between scans is not absorbed (P42).

In the Experiment layout (GID › Reduce & fit › Map, Response) it is the column response the patch divides out, as the worksheet's Response: "beam" (the default since #483, one light for the set), "fit", "physical", "physical+fit" or "none"; every other worksheet setting stays at its default (GIDParams.for_detector).

<a id="gid.row-max"></a>
### Rows: last
<!-- key: gid.row-max; controls: gidRowMaxSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the Rows row (right box)*

Last detector row used (beta range), included. Default: the frames' last row (486 on the Pilatus 100K, rows 0-486), and it follows the frames until another row is typed.

<a id="gid.row-min"></a>
### Rows: first
<!-- key: gid.row-min; controls: gidRowMinSpinBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings, the Rows row (left box)*

First detector row used (beta range). Default 15.

<a id="gid.transverse"></a>
### 2theta range across levels
<!-- key: gid.transverse; controls: gidTransverseComboBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

2theta range of a map joined from several Qz levels: "common", the range every level covers (as IDL IMG_JOIN); "all", every level's range, empty where a level has no data. The join factor always uses the common range only.

<a id="gid.unmatched-levels"></a>
### Join levels without overlap (unscaled)
<!-- key: gid.unmatched-levels; controls: gidUnmatchedLevelsCheckBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Stopgap (off by default). A Qz level whose rows share no beta with the level below has no overlap to fit its join factor on, so the patch stops. On: such a level is added as collected, normalised as "Normalise" says only, with no factor and no check of its scale. Any offset between the levels (monitor, absorber, sample height, response) shows as a step at the seam, and the errors are counting only. The seam is marked in the table ("UNSCALED") and in the saved files. Pinhole geometry only.

<a id="gid.vjoin"></a>
### Vertical join
<!-- key: gid.vjoin; controls: gidVJoinKindComboBox -->
*GID patching worksheet (Worksheet... beside GID Patch), Settings*

Interpolation of the beta-integrated profiles when two Qz levels are joined. Default cubic. Horizontal joins use linear interpolation and average the two scans in the overlap.

<a id="errors.gid-example"></a>
### Example (Error contributions, GID)
<!-- key: errors.gid-example; controls: errGidExampleComboBox -->
*Error contributions window › GID tab, top row*

The public NX school GID scans 11 and 12: two Qz levels and one join, made with the default pinhole patch. Or the loaded file's GID map, rebuilt from its recipe. No private GID image is ever shown (owner).

<a id="errors.gid-integral"></a>
### The map integrated over β (Error contributions, GID)
<!-- key: errors.gid-integral -->
*Error contributions window › GID tab, the figure at the left (the plot has no name of its own)*

The map integrated over β at each 2θ (Qxy on the top axis). Top: the integral, with its error bar shaded. Middle: each part of the error as a % of the integral: counting (blue, solid), the Qz-level join factors added linearly as they should be (pink, dashed; common to a level), and the same added in quadrature (grey dotted, what the integral's σ held before #245). Bottom: each part's share of the integral's variance. The levels' overlap (in β) is outlined on the maps beside.

<a id="errors.gid-map"></a>
### The map's bins (Error contributions, GID)
<!-- key: errors.gid-map -->
*Error contributions window › GID tab, the figure at the right (the plot has no name of its own)*

Per bin of the (2θ, β) map: left, the counting error as a % of the bin's intensity (log colour); right, the Qz-level joins' share of the bin's variance. The dashed box is the levels' overlap in β, where the join factor was measured. Per bin the counting dominates; the join error matters once bins are summed, because it is common to a whole level.

<a id="errors.gid-table"></a>
### Contributions table (Error contributions, GID)
<!-- key: errors.gid-table; controls: errGidContributionsTable -->
*Error contributions window › GID tab, the table under the figures*

Every contribution to a GID map bin's uncertainty, those not in its σ too (Reflection guy, docs/notes/2026-11-29-error-contributions-gid-tab.md). The legacy patch (pinhole off) has its own: counting N/M², the monitor, the h/v join factors. Double-click a study to open it.

<a id="exp.gid.drag"></a>
### Drag sets (GID map)
<!-- key: exp.gid.drag; controls: gidReduceDragComboBox -->
*Experiment layout › GID › Reduce & fit, under the map*

What a drag on the map sets: the Qz band summed into the Qxy cut (drag up or down) or the Qxy band summed into the rod (drag left or right). A drag anywhere, inside the band too, makes a new band; drag a shown band's edge to resize it. A drag narrower than one row of the map is a click and changes nothing; a double-click on the map clears the band (its default again). With the toolbar's zoom or pan on, a drag zooms or pans instead.

<a id="exp.gid.peak-table"></a>
### Each fitted peak (GID peak table)
<!-- key: exp.gid.peak-table; controls: gidReducePeakTable -->
*Experiment layout › GID › Reduce & fit, the table under the figures*

Each fitted peak (lss_core.gidpeaks): its centre ± the fit's and the S4–detector distance's σ in quadrature, FWHM, area, d = 2π / centre (its σ from the centre's), and the coherence length L = 0.9 × 2π / FWHM (apparent: the resolution is not taken out).

<a id="exp.gid.map"></a>
### Map (GID Reduce & fit)
<!-- key: exp.gid.map; controls: -->
*Experiment layout › GID › Reduce & fit, the Map box (its group title)*

The map is made by Experiment.gid with these settings and every other GID worksheet setting at its default (GIDParams.for_detector). Background frames, a typed direct beam, bad pixels and a subset of frames stay in the main window's GID tab. The box holds [Response](#gid.response) and [Distance](#gid.distance-mode).

<a id="exp.gid.distance-options"></a>
### Peak per monitor alone, Calibrate per Monc (GID Reduce & fit)
<!-- key: exp.gid.distance-options; controls: gidReducePeakPerMonitorCheckBox, gidReduceCalibratePerMoncCheckBox -->
*Experiment layout › GID › Reduce & fit, the Map box, under Distance (live with Distance calibrate)*

Two options of the S4–detector distance's calibration (#937, stage 5 of the pre-reduction refactor), both on by default (the owner, 2026-12-31: "turn on by default"); unticked, each is the calibration as it was. The calibration is most of what a change of the norm badge or the absorbers badge costs on a GID map: about 15 of 17 s on NX 11, since it is made again for each setting it has not seen (measured, `docs/notes/2026-12-31-prereduce-stage-5-design.md`). Each option takes a setting out of what the calibration depends on, so a change of that setting reuses the distance and the map is made again in about 2 s.

**Peak per monitor alone** finds the calibration's strongest peak (`pinhole.strongest_peak`) on the frames per monitor alone, leaving out their scale: the absorbers' factor, the gain and per photon. The light each column received (`level_light`) and the single frames' peak fits already leave the scale out. A change of the absorbers badge, the gain or per photon then reuses the distance. The distance moves only where a level mixes absorber settings or gains: on NX 11 it is the same to the bit.

**Calibrate per Monc** calibrates the distance on each frame's Monc count whatever the map divides by (the distance is geometry); the map itself still divides by what the norm badge says. A change of divisor then reuses the distance. With Monp or the counting time chosen, the distance is Monc's: on NX 11 it moves by 3.4e-4 mm for Monp and 6.0e-4 mm for the counting time (2e-6 of it, 5e-4 of its error), and the map's bins move with it, none by 1σ (the largest by 0.89σ, 99 % of them by under 0.002σ). With Monc chosen, the default, the distance and the map are the same to the bit.

They became options at the owner's word (2026-12-31: "When you come upon some decisions ... make them options that can be toggled on and off") and were turned on the same day ("turn on by default"). A recipe names an option when it is on (`GIDParams(distance_peak_per_monitor=True)`, `distance_per_monc=True`); `GIDParams` leaves both off, so a script, or a recipe saved before, calibrates as it did.

<a id="exp.gid.qxy-band"></a>
### Qxy band
<!-- key: exp.gid.qxy-band; controls: gidReduceQxyLineEdit -->
*Experiment layout › GID › Reduce & fit › Cuts*

The Qxy band (lo:hi, 1/Å) summed into the Qz rod. Empty: the strongest fitted peak's centre ± FWHM/2 (the owner's choice, 2026-12-12), kept inside the map; the whole map when no peak was fitted, or when that band lies wholly off the map (said in the notes). The rod is drawn, not fitted.

<a id="exp.gid.qz-band"></a>
### Qz band
<!-- key: exp.gid.qz-band; controls: gidReduceQzLineEdit -->
*Experiment layout › GID › Reduce & fit › Cuts*

The Qz band (lo:hi, 1/Å) summed into the Qxy cut. Empty: the whole map (the layout's own reduction; the window's cut takes 0:1). As the window's cut, the last row inside the band is not summed.

<a id="exp.gid.save"></a>
### Save (GID Reduce & fit)
<!-- key: exp.gid.save; controls: gidReduceSavePushButton -->
*Experiment layout › GID › Reduce & fit › Save*

Save the map, the Qxy cut with its fits and the rod into the workbook in the output folder again, as your own copy (each result is saved by itself once per series and settings already), each with its recipe.

<a id="exp.gid.classic-line-cut"></a>
### Line cut (GID Map & cuts (classic))
<!-- key: exp.gid.classic-line-cut; controls: gidClassicLineCutBox -->
*Experiment layout › GID › Map & cuts (classic) › Map*

The shared line-cut band on the old GUI's GID map (#679, the owner, 2026-12-23: every 2-D image has a band dragged on it and its range typed beside it, kept in step): drag it on the map or type its range, and the old range box beside Line/Area Cuts follows, "lo:hi" as it writes it; type in the old box, or choose a cut direction, and the band follows. It runs along the old cut direction: Q H Cut a band in Qz, Q V Cut a band in Qxy, with the map in Q axes; the pixel cuts have none. Line/Area Cuts makes the cut, as in the old GUI. Given back to the old GUI, the band leaves the map (the old GUI gets fixes only).

<a id="exp.gid.classic-save"></a>
### Save result (GID Map & cuts (classic))
<!-- key: exp.gid.classic-save; controls: gidClassicSaveMapPushButton -->
*Experiment layout › GID › Map & cuts (classic) › Map › Result*

The old GUI's own Save to workbook of the GID map (its GID menu): the map with its settings and recipe, saved into the old GUI's workbook beside the SPEC file (`<SPEC file>_reader.xlsx`) as a new version, as the old GUI does; GID › Compare does not list these saves. It is on while the map is of the series selected in the old GUI (a series change keeps the other series' map). On Cuts, Save result is the old cuts page's own Save, into the same workbook. Write-outs to files go through File › Export…, which lists the classic map's files, the map as an image and the cuts once this tab has shown the old pages, and only while they are of the series selected: ticked when you open it on this tab, unticked from any other.

<a id="exp.gid.raw-frame"></a>
### The frame, fixed in 2θ
<!-- key: exp.gid.raw-frame; controls: gidRawFrameCard -->
*Experiment layout › GID › Raw data, the upper figure*

The frame's counts as the norm and absorbers badges divide them (its title and tooltip say how: divided by the divisor, times that divisor's gain or per incident photon, the absorbers out or in, as every Pilatus view and reduction takes them; until #961 the gain and per photon never reached it, and its labels said counts per Monc whatever was divided by) on its pixels' exact 2θ and β (lss_core.pinhole.pixel_angles: the pinhole geometry, not a grid), every frame on the same limits; dotted, the edges of the usable columns.

<a id="exp.gid.raw-geometry"></a>
### The frame on show (GID Raw data)
<!-- key: exp.gid.raw-geometry; controls: gidRawGeometryLabel -->
*Experiment layout › GID › Raw data, under the frame's controls*

The frame on show: its scan and point, Det_Th, Qz, the S4–detector distance its angles are drawn at (the header's: the calibrated one is a product of the map, on Reduce & fit) and its usable columns with their 2θ (lss_core.pinhole.frame_columns).

<a id="exp.gid.map-card"></a>
### The map in Qxy × Qz
<!-- key: exp.gid.map-card; controls: gidReduceMapCard -->
*Experiment layout › GID › Reduce & fit, the upper figure*

Experiment.gid's map on its Q grid (GIDResult.products), the Qz band of the cut and the Qxy band of the rod marked; a drag on it sets the band that [Drag sets](#exp.gid.drag) names.

<a id="exp.gid.raw-pinhole"></a>
### The pinhole's usable columns, frame by frame
<!-- key: exp.gid.raw-pinhole; controls: gidRawPinholeCard -->
*Experiment layout › GID › Raw data, the middle figure*

Each frame's usable columns, lowest to highest (lss_core.pinhole.frame_columns: inside the S5 window and the footprint seen through S4), and the direct beam's column; the frame on show marked.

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

<a id="pilatus.cut-axis-beta-alpha"></a>
### x: β − α (the cut's x axis)
<!-- key: pilatus.cut-axis-beta-alpha; controls: -->
*Main window › Pilatus tab, Line/Area Cuts, right of the cut direction, the β − α item (its tooltip)*

β − α, with α from the frame's Qz (α = arcsin(Qz λ / 4π)): the specular row is at 0 even on a tilted sample (the owner's choice). Vertical cuts (Q V, Pix V)

<a id="cuts.fit"></a>
### Fit peaks
<!-- key: cuts.fit; controls: cutFitPushButton -->
*Main window › Pilatus tab, Line/Area Cuts, beside Fit options...*

Find and fit the peaks of every plotted cut at once (lss_core.fitcore.peaks): peaks standing out of a running-median background by the chosen number of sigma, each fitted with its neighbours and a polynomial background, weighted by the error bars. The fits are drawn dashed over the cuts and listed in the Messages pane (centre, FWHM, area with errors, chi2/dof). [Fit options...](#cuts.fit-options) sets the shape, background, number of peaks, range and sensitivity.

<a id="cuts.fit-background"></a>
### Background (Peak fit options)
<!-- key: cuts.fit-background; controls: cutFitBackgroundComboBox; also: 9 -->
*Peak fit options dialog (Fit options... in Line/Area Cuts), the form*

Background under the peaks, a polynomial over each fit window: linear for most cuts; quadratic or cubic where a slope bends (e.g. the Rayleigh spillover under a fluorescence line). The MCA tab's Fit setup has the same choice.

<a id="cuts.fit-export"></a>
### Export results... (Peak fit options)
<!-- key: cuts.fit-export; controls: cutFitSavePushButton -->
*Peak fit options dialog (Fit options... in Line/Area Cuts), the buttons at the bottom*

Write the last fits as a tab-separated table (cut, peak, centre, FWHM, height, area with errors, chi2/dof); then the S4-detector distance's part of the centre's error and the total (#498; centre_err is the fit's, the total the two in quadrature; empty and the fit's where the distance's error is not known).

<a id="cuts.fit-options"></a>
### Fit options...
<!-- key: cuts.fit-options; controls: cutFitOptionsPushButton -->
*Main window › Pilatus tab, Line/Area Cuts, right of Fit peaks*

Opens the dialog of the options of [Fit peaks](#cuts.fit): the shape (Gaussian, Lorentzian, pseudo-Voigt), the background (none to cubic), the number of peaks (0: automatic), the range, given centres and the sensitivity; its Export results... button saves the results as a table.

<a id="cuts.fit-prominence"></a>
### Sensitivity (sigma) (Peak fit options)
<!-- key: cuts.fit-prominence; controls: cutFitProminenceSpinBox; also: 9 -->
*Peak fit options dialog (Fit options... in Line/Area Cuts), the form*

Sensitivity: a peak must stand this many sigma above the running-median background (its three central points together) to be found. Lower finds weaker peaks and more noise. The MCA tab's Fit setup has the same choice.

<a id="cuts.fit-result"></a>
### Result line (Peak fit options)
<!-- key: cuts.fit-result; controls: cutFitResultLabel -->
*Peak fit options dialog (Fit options... in Line/Area Cuts), under the form*

The last fit of every cut; also in the Messages pane. A GID cut along Qxy of a pinhole map made at a calibrated S4-detector distance: the centre's +/- adds, in quadrature, how far the distance's own error moves it (|d2theta/dD| x the distance's sigma, #498); "fit" and "S4 distance" are the two parts. The map's cells leave it out: it moves every feature together. Not added for a typed or the header's distance (their error is not known), nor along Qz (the distance moves beta by under 0.005 deg per mm).

<a id="cuts.fit-shape"></a>
### Shape (Peak fit options)
<!-- key: cuts.fit-shape; controls: cutFitShapeComboBox; also: 9 -->
*Peak fit options dialog (Fit options... in Line/Area Cuts), the form*

Peak shape: Gaussian (instrument-limited peaks, most GID and fluorescence lines), Lorentzian (lifetime or domain-size broadening), pseudo-Voigt (a fitted mix of the two, eta 0 = Gaussian). The MCA tab's Fit setup has the same choice.

<a id="cuts.fit-window"></a>
### Window half width (0 = automatic) (Peak fit options)
<!-- key: cuts.fit-window; controls: cutFitWindowSpinBox; also: 9 -->
*Peak fit options dialog (Fit options... in Line/Area Cuts), the form*

Half width of each peak's fit window, in the cut's x units; 0: three times the peak's estimated FWHM (at least 6 points). Peaks whose windows overlap are fitted together. The MCA tab's Fit setup has its own (Window, Half-width, in keV).

<a id="cuts.save"></a>
### Save (Line/Area Cuts)
<!-- key: cuts.save; controls: cutSaveWorkbookPushButton -->
*Main window › Pilatus tab, Line/Area Cuts, beside Export*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files.

## 7. GISAXS, GIXOS and diffuse scattering
<!-- section: 7; manual: 07_cuts.md, 04_frames.md -->

<a id="prefs.gisaxs-raw"></a>
### GISAXS: raw counts (legacy)
<!-- key: prefs.gisaxs-raw; controls: prefGisaxsRawCheckBox -->
*Preferences › Reduction options*

Off (default): GISAXS sums frames per Monc (Sigma N / Sigma M, F91). On: the raw counts, as before. The old GUI's alone since 2027-01-01: in the Experiment layout GISAXS follows the norm badge and the absorbers badge, as every page does, and the norm badge's counts with the absorbers badge off give the same raw counts, bit for bit (the owner: "'neither badge affects them' sounds like something that needs to be fixed").

<a id="exp.gisaxs.counts"></a>
### What the frame is in (GISAXS Raw data)
<!-- key: exp.gisaxs.counts; controls: gisaxsRawCountsLabel -->
*Experiment layout › GISAXS › Raw data, Frame, the line under Log scale*

What the norm badge and the absorbers badge divide the frames by, in their words: "counts / Monc / gain, absorbers out" at the defaults, and the Pilatus tab's settings away from its defaults after them, as on the badge. The detector's counts as it recorded them, once GISAXS's raw-counts mode, are the norm badge's counts with the absorbers badge off ("counts, absorbers in"); they are read with the [Pilatus tab](#exp.norm.pilatus)'s flat field and bad-pixel pass, as every Pilatus view is. Since 2027-01-01 the old GUI's preference [GISAXS: raw counts](#prefs.gisaxs-raw) no longer reaches the layout: with it, GISAXS ignored both badges (the owner: "'neither badge affects them' sounds like something that needs to be fixed").

<a id="exp.gisaxs.dbpos"></a>
### Direct beam (GISAXS)
<!-- key: exp.gisaxs.dbpos; controls: gisaxsRawDBPosLineEdit, gisaxsReduceDBPosLineEdit -->
*Experiment layout › GISAXS › Raw data (Direct beam) and Reduce & fit (DBPos), Geometry*

The direct beam's column and row in pixels, typed as "column, row" (Return). Empty: the SPEC header's DBPos (shown in grey). The page does not judge which is right. On Reduce & fit the field is offered when [Use SPEC values](#exp.gisaxs.use-spec) is unticked.

<a id="exp.gisaxs.distance"></a>
### Distance (mm) (GISAXS)
<!-- key: exp.gisaxs.distance; controls: gisaxsRawDistanceLineEdit, gisaxsReduceDistanceLineEdit -->
*Experiment layout › GISAXS › Raw data and Reduce & fit, Geometry*

The sample-detector distance in mm, typed (Return). Empty: the SPEC header's S2D_Dist (shown in grey). No default is given here: which distance is right is for the experiment to say. On Reduce & fit the field is offered when [Use SPEC values](#exp.gisaxs.use-spec) is unticked.

<a id="exp.gisaxs.frame"></a>
### Frame (GISAXS Raw data)
<!-- key: exp.gisaxs.frame; controls: gisaxsRawFrameComboBox -->
*Experiment layout › GISAXS › Raw data, Frame*

The frame shown: one frame of the series on show, or the sum of them all, as Experiment.gisaxs takes them (several frames: the counts and monitors summed and normalised once, ΣN/ΣM; with raw counts, their mean).

<a id="exp.gisaxs.geometry"></a>
### Geometry (GISAXS)
<!-- key: exp.gisaxs.geometry; controls: -->
*Experiment layout › GISAXS › Raw data and Reduce & fit, the Geometry box (its group title)*

What the q map is made from (Experiment.gisaxs): the SPEC header's sample-detector distance and direct beam (DBPos), unless typed here, as the main window's GISAXS controls. The box holds [Distance](#exp.gisaxs.distance), [Direct beam](#exp.gisaxs.dbpos) and [Pinhole distance](#pilatus.pinhole); on Reduce & fit also [Use SPEC values](#exp.gisaxs.use-spec).

<a id="exp.gisaxs.drag"></a>
### Drag sets (GISAXS q map)
<!-- key: exp.gisaxs.drag; controls: gisaxsReduceDragComboBox -->
*Experiment layout › GISAXS › Reduce & fit, Map*

Which band a drag on the map sets: the qy cut's Qz band (dragged vertically) or the qz cut's Qxy band (dragged horizontally). The other band stays drawn, dashed. The two cannot be dragged at once: one drag, one band. A dragged edge is rounded to 4 decimals (1/Å); a drag narrower than 1e-4 1/Å counts as a click and changes nothing, so a band that narrow is typed.

<a id="exp.gisaxs.map-card"></a>
### The q map (GISAXS)
<!-- key: exp.gisaxs.map-card; controls: gisaxsReduceMapCard -->
*Experiment layout › GISAXS › Reduce & fit, the upper figure*

The GISAXS q map (Experiment.gisaxs: the frame regridded onto Qxy and Qz in 1/Å) on a log colour scale; bins outside the data are not drawn. The qy cut's Qz band (white) and the qz cut's Qxy band (orange) are drawn: drag on the map to set the band chosen under [Drag sets](#exp.gisaxs.drag) (drag an edge to resize it, a drag inside the band makes a new band), double-click to clear it. A drag narrower than 1e-4 1/Å counts as a click (type such a band). With the toolbar's zoom or pan on, a drag zooms or pans instead.

<a id="exp.gisaxs.provenance"></a>
### Provenance line (GISAXS)
<!-- key: exp.gisaxs.provenance; controls: gisaxsRawProvenanceLabel, gisaxsReduceProvenanceLabel -->
*Experiment layout › GISAXS › Raw data and Reduce & fit, the line under the controls*

The series, the call and settings the result on show was made with (raw counts or per Monc, the geometry, the background, or none: nothing subtracted, and the bands of its cuts, Qz or Qxy in 1/Å). On Reduce & fit it also gives its workbook id once saved.

<a id="exp.gisaxs.qy-band"></a>
### qy cut (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.qy-band; controls: gisaxsReduceQyBandLineEdit -->
*Experiment layout › GISAXS › Reduce & fit, the qy cut box (its group title and the Qz band field)*

The qy cut's band: a range of Qz in 1/Å, typed as "low, high" (Return). The cut along Qxy sums the map's bins between the two Qz values. Empty: no qy cut. Dragging vertically on the map sets the same band (to 4 decimals), and a double-click on the map clears it. No default is given: which band to cut is for you to say. A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut.

<a id="exp.gisaxs.qy-cut-card"></a>
### The qy cut (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.qy-cut-card; controls: gisaxsReduceQyCutCard -->
*Experiment layout › GISAXS › Reduce & fit, the lower left figure*

The qy cut ± its exact error (Experiment.gisaxs_cut of the map above): the map's bins in the Qz band summed, along Qxy. A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut. See [qy cut](#exp.gisaxs.qy-band).

<a id="exp.gisaxs.qz-band"></a>
### qz cut (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.qz-band; controls: gisaxsReduceQzBandLineEdit -->
*Experiment layout › GISAXS › Reduce & fit, the qz cut box (its group title and the Qxy band field)*

The qz cut's band: a range of Qxy in 1/Å, typed as "low, high" (Return). The cut along Qz sums the map's bins between the two Qxy values. Empty: no qz cut. Dragging horizontally on the map sets the same band (to 4 decimals), and a double-click on the map clears it. No default is given: which band to cut is for you to say. A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut.

<a id="exp.gisaxs.qz-cut-card"></a>
### The qz cut (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.qz-cut-card; controls: gisaxsReduceQzCutCard -->
*Experiment layout › GISAXS › Reduce & fit, the lower right figure*

The qz cut ± its exact error (Experiment.gisaxs_cut of the map above): the map's bins in the Qxy band summed, along Qz. A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut. See [qz cut](#exp.gisaxs.qz-band).

<a id="exp.gisaxs.raw-frame"></a>
### The frame (GISAXS Raw data)
<!-- key: exp.gisaxs.raw-frame; controls: gisaxsRawFrameCard -->
*Experiment layout › GISAXS › Raw data, the upper figure*

The frame as Experiment.gisaxs reads it before it is regridded (Experiment.gisaxs_frame), in pixels; dashed, the direct beam's column and row (the geometry on the left). One frame or the sum of the series, as chosen.

<a id="exp.gisaxs.save"></a>
### Save (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.save; controls: gisaxsReduceSavePushButton -->
*Experiment layout › GISAXS › Reduce & fit › Save*

Save the map (kind gisaxs map) and each cut that was made (kind gisaxs cut) into the workbook in the output folder again, as your own copy (each result is saved by itself once per series, settings and file already), each with its recipe. The map is saved as its recipe and a summary (its shape, Q ranges, total, geometry), not cell by cell: Export writes its cells, and the recipe remakes them.

<a id="exp.gisaxs.use-spec"></a>
### Use SPEC values (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.use-spec; controls: gisaxsReduceUseSpecCheckBox -->
*Experiment layout › GISAXS › Reduce & fit, Geometry*

Ticked (the default): the distance and the direct beam come from the SPEC header. Unticked: type them below (Return); an empty field keeps the header's value. The page does not judge which is right.

<a id="exp.gisaxs.waiting"></a>
### Waiting for a method (GISAXS Reduce & fit)
<!-- key: exp.gisaxs.waiting; controls: gisaxsReduceWaitingCard, gisaxsReduceWaitingLabel -->
*Experiment layout › GISAXS › Reduce & fit, the box under the cuts (F104, #279), and its list*

The owner's GISAXS feature request (F104, issue #279) asks for these, and no method has been chosen for them yet, so the page draws nothing for them rather than a guess. The Yoneda-band finder: how the band is found and how wide it is are not given, so a band is typed or dragged by hand. The DWBA refraction correction: the map's Qz is the geometric one, with no refraction at the surface; which model and which refractive index to correct with are not given. The beam-stop mask: which pixels a beam stop hides is not recorded in the SPEC file, and no mask has been given.

<a id="exp.gixos.ave-frames"></a>
### Average frames (GIXOS Reduce & fit)
<!-- key: exp.gixos.ave-frames; controls: gixosReduceAveFrameLineEdit -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the GIOXS box*

Frames averaged into each profile, in order (the dialog's Average frames); the last group takes what is left. Empty: all the frames in one group, the dialog's default.

<a id="exp.gixos.ave-points"></a>
### Average points (GIXOS Reduce & fit)
<!-- key: exp.gixos.ave-points; controls: gixosReduceAvePointSpinBox -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the GIOXS box*

Neighbouring points averaged along Qz (the dialog's Average points). Their errors are carried exactly, the background's part included, as the window carries them since #448 (the fix that made the average's error exact). 1, the default: none averaged.

<a id="exp.gixos.axis"></a>
### Axis (GIXOS Reduce & fit)
<!-- key: exp.gixos.axis; controls: gixosReduceAxisComboBox -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the Cut box*

The cut's x axis, one of Experiment.cut's diffuse-scattering axes: β (the exit angle), β − α (α from Qz, so the specular row is at 0; the default, as the layout's "I against β − α") or Qz for a vertical cut, Qxy for a horizontal one. The axis changes x only, not the intensities.

<a id="exp.gixos.cut"></a>
### Cut (GIXOS Reduce & fit)
<!-- key: exp.gixos.cut; controls: -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the Cut box (its group title)*

Experiment.cut of the scans on show, the frames summed (the window's Sum), with the same background subtracted from each frame first. A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts). The box holds Direction, [Axis](#exp.gixos.axis), [Range](#exp.gixos.range), Reduce and [Stop](#exp.gixos.stop).

<a id="exp.gixos.cut-card"></a>
### The diffuse cut (GIXOS Reduce & fit)
<!-- key: exp.gixos.cut-card; controls: gixosReduceCutCard -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the lower figure*

The cut ± its error (Experiment.cut, the frames summed, the background subtracted from each frame first): vertical in the column band, or horizontal in the rows typed, against the axis chosen. A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts).

<a id="exp.gixos.gioxs"></a>
### GIOXS (GIXOS Reduce & fit)
<!-- key: exp.gixos.gioxs; controls: -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the GIOXS box (its group title)*

Experiment.gioxs, as the main window's GIOXS dialog, with these settings; the column band is dragged on Raw data (the default: the direct beam's column ± 4). The box holds [Average frames](#exp.gixos.ave-frames) and [Average points](#exp.gixos.ave-points).

<a id="exp.gixos.gioxs-card"></a>
### The GIOXS profiles against Qz (GIXOS Reduce & fit)
<!-- key: exp.gixos.gioxs-card; controls: gixosReduceGioxsCard -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the upper figure*

Each group's profile ± its error (Experiment.gioxs: the mean frame of the group summed over the column band, minus the background's profile), labelled as the window's legend (F #first-last frame); the background's own profile when one is subtracted, summed on the same rows and drawn on the same Qz (the sample frames' geometry, whatever incidence the background records). Qz from the header distance, as the window. Log y: points at or below zero are not drawn.

<a id="exp.gixos.provenance"></a>
### Provenance line (GIXOS Reduce & fit)
<!-- key: exp.gixos.provenance; controls: gixosReduceProvenanceLabel -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the line under the controls*

The series, the call and settings the result on show was made with (its background, or none: nothing subtracted), the cut's band and x axis, and its workbook id once saved. A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts).

<a id="exp.gixos.range"></a>
### Range (GIXOS Reduce & fit)
<!-- key: exp.gixos.range; controls: gixosReduceRangeLineEdit -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the Cut box*

The pixel rows (lo:hi) a horizontal cut sums. A vertical cut sums the column band of the profiles (dragged on Raw data), so this is off for it. No default: type the rows. A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts).

<a id="exp.gixos.raw-frame"></a>
### The mean frame and the column band (GIXOS Raw data)
<!-- key: exp.gixos.raw-frame; controls: gixosRawFrameCard -->
*Experiment layout › GIXOS & diffuse › Raw data, the upper figure*

The mean of the frames of the scans on show, each per Monc times its absorber factor and Monc gain (Experiment.gioxs_frame, as Experiment.gioxs reads them), in pixels; dashed, the direct beam's column (DBPos). The column band the profiles and the vertical cut sum: drag across the frame to set it (a drag inside the band makes a new band; drag an edge to resize it), double-click to put the default back (the direct beam ± 4 columns, dotted). A drag narrower than one column is a click and changes nothing. With the toolbar's zoom or pan on, a drag zooms or pans instead.

<a id="exp.gixos.raw-provenance"></a>
### Provenance line (GIXOS Raw data)
<!-- key: exp.gixos.raw-provenance; controls: gixosRawProvenanceLabel -->
*Experiment layout › GIXOS & diffuse › Raw data, the line under the controls*

The series, the call and settings the result on show was made with (its background, or none: nothing subtracted), and the diffuse cut's band and x axis (Experiment.cut; β − α by default, as the layout's "I against β − α at each Qz"). A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts).

<a id="exp.gixos.save"></a>
### Save (GIXOS Reduce & fit)
<!-- key: exp.gixos.save; controls: gixosReduceSavePushButton -->
*Experiment layout › GIXOS & diffuse › Reduce & fit › Save*

Save the profiles (kind gioxs, one per group) and the cut (the window's cut item) into the workbook in the output folder again, as your own copy (each result is saved by itself once per series, settings and file already), each with its recipe. The cut's saved label names its band as typed. A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts).

<a id="exp.gixos.stop"></a>
### Stop (GIXOS Reduce & fit)
<!-- key: exp.gixos.stop; controls: gixosReduceStopPushButton -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the Cut box, beside Reduce*

End the profiles and the cut being made: they stop before the next frame is read (a sample frame, a background frame or a frame of the cut); the profiles and plots on show stay.

<a id="exp.gixos.waiting"></a>
### Waiting for a method (GIXOS Reduce & fit)
<!-- key: exp.gixos.waiting; controls: gixosReduceWaitingCard, gixosReduceWaitingLabel -->
*Experiment layout › GIXOS & diffuse › Reduce & fit, the box under the figures (F104), and its list*

The owner's feature request F104 (2026-11-23) asks for these, and no method has been chosen for them yet, so the page draws nothing for them rather than a guess. Diffuse against Qz at a fixed offset: which offset from the specular rod and which band are not given (the layout's second figure). The Yoneda wings: how they are found and cut is not given. The beam-stop mask: which pixels a beam stop hides is not recorded in the SPEC file, and no mask has been given. What GIOXS exports for XModFit is still to be settled (F104).

## 8. MCA spectra viewing
<!-- section: 8; manual: 08_fluorescence.md -->

<a id="prefs.fluorescence-detector"></a>
### Fluorescence detector (the global elements)
<!-- key: prefs.fluorescence-detector; controls: -->
*Main window › MCA tab, the Data strip's Elements while per-element fits are off, and Fit setup › Checks and output, Default for new files, always (in Preferences › Fluorescence detector until #738 Task 5b)*

Multi-element detector (7-element Xspress3): the elements summed into one spectrum per point, for plotting and reduction. EXAFS sums all seven; XFNTR uses the central one. Single-element files are not affected. The 7-element detector corrects its own dead time; the 1-element one is corrected here by real/live time (#@CTIME). The "All" button sums all elements (EXAFS); "Centre" takes the central element only, element 1 (XFNTR; owner, 2026-11-19). The element boxes are the elements of the file (#@CHANNEL 1 to 7 in the MCA file). See also [Per-element fits](#prefs.per-element-fits).

<a id="mca.data-strip"></a>
### Data strip (MCA)
<!-- key: mca.data-strip; controls: mcaDataStrip, mcaElementsModeComboBox, mcaElementsAllPushButton, mcaElementsCentrePushButton, mcaCalibCheckBox, mcaMonitorRuleComboBox, mcaAbsorbersLabel, mcaDataStripLockLabel -->
*Main window › MCA tab, the strip above the sub-tabs (#738; the owner's spec of 2026-12-17)*

The data choices, in view on every MCA sub-tab: the detector elements summed, the monitor the spectra are divided by, the energy calibration, the MCA's own monitor rule, and the absorber model. A fit preset (Fit setup) may hold the first four; none of them changes how a spectrum is fitted, only which spectrum.

- **Elements**: the seven ticks, All (every element the file has, EXAFS) and Centre (element 1, XFNTR), shown for a file of several elements. "from file" sums every element the file has; "pinned" the ticked ones. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own; off, the ticks set the global elements ([Fluorescence detector](#prefs.fluorescence-detector)).
- **Normalise**: as [Normalized by](#mca.normalize).
- **Calibration**: "from file" (ticked) takes each spectrum's own calibration from its MCA file (#@CALIB); unticked, the three numbers typed, constant + linear·x + quadratic·x², x the channel. A calibration pinned in a preset keeps the detector it was pinned on.
- **Monitor rule (MCA)**: the level of the monitor rule (0 none, 1 steps, 2 drifts, 3 strict: [Level](#prefs.monitor-doubt-level)) for the MCA tab's Sum All and Fit lines, kept as the preference monitor_doubt_mca. Until it is changed here it follows the window's level (File › Preferences › Monitor doubt); its tests and thresholds are always the window's. The Experiment layout's Fluorescence page keeps its own level box.
- **Absorbers**: the absorber model in use, shown only; it is set in Preferences (the link) or by the Absorber factor field, for every tab, and a preset does not set it.

A pinned value that does not fit the file in hand (an element the detector lacks, a calibration pinned on another detector) is said in orange under the strip; the sums and fits go on with it. While Fit lines runs, the strip is greyed with the [Fit setup](#mca.fit-setup) sub-tab and says "fitting… (Stop to change)", until the run ends or is stopped.

<a id="mca.fit-setup"></a>
### Fit setup (MCA)
<!-- key: mca.fit-setup; controls: mcaFitSetup, fitSetupModelLabel, fitSetupShowAllAdvancedCheckBox, fitSetupFitLinesPushButton, fitSetupLockLabel, fitSetupFallbackLabel, fitSetupResultLabel, fitSetupSaveWorkbookPushButton, mcaFitOptionsPushButton -->
*Main window › MCA tab › Fit setup (#738; the owner's spec of 2026-12-17); also the MCA tab's "Fit options…" button, which shows this sub-tab*

Every choice of the MCA fit in one sub-tab, built from the fit presets' table: the preset bar at the top, then one folding part per topic (Preset, Target, Family lines, Window, Inputs, Peaks and centres, Line, Width, Escape, Scatter, Background, Corrections, Statistics, Checks and output), each with its main controls and an Advanced fold for the rest. "show all Advanced" opens every fold. The data choices (elements, normalisation, calibration, the MCA monitor rule) are in the [Data strip](#mca.data-strip) above the sub-tabs; a preset sets them too.

- **The model line** says what the last Fit lines run used (the plan's resolved options, mcapresets.model_line), never the controls: the sum's part after the sum's fit, the elements' part (the options their fit used) after the per-element fit, with the run's words (the preset's, the engine's and the main result's) after "Not as asked"; the scatter's and the rate blur's words are the elements' fit's to say, and are left out of the line. Where the controls ask for something the code cannot do yet, both show. A SPEC file just opened reads "no fit yet".
- **Sum fit only, elements only.** Until the one engine of #739 (the owner, 2026-12-17: "every option should combine with every other, one engine"), the reader fits the series' sum (Fit lines' fit) and each detector element (the per-element fit) with two codes. Under the preset's Model 'two-models' a row that today's code applies to only one of them says so beside its label and in its tooltip; the words go as the one engine takes each option in. Under 'per-element' and 'fit-lines' they go at once, the engine applying the row to both fits (main man, 2026-12-18), except on the rows that act on one fit by nature (the legacy dialog, PyMca beside and its SNIP width and area, the background's source, the per-element fits' switch). "check/output" marks a row that changes a check or what is written, not a fit, under every model.
- **Greyed** controls give their reason in their tooltip: "engine: …" waits for the one engine, "#751: …" for a feature not built, "(A2)" for the Target and Inputs code to come, 'greyed: tick "…" first' for a control that acts only with another (Elastic, Compton and Rate blur with Scatter held; the rate law with Rate blur; held with its Tail or Step; the error of tau with a typed tau). A control is never greyed because of the engine alone.
- **Notes in the tooltips.** After a control's own sentence its tooltip says, when it applies, what is not fitted as asked ("Not fitted: …; fitted without it."), that the per-element terms go unused with the background from the sum, or which rate law Rate blur uses. A choice with a caveat of its own shows it after its value in the drop-down and in the item's tooltip.
- **While Fit lines runs** the sub-tab and the Data strip are greyed and say "fitting… (Stop to change)", until the run ends or is stopped (the owner's answer on #743, 2026-12-17: locked until it ends). The rest of the window stays usable.
- **One source of truth.** Every edit goes to the settings the rest of the window, the Experiment layout and the scripts read: the preset kept, and the preferences of the data weights, the recommender, the per-element fits, PyMca beside, the legacy dialog and the pile-up correction, and the Data strip. A change of one of them elsewhere (the Experiment layout, a script's preferences, the strip) shows here at once, as Custom where it differs from the preset. These settings left the Preferences dialog with #738 Task 5b (the Fit options panel retired into this sub-tab).
- **Fit lines** fits the selected scans with these settings; while it runs it reads "Stop fitting" and stops it. Under it the last result (the sum's fit and each spectrum's, also in the Messages pane) and **Save to workbook**, which saves the last fit into this SPEC file's workbook as the MCA tab's Save does.
- **Fit lines leaves out**: an orange line, shown only when the settings ask for more than Fit lines can give. Every part of a preset is fitted as asked (lss_core.fitcore.presets.to_options, since 2026-12-14), except the rate blur: it needs each element's input count rates and a count-rate law, and no input count rates reach the per-element fit from the window or the Experiment layout yet (the seven-element detector's two laws ship since 2026-12-14). So the scatter is held without the blur, whatever law the preset names. Fit lines fits the rest, and its command says what it left out; the line lists what is left out now.
- **The sum fit.** How Fit lines fits the window's sum: the peaks' shape, the background's terms (any set of them: a curvature without the slope, say; the terms left out are held at 0), the window's half-width, a fixed FWHM, where the width comes from, the detector's noise, the Si escape, and how many peaks to look for.

<a id="mca.fit-setup.preset"></a>
### Preset (Fit setup)
<!-- key: mca.fit-setup.preset; controls: fitSetupPresetComboBox, fitSetupChangedLabel, fitSetupSaveAsPushButton, fitSetupRenamePushButton, fitSetupDeletePushButton, fitSetupPart_preset, fitSetup_fit_model, fitSetup_code_fitting, fitSetup_code_legacy_dialog, fitSetup_beside_pymca, fitSetup_beside_pymca_snip_kev, fitSetup_beside_pymca_lines -->
*Main window › MCA tab › Fit setup, the preset bar and the Preset part*

A preset sets every control on the sub-tab and in the Data strip: "a preset just changes what visible controls are set to, this ensuring all options are open to user" (the owner, 2026-12-17). The drop-down holds the built-ins first (their ladder of line models, from [Gaussian, straight background](#mca.preset-built-in-gauss) to [Tail, scatter held with the rate blur](#mca.preset-built-in-tail-scatter-rate); each item's tooltip says what it is) and, after a line, your own (their tooltip is the note you saved with them). The window starts at the default, "Tail, scatter held", since #640 (the pull request that made it the default).

- **Custom.** An edit makes the name Custom, with a line saying what changed, "from Tail, scatter held · changed: step off" (at most three, then "and N more"). Editing a row back gives the preset's name again. The rows that may come from the file (range, centres, elements, calibration) compare by their mode, from file or pinned, not by value, so a new file never makes a preset Custom.
- **Save as…** keeps the settings as a preset of yours, every row's value as it is now, so that a later change of a default never alters it; **Rename…** and **Delete** (asked first) act on the preset of yours chosen, while it is not Custom. A built-in's name or label cannot be taken. Your presets are kept in the preferences. The detector's noise and the pile-up correction are the detector's, not the method's: choosing a preset leaves them as they are ([Width](#mca.fit-setup.width), [Corrections](#mca.fit-setup.corrections)).
- **Model**: which fit makes which result (two models: the sum by Fit lines' fit, each element by the per-element fit; fit-lines: the sum and each element by one model at the sum section's settings (rung 0); per-element: everything by the per-element fit). Under 'fit-lines' the engine fits with rung 0's options, which read the sum section and its extras only (fitcore.model.rung0_options), so the rows feeding only the per-element options (the Line part's Tail, Tail held, Step, Step held and all its Advanced rows; the elements' Background terms and Background source; the whole Scatter part; Other lines and Ratios; Line test and Fallback's core: views.fitsetupcontrols.RUNG0_UNREAD and RUNG0_UNREAD_BY_NATURE) are greyed there: "fit-lines (rung 0) fits with the sum's settings." **Fitting code**: the reader's; PyMca and Larch as the fitting code are not built (#751). **Legacy Fit dialog**: the older dialog in place of this sub-tab. **PyMca beside**: a PyMca fit beside the reader's, of the series' sum or of each spectrum; Advanced: its SNIP width (0.15 keV) and whether its area is the main line's or the family's.

<a id="mca.fit-setup.target"></a>
### Target (Fit setup)
<!-- key: mca.fit-setup.target; controls: fitSetupPart_target, fitSetupTargetGuessLabel, fitSetup_target_family, fitSetup_target_family_mode -->
*Main window › MCA tab › Fit setup › Target*

The element and line family fitted. Today the fit guesses the family from the line asked for and the beam energy (the line table's family whose strongest line lies nearest), and this part shows the guess. **Element and family**: from file (every built-in), each fit guesses as before and "Guessed" shows the guess; pinned, the element and family chosen (K for Ca to Y, L as one family for the rare earths and Pb) go to every fit path (#738 A2 step 1, lss_core.fitcore.target). A pinned family the scan does not suit (its edge not crossed, its main line outside the window) is said in the notes, and the fit goes on with it. The model line names the family the fit used.

<a id="mca.fit-setup.family"></a>
### Family lines (Fit setup)
<!-- key: mca.fit-setup.family; controls: fitSetupPart_family, fitSetup_family_mode, fitSetup_family_ratios, fitSetup_background_scatter_other_lines -->
*Main window › MCA tab › Fit setup › Family lines*

- **Family's lines**: none, 'edge' or 'window', the family as Target says (guessed from the line where it is from file). 'edge' (both fits): the family's lines that fall just past the window's edge, fitted beside the line with the window widened past them (#365). 'window' (both fits): the family's strong line groups inside the window, and those just past its edge with the window widened past them, fitted beside the line at each point's sum and element, each of the line's shape and following its centre, and only where the series' sum shows one of them; elsewhere the fit is as with none. Since step 4 of the one engine (#739) the per-element fit fits them, and since the second part of #739 (c) the Sum (Fit lines' fit) too.
- **Ratios** (elements only): the groups held at the line table's ratios to the line ('table'), one scale on those ratios ('group'), or each group its own height ('free'). The table gives emitted intensities: on a real XFNTR curve the L beta group stood 12 % above the table against the line, so 'table' read the line 3 % high and 'free' fitted best (card s98).
- **Other lines** (Advanced, elements only): with the scatter held, 'family' sizes the line's family's other lines beside the scatter; 'none' leaves out those the scatter's built-in K and L lines lack, so they are read as scatter.

<a id="mca.fit-setup.window"></a>
### Window (Fit setup)
<!-- key: mca.fit-setup.window; controls: fitSetupPart_window, fitSetup_sum_half_width_kev, fitSetup_window_mode, fitSetup_window_range_kev, fitSetup_window_range_kev_mode -->
*Main window › MCA tab › Fit setup › Window*

The energy range fitted. **Range**: from file (the MCA tab's Range field, or the range Fit lines last used; its value shows greyed, in keV) or pinned to two energies in keV, which Fit lines then fits in place of the Range field's. Energies are in keV whatever the MCA tab's axis shows (the retired Fit options panel typed them in the tab's units, eV, and gave the fit keV). A pinned range outside the spectra is said beside it, and the fit goes on with it. **Half-width** (sum fit only): the window around each peak, 0 for the window's own. **Window**'s other modes (line ± keV, line ± N FWHM) wait for the one engine and are greyed.

<a id="mca.fit-setup.inputs"></a>
### Inputs (Fit setup)
<!-- key: mca.fit-setup.inputs; controls: fitSetupPart_inputs, fitSetupInput_beam, fitSetupInput_edge, fitSetupInput_dead_time, fitSetupInput_live_time, fitSetupInput_rates, fitSetupBeamOverrideLineEdit, fitSetupLoadRatesPushButton -->
*Main window › MCA tab › Fit setup › Inputs*

What the file gives the fit, shown: the beam energy, the edge (from Target), the dead-time factors (the MCA file's #@DCT, always applied), the live time (#@CTIME) and the count rates ("none in file": the rate blur needs them). The beam's override and Load rates… come with the Inputs code (A2) and are greyed until then.

<a id="mca.fit-setup.peaks"></a>
### Peaks and centres (Fit setup)
<!-- key: mca.fit-setup.peaks; controls: fitSetupPart_peaks, fitSetup_sum_n_peaks, fitSetup_sum_max_peaks, fitSetup_sum_min_prominence, fitSetup_sum_fix_centres, fitSetup_peaks_centres_kev, fitSetup_peaks_centres_kev_mode -->
*Main window › MCA tab › Fit setup › Peaks and centres*

**Peaks**, **Most peaks** and **Least prominence**: how many peaks the sum fit looks for, at most, and how far above the noise one must stand: a peak must stand this many sigma above the running-median background (its three central points together) to be found; lower finds weaker peaks and more noise. **Fix centres** holds them where they are given. **Centres**: from file (the line's, or those Fit lines last used, shown greyed) or pinned, comma-separated, in keV (e.g. 8.0478 for Cu Ka1). Fit lines fits the first one (the element's line) and needs it inside the range; a pinned centre outside the spectra is said beside it. Options saved before 2026-12-08 held the number as typed: an energy no line can have in keV (a centre of 100 or more) is read as eV. Since step 4 of the one engine (#739) more than one peak or centre also gives the per-element fit the series' other peaks, each at its centre and width from the series fit and its height free at each point. Free centres can wander where lines overlap (on a real scan one went onto the line's low side); for an element's own lines, Family lines follows the line's centre instead.

<a id="mca.fit-setup.line"></a>
### Line (Fit setup)
<!-- key: mca.fit-setup.line; controls: fitSetupPart_line, fitSetupAdvanced_line, fitSetup_sum_shape, fitSetup_line_tail_on, fitSetup_line_tail_held, fitSetup_line_step_on, fitSetup_line_step_held, fitSetup_line_pull_centre_ev, fitSetup_line_pull_fwhm_ev, fitSetup_line_fwhm_bounds_kev_0, fitSetup_line_fwhm_bounds_kev_1, fitSetup_line_free_share, fitSetup_line_free_length, fitSetup_line_free_step, fitSetup_line_pull_share, fitSetup_line_pull_length_ev, fitSetup_line_pull_target, fitSetup_line_centre -->
*Main window › MCA tab › Fit setup › Line*

- **Peak shape**: Gaussian, Lorentzian or pseudo-Voigt, for both fits: the sum fit's peaks and, since step 2 of the one engine (#739), the per-element fit's line core under its tail and step. A pseudo-Voigt's Lorentzian share is fitted on the series' sums and held at each point. The tail and the step stay the detector's Gaussian whatever the core. Gaussian suits instrument-limited peaks (most GID and fluorescence lines), Lorentzian lifetime or domain-size broadening; pseudo-Voigt is a fitted mix of the two (eta 0 = Gaussian).
- **Tail** (elements only): A low-side tail on the line, from charge lost in the detector (rung 3 of LSS_Reader2 #632's ladder): its share of the line (0 to 0.8) and its length (5 to 500 eV), in the area; with or without the step. Held: fitted on the series' sums and held at each point (the owner's choice, 2026-12-11); free: fitted at each point, where it trades with the background (in the per-element study, card s48, it ran to its limit in 30 to 62 % of free fits, by shape). Its stated errors run large on real scans, and the line's centre is the core's: compare areas, not centres.
- **Step** (elements only): A step under the line, not in the area (a photon absorbed in the detector's front layer loses a random part of its charge): its height per keV as a share of the line (0 to 1). Held or free as the tail. Where it fits to its bound of 0 the notes say "at its bound: step". Held, the step is fitted once on the sums and then held in proportion to the line at each point, so that it adds no free number per point.
- **Pulls and bounds**: A soft pull of the line's centre and FWHM toward the series' sum's where the line is weak, in eV (each 0: no pull on it); the default 15 eV moves a strong line's area by far less than its error. And the FWHM's bounds in keV.
- Advanced: the pulls (15 eV each) and the FWHM's bounds (0.03 to 0.5 keV) above, the tail's share, its length or the step freed one at a time while the rest stays held, and the share of the pull above which a point is flagged (0.5).
- **Tail length's pull** (Advanced, elements; #773, #739 step 9): where the tail's length is freed at each point, a soft pull on it of this width in eV (0, the default: none), so that weak points do not let it wander (on two real scans a freed length moved the weakest point's Combined by up to +15.4 % from the sum; a 20 eV pull left +4.1 % and -1.5 %, a 10 eV pull +1.8 %: #773's public figures). It goes into each point's errors. With the length held or the tail off it pulls nothing, and the fit's words say so. **Tail length pulled toward**: held, the length fitted on the series' sum (the default), or law, each element's own length against its count rate, from a first pass of its strong points (one more pass, about 30 s a scan); the held value moves with what goes into the series' sum, the law does not.
- **Line's centre** (Advanced, elements; #739, the owner's answers of 2026-12-19 and 2026-12-20): pulled (the default), the line's centre free at each point with the soft pull above toward the series fit's centre; or held at the series' fit, its centre at every point, the sum's and each element's alike, as Fit lines holds it for every spectrum. Held, the centre is not fitted, so a point's error carries no centre term; where the width is held too, each point is solved as Fit lines solves it.

<a id="mca.fit-setup.width"></a>
### Width (Fit setup)
<!-- key: mca.fit-setup.width; controls: fitSetupPart_width, fitSetupAdvanced_width, fitSetup_sum_fixed_fwhm_kev, fitSetup_sum_width, fitSetup_sum_noise_kev, fitSetup_width_from_run, fitSetup_width_rate_law -->
*Main window › MCA tab › Fit setup › Width*

Where the line's width comes from, in both fits (since #739 step 3): auto, the detector's (from its noise and the Si Fano factor) or the series sum's. In the sum fit auto takes the detector's width for a single spectrum and the series sum's for a series; in the per-element fit auto is its fit of before, the width free at each point and pulled toward the series fit's by the FWHM pull, also on a single spectrum. The series sum's holds the sum's width at each point at the series sum's and each element's at its own sum's, fitted with the line's own shape; the detector's holds every one at the detector's width at the line asked for. **Detector noise**: the detector's electronic noise (0.12 keV). **Fixed FWHM**: a width held in both fits, 0 for fitted; the detector's width wins over it, as in the sum fit. Advanced: **Noise from the elastic**, the noise measured from the elastic peak where the scan has one: the per-element fit takes the sum fit's measurement where it made one. A held width is not fitted, so the areas' errors leave out its own uncertainty, and the FWHM pull does nothing.

**Line width follows the count rate** (on by default; #739, width law C): where a fit holds a line's width, the held width follows the detector's count rate, by a law fitted to the widths measured on this detector, instead of one constant width per detector. It acts where the files give each element's count rate (a multi-element file), where Width from is the detector's (a series then holds its own width, at the law), and where the fit falls back to a held width; elsewhere the switch changes nothing. Off: the width is held as before the law. Where the law would have acted, the fit's command then says ", the width held as before the law in the rate (Line width follows the count rate: off)". The recipe names width_law=True only where the law acted, so a recipe saved before the law remakes its fit as it was.

- **Why on by default** (the owner, 2026-12-21: "Just make it optional, and on by default it seems to generally improve"): on made-up spectra with a known width, at the widths measured on this detector, the line's area came out the less biased with the law at nearly every count rate, and on borderline lines its error bars held the true area about 68 % of the time, against 34-41 % with the constant width. The constant width did better only for the widest lines measured, below about 0.2 Mcps ([the check on single spectra](#tools.width-law-singles); docs/studies/width_law_singles/summary.md).
- **The detector's width**: FWHM = sqrt(noise^2 + 8 ln2 x 3.65 eV x 0.115 x E) at the first centre (the element's line), or at the line XeRay found when no centre is given. Auto is the owner's default (#308 item 2; #334): on a public blank with a known line, one spectrum's bias went from -8 % to -2 % with honest errors (OUTPUT_DECISIONS 2026-12-01). The detector's width needs the detector's own noise (measured 0.065 and 0.105 keV on the owner's two readouts) and reads about 6 % low with real line shapes (C69), 32 % low where the line is 1.65 x the model's width. The Script pane writes detector_width=None, True or False to match.
- **Detector noise** (keV, as a FWHM): calibrate it on a strong peak, noise^2 = FWHM^2 - 8 ln2 x 3.65 eV x 0.115 x E (0.12 keV is typical of a Vortex; an assumption). Once you change it, the reader remembers that you set it: only then does the fit chosen from the conditions (Statistics) use a fit with the width from the detector. Until you set it, Fit lines measures the noise from the elastic peak's width on the series' sum wherever the beam energy is known (#Energy, else the scan's wavelength; #459), and uses that in place of 0.12 keV; the Messages pane says what it measured, or why it could not (the elastic outside the spectra, a line on it, a poor fit).
- **The noise is the detector's, not the method's**: choosing a preset leaves it as it is, and a preset saved with another noise is not Custom for it.

<a id="mca.fit-setup.escape"></a>
### Escape (Fit setup)
<!-- key: mca.fit-setup.escape; controls: fitSetupPart_escape, fitSetup_sum_escape, fitSetup_escape_scale -->
*Main window › MCA tab › Fit setup › Escape*

The Si escape peaks, 1.74 keV below each line: none, stripped (taken off at Reed's fraction), auto (stripped where the fit finds one) or fitted. The per-element fits take the same choice (#739 step 5): auto and fitted fit the escape's offset and size on the series' sum, then free its size at each point, the sum's and each element's (bounded at 0, and none where nothing escapes into the window); where it is not fitted it is stripped at the escape's scale. In the sum fit: "Strip", the default until the owner chooses (#261): before fitting, subtract each spectrum's escape spectrum, what was measured 1.740 keV higher times Reed's escape fraction (about 0.1 % at 10 keV; constants from memory). Under 10 keV the elastic's escape peak at 8.26 keV sits under Zn Ka (C42). "Auto": the escape's size and offset fitted on the series' sum, and then kept as a free term of each spectrum, only where it is large under the line's box and apart from the line (the gate, set on the ten public blanks); elsewhere the strip. On the 6.1 keV blanks it took the Ti K bias from -8 % to +1 % and the limits' coverage from 0.60 to 0.96; at 9.2 and 10 keV it never fits the escape (C92). "Fitted": always fitted (worse where the line sits on the escape, Ni K at 9.2 keV). Auto and Fitted keep the escape found on the sum only if its size is an escape's: never negative, and within a factor 5 of the strip's (Reed's fraction times the escape's scale); otherwise they strip at the escape's scale and say so (the guard, #739, the owner 2026-12-19: "Fall back to stripping"). "None": no escape treatment. What was done is said in the Messages pane. **Escape's scale**: one per energy scan (the scan's own factor on Reed's fraction) or Reed and Ware's fraction as it is.

<a id="mca.fit-setup.scatter"></a>
### Scatter (Fit setup)
<!-- key: mca.fit-setup.scatter; controls: fitSetupPart_scatter, fitSetupAdvanced_scatter, fitSetup_background_scatter_on, fitSetup_background_scatter_elastic, fitSetup_background_scatter_compton, fitSetup_background_scatter_rate_blur, fitSetup_background_scatter_detector, fitSetup_background_scatter_law_file -->
*Main window › MCA tab › Fit setup › Scatter*

The elastic and Compton scatter held under the line (elements only): its shape fitted where there is no line, sized at each point away from it, and held as a fixed term. **Elastic** and **Compton** choose which parts are held (both are always sized). **Rate blur** blurs the held scatter by a count-rate law, a detector's shipped one (**Rate law's detector**) or a file of your own (Advanced: **Rate-law file**); without the count rates it is left out and the model line says so. It takes about half a minute a scan.

- **Scatter held**: Hold the elastic and Compton scatter peaks under the line, so that they neither hide nor mimic it (rung 4 of LSS_Reader2 #632's ladder): the scatter's shape fitted where there is no line (the points more than 30 eV below the edge, else the series' own points above the line), sized at each point away from the line, and held as a fixed term; its own error is not in the line's. Both parts are always sized; the ticks choose which are held. Other lines 'family' sizes the line's family's other lines beside the scatter; 'none' leaves out those the scatter's built-in K and L lines lack, so they are read as scatter. About half a minute a scan.
- Needs the points' beam energies; without them the fit says so and leaves it out.
- **Elastic**, **Compton** and **Rate blur** are greyed while Scatter held is not ticked; the **Rate law's detector** and the **Rate-law file** while Rate blur is not.
- **Rate blur** (rung 5): blurs the held scatter by a count-rate law, a detector's shipped one or a file of your own, between the shape's points and each point; without a law or the rates it is left out, and the words say so. No input count rates reach the per-element fit from the window yet, so it is left out whatever the law (the tooltip and the orange line say so).
- **Rate law's detector**: Two laws ship, both the 15-ID-C seven-element detector's: fitted below the edge (LSS_Reader2 #630; the default, rows to 0.42 Mcps added per element) and fitted on the model above the edge (LSS_Reader2 #565; the one before #630, rows to 1.19 Mcps). Where a law file and a detector are both given, the file's law is used. "none" names no detector: no rate law. The Rate blur's tooltip names the law it would use.

<a id="mca.fit-setup.background"></a>
### Background (Fit setup)
<!-- key: mca.fit-setup.background; controls: fitSetupPart_background, fitSetup_sum_terms_0, fitSetup_sum_terms_1, fitSetup_sum_terms_2, fitSetup_sum_terms_3, fitSetup_background_source, fitSetup_background_terms_0, fitSetup_background_terms_1, fitSetup_background_terms_2, fitSetup_background_terms_3 -->
*Main window › MCA tab › Fit setup › Background*

The background's terms, any of constant, slope, curvature and cubic in any combination (the terms left out are held at 0), in two rows until #739's one engine: the sum fit's and the per-element fit's. In the sum fit linear suits most cuts; quadratic or cubic where a slope bends (e.g. the Rayleigh spillover under a fluorescence line). The per-element background. Source: each element its own ('own'), the sum's times a fitted scale ('scale'), or the sum's times a held scale, the element's share of the side bands, with the sum's background error carried ('held'). Terms: any of constant, slope, curvature and cubic, in any combination, none included; the sum at each point is fitted with the same terms. With no term there is nothing to scale, and the words say so. With the source 'scale' or 'held' the per-element terms are unused: the per-element fit takes the sum fit's background (the terms' tooltip says so).

<a id="mca.fit-setup.corrections"></a>
### Corrections (Fit setup)
<!-- key: mca.fit-setup.corrections; controls: fitSetupPart_corrections, fitSetupDeadTimeLabel, fitSetup_corrections_pileup, fitSetup_corrections_tau_us, fitSetup_corrections_sigma_tau_us -->
*Main window › MCA tab › Fit setup › Corrections*

**Dead time** is shown only: the MCA file's #@DCT factors are always applied. **Pile-up**: auto, on or off, with its time constant tau and tau's error in microseconds (0: the detector's). The line under it says whether the next Fit lines corrects the files in hand (on or off), and after a fit the line [This scan's own tau](#mca.pileup-scan-tau) checks it.

- **The correction**: Pile-up correction: after the fits, every line is multiplied by e^(tau r) per detector element and spectrum, r the element's own count rate (counts over the preset count time, as the dead-time factor leaves them). At high rates two photons within the pulse-pair time are counted as one, and the dead-time correction does not give them back: on the beamline's seven-element Xspress3X a line reads about 8 % low at 0.1 Mcps per element and 23 % at 0.3 Mcps (#631, the study of how a line's share falls with the element's rate; tau 0.85 +- 0.12 us measured on real 10 keV scans). The per-element fits take each element's own factor; the sum's rows take the elements' factors weighted by their rates.
- **Auto** (the default): the correction on for the seven-element Xspress3X's files (the owner, 2026-12-14), off for any other detector's, whose tau has not been measured, unless a tau is typed. On and off keep your choice for every file.
- **tau**, the loss per event: 0 is the seven-element Xspress3X's measured 0.85 us (#631). Type one for another detector, measured on its own busy scans; a typed tau corrects any detector's files.
- **tau's error**: with the measured tau it is 0.12 us (the spread of tau between scans and beamtimes beyond their own errors, the owner's answer on #421, the pile-up correction issue; 0.10 us before 2026-12-16); greyed until a tau is typed. The detector's tau is quoted as tau 0.85 +- 0.12 us.
- The factor's error from tau is the same for every spectrum at once, so it is not in the error bars: Export writes it to _flu_pileup.txt beside _flu.txt. The command text and the recipe record the correction. It needs the files read per element (the per-element fits, Checks and output, on by default). The correction is the detector's setting: choosing a preset leaves it as it is.

<a id="mca.fit-setup.statistics"></a>
### Statistics (Fit setup)
<!-- key: mca.fit-setup.statistics; controls: fitSetupPart_statistics, fitSetupAdvanced_statistics, fitSetup_statistics_weights, fitSetup_statistics_recommend, fitSetup_statistics_fallback, fitSetup_statistics_limits, fitSetup_statistics_line_test, fitSetup_statistics_fallback_core -->
*Main window › MCA tab › Fit setup › Statistics*

**Weights**, in both fits (#739 step 6): Poisson (Cash) or the data's own weights. Fit lines fits each spectrum by Poisson likelihood or by least squares on its sigma column, and the per-element fit fits each point's sum and each element the same way. Data weights read a weak line low (about -19 counts over N on Fit lines' study, COMPARISONS C47), which is why Poisson is the default. With data weights a channel whose sigma is 0 (no counts) takes the median sigma of the others, a spectrum with none takes the scatter of neighbouring channels, and one with no counts at all one count per channel, so a fit always has a number and a finite error. The MCA files hold counts only: the sigma column is each channel's root count times the normalisation, with the monitor's term. **Method from the conditions**: the recommender chooses the method from the scan's conditions. Advanced: the **Fallback**, where the sum's line fails its check: each spectrum fitted at the detector's width at the asked energy, with the preset's Peak shape (since 2026-12-22, #739: a Gaussian whatever the shape before; a pseudo-Voigt's Lorentzian share fitted once on the series' sum) (off: the unchecked fit, at the sum's line as found, flagged); and **Limits where the line is not used**, each spectrum's 95 % interval kept beside its number (Export's `_flu_limits.txt`), never in place of it. **Line test** (elements; #739 step 9): off (the default) takes the series fit's line as found; on runs Fit lines' own check of the sum's line, its line test, fallback and limits in the per-element fit, with Fallback and Limits above; where the line test fails with the fallback off the number is the unchecked fit, with a note, never a refusal. **Fallback's core** (elements): the preset's own Peak shape (the default since 2026-12-22, as Fit lines' fallback keeps it; the owner: "the fallback keeps the user's core"), a pseudo-Voigt's share fitted on the series' sum at the fallback's centre and width, or Gaussian whatever the shape (the default before, with a note that the shape is set aside); it acts only where the line test falls back. The Fit check's sum is Fit lines' own fit under the Two models model, which always checks its line.

The row **Scale errors by sqrt(chi2/dof)** was removed on 2026-12-18 (the owner: "I don't believe the sqrt(chi-squared/dof) is legit statistics. It was a legacy effect but not worth preserving"). It had scaled only the sum fit's centre and width errors, up or down, and no area error. Each fit's errors are now its own; an older recipe, script or preset that sets it still loads, and the preset's check says it is ignored.

<a id="mca.fit-setup.checks"></a>
### Checks and output (Fit setup)
<!-- key: mca.fit-setup.checks; controls: fitSetupPart_checks, fitSetup_fit_main, fitSetup_checks_elements, fitSetup_checks_partner_ev, fitSetup_checks_merge_fraction -->
*Main window › MCA tab › Fit setup › Checks and output*

**Main result**: the sum's fit or Combined (the elements' fits added, where the file has two elements or more); both are always saved. Since #739 step 9 the result rows, `_flu.txt` and the workbook's 'fluorescence' item hold the main result, with a `#main result:` line (a `main` setting) naming it, and with Combined the sum's rows are saved beside it in the workbook; where Combined is asked but fewer than two elements were fitted, the sum's are the main result and the line says why. Since #809 item 2 Combined's rows, and those of Model 'per-element' or 'fit-lines', have a recipe that carries the preset, so Live remakes them; with the method chosen from the conditions it does not yet. **Per-element fits**: fit each detector element too. Under it, [Default for new files](#mca.fit-setup.default-elements): the elements a newly opened file starts with, no row of the preset. **Fit check partner** (check/output): the Fit check's [partner ±](#mca.check-partner) box takes this value (300 eV) whenever a preset is applied or the row edited; the box can still be changed for the session. **Merge window** (check/output): the share of the Qz grid step the [Merge window](#mca.merge-window) proposes (0.1); at 0.1 the proposal is the one before, to the bit.

<a id="mca.fit-setup.default-elements"></a>
### Default for new files (Fit setup)
<!-- key: mca.fit-setup.default-elements; controls: mcaDefaultElementsRow, mcaDefaultElement1CheckBox, mcaDefaultElement2CheckBox, mcaDefaultElement3CheckBox, mcaDefaultElement4CheckBox, mcaDefaultElement5CheckBox, mcaDefaultElement6CheckBox, mcaDefaultElement7CheckBox -->
*Main window › MCA tab › Fit setup › Checks and output, under Per-element fits (the owner's choice of 2026-12-20, m01a's a2)*

Seven ticks, one per detector element: the elements a newly opened file starts with when its workbook holds no choice of its own (the preference behind [Fluorescence detector](#prefs.fluorescence-detector)). All seven ticked, or none, is all. All seven always show and can be ticked, whatever elements the open file has: it is a default for other files. A file sums only the default's elements it has; where it has none of them it sums all its elements, and the Messages pane says so once. The default itself keeps what was ticked, for other files. A file's own ticks are the [Data strip](#mca.data-strip)'s, and with the per-element fits on they are kept in that file's workbook. With the per-element fits on, this row never changes the open file: its own ticks stay, a file that took the default as it opened keeps that default (in memory only: no choice is made or saved for it, and opened again it takes the default then), and nothing is summed or drawn again, nor the Fit setup previews planned again. With the per-element fits off a file has no choice of its own: the Data strip's ticks are this default, cut to the elements the file has, and a tick in either sums the open file again. The strip then shows the default's elements the file has (all of them where it has none), while this row shows the default as ticked. It is no row of a preset: choosing or saving a preset leaves it as it is, and it never makes a preset Custom.

<a id="mca.fit-setup.previews"></a>
### Previews (Fit setup)
<!-- key: mca.fit-setup.previews; controls: fitPreviews, fitPreviewPanels1, fitPreviewPanels2, fitPreviewPanels4, fitPreviewWhichComboBox, fitPreviewWhichLabel, fitPreviewJogBack10, fitPreviewJogBack, fitPreviewJogForward, fitPreviewJogForward10, fitPreviewGhostCheckBox, fitPreviewComponentsCheckBox, fitPreviewStackedCheckBox, fitPreviewLogCheckBox, fitPreviewStatusLabel, fitPreviewPanel1, fitPreviewPanel2, fitPreviewPanel3, fitPreviewPanel4, fitPreviewTitle1, fitPreviewTitle2, fitPreviewTitle3, fitPreviewTitle4, fitPreviewPrev1, fitPreviewPrev2, fitPreviewPrev3, fitPreviewPrev4, fitPreviewNext1, fitPreviewNext2, fitPreviewNext3, fitPreviewNext4, fitPreviewState1, fitPreviewState2, fitPreviewState3, fitPreviewState4, fitPreviewCanvas1, fitPreviewCanvas2, fitPreviewCanvas3, fitPreviewCanvas4 -->
*Main window › MCA tab › Fit setup, right of the controls (below them on a portrait screen) (#738; the owner's spec of 2026-12-17, "Previews")*

One, two or four panels, each showing one point of the selected scans fitted with the settings on the left, as Fit lines would fit it there. They follow every edit, so a setting's effect shows before Fit lines runs.

- **The points.** By default, by the type of experiment: an energy scan crossing an edge shows the weakest point below the edge, the first above it, the hottest and the last; an energy scan with no edge, the first, a third, two thirds and the last; an XFNTR curve, low Qz, near Qc, the peak and high Qz; a series in time, the first, the hottest, the middle and the last; one spectrum, one panel. With two panels, the weakest and the hottest; with one, the hottest. Each panel's title names its role, the point, its beam energy or Qz and, with several scans selected, its scan; clicking the title picks another point, and ◀ ▶ step that panel. **Jog all** moves every panel together: ◀ ▶ by one point, ◀◀ ▶▶ by a tenth of the scan.
- **Sum or an element.** One selector for every panel: **Sum** is the reader's fit of the series' sum (Fit lines' result), **Element N** that element's per-element fit. Both follow the preset's Model (#809): under 'per-element' or 'fit-lines' the Sum is the one engine's sum, as Fit lines' result holds it, and the elements are those made in the same run, not fitted again. The Element choice is greyed, with the reason beside it, while the per-element fits are off (Checks and output), the file has no per-element spectra, or no per-element fit of these spectra has been made yet (Fit lines makes one).
- **What is drawn.** The data, the model over the fitted window, its parts (**components**: the background and each line for the sum fit; for an element the background, the scatter held under the line, the line's core, tail and step, and the family's or other lines; **stacked** draws them as stacked areas; the Si escape the sum fit may fit is not drawn as a part, its size not being kept), and the **ghost**: the model the last refit replaced, dashed. The line above the plot gives chi2/dof and the line's area with its error, beside the area before. **log** sets a log intensity axis. **Background** shows the [Background plot](#mca.fit-setup.background-plot) below the panels.
- **What a refit is.** A panel refits its point with the shapes held from the fit of the whole series, exactly as Fit lines fits that point: the same function on the same spectrum (tested to the bit for the sum and for the per-element fit, whose one-point refit came with #776, the per-element fit's point refit). A change of a setting the series' fit does not depend on refits only the points on show. A change of one it depends on fits the series again first, in the background; meanwhile the panels say "refitting the series' sum…" and keep their ghosts. For the reader's sum fit nearly every setting is of the second kind (the sum's rows, the window, the statistics, the Data strip). For the per-element fit only the pulls (centre, FWHM, share) and, with a Gaussian line, the FWHM bounds refit the points alone; any other change fits the series again. Each series fit is kept, keyed by the settings it depends on, so going back to earlier settings does not fit it again.
- **When.** A spin box, tick or drop-down refits 300 ms after the last change; a typed value refits at once when its typing ends (Enter, or leaving the field). Only the latest settings are drawn: a series fit still running for older settings is stopped, and the window stays usable meanwhile (nothing waits for it). Jogging or picking a point refits the points only; a replot of the same scans (a live update) keeps the points you chose. While Fit lines runs the previews pause and keep what they show; afterwards its results become the panels' fits, and the ghosts show what they replaced. With no scan selected the panels say "select a scan". The previews fit only while the Fit setup sub-tab is on show.
- **The budget** (measured, not promised; docs/notes/2026-12-17-fit-setup-preview-budget.md for the sum): one point of the reader's sum fit takes 0.6 to 0.7 ms (1.6 ms at most); fitting the series again takes 0.05 s for 9 points, 0.14 s for 40 and 0.53 s for 200; the worker processes buy nothing for four refits, so the sum's points are refitted in the window's thread and the series' fit goes to the background, where a newer change stops it. On a synthetic seven-element edge scan (the suite's edge scan with seven detector elements of different noise; 12 points of 1,200 channels), one point of the per-element fit (its seven elements and their sum, refitted alone) took a median of 35 ms with the Gaussian line and 45 ms with the tail, 114 ms at most. That is over the 20 ms a refit may take in the window's thread, so the per-element points are refitted on a thread that hands them to the worker processes (and the window stays usable while they run); the sum's points took 2.2 ms there (3.7 ms at most) and stay in the window's thread. Under Model 'per-element' or 'fit-lines' a point of the Sum is the engine's sum alone (its elements are not refitted for it; the number is the same to the bit): 3.5 to 10 ms a point on the three-element edge scan (12 to 34 ms with the elements), so it stays in the window's thread too. Fitting that per-element series again took 0.4 s with the Gaussian line, 2.2 s with the tail and 29 s with the scatter held (the scatter's shapes fitted from the points below the edge); making Fit lines' plan took 1.4 ms and the per-element options 0.4 ms, made once per change, not per jog. On three elements a per-element point took 6.4 to 9.5 ms. These are synthetic data only: the public NX data have no MCA spectra.

<a id="mca.fit-setup.background-plot"></a>
### Background plot (Fit setup)
<!-- key: mca.fit-setup.background-plot; controls: fitPreviewBackgroundPushButton, fitPreviewBackground, fitPreviewBackgroundCanvas, fitPreviewBackgroundWordsLabel, fitPreviewPeakLabelsLabel, fitPreviewPeakLabelsComboBox -->
*Main window › MCA tab › Fit setup, the Background button beside 1 / 2 / 4; the plot below the previews, on a portrait screen too, with Auto-detected peak labeling under it (#738 Task 9; the owner's spec of 2026-12-17, "Previews"; the labeling choice, the owner's m03b answer of 2026-12-20)*

Its purpose, in the owner's words: a plot "that makes it apparent how the background options can model the excitation scatter over a larger energy range". A fit's background is fitted inside its window only; drawn over a wide range, its pieces show what they do outside it: the polynomial runs off, while a held scatter follows the elastic and Compton peaks.

- **Which fit.** The hottest point's (the point one panel shows), for the Sum or the element the selector shows. It makes no fit of its own: it draws the refit of the panel on the hottest point or, where no panel shows it (one panel on another point, a panel jogged away), the fit of the series the previews already hold there. With none it says "no fit yet". It redraws with each new fit; while the series is fitted again it is blank and says so, never showing an older setting's fit. For an element after a point-level edit (the pulls; the FWHM bounds with a Gaussian line) with no panel on the hottest point, the words say it shows the series' fit from before the edit.
- **The range.** From min(line − 1 keV, E0 − 2.4 keV) to E0 + 0.8 keV, E0 being the beam energy at that point. Without a beam energy, the fit window widened by 1 keV each side, and the words say so.
- **What is drawn.** The data, with the intensity axis clipped to the data's range (log or linear with the previews' **log** tick). Each background piece on its own, over the range it is defined on: the polynomial (carried on outside the window), the held elastic and Compton peaks at their fitted sizes (the held scatter is drawn from E0 − 2.4 to E0 + 0.6 keV), the family's lines fitted at the window's edge, and the Si escape (a stripped escape, "stripped before the fit", is drawn but is not in the total). Then their total, the fit window shaded, the scatter's shape window hatched and its sizing window marked by dash-dot lines.
- **Solid and dashed.** A piece is solid inside the fit window, where it was fitted, and dashed outside it, marked "not fitted here" once in the legend: outside the window a piece is only carried on from the fit inside, never fitted to the data there.
- **Peaks the model does not cover** are marked by a dotted line on the peak found, and labelled. A peak shows where its channels within 0.075 keV stand a threshold above the mean of side bands 0.15 to 0.3 keV away. The threshold is set by **Auto-detected peak labeling** beside the words under the plot: off, 3σ, 4σ or 5σ, by default 4 σ since 2026-12-20 (the owner's m03b answer; it was 5 σ). Off labels nothing; how often each choice finds a weak peak or labels noise is given below. Nothing is labelled within 0.075 keV of a line the model fits, nor from 0.3 keV below the Compton band to 0.45 keV above the beam: that is the scatter, which is not a line. The known peaks are explained first, and then given that explanation alone:
  - the elastic's Si escape (1.740 keV below the beam), looked for within 0.03 keV of it;
  - the Si escape of a line the model fits, or of a stronger peak found, within 0.03 keV of it ("Si escape of the peak at 8.905 keV");
  - the Compton peak's Si escape, over the Compton band less 1.740 keV: at the scan's scattering angle where the held scatter's record has it, ± 0.1 keV, or else over angles from 60° to 120°, widened by ± 0.1 keV.

  An escape's label says "(stripped before the fit)" where the escape is stripped, "(not modelled)" where it is left; a fitted escape is the model's and is not labelled. Any other peak gets the line table's lines within 0.03 keV of it (other elements' Kα, Kβ, Lα and Lβ1; #635, the known neighbours' lines the fit does not take yet), at most three, each with a question mark ("not modelled: Fe Kβ? Dy Lβ1?"), or else "not modelled: a peak at … keV". The energy alone cannot tell two table lines apart, so an element name is only ever a guess. These thresholds are a first choice, not settled.
- **Auto-detected peak labeling**, the drop-down beside the words under the plot, sets how strong a peak the model does not cover must be to get a label. A change relabels the fit on show at once: nothing is fitted again, and the pieces drawn stay as they are. On made-up spectra (mockup m03b, 300 repeats of each case):
  - 5σ finds a weak isolated peak 0.7 % of the time; it labelled no noise in 300 spectra with lines and scatter, nor in 300 stretches with no peak;
  - 4σ finds that peak 6.3 % of the time; it labelled no noise in the 300 spectra with lines and scatter, and labelled noise on about 1 stretch with no peak in 150;
  - 3σ finds it 26 % of the time, and labels noise on about 1 spectrum with lines and scatter in 75, and on about 1 stretch with no peak in 8.

  The choice lasts the session, as the **log** tick does; it is a preview control, not part of a preset.
- **Where the scatter is not held** (always for the Sum, whose fit carries the scatter in its polynomial; for an element at a fixed beam, on an XFNTR curve, on a scan that crosses no edge, or with the scatter part off) it says so. Only the held scatter is missing then: every other piece is drawn, so the pieces in the fit's model always add up to the total drawn.
- **Room.** Hidden, it takes no room and the panels keep their size; shown, it takes a share of the room below them, and hiding it gives the room back. It never raises the window's minimum size. Whether it is shown lasts the session; it is a preview control, not part of a preset.

<a id="mca.show-combined"></a>
### Combined (MCA)
<!-- key: mca.show-combined; controls: mcaShowCombinedCheckBox -->
*Main window › MCA tab, the row under Fit lines (shown when the file has several detector elements and the per-element fits are on)*

Show the combined result (on): the elements' intensities added, each its line's area over its own channel width, by the fit code's per-element method (lss_core.fitcore.elements, xrf-fitbench#50: the sum fitted free, then each element from it, free too). The error: the elements' errors in quadrature, plus the held background's correlated part where the background is held. Saved with this SPEC file.

<a id="mca.element-1"></a>
### 1 (MCA detector element)
<!-- key: mca.element-1; controls: mcaElement1CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 1 (#@CHANNEL 1 in the MCA file; the central one): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.element-2"></a>
### 2 (MCA detector element)
<!-- key: mca.element-2; controls: mcaElement2CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 2 (#@CHANNEL 2 in the MCA file): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.element-3"></a>
### 3 (MCA detector element)
<!-- key: mca.element-3; controls: mcaElement3CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 3 (#@CHANNEL 3 in the MCA file): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.element-4"></a>
### 4 (MCA detector element)
<!-- key: mca.element-4; controls: mcaElement4CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 4 (#@CHANNEL 4 in the MCA file): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.element-5"></a>
### 5 (MCA detector element)
<!-- key: mca.element-5; controls: mcaElement5CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 5 (#@CHANNEL 5 in the MCA file): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.element-6"></a>
### 6 (MCA detector element)
<!-- key: mca.element-6; controls: mcaElement6CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 6 (#@CHANNEL 6 in the MCA file): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.element-7"></a>
### 7 (MCA detector element)
<!-- key: mca.element-7; controls: mcaElement7CheckBox; also: 9 -->
*Main window › MCA tab, the Data strip above the sub-tabs (shown when the file has several detector elements)*

Detector element 7 (#@CHANNEL 7 in the MCA file): ticked, it is in the sums and fits. With the per-element fits on (Fit setup › Checks and output), the choice is this SPEC file's own, saved with it in its workbook (a file with none saved takes the global elements); with them off, the ticks set the global elements (Fluorescence detector), for every file. Choosing re-sums the spectra already read. See also [Fluorescence detector](#prefs.fluorescence-detector).

<a id="mca.show-elements"></a>
### Elements (MCA)
<!-- key: mca.show-elements; controls: mcaShowElementsCheckBox -->
*Main window › MCA tab, the row under Fit lines (shown when the file has several detector elements and the per-element fits are on)*

Show the chosen elements' own results beside the sum (off by default: the sum and the combined result only). Saved with this SPEC file.

<a id="mca.legend"></a>
### Legend (MCA)
<!-- key: mca.legend; controls: mcaLegendCheckBox -->
*Main window › MCA tab, right of the plot*

The legend, at the place chosen beside it. Up to 20 spectra it lists every spectrum; above, the first, "… N more" and the last, and the spectra are drawn as thin lines without point markers, so that zooming stays quick (measured, #475: with markers 50 spectra took 0.10 s per zoom step, 20 took 0.04 s). Fit lines' fits are listed once per kind.

<a id="mca.lines"></a>
### Lines (MCA)
<!-- key: mca.lines; controls: mcaLinesComboBox, fluoRawElementComboBox -->
*Main window › MCA tab, right of the plot, after the legend's place (the box that reads "No lines" until you choose); also Experiment layout › Fluorescence › Raw data, Show, "Lines of"*

Mark where lines fall on the spectrum, to read it by eye before choosing a window or Fit lines' energies. Display only: no number changes.

- **An element**: its Kα and Kβ lines (or Lα, Lβ1, Lβ2 and Lγ1), with their Si escape peaks 1.740 keV lower (dotted).
- **Always, once the beam energy is known** (the MCA file's #Energy, else the scan's wavelength): the elastic line at the beam energy and the Compton line at 90° (dash-dot), with their escapes. Below 10 keV the elastic's escape lies under Zn Kα.

Hover over a line for its energies and their source (xraylib 4.3.0, the table of the XRF studies). Labels that would overlap are hidden and come back when you zoom in. The lines are drawn on the eV axis; they mean nothing on the channel axis (the Data strip's calibration "from file" unticked, 0, 1, 0).

In the Experiment layout (Fluorescence › Raw data, Show, "Lines of") the same marks (lss_core.fitcore.xrf_lines.markers, as the MCA tab's Lines box) are drawn on the Raw data page's spectra: Kα, Kβ or the L lines of the element chosen, with their Si escapes 1.740 keV lower, dotted, and, once the beam energy is known (#Energy, else the scan's wavelength), the elastic and Compton peaks with their escapes. "Scatter only" marks those peaks alone, and "No lines" none. Display only.

<a id="mca.log-y"></a>
### LogY (MCA)
<!-- key: mca.log-y; controls: mcaLogYCheckBox -->
*Main window › MCA tab, right of the plot*

Intensity on a log scale. Zeros, and error bars that reach zero or below, are drawn down to the bottom of the plot as before, so an isolated channel between zeros shows as a spike.

<a id="mca.normalize"></a>
### Normalized by (MCA)
<!-- key: mca.normalize; controls: mcaNormComboBox -->
*Main window › MCA tab, right of the plot*

The monitor the spectra are divided by: Monc, Monc Photons (per incident photon), Monb, Mond, or None for raw counts. Monc uses the gain correction of the status bar's monitor badge (click it to change); Monc Photons is one setting for the whole window. See [Monc Photons](#main.norm-photons) and [Monitor, on every tab](#main.monitor-header).

<a id="mca.range"></a>
### Range (MCA)
<!-- key: mca.range; controls: mcaRanLineEdit; also: 9 -->
*Main window › MCA tab, the Range field beside Sum All*

The window, min:max in eV (the spectra are drawn in eV, whether the file calibrates in eV or keV; in channels when the Data strip's calibration "from file" is unticked and the calibration is 0, 1, 0), for Sum All, Fit lines and the two range lines on the plot. Kept between SPEC files and sessions: one value for all files, not one per scan. Return draws the range lines.

<a id="mca.show-ratio"></a>
### Ratio (MCA)
<!-- key: mca.show-ratio; controls: mcaShowRatioCheckBox -->
*Main window › MCA tab, the row under Fit lines (shown when the file has several detector elements and the per-element fits are on)*

Show each element's result divided by the sum's (off by default): an element that drifts, saturates or dies stands out from its share of the sum. The sum here is fitted the same way as the elements, by the fit code's method (lss_core.fitcore.elements: the sum's line fitted free at each point, its area over the sum's channel width), not Fit lines' own sum, so the shares add to about 1. The error bars add the element's and the sum's errors in quadrature, as if independent; the element is part of the sum, so they run high (about 15 % for a share of 1/7). Saved with this SPEC file.

<a id="mca.spectra-home"></a>
### Home (the spectra panel)
<!-- key: mca.spectra-home; controls: mcaSpectraHomePushButton, fluoRawSpectraHomePushButton -->
*Main window › MCA tab › Spectra, the panel's bar; also Experiment layout › Fluorescence › Raw data, the same panel*

The plot as drawn: every point, or the fixed ranges set in Plot options. The wheel zooms, a left-drag pans, a right-drag zooms to a box.

<a id="mca.spectra-save-image"></a>
### Save image… (the spectra panel)
<!-- key: mca.spectra-save-image; controls: mcaSpectraSaveImagePushButton -->
*Main window › MCA tab › Spectra, the panel's bar (the Experiment layout's Fluorescence Raw page has none: its write-outs are File › Export…'s, #795)*

Save the plot as drawn (PNG, PDF or SVG): matplotlib draws the file from what is shown, with the view, the legend and Plot options as on screen. The readout is not in the file.

<a id="mca.spectra-save"></a>
### Save (MCA spectra)
<!-- key: mca.spectra-save; controls: mcaSpectraSaveWorkbookPushButton -->
*Main window › MCA tab, beside Export Spectrum*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files. Here it saves each selected normalised spectrum (energy, I, dI) as a 'fluorescence' item labelled "spectrum" with its scan and frame.

<a id="mca.show-sum"></a>
### Sum (MCA)
<!-- key: mca.show-sum; controls: mcaShowSumCheckBox -->
*Main window › MCA tab, the row under Fit lines (shown when the file has several detector elements and the per-element fits are on)*

Show the sum's result, as Sum All and Fit lines give it (on). Saved with this SPEC file.

<a id="exp.fluo.raw-facts"></a>
### The spectra's header values (Fluorescence Raw data)
<!-- key: exp.fluo.raw-facts; controls: fluoRawFactsLabel -->
*Experiment layout › Fluorescence › Raw data, under Show*

Each spectrum's header values as the MCA file and the SPEC file give them: Qz, the beam energy (#Energy), the MCA time, the monitor count, the calibration (#@CALIB) and the detector elements; the first 20 spectra.

## 9. Fluorescence line fits
<!-- section: 9; manual: 08_fluorescence.md -->

<a id="prefs.mca-fit-recommended"></a>
### Choose the fit method from the conditions
<!-- key: prefs.mca-fit-recommended; controls: fitSetup_statistics_recommend, fluoRecommendedCheckBox -->
*Main window › MCA tab › Fit setup › Statistics, "Method from the conditions"; also Experiment layout › Fluorescence › Reduce & fit, Fit lines, "From the conditions" (in Preferences › Reduction options until #738 Task 5b)*

Off (default): Fit lines runs the reader's fit as set above. On: Fit lines first recognises the spectra's conditions (counts, distance from the excitation scatter, the detector, the energy scale, whether the series changes) from the data, the line, the noise setting, the beam energy and the escape setting, then looks up the fit bench's rule table (built from the bench's tuning half; docs/studies/fitbench/rules.md) for the experiment type (one spectrum: a single spectrum; spectra whose Qz varies: an XFNTR curve; else a series in time), and tries its choice, then its fallbacks in order, running the first that is one of the reader's own fits (width from the detector or the sum, escapes stripped or not, Poisson or data weights). A fit with the width from the detector is used only once you have set the detector noise (Fit setup › Width) (the default 0.12 keV is an assumption; until then the detector is not recognised either). The Bayesian and template fits, PyXRF and tuned PyMca are not in the reader (a template fit also needs a measured blank), so each cell of the table ends with the best of the reader's own fits by the same rule; only where that too fails does the reader's fit as set run. The type, the method, what was tried and why are in the fit list's tooltip; the Script recipe records the fit that ran, with the table's error scale where it is not 1. It is off by default (the owner, 2026-12-06, #485, after the comparison of #484: on the 10 keV water blanks its series read worse than the reader's fit, #488). The table is the one this version ships. Its score on the bench's held-out half is in docs/studies/fitbench/recommender.md, the row "the reader's option" (recommender:type=.../reader=1, which runs this same function); the row "the bench's recommender" runs methods the reader does not have.

In the Experiment layout (Fluorescence › Reduce & fit, Fit lines, "From the conditions"): ticked, Fit lines uses the method the rule table chooses from the conditions (the preference "mca_fit_recommended", off by default, #485); unticked, the reader's fit. The box is read from the preferences when a file opens.

<a id="prefs.mca-fit-data-weights"></a>
### Fit lines: data weights (legacy)
<!-- key: prefs.mca-fit-data-weights; controls: fitSetup_statistics_weights -->
*Main window › MCA tab › Fit setup › Statistics, Weights (in Preferences › Reduction options until #738 Task 5b)*

Off (default since 2026-11-24): Fit lines fits each spectrum's line heights by Poisson maximum likelihood, the model weighting the points (F90 P1; synthetic, study B: unbiased from about 60 counts, within 0.2 % of the old weighting at 10^4). On: least squares weighted by each spectrum's error bars, as before; that reads a weak line low by about 19 counts (-23 % at 100 counts, -5 % at 400; docs/reports/mca_fit_demo.md).

<a id="prefs.mca-pymca"></a>
### Fit lines: PyMca beside (SNIP 0.15 keV)
<!-- key: prefs.mca-pymca; controls: fitSetup_beside_pymca -->
*Main window › MCA tab › Fit setup › Preset, PyMca beside, "sum" (in Preferences › Reduction options until #738 Task 5b)*

Off (default). On ("sum" or "each"): Fit lines also fits each spectrum with PyMca (a SNIP background 0.15 keV wide, 15 channels of 10 eV and as many more as the detector's channels are finer; the whole line family at PyMca's ratios, scatter and escapes; the element named from the line fitted) and shows the main line's area beside the reader's fit, the same quantity: Kα1 + Kα2 (or Lα), not the family's (#352: Cu K's family is 1/0.88 of its Kα doublet; on a synthetic Cu K spectrum with 5 eV channels a fixed 15 channels read more than 10 % low, the strip in keV within 2.5 % of 10 eV channels). Triangles, "PyMca" in the list, _flu_pymca.txt. The reader's fit stays the value plotted, merged and exported. Why (the tuned shootout, C78): on real scatter PyMca SNIP 15 is as accurate as the reader's fit (25 of 96 conditions each), better with real line shapes and at 6.1 keV, worse at 10 keV (0 of 16), and its error bars are up to about 1.4x too small; on synthetic spectra the reader's fit leads. Needs PyMca5 installed. Owner, 2026-11-29: an option only. See [PyMca beside: each spectrum alone](#prefs.mca-pymca-each).

<a id="prefs.mca-fit-legacy"></a>
### Fluorescence fit: legacy Fit dialog
<!-- key: prefs.mca-fit-legacy; controls: fitSetup_code_legacy_dialog -->
*Main window › MCA tab › Fit setup › Preset, Legacy Fit dialog (in Preferences › Reduction options until #738 Task 5b)*

Off (default): the MCA tab's Fit lines runs the line fit (lss_core.fitcore.peaks), and the legacy Fit, Fit All and Accept buttons are hidden. On: Fit runs the legacy fit dialog, and those buttons show (owner, 2026-11-23: one Fit action, the switch picks).

<a id="prefs.per-element-fits"></a>
### Per-element fits
<!-- key: prefs.per-element-fits; controls: fitSetup_checks_elements, fluoElementsCheckBox; also: 8 -->
*Main window › MCA tab › Fit setup › Checks and output, Per-element fits; also Experiment layout › Fluorescence › Reduce & fit, Fit lines, "Per element" (in Preferences › Fluorescence detector until #738 Task 5b)*

On (default): the MCA tab gets a row to choose the detector elements for this SPEC file (saved in its workbook, with the global elements as the default: [Fluorescence detector](#prefs.fluorescence-detector)) and four view switches, and Fit lines fits the sum first and draws it, then each chosen element. Single-element files are not affected. The numbers of the sum, the "fluorescence" workbook rows and _flu.txt are the same as with this off; the elements add the workbook kind "fluorescence elements" and the export files _flu_combined.txt and _flu_elements.txt. The method is the fit code's (lss_core.fitcore.elements, xrf-fitbench#50): at every point the sum's line is fitted with nothing held, then each element's line is started from it and fitted free too, weighted by the files' dead-time factors. An element's intensity is its line's area over its own channel width; the combined result is the elements' intensities added, errors in quadrature. The method is named in every view and file. Stop fitting while the elements are fitted stops only them: the sum stays. On by default since it passed the test on real seven-element runs (owner, 2026-12-10).

In the Experiment layout (Fluorescence › Reduce & fit, Fit lines, "Per element"): ticked, after the sum each detector element's line is fitted on its own (the fit code's per-element method, #570), on a file of several elements. The box is read from the preferences when a file opens. The Elements, Element checks and Compare presets pages show these fits and need it ticked.

<a id="prefs.mca-pymca-each"></a>
### PyMca beside: each spectrum alone
<!-- key: prefs.mca-pymca-each; controls: fitSetup_beside_pymca -->
*Main window › MCA tab › Fit setup › Preset, PyMca beside, "each" (in Preferences › Reduction options until #738 Task 5b)*

"sum" (the default when on): PyMca beside fits with the series step, as the reader does: its fit of the series' sum fixes the line shapes and the continuum, and each spectrum gets the amplitudes (the like-for-like shootout, C83: on real scatter 30 of 96 conditions accurate, honest error bars). "each": each spectrum fitted alone (C78: 25 of 96). Use it for series where the line changes a lot, as an XFNTR curve, where the series step reads the worst point up to 27 % off against 9 % alone (owner, 2026-11-29: both offered, the series step the default).

<a id="mca.check-partner"></a>
### partner ± (MCA Fit check)
<!-- key: mca.check-partner; controls: mcaCheckPartnerSpinBox -->
*Main window › MCA tab › Fit check sub-tab, the row of controls at the top*

Half the window in which the partner line (Kβ for Kα, Lβ1 for Lα) is fitted, about its tabulated energy, for the ratio panel. The fit is Fit lines' (shape, background, weights, escapes), its width held at the line's fitted width scaled to the partner's energy by the detector model. The line's own tail in this window adds a little: on the synthetic series, a line 1.65 x the detector's width, Kβ/Kα reads 0.005 with no Kβ, and about 0.136 for 0.12 (the scaled width and the tail). A check of the physics, not a measurement of the ratio. Default 300 eV, or the preset's Fit check partner ([Checks and output](#mca.fit-setup.checks)), which the box takes whenever a preset is applied or that row edited.

<a id="mca.check-play"></a>
### Play (MCA Fit check)
<!-- key: mca.check-play; controls: mcaCheckPlayPushButton -->
*Main window › MCA tab › Fit check sub-tab, the row of controls at the top*

Show every fit in the single-fit panel, one after another (250 ms each), as the legacy Fit All did; Fit lines does this by itself when this sub-tab is on show.

Each step is drawn before the next is armed, and the next comes at least 100 ms after it is drawn. A slow drawing slows the play down, and the window stays usable between steps. Before #743, a step took longer to draw than the 250 ms between steps, and the window froze while the fits played. A step redraws only the single-fit panel and its pulls, over the picture of the last full drawing. The other panels are not touched, and a pick by hand or a new result draws the whole page again.

<a id="mca.check-live"></a>
### Stopped mark (MCA Fit check)
<!-- key: mca.check-live; controls: mcaCheckLiveLabel -->
*Main window › MCA tab › Fit check sub-tab, the row of controls at the top*

While Fit lines runs, the result pane, the Fit check, Elements and Element checks fill in spectrum by spectrum (#743; #743 is the issue on drawing Fit lines' results as they come). After **Stop fitting**, what was drawn stays, and this label says "stopped at k of n — not saved": k spectra of n were fitted when Stop came. The same words are in the result pane's title and in panel (b)'s, and on the Elements and Element checks pages where their points came. A Stop while the sum is fitted under the Model 'two-models' leaves those two pages with no points of this run: they show the last run's per-element fits, unmarked, as before. Nothing of a stopped run is saved: the list, the results, the workbook and the exports are as they were. A Stop during the per-element fits says "elements stopped at k of n, not saved; the sum is saved": none of the elements is written, and the sum fitted before them is saved as before ("the sum is kept" where nothing saves it: automatic saving off, or no write access to the workbook). The mark goes when Fit lines runs again, another file is opened, new rows are made (Sum All, a merge), or its spectra leave the selection. A Fit lines that fails puts the plots back as they were.

<a id="mca.check-panels"></a>
### 1 / 2 / 4 (MCA Fit check)
<!-- key: mca.check-panels; controls: mcaCheckPanels, mcaCheckPanelsSwitch, mcaCheckPanelsNote, mcaCheckPanels1, mcaCheckPanels2, mcaCheckPanels4, mcaCheckExtras, mcaCheckExtrasBody, mcaCheckExtraPanel1, mcaCheckExtraPanel2, mcaCheckExtraPanel3, mcaCheckExtraTitle1, mcaCheckExtraTitle2, mcaCheckExtraTitle3, mcaCheckExtraPrev1, mcaCheckExtraPrev2, mcaCheckExtraPrev3, mcaCheckExtraNext1, mcaCheckExtraNext2, mcaCheckExtraNext3, mcaCheckExtraState1, mcaCheckExtraState2, mcaCheckExtraState3, mcaCheckExtraCanvas1, mcaCheckExtraCanvas2, mcaCheckExtraCanvas3 -->
*Main window › MCA tab › Fit check sub-tab, the row of controls at the top; the extra panels right of the Fit check (below it on a portrait screen)*

The Fit check alone (1, the default), or beside one or three panels showing Fit lines' fit of the series at more points (2, 4), as the Fit setup previews show theirs (#738, the MCA Fit setup rebuild; the owner's spec of 2026-12-17, "Fit check 1 / 2 / 4").

- **The Fit check stays the first panel**, as it was: its spectrum box, Play, a click in (c) and its single-fit panel (b) are unchanged, and Play steps it alone; the extra panels are not redrawn while it plays.
- **The points** are fixed: they never follow the Fit check's own spectrum, so nothing jumps while Play steps it. With 2, the extra panel shows the hottest point (the previews' rule for one panel). With 4, the extra three show the [previews'](#mca.fit-setup.previews) four default points by the type of experiment less the last in scan order, where Play ends in the Fit check: on an energy scan crossing an edge, the weakest point below the edge, the first above it and the hottest; on an energy scan with no edge, the first, a third and two thirds; on an XFNTR curve, low Qz, near Qc and the peak; on a series in time, the first, the hottest and the middle. Each title names the role, the point, its beam energy or Qz and, with several scans, its scan; clicking it picks another point, and ◀ ▶ step that panel. A title or state line too long for the column is cut with "…", and its tooltip gives it whole. A redraw of the same spectra keeps the points chosen; other spectra take the default points again. With fewer spectra than panels the count drops, and the note beside the switch says so ("2 spectra: 2 panels"; with one spectrum, "one spectrum: the Fit check alone" and no extra panel); a panel left out is cleared, never left showing another selection's fit.
- **What is drawn** is Fit lines' own fit at that point, the one the Fit check draws in (b), never a refit: the spectrum as fitted, the model over the fit window and its parts (the background and each line), on a log intensity axis, with chi2/dof and the line's area and error above the plot. Before Fit lines, and while it runs, the panels show the spectrum and say "no fit yet"; after it, a point it gave no fit for says "no fit at this point", and spectra its fits are not of (other scans or images selected, another normalisation) say "the fit is of other spectra: fit lines again".
- **Where.** The extra panels sit in one column right of the Fit check (one row below it on a portrait screen), not in the previews' 2 × 2 grid: the Fit check is itself a four-panel figure, and one cell of a grid would make it too small. They take a third of the room and scroll where it is too short for them, so they never make the window taller.
- **Kept** between sessions, as a view setting of the window (not a preset row).

<a id="mca.fit-lines"></a>
### Fit lines (MCA)
<!-- key: mca.fit-lines; controls: mcaFitLinesPushButton, fluoFitPushButton; also: 8 -->
*Main window › MCA tab, right of the plot; also Experiment layout › Fluorescence › Reduce & fit, Fit lines, the "Fit lines" button*

Fit the fluorescence line of all selected spectra two ways, within the range in the Sum All field (owner, 2026-11-26, F110). The reader's fit (the default: the value plotted as circles, merged and exported in _flu.txt; F22a): the Si escape peaks are stripped, the sum of the spectra is fitted for the line's position and width, then every spectrum for its height and background by Poisson maximum likelihood (F90 P1), a Gaussian on a quadratic background by default, for the Rayleigh spill-over. On the owner's real data the most accurate, with honest errors (C66: 49 of 192 conditions, pull SD 1.08; C69, real line shapes: 34 of 160). Beside it, XeRay (squares, "XeRay" in the list, _flu_xeray.txt): one Gaussian on a straight line, unweighted least squares, as the Lee group's XeRay; its error is sqrt(counts in the window), which leaves out the background and is too small where the background is large (pull SD 1.92, up to 11.7; accurate in 6 of 192 on real blanks). Both report the line asked for (the first centre given in Fit setup, the element's; the strongest when none is given) as its area over the channel width (the same units as Sum All, background removed). "Fit options…" beside it shows the [Fit setup](#mca.fit-setup) sub-tab, where every choice of the fit is.

Before fitting it tests the sum of the spectra's raw counts for channel widths that repeat every 2, 3, 4 or 8 channels (#458) and says in the Messages pane what it finds (the period and how much each class of channels holds over the common level) or why it could not test; the fit is not changed. A box sum barely sees such a pattern; a per-channel fit sees it as structure. On synthetic spectra a pattern of ±2 % moved a line's area by at most 0.08 % (3 eV channels) to 0.29 % (20 eV), more than a series mean's counting error only from about 10^5 counts per spectrum, so the fit is left as it is (xrf-fitbench, docs/studies/width_pattern). The test may wrongly refuse raw counts as scaled: on synthetic spectra it did in up to 7 of 30 series of 1229 channels, and in 2 or 3 of 30 of 4096 channels at few counts (xrf-fitbench #44).

In the Experiment layout (Fluorescence › Reduce & fit, Fit lines): the button fits the series again with the settings on show. While it runs it reads "Stop fitting", which ends the run at once (the fit runs in a process of its own) and leaves what was on show on show.

<a id="mca.merge-window"></a>
### Merge window (MCA merge)
<!-- key: mca.merge-window; controls: resLineEdit; also: 8 -->
*MCA merge window (Merge in the MCA tab's integral list), the field under its title*

Points closer than this on the x axis are merged, as one longer measurement: weights y/sigma^2, which for counting errors is total counts over total monitor. Default on the Qz axis: 0.1 x the Qz grid step, the share being the preset's Merge window ([Checks and output](#mca.fit-setup.checks)) (the tooltip gives the share and the step, or "not known"), so only repeats of one target Qz merge (owner's XFNTR rule); on the frame and energy axes 0. On the Qz axis the Qz jitter, 3e-05 1/A, is added to the error bars: sigma(I)/I = |d ln I/dQz| x jitter, which matters only within a step or two of the edge. Choose scans of one run, wavelength, sample and signal shape: the reader does not check.

<a id="mca.pileup-scan-tau"></a>
### This scan's own tau (pile-up correction)
<!-- key: mca.pileup-scan-tau; controls: fitSetupScanTauLabel, fluoPileupScanTauLabel -->
*Main window › MCA tab › Fit setup › Corrections, under the Pile-up rows; and the Experiment layout's Fluorescence page, Fit lines box, under "Per element"*

A check of the correction, not the correction: the line under the row reads each busy scan's own pile-up tau and says whether it agrees with the tau the correction uses. It appears after Fit lines has made the per-element fits (the per-element fits of Checks and output, on by default) with the correction on, and goes when the correction is set off or the per-element result is dropped (a new sum, a merge or another selection). No number of the fit changes.

What it reads: at each busy point (the elements' mean rate 0.1 Mcps or more, every element fitted), each element's fitted line area against its own count rate. A loss e^(-tau r) at each element's own rate makes the elements' areas part as their rates differ, and tau is the slope of that. The elements' shares of the photons drift over a scan, so each share is taken constant only within blocks of 3 consecutive busy points, and tau is the slope pooled over the blocks. On the seven-element Xspress3X the shares also drift smoothly around the ring during a scan (the surface falling or the energy sweep, issue #710: the files cannot tell which): the elements on one side gain share and those opposite lose it, at up to 55 % per hour, and their rates move with it, which pulled the reading by as much as 15 of its errors. Where the points' clock times are known (the SPEC file's) and the columns are the seven elements, the check also fits that drift within the blocks, as a cos around the ring with its axis free and one rate per scan, and the line says "with its share drift fitted (N +- M %/h)" (issue #728). On known truth with ten real busy scans that reads tau back with or without a drift; it costs precision where the drift's pattern is like the rates' (the error 1.0 to 3.9 times on those scans), and a drift whose rate changes within the scan is taken out only in part. The areas are those the fit made, before the correction multiplies them. The error is the larger of the slope's (scaled by sqrt(chi2/dof) where that is over 1) and a jackknife over the blocks. A quiet scan, with no two busy points, says it is not read; a scan whose elements' rates hardly differ gets a large error, not a refusal.

The flag: the line turns red, and the Messages pane says so once, where the scan's tau differs from the correction's tau by more than 2 of their errors combined. The correction's tau is 0.85 +- 0.12 us for the Xspress3X (0.12 us is the spread of tau between scans and beamtimes beyond their own errors), or the tau and error typed in the row. A flagged scan, or the detector's set-up, may lose photons differently; the correction is applied as set until you decide otherwise. The owner's decision on 2026-12-16 (issue #421, the pile-up correction): sigma_tau 0.12 us, plus this per-scan check. The estimator is gidder's (#707, the pull request that added it to the core), from the study of the pile-up loss at high rates (#631) and its private step card s68 on how tau varies from scan to scan, which found the loss steeper above about 0.6 Mcps per element (1.02 +- 0.03 us there). See [Corrections](#mca.fit-setup.corrections).

<a id="mca.preset-built-in-gauss"></a>
### Gaussian, straight background (built-in preset)
<!-- key: mca.preset-built-in-gauss; controls: -->
*Main window › MCA tab › Fit setup, the preset drop-down; Main window › MCA tab › Compare presets sub-tab, the list; Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list (the item's tooltip)*

Rung 1 of LSS_Reader2 #632's ladder of line models, the fit before it: Gaussian peaks on a quadratic background in the sum fit, and in the per-element fit a Gaussian on a straight background, with no tail, step or scatter held. On the known-truth study's synthetic scans its area read 1.45 % low with the scatter left to the background (median; docs/studies/scatter_ladder/).

<a id="mca.preset-built-in-gauss-scatter"></a>
### Gaussian, scatter held (built-in preset)
<!-- key: mca.preset-built-in-gauss-scatter; controls: -->
*Main window › MCA tab › Fit setup, the preset drop-down; Main window › MCA tab › Compare presets sub-tab, the list; Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list (the item's tooltip)*

Rungs 1 and 4: a Gaussian on a straight background, with the elastic and Compton scatter held under it: the scatter's shape fitted where there is no line (below the edge), sized at each point away from the line, and held as a fixed term (its own error is not in the line's). Needs the points' beam energies. On the synthetic study it read the area +0.55 % (median); it seems to take part of the line's own tail.

<a id="mca.preset-built-in-gauss-step"></a>
### Gaussian + step (built-in preset)
<!-- key: mca.preset-built-in-gauss-step; controls: -->
*Main window › MCA tab › Fit setup, the preset drop-down; Main window › MCA tab › Compare presets sub-tab, the list; Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list (the item's tooltip)*

Rung 2: a Gaussian with a step on its low side (a photon absorbed in the detector's front layer loses a random part of its charge; the step is not in the area), fitted on the series' sums and held at each point. On strong lines in the per-element study (gidder's private cards s45 to s49, derived numbers) its area read -0.7 to -5 % against the tail shape's (medians by rate band; the Gaussian's -0.01 to -0.7 %), so it is there to show what the step does.

<a id="mca.preset-built-in-tail"></a>
### Tail (Hypermet) (built-in preset)
<!-- key: mca.preset-built-in-tail; controls: -->
*Main window › MCA tab › Fit setup, the preset drop-down; Main window › MCA tab › Compare presets sub-tab, the list; Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list (the item's tooltip)*

Rung 3, the Hypermet shape: a Gaussian core, a low-side tail (charge lost in the detector; in the area) and a step, fitted on the series' sums and held at each point, but for the tail's length: free at each point and pulled 10 eV toward each element's own law in its count rate, from a first pass (#773, the owner's choice of 2026-12-19; one more pass). The best of the three rungs studied on strong lines (median chi2/dof by rate band 1.2 to 4 where the Gaussian's ran 11 to 250). Its stated errors run large on real scans, and its centre is the core's: compare areas, not centres.

<a id="mca.preset-built-in-tail-scatter"></a>
### Tail, scatter held (built-in preset)
<!-- key: mca.preset-built-in-tail-scatter; controls: -->
*Main window › MCA tab › Fit setup, the preset drop-down; Main window › MCA tab › Compare presets sub-tab, the list; Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list (the item's tooltip)*

Rungs 3 and 4, the reader's per-element default since LSS_Reader2 #640 (the pull request that made it the default): the tail shape (its length pulled toward its law, as Tail's) with the scatter held. The closest to the truth on the synthetic study (the area -0.10 % median); there its stated errors were about 20 % small (pull SD 1.2), while on real scans they ran large. Without the beam energies it holds no scatter and says so (rung 3). The scatter takes about half a minute a scan (two real scans, after xrf-fitbench #56 made its fits about 1.5 times faster).

<a id="mca.preset-built-in-tail-scatter-rate"></a>
### Tail, scatter held with the rate blur (built-in preset)
<!-- key: mca.preset-built-in-tail-scatter-rate; controls: -->
*Main window › MCA tab › Fit setup, the preset drop-down; Main window › MCA tab › Compare presets sub-tab, the list; Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list (the item's tooltip)*

Rungs 3 and 5: as tail-scatter, with the scatter blurred by the detector's count-rate law between the shape's points and each point. Needs a rate law (a detector's or a file) and the rates; without them it fits as tail-scatter and says so. It names the 15-ID-C seven-element detector's law fitted below the edge (LSS_Reader2 #630): on held-out below-edge spectra above 0.2 Mcps that law fit the scatter's low side better than the model's law in 108 of 118 and took its bias in the line's window from +6 % to 0 (medians); at 0.1 to 0.2 Mcps its median |bias| there was the larger (8.4 % against 6.7 %). Its rows run to 0.42 Mcps added per element, held flat beyond; for another detector, give a law file.

<a id="mca.results-intensity"></a>
### I column (MCA results)
<!-- key: mca.results-intensity; controls: -->
*Main window › MCA tab, the results list's I column heading*

The line's integral: the reader's fit (Fit lines; plotted, merged and exported) or the window's sum (Sum All); where the sum's line was not used, the row is flagged in another colour and its tooltip gives why and the 95 % interval of the line's area; a row with no number at all (only where the input is missing) shows that interval

<a id="mca.save"></a>
### Save (MCA)
<!-- key: mca.save; controls: mcaSaveWorkbookPushButton; also: 8 -->
*Main window › MCA tab, beside Export*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files. Here it saves the integral (all three x columns) and any line fits.

<a id="tools.exafs-batch"></a>
### EXAFS: fit every energy scan of a SPEC file and draw its reduced curves
<!-- key: tools.exafs-batch; controls: actionTool_exafs_batch -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The owner's check of 2026-12-08 ("confirm that we can fit all the exafs scans ... don't lose the capability"): every escan of the chosen SPEC file, its line the main line of the K or L3 edge nearest the scan's energy (lss_core.exafs.edge_line) or one you give, the window sum (lss_core.exafs.exafs) and the window's Fit lines with each background asked for (lss_core.exafs.fitted), all on one scale. Writes summary.csv (what each fit says, the fallback, points left out, the fit over the sum above the edge), an Athena column file per scan and fit, and pages of twelve scans each. The pages show the curves: run it on private data only into a folder outside the repository.

<a id="tools.fit-elements-scan"></a>
### MCA elements fitted one by one, beside Fit lines on the sum (#570)
<!-- key: tools.fit-elements-scan; controls: actionTool_fit_elements_scan -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The owner's way of 2026-12-10 ("fit the sum as best as we can (don't hold parameters fixed, such as location), then use that as a seed to fit the elements, but also don't hold the elements fixed"): at every point of a scan of the 7-element detector, the sum's line fitted with nothing held, then each element's from it, nothing held, the areas added (FluorescenceResult.fit_elements, lss_core.fitcore.elements), beside the window's Fit lines on the sum. Writes elements.csv and elements.png (both areas, their difference in errors, each element's centre and FWHM); without a scan, every escan of the file and summary.csv. With no SPEC file, a synthetic 7-element scan with a known truth. Run it on private data only into a folder outside the repository.

<a id="tools.family-lines-window"></a>
### One real spectrum with its beta group past the window, fitted two ways (#739 step 4)
<!-- key: tools.family-lines-window; controls: actionTool_family_lines_window -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Figure s99b: one spectrum of a real XFNTR curve whose beta group sits just above the listed window, fitted by the per-element fit with today's default (the listed window, the family's lines off) and with the window widened past that group and the family's lines fitted (each group's height free), with each fit's residuals; over the curve's strong points the default reads the line 11.5 % low. It reads the committed tables a private script wrote (energies relative to the line, counts scaled to the spectrum's peak; no private file).

It is one spectrum of a private run, allowed since 2026-12-15 (docs/PRIVACY.md), and nothing in it names the run or its element. The finding and the census behind it: docs/notes/2026-12-18-family-lines-window.md and COMPARISONS C155.

<a id="tools.width-law-singles"></a>
### Width law C on single spectra, against the width before it (#739, card s116)
<!-- key: tools.width-law-singles; controls: actionTool_width_law_singles -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Figure s116c: synthetic single Cu K spectra under a 10 keV beam, drawn at five truths (the law's width at levels 0.090, 0.076 and 0.112 keV, today's 0.12 keV model with no rate term, and the law's width with a low-energy tail and shelf) and Sum rates of 0.001 to 1.3 Mcps an element, each fitted through Fit lines twice on the same draws: at today's model and at the law (the Sum's rates given). The area's bias, its pull SD and coverage, the share fallen back and the held width, at two strengths.

It is main man's merge condition for width law C on one spectrum (2026-12-21): judged on the truths that are not the law's own as well (the narrowest and widest levels measured on this detector, and the model before the law), the result was mixed, and the owner made the law a switch, on by default (Fit setup's "Line width follows the count rate"). The numbers: docs/studies/width_law_singles/summary.md.

<a id="tools.mca-fit-demo"></a>
### MCA fit demo: the beam-energy story (F90)
<!-- key: tools.mca-fit-demo; controls: actionTool_mca_fit_demo -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The same Zn spectrum under 10, 11 and 12 keV beams: its parts stacked, the box, one drawn spectrum with P1's fit, and P1's bias over 200 series on each panel (the window sum's beside it). The wrap-up of the synthetic MCA project (paused 2026-11-24).

<a id="tools.mca-fit-gauntlet"></a>
### MCA line-fit gauntlet (synthetic, judged)
<!-- key: tools.mca-fit-gauntlet; controls: actionTool_mca_fit_gauntlet -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Fitted fluorescence lines against the window sum on synthetic MCA spectra with the beam's Rayleigh and Compton scatter, Si escape peaks, tails and shelves under them (F90; the hard case Zn Kα under 10 keV), judged by hand-off 08's pull rule and a 1 % bias rule.

<a id="tools.mca-scatter"></a>
### Scatter in real MCA spectra against the generator (F90)
<!-- key: tools.mca-scatter; controls: actionTool_mca_scatter -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Real spectra of the scattered beam at 6-10 keV fitted with the synthetic generator's own physics, every uncertain axis free: the Si escape fraction against Reed's, the O 1s Compton wing, the detector tails, the resolution and the counts under a line against study B's hard case (DATA_NEEDS row 3); and P1 against data weights on real series of repeated spectra. From the anonymised tables only.

<a id="tools.mca-study"></a>
### Study B figures: MCA line intensities (F90)
<!-- key: tools.mca-study; controls: actionTool_mca_study -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The owner's study of how to measure an MCA line (F90): the anatomy of the hard case, replicates with every estimator's fit, the weighting bias against counts, one feature at a time, XFNTR curves, pass rates and the robustness map (B1-B7), from the gauntlet's study run.

<a id="tools.run-width"></a>
### Fit lines' detector width measured from the run (#459)
<!-- key: tools.run-width; controls: actionTool_run_width -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The detector's width measured from the run (measure_noise on the elastic peak of a series' sum) on synthetic spectra, the committed public blanks and Compton profiles, and the held sum-fit rule (#441, #446) judged again with it on 2760 synthetic series (fig1-3). This item remakes Part A, the measurement tables, into the study's folder (minutes on 8 CPUs); the five runs and the figures are remade by the commands on the page.

<a id="tools.scatter-ladder"></a>
### The scatter peak held under the line: rungs 4 and 5 (#632)
<!-- key: tools.scatter-ladder; controls: actionTool_scatter_ladder -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Rungs 4 and 5 of the ladder of line models (the scatter peak fitted below the edge and held under the line, with and without its rate blur), measured against a known truth on synthetic edge scans: the held scatter in the line's window, the line's area by rung, and a made-up rate law. This item remakes the figures, numbers.csv and the page from the committed tables (seconds); `run` remakes the tables (about 5 minutes on 9 CPUs).

<a id="tools.sum-fit-choice"></a>
### Fit lines' sum fit: the grid and the line test (#441, #446)
<!-- key: tools.sum-fit-choice; controls: actionTool_sum_fit_choice -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Which fit of a series' sum Fit lines uses, measured before and after the owner's rule of 2026-12-04 (a fixed grid of starts, the sum's own line only where it beats a line at the detector's width), and the grid alone beside, on synthetic series and the committed public blanks. This item remakes the three figures and numbers.csv from the committed series (seconds; the numbers bit for bit in the environment that made them, kernels.csv); the runs are remade by the commands on the page.

<a id="tools.width-pattern-fit"></a>
### A periodic pattern in the channel widths and Fit lines (#458)
<!-- key: tools.width-pattern-fit; controls: actionTool_width_pattern_fit -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Does a periodic pattern in the channel widths need to change Fit lines? Synthetic spectra whose channel widths carry a known pattern, beside their pattern-free twins, read as they are and by three codes. This item remakes the figure and numbers.csv from the committed tables (seconds); `run` and `report` remake the tables (about 25 minutes on 16 CPUs).

<a id="tools.xrf-blanks"></a>
### XRF shootout on real blanks: synthetic lines in measured scatter
<!-- key: tools.xrf-blanks; controls: actionTool_xrf_blanks -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Synthetic fluorescence lines of known photons (Zn, Cu, Ni, Cr, Ti K and La L) injected into the 10 clean real scatter-only blanks the owner allowed (tests/reference/mca_scatter), each thinned to 1000 or 3000 background counts in the line box and given its own measured detector; every method of the shootout scored on them, and the false line each reports on the bare blank. Needs the shootout packages; about 50 minutes on 22 CPUs as committed.

<a id="tools.xrf-escape-limits"></a>
### Fit lines: the Si escape fitted, and the upper limit where no line is credible
<!-- key: tools.xrf-escape-limits; controls: actionTool_xrf_escape_limits -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The reader's Fit lines on the ten public real blanks with synthetic lines of known photons (as xrf_blanks), with the Si escape stripped at Reed's place (the default), fitted on the sum where it matters ('auto'), or always fitted: the pulls of the series it fits, and the coverage of the 95 % Feldman-Cousins interval it gives where it refuses, and on every series (#261). About 30 minutes on 4 CPUs as committed.

<a id="tools.xrf-lineshape"></a>
### Real line shapes on both detectors
<!-- key: tools.xrf-lineshape; controls: actionTool_xrf_lineshape -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Real fluorescence lines of the single-element readout (an L family at 10^6 counts, the burn series' K line) and of every element of the seven-element readout, fitted with a ladder of shapes from a Gaussian at the resolution to two tails and a shelf: is a Gaussian enough? Needs the decrypted private bundle; the public table holds derived numbers only (about a minute).

<a id="tools.xrf-models-compare"></a>
### Scatter models: the twins' shootout against the real blanks'
<!-- key: tools.xrf-models-compare; controls: actionTool_xrf_models_compare -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Every method's bias on the model twins of the blanks against its bias on the real blanks (C66), per condition, and the verdicts: whether a scatter model can stand in for the real scatter in tests of line fits. Reads the runs of xrf_blanks.py on the twins (seconds).

<a id="tools.xrf-models-figures"></a>
### Models study figures (M1-M5)
<!-- key: tools.xrf-models-figures; controls: actionTool_xrf_models_figures -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The scatter models on four public blanks with residuals, their misfit in the line boxes, every method's bias on the model twins against the real blanks, the shape ladder on real lines (numbers only), and the verdicts with Gaussian and real-shaped lines.

<a id="tools.xrf-models-scatter"></a>
### Scatter models against the real blanks
<!-- key: tools.xrf-models-scatter; controls: actionTool_xrf_models_scatter -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Every committed blank fitted by three scatter models (the synthetic shootout's generator, a Gaussian detector, the full model with tails and shelf free): the misfit in the boxes a line is fitted in, at full counts and at the shootout's, the nuisance lines each fit puts in, and a model twin of each clean blank drawn from its scatter alone (for xrf_blanks.py --blank-dir). About 4 minutes on 13 CPUs.

<a id="tools.xrf-scatter-energy"></a>
### Scatter at beam energies with no data: leave one energy out
<!-- key: tools.xrf-scatter-energy; controls: actionTool_xrf_scatter_energy -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

How to synthesise the excitation scatter at a beam energy with no measured spectrum: every readout B pre-edge sum fitted with the scatter model, each energy held out in turn and predicted from the others by the generator's defaults, the nearest spectrum shifted, smooth parameters, and a whole measured parameter set carried by the physics (the recommended one); and readout B's sets tried on readout A. Needs the decrypted private bundle; its tables and figures stay private (about 15 minutes on 8 CPUs).

<a id="tools.xrf-shootout"></a>
### XRF shootout: the reader against PyMca, PyXRF, Larch and XeRay
<!-- key: tools.xrf-shootout; controls: actionTool_xrf_shootout -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The reader's window sum and line fits against the open-source XRF packages on synthetic spectra with known truth: 43 conditions (scatter, counts, overlaps, other elements and L lines, calibration and detector errors, a measured detector) and 8 XFNTR curves. Needs PyMca5, scikit-beam and xraylarch (a method whose package is missing is skipped); about an hour on 30 CPUs as committed.

<a id="tools.xrf-shootout-figures"></a>
### XRF shootout figures (X1-X12)
<!-- key: tools.xrf-shootout-figures; controls: actionTool_xrf_shootout_figures -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The scoreboard of bias by condition and method, bias against counts, XFNTR curves divided by the truth, the honesty of the error bars, better-same-worse per condition, the new synthetic spectra part by part, the three Compton models with the remembered constants checked, speed, and the lines injected into the real blanks (X9-X11, blanks_tables.md) and the real burn series (X12, real_tables.md).

<a id="tools.xrf-tables"></a>
### X-ray tables from xraylib for the synthetic spectra
<!-- key: tools.xrf-tables; controls: actionTool_xrf_tables -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Line energies and relative intensities (K and L families, at each beam energy) and water's Hartree-Fock Compton profiles, from xraylib, written as the JSON the extended generator reads (tests/synthetic/mca_more.py), with the fit code's copy of the lines (an L family also just above each of its edges, #548); and every constant the generator took from memory against xraylib. Needs xraylib.

<a id="tools.xrf-walkthrough"></a>
### Walkthrough: an XRF test from the raw spectrum to the verdict (ELI5)
<!-- key: tools.xrf-walkthrough; controls: actionTool_xrf_walkthrough -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The whole chain on public data, for the owner's standing order (2026-11-25): a real blank as it comes in, one test spectrum made from it with a Ni K line of known photons, the reader's three fits over it with residuals, 500 spectra turned into a bias, pulls and the 'accurate' verdict (the committed run's own draws), and the false signal: figures W1-W5.

<a id="tools.xrf-walkthrough-models"></a>
### Walkthrough: can a model replace the real scatter? (ELI5)
<!-- key: tools.xrf-walkthrough-models; controls: actionTool_xrf_walkthrough_models -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

The models study on one public blank: three scatter models over it with residuals, the misfit at the shootout's counts, a twin and a second draw, the floor, and a line with the 7-element detector's measured skew fitted by a Gaussian and by one tail: figures W1-W5.

<a id="tools.real-blank-checks"></a>
### XRF fits on real blanks: the recommender and the reader (private data, #450)
<!-- key: tools.real-blank-checks; controls: actionTool_real_blank_checks -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

#450's checks B and C. F1: on the private blank set, which fit gives the detection pick's number with and without a measured partner blank, whether its stated error is overstated or understated (coverage_68 against 0.68), and each engine's bias without a partner. F2: on 9 real 10 keV pure-water blanks, each engine's, recommender's and reader fit option's no-number rate on bare water, bias and coverage on Cu K, Zn K and Er L. F3: how a fit's bias and the size of its stated error together make its coverage, from two example fits (synthetic) and their replicates, the arithmetic, and F2's water runs as one dot per fit and condition. The private data: the blank set is 6 blanks from 5 beamtimes, 2019 to 2022 (at 7.24, 18.3, 20 and 20.25 keV); F1 uses its 3 clean held-out blanks (one each from 2019, 2021 and 2022; 1 with a partner), 72 line conditions. water10 is 9 blanks from 2 beamtimes in 2022 (7 tune, 2 held out), each the sum of a 16-point Qz sweep; 270 conditions. Every condition is 20 replicates x 10 spectra, 200 fits. The tests ran on the owner's PC on 2026-12-04, between about 07:07 and 08:04 US Central (13:07 to 14:04 UTC), at xrf-fitbench d49945b, 38b71e3 and ad0c255. Made by docs/studies/real_blank_checks/make_figures.py from those runs' folders; not regenerable here; the numbers are the CSV beside the figures.

<a id="tools.xrf-blank-need"></a>
### When an XFNTR blank is needed: the lines and signals where a fit without a measured blank misses the curve's target sensitivity
<!-- key: tools.xrf-blank-need; controls: actionTool_xrf_blank_need -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_blank_need.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. Fitbench design study 1 (#276): the shootout's XFNTR curve (23 Qz points) at a 10 keV beam under the hard excitation scatter, the line at every tabulated K or L family between 2.9 and 9.6 keV and at Gaussian lines of stated energy on a 0.25 keV grid between them, 100 to 100 000 photons at the curve's peak. The reader's p1p3 and p1p2p3, the Bayesian fit with the width fixed and PyMca fit it without a blank; the template fit and Sherpa's W with a clean-water Qz sweep (the same scatter, no line, an independent draw). Each curve is scored by its worst point after one free scale (the design's weights) against 0.5, 1 and 2 % of systematic error: a method without a blank by its noise-free fit (the expected counts as the data), checked by its repeats; the Bayesian sampler and the fits with a blank (never given an exact blank) by their repeats, scaled per curve with the blank's variance, a method still undecided at the cap left out and named. Every cell is decided on the methods that run on both kinds of line, PyMca shown apart; refusals are counted. --render writes the page with the answer per target (the energies and the signal below which a blank is needed, every undecided cell named) and its table. Every grid id of xrf_tune works; PyMca needs the shootout environment, Sherpa its own (a second part into the same folder). The full study takes about 5.75 h on 4 workers, most of it the Bayesian fit's repeats; Sherpa's part about 2.25 h more.

<a id="tools.xrf-exafs-range"></a>
### EXAFS in fluorescence: the usable k range and where the excitation scatter crosses Kbeta
<!-- key: tools.xrf-exafs-range; controls: actionTool_xrf_exafs_range -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_exafs_range.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. Fitbench design study (#276, task 2): xrf_exafs's synthetic energy scan, imported unchanged, for Fe, Ni, Cu, Zn, Ga and Br K, beams to 600 and to 1000 eV above the edge (k 12.6 and 16.2 /A, the same counts at the common points) and N0 1e3, 1e4, 1e5. Per method, k^2 chi(k)'s noise and bias in 1 /A bins against the truth's own RMS, the method's noise-free floor and the bench's floor; the usable k range is where the noise is below the truth's RMS and the bias below half of it. Also the incident energy where the Compton peak of the excitation scatter crosses the family's Kbeta and Kalpha, and the scatter under the line. --render writes docs/studies/fitbench/design/exafs_range.md, its CSV and figures from a run. The template fit is not run (no per-point blank). Needs the shootout environment; the full study takes about 3 h on 4 workers.

<a id="tools.xrf-pathologies"></a>
### XRF shootout pathologies: the bad fits, and whether a misfit test catches them
<!-- key: tools.xrf-pathologies; controls: actionTool_xrf_pathologies -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_pathologies.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. One spectrum per bad fit from the committed shootout run, redrawn from its seeds: XeRay accurate but with error bars 20 % too small (PX1), XeRay failing at +529 % and +1032 % (PX2), six other methods' failures (PX3), and whether the Poisson misfit of XeRay's fit gives it away (PX4: every scatter failure caught, no neighbouring line). The 'check' part only reproduces the committed scores. Needs the shootout's environment (PyMca5, scikit-beam, xraylarch; #144).

<a id="tools.xrf-real-series"></a>
### XRF shootout on real lines: the private burn series
<!-- key: tools.xrf-real-series; controls: actionTool_xrf_real_series -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_real_series.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. Every shootout method on the 19 private burn series (readout A, 10 keV, a line near 8 keV), each against 20 resampled twins with the series own shape and a known answer, successive-difference pulls and agreement on the sums. Needs the decrypted private bundle (docs/studies/xrf_shootout/README.md, step 2f) and the shootout packages; writes summary values only.

<a id="tools.xrf-replicates"></a>
### XRF shootout: replicates with every method's fit
<!-- key: tools.xrf-replicates; controls: actionTool_xrf_replicates -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_replicates.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. The owner (2026-11-29): pictures of replicates with fits. Three replicates (the committed seeds) of four cases, two synthetic and two real blanks with a synthetic line, each fitted by the reader's default and fixed width, XeRay, PyMca (SNIP 30 and 15), PyXRF and Larch: the counts, the truth, each fit and its line, and the misses in noise units (R1-R4); with --mode series, every library taking its shapes from the series' sum (S1-S4). Needs the shootout's environment (#144).

<a id="tools.xrf-surface-excess"></a>
### XFNTR: the bulk calibration, the surface excess and its detection limit
<!-- key: tools.xrf-surface-excess; controls: actionTool_xrf_surface_excess -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_surface_excess.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. Fitbench design studies (task 3, #276): synthetic XFNTR curves of the surface + bulk model (synthetic.xfntr; Gamma in c x Angstrom) on the shootout's XFNTR series, a bulk-only calibration curve counted 0.25 to 4 x the sample's time and sample curves of known surface excess. Every spectrum is fitted by each method (xrf_tune.run_method); a weighted least squares of the two-term model takes the bulk's scale from the calibration and gives Gamma (bulk fixed or free, the calibration over every point or below the critical edge only). Scored by Gamma's bias and pull, the calibration's share of its variance, and the detection limit at 5 % false alarm on Gamma = 0 curves, for every pairing of calibration and sample methods. --render writes the page and its CSV. The libraries need the shootout environment.

<a id="tools.xrf-tune"></a>
### XRF shootout, tuned: each library's best setting, chosen on a separate draw
<!-- key: tools.xrf-tune; controls: actionTool_xrf_tune -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

Made by xrf-fitbench's engines/xrf_tune.py, a contender of the bench that stayed there when the fit code came to the reader (#648); its committed pages are shown here, not regenerated. The owner (2026-11-26): each library was not optimised enough (#144). Each library gets a small grid of its own settings (XeRay's window and weights, PyMca's peaks and background, PyXRF's SNIP width and weights, Larch's scatter model and series or each spectrum, the reader's options). The best fixed setting per library is picked on a draw the scores never see (seed 20261129), then scored on the committed run's seeds beside the committed methods; with --bench blanks the same on the real blanks with synthetic lines (tuned on five, scored on the five unseen, also with real line shapes and the false signal). Needs the shootout's environment.

<a id="exp.fluo.exafs-box"></a>
### Box (keV) (Fluorescence EXAFS)
<!-- key: exp.fluo.exafs-box; controls: fluoExafsBoxLineEdit -->
*Experiment layout › Fluorescence › Reduce & fit, the EXAFS box (energy scans)*

The energies (keV, lo:hi) the line's counts are summed over at each point. Empty: the line of the edge nearest the scan's start energy ± 0.275 keV (lss_core.exafs.default_box, the batch tool's box); a scan with no edge of the table near its start needs one typed.

<a id="exp.fluo.exafs-level"></a>
### Points left out (Fluorescence EXAFS)
<!-- key: exp.fluo.exafs-level; controls: fluoExafsLevelComboBox -->
*Experiment layout › Fluorescence › Reduce & fit, the EXAFS box (energy scans)*

Which points the monitor rule leaves out of the EXAFS curve (the level of `lss_core.monitordoubt`, `exafs.MONC_LEVELS`). The first item, "Preference (level N)", follows File > Preferences > Monitor doubt (the default, level 1 since 2026-12-15); the others set the level for this series: 0 none leaves nothing out; 1 steps leaves out the empty and beam-off points, a Monc drop the elastic did not follow (a step) and Monc against Monp where the detector confirms it; 2 drifts also leaves out points whose elastic over the monitor drifted over 10 % off its line, and beam changes, glitches and spikes; 3 strict also leaves out every Monc drop and drifts over 5 %. A level picked here cuts the points already judged again: the scans are not read again, and the Doubtful points card below shows what each level leaves out. Choosing a level also puts the bar back at that level's own cut. The recipe saved with the curve names the level, so a remake leaves out the same points.

<a id="exp.fluo.exafs-doubt"></a>
### Doubtful points (Fluorescence EXAFS)
<!-- key: exp.fluo.exafs-doubt; controls: fluoExafsDoubtCard -->
*Experiment layout › Fluorescence › Reduce & fit, the third card of an EXAFS series*

The witness is the elastic scatter over the monitor: at each point the elastic's counts (the beam energy ± 0.15 keV, normalised as the line is) divided by Monc, which should stay on a smooth line while the beam on the sample is steady. A point's drift is its witness off a line through its side of the edge, in per cent (100 times the natural-log value the core keeps); the card draws it against energy, each scan in its colour, kept points filled and points left out at the cut now in force as grey crosses with their reason in the legend. The drift is judged on each side of the edge but not in the edge region, from 20 eV below the edge to 50 eV above it (the grey band, "edge: step test only"), where the elastic over the monitor changes for real: its points have no drift and only the step test judges them. The bar, two lines at plus and minus the cut, is the drift test's threshold: drag either with the mouse. While you drag, only the plots redraw (the curve and this card are cut again at the bar); on release the curve is cut again for good, without reading the scans, saved the way a reduce is saved, and its recipe names `monc_level=` and `drift_cut=`. The bar replaces the level's own drift cut (over 10 % at level 2, over 5 % at level 3). At levels 0 and 1 there is no drift test: the bar is drawn dashed and grey at 10 %, and dragging it turns the drift test on at that cut. The cut is kept between 0.5 % and 100 % (0.005 to 1.0 in natural-log units) and rounded to 0.1 %. Caveat: the cut is one for every scan of the series, and it leaves out whatever drifts past it, a real change of the beam included.

<a id="exp.fluo.exafs-doubt-cut"></a>
### Drift cut (Fluorescence EXAFS)
<!-- key: exp.fluo.exafs-doubt-cut; controls: fluoExafsDoubtCutLabel -->
*Experiment layout › Fluorescence › Reduce & fit, the Doubtful points card*

The drift cut now in force, in per cent: "level N's cut" where the level's own cut applies (10 % at level 2, 5 % at level 3), "dragged" where the bar set it, and "drift test off" at levels 0 and 1 until the bar is dragged.

<a id="exp.fluo.exafs-doubt-reset"></a>
### Reset (Fluorescence EXAFS)
<!-- key: exp.fluo.exafs-doubt-reset; controls: fluoExafsDoubtResetButton -->
*Experiment layout › Fluorescence › Reduce & fit, the Doubtful points card*

Takes the bar back to the level's own cut (`drift_cut` none): the curve is cut again at the level without reading the scans, and the recipe saved no longer names a drift cut. Off until the bar has been dragged.

<a id="exp.fluo.notices"></a>
### What Fit lines said (Fluorescence Reduce & fit)
<!-- key: exp.fluo.notices; controls: fluoNoticesList -->
*Experiment layout › Fluorescence › Reduce & fit, the list under the Fit lines box*

What Fit lines said of this series, in the order said, the words of the main window's Messages pane (lss_core.fitlines): checks of the headers, the detector noise, the Si escape, a fallback, the summary.

<a id="exp.fluo.check-card"></a>
### The fit, checked four ways (Fluorescence)
<!-- key: exp.fluo.check-card; controls: fluoCheckCard, mcaCheckPage0 -->
*Experiment layout › Fluorescence › Reduce & fit, the Fit check tab; Main window › MCA tab › the Fit check sub-tab (its tooltip)*

The fit, checked four ways (#354): (a) the sum of the selected spectra as fitted, log y, the fit windows shaded and the line, its partner, the elastic and their Si escapes marked; (b) one fit with its pulls, (data − model)/σ (pick it with the spin box or by clicking a point in (c); after Fit lines it steps through every fit as they come in); (c) the result, the line's intensity (filled in point by point while Fit lines runs), with XeRay (×) and a window sum minus side bands (+) as independent checks, repeats in their own colours and Qc dotted; (d) the partner line's ratio (Kβ/Kα, Lβ1/Lα) with the tabulated ratio. Drawn only while shown. In the main window, [1 / 2 / 4](#mca.check-panels) shows Fit lines' fit at one or three more points beside it.

<a id="exp.fluo.elements-card"></a>
### Each element at the spectrum picked (Fluorescence)
<!-- key: exp.fluo.elements-card; controls: fluoElementsCard, mcaCheckPage1 -->
*Experiment layout › Fluorescence › Reduce & fit, the Elements tab; Main window › MCA tab › the Elements sub-tab (its tooltip)*

The seven detector elements and the sum at the spectrum picked in the spin box (#570): each one's own spectrum over its fit window with its fit and pulls (the fit kept in memory from Fit lines; none after the file is opened again), its fitted intensity I and dI as text, and its flags in the title (a value or none, the centre offset against the sum's free centre, the fit code's words: absent, at its bound, pulled, not converged; and the summing cost, the reduced χ² excess of the sum minus that of the elements). The sum's panel shows the fit code's free fit of the sum, the one the elements start from. The figure title names the method (the fit code's, lss_core.fitcore.elements). The fits are drawn only over the spectra they were made of (the same SPEC file, scans, elements and values); after Centre, All, other scans or another monitor the panels say 'fit lines again for these spectra' and the page's tooltip says why. Click a panel to open that spectrum in (b) of Fit check. While Fit lines' per-element fits run, (b) shows the element last clicked here (else the one with the most counts) at the newest fitted spectrum (#743). Shown only with the per-element fits on (Fit setup) and a file of several elements.

<a id="exp.fluo.meta-page"></a>
### The page drawn (Fluorescence Element checks)
<!-- key: exp.fluo.meta-page; controls: fluoMetaComboBox, mcaMetaPagePicker0 -->
*Experiment layout › Fluorescence › Reduce & fit, the Element checks tab, the box above the figure; Main window › MCA tab › Element checks sub-tab, the page box*

The page drawn: "Elements against the sum"; "Does the sum lose anything?". Both are along the scan; each item's tooltip says what its page shows.

<a id="exp.fluo.meta-preset"></a>
### Whose fits the pages read (Fluorescence Element checks)
<!-- key: exp.fluo.meta-preset; controls: fluoMetaPresetComboBox, mcaMetaPresetComboBox -->
*Experiment layout › Fluorescence › Reduce & fit, the Element checks tab, under the page box; Main window › MCA tab › Element checks sub-tab, the row of controls*

Whose per-element fits the Element checks pages read: Fit lines' own (the preset Fit lines used), or one of the presets compared on the Compare presets sub-tab (its fit by compare, converted as Fit lines converts its own, with the pile-up correction Fit lines applied, #421, so that it is set against Fit lines' rows like with like). A preset appears here once it was compared on the spectra on show.

<a id="exp.fluo.meta-card"></a>
### Element checks (Fluorescence)
<!-- key: exp.fluo.meta-card; controls: fluoMetaCard, mcaCheckPage2 -->
*Experiment layout › Fluorescence › Reduce & fit, the Element checks tab, the figure; Main window › MCA tab › the Element checks sub-tab (its tooltip)*

Two pages that check the per-element fits against the sum, along the scan, picked in the page box; drawn from what Fit lines kept (no fit is run here), with the method named in the title. "Elements against the sum": each element's centre less the sum's, its FWHM and its reduced χ² (the sum's black). An element whose centre wanders along the scan has its own gain or offset; widths that rise with the count rate are pile-up; an open marker is a point where the fit code's words say a parameter sat at its bound or was pulled (hover over a point for its words). "Does the sum lose anything?": the 7 elements added against the fit code's free fit of the sum, and that free fit against Fit lines' sum, each in its error. Points beyond the ±2 band: the sum loses or gains area against the elements (first trace), or the free fit against Fit lines (second). The summing cost, on the right axis, is what summing costs in fit quality. Drawn only for the spectra the per-element fits were made of; after Centre, All, other scans or another monitor the pages say 'fit lines again for these spectra' and their tooltip says why. Shown only with the per-element fits on (Fit setup) and a file of several elements. The x axis is the MCA tab's; where the energy or Qz chosen does not vary (a series at one energy or one Qz), the pages are drawn against the frame instead, and their axis label says so.

<a id="exp.fluo.meta-sum-loss"></a>
### Does the sum lose anything? (Element checks)
<!-- key: exp.fluo.meta-sum-loss; controls: -->
*Main window › MCA tab › Element checks sub-tab, the page box (the item's tooltip)*

Along the scan, with ±1 and ±2 bands: (the 7 elements' intensities added − the fit code's free fit of the sum) in the free fit's error, and (the free fit − Fit lines' sum) in Fit lines' error; on the right axis the summing cost, the reduced χ² excess of the sum minus that of the elements.

<a id="exp.fluo.meta-vs-sum"></a>
### Elements against the sum (Element checks)
<!-- key: exp.fluo.meta-vs-sum; controls: -->
*Main window › MCA tab › Element checks sub-tab, the page box (the item's tooltip)*

Each detector element against the fit code's free fit of the sum, along the scan: (top) its fitted centre less the sum's, in eV; (middle) its fitted FWHM, the sum's black; (bottom) its reduced χ², the sum's black, log y, with a dotted line at 1. An open marker: the fit code's words for that point say a parameter sat at its bound or was pulled; hover over a point for its words.

<a id="exp.fluo.presets-page"></a>
### The page drawn (Fluorescence Compare presets)
<!-- key: exp.fluo.presets-page; controls: fluoComparePageComboBox, mcaMetaPagePicker1 -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the first box of the row above the figure; Main window › MCA tab › Compare presets sub-tab, the page box*

The page drawn: "D1 One point"; "D2 Along the scan"; "D3 Parameters along the scan"; "D4 Is the extra component warranted?"; "D5 Misfit against counts"; "D6 Shape against rate"; "D7 The scatter held"; "D8 Fit health"; "D9 Summary table". Each item's tooltip says what its page shows.

<a id="exp.fluo.presets-list"></a>
### The presets to compare (Fluorescence Compare presets)
<!-- key: exp.fluo.presets-list; controls: fluoComparePresetsListWidget, mcaComparePresetsListWidget -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the list in the row above the figure; Main window › MCA tab › Compare presets sub-tab, the list*

The presets to compare (tick several; at most 8, one colour each): the built-ins, then your saved presets, and the preset in use as an item of its own when it is edited and not saved. At first: the one in use and built-ins 1, 3 and 5 (Gaussian; Tail; Tail, scatter held). Each item's tooltip says what it is.

<a id="exp.fluo.presets-reference"></a>
### The reference preset (Fluorescence Compare presets)
<!-- key: exp.fluo.presets-reference; controls: fluoCompareReferenceComboBox, mcaCompareReferenceComboBox -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the row above the figure; Main window › MCA tab › Compare presets sub-tab, the reference box*

The reference preset: the one the others are measured against (D1, D2, D4, D9; every such axis names it). At first the preset in use. compare replaces a reference that fails with the first preset that gave a fit, and says so.

<a id="exp.fluo.presets-compare"></a>
### Compare (Fluorescence Compare presets)
<!-- key: exp.fluo.presets-compare; controls: fluoComparePushButton, mcaComparePushButton -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the row above the figure; Main window › MCA tab › Compare presets sub-tab, the row of controls*

Compare the presets ticked on the spectra Fit lines fitted, with the fit code's compare in a worker process, the page's status line saying when it lands; while it runs this button reads "Stop comparing", which keeps the presets finished. Fit lines' results are not changed, and nothing is saved. In the main window the progress is in the status bar (the experiment layout has no progress bar), and "To workbook" ([To workbook](#mca.compare-export)) saves D9's table.

Off, the tooltip says why ("now:" and the reason). Fit lines first, on a file of several elements with the per-element fits on (the Preferences' in the main window, "Per element" in the experiment layout): the presets are compared on the spectra Fit lines fitted, over its window. The per-element fits need not have finished: compare fits each preset's elements itself, so Compare may start after a Stop during them. The reason is one of: no Fit lines of the spectra on show (a range typed); no per-element spectra ("Per element" off, or a file of one element). Off too until 1 to 8 presets are ticked in the list (the tooltip then says "Tick 1 to 8 presets in the list to compare them (one colour each)."). While it runs the tooltip reads "Stop comparing: the presets finished are kept and drawn; the rest are listed as stopped." Were the fit code's compare missing (a broken install), the tooltip would say "Off: this tab waits for the fit code's presets.compare (lss_core.fitcore.presets)", and the reason the module did not import.

<a id="exp.fluo.presets-card"></a>
### Compare presets (Fluorescence)
<!-- key: exp.fluo.presets-card; controls: mcaCheckPage3 -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the figure; Main window › MCA tab › the Compare presets sub-tab (its tooltip)*

Nine pages that compare the presets picked in the list on the spectra Fit lines fitted, each preset in one colour on every page, picked in the page box (D1 to D9; each item's tooltip says what its page shows). "Compare" fits each preset's per-element fit with the fit code's compare (lss_core.fitcore.presets.compare) in a worker process, on the spectra, elements, dead-time factors and beam energies Fit lines used, so a preset gives the numbers Fit lines would give with it, before the pile-up correction; Stop keeps the presets finished. Only the per-element fit is compared: two presets that differ only in the sum fit's width or noise compare equal. Diagnostics: kept in memory only, and Fit lines' numbers are unchanged; nothing of the comparison is saved (Save saves the fit). Caveats: the tail shape's stated errors are too large and its centre is the core's, so compare areas, not centres; the scatter held needs the points' beam energies, and points below the edge; the other lines in the scatter's sizing window are the line's family's fixed list; the seven-element detector's count-rate laws ship (rung 5), but no input count rates reach the fit from the window yet, so no preset uses one; at high rate the line moves by more than its errors whatever the preset (#631, the issue on the line's rate blur and live-time correction). Drawn only for the spectra compared; after other scans, elements or values the pages say 'compare again for these spectra' and their tooltip says why. Compare needs "Per element" ticked and a file of several elements. compare is synced since 2026-12-14; were it missing (a broken install), the pages would say only "waits for fitcore's compare" and the button would be off: this tab waits for the fit code's presets.compare (lss_core.fitcore.presets).

In the main window the sub-tab's tooltip said, in place of the words about saving ("nothing of the comparison is saved (Save saves the fit)"): "To workbook" saves D9's table; and, in place of the words about when the tab is shown ("Compare needs Per element ticked and a file of several elements"): shown only with the per-element fits on (Fit setup) and a file of several elements. The tab's own tooltip names its entry; so do the page box, the list, the reference box and the buttons of the row.

<a id="mca.compare-d1-one-point"></a>
### D1 One point (Compare presets)
<!-- key: mca.compare-d1-one-point; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

The point picked in the spin box: the data as compare fitted them (escape stripped where a preset stripped it), log y, with every preset's model in its colour, and the reference preset's parts: the core, tail, step, background and the held scatter. The held scatter is drawn as one curve (elastic and Compton together): compare does not split elastic and Compton yet, and gives their sizes on D3. Under it, one panel per preset of its Pearson residuals (data − model)/√model with a ±1 band, titled with χ²/dof and its noise band 1 ± √(2/dof), the lag-1 correlation of the residuals (0 ± 1/√n), the runs test's z (0 ± 1), the area against the reference's (%) and its stated error (%). A preset outside its bands misfits this spectrum. The tail shape's stated errors run too large (the study of #565, the scatter peaks in real EXAFS scans), and its centre and height are the core's: compare areas, not centres.

<a id="mca.compare-d2-along-the-scan"></a>
### D2 Along the scan (Compare presets)
<!-- key: mca.compare-d2-along-the-scan; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

Per preset, along the scan (energy, Qz or frame, as the MCA tab's x): its area (compare's combined area of the elements) with its error; its area against the reference preset's, in % and in the reference's errors (bands at ±1 and ±2); its area over its own median along the scan (%), what a normalised EXAFS scan sees (a constant offset taken out); its χ²/dof, log y, dotted at 1. An open marker: a parameter of that fit sat at its bound; hover over a point for compare's words. The tail shape's stated errors run too large (the study of #565, the scatter peaks in real EXAFS scans), and its centre and height are the core's: compare areas, not centres. At high rate the line moves by more than its errors whatever the preset (#631, the issue on the line's rate blur and the live-time correction).

<a id="mca.compare-d3-parameters"></a>
### D3 Parameters along the scan (Compare presets)
<!-- key: mca.compare-d3-parameters; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

Per preset, along the scan, the parameters compare gives: the centre and FWHM (keV), the tail's share and length, the step, the background at the line's centre, the scatter's elastic and Compton sizes and its shift. A preset without a part draws nothing there. An open marker: the parameter sat at a bound (where no such feature is in the spectrum it often does: it is then not measured); hover for compare's words. The tail shape's stated errors run too large (the study of #565, the scatter peaks in real EXAFS scans), and its centre and height are the core's: compare areas, not centres.

<a id="mca.compare-d4-warranted"></a>
### D4 Is the extra component warranted? (Compare presets)
<!-- key: mca.compare-d4-warranted; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

Per point, the deviance of each preset less the reference's (top) and the difference in fitted parameters (bottom), compare's, the elements added: the deviance is what compare's test between two presets uses. A dashed line in a preset's colour, drawn only where compare says the two are nested (one's model is the other's with parameters fixed), is where compare's own test of the pair crosses its 95 % point at each point: its quasi-likelihood F test, F⁻¹(95 %; k, dof) · k · χ²/dof of the larger model (k the extra fitted parameters, the elements added), which allows for the scatter beyond Poisson both models share (real scans' χ²/dof runs 1.2 to 4, and a plain χ² line would call nearly every term warranted). A point beyond the line is one where compare's p is below 5 %: the extra parameters are warranted there; the legend entry ("F test 95 %") gives compare's median p over the points. Caveats: a held component (the scatter, a held shape) adds no fitted parameter, so a preset that differs there is not nested and gets no line; where a component bounded at 0 is freed (the step, the tail's share) the F reference overstates p, so the test errs toward the simpler model (fitcore.compare's docs); at 5 % about one point in 20 crosses by chance. NaN where a preset was fitted to other channels than the reference (another window or escape strip).

<a id="mca.compare-d5-misfit-counts"></a>
### D5 Misfit against counts (Compare presets)
<!-- key: mca.compare-d5-misfit-counts; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

For every point and preset, χ²/dof and the lag-1 correlation of the residuals against the line's top in counts (the top of the preset's model), log x. The grey bands are the noise of a fit that is right: 1 ± √(2/dof) and 0 ± 1/√n, with the median dof and channels. A preset that misfits only at high counts has the wrong shape, hidden by the noise at low counts. Hover over a point for compare's words.

<a id="mca.compare-d6-shape-rate"></a>
### D6 Shape against rate (Compare presets)
<!-- key: mca.compare-d6-shape-rate; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

The tail's share and length of each preset that has a tail, against the summed rate of the elements fitted (Mcps: the counts per second of preset time of the elements in use, dead time taken out). A shape that grows with the rate is pile-up or the detector's response, not the sample. An open marker: the parameter sat at a bound. No rate law's curve is drawn. The seven-element detector's two count-rate laws ship with the code (xrf-fitbench #60, the change that ships them, synced with the compare; built-in "Tail, scatter held with the rate blur" names the one fitted below the edge), but no input count rates reach the per-element fit from the window or the layout yet, so no preset uses its law in the reader: the rate blur is left out, the scatter held without it, and the words say so. A law is the scatter peak's blur at a rate, not a curve of the tail drawn here (#632, the ladder of line models, has the caveats). Hover over a point for compare's words.

<a id="mca.compare-d7-scatter-held"></a>
### D7 The scatter held (Compare presets)
<!-- key: mca.compare-d7-scatter-held; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

For the presets that hold the scatter peak under the line: (left, top) the source compare sized the scatter's shape on (the sum of the points below the edge, or the series' own sum above the line), in compare's words, with the shape fit's deviance per degree of freedom and its own words; compare keeps the shape's parameters but not the source sum, so the sum, the shape fit over it and its residuals are not drawn, and the panel says so (where compare held no scatter on the scan at all, it says that, and the messages say why); (right) at the point picked, the fit window's data with each preset's held scatter (dashed, elastic and Compton together) and model. Compare does not give the scatter's sizing window itself, nor the other lines fitted beside it there, yet, so the fit window stands in for it. Along the scan: the sizing fit's deviance per degree of freedom and the fitted shift. The scatter held needs the points' beam energies and points below the edge (or the series' own sum above the line is used); the other lines in the sizing window are the fixed list of the line's family: name the family, or a missing line is read as scatter.

<a id="mca.compare-d8-fit-health"></a>
### D8 Fit health (Compare presets)
<!-- key: mca.compare-d8-fit-health; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

One row per preset, over the points compared: the points with a parameter at a bound, the points whose fit did not converge, the points with an area but no area error (compare could not state it: a singular or ill-conditioned fit), the points pulled toward the sum's centre or width, the seconds the preset took, and why it failed (or "stopped" when Stop came first). A preset with many bounds or missing errors fits more than the data hold.

<a id="mca.compare-d9-summary"></a>
### D9 Summary table (Compare presets)
<!-- key: mca.compare-d9-summary; controls: -->
*Experiment layout › Fluorescence › Reduce & fit, the Compare presets tab, the page box (the item's tooltip); Main window › MCA tab › Compare presets sub-tab, the page box (the item's tooltip)*

One row per preset: the medians over the points of its area against the reference's (%), its χ²/dof, |lag-1| and runs z; the points at a bound; the seconds; compare's QAIC and its advice. compare ranks only presets fitted to the same counts as the reference, by QAIC on the deviance (dev/c + 2k, c the smallest χ²/dof and at least 1; held shapes counted once per element); a preset with fewer parameters within 2 of the lowest wins. The advice is not applied: Fit lines keeps the preset in use. In the main window "To workbook" saves this table; the experiment layout saves none of it.

<a id="mca.compare-export"></a>
### To workbook (MCA Compare presets)
<!-- key: mca.compare-export; controls: mcaCompareExportPushButton -->
*Main window › MCA tab › Compare presets sub-tab, the row of controls*

Save D9's summary table into the workbook: one result of kind "preset compare", label "Compare", a row per preset (the medians, the bounds, the time), the presets in full, the reference and compare's advice in its settings. The workbook keeps its seven sheets: filter Saved or Data by the kind or the label to see it. The button is on while a comparison of the spectra on show is kept; the Compare presets sub-tab is described under [Compare presets](#exp.fluo.presets-card).

<a id="mca.compare-point"></a>
### Point picked (MCA Compare presets)
<!-- key: mca.compare-point; controls: mcaCheckSpectrumSpinBox3 -->
*Main window › MCA tab › Compare presets sub-tab, the row of controls*

The point shown on D1 and D7, counted in the order of the selection (the spectra Fit lines fitted). The pick is shared with the Fit check's spectrum box.

## 10. Burn tests, dynamics and dose
<!-- section: 10; manual: 09_burn_tests.md -->

<a id="tools.burn-faint"></a>
### A burn's faint frame: is the stretched reading honest? (#448)
<!-- key: tools.burn-faint; controls: actionTool_burn_faint -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

Synthetic Poisson frames (40 points, a peak of FWHM 6 points, the shape known, normalised as a real frame is) at backgrounds of 1-100 counts a point and peaks of 0-1000 counts, with and without a real stretch: what the stretched reading reads and how often I ± σ holds the truth, before #448's fix (weights from the observed counts, w and δ always free) and after (model weights on frames of few counts, w and δ held where the peak is below 3 σ).

<a id="tools.burn-shoulder-study"></a>
### A peak on a shoulder: which burn estimator reads the truth? (P44)
<!-- key: tools.burn-shoulder-study; controls: actionTool_burn_shoulder_study -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

Synthetic GID burns with a known truth (fade, broadening, shift, a growing or fading shoulder, an NX 15-like broadening fade) on four shoulder shapes and at fewer counts: the bias, pulls, coverage and verdicts of the template, the legacy moments and the two split estimators (the shoulder held unstretched), and NX school burns 14 and 15 under every estimator: figures S1-S5.

<a id="tools.reciprocity-study"></a>
### Beam damage or the sample by itself? The dose-or-time test (F76)
<!-- key: tools.reciprocity-study; controls: actionTool_reciprocity_study -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

Synthetic burns at several fluxes with a known law (the dose, time, a dose-rate effect, a mixture, no change) and strip-to-strip scatter: how often lss_core.reciprocity calls each truth right, beta's pulls, and NX school burns 14 and 15: figures R1-R5.

<a id="tools.patch-demo-burn-survey"></a>
### Burn estimators: survey over replicates
<!-- key: tools.patch-demo-burn-survey; controls: actionTool_patch_demo_burn_survey -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

Every burn estimator over many noise replicates of a synthetic burn: the change it reads against the truth (bias, scatter) and how often it calls a quantity stable.

<a id="prefs.burn-legacy-tab"></a>
### Burn test: show the Legacy tab
<!-- key: prefs.burn-legacy-tab; controls: prefBurnLegacyCheckBox -->
*Preferences › Reduction options*

Off (default): the burn dialog shows its Trends tab only. On: also its Legacy tab, the original plots (owner, 2026-11-23, Q-BURN-4). The REF button and the GID list still open it.

<a id="tools.burn-figures"></a>
### Burn trends of NX scans 14 and 15
<!-- key: tools.burn-figures; controls: actionTool_burn_figures -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

Burn tests over time as the Trends tab draws them (every model, the confident 5 % time) for the template and legacy moments estimators, and the three estimators compared.

<a id="tools.burn-dose-figure"></a>
### Burns against dose: damage or a changing sample?
<!-- key: tools.burn-dose-figure; controls: actionTool_burn_dose_figure -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

NX burn scans 14 and 15 (absorbers 12 and 8) against clock time and against dose (Σ Monc × foil transmission): a beam-driven change coincides against dose, a sample changing by itself against time.

<a id="tools.reciprocity-real"></a>
### Dose or time on C54's 19 real burn series, and the strip scatter (F76)
<!-- key: tools.reciprocity-real; controls: actionTool_reciprocity_real -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

lss_core.reciprocity on the public, anonymised rates of the real reflectivity burns (C54): the strip scatter from the six repeated absorbers (additive and relative, REML), each series' verdict and beta under counting errors, tau and rho beside C54's, and how many strips per flux would decide at that rho: figure R6.

<a id="prefs.worker-processes"></a>
### Fits on worker processes
<!-- key: prefs.worker-processes; controls: prefWorkerProcessesCheckBox; also: 4 -->
*Preferences › Reduction options*

On (default, #424): many small fits run on worker processes that start in the background when the program opens: the burn test's frames, and the 100 replicates of the σ_Q bootstrap that the reflectivity export's covariance and its error budget make (#411). Several at once (each fit runs in Python, so threads cannot share them out; on 4 warm processes such fits ran 3.8x faster). The numbers are the same, bit for bit, and come back in order, so the burn's plots fill in as before. Each process holds its own numpy and scipy, about 60-100 MB. How many: the CPUs less one, at most 4; the variable LSS_READER_PROCESSES sets another number (0: none). Off: these fits run one by one in the window's own process and the worker processes are stopped.

<a id="tools.burn-shoulder-walkthrough"></a>
### Walkthrough: a GID burn from the frames to the verdict, split or not (P44, ELI5)
<!-- key: tools.burn-shoulder-walkthrough; controls: actionTool_burn_shoulder_walkthrough -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

The whole chain on NX school burn 15, for the owner's standing order (2026-11-25): a raw frame and its line cut, the mean frame split into a shoulder and a peak, one frame fitted by the template and by the split with residuals, the per-frame intensity and width with their lines, the verdicts by AICc, and the calibration of the intervals on 60 synthetic burns: figures BW1-BW6.

<a id="tools.reciprocity-walkthrough"></a>
### Walkthrough: from the frames to the dose-or-time verdict (F76, ELI5)
<!-- key: tools.reciprocity-walkthrough; controls: actionTool_reciprocity_walkthrough -->
*Tools menu › Burn tests (its page: docs/TOOLS.md)*

The whole chain on public data, for the owner's standing order (2026-11-25): an NX school frame and its line cut, one position per frame, the straight-line drift with its residuals, the rates against flux with chi2(beta), C54's strip scatter by REML, one real series under three error models, and the calibration of the intervals: figures W1-W6.

<a id="tools.dynamics-survey"></a>
### Interleaved GID/MCA runs: shape, MCA timing and dynamics (hand-off 11)
<!-- key: tools.dynamics-survey; controls: actionTool_dynamics_survey -->
*Tools menu › Fluorescence (MCA) (its page: docs/TOOLS.md)*

Finds the runs where GID scans and MCA scans alternate (F115), and writes their shape, when an MCA block's #D is written (start or end of counting), and a summary of each run's dynamics (lss_core.dynamics: changes of the GID peaks and the fluorescence line), all with anonymous labels and a key. By default it surveys the synthetic run, whose truth is known. On private files it is a private tool: nothing it writes is published (owner, 2026-11-28; hand-off 11).

<a id="tools.xr-burns"></a>
### Real reflectivity burns: trends, dose or time (private data)
<!-- key: tools.xr-burns; controls: actionTool_xr_burns -->
*Tools menu › Made elsewhere (its page: docs/TOOLS.md)*

The reader's burn test on 78 real reflectivity burns (DATA_NEEDS row 11, F76, F77): the drift rate against flux and the dose-or-time verdicts per series. Made by the non-cloud agent's private generator (sample_data/private/xr/); not regenerable here; the numbers are the CSVs beside them. The frame-by-frame curves (B1) are private (owner, 2026-11-25).

<a id="burn.auto-peak"></a>
### Auto peak (Burn test)
<!-- key: burn.auto-peak; controls: burnAutoPeakCheckBox; also: 5 -->
*Burn test › Trends tab*

GID: the strongest peak of the mean of the frames, 3 FWHM either side, inside the lit columns. Off: the Qxy range typed below.

<a id="burn.axis"></a>
### Axis (Burn test)
<!-- key: burn.axis; controls: burnAxisComboBox -->
*Burn test › Trends tab, the row of the dose*

What the trends are fitted against: time (default), or the dose received since the first frame began, at the middle of each frame (F98, lss_core.dose; the change limit is then a dose). The dose is worked out either way, for the Dose or time tab.

<a id="burn.beam-height"></a>
### Beam height (Burn test)
<!-- key: burn.beam-height; controls: burnBeamHeightLineEdit -->
*Burn test › Trends tab, the row of the dose, right of Beam (mm)*

The beam's height at the sample (mm). Empty: from the sample-height scans nearest the burn with its S1 gap (exp.beam_height), shown greyed; type to override. Once a burn is on show, the tooltip adds the height found near its scan, with its source and uncertainty.

<a id="burn.beam-width"></a>
### Beam width (Burn test)
<!-- key: burn.beam-width; controls: burnBeamWidthLineEdit -->
*Burn test › Trends tab, the row of the dose, under Beam (mm)*

The beam's width at the sample (mm), for the dose per mm² of footprint. Empty: from the S1 horizontal slit scans of the file when one is accepted, else the owner's 1 mm (exp.beam_width; F109), shown greyed; type to override. Once a burn is on show, the tooltip adds the width now in use and where it came from.

<a id="burn.compare-plot"></a>
### Models and residuals plot (Burn test, Compare models)
<!-- key: burn.compare-plot -->
*Burn test › Compare models tab, the plot above the table (the plot has no name of its own)*

Left: the data (black, with errors) and every model fitted, one colour and line style per model, the same in every row (dotted constant, dashed linear, dash-dot exponential, solid double exponential); the legend gives each model's support. The model used for the limit is thick. Right: each model's residuals, (data − model) / error; the grey band is ±1. Scatter about 0 is a good fit, a wave or a trend is a model that misses. Each residual panel is scaled to the plausible models and the one in use; a model far off that scale is named at the bottom left.

<a id="burn.compare-summary"></a>
### How much the choice of model matters (Burn test, Compare models)
<!-- key: burn.compare-summary; controls: burnCompareSummaryLabel -->
*Burn test › Compare models tab, the line above the plot*

How much the choice of model matters, per quantity: the change times of the plausible models (Akaike support ≥ 5 %, time constant not at its noise-sized bound), from the shortest to the longest. Close together: any of them will do. Far apart: look at the residuals on the right, where a model that misses shows a pattern rather than scatter.

<a id="burn.compare-table"></a>
### Models table (Burn test, Compare models)
<!-- key: burn.compare-table; controls: burnCompareTable -->
*Burn test › Compare models tab, under the plot*

Every model of every quantity, side by side. Support: the Akaike weight, each model's share of the evidence (they add to 100 % per quantity). Change time: when that model reaches the change threshold, at the confidence the Trends tab uses. The limit uses the best-supported model by default; double-click a row to use that model for its quantity instead, and again to go back.

<a id="burn.dose-summary"></a>
### Dose (Burn test summary)
<!-- key: burn.dose-summary; controls: burnDoseSummaryLabel -->
*Burn test › Trends tab, the row of the dose, at its right end*

The dose of the burn on show (lss_core.dose.dose_summary, F109): the peak, at the beam's centre, and the average over the area that receives most of it, with the most exposed 10 % of that area against the rest (owner, 2026-11-25: show both). The trends use the peak. With a burn on show, the tooltip adds the summary's full text and its notes, or why the dose is not known.

<a id="burn.dose-unit"></a>
### Dose in (Burn test)
<!-- key: burn.dose-unit; controls: burnDoseUnitComboBox -->
*Burn test › Trends tab, the row of the dose*

The dose in photons at the Monc chamber's exit (5 uA/V; the absorbers taken out), or in monitor counts. Photons need the chamber's gain: when it is not known, monitor counts are used and the result says so.

<a id="burn.errors"></a>
### Errors (Burn test)
<!-- key: burn.errors; controls: burnErrorsComboBox -->
*Burn test › Trends tab*

What sets the size of the error bars in the trend fits. scatter: the frames' errors only as relative weights, scaled to the frames' scatter about the most general model (a relative change is what matters). counting: the errors as computed (QAICc when the scatter exceeds them). auto (default): scatter for GID, counting for reflectivity.

<a id="burn.estimator"></a>
### Estimator (Burn test)
<!-- key: burn.estimator; controls: burnEstimatorComboBox; also: 5 -->
*Burn test › Trends tab*

GID: how each frame's peak is measured, in the peak window (constrained as the legacy test needed). Shoulder separated (the default since 2026-11-28, the owner; script name 'separated'): a broad shoulder under the peak is fitted apart and the peak measured alone; with no shoulder found it is the next reading. The other of these two is measured too and reported beside it (the summary says where the verdicts differ). Shoulder stretched with the peak ("template" until 2026-11-27, script name 'stretched'): the mean of the frames, less the legacy straight background, is the peak's shape; each frame is fitted as that shape scaled, shifted and stretched, i.e. measured relative to the others. A broad shoulder under the peak is stretched with it, so a broadening peak can hide a fade (P44). moments (legacy arithmetic): straight line through the window's first and last three points removed, then sum, centroid, r.m.s. width; a steady shoulder under the peak dilutes its shift (synthetic: 0.004 read as 0.0023). fit: one peak of the line-cut Fit options' shape (a Gaussian does not describe a pinhole frame's peak).

<a id="burn.export"></a>
### Export (Burn test)
<!-- key: burn.export; controls: burnExportPushButton -->
*Burn test › Trends tab*

Write the burn test on show as text files (F95, owner Q-UI-B9: Export writes text files, Save the workbook): <name>_burn.txt, the values over time (and dose) with their errors, and <name>_burn_trends.txt, every model's fit (chi2/dof, AICc, weight, parameters, the change time).

<a id="burn.fast-mode"></a>
### Fast mode (Burn test)
<!-- key: burn.fast-mode; controls: burnFastModeCheckBox -->
*Burn test › Trends tab, the row of the dose*

The shutter stays open between frames (fast mode): the dose counts the wall time, not only the exposures. Off (default): the shutter closes between frames (owner, 2026-11-24). The file does not say which (OQ-4).

<a id="burn.fit-constant"></a>
### constant (Burn test model)
<!-- key: burn.fit-constant; controls: burnConstantCheckBox -->
*Burn test › Trends tab, the row of models*

Fit constant. c: no change (the average). Models are compared by AICc (Akaike's criterion for small samples; QAICc when the scatter exceeds the errors); the lowest wins, and a difference below 2 means the data cannot tell them apart (Burnham & Anderson 2002).

<a id="burn.fit-double-exponential"></a>
### double exp. (Burn test model)
<!-- key: burn.fit-double-exponential; controls: burnDoubleExponentialCheckBox -->
*Burn test › Trends tab, the row of models*

Fit double exponential. a1·exp(k1·t) + a2·exp(k2·t): a fast and a slow change. Models are compared by AICc (Akaike's criterion for small samples; QAICc when the scatter exceeds the errors); the lowest wins, and a difference below 2 means the data cannot tell them apart (Burnham & Anderson 2002).

<a id="burn.fit-exponential"></a>
### exponential (Burn test model)
<!-- key: burn.fit-exponential; controls: burnExponentialCheckBox -->
*Burn test › Trends tab, the row of models*

Fit exponential. a·exp(k·t): a decay (k < 0) or growth with a time constant τ = −1/k. Models are compared by AICc (Akaike's criterion for small samples; QAICc when the scatter exceeds the errors); the lowest wins, and a difference below 2 means the data cannot tell them apart (Burnham & Anderson 2002).

<a id="burn.fit-linear"></a>
### linear (Burn test model)
<!-- key: burn.fit-linear; controls: burnLinearCheckBox -->
*Burn test › Trends tab, the row of models*

Fit linear. c + s·t: a steady drift. Models are compared by AICc (Akaike's criterion for small samples; QAICc when the scatter exceeds the errors); the lowest wins, and a difference below 2 means the data cannot tell them apart (Burnham & Anderson 2002).

<a id="burn.plot-tab-burn-test"></a>
### Burn test (main window tab)
<!-- key: burn.plot-tab-burn-test; controls: -->
*Main window › the Burn test tab (its tooltip)*

The burn test: every frame measured (the points appear as each frame is fitted), the trends over time or dose with their models, the frames' fits one by one, dose or time across burns, and the models compared (#302)

<a id="burn.plot-tab-gid"></a>
### GID (main window tab)
<!-- key: burn.plot-tab-gid; controls: -->
*Main window › the GID tab (its tooltip)*

A static-angle GID scan (a GID burn test): its first and last frames, the band of Qz summed into each line cut, and the fits the burn test makes of those cuts; the band is set here. Opens by itself when such frames are selected (#302)

<a id="burn.position-limit"></a>
### Position in limit (Burn test)
<!-- key: burn.position-limit; controls: burnPositionLimitCheckBox; also: 5 -->
*Burn test › Trends tab*

GID: let the position's change (in % of the FWHM) set the limit too. Off (default): the limit is the shortest 5 % time of intensity and width; whether a position change matters is your judgment (owner, 2026-11-21), so it is shown but not counted.

<a id="burn.rows"></a>
### Detector rows (Burn test)
<!-- key: burn.rows; controls: burnRowsLineEdit; also: 5 -->
*Burn test › Trends tab, right of Rows from frame*

GID: the detector rows summed, first:last (both included). With "Rows from frame" on, the rows found are shown here after Analyse; off, type them and press Enter. Empty: all rows.

<a id="burn.rows-auto"></a>
### Rows from frame (Burn test)
<!-- key: burn.rows-auto; controls: burnRowsAutoCheckBox; also: 5 -->
*Burn test › Trends tab*

GID: the detector rows summed are those where the mean of the frames has its signal (owner, 2026-11-23, Q-BURN-6): the strongest peak's columns, then the run of rows where their profile stays above 10 % of its maximum, 2 rows either side (lss_core.burn.signal_rows); all rows when no peak stands out. On NX scans 14 and 15: rows 46-486 (the shadow below the horizon left out). Off: the rows typed beside it; empty, all rows (as before 2026-11-24).

<a id="burn.save"></a>
### Save (Burn test)
<!-- key: burn.save; controls: burnSavePushButton -->
*Burn test › Trends tab*

Save the values over time and the trend table (every model: chi2/dof, AICc, weight, parameters; the change time) into this SPEC file's workbook (Data and Trends sheets).

<a id="burn.scatter"></a>
### Scatter against counting (Burn test)
<!-- key: burn.scatter; controls: burnScatterQuantityComboBox, burnScatterPlotWidget -->
*Burn test › Trends tab, the panel under the trends and its "Scatter of" choice*

How much the frames change compared with their counting uncertainty (#716, the owner's request of 2026-12-16: "the residuals of every 6-point linear fit plotted, with the counting uncertainty as an error bar on each point"). A straight line is fitted, weighted by the counting errors, through every 6 consecutive frames in time order, sliding by one frame (the owner's choice), so each frame is in up to 6 lines and has a residual from each (frame − that line). Short lines follow slow trends; what is left is the frame-to-frame scatter. Each residual is drawn at its frame's time, the residuals of one frame side by side in the order of their windows and coloured by window, each with the frame's counting σ as its error bar, and a zero line.

The legend gives the pooled χ²/dof over all the lines (Σχ² / Σ(m − 2), two parameters per line) and its 95 % range for counting alone. Overlapping windows make the lines' χ² correlated, so that range comes from the exact law of the sum, which is wider than the plain χ² law. Near 1, inside the range: the frames scatter as counting predicts. Above it: extra scatter, given as a factor (√ of the ratio: how many times the counting error would have to be larger). The panel shows the quantity chosen under "Scatter of", which is kept between sessions. The time axis is the trends' clock or exposure time, even when the trends are fitted against dose.

A residual scatters less than its frame does, by √(1 − h) for the frame's leverage h in its line (`sigma_residual` in `lss_core.trends.block_residuals`). The error bar shows the counting σ, as the owner asked; the χ² sum already allows for the two fitted parameters. On the public NX school GID burn (scan 14, 21 frames, the default options) the FWHM scatters ×1.81 its counting error (χ²/dof 3.29, against 0.41–1.88 for counting alone) and the intensity ×1.12 (χ²/dof 1.26, inside the range).

<a id="burn.strip-scatter"></a>
### Strip scatter (Burn test, Dose or time)
<!-- key: burn.strip-scatter; controls: burnStripSpinBox -->
*Burn test › Dose or time tab*

Strip scatter ρ: how much the rate differs between two strips of one sample at one flux, beyond counting, as a fraction of the rate (lss_core.reciprocity, strip_relative). 0 (default): counting errors only. The study (docs/studies/reciprocity, C58): ignoring a real 20 % scatter drops the dose calls to 12 %; as ρ it restores 96 %. On real reflectivity burns (19 series, six repeat groups) ρ is about 1.13 (0.88-1.50): strips differ by about their own rate, so with ρ 0 a verdict on real data is overconfident, and even at ρ about 1 single verdicts are (the 95 % interval covers about 0.87). The default stays 0 until the owner decides (rule 12; asked through questor).

<a id="burn.tab-compare-models"></a>
### Compare models (Burn test tab)
<!-- key: burn.tab-compare-models; controls: -->
*Burn test › the Compare models tab (its tooltip)*

Every model fitted to each quantity side by side: the curves, their residuals, support, chi2/dof and the change time each gives, and how far apart the plausible ones are. The best supported is used unless you double-click another (#219).

<a id="burn.tab-dose-or-time"></a>
### Dose or time (Burn test tab)
<!-- key: burn.tab-dose-or-time; controls: -->
*Burn test › the Dose or time tab (its tooltip)*

Several burns of one kind of sample at different absorbers: does the change follow the dose (beam damage) or the clock (the sample changing by itself)? F76; lss_core.reciprocity

<a id="burn.tab-frame-fits"></a>
### Frame fits (Burn test tab)
<!-- key: burn.tab-frame-fits; controls: -->
*Burn test › the Frame fits tab (its tooltip)*

Each frame's line cut (the detector rows summed, in Qxy) and the fit the burn test made of it: the peak, the shoulder and the straight background, the window fitted shaded; its intensity, position and FWHM beside. The trends are made of these values

<a id="burn.tab-legacy"></a>
### Legacy (Burn test tab)
<!-- key: burn.tab-legacy; controls: -->
*Burn test › the Legacy tab (its tooltip)*

The program's original burn plots (REF button, GID list): raw counts against count time × frame (P30), one quantity at a time, an exponential for the intensity only.

<a id="burn.threshold"></a>
### Change (Burn test threshold)
<!-- key: burn.threshold; controls: burnThresholdSpinBox -->
*Burn test › Trends tab*

The change that matters: the time until intensity or width changes by this fraction (the position: by this fraction of the peak's FWHM). Given as a 95 % confident lower bound (parameters drawn from the fit's covariance), from the best model that can change.

<a id="burn.time"></a>
### Time (Burn test)
<!-- key: burn.time; controls: burnTimeComboBox, gisaxsDynamicsTimeComboBox, gixosDynamicsTimeComboBox -->
*Burn test › Trends tab; also Experiment layout › GISAXS and GIXOS & diffuse › Dynamics & burn, Track, Time*

Time axis, from the start of the first frame's exposure, at the middle of each frame. clock (default; owner: the shutter closes between exposures, wall time is better): measured start times (Tstart, or Epoch steps in older files); a scan without them falls back to exposure and says so. exposure: the counting time accumulated.

In the Experiment layout (GISAXS and GIXOS & diffuse › Dynamics & burn, Track), Clock: the wall time at the middle of each frame, from the scans' point times (or each scan's #D and the counts before), in seconds since the first frame began. Exposure: the counting time accumulated over the frames, at the middle of each, as the burn test's. Where the clock cannot be read, the counting time is used, and the notes say so.

<a id="burn.verdict-quantity"></a>
### Compare (Burn test, Dose or time)
<!-- key: burn.verdict-quantity; controls: burnVerdictQuantityComboBox -->
*Burn test › Dose or time tab*

The quantity whose drift rate is compared: intensity (reflectivity and GID), or the GID peak's width or position. A rate is the slope of ln y (of y for the position).

<a id="dynamics.all-cuts"></a>
### All cuts (Dynamics)
<!-- key: dynamics.all-cuts; controls: dynamicsAllCutsCheckBox -->
*Main window › Dynamics tab, top row*

Show every frame's line cut. Unticked: the frames selected in the list below the cuts, which starts with 5 spread across the run (owner, 2026-11-28).

<a id="dynamics.axis"></a>
### x (Dynamics axis)
<!-- key: dynamics.axis; controls: dynamicsAxisComboBox -->
*Main window › Dynamics tab, top row*

The shared axis. Clock: minutes since the first exposure began, at the middle of each exposure (GID frames from their point times; MCA spectra from their block's #D, written after counting, owner 2026-11-28). Dose: received since the run began, every GID frame and MCA spectrum counted in time order (lss_core.dose; photons when the Monc gain and energy are known, else Monc counts). An MCA scan, whose header has none, uses the wavelength, gain and motors of the GID scan before it.

<a id="dynamics.cuts"></a>
### Line cuts plot (Dynamics)
<!-- key: dynamics.cuts -->
*Main window › Dynamics tab, the plot at the left (the plot has no name of its own)*

GID line cuts: each frame's horizontal profile against Qxy, summed over the run's signal rows, per Monc. The colour follows time (dark: early, light: late).

<a id="dynamics.export"></a>
### Export (Dynamics)
<!-- key: dynamics.export; controls: dynamicsExportPushButton -->
*Main window › Dynamics tab, top row*

Write <name>_dynamics.txt: one row per exposure in time order. GID frames carry each peak's area, height, centre, d-spacing, FWHM and coherence length with their errors; MCA spectra carry the line's area (the reader's fit and XeRay's) with errors. Times, the dose and the notes go in the header.

<a id="dynamics.frames"></a>
### Frame list (Dynamics)
<!-- key: dynamics.frames; controls: dynamicsFrameListWidget -->
*Main window › Dynamics tab, under the line cuts*

The GID frames in time order. The cuts above show the frames selected here (Ctrl- and Shift-click to pick several), unless All cuts is ticked. It starts with 5 spread across the run.

<a id="dynamics.panels"></a>
### Run plot (Dynamics)
<!-- key: dynamics.panels -->
*Main window › Dynamics tab, the plot at the right (the plot has no name of its own)*

On one axis: the line cuts as a map (Qxy against time); each peak's area (filled) and height (open, right axis); its centre with the d-spacing 2π/Qxy on the right; its FWHM with the coherence length 0.9 × 2π/FWHM on the right (apparent: the resolution is not taken out); and the fluorescence line's area (squares: the reader's fit; crosses: XeRay's). Per Monc. Gaps between steps stay empty in the map.

<a id="dynamics.plot-tab"></a>
### Dynamics (main window tab)
<!-- key: dynamics.plot-tab; controls: -->
*Main window › the Dynamics tab (its tooltip)*

An interleaved run of GID and MCA steps on one time axis: the GID line cuts, each peak's area, height, centre and width, and the fluorescence line (F115)

<a id="dynamics.save-workbook"></a>
### Save (Dynamics)
<!-- key: dynamics.save-workbook; controls: dynamicsSaveWorkbookPushButton -->
*Main window › Dynamics tab, beside Export*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files.

<a id="dynamics.shape"></a>
### Peak (Dynamics shape)
<!-- key: dynamics.shape; controls: dynamicsShapeComboBox; also: 5 -->
*Main window › Dynamics tab, top row*

The shape fitted to each GID peak, on a linear background (lss_core.fitcore.peaks). Up to 3 peaks are found in the run's mean profile and followed in every frame from those centres. Changing it reduces the run again.

<a id="dynamics.use"></a>
### Use selected scans
<!-- key: dynamics.use; controls: dynamicsUsePushButton; also: 5, 9 -->
*Main window › Dynamics tab, top row; also Experiment layout › GID › Dynamics & burn, where it is named Run*

Reduce the scans selected in the scan list as one run (lss_core.dynamics). GID steps are Pilatus scans at Det_Th above 2°, and MCA steps are scans with spectra. Scans that move Det_Th, H, K or L (Det_Th maps, XFNTR scans), alignment scans and the rest are left out and listed in the tooltip of the line on the right. Each GID frame's line cut is summed over the run's signal rows, per Monc. The peaks of the run's mean profile are followed frame by frame. Each spectrum's line is fitted as Fit lines does, with the MCA tab's Fit setup when it names a line, else the strongest line ± 0.8 keV.

In the Experiment layout (GID › Dynamics & burn) the button is named Run. It follows the peaks of the series frame by frame (lss_core.dynamics.run on its GID frames: each frame's line cut per Monc, the peaks of the mean profile followed, the dose in photons) and tests the first scan for a change in time (Experiment.burn).

<a id="exp.gisaxs.track-band"></a>
### Band (GISAXS Dynamics)
<!-- key: exp.gisaxs.track-band; controls: gisaxsDynamicsBandLabel; also: 7 -->
*Experiment layout › GISAXS › Dynamics & burn, Track, the Band row*

The model's qy cut or qz cut band (the tooltip names the one chosen under [Cut](#exp.gisaxs.track-direction)), the one Reduce & fit types or drags. A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut.

<a id="exp.gisaxs.track-card"></a>
### The band's intensity and position against time (GISAXS Dynamics)
<!-- key: exp.gisaxs.track-card; controls: gisaxsDynamicsCard; also: 7 -->
*Experiment layout › GISAXS › Dynamics & burn, the figure*

Above, each frame's band summed over its cut, the background subtracted, ± its exact error (the cut's points share pixels, so it is not their errors added in quadrature), against time; the trend models fitted (the best thick). The background's part of the error is the same in every frame (one background is subtracted from all), so the trends are fitted without it. Below, the intensity-weighted centroid of the cut's points along its axis, ± its error from the full covariance. The centroid is model-free: no fit, no threshold, and it moves with the background under the band. A frame whose band sums to 0 or less has no position, and the notes say which. A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut.

<a id="exp.gisaxs.track-direction"></a>
### Cut (GISAXS Dynamics)
<!-- key: exp.gisaxs.track-direction; controls: gisaxsDynamicsDirectionComboBox; also: 7 -->
*Experiment layout › GISAXS › Dynamics & burn, Track*

Which cut's band is tracked: the qy cut's (a Qz band, the cut along Qxy) or the qz cut's (a Qxy band, the cut along Qz), as set on Reduce & fit. The position is the centroid along the cut's axis (Qxy for the qy cut, Qz for the qz cut). With no band set there, Run says how to set one; none is chosen for you.

<a id="exp.gisaxs.track"></a>
### Track (GISAXS Dynamics)
<!-- key: exp.gisaxs.track; controls: ; also: 7 -->
*Experiment layout › GISAXS › Dynamics & burn, the Track box (its group title)*

Each frame of the scans on show made into a map of its own and cut over the band set on Reduce & fit, the points of the cut summed (the band's intensity) and their centroid taken (its position), with the background subtracted (Experiment.gisaxs_track). A cut sums every bin of the map whose value lies in the band, both ends included (lss_core.gisaxs.cut: the sum of the map's cells, with its exact error); a band holding no bin makes no cut. The box holds [Cut](#exp.gisaxs.track-direction), [Time](#burn.time), the [Band](#exp.gisaxs.track-band) and [Run](#exp.gisaxs.track-run).

<a id="exp.gisaxs.track-run"></a>
### Run (GISAXS Dynamics)
<!-- key: exp.gisaxs.track-run; controls: gisaxsDynamicsRunPushButton; also: 7 -->
*Experiment layout › GISAXS › Dynamics & burn, Track*

Make the map of every frame of the scans on show, sum the band of its cut and take the band's centroid, and fit the trend models to the intensity (lss_core.trends.compare, with its own defaults); saved by itself once per series and settings.

<a id="exp.gisaxs.track-summary"></a>
### The trend summary (GISAXS Dynamics)
<!-- key: exp.gisaxs.track-summary; controls: gisaxsDynamicsSummaryLabel; also: 7 -->
*Experiment layout › GISAXS › Dynamics & burn, the lines under Track*

The trend comparison's summary (lss_core.trends.compare with its defaults: the models by AICc, a 5 % change at 95 % confidence), of the band's intensity, fitted with the frames' own errors without the background's part, which every frame shares; below, once a track is on show, how the times were read and which frames have no position. Once a track is on show the tooltip lists these notes of the run under its pointer.

<a id="exp.gixos.track-card"></a>
### The band against time, with its trends (GIXOS Dynamics)
<!-- key: exp.gixos.track-card; controls: gixosDynamicsCard; also: 7 -->
*Experiment layout › GIXOS & diffuse › Dynamics & burn, the figure*

Each frame's band, the background subtracted, ± its whole error (its counting and monitor parts, the background's included), against time; the trend models fitted (the best thick). The background's part of the error is the same in every frame (one background is subtracted from all), so the trends are fitted without it. The band is the cut's. A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts).

<a id="exp.gixos.track"></a>
### Track (GIXOS Dynamics)
<!-- key: exp.gixos.track; controls: ; also: 7 -->
*Experiment layout › GIXOS & diffuse › Dynamics & burn, the Track box (its group title)*

Each frame of the scans on show cut alone in the band of Reduce & fit (the column band dragged on Raw data for a vertical cut, the rows typed for a horizontal one), the background subtracted, and its points summed (Experiment.diffuse_track). A cut sums the columns (or rows) it names, both ends included: columns a–b sum a to b, as the GIOXS profiles do (Experiment.cut, as the window's Line/Area Cuts). The box holds [Time](#burn.time) and [Run](#exp.gixos.track-run).

<a id="exp.gixos.track-run"></a>
### Run (GIXOS Dynamics)
<!-- key: exp.gixos.track-run; controls: gixosDynamicsRunPushButton; also: 7 -->
*Experiment layout › GIXOS & diffuse › Dynamics & burn, Track*

Sum the band of every frame of the scans on show and fit the trend models to it (lss_core.trends.compare, with its own defaults); saved by itself once per series and settings.

<a id="exp.gixos.track-summary"></a>
### The trend summary (GIXOS Dynamics)
<!-- key: exp.gixos.track-summary; controls: gixosDynamicsSummaryLabel; also: 7 -->
*Experiment layout › GIXOS & diffuse › Dynamics & burn, the lines under Track*

The trend comparison's summary (lss_core.trends.compare with its defaults: the models by AICc, a 5 % change at 95 % confidence), fitted with the frames' own errors without the background's part, which every frame shares; below, once a track is on show, how the times were read. Once a track is on show the tooltip lists these notes of the run under its pointer.

<a id="exp.fluo.burn-series"></a>
### Series (Fluorescence Dynamics & burn)
<!-- key: exp.fluo.burn-series; controls: fluoDynamicsComboBox; also: 9 -->
*Experiment layout › Fluorescence › Dynamics & burn, Burn test*

The fluorescence burn scans the open file has (an ascan ih of the Vortex alone, routed "burn-fluo"), then the series on show on the other Fluorescence pages.

<a id="exp.fluo.burn-line"></a>
### Line (keV) (Fluorescence Dynamics & burn)
<!-- key: exp.fluo.burn-line; controls: fluoDynamicsWindowLineEdit; also: 9 -->
*Experiment layout › Fluorescence › Dynamics & burn, Burn test*

The line's range in keV for Fit lines on each spectrum. Empty: Reduce & fit's Range when one is typed, else the strongest line (lss_core.dynamics, said in the notes).

<a id="exp.fluo.burn-run"></a>
### Run (Fluorescence Dynamics & burn)
<!-- key: exp.fluo.burn-run; controls: fluoDynamicsRunPushButton; also: 9 -->
*Experiment layout › Fluorescence › Dynamics & burn, Burn test*

Fit the line of every spectrum of the series and test it for a change in time, as every burn test is tested (lss_core.burn.analyse: the threshold 5 %, 95 % confidence).

## 11. Timeline and comparing results
<!-- section: 11; manual: 10_timeline_compare.md -->

<a id="tools.timeline-survey"></a>
### Sample timeline: what a SPEC file holds
<!-- key: tools.timeline-survey; controls: actionTool_timeline_survey -->
*Tools menu › Monitor, scans, SPEC files (its page: docs/TOOLS.md)*

Counts only, safe for private files: scans and their kinds, sample-height scans, motor redefinitions, sx changes, sample-environment columns (research for the timeline tab, F83).

<a id="compare.order"></a>
### Order by (Compare)
<!-- key: compare.order; controls: compareOrderComboBox -->
*Main window › Compare tab, top row*

The order of the list and of the colours: by series (then first scan and version), by the time the curve was saved, or by the sample position sx of its first scan (F80: "different sample areas or just as time goes by").

<a id="compare.plot-tab"></a>
### Compare (main window tab)
<!-- key: compare.plot-tab; controls: -->
*Main window › the Compare tab (its tooltip)*

Compare the reflectivities saved in this SPEC file's workbook: overlaid by series, time or sx, with their ratios to the first; new ones appear as they are saved (F80, F105)

<a id="compare.ratio"></a>
### Ratio to the first (Compare)
<!-- key: compare.ratio; controls: compareRatioCheckBox -->
*Main window › Compare tab, top row*

A panel below: each ticked curve divided by the first ticked one, on the first one's Qz inside the range both cover (the other interpolated in log R against log Qz); errors add in quadrature, neighbouring points are correlated by the interpolation (lss_core.compare.ratio).

<a id="timeline.dose"></a>
### Dose (Timeline)
<!-- key: timeline.dose; controls: timelineDoseCheckBox; also: 10 -->
*Main window › Timeline tab, top row*

Colour the sx line by the dose each spot has received, as a fraction of the dose at which the burn test changes by 5 % (F107): teal none, yellow half, red the burn's dose, dark red twice it. The burn is the sample's own (between the same two "new sample?" guesses) or else the nearest in time. Assumptions: one beam for the file (then its size cancels), positions within half the beam's width are one spot, every scan counts in full. Analysing the burns takes a few seconds. Once the dose is worked out, the tooltip adds its scan count, unit, beam size and scales.

<a id="timeline.environment"></a>
### Environment column (Timeline)
<!-- key: timeline.environment; controls: timelineEnvComboBox -->
*Main window › Timeline tab, top row, right of Dose*

The column drawn on the Environment lane, over every scan that has it, at the middle of each point's count. The tensiometer, barrier and O₂ readings will be columns once the macros write them (F75; units: mN/m, cm², %); names that look like them are listed first. Any other column works too, e.g. Monc to see the beam over the session.

<a id="timeline.fit-all"></a>
### Fit all (Timeline)
<!-- key: timeline.fit-all; controls: timelineFitPushButton -->
*Main window › Timeline tab, top row*

Show the whole file. The wheel zooms the time axis about the cursor, a drag pans, a double-click fits too. A drag along the time axis selects the scans of that time range.

<a id="timeline.plot-tab"></a>
### Timeline (main window tab)
<!-- key: timeline.plot-tab; controls: -->
*Main window › the Timeline tab (its tooltip)*

The sample timeline (F83): scans, "set sh 0" (new sample?), re-referencing, aborts, sx moves and the sample-height scans with their width and flatness, on one time axis

<a id="exp.ref.compare-atlas"></a>
### Atlas view (Compare)
<!-- key: exp.ref.compare-atlas; controls: reflCompareAtlasCheckBox; also: 4 -->
*Experiment layout › Reflectivity › Compare, among the options at the top*

Draw the ticked curves as the reflectivity atlas's comparison view (#449, atlasplot.COMPARE): one colour and marker per dataset, a ±1σ band, the ratio to the first with its propagated 1σ band (when "Ratio to the first" is ticked); the clutter of the detail view off. Untick for the plain overlay.

<a id="exp.align.height-card"></a>
### Sample height over the session
<!-- key: exp.align.height-card; controls: alignHeightCard; also: 2 -->
*Experiment layout › Alignment & beam › Dynamics & burn, the upper figure*

Each sample-height scan's centre ± 1σ (peaks.fit_super_gaussian, as the timeline fits it) at the scan's time; a red line at each "set sh 0" (a new sample, or the same re-referenced). Scans whose fit was refused are not drawn.

<a id="exp.gid.compare-peaks"></a>
### Each fitted peak against the sample position
<!-- key: exp.gid.compare-peaks; controls: gidComparePeaksCard; also: 5 -->
*Experiment layout › GID › Compare, the lower figure*

The fitted peaks of the ticked cuts (the workbook's Fits sheet) ± their total σ (the fit's and the S4–detector distance's in quadrature where saved), against Sample_X of each cut's first scan (the SPEC header); d = 2π / centre on the right axis (lss_core.gidpeaks).

<a id="exp.align.timeline-button"></a>
### Make the session timeline
<!-- key: exp.align.timeline-button; controls: alignTimelineButton; also: 2 -->
*Experiment layout › Alignment & beam › Dynamics & burn › Session*

Read the whole file's timeline (timeline.build: every sample-height scan with its super-Gaussian, every "set sh 0"), and Monc per second over every scan, in the background; a few seconds on a long file. It is the model of the Timeline tab (lss_core.timeline).

<a id="exp.compare-ratio"></a>
### Ratio to the first ticked (Experiment layout Compare)
<!-- key: exp.compare-ratio; controls: alignCompareRatioCheckBox, fluoCompareRatioCheckBox, gidCompareRatioCheckBox, gisaxsCompareRatioCheckBox, gixosCompareRatioCheckBox -->
*Experiment layout › each experiment's Compare page, under the saved list*

Each ticked curve with the first's columns over the first, on the first's x points, interpolated linearly (compare.linear_ratio); none outside the x range both cover. A curve of other columns is never divided. The main window's twin is [Ratio to the first (Compare)](#compare.ratio).

GISAXS: each ticked cut after the first of its direction is divided by that first, on its x points, interpolated linearly (compare.linear_ratio); none outside the x range both cover. A qy cut is never divided by a qz cut, and a cut that names no direction is never divided: each direction has its own axes and its own first ticked.

<a id="exp.compare-list"></a>
### Saved (Experiment layout Compare)
<!-- key: exp.compare-list; controls: alignCompareList, fluoCompareList, gidCompareList, gisaxsCompareList, gixosCompareList -->
*Experiment layout › each experiment's Compare page, the Saved box*

The workbook's saved items of the page's kind (lss_core.compare.entries), in the order saved; tick to overlay. A new one comes ticked when its x and y columns are those of the first ticked (with none ticked, those most items share): curves of other columns are not compared. A row's tooltip names its columns.

Alignment & beam: the "scan" items, made here or with the SpecPlot's Save; an sh scan is never overlaid on a slit scan by itself. GID: the "gid cut" items. The kinds of the other pages are named on them.

<a id="exp.compare-card"></a>
### Overlay and ratio (Compare)
<!-- key: exp.compare-card; controls: alignCompareCard, fluoCompareCard, gidCompareCard, gisaxsCompareCard, gixosCompareCard -->
*Experiment layout › each experiment's Compare page, the top figure*

Each ticked saved curve (the workbook's data, compare.entries) ± its error; below, each one after the first with the first's columns over the first, on the first's x points (compare.linear_ratio: interpolated linearly), ± the two relative errors in quadrature.

<a id="exp.gixos.compare-kind"></a>
### Kind (GIXOS & diffuse Compare)
<!-- key: exp.gixos.compare-kind; controls: gixosCompareKindComboBox -->
*Experiment layout › GIXOS & diffuse › Compare, Results*

Which saved results are listed, one kind at a time because a profile against Qz and a cut against β − α or Qxy do not share an x axis. GIOXS profiles: the workbook's "gioxs" items (made here or by the main window's GIOXS dialog). Diffuse cuts: every "line cut" item, those saved here and the main window's own Line and Area Cuts alike, since both are the same kind in the workbook and the workbook does not say which page made one; each is listed with the x axis it was saved with, and a cut is only ever divided by one of the same axis, so a cut against pixels never meets one against β − α. Items of the same axis whose x points differ are compared on the first ticked item's points: the others are interpolated onto them (linearly), and the ratio is empty (NaN) outside the x range both cover.

<a id="exp.fluo.compare-qc"></a>
### Normalise at Qc (Fluorescence Compare)
<!-- key: exp.fluo.compare-qc; controls: fluoCompareQcCheckBox; also: 9 -->
*Experiment layout › Fluorescence › Compare, Curves*

Each XFNTR curve divided by its value at Qc (linear between the points around it; compare.normalise_at), so that only the shapes are compared; x must be Qz. The y axis then reads I / I(Qc), without a unit. The error of the value at Qc is included (interpolated like it, and counted at Qc itself too, where it is correlated: the errors err toward too large there).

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

<a id="main.fit-residuals"></a>
### Residuals above fits
<!-- key: main.fit-residuals; controls: actionFitResiduals -->
*Main window › View menu*

A small panel above each plot that shows a fit (SpecPlot scan fits, cut peak fits, burn trends, the Ref Patch join with its fitted curve, the Fit Peak dialog on the Plot and MCA tabs): the residuals (y - fit)/sigma of the fitted points, and chi2/dof in the legend. For a good fit with right errors they scatter within about +/-2. Hidden by default; kept between sessions (F74).

<a id="plot.curve-match"></a>
### Keep (Plot options, This plot)
<!-- key: plot.curve-match; controls: plotOptCurveMatchComboBox -->
*Plot options › This plot page, Curves*

Keep the style for the curve of this name (a fit, a scan, whatever else is shown), or for the curve at this place in the drawing order (the first, the second...), whatever its name.

<a id="plot.font-size"></a>
### Font size (Plot options)
<!-- key: plot.font-size; controls: plotOptFontSpinBox -->
*Plot options › Text and ticks page*

The size (pt) of the tick labels, axis labels and legends of this tab's plots; titles 1.2 x. "auto": the reader's size, at least that of the tab labels (F111).

<a id="plot.grid"></a>
### Grid (Plot options)
<!-- key: plot.grid; controls: plotOptGridComboBox -->
*Plot options › Text and ticks page*

Grid lines at the major ticks, or at the major and minor ticks (minor ticks are then shown). This overrides a tab's own Grid box while it is not "as drawn".

<a id="plot.index-numbers"></a>
### Index numbers (Plot options)
<!-- key: plot.index-numbers; controls: plotOptIndexCheckBox -->
*Plot options › Text and ticks page*

The points' index numbers (F113; the SpecPlot's Point # labels). Where they would overlap, the later ones are hidden; zoom in and they come back once they fit. Unticked: none on this tab's plots.

<a id="plot.legend"></a>
### Legend (Plot options)
<!-- key: plot.legend; controls: plotOptLegendComboBox -->
*Plot options › Legend and lines page*

Show or hide the legend of each plot. "shown" makes one where the reader draws none (when the curves have names). This overrides a tab's own Legend box while it is not "as drawn".

<a id="plot.axes-editor"></a>
### One-off editor... (Plot options)
<!-- key: plot.axes-editor; controls: plotOptAxesToolButton -->
*Plot options › This plot page, bottom right*

matplotlib's editor of one plot (what was the toolbar's "Customize" icon): anything it offers, for the plot as drawn now. One-off: gone when the tab redraws the plot, and not saved; the settings of this window stay.

<a id="plot.save-workbook"></a>
### Save (Plot)
<!-- key: plot.save-workbook; controls: plotSaveWorkbookPushButton -->
*Main window › Plot tab, beside Export*

Save what is shown into this SPEC file's workbook (<SPEC file>_reader.xlsx in the output folder): the reduced data, any fits of it, the settings that made it, tied to its scans and labelled by experiment type; each Save of the same scans is a new version. Each Save asks for an optional note (Cancel: nothing saved); Shift-click saves without asking ([Preferences › Saving](#prefs.save-note) turns the question off). Export still writes the usual text files.

<a id="plot.title"></a>
### Title (Plot options)
<!-- key: plot.title; controls: plotOptTitleLineEdit -->
*Plot options › This plot page, Labels and ranges*

Type a new text for this title; empty: the reader's, shown greyed. The new text is used whenever the reader draws the same text here again (a different column keeps its own name).

<a id="plot.x-label"></a>
### X label (Plot options)
<!-- key: plot.x-label; controls: plotOptXLabelLineEdit -->
*Plot options › This plot page, Labels and ranges*

Type a new text for this x label; empty: the reader's, shown greyed. The new text is used whenever the reader draws the same text here again (a different column keeps its own name).

<a id="plot.y-label"></a>
### Y label (Plot options)
<!-- key: plot.y-label; controls: plotOptYLabelLineEdit -->
*Plot options › This plot page, Labels and ranges*

Type a new text for this y label; empty: the reader's, shown greyed. The new text is used whenever the reader draws the same text here again (a different column keeps its own name).

## 13. Scripts, tools and studies
<!-- section: 13; manual: 13_scripts_tools.md -->

<a id="tools.expgui-screens"></a>
### Screenshots of the experiment-layout prototype
<!-- key: tools.expgui-screens; controls: actionTool_expgui_screens -->
*Tools menu › The reader's window and manual (its page: docs/TOOLS.md)*

The layout by experiment type (expgui, 2026-12-02) in both hierarchies at 1440 x 900: by experiment and by stage, the Session page, the NX school file's series routed by kind; mock figures, with an index.

<a id="tools.synthetic-dataset"></a>
### Open a synthetic data set
<!-- key: tools.synthetic-dataset; controls: actionTool_synthetic_dataset -->
*Tools menu › Synthetic data sets (its page: docs/TOOLS.md)*

A SPEC file with Pilatus frames (or MCA files) drawn from a known truth, written to a folder of its own and opened in the reader: reduce it and compare with the truth.

<a id="tools.monitor-noise-mc"></a>
### Monitor normalisation: Monte Carlo
<!-- key: tools.monitor-noise-mc; controls: actionTool_monitor_noise_mc; also: 4 -->
*Tools menu › Monitor, scans, SPEC files (its page: docs/TOOLS.md)*

The error the reader propagates for monitor-normalised counts, checked by Monte Carlo against the derived formula; mean of ratios against ratio of sums; the NX monitors' scatter.

<a id="tools.monitor-distribution"></a>
### Monitor scatter: its distribution
<!-- key: tools.monitor-distribution; controls: actionTool_monitor_distribution; also: 4 -->
*Tools menu › Monitor, scans, SPEC files (its page: docs/TOOLS.md)*

Frame-to-frame deviations of Monc pooled over the sample SPEC files: Gaussian, Student t or Laplace; drift or noise; what share of each point's variance the monitor takes.

<a id="tools.studies"></a>
### Studies
<!-- key: tools.studies; controls: actionStudiesWindow -->
*Tools menu*

The results and figures of the studies: those of docs/studies and, once you have downloaded it, those of the private repository LSS_Reader2-private (by invitation of the owner). The menu item opens the Studies window.

<a id="tools.window-compare-with"></a>
### Compare with (Tools window)
<!-- key: tools.window-compare-with; controls: toolsCompareCombo -->
*Tools window › an item's page, under the shown set (developer controls)*

Show a second set beside the first: the committed products or an earlier run. Images with the same name are compared pixel by pixel.

<a id="tools.window-data"></a>
### Data (Tools window)
<!-- key: tools.window-data; controls: toolsNeedLabel -->
*Tools window › an item's page, above the form*

What data the run reads (lss_toolbox.sources, read from the catalogue and the script's own parser). The tooltip itself says which of its five cases applies to the item: the run makes its own data; it reads the public NX school data or committed tables; the shipped NX school file by default with another SPEC file to choose; the same with several SPEC files or a top-level folder; or the owner's private data, which is not distributed.

<a id="tools.window-data-source"></a>
### Where the data comes from (Tools window)
<!-- key: tools.window-data-source; controls: toolsSourceButtons -->
*Tools window › an item's page, above the form*

Where the data comes from: the sample shipped with the reader (the default), a SPEC file you choose, a top-level folder whose SPEC files are all used (an archive of a whole run), or the SPEC file open in the reader. The choice fills the form. Each button's tooltip says what the item's data is, as [Data](#tools.window-data) does.

<a id="tools.window-developer"></a>
### Developer (Tools window)
<!-- key: tools.window-developer; controls: toolsDeveloperCheck -->
*Tools window › the bottom of an item's page*

Show the developer's controls: the committed products, their staleness, replacing them, and the comparison of runs. Hidden in the packaged build, which carries no committed products and no git (#384).

<a id="tools.window-items"></a>
### Items (Tools window)
<!-- key: tools.window-items; controls: toolsTree -->
*Tools window › the tree on the left*

Every demonstration and figure generator of the repository, by menu. The same list is the reader's Tools menu and docs/TOOLS.md (lss_toolbox/catalog.py). Each item's tooltip says what it demonstrates; the Tools menu's tooltips say the same, and each has an entry here (tools.<item>).

<a id="tools.window-options"></a>
### Options (Tools window)
<!-- key: tools.window-options; controls: toolsForm -->
*Tools window › an item's page, the form*

The script's own options, read from its argparse parser each time the page opens (never copied, so they cannot go out of date). An empty field uses the script's default (shown greyed). {out} stands for this run's folder. Each field's tooltip adds the option's own help and its default.

<a id="tools.window-replace-products"></a>
### Replace the committed products (Tools window)
<!-- key: tools.window-replace-products; controls: toolsRepoCheck -->
*Tools window › an item's page, beside Run (developer controls)*

Write into the repository folders that hold this item's committed products instead of a run folder. Only with the settings that made them (the defaults, or the variation "As committed") and public data. Commit them with the change that made them stale (AGENTS.md rule 11).

<a id="tools.window-run"></a>
### Run (Tools window)
<!-- key: tools.window-run; controls: toolsRunButton -->
*Tools window › an item's page*

Run the script as it is in the repository now, in its own process, into a new folder (~/.lss_reader/tools/<item>/<date-time>, or $LSS_READER_TOOLS_DIR). The reader stays usable while it runs. When the button is off its tooltip says why.

<a id="tools.window-settings"></a>
### Settings (Tools window)
<!-- key: tools.window-settings; controls: toolsVariationCombo -->
*Tools window › an item's page, above the form*

Defaults, or a variation the documents describe ("change this parameter and regenerate to see that"). Choosing one fills the form; the tooltip of each says what it shows and where the documents say so.

<a id="tools.window-status"></a>
### Are the committed products stale? (Tools window)
<!-- key: tools.window-status; controls: toolsStatusLabel -->
*Tools window › an item's page, under its title*

Whether the committed products are older than the code that makes them. First from the verified record (lss_toolbox/verified.json, written by python -m lss_toolbox --audit --record): a rerun matched the committed products, and nothing it imported or read has changed since. Otherwise from git history: the script, the repository files it imports and its named inputs. Changes to comments and docstrings do not count. "May be stale" is a hint; Run with the defaults and compare with the committed products to know. The tooltip adds the details of this item's check.

<a id="tools.window-time"></a>
### How long a run takes (Tools window)
<!-- key: tools.window-time; controls: toolsTimeLabel -->
*Tools window › an item's page, beside Run*

How long a run with these settings took when it was measured (catalogue times; the smoke run of 2026-12-02, #383). While it runs: the time so far. The output streams below.

<a id="studies.choose-folder"></a>
### Choose folder… (Studies window)
<!-- key: studies.choose-folder; controls: studiesChooseButton -->
*Studies window › the top row*

Choose the folder of your clone of LSS_Reader2-private. It is remembered in the preferences. LSS_PRIVATE_STUDIES, when set, wins over it.

<a id="studies.figures"></a>
### Figures (Studies window)
<!-- key: studies.figures; controls: studiesFigureList -->
*Studies window › the Figures tab*

Every image of the study, in subfolders too. The image is fitted to the width of the pane.

<a id="studies.files"></a>
### Files (Studies window)
<!-- key: studies.files; controls: studiesFileList -->
*Studies window › the Files tab*

Every file of the study. A double click opens it with the system's program for it.

<a id="studies.private-repository"></a>
### Private studies (Studies window)
<!-- key: studies.private-repository; controls: studiesWhereLabel -->
*Studies window › the label at the top left*

Where the private studies were found, with the reason when they were not (live in the tooltip). With the repository found: its folder, "the private repository", how it was found, and "Reload reads it again after a git pull." Without it: how to get it. The private studies are in the repository LSS_Reader2-private, which the owner and the collaborators the owner invites can read. Clone it beside LSS_Reader2, or into Documents/GitHub with GitHub Desktop, and press Reload; or choose its folder; or set LSS_PRIVATE_STUDIES to it. See also [Studies](#tools.studies).

<a id="studies.public"></a>
### Public studies (Studies window)
<!-- key: studies.public; controls: studiesPublicBox -->
*Studies window › the top row*

Also list the public studies of this checkout (docs/studies). The packaged program carries no documents: it links to them on GitHub instead.

<a id="studies.trail"></a>
### Trail (Studies window)
<!-- key: studies.trail; controls: studiesTrailView -->
*Studies window › the Trail tab*

The study's step cards as a flowchart, with a figure at each step, then every card: what was asked, the smallest real check, what was found and what was decided (AGENTS.md rule 17, a trial). It is drawn by python -m lss_toolbox.trail <study>/trail, which also checks it: real data first, forks to the owner, no loose figures.

## 14. Glossary
<!-- section: 14; manual: glossary.md -->

The terms are in [the glossary](glossary.md); the reader's Addendum window shows them here.
