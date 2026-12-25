# A layout by experiment type: plan and prototype

**The owner, 2026-12-01:** "Propose a plan for making the data reduction workflow customized to each experiment
type: fluorescence, gid, reflectivity, gixos and diffuse scattering, gisaxs. Each experiment can have its own
dynamics and burn test subtab, a subtab to view raw data, configure reduction and see the fits, and a subtab to
compare reduced data sets ... assume you are replacing all the existing main tabs and cannibalizing them. Propose
also two designs hierarchies ... I want to see and try both. Segregating the data this way makes organizing easy,
and allows for a rich history of reduced data to auto populate the figures it belongs to. It can take advantage of
the scan identification to steer users to the correct reduction pipeline automatically, and to start computing the
reduction as soon as the data is available."

**Try it:** View › **Experiment layouts (prototype)…** in the reader. It opens on the SPEC file that is open; with
none, it shows a mock session with every experiment. Or run `python -m expgui [SPEC file] [--out folder]`, and
File › Open (Ctrl+O) another file. (`--hierarchy stage` is still accepted from older command lines and opens design
A.)
- **Alignment & beam is functional too** (#399, the owner, 2026-12-10: every experiment functional, Alignment
  first; "numbers only, no pass or fail"). Its four pages (`expgui/align.py`, over `lss_core`) take any scan of the
  file from the Input list: the SpecPlot's curve and scan-shape fit, the half-cut and beam size, g_l2, g_l3 and the
  absorber ratio, the session's sample height, and the saved curves compared (the base's Compare page,
  `expgui.base.ComparePage`). See `docs/notes/2026-12-10-expgui-alignment.md`.
- **Fluorescence is functional too** (#399, 2026-12-10): `expgui/fluo.py`. XFNTR by the MCA tab's own Fit lines
  (`lss_core.fitlines`, moved out of the main window; Stop ends it at once), with its Fit check, Elements and Element
  checks; EXAFS's first screen (mu(E), I0, IF, the Athena/Larch file); a fluorescence burn on Dynamics; saved XFNTR
  and EXAFS curves compared, optionally normalised at Qc. See `docs/notes/2026-12-10-expgui-fluorescence.md`.
- **GID is functional too** (#399 part 3, `expgui/gid.py`): Raw data (the frames fixed in 2θ, the usable pinhole
  columns, Monc), Reduce & fit (the map, the Qxy cut over the whole map with its peaks fitted, the rod at the
  strongest peak, d and the coherence length, Save), Dynamics (the peaks against time, the burn test) and
  Compare (cuts overlaid, peak positions by sample position). See `docs/notes/2026-12-12-expgui-gid.md`. After
  Reduce & fit, Map & cuts (classic) (#884, `expgui/gidclassic.py`): the old GUI's own Pilatus page with its GID map
  and its Line/Area Cuts page, borrowed whole on Map and Cuts sub-tabs while the layout is on show (the old window
  stays built behind it) and given back before the old GUI shows.
- **GIXOS & diffuse is functional too** (#399 (the issue that makes every experiment of the layout work), part 4: GIXOS & diffuse; `expgui/gixos.py`): Raw data (the mean frame, the direct beam, the
  band dragged on it), Reduce & fit (the GIOXS profiles with the background taken out, the summed diffuse cut against
  β − α, Save), Dynamics (the band's intensity against time, its trend test) and Compare (saved profiles or
  diffuse cuts overlaid). See `docs/notes/2026-12-12-expgui-gixos.md`.
- **GISAXS is functional too** (#399 part 5, `expgui/gisaxs.py`; the last experiment): Raw data (the frame, raw counts or per
  Monc, the direct beam, the Geometry group), Reduce & fit (the q map, a qy cut in a Qz band and a qz cut in a Qxy band, bands
  typed or dragged, Save, and a card naming what waits for a method: the Yoneda-band finder, the DWBA refraction
  correction and the beam-stop mask, F104), Dynamics (a band's intensity and centroid against time, with its trend test) and
  Compare (saved qy and qz cuts overlaid by direction, with a ratio to the first ticked). The map moved out of the main
  window into `lss_core.gisaxs` unchanged, and two defects of the window's cuts were fixed (the band's last bin, the cut's
  error). See `docs/notes/2026-12-15-expgui-gisaxs.md`. No experiment is mock now.
- **File › Export…** (gap 4b, #795, 2026-12-24; `expgui/exportdialog.py`): every write-out of the layout in one
  dialog, the owner's "move all exporting to a top level menu function, leaving only save results buttons". It
  lists each experiment's runs on show and saved results, writes the pages' files, the saved results' formats, the
  figures of the page on show and a workbook copy into extracted_data beside the SPEC file. The pages keep Save.
- **Reflectivity is functional** (#399, owner 2026-12-02: "one experiment, polished"). Opening a file reduces its
  fullest reflectivity series at once with `lss_core.Experiment`, the code of scripts and of Ref Patch. Choose
  another series in the Data dock, the one selector (owner, 2026-12-23). Every change of a setting reduces again
  after a short pause.
  Each result is saved by itself in `<SPEC file>_reader.xlsx` in the output folder (default
  `~/.lss_reader/experiment_layout/<SPEC file>/`, never beside the data). File › Export… writes `_ref.txt`,
  `_rrf.txt` and their covariance sidecars. Its five pages:
  - Raw: a frame movie with the ROI boxes, the counts against Qz, Monc and the absorber;
  - Patching (#882, the owner, 2026-12-23: "patching first"): the patch method and the between-scan step error, the
    patched curve with its joins shaded, the joins table with the selected join's close-up (a double-click opens the
    join's dialog), and the join factors against the calibrated foils;
  - Reduce & fit: the ROI and the corrections in a slim strip above the atlas, as Patching's (the owner,
    2026-12-25, m882rf: "Strip above"; no left column), and the atlas the width under it: R or R/RF with everything
    that goes into it. Its View box opens on Comparison (clutter off); Detail (atlas) is one choice away, its lanes
    named inside them. The point's frame beside it is always on show and opens on the series' first point. The
    Result controls (Reduce as settings change, Reduce, Save) sit on Patching too, kept in step;
  - Dynamics: a burn test of the file's reflectivity-geometry burns;
  - Compare: every reflectivity saved in the workbook.
- **Reduce on arrival** for a real file is being built by another session. Its hook is `ReflModel.reduce_series`.
- **One design:** design A, the experiments on the main tabs, with a "Dynamics together" page in Session (the
  owner, 2026-12-23, #795 Q2; a placeholder for now). By stage was dropped; the Hierarchy radio buttons went with it.
- **Go to a series' page:** double-click it in the Data dock.
- **See reduce on arrival:** press "Simulate a new scan", then watch the series go from queued to reducing to
  reduced, and its result appear in the Compare tab (mock session: simulated only).
- **What is mock:** nothing among the five experiments' pages; a module that fails to load still shows its experiment as a
  mock page, whose figures are illustrative curves and whose controls are labels that say where each function lives
  today ("Mock page"). The reader's own window is unchanged.

Screenshots: `docs/gui/experiment_layout/screens/` (index in its `README.md`; made by
`python tests/tools/expgui_screens.py`).

## 1. The structure

**Six experiment types × four stages, and one Session tab.** The five experiments asked for, plus
**Alignment & beam**. The motor scans, sample-height checks and direct beam of today's SpecPlot tab belong to no
experiment, but every experiment needs them first.

| | Raw data | Reduce & fit | Dynamics & burn | Compare |
|---|---|---|---|---|
| **Reflectivity** | frame movie with ROI boxes; ROI close-up; ROI and background counts; Monc and absorber | R(Qz) patched, joins marked; R/RF; join factors against the foil ratio; joint-fit residuals | ROI burn trend with models; R at fixed Qz against time; verdict | saved R curves overlaid; ratio to the first |
| **GID** | frame movie fixed in 2θ; pinhole column groups; Monc | Qxy × Qz map; Qxy cut with peak fits; Qz rod; d and coherence length | cuts as a Qxy × time map; peak area, centre, FWHM against time; burn trend | saved cuts overlaid; peak position against sx |
| **Fluorescence** | spectra in eV with line markers; Monc and live time | one fit with pulls, stepped through every fit; the result with XeRay and side-band sum; Kβ/Kα | the line against time or dose; burn trend | saved XFNTR curves; ratio |
| **GIXOS & diffuse** | frame with the specular rod, Yoneda wings, cut band | I against β − α at each Qz; diffuse against Qz | diffuse intensity against time | saved cuts overlaid |
| **GISAXS** | frame with the Yoneda band, rod and beam stop | qy cut at the Yoneda band; qz cut; q map | Yoneda peak against time | saved qy cuts overlaid |
| **Alignment & beam** | any scan, overlaid | sample height check (65 µm); half-cut beam size | sh and Monc over the session | sh scans of this sample |

**Every page has the same shape**, as ngui's template: a left column of titled groups, figures on the right
(two to four), and a provenance line under each result. Reflectivity's Patching and Reduce & fit hold their groups
in a slim strip above the figures instead (the owner, m882v a1 and m882rf), so that the figures take the width.
- **Raw data:** Input, Frames or Display, ROI or Geometry.
- **Reduce & fit:** Input, the experiment's own settings (ROI, Patch, Map, Cuts, Fit), Result, Save.
- **Dynamics & burn:** Input, Model, Verdict.
- **Compare:** the saved results of the workbook (auto-listed as they are saved), then Sources and Display.

**Session** (first tab, the same in both designs):
- the timeline (today's Timeline tab), one lane per experiment; since 2026-12-23 the prototype shows the main
  window's Timeline here, live (opened from the main window);
- every saved result, by experiment;
- text files from disk (today's Plot and 2D_Plot tabs);
- File › Export all;
- the switches for reduce on arrival.

The table that defines all of this is `expgui/layout.py` (`CELLS`, `ROUTES`, `AUTO_REDUCTION`, `FROM_TABS`). Both
hierarchies are built from it, so moving a function is one line.

## 2. The two hierarchies

### Design A: experiments on the main tabs, stages inside

![Design A, Reflectivity › Reduce & fit](experiment_layout/screens/A_reflectivity_reduce.png)

Main tabs: Session · Reflectivity · GID · Fluorescence · GIXOS & diffuse · GISAXS · Alignment & beam. Inside each:
Raw data · Reduce & fit · Dynamics & burn · Compare. Reflectivity has Patching between Raw data and Reduce & fit
(#882).

- **For:**
  - One experiment is one place. Its settings (the ROI, the patch method, the fit options) are set once and used by
    every stage: the burn trend uses the reduction's ROI, and Compare overlays what Reduce made.
  - A user measuring reflectivity all afternoon lives in one tab.
  - The Data dock's routing lands on a tab that is that experiment's.
  - Each experiment can grow its own extra stages, for example the owner's coming Fluorescence layouts (#354), with
    no effect on the others.
- **Against:**
  - Two levels of tabs per page.
  - Comparing the same stage across experiments takes two clicks per experiment. That matters for an interleaved
    GID and MCA dynamics run, which today's Dynamics tab shows on one time axis.

### Design B: stages on the main tabs, experiments inside (dropped 2026-12-23)

The owner, 2026-12-23: design A only. What follows is kept as the record of what was tried.

![Design B, Dynamics & burn › GID](experiment_layout/screens/B_dynamics_gid.png)

Main tabs: Session · Raw data · Reduce & fit · Dynamics & burn · Compare. Inside each: the six experiments, each
with its colour chip.

- **For:**
  - The stage of the day is the main choice: in the morning everything is Raw data and Alignment, then Reduce, then
    Compare.
  - One frame viewer for every image sits naturally under Raw data, which ngui's principle 9 asked for.
  - Dynamics & burn can grow a "together" sub-tab for interleaved runs (GID and MCA on one time axis, as today's
    Dynamics tab).
- **Against:**
  - An experiment's settings are spread over four main tabs.
  - Leaving Reduce for Compare loses the experiment unless the sub-tab follows. The prototype keeps it: switching a
    main tab keeps the experiment, and switching designs keeps the page.

### Recommendation, to be tried first

**Design A for daily work, with one cross-experiment view taken from B:** a "Dynamics together" page in the Session
tab for interleaved runs. Both designs share every page, so the choice can be left to the owner after trying them.
Keeping both as a preference is cheap at the shell level, but every new page would have to be checked in both, so
one should be chosen.

## 3. Where today's tabs go (cannibalized)

Every main tab of today's window has a home (`FROM_TABS`; `tests/test_ngui_experiments.py` checks that none is
left behind):

| Today's tab | Goes to |
|---|---|
| SpecPlot | Alignment › Raw data (the plot), Alignment › Reduce & fit (scan fits, sample height check, beam size) |
| Pilatus | each image experiment's Raw data (one frame viewer, the kind's defaults); GISAXS views to GISAXS › Reduce |
| Reflectivity | Reflectivity › Reduce & fit (ROI, Patch, Result, joins inline); its ROI close-up to Reflectivity › Raw |
| Line/Area Cuts | GID, GIXOS & diffuse, GISAXS › Reduce & fit (one cut interface, F68, with the kind's axes and ranges); the old page itself on GID › Map & cuts (classic) › Cuts (#884) |
| MCA | Fluorescence › Raw data (spectra, markers, calibration) and › Reduce & fit (Fit lines, Fit check, Merge) |
| GID | GID › Reduce & fit (map, worksheet inline, background patch) |
| Burn test | each experiment's Dynamics & burn (ROI burn, GID burn, fluorescence burn) |
| Dynamics | GID and Fluorescence › Dynamics & burn; the interleaved view as "Dynamics together" in Session |
| Compare | Reflectivity › Compare, and the same for every experiment from the workbook |
| Timeline | Session; sh over the session to Alignment › Dynamics |
| Plot, 2D_Plot | Session › Files; files from disk also in each Compare |

The shared controls stay out of the tabs:
- **The left panel** becomes the Data dock: series by experiment. A series' frames are chosen in its Raw data page,
  and background frames in Reduce.
- **The status bar's state badges** (error model, normalisation, Live, saving) stay.
- **The Messages, Script and Errors panes** stay under the tabs.
- **Plot options** stay per page.

The control-by-control placement is the parity table, `expgui/parity.py` (2026-12-23), written out as
[parity.md](parity.md). The owner decided that day that the layout becomes the default window once the old
window's functions are hosted in it. The table gives each of the 628 inventoried controls that the inventory has
not removed one status:
- hosted, with the layout widgets that do its job;
- a gap, with the piece of work that brings it in;
- a write-out moving to File › Export…;
- or old-GUI only.

`tests/test_expgui_parity.py` fails on a control with no row, on a hosted widget that is gone, and on a write-out
left on a layout page.

## 4. Steering scans to their pipeline

The scan identification exists: `lss_core.series` infers each series' kind (reflectivity, gid, gisaxs, xfntr,
direct beam, alignment, burn, energy, other). `lss_core.display.kind_of` splits a burn by its detector angle (GID
above 2° Det_Th). The prototype routes a real file this way. On the NX school file:
- S# 3 and S# 6–9 go to Reflectivity › Reduce;
- S# 11–12 to GID › Reduce;
- S# 14 and 15 (Det_Th 16.5°) to GID › Dynamics & burn.

![The NX file routed](experiment_layout/screens/A_nx_reflectivity_reduce.png)

`ROUTES` maps each kind to (experiment, stage). What is missing:
- **GIXOS and diffuse scans are not identified.** Today they are "other" or "reflectivity". Candidates: the
  macro's name, a series tag in the SPEC file (`#U Series kind=gixos`, which the reader already reads), or a
  detector angle off the specular condition. Question for the owner (G1).
- **A fluorescence burn** (MCA spectra repeated at one Qz) is not told apart from an XFNTR series of one level:
  `mcaExperimentType` does this for Fit lines (three or more Qz levels: XFNTR; else a series in time). Route by the
  same rule.
- **A manual override,** "Route to…", on every series, kept in the workbook, for what the rules get wrong.

## 5. Reduce on arrival, and the history that fills itself

**A pipeline per kind** (`AUTO_REDUCTION`), from functions that exist in `lss_core`:

| Kind | Reduction | Today's code |
|---|---|---|
| reflectivity | Ref Patch by joint fit → R, R/RF | `Experiment.reflectivity`, `lss_core.patching` |
| burn (ROI) | burn trend, models compared, verdict | `lss_core.burn`, `lss_core.trends` |
| gid | pinhole map, Qxy cut of the map, peaks fitted | `lss_core.pinhole`, `gid`, `peaks` |
| burn (GID) | the peak's area, centre, FWHM against time | `lss_core.dynamics`, `burn` |
| xfntr / energy | Fit lines (reader's fit, XeRay beside) | `fluorescence.fit_line_series` |
| gisaxs, gixos | qy and qz cuts; diffuse cuts against β − α | `lss_core.cuts` (diffuse axes); F104 for the rest |
| direct beam, alignment | beam position and size; sh fit, sample height check | `peaks`, SpecPlot fits |

**How it runs:**
- **The trigger:** the live update already watches the SPEC file and the detector folders (`lss_core.live`, #145).
  A new or grown series is identified, routed, and queued for its kind's pipeline, with the settings of its page.
  Those are the experiment's, kept per SPEC file in the workbook (#145's restore).
- **The work:** a worker thread runs the queue, the page on show first, and never blocks the window. A series still
  being measured is reduced again as it grows. Today's remakes do this for saved results (`lss_core.live`).
- **The result:** saved in the workbook with its recipe, as every reduction is today (auto-save, D56). A change of
  a setting on the page makes the result stale and remakes it (live remakes).
- **The history:** each Compare page lists the workbook's results of its experiment, newest first. The kinds map
  as follows:
  - reflectivity → Reflectivity;
  - gid map and gid cut → GID;
  - fluorescence → Fluorescence;
  - line cut → GIXOS or GISAXS, by its series' kind;
  - burn test → the Dynamics page of its experiment;
  - scan and peak fit → Alignment.

  `lss_core.timeline.Reduced` already lists them. A new result is ticked when "Follow new" is on (today's Compare
  tab, F80), so the figures it belongs to show it without a click.
- **The banner:** "New reflectivity series S# 33–36 → Reflectivity › Reduce & fit (reducing)" says where each new
  series went, with a link. It never takes the user's tab away.

**What stays the user's:** the defaults are the reader's defaults (rule 12 holds when it comes back). A pipeline
the owner does not want run unasked is switched off per kind in the Session tab. Exports are never written unasked
(D61).

## 6. Phases

1. **This prototype** (done, 2026-12-02): the table, both hierarchies, routing on real files, reduce on arrival
   simulated, screenshots. The owner tries both and answers section 8.
2. **Pipelines in the core** (`lss_core.pipelines`, headless):
   - a registry from kind to default reduction and recipe;
   - `Experiment.reduce_new()` over the live update's new series;
   - tested on the NX file and on synthetic sets of every kind;
   - also used by scripts.
   The current window can use it at once ("Reduce on arrival" in the Session tab of phase 3, or a Live option).
3. **The new main window shell**, beside the current window behind a preference, as ngui was:
   - the chosen hierarchy;
   - the Data dock;
   - the pages hosting today's widgets, moved in and not rewritten (the Reflectivity tab's group boxes, the MCA
     tab's sub-tabs, the GID tab, the burn view, the dynamics and compare tabs are modules already);
   - the control-by-control placement table with its test.
4. **Page by page:** each experiment's pages are made whole: one frame viewer for every Raw data page, one cut
   interface (F68), the experiment's settings shared by its stages. Today's tab is retired once the page passes its
   workflow tests (`docs/gui/workflows.yaml`) and the sweep.
5. **New capabilities where the pages are empty:** GIXOS and GISAXS (F104: qy and qz cuts, q mapping with
   refraction, beam-stop masks; BornAgain, #279), the dynamics of reflectivity at fixed Qz, Compare for GID and
   fluorescence.

**What makes it feasible:**
- `mainwindow.py` is 14 000 lines. The tabs that are already modules (`gidtab.py`, `burnview.py`, `dynamicstab.py`,
  `comparetab.py`, `timelineview.py`, `mcacheck.py`) move first.
- Each page gets a small model object (its settings, its selected series, its results), so stages share them
  without reaching into the window.
- Tests: the workflow map and the sweep drive pages by name, so they are redirected page by page, never all at once.

## 7. Risks

- **Two windows for a while** (phase 3): the old and the new side by side, until every workflow passes in the new.
  Mitigation: the new one hosts the same widgets, so no number can differ.
- **Reduce on arrival costs CPU while measuring.** Measured 2026-12-02 on the NX school file through
  `lss_core.Experiment`:
  - Ref Patch of S# 6–9: 1.1 s the first time, 0.07 s again (frames cached);
  - GID map of S# 11–12: 2.5 s.

  Mitigation: the worker, the page on show first, a series reduced again only when it grows.
- **Mis-identified scans reduced wrongly.** Mitigation: the route is shown in the banner and in the dock, "Route
  to…" overrides it, and the reduction can be remade.
- **Habit:** users who know today's tabs. Mitigation: the Raw data pages keep today's displays, and each control's
  tooltip says where it used to be (as in the prototype).

## 8. Questions for the owner

1. **G1:** design A, design B, or A with "Dynamics together" in Session? *Answered 2026-12-23 (#795 Q2): design A,
   with a "Dynamics together" page in Session; design B dropped.*
2. **G2:** is Alignment & beam right as a sixth column, or should it fold into Session?
3. **G3:** how are GIXOS and diffuse scans recognised in a SPEC file: the macro, a tag, the geometry?
4. **G4:** which pipelines run on arrival by default? All five? Saved automatically, as reductions are today?
5. **G5:** EXAFS: under Fluorescence (as drawn), or its own column?
6. **G6:** which further layouts (as in #354) should each experiment's Reduce & fit hold?

## Built from

- `expgui/layout.py`: the table.
- `expgui/figures.py`: mock figures.
- `expgui/window.py`: the window.
- View › Experiment layouts (prototype)… (`MainWindow.showExperimentLayouts`).
- `tests/test_ngui_experiments.py`.
- `tests/tools/expgui_screens.py` (the Tools catalogue item `expgui_screens`).

The package is apart from `ngui/`, which reads no data, because it reads the open SPEC file's series to route them.
